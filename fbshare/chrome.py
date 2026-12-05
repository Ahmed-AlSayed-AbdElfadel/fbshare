"""Dedicated Chrome profile (owner decision 4, req 32-36). The program launches Chrome itself with its own profile
directory and refuses to touch the owner's normal Chrome profile. Login is done once by the owner by hand."""
import os
import subprocess
import sys

from . import capture


class EnvError(Exception):
    def __init__(self, why):
        super().__init__(why)
        self.why = why


DEFAULT_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]


def default_user_data_dir():
    return os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data")


def same_path(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def chrome_exe(path=None):
    if path:
        if not os.path.exists(path):
            raise EnvError("chrome_not_found:" + path)
        return path
    for p in DEFAULT_PATHS:
        if p and os.path.exists(p):
            return p
    raise EnvError("chrome_not_found")


def profile_dir(root, name="chrome_profile"):
    d = os.path.abspath(os.path.join(root, name))
    if same_path(d, default_user_data_dir()):
        raise EnvError("refused_default_profile")            # req 36: never the owner's own profile
    return d


def launch(root, url="https://www.facebook.com/", name="chrome_profile", exe=None, lang="ar", extra=()):
    d = profile_dir(root, name)
    os.makedirs(d, exist_ok=True)
    args = [chrome_exe(exe), "--user-data-dir=" + d, "--profile-directory=Default",
            "--no-first-run", "--no-default-browser-check", "--lang=" + lang,
            "--start-maximized", url] + list(extra)
    if sys.platform != "win32":
        raise EnvError("not_windows")
    proc = subprocess.Popen(args, close_fds=True)
    return {"pid": proc.pid, "profile_dir": d, "args": args}


def version(exe=None):
    """Chrome version from the file version info, recorded in the calibration file (Rio's evidence bar)."""
    p = chrome_exe(exe)
    try:
        import ctypes
        from ctypes import wintypes
        size = ctypes.windll.version.GetFileVersionInfoSizeW(p, None)
        if not size:
            return ""
        buf = ctypes.create_string_buffer(size)
        ctypes.windll.version.GetFileVersionInfoW(p, 0, size, buf)
        r = ctypes.c_void_p()
        ln = wintypes.UINT()
        if not ctypes.windll.version.VerQueryValueW(buf, u"\\", ctypes.byref(r), ctypes.byref(ln)):
            return ""
        class FI(ctypes.Structure):
            _fields_ = [("dwSignature", wintypes.DWORD), ("dwStrucVersion", wintypes.DWORD),
                        ("dwFileVersionMS", wintypes.DWORD), ("dwFileVersionLS", wintypes.DWORD)]
        fi = ctypes.cast(r, ctypes.POINTER(FI)).contents
        return "%d.%d.%d.%d" % (fi.dwFileVersionMS >> 16, fi.dwFileVersionMS & 0xFFFF,
                                fi.dwFileVersionLS >> 16, fi.dwFileVersionLS & 0xFFFF)
    except Exception:
        return ""


def wait_window(timeout_s=45, sleep=None):
    import time as _t
    sleep = sleep or _t.sleep
    t0 = _t.time()
    while _t.time() - t0 < timeout_s:
        r = capture.window_rect("facebook")
        if r:
            return r
        sleep(1.0)
    return None


LOGIN_HELP = ("Chrome is open with the fbshare profile. Log in to Facebook by hand (the program never types a password "
              "and never stores one). When the Facebook home page is showing, come back here and press Enter.")


def wait_login(root, ask=input, say=print, screen=None, vision_check=None, timeout_s=900, sleep=None):
    """Req 29-38: the owner logs in by hand, once, in the dedicated profile. The program only waits and then checks
    that the page is no longer a login page. Returns (ok, note)."""
    import time as _t
    from . import capture
    screen = screen or capture
    say(LOGIN_HELP)
    t0 = _t.time()
    while True:
        try:
            ask("press Enter when Facebook is showing: ")
        except EOFError:
            return False, "no_console"
        img = screen.grab()
        if vision_check is None:
            return True, "owner_confirmed"
        try:
            answer = (vision_check(img) or "").lower()
        except Exception as e:
            return False, "login_check_failed:" + type(e).__name__
        if any(w in answer for w in ("login", "log in", "sign in")):
            say("still a login page: " + answer[:80])
            if _t.time() - t0 > timeout_s:
                return False, "login_timeout"
            continue
        return True, "checked:" + answer[:60]
