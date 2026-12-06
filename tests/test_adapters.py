import os, sys, json, tempfile, unittest, io, random
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from PIL import Image, ImageDraw
from fbshare import orderfile, audit, anchors, gemini, guards, driver, machine, appsettings, signing, main as M
from fbshare.vision import Vision, VisionStop

SEED = bytes(range(32)); PUB = signing.public_key(SEED).hex()
def order_file(d, **kw):
    body = orderfile.make_body(kw.get("id", 5), kw.get("kind", "live"), kw.get("ttl", 600), "run-1", 1, now=kw.get("now", 1000))
    sig = signing.sign(SEED, orderfile.canon(body)).hex()
    p = os.path.join(d, "o.json"); json.dump({"alg": "ed25519", "body": body, "sig": sig}, open(p, "w")); return p

class TOrder(unittest.TestCase):
    def test_valid_order_20_153(self):
        d = tempfile.mkdtemp(); b = orderfile.check(d, order_file(d), now=1100, pub=PUB); self.assertEqual(b["id"], 5)
    def test_tampered_refused_20(self):
        d = tempfile.mkdtemp(); p = order_file(d); doc = json.load(open(p)); doc["body"]["max_groups"] = 99; json.dump(doc, open(p, "w"))
        with self.assertRaises(guards.Refuse) as c: orderfile.check(d, p, now=1100, pub=PUB)
        self.assertEqual(c.exception.why, "order_bad_signature")
    def test_wrong_key_expired_dry_kind(self):
        d = tempfile.mkdtemp(); p = order_file(d)
        with self.assertRaises(guards.Refuse): orderfile.check(d, p, now=1100, pub=signing.public_key(bytes(32)).hex())
        with self.assertRaises(guards.Refuse) as c: orderfile.check(d, p, now=5000, pub=PUB)
        self.assertEqual(c.exception.why, "order_expired")
        with self.assertRaises(guards.Refuse) as c: orderfile.check(d, order_file(d, kind="dry"), now=1100, pub=PUB)
        self.assertEqual(c.exception.why, "order_not_live")
    def test_no_pubkey_refuses(self):
        d = tempfile.mkdtemp()
        with self.assertRaises(guards.Refuse) as c: orderfile.check(d, order_file(d), now=1100)
        self.assertEqual(c.exception.why, "order_no_public_key")
    def test_single_use_153(self):
        d = tempfile.mkdtemp(); p = order_file(d); b = orderfile.check(d, p, now=1100, pub=PUB); orderfile.consume(d, b)
        with self.assertRaises(guards.Refuse) as c: orderfile.check(d, p, now=1100, pub=PUB)
        self.assertEqual(c.exception.why, "order_replayed")

class TCli(unittest.TestCase):
    def test_live_without_order_refused_20(self):
        self.assertEqual(M.main(["run", "--live"]), 2)
    def test_live_with_bad_order_refused(self):
        p = os.path.join(tempfile.mkdtemp(), "x.json"); open(p, "w").write("{}")
        self.assertEqual(M.main(["run", "--live", "--order", p]), 2)
    def test_no_setting_enables_live_21(self):
        d = tempfile.mkdtemp(); json.dump({"mode_default": "live", "autostart_live_flag_allowed": True}, open(os.path.join(d, "settings.json"), "w"))
        s = appsettings.load(d); self.assertEqual(s["mode_default"], "dry"); self.assertFalse(s["autostart_live_flag_allowed"])
    def test_run_has_no_live_default(self):
        a = M.build_parser().parse_args(["run"]); self.assertFalse(a.live)
    def test_source_never_creates_flag_153(self):
        base = os.path.join(os.path.dirname(__file__), "..", "fbshare"); bad = []
        for f in os.listdir(base):
            if not f.endswith(".py"): continue
            for n, line in enumerate(open(os.path.join(base, f), encoding="utf-8"), 1):
                if "autostart_live" in line and any(w in line for w in ("open(", "touch", "write", "makedirs")): bad.append((f, n))
        self.assertEqual(bad, [])

