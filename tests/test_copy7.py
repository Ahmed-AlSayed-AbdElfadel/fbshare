"""Copy 7: the nine items of Rio's second review."""
import json, os, sys, tempfile, time, types, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from fbshare import bridge, driver as D, guards, keyimport, main as M, orderfile, signing, store as SM, appsettings
from fbshare.vision import Vision
from PIL import Image, ImageDraw

SEED = bytes([21] * 32); PUB = signing.public_key(SEED).hex()

class TBridgeSpawn(unittest.TestCase):
    def test_spawn_never_builds_a_live_command_line(self):
        root = tempfile.mkdtemp(); seen = []
        old = bridge.subprocess.Popen
        bridge.subprocess.Popen = lambda argv, **kw: (seen.append(argv), types.SimpleNamespace(pid=1))[1]
        try:
            b = bridge.Bridge(root, send_text=lambda t: None, run=lambda *a, **k: (0, "", False), pids=lambda: [],
                              now=lambda: 1000.0, sleep=lambda s: None)
            b._spawn(False); b._spawn(True)
        finally:
            bridge.subprocess.Popen = old
        self.assertEqual(len(seen), 2)
        for argv in seen:
            self.assertNotIn("--live", argv)
            self.assertIn("run", argv)
    def test_bridge_source_has_no_live_flag(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "fbshare", "bridge.py"), encoding="utf-8").read()
        self.assertNotIn('"--live"', src)

def store_at(root, dry_pages=("mybag",), failed_pages=()):
    st = SM.Store(os.path.join(root, "fbshare.sqlite"))
    ids = {}
    n = 100
    for p in ("mybag", "khatwa"):
        rows = []
        for _ in range(2):
            n += 1
            gid = "1000%03d" % n
            rows.append({"group_id": gid, "name": p + gid[-2:], "url": "https://www.facebook.com/groups/" + gid})
        st.import_rows(p, rows, (p,))
        ids[p] = rows[0]["group_id"]
    for p in dry_pages:
        st.record(ids[p], "dry_ok", None, "", None, "r0", "dry")
    for p in failed_pages:
        st.record(ids[p], "failed", "vision", "", None, "r0", "dry")
    return st

def order_file(root, now=None):
    body = orderfile.make_body(5, now=now or time.time(), ttl=10 ** 6)
    sig = signing.sign(SEED, orderfile.canon(body)).hex()
    p = os.path.join(root, "order.json"); json.dump({"alg": "ed25519", "body": body, "sig": sig}, open(p, "w")); return p

class TDryRunGate(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(); open(os.path.join(self.root, "update_key.pub"), "w").write(PUB)
    def test_failed_dry_attempt_does_not_open_the_gate(self):
        store_at(self.root, dry_pages=(), failed_pages=("mybag",))
        order, why = M._live_gate(self.root, order_file(self.root), models_ok=True)
        self.assertIsNone(order); self.assertEqual(why, "dry_run_required")
    def test_every_page_needs_its_own_successful_dry_run(self):
        store_at(self.root, dry_pages=("mybag",))
        p = order_file(self.root)
        order, why = M._live_gate(self.root, p, models_ok=True, pages=["mybag", "khatwa"])
        self.assertIsNone(order); self.assertEqual(why, "dry_run_required_for_page:khatwa")
        order, why = M._live_gate(self.root, p, models_ok=True, pages=["mybag"])
        self.assertIsNotNone(order)

def shot(w=400, h=300):
    im = Image.new("RGB", (w, h), (235, 235, 235)); d = ImageDraw.Draw(im)
    d.rectangle((50, 50, 150, 100), fill=(30, 90, 200))
    for x in range(60, 140, 10): d.rectangle((x, 60, x + 4, 90), fill=(255, 255, 255))
    return im

class TCaptionShape(unittest.TestCase):
    def driver(self, captions):
        from fbshare import anchors
        root = tempfile.mkdtemp(); im = shot()
        cal = anchors.empty({"w": 400, "h": 300})
        for n in anchors.ITEMS: anchors.record(cal, n, (50, 50, 150, 100), im)
        anchors.save(os.path.join(root, "calibration.json"), cal)
        cfg = dict(appsettings.DEFAULTS); cfg["captions"] = captions
        cfg["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890"}      # req 91
        fake = lambda m, s, a, t, to: json.dumps({"element": "x", "x": 100, "y": 75, "confidence": 0.9, "match": True})
        class S:
            def grab(s): return im.copy()
            def window_rect(s, t=None): return None
        class Mo:
            def click_box(s, box, rng, sleep): return (100, 75)
            def in_corner(s): return False
            def type_text(s, t): pass
        return D.Driver(root, cfg, "dry", vision=Vision(fake, cfg), screen=S(), mouse=Mo(), run_id="t", sleep=lambda s: None)
    def test_a_list_caption_is_an_error_not_the_first_variant(self):
        d = self.driver({"mybag": ["first variant", "second"]})
        with self.assertRaises(guards.Refuse) as c: d.caption_for({"page": "mybag"})
        self.assertTrue(c.exception.why.startswith("caption_must_be_a_string"))
    def test_a_string_caption_is_used(self):
        self.assertEqual(self.driver({"mybag": "one line"}).caption_for({"page": "mybag"}), "one line")
    def test_post_kind_comment_no_longer_says_it_never_changes_a_click(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "fbshare", "driver.py"), encoding="utf-8").read()
        self.assertNotIn("never used to", src)

class TKeyImport(unittest.TestCase):
    def test_json_source_is_imported_without_printing_the_key(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "config.json")
        key = "AIza" + "Q" * 33
        json.dump({"vision": {"api_key": key}}, open(p, "w"))
        saved = []
        res = keyimport.import_key(p, save=saved.append)
        self.assertEqual(saved, [key])
        self.assertEqual(res["kind"], "json"); self.assertEqual(res["chars"], len(key))
        self.assertNotIn(key, json.dumps(res))
    def test_json_without_a_key_is_refused(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "config.json"); json.dump({"captions": {}}, open(p, "w"))
        with self.assertRaises(keyimport.KeyImportError) as c: keyimport.import_key(p, save=lambda k: None)
        self.assertEqual(c.exception.why, "no_key_in_json")
    def test_missing_source_is_refused(self):
        with self.assertRaises(keyimport.KeyImportError) as c: keyimport.import_key(os.path.join(tempfile.mkdtemp(), "nope"), save=lambda k: None)
        self.assertEqual(c.exception.why, "source_not_found")
    def test_plain_key_file_is_imported(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "k.txt"); key = "AIza" + "Z" * 33
        open(p, "w").write(key + "\n")
        saved = []
        res = keyimport.import_key(p, save=saved.append)
        self.assertEqual(saved, [key]); self.assertEqual(res["kind"], "text")

class TNoPersonalData(unittest.TestCase):
    def test_no_real_chat_id_in_the_tree(self):
        real = "-5515" + "055082"
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        hits = []
        for sub in ("fbshare", "tests", "docs"):
            for dirpath, _d, files in os.walk(os.path.join(base, sub)):
                for f in files:
                    if not f.endswith((".py", ".md", ".json")):
                        continue
                    p = os.path.join(dirpath, f)
                    if os.path.basename(p) == "manifest.md":
                        continue
                    if real in open(p, encoding="utf-8", errors="replace").read():
                        hits.append(os.path.relpath(p, base))
        self.assertEqual(hits, [])
if __name__ == "__main__":
    unittest.main()
