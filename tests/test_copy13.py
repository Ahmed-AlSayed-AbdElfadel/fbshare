"""Copy 13: the first group row is verified without its pixels (req 148, 152).

The row shows the group's own name and avatar, so the calibrated signature of `first_result` can only ever match the
one group that was on screen at calibration time. Every other group refused with `anchor_mismatch` before the click,
which is a GroupStop, and three of them end the session. Copy 13 checks the row's structure instead (a rendered row
is in the calibrated box) and leaves the row's identity to the two vision reads that were already there. The
refusals stay: no row, a list that has not rendered, or a row that is not the planned group all stop the group
before anything is clicked.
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
from fbshare.store import Store

ROW_BOX = (50, 50, 150, 100)
STATIC_BOX = (200, 50, 300, 100)
FLAT = "__flat__"
SPINNER = "__spinner__"        # a loading state: ink and column structure, no name to read
CLIPPED = "__clipped__"        # a row cut off by the edge of the list: only its bottom sliver is in the box
LABEL = "__label__"            # something else in the box: a message, not a row
SPARSE = "__sparse__"          # a short group name in a wide row: ink 0.036, span 0.24, the laptop measured 0.037 / 0.23
NAME_A = "شنطة تجريبية"
NAME_B = "شنطة تانية"
POST_MYBAG = "https://www.facebook.com/mybag/posts/1234567890"
POST_KHATWA = "https://www.facebook.com/khatwa/posts/1234567891"


def shot(row_key, static_key="cal"):
    """One screen: the group row inside ROW_BOX drawn from `row_key`, everything else from `static_key`.
    Two different row keys never share pixels, which is the whole point: a real row is a different group each time."""
    im = Image.new("RGB", (400, 300), (205, 205, 205))
    d = ImageDraw.Draw(im)
    if static_key == "cal":
        d.rectangle((205, 55, 295, 95), fill=(30, 90, 200))
        for x in range(210, 290, 12):
            d.rectangle((x, 60, x + 5, 90), fill=(255, 255, 255))
    else:
        d.rectangle((205, 55, 295, 95), fill=(200, 30, 30))
        d.ellipse((215, 60, 265, 90), fill=(10, 10, 10))
    if row_key == FLAT:
        d.rectangle(ROW_BOX, fill=(40, 40, 40))
    elif row_key == SPINNER:
        d.rectangle((60, 60, 90, 90), outline=(120, 120, 120), width=4)          # the spinner
        for x in range(95, 145, 14):                                             # the placeholder row behind it
            d.rectangle((x, 64, x + 8, 88), fill=(170, 170, 170))
    elif row_key == CLIPPED:
        d.rectangle((55, 88, 85, 98), fill=(40, 70, 160))                        # only the bottom sliver of a row
        d.rectangle((92, 89, 145, 97), fill=(25, 25, 25))
    elif row_key == SPARSE:
        d.rectangle((55, 60, 66, 71), fill=(60, 60, 60))                         # a small avatar
        d.rectangle((74, 64, 85, 66), fill=(25, 25, 25))                         # a short name, the rest of the row empty
    elif row_key == LABEL:
        d.rectangle((55, 60, 145, 90), fill=(120, 120, 120))                     # a message block
        for x in range(62, 138, 16):
            d.rectangle((x, 68, x + 10, 82), fill=(255, 255, 255))
    elif row_key:
        rng = random.Random(row_key)                                                 # a photo-like avatar per group
        for gx in range(55, 85, 6):
            for gy in range(55, 95, 8):
                v = rng.randrange(30, 230)
                d.rectangle((gx, gy, gx + 5, gy + 7), fill=(v, v, v))
        seed = sum(ord(c) for c in row_key) or 1
        x = 92
        while x < 145:
            w = 4 + (seed * (x - 91)) % 9
            d.rectangle((x, 62, min(x + w, 145), 74), fill=(25, 25, 25))         # the name
            d.rectangle((x, 80, min(x + w - 1, 145), 88), fill=(90, 90, 90))     # the line under it
            x += w + 3
    return im


def build_cfg():
    cfg = dict(appsettings.DEFAULTS)
    cfg["captions"] = {"mybag": "hello", "khatwa": "hello"}
    cfg["post_urls"] = {"mybag": POST_MYBAG, "khatwa": POST_KHATWA}
    return cfg


def calibration(root):
    cal = anchors.empty({"w": 400, "h": 300})
    im = shot("the group it was calibrated on")
    for n in anchors.ITEMS:
        anchors.record(cal, n, ROW_BOX if n == "first_result" else STATIC_BOX, im)
    anchors.save(os.path.join(root, "calibration.json"), cal)
    return cal


class Screen:
    """A screen that shows whatever the search field was last given, like the real one: type a name, the row shows it.
    `rows` lets a test make the row show something other than what was typed."""

    def __init__(self, state):
        self.state = state
        self.grabs = 0

    def grab(self):
        self.grabs += 1
        return shot(self.state["display"], self.state["static"])

    def window_rect(self, t=None):
        return None


def build(rows=None, display="", reads=None):
    """`rows` maps the typed name to what the row then shows; `reads` maps what it shows to what the model reads
    off it, so a test can pin a screen the shape gate accepts and the two reads refuse."""
    root = tempfile.mkdtemp()
    calibration(root)
    state = {"typed": "", "display": display, "static": "cal", "rows": dict(rows or {}), "reads": dict(reads or {})}
    clicks, asks, sleeps, crops, snaps, all_snaps = [], [], [], [], [], []

    class M:
        def click_box(self, box, rng, sleep):
            clicks.append(tuple(box))
            return (box[0] + 1, box[1] + 1)

        def in_corner(self):
            return False

        def type_text(self, text):
            state["typed"] = text
            state["display"] = state["rows"].get(text, text)

    class B:
        def open_url(self, url):
            return url

    def fake(model, snap, anchor, target, timeout):
        asks.append(target)
        all_snaps.append((target, snap.size))
        if "row of the group list" in target or "chip" in target:
            crops.append(anchor.size)
            snaps.append(snap.size)
            read = state["reads"].get(state["display"], state["display"])
            return json.dumps({"element": read, "x": 60, "y": 70, "confidence": 0.9, "match": True})
        return json.dumps({"element": "reel", "x": 250, "y": 75, "confidence": 0.9, "match": True})

    screen = Screen(state)
    cfg = build_cfg()
    dr = D.Driver(root, cfg, "dry", vision=Vision(fake, cfg), screen=screen, mouse=M(), browser=B(),
                  run_id="t", sleep=lambda s: sleeps.append(s))
    dr.snaps, dr.crops, dr.all_snaps = snaps, crops, all_snaps   # what each read handed to the model (copy 15)
    return dr, state, screen, clicks, asks, root


def build_with_crops(rows=None, reads=None):
    dr, state, screen, clicks, asks, root = build(rows=rows, reads=reads)
    return dr, state, screen, clicks, asks, root


def group(gid, page, name):
    return {"group_id": gid, "name": name, "page": page, "url": "https://www.facebook.com/groups/" + gid}


class TRowShape(unittest.TestCase):
    def test_a_rendered_row_holds_ink(self):
        ink, span, levels = imagelogic.row_shape(shot(NAME_A).crop(ROW_BOX))
        self.assertGreaterEqual(ink, imagelogic.ROW_INK_MIN)
        self.assertLessEqual(ink, imagelogic.ROW_INK_MAX)

    def test_two_names_are_both_accepted_although_their_pixels_differ(self):
        a, b = shot(NAME_A).crop(ROW_BOX), shot(NAME_B).crop(ROW_BOX)
        self.assertNotEqual(a.tobytes(), b.tobytes(), "the two rows look the same: the test proves nothing")
        for im in (a, b):
            ink, _span, _levels = imagelogic.row_shape(im)
            self.assertGreaterEqual(ink, imagelogic.ROW_INK_MIN)
            self.assertLessEqual(ink, imagelogic.ROW_INK_MAX)

    def test_a_sparse_row_is_as_sparse_as_the_laptop_measured(self):
        ink, span, levels = imagelogic.row_shape(shot(SPARSE).crop(ROW_BOX))
        self.assertLess(ink, 0.05)
        self.assertLess(span, 0.30)
        self.assertGreaterEqual(ink, imagelogic.ROW_INK_MIN * 4)       # a real row, well clear of the floor

    def test_an_empty_area_and_one_flat_block_are_not_rows(self):
        for im in (shot("").crop(ROW_BOX), shot(FLAT).crop(ROW_BOX)):
            ink, span, levels = imagelogic.row_shape(im)
            self.assertFalse(imagelogic.ROW_INK_MIN <= ink <= imagelogic.ROW_INK_MAX, (ink, span, levels))

    def test_only_the_group_row_is_a_content_control(self):
        # Copy 22 (Rio's condition): the optional row-pitch box is a group row too, so it is checked by shape as well
        # and no pixel signature is used for it anywhere.
        self.assertEqual(anchors.CONTENT, ("first_result", "second_result"))
        for n in ("share_button", "share_dialog", "search_field", "chip", "next_button", "caption_box", "post_button"):
            self.assertNotIn(n, anchors.CONTENT, n)


class TTwoGroupNamesInOneSession(unittest.TestCase):
    """Rio's missing test: one session, two different group names, the first row verified for both."""

    def test_the_row_is_verified_and_clicked_for_both_groups(self):
        dr, state, screen, clicks, asks, root = build()
        store = Store()
        store.import_rows("mybag", [{"group_id": "1000001", "name": NAME_A,
                                     "url": "https://www.facebook.com/groups/1000001"}], ("mybag",))
        store.import_rows("khatwa", [{"group_id": "1000002", "name": NAME_B,
                                      "url": "https://www.facebook.com/groups/1000002"}], ("khatwa",))
        groups = [group("1000001", "mybag", NAME_A), group("1000002", "khatwa", NAME_B)]
        summary = machine.run_session(dr, store, groups, "dry", "r13")
        self.assertEqual(summary["ok"], 2, summary)
        reads = [e for e in dr.events if e["step"] == "row_check"]
        self.assertEqual([e["read_a"] for e in reads], [NAME_A, NAME_B], "the row was not read for each group")
        self.assertEqual(len([c for c in clicks if c == ROW_BOX]), 2, "the row was not clicked for both groups")

    def test_the_calibrated_pixels_would_have_refused_both_groups(self):
        root = tempfile.mkdtemp()
        cal = calibration(root)
        for name in (NAME_A, NAME_B):
            with self.assertRaises(anchors.AnchorError) as c:
                anchors.verify(cal, "first_result", shot(name))
            self.assertTrue(c.exception.why.startswith("anchor_mismatch"), c.exception.why)
        anchors.verify_shape(cal, "first_result", shot(NAME_A))     # the same screens pass the shape check

    def test_a_calibration_made_on_another_group_still_runs(self):
        dr, state, screen, clicks, asks, root = build()
        machine.run_group(dr, group("1000001", "mybag", NAME_A), "dry")
        self.assertIn(ROW_BOX, clicks, "the row was not clicked")

    def test_a_strict_control_still_refuses_when_its_own_screen_changes(self):
        dr, state, screen, clicks, asks, root = build()
        state["static"] = "other"
        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(dr, group("1000001", "mybag", NAME_A), "dry")
        self.assertEqual(c.exception.why, "anchor_mismatch")
        self.assertEqual(clicks, [], "something was clicked on a screen that did not match")


