"""Per-monitor DPI awareness. MUST run before pyautogui is imported: pyautogui makes the process system-DPI-aware on import,
and Windows then refuses any later change. With per-monitor awareness every coordinate (window rects, mouse, screenshots)
is in real pixels of the whole virtual desktop, on any monitor, whatever its scaling."""
import sys


def set_per_monitor():
    """Returns 'v2' | 'v1' | 'none' (none = not Windows, or Windows refused: already set)."""
    if sys.platform != "win32":
        return "none"
    import ctypes
    try:
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):      # PER_MONITOR_AWARE_V2
            return "v2"
    except Exception:
        pass
    try:
        if ctypes.windll.shcore.SetProcessDpiAwareness(2) == 0:                         # PER_MONITOR_AWARE
            return "v1"
    except Exception:
        pass
    return "none"
