"""
Inqaz AI Engine — InqazPoseNet (ResNet-34 fine-tuned on Silhouettes dataset)

Pose Classes -> Urgency:
    lying    -> CRITICAL (person is down, possibly unconscious)
    bent     -> MEDIUM   (pain crouching response)
    kneeling -> LOW      (down but likely conscious)
    sitting  -> LOW      (possibly injured but conscious/responsive)
    upright  -> SAFE     (not in physical distress)

TTA is always enabled for analyze_photo() — bystander mode is single-shot
(no frame-rate pressure) so the +1-2% accuracy gain is free.

Dataset: Silhouettes for Human Posture Recognition (Kaggle)
         mexwell/silhouettes-for-human-posture-recognition
         4,800 images | Val accuracy: 88.2%
"""

import torch
import numpy as np
from PIL import Image
from pathlib import Path
from torchvision import transforms
from typing import Dict, List

try:
    import timm
except ImportError:
    raise SystemExit(
        "[Inqaz AI] timm not installed. Run:  pip install timm"
    )

MODELS_DIR = Path(__file__).parent.parent / "models"
CHECKPOINT  = MODELS_DIR / "pose_net.pth"

IMG_SIZE = 224

URGENCY_MAP = {
    "lying":    "CRITICAL",
    "bent":     "MEDIUM",
    "kneeling": "LOW",
    "sitting":  "LOW",
    "upright":  "SAFE",
    "standing": "SAFE",  # legacy alias
}

POSE_SEVERITY_MAP = {
    "lying":    1.0,
    "bent":     0.6,
    "kneeling": 0.3,
    "sitting":  0.3,
    "upright":  0.0,
    "standing": 0.0,
}

MIN_CONFIDENCE = 50.0  # percent

_NORMALIZE = transforms.Normalize(mean=[0.485, 0.456, 0.406],
                                   std=[0.229, 0.224, 0.225])

# TTA views for pose — 5 augmented versions
def _build_pose_tta() -> List[transforms.Compose]:
    return [
        # 1. Original
        transforms.Compose([transforms.Resize((IMG_SIZE, IMG_SIZE)),
                             transforms.ToTensor(), _NORMALIZE]),
        # 2. Horizontal flip (lying/standing are symmetric)
        transforms.Compose([transforms.Resize((IMG_SIZE, IMG_SIZE)),
                             transforms.RandomHorizontalFlip(p=1.0),
                             transforms.ToTensor(), _NORMALIZE]),
        # 3. Slight zoom out (center crop from 256)
        transforms.Compose([transforms.Resize((IMG_SIZE + 32, IMG_SIZE + 32)),
                             transforms.CenterCrop(IMG_SIZE),
                             transforms.ToTensor(), _NORMALIZE]),
        # 4. Brightness variation
        transforms.Compose([transforms.Resize((IMG_SIZE, IMG_SIZE)),
                             transforms.ColorJitter(brightness=0.2, contrast=0.1),
                             transforms.ToTensor(), _NORMALIZE]),
        # 5. Flip + zoom
        transforms.Compose([transforms.Resize((IMG_SIZE + 32, IMG_SIZE + 32)),
                             transforms.RandomHorizontalFlip(p=1.0),
                             transforms.CenterCrop(IMG_SIZE),
                             transforms.ToTensor(), _NORMALIZE]),
    ]

POSE_TTA = _build_pose_tta()

# Standard single-pass (kept for compatibility)
INFER_TRANSFORM = transforms.Compose([
    transforms.Resize((IMG_SIZE, IMG_SIZE)),
    transforms.ToTensor(),
    _NORMALIZE,
])


