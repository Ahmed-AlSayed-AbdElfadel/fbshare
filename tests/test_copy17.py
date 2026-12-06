"""Copy 17: a crash is one failed group, and the clipboard actually works on 64-bit Windows.

The first copy 16 dry run died with `fbshare.winmouse.EnvError: clipboard_lock_failed` the moment it tried to type an
Arabic group name. `set_clipboard` calls `GlobalAlloc` and then `GlobalLock` through `ctypes.windll` with no prototype
declared, so ctypes assumed a 32-bit int for both the return value and the argument and truncated the pointer-sized
HGLOBAL. GlobalLock then failed on a value that was never a handle. That is deterministic on 64-bit Python, and it sat
on the critical path twice: the Arabic group name and any caption over 80 characters both go through the clipboard.

These tests pin the declarations, the four clipboard failure paths, the retry on a busy clipboard, and the new
per-group crash handling that turns any other unexpected exception into a recorded `failed / internal` row with the
frame that raised it, instead of a traceback that ends the whole session.
"""
import ctypes
import json
import os
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fbshare import appsettings, driver as D, guards, machine, store as storemod, winmouse
from fbshare.vision import VisionStop

HANDLE = 0x7FF600001234          # a real 64-bit HGLOBAL: its top 32 bits are not zero
TRUNCATED = HANDLE & 0xFFFFFFFF
ARABIC = "شنطة تجريبية"


class FakeFn:
    def __init__(self, fn):
        self.fn, self.argtypes, self.restype = fn, None, None

    def __call__(self, *a):
        return self.fn(*a)


class K32:
    def __init__(self, buf, lock=True):
        self.buf, self.lock, self.freed = buf, lock, []
        self.GlobalAlloc = FakeFn(lambda flags, size: HANDLE)
        self.GlobalLock = FakeFn(lambda h: ctypes.addressof(buf) if (self.lock and h == HANDLE) else 0)
        self.GlobalUnlock = FakeFn(lambda h: 1)
        self.GlobalFree = FakeFn(lambda h: self.freed.append(h) or 0)


class U32:
    def __init__(self, set_ok=True, open_ok=True):
        self.OpenClipboard = FakeFn(lambda hwnd: 1 if open_ok else 0)
        self.CloseClipboard = FakeFn(lambda: 1)
        self.EmptyClipboard = FakeFn(lambda: 1)
        self.SetClipboardData = FakeFn(lambda fmt, h: h if set_ok else 0)
        self.GetClipboardData = FakeFn(lambda fmt: HANDLE)


class TTheClipboardDeclarations(unittest.TestCase):
    def test_every_signature_is_pointer_sized(self):
        u, k = winmouse._clip_api((U32(), K32(ctypes.create_string_buffer(8))))
        ptr = ctypes.sizeof(ctypes.c_void_p)
        self.assertEqual(ctypes.sizeof(k.GlobalAlloc.restype), ptr, "GlobalAlloc returns an HGLOBAL, not an int")
        self.assertEqual(ctypes.sizeof(k.GlobalLock.restype), ptr)
        self.assertIsNotNone(k.GlobalLock.argtypes)
        self.assertIsNotNone(u.GetClipboardData.argtypes)
        self.assertIsNotNone(u.SetClipboardData.argtypes)

    def test_the_declarations_run_on_every_call(self):
        buf = ctypes.create_string_buffer(64)
        k = K32(buf)
        u = U32()
        winmouse.set_clipboard(ARABIC, api=(u, k))
        self.assertEqual(ctypes.sizeof(k.GlobalLock.restype), ctypes.sizeof(ctypes.c_void_p))


