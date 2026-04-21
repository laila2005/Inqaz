"""
Inqaz -- Post-Training Smoke Test

Sends synthetic and real test images to the trained InqazSceneNet model
to verify the backend inference pipeline works end-to-end.

Run AFTER completing training:
    python scripts/train_scene_net.py
    python scripts/train_pose_net.py

Usage:
    python scripts/test_ai.py
    python scripts/test_ai.py --image path/to/photo.jpg
"""

import sys
import os
import argparse
import io
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cv2
import numpy as np

from backend.core.scene_ai import SceneUnderstanding
from backend.core.injury_mode import InjuryDetector
from backend.core.frame_buffer import FrameBuffer


# ── Synthetic Test Images ─────────────────────────────────────────────────────
def make_test_images() -> dict:
    """Generate simple synthetic images for smoke testing the inference pipeline."""
    imgs = {}

    # Bright orange fire-like image
    fire = np.zeros((480, 640, 3), dtype=np.uint8)
    cv2.circle(fire, (320, 300), 150, (0, 80, 220), -1)
    cv2.circle(fire, (320, 260), 100, (0, 140, 255), -1)
    cv2.ellipse(fire, (320, 100), (200, 80), 0, 0, 360, (50, 50, 50), -1)
    imgs["synthetic_fire"] = fire

    # Wrecked-looking gray shapes
    crash = np.ones((480, 640, 3), dtype=np.uint8) * 50
    cv2.fillPoly(crash, [np.array([[100,200],[280,160],[320,280],[180,310]], np.int32)], (160, 160, 160))
    cv2.fillPoly(crash, [np.array([[360,190],[520,210],[480,360],[330,340]], np.int32)], (140, 140, 150))
    for _ in range(20):
        x, y = np.random.randint(50,600), np.random.randint(100,450)
        cv2.circle(crash, (x,y), np.random.randint(3,10), (200,200,200), -1)
    imgs["synthetic_crash"] = crash

    # Plain bright room -- should score 0 (normal)
    room = np.ones((480, 640, 3), dtype=np.uint8) * 200
    cv2.rectangle(room, (50,200), (200,450), (100,80,60), -1)
    cv2.rectangle(room, (420,150), (600,400), (80,60,40), -1)
    imgs["synthetic_normal"] = room

    return imgs


# ── Pretty Print ──────────────────────────────────────────────────────────────
def print_result(name: str, result: dict):
    print(f"\n  {'='*58}")
    print(f"  TEST: {name.upper()}")
    print(f"  {'='*58}")
    print(f"  Prediction  : {result['top_prediction']}")
    print(f"  Confidence  : {result['top_confidence']:.1f}%")
    print(f"  Severity    : {result['severity_score']}/100")
    print(f"  Tier        : {result['tier']}")
    print(f"  Dispatch?   : {result['requires_dispatch']}")
    print(f"\n  Class Scores:")
    for cls, score in sorted(result["all_scores"].items(), key=lambda x: -x[1]):
        bar = "#" * int(score / 2) + "." * (50 - int(score / 2))
        print(f"    {cls:<22} [{bar}] {score:5.1f}%")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Inqaz post-training smoke test")
    parser.add_argument("--image", type=str, default=None,
                        help="Optional path to a real photo to test against")
    args = parser.parse_args()

    print("\n" + "="*62)
    print("  INQAZ AI -- POST-TRAINING SMOKE TEST")
    print("  Models: InqazSceneNet (ResNet-34) + InqazPoseNet (ResNet-34)")
    print("="*62)

    # Load models
    try:
        scene_ai = SceneUnderstanding()
        pose_ai  = InjuryDetector()
    except FileNotFoundError as e:
        print(f"\n  ERROR: {e}")
        sys.exit(1)

    buffer = FrameBuffer(buffer_size=5, confirmation_threshold=3)

    # -- Scene tests (synthetic) --
    test_images = make_test_images()

    if args.image:
        img = cv2.imread(args.image)
        if img is not None:
            test_images[f"real:{os.path.basename(args.image)}"] = img
        else:
            print(f"  WARNING: Could not load image: {args.image}")

    print("\n--- Scene Classification Tests ---")
    for name, img in test_images.items():
        t0 = time.time()
        result = scene_ai.classify_scene(img, mode="crash")
        elapsed = (time.time() - t0) * 1000
        print_result(name, result)
        print(f"  Inference time: {elapsed:.0f}ms")

    # -- Pose test (synthetic person lying down) --
    print("\n\n--- Pose Estimation Test (lying person) ---")
    person = np.ones((480, 640, 3), dtype=np.uint8) * 100
    # Draw a horizontal ellipse to simulate someone lying down
    cv2.ellipse(person, (320, 240), (200, 60), 0, 0, 360, (200, 160, 120), -1)
    cv2.circle(person, (500, 240), 45, (210, 170, 130), -1)
    t0 = time.time()
    pose_result = pose_ai.analyze_photo(person)
    elapsed = (time.time() - t0) * 1000
    print(f"\n  Pose Class   : {pose_result['pose_class']}")
    print(f"  Confidence   : {pose_result['pose_confidence']*100:.1f}%")
    print(f"  Urgency      : {pose_result['urgency']}")
    print(f"  Inference    : {elapsed:.0f}ms")

    # -- Multi-frame buffer test --
    print("\n\n--- Multi-Frame Buffer Validation ---")
    crash_img = test_images["synthetic_crash"]
    for i in range(5):
        r = scene_ai.classify_scene(crash_img, mode="crash")
        validated = buffer.add_crash_result(r)
        status = validated.get("multi_frame_status", "?")
        confirmed = validated.get("confirmed_emergency", False)
        print(f"  Frame {i+1}/5 | Status={status} | Confirmed={confirmed}")
        if confirmed:
            print("  >> Emergency confirmed by multi-frame validation!")
            break

    print("\n" + "="*62)
    print("  SMOKE TEST COMPLETE")
    print("="*62 + "\n")


if __name__ == "__main__":
    main()
