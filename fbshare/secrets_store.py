"""API key storage. Windows: DPAPI-encrypted file bound to the Windows user. Fallback: GEMINI_API_KEY env var.
The key is never logged, printed or written to the monitoring feed."""
import os
import sys

KEY_FILE = os.path.join(os.path.expanduser("~"), ".fbshare_gemini.key")
TELEGRAM_FILE = os.path.join(os.path.expanduser("~"), ".fbshare_telegram.key")   # the Telegram bot token (DPAPI-encrypted, never in the repo or config.json)


def load_telegram_token():
    env = (os.environ.get("FBSHARE_TELEGRAM_TOKEN") or "").strip()
    if env:
        return env
    try:
        k = load_keys(TELEGRAM_FILE, use_env=False)
        return k[0] if k else None
    except Exception:
        return None


def _dpapi(data: bytes, protect: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    inb = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    outb = BLOB()
    f = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    ok = f(ctypes.byref(inb), None, None, None, None, 0, ctypes.byref(outb))
    if not ok:
        raise OSError("DPAPI failed")
    res = ctypes.string_at(outb.pbData, outb.cbData)
    ctypes.windll.kernel32.LocalFree(outb.pbData)
    return res


def save_key(key: str, path: str = KEY_FILE, add=False):
    """Saves one key (or ADDS a second one from a separate project with add=True)."""
    key = key.strip()
    if not key:
        raise ValueError("empty key")
    if add:
        old = load_keys(path, use_env=False)
        key = "\n".join(old + [key])
    if sys.platform == "win32":
        blob = _dpapi(key.encode(), True)
    else:  # dev/test only: obfuscation, NOT encryption. The real program runs on Windows.
        blob = b"DEV:" + key.encode()[::-1]
    with open(path, "wb") as fh:
        fh.write(blob)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def load_keys(path: str = KEY_FILE, use_env=True):
    """List of keys, primary first. Env var GEMINI_API_KEY (comma separated) wins if set."""
    env = os.environ.get("GEMINI_API_KEY") if use_env else None
    keys = [k.strip() for k in env.split(",") if k.strip()] if env else []
    if os.path.exists(path):                       # env keys first, then the saved file (merged, de-duplicated)
        with open(path, "rb") as fh:
            blob = fh.read()
        txt = ""
        if sys.platform == "win32":
            txt = _dpapi(blob, False).decode()
        elif blob.startswith(b"DEV:"):
            txt = blob[4:][::-1].decode()
        for k in (k.strip() for k in txt.splitlines()):
            if k and k not in keys:
                keys.append(k)
    return keys


def load_key(path: str = KEY_FILE):
    k = load_keys(path)
    return k[0] if k else None


def prompt_and_save(add=False):
    """First run: Ahmed pastes the key HERE on his laptop (hidden input). Never in chat."""
    import getpass
    k = getpass.getpass("Paste the Gemini API key (hidden), then Enter: ")
    save_key(k, add=add)
    print("Saved (encrypted for this Windows user).")
