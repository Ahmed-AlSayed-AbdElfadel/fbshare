"""Import the Gemini key from an existing 3.4.2 install, so Ahmed never pastes it again (Rio's item 8).
Two sources are accepted:
  * the 3.4.2 key file  %USERPROFILE%\\.fbshare_gemini.key  (DPAPI, may hold several keys, one per line)
  * a JSON config that kept the key inline (older setups), under one of the names below
The key is never printed, never logged and never written to a file in the clear: it goes straight into the
4.0.0 DPAPI store."""
import json
import os

from . import secrets_store

NAMES = ("gemini_api_key", "api_key", "gemini_key", "vision_key", "key")
MIN_LEN = 20


class KeyImportError(Exception):
    def __init__(self, why):
        super().__init__(why)
        self.why = why


def default_source():
    return secrets_store.KEY_FILE


def _looks_like_key(v):
    return isinstance(v, str) and len(v.strip()) >= MIN_LEN and " " not in v.strip()


def _from_json(path):
    try:
        doc = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict):
        return None
    for name in NAMES:
        v = doc.get(name)
        if _looks_like_key(v):
            return v.strip()
    for v in doc.values():                       # one level down: {"vision": {"api_key": ...}}
        if isinstance(v, dict):
            for name in NAMES:
                vv = v.get(name)
                if _looks_like_key(vv):
                    return vv.strip()
    return None


def read_source(path):
    """Returns (key, kind). Raises KeyImportError with a fixed reason when there is no usable key."""
    if not path or not os.path.exists(path):
        raise KeyImportError("source_not_found")
    if path.lower().endswith(".json"):
        key = _from_json(path)
        if not key:
            raise KeyImportError("no_key_in_json")
        return key, "json"
    keys = []
    try:
        keys = secrets_store.load_keys(path, use_env=False) or []
    except Exception:
        keys = []
    if keys:
        return keys[0].strip(), "keyfile"
    try:
        text = open(path, encoding="utf-8", errors="replace").read().strip()
    except OSError:
        raise KeyImportError("source_unreadable")
    first = text.splitlines()[0].strip() if text else ""
    if _looks_like_key(first):
        return first, "text"
    raise KeyImportError("no_key_in_file")


def import_key(source=None, save=None):
    """Reads the key and stores it encrypted. The result never contains the key itself."""
    src = source or default_source()
    key, kind = read_source(src)
    save = save or (lambda k: secrets_store.save_key(k))
    save(key)
    return {"source": os.path.basename(src), "kind": kind, "saved": True, "chars": len(key)}