class TRowRefusals(unittest.TestCase):
    def test_no_row_refuses_before_any_vision_call(self):
        dr, state, screen, clicks, asks, root = build(rows={NAME_A: ""})
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(group("1000001", "mybag", NAME_A))
        self.assertEqual(c.exception.why, "row_not_rendered")
        self.assertEqual(clicks, [])
        self.assertFalse([a for a in asks if "row of the group list" in a], "a row read ran on an empty list")

    def test_one_flat_block_is_not_a_rendered_row(self):
        dr, state, screen, clicks, asks, root = build(rows={NAME_A: FLAT})
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(group("1000001", "mybag", NAME_A))
        self.assertEqual(c.exception.why, "row_not_rendered")
        self.assertEqual(clicks, [])

    def test_a_row_of_another_group_refuses_and_clicks_nothing(self):
        dr, state, screen, clicks, asks, root = build(rows={NAME_A: NAME_B})
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(group("1000001", "mybag", NAME_A))
        self.assertEqual(c.exception.why, "target_mismatch")
        self.assertEqual(clicks, [])

    def test_the_machine_stops_the_group_on_the_first_missing_row(self):
        calls = []

        class Env:
            def wait_loaded(self, step=""):
                return True

            def do(self, step, group):
                calls.append(step)
                if step == "select_group":
                    raise guards.Refuse("row_not_rendered")
                return {}

            def log(self, *a, **k):
                return None

            def checkpoint(self, st):
                return None

            def sleep(self, s):
                return None

        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(Env(), group("1000001", "mybag", NAME_A), "dry")
        self.assertEqual(c.exception.why, "row_not_rendered")
        self.assertEqual(calls.count("select_group"), 1, "the row refusal was retried instead of stopping the group")


