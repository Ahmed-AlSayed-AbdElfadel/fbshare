"""Copy 19: the four fixes from Ahmed's copy 18 dry run, each pinned here.

1. A NAME read is a question answered in words, through the text transport, not a control search with the question
   handed in as the target. Ahmed's log: the row read came back as the question text itself, and `ask` accepted it
   because the question was the target it was looking for. An answer that is the question, contains it, or is empty
   is not a read: one retake, then `target_unreadable`.
2. Every visible row is read, not only the first. Facebook ranks other groups first for a long Arabic name, so a
   first-row-only rule could never match. The rows below the first come from the calibrated `second_result` box, which
   measures the row pitch; without it, exactly one row is read and the behaviour is copy 18's.
3. The anchor check gets one more look before it refuses, and a refusal names the control it refused.
4. The Share button lives over playing video, whose overlay hides and wakes on pointer movement: the retry moves the
   pointer to the control and never presses it. The tolerance itself is unchanged, and pinned here.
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
from fbshare import anchors, appsettings, calibrate, driver as D, guards, imagelogic, machine, screens, winmouse
from fbshare.vision import Vision

NAME_A = "شنطة تجريبية"
NAME_B = "شنطة تانية"
NAME_C = "شنطة تالتة"
ROW_X1, ROW_X2 = 50, 220
ROW1_Y, ROW_H, PITCH = 50, 50, 58
STATIC = (240, 50, 330, 100)
Q_ROW = D.Driver.ROW_QUESTION


def row_box(i):
    y = ROW1_Y + i * PITCH
    return (ROW_X1, y, ROW_X2, y + ROW_H)


def draw_row(d, box, name):
    """A row that looks like a group row: an avatar block and a name line, different for every name."""
    seed = sum(ord(c) for c in name) or 1
    rng = random.Random(name)
    for gx in range(box[0] + 5, box[0] + 35, 6):
        for gy in range(box[1] + 5, box[3] - 5, 8):
            v = rng.randrange(30, 230)
            d.rectangle((gx, gy, gx + 5, gy + 7), fill=(v, v, v))
    x = box[0] + 42
    while x < box[2] - 6:
        w = 4 + (seed * (x - 40)) % 9
        d.rectangle((x, box[1] + 12, min(x + w, box[2] - 6), box[1] + 24), fill=(25, 25, 25))
        x += w + 3


def screen_image(visible=(), size=(400, 300)):
    im = Image.new("RGB", size, (205, 205, 205))
    d = ImageDraw.Draw(im)
    d.rectangle((245, 55, 325, 95), fill=(30, 90, 200))
    for x in range(250, 320, 12):
        d.rectangle((x, 60, x + 5, 90), fill=(255, 255, 255))
    for i, name in enumerate(visible):
        if name:
            draw_row(d, row_box(i), name)
    return im


def group(gid="1000001", page="mybag", name=NAME_A):
    return {"group_id": gid, "name": name, "page": page, "url": "https://www.facebook.com/groups/" + gid}


class Harness:
    """A driver on a fake screen whose row list the test controls, with a text-transport vision that answers from the
    pixels it is handed: the answer for a row comes from the row actually drawn in that crop, unless `reads` overrides
    what the model says about that name."""

    def __init__(self, visible=(), reads=None, second=False, images=None, kind="reel", drop=()):
        self.visible = list(visible)
        self.reads = dict(reads or {})
        self.images = list(images or [])
        self.served = 0
        self.kind = kind
        self.root = tempfile.mkdtemp()
        im = screen_image(self.visible)
        cal = anchors.empty({"w": 400, "h": 300})
        for n in anchors.ITEMS:
            if n in drop:
                continue
            anchors.record(cal, n, row_box(0) if n == "first_result" else STATIC, im)
        if second:
            anchors.record(cal, "second_result", row_box(1), im)
        cal["post_kind"] = "reel"
        anchors.save(os.path.join(self.root, "calibration.json"), cal)
        self.cal = cal
        self.clicks, self.hovers, self.typed, self.questions, self.crops = [], [], [], [], []
        self.grabs = 0
        h = self

        class S:
            def grab(self):
                h.grabs += 1
                if h.images:
                    i = min(h.served, len(h.images) - 1)
                    h.served += 1
                    return h.images[i].copy()
                return screen_image(h.visible)

            def window_rect(self, t=None):
                return None

        class M:
            def click_box(self, box, rng, sleep):
                h.clicks.append(tuple(box))
                return (box[0] + 1, box[1] + 1)

            def hover_box(self, box, rng=None, sleep=None):
                h.hovers.append(tuple(box))
                return (box[0], box[1])

            def in_corner(self):
                return False

            def type_text(self, text):
                h.typed.append(text)

        class B:
            def open_url(self, url):
                return url

        def boom(*a, **k):
            raise AssertionError("the control protocol (ask) was used for a name read")

        cfg = dict(appsettings.DEFAULTS)
        cfg["captions"] = {"mybag": "hello"}
        cfg["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890"}
        self.dr = D.Driver(self.root, cfg, "dry", vision=Vision(boom, cfg, text_call=self.transport), screen=S(),
                           mouse=M(), browser=B(), run_id="t", sleep=lambda s: None)

    def transport(self, model, snap, question, timeout):
        """The text transport: a question in, words out. No coordinates, no match flag."""
        self.questions.append(question)
        self.crops.append(snap.size)
        if "kind of post" in question:
            return self.kind
        im = screen_image(self.visible)
        for i, name in enumerate(self.visible):
            if not name:
                continue
            box = row_box(i)
            want = (box[2] - box[0], box[3] - box[1])
            if tuple(snap.size) == want and list(snap.getdata()) == list(im.crop(box).getdata()):
                return self.reads.get(name, name)
        return self.reads.get("__nothing__", "")

    # what the run logged
    def rows(self, step):
        return [e for e in self.dr.events if e["step"] == step]


def build(**kw):
    h = Harness(**kw)
    return h.dr, h


# ---------------------------------------------------------------- fix 1: the name read is a question
class TTheNameReadIsAQuestion(unittest.TestCase):
    def test_the_row_read_goes_through_the_text_transport_as_a_question(self):
        dr, h = build(visible=(NAME_A,))
        dr._step_select_group(group())
        self.assertEqual(h.questions, [Q_ROW, Q_ROW], "the row was not read twice with the question")
        self.assertNotIn(NAME_A, Q_ROW, "the question names the group: the model can parrot it")

    def test_the_read_is_handed_the_row_and_never_the_screen(self):
        dr, h = build(visible=(NAME_A,))
        dr._step_select_group(group())
        box = row_box(0)
        for size in h.crops:
            self.assertEqual(tuple(size), (box[2] - box[0], box[3] - box[1]), "a name read saw more than its row")

    def test_an_answer_that_is_the_question_is_refused_after_one_retake(self):
        dr, h = build(visible=(NAME_A,), reads={NAME_A: Q_ROW})
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(group())
        self.assertEqual(c.exception.why, "target_unreadable")
        self.assertEqual(h.clicks, [], "a row was clicked on an answer that was the question")
        self.assertEqual(len(h.questions), 2, "the unreadable answer did not get exactly one retake")
        self.assertEqual(len([e for e in dr.events if e["step"] == "read_unusable"]), 2)

    def test_an_answer_that_contains_the_question_is_refused(self):
        dr, h = build(visible=(NAME_A,), reads={NAME_A: "I cannot " + Q_ROW.lower()})
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(group())
        self.assertEqual(c.exception.why, "target_unreadable")
        self.assertEqual(h.clicks, [])

    def test_an_empty_answer_is_refused_after_one_retake(self):
        dr, h = build(visible=(NAME_A,), reads={NAME_A: "  "})
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(group())
        self.assertEqual(c.exception.why, "target_unreadable")
        self.assertEqual(len(h.questions), 2)

    def test_a_real_name_answer_is_accepted_and_clicked(self):
        dr, h = build(visible=(NAME_A,))
        self.assertEqual(dr._step_select_group(group()), {})
        self.assertEqual(h.clicks, [row_box(0)])
        row = h.rows("row_check")[0]
        self.assertEqual((row["want"], row["read_a"], row["read_b"]), (NAME_A, NAME_A, NAME_A))

    def test_the_parrot_is_not_reported_as_another_group(self):
        """Copy 18's failure labelled a parroted answer as if the row showed a different group. It is a failed read."""
        dr, h = build(visible=(NAME_A,), reads={NAME_A: Q_ROW})
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(group())
        self.assertNotEqual(c.exception.why, "target_mismatch")


