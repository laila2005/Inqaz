"""
Inqaz — Phase 2a: Train InqazSceneNet (AIDER Disaster Scene Classifier)

Architecture : ResNet-34 (pretrained ImageNet) with a 5-class head (~35 MB)
Dataset      : AIDER v2 — run download_aider.py first
Output       : backend/models/scene_net.pth  (best validation accuracy checkpoint)
               backend/models/scene_net_labels.json

ResNet-34 chosen for CPU training:
    - 4x faster than ResNet-50 on CPU (45–60 min vs 3–5 hrs)
    - 21.8M params / ~35 MB — well within acceptable range
    - Only ~2-3% accuracy difference vs ResNet-50 on classification tasks
    - Still dramatically better than the old EfficientNet-B0 zero-shot CLIP approach

Training strategy:
    Epochs 1–3  → Freeze backbone. Only train classifier head. (fast warm-up)
    Epochs 4–12 → Unfreeze all. Full fine-tuning with lower LR. (deep adaptation)

Classes (in order):
    0 = fire
    1 = flood
    2 = collapsed_building
    3 = traffic_accident
    4 = normal

Usage:
    python scripts/train_scene_net.py
    python scripts/train_scene_net.py --epochs 10 --batch-size 16 --device cpu
"""

import argparse
import json
import time
from pathlib import Path

import matplotlib.pyplot as plt
import torch
import torch.nn as nn
from torch.optim import AdamW
from torch.optim.lr_scheduler import CosineAnnealingLR
from torch.utils.data import DataLoader
from torchvision import datasets, transforms
from tqdm import tqdm

# timm for pretrained EfficientNet-B0
try:
    import timm
except ImportError:
    raise SystemExit("timm not installed. Run: pip install timm")


# ── Config ────────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent.parent
DATA_DIR   = BASE_DIR / "data" / "aider"
MODELS_DIR = BASE_DIR / "backend" / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

CLASSES = ["fire", "flood", "collapsed_building", "traffic_accident", "normal"]
IMG_SIZE = 224

# Training phases
FREEZE_EPOCHS     = 2    # Warm-up: train head only
FINETUNE_EPOCHS   = 12   # Full fine-tuning (was 6, increased to 12)
DEFAULT_EPOCHS    = FREEZE_EPOCHS + FINETUNE_EPOCHS  # 14 total
DEFAULT_BATCH     = 16
HEAD_LR           = 1e-3
FINETUNE_LR       = 3e-5  # Lower LR for deeper fine-tuning

# Extra class weight multipliers for weak classes (on top of inverse-freq weights)
# traffic_accident and collapsed_building have lower precision — boost them
WEAK_CLASS_BOOST  = {"traffic_accident": 1.8, "collapsed_building": 1.5}


# ── Data Transforms ───────────────────────────────────────────────────────────
def get_transforms():
    train_tf = transforms.Compose([
        transforms.Resize((IMG_SIZE + 32, IMG_SIZE + 32)),
        transforms.RandomCrop(IMG_SIZE),
        transforms.RandomHorizontalFlip(),
        transforms.RandomRotation(15),
        transforms.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.2),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406],
                             std=[0.229, 0.224, 0.225]),
        # RandomErasing simulates partial occlusion — improves crash/collapse precision
        transforms.RandomErasing(p=0.3, scale=(0.02, 0.15), ratio=(0.3, 3.3)),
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
    """Inverse-frequency weights + extra boost for weak classes (crash, collapsed)."""
    num_classes = len(dataset.classes)
    counts = [0] * num_classes
    for _, label in dataset.samples:
        counts[label] += 1
    total = sum(counts)
    weights = [total / (num_classes * c) if c > 0 else 1.0 for c in counts]
    # Apply extra boost multipliers for precision-weak classes
    for i, cls in enumerate(dataset.classes):
        boost = WEAK_CLASS_BOOST.get(cls, 1.0)
        weights[i] *= boost
    print("\n[SceneNet] Class distribution & weights:")
    for i, cls in enumerate(dataset.classes):
        print(f"  {cls:<25}  count={counts[i]:>5}  weight={weights[i]:.3f}")
    return torch.tensor(weights, dtype=torch.float).to(device)


# ── Model Builder ─────────────────────────────────────────────────────────────
def build_model(num_classes: int, pretrained: bool = True) -> nn.Module:
    """
    ResNet-50: 50-layer deep residual network.
    - Better at complex scene-level features than EfficientNet-B0
    - timm's resnet50 uses the standard torchvision-compatible weights
    """
    model = timm.create_model("resnet34", pretrained=pretrained, num_classes=num_classes)
    return model


def freeze_backbone(model: nn.Module):
    """Freeze all layers except the final head.
    timm ResNet-34 uses 'fc' as the classifier head name.
    """
    for name, param in model.named_parameters():
        # timm resnet head is named 'fc', not 'classifier'
        if "fc" not in name:
            param.requires_grad = False
    # Verify at least some params will train
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"[SceneNet] Frozen backbone. Trainable params: {trainable/1e6:.2f}M (head only)")


def unfreeze_all(model: nn.Module):
    """Unfreeze all model parameters for full fine-tuning."""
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

    avg_loss = total_loss / total
    accuracy = correct / total * 100
    return avg_loss, accuracy


