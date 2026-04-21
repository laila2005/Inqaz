# Inqaz — Developer Guide

> **إنقاذ** — Egypt Emergency AI Response System  
> This guide is for developers joining the project. Read it before touching any code.

---

## What is Inqaz?

Inqaz is a **production-grade emergency response system** that uses computer vision
to automatically detect accidents and disasters from mobile camera footage, classify
their severity, and dispatch the appropriate emergency services in real time.

A first responder or bystander opens the Flutter mobile app, points the camera at
a scene, and the system:

1. Captures video frames and sends them to the backend
2. Classifies the **scene type** (fire, flood, crash, etc.)
3. Estimates the **pose of any visible victims** (lying, sitting, upright)
4. Computes a **severity score** (0–100)
5. Automatically triggers **emergency dispatch** if the score crosses a threshold
6. Logs the event and displays it on an **operator dashboard**

---

## Repository Layout

```
Inqaz/
├── backend/                    # Python FastAPI server — the AI brain
│   ├── api/
│   │   └── main.py             # All REST endpoints (see API section below)
│   ├── core/
│   │   ├── scene_ai.py         # InqazSceneNet inference (disaster classifier)
│   │   ├── injury_mode.py      # InqazPoseNet inference (human pose classifier)
│   │   ├── crash_mode.py       # OpenCV motion analysis (for driver/crash mode)
│   │   ├── frame_buffer.py     # Temporal validation — prevents single-frame false alarms
│   │   ├── analyzer.py         # Severity score formulas
│   │   └── database.py         # SQLite event logging
│   ├── dashboard/              # Operator command center (HTML/CSS/JS, no framework)
│   │   ├── index.html
│   │   └── style.css
│   ├── moi_integration/        # Ministry of Interior dispatch integration stubs
│   ├── models/                 # Trained .pth checkpoints (NOT in Git)
│   │   ├── scene_net.pth       # InqazSceneNet weights
│   │   ├── pose_net.pth        # InqazPoseNet weights
│   │   ├── scene_net_labels.json
│   │   └── pose_net_labels.json
│   └── requirements.txt
│
├── mobile_app/                 # Flutter app (iOS + Android)
│   ├── lib/
│   │   ├── main.dart           # App entry point
│   │   ├── theme.dart          # Design system
│   │   ├── screens/            # UI screens (home, camera, results, etc.)
│   │   ├── widgets/            # Reusable UI components
│   │   ├── services/           # API calls, GPS, camera
│   │   └── models/             # Dart data models (mirrors backend JSON)
│   └── pubspec.yaml
│
├── scripts/                    # One-off scripts for training and setup
│   ├── download_aider.py           # Download AIDER disaster image dataset
│   ├── download_c2a.py             # Old C2A downloader (kept for reference)
│   ├── download_posture_dataset.py # Download Silhouettes posture dataset (USE THIS)
│   ├── train_scene_net.py          # Train InqazSceneNet (ResNet-34 on AIDER)
│   ├── train_pose_net.py           # Train InqazPoseNet (ResNet-34 on Silhouettes)
│   ├── evaluate_models.py          # Generate accuracy + confusion matrix reports
│   ├── seed_dashboard.py           # Insert fake events for dashboard testing
│   └── test_ai.py                  # End-to-end smoke test against live backend
│
├── data/                       # Datasets — NOT committed to Git  
│   ├── _raw_aider/             # Raw AIDER download
│   ├── _raw_c2a/               # Raw C2A download (not used for training)
│   ├── aider/                  # Prepared AIDER (ImageFolder layout)
│   └── posture/                # Prepared Silhouettes dataset (USE FOR TRAINING)
│
└── docs/
    ├── DATASETS.md             # Dataset rationale and reproduction steps
    └── DEVELOPER.md            # This file
```

---

## Architecture Deep Dive

### The Two AI Modes

The backend operates in two distinct modes depending on the API endpoint called:

#### Mode A — Scene / Crash Mode (`POST /api/v1/analyze/crash`)
Used when the camera is pointed at an **external scene** (a burning building,
flooded street, car crash).

