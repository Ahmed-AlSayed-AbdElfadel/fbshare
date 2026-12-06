import os, sys, json, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from fbshare import winmouse, gemini, drywindows, monitor, chrome, anchors, appsettings

class TClipboard(unittest.TestCase):
    def test_arabic_goes_to_clipboard_29_36(self):
        self.assertTrue(winmouse.needs_clipboard("جروب البيع"))
        self.assertFalse(winmouse.needs_clipboard("Group 123"))
        self.assertTrue(winmouse.needs_clipboard("x" * 200))

class TModels(unittest.TestCase):
    def ok_opener(self, txt="OK"):
        class R:
            def __enter__(s): return s
            def __exit__(s, *a): pass
            def read(s): return json.dumps({"candidates": [{"content": {"parts": [{"text": txt}]}}]}).encode()
        return lambda req, timeout: R()
    def test_model_ids_are_the_3_4_2_ones(self):
        self.assertEqual(appsettings.DEFAULTS["model_ids"], {"flash": "gemini-3.5-flash-lite", "flash-lite": "gemini-3.1-flash-lite"})
    def test_check_models_ok(self):
        r = gemini.check_models(appsettings.DEFAULTS, key="k", opener=self.ok_opener())
        self.assertTrue(r["ok"]); self.assertEqual(len(r["rows"]), 2)
    def test_check_models_primary_down(self):
        def boom(req, timeout): raise OSError("no net")
        r = gemini.check_models(appsettings.DEFAULTS, key="k", opener=boom)
        self.assertFalse(r["ok"]); self.assertTrue(all(not x["ok"] for x in r["rows"]))

class TDryWindows(unittest.TestCase):
    def test_ten_windows_table_124(self):
        root = tempfile.mkdtemp(); seen = []
        def session(i, folder):
            seen.append(folder); return {"ok": 3, "failed": 0, "run_id": "dry-w%02d" % i}
        rec = drywindows.run_series(root, count=10, session=session)
        self.assertEqual((rec["count"], rec["windows_with_a_full_pass"], rec["total_ok"]), (10, 10, 30))
        self.assertTrue(os.path.exists(os.path.join(root, "logs", "drywindows", "summary.md")))
        self.assertTrue(all(os.path.isdir(p) for p in seen))
    def test_stop_on_session_abort_23_24(self):
        root = tempfile.mkdtemp()
        def session(i, folder):
            return {"ok": 1, "failed": 0} if i < 3 else {"ok": 0, "failed": 1, "aborted": "verification_or_restriction"}
        rec = drywindows.run_series(root, count=10, session=session)
        self.assertEqual(rec["count"], 3); self.assertEqual(rec["stopped_early"], "verification_or_restriction")
    def test_exception_is_recorded_not_raised(self):
        root = tempfile.mkdtemp()
        def session(i, folder): raise RuntimeError("boom")
        rec = drywindows.run_series(root, count=2, session=session)
        self.assertEqual(rec["rows"][0]["aborted"], "exception:RuntimeError")

class TMonitor(unittest.TestCase):
    def sent(self):
        class S:
            def __init__(s): s.lines = []; s.docs = []
            def start(s): pass
            def send_text(s, t): s.lines.append(t)
            def send_document(s, p, c=""): s.docs.append((p, c))
        return S()
    def test_scrubs_key_17(self):
        s = self.sent(); m = monitor.Monitor(appsettings.DEFAULTS, sender=s, chat_id="-1", token="t", now=lambda: 100.0)
        m.text("key AIza" + "a" * 30); self.assertNotIn("AIza", s.lines[0])
    def test_inactive_without_chat_28(self):
        m = monitor.Monitor(appsettings.DEFAULTS, sender=self.sent(), chat_id="", token="t")
        self.assertFalse(m.active); self.assertFalse(m.text("hi"))
    def test_daily_cap(self):
        s = self.sent(); m = monitor.Monitor(appsettings.DEFAULTS, sender=s, chat_id="-1", token="t", now=lambda: 100.0)
        m.sent_bytes = 6_000_000
        p = os.path.join(tempfile.mkdtemp(), "a.jpg"); open(p, "wb").write(b"x" * 10)
        self.assertFalse(m.photo(p))
    def test_session_line_130(self):
        s = self.sent(); m = monitor.Monitor(appsettings.DEFAULTS, sender=s, chat_id="-1", token="t", now=lambda: 100.0)
        m.session_line({"ok": 4, "pending": 1, "rejected": 0, "failed": 2, "aborted": None}, "r1")
        self.assertIn("ok 4", s.lines[0]); self.assertIn("failed 2", s.lines[0])

