"""
Inqaz -- Phase 1b: C2A Dataset Download & Restructure for Pose Classification

Downloads the C2A (Combination to Application) dataset and converts it from
YOLO detection format into a standard torchvision ImageFolder layout for
image-level pose classification.

Source:
    Google Drive: https://drive.google.com/file/d/1Uba6CHJRCvF-rgfCXDR6NhTnOvngWsfe
    Paper: https://arxiv.org/pdf/2408.04922

C2A Pose Classes (from "All labels with Pose info" YOLO format):
    0 = Bent
    1 = Kneeling
    2 = Lying
    3 = Sitting
    4 = Upright (Standing)

Restructure strategy:
    Each image may contain multiple people with different poses.
    We assign the image to the MOST CRITICAL pose class present
    (severity order: lying > bent > kneeling > sitting > upright).
    This matches the emergency triage use-case: if someone is lying
    down in the scene, the scene urgency is CRITICAL regardless of
    other people who are standing.

Output layout:
    data/c2a/
        train/
            lying/  bent/  kneeling/  sitting/  upright/
        val/
            lying/  bent/  kneeling/  sitting/  upright/

Usage:
    python scripts/download_c2a.py

Requirements:
    pip install gdown tqdm
"""

import os
import shutil
import zipfile
import random
import sys
from pathlib import Path
from collections import Counter

from tqdm import tqdm

try:
    import gdown
except ImportError:
    raise SystemExit(
        "gdown not installed. Run: pip install gdown"
    )


# -- Config -------------------------------------------------------------------
BASE_DIR  = Path(__file__).parent.parent
DATA_DIR  = BASE_DIR / "data" / "c2a"
RAW_DIR   = BASE_DIR / "data" / "_raw_c2a"

# Google Drive file ID (from the C2A GitHub README)
GDRIVE_FILE_ID = "1Uba6CHJRCvF-rgfCXDR6NhTnOvngWsfe"
GDRIVE_URL     = f"https://drive.google.com/uc?id={GDRIVE_FILE_ID}"

# Pose classes in severity order (most critical first)
# Index matches the C2A label file pose value
POSE_CLASSES = ["lying", "bent", "kneeling", "sitting", "upright"]
POSE_IDX_TO_NAME = {0: "bent", 1: "kneeling", 2: "lying", 3: "sitting", 4: "upright"}

# Severity priority: lower number = more critical = takes precedence
SEVERITY_ORDER = {"lying": 0, "bent": 1, "kneeling": 2, "sitting": 3, "upright": 4}

TRAIN_RATIO = 0.80


# -- Download -----------------------------------------------------------------
def download_dataset(zip_path: Path) -> bool:
    """Download C2A ZIP from Google Drive using gdown."""
    print(f"\n[C2A] Downloading from Google Drive...")
    print(f"[C2A] File ID: {GDRIVE_FILE_ID}")
    print(f"[C2A] Output: {zip_path}")
    try:
        gdown.download(GDRIVE_URL, str(zip_path), quiet=False)
        if zip_path.exists() and zip_path.stat().st_size > 1_000_000:
            print(f"[C2A] Download complete: {zip_path.stat().st_size / 1e6:.1f} MB")
            return True
        else:
            print("[C2A] Download produced an empty or invalid file.")
            return False
    except Exception as e:
        print(f"[C2A] Download failed: {e}")
        return False


# -- Parse Pose Labels --------------------------------------------------------
def get_dominant_pose(label_file: Path) -> str | None:
    """
    Parse a YOLO-format label file with pose info.
    Format per line: class x y w h pose_index
    Returns the most critical (highest severity) pose found.
    """
    if not label_file.exists():
        return None

    poses_found = []
    with open(label_file, "r") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 6:
                try:
                    pose_idx = int(parts[5])
                    pose_name = POSE_IDX_TO_NAME.get(pose_idx)
                    if pose_name:
                        poses_found.append(pose_name)
                except ValueError:
                    continue

    if not poses_found:
        return None

    # Return the most critical pose (lowest severity number)
    return min(poses_found, key=lambda p: SEVERITY_ORDER[p])