class TTheClipboardWorksWithA64BitHandle(unittest.TestCase):
    def test_a_handle_above_32_bits_round_trips(self):
        buf = ctypes.create_string_buffer(128)
        u, k = U32(), K32(buf)
        self.assertTrue(winmouse.set_clipboard(ARABIC, api=(u, k)))
        written = buf.raw[:len(ARABIC.encode("utf-16-le"))].decode("utf-16-le")
        self.assertEqual(written, ARABIC, "the text never reached the clipboard block")
        with patched_wstring():
            self.assertEqual(winmouse.get_clipboard(api=(u, k)), ARABIC,
                             "get_clipboard did not get the full handle back from GlobalLock")

    def test_the_handle_the_test_uses_would_be_truncated_by_a_32_bit_declaration(self):
        self.assertNotEqual(HANDLE, TRUNCATED, "the fixture does not exercise truncation")

    def test_a_lock_that_really_fails_still_raises_the_named_reason(self):
        buf = ctypes.create_string_buffer(64)
        with self.assertRaises(winmouse.EnvError) as c:
            winmouse.set_clipboard(ARABIC, api=(U32(), K32(buf, lock=False)))
        self.assertEqual(c.exception.why, "clipboard_lock_failed")

    def test_a_failed_set_frees_the_block(self):
        buf = ctypes.create_string_buffer(64)
        k = K32(buf)
        with self.assertRaises(winmouse.EnvError) as c:
            winmouse.set_clipboard(ARABIC, api=(U32(set_ok=False), k))
        self.assertEqual(c.exception.why, "clipboard_set_failed")
        self.assertEqual(k.freed, [HANDLE], "the block leaked when SetClipboardData refused it")

    def test_a_busy_clipboard_is_still_named(self):
        buf = ctypes.create_string_buffer(64)
        with self.assertRaises(winmouse.EnvError) as c:
            winmouse.set_clipboard(ARABIC, api=(U32(open_ok=False), K32(buf)))
        self.assertEqual(c.exception.why, "clipboard_busy")


class TPasteRetriesABusyClipboard(unittest.TestCase):
    def setUp(self):
        self._saved_mod = sys.modules.get("pyautogui")
        sys.modules["pyautogui"] = types.SimpleNamespace(hotkey=lambda *a: None, write=lambda *a, **k: None,
                                                         press=lambda *a, **k: None)
        self._saved_set = winmouse.set_clipboard
        self._saved_get = winmouse.get_clipboard

    def tearDown(self):
        if self._saved_mod is None:
            sys.modules.pop("pyautogui", None)
        else:
            sys.modules["pyautogui"] = self._saved_mod
        winmouse.set_clipboard, winmouse.get_clipboard = self._saved_set, self._saved_get

    def test_three_attempts_then_the_error(self):
        calls = []

        def busy(text, api=None):
            calls.append(text)
            raise winmouse.EnvError("clipboard_busy")
        winmouse.set_clipboard = busy
        winmouse.get_clipboard = lambda api=None: None
        with self.assertRaises(winmouse.EnvError) as c:
            winmouse.paste_text(ARABIC, sleep=lambda s: None)
        self.assertEqual(c.exception.why, "clipboard_busy")
        self.assertEqual(len(calls), 3, "a busy clipboard was not retried")

    def test_a_second_attempt_that_works_is_not_an_error(self):
        calls = []

        def once_busy(text, api=None):
            calls.append(text)
            if len(calls) == 1:
                raise winmouse.EnvError("clipboard_busy")
        winmouse.set_clipboard = once_busy
        winmouse.get_clipboard = lambda api=None: None
        self.assertEqual(winmouse.paste_text(ARABIC, sleep=lambda s: None), len(ARABIC))
        self.assertEqual(len(calls), 2)

    def test_a_round_trip_helper_reports_both_ways(self):
        buf = ctypes.create_string_buffer(256)

        def read(p, nbytes=256):
            return ctypes.string_at(p, nbytes).decode("utf-16-le", "ignore").split("\x00")[0]
        saved = ctypes.wstring_at
        ctypes.wstring_at = read
        try:
            ok, detail = winmouse.clipboard_roundtrip(samples=("probe",), api=(U32(), K32(buf)), restore=False)
            self.assertTrue(ok, detail)
            self.assertIn("round-trip ok", detail)
            ok, detail = winmouse.clipboard_roundtrip(samples=("probe",), api=(U32(), K32(buf, lock=False)), restore=False)
            self.assertFalse(ok)
            self.assertIn("clipboard_lock_failed", detail)
        finally:
            ctypes.wstring_at = saved

    def test_the_helper_covers_an_arabic_name_and_a_caption_over_eighty_characters(self):
        name, caption = winmouse.CLIPBOARD_SAMPLES
        self.assertTrue(any(ord(c) > 127 for c in name), "the name sample is not Arabic")
        self.assertGreater(len(caption), 80, "the caption sample would not take the clipboard path")
        self.assertTrue(any(ord(c) > 127 for c in caption))


class patched_wstring:
    """ctypes.wstring_at reads wchar_t, which is 4 bytes on Linux and 2 on Windows. The clipboard holds UTF-16, so on
    Linux the real call cannot read it; the patch decodes UTF-16 so the test still proves that GlobalLock received the
    untruncated handle (the fake returns 0 for anything else)."""

    def __enter__(self):
        self.saved = ctypes.wstring_at
        ctypes.wstring_at = lambda p: ctypes.string_at(p, len(ARABIC) * 2).decode("utf-16-le")
        return self

    def __exit__(self, *a):
        ctypes.wstring_at = self.saved
        return False


