"""Calibration v2: one box + one anchor picture per control, plus the screen and Chrome it was made on (req 106, 112, 148).
Before every click the anchor is compared with the live screen. If the anchor no longer matches, nothing is clicked.
The anchor is a small crop of the control itself, stored as a signature (no image file needed at runtime)."""
import json
import os
import time

from . import imagelogic

VERSION = 2
ITEMS = ("share_button", "share_dialog", "search_field", "first_result", "chip", "next_button", "caption_box", "post_button")
# Req 152 (copy 13): controls whose pixels legitimately differ on every run. The first group row shows that group's
# own name and avatar, so an exact picture comparison would refuse every group except the one calibrated. These are
# checked by shape instead, and the row's identity is the two vision reads before the click.
# Copy 22 (Rio's condition): `second_result` joins this set, so no pixel signature is used anywhere it is verified.
# Both entries are group rows, and a row's pixels are another group's every run. `first_result` is the row that is
# clicked; `second_result` is only a geometry reference for the row pitch and is never clicked.
CONTENT = ("first_result", "second_result")
# Copy 19: the row directly below `first_result`. Optional, so an existing calibration keeps working: it gives the row
# PITCH, and the pitch is what lets the run read and click the second, third and fourth visible row instead of only the
# first. Facebook's group search ranks other groups first for a long name, so the first row alone could never match.
OPTIONAL = ("second_result",)
# Copy 20: the controls a run cannot work without. `chip` and `next_button` are offered by the calibration walk but this
# UI does not have them, and a run without them works from the group row, so a file that lacks them is a complete file.
# `add_control` used to require every name in ITEMS, which made the copy 19 top-up refuse Ahmed's own calibration.
REQUIRED = ("share_button", "share_dialog", "search_field", "first_result", "caption_box", "post_button")


class AnchorError(Exception):
    def __init__(self, why):
        super().__init__(why)
        self.why = why


def empty(screen=None, chrome=None):
    return {"version": VERSION, "created": int(time.time()), "screen": screen or {}, "chrome": chrome or {},
            "items": {}}


def save(path, data):
    data = dict(data)
    data["version"] = VERSION
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return path


def load(path):
    try:
        d = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        raise AnchorError("calibration_missing")
    if not isinstance(d, dict) or int(d.get("version", 0)) < VERSION:
        raise AnchorError("calibration_old")          # 3.4.2 files are not reused: fresh calibration for 4.0.0
    if not isinstance(d.get("items"), dict) or not d["items"]:
        raise AnchorError("calibration_empty")
    return d


def box_ok(box, size):
    if not box or len(box) != 4:
        return False
    x1, y1, x2, y2 = [int(v) for v in box]
    return 0 <= x1 < x2 <= size[0] and 0 <= y1 < y2 <= size[1] and (x2 - x1) >= 8 and (y2 - y1) >= 8


def inner_box(box, margin=6):
    x1, y1, x2, y2 = [int(v) for v in box]
    return (x1 + margin, y1 + margin, max(x1 + margin + 4, x2 - margin), max(y1 + margin + 4, y2 - margin))


def record(data, name, box, img, margin=6):
    """Store the box and the signature of the control inside it. The anchor is the inner area of the box."""
    if name not in ITEMS and name not in OPTIONAL:
        raise AnchorError("unknown_item:" + name)
    if not box_ok(box, img.size):
        raise AnchorError("box_out_of_screen")
    x1, y1, x2, y2 = [int(v) for v in box]
    inner = inner_box(box, margin)
    sig = imagelogic.signature(imagelogic.crop_work(img, inner))
    data["items"][name] = {"box": [x1, y1, x2, y2], "anchor": sig.hex(), "created": int(time.time())}
    return data


def verify(data, name, img):
    """Req 148: the control must still look like it did at calibration time, else refuse."""
    it = (data.get("items") or {}).get(name)
    if not it:
        raise AnchorError("item_not_calibrated:" + name)
    box = it["box"]
    if not box_ok(box, img.size):
        raise AnchorError("box_out_of_screen")
    x1, y1, x2, y2 = box
    inner = (x1 + 6, y1 + 6, max(x1 + 10, x2 - 6), max(y1 + 10, y2 - 6))
    now = imagelogic.signature(imagelogic.crop_work(img, inner))
    if not imagelogic.sig_close(bytes.fromhex(it["anchor"]), now):
        raise AnchorError("anchor_mismatch:" + name)
    return box


