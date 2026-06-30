import sys
from queue import Empty, Full, Queue

from core.detector import CatChessDetector

from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication, QAction, QMenu, QSystemTrayIcon
from pynput import keyboard as pynput_keyboard
from pynput import mouse as pynput_mouse

from core.config import (
    APP_ICON_PATH,
    DETECTOR_ACTIVE_SLEEP_MS,
    DETECTOR_IDLE_SLEEP_MAX_MS,
    DETECTOR_IDLE_SLEEP_STEP_MS,
)
from core.board_manager import BoardManager
from core.engine import CatChessEngine
from core.logic import CatChessLogic
from ui.overlay import CatChessOverlay
from utils.log import configure_stdio, log


MY_COLORS = ["#FF2200", "#0077FF", "#FFD700"]
MY_THICKNESS = [9, 7, 5]

EN_COLORS = ["#111111", "#555555", "#CCCCCC"]
EN_THICKNESS = [8, 6, 4]


class MouseListener(QThread):
    mouse5_pressed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._listener = None

    def run(self):
        def on_click(x, y, button, pressed):
            if pressed and button == pynput_mouse.Button.x2:
                self.mouse5_pressed.emit()

        self._listener = pynput_mouse.Listener(on_click=on_click)
        self._listener.start()
        while not self.isInterruptionRequested():
            self.msleep(100)
        self._stop_listener()

    def _stop_listener(self):
        listener = self._listener
        self._listener = None
        if not listener:
            return
        try:
            listener.stop()
            listener.join(1.0)
        except Exception:
            pass

    def stop(self):
        self.requestInterruption()
        self._stop_listener()


class KeyboardListener(QThread):
    shift_pressed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._listener = None

    def run(self):
        def on_press(key):
            if key in (
                pynput_keyboard.Key.shift,
                pynput_keyboard.Key.shift_l,
                pynput_keyboard.Key.shift_r,
            ):
                self.shift_pressed.emit()

        self._listener = pynput_keyboard.Listener(on_press=on_press)
        self._listener.start()
        while not self.isInterruptionRequested():
            self.msleep(100)
        self._stop_listener()

    def _stop_listener(self):
        listener = self._listener
        self._listener = None
        if not listener:
            return
        try:
            listener.stop()
            listener.join(1.0)
        except Exception:
            pass

    def stop(self):
        self.requestInterruption()
        self._stop_listener()