def driver_with_mouse(mouse):
    root = tempfile.mkdtemp()
    cfg = dict(appsettings.DEFAULTS)
    cfg["captions"] = {"mybag": "hello"}
    cfg["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890"}
    return D.Driver(root, cfg, "dry", mouse=mouse, run_id="t", sleep=lambda s: None)


GROUP = {"group_id": "1000001", "name": ARABIC, "page": "mybag",
         "url": "https://www.facebook.com/groups/1000001"}


class FailSafeException(Exception):
    """The name pyautogui uses; the driver maps it by name so no import is needed here."""


class TAnOsFailureIsANamedRefusal(unittest.TestCase):
    class M:
        def __init__(self, exc):
            self.exc = exc

        def type_text(self, text):
            raise self.exc

    def test_a_failsafe_becomes_the_corner_stop(self):
        dr = driver_with_mouse(self.M(FailSafeException("corner")))
        with self.assertRaises(VisionStop) as c:
            dr.do("select_group", GROUP)
        self.assertEqual(c.exception.why, "corner_stop")

    def test_an_env_error_becomes_a_named_refusal(self):
        dr = driver_with_mouse(self.M(winmouse.EnvError("clipboard_busy")))
        with self.assertRaises(guards.Refuse) as c:
            dr.do("select_group", GROUP)
        self.assertEqual(c.exception.why, "env_clipboard_busy")

    def test_any_other_exception_is_not_hidden_here(self):
        dr = driver_with_mouse(self.M(ValueError("boom")))
        with self.assertRaises(ValueError):
            dr.do("select_group", GROUP)


class Env:
    def __init__(self, crash=None, crash_steps=("select_group",)):
        self.crash, self.crash_steps = crash, set(crash_steps)
        self.events, self.shots, self.done = [], [], []

    def wait_loaded(self, step=""):
        return True

    def do(self, step, group):
        self.done.append(step)
        if step in self.crash_steps and self.crash is not None:
            raise self.crash
        return {}

    def log(self, step, note="", **kw):
        self.events.append(dict(step=step, note=note, **kw))

    def checkpoint(self, st):
        return None

    def alert(self, msg):
        self.events.append(dict(step="alert", note=msg))
        return msg

    def sleep(self, s):
        return None

    def shot(self, group=None, tag=""):
        self.shots.append((group or {}).get("group_id"))
        return "shot-%s" % (group or {}).get("group_id")

    def clear_checkpoint(self, gid):
        return None


def group(gid):
    return {"group_id": gid, "name": "group " + gid, "page": "mybag",
            "url": "https://www.facebook.com/groups/" + gid}


def store_with(gids):
    st = storemod.Store()
    st.import_rows("mybag", [{"group_id": g, "name": "group " + g, "url": "https://www.facebook.com/groups/" + g} for g in gids],
                   ("mybag",))
    return st


def boom():
    raise RuntimeError("the widget fell over")


