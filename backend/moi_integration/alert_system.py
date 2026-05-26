"""
Inqaz Emergency Dispatch System — Egypt MOI Integration.

Routes emergency alerts to the correct Egyptian emergency service based on the
AI's semantic understanding of the scene.

    VERIFIED EGYPT EMERGENCY NUMBERS:
    ──────────────────────────────────
    122 — Police (الشرطة)
    123 — Ambulance (الإسعاف)
    128 — Traffic Police (المرور)
    180 — Fire Department / Civil Defense (الحماية المدنية)

    Source: Egyptian Ministry of Interior & Alexandria Gov Portal

Maps:
    Scene predictions  -> crash dispatch protocols
    Pose urgency tiers -> injury dispatch protocols
"""

import json
import os
import asyncio
from datetime import datetime
from typing import Dict, Tuple, List

from backend.core.database import create_incident


# ── Egyptian Emergency Service Registry ──────────────────────────────────────

# Keyed by the scene_class names that InqazSceneNet produces
SCENE_DISPATCH = {
    "fire": {
        "services": [
            {"name": "الحماية المدنية (Fire Dept)", "number": "180", "units": 2},
            {"name": "الإسعاف (Ambulance)",          "number": "123", "units": 2},
            {"name": "الشرطة (Police)",               "number": "122", "units": 1},
        ],
        "priority": "P1-CRITICAL",
        "arabic_description": "حريق — إرسال الإطفاء والإسعاف فوراً",
    },
    "collapsed_building": {
        "services": [
            {"name": "الحماية المدنية (Civil Defense)", "number": "180", "units": 3},
            {"name": "الإسعاف (Ambulance)",              "number": "123", "units": 3},
            {"name": "الشرطة (Police)",                  "number": "122", "units": 2},
        ],
        "priority": "P1-CRITICAL",
        "arabic_description": "انهيار مبنى — إرسال الحماية المدنية وكل الوحدات المتاحة",
    },
    "traffic_accident": {
        "services": [
            {"name": "الإسعاف (Ambulance)",          "number": "123", "units": 2},
            {"name": "المرور (Traffic Police)",       "number": "128", "units": 1},
            {"name": "الشرطة (Police)",               "number": "122", "units": 1},
        ],
        "priority": "P2-URGENT",
        "arabic_description": "حادث سيارات — إرسال إسعاف ومرور",
    },
    "flood": {
        "services": [
            {"name": "الحماية المدنية (Civil Defense)", "number": "180", "units": 2},
            {"name": "الإسعاف (Ambulance)",              "number": "123", "units": 1},
        ],
        "priority": "P2-URGENT",
        "arabic_description": "فيضان — إرسال الحماية المدنية",
    },
    "normal": {
        "services": [],
        "priority": "NONE",
        "arabic_description": "الوضع آمن — لا حاجة لتدخل",
    },
}

# Keyed by urgency level that InqazPoseNet produces
INJURY_DISPATCH = {
    "CRITICAL": {
        "services": [
            {"name": "الإسعاف (Ambulance)", "number": "123", "units": 3},
            {"name": "الشرطة (Police)",      "number": "122", "units": 1},
        ],
        "priority": "P1-CRITICAL",
        "arabic_description": "إصابة بالغة / شخص مستلقٍ — إرسال 3 سيارات إسعاف فوراً",
    },
    "MEDIUM": {
        "services": [
            {"name": "الإسعاف (Ambulance)", "number": "123", "units": 1},
        ],
        "priority": "P2-URGENT",
        "arabic_description": "إصابة متوسطة — إرسال وحدة إسعاف",
    },
    "LOW": {
        "services": [
            {"name": "الإسعاف (Ambulance)", "number": "123", "units": 1},
        ],
        "priority": "P3-ROUTINE",
        "arabic_description": "إصابة بسيطة — إرسال وحدة إسعاف واحدة",
    },
    "SAFE": {
        "services": [],
        "priority": "NONE",
        "arabic_description": "الوضع آمن — لا حاجة لتدخل",
    },
}

