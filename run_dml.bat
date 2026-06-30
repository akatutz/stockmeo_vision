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
".venv_dml\Scripts\python.exe" main.py
