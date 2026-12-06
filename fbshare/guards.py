"""Pure decision guards (no I/O). Req 20,21,114,151,152,153,154,155,157. Never loosen: only tighten."""
import json, os, re

CONF_MIN = 0.7
VISION_TIMEOUT_S = 40.0

class Refuse(Exception):
    def __init__(self, why): super().__init__(why); self.why = why

def conf_gate(conf, retried):
    """Req 151/114: <0.7 -> one retake, then stop that group. Returns 'ok'|'retake'|'stop'."""
    try: c = float(conf)
    except (TypeError, ValueError): c = -1.0
    if c != c or c >= 1.0000001: c = -1.0 if c != c else c
    if c >= CONF_MIN: return "ok"
    return "stop" if retried else "retake"

def post_click_allowed(conf, live_order):
    """Req 151: no Post click under 0.7; req 20: live only with a one-run explicit order."""
    if live_order is None: return False
    try: return float(conf) >= CONF_MIN
    except (TypeError, ValueError): return False

def norm(s):
    return " ".join((s or "").casefold().split())

def _two_reads(read_a, read_b, target_name, unreadable, mismatch_a, mismatch_b):
    """Two independent reads of the SAME element must both equal the target (same normalization).
    One comparison for every two-read guard, so the chip guard and the row guard cannot drift apart."""
    t = norm(target_name)
    a, b = norm(read_a), norm(read_b)
    if not a or not b: raise Refuse(unreadable)
    if a != t: raise Refuse(mismatch_a)
    if b != t: raise Refuse(mismatch_b)
    return True

def chip_guard(chip_text, search_text, target_name, chip_from_vision_text):
    """Req 152: two independent checks on the SELECTED chip, never the search box.
    Guard A: the chip text read in the chip region equals the target.
    Guard B: a second, separate read (other crop/model call) of the chip equals the target.
    Search text is passed only to prove we did NOT rely on it: if chip text == search text but != target, refuse."""
    return _two_reads(chip_text, chip_from_vision_text, target_name,
                      "chip_unreadable", "chip_mismatch_A", "chip_mismatch_B")

def row_guard(row_text, row_text_again, target_name):
    """Req 152 (copy 10): the group ROW decides which group is opened, never the text typed in the search field.
    Two reads of the row, from two fresh screenshots, must both equal the planned group name. Same comparison as
    chip_guard. This is what stops a wrong target on a UI that has no chip at all."""
    return _two_reads(row_text, row_text_again, target_name, "target_unreadable", "target_mismatch", "target_mismatch")

def row_matches(row_text, row_text_again, target_name):
    """Copy 19: the same comparison as `row_guard`, asked instead of raised, so a scan of several rows can move on to
    the next row without turning a different row into a failure. One normalization for both, so they cannot drift."""
    t = norm(target_name)
    a, b = norm(row_text), norm(row_text_again)
    return bool(a) and bool(b) and a == t and b == t


def shares_something(text, target_name):
    """Copy 19: does a read have any character in common with the planned name? Two reads that disagree with each
    other AND share nothing with the plan are two failed reads, not a row showing another group."""
    t = {c for c in norm(target_name) if not c.isspace()}
    s = {c for c in norm(text or "") if not c.isspace()}
    return bool(t & s)


def field_has_name(field_text, target_name):
    """Copy 24: does the search field hold the planned name, or most of it? A field that is empty, or that holds
    something else (a link, another group's name), is not a field the rows can be read from.

    The test is containment of the whole name, or a read that is at least 60% of the name and sits inside it, so a
    truncated read of a long Arabic name still counts while a link or a different group never does."""
    f, n = norm(field_text), norm(target_name)
    if not f or not n:
        return False
    if f == n or n in f:
        return True
    return len(f) >= max(4, int(len(n) * 0.6)) and f in n


def stable(region_a, region_b):
    """Req 155/156: compare ONLY the work-area signature (share dialog + target); video areas are excluded by the caller.
    Inputs are hashes (or any equal-comparable signature) of the work-area crop in two shots 1-2 s apart."""
    return region_a is not None and region_a == region_b

def stability_decision(sig1, sig2, requeried):
    """Req 157: one retake max, then 'uncertain' and skip the group for the day."""
    if stable(sig1, sig2): return "ask"
    return "uncertain_skip" if requeried else "retake"

def vision_call_ok(elapsed_s, slow_count):
    """Req 154: a call over 40 s is a failure; repeated slowness stops the session. Returns (ok, stop_session)."""
    ok = elapsed_s <= VISION_TIMEOUT_S
    return ok, (not ok and slow_count + 1 >= 2)

BAD_FILE = "autostart_live.flag"
def forbid_autostart(root):
    """Req 21/153: refuse to run if the flag exists, and never create it."""
    if os.path.exists(os.path.join(root, BAD_FILE)):
        raise Refuse("autostart_live.flag exists")

SECRET_RE = re.compile(r"(AIza[0-9A-Za-z_\-]{20,}|\b\d{8,10}:[A-Za-z0-9_\-]{30,}\b|[A-Fa-f0-9]{64})")
def scrub(text):
    """Req 17: no key/token in logs or reports."""
    return SECRET_RE.sub("[REDACTED]", text or "")

def validate_order(order, now, last_id, used_ids):
    """Req 20/153: a live order is signed (verified elsewhere), single-use, has an expiry, names one run. Dry is default."""
    if not isinstance(order, dict): raise Refuse("order_malformed")
    for k in ("id", "exp", "kind", "run_for"):
        if k not in order: raise Refuse("order_missing_" + k)
    if order["id"] in used_ids or order["id"] <= last_id: raise Refuse("order_replayed")
    if now > order["exp"]: raise Refuse("order_expired")
    return order["kind"] == "live"
