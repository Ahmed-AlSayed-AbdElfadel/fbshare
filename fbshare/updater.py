"""Self-update at STARTUP only (never mid-run). Source: a GitHub repo of Ahmed's.
Public repo (default): no token. Private repo: put "token" in config.json -> "update".
Only program code is replaced (fbshare/*.py, tests/*.py, README.md, VERSION, config.example.json, .gitignore).
config.json, calibration.json, groups files, the database, logs and the key file are never touched.
Any failure keeps the current version and logs: "update failed, continuing with current version".
SIGNED RELEASES (v3.1.2): an update is installed only if RELEASE.sig verifies (Ed25519) against the public key in the LOCAL file
update_key.pub, and the files to install are exactly the signed list with the signed hashes. update_key.pub is not an update path:
no update can change it. No key, a bad signature or an unsigned release = "UPDATE REFUSED" and the current version keeps running.
Only the local config option "allow_unsigned": true (never part of an update) switches this off."""
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from . import signing

VERSION_RE = re.compile(r"^\d+(\.\d+){0,3}$")
CODE_FILES = {"VERSION", "README.md", "config.example.json", ".gitignore"}
MAX_ZIP = 25_000_000


def parse_version(v):
    v = (v or "").strip()
    if not VERSION_RE.match(v):
        raise ValueError(f"bad version string: {v[:30]!r}")
    return tuple(int(x) for x in v.split("."))


def local_version(root):
    try:
        return open(os.path.join(root, "VERSION"), encoding="utf-8").read().strip()
    except FileNotFoundError:
        return "0.0.0"


def allowed(rel):
    """Paths an update may write. Everything else (config, calibration, groups, db, logs, keys) is left alone."""
    if rel in CODE_FILES:
        return True
    parts = rel.split("/")
    return len(parts) == 2 and parts[0] in ("fbshare", "tests") and parts[1].endswith(".py")


def http_fetch(url, headers, timeout=20):
    import urllib.request
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(MAX_ZIP + 1)
    if len(data) > MAX_ZIP:
        raise ValueError("download too large")
    return data


def urls(cfg):
    repo, branch, token = cfg["repo"], cfg.get("branch", "main"), cfg.get("token") or ""
    h = {"User-Agent": "fbshare-updater"}
    if token:
        h["Authorization"] = f"Bearer {token}"
        vh = dict(h, Accept="application/vnd.github.raw")
        return (f"https://api.github.com/repos/{repo}/contents/VERSION?ref={branch}", vh,
                f"https://api.github.com/repos/{repo}/zipball/{branch}", h)
    # v3.3.13: the GitHub API sees a push at once (raw.githubusercontent.com and the archive URL sit behind a CDN that lags several minutes).
    # The unique query value keeps any cache in between from answering with an old copy.
    vh = dict(h, Accept="application/vnd.github.raw")
    return (f"https://api.github.com/repos/{repo}/contents/VERSION?ref={branch}&_={int(time.time())}", vh,
            f"https://api.github.com/repos/{repo}/zipball/{branch}", h)


def raw_urls(cfg):
    """Fallback when the API refuses (rate limit 60 per hour per address, or a proxy): the old CDN URLs with a cache-busting value."""
    repo, branch = cfg["repo"], cfg.get("branch", "main")
    h = {"User-Agent": "fbshare-updater", "Cache-Control": "no-cache"}
    return (f"https://raw.githubusercontent.com/{repo}/{branch}/VERSION?cb={int(time.time())}", h,
            f"https://github.com/{repo}/archive/refs/heads/{branch}.zip?cb={int(time.time())}", h)


