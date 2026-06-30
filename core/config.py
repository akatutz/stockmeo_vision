import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
ASSETS_DIR = BASE_DIR / "assets"

MODEL_PATH = ASSETS_DIR / "models" / "stockmeo_brain.onnx"
STOCKFISH_PATH = ASSETS_DIR / "stockfish" / "stockfish.exe"
APP_ICON_PATH = ASSETS_DIR / "images" / "app_icon.ico"

# Tuned on this PC: Intel i7-11800H, 8 cores / 16 threads, about 16 GB RAM.
DETECTOR_THREADS = int(os.getenv("MEOMEO_DETECTOR_THREADS", "10"))
OPENCV_THREADS = int(os.getenv("MEOMEO_OPENCV_THREADS", "4"))
DETECTOR_PROVIDER = os.getenv("MEOMEO_DETECTOR_PROVIDER", "cpu").strip().lower()
DML_DEVICE_ID = int(os.getenv("MEOMEO_DML_DEVICE_ID", "0"))
STOCKFISH_THREADS = int(os.getenv("MEOMEO_STOCKFISH_THREADS", "2"))
STOCKFISH_HASH_MB = int(os.getenv("MEOMEO_STOCKFISH_HASH_MB", "256"))
ANALYSIS_TIME_SEC = float(os.getenv("MEOMEO_ANALYSIS_TIME_SEC", "0.02"))

DETECTOR_CONFIDENCE = float(os.getenv("MEOMEO_DETECTOR_CONFIDENCE", "0.30"))
DETECTOR_IMAGE_SIZE = int(os.getenv("MEOMEO_DETECTOR_IMAGE_SIZE", "320"))
DETECTOR_ACTIVE_SLEEP_MS = int(os.getenv("MEOMEO_DETECTOR_ACTIVE_SLEEP_MS", "20"))
DETECTOR_IDLE_SLEEP_STEP_MS = int(os.getenv("MEOMEO_DETECTOR_IDLE_SLEEP_STEP_MS", "30"))
DETECTOR_IDLE_SLEEP_MAX_MS = int(os.getenv("MEOMEO_DETECTOR_IDLE_SLEEP_MAX_MS", "300"))
SCREEN_MONITOR_INDEX = int(os.getenv("MEOMEO_MONITOR_INDEX", "1"))
