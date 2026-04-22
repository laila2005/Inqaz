"""
Multi-Frame Sequence Buffer — Temporal Validation Engine.

In industry-grade emergency systems, a single frame is NEVER trusted.
This buffer stores the last N frames' analysis results and only triggers
a dispatch when the AI consistently detects danger across multiple consecutive frames.

This prevents:
- Single-frame glitches from causing false alarms (camera noise, lens flare)
- Momentary occlusions (hand in front of camera) from triggering ambulances
- Brief visual artifacts from network compression
"""

from collections import deque
from typing import Dict, Optional


class FrameBuffer:
    """
    Temporal validation buffer that requires consistent AI predictions
    across multiple frames before confirming an emergency.
    """

    def __init__(self, buffer_size: int = 5, confirmation_threshold: int = 3):
        """
        Args:
            buffer_size:             Number of recent frames to keep in memory.
            confirmation_threshold:  Minimum number of frames that must flag danger
                                     before confirming a real emergency.
        """
        self.buffer_size           = buffer_size
        self.confirmation_threshold = confirmation_threshold
        self.crash_buffer  = deque(maxlen=buffer_size)
        self.injury_buffer = deque(maxlen=buffer_size)

    def add_crash_result(self, result: Dict) -> Dict:
        """
        Add a crash/scene analysis result and evaluate temporal consistency.
        Danger is determined by requires_dispatch + top_prediction != 'normal'.
        Returns the result enriched with multi-frame validation fields.
        """
        self.crash_buffer.append(result)
        return self._evaluate_scene(result, self.crash_buffer)

    def add_injury_result(self, result: Dict) -> Dict:
        """
        Add a pose/injury analysis result and evaluate temporal consistency.
        Danger is determined by requires_dispatch OR urgency in (CRITICAL, MEDIUM).
        Returns the result enriched with multi-frame validation fields.
        """
        self.injury_buffer.append(result)
        return self._evaluate_injury(result, self.injury_buffer)

    # ── Scene evaluation (crash/fire/flood) ───────────────────────────────────

    def _evaluate_scene(self, current: Dict, buffer: deque) -> Dict:
        if len(buffer) < 2:
            current["multi_frame_status"]  = "COLLECTING_DATA"
            current["frames_analyzed"]     = len(buffer)
            current["confirmed_emergency"] = False
            return current

        danger_count = sum(
            1 for r in buffer
            if r.get("requires_dispatch", False)
            and r.get("top_prediction", "normal") != "normal"
        )

        avg_severity = sum(r.get("severity_score", 0) for r in buffer) / len(buffer)
        predictions  = [r.get("top_prediction", "normal") for r in buffer]
        dominant     = max(set(predictions), key=predictions.count)
        confirmed    = danger_count >= self.confirmation_threshold

        current["multi_frame_status"]   = "EMERGENCY_CONFIRMED" if confirmed else "MONITORING"
        current["frames_analyzed"]      = len(buffer)
        current["danger_frame_count"]   = danger_count
        current["average_severity"]     = round(avg_severity, 1)
        current["dominant_prediction"]  = dominant
        current["confirmed_emergency"]  = confirmed
        return current

    # ── Injury evaluation (pose) ──────────────────────────────────────────────

    def _evaluate_injury(self, current: Dict, buffer: deque) -> Dict:
        if len(buffer) < 2:
            current["multi_frame_status"]  = "COLLECTING_DATA"
            current["frames_analyzed"]     = len(buffer)
            current["confirmed_emergency"] = False
            return current

        # A frame is "dangerous" if urgency is CRITICAL or MEDIUM (or requires_dispatch)
        def is_danger(r: Dict) -> bool:
            if r.get("requires_dispatch", False):
                return True
            return r.get("urgency", "SAFE") in ("CRITICAL", "MEDIUM")

        danger_count = sum(1 for r in buffer if is_danger(r))

        avg_immobility = sum(r.get("immobility_score", 0.0) for r in buffer) / len(buffer)
        poses          = [r.get("pose_class", "upright") for r in buffer]
        dominant_pose  = max(set(poses), key=poses.count)
        urgencies      = [r.get("urgency", "SAFE") for r in buffer]
        dominant_urgency = max(set(urgencies), key=urgencies.count)
        confirmed      = danger_count >= self.confirmation_threshold

        current["multi_frame_status"]    = "EMERGENCY_CONFIRMED" if confirmed else "MONITORING"
        current["frames_analyzed"]       = len(buffer)
        current["danger_frame_count"]    = danger_count
        current["average_immobility"]    = round(avg_immobility, 2)
        current["dominant_pose"]         = dominant_pose
        current["dominant_urgency"]      = dominant_urgency
        current["confirmed_emergency"]   = confirmed
        return current

    def reset(self):
        """Clear both buffers (e.g., after a dispatch is sent)."""
        self.crash_buffer.clear()
        self.injury_buffer.clear()
