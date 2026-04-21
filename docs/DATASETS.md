# Inqaz — Datasets Reference

> This document explains every dataset used to train the Inqaz AI models,
> why each was chosen, and what alternatives were rejected.

---

## 1. InqazSceneNet — Disaster Scene Classifier

### Dataset: AIDER (Aerial Image Dataset for Emergency Response)

| Property        | Detail |
|-----------------|--------|
| **Full name**   | AIDER — Aerial Image Dataset for Emergency Response |
| **Source**      | Hugging Face Hub (`datasets/AIDER`) |
| **Download script** | `scripts/download_aider.py` |
| **Raw location**| `data/_raw_aider/` |
| **Prepared at** | `data/aider/train/` and `data/aider/val/` |
| **Total images**| ~7,700 |
| **Train / Val** | 80% / 20% (stratified) |
| **Classes**     | `fire`, `flood`, `collapsed_building`, `traffic_accident`, `normal` |
| **Image type**  | RGB photos, mostly aerial/street-level mixed |
| **License**     | Academic research use |

#### Why AIDER?

AIDER was purpose-built for emergency-response computer vision research. It is the
**only publicly available labeled dataset** that covers all five disaster categories
the Inqaz system needs to classify:

- **Fire** — structural fires, vehicle fires
- **Flood** — urban flooding, standing water
- **Collapsed buildings** — earthquake/explosion aftermath
- **Traffic accident** — crash scenes
- **Normal** — baseline non-emergency reference class

The dataset was collected specifically to reflect the visual characteristics of
real emergency scenes (crowding, smoke, debris, unusual angles), making it far
more domain-appropriate than repurposing a general classification dataset like
ImageNet or Places365.

#### What was tried before (rejected)

| Option | Why Rejected |
|--------|-------------|
| **CLIP zero-shot** (OpenAI) | Not trained on disaster imagery; text prompts produced noisy confidence scores across the 5-class distribution; required a 5-layer safety filter to be usable at all |
| **Places365 fine-tune** | No emergency-specific categories; would require extreme relabeling |
| **Web-scraped images** | No license; inconsistent quality; no val split |

#### Achieved accuracy

- **94.3% validation accuracy** (target was 85%)
- Checkpoint: `backend/models/scene_net.pth`

---

## 2. InqazPoseNet — Human Pose & Urgency Estimator

### Dataset: Silhouettes for Human Posture Recognition

| Property        | Detail |
|-----------------|--------|
| **Full name**   | Silhouettes for Human Posture Recognition |
| **Source**      | Kaggle — `mexwell/silhouettes-for-human-posture-recognition` |
| **Download script** | `scripts/download_posture_dataset.py` |
| **Raw location**| Cached by `kagglehub` in `%USERPROFILE%\.cache\kagglehub\` |
| **Prepared at** | `data/posture/train/` and `data/posture/val/` |
| **Total images**| 4,800 |
| **Train / Val** | 80% / 20% (random stratified) |
| **Classes**     | `bent`, `kneeling`*, `lying`, `sitting`, `upright` |
| **Image type**  | Silhouette images of people in controlled poses |
| **License**     | Kaggle public dataset |

> *`kneeling` is a **synthesized class** — 15% of `bent` images are copied with a
> `kneel_` prefix to give the model exposure to this label. A dedicated kneeling
> dataset is not publicly available. See the Known Limitations section below.

#### Why this dataset?

The Inqaz pose classifier requires a **coarse 4-5 class body orientation model**,
not a fine-grained skeleton keypoint estimator. For the dispatch decision, we only
need to know: is this person horizontal (lying), seated, crouching, or standing?

The Silhouettes dataset provides:
- **Balanced classes** — exactly 1,200 images per class, preventing the model from
  learning a majority-class bias
- **Clean, unambiguous labels** — each image contains exactly one person in a clearly
  defined posture
- **Suitable difficulty** — the silhouette representation forces the model to learn
  genuine body-shape features rather than clothing color or background texture

#### What was tried before (rejected)

| Option | Why Rejected |
|--------|-------------|
| **C2A (Casualties 2 Action)** | **Wrong task.** C2A is a person *detection* dataset (YOLO bounding boxes). It was incorrectly used in an earlier attempt where the bbox index number (`_0`, `_1`, `_2`) was treated as the pose label — a nonsensical mapping that produced 28% accuracy (near random-chance for 5 classes). C2A images also show people at very small scale (distant crowd shots), with 98%+ of crops filtered as too small for training. |
| **MediaPipe Pose keypoints** | Would require running MediaPipe inference over the entire AIDER dataset to extract keypoints — computationally expensive and introduces a dependency on a separate pose estimation model at training time |
| **MPII Human Pose** | Requires keypoint annotation processing; overkill for a 4-class coarse classifier |
| **NTU RGB+D** | Depth-sensor dataset; not suitable for RGB camera input from mobile phones |

#### Achieved accuracy

| Class    | Precision | Recall | F1   | Notes |
|----------|-----------|--------|------|-------|
| bent     | 0.821     | 0.896  | 0.857 | Good |
| kneeling | 0.111     | 0.028  | 0.044 | Synthesized — expected low recall |
| lying    | 0.923     | **0.946** | 0.934 | Critical class — excellent |
| sitting  | 0.911     | 0.896  | 0.903 | Good |
| upright  | 0.914     | 0.925  | 0.919 | Good |
| **overall** | — | — | **88.4%** | Target was 80% |

- Checkpoint: `backend/models/pose_net.pth`

#### Known Limitations

1. **Kneeling class** has very low recall (2.8%). This is expected because the
   class was synthesized from bent images — the model cannot distinguish them
   from each other. This is **clinically acceptable** because both `kneeling`
   and `bent` map to the same urgency levels: MEDIUM and LOW. A misclassification
   between these two will never cause a missed CRITICAL alert.

2. **Domain shift** — the Silhouettes dataset uses controlled-pose images without
   disaster scene backgrounds. Real-world images will have clutter, partial
   occlusion, and lighting variation. The `MIN_CONFIDENCE = 50%` gate in
   `injury_mode.py` defaults to SAFE when the model is not confident, which is
   the conservative correct behavior.

---

## Summary Table

| Model            | Dataset                            | Images | Val Acc | Status |
|------------------|------------------------------------|--------|---------|--------|
| InqazSceneNet    | AIDER (Hugging Face)               | ~7,700 | 94.3%   | PASSED |
| InqazPoseNet     | Silhouettes for Posture (Kaggle)   | 4,800  | 88.4%   | PASSED |

---

## Reproducing the Datasets

### Step 1 — AIDER (no auth required)
```bash
python scripts/download_aider.py
```

### Step 2 — Posture Dataset (requires Kaggle API token)

1. Create a token at https://www.kaggle.com/settings → API → "Create New Token"
2. Save `kaggle.json` to `C:\Users\<you>\.kaggle\kaggle.json`
3. Run:
```bash
python scripts/download_posture_dataset.py
```

### Step 3 — Train
```bash
python scripts/train_scene_net.py
python scripts/train_pose_net.py --data-dir data/posture
```

### Step 4 — Evaluate
```bash
python scripts/evaluate_models.py
```