class TCalibrateCheckIsTheSameForAnySearchTerm(unittest.TestCase):
    def setup(self, displays):
        root = tempfile.mkdtemp()
        calibration(root)
        state = {"i": 0}

        class S:
            def grab(self):
                d = displays[min(state["i"], len(displays) - 1)]
                return shot(d)

            def window_rect(self, t=None):
                return None

        def ask(_p=""):
            state["i"] += 1
            return ""

        return root, S(), ask

    def test_ok_first_result_with_two_different_search_terms(self):
        said = []
        for term in (NAME_A, NAME_B):
            root, screen, ask = self.setup([term, term])
            code = calibrate.verify(root, say=said.append, screen=screen, ask=ask, names=["first_result"])
            self.assertEqual(code, 0, "\n".join(said))
            self.assertIn("OK first_result (row shape; the name is read at run time)", "\n".join(said))
        self.assertEqual([l for l in said if l.startswith("OK first_result")].__len__(), 2)

    def test_an_empty_row_fails_the_check(self):
        said = []
        root, screen, ask = self.setup(["", ""])
        code = calibrate.verify(root, say=said.append, screen=screen, ask=ask, names=["first_result"])
        self.assertEqual(code, 1)
        self.assertIn("MISMATCH first_result row_not_rendered", "\n".join(said))
        self.assertIn("check failed", "\n".join(said))

    def test_a_strict_control_keeps_its_plain_ok_line(self):
        root = tempfile.mkdtemp()
        calibration(root)
        said = []

        class S:
            def grab(self):
                return shot(NAME_A)

            def window_rect(self, t=None):
                return None

        code = calibrate.verify(root, say=said.append, screen=S(), ask=lambda p="": "", names=["share_button"])
        self.assertEqual(code, 0, "\n".join(said))
        self.assertIn("OK share_button", said)
        self.assertNotIn("row shape", "\n".join(said))

    def test_the_prompt_asks_for_any_group_not_the_calibrated_one(self):
        self.assertIn("أي جروب", calibrate.check_prompt_for("first_result"))


