import os, sys, tempfile, unittest, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from fbshare4 import guards as g

class T(unittest.TestCase):
    def test_conf_gate_151(self):                      # req 151, 114
        self.assertEqual(g.conf_gate(0.7, False), "ok")
        self.assertEqual(g.conf_gate(0.69, False), "retake")
        self.assertEqual(g.conf_gate(0.69, True), "stop")
        for bad in (None, "x", float("nan"), -1):
            self.assertEqual(g.conf_gate(bad, False), "retake"); self.assertEqual(g.conf_gate(bad, True), "stop")
    def test_post_click_151_20(self):
        self.assertFalse(g.post_click_allowed(0.99, None))      # no order = no post
        self.assertFalse(g.post_click_allowed(0.69, {"id": 1}))
        self.assertTrue(g.post_click_allowed(0.7, {"id": 1}))
    def test_chip_guard_152(self):
        self.assertTrue(g.chip_guard("Bags Egypt", "bags", "bags egypt", "Bags  Egypt"))
        with self.assertRaises(g.Refuse): g.chip_guard("Bags", "Bags Egypt", "Bags Egypt", "Bags Egypt")   # search says target, chip does not
        with self.assertRaises(g.Refuse): g.chip_guard("Bags Egypt", "x", "Bags Egypt", "Other")           # second guard differs
        with self.assertRaises(g.Refuse): g.chip_guard("", "Bags Egypt", "Bags Egypt", "Bags Egypt")
    def test_stability_155_157(self):
        self.assertEqual(g.stability_decision("a", "a", False), "ask")
        self.assertEqual(g.stability_decision("a", "b", False), "retake")
        self.assertEqual(g.stability_decision("a", "b", True), "uncertain_skip")
        self.assertEqual(g.stability_decision(None, None, False), "retake")
    def test_timeout_154(self):
        self.assertEqual(g.vision_call_ok(39.9, 0), (True, False))
        self.assertEqual(g.vision_call_ok(40.1, 0), (False, False))
        self.assertEqual(g.vision_call_ok(41, 1), (False, True))
    def test_autostart_153(self):
        d = tempfile.mkdtemp(); g.forbid_autostart(d)
        open(os.path.join(d, "autostart_live.flag"), "w").close()
        with self.assertRaises(g.Refuse): g.forbid_autostart(d)
    def test_scrub_17(self):
        self.assertNotIn("AIza", g.scrub("k=AIza" + "a" * 30))
    def test_orders_20(self):
        o = {"id": 5, "exp": 100, "kind": "live", "run_for": "r1"}
        self.assertTrue(g.validate_order(o, 50, 4, set()))
        for args in ((o, 101, 4, set()), (o, 50, 5, set()), (o, 50, 4, {5})):
            with self.assertRaises(g.Refuse): g.validate_order(*args)
        with self.assertRaises(g.Refuse): g.validate_order({"id": 6}, 1, 0, set())
    def test_settings_no_live_flag(self):
        s = json.load(open(os.path.join(os.path.dirname(__file__), "..", "fbshare4", "settings.json")))
        self.assertEqual(s["mode_default"], "dry"); self.assertFalse(s["autostart_live_flag_allowed"])
        self.assertEqual(s["confidence_min"], 0.7); self.assertEqual(s["vision_call_timeout_s"], 40)
if __name__ == "__main__": unittest.main()
