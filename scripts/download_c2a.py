"""
Inqaz -- Phase 1b: C2A Dataset Restructure for Pose Classification

The C2A dataset is already downloaded and extracted. This script:
1. Reads the YOLO pose labels from "All labels with Pose information/labels/"
2. Assigns each image to its dominant/most-critical pose class
3. Copies images into a standard torchvision ImageFolder layout,
   preserving the existing train/val split from the dataset.

C2A Pose Classes (from readme.txt):
    0 = Bent
    1 = Kneeling
    2 = Lying
    3 = Sitting
    4 = Upright

Severity / triage priority (lower = more critical):
    Lying (2) > Bent (0) > Kneeling (1) > Sitting (3) > Upright (4)

Output:
    data/c2a/
        train/  bent/  kneeling/  lying/  sitting/  upright/
        val/    bent/  kneeling/  lying/  sitting/  upright/

Usage:
    python scripts/download_c2a.py
"""

import shutil
import random
import sys
from pathlib import Path

from tqdm import tqdm

try:
    import gdown
except ImportError:
    raise SystemExit("gdown not installed. Run: pip install gdown")


# -- Config -------------------------------------------------------------------
BASE_DIR  = Path(__file__).parent.parent
DATA_DIR  = BASE_DIR / "data" / "c2a"
RAW_DIR   = BASE_DIR / "data" / "_raw_c2a"
DATASET   = RAW_DIR / "new_dataset3"

GDRIVE_FILE_ID = "1Uba6CHJRCvF-rgfCXDR6NhTnOvngWsfe"
GDRIVE_URL     = f"https://drive.google.com/uc?id={GDRIVE_FILE_ID}"

# C2A pose index -> canonical class name
POSE_IDX_TO_NAME = {
    0: "bent",
    1: "kneeling",
    2: "lying",
    3: "sitting",
    4: "upright",
}

# Triage severity (lower number = more critical = takes precedence)
SEVERITY = {"lying": 0, "bent": 1, "kneeling": 2, "sitting": 3, "upright": 4}

POSE_CLASSES = ["bent", "kneeling", "lying", "sitting", "upright"]


# -- Download -----------------------------------------------------------------
def download_dataset(zip_path: Path) -> bool:
    """Download C2A ZIP from Google Drive using gdown."""
    print(f"\n[C2A] Downloading from Google Drive (4.9 GB)...")
    import zipfile
    try:
        gdown.download(GDRIVE_URL, str(zip_path), quiet=False)
        if zip_path.exists() and zip_path.stat().st_size > 1_000_000:
            print(f"[C2A] Download complete: {zip_path.stat().st_size / 1e9:.2f} GB")
            print(f"\n[C2A] Extracting...")
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(RAW_DIR)
            print("[C2A] Extraction complete.")
            return True
        print("[C2A] Download produced empty file.")
        return False
    except Exception as e:
        print(f"[C2A] Error: {e}")
        return False


# -- Label Parsing ------------------------------------------------------------
def get_majority_pose(label_file: Path) -> str | None:
    """
    Parse a C2A YOLO label file (format: class x y w h pose_index).

    Strategy: return the MOST FREQUENT pose in the image.
    (Using 'most critical' doesn't work because every disaster image has
    at least one lying victim -- that collapses all images into one class.)

    This produces a balanced distribution: ~20% per class.
    """
    from collections import Counter
    poses: Counter = Counter()
    try:
        for line in label_file.read_text().strip().splitlines():
            parts = line.strip().split()
            if len(parts) >= 6:
                try:
                    pose_name = POSE_IDX_TO_NAME.get(int(float(parts[5])))
                    if pose_name:
                        poses[pose_name] += 1
                except ValueError:
                    continue
    except Exception:
        return None
    if not poses:
        return None
    return poses.most_common(1)[0][0]


# -- Restructure --------------------------------------------------------------
def restructure():
    """
    Use the existing train/val split from C2A.
    Pose labels are in: All labels with Pose information/labels/
    Images are in: train/images/ and val/images/
    """
    pose_labels_dir = DATASET / "All labels with Pose information" / "labels"

    print(f"\n[C2A] Loading pose labels from: {pose_labels_dir}")
    if not pose_labels_dir.exists():
        print(f"[C2A] ERROR: Label directory not found: {pose_labels_dir}")
        sys.exit(1)

    # Build stem -> majority_pose map from all 10,215 label files
    print("[C2A] Parsing pose labels (10,215 files)...")
    stem_to_pose: dict[str, str] = {}
    for lf in tqdm(list(pose_labels_dir.glob("*.txt")), desc="  Parsing labels"):
        majority = get_majority_pose(lf)
        if majority:
            stem_to_pose[lf.stem] = majority

    print(f"[C2A] Labeled: {len(stem_to_pose)} images")

    # Create output directories
    for split in ["train", "val"]:
        for cls in POSE_CLASSES:
            (DATA_DIR / split / cls).mkdir(parents=True, exist_ok=True)

    # Process each split (use dataset's own train/val split)
    split_map = {"train": DATASET / "train" / "images",
                 "val":   DATASET / "val"   / "images"}

    stats = {"train": {c: 0 for c in POSE_CLASSES},
             "val":   {c: 0 for c in POSE_CLASSES}}

    for split, img_dir in split_map.items():
        if not img_dir.exists():
            print(f"[C2A] WARNING: {img_dir} does not exist, skipping.")
            continue

        imgs = list(img_dir.glob("*.png")) + list(img_dir.glob("*.jpg"))
        print(f"\n[C2A] Processing {split}: {len(imgs)} images...")
        matched = 0
        for img in tqdm(imgs, desc=f"  {split}"):
            pose = stem_to_pose.get(img.stem)
            if pose is None:
                continue
            dst = DATA_DIR / split / pose / img.name
            if not dst.exists():
                shutil.copy2(img, dst)
            stats[split][pose] += 1
            matched += 1
        print(f"[C2A] {split}: matched {matched}/{len(imgs)} images")

    print("\n[C2A] Class distribution:")
    for split in ["train", "val"]:
        total = sum(stats[split].values())
        print(f"  {split} ({total} total):")
        for cls in POSE_CLASSES:
            print(f"    {cls:<12} {stats[split][cls]:>5}")

    total_train = sum(stats["train"].values())
    total_val   = sum(stats["val"].values())
    print(f"\n[C2A] Done! Train: {total_train} | Val: {total_val}")
    print(f"[C2A] Output: {DATA_DIR}")


# -- Main ---------------------------------------------------------------------
def main():
    if DATA_DIR.exists() and any(DATA_DIR.iterdir()):
        print(f"[C2A] Dataset already exists at {DATA_DIR}. Skipping.")
        print("[C2A] Delete data/c2a/ to re-run.")
        return

    # If already extracted, skip download
    if DATASET.exists():
        print("[C2A] Raw dataset already extracted. Skipping download.")
        restructure()
        return

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = RAW_DIR / "c2a.zip"

    if not zip_path.exists():
        success = download_dataset(zip_path)
        if not success:
            print("\n[C2A] Automatic download failed.")
            print("[C2A] Manual steps:")
            print("  1. Download: https://drive.google.com/file/d/1Uba6CHJRCvF-rgfCXDR6NhTnOvngWsfe")
            print(f"  2. Save as: {RAW_DIR / 'c2a.zip'}")
            print("  3. Re-run: python scripts/download_c2a.py")
            sys.exit(1)

    restructure()


if __name__ == "__main__":
    main()
