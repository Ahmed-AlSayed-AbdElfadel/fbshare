"""Guided calibration (req 106, 112, 148). One box per control, plus an anchor signature of the control inside it.
The owner does this once per machine, in the dedicated Chrome profile, with the window maximized and zoom 100%.
Every later click is a random point inside its box, and the anchor must still match before that click."""
import os
import time

from . import anchors, capture, imagelogic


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


# The screen each control lives on, for `calibrate --check`. The anchor check compares the stored signature at the
# calibrated coordinates against the current screen; it does not search. The controls sit on three different screens,
# so each one can only be checked while its own screen is open.
SCREEN_AR = {
    "share_button": 'افتح البوست نفسه في كروم (البوست اللي هيتشارك)',
    "share_dialog": 'من البوست اضغط "مشاركة" لحد ما شاشة "مشاركة في مجموعة" تفتح',
    "search_field": 'سيب شاشة "مشاركة في مجموعة" مفتوحة',
    "first_result": 'اكتب اسم أي جروب في خانة البحث لحد ما القايمة تبان تحتها',
    "chip": 'اختار الجروب، لو فيه شريحة اسمها',
    "next_button": 'نفس الشاشة، لو فيه زر "التالي"',
    "caption_box": 'كمّل لحد شاشة "إنشاء منشور"',
    "post_button": 'سيب شاشة "إنشاء منشور" مفتوحة',
}


def check_prompt_for(name):
    ar = SCREEN_AR.get(name)
    return ("check: " + name + "  -  " + ar) if ar else ("check: " + name)


def _wait(seconds, sleep, say, what):
    say("  " + what + " (%d s)" % seconds)
    for i in range(int(seconds), 0, -1):
        say("  %d" % i)
        sleep(1.0)


def record_box(data, name, img, box):
    return anchors.record(data, name, box, img)


def _motion(data, name, shot, screen, sleep, gap):
    """Copy 16: a control whose own box changes between two grabs a moment apart cannot be used as an anchor: the box
    is sitting on a video, on an animating area or on something that scrolls. Returns the message to print, or "" when
    the box is still. This is the check that would have caught `share_button`'s neighbours before the first dry run:
    `--check` used to grab once, so a box over a playing reel passed it and then stopped the run on group one."""
    box = (data.get("items") or {}).get(name, {}).get("box")
    if not box:
        return ""
    box = tuple(box)
    sleep(gap)
    again = screen.grab()
    if imagelogic.sig_close(imagelogic.signature(shot.crop(box)), imagelogic.signature(again.crop(box))):
        return ""
    return (" (this box changed between two grabs %.1f s apart: it sits on a video or an animating area, so point the "
            "box at the control only)" % gap)


def verify(root, say=print, screen=None, names=None, ask=None, sleep=None, stability_gap=1.2):
    """Check-only: no clicks, nothing written. Geometry first, then one control at a time on the screen it lives on.

    Why it works this way: `anchors.verify` compares the stored signature at the calibrated coordinates against the
    current screen; it does not search. The controls sit on three different screens (the post, the share dialog, the
    composer), so checking all of them against one screenshot can never pass: by the time the check runs, the dialogs
    are closed. Geometry is still the early warning for `screen_size_changed` and `chrome_window_moved` and must pass
    before anything else is checked. Each control then gets its own screen, opened by the owner as the check prompts
    (the same walk `calibrate` does): OK when its anchor matches there, MISMATCH when it does not match on its own
    screen, NOT_ON_SCREEN when that screen was never opened.

    Pass = geometry fine, at least one control checked, and none mismatched on its own screen.

    A content control (`anchors.CONTENT`, the first group row) can never match its own calibrated pixels, because the
    row is a different group's every time. It is reported on its structure instead: `OK first_result (row shape; the
    name is read at run time)` when a rendered row is in the box, `MISMATCH first_result row_not_rendered...` when the
    box is empty. So the check answers the same way for any search term, which is how it is run on the laptop."""
    screen = screen or capture
    sleep = sleep or time.sleep
    capture.dpi_aware()
    if ask is None:
        def ask(_prompt=""):
            return ""                                   # non-interactive (tests, a piped run): walk straight through
    path = os.path.join(root, "calibration.json")
    try:
        data = anchors.load(path)
    except anchors.AnchorError as e:
        say("calibration: " + e.why)
        return 1
    img = screen.grab()
    ok, why = anchors.geometry_ok(data, img.size, screen.window_rect("facebook") if hasattr(screen, "window_rect") else None)
    if not ok:
        say("geometry: " + why + " (maximize Chrome on the laptop screen, keep the monitors as they were, then repeat this check)")
        say("geometry failed: the per-control check was not run")
        return 1
    say("geometry: ok (%dx%d)" % (img.size[0], img.size[1]))
    todo = list(names or [n for n in anchors.ITEMS if n in data["items"]])
    good, mismatch, not_opened, unstable = [], [], [], []
    for name in todo:
        say("")
        say(check_prompt_for(name))
        if (ask("press Enter when that screen is on (s = that screen was never opened): ") or "").strip().lower() == "s":
            not_opened.append(name)
            say("NOT_ON_SCREEN " + name)
            continue
        shot = screen.grab()
        try:
            if name in anchors.CONTENT:
                anchors.verify_shape(data, name, shot)
                note = " (row shape; the name is read at run time)"
            else:
                anchors.verify(data, name, shot)
                note = ""
        except anchors.AnchorError as e:
            mismatch.append(name)
            say("MISMATCH " + name + " " + e.why)
            continue
        moving = _motion(data, name, shot, screen, sleep, stability_gap)
        if moving:
            unstable.append(name)
            say("UNSTABLE " + name + moving)
            continue
        good.append(name)
        say("OK " + name + note)
    say("")
    say("checked on their own screens: %d OK, %d MISMATCH, %d NOT_ON_SCREEN (%d calibrated)" % (
        len(good), len(mismatch), len(not_opened), len(todo)))
    if unstable:
        say("unstable, so not usable as an anchor: " + ", ".join(unstable))
    missing = [n for n in anchors.ITEMS if n not in data["items"]]
    if missing:
        say("not calibrated (the run does not use them): " + ", ".join(missing))
    if not_opened:
        say("never opened, so not checked: " + ", ".join(not_opened))
    f = report_fields(data, root)
    say("profile %s | window %s | screen %s | dpi %s | zoom %s | chrome %s | post kind %s" % (
        f["profile_path"], f["window_size"], f["screen"], f["dpi_scale"], f["zoom"], f["chrome_version"], f["post_kind"]))
    if unstable:
        say("check failed: " + ", ".join(unstable) + " moved between two grabs %.1f s apart (a box on a video or an "
            "animating area; point the box at the control only, then run the check again)" % stability_gap)
        return 1
    if mismatch:
        say("check failed: " + ", ".join(mismatch) + " did not match on their own screen (redo the calibration)")
        return 1
    if not good:
        say("check failed: nothing was checked (every screen was skipped)")
        return 1
    say("check passed")
    return 0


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
