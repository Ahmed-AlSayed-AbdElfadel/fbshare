"""Lists + per-group records + refusal rules (req 39-56, 137-144). SQLite, one local file. No real data in code."""
import csv, re, sqlite3, time, unicodedata

STATES = ("new", "posted", "pending", "rejected_once", "blocked", "join_pending", "uncertain")   # req 46,47
ID_RE = re.compile(r"^\d{5,25}$")
URL_RE = re.compile(r"^https://(www\.|m\.|web\.)?facebook\.com/groups/[^\s<>]+$", re.I)
WEEK = 7 * 86400
DAY = 86400

SCHEMA = """
CREATE TABLE IF NOT EXISTS groups(group_id TEXT PRIMARY KEY, page TEXT NOT NULL, name TEXT NOT NULL, url TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'new', reject_count INTEGER NOT NULL DEFAULT 0, retry_at REAL, last_target_day TEXT, last_target_ts REAL);
CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, day TEXT, group_id TEXT, page TEXT, result TEXT,
  category TEXT, note TEXT, shot TEXT, run_id TEXT, mode TEXT);
CREATE TABLE IF NOT EXISTS import_log(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, page TEXT, row INTEGER, what TEXT);
"""
CATEGORIES = ("navigation", "vision", "network", "session", "group_reject")      # req 145      # req 145

def clean_name(s):
    """Req 44: strip stray lines / broken symbols, keep letters, digits, spaces and common punctuation."""
    s = unicodedata.normalize("NFKC", s or "")
    s = " ".join(s.replace("\u200f", "").replace("\u200e", "").replace("\ufffd", "").split())
    return s

