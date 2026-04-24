"""
Inqaz AI Engine — InqazSceneNet (ResNet-34 fine-tuned on AIDER)

The model outputs one of 5 classes and maps it directly to
Inqaz severity tiers without any prompt engineering or heuristics.

Classes -> Severity:
    fire               -> SEVERE  (90)
    collapsed_building -> SEVERE  (85)
    traffic_accident   -> MEDIUM-SEVERE (dynamic, confidence-weighted)
    flood              -> MEDIUM  (60)
    normal             -> SAFE    (0)

TTA (Test-Time Augmentation):
    classify_scene() supports an optional tta=True flag.
    When enabled, the image is run through 5 augmented views and the
    softmax scores are averaged — free +1-2% accuracy at the cost of ~4x inference time.
    Use tta=True for single-photo analysis. Keep tta=False for real-time video.
"""

import torch
import numpy as np
from PIL import Image, ImageEnhance
from pathlib import Path
from torchvision import transforms
from typing import Dict, List

try:
    import timm
except ImportError:
    raise SystemExit(
        "[Inqaz AI] timm not installed. Run:  pip install timm"
    )

# ── Model Path ────────────────────────────────────────────────────────────────
MODELS_DIR  = Path(__file__).parent.parent / "models"
CHECKPOINT  = MODELS_DIR / "scene_net.pth"

IMG_SIZE = 224

# ── Severity Map ──────────────────────────────────────────────────────────────
SEVERITY_MAP = {
    "fire":                90,
    "collapsed_building":  85,
    "traffic_accident":    70,
    "flood":               60,
    "normal":               0,
}

TIER_MAP = {
    "fire":                "SEVERE",
    "collapsed_building":  "SEVERE",
    "traffic_accident":    "MEDIUM",
    "flood":               "MEDIUM",
    "normal":              "MILD",
}

MIN_CONFIDENCE = 55.0  # percent

# ── Transforms ────────────────────────────────────────────────────────────────
_NORMALIZE = transforms.Normalize(mean=[0.485, 0.456, 0.406],
                                   std=[0.229, 0.224, 0.225])

# Standard single-pass transform (fast, for real-time video)
INFER_TRANSFORM = transforms.Compose([
    transforms.Resize((IMG_SIZE, IMG_SIZE)),
    transforms.ToTensor(),
    _NORMALIZE,
])

# TTA views: 5 augmented versions to average
def _build_tta_transforms() -> List[transforms.Compose]:
    return [
        # 1. Original
        transforms.Compose([
            transforms.Resize((IMG_SIZE, IMG_SIZE)),
            transforms.ToTensor(), _NORMALIZE,
        ]),
        # 2. Horizontal flip
        transforms.Compose([
            transforms.Resize((IMG_SIZE, IMG_SIZE)),
            transforms.RandomHorizontalFlip(p=1.0),
            transforms.ToTensor(), _NORMALIZE,
        ]),
        # 3. Center crop from slightly larger resize
        transforms.Compose([
            transforms.Resize((IMG_SIZE + 32, IMG_SIZE + 32)),
            transforms.CenterCrop(IMG_SIZE),
            transforms.ToTensor(), _NORMALIZE,
        ]),
        # 4. Brightness boost (+15%)
        transforms.Compose([
            transforms.Resize((IMG_SIZE, IMG_SIZE)),
            transforms.ColorJitter(brightness=0.15),
            transforms.ToTensor(), _NORMALIZE,
        ]),
        # 5. Flip + center crop
        transforms.Compose([
            transforms.Resize((IMG_SIZE + 32, IMG_SIZE + 32)),
            transforms.RandomHorizontalFlip(p=1.0),
            transforms.CenterCrop(IMG_SIZE),
            transforms.ToTensor(), _NORMALIZE,
        ]),
    ]

TTA_TRANSFORMS = _build_tta_transforms()


