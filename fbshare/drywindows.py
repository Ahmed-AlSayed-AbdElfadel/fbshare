"""The dry-window harness (Rio's evidence bar: 10 real dry windows with logs, Gemini chat and shots).
One window = one short dry session over a few groups. Each window keeps its own folder, and one table collects them all.
A stop reason that is a session-level abort ends the whole series: running ten more windows on a broken session proves nothing."""
import json
import os
import time

from . import guards, status


def window_dir(root, index):
    d = os.path.join(root, "logs", "drywindows", "w%02d" % index)
    os.makedirs(d, exist_ok=True)
    return d


def run_series(root, count=10, session=None, now=time.time, log=None):
    """session(index, folder) -> summary dict {ok,pending,failed,uncertain,rejected,aborted,run_id}
    Returns the series record and writes summary.json + summary.md."""
    if session is None:
        raise ValueError("session runner required")
    rows = []
    stop = None
    for i in range(1, int(count) + 1):
        folder = window_dir(root, i)
        t0 = now()
        try:
            s = session(i, folder) or {}
        except guards.Refuse as e:
            s = {"ok": 0, "failed": 1, "aborted": e.why}
        except Exception as e:
            s = {"ok": 0, "failed": 1, "aborted": "exception:" + type(e).__name__}
        row = {"window": i, "folder": folder, "started": t0, "ended": now(),
               "ok": s.get("ok", 0), "pending": s.get("pending", 0), "failed": s.get("failed", 0),
               "uncertain": s.get("uncertain", 0), "rejected": s.get("rejected", 0),
               "aborted": s.get("aborted"), "run_id": s.get("run_id", "")}
        rows.append(row)
        if log:
            log("window", **row)
        if s.get("aborted") in ("verification_or_restriction", "session_expired", "three_failures"):
            stop = s.get("aborted")
            break
    rec = {"count": len(rows), "planned": int(count), "stopped_early": stop,
           "windows_with_a_full_pass": sum(1 for r in rows if not r["aborted"] and r["failed"] == 0),
           "total_ok": sum(r["ok"] for r in rows), "total_failed": sum(r["failed"] for r in rows),
           "rows": rows, "finished": now()}
    write_summary(root, rec)
    return rec


def write_summary(root, rec):
    d = os.path.join(root, "logs", "drywindows")
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, "summary.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, os.path.join(d, "summary.json"))
    lines = ["# Dry windows", "", "planned %d, ran %d, stopped early: %s" % (rec["planned"], rec["count"], rec["stopped_early"] or "no"),
             "", "| window | ok | failed | uncertain | aborted | folder |", "|---|---|---|---|---|---|"]
    for r in rec["rows"]:
        lines.append("| %d | %d | %d | %d | %s | %s |" % (r["window"], r["ok"], r["failed"], r["uncertain"], r["aborted"] or "-", r["folder"]))
    path = os.path.join(d, "summary.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return path