def _inner(box):
    x1, y1, x2, y2 = [int(v) for v in box]
    return (x1 + 6, y1 + 6, max(x1 + 10, x2 - 6), max(y1 + 10, y2 - 6))


def glyph_score(data, name, img):
    """Copy 24: the same comparison `verify` makes, as numbers instead of a refusal, plus what the bright-glyph
    comparison would say. Recorded on every look at a control that lives over playing video, so a refusal carries
    evidence of how far off the pixels were instead of only the word `anchor_mismatch`."""
    it = (data.get("items") or {}).get(name) or {}
    box, anchor = it.get("box"), it.get("anchor")
    if not box or not anchor or not box_ok(box, img.size):
        return {"diff": None, "kept": None, "stored": None, "now": None, "glyph_ok": None}
    crop = imagelogic.crop_work(img, _inner(box))
    stored = bytes.fromhex(anchor)
    diff = imagelogic.sig_diff(stored, imagelogic.signature(crop))
    ok, kept, sc, nc = imagelogic.glyph_ok(imagelogic.glyph_from_sig(stored), imagelogic.glyph_grid(crop))
    return {"diff": diff, "kept": kept, "stored": sc, "now": nc, "glyph_ok": ok}


def verify_glyph(data, name, img):
    """Copy 24: the exact check first, and only if it refuses, a bright-glyph check for a control drawn over playing
    video (the reel's share button). Returns (box, how, score) with how in ("exact", "glyph").

    Why this exists: the anchor is a 16x16 grayscale signature of the box's inner area, and a reel's share button is
    drawn over the video itself, so a moved or differently lit frame shifts far more than the 6 cells `sig_close`
    allows and a control that never moved is refused. The glyph rule asks the question that actually matters: are the
    cells that were bright in the calibration still bright, in the same place, and is the region still a glyph rather
    than one bright field. It never accepts a dark or an empty region, and it is used for this one control only."""
    it = (data.get("items") or {}).get(name)
    if not it:
        raise AnchorError("item_not_calibrated:" + name)
    box = it["box"]
    if not box_ok(box, img.size):
        raise AnchorError("box_out_of_screen")
    score = glyph_score(data, name, img)
    if imagelogic.sig_close(bytes.fromhex(it["anchor"]), imagelogic.signature(imagelogic.crop_work(img, _inner(box)))):
        return box, "exact", score
    ok, kept, sc, nc = imagelogic.glyph_ok(imagelogic.glyph_from_sig(bytes.fromhex(it["anchor"])),
                                          imagelogic.glyph_grid(imagelogic.crop_work(img, _inner(box))))
    if ok:
        return box, "glyph", score
    raise AnchorError("anchor_mismatch:%s (diff %s/256, glyph %s of %s, now %s)"
                      % (name, score["diff"], kept, sc, nc))


def verify_shape(data, name, img):
    """Req 148 for a content control (copy 13): the same refusal, decided on what must hold for ANY group.

    The calibrated box must still be on this screen and it must hold something: the only numbers are an ink floor
    (0.005, a seventh of the sparsest real row measured on the laptop) and an ink ceiling (0.98, one solid fill).
    This is a blank detector, never a richness or identity test: a short group name in a wide row passes it, and
    which group the row belongs to is `guards.row_guard`'s two reads before the click."""
    it = (data.get("items") or {}).get(name)
    if not it:
        raise AnchorError("item_not_calibrated:" + name)
    box = it["box"]
    if not box_ok(box, img.size):
        raise AnchorError("box_out_of_screen")
    x1, y1, x2, y2 = box
    ink, span, levels = imagelogic.row_shape(imagelogic.crop_work(img, (x1, y1, x2, y2)))
    if not (imagelogic.ROW_INK_MIN <= ink <= imagelogic.ROW_INK_MAX):
        raise AnchorError("row_not_rendered:%s (ink %.3f, span %.2f, levels %d)" % (name, ink, span, levels))
    return box


def geometry_ok(data, screen_size, chrome_rect=None):
    """The window and the screen must be the ones the calibration was made on (req 148)."""
    sc = data.get("screen") or {}
    if sc.get("w") and (abs(int(sc["w"]) - screen_size[0]) > 2 or abs(int(sc["h"]) - screen_size[1]) > 2):
        return False, "screen_size_changed"
    want = (data.get("chrome") or {}).get("rect")
    if want and chrome_rect:
        for k in ("left", "top", "width", "height"):
            if abs(int(want[k]) - int(chrome_rect[k])) > 6:
                return False, "chrome_window_moved"
    return True, ""
