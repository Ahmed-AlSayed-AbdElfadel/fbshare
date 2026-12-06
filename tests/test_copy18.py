"""Copy 18: the vision call finally names a model the API accepts, and its failures name a cause.

The copy 17 dry window failed all three groups with `post_kind_unknown:vision_failing` and no click. The cause was
not the read: `vision.Vision._model()` hands out the configured NAME ("flash"), and `gemini.HttpVision` put that name
straight into the request URL, so every call asked Gemini for models/flash and got a 404. The run-start check used
`model_ids` (the real ids) and passed, so the run started and then every vision call failed with nothing in the log
to say why.

These tests pin: the name is resolved to an id in the adapter and in the run settings; the request URL carries an id;
the vision log row records the error type and message; `doctor` makes one real classify call through the same
construction the run uses and fails the line when it errors; and a NULL GlobalLock no longer leaks the clipboard
block.
"""
import ctypes
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fbshare import appsettings, gemini, guards, winmouse
from fbshare.vision import Vision, VisionStop, err_text

HANDLE = 0x7FF600001234
FLASH_ID = "gemini-3.5-flash-lite"
LITE_ID = "gemini-3.1-flash-lite"
QUESTION = "Which kind of post is on this screen? Answer with one word only: reel, video or normal."


def cfg_with(**kw):
    c = dict(appsettings.DEFAULTS)
    c.update(kw)
    return c


class TCfg(object):
    def __init__(self, body=b"", url=""):
        self.body, self.url = body, url

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def read(self):
        return self.body


def opener_that(records, body):
    def opener(req, timeout=None):
        records.append(getattr(req, "full_url", ""))
        return TCfg(body)
    return opener


def reply(text):
    return json.dumps({"candidates": [{"content": {"parts": [{"text": text}]}}]}).encode()


class TTheModelNameBecomesAnId(unittest.TestCase):
    def test_a_name_resolves_to_the_id_the_api_accepts(self):
        self.assertEqual(gemini.resolve_model("flash"), FLASH_ID)
        self.assertEqual(gemini.resolve_model("flash-lite"), LITE_ID)

    def test_an_id_passes_through_unchanged(self):
        self.assertEqual(gemini.resolve_model(FLASH_ID), FLASH_ID)

    def test_the_run_settings_carry_ids(self):
        out = gemini.with_model_ids(appsettings.DEFAULTS)
        self.assertEqual(out["models"], {"primary": FLASH_ID, "fallback": LITE_ID})

    def test_the_defaults_are_not_mutated(self):
        gemini.with_model_ids(appsettings.DEFAULTS)
        self.assertEqual(appsettings.DEFAULTS["models"], {"primary": "flash", "fallback": "flash-lite"})

    def test_the_vision_request_url_carries_a_real_id(self):
        seen = []
        good = json.dumps({"element": "x", "x": 1, "y": 2, "confidence": 0.8, "match": True})
        h = gemini.HttpVision(key="k", opener=opener_that(seen, reply(good)))
        h("flash", _img(), _img(), "Share button", 40)
        self.assertEqual(len(seen), 1)
        self.assertIn(FLASH_ID, seen[0])
        self.assertNotIn("/models/flash:", seen[0], "the model NAME was sent as if it were an id")

    def test_the_classify_request_url_carries_a_real_id(self):
        seen = []
        h = gemini.HttpClassify(key="k", opener=opener_that(seen, reply("reel")))
        h("flash-lite", _img(), QUESTION, 40)
        self.assertIn(LITE_ID, seen[0])
        self.assertNotIn("/models/flash-lite:", seen[0])

    def test_the_transport_resolves_even_when_it_is_handed_a_name(self):
        seen = []
        h = gemini.HttpClassify(key="k", opener=opener_that(seen, reply("reel")), ids={"flash": FLASH_ID})
        h("flash", _img(), QUESTION, 40)
        self.assertIn(FLASH_ID, seen[0])


