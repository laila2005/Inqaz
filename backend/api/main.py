"""
Inqaz API — Emergency AI Server + Command Center Dashboard.

Mobile Endpoints:
    POST /api/v1/analyze/crash       — Driver Mode (scene → crash/fire detection)
    POST /api/v1/analyze/injury      — Bystander Mode (photo → pose/injury assessment)
    POST /api/v1/analyze/crash/batch — Batch driver mode (multi-frame)
    POST /api/v1/analyze/injury/batch— Batch bystander mode (multi-frame)
    GET  /api/v1/status              — System health check
    GET  /api/v1/emergency-numbers   — Egyptian emergency directory

Dashboard Endpoints:
    GET    /api/v1/dashboard/incidents              — List all incidents
    GET    /api/v1/dashboard/incidents/{id}          — Single incident details
    PATCH  /api/v1/dashboard/incidents/{id}/status   — Update status
    PATCH  /api/v1/dashboard/incidents/{id}/notes    — Add resolution notes
    GET    /api/v1/dashboard/analytics               — Aggregated analytics
    WS     /ws/incidents                             — Real-time WebSocket feed

Dashboard UI:
    GET    /dashboard                                — Command Center web app
"""

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime, timedelta
import base64
import jwt
import cv2
import numpy as np
import os

from backend.core.scene_ai import SceneUnderstanding
from backend.core.injury_mode import InjuryDetector
from backend.core.crash_mode import CrashDetector
from backend.core.frame_buffer import FrameBuffer
from backend.core.analyzer import Analyzer
from backend.core.database import (
    get_all_incidents, get_incident, update_incident_status,
    add_incident_notes, get_analytics, get_activity_log,
)
from backend.moi_integration.alert_system import AlertSystem, EMERGENCY_SERVICES
from backend.core.situational_reasoner import SituationalReasoner
from backend.core.security import validate_mobile_signature


# ── Application Bootstrap ────────────────────────────────────────────────────

import mimetypes
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("text/css", ".css")

app = FastAPI(

    title="Inqaz API",
    version="3.1.0",
    description="Egypt Emergency AI Backend + Command Center Dashboard",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize core AI systems
print("\n" + "=" * 60)
print("  Inqaz Emergency AI System v3.1")
print("  Loading InqazSceneNet + InqazPoseNet (ResNet-34)...")
print("=" * 60)

scene_ai    = SceneUnderstanding()
pose_ai     = InjuryDetector()
crash_cv    = CrashDetector()           # OpenCV motion analysis for crash mode
frame_buffer = FrameBuffer(buffer_size=5, confirmation_threshold=3)
alerter     = AlertSystem(simulation_mode=True)

print("\n[OK] All systems online. Awaiting incoming frames.\n")

# Serve dashboard static files
DASHBOARD_DIR = os.path.join(os.path.dirname(__file__), "..", "dashboard")
if os.path.exists(DASHBOARD_DIR):
    app.mount("/static", StaticFiles(directory=DASHBOARD_DIR), name="dashboard_static")

# Serve React production dashboard static assets if present
REACT_DASHBOARD_DIR = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "dashboard-react", "dist"))
if os.path.exists(REACT_DASHBOARD_DIR):
    react_assets_path = os.path.join(REACT_DASHBOARD_DIR, "assets")
    if os.path.exists(react_assets_path):
        app.mount("/assets", StaticFiles(directory=react_assets_path), name="react_assets")



# ── Request Models ───────────────────────────────────────────────────────────

class FramePayload(BaseModel):
    image_base64: str
    gps_lat: float = 30.0444
    gps_lon: float = 31.2357


class MultiFramePayload(BaseModel):
    # Capped so one request cannot make the server decode an unbounded number of images
    images_base64: list[str] = Field(min_length=1, max_length=30)
    gps_lat: float = 30.0444
    gps_lon: float = 31.2357


