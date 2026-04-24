"""
Inqaz — Phase 2b: Train InqazPoseNet (Human Pose Classifier)

Architecture : ResNet-34 (pretrained ImageNet) with a 5-class head (~85 MB)
Dataset      : Silhouettes for Human Posture Recognition
               Run: python scripts/download_posture_dataset.py  first
Output       : backend/models/pose_net.pth  (best validation accuracy checkpoint)
               backend/models/pose_net_labels.json

ResNet-34 chosen for CPU training:
    - 4x faster than ResNet-50 on CPU (~45 min vs 3+ hrs)
    - Pose classes have strong visual signals (body orientation)
      that ResNet-34 captures well

Training strategy:
    Epochs 1–3  → Freeze backbone. Warm up the classifier head.
    Epochs 4–10 → Unfreeze all. Full fine-tuning.

Pose classes (mapped to urgency in the backend):
    0 = bent      → MEDIUM   urgency (pain response, crouching injury)
    1 = kneeling  → LOW      urgency (down but likely conscious)
    2 = lying     → CRITICAL urgency (person is down, possibly unconscious)
    3 = sitting   → LOW      urgency (possibly injured but conscious)
    4 = upright   → SAFE     urgency (not distressed)

Usage:
    python scripts/train_pose_net.py
    python scripts/train_pose_net.py --data-dir data/posture --epochs 12 --batch-size 16 --device cuda
"""

import argparse
import json
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch
import torch.nn as nn
from torch.optim import AdamW
from torch.optim.lr_scheduler import CosineAnnealingLR
from torch.utils.data import DataLoader, WeightedRandomSampler
from torchvision import datasets, transforms
from tqdm import tqdm

try:
    import timm
except ImportError:
    raise SystemExit("timm not installed. Run: pip install timm")


# ── Config ────────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent.parent
DATA_DIR   = BASE_DIR / "data" / "posture"   # use --data-dir to override
MODELS_DIR = BASE_DIR / "backend" / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

CLASSES = ["bent", "kneeling", "lying", "sitting", "upright"]
IMG_SIZE = 224

FREEZE_EPOCHS   = 2
FINETUNE_EPOCHS = 10   # was 6, increased to 10 for better kneeling learning
DEFAULT_EPOCHS  = FREEZE_EPOCHS + FINETUNE_EPOCHS  # 12 total
DEFAULT_BATCH   = 16
HEAD_LR         = 1e-3
FINETUNE_LR     = 3e-5  # lower for cosine annealing

# Kneeling has only ~180 training samples vs ~1200 for other classes.
# Override its class weight to force the model to focus on it.
KNEELING_WEIGHT_MULTIPLIER = 8.0  # 8x more weight on kneeling errors
KNEELING_OVERSAMPLE_FACTOR = 6.0  # WeightedRandomSampler oversamples kneeling 6x


# ── Data Transforms ───────────────────────────────────────────────────────────
def get_transforms():
    train_tf = transforms.Compose([
        transforms.Resize((IMG_SIZE + 32, IMG_SIZE + 32)),
        transforms.RandomCrop(IMG_SIZE),
        transforms.RandomHorizontalFlip(),
        transforms.RandomRotation(10),
        transforms.ColorJitter(brightness=0.3, contrast=0.2, saturation=0.1),
        transforms.RandomGrayscale(p=0.1),   # silhouettes are often grayscale
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406],
                             std=[0.229, 0.224, 0.225]),
        transforms.RandomErasing(p=0.2, scale=(0.02, 0.1)),
    ])
    val_tf = transforms.Compose([
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406],
                             std=[0.229, 0.224, 0.225]),
    ])
    return train_tf, val_tf



# ── Class Weights ─────────────────────────────────────────────────────────────
def compute_class_weights(dataset: datasets.ImageFolder, device: torch.device) -> torch.Tensor:
    """Inverse-frequency weights with extra multiplier for kneeling."""
    num_classes = len(dataset.classes)
    counts = [0] * num_classes
    for _, label in dataset.samples:
        counts[label] += 1
    total = sum(counts)
    weights = [total / (num_classes * c) if c > 0 else 1.0 for c in counts]
    # Heavily boost kneeling — it has ~6x fewer samples than other classes
    for i, cls in enumerate(dataset.classes):
        if cls == "kneeling":
            weights[i] *= KNEELING_WEIGHT_MULTIPLIER
    print("\n[PoseNet] Class distribution & weights:")
    for i, cls in enumerate(dataset.classes):
        print(f"  {cls:<12}  count={counts[i]:>5}  weight={weights[i]:.3f}")
    return torch.tensor(weights, dtype=torch.float).to(device)


