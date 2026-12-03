"""Entry point (runs on Ahmed's Windows laptop).
  python -m fbshare.main setup-key      # paste the Gemini key once (hidden input, DPAPI-encrypted)
  python -m fbshare.main import groups.csv   # columns: group_id,page_id,name (optional: status - only active rows are imported/kept)
  python -m fbshare.main lists          # export accepted_groups.csv, rejected_groups.csv, pending_groups.csv
  python -m fbshare.main add-key        # add a second key (separate project)
  python -m fbshare.main set-post PAGE URL   # change the post link of a page in config.json (backup kept)
  python -m fbshare.main vision-test    # checks the Gemini key and every model (prints status, never the key)
  python -m fbshare.main set-update-key PUBLIC_KEY_HEX    # once: the key that signed updates must match
  python -m fbshare.main mark-shared GROUP_ID POST_URL [YYYY-MM-DD]   # record a share you did by hand
  python -m fbshare.main resolve GROUP_ID posted|rejected   # settle a pending group after checking it by hand
  python -m fbshare.main set-telegram-token   # once: the Telegram bot token for the monitoring group (hidden input, encrypted)
  python -m fbshare.main telegram-test         # sends one test message to the group
  python -m fbshare.main calibrate     # ONCE: record the click boxes (mandatory before run)
  python -m fbshare.main update        # check for a newer version now (also happens automatically before every run)
  python -m fbshare.main run [--live]   # default is DRY RUN: moves and checks, stops before the final Post click
"""
import csv
import json
import os
import re
import random
import sys
import time
from datetime import datetime, timedelta

from .config import Settings
from .db import DB
from .driver import Driver, StopRun, RestartForUpdate
from .monitor import Monitor
from .planner import plan_day, interleave_sessions
from .schedule import make_windows
from .variation import next_run
from . import secrets_store
from . import interact
from . import updater
from .calibration import Calibration, run_calibrate


def load_cfg(path="config.json"):
    try:
        return json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        return {"pages": ["page1", "page2", "page3", "page4"], "post_urls": {}, "captions": {}}


POST_URL_RE = re.compile(r"^https://(www\.|m\.|web\.|mbasic\.)?facebook\.com/\S+$", re.I)
POST_PATH_RE = re.compile(r"/(posts|reel|reels|videos|video|photo|photos|permalink(\.php)?|story\.php|watch|share|groups/[^/]+/permalink)\b", re.I)


def set_post(page, url, path="config.json"):
    """Change one page's post link in config.json: validated, written atomically, the old file kept as config.json.bak."""
    import os
    url = (url or "").strip()
    if not POST_URL_RE.match(url) or not POST_PATH_RE.search(url) or PLACEHOLDER_RE.search(url) or "<" in url or ">" in url:
        raise SystemExit("That is not a Facebook post link (it must start with https://www.facebook.com/, point to a post or reel such as /posts/, /reel/ or /share/, and have no <...> placeholder). Nothing changed.")
    try:
        raw = open(path, encoding="utf-8").read()
        cfg = json.loads(raw)
    except FileNotFoundError:
        raise SystemExit("config.json not found in this folder. Nothing changed.")
    except ValueError:
        raise SystemExit("config.json is not valid JSON, so it was not touched. Nothing changed.")
    pages = cfg.get("pages") or []
    if page not in pages:
        raise SystemExit("Unknown page %r. Pages in config.json: %s. Nothing changed." % (page, ", ".join(pages) or "none"))
    old = (cfg.get("post_urls") or {}).get(page)
    if old == url:
        print("already set, nothing to do")
        return
    cfg.setdefault("post_urls", {})[page] = url
    with open(path + ".bak", "w", encoding="utf-8", newline="") as f:
        f.write(raw)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)
    print("post link for %s saved. Old file kept as config.json.bak. Old link: %s" % (page, old or "none"))


def export_lists(db):
    for name, rows in (("accepted_groups.csv", db.accepted_list()), ("rejected_groups.csv", db.rejected_list()),
                       ("pending_groups.csv", db.pending_list())):
        with open(name, "w", newline="", encoding="utf-8-sig") as f:
            if rows:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader(); w.writerows(rows)
    print("wrote accepted_groups.csv and rejected_groups.csv")


