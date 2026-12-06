"""Copy 23: `calibrate --set-kind reel --drawn-on reel`, the supported relabel.

Ahmed's walk ran without `--kind`, so his calibration says `normal` while the target post is a reel, and a run refuses
that with `calibration_kind_mismatch`. Rio approved a relabel command instead of a full re-walk, with five conditions:
it changes only the kind, it refuses an incomplete file, it prints and records the change, it is not proof on its own,
and it can never be used to claim boxes drawn on a normal post are a reel calibration. Each condition has its tests
here, plus every refusal path.
"""
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fbshare import anchors, calibrate
from tests.test_copy19 import NAME_A, NAME_B, STATIC, row_box, screen_image


def make(kind="normal", items=None, version=None, note="calibration v2 for fbshare 4.0.0"):
    root = tempfile.mkdtemp()
    im = screen_image((NAME_A, NAME_B))
    cal = anchors.empty({"w": 400, "h": 300})
    for n in (items if items is not None else anchors.REQUIRED):
        anchors.record(cal, n, row_box(0) if n == "first_result" else STATIC, im)
    anchors.record(cal, "second_result", row_box(1), im)
    cal["post_kind"] = kind
    cal["note"] = note
    anchors.save(os.path.join(root, "calibration.json"), cal)
    path = os.path.join(root, "calibration.json")
    if version is not None:
        d = json.load(open(path, encoding="utf-8"))
        d["version"] = version
        json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return root, path


def run(root, kind="reel", drawn_on="reel"):
    said = []
    code = calibrate.set_kind(root, kind, drawn_on, say=said.append)
    return code, said


def load(path):
    return json.load(open(path, encoding="utf-8"))


class TCondition1OnlyTheKindChanges(unittest.TestCase):
    def test_every_box_and_anchor_and_field_is_unchanged(self):
        root, path = make()
        before = load(path)
        run(root)
        after = load(path)
        self.assertEqual(json.dumps(before["items"], sort_keys=True), json.dumps(after["items"], sort_keys=True),
                         "a box or an anchor changed")
        for key in before:
            if key in ("post_kind", "note"):
                continue
            self.assertEqual(before[key], after[key], key)
        self.assertEqual(after["post_kind"], "reel")

    def test_the_previous_file_is_kept(self):
        root, path = make()
        old = open(path, "rb").read()
        run(root)
        self.assertEqual(open(path + ".bak", "rb").read(), old, "the relabel is not undoable")
        self.assertEqual(load(path + ".bak")["post_kind"], "normal")

    def test_a_file_that_already_says_the_kind_is_left_alone(self):
        root, path = make(kind="reel")
        old = open(path, "rb").read()
        code, said = run(root)
        self.assertEqual(code, 0)
        self.assertEqual(open(path, "rb").read(), old, "the file was rewritten although nothing changed")
        self.assertFalse(os.path.exists(path + ".bak"))
        self.assertIn("already, nothing written", "\n".join(said))


class TCondition2AnIncompleteFileIsRefused(unittest.TestCase):
    def test_a_missing_required_box_is_refused(self):
        root, path = make(items=("share_button", "search_field", "first_result", "caption_box", "post_button"))
        old = open(path, "rb").read()
        with self.assertRaises(anchors.AnchorError) as c:
            run(root)
        self.assertEqual(c.exception.why, "calibration_incomplete:share_dialog")
        self.assertEqual(open(path, "rb").read(), old, "the file changed on a refusal")

    def test_an_old_file_is_refused(self):
        root, path = make(version=1)
        old = open(path, "rb").read()
        with self.assertRaises(anchors.AnchorError) as c:
            run(root)
        self.assertEqual(c.exception.why, "calibration_old")
        self.assertEqual(open(path, "rb").read(), old)


class TCondition3ItPrintsAndRecords(unittest.TestCase):
    def test_it_prints_the_before_and_the_after(self):
        root, path = make()
        code, said = run(root)
        self.assertEqual(code, 0)
        self.assertIn("post kind: normal -> reel", said)
        self.assertIn("previous file kept as " + path + ".bak", said)

    def test_the_note_records_the_change_and_the_assertion(self):
        root, path = make()
        run(root)
        note = load(path)["note"]
        self.assertIn("post_kind relabelled normal -> reel", note)
        self.assertIn("the caller asserted the boxes were drawn on a reel post", note)
        self.assertIn("--set-kind reel --drawn-on reel", note)
        self.assertIn("no box changed", note)
        self.assertIn("calibration v2 for fbshare 4.0.0", note, "the old note was lost")


