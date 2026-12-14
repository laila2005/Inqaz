# Inqaz (إنقاذ) — Egypt Highway Emergency Response AI

[![AI Engine: PyTorch](https://img.shields.io/badge/AI_Engine-PyTorch_2.x-EE4C2C?style=flat-square&logo=pytorch)](https://pytorch.org/)
[![Backend: FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Mobile: Flutter](https://img.shields.io/badge/Mobile-Flutter_3.x-02569B?style=flat-square&logo=flutter)](https://flutter.dev/)
[![Status: Prototype](https://img.shields.io/badge/Status-Prototype_%2F_Simulation-orange?style=flat-square)](#6-honest-status)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)
[![CI](https://github.com/laila2005/Inqaz/actions/workflows/ci.yml/badge.svg)](https://github.com/laila2005/Inqaz/actions/workflows/ci.yml)

**One-line pitch:** a prototype that classifies highway-incident photos with computer vision (fire / flood / collapsed building / traffic accident / normal, plus person posture) and shows the result, with a *simulated* dispatch plan, on an operator dashboard and a Flutter app.

**What it does.** A Flutter app (driver / bystander modes) sends a compressed JPEG plus GPS to a FastAPI backend. The backend runs two PyTorch ResNet-34 classifiers (scene and person posture), an OpenCV frame-analysis step, and a 3-of-5 frame confirmation buffer, then builds a dispatch report (which Egyptian emergency numbers and how many units *would* be needed), stores it in SQLite or PostgreSQL, and pushes it to a dashboard over WebSocket.

**Important:** the dispatch step is a simulation. `AlertSystem` is constructed with `simulation_mode=True` in `backend/api/main.py`; it prints, logs and stores the plan but contacts no emergency service, SMS gateway or ambulance system. Nothing here has been tested on real highway footage or with any government body. See [Honest status](#6-honest-status) and [What it cannot do (yet)](#7-what-it-cannot-do-yet).

---

## 1. System Architecture

```
                       ┌──────────────────────────────────────┐
                       │           FLUTTER MOBILE APP         │
                       │     (Bystander / Driver Streams)      │
                       └──────────────────┬───────────────────┘
                                          │
                                   ~18 KB (per code comment)
                                   JPEG + GPS Coords
                                          │
                                          ▼
                       ┌──────────────────────────────────────┐
                       │          FASTAPI BACKEND API         │
                       │           (Uvicorn Daemon)           │
                       └──────────────────┬───────────────────┘
                                          │
                                          ├─► InqazSceneNet (ResNet-34 + CV)
                                          ├─► InqazPoseNet (PoseMLP Norm Coords)
                                          └─► FrameBuffer Temporal Validation
                                                  │
                                                  ▼
                       ┌──────────────────────────────────────┐
                       │        GLASSMORPHIC CONTROL ROOM     │
                       │    (Live WebSockets Operations Grid) │
                       └──────────────────────────────────────┘
```

---

## 2. Core Platform Components

### 📱 Flutter Mobile App (`mobile_app/`)
*   **On-device inference code path**: `local_inference_service.dart` / `isolate_inference_service.dart` load `scene_net.tflite` and `pose_mlp.tflite` through `tflite_flutter` in a background isolate. **The two `.tflite` files committed in `mobile_app/assets/models/` are 35-byte text placeholders ("MOCK TFLITE MODEL FILE"), not trained models**, and the isolate falls back to simulated/mock responses when they cannot be loaded. `scripts/export_to_tflite.py` exists to produce real files; no real exported model is in the repo. The latency and "100% offline" claims in earlier versions of this README were not measured and have been removed.
*   **Keypoint preprocessor**: `local_inference_service.dart` takes the 17 COCO-style joints from Google ML Kit pose detection and normalises them (pelvis-centred, torso-scaled) before the PoseMLP step. Not verified against a real trained `.tflite` model.
*   **"Ameena" voice coach (scripted)**: `bystander_mode_screen.dart` matches keywords (Arabic/English) for bleeding, fractures, choking and burns to **fixed, pre-written first-aid replies** and reads them with the device text-to-speech engine (`flutter_tts`). It is not a language model, and the text has not been reviewed by a medical professional. A CPR metronome toggle is in the same file.
*   **BLE mesh relay (simulated)**: `BleMeshRelayService` in `offline_storage_service.dart` does **not** use Bluetooth. A timer invents peers from a hard-coded list ("Cairo-Alex Patrol #12", etc.). The UI and tests exercise this simulation only; real peer-to-peer relaying is not implemented. Offline report queueing with `shared_preferences` is real code.

### 🧠 High-Performance AI API (`backend/core/`)
*   **Dual-persistence database adapter** (`database.py`): SQLite by default; PostgreSQL when `DATABASE_TYPE=postgres` and `DATABASE_URL` are set in the environment (for example a Supabase connection string). No connection details are stored in the repo. (An earlier version of this README printed a Supabase project reference; it has been removed.)
*   **InqazSceneNet**: ResNet-34 (via `timm`) classifier for `fire`, `flood`, `collapsed_building`, `traffic_accident`, `normal`, fine-tuned on the public AIDER dataset (`scripts/train_scene_net.py`). `docs/DATASETS.md` and `backend/models/README.md` state **94.3% validation accuracy** (single 80/20 split). The training output, confusion matrix and checkpoint are *not* in this repo (`backend/models/*.pth|png` are git-ignored), so the figure cannot be re-checked from the repository alone. `scripts/train_scene_net_cv.py` implements 5-fold cross-validation and temperature scaling (the learnable temperature is *initialised* at 1.5; no fitted value or cross-validated accuracy is recorded in the repo). The earlier README line "5-fold CV, 94.3%, T = 1.500" is therefore **unverified** and has been removed. Note also that `train_scene_net_cv.py` does not save a `scene_net.pth`; only `train_scene_net.py` does.
*   **InqazPoseNet**: two parts. (1) A ResNet-34 image classifier (`bent / kneeling / lying / sitting / upright`) trained on the public Kaggle "Silhouettes for Human Posture Recognition" dataset, documented at 88.4% validation accuracy in `docs/DATASETS.md` (the `injury_mode.py` docstring says 88.2%; the two disagree and neither is backed by an output file in the repo). The `kneeling` class is synthesised by copying 15% of `bent` images and has 2.8% recall per `docs/DATASETS.md`. (2) A small `PoseMLP` on 17 keypoints (`scripts/pose_keypoint_pipeline.py`) that is trained and "validated" on **synthetic keypoints generated with `np.random`**; the "100% / 99%+ accuracy" it prints says nothing about real people and the README no longer repeats it.
*   **OpenCV crash heuristics** (`crash_mode.py`): MOG2 background subtraction, contour counts and a smoke-colour ratio on the moving foreground. The "speed drop" term is a crude stand-in (the code comments say velocity tracking is mocked); there is no real vehicle velocity estimation. In `/analyze/crash` this contributes 30% of a blended severity score (70% from SceneNet).
*   **FrameBuffer temporal filter**: a dispatch is only built after at least 3 of the last 5 frames flag danger (`FrameBuffer(buffer_size=5, confirmation_threshold=3)`).
*   **Security**: HMAC-SHA256 request signing and a per-device rate limiter for the mobile endpoints, JWT login for the dashboard. The device keys and the dashboard login are **hard-coded demo values** in the source (`backend/core/security.py`, `backend/api/main.py`); they protect nothing real and must be replaced before any deployment.

### 🚨 Command Operations Center Dashboard (`backend/dashboard/`)
*   **Dashboard UI**: two front-ends are in the repo: a vanilla HTML/JS dashboard (`backend/dashboard/`) and a React + Vite + Tailwind dashboard (`backend/dashboard-react/`, must be built with `npm run build`; `/dashboard` serves its `dist/` if present and otherwise falls back to the vanilla one). Incident table, Leaflet map, analytics, status/notes updates, English/Arabic layouts.
*   **Canvas keypoint Overlay:** Decodes JPEG telemetry frames and overlays glowing joint coordinates and connecting skeletal bone vectors directly inside the incident modal.
*   **Egypt Hospital GPS ETA Router:** Selects the closest prominent Egyptian university medical center (e.g., Kasr El Aini, El Demerdash, Asyut, Alexandria) based on Haversine distance. Outputs ETAs and highway routing paths.
*   **Web Audio API Synth Sirens:** Generates square-wave dual-tone emergency sirens for critical incidents and sine-wave chimes for minor alarms.

---

## 3. Directory Layout

```
Inqaz/
├── backend/                    # Python FastAPI server
│   ├── api/main.py             # REST API endpoints
│   ├── core/
│   │   ├── scene_ai.py         # InqazSceneNet (ResNet-34 scene classifier)
│   │   ├── injury_mode.py      # InqazPoseNet (Normalized Joint PoseMLP Dense Net)
│   │   ├── crash_mode.py       # OpenCV Motion & Deformation Analyzer
│   │   ├── frame_buffer.py     # Temporal validation buffer
│   │   └── database.py         # SQLite / PostgreSQL adapter
│   ├── moi_integration/alert_system.py  # Dispatch planner (SIMULATION only)
│   ├── dashboard/              # Vanilla HTML/CSS/JS dashboard
│   ├── dashboard-react/        # React + Vite dashboard (build required)
│   └── models/                 # Label files only; .pth checkpoints are git-ignored (train them)
│
├── mobile_app/                 # Flutter mobile application
│   ├── lib/
│   │   ├── screens/            # Bystander & Driver Camera screens
│   │   ├── services/           # Compression, local inference, offline queue (BLE mesh is simulated)
│   │   └── widgets/            # Connection state visualizers
│   └── pubspec.yaml
│
├── scripts/                    # Setup, training, and simulation scripts
│   ├── train_scene_net.py      # Train SceneNet (saves backend/models/scene_net.pth)
│   ├── train_scene_net_cv.py   # 5-fold CV + temperature scaling experiment (does not save scene_net.pth)
│   ├── train_pose_net.py       # Train PoseMLP keypoint posture engine
│   ├── seed_dashboard.py       # Seed dashboard SQLite database
│   ├── demo_mode.py            # Simulated end-to-end incident streaming
│   └── test_ai.py              # Post-training smoke test (needs trained models + datasets)
│
├── tests/                      # Playwright / Cypress dashboard specs (need a running server)
└── docs/
    ├── DATASETS.md             # Dataset acquisition and rationale
    └── DEVELOPER.md            # Onboarding & architectural guide
```

---

## 4. Setup & Deployment Guide

### A. Backend Setup

The backend **will not start until the two ResNet-34 checkpoints exist** (`scene_net.pth`, `pose_net.pth`); it raises `FileNotFoundError` otherwise. They are not in the repo, so you must train them first. Datasets are public (AIDER from Hugging Face, Silhouettes from Kaggle, which needs your own Kaggle token); no dataset is stored in the repo.

1. **Install dependencies:**
   ```bash
   pip install -r backend/requirements.txt
   pip install psycopg2-binary PyJWT   # imported by backend code but missing from requirements.txt
   ```
2. **Download datasets and train** (CPU training takes a long time; see `docs/DEVELOPER.md`):
   ```bash
   python scripts/download_aider.py
   python scripts/download_posture_dataset.py   # requires your own Kaggle API token
   python scripts/train_scene_net.py            # writes backend/models/scene_net.pth
   python scripts/train_pose_net.py --data-dir data/posture   # writes backend/models/pose_net.pth
   python scripts/evaluate_models.py            # prints accuracy on the validation split
   ```
3. **Seed the database and boot the API:**
   ```bash
   python scripts/seed_dashboard.py
   python -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --reload
   ```
   Optional: set `INQAZ_SECRET_KEY` (JWT signing key) and `DATABASE_TYPE=postgres` + `DATABASE_URL` for PostgreSQL.

### B. Mobile App Setup (Flutter)
1. Fetch dependencies and point the app at the backend (`10.0.2.2` reaches the host machine from an Android emulator) (`SERVER_IP=10.0.2.2` for emulator):
   ```bash
   cd mobile_app
   flutter pub get
   ```
2. Deploy the application onto your emulator or testing handset:
   ```bash
   flutter run --debug --dart-define=SERVER_IP=10.0.2.2
   ```

### C. Demo and tests
With the backend running and datasets downloaded, `python scripts/demo_mode.py` pushes real AIDER / posture images through the API and opens the dashboard at `http://localhost:8000/dashboard`. The dashboard login is a hard-coded demo account defined in `backend/api/main.py`.

Tests that exist (none are run in CI and I have not re-run them for this README):
- `mobile_app/test/*.dart`: Flutter unit tests for providers and the offline queue (`cd mobile_app && flutter test`). They exercise the *simulated* BLE mesh.
- `tests/playwright/dashboard.spec.js`, `tests/cypress/integration/dashboard.spec.js`: browser specs for the dashboard login and views; they expect a server already running on `localhost:8000`. There is no `package.json` at the repo root, so you must install Playwright/Cypress yourself.
- `scripts/test_ai.py`: smoke test for the trained models (needs checkpoints and datasets).
There are no automated backend (pytest) tests.

---

## 5. Operations Triage Matrix

The tiers are the thresholds used by the dashboard; scene severities come from a fixed table in `scene_ai.py` (fire 90, collapsed building 85, traffic accident 70, flood 60, normal 0), not from a clinical or official standard. The emergency numbers (122/123/128/180) are as listed in `alert_system.py`; confirm them before relying on them.

```
   Severity Score (0 - 100)
       ├── 71 - 100 ──► SEVERE  ──► Siren Sound ──► Simulated EMS/Ambulance (123) dispatch plan
       ├── 41 - 70  ──► MEDIUM  ──► Chime Sound ──► Simulated patrol / traffic (122/128) plan
       └── 0 - 40   ──► MILD    ──► Log Event   ──► Monitor and Clear Scene
```

---

## 6. Honest status

- **Stage:** academic / portfolio prototype, developed by one author (git history: a single contributor). Not deployed, not field-tested, not production-ready.
- **Works as code:** FastAPI endpoints, HMAC auth + rate limit, frame-confirmation buffer, dispatch *planning*, DB persistence, dashboard, Flutter UI, training and evaluation scripts.
- **Simulated or placeholder:** emergency dispatch (`simulation_mode=True`), BLE mesh, on-device TFLite models (placeholder files), `speed_drop` in the OpenCV analyser, the offline "mock dispatch" shown by the driver screen when the server is unreachable.
- **Model numbers (unverified here):** 94.3% (scene) and 88.4% (posture) are quoted from `docs/DATASETS.md` and commit messages. No evaluation output or notebook is committed, so I could not verify them. They are validation-split figures on public datasets, not real-world accuracy.
- **Datasets:** AIDER (Hugging Face) and Silhouettes for Human Posture Recognition (Kaggle). Both public; nothing is vendored. No private data found in the repo. `screenshot*.png` are emulator screenshots of the app.
- **License:** MIT, see [`LICENSE`](LICENSE).
- **Affiliation:** not affiliated with, endorsed by, or built for the Egyptian Ministry of Interior (an earlier footer implied this; the repo contains no evidence of it). The `moi_integration` folder name only reflects intended direction.

## 7. What it cannot do (yet)

- Contact any real emergency service, send SMS/calls, or integrate with an ambulance/CAD system.
- Run trained models on the phone: the shipped `.tflite` files are placeholders.
- Relay incidents over real Bluetooth LE.
- Estimate vehicle speed or impact, or analyse real dashcam video (the crash analyser is a heuristic over single frames; HTTP endpoints take JPEG frames, not a live stream). Describing it as "real-time" would be inaccurate: the WebSocket only pushes finished incident reports to the dashboard.
- Show reproducible accuracy: no committed evaluation artefacts; posture model trained on silhouettes (controlled poses), so domain shift to roadside photos is expected; `kneeling` is effectively unlearned.
- Run securely out of the box: demo credentials, hard-coded device keys, in-memory refresh tokens, `allow_origins=["*"]` CORS. `backend/requirements.txt` also omits `psycopg2` and `PyJWT`.
- Replace a human operator or medical judgement. Scripted first-aid replies are not medical advice.
