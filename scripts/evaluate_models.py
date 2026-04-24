"""
Inqaz — Phase 3: Evaluate Both Trained Models

Loads scene_net.pth and pose_net.pth against their respective validation sets
and produces:
    - Full classification report (precision, recall, F1 per class)
    - Confusion matrix PNG for each model
    - Pass/fail verdict against the accuracy targets

Usage:
    python scripts/evaluate_models.py

    # Evaluate only one model:
    python scripts/evaluate_models.py --model scene
    python scripts/evaluate_models.py --model pose
"""

import argparse
import json
import sys
import io
from pathlib import Path

# Windows cp1252 fix
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import matplotlib
matplotlib.use("Agg")  # non-interactive backend, safe on Windows
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
import torch
from torch.utils.data import DataLoader
from torchvision import datasets, transforms
from sklearn.metrics import classification_report, confusion_matrix
from tqdm import tqdm

try:
    import timm
except ImportError:
    raise SystemExit("timm not installed. Run: pip install timm")


# ── Config ────────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent.parent
MODELS_DIR = BASE_DIR / "backend" / "models"
IMG_SIZE   = 224

VAL_TRANSFORM = transforms.Compose([
    transforms.Resize((IMG_SIZE, IMG_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406],
                         std=[0.229, 0.224, 0.225]),
])

# Target accuracies from the plan
TARGETS = {
    "scene": 85.0,
    "pose":  80.0,
}


# ── Inference ─────────────────────────────────────────────────────────────────
def run_inference(model, loader, device) -> tuple[list, list]:
    model.eval()
    all_preds, all_labels = [], []
    with torch.no_grad():
        for images, labels in tqdm(loader, desc="  Inference", leave=False):
            images = images.to(device)
            outputs = model(images)
            preds = outputs.argmax(dim=1).cpu().tolist()
            all_preds.extend(preds)
            all_labels.extend(labels.tolist())
    return all_labels, all_preds


# ── Confusion Matrix Plot ─────────────────────────────────────────────────────
def plot_confusion_matrix(labels, preds, class_names, title: str, out_path: Path):
    cm = confusion_matrix(labels, preds)
    # Normalize each row to percentages for readability
    cm_norm = cm.astype(float) / cm.sum(axis=1, keepdims=True) * 100

    fig, axes = plt.subplots(1, 2, figsize=(16, 6))

    # Raw counts
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues",
                xticklabels=class_names, yticklabels=class_names, ax=axes[0])
    axes[0].set_title(f"{title} — Raw Counts")
    axes[0].set_xlabel("Predicted")
    axes[0].set_ylabel("Actual")

    # Normalized %
    sns.heatmap(cm_norm, annot=True, fmt=".1f", cmap="Blues",
                xticklabels=class_names, yticklabels=class_names, ax=axes[1])
    axes[1].set_title(f"{title} — Normalized (%)")
    axes[1].set_xlabel("Predicted")
    axes[1].set_ylabel("Actual")

    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    print(f"  Confusion matrix saved: {out_path}")