class TLogin(unittest.TestCase):
    def test_login_waits_for_the_owner_and_checks_page_29_38(self):
        from PIL import Image
        class S:
            def grab(s): return Image.new("RGB", (400, 300), (250, 250, 250))
        ok, note = chrome.wait_login(tempfile.mkdtemp(), ask=lambda p: "", say=lambda *a: None, screen=S(),
                                     vision_check=lambda img: "logged in facebook home page")
        self.assertTrue(ok); self.assertIn("logged in", note)
    def test_login_page_times_out(self):
        from PIL import Image
        class S:
            def grab(s): return Image.new("RGB", (400, 300), (250, 250, 250))
        ok, note = chrome.wait_login(tempfile.mkdtemp(), ask=lambda p: "", say=lambda *a: None, screen=S(),
                                     vision_check=lambda img: "Facebook login page", timeout_s=0)
        self.assertFalse(ok); self.assertEqual(note, "login_timeout")
    def test_chip_is_its_own_item(self):
        self.assertIn("chip", anchors.ITEMS)

class TScreens(unittest.TestCase):
    def make(self, n, expect=True, bad=False):
        from PIL import Image
        d = tempfile.mkdtemp()
        for i in range(n):
            sub = os.path.join(d, "case%02d" % i); os.makedirs(sub)
            Image.new("RGB", (200, 150), (240, 240, 240)).save(os.path.join(sub, "screen.jpg"))
            Image.new("RGB", (40, 20), (10, 10, 10)).save(os.path.join(sub, "anchor.jpg"))
            json.dump({"target": "Share button", "expect_match": expect, "expect_box": [10, 10, 100, 100]},
                      open(os.path.join(sub, "case.json"), "w"))
        return d
    def test_twenty_cases_all_pass_121(self):
        from fbshare import screens
        d = self.make(20)
        ask = lambda s, a, t: {"x": 50, "y": 50, "confidence": 0.9, "match": True, "element": t}
        rec = screens.run(d, ask); self.assertTrue(rec["all_pass"]); self.assertEqual(rec["passed"], 20)
        w = screens.write(rec, os.path.join(d, "out")); self.assertTrue(os.path.exists(w["md"]))
    def test_point_outside_box_fails(self):
        from fbshare import screens
        d = self.make(20)
        ask = lambda s, a, t: {"x": 500, "y": 500, "confidence": 0.9, "match": True, "element": t}
        rec = screens.run(d, ask); self.assertFalse(rec["all_pass"]); self.assertEqual(rec["passed"], 0)
    def test_refusal_case_passes_only_when_refused(self):
        from fbshare import screens
        from fbshare.vision import VisionStop
        d = self.make(20, expect=False)
        def refuse(s, a, t): raise VisionStop("low_confidence")
        self.assertTrue(screens.run(d, refuse)["all_pass"])
        def guess(s, a, t): return {"x": 50, "y": 50, "confidence": 0.9, "match": True, "element": t}
        self.assertFalse(screens.run(d, guess)["all_pass"])
    def test_under_twenty_is_not_all_pass(self):
        from fbshare import screens
        d = self.make(5)
        ask = lambda s, a, t: {"x": 50, "y": 50, "confidence": 0.9, "match": True, "element": t}
        self.assertFalse(screens.run(d, ask)["all_pass"])



