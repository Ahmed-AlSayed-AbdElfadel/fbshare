"""Guided calibration (req 106, 112, 148). One box per control, plus an anchor signature of the control inside it.
The owner does this once per machine, in the dedicated Chrome profile, with the window maximized and zoom 100%.
Every later click is a random point inside its box, and the anchor must still match before that click."""
import os
import time

from . import anchors, capture


def _wait(seconds, sleep, say, what):
    say("  " + what + " (%d s)" % seconds)
    for i in range(int(seconds), 0, -1):
        say("  %d" % i)
        sleep(1.0)


def record_box(data, name, img, box):
    return anchors.record(data, name, box, img)


def verify(root, say=print, screen=None, names=None):
    """Check-only: does every calibrated anchor still match the live screen? No clicks, nothing written."""
    screen = screen or capture
    capture.dpi_aware()
    path = os.path.join(root, "calibration.json")
    try:
        data = anchors.load(path)
    except anchors.AnchorError as e:
        say("calibration: " + e.why)
        return 1
    img = screen.grab()
    ok, why = anchors.geometry_ok(data, img.size, screen.window_rect("facebook") if hasattr(screen, "window_rect") else None)
    if not ok:
        say("geometry: " + why + " (redo the calibration)")
    bad = []
    for name in (names or [n for n in anchors.ITEMS if n in data["items"]]):
        try:
            anchors.verify(data, name, img)
            say("OK   " + name)
        except anchors.AnchorError as e:
            bad.append(name)
            say("FAIL " + name + " " + e.why)
    say("")
    say("anchors ok: %d/%d" % (len((names or data["items"])) - len(bad), len(names or data["items"])))
    return 0 if (ok and not bad) else 1


def run(root, say=print, screen=None, mouse=None, ask=input, sleep=time.sleep, seconds=6, names=None):
    screen = screen or capture
    if mouse is None:
        from . import winmouse as mouse
    capture.dpi_aware()
    names = names or anchors.ITEMS
    img = screen.grab()
    rect = screen.window_rect("facebook") if hasattr(screen, "window_rect") else None
    from . import chrome
    data = anchors.empty({"w": img.size[0], "h": img.size[1]}, {"version": chrome.version(), "rect": rect})
    say("calibration: %d controls, one box each. Chrome maximized, zoom 100%%, logged in." % len(names))
    for name in names:
        say("")
        say("control: " + name)
        ans = ask("press Enter when the control is on screen (s = skip): ").strip().lower()
        if ans == "s":
            say("  skipped")
            continue
        _wait(seconds, sleep, say, "move the mouse to the TOP-LEFT corner of the control and hold it still")
        x1, y1 = mouse.pos()
        _wait(seconds, sleep, say, "now the BOTTOM-RIGHT corner")
        x2, y2 = mouse.pos()
        box = [min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)]
        shot = screen.grab()
        try:
            record_box(data, name, shot, box)
        except anchors.AnchorError as e:
            say("  refused: " + e.why)
            continue
        anchors.save(os.path.join(root, "calibration.json"), data)      # saved after every control: a crash keeps the rest
        say("  box %s saved" % (box,))
    if len(data["items"]) < 4:
        say("too few controls (%d). Nothing written." % len(data["items"]))
        return 1
    path = os.path.join(root, "calibration.json")
    anchors.save(path, data)
    say("")
    say("wrote %s (%d controls, Chrome %s, screen %dx%d)" % (path, len(data["items"]),
                                                             data["chrome"]["version"] or "?", data["screen"]["w"], data["screen"]["h"]))
    return 0
