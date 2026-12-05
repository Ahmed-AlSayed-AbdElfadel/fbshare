"""Regenerates docs/requests_table.md and docs/manifest.md from the tree.
Run: python3 docs/make_tables.py
Nothing here judges a request: every row names the test or the file that mentions it, and Laptop Done stays "no"
until a real dry window on the laptop produces logs, shots and Gemini JSON."""
import hashlib
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COUNT_WORDS = ("windows", "groups", "screens", "items", "seconds", "tests", "calls", "shots", "post", "posts",
               "pages", "days", "pixels", "px", "mb", "min", "s")
COMMIT = "(filled by whoever pushes this copy)"


def tests_by_request():
    out = {}
    tdir = os.path.join(ROOT, "tests")
    for f in sorted(os.listdir(tdir)):
        if not (f.startswith("test_") and f.endswith(".py")):
            continue
        for m in re.finditer(r"def (test_\w+)", open(os.path.join(tdir, f), encoding="utf-8").read()):
            name = m.group(1)
            toks = name.split("_")
            for i, tok in enumerate(toks):
                m2 = re.match(r"^req(\d+)$", tok)
                if m2:
                    n = int(m2.group(1))
                    if 1 <= n <= 157:
                        out.setdefault(n, []).append("%s::%s" % (f, name))
                    continue
                if not tok.isdigit():
                    continue
                if (toks[i + 1] if i + 1 < len(toks) else "") in COUNT_WORDS:
                    continue
                n = int(tok)
                if 1 <= n <= 157:
                    out.setdefault(n, []).append("%s::%s" % (f, name))
    return out


def files_by_request():
    out = {}
    pdir = os.path.join(ROOT, "fbshare")
    for f in sorted(os.listdir(pdir)):
        if not f.endswith(".py"):
            continue
        txt = open(os.path.join(pdir, f), encoding="utf-8").read()
        for m in re.finditer(r"\breqs?\b\.?\s*((?:\d{1,3}(?:\s*[,/–-]\s*|\s+and\s+)?)+)", txt):
            for n in re.findall(r"\d{1,3}", m.group(1)):
                n = int(n)
                if 1 <= n <= 157:
                    out.setdefault(n, set()).add(f)
    return out


def requests_table():
    t = tests_by_request(); c = files_by_request()
    rows = []
    for n in range(1, 158):
        tests = sorted(set(t.get(n, [])))
        logic = ", ".join(tests) if tests else "no simulator test"
        rows.append((n, logic, "no", ", ".join(sorted(c.get(n, []))) or "-"))
    logic_done = sum(1 for r in rows if r[1] != "no simulator test")
    lines = ["# Requests table (157) - fbshare 4.0.0", "",
             "Copy: review copy 6. Commit: " + COMMIT, "",
             "Logic Done = a simulator test in this tree proves the logic. Laptop Done = a real dry window on the laptop proved it.",
             "Logic Done: %d of 157. Laptop Done: 0 of 157. Neither number is a claim about the real screen." % logic_done, "",
             "| # | Logic Done (simulator) | Laptop Done (real UI) | Code that mentions it |",
             "|---|---|---|---|"]
    for n, logic, laptop, files in rows:
        lines.append("| %d | %s | %s | %s |" % (n, logic, laptop, files))
    path = os.path.join(ROOT, "docs", "requests_table.md")
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return path, logic_done


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def manifest():
    lines = ["# File manifest - fbshare 4.0.0, review copy 6", "",
             "Commit: " + COMMIT + " (the hash of the pushed commit, added by whoever pushes this copy).", "",
             "Every shipped file with its SHA-256. RELEASE.sig covers the installable files (fbshare/*.py, tests/*.py,",
             "VERSION, README.md, config.example.json, .gitignore); the hashes here let Rio check the copy he reads", "",
             "| file | bytes | sha256 |", "|---|---|---|"]
    total = 0
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "logs", "backups", "anchors", "screen_cases", ".git")]
        for f in sorted(files):
            p = os.path.join(base, f)
            rel = os.path.relpath(p, ROOT)
            if rel.startswith("logs" + os.sep) or rel.startswith("backups" + os.sep):
                continue
            total += 1
            lines.append("| %s | %d | %s |" % (rel, os.path.getsize(p), sha256(p)))
    lines.insert(4, "%d files." % total)
    path = os.path.join(ROOT, "docs", "manifest.md")
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return path, total


if __name__ == "__main__":
    p1, n = requests_table()
    p2, total = manifest()
    print("wrote %s (logic done %d/157)" % (p1, n))
    print("wrote %s (%d files)" % (p2, total))
