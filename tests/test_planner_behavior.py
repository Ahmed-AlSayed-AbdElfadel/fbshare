import os, sys, json, random, unittest, math
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from fbshare4 import planner as P, behavior as B
S = json.load(open(os.path.join(os.path.dirname(__file__), "..", "fbshare4", "settings.json")))
def lists(n=40): return {"a": [f"a{i}" for i in range(n)], "b": [f"b{i}" for i in range(n)], "c": [], "d": [f"d{i}" for i in range(5)]}
class TP(unittest.TestCase):
    def test_ramp_58_61(self):
        self.assertEqual(P.day_cap(S, 0), 14); self.assertEqual(P.day_cap(S, 3), 30); self.assertEqual(P.day_cap(S, 8), 50); self.assertEqual(P.day_cap(S, 30), 70)
        for d in (0, 3, 8, 20):
            for sd in range(30):
                self.assertLessEqual(P.day_target(S, d, random.Random(sd)), P.day_cap(S, d))
    def test_day1_66(self):
        for sd in range(40):
            t = P.day_target(S, 0, random.Random(sd)); self.assertTrue(7 <= t <= 14)
    def test_plan_rules_57_62_64_68(self):
        for sd in range(40):
            rng = random.Random(sd); plan = P.make_day_plan(S, 10, lists(), rng, sd)
            self.assertEqual(P.check_plan(S, 10, plan), [])
            self.assertNotIn("c", plan["per_page"])                          # empty page stops, no borrowing (68)
            self.assertLessEqual(plan["per_page"]["d"], 5)                   # cannot exceed its own list
            for w in plan["windows"]:
                for s in w["sessions"]: self.assertLessEqual(len(s), 9)
            self.assertTrue(2 <= len(plan["windows"]) <= 4 or plan["total"] < 20)
    def test_each_group_only_own_page_68(self):
        plan = P.make_day_plan(S, 10, lists(), random.Random(1), 1)
        for w in plan["windows"]:
            for s in w["sessions"]:
                for it in s: self.assertTrue(it["group"].startswith(it["page"]))
    def test_plans_differ_65(self):
        a = P.make_day_plan(S, 10, lists(), random.Random(1), 1); b = P.make_day_plan(S, 10, lists(), random.Random(2), 2)
        self.assertNotEqual(json.dumps(a["windows"]), json.dumps(b["windows"]))
    def test_overcap_detected_70(self):
        plan = P.make_day_plan(S, 10, lists(), random.Random(1), 1); plan["total"] = 99
        self.assertIn("over_cap", P.check_plan(S, 10, plan))
    def test_sleep_67(self):
        self.assertTrue(P.sleeping(S, 3)); self.assertFalse(P.sleeping(S, 3, True)); self.assertFalse(P.sleeping(S, 14))
    def test_counter_diff_69_71(self):
        self.assertEqual(P.counter({"a": 5}, {"a": 2})["a"], {"done": 2, "left": 3})
        plan = P.make_day_plan(S, 10, lists(), random.Random(1), 1)
        gs = [it["group"] for w in plan["windows"] for s in w["sessions"] for it in s]
        d = P.diff_plan_vs_done(plan, gs[:-1] + ["zzz"]); self.assertEqual(d["missing"], [gs[-1]]); self.assertEqual(d["extra"], ["zzz"])

class TB(unittest.TestCase):
    def profiles(self, n=10, seed0=100):
        rng = random.Random(seed0); used = set(); out = []
        for _ in range(n): out.append(B.new_profile(rng, out, B.fresh_seed(used, rng)))
        return out
    def test_profile_clipped_and_distinct_76_78(self):
        ps = self.profiles(30)
        for p in ps:
            for k, (lo, hi) in B.SAFE.items(): self.assertTrue(lo <= p[k] <= hi, k)
        for i, p in enumerate(ps[5:], 5):
            for q in ps[i - 5:i]: self.assertGreater(B._dist(p, q), 0.12)
    def test_jitter_77(self):
        rng = random.Random(3)
        for _ in range(500):
            v = B.jitter(rng, 2.5, "scroll_pause_s"); self.assertTrue(2.5 * 0.85 - 1e-9 <= v <= 2.5 * 1.15 + 1e-9)
    def test_seed_unique_87(self):
        used = set(); rng = random.Random(1); s = [B.fresh_seed(used, rng) for _ in range(500)]; self.assertEqual(len(set(s)), 500)
    def test_gaps_never_repeat_85(self):
        g = B.GapMaker(random.Random(2)); xs = [g.next(1, 1.001) for _ in range(300)]
        self.assertTrue(all(a != b for a, b in zip(xs, xs[1:])))
    def test_pace_79(self):
        g = B.GapMaker(random.Random(2)); p = self.profiles(1)[0]
        for fast in (0.2, 1.0, 3.0):
            tot = fast + g.pace(fast, p); self.assertTrue(30 * 0.85 <= tot <= 60 * 1.15 + 1e-6)
    def test_mouse_curved_82(self):
        rng = random.Random(5)
        for _ in range(50):
            pth = B.mouse_path(rng, (100, 100), (900, 500)); self.assertLess(B.straightness(pth, (100, 100), (900, 500)), 0.995)
            self.assertEqual((pth[-1][0], pth[-1][1]), (900.0, 500.0)); self.assertGreater(len(pth), 10)
            self.assertGreater(len({round(d, 4) for _, _, d in pth}), 5)         # variable speed
    def test_click_inside_box(self):
        rng = random.Random(6)
        for _ in range(200):
            x, y = B.click_point(rng, (100, 100, 200, 140)); self.assertTrue(100 < x < 200 and 100 < y < 140)
    def test_step_order_guarded_84(self):
        steps = [{"n": "open"}, {"n": "x", "free": True}, {"n": "y", "free": True}, {"n": "z", "free": True}, {"n": "share"}]
        seen = set()
        for v in range(4):
            for sd in range(30):
                o = B.step_order(random.Random(sd), v, steps); self.assertEqual(o[0]["n"], "open"); self.assertEqual(o[-1]["n"], "share"); seen.add(tuple(x["n"] for x in o))
        self.assertGreater(len(seen), 1)
    def test_compare_10_windows_88_89(self):
        rep = B.compare_windows(self.profiles(10)); self.assertEqual(rep["flags"], [])
        bad = self.profiles(10)
        for p in bad: p["click_speed"] = 1.0
        self.assertTrue(any(f.startswith("low_variation") for f in B.compare_windows(bad)["flags"]))
    def test_disclaimer_90(self): self.assertIn("does not promise", B.NOTE)
if __name__ == "__main__": unittest.main()
