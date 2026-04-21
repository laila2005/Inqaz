"""
Inqaz — Phase 1: C2A Dataset Download & Restructure

Downloads the C2A (Combination to Application) dataset from Kaggle
and structures it into a standard torchvision ImageFolder layout:

    data/c2a/
        train/
            lying/
            standing/
            sitting/
            bent/
        val/
            lying/
            ...

Usage (automatic):
    python scripts/download_c2a.py

Usage (manual fallback — if you don't have a Kaggle API key):
    1. Download the dataset from: https://www.kaggle.com/datasets
       Search for "C2A disaster human pose" or "C2A combination application"
    2. Extract the ZIP to:  data/_raw_c2a/
    3. Re-run this script — it will detect the raw folder and skip the download.

Kaggle API Setup (one-time):
    1. Go to https://www.kaggle.com → Account → Create API Token
    2. Save the downloaded kaggle.json to: C:\\Users\\<you>\\.kaggle\\kaggle.json
    3. Run:  pip install kagglehub
"""

import os
import shutil
import zipfile
import random
from pathlib import Path
from tqdm import tqdm

# ── Config ────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent.parent  # g:/Nazra App/
DATA_DIR = BASE_DIR / "data" / "c2a"
RAW_DIR  = BASE_DIR / "data" / "_raw_c2a"

# Kaggle dataset identifier (owner/dataset-name)
KAGGLE_DATASET = "ckyrkou/c2a-combination-to-application"

# C2A class folder names in the raw dataset → our canonical names
# C2A poses based on the paper: sitting/lying/bending/standing
CLASS_MAP = {
    "lying":    "lying",
    "lay":      "lying",
    "fallen":   "lying",
    "standing": "standing",
    "stand":    "standing",
    "walking":  "standing",
    "sitting":  "sitting",
    "sit":      "sitting",
    "bending":  "bent",
    "bent":     "bent",
    "crouch":   "bent",
    "crouching":"bent",
}

CLASSES = ["lying", "standing", "sitting", "bent"]
TRAIN_RATIO = 0.80


# ── Download via Kaggle API ───────────────────────────────────────────────────
def download_via_kagglehub(raw_dir: Path) -> bool:
    """Attempt to download C2A using the kagglehub library."""
    try:
        import kagglehub
        print(f"[C2A] Downloading dataset via kagglehub: {KAGGLE_DATASET}")
        path = kagglehub.dataset_download(KAGGLE_DATASET)
        print(f"[C2A] Downloaded to: {path}")
        # Copy all files from kagglehub cache to our raw dir
        raw_dir.mkdir(parents=True, exist_ok=True)
        shutil.copytree(path, raw_dir / "c2a_raw", dirs_exist_ok=True)
        return True
    except ImportError:
        print("[C2A] kagglehub not installed. Run: pip install kagglehub")
        return False
    except Exception as e:
        print(f"[C2A] kagglehub download failed: {e}")
        return False


# ── Manual ZIP Fallback ──────────────────────────────────────────────────────
def extract_manual_zip(raw_dir: Path) -> bool:
    """Look for a manually placed ZIP in raw_dir and extract it."""
    zips = list(raw_dir.glob("*.zip"))
    if not zips:
        return False
    zip_path = zips[0]
    print(f"[C2A] Found manual ZIP: {zip_path.name}. Extracting...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(raw_dir)
    print("[C2A] Extraction complete.")
    return True


# ── Restructure ───────────────────────────────────────────────────────────────
def restructure(raw_dir: Path, out_dir: Path):
    """Walk raw_dir, classify folders by canonical pose name, split into train/val."""
    print("\n[C2A] Scanning raw dataset for images...")

    class_images: dict[str, list[Path]] = {c: [] for c in CLASSES}

    for folder in raw_dir.rglob("*"):
        if not folder.is_dir():
            continue
        folder_lower = folder.name.lower().replace("-", "_").replace(" ", "_")
        canonical = None
        for key, val in CLASS_MAP.items():
            if key in folder_lower:
                canonical = val
                break
        if canonical is None:
            continue

        imgs = list(folder.glob("*.jpg")) + list(folder.glob("*.jpeg")) + list(folder.glob("*.png"))
        class_images[canonical].extend(imgs)

    # Print class statistics
    print("\n[C2A] Class distribution (before split):")
    total = 0
    for cls, imgs in class_images.items():
        print(f"  {cls:<15} {len(imgs):>5} images")
        total += len(imgs)

    if total == 0:
        print("\n[C2A] ❌ No images found in raw_dir!")
        print("[C2A] Possible causes:")
        print("  1. The folder names don't match CLASS_MAP — add them manually to CLASS_MAP.")
        print("  2. The dataset is still zipped — ensure extraction happened.")
        print(f"  3. Wrong directory — check: {raw_dir}")
        return

    # Create output split directories
    for split in ["train", "val"]:
        for cls in CLASSES:
            (out_dir / split / cls).mkdir(parents=True, exist_ok=True)

    # Split and copy
    print("\n[C2A] Splitting and copying images...")
    copied_train, copied_val = 0, 0
    for cls, imgs in class_images.items():
        if not imgs:
            print(f"[C2A] WARNING: No images found for pose class '{cls}'.")
            continue
        random.shuffle(imgs)
        n_train = int(len(imgs) * TRAIN_RATIO)
        for img in tqdm(imgs[:n_train], desc=f"  train/{cls}", leave=False):
            shutil.copy2(img, out_dir / "train" / cls / img.name)
            copied_train += 1
        for img in tqdm(imgs[n_train:], desc=f"  val/{cls}", leave=False):
            shutil.copy2(img, out_dir / "val" / cls / img.name)
            copied_val += 1

    print(f"\n[C2A] Done! Train: {copied_train} images | Val: {copied_val} images")
    print(f"[C2A] Output directory: {out_dir}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    random.seed(42)

    if DATA_DIR.exists() and any(DATA_DIR.iterdir()):
        print(f"[C2A] Dataset already structured at {DATA_DIR}. Skipping.")
        return

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # Check if raw data is already manually placed
    existing = list(RAW_DIR.rglob("*.jpg")) + list(RAW_DIR.rglob("*.png"))
    if existing:
        print(f"[C2A] Found {len(existing)} images already in {RAW_DIR}. Skipping download.")
    else:
        # Try automatic Kaggle download
        success = download_via_kagglehub(RAW_DIR)

        if not success:
            # Try manual ZIP fallback
            success = extract_manual_zip(RAW_DIR)

        if not success:
            print("\n[C2A] ❌ Could not download the C2A dataset automatically.")
            print("[C2A] Manual steps:")
            print("  1. Visit: https://www.kaggle.com/datasets/ckyrkou/c2a-combination-to-application")
            print("  2. Download the ZIP file.")
            print(f"  3. Place the ZIP file inside: {RAW_DIR}")
            print("  4. Re-run this script.")
            return

    # Restructure into ImageFolder layout
    restructure(RAW_DIR, DATA_DIR)


if __name__ == "__main__":
    main()
