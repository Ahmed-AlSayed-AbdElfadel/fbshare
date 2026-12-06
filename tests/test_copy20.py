"""Copy 20: the top-up works on the calibration file Ahmed actually has.

`add_control` required every name in `anchors.ITEMS`, and that tuple includes `chip` and `next_button`, which this UI
does not have. Ahmed's own file, the one the copy 19 run uses and `calibrate --check` reports clean on, therefore
refused with `REFUSED: calibration_incomplete:chip,next_button`: the top-up was unusable on exactly the file it was
built for. The completeness check now uses `anchors.REQUIRED`, the six controls a run cannot work without, so a
missing optional control is not an incompleteness. Every other validation in `add_control` is unchanged.
"""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fbshare import anchors, calibrate
from tests.test_copy19 import AddFakes, NAME_A, NAME_B, STATIC, row_box, screen_image


def laptop_file(items=anchors.REQUIRED, size=(400, 300), im=None):
    """The file Ahmed has: the six required boxes, no chip, no next_button, no second_result."""
    import tempfile
    root = tempfile.mkdtemp()
    im = im if im is not None else screen_image((NAME_A, NAME_B))
    cal = anchors.empty({"w": size[0], "h": size[1]})
    for n in items:
        anchors.record(cal, n, row_box(0) if n == "first_result" else STATIC, im)
    cal["post_kind"] = "reel"
    anchors.save(os.path.join(root, "calibration.json"), cal)
    return root, im


def top_up(root, im, corners=None, answer=""):
    f = AddFakes(im, corners, answer)
    code = calibrate.add_control(root, "second_result", say=f.said.append, screen=f.screen(), mouse=f.mouse(),
                                 ask=f.ask, sleep=lambda s: None, seconds=0)
    return code, f


class TTheRequiredSet(unittest.TestCase):
    def test_the_required_set_is_the_six_the_run_cannot_work_without(self):
        self.assertEqual(set(anchors.REQUIRED),
                         {"share_button", "share_dialog", "search_field", "first_result", "caption_box", "post_button"})

    def test_the_optional_controls_are_not_required(self):
        for name in ("chip", "next_button"):
            self.assertIn(name, anchors.ITEMS, name)
            self.assertNotIn(name, anchors.REQUIRED, name)
        for name in anchors.REQUIRED:
            self.assertIn(name, anchors.ITEMS, name)
        self.assertEqual(set(anchors.REQUIRED) | {"chip", "next_button"}, set(anchors.ITEMS))
        self.assertNotIn("second_result", anchors.REQUIRED)


class TTheTopUpOnTheLaptopFile(unittest.TestCase):
    def test_the_top_up_works_on_a_file_without_chip_and_next_button(self):
        root, im = laptop_file()
        path = os.path.join(root, "calibration.json")
        before = json.load(open(path, encoding="utf-8"))["items"]
        self.assertNotIn("chip", before)
        self.assertNotIn("next_button", before)
        box = row_box(1)
        code, f = top_up(root, im, [(box[0], box[1]), (box[2], box[3])])
        self.assertEqual(code, 0, f.said)
        self.assertFalse([line for line in f.said if "incomplete" in line], f.said)
        after = json.load(open(path, encoding="utf-8"))["items"]
        self.assertEqual(list(after["second_result"]["box"]), list(box))
        for name, item in before.items():
            self.assertEqual(after[name], item, "the add changed " + name)
        self.assertEqual(len(after), len(before) + 1)

    def test_the_laptop_file_keeps_its_backup(self):
        root, im = laptop_file()
        path = os.path.join(root, "calibration.json")
        before = open(path, "rb").read()
        box = row_box(1)
        top_up(root, im, [(box[0], box[1]), (box[2], box[3])])
        self.assertEqual(open(path + ".bak", "rb").read(), before, "the add is not undoable")

    def test_a_missing_required_box_is_still_refused(self):
        root, im = laptop_file(items=("share_button", "search_field", "first_result", "caption_box", "post_button"))
        path = os.path.join(root, "calibration.json")
        before = open(path, "rb").read()
        box = row_box(1)
        with self.assertRaises(anchors.AnchorError) as c:
            top_up(root, im, [(box[0], box[1]), (box[2], box[3])])
        self.assertEqual(c.exception.why, "calibration_incomplete:share_dialog")
        self.assertEqual(open(path, "rb").read(), before, "the file changed on a refusal")

    def test_a_changed_screen_still_refuses_on_the_laptop_file(self):
        root, im = laptop_file()
        path = os.path.join(root, "calibration.json")
        before = open(path, "rb").read()
        other = screen_image((NAME_A, NAME_B), size=(500, 400))
        box = row_box(1)
        with self.assertRaises(anchors.AnchorError) as c:
            top_up(root, other, [(box[0], box[1]), (box[2], box[3])])
        self.assertEqual(c.exception.why, "screen_size_changed")
        self.assertEqual(open(path, "rb").read(), before)

    def test_a_box_on_the_first_row_still_refuses_on_the_laptop_file(self):
        root, im = laptop_file()
        box = row_box(0)
        with self.assertRaises(anchors.AnchorError) as c:
            top_up(root, im, [(box[0], box[1]), (box[2], box[3])])
        self.assertEqual(c.exception.why, "second_result_not_below_first_result")

    def test_the_top_up_still_refuses_a_required_control(self):
        root, im = laptop_file()
        f = AddFakes(im, [], "")
        with self.assertRaises(anchors.AnchorError) as c:
            calibrate.add_control(root, "caption_box", say=f.said.append, screen=f.screen(), mouse=f.mouse(),
                                  ask=f.ask, sleep=lambda s: None, seconds=0)
        self.assertEqual(c.exception.why, "not_optional:caption_box")


class TTheBuildIsReview20(unittest.TestCase):
    """Copy 21 moved the exact marker string to tests/test_copy21.py, because the marker names the build. What stays
    here is the property: a marker exists, `version` prints it, and this copy's test file ships."""

    def test_the_build_marker_and_its_test_file(self):
        import fbshare
        self.assertTrue(fbshare.MARKER.startswith("review-"), "the build marker is missing")
        self.assertTrue(os.path.exists(os.path.join(ROOT, "tests", "test_copy20.py")))

    def test_version_prints_the_marker(self):
        import io
        import contextlib
        import fbshare
        from fbshare import main as M
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            M.cmd_version(None)
        self.assertIn("build: " + fbshare.MARKER, buf.getvalue())


if __name__ == "__main__":
    unittest.main()
