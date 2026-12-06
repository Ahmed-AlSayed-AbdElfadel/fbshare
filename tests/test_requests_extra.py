"""Simulator tests for the request numbers that had code but no test (Rio's review, item 1).
Each test name carries its request number so the table can cite it."""
import json, os, sys, tempfile, unittest, types
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from fbshare import appsettings, behavior, guards, machine, planner, store as SM, vision as V, winmouse, browser, chrome, driver as D, anchors, calibrate
from fbshare.vision import Vision, VisionStop

def cfg(**over):
    c = json.loads(json.dumps(appsettings.DEFAULTS))
    for k, v in over.items(): c[k] = v
    return c

class TReq25(unittest.TestCase):
    def test_req25_local_file_can_only_tighten(self):
        d = tempfile.mkdtemp(); json.dump({"confidence_min": 0.2, "nonsense": 1}, open(os.path.join(d, "settings.json"), "w"))
        s = appsettings.load(d)
        self.assertEqual(s["confidence_min"], 0.7)                     # clamped up, never loosened
        self.assertTrue(any("unknown key" in n for n in s["_notes"]))

class TReq32(unittest.TestCase):
    def test_req32_dedicated_profile_and_launch_args(self):
        root = tempfile.mkdtemp()
        prof = chrome.profile_dir(root, "chrome_profile")
        self.assertTrue(prof.endswith("chrome_profile"))
        self.assertNotEqual(os.path.normcase(prof), os.path.normcase(chrome.default_user_data_dir()))
        started = {}
        def fake_popen(args, **kw): started["args"] = args; return types.SimpleNamespace(pid=123)
        old = chrome.subprocess.Popen; chrome.subprocess.Popen = fake_popen
        oldexe = chrome.chrome_exe; chrome.chrome_exe = lambda p=None: "chrome.exe"
        oldplat = chrome.sys.platform; chrome.sys.platform = "win32"
        try:
            res = chrome.launch(root, url="https://www.facebook.com/")
        finally:
            chrome.subprocess.Popen = old; chrome.chrome_exe = oldexe; chrome.sys.platform = oldplat
        self.assertIn("--user-data-dir=" + prof, started["args"])
        self.assertIn("--profile-directory=Default", started["args"])
        self.assertEqual(res["pid"], 123)

class TReq33(unittest.TestCase):
    def test_req33_session_expired_aborts_the_run(self):
        class E:
            def wait_loaded(s, step=""): return None
            def do(s, step, g): return {"session_expired": True}
            def checkpoint(s, st): pass
            def sleep(s, x): pass
            def log(s, *a): pass
            def close_popup(s): pass
            def shot(s, g): return None
            def alert(s, m): pass
        with self.assertRaises(machine.Abort) as c: machine.run_group(E(), {"group_id": "1"}, "dry")
        self.assertEqual(c.exception.category, "session")

def store_with(rows, page="mybag"):
    st = SM.Store()
    st.import_rows(page, rows, (page,))
    return st

ROWS = [{"group_id": "1000001", "name": "g one", "url": "https://www.facebook.com/groups/1000001"},
        {"group_id": "1000002", "name": "g two", "url": "https://www.facebook.com/groups/1000002"}]

class TReq39(unittest.TestCase):
    def test_req39_all_or_nothing_and_one_page(self):
        st = SM.Store()
        bad = ROWS + [{"group_id": "12", "name": "x", "url": "https://www.facebook.com/groups/12"}]
        res = st.import_rows("mybag", bad, ("mybag",))
        self.assertEqual(res["imported"], 0); self.assertTrue(res["errors"])
        self.assertEqual(st.db.execute("SELECT COUNT(*) FROM groups").fetchone()[0], 0)
        with self.assertRaises(ValueError): st.import_rows("khatwa", ROWS, ("mybag",))

class TReq47(unittest.TestCase):
    def test_req47_targetable_rules(self):
        st = store_with(ROWS)
        self.assertTrue(st.targetable("1000001"))
        st.db.execute("UPDATE groups SET state='blocked' WHERE group_id='1000001'"); st.db.commit()
        self.assertFalse(st.targetable("1000001"))
        st.db.execute("UPDATE groups SET state='join_pending' WHERE group_id='1000002'"); st.db.commit()
        self.assertFalse(st.targetable("1000002"))

