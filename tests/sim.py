"""Facebook simulator: a tiny world with screens, groups, admin behaviour and injectable faults.
It tests the program's LOGIC and SAFETY. It does not prove real Facebook clicks work."""
import random
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fbshare.config import Settings
from fbshare.db import DB, norm_name
from fbshare.monitor import Monitor
from fbshare.driver import Driver
from fbshare.calibration import Calibration


class Clock:
    def __init__(self, t=1_780_000_000.0):
        self.t = t
    def now(self):
        return self.t
    def sleep(self, s):
        self.t += s


class CrashNow(BaseException):
    pass


# calibrated boxes in the simulated 1200x900 window: name -> (dx, dy, w, h). Spaced so a click can only hit one box.
SIM_BOXES = {"share": (300, 100, 90, 30), "menu_group": (300, 200, 90, 30), "search": (300, 300, 90, 30),
             "result1": (300, 400, 90, 30), "next": (300, 500, 90, 30), "caption": (300, 600, 90, 30), "post": (300, 700, 90, 30)}
# the screen each box is expected to sit on (the simulator's "pixels" say OK only on that screen)
SIM_EXPECT = {"share": "post", "menu_group": "menu", "search": "picker", "result1": "results",
              "next": "picked", "caption": "preview", "post": "preview"}


def sim_calibration(with_menu=True, with_next=True):
    pts = {}
    for n, b in SIM_BOXES.items():
        if (n == "menu_group" and not with_menu) or (n == "next" and not with_next):
            continue
        pts[n] = {"box": list(b), "sig": [100] * 16, "check": n != "result1"}
    return Calibration({"version": 1, "zoom": 100, "window": {"w": 1200, "h": 900}, "points": pts})


class World:
    def __init__(self, names):
        self.all_names = list(names)
        self.screen = "post"
        self.typed = ""
        self.results = []
        self.chosen = None
        self.page_state = "normal"
        self.post_deleted = False
        self.post_open = True
        self.outcome = {}              # group name -> posted | pending | declined
        self.default_outcome = "posted"
        self.vision_picks_first = False
        self.layout_shift = False      # every box looks different from calibration (something moved)
        self.locked_polls = 0
        self.rect = (0, 0, 1200, 900)
        self.move_rect_after_n_calls = None
        self.rect_calls = 0
        self.post_clicks = 0
        self.crash_on_post_click = False
        self.vision_down = False
        self.posted_log = []
        self.rules_for = set()
        self.last_target = None
        self.move_on_vision_call = None
        self.chrome_inactive = False
        self.focus = None
        self.identity = None          # who the browser acts as (None = not simulated)
        self.can_switch = True
        self.switch_to = None
        self.has_menu = False         # does Share open a menu first?
        self.has_next = True          # is there a التالي step?
        self.next_enabled = True
        self.truncate_len = None      # names shown cut to N chars + "..." in the strip/preview
        self.steps = []               # every fixed-box click, in order
        self.share_box = SIM_BOXES["share"]   # where the REAL Share button is (window-relative); move it to simulate a shifted page
        self.like_box = None          # a neighbouring Like button (clicking it is the new risk)
        self.share_vision = "ok"      # ok | notfound | lowconf | nosize | label | far | like | list of such, consumed one per call
        self.share_label = "مشاركة"
        self.likes = 0
        self.overlay = None           # dict(kind, label, close=(x,y,w,h) window-relative, bbox=(x1,y1,x2,y2) window-relative): covers the screen until its close box is clicked
        self.overlay_respawn = 0      # how many times it comes straight back after being closed
        self.dismiss_clicks = 0
        self.shift_until = 0          # sim-clock time until which everything "looks different" (a self-dismissing toast)
        self.overlay_calls = 0
        self.chrome_absent = False      # no Chrome window at all until one is launched (cold start)
        self.chrome_off_primary = False # the window sits on a second monitor
        self.launch_outcome = "launched"# what launch_chrome returns when a launch is needed: launched | failed
        self.launch_appears_after = 1   # window_rect polls until the launched window shows up
        self.launch_appear_polls = 0
        self.foreground_app = None      # e.g. "whatsapp.root.exe#123": who holds the foreground for the pause text
        self.chrome_rect_override = None  # a fixed window rect (e.g. straddling the primary edge)