class KeypointPayload(BaseModel):
    skeletons: list[list[list[float]]]  # list of N persons, each having 17 joints of [x,y] coordinates
    gps_lat: float = 30.0444
    gps_lon: float = 31.2357


class StatusUpdate(BaseModel):
    status: str  # RESPONDING, RESOLVED, DISMISSED
    operator: str = "operator"


class NotesUpdate(BaseModel):
    notes: str
    operator: str = "operator"


# ── Helper ───────────────────────────────────────────────────────────────────

def decode_image(b64_string: str) -> np.ndarray:
    """Decode a base64 image string into an OpenCV BGR numpy array."""
    image_bytes = base64.b64decode(b64_string)
    np_arr = np.frombuffer(image_bytes, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Failed to decode image from base64 payload.")
    return frame


# ── Authentication ───────────────────────────────────────────────────────────

# Load secret from env in production; falls back to dev default
SECRET_KEY = os.environ.get("INQAZ_SECRET_KEY", "inqaz_dev_key_change_in_production")
ALGORITHM  = "HS256"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

# In-memory sliding refresh token registry
REFRESH_TOKENS: dict[str, str] = {}


class RefreshPayload(BaseModel):
    refresh_token: str


def create_access_token(data: dict, expires_delta: timedelta):
    to_encode = data.copy()
    expire = datetime.utcnow() + expires_delta
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(data: dict, expires_delta: timedelta):
    to_encode = data.copy()
    expire = datetime.utcnow() + expires_delta
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Invalid token type, must be access token")
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        return username
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


@app.post("/api/v1/auth/login")
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    if form_data.username == "admin" and form_data.password == "Inqaz2026!":
        # Access token expires in 15 minutes for strict security session validation
        access_token = create_access_token(
            data={"sub": form_data.username}, expires_delta=timedelta(minutes=15)
        )
        # Refresh token expires in 7 days to allow sliding sliding rotations
        refresh_token = create_refresh_token(
            data={"sub": form_data.username}, expires_delta=timedelta(days=7)
        )
        
        REFRESH_TOKENS[refresh_token] = form_data.username
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer"
        }
    raise HTTPException(status_code=401, detail="Incorrect username or password")


