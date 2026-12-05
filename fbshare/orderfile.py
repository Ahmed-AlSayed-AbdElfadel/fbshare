"""A live run needs one signed, single-use, expiring order (req 20, 21, 153).
Dry is the default and needs no order. An order is a small JSON envelope signed with Ed25519 by the key holder;
the laptop only ever holds the public key, so it can check an order and can never make one.
Format: {"alg":"ed25519","body":{id,exp,kind,run_for,max_groups},"sig":hex}
Signed message: MAGIC + canonical JSON of body (sorted keys, no spaces)."""
import json
import os
import time

from . import guards, signing

MAGIC = b"fbshare-order-v1\n"
STATE = os.path.join("logs", "live_order_state.json")
ORDER_KEYS = ("order_key.pub", signing.KEY_FILE)      # order key first, then the release key


def canon(body):
    return MAGIC + json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def pubkey(root):
    for name in ORDER_KEYS:
        try:
            v = open(os.path.join(root, name), encoding="utf-8").read().strip().lower()
        except OSError:
            continue
        if len(v) == 64 and all(c in "0123456789abcdef" for c in v):
            return v
    return None


def parse(path, pub):
    """Read and check one order file. Raises guards.Refuse with a short reason. Never guesses."""
    try:
        doc = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        raise guards.Refuse("order_unreadable")
    if not isinstance(doc, dict) or doc.get("alg") != "ed25519":
        raise guards.Refuse("order_malformed")
    body, sig = doc.get("body"), doc.get("sig")
    if not isinstance(body, dict) or not isinstance(sig, str):
        raise guards.Refuse("order_malformed")
    if not pub:
        raise guards.Refuse("order_no_public_key")
    try:
        ok = signing.verify(bytes.fromhex(pub), canon(body), bytes.fromhex(sig))
    except ValueError:
        raise guards.Refuse("order_bad_signature")
    if not ok:
        raise guards.Refuse("order_bad_signature")
    if body.get("kind") != "live":
        raise guards.Refuse("order_not_live")
    return body


def state_path(root):
    return os.path.join(root, STATE)


def load_state(root):
    try:
        d = json.load(open(state_path(root), encoding="utf-8"))
    except (OSError, ValueError):
        return {"last_id": 0, "used": []}
    if not isinstance(d, dict):
        return {"last_id": 0, "used": []}
    d.setdefault("last_id", 0)
    d.setdefault("used", [])
    return d


def check(root, path, now=None, pub=None):
    """Full check before a live run: signature, kind, expiry, not replayed. Returns the body."""
    now = time.time() if now is None else now
    body = parse(path, pub if pub is not None else pubkey(root))
    st = load_state(root)
    guards.validate_order(body, now, st["last_id"], set(st["used"]))      # raises guards.Refuse
    return body


def consume(root, body):
    """Burn the order id before the first click, so a crash cannot replay it (req 153). Atomic replace."""
    st = load_state(root)
    st["used"] = (st["used"] + [body["id"]])[-50:]
    st["last_id"] = max(st["last_id"], body["id"])
    p = state_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)
    return st


def make_body(oid, kind="live", ttl=3600, run_for="run-1", max_groups=1, now=None):
    """Publisher side only (kept here so the format has one home)."""
    return {"id": int(oid), "exp": int(now or time.time()) + int(ttl), "kind": kind,
            "run_for": str(run_for), "max_groups": int(max_groups)}