class TAudit(unittest.TestCase):
    def test_flag_fails_audit_153(self):
        d = tempfile.mkdtemp(); open(os.path.join(d, "VERSION"), "w").write("4.0.0"); open(os.path.join(d, "autostart_live.flag"), "w").close()
        r = audit.run(d); c = {x["name"]: x for x in r["checks"]}
        self.assertFalse(c["no_autostart_flag"]["ok"]); self.assertFalse(r["ok"])
    def test_secret_in_config_fails(self):
        d = tempfile.mkdtemp(); open(os.path.join(d, "config.json"), "w").write("k AIza" + "a" * 30)
        c = {x["name"]: x for x in audit.run(d)["checks"]}; self.assertFalse(c["no_secret_in_config"]["ok"])
    def test_tampered_file_fails_signature(self):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "fbshare")); open(os.path.join(d, "VERSION"), "w").write("4.0.0")
        open(os.path.join(d, "fbshare", "a.py"), "w").write("x=1\n"); open(os.path.join(d, "update_key.pub"), "w").write(PUB)
        doc = signing.build_signature(d, SEED); json.dump(doc, open(os.path.join(d, "RELEASE.sig"), "w"))
        self.assertTrue({x["name"]: x for x in audit.run(d)["checks"]}["release_signature"]["ok"])
        open(os.path.join(d, "fbshare", "a.py"), "w").write("x=2\n")
        self.assertFalse({x["name"]: x for x in audit.run(d)["checks"]}["release_signature"]["ok"])

def screen(w=800, h=600, shade=200):
    im = Image.new("RGB", (w, h), (shade, shade, shade)); dr = ImageDraw.Draw(im)
    dr.rectangle((100, 100, 220, 150), fill=(20, 80, 200)); dr.rectangle((300, 300, 420, 350), fill=(200, 40, 40))
    for x in range(110, 210, 12): dr.rectangle((x, 110, x + 5, 140), fill=(255, 255, 255))
    for x in range(310, 410, 12): dr.rectangle((x, 310, x + 5, 340), fill=(255, 255, 255))
    return im

class TAnchors(unittest.TestCase):
    def test_record_verify_and_mismatch_148(self):
        im = screen(); cal = anchors.empty({"w": 800, "h": 600}); anchors.record(cal, "share_button", (100, 100, 220, 150), im)
        self.assertEqual(anchors.verify(cal, "share_button", im), [100, 100, 220, 150])
        im2 = im.copy(); ImageDraw.Draw(im2).rectangle((100, 100, 220, 150), fill=(250, 250, 0))
        with self.assertRaises(anchors.AnchorError) as c: anchors.verify(cal, "share_button", im2)
        self.assertTrue(c.exception.why.startswith("anchor_mismatch"))
    def test_old_calibration_rejected(self):
        p = os.path.join(tempfile.mkdtemp(), "c.json"); json.dump({"version": 1, "items": {"a": {}}}, open(p, "w"))
        with self.assertRaises(anchors.AnchorError) as c: anchors.load(p)
        self.assertEqual(c.exception.why, "calibration_old")
    def test_geometry_changes_refused(self):
        cal = anchors.empty({"w": 800, "h": 600}, {"rect": {"left": 0, "top": 0, "width": 800, "height": 600}})
        self.assertEqual(anchors.geometry_ok(cal, (1024, 768))[1], "screen_size_changed")
        self.assertEqual(anchors.geometry_ok(cal, (800, 600), {"left": 50, "top": 0, "width": 800, "height": 600})[1], "chrome_window_moved")
        self.assertTrue(anchors.geometry_ok(cal, (800, 600), {"left": 1, "top": 0, "width": 800, "height": 600})[0])
    def test_box_outside_screen_refused(self):
        with self.assertRaises(anchors.AnchorError): anchors.record(anchors.empty(), "share_button", (700, 500, 900, 700), screen())

class Scr:
    def __init__(s, img): s.img = img
    def grab(s): return s.img.copy()
    def window_rect(s, t=None): return None
class Mouse:
    def __init__(s): s.clicks = []; s.typed = []
    def click_box(s, box, rng, sleep): p = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2); s.clicks.append(p); return p
    def click_at(s, x, y, rng, sleep): s.clicks.append((x, y)); return (x, y)
    def type_text(s, t): s.typed.append(t)
    def in_corner(s): return False

