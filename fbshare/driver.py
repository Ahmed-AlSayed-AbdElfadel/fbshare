"""The real adapter layer: turns one step of machine.run_group into real screen work on the laptop.
Everything it touches is injected (`screen`, `mouse`, `vision`, `browser`), so the same class runs in tests with fakes.
Safety, in order: dry never clicks Post; a live Post needs a consumed signed order and confidence >= 0.7;
an anchor mismatch, a moved window, a blank screen, a login page or a restriction stops before any click."""
import os
import random
import time

from . import anchors, capture, guards, imagelogic, posturl, winmouse
from .vision import VisionStop


def _refuse_from_anchor(e):
    """One mapping from an anchor refusal to the reason the machine sees, so the click path and the read path
    cannot drift apart (req 102, 148, 152)."""
    if e.why.startswith("anchor_mismatch"):
        return guards.Refuse("anchor_mismatch")
    if e.why.startswith("row_not_rendered"):
        return guards.Refuse("row_not_rendered")
    return guards.Refuse(e.why)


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
        A content control (the group row) is checked by shape: its pixels are a different group's every run."""
        cal = self._calibration()
        img = self.screen.grab()
        size = img.size
        ok, reason = anchors.geometry_ok(cal, size, self.screen.window_rect("facebook") if hasattr(self.screen, "window_rect") else None)
        if not ok:
            raise guards.Refuse(reason)
        try:
            box = anchors.verify_shape(cal, name, img) if name in anchors.CONTENT else anchors.verify(cal, name, img)
        except anchors.AnchorError as e:
            raise _refuse_from_anchor(e)
        if capture.is_blank(img, tuple(box)):
            raise guards.Refuse("blank_region")
        pt = self.mouse.click_box(tuple(box), self.rng, self.sleep)
        self.log(why, name, group=gid_of(group), x=pt[0], y=pt[1], box=list(box))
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

    ROW_QUESTION = ("Read the group name in the FIRST row of the group list, the row this program is about to click. "
                    "Put only that name, exactly as written. Do not read the search field.")

    def _step_select_group(self, group):
        """Req 152 (copy 10): the group ROW decides which group is opened, never the text typed in the search field.
        Two independent reads of the row, from two fresh screenshots, must both equal the planned group name, and
        only then is the row clicked. An unreadable or different row stops the group before any click."""
        name = group.get("name") or ""
        self.mouse.type_text(name)
        self.log("type", "group_name", group=gid_of(group))
        self.sleep_between(1.5, 2.5)
        box = self._item_box("first_result")
        if box is None:
            raise guards.Refuse("target_region_unknown")
        if box[2] - box[0] < 8:
            raise guards.Refuse("row_region_unknown")        # a degenerate row box keeps the reason the row read gives
        cal = self._calibration()
        img = self.screen.grab()
        try:
            anchors.verify_shape(cal, "first_result", img)          # req 152: no row, no click, before any vision call
        except anchors.AnchorError as e:
            raise _refuse_from_anchor(e)
        ink, span, levels = imagelogic.row_shape(img.crop(tuple(box)))
        self.log("row_shape", "first_result", group=gid_of(group), ink=round(ink, 3), span=round(span, 2), levels=levels)
        a = self._read_text(img, box, self.ROW_QUESTION, reason="row_region_unknown")
        self.sleep_between(0.4, 1.0)
        b = self._read_text(self.screen.grab(), box, self.ROW_QUESTION, reason="row_region_unknown")
        self.log("row_check", "two reads of the first row", group=gid_of(group), want=name, read_a=a[:60], read_b=b[:60])
        guards.row_guard(a, b, name)
        shot = self.shot(group, "row_click")          # the row that is about to be clicked, before the click
        self.log("row_click", "the row that is about to be clicked", group=gid_of(group), want=name, shot=shot)
        self._click_item("first_result", group, "select_group")
        return {}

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
            a = self._read_text(self.screen.grab(), box, "the selected group chip")
            b = self._read_text(self.screen.grab(), box, "the selected group chip")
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

    def _read_text(self, img, box, what, reason="chip_region_unknown", full_screen=False, require_match=True):
        """A text read of one region. Uses vision with a text target; a low confidence stops the group (req 152).
        `reason` names the region that was missing: a row read never reports itself as a chip read.

        Copy 15: `img` is the whole screen, but the model gets the CROP only unless `full_screen` is asked for. The row
        and the chip decide a group name, and the search field on the same screen holds that name, so a read that can
        see the field can answer with the query instead of the row. The prompt instruction stays as the second line of
        defence, not the only one. A retake re-crops, so a retry cannot widen the view."""
        if not box or box[2] - box[0] < 8:
            raise guards.Refuse(reason)
        crop = img.crop(box)
        take = self.screen.grab if full_screen else (lambda: self.screen.grab().crop(box))
        d = self.vision.ask(img if full_screen else crop, crop, what, take_snapshot=take, require_match=require_match)
        self.vision_calls += 1
        return d.get("element") or ""


def load_resume(root):
    """Saved per-group state from a crashed run, keyed by group id (req 147)."""
    from .machine import load_checkpoint
    d = load_checkpoint(os.path.join(root, "logs", "checkpoints.json")) or {}
    return d if isinstance(d, dict) else {}


def gid_of(group):
    return (group or {}).get("group_id")
