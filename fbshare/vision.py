"""Vision client logic (req 107-122, 151, 154). Transport is injected: the laptop passes the real Gemini call, tests pass fakes.
Reply format is fixed JSON: {"element": str, "x": int, "y": int, "confidence": float, "match": bool}."""
import json, time
from . import appsettings, guards

class VisionStop(Exception):
    def __init__(self, why): super().__init__(why); self.why = why

FIELDS = ("element", "x", "y", "confidence", "match")

def err_fields(e):
    """Copy 18: the log row's failure fields, a scrubbed `error` and, when the transport knows it, the HTTP `status`."""
    out = {"error": err_text(e)}
    status = getattr(e, "status", None)
    if isinstance(status, int):
        out["status"] = status
    return out


def err_text(e):
    """Copy 18: the failure as it should appear in a log row, the type and a short message, scrubbed of anything
    key-shaped. `vision_failing` used to say only that something failed four times."""
    return guards.scrub("%s: %s" % (type(e).__name__, str(e)[:120]))[:160]


def parse_reply(text):
    """Req 113: strict, machine-checkable. Anything else = invalid (never guessed)."""
    try: d = json.loads(text)
    except Exception: raise VisionStop("reply_not_json")
    if not isinstance(d, dict) or any(k not in d for k in FIELDS): raise VisionStop("reply_missing_fields")
    try: d["confidence"] = float(d["confidence"]); d["x"] = int(d["x"]); d["y"] = int(d["y"])
    except (TypeError, ValueError): raise VisionStop("reply_bad_types")
    if not (0.0 <= d["confidence"] <= 1.0) or not isinstance(d["match"], bool): raise VisionStop("reply_out_of_range")
    return d

