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
python verify_install.py

echo
echo "Setup complete. Start the backend with:"
echo "  source .venv/bin/activate"
echo "  uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
