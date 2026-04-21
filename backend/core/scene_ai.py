"""
Inqaz AI Engine — InqazSceneNet (ResNet-50 Fine-tuned on AIDER)

Replaces the previous CLIP zero-shot engine.

The model outputs one of 5 classes and maps it directly to
Inqaz severity tiers without any prompt engineering or heuristics.

Classes → Severity:
    fire              → SEVERE  (90)
    collapsed_building→ SEVERE  (85)
    traffic_accident  → MEDIUM–SEVERE (dynamic)
    flood             → MEDIUM  (60)
    normal            → SAFE    (0)

The classify_scene() method preserves the same return shape as the
previous CLIP engine so no changes are needed in main.py or the app.
"""

import json
import torch
import numpy as np
from PIL import Image
from pathlib import Path
from torchvision import transforms
from typing import Dict

try:
    import timm
except ImportError:
    raise SystemExit(
        "[Inqaz AI] timm not installed. Run:  pip install timm"
    )

# ── Model Path ────────────────────────────────────────────────────────────────
MODELS_DIR = Path(__file__).parent.parent / "models"
CHECKPOINT = MODELS_DIR / "scene_net.pth"
LABELS_FILE = MODELS_DIR / "scene_net_labels.json"

IMG_SIZE = 224

# ── Severity Map ──────────────────────────────────────────────────────────────
# Map each AIDER class to a base severity score (0–100).
# traffic_accident uses confidence-weighted scoring (see _compute_severity).
SEVERITY_MAP = {
    "fire":                90,
    "collapsed_building":  85,
    "traffic_accident":    70,  # base; adjusted by confidence
    "flood":               60,
    "normal":              0,
}

# Map class → dispatch tier label
TIER_MAP = {
    "fire":                "SEVERE",
    "collapsed_building":  "SEVERE",
    "traffic_accident":    "MEDIUM",
    "flood":               "MEDIUM",
    "normal":              "MILD",
}

# Minimum confidence before overriding prediction to SAFE
MIN_CONFIDENCE = 55.0  # percent

# Inference transform (no augmentation, deterministic)
INFER_TRANSFORM = transforms.Compose([
    transforms.Resize((IMG_SIZE, IMG_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406],
                         std=[0.229, 0.224, 0.225]),
])


class SceneUnderstanding:
    """
    InqazSceneNet — Disaster Scene Classifier.
    Drop-in replacement for the previous CLIP-based engine.
    Returns the same JSON contract as before.
    """

    def __init__(self):
        if not CHECKPOINT.exists():
            raise FileNotFoundError(
                f"[Inqaz AI] scene_net.pth not found at {CHECKPOINT}\n"
                "  Run:  python scripts/train_scene_net.py  first."
            )

        print("[Inqaz AI] Loading InqazSceneNet (EfficientNet-B0)...")
        checkpoint = torch.load(CHECKPOINT, map_location="cpu")

        self.classes: list[str] = checkpoint["classes"]
        num_classes = len(self.classes)

        self.model = timm.create_model("resnet34", pretrained=False, num_classes=num_classes)
        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model.eval()

        # Move to GPU if available
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = self.model.to(self.device)

        val_acc = checkpoint.get("val_accuracy", "unknown")
        print(f"[Inqaz AI] SceneNet loaded. Val accuracy: {val_acc:.1f}% | Device: {self.device}")

    def classify_scene(self, image: np.ndarray, mode: str = "crash") -> Dict:
        """
        Classify a scene from a BGR numpy array (OpenCV format).

        Returns the same dict shape as the old CLIP engine:
        {
            "top_prediction":  str,      # e.g. "traffic_accident"
            "top_confidence":  float,    # 0–100
            "all_scores":      dict,     # class → score %
            "severity_score":  int,      # 0–100
            "tier":            str,      # "SEVERE" / "MEDIUM" / "MILD"
            "requires_dispatch": bool,
        }
        """
        # Convert BGR (OpenCV) → RGB → PIL
        rgb = Image.fromarray(image[:, :, ::-1])
        tensor = INFER_TRANSFORM(rgb).unsqueeze(0).to(self.device)

        with torch.no_grad():
            logits = self.model(tensor)
            probs = torch.softmax(logits, dim=1).squeeze().cpu().tolist()

        # Build score dict (0–100 scale)
        all_scores = {cls: round(prob * 100, 2) for cls, prob in zip(self.classes, probs)}

        # Top prediction
        top_class = max(all_scores, key=all_scores.get)
        top_conf  = all_scores[top_class]

        # Confidence gate — if the model isn't sure, call it SAFE
        if top_class != "normal" and top_conf < MIN_CONFIDENCE:
            top_class = "normal"
            top_conf  = all_scores["normal"]

        severity        = self._compute_severity(top_class, top_conf, all_scores)
        tier            = TIER_MAP.get(top_class, "MILD")
        requires_dispatch = (top_class != "normal" and severity >= 55)

        return {
            "top_prediction":   top_class,
            "top_confidence":   top_conf,
            "all_scores":       all_scores,
            "severity_score":   severity,
            "tier":             tier,
            "requires_dispatch": requires_dispatch,
        }

    def _compute_severity(self, top_class: str, confidence: float, all_scores: Dict) -> int:
        """
        Compute 0–100 severity score.
        For 'traffic_accident' the base score is boosted proportionally
        to how confident the model is (a very confident crash prediction
        scores higher than a borderline one).
        """
        if top_class == "normal":
            return 0

        base = SEVERITY_MAP.get(top_class, 50)

        if top_class == "traffic_accident":
            # Scale 55%–100% confidence → 60–85 severity
            confidence_factor = (confidence - MIN_CONFIDENCE) / (100.0 - MIN_CONFIDENCE)
            base = int(60 + confidence_factor * 25)

        return max(0, min(100, base))
