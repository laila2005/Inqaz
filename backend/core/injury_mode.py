"""
Inqaz AI Engine — InqazPoseNet (ResNet-34 fine-tuned on Silhouettes dataset)

The model classifies a human's pose into 5 categories and maps them
directly to a clinical urgency signal for Inqaz dispatch decisions.

Pose Classes -> Urgency:
    lying    -> CRITICAL (person is down, possibly unconscious)
    bent     -> MEDIUM   (pain crouching response)
    kneeling -> LOW      (down but likely conscious)
    sitting  -> LOW      (possibly injured but conscious/responsive)
    upright  -> SAFE     (not in physical distress)

The analyze_photo() method preserves the same return dict shape as
the old Haar Cascade implementation so main.py requires no changes.

Dataset: Silhouettes for Human Posture Recognition (Kaggle)
         mexwell/silhouettes-for-human-posture-recognition
         4,800 images | Val accuracy: 88.4%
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
# All 5 pose classes -> urgency level
URGENCY_MAP = {
    "lying":    "CRITICAL",  # unconscious / severely injured
    "bent":     "MEDIUM",    # crouching in pain
    "kneeling": "LOW",       # down but likely conscious
    "sitting":  "LOW",       # injured but aware
    "upright":  "SAFE",      # standing, not distressed
    # legacy alias (in case old checkpoint uses "standing")
    "standing": "SAFE",
}

# Map pose -> numeric immobility score (backward compat with old metrics dict)
POSE_SEVERITY_MAP = {
    "lying":    1.0,
    "bent":     0.6,
    "kneeling": 0.3,
    "sitting":  0.3,
    "upright":  0.0,
    "standing": 0.0,
}

MIN_CONFIDENCE = 50.0  # percent — below this, treat as SAFE (upright)

INFER_TRANSFORM = transforms.Compose([
    transforms.Resize((IMG_SIZE, IMG_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406],
                         std=[0.229, 0.224, 0.225]),
])


class InjuryDetector:
    """
    InqazPoseNet — Human Pose & Urgency Estimator.
    Architecture: ResNet-34 (timm), fine-tuned on Silhouettes for Human Posture dataset.

    analyze_photo() returns:
    {
        "pose_class":          str,   # "lying" / "bent" / "kneeling" / "sitting" / "upright"
        "pose_confidence":     float, # 0.0-1.0
        "urgency":             str,   # "CRITICAL" / "MEDIUM" / "LOW" / "SAFE"
        "immobility_score":    float, # 1.0=lying  0.0=upright (backward compat)
        "blood_ratio":         float, # legacy field - always 0.0
        "skin_intensity_drop": float, # legacy field - always 0.0
        "pose_angle":          float, # 90.0 if lying, else 0.0 (legacy compat)
        "requires_dispatch":   bool,  # True if urgency is CRITICAL or MEDIUM
    }
    """

    def __init__(self):
        if not CHECKPOINT.exists():
            raise FileNotFoundError(
                f"[Inqaz AI] pose_net.pth not found at {CHECKPOINT}\n"
                "  Run:  python scripts/train_pose_net.py --data-dir data/posture  first."
            )

        print("[Inqaz AI] Loading InqazPoseNet (ResNet-34)...")
        checkpoint = torch.load(CHECKPOINT, map_location="cpu")

        self.classes: list[str] = checkpoint["classes"]
        num_classes = len(self.classes)

        self.model = timm.create_model("resnet34", pretrained=False, num_classes=num_classes)
        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model.eval()

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = self.model.to(self.device)

        val_acc = checkpoint.get("val_accuracy", 0.0)
        print(f"[Inqaz AI] PoseNet loaded. Val accuracy: {val_acc:.1f}% | Device: {self.device}")

    def analyze_photo(self, photo: np.ndarray) -> Dict:
        """
        Analyze a BGR numpy array (OpenCV format) for human pose.
        """
        if photo is None or photo.size == 0:
            return self._safe_result()

        try:
            rgb = Image.fromarray(photo[:, :, ::-1])  # BGR -> RGB
            tensor = INFER_TRANSFORM(rgb).unsqueeze(0).to(self.device)

            with torch.no_grad():
                logits = self.model(tensor)
                probs  = torch.softmax(logits, dim=1).squeeze().cpu().tolist()

            scores    = {cls: prob for cls, prob in zip(self.classes, probs)}
            top_class = max(scores, key=scores.get)
            top_conf  = scores[top_class]

            # Confidence gate — default to upright (safest) when uncertain
            if top_conf * 100 < MIN_CONFIDENCE:
                top_class = "upright"
                top_conf  = scores.get("upright", 0.5)

            urgency    = URGENCY_MAP.get(top_class, "SAFE")
            immobility = POSE_SEVERITY_MAP.get(top_class, 0.0)
            pose_angle = 90.0 if top_class == "lying" else 0.0
            # Injury requires dispatch for CRITICAL or MEDIUM urgency
            requires_dispatch = urgency in ("CRITICAL", "MEDIUM")

            return {
                "pose_class":          top_class,
                "pose_confidence":     round(top_conf, 4),
                "urgency":             urgency,
                "immobility_score":    immobility,
                "blood_ratio":         0.0,
                "skin_intensity_drop": 0.0,
                "pose_angle":          pose_angle,
                "requires_dispatch":   requires_dispatch,
            }

        except Exception as e:
            print(f"[PoseNet] Inference error: {e}")
            return self._safe_result()

    @staticmethod
    def _safe_result() -> Dict:
        """Return a neutral/safe result when inference cannot be run."""
        return {
            "pose_class":          "upright",
            "pose_confidence":     0.0,
            "urgency":             "SAFE",
            "immobility_score":    0.0,
            "blood_ratio":         0.0,
            "skin_intensity_drop": 0.0,
            "pose_angle":          0.0,
            "requires_dispatch":   False,
        }
