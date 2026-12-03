"""The share loop. Program = hands + timing + safety. Vision = 'where is X' and 'what does it say'.
Backends (screen/mouse/keyboard/vision/clock) are injected so the whole flow runs against a simulator in tests."""
import random
import re
import time
from datetime import datetime

from .db import norm_name
from .captions import make_caption
from .human import map_norm, click_jitter
from .calibration import pick_in_box
from .schedule import lognormal_gap, skewed_break
from .vision import VisionUnavailable


# ---- read tasks (screenshot text reads; clicks are NOT vision-located any more). Arabic UI labels in quotes.
T_MENU_OR_PICKER = ("Is a share MENU or the group PICKER visible? The picker is the screen titled \"مشاركة مع\" or \"مشاركة في مجموعة\" with a search field \"بحث\" and a list of groups. "
                    "Put exactly 'menu' if a small menu of share options is shown, 'picker' if the group picker is shown, otherwise 'none'.")
T_PICKER = "Is the group PICKER visible (title \"مشاركة مع\" or \"مشاركة في مجموعة\", search field \"بحث\")? Put exactly 'picker' if yes, otherwise 'none'."
T_FIRST_RESULT = ("Read the title of the FIRST group row in the list under the search field \"بحث\". Put only that title in text, exactly as written, "
                  "including a trailing '...' if it is cut off. Do NOT read the text typed in the search field.")
T_NEXT = ("Look for a bottom button \"التالي\". Put exactly 'enabled' if it is blue/active, 'disabled' if it is grey, 'absent' if there is no such button "
          "(for example when the post composer \"إنشاء منشور\" with a blue \"نشر\" button is already open).")
T_PREVIEW = ("Is the final post composer visible: a dialog (usually titled \"إنشاء منشور\") with the posting name, a caption box and a blue \"نشر\" button? "
             "The group name may NOT be shown there (often only a pill \"مجموعة عامة\" or \"مجموعة خاصة\"); that is fine. Put exactly 'preview' if yes, otherwise 'none'. "
             "A screen with a \"التالي\" button instead of \"نشر\" is NOT the preview.")
T_WHO = ("Read the name of the profile or page that is POSTING: the name shown next to the avatar at the top of the composer, NOT a group and NOT the pill \"مجموعة عامة\". Put only that name in text.")
T_FINAL = ("FINAL CHECK. found=true ONLY if a blue button labelled \"نشر\" (Post) is visible; found=false if the blue button says \"التالي\" or anything else. "
           "In text put only the POSTING NAME: the name of the profile/page that is posting, shown next to the avatar at the top (not a group, not the pill \"مجموعة عامة\").")


T_SHARE = ("Find the SHARE button of the main post: the button labelled \"مشاركة\" (or \"Share\") with an arrow icon, in the row of action buttons "
           "(like / comment / share) directly under the post. found=true ONLY if you clearly see it. x,y = centre of the WHOLE button (icon and label "
           "together). w,h = width and height of the WHOLE button (always give them). In text put the exact label written on that button. "
           "Do NOT return the like or comment button, a share counter, a share icon inside a video or on a different post. "
           "If there are several Share buttons, choose the one under the main post.")

T_SHARE_REEL = ("This page shows a Facebook REEL (a video in a dark overlay). Next to the video there is a vertical rail of ICON buttons without text: "
                "like (thumb), comment (speech bubble), SHARE (a curved arrow pointing to the right) and '...' (more), from top to bottom. "
                "Find the SHARE arrow icon: it is directly BELOW the comment icon. found=true ONLY if you clearly see that arrow icon. "
                "x,y = centre of that icon button. w,h = width and height of that icon button (always give them). In text put 'share icon'. "
                "Do NOT return the like, comment or '...' icon, the sound/mute button, the close X, a different reel, or any button in the left column.")

T_OVERLAY = ("Is something covering part of the screen: a Windows notification (toast), a pop-up dialog, a cookie/consent banner, a 'not now' prompt? "
             "found=true ONLY if such an overlay is visible AND it has a close/dismiss control (an X, 'Close', 'Dismiss', 'Not now', 'No thanks', 'إغلاق', 'ليس الآن', 'لاحقا'). "
             "Never choose Facebook's own share dialogs (titles \"مشاركة\", \"مشاركة مع\", \"مشاركة في مجموعة\", the post composer \"إنشاء منشور\", group search, group list, preview, blue \"نشر\"/\"التالي\" buttons) or any control inside the post. "
             "Special case: Facebook's keyboard-shortcuts question (\"هل تريد استمرار تشغيل اختصارات لوحة المفاتيح؟\") has no close control - answer KIND 'shortcuts' and "
             "x,y,w,h = the \"إيقاف التشغيل\" (turn off) button, never \"استمرار التشغيل\". "
             "x,y,w,h = the close control only (not the whole overlay). In text put exactly: KIND || LABEL || BOX  where KIND is toast, dialog, banner, shortcuts or other; "
             "LABEL is the exact text of the control ('X' for an icon); BOX is x1,y1,x2,y2 of the WHOLE overlay on the same 0-1000 grid. "
             "If nothing covers the screen, or you are unsure, found=false and text 'none'.")

T_POST = ("Is the post to share open on screen right now: the post or reel itself, open as a post (not a page profile, not a feed "
          "or a list of posts, not a home page)? Answer found=true ONLY if the post/reel itself is open and visible; answer found=false "
          "for a page profile, a feed, or any other page. Put 'deleted' in text if the page says the post is unavailable or deleted.")

T_RECOVER = ("The program expected a different screen and cannot find it. Describe what is covering or replacing it and say whether ONE press of the "
             "Escape key would safely get back. Put in text exactly: ACTION || DESCRIPTION  where ACTION is 'esc' or 'none' and DESCRIPTION is one short "
             "sentence in Arabic about what is on screen. Use 'esc' ONLY for a pop-up, drop-down menu, notification panel, photo viewer, tooltip or ad "
             "that is NOT Facebook's own share dialog, group picker, or the post composer \"إنشاء منشور\" and is not a login or checkpoint page. "
             "Use 'none' when the screen simply shows a normal Facebook page, post or REEL (Escape would close the reel), when the screen is just loading, when a Facebook share dialog / group picker / composer is on screen, when it is a login or "
             "checkpoint page, or when you are unsure. found=true only if ACTION is esc.")

HOME_URL = "https://www.facebook.com/"

T_PROFILE_PANEL = ("Is the FULL profile list open: a panel or dialog titled \"تحديد الملف الشخصي\" or \"ملفاتك الشخصية وصفحاتك\" (Select profile) that lists ALL "
                   "the profiles and pages by name (several rows, the active one has a blue check or is listed first)? A short dropdown that only shows two or three "
                   "names plus a button \"عرض كل الملفات الشخصية\" is NOT the full list. found=true ONLY for the full list. "
                   "In text put exactly: CURRENT || ROW1 | ROW2 | ROW3 ... where CURRENT is the active profile/page and the ROWS are ALL names listed "
                   "(include the active one), exactly as written, without the notification counts. Otherwise found=false, text 'none'.")
T_SEE_ALL = ("the button \"عرض كل الملفات الشخصية\" (See all profiles) at the bottom of the short account dropdown that is open under the header avatar. "
             "Not a profile row, not the settings rows below it")
T_SWITCH_DONE = ("Did the profile switch just happen? found=true if a confirmation toast like \"تم التبديل إلى ...\" (Switched to ...) is visible, or the screen clearly "
                 "shows which profile/page is now active. Put in text ONLY the name of the profile/page switched to (as written in the toast or shown as active), "
                 "otherwise found=false and text 'none'.")
T_OWNER = ("Look at the comment box or the owner sidebar of the open post/reel: it says the comment is written AS a profile or page (for example the placeholder "
           "\"تعليق باسم <name>\" or \"Comment as <name>\"), or the page name is shown as the owner. found=true ONLY if you can read that name. "
           "Put only the name in text. Otherwise found=false and text 'none'.")

T_ACCOUNT_MENU = ("Is Facebook's ACCOUNT SWITCHER open: either a small dropdown panel under the round avatar in the header, OR a larger panel/dialog titled "
                  "\"تحديد الملف الشخصي\" or \"ملفاتك الشخصية وصفحاتك\" (Your profiles and Pages), listing profiles or pages by name? "
                  "found=true ONLY if such a panel or dialog with named profile/page rows is visible (not a notifications panel, not a Messenger panel, not a share dialog). "
                  "In text put exactly: CURRENT || ROW1 | ROW2 | ROW3 ... where CURRENT is the name of the profile/page that is active (shown at the top of the panel, "
                  "or marked as the current one in the dialog) and the ROWS are ALL the profile/page names listed (include the active one), each exactly as written, "
                  "without extra words like 'Switch'. If it is not open: found=false, text 'none'.")
T_AVATAR = ("the account menu button in the top corner of the Facebook header: the round avatar, which can be a personal profile photo OR a page logo "
            "(a circle with letters or a brand mark, e.g. 'MB'), and it may carry a small red notification badge with a number - pick it anyway "
            "(on the left side in an Arabic right-to-left layout, on the right side in an English layout)")