class TTheVisionLogNamesTheError(unittest.TestCase):
    def test_a_failed_classify_records_the_reason(self):
        def boom(model, img, q, timeout):
            raise RuntimeError("http_404")
        v = Vision(lambda *a: "", cfg_with(), text_call=boom)
        with self.assertRaises(VisionStop) as c:
            v.classify(_img(), QUESTION)
        self.assertEqual(c.exception.why, "vision_failing")
        errors = [r.get("error") for r in v.log]
        self.assertEqual(errors, ["RuntimeError: http_404", "RuntimeError: http_404"],
                         "the log still does not say why the call failed")

    def test_a_timeout_is_named_timeout(self):
        def slow(model, img, q, timeout):
            raise TimeoutError("vision_timeout")
        v = Vision(lambda *a: "", cfg_with(), text_call=slow)
        with self.assertRaises(VisionStop) as c:
            v.classify(_img(), QUESTION)
        self.assertEqual(c.exception.why, "vision_no_answer")
        self.assertEqual([r.get("error") for r in v.log], ["timeout", "timeout"])

    def test_a_failed_control_call_records_the_reason(self):
        def boom(model, snap, anchor, target, timeout):
            raise RuntimeError("http_403")
        v = Vision(boom, cfg_with())
        with self.assertRaises(VisionStop) as c:
            v.ask(_img(), _img(), "Share button")
        self.assertEqual(c.exception.why, "vision_failing")
        self.assertEqual([r.get("error") for r in v.log], ["RuntimeError: http_403", "RuntimeError: http_403"])

    def test_a_reply_that_is_not_the_contract_records_its_reason(self):
        v = Vision(lambda *a: "hello", cfg_with())
        with self.assertRaises(VisionStop) as c:
            v.ask(_img(), _img(), "Share button")
        self.assertEqual(c.exception.why, "reply_not_json")
        self.assertEqual(v.log[-1].get("error"), "reply:reply_not_json")

    def test_the_error_text_is_scrubbed_and_short(self):
        key = "AIza" + "z" * 25
        text = err_text(RuntimeError("bad key " + key))
        self.assertNotIn("AIza", text)
        self.assertLessEqual(len(err_text(RuntimeError("x" * 500))), 160)


class TTheDoctorProvesTheRunsOwnVisionPath(unittest.TestCase):
    def test_the_check_goes_through_the_runs_construction(self):
        from fbshare import main as M
        seen = []

        class FakeClassify(object):
            def __init__(self, *a, **k):
                pass

            def __call__(self, model, img, q, timeout):
                seen.append(model)
                return "OK"

        class FakeVision(object):
            def __init__(self, *a, **k):
                pass

        root = tempfile.mkdtemp()
        with mock.patch.object(gemini, "HttpVision", FakeVision), \
                mock.patch.object(gemini, "HttpClassify", FakeClassify):
            ok, detail = M.vision_path(M._load(root))
        self.assertTrue(ok, detail)
        self.assertEqual(seen, [FLASH_ID], "doctor asked for %r, not the id the run uses" % (seen,))

    def test_a_failing_path_fails_the_line(self):
        from fbshare import main as M

        class Broken(object):
            def classify(self, img, q):
                raise RuntimeError("http_404")

            s = {"models": {"primary": FLASH_ID}}

        ok, detail = M.vision_path(cfg_with(), vision=Broken())
        self.assertFalse(ok)
        self.assertIn("classify failed", detail)
        self.assertIn("http_404", detail)

    def test_doctor_prints_the_vision_row_and_fails_with_it(self):
        from fbshare import main as M
        buf = io.StringIO()
        with mock.patch.object(M, "vision_path", lambda cfg: (False, "classify failed: RuntimeError: http_404")):
            with contextlib.redirect_stdout(buf):
                code = M.cmd_doctor(None)
        out = buf.getvalue()
        self.assertIn("FAIL vision", out)
        self.assertIn("http_404", out)
        self.assertEqual(code, 1, "doctor passed with a vision path that cannot work")


