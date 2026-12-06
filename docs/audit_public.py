"""Public-tree audit: the gate a copy passes before anyone pushes it (Rio's audit conditions, copy 8).

What it does
  * Scans every file of the tree, or only the paths git has staged, for key material and for real personal data.
  * Refuses a tree that carries a log, a database, a local config, a calibration file, a Chrome profile, a
    screenshot, a group list or a private key file.
  * Prints one line per hit: the rule, the file, the line, and a redacted preview. It never prints the value it
    found, so running the audit cannot leak what it caught.

How to run
  python3 docs/audit_public.py                 # whole tree
  python3 docs/audit_public.py --staged        # only what git has staged, run this right before a push
  python3 docs/audit_public.py --list-rules    # every rule with its exact pattern, for a line-by-line review
  python3 docs/audit_public.py --key-file K    # also look for a signing key in raw, hex, base64 and urlsafe forms

Exit code
  0  nothing found: the push may go ahead
  1  at least one hit: the push does not happen
  2  the check could not run (no git, bad argument): also no push, because an unchecked tree is not a checked tree

The script only reads. It writes nothing and it deletes nothing.
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys

TREE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "__pycache__", ".update_backup", ".pytest_cache"}
TEXT_EXTS = {".py", ".md", ".json", ".txt", ".csv", ".cmd", ".bat", ".ps1", ".yml", ".yaml", ".ini", ".cfg", ".toml"}
DATA_EXTS = {".json", ".csv", ".txt", ".yml", ".yaml", ".ini", ".cfg", ".toml"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".heic"}

# --------------------------------------------------------------------------------------------- content rules
# "secret" rules look for key material. "personal" rules look for the owner's real Facebook or Telegram data.
# Every rule prints its own pattern with --list-rules, so a reviewer can reproduce the search by hand.
def _inside_a_hash(text, m):
    """True when this match sits inside a 64-character sha256. docs/manifest.md prints the sha256 of every file, and a
    hash can contain a run of 15 to 17 digits; that run is part of the hash, not a group id. Narrow on purpose: only the
    exact digits inside a hash are skipped, and a bare number of that length anywhere else still fails."""
    for h in re.finditer(r"(?<![0-9A-Za-z])[0-9a-f]{64}(?![0-9A-Za-z])", text):
        if h.start() <= m.start() and m.end() <= h.end():
            return True
    return False


CONTENT_RULES = [
    {"name": "google_api_key", "kind": "secret",
     "pattern": r"(?<![A-Za-z0-9_\-])AIza[0-9A-Za-z_\-]{35}(?![A-Za-z0-9_\-])",
     "why": "a Google API key: AIza plus 35 characters, the shape of every Gemini key"},
    {"name": "github_token_ghp", "kind": "secret",
     "pattern": r"(?<![A-Za-z0-9_])ghp_[0-9A-Za-z]{36}(?![A-Za-z0-9_])",
     "why": "a GitHub personal access token (classic)"},
    {"name": "github_token_fine_grained", "kind": "secret",
     "pattern": r"github_pat_[0-9A-Za-z_]{22,255}",
     "why": "a GitHub fine-grained personal access token"},
    {"name": "pem_private_key", "kind": "secret",
     "pattern": r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----",
     "why": "a PEM private key block"},
    {"name": "telegram_bot_token", "kind": "secret",
     "pattern": r"(?<!\d)\d{8,10}:[A-Za-z0-9_-]{35}(?![A-Za-z0-9_-])",
     "why": "a Telegram bot token, the id:secret pair Telegram hands out"},
    {"name": "hex64", "kind": "secret",
     "pattern": r"(?<![0-9A-Za-z])[0-9a-fA-F]{64}(?![0-9A-Za-z])",
     "why": "a 64-hex string: a signing seed or public key in hex, or a hash pasted by hand",
     "except": lambda rel, line: (rel == "docs/manifest.md" and _manifest_line_ok(line))
                                 or (rel == "docs/launcher.md" and _launcher_hash_line(line))},
    {"name": "base64_32b_padded", "kind": "secret",
     "pattern": r"(?<![A-Za-z0-9+/])[A-Za-z0-9+/]{43}=(?![A-Za-z0-9+/=])",
     "why": "base64 of 32 bytes: a signing seed or public key in standard base64"},
    {"name": "base64url_32b", "kind": "secret",
     "pattern": r"(?<![A-Za-z0-9_\-])[A-Za-z0-9_\-]{43}(?![A-Za-z0-9_\-])",
     "why": "urlsafe base64 of 32 bytes without padding: a signing seed or public key",
     "accept": lambda v, t, m: _mixed_case_and_digit(v)},
    {"name": "facebook_group_url", "kind": "personal",
     "pattern": r"(?:facebook\.com|fb\.com)/groups/(\d{5,})",
     "why": "a real Facebook group URL: the id in the URL is 8 or more digits (the tests use 1000000-1000003 and 12 "
            "as placeholders, so an id of 7 digits or fewer inside a URL is not flagged)",
     "accept": lambda v, t, m: len(m.group(1)) >= 8},
    {"name": "facebook_group_id", "kind": "personal",
     "pattern": r"(?<!\d)\d{15,17}(?!\d)",
     "why": "a bare number the length of a real Facebook group id (a shorter id is caught inside a group URL, "
            "because on its own a short number cannot be told apart from ordinary text)",
     "accept": lambda v, t, m: not _inside_a_hash(t, m)},
    {"name": "telegram_link", "kind": "personal",
     "pattern": r"(?:https?://)?t\.me/[A-Za-z0-9_+]{4,}",
     "why": "a Telegram link: the owner's real caption carries it"},
]

# File-level rules, run once per file. They receive (relative path, decoded text) and yield (line, preview).
FILE_RULES = [
    {"name": "caption_real_text", "kind": "personal",
     "why": "a captions value that is long enough to be a real post caption and carries no placeholder marker",
     "check": lambda rel, text: _check_captions(rel, text)},
    {"name": "long_arabic_data_text", "kind": "personal",
     "why": "a long Arabic run inside a data file: a real caption or a real group name",
     "check": lambda rel, text: _check_arabic(rel, text)},
]

# Path rules, checked on the file name alone.
PATH_RULES = [
    ("log_file", "a log: logs are produced on the laptop and never leave it",
     lambda rel: rel.startswith("logs/") or rel.lower().endswith(".log")),
    ("database", "a database: group history, attempts and states live only on the laptop",
     lambda rel: rel.lower().endswith((".sqlite", ".sqlite3", ".db"))),
    ("local_config", "a local config: config.json holds the real captions, settings.json holds the local numbers",
     lambda rel: os.path.basename(rel) in ("config.json", "settings.json")),
    ("calibration_file", "a calibration file or its anchors: they describe one laptop screen",
     lambda rel: os.path.basename(rel) == "calibration.json" or rel.startswith("anchors/")),
    ("chrome_profile", "a Chrome profile: cookies and logins of the owner's browser",
     lambda rel: "chrome_profile/" in rel or "User Data/" in rel
                 or os.path.basename(rel) in ("Cookies", "Login Data", "Local State", "Preferences", "History",
                                              "Web Data", "Bookmarks")),
    ("group_list", "a group list: the real group ids and names of the owner",
     lambda rel: os.path.basename(rel) == "groups.csv"),
    ("screenshot", "a screenshot: it shows the owner's account and groups",
     lambda rel: os.path.splitext(rel)[1].lower() in IMAGE_EXTS),
    ("private_key_file", "a private key file",
     lambda rel: os.path.basename(rel) in (".fbshare_gemini.key", ".fbshare_telegram.key")
                 or os.path.splitext(rel)[1].lower() in (".key", ".pem", ".pfx", ".p12")),
    ("state_file", "runtime state: a live order, a bridge state or a command queue",
     lambda rel: os.path.basename(rel) in ("live_order.json", "bridge_state.json", "queue.json")),
]


def _manifest_line_ok(line):
    """In docs/manifest.md two kinds of line carry a SHA-256 on purpose: a table row and the tree-hash line.
    Any other 64-hex string in that file is a hit, so a key cannot hide between the hashes."""
    if re.match(r"^\| [^|]+ \| \d+ \| [0-9a-f]{64} \|$", line.strip()):
        return True
    return bool(re.match(r"^Tree hash: .*[0-9a-f]{64}\s*$", line.strip()))


def _launcher_hash_line(line):
    """docs/launcher.md publishes the launcher's SHA-256 on its own line, in backticks, for the certutil check."""
    return bool(re.match(r"^`[0-9a-f]{64}`\.?$", line.strip()))