class TTheShapeGateFailsClosedOnNumbers(unittest.TestCase):
    """Rio: the gate must fail closed with numeric thresholds, so each threshold is pinned by a case that trips it
    and by nothing else."""

    def gate(self, im, box=None):
        cal = anchors.empty({"w": 400, "h": 300})
        box = tuple(box) if box else (0, 0, im.size[0], im.size[1])
        anchors.record(cal, "first_result", box, im)
        return anchors.verify_shape(cal, "first_result", im)

    def crop(self, draw):
        im = Image.new("RGB", (100, 50), (255, 255, 255))
        draw(ImageDraw.Draw(im))
        return im

    def test_the_numbers_are_the_documented_ones(self):
        self.assertEqual((imagelogic.ROW_INK_MIN, imagelogic.ROW_INK_MAX), (0.005, 0.98))

    def test_below_the_ink_floor_is_refused(self):
        def dots(d):
            for x in range(2):                                                     # two stray pixels: ink 0.0004
                d.point((x, 0), fill=(0, 0, 0))
        im = self.crop(dots)
        ink, span, levels = imagelogic.row_shape(im)
        self.assertLess(ink, imagelogic.ROW_INK_MIN)
        with self.assertRaises(anchors.AnchorError) as c:
            self.gate(im)
        self.assertTrue(c.exception.why.startswith("row_not_rendered"), c.exception.why)

    def test_a_single_short_glyph_clears_the_floor(self):
        im = self.crop(lambda d: d.rectangle((0, 0, 9, 4), fill=(30, 30, 30)))      # ink 0.008, one small glyph
        ink, _span, _levels = imagelogic.row_shape(im)
        self.assertGreaterEqual(ink, imagelogic.ROW_INK_MIN)
        self.assertEqual(self.gate(im), [0, 0, 100, 50])

    def test_one_solid_fill_is_refused(self):
        im = self.crop(lambda d: d.rectangle((0, 0, 99, 49), fill=(30, 30, 30)))    # ink 1.0: a scrim, not a row
        with self.assertRaises(anchors.AnchorError) as c:
            self.gate(im)
        self.assertTrue(c.exception.why.startswith("row_not_rendered"), c.exception.why)

    def test_a_rendered_row_passes(self):
        self.assertEqual(self.gate(shot(NAME_A), ROW_BOX), list(ROW_BOX))