class TTheClipboardBlockIsFreed(unittest.TestCase):
    class FakeFn(object):
        def __init__(self, fn):
            self.fn, self.argtypes, self.restype = fn, None, None

        def __call__(self, *a):
            return self.fn(*a)

    def fakes(self, lock_ok):
        freed = []
        buf = ctypes.create_string_buffer(64)
        k = type("K", (), {})()
        k.GlobalAlloc = self.FakeFn(lambda flags, size: HANDLE)
        k.GlobalLock = self.FakeFn(lambda h: ctypes.addressof(buf) if (lock_ok and h == HANDLE) else 0)
        k.GlobalUnlock = self.FakeFn(lambda h: 1)
        k.GlobalFree = self.FakeFn(lambda h: freed.append(h) or 0)
        u = type("U", (), {})()
        u.OpenClipboard = self.FakeFn(lambda hwnd: 1)
        u.CloseClipboard = self.FakeFn(lambda: 1)
        u.EmptyClipboard = self.FakeFn(lambda: 1)
        u.SetClipboardData = self.FakeFn(lambda fmt, h: h)
        u.GetClipboardData = self.FakeFn(lambda fmt: HANDLE)
        return (u, k), freed

    def test_a_null_lock_frees_the_block_and_keeps_the_named_reason(self):
        api, freed = self.fakes(lock_ok=False)
        with self.assertRaises(winmouse.EnvError) as c:
            winmouse.set_clipboard("شنطة تجريبية", api=api)
        self.assertEqual(c.exception.why, "clipboard_lock_failed")
        self.assertEqual(freed, [HANDLE], "the block leaked when GlobalLock returned NULL")

    def test_a_working_lock_frees_nothing_before_the_set(self):
        api, freed = self.fakes(lock_ok=True)
        self.assertTrue(winmouse.set_clipboard("شنطة تجريبية", api=api))
        self.assertEqual(freed, [], "the block was freed before Windows took it")


class TTheBuildIsIdentifiable(unittest.TestCase):
    """Copy 19 moved the exact marker string to tests/test_copy19.py, because the marker names the build. What stays
    here is the property: a marker exists, `version` prints it, and the copy 18 test file ships."""

    def test_the_marker_and_the_copy18_test_file(self):
        import fbshare
        self.assertTrue(fbshare.MARKER.startswith("review-"), "the build marker is missing")
        self.assertTrue(os.path.exists(os.path.join(ROOT, "tests", "test_copy18.py")))

    def test_version_prints_the_marker(self):
        import fbshare
        from fbshare import main as M
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            M.cmd_version(None)
        self.assertIn("build: " + fbshare.MARKER, buf.getvalue())


def _img():
    from PIL import Image
    return Image.new("RGB", (64, 64), "white")


if __name__ == "__main__":
    unittest.main()


class TTheDoctorLineNamesTheCause(unittest.TestCase):
    def test_the_line_carries_the_last_call_error(self):
        from fbshare import main as M

        def boom(model, img, q, timeout):
            raise RuntimeError("http_404")
        v = Vision(lambda *a: "", cfg_with(), text_call=boom)
        ok, detail = M.vision_path(cfg_with(), vision=v)
        self.assertFalse(ok)
        self.assertIn("http_404", detail, "the doctor line named the counter, not the cause")
        self.assertIn("last call", detail)


class Env(object):
    def __init__(self, refuse=None, steps=("open_post",)):
        self.refuse, self.steps = refuse, set(steps)
        self.events, self.done = [], []

    def wait_loaded(self, step=""):
        return True

    def do(self, step, group):
        self.done.append(step)
        if step in self.steps and self.refuse is not None:
            raise self.refuse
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
        return "shot"

    def clear_checkpoint(self, gid):
        return None


