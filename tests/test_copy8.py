"""Copy 8: Rio's two audit conditions, plus the key-import chain and the manifest tree hash.

Every sample secret here is built by concatenation at run time, so this file never puts a key-shaped string in
the tree and docs/audit_public.py still passes on it.
"""
import base64
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fbshare import keyimport, main as M

AUDIT = os.path.join(ROOT, "docs", "audit_public.py")
GOOGLE_KEY = "AI" + "za" + "B" * 35
GHP = "gh" + "p_" + "C" * 36
PAT = "github" + "_pat_" + "D" * 30
TG = "123456789" + ":" + "E" * 35
HEX64 = "a" * 64
PEM = "-----BEGIN " + "RSA PRIVATE KEY-----"


def run_audit(args):
    p = subprocess.run([sys.executable, AUDIT] + args, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def tree_with(files):
    root = tempfile.mkdtemp()
    for rel, body in files.items():
        p = os.path.join(root, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(p), exist_ok=True) if os.path.dirname(p) else None
        mode = "wb" if isinstance(body, bytes) else "w"
        with open(p, mode) as f:
            f.write(body)
    return root


class TAuditGate(unittest.TestCase):
    def test_the_shipped_tree_passes_the_gate(self):
        code, out = run_audit([])
        self.assertEqual(code, 0, out)
        self.assertIn("no hits", out)

    def test_every_secret_pattern_is_caught(self):
        cases = {"google": GOOGLE_KEY, "ghp": GHP, "pat": PAT, "pem": PEM, "telegram": TG, "hex64": HEX64,
                 "base64": base64.b64encode(bytes(range(32))).decode(),
                 "base64url": base64.urlsafe_b64encode(bytes(range(32))).rstrip(b"=").decode()}
        for name, value in cases.items():
            root = tree_with({"note.txt": "x " + value + "\n"})
            code, out = run_audit(["--tree", root])
            self.assertEqual(code, 1, "%s was not caught:\n%s" % (name, out))
            self.assertIn("HIT", out)
            self.assertNotIn(value, out, "the audit printed the value it caught")

    def test_each_rule_name_is_reported(self):
        expected = {"google_api_key": GOOGLE_KEY, "github_token_ghp": GHP, "github_token_fine_grained": PAT,
                    "pem_private_key": PEM, "telegram_bot_token": TG, "hex64": HEX64}
        for rule, value in expected.items():
            root = tree_with({"note.txt": value + "\n"})
            code, out = run_audit(["--tree", root])
            self.assertEqual(code, 1)
            self.assertIn(rule, out)

    def test_real_personal_data_is_caught(self):
        root = tree_with({
            "a.txt": "https://www.facebook.com/groups/" + "1" * 15 + "\n",
            "b.txt": "id " + "2" * 16 + "\n",
            "c.txt": "https://" + "t." + "me/" + "mybag_news\n",
            "d.json": json.dumps({"captions": {"mybag": "Buy the bag today and join the telegram group for news"}}),
            "e.txt": "\u0627\u0634\u062a\u0631\u064a \u0627\u0644\u0634\u0646\u0637\u0629 \u062f\u0644\u0648\u0642\u062a\u064a "
                     "\u0648\u0627\u0646\u0636\u0645 \u0644\u0644\u062c\u0631\u0648\u0628 \u0639\u0634\u0627\u0646 \u062a\u0639\u0631\u0641 \u0643\u0644 \u062c\u062f\u064a\u062f\n",
        })
        code, out = run_audit(["--tree", root])
        self.assertEqual(code, 1, out)
        for rule in ("facebook_group_url", "facebook_group_id", "telegram_link", "caption_real_text",
                     "long_arabic_data_text"):
            self.assertIn(rule, out)
        self.assertNotIn("1" * 15, out)
        self.assertNotIn("mybag_news", out)

    def test_a_short_placeholder_id_inside_a_url_is_not_a_hit(self):
        root = tree_with({"t.txt": "https://www.facebook.com/groups/1000000\n"})
        code, out = run_audit(["--tree", root])
        self.assertEqual(code, 0, out)

    def test_paths_that_never_leave_the_laptop_are_refused(self):
        root = tree_with({"logs/run.jsonl": "{}\n", "config.json": "{}\n", "x.sqlite": "x", "calibration.json": "{}",
                          "chrome_profile/Default/Cookies": "x", "groups.csv": "group_id\n", "shot.png": b"\x89PNG\r\n",
                          "priv.key": "x", "anchors/a.png": b"\x89PNG\r\n"})
        code, out = run_audit(["--tree", root])
        self.assertEqual(code, 1, out)
        for rule in ("log_file", "local_config", "database", "calibration_file", "chrome_profile", "group_list",
                     "screenshot", "private_key_file"):
            self.assertIn(rule, out)

    def test_a_signing_key_is_caught_in_every_form(self):
        seed = bytes([7] * 32)
        keyfile = os.path.join(tempfile.mkdtemp(), "KEY")
        open(keyfile, "w").write(seed.hex() + "\n")
        root = tree_with({"hex.txt": seed.hex() + "\n",
                          "b64.txt": base64.b64encode(seed).decode() + "\n",
                          "url.txt": base64.urlsafe_b64encode(seed).decode() + "\n",
                          "raw.bin": b"pre" + seed + b"post"})
        code, out = run_audit(["--tree", root, "--key-file", keyfile])
        self.assertEqual(code, 1, out)
        self.assertIn("signing_key_material", out)
        self.assertNotIn(seed.hex(), out)

    def test_the_staged_index_is_checked_before_a_push(self):
        if shutil.which("git") is None:
            self.skipTest("git is not installed here")
        root = tempfile.mkdtemp()
        git = lambda *a: subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True)
        git("init", "-q", ".")
        git("config", "user.email", "t@example.com")
        git("config", "user.name", "t")
        open(os.path.join(root, "ok.txt"), "w").write("clean\n")
        git("add", "ok.txt")
        code, out = run_audit(["--tree", root, "--staged"])
        self.assertEqual(code, 0, out)
        open(os.path.join(root, "bad.txt"), "w").write(GOOGLE_KEY + "\n")
        git("add", "bad.txt")
        code, out = run_audit(["--tree", root, "--staged"])
        self.assertEqual(code, 1, out)
        self.assertIn("google_api_key", out)

    def test_list_rules_shows_the_exact_patterns(self):
        code, out = run_audit(["--list-rules"])
        self.assertEqual(code, 0)
        for token in ("AIza[0-9A-Za-z_\\-]{35}", "ghp_", "github_pat_", "PRIVATE KEY", "hex64", "base64url_32b",
                      "fb\\.com)/groups", "t\\.me/"):
            self.assertIn(token, out)

    def test_evidence_says_no_push_happens_without_the_audit(self):
        text = open(os.path.join(ROOT, "docs", "evidence.md"), encoding="utf-8").read()
        self.assertIn("no push happens without", text.lower())
        self.assertIn("audit_public.py", text)