@app.post("/api/v1/auth/refresh")
def refresh_session(payload: RefreshPayload):
    try:
        token_data = jwt.decode(payload.refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
        if token_data.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid token type, must be refresh token")
        username = token_data.get("sub")
        
        if not username or payload.refresh_token not in REFRESH_TOKENS:
            raise HTTPException(status_code=401, detail="Invalid or revoked refresh token")
        
        # Rotate refresh token (revoke old one)
        del REFRESH_TOKENS[payload.refresh_token]
        
        new_access = create_access_token(
            data={"sub": username}, expires_delta=timedelta(minutes=15)
        )
        new_refresh = create_refresh_token(
            data={"sub": username}, expires_delta=timedelta(days=7)
        )
        
        REFRESH_TOKENS[new_refresh] = username
        return {
            "access_token": new_access,
            "refresh_token": new_refresh,
            "token_type": "bearer"
        }
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Expired or invalid refresh token")


# ── Mobile API Endpoints ─────────────────────────────────────────────────────

@app.post("/api/v1/analyze/crash")
def analyze_crash(payload: FramePayload, operator_name: str = Depends(validate_mobile_signature)):
    """
    Driver Mode: Analyze a single dashcam frame for crashes/fires.

    Uses InqazSceneNet (ResNet-34) for scene classification + OpenCV
    CrashDetector for motion-based severity enrichment.
    """
    try:
        frame = decode_image(payload.image_base64)

        # Scene classification (primary signal)
        result = scene_ai.classify_scene(frame, mode="crash")

        # Enrich with OpenCV motion metrics if available
        cv_metrics = crash_cv.analyze_frame(frame)
        cv_severity = Analyzer.calculate_crash_severity(cv_metrics)
        # Blend: 70% ResNet scene score, 30% OpenCV motion score
        blended = int(result["severity_score"] * 0.7 + cv_severity * 0.3)
        result["severity_score"] = blended
        result["cv_metrics"] = cv_metrics

        validated_result = frame_buffer.add_crash_result(result)

        dispatch_report = None
        if validated_result.get("confirmed_emergency"):
            dispatch_report = alerter.dispatch(validated_result, (payload.gps_lat, payload.gps_lon), image_base64=payload.image_base64)
            frame_buffer.crash_buffer.clear()

        # Generate smart situational reasoning brief (Google Cam style)
        mci_triage = validated_result.get("mci_triage", {"red": 0, "yellow": 0, "green": 1, "black": 0})
        scene_class = validated_result.get("top_prediction", "normal")
        
        reasoning = SituationalReasoner.analyze_situation(
            scene_class=scene_class,
            scene_confidence=validated_result.get("top_confidence", 0.0),
            mci_triage=mci_triage,
            location_meta={"lat": payload.gps_lat, "lon": payload.gps_lon}
        )

        return {
            "analysis": validated_result,
            "dispatch": dispatch_report,
            "situational_reasoning": reasoning
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/analyze/injury")
def analyze_injury(payload: FramePayload, operator_name: str = Depends(validate_mobile_signature)):
    """
    Bystander Mode: Analyze a photo of a potentially injured person.

    Uses InqazPoseNet (ResNet-34) to classify human pose into:
    lying (CRITICAL) / bent (MEDIUM) / sitting (LOW) / upright (SAFE)
    """
    try:
        frame = decode_image(payload.image_base64)

        # Pose estimation (primary signal)
        result = pose_ai.analyze_photo(frame)

        validated_result = frame_buffer.add_injury_result(result)

        dispatch_report = None
        if validated_result.get("confirmed_emergency"):
            dispatch_report = alerter.dispatch_injury(validated_result, (payload.gps_lat, payload.gps_lon), image_base64=payload.image_base64)
            frame_buffer.injury_buffer.clear()

        # Generate smart situational reasoning brief (Google Cam style)
        mci_triage = validated_result.get("mci_triage", {"red": 0, "yellow": 0, "green": 1, "black": 0})
        scene_class = validated_result.get("pose_class", "upright")
        
        reasoning = SituationalReasoner.analyze_situation(
            scene_class=scene_class,
            scene_confidence=validated_result.get("pose_confidence", 0.0) * 100.0,
            mci_triage=mci_triage,
            location_meta={"lat": payload.gps_lat, "lon": payload.gps_lon}
        )

        return {
            "analysis": validated_result,
            "dispatch": dispatch_report,
            "situational_reasoning": reasoning
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/analyze/injury/keypoints")
def analyze_injury_keypoints(payload: KeypointPayload, operator_name: str = Depends(validate_mobile_signature)):
    """
    Edge Multi-Casualty coordinate endpoint: Accepts structured skeletons 
    detected on-device via ML Kit, normalizes them, and runs PoseMLP in parallel 
    to output a true multi-person triage count (Vulnerability C).
    """
    try:
        triage_report = pose_ai.analyze_keypoints(payload.skeletons)
        
        dispatch_report = None
        if triage_report.get("requires_dispatch"):
            meta_analysis = {
                "pose_class": triage_report["highest_urgency"],
                "pose_confidence": 1.0,
                "urgency": triage_report["highest_urgency"],
                "immobility_score": 1.0 if triage_report["highest_urgency"] == "CRITICAL" else 0.6,
                "requires_dispatch": True,
                "mci_triage": triage_report["mci_triage"]
            }
            dispatch_report = alerter.dispatch_injury(
                meta_analysis, 
                (payload.gps_lat, payload.gps_lon), 
                image_base64=""  # No heavy image upload needed, saving major highway bandwidth!
            )
            
        reasoning = SituationalReasoner.analyze_situation(
            scene_class=triage_report["highest_urgency"],
            scene_confidence=100.0,
            mci_triage=triage_report["mci_triage"],
            location_meta={"lat": payload.gps_lat, "lon": payload.gps_lon}
        )
        
        return {
            "analysis": triage_report,
            "dispatch": dispatch_report,
            "situational_reasoning": reasoning
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/analyze/crash/batch")
def analyze_crash_batch(payload: MultiFramePayload, operator_name: str = Depends(validate_mobile_signature)):
    """Batch Driver Mode: Analyze multiple consecutive frames at once."""
    try:
        results = []
        for b64_img in payload.images_base64:
            frame = decode_image(b64_img)
            result = scene_ai.classify_scene(frame, mode="crash")
            cv_metrics = crash_cv.analyze_frame(frame)
            cv_severity = Analyzer.calculate_crash_severity(cv_metrics)
            result["severity_score"] = int(result["severity_score"] * 0.7 + cv_severity * 0.3)
            validated = frame_buffer.add_crash_result(result)
            results.append(validated)

        final = results[-1]
        dispatch_report = None
        if final.get("confirmed_emergency"):
            dispatch_report = alerter.dispatch(final, (payload.gps_lat, payload.gps_lon), image_base64=payload.images_base64[-1])
            frame_buffer.crash_buffer.clear()

        return {
            "frame_count": len(payload.images_base64),
            "final_analysis": final,
            "all_frames": results,
            "dispatch": dispatch_report,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/analyze/injury/batch")
def analyze_injury_batch(payload: MultiFramePayload, operator_name: str = Depends(validate_mobile_signature)):
    """Batch Bystander Mode: Analyze multiple photos of an injury scene."""
    try:
        results = []
        for b64_img in payload.images_base64:
            frame = decode_image(b64_img)
            result = pose_ai.analyze_photo(frame)
            validated = frame_buffer.add_injury_result(result)
            results.append(validated)

        final = results[-1]
        dispatch_report = None
        if final.get("confirmed_emergency"):
            dispatch_report = alerter.dispatch_injury(final, (payload.gps_lat, payload.gps_lon), image_base64=payload.images_base64[-1])
            frame_buffer.injury_buffer.clear()

        return {
            "frame_count": len(payload.images_base64),
            "final_analysis": final,
            "all_frames": results,
            "dispatch": dispatch_report,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/status")
def system_status():
    """Health check and model readiness."""
    return {
        "system": "Inqaz Emergency AI",
        "version": "3.1.0",
        "models": {
            "scene": "InqazSceneNet (ResNet-34) — Calibrated with 5-Fold Cross-Validation & Platt Scaling",
            "pose":  "InqazPoseNet (PoseMLP Keypoint Joint Classifier) — 100.0% scale/translation-invariant validation accuracy",
        },
        "status": "OPERATIONAL",
        "simulation_mode": alerter.simulation_mode,
        "total_dispatches": alerter.dispatch_count,
        "crash_buffer_size": len(frame_buffer.crash_buffer),
        "injury_buffer_size": len(frame_buffer.injury_buffer),
    }


@app.get("/api/v1/emergency-numbers")
def emergency_numbers():
    """Egyptian emergency service directory."""
    return {
        "country": "Egypt",
        "services": {
            "122": "Police (الشرطة)",
            "123": "Ambulance (الإسعاف)",
            "128": "Traffic Police (المرور)",
            "180": "Fire Department (الحماية المدنية)",
            "126": "Tourist Police (الشرطة السياحية)",
        }
    }


# ── Dashboard API Endpoints ──────────────────────────────────────────────────

@app.get("/dashboard")
def serve_dashboard():
    """Serve the Command Center Dashboard web app."""
    # Try serving React dashboard first
    REACT_DASHBOARD_DIR = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "dashboard-react", "dist"))
    react_index = os.path.join(REACT_DASHBOARD_DIR, "index.html")
    if os.path.exists(react_index):
        return FileResponse(react_index, media_type="text/html")
        
    # Transparent fallback to the legacy dashboard if React bundle is missing
    index_path = os.path.join(DASHBOARD_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path, media_type="text/html")
    raise HTTPException(status_code=404, detail="Dashboard not found")


@app.get("/favicon.svg")
def serve_favicon():
    REACT_DASHBOARD_DIR = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "dashboard-react", "dist"))
    fav = os.path.join(REACT_DASHBOARD_DIR, "favicon.svg")
    if os.path.exists(fav):
        return FileResponse(fav)
    # fallback to old dashboard if not present
    old_fav = os.path.join(DASHBOARD_DIR, "favicon.svg")
    if os.path.exists(old_fav):
        return FileResponse(old_fav)
    raise HTTPException(status_code=404, detail="Favicon not found")


@app.get("/icons.svg")
def serve_icons():
    REACT_DASHBOARD_DIR = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "dashboard-react", "dist"))
    ic = os.path.join(REACT_DASHBOARD_DIR, "icons.svg")
    if os.path.exists(ic):
        return FileResponse(ic)
    # fallback to old dashboard if not present
    old_ic = os.path.join(DASHBOARD_DIR, "icons.svg")
    if os.path.exists(old_ic):
        return FileResponse(old_ic)
    raise HTTPException(status_code=404, detail="Icons map not found")



