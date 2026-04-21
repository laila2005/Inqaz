# Inqaz — Egypt Emergency AI Response System

> **إنقاذ** — AI-powered Emergency Detection, Triage & Dispatch Platform

An end-to-end emergency response system that uses computer vision to detect
accidents and disasters from mobile camera footage, classify scene severity,
and automatically dispatch the appropriate emergency services in real time.

---

## System Architecture

```
┌─────────────────────┐       HTTP/JSON        ┌──────────────────────────┐
│   Flutter Mobile    │ ─────────────────────> │   FastAPI Backend        │
│   (iOS / Android)   │ <──── Results ──────   │   (Python · CPU/GPU)     │
│                     │                         │                          │
│  · Camera capture   │                         │  InqazSceneNet (ResNet)  │
│  · GPS location     │                         │  InqazPoseNet  (ResNet)  │
│  · Live severity    │                         │  Frame buffer + dispatch │
│  · Dispatch alerts  │                         │  SQLite event log        │
└─────────────────────┘                         └──────────────────────────┘
                                                          │
                                                 ┌────────┴────────┐
                                                 │  Dashboard      │
                                                 │  (HTML/CSS/JS)  │
                                                 └─────────────────┘
```

---

## Project Structure

```
Inqaz/
├── backend/                    # Python FastAPI server
│   ├── api/main.py             # REST API endpoints
│   ├── core/
│   │   ├── scene_ai.py         # InqazSceneNet — disaster scene classifier
│   │   ├── injury_mode.py      # InqazPoseNet  — human pose estimator
│   │   ├── crash_mode.py       # OpenCV motion analysis (driver/crash mode)
│   │   ├── frame_buffer.py     # Multi-frame temporal validation
│   │   ├── analyzer.py         # Severity score computation
│   │   └── database.py         # SQLite event logging
│   ├── dashboard/              # Operator command center (HTML/CSS/JS)
│   ├── moi_integration/        # Ministry of Interior alert stubs
│   ├── models/                 # Trained .pth checkpoints (NOT in Git)
│   └── requirements.txt
│
├── mobile_app/                 # Flutter application (iOS + Android)
│   └── lib/
│       ├── screens/            # App screens
│       ├── widgets/            # Reusable UI components
│       ├── services/           # API, GPS, camera services
│       └── models/             # Dart data models
│
├── scripts/                    # Training & utility scripts
│   ├── download_aider.py             # Download AIDER disaster dataset
│   ├── download_posture_dataset.py   # Download Silhouettes posture dataset
│   ├── train_scene_net.py            # Train InqazSceneNet
│   ├── train_pose_net.py             # Train InqazPoseNet
│   ├── evaluate_models.py            # Validate trained models
│   ├── seed_dashboard.py             # Seed dashboard with test data
│   └── test_ai.py                    # End-to-end API smoke test
│
├── data/                       # Datasets — NOT committed to Git
│
└── docs/
    ├── DATASETS.md             # Dataset rationale and reproduction guide
    └── DEVELOPER.md            # Full developer onboarding guide
```

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r backend/requirements.txt
```

### 2. Train AI Models (one-time setup, ~45–90 min on CPU)

> The model checkpoint files are NOT in Git. You must run training once.

```bash
# Step 1 — Download datasets
python scripts/download_aider.py
python scripts/download_posture_dataset.py   # requires Kaggle API token

# Step 2 — Train
python scripts/train_scene_net.py
python scripts/train_pose_net.py --data-dir data/posture

# Step 3 — Evaluate (should see SceneNet ~94%, PoseNet ~88%)
python scripts/evaluate_models.py
```

**Kaggle token setup** (for posture dataset):
1. Go to https://www.kaggle.com/settings → API → "Create New Token"
2. Save `kaggle.json` to `C:\Users\<you>\.kaggle\kaggle.json`

### 3. Run the Backend
```bash
cd backend
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

### 4. Run the Flutter App
```bash
cd mobile_app
flutter pub get
flutter run
```
> Set your machine's local IP in `lib/services/api_service.dart`.

---

## AI Models

Both models are **ResNet-34** backbones (via `timm`) fine-tuned on domain-specific datasets.
All inference runs server-side. The Flutter app only sends JPEG frames and receives JSON.

| Model | Dataset | Task | Val Accuracy |
|---|---|---|---|
| **InqazSceneNet** | AIDER (Hugging Face) | Disaster scene classification | **94.3%** |
| **InqazPoseNet** | Silhouettes for Human Posture (Kaggle) | Human pose estimation | **88.4%** |

**Scene Classes:**
`fire` (SEVERE) · `collapsed_building` (SEVERE) · `traffic_accident` (MEDIUM) · `flood` (MEDIUM) · `normal` (MILD)

**Pose Classes:**
`lying` (CRITICAL) · `bent` (MEDIUM) · `kneeling` (LOW) · `sitting` (LOW) · `upright` (SAFE)

> See `docs/DATASETS.md` for full dataset rationale and `docs/DEVELOPER.md` for
> API reference, architecture details, and development setup.

---

## Severity Tiers

| Tier | Score | Action |
|---|---|---|
| SEVERE | 71–100 | Immediate dispatch of all services |
| MEDIUM | 41–70 | Dispatch + notify nearest unit |
| MILD | 0–40 | Log and monitor |

---

## Tech Stack

- **AI/ML:** PyTorch 2.x · timm (ResNet-34) · OpenCV
- **Backend:** FastAPI · Uvicorn · Python 3.11+
- **Database:** SQLite
- **Mobile:** Flutter 3.x · Dart
- **Dashboard:** HTML · CSS · Vanilla JavaScript

---

*Built for the Egyptian emergency response ecosystem.*
