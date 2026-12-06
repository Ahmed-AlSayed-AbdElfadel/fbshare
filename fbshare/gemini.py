"""Real Gemini call (req 107-122). One HTTP request with two images and one question, strict JSON back.
The key comes from secrets_store (DPAPI file or env); it is never logged, printed or put in an error message."""
import base64
import io
import json
import time
import urllib.error
import urllib.request

from . import appsettings, guards, secrets_store
from .appsettings import resolve_model, with_model_ids          # copy 18: the one place a model name becomes an id
from .vision import VisionStop, parse_reply

URL = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s"


PROMPT = (
    "You are looking at a screenshot of a desktop browser. Image 1 is the current screen. "
    "Image 2 is a small reference picture of the exact control to find. "
    "Find the control named '{target}' in image 1. Answer with ONE json object and nothing else: "
    '{{"element": "<short name>", "x": <int pixel x in image 1>, "y": <int pixel y in image 1>, '
    '"confidence": <0..1>, "match": <true|false>}}. '
    "Use match=false and confidence 0 if the screen does not show that control, or if the screen shows a "
    "login page, a checkpoint, a captcha or a restriction notice. Never guess a position."
)


def _jpeg_b64(img, width=1280, quality=80):
    from PIL import Image
    if isinstance(img, (bytes, bytearray)):
        return base64.b64encode(bytes(img)).decode("ascii")
    im = img.convert("RGB")
    if im.size[0] > width:
        im = im.resize((width, int(round(im.size[1] * width / float(im.size[0])))))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def body(snapshot_b64, anchor_b64, target):
    return {"contents": [{"parts": [
        {"text": PROMPT.format(target=target)},
        {"inline_data": {"mime_type": "image/jpeg", "data": snapshot_b64}},
        {"inline_data": {"mime_type": "image/jpeg", "data": anchor_b64}},
    ]}], "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}


def text_of(reply):
    try:
        return reply["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError):
        raise VisionStop("reply_empty")


class HttpError(RuntimeError):
    """An HTTP answer that was not 200. The code is kept as an attribute so the vision log can name the status without
    parsing the message, and the message still reads http_404 for anything that only looks at text."""

    def __init__(self, code):
        RuntimeError.__init__(self, "http_%s" % code)
        self.status = int(code)


def http_post(url, payload, timeout_s, opener=None):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    opener = opener or urllib.request.urlopen
    try:
        with opener(req, timeout=timeout_s) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise HttpError(e.code)
    except (urllib.error.URLError, TimeoutError, OSError):
        raise TimeoutError("vision_timeout")


class HttpVision:
    """The transport the laptop passes into vision.Vision. Keys never appear in exceptions or logs."""

    def __init__(self, key=None, opener=None, url=URL, ids=None):
        self.key = key
        self.opener = opener
        self.url = url
        self.ids = ids or appsettings.DEFAULTS["model_ids"]

    def _key(self):
        if self.key:
            return self.key
        k = secrets_store.load_key()
        if not k:
            raise RuntimeError("no_gemini_key")
        return k

    def __call__(self, model, snapshot, anchor, target, timeout_s=40.0):
        payload = body(_jpeg_b64(snapshot), _jpeg_b64(anchor, width=480), target)
        t0 = time.monotonic()
        reply = http_post(self.url % (resolve_model(model, self.ids), self._key()), payload, timeout_s, self.opener)
        elapsed = time.monotonic() - t0
        txt = text_of(reply)
        parse_reply(txt)                      # validate here too: a bad reply is never returned as data
        if elapsed > float(timeout_s):
            raise TimeoutError("vision_timeout")
        return txt


class HttpClassify:
    """The text-only transport (copy 17): one question about the screen, a short text answer, no coordinates. This is
    what a "which kind of post is this" question needs; the control protocol in HttpVision demands an x/y and a match
    flag for something that has neither."""

    def __init__(self, key=None, opener=None, url=URL, ids=None):
        self.key = key
        self.opener = opener
        self.url = url
        self.ids = ids or appsettings.DEFAULTS["model_ids"]

    def _key(self):
        if self.key:
            return self.key
        k = secrets_store.load_key()
        if not k:
            raise RuntimeError("no_gemini_key")
        return k

    def __call__(self, model, snapshot, question, timeout_s=40.0):
        return classify(snapshot, question, resolve_model(model, self.ids), key=self._key(),
                        opener=self.opener, timeout_s=timeout_s)


CHECK_PROMPT = "Answer with the single word OK and nothing else."


def _clean(text):
    return guards.scrub(str(text or ""))[:120]


def check_model(model, key, timeout_s=15, opener=None):
    """Read-only model access check: one tiny text call, no image, no click. Tells us whether the id really works
    with this key before a run starts (never guessed, never silently swapped)."""
    payload = {"contents": [{"parts": [{"text": CHECK_PROMPT}]}],
               "generationConfig": {"maxOutputTokens": 8, "temperature": 0}}
    try:
        reply = http_post(URL % (model, key), payload, timeout_s, opener)
        txt = text_of(reply).strip()
        return {"model": model, "ok": bool(txt), "reply": _clean(txt), "error": ""}
    except Exception as e:
        msg = getattr(e, "args", [""])[0] if getattr(e, "args", None) else type(e).__name__
        return {"model": model, "ok": False, "reply": "", "error": _clean(msg)}


def check_models(cfg, key=None, opener=None):
    """Both configured ids, in order. ok means at least the primary answered; the caller decides what a fallback-only result means."""
    key = key or secrets_store.load_key()
    if not key:
        return {"ok": False, "rows": [], "error": "no_gemini_key"}
    names = cfg.get("models") or {}
    ids = [resolve_model(names.get("primary") or "flash", cfg.get("model_ids")),          # copy 18: the same mapping
           resolve_model(names.get("fallback") or "flash-lite", cfg.get("model_ids"))]
    rows = [check_model(m, key, opener=opener) for m in ids]
    return {"ok": bool(rows and rows[0]["ok"]), "rows": rows, "error": ""}


def classify(snapshot, question, model, key=None, opener=None, timeout_s=40.0):
    """One read-only look: a short text answer about the current screen (used for the login-page check).
    No coordinates, no clicking."""
    key = key or secrets_store.load_key()
    if not key:
        raise RuntimeError("no_gemini_key")
    payload = {"contents": [{"parts": [{"text": question},
                                      {"inline_data": {"mime_type": "image/jpeg", "data": _jpeg_b64(snapshot)}}]}],
               "generationConfig": {"temperature": 0, "maxOutputTokens": 40}}
    return _clean(text_of(http_post(URL % (model, key), payload, timeout_s, opener)))


def error_is_secret(text):
    return guards.scrub(text) != (text or "")