# ---------------------------------------------------------------- fix 2: every visible row
class TEveryVisibleRow(unittest.TestCase):
    def test_the_plan_in_the_second_row_is_clicked(self):
        dr, h = build(visible=(NAME_B, NAME_A), second=True)
        self.assertEqual(dr._step_select_group(group()), {})
        self.assertEqual(h.clicks, [row_box(1)], "the second row is the plan and was not the one clicked")
        clicked = [e for e in h.rows("row_click")][0]
        self.assertEqual(clicked["want"], NAME_A)
        self.assertIn("row 2", clicked["note"])

    def test_the_plan_in_the_third_row_is_clicked(self):
        dr, h = build(visible=(NAME_B, NAME_C, NAME_A), second=True)
        self.assertEqual(dr._step_select_group(group()), {})
        self.assertEqual(h.clicks, [row_box(2)])

    def test_no_visible_row_matching_stops_the_group(self):
        dr, h = build(visible=(NAME_B, NAME_C, NAME_B), second=True)
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(group())
        self.assertEqual(c.exception.why, "target_not_in_list")
        self.assertEqual(h.clicks, [], "a row was clicked although none of them is the plan")

    def test_without_the_optional_box_only_the_first_row_is_read(self):
        dr, h = build(visible=(NAME_B, NAME_A), second=False)
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(group())
        self.assertEqual(c.exception.why, "target_mismatch", "the copy 18 reason moved for a single-row calibration")
        self.assertEqual(len(h.questions), 2, "more than one row was read without a measured pitch")

    def test_the_derived_rows_use_the_measured_pitch(self):
        dr, h = build(visible=(NAME_A, NAME_B, NAME_C), second=True)
        img = screen_image((NAME_A, NAME_B, NAME_C))
        self.assertEqual([tuple(b) for b in dr.row_boxes(dr._calibration(), img)],
                         [row_box(0), row_box(1), row_box(2)])

    def test_the_pitch_never_exceeds_three_rows(self):
        dr, h = build(visible=(NAME_A,), second=True)
        img = Image.new("RGB", (400, 600), (205, 205, 205))
        self.assertLessEqual(len(dr.row_boxes(dr._calibration(), img)), D.Driver.MAX_ROWS)

    def test_the_scan_stops_where_the_list_ends(self):
        dr, h = build(visible=(NAME_B, None, None), second=True)
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(group())
        self.assertEqual(c.exception.why, "target_not_in_list")
        self.assertEqual(len(h.questions), 2, "an empty row below the list was read")

    def test_a_row_that_is_not_the_plan_costs_one_read(self):
        dr, h = build(visible=(NAME_B, NAME_A), second=True)
        dr._step_select_group(group())
        self.assertEqual(len(h.questions), 4, "the vision budget is not one read per row that is not the plan")

    def test_the_clicked_row_is_photographed_and_named_for_the_group(self):
        dr, h = build(visible=(NAME_B, NAME_A), second=True)
        dr._step_select_group(group("1000001"))
        clicked = h.rows("row_click")[0]
        self.assertTrue(clicked.get("shot"), "the clicked row was not photographed")
        self.assertTrue(clicked["shot"].endswith("-1000001-row_click.jpg"), clicked["shot"])
        self.assertTrue(os.path.exists(os.path.join(h.root, clicked["shot"])), clicked["shot"])

    def test_the_row_that_is_not_the_plan_is_logged_with_its_single_read(self):
        dr, h = build(visible=(NAME_B, NAME_C, NAME_A), second=True)
        dr._step_select_group(group())
        first = h.rows("row_check")[0]
        self.assertEqual((first["read_a"], first["read_b"]), (NAME_B, NAME_B))
        self.assertEqual(h.rows("row_read")[0]["read_a"], NAME_C)
        self.assertEqual(h.clicks, [row_box(2)])

    def test_the_pitch_source_is_logged(self):
        dr, h = build(visible=(NAME_A, NAME_B), second=True)
        dr._step_select_group(group())
        self.assertEqual(h.rows("row_pitch")[0]["source"], "second_result")
        dr2, h2 = build(visible=(NAME_A,), second=False)
        dr2._step_select_group(group())
        self.assertEqual(h2.rows("row_pitch")[0]["source"], "not_calibrated")

    def test_target_not_in_list_stops_the_group_at_once(self):
        dr, h = build(visible=(NAME_B, NAME_C), second=True)
        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(dr, group(), "dry")
        self.assertEqual(c.exception.why, "target_not_in_list")
        self.assertEqual(h.rows("row_click"), [], "a row was clicked although none of them is the plan")
        self.assertFalse([c for c in h.clicks if c in (row_box(0), row_box(1), row_box(2))],
                         "the run clicked a group row after the plan was found absent")


