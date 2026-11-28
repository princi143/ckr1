"""Post-install sanity check — run with `python verify_install.py`.

Kept as a standalone script (instead of several `python -c "..."` one-liners
in setup_env.ps1) because PowerShell's quoting rules can mangle multi-quote
inline Python one-liners depending on PowerShell version, console host, and
how the .ps1 file was saved/transferred. A real .py file sidesteps that
entirely.
"""
import sys

ok = True


def check(label, fn):
    global ok
    try:
        result = fn()
        print(f"[OK] {label}: {result}")
    except Exception as exc:  # noqa: BLE001
        ok = False
        print(f"[FAIL] {label}: {exc}")


def check_cv2():
    import cv2

    if not hasattr(cv2, "face"):
        raise RuntimeError(
            "cv2.face is missing. Re-run: "
            "pip install --force-reinstall --no-deps opencv-contrib-python==5.0.0.93"
        )
    return f"{cv2.__version__} (cv2.face present)"


def check_mediapipe():
    import mediapipe

    return mediapipe.__version__


def check_ultralytics():
    from ultralytics import YOLO  # noqa: F401

    return "import OK"


def check_fastapi_stack():
    import fastapi
    import sqlalchemy
    import uvicorn

    return f"fastapi {fastapi.__version__}, uvicorn {uvicorn.__version__}, sqlalchemy {sqlalchemy.__version__}"


if __name__ == "__main__":
    check("opencv", check_cv2)
    check("mediapipe", check_mediapipe)
    check("ultralytics", check_ultralytics)
    check("fastapi stack", check_fastapi_stack)

    print()
    if ok:
        print("All checks passed.")
        sys.exit(0)
    else:
        print("One or more checks failed — see [FAIL] lines above.")
        sys.exit(1)