class TReq51(unittest.TestCase):
    def test_req51_duplicate_id_rejected_same_name_kept(self):
        st = SM.Store()
        dup = ROWS + [{"group_id": "1000001", "name": "other", "url": "https://www.facebook.com/groups/1000001"}]
        self.assertEqual(st.import_rows("mybag", dup, ("mybag",))["imported"], 0)
        same_name = [{"group_id": "1000003", "name": "g one", "url": "https://www.facebook.com/groups/1000003"}]
        self.assertEqual(st.import_rows("mybag", ROWS + same_name, ("mybag",))["imported"], 3)

class TReq56(unittest.TestCase):
    def test_req56_exports_accepted_and_rejected(self):
        st = store_with(ROWS)
        st.db.execute("UPDATE groups SET state='posted' WHERE group_id='1000001'")
        st.db.execute("UPDATE groups SET state='blocked' WHERE group_id='1000002'"); st.db.commit()
        acc = st.export("accepted"); rej = st.export("rejected")
        self.assertEqual([r["group_id"] for r in acc], ["1000001"])
        self.assertEqual([r["group_id"] for r in rej], ["1000002"])

class TReq63(unittest.TestCase):
    def test_req63_break_range_narrows_only(self):
        d = tempfile.mkdtemp(); json.dump({"break_min": [1, 200]}, open(os.path.join(d, "settings.json"), "w"))
        s = appsettings.load(d)
        self.assertEqual(s["break_min"], [10, 30])
        json.dump({"break_min": [20, 25]}, open(os.path.join(d, "settings.json"), "w"))
        self.assertEqual(appsettings.load(d)["break_min"], [20, 25])

class TReq73(unittest.TestCase):
    def test_req73_dry_plan_is_the_same_plan(self):
        import random
        s = cfg(); pages = {"mybag": ["1000001", "1000002"]}
        a = planner.make_day_plan(s, 0, pages, random.Random(7), 7)
        b = planner.make_day_plan(s, 0, pages, random.Random(7), 7)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertGreater(a["total"], 0)

class TReq74(unittest.TestCase):
    def test_req74_numbers_come_from_settings(self):
        import random
        s = cfg(); s["session_groups"] = [2, 2]; s["ramp"]["day1_groups"] = [8, 8]
        plan = planner.make_day_plan(s, 0, {"mybag": ["1000001", "1000002", "1000003", "1000004", "1000005", "1000006", "1000007", "1000008"]}, random.Random(3), 3)
        self.assertTrue(all(len(sess) <= 2 for w in plan["windows"] for sess in w["sessions"]))
        self.assertEqual(plan["total"], 8)
        self.assertEqual(set(plan["per_page"]), {"mybag"})
        self.assertLessEqual(plan["total"], planner.day_cap(s, 0))

class TReq75(unittest.TestCase):
    def test_req75_profile_inside_safe_ranges(self):
        import random
        p = behavior.new_profile(random.Random(1), [], 1)
        for k, (lo, hi) in behavior.SAFE.items():
            self.assertGreaterEqual(p[k], lo); self.assertLessEqual(p[k], hi)

class TReq86(unittest.TestCase):
    def test_req86_end_style_varies_and_note_is_honest(self):
        import random
        styles = {behavior.new_profile(random.Random(i), [], i)["end_style"] for i in range(30)}
        self.assertGreater(len(styles), 1)
        self.assertIn("does not promise", behavior.NOTE)

