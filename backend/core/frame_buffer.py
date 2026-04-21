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
            buffer_size: Number of recent frames to keep in memory.
            confirmation_threshold: Minimum number of consecutive danger frames 
                                    required before confirming a real emergency.
        """
        self.buffer_size = buffer_size
        self.confirmation_threshold = confirmation_threshold
        self.crash_buffer = deque(maxlen=buffer_size)
        self.injury_buffer = deque(maxlen=buffer_size)

    def add_crash_result(self, result: Dict) -> Dict:
        """
        Add a crash analysis result to the buffer and evaluate temporal consistency.
        Returns the result enriched with multi-frame validation status.
        """
        self.crash_buffer.append(result)
        return self._evaluate(result, self.crash_buffer)

    def add_injury_result(self, result: Dict) -> Dict:
        """
        Add an injury analysis result to the buffer and evaluate temporal consistency.
        Returns the result enriched with multi-frame validation status.
        """
        self.injury_buffer.append(result)
        return self._evaluate(result, self.injury_buffer)

    def _evaluate(self, current_result: Dict, buffer: deque) -> Dict:
        """
        Evaluate the buffer to determine if the emergency is confirmed.
        """
        if len(buffer) < 2:
            # Not enough data yet — report current result but mark unconfirmed
            current_result["multi_frame_status"] = "COLLECTING_DATA"
            current_result["frames_analyzed"] = len(buffer)
            current_result["confirmed_emergency"] = False
            return current_result

        # Count how many of the recent frames detected danger
        danger_count = sum(
            1 for r in buffer
            if r.get("requires_dispatch", False) and r.get("top_prediction", "SAFE") != "SAFE"
        )

        # Calculate average severity across the buffer
        avg_severity = sum(r.get("severity_score", 0) for r in buffer) / len(buffer)

        # Determine the dominant prediction across the buffer
        predictions = [r.get("top_prediction", "SAFE") for r in buffer]
        dominant = max(set(predictions), key=predictions.count)

        confirmed = danger_count >= self.confirmation_threshold
        
        current_result["multi_frame_status"] = "EMERGENCY_CONFIRMED" if confirmed else "MONITORING"
        current_result["frames_analyzed"] = len(buffer)
        current_result["danger_frame_count"] = danger_count
        current_result["average_severity"] = round(avg_severity, 1)
        current_result["dominant_prediction"] = dominant
        current_result["confirmed_emergency"] = confirmed

        return current_result

    def reset(self):
        """Clear both buffers (e.g., after a dispatch is sent)."""
        self.crash_buffer.clear()
        self.injury_buffer.clear()
