import ctypes

from utils.log import log


WDA_EXCLUDEFROMCAPTURE = 0x00000011


def set_stealth_mode(window_handle):
    try:
        user32 = ctypes.windll.user32
        result = user32.SetWindowDisplayAffinity(
            window_handle,
            WDA_EXCLUDEFROMCAPTURE,
        )
        return result != 0
    except Exception as e:
        log(f"[!] Stealth setup error: {e}")
        return False
