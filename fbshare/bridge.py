"""Remote command bridge (v3.4.0). A small always-on companion process, SEPARATE from the sharing run, so it still works when fbshare hangs.

It polls for SIGNED commands, runs them locally and reports stdout/stderr/exit code to the Telegram group (and to the repo, when a write token is set).
  python -m fbshare.main bridge            run the loop
  python -m fbshare.main bridge-install    start the bridge (and a DRY fbshare run) at Windows logon (Startup folder, no admin needed)
  python -m fbshare.main bridge-uninstall  remove both
  python -m fbshare.main set-cmd-key HEX   the PUBLIC command key (once; it never comes from an update, and it is NOT the update key)

SECURITY (no exceptions)
* A command runs only if its Ed25519 signature verifies against cmd_key.pub (a local file nothing can overwrite). Domain-separated message
  ("fbshare-cmd-v1"), so an update signature can never be replayed as a command or the reverse.
* Every command has an increasing id and an expiry. The last executed id is saved BEFORE the command runs (at most once, also across reboots).
* Unsigned, malformed, forged, expired: not executed. One short line in the group says so (never the content). Old ids already run are ignored.
* Every command is announced in the group before it runs (what it is), and the result goes there after.
Sources: the repo file commands/queue.json (GitHub contents API, ETag so unchanged polls cost nothing) and signed lines pasted in the Telegram group
(only from the configured group). Hanging commands are killed (whole process tree) at their timeout."""
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time

from . import signing, updater
from .recorder import scrub

MAGIC = b"fbshare-cmd-v1\n"
CMD_KEY_FILE = "cmd_key.pub"
STATE_FILE = "bridge_state.json"
KINDS = ("status", "start", "stop", "restart", "tail", "update", "ls", "ps")
MAX_OUT = 200_000
TG_TEXT = 3000
RUN_RE = re.compile(r"fbshare[./\\]*main\s+run\b|-m\s+fbshare\.main\s+run\b", re.I)
HEX64 = signing.HEX64


# ------------------------------------------------------------------ signing / verifying
def sign_command(seed, env):
    """env: dict(id, exp, kind, args, timeout). Returns the queue entry {"cmd": <string>, "sig": <hex>}."""
    cmd = json.dumps(env, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return {"cmd": cmd, "sig": signing.sign(seed, MAGIC + cmd.encode("ascii")).hex()}


def verify_command(pub_hex, entry, now=None):
    """Returns the envelope dict, or raises ValueError with a FIXED reason (never the content)."""
    now = time.time() if now is None else now
    if not HEX64.match(pub_hex or ""):
        raise ValueError("no command key on this laptop")
    try:
        cmd, sig = entry["cmd"], bytes.fromhex(entry["sig"])
        if not isinstance(cmd, str) or len(cmd) > 20000:
            raise ValueError
        raw = cmd.encode("ascii")
    except Exception:
        raise ValueError("malformed")
    if not signing.verify(bytes.fromhex(pub_hex), MAGIC + raw, sig):
        raise ValueError("bad signature")
    try:
        env = json.loads(cmd)
        if (not isinstance(env, dict) or not isinstance(env.get("id"), int) or isinstance(env.get("id"), bool) or env["id"] < 1
                or not isinstance(env.get("exp"), (int, float)) or env.get("kind") not in KINDS
                or not isinstance(env.get("args", {}), dict)):
            raise ValueError
    except Exception:
        raise ValueError("malformed")
    if now > env["exp"]:
        raise ValueError("expired")
    return env


def load_cmd_pubkey(root):
    try:
        v = open(os.path.join(root, CMD_KEY_FILE), encoding="utf-8").read().strip()
    except OSError:
        return None
    return v.lower() if HEX64.match(v) else None


# ------------------------------------------------------------------ process helpers
def kill_tree(proc):
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=15)
        else:
            import signal
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def run_capture(argv, timeout, cwd=None, env=None):
    """Run argv, collect stdout+stderr (capped), kill the whole tree at the timeout. Returns (exit_code, output, timed_out)."""
    kw = {}
    if sys.platform == "win32":
        kw["creationflags"] = 0x00000200 | 0x08000000      # CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
    else:
        kw["start_new_session"] = True
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=cwd, env=env, **kw)
    buf = bytearray()

    def reader():
        try:
            while True:
                b = p.stdout.read(4096)
                if not b:
                    break
                if len(buf) < MAX_OUT:
                    buf.extend(b[:MAX_OUT - len(buf)])
        except Exception:
            pass
    t = threading.Thread(target=reader, daemon=True)
    t.start()
    timed_out = False
    try:
        p.wait(timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        kill_tree(p)
        try:
            p.wait(10)
        except Exception:
            pass
    t.join(3)
    return (p.returncode if p.returncode is not None else -1), bytes(buf).decode("utf-8", "replace"), timed_out


def shell_argv(cmd):
    if sys.platform == "win32":
        return ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", cmd]
    return ["sh", "-c", cmd]


def list_run_pids():
    """pids of running `fbshare.main run` processes (not the bridge, not this process)."""
    me = os.getpid()
    out = []
    try:
        if sys.platform == "win32":
            code, text, _ = run_capture(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                                         "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'fbshare' } | "
                                         "ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }"], 30)
        else:
            code, text, _ = run_capture(["ps", "-eo", "pid,args"], 15)
        for line in text.splitlines():
            m = re.match(r"\s*(\d+)[\s\t]+(.*)$", line)
            if m and int(m.group(1)) != me and RUN_RE.search(m.group(2)) and "bridge" not in m.group(2):
                out.append(int(m.group(1)))
    except Exception:
        pass
    return out