# ── Evaluate One Model ────────────────────────────────────────────────────────
def evaluate_model(model_key: str, device: torch.device):
    assert model_key in ("scene", "pose"), "model_key must be 'scene' or 'pose'"

    if model_key == "scene":
        checkpoint_path = MODELS_DIR / "scene_net.pth"
        data_dir        = BASE_DIR / "data" / "aider" / "val"
        architecture    = "resnet34"
        cm_title        = "InqazSceneNet"
        cm_out          = MODELS_DIR / "scene_net_confusion.png"
    else:
        checkpoint_path = MODELS_DIR / "pose_net.pth"
        # Try posture dataset first (new), fall back to c2a (old)
        data_dir_posture = BASE_DIR / "data" / "posture" / "val"
        data_dir_c2a     = BASE_DIR / "data" / "c2a" / "val"
        data_dir         = data_dir_posture if data_dir_posture.exists() else data_dir_c2a
        architecture    = "resnet34"
        cm_title        = "InqazPoseNet"
        cm_out          = MODELS_DIR / "pose_net_confusion.png"

    target_acc = TARGETS[model_key]
    model_label = "InqazSceneNet" if model_key == "scene" else "InqazPoseNet"

    print(f"\n{'='*60}")
    print(f"  {model_label}")
    print(f"{'='*60}")

    # Load checkpoint
    if not checkpoint_path.exists():
        print(f"  [FAIL] Checkpoint not found: {checkpoint_path}")
        print(f"  Run: python scripts/train_{model_key}_net.py")
        return

    checkpoint = torch.load(checkpoint_path, map_location=device)
    classes = checkpoint["classes"]
    num_classes = len(classes)

    # Build model and load weights
    model = timm.create_model(architecture, pretrained=False, num_classes=num_classes)
    model.load_state_dict(checkpoint["model_state_dict"])
    model = model.to(device)

    print(f"  Loaded from: {checkpoint_path}")
    print(f"  Trained for {checkpoint['epoch']} epoch(s) | Saved val accuracy: {checkpoint['val_accuracy']:.1f}%")
    print(f"  Classes: {classes}")

    # Dataset
    if not data_dir.exists():
        print(f"  [FAIL] Validation data not found: {data_dir}")
        return

    val_ds = datasets.ImageFolder(data_dir, transform=VAL_TRANSFORM)
    loader = DataLoader(val_ds, batch_size=32, shuffle=False, num_workers=0)
    print(f"  Validation set: {len(val_ds)} images")

    # Run inference
    all_labels, all_preds = run_inference(model, loader, device)

    # Overall accuracy
    accuracy = sum(p == l for p, l in zip(all_preds, all_labels)) / len(all_labels) * 100
    passed = accuracy >= target_acc

    print(f"\n  Overall Accuracy: {accuracy:.1f}%  (target: {target_acc:.0f}%)")
    print(f"  Result: {'PASSED' if passed else 'BELOW TARGET'}")

    # Per-class report
    print(f"\n  Classification Report:")
    report = classification_report(all_labels, all_preds, target_names=classes, digits=3)
    for line in report.split("\n"):
        print(f"    {line}")

    # Confusion matrix
    plot_confusion_matrix(all_labels, all_preds, classes, cm_title, cm_out)

    return accuracy, passed


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Evaluate Inqaz AI models")
    parser.add_argument("--model",  type=str, default="both",
                        choices=["scene", "pose", "both"],
                        help="Which model to evaluate (default: both)")
    parser.add_argument("--device", type=str, default="auto")
    args = parser.parse_args()

    if args.device == "auto":
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    else:
        device = torch.device(args.device)
    print(f"\n[Evaluate] Device: {device}")

    results = {}

    if args.model in ("scene", "both"):
        out = evaluate_model("scene", device)
        if out:
            results["scene"] = {"accuracy": out[0], "passed": out[1]}

    if args.model in ("pose", "both"):
        out = evaluate_model("pose", device)
        if out:
            results["pose"] = {"accuracy": out[0], "passed": out[1]}

    # Final summary
    print(f"\n{'='*60}")
    print("  FINAL EVALUATION SUMMARY")
    print(f"{'='*60}")
    all_passed = True
    for key, res in results.items():
        label = "InqazSceneNet" if key == "scene" else "InqazPoseNet"
        status = "PASSED" if res["passed"] else "BELOW TARGET"
        print(f"  {label:<20} Acc={res['accuracy']:.1f}%  {status}")
        if not res["passed"]:
            all_passed = False

    if all_passed and results:
        print("\n  [OK] All models passed! Ready to integrate into backend.")
        print("  Next step: python scripts/test_ai.py")
    elif results:
        print("\n  [WARN] Some models did not meet accuracy targets.")
        print("  Consider training longer or adjusting class weights.")


if __name__ == "__main__":
    main()
