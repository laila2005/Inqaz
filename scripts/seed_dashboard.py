"""
Seed the dashboard with sample incidents for testing.
Run this once to populate the database with realistic test data.
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.core.database import create_incident, init_db

init_db()

# Realistic test incidents
test_incidents = [
    {
        "timestamp": "2026-04-15T22:30:15",
        "scene_classification": "SEVERE_CRASH",
        "ai_confidence": "87.2%",
        "severity_score": 89,
        "severity_tier": "SEVERE",
        "priority": "P1-CRITICAL",
        "arabic_summary": "حادث سيارات شديد — إرسال كل الوحدات المتاحة فوراً",
        "gps": {"lat": 30.0626, "lon": 31.2497},  # Tahrir Square
        "google_maps_link": "https://maps.google.com/?q=30.0626,31.2497",
        "dispatched_services": [
            {"service_name": "الإسعاف (Ambulance)", "emergency_number": "123", "units_deployed": 3, "status": "SIMULATED"},
            {"service_name": "الشرطة (Police)", "emergency_number": "122", "units_deployed": 2, "status": "SIMULATED"},
        ],
        "mode": "SIMULATION",
        "mci_triage": {"red": 2, "yellow": 1, "green": 4, "black": 1},
    },
    {
        "timestamp": "2026-04-15T23:15:42",
        "scene_classification": "VEHICLE_FIRE",
        "ai_confidence": "94.8%",
        "severity_score": 96,
        "severity_tier": "SEVERE",
        "priority": "P1-CRITICAL",
        "arabic_summary": "حريق مركبة — إرسال الإطفاء والإسعاف فوراً",
        "gps": {"lat": 31.2001, "lon": 29.9187},  # Alexandria
        "google_maps_link": "https://maps.google.com/?q=31.2001,29.9187",
        "dispatched_services": [
            {"service_name": "الحماية المدنية (Fire Dept)", "emergency_number": "180", "units_deployed": 2, "status": "SIMULATED"},
            {"service_name": "الإسعاف (Ambulance)", "emergency_number": "123", "units_deployed": 2, "status": "SIMULATED"},
        ],
        "mode": "SIMULATION",
    },
    {
        "timestamp": "2026-04-16T00:05:18",
        "scene_classification": "MODERATE_CRASH",
        "ai_confidence": "62.5%",
        "severity_score": 55,
        "severity_tier": "MEDIUM",
        "priority": "P2-URGENT",
        "arabic_summary": "حادث سيارات متوسط — إرسال وحدة إسعاف ومرور",
        "gps": {"lat": 30.0444, "lon": 31.2357},  # Cairo center
        "google_maps_link": "https://maps.google.com/?q=30.0444,31.2357",
        "dispatched_services": [
            {"service_name": "الإسعاف (Ambulance)", "emergency_number": "123", "units_deployed": 1, "status": "SIMULATED"},
            {"service_name": "المرور (Traffic Police)", "emergency_number": "128", "units_deployed": 1, "status": "SIMULATED"},
        ],
        "mode": "SIMULATION",
    },
    {
        "timestamp": "2026-04-16T00:30:55",
        "scene_classification": "SEVERE_INJURY",
        "ai_confidence": "78.3%",
        "severity_score": 82,
        "severity_tier": "SEVERE",
        "priority": "P1-CRITICAL",
        "arabic_summary": "إصابة بالغة — إرسال 3 سيارات إسعاف فوراً",
        "gps": {"lat": 30.0131, "lon": 31.2089},  # Giza
        "google_maps_link": "https://maps.google.com/?q=30.0131,31.2089",
        "dispatched_services": [
            {"service_name": "الإسعاف (Ambulance)", "emergency_number": "123", "units_deployed": 3, "status": "SIMULATED"},
        ],
        "mode": "SIMULATION",
        "mci_triage": {"red": 1, "yellow": 2, "green": 3, "black": 0},
    },
    {
        "timestamp": "2026-04-16T00:45:10",
        "scene_classification": "MILD_CRASH",
        "ai_confidence": "45.1%",
        "severity_score": 32,
        "severity_tier": "MILD",
        "priority": "P3-ROUTINE",
        "arabic_summary": "حادث بسيط — إرسال دورية مرور",
        "gps": {"lat": 30.0761, "lon": 31.0189},  # 6th October City
        "google_maps_link": "https://maps.google.com/?q=30.0761,31.0189",
        "dispatched_services": [
            {"service_name": "المرور (Traffic Police)", "emergency_number": "128", "units_deployed": 1, "status": "SIMULATED"},
        ],
        "mode": "SIMULATION",
    },
]

print("\n  Seeding dashboard with test incidents...")
for inc in test_incidents:
    inc_id = create_incident(inc)
    print(f"  Created: {inc_id} — {inc['scene_classification']} ({inc['severity_tier']})")

print(f"\n  Done! {len(test_incidents)} incidents seeded.")
print("  Open http://localhost:8000/dashboard to see the data.\n")