```
JPEG frame
  └─► InqazSceneNet (ResNet-34)
        └─► top_prediction: "traffic_accident" (confidence: 87.4%)
              └─► severity_score: 74  ──►  tier: MEDIUM
                    └─► requires_dispatch: True
```

#### Mode B — Injury Mode (`POST /api/v1/analyze/injury`)
Used when the camera is pointed at a **person** to assess their condition.

```
JPEG frame
  └─► InqazPoseNet (ResNet-34)
        └─► pose_class: "lying" (confidence: 94.6%)
              └─► urgency: CRITICAL
                    └─► immobility_score: 1.0  ──►  severity: high
```

### Temporal Validation (`frame_buffer.py`)

A single frame can produce false positives. The `FrameBuffer` class collects
**N consecutive frames** (default: 5) and only triggers a dispatch alert if
the severity score crosses the threshold in the **majority** of frames.

This is the system's main defense against:
- Motion blur artifacts
- Partial occlusions (someone walking in front of the camera)
- Environmental lighting flashes

### Severity Scoring (`analyzer.py`)

**Crash mode score:**
```
Score = Deformation(40%) + Smoke(20%) + Debris(30%) + SpeedDrop(10%)
```

**Injury mode score:**
```
Score = BloodRatio(30%) + Immobility(30%) + PoseAngle(20%) + SkinDrop(20%)
```

All inputs normalized to 0–100. Score maps to:
- **SEVERE** (71–100) → Immediate dispatch
- **MEDIUM** (41–70) → Dispatch + notify
- **MILD** (0–40) → Log and monitor

---

## AI Model Details

### InqazSceneNet

| Property | Value |
|---|---|
| Architecture | ResNet-34 (via `timm`) |
| Input | 224×224 RGB image |
| Output | 5-class softmax |
| Training dataset | AIDER (~7,700 images) |
| Val accuracy | **94.3%** |
| Confidence gate | Predictions below 55% confidence default to `normal` |
| Checkpoint | `backend/models/scene_net.pth` |

Classes and severity mapping:

| Class | Severity Base | Tier |
|---|---|---|
| `fire` | 90 | SEVERE |
| `collapsed_building` | 85 | SEVERE |
| `traffic_accident` | 60–85 (confidence-weighted) | MEDIUM |
| `flood` | 60 | MEDIUM |
| `normal` | 0 | MILD |

### InqazPoseNet

| Property | Value |
|---|---|
| Architecture | ResNet-34 (via `timm`) |
| Input | 224×224 RGB image |
| Output | 5-class softmax |
| Training dataset | Silhouettes for Human Posture Recognition (4,800 images) |
| Val accuracy | **88.4%** |
| Confidence gate | Predictions below 50% confidence default to `upright` (safe) |
| Checkpoint | `backend/models/pose_net.pth` |

Classes and urgency mapping:

| Class | Urgency | Immobility Score |
|---|---|---|
| `lying` | CRITICAL | 1.0 |
| `bent` | MEDIUM | 0.6 |
| `kneeling` | LOW | 0.3 |
| `sitting` | LOW | 0.3 |
| `upright` | SAFE | 0.0 |

> **Note on kneeling:** This class has low recall (2.8%) because it was
> synthesized from `bent` images. This is acceptable — both map to LOW/MEDIUM
> urgency and neither will suppress a CRITICAL `lying` detection.

---

## API Reference

Base URL: `http://<server-ip>:8000`

### `POST /api/v1/analyze/crash`

Analyze an image for disaster scene classification.

**Request:** `multipart/form-data`
- `file` — JPEG/PNG image bytes

**Response:**
```json
{
  "top_prediction": "traffic_accident",
  "top_confidence": 87.4,
  "all_scores": {
    "fire": 2.1,
    "flood": 0.8,
    "collapsed_building": 3.3,
    "traffic_accident": 87.4,
    "normal": 6.4
  },
  "severity_score": 74,
  "tier": "MEDIUM",
  "requires_dispatch": true
}
```