def spawn_kwargs(win):
    """Windows: a new console that is MINIMISED and NOT activated (it must never take the focus from Chrome). Elsewhere: its own session."""
    if not win:
        return {"start_new_session": True}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= 1                    # STARTF_USESHOWWINDOW
    si.wShowWindow = 7                 # SW_SHOWMINNOACTIVE
    return {"creationflags": 0x00000010, "startupinfo": si}      # CREATE_NEW_CONSOLE


# ------------------------------------------------------------------ the bridge
class Bridge:
    def __init__(self, root, cfg=None, settings=None, send_text=None, send_document=None, http_get=None, tg_call=None, run=None, pids=None,
                 spawn=None, now=time.time, repo_put=None, self_update=None, sleep=time.sleep):
        self.root = root
        self.cfg = cfg or {}
        self.s = settings
        self.send_text_fn, self.send_doc_fn = send_text, send_document
        self.http_get = http_get or self._http_get
        self.tg_call = tg_call
        self.run = run or run_capture
        self.pids = pids or list_run_pids
        self.spawn = spawn or self._spawn
        self.now = now
        self.repo_put = repo_put
        self.self_update = self_update
        self.sleep = sleep
        self.t0 = now()
        self.etag = None
        self.backoff_until = 0.0
        self.next_update_check = now() + self._opt("bridge_update_minutes", 30.0) * 60
        self.state_path = os.path.join(root, STATE_FILE)
        self.state = self._load_state()
        self.warned_nokey = False

    def _opt(self, name, default):
        return getattr(self.s, name, default) if self.s is not None else default

    # -- state (atomic; the executed id is stored BEFORE a command runs)
    def _load_state(self):
        try:
            st = json.load(open(self.state_path, encoding="utf-8"))
            if isinstance(st, dict):
                return st
        except Exception:
            pass
        return {}

    def _save(self):
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.state, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.state_path)

    # -- reporting
    def say(self, text):
        text = scrub(text)
        try:
            print(time.strftime("%H:%M:%S"), text[:300])
            if self.send_text_fn:
                self.send_text_fn(text[:TG_TEXT])
        except Exception:
            pass

    def report_bad(self, why, raw):
        h = hashlib.sha256(repr(raw).encode("utf-8", "replace")).hexdigest()[:8]
        seen = self.state.setdefault("seen_bad", [])
        if h in seen:
            return
        seen.append(h)
        del seen[:-200]
        self._save()
        self.say("fbshare-bridge: تجاهلت أمر مش سليم (%s) [%s]. ما اتنفذش." % (why, h))

    # -- sources
    def _http_get(self, url, headers):
        import urllib.request
        import urllib.error
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, r.read(500_000), r.headers.get("ETag")
        except urllib.error.HTTPError as e:
            return e.code, b"", None

    def _queue_health(self, ok, why=""):
        """Print the HTTP state when it changes; one line in the group when the queue was unreadable for more than 2 minutes (and when it recovers)."""
        key = "ok" if ok else why
        if key != getattr(self, "_last_q_state", None):
            self._last_q_state = key
            print(time.strftime("%H:%M:%S"), "bridge queue:", key)
        if ok:
            if getattr(self, "q_alerted", False):
                self.q_alerted = False
                self.say("fbshare-bridge: قدرت أقرا طابور الأوامر من GitHub تاني.")
            self.q_fail_since = None
            return
        if getattr(self, "q_fail_since", None) is None:
            self.q_fail_since = self.now()
        if self.now() - self.q_fail_since > 120 and not getattr(self, "q_alerted", False):
            self.q_alerted = True
            self.say("fbshare-bridge: مش قادر أقرا طابور الأوامر من GitHub بقاله أكتر من دقيقتين (%s). لسه شغال وبسمع تليجرام." % why)

    def fetch_repo_queue(self):
        cu = self.cfg.get("update") or {}
        repo = cu.get("repo")
        if not repo:
            return []
        branch = cu.get("branch", "main")
        body, whys = None, []
        if self.now() >= self.backoff_until:
            hdr = {"Accept": "application/vnd.github.raw", "User-Agent": "fbshare-bridge"}
            if self.etag:
                hdr["If-None-Match"] = self.etag
            try:
                status, data, etag = self.http_get("https://api.github.com/repos/%s/contents/commands/queue.json?ref=%s" % (repo, branch), hdr)
            except Exception as e:
                status, data, etag = 0, b"", None
                whys.append("api %s" % type(e).__name__)
            if status in (304, 404):
                self._queue_health(True)
                return []
            if status == 200:
                self.etag = etag or self.etag
                body = data
            elif status:
                whys.append("api HTTP %s" % status)
                if status in (403, 429):
                    self.backoff_until = self.now() + 300
        else:
            whys.append("api backoff")
        if body is None:                                   # fallback like the updater: the raw CDN URL (a few minutes behind, but no rate limit)
            try:
                status, data, _e = self.http_get("https://raw.githubusercontent.com/%s/%s/commands/queue.json?cb=%d" % (repo, branch, int(self.now())),
                                                 {"User-Agent": "fbshare-bridge", "Cache-Control": "no-cache"})
            except Exception as e:
                status, data = 0, b""
                whys.append("raw %s" % type(e).__name__)
            if status == 404:
                self._queue_health(True)
                return []
            if status != 200:
                if status:
                    whys.append("raw HTTP %s" % status)
                self._queue_health(False, ", ".join(whys) or "unknown")
                return []
            body = data
        self._queue_health(True)
        try:
            doc = json.loads(body.decode("utf-8"))
            if isinstance(doc, dict):
                doc = doc.get("commands")
            if not isinstance(doc, list):
                raise ValueError
            return doc[-100:]
        except Exception:
            self.report_bad("queue file unreadable", body[:200])
            return []

    def fetch_telegram(self):
        """Signed entries pasted in the group as: FBCMD <base64 of the entry json>. Only from the configured group."""
        out = []
        if not self.tg_call:
            return out
        chat = str((self.cfg.get("recording") or {}).get("telegram_chat_id") or self._opt("telegram_chat_id", ""))
        try:
            ok, res = self.tg_call("getUpdates", {"offset": self.state.get("tg_offset", 0), "timeout": 0, "allowed_updates": json.dumps(["message"])})
        except Exception:
            return out
        if not ok or not isinstance(res, list):
            return out
        for u in res:
            try:
                self.state["tg_offset"] = max(self.state.get("tg_offset", 0), int(u["update_id"]) + 1)
                m = u.get("message") or {}
                txt = (m.get("text") or "").strip()
                cid = str((m.get("chat") or {}).get("id", ""))
                if txt.startswith("FBCMD ") and cid in (chat, chat.replace("-100", "-", 1)) and chat:
                    out.append(json.loads(base64.b64decode(txt[6:].strip()).decode("utf-8")))
            except Exception:
                self.report_bad("telegram line unreadable", u)
        if res:
            self._save()
        return out

    # -- the loop body
    def poll(self):
        pub = load_cmd_pubkey(self.root)
        if not pub:
            if not self.warned_nokey:
                self.warned_nokey = True
                self.say("fbshare-bridge: مفيش مفتاح أوامر (cmd_key.pub) على اللابتوب، فمش هنفذ أي أمر. شغّل: py -m fbshare.main set-cmd-key <المفتاح العام>")
            return 0
        entries = []
        for src in (self.fetch_repo_queue, self.fetch_telegram):
            try:
                entries += src()
            except Exception:
                pass
        valid = {}
        for e in entries:
            try:
                env = verify_command(pub, e, self.now())
            except ValueError as ex:
                if str(ex) == "expired":
                    self.report_bad("expired", e)
                else:
                    self.report_bad(str(ex), e)
                continue
            except Exception:
                self.report_bad("malformed", e)
                continue
            if env["id"] > self.state.get("last_id", 0):
                valid[env["id"]] = env
        ran = 0
        for cid in sorted(valid):
            self.execute(valid[cid])
            ran += 1
        self.maybe_self_update()
        return ran

    def execute(self, env):
        self.state["last_id"] = env["id"]            # BEFORE running: at most once, even if the command reboots the laptop
        self._save()
        kind, args = env["kind"], env.get("args", {})
        tmo = max(1, min(int(env.get("timeout") or self._opt("bridge_default_timeout", 120)), int(self._opt("bridge_max_timeout", 900))))
        shown = ("ps: " + str(args.get("cmd", ""))[:500]) if kind == "ps" else "%s %s" % (kind, json.dumps(args, ensure_ascii=False)[:200])
        self.say("▶ أمر #%d: %s (حد أقصى %d ث)" % (env["id"], shown, tmo))
        t = self.now()
        try:
            code, out, timed = getattr(self, "do_" + kind)(args, tmo)
        except Exception as e:
            code, out, timed = -1, "bridge error: %s" % type(e).__name__, False
        dur = self.now() - t
        status = "TIMEOUT" if timed else ("OK" if code == 0 else "FAILED")
        out = scrub(out or "")
        head = "%s #%d %s exit=%s (%.1f ث)" % ("✔" if status == "OK" else "✘", env["id"], status, code, dur)
        body = out if len(out) <= TG_TEXT - 200 else "...\n" + out[-(TG_TEXT - 300):]
        self.say(head + ("\n" + body if body.strip() else "\n(no output)"))
        if len(out) > TG_TEXT - 200 and self.send_doc_fn:
            try:
                d = os.path.join(self.root, "logs", "bridge")
                os.makedirs(d, exist_ok=True)
                p = os.path.join(d, "result_%d.txt" % env["id"])
                open(p, "w", encoding="utf-8").write(out)
                self.send_doc_fn(p, "full output of #%d" % env["id"])
            except Exception:
                pass
        if self.repo_put:
            try:
                self.repo_put("results/%d.json" % env["id"], json.dumps(
                    {"id": env["id"], "kind": kind, "status": status, "exit": code, "seconds": round(dur, 1), "output": out[-60000:],
                     "finished": time.strftime("%Y-%m-%d %H:%M:%S"), "version": updater.local_version(self.root)}, ensure_ascii=False))
            except Exception:
                pass

    # -- commands
    def do_ps(self, a, tmo):
        cmd = a.get("cmd")
        if not isinstance(cmd, str) or not cmd.strip():
            return 2, "ps needs args.cmd", False
        code, out, timed = self.run(shell_argv(cmd), tmo, cwd=a.get("cwd") or self.root)
        return code, out + ("\n[TIMEOUT after %d s: process tree killed]" % tmo if timed else ""), timed

    def do_status(self, a, tmo):
        pids = self.pids()
        logs = os.path.join(self.root, "logs")
        newest = ""
        try:
            fs = [os.path.join(logs, f) for f in os.listdir(logs) if os.path.isfile(os.path.join(logs, f))]
            if fs:
                f = max(fs, key=os.path.getmtime)
                newest = "%s (%d s ago)" % (os.path.basename(f), self.now() - os.path.getmtime(f))
        except OSError:
            pass
        return 0, ("version %s | bridge up %d s | last command id %s | fbshare run pids: %s | newest log: %s | live-autostart flag: %s" % (
            updater.local_version(self.root), self.now() - self.t0, self.state.get("last_id", 0), pids or "none", newest or "-",
            os.path.exists(os.path.join(self.root, "autostart_live.flag")))), False

    def _spawn(self, live):
        argv = [sys.executable, "-m", "fbshare.main", "run"] + (["--live"] if live else [])
        os.makedirs(os.path.join(self.root, "logs"), exist_ok=True)
        out = open(os.path.join(self.root, "logs", "bridge_fbshare.out"), "ab")
        p = subprocess.Popen(argv, cwd=self.root, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             env=dict(os.environ, FBSHARE_BRIDGE_SPAWN="1"), **spawn_kwargs(sys.platform == "win32"))
        return p.pid

    def do_start(self, a, tmo):
        live = bool(a.get("live"))
        if live and a.get("dry_run_done") is not True:
            return 2, "refused: --live needs args.dry_run_done=true (the dry run before --live is a standing rule)", False
        if self.pids():
            return 1, "already running: %s" % self.pids(), False
        pid = self.spawn(live)
        self.state["last_live"] = live
        self._save()
        return 0, "started fbshare run%s (pid %s)" % (" --live" if live else " (dry)", pid), False

    def do_stop(self, a, tmo):
        ps = self.pids()
        if not ps:
            return 0, "not running", False
        msgs = []
        for pid in ps:
            if sys.platform == "win32":
                code, out, _ = self.run(["taskkill", "/F", "/T", "/PID", str(pid)], 20)
            else:
                code, out, _ = self.run(["kill", "-9", str(pid)], 20)
            msgs.append("pid %d: %s" % (pid, (out or "").strip()[:100] or code))
        self.sleep(2)
        left = self.pids()
        return (0 if not left else 1), "; ".join(msgs) + (" | still running: %s" % left if left else ""), False

    def do_restart(self, a, tmo):
        live = a.get("live", self.state.get("last_live", False))
        code, out, _ = self.do_stop({}, tmo)
        if code != 0:
            return code, out, False
        c2, o2, _ = self.do_start({"live": live, "dry_run_done": a.get("dry_run_done", True)}, tmo)
        return c2, out + " | " + o2, False

    def do_tail(self, a, tmo):
        logs = os.path.realpath(os.path.join(self.root, "logs"))
        name = a.get("file", "latest")
        n = max(1, min(int(a.get("lines", 50)), 300))
        try:
            if name == "latest":
                cand = []
                for dp, _dn, fn in os.walk(logs):
                    cand += [os.path.join(dp, f) for f in fn if f.endswith((".jsonl", ".log", ".txt", ".out"))]
                path = max(cand, key=os.path.getmtime)
            else:
                path = os.path.realpath(os.path.join(logs, str(name)))
                if not (path == logs or path.startswith(logs + os.sep)):
                    return 2, "refused: tail only reads inside logs/ (use ps for anything else)", False
            with open(path, "rb") as f:
                f.seek(0, 2)
                size = f.tell()
                f.seek(max(0, size - 200_000))
                lines = f.read().decode("utf-8", "replace").splitlines()[-n:]
            return 0, "== %s ==\n" % os.path.relpath(path, self.root) + "\n".join(lines), False
        except Exception as e:
            return 1, "tail failed: %s" % type(e).__name__, False

    def do_update(self, a, tmo):
        code, out, timed = self.run([sys.executable, "-m", "fbshare.main", "update"], min(tmo, 180), cwd=self.root)
        return code, out, timed

    def do_ls(self, a, tmo):
        p = a.get("path") or self.root
        p = p if os.path.isabs(p) else os.path.join(self.root, p)
        try:
            rows = []
            for nme in sorted(os.listdir(p))[:300]:
                fp = os.path.join(p, nme)
                rows.append("%s %10s  %s" % ("d" if os.path.isdir(fp) else "-", "" if os.path.isdir(fp) else os.path.getsize(fp), nme))
            return 0, "%s\n" % p + "\n".join(rows), False
        except Exception as e:
            return 1, "ls failed: %s" % type(e).__name__, False

    # -- bridge's own updates: only while no fbshare run is active (a running fbshare updates itself at a safe point)
    def maybe_self_update(self):
        if self.self_update is None or self.now() < self.next_update_check:
            return
        self.next_update_check = self.now() + self._opt("bridge_update_minutes", 30.0) * 60
        try:
            if self.pids():
                return
            self.self_update(self)
        except SystemExit:
            raise
        except Exception:
            pass

    def loop(self, once=False):
        self.say("fbshare-bridge شغال (نسخة %s). آخر أمر اتنفذ #%s. الأوامر لازم تبقى موقعة." % (updater.local_version(self.root), self.state.get("last_id", 0)))
        while True:
            try:
                self.poll()
            except SystemExit:
                raise
            except Exception as e:
                print("bridge poll error:", type(e).__name__)
            if once:
                return
            self.sleep(self._opt("bridge_poll_seconds", 20.0))


