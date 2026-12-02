"""Gemini vision with model fallback, internal RPM limiter and per-model daily quota (resets at midnight Pacific).
Never clicks blind: if every model is out or errors, VisionUnavailable stops the run."""
import base64
import json
import re
import time
from collections import deque
from datetime import datetime
try:
    from zoneinfo import ZoneInfo
except ImportError:           # pragma: no cover
    ZoneInfo = None
from datetime import timezone, timedelta


class VisionUnavailable(Exception):
    pass


class RateLimiter:
    def __init__(self, rpm, clock=time.time, sleep=time.sleep):
        self.rpm, self.clock, self.sleep = rpm, clock, sleep
        self.t = deque()

    def wait(self):
        while True:
            now = self.clock()
            while self.t and now - self.t[0] >= 60:
                self.t.popleft()
            if len(self.t) < self.rpm:
                self.t.append(now)
                return
            self.sleep(max(0.05, 60 - (now - self.t[0])))


PROMPT = """You look at ONE screenshot of Facebook in Chrome and help a program click. Reply with JSON only:
{"page_state":"normal|login|blocked|checkpoint|rules_popup|pending_notice|declined|session_expired",
 "found":true|false,"x":int,"y":int,"w":int,"h":int,"confidence":0..1,"text":"string","banner":true|false}
banner = true if a notification/message pop-up or banner is visible anywhere.
w,h = width and height of the requested element on the same grid (optional, 0 if unknown).
x,y are on a 0-1000 grid over THIS image (x: 0=left edge, 1000=right edge; y: 0=top edge, 1000=bottom edge) at the centre of the requested element.
For read tasks, put the exact text in "text". Never guess: if you are not sure, found=false and confidence low.
page_state is ALWAYS required: login = a login form; blocked = 'temporarily blocked' or restriction message;
checkpoint = identity/security check; rules_popup = group rules or membership questions; pending_notice = post awaiting admin approval;
declined = post declined or removed by admin; session_expired = logged-out notice.
TASK: """


def parse_json(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no json")
    d = json.loads(m.group(0))
    d.setdefault("page_state", "normal")
    d["found"] = bool(d.get("found", False))
    d["banner"] = bool(d.get("banner", False))
    for k in ("w", "h"):                      # optional element size; invalid -> dropped
        try:
            v = float(d.get(k, 0))
            if 0 < v <= 1000:
                d[k] = v
            else:
                d.pop(k, None)
        except (TypeError, ValueError):
            d.pop(k, None)
    try:
        d["confidence"] = max(0.0, min(1.0, float(d.get("confidence", 0.0))))
        if d["found"]:
            d["x"], d["y"] = int(float(d["x"])), int(float(d["y"]))
            if not (0 <= d["x"] <= 1000 and 0 <= d["y"] <= 1000):
                raise ValueError("coordinates off grid")
    except (TypeError, ValueError, KeyError):
        raise ValueError("bad model json")
    d["text"] = str(d.get("text", ""))
    return d


class GeminiVision:
    def __init__(self, db, settings, key_getter, http=None, clock=time.time, sleep=time.sleep):
        self.db, self.s, self.key_getter = db, settings, key_getter
        self.http = http or self._urllib
        self.clock, self.sleep = clock, sleep
        self.limiter = RateLimiter(settings.vision_rpm_internal, clock, sleep)
        self.failures = {}
        self.calls = 0

    def qday(self):
        try:
            tz = ZoneInfo(self.s.quota_tz)
        except Exception:      # tzdata missing on Windows: fall back to fixed UTC-8 (pip install tzdata fixes it)
            tz = timezone(timedelta(hours=-8))
        return datetime.fromtimestamp(self.clock(), tz).strftime("%Y-%m-%d")

    def _urllib(self, url, headers, body, timeout=40):
        import urllib.request, urllib.error
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def _keys(self):
        k = self.key_getter()
        if not k:
            return []
        return k if isinstance(k, (list, tuple)) else [k]

    def _usable(self, keys):
        """(key_index, model) pairs in priority order. A model that failed twice is re-probed after a cooldown;
        one that hit 429 is skipped until the quota day rolls over. Quotas count per key (= per project) and model."""
        day, now = self.qday(), self.clock()
        out = []
        for m in self.s.models:
            for ki in range(len(keys)):
                name = f"{m['id']}#k{ki}"
                if self.db.quota_used(day, name) >= m["rpd"] * self.s.quota_switch_ratio:
                    continue
                f = self.failures.get(name)
                if f:
                    if f["until"] is None or now < f["until"]:
                        continue
                out.append((ki, m, name))
        return out

    def _fail(self, name, hard=False):
        f = self.failures.get(name, {"n": 0, "until": 0})
        f["n"] += 1
        if hard:
            f["until"] = None                        # quota hit: out for the rest of the quota day
        elif f["n"] >= 2:
            f["until"] = self.clock() + 3600         # two failures: out for 60 min, then re-probe
        self.failures[name] = f

    def ask(self, jpeg: bytes, task: str):
        day = self.qday()
        if getattr(self, "_fday", None) != day:      # failures reset when the quota day rolls over
            self.failures, self._fday = {}, day
        keys = self._keys()
        if not keys:
            raise VisionUnavailable("no API key configured")
        pairs = self._usable(keys)
        if not pairs:
            raise VisionUnavailable("all models exhausted or failing")
        t0 = time.time()
        for ki, m, name in pairs:
            for attempt in (1, 2):
                if time.time() - t0 > 120:          # a share dialog must never sit open for minutes on a flaky model
                    raise VisionUnavailable("vision deadline (120 s) exceeded")
                self.limiter.wait()
                body = json.dumps({
                    "contents": [{"parts": [{"text": PROMPT + task},
                                            {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()}}]}],
                    "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
                }).encode()
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{m['id']}:generateContent"
                try:
                    status, txt = self.http(url, {"Content-Type": "application/json", "x-goog-api-key": keys[ki]}, body)
                except Exception:
                    status, txt = 0, ""
                self.calls += 1
                self.db.quota_inc(day, name)
                if status == 200:
                    try:
                        data = json.loads(txt)
                        text = data["candidates"][0]["content"]["parts"][0]["text"]
                        res = parse_json(text)
                        self.failures.pop(name, None)
                        res["model"] = m["id"]
                        return res
                    except Exception:
                        status = -1
                if status == 429:
                    self._fail(name, hard=True)
                    break
                self._fail(name)
                if attempt == 1:
                    self.sleep(2 + attempt)          # one retry, never instant
        raise VisionUnavailable("vision failed on every model")
