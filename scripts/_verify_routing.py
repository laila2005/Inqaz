"""Verify all dispatch routing keys match model output values."""
import sys
sys.path.insert(0, ".")
from backend.moi_integration.alert_system import SCENE_DISPATCH, INJURY_DISPATCH

scene_classes = ["fire", "flood", "traffic_accident", "collapsed_building", "normal"]
for cls in scene_classes:
    assert cls in SCENE_DISPATCH, f"MISSING scene dispatch key: {cls}"
    print(f"  SCENE [{cls}] -> {SCENE_DISPATCH[cls]['priority']}")

urgency_levels = ["CRITICAL", "MEDIUM", "LOW", "SAFE"]
for u in urgency_levels:
    assert u in INJURY_DISPATCH, f"MISSING injury dispatch key: {u}"
    print(f"  INJURY [{u}] -> {INJURY_DISPATCH[u]['priority']}")

print()
print("[OK] All dispatch routing keys verified.")