# -- Restructure --------------------------------------------------------------
def restructure(raw_dir: Path, out_dir: Path):
    """
    Walk the C2A raw directory, read pose labels, assign each image
    to its dominant pose class, split 80/20 train/val.
    """
    print("\n[C2A] Scanning for pose label files...")

    # Find the 'All labels with Pose info' folder
    pose_label_dirs = list(raw_dir.rglob("*ose*info*"))
    if not pose_label_dirs:
        pose_label_dirs = list(raw_dir.rglob("*labels*"))

    if not pose_label_dirs:
        print("[C2A] ERROR: Could not find any label directories in the extracted data.")
        print("[C2A] Raw directory contents:")
        for p in raw_dir.iterdir():
            print(f"  {p.name}")
        return

    print(f"[C2A] Found label directories: {[p.name for p in pose_label_dirs]}")

    # Map: image_stem -> dominant_pose
    image_pose_map: dict[str, str] = {}

    for label_dir in pose_label_dirs:
        for label_file in tqdm(list(label_dir.glob("*.txt")), desc=f"  Parsing {label_dir.name}"):
            dominant = get_dominant_pose(label_file)
            if dominant:
                image_pose_map[label_file.stem] = dominant

    print(f"\n[C2A] Labeled images: {len(image_pose_map)}")
    if not image_pose_map:
        print("[C2A] ERROR: No valid pose labels found. Check dataset structure.")
        return

    # Find all images and match to labels
    print("[C2A] Matching images to labels...")
    class_images: dict[str, list[Path]] = {cls: [] for cls in POSE_CLASSES}

    all_imgs = []
    for ext in ["*.jpg", "*.jpeg", "*.png", "*.JPG"]:
        all_imgs.extend(raw_dir.rglob(ext))

    matched = 0
    for img_path in tqdm(all_imgs, desc="  Matching"):
        stem = img_path.stem
        pose = image_pose_map.get(stem)
        if pose:
            class_images[pose].append(img_path)
            matched += 1

    print(f"\n[C2A] Matched {matched}/{len(all_imgs)} images to pose labels")
    print("\n[C2A] Class distribution (before split):")
    for cls in POSE_CLASSES:
        print(f"  {cls:<12}  {len(class_images[cls]):>5} images")

    # Create output directories
    for split in ["train", "val"]:
        for cls in POSE_CLASSES:
            (out_dir / split / cls).mkdir(parents=True, exist_ok=True)

    # Split and copy
    print("\n[C2A] Splitting and copying images...")
    total_train, total_val = 0, 0
    for cls, imgs in class_images.items():
        if not imgs:
            print(f"[C2A] WARNING: No images for class '{cls}'")
            continue
        random.shuffle(imgs)
        n_train = int(len(imgs) * TRAIN_RATIO)
        for img in tqdm(imgs[:n_train], desc=f"  train/{cls}", leave=False):
            dst = out_dir / "train" / cls / img.name
            if not dst.exists():
                shutil.copy2(img, dst)
            total_train += 1
        for img in tqdm(imgs[n_train:], desc=f"  val/{cls}", leave=False):
            dst = out_dir / "val" / cls / img.name
            if not dst.exists():
                shutil.copy2(img, dst)
            total_val += 1

    print(f"\n[C2A] Done! Train: {total_train} | Val: {total_val}")
    print(f"[C2A] Output: {out_dir}")


# -- Main ---------------------------------------------------------------------
def main():
    random.seed(42)

    if DATA_DIR.exists() and any(DATA_DIR.iterdir()):
        print(f"[C2A] Dataset already exists at {DATA_DIR}. Skipping.")
        print("[C2A] Delete data/c2a/ and data/_raw_c2a/ to re-download.")
        return

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = RAW_DIR / "c2a.zip"

    # Step 1: Download
    if not zip_path.exists():
        success = download_dataset(zip_path)
        if not success:
            print("\n[C2A] Automatic download failed.")
            print("[C2A] Manual download instructions:")
            print("  1. Open: https://drive.google.com/file/d/1Uba6CHJRCvF-rgfCXDR6NhTnOvngWsfe")
            print("  2. Download the ZIP file")
            print(f"  3. Save it as: {RAW_DIR / 'c2a.zip'}")
            print("  4. Re-run: python scripts/download_c2a.py")
            sys.exit(1)

    # Step 2: Extract
    print(f"\n[C2A] Extracting {zip_path.name} ({zip_path.stat().st_size / 1e6:.0f} MB)...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(RAW_DIR)
    print("[C2A] Extraction complete.")

    # Step 3: Restructure into ImageFolder layout
    restructure(RAW_DIR, DATA_DIR)


if __name__ == "__main__":
    main()
