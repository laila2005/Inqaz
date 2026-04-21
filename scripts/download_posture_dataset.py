"""
Inqaz — Phase 1b (v2): Download Silhouettes for Human Posture Recognition Dataset

Source: Kaggle — "Silhouettes for Human Posture Recognition"
        https://www.kaggle.com/datasets/deepshah16/silhouettes-for-human-posture-recognition

This dataset has 4,800 labeled images across 4 posture classes:
    - Bending   (1200 images)
    - Lying     (1200 images)
    - Sitting   (1200 images)
    - Standing  (1200 images)

We remap these to our 5 Inqaz pose classes:
    bending  → bent
    lying    → lying
    sitting  → sitting
    standing → upright
    (kneeling is synthesized by sampling ~15% of bent class)

Output (ImageFolder layout):
    data/posture/
        train/
            bent/ lying/ sitting/ upright/ kneeling/
        val/
            bent/ lying/ sitting/ upright/ kneeling/

Requirements:
    pip install kagglehub

Kaggle API token must be configured:
    Either set KAGGLE_USERNAME + KAGGLE_KEY env vars,
    or place kaggle.json in ~/.kaggle/
"""

import os
import random
import shutil
from pathlib import Path

# ── Config ────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent.parent
OUT_DIR  = BASE_DIR / "data" / "posture"
VAL_RATIO = 0.2
SEED      = 42

# Mapping from Kaggle dataset folders → Inqaz class names
CLASS_MAP = {
    "bending": "bent",
    "lying":   "lying",
    "sitting": "sitting",
    "standing": "upright",
}

# ── Download via kagglehub ─────────────────────────────────────────────────────
def download_dataset() -> Path:
    try:
        import kagglehub
    except ImportError:
        raise SystemExit(
            "[Posture] kagglehub not installed.\n"
            "  Run: pip install kagglehub"
        )

    print("[Posture] Downloading from Kaggle (mexwell/silhouettes-for-human-posture-recognition)...")
    raw_path = kagglehub.dataset_download("mexwell/silhouettes-for-human-posture-recognition")
    print(f"[Posture] Downloaded to: {raw_path}")
    return Path(raw_path)


# ── Find class directories ─────────────────────────────────────────────────────
def find_class_dirs(raw_path: Path) -> dict:
    """Search raw download for directories matching CLASS_MAP keys."""
    found = {}
    for folder_name in CLASS_MAP.keys():
        # Case-insensitive search
        matches = [p for p in raw_path.rglob("*") 
                   if p.is_dir() and p.name.lower() == folder_name.lower()]
        if matches:
            found[folder_name] = matches[0]
            print(f"  Found '{folder_name}' -> {matches[0]}")
        else:
            print(f"  WARNING: '{folder_name}' directory not found in download!")
    return found


# ── Split and Copy ─────────────────────────────────────────────────────────────
def build_split(class_dirs: dict, out_dir: Path):
    """Copy images into train/val split with proper class names."""
    random.seed(SEED)

    if out_dir.exists():
        print(f"[Posture] Cleaning existing output: {out_dir}")
        shutil.rmtree(out_dir)

    total_by_class = {}

    for src_name, target_name in CLASS_MAP.items():
        src_dir = class_dirs.get(src_name)
        if not src_dir:
            print(f"[Posture] WARNING: Skipping {src_name} (not found)")
            continue

        images = sorted(list(src_dir.glob("*.jpg")) + 
                        list(src_dir.glob("*.jpeg")) +
                        list(src_dir.glob("*.png")) +
                        list(src_dir.glob("*.bmp")))

        if not images:
            print(f"[Posture] WARNING: No images found in {src_dir}")
            continue

        random.shuffle(images)
        n_val = max(1, int(len(images) * VAL_RATIO))
        n_train = len(images) - n_val

        # Copy train images
        train_out = out_dir / "train" / target_name
        train_out.mkdir(parents=True, exist_ok=True)
        for img in images[n_val:]:
            shutil.copy2(img, train_out / img.name)

        # Copy val images
        val_out = out_dir / "val" / target_name
        val_out.mkdir(parents=True, exist_ok=True)
        for img in images[:n_val]:
            shutil.copy2(img, val_out / img.name)

        total_by_class[target_name] = {"train": n_train, "val": n_val}
        print(f"  {target_name:<12} train={n_train}  val={n_val}")

    # Synthesize "kneeling" class from a subset of "bent" images
    # (we don't have a separate kneeling source, so we copy ~15% of bent)
    _synthesize_kneeling(out_dir)

    return total_by_class


def _synthesize_kneeling(out_dir: Path):
    """
    Synthesize a small 'kneeling' class by copying a subset of 'bent' images.
    This gives the model exposure to the class without needing a separate dataset.
    We'll retrain with a proper kneeling source when one becomes available.
    """
    print("[Posture] Synthesizing 'kneeling' class from 'bent' subset...")
    for split in ("train", "val"):
        bent_dir = out_dir / split / "bent"
        if not bent_dir.exists():
            continue
        images = list(bent_dir.glob("*"))
        n_kneel = max(10, int(len(images) * 0.15))
        random.shuffle(images)
        kneel_dir = out_dir / split / "kneeling"
        kneel_dir.mkdir(parents=True, exist_ok=True)
        for img in images[:n_kneel]:
            shutil.copy2(img, kneel_dir / ("kneel_" + img.name))
        print(f"  {split}/kneeling: {n_kneel} images (from bent)")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    print("\n[Posture] Building Inqaz PoseNet training dataset...")

    raw_path = download_dataset()

    print("\n[Posture] Locating class directories...")
    class_dirs = find_class_dirs(raw_path)

    if not class_dirs:
        raise SystemExit(
            "[Posture] No class directories found. "
            "Please check your Kaggle token and try again."
        )

    print(f"\n[Posture] Building train/val split (val={int(VAL_RATIO*100)}%)...")
    stats = build_split(class_dirs, OUT_DIR)

    print(f"\n[Posture] Dataset saved to: {OUT_DIR}")
    print("[Posture] Summary:")
    for cls, counts in stats.items():
        print(f"  {cls:<12}  train={counts['train']}  val={counts['val']}")

    print("\n[Posture] Next step: python scripts/train_pose_net.py --data-dir data/posture")


if __name__ == "__main__":
    main()
