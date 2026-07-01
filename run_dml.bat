@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv_dml\Scripts\python.exe" (
    echo [!] .venv_dml was not found. Run the DirectML environment setup first.
    pause
    exit /b 1
)

set MEOMEO_DETECTOR_PROVIDER=dml
set MEOMEO_DML_DEVICE_ID=1
set MEOMEO_OPENCV_THREADS=4
set MEOMEO_STOCKFISH_THREADS=2
set MEOMEO_STOCKFISH_HASH_MB=128
set MEOMEO_ANALYSIS_TIME_SEC=0.02
".venv_dml\Scripts\python.exe" main.py
