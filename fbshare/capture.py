"""Screen capture and window geometry (req 106, 155). Windows: PIL ImageGrab over the whole virtual desktop.
Nothing here clicks. Every function raises EnvError with a short reason instead of guessing."""
import os

from . import guards


class EnvError(Exception):
    def __init__(self, why):
        super().__init__(why)
        self.why = why


def dpi_aware():
    """Per-monitor DPI awareness so screenshot pixels and click pixels are the same grid (req 106, 3.4.2 lesson)."""
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return True
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
            return True
        except Exception:
            return False


def dpi_scale():
    """The Windows scale factor (1.0 = 100%). Recorded in the calibration report (Rio's evidence fields)."""
    try:
        import ctypes
        return round(ctypes.windll.user32.GetDpiForSystem() / 96.0, 2)
    except Exception:
        return None


def grab(bbox=None):
    """Whole virtual screen (all monitors) or a box. Returns a PIL image in RGB."""
    try:
        from PIL import ImageGrab
    except ImportError:
        raise EnvError("pillow_missing")
    try:
        img = ImageGrab.grab(bbox=bbox, all_screens=True)
    except TypeError:
        img = ImageGrab.grab(bbox=bbox)
    except OSError:
        raise EnvError("screen_capture_failed")
    if img is None or img.size[0] < 100 or img.size[1] < 100:
        raise EnvError("screen_black")
    return img.convert("RGB")


def screen_size():
    img = grab()
    return img.size


def save(img, path, quality=88):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    img.save(path, "JPEG", quality=quality)
    return path


def shrink(img, width=1280):
    if img.size[0] <= width:
        return img
    h = int(round(img.size[1] * width / float(img.size[0])))
    return img.resize((width, h))


def window_rect(title_part="facebook"):
    """The Chrome window rectangle, or None. Used to detect a moved/resized window (req 148, 3.4.2 stop rule)."""
    try:
        import pygetwindow as gw
    except ImportError:
        return None
    for w in gw.getAllWindows():
        t = (w.title or "").lower()
        if title_part.lower() in t and w.width > 400 and w.height > 300:
            return {"left": int(w.left), "top": int(w.top), "width": int(w.width), "height": int(w.height), "title": w.title}
    return None


def same_rect(a, b, tol=4):
    if not a or not b:
        return False
    return all(abs(int(a[k]) - int(b[k])) <= tol for k in ("left", "top", "width", "height"))


def is_blank(img, box=None, min_std=3.0):
    """A black or uniform crop means the window was not there: never click on it."""
    crop = img.crop(box) if box else img
    small = crop.resize((32, 32))
    px = list(small.getdata())
    n = len(px)
    mean = [sum(p[i] for p in px) / float(n) for i in range(3)]
    var = sum((p[i] - mean[i]) ** 2 for p in px for i in range(3)) / float(n * 3)
    return var ** 0.5 < min_std


def safe_grab(log=None):
    """Grab, and record the failure reason instead of crashing the run with a traceback."""
    try:
        return grab()
    except EnvError as e:
        if log:
            log("capture", e.why)
        raise guards.Refuse("capture_" + e.why)
