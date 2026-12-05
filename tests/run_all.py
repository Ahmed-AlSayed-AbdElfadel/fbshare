"""Runs every test file and writes docs/test_list.md: one row per test with pass/fail and the request numbers it names.
Usage: python3 tests/run_all.py [--out docs/test_list.md]"""
import importlib.util
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

COUNT_WORDS = ("windows", "groups", "screens", "items", "seconds", "tests", "calls", "shots", "post", "posts",
               "pages", "days", "pixels", "px", "mb", "min", "s")


def request_numbers(name):
    toks = name.split("_")
    out = []
    for i, tok in enumerate(toks):
        m2 = re.match(r"^req(\d+)$", tok)
        if m2:
            n = int(m2.group(1))
            if 1 <= n <= 157 and n not in out:
                out.append(n)
            continue
        if not tok.isdigit():
            continue
        if (toks[i + 1] if i + 1 < len(toks) else "") in COUNT_WORDS:
            continue
        n = int(tok)
        if 1 <= n <= 157 and n not in out:
            out.append(n)
    return out


def main(argv):
    out_path = os.path.join(ROOT, "docs", "test_list.md")
    if "--out" in argv:
        out_path = argv[argv.index("--out") + 1]
    files = sorted(f for f in os.listdir(HERE) if f.startswith("test_") and f.endswith(".py"))
    rows = []
    loader = unittest.TestLoader()
    for f in files:
        mod = _load(os.path.join(HERE, f), "fbshare_test_" + f[:-3])
        suite = loader.loadTestsFromModule(mod)
        for case in _iter(suite):
            name = case.id().split(".")[-1]
            cls = case.id().split(".")[-2]
            res = unittest.TestResult()
            case.run(res)
            ok = not res.failures and not res.errors
            why = ""
            if res.failures:
                why = res.failures[0][1].strip().splitlines()[-1][:120]
            elif res.errors:
                why = res.errors[0][1].strip().splitlines()[-1][:120]
            rows.append({"file": f, "class": cls, "test": name, "ok": ok, "why": why, "reqs": request_numbers(name)})
    passed = sum(1 for r in rows if r["ok"])
    lines = ["# Test list", "",
             "%d tests, %d pass, %d fail." % (len(rows), passed, len(rows) - passed), "",
             "Run everything with: `python3 tests/run_all.py`. Request numbers come from the test name.", "",
             "| # | file | test | result | requests | note |", "|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        lines.append("| %d | %s | %s::%s | %s | %s | %s |" % (
            i, r["file"], r["class"], r["test"], "PASS" if r["ok"] else "FAIL",
            ", ".join(str(n) for n in r["reqs"]) or "-", r["why"]))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("%d tests, %d pass, %d fail -> %s" % (len(rows), passed, len(rows) - passed, out_path))
    return 0 if passed == len(rows) else 1


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _iter(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from _iter(t)
        else:
            yield t


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