class DetectorThread(QThread):
    def __init__(self, fen_queue: Queue, state: dict):
        super().__init__()
        self.fen_queue = fen_queue
        self.state = state

        self._no_board_streak = 0
        self._last_emit_key = None
        self._current_scene_key = None
        self._overlay_cleared = True

    def reset_analysis(self):
        self._last_emit_key = None
        self._current_scene_key = None
        self._overlay_cleared = True

    def _next_generation(self):
        generation = int(self.state.get("analysis_generation", 0)) + 1
        self.state["analysis_generation"] = generation
        return generation

    def _push_latest_payload(self, payload):
        while True:
            try:
                self.fen_queue.get_nowait()
            except Empty:
                break

        try:
            self.fen_queue.put_nowait(payload)
        except Full:
            pass

    def _clear_overlay(self, force=False):
        if self._overlay_cleared and not force:
            return
        self._push_latest_payload({
            "clear": True,
            "generation": self._next_generation(),
        })
        self._last_emit_key = None
        self._overlay_cleared = True

    def _mouse_position(self, mouse_controller, origin=(0, 0)):
        try:
            x, y = mouse_controller.position
            return float(x - origin[0]), float(y - origin[1])
        except Exception:
            return None

    def run(self):
        try:
            detector = CatChessDetector()
        except Exception as e:
            log(f"[!] Detector init error: {e}")
            return

        logic = CatChessLogic()
        board_manager = BoardManager()
        mouse_controller = pynput_mouse.Controller()

        while not self.isInterruptionRequested():
            try:
                detections, img = detector.detect()

                is_flipped = self.state["is_flipped"]
                active = board_manager.update(
                    detections,
                    img,
                    self._mouse_position(
                        mouse_controller,
                        getattr(detector.screen, "origin", (0, 0)),
                    ),
                    is_flipped,
                    logic,
                )

                if not active:
                    self._no_board_streak += 1
                    self.state["board_box"] = None
                    self.state["active_board_id"] = None
                    self.state["board_count"] = 0
                    self._current_scene_key = None
                    self._clear_overlay()
                    sleep_ms = min(
                        DETECTOR_IDLE_SLEEP_STEP_MS * self._no_board_streak,
                        DETECTOR_IDLE_SLEEP_MAX_MS,
                    )
                    self.msleep(sleep_ms)
                    continue

                self._no_board_streak = 0
                self.state["board_box"] = active.box
                self.state["is_flipped"] = is_flipped
                self.state["active_board_id"] = active.board_id
                self.state["board_count"] = active.board_count

                scene_key = active.scene_key(is_flipped)
                if scene_key != self._current_scene_key:
                    self._current_scene_key = scene_key
                    self._clear_overlay(force=True)

                if active.fen and active.stable_count >= 2 and active.piece_count >= 2:
                    emit_key = active.emit_key(is_flipped)
                    if emit_key != self._last_emit_key:
                        self._push_latest_payload({
                            "fen": active.fen,
                            "board_box": active.box,
                            "is_flipped": is_flipped,
                            "board_id": active.board_id,
                            "occupied_squares": active.occupied_squares,
                            "generation": self._next_generation(),
                        })
                        self._last_emit_key = emit_key
                        self._overlay_cleared = False

                self.msleep(DETECTOR_ACTIVE_SLEEP_MS)

            except Exception as e:
                log(f"[!] DetectorThread error: {e}")
                self.msleep(100)


class EngineThread(QThread):
    update_overlay_signal = pyqtSignal(list)

    def __init__(self, fen_queue: Queue, state: dict):
        super().__init__()
        self.fen_queue = fen_queue
        self.state = state
        self._logic = CatChessLogic()
        self._last_key = None

    def reset_cache(self):
        self._last_key = None

    def run(self):
        engine = None

        try:
            engine = CatChessEngine()
            while not self.isInterruptionRequested():
                try:
                    try:
                        payload = self.fen_queue.get(timeout=0.2)
                    except Empty:
                        continue

                    if isinstance(payload, dict) and payload.get("clear"):
                        self.update_overlay_signal.emit([])
                        self._last_key = None
                        continue

                    if isinstance(payload, dict):
                        fen = payload.get("fen")
                        board_box = payload.get("board_box")
                        is_flipped = payload.get("is_flipped", self.state["is_flipped"])
                        board_id = payload.get("board_id")
                        occupied_squares = payload.get("occupied_squares", {})
                        generation = payload.get("generation")
                    else:
                        fen = payload
                        board_box = self.state.get("board_box")
                        is_flipped = self.state["is_flipped"]
                        board_id = None
                        occupied_squares = {}
                        generation = self.state.get("analysis_generation")

                    if not fen:
                        continue

                    if not board_box:
                        continue

                    if generation != self.state.get("analysis_generation"):
                        continue

                    rounded_box = tuple(int(round(v / 32.0) * 32) for v in board_box)
                    analysis_key = (board_id, fen, rounded_box, is_flipped)
                    if analysis_key == self._last_key:
                        continue

                    my_side = "b" if is_flipped else "w"

                    moves = engine.get_analysis(fen)
                    if not moves:
                        self._last_key = analysis_key
                        self.update_overlay_signal.emit([])
                        continue

                    if generation != self.state.get("analysis_generation"):
                        continue

                    draw_items = []
                    for move_data in moves:
                        if not self._logic.is_move_consistent_with_occupancy(
                            move_data["move"],
                            occupied_squares,
                            move_data["side"],
                        ):
                            continue

                        coords = self._logic.uci_to_coords(
                            move_data["move"],
                            board_box,
                            is_flipped,
                        )
                        if not coords:
                            continue

                        start, end = coords
                        rank = move_data["rank"]
                        is_mine = move_data["side"] == my_side

                        if is_mine:
                            color = MY_COLORS[rank]
                            thickness = MY_THICKNESS[rank]
                            dashed = False
                        else:
                            color = EN_COLORS[rank]
                            thickness = EN_THICKNESS[rank]
                            dashed = True

                        draw_items.append({
                            "start": start,
                            "end": end,
                            "color": color,
                            "thickness": thickness,
                            "dashed": dashed,
                        })

                    self._last_key = analysis_key
                    self.update_overlay_signal.emit(draw_items)

                except Exception as e:
                    log(f"[!] EngineThread error: {e}")
                    self.msleep(100)
        finally:
            if engine is not None:
                engine.close()


