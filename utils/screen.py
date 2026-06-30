import mss
import numpy as np

from core.config import SCREEN_MONITOR_INDEX
from utils.log import log


class ScreenCapturer:
    def __init__(self):
        self.sct = mss.mss()
        monitor_index = max(1, min(SCREEN_MONITOR_INDEX, len(self.sct.monitors) - 1))
        self.monitor = self.sct.monitors[monitor_index]

        m = self.monitor
        self.origin = (int(m.get("left", 0)), int(m.get("top", 0)))
        self._buf = np.empty((m["height"], m["width"], 4), dtype=np.uint8)

    def capture(self):
        try:
            sct_img = self.sct.grab(self.monitor)
            np.copyto(
                self._buf,
                np.frombuffer(sct_img.raw, dtype=np.uint8).reshape(self._buf.shape),
            )
            return self._buf[:, :, :3]
        except Exception as e:
            log(f"[!] Screen capture error: {e}")
            return None