def _extract(data, want_version):
    """Validate and unpack the zip into a temp dir. Returns (tmpdir, {rel: abs_path}, RELEASE.sig bytes or None). Raises on anything odd."""
    z = zipfile.ZipFile(io.BytesIO(data))
    names = [n for n in z.namelist() if not n.endswith("/")]
    bad = [n for n in names if n.startswith("/") or ".." in n.split("/") or "\\" in n]
    if bad:
        raise ValueError("unsafe path in zip")
    # GitHub zips have one top folder: repo-branch/
    tops = {n.split("/", 1)[0] for n in names}
    if len(tops) != 1 or any("/" not in n for n in names):
        raise ValueError("unexpected zip layout")
    top = tops.pop() + "/"
    rels = {n[len(top):]: n for n in names}
    sig_bytes = None
    if signing.SIG_NAME in rels:
        info = z.getinfo(rels[signing.SIG_NAME])
        if info.file_size <= 1_000_000:
            sig_bytes = z.read(rels[signing.SIG_NAME])
    tmp = tempfile.mkdtemp(prefix="fbshare_upd_")
    files = {}
    for rel, n in rels.items():
        if not allowed(rel):
            continue
        dest = os.path.join(tmp, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(z.read(n))
        files[rel] = dest
    for need in ("VERSION", "fbshare/__init__.py", "fbshare/main.py", "fbshare/driver.py"):
        if need not in files:
            raise ValueError(f"zip is missing {need}")
    if open(files["VERSION"], encoding="utf-8").read().strip() != want_version:
        raise ValueError("zip VERSION does not match the remote VERSION")
    for rel, p in files.items():
        if rel.endswith(".py"):
            compile(open(p, encoding="utf-8").read(), rel, "exec")        # a file with a syntax error is never installed
    return tmp, files, sig_bytes


def maybe_update(root, cfg_update, log, fetch=http_fetch, lock_ok=lambda: True):
    """Returns 'disabled' | 'current' | 'busy' | 'refused' | 'failed' | 'updated:<version>'. Never raises."""
    if not cfg_update or not cfg_update.get("repo"):
        log("update disabled (no \"update\": {\"repo\": ...} in config.json)")
        return "disabled"
    tmp = None
    try:
        vurl, vh, zurl, zh = urls(cfg_update)
        timeout = cfg_update.get("timeout", 20)
        fell_back = False
        try:
            remote = fetch(vurl, vh, timeout).decode("utf-8", "replace").strip()
            parse_version(remote)
        except Exception as e1:
            if cfg_update.get("token"):
                raise
            log(f"GitHub API check failed ({type(e1).__name__}), trying the raw URL")
            vurl, vh, zurl, zh = raw_urls(cfg_update)
            fell_back = True
            remote = fetch(vurl, vh, timeout).decode("utf-8", "replace").strip()
        cur = local_version(root)
        if parse_version(remote) <= parse_version(cur):
            log(f"version {cur} is current (remote {remote})")
            return "current"
        pub = None
        if not cfg_update.get("allow_unsigned"):
            pub = signing.load_pubkey(root)
            if pub is None:
                log(f"UPDATE REFUSED: version {remote} is available but no verification key is set on this computer "
                    f"({signing.KEY_FILE} missing or invalid). Current version {cur} keeps running. "
                    "Run: python -m fbshare.main set-update-key <PUBLIC_KEY>")
                return "refused"
        if not lock_ok():
            log("another run is active: not updating now")
            return "busy"
        try:
            data = fetch(zurl, zh, max(timeout, 60))
        except Exception as e2:
            if fell_back or cfg_update.get("token"):
                raise
            log(f"GitHub API download failed ({type(e2).__name__}), trying the archive URL")
            _v, _vh, zurl, zh = raw_urls(cfg_update)
            data = fetch(zurl, zh, max(timeout, 60))
        tmp, files, sig_bytes = _extract(data, remote)
        if pub is not None:
            try:
                signing.check_release(sig_bytes or b"", files, pub, remote)
            except ValueError as e:
                log(f"UPDATE REFUSED: version {remote} failed the signature check ({str(e)[:160]}). "
                    f"Nothing was installed; current version {cur} keeps running.")
                return "refused"
        else:
            log("WARNING: allow_unsigned is on in config.json: installing WITHOUT a signature check")
        backup = os.path.join(root, ".update_backup", cur)
        shutil.rmtree(backup, ignore_errors=True)
        done = []
        try:
            for rel, src in files.items():
                dst = os.path.join(root, *rel.split("/"))
                if os.path.exists(dst):
                    b = os.path.join(backup, *rel.split("/"))
                    os.makedirs(os.path.dirname(b), exist_ok=True)
                    shutil.copy2(dst, b)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                done.append(rel)
        except Exception:
            for rel in done:                                            # roll back to exactly the old files
                b = os.path.join(backup, *rel.split("/"))
                dst = os.path.join(root, *rel.split("/"))
                if os.path.exists(b):
                    shutil.copy2(b, dst)
                else:
                    try:
                        os.remove(dst)
                    except OSError:
                        pass
            raise
        log(f"updated {cur} -> {remote}")
        return f"updated:{remote}"
    except Exception as e:
        log(f"update failed, continuing with current version ({type(e).__name__}: {str(e)[:120]})")
        return "failed"
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def make_logger(root):
    def log(msg):
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
        print(line)
        try:
            os.makedirs(os.path.join(root, "logs"), exist_ok=True)
            with open(os.path.join(root, "logs", "update.log"), "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass
    return log


def reexec(root, args, call=subprocess.call, extra_env=None):
    """Start the NEW code as a fresh process and return its exit code (the old process just exits with it)."""
    env = dict(os.environ, FBSHARE_JUST_UPDATED="1")
    env.update(extra_env or {})
    return call([sys.executable, "-m", "fbshare.main"] + list(args), cwd=root, env=env)
