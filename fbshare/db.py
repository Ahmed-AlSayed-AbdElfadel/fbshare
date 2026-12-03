"""SQLite state. Every write that matters is committed immediately (checkpoint after every step)."""
import sqlite3
import time
import unicodedata
from datetime import datetime, timedelta


_DIGITS = {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}
_DIGITS.update({ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")})


def norm_name(s: str) -> str:
    """Case, spacing, punctuation/emoji, Arabic diacritics (tashkeel), tatweel and Arabic-Indic digits are ignored; letters and digits are NOT."""
    s = unicodedata.normalize("NFKC", s or "")
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn" and ch != "ـ")
    s = s.translate(_DIGITS)
    # emoji / punctuation / symbols are ignored too: vision often drops them and the dialog may render them differently.
    s = "".join(ch if (ch.isspace() or unicodedata.category(ch)[0] in "LN") else " " for ch in s)
    return " ".join(s.casefold().split())


SCHEMA = """
CREATE TABLE IF NOT EXISTS groups(
  group_id TEXT PRIMARY KEY, page_id TEXT NOT NULL, name TEXT NOT NULL, name_norm TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active',      -- active | cooldown | pending | blacklisted | ambiguous
  reject_count INTEGER NOT NULL DEFAULT 0,
  retry_at REAL, last_posted_at REAL, post_count INTEGER NOT NULL DEFAULT 0,
  accepted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS shares(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, day TEXT, page_id TEXT, post_id TEXT,
  group_id TEXT, status TEXT,                -- attempting | posted | pending | rejected | failed | skipped_rules | blocked | unknown | skipped | dry_run
  session_id TEXT, note TEXT, shot TEXT, caption_hash TEXT, post_key TEXT);
CREATE INDEX IF NOT EXISTS ix_shares_gpd ON shares(group_id, page_id, day);
CREATE TABLE IF NOT EXISTS posts(post_id TEXT PRIMARY KEY, page_id TEXT, day TEXT, groups_assigned INTEGER, groups_done INTEGER DEFAULT 0, dead INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS runs(run_id TEXT PRIMARY KEY, day TEXT, profile TEXT, params TEXT);
CREATE TABLE IF NOT EXISTS quota(day TEXT, model TEXT, used INTEGER DEFAULT 0, PRIMARY KEY(day, model));
CREATE TABLE IF NOT EXISTS captions(day TEXT, hash TEXT, text TEXT, PRIMARY KEY(day, hash));
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
"""


class DB:
    def __init__(self, path=":memory:"):
        self.c = sqlite3.connect(path)
        self.c.row_factory = sqlite3.Row
        self.c.executescript(SCHEMA)
        try:                                   # older databases: add the post_key column (the post's URL) once
            self.c.execute("ALTER TABLE shares ADD COLUMN post_key TEXT")
        except sqlite3.OperationalError:
            pass
        self.c.commit()

    # ---- meta
    def get_meta(self, k, default=None):
        r = self.c.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return r["v"] if r else default

    def set_meta(self, k, v):
        self.c.execute("INSERT OR REPLACE INTO meta(k,v) VALUES(?,?)", (k, str(v)))
        self.c.commit()

    # ---- groups
    def import_groups(self, rows):
        """rows: dicts with group_id, page_id, name and an OPTIONAL status column (from the tracker sheet).
        A group belongs to ONE page. Duplicate names in a page => ambiguous.
        Status rules: a NEW row is imported only when status is empty/'active' (anything else is skipped). An EXISTING
        'active' row flips to 'hold' when the file says non-active; 'hold' flips back only when the file says 'active' -
        'hold' is the sheet's state. Program-set states (ambiguous, cooldown, rejections) are never resurrected by the file."""
        added = held = reactivated = skipped = 0
        for r in rows:
            gid = str(r["group_id"])
            sheet = (r.get("status") or "").strip().lower()
            ex = self.c.execute("SELECT page_id, status FROM groups WHERE group_id=?", (gid,)).fetchone()
            if ex and ex["page_id"] != r["page_id"]:
                raise ValueError(f"group {gid} already belongs to {ex['page_id']}")
            if ex is None:
                if sheet and sheet != "active":
                    skipped += 1
                    continue
                self.c.execute(
                    "INSERT OR IGNORE INTO groups(group_id,page_id,name,name_norm) VALUES(?,?,?,?)",
                    (gid, r["page_id"], r["name"], norm_name(r["name"])))
                added += self.c.execute("SELECT changes() n").fetchone()["n"]
            elif sheet and sheet != "active":
                if ex["status"] == "active":
                    self.c.execute("UPDATE groups SET status='hold' WHERE group_id=?", (gid,))
                    held += 1
            elif sheet == "active" and ex["status"] == "hold":
                self.c.execute("UPDATE groups SET status='active' WHERE group_id=?", (gid,))
                reactivated += 1
        # flag identical names (can't be told apart in the share dialog)
        self.c.execute("""UPDATE groups SET status='ambiguous' WHERE status='active' AND EXISTS
                          (SELECT 1 FROM groups g2 WHERE g2.page_id=groups.page_id AND g2.name_norm=groups.name_norm
                           AND g2.group_id<>groups.group_id)""")     # same normalized name inside ONE page (other pages do not matter)
        self.c.commit()
        return {"added": added, "held": held, "reactivated": reactivated, "skipped": skipped}

    def count_prefix(self, page_id, prefix_norm):
        """How many groups of this page (any status) have a normalized name starting with prefix_norm."""
        return sum(1 for r in self.c.execute("SELECT name_norm FROM groups WHERE page_id=?", (page_id,))
                   if r["name_norm"].startswith(prefix_norm))

    def group(self, gid):
        return self.c.execute("SELECT * FROM groups WHERE group_id=?", (gid,)).fetchone()

    def eligible_groups(self, page_id, now, day, cycle_days, post_key=None):
        """Groups that may receive a post from this page now. The 3-day rule and 'once a day' rule live here."""
        # release cooldowns whose week is over (retry once)
        self.c.execute("UPDATE groups SET status='active' WHERE status='cooldown' AND retry_at<=?", (now,))
        self.c.commit()
        cutoff = now - cycle_days * 86400 + 3600  # 1h tolerance so a cycle can't slip a day
        rows = self.c.execute(
            """SELECT g.* FROM groups g WHERE g.page_id=? AND g.status='active'
               AND (g.last_posted_at IS NULL OR g.last_posted_at<=?)
               AND NOT EXISTS (SELECT 1 FROM shares s WHERE s.group_id=g.group_id AND s.page_id=g.page_id
                               AND s.day=? AND s.status IN ('attempting','posted','pending','unknown'))
               AND NOT EXISTS (SELECT 1 FROM shares p WHERE p.group_id=g.group_id AND p.page_id=g.page_id AND ?<>'' AND p.post_key=?
                               AND p.status IN ('attempting','posted','pending','unknown'))
               ORDER BY COALESCE(g.last_posted_at,0) ASC""", (page_id, cutoff, day, post_key or "", post_key or "")).fetchall()
        return rows

    def post_already_shared(self, group_id, page_id, post_key, post_id):
        """EVER (any earlier run or day): was THIS post shared, or possibly shared, to THIS group? Counts attempting/posted/pending/unknown,
        so a crash or unclear result is never repeated. 'This post' = same post URL (post_key) or same planned post_id."""
        r = self.c.execute(
            "SELECT 1 FROM shares WHERE group_id=? AND page_id=? AND status IN ('attempting','posted','pending','unknown') "
            "AND (post_id=? OR (?<>'' AND post_key=?))", (group_id, page_id, post_id, post_key or "", post_key or "")).fetchone()
        return r is not None

    def already_shared_today(self, group_id, page_id, day):
        r = self.c.execute(
            "SELECT 1 FROM shares WHERE group_id=? AND page_id=? AND day=? AND status IN ('attempting','posted','pending','unknown')",
            (group_id, page_id, day)).fetchone()
        return r is not None

    def set_group_status(self, gid, status, retry_at=None):
        self.c.execute("UPDATE groups SET status=?, retry_at=? WHERE group_id=?", (status, retry_at, gid))
        self.c.commit()

    def record_rejection(self, gid, now, retry_days):
        g = self.group(gid)
        if g["reject_count"] >= 1:
            self.c.execute("UPDATE groups SET status='blacklisted', reject_count=reject_count+1, retry_at=NULL WHERE group_id=?", (gid,))
        else:
            self.c.execute("UPDATE groups SET status='cooldown', reject_count=1, retry_at=? WHERE group_id=?",
                           (now + retry_days * 86400, gid))
        self.c.commit()

    def record_posted(self, gid, now, pending=False):
        self.c.execute("UPDATE groups SET last_posted_at=?, post_count=post_count+1, accepted=?, status=?, "
                       "reject_count=CASE WHEN ? THEN reject_count ELSE 0 END WHERE group_id=?",
                       (now, 0 if pending else 1, "pending" if pending else "active", 1 if pending else 0, gid))      # a real success clears the strike
        self.c.commit()

    def resolve_pending(self, gid, outcome, now, retry_days):
        if outcome == "posted":
            self.c.execute("UPDATE groups SET status='active', accepted=1, reject_count=0 WHERE group_id=?", (gid,))
            self.c.commit()
        elif outcome == "rejected":
            self.record_rejection(gid, now, retry_days)

    def accepted_list(self):
        return [dict(r) for r in self.c.execute("SELECT group_id,page_id,name,post_count FROM groups WHERE accepted=1 ORDER BY page_id,name")]

    def rejected_list(self):
        return [dict(r) for r in self.c.execute(
            "SELECT group_id,page_id,name,status,reject_count,retry_at FROM groups WHERE reject_count>0 ORDER BY page_id,name")]

    # ---- shares log
    def add_share(self, ts, day, page, post, gid, status, session, note="", shot="", caption_hash="", post_key=""):
        cur = self.c.execute(
            "INSERT INTO shares(ts,day,page_id,post_id,group_id,status,session_id,note,shot,caption_hash,post_key) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (ts, day, page, post, gid, status, session, note, shot, caption_hash, post_key or ""))
        self.c.commit()
        return cur.lastrowid

    def mark_manual_share(self, gid, post_key, day, now):
        """Record a share Ahmed did by hand, so THIS post is never sent to THIS group again.
        Writes only a shares row. It does NOT touch groups.last_posted_at, so other posts to the group are not delayed."""
        g = self.group(gid)
        if not g:
            raise ValueError("unknown group id " + str(gid))
        if not post_key:
            raise ValueError("post URL is empty")
        if self.post_already_shared(gid, g["page_id"], post_key, "manual:" + day):
            return None                                     # already recorded
        return self.add_share(now, day, g["page_id"], "manual:" + day, gid, "posted", "manual",
                              note="manual share recorded by hand", post_key=post_key)

    def update_share(self, sid, status, note="", shot=None):
        if shot is None:
            self.c.execute("UPDATE shares SET status=?, note=? WHERE id=?", (status, note, sid))
        else:
            self.c.execute("UPDATE shares SET status=?, note=?, shot=? WHERE id=?", (status, note, shot, sid))
        self.c.commit()

    def recover_crashed(self):
        """Rows left 'attempting' by a crash: never re-post automatically. Mark 'unknown' (kept out of plans for the cycle)."""
        rows = self.c.execute("SELECT id, group_id FROM shares WHERE status='attempting'").fetchall()
        for r in rows:
            self.c.execute("UPDATE shares SET status='unknown', note='crash during share; verify manually' WHERE id=?", (r["id"],))
            self.c.execute("UPDATE groups SET last_posted_at=? WHERE group_id=?", (time.time(), r["group_id"]))
        self.c.commit()
        return [r["group_id"] for r in rows]

    def shares_last_hour(self, now):
        return self.c.execute("SELECT COUNT(*) n FROM shares WHERE ts>? AND status IN ('posted','pending','attempting','unknown')",
                              (now - 3600,)).fetchone()["n"]

    # ---- captions / quota / runs
    def caption_used(self, day, h):
        return self.c.execute("SELECT 1 FROM captions WHERE day=? AND hash=?", (day, h)).fetchone() is not None

    def caption_add(self, day, h, text=""):
        self.c.execute("INSERT OR IGNORE INTO captions(day,hash,text) VALUES(?,?,?)", (day, h, text))
        self.c.commit()

    def captions_today(self, day):
        return [r["text"] for r in self.c.execute("SELECT text FROM captions WHERE day=?", (day,))]

    def live_days(self):
        """Number of distinct days with at least one real (non dry-run) share: drives the ramp, not the calendar."""
        return self.c.execute("SELECT COUNT(DISTINCT day) n FROM shares WHERE status IN ('posted','pending','rejected','unknown')").fetchone()["n"]

    def pending_list(self):
        return [dict(r) for r in self.c.execute("SELECT group_id,page_id,name FROM groups WHERE status='pending' ORDER BY page_id,name")]

    def quota_used(self, day, model):
        r = self.c.execute("SELECT used FROM quota WHERE day=? AND model=?", (day, model)).fetchone()
        return r["used"] if r else 0

    def quota_inc(self, day, model):
        self.c.execute("INSERT INTO quota(day,model,used) VALUES(?,?,1) ON CONFLICT(day,model) DO UPDATE SET used=used+1", (day, model))
        self.c.commit()

    def add_run(self, run_id, day, profile, params):
        self.c.execute("INSERT OR REPLACE INTO runs(run_id,day,profile,params) VALUES(?,?,?,?)", (run_id, day, profile, params))
        self.c.commit()

    def recent_profiles(self, n):
        return [r["profile"] for r in self.c.execute("SELECT profile FROM runs ORDER BY rowid DESC LIMIT ?", (n,))]

    def last_run_params(self):
        r = self.c.execute("SELECT params FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
        return r["params"] if r else None