# ---------------------------------------------------------------- fix 3: one more look before refusing
class TTheAnchorRetry(unittest.TestCase):
    def changed(self):
        im = screen_image((NAME_A,))
        ImageDraw.Draw(im).rectangle((250, 60, 300, 90), fill=(250, 30, 30))     # the Share button is not where it was
        return im

    def test_an_anchor_that_matches_on_the_retry_is_clicked(self):
        good = screen_image((NAME_A,))
        dr, h = build(visible=(NAME_A,), images=[self.changed(), good])
        dr._click_item("share_button", group())
        self.assertEqual(len(h.clicks), 1, "the control was not clicked after the retry")
        self.assertEqual(len(h.rows("anchor_retry")), 1)
        self.assertEqual(h.rows("anchor_refused"), [])

    def test_an_anchor_that_fails_twice_refuses_and_names_the_control(self):
        dr, h = build(visible=(NAME_A,), images=[self.changed()])
        with self.assertRaises(guards.Refuse) as c:
            dr._click_item("share_button", group())
        self.assertEqual(c.exception.why, "anchor_mismatch", "the reason the machine reads moved")
        refused = h.rows("anchor_refused")
        self.assertEqual(len(refused), 1)
        self.assertEqual(refused[0]["note"], "share_button", "the refusal does not say which control it refused")
        self.assertIn("share_button", refused[0]["why"])
        self.assertTrue(refused[0].get("shot", "").endswith("-1000001-anchor_refused.jpg"), refused[0].get("shot"))
        self.assertTrue(os.path.exists(os.path.join(h.root, refused[0]["shot"])), "the refusing screen was not kept")

    def test_nothing_is_clicked_while_the_anchor_is_uncertain(self):
        dr, h = build(visible=(NAME_A,), images=[self.changed()])
        with self.assertRaises(guards.Refuse):
            dr._click_item("share_button", group())
        self.assertEqual(h.clicks, [], "a click happened on a control that was never verified")

    def test_a_control_that_is_not_calibrated_is_not_retried(self):
        dr, h = build(visible=(NAME_A,), drop=("chip",))
        with self.assertRaises(guards.Refuse) as c:
            dr._click_item("chip", group())
        self.assertEqual(c.exception.why, "item_not_calibrated:chip")
        self.assertEqual(h.rows("anchor_retry"), [], "a missing control was retried as if it had moved")

    def test_a_mismatch_still_stops_the_group_at_once(self):
        dr, h = build(visible=(NAME_A,), images=[self.changed()])
        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(dr, group(), "dry")
        self.assertEqual(c.exception.why, "anchor_mismatch")
        self.assertEqual(h.clicks, [])