class TImportPrivacy(unittest.TestCase):
    def test_the_import_result_holds_no_run_of_key_characters(self):
        key = GOOGLE_KEY
        path = os.path.join(tempfile.mkdtemp(), "config.json")
        json.dump({"vision": {"api_key": key}}, open(path, "w"))
        res = keyimport.import_key(path, save=lambda k: None)
        text = json.dumps(res) + repr(res)
        self.assertNotIn(key, text)
        for i in range(len(key) - 7):
            self.assertNotIn(key[i:i + 8], text, "an 8-character run of the key reached the result")

    def test_the_printed_import_line_holds_no_run_of_key_characters(self):
        key = GOOGLE_KEY
        path = os.path.join(tempfile.mkdtemp(), "k.txt")
        open(path, "w").write(key + "\n")
        old = keyimport.secrets_store.save_key
        keyimport.secrets_store.save_key = lambda k, add=False: None
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                code = M.cmd_import_key(type("A", (), {"source": path})())
        finally:
            keyimport.secrets_store.save_key = old
        out = buf.getvalue()
        self.assertEqual(code, 0, out)
        self.assertIn("characters", out)
        self.assertIn("not printed", out)
        for i in range(len(key) - 7):
            self.assertNotIn(key[i:i + 8], out, "an 8-character run of the key reached the printed line")

    def test_the_key_import_doc_names_the_whole_chain(self):
        text = open(os.path.join(ROOT, "docs", "key_import.md"), encoding="utf-8").read()
        for token in (".fbshare_gemini.key", "DPAPI", "import-key", "source", "kind", "character count",
                      "never appears in chat", "screenshot"):
            self.assertIn(token, text)


class TManifestTreeHash(unittest.TestCase):
    def rows(self):
        manifest = os.path.join(ROOT, "docs", "manifest.md")
        rows, stated = [], None
        for line in open(manifest, encoding="utf-8"):
            m = re.match(r"^\| ([^|]+) \| (\d+) \| ([0-9a-f]{64}) \|$", line.strip())
            if m:
                rows.append((m.group(1).strip(), int(m.group(2)), m.group(3)))
            m2 = re.match(r"^Tree hash: ([0-9a-f]{64})$", line.strip())
            if m2:
                stated = m2.group(1)
        return rows, stated

    def test_the_manifest_states_a_tree_hash_that_recomputes(self):
        rows, stated = self.rows()
        self.assertTrue(rows, "the manifest has no rows")
        self.assertIsNotNone(stated, "the manifest has no tree-hash line")
        body = "".join("%s  %s\n" % (digest, rel) for rel, _size, digest in sorted(rows))
        self.assertEqual(stated, hashlib.sha256(body.encode("utf-8")).hexdigest())

    def test_one_changed_byte_changes_the_tree_hash(self):
        rows, stated = self.rows()
        body = lambda rs: "".join("%s  %s\n" % (d, r) for r, _s, d in sorted(rs))
        broken = [(r, s, ("f" if d[0] != "f" else "e") + d[1:]) for r, s, d in rows[:1]] + rows[1:]
        self.assertNotEqual(stated, hashlib.sha256(body(broken).encode("utf-8")).hexdigest())


if __name__ == "__main__":
    unittest.main()