def make_driver(mode, order=None, reply=None, text="G1"):
    d = tempfile.mkdtemp(); im = screen(); cal = anchors.empty({"w": 800, "h": 600})
    for n, b in (("share_button", (100, 100, 220, 150)), ("share_dialog", (100, 100, 220, 150)), ("search_field", (100, 100, 220, 150)),
                 ("first_result", (100, 100, 220, 150)), ("chip", (100, 100, 220, 150)), ("next_button", (100, 100, 220, 150)), ("caption_box", (100, 100, 220, 150)), ("post_button", (300, 300, 420, 350))):
        anchors.record(cal, n, b, im)
    anchors.save(os.path.join(d, "calibration.json"), cal)
    calls = []
    def fake(model, snap, anchor, target, timeout):
        calls.append(target)
        if "kind of post" in target:                 # copy 17: the post kind is a question, answered in words, and
            return json.dumps({"element": "reel", "x": 350, "y": 320, "confidence": 0.9, "match": True})   # it is not what these tests vary
        if reply: return json.dumps(reply(target))
        if "chip" in target or "row" in target:      # a text read: the chip (when the UI has one) or the group row
            return json.dumps({"element": text, "x": 350, "y": 320, "confidence": 0.9, "match": True})
        return json.dumps({"element": "Post", "x": 350, "y": 320, "confidence": 0.9, "match": True})
    cfg = dict(appsettings.DEFAULTS); cfg["captions"] = {"mybag": "hello"}
    cfg["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890"}      # req 91
    m = Mouse(); dr = driver.Driver(d, cfg, mode, order=order, vision=Vision(fake, cfg), screen=Scr(im), mouse=m, run_id="t", sleep=lambda s: None)
    return dr, m, calls, d

G = {"group_id": "1000000", "name": "G1", "page": "mybag", "url": "https://www.facebook.com/groups/1000000"}
class TDriver(unittest.TestCase):
    def test_dry_full_run_no_post_7_20(self):
        dr, m, calls, d = make_driver("dry"); r = machine.run_group(dr, G, "dry")
        self.assertEqual(r["result"], "dry_ok"); self.assertTrue(m.clicks)
        self.assertFalse(any(p[0] >= 300 and p[1] >= 300 for p in m.clicks))          # no click in the Post box
    def test_post_step_refused_in_dry(self):
        dr, *_ = make_driver("dry")
        with self.assertRaises(guards.Refuse): dr._step_post_click(G)
    def test_live_without_order_refused(self):
        dr, *_ = make_driver("live")
        with self.assertRaises(guards.Refuse): dr._step_post_click(G)
    def test_live_with_order_clicks_post_inside_box(self):
        dr, m, *_ = make_driver("live", order={"id": 1}); dr._step_post_click(G); self.assertEqual(m.clicks[-1], (350, 320))
    def test_live_low_conf_no_click_151(self):
        dr, m, *_ = make_driver("live", order={"id": 1}, reply=lambda t: {"element": "Post", "x": 350, "y": 320, "confidence": 0.5, "match": True})
        with self.assertRaises(VisionStop): dr._step_post_click(G)
        self.assertEqual(m.clicks, [])
    def test_live_point_outside_box_refused(self):
        dr, m, *_ = make_driver("live", order={"id": 1}, reply=lambda t: {"element": "Post", "x": 10, "y": 10, "confidence": 0.95, "match": True})
        with self.assertRaises(guards.Refuse): dr._step_post_click(G)
        self.assertEqual(m.clicks, [])
    def test_chip_mismatch_stops_group_152(self):
        # the row reads the right group, the calibrated chip reads another one: the chip guard is still the last word
        dr, *_ = make_driver("dry", reply=lambda t: {"element": "G1" if "row" in t else "Other group",
                                                     "x": 350, "y": 320, "confidence": 0.9, "match": True})
        with self.assertRaises(machine.GroupStop) as c: machine.run_group(dr, G, "dry")
        self.assertEqual(c.exception.why, "chip_mismatch_A")
    def test_row_mismatch_stops_group_before_the_click_152(self):
        dr, m, *_ = make_driver("dry", text="Other group")
        with self.assertRaises(machine.GroupStop) as c: machine.run_group(dr, G, "dry")
        self.assertEqual(c.exception.why, "target_mismatch")
        self.assertEqual([e for e in dr.events if e["step"] == "select_group"], [], "an unverified row was clicked")
        self.assertEqual(len([e for e in dr.events if e["step"] == "row_check"]), 1, "the row was not read twice")
    def test_uncalibrated_chip_logs_once_and_does_not_refuse_152(self):
        dr, m, *_ = make_driver("dry"); del dr._calibration()["items"]["chip"]
        r = machine.run_group(dr, G, "dry")
        self.assertEqual(r["result"], "dry_ok")
        lines = [e for e in dr.events if e["step"] == "chip" and e["note"] == "not_calibrated"]
        self.assertEqual(len(lines), 1)
        dr._step_confirm_group(G); dr._step_confirm_group(G)          # two more groups, same run
        lines = [e for e in dr.events if e["step"] == "chip" and e["note"] == "not_calibrated"]
        self.assertEqual(len(lines), 1, "the missing chip was logged more than once")
    def test_changed_screen_no_click_148(self):
        dr, m, *_ = make_driver("dry"); bad = screen(); ImageDraw.Draw(bad).rectangle((100, 100, 220, 150), fill=(250, 250, 0)); dr.screen = Scr(bad)
        with self.assertRaises(guards.Refuse): dr._click_item("share_button", G)
        self.assertEqual(m.clicks, [])
    def test_live_placeholder_caption_refused(self):
        dr, *_ = make_driver("live", order={"id": 1}); dr.cfg["captions"] = {"mybag": "TELEGRAM_LINK_HERE"}
        with self.assertRaises(guards.Refuse): dr._step_preview(G)

