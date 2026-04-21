# backend/models/

This directory stores the trained model checkpoints for Inqaz.

| File                      | Model           | Architecture      | Dataset | Size    |
|---------------------------|-----------------|-------------------|---------|---------|
| `scene_net.pth`           | InqazSceneNet   | EfficientNet-B0   | AIDER   | ~20 MB  |
| `scene_net_labels.json`   | SceneNet labels | —                 | AIDER   | < 1 KB  |
| `scene_net_curves.png`    | Training plot   | —                 | —       | —       |
| `pose_net.pth`            | InqazPoseNet    | MobileNetV3-Small | C2A     | ~6 MB   |
| `pose_net_labels.json`    | PoseNet labels  | —                 | C2A     | < 1 KB  |
| `pose_net_curves.png`     | Training plot   | —                 | —       | —       |

## How to Generate These Files

Run the training scripts **in order**:

```bash
# Step 1 — Download datasets
python scripts/download_aider.py
python scripts/download_c2a.py

# Step 2 — Train models
python scripts/train_scene_net.py
python scripts/train_pose_net.py

# Step 3 — Evaluate
python scripts/evaluate_models.py
```

## Notes

- `.pth` files are **not** committed to Git (they are in `.gitignore`).
- Training must be run once before starting the FastAPI server.
- The server (`backend/api/main.py`) will raise `FileNotFoundError` with a
  helpful message if `scene_net.pth` or `pose_net.pth` are missing.
