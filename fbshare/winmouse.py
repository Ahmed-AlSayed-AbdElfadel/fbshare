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


def hover_box(box, rng=None, sleep=time.sleep):
    """Copy 19: a pointer move with NO click. A reel's control rail hides itself over the playing video and wakes on
    pointer movement, so the anchor check can look twice at the same control. Nothing is pressed and nothing is
    clicked here; a control still has to match its calibration exactly before any click happens."""
    try:
        import pyautogui
    except ImportError:
        raise EnvError("pyautogui_missing")
    rng = rng or random.Random()
    x1, y1, x2, y2 = [int(v) for v in box]
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    pyautogui.moveTo(cx, cy, duration=rng.uniform(0.1, 0.2))
    sleep(0.15)
    pyautogui.moveTo(cx + rng.choice((-4, 4)), cy + rng.choice((-4, 4)), duration=rng.uniform(0.05, 0.12))
    return (cx, cy)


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


def _decl(fn, argtypes, restype):
    """Declare one Win32 signature. Idempotent, so the helper below can run on every call."""
    fn.argtypes = argtypes
    fn.restype = restype
    return fn


def _clip_api(api=None):
    """The two Win32 modules with their signatures declared (copy 17). `api` exists so tests can hand in a fake.

    Without these declarations ctypes assumes a 32-bit int for every return value and every argument, so the
    pointer-sized HGLOBAL that `GlobalAlloc` returns is truncated before `GlobalLock` sees it. GlobalLock then fails
    on a value that was never a handle and `set_clipboard` raised `clipboard_lock_failed`. That is deterministic on
    64-bit Python, not clipboard contention: it worked only when the heap happened to return a block below 4 GB. Both
    the Arabic group name and any caption over 80 characters go through this path, so no run could type on the laptop.
    The same truncation made `get_clipboard` return None, which is why the "restore the owner's clipboard" step never
    restored anything."""
    if api is not None:
        u, k = api
    else:
        import ctypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
    import ctypes
    from ctypes import wintypes
    _decl(u.OpenClipboard, [wintypes.HWND], wintypes.BOOL)
    _decl(u.CloseClipboard, [], wintypes.BOOL)
    _decl(u.EmptyClipboard, [], wintypes.BOOL)
    _decl(u.GetClipboardData, [wintypes.UINT], wintypes.HANDLE)
    _decl(u.SetClipboardData, [wintypes.UINT, wintypes.HANDLE], wintypes.HANDLE)
    _decl(k.GlobalAlloc, [wintypes.UINT, ctypes.c_size_t], wintypes.HANDLE)
    _decl(k.GlobalLock, [wintypes.HANDLE], ctypes.c_void_p)
    _decl(k.GlobalUnlock, [wintypes.HANDLE], wintypes.BOOL)
    _decl(k.GlobalFree, [wintypes.HANDLE], wintypes.HANDLE)
    return u, k


def get_clipboard(api=None):
    """Current clipboard text, so a paste can put it back exactly as it was."""
    try:
        import ctypes
        u, k = _clip_api(api)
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


def set_clipboard(text, api=None):
    """Puts unicode text on the clipboard (Arabic included). This is the only way to type Arabic reliably:
    pyautogui.write is ASCII only, and the group names are Arabic. Every Win32 call is declared in `_clip_api`."""
    import ctypes
    u, k = _clip_api(api)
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
            k.GlobalFree(h)                       # copy 18: the block is ours until SetClipboardData takes it
            raise EnvError("clipboard_lock_failed")
        ctypes.memmove(p, data.encode("utf-16-le"), size)
        k.GlobalUnlock(h)
        if not u.SetClipboardData(CF_UNICODETEXT, h):
            k.GlobalFree(h)                       # ownership never moved to Windows, so the block is ours to free
            raise EnvError("clipboard_set_failed")
    finally:
        u.CloseClipboard()
    return True


# The two shapes the run actually pastes: an Arabic group name, and a caption long enough to take the clipboard path
# (`needs_clipboard` sends anything over 80 characters there as well as any non-ASCII text).
CLIPBOARD_SAMPLES = ("\u0634\u0646\u0637\u0629 \u062a\u062c\u0631\u064a\u0628\u064a\u0629",
                     "\u0643\u0627\u0628\u0634\u0646 \u0637\u0648\u064a\u0644 \u0644\u0644\u0627\u062e\u062a\u0628\u0627\u0631 " * 5)


def clipboard_roundtrip(samples=None, api=None, restore=True):
    """Copy 17: a real round trip of BOTH shapes the run pastes (an Arabic group name and a caption over 80 characters),
    so `doctor` proves the clipboard before a run instead of failing in the middle of one. The owner's own clipboard is
    put back afterwards. Returns (ok, detail)."""
    samples = samples or CLIPBOARD_SAMPLES
    before = None
    try:
        before = get_clipboard(api=api)
        for s in samples:
            set_clipboard(s, api=api)
            back = get_clipboard(api=api)
            if back != s:
                return False, "the clipboard returned %r instead of %r" % ((back or "")[:20], s[:20])
        return True, "round-trip ok (an Arabic name and a caption of %d characters)" % len(samples[-1])
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, getattr(e, "why", "") or e)
    finally:
        if restore and before is not None:
            try:
                set_clipboard(before, api=api)
            except Exception:
                pass


def paste_text(text, rng=None, sleep=time.sleep, attempts=3):
    """Clipboard paste (Ctrl+V), then the owner's own clipboard is restored. A clipboard another program is holding
    open is retried a couple of times (`clipboard_busy`) before it is treated as a failure."""
    try:
        import pyautogui
    except ImportError:
        raise EnvError("pyautogui_missing")
    rng = rng or random.Random()
    before = get_clipboard()
    for i in range(attempts):
        try:
            set_clipboard(text)
            break
        except EnvError as e:
            if e.why != "clipboard_busy" or i == attempts - 1:
                raise
            sleep(0.2)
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
