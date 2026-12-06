"""fbshare 4.0.0 command line. Dry is the default and there is no setting that turns live on (req 7, 20, 21).
A live run needs one signed order file:  py -m fbshare.main run --live --order live_order.json
Nothing starts at boot and nothing creates autostart_live.flag (req 153)."""
import argparse
import json
import os
import random
import sys
import time

from . import MARKER, ROOT, appsettings, audit, guards, machine, orderfile, status, store as storemod
from . import version as pkg_version


def root_dir():
    return ROOT


def say(msg=""):
    print(msg, flush=True)


LOCAL_ONLY = ("telegram_chat_id", "chrome_profile_dir", "chrome_language")   # safe to set from config.json
NOT_FROM_CONFIG = ("mode_default", "confidence_min", "vision_call_timeout_s", "autostart_live_flag_allowed")


def _load(root):
    """The clamped settings, plus the parts of config.json that are not tunable numbers (captions, update channel,
    telegram chat id). A number that a guard depends on can never come from config.json: only settings.json may set it,
    and only within its hard clamp."""
    cfg = appsettings.load(root)
    p = os.path.join(root, "config.json")
    if os.path.exists(p):
        try:
            local = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            local = {}
            cfg["_notes"] = cfg.get("_notes", []) + ["config.json unreadable"]
        if isinstance(local, dict):
            for k, v in local.items():
                if k in NOT_FROM_CONFIG:
                    cfg["_notes"] = cfg.get("_notes", []) + ["config.json may not set " + k]
                    continue
                if k in appsettings.DEFAULTS and k not in LOCAL_ONLY:
                    cfg["_notes"] = cfg.get("_notes", []) + ["config.json may not set " + k + " (use settings.json)"]
                    continue
                cfg[k] = v
    return appsettings.with_model_ids(cfg)      # copy 18: "flash" becomes the id the API accepts, everywhere


def cmd_version(args):
    say("fbshare " + pkg_version())
    say("build: " + MARKER)
    return 0


VISION_CHECK_QUESTION = "Answer with the single word OK and nothing else."


def vision_path(cfg, image=None, vision=None):
    """Copy 18: one real classify call through the SAME construction the run uses (HttpVision plus the text transport),
    so a model name the run cannot use fails the preflight instead of the middle of a run. Read-only: no window, no
    click, one small image."""
    from . import gemini
    from .vision import Vision, err_text
    v = vision or Vision(gemini.HttpVision(), cfg, text_call=gemini.HttpClassify())
    if image is None:
        from PIL import Image
        image = Image.new("RGB", (64, 64), "white")
    try:
        answer = v.classify(image, VISION_CHECK_QUESTION)
        return True, "classify ok, %s answered %r" % (v.s["models"]["primary"], str(answer)[:20])
    except Exception as e:
        last = ""
        rows = getattr(v, "log", None) or []
        if rows and isinstance(rows[-1], dict):
            last = rows[-1].get("error") or ""
        detail = "classify failed: " + err_text(e)
        return False, detail + (" (last call: " + last + ")" if last else "")   # copy 18: the cause, not only the counter


def cmd_doctor(args):
    root = root_dir()
    cfg = _load(root)
    rows = []
    rows.append(("python", sys.version.split()[0], sys.version_info >= (3, 10)))
    for mod, need in (("PIL", "screen capture and Gemini images"), ("pyautogui", "mouse and keyboard"),
                      ("pygetwindow", "Chrome window rectangle")):
        try:
            __import__(mod)
            rows.append((mod, "installed", True))
        except ImportError:
            rows.append((mod, "missing (" + need + ")", False))
    from . import chrome
    try:
        exe = chrome.chrome_exe()
        rows.append(("chrome", exe + " " + chrome.version(), True))
    except chrome.EnvError as e:
        rows.append(("chrome", e.why, False))
    try:
        prof = chrome.profile_dir(root, cfg.get("chrome_profile_dir", "chrome_profile"))
        rows.append(("chrome_profile", prof + (" (exists)" if os.path.isdir(prof) else " (will be created)"), True))
    except chrome.EnvError as e:
        rows.append(("chrome_profile", e.why, False))
    from . import secrets_store
    rows.append(("gemini_key", "present" if secrets_store.load_key() else "missing: py -m fbshare.main set-key", bool(secrets_store.load_key())))
    vok, vdetail = vision_path(cfg)
    rows.append(("vision", vdetail, vok))
    cal = os.path.join(root, "calibration.json")
    rows.append(("calibration", "v2 present" if os.path.exists(cal) else "missing: py -m fbshare.main calibrate", os.path.exists(cal)))
    rows.append(("live_order", "no pending order (dry is the default)", not os.path.exists(os.path.join(root, "live_order.json"))))
    if sys.platform == "win32":
        from . import winmouse
        clip_ok, clip_detail = winmouse.clipboard_roundtrip()
        rows.append(("clipboard", clip_detail + " (Arabic names and captions go through it)", clip_ok))
    else:
        rows.append(("clipboard", "not checked (not Windows)", True))
    for name, detail, ok in rows:
        say(("OK   " if ok else "FAIL ") + name.ljust(15) + detail)
    return 0 if all(r[2] for r in rows) else 1