class Store:
    def __init__(self, path=":memory:", clock=time.time):
        self.db = sqlite3.connect(path); self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA); self.clock = clock

    def day(self, ts=None): return time.strftime("%Y-%m-%d", time.localtime(ts or self.clock()))

    # ---- import (req 39-45, 51, 55): only path that edits lists
    def import_rows(self, page, rows, pages_allowed):
        if page not in pages_allowed: raise ValueError("unknown page")             # req 40: no mixing
        errs, seen = [], set(); ok = []
        for i, r in enumerate(rows, 1):
            gid, name, url = (r.get("group_id") or "").strip(), clean_name(r.get("name")), (r.get("url") or "").strip()
            if name != (r.get("name") or "").strip(): self._log(page, i, "name cleaned")           # req 44
            if not ID_RE.match(gid): errs.append((i, "bad_or_missing_id")); continue
            if gid in seen: errs.append((i, "duplicate_id")); continue
            if not name: errs.append((i, "empty_name")); continue
            if not URL_RE.match(url): errs.append((i, "bad_url")); continue
            seen.add(gid); ok.append((gid, page, name, url))
        if errs: self.db.commit(); return {"imported": 0, "errors": errs}           # req 42: all-or-nothing
        for gid, pg, name, url in ok:                                                # req 43: same name/diff id stays separate
            cur = self.db.execute("SELECT page FROM groups WHERE group_id=?", (gid,)).fetchone()
            if cur and cur["page"] != pg: errs.append((gid, "id_belongs_to_other_page"))      # req 40
            elif cur: self.db.execute("UPDATE groups SET name=?, url=? WHERE group_id=?", (name, url, gid))   # req 55: state/history kept
            else: self.db.execute("INSERT INTO groups(group_id,page,name,url) VALUES(?,?,?,?)", (gid, pg, name, url))
        if errs: self.db.rollback(); return {"imported": 0, "errors": errs}
        self.db.commit(); return {"imported": len(ok), "errors": []}

    def _log(self, page, row, what): self.db.execute("INSERT INTO import_log(ts,page,row,what) VALUES(?,?,?,?)", (self.clock(), page, row, what))

    def mark_join_pending(self, gid): self.db.execute("UPDATE groups SET state='join_pending' WHERE group_id=?", (gid,)); self.db.commit()

    # ---- results (req 137-141, 96)
    def record(self, gid, result, category=None, note="", shot=None, run_id="", mode="dry"):
        g = self.db.execute("SELECT * FROM groups WHERE group_id=?", (gid,)).fetchone()
        if not g: raise KeyError(gid)
        if result not in ("posted", "pending", "rejected", "uncertain", "failed", "dry_ok"): raise ValueError(result)
        if category and category not in CATEGORIES: raise ValueError(category)
        now = self.clock()
        self.db.execute("INSERT INTO attempts(ts,day,group_id,page,result,category,note,shot,run_id,mode) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (now, self.day(now), gid, g["page"], result, category, note, shot, run_id, mode))
        if mode == "dry" or result in ("failed", "dry_ok"):                      # a dry run changes no group state
            self.db.commit(); return
        if result == "rejected":
            n = g["reject_count"] + 1
            if n >= 2: self.db.execute("UPDATE groups SET state='blocked', reject_count=? WHERE group_id=?", (n, gid))              # req 140
            else: self.db.execute("UPDATE groups SET state='rejected_once', reject_count=?, retry_at=? WHERE group_id=?", (n, now + WEEK, gid))  # req 138
        elif result in ("posted", "pending"):
            self.db.execute("UPDATE groups SET state=? WHERE group_id=? AND state!='blocked'", ("posted" if result == "posted" else "pending", gid))
        elif result == "uncertain":
            self.db.execute("UPDATE groups SET state='uncertain', last_target_day=? WHERE group_id=?", (self.day(now), gid))   # req 96: out for today
        self.db.commit()

    def targetable(self, gid):
        """Req 46,47,53,96,138-140: may this group be targeted right now?"""
        g = self.db.execute("SELECT * FROM groups WHERE group_id=?", (gid,)).fetchone(); now = self.clock()
        if not g or g["state"] in ("blocked", "join_pending"): return False
        if g["state"] == "rejected_once": return bool(g["retry_at"]) and now >= g["retry_at"] and g["reject_count"] == 1    # req 139: one attempt after the week
        if self.db.execute("SELECT 1 FROM attempts WHERE group_id=? AND day=? AND result!='failed'", (gid, self.day(now))).fetchone(): return False  # req 53
        if g["state"] == "uncertain" and g["last_target_day"] == self.day(now): return False
        return True

    def order(self, page):
        """Req 52: rotate through the whole page list before repeating anyone (least recently targeted first)."""
        rows = self.db.execute("SELECT group_id, last_target_ts FROM groups WHERE page=? ORDER BY COALESCE(last_target_ts,0), group_id", (page,)).fetchall()
        return [r["group_id"] for r in rows if self.targetable(r["group_id"])]

    def pages(self):
        return [r["page"] for r in self.db.execute("SELECT DISTINCT page FROM groups ORDER BY page")]

    def due_groups(self, limit=9):
        """Req 52, 95: today's list, least recently targeted first, never a group that is out for the day."""
        out = []
        for p in self.pages():
            for gid in self.order(p):
                r = self.db.execute("SELECT group_id,page,name,url FROM groups WHERE group_id=?", (gid,)).fetchone()
                out.append(dict(r))
                if len(out) >= max(1, int(limit)):
                    return out
        return out

    def touch(self, gid): self.db.execute("UPDATE groups SET last_target_ts=? WHERE group_id=?", (self.clock(), gid)); self.db.commit()

    def mass_reject_today(self, threshold=3):
        n = self.db.execute("SELECT COUNT(DISTINCT group_id) c FROM attempts WHERE day=? AND result='rejected' AND mode='live'", (self.day(),)).fetchone()["c"]
        return n >= threshold                                                                  # req 142

    # ---- exports (req 48,49,141,56)
    def export(self, kind):
        states = ("posted", "pending") if kind == "accepted" else ("rejected_once", "blocked")
        return [dict(r) for r in self.db.execute(f"SELECT group_id,page,name,url,state FROM groups WHERE state IN ({','.join('?'*len(states))}) ORDER BY page,name", states)]

    def health(self, page):
        c = lambda q, *a: self.db.execute(q, a).fetchone()[0]
        return {"total": c("SELECT COUNT(*) FROM groups WHERE page=?", page), "blocked": c("SELECT COUNT(*) FROM groups WHERE page=? AND state='blocked'", page),
                "join_pending": c("SELECT COUNT(*) FROM groups WHERE page=? AND state='join_pending'", page),
                "dup_names": c("SELECT COUNT(*) FROM (SELECT name FROM groups WHERE page=? GROUP BY name HAVING COUNT(*)>1)", page)}

    def count_mismatch(self, page, joined_count):                                              # req 45
        return {"list": self.health(page)["total"], "joined": joined_count, "diff": self.health(page)["total"] - joined_count}

def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f: return list(csv.DictReader(f))
