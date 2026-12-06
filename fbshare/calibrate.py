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
    "second_result": 'اختياري: تاني صف جروب تحت الأول (بيدي المسافة بين الصفوف، ومش مطلوب)', 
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
    "second_result": 'نفس الشاشة، تاني صف في القايمة',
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

    A content control (`anchors.CONTENT`, the two group rows) can never match its own calibrated pixels, because the
    row is a different group's every time. It is reported on its structure instead: `OK first_result (row shape; the
    name is read at run time)` when a rendered row is in the box, `MISMATCH first_result row_not_rendered...` when the
    box is empty. So the check answers the same way for any search term, which is how it is run on the laptop.

    Copy 22: the optional row-pitch box is one of those rows, and it can legitimately be empty when the search returned
    one result, so it is reported as `OK-empty second_result (...)` and counted separately in the summary line. It is
    checked before the `CONTENT` branch on purpose: the shape gate there refuses an empty box, which is right for the
    row that gates a click and wrong for a box that only measures the distance between rows."""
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
    todo = list(names or [n for n in (anchors.ITEMS + anchors.OPTIONAL) if n in data["items"]])
    good, empty, mismatch, not_opened, unstable = [], [], [], [], []
    for name in todo:
        say("")
        say(check_prompt_for(name))
        if (ask("press Enter when that screen is on (s = that screen was never opened): ") or "").strip().lower() == "s":
            not_opened.append(name)
            say("NOT_ON_SCREEN " + name)
            continue
        shot = screen.grab()
        absent = False
        try:
            if name in anchors.OPTIONAL:
                # Copy 21/22: the row-pitch box is a group row and never a fixed control. Shape, plus the geometry that
                # makes it a row pitch at all; no pixel signature, and an empty box is its own outcome, not a failure.
                state, why = second_row_verdict(data, (data["items"][name] or {}).get("box"), shot)
                if state == "mismatch":
                    raise anchors.AnchorError(why)
                absent = state == "empty"
                note = " (" + why + ")"
            elif name in anchors.CONTENT:
                anchors.verify_shape(data, name, shot)
                note = " (row shape; the name is read at run time)"
            else:
                anchors.verify(data, name, shot)
                note = ""
        except anchors.AnchorError as e:
            mismatch.append(name)
            say("MISMATCH " + name + " " + e.why)
            continue
        if absent:
            empty.append(name)
            say("OK-empty " + name + note + " - no second row was on screen; the pitch is only used when one is")
            continue
        moving = _motion(data, name, shot, screen, sleep, stability_gap)
        if moving:
            unstable.append(name)
            say("UNSTABLE " + name + moving)
            continue
        good.append(name)
        say("OK " + name + note)
    say("")
    say("checked on their own screens: %d OK, %d OK-empty, %d MISMATCH, %d UNSTABLE, %d NOT_ON_SCREEN (%d calibrated)" % (
        len(good), len(empty), len(mismatch), len(unstable), len(not_opened), len(todo)))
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
    if not (good or empty):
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


def _add_refusal(data, name, box, size):
    """Copy 19: why this one new box cannot join this calibration, or "" when it can.

    Only `second_result` exists today, and it has one job: measure the row pitch under `first_result`. So it has to be
    the row below it, in the same column, with a plausible gap. A box that is really row 1 again, or a box five rows
    down, would give the run a pitch that reads between two rows and reports `target_not_in_list` while the planned
    group is one row down, which is a worse failure than having no pitch at all."""
    if not anchors.box_ok(box, size):
        return "box_out_of_screen"
    if name != "second_result":
        return ""
    first = (data.get("items") or {}).get("first_result", {}).get("box")
    if not first:
        return "first_result_not_calibrated"
    x1, y1, x2, y2 = [int(v) for v in box]
    fx1, fy1, fx2, fy2 = [int(v) for v in first]
    height = fy2 - fy1
    if y1 < fy2 - 4:
        return "second_result_not_below_first_result"
    pitch = y1 - fy1
    if pitch < max(8, height // 2) or pitch > 4 * height:
        return "second_result_pitch_out_of_range"
    if abs(x1 - fx1) > 12 or abs(x2 - fx2) > 12:
        return "second_result_not_aligned_with_first_result"
    if abs((y2 - y1) - height) > 8:
        return "second_result_height_differs"
    return ""


def second_row_verdict(data, box, img):
    """Copy 21: the check for the optional row-pitch box, one function used by `--add` and by `--check`, so the two
    paths cannot disagree.

    `second_result` is a group row: its pixels are whatever the search returned, another group's name and avatar, and
    when the list holds one result the box is empty. A pixel signature can never match it, which is why
    `calibrate --check` reported `MISMATCH second_result anchor_mismatch:second_result` on a correct calibration. So it
    is verified the way the group row is verified, by shape, plus the geometry that makes it a row pitch at all.

    Returns ("ok" | "empty" | "mismatch", note). An empty box is a pass with a note: the box is a geometry reference
    for the row pitch, never a control that is clicked, and no second row being on screen at check time is legitimate.
    """
    why = _add_refusal(data, "second_result", box, img.size)
    if why:
        return "mismatch", why
    ink, span, levels = imagelogic.row_shape(img.crop(tuple(box)))
    numbers = "ink %.3f, span %.2f, levels %d" % (ink, span, levels)
    if ink > imagelogic.ROW_INK_MAX:
        return "mismatch", "row_not_rendered:second_result (%s)" % numbers
    if ink < imagelogic.ROW_INK_MIN:
        return "empty", "no second row on screen (%s)" % numbers
    return "ok", "row shape (%s)" % numbers


KINDS = ("normal", "reel")


def set_kind(root, kind, drawn_on=None, say=print):
    """Copy 23: relabel the post kind of a calibration that already exists, and change nothing else.

    Ahmed's walk ran without `--kind`, so his file says `normal` while the target post is a reel, and a run refuses
    that with `calibration_kind_mismatch`. Redrawing seven boxes to change one word is not worth it, and a command that
    quietly rewrote the kind would be a way to claim boxes drawn on a normal post are a reel calibration. So the caller
    has to say which kind the boxes were drawn on (`--drawn-on`), a mismatch is refused, and the assertion is written
    into the file's own note.

    Only `post_kind` and `note` differ afterwards; every box, anchor and screenshot reference is unchanged, the file is
    rewritten by the same writer every calibration uses, and the previous file is kept as `calibration.json.bak`. A
    file that already says the kind is left alone and nothing is written.
    """
    kind = (kind or "").strip().lower()
    drawn = (drawn_on or "").strip().lower()
    if kind not in KINDS:
        raise anchors.AnchorError("unknown_kind:" + (kind or "missing"))
    if not drawn:
        raise anchors.AnchorError("drawn_on_required")          # the caller asserts the kind of the boxes, every time
    if drawn not in KINDS:
        raise anchors.AnchorError("unknown_kind:" + drawn)
    if drawn != kind:
        raise anchors.AnchorError("drawn_on_mismatch:%s!=%s" % (drawn, kind))
    path = os.path.join(root, "calibration.json")
    data = anchors.load(path)                                   # refuses an old or an empty file
    missing = [n for n in anchors.REQUIRED if n not in data["items"]]
    if missing:
        raise anchors.AnchorError("calibration_incomplete:" + ",".join(missing))
    before = (data.get("post_kind") or "").strip().lower()
    if before == kind:
        say("post kind: %s (already, nothing written)" % kind)
        return 0
    with open(path, "rb") as f:
        old = f.read()
    with open(path + ".bak", "wb") as f:                        # undo is copying this back
        f.write(old)
    data["post_kind"] = kind
    stamp = time.strftime("%Y-%m-%d %H:%M")
    note = data.get("note") or ""
    data["note"] = (note + ("; " if note else "") +
                    "post_kind relabelled %s -> %s on %s; the caller asserted the boxes were drawn on a %s post "
                    "(calibrate --set-kind %s --drawn-on %s); no box changed" % (
                        before or "?", kind, stamp, drawn, kind, drawn))
    anchors.save(path, data)
    say("post kind: %s -> %s" % (before or "?", kind))
    say("the note records the assertion: the boxes were drawn on a %s post" % drawn)
    say("previous file kept as " + path + ".bak")
    return 0


def add_control(root, name, say=print, screen=None, mouse=None, ask=input, sleep=time.sleep, seconds=6):
    """Copy 19: add ONE optional box to the calibration the run already uses, and leave every other box exactly as it
    is. Ahmed should not redraw six boxes to measure one row pitch.

    Safety: only an OPTIONAL control can be added this way (a required one is a full calibration, never a top-up); the
    file must already be a complete v2 calibration; the screen and the Chrome window must still be the ones the file
    was made on, because every box in it is only meaningful there; the new box is validated before anything is
    written; and the previous file is kept as calibration.json.bak, so the add is undone by copying it back."""
    path = os.path.join(root, "calibration.json")
    if name not in anchors.OPTIONAL:
        raise anchors.AnchorError("not_optional:" + name)
    data = anchors.load(path)
    missing = [n for n in anchors.REQUIRED if n not in data["items"]]      # copy 20: the required set, not every name
    if missing:
        raise anchors.AnchorError("calibration_incomplete:" + ",".join(missing))
    screen = screen or capture
    if mouse is None:
        from . import winmouse as mouse
    capture.dpi_aware()
    img = screen.grab()
    rect = screen.window_rect("facebook") if hasattr(screen, "window_rect") else None
    ok, why = anchors.geometry_ok(data, img.size, rect)
    if not ok:
        raise anchors.AnchorError(why)          # the existing boxes are only meaningful on the screen they were drawn on
    say(prompt_for(name))
    ans = ask("press Enter when the control is on screen (s = skip): ").strip().lower()
    if ans == "s":
        say("  skipped, nothing changed")
        return 0
    _wait(seconds, sleep, say, "move the mouse to the TOP-LEFT corner of the control and hold it still")
    x1, y1 = mouse.pos()
    _wait(seconds, sleep, say, "now the BOTTOM-RIGHT corner")
    x2, y2 = mouse.pos()
    box = [min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)]
    shot = screen.grab()
    state, why = second_row_verdict(data, box, shot) if name == "second_result" else (_add_refusal(data, name, box, shot.size), "")
    if state == "mismatch":
        raise anchors.AnchorError("second_result_not_a_row" if why.startswith("row_not_rendered") else why)
    had = name in data["items"]
    with open(path, "rb") as f:
        before = f.read()
    with open(path + ".bak", "wb") as f:      # undo is copying this back
        f.write(before)
    anchors.record(data, name, box, shot)
    anchors.save(path, data)
    anchor_dir = os.path.join(root, "anchors")
    os.makedirs(anchor_dir, exist_ok=True)
    shot.crop(anchors.inner_box(box)).save(os.path.join(anchor_dir, name + ".png"))
    say("  %s %s saved, the other %d controls are untouched" % (name, "replaced" if had else "box", len(data["items"]) - 1))
    say("previous file kept as " + path + ".bak")
    return 0


def run(root, say=print, screen=None, mouse=None, ask=input, sleep=time.sleep, seconds=6, names=None, kind="normal"):
    screen = screen or capture
    if mouse is None:
        from . import winmouse as mouse
    capture.dpi_aware()
    names = names or (anchors.ITEMS + anchors.OPTIONAL)     # copy 19: the optional row pitch box is offered, not required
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
