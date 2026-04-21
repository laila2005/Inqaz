# backend/models/

This directory stores the trained model checkpoints for Inqaz.
These files are **excluded from Git** (see `.gitignore`) due to size (~85 MB each).

## Files

| File | Model | Architecture | Dataset | Val Accuracy |
|---|---|---|---|---|
| `scene_net.pth` | InqazSceneNet | ResNet-34 | AIDER | **94.3%** |
| `scene_net_labels.json` | SceneNet class labels | — | — | — |
| `scene_net_curves.png` | Training loss/acc plot | — | — | — |
| `scene_net_confusion.png` | Confusion matrix | — | — | — |
| `pose_net.pth` | InqazPoseNet | ResNet-34 | Silhouettes for Human Posture | **88.4%** |
| `pose_net_labels.json` | PoseNet class labels | — | — | — |
| `pose_net_curves.png` | Training loss/acc plot | — | — | — |
| `pose_net_confusion.png` | Confusion matrix | — | — | — |

## How to Regenerate

Run the training pipeline from the repository root **in this exact order**:

```bash
# 1. Download datasets  (AIDER is free; posture requires Kaggle token)
python scripts/download_aider.py
python scripts/download_posture_dataset.py

# 2. Train
python scripts/train_scene_net.py
python scripts/train_pose_net.py --data-dir data/posture

# 3. Evaluate — prints accuracy and saves confusion matrix PNGs here
python scripts/evaluate_models.py
```

Full instructions in `docs/DEVELOPER.md`.

## Notes

- The backend (`backend/api/main.py`) raises `FileNotFoundError` with a clear
  message if either `.pth` file is missing — training must be run before starting
  the server.
- Both models use the **ResNet-34** architecture loaded via `timm`. The architecture
  string is stored inside each checkpoint under the `architecture` key.
- The `InqazPoseNet` was trained on the **Silhouettes for Human Posture Recognition**
  dataset (Kaggle: `mexwell/silhouettes-for-human-posture-recognition`), **not** the
  C2A dataset. C2A was evaluated and rejected — see `docs/DATASETS.md` for details.