def box_at(w, x, y):
    ox, oy = x - w.rect[0], y - w.rect[1]
    if w.like_box:
        lx, ly, lw, lh = w.like_box
        if lx <= ox <= lx + lw and ly <= oy <= ly + lh:
            return "like"
    if w.overlay:
        cx, cy, cw, ch = w.overlay["close"]
        if cx <= ox <= cx + cw and cy <= oy <= cy + ch:
            return "close"
    boxes = dict(SIM_BOXES, share=w.share_box)
    for n, (bx, by, bw, bh) in boxes.items():
        if bx <= ox <= bx + bw and by <= oy <= by + bh:
            return n
    return None


class SimBackend:
    def __init__(self, w: World, clock: Clock):
        self.w, self.clock = w, clock
        self.typed_texts = []
        self.moves = 0
        self.scrolls = 0
        self.keys = []
        self.navigations = 0
        self.step_shots = []

    def is_locked(self):
        if self.w.locked_polls > 0:
            self.w.locked_polls -= 1
            return True
        return False

    def screenshot(self):
        self.shot_rect = self.w.rect
        return (b"JPEG", 1.0, (0, 0), (1000, 1000))

    def save_step_shot(self, path):
        self.step_shots.append(path)

    def region_signature(self, x, y, w, h):
        n = box_at(self.w, x + 1, y + 1)
        ok = n in SIM_EXPECT and (SIM_EXPECT[n] == self.w.screen or n == "result1") and not self.w.layout_shift and not (self.clock.now() < self.w.shift_until)
        if n == "next" and self.w.screen == "picked" and not self.w.next_enabled:
            ok = False                       # grey button looks different from the calibrated blue one
        return [100] * 16 if ok else [220] * 16

    def check_display(self, rect):
        if getattr(self.w, "outside_screen", False):
            raise RuntimeError("Chrome window is outside the screen area")

    def launch_chrome(self, url):
        self.launch_calls = getattr(self, "launch_calls", []) + [url]
        if not self.w.chrome_absent:
            return "exists"
        if self.w.launch_outcome != "launched":
            return self.w.launch_outcome
        self.w.launch_appear_polls = self.w.launch_appears_after
        return "launched"

    def primary_screen(self):
        return (0, 0, 1600, 1000)

    def describe_foreground(self):
        return self.w.foreground_app or "unknown"

    def chrome_rect_any(self):
        if self.w.chrome_absent:
            raise RuntimeError("no visible Chrome window found")
        if self.w.chrome_rect_override:
            return self.w.chrome_rect_override
        if self.w.chrome_off_primary:
            return (2000, 100, 1200, 900)
        return self.w.rect

    def window_rect(self):
        if self.w.chrome_absent:
            if self.w.launch_appear_polls > 0:
                self.w.launch_appear_polls -= 1
                if self.w.launch_appear_polls == 0:
                    self.w.chrome_absent = False
            if self.w.chrome_absent:
                raise RuntimeError("Chrome is not the active window")
        if self.w.chrome_inactive:
            raise RuntimeError("Chrome is not the active window")
        self.w.rect_calls += 1
        if self.w.move_rect_after_n_calls and self.w.rect_calls == self.w.move_rect_after_n_calls:
            self.w.rect = (50, 40, 1200, 900)
        if self.w.chrome_rect_override:
            return self.w.chrome_rect_override
        if self.w.chrome_off_primary:
            return (2000, 100, 1200, 900)
        return self.w.rect

    def navigate(self, url):
        self.navigations += 1
        self.urls = getattr(self, "urls", []) + [url]
        self.w.screen = "post"
        self.w.chosen = None
        self.w.typed = ""

    def key(self, name):
        self.keys.append(name)
        if name == "escape":
            self.w.menu_open = False
            self.w.panel_open = False
            self.w.screen = "post"
            self.w.chosen = None

    def scroll(self, dy):
        self.scrolls += 1

    def type_text(self, text, params):
        self.typed_texts.append(text)
        if self.w.focus == "search" and self.w.screen == "picker":
            self.w.typed = text
            q = norm_name(text)
            hits = [n for n in self.w.all_names if q in norm_name(n)]
            exact = [n for n in hits if norm_name(n) == q]
            rest = [n for n in hits if n not in exact]
            self.w.results = (rest + exact) if self.w.vision_picks_first else (exact + rest)
            self.w.screen = "results"

    def move_click(self, x, y, params):
        self.moves += 1
        self.clicks = getattr(self, "clicks", []) + [(x, y)]
        w = self.w
        n = box_at(w, x, y)
        if n == "like":
            w.likes += 1
            return
        if n == "close":
            w.dismiss_clicks += 1
            if w.overlay_respawn > 0:
                w.overlay_respawn -= 1
            else:
                w.overlay = None
                w.layout_shift = False
            return
        if n is not None:
            w.steps.append(n)
            self.shot_rect = w.rect
            w.focus = n if n in ("search", "caption") else None
            if n == "share" and w.screen == "post":
                w.screen = "menu" if w.has_menu else "picker"
            elif n == "menu_group" and w.screen == "menu":
                w.screen = "picker"
            elif n == "result1" and w.screen == "results" and w.results:
                w.chosen = w.results[0]
                w.screen = "picked" if w.has_next else "preview"
            elif n == "next" and w.screen == "picked" and w.next_enabled:
                w.screen = "preview"
            elif n == "post" and w.screen == "preview":
                w.post_clicks += 1
                if w.crash_on_post_click:
                    raise CrashNow()
                w.screen = "after"
                if w.chosen:
                    w.posted_log.append(w.chosen)
            return
        tgt = w.last_target                    # legacy vision-located clicks (account menu / identity switch only)
        if tgt == "avatar":
            w.menu_open = True
        elif tgt == "seeall":
            w.panel_open = True
        elif tgt == "switchrow":
            w.menu_open = False
            w.panel_open = False
            if w.can_switch:
                w.identity = w.switch_to
        else:
            self.stale_clicks = getattr(self, "stale_clicks", 0) + 1    # a click that hit nothing known
        w.last_target = None