class TCalibrateAndPostKind(unittest.TestCase):
    def test_calibrate_check_mode_reports_anchors(self):
        from PIL import Image, ImageDraw
        from fbshare import calibrate, anchors
        root = tempfile.mkdtemp()
        im = Image.new("RGB", (400, 300), (230, 230, 230)); dr = ImageDraw.Draw(im)
        dr.rectangle((50, 50, 150, 100), fill=(30, 90, 200))
        for x in range(60, 140, 10): dr.rectangle((x, 60, x + 4, 90), fill=(255, 255, 255))
        data = anchors.empty({"w": 400, "h": 300}); anchors.record(data, "share_button", (50, 50, 150, 100), im)
        anchors.save(os.path.join(root, "calibration.json"), data)
        class S:
            def grab(s): return im.copy()
            def window_rect(s, t=None): return None
        self.assertEqual(calibrate.verify(root, say=lambda *a: None, screen=S()), 0)
    def test_detect_post_kind_is_logged_not_acted_on(self):
        import fbshare.driver as D
        dr, m, calls, d = None, None, None, None
        from fbshare import appsettings, anchors
        from fbshare.vision import Vision
        from PIL import Image, ImageDraw
        root = tempfile.mkdtemp(); im = Image.new("RGB", (400, 300), (230, 230, 230)); ImageDraw.Draw(im).rectangle((50, 50, 150, 100), fill=(30, 90, 200))
        for x in range(60, 140, 10): ImageDraw.Draw(im).rectangle((x, 60, x + 4, 90), fill=(255, 255, 255))
        cal = anchors.empty({"w": 400, "h": 300})
        for n in anchors.ITEMS: anchors.record(cal, n, (50, 50, 150, 100), im)
        anchors.save(os.path.join(root, "calibration.json"), cal)
        cfg = dict(appsettings.DEFAULTS)
        cfg["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890"}      # req 91
        def fake(model, snap, anc, target, timeout):
            return json.dumps({"element": "reel" if "reel" in target else "x", "x": 100, "y": 75, "confidence": 0.9, "match": True})
        class S:
            def grab(s): return im.copy()
            def window_rect(s, t=None): return None
        class M:
            def click_box(s, box, rng, sleep): return (100, 75)
            def in_corner(s): return False
        dr = D.Driver(root, cfg, "dry", vision=Vision(fake, cfg), screen=S(), mouse=M(), run_id="t", sleep=lambda s: None)
        dr._step_open_post({"group_id": "1", "page": "mybag"})      # req 91: the kind read is on this page's post
        kinds = [e for e in dr.events if e["step"] == "post_kind"]
        self.assertTrue(kinds); self.assertIn("reel", kinds[0]["note"])




class TBrowserAndNext(unittest.TestCase):
    def test_open_url_refuses_non_facebook_and_plain_http(self):
        from fbshare import browser
        b = browser.Browser()
        with self.assertRaises(browser.EnvError): b.open_url("http://www.facebook.com/groups/1")
        with self.assertRaises(browser.EnvError): b.open_url("https://example.com/x")
    def test_open_url_uses_the_address_bar_not_clicks(self):
        from fbshare import browser
        calls = []
        class G:
            def hotkey(self, *k): calls.append(("hotkey",) + k)
            def write(self, t, interval=0): calls.append(("write", t))
            def press(self, k): calls.append(("press", k))
        b = browser.Browser(sleep=lambda s: None)
        b._pyautogui = lambda: G()
        b.focus = lambda: calls.append(("focus",))
        b.open_url("https://www.facebook.com/mybag/posts/1234567890")
        self.assertIn(("focus",), calls); self.assertIn(("hotkey", "ctrl", "l"), calls)
        self.assertIn(("press", "enter"), calls)
        self.assertTrue(any(c[0] == "write" and "posts/1234567890" in c[1] for c in calls))
    def test_open_url_refuses_a_group_page_91(self):
        from fbshare import browser
        b = browser.Browser(sleep=lambda s: None)
        with self.assertRaises(browser.EnvError) as c:
            b.open_url("https://www.facebook.com/groups/1000000")
        self.assertEqual(c.exception.why, "group_url_not_opened")
    def test_next_clicked_after_chip_when_calibrated(self):
        from fbshare import appsettings, anchors, driver as D
        from fbshare.vision import Vision
        from PIL import Image, ImageDraw
        root = tempfile.mkdtemp(); im = Image.new("RGB", (400, 300), (230, 230, 230)); dr_ = ImageDraw.Draw(im)
        dr_.rectangle((50, 50, 150, 100), fill=(30, 90, 200))
        for x in range(60, 140, 10): dr_.rectangle((x, 60, x + 4, 90), fill=(255, 255, 255))
        cal = anchors.empty({"w": 400, "h": 300})
        for n in anchors.ITEMS: anchors.record(cal, n, (50, 50, 150, 100), im)
        anchors.save(os.path.join(root, "calibration.json"), cal)
        cfg = dict(appsettings.DEFAULTS)
        cfg["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890"}      # req 91
        fake = lambda m, s, a, t, to: json.dumps({"element": "G1", "x": 100, "y": 75, "confidence": 0.9, "match": True})
        class S:
            def grab(s): return im.copy()
            def window_rect(s, t=None): return None
        clicks = []
        class M:
            def click_box(s, box, rng, sleep): clicks.append(tuple(box)); return (100, 75)
            def in_corner(s): return False
        d = D.Driver(root, cfg, "dry", vision=Vision(fake, cfg), screen=S(), mouse=M(), run_id="t", sleep=lambda s: None)
        d._step_confirm_group({"group_id": "1", "name": "G1"})
        self.assertTrue(any("next" == e["step"] for e in d.events))
        self.assertEqual(len(clicks), 1)