# ---------------------------------------------------------------- fix 4: the Share button over playing video
class TTheShareButtonOverVideo(unittest.TestCase):
    def changed(self):
        im = screen_image((NAME_A,))
        ImageDraw.Draw(im).rectangle((250, 60, 300, 90), fill=(250, 30, 30))
        return im

    def test_the_retry_moves_the_pointer_to_the_share_button(self):
        good = screen_image((NAME_A,))
        dr, h = build(visible=(NAME_A,), images=[self.changed(), good])
        dr._click_item("share_button", group())
        self.assertEqual(h.hovers, [tuple(STATIC)], "the pointer was not moved to wake the control's overlay")

    def test_no_other_control_is_hovered(self):
        good = screen_image((NAME_A,))
        dr, h = build(visible=(NAME_A,), images=[self.changed(), good])
        dr._click_item("share_dialog", group())
        self.assertEqual(h.hovers, [])
        self.assertEqual(len(h.clicks), 1)

    def test_the_hover_moves_and_never_presses(self):
        calls = []

        class Fake:
            @staticmethod
            def moveTo(x, y, duration=None):
                calls.append(("move", x, y))

            @staticmethod
            def click(*a, **k):
                calls.append(("click",))

            @staticmethod
            def mouseDown(*a, **k):
                calls.append(("down",))

            @staticmethod
            def mouseUp(*a, **k):
                calls.append(("up",))

        real = sys.modules.get("pyautogui")
        sys.modules["pyautogui"] = Fake
        try:
            winmouse.hover_box((10, 20, 50, 60), random.Random(1), sleep=lambda s: None)
        finally:
            if real is None:
                sys.modules.pop("pyautogui", None)
            else:
                sys.modules["pyautogui"] = real
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(c[0] == "move" for c in calls), calls)
        self.assertLessEqual(calls[0][1], 50)
        self.assertGreaterEqual(calls[0][1], 10)

    def test_the_tolerance_itself_is_unchanged(self):
        a = bytes([10] * 256)
        six = bytearray(a)
        for i in range(6):
            six[i] = 40
        seven = bytearray(a)
        for i in range(7):
            seven[i] = 40
        self.assertTrue(imagelogic.sig_close(a, bytes(six)), "the calibrated tolerance was tightened")
        self.assertFalse(imagelogic.sig_close(a, bytes(seven)), "the calibrated tolerance was loosened")