# ------------------------------------------------------------------ wiring
def _github_put_factory(cfg, token):
    cu = cfg.get("update") or {}
    repo, branch = cu.get("repo"), cu.get("branch", "main")

    def put(path, text):
        import urllib.request
        body = json.dumps({"message": "bridge result", "branch": branch, "content": base64.b64encode(text.encode("utf-8")).decode()}).encode()
        req = urllib.request.Request("https://api.github.com/repos/%s/contents/%s" % (repo, path), data=body, method="PUT",
                                     headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json", "User-Agent": "fbshare-bridge"})
        urllib.request.urlopen(req, timeout=20).read()
    return put


def build(root):
    """The real bridge for this laptop."""
    from .config import Settings
    from . import secrets_store
    from .recorder import TelegramSender, RecLog, _tg_call
    cfg = json.load(open(os.path.join(root, "config.json"), encoding="utf-8")) if os.path.exists(os.path.join(root, "config.json")) else {}
    s = Settings()
    tok = secrets_store.load_telegram_token()
    chat = (cfg.get("recording") or {}).get("telegram_chat_id") or s.telegram_chat_id
    os.makedirs(os.path.join(root, "logs"), exist_ok=True)
    sender = TelegramSender(tok, chat, RecLog(os.path.join(root, "logs")), min_gap=1.0) if tok and chat else None
    if sender:
        sender.start()
    gh = None
    try:
        gk = secrets_store.load_keys(GITHUB_FILE, use_env=False)
        gh = _github_put_factory(cfg, gk[0]) if gk else None
    except Exception:
        gh = None

    def self_update(b):
        res = updater.maybe_update(root, cfg.get("update"), updater.make_logger(root), lock_ok=lambda: not b.pids())
        if isinstance(res, str) and res.startswith("updated:"):
            now = time.time()
            log = [t for t in b.state.get("restart_log", []) if now - t < 1800]
            if len(log) >= 3:
                return
            b.state["restart_log"] = log + [now]
            b._save()
            b.say("fbshare-bridge: نسخة %s اتنزلت، بعمل إعادة تشغيل للـ bridge." % res.split(":", 1)[1])
            sys.exit(updater.reexec(root, ["bridge"]))
    return Bridge(root, cfg, s, send_text=sender.send_text if sender else None, send_document=sender.send_document if sender else None,
                  tg_call=(lambda m, p: _tg_call(tok, m, p)) if tok else None, repo_put=gh, self_update=self_update)


GITHUB_FILE = os.path.join(os.path.expanduser("~"), ".fbshare_github.key")


# ------------------------------------------------------------------ autostart (Startup folder: no admin, runs in his own desktop session)
def startup_dir():
    return os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Microsoft", "Windows", "Start Menu", "Programs", "Startup")


def autostart_scripts(root, py):
    bridge = ('@echo off\r\ncd /d "%s"\r\n:loop\r\n"%s" -m fbshare.main bridge\r\ntimeout /t 15 /nobreak >nul\r\ngoto loop\r\n' % (root, py))
    run = ('@echo off\r\ncd /d "%s"\r\ntimeout /t 90 /nobreak\r\n'
           'if exist autostart_live.flag (\r\n  "%s" -m fbshare.main run --live\r\n) else (\r\n  "%s" -m fbshare.main run\r\n)\r\n' % (root, py, py))
    return {"fbshare_bridge.cmd": bridge, "fbshare_run.cmd": run}


def install(root, folder=None, py=None):
    folder = folder or startup_dir()
    os.makedirs(folder, exist_ok=True)
    done = []
    for name, text in autostart_scripts(root, py or sys.executable).items():
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="") as f:
            f.write(text)
        done.append(os.path.join(folder, name))
    return done


def uninstall(folder=None):
    folder = folder or startup_dir()
    gone = []
    for name in ("fbshare_bridge.cmd", "fbshare_run.cmd"):
        p = os.path.join(folder, name)
        if os.path.exists(p):
            os.remove(p)
            gone.append(p)
    return gone