class TReq91(unittest.TestCase):
    def test_req91_open_page_navigates_to_the_post_url(self):
        from PIL import Image
        root = tempfile.mkdtemp(); im = Image.new("RGB", (400, 300), (230, 230, 230))
        cal = anchors.empty({"w": 400, "h": 300})
        for n in anchors.ITEMS: anchors.record(cal, n, (50, 50, 150, 100), im)
        anchors.save(os.path.join(root, "calibration.json"), cal)
        seen = []
        class B:
            def open_url(s, url): seen.append(url); return url
        class S:
            def grab(s): return im.copy()
            def window_rect(s, t=None): return None
        class M:
            def in_corner(s): return False
        c = cfg(); c["post_urls"] = {"mybag": "https://www.facebook.com/mybag/posts/1234567890"}
        d = D.Driver(root, c, "dry", browser=B(), screen=S(), mouse=M(), run_id="t", sleep=lambda x: None)
        d._step_open_page({"group_id": "1", "page": "mybag", "url": "https://www.facebook.com/groups/1000001"})
        self.assertEqual(seen, ["https://www.facebook.com/mybag/posts/1234567890"])
        self.assertFalse(any("/groups/" in u for u in seen))

    def test_req91_a_page_without_a_post_url_refuses_before_navigating(self):
        from PIL import Image
        root = tempfile.mkdtemp(); im = Image.new("RGB", (400, 300), (230, 230, 230))
        cal = anchors.empty({"w": 400, "h": 300})
        for n in anchors.ITEMS: anchors.record(cal, n, (50, 50, 150, 100), im)
        anchors.save(os.path.join(root, "calibration.json"), cal)
        seen = []
        class B:
            def open_url(s, url): seen.append(url); return url
        class S:
            def grab(s): return im.copy()
            def window_rect(s, t=None): return None
        class M:
            def in_corner(s): return False
        d = D.Driver(root, cfg(), "dry", browser=B(), screen=S(), mouse=M(), run_id="t", sleep=lambda x: None)
        with self.assertRaises(guards.Refuse) as c2:
            d._step_open_page({"group_id": "1", "page": "mybag"})
        self.assertEqual(c2.exception.why, "post_url_missing:mybag")
        self.assertEqual(seen, [], "the browser was navigated before the post URL was checked")

class TReq101(unittest.TestCase):
    def test_req101_missing_chrome_window_refuses(self):
        fake = types.ModuleType("pygetwindow")
        fake.getAllWindows = lambda: []
        old = sys.modules.get("pygetwindow"); sys.modules["pygetwindow"] = fake
        try:
            with self.assertRaises(browser.EnvError) as c: browser.Browser(sleep=lambda s: None).focus()
            self.assertEqual(c.exception.why, "chrome_window_missing")
        finally:
            if old is None: sys.modules.pop("pygetwindow", None)
            else: sys.modules["pygetwindow"] = old

class TReq106(unittest.TestCase):
    def test_req106_click_lands_inside_the_calibrated_box(self):
        import random
        box = (100, 100, 200, 160)
        for i in range(50):
            x, y = behavior.click_point(random.Random(i), box)
            self.assertTrue(box[0] <= x <= box[2] and box[1] <= y <= box[3])
        self.assertFalse(anchors.box_ok((700, 500, 900, 700), (400, 300)))

class TReq107(unittest.TestCase):
    def test_req107_vision_needs_snapshot_anchor_and_target(self):
        v = Vision(lambda *a: json.dumps({"element": "x", "x": 1, "y": 1, "confidence": 0.9, "match": True}), cfg())
        for args in ((None, object(), "t"), (object(), None, "t"), (object(), object(), "")):
            with self.assertRaises(VisionStop): v.ask(*args)

class TReq110(unittest.TestCase):
    def test_req110_switches_to_fallback_after_errors(self):
        used = []
        def call(model, *a): used.append(model); return json.dumps({"element": "x", "x": 1, "y": 1, "confidence": 0.9, "match": True})
        v = Vision(call, cfg()); v.primary_used = 10 ** 6
        v.ask(object(), object(), "t")
        # copy 18: the fallback that reaches the transport is the real id, not the configured name
        self.assertEqual(used[0], "gemini-3.1-flash-lite")

class TReq117(unittest.TestCase):
    def test_req117_match_false_is_a_mismatch(self):
        v = Vision(lambda *a: json.dumps({"element": "x", "x": 1, "y": 1, "confidence": 0.99, "match": False}), cfg())
        with self.assertRaises(VisionStop) as c: v.ask(object(), object(), "t")
        self.assertEqual(c.exception.why, "anchor_mismatch")

