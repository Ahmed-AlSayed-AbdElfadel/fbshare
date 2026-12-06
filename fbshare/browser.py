"""Browser navigation without clicking Chrome's own UI (req 91, 101): focus the Chrome window, then Ctrl+L, type the
address, Enter. Nothing here types a password and nothing opens a page the caller did not ask for."""
import random
import time
from urllib.parse import urlsplit

from . import capture, posturl


class EnvError(Exception):
    def __init__(self, why):
        super().__init__(why)
        self.why = why


ALLOWED_HOSTS = ("facebook.com", "fb.com")


def host_ok(url):
    """Exact host, or a real subdomain of it. "evilfacebook.com" and "notfb.com" are NOT facebook.com:
    a suffix test is not a host test, so the host is parsed, lowercased and stripped of any port."""
    if not isinstance(url, str) or not url:
        return False, "url_empty"
    if any(c in url for c in ("\\", " ", "\t", "\r", "\n")):
        return False, "url_bad_chars"
    try:
        parts = urlsplit(url)
    except ValueError:
        return False, "url_unparseable"
    if (parts.scheme or "").lower() != "https":
        return False, "url_not_https"
    netloc = parts.netloc or ""
    if "@" in netloc:
        return False, "url_userinfo"
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        return False, "url_no_host"
    for allowed in ALLOWED_HOSTS:
        if host == allowed or host.endswith("." + allowed):
            return True, ""
    return False, "url_not_facebook"


class Browser:
    def __init__(self, mouse=None, screen=None, sleep=time.sleep, rng=None, log=None, window_part="facebook"):
        self.mouse = mouse
        self.screen = screen or capture
        self.sleep = sleep
        self.rng = rng or random.Random()
        self.log = log or (lambda *a, **k: None)
        self.window_part = window_part

    def _pyautogui(self):
        try:
            import pyautogui
        except ImportError:
            raise EnvError("pyautogui_missing")
        return pyautogui

    def focus(self):
        """Bring the Chrome window forward by title. Refuses when there is no such window (req 101)."""
        try:
            import pygetwindow as gw
        except ImportError:
            raise EnvError("pygetwindow_missing")
        for w in gw.getAllWindows():
            if self.window_part.lower() in (w.title or "").lower() and w.width > 400:
                try:
                    if w.isMinimized:
                        w.restore()
                    w.activate()
                except Exception:
                    raise EnvError("chrome_focus_failed")
                self.sleep(self.rng.uniform(0.4, 0.9))
                return True
        raise EnvError("chrome_window_missing")

    def open_url(self, url):
        """Ctrl+T, Ctrl+L, type, Enter. Only an https Facebook host is typed into Chrome, and never a /groups/ page:
        req 91 says the flow starts on the page's post, and the only route to a group is the share dialog's search.

        Copy 24: a new tab first, and the keyboard focus is checked before a single character is typed. Ahmed's copy 23
        log shows `ctrl+l` failing to take the address bar while a Facebook dialog held the focus, so the post URL was
        typed into that dialog's search field and the group search then matched nothing. A new tab has its address bar
        focused by Chrome itself, Escape first closes whatever dialog was open, and `address_bar_focused` refuses with
        a named reason when the focus is provably still in the page instead of typing the URL into it."""
        ok, why = host_ok(url)
        if not ok:
            raise EnvError(why)
        if posturl.is_group_url(url):
            raise EnvError("group_url_not_opened")
        g = self._pyautogui()
        self.focus()
        for _ in range(2):                       # copy 24: no dialog or menu left open under the next keystroke
            g.press("esc")
            self.sleep(self.rng.uniform(0.1, 0.25))
        g.hotkey("ctrl", "t")                   # a fresh tab: Chrome focuses its address bar, not the page
        self.sleep(self.rng.uniform(0.4, 0.8))
        g.hotkey("ctrl", "l")
        self.sleep(self.rng.uniform(0.2, 0.5))
        focused, cls = (True, "")
        if self.mouse is not None and hasattr(self.mouse, "address_bar_focused"):
            focused, cls = self.mouse.address_bar_focused()
        self.log("focus_check", "address bar" if focused else "the page has the focus", cls=cls)
        if not focused:
            raise EnvError("address_bar_not_focused:" + (cls or "unknown"))
        g.hotkey("ctrl", "a")
        g.write(url, interval=self.rng.uniform(0.01, 0.03))
        self.sleep(self.rng.uniform(0.2, 0.5))
        g.press("enter")
        self.log("navigate", url)
        return url
