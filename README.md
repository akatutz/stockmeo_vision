# StockMeo Vision

StockMeo Vision is a local Windows chess-screen scanner. It watches the screen with an ONNX detector, rebuilds the board state, asks Stockfish for fast analysis, and draws a transparent PyQt overlay on top of the current board.

The app is built for a weak-PC friendly workflow: no browser extension, no site integration, and no account access. Everything runs locally.

> Use responsibly. Do not use this tool in games, events, or websites where engine assistance is not allowed.

## Highlights

- Local ML/DL screen scanning with ONNX Runtime.
- Optional DirectML launch path for faster GPU-backed inference on Windows.
- Multi-board tracking with mouse-hover board selection.
- Stale-overlay protection when switching tabs, boards, or windows.
- Move filtering against observed occupancy so sliding pieces do not draw through blockers.
- Tuned defaults for an Intel i7-11800H / RTX 3050 Laptop class machine.

## Project Layout

```text
stockmeo_vision/
  assets/
    images/              app icon and small image assets
    models/              StockMeo detector model
    stockfish/           bundled Stockfish files
  core/                  detector, board tracking, FEN logic, engine bridge
  ui/                    transparent overlay
  utils/                 screen capture, logging, window stealth helpers
  main.py                app entrypoint
  run_dml.bat            fast DirectML launcher
  setup_dml_env.bat      creates the DirectML virtual environment
```

## Requirements

- Windows 10/11
- Python 3.11
- Git LFS if cloning the model/engine assets from GitHub
- Stockfish binary at `assets/stockfish/stockfish.exe`
- ONNX model at `assets/models/stockmeo_brain.onnx`

## Quick Start

For the optimized DirectML path:

```bat
cd /d D:\stockmeo_vision
setup_dml_env.bat
run_dml.bat
```

For the CPU path:

```bat
cd /d D:\stockmeo_vision
python -m pip install -r requirements.txt
python main.py
```

## Controls

- Mouse button 5: flip board orientation.
- Shift: show/hide arrows.
- Tray menu: choose side, show/hide overlay, quit.

## Performance Notes

Current tuned defaults:

```text
MEOMEO_DETECTOR_THREADS=10
MEOMEO_OPENCV_THREADS=4
MEOMEO_STOCKFISH_THREADS=2
MEOMEO_STOCKFISH_HASH_MB=256
MEOMEO_ANALYSIS_TIME_SEC=0.02
```

DirectML is opt-in through `run_dml.bat`:

```text
MEOMEO_DETECTOR_PROVIDER=dml
MEOMEO_DML_DEVICE_ID=1
```

On the tuned test machine, DirectML device 1 was the fast device. If another Windows laptop maps GPUs differently, test `MEOMEO_DML_DEVICE_ID=0` and `1`.

## Git LFS Assets

Large runtime assets are tracked with Git LFS:

- `assets/models/stockmeo_brain.onnx`
- `assets/models/stockmeo_brain.pt`
- `assets/stockfish/stockfish.exe`

After cloning:

```bat
git lfs install
git lfs pull
```

## Verification

Basic smoke checks:

```bat
python -m compileall -q main.py core ui utils
python -c "import main; print('import OK')"
```

DirectML smoke check:

```bat
set MEOMEO_DETECTOR_PROVIDER=dml
set MEOMEO_DML_DEVICE_ID=1
.venv_dml\Scripts\python.exe -c "from core.detector import CatChessDetector; d=CatChessDetector(); print(d.session.get_providers())"
```

## Third-Party Notices

Stockfish is distributed under GPLv3. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the bundled Stockfish license files under `assets/stockfish/`.

