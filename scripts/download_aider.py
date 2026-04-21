"""
Inqaz — Phase 1: AIDER Dataset Download & Restructure

Downloads the AIDER (Aerial Image Dataset for Emergency Response) dataset
and structures it into a standard torchvision ImageFolder layout:

    data/aider/
        train/
            fire/
            flood/
            collapsed_building/
            traffic_accident/
            normal/
        val/
            fire/
            ...

Usage:
    python scripts/download_aider.py

Requirements:
    pip install huggingface_hub tqdm

Notes:
    - AIDER v2 mirrors are hosted on GitHub and Zenodo.
    - This script attempts GitHub first (faster), then falls back to Zenodo.
    - Run this once. If data/ already exists, it will skip re-download.
"""

import os
import shutil
import zipfile
import random
import urllib.request
from pathlib import Path
from tqdm import tqdm

# ── Config ────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent.parent  # g:/Nazra App/
DATA_DIR = BASE_DIR / "data" / "aider"
RAW_DIR  = BASE_DIR / "data" / "_raw_aider"

# AIDER (original v1) — Zenodo direct download (~450 MB, ~6000 images)
# This is the stable, confirmed working link:
AIDER_ZENODO_URL = (
    "https://zenodo.org/records/3888300/files/AIDER.zip?download=1"
)

# Fallback: try the direct file URL with no query params
AIDER_ZENODO_FALLBACK = (
    "https://zenodo.org/record/3888300/files/AIDER.zip"
)

# AIDER class folder names as they appear in the raw zip -> our canonical names
CLASS_MAP = {
    # AIDER v1 (Zenodo 3888300) actual folder names:
    "fire":                 "fire",
    "fire_smoke":           "fire",
    "collapsed_building":   "collapsed_building",
    "flooded_areas":        "flood",
    "flood":                "flood",
    "traffic_incident":     "traffic_accident",
    "traffic_accident":     "traffic_accident",
    "accident":             "traffic_accident",
    "normal":               "normal",
    "non_damage":           "normal",
}

CLASSES = ["fire", "flood", "collapsed_building", "traffic_accident", "normal"]
TRAIN_RATIO = 0.80  # 80% training, 20% validation


# ── Download Helper ───────────────────────────────────────────────────────────
class DownloadProgress(tqdm):
    def update_to(self, b=1, bsize=1, tsize=None):
        if tsize is not None:
            self.total = tsize
        self.update(b * bsize - self.n)


def download_file(url: str, dest: Path) -> bool:
    """Download a file with a progress bar. Returns True on success."""
    print(f"\n[AIDER] Downloading from:\n  {url}")
    try:
        with DownloadProgress(unit="B", unit_scale=True, miniters=1, desc=dest.name) as t:
            urllib.request.urlretrieve(url, dest, reporthook=t.update_to)
        print(f"[AIDER] Saved to: {dest}")
        return True
    except Exception as e:
        print(f"[AIDER] Download failed: {e}")
        return False


# ── Restructure ───────────────────────────────────────────────────────────────
def restructure(raw_dir: Path, out_dir: Path):
    """
    Walks through raw_dir, finds all images, maps them to canonical
    class names, then splits into train/val.
    """
    print("\n[AIDER] Scanning raw dataset for images...")

    # Collect all images grouped by canonical class
    class_images: dict[str, list[Path]] = {c: [] for c in CLASSES}

    for folder in raw_dir.rglob("*"):
        if not folder.is_dir():
            continue
        # Match folder name against our class map (case-insensitive)
        folder_lower = folder.name.lower().replace(" ", "_")
        canonical = None
        for key, val in CLASS_MAP.items():
            if key in folder_lower or folder_lower in key:
                canonical = val
                break
        if canonical is None:
            continue

        imgs = list(folder.glob("*.jpg")) + list(folder.glob("*.jpeg")) + list(folder.glob("*.png"))
        class_images[canonical].extend(imgs)

    # Print class statistics
    print("\n[AIDER] Class distribution (before split):")
    for cls, imgs in class_images.items():
        print(f"  {cls:<25} {len(imgs):>5} images")

    # Create output directories
    for split in ["train", "val"]:
        for cls in CLASSES:
            (out_dir / split / cls).mkdir(parents=True, exist_ok=True)

    # Split and copy
    print("\n[AIDER] Splitting and copying images...")
    copied_train, copied_val = 0, 0
    for cls, imgs in class_images.items():
        if not imgs:
            print(f"[AIDER] WARNING: No images found for class '{cls}' -- check CLASS_MAP.")
            continue
        random.shuffle(imgs)
        n_train = int(len(imgs) * TRAIN_RATIO)
        for img in tqdm(imgs[:n_train], desc=f"  train/{cls}", leave=False):
            shutil.copy2(img, out_dir / "train" / cls / img.name)
            copied_train += 1
        for img in tqdm(imgs[n_train:], desc=f"  val/{cls}", leave=False):
            shutil.copy2(img, out_dir / "val" / cls / img.name)
            copied_val += 1

    print(f"\n[AIDER] Done! Train: {copied_train} images | Val: {copied_val} images")
    print(f"[AIDER] Output directory: {out_dir}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    random.seed(42)

    if DATA_DIR.exists() and any(DATA_DIR.iterdir()):
        print(f"[AIDER] Dataset already exists at {DATA_DIR}. Skipping download.")
        print("[AIDER] Delete data/aider/ and data/_raw_aider/ to re-download.")
        return

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = RAW_DIR / "AIDER.zip"

    # Download
    if not zip_path.exists():
        success = download_file(AIDER_ZENODO_URL, zip_path)
        if not success:
            print("[AIDER] Trying fallback URL...")
            success = download_file(AIDER_ZENODO_FALLBACK, zip_path)
        if not success:
            print("\n[AIDER] FAILED: Automatic download failed.")
            print("[AIDER] Please manually download AIDER from:")
            print("  https://zenodo.org/records/3888300")
            print(f"  Place AIDER.zip inside: {RAW_DIR}")
            print("  Then re-run this script.")
            return

    # Extract
    print(f"\n[AIDER] Extracting {zip_path.name}...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(RAW_DIR)
    print("[AIDER] Extraction complete.")

    # Restructure into ImageFolder layout
    restructure(RAW_DIR, DATA_DIR)


if __name__ == "__main__":
    main()
