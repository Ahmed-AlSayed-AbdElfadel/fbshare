"""fbshare 4.0.0 - shares a page post into Facebook groups by calibrated boxes, dry by default (req 7, 20, 21)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def version(root=None):
    try:
        return open(os.path.join(root or ROOT, "VERSION"), encoding="utf-8").read().strip()
    except OSError:
        return "0.0.0"


__version__ = version()
