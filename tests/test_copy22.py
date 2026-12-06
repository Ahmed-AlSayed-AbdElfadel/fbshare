"""Copy 22: Rio's four conditions on the row-shape verification.

1. `second_result` is in `anchors.CONTENT`, so no pixel signature is used for it anywhere it is verified, `--check`
   included.
2. An empty box is explicit: the line reads `OK-empty second_result (...)` and the summary counts it on its own,
   `6 OK, 1 OK-empty, 0 MISMATCH, 0 UNSTABLE, 0 NOT_ON_SCREEN (7 calibrated)`.
3. Only near-empty is the exception. A box filled solid or by an overlay, a box off the screen, and any failed geometry
   still fail.
4. The run's use of the box, the pitch rule, the row scan and every guard are exactly copy 19's.
"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PIL import ImageDraw
from fbshare import anchors, calibrate, driver as D, guards, imagelogic
from tests.test_copy19 import AddFakes, Harness, NAME_A, NAME_B, STATIC, group, row_box, screen_image


def make(im=None, size=(400, 300), second_box=None, raw_box=None, with_row=True):
    """A calibration shaped like the laptop's: the six required boxes, the first row, and the optional row box."""
    root = tempfile.mkdtemp()
    im = im if im is not None else screen_image((NAME_A, NAME_B))
    cal = anchors.empty({"w": size[0], "h": size[1]})
    for n in anchors.REQUIRED:
        anchors.record(cal, n, row_box(0) if n == "first_result" else STATIC, im)
    if with_row:
        anchors.record(cal, "second_result", second_box or row_box(1), im)
    if raw_box:
        cal["items"]["second_result"]["box"] = list(raw_box)
    cal["post_kind"] = "reel"
    anchors.save(os.path.join(root, "calibration.json"), cal)
    return root, im


def check(root, im, names=None):
    said = []

    class S:
        def grab(self):
            return im.copy()

        def window_rect(self, t=None):
            return None

    code = calibrate.verify(root, say=said.append, screen=S(), names=names, ask=lambda p="": "",
                            sleep=lambda s: None, stability_gap=0)
    return code, said


def summary(said):
    return [l for l in said if l.startswith("checked on their own screens:")][0]


class TCondition1NoPixelSignature(unittest.TestCase):
    def test_the_row_box_is_in_the_content_set(self):
        self.assertEqual(anchors.CONTENT, ("first_result", "second_result"))
        self.assertIn("second_result", anchors.CONTENT)
        self.assertIn("second_result", anchors.OPTIONAL)
        self.assertNotIn("second_result", anchors.ITEMS)

    def test_no_pixel_signature_is_used_for_the_row_box(self):
        root, im = make()
        real = anchors.verify

        def boom(*a, **k):
            raise AssertionError("a pixel signature was used for second_result")

        anchors.verify = boom
        try:
            code, said = check(root, im, names=("second_result",))
        finally:
            anchors.verify = real
        self.assertEqual(code, 0, said)
        self.assertTrue([l for l in said if l.startswith("OK second_result")], said)


class TCondition2TheEmptyRowIsCounted(unittest.TestCase):
    def test_the_summary_counts_an_empty_row_separately(self):
        root, im = make(im=screen_image((NAME_A,)))          # one result: no second row on screen
        code, said = check(root, im)
        self.assertEqual(code, 0, said)
        self.assertEqual(summary(said),
                         "checked on their own screens: 6 OK, 1 OK-empty, 0 MISMATCH, 0 UNSTABLE, 0 NOT_ON_SCREEN "
                         "(7 calibrated)", said)

    def test_the_empty_line_says_so(self):
        root, im = make(im=screen_image((NAME_A,)))
        code, said = check(root, im)
        line = [l for l in said if "second_result" in l and l.startswith("OK-empty")][0]
        self.assertIn("no second row on screen", line)
        self.assertIn("the pitch is only used when one is", line)
        self.assertFalse([l for l in said if l.startswith("OK second_result")], said)


