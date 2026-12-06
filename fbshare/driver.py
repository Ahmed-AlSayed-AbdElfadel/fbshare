"""The real adapter layer: turns one step of machine.run_group into real screen work on the laptop.
Everything it touches is injected (`screen`, `mouse`, `vision`, `browser`), so the same class runs in tests with fakes.
Safety, in order: dry never clicks Post; a live Post needs a consumed signed order and confidence >= 0.7;
an anchor mismatch, a moved window, a blank screen, a login page or a restriction stops before any click."""
import os
import random
import time

from . import anchors, capture, guards, imagelogic, posturl, winmouse
from .screens import CHIP_QUESTION, ROW_QUESTION
from .vision import VisionStop


def _refuse_from_anchor(e):
    """One mapping from an anchor refusal to the reason the machine sees, so the click path and the read path
    cannot drift apart (req 102, 148, 152)."""
    if e.why.startswith("anchor_mismatch"):
        return guards.Refuse("anchor_mismatch")
    if e.why.startswith("row_not_rendered"):
        return guards.Refuse("row_not_rendered")
    return guards.Refuse(e.why)


# Copy 24: the controls that are drawn OVER the reel's playing video. Their box holds video pixels, so the exact
# signature drifts while the control itself does not move. Only these may fall back to the bright-glyph check, and
# `tests/test_copy24.py` pins that every other control still needs the exact match.
VIDEO_CONTROLS = ("share_button",)


# The stability check samples one screen, not the whole desktop (copy 16). It used to sample every calibrated box on
# every screen, so on the post screen the dialog and composer boxes were compared against whatever the post page had at
# those pixels: on a reel that is a playing video, the pixels change every frame, and `wait_loaded` stopped every group
# with `screen_not_stable` before the first click. Ahmed's own measurement, max pixel difference between shots taken
# seconds apart: share_button [0,0], share_dialog [0,0], search_field [131,161], first_result [154,142],
# caption_box [151,144], post_button [24,56]. Only the Share button is on the post screen.
#
# The set is derived from the screen each control lives on (the same three screens the calibration walks) and from the
# control the step acts on, not from a guess about which screen happens to be up: a UI without a chip or a Next button
# (Ahmed's) acts on nothing in `confirm_group`, so that step has nothing to settle.
SCREEN_OF = {
    "share_button": "post",
    "share_dialog": "dialog", "search_field": "dialog", "first_result": "dialog",
    "chip": "dialog", "next_button": "dialog",
    "caption_box": "composer", "post_button": "composer",
}
STEP_TARGETS = {
    "open_page": (),                                  # navigates only: it clicks nothing
    "open_post": ("share_button",),
    "share_button": ("share_dialog",),
    "share_dialog": ("search_field",),
    "select_group": ("first_result",),
    "confirm_group": ("chip", "next_button"),
    "preview": ("caption_box",),
    "post_click": ("post_button",),
    "verify_result": ("post_button",),
}


def _map_os_error(e):
    """Copy 17: the OS-level failures that used to end the whole run with a traceback become reasons the machine
    already knows. A pyautogui call raises FailSafeException the moment the pointer is in a screen corner, and the
    clipboard refuses to open while another program holds it. Both are named here, so one of them costs a group at
    worst instead of the session."""
    if type(e).__name__ == "FailSafeException":
        return VisionStop("corner_stop")
    if type(e).__name__ == "EnvError":
        return guards.Refuse("env_" + (getattr(e, "why", "") or "unknown"))
    return e


class DriverError(Exception):
    def __init__(self, why):
        super().__init__(why)
        self.why = why


