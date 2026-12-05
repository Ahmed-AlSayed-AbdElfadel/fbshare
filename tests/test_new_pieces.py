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
if __name__ == "__main__": unittest.main()