class SceneUnderstanding:
    """
    InqazSceneNet — Disaster Scene Classifier.
    Architecture: ResNet-34 (timm), fine-tuned on AIDER dataset.
    """

    def __init__(self):
        if not CHECKPOINT.exists():
            raise FileNotFoundError(
                f"[Inqaz AI] scene_net.pth not found at {CHECKPOINT}\n"
                "  Run:  python scripts/train_scene_net.py  first."
            )

        print("[Inqaz AI] Loading InqazSceneNet (ResNet-34)...")
        checkpoint = torch.load(CHECKPOINT, map_location="cpu")

        self.classes: list[str] = checkpoint["classes"]
        num_classes = len(self.classes)

        self.model = timm.create_model("resnet34", pretrained=False, num_classes=num_classes)
        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model.eval()

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = self.model.to(self.device)

        val_acc = checkpoint.get("val_accuracy", 0.0)
        print(f"[Inqaz AI] SceneNet loaded. Val accuracy: {val_acc:.1f}% | Device: {self.device}")

    def classify_scene(self, image: np.ndarray, mode: str = "crash", tta: bool = False) -> Dict:
        """
        Classify a scene from a BGR numpy array (OpenCV format).

        Args:
            image: OpenCV BGR numpy array
            mode:  "crash" (driver mode) or "injury" (bystander mode)
            tta:   If True, run 5 augmented views and average scores.
                   Use for single-photo analysis. Keep False for real-time video.

        Returns:
            {
                "top_prediction":    str,
                "top_confidence":    float,  (0-100)
                "all_scores":        dict,   (class -> %)
                "severity_score":    int,    (0-100)
                "tier":              str,
                "requires_dispatch": bool,
                "tta_used":          bool,
            }
        """
        rgb = Image.fromarray(image[:, :, ::-1])  # BGR -> RGB

        if tta:
            probs = self._infer_tta(rgb)
        else:
            probs = self._infer_single(rgb)

        all_scores = {cls: round(prob * 100, 2) for cls, prob in zip(self.classes, probs)}

        top_class = max(all_scores, key=all_scores.get)
        top_conf  = all_scores[top_class]

        if top_class != "normal" and top_conf < MIN_CONFIDENCE:
            top_class = "normal"
            top_conf  = all_scores.get("normal", 0.0)

        severity          = self._compute_severity(top_class, top_conf, all_scores)
        tier              = TIER_MAP.get(top_class, "MILD")
        requires_dispatch = (top_class != "normal" and severity >= 55)

        return {
            "top_prediction":    top_class,
            "top_confidence":    top_conf,
            "all_scores":        all_scores,
            "severity_score":    severity,
            "tier":              tier,
            "requires_dispatch": requires_dispatch,
            "tta_used":          tta,
        }

    def _infer_single(self, rgb: Image.Image) -> list:
        """Single-pass inference — fast path for real-time video."""
        tensor = INFER_TRANSFORM(rgb).unsqueeze(0).to(self.device)
        with torch.no_grad():
            logits = self.model(tensor)
            probs  = torch.softmax(logits, dim=1).squeeze().cpu().tolist()
        return probs

    def _infer_tta(self, rgb: Image.Image) -> list:
        """5-view TTA inference — averaged probabilities."""
        all_probs = []
        with torch.no_grad():
            for tf in TTA_TRANSFORMS:
                tensor = tf(rgb).unsqueeze(0).to(self.device)
                logits = self.model(tensor)
                probs  = torch.softmax(logits, dim=1).squeeze().cpu().tolist()
                all_probs.append(probs)
        # Average across all views
        avg_probs = [sum(p[i] for p in all_probs) / len(all_probs)
                     for i in range(len(self.classes))]
        return avg_probs

    def _compute_severity(self, top_class: str, confidence: float, all_scores: Dict) -> int:
        if top_class == "normal":
            return 0
        base = SEVERITY_MAP.get(top_class, 50)
        if top_class == "traffic_accident":
            confidence_factor = (confidence - MIN_CONFIDENCE) / (100.0 - MIN_CONFIDENCE)
            base = int(60 + confidence_factor * 25)
        return max(0, min(100, base))
