#!/usr/bin/env bash
# CHAKRAVYUH backend setup — macOS/Linux (bash), for reference / CI use.
# Windows users: use setup_env.ps1 instead.
set -euo pipefail

echo "Creating virtual environment (.venv)..."
python3 -m venv .venv
source .venv/bin/activate

echo "Upgrading pip..."
python -m pip install --upgrade pip

echo "Installing requirements.txt..."
pip install -r requirements.txt

echo "Forcing opencv-contrib-python to win the cv2 namespace (needed for cv2.face)..."
pip install --force-reinstall --no-deps opencv-contrib-python==5.0.0.93

echo
echo "Verifying installation..."
python -c "import cv2; assert hasattr(cv2, 'face'), 'cv2.face missing!'; print('cv2', cv2.__version__, 'OK (face module present)')"
python -c "import mediapipe; print('mediapipe', mediapipe.__version__, 'OK')"
python -c "from ultralytics import YOLO; print('ultralytics OK')"
python -c "import fastapi, uvicorn, sqlalchemy; print('FastAPI stack OK')"

echo
echo "Setup complete. Start the backend with:"
echo "  source .venv/bin/activate"
echo "  uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
