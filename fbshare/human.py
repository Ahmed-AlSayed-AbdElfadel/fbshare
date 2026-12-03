"""Human-like input. Production backend uses pyautogui (Windows SendInput = real OS-level mouse/keyboard).
No DOM or JavaScript clicks anywhere in this program."""
import math
import os
import random
import time


def bezier_path(p0, p1, rng: random.Random, speed=1.0, tremor=1.0, overshoot_prob=0.2):
    """Returns list of (x, y, dt_seconds). Curved path, slow-fast-slow speed, tremor, optional overshoot + correction."""
    pts = []
    ease_kind = rng.choice(["smooth", "smooth", "out", "linear"])      # the speed profile varies per move
    def ease(t):
        if ease_kind == "out":
            return 1 - (1 - t) ** 2.2                                    # fast start, slow landing
        if ease_kind == "linear":
            return 0.85 * t + 0.15 * (t * t * (3 - 2 * t))               # nearly constant speed
        return t * t * (3 - 2 * t)                                       # slow-fast-slow
    def seg(a, b, steps_scale=1.0):
        dist = math.dist(a, b)
        n = max(12, int(dist / 12 * steps_scale))
        # two control points offset sideways by a random amount
        nx, ny = (-(b[1] - a[1]), b[0] - a[0])
        norm = math.hypot(nx, ny) or 1.0
        nx, ny = nx / norm, ny / norm
        off1 = rng.uniform(-0.25, 0.25) * dist
        off2 = rng.uniform(-0.25, 0.25) * dist
        c1 = (a[0] + (b[0] - a[0]) * 0.3 + nx * off1, a[1] + (b[1] - a[1]) * 0.3 + ny * off1)
        c2 = (a[0] + (b[0] - a[0]) * 0.7 + nx * off2, a[1] + (b[1] - a[1]) * 0.7 + ny * off2)
        total = max(0.25, (0.25 + dist / 1800.0) / max(speed, 0.2)) * rng.uniform(0.8, 1.25)
        out = []
        for i in range(1, n + 1):
            t = i / n
            e = ease(t)
            u = 1 - e
            x = u**3 * a[0] + 3 * u * u * e * c1[0] + 3 * u * e * e * c2[0] + e**3 * b[0]
            y = u**3 * a[1] + 3 * u * u * e * c1[1] + 3 * u * e * e * c2[1] + e**3 * b[1]
            x += rng.gauss(0, tremor)
            y += rng.gauss(0, tremor)
            dt = total / n * rng.uniform(0.6, 1.5)
            if rng.random() < 0.03:
                dt += rng.uniform(0.04, 0.15)  # micro pause mid-path
            out.append((x, y, dt))
        return out
    if rng.random() < overshoot_prob:
        d = math.dist(p0, p1) or 1
        ov = (p1[0] + (p1[0] - p0[0]) / d * rng.uniform(6, 22), p1[1] + (p1[1] - p0[1]) / d * rng.uniform(6, 22))
        pts += seg(p0, ov)
        pts += seg(ov, p1, 0.4)
    else:
        pts += seg(p0, p1)
    # end exactly on the target (last point is the click point)
    pts[-1] = (p1[0], p1[1], pts[-1][2])
    return pts


def click_jitter(res, size, scale, rng: random.Random):
    """(dx, dy) in screen pixels. Relative to the element when vision gave its width/height (sigma = 12% of the size,
    never outside +-35% of it, so the click stays well inside the element); otherwise a small fixed 3 px."""
    w, h = res.get("w"), res.get("h")
    if isinstance(w, (int, float)) and isinstance(h, (int, float)) and 0 < w <= 1000 and 0 < h <= 1000:
        wpx, hpx = w / 1000.0 * size[0] / scale, h / 1000.0 * size[1] / scale
        out = []
        for dim in (wpx, hpx):
            sig = max(3.0, min(20.0, 0.12 * dim))
            lim = max(3.0, 0.35 * dim)
            out.append(max(-lim, min(lim, rng.gauss(0, sig))))
        return tuple(out)
    return (rng.gauss(0, 3.0), rng.gauss(0, 3.0))