class TReq122(unittest.TestCase):
    def test_req122_session_vision_limit_stops(self):
        c = cfg(); c["vision_limits"] = {"per_session": 1, "per_day": 100, "base_model_switch_pct": 80}
        v = Vision(lambda *a: json.dumps({"element": "x", "x": 1, "y": 1, "confidence": 0.9, "match": True}), c)
        v.ask(object(), object(), "t")
        with self.assertRaises(VisionStop) as e: v.ask(object(), object(), "t")
        self.assertEqual(e.exception.why, "vision_limit")

class TReq128(unittest.TestCase):
    def test_req128_chat_id_comes_from_settings(self):
        from fbshare import monitor
        self.assertFalse(monitor.Monitor(cfg(), chat_id="", token="t").active)
        self.assertTrue(monitor.Monitor(cfg(), chat_id="-1009999999999", token="t").active)

class TReq137(unittest.TestCase):
    def test_req137_every_result_is_recorded_with_its_mode(self):
        st = store_with(ROWS)
        for r in ("posted", "pending", "rejected", "uncertain", "failed", "dry_ok"):
            st.record("1000001", r, None if r != "failed" else "vision", "", None, "run1", "dry")
        rows = st.db.execute("SELECT result, mode FROM attempts").fetchall()
        self.assertEqual(len(rows), 6); self.assertTrue(all(x["mode"] == "dry" for x in rows))

class TReq139(unittest.TestCase):
    def test_req139_one_week_then_blocked(self):
        now = [1_000_000.0]
        st = SM.Store(clock=lambda: now[0]); st.import_rows("mybag", ROWS, ("mybag",))
        st.record("1000001", "rejected", "group_reject", "", None, "r1", "live")
        row = st.db.execute("SELECT state, retry_at FROM groups WHERE group_id='1000001'").fetchone()
        self.assertEqual(row["state"], "rejected_once"); self.assertAlmostEqual(row["retry_at"], now[0] + SM.WEEK, places=0)
        self.assertFalse(st.targetable("1000001"))
        now[0] += SM.WEEK + 1
        self.assertTrue(st.targetable("1000001"))
        st.record("1000001", "rejected", "group_reject", "", None, "r2", "live")
        self.assertEqual(st.db.execute("SELECT state FROM groups WHERE group_id='1000001'").fetchone()["state"], "blocked")

class TReq141(unittest.TestCase):
    def test_req141_rejected_export_lists_the_right_states(self):
        st = store_with(ROWS)
        st.record("1000001", "rejected", "group_reject", "", None, "r1", "live")
        st.db.execute("UPDATE groups SET state='blocked' WHERE group_id='1000002'"); st.db.commit()
        self.assertEqual({r["state"] for r in st.export("rejected")}, {"rejected_once", "blocked"})
        self.assertEqual(st.export("accepted"), [])

class TReq144(unittest.TestCase):
    def test_req144_mass_reject_threshold(self):
        st = store_with(ROWS + [{"group_id": "1000003", "name": "g three", "url": "https://www.facebook.com/groups/1000003"}])
        self.assertFalse(st.mass_reject_today(3))
        for gid in ("1000001", "1000002", "1000003"): st.record(gid, "rejected", "group_reject", "", None, "r", "live")
        self.assertTrue(st.mass_reject_today(3))
        st2 = store_with(ROWS)
        st2.record("1000001", "rejected", "group_reject", "", None, "r", "dry")
        self.assertFalse(st2.mass_reject_today(1))          # a dry rejection is not a live rejection

class TReq145(unittest.TestCase):
    def test_req145_corner_stop_and_categories(self):
        oldpos, oldsize = winmouse.pos, winmouse.main_screen_size
        winmouse.pos = lambda: (0, 0); winmouse.main_screen_size = lambda: (1920, 1080)
        try:
            self.assertTrue(winmouse.in_corner())
            winmouse.pos = lambda: (960, 540); self.assertFalse(winmouse.in_corner())
            winmouse.pos = lambda: (1919, 1079); self.assertTrue(winmouse.in_corner())
        finally:
            winmouse.pos, winmouse.main_screen_size = oldpos, oldsize
        self.assertEqual(set(SM.CATEGORIES), {"navigation", "vision", "network", "session", "group_reject"})

if __name__ == "__main__":
    unittest.main()