# ---------------------------------------------------------------- adding one box to an existing calibration
def full_calibration(im=None, size=(400, 300)):
    root = tempfile.mkdtemp()
    im = im if im is not None else screen_image((NAME_A, NAME_B))
    cal = anchors.empty({"w": size[0], "h": size[1]})
    for n in anchors.ITEMS:
        anchors.record(cal, n, row_box(0) if n == "first_result" else STATIC, im)
    cal["post_kind"] = "reel"
    anchors.save(os.path.join(root, "calibration.json"), cal)
    return root, im


class AddFakes:
    """The three things `add_control` touches: a screen, a mouse that reports the two corners, and the Enter."""

    def __init__(self, im, corners=None, answer=""):
        self.im, self.corners, self.answer, self.i, self.said = im, list(corners or []), answer, 0, []

    def screen(self):
        im = self.im

        class S:
            def grab(self):
                return im.copy()

            def window_rect(self, t=None):
                return None

        return S()

    def mouse(self):
        h = self

        class M:
            def pos(self):
                h.i += 1
                return h.corners[0] if h.i % 2 else h.corners[1]

        return M()

    def ask(self, prompt=""):
        return self.answer


class TAddingOneBox(unittest.TestCase):
    def add(self, root, im, corners=None, answer="", name="second_result"):
        f = AddFakes(im, corners, answer)
        return calibrate.add_control(root, name, say=f.said.append, screen=f.screen(), mouse=f.mouse(),
                                     ask=f.ask, sleep=lambda s: None, seconds=0), f

    def test_it_adds_the_one_box_and_leaves_the_other_six_untouched(self):
        root, im = full_calibration()
        path = os.path.join(root, "calibration.json")
        before = json.load(open(path, encoding="utf-8"))["items"]
        box = row_box(1)
        code, f = self.add(root, im, [(box[0], box[1]), (box[2], box[3])])
        self.assertEqual(code, 0)
        after = json.load(open(path, encoding="utf-8"))["items"]
        self.assertEqual(list(after["second_result"]["box"]), list(box))
        for name, item in before.items():
            self.assertEqual(after[name], item, "the add changed " + name)

    def test_the_previous_file_is_kept_as_a_backup(self):
        root, im = full_calibration()
        path = os.path.join(root, "calibration.json")
        before = open(path, "rb").read()
        box = row_box(1)
        self.add(root, im, [(box[0], box[1]), (box[2], box[3])])
        self.assertEqual(open(path + ".bak", "rb").read(), before, "the add is not undoable")
        self.assertNotIn("second_result", json.loads(before)["items"])

    def test_skipping_changes_nothing(self):
        root, im = full_calibration()
        path = os.path.join(root, "calibration.json")
        before = open(path, "rb").read()
        code, f = self.add(root, im, answer="s")
        self.assertEqual(code, 0)
        self.assertEqual(open(path, "rb").read(), before)
        self.assertFalse(os.path.exists(path + ".bak"))

    def test_only_an_optional_control_can_be_added(self):
        root, im = full_calibration()
        with self.assertRaises(anchors.AnchorError) as c:
            self.add(root, im, name="share_button")
        self.assertEqual(c.exception.why, "not_optional:share_button")

    def test_a_changed_screen_refuses_before_anything_is_written(self):
        root, im = full_calibration()
        path = os.path.join(root, "calibration.json")
        before = open(path, "rb").read()
        other = screen_image((NAME_A, NAME_B), size=(500, 400))
        box = row_box(1)
        with self.assertRaises(anchors.AnchorError) as c:
            self.add(root, other, [(box[0], box[1]), (box[2], box[3])])
        self.assertEqual(c.exception.why, "screen_size_changed")
        self.assertEqual(open(path, "rb").read(), before, "the file changed on a refusal")

    def test_a_box_on_the_first_row_is_refused(self):
        root, im = full_calibration()
        path = os.path.join(root, "calibration.json")
        box = row_box(0)
        with self.assertRaises(anchors.AnchorError) as c:
            self.add(root, im, [(box[0], box[1]), (box[2], box[3])])
        self.assertEqual(c.exception.why, "second_result_not_below_first_result")
        self.assertNotIn("second_result", json.load(open(path, encoding="utf-8"))["items"])

    def test_a_box_too_far_down_is_refused(self):
        tall = screen_image((NAME_A,), size=(400, 600))     # a taller screen, so the box itself is on screen
        root, im = full_calibration(im=tall, size=(400, 600))
        box = row_box(4)
        with self.assertRaises(anchors.AnchorError) as c:
            self.add(root, im, [(box[0], box[1]), (box[2], box[3])])
        self.assertEqual(c.exception.why, "second_result_pitch_out_of_range")

    def test_a_box_in_another_column_is_refused(self):
        root, im = full_calibration()
        box = row_box(1)
        with self.assertRaises(anchors.AnchorError) as c:
            self.add(root, im, [(box[0] + 60, box[1]), (box[2] + 60, box[3])])
        self.assertEqual(c.exception.why, "second_result_not_aligned_with_first_result")

    def test_the_command_routes_to_the_top_up(self):
        import fbshare.main as M
        called = {}
        old_root, old_add = M.root_dir, calibrate.add_control
        M.root_dir = lambda: tempfile.mkdtemp()
        calibrate.add_control = lambda root, name, **k: (called.update(name=name), 0)[1]
        try:
            args = type("A", (), {"check": False, "add": "second_result", "kind": "reel"})()
            code = M.cmd_calibrate(args)
        finally:
            M.root_dir, calibrate.add_control = old_root, old_add
        self.assertEqual((code, called["name"]), (0, "second_result"))

    def test_a_refusal_prints_the_reason_and_returns_one(self):
        import fbshare.main as M
        old_root, old_add = M.root_dir, calibrate.add_control

        def boom(root, name, **k):
            raise anchors.AnchorError("not_optional:" + name)

        said = []
        M.root_dir = lambda: tempfile.mkdtemp()
        calibrate.add_control = boom
        old_say = M.say
        M.say = said.append
        try:
            args = type("A", (), {"check": False, "add": "share_button", "kind": "reel"})()
            code = M.cmd_calibrate(args)
        finally:
            M.root_dir, calibrate.add_control, M.say = old_root, old_add, old_say
        self.assertEqual(code, 1)
        self.assertIn("REFUSED: not_optional:share_button", said)