class SimVision:
    def __init__(self, w: World):
        self.w = w
        self.calls = 0

    def ask(self, jpeg, task):
        r = self._ask(jpeg, task)
        if self.w.move_on_vision_call and self.calls == self.w.move_on_vision_call:
            self.w.rect = (50, 40, 1200, 900)      # window moves WHILE the model is thinking
        return r

    def shown(self):
        c = self.w.chosen or ""
        n = self.w.truncate_len
        return (c[:n] + "...") if (n and len(c) > n) else c

    def _ask(self, jpeg, task):
        from fbshare.vision import VisionUnavailable
        from fbshare import driver as D
        self.calls += 1
        w = self.w
        if w.vision_down:
            raise VisionUnavailable("down")
        ps = w.page_state
        if ps == "normal" and w.chosen in w.rules_for:
            ps = "rules_popup"
        base = {"page_state": ps, "found": False, "x": 100, "y": 100, "confidence": 0.95, "text": ""}
        def found(tgt):
            w.last_target = tgt
            base["found"] = True
            return base
        if task == D.T_POST:
            base["text"] = "unavailable" if w.post_deleted else "ok"
            base["found"] = bool(w.post_open and not w.post_deleted)
            return base
        if task == D.T_MENU_OR_PICKER:
            base["text"] = {"menu": "menu", "picker": "picker"}.get(w.screen, "none")
            return base
        if task == D.T_PICKER:
            base["text"] = "picker" if w.screen == "picker" else "none"
            return base
        if task == D.T_FIRST_RESULT:
            r0 = w.results[0] if (w.screen == "results" and w.results) else ""
            n = w.truncate_len
            base["text"] = (r0[:n] + "...") if (n and len(r0) > n) else r0
            if getattr(w, "flip_second_look", False) and w.screen == "results" and len(w.results) > 1:
                w.results = w.results[1:] + w.results[:1]      # the list reshuffles between the two looks
            return base
        if task == D.T_NEXT:
            base["text"] = ("enabled" if w.next_enabled else "disabled") if w.screen == "picked" else "absent"
            return base
        if task == D.T_PREVIEW:
            base["text"] = "preview" if w.screen == "preview" else "none"
            return base
        if task == D.T_WHO:
            base["text"] = w.identity or ""
            return base
        if task == D.T_FINAL:
            base["text"] = (w.identity or "")
            base["found"] = w.screen == "preview"
            return base
        if task == D.T_OVERLAY:
            w.overlay_calls += 1
            if not w.overlay:
                return base
            o = w.overlay
            cx, cy, cw, ch = o["close"]
            base["found"] = True
            base["x"], base["y"] = int(cx + cw / 2 + w.rect[0]), int(cy + ch / 2 + w.rect[1])
            base["w"], base["h"] = cw, ch
            x1, y1, x2, y2 = o["bbox"]
            base["text"] = "%s || %s || %d,%d,%d,%d" % (o["kind"], o["label"], x1 + w.rect[0], y1 + w.rect[1], x2 + w.rect[0], y2 + w.rect[1])
            return base
        if task in (D.T_SHARE, D.T_SHARE_REEL):
            if w.overlay and not getattr(w, "share_ignore_overlay", False):
                return base                                     # the overlay hides the button: not found

            mode = w.share_vision.pop(0) if isinstance(w.share_vision, list) and w.share_vision else (w.share_vision if isinstance(w.share_vision, str) else "ok")
            bx, by, bw, bh = w.share_box
            if mode == "notfound":
                return base
            base["found"] = True
            base["x"], base["y"] = int(bx + bw / 2 + w.rect[0]), int(by + bh / 2 + w.rect[1])
            base["w"], base["h"] = bw, bh
            base["text"] = w.share_label
            if mode == "lowconf":
                base["confidence"] = 0.5
            elif mode == "nosize":
                base.pop("w"); base.pop("h")
            elif mode == "label":
                base["text"] = "أعجبني"
            elif mode == "border":
                base["confidence"] = 0.75
            elif mode == "border_shift20":
                base["confidence"] = 0.75
                base["x"] = int(base["x"] + 20)
            elif mode == "far":
                base["x"] = int(base["x"] + 400)
            elif mode == "like":
                lx, ly, lw, lh = w.like_box
                base["x"], base["y"] = int(lx + lw / 2 + w.rect[0]), int(ly + lh / 2 + w.rect[1])
                base["w"], base["h"] = lw, lh
            return base
        if "account menu button" in task:
            return found("avatar")
        if task == D.T_PROFILE_PANEL:
            if not getattr(w, "panel_open", False) or getattr(w, "panel_never_opens", False):
                base["text"] = "none"
                return base
            rows = getattr(w, "menu_rows", None) or ["Ahmed Personal", "My Bag Page", "My Page"]
            base["found"] = True
            base["text"] = (w.identity or "") + " || " + " | ".join(rows)
            return base
        if "See all profiles" in task or "عرض كل الملفات الشخصية" in task and task.startswith("the button"):
            return found("seeall")
        if task == D.T_SWITCH_DONE:
            sn = getattr(w, "switched_name", None)
            if sn:
                base["found"] = True
                base["text"] = sn
            return base
        if task == D.T_OWNER:
            ow = getattr(w, "owner_name", None)
            if ow:
                base["found"] = True
                base["text"] = ow
            return base
        if task == D.T_ACCOUNT_MENU:
            if not getattr(w, "menu_open", False) or getattr(w, "menu_never_opens", False):
                base["text"] = "none"
                return base
            rows = getattr(w, "menu_rows", None) or ["Ahmed Personal", "My Bag Page", "My Page"]
            base["found"] = True
            base["text"] = (w.identity or "") + " || " + " | ".join(rows)
            return base
        if "the row for the profile or page named exactly:" in task:
            w.switch_to = task.split("exactly:", 1)[1].split(" (in the", 1)[0].strip()
            if getattr(w, "no_switch_row", False):
                return base
            r = found("switchrow")
            if not getattr(w, "row_at_avatar", False):
                base["x"], base["y"] = 500, 600                 # well below the header avatar, like a real list row
            base["text"] = getattr(w, "row_label_read", None) or w.switch_to
            return r
        if task.startswith("After posting"):
            o = w.outcome.get(w.chosen, w.default_outcome)
            if o == "declined":
                base["page_state"] = "declined"
            elif o == "pending":
                base["page_state"] = "pending_notice"
                base["text"] = "pending"
            elif o == "not posted":
                base["text"] = "dialog still open, not posted"
            else:
                base["text"] = "posted"
            return base
        return base