class PyAutoGuiBackend:
    """Real OS-level input. Requires: pip install pyautogui pillow (Windows)."""
    def __init__(self, rng=None):
        import pyautogui
        pyautogui.FAILSAFE = True   # slam the mouse into a screen corner to abort
        pyautogui.PAUSE = 0
        self.pg = pyautogui
        self.rng = rng or random.Random()

    def position(self):
        p = self.pg.position()
        return (p.x, p.y)

    def move_click(self, x, y, params):
        path = bezier_path(self.position(), (x, y), self.rng, params["move_speed"], params["tremor_px"], params["overshoot_prob"])
        for px, py, dt in path:
            self.pg.moveTo(px, py)
            time.sleep(dt)
        time.sleep(params["click_dwell_ms"] / 1000.0 * self.rng.uniform(0.6, 1.4))
        self.pg.mouseDown()
        time.sleep(self.rng.uniform(0.05, 0.13))
        self.pg.mouseUp()

    def _unicode_char(self, ch):
        """Real OS-level key event for ANY character (Arabic, emoji): SendInput with KEYEVENTF_UNICODE.
        pyautogui.write() cannot type non-ASCII, so Arabic captions and group names need this."""
        import ctypes
        from ctypes import wintypes
        PUL = ctypes.POINTER(ctypes.c_ulong)
        class KI(ctypes.Structure):
            _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("dwExtraInfo", PUL)]
        class MI(ctypes.Structure):
            _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                        ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", PUL)]
        class HI(ctypes.Structure):
            _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]
        class U(ctypes.Union):
            _fields_ = [("ki", KI), ("mi", MI), ("hi", HI)]
        class INPUT(ctypes.Structure):
            _fields_ = [("type", wintypes.DWORD), ("u", U)]
        data = ch.encode("utf-16-le")
        for i in range(0, len(data), 2):                      # surrogate pairs (emoji) go as two units
            unit = int.from_bytes(data[i:i + 2], "little")
            for flags in (0x0004, 0x0004 | 0x0002):           # KEYEVENTF_UNICODE down, then up
                inp = INPUT(1, U(ki=KI(0, unit, flags, 0, None)))
                if ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) != 1:
                    raise RuntimeError("SendInput dropped a key event")      # stop cleanly rather than type a wrong caption

    def type_text(self, text, params):
        """Types like a person: variable per-key delay, rare typo + backspace, pauses between words."""
        typo_at = -1
        if text and self.rng.random() < params.get("typo_prob", 0.0) and len(text) > 8:
            typo_at = self.rng.randint(3, len(text) - 2)
        for i, ch in enumerate(text):
            if i == typo_at:
                self._type_char(self.rng.choice([c for c in text if c != ch and c != " "] or ["a"]))
                time.sleep(self.rng.uniform(0.15, 0.5))
                self.pg.press("backspace")
                time.sleep(self.rng.uniform(0.08, 0.3))
            self._type_char(ch)
            d = max(0.03, self.rng.lognormvariate(math.log(params["type_delay_ms"] / 1000.0), 0.35))
            if ch == " " and self.rng.random() < 0.25:
                d += self.rng.uniform(0.1, 0.45)
            time.sleep(d)

    def _type_char(self, ch):
        import sys
        if sys.platform == "win32":
            self._unicode_char(ch)
        elif ord(ch) < 128:
            self.pg.write(ch)

    def key(self, name):
        self.pg.press(name)

    def scroll(self, dy):
        self.pg.scroll(dy)

    def _chrome_hwnd_ok(self, hwnd):
        import ctypes
        from ctypes import wintypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = k.OpenProcess(0x1000, False, pid.value)       # PROCESS_QUERY_LIMITED_INFORMATION
        buf = ctypes.create_unicode_buffer(520)
        n = wintypes.DWORD(520)
        ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
        k.CloseHandle(h)
        return bool(ok and buf.value.lower().endswith("chrome.exe"))

    OWN_TERMINALS = ("windowsterminal.exe", "conhost.exe", "openconsole.exe", "powershell.exe", "pwsh.exe", "cmd.exe", "wt.exe")
    use_paste = True        # navigate() pastes the URL; set False to type it character by character

    def _exe_name(self, hwnd):
        import ctypes
        from ctypes import wintypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = k.OpenProcess(0x1000, False, pid.value)
        buf = ctypes.create_unicode_buffer(520)
        n = wintypes.DWORD(520)
        ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
        k.CloseHandle(h)
        return (buf.value.lower().replace("\\", "/").split("/")[-1]) if ok else ""

    def _fg(self):
        import ctypes
        return ctypes.windll.user32.GetForegroundWindow()

    def _console_hwnd(self):
        import ctypes
        return ctypes.windll.kernel32.GetConsoleWindow()

    def _pid_of(self, hwnd):
        import ctypes
        from ctypes import wintypes
        pid = wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    def _ancestor_pids(self):
        """Process ids of this program and its parents (python -> py -> shell -> terminal). Empty set when it cannot be read."""
        import ctypes, os
        from ctypes import wintypes
        class PE(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                        ("szExeFile", ctypes.c_wchar * 260)]
        k = ctypes.windll.kernel32
        snap = k.CreateToolhelp32Snapshot(2, 0)           # TH32CS_SNAPPROCESS
        if snap in (0, -1, ctypes.c_void_p(-1).value):
            return set()
        parent = {}
        try:
            e = PE()
            e.dwSize = ctypes.sizeof(PE)
            ok = k.Process32FirstW(snap, ctypes.byref(e))
            while ok:
                parent[e.th32ProcessID] = e.th32ParentProcessID
                ok = k.Process32NextW(snap, ctypes.byref(e))
        finally:
            k.CloseHandle(snap)
        out, p = set(), os.getpid()
        while p and p not in out and len(out) < 12:
            out.add(p)
            p = parent.get(p, 0)
        return out

    def _is_own_terminal(self, hwnd):
        """The window the program was started from: our console handle, or a window of one of our parent processes (the terminal
        app). Another terminal Ahmed happens to use is NOT ours. If the process chain cannot be read, fall back to the program name."""
        try:
            if hwnd == self._console_hwnd():
                return True
        except Exception:
            pass
        try:
            anc = self._ancestor_pids()
        except Exception:
            anc = set()
        if anc and self._pid_of(hwnd) in anc:
            return True
        if os.environ.get("FBSHARE_BRIDGE_SPAWN"):
            # started by the bridge in its own new console: that console window can show up as a python/py window, never as another app
            try:
                if self._exe_name(hwnd) in ("python.exe", "pythonw.exe", "py.exe"):
                    return True
            except Exception:
                pass
        if anc:
            return False
        return self._exe_name(hwnd) in self.OWN_TERMINALS

    def _chrome_hwnd_ok_name(self, hwnd):
        return self._chrome_hwnd_ok(hwnd)

    def _find_chrome(self):
        """Largest visible, not minimised Chrome window (or a minimised one as a last choice), as a handle; None if there is none."""
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        found = []
        proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def cb(hwnd, _):
            if u.IsWindowVisible(hwnd) and self._chrome_hwnd_ok(hwnd):
                r = wintypes.RECT()
                u.GetWindowRect(hwnd, ctypes.byref(r))
                w, h = r.right - r.left, r.bottom - r.top
                if (w > 300 and h > 300) or u.IsIconic(hwnd):
                    found.append((0 if u.IsIconic(hwnd) else 1, w * h, hwnd))
            return True
        u.EnumWindows(proto(cb), 0)
        return max(found)[2] if found else None

    def _activate(self, hwnd):
        """Bring a window to the front. Allowed by Windows right after the user typed in OUR console."""
        import ctypes
        u = ctypes.windll.user32
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)                      # SW_RESTORE
        u.keybd_event(0x12, 0, 0, 0)                   # a tap on Alt lifts Windows' foreground lock
        u.keybd_event(0x12, 0, 2, 0)
        u.SetForegroundWindow(hwnd)

    def _rect_of(self, hwnd):
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
        return (r.left, r.top, r.right - r.left, r.bottom - r.top)

    allow_foreground_fix = False

    def _minimize(self, hwnd):
        """Hide our own terminal window. Minimising a window needs no foreground rights, so Windows' focus lock does not apply."""
        import ctypes
        ctypes.windll.user32.ShowWindow(hwnd, 6)            # SW_MINIMIZE

    def describe_foreground(self):
        try:
            h = self._fg()
            return "%s#%s" % (self._exe_name(h) or "?", h)
        except Exception:
            return "unknown"

    def _note_focus(self, **kw):
        self.__dict__.setdefault("focus_events", []).append(kw)

    def pop_focus_events(self):
        ev = self.__dict__.get("focus_events", [])
        self.focus_events = []
        return ev

    def window_rect(self):
        """Chrome window (left, top, width, height). Raises if Chrome is not the active window.
        One exception, never a click on another window: when our OWN terminal is in front (the program was just started from it, or
        Ahmed just pressed Enter there) and allow_foreground_fix is set, we first TRY to bring Chrome to the front (Windows may refuse),
        and if that fails we MINIMISE our own terminal, so the Chrome window behind it becomes the front window. Then Chrome is checked again."""
        hwnd = self._fg()
        if not hwnd:
            raise RuntimeError("no foreground window")
        if not self._chrome_hwnd_ok(hwnd):
            if not (self.allow_foreground_fix and self._is_own_terminal(hwnd)):
                raise RuntimeError("Chrome is not the foreground window")
            ch = self._find_chrome()
            before = self.describe_foreground()
            if ch is None:
                self._note_focus(before=before, method="none", ok=False, why="no Chrome window found")
                raise RuntimeError("Chrome is not the foreground window")
            self._activate(ch)
            time.sleep(0.5)
            h2 = self._fg()
            if h2 and self._chrome_hwnd_ok(h2):
                self._note_focus(before=before, method="foreground", ok=True, after=self.describe_foreground())
                hwnd = h2
            else:
                after_try = self.describe_foreground()
                self._minimize(hwnd)
                time.sleep(0.8)
                h3 = self._fg()
                if h3 and self._chrome_hwnd_ok(h3):
                    self._note_focus(before=before, method="minimize", ok=True, foreground_refused=after_try, after=self.describe_foreground())
                    hwnd = h3
                else:
                    self._note_focus(before=before, method="minimize", ok=False, foreground_refused=after_try, after=self.describe_foreground())
                    raise RuntimeError("Chrome is not the foreground window")
        self.allow_foreground_fix = False                # used once: the next time Chrome is not in front, the pause comes back
        return self._rect_of(hwnd)

    def chrome_rect_any(self):
        """Largest visible Chrome window even when it is not in front (used by calibrate, where the terminal is in front)."""
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        found = []
        proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def cb(hwnd, _):
            if u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd) and self._chrome_hwnd_ok(hwnd):
                r = wintypes.RECT()
                u.GetWindowRect(hwnd, ctypes.byref(r))
                w, h = r.right - r.left, r.bottom - r.top
                if w > 300 and h > 300:
                    found.append((w * h, (r.left, r.top, w, h)))
            return True
        u.EnumWindows(proto(cb), 0)
        if not found:
            raise RuntimeError("no visible Chrome window found")
        return max(found)[1]

    def _grab(self, x=None, y=None, w=None, h=None):
        """Screenshot of ANY monitor. pyautogui.screenshot() only sees the primary monitor, so Pillow grabs the whole virtual
        desktop and crops. Coordinates are virtual-desktop pixels (negative on a monitor left of / above the primary)."""
        from PIL import ImageGrab
        if x is None:
            img = ImageGrab.grab(all_screens=True)
        else:
            img = ImageGrab.grab(bbox=(int(x), int(y), int(x) + max(1, int(w)), int(y) + max(1, int(h))), all_screens=True)
        if img.convert("L").getextrema()[1] <= 2:
            raise RuntimeError("screenshot is completely black (wrong monitor or capture problem)")
        return img

    def virtual_screen(self):
        """(left, top, width, height) of the whole desktop across all monitors."""
        import ctypes
        m = ctypes.windll.user32.GetSystemMetrics
        return (m(76), m(77), m(78), m(79))        # SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN

    def check_display(self, rect, tolerance=16):
        """The Chrome window must lie inside the virtual desktop (a maximized window overhangs by ~8 px, hence the tolerance)."""
        vl, vt, vw, vh = self.virtual_screen()
        l, t, w, h = rect
        if l < vl - tolerance or t < vt - tolerance or l + w > vl + vw + tolerance or t + h > vt + vh + tolerance:
            raise RuntimeError(f"Chrome window {rect} is outside the screen area {(vl, vt, vw, vh)}")

    def region_signature(self, x, y, w, h, n=16):
        """16x16 grayscale fingerprint of a screen rectangle (list of 0-255 ints)."""
        img = self._grab(x, y, w, h).convert("L")
        from PIL import Image
        return list(img.resize((n, n), Image.BILINEAR).getdata())

    def save_step_shot(self, path):
        """Full Chrome window screenshot for the dry-run review folder."""
        import os
        os.makedirs(os.path.dirname(path), exist_ok=True)
        l, t, w, h = self.window_rect()
        img = self._grab(l, t, w, h)
        img.convert("RGB").save(path, "JPEG", quality=70)

    def is_locked(self):
        """True while the Windows desktop is locked or asleep (input desktop not accessible)."""
        try:
            import ctypes
            h = ctypes.windll.user32.OpenInputDesktop(0, False, 0x0100)
            if not h:
                return True
            ctypes.windll.user32.CloseDesktop(h)
            return False
        except Exception:
            return True       # fail closed: if we cannot tell, treat the screen as locked and do nothing

    def launch_chrome(self, url):
        """Cold start: no Chrome window yet -> open Chrome ourselves with the post URL. A window launched from the
        user's own console session normally gets foreground rights, which sidesteps the focus fight entirely.
        Returns "exists" (a Chrome window is already there - nothing to do), "launched", or "failed"."""
        import sys
        if sys.platform != "win32":
            return "exists"                     # off Windows the environment provides the window
        if self._find_chrome() is not None:
            return "exists"
        import os, subprocess
        exe = None
        for base in (os.environ.get("PROGRAMFILES", ""), os.environ.get("PROGRAMFILES(X86)", ""), os.environ.get("LOCALAPPDATA", "")):
            cand = os.path.join(base, "Google", "Chrome", "Application", "chrome.exe") if base else ""
            if cand and os.path.exists(cand):
                exe = cand
                break
        try:
            if exe:
                subprocess.Popen([exe, "--new-window", "--start-maximized", url])
            else:
                os.startfile(url)               # last resort: the default browser, still launched from our console
            self._note_focus(method="launch", ok=True)
            return "launched"
        except Exception as e:
            self._note_focus(method="launch", ok=False, error=type(e).__name__)
            return "failed"

    def primary_screen(self):
        """(left, top, width, height) of the primary monitor. The primary monitor always starts at (0,0)."""
        sz = self.pg.size()
        return (0, 0, int(sz.width), int(sz.height))

    def _set_clipboard(self, text):
        """Put text on the Windows clipboard (CF_UNICODETEXT). Returns True on success."""
        import ctypes
        from ctypes import wintypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        CF_UNICODETEXT, GMEM_MOVEABLE = 13, 0x0002
        data = (text + "\0").encode("utf-16-le")
        if not u.OpenClipboard(None):
            return False
        try:
            u.EmptyClipboard()
            h = k.GlobalAlloc(GMEM_MOVEABLE, len(data))
            if not h:
                return False
            p = k.GlobalLock(h)
            if not p:
                k.GlobalFree(h)
                return False
            ctypes.memmove(p, data, len(data))
            k.GlobalUnlock(h)
            if not u.SetClipboardData(CF_UNICODETEXT, h):
                k.GlobalFree(h)
                return False
            return True
        finally:
            u.CloseClipboard()

    def navigate(self, url):
        """Open a URL in Chrome. Paste the URL instead of typing it: a paste that misses the address bar
        is a no-op, while typed letters that miss it reach the page and can trigger Facebook's
        keyboard-shortcuts dialog. Falls back to typing only when the clipboard is unavailable."""
        import sys
        self.pg.hotkey("ctrl", "l")
        time.sleep(self.rng.uniform(0.3, 0.8))
        if sys.platform == "win32" and self.use_paste and self._set_clipboard(url):
            self.pg.hotkey("ctrl", "v")
        else:
            self.type_text(url, {"type_delay_ms": 70, "typo_prob": 0.0})
        time.sleep(self.rng.uniform(0.2, 0.6))
        self.pg.press("enter")

    def hover_center(self, params):
        """Move the mouse over the middle of the Chrome window so a scroll lands on the feed."""
        x, y, w, h = self.window_rect()
        self.move(x + w * self.rng.uniform(0.4, 0.6), y + h * self.rng.uniform(0.4, 0.7), params)

    def move(self, x, y, params):
        path = bezier_path(self.position(), (x, y), self.rng, params["move_speed"], params["tremor_px"], params["overshoot_prob"])
        for px, py, dt in path:
            self.pg.moveTo(px, py)
            time.sleep(dt)

    def screenshot(self):
        return self.screenshot_jpeg(region=self.window_rect())

    def screenshot_jpeg(self, region=None, max_width=960, quality=75):
        """Returns (jpeg_bytes, scale, (offset_x, offset_y)). Coordinates from vision map back with map_point()."""
        import io
        img = self._grab(*region) if region else self._grab()
        scale = 1.0
        if img.width > max_width:
            scale = max_width / img.width
            from PIL import Image
            img = img.resize((max_width, int(img.height * scale)), Image.LANCZOS)
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "JPEG", quality=quality)
        off = (region[0], region[1]) if region else (0, 0)
        return buf.getvalue(), scale, off, (img.width, img.height)


def map_point(x, y, scale, offset):
    """Pixel coordinates in the downscaled crop -> real screen coordinates."""
    return (x / scale + offset[0], y / scale + offset[1])


def map_norm(x, y, size, scale, offset):
    """Gemini answers on a 0-1000 grid (its native format). Grid -> crop pixels -> real screen coordinates."""
    w, h = size
    return map_point(x / 1000.0 * w, y / 1000.0 * h, scale, offset)