# ---------------------------------------------------------------- the build itself
class TTheBuildIsReview19(unittest.TestCase):
    """Copy 20 moved the exact marker string to tests/test_copy20.py, because the marker names the build. What stays
    here is the property: a marker exists and this copy's test file ships."""

    def test_the_marker_exists(self):
        import fbshare
        self.assertTrue(fbshare.MARKER.startswith("review-"), "the build marker is missing")
        self.assertTrue(os.path.exists(os.path.join(ROOT, "tests", "test_copy19.py")))

    def test_the_two_questions_have_one_definition(self):
        self.assertEqual(screens.ROW_QUESTION, D.Driver.ROW_QUESTION)
        self.assertEqual(screens.CHIP_QUESTION, D.Driver.CHIP_QUESTION)
        self.assertNotIn("FIRST row", screens.ROW_QUESTION)

    def test_a_row_case_in_the_screen_table_reads_through_the_text_transport(self):
        d = tempfile.mkdtemp()
        case = os.path.join(d, "01_row")
        os.makedirs(case)
        screen_image((NAME_A,)).save(os.path.join(case, "screen.jpg"))
        screen_image((NAME_A,)).save(os.path.join(case, "anchor.jpg"))
        with open(os.path.join(case, "case.json"), "w", encoding="utf-8") as f:
            json.dump({"kind": "row", "row_box": list(row_box(0)), "planned_name": NAME_A, "expect": "pass"}, f)
        asked = []

        def text(snap, question):
            asked.append(question)
            return NAME_A

        def ask(*a, **k):
            raise AssertionError("a row case went through the control protocol")

        rec = screens.run(d, ask, min_cases=1, ask_text=text)
        self.assertTrue(rec["rows"][0]["pass"], rec["rows"][0])
        self.assertEqual(asked, [screens.ROW_QUESTION, screens.ROW_QUESTION])

    def test_the_optional_row_box_is_offered_and_not_required(self):
        self.assertIn("second_result", anchors.OPTIONAL)
        self.assertIn("second_result", anchors.CONTENT)      # copy 22: checked by shape, never by pixels
        self.assertNotIn("second_result", anchors.ITEMS)


if __name__ == "__main__":
    unittest.main()