class Vision:
    def __init__(self, call, settings, clock=time.monotonic, log=None, text_call=None):
        self.call, self.s, self.clock = call, settings, clock
        self.text_call = text_call            # copy 17: the text-only transport, for questions with no control
        self.models = {k: appsettings.resolve_model(v, self.s.get("model_ids"))                                  # copy 18
                       for k, v in (self.s.get("models") or {}).items()}
        self.log = log if log is not None else []
        self.session_calls = 0; self.day_calls = 0; self.primary_used = 0; self.slow = 0; self.errors = 0

    def _model(self):
        lim = self.s["vision_limits"]
        if self.primary_used >= lim["per_day"] * lim["base_model_switch_pct"] / 100 or self.errors >= 2: return self.models["fallback"]   # req 111
        return self.models["primary"]

    def classify(self, snapshot, question):
        """Copy 17: one question about the screen, answered in words. No control is located, so nothing here can answer
        `anchor_mismatch`; the only failures are a timeout, a limit or a transport error, and those stop the group.

        With no `text_call` (tests, and any older transport) it falls back to the control protocol and returns the
        `element` text, which is what a classification prompt puts its answer in."""
        if self.text_call is None:
            return self.ask(snapshot, snapshot, question, require_match=False).get("element", "")
        if snapshot is None or not question:
            raise VisionStop("missing_input")
        lim = self.s["vision_limits"]; retried = False
        while True:
            if self.session_calls >= lim["per_session"] or self.day_calls >= lim["per_day"]:
                raise VisionStop("vision_limit")
            model = self._model(); t0 = self.clock()
            raw = None; err = ""; extra = {}
            try:
                raw = self.text_call(model, snapshot, question, self.s["vision_call_timeout_s"])
            except TimeoutError:
                err = "timeout"
            except Exception as e:
                self.errors += 1
                extra = err_fields(e); err = extra.pop("error")
            el = self.clock() - t0
            self.session_calls += 1; self.day_calls += 1
            self.primary_used += model == self.models["primary"]
            ok, stop = guards.vision_call_ok(el, self.slow)
            self.log.append({"model": model, "elapsed_s": round(el, 3), "target": question[:60], "ok": ok})
            if err:
                self.log[-1]["error"] = err                                                                    # copy 18
                self.log[-1].update(extra)
            if not ok:
                self.slow += 1
                self.log[-1].setdefault("error", "slow_call")
                if stop:
                    raise VisionStop("vision_too_slow")
                raw = None
            if raw is None:
                self.errors += 1
                if self.errors >= 4:
                    raise VisionStop("vision_failing")
                if not retried:
                    retried = True
                    continue
                raise VisionStop("vision_no_answer")
            self.errors = max(0, self.errors - 1) if ok else self.errors
            self.log[-1]["answer"] = str(raw)[:60]
            return str(raw)

    def ask(self, snapshot, anchor, target, take_snapshot=None, require_match=True):
        """snapshot/anchor/target are all three required (req 112). One retake max on low confidence (114/151). Returns dict or raises VisionStop."""
        if snapshot is None or anchor is None or not target: raise VisionStop("missing_input")          # req 112, 115
        lim = self.s["vision_limits"]; retried = False
        while True:
            if self.session_calls >= lim["per_session"] or self.day_calls >= lim["per_day"]: raise VisionStop("vision_limit")   # req 120
            model = self._model(); t0 = self.clock()
            raw = None; err = ""; extra = {}
            try: raw = self.call(model, snapshot, anchor, target, self.s["vision_call_timeout_s"])
            except TimeoutError: err = "timeout"
            except Exception as e: self.errors += 1; extra = err_fields(e); err = extra.pop("error")
            el = self.clock() - t0
            self.session_calls += 1; self.day_calls += 1; self.primary_used += model == self.models["primary"]
            ok, stop = guards.vision_call_ok(el, self.slow)
            self.log.append({"model": model, "elapsed_s": round(el, 3), "target": target, "ok": ok})            # req 154: time of every call logged
            if err:
                self.log[-1]["error"] = err                                                                    # copy 18
                self.log[-1].update(extra)
            if not ok:
                self.slow += 1
                self.log[-1].setdefault("error", "slow_call")
                if stop: raise VisionStop("vision_too_slow")
                raw = None                                                                                    # over 40 s: result is not trusted
            if raw is None:
                self.errors += 1
                if self.errors >= 4: raise VisionStop("vision_failing")                                       # req 120
                if not retried: retried = True; snapshot = take_snapshot() if take_snapshot else snapshot; continue
                raise VisionStop("vision_no_answer")
            self.errors = max(0, self.errors - 1) if ok else self.errors
            try:
                d = parse_reply(raw)
            except VisionStop as e:
                self.log[-1]["error"] = "reply:" + e.why                                                       # copy 18
                raise
            gate = guards.conf_gate(d["confidence"], retried)
            self.log[-1].update({"conf": d["confidence"], "match": d["match"], "decision": gate})              # req 118
            # req 109, 117. `require_match=False` is for a question about what is on the screen (copy 17): a
            # classification has no control to locate, so the model's `match` field says nothing there and must not
            # stop the group.
            if require_match and not d["match"]: raise VisionStop("anchor_mismatch")
            if gate == "ok": return d
            if gate == "stop": raise VisionStop("low_confidence")
            retried = True; snapshot = take_snapshot() if take_snapshot else snapshot

def fresh_for_click(snapshot_ts, now, max_age_s=3.0):
    """Req 115: a click may use only a snapshot taken moments ago."""
    return (now - snapshot_ts) <= max_age_s

def run_screen_test(vision_ask, cases):
    """Req 121: 20 known screens, all must pass. cases: [{id, snapshot, anchor, target, expect_match, expect_box}]."""
    rows = []
    for c in cases:
        try: d = vision_ask(c["snapshot"], c["anchor"], c["target"]); got, pt = True, (d["x"], d["y"])
        except VisionStop as e: got, pt = False, None
        ok = got == c["expect_match"] and (not got or _in(pt, c["expect_box"]))
        rows.append({"id": c["id"], "expected": c["expect_match"], "actual": got, "point": pt, "pass": ok})
    return {"n": len(rows), "passed": sum(r["pass"] for r in rows), "all_pass": all(r["pass"] for r in rows) and len(rows) >= 20, "rows": rows}

def _in(p, b): return b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3]
