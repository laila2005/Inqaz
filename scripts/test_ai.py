"""
Inqaz -- Post-Training Smoke Test

Verifies the inference pipeline end-to-end using REAL validation images
from the trained datasets — not synthetic colored blobs.

Tests:
  1. SceneNet: one real image per AIDER class (fire/flood/crash/collapsed/normal)
  2. PoseNet:  one real lying + one real upright image from the Silhouettes dataset
  3. Frame buffer: multi-frame confirmation logic

Run AFTER training is complete:
    python scripts/train_scene_net.py
    python scripts/train_pose_net.py --data-dir data/posture

Usage:
    python scripts/test_ai.py
    python scripts/test_ai.py --image path/to/photo.jpg
"""

import sys
import os
import argparse
import io
import time
import random
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cv2

from backend.core.scene_ai import SceneUnderstanding
from backend.core.injury_mode import InjuryDetector
from backend.core.frame_buffer import FrameBuffer

BASE_DIR    = Path(__file__).parent.parent
AIDER_VAL   = BASE_DIR / "data" / "aider" / "val"
POSTURE_VAL = BASE_DIR / "data" / "posture" / "val"
TEST_IMGS   = BASE_DIR / "TestImages"

SCENE_CLASSES = ["fire", "flood", "traffic_accident", "collapsed_building", "normal"]
POSE_CLASSES  = ["lying", "upright", "sitting", "bent"]

RANDOM_SEED = 42


# ── Load real images from val sets ────────────────────────────────────────────
def load_scene_test_images() -> dict:
    """Pick one random real image per AIDER class from the validation set."""
    imgs = {}
    random.seed(RANDOM_SEED)

    if not AIDER_VAL.exists():
        print(f"  [WARN] AIDER val set not found at {AIDER_VAL}")
        print("  Run: python scripts/download_aider.py  to rebuild it.")
        return imgs

    for cls in SCENE_CLASSES:
        cls_dir = AIDER_VAL / cls
        if not cls_dir.exists():
            continue
        candidates = list(cls_dir.glob("*.[jp][pn][g]")) + list(cls_dir.glob("*.jpeg"))
        if not candidates:
            continue
        picked = random.choice(candidates)
        img = cv2.imread(str(picked))
        if img is not None:
            imgs[f"aider:{cls}"] = img

    return imgs


def load_pose_test_images() -> dict:
    """Pick one random real image per pose class from the Silhouettes val set."""
    imgs = {}
    random.seed(RANDOM_SEED)

    if not POSTURE_VAL.exists():
        print(f"  [WARN] Posture val set not found at {POSTURE_VAL}")
        return imgs

    for cls in POSE_CLASSES:
        cls_dir = POSTURE_VAL / cls
        if not cls_dir.exists():
            continue
        candidates = list(cls_dir.glob("*.[jp][pn][g]")) + list(cls_dir.glob("*.jpeg"))
        if not candidates:
            continue
        picked = random.choice(candidates)
        img = cv2.imread(str(picked))
        if img is not None:
            imgs[cls] = img

    return imgs


# ── Pretty Print ──────────────────────────────────────────────────────────────
def print_scene_result(name: str, result: dict, elapsed_ms: float):
    print(f"\n  {'='*58}")
    print(f"  TEST: {name.upper()}")
    print(f"  {'='*58}")
    print(f"  Expected class : {name.split(':')[1] if ':' in name else '?'}")
    print(f"  Prediction     : {result['top_prediction']}")
    correct = (name.split(':')[1] if ':' in name else '') == result['top_prediction']
    print(f"  Confidence     : {result['top_confidence']:.1f}%   {'[CORRECT]' if correct else '[WRONG class]'}")
    print(f"  Severity       : {result['severity_score']}/100")
    print(f"  Tier           : {result['tier']}")
    print(f"  Dispatch?      : {result['requires_dispatch']}")
    print(f"\n  Class Scores:")
    for cls, score in sorted(result["all_scores"].items(), key=lambda x: -x[1]):
        bar = "#" * int(score / 2) + "." * (50 - int(score / 2))
        marker = " <--" if cls == result["top_prediction"] else ""
        print(f"    {cls:<22} [{bar}] {score:5.1f}%{marker}")
    print(f"  Inference time : {elapsed_ms:.0f}ms")