def _mixed_case_and_digit(value, _text=None, _match=None):
    """A random 32-byte seed in base64url always mixes case and digits. A test name such as
    test_live_with_order_clicks_post_inside_box is 43 characters too, and is not key material."""
    return (any(c.islower() for c in value) and any(c.isupper() for c in value)
            and any(c.isdigit() for c in value))


def _check_captions(rel, text):
    if os.path.splitext(rel)[1].lower() != ".json":
        return []
    try:
        doc = json.loads(text)
    except ValueError:
        return []
    out = []
    for value, line in _walk_captions(doc, text):
        if not isinstance(value, str):
            continue
        plain = value.strip()
        if len(plain) < 20:
            continue
        if any(marker in plain for marker in ("<", ">", "TELEGRAM_LINK_HERE", "example", "EXAMPLE", "placeholder")):
            continue
        out.append((line, "<hidden, %d characters>" % len(plain)))
    return out


def _walk_captions(node, text):
    """Every string under a "captions" key, with the line its value starts on (0 when it cannot be found)."""
    found = []

    def walk(n):
        if isinstance(n, dict):
            for k, v in n.items():
                if k == "captions" and isinstance(v, dict):
                    for vv in v.values():
                        found.append(vv)
                else:
                    walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)

    walk(node)
    out = []
    for v in found:
        line = 0
        if isinstance(v, str) and v:
            at = text.find(v[:12])
            if at >= 0:
                line = text.count("\n", 0, at) + 1
        out.append((v, line))
    return out