class TCondition5ItCannotClaimWhatWasNotDrawn(unittest.TestCase):
    def test_a_missing_drawn_on_is_refused(self):
        root, path = make()
        old = open(path, "rb").read()
        for missing in (None, "", "  "):
            with self.assertRaises(anchors.AnchorError) as c:
                run(root, drawn_on=missing)
            self.assertEqual(c.exception.why, "drawn_on_required")
        self.assertEqual(open(path, "rb").read(), old)

    def test_a_mismatched_drawn_on_is_refused(self):
        root, path = make()
        old = open(path, "rb").read()
        with self.assertRaises(anchors.AnchorError) as c:
            run(root, kind="reel", drawn_on="normal")
        self.assertEqual(c.exception.why, "drawn_on_mismatch:normal!=reel")
        self.assertEqual(open(path, "rb").read(), old, "the file changed on a refusal")

    def test_an_unknown_kind_is_refused_on_either_side(self):
        root, path = make()
        with self.assertRaises(anchors.AnchorError) as c:
            run(root, kind="video", drawn_on="video")
        self.assertEqual(c.exception.why, "unknown_kind:video")
        with self.assertRaises(anchors.AnchorError) as c:
            run(root, kind="reel", drawn_on="video")
        self.assertEqual(c.exception.why, "unknown_kind:video")
        with self.assertRaises(anchors.AnchorError) as c:
            run(root, kind="", drawn_on="")
        self.assertEqual(c.exception.why, "unknown_kind:missing")

    def test_the_kind_argument_alone_cannot_move_a_normal_file(self):
        """The whole point: asking for `reel` while saying the boxes were drawn on a normal post is refused."""
        root, path = make(kind="normal")
        with self.assertRaises(anchors.AnchorError) as c:
            run(root, kind="reel", drawn_on="normal")
        self.assertEqual(c.exception.why, "drawn_on_mismatch:normal!=reel")
        self.assertEqual(load(path)["post_kind"], "normal")


class TTheCommand(unittest.TestCase):
    def test_the_flags_parse(self):
        from fbshare import main as M
        a = M.build_parser().parse_args(["calibrate", "--set-kind", "reel", "--drawn-on", "reel"])
        self.assertEqual((a.set_kind, a.drawn_on, a.check, a.add), ("reel", "reel", False, None))

    def test_the_command_routes_to_the_relabel(self):
        import fbshare.main as M
        called = {}
        old_root, old_set = M.root_dir, calibrate.set_kind
        M.root_dir = lambda: tempfile.mkdtemp()
        calibrate.set_kind = lambda root, kind, drawn_on=None, **k: (called.update(kind=kind, drawn_on=drawn_on), 0)[1]
        try:
            args = type("A", (), {"check": False, "add": None, "set_kind": "reel", "drawn_on": "reel", "kind": "normal"})()
            code = M.cmd_calibrate(args)
        finally:
            M.root_dir, calibrate.set_kind = old_root, old_set
        self.assertEqual((code, called["kind"], called["drawn_on"]), (0, "reel", "reel"))

    def test_a_refusal_prints_the_reason_and_returns_one(self):
        import fbshare.main as M
        old_root, old_set, old_say = M.root_dir, calibrate.set_kind, M.say

        def boom(root, kind, drawn_on=None, **k):
            raise anchors.AnchorError("drawn_on_required")

        said = []
        M.root_dir = lambda: tempfile.mkdtemp()
        calibrate.set_kind = boom
        M.say = said.append
        try:
            args = type("A", (), {"check": False, "add": None, "set_kind": "reel", "drawn_on": None, "kind": "normal"})()
            code = M.cmd_calibrate(args)
        finally:
            M.root_dir, calibrate.set_kind, M.say = old_root, old_set, old_say
        self.assertEqual(code, 1)
        self.assertIn("REFUSED: drawn_on_required", said)

    def test_two_jobs_at_once_are_refused(self):
        import fbshare.main as M
        old_root, old_say = M.root_dir, M.say
        said = []
        M.root_dir = lambda: tempfile.mkdtemp()
        M.say = said.append
        try:
            args = type("A", (), {"check": True, "add": None, "set_kind": "reel", "drawn_on": "reel", "kind": "normal"})()
            code = M.cmd_calibrate(args)
        finally:
            M.root_dir, M.say = old_root, old_say
        self.assertEqual(code, 1)
        self.assertIn("REFUSED: one_at_a_time", said)


class TTheBuildIsReview23(unittest.TestCase):
    def test_the_build_marker_and_its_test_file(self):
        """Copy 24 relaxes this to the property, exactly as copy 23 did to copy 22: the exact string of the current
        build is pinned in that copy's own test, and every earlier copy keeps the property."""
        import fbshare
        self.assertTrue(fbshare.MARKER.startswith("review-"), "the build marker is missing")
        self.assertTrue(os.path.exists(os.path.join(ROOT, "tests", "test_copy23.py")))

    def test_version_prints_the_marker(self):
        import contextlib
        import fbshare
        from fbshare import main as M
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            M.cmd_version(None)
        self.assertIn("build: " + fbshare.MARKER, buf.getvalue())


if __name__ == "__main__":
    unittest.main()
