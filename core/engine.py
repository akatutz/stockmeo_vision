import time

import chess
import chess.engine

from core.config import (
    ANALYSIS_TIME_SEC,
    STOCKFISH_HASH_MB,
    STOCKFISH_PATH,
    STOCKFISH_THREADS,
)
from utils.log import log


class CatChessEngine:
    def __init__(self):
        self.sf_path = str(STOCKFISH_PATH)
        self.engine = None
        self._alive = False
        self._fail_count = 0
        self._last_restart = 0
        self._COOL = 1.0
        self._board = chess.Board()
        self.restart()

    def restart(self):
        now = time.time()
        if now - self._last_restart < self._COOL:
            return
        self._last_restart = now
        self._alive = False

        try:
            if self.engine:
                self.engine.quit()
        except Exception:
            pass
        self.engine = None

        try:
            self.engine = chess.engine.SimpleEngine.popen_uci(self.sf_path)
            self.engine.configure({
                "Threads": STOCKFISH_THREADS,
                "Hash": STOCKFISH_HASH_MB,
                "Move Overhead": 0,
            })
            self._alive = True
            self._fail_count = 0
            log(
                f"[*] Stockfish ready. "
                f"threads={STOCKFISH_THREADS} hash={STOCKFISH_HASH_MB}MB"
            )
        except Exception as e:
            log(f"[!] Stockfish error: {e}")

    def _analyse_one(self, fen, side_char):
        self._board.set_fen(fen)
        self._board.turn = chess.WHITE if side_char == "w" else chess.BLACK

        if not self._board.is_valid():
            self._board.castling_rights = chess.BB_EMPTY
        if not self._board.is_valid():
            return []

        result = self.engine.analyse(
            self._board,
            chess.engine.Limit(time=ANALYSIS_TIME_SEC),
            multipv=3,
        )
        if not isinstance(result, list):
            result = [result]

        moves = []
        for i, r in enumerate(result):
            pv = r.get("pv")
            if pv:
                moves.append({
                    "move": pv[0].uci(),
                    "side": side_char,
                    "rank": i,
                })
        return moves

    def get_analysis(self, fen):
        if not self._alive:
            self.restart()
            if not self._alive:
                return []

        try:
            white = self._analyse_one(fen, "w")
            black = self._analyse_one(fen, "b")
            self._fail_count = 0
            return white + black

        except chess.engine.EngineTerminatedError:
            log("[!] Stockfish terminated; restarting")
            self._alive = False
            self.engine = None
            self.restart()
            return []

        except Exception as e:
            self._fail_count += 1
            log(f"[!] Engine error ({self._fail_count}x): {e}")
            if self._fail_count >= 2:
                self._alive = False
                self.restart()
                self._fail_count = 0
            return []

    def close(self):
        try:
            if self.engine:
                self.engine.quit()
        except Exception:
            pass
        finally:
            self.engine = None
            self._alive = False
