# Inqaz — Egypt Emergency AI Response System

> **إنقاذ** — AI-powered Emergency Detection, Triage & Dispatch Platform

An end-to-end emergency response system that uses computer vision and artificial intelligence to detect accidents, classify disaster scenes, and automatically dispatch the appropriate emergency services in real time.

---

## System Architecture

```
┌─────────────────────┐       HTTP/JSON        ┌──────────────────────────┐
│   Flutter Mobile    │ ──────────────────────> │   FastAPI Backend        │
│   (iOS / Android)   │ <────── Results ──────  │   (Python · CPU/GPU)     │
│                     │                         │                          │
│  · Camera capture   │                         │  InqazSceneNet (ResNet)  │
│  · GPS location     │                         │  InqazPoseNet  (ResNet)  │
│  · Live severity    │                         │  Frame buffer + dispatch │
│  · Dispatch alerts  │                         │  MOI integration         │
└─────────────────────┘                         └──────────────────────────┘
                                                          │
                                                 ┌────────┴────────┐
                                                 │  Dashboard      │
                                                 │  (HTML/CSS/JS)  │
                                                 └─────────────────┘
```

## Project Structure

```
Inqaz/
├── backend/                # Python FastAPI server
│   ├── api/
│   │   └── main.py         # REST API endpoints
│   ├── core/
│   │   ├── scene_ai.py     # InqazSceneNet — disaster scene classifier
│   │   ├── injury_mode.py  # InqazPoseNet — human pose estimator
│   │   ├── crash_mode.py   # OpenCV motion analysis (driver mode)
│   │   ├── frame_buffer.py # Multi-frame temporal validation
│   │   ├── analyzer.py     # Severity score computation
│   │   └── database.py     # Event logging
│   ├── dashboard/          # Command center web UI
│   ├── moi_integration/    # Ministry of Interior alert system
│   ├── models/             # Trained model checkpoints (not in Git)
│   └── requirements.txt
│
├── mobile_app/             # Flutter application
│   ├── lib/
│   │   ├── screens/        # App screens
│   │   ├── widgets/        # UI components
│   │   ├── services/       # API & location services
│   │   └── models/         # Data models
│   └── pubspec.yaml
│
├── scripts/                # Training & utility scripts
│   ├── download_aider.py   # Download AIDER disaster dataset
│   ├── download_c2a.py     # Download C2A human pose dataset
│   ├── train_scene_net.py  # Train InqazSceneNet (ResNet-34)
│   ├── train_pose_net.py   # Train InqazPoseNet (ResNet-34)
│   ├── evaluate_models.py  # Evaluate trained models
│   ├── seed_dashboard.py   # Seed dashboard with sample data
│   └── test_ai.py          # Post-training smoke test
│
└── data/                   # Datasets (not in Git — too large)
```

## Quick Start

### 1. Install Dependencies
```bash
pip install -r backend/requirements.txt
```

### 2. Train AI Models (one-time setup)
```bash
# Download datasets
python scripts/download_aider.py
python scripts/download_c2a.py

# Train
python scripts/train_scene_net.py
python scripts/train_pose_net.py

# Evaluate
python scripts/evaluate_models.py
```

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
> Set the server IP in `lib/services/api_service.dart` to your machine's local IP.

---

## AI Models

| Model | Architecture | Dataset | Task | Target Acc |
|---|---|---|---|---|
| InqazSceneNet | ResNet-34 | AIDER v1 | Disaster scene classification | ≥85% |
| InqazPoseNet | ResNet-34 | C2A | Human pose estimation | ≥80% |

**Scene Classes:** `fire` · `flood` · `collapsed_building` · `traffic_accident` · `normal`

**Pose Classes:** `lying` (CRITICAL) · `bent` (MEDIUM) · `sitting` (LOW) · `standing` (SAFE)

> Model `.pth` checkpoint files are **not** committed to Git due to file size.
> Run the training scripts above to generate them locally.

---

## Severity Tiers

| Tier | Score | Action |
|---|---|---|
| SEVERE | 71–100 | Immediate dispatch of all services |
| MEDIUM | 41–70 | Dispatch + notify nearest unit |
| MILD | 0–40 | Log and monitor |

---

## Tech Stack

- **AI/ML:** PyTorch · timm (ResNet-34) · OpenCV
- **Backend:** FastAPI · Python 3.11+
- **Mobile:** Flutter 3.x · Dart
- **Dashboard:** HTML · CSS · JavaScript

---

*Built for the Egyptian emergency response ecosystem.*