# Keep legacy alias for any external code that referenced it
EMERGENCY_SERVICES = SCENE_DISPATCH


class AlertSystem:
    """
    Industry-grade emergency dispatcher.
    Routes alerts to the correct services based on AI scene/pose classification.
    Saves confirmed dispatches to SQLite and broadcasts via WebSocket.
    """

    def __init__(self, simulation_mode: bool = True):
        self.simulation_mode = simulation_mode
        self.logs_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data", "logs")
        os.makedirs(self.logs_dir, exist_ok=True)
        self.dispatch_count = 0
        self.ws_clients: List = []

    # ── Scene / Crash Dispatch ────────────────────────────────────────────────

    def dispatch(self, analysis_result: Dict, gps_coords: Tuple[float, float], image_base64: str = "") -> Dict:
        """
        Route an emergency dispatch based on InqazSceneNet results.

        Args:
            analysis_result: Output from SceneUnderstanding.classify_scene() + FrameBuffer
            gps_coords: (latitude, longitude)
            image_base64: Optional base64 encoded incident image frame
        """
        prediction = analysis_result.get("top_prediction", "normal")
        confidence = analysis_result.get("top_confidence", 0)
        severity   = analysis_result.get("severity_score", 0)
        tier       = analysis_result.get("tier", "MILD")
        confirmed  = analysis_result.get("confirmed_emergency", False)
        mf_status  = analysis_result.get("multi_frame_status", "UNKNOWN")

        protocol = SCENE_DISPATCH.get(prediction, SCENE_DISPATCH["normal"])

        report = self._build_report(
            scene_type=prediction,
            confidence=confidence,
            severity=severity,
            tier=tier,
            confirmed=confirmed,
            mf_status=mf_status,
            gps_coords=gps_coords,
            protocol=protocol,
            image_base64=image_base64,
        )
        report["mci_triage"] = {"red": 0, "yellow": 0, "green": 0, "black": 0}

        if prediction == "normal" or severity < 40:
            report["action"] = "NO_DISPATCH_REQUIRED"
            return report

        if not confirmed and mf_status != "COLLECTING_DATA":
            report["action"] = "MONITORING_NOT_YET_CONFIRMED"
            return report

        return self._execute_dispatch(report, protocol, prediction, confidence, severity, gps_coords)

    # ── Injury / Pose Dispatch ────────────────────────────────────────────────

    def dispatch_injury(self, analysis_result: Dict, gps_coords: Tuple[float, float], image_base64: str = "") -> Dict:
        """
        Route an emergency dispatch based on InqazPoseNet results.

        Args:
            analysis_result: Output from InjuryDetector.analyze_photo() + FrameBuffer
            gps_coords: (latitude, longitude)
            image_base64: Optional base64 encoded incident image frame
        """
        urgency    = analysis_result.get("urgency", "SAFE")
        pose_class = analysis_result.get("pose_class", "upright")
        confidence = round(analysis_result.get("pose_confidence", 0) * 100, 1)
        confirmed  = analysis_result.get("confirmed_emergency", False)
        mf_status  = analysis_result.get("multi_frame_status", "UNKNOWN")

        # Map urgency to a synthetic severity score (for the database and dashboard)
        severity_map = {"CRITICAL": 90, "MEDIUM": 55, "LOW": 30, "SAFE": 0}
        severity = severity_map.get(urgency, 0)

        protocol = INJURY_DISPATCH.get(urgency, INJURY_DISPATCH["SAFE"])

        report = self._build_report(
            scene_type=f"injury:{pose_class}",
            confidence=confidence,
            severity=severity,
            tier=urgency,
            confirmed=confirmed,
            mf_status=mf_status,
            gps_coords=gps_coords,
            protocol=protocol,
            image_base64=image_base64,
        )
        report["mci_triage"] = analysis_result.get("mci_triage", {"red": 0, "yellow": 0, "green": 0, "black": 0})

        if urgency == "SAFE":
            report["action"] = "NO_DISPATCH_REQUIRED"
            return report

        if not confirmed and mf_status != "COLLECTING_DATA":
            report["action"] = "MONITORING_NOT_YET_CONFIRMED"
            return report

        return self._execute_dispatch(report, protocol, f"injury:{pose_class}", confidence, severity, gps_coords)

    # ── Internal Helpers ──────────────────────────────────────────────────────

    def _build_report(
        self, scene_type, confidence, severity, tier, confirmed,
        mf_status, gps_coords, protocol, image_base64: str = ""
    ) -> Dict:
        return {
            "timestamp":           datetime.now().isoformat(),
            "scene_classification": scene_type,
            "ai_confidence":       f"{confidence}%",
            "severity_score":      severity,
            "severity_tier":       tier,
            "multi_frame_status":  mf_status,
            "emergency_confirmed": confirmed,
            "priority":            protocol["priority"],
            "arabic_summary":      protocol["arabic_description"],
            "gps":                 {"lat": gps_coords[0], "lon": gps_coords[1]},
            "google_maps_link":    f"https://maps.google.com/?q={gps_coords[0]},{gps_coords[1]}",
            "dispatched_services": [],
            "mode":                "SIMULATION" if self.simulation_mode else "LIVE",
            "image_base64":        image_base64,
        }

    def _execute_dispatch(
        self, report, protocol, prediction, confidence, severity, gps_coords
    ) -> Dict:
        self.dispatch_count += 1

        for service in protocol["services"]:
            entry = {
                "service_name":     service["name"],
                "emergency_number": service["number"],
                "units_deployed":   service["units"],
                "message":          self._build_message(prediction, confidence, severity, gps_coords, service),
                "status":           "SIMULATED" if self.simulation_mode else "DISPATCHED",
            }

            mode_label = "[SIMULATION]" if self.simulation_mode else "[LIVE DISPATCH]"
            print(f"\n  {mode_label} >> {service['name']} ({service['number']})")
            print(f"     Units: {service['units']} | Priority: {protocol['priority']}")

            report["dispatched_services"].append(entry)

        report["action"] = "DISPATCHED"

        # Save to JSON log file (only actual dispatches, not monitoring events)
        self._save_log(report)

        # Save to SQLite database
        try:
            incident_id = create_incident(report)
            report["incident_id"] = incident_id
            print(f"  [DB] Incident saved: {incident_id}")
        except Exception as e:
            print(f"  [DB ERROR] Failed to save incident: {e}")

        # Broadcast to WebSocket dashboard clients (async-safe)
        self._broadcast_ws(report)

        return report

    def _broadcast_ws(self, report: Dict):
        """Send incident to all connected WebSocket dashboard clients."""
        if not self.ws_clients:
            return
        message = json.dumps(report, ensure_ascii=False, default=str)
        loop = None
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            pass

        for ws in list(self.ws_clients):
            try:
                if loop and loop.is_running():
                    asyncio.ensure_future(ws.send_text(message))
                else:
                    # FastAPI's background thread context — schedule safely
                    asyncio.run_coroutine_threadsafe(ws.send_text(message), loop) if loop else None
            except Exception:
                pass

    def _build_message(
        self, prediction: str, confidence: float, severity: int,
        gps: Tuple[float, float], service: Dict
    ) -> str:
        return (
            f"Inqaz EMERGENCY ALERT\n"
            f"Type: {prediction}\n"
            f"Confidence: {confidence}%\n"
            f"Severity: {severity}/100\n"
            f"Location: https://maps.google.com/?q={gps[0]},{gps[1]}\n"
            f"Units Required: {service['units']} {service['name']}\n"
            f"Source: Inqaz AI System"
        )

    def _save_log(self, report: Dict):
        """Persist the dispatch report as a JSON log file."""
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        prediction = report.get("scene_classification", "UNKNOWN").replace(":", "_")
        filename = os.path.join(self.logs_dir, f"{prediction}_{timestamp}.json")
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=4)
        print(f"  [LOG] Saved: {filename}")
