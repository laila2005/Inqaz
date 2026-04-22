"""Patch scene_net.pth to fix class index mismatch."""
import torch, json
from pathlib import Path
from torchvision import datasets

aider_train = Path("data/aider/train")
ds = datasets.ImageFolder(aider_train)
correct_classes = ds.classes
print("Correct class order (what the model learned):", correct_classes)

ckpt_path = Path("backend/models/scene_net.pth")
ckpt = torch.load(ckpt_path, map_location="cpu")
print("Old classes in checkpoint:", ckpt["classes"])

ckpt["classes"] = correct_classes
torch.save(ckpt, ckpt_path)
print("Checkpoint patched OK.")

labels_path = Path("backend/models/scene_net_labels.json")
labels = {
    "classes": correct_classes,
    "class_to_idx": {c: i for i, c in enumerate(correct_classes)}
}
labels_path.write_text(json.dumps(labels, indent=2))
print("Labels JSON patched OK.")
print("New class order:", correct_classes)
