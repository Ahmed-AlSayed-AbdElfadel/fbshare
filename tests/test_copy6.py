"""Copy 6: calibration report fields, the reel/normal check, the rollback path, and the update signature gate."""
import json, os, sys, tempfile, unittest, zipfile, io
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from PIL import Image, ImageDraw
from fbshare import anchors, calibrate, driver as D, rollback, signing, updater, appsettings, guards
from fbshare.vision import Vision

def shot(w=400, h=300, mark=False):
    im = Image.new("RGB", (w, h), (235, 235, 235)); d = ImageDraw.Draw(im)
    d.rectangle((50, 50, 150, 100), fill=(30, 90, 200) if not mark else (250, 200, 0))
    for x in range(60, 140, 10): d.rectangle((x, 60, x + 4, 90), fill=(255, 255, 255))
    d.rectangle((200, 200, 300, 250), fill=(200, 40, 40))
    for x in range(210, 290, 10): d.rectangle((x, 210, x + 4, 240), fill=(255, 255, 255))
    return im

class TCalibrationReport(unittest.TestCase):
    def test_calibration_writes_the_report_fields_and_anchor_images(self):
        root = tempfile.mkdtemp(); im = shot(); points = iter([(50, 50), (150, 100)] * 20)
        class S:
            def grab(s): return im.copy()
            def window_rect(s, t=None): return {"left": 0, "top": 0, "width": 400, "height": 300, "title": "facebook"}
        class M:
            def pos(s): return next(points)
        rc = calibrate.run(root, say=lambda *a: None, screen=S(), mouse=M(), ask=lambda p: "", sleep=lambda s: None, seconds=0)
        self.assertEqual(rc, 0)
        data = json.load(open(os.path.join(root, "calibration.json")))
        self.assertEqual(data["post_kind"], "normal")
        self.assertEqual(data["zoom"], 100)
        self.assertIn("profile", data)
        self.assertIn("dpi_scale", data)
        self.assertIn("3.4.2", data["note"])
        self.assertTrue(os.path.exists(os.path.join(root, "anchors", "share_button.png")))
        f = calibrate.report_fields(data, root)
        for k in ("profile_path", "window_size", "screen", "dpi_scale", "zoom", "chrome_version", "post_kind", "coordinates", "controls"):
            self.assertIn(k, f)
        self.assertEqual(f["window_size"], "400x300")
        self.assertIn("share_button", f["coordinates"])
    def test_calibration_kind_is_recorded_for_reel(self):
        root = tempfile.mkdtemp(); im = shot(); points = iter([(50, 50), (150, 100)] * 20)
        class S:
            def grab(s): return im.copy()
            def window_rect(s, t=None): return None
        class M:
            def pos(s): return next(points)
        calibrate.run(root, say=lambda *a: None, screen=S(), mouse=M(), ask=lambda p: "", sleep=lambda s: None, seconds=0, kind="reel")
        self.assertEqual(json.load(open(os.path.join(root, "calibration.json")))["post_kind"], "reel")

def make_driver(post_kind_cfg=None, cal_kind="normal", observed="normal", captions=None):
    root = tempfile.mkdtemp(); im = shot()
    cal = anchors.empty({"w": 400, "h": 300}); cal["post_kind"] = cal_kind
    for n in anchors.ITEMS: anchors.record(cal, n, (50, 50, 150, 100), im)
    anchors.save(os.path.join(root, "calibration.json"), cal)
    cfg = dict(appsettings.DEFAULTS); cfg["captions"] = captions or {"mybag": "hello"}
    cfg["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890"}      # req 91
    if post_kind_cfg: cfg["post_kind"] = post_kind_cfg
    def fake(m, s, a, t, to):
        return json.dumps({"element": observed if "reel" in t else "x", "x": 100, "y": 75, "confidence": 0.9, "match": True})
    class S:
        def grab(s): return im.copy()
        def window_rect(s, t=None): return None
    class M:
        def click_box(s, box, rng, sleep): return (100, 75)
        def in_corner(s): return False
        def type_text(s, t): pass
    return D.Driver(root, cfg, "dry", vision=Vision(fake, cfg), screen=S(), mouse=M(), run_id="t", sleep=lambda s: None)

class TPostKind(unittest.TestCase):
    def test_observed_kind_must_match_the_configured_kind(self):
        d = make_driver({"mybag": "normal"}, observed="reel")
        with self.assertRaises(guards.Refuse) as c: d._step_open_post({"group_id": "1", "page": "mybag"})
        self.assertTrue(c.exception.why.startswith("post_kind_mismatch"))
    def test_matching_kind_passes(self):
        d = make_driver({"mybag": "reel"}, cal_kind="reel", observed="reel")
        d._step_open_post({"group_id": "1", "page": "mybag"})
        self.assertTrue(any(e["step"] == "post_kind" for e in d.events))
    def test_calibration_of_another_kind_is_refused(self):
        d = make_driver({"mybag": "reel"}, cal_kind="normal", observed="reel")
        with self.assertRaises(guards.Refuse) as c: d._step_open_post({"group_id": "1", "page": "mybag"})
        self.assertTrue(c.exception.why.startswith("calibration_kind_mismatch"))
    def test_unknown_observed_kind_is_not_guessed_and_stops_the_group(self):
        """Copy 17 moved this assertion. Before, an unreadable kind was logged and the group went on to click Share,
        which is how the first copy 16 dry run shared a reel it had never identified. Now the group stops with
        `post_kind_unknown:unparsed` and nothing is clicked."""
        d = make_driver({"mybag": "normal"}, observed="no idea")
        with self.assertRaises(guards.Refuse) as c:
            d._step_open_post({"group_id": "1", "page": "mybag"})
        self.assertEqual(c.exception.why, "post_kind_unknown:unparsed")
        self.assertTrue(any(e["step"] == "post_kind" and e["note"].startswith("unreadable:") for e in d.events))


