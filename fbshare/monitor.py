"""Monitoring feed: append-only JSONL log, sampled small screenshots (1 in N + all failures), daily summary.
Never contains the API key. Daily size capped. Sending to a channel is OFF until Ahmed approves one."""
import json
import os
import re
import time
from datetime import datetime

KEY_RE = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")


class Monitor:
    def __init__(self, log_dir, settings, clock=time.time, shrink=None):
        self.dir, self.s, self.clock = log_dir, settings, clock
        self.shrink = shrink            # callable(jpeg)->smaller jpeg; production uses Pillow
        os.makedirs(os.path.join(log_dir, "shots"), exist_ok=True)
        self.n = 0
        self.bytes_today = {}
        d = self._day()                     # restart-proof daily cap: count today's saved shots already on disk
        sd = os.path.join(log_dir, "shots")
        self.bytes_today[d] = sum(os.path.getsize(os.path.join(sd, f)) for f in os.listdir(sd) if f.startswith(d))

    def _day(self):
        return datetime.fromtimestamp(self.clock()).strftime("%Y-%m-%d")

    def log(self, **kw):
        kw["ts"] = self.clock()
        line = KEY_RE.sub("[redacted]", json.dumps(kw, ensure_ascii=False))
        with open(os.path.join(self.dir, f"log-{self._day()}.jsonl"), "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def decision_shot(self, jpeg: bytes, tag: str, failure=False, has_banner=False):
        """Called on every vision decision. Keeps every Nth + all failures. Drops shots flagged as showing a notification."""
        self.n += 1
        if has_banner:
            return None
        if not (failure or self.n % self.s.monitor_sample_every == 0):
            return None
        day = self._day()
        small = self.shrink(jpeg) if self.shrink else jpeg
        if self.bytes_today.get(day, 0) + len(small) > self.s.monitor_daily_cap_bytes:
            return None
        path = os.path.join(self.dir, "shots", f"{day}-{int(self.clock())}-{re.sub(r'[^a-z0-9]+', '_', tag.lower())[:20]}.jpg")
        with open(path, "wb") as f:
            f.write(small)
        self.bytes_today[day] = self.bytes_today.get(day, 0) + len(small)
        return path

    def daily_summary(self, db, day):
        rows = db.c.execute("SELECT page_id, status, COUNT(*) n FROM shares WHERE day=? GROUP BY page_id, status", (day,)).fetchall()
        out = {"day": day, "per_page": {}}
        for r in rows:
            out["per_page"].setdefault(r["page_id"], {})[r["status"]] = r["n"]
        from .vision import quota_day            # the quota table is keyed by the Pacific quota day, not the local calendar day
        q = db.c.execute("SELECT model, used FROM quota WHERE day=?", (quota_day(self.clock(), self.s.quota_tz),)).fetchall()
        out["quota"] = {r["model"]: r["used"] for r in q}
        p = os.path.join(self.dir, f"summary-{day}.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        return out
