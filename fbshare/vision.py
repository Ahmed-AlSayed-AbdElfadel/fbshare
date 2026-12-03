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


def _us_dst(utc):
    """True while US daylight saving time is in force (second Sunday of March 02:00 local to first Sunday of November 02:00 local),
    judged for the Pacific zone. Used only when tzdata is missing."""
    y = utc.year
    def nth_sunday(month, n):
        d = datetime(y, month, 1, tzinfo=timezone.utc)
        d += timedelta(days=(6 - d.weekday()) % 7 + 7 * (n - 1))
        return d
    start = nth_sunday(3, 2).replace(hour=10)         # 02:00 PST = 10:00 UTC
    end = nth_sunday(11, 1).replace(hour=9)           # 02:00 PDT = 09:00 UTC
    return start <= utc < end


def quota_day(ts, tzname):
    """The Gemini quota day (resets at local midnight in tzname) for an epoch timestamp. Same rule for the vision limiter and the daily summary."""
    try:
        return datetime.fromtimestamp(ts, ZoneInfo(tzname)).strftime("%Y-%m-%d")
    except Exception:      # tzdata missing on Windows: Pacific rule computed by hand (UTC-8, UTC-7 in summer)
        utc = datetime.fromtimestamp(ts, timezone.utc)
        return (utc + timedelta(hours=-7 if _us_dst(utc) else -8)).strftime("%Y-%m-%d")


class VisionUnavailable(Exception):
    pass


class RateLimiter:
    def __init__(self, rpm, clock=time.time, sleep=time.sleep):
        self.rpm, self.clock, self.sleep = rpm, clock, sleep
        self.t = deque()
        self.on_wait = None               # callback(seconds, reason) when a wait was long enough to look like a freeze
        self.note_after = 8.0

    def wait(self):
        slept = 0.0
        while True:
            now = self.clock()
            while self.t and now - self.t[0] >= 60:
                self.t.popleft()
            if len(self.t) < self.rpm:
                self.t.append(now)
                if slept >= self.note_after and self.on_wait:
                    try:
                        self.on_wait(slept, "rate limit: %d Gemini calls per minute, waiting for the oldest to age out" % self.rpm)
                    except Exception:
                        pass
                return
            d = max(0.05, 60 - (now - self.t[0]))
            slept += d
            self.sleep(d)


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
    except (TypeError, ValueError):
        raise ValueError("bad model json")
    if d.get("x") is None or d.get("y") is None:      # x,y matter only for tasks that click; a read task may omit them: None
        d["x"] = d["y"] = None
    elif d["found"]:                                  # present but invalid or off the grid is still rejected, never clicked
        try:
            d["x"], d["y"] = int(float(d["x"])), int(float(d["y"]))
            if not (0 <= d["x"] <= 1000 and 0 <= d["y"] <= 1000):
                raise ValueError("coordinates off grid")
        except (TypeError, ValueError):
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
        self.on_wait = None               # optional callback(seconds, reason): long waits (limiter, slow reply) so stillness is explained
        self.limiter.on_wait = lambda sec, why: self._wait_note(sec, why)
        self.limiter.note_after = getattr(settings, "wait_note_seconds", 8.0)
        self.on_exchange = None           # optional callback(task, prompt_text, reply_text, model, ok): the Gemini chat transcript. Never allowed to break a call
        self.last_errors = []             # (model, HTTP status, short error text) of failed tries: shown when vision gives up; never the key or the image

    def qday(self):
        return quota_day(self.clock(), self.s.quota_tz)

    def _urllib(self, url, headers, body, timeout=None):
        timeout = timeout or getattr(self.s, "vision_http_timeout", 25.0)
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

    @staticmethod
    def _short(txt, keys, n=160):
        t = " ".join(str(txt or "").split())
        for k in keys:
            if k:
                t = t.replace(k, "***")
        m = re.search(r'"message"\s*:\s*"([^"]{1,%d})' % n, t)
        return (m.group(1) if m else t[:n])

    def error_summary(self, max_items=4):
        seen, out = set(), []
        for mid, st, msg in self.last_errors:
            if (mid, st) in seen:
                continue
            seen.add((mid, st))
            out.append(f"{mid}: HTTP {st}: {msg}")
        return " | ".join(out[:max_items]) or "no details"

    def probe(self, key, model_id):
        """Text-only ping for the vision-test command. Returns (status, short text). No image, no clicking."""
        body = json.dumps({"contents": [{"parts": [{"text": "Reply with the JSON {\"ok\": true}"}]}],
                           "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}).encode()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent"
        try:
            status, txt = self.http(url, {"Content-Type": "application/json", "x-goog-api-key": key}, body)
        except Exception as ex:
            return 0, "network error: " + type(ex).__name__
        return status, self._short(txt, [key]) if status != 200 else "OK"

    context = ""        # rolling text memory of the last few program steps, set by the driver; background only

    def _context(self):
        c = (getattr(self, "context", "") or "").strip()
        if not c:
            return ""
        return ("\n\nBackground only (what the program did in the last steps; the screenshot is the only truth, never copy a coordinate from here "
                "and never change the JSON answer format because of it): " + c[:400])

    def _wait_note(self, sec, why):
        cb = self.on_wait
        if cb is None:
            return
        try:
            cb(sec, why)
        except Exception:
            pass

    def _emit(self, task, ptext, reply, model, ok):
        cb = self.on_exchange
        if cb is None:
            return
        try:
            cb(task, ptext, reply, model, ok)
        except Exception:
            pass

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
        self.last_errors = []
        for ki, m, name in pairs:
            for attempt in (1, 2):
                limit = getattr(self.s, "vision_deadline_seconds", 90.0)
                if time.time() - t0 > limit:          # a share dialog must never sit open for minutes on a flaky model
                    raise VisionUnavailable("vision deadline (%d s) exceeded" % limit)
                self.limiter.wait()
                ptext = PROMPT + task + self._context()
                body = json.dumps({
                    "contents": [{"parts": [{"text": ptext},
                                            {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()}}]}],
                    "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
                }).encode()
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{m['id']}:generateContent"
                t_http = self.clock()
                try:
                    status, txt = self.http(url, {"Content-Type": "application/json", "x-goog-api-key": keys[ki]}, body)
                except Exception as ex:
                    status, txt = 0, "network error: " + type(ex).__name__
                took = self.clock() - t_http
                if took >= getattr(self.s, "wait_note_seconds", 8.0):
                    self._wait_note(took, "Gemini answered slowly (%s, HTTP %s)" % (m["id"], status))
                self.calls += 1
                self.db.quota_inc(day, name)
                if status == 200:
                    try:
                        data = json.loads(txt)
                        text = data["candidates"][0]["content"]["parts"][0]["text"]
                        res = parse_json(text)
                        self.failures.pop(name, None)
                        res["model"] = m["id"]
                        self._emit(task, ptext, text, m["id"], True)
                        return res
                    except Exception:
                        status = -1
                self.last_errors.append((m["id"], status, self._short(txt, keys)))
                self._emit(task, ptext, "HTTP %s: %s" % (status, self._short(txt, keys)), m["id"], False)
                if status == 429:
                    self._fail(name, hard=True)
                    break
                self._fail(name)
                if status == 0:                      # timeout / network error: a second try on the same model wastes up to 25 s, move on
                    break
                if attempt == 1:
                    self.sleep(2 + attempt)          # one retry, never instant
        raise VisionUnavailable("vision failed on every model: " + self.error_summary())
