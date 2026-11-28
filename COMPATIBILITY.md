# Compatibility notes

This project was built and verified end-to-end (every REST endpoint, every
WebSocket, the full video-analysis pipeline, and a real headless-Chrome
pass through every dashboard tab) in a clean environment. A few requested
versions/APIs are no longer installable or no longer exist, so this
document explains exactly what changed and why, instead of silently
diverging from the spec.

## 1. MediaPipe 0.10.21 is no longer on PyPI

`pip install mediapipe==0.10.21` fails — PyPI's oldest currently-installable
`0.10.x` build is `0.10.30`. This project pins **`mediapipe==0.10.32`**.

More importantly: **MediaPipe >=0.10.30 removed the legacy
`mp.solutions.hands` API entirely.** `mp.solutions` no longer exists. Only
the modern Tasks API (`mediapipe.tasks.python.vision.HandLandmarker`)
remains. Every hand-gesture tutorial that uses `mp.solutions.hands` will
fail on current MediaPipe. `app/modules/gesture.py` is written against the
Tasks API: it downloads `hand_landmarker.task` from Google's public model
zoo on first run (see §3) and calls `HandLandmarker.create_from_options(...)`.

## 2. `opencv-python` vs `opencv-contrib-python` namespace collision

`ultralytics` depends on plain `opencv-python`. The personnel-verification
module needs `cv2.face.LBPHFaceRecognizer_create`, which only exists in
`opencv-contrib-python`. Both packages install into the **same** `cv2/`
directory, and pip's install order isn't guaranteed — so whichever gets
installed last silently wins, which is non-deterministic across machines.

Fix: after `pip install -r requirements.txt`, always run:
```
pip install --force-reinstall --no-deps opencv-contrib-python==5.0.0.93
```
This is baked into `setup_env.ps1` / `setup_env.sh` — you don't need to
remember it, but if you ever see `AttributeError: module 'cv2' has no
attribute 'face'`, re-run that one line.

## 3. Haar cascades are no longer bundled in opencv-python/opencv-contrib-python 5.x

As of the current opencv-python/opencv-contrib-python wheels (5.x),
`cv2.data.haarcascades` points at an **empty** directory — the XML cascade
files that older tutorials assume are bundled are no longer shipped in the
pip wheel. `app/core/model_assets.py` downloads
`haarcascade_frontalface_default.xml` directly from OpenCV's GitHub repo on
first run and caches it in `backend/app/models/`, the same way it caches
`hand_landmarker.task`.

## 4. First-run internet requirement

Three small model assets are fetched automatically the first time each
module is used (not at install time, so installation stays offline-capable
if you already have the venv cached):

| Asset | Source | Used by |
|---|---|---|
| `hand_landmarker.task` (~8 MB) | `storage.googleapis.com/mediapipe-models` | Hand Signals |
| `haarcascade_frontalface_default.xml` (~1 MB) | `raw.githubusercontent.com/opencv/opencv` | Personnel |
| `yolov8n.pt` (~6 MB) | `github.com/ultralytics/assets` (via the `ultralytics` package itself) | Intrusion & Zones, CCTV Analysis |

No API keys, no paid services, no Docker — just three small public file
downloads, cached locally after the first run.

## 5. GPU vs CPU PyTorch

`pip install -r requirements.txt` installs the default PyPI `torch` wheel,
which on Linux/Windows bundles CUDA libraries (~2 GB download) even if you
don't have an NVIDIA GPU. It still runs fine on CPU — YOLOv8n is light
enough for real-time CPU inference — but if you want a much smaller,
CPU-only install, run this *instead* of the `torch`/`torchvision` lines
pulled in by `ultralytics`:
```
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
pip install --force-reinstall --no-deps opencv-contrib-python==5.0.0.93
```

## 6. Signal vocabulary honesty note

"Military hand gesture recognition" from a single webcam has no access to
arm position or body pose — only the 21 hand landmarks MediaPipe extracts.
`app/modules/gesture.py` classifies hand **shape** (open palm, closed fist,
which fingers are extended, etc.) into a small practical signal vocabulary
inspired by military hand-and-arm signals, not a reproduction of a
doctrinal signals manual. It's easy to extend — see `GESTURE_VOCABULARY` and
`GestureRecognizer._classify` in that file.
