"""Copy 16: the stability check samples one screen, and a moving box cannot pass `calibrate --check`.

The first dry run on copy 15 stopped three groups with `screen_not_stable` before any click. `wait_loaded` compared
every calibrated box on every screen, so on the post screen the dialog and composer boxes were compared against a
playing reel. Ahmed's own numbers, max pixel difference between shots taken seconds apart: share_button [0,0],
share_dialog [0,0], search_field [131,161], first_result [154,142], caption_box [151,144], post_button [24,56].

The fakes here are shaped like that: each control box holds its own control only on the screen that control lives on,
and on the other two screens it shows the post, which plays, so those pixels change on every grab. The run must
survive that, and must still stop when the control it is about to act on is the thing that is moving.
"""
import json
import os
import random
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PIL import Image, ImageDraw
from fbshare import anchors, appsettings, calibrate, driver as D, guards, imagelogic, machine
from fbshare.vision import Vision

BOXES = {
    "share_button": (50, 50, 150, 100),
    "share_dialog": (200, 50, 300, 100),
    "search_field": (50, 120, 150, 170),
    "first_result": (200, 120, 300, 170),
    "caption_box": (50, 190, 150, 240),
    "post_button": (200, 190, 300, 240),
}
NAME = "شنطة تجريبية"
POST_URL = "https://www.facebook.com/mybag/posts/1234567890"


def _panel(d, box):
    x1, y1, x2, y2 = box
    d.rectangle((x1 + 4, y1 + 4, x2 - 4, y2 - 4), outline=(70, 70, 70), width=3)
    for i in range(6):
        d.rectangle((x1 + 10 + i * 12, y1 + 12, x1 + 16 + i * 12, y2 - 12), fill=(120, 120, 120))


def _arrow(d, box):
    x1, y1, x2, y2 = box
    d.rectangle((x1 + 25, y1 + 18, x2 - 25, y2 - 18), outline=(35, 35, 35), width=5)


def _video(d, box, tick):
    """A frame of a playing video: the same box, different pixels on every grab."""
    x1, y1, x2, y2 = box
    rng = random.Random("%s|%s" % (tick, box))
    for gx in range(x1 + 6, x2 - 6, 8):
        for gy in range(y1 + 6, y2 - 6, 10):
            v = rng.randrange(20, 240)
            d.rectangle((gx, gy, gx + 7, gy + 9), fill=(v, v, v))


def render(screen, tick, moving=()):
    """One screen of the flow. Only the controls of that screen show their control; every other box shows the post
    behind it, which plays. `moving` forces a box to move even on its own screen."""
    im = Image.new("RGB", (400, 300), (235, 235, 235))
    d = ImageDraw.Draw(im)
    for name, box in BOXES.items():
        if name in moving:
            _video(d, box, tick)
        elif D.SCREEN_OF[name] == screen:
            _arrow(d, box) if name == "share_button" else _panel(d, box)
        else:
            _video(d, box, tick)
    return im


def calibration(root):
    cal = anchors.empty({"w": 400, "h": 300})
    for name, box in BOXES.items():
        anchors.record(cal, name, box, render(D.SCREEN_OF[name], 0))
    anchors.save(os.path.join(root, "calibration.json"), cal)
    return cal


class Screen:
    def __init__(self, state):
        self.state = state
        self.grabs = 0

    def grab(self):
        self.grabs += 1
        self.state["tick"] = self.grabs
        return render(self.state["screen"], self.grabs, self.state["moving"])

    def window_rect(self, t=None):
        return None