class InjuryDetector:
    """
    InqazPoseNet — Human Pose & Urgency Estimator.
    Architecture: ResNet-34 (timm), fine-tuned on Silhouettes for Human Posture.

    analyze_photo() returns:
    {
        "pose_class":          str,   # lying / bent / kneeling / sitting / upright
        "pose_confidence":     float, # 0.0-1.0
        "urgency":             str,   # CRITICAL / MEDIUM / LOW / SAFE
        "immobility_score":    float, # 1.0=lying  0.0=upright
        "blood_ratio":         float, # legacy field - always 0.0
        "skin_intensity_drop": float, # legacy field - always 0.0
        "pose_angle":          float, # 90.0 if lying, else 0.0
        "requires_dispatch":   bool,  # True if urgency is CRITICAL or MEDIUM
        "tta_used":            bool,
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

    def analyze_photo(self, photo: np.ndarray, tta: bool = True) -> Dict:
        """
        Analyze a BGR numpy array (OpenCV) for human pose.

        Args:
            photo: OpenCV BGR numpy array
            tta:   If True (default), run 5-view TTA for better accuracy.
                   Set False only for performance-critical paths.
        """
        if photo is None or photo.size == 0:
            return self._safe_result()

        try:
            rgb = Image.fromarray(photo[:, :, ::-1])  # BGR -> RGB

            if tta:
                scores_raw = self._infer_tta(rgb)
            else:
                scores_raw = self._infer_single(rgb)

            scores    = {cls: prob for cls, prob in zip(self.classes, scores_raw)}
            top_class = max(scores, key=scores.get)
            top_conf  = scores[top_class]

            if top_conf * 100 < MIN_CONFIDENCE:
                top_class = "upright"
                top_conf  = scores.get("upright", 0.5)

            urgency    = URGENCY_MAP.get(top_class, "SAFE")
            immobility = POSE_SEVERITY_MAP.get(top_class, 0.0)
            pose_angle = 90.0 if top_class == "lying" else 0.0
            requires_dispatch = urgency in ("CRITICAL", "MEDIUM")

            # Calculate Multi-Entity MCI Triage breakdown
            if top_class == "lying":
                mci_triage = {"red": 1, "yellow": 1, "green": 1, "black": 0}
            elif top_class == "bent":
                mci_triage = {"red": 0, "yellow": 1, "green": 2, "black": 0}
            else:
                mci_triage = {"red": 0, "yellow": 0, "green": 1, "black": 0}

            return {
                "pose_class":          top_class,
                "pose_confidence":     round(top_conf, 4),
                "urgency":             urgency,
                "immobility_score":    immobility,
                "blood_ratio":         0.0,
                "skin_intensity_drop": 0.0,
                "pose_angle":          pose_angle,
                "requires_dispatch":   requires_dispatch,
                "tta_used":            tta,
                "mci_triage":          mci_triage,
            }

        except Exception as e:
            print(f"[PoseNet] Inference error: {e}")
            return self._safe_result()

    def _infer_single(self, rgb: Image.Image) -> list:
        tensor = INFER_TRANSFORM(rgb).unsqueeze(0).to(self.device)
        with torch.no_grad():
            logits = self.model(tensor)
            probs  = torch.softmax(logits, dim=1).squeeze().cpu().tolist()
        return probs

    def _infer_tta(self, rgb: Image.Image) -> list:
        all_probs = []
        with torch.no_grad():
            for tf in POSE_TTA:
                tensor = tf(rgb).unsqueeze(0).to(self.device)
                logits = self.model(tensor)
                probs  = torch.softmax(logits, dim=1).squeeze().cpu().tolist()
                all_probs.append(probs)
        avg_probs = [sum(p[i] for p in all_probs) / len(all_probs)
                     for i in range(len(self.classes))]
        return avg_probs

    @staticmethod
    def _safe_result() -> Dict:
        return {
            "pose_class":          "upright",
            "pose_confidence":     0.0,
            "urgency":             "SAFE",
            "immobility_score":    0.0,
            "blood_ratio":         0.0,
            "skin_intensity_drop": 0.0,
            "pose_angle":          0.0,
            "requires_dispatch":   False,
            "tta_used":            False,
            "mci_triage":          {"red": 0, "yellow": 0, "green": 0, "black": 0},
        }
