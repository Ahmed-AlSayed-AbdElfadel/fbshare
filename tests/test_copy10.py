"""Copy 10: the group row is the target check (req 152), and a control this UI does not have is skipped cleanly."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PIL import Image, ImageDraw
from fbshare import anchors, appsettings, calibrate, driver as D, guards, machine
from fbshare.vision import Vision

GROUP = {"group_id": "1000000", "name": "شنطة تجريبية", "page": "mybag",
         "url": "https://www.facebook.com/groups/1000000"}


def picture(shade=200):
    im = Image.new("RGB", (400, 300), (shade, shade, shade))
    d = ImageDraw.Draw(im)
    d.rectangle((50, 50, 150, 100), fill=(30, 90, 200))
    for x in range(60, 140, 10):
        d.rectangle((x, 60, x + 4, 90), fill=(255, 255, 255))
    return im


def build(items=("share_button", "share_dialog", "search_field", "first_result", "chip", "next_button",
                 "caption_box", "post_button"), answer=None):
    """A driver on a fake screen. `answer(question)` decides what each vision read returns; every grab is counted."""
    root = tempfile.mkdtemp()
    im = picture()
    cal = anchors.empty({"w": 400, "h": 300})
    for n in items:
        anchors.record(cal, n, (50, 50, 150, 100), im)
    anchors.save(os.path.join(root, "calibration.json"), cal)
    grabs, clicks, asks = [], [], []

    class S:
        def grab(self):
            grabs.append(len(grabs))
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
            self.typed = text

    def fake(model, snap, anchor, target, timeout):
        asks.append(target)
        if "kind of post" in target:                  # copy 17: the post kind is a question, answered in words
            return json.dumps({"element": "reel", "x": 100, "y": 75, "confidence": 0.9, "match": True})
        text = (answer or (lambda q: GROUP["name"]))(target)
        return json.dumps({"element": text, "x": 100, "y": 75, "confidence": 0.9, "match": True})

    cfg = dict(appsettings.DEFAULTS)
    cfg["captions"] = {"mybag": "hello"}
    cfg["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890"}      # req 91
    dr = D.Driver(root, cfg, "dry", vision=Vision(fake, cfg), screen=S(), mouse=M(), run_id="t", sleep=lambda s: None)
    return dr, grabs, clicks, asks


class TRowGuard(unittest.TestCase):
    def test_two_equal_reads_of_the_row_allow_the_click(self):
        dr, grabs, clicks, asks = build()
        dr._step_select_group(GROUP)
        row_asks = [q for q in asks if "row" in q]
        self.assertEqual(len(row_asks), 2, "the row was not read twice")
        self.assertEqual(len(clicks), 1, "the row was not clicked exactly once")

    def test_the_two_reads_come_from_two_fresh_screenshots(self):
        dr, grabs, clicks, asks = build()
        before = len(grabs)
        dr._step_select_group(GROUP)
        self.assertGreaterEqual(len(grabs) - before, 2, "one screenshot was reused for both reads")

    def test_an_unreadable_row_refuses_before_the_click(self):
        dr, grabs, clicks, asks = build(answer=lambda q: "" if "row" in q else GROUP["name"])
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(GROUP)
        self.assertEqual(c.exception.why, "target_unreadable")
        self.assertEqual(clicks, [])

    def test_a_different_row_refuses_before_the_click(self):
        dr, grabs, clicks, asks = build(answer=lambda q: "جروب تاني" if "row" in q else GROUP["name"])
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(GROUP)
        self.assertEqual(c.exception.why, "target_mismatch")
        self.assertEqual(clicks, [])

    def test_a_row_that_differs_only_in_spacing_and_case_still_matches(self):
        dr, grabs, clicks, asks = build(answer=lambda q: "  شنطة   تجريبية  " if "row" in q else GROUP["name"])
        dr._step_select_group(GROUP)
        self.assertEqual(len(clicks), 1)

    def test_the_typed_text_is_never_the_confirmation(self):
        # the vision answer comes from the row crop only; if it reads what was typed, the guard still compares it to
        # the planned group name, so a typed-but-wrong row is refused
        dr, grabs, clicks, asks = build(answer=lambda q: "mybag" if "row" in q else GROUP["name"])
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(GROUP)
        self.assertEqual(c.exception.why, "target_mismatch")
        self.assertEqual(clicks, [])

    def test_no_calibrated_row_region_refuses(self):
        dr, grabs, clicks, asks = build(items=("share_button", "search_field", "caption_box", "post_button"))
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(GROUP)
        self.assertEqual(c.exception.why, "target_region_unknown")
        self.assertEqual(clicks, [])

    def test_row_guard_uses_the_same_comparison_as_the_chip_guard(self):
        self.assertTrue(guards.row_guard("A B", " a   b ", "A B"))
        with self.assertRaises(guards.Refuse) as c:
            guards.row_guard("A B", "", "A B")
        self.assertEqual(c.exception.why, "target_unreadable")
        with self.assertRaises(guards.Refuse) as c:
            guards.row_guard("A B", "C", "A B")
        self.assertEqual(c.exception.why, "target_mismatch")
        with self.assertRaises(guards.Refuse) as c:
            guards.chip_guard("A B", "A B", "A B", "C")
        self.assertEqual(c.exception.why, "chip_mismatch_B")


class TMissingControls(unittest.TestCase):
    def test_without_a_chip_the_run_does_not_refuse_and_logs_once(self):
        dr, grabs, clicks, asks = build(items=("share_button", "share_dialog", "search_field", "first_result",
                                              "next_button", "caption_box", "post_button"))
        dr._step_confirm_group(GROUP)
        dr._step_confirm_group(GROUP)
        lines = [e for e in dr.events if e["step"] == "chip"]
        self.assertEqual(len(lines), 1, "chip not_calibrated was logged more than once")
        self.assertEqual(lines[0]["note"], "not_calibrated")

    def test_without_next_the_run_does_not_refuse_and_logs_once(self):
        dr, grabs, clicks, asks = build(items=("share_button", "share_dialog", "search_field", "first_result",
                                              "caption_box", "post_button"))
        dr._step_confirm_group(GROUP)
        dr._step_confirm_group(GROUP)
        lines = [e for e in dr.events if e["step"] == "next_button"]
        self.assertEqual(len(lines), 1, "next_button not_calibrated was logged more than once")
        self.assertEqual(clicks, [], "a control that is not calibrated was clicked")

    def test_a_calibrated_chip_is_still_an_extra_guard(self):
        dr, grabs, clicks, asks = build(answer=lambda q: "جروب تاني" if "chip" in q else GROUP["name"])
        with self.assertRaises(guards.Refuse) as c:
            dr._step_confirm_group(GROUP)
        self.assertEqual(c.exception.why, "chip_mismatch_A")

    def test_a_wrong_row_stops_the_group_without_retrying(self):
        dr, grabs, clicks, asks = build(answer=lambda q: "جروب تاني" if "row" in q else GROUP["name"])
        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(dr, GROUP, "dry")
        self.assertEqual(c.exception.why, "target_mismatch")
        self.assertEqual(len([e for e in dr.events if e["step"] == "type"]), 1, "the group was retried")

    def test_a_full_dry_group_runs_without_a_chip(self):
        dr, grabs, clicks, asks = build(items=("share_button", "share_dialog", "search_field", "first_result",
                                              "caption_box", "post_button"))
        r = machine.run_group(dr, GROUP, "dry")
        self.assertEqual(r["result"], "dry_ok")
        self.assertFalse(any(c[0] >= 300 and c[1] >= 300 for c in clicks), "a click landed in the Post box")


class TCalibrationPrompts(unittest.TestCase):
    def test_every_required_control_prints_an_arabic_line_with_its_english_name(self):
        for name in ("share_button", "share_dialog", "search_field", "first_result", "caption_box", "post_button"):
            line = calibrate.prompt_for(name)
            self.assertIn("control: " + name, line, "the English name left the line")
            self.assertTrue(any("\u0600" <= ch <= "\u06ff" for ch in line), "no Arabic on the line: " + line)
            self.assertGreater(len(line.split("  -  ")[1]), 10)

    def test_the_two_optional_controls_say_they_are_optional(self):
        for name in ("chip", "next_button"):
            line = calibrate.prompt_for(name)
            self.assertIn("control: " + name, line)
            self.assertTrue(any("\u0600" <= ch <= "\u06ff" for ch in line), line)

    def test_the_line_is_printed_before_the_prompt_of_each_control(self):
        root = tempfile.mkdtemp()
        im = picture()
        said = []

        class S:
            def grab(self):
                return im.copy()

            def window_rect(self, t=None):
                return None

        class M:
            def __init__(self):
                self.i = 0

            def pos(self):
                self.i += 1
                return (50, 50) if self.i % 2 else (150, 100)

        order = list(anchors.ITEMS + anchors.OPTIONAL)        # copy 19: the optional row pitch box is offered too
        state = {"n": 0}

        def ask(prompt):
            name = order[state["n"]]
            state["n"] += 1
            return "s" if name in ("chip", "next_button", "second_result") else ""

        calibrate.run(root, say=said.append, screen=S(), mouse=M(), ask=ask, sleep=lambda s: None, seconds=0, kind="reel")
        printed = [line for line in said if line.startswith("control: ")]
        self.assertEqual(len(printed), 9)
        for name in ("share_button", "share_dialog", "search_field", "first_result", "caption_box", "post_button"):
            self.assertTrue(any(line.startswith("control: " + name + "  -  ") for line in printed), name)


class TCalibrationSkips(unittest.TestCase):
    def test_skipping_the_chip_and_the_next_button_is_clean(self):
        root = tempfile.mkdtemp()
        im = picture()
        said = []

        class S:
            def grab(self):
                return im.copy()

            def window_rect(self, t=None):
                return None

        class M:
            def __init__(self):
                self.i = 0

            def pos(self):
                self.i += 1
                return (50, 50) if self.i % 2 else (150, 100)

        skip = {"chip", "next_button", "second_result"}
        state = {"n": 0}
        order = list(anchors.ITEMS + anchors.OPTIONAL)

        def ask(prompt):
            name = order[state["n"]]
            state["n"] += 1
            return "s" if name in skip else ""

        code = calibrate.run(root, say=said.append, screen=S(), mouse=M(), ask=ask, sleep=lambda s: None,
                             seconds=0, kind="reel")
        self.assertEqual(code, 0, "\n".join(said))
        data = json.load(open(os.path.join(root, "calibration.json"), encoding="utf-8"))
        self.assertNotIn("chip", data["items"])
        self.assertNotIn("next_button", data["items"])
        self.assertEqual(len(data["items"]), 6)
        self.assertEqual(data["post_kind"], "reel")
        self.assertTrue(any("not calibrated" in line and "chip" in line for line in said), said)


if __name__ == "__main__":
    unittest.main()