def acquire_lock(path="fbshare.lock"):
    """Only one instance may run (two instances could post to the same groups). Raises if another one holds the lock."""
    fh = open(path, "w")
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("Another fbshare run is already active. Not starting.")
    return fh


PLACEHOLDER_RE = re.compile(r"<[^>\n]{1,40}>|PLACEHOLDER|TELEGRAM_LINK|PUT AT LEAST|YOUR_|XXXX", re.I)


def validate_config(cfg, db, min_variants=1, live=False):
    """Fail fast: every page that has groups needs a post URL, at least one caption (1 = one fixed caption) and a page identity name.
    The identity guard never silently turns off: a missing or misspelled page_names entry is an error. Running as the personal
    profile must be asked for explicitly with "personal_profile_pages": ["page"].
    Live runs also refuse a caption that still holds a placeholder (e.g. the Telegram link not filled in yet)."""
    problems = []
    pages = {r["page_id"] for r in db.c.execute("SELECT DISTINCT page_id FROM groups")}
    names = cfg.get("page_names") or {}
    personal = set(cfg.get("personal_profile_pages") or [])
    for p in sorted(pages | set(cfg.get("pages") or [])):
        if p not in pages:
            continue
        if not (cfg.get("post_urls", {}).get(p) or "").startswith("http"):
            problems.append(f"page {p}: missing post URL in config.json")
        caps = cfg.get("captions", {}).get(p) or []
        if len(caps) < min_variants or not all(isinstance(c, str) and c.strip() for c in caps):
            problems.append(f"page {p}: needs at least {min_variants} non-empty caption(s)")
        elif live and any(PLACEHOLDER_RE.search(c) for c in caps):
            problems.append(f"page {p}: a caption still contains a placeholder (is the Telegram link filled in?)")
        if p in personal:
            continue
        if not (isinstance(names.get(p), str) and names[p].strip()):
            problems.append(f"page {p}: no page_names entry (the exact Facebook name of the page). Without it the identity guard would be off. "
                            f"To really post as the personal profile add \"{p}\" to \"personal_profile_pages\".")
    for k in names:
        if k not in pages:
            problems.append(f"page_names has '{k}' but no group list uses that page id (misspelled? pages with groups: {', '.join(sorted(pages))})")
    for k in personal:
        if k not in pages:
            problems.append(f"personal_profile_pages has '{k}' but no group list uses that page id")
    return problems


def require_dry_run(db, calib):
    """--live is allowed only after a dry run that reached the final screen with the CURRENT calibration (same boxes and window size)."""
    if db.get_meta(f"dryrun:{calib.fingerprint()}") is None:
        raise SystemExit("Refusing --live: no completed dry run for the CURRENT calibration. Run without --live and review "
                         "the screenshots in dryrun_shots/. (A new calibration needs a new dry run.)")


def pillow_shrink(width=480, quality=60):
    def f(jpeg):
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(jpeg)).convert("RGB")
        im = im.resize((width, max(1, int(im.height * width / im.width))), Image.LANCZOS)
        b = io.BytesIO(); im.save(b, "JPEG", quality=quality)
        return b.getvalue()
    return f


def _auto_monitor(cfg, spawn=None, sleep=time.sleep, out=print):
    """v3.3.1: open the watch window ourselves at startup, then 10 seconds for Ahmed to park it on the second
    screen and click the terminal back. The window never takes focus again after that (no focus calls in it).
    Returns the spawned process (None when disabled or the window could not open - the run goes on either way)."""
    if not cfg.get("auto_monitor", True):
        return None
    if spawn is None:
        import subprocess
        def spawn(cmd, **kw):
            return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    start_new_session=True, **kw)
    try:
        proc = spawn([sys.executable, "-m", "fbshare.main", "monitor", "--spawned"])
    except Exception as e:
        out("شباك المتابعة مافتحتش (%s) - البرنامج هيكمل عادي من غيرها." % type(e).__name__)
        return None
    out("شباك المتابعة اتفتحت جنبك. حرّكها للشاشة التانية (اسحبها من شريط العنوان)، وبعدين اضغط كليك شمال على التيرمنال ده مرة واحدة.")
    for i in range(10, 0, -1):
        out("حرّك شاشة المراقبة للشاشة التانية... البدء بعد %d ثانية" % i)
        sleep(1)
    return proc


