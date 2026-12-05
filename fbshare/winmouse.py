"""Real mouse on Windows (req 106, 119, 145). One place that moves and clicks, with a human-ish path and jitter.
Dry mode never reaches `click_post`. Corner abort: a fast move to a main-screen corner stops the run (req 145)."""
import ctypes
import random
import time

from . import behavior

MOUSEEVENTF = {"move": 0x0001, "down": 0x0002, "up": 0x0004, "abs": 0x8000}


class EnvError(Exception):
    def __init__(self, why):
        super().__init__(why)
        self.why = why


def _user32():
    try:
        return ctypes.windll.user32
    except AttributeError:
        raise EnvError("not_windows")


def pos():
    u = _user32()
    class P(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
    p = P()
    u.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def main_screen_size():
    u = _user32()
    return u.GetSystemMetrics(0), u.GetSystemMetrics(1)


def _send(dx, dy, flags):
    u = _user32()
    u.SetCursorPos(int(dx), int(dy)) if flags & MOUSEEVENTF["move"] else None
    if flags & MOUSEEVENTF["down"]:
        u.mouse_event(0x0002, 0, 0, 0, 0)
    if flags & MOUSEEVENTF["up"]:
        u.mouse_event(0x0004, 0, 0, 0, 0)


def move_to(x, y, rng=None, speed=1.0, sleep=time.sleep):
    rng = rng or random.Random()
    p0 = pos()
    for pt in behavior.mouse_path(rng, p0, (x, y), speed):
        px, py = pt[0], pt[1]
        _send(px, py, MOUSEEVENTF["move"])
        sleep(0.004)
    return pos()


def click_at(x, y, rng=None, sleep=time.sleep, pause=(0.06, 0.14)):
    rng = rng or random.Random()
    move_to(x, y, rng, sleep=sleep)
    _send(0, 0, MOUSEEVENTF["down"])
    sleep(rng.uniform(*pause))
    _send(0, 0, MOUSEEVENTF["up"])
    return (x, y)


def click_box(box, rng=None, sleep=time.sleep):
    """box = (x1, y1, x2, y2). The click lands on a random point inside, never the exact same pixel twice (req 90)."""
    rng = rng or random.Random()
    x, y = behavior.click_point(rng, box)
    return click_at(x, y, rng, sleep)


def scroll(times=1, rng=None, sleep=time.sleep):
    rng = rng or random.Random()
    u = _user32()
    for _ in range(max(1, int(times))):
        u.mouse_event(0x0800, 0, 0, -120, 0)
        sleep(rng.uniform(0.4, 1.2))


def in_corner(margin=3, size=None):
    """Req 145: a fast move to a corner of the MAIN screen is the emergency stop."""
    x, y = pos()
    w, h = size or main_screen_size()
    return (x <= margin and y <= margin) or (x >= w - 1 - margin and y <= margin) or \
           (x <= margin and y >= h - 1 - margin) or (x >= w - 1 - margin and y >= h - 1 - margin)

def key(name, sleep=time.sleep):
    """One key press by name (esc, tab, enter, ctrl+l ...). Used only for the whitelisted popup action."""
    try:
        import pyautogui
    except ImportError:
        raise EnvError("pyautogui_missing")
    if "+" in name:
        pyautogui.hotkey(*name.split("+"))
    else:
        pyautogui.press(name)
    sleep(0.15)


CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002


def get_clipboard():
    """Current clipboard text, so a paste can put it back exactly as it was."""
    try:
        import ctypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        if not u.OpenClipboard(None):
            return None
        try:
            h = u.GetClipboardData(CF_UNICODETEXT)
            if not h:
                return None
            p = k.GlobalLock(h)
            try:
                return ctypes.wstring_at(p) if p else None
            finally:
                k.GlobalUnlock(h)
        finally:
            u.CloseClipboard()
    except Exception:
        return None


def set_clipboard(text):
    """Puts unicode text on the clipboard (Arabic included). This is the only way to type Arabic reliably:
    pyautogui.write is ASCII only, and the group names are Arabic."""
    import ctypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    data = (text or "") + "\x00"
    if not u.OpenClipboard(None):
        raise EnvError("clipboard_busy")
    try:
        u.EmptyClipboard()
        size = len(data.encode("utf-16-le"))
        h = k.GlobalAlloc(GMEM_MOVEABLE, size)
        if not h:
            raise EnvError("clipboard_alloc_failed")
        p = k.GlobalLock(h)
        if not p:
            raise EnvError("clipboard_lock_failed")
        ctypes.memmove(p, data.encode("utf-16-le"), size)
        k.GlobalUnlock(h)
        if not u.SetClipboardData(CF_UNICODETEXT, h):
            raise EnvError("clipboard_set_failed")
    finally:
        u.CloseClipboard()
    return True


def paste_text(text, rng=None, sleep=time.sleep):
    """Clipboard paste (Ctrl+V), then the owner's own clipboard is restored."""
    try:
        import pyautogui
    except ImportError:
        raise EnvError("pyautogui_missing")
    rng = rng or random.Random()
    before = get_clipboard()
    set_clipboard(text)
    sleep(rng.uniform(0.15, 0.35))
    pyautogui.hotkey("ctrl", "v")
    sleep(rng.uniform(0.25, 0.6))
    if before is not None:
        try:
            set_clipboard(before)
        except EnvError:
            pass
    return len(text)


def needs_clipboard(text, max_typed=80):
    """Arabic (or any non-ASCII) and long text go through the clipboard: pyautogui.write cannot type them."""
    return any(ord(ch) > 127 for ch in (text or "")) or len(text or "") > max_typed


def type_text(text, interval=None, rng=None, sleep=time.sleep):
    """ASCII is typed character by character; anything with Arabic (or a long caption) goes through the clipboard,
    because pyautogui.write cannot type non-ASCII and silently drops it."""
    try:
        import pyautogui
    except ImportError:
        raise EnvError("pyautogui_missing")
    rng = rng or random.Random()
    if needs_clipboard(text):
        return paste_text(text, rng, sleep)
    for ch in text:
        pyautogui.write(ch)
        sleep(interval if interval is not None else rng.uniform(0.03, 0.12))
    return len(text)