CLOSE_LABELS = {"x", "×", "✕", "✖", "close", "dismiss", "not now", "no thanks", "maybe later", "إغلاق", "اغلاق", "ليس الآن", "ليس الان", "لاحقا", "لا شكرا"}
SHORTCUT_OFF_LABELS = {"إيقاف التشغيل", "ايقاف التشغيل", "turn off"}
DISMISS_KINDS_IN_DIALOG = ("toast", "banner", "shortcuts")   # inside the share dialog flow only these: a "dialog" there could be Facebook's own share dialog
STEP_AR = {"share_button": "زر مشاركة", "menu_group": "خيار المشاركة في جروب", "search_box": "خانة البحث", "first_result": "أول نتيجة",
           "next_button": "زر التالي", "caption_box": "خانة الكلام", "post_button": "زر نشر"}


class RestartForUpdate(BaseException):
    """A newer signed version was installed at a safe boundary: unwind (finally blocks run), then main starts the new code. BaseException so no
    `except Exception` inside the driver can swallow it."""
    def __init__(self, version, old=None):
        super().__init__(version)
        self.version, self.old = version, old


class StopRun(Exception):
    """Whole run stops (login, block, checkpoint, vision down, lock for too long)."""
    def __init__(self, reason, cooldown_hours=0):
        super().__init__(reason)
        self.reason, self.cooldown_hours = reason, cooldown_hours


class SkipGroup(Exception):
    def __init__(self, status, note=""):
        super().__init__(note)
        self.status, self.note = status, note


