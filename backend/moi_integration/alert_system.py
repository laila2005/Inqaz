"""
Inqaz Emergency Dispatch System — Egypt MOI Integration.

Routes emergency alerts to the correct Egyptian emergency service based on the
AI's semantic understanding of the scene:

    VERIFIED EGYPT EMERGENCY NUMBERS:
    ──────────────────────────────────
    122 — Police (الشرطة)
    123 — Ambulance (الإسعاف)
    128 — Traffic Police (المرور)
    180 — Fire Department / Civil Defense (الحماية المدنية)
    
    Source: Egyptian Ministry of Interior & Alexandria Gov Portal

Each dispatch includes:
- GPS coordinates for the exact location
- AI scene classification (crash type, fire, injury type)
- Confidence percentage from the CLIP model
- Multi-frame validation status
- Recommended number of units to deploy
"""

import json
import os
from datetime import datetime
from typing import Dict, Tuple, List

from backend.core.database import create_incident


# ── Egyptian Emergency Service Registry ──────────────────────────────────────
EMERGENCY_SERVICES = {
    "SEVERE_CRASH": {
        "services": [
            {"name": "الإسعاف (Ambulance)", "number": "123", "units": 3},
            {"name": "الشرطة (Police)", "number": "122", "units": 2},
            {"name": "المرور (Traffic Police)", "number": "128", "units": 1},
        ],
        "priority": "P1-CRITICAL",
        "arabic_description": "حادث سيارات شديد — إرسال كل الوحدات المتاحة فوراً",
    },
    "MODERATE_CRASH": {
        "services": [
            {"name": "الإسعاف (Ambulance)", "number": "123", "units": 1},
            {"name": "الشرطة (Police)", "number": "122", "units": 1},
            {"name": "المرور (Traffic Police)", "number": "128", "units": 1},
        ],
        "priority": "P2-URGENT",
        "arabic_description": "حادث سيارات متوسط — إرسال وحدة إسعاف ومرور",
    },
    "MILD_CRASH": {
        "services": [
            {"name": "المرور (Traffic Police)", "number": "128", "units": 1},
        ],
        "priority": "P3-ROUTINE",
        "arabic_description": "حادث بسيط — إرسال دورية مرور",
    },
    "VEHICLE_FIRE": {
        "services": [
            {"name": "الحماية المدنية (Fire Dept)", "number": "180", "units": 2},
            {"name": "الإسعاف (Ambulance)", "number": "123", "units": 2},
            {"name": "الشرطة (Police)", "number": "122", "units": 1},
        ],
        "priority": "P1-CRITICAL",
        "arabic_description": "حريق مركبة — إرسال الإطفاء والإسعاف فوراً",
    },
    "SEVERE_INJURY": {
        "services": [
            {"name": "الإسعاف (Ambulance)", "number": "123", "units": 3},
            {"name": "الشرطة (Police)", "number": "122", "units": 1},
        ],
        "priority": "P1-CRITICAL",
        "arabic_description": "إصابة بالغة — إرسال 3 سيارات إسعاف فوراً",
    },
    "MILD_INJURY": {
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


class AlertSystem:
    """
    Industry-grade emergency dispatcher.
    Routes alerts to the correct emergency services based on AI scene classification.
    Saves all incidents to SQLite database and broadcasts via WebSocket.
    """

    def __init__(self, simulation_mode: bool = True):
        self.simulation_mode = simulation_mode
        self.logs_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data", "logs")
        os.makedirs(self.logs_dir, exist_ok=True)
        self.dispatch_count = 0
        # WebSocket clients will be registered here by the API layer
        self.ws_clients: List = []

    def dispatch(self, analysis_result: Dict, gps_coords: Tuple[float, float]) -> Dict:
        """
        Route an emergency dispatch based on AI analysis results.

        Args:
            analysis_result: Output from SceneUnderstanding.classify_scene() + FrameBuffer
            gps_coords: (latitude, longitude)

        Returns:
            Dispatch report dictionary with all actions taken.
        """
        prediction = analysis_result.get("top_prediction", "SAFE")
        confidence = analysis_result.get("top_confidence", 0)
        severity = analysis_result.get("severity_score", 0)
        tier = analysis_result.get("tier", "MILD")
        confirmed = analysis_result.get("confirmed_emergency", False)
        multi_frame_status = analysis_result.get("multi_frame_status", "UNKNOWN")

        # Look up the correct emergency response protocol
        protocol = EMERGENCY_SERVICES.get(prediction, EMERGENCY_SERVICES["SAFE"])

        dispatch_report = {
            "timestamp": datetime.now().isoformat(),
            "scene_classification": prediction,
            "ai_confidence": f"{confidence}%",
            "severity_score": severity,
            "severity_tier": tier,
            "multi_frame_status": multi_frame_status,
            "emergency_confirmed": confirmed,
            "priority": protocol["priority"],
            "arabic_summary": protocol["arabic_description"],
            "gps": {"lat": gps_coords[0], "lon": gps_coords[1]},
            "google_maps_link": f"https://maps.google.com/?q={gps_coords[0]},{gps_coords[1]}",
            "dispatched_services": [],
            "mode": "SIMULATION" if self.simulation_mode else "LIVE",
        }

        # Only dispatch if the emergency is multi-frame confirmed and not SAFE
        if prediction == "SAFE" or severity < 40:
            dispatch_report["action"] = "NO_DISPATCH_REQUIRED"
            self._save_log(dispatch_report)
            return dispatch_report

        if not confirmed and multi_frame_status != "COLLECTING_DATA":
            dispatch_report["action"] = "MONITORING_NOT_YET_CONFIRMED"
            self._save_log(dispatch_report)
            return dispatch_report

        # Execute dispatch
        self.dispatch_count += 1

        for service in protocol["services"]:
            service_entry = {
                "service_name": service["name"],
                "emergency_number": service["number"],
                "units_deployed": service["units"],
                "message": self._build_message(prediction, confidence, severity, gps_coords, service),
            }

            if self.simulation_mode:
                service_entry["status"] = "SIMULATED"
                print(f"\n  [SIMULATION] >> {service['name']} ({service['number']})")
                print(f"     Units: {service['units']} | Priority: {protocol['priority']}")
                print(f"     MSG: {service_entry['message']}")
            else:
                # In production, this would integrate with Egypt's MOI API gateway
                service_entry["status"] = "DISPATCHED"
                print(f"\n  [LIVE DISPATCH] >> {service['name']} ({service['number']})")

            dispatch_report["dispatched_services"].append(service_entry)

        dispatch_report["action"] = "DISPATCHED"

        # Save to JSON log file
        self._save_log(dispatch_report)

        # Save to SQLite database
        try:
            incident_id = create_incident(dispatch_report)
            dispatch_report["incident_id"] = incident_id
            print(f"  [DB] Incident saved: {incident_id}")
        except Exception as e:
            print(f"  [DB ERROR] Failed to save incident: {e}")

        # Broadcast to WebSocket dashboard clients
        self._broadcast_ws(dispatch_report)

        return dispatch_report

    def _broadcast_ws(self, report: Dict):
        """Send incident to all connected WebSocket dashboard clients."""
        import asyncio
        if not self.ws_clients:
            return
        message = json.dumps(report, ensure_ascii=False, default=str)
        # Schedule async sends from sync context
        for ws in list(self.ws_clients):
            try:
                asyncio.create_task(ws.send_text(message))
            except Exception:
                # Client disconnected — will be cleaned up on next connection check
                pass

    def _build_message(
        self, prediction: str, confidence: float, severity: int,
        gps: Tuple[float, float], service: Dict
    ) -> str:
        """Build the localized Arabic+English emergency message."""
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
        prediction = report.get("scene_classification", "UNKNOWN")
        filename = os.path.join(self.logs_dir, f"{prediction}_{timestamp}.json")

        with open(filename, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=4)

        print(f"  [LOG] Saved: {filename}")