def _check_arabic(rel, text):
    if os.path.splitext(rel)[1].lower() not in DATA_EXTS:
        return []
    out = []
    for m in re.finditer(r"[\u0600-\u06FF][\u0600-\u06FF\s\.,،!؟:؛()\-]{39,}", text):
        out.append((text.count("\n", 0, m.start()) + 1, "<hidden, %d characters>" % len(m.group(0))))
    return out


# --------------------------------------------------------------------------------------------- key material
def key_forms(path):
    """The forms of one key file: raw bytes, hex, base64 and urlsafe base64, with and without padding."""
    try:
        raw = open(path, "rb").read()
    except OSError:
        return []
    text = raw.decode("utf-8", "replace").strip()
    seeds = []
    if re.fullmatch(r"[0-9a-fA-F]{64}", text):
        seeds.append(("hex seed", bytes.fromhex(text)))
    if re.fullmatch(r"[0-9a-fA-F]{128}", text):
        seeds.append(("hex public key", bytes.fromhex(text)))
    if raw:
        seeds.append(("raw bytes", raw.strip()))
    forms = []
    for label, blob in seeds:
        if not blob:
            continue
        forms.append((label + " raw", blob))
        forms.append((label + " hex", blob.hex().encode()))
        forms.append((label + " hex upper", blob.hex().upper().encode()))
        for name, enc in (("base64", base64.b64encode(blob)),
                          ("base64 no pad", base64.b64encode(blob).rstrip(b"=")),
                          ("urlsafe base64", base64.urlsafe_b64encode(blob)),
                          ("urlsafe base64 no pad", base64.urlsafe_b64encode(blob).rstrip(b"="))):
            forms.append((label + " " + name, enc))
    return [(label, needle) for label, needle in forms if len(needle) >= 16]


def auto_key_files(tree):
    """Key files that exist next to the program on the laptop. The private seeds never sit in the tree."""
    return [os.path.join(tree, n) for n in ("update_key.pub", "cmd_key.pub") if os.path.exists(os.path.join(tree, n))]


def scan_key_material(rel, blob, forms):
    hits = []
    for label, needle in forms:
        at = blob.find(needle)
        while at >= 0:
            line = blob.count(b"\n", 0, at) + 1
            hits.append(("signing_key_material", rel, line, "<%s, %d bytes, value not printed>" % (label, len(needle))))
            at = blob.find(needle, at + 1)
    return hits


# --------------------------------------------------------------------------------------------- scanning
def scan_text(rel, text, forms):
    hits = []
    for rule in CONTENT_RULES:
        for m in re.finditer(rule["pattern"], text):
            value = m.group(0)
            if rule.get("accept") and not rule["accept"](value, text, m):
                continue
            line_start = text.rfind("\n", 0, m.start()) + 1
            line_end = text.find("\n", m.start())
            line_text = text[line_start: line_end if line_end >= 0 else len(text)]
            if rule.get("except") and rule["except"](rel, line_text):
                continue
            line = text.count("\n", 0, m.start()) + 1
            hits.append((rule["name"], rel, line, _redact(rule["kind"], value)))
    for rule in FILE_RULES:
        for line, preview in rule["check"](rel, text):
            hits.append((rule["name"], rel, line, preview))
    if forms:
        hits.extend(scan_key_material(rel, text.encode("utf-8", "replace"), forms))
    return hits


