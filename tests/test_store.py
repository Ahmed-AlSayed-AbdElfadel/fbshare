import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from fbshare4.store import Store
PAGES = ("pa", "pb")
def rows(n, start=1000000): return [{"group_id": str(start + i), "name": f"G{i}", "url": f"https://www.facebook.com/groups/{start+i}"} for i in range(n)]
class Clock:
    t = 1_800_000_000.0
    def __call__(self): return self.t
class T(unittest.TestCase):
    def mk(self): c = Clock(); return Store(clock=c), c
    def test_import_checks_42(self):
        s, _ = self.mk(); r = rows(3); r[1]["group_id"] = r[0]["group_id"]
        res = s.import_rows("pa", r, PAGES); self.assertEqual(res["imported"], 0); self.assertEqual(res["errors"][0][1], "duplicate_id")
        for bad in ({"url": "x"}, {"name": " "}, {"group_id": "12"}):
            r = rows(1); r[0].update(bad); self.assertEqual(s.import_rows("pa", r, PAGES)["imported"], 0)
        self.assertEqual(s.import_rows("pa", rows(3), PAGES)["imported"], 3)
    def test_no_mixing_40(self):
        s, _ = self.mk(); s.import_rows("pa", rows(2), PAGES)
        res = s.import_rows("pb", rows(2), PAGES); self.assertEqual(res["imported"], 0)
        with self.assertRaises(ValueError): s.import_rows("zz", rows(1), PAGES)
    def test_same_name_separate_43(self):
        s, _ = self.mk(); r = rows(2); r[1]["name"] = r[0]["name"]
        self.assertEqual(s.import_rows("pa", r, PAGES)["imported"], 2); self.assertEqual(s.health("pa")["dup_names"], 1)
    def test_clean_44_and_log(self):
        s, _ = self.mk(); r = rows(1); r[0]["name"] = "  A\ufffd   B \u200f"
        s.import_rows("pa", r, PAGES); self.assertEqual(s.db.execute("SELECT name FROM groups").fetchone()[0], "A B")
        self.assertEqual(s.db.execute("SELECT COUNT(*) FROM import_log").fetchone()[0], 1)
    def test_reimport_keeps_history_55(self):
        s, _ = self.mk(); s.import_rows("pa", rows(1), PAGES); g = "1000000"
        s.record(g, "posted", mode="live"); s.import_rows("pa", rows(1), PAGES)
        self.assertEqual(s.db.execute("SELECT state FROM groups").fetchone()[0], "posted"); self.assertEqual(s.db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 1)
    def test_reject_rules_138_140(self):
        s, c = self.mk(); s.import_rows("pa", rows(1), PAGES); g = "1000000"
        s.record(g, "rejected", "group_reject", mode="live"); self.assertFalse(s.targetable(g))
        c.t += 6 * 86400; self.assertFalse(s.targetable(g))
        c.t += 2 * 86400; self.assertTrue(s.targetable(g))                    # after a full week: one attempt
        s.record(g, "rejected", "group_reject", mode="live"); self.assertEqual(s.db.execute("SELECT state FROM groups").fetchone()[0], "blocked")
        c.t += 99 * 86400; self.assertFalse(s.targetable(g))
    def test_dry_changes_no_state(self):
        s, _ = self.mk(); s.import_rows("pa", rows(1), PAGES); s.record("1000000", "rejected", mode="dry")
        self.assertEqual(s.db.execute("SELECT state FROM groups").fetchone()[0], "new")
    def test_once_per_day_53_and_uncertain_96(self):
        s, c = self.mk(); s.import_rows("pa", rows(2), PAGES)
        s.record("1000000", "dry_ok"); self.assertFalse(s.targetable("1000000")); self.assertTrue(s.targetable("1000001"))
        s.record("1000001", "uncertain", mode="live"); self.assertFalse(s.targetable("1000001"))
        c.t += 86400; self.assertTrue(s.targetable("1000001"))
    def test_join_pending_46(self):
        s, _ = self.mk(); s.import_rows("pa", rows(1), PAGES); s.mark_join_pending("1000000"); self.assertFalse(s.targetable("1000000"))
    def test_rotation_52(self):
        s, c = self.mk(); s.import_rows("pa", rows(3), PAGES)
        first = s.order("pa")
        for g in first[:2]: s.touch(g); c.t += 1
        c.t += 86400; self.assertEqual(s.order("pa")[0], first[2])
    def test_mass_reject_142(self):
        s, _ = self.mk(); s.import_rows("pa", rows(3), PAGES)
        for i in range(3): s.record(str(1000000 + i), "rejected", mode="live")
        self.assertTrue(s.mass_reject_today())
    def test_exports_48_49(self):
        s, _ = self.mk(); s.import_rows("pa", rows(2), PAGES); s.record("1000000", "posted", mode="live"); s.record("1000001", "rejected", mode="live")
        self.assertEqual([x["group_id"] for x in s.export("accepted")], ["1000000"]); self.assertEqual([x["group_id"] for x in s.export("rejected")], ["1000001"])
    def test_count_mismatch_45(self):
        s, _ = self.mk(); s.import_rows("pa", rows(5), PAGES); self.assertEqual(s.count_mismatch("pa", 4)["diff"], 1)
if __name__ == "__main__": unittest.main()