def cmd_audit(args):
    root = root_dir()
    res = audit.run(root)
    for c in res["checks"]:
        say(("OK   " if c["ok"] else "FAIL ") + c["name"].ljust(26) + c["detail"])
    say("")
    say("clean state: " + ("yes" if res["ok"] else "no"))
    if args.json:
        say(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["ok"] else 1


def cmd_set_key(args):
    from . import secrets_store
    secrets_store.prompt_and_save(add=False)
    say("key saved (DPAPI, this Windows user only). It is never printed.")
    return 0


def cmd_groups(args):
    root = root_dir()
    rows = storemod.read_csv(args.path)
    st = _store(root)
    pages = tuple(sorted({(r.get("page_id") or "p").strip() for r in rows}))
    res = st.import_rows(pages[0], rows, pages)
    if res["errors"]:
        for row, why in res["errors"][:20]:
            say("row %s: %s" % (row, why))
        say("nothing imported (all or nothing)")
        return 1
    say("imported %d groups from %s" % (res["imported"], args.path))
    return 0


def cmd_import_342(args):
    """One command: the 3.4.2 accepted_groups.csv in, the 4.0.0 store out, page by page. Nothing imported if a row is bad."""
    from . import import342
    src = args.source or import342.default_source()
    try:
        res = import342.import_342(src, root_dir())
    except import342.Import342Error as e:
        say("REFUSED: " + e.why + " (" + os.path.basename(src) + ")")
        for row, why in e.bad[:20]:
            say("  row %s: %s" % (row, why))
        if e.why == "source_not_found":
            say("looked for: " + src)
            say("run `py -m fbshare.main lists` in the 3.4.2 folder, then pass its accepted_groups.csv with --from")
        else:
            say("nothing imported (all or nothing)")
        return 2
    say("import-342: read %d rows from %s" % (res["rows"], res["source"]))
    for page, n in res["pages"]:
        say("page %s: %d groups" % (page, n))
    say("total: %d groups imported for %d pages" % (res["total"], len(res["pages"])))
    return 0


def post_urls_gate(cfg, groups, say=print):
    """Req 91: every page in this session needs a usable post URL before anything starts. Nothing is opened, no window
    is touched, and the refusal names the page and the reason. Returns (ok, why)."""
    from . import posturl
    pages = sorted({(g.get("page") or "").strip() for g in groups if (g.get("page") or "").strip()})
    _good, bad = posturl.check_pages(cfg, pages)
    if not bad:
        return True, ""
    for page, why in bad:
        say("  page %s: %s" % (page, why))
    reason = bad[0][1] + (":" + bad[0][0] if bad[0][0] else "")
    say("REFUSED: " + reason + " (config.json post_urls)")
    say("nothing started: no window was touched")
    return False, reason


def _store(root):
    return storemod.Store(os.path.join(root, "fbshare.sqlite"))


def _prior_dry_run(root, pages=None):
    """How many SUCCESSFUL dry runs exist, overall or for the given pages. A failed dry attempt never counts:
    the live gate must see a dry run that actually reached the preview screen for that post."""
    try:
        st = _store(root)
        if pages:
            q = ("SELECT COUNT(*) FROM attempts WHERE result='dry_ok' AND mode<>'live' AND page IN (%s)"
                 % ",".join("?" * len(pages)))
            row = st.db.execute(q, tuple(pages)).fetchone()
        else:
            row = st.db.execute("SELECT COUNT(*) FROM attempts WHERE result='dry_ok' AND mode<>'live'").fetchone()
        return int(row[0]) if row else 0
    except Exception:
        return 0


def _live_gate(root, order_path, models_ok, pages=None, consume=True):
    """Check the order, the prior dry run and the vision model, and only then burn the order.
    The order is still single-use and is spent before the first click; a failed model check must not spend it."""
    try:
        order = orderfile.check(root, order_path)
    except guards.Refuse as e:
        return None, e.why
    if _prior_dry_run(root) == 0:
        return None, "dry_run_required"
    if pages:
        missing = sorted(p for p in pages if _prior_dry_run(root, [p]) == 0)
        if missing:
            return None, "dry_run_required_for_page:" + ",".join(missing)
    if not models_ok:
        return None, "vision_model_unavailable"
    if consume:
        orderfile.consume(root, order)                  # burned here, before the first click
    return order, ""


def cmd_run(args):
    root = root_dir()
    cfg = _load(root)
    mode = "live" if args.live else "dry"
    chk = None
    try:
        guards.forbid_autostart(root)
    except guards.Refuse as e:
        say("REFUSED: " + e.why + " (delete it by hand; this program never creates it)")
        return 2
    order = None
    if mode == "live":
        if not args.order:
            say("REFUSED: --live needs --order live_order.json (one signed, single-use order)")
            return 2
        from . import gemini as _gemini
        chk = _gemini.check_models(cfg)                     # read-only, before the order is spent
        order, why = _live_gate(root, args.order, chk["ok"], consume=False)
        if order is None:
            say("REFUSED: " + why)
            if not chk["ok"]:
                for r in chk["rows"]:
                    say("  " + r["model"] + ": " + (r["reply"] or r["error"]))
                say("  check with: py -m fbshare.main models-check")
            return 2
    else:
        say("DRY RUN: every step is done except Post. Nothing is published.")

    st = _store(root)
    groups = st.due_groups(limit=args.groups or cfg.get("session_groups", [5, 9])[1])
    if not groups:
        say("no groups to work on. import groups first: py -m fbshare.main groups groups.csv")
        return 1
    ok, why = post_urls_gate(cfg, groups, say)                      # req 91, before any window is touched
    if not ok:
        return 2
    if mode == "live":
        pages = sorted({(g.get("page") or "") for g in groups})
        order, why = _live_gate(root, args.order, chk["ok"], pages=pages)      # per-page dry run, then burn
        if order is None:
            say("REFUSED: " + why)
            return 2
        say("live order %s accepted for %s, expires %s" % (order["id"], order["run_for"], time.strftime("%H:%M", time.localtime(order["exp"]))))

    from . import chrome, capture, driver, gemini, winmouse
    from .vision import Vision
    capture.dpi_aware()
    rng = random.Random()
    vision = Vision(gemini.HttpVision(), cfg, text_call=gemini.HttpClassify())
    events = []
    log_path = os.path.join(root, "logs", "run-%s.jsonl" % time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    logf = status.AppendLog(log_path)

    def on_event(row):
        logf.add("event", **row)

    if chk is None:
        chk = gemini.check_models(cfg)
    logf.add("models_check", ok=chk["ok"], rows=chk["rows"], error=chk["error"])
    if not chk["ok"]:
        say("REFUSED: the vision model does not answer with this key. Check with: py -m fbshare.main models-check")
        for r in chk["rows"]:
            say("  " + r["model"] + ": " + (r["reply"] or r["error"]))
        return 2

    from . import browser as browsermod, winmouse as mousemod
    br = browsermod.Browser(mouse=mousemod, screen=capture, rng=rng,
                            log=lambda step, note="", **kw: on_event(dict(step=step, note=note, **kw)))
    d = driver.Driver(root, cfg, mode, order=order, vision=vision, store=None, log=on_event,
                      run_id=os.path.basename(log_path), rng=rng, browser=br)
    d.log("start", "dry" if mode != "live" else "live", version=pkg_version())
    say("%d groups this session" % len(groups))
    summary = machine.run_session(d, st, groups, mode, os.path.basename(log_path),
                                  max_consecutive=int(cfg.get("consecutive_fail_stop", 3)), resume=driver.load_resume(root))
    chat = status.AppendLog(os.path.join(os.path.dirname(log_path), "gemini_chat-%s.jsonl" % os.path.basename(log_path)))
    for row in vision.log:
        chat.add("vision", **row)
    status.write_status(os.path.join(root, "logs", "status.json"),
                        {"run": os.path.basename(log_path), "mode": mode, "summary": summary, "ended": time.time()})
    say("summary: " + json.dumps(summary, ensure_ascii=False))
    if mode != "live":
        say("dry run only: nothing was posted. Screenshots are in dryrun_shots/%s/" % time.strftime("%Y-%m-%d"))
    return 0


def cmd_update(args):
    root = root_dir()
    cfg = _load(root)
    log = os.path.join(root, "logs", "update.log")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    from . import updater
    res = updater.maybe_update(root, cfg.get("update") or {}, updater.make_logger(root))
    say(json.dumps(res, ensure_ascii=False, default=str))
    return 0


def cmd_bridge(args):
    root = root_dir()
    from . import bridge
    b = bridge.build(root)
    say("bridge running (dry only). Ctrl+C stops it.")
    b.loop()
    return 0


def cmd_set_cmd_key(args):
    key = args.hex.strip().lower()
    if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
        say("usage: set-cmd-key <64 hex characters of the PUBLIC command key>")
        return 2
    with open(os.path.join(root_dir(), "cmd_key.pub"), "w", encoding="utf-8") as f:
        f.write(key + "\n")
    say("public command key saved")
    return 0


def cmd_models_check(args):
    """Read-only: does each configured model id answer with this key? No image, no click, no guess."""
    cfg = _load(root_dir())
    from . import gemini
    res = gemini.check_models(cfg)
    for r in res["rows"]:
        say(("OK   " if r["ok"] else "FAIL ") + r["model"].ljust(28) + (r["reply"] or r["error"]))
    if res["error"]:
        say("error: " + res["error"])
    say("primary model usable: " + ("yes" if res["ok"] else "no"))
    return 0 if res["ok"] else 1


def cmd_login(args):
    """Chrome in the dedicated profile; the owner logs in by hand. The program never types or stores a password."""
    root = root_dir()
    cfg = _load(root)
    from . import capture, chrome, gemini
    capture.dpi_aware()
    chrome.launch(root, name=cfg.get("chrome_profile_dir", "chrome_profile"), lang=cfg.get("chrome_language", "ar"))
    vc = None
    if args.vision_check:
        vc = lambda img: gemini.classify(img, "Is this a Facebook login or sign-in page, or a logged-in Facebook page? Answer in three words.",
                                         appsettings.resolve_model((cfg.get("models") or {}).get("primary") or "flash", cfg.get("model_ids")))
    ok, note = chrome.wait_login(root, vision_check=vc)
    say(("login ok: " if ok else "login not confirmed: ") + note)
    return 0 if ok else 1


def cmd_dry_windows(args):
    """Ten dry windows in a row, each in its own folder, with a summary table (Rio's evidence bar)."""
    root = root_dir()
    cfg = _load(root)
    from . import capture, driver, drywindows, gemini, monitor
    from .vision import Vision
    capture.dpi_aware()
    vision = Vision(gemini.HttpVision(), cfg)
    mon = monitor.Monitor(cfg)
    st = _store(root)

    def session(index, folder):
        run_id = "dry-w%02d" % index
        log_path = os.path.join(folder, "run.jsonl")
        logf = status.AppendLog(log_path)
        from . import browser as browsermod
        br = browsermod.Browser(screen=capture, rng=random.Random(), log=lambda *a, **k: logf.add("browser", *a))
        d = driver.Driver(root, cfg, "dry", vision=vision, store=st, browser=br,
                          log=lambda row: logf.add("event", **row), run_id=run_id)
        groups = st.due_groups(limit=args.groups)
        if not groups:
            return {"ok": 0, "failed": 0, "aborted": "no_groups", "run_id": run_id}
        ok, why = post_urls_gate(cfg, groups, say)                  # req 91: same gate, same reasons
        if not ok:
            return {"ok": 0, "failed": 0, "aborted": why, "run_id": run_id}
        before = len(vision.log)
        summary = machine.run_session(d, st, groups, "dry", run_id, resume=driver.load_resume(root))
        chat = status.AppendLog(os.path.join(folder, "gemini_chat.jsonl"))
        for row in vision.log[before:]:
            chat.add("vision", **row)
        summary["run_id"] = run_id
        return summary

    rec = drywindows.run_series(root, count=args.count, session=session, log=lambda *a, **k: None)
    mon.text("dry windows: %d/%d ran, stopped early: %s" % (rec["count"], rec["planned"], rec["stopped_early"] or "no"))
    say(json.dumps({k: rec[k] for k in ("count", "planned", "stopped_early", "windows_with_a_full_pass", "total_ok", "total_failed")}, ensure_ascii=False))
    say("table: " + os.path.join(root, "logs", "drywindows", "summary.md"))
    return 0


def cmd_preflight(args):
    """One command for the laptop: environment, clean state, model access, calibration. Nothing clicks."""
    root = root_dir()
    cfg = _load(root)
    say("== doctor")
    d = cmd_doctor(args)
    say("")
    say("== audit")
    a = cmd_audit(argparse.Namespace(json=False))
    say("")
    say("== models")
    m = cmd_models_check(args)
    say("")
    cal = os.path.exists(os.path.join(root, "calibration.json"))
    say(("OK   " if cal else "FAIL ") + "calibration".ljust(15) + ("present" if cal else "run: py -m fbshare.main calibrate"))
    ok = (d == 0) and (m == 0) and cal
    say("")
    say("preflight: " + ("ready for a dry run" if ok else "not ready (see FAIL lines). A failed audit blocks live, not dry."))
    return 0 if ok else 1


def cmd_screen_cases(args):
    """Writes the 20 case folders with their case.json, ready for screenshots from the laptop."""
    from . import screencases
    res = screencases.scaffold(os.path.join(root_dir(), args.dir))
    say("%d case folders written under %s" % (len(res["cases"]), args.dir))
    say("read: " + res["readme"])
    return 0


def cmd_screen_test(args):
    """The 20-screen table: every case must answer correctly, refusals included (req 121)."""
    root = root_dir()
    cfg = _load(root)
    from . import gemini, screens
    from .vision import Vision
    v = Vision(gemini.HttpVision(), cfg)
    rec = screens.run(args.dir, lambda snap, anc, target: v.ask(snap, anc, target), min_cases=args.min,
                      ask_text=v.classify)      # copy 19: a row case is a name read, on the run's own transport
    where = screens.write(rec, os.path.join(root, "logs", "screens"))
    say("%d/%d cases passed (all pass: %s)" % (rec["passed"], rec["n"], rec["all_pass"]))
    say("table: " + where["md"])
    return 0 if rec["all_pass"] else 1


def cmd_import_key(args):
    """Copies the Gemini key out of the existing 3.4.2 install into the 4.0.0 store. The key is never printed."""
    root = root_dir()
    from . import keyimport
    src = args.source or keyimport.default_source()
    try:
        res = keyimport.import_key(src)
    except keyimport.KeyImportError as e:
        say("REFUSED: " + e.why + " (source: " + src + ")")
        if e.why == "source_not_found":
            say("the 3.4.2 key file is normally %USERPROFILE%\\.fbshare_gemini.key")
        return 2
    say("key imported from %s (%s, %d characters). It is stored encrypted for this Windows user and is not printed."
        % (res["source"], res["kind"], res["chars"]))
    say("check it with: py -m fbshare.main models-check")
    return 0


def cmd_rollback(args):
    """List backups, or restore one (with a snapshot first, so the rollback itself can be undone)."""
    root = root_dir()
    from . import rollback
    if args.list or not args.restore:
        rows = rollback.list_backups(root)
        if not rows:
            say("no backups under " + os.path.join(root, "backups"))
            return 1
        for r in rows:
            say("%-32s v%-8s %s  (%d files)" % (r["name"], r["version"], r["created"], r["files"]))
        say("")
        say("restore one with: py -m fbshare.main rollback --restore backups/<name> [--dry-run]")
        return 0
    path = args.restore if os.path.isabs(args.restore) else os.path.join(root, args.restore)
    res = rollback.restore(root, path, dry_run=args.dry_run)
    say(("would restore %d files" if args.dry_run else "restored %d files") % len(res["restored"]))
    if res["pre_rollback_snapshot"]:
        say("the state before this rollback was saved to " + res["pre_rollback_snapshot"])
    if res["skipped"]:
        say("skipped %d files inside backups/" % len(res["skipped"]))
    return 0


def cmd_remove_startup(args):
    """Removes the old 3.x startup scripts (fbshare_bridge.cmd, fbshare_run.cmd) so nothing starts at boot."""
    from . import bridge
    gone = bridge.uninstall()
    say("removed: " + (", ".join(gone) if gone else "nothing found"))
    return 0


def cmd_calibrate(args):
    root = root_dir()
    from . import anchors, capture, calibrate
    actions = [bool(args.check), bool(args.add), bool(getattr(args, "set_kind", None))]
    if sum(actions) > 1:
        say("REFUSED: one_at_a_time")               # copy 23: --check, --add and --set-kind are three different jobs
        return 1
    capture.dpi_aware()
    if args.check:
        return calibrate.verify(root, say, ask=input)
    if getattr(args, "set_kind", None):
        try:
            return calibrate.set_kind(root, args.set_kind, args.drawn_on, say=say)
        except anchors.AnchorError as e:
            say("REFUSED: " + e.why)
            return 1
    if args.add:
        try:
            return calibrate.add_control(root, args.add, say=say, ask=input)
        except anchors.AnchorError as e:
            say("REFUSED: " + e.why)
            return 1
    return calibrate.run(root, say, kind=args.kind)


def build_parser():
    p = argparse.ArgumentParser(prog="fbshare", description="fbshare 4.0.0 (dry by default)")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("version")
    sub.add_parser("doctor")
    a = sub.add_parser("audit"); a.add_argument("--json", action="store_true")
    sub.add_parser("set-key")
    g = sub.add_parser("groups"); g.add_argument("path")
    r = sub.add_parser("run"); r.add_argument("--live", action="store_true"); r.add_argument("--order")
    r.add_argument("--groups", type=int, default=0)
    sub.add_parser("update")
    sub.add_parser("bridge")
    c = sub.add_parser("calibrate"); c.add_argument("--check", action="store_true"); c.add_argument("--kind", default="normal", choices=("normal", "reel"))
    c.add_argument("--add", default=None, metavar="CONTROL",
                   help="add one optional box to the existing calibration and leave the rest untouched (copy 19)")
    c.add_argument("--set-kind", default=None, metavar="KIND",
                   help="relabel the calibration's post kind and change nothing else (copy 23)")
    c.add_argument("--drawn-on", default=None, metavar="KIND",
                   help="the kind of post the existing boxes were drawn on; --set-kind refuses unless it matches")
    sub.add_parser("remove-startup")
    rb = sub.add_parser("rollback"); rb.add_argument("--list", action="store_true")
    rb.add_argument("--restore"); rb.add_argument("--dry-run", action="store_true")
    sub.add_parser("models-check")
    ik = sub.add_parser("import-key"); ik.add_argument("--from", dest="source", default=None)
    i3 = sub.add_parser("import-342"); i3.add_argument("--from", dest="source", default=None)
    sc = sub.add_parser("screen-cases"); sc.add_argument("--dir", default="screen_cases")
    sub.add_parser("preflight")
    st = sub.add_parser("screen-test"); st.add_argument("--dir", default="screen_cases"); st.add_argument("--min", type=int, default=20)
    lg = sub.add_parser("login"); lg.add_argument("--vision-check", action="store_true")
    dw = sub.add_parser("dry-windows"); dw.add_argument("--count", type=int, default=10); dw.add_argument("--groups", type=int, default=3)
    k = sub.add_parser("set-cmd-key"); k.add_argument("hex")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    fn = {"version": cmd_version, "doctor": cmd_doctor, "audit": cmd_audit, "set-key": cmd_set_key,
          "groups": cmd_groups, "run": cmd_run, "update": cmd_update, "bridge": cmd_bridge,
          "calibrate": cmd_calibrate, "remove-startup": cmd_remove_startup, "rollback": cmd_rollback, "set-cmd-key": cmd_set_cmd_key, "models-check": cmd_models_check, "import-key": cmd_import_key, "import-342": cmd_import_342, "login": cmd_login, "screen-test": cmd_screen_test, "preflight": cmd_preflight, "screen-cases": cmd_screen_cases,
          "dry-windows": cmd_dry_windows}.get(args.cmd)
    if fn is None:
        build_parser().print_help()
        return 2
    return fn(args)


if __name__ == "__main__":
    sys.exit(main())
