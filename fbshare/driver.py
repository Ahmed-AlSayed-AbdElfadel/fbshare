"""The real adapter layer: turns one step of machine.run_group into real screen work on the laptop.
Everything it touches is injected (`screen`, `mouse`, `vision`, `browser`), so the same class runs in tests with fakes.
Safety, in order: dry never clicks Post; a live Post needs a consumed signed order and confidence >= 0.7;
an anchor mismatch, a moved window, a blank screen, a login page or a restriction stops before any click."""
import os
import random
import time

from . import anchors, capture, guards, imagelogic, winmouse
from .vision import VisionStop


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
        from .machine import save_checkpoint
        save_checkpoint(os.path.join(self.root, "logs", "checkpoint-%s.json" % self.run_id), state)

    def wait_loaded(self):
        """Wait for the window to stop changing: two grabs 1-2 s apart with the same work-area signature (req 155-157)."""
        prev = None
        for _ in range(3):
            img = self.screen.grab()
            sig = imagelogic.signature(img.crop((0, 0, img.size[0], img.size[1])))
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
        out = fn(group) or {}
        out.setdefault("result", "posted" if step == "verify_result" and self.mode == "live" else "")
        return out

    def _calibration(self):
        if self.cal is None:
            self.cal = anchors.load(os.path.join(self.root, "calibration.json"))
        return self.cal

    def _click_item(self, name, group, why="click"):
        """Anchor check, then a click on a random point inside the calibrated box. Returns the point."""
        cal = self._calibration()
        img = self.screen.grab()
        size = img.size
        ok, reason = anchors.geometry_ok(cal, size, self.screen.window_rect("facebook") if hasattr(self.screen, "window_rect") else None)
        if not ok:
            raise guards.Refuse(reason)
        try:
            box = anchors.verify(cal, name, img)
        except anchors.AnchorError as e:
            raise guards.Refuse("anchor_mismatch" if e.why.startswith("anchor_mismatch") else e.why)
        if capture.is_blank(img, tuple(box)):
            raise guards.Refuse("blank_region")
        pt = self.mouse.click_box(tuple(box), self.rng, self.sleep)
        self.log(why, name, group=gid_of(group), x=pt[0], y=pt[1], box=list(box))
        self.sleep_between(0.4, 1.1)
        return pt

    # ---------------------------------------------------------------- steps
    def _step_open_page(self, group):
        url = group.get("url") or ""
        if self.browser and hasattr(self.browser, "open_url"):
            self.browser.open_url(url)
        self.log("open_page", url, group=gid_of(group))
        self.sleep_between(2.0, 4.0)
        return {}

    def _step_open_post(self, group):
        """Read-only first: what kind of post is on screen? Recorded as evidence (reel vs normal), never used to
        change a click, because which kind My Bag publishes is Ahmed's/Rio's call, not a guess of mine."""
        try:
            img = self.screen.grab()
            kind = self._read_text(img, (0, 0, max(8, img.size[0] // 3), max(8, img.size[1] // 3)),
                                   "Is this a reel/video post or a normal photo post? Answer: reel, video or normal.")
            self.log("post_kind", kind[:40], group=gid_of(group))
        except Exception as e:
            self.log("post_kind", "unknown:" + type(e).__name__, group=gid_of(group))
        self._click_item("share_button", group, "open_post")
        return {}

    def _step_share_button(self, group):
        self._click_item("share_dialog", group, "share_button")
        return {}

    def _step_share_dialog(self, group):
        self._click_item("search_field", group, "share_dialog")
        return {}

    def _step_select_group(self, group):
        name = group.get("name") or ""
        self.mouse.type_text(name)
        self.log("type", "group_name", group=gid_of(group))
        self.sleep_between(1.5, 2.5)
        self._click_item("first_result", group, "select_group")
        return {}

    def _step_confirm_group(self, group):
        """Req 152: the chip, not the search box, decides. Two separate reads of the chip must both equal the target."""
        want = group.get("name") or ""
        cal = self._calibration()
        img = self.screen.grab()
        chip_box = tuple((cal["items"].get("chip") or {}).get("box") or (0, 0, 0, 0))
        a = self._read_text(img, chip_box, "the selected group chip")
        img2 = self.screen.grab()
        b = self._read_text(img2, chip_box, "the selected group chip")
        guards.chip_guard(a, (group.get("name") or ""), want, b)
        self.log("confirm_group", want, group=gid_of(group), chip=a)
        if "next_button" in cal["items"]:
            self._click_item("next_button", group, "next")      # chip verified, now go to the preview screen
        else:
            self.log("next", "not_calibrated_skipped", group=gid_of(group))
        return {"name_matches": True}

    def _step_preview(self, group):
        self._click_item("caption_box", group, "preview")
        cap = self.cfg.get("captions") if isinstance(self.cfg, dict) else None
        text = ""
        if isinstance(cap, dict):
            v = cap.get("mybag") or cap.get("post")
            text = v[0] if isinstance(v, list) and v else (v if isinstance(v, str) else "")
        if self.mode == "live" and (not text or "TELEGRAM_LINK_HERE" in text):
            raise guards.Refuse("caption_placeholder")
        if text and hasattr(self.mouse, "type_text"):
            self.mouse.type_text(text)
        self.log("preview", "caption_typed", group=gid_of(group), chars=len(text))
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
            anchors.verify(cal, item, img)
        except anchors.AnchorError as e:
            raise guards.Refuse(e.why)
        return d

    def _read_text(self, img, box, what):
        """A text read of one region. Uses vision with a text target; a low confidence stops the group (req 152)."""
        if not box or box[2] - box[0] < 8:
            raise guards.Refuse("chip_region_unknown")
        crop = img.crop(box)
        d = self.vision.ask(img, crop, what, take_snapshot=self.screen.grab)
        self.vision_calls += 1
        return d.get("element") or ""


def gid_of(group):
    return (group or {}).get("group_id")