# ── Plotting ──────────────────────────────────────────────────────────────────
def save_training_curves(history: dict, out_path: Path):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    epochs = range(1, len(history["train_loss"]) + 1)

    axes[0].plot(epochs, history["train_loss"], label="Train Loss", marker="o")
    axes[0].plot(epochs, history["val_loss"],   label="Val Loss",   marker="o")
    axes[0].set_title("InqazSceneNet — Loss")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Loss")
    axes[0].legend()
    axes[0].axvline(x=3.5, color="gray", linestyle="--", alpha=0.5, label="Unfreeze")

    axes[1].plot(epochs, history["train_acc"], label="Train Acc", marker="o")
    axes[1].plot(epochs, history["val_acc"],   label="Val Acc",   marker="o")
    axes[1].set_title("InqazSceneNet — Accuracy (%)")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Accuracy")
    axes[1].legend()

    plt.tight_layout()
    plt.savefig(out_path)
    print(f"[SceneNet] Training curves saved to: {out_path}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Train InqazSceneNet on AIDER")
    parser.add_argument("--epochs",     type=int, default=DEFAULT_EPOCHS)
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH)
    parser.add_argument("--device",     type=str, default="auto",
                        help="'auto' detects GPU, or specify 'cuda'/'cpu'")
    args = parser.parse_args()

    # Device selection
    if args.device == "auto":
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    else:
        device = torch.device(args.device)
    print(f"\n[SceneNet] Device: {device}")
    if device.type == "cuda":
        print(f"[SceneNet] GPU: {torch.cuda.get_device_name(0)}")

    # Validate dataset exists
    if not DATA_DIR.exists() or not (DATA_DIR / "train").exists():
        raise SystemExit(
            f"\n[SceneNet] Dataset not found at {DATA_DIR}\n"
            "  Run:  python scripts/download_aider.py  first."
        )

    # Data loaders
    train_tf, val_tf = get_transforms()
    train_ds = datasets.ImageFolder(DATA_DIR / "train", transform=train_tf)
    val_ds   = datasets.ImageFolder(DATA_DIR / "val",   transform=val_tf)

    print(f"\n[SceneNet] Train: {len(train_ds)} images | Val: {len(val_ds)} images")
    print(f"[SceneNet] Classes detected: {train_ds.classes}")

    # num_workers=0 required on Windows — multiprocessing with DataLoader causes spawn issues
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True,
                              num_workers=0, pin_memory=False)
    val_loader   = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False,
                              num_workers=0, pin_memory=False)

    # Model
    model = build_model(num_classes=len(CLASSES)).to(device)
    print(f"\n[SceneNet] Model: ResNet-34 | Classes: {len(CLASSES)}")
    total_params = sum(p.numel() for p in model.parameters()) / 1e6
    print(f"[SceneNet] Parameters: {total_params:.1f}M")

    # Class-weighted loss to handle imbalance
    class_weights = compute_class_weights(train_ds, device)
    criterion = nn.CrossEntropyLoss(weight=class_weights)

    # Phase 1: Head-only optimizer
    optimizer = AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=HEAD_LR)
    # Cosine annealing: smoothly decays LR from FINETUNE_LR to near-zero over fine-tune epochs
    scheduler = CosineAnnealingLR(optimizer, T_max=args.epochs, eta_min=1e-6)

    history = {"train_loss": [], "val_loss": [], "train_acc": [], "val_acc": []}
    best_val_acc = 0.0
    best_checkpoint = MODELS_DIR / "scene_net.pth"

    print(f"\n[SceneNet] Starting training for {args.epochs} epochs...")
    print(f"[SceneNet] Epochs 1–{FREEZE_EPOCHS}: Head-only (backbone frozen)")
    print(f"[SceneNet] Epochs {FREEZE_EPOCHS+1}–{args.epochs}: Full fine-tuning")
    print(f"[SceneNet] Estimated time on CPU: ~{args.epochs * 7}–15 min")

    freeze_backbone(model)

    for epoch in range(1, args.epochs + 1):
        # Switch to full fine-tuning after warm-up
        if epoch == FREEZE_EPOCHS + 1:
            print(f"\n[SceneNet] >>> Epoch {epoch}: Unfreezing backbone for full fine-tuning...")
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

        scheduler.step()  # CosineAnnealingLR steps each epoch (no metric needed)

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
                # IMPORTANT: save train_ds.classes (alphabetical ImageFolder order)
                # NOT the hardcoded CLASSES list — they may differ!
                "classes": train_ds.classes,
                "img_size": IMG_SIZE,
                "architecture": "resnet34",
            }, best_checkpoint)

    print(f"\n[SceneNet] Training complete. Best Val Accuracy: {best_val_acc:.1f}%")
    print(f"[SceneNet] Checkpoint saved: {best_checkpoint}")

    # Save class label mapping (always use train_ds.classes — the order ImageFolder used)
    labels_path = MODELS_DIR / "scene_net_labels.json"
    with open(labels_path, "w") as f:
        json.dump({"classes": train_ds.classes,
                   "class_to_idx": {c: i for i, c in enumerate(train_ds.classes)}}, f, indent=2)
    print(f"[SceneNet] Labels saved: {labels_path}")

    # Save training curves
    save_training_curves(history, MODELS_DIR / "scene_net_curves.png")

    if best_val_acc < 85.0:
        print(f"\n[SceneNet] WARNING: Val accuracy {best_val_acc:.1f}% is below 85% target.")
        print("[SceneNet] Consider: more epochs, data augmentation, or checking class balance.")


if __name__ == "__main__":
    main()
