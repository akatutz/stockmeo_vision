import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
ASSETS_DIR = BASE_DIR / "assets"

MODEL_PATH = ASSETS_DIR / "models" / "stockmeo_brain.onnx"
STOCKFISH_PATH = ASSETS_DIR / "stockfish" / "stockfish.exe"
APP_ICON_PATH = ASSETS_DIR / "images" / "app_icon.ico"


def _env_float(name, default, min_value=None, max_value=None):
    try:
        value = float(os.getenv(name, str(default)))
    except ValueError:
        value = float(default)
    if min_value is not None:
        value = max(float(min_value), value)
    if max_value is not None:
        value = min(float(max_value), value)
    return value


def _env_int(name, default, min_value=None, max_value=None):
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        value = int(default)
    if min_value is not None:
        value = max(int(min_value), value)
    if max_value is not None:
        value = min(int(max_value), value)
    return value


# Tuned on this PC: Intel i7-11800H, 8 cores / 16 threads, about 16 GB RAM.
DETECTOR_THREADS = int(os.getenv("MEOMEO_DETECTOR_THREADS", "10"))
OPENCV_THREADS = int(os.getenv("MEOMEO_OPENCV_THREADS", "4"))
DETECTOR_PROVIDER = os.getenv("MEOMEO_DETECTOR_PROVIDER", "cpu").strip().lower()
DML_DEVICE_ID = int(os.getenv("MEOMEO_DML_DEVICE_ID", "0"))
STOCKFISH_THREADS = int(os.getenv("MEOMEO_STOCKFISH_THREADS", "2"))
STOCKFISH_HASH_MB = int(os.getenv("MEOMEO_STOCKFISH_HASH_MB", "256"))
ANALYSIS_TIME_SEC = float(os.getenv("MEOMEO_ANALYSIS_TIME_SEC", "0.02"))

DETECTOR_CONFIDENCE = float(os.getenv("MEOMEO_DETECTOR_CONFIDENCE", "0.30"))
DETECTOR_NMS_IOU = _env_float("MEOMEO_DETECTOR_NMS_IOU", 0.45, 0.0, 1.0)
DETECTOR_IMAGE_SIZE = int(os.getenv("MEOMEO_DETECTOR_IMAGE_SIZE", "320"))
DETECTOR_ACTIVE_SLEEP_MS = int(os.getenv("MEOMEO_DETECTOR_ACTIVE_SLEEP_MS", "20"))
DETECTOR_IDLE_SLEEP_STEP_MS = int(os.getenv("MEOMEO_DETECTOR_IDLE_SLEEP_STEP_MS", "30"))
DETECTOR_IDLE_SLEEP_MAX_MS = int(os.getenv("MEOMEO_DETECTOR_IDLE_SLEEP_MAX_MS", "300"))
SCREEN_MONITOR_INDEX = int(os.getenv("MEOMEO_MONITOR_INDEX", "1"))
BOARD_OBSTRUCTION_SAMPLE_SIZE = _env_int("MEOMEO_OBSTRUCTION_SAMPLE_SIZE", 180, 0, 1000)
MOUSE_FLIP_BUTTONS = tuple(
    button.strip().lower()
    for button in os.getenv("MEOMEO_MOUSE_FLIP_BUTTONS", "x2").split(",")
    if button.strip()
)
MOUSE_FLIP_DEBOUNCE_MS = _env_int("MEOMEO_MOUSE_FLIP_DEBOUNCE_MS", 280, 0, 2000)
