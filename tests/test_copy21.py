"""Copy 21: the optional row-pitch box is checked by shape, not by a pixel signature.

`second_result` is a group row: its pixels are whatever the search returned, another group's name and avatar, and when
the list holds one result the box is empty. A signature can never match that, so `calibrate --check` failed a correct
calibration with `MISMATCH second_result anchor_mismatch:second_result` while the other six controls read OK. It is now
verified the way the group row is verified, by shape, plus the geometry that makes it a row pitch at all, and an empty
box at check time is a pass with a note. `--add` uses the same verdict, so the two paths cannot disagree. Nothing about
the run's use of the box, the pitch rule, or any guard changed.
"""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PIL import Image, ImageDraw
from fbshare import anchors, calibrate, imagelogic
from tests.test_copy19 import AddFakes, NAME_A, NAME_B, STATIC, row_box, screen_image


def make(root=None, im=None, size=(400, 300), second_box=None, raw_box=None):
    """A calibration with the six required boxes and the optional row box, ready for `--check`."""
    root = root or tempfile.mkdtemp()
    im = im if im is not None else screen_image((NAME_A, NAME_B))
    cal = anchors.empty({"w": size[0], "h": size[1]})
    for n in anchors.REQUIRED:
        anchors.record(cal, n, row_box(0) if n == "first_result" else STATIC, im)
    anchors.record(cal, "second_result", second_box or row_box(1), im)
    if raw_box:                                   # a box that `record` would refuse, written straight in
        cal["items"]["second_result"]["box"] = list(raw_box)
    cal["post_kind"] = "reel"
    anchors.save(os.path.join(root, "calibration.json"), cal)
    return root, im


def check(root, im, names=("second_result",)):
    said = []

    class S:
        def grab(self):
            return im.copy()

        def window_rect(self, t=None):
            return None

    code = calibrate.verify(root, say=said.append, screen=S(), names=list(names), ask=lambda p="": "",
                            sleep=lambda s: None, stability_gap=0)
    return code, said


class TTheRowBoxIsCheckedByShape(unittest.TestCase):
    def test_a_box_over_another_group_name_is_ok(self):
        root, im = make()                      # row 2 shows NAME_B, the box was calibrated on whatever was there
        code, said = check(root, im)
        self.assertEqual(code, 0, said)
        self.assertTrue([line for line in said if line.startswith("OK second_result")], said)
        self.assertFalse([line for line in said if line.startswith("MISMATCH")], said)

    def test_a_box_over_an_empty_list_is_ok_with_a_note(self):
        root, im = make(im=screen_image(()))
        code, said = check(root, im)
        self.assertEqual(code, 0, said)
        line = [l for l in said if l.startswith("OK-empty second_result")][0]
        self.assertIn("no second row on screen", line)
        self.assertIn("the pitch is only used when one is", line)

    def test_the_first_row_is_still_refused_when_it_is_empty(self):
        root, im = make(im=screen_image(()))
        code, said = check(root, im, names=("first_result",))
        self.assertEqual(code, 1, said)
        self.assertTrue([l for l in said if l.startswith("MISMATCH first_result")], said)

    def test_a_box_on_top_of_the_search_field_is_refused(self):
        root, im = make(raw_box=(50, 0, 220, 40))        # above first_result, where the search field is
        code, said = check(root, im)
        self.assertEqual(code, 1, said)
        self.assertTrue([l for l in said if "second_result_not_below_first_result" in l], said)

    def test_a_box_outside_the_screen_is_refused(self):
        root, im = make(raw_box=(50, 260, 220, 320))
        code, said = check(root, im)
        self.assertEqual(code, 1, said)
        self.assertTrue([l for l in said if "box_out_of_screen" in l], said)

    def test_a_box_far_below_the_first_row_is_refused(self):
        tall = screen_image((NAME_A,), size=(400, 600))
        root, im = make(im=tall, size=(400, 600), second_box=row_box(4))
        code, said = check(root, im)
        self.assertEqual(code, 1, said)
        self.assertTrue([l for l in said if "second_result_pitch_out_of_range" in l], said)

    def test_a_box_holding_one_solid_fill_is_refused(self):
        im = screen_image((NAME_A, NAME_B))
        ImageDraw.Draw(im).rectangle(row_box(1), fill=(20, 20, 20))
        root, _ = make(im=screen_image((NAME_A, NAME_B)))
        code, said = check(root, im)
        self.assertEqual(code, 1, said)
        self.assertTrue([l for l in said if "row_not_rendered:second_result" in l], said)


class TTheTwoPathsAgree(unittest.TestCase):
    def test_add_refuses_a_box_that_is_not_a_row(self):
        im = screen_image((NAME_A, NAME_B))
        ImageDraw.Draw(im).rectangle(row_box(1), fill=(20, 20, 20))
        root, _ = make(im=screen_image((NAME_A, NAME_B)))
        box = row_box(1)
        f = AddFakes(im, [(box[0], box[1]), (box[2], box[3])])
        with self.assertRaises(anchors.AnchorError) as c:
            calibrate.add_control(root, "second_result", say=f.said.append, screen=f.screen(), mouse=f.mouse(),
                                  ask=f.ask, sleep=lambda s: None, seconds=0)
        self.assertEqual(c.exception.why, "second_result_not_a_row")

    def test_add_and_check_read_the_same_verdict(self):
        im = screen_image((NAME_A, NAME_B))
        root, _ = make(im=im)
        data = anchors.load(os.path.join(root, "calibration.json"))
        for box, want in ((row_box(1), "ok"), ((50, 0, 220, 40), "mismatch")):
            state, why = calibrate.second_row_verdict(data, box, im)
            self.assertEqual(state, want, (box, why))

    def test_an_empty_box_is_a_pass_for_the_add_path_too(self):
        empty = screen_image(())
        root, _ = make(im=empty)
        data = anchors.load(os.path.join(root, "calibration.json"))
        self.assertEqual(calibrate.second_row_verdict(data, row_box(1), empty)[0], "empty")


class TNothingElseMoved(unittest.TestCase):
    def test_the_row_box_is_still_never_clicked_and_still_optional(self):
        self.assertEqual(anchors.CONTENT, ("first_result", "second_result"))
        self.assertEqual(anchors.OPTIONAL, ("second_result",))
        self.assertNotIn("second_result", anchors.ITEMS)
        self.assertEqual(set(anchors.REQUIRED) | {"chip", "next_button"}, set(anchors.ITEMS))

    def test_the_shape_bounds_are_the_same_ones_the_row_gate_uses(self):
        im = screen_image((NAME_A, NAME_B))
        ink, span, levels = imagelogic.row_shape(im.crop(row_box(1)))
        self.assertGreaterEqual(ink, imagelogic.ROW_INK_MIN)
        self.assertLessEqual(ink, imagelogic.ROW_INK_MAX)


class TTheBuildIsReview21(unittest.TestCase):
    """Copy 22 moved the exact marker string to tests/test_copy22.py, because the marker names the build. What stays
    here is the property: a marker exists, `version` prints it, and this copy's test file ships."""

    def test_the_build_marker_and_its_test_file(self):
        import fbshare
        self.assertTrue(fbshare.MARKER.startswith("review-"), "the build marker is missing")
        self.assertTrue(os.path.exists(os.path.join(ROOT, "tests", "test_copy21.py")))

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