def build_weighted_sampler(dataset: datasets.ImageFolder) -> WeightedRandomSampler:
    """Oversample kneeling to balance the mini-batches during training."""
    class_counts = [0] * len(dataset.classes)
    for _, label in dataset.samples:
        class_counts[label] += 1

    # Weight per sample: inverse frequency, with kneeling boosted further
    sample_weights = []
    for _, label in dataset.samples:
        cls_name = dataset.classes[label]
        w = 1.0 / class_counts[label]
        if cls_name == "kneeling":
            w *= KNEELING_OVERSAMPLE_FACTOR
        sample_weights.append(w)

    print(f"[PoseNet] WeightedRandomSampler: kneeling oversampled {KNEELING_OVERSAMPLE_FACTOR:.0f}x")
    return WeightedRandomSampler(sample_weights, num_samples=len(sample_weights), replacement=True)


# ── Model Builder ─────────────────────────────────────────────────────────────
def build_model(num_classes: int, pretrained: bool = True) -> nn.Module:
    """
    ResNet-50 for pose estimation on cluttered disaster backgrounds.
    Deeper feature maps better separate human silhouettes from debris.
    """
    model = timm.create_model("resnet34", pretrained=pretrained, num_classes=num_classes)
    return model


def freeze_backbone(model: nn.Module):
    """Freeze all layers except the final head (timm ResNet uses 'fc')."""
    for name, param in model.named_parameters():
        if "fc" not in name:
            param.requires_grad = False
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"[PoseNet] Frozen backbone. Trainable params: {trainable/1e6:.2f}M (head only)")


def unfreeze_all(model: nn.Module):
    for param in model.parameters():
        param.requires_grad = True


# ── Training Loop ─────────────────────────────────────────────────────────────
def run_epoch(model, loader, criterion, optimizer, device, is_train: bool):
    model.train() if is_train else model.eval()
    total_loss, correct, total = 0.0, 0, 0
    phase = "Train" if is_train else "Val"

    with torch.set_grad_enabled(is_train):
        for images, labels in tqdm(loader, desc=f"  {phase}", leave=False):
            images, labels = images.to(device), labels.to(device)
            outputs = model(images)
            loss = criterion(outputs, labels)

            if is_train:
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()

            total_loss += loss.item() * images.size(0)
            preds = outputs.argmax(dim=1)
            correct += (preds == labels).sum().item()
            total   += labels.size(0)

    return total_loss / total, correct / total * 100


