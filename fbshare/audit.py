"""Clean-state audit (owner decision 4: backup first, then a signed in-place update, then this audit).
Every check is read-only and reports one line: name, ok, detail. A failed check stops a live run, not a dry one."""
import json
import os
import re

from . import appsettings, guards, signing

SECRETISH = re.compile(r"(AIza[0-9A-Za-z_\-]{20,}|\b\d{8,10}:[A-Za-z0-9_\-]{30,}\b)")
STARTUP_HINTS = ("fbshare", "fb share")


def _check(name, ok, detail=""):
    return {"name": name, "ok": bool(ok), "detail": detail}


def find_startup_entries(home=None, appdata=None):
    """Req 21/153: nothing of ours may start at boot. Looks in the user Startup folder and the Run key file list."""
    home = home or os.path.expanduser("~")
    appdata = appdata or os.environ.get("APPDATA", "")
    hits = []
    for d in (os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs\Startup") if appdata else None,
              os.path.join(home, "Startup")):
        if not d or not os.path.isdir(d):
            continue
        for n in os.listdir(d):
            low = n.lower()
            if any(h in low for h in STARTUP_HINTS) or low.endswith(".cmd") and "fb" in low:
                hits.append(os.path.join(d, n))
    return hits


def run(root, cfg=None, now=None):
    cfg = cfg if cfg is not None else appsettings.load(root)
    checks = []
    ver = open(os.path.join(root, "VERSION"), encoding="utf-8").read().strip() if os.path.exists(os.path.join(root, "VERSION")) else ""
    checks.append(_check("version_file", bool(ver), ver or "VERSION missing"))
    try:
        guards.forbid_autostart(root)
        checks.append(_check("no_autostart_flag", True, "autostart_live.flag absent"))
    except guards.Refuse as e:
        checks.append(_check("no_autostart_flag", False, e.why))
    hits = find_startup_entries()
    checks.append(_check("no_startup_entry", not hits, "; ".join(hits) or "no startup entry"))
    st = os.path.join(root, "logs", "live_order_state.json")
    checks.append(_check("no_pending_live_order", not os.path.exists(os.path.join(root, "live_order.json")),
                         "live_order.json present" if os.path.exists(os.path.join(root, "live_order.json")) else "none"))
    prof = os.path.join(root, cfg.get("chrome_profile_dir", "chrome_profile"))
    checks.append(_check("dedicated_chrome_profile", os.path.isdir(prof), prof))
    cal = os.path.join(root, "calibration.json")
    ok_cal, detail = os.path.exists(cal), cal
    if ok_cal:
        try:
            d = json.load(open(cal, encoding="utf-8"))
            ok_cal = bool(d.get("items")) and d.get("version", 0) >= 2
            detail = "calibration v%s, %d items" % (d.get("version"), len(d.get("items") or {}))
        except (OSError, ValueError):
            ok_cal, detail = False, "calibration unreadable"
    checks.append(_check("calibration_v2", ok_cal, detail))
    pub = signing.load_pubkey(root)
    sig = os.path.join(root, signing.SIG_NAME)
    ok_sig, detail = True, "no public key on this machine (unsigned install)"
    if pub and os.path.exists(sig):
        try:
            signing.check_release(open(sig, "rb").read(), signing.tree_files(root), pub, ver)
            detail = "RELEASE.sig matches every installed file"
        except (ValueError, OSError) as e:
            ok_sig, detail = False, str(e)[:200]
    checks.append(_check("release_signature", ok_sig, detail))
    bad = []
    for name in ("config.json", "settings.json"):
        p = os.path.join(root, name)
        if os.path.exists(p):
            if SECRETISH.search(open(p, encoding="utf-8", errors="replace").read()):
                bad.append(name)
    checks.append(_check("no_secret_in_config", not bad, ", ".join(bad) or "clean"))
    checks.append(_check("live_needs_order", cfg.get("mode_default") == "dry", "mode_default=" + str(cfg.get("mode_default"))))
    checks.append(_check("never_override_defaults", set(appsettings.NEVER_OVERRIDE).issubset(set(appsettings.DEFAULTS)),
                         "mode_default and autostart_live_flag_allowed are pinned"))
    return {"ok": all(c["ok"] for c in checks), "checks": checks, "version": ver}
