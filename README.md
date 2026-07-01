# StockMeo Vision

StockMeo Vision is a local Windows chess-screen scanner. It uses a small
computer-vision pipeline to detect chess boards and pieces from the screen,
rebuilds the current position as FEN, asks Stockfish for fast analysis, and
draws move arrows through a transparent PyQt overlay.

The project is intentionally built without a browser extension, DOM access, or
account integration. It runs locally and reads only the pixels shown on the
selected monitor.

> Responsible use: do not use engine assistance in games, events, websites, or
> communities where it is not allowed. The project is intended for local
> analysis, computer-vision experiments, and personal tooling.

## Why This Exists

Most chess helper projects either depend on browser extensions or read board
state directly from a website. StockMeo Vision follows a different path:

- no browser extension
- no site-specific DOM scraping
- no account/session access
- multi-board support by screen recognition
- weak-PC friendly defaults for fast local analysis

This makes the app heavier than a browser extension, but more independent: it
can work across different websites, tabs, windows, and board layouts as long as
the detector can recognize the visible board and pieces.

## Highlights

- ONNX Runtime detector with optional DirectML GPU acceleration on Windows.
- Transparent always-on-top PyQt overlay.
- Multi-board tracking with mouse-hover active board selection.
- Stale-overlay protection when switching boards, tabs, or windows.
- Occupancy-based move filtering so sliding pieces do not point through blockers.
- Game Bar / red-overlay obstruction filtering.
- Mouse side-button debounce for reliable board flipping.
- Stockfish kept alive as a persistent UCI process for low-latency analysis.
- Environment-variable based tuning for slower or faster PCs.

## Architecture

```mermaid
flowchart LR
    A["Screen capture (MSS)"] --> B["ONNX detector"]
    B --> C["BoardManager"]
    C --> D["FEN + occupancy logic"]
    D --> E["Stockfish UCI"]
    E --> F["Move filtering"]
    F --> G["PyQt transparent overlay"]
```

Runtime flow:

1. Capture the configured monitor with `mss`.
2. Run the ONNX detector through ONNX Runtime.
3. Cluster detected boards and assign stable board IDs.
4. Pick the active board, usually the board under the mouse cursor.
5. Convert visible pieces to FEN and occupied squares.
6. Ask Stockfish for fast MultiPV analysis.
7. Filter illegal-looking arrows against observed occupancy.
8. Draw arrows on a click-through overlay.

## Project Layout

```text
stockmeo_vision/
  assets/
    images/              app icon and small image assets
    models/              StockMeo ONNX/PT model assets
    stockfish/           bundled Stockfish binary and license files
  core/
    board_manager.py     board clustering, active-board logic, obstruction checks
    config.py            runtime tuning through environment variables
    detector.py          ONNX Runtime detector and post-processing
    engine.py            persistent Stockfish UCI bridge
    logic.py             FEN builder, occupancy map, UCI-to-pixel conversion
  ui/
    overlay.py           transparent PyQt arrow overlay
  utils/
    screen.py            monitor capture helper
    stealth.py           Windows overlay window-style helper
    log.py               console logging helper
  main.py                app entrypoint and worker threads
  run_dml.bat            tuned DirectML launcher
  setup_dml_env.bat      creates the DirectML virtual environment
```

## Requirements

- Windows 10/11
- Python 3.11
- Git LFS for model and binary assets
- Stockfish binary at `assets/stockfish/stockfish.exe`
- ONNX detector at `assets/models/stockmeo_brain.onnx`

DirectML mode uses:

```text
onnxruntime-directml==1.24.4
opencv-python==4.11.0.86
PyQt5==5.15.11
numpy==1.26.4
mss==10.2.0
pynput==1.8.1
python-chess==1.999
pywin32==311
```

## Quick Start

Clone the repo and pull large assets:

```bat
git clone https://github.com/akatutz/stockmeo_vision.git
cd /d stockmeo_vision
git lfs install
git lfs pull
```

Set up the optimized DirectML environment:

```bat
setup_dml_env.bat
```

Run the tuned Windows launcher:

```bat
run_dml.bat
```

CPU-only fallback:

```bat
python -m pip install -r requirements.txt
python main.py
```

## Current Tuned Profile

`run_dml.bat` currently starts the app with:

```bat
set MEOMEO_DETECTOR_PROVIDER=dml
set MEOMEO_DML_DEVICE_ID=1
set MEOMEO_OPENCV_THREADS=4
set MEOMEO_STOCKFISH_THREADS=2
set MEOMEO_STOCKFISH_HASH_MB=128
set MEOMEO_ANALYSIS_TIME_SEC=0.02
```

This profile is tuned for an Intel i7-11800H / RTX 3050 Laptop class machine:

- DirectML device `1` was the faster GPU path on the tuned PC.
- Stockfish uses 2 threads and 128 MB hash for a lighter memory footprint.
- Analysis time is 20 ms per side. The current engine bridge analyzes both
  white and black, so the engine portion is usually about 40 ms plus overhead.
- Detector input size remains 320 for stability.

`run_dml.bat` sets these values internally each time it starts. If a different
Windows laptop maps GPUs differently, temporarily edit `run_dml.bat` and test:

```bat
set MEOMEO_DML_DEVICE_ID=0
```