### `POST /api/v1/analyze/injury`

Analyze an image for human pose and injury urgency.

**Request:** `multipart/form-data`
- `file` — JPEG/PNG image bytes

**Response:**
```json
{
  "pose_class": "lying",
  "pose_confidence": 0.946,
  "urgency": "CRITICAL",
  "immobility_score": 1.0,
  "blood_ratio": 0.0,
  "skin_intensity_drop": 0.0,
  "pose_angle": 90.0
}
```

> `blood_ratio`, `skin_intensity_drop`, and `pose_angle` are legacy compatibility
> fields preserved from the old Haar Cascade implementation. They are always 0.0
> except `pose_angle` which is 90.0 for `lying`.

### `GET /api/v1/events`

Returns recent emergency events logged to the database.

### `GET /dashboard`

Serves the operator command center HTML dashboard.

---

## Setting Up for Development

### Prerequisites

- Python 3.11+
- Flutter 3.x + Dart SDK
- A Kaggle account (for downloading the posture dataset)

### Backend Setup

```bash
# 1. Install Python dependencies
cd "G:\Nazra App"
pip install -r backend/requirements.txt

# 2. Train models (first time only — takes ~45-90 min on CPU)
python scripts/download_aider.py
python scripts/download_posture_dataset.py    # needs kaggle.json
python scripts/train_scene_net.py
python scripts/train_pose_net.py --data-dir data/posture
python scripts/evaluate_models.py             # verify accuracy targets

# 3. Optionally seed the dashboard with fake events
python scripts/seed_dashboard.py

# 4. Start the backend
cd backend
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

### Flutter App Setup

```bash
cd "G:\Nazra App\mobile_app"
flutter pub get

# Set your backend IP in:
# lib/services/api_service.dart  →  static const String baseUrl = "http://<IP>:8000";

flutter run
```

### Quick Smoke Test

After the backend is running:
```bash
cd "G:\Nazra App"
python scripts/test_ai.py
```

This sends sample images to both endpoints and verifies the JSON contract
matches what the Flutter app expects.

---

## Common Mistakes to Avoid

| Mistake | Correct Approach |
|---|---|
| Editing `scene_ai.py` to use a different model architecture without retraining | Architecture is hardcoded as `resnet34` in both the training and inference scripts — they must match |
| Assuming `pose_net.pth` uses the C2A dataset | It uses the **Silhouettes** dataset. C2A was tried and rejected (see `docs/DATASETS.md`) |
| Running training on GPU without CUDA-compatible PyTorch | Install `torch` with CUDA: `pip install torch --index-url https://download.pytorch.org/whl/cu118` |
| Committing `.pth` files to Git | `.gitignore` blocks them — model files are ~85 MB each, regenerate them from scripts |
| Changing the API response JSON shape | The Flutter app parses this shape exactly — any rename breaks the app |

---

## Tech Stack

| Layer | Technology |
|---|---|
| AI Training | PyTorch 2.x + timm (ResNet-34 backbone) |
| AI Inference | PyTorch CPU (GPU transparent via `torch.device`) |
| Backend | FastAPI + Uvicorn |
| Database | SQLite (via Python `sqlite3`) |
| Dashboard | Vanilla HTML/CSS/JS (no framework) |
| Mobile App | Flutter 3.x + Dart |
| Dataset Tools | kagglehub + huggingface_hub |

---

## Known Issues & Future Work

| Issue | Severity | Notes |
|---|---|---|
| `kneeling` class low recall | Low | Acceptable (same urgency tier as `bent`) |
| No GPU auto-configuration | Medium | Must manually pass `--device cuda` to train scripts |
| MOI integration is stubbed | High | `moi_integration/` directory contains placeholder code |
| No authentication on API | High | Backend has no auth — deploy behind VPN or add API key middleware before production |
| SQLite not suitable for concurrent load | Medium | Replace with PostgreSQL if multiple operators write simultaneously |

---

*Last updated: April 2026 — after InqazPoseNet retraining with Silhouettes dataset.*