def print_pose_result(cls: str, result: dict, elapsed_ms: float):
    correct = result["pose_class"] == cls
    print(f"\n  Pose Test [{cls.upper()}]")
    print(f"    Expected  : {cls}")
    print(f"    Predicted : {result['pose_class']}   {'[CORRECT]' if correct else '[WRONG]'}")
    print(f"    Confidence: {result['pose_confidence']*100:.1f}%")
    print(f"    Urgency   : {result['urgency']}")
    print(f"    Inference : {elapsed_ms:.0f}ms")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Inqaz post-training smoke test")
    parser.add_argument("--image", type=str, default=None,
                        help="Optional path to a custom image to classify")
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

    # ── Scene Tests (real AIDER val images) ──────────────────────────────────
    print("\n--- Scene Classification Tests (real AIDER validation images) ---")
    scene_images = load_scene_test_images()

    if args.image:
        img = cv2.imread(args.image)
        if img is not None:
            scene_images[f"custom:{os.path.basename(args.image)}"] = img
        else:
            print(f"  WARNING: Could not load image: {args.image}")

    if not scene_images:
        print("  [SKIP] No scene images available — run download_aider.py first.")
    else:
        correct_count = 0
        for name, img in scene_images.items():
            t0 = time.time()
            result = scene_ai.classify_scene(img, mode="crash")
            elapsed = (time.time() - t0) * 1000
            print_scene_result(name, result, elapsed)
            expected = name.split(":")[1] if ":" in name else None
            if expected and result["top_prediction"] == expected:
                correct_count += 1

        if scene_images and all(":" in k for k in scene_images):
            n = len(scene_images)
            print(f"\n  Scene accuracy on test sample: {correct_count}/{n}  "
                  f"({correct_count/n*100:.0f}%)")

    # ── Pose Tests (real Silhouettes val images) ──────────────────────────────
    print("\n\n--- Pose Estimation Tests (real Silhouettes validation images) ---")
    pose_images = load_pose_test_images()

    if not pose_images:
        print("  [SKIP] No posture images available — run download_posture_dataset.py first.")
    else:
        correct_count = 0
        for cls, img in pose_images.items():
            t0 = time.time()
            result = pose_ai.analyze_photo(img)
            elapsed = (time.time() - t0) * 1000
            print_pose_result(cls, result, elapsed)
            if result["pose_class"] == cls:
                correct_count += 1
        n = len(pose_images)
        print(f"\n  Pose accuracy on test sample: {correct_count}/{n}  "
              f"({correct_count/n*100:.0f}%)")

    # ── Multi-Frame Buffer Test ───────────────────────────────────────────────
    print("\n\n--- Multi-Frame Buffer Validation ---")
    # Use the traffic_accident val image if available, else first available
    buffer_img = scene_images.get("aider:traffic_accident")
    if buffer_img is None:
        buffer_img = next(iter(scene_images.values()), None)
    if buffer_img is not None:
        for i in range(5):
            r = scene_ai.classify_scene(buffer_img, mode="crash")
            validated = buffer.add_crash_result(r)
            status = validated.get("multi_frame_status", "?")
            confirmed = validated.get("confirmed_emergency", False)
            print(f"  Frame {i+1}/5 | Status={status} | Confirmed={confirmed}")
            if confirmed:
                print("  >> Emergency confirmed by multi-frame validation!")
                break
    else:
        print("  [SKIP] No image available for buffer test.")

    print("\n" + "="*62)
    print("  SMOKE TEST COMPLETE")
    print("="*62 + "\n")


if __name__ == "__main__":
    main()