def build(moving=()):
    root = tempfile.mkdtemp()
    calibration(root)
    state = {"screen": "post", "tick": 0, "typed": "", "moving": tuple(moving)}
    clicks, asks = [], []

    class M:
        def click_box(self, box, rng, sleep):
            box = tuple(box)
            clicks.append(box)
            name = [n for n, b in BOXES.items() if b == box]
            if name and name[0] == "share_button":
                state["screen"] = "dialog"
            elif name and name[0] in ("search_field", "first_result", "chip", "next_button"):
                state["screen"] = "composer" if name[0] == "next_button" else "dialog"
            elif name and name[0] == "caption_box":
                state["screen"] = "composer"
            if name and name[0] == "first_result":
                state["screen"] = "composer"        # this UI has no chip and no Next: the row opens the composer
            return (box[0] + 1, box[1] + 1)

        def in_corner(self):
            return False

        def type_text(self, text):
            state["typed"] = text

    class B:
        def open_url(self, url):
            state["screen"] = "post"
            return url

    def fake(model, snap, anchor, target, timeout):
        asks.append(target)
        if "row of the group list" in target or "chip" in target:
            return json.dumps({"element": state["typed"], "x": 60, "y": 70, "confidence": 0.9, "match": True})
        return json.dumps({"element": "reel", "x": 250, "y": 75, "confidence": 0.9, "match": True})

    cfg = dict(appsettings.DEFAULTS)
    cfg["captions"] = {"mybag": "hello"}
    cfg["post_urls"] = {"mybag": POST_URL}
    screen = Screen(state)
    dr = D.Driver(root, cfg, "dry", vision=Vision(fake, cfg), screen=screen, mouse=M(), browser=B(),
                  run_id="t", sleep=lambda s: None)
    return dr, state, screen, clicks, asks, root


GROUP = lambda: {"group_id": "1000001", "name": NAME, "page": "mybag",
                 "url": "https://www.facebook.com/groups/1000001"}


class TTheStabilityCheckSamplesOneScreen(unittest.TestCase):
    def test_the_post_screen_samples_only_the_share_button(self):
        dr, state, screen, clicks, asks, root = build()
        self.assertEqual(dr.stability_items("open_post"), ("share_button",))

    def test_each_step_samples_the_screen_it_acts_on(self):
        dr, state, screen, clicks, asks, root = build()
        self.assertEqual(dr.stability_items("select_group"), ("first_result", "search_field", "share_dialog"))
        self.assertEqual(dr.stability_items("preview"), ("caption_box", "post_button"))
        self.assertEqual(dr.stability_items("confirm_group"), (), "a UI with no chip and no Next acts on nothing here")
        self.assertEqual(dr.stability_items("open_page"), (), "this step only navigates")

    def test_a_step_whose_control_is_not_calibrated_has_nothing_to_settle(self):
        root = tempfile.mkdtemp()
        cal = anchors.empty({"w": 400, "h": 300})
        anchors.record(cal, "share_button", BOXES["share_button"], render("post", 0))
        anchors.save(os.path.join(root, "calibration.json"), cal)
        cfg = dict(appsettings.DEFAULTS)
        dr = D.Driver(root, cfg, "dry", run_id="t", sleep=lambda s: None)
        self.assertEqual(dr.stability_items("preview"), (), "a screen whose controls were never calibrated")
        self.assertTrue(dr.wait_loaded("preview"))

    def test_open_page_grabs_nothing_and_has_nothing_to_settle(self):
        dr, state, screen, clicks, asks, root = build()
        self.assertTrue(dr.wait_loaded("open_page"))
        self.assertEqual(screen.grabs, 0, "the navigator-only step grabbed the screen")

    def test_the_old_way_of_sampling_every_box_would_have_stopped_the_run(self):
        dr, state, screen, clicks, asks, root = build()
        a = dr._work_signature(render("post", 1))              # every calibrated box, as copy 15 did it
        b = dr._work_signature(render("post", 2))
        self.assertFalse(imagelogic.sig_close(a, b), "the fixture does not move: the regression would not be caught")
        self.assertTrue(dr.wait_loaded("open_post"), "the post screen was refused although its own control is still")

    def test_a_moving_control_on_its_own_screen_still_stops_the_group(self):
        dr, state, screen, clicks, asks, root = build(moving=("share_button",))
        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(dr, GROUP(), "dry")
        self.assertEqual(c.exception.why, "screen_not_stable")
        self.assertEqual(clicks, [], "something was clicked on a screen that never settled")

    def test_an_unknown_step_falls_back_to_every_control(self):
        dr, state, screen, clicks, asks, root = build()
        self.assertEqual(dr.stability_items("a_step_nobody_wrote_yet"), tuple(sorted(BOXES)))
        self.assertFalse(dr.wait_loaded("a_step_nobody_wrote_yet"), "an unknown step was sampled loosely")