def make_env(names, pages=("p1",), settings=None, seed=1, dry_run=False, params=None, page_names=None, identity=None,
             has_menu=False, has_next=True, ask=None):
    clock = Clock()
    s = settings or Settings()
    s.dry_run = dry_run
    db = DB(":memory:")
    rows = []
    for i, n in enumerate(names):
        rows.append({"group_id": f"g{i}", "page_id": pages[i % len(pages)], "name": n})
    db.import_groups(rows)
    w = World(names)
    w.has_menu, w.has_next = has_menu, has_next
    be = SimBackend(w, clock)
    vis = SimVision(w)
    import tempfile
    mon = Monitor(tempfile.mkdtemp(), s, clock=clock.now)
    rng = random.Random(seed)
    from fbshare.variation import build_params
    p = params or build_params("steady", rng)
    d = Driver(db, s, be, vis, mon, rng=rng, clock=clock.now, sleep=clock.sleep,
               captions={pg: [f"caption {pg} {i}" for i in range(40)] for pg in pages},
               post_urls={pg: "https://example/post" for pg in pages}, page_names=page_names,
               calib=sim_calibration(with_menu=has_menu, with_next=has_next), ask=ask)
    w.identity = identity
    d.params = p
    return dict(db=db, w=w, be=be, vis=vis, mon=mon, d=d, clock=clock, s=s, rows=rows)