class TASparseRowIsAValidRow(unittest.TestCase):
    """The laptop measured a valid row at ink 0.037 and span 0.23: a short group name in a wide row. The copy 13 gate
    refused it on a 0.35 span floor, so it was name-dependent again. Copy 14 passes it, and the two reads accept it."""

    def test_the_gate_passes_a_sparse_row_and_the_reads_accept_it(self):
        dr, state, screen, clicks, asks, root = build(rows={NAME_A: SPARSE}, reads={SPARSE: NAME_A})
        cal = anchors.load(os.path.join(root, "calibration.json"))
        self.assertEqual(anchors.verify_shape(cal, "first_result", shot(SPARSE)), list(ROW_BOX))
        dr._step_select_group(group("1000001", "mybag", NAME_A))
        self.assertIn(ROW_BOX, clicks, "a valid sparse row was not clicked")
        self.assertTrue([a for a in asks if "row of the group list" in a], "the row was never read")


class TWhatTheShapeGateCannotSee(unittest.TestCase):
    """Three screens that carry ink and column structure, so the gate passes them by design. What stops them is the
    two-read row_guard, and each test pins that exact sequence: gate passes, then the guard refuses, then no click."""

    def sequence(self, shown, read):
        dr, state, screen, clicks, asks, root = build(rows={NAME_A: shown}, reads={shown: read})
        root_path = os.path.join(root, "calibration.json")
        cal = anchors.load(root_path)
        self.assertEqual(anchors.verify_shape(cal, "first_result", shot(shown)), list(ROW_BOX),
                         "the gate refused this screen, so it never reaches the guard: pick a screen with ink")
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(group("1000001", "mybag", NAME_A))
        self.assertEqual(c.exception.why, "target_mismatch" if read else "target_unreadable")
        self.assertEqual(clicks, [], "a row was clicked on a screen that is not the group")
        self.assertTrue([a for a in asks if "row of the group list" in a], "the row was refused without a single read")
        return c.exception.why

    def test_a_loading_spinner_passes_the_gate_and_the_reads_refuse_it(self):
        self.assertEqual(self.sequence(SPINNER, ""), "target_unreadable")

    def test_a_clipped_row_passes_the_gate_and_the_read_refuses_it(self):
        self.assertEqual(self.sequence(CLIPPED, NAME_A[:5]), "target_mismatch")

    def test_a_non_row_element_passes_the_gate_and_the_read_refuses_it(self):
        self.assertEqual(self.sequence(LABEL, "لا توجد نتائج"), "target_mismatch")


class TTheRowQuestionCannotParrotTheQuery(unittest.TestCase):
    def test_the_question_names_no_group_and_excludes_the_search_field(self):
        dr, state, screen, clicks, asks, root = build()
        q = dr.ROW_QUESTION
        self.assertIn("row of the group list", q)     # copy 19: the row that is read is the row passed in, not row 1
        self.assertIn("Do not read the search field", q)
        self.assertNotIn(NAME_A, q)
        self.assertNotIn(NAME_B, q)
        dr._step_select_group(group("1000001", "mybag", NAME_A))
        self.assertEqual([a for a in asks if "row of the group list" in a], [q, q],
                         "the row was read with something but the constant question")
        for a in asks:
            self.assertNotIn(NAME_A, a, "the planned group name reached the vision prompt: the model could parrot it")


if __name__ == "__main__":
    unittest.main()
