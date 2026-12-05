"""Guided calibration (req 106, 112, 148). One box per control, plus an anchor signature of the control inside it.
The owner does this once per machine, in the dedicated Chrome profile, with the window maximized and zoom 100%.
Every later click is a random point inside its box, and the anchor must still match before that click."""
import os
import time

from . import anchors, capture


# One short Arabic line per control, printed before the "press Enter" prompt, so the terminal itself says what to
# point at. The English control name stays on the same line, so the log and the docs stay greppable.
CONTROL_AR = {
    "share_button": 'زر "مشاركة" اللي تحت البوست (تحت الفيديو)',
    "share_dialog": 'شاشة "مشاركة في مجموعة" اللي بتفتح بعد "مشاركة": حط المربع على عنوانها فوق، مش على صف جروب',
    "search_field": 'خانة البحث اللي فوق في نفس الشاشة',
    "first_result": 'أول صف جروب في القايمة تحت خانة البحث (اسم الجروب اللي هيتشارك فيه)',
    "caption_box": 'مربع الكابشن الفاضي في شاشة "إنشاء منشور"',
    "post_button": 'الزر الأزرق "نشر" اللي تحت (متضغطوش دلوقتي)',
    # the two optional controls: a skip hint, not a pointing instruction
    "chip": 'اختياري: لو مفيش شريحة اسم الجروب بعد ما تختار الجروب، اضغط s',
    "next_button": 'اختياري: لو مفيش زر "التالي"، اضغط s',
}


def prompt_for(name):
    """The line printed before the prompt of one control: English name first, then the Arabic instruction."""
    ar = CONTROL_AR.get(name)
    return ("control: " + name + "  -  " + ar) if ar else ("control: " + name)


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
    missing = [n for n in anchors.ITEMS if n not in data["items"]]
    if missing:
        say("not calibrated (the run does not use them): " + ", ".join(missing))
    f = report_fields(data, root)
    say("profile %s | window %s | screen %s | dpi %s | zoom %s | chrome %s | post kind %s" % (
        f["profile_path"], f["window_size"], f["screen"], f["dpi_scale"], f["zoom"], f["chrome_version"], f["post_kind"]))
    return 0 if (ok and not bad) else 1


def report_fields(data, root, cfg=None):
    """The fields Rio asked for, read back out of a calibration file (no screen needed)."""
    ch = data.get("chrome") or {}; sc = data.get("screen") or {}
    rect = ch.get("rect") or {k: ch.get(k) for k in ("left", "top", "width", "height")}
    return {
        "profile_path": data.get("profile") or (cfg or {}).get("chrome_profile_dir", "chrome_profile"),
        "window_size": "%sx%s" % (rect.get("width", "?"), rect.get("height", "?")),
        "window_rect": rect,
        "screen": "%sx%s" % (sc.get("w", "?"), sc.get("h", "?")),
        "dpi_scale": data.get("dpi_scale"),
        "zoom": data.get("zoom", 100),
        "chrome_version": ch.get("version") or "?",
        "post_kind": data.get("post_kind", "normal"),
        "anchors_dir": data.get("anchors_dir", "anchors"),
        "controls": sorted((data.get("items") or {}).keys()),
        "coordinates": {k: v.get("box") for k, v in (data.get("items") or {}).items()},
        "created": data.get("created"),
        "version": data.get("version"),
        "note": data.get("note", ""),
    }


def run(root, say=print, screen=None, mouse=None, ask=input, sleep=time.sleep, seconds=6, names=None, kind="normal"):
    screen = screen or capture
    if mouse is None:
        from . import winmouse as mouse
    capture.dpi_aware()
    names = names or anchors.ITEMS
    img = screen.grab()
    rect = screen.window_rect("facebook") if hasattr(screen, "window_rect") else None
    from . import chrome
    try:
        chrome_ver = chrome.version()
    except Exception:
        chrome_ver = ""
    data = anchors.empty({"w": img.size[0], "h": img.size[1]}, {"version": chrome_ver, "rect": rect})
    data["dpi_scale"] = capture.dpi_scale()
    data["zoom"] = 100
    data["profile"] = os.path.join(root, "chrome_profile")
    data["post_kind"] = kind
    data["anchors_dir"] = "anchors"
    data["note"] = "calibration v2 for fbshare 4.0.0; a 3.4.2 calibration file is never reused; one calibration per post kind"
    anchor_dir = os.path.join(root, "anchors")
    os.makedirs(anchor_dir, exist_ok=True)
    say("calibration: %d controls, one box each. Chrome maximized, zoom 100%%, logged in." % len(names))
    for name in names:
        say("")
        say(prompt_for(name))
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
            shot.crop(anchors.inner_box(box)).save(os.path.join(anchor_dir, name + ".png"))
        except anchors.AnchorError as e:
            say("  refused: " + e.why)
            continue
        anchors.save(os.path.join(root, "calibration.json"), data)      # saved after every control: a crash keeps the rest
        say("  box %s saved" % (box,))
    skipped = [n for n in names if n not in data["items"]]
    if skipped:
        say("not calibrated, the run does not use them: " + ", ".join(skipped))
        say("(skip only a control this UI really does not have; a control that exists must be calibrated)")
    if len(data["items"]) < 4:
        say("too few controls (%d). Nothing written." % len(data["items"]))
        return 1
    path = os.path.join(root, "calibration.json")
    anchors.save(path, data)
    say("")
    say("wrote %s (%d controls, Chrome %s, screen %dx%d, post kind %s)" % (
        path, len(data["items"]), data["chrome"]["version"] or "?", data["screen"]["w"], data["screen"]["h"], kind))
    say("anchor screenshots: " + anchor_dir)
    return 0
