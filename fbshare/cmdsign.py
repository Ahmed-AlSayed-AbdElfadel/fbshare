"""Publisher tool for bridge commands. Runs on the SERVER side only; the private command key never goes on the laptop, in chat or in the repo.
  python -m fbshare.cmdsign keygen KEYFILE                       -> new command key (private seed file, 0600), prints the PUBLIC key
  python -m fbshare.cmdsign sign KEYFILE KIND [--id N] [--args JSON] [--ttl SECONDS] [--timeout SECONDS]
        -> prints one queue entry (JSON). Kinds: status start stop restart tail update ls ps
  python -m fbshare.cmdsign add QUEUEFILE KEYFILE KIND [same options]  -> appends the entry to commands/queue.json (id = last id + 1 when --id is omitted;
        only the newest 20 entries are kept)
  python -m fbshare.cmdsign telegram KEYFILE KIND [options]       -> prints the line to paste in the Telegram group (FBCMD <base64>)
Examples:  ... add commands/queue.json KEY ps --args '{"cmd":"Get-ChildItem F:\\\\"}' --timeout 60
The command key is NOT the update key (different key, different signed prefix)."""
import base64
import json
import os
import sys
import time

from . import signing
from .bridge import KINDS, sign_command


def _opts(argv):
    o = {"id": None, "args": {}, "ttl": 600, "timeout": 120}
    i = 0
    while i < len(argv):
        k = argv[i]
        if k in ("--id", "--ttl", "--timeout") and i + 1 < len(argv):
            o[k[2:]] = int(argv[i + 1])
        elif k == "--args" and i + 1 < len(argv):
            o["args"] = json.loads(argv[i + 1])
        else:
            raise SystemExit("unknown option: " + k)
        i += 2
    return o


def _seed(keyfile):
    return bytes.fromhex(open(keyfile).read().strip())


def make_entry(seed, kind, o, last_id=0, now=None):
    if kind not in KINDS:
        raise SystemExit("kind must be one of: " + " ".join(KINDS))
    now = time.time() if now is None else now
    env = {"id": o["id"] or last_id + 1, "exp": int(now) + o["ttl"], "kind": kind, "args": o["args"], "timeout": o["timeout"]}
    return sign_command(seed, env)


def main(argv):
    if len(argv) == 2 and argv[0] == "keygen":
        return signing.main(argv)
    if len(argv) >= 3 and argv[0] == "sign":
        print(json.dumps(make_entry(_seed(argv[1]), argv[2], _opts(argv[3:]), 0)))
        return 0
    if len(argv) >= 4 and argv[0] == "add":
        q = argv[1]
        try:
            cur = json.load(open(q, encoding="utf-8"))
        except FileNotFoundError:
            cur = []
        last = 0
        for e in cur:
            try:
                last = max(last, json.loads(e["cmd"])["id"])
            except Exception:
                pass
        entry = make_entry(_seed(argv[2]), argv[3], _opts(argv[4:]), last)
        cur = (cur + [entry])[-20:]
        os.makedirs(os.path.dirname(os.path.abspath(q)), exist_ok=True)
        json.dump(cur, open(q, "w", encoding="utf-8"), indent=1)
        print("added command id", json.loads(entry["cmd"])["id"], "->", q)
        return 0
    if len(argv) >= 3 and argv[0] == "telegram":
        e = make_entry(_seed(argv[1]), argv[2], _opts(argv[3:]), 0)
        print("FBCMD " + base64.b64encode(json.dumps(e).encode()).decode())
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