class TConfigMerge(unittest.TestCase):
    def test_captions_and_update_come_from_config_json(self):
        from fbshare import main as M
        root = tempfile.mkdtemp()
        json.dump({"captions": {"mybag": "hello"}, "update": {"repo": "a/b", "branch": "clean-start"}},
                  open(os.path.join(root, "config.json"), "w"))
        cfg = M._load(root)
        self.assertEqual(cfg["captions"]["mybag"], "hello"); self.assertEqual(cfg["update"]["branch"], "clean-start")
    def test_config_json_cannot_loosen_a_guard(self):
        from fbshare import main as M
        root = tempfile.mkdtemp()
        json.dump({"confidence_min": 0.1, "mode_default": "live", "autostart_live_flag_allowed": True},
                  open(os.path.join(root, "config.json"), "w"))
        cfg = M._load(root)
        self.assertEqual(cfg["confidence_min"], 0.7); self.assertEqual(cfg["mode_default"], "dry")
        self.assertFalse(cfg["autostart_live_flag_allowed"])
    def test_chrome_profile_dir_may_come_from_config(self):
        from fbshare import main as M
        root = tempfile.mkdtemp()
        json.dump({"chrome_profile_dir": "my_profile"}, open(os.path.join(root, "config.json"), "w"))
        self.assertEqual(M._load(root)["chrome_profile_dir"], "my_profile")




# ------------------------------------------------------------------ the five fixes of review copy 5
SEED2 = bytes(range(32)); PUB2 = __import__("fbshare.signing", fromlist=["x"]).public_key(SEED2).hex()

def _cal_shot(w=400, h=300, shade=230, mark=False):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), (shade, shade, shade)); d = ImageDraw.Draw(im)
    d.rectangle((50, 50, 150, 100), fill=(30, 90, 200) if not mark else (250, 210, 0))
    for x in range(60, 140, 10): d.rectangle((x, 60, x + 4, 90), fill=(255, 255, 255))
    d.rectangle((200, 200, 300, 250), fill=(200, 40, 40))
    for x in range(210, 290, 10): d.rectangle((x, 210, x + 4, 240), fill=(255, 255, 255))
    return im

def _driver(mode="dry", captions=None, order=None, unstable=False, reply=None):
    from fbshare import appsettings, anchors, driver as D
    from fbshare.vision import Vision
    root = tempfile.mkdtemp(); im = _cal_shot(); alt = _cal_shot(mark=True)
    cal = anchors.empty({"w": 400, "h": 300})
    for n in anchors.ITEMS: anchors.record(cal, n, (50, 50, 150, 100), im)
    anchors.save(os.path.join(root, "calibration.json"), cal)
    cfg = dict(appsettings.DEFAULTS); cfg["captions"] = captions if captions is not None else {"mybag": "hello"}
    cfg["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890",
                        "khatwa": "https://www.facebook.com/khatwa/posts/1234567891"}      # req 91
    state = {"n": 0}
    class S:
        def grab(s):
            state["n"] += 1
            return (alt if state["n"] % 2 else im).copy() if unstable else im.copy()
        def window_rect(s, t=None): return None
    class M:
        def __init__(s): s.typed = []; s.clicks = []
        def click_box(s, box, rng, sleep): s.clicks.append(box); return (100, 75)
        def click_at(s, x, y, rng, sleep): s.clicks.append((x, y)); return (x, y)
        def type_text(s, t): s.typed.append(t)
        def in_corner(s): return False
    def _default_fake(m, s, a, t, to):
        # copy 17: the post kind is a question, answered in words; everything else in these tests reads a control
        return json.dumps({"element": "reel" if "kind of post" in t else "G1", "x": 100, "y": 75,
                           "confidence": 0.9, "match": True})
    fake = reply or _default_fake
    m = M()
    d = D.Driver(root, cfg, mode, order=order, vision=Vision(fake, cfg), screen=S(), mouse=m, run_id="t", sleep=lambda s: None)
    return d, m, root