class TTheDryRunReachesTheEnd(unittest.TestCase):
    def test_the_whole_flow_runs_on_a_post_whose_other_boxes_move(self):
        dr, state, screen, clicks, asks, root = build()
        machine.run_group(dr, GROUP(), "dry")
        self.assertEqual(clicks, [BOXES["share_button"], BOXES["share_dialog"], BOXES["search_field"],
                                  BOXES["first_result"], BOXES["caption_box"]], clicks)   # dry never clicks Post
        steps = [e["step"] for e in dr.events]
        for step in ("open_page", "open_post", "share_button", "share_dialog", "select_group", "preview"):
            self.assertIn(step, steps, step)
        row = [e for e in dr.events if e["step"] == "row_check"][0]
        self.assertEqual((row["want"], row["read_a"], row["read_b"]), (NAME, NAME, NAME))


class Scripted:
    def __init__(self, images):
        self.images, self.i = images, 0

    def grab(self):
        im = self.images[min(self.i, len(self.images) - 1)]
        self.i += 1
        return im.copy()

    def window_rect(self, t=None):
        return None


class TCalibrateCheckReportsAMovingBox(unittest.TestCase):
    def cal(self, names):
        root = tempfile.mkdtemp()
        cal = anchors.empty({"w": 400, "h": 300})
        for n in names:
            anchors.record(cal, n, BOXES[n], render(D.SCREEN_OF[n], 0))
        anchors.save(os.path.join(root, "calibration.json"), cal)
        return root

    def test_a_box_that_moves_between_the_two_grabs_is_unstable_and_fails_the_check(self):
        root = self.cal(["share_button"])
        screen = Scripted([render("post", 0), render("post", 0), render("post", 9, moving=("share_button",))])
        said = []
        code = calibrate.verify(root, say=said.append, screen=screen, ask=lambda p="": "",
                                names=["share_button"], sleep=lambda s: None)
        text = "\n".join(said)
        self.assertEqual(code, 1, text)
        self.assertIn("UNSTABLE share_button", text)
        self.assertIn("unstable, so not usable as an anchor: share_button", text)
        self.assertIn("moved between two grabs", text)
        self.assertNotIn("OK share_button", text)

    def test_a_still_box_keeps_its_ok_line_and_the_summary_keeps_its_shape(self):
        root = self.cal(["share_button", "caption_box"])
        screen = Scripted([render("post", 0), render("post", 0), render("post", 0),
                           render("composer", 0), render("composer", 0)])
        said = []
        code = calibrate.verify(root, say=said.append, screen=screen, ask=lambda p="": "",
                                names=["share_button", "caption_box"], sleep=lambda s: None)
        text = "\n".join(said)
        self.assertEqual(code, 0, text)
        self.assertIn("OK share_button", text)
        self.assertIn("OK caption_box", text)
        self.assertIn("checked on their own screens: 2 OK, 0 OK-empty, 0 MISMATCH, 0 UNSTABLE, 0 NOT_ON_SCREEN "
                      "(2 calibrated)", text)
        self.assertIn("0 UNSTABLE", text)        # copy 22: the summary names the count; the detail line stays absent
        self.assertNotIn("unstable, so not usable as an anchor", text)

    def test_the_two_grabs_are_one_point_two_seconds_apart(self):
        root = self.cal(["share_button"])
        screen = Scripted([render("post", 0), render("post", 0)])
        slept = []
        calibrate.verify(root, say=lambda *a: None, screen=screen, ask=lambda p="": "",
                         names=["share_button"], sleep=slept.append)
        self.assertEqual(slept, [1.2])

    def test_a_content_control_is_motion_checked_too(self):
        root = self.cal(["first_result"])
        screen = Scripted([render("dialog", 0), render("dialog", 0), render("dialog", 9, moving=("first_result",))])
        said = []
        code = calibrate.verify(root, say=said.append, screen=screen, ask=lambda p="": "",
                                names=["first_result"], sleep=lambda s: None)
        text = "\n".join(said)
        self.assertEqual(code, 1, text)
        self.assertIn("UNSTABLE first_result", text)
        self.assertNotIn("MISMATCH first_result", text, "the shape check should have passed this box")

    def test_a_still_row_reports_its_shape_and_passes(self):
        root = self.cal(["first_result"])
        screen = Scripted([render("dialog", 0), render("dialog", 0)])
        said = []
        code = calibrate.verify(root, say=said.append, screen=screen, ask=lambda p="": "",
                                names=["first_result"], sleep=lambda s: None)
        self.assertEqual(code, 0, "\n".join(said))
        self.assertIn("OK first_result (row shape; the name is read at run time)", "\n".join(said))


if __name__ == "__main__":
    unittest.main()