class TCondition3OnlyNearEmptyIsTheException(unittest.TestCase):
    def test_a_solid_fill_still_fails(self):
        im = screen_image((NAME_A, NAME_B))
        ImageDraw.Draw(im).rectangle(row_box(1), fill=(10, 10, 10))
        root, _ = make(im=screen_image((NAME_A, NAME_B)))
        code, said = check(root, im)
        self.assertEqual(code, 1, said)
        self.assertTrue([l for l in said if l.startswith("MISMATCH second_result row_not_rendered")], said)
        self.assertIn("0 OK-empty, 1 MISMATCH", summary(said))

    def test_a_dark_overlay_still_fails(self):
        im = screen_image((NAME_A, NAME_B))
        d = ImageDraw.Draw(im)
        d.rectangle(row_box(1), fill=(25, 25, 25))               # a scrim over the row: ink above the ceiling
        d.rectangle((70, 115, 74, 119), fill=(255, 255, 255))
        ink, _span, _levels = imagelogic.row_shape(im.crop(row_box(1)))
        self.assertGreater(ink, imagelogic.ROW_INK_MAX, ink)
        root, _ = make(im=screen_image((NAME_A, NAME_B)))
        code, said = check(root, im)
        self.assertEqual(code, 1, said)
        self.assertTrue([l for l in said if l.startswith("MISMATCH second_result row_not_rendered")], said)

    def test_a_box_over_a_white_panel_reads_as_near_empty_not_as_a_failure(self):
        """The accepted edge of the rule: an ink-floor test cannot tell a white panel from nothing, so this reads as
        `OK-empty`. It is safe because the box is a geometry reference and is never clicked; a row read from it finds
        no name, so no click follows."""
        im = screen_image((NAME_A, NAME_B))
        ImageDraw.Draw(im).rectangle(row_box(1), fill=(255, 255, 255))
        root, _ = make(im=screen_image((NAME_A, NAME_B)))
        code, said = check(root, im)
        self.assertEqual(code, 0, said)
        self.assertIn("1 OK-empty, 0 MISMATCH", summary(said))

    def test_a_box_off_the_screen_still_fails(self):
        root, im = make(raw_box=(50, 260, 220, 320))
        code, said = check(root, im)
        self.assertEqual(code, 1, said)
        self.assertTrue([l for l in said if "box_out_of_screen" in l], said)

    def test_a_box_above_the_first_row_still_fails(self):
        root, im = make(raw_box=(50, 0, 220, 40))
        code, said = check(root, im)
        self.assertEqual(code, 1, said)
        self.assertTrue([l for l in said if "second_result_not_below_first_result" in l], said)

    def test_a_box_several_rows_down_still_fails(self):
        tall = screen_image((NAME_A,), size=(400, 600))
        root, im = make(im=tall, size=(400, 600), second_box=row_box(4))
        code, said = check(root, im)
        self.assertEqual(code, 1, said)
        self.assertTrue([l for l in said if "second_result_pitch_out_of_range" in l], said)

    def test_a_box_in_another_column_still_fails(self):
        root, im = make(raw_box=(110, 108, 280, 158))
        code, said = check(root, im)
        self.assertEqual(code, 1, said)
        self.assertTrue([l for l in said if "second_result_not_aligned_with_first_result" in l], said)

    def test_a_faint_row_is_a_row_not_an_empty_box(self):
        im = screen_image((NAME_A,))
        ImageDraw.Draw(im).rectangle((60, 115, 70, 125), fill=(25, 25, 25))       # a few dark pixels only
        ink, _span, _levels = imagelogic.row_shape(im.crop(row_box(1)))
        self.assertGreater(ink, imagelogic.ROW_INK_MIN)
        root, _ = make(im=screen_image((NAME_A,)))
        code, said = check(root, im)
        self.assertEqual(code, 0, said)
        self.assertTrue([l for l in said if l.startswith("OK second_result")], said)
        self.assertIn("0 OK-empty", summary(said))