class TACrashIsOneGroupNotTheSession(unittest.TestCase):
    def test_the_run_continues_after_a_crash(self):
        env = Env()
        st = store_with(["1000001", "1000002"])
        env.crash_steps = {"select_group"}
        calls = {"n": 0}

        class Flaky(Env):
            def do(self, step, group):
                calls["n"] += 1
                if group["group_id"] == "1000001" and step == "select_group":
                    raise RuntimeError("the widget fell over")
                return {}

        summary = machine.run_session(Flaky(), st, [group("1000001"), group("1000002")], "dry", "r17")
        self.assertEqual(summary["failed"], 1, summary)
        self.assertEqual(summary["ok"], 1, summary)
        self.assertIsNone(summary["aborted"])

    def test_three_crashes_stop_the_session_cleanly(self):
        st = store_with(["1000001", "1000002", "1000003", "1000004"])

        class Always(Env):
            def do(self, step, group):
                if step == "select_group":
                    raise RuntimeError("the widget fell over")
                return {}

        summary = machine.run_session(Always(), st, [group(g) for g in ("1000001", "1000002", "1000003", "1000004")],
                                      "dry", "r17")
        self.assertEqual(summary["failed"], 3, summary)
        self.assertEqual(summary["aborted"], "three_failures")

    def test_the_failure_is_recorded_with_the_type_and_the_frame(self):
        class Nested(Env):
            def do(self, step, group):
                if step == "select_group":
                    boom()                      # the innermost frame is this function, not the fake
                return {}

        env = Nested()
        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(env, group("1000001"), "dry")
        self.assertEqual(c.exception.category, "navigation")
        self.assertIn("crash:RuntimeError:the widget fell over", c.exception.why)
        crash = [e for e in env.events if e["step"] == "crash"][0]
        self.assertIn("test_copy17.py", crash["frame"])
        self.assertIn("boom", crash["frame"])

    def test_a_crash_is_recorded_inside_the_five_spec_categories(self):
        self.assertEqual(set(storemod.CATEGORIES),
                         {"navigation", "vision", "network", "session", "group_reject"},
                         "req 145 fixes the category set; a crash must not add a sixth")
        st = store_with(["1000001"])
        st.record("1000001", "failed", "navigation", "crash:RuntimeError:x", "shot", "r17", "dry")
        row = st.db.execute("SELECT category, note FROM attempts WHERE group_id='1000001'").fetchone()
        self.assertEqual(tuple(row), ("navigation", "crash:RuntimeError:x"))

    def test_a_corner_stop_ends_the_group_at_once(self):
        env = Env(crash=VisionStop("corner_stop"))
        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(env, group("1000001"), "dry")
        self.assertEqual(c.exception.why, "corner_stop")
        self.assertEqual(env.done.count("select_group"), 1, "the emergency stop was retried")

    def test_an_ordinary_refusal_still_retries_as_before(self):
        env = Env(crash=guards.Refuse("share_button_not_found"))
        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(env, group("1000001"), "dry")
        self.assertEqual(c.exception.why, "share_button_not_found")
        self.assertEqual(env.done.count("select_group"), machine.MAXRETRY + 1)


if __name__ == "__main__":
    unittest.main()


# ------------------------------------------------------------------ the post kind is a question, not a control search
from PIL import Image, ImageDraw
from fbshare import anchors
from fbshare.vision import Vision

BOX = (50, 50, 150, 100)


def kind_driver(vision):
    root = tempfile.mkdtemp()
    im = Image.new("RGB", (400, 300), (230, 230, 230))
    d = ImageDraw.Draw(im)
    d.rectangle((70, 65, 130, 85), outline=(30, 30, 30), width=4)
    cal = anchors.empty({"w": 400, "h": 300})
    anchors.record(cal, "share_button", BOX, im)
    anchors.save(os.path.join(root, "calibration.json"), cal)
    clicks = []

    class S:
        def grab(self):
            return im.copy()

        def window_rect(self, t=None):
            return None

    class M:
        def click_box(self, box, rng, sleep):
            clicks.append(tuple(box))
            return (100, 75)

        def in_corner(self):
            return False

    cfg = dict(appsettings.DEFAULTS)
    cfg["captions"] = {"mybag": "hello"}
    cfg["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890"}
    dr = D.Driver(root, cfg, "dry", vision=vision, screen=S(), mouse=M(), run_id="t", sleep=lambda s: None)
    return dr, clicks


class FakeKindVision:
    def __init__(self, answer=None, exc=None):
        self.answer, self.exc, self.asked = answer, exc, []

    def classify(self, img, question):
        self.asked.append(question)
        if self.exc:
            raise self.exc
        return self.answer