# ── Plotting ──────────────────────────────────────────────────────────────────
def save_training_curves(history: dict, out_path: Path):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    epochs = range(1, len(history["train_loss"]) + 1)

    axes[0].plot(epochs, history["train_loss"], label="Train Loss", marker="o")
    axes[0].plot(epochs, history["val_loss"],   label="Val Loss",   marker="o")
    axes[0].set_title("InqazPoseNet — Loss")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Loss")
    axes[0].legend()
    axes[0].axvline(x=3.5, color="gray", linestyle="--", alpha=0.5, label="Unfreeze")

    axes[1].plot(epochs, history["train_acc"], label="Train Acc", marker="o")
    axes[1].plot(epochs, history["val_acc"],   label="Val Acc",   marker="o")
    axes[1].set_title("InqazPoseNet — Accuracy (%)")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Accuracy")
    axes[1].legend()

    plt.tight_layout()
    plt.savefig(out_path)
    print(f"[PoseNet] Training curves saved to: {out_path}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Train InqazPoseNet on posture dataset")
    parser.add_argument("--epochs",     type=int,  default=DEFAULT_EPOCHS)
    parser.add_argument("--batch-size", type=int,  default=DEFAULT_BATCH)
    parser.add_argument("--device",     type=str,  default="auto")
    parser.add_argument("--data-dir",   type=Path, default=DATA_DIR,
                        help="Root of the posture dataset (must contain train/ and val/ sub-dirs)")
    args = parser.parse_args()

    data_dir = args.data_dir

    if args.device == "auto":
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    else:
        device = torch.device(args.device)
    print(f"\n[PoseNet] Device: {device}")
    if device.type == "cuda":
        print(f"[PoseNet] GPU: {torch.cuda.get_device_name(0)}")

    if not data_dir.exists() or not (data_dir / "train").exists():
        raise SystemExit(
            f"\n[PoseNet] Dataset not found at {data_dir}\n"
            "  Run:  python scripts/download_posture_dataset.py  first."
        )

    # Data loaders
    train_tf, val_tf = get_transforms()
    train_ds = datasets.ImageFolder(data_dir / "train", transform=train_tf)
    val_ds   = datasets.ImageFolder(data_dir / "val",   transform=val_tf)

    print(f"\n[PoseNet] Train: {len(train_ds)} images | Val: {len(val_ds)} images")
    print(f"[PoseNet] Classes detected: {train_ds.classes}")

    # WeightedRandomSampler: oversamples kneeling to balance mini-batches
    sampler = build_weighted_sampler(train_ds)
    train_loader = DataLoader(train_ds, batch_size=args.batch_size,
                              sampler=sampler,   # replaces shuffle=True
                              num_workers=0, pin_memory=False)
    val_loader   = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False,
                              num_workers=0, pin_memory=False)

    # Model — use actual detected classes from dataset (not hardcoded CLASSES)
    detected_classes = train_ds.classes
    model = build_model(num_classes=len(detected_classes)).to(device)
    print(f"\n[PoseNet] Model: ResNet-34 | Classes: {len(detected_classes)}")
    total_params = sum(p.numel() for p in model.parameters()) / 1e6
    print(f"[PoseNet] Parameters: {total_params:.1f}M")

    class_weights = compute_class_weights(train_ds, device)
    criterion = nn.CrossEntropyLoss(weight=class_weights)

    optimizer = AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=HEAD_LR)
    scheduler = CosineAnnealingLR(optimizer, T_max=args.epochs, eta_min=1e-6)

    history = {"train_loss": [], "val_loss": [], "train_acc": [], "val_acc": []}
    best_val_acc = 0.0
    best_checkpoint = MODELS_DIR / "pose_net.pth"

    print(f"\n[PoseNet] Starting training for {args.epochs} epochs...")
    print(f"[PoseNet] Epochs 1–{FREEZE_EPOCHS}: Head-only (backbone frozen)")
    print(f"[PoseNet] Epochs {FREEZE_EPOCHS+1}–{args.epochs}: Full fine-tuning")

    freeze_backbone(model)

    for epoch in range(1, args.epochs + 1):
        if epoch == FREEZE_EPOCHS + 1:
            print(f"\n[PoseNet] >>> Epoch {epoch}: Unfreezing backbone for full fine-tuning...")
            unfreeze_all(model)
            optimizer = AdamW(model.parameters(), lr=FINETUNE_LR, weight_decay=1e-4)
            scheduler = CosineAnnealingLR(optimizer, T_max=args.epochs - FREEZE_EPOCHS, eta_min=1e-7)

        t0 = time.time()
        train_loss, train_acc = run_epoch(model, train_loader, criterion, optimizer, device, is_train=True)
        val_loss,   val_acc   = run_epoch(model, val_loader,   criterion, None,      device, is_train=False)
        elapsed = time.time() - t0

        history["train_loss"].append(train_loss)
        history["val_loss"].append(val_loss)
        history["train_acc"].append(train_acc)
        history["val_acc"].append(val_acc)

        scheduler.step()  # CosineAnnealingLR steps each epoch

        marker = " ** BEST" if val_acc > best_val_acc else ""
        print(
            f"  Epoch {epoch:>2}/{args.epochs} | "
            f"Train Loss={train_loss:.4f} Acc={train_acc:.1f}% | "
            f"Val Loss={val_loss:.4f} Acc={val_acc:.1f}% | "
            f"{elapsed:.0f}s{marker}"
        )

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save({
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "val_accuracy": val_acc,
                "classes": detected_classes,
                "img_size": IMG_SIZE,
                "architecture": "resnet34",
            }, best_checkpoint)

    print(f"\n[PoseNet] Training complete. Best Val Accuracy: {best_val_acc:.1f}%")
    print(f"[PoseNet] Checkpoint saved: {best_checkpoint}")

    labels_path = MODELS_DIR / "pose_net_labels.json"
    with open(labels_path, "w") as f:
        json.dump({
            "classes": detected_classes,
            "class_to_idx": {c: i for i, c in enumerate(detected_classes)},
            "urgency_map": {
                "lying":    "CRITICAL",
                "bent":     "MEDIUM",
                "kneeling": "LOW",
                "sitting":  "LOW",
                "upright":  "SAFE",
            }
        }, f, indent=2)
    print(f"[PoseNet] Labels saved: {labels_path}")

    save_training_curves(history, MODELS_DIR / "pose_net_curves.png")

    if best_val_acc < 80.0:
        print(f"\n[PoseNet] WARNING: Val accuracy {best_val_acc:.1f}% is below 80% target.")
        print("[PoseNet] Consider: more epochs, or checking class balance.")


if __name__ == "__main__":
    main()