class TFixes(unittest.TestCase):
    def test_fix1_caption_missing_for_that_page_stops_152x(self):
        from fbshare import machine
        d, m, root = _driver(captions={"mybag": "hello"})
        g = {"group_id": "1", "name": "G1", "page": "khatwa", "url": "https://www.facebook.com/groups/1"}
        with self.assertRaises(machine.GroupStop) as c: machine.run_group(d, g, "dry")
        self.assertEqual(c.exception.why, "caption_missing:khatwa")
        self.assertNotIn("hello", m.typed)                 # no fallback to the My Bag caption
        self.assertEqual(m.typed, ["G1"])                  # only the group name was typed, nothing else
    def test_fix1_caption_of_its_own_page_is_typed(self):
        from fbshare import machine
        d, m, root = _driver(captions={"mybag": "hello", "khatwa": "other brand"})
        machine.run_group(d, {"group_id": "1", "name": "G1", "page": "khatwa", "url": "https://www.facebook.com/groups/1"}, "dry")
        self.assertEqual(m.typed, ["G1", "other brand"])
    def test_fix1_group_without_page_refused(self):
        d, m, root = _driver()
        with self.assertRaises(Exception): d.caption_for({"group_id": "1", "name": "G1"})
    def test_fix2_model_down_does_not_burn_the_order(self):
        import fbshare.signing as signing
        from fbshare import orderfile, main as M, store as SM
        root = tempfile.mkdtemp()
        open(os.path.join(root, "update_key.pub"), "w").write(PUB2)
        st = SM.Store(os.path.join(root, "fbshare.sqlite"))
        st.import_rows("mybag", [{"group_id": "1000000", "name": "g", "url": "https://www.facebook.com/groups/1000000"}], ("mybag",))
        st.record("1000000", "dry_ok", None, "", None, "r0", "dry")
        import time as _t
        body = orderfile.make_body(5, now=_t.time())
        sig = signing.sign(SEED2, orderfile.canon(body)).hex()
        p = os.path.join(root, "o.json"); json.dump({"alg": "ed25519", "body": body, "sig": sig}, open(p, "w"))
        order, why = M._live_gate(root, p, models_ok=False)
        self.assertIsNone(order); self.assertEqual(why, "vision_model_unavailable")
        self.assertEqual(orderfile.check(root, p)["id"], 5)          # still unspent
        order, why = M._live_gate(root, p, models_ok=True)
        self.assertIsNotNone(order); self.assertEqual(why, "")
        order2, why2 = M._live_gate(root, p, models_ok=True)
        self.assertIsNone(order2); self.assertEqual(why2, "order_replayed")
    def test_fix3_resume_skips_steps_already_done(self):
        from fbshare import machine
        from fbshare.store import Store
        st = Store(); st.import_rows("mybag", [{"group_id": "1000000", "name": "g", "url": "https://www.facebook.com/groups/1000000"}], ("mybag",))
        calls = []
        class E:
            def wait_loaded(s, step=""): return None
            def do(s, step, g):
                calls.append(step)
                return {"result": "posted"} if step == "verify_result" else {"name_matches": True}
            def checkpoint(s, state): pass
            def sleep(s, x): pass
            def log(s, *a): pass
            def close_popup(s): pass
            def shot(s, g): return None
            def alert(s, m): pass
        gs = [{"group_id": "1000000"}]
        machine.run_session(E(), st, gs, "dry", "r1", resume={"1000000": {"group": "1000000", "done": ["open_page", "open_post", "share_button"], "retries": {}}})
        self.assertEqual(calls[0], "share_dialog")
        self.assertNotIn("open_page", calls)
    def test_fix4_unstable_screen_stops_the_group(self):
        from fbshare import machine
        d, m, root = _driver(unstable=True)
        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(d, {"group_id": "1", "name": "G1", "page": "mybag", "url": "https://www.facebook.com/groups/1"}, "dry")
        self.assertEqual(c.exception.why, "screen_not_stable")
    def test_fix5_url_gate_refuses_lookalikes(self):
        from fbshare.browser import host_ok
        for bad in ("https://evilfacebook.com/x", "https://notfb.com/x", "https://facebook.com.evil.com/x",
                    "https://evilfacebook.com:8443/x", "https://notfb.com:8443/x", "https://facebook.com@evil.com/x",
                    "http://www.facebook.com/x", "https://evil.com/?facebook.com", ""):
            self.assertFalse(host_ok(bad)[0], bad)
        for good in ("https://www.facebook.com/groups/1000000", "https://m.facebook.com/groups/1", "https://fb.com/x",
                     "https://facebook.com/groups/1", "https://www.facebook.com:443/groups/9"):
            self.assertTrue(host_ok(good)[0], good)


if __name__ == "__main__":
    unittest.main()
