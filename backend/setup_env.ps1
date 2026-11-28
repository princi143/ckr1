# CHAKRAVYUH backend setup — Windows 11 / PowerShell
#
# Run this once from the backend/ directory:
#   cd backend
#   .\setup_env.ps1
#
# Requires Python 3.11 on PATH as `python`. If you have multiple Python
# versions installed, use `py -3.11 -m venv .venv` instead of the first
# line below.

$ErrorActionPreference = "Stop"

Write-Host "Creating virtual environment (.venv)..." -ForegroundColor Cyan
python -m venv .venv

Write-Host "Activating virtual environment..." -ForegroundColor Cyan
. .\.venv\Scripts\Activate.ps1

Write-Host "Upgrading pip..." -ForegroundColor Cyan
python -m pip install --upgrade pip

Write-Host "Installing requirements.txt (this downloads torch/ultralytics and is several hundred MB — be patient)..." -ForegroundColor Cyan
pip install -r requirements.txt

Write-Host "Forcing opencv-contrib-python to win the cv2 namespace (needed for cv2.face)..." -ForegroundColor Cyan
pip install --force-reinstall --no-deps opencv-contrib-python==5.0.0.93

Write-Host ""
Write-Host "Verifying installation..." -ForegroundColor Cyan
python -c "import cv2; assert hasattr(cv2, 'face'), 'cv2.face missing!'; print('cv2', cv2.__version__, 'OK (face module present)')"
python -c "import mediapipe; print('mediapipe', mediapipe.__version__, 'OK')"
python -c "from ultralytics import YOLO; print('ultralytics OK')"
python -c "import fastapi, uvicorn, sqlalchemy; print('FastAPI stack OK')"

Write-Host ""
Write-Host "Setup complete. Start the backend with:" -ForegroundColor Green
Write-Host "  .\.venv\Scripts\Activate.ps1"
Write-Host "  uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
Write-Host ""
Write-Host "NOTE: the first time you use the Hand Signals or Personnel pages," -ForegroundColor Yellow
Write-Host "the backend will download a couple of small model files (hand_landmarker.task," -ForegroundColor Yellow
Write-Host "the OpenCV face cascade, yolov8n.pt) automatically. This needs internet access once." -ForegroundColor Yellow