and compare it with:

```bat
set MEOMEO_DML_DEVICE_ID=1
```

## Controls

- Mouse button 5 / `x2`: flip board orientation.
- Shift: show or hide arrows.
- Tray menu: choose side, show overlay, hide overlay, quit.

Optional mouse-button override:

```bat
set MEOMEO_MOUSE_FLIP_BUTTONS=x1,x2
```

`x1` is usually Mouse 4 and may trigger browser Back in Chrome, so the default
keeps only `x2` enabled.

## Configuration

Most settings can be overridden before launching the app. If the same variable
is also set inside `run_dml.bat`, the value in `run_dml.bat` wins for that
launcher. For manual testing, set variables in the same console and run
`.venv_dml\Scripts\python.exe main.py` directly.

```bat
set MEOMEO_DETECTOR_PROVIDER=dml
set MEOMEO_DML_DEVICE_ID=1
set MEOMEO_DETECTOR_IMAGE_SIZE=320
set MEOMEO_DETECTOR_CONFIDENCE=0.30
set MEOMEO_DETECTOR_NMS_IOU=0.45
set MEOMEO_OPENCV_THREADS=4
set MEOMEO_STOCKFISH_THREADS=2
set MEOMEO_STOCKFISH_HASH_MB=128
set MEOMEO_ANALYSIS_TIME_SEC=0.02
set MEOMEO_MOUSE_FLIP_DEBOUNCE_MS=280
set MEOMEO_MONITOR_INDEX=1
```

Useful tuning notes:

- Lower `MEOMEO_STOCKFISH_HASH_MB` to reduce RAM.
- Lower `MEOMEO_DETECTOR_IMAGE_SIZE` only if you have tested recognition quality.
- Increase `MEOMEO_DETECTOR_CONFIDENCE` if false positives are common.
- Set `MEOMEO_DETECTOR_NMS_IOU=0` to disable piece NMS for debugging.
- Use `MEOMEO_MOUSE_FLIP_BUTTONS=x1,x2` only if you really want both side buttons.

## Git LFS Assets

Large assets are tracked with Git LFS:

```text
assets/models/stockmeo_brain.onnx
assets/models/stockmeo_brain.pt
assets/stockfish/stockfish.exe
```

The app runs from the ONNX model. The `.pt` file is kept for model lineage and
future export/training work; it is not needed for normal runtime execution.

After cloning:

```bat
git lfs install
git lfs pull
```

## Verification

Basic smoke check:

```bat
.venv_dml\Scripts\python.exe -m py_compile core\config.py core\detector.py core\board_manager.py core\logic.py core\engine.py main.py
```

DirectML smoke check:

```bat
set MEOMEO_DETECTOR_PROVIDER=dml
set MEOMEO_DML_DEVICE_ID=1
.venv_dml\Scripts\python.exe -c "from core.detector import CatChessDetector; d=CatChessDetector(); print(d.session.get_providers())"
```

Stockfish check:

```bat
(echo uci& echo quit) | assets\stockfish\stockfish.exe
```

Expected output includes the Stockfish name and `uciok`.

## Troubleshooting

Overlay is visible but arrows are stale:

- Move the mouse over the intended board.
- Press Mouse 5 to flip the board if orientation is wrong.
- Hide/show arrows with Shift to confirm the overlay is responsive.

No arrows appear:

- Check that the board and pieces are visible and not covered by popups.
- Check that `assets/models/stockmeo_brain.onnx` exists.
- Check that `assets/stockfish/stockfish.exe` exists.
- Run the DirectML smoke check above.

Wrong board selected:

- Move the cursor inside the target board.
- Avoid large red overlays or popups covering the board.
- For best alignment, keep the target board on the primary monitor.
- `MEOMEO_MONITOR_INDEX` changes the capture monitor. The overlay window is
  currently placed on the primary screen, so non-primary monitor capture may not
  align correctly yet.

Mouse flip feels unreliable:

- The default flip button is Mouse 5 / `x2`.
- If the app logs `Mouse side button ignored: Button.x1`, you are pressing Mouse 4.
- If the app logs `Ignored mouse flip bounce`, the debounce is filtering repeated clicks.

DirectML is slow or not used:

- Temporarily edit `run_dml.bat` and try `MEOMEO_DML_DEVICE_ID=0` or `1`.
- Confirm the provider list contains `DmlExecutionProvider`.
- CPU fallback still works, but it is usually slower for detector inference.

## Development Notes

The project keeps the runtime split into small modules:

- `DetectorThread` handles capture and ONNX inference.
- `BoardManager` keeps board IDs stable and chooses the active board.
- `EngineThread` reads only the newest FEN payload from a queue of size 1.
- `analysis_generation` prevents old engine results from repainting stale arrows.
- Stockfish is kept alive between positions to avoid process startup latency.

Before committing changes, run:

```bat
.venv_dml\Scripts\python.exe -m py_compile core\config.py core\detector.py core\board_manager.py core\logic.py core\engine.py main.py
git diff --check
```

## License And Third-Party Notices

This repository does not currently declare a separate project-level license.
Third-party components retain their own licenses.

Stockfish is distributed under GPLv3. See
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the bundled Stockfish
license files under `assets/stockfish/`.