class TRollback(unittest.TestCase):
    def test_rollback_restores_and_snapshots_first(self):
        root = tempfile.mkdtemp(); os.makedirs(os.path.join(root, "fbshare"))
        open(os.path.join(root, "fbshare", "a.py"), "w").write("new\n")
        bdir = os.path.join(root, "backups", "20260101-000000-v3.4.2"); os.makedirs(os.path.join(bdir, "fbshare"))
        open(os.path.join(bdir, "fbshare", "a.py"), "w").write("old\n")
        res = rollback.restore(root, bdir)
        self.assertEqual(open(os.path.join(root, "fbshare", "a.py")).read(), "old\n")
        self.assertTrue(os.path.isdir(res["pre_rollback_snapshot"]))
        self.assertEqual(open(os.path.join(res["pre_rollback_snapshot"], "fbshare", "a.py")).read(), "new\n")
    def test_list_backups_and_dry_run(self):
        root = tempfile.mkdtemp(); bdir = os.path.join(root, "backups", "20260101-000000-v3.4.2"); os.makedirs(bdir)
        open(os.path.join(bdir, "VERSION"), "w").write("3.4.2\n")
        self.assertEqual(rollback.list_backups(root)[0]["version"], "3.4.2")
        res = rollback.restore(root, bdir, dry_run=True)
        self.assertTrue(res["dry_run"]); self.assertFalse(os.path.exists(os.path.join(root, "VERSION")))


class TUpdateGate(unittest.TestCase):
    def build(self, version="4.0.1", tamper=False):
        tree = tempfile.mkdtemp(); os.makedirs(os.path.join(tree, "fbshare"))
        open(os.path.join(tree, "VERSION"), "w").write(version + "\n")
        for f in ("__init__.py", "main.py", "driver.py"):
            open(os.path.join(tree, "fbshare", f), "w").write("# %s\n" % f)
        seed = bytes([11] * 32)
        json.dump(signing.build_signature(tree, seed), open(os.path.join(tree, "RELEASE.sig"), "w"))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for dirpath, _d, files in os.walk(tree):
                for f in files:
                    p = os.path.join(dirpath, f)
                    z.write(p, "fbshare-main/" + os.path.relpath(p, tree))   # GitHub zips carry one top folder
        data = buf.getvalue()
        if tamper:
            out = io.BytesIO()
            with zipfile.ZipFile(io.BytesIO(data)) as zin, zipfile.ZipFile(out, "w") as zout:
                for item in zin.infolist():
                    body = zin.read(item.filename)
                    if item.filename.endswith("fbshare/main.py"):
                        body = b"# tampered\n"
                    zout.writestr(item, body)
            data = out.getvalue()
        return data, signing.public_key(seed).hex()
    def run_update(self, root, data):
        logs = []
        def fetch(url, headers=None, timeout=20):
            return b"4.0.1" if "VERSION" in url else data
        return updater.maybe_update(root, {"repo": "a/b", "branch": "main"}, logs.append, fetch=fetch), logs
    def test_tampered_release_is_refused_before_any_overwrite(self):
        data, pub = self.build(tamper=True)
        root = tempfile.mkdtemp(); os.makedirs(os.path.join(root, "fbshare"))
        open(os.path.join(root, "VERSION"), "w").write("4.0.0\n")
        open(os.path.join(root, "fbshare", "main.py"), "w").write("# original\n")
        open(os.path.join(root, "update_key.pub"), "w").write(pub)
        res, logs = self.run_update(root, data)
        self.assertEqual(res, "refused")
        self.assertEqual(open(os.path.join(root, "fbshare", "main.py")).read(), "# original\n")
        self.assertTrue(any("signature check" in l for l in logs))
    def test_good_release_installs_and_backs_up_the_replaced_file(self):
        data, pub = self.build()
        root = tempfile.mkdtemp(); os.makedirs(os.path.join(root, "fbshare"))
        open(os.path.join(root, "VERSION"), "w").write("4.0.0\n")
        open(os.path.join(root, "fbshare", "main.py"), "w").write("# original\n")
        open(os.path.join(root, "update_key.pub"), "w").write(pub)
        res, _logs = self.run_update(root, data)
        self.assertEqual(res, "updated:4.0.1")
        self.assertEqual(open(os.path.join(root, "fbshare", "main.py")).read(), "# main.py\n")
        self.assertEqual(open(os.path.join(root, ".update_backup", "4.0.0", "fbshare", "main.py")).read(), "# original\n")


if __name__ == "__main__":
    unittest.main()