def store_with(gids):
    from fbshare import store as storemod
    st = storemod.Store()
    st.import_rows("mybag", [{"group_id": g, "name": "group " + g,
                              "url": "https://www.facebook.com/groups/" + g} for g in gids], ("mybag",))
    return st


def group(gid):
    return {"group_id": gid, "name": "group " + gid, "page": "mybag"}


class TOneDeadTransportDoesNotBurnThreeGroups(unittest.TestCase):
    """Rio, copy 18: if the first vision call fails, the run must not spend three groups finding out."""

    def test_a_kind_read_that_failed_at_the_transport_stops_the_session(self):
        from fbshare import machine
        env = Env(refuse=guards.Refuse("post_kind_unknown:vision_failing"))
        st = store_with(["1000001", "1000002", "1000003"])
        summary = machine.run_session(env, st, [group("1000001"), group("1000002"), group("1000003")], "dry", "r18")
        self.assertEqual(summary["aborted"], "post_kind_unknown:vision_failing")
        self.assertEqual(summary["failed"], 1, "the session burned more than one group on a dead transport")
        self.assertEqual(env.done, ["open_page", "open_post"], "a second group was attempted after the transport failed")

    def test_an_unreadable_kind_is_still_one_group(self):
        from fbshare import machine
        env = Env(refuse=guards.Refuse("post_kind_unknown:unparsed"))
        st = store_with(["1000001", "1000002"])
        summary = machine.run_session(env, st, [group("1000001"), group("1000002")], "dry", "r18")
        self.assertIsNone(summary["aborted"])
        self.assertEqual(summary["failed"], 2)

    def test_the_fail_stop_setting_ends_the_session_after_one_group(self):
        from fbshare import machine
        env = Env(refuse=guards.Refuse("env_clipboard_busy"), steps=("share_button",))
        st = store_with(["1000001", "1000002", "1000003"])
        summary = machine.run_session(env, st, [group("1000001"), group("1000002"), group("1000003")],
                                      "dry", "r18", max_consecutive=1)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(summary["aborted"], "fail_stop", "the label still claimed three failures")

    def test_the_default_is_still_three(self):
        from fbshare import machine
        env = Env(refuse=guards.Refuse("env_clipboard_busy"), steps=("share_button",))
        st = store_with(["1000001", "1000002", "1000003", "1000004"])
        summary = machine.run_session(env, st, [group("1000001"), group("1000002"), group("1000003"), group("1000004")],
                                      "dry", "r18")
        self.assertEqual(summary["failed"], 3)
        self.assertEqual(summary["aborted"], "three_failures")


class TTheLogRowNamesTheStatusAndTheId(unittest.TestCase):
    def test_an_http_error_keeps_its_status(self):
        def boom(model, img, q, timeout):
            raise gemini.HttpError(404)
        v = Vision(lambda *a: "", cfg_with(), text_call=boom)
        with self.assertRaises(VisionStop):
            v.classify(_img(), QUESTION)
        row = v.log[-1]
        self.assertEqual(row["error"], "HttpError: http_404")
        self.assertEqual(row["status"], 404)

    def test_the_row_names_the_id_not_the_name(self):
        def ok(model, img, q, timeout):
            return "reel"
        v = Vision(lambda *a: "", cfg_with(), text_call=ok)
        self.assertEqual(v.classify(_img(), QUESTION), "reel")
        self.assertEqual(v.log[-1]["model"], FLASH_ID, "the log row still names the configured name")

    def test_the_fallback_row_names_the_fallback_id(self):
        def ok(model, img, q, timeout):
            return "reel"
        v = Vision(lambda *a: "", cfg_with(), text_call=ok)
        v.errors = 2                                   # the switch happens at two errors (req 111)
        v.classify(_img(), QUESTION)
        self.assertEqual(v.log[-1]["model"], LITE_ID)
