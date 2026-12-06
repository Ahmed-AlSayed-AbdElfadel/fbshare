import os, sys, json, random, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from PIL import Image, ImageDraw
from fbshare import vision as V, imagelogic as I
from fbshare.appsettings import DEFAULTS as S
def ok(c=0.9, m=True): return json.dumps({"element": "share", "x": 10, "y": 20, "confidence": c, "match": m})
class Clk:
    def __init__(s): s.t = 0.0
    def __call__(s): return s.t
def mk(replies, step=1.0):
    clk = Clk(); it = iter(replies)
    def call(model, snap, anc, tgt, tmo):
        clk.t += step; r = next(it)
        if isinstance(r, Exception): raise r
        return r
    return V.Vision(call, S, clock=clk), clk
class TV(unittest.TestCase):
    def test_ok_returns_and_logs_118_154(self):
        v, _ = mk([ok(0.95)]); d = v.ask("s", "a", "t"); self.assertEqual(d["x"], 10)
        self.assertIn("elapsed_s", v.log[0]); self.assertEqual(v.log[0]["decision"], "ok")
    def test_three_inputs_required_112(self):
        v, _ = mk([ok()])
        for args in ((None, "a", "t"), ("s", None, "t"), ("s", "a", "")):
            with self.assertRaises(V.VisionStop): v.ask(*args)
    def test_low_conf_one_retake_then_stop_151(self):
        v, _ = mk([ok(0.5), ok(0.6)]); taken = []
        with self.assertRaises(V.VisionStop) as e: v.ask("s", "a", "t", take_snapshot=lambda: taken.append(1) or "s2")
        self.assertEqual(e.exception.why, "low_confidence"); self.assertEqual(len(taken), 1); self.assertEqual(len(v.log), 2)
    def test_low_then_good_ok(self):
        v, _ = mk([ok(0.5), ok(0.8)]); self.assertEqual(v.ask("s", "a", "t", take_snapshot=lambda: "s2")["confidence"], 0.8)
    def test_mismatch_stops_109(self):
        v, _ = mk([ok(0.99, False)])
        with self.assertRaises(V.VisionStop) as e: v.ask("s", "a", "t")
        self.assertEqual(e.exception.why, "anchor_mismatch")
    def test_bad_replies_113(self):
        for bad in ("hello", "{}", json.dumps({"element": "x", "x": 1, "y": 1, "confidence": 2, "match": True}), json.dumps({"element": "x", "x": "a", "y": 1, "confidence": .9, "match": True})):
            v, _ = mk([bad])
            with self.assertRaises(V.VisionStop): v.ask("s", "a", "t")
    def test_timeout_40_154(self):
        v, _ = mk([ok(), ok()], step=41.0)
        with self.assertRaises(V.VisionStop): v.ask("s", "a", "t")                    # slow answer not trusted, then no answer
        self.assertFalse(v.log[0]["ok"])
    def test_repeated_slow_stops_session_154(self):
        v, _ = mk([ok()] * 6, step=41.0)
        with self.assertRaises(V.VisionStop):
            for _ in range(3): 
                try: v.ask("s", "a", "t")
                except V.VisionStop as e:
                    if e.why == "vision_too_slow": raise
        self.assertGreaterEqual(v.slow, 2)
    def test_no_infinite_retry_120(self):
        v, _ = mk([TimeoutError()] * 20)
        with self.assertRaises(V.VisionStop): v.ask("s", "a", "t")
        self.assertLessEqual(len(v.log), 2)
    def test_session_limit_120(self):
        s2 = dict(S); s2["vision_limits"] = {"per_session": 1, "per_day": 5, "base_model_switch_pct": 80}
        clk = Clk(); v = V.Vision(lambda *a: ok(), s2, clock=clk); v.ask("s", "a", "t")
        with self.assertRaises(V.VisionStop) as e: v.ask("s", "a", "t")
        self.assertEqual(e.exception.why, "vision_limit")
    def test_model_switch_80pct_111(self):
        s2 = dict(S); s2["vision_limits"] = {"per_session": 99, "per_day": 10, "base_model_switch_pct": 80}
        models = []; v = V.Vision(lambda m, *a: models.append(m) or ok(), s2, clock=Clk())
        for _ in range(10): v.ask("s", "a", "t")
        # copy 18: the model that reaches the transport is the id, not the configured name
        self.assertEqual(models[:8], ["gemini-3.5-flash-lite"] * 8); self.assertEqual(models[8:], ["gemini-3.1-flash-lite"] * 2)
    def test_stale_snapshot_115(self): self.assertTrue(V.fresh_for_click(10, 11)); self.assertFalse(V.fresh_for_click(10, 20))
    def test_20_screen_test_121(self):
        cases = [{"id": i, "snapshot": "s", "anchor": "a", "target": "t", "expect_match": True, "expect_box": (0, 0, 50, 50)} for i in range(20)]
        v, _ = mk([ok()] * 20); r = V.run_screen_test(v.ask, cases); self.assertTrue(r["all_pass"])
        cases[3]["expect_box"] = (100, 100, 200, 200); v, _ = mk([ok()] * 20); self.assertFalse(V.run_screen_test(v.ask, cases)["all_pass"])
        v, _ = mk([ok()] * 5); self.assertFalse(V.run_screen_test(v.ask, cases[:5])["all_pass"])      # fewer than 20 never passes

