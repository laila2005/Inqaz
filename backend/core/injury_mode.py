"""
Inqaz AI Engine — InqazPoseNet (ResNet-50 fine-tuned on C2A)

Replaces the previous OpenCV Haar Cascade + hand-crafted heuristic approach.

The model classifies a human's pose into 4 categories and maps them
directly to a clinical urgency signal for Inqaz dispatch decisions.

Pose Classes → Urgency:
    lying     → CRITICAL (person is down, possibly unconscious)
    bent      → MEDIUM   (pain crouching response)
    sitting   → LOW      (possibly injured but conscious/responsive)
    standing  → SAFE     (not in physical distress)

The analyze_photo() method preserves the same return dict shape
as the old Haar Cascade implementation so main.py requires no changes.
"""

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
CHECKPOINT  = MODELS_DIR / "pose_net.pth"

IMG_SIZE = 224

# ── Urgency & Score Map ───────────────────────────────────────────────────────
# All 5 C2A pose classes -> urgency level
URGENCY_MAP = {
    "lying":    "CRITICAL",  # unconscious / severely injured
    "bent":     "MEDIUM",    # crouching in pain
    "kneeling": "LOW",       # down but likely conscious
    "sitting":  "LOW",       # injured but aware
    "upright":  "SAFE",      # standing, not distressed
    # legacy aliases
    "standing": "SAFE",
}

# Map pose → numeric "injury score" for backward compat with old metrics dict
# These replace the old blood_ratio, skin_intensity_drop, pose_angle, immobility_score
POSE_SEVERITY_MAP = {
    "lying":    1.0,
    "bent":     0.6,
    "sitting":  0.3,
    "standing": 0.0,
}

MIN_CONFIDENCE = 50.0  # percent — below this, treat as SAFE

INFER_TRANSFORM = transforms.Compose([
    transforms.Resize((IMG_SIZE, IMG_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406],
                         std=[0.229, 0.224, 0.225]),
])


class InjuryDetector:
    """
    InqazPoseNet — Human Pose & Urgency Estimator.
    Drop-in replacement for the previous Haar Cascade implementation.

    analyze_photo() now returns:
    {
        "pose_class":         str,   # "lying" / "bent" / "sitting" / "standing"
        "pose_confidence":    float, # 0.0–1.0
        "urgency":            str,   # "CRITICAL" / "MEDIUM" / "LOW" / "SAFE"
        "immobility_score":   float, # 1.0 = lying, 0.0 = standing (compat)
        "blood_ratio":        float, # legacy field — always 0.0 (not used)
        "skin_intensity_drop":float, # legacy field — always 0.0 (not used)
        "pose_angle":         float, # legacy field — 90.0 if lying, else 0.0
    }
    """

    def __init__(self):
        if not CHECKPOINT.exists():
            raise FileNotFoundError(
                f"[Inqaz AI] pose_net.pth not found at {CHECKPOINT}\n"
                "  Run:  python scripts/train_pose_net.py  first."
            )

        print("[Inqaz AI] Loading InqazPoseNet (MobileNetV3-Small)...")
        checkpoint = torch.load(CHECKPOINT, map_location="cpu")

        self.classes: list[str] = checkpoint["classes"]
        num_classes = len(self.classes)

        self.model = timm.create_model("resnet34", pretrained=False, num_classes=num_classes)
        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model.eval()

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = self.model.to(self.device)

        val_acc = checkpoint.get("val_accuracy", "unknown")
        print(f"[Inqaz AI] PoseNet loaded. Val accuracy: {val_acc:.1f}% | Device: {self.device}")

    def analyze_photo(self, photo: np.ndarray) -> Dict:
        """
        Analyze a BGR numpy array (OpenCV format) for human pose.
        Returns a dict compatible with the old Haar Cascade implementation.
        """
        # Safe fallback if image is invalid
        if photo is None or photo.size == 0:
            return self._safe_result()

        try:
            rgb = Image.fromarray(photo[:, :, ::-1])  # BGR → RGB
            tensor = INFER_TRANSFORM(rgb).unsqueeze(0).to(self.device)

            with torch.no_grad():
                logits = self.model(tensor)
                probs = torch.softmax(logits, dim=1).squeeze().cpu().tolist()

            # Build score dict
            scores = {cls: prob for cls, prob in zip(self.classes, probs)}
            top_class = max(scores, key=scores.get)
            top_conf  = scores[top_class]

            # Confidence gate
            if top_conf * 100 < MIN_CONFIDENCE:
                # Not confident enough — default to standing (safest assumption)
                top_class = "standing"
                top_conf  = scores.get("standing", 0.5)

            urgency         = URGENCY_MAP.get(top_class, "SAFE")
            immobility      = POSE_SEVERITY_MAP.get(top_class, 0.0)
            pose_angle      = 90.0 if top_class == "lying" else 0.0

            return {
                "pose_class":          top_class,
                "pose_confidence":     round(top_conf, 4),
                "urgency":             urgency,
                "immobility_score":    immobility,
                # Legacy fields preserved for backward compatibility
                "blood_ratio":         0.0,
                "skin_intensity_drop": 0.0,
                "pose_angle":          pose_angle,
            }

        except Exception as e:
            print(f"[PoseNet] Inference error: {e}")
            return self._safe_result()

    @staticmethod
    def _safe_result() -> Dict:
        """Return a neutral/safe result when inference cannot be run."""
        return {
            "pose_class":          "standing",
            "pose_confidence":     0.0,
            "urgency":             "SAFE",
            "immobility_score":    0.0,
            "blood_ratio":         0.0,
            "skin_intensity_drop": 0.0,
            "pose_angle":          0.0,
        }