if __name__ == "__main__":
    configure_stdio()

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    overlay = CatChessOverlay()
    mouse_listener = MouseListener()
    keyboard_listener = KeyboardListener()

    shared_state = {
        "is_flipped": False,
        "board_box": None,
        "active_board_id": None,
        "board_count": 0,
        "analysis_generation": 0,
    }

    fen_queue = Queue(maxsize=1)
    detector_thread = DetectorThread(fen_queue, shared_state)
    engine_thread = EngineThread(fen_queue, shared_state)

    def clear_fen_queue():
        while True:
            try:
                fen_queue.get_nowait()
            except Empty:
                break

    def reset_analysis():
        clear_fen_queue()
        shared_state["analysis_generation"] += 1
        detector_thread.reset_analysis()
        engine_thread.reset_cache()
        overlay.update_draw_data([])

    def on_flip():
        overlay.toggle_side()
        shared_state["is_flipped"] = overlay.is_flipped
        reset_analysis()

    def set_side(flipped):
        shared_state["is_flipped"] = flipped
        overlay.is_flipped = flipped
        reset_analysis()

    shutting_down = False

    def shutdown_threads():
        global shutting_down
        if shutting_down:
            return
        shutting_down = True

        detector_thread.requestInterruption()
        engine_thread.requestInterruption()
        mouse_listener.stop()
        keyboard_listener.stop()

        for thread in (
            detector_thread,
            engine_thread,
            mouse_listener,
            keyboard_listener,
        ):
            if thread.isRunning():
                thread.wait(1500)

    def request_quit():
        shutdown_threads()
        app.quit()

    mouse_listener.mouse5_pressed.connect(on_flip)
    keyboard_listener.shift_pressed.connect(overlay.toggle_arrows)
    engine_thread.update_overlay_signal.connect(overlay.update_draw_data)
    app.aboutToQuit.connect(shutdown_threads)

    mouse_listener.start()
    keyboard_listener.start()
    detector_thread.start()
    engine_thread.start()

    tray = QSystemTrayIcon()
    tray.setIcon(QIcon(str(APP_ICON_PATH)))

    menu = QMenu()
    white_action = QAction("⬜ Bên TRẮNG")
    black_action = QAction("⬛ Bên ĐEN")
    toggle_action = QAction("👁 Ẩn/Hiện mũi tên  [Shift]")
    show_action = QAction("Hiện Overlay")
    hide_action = QAction("Ẩn Overlay")
    quit_action = QAction("Thoát")

    white_action.triggered.connect(lambda: set_side(False))
    black_action.triggered.connect(lambda: set_side(True))
    toggle_action.triggered.connect(overlay.toggle_arrows)
    show_action.triggered.connect(overlay.show)
    hide_action.triggered.connect(overlay.hide)
    quit_action.triggered.connect(request_quit)

    menu.addAction(white_action)
    menu.addAction(black_action)
    menu.addSeparator()
    menu.addAction(toggle_action)
    menu.addSeparator()
    menu.addAction(show_action)
    menu.addAction(hide_action)
    menu.addSeparator()
    menu.addAction(quit_action)

    tray.setContextMenu(menu)
    tray.show()

    overlay.show()
    sys.exit(app.exec_())