class TThePostKindIsAQuestion(unittest.TestCase):
    def test_the_kind_is_asked_in_words_and_answered(self):
        v = FakeKindVision("reel")
        dr, clicks = kind_driver(v)
        dr._step_open_post(GROUP)
        self.assertEqual(v.asked, [D.Driver.KIND_QUESTION])
        self.assertIn("kind of post", v.asked[0])
        self.assertTrue([e for e in dr.events if e["step"] == "post_kind" and e["note"] == "reel"])
        self.assertEqual(clicks, [BOX], "the Share button was not clicked after a good kind read")

    def test_an_unreadable_answer_stops_the_group_and_clicks_nothing(self):
        v = FakeKindVision("no idea at all")
        dr, clicks = kind_driver(v)
        with self.assertRaises(guards.Refuse) as c:
            dr._step_open_post(GROUP)
        self.assertEqual(c.exception.why, "post_kind_unknown:unparsed")
        self.assertEqual(clicks, [], "Share was clicked on a post whose kind was never read")

    def test_a_failed_kind_read_names_the_reason_and_stops(self):
        v = FakeKindVision(exc=VisionStop("low_confidence"))
        dr, clicks = kind_driver(v)
        with self.assertRaises(guards.Refuse) as c:
            dr._step_open_post(GROUP)
        self.assertEqual(c.exception.why, "post_kind_unknown:low_confidence")
        notes = [e["note"] for e in dr.events if e["step"] == "post_kind"]
        self.assertEqual(notes, ["unreadable:low_confidence"], "the reason was swallowed again")
        self.assertFalse([n for n in notes if n.startswith("unknown:")])
        self.assertEqual(clicks, [])

    def test_a_classification_cannot_fail_with_anchor_mismatch(self):
        """The old read went through the control protocol, so a `match: false` on a classification surfaced as
        VisionStop("anchor_mismatch") and the step swallowed it. `classify` cannot answer that."""
        cfg = dict(appsettings.DEFAULTS)
        cfg["captions"] = {"mybag": "hello"}
        calls = []

        def control(model, snap, anchor, target, timeout):
            calls.append(target)
            return json.dumps({"element": "reel", "x": 1, "y": 1, "confidence": 0.9, "match": False})
        v = Vision(control, cfg)                       # no text transport: the fallback path
        self.assertEqual(v.classify(Image.new("RGB", (10, 10)), "which kind?"), "reel")
        self.assertEqual(len(calls), 1)

    def test_the_text_transport_is_used_when_it_exists(self):
        cfg = dict(appsettings.DEFAULTS)
        seen = []

        def text(model, snap, question, timeout):
            seen.append(question)
            return "This is a reel."
        v = Vision(lambda *a: json.dumps({"element": "x", "x": 1, "y": 1, "confidence": 0.9, "match": True}),
                   cfg, text_call=text)
        self.assertEqual(v.classify(Image.new("RGB", (10, 10)), "which kind?"), "This is a reel.")
        self.assertEqual(seen, ["which kind?"])
        self.assertEqual(v.session_calls, 1)


class TTheBuildIsIdentifiable(unittest.TestCase):
    """Copy 18 moved the exact marker string to tests/test_copy18.py, because the marker names the build and a new
    build changes it. What this file keeps is the property that made it useful: a marker exists, `version` prints it,
    and the copy 17 test file ships with the package."""

    def test_the_marker_and_the_copy17_test_file(self):
        import fbshare
        self.assertTrue(fbshare.MARKER.startswith("review-"), "the build marker is missing")
        self.assertTrue(os.path.exists(os.path.join(ROOT, "tests", "test_copy17.py")),
                        "the copy 17 test file is what makes the install confirmable")

    def test_version_prints_the_marker(self):
        import contextlib
        import io
        import fbshare
        from fbshare import main as M
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            M.cmd_version(None)
        self.assertIn("build: " + fbshare.MARKER, buf.getvalue())


class TEveryStopIsVisible(unittest.TestCase):
    def test_a_group_stop_logs_its_reason_and_keeps_an_attempts_row(self):
        st = store_with(["1000001", "1000002"])

        class Refusing(Env):
            def do(self, step, group):
                if group["group_id"] == "1000001" and step == "share_button":
                    raise guards.Refuse("env_clipboard_busy")
                return {}

        env = Refusing()
        summary = machine.run_session(env, st, [group("1000001"), group("1000002")], "dry", "r17")
        self.assertEqual(summary["failed"], 1, summary)
        self.assertEqual(summary["ok"], 1, summary)
        stops = [e for e in env.events if e["step"] == "group_stop"]
        self.assertEqual(stops[0]["note"], "env_clipboard_busy")
        self.assertEqual(stops[0]["group"], "1000001")
        self.assertEqual(stops[0]["category"], "navigation")
        row = st.db.execute("SELECT result, note FROM attempts WHERE group_id='1000001'").fetchone()
        self.assertEqual(tuple(row), ("failed", "env_clipboard_busy"))
        self.assertTrue([e for e in env.events if e["step"] == "summary"], "no summary line was written")

    def test_a_session_abort_logs_its_reason(self):
        st = store_with(["1000001"])

        class Aborting(Env):
            def do(self, step, group):
                if step == "share_button":
                    return {"verification": True}      # the real path: run_group raises the Abort itself
                return {}

        env = Aborting()
        summary = machine.run_session(env, st, [group("1000001")], "dry", "r17")
        self.assertEqual(summary["aborted"], "verification_or_restriction")
        aborts = [e for e in env.events if e["step"] == "session_abort"]
        self.assertEqual(aborts[0]["note"], "verification_or_restriction")
