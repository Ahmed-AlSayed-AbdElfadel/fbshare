"""Copy 15: attributable evidence per group, and a name read that cannot see the search field.

Two changes here, both found by Rio on copy 14:
- the row that is about to be clicked is photographed per group before the click, the composer per group after the
  caption, and the row_check line carries the planned name next to the two reads, so a reviewer can compare the
  picture with the plan without joining anything later;
- a read that decides a NAME gets the crop only, never the whole screen, because the search field on that screen
  holds the very name being read. The prompt line stays as the second line of defence.
"""
import os
import time
import unittest

from tests.test_copy13 import NAME_A, ROW_BOX, build, group, shot


def shots_dir(root):
    return os.path.join(root, "dryrun_shots", time.strftime("%Y-%m-%d"))


def shots_for(root, gid, tag):
    d = shots_dir(root)
    if not os.path.isdir(d):
        return []
    return [f for f in os.listdir(d) if f.endswith("-%s-%s.jpg" % (gid, tag))]


class TTheNameReadsGetTheCropOnly(unittest.TestCase):
    def test_the_row_read_hands_the_model_the_crop_not_the_screen(self):
        dr, state, screen, clicks, asks, root = build()
        dr._step_select_group(group("1000001", "mybag", NAME_A))
        self.assertEqual(len(dr.snaps), 2, "the row was not read twice")
        for size in dr.snaps:
            self.assertEqual(tuple(size), (100, 50), "the row read was handed the whole screen")
        for size in dr.crops:
            self.assertEqual(tuple(size), (100, 50))

    def test_the_chip_read_hands_the_model_the_crop_not_the_screen(self):
        dr, state, screen, clicks, asks, root = build()
        dr._step_select_group(group("1000001", "mybag", NAME_A))     # types the name, so the chip has something to read
        dr.snaps.clear()
        dr._step_confirm_group(group("1000001", "mybag", NAME_A))
        self.assertTrue(dr.snaps, "the chip was not read")
        for size in dr.snaps:
            self.assertEqual(tuple(size), (100, 50), "the chip read was handed the whole screen")

    def test_the_post_kind_read_still_gets_the_whole_screen(self):
        dr, state, screen, clicks, asks, root = build()
        dr._step_open_post(group("1000001", "mybag", NAME_A))
        kinds = [(t, s) for t, s in dr.all_snaps if "reel" in t]
        self.assertTrue(kinds, "the kind was not read")
        self.assertEqual(tuple(kinds[0][1]), (400, 300), "the kind read lost the screen it needs")


class TTheRowClickShotIsAttributable(unittest.TestCase):
    def test_the_row_is_photographed_before_the_click_and_named_for_the_group(self):
        dr, state, screen, clicks, asks, root = build()
        order = []
        shot0, click0 = dr.shot, dr.mouse.click_box
        dr.shot = lambda group=None, tag="": (order.append("shot:" + tag), shot0(group, tag))[1]
        dr.mouse.click_box = lambda box, rng, sleep: (order.append("click:%s" % (tuple(box),)), click0(box, rng, sleep))[1]
        dr._step_select_group(group("1000001", "mybag", NAME_A))
        self.assertIn("shot:row_click", order, "the row was clicked without a picture of it")
        self.assertLess(order.index("shot:row_click"), order.index("click:%s" % (ROW_BOX,)),
                        "the row was clicked before it was photographed")
        self.assertTrue(shots_for(root, "1000001", "row_click"), "no row_click shot on disk")

    def test_the_row_check_line_carries_the_planned_name(self):
        dr, state, screen, clicks, asks, root = build()
        dr._step_select_group(group("1000001", "mybag", NAME_A))
        row = [e for e in dr.events if e["step"] == "row_check"][0]
        self.assertEqual(row["want"], NAME_A)
        self.assertEqual(row["read_a"], NAME_A)
        self.assertEqual(row["read_b"], NAME_A)
        self.assertEqual(row["group"], "1000001")

    def test_the_row_click_line_names_the_file_it_wrote(self):
        dr, state, screen, clicks, asks, root = build()
        dr._step_select_group(group("1000001", "mybag", NAME_A))
        row = [e for e in dr.events if e["step"] == "row_click"][0]
        self.assertTrue(row["shot"], "the row_click line carries no file")
        self.assertTrue(os.path.exists(row["shot"]))
        self.assertTrue(row["shot"].endswith("-1000001-row_click.jpg"), row["shot"])


class TTheComposerShotIsAttributable(unittest.TestCase):
    def test_a_dry_group_photographs_the_composer_and_names_it_for_the_group(self):
        from fbshare import machine
        dr, state, screen, clicks, asks, root = build()
        machine.run_group(dr, group("1000001", "mybag", NAME_A), "dry")
        self.assertTrue(shots_for(root, "1000001", "composer"), "no composer shot for the group")
        row = [e for e in dr.events if e["step"] == "preview" and e["note"] == "caption_typed"][0]
        self.assertTrue(row.get("shot") and row["shot"].endswith("-1000001-composer.jpg"), row.get("shot"))


if __name__ == "__main__":
    unittest.main()