class Driver:
    def __init__(self, db, settings, backend, vision, monitor, rng=None, clock=time.time, sleep=time.sleep,
                 captions=None, post_urls=None, local_hour=None, page_names=None, calib=None, ask=None, out=print):
        self.db, self.s, self.b, self.v, self.mon = db, settings, backend, vision, monitor
        self.rng = rng or random.Random()
        self.clock = clock
        self.on_wait = None                      # callback(seconds, reason): set by main so long sleeps are explained in the log/transcript
        self._raw_sleep = sleep
        self.update_hook = None                  # set by main: called ONLY at safe boundaries; may raise RestartForUpdate
        self.sleep = self._sleep_noting
        self.captions = captions or {}      # page -> list of phrasings
        self.post_urls = post_urls or {}    # page -> url of today's post to share
        self.page_names = page_names or {}  # page -> Facebook identity name the share must be made AS (empty = personal account mode)
        self.calib = calib
        self.ask = ask                      # ask(prompt, timeout_s) -> text | None. None = no console: recoverable problems stop as before
        self.out = out
        self.dismissals = 0                 # autonomous overlay dismissals in the current group
        self.auto_recoveries = 0            # Esc-only recoveries in the current group
        self.memory = []                    # rolling recap of the last steps, appended to every vision prompt
        self.screen_desc = ""               # the model's last description of an unexpected screen (shown in a pause)
        self.just_switched = False          # an identity switch happened: the post page must show the Page as the owner before sharing
        self.no_recover = False             # True from the final guards on: nothing at/after the Post decision pauses, it stops
        self.snap_n = 0
        self.cur_group = ""
        self.identity_page = None           # page whose identity the browser is believed to be using now
        self.identity_fails = 0
        self.params = None
        self.session_id = ""
        self.last_share_end = 0.0
        self.hard_end = None                # epoch seconds: never start a group after this
        self.stop_reason = None
        self.cur_page = None
        self.dry_ok = 0                     # dry run: groups that reached the final screen
        self.dry_tries = 0
        self.dry_stop = False               # dry run: enough groups seen, end the run
        self.window_end = None              # epoch seconds: the current window's end (breaks/waits never cross it)
        self._bootstrapped = False          # the cold-start Chrome launch happens once per run

    # ------------------------------------------------------------------ helpers
    def day(self):
        return datetime.fromtimestamp(self.clock()).strftime("%Y-%m-%d")

    def _sleep_noting(self, seconds):
        """Every Driver sleep goes through here: a long one is written down (event "wait") so stillness never looks like a freeze."""
        try:
            if seconds >= getattr(self.s, "wait_note_seconds", 8.0):
                import sys as _sys
                why = "sleep in " + _sys._getframe(1).f_code.co_name
                self.mon.log(event="wait", seconds=round(seconds, 1), reason=why, group=getattr(self, "cur_group", None))
                if self.on_wait:
                    self.on_wait(seconds, why)
        except Exception:
            pass
        return self._raw_sleep(seconds)

    def safe_point(self):
        """Between steps nothing is half done (no dialog, no click in flight): the only places an update may restart the program."""
        hook = self.update_hook
        if hook is not None:
            hook()

    def idle_sleep(self, seconds):
        """A long idle wait (break between sessions), cut into slices so an update can be picked up while idling."""
        left = float(seconds)
        while left > 0:
            step = min(30.0, left)
            self.sleep(step)
            left -= step
            self.safe_point()

    def wait_unlocked(self, max_wait=900):
        waited = 0
        while self.b.is_locked():
            self.sleep(5)
            waited += 5
            if waited > max_wait:
                raise StopRun("screen locked too long")
        return waited > 0   # True if we were locked: caller must re-screenshot

    def _flush_focus(self):
        pop = getattr(self.b, "pop_focus_events", None)
        if pop:
            for ev in pop():
                self.mon.log(event="focus", **ev)

    def rect(self):
        """Chrome window rectangle. If Chrome is not the active window, wait a little, then stop the run (never click elsewhere)."""
        for rnd in range(self.s.max_recoveries_per_step + 1):
            for _ in range(4):
                try:
                    r = self.b.window_rect()
                    self._flush_focus()
                    self.last_window_rect = r            # read only by the recorder thread (it must never call window_rect itself)
                    return r
                except RuntimeError:
                    self._flush_focus()
                    self.sleep(self.rng.uniform(3, 6))
            if rnd >= self.s.max_recoveries_per_step:
                break
            for _try in range(2):                        # v3.4.1: before asking anyone, try twice to bring Chrome forward / minimise OUR terminal
                if hasattr(self.b, "allow_foreground_fix"):
                    self.b.allow_foreground_fix = True
                try:
                    r = self.b.window_rect()
                    self._flush_focus()
                    self.mon.log(event="chrome_foreground_autofix", attempt=_try + 1)
                    self.last_window_rect = r
                    return r
                except RuntimeError:
                    self._flush_focus()
                    self.sleep(self.rng.uniform(1.5, 3))
            desc = getattr(self.b, "describe_foreground", None)
            fg = desc() if desc else "unknown"
            self.mon.log(event="chrome_not_active", foreground=fg, group=self.cur_group)
            self.recover("chrome_not_active", self._chrome_not_active_text(fg),
                         StopRun("Chrome is not the active window"), "window")
        raise StopRun("Chrome is not the active window")

    def _chrome_not_active_text(self, fg):
        """Pause text for Chrome-not-in-front. When another app holds the foreground, name it so he can just close it."""
        exe = (fg or "").split("#")[0].strip().lower()
        if exe and exe not in ("?", "unknown") and exe not in getattr(self.b, "OWN_TERMINALS", ()):
            friendly = {"whatsapp.root.exe": "واتساب", "whatsapp.exe": "واتساب"}.get(exe, exe.replace(".exe", ""))
            return ("نافذة كروم مش هي النافذة الأمامية. اللي قدام دلوقتي: %s. اقفل %s خالص (أو صغّره) عشان كروم يبقى قدام، "
                    "وماتغطيش كروم بأي برنامج، وبعدين اضغط Enter." % (friendly, friendly))
        return ("نافذة كروم مش هي النافذة الأمامية. البرنامج بيخبي نافذة التيرمنال لوحده عشان كروم يظهر قدام (ترجّعها من شريط المهام لو احتجتها). "
                "دوس على شريط عنوان كروم عشان يبقى قدام وماتغطيهاش بأي برنامج، وبعدين رجّع التيرمنال من شريط المهام واضغط Enter.")

    def can_recover(self):
        return self.ask is not None and not self.no_recover and self.s.interactive_recovery

    def recover(self, kind, instruction, fallback, step=""):
        """Recoverable problem: save a screenshot, tell Ahmed exactly what to do, wait. Enter = retry this step,
        s = skip this group, q = stop the run cleanly. Without a console, or after the final guards, raise `fallback` instead."""
        if not self.can_recover():
            raise fallback
        try:
            jpeg = self.b.screenshot()[0]
            self.mon.decision_shot(jpeg, "pause_" + kind, failure=True)
        except Exception:
            pass
        self.mon.log(event="pause", kind=kind, step=step, group=self.cur_group)
        self.out("")
        self.out("\a=== البرنامج وقف مؤقتا (ماضغطش حاجة) ===")
        self.out(instruction)
        if self.screen_desc:
            self.out("جيمناي شايف على الشاشة: " + self.screen_desc)
            self.screen_desc = ""
        self.note("paused and asked the user for help")
        self.out("لما تخلص:  Enter = جرب الخطوة دي تاني   |   s = اتخطى الجروب ده   |   q = وقف البرنامج بأمان")
        for _ in range(10):
            ans = self.ask("> ", self.s.recovery_timeout_min * 60)
            if ans is None:
                raise StopRun(f"nobody answered the pause for {self.s.recovery_timeout_min} minutes")
            a = ans.strip().lower()
            if a == "":
                if hasattr(self.b, "allow_foreground_fix"):
                    self.b.allow_foreground_fix = True        # Enter was typed in our own terminal: the next check may bring Chrome to the front
                self.sleep(self.rng.uniform(1.5, 3.0))
                return
            if a in ("q", "وقف"):
                raise StopRun("stopped by you (q)")
            if a in ("s", "تخطي"):
                raise SkipGroup("skipped", "skipped by you during recovery")
            self.out("مش فاهم اللي كتبته. اكتب Enter (جرب تاني) أو s (اتخطى الجروب) أو q (وقف البرنامج).")
        raise StopRun("no valid answer to the pause (10 tries)")

    def note(self, text):
        """Rolling memory: a short recap of the last 3 program steps, sent with each vision prompt (flat cost, stateless calls)."""
        self.memory = (self.memory + [text])[-3:]
        self._push_context()

    def _push_context(self):
        try:
            self.v.context = "; ".join(self.memory)
        except Exception:
            pass

    def smart_recover(self, step):
        """Vision describes the unexpected screen; the PROGRAM decides. Whitelist: one Escape key press, only when the model says the screen is
        a plain pop-up/menu/ad (not a share dialog, picker or composer), confidence is high, never on the Post path, at most
        max_auto_recover_per_group per group. The description is kept for the pause message if this does not help."""
        if self.no_recover or not self.s.autonomous_dismiss or self.auto_recoveries >= self.s.max_auto_recover_per_group:
            return False
        try:
            res = self.see(T_RECOVER)[0]
        except SkipGroup:
            return False
        parts = [x.strip() for x in (res.get("text") or "").split("||")]
        act = parts[0].lower() if parts else ""
        self.screen_desc = parts[1][:200] if len(parts) > 1 else ""
        ok = bool(res.get("found")) and act == "esc" and res.get("confidence", 0) >= self.s.share_vision_min_confidence
        self.mon.log(event="recover_plan", step=step, action=act, desc=self.screen_desc, taken=ok, group=self.cur_group)
        if not ok:
            return False
        self.auto_recoveries += 1
        self.note("pressed Escape to close an unexpected screen")
        self.esc(1)
        self.sleep(self.rng.uniform(1.0, 2.0))
        return True

    def auto_dismiss(self, step):
        """AUTONOMOUS recovery, whitelist of ONE action: click the close/dismiss control of a toast, banner or pop-up.
        Gemini proposes; the program checks every condition itself. Anything else returns False and the caller pauses Ahmed.
        Never on the Post path (no_recover), never more than max_auto_dismiss_per_group per group."""
        if self.no_recover or not self.s.autonomous_dismiss or self.dismissals >= self.s.max_auto_dismiss_per_group:
            return False
        try:
            res, scale, off, rect, size = self.see(T_OVERLAY)
        except SkipGroup:
            return False
        ok, why, box, kind, label = self.check_dismiss(res, scale, off, rect, size, step)
        if not ok:
            self.mon.log(event="auto_dismiss_refused", why=why, step=step, group=self.cur_group)
            return False
        if self.rect() != rect:
            return False
        try:
            self.mon.decision_shot(self.b.screenshot()[0], "dismiss_before", failure=True)
        except Exception:
            pass
        sx, sy = pick_in_box(box, self.rng)
        self.dismissals += 1
        self.note("closed a %s overlay with its close control" % kind)
        self.mon.log(event="auto_dismiss", kind=kind, label=label, box=[round(v) for v in box], step=step, group=self.cur_group)
        self.b.move_click(sx, sy, self.params)
        self.sleep(self.rng.uniform(1.0, 2.0))
        try:
            self.mon.decision_shot(self.b.screenshot()[0], "dismiss_after", failure=True)
        except Exception:
            pass
        return True

    def check_dismiss(self, res, scale, off, rect, size, step):
        """(ok, reason, screen_box, kind, label). Every condition must hold."""
        if not res.get("found") or res.get("x") is None or res.get("y") is None:
            return False, "no dismissible overlay", None, "", ""
        if res.get("confidence", 0) < self.s.share_vision_min_confidence:
            return False, "low confidence", None, "", ""
        w, h = res.get("w"), res.get("h")
        if not (isinstance(w, (int, float)) and isinstance(h, (int, float))):
            return False, "no size", None, "", ""
        parts = [x.strip() for x in (res.get("text") or "").split("||")]
        if len(parts) < 3:
            return False, "answer not in KIND || LABEL || BOX form", None, "", ""
        kind, label = parts[0].lower(), parts[1].lower()
        if kind not in ("toast", "banner", "dialog", "shortcuts"):
            return False, "not a toast/banner/dialog/shortcuts", None, kind, label
        if kind == "shortcuts":
            if label not in SHORTCUT_OFF_LABELS:
                return False, "shortcuts dialog but not the turn-off button", None, kind, label
        elif label not in CLOSE_LABELS:
            return False, "label is not a close/dismiss word", None, kind, label
        inside_flow = step in ("search_box", "first_result", "next_button", "caption_box", "menu_group", "read")
        if inside_flow and kind not in DISMISS_KINDS_IN_DIALOG:
            return False, "a dialog inside the share flow could be Facebook's own", None, kind, label
        try:
            ov = [float(v) for v in parts[2].replace(" ", "").split(",")]
            if len(ov) != 4:
                raise ValueError
        except ValueError:
            return False, "overlay box unreadable", None, kind, label
        cx, cy = map_norm(res["x"], res["y"], size, scale, off)
        wpx, hpx = w / 1000.0 * size[0] / scale, h / 1000.0 * size[1] / scale
        if wpx > 200 or hpx > 80:
            return False, "control too big to be a close control", None, kind, label
        bx0, by0, bx1, by1 = cx - wpx / 2.0, cy - hpx / 2.0, cx + wpx / 2.0, cy + hpx / 2.0
        ox0, oy0 = map_norm(ov[0], ov[1], size, scale, off)
        ox1, oy1 = map_norm(ov[2], ov[3], size, scale, off)
        if not (ox0 <= bx0 and oy0 <= by0 and bx1 <= ox1 and by1 <= oy1):
            return False, "control is not inside the overlay's own area", None, kind, label
        if not (rect[0] <= bx0 and rect[1] <= by0 and bx1 <= rect[0] + rect[2] and by1 <= rect[1] + rect[3]):
            return False, "control is outside the Chrome window", None, kind, label
        if (ox1 - ox0) * (oy1 - oy0) > 0.6 * rect[2] * rect[3]:
            return False, "overlay covers most of the window", None, kind, label
        # never over a calibrated control (including Post) or the Share search area
        rel = (bx0 - rect[0], by0 - rect[1], bx1 - rect[0], by1 - rect[1])
        zones = [self.calib.share_region(self.s.share_region_scale)]
        for name in self.calib.data["points"]:
            x, y, bw, bh = self.calib.box(name)
            zones.append((x, y, x + bw, y + bh))
        for z in zones:
            if rel[0] < z[2] and z[0] < rel[2] and rel[1] < z[3] and z[1] < rel[3]:
                return False, "control overlaps a calibrated control / the Share area", None, kind, label
        return True, "", (bx0, by0, bx1 - bx0, by1 - by0), kind, label

    def overlay_wait(self, step):
        """A Windows toast / short-lived overlay usually disappears by itself: wait 10-15 s before bothering Ahmed (never on the Post path)."""
        if self.no_recover or not self.s.overlay_wait_s or max(self.s.overlay_wait_s) <= 0:
            return False
        self.mon.log(event="overlay_wait", step=step, group=self.cur_group)
        self.sleep(self.rng.uniform(*self.s.overlay_wait_s))
        return True

    def read_until(self, task, accept, fail_note, instruction, esc_on_fail=False):
        """Read a screen; if it is not the expected one, pause (when possible) and read again. Same SkipGroup as before when not."""
        waited = False
        i = 0
        while True:
            res = self.read(task)
            if accept(res):
                if waited:
                    self.mon.log(event="overlay_cleared", step="read", group=self.cur_group)
                return res
            if not waited and self.overlay_wait("read"):
                waited = True
                continue
            if self.auto_dismiss("read"):
                continue
            if self.smart_recover("read"):
                waited = True
                continue
            if i >= self.s.max_recoveries_per_step or not self.can_recover():
                break
            i += 1
            self.recover("unexpected_screen", instruction, SkipGroup("failed", fail_note), "read")
            waited = True                                  # after Ahmed's fix: no extra silent wait
        if esc_on_fail:
            self.esc(3)
        raise SkipGroup("failed", fail_note)

    def see(self, task, failure_tag=None):
        """Screenshot -> vision. Returns (result, scale, offset, rect). Handles the page_state gates."""
        for _ in range(3):                       # the window must hold still around the screenshot (T18)
            self.wait_unlocked()
            before = self.rect()
            try:
                jpeg, scale, off, size = self.b.screenshot()
            except RuntimeError as e:
                raise StopRun(f"screen capture problem: {e}")
            rect = self.rect()
            if rect == before:
                break
            self.sleep(self.rng.uniform(0.8, 2.0))
        else:
            raise SkipGroup("failed", "browser window keeps moving")
        try:
            res = self.v.ask(jpeg, task)
        except VisionUnavailable as e:
            raise StopRun(f"vision unavailable: {e}")
        st = res.get("page_state", "normal")
        shot = self.mon.decision_shot(jpeg, task[:20], failure=bool(failure_tag) or st != "normal" or not res.get("found", True) and "Read" not in task[:5],
                               has_banner=bool(res.get("banner")))
        try:
            self.mon.log(event="vision", task=task, answer=res, conf=res.get("confidence"), state=st, shot=shot, group=self.cur_group)
        except Exception:
            pass                                            # the live feed must never break a run
        if st in ("login", "session_expired"):
            raise StopRun("login page / session expired")
        if st in ("blocked", "checkpoint"):
            raise StopRun(f"facebook {st}", cooldown_hours=self.s.cooldown_hours_on_block)
        return res, scale, off, rect, size

    last_rect = None

    def locate(self, task):
        """Find an element; retry with a fresh screenshot each time (low confidence / window moved). Never clicks blind."""
        for attempt in range(self.s.vision_find_attempts):
            res, scale, off, rect, size = self.see(task)
            if res.get("page_state") == "rules_popup":
                raise SkipGroup("skipped_rules", "rules/questions popup")
            if res.get("found") and res.get("x") is not None and res.get("confidence", 0) >= self.s.vision_min_confidence:
                # the window must not have moved between the screenshot and the click (T18)
                if self.rect() != rect:
                    self.sleep(self.rng.uniform(0.8, 2.0))
                    continue
                x, y = map_norm(res["x"], res["y"], size, scale, off)
                self.last_rect = rect
                jx, jy = click_jitter(res, size, scale, self.rng)      # never the exact same pixel twice
                x += jx
                y += jy
                return x, y, res
            self.sleep(self.rng.uniform(1.0, 2.5))
        raise SkipGroup("failed", f"not found / low confidence: {task[:40]}")

    def click(self, task):
        x, y, res = self.locate(task)
        self.b.move_click(x, y, self.params)
        self.last_click_xy = (x, y)
        self.sleep(self.rng.uniform(0.6, 1.6))
        return res

    def read(self, task):
        res = self.see(task)[0]
        if res.get("page_state") == "rules_popup":
            raise SkipGroup("skipped_rules", "rules/questions popup")
        return res

    def esc(self, n=2):
        for _ in range(n):
            self.b.key("escape")
            self.sleep(self.rng.uniform(0.4, 1.0))

    # ------------------------------------------------------------------ calibrated clicks
    def need_calib(self):
        if self.calib is None:
            raise StopRun("not calibrated: run  python -m fbshare.main calibrate  first")
        for i in range(self.s.max_recoveries_per_step + 1):
            rect = self.rect()
            try:
                self.calib.check_window(rect)
                if hasattr(self.b, "check_display"):
                    self.b.check_display(rect)
                return
            except (ValueError, RuntimeError) as e:
                if i >= self.s.max_recoveries_per_step or not self.can_recover():
                    raise StopRun(str(e))
                self.recover("window_size", "حجم أو مكان نافذة كروم مختلف عن وقت المعايرة (" + str(e) + "). اعمل Maximize لنافذة كروم على الشاشة الرئيسية، والزوم 100% (Ctrl+0).",
                             StopRun(str(e)), "window")

    def snap(self, step):
        """Dry run only: save a full screenshot after each step for Ahmed's review."""
        if not self.s.dry_run or not hasattr(self.b, "save_step_shot"):
            return
        self.snap_n += 1
        try:
            self.b.save_step_shot(f"{self.s.dryrun_dir}/{self.day()}/{self.cur_group}_{self.snap_n:02d}_{step}.jpg")
        except Exception:
            pass

    def screen_changed(self, name, step):
        try:
            jpeg = self.b.screenshot()[0]
            self.mon.decision_shot(jpeg, f"screen_changed_{name}", failure=True)
        except Exception:
            pass
        self.mon.log(event="screen_changed", point=name, step=step)
        raise StopRun(f"screen changed before '{step}': stopped without clicking, screenshot saved in logs/shots")

    def pclick(self, name, step, before_click=None, expect_rect=None):
        """Click a random point inside the calibrated box. BEFORE the click: Chrome in front, window size as calibrated,
        window still, and the box still looks like it did at calibration. A difference PAUSES (Ahmed fixes the screen, Enter retries)
        for every box except Post. For Post, or without a console, it stops the whole run."""
        tries = 0
        waited = False
        self.note("clicked the %s" % step)
        while True:
            self.need_calib()
            self.wait_unlocked()
            rect = self.rect()
            if expect_rect is not None and rect != expect_rect:
                raise SkipGroup("failed", "window moved before click")
            bx, by, bw, bh = self.calib.box(name)
            changed = False
            if self.calib.check_pixels(name):
                try:
                    sig = self.b.region_signature(rect[0] + bx, rect[1] + by, bw, bh)
                except RuntimeError as e:                           # blank / failed capture: the guard cannot see, so never click
                    raise StopRun(f"screen capture problem before '{step}': {e}")
                changed = self.calib.sig_diff(name, sig) > self.s.sig_tolerance
            if changed and name != "post" and not waited and self.overlay_wait(step):
                waited = True                       # a toast may be gone in a few seconds: look again before asking anyone
                continue
            if waited and not changed:
                self.mon.log(event="overlay_cleared", step=step, group=self.cur_group)
                waited = False
            if changed and name != "post" and self.auto_dismiss(step):
                continue
            if changed:
                if name == "post" or tries >= self.s.max_recoveries_per_step or not self.can_recover():
                    self.screen_changed(name, step)
                tries += 1
                self.recover("screen_changed", "الشاشة قدام \"%s\" مش شبه وقت المعايرة. غالبا في فيديو شغال أو إعلان أو إشعار (تليجرام مثلا) أو نافذة مفتوحة فوق، "
                             "أو الشاشة مش في الخطوة الصح. صورة الشاشة اتحفظت في logs/shots. اقفل اللي فوق أو رجّع الشاشة زي ما كانت قبل الخطوة دي بالظبط." % STEP_AR.get(step, step),
                             StopRun("screen changed"), step)
                continue
            break
        if self.rect() != rect:
            raise SkipGroup("failed", "window moved before click")
        ox, oy = self.calib.pick(name, self.rng)
        if before_click:
            before_click()
        self.b.move_click(rect[0] + ox, rect[1] + oy, self.params)
        self.sleep(self.rng.uniform(0.6, 1.6))
        self.snap(step)

    REEL_BAD_WORDS = ("like", "comment", "more", "mute", "sound", "volume", "close", "...", "\u2026", "إعجاب", "اعجاب", "تعليق", "المزيد", "كتم", "صوت", "إغلاق")

    def is_reel(self, page):
        u = (self.post_urls.get(page, "") or "").lower()
        return "/reel/" in u or "/reels/" in u

    @classmethod
    def reel_label_ok(cls, text):
        """Reels have icon-only buttons: an empty label or 'share icon' is fine; a label that names another button is not."""
        t = (text or "").strip().lower()
        if any(w in t for w in cls.REEL_BAD_WORDS):
            return False
        return t == "" or Driver.share_label_ok(t) or any(w in t for w in ("share", "arrow", "مشاركة", "سهم", "icon"))

    @staticmethod
    def share_label_ok(text):
        """The label read on the button must BE Share (it may be followed by a count), not merely contain it."""
        t = re.sub(r"^[^\w]+", "", (text or "").strip().lower())
        return re.match(r"(مشاركة|share)(?!\w)", t) is not None

    def share_box(self, res, scale, off, rect, size, reel=False):
        """Validate a vision answer for the Share button. Returns (screen_box, None, borderline) or (None, reason, False).
        borderline = valid but close to a limit: the caller then takes a second look."""
        k = self.s.share_region_scale
        if not res.get("found") or res.get("x") is None or res.get("y") is None:
            return None, "not found", False
        conf = res.get("confidence", 0)
        if conf < self.s.share_vision_min_confidence:
            return None, "low confidence %.2f" % conf, False
        w, h = res.get("w"), res.get("h")
        if not (isinstance(w, (int, float)) and isinstance(h, (int, float))):
            return None, "no button size", False
        if not (self.reel_label_ok(res.get("text")) if reel else self.share_label_ok(res.get("text"))):
            return None, "label read on the button is not Share (%s)" % (res.get("text") or "")[:20], False
        cx, cy = map_norm(res["x"], res["y"], size, scale, off)
        wpx, hpx = w / 1000.0 * size[0] / scale, h / 1000.0 * size[1] / scale
        rx0, ry0 = cx - wpx / 2.0 - rect[0], cy - hpx / 2.0 - rect[1]
        rx1, ry1 = rx0 + wpx, ry0 + hpx
        x0, y0, x1, y1 = self.calib.share_region(k)
        if reel:     # the rail is a VERTICAL column: neighbours (like/comment/more) are above/below, so sideways room is safe; the owner view's sidebar moves it
            x0, x1 = 0.03 * rect[2], 0.97 * rect[2]
        if not (x0 <= rx0 and y0 <= ry0 and rx1 <= x1 and ry1 <= y1):
            return None, "outside the safe area", False
        cb = self.calib.box("share")                     # the ACTUAL calibrated size drives the limits (no floor): a neighbour is ~1 width away
        ccx, ccy = cb[0] + cb[2] / 2.0, cb[1] + cb[3] / 2.0
        lim_x, lim_y = self.s.share_max_shift_x * cb[2], self.s.share_max_shift_y * cb[3]
        if reel:                                         # icon rail: the like/comment/more icons are only ~1.5 icon sizes away, so the limit is much tighter
            lim_x, lim_y = max(self.s.reel_max_shift * cb[2], self.s.reel_max_shift_x_frac * rect[2]), self.s.reel_max_shift * cb[3]
        sx, sy = abs((rx0 + rx1) / 2.0 - ccx), abs((ry0 + ry1) / 2.0 - ccy)
        if sx > lim_x or sy > lim_y:
            return None, "too far from the usual place", False
        if wpx < 0.3 * cb[2] or hpx < 0.3 * cb[3]:
            return None, "found box too small (%dx%d)" % (wpx, hpx), False
        border = reel or (conf < self.s.share_borderline_confidence or sx > 0.75 * lim_x or sy > 0.75 * lim_y
                  or wpx < 0.5 * cb[2] or hpx < 0.5 * cb[3])
        return (cx - wpx / 2.0, cy - hpx / 2.0, wpx, hpx), None, border

    def click_share(self):
        """The Share button is FOUND LIVE by vision each time (the post page is freshly loaded). Bounded by: label read must be Share,
        confidence >= 0.7, size given, the whole box inside the enlarged calibrated area AND its centre near the calibrated centre.
        A borderline answer needs a second look on a fresh screenshot that agrees within a few px.
        Otherwise: wait 10-15 s once (toast?), then pause for Ahmed. Never a blind click."""
        tries = 0
        waited = False
        reel = self.is_reel(self.cur_page)
        while True:
            self.need_calib()
            self.wait_unlocked()
            task = T_SHARE_REEL if reel else T_SHARE
            tol = self.s.reel_second_look_px if reel else self.s.share_second_look_px
            res, scale, off, rect, size = self.see(task)
            box, why, border = self.share_box(res, scale, off, rect, size, reel)
            if box is not None and border:
                res2, scale2, off2, rect2, size2 = self.see(task)
                box2, why2, _ = self.share_box(res2, scale2, off2, rect2, size2, reel)
                if box2 is None or rect2 != rect or abs((box2[0] + box2[2] / 2) - (box[0] + box[2] / 2)) > tol \
                        or abs((box2[1] + box2[3] / 2) - (box[1] + box[3] / 2)) > tol:
                    box, why = None, "the two looks at the Share button disagree"
                else:
                    box = box2
            if box is not None and self.rect() != rect:
                box, why = None, "window moved"
            if box is not None:
                if waited:
                    self.mon.log(event="overlay_cleared", step="share_button", group=self.cur_group)
                sx, sy = pick_in_box(box, self.rng)
                self.mon.log(event="share_located", box=[round(v) for v in box], conf=res.get("confidence"), group=self.cur_group)
                self.b.move_click(sx, sy, self.params)
                self.note("clicked the Share button")
                self.sleep(self.rng.uniform(0.6, 1.6))
                self.snap("share_button")
                return
            try:
                self.mon.log(event="share_refused", why=why, found=[res.get("x"), res.get("y"), res.get("w"), res.get("h")], conf=res.get("confidence"),
                             text=(res.get("text") or "")[:30], calibrated=[round(v) for v in self.calib.box("share")], window=list(rect), group=self.cur_group)
            except Exception:
                pass
            if not waited and why != "window moved" and self.overlay_wait("share_button"):
                waited = True
                continue
            if why != "window moved" and self.auto_dismiss("share_button"):
                continue
            if why != "window moved" and not why.startswith(("too far", "outside")) and self.smart_recover("share_button"):
                continue                       # a share icon that WAS found but sits off-position is not an overlay: Esc could close the reel
            tries += 1
            if tries > self.s.max_recoveries_per_step:
                raise SkipGroup("failed", "share button not found safely: " + why)
            if why == "window moved":
                ins = ("نافذة كروم اتحركت أو اتغير حجمها وأنا بدور على زر \"مشاركة\"، فماضغطتش حاجة. سيب النافذة ثابتة ومالمسش الماوس "
                       "ولا الكيبورد، ولما تثبت اضغط Enter.")
            elif why in ("outside the safe area", "too far from the usual place"):
                ins = ("لقيت شيء شبه زر \"مشاركة\" لكن بعيد عن مكانه المعتاد، وماضغطتش عليه. ده غالبا معناه إن الصفحة مش من فوق أو شكل الصفحة اتغير. "
                       "اعمل رفرش للصفحة (F5) وسيب البوست ظاهر من فوق من غير سكرول.")
            elif why.startswith("the two looks"):
                ins = ("مش متأكد من مكان زر \"مشاركة\" (النظرتين اختلفوا)، وماضغطتش حاجة. اعمل رفرش للصفحة (F5) وسيب البوست ظاهر من فوق، "
                       "ومفيش حاجة تتحرك على الشاشة (فيديو شغال أو إعلان).")
            elif reel:
                ins = ("مش قادر ألاقي سهم المشاركة في الريل بوضوح (%s) وماضغطتش حاجة. تأكد إن الريل ظاهر كله وأيقونات الجنب (إعجاب، تعليق، سهم المشاركة) ظاهرة، "
                       "ومفيش إعلان أو إشعار فوقها. لو محتاج اعمل رفرش للصفحة (F5)." % why)
            else:
                ins = ("مش قادر ألاقي زر \"مشاركة\" بوضوح (%s) وماضغطتش حاجة. تأكد إن البوست ظاهر من فوق وزر \"مشاركة\" تحت البوست ظاهر، "
                       "ومفيش فيديو شغال أو إعلان أو إشعار فوقه. لو محتاج اعمل رفرش للصفحة (F5) أو سكرول لحد ما الزر يظهر." % why)
            self.recover("share_not_found", ins, SkipGroup("failed", "share button not found safely: " + why), "share_button")

    def names_match(self, shown, g):
        """Exact (normalized) equality. A name cut off with a visible '...' is accepted only when the visible part is
        >= 10 characters AND is a prefix of exactly ONE group in this page's list (the planned one). No ellipsis = exact only."""
        shown = (shown or "").strip()
        for el in ("\u2026", "..."):
            if shown.endswith(el):
                pre = norm_name(shown[:-len(el)])
                if len(pre) < 10 or not g["name_norm"].startswith(pre):
                    return False
                return self.db.count_prefix(g["page_id"], pre) == 1
        return norm_name(shown) == g["name_norm"]

    # ------------------------------------------------------------------ identity (act as the Page)
    def open_account_menu(self):
        """Open the account menu and PROVE it is open: a names-list read must see a dropdown with named rows. Two tries (Esc, click again),
        then the usual Arabic pause with the saved shot. Returns (current_name, [rows])."""
        tries = 0
        while True:
            for _ in range(2):
                self.click(T_AVATAR)
                self.avatar_xy = getattr(self, "last_click_xy", None)
                self.sleep(self.rng.uniform(1.5, 2.5))
                res = self.read(T_ACCOUNT_MENU)
                parts = [x.strip() for x in (res.get("text") or "").split("||")]
                rows = [r.strip() for r in parts[1].split("|") if r.strip()] if len(parts) > 1 else []
                if res.get("found") and res.get("confidence", 0) >= self.s.vision_min_confidence and rows:
                    self.note("the account menu is open")
                    return parts[0], rows
                self.mon.log(event="identity_menu_not_open", conf=res.get("confidence"), group=self.cur_group)
                self.esc(1)
                self.sleep(self.rng.uniform(0.8, 1.6))
            tries += 1
            if tries > self.s.max_recoveries_per_step:
                raise SkipGroup("failed", "the account menu did not open")
            self.recover("identity_menu",
                         "مش قادر أفتح قايمة الحساب (الدايرة اللي فوق في هيدر فيسبوك) والبرنامج ماضغطش على أي صف. تأكد إن فيسبوك مفتوح على الصفحة الرئيسية "
                         "وإن الدايرة بتاعة الحساب ظاهرة فوق (مفيش حاجة مغطياها)، ولو عايز افتح القايمة بإيدك. بعدين اضغط Enter.",
                         SkipGroup("failed", "the account menu did not open"), "identity")

    @staticmethod
    def pick_page_row(rows, want):
        """Program-side pick: the row whose normalized name equals the Page name, else the ONE row that contains it (or is contained by it,
        >= 4 chars). Zero or several candidates = None. Never guesses between two."""
        w = norm_name(want)
        exact = [r for r in rows if norm_name(r) == w]
        if len(exact) == 1:
            return exact[0]
        if exact:
            return None
        part = [r for r in rows if len(norm_name(r)) >= 4 and (w in norm_name(r) or norm_name(r) in w)]
        if len(part) == 1:
            return part[0]
        if part:
            return None
        # Vision sometimes drops or swaps a letter of an Arabic name (it read "شنطتي" as "شنطي"): accept ONE clearly best near-match only
        from difflib import SequenceMatcher
        scored = sorted(((SequenceMatcher(None, norm_name(r), w).ratio(), r) for r in rows), reverse=True)
        if scored and scored[0][0] >= 0.88 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.25):
            return scored[0][1]
        return None

    def open_profiles_panel(self):
        """After the dropdown is open, ALWAYS go to the FULL profile list (the short dropdown may not list the Page): click
        "عرض كل الملفات الشخصية" and PROVE the full list is on screen with a names-list read. Same pause rails as the menu."""
        tries = 0
        while True:
            res = self.read(T_PROFILE_PANEL)                  # the full list may already be open (or the user opened it during a pause)
            got = self._parse_names(res)
            if got:
                return got
            for _ in range(2):
                try:
                    self.click(T_SEE_ALL)
                except SkipGroup:
                    self.mon.log(event="identity_see_all_not_found", group=self.cur_group)
                    self.esc(1)
                    self.sleep(self.rng.uniform(0.8, 1.6))
                    self.open_account_menu()
                    continue
                self.sleep(self.rng.uniform(1.5, 2.5))
                got = self._parse_names(self.read(T_PROFILE_PANEL))
                if got:
                    self.note("the full profile list is open")
                    return got
                self.mon.log(event="identity_panel_not_open", group=self.cur_group)
            tries += 1
            if tries > self.s.max_recoveries_per_step:
                raise SkipGroup("failed", "the full profile list did not open")
            self.recover("identity_panel",
                         "مش قادر أفتح قايمة كل الملفات الشخصية (الزرار \"عرض كل الملفات الشخصية\" تحت قايمة الحساب) والبرنامج ماضغطش على أي صف. "
                         "افتحها بإيدك: دوس على الدايرة فوق، وبعدين \"عرض كل الملفات الشخصية\"، وسيب القايمة الكاملة ظاهرة. بعدين اضغط Enter.",
                         SkipGroup("failed", "the full profile list did not open"), "identity")

    def _parse_names(self, res):
        if not (res.get("found") and res.get("confidence", 0) >= self.s.vision_min_confidence):
            return None
        parts = [x.strip() for x in (res.get("text") or "").split("||")]
        rows = [r.strip() for r in parts[1].split("|") if r.strip()] if len(parts) > 1 else []
        return (parts[0], rows) if rows else None

    def confirm_switch(self, want):
        """ONE look at the 'تم التبديل إلى ...' toast / active name. Unreadable = no verdict (the owner check and the composer guards decide
        later). A readable name that is a DIFFERENT profile/page is a hard stop: Esc and fail, never continue as the wrong identity."""
        try:
            res = self.read(T_SWITCH_DONE)
        except SkipGroup:
            return False
        name = (res.get("text") or "").strip()
        if res.get("found") and name and name.lower() != "none" and res.get("confidence", 0) >= self.s.vision_min_confidence:
            if self.pick_page_row([name], want) is not None:
                self.mon.log(event="switch_confirmed", name=name, group=self.cur_group)
                return True
            self.mon.log(event="switch_wrong_identity", name=name, group=self.cur_group)
            self.esc(2)
            self.identity_page = None
            raise SkipGroup("failed", "switched to a different identity than the Page (read: %s)" % name[:40])
        self.mon.log(event="switch_not_confirmed", group=self.cur_group)
        return False

    def check_owner(self, page):
        """Hard check right after a switch, once the post is open again: if the post page names who is commenting/owning, it must be the Page.
        Nothing readable = no verdict here (the composer guards still decide); a different name = stop this group."""
        want = self.page_names.get(page)
        self.just_switched = False
        if not want:
            return
        res = self.read(T_OWNER)
        name = (res.get("text") or "").strip()
        if not (res.get("found") and name and res.get("confidence", 0) >= self.s.vision_min_confidence):
            self.mon.log(event="owner_not_readable", group=self.cur_group)
            return
        if self.pick_page_row([name], want) is None:
            self.identity_page = None
            self.identity_fails += 1
            if self.identity_fails >= self.s.identity_max_fails:
                raise StopRun(f"could not act as the Page (post page names someone else {self.s.identity_max_fails} times)")
            raise SkipGroup("failed", "the post page shows a different identity (read: %s)" % name[:40])
        self.mon.log(event="owner_confirmed", name=name, group=self.cur_group)
        self.note("the post page confirms the Page identity")

    def click_profile_row(self, row, want):
        """Vision locates the row by its LABEL (the list reorders: the active identity jumps to the top, so never an index). The program then
        checks what vision says it found: its label must still be the Page, and the point must not be the header avatar (which shows the
        same logo/name) before it clicks."""
        task = (f"the row for the profile or page named exactly: {row} (in the open profile list panel \"تحديد الملف الشخصي\" or the account menu). "
                "Click that row only, never another row, and never the round avatar button in the header. In text put the exact name written on that row")
        x, y, res = self.locate(task)
        txt = (res.get("text") or "").strip()
        if txt and self.pick_page_row([txt], want) is None:
            self.esc(2)
            raise SkipGroup("failed", "the row vision found is a different profile (read: %s)" % txt[:40])
        av = getattr(self, "avatar_xy", None)
        if av and abs(x - av[0]) < 70 and abs(y - av[1]) < 70:
            self.esc(2)
            raise SkipGroup("failed", "the row click would have hit the header avatar, not the list")
        self.b.move_click(x, y, self.params)
        self.last_click_xy = (x, y)
        self.sleep(self.rng.uniform(0.6, 1.6))

    def ensure_identity(self, page):
        """Make the browser act as the Page (not the personal profile): avatar -> dropdown PROVEN open -> "عرض كل الملفات الشخصية" ->
        full list PROVEN open -> program-side row pick -> click -> soft switch confirmation. The composer guards (T_WHO, T_FINAL) and the
        post-page owner check re-verify later. Skipped when no page name is configured or the active identity is already the Page."""
        want = self.page_names.get(page)
        if not want or self.identity_page == page:
            return
        cur, rows = self.open_account_menu()
        if norm_name(cur) == norm_name(want):
            self.esc(1)                                     # already acting as the Page
            self.identity_page = page
            return
        cur, rows = self.open_profiles_panel()
        if norm_name(cur) == norm_name(want):
            self.esc(2)
            self.identity_page = page
            return
        row = self.pick_page_row(rows, want)
        if row is None:
            self.esc(2)
            raise SkipGroup("failed", "the Page row is not in the profile list (rows read: %s)" % " | ".join(rows)[:120])
        self.note("picked the Page row in the full profile list")
        self.click_profile_row(row, want)
        self.sleep(self.rng.uniform(4.0, 8.0))          # Facebook reloads as the other identity
        self.identity_page = page
        self.just_switched = True
        self.confirm_switch(want)

    # ------------------------------------------------------------------ one group
    def share_one(self, page, post_id, gid):
        g = self.db.group(gid)
        day = self.day()
        now = self.clock()
        base = dict(page=page, post=post_id, group=gid, key=self.post_urls.get(page, ""))
        self.cur_group = gid
        self.cur_page = page
        self.dismissals = 0
        self.auto_recoveries = 0
        self.memory = []
        self.screen_desc = ""
        self._push_context()
        self.no_recover = False
        self.snap_n = 0
        # ---- pre-checks (the DB re-checks every rule right before the share, T8/T17)
        if g is None or g["page_id"] != page:
            return self._skip(base, "skipped", "group not in this page's list")
        if g["status"] != "active":
            return self._skip(base, "skipped", f"group status {g['status']}")
        if self.db.already_shared_today(gid, page, day):
            return self._skip(base, "skipped", "already shared today")
        if self.db.post_already_shared(gid, page, self.post_urls.get(page, ""), post_id):
            return self._skip(base, "skipped", "this post was already shared to this group")
        if g["last_posted_at"] and now - g["last_posted_at"] < (self.s.cycle_days * 86400 - 3600):
            return self._skip(base, "skipped", "inside the rotation window")
        if self.db.get_meta(f"dead:{post_id}") == "1":
            return self._skip(base, "skipped", "source post deleted")
        while self.db.shares_last_hour(self.clock()) >= self.s.max_shares_per_hour:
            self.sleep(self.rng.uniform(300, 600))   # hourly cap: back off until under it
            if self.hard_end and self.clock() > self.hard_end:
                raise StopRun("end of day cutoff reached")
            if self.window_end and self.clock() > self.window_end:
                return self._skip(base, "skipped", "window ended while waiting for the hourly cap")
        # human pace: never faster than min gap, random log-normal gap otherwise
        gap = max(self.s.min_gap_seconds, lognormal_gap(self.rng, *self.s.share_gap_range, centre=self.params["share_gap_s"]))
        elapsed = self.clock() - self.last_share_end
        if elapsed < gap:
            self.sleep(gap - elapsed)
        if self.hard_end and self.clock() > self.hard_end:
            raise StopRun("end of day cutoff reached")   # no half-finished group is ever started (T20)
        if self.window_end and self.clock() > self.window_end:
            return self._skip(base, "skipped", "window ended while waiting for the gap")

        sid = None
        try:
            self.need_calib()
            self.rect()                                  # keys go only to a foreground Chrome
            if self.page_names.get(page) and self.identity_page != page:
                # Switch identity on a CLEAN page (facebook.com home: the standard header, the same avatar spot every time), never on the
                # reel's dark overlay whose header differs. Facebook's own switch navigation kills whatever is open anyway.
                self.mon.log(event="navigate", url=HOME_URL, group=gid)
                self.b.navigate(HOME_URL)
                self.note("opened facebook.com home to switch identity")
                self.sleep(self.rng.uniform(3.0, 5.0))
                try:
                    self.ensure_identity(page)
                except SkipGroup:
                    self.identity_fails += 1                # could not even open/read/switch the menu: never limp on
                    if self.identity_fails >= self.s.identity_max_fails:
                        raise StopRun(f"could not switch to the Page identity ({self.s.identity_max_fails} times)")
                    raise
                self.rect()                              # the profile menu's Esc can leave focus on the page
                self.sleep(self.rng.uniform(2.0, 4.0))   # let Facebook finish its own redirect before we navigate
            self.rect()
            self.mon.log(event="navigate", url=self.post_urls.get(page, ""), group=gid)
            self.b.navigate(self.post_urls.get(page, ""))
            self.note("opened the post link")
            self.sleep(self.rng.uniform(4.0, 7.0))
            # The post itself must be ON SCREEN before anything else. Facebook can serve a different page: a stale link,
            # or its own redirect after an identity switch (a late hop can even cancel our navigation). Settle, re-navigate
            # and re-check a bounded number of times before declaring the link broken.
            visible = False
            for attempt in range(3):
                res = self.read(T_POST)
                txt = (res.get("text") or "").lower()
                if "deleted" in txt or "unavailable" in txt:
                    self.db.set_meta(f"dead:{post_id}", "1")
                    raise SkipGroup("skipped", "source post deleted")
                if res.get("found", True):           # a model that never answers the key keeps the old behaviour
                    visible = True
                    break
                if attempt == 0:
                    self.sleep(self.rng.uniform(6.0, 10.0))   # slow load: just wait and look again, a re-navigate would restart the load
                elif attempt == 1:
                    self.sleep(self.rng.uniform(5.0, 10.0))   # still the wrong page: let Facebook finish its own hops, then navigate again
                    self.rect()
                    self.mon.log(event="navigate", url=self.post_urls.get(page, ""), group=gid)
                    self.b.navigate(self.post_urls.get(page, ""))
                    self.sleep(self.rng.uniform(2.5, 5.0))
            if not visible:                           # the configured link opened a different page (stale/dead link, FB redirect): say so, never hunt for Share
                self.out("اللينك المتسجل مش بيفتح البوست نفسه (فيسبوك فتح صفحة تانية). حدّث اللينك بالأمر: py -m fbshare.main set-post")
                raise SkipGroup("skipped", "اللينك مش بيفتح البوست نفسه - حدثه بـ set-post")
            if self.just_switched:
                self.check_owner(page)
            try:
                caption, chash = make_caption(self.db, day, self.captions.get(page) or ["مشاركة"], self.rng)
            except RuntimeError:
                raise SkipGroup("failed", "not enough caption variants to stay unique today")
            self.click_share()
            where = self.read_until(T_MENU_OR_PICKER, lambda r: (r.get("text") or "").strip().lower().startswith(("menu", "picker")),
                                    "neither a share menu nor the group picker is visible",
                                    "بعد الضغط على \"مشاركة\" مفيش قايمة مشاركة ولا شاشة اختيار الجروبات ظاهرة. غالبا في إعلان أو فيديو أو إشعار فوق الشاشة. "
                                    "اقفله، وخلي قايمة المشاركة أو شاشة \"مشاركة مع\" ظاهرة.").get("text", "").strip().lower()
            if where.startswith("menu"):
                if not self.calib.has("menu_group"):
                    raise StopRun("a share menu appeared but 'menu_group' was not calibrated: run calibrate again")
                self.pclick("menu_group", "menu_group")
                self.read_until(T_PICKER, lambda r: (r.get("text") or "").strip().lower().startswith("picker"),
                                "group picker did not open after the menu click",
                                "شاشة اختيار الجروبات (\"مشاركة مع\") ماظهرتش بعد اختيار الخيار من القايمة. اقفل أي حاجة فوق الشاشة وافتح الشاشة دي.")
            self.pclick("search", "search_box")
            self.b.type_text(g["name"], self.params)
            self.note("typed the group name in the search box")       # full name: with a fixed first-result click a partial name only adds wrong rows
            self.sleep(self.rng.uniform(1.5, 3.0))
            first = self.read(T_FIRST_RESULT).get("text", "")
            if not self.names_match(first, g):
                self.esc(3)
                raise SkipGroup("failed", "first search result is not the planned group (read: %s)" % first[:40])
            # The composer that opens after the click does not show the group name, so this is the ONLY destination check:
            # a second, independent look (fresh screenshot) must read the same first row before it is clicked.
            self.sleep(self.rng.uniform(0.4, 1.0))
            first2 = self.read(T_FIRST_RESULT).get("text", "")
            if not self.names_match(first2, g) or norm_name(first2) != norm_name(first):
                self.esc(3)
                raise SkipGroup("failed", "first search result changed between two looks (read: %s)" % first2[:40])
            self.pclick("result1", "first_result")
            if self.calib.has("next"):
                nxt = self.read(T_NEXT).get("text", "").strip().lower()
                if nxt == "enabled":
                    self.pclick("next", "next_button")
                elif nxt != "absent":                      # grey / unreadable: never clicked
                    self.esc(3)
                    raise SkipGroup("failed", "the التالي button is not active (read: %s)" % nxt[:20])
                # 'absent': this Facebook UI goes straight from the group row to the composer; the preview check below decides
            self.read_until(T_PREVIEW, lambda r: (r.get("text") or "").strip().lower().startswith("preview"),
                            "the preview screen with نشر did not open",
                            "شاشة المعاينة (اللي فيها زر \"نشر\") مش ظاهرة. اقفل أي حاجة فوق الشاشة وخلي شاشة المعاينة ظاهرة. ماتضغطش \"نشر\".",
                            esc_on_fail=True)
            self.pclick("caption", "caption_box")
            self.b.type_text(caption, self.params)
            self.note("typed the caption")
            self.snap("caption_typed")
            self.no_recover = True            # from here on nothing pauses: a problem at/after the Post decision stops or skips
            # ---- destination: verified at the picker (first row read twice, then clicked); the composer shows no group name
            # ---- guard 2: the composer must say the share is made AS the Page
            if self.page_names.get(page):
                who = self.read(T_WHO)
                if norm_name(who.get("text")) != norm_name(self.page_names[page]):
                    self.esc(3)
                    self.identity_page = None
                    self.identity_fails += 1
                    if self.identity_fails >= self.s.identity_max_fails:
                        raise StopRun(f"could not act as the Page (identity mismatch {self.s.identity_max_fails} times)")
                    raise SkipGroup("failed", "identity mismatch: not acting as the Page")
                self.identity_fails = 0
            # ---- guard 3: ONE screenshot gives identity + 'نشر is visible'; the click follows from that same state
            res, _scale, _off, shot_rect, _size = self.see(T_FINAL)
            who3 = (res.get("text") or "").split("||")[-1]       # tolerate a model that still answers "GROUP || NAME"
            if not (res.get("found") and res.get("confidence", 0) >= self.s.vision_min_confidence):
                self.esc(3)
                raise SkipGroup("failed", "the نشر button is not clearly visible")
            if self.page_names.get(page) and norm_name(who3) != norm_name(self.page_names[page]):
                self.esc(3)
                raise SkipGroup("failed", "identity mismatch at the Post button")
            self.snap("final_before_post")
            if self.s.dry_run:
                self.esc(3)
                self._done(None, base, "dry_run", "dry run: stopped before Post", chash)
                if self.calib is not None:                       # remember WHICH calibration this dry run proved
                    self.db.set_meta(f"dryrun:{self.calib.fingerprint()}", self.clock())
                return "dry_run"
            if self.rect() != shot_rect:
                raise SkipGroup("failed", "window moved before Post click")
            def checkpoint():                                  # runs after every screen check, immediately before the one click
                nonlocal sid
                sid = self.db.add_share(self.clock(), day, page, post_id, gid, "attempting", self.session_id, "", "", chash, self.post_urls.get(page, ""))
            self.pclick("post", "post_button", before_click=checkpoint, expect_rect=shot_rect)
            self.sleep(self.rng.uniform(2.0, 4.0))
            out = self.read("After posting: is the dialog closed? Put 'posted', 'pending' (awaiting admin approval) or 'declined' in text.")
            st = out.get("page_state")
            txt = (out.get("text") or "").lower()
            if st == "declined" or "declined" in txt:
                status = "rejected"
            elif st == "pending_notice" or "pending" in txt:
                status = "pending"
            elif re.search(r"(n't|\bnot|\bnever|\bun)\s*(be\s+|been\s+)?posted", txt):
                status = "unknown"
            elif "posted" in txt:
                status = "posted"
            else:
                status = "unknown"        # never retried automatically
            self._done(sid, base, status, "", chash)
            if status == "rejected":
                self.db.record_rejection(gid, self.clock(), self.s.reject_retry_days)
            elif status in ("posted", "pending"):
                self.db.record_posted(gid, self.clock(), pending=(status == "pending"))
            elif status == "unknown":
                self.db.c.execute("UPDATE groups SET last_posted_at=? WHERE group_id=?", (self.clock(), gid))
                self.db.c.commit()
            return status
        except SkipGroup as e:
            self.esc(2)
            if sid is not None:                  # the Post click already happened: never guess, never retry
                self._done(sid, base, "unknown", f"after Post click: {e.note}")
                self.db.c.execute("UPDATE groups SET last_posted_at=? WHERE group_id=?", (self.clock(), gid))
                self.db.c.commit()
                return "unknown"
            self._done(None, base, e.status, e.note)
            return e.status
        except (StopRun,) as e:
            if sid is not None:
                self.db.update_share(sid, "unknown", f"run stopped after Post click: {e.reason}")   # may have posted: never retry
                self.db.c.execute("UPDATE groups SET last_posted_at=? WHERE group_id=?", (self.clock(), gid))
                self.db.c.commit()
            self.mon.log(event="stop", reason=e.reason, group=gid)
            raise
        except Exception as e:                     # anything unexpected (FailSafe, OS errors): stop cleanly, never limp on
            if sid is not None:
                self.db.update_share(sid, "unknown", f"unexpected error after Post click: {type(e).__name__}")
                self.db.c.execute("UPDATE groups SET last_posted_at=? WHERE group_id=?", (self.clock(), gid))
                self.db.c.commit()
            self.mon.log(event="stop", reason=f"unexpected {type(e).__name__}", group=gid)
            raise StopRun(f"unexpected error: {type(e).__name__}")

    def _skip(self, base, status, note):
        self._done(None, base, status, note)
        return status

    def _done(self, sid, base, status, note, chash=""):
        if sid is None:
            sid = self.db.add_share(self.clock(), self.day(), base["page"], base["post"], base["group"], status, self.session_id, note, "", chash, base.get("key", ""))
        else:
            self.db.update_share(sid, status, note)
        self.last_share_end = self.clock()
        self.mon.log(event="share", page=base["page"], post=base["post"], group=base["group"], status=status, note=note, session=self.session_id)

    # ------------------------------------------------------------------ session / feed browse
    def browse_feed(self):
        minutes = self.rng.uniform(*self.s.browse_minutes) * self.params["browse_minutes"] / 3.0
        minutes = max(self.s.browse_minutes[0], min(self.s.browse_minutes[1], minutes))
        end = self.clock() + minutes * 60
        if self.window_end:
            end = min(end, self.window_end)
        if hasattr(self.b, "hover_center"):
            self.b.hover_center(self.params)          # scroll over the feed, not over a dialog
        while self.clock() < end:
            self.wait_unlocked()
            direction = 1 if self.rng.random() > 0.15 else -1        # mostly down, sometimes back up
            total = int(self.params["scroll_step_px"] * self.rng.uniform(0.6, 1.4))
            for _ in range(self.rng.randint(1, 3)):                  # several small notches, not one jump
                self.b.scroll(-direction * max(40, total // self.rng.randint(1, 3)))
                self.sleep(self.rng.uniform(0.1, 0.5))
            self.sleep(self.rng.uniform(0.5, 1.6) * self.params["scroll_pause_s"])    # scroll ONLY: never likes/comments

    def run_session(self, session):
        """session: list of (page, post_id, group_id). Returns list of statuses."""
        self.session_id = f"s{int(self.clock())}"
        out = []
        for (page, post_id, gid) in session:
            if self.window_end and self.clock() >= self.window_end:
                break                                        # the window is over: the rest stays unrecorded and eligible tomorrow
            self.safe_point()                                # between two groups: nothing is in flight
            r = self.share_one(page, post_id, gid)
            out.append(r)
            if self.s.dry_run:
                self.dry_tries += 1
                self.dry_ok += (r == "dry_run")
                n = max(1, int(getattr(self.s, "dry_run_groups", 3)))
                if self.dry_ok >= n or self.dry_tries >= 3 * n:
                    self.dry_stop = True
                    break
        return out

    def bootstrap_chrome(self, page=None):
        """Cold start, once per run: no Chrome window yet -> launch it ourselves with the post URL (a window started
        from the user's own console normally gets foreground rights), wait for it, and require the primary screen.
        When Chrome is already there this does nothing and the usual foreground gates run instead."""
        if self._bootstrapped:
            return
        self._bootstrapped = True
        launch = getattr(self.b, "launch_chrome", None)
        if launch is None:
            return
        url = (self.post_urls.get(page, "") if page else "") or "https://www.facebook.com/"
        res = launch(url)
        self._flush_focus()
        self.mon.log(event="bootstrap", result=res, url=url, group=self.cur_group)
        if res != "launched":
            if res == "exists":                         # an already-open Chrome must be on the primary screen too
                any_rect = getattr(self.b, "chrome_rect_any", None)
                if any_rect is not None:
                    try:
                        self._check_primary_screen(any_rect())
                    except RuntimeError:
                        pass                            # minimised/hidden: the normal foreground gates will handle it
            return
        r = None
        deadline = self.clock() + 90                # a fresh window can take a while on a slow machine
        while self.clock() < deadline:
            try:
                r = self.b.window_rect()
                break
            except RuntimeError:
                self._flush_focus()
                self.sleep(2.0)
        self._flush_focus()
        if r is None:
            return                                  # no window showed up: the normal chrome_not_active pause handles it
        self._check_primary_screen(r)

    @staticmethod
    def _rect_on_primary(r, primary, tolerance=16):
        """The WHOLE window inside the primary screen (a maximized window overhangs by ~8 px, hence the tolerance).
        Centre-only is not enough: a window straddling the edge would leak the second monitor into every shot."""
        pl, pt, pw, ph = primary
        l, t, w, h = r
        return l >= pl - tolerance and t >= pt - tolerance and l + w <= pl + pw + tolerance and t + h <= pt + ph + tolerance

    def _check_primary_screen(self, r):
        """Chrome must sit wholly on the primary monitor (screenshots and calibration assume it). One pause to move it, then stop."""
        primary = getattr(self.b, "primary_screen", None)
        if primary is None:
            return
        pl, pt, pw, ph = primary()
        if self._rect_on_primary(r, (pl, pt, pw, ph)):
            return
        self.mon.log(event="chrome_not_primary", rect=[round(v) for v in r], primary=[pl, pt, pw, ph], group=self.cur_group)
        self.recover("chrome_not_primary",
                     "كروم اتفتح على شاشة تانية مش شاشة اللابتوب. حرّك نافذة كروم لشاشة اللابتوب (اسحبها من شريط العنوان فوق لحد ما تيجي على شاشة اللابتوب)، وبعدين اضغط Enter.",
                     StopRun("Chrome is not on the primary screen"), "window")
        r2 = self.rect()
        if not self._rect_on_primary(r2, (pl, pt, pw, ph)):
            raise StopRun("Chrome is not on the primary screen")

    def run_window(self, sessions, window_end_ts):
        """Run sessions until the window ends. Returns the sessions NOT started (carried over / logged)."""
        left = list(sessions)
        if left and left[0]:
            self.bootstrap_chrome(left[0][0][0])
        self.window_end = window_end_ts
        while left and self.clock() < window_end_ts:
            sess = left.pop(0)
            self.run_session(sess)
            if self.dry_stop:
                break
            self.safe_point()
            if not left or self.clock() >= window_end_ts:
                break
            self.browse_feed()
            self.safe_point()
            brk = skewed_break(self.rng, *self.s.break_minutes, self.params["break_minutes_mode"]) * 60
            if self.clock() + brk >= window_end_ts:          # a break may never run past the window: the window ends here
                break
            self.idle_sleep(brk)
        return left