def screen(video_color=(10, 10, 10), size=(800, 600)):
    im = Image.new("RGB", size, (240, 240, 240)); d = ImageDraw.Draw(im)
    d.rectangle((50, 50, 400, 300), fill=(30, 100, 200)); d.rectangle((60, 320, 300, 360), fill=(200, 40, 40))     # work area content
    d.rectangle((450, 80, 780, 300), fill=video_color)                                                          # video
    return im
WORK = (0, 0, 800, 600); VID = [(450, 80, 780, 300)]
class TI(unittest.TestCase):
    def test_video_only_change_is_stable_155_156(self):
        a = screen((10, 10, 10)); b = screen((250, 180, 40))
        self.assertFalse(I.sig_close(I.signature(a), I.signature(b), 0))              # raw compare WOULD see change
        self.assertTrue(I.stable_pair(a, b, WORK, VID))                              # video excluded: stable
    def test_real_change_is_unstable(self):
        a = screen(); b = screen(); ImageDraw.Draw(b).rectangle((60, 320, 300, 360), fill=(40, 200, 40)); ImageDraw.Draw(b).rectangle((50, 50, 400, 300), fill=(250, 250, 0))
        self.assertFalse(I.stable_pair(a, b, WORK, VID))
    def test_flow_157(self):
        from fbshare import guards as g
        a, b = screen(), screen(); ImageDraw.Draw(b).rectangle((50, 50, 400, 300), fill=(250, 250, 0))
        self.assertEqual(g.stability_decision(I.work_signature(a, WORK, VID), I.work_signature(b, WORK, VID), False) if I.sig_close(I.work_signature(a, WORK, VID), I.work_signature(b, WORK, VID)) is False else "ask", "retake")
    def test_monitor_jpeg_124(self):
        raw = I.to_monitor_jpeg(screen(size=(1920, 1080))); im = Image.open(__import__("io").BytesIO(raw))
        self.assertEqual(im.size, (480, 270)); self.assertEqual(im.format, "JPEG"); self.assertLess(len(raw), 60000)
    def test_monitor_sampling_and_caps_123_125_126_127(self):
        m = I.MonitorBudget(random.Random(1)); sent = sum(m.should_send(False, True) for _ in range(5000)); self.assertTrue(350 < sent < 650)
        self.assertFalse(any(I.MonitorBudget(random.Random(i)).should_send(True, True) for i in range(200)))      # overlay never sent
        self.assertFalse(any(I.MonitorBudget(random.Random(i)).should_send(False, False) for i in range(200)))    # non-share screens never sent
        m = I.MonitorBudget(random.Random(2)); self.assertTrue(m.add(4_900_000)); self.assertFalse(m.add(200_000))
        m2 = I.MonitorBudget(random.Random(2)); m2.used = 1_600_000; self.assertFalse(any(m2.should_send(False, True) for _ in range(500)))
    def test_crop_119(self): self.assertEqual(I.crop_work(screen(), (10, 10, 110, 60)).size, (100, 50))
if __name__ == "__main__": unittest.main()
