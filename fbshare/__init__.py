"""fbshare 4.0.0 - shares a page post into Facebook groups by calibrated boxes, dry by default (req 7, 20, 21)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def version(root=None):
    try:
        return open(os.path.join(root or ROOT, "VERSION"), encoding="utf-8").read().strip()
    except OSError:
        return "0.0.0"


__version__ = version()

# Copy 17: an install is confirmed by this marker plus the presence of tests/test_copy17.py, not by the version number,
# which never changes inside 4.0.0.
MARKER = "review-17"