class TCondition4TheRunIsUntouched(unittest.TestCase):
    def test_the_row_box_is_never_a_click_target(self):
        for step, targets in D.STEP_TARGETS.items():
            self.assertNotIn("second_result", targets, step)

    def test_the_row_scan_still_uses_the_pitch_and_clicks_the_matching_row(self):
        h = Harness(visible=(NAME_B, NAME_A), second=True)
        self.assertEqual(h.dr._step_select_group(group()), {})
        self.assertEqual(h.clicks, [row_box(1)])

    def test_the_pitch_rule_is_unchanged(self):
        root, im = make()
        data = anchors.load(os.path.join(root, "calibration.json"))
        self.assertEqual(calibrate._add_refusal(data, "second_result", list(row_box(0)), im.size),
                         "second_result_not_below_first_result")
        self.assertEqual(D.Driver.MAX_ROWS, 3)

    def test_the_guards_are_unchanged(self):
        with self.assertRaises(guards.Refuse) as c:
            guards.row_guard(NAME_B, NAME_B, NAME_A)
        self.assertEqual(c.exception.why, "target_mismatch")
        with self.assertRaises(guards.Refuse) as c:
            guards.row_guard("", "", NAME_A)
        self.assertEqual(c.exception.why, "target_unreadable")
        a = bytes([10] * 256)
        six = bytearray(a)
        for i in range(6):
            six[i] = 40
        seven = bytearray(a)
        for i in range(7):
            seven[i] = 40
        self.assertTrue(imagelogic.sig_close(a, bytes(six)))
        self.assertFalse(imagelogic.sig_close(a, bytes(seven)))


class TTheTwoPathsStillAgree(unittest.TestCase):
    def add(self, root, im, box):
        f = AddFakes(im, [(box[0], box[1]), (box[2], box[3])])
        return calibrate.add_control(root, "second_result", say=f.said.append, screen=f.screen(), mouse=f.mouse(),
                                     ask=f.ask, sleep=lambda s: None, seconds=0)

    def test_a_good_box_is_accepted_by_both(self):
        root, im = make(with_row=False)
        self.assertEqual(self.add(root, im, row_box(1)), 0)
        data = anchors.load(os.path.join(root, "calibration.json"))
        self.assertEqual(calibrate.second_row_verdict(data, row_box(1), im)[0], "ok")

    def test_a_solid_box_is_refused_by_both(self):
        im = screen_image((NAME_A, NAME_B))
        ImageDraw.Draw(im).rectangle(row_box(1), fill=(10, 10, 10))
        root, _ = make(im=screen_image((NAME_A, NAME_B)), with_row=False)
        with self.assertRaises(anchors.AnchorError) as c:
            self.add(root, im, row_box(1))
        self.assertEqual(c.exception.why, "second_result_not_a_row")
        data = anchors.load(os.path.join(root, "calibration.json"))
        self.assertEqual(calibrate.second_row_verdict(data, row_box(1), im)[0], "mismatch")

    def test_an_empty_box_is_accepted_by_both(self):
        empty = screen_image(())
        root, _ = make(im=empty, with_row=False)
        self.assertEqual(self.add(root, empty, row_box(1)), 0)
        data = anchors.load(os.path.join(root, "calibration.json"))
        self.assertEqual(calibrate.second_row_verdict(data, row_box(1), empty)[0], "empty")


class TTheBuildIsReview22(unittest.TestCase):
    """Copy 23 moved the exact marker string to tests/test_copy23.py, because the marker names the build. What stays
    here is the property: a marker exists, `version` prints it, and this copy's test file ships."""

    def test_the_build_marker_and_its_test_file(self):
        import fbshare
        self.assertTrue(fbshare.MARKER.startswith("review-"), "the build marker is missing")
        self.assertTrue(os.path.exists(os.path.join(ROOT, "tests", "test_copy22.py")))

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