class Driver:
    def __init__(self, root, cfg, mode, order=None, vision=None, screen=None, mouse=None, browser=None,
                 store=None, log=None, run_id="", rng=None, sleep=time.sleep, clock=time.time):
        self.root = root
        self.cfg = cfg
        self.mode = mode
        self.order = order
        self.vision = vision
        self.screen = screen or capture
        self.mouse = mouse or winmouse
        self.browser = browser
        self.store = store
        self.run_id = run_id
        self.rng = rng or random.Random()
        self.sleep = sleep
        self.clock = clock
        self.events = []
        self._log = log
        self.cal = None
        self.shots = 0
        self.group = None
        self.dry_groups_done = 0
        self.vision_calls = 0
        self.stop_flag = False

    # ---------------------------------------------------------------- logging
    def log(self, step, note="", **kw):
        row = {"ts": round(self.clock(), 3), "run": self.run_id, "mode": self.mode, "step": step, "note": note}
        row.update(kw)
        row = {"ts": row["ts"], "run": row["run"], "mode": row["mode"], "step": row["step"], "note": row["note"],
               **{k: v for k, v in kw.items()}}
        self.events.append(row)
        if self._log:
            self._log(row)
        return row

    def _say_once(self, step, note):
        """One log line per run for a control that is not calibrated, so a missing control does not fill the log
        with the same line for every group."""
        seen = getattr(self, "_said", None)
        if seen is None:
            seen = self._said = set()
        if (step, note) in seen:
            return None
        seen.add((step, note))
        return self.log(step, note)

    def shot(self, group=None, tag=""):
        """A screenshot after every step, kept for review (Rio's evidence bar, req 9)."""
        try:
            img = self.screen.grab()
        except Exception:
            return None
        name = "%s-%02d-%s-%s.jpg" % (time.strftime("%H%M%S"), self.shots, (group or {}).get("group_id", "g"), tag or "shot")
        self.shots += 1
        d = os.path.join(self.root, "dryrun_shots" if self.mode != "live" else "logs/shots", time.strftime("%Y-%m-%d"))
        return capture.save(img, os.path.join(d, name))

    def alert(self, msg):
        self.log("alert", msg)
        return msg

    # ---------------------------------------------------------------- inputs
    def checkpoint(self, state):
        """One file for all groups, so a crash can be resumed by the next run (req 147)."""
        from .machine import save_checkpoint, load_checkpoint
        path = os.path.join(self.root, "logs", "checkpoints.json")
        allcp = load_checkpoint(path) or {}
        allcp[str(state.get("group") or "")] = state
        save_checkpoint(path, allcp)

    def clear_checkpoint(self, gid):
        from .machine import save_checkpoint, load_checkpoint
        path = os.path.join(self.root, "logs", "checkpoints.json")
        allcp = load_checkpoint(path) or {}
        if str(gid) in allcp:
            del allcp[str(gid)]
            save_checkpoint(path, allcp)

    def stability_items(self, step=""):
        """The calibrated controls of the screen `step` acts on (copy 16): the screen of the control the step uses, and
        nothing from the other two. A step that acts on nothing (a UI with no chip and no Next) has nothing to settle.
        A step this table does not know falls back to every calibrated control, the stricter check, so a new step can
        never be sampled loosely by accident."""
        targets = STEP_TARGETS.get(step) if step else None
        items = (self._calibration().get("items") or {})
        if targets is None:
            return tuple(n for n in sorted(items) if self._item_box(n) is not None)
        present = [t for t in targets if self._item_box(t) is not None]
        if not present:
            return ()                     # the step acts on nothing here: no chip, no Next, nothing to settle
        screens = {SCREEN_OF[t] for t in present if t in SCREEN_OF}
        return tuple(n for n in sorted(items) if SCREEN_OF.get(n) in screens)

    def _work_signature(self, img, names=None):
        """Only the given control regions, so a playing video elsewhere cannot count as change (req 155-157)."""
        cal = self._calibration()
        parts = []
        for name in (sorted(cal["items"]) if names is None else names):
            box = (cal["items"].get(name) or {}).get("box")
            if box and anchors.box_ok(box, img.size):
                parts.append(imagelogic.signature(img.crop(tuple(box))))
        if not parts:
            raise guards.Refuse("calibration_empty")
        return b"|".join(parts)

    def wait_loaded(self, step=""):
        """True when the controls of the screen `step` acts on stop changing. False means that screen never settled;
        the caller stops the group. `step` decides which controls are compared: see SCREEN_OF and STEP_TARGETS. A step
        that acts on nothing (`open_page` navigates; `confirm_group` on a UI with no chip and no Next) returns True."""
        names = self.stability_items(step)
        if not names:
            return True
        prev = None
        for _ in range(3):
            try:
                sig = self._work_signature(self.screen.grab(), names)
            except anchors.AnchorError as e:
                raise guards.Refuse(e.why)
            if prev is not None and imagelogic.sig_close(prev, sig):
                return True
            prev = sig
            self.sleep(1.2)
        return False

    def close_popup(self):
        """Whitelist of one action: press Esc. Never click an unknown close control (req 100)."""
        if hasattr(self.mouse, "key"):
            self.mouse.key("esc")
        self.log("popup", "esc")

    def sleep_between(self, lo, hi):
        self.sleep(self.rng.uniform(lo, hi))

    # ---------------------------------------------------------------- one step
    def do(self, step, group):
        if self.mouse.in_corner() if hasattr(self.mouse, "in_corner") else False:
            raise VisionStop("corner_stop")
        gid = group.get("group_id")
        fn = getattr(self, "_step_" + step, None)
        if fn is None:
            raise DriverError("unknown_step:" + step)
        self.group = group
        try:
            out = fn(group) or {}
        except (guards.Refuse, VisionStop):
            raise
        except Exception as e:
            raise _map_os_error(e)
        out.setdefault("result", "posted" if step == "verify_result" and self.mode == "live" else "")
        return out

    def _calibration(self):
        if self.cal is None:
            self.cal = anchors.load(os.path.join(self.root, "calibration.json"))
        return self.cal

    def _item_box(self, name):
        """The calibrated box of one control, or None when that control is not in this calibration."""
        try:
            box = ((self._calibration()["items"].get(name) or {}).get("box"))
        except (KeyError, TypeError):
            return None
        if not box or len(box) != 4:
            return None
        return tuple(box)

    def _click_item(self, name, group, why="click"):
        """Anchor check, then a click on a random point inside the calibrated box. Returns the point.
        A content control (the group row) is checked by shape: its pixels are a different group's every run.
        Copy 19: the check gets one more look before it refuses, and a refusal names the control.
        Copy 24: a control drawn over playing video is checked by its bright glyph when the exact signature no longer
        matches, because the video behind it moves while the control does not."""
        cal = self._calibration()
        img = self.screen.grab()
        size = img.size
        ok, reason = anchors.geometry_ok(cal, size, self.screen.window_rect("facebook") if hasattr(self.screen, "window_rect") else None)
        if not ok:
            raise guards.Refuse(reason)
        try:
            if name in anchors.CONTENT:
                box = anchors.verify_shape(cal, name, img)
            elif name in VIDEO_CONTROLS:
                box, how, score = anchors.verify_glyph(cal, name, img)
                self.log("anchor_glyph", name, group=gid_of(group), how=how, **score)
            else:
                box = anchors.verify(cal, name, img)
        except anchors.AnchorError as e:
            if not e.why.startswith("anchor_mismatch"):
                raise _refuse_from_anchor(e)
            box = self._anchor_retry(cal, name, group, e.why)
        return self._click_box(box, name, group, why)

    def _anchor_retry(self, cal, name, group, why):
        """Copy 19, widened in copy 24: up to three looks before refusing, each with a pointer wake for a control that
        lives over playing video, and the numbers of every look in the log.

        Copy 19 gave one extra look. Ahmed's copy 23 log shows it losing twice on one post while the same box passed
        in between, so the control was where it was calibrated and the pixels inside it had moved. Every look still
        has to pass the same check before anything is clicked: nothing here is loosened, and a control that is not
        provably there is not clicked. The score line says how far off each look was, so the next log distinguishes a
        control that was not drawn from a picture that moved."""
        box = (cal.get("items") or {}).get(name, {}).get("box")
        last = None
        for attempt in (1, 2, 3):
            self.log("anchor_retry", name, group=gid_of(group), why=why, attempt=attempt)
            if attempt == 1:
                self.sleep_between(0.8, 1.4)
            else:
                self.sleep_between(1.2, 2.0)
            if box and hasattr(self.mouse, "wake_pointer"):
                try:
                    self.mouse.wake_pointer(tuple(box), self.rng, self.sleep)
                except Exception:
                    pass                               # a wake that fails leaves the retry exactly as it was
            elif name in VIDEO_CONTROLS and box and hasattr(self.mouse, "hover_box"):
                try:
                    self.mouse.hover_box(tuple(box), self.rng, self.sleep)
                except Exception:
                    pass
                self.sleep_between(0.5, 0.9)
            img = self.screen.grab()
            try:
                if name in anchors.CONTENT:
                    return anchors.verify_shape(cal, name, img)
                if name in VIDEO_CONTROLS:
                    b, how, score = anchors.verify_glyph(cal, name, img)
                    self.log("anchor_score", name, group=gid_of(group), attempt=attempt, how=how, **score)
                    return b
                return anchors.verify(cal, name, img)
            except anchors.AnchorError as e:
                last = e
                if name in VIDEO_CONTROLS:
                    self.log("anchor_score", name, group=gid_of(group), attempt=attempt, how="refused",
                             **anchors.glyph_score(cal, name, img))
                continue
        # Copy 19: the screen that refused, kept next to the group. A control that is dimmed or hidden over
        # playing video is visible in this picture, which is the difference between "the anchor moved" and "the
        # control was not drawn when it was looked at".
        shot = self.shot(group, "anchor_refused")
        self.log("anchor_refused", name, group=gid_of(group), why=getattr(last, "why", why), shot=shot)
        raise _refuse_from_anchor(last or anchors.AnchorError(why))

    def _click_box(self, box, control, group, why="click"):
        """A click on a random point inside a box that was already verified, either calibrated or derived from the
        calibrated row pitch and shape-checked. One place, so a derived row is clicked exactly like a calibrated one."""
        if not box or len(box) != 4:
            raise guards.Refuse("target_region_unknown")
        img = self.screen.grab()
        if capture.is_blank(img, tuple(box)):
            raise guards.Refuse("blank_region")
        pt = self.mouse.click_box(tuple(box), self.rng, self.sleep)
        self.log(why, control, group=gid_of(group), x=pt[0], y=pt[1], box=list(box))
        self.sleep_between(0.4, 1.1)
        return pt

    # ---------------------------------------------------------------- steps
    def post_url(self, page):
        """Req 91: the post this page shares, from config.json `post_urls`. A page without a usable one refuses with a
        named reason (`post_url_missing:<page>` and friends) instead of opening anything."""
        try:
            return posturl.for_page(self.cfg, page)
        except posturl.PostUrlError as e:
            raise guards.Refuse(e.why)

    def _step_open_page(self, group):
        """Req 91: every group starts on the page's own POST, opened from config.json, never on the group page.
        `main` refuses a session up front when a page's post URL is missing, so this is the second line of defence."""
        page = (group.get("page") or "").strip()
        url = self.post_url(page)
        if self.browser and hasattr(self.browser, "open_url"):
            self.browser.open_url(url)
        self.log("open_page", url, group=gid_of(group), page=page)
        self.sleep_between(2.0, 4.0)
        return {}

    def expected_post_kind(self, group):
        return ((self.cfg.get("post_kind") or {}).get((group.get("page") or "").strip()) or "").strip().lower()

    @staticmethod
    def normalize_kind(text):
        t = (text or "").lower()
        if "reel" in t or "video" in t:
            return "reel"
        if "normal" in t or "photo" in t or "image" in t:
            return "normal"
        return ""

    def _step_open_post(self, group):
        """Read-only first: what kind of post is on screen? Recorded as evidence, then compared with the kind configured
        for this page and the kind this calibration was made for. A mismatch refuses the group before any click.
        This runs on the post `_step_open_page` just opened for this group's page, never on a group page."""
        page = (group.get("page") or "").strip()
        self.log("post_page", self.post_url(page), group=gid_of(group), page=page)
        try:
            img = self.screen.grab()
            kind = self._read_kind(img)
        except (guards.Refuse, VisionStop) as e:
            self._kind_unreadable(group, getattr(e, "why", type(e).__name__))
        except Exception as e:
            self._kind_unreadable(group, type(e).__name__)
        self.log("post_kind", kind[:40], group=gid_of(group))
        seen, want = self.normalize_kind(kind), self.expected_post_kind(group)
        if not seen:
            self._kind_unreadable(group, "unparsed")                   # an answer we cannot read proves nothing
        if want and seen != want:
            raise guards.Refuse("post_kind_mismatch:%s!=%s" % (seen, want))       # never share the wrong kind of post
        cal_kind = (self._calibration().get("post_kind") or "").strip().lower()
        if want and cal_kind and cal_kind != want:
            raise guards.Refuse("calibration_kind_mismatch:%s!=%s" % (cal_kind, want))
        self._click_item("share_button", group, "open_post")
        return {}

    KIND_QUESTION = ("Which kind of post is on this screen? Answer with one word only: reel, video or normal.")

    def _read_kind(self, img):
        """Copy 17: the kind is a question, not a control search. It goes through `Vision.classify`, a text-only call,
        because the control protocol demands an x/y and a `match` flag that a classification has neither of, and the
        model's `match: false` there used to surface as a VisionStop that the step then swallowed. Nothing in this path
        can answer `anchor_mismatch` any more."""
        return self.vision.classify(img, self.KIND_QUESTION)

    def _kind_unreadable(self, group, why):
        """Copy 17: the post kind could not be read, so the group stops with `post_kind_unknown:<why>` and nothing is
        clicked. Fail closed: a run that cannot tell what it is looking at must not share it. The log names the read
        that failed instead of `unknown:VisionStop`."""
        self.log("post_kind", "unreadable:" + why, group=gid_of(group))
        raise guards.Refuse("post_kind_unknown:" + why)

    def _step_share_button(self, group):
        self._click_item("share_dialog", group, "share_button")
        return {}

    def _step_share_dialog(self, group):
        self._click_item("search_field", group, "share_dialog")
        return {}

    ROW_QUESTION = ROW_QUESTION          # copy 19: one definition, in `screens`, shared with the 20-screen table
    CHIP_QUESTION = CHIP_QUESTION
    MAX_ROWS = 3                  # copy 19: visible rows read per group, against the per-session vision budget

    def row_boxes(self, cal, img):
        """The visible group rows, top to bottom. Row 1 is the calibrated `first_result`. The pitch comes from the
        optional `second_result` box, so nothing is guessed: without it there is exactly one row, which is exactly the
        pre-copy-19 behaviour."""
        first = self._item_box("first_result")
        if not first:
            return []
        boxes = [tuple(first)]
        height = int(first[3]) - int(first[1])
        second = self._item_box("second_result")
        if not second:
            # Copy 19: no measured pitch, no derived rows. The gap between two rows is not the row's height, and a
            # guessed pitch would read a box that sits between two rows: it could never match, and the run would say
            # "not in the list" while the plan was one row down. Row 1 only, exactly as before.
            self.log("row_pitch", "not calibrated, one row is read", source="not_calibrated")
            return boxes
        pitch, source = int(second[1]) - int(first[1]), "second_result"
        if pitch < max(8, height // 2) or pitch > 4 * height:
            self.log("row_pitch", "not used (pitch %d for a row height of %d)" % (pitch, height), source=source)
            return boxes
        self.log("row_pitch", "row pitch %d" % pitch, source=source)
        y = int(first[1])
        for _ in range(self.MAX_ROWS - 1):
            y += pitch
            box = (int(first[0]), y, int(first[2]), y + height)
            if box[3] > img.size[1]:
                break
            boxes.append(box)
        return boxes

    def _row_signature(self):
        """The pixel signature of row 1, for the before/after comparison around the search (copy 24). No vision.
        Evidence only: a calibration that cannot be read here is refused by the gate that follows, not by this read."""
        try:
            box = self._item_box("first_result")
        except anchors.AnchorError:
            return None
        if not box:
            return None
        return imagelogic.signature(imagelogic.crop_work(self.screen.grab(), tuple(box)))

    def _wait_for_rows(self, before, group, attempt):
        """Copy 24: give the server-side filter a moment to replace the list, and record whether row 1 changed.
        Cheap: pixel signatures, no vision. A list that does not change is a search the page never acted on."""
        changed = False
        for _ in range(4):
            self.sleep_between(0.7, 1.1)
            now = self._row_signature()
            if before is None or now is None or not imagelogic.sig_close(before, now):
                changed = True
                break
        self.log("search_rows", "row 1 before and after the search", group=gid_of(group), attempt=attempt,
                 changed=changed)
        return changed

    def _type_group_name(self, group, name):
        """Copy 24: type the planned name over whatever the field holds, and record whether the page acted on it.

        Copy 23 typed and trusted: one paste, one fixed sleep, then the rows were read. Ahmed's log shows the list
        still unfiltered 4 to 6 seconds later, so the paste landed nowhere and the run read the default list and
        reported `target_not_in_list` about a search that never happened. The paste reports success the moment Ctrl+V
        is sent, so that was silent.

        What is fixed here is the paste itself (`winmouse.paste_text`: select all, paste, paste again, and hold the
        clipboard until the page has had time to read it) and what is recorded here is whether the list changed. A
        list that never changed is not turned into a new refusal: the row guard below still fails closed, and
        `search_rows changed=false` stops the old reason from being misread as "the group is not in that list"."""
        before = self._row_signature()
        if hasattr(self.mouse, "key"):
            self.mouse.key("ctrl+a")            # replace what is there, never append a second name to it
        self.mouse.type_text(name)
        self.log("search_typed", "group name typed", group=gid_of(group), want=name, chars=len(name))
        return self._wait_for_rows(before, group, 1)

    def _step_select_group(self, group):
        """Req 152 (copy 10), copy 19: the group ROW decides which group is opened, never the search field.
        Every visible row is read twice, and the row that BOTH reads call the planned name is the row that is clicked.
        Facebook's search ranks other groups first for a long name, so the first row alone could never match; a list
        where no visible row matches stops the group as `target_not_in_list`, and nothing is clicked.

        Copy 24: whether the page actually acted on the typed name is recorded before the rows are read, so an
        unfiltered list can no longer be read as if it were the search result."""
        name = group.get("name") or ""
        self.log("type", "group_name", group=gid_of(group), chars=len(name))
        self._type_group_name(group, name)
        cal = self._calibration()
        img = self.screen.grab()
        ok, reason = anchors.geometry_ok(cal, img.size, self.screen.window_rect("facebook") if hasattr(self.screen, "window_rect") else None)
        if not ok:
            raise guards.Refuse(reason)
        boxes = self.row_boxes(cal, img)
        if not boxes:
            raise guards.Refuse("target_region_unknown")
        if boxes[0][2] - boxes[0][0] < 8:
            raise guards.Refuse("row_region_unknown")        # a degenerate row box keeps the reason the row read gives
        try:
            anchors.verify_shape(cal, "first_result", img)          # req 152: no row, no click, before any read
        except anchors.AnchorError as e:
            raise _refuse_from_anchor(e)
        ink, span, levels = imagelogic.row_shape(img.crop(tuple(boxes[0])))
        self.log("row_shape", "first_result", group=gid_of(group), ink=round(ink, 3), span=round(span, 2), levels=levels)
        self.log("rows", "visible rows for this group", group=gid_of(group), count=len(boxes))
        for i, box in enumerate(boxes):
            if i and not imagelogic.row_ok(img, box)[0]:
                break                                        # the list ends above this derived row
            a = self._read_text(img, box, self.ROW_QUESTION, reason="row_region_unknown")
            b = None
            if i == 0 or guards.norm(a) == guards.norm(name):
                self.sleep_between(0.4, 1.0)                 # row 1 always gets two reads, as it always did
                b = self._read_text(self.screen.grab(), box, self.ROW_QUESTION, reason="row_region_unknown")
            if b is None:
                self.log("row_read", "row %d of %d, one read" % (i + 1, len(boxes)), group=gid_of(group),
                         want=name, read_a=a[:60])
                continue
            self.log("row_check", "two reads of row %d of %d" % (i + 1, len(boxes)), group=gid_of(group),
                     want=name, read_a=a[:60], read_b=b[:60])
            if guards.row_matches(a, b, name):
                shot = self.shot(group, "row_click")      # the row that is about to be clicked, before the click
                self.log("row_click", "row %d of %d is the plan" % (i + 1, len(boxes)), group=gid_of(group),
                         want=name, shot=shot)
                self._click_box(box, "first_result", group, "select_group")
                return {}
            if (guards.norm(a) != guards.norm(b)
                    and not (guards.shares_something(a, name) or guards.shares_something(b, name))):
                raise guards.Refuse("target_unreadable")     # two different answers, neither near the plan: not a row
        raise guards.Refuse("target_mismatch" if len(boxes) == 1 else "target_not_in_list")

    def _step_confirm_group(self, group):
        """Req 152: the target was already confirmed on the group row, before the click, by `_step_select_group`.
        A calibrated chip is an extra, independent guard where the UI shows one. Without a chip the run records
        `chip not_calibrated` once and moves on: the row check is what stops a wrong target, never the search box.
        `name_matches` is True only when a chip was actually read and matched. With no chip it is None, because nothing
        on this screen confirmed the name: the row already did, before the click."""
        want = group.get("name") or ""
        cal = self._calibration()
        out = {"name_matches": None, "row_checked": True, "chip_checked": False}
        box = self._item_box("chip")
        if box is None:
            self._say_once("chip", "not_calibrated")
        else:
            a = self._read_text(self.screen.grab(), box, self.CHIP_QUESTION)
            b = self._read_text(self.screen.grab(), box, self.CHIP_QUESTION)
            guards.chip_guard(a, "", want, b)
            self.log("confirm_group", want, group=gid_of(group), chip=a)
            out.update(chip_checked=True, name_matches=True, chip=a)
        if "next_button" in cal["items"]:
            self._click_item("next_button", group, "next")      # target verified, now go to the composer
        else:
            self._say_once("next_button", "not_calibrated")
        return out

    def caption_for(self, group):
        """The caption of THIS group's page, and nothing else. A page without a caption stops the group:
        falling back to another page's caption would publish the wrong brand's text."""
        page = (group.get("page") or "").strip()
        if not page:
            raise guards.Refuse("group_page_unknown")
        caps = self.cfg.get("captions") if isinstance(self.cfg, dict) else None
        if not isinstance(caps, dict) or not caps:
            raise guards.Refuse("no_captions_configured")
        v = caps.get(page)
        if isinstance(v, list):
            raise guards.Refuse("caption_must_be_a_string:" + page)      # a list is a config error, not "take the first"
        text = v.strip() if isinstance(v, str) else ""
        if not text:
            raise guards.Refuse("caption_missing:" + page)
        if self.mode == "live" and ("TELEGRAM_LINK_HERE" in text or "<" in text):
            raise guards.Refuse("caption_placeholder")
        return text

    def _step_preview(self, group):
        text = self.caption_for(group)          # refused before the click, never after
        self._click_item("caption_box", group, "preview")
        if text and hasattr(self.mouse, "type_text"):
            self.mouse.type_text(text)
        shot = self.shot(group, "composer")           # the composer with the caption in it, per group
        self.log("preview", "caption_typed", group=gid_of(group), page=group.get("page"), chars=len(text), shot=shot)
        return {}

    def _step_post_click(self, group):
        """Req 20, 21, 151: dry never gets here (machine skips it); live needs the order and confidence."""
        if self.mode != "live":
            raise guards.Refuse("dry_no_post")
        if not self.order:
            raise guards.Refuse("no_order")
        cal = self._calibration()
        box = tuple(cal["items"]["post_button"]["box"])
        img = self.screen.grab()
        d = self._ask(img, "post_button", "the Post button")
        if not guards.post_click_allowed(d["confidence"], self.order):
            raise VisionStop("low_confidence")
        x, y = d["x"], d["y"]
        if not (box[0] <= x <= box[2] and box[1] <= y <= box[3]):
            raise guards.Refuse("post_outside_box")
        self.mouse.click_at(x, y, self.rng, self.sleep)
        self.log("post_click", "post", group=gid_of(group), x=x, y=y, conf=d["confidence"])
        return {}

    def _step_verify_result(self, group):
        if self.mode != "live":
            self.log("verify_result", "dry", group=gid_of(group))
            return {"result": "dry_ok"}
        self.sleep_between(3.0, 6.0)
        img = self.screen.grab()
        d = self._ask(img, "post_button", "the share result: a confirmation, a pending notice or a rejection")
        self.log("verify_result", d.get("element", ""), group=gid_of(group), conf=d["confidence"])
        low = (d.get("element") or "").lower()
        if any(w in low for w in ("pending", "review", "wait")):
            return {"result": "pending"}
        if any(w in low for w in ("reject", "not allowed", "can't", "cannot")):
            return {"result": "rejected"}
        return {"result": "posted" if d.get("match") else "uncertain"}

    # ---------------------------------------------------------------- vision
    def _ask(self, img, item, target):
        cal = self._calibration()
        anchor_box = tuple(cal["items"][item]["box"])
        anchor_img = img.crop(anchor_box)
        if self.vision is None:
            raise VisionStop("vision_missing")
        d = self.vision.ask(img, anchor_img, target, take_snapshot=self.screen.grab)
        self.vision_calls += 1
        try:
            if item in anchors.CONTENT:
                anchors.verify_shape(cal, item, img)
            else:
                anchors.verify(cal, item, img)
        except anchors.AnchorError as e:
            raise _refuse_from_anchor(e)
        return d

    def _read_text(self, img, box, what, reason="chip_region_unknown"):
        """A NAME read of one region, through the text transport (copy 19): a question, a short answer, no coordinates
        and no match flag. `ask` was the wrong tool: it tells the model to find a control named by the question, so
        "answer with the target string" was a natural answer, and Ahmed's copy 18 log shows the row read coming back as
        the question text itself with match true.

        The crop only, never the screen: the search field on the same screen holds the name being looked for.
        An answer that is empty, too long, the question echoed back, or shares no character with the planned name is
        not a read: one retake on a fresh grab, then the region is unreadable. Nothing is guessed."""
        if not box or box[2] - box[0] < 8:
            raise guards.Refuse(reason)
        for attempt in (1, 2):
            shot = img if attempt == 1 else self.screen.grab()
            answer = self.vision.classify(shot.crop(tuple(box)), what)
            self.vision_calls += 1
            if self._name_answer_ok(answer, what):
                return answer
            self.log("read_unusable", str(answer)[:40], attempt=attempt)
        raise guards.Refuse("target_unreadable" if reason == "row_region_unknown" else "chip_unreadable")

    @staticmethod
    def _name_answer_ok(answer, question):
        """Copy 19: is this answer a name, or the question coming back? A real name is short and is not a piece of the
        question. This is the copy 18 bug: the row read answered with the question text itself, and `ask` accepted it
        because the question was handed to it as a target."""
        a = (answer or "").strip()
        if not a or len(a) > 120:
            return False
        q = " ".join((question or "").lower().split())
        low = " ".join(a.lower().split())
        return not (low and q and (low in q or q in low))


def load_resume(root):
    """Saved per-group state from a crashed run, keyed by group id (req 147)."""
    from .machine import load_checkpoint
    d = load_checkpoint(os.path.join(root, "logs", "checkpoints.json")) or {}
    return d if isinstance(d, dict) else {}


def gid_of(group):
    return (group or {}).get("group_id")