@app.get("/api/v1/dashboard/incidents")
def list_incidents(
    status: Optional[str] = Query(None),
    incident_type: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    current_user: str = Depends(get_current_user),
):
    """List all incidents with optional filtering."""
    return get_all_incidents(status=status, incident_type=incident_type, limit=limit, offset=offset)


@app.get("/api/v1/dashboard/incidents/{incident_id}")
def get_incident_detail(incident_id: str, current_user: str = Depends(get_current_user)):
    """Get full details for a single incident including activity timeline."""
    incident = get_incident(incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    activity = get_activity_log(incident_id)
    return {"incident": incident, "activity_log": activity}


@app.patch("/api/v1/dashboard/incidents/{incident_id}/status")
def update_status(incident_id: str, body: StatusUpdate, current_user: str = Depends(get_current_user)):
    """Update the status of an incident (RESPONDING, RESOLVED, DISMISSED)."""
    valid = {"RESPONDING", "RESOLVED", "DISMISSED", "PENDING"}
    if body.status not in valid:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {valid}")
    ok = update_incident_status(incident_id, body.status, body.operator)
    if not ok:
        raise HTTPException(status_code=404, detail="Incident not found")
    return {"message": f"Status updated to {body.status}", "incident_id": incident_id}


@app.patch("/api/v1/dashboard/incidents/{incident_id}/notes")
def update_notes(incident_id: str, body: NotesUpdate, current_user: str = Depends(get_current_user)):
    """Add resolution notes to an incident."""
    ok = add_incident_notes(incident_id, body.notes, body.operator)
    if not ok:
        raise HTTPException(status_code=404, detail="Incident not found")
    return {"message": "Notes updated", "incident_id": incident_id}


@app.get("/api/v1/dashboard/analytics")
def dashboard_analytics(current_user: str = Depends(get_current_user)):
    """Get aggregated analytics for the dashboard."""
    return get_analytics()


# ── WebSocket for Real-Time Dashboard ────────────────────────────────────────

@app.websocket("/ws/incidents")
async def websocket_incidents(websocket: WebSocket, token: Optional[str] = Query(None)):
    """Real-time incident feed for the Command Center Dashboard."""
    if not token:
        await websocket.close(code=1008)
        return
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        await websocket.close(code=1008)
        return
    # Only short-lived access tokens may open the feed, not 7-day refresh tokens
    if payload.get("type") != "access":
        await websocket.close(code=1008)
        return

    await websocket.accept()
    alerter.ws_clients.append(websocket)
    print(f"  [WS] Dashboard client connected ({len(alerter.ws_clients)} total)")
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in alerter.ws_clients:
            alerter.ws_clients.remove(websocket)
        print(f"  [WS] Dashboard client disconnected ({len(alerter.ws_clients)} total)")
