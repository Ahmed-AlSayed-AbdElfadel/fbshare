"""Regenerates the two tables and then checks every manifest row against the real tree.
Run as the last step before zipping: python3 docs/selfcheck.py
Exit code 0 means every row matches a real file, there are no duplicates, and no stale root table exists."""
import hashlib
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    subprocess.check_call([sys.executable, os.path.join(ROOT, "docs", "make_tables.py")])
    manifest = os.path.join(ROOT, "docs", "manifest.md")
    rows = []
    for line in open(manifest, encoding="utf-8"):
        m = re.match(r"^\| ([^|]+) \| (\d+) \| ([0-9a-f]{64}) \|$", line.strip())
        if m:
            rows.append((m.group(1).strip(), int(m.group(2)), m.group(3)))
    problems, seen = [], set()
    for rel, size, digest in rows:
        if rel in seen:
            problems.append("duplicate row: " + rel)
        seen.add(rel)
        p = os.path.join(ROOT, *rel.split("/"))
        if not os.path.exists(p):
            problems.append("missing file: " + rel)
            continue
        if os.path.getsize(p) != size:
            problems.append("size differs: %s (%d in tree, %d in manifest)" % (rel, os.path.getsize(p), size))
        if sha256(p) != digest:
            problems.append("sha differs: " + rel)
    stated = None
    for line in open(manifest, encoding="utf-8"):
        m = re.match(r"^Tree hash: ([0-9a-f]{64})$", line.strip())
        if m:
            stated = m.group(1)
    body = "".join("%s  %s\n" % (digest, rel) for rel, _size, digest in sorted(rows))
    recomputed = hashlib.sha256(body.encode("utf-8")).hexdigest()
    if stated is None:
        problems.append("manifest has no tree-hash line")
    elif stated != recomputed:
        problems.append("tree hash differs: stated %s, recomputed %s" % (stated, recomputed))
    if os.path.exists(os.path.join(ROOT, "requests_table.md")):
        problems.append("stale root requests_table.md exists")
    table = os.path.join(ROOT, "docs", "requests_table.md")
    print("manifest rows: %d" % len(rows))
    print("docs/requests_table.md: %d bytes, sha256 %s" % (os.path.getsize(table), sha256(table)))
    print("docs/manifest.md: %d bytes" % os.path.getsize(manifest))
    print("tree hash: %s (recomputed from the table rows)" % recomputed)
    if problems:
        print("PROBLEMS:")
        for p in problems:
            print("  " + p)
        return 1
    print("every manifest row matches a real file (size and sha256), the tree hash recomputes, no duplicates, "
          "no stale root table")
    return 0


if __name__ == "__main__":
    sys.exit(main())