class TGemini(unittest.TestCase):
    def reply(self, txt): return json.dumps({"candidates": [{"content": {"parts": [{"text": txt}]}}]}).encode()
    def opener(self, payload):
        class R:
            def __enter__(s): return s
            def __exit__(s, *a): pass
            def read(s): return payload
        return lambda req, timeout: R()
    def test_good_reply(self):
        good = json.dumps({"element": "x", "x": 1, "y": 2, "confidence": 0.8, "match": True})
        h = gemini.HttpVision(key="k", opener=self.opener(self.reply(good)))
        self.assertEqual(json.loads(h("m", screen(), screen(100, 100), "t", 40))["x"], 1)
    def test_bad_reply_refused_113(self):
        h = gemini.HttpVision(key="k", opener=self.opener(self.reply("hello")))
        with self.assertRaises(VisionStop): h("m", screen(), screen(100, 100), "t", 40)
    def test_key_not_in_error_17(self):
        def boom(req, timeout): raise OSError("net")
        h = gemini.HttpVision(key="AIza" + "z" * 30, opener=boom)
        with self.assertRaises(TimeoutError) as c: h("m", screen(), screen(100, 100), "t", 40)
        self.assertNotIn("AIza", str(c.exception))
    def test_request_has_two_images_and_target_112(self):
        b = gemini.body("a", "b", "Share button"); parts = b["contents"][0]["parts"]
        self.assertEqual(sum(1 for p in parts if "inline_data" in p), 2); self.assertIn("Share button", parts[0]["text"])

class TBridge(unittest.TestCase):
    def test_remote_live_start_refused_20(self):
        from fbshare import bridge
        b = bridge.Bridge(tempfile.mkdtemp(), run=lambda *a, **k: (0, ""), pids=lambda: [])
        code, msg, _ = b.do_start({"live": True, "dry_run_done": True}, 10)
        self.assertEqual(code, 2); self.assertIn("never starts a live run", msg)
    def test_no_install_function_153(self):
        from fbshare import bridge
        self.assertFalse(hasattr(bridge, "install")); self.assertFalse(hasattr(bridge, "autostart_scripts"))
    def test_cli_has_no_install_command(self):
        h = M.build_parser().format_help(); self.assertNotIn("install", h)
if __name__ == "__main__": unittest.main()
