"""Status file, daily summary, weekly report, backup (req 9, 12, 130-133). Append-only monitor log (129). No secrets (17)."""
import json, os, shutil, time
from . import guards

def write_status(path, run):
    run = json.loads(guards.scrub(json.dumps(run, ensure_ascii=False)))
    tmp = path + ".tmp"; open(tmp, "w", encoding="utf-8").write(json.dumps(run, ensure_ascii=False, indent=1)); os.replace(tmp, path)

class AppendLog:
    """Req 129: only appends; there is no API to edit or delete a line."""
    def __init__(self, path): self.path = path
    def add(self, kind, **kw):
        line = json.dumps({"ts": time.time(), "kind": kind, **kw}, ensure_ascii=False)
        with open(self.path, "a", encoding="utf-8") as f: f.write(guards.scrub(line) + "\n")
    def read(self): return [json.loads(l) for l in open(self.path, encoding="utf-8")] if os.path.exists(self.path) else []

def daily_summary(rows, incidents):
    """rows: attempts for the day. Req 130/131: windows, sessions, ok, pending, rejected, errors, incidents with cause."""
    c = lambda r: sum(1 for x in rows if x["result"] == r)
    cats = {}
    for x in rows:
        if x["result"] == "failed": cats[x["category"] or "unknown"] = cats.get(x["category"] or "unknown", 0) + 1
    return {"ok": c("posted") + c("dry_ok"), "pending": c("pending"), "rejected": c("rejected"), "uncertain": c("uncertain"), "errors": cats, "incidents": incidents}

def weekly_report(plans_vs_done, daily):
    """Req 133: plan vs done and repeated deviations."""
    dev = [d for d in plans_vs_done if d["missing"] or d["extra"]]
    repeat = {}
    for d in dev:
        for g in d["missing"]: repeat[g] = repeat.get(g, 0) + 1
    return {"days": len(plans_vs_done), "days_with_deviation": len(dev), "repeated_missing": sorted(g for g, n in repeat.items() if n > 1), "daily": daily}

def backup(root, version, now=None, exclude=("backups", ".git", "__pycache__")):
    """Req 12: full copy before a big change, named with date and version."""
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now or time.time()))
    dest = os.path.join(root, "backups", f"{stamp}-v{version}")
    if os.path.exists(dest): raise FileExistsError(dest)
    shutil.copytree(root, dest, ignore=shutil.ignore_patterns(*exclude)); return dest

def prune_logs(logdir, now, keep_days=30):
    """Req 132: keep at least 30 days; only older files are removed."""
    gone = []
    for n in os.listdir(logdir):
        p = os.path.join(logdir, n)
        if os.path.isfile(p) and now - os.path.getmtime(p) > keep_days * 86400: os.remove(p); gone.append(n)
    return gone
