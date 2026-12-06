"""Copy 12: the flow starts on the page's own post (req 91), a group URL is never navigated to, a page without a post
URL refuses before any window is touched, and `calibrate --check` checks each control on its own screen."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PIL import Image, ImageDraw
from fbshare import anchors, appsettings, browser, calibrate, driver as D, guards, machine, posturl
from fbshare.vision import Vision
from fbshare.store import Store

POST_MYBAG = "https://www.facebook.com/mybag/posts/1234567890"
POST_KHATWA = "https://www.facebook.com/khatwa/posts/1234567891"
GROUP_URL = "https://www.facebook.com/groups/1000001"


def picture():
    im = Image.new("RGB", (400, 300), (200, 200, 200))
    d = ImageDraw.Draw(im)
    d.rectangle((50, 50, 150, 100), fill=(30, 90, 200))
    for x in range(60, 140, 10):
        d.rectangle((x, 60, x + 4, 90), fill=(255, 255, 255))
    return im


class TPostUrl(unittest.TestCase):
    def test_the_two_shapes_that_are_posts(self):
        for url in (POST_MYBAG, POST_KHATWA,                                   # <page>/posts/<id>
                    "https://www.facebook.com/reel/1234567890",                # reel/<id>
                    "https://m.facebook.com/reel/1234567890/",
                    "https://www.facebook.com/mybag/posts/pfbid0AbCdEf123",    # the pfbid form of a post id
                    "https://www.facebook.com:443/mybag/posts/1234567890"):
            self.assertEqual(posturl.check(url), (True, ""), url)

    def test_any_other_shape_is_refused(self):
        for url in ("https://www.facebook.com/share/r/1FVC4hg9FG/",            # the share copy, not the post address
                    "https://m.facebook.com/share/r/ABCdef123/",
                    "https://www.facebook.com/mybag/videos/1234567890",
                    "https://web.facebook.com/permalink.php?story_fbid=1&id=2",
                    "https://www.facebook.com/mybag/photos/1234567890",
                    "https://www.facebook.com/mybag/",
                    "https://www.facebook.com/reel/",
                    "https://www.facebook.com/mybag/posts/"):
            self.assertEqual(posturl.check(url)[1], "post_url_not_a_post", url)

    def test_a_userinfo_part_and_a_strange_port_are_refused(self):
        self.assertEqual(posturl.check("https://user@www.facebook.com/mybag/posts/1234567890")[1], "post_url_not_facebook")
        self.assertEqual(posturl.check("https://www.facebook.com:8443/mybag/posts/1234567890")[1], "post_url_bad_port")

    def test_a_group_url_is_refused_91(self):
        for url in (GROUP_URL, "https://www.facebook.com/groups/1000001/",
                    "https://m.facebook.com/groups/1000001?ref=x"):
            self.assertEqual(posturl.check(url)[1], "post_url_is_a_group", url)

    def test_the_other_refusals(self):
        self.assertEqual(posturl.check("")[1], "post_url_missing")
        self.assertEqual(posturl.check(None)[1], "post_url_missing")
        self.assertEqual(posturl.check("http://www.facebook.com/mybag/posts/1")[1], "post_url_not_https")
        self.assertEqual(posturl.check("https://example.com/mybag/posts/1")[1], "post_url_not_facebook")
        self.assertEqual(posturl.check("https://notfacebook.com/x")[1], "post_url_not_facebook")
        self.assertEqual(posturl.check("https://www.facebook.com/")[1], "post_url_not_a_post")
        self.assertEqual(posturl.check("https://www.facebook.com/my bag/posts/1")[1], "post_url_bad_chars")
        self.assertEqual(posturl.check("https://www.facebook.com/<PAGE>/posts/<POST_ID>")[1], "post_url_bad_chars")

    def test_the_example_placeholder_is_not_usable(self):
        c = json.load(open(os.path.join(ROOT, "config.example.json"), encoding="utf-8"))
        self.assertIn("post_urls", c)
        self.assertIn("mybag", c["post_urls"])
        ok, why = posturl.check(c["post_urls"]["mybag"])
        self.assertFalse(ok, "the example placeholder passed as a real post URL")
        self.assertEqual(why, "post_url_bad_chars")

    def test_for_page_names_the_page_it_is_missing_for_91(self):
        with self.assertRaises(posturl.PostUrlError) as e:
            posturl.for_page({"post_urls": {"khatwa": POST_KHATWA}}, "mybag")
        self.assertEqual(e.exception.why, "post_url_missing:mybag")
        with self.assertRaises(posturl.PostUrlError) as e:
            posturl.for_page({}, "mybag")
        self.assertEqual(e.exception.why, "post_url_missing:mybag")

    def test_for_page_returns_the_url_it_checked(self):
        self.assertEqual(posturl.for_page({"post_urls": {"mybag": POST_MYBAG}}, "mybag"), POST_MYBAG)

    def test_check_pages_names_every_bad_page(self):
        good, bad = posturl.check_pages({"post_urls": {"mybag": POST_MYBAG, "khatwa": GROUP_URL}}, ["mybag", "khatwa"])
        self.assertEqual(good, {"mybag": POST_MYBAG})
        self.assertEqual(bad, [("khatwa", "post_url_is_a_group")])

    def test_check_pages_accepts_a_session_that_is_all_good(self):
        good, bad = posturl.check_pages({"post_urls": {"mybag": POST_MYBAG}}, ["mybag"])
        self.assertEqual(bad, [])
        self.assertEqual(good, {"mybag": POST_MYBAG})


def build_cfg(**over):
    cfg = dict(appsettings.DEFAULTS)
    cfg["captions"] = {"mybag": "hello", "khatwa": "hello"}
    cfg["post_urls"] = {"mybag": POST_MYBAG, "khatwa": POST_KHATWA}
    cfg.update(over)
    return cfg


def build():
    root = tempfile.mkdtemp()
    im = picture()
    cal = anchors.empty({"w": 400, "h": 300})
    for n in anchors.ITEMS:
        anchors.record(cal, n, (50, 50, 150, 100), im)
    anchors.save(os.path.join(root, "calibration.json"), cal)
    opened, clicks, asks = [], [], []
    typed = {"text": ""}

    class B:
        def open_url(self, url):
            opened.append(url)
            return url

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

        def type_text(self, text):
            typed["text"] = text

    def fake(model, snap, anchor, target, timeout):
        asks.append(target)
        text = typed["text"] if ("row" in target or "chip" in target) else "reel"
        return json.dumps({"element": text, "x": 100, "y": 75, "confidence": 0.9, "match": True})

    cfg = build_cfg()
    dr = D.Driver(root, cfg, "dry", vision=Vision(fake, cfg), screen=S(), mouse=M(), browser=B(),
                  run_id="t", sleep=lambda s: None)
    return dr, opened, clicks, asks, root


G = lambda gid, page, name="شنطة تجريبية": {"group_id": gid, "name": name, "page": page,
                                            "url": "https://www.facebook.com/groups/" + gid}


class TSessionNavigatesToThePost(unittest.TestCase):
    def test_the_first_navigation_of_a_session_is_the_post_url_91(self):
        dr, opened, clicks, asks, root = build()
        machine.run_group(dr, G("1000001", "mybag"), "dry")
        self.assertTrue(opened, "nothing was opened")
        self.assertEqual(opened[0], POST_MYBAG)

    def test_no_navigation_in_a_session_is_a_group_url_91(self):
        dr, opened, clicks, asks, root = build()
        store = Store()
        store.import_rows("mybag", [{"group_id": "1000001", "name": "شنطة تجريبية",
                                     "url": "https://www.facebook.com/groups/1000001"}], ("mybag",))
        store.import_rows("khatwa", [{"group_id": "1000002", "name": "شنطة تجريبية",
                                      "url": "https://www.facebook.com/groups/1000002"}], ("khatwa",))
        groups = [G("1000001", "mybag", "شنطة تجريبية"), G("1000002", "khatwa", "شنطة تانية")]
        summary = machine.run_session(dr, store, groups, "dry", "r1")
        self.assertEqual(summary["ok"], 2, summary)
        self.assertFalse([u for u in opened if "/groups/" in u], opened)
        self.assertEqual(sorted(set(opened)), sorted({POST_MYBAG, POST_KHATWA}))

    def test_the_kind_read_runs_on_the_post_of_that_page_91(self):
        dr, opened, clicks, asks, root = build()
        dr._step_open_page(G("1000001", "mybag"))
        dr._step_open_post(G("1000001", "mybag"))
        page_lines = [e for e in dr.events if e["step"] == "post_page"]
        self.assertTrue(page_lines, "the post page was not logged")
        self.assertEqual(page_lines[0]["note"], POST_MYBAG)
        self.assertEqual(page_lines[0]["page"], "mybag")

    def test_the_driver_refuses_a_group_url_even_if_the_config_had_one(self):
        dr, opened, clicks, asks, root = build()
        dr.cfg["post_urls"] = {"mybag": GROUP_URL}
        with self.assertRaises(guards.Refuse) as c:
            dr._step_open_page(G("1000001", "mybag"))
        self.assertEqual(c.exception.why, "post_url_is_a_group:mybag")
        self.assertEqual(opened, [], "a group URL was opened")

    def test_the_browser_itself_refuses_a_group_url_91(self):
        b = browser.Browser(sleep=lambda s: None)
        with self.assertRaises(browser.EnvError) as c:
            b.open_url(GROUP_URL)
        self.assertEqual(c.exception.why, "group_url_not_opened")


class TGateBeforeAnyWindow(unittest.TestCase):
    def test_the_gate_refuses_and_names_the_page(self):
        from fbshare import main as M
        said = []
        ok, why = M.post_urls_gate({"post_urls": {"khatwa": POST_KHATWA}}, [G("1000001", "mybag")], said.append)
        self.assertFalse(ok)
        self.assertEqual(why, "post_url_missing:mybag")
        text = "\n".join(said)
        self.assertIn("REFUSED: post_url_missing:mybag", text)
        self.assertIn("no window was touched", text)

    def test_the_gate_passes_a_session_that_is_all_good(self):
        from fbshare import main as M
        said = []
        ok, why = M.post_urls_gate(build_cfg(), [G("1000001", "mybag"), G("1000002", "khatwa")], said.append)
        self.assertTrue(ok)
        self.assertEqual(why, "")
        self.assertEqual(said, [])

    def test_the_gate_runs_before_the_driver_is_built(self):
        src = open(os.path.join(ROOT, "fbshare", "main.py"), encoding="utf-8").read()
        self.assertLess(src.index("post_urls_gate(cfg, groups"), src.index("driver.Driver("),
                        "the post URL gate is not before the driver (a window could be touched first)")


class TCalibrateCheckOnEachScreen(unittest.TestCase):
    def setup(self, image=None, geo_rect=None, record=("share_button", "caption_box")):
        root = tempfile.mkdtemp()
        im = image or picture()
        cal = anchors.empty({"w": 400, "h": 300}, {"version": "x", "rect": geo_rect} if geo_rect else None)
        for n in record:
            anchors.record(cal, n, (50, 50, 150, 100), im)
        anchors.save(os.path.join(root, "calibration.json"), cal)
        grabs = []

        class S:
            def __init__(self, img):
                self.img = img

            def grab(self):
                grabs.append(len(grabs))
                return self.img.copy()

            def window_rect(self, t=None):
                return geo_rect
        return root, S(im), grabs

    def test_geometry_failure_stops_before_any_control_is_checked(self):
        root, screen, grabs = self.setup(geo_rect={"left": 0, "top": 0, "width": 800, "height": 600})
        asked, said = [], []
        class S2:
            def grab(self):
                return Image.new("RGB", (1000, 800), (200, 200, 200))     # a different screen size
            def window_rect(self, t=None):
                return {"left": 0, "top": 0, "width": 800, "height": 600}
        code = calibrate.verify(root, say=said.append, screen=S2(), ask=lambda p: asked.append(p) or "", sleep=lambda s: None)
        self.assertEqual(code, 1)
        text = "\n".join(said)
        self.assertIn("geometry: screen_size_changed", text)
        self.assertIn("the per-control check was not run", text)
        self.assertEqual(asked, [], "a control was prompted after geometry failed")

    def test_every_control_matching_on_its_own_screen_passes(self):
        root, screen, grabs = self.setup()
        said, asked = [], []
        code = calibrate.verify(root, say=said.append, screen=screen, ask=lambda p: asked.append(p) or "", sleep=lambda s: None)
        self.assertEqual(code, 0, "\n".join(said))
        text = "\n".join(said)
        self.assertIn("check passed", text)
        self.assertIn("checked on their own screens: 2 OK, 0 OK-empty, 0 MISMATCH, 0 UNSTABLE, 0 NOT_ON_SCREEN", text)
        self.assertEqual(len(asked), 2, "each control must be prompted on its own screen")
        self.assertGreaterEqual(len(grabs), 3, "one screenshot was reused for the controls")

    def test_a_control_that_does_not_match_on_its_own_screen_fails(self):
        root, screen, grabs = self.setup()
        alt = Image.new("RGB", (400, 300), (20, 20, 20))      # a screen the anchor cannot match on
        class S:
            def grab(self):
                return alt.copy()                             # the same wrong screen every time: not a motion case
            def window_rect(self, t=None):
                return None
        said = []
        code = calibrate.verify(root, say=said.append, screen=S(), ask=lambda p: "", sleep=lambda s: None)
        self.assertEqual(code, 1)
        text = "\n".join(said)
        self.assertIn("MISMATCH", text)
        self.assertIn("check failed", text)

    def test_a_screen_never_opened_is_not_on_screen_and_a_checked_one_still_passes(self):
        root, screen, grabs = self.setup()
        said, state = [], {"n": 0}
        def ask(p):
            state["n"] += 1
            return "s" if state["n"] == 2 else ""
        code = calibrate.verify(root, say=said.append, screen=screen, ask=ask, sleep=lambda s: None)
        text = "\n".join(said)
        self.assertIn("NOT_ON_SCREEN caption_box", text)
        self.assertIn("never opened, so not checked: caption_box", text)
        self.assertEqual(code, 0, text)

    def test_skipping_every_screen_is_a_failure(self):
        root, screen, grabs = self.setup()
        said = []
        code = calibrate.verify(root, say=said.append, screen=screen, ask=lambda p: "s", sleep=lambda s: None)
        self.assertEqual(code, 1)
        self.assertIn("nothing was checked", "\n".join(said))

    def test_each_prompt_names_the_control_and_its_screen(self):
        root, screen, grabs = self.setup()
        asked = []
        calibrate.verify(root, say=lambda *a: None, screen=screen, ask=lambda p: asked.append(p) or "", sleep=lambda s: None)
        self.assertEqual(len(asked), 2)
        said = []
        calibrate.verify(root, say=said.append, screen=screen, ask=lambda p: "", sleep=lambda s: None)
        text = "\n".join(said)
        self.assertIn("check: share_button", text)
        self.assertIn('افتح البوست نفسه في كروم', text)


class TAuditLongNumberInsideAHash(unittest.TestCase):
    """The audit rule for a bare 15-17 digit Facebook group id fired on a sha256 inside docs/manifest.md, because a hash
    can contain a run that long. The rule now skips digits that sit inside a 64-character hash. That is a loosened
    assertion, so these three tests pin the boundary: a bare number of that length still fails, the same digits inside a
    hash do not, and a bare number next to a hash still fails.

    The fixtures are assembled from parts on purpose: a literal 64-hex string or a literal 15-digit number in this file
    would trip the very rules it is testing (and the public audit would refuse to push the tree)."""

    HASH_PARTS = ("0518008dfcec", "34a336564c4a", "eb4b777ef73c", "17dc1b993152", "013374710c93", "54ac")

    @classmethod
    def long_hash(cls):
        return "".join(cls.HASH_PARTS)

    @staticmethod
    def long_id():
        return "100064" + "123456789"

    def audit(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("audit_public", os.path.join(ROOT, "docs", "audit_public.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def names(self, rel, text):
        return [h[0] for h in self.audit().scan_text(rel, text, set())]

    def test_a_bare_long_number_is_still_a_hit(self):
        self.assertIn("facebook_group_id", self.names("notes.md", "the id " + self.long_id() + " is here\n"))

    def test_the_same_digits_inside_a_sha256_are_not_a_hit(self):
        line = "| tests/test_copy10.py | 11448 | " + self.long_hash() + " |\n"
        self.assertNotIn("facebook_group_id", self.names("docs/manifest.md", line))

    def test_a_bare_number_next_to_a_hash_is_still_a_hit(self):
        line = self.long_hash() + " " + self.long_id() + "\n"
        self.assertIn("facebook_group_id", self.names("docs/manifest.md", line))


if __name__ == "__main__":
    unittest.main()
