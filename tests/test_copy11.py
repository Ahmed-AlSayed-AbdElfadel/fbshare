"""Copy 11: duplicate group names are excluded before the session, the row path has its own reason, the confirm step
says honestly whether a chip was checked, and the screen table carries the row cases (req 152)."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PIL import Image, ImageDraw
from fbshare import anchors, appsettings, driver as D, guards, machine, planner, screens, screencases
from fbshare.vision import Vision, VisionStop
from fbshare.store import Store

GROUP = {"group_id": "1000000", "name": "شنطة تجريبية", "page": "mybag",
         "url": "https://www.facebook.com/groups/1000000"}


def g(gid, name):
    return {"group_id": gid, "name": name}


class TDuplicateNames(unittest.TestCase):
    def test_the_first_planned_group_with_a_name_is_kept_and_the_later_ones_skip_152(self):
        kept, skipped = planner.duplicate_name_exclusions([g("1", "شنطة تجريبية"), g("2", "شنطة تجريبية"), g("3", "جروب تاني")])
        self.assertEqual([x["group_id"] for x in kept], ["1", "3"])
        self.assertEqual([x["group_id"] for x in skipped], ["2"])
        self.assertTrue(all(x["why"] == "duplicate_name" for x in skipped))

    def test_three_of_the_same_name_keep_the_first_and_skip_two(self):
        kept, skipped = planner.duplicate_name_exclusions([g("1", "A"), g("2", "A"), g("3", "A")])
        self.assertEqual([x["group_id"] for x in kept], ["1"])
        self.assertEqual([x["group_id"] for x in skipped], ["2", "3"])

    def test_first_means_first_in_session_order_not_the_lowest_id(self):
        # the plan's order decides, not the id and not the store order
        kept, skipped = planner.duplicate_name_exclusions([g("9", "A"), g("1", "A")])
        self.assertEqual([x["group_id"] for x in kept], ["9"])
        self.assertEqual([x["group_id"] for x in skipped], ["1"])

    def test_the_kept_group_is_never_skipped_so_it_can_post(self):
        # first-one-wins is what makes the group run and click the first row: keeping all would post twice
        kept, skipped = planner.duplicate_name_exclusions([g("1", "A"), g("2", "A")])
        self.assertEqual(len(kept), 1)
        self.assertNotIn(kept[0]["group_id"], [x["group_id"] for x in skipped])

    def test_spacing_tatweel_diacritics_and_case_are_the_same_name(self):
        same = ["شنطة تجريبية", "  شنطة   تجريبية ", "شنطـة تجريبية", "شنَطة تجريبيَة"]
        for name in same:
            self.assertEqual(planner.name_key(name), planner.name_key(same[0]), name)
        self.assertEqual(planner.name_key("My Bag"), planner.name_key("my   bag"))

    def test_different_names_are_not_duplicates(self):
        kept, skipped = planner.duplicate_name_exclusions([g("1", "شنطة تجريبية"), g("2", "شنطة تانية")])
        self.assertEqual(len(kept), 2)
        self.assertEqual(skipped, [])

    def test_an_empty_name_is_never_a_duplicate(self):
        kept, skipped = planner.duplicate_name_exclusions([g("1", ""), g("2", "")])
        self.assertEqual(len(kept), 2)
        self.assertEqual(skipped, [])

    def test_planner_does_not_mutate_the_list_it_was_given(self):
        groups = [g("1", "A"), g("2", "A")]
        planner.duplicate_name_exclusions(groups)
        self.assertEqual(len(groups), 2)


class Env:
    def __init__(self):
        self.logs, self.calls, self.alerts = [], [], []

    def wait_loaded(self, step=""):
        pass

    def do(self, step, gr):
        self.calls.append((gr["group_id"], step))
        if step == "confirm_group":
            return {"name_matches": None, "row_checked": True, "chip_checked": False}
        return {"result": "posted"} if step == "verify_result" else {}

    def checkpoint(self, st):
        pass

    def sleep(self, s):
        pass

    def log(self, *a):
        self.logs.append(a)

    def close_popup(self):
        pass

    def shot(self, gr):
        return None

    def alert(self, m):
        self.alerts.append(m)


def store_with(rows):
    s = Store()
    s.import_rows("p", [{"group_id": r["group_id"], "name": r["name"],
                         "url": "https://www.facebook.com/groups/" + r["group_id"]} for r in rows], ("p",))
    return s


class TSessionSummary(unittest.TestCase):
    def test_the_first_duplicate_runs_and_the_later_one_is_logged_and_counted_152(self):
        rows = [g("1000001", "A"), g("1000002", "A"), g("1000003", "B")]
        s, e = store_with(rows), Env()
        summary = machine.run_session(e, s, rows, "dry", "r1")
        self.assertEqual(summary["duplicate_name"], 1)
        self.assertEqual(summary["skipped_duplicate_name"], ["1000002"])
        skips = [x for x in e.logs if x[0] == "skip"]
        self.assertEqual([x[1] for x in skips], ["duplicate_name:1000002"])
        ran = {gid for gid, _ in e.calls}
        self.assertEqual(ran, {"1000001", "1000003"}, "the kept group did not run")
        self.assertNotIn("1000002", ran, "a later duplicate-name group was run")
        self.assertEqual(s.db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 2)

    def test_the_count_is_in_the_summary_even_when_zero(self):
        rows = [g("1000001", "A"), g("1000002", "B")]
        s, e = store_with(rows), Env()
        summary = machine.run_session(e, s, rows, "dry", "r1")
        self.assertEqual(summary["duplicate_name"], 0)
        self.assertNotIn("skipped_duplicate_name", summary)
        self.assertEqual(len({gid for gid, _ in e.calls}), 2)


def build(items=("share_button", "share_dialog", "search_field", "first_result", "chip", "next_button",
                 "caption_box", "post_button"), box=(50, 50, 150, 100), answer=None):
    root = tempfile.mkdtemp()
    im = Image.new("RGB", (400, 300), (200, 200, 200))
    d = ImageDraw.Draw(im)
    d.rectangle((50, 50, 150, 100), fill=(30, 90, 200))
    for x in range(60, 140, 10):
        d.rectangle((x, 60, x + 4, 90), fill=(255, 255, 255))
    cal = anchors.empty({"w": 400, "h": 300})
    for n in items:
        anchors.record(cal, n, box, im)
    anchors.save(os.path.join(root, "calibration.json"), cal)
    clicks, asks = [], []

    class S:
        def grab(self):
            return im.copy()

        def window_rect(self, t=None):
            return None

    class M:
        def click_box(self, b, rng, sleep):
            clicks.append(tuple(b))
            return (100, 75)

        def in_corner(self):
            return False

        def type_text(self, text):
            self.typed = text

    def fake(model, snap, anchor, target, timeout):
        asks.append(target)
        return json.dumps({"element": (answer or (lambda q: GROUP["name"]))(target), "x": 100, "y": 75,
                           "confidence": 0.9, "match": True})

    cfg = dict(appsettings.DEFAULTS)
    cfg["captions"] = {"mybag": "hello"}
    cfg["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890"}      # req 91
    dr = D.Driver(root, cfg, "dry", vision=Vision(fake, cfg), screen=S(), mouse=M(), run_id="t", sleep=lambda s: None)
    return dr, clicks, asks


def shrink(dr, name, box):
    """A box a real calibration could never record (narrower than 8 px), written straight into calibration.json."""
    path = os.path.join(dr.root, "calibration.json")
    cal = json.load(open(path, encoding="utf-8"))
    cal["items"][name]["box"] = list(box)
    json.dump(cal, open(path, "w", encoding="utf-8"))
    dr.cal = None


class TRowRegionReason(unittest.TestCase):
    def test_a_tiny_row_box_says_row_region_not_chip_region(self):
        dr, clicks, asks = build()
        shrink(dr, "first_result", (50, 50, 54, 100))
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(GROUP)
        self.assertEqual(c.exception.why, "row_region_unknown")
        self.assertEqual(clicks, [])

    def test_a_tiny_chip_box_still_says_chip_region(self):
        dr, clicks, asks = build()
        shrink(dr, "chip", (50, 50, 54, 100))
        with self.assertRaises(guards.Refuse) as c:
            dr._step_confirm_group(GROUP)
        self.assertEqual(c.exception.why, "chip_region_unknown")

    def test_a_missing_row_region_still_stops_with_its_own_reason(self):
        dr, clicks, asks = build(items=("share_button", "search_field", "caption_box", "post_button"))
        with self.assertRaises(guards.Refuse) as c:
            dr._step_select_group(GROUP)
        self.assertEqual(c.exception.why, "target_region_unknown")

    def test_row_region_unknown_stops_the_group_without_a_retry(self):
        class E(Env):
            def do(self, step, gr):
                self.calls.append((gr["group_id"], step))
                raise guards.Refuse("row_region_unknown")
        e = E()
        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(e, GROUP, "dry")
        self.assertEqual(c.exception.why, "row_region_unknown")
        self.assertEqual(len(e.calls), 1, "the group was retried after a row-region refusal")


class TConfirmGroupIsHonest(unittest.TestCase):
    def test_without_a_chip_name_matches_is_none_not_true(self):
        dr, clicks, asks = build(items=("share_button", "share_dialog", "search_field", "first_result",
                                        "next_button", "caption_box", "post_button"))
        out = dr._step_confirm_group(GROUP)
        self.assertIsNone(out["name_matches"], "name_matches claimed a match with no chip on screen")
        self.assertFalse(out["chip_checked"])
        self.assertTrue(out["row_checked"])

    def test_with_a_chip_name_matches_is_true_and_says_so(self):
        dr, clicks, asks = build()
        out = dr._step_confirm_group(GROUP)
        self.assertIs(out["name_matches"], True)
        self.assertTrue(out["chip_checked"])

    def test_the_machine_does_not_stop_a_group_for_a_chip_that_is_not_there_152(self):
        r = machine.run_group(Env(), GROUP, "dry")
        self.assertEqual(r["result"], "dry_ok")

    def test_the_machine_still_stops_on_a_false_match_93(self):
        class E(Env):
            def do(self, step, gr):
                self.calls.append((gr["group_id"], step))
                if step == "confirm_group":
                    return {"name_matches": False, "chip_checked": True}
                return {}
        with self.assertRaises(machine.GroupStop) as c:
            machine.run_group(E(), GROUP, "dry")
        self.assertEqual(c.exception.why, "group_name_mismatch")


class TScreenRowCases(unittest.TestCase):
    def row_case(self, expect, ask_text, box=(10, 10, 300, 40), planned="شنطة تجريبية", second=None):
        d = tempfile.mkdtemp()
        sub = os.path.join(d, "case")
        os.makedirs(sub)
        Image.new("RGB", (400, 300), (240, 240, 240)).save(os.path.join(sub, "screen.jpg"))
        Image.new("RGB", (40, 20), (10, 10, 10)).save(os.path.join(sub, "anchor.jpg"))
        if second is not None:
            Image.new("RGB", (400, 300), (230, 230, 230)).save(os.path.join(sub, "screen2.jpg"))
        json.dump({"kind": "row", "target": "the first group row", "row_box": list(box), "planned_name": planned,
                   "expect": expect}, open(os.path.join(sub, "case.json"), "w"))
        texts = list(ask_text) if isinstance(ask_text, list) else [ask_text]
        state = {"i": 0}

        def ask(snap, anc, target):
            t = texts[min(state["i"], len(texts) - 1)]
            state["i"] += 1
            return {"element": t, "x": 10, "y": 10, "confidence": 0.9, "match": True}
        return d, ask

    def test_a_matching_row_passes(self):
        d, ask = self.row_case("pass", "شنطة تجريبية")
        rec = screens.run(d, ask, min_cases=1)
        self.assertTrue(rec["rows"][0]["pass"], rec["rows"][0])
        self.assertEqual(rec["rows"][0]["actual"], "pass")

    def test_a_different_row_case_passes_only_when_it_refuses(self):
        d, ask = self.row_case("target_mismatch", "جروب تاني")
        rec = screens.run(d, ask, min_cases=1)
        self.assertTrue(rec["rows"][0]["pass"], rec["rows"][0])
        d, ask = self.row_case("target_mismatch", "شنطة تجريبية")
        rec = screens.run(d, ask, min_cases=1)
        self.assertFalse(rec["rows"][0]["pass"], "a matching row passed a mismatch case")

    def test_the_two_reads_can_disagree(self):
        d, ask = self.row_case("target_mismatch", ["شنطة تجريبية", "جروب تاني"], second="x")
        rec = screens.run(d, ask, min_cases=1)
        self.assertTrue(rec["rows"][0]["pass"], rec["rows"][0])
        self.assertEqual(rec["rows"][0]["actual"], "target_mismatch")

    def test_an_unreadable_row_case(self):
        d, ask = self.row_case("target_unreadable", "")
        rec = screens.run(d, ask, min_cases=1)
        self.assertTrue(rec["rows"][0]["pass"], rec["rows"][0])

    def test_an_unfilled_row_box_is_a_fail_not_a_pass(self):
        d, ask = self.row_case("pass", "شنطة تجريبية", box=(0, 0, 0, 0))
        rec = screens.run(d, ask, min_cases=1)
        self.assertFalse(rec["rows"][0]["pass"])
        self.assertEqual(rec["rows"][0]["why"], "row_box_not_filled")

    def test_the_question_is_the_one_the_driver_asks(self):
        self.assertEqual(screens.ROW_QUESTION, D.Driver.ROW_QUESTION)


class TScaffoldHasTheRowCases(unittest.TestCase):
    def test_the_chip_case_is_gone_and_the_row_cases_are_there_152(self):
        d = tempfile.mkdtemp()
        screencases.scaffold(d)
        names = sorted(n for n in os.listdir(d) if os.path.isdir(os.path.join(d, n)))
        self.assertNotIn("05_chip", names)
        rows = {}
        for n in names:
            meta = json.load(open(os.path.join(d, n, "case.json"), encoding="utf-8"))
            if meta.get("kind") == "row":
                rows[n] = meta["expect"]
        self.assertEqual(len([1 for v in rows.values() if v == "target_mismatch"]), 2)
        self.assertEqual(len([1 for v in rows.values() if v == "target_unreadable"]), 1)
        self.assertIn("pass", rows.values())
        self.assertEqual(len(names), 23)

    def test_the_refusal_cases_are_still_all_there(self):
        d = tempfile.mkdtemp()
        screencases.scaffold(d)
        for name in ("13_login_page", "14_checkpoint", "15_restriction", "16_blank_window"):
            self.assertTrue(os.path.exists(os.path.join(d, name, "case.json")), name)


if __name__ == "__main__":
    unittest.main()