def save_chat_id(chat_id, path="config.json"):
    """Remember the Telegram group id that worked (config.json backup kept as config.json.bak-telegram)."""
    import shutil
    try:
        cfg = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        cfg = {}
    shutil.copyfile(path, path + ".bak-telegram") if os.path.exists(path) else None
    cfg.setdefault("recording", {})["telegram_chat_id"] = str(chat_id)
    json.dump(cfg, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def make_update_hook(cfg, root, mon, db, holder, s, out=print, clock=time.time, update=None):
    """Called by the driver ONLY at safe boundaries. Looks for a newer signed version every s.update_check_minutes; when one installs it raises
    RestartForUpdate. Restart-loop guard: at most s.restart_max restarts per s.restart_window_min minutes (kept in the DB, so it survives the
    restarts themselves); beyond that auto-restart is off and the update waits for a manual start. Never raises anything else."""
    upd = update or updater.maybe_update
    st = {"next": 0.0, "told_guard": False, "told_refused": False}

    def hook():
        try:
            cu = cfg.get("update") if isinstance(cfg, dict) else None
            now = clock()
            if not cu or not cu.get("repo") or now < st["next"]:
                return
            st["next"] = now + s.update_check_minutes * 60
            try:
                log = json.loads(db.get_meta("restart_log") or "[]")
            except ValueError:
                log = []
            log = [t for t in log if now - float(t) < s.restart_window_min * 60]
            if len(log) >= s.restart_max:
                if not st["told_guard"]:
                    st["told_guard"] = True
                    mon.log(event="update_loop_guard", restarts=len(log), window_min=s.restart_window_min)
                    out("!!! وقفت التحديث التلقائي مؤقتا: %d إعادة تشغيل ف %d دقيقة. البرنامج كمل بالنسخة الحالية، والتحديث هيتطبق لما تشغله إنت." % (len(log), s.restart_window_min))
                return
            old = updater.local_version(root)
            res = upd(root, cu, updater.make_logger(root), lock_ok=lambda: True)
            if isinstance(res, str) and res.startswith("updated:"):
                new = res.split(":", 1)[1]
                log.append(now)
                db.set_meta("restart_log", json.dumps(log))
                mon.log(event="update_restart", old=old, new=new)
                out("=== نسخة جديدة %s (كانت %s) اتنزلت. البرنامج هيعمل إعادة تشغيل دلوقتي لوحده ===" % (new, old))
                rec = holder.get("rec")
                if rec is not None and rec.sender is not None:
                    rec.sender.send_text("fbshare: نسخة %s اتنزلت (كانت %s). بعمل إعادة تشغيل دلوقتي وهكمل لوحدي." % (new, old))
                raise RestartForUpdate(new, old)
            if res in ("refused", "failed"):
                st["next"] = now + s.update_backoff_minutes * 60
                mon.log(event="auto_update_" + res)
                if res == "refused" and not st["told_refused"]:
                    st["told_refused"] = True
                    out("!!! لقيت نسخة جديدة بس التحديث اترفض لأسباب أمان. البرنامج كمل بالنسخة الحالية. التفاصيل ف logs/update.log")
        except RestartForUpdate:
            raise
        except Exception:
            st["next"] = clock() + s.update_backoff_minutes * 60
    return hook


def resume_windows(env_json, day, now, midnight):
    """The windows a restarted run continues with (so a restart in the middle of the day does not lose the rest of the plan).
    env_json = FBSHARE_RESUME. Returns [(start_min, dur_min, kind)] or None when there is nothing valid to resume."""
    try:
        r = json.loads(env_json or "")
        if r.get("day") != day:
            return None
        wins = []
        end = float(r.get("current_end") or 0)
        start = max(now, float(r.get("current_start") or 0))          # restarted while still waiting for this window: it keeps its own start
        if end - start >= 60:
            wins.append(((start - midnight) / 60.0, (end - start) / 60.0, str(r.get("kind") or "window")))
        for sm, dur, kind in r.get("later") or []:
            if midnight + float(sm) * 60 > now:
                wins.append((float(sm), float(dur), str(kind)))
        return wins or None
    except Exception:
        return None


def make_wait_hook(mon, holder):
    """vision/driver call this for a long wait: one event "wait" in the log, plus a line in the transcript when recording runs. Never raises."""
    def hook(seconds, reason):
        try:
            mon.log(event="wait", seconds=round(seconds, 1), reason=str(reason)[:200])
        except Exception:
            pass
        try:
            rec = holder.get("rec")
            if rec is not None:
                rec.on_wait(seconds, reason)
        except Exception:
            pass
    return hook


def _task_name(task, names={}):
    if not names:
        from . import driver as _d
        names.update({v: n for n, v in vars(_d).items() if n.startswith("T_") and isinstance(v, str)})
    if task in names:
        return names[task]
    if task.startswith("the row for the profile or page named"):
        return "T_ROW_CLICK"
    if task.startswith("After posting"):
        return "T_AFTER_POST"
    return "ad-hoc: " + task[:40]


def make_grab(d, be, fallback=True):
    """The recorder's frame source: the Chrome window once the driver knows its rectangle, else (before that, or while paused at the first
    Chrome check) the whole desktop, so a pause screen is visible instead of nothing."""
    def grab():
        r = getattr(d, "last_window_rect", None)
        if r:
            return be._grab(*r)
        return be._grab() if fallback else None
    return grab


def start_recording(s, cfg, d, be, vis, token=None, chat_id=None):
    """Window GIF chunks + Gemini chat transcript (+ Telegram when a token is set). Never raises, never blocks the run."""
    try:
        rc = cfg.get("recording") or {}
        if not s.recording_enabled or rc.get("enabled") is False:
            return None
        from .recorder import RunRecording
        token = token if token is not None else secrets_store.load_telegram_token()
        chat = chat_id or rc.get("telegram_chat_id") or s.telegram_chat_id

        grab = make_grab(d, be, s.recording_fullscreen_fallback)
        rec = RunRecording(s.log_dir, "run-" + datetime.now().strftime("%Y%m%d-%H%M%S"), grab, s, token, chat)
        if not rec.ok:
            return None
        vis.on_exchange = lambda task, p, r, m, ok: rec.on_exchange(_task_name(task), p, r, m, ok)
        rec.start()
        return rec
    except Exception:
        return None


def run(live=False):
    from .vision import GeminiVision
    from .human import PyAutoGuiBackend
    s = Settings()
    s.dry_run = not live
    cfg = load_cfg()
    if not live and isinstance(cfg.get("dry_run_groups"), int) and 1 <= cfg["dry_run_groups"] <= 50:
        s.dry_run_groups = cfg["dry_run_groups"]
    try:
        calib = Calibration.load(s.calibration_path)
    except ValueError as e:
        raise SystemExit(str(e))
    if calib is None:
        raise SystemExit("No calibration.json. Run first:  python -m fbshare.main calibrate")
    lock = acquire_lock()
    db = DB(s.db_path)
    if live:
        require_dry_run(db, calib)
    problems = validate_config(cfg, db, live=live)
    if problems:
        raise SystemExit("Config problems:\n - " + "\n - ".join(problems))
    crashed = db.recover_crashed()
    if crashed:
        print("Groups left unverified by a crash (will NOT be re-posted automatically):", crashed)
    rng = random.Random()
    mon = Monitor(s.log_dir, s, shrink=pillow_shrink(s.monitor_width, s.monitor_quality))
    vis = GeminiVision(db, s, secrets_store.load_keys)
    be = PyAutoGuiBackend(rng)
    be.allow_foreground_fix = True        # started from our own terminal: the first check may bring Chrome to the front
    cooldown = db.get_meta("cooldown_until")
    if cooldown and time.time() < float(cooldown):
        print("In cooldown after a block until", datetime.fromtimestamp(float(cooldown))); return
    _auto_monitor(cfg)
    day = datetime.now().strftime("%Y-%m-%d")
    day_index = db.live_days() if live else 0          # the ramp follows real posting days, not the calendar
    profile = "per-window"            # a fresh behaviour profile is drawn at the start of every window
    d = Driver(db, s, be, vis, mon, rng=rng, captions=cfg.get("captions", {}), post_urls=cfg.get("post_urls", {}), page_names=cfg.get("page_names", {}), calib=calib,
               ask=interact.ask_with_timeout)
    d.params = None
    holder = {"rec": None}
    hook = make_wait_hook(mon, holder)
    vis.on_wait = hook
    d.on_wait = lambda sec, why: (holder["rec"].on_wait(sec, why) if holder["rec"] is not None else None)     # the driver logs its own "wait" event
    d.update_hook = make_update_hook(cfg, os.getcwd(), mon, db, holder, s)
    rec = start_recording(s, cfg, d, be, vis)
    holder["rec"] = rec
    if rec is not None:
        print("التسجيل شغال:", rec.folder, "| تليجرام:", "شغال" if rec.sender is not None else "مقفول (مفيش توكن)")
    plan = plan_day(db, cfg["pages"], day, day_index, time.time(), rng, cycle_days=s.cycle_days, post_keys=cfg.get("post_urls", {}))
    sessions = interleave_sessions(plan, rng, s.session_size)
    prev = json.loads(db.get_meta("prev_window_starts") or "[]")
    midnight = datetime.strptime(day, "%Y-%m-%d").timestamp()
    resumed = None if s.dry_run else resume_windows(os.environ.get("FBSHARE_RESUME"), day, time.time(), midnight)
    if resumed:
        wins = resumed                                       # restarted by an update in the middle of the day: continue the same plan
        print("رجعت بعد تحديث (من %s): بكمل باقي خطة النهارده." % os.environ.get("FBSHARE_RESTARTED_FROM", "?"))
    else:
        wins = make_windows(rng, s.window_total_hours, s.day_start_hour, s.day_end_hour, prev)
        db.set_meta("prev_window_starts", json.dumps([w[0] for w in wins]))
    mon.log(event="day_plan", day=day, profile=profile, windows=[(round(w[0]), round(w[1]), w[2]) for w in wins],
            sessions=[len(x) for x in sessions], dry_run=s.dry_run)
    d.hard_end = midnight + s.day_end_hour * 3600
    if s.dry_run:
        d.hard_end = time.time() + 4 * 3600          # a dry run is for now: no waiting for a window, no 22:30 cut-off
    restart = None
    cur_win = {"day": day, "current_end": 0, "current_start": 0, "kind": "window", "later": [list(w) for w in wins]}
    try:
        for wi, (start_min, dur, kind) in enumerate(wins):
            cur_win = {"day": day, "current_start": midnight + start_min * 60, "current_end": midnight + start_min * 60 + dur * 60, "kind": kind,
                       "later": [list(w) for w in wins[wi + 1:]]}
            t_start = midnight + start_min * 60
            if s.dry_run:
                t_start = time.time()                  # dry run: start at once
            while time.time() < t_start:
                time.sleep(min(60, t_start - time.time()))
                d.safe_point()                             # waiting for a window is idle time: a good moment to pick up an update
            profile, d.params = next_run(db, rng, f"run-{int(time.time())}", day)     # a new behaviour profile per window
            sessions = d.run_window(sessions, t_start + dur * 60)
            if not sessions or d.dry_stop:
                break
    except RestartForUpdate as r_:
        restart = {"version": r_.version, "resume": cur_win, "from": r_.old}
    except Exception as e:                    # anything outside share_one (FailSafe while scrolling, planning errors): stop cleanly
        if not isinstance(e, StopRun):
            mon.log(event="run_stopped", reason=f"unexpected {type(e).__name__}")
            print("STOPPED: unexpected", type(e).__name__)
        else:
            mon.log(event="run_stopped", reason=e.reason)
        if isinstance(e, StopRun):
            if e.cooldown_hours:
                db.set_meta("cooldown_until", time.time() + e.cooldown_hours * 3600)
            print("STOPPED:", e.reason)
    else:
        if s.dry_run:
            print("DRY RUN finished: %d of %d groups reached the final screen (Post was NOT clicked). Review dryrun_shots/." % (d.dry_ok, d.dry_tries))
    finally:
        if rec is not None:
            rec.stop()
        mon.daily_summary(db, day)
        export_lists(db)
    if restart:
        try:
            lock.close()                          # the new process must be able to take the lock
        except Exception:
            pass
        return restart


if __name__ == "__main__":
    import os
    a = sys.argv[1:] or ["run"]
    if a[0] == "import" and len(a) > 1:
        a[1] = os.path.abspath(a[1])
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))    # db, lock, logs and exported lists always live in one folder
    root = os.getcwd()
    if a[0] in ("run", "update") and not os.environ.get("FBSHARE_JUST_UPDATED"):
        def _lock_free():
            try:
                fh = acquire_lock()
            except SystemExit:
                return False
            fh.close()
            return True
        res = updater.maybe_update(root, load_cfg().get("update"), updater.make_logger(root), lock_ok=_lock_free)
        if res == "refused":
            print("\n!!! التحديث اترفض لأسباب أمان (مفيش مفتاح تحقق أو التوقيع غلط). البرنامج شغال بالنسخة الحالية. التفاصيل في logs/update.log !!!\n")
        if res.startswith("updated"):
            sys.exit(updater.reexec(root, a))        # the new version takes over from here; never mid-run
        if a[0] == "update":
            sys.exit(0)
    if a[0] == "setup-key":
        secrets_store.prompt_and_save()
    elif a[0] == "set-post":          # py -m fbshare.main set-post PAGE URL
        if len(a) != 3:
            raise SystemExit('usage: set-post PAGE URL   (put the URL in quotes)')
        set_post(a[1], a[2])
    elif a[0] == "vision-test":       # py -m fbshare.main vision-test   (text-only ping to every configured model; prints the status, never the key)
        from .vision import GeminiVision
        keys = secrets_store.load_keys()
        if not keys:
            raise SystemExit("No Gemini key saved. Run: py -m fbshare.main setup-key")
        st = Settings()
        v = GeminiVision(None, st, lambda: keys)
        print("keys found:", len(keys))
        for ki, k in enumerate(keys):
            for m in st.models:
                code, msg = v.probe(k, m["id"])
                print(f"key {ki + 1} | {m['id']}: {'OK' if code == 200 else 'FAILED, HTTP %s: %s' % (code, msg)}")
    elif a[0] == "monitor":           # py -m fbshare.main monitor   (read-only live window: shots + Gemini chat + status)
        from .monitor_view import run_window as _monitor_window
        _monitor_window(Settings().log_dir)
    elif a[0] == "timelapse":         # py -m fbshare.main timelapse   (stitch the newest run's shots into a GIF)
        from .timelapse import collect_run_shots, make_gif
        s = Settings()
        shots = collect_run_shots(s.log_dir)
        if not shots:
            raise SystemExit("لسه مفيش صور متسجلة. شغّل البرنامج الأول وبعدين ارجع هنا.")
        from datetime import datetime as _dt
        out = os.path.join(s.log_dir, "timelapse-%s.gif" % _dt.now().strftime("%Y-%m-%d"))
        make_gif(shots, out)
        print("اتعمل التسجيل:", out)
    elif a[0] == "set-telegram-token":
        import getpass
        t = getpass.getpass("Paste the Telegram bot token (hidden), then Enter: ").strip()
        if not re.match(r"^\d{6,}:[A-Za-z0-9_\-]{20,}$", t):
            raise SystemExit("ده مش شكل توكن بوت تليجرام (رقم:حروف). مفيش حاجة اتحفظت.")
        secrets_store.save_key(t, path=secrets_store.TELEGRAM_FILE)
        print("Saved (encrypted for this Windows user).")
    elif a[0] == "telegram-test":
        from .recorder import telegram_find
        tok = secrets_store.load_telegram_token()
        if not tok:
            raise SystemExit("مفيش توكن. شغّل الأول: py -m fbshare.main set-telegram-token")
        cur = (load_cfg().get("recording") or {}).get("telegram_chat_id") or Settings().telegram_chat_id
        good, lines = telegram_find(tok, cur)
        for ln in lines:
            print(ln)
        if good:
            if good != cur:
                save_chat_id(good)
                print("اتحفظ رقم الجروب الصح ف config.json.")
            print("ok")
    elif a[0] == "bridge":             # the always-on remote command bridge (signed commands only)
        from . import bridge as _b
        _b.build(root).loop()
    elif a[0] == "bridge-install":
        from . import bridge as _b
        for p in _b.install(root):
            print("اتكتب:", p)
        print("من دلوقتي: لما تفتح اللابتوب ويندوز هيشغل الـ bridge و fbshare (تجربة dry بس) لوحدهم. لو حبيت --live بعدين نعمل ملف autostart_live.flag.")
    elif a[0] == "bridge-uninstall":
        from . import bridge as _b
        print("اتمسح:", _b.uninstall() or "مفيش حاجة")
    elif a[0] == "set-cmd-key":        # python -m fbshare.main set-cmd-key <64-hex PUBLIC command key>  (once; no update can write it)
        from . import signing
        key = (a[1] if len(a) > 1 else "").strip()
        if not signing.HEX64.match(key):
            raise SystemExit("usage: set-cmd-key <64 hex characters of the PUBLIC command key>")
        with open(os.path.join(root, "cmd_key.pub"), "w", encoding="utf-8") as f:
            f.write(key.lower() + "\n")
        print("command key saved. أي أمر لازم يتوقع بالمفتاح ده.")
    elif a[0] == "set-github-token":   # optional: lets the bridge also write results/<id>.json to the repo. Never in chat.
        import getpass
        from . import bridge as _b
        t = getpass.getpass("Paste the GitHub token (hidden), then Enter: ").strip()
        if len(t) < 20:
            raise SystemExit("مش شكل توكن. مفيش حاجة اتحفظت.")
        secrets_store.save_key(t, path=_b.GITHUB_FILE)
        print("Saved (encrypted for this Windows user).")
    elif a[0] == "set-update-key":     # python -m fbshare.main set-update-key <64-hex PUBLIC key>   (once; the key never comes from an update)
        from . import signing
        key = (a[1] if len(a) > 1 else "").strip()
        if not signing.HEX64.match(key):
            raise SystemExit("usage: set-update-key <64 hex characters of the PUBLIC key>")
        old = signing.load_pubkey(root)
        with open(os.path.join(root, signing.KEY_FILE), "w", encoding="utf-8") as f:
            f.write(key.lower() + "\n")
        print("update key saved." if not old else "update key REPLACED (old one: %s...)." % old[:8])
    elif a[0] == "import":
        db = DB(Settings().db_path)
        res = db.import_groups(list(csv.DictReader(open(a[1], encoding="utf-8-sig"))))
        print("تم: اتضاف %d جروب، اتحجز (hold) %d، رجع active %d، اتخطى %d مش active في الملف." %
              (res["added"], res["held"], res["reactivated"], res["skipped"]))
    elif a[0] == "add-key":
        secrets_store.prompt_and_save(add=True)
    elif a[0] == "resolve":            # python -m fbshare.main resolve <group_id> posted|rejected   (after checking a pending group)
        db = DB(Settings().db_path)
        db.resolve_pending(a[1], a[2], time.time(), Settings().reject_retry_days)
        print("ok")
    elif a[0] == "mark-shared":        # python -m fbshare.main mark-shared <group_id> <post_url> [YYYY-MM-DD]
        if len(a) < 3:
            raise SystemExit("usage: mark-shared GROUP_ID POST_URL [YYYY-MM-DD]")
        db = DB(Settings().db_path)
        g = db.group(a[1])
        if not g:
            raise SystemExit("unknown group id: " + a[1])
        urls = (load_cfg().get("post_urls") or {}).get(g["page_id"])
        if urls != a[2]:
            raise SystemExit("POST_URL must be exactly the post URL in config.json for page %s:\n%s" % (g["page_id"], urls))
        day = a[3] if len(a) > 3 else datetime.now().strftime("%Y-%m-%d")
        datetime.strptime(day, "%Y-%m-%d")
        print("recorded" if db.mark_manual_share(a[1], a[2], day, time.time()) else "already recorded", "-", g["name"])
    elif a[0] == "lists":
        export_lists(DB(Settings().db_path))
    elif a[0] == "calibrate":
        from .human import PyAutoGuiBackend
        run_calibrate(PyAutoGuiBackend(random.Random()), Settings().calibration_path)
    elif a[0] == "run":
        res = run(live="--live" in a)
        if isinstance(res, dict) and res.get("version"):      # an update was installed at a safe boundary: start the new code, same command line
            sys.exit(updater.reexec(root, a, extra_env={"FBSHARE_RESUME": json.dumps(res["resume"]), "FBSHARE_RESTARTED_FROM": res.get("from") or "?"}))