def _redact(kind, value):
    if kind == "secret":
        return "\"%s...\" (%d characters, the value is not printed)" % (value[:4], len(value))
    return "<hidden, %d characters>" % len(value)


def path_hits(rel):
    return [(name, rel, 0, why) for name, why, test in PATH_RULES if test(rel)]


def scan_tree(tree, forms):
    hits, scanned = [], 0
    for base, dirs, files in os.walk(tree):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(files):
            p = os.path.join(base, f)
            rel = os.path.relpath(p, tree).replace(os.sep, "/")
            scanned += 1
            hits.extend(path_hits(rel))
            blob = open(p, "rb").read()
            try:
                text = blob.decode("utf-8")
            except UnicodeDecodeError:
                hits.append(("binary_file", rel, 0, "not UTF-8 text: a binary file does not belong in a public tree"))
                continue
            hits.extend(scan_text(rel, text, forms))
    return hits, scanned


def staged_files(tree):
    """Paths git has staged for the next commit, plus their staged content."""
    try:
        out = subprocess.check_output(["git", "-C", tree, "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
                                      stderr=subprocess.STDOUT)
    except (OSError, subprocess.CalledProcessError) as e:
        raise SystemExit("audit: cannot read the staged paths (%s). No push without a completed audit." % e)
    paths = [l.strip() for l in out.decode("utf-8", "replace").splitlines() if l.strip()]
    files = []
    for rel in paths:
        try:
            blob = subprocess.check_output(["git", "-C", tree, "show", ":" + rel], stderr=subprocess.STDOUT)
        except subprocess.CalledProcessError:
            blob = b""
        files.append((rel, blob))
    return files


def scan_staged(tree, forms):
    hits, files = [], staged_files(tree)
    for rel, blob in files:
        hits.extend(path_hits(rel))
        try:
            text = blob.decode("utf-8")
        except UnicodeDecodeError:
            hits.append(("binary_file", rel, 0, "not UTF-8 text: a binary file does not belong in a public tree"))
            continue
        hits.extend(scan_text(rel, text, forms))
    return hits, len(files)


def print_rules():
    print("content rules (searched in every file, one regex each):")
    for r in CONTENT_RULES:
        print("  %-26s %-9s %s" % (r["name"], r["kind"], r["pattern"]))
        print("  %-26s %-9s %s" % ("", "", r["why"]))
    print("file rules (run once per file):")
    for r in FILE_RULES:
        print("  %-26s %-9s %s" % (r["name"], r["kind"], r["why"]))
    print("path rules (checked on the name):")
    for name, why, _test in PATH_RULES:
        print("  %-26s %-9s %s" % (name, "", why))
    print("key rules (only with --key-file, or for update_key.pub / cmd_key.pub when present):")
    print("  %-26s %-9s %s" % ("signing_key_material", "",
                               "the key's raw bytes, hex (lower and upper), base64 and urlsafe base64, padded and not"))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Public-tree audit: the pre-push gate.")
    ap.add_argument("--tree", default=TREE)
    ap.add_argument("--staged", action="store_true", help="scan only the paths git has staged")
    ap.add_argument("--key-file", action="append", default=[], help="also search for this key's raw/hex/base64 forms")
    ap.add_argument("--list-rules", action="store_true", help="print every rule and its pattern")
    a = ap.parse_args(argv)
    if a.list_rules:
        print_rules()
        return 0
    tree = os.path.abspath(a.tree)
    forms = []
    for p in list(a.key_file) + auto_key_files(tree):
        forms.extend(key_forms(p))
    try:
        if a.staged:
            hits, count = scan_staged(tree, forms)
            what = "staged paths"
        else:
            hits, count = scan_tree(tree, forms)
            what = "files in the tree"
    except SystemExit as e:
        print(e)
        return 2
    print("audit: %s, %d %s, %d key forms" % (tree, count, what, len(forms)))
    seen = set()
    for name, rel, line, preview in hits:
        key = (name, rel, line, preview)
        if key in seen:
            continue
        seen.add(key)
        print("  HIT  %-26s %s:%d  %s" % (name, rel, line, preview))
    if hits:
        print("audit: %d hit(s). The push does not happen." % len(seen))
        return 1
    print("audit: no hits. Nothing from the rules above is in this %s." % ("index" if a.staged else "tree"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
