# CHAKRAVYUH — AI-Powered Perimeter Security (prototype)

A software-only demonstration of a border/perimeter security monitoring
system, built by team HOGWARTS HACKERS (SIT, 2026). Five CV modules share
one FastAPI backend and one React dashboard:

1. **Hand gesture recognition** — MediaPipe HandLandmarker + a rule-based
   signal classifier (see `COMPATIBILITY.md` §6 for an honesty note on scope).
2. **Human detection + restricted-zone alerts** — YOLOv8n person detection
   against operator-drawn polygon zones, with live intrusion alerts.
3. **CCTV video upload + analysis** — upload footage, get an annotated video
   back plus an event timeline and summary stats.
4. **Authorized personnel vs. unverified-person detection** — an offline
   (no cloud API) LBPH face-recognition registry.
5. **Coverage reliability + human/background motion** — a camera's view can
   be blocked by trees, walls, weather or objects; this module continuously
   estimates, cell by cell, which parts of the frame are currently reliable
   (focus/exposure/contrast/edge-detail + frozen-frame detection), scores
   every restricted zone's coverage accordingly, and separates genuine human
   motion from background disturbance (foliage, vehicles, animals) using
   frame-difference regions checked against the YOLO person boxes from
   module 2. Everything is an estimate from pixels, not a claim the system
   can see through an obstruction — see `app/modules/coverage.py`.

Everything runs locally — no Docker, no paid APIs, no API keys. Three small
public model files are downloaded automatically on first use (see
`COMPATIBILITY.md` §4).

## Quick start (Windows 11 / VS Code / PowerShell)

### 1. Backend

```powershell
cd backend
.\setup_env.ps1                # one-time setup — see COMPATIBILITY.md if anything here surprises you
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The API is now at `http://localhost:8000` (interactive docs at
`http://localhost:8000/docs`). Requires Python 3.11 on PATH.

### 2. Frontend

In a second PowerShell window:

```powershell
cd frontend
npm install
npm run dev
```

Open the URL Vite prints (typically `http://localhost:5173`). The dashboard
auto-connects to `http://localhost:8000`; override with `VITE_API_BASE_URL`
in `frontend/.env` if your backend runs elsewhere.

### 3. Use it

- **Hand Signals** / **Intrusion & Zones** / **Coverage Map** / **Personnel**:
  click "Start Camera" — your browser will ask for webcam permission.
- **Intrusion & Zones**: click "+ Draw Restricted Zone", click 3+ points on
  the live feed to outline an area, name it, save. Any detected person whose
  feet fall inside an active zone triggers a critical alert.
- **Coverage Map**: shows a live green/amber/red grid over the feed — where
  the camera's own image quality says its view is currently reliable,
  degraded, or effectively blind — plus a per-restricted-zone reliability
  percentage and a human vs. background vs. uncertain label on anything
  moving in frame.
- **CCTV Analysis**: upload a video file; it's processed in the background
  (progress bar updates live) and returns an annotated copy plus an event
  timeline.
- **Personnel**: enroll someone with their name + 1 or more clear face
  photos, then any live or video face that doesn't match the registry is
  flagged **UNVERIFIED**.
- **Overview**: live alert feed across all five modules + module health.

## Project layout

```
backend/
  app/
    core/        # config, DB models, image helpers, WS manager, model downloads
    modules/      gesture.py, detection.py, coverage.py, personnel.py, video_analysis.py — the actual CV logic
    routers/      FastAPI endpoints (REST + WebSocket) per module
    main.py       app wiring
  requirements.txt
  setup_env.ps1 / setup_env.sh
frontend/
  src/
    api/client.js        # REST/WS client
    hooks/                # webcam, websocket, events-feed hooks
    components/           # Sidebar, TopBar, CameraView, EventFeed, ...
    pages/                # one page per module + Overview + Settings
COMPATIBILITY.md   # version/API deviations found while verifying this build — read if something errors
```

## Troubleshooting

- **`AttributeError: module 'cv2' has no attribute 'face'`** — re-run
  `pip install --force-reinstall --no-deps opencv-contrib-python==5.0.0.93`
  (see `COMPATIBILITY.md` §2).
- **503 from `/api/gesture/*` or `/api/personnel/*` on first use** — the
  backend is trying to download a model file and has no internet access.
  Check your connection; see `COMPATIBILITY.md` §4 for exactly what's fetched.
- **Webcam doesn't start** — the dashboard must be served over `localhost`
  or HTTPS for `getUserMedia` to work (plain `npm run dev` on `localhost`
  is fine); check the browser's address-bar permission icon if it was
  denied once.
