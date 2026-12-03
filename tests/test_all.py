import json, os, random, statistics, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import *
from fbshare.driver import StopRun, SkipGroup
from fbshare.planner import plan_day, interleave_sessions, ramp_for_day
from fbshare.variation import pick_profile, build_params, BOUNDS, PROFILES, next_run
from fbshare.schedule import make_windows, skewed_break, lognormal_gap
from fbshare.human import bezier_path, map_point, map_norm
from fbshare.vision import GeminiVision, RateLimiter, VisionUnavailable
from fbshare.captions import make_caption
from fbshare import secrets_store
from datetime import datetime

NAMES = [f"Group {i} Bags" for i in range(30)]


def day_of(clock):
    return datetime.fromtimestamp(clock.now()).strftime("%Y-%m-%d")


class T01_guard_similar_name(unittest.TestCase):
    def test(self):
        e = make_env(["Cairo Bags", "Cairo Bags Market"])
        e["w"].vision_picks_first = True          # vision "mistakenly" clicks the wrong result
        e["w"].all_names = ["Cairo Bags Market", "Cairo Bags"]
        st = e["d"].share_one("p1", "p1-d", "g0")  # planned: Cairo Bags
        self.assertEqual(st, "failed")
        self.assertEqual(e["w"].post_clicks, 0)    # never posted to the wrong group
        self.assertEqual(e["w"].posted_log, [])


class T02_rules_popup(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["w"].rules_for = {"Group 0 Bags"}
        st = e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(st, "skipped_rules")
        self.assertEqual(e["w"].post_clicks, 0)
        self.assertNotIn("answer", " ".join(e["be"].typed_texts).lower())


class T03_first_rejection(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["w"].outcome["Group 0 Bags"] = "declined"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "rejected")
        g = e["db"].group("g0")
        self.assertEqual(g["status"], "cooldown")
        self.assertAlmostEqual(g["retry_at"], e["clock"].now() + 7 * 86400, delta=60)
        # excluded from plans for the whole week, then allowed once again
        self.assertNotIn("g0", [r["group_id"] for r in e["db"].eligible_groups("p1", e["clock"].now() + 6 * 86400, "x", 3)])
        self.assertIn("g0", [r["group_id"] for r in e["db"].eligible_groups("p1", e["clock"].now() + 8 * 86400, "y", 3)])


class T04_second_rejection(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["w"].outcome["Group 0 Bags"] = "declined"
        e["d"].share_one("p1", "p1-d", "g0")
        e["clock"].sleep(8 * 86400)
        e["db"].eligible_groups("p1", e["clock"].now(), "z", 3)      # releases the cooldown
        self.assertEqual(e["db"].group("g0")["status"], "active")
        e["d"].last_share_end = 0
        self.assertEqual(e["d"].share_one("p1", "p1-d2", "g0"), "rejected")
        self.assertEqual(e["db"].group("g0")["status"], "blacklisted")
        e["clock"].sleep(400 * 86400)
        self.assertEqual([r["group_id"] for r in e["db"].eligible_groups("p1", e["clock"].now(), "q", 3) if r["group_id"] == "g0"], [])
        self.assertIn("g0", [r["group_id"] for r in e["db"].rejected_list()])


class T05_session_expired(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["w"].page_state = "login"
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["w"].post_clicks, 0)
        self.assertNotIn("password", " ".join(e["be"].typed_texts).lower())   # never auto-logs-in
        # same for blocked / checkpoint -> 24h cooldown
        for st in ("blocked", "checkpoint"):
            e["w"].page_state = st
            with self.assertRaises(StopRun) as c:
                e["d"].share_one("p1", "p1-d", "g1")
            self.assertEqual(c.exception.cooldown_hours, 24)


class T06_network_drop(unittest.TestCase):
    def test(self):
        calls = {"n": 0}
        def http(url, headers, body):
            calls["n"] += 1
            raise ConnectionError("offline")
        db = DB(":memory:"); s = Settings(); clock = Clock()
        v = GeminiVision(db, s, lambda: "AIzaFAKEKEYFAKEKEYFAKEKEYFAKE", http=http, clock=clock.now, sleep=clock.sleep)
        with self.assertRaises(VisionUnavailable):
            v.ask(b"x", "t")
        # 3.3.17: a network error / timeout is tried ONCE per model (a second try on the same model only costs another timeout), never a hot loop
        self.assertEqual(calls["n"], len(s.models))


class T07_crash_mid_group(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["w"].crash_on_post_click = True
        with self.assertRaises(CrashNow):
            e["d"].share_one("p1", "p1-d", "g0")
        rec = e["db"].recover_crashed()
        self.assertEqual(rec, ["g0"])
        row = e["db"].c.execute("SELECT status FROM shares WHERE group_id='g0'").fetchone()
        self.assertEqual(row["status"], "unknown")
        # restart: the group is NOT shared again today (nor inside the rotation window)
        e["w"].crash_on_post_click = False
        e["d"].last_share_end = 0
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(e["w"].post_clicks, 1)


class T08_same_group_twice_a_day(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        e["db"].c.execute("UPDATE groups SET last_posted_at=NULL WHERE group_id='g0'"); e["db"].c.commit()  # even if rotation were bypassed
        self.assertEqual(e["d"].share_one("p1", "p1-d2", "g0"), "skipped")
        self.assertEqual(e["w"].post_clicks, 1)
        plan = plan_day(e["db"], ["p1"], day_of(e["clock"]), 0, e["clock"].now(), random.Random(1))
        self.assertTrue(all("g0" not in p["groups"] for p in plan))


class T09_short_list_cuts_volume(unittest.TestCase):
    def test(self):
        db = DB(":memory:")
        db.import_groups([{"group_id": f"g{i}", "page_id": "p1", "name": f"N{i}"} for i in range(40)])
        rng = random.Random(3)
        now = 1_780_000_000.0
        seen = {}
        for d in range(9):
            day = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
            plan = plan_day(db, ["p1"], day, 20, now, rng, ramp=lambda i: (1, (12, 16)))
            for p in plan:
                for g in p["groups"]:
                    if g in seen:
                        self.assertGreaterEqual(now - seen[g], 3 * 86400 - 3600, "rotation rule broken")
                    seen[g] = now
                    db.add_share(now, day, "p1", p["post_id"], g, "posted", "s")
                    db.record_posted(g, now)
            now += 86400
        self.assertEqual(len(seen), 40)


class T10_statistics(unittest.TestCase):
    def test(self):
        rng = random.Random(11)
        counts, caps, gaps, brks = [], [], [], []
        db = DB(":memory:")
        for d in range(100):
            for _ in range(10):
                counts.append(rng.randint(12, 18))
            for _ in range(15):
                t, h = make_caption(db, f"day{d}", [f"v{i}" for i in range(60)], rng)
                caps.append((d, h))
            gaps += [lognormal_gap(rng, 35, 120, 70) for _ in range(20)]
            brks += [skewed_break(rng, 10, 30, 12) for _ in range(20)]
        self.assertGreater(len(set(counts)), 5)
        self.assertFalse(any(c == 20 for c in [rng.randint(18, 27) for _ in range(1)] if False))
        self.assertEqual(len(caps), len(set(caps)))                    # unique per day
        self.assertGreater(statistics.pstdev(gaps) / statistics.mean(gaps), 0.15)   # no fixed cadence
        self.assertTrue(all(35 <= g <= 120 for g in gaps))
        self.assertTrue(all(10 <= b <= 30 for b in brks))
        self.assertLess(statistics.median(brks), 16)                   # skewed toward ~12
        # windows: 3-4 h total, never the same starts two days in a row
        prev = []
        for _ in range(60):
            w = make_windows(rng, prev_starts=prev)
            tot = sum(x[1] for x in w) / 60
            self.assertTrue(2.9 <= tot <= 4.1, tot)
            self.assertTrue(all(w[i][0] + w[i][1] < w[i + 1][0] for i in range(len(w) - 1)))
            self.assertTrue(all(9 * 60 <= x[0] and x[0] + x[1] <= 22.5 * 60 + 1 for x in w))
            prev = [x[0] for x in w]
        # profiles: never one of the last 5, params stay in bounds, consecutive days differ
        recent = []
        pr = None
        for _ in range(200):
            p = pick_profile(recent, rng)
            self.assertNotIn(p, recent[:5] if len(PROFILES) > 5 else recent[:1])
            prm = build_params(p, rng, pr)
            for k, v in prm.items():
                self.assertTrue(BOUNDS[k][0] <= v <= BOUNDS[k][1], (k, v))
            if pr:
                self.assertNotEqual(prm, pr)
            recent.insert(0, p); pr = prm


class T11_lock_sleep(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["w"].locked_polls = 6
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertGreater(e["w"].post_clicks, 0)
        e2 = make_env(NAMES[:3])
        e2["w"].locked_polls = 10 ** 6                       # locked forever
        with self.assertRaises(StopRun):
            e2["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e2["be"].moves, 0)                  # clicked nothing while locked


class T12_identical_names(unittest.TestCase):
    def test(self):
        e = make_env(["Same Name", "Same Name", "Other"])
        self.assertEqual(e["db"].group("g0")["status"], "ambiguous")
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(e["w"].post_clicks, 0)


class T13_pending(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["w"].outcome["Group 0 Bags"] = "pending"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "pending")
        self.assertEqual(e["db"].group("g0")["status"], "pending")
        self.assertEqual(e["db"].eligible_groups("p1", e["clock"].now() + 9 * 86400, "z", 3)[0]["group_id"] != "g0", True)
        e["db"].resolve_pending("g0", "posted", e["clock"].now(), 7)
        self.assertEqual(e["db"].group("g0")["status"], "active")
        self.assertEqual(len(e["db"].accepted_list()), 1)


class T14_source_post_deleted(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:4])
        e["w"].post_deleted = True
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g1"), "skipped")   # next groups of the dead post skip without trying
        self.assertEqual(e["w"].post_clicks, 0)


class T15_vision_down(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["w"].vision_down = True
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["be"].moves, 0)
        # model chain: 429 on the first model -> next model; both quotas used -> stops
        seq = []
        def http(url, headers, body):
            m = url.split("/models/")[1].split(":")[0]
            seq.append(m)
            if m == "gemini-3.5-flash-lite":
                return 429, "{}"
            ok = {"candidates": [{"content": {"parts": [{"text": '{"found":true,"x":5,"y":6,"confidence":0.9,"page_state":"normal"}'}]}}]}
            return 200, json.dumps(ok)
        db = DB(":memory:"); s = Settings(); c = Clock()
        v = GeminiVision(db, s, lambda: "k", http=http, clock=c.now, sleep=c.sleep)
        r = v.ask(b"x", "t")
        self.assertEqual(r["model"], "gemini-3.1-flash-lite")
        self.assertEqual(seq[0], "gemini-3.5-flash-lite")
        r = v.ask(b"x", "t")                       # first model stays skipped the rest of the day
        self.assertEqual(seq[-1], "gemini-3.1-flash-lite")
        self.assertEqual(seq.count("gemini-3.5-flash-lite"), 1)
        # 80% of the daily quota switches models BEFORE failing
        db2 = DB(":memory:"); v2 = GeminiVision(db2, s, lambda: "k", http=http, clock=c.now, sleep=c.sleep)
        day = v2.qday()
        for _ in range(int(500 * 0.8)):
            db2.quota_inc(day, "gemini-3.5-flash-lite#k0")
        seq.clear(); v2.ask(b"x", "t")
        self.assertEqual(seq[0], "gemini-3.1-flash-lite")
        # everything exhausted -> stop, never blind
        for m in s.models:
            for _ in range(int(m["rpd"] * 0.8)):
                db2.quota_inc(day, m["id"] + "#k0")
        with self.assertRaises(VisionUnavailable):
            v2.ask(b"x", "t")


class T15b_vision_robustness(unittest.TestCase):
    def test_bad_json_and_second_key_and_reprobe(self):
        s = Settings(); c = Clock()
        good = {"candidates": [{"content": {"parts": [{"text": '{"found":true,"x":"500","y":600,"confidence":"0.9","page_state":"normal"}'}]}}]}
        # strings are coerced, never crash
        db = DB(":memory:"); v = GeminiVision(db, s, lambda: "k", http=lambda u, h, b: (200, json.dumps(good)), clock=c.now, sleep=c.sleep)
        r = v.ask(b"x", "t"); self.assertEqual((r["x"], r["y"], r["confidence"]), (500, 600, 0.9))
        # off-grid coordinates are rejected, not clicked
        bad = {"candidates": [{"content": {"parts": [{"text": '{"found":true,"x":5000,"y":1,"confidence":0.9}'}]}}]}
        v2 = GeminiVision(DB(":memory:"), s, lambda: "k", http=lambda u, h, b: (200, json.dumps(bad)), clock=c.now, sleep=c.sleep)
        with self.assertRaises(VisionUnavailable):
            v2.ask(b"x", "t")
        # second key (separate project) takes over when the first is rate limited on every model
        seen = []
        def http(url, headers, body):
            seen.append(headers["x-goog-api-key"])
            return (429, "{}") if headers["x-goog-api-key"] == "A" else (200, json.dumps(good))
        v3 = GeminiVision(DB(":memory:"), s, lambda: ["A", "B"], http=http, clock=c.now, sleep=c.sleep)
        v3.ask(b"x", "t"); self.assertIn("B", seen)
        # a model that failed twice is re-probed after the cooldown (not out all day)
        flaky = {"n": 0}
        def http2(url, headers, body):
            flaky["n"] += 1
            return (500, "x") if flaky["n"] <= 2 else (200, json.dumps(good))
        v4 = GeminiVision(DB(":memory:"), s, lambda: "k", http=http2, clock=c.now, sleep=c.sleep)
        v4.ask(b"x", "t")                                   # first model fails twice, second model answers
        c.sleep(3700)
        v4.ask(b"x", "t")
        self.assertEqual(v4.failures.get("gemini-3.5-flash-lite#k0"), None)


class T16_ui_changed(unittest.TestCase):
    def test(self):
        # the whole layout differs from calibration: stop BEFORE any click, screenshot saved for review
        e = make_env(NAMES[:3])
        e["w"].layout_shift = True
        with self.assertRaises(StopRun) as c:
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertIn("screen changed", c.exception.reason)
        self.assertEqual(e["be"].moves, 1)                                      # only the vision-located Share click; the next calibrated box stops it
        self.assertEqual(e["w"].steps, ["share"])
        self.assertEqual(e["w"].post_clicks, 0)
        self.assertTrue(os.listdir(os.path.join(e["mon"].dir, "shots")))        # screenshot saved for review
        # low confidence on the final نشر check is a skip, nothing posted
        e2 = make_env(NAMES[:3])
        orig = e2["vis"].ask
        from fbshare import driver as D
        e2["vis"].ask = lambda j, t: {**orig(j, t), "confidence": 0.3} if t == D.T_FINAL else orig(j, t)
        self.assertEqual(e2["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e2["w"].post_clicks, 0)


class T17_already_shared(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["db"].add_share(e["clock"].now(), day_of(e["clock"]), "p1", "p1-d", "g0", "posted", "manual")
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(e["w"].post_clicks, 0)


class T18_window_moved(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["w"].move_rect_after_n_calls = 2          # window moves between a screenshot and its click
        st = e["d"].share_one("p1", "p1-d", "g0")
        self.assertIn(st, ("posted", "failed"))
        # the click after a move was taken from a NEW screenshot, never the stale one
        self.assertEqual(e["w"].rect, (50, 40, 1200, 900))
        self.assertEqual(getattr(e["be"], "stale_clicks", 0), 0)     # no click ever used a stale screenshot
        self.assertEqual(e["w"].posted_log.count("Group 0 Bags"), 1 if st == "posted" else 0)


class T18b_window_moved_before_click(unittest.TestCase):
    def test(self):
        for n in (2, 3, 4, 5, 6, 7, 8):
            e = make_env(NAMES[:3])
            e["w"].move_on_vision_call = n
            e["d"].share_one("p1", "p1-d", "g0")
            self.assertEqual(getattr(e["be"], "stale_clicks", 0), 0, f"stale click when window moved at call {n}")


class T23_chrome_not_active(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["w"].chrome_inactive = True
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["be"].moves, 0)               # never clicks when Chrome is not the active window


class T24_unclear_after_post_click(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        orig = e["vis"].ask
        def odd(j, t):
            r = orig(j, t)
            if t.startswith("After posting"):
                r["page_state"] = "rules_popup"          # nonsense right after the click
            return r
        e["vis"].ask = odd
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "unknown")
        self.assertEqual(e["w"].post_clicks, 1)
        e["d"].last_share_end = 0
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")   # never retried
        self.assertEqual(e["w"].post_clicks, 1)


class T25_stop_after_post_click(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        orig = e["vis"].ask
        def lo(j, t):
            r = orig(j, t)
            if t.startswith("After posting"):
                r["page_state"] = "session_expired"
            return r
        e["vis"].ask = lo
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["db"].c.execute("SELECT status FROM shares WHERE group_id='g0'").fetchone()["status"], "unknown")
        self.assertEqual(e["db"].eligible_groups("p1", e["clock"].now() + 3600, "later", 3) and "g0" in [r["group_id"] for r in e["db"].eligible_groups("p1", e["clock"].now() + 3600, "later", 3)], False)


class T26_more(unittest.TestCase):
    def test_arabic_names_normalised(self):
        from fbshare.db import norm_name
        self.assertEqual(norm_name("جروب الموضة ـ ٢٠٢٤"), norm_name("جروب الموضة 2024"))
        self.assertEqual(norm_name("مَجْمُوعَة"), norm_name("مجموعة"))
        self.assertNotEqual(norm_name("Cairo Bags"), norm_name("Cairo Bags Market"))     # letters still matter

    def test_dry_run_does_not_block_live(self):
        e = make_env(NAMES[:3], dry_run=True)
        e["d"].share_one("p1", "p1-d", "g0")
        e["s"].dry_run = False
        e["d"].last_share_end = 0
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")

    def test_guard_at_post_button(self):
        e = make_env(NAMES[:3], page_names={"p1": "My Page"}, identity="My Page")
        orig = e["vis"].ask
        def swap(j, t):
            from fbshare import driver as D
            if t == D.T_FINAL:
                e["w"].identity = "Some Other Page"       # posting identity changed after the earlier guard
            return orig(j, t)
        e["vis"].ask = swap
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["w"].post_clicks, 0)

    def test_unexpected_error_stops_cleanly(self):
        e = make_env(NAMES[:3])
        e["be"].move_click = lambda *a, **k: (_ for _ in ()).throw(OSError("boom"))
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")

    def test_caption_exhaustion_skips_not_crashes(self):
        e = make_env(NAMES[:3])
        e["d"].captions = {"p1": ["same"]}
        for i in range(60):
            e["db"].caption_add(day_of(e["clock"]), f"h{i}", f"x{i}")
        orig = __import__("fbshare.driver", fromlist=["x"]).make_caption
        import fbshare.driver as drv
        drv.make_caption = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("out"))
        try:
            self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        finally:
            drv.make_caption = orig

    def test_config_validation_and_ramp_and_pending(self):
        from fbshare.main import validate_config
        e = make_env(NAMES[:4])
        self.assertEqual(len(validate_config({"post_urls": {}, "captions": {}}, e["db"])), 3)      # URL, caption, identity name
        self.assertEqual(validate_config({"post_urls": {"p1": "https://x"}, "captions": {"p1": [str(i) for i in range(10)]}, "page_names": {"p1": "My Page"}}, e["db"]), [])
        self.assertEqual(e["db"].live_days(), 0)
        e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["db"].live_days(), 1)

    def test_near_duplicate_caption_blocked(self):
        db = DB(":memory:"); rng = random.Random(1)
        db.caption_add("d", "h", "شنطة جديدة وصلت عندنا تعالوا شوفوها")
        t, h = make_caption(db, "d", ["شنطة جديدة وصلت عندنا تعالوا شوفوها", "موديل مختلف تماما متاح دلوقتي بالألوان"], rng)
        self.assertIn("موديل", t)


class T19_caption_collision(unittest.TestCase):
    def test(self):
        db = DB(":memory:")
        rng = random.Random(5)
        got = {make_caption(db, "d", ["a", "b", "c"], rng)[1] for _ in range(6)}
        self.assertEqual(len(got), 6)
        with self.assertRaises(RuntimeError):
            for _ in range(500):
                make_caption(db, "d", ["only", "only"], rng, max_tries=50)       # 2+ phrasings: uniqueness is enforced and can run out
        for _ in range(5):
            make_caption(db, "d", ["only"], rng)                                  # ONE fixed caption: verbatim, never runs out


class T20_end_of_day_cutoff(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:10])
        d = e["d"]
        d.hard_end = e["clock"].now() + 100
        sess = [("p1", "p1-d", f"g{i}") for i in range(8)]
        with self.assertRaises(StopRun):
            d.run_session(sess)
        rows = e["db"].c.execute("SELECT status FROM shares").fetchall()
        self.assertTrue(all(r["status"] in ("posted", "skipped") for r in rows))   # no half-finished group
        self.assertEqual(e["db"].c.execute("SELECT COUNT(*) n FROM shares WHERE status='attempting'").fetchone()["n"], 0)


class T21_single_click(unittest.TestCase):
    def test(self):
        e = make_env(NAMES[:3])
        e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["w"].post_clicks, 1)
        e["w"].default_outcome = "weird"          # unclear confirmation -> unknown, never a 2nd click
        e["d"].last_share_end = 0
        st = e["d"].share_one("p1", "p1-d", "g1")
        self.assertIn(st, ("unknown", "posted"))
        self.assertEqual(e["w"].post_clicks, 2)


class T22_extras(unittest.TestCase):
    def test_dry_run_never_posts(self):
        e = make_env(NAMES[:3], dry_run=True)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "dry_run")
        self.assertEqual(e["w"].post_clicks, 0)

    def test_human_pace_min_gap(self):
        e = make_env(NAMES[:6])
        t0 = e["clock"].now()
        for i in range(5):
            e["d"].share_one("p1", "p1-d", f"g{i}")
        self.assertGreaterEqual((e["clock"].now() - t0) / 4, 30)

    def test_bezier_and_mapping(self):
        rng = random.Random(2)
        a = bezier_path((0, 0), (500, 300), rng)
        b = bezier_path((0, 0), (500, 300), rng)
        self.assertEqual((a[-1][0], a[-1][1]), (500, 300))
        self.assertNotEqual(a[:5], b[:5])
        xs = [p[0] for p in a]
        self.assertTrue(len(a) > 20)
        self.assertEqual(map_point(480, 270, 0.5, (100, 50)), (1060.0, 590.0))
        # Gemini 0-1000 grid on a 960x540 crop of a 1920x1080 window at offset (100, 50)
        self.assertEqual(map_norm(500, 500, (960, 540), 0.5, (100, 50)), (1060.0, 590.0))
        self.assertEqual(map_norm(0, 0, (960, 540), 0.5, (100, 50)), (100.0, 50.0))
        self.assertEqual(map_norm(1000, 1000, (960, 540), 0.5, (100, 50)), (2020.0, 1130.0))

    def test_key_not_logged(self):
        e = make_env(NAMES[:2])
        e["mon"].log(event="x", detail="key AIzaSyA1234567890123456789012345 leaked")
        txt = open(os.path.join(e["mon"].dir, os.listdir(e["mon"].dir)[0]) if False else
                   [os.path.join(e["mon"].dir, f) for f in os.listdir(e["mon"].dir) if f.endswith(".jsonl")][0]).read()
        self.assertNotIn("AIzaSy", txt)

    def test_secret_roundtrip(self):
        p = "/tmp/_k_test"
        os.environ.pop("GEMINI_API_KEY", None)
        secrets_store.save_key("AIzaTESTKEY", p)
        self.assertEqual(secrets_store.load_key(p), "AIzaTESTKEY")
        self.assertNotIn(b"AIzaTESTKEY", open(p, "rb").read())
        os.remove(p)

    def test_rpm_limiter(self):
        c = Clock()
        rl = RateLimiter(9, clock=c.now, sleep=c.sleep)
        t0 = c.now()
        for _ in range(27):
            rl.wait()
        self.assertGreaterEqual(c.now() - t0, 100)       # 27 calls need >= 2 full minutes at 9/min

    def test_monitor_sampling_and_cap(self):
        e = make_env(NAMES[:2])
        m = e["mon"]
        saved = [m.decision_shot(b"x" * 1000, "t") for _ in range(100)]
        self.assertEqual(len([s for s in saved if s]), 10)
        self.assertIsNone(m.decision_shot(b"x", "t", has_banner=True))
        self.assertIsNotNone(m.decision_shot(b"x", "t", failure=True))




class T26_review2_fixes(unittest.TestCase):
    def test_emoji_name_matches(self):
        from fbshare.db import norm_name
        self.assertEqual(norm_name("بنات القاهرة♥️ 🎀"), norm_name("بنات القاهرة"))
        self.assertNotEqual(norm_name("Cairo Bags"), norm_name("Cairo Bags Market"))
        self.assertNotEqual(norm_name("جروب 1"), norm_name("جروب 2"))

    def test_not_posted_is_unknown(self):
        e = make_env(NAMES[:2])
        e["w"].default_outcome = "not posted"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "unknown")


class T27_page_identity(unittest.TestCase):
    PN = {"p1": "My Bag Page"}

    def test_already_page(self):
        e = make_env(NAMES[:2], page_names=self.PN, identity="My Bag Page")
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["w"].post_clicks, 1)

    def test_switch_from_personal(self):
        e = make_env(NAMES[:2], page_names=self.PN, identity="Ahmed Personal")
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["w"].identity, "My Bag Page")

    def test_cannot_switch_never_posts(self):
        e = make_env(NAMES[:5], page_names=self.PN, identity="Ahmed Personal")
        e["w"].can_switch = False
        for i in range(3):                                               # fails three times, keeps trying
            self.assertEqual(e["d"].share_one("p1", "p1-d", f"g{i}"), "failed")
            e["d"].last_share_end = 0
        with self.assertRaises(StopRun):                                 # stops only on the fourth consecutive failure
            e["d"].share_one("p1", "p1-d", "g3")
        self.assertEqual(e["w"].post_clicks, 0)          # never posted as the personal profile

    def test_personal_mode_unchanged(self):
        e = make_env(NAMES[:2])
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")


class T28_jitter_speed_break(unittest.TestCase):
    def test_relative_jitter(self):
        from fbshare.human import click_jitter
        rng = random.Random(3)
        big = [click_jitter({"w": 300, "h": 100}, (960, 540), 1.0, rng) for _ in range(2000)]   # 288x54 px element
        self.assertTrue(max(abs(d[0]) for d in big) > 10)                 # wider than the old fixed 3 px
        self.assertTrue(all(abs(d[0]) <= 0.35 * 288 + 1e-6 and abs(d[1]) <= 0.35 * 54 + 1e-6 for d in big))   # always inside the element
        small = [click_jitter({}, (960, 540), 1.0, rng) for _ in range(500)]                    # no size -> small fixed jitter
        self.assertTrue(statistics.pstdev(d[0] for d in small) < 4)

    def test_parse_size_validation(self):
        from fbshare.vision import parse_json
        self.assertNotIn("w", parse_json('{"found":true,"x":1,"y":2,"w":5000,"confidence":1}'))
        self.assertEqual(parse_json('{"found":true,"x":1,"y":2,"w":80,"h":40,"confidence":1}')["w"], 80)

    def test_speed_profiles_vary(self):
        rng = random.Random(5)
        peaks = set()
        for _ in range(60):
            path = bezier_path((0, 0), (800, 300), rng, 1.0, 1.0, 0.0)
            self.assertEqual(path[-1][:2], (800, 300))                    # still ends exactly on the target
            dts = [p[2] for p in path]
            peaks.add(dts.index(min(dts[3:-3])) * 4 // len(dts))
        self.assertTrue(len(peaks) >= 2)

    def test_break_never_crosses_window(self):
        e = make_env(NAMES[:12])
        d, clock = e["d"], e["clock"]
        sess = [[("p1", "p1-d", f"g{i}") for i in range(j, j + 3)] for j in (0, 3, 6, 9)]
        end = clock.now() + 600                                           # a 10 minute window
        left = d.run_window(sess, end)
        self.assertLessEqual(clock.now(), end + 400)                      # never sleeps a break past the end (only the last share's tail)
        self.assertTrue(len(left) >= 1)
    def test_switch_row_not_found_stops_after_four(self):
        e = make_env(NAMES[:5], page_names={"p1": "My Bag Page"}, identity="Ahmed Personal")
        e["w"].no_switch_row = True
        for i in range(3):
            self.assertEqual(e["d"].share_one("p1", "p1-d", f"g{i}"), "failed")
            e["d"].last_share_end = 0
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g3")
        self.assertEqual(e["w"].post_clicks, 0)


class T29_separator_names(unittest.TestCase):
    def test(self):
        from fbshare.db import norm_name
        self.assertEqual(norm_name("شنطتي | My Bag"), norm_name("شنطتي - My Bag"))
        self.assertNotEqual(norm_name("شنطتي | My Bag"), norm_name("خطوة | Khatwa"))


class T30_calibrated_flow(unittest.TestCase):
    def test_step_order_and_boxes(self):
        e = make_env(NAMES[:3])
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["w"].steps, ["share", "search", "result1", "next", "caption", "post"])
        self.assertEqual(getattr(e["be"], "stale_clicks", 0), 0)

    def test_conditional_menu(self):
        e = make_env(NAMES[:3], has_menu=True)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["w"].steps[:2], ["share", "menu_group"])
        # menu shown but menu_group never calibrated -> stop, nothing posted
        e2 = make_env(NAMES[:3], has_menu=False)
        e2["w"].has_menu = True
        with self.assertRaises(StopRun):
            e2["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e2["w"].post_clicks, 0)

    def test_next_disabled_never_clicked(self):
        e = make_env(NAMES[:3])
        e["w"].next_enabled = False
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertNotIn("next", e["w"].steps)
        self.assertEqual(e["w"].post_clicks, 0)

    def test_no_next_step(self):
        e = make_env(NAMES[:3], has_next=False)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertNotIn("next", e["w"].steps)
        # calibrated next but the screen has none (composer opens straight away) -> read says absent -> no click on next,
        # the composer/identity checks decide
        e2 = make_env(NAMES[:3], has_next=True)
        e2["w"].has_next = False
        self.assertEqual(e2["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertNotIn("next", e2["w"].steps)

    def test_first_result_two_looks_must_agree(self):
        e = make_env(["Cairo Bags", "Cairo Bags Market"])
        e["w"].flip_second_look = True
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["w"].post_clicks, 0)
        self.assertNotIn("result1", e["w"].steps)

    def test_composer_without_group_name_is_fine(self):
        from fbshare import driver as D
        self.assertFalse(hasattr(D, "T_DEST"))
        for t in (D.T_PREVIEW, D.T_FINAL, D.T_WHO):
            self.assertNotIn("GROUP NAME", t)
        for t in (D.T_MENU_OR_PICKER, D.T_PICKER):
            self.assertIn("مشاركة في مجموعة", t)
        self.assertIn("إنشاء منشور", D.T_PREVIEW)
        self.assertIn("إنشاء منشور", D.T_OVERLAY)
        self.assertIn("مشاركة في مجموعة", D.T_OVERLAY)

    def test_screen_changes_midway_stops(self):
        from fbshare import driver as D
        for trigger in (D.T_FIRST_RESULT, D.T_NEXT, D.T_PREVIEW):
            e = make_env(NAMES[:3])
            orig = e["vis"].ask
            def shift(j, t, orig=orig, e=e, trigger=trigger):
                r = orig(j, t)
                if t == trigger:
                    e["w"].layout_shift = True
                return r
            e["vis"].ask = shift
            with self.assertRaises(StopRun):
                e["d"].share_one("p1", "p1-d", "g0")
            self.assertEqual(e["w"].post_clicks, 0)

    def test_window_size_mismatch_stops(self):
        e = make_env(NAMES[:3])
        e["w"].rect = (0, 0, 1000, 800)
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["be"].moves, 0)

    def test_no_calibration_stops(self):
        e = make_env(NAMES[:3])
        e["d"].calib = None
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["be"].moves, 0)

    def test_click_points_random_inside_box(self):
        cal = sim_calibration()
        rng = random.Random(4)
        pts = [cal.pick("share", rng) for _ in range(3000)]
        bx, by, bw, bh = cal.box("share")
        self.assertTrue(all(bx <= x <= bx + bw and by <= y <= by + bh for x, y in pts))
        self.assertGreater(max(x for x, _ in pts) - min(x for x, _ in pts), 0.5 * bw)    # spread over the box
        self.assertGreater(len({round(x, 1) for x, _ in pts}), 300)                      # never one fixed pixel

    def test_dry_run_screenshots_every_step(self):
        e = make_env(NAMES[:3], dry_run=True)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "dry_run")
        self.assertEqual(e["w"].post_clicks, 0)
        self.assertGreaterEqual(len(e["be"].step_shots), 7)                  # one per step, plus the final
        self.assertTrue(any("final_before_post" in x for x in e["be"].step_shots))
        e["s"].dry_run = False
        e["d"].last_share_end = 0
        e["be"].step_shots.clear()
        e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["be"].step_shots, [])                             # live runs save no review shots


class T31_truncated_names(unittest.TestCase):
    A, B = "Wholesale Bags Egypt", "Wholesale Bags Egypt Market"

    def run_case(self, names, plan_idx, cut):
        e = make_env(names)
        e["w"].truncate_len = cut
        st = e["d"].share_one("p1", "p1-d", f"g{plan_idx}")
        return st, e

    def test_unique_long_prefix_accepted(self):
        st, e = self.run_case(["Wholesale Bags Egypt", "Cairo Handmade Leather Bags"], 0, 14)
        self.assertEqual(st, "posted")                        # shown "Wholesale Bags..." (>=10 chars, only one group starts with it)

    def test_ambiguous_prefix_rejected(self):
        st, e = self.run_case([self.A, self.B], 0, 16)
        self.assertEqual(st, "failed")
        self.assertEqual(e["w"].post_clicks, 0)

    def test_sabotage_uniqueness_check_must_matter(self):
        # mirror of the sabotage check: if the uniqueness condition is removed, the ambiguous case would WRONGLY post
        from fbshare.db import DB as _DB
        orig = _DB.count_prefix
        _DB.count_prefix = lambda self, page, pre: 1
        try:
            st, e = self.run_case([self.A, self.B], 0, 16)
        finally:
            _DB.count_prefix = orig
        self.assertEqual(st, "posted")                        # sabotaged build posts -> the real test above would catch it

    def test_short_prefix_and_no_ellipsis_rejected(self):
        st, e = self.run_case(["Wholesale Bags Egypt", "Cairo Handmade Leather Bags"], 0, 8)       # "Wholesal..." = 8 chars
        self.assertEqual(st, "failed")
        e = make_env(["Wholesale Bags Egypt", "Cairo Handmade Leather Bags"])
        g = e["db"].group("g0")
        self.assertFalse(e["d"].names_match("Wholesale Bags", g))                    # cut name WITHOUT ellipsis
        self.assertFalse(e["d"].names_match("Wholesale Bags Egy", g))
        self.assertTrue(e["d"].names_match("Wholesale Bags Egypt", g))
        self.assertTrue(e["d"].names_match("Wholesale Bags E\u2026", g))
        self.assertTrue(e["d"].names_match("Wholesale Bags E...", g))
        self.assertTrue(e["d"].names_match("Wholesale B...", g))                     # 11 chars, unique prefix -> accepted
        self.assertFalse(e["d"].names_match("Wholesale ...", g))                     # 9 chars -> rejected
        self.assertFalse(e["d"].names_match("Wholesal\u2026", g))                     # < 10

    def test_ellipsis_never_equals_a_shorter_planned_name(self):
        e = make_env([self.A, self.B])
        g = e["db"].group("g0")
        self.assertFalse(e["d"].names_match("Wholesale Bags Egypt...", g))           # could be the longer group cut off


class T32_calibrate_command(unittest.TestCase):
    class FakeBE:
        def __init__(self, positions, rects=None):
            self.positions, self.rects = list(positions), rects
            self.i = 0
        def position(self):
            return self.positions.pop(0)
        def chrome_rect_any(self):
            return (0, 0, 1280, 720)
        def region_signature(self, x, y, w, h):
            return [50] * 16

    def corners(self):
        # share, search, result1, caption, post need boxes; menu_group and next are skipped
        out = []
        for i, name in enumerate(["share", "search", "result1", "caption", "post"]):
            out += [(100, 100 + 60 * i), (180, 130 + 60 * i)]
        return out

    def test_full_calibration_roundtrip(self):
        from fbshare.calibration import run_calibrate, Calibration
        answers = iter(["نعم",
                        "", "",          # share corners
                        "s",             # menu_group skipped (answer to the first corner prompt)
                        "", "",          # search
                        "", "",          # result1
                        "s",             # next skipped
                        "", "",          # caption
                        "", ""])         # post
        path = "/tmp/_cal_test.json"
        if os.path.exists(path):
            os.remove(path)
        cal = run_calibrate(self.FakeBE(self.corners()), path, ask=lambda m: next(answers), sleep=lambda s: None, out=lambda *a: None)
        self.assertIsNotNone(cal)
        c2 = Calibration.load(path)
        self.assertEqual(c2.data["window"], {"w": 1280, "h": 720})
        self.assertTrue(c2.has("share") and c2.has("post") and not c2.has("menu_group") and not c2.has("next"))
        self.assertEqual(c2.box("share"), (100, 100, 80, 30))
        self.assertFalse(c2.check_pixels("result1"))
        c2.check_window((10, 10, 1280, 720))
        with self.assertRaises(ValueError):
            c2.check_window((0, 0, 1000, 720))
        os.remove(path)

    def test_zoom_refused_and_tiny_box_repeats(self):
        from fbshare.calibration import run_calibrate
        self.assertIsNone(run_calibrate(self.FakeBE([]), "/tmp/_cal_x.json", ask=lambda m: "لا", sleep=lambda s: None, out=lambda *a: None))
        # first 'share' attempt has two nearly identical corners -> asked again, second attempt accepted
        pos = [(100, 100), (102, 101)] + self.corners()
        answers = iter(["نعم", "", "", "", "", "s", "", "", "", "", "s", "", "", "", ""])
        cal = run_calibrate(self.FakeBE(pos), "/tmp/_cal_y.json", ask=lambda m: next(answers), sleep=lambda s: None, out=lambda *a: None)
        self.assertEqual(cal.box("share")[2:], (80, 30))
        os.remove("/tmp/_cal_y.json")

    def test_live_refused_without_dry_run(self):
        import tempfile
        from fbshare import main as M
        from fbshare.calibration import Calibration
        d = tempfile.mkdtemp()
        old = os.getcwd()
        os.chdir(d)
        try:
            sim_calibration().save("calibration.json")
            with self.assertRaises(SystemExit) as c:
                M.run(live=True)
            self.assertIn("dry run", str(c.exception))
        finally:
            os.chdir(old)

    def test_run_refused_without_calibration(self):
        import tempfile
        from fbshare import main as M
        d = tempfile.mkdtemp()
        old = os.getcwd()
        os.chdir(d)
        try:
            with self.assertRaises(SystemExit) as c:
                M.run(live=False)
            self.assertIn("calibrate", str(c.exception))
        finally:
            os.chdir(old)


class T33_post_never_repeated_to_a_group(unittest.TestCase):
    def test_same_post_url_any_later_day_or_round(self):
        e = make_env(NAMES[:4])
        e["d"].post_urls = {"p1": "https://example/post/777"}
        self.assertEqual(e["d"].share_one("p1", "p1-d1", "g0"), "posted")
        # a later ROUND on a later DAY with a different planned post_id but the SAME real post, after the rotation window
        e["clock"].sleep(30 * 86400)
        e["d"].last_share_end = 0
        self.assertEqual(e["d"].share_one("p1", "p1-d2", "g0"), "skipped")
        self.assertEqual(e["w"].post_clicks, 1)
        # a different group still gets it, a different post URL still goes to the same group
        self.assertEqual(e["d"].share_one("p1", "p1-d2", "g1"), "posted")
        e["d"].post_urls = {"p1": "https://example/post/888"}
        e["d"].last_share_end = 0
        self.assertEqual(e["d"].share_one("p1", "p1-d3", "g0"), "posted")

    def test_planner_does_not_assign_groups_that_already_have_the_post(self):
        e = make_env(NAMES[:12])
        key = "https://example/post/777"
        for i in range(5):
            e["db"].add_share(e["clock"].now() - 40 * 86400, "old", "p1", "p1-old", f"g{i}", "posted", "s", post_key=key)
        plan = plan_day(e["db"], ["p1"], day_of(e["clock"]), 0, e["clock"].now(), random.Random(1), post_keys={"p1": key})
        assigned = {g for p in plan for g in p["groups"]}
        self.assertTrue(assigned and not (assigned & {f"g{i}" for i in range(5)}))
        plan2 = plan_day(e["db"], ["p1"], day_of(e["clock"]), 0, e["clock"].now(), random.Random(1))   # no key: old behaviour
        self.assertTrue(plan2)

    def test_crash_or_unknown_is_not_repeated_but_rejected_may_retry_by_rule(self):
        e = make_env(NAMES[:3])
        e["d"].post_urls = {"p1": "https://example/post/1"}
        e["db"].add_share(e["clock"].now() - 40 * 86400, "old", "p1", "p1-old", "g0", "unknown", "s", post_key="https://example/post/1")
        self.assertEqual(e["d"].share_one("p1", "p1-new", "g0"), "skipped")
        e["db"].add_share(e["clock"].now() - 40 * 86400, "old", "p1", "p1-old", "g1", "rejected", "s", post_key="https://example/post/1")
        self.assertNotEqual(e["d"].share_one("p1", "p1-new", "g1"), "skipped")      # rejected = not posted; its own 7-day rule applies

    def test_old_database_gets_column(self):
        import sqlite3, tempfile
        path = os.path.join(tempfile.mkdtemp(), "old.sqlite")
        c = sqlite3.connect(path)
        c.executescript("CREATE TABLE shares(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, day TEXT, page_id TEXT, post_id TEXT, group_id TEXT, status TEXT, session_id TEXT, note TEXT, shot TEXT, caption_hash TEXT);")
        c.commit(); c.close()
        db = DB(path)
        db.add_share(1.0, "d", "p1", "x", "g0", "posted", "s", post_key="k")
        self.assertTrue(db.post_already_shared("g0", "p1", "k", "other"))


class T34_self_update(unittest.TestCase):
    def make_root(self, version="1.0.0"):
        import tempfile
        r = tempfile.mkdtemp()
        os.makedirs(os.path.join(r, "fbshare")); os.makedirs(os.path.join(r, "logs"))
        open(os.path.join(r, "VERSION"), "w").write(version + "\n")
        open(os.path.join(r, "fbshare", "__init__.py"), "w").write("")
        open(os.path.join(r, "fbshare", "x.py"), "w").write("V = 1\n")
        for name, body in (("config.json", '{"mine": 1}'), ("calibration.json", '{"cal": 1}'), ("groups.csv", "group_id,page_id,name\n1,p,n\n"),
                           ("fbshare.sqlite", "DBBYTES"), ("logs/a.txt", "old log")):
            open(os.path.join(r, *name.split("/")), "w").write(body)
        return r

    def make_zip(self, version="1.1.0", extra=None, x_body="V = 2\\n".replace("\\n", "\n"), top="repo-main/"):
        import io, zipfile
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr(top + "VERSION", version + "\n")
            for f in ("__init__.py", "main.py", "driver.py"):
                z.writestr(top + "fbshare/" + f, "")
            z.writestr(top + "fbshare/x.py", x_body)
            z.writestr(top + "config.json", '{"EVIL": "overwrite"}')          # must never be written
            z.writestr(top + "calibration.json", "EVIL")
            z.writestr(top + "fbshare.sqlite", "EVIL")
            z.writestr(top + "groups.csv", "EVIL")
            for k, v in (extra or {}).items():
                z.writestr(k, v)
        return b.getvalue()

    def fetcher(self, remote, zipdata, calls):
        def f(url, headers, timeout):
            calls.append(url)
            if url.split("?")[0].endswith("VERSION"):
                if isinstance(remote, Exception):
                    raise remote
                return remote.encode()
            if isinstance(zipdata, Exception):
                raise zipdata
            return zipdata
        return f

    CFG = {"repo": "ahmed/fbshare", "branch": "main", "allow_unsigned": True}

    def snapshot(self, r):
        out = {}
        for d, _, fs in os.walk(r):
            if ".update_backup" in d:
                continue
            for f in fs:
                p = os.path.join(d, f)
                if f == "update.log":
                    continue
                out[os.path.relpath(p, r)] = open(p, "rb").read()
        return out

    def test_newer_version_updates_code_only(self):
        from fbshare import updater
        r = self.make_root()
        before = self.snapshot(r)
        logs = []
        res = updater.maybe_update(r, self.CFG, logs.append, fetch=self.fetcher("1.1.0", self.make_zip(), []))
        self.assertEqual(res, "updated:1.1.0")
        self.assertEqual(open(os.path.join(r, "VERSION")).read().strip(), "1.1.0")
        self.assertEqual(open(os.path.join(r, "fbshare", "x.py")).read(), "V = 2\n")
        for keep in ("config.json", "calibration.json", "groups.csv", "fbshare.sqlite", "logs/a.txt"):
            self.assertEqual(open(os.path.join(r, *keep.split("/")), "rb").read(), before[keep], keep)
        self.assertTrue(os.path.exists(os.path.join(r, ".update_backup", "1.0.0", "fbshare", "x.py")))      # old version kept
        self.assertTrue(any("updated 1.0.0 -> 1.1.0" in l for l in logs))

    def test_same_or_older_version_is_noop(self):
        from fbshare import updater
        for remote in ("1.0.0", "0.9.9"):
            r = self.make_root()
            before = self.snapshot(r)
            calls = []
            self.assertEqual(updater.maybe_update(r, self.CFG, lambda m: None, fetch=self.fetcher(remote, self.make_zip(), calls)), "current")
            self.assertEqual(self.snapshot(r), before)
            self.assertEqual(len(calls), 1)                      # only VERSION was fetched, the zip never downloaded
        self.assertGreater(updater.parse_version("1.10.0"), updater.parse_version("1.9.0"))   # numeric, not text, comparison

    def test_fetch_failure_keeps_running(self):
        from fbshare import updater
        for remote, z in ((OSError("no internet"), None), ("1.1.0", OSError("zip download failed")), ("garbage <html>", None)):
            r = self.make_root()
            before = self.snapshot(r)
            logs = []
            res = updater.maybe_update(r, self.CFG, logs.append, fetch=self.fetcher(remote, z or self.make_zip(), []))
            self.assertEqual(res, "failed")
            self.assertEqual(self.snapshot(r), before)
            self.assertTrue(any("update failed, continuing with current version" in l for l in logs))

    def test_bad_zips_never_install(self):
        from fbshare import updater
        cases = {
            "not a zip": b"this is not a zip",
            "version mismatch": self.make_zip(version="1.5.0"),
            "syntax error": self.make_zip(x_body="def broken(:\n"),
            "path traversal": self.make_zip(extra={"repo-main/../../evil.py": "x"}),
            "missing core files": self.make_zip(top="a/")[:0] or b"PK\x05\x06" + b"\x00" * 18,
        }
        for label, z in cases.items():
            r = self.make_root()
            before = self.snapshot(r)
            res = updater.maybe_update(r, self.CFG, lambda m: None, fetch=self.fetcher("1.1.0", z, []))
            self.assertEqual(res, "failed", label)
            self.assertEqual(self.snapshot(r), before, label)

    def test_copy_error_rolls_back(self):
        from fbshare import updater
        r = self.make_root()
        before = self.snapshot(r)
        orig = updater.shutil.copy2
        n = {"i": 0}
        def flaky(src, dst, *a, **k):
            if os.path.abspath(dst).startswith(os.path.abspath(r)) and ".update_backup" not in dst:
                n["i"] += 1
                if n["i"] == 3:
                    raise OSError("disk full")
            return orig(src, dst, *a, **k)
        updater.shutil.copy2 = flaky
        try:
            res = updater.maybe_update(r, self.CFG, lambda m: None, fetch=self.fetcher("1.1.0", self.make_zip(), []))
        finally:
            updater.shutil.copy2 = orig
        self.assertEqual(res, "failed")
        self.assertEqual(self.snapshot(r), before)               # exactly the old files again

    def test_disabled_busy_and_urls(self):
        from fbshare import updater
        r = self.make_root()
        calls = []
        self.assertEqual(updater.maybe_update(r, None, lambda m: None, fetch=self.fetcher("9.0.0", self.make_zip(), calls)), "disabled")
        self.assertEqual(calls, [])
        busy = updater.maybe_update(r, self.CFG, lambda m: None, fetch=self.fetcher("1.1.0", self.make_zip(), calls), lock_ok=lambda: False)
        self.assertEqual(busy, "busy")
        self.assertEqual(len(calls), 1)                          # another run is active: no download, no file touched
        pub = updater.urls({"repo": "a/b", "branch": "main"})
        self.assertIn("api.github.com/repos/a/b/contents/VERSION?ref=main&_=", pub[0])     # 3.3.13: the API, not the lagging CDN
        self.assertIn("api.github.com/repos/a/b/zipball/main", pub[2])
        self.assertNotIn("Authorization", pub[1])
        self.assertIn("raw.githubusercontent.com/a/b/main/VERSION?cb=", updater.raw_urls({"repo": "a/b"})[0])
        priv = updater.urls({"repo": "a/b", "token": "T"})
        self.assertIn("api.github.com", priv[0]); self.assertEqual(priv[1]["Authorization"], "Bearer T")

    def test_only_code_paths_allowed_and_reexec(self):
        from fbshare import updater
        self.assertTrue(updater.allowed("fbshare/driver.py"))
        self.assertTrue(updater.allowed("tests/test_all.py"))
        for p in ("config.json", "calibration.json", "groups.csv", "fbshare.sqlite", "logs/x.py", "fbshare/sub/x.py", "../x.py", "secret.key"):
            self.assertFalse(updater.allowed(p), p)
        seen = {}
        code = updater.reexec("/tmp", ["run", "--live"], call=lambda cmd, **kw: seen.update(cmd=cmd, kw=kw) or 7)
        self.assertEqual(code, 7)
        self.assertEqual(seen["cmd"][-3:], ["fbshare.main", "run", "--live"])
        self.assertEqual(seen["kw"]["env"]["FBSHARE_JUST_UPDATED"], "1")           # the new process does not check again (no loop)


class T35_single_fixed_caption(unittest.TestCase):
    LINE = "محل شنطتي | My Bag - للطلب جملة من أول قطعة لتجار الجملة والأونلاين، وخصم خاص لتجار الجملة والأونلاين https://t.me/example"

    def test_single_caption_verbatim_and_repeatable(self):
        db = DB(":memory:")
        rng = random.Random(1)
        outs = [make_caption(db, "d", [self.LINE], rng)[0] for _ in range(30)]
        self.assertEqual(set(outs), {self.LINE})                        # identical every time, no greeting or emoji added
        # two or more phrasings still vary and stay unique per day
        got = {make_caption(DB(":memory:"), "d", ["a b c", "d e f"], random.Random(i))[0] for i in range(40)}
        self.assertGreater(len(got), 1)

    def test_driver_types_the_exact_line_for_every_group(self):
        e = make_env(NAMES[:4])
        e["d"].captions = {"p1": [self.LINE]}
        for i in range(3):
            e["d"].last_share_end = 0
            self.assertEqual(e["d"].share_one("p1", "p1-d", f"g{i}"), "posted")
        typed = [t for t in e["be"].typed_texts if t.startswith("محل")]
        self.assertEqual(typed, [self.LINE] * 3)

    def test_config_validation_one_caption_and_placeholder(self):
        from fbshare.main import validate_config
        e = make_env(NAMES[:3])
        ok = {"post_urls": {"p1": "https://x"}, "captions": {"p1": [self.LINE]}, "page_names": {"p1": "My Page"}}
        self.assertEqual(validate_config(ok, e["db"], live=True), [])
        self.assertEqual(len(validate_config({"post_urls": {"p1": "https://x"}, "captions": {"p1": []}, "page_names": {"p1": "My Page"}}, e["db"])), 1)
        self.assertEqual(len(validate_config({"post_urls": {"p1": "https://x"}, "captions": {"p1": ["   "]}, "page_names": {"p1": "My Page"}}, e["db"])), 1)
        for ph in ("سطر TELEGRAM_LINK_HERE", "سطر <رابط التليجرام>", "PUT AT LEAST 10 DIFFERENT CAPTION PHRASINGS HERE", "x YOUR_LINK"):
            cfg = {"post_urls": {"p1": "https://x"}, "captions": {"p1": [ph]}, "page_names": {"p1": "My Page"}}
            self.assertEqual(len(validate_config(cfg, e["db"], live=True)), 1, ph)       # live refuses a placeholder
            self.assertEqual(validate_config(cfg, e["db"], live=False), [], ph)          # dry run may continue


class T36_multi_monitor(unittest.TestCase):
    def backend(self, vs=(0, 0, 3840, 1080)):
        from fbshare.human import PyAutoGuiBackend
        be = PyAutoGuiBackend.__new__(PyAutoGuiBackend)        # no pyautogui needed: only the capture helpers are exercised
        be.virtual_screen = lambda: vs
        return be

    def fake_grab(self, color, calls):
        from PIL import Image
        def grab(bbox=None, include_layered_windows=False, all_screens=False, xdisplay=None, **kw):
            calls.append((bbox, all_screens))
            w = (bbox[2] - bbox[0]) if bbox else 100
            h = (bbox[3] - bbox[1]) if bbox else 100
            return Image.new("RGB", (w, h), color)
        return grab

    def test_capture_uses_all_screens_with_virtual_coordinates(self):
        from PIL import ImageGrab
        be = self.backend()
        calls = []
        orig = ImageGrab.grab
        ImageGrab.grab = self.fake_grab((200, 100, 50), calls)
        try:
            sig = be.region_signature(-1900.0, 120.0, 90, 30)            # a box on a monitor LEFT of the primary (negative x)
            be._grab()
        finally:
            ImageGrab.grab = orig
        self.assertEqual(len(sig), 256)
        self.assertEqual(calls[0], ((-1900, 120, -1810, 150), True))        # exact virtual-desktop bbox, all_screens=True
        self.assertEqual(calls[1][1], True)

    def test_black_capture_raises(self):
        from PIL import ImageGrab
        be = self.backend()
        orig = ImageGrab.grab
        ImageGrab.grab = self.fake_grab((0, 0, 0), [])
        try:
            with self.assertRaises(RuntimeError):
                be.region_signature(1920, 100, 90, 30)                   # what a secondary monitor looked like with the old primary-only grab
        finally:
            ImageGrab.grab = orig

    def test_black_capture_stops_the_run_not_a_blind_click(self):
        e = make_env(NAMES[:3])
        e["be"].region_signature = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("black"))
        with self.assertRaises(StopRun) as c:
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertIn("capture problem", c.exception.reason)
        self.assertEqual(e["w"].post_clicks, 0)
        e2 = make_env(NAMES[:3])
        e2["be"].screenshot = lambda: (_ for _ in ()).throw(RuntimeError("black"))
        with self.assertRaises(StopRun):
            e2["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e2["be"].moves, 0)

    def test_window_must_be_inside_virtual_screen(self):
        be = self.backend((0, 0, 3840, 1080))
        be.check_display((1930, 0, 1920, 1080))                                  # on the right-hand monitor: fine
        be.check_display((-8, -8, 1936, 1096))                                   # maximized overhang: within tolerance
        with self.assertRaises(RuntimeError):
            be.check_display((3000, 0, 1920, 1080))                              # sticks out of the desktop
        neg = self.backend((-1920, 0, 3840, 1080))                               # external monitor left of the primary
        neg.check_display((-1920, 0, 1920, 1080))
        with self.assertRaises(RuntimeError):
            neg.check_display((-2500, 0, 1920, 1080))
        e = make_env(NAMES[:3])
        e["w"].outside_screen = True
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["be"].moves, 0)

    def test_dpi_awareness_set_before_pyautogui_and_fallbacks(self):
        import re, types, fbshare.dpi as dpi
        # no module imports pyautogui at import time, and the package __init__ sets awareness first
        pkg = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fbshare")
        for f in os.listdir(pkg):
            if f.endswith(".py"):
                self.assertIsNone(re.search(r"^(import|from)\s+pyautogui", open(os.path.join(pkg, f), encoding="utf-8").read(), re.M), f)
        self.assertIn("dpi.set_per_monitor()", open(os.path.join(pkg, "__init__.py")).read())
        # v2 call first, then the older API, never raises
        import ctypes
        seen = []
        class U:
            def SetProcessDpiAwarenessContext(self, ctx):
                seen.append(("ctx", ctx.value)); return 1
        class S:
            def SetProcessDpiAwareness(self, v):
                seen.append(("shcore", v)); return 0
        class Win: user32, shcore = U(), S()
        old_platform, old_windll = dpi.sys.platform, getattr(ctypes, "windll", None)
        dpi.sys.platform = "win32"; ctypes.windll = Win()
        try:
            self.assertEqual(dpi.set_per_monitor(), "v2")
            self.assertEqual(seen[0], ("ctx", ctypes.c_void_p(-4).value))      # the handle value -4 (PER_MONITOR_AWARE_V2)
            U.SetProcessDpiAwarenessContext = lambda self, ctx: 0
            self.assertEqual(dpi.set_per_monitor(), "v1")
            S.SetProcessDpiAwareness = lambda self, v: (_ for _ in ()).throw(OSError("denied"))
            self.assertEqual(dpi.set_per_monitor(), "none")                       # refused: no crash
        finally:
            dpi.sys.platform = old_platform
            if old_windll is None:
                del ctypes.windll
            else:
                ctypes.windll = old_windll


class T37_review_fixes(unittest.TestCase):
    CAP = {"p1": ["caption line"]}

    def cfg(self, **kw):
        c = {"pages": ["p1"], "post_urls": {"p1": "https://x"}, "captions": self.CAP, "page_names": {"p1": "My Page"}}
        c.update(kw)
        return c

    # 1. identity guard can never silently switch off
    def test_missing_or_misspelled_page_name_fails_fast(self):
        from fbshare.main import validate_config
        e = make_env(NAMES[:3])
        self.assertEqual(validate_config(self.cfg(), e["db"]), [])
        no_names = self.cfg(); del no_names["page_names"]
        self.assertTrue(any("page_names" in x for x in validate_config(no_names, e["db"])))
        self.assertTrue(any("no page_names entry" in x for x in validate_config(self.cfg(page_names={"p1": "  "}), e["db"])))
        typo = validate_config(self.cfg(page_names={"p11": "My Page"}), e["db"])               # misspelled key: p1 has no entry AND p11 is unknown
        self.assertEqual(len(typo), 2)
        self.assertTrue(any("p11" in x for x in typo))
        self.assertEqual(validate_config(self.cfg(page_names={}, personal_profile_pages=["p1"]), e["db"]), [])   # explicit opt-out only
        self.assertTrue(validate_config(self.cfg(personal_profile_pages=["nope"]), e["db"]))

    # 2. --live needs a dry run of the CURRENT calibration
    def test_live_needs_dry_run_for_current_calibration(self):
        from fbshare.main import require_dry_run
        e = make_env(NAMES[:3], dry_run=True)
        with self.assertRaises(SystemExit):
            require_dry_run(e["db"], e["d"].calib)                                         # nothing yet
        e["d"].share_one("p1", "p1-d", "g0")                                                # dry run reaches the final screen
        require_dry_run(e["db"], e["d"].calib)                                              # same calibration: allowed
        other = sim_calibration()
        other.data["points"]["post"]["box"][0] += 5                                         # re-calibrated: boxes differ
        with self.assertRaises(SystemExit) as c:
            require_dry_run(e["db"], other)
        self.assertIn("CURRENT calibration", str(c.exception))
        self.assertEqual(sim_calibration().fingerprint(), sim_calibration().fingerprint())   # stable id
        # a historical dry_run row without the calibration record does not count
        e2 = make_env(NAMES[:3])
        e2["db"].add_share(1.0, "d", "p1", "x", "g0", "dry_run", "s")
        with self.assertRaises(SystemExit):
            require_dry_run(e2["db"], e2["d"].calib)

    # 3. ambiguity is per page
    def test_duplicate_names_ambiguous_only_inside_one_page(self):
        db = DB(":memory:")
        db.import_groups([{"group_id": "a1", "page_id": "p1", "name": "Same Name"},
                          {"group_id": "b1", "page_id": "p2", "name": "Same Name"},        # other page: NOT ambiguous
                          {"group_id": "a2", "page_id": "p1", "name": "same  name!"},      # same page, same normalized name: ambiguous
                          {"group_id": "c1", "page_id": "p1", "name": "Unique"}])
        st = {r["group_id"]: r["status"] for r in db.c.execute("SELECT group_id, status FROM groups")}
        self.assertEqual(st, {"a1": "ambiguous", "a2": "ambiguous", "b1": "active", "c1": "active"})

    # 5. outcome negation, strike reset, gap vs window
    def test_negated_posted_variants_are_unknown(self):
        for txt in ("wasn't posted", "the post couldn't be posted", "could not be posted", "was not posted", "never posted", "unposted", "not posted"):
            e = make_env(NAMES[:2])
            orig = e["vis"].ask
            e["vis"].ask = lambda j, t, orig=orig, txt=txt: {**orig(j, t), "text": txt} if t.startswith("After posting") else orig(j, t)
            self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "unknown", txt)
        e = make_env(NAMES[:2])
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")                    # plain "posted" still works

    def test_success_after_rejection_clears_the_strike(self):
        e = make_env(NAMES[:3])
        e["w"].outcome["Group 0 Bags"] = "declined"
        e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["db"].group("g0")["reject_count"], 1)
        e["clock"].sleep(8 * 86400)
        e["db"].eligible_groups("p1", e["clock"].now(), "z", 3)
        e["w"].outcome["Group 0 Bags"] = "posted"
        e["d"].last_share_end = 0
        self.assertEqual(e["d"].share_one("p1", "p1-d2", "g0"), "posted")
        self.assertEqual(e["db"].group("g0")["reject_count"], 0)                             # strike cleared
        e["db"].record_rejection("g0", e["clock"].now(), 7)
        self.assertEqual(e["db"].group("g0")["status"], "cooldown")                          # a later single rejection is NOT a blacklist
        # a pending result does not clear the strike
        e2 = make_env(NAMES[:3])
        e2["db"].c.execute("UPDATE groups SET reject_count=1 WHERE group_id='g0'"); e2["db"].c.commit()
        e2["db"].record_posted("g0", e2["clock"].now(), pending=True)
        self.assertEqual(e2["db"].group("g0")["reject_count"], 1)
        e2["db"].resolve_pending("g0", "posted", e2["clock"].now(), 7)
        self.assertEqual(e2["db"].group("g0")["reject_count"], 0)

    def test_gap_wait_rechecks_window_end(self):
        e = make_env(NAMES[:3])
        d, clock = e["d"], e["clock"]
        d.last_share_end = clock.now()                      # a gap of >= 30 s is needed
        d.window_end = clock.now() + 5                      # the window closes during that gap
        self.assertEqual(d.share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(e["w"].post_clicks, 0)
        self.assertEqual(e["be"].moves, 0)
        self.assertEqual(e["db"].group("g0")["last_posted_at"], None)                         # stays eligible

    # 4. the file runs all tests when executed directly
    def test_main_block_is_last(self):
        src = open(os.path.abspath(__file__), encoding="utf-8").read()
        self.assertEqual(src.rstrip().splitlines()[-2:], ['if __name__ == "__main__":', '    unittest.main(verbosity=2)'])
        self.assertGreater(src.rindex('if __name__ == "__main__":'), src.rindex("\nclass T"))


class T38_mark_shared(unittest.TestCase):
    def test_manual_share_blocks_only_that_post_for_that_group(self):
        e = make_env(NAMES[:3])
        db, now = e["db"], e["clock"].now()
        day = "2026-12-02"
        self.assertIsNotNone(db.mark_manual_share("g0", "https://post/reel", day, now))
        self.assertIsNone(db.mark_manual_share("g0", "https://post/reel", day, now))        # idempotent
        self.assertTrue(db.post_already_shared("g0", "p1", "https://post/reel", "other-id"))
        self.assertFalse(db.post_already_shared("g0", "p1", "https://post/other", "other-id"))   # other post: free
        self.assertFalse(db.post_already_shared("g1", "p1", "https://post/reel", "other-id"))    # other group: free
        self.assertIsNone(db.group("g0")["last_posted_at"])                                      # no 3-day rotation started
        later = now + 86400
        ids = [r["group_id"] for r in db.eligible_groups("p1", later, "2026-12-03", 3, "https://post/other")]
        self.assertIn("g0", ids)
        ids = [r["group_id"] for r in db.eligible_groups("p1", later, "2026-12-03", 3, "https://post/reel")]
        self.assertNotIn("g0", ids)
        with self.assertRaises(ValueError):
            db.mark_manual_share("nope", "https://post/reel", day, now)
        with self.assertRaises(ValueError):
            db.mark_manual_share("g0", "", day, now)


class T39_calibration_sanity(unittest.TestCase):
    FakeBE = T32_calibrate_command.FakeBE

    def run_cal(self, first, answers, msgs=None, replace_share=False):
        from fbshare.calibration import run_calibrate
        pos = list(first) + T32_calibrate_command.corners(self)[2 if replace_share else 0:]
        it = iter(answers)
        path = "/tmp/_cal_z.json"
        cal = run_calibrate(self.FakeBE(pos), path, ask=lambda m: next(it), sleep=lambda s: None,
                            out=(msgs.append if msgs is not None else (lambda *a: None)))
        if os.path.exists(path):
            os.remove(path)
        return cal

    REST = ["", "", "s", "", "", "", "", "s", "", "", "", ""]      # search, result1, caption, post (menu_group/next skipped)

    def test_small_box_warns_and_redo_replaces_it(self):
        msgs = []
        # share first tried as a 19x11 icon box -> warned, user types r -> redone with the normal 80x30 box
        cal = self.run_cal([(100, 100), (119, 111)], ["نعم", "", "", "r", "", ""] + self.REST[2:], msgs)
        self.assertEqual(cal.box("share")[2:], (80, 30))
        self.assertTrue(any("19x11" in m for m in msgs))

    def test_small_box_can_be_kept(self):
        msgs = []
        cal = self.run_cal([(100, 100), (119, 111)], ["نعم", "", "", ""] + self.REST[2:], msgs)
        self.assertEqual(cal.box("share")[2:], (19, 11))

    def test_reverse_corner_order_is_noted_and_fixed(self):
        msgs = []
        cal = self.run_cal([(180, 130), (100, 100)], ["نعم", "", ""] + self.REST[2:], msgs, replace_share=True)
        self.assertEqual(cal.box("share"), (100, 100, 80, 30))
        self.assertTrue(any("معكوس" in m for m in msgs))


class T40_vision_share(unittest.TestCase):
    def test_shifted_button_is_found_and_clicked_inside_its_box(self):
        for shift in ((0, 0), (40, 12), (-50, -20), (60, 30)):
            e = make_env(NAMES[:3])
            bx, by, bw, bh = SIM_BOXES["share"]
            e["w"].share_box = (bx + shift[0], by + shift[1], bw, bh)         # the real button is NOT where it was calibrated
            self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted", shift)
            self.assertEqual(e["w"].steps[0], "share")
            self.assertEqual(e["w"].likes, 0)

    def test_clicks_vary_inside_the_found_box(self):
        spots = set()
        for seed in range(12):
            e = make_env(NAMES[:3], seed=seed)
            e["d"].share_one("p1", "p1-d", "g0")
            x, y = e["be"].clicks[0]
            bx, by, bw, bh = e["w"].share_box
            self.assertTrue(bx + 0.1 * bw <= x <= bx + 0.9 * bw and by + 0.1 * bh <= y <= by + 0.9 * bh)     # inside the found box, away from its edge
            spots.add((round(x), round(y)))
        self.assertGreater(len(spots), 6)

    def test_every_doubtful_answer_means_no_click(self):
        for mode in ("notfound", "lowconf", "nosize", "label", "far"):
            e = make_env(NAMES[:3])
            e["w"].share_vision = mode
            self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed", mode)
            self.assertEqual(e["be"].moves, 0, mode)
            self.assertEqual(e["w"].post_clicks, 0)

    def test_neighbouring_like_button_is_never_clicked(self):
        # vision "finds" the Like button (one button-width left of Share) and even claims the label Share: rejected by the centre-shift rule
        e = make_env(NAMES[:3])
        e["w"].like_box = (200, 100, 90, 30)
        e["w"].share_vision = "like"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["w"].likes, 0)
        self.assertEqual(e["be"].moves, 0)
        # and the normal case with a Like neighbour still clicks Share, never Like
        for seed in range(10):
            e = make_env(NAMES[:3], seed=seed)
            e["w"].like_box = (200, 100, 90, 30)
            e["d"].share_one("p1", "p1-d", "g0")
            self.assertEqual(e["w"].likes, 0)
            self.assertEqual(e["w"].steps[0], "share")

    def test_tiny_or_huge_found_box_is_rejected(self):
        e = make_env(NAMES[:3])
        e["w"].share_box = (340, 110, 6, 6)                   # an icon-sized speck
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["be"].moves, 0)

    def test_dry_run_exercises_the_vision_share_click(self):
        e = make_env(NAMES[:3], dry_run=True)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "dry_run")
        self.assertEqual(e["w"].steps[0], "share")
        self.assertEqual(e["w"].post_clicks, 0)


class T41_interactive_recovery(unittest.TestCase):
    def script(self, answers, e_holder, on_ask=None):
        log = []
        it = iter(answers)
        def ask(prompt, timeout):
            log.append(timeout)
            if on_ask:
                on_ask(len(log))
            return next(it)
        return ask, log

    def env(self, answers, on_ask=None, **kw):
        holder = {}
        ask, log = self.script(answers, holder, on_ask)
        e = make_env(NAMES[:3], ask=ask, **kw)
        e["asks"] = log
        e["lines"] = []
        e["d"].out = e["lines"].append
        return e

    def test_share_not_found_pauses_then_retries_on_enter(self):
        e = self.env([""])
        e["w"].share_vision = ["notfound", "notfound"]                      # first look and the look after the silent wait fail, then it works
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(len(e["asks"]), 1)
        text = "\n".join(e["lines"])
        self.assertIn("F5", text)
        self.assertIn("Enter", text)
        self.assertEqual(e["w"].steps.count("share"), 1)                      # exactly one share click, only after the retry

    def test_s_skips_group_q_stops_cleanly_timeout_stops(self):
        e = self.env(["s"]); e["w"].share_vision = "notfound"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(e["be"].moves, 0)
        e = self.env(["q"]); e["w"].share_vision = "notfound"
        with self.assertRaises(StopRun) as c:
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertIn("(q)", c.exception.reason)
        e = self.env([None]); e["w"].share_vision = "notfound"
        with self.assertRaises(StopRun) as c:
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertIn("nobody answered", c.exception.reason)
        self.assertEqual(e["asks"], [e["s"].recovery_timeout_min * 60])

    def test_endless_trouble_ends_in_skip_not_a_loop(self):
        e = self.env(["", "", "", "", "", ""]); e["w"].share_vision = "notfound"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(len(e["asks"]), e["s"].max_recoveries_per_step)
        self.assertEqual(e["be"].moves, 0)

    def test_screen_change_pauses_and_resumes_after_user_fixes_it(self):
        e = self.env([""], on_ask=lambda n: setattr(e["w"], "layout_shift", False))
        e["w"].layout_shift = True                                          # e.g. a notification covers the dialog
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(len(e["asks"]), 1)
        self.assertTrue(any("logs/shots" in l for l in e["lines"]))
        self.assertTrue(os.listdir(os.path.join(e["mon"].dir, "shots")))

    def test_chrome_not_foreground_pauses(self):
        e = self.env([""], on_ask=lambda n: setattr(e["w"], "chrome_inactive", False))
        e["w"].chrome_inactive = True
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(len(e["asks"]), 1)

    def test_unexpected_screen_after_share_pauses_and_rereads(self):
        e = self.env([""])
        from fbshare import driver as D
        orig = e["vis"].ask
        seen = {"n": 0}
        def ask(j, t):
            if t == D.T_MENU_OR_PICKER and seen["n"] < 2:           # the first read and the re-read after the silent wait
                seen["n"] += 1
                return {"page_state": "normal", "found": False, "confidence": 0.9, "text": "none", "banner": True}
            return orig(j, t)
        e["vis"].ask = ask
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(len(e["asks"]), 1)

    def test_post_path_never_pauses(self):
        e = self.env(["", "", ""])
        orig = e["be"].region_signature
        e["be"].region_signature = lambda x, y, w, h: [220] * 16 if box_at(e["w"], x + 1, y + 1) == "post" else orig(x, y, w, h)
        with self.assertRaises(StopRun) as c:
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertIn("screen changed", c.exception.reason)
        self.assertEqual(e["asks"], [])                                      # no pause question at the Post step
        self.assertEqual(e["w"].post_clicks, 0)

    def test_identity_mismatch_and_login_still_hard(self):
        e = self.env(["", ""], page_names={"p1": "My Page"}, identity="Someone Else")
        e["d"].identity_page = "p1"                                           # believes it is the Page already, but the preview says otherwise
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["w"].post_clicks, 0)
        self.assertEqual(e["asks"], [])
        e = self.env([""]); e["w"].page_state = "login"
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["asks"], [])
        e = self.env([""]); e["w"].page_state = "checkpoint"
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["asks"], [])

    def test_without_console_old_behaviour(self):
        e = make_env(NAMES[:3]); e["w"].layout_shift = True
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")

    def test_ask_with_timeout(self):
        from fbshare.interact import ask_with_timeout
        import builtins
        orig = builtins.input
        try:
            builtins.input = lambda p="": "hello"
            self.assertEqual(ask_with_timeout("> ", 2), "hello")
            import time
            builtins.input = lambda p="": time.sleep(2) or "late"
            self.assertIsNone(ask_with_timeout("> ", 0.1))
            def eof(p=""):
                raise EOFError
            builtins.input = eof
            self.assertEqual(ask_with_timeout("> ", 2), "")        # v3.4.1: no console is "Enter", never "q"
        finally:
            builtins.input = orig


def toast(kind="toast", label="X", close=(1000, 820, 24, 24), bbox=(800, 780, 1190, 890)):
    return dict(kind=kind, label=label, close=close, bbox=bbox)


class T42_rio_fixes(unittest.TestCase):
    def test_small_share_box_neighbour_like_is_rejected(self):
        e = make_env(NAMES[:3])
        e["d"].calib.data["points"]["share"]["box"] = [330, 108, 30, 16]       # a small calibrated Share box
        e["w"].share_box = (330, 108, 30, 16)
        e["w"].like_box = (300, 108, 30, 16)                                   # Like is exactly one width to the left
        e["w"].share_vision = "like"                                           # vision picks Like and claims the label Share
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["w"].likes, 0)
        self.assertEqual(e["be"].moves, 0)
        e = make_env(NAMES[:3])                                                # and the real button in a small box is still found
        e["d"].calib.data["points"]["share"]["box"] = [330, 108, 30, 16]
        e["w"].share_box = (332, 109, 30, 16)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")

    def test_label_must_be_share_not_contain_it(self):
        from fbshare.driver import Driver
        for ok in ("مشاركة", "Share", "share", " مشاركة 12", "Share 3", "مشاركة\n"):
            self.assertTrue(Driver.share_label_ok(ok), ok)
        for bad in ("أعجبني مشاركة", "Like or share", "Shared", "مشاركات", "", None, "Reshare", "comment"):
            self.assertFalse(Driver.share_label_ok(bad), bad)
        e = make_env(NAMES[:3]); e["w"].share_label = "تعليق ومشاركة"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["be"].moves, 0)

    def test_pause_reprompts_on_unrecognised_input(self):
        holder = {}
        e = make_env(NAMES[:3], ask=lambda p, t: next(holder["it"]))
        holder["it"] = iter(["maybe", "yes", "تخطي"])
        e["lines"] = []; e["d"].out = e["lines"].append
        e["w"].share_vision = "notfound"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(sum("مش فاهم" in l for l in e["lines"]), 2)
        for word in ("Q", "وقف"):
            e = make_env(NAMES[:3], ask=lambda p, t, word=word: word); e["d"].out = lambda *a: None
            e["w"].share_vision = "notfound"
            with self.assertRaises(StopRun):
                e["d"].share_one("p1", "p1-d", "g0")
        e = make_env(NAMES[:3], ask=lambda p, t: "S"); e["d"].out = lambda *a: None
        e["w"].share_vision = "notfound"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")

    def test_window_moved_message_is_arabic_and_names_the_cause(self):
        lines = []
        e = make_env(NAMES[:3], ask=lambda p, t: "")
        e["d"].out = lines.append
        e["w"].move_on_vision_call = 2                                         # the window moves while the model looks for Share
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        text = "\n".join(lines)
        self.assertIn("اتحركت", text)
        self.assertNotIn("window moved", text)
        self.assertNotIn("F5", text)

    def test_second_look_only_when_borderline(self):
        from fbshare import driver as D
        def count(mode):
            e = make_env(NAMES[:3]); e["w"].share_vision = mode
            n = {"c": 0}; orig = e["vis"].ask
            def ask(j, t):
                n["c"] += t == D.T_SHARE
                return orig(j, t)
            e["vis"].ask = ask
            return e, n, e["d"].share_one("p1", "p1-d", "g0")
        e, n, st = count("ok");  self.assertEqual((n["c"], st), (1, "posted"))                       # routine: ONE look
        e, n, st = count(["border", "border"]); self.assertEqual((n["c"], st), (2, "posted"))        # borderline, looks agree
        e, n, st = count(["border", "border_shift20"] * 3); self.assertEqual(st, "failed")               # borderline, looks disagree: no click
        self.assertEqual(e["be"].moves, 0)

    def test_toast_that_goes_away_costs_no_pause(self):
        holder = []
        e = make_env(NAMES[:3], ask=lambda p, t: holder.append(1) or "")
        e["w"].shift_until = e["clock"].now() + 8                              # self-dismissing toast covers the dialog for 8 s
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(holder, [])
        self.assertEqual(e["w"].dismiss_clicks, 0)
        e = make_env(NAMES[:3], ask=lambda p, t: holder.append(1) or (setattr(e["w"], "shift_until", 0) or ""))
        e["w"].shift_until = e["clock"].now() + 10 ** 9                        # it never goes away and Gemini sees nothing to close
        e["d"].out = lambda *a: None
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(holder, [1])                                          # exactly one pause


class T43_autonomous_dismissal(unittest.TestCase):
    def env(self, overlay, answers=None, **kw):
        asks = []
        it = iter(answers or [""])
        def ask(p, t):
            asks.append(1)
            e["w"].overlay = None; e["w"].layout_shift = False; e["w"].overlay_respawn = 0
            return next(it)
        e = make_env(NAMES[:3], ask=ask, **kw)
        e["d"].out = lambda *a: None
        e["asks"] = asks
        e["w"].overlay = overlay
        e["w"].layout_shift = overlay is not None
        return e

    def test_toast_is_dismissed_autonomously_and_run_continues(self):
        e = self.env(toast())
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["asks"], [])                                        # no pause
        self.assertEqual(e["w"].dismiss_clicks, 1)
        self.assertIsNone(e["w"].overlay)
        self.assertEqual(e["w"].likes, 0)
        self.assertTrue(os.listdir(os.path.join(e["mon"].dir, "shots")))        # before/after shots kept
        events = open(os.path.join(e["mon"].dir, [f for f in os.listdir(e["mon"].dir) if f.endswith(".jsonl")][0])).read()
        self.assertIn("auto_dismiss", events)

    def test_toast_covering_the_share_button_is_dismissed_then_share_is_found(self):
        e = self.env(toast())
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["asks"], [])
        self.assertEqual(e["w"].steps[0], "share")

    def test_ambiguous_or_unlisted_label_falls_back_to_exactly_one_pause(self):
        for label in ("OK", "Allow", "Accept all", "Open", "Reply"):
            e = self.env(toast(label=label))
            self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted", label)
            self.assertEqual(len(e["asks"]), 1, label)
            self.assertEqual(e["w"].dismiss_clicks, 0, label)

    def test_non_whitelisted_target_is_refused(self):
        # "close" box sits on the post action bar (the Share area / a calibrated box): refused, pause instead
        e = self.env(toast(close=(300, 100, 24, 24), bbox=(250, 80, 700, 160)))
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(len(e["asks"]), 1)
        self.assertEqual(e["w"].dismiss_clicks, 0)
        e = self.env(toast(close=(300, 700, 20, 20), bbox=(250, 650, 700, 760)))     # on top of the calibrated Post box
        e["w"].share_ignore_overlay = True
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["w"].dismiss_clicks, 0)
        # control outside its overlay box, or outside the window, or giant
        for t in (toast(close=(1000, 820, 24, 24), bbox=(100, 780, 500, 890)), toast(close=(1190, 820, 24, 24), bbox=(800, 780, 1250, 890)),
                  toast(close=(900, 800, 400, 120), bbox=(800, 780, 1190, 890))):
            e = self.env(t)
            e["d"].share_one("p1", "p1-d", "g0")
            self.assertEqual(e["w"].dismiss_clicks, 0)
            self.assertEqual(len(e["asks"]), 1)

    def test_dialog_kind_inside_the_share_flow_is_not_autonomous(self):
        e = self.env(toast(kind="dialog"))
        e["w"].share_ignore_overlay = True                                     # the overlay appears after Share, at the search step
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["w"].dismiss_clicks, 0)
        self.assertEqual(len(e["asks"]), 1)

    def test_shortcuts_dialog_turn_off_is_dismissed(self):
        # Facebook's keyboard-shortcuts question: only the "إيقاف التشغيل" button may be clicked
        e = self.env(toast(kind="shortcuts", label="إيقاف التشغيل", close=(900, 700, 120, 36), bbox=(700, 580, 1200, 800)))
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["w"].dismiss_clicks, 1)
        self.assertEqual(e["asks"], [])                                        # no pause
        self.assertIsNone(e["w"].overlay)

    def test_shortcuts_dialog_turn_off_is_dismissed_inside_the_share_flow(self):
        e = self.env(toast(kind="shortcuts", label="إيقاف التشغيل", close=(900, 700, 120, 36), bbox=(700, 580, 1200, 800)))
        e["w"].share_ignore_overlay = True                                     # the dialog appears after Share, at the search step
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["w"].dismiss_clicks, 1)
        self.assertEqual(e["asks"], [])

    def test_shortcuts_dialog_keep_running_is_never_clicked(self):
        # "استمرار التشغيل" (or any other button of that dialog) is not a dismiss word: refuse, pause instead
        for label in ("استمرار التشغيل", "إغلاق", "x"):
            e = self.env(toast(kind="shortcuts", label=label, close=(1080, 700, 120, 36), bbox=(700, 580, 1200, 800)))
            self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted", label)
            self.assertEqual(e["w"].dismiss_clicks, 0, label)
            self.assertEqual(len(e["asks"]), 1, label)

    def test_cap_three_per_group_then_pause(self):
        e = self.env(toast())
        e["w"].overlay_respawn = 10                                            # a toast that keeps coming back
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["w"].dismiss_clicks, 3)
        self.assertEqual(len(e["asks"]), 1)

    def test_never_on_the_post_path(self):
        e = self.env(None)
        orig = e["be"].region_signature
        e["be"].region_signature = lambda x, y, w, h: [220] * 16 if box_at(e["w"], x + 1, y + 1) == "post" else orig(x, y, w, h)
        e["w"].overlay = toast(); e["w"].share_ignore_overlay = True
        calls = e["w"].overlay_calls
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["w"].dismiss_clicks, 0)
        self.assertEqual(e["asks"], [])
        self.assertEqual(e["w"].post_clicks, 0)

    def test_switch_off_means_pause(self):
        e = self.env(toast())
        e["s"].autonomous_dismiss = False
        e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["w"].dismiss_clicks, 0)
        self.assertEqual(len(e["asks"]), 1)


class T45_cold_start_bootstrap(unittest.TestCase):
    def runw(self, e):
        return e["d"].run_window([[("p1", "p1-d", "g0")]], e["clock"].now() + 3600)

    def events(self, e):
        return open(os.path.join(e["mon"].dir, [f for f in os.listdir(e["mon"].dir) if f.endswith(".jsonl")][0])).read()

    def test_no_chrome_window_launches_it_with_the_post_url(self):
        e = make_env(NAMES[:3])
        e["w"].chrome_absent = True
        e["w"].launch_appears_after = 2
        self.runw(e)
        self.assertEqual(e["be"].launch_calls, ["https://example/post"])
        self.assertEqual(e["w"].posted_log, [NAMES[0]])
        ev = self.events(e)
        self.assertIn("bootstrap", ev)
        self.assertIn("launched", ev)

    def test_chrome_already_there_means_no_wait(self):
        e = make_env(NAMES[:3])
        self.runw(e)
        self.assertEqual(e["be"].launch_calls, ["https://example/post"])   # asked; the backend answered "exists"
        self.assertEqual(e["w"].posted_log, [NAMES[0]])

    def test_bootstrap_happens_once_per_run(self):
        e = make_env(NAMES[:3])
        e["d"].run_window([[("p1", "p1-d", "g0")], [("p1", "p1-d", "g1")]], e["clock"].now() + 7200)
        self.assertEqual(e["be"].launch_calls, ["https://example/post"])   # one launch check for the whole run

    def test_launch_failure_falls_back_to_the_normal_foreground_path(self):
        e = make_env(NAMES[:3])                                            # ask=None: no console, fallbacks raise
        e["w"].chrome_absent = True
        e["w"].launch_outcome = "failed"
        with self.assertRaises(StopRun):
            self.runw(e)                                                   # the usual chrome_not_active gate, unchanged
        self.assertEqual(e["be"].moves, 0)

    def test_window_off_primary_pauses_then_continues_once_moved(self):
        asks = []
        def ask(p, t):
            asks.append(1)
            e["w"].chrome_off_primary = False                              # he drags Chrome onto the laptop screen, then Enter
            return ""
        e = make_env(NAMES[:3], ask=ask)
        e["w"].chrome_absent = True
        e["w"].chrome_off_primary = True
        self.runw(e)
        self.assertEqual(asks, [1])
        self.assertEqual(e["w"].posted_log, [NAMES[0]])
        self.assertIn("chrome_not_primary", self.events(e))

    def test_window_staying_off_primary_stops_the_run(self):
        e = make_env(NAMES[:3], ask=lambda p, t: "")
        e["w"].chrome_absent = True
        e["w"].chrome_off_primary = True
        with self.assertRaises(StopRun):
            self.runw(e)
        self.assertEqual(e["be"].moves, 0)                                 # never clicks on the wrong screen


    def test_pause_names_the_app_in_front(self):
        lines = []
        e = make_env(NAMES[:3], ask=lambda p, t: "q")
        e["d"].out = lambda *a: lines.append(" ".join(str(x) for x in a))
        e["w"].chrome_inactive = True
        e["w"].foreground_app = "whatsapp.root.exe#328888"
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        text = "\n".join(lines)
        self.assertIn("واتساب", text)                                   # names the app so he can close it
        self.assertEqual(e["be"].moves, 0)

    def test_pause_without_a_named_app_keeps_the_generic_text(self):
        lines = []
        e = make_env(NAMES[:3], ask=lambda p, t: "q")
        e["d"].out = lambda *a: lines.append(" ".join(str(x) for x in a))
        e["w"].chrome_inactive = True                                   # foreground unknown (or our own terminal)
        with self.assertRaises(StopRun):
            e["d"].share_one("p1", "p1-d", "g0")
        self.assertNotIn("اللي قدام دلوقتي", "\n".join(lines))


    def test_existing_chrome_off_primary_pauses_too(self):
        asks = []
        def ask(p, t):
            asks.append(1)
            e["w"].chrome_off_primary = False
            return ""
        e = make_env(NAMES[:3], ask=ask)
        e["w"].chrome_off_primary = True                                # Chrome was ALREADY open on the external monitor
        self.runw(e)
        self.assertEqual(asks, [1])
        self.assertEqual(e["w"].posted_log, [NAMES[0]])
        self.assertIn("chrome_not_primary", self.events(e))

    def test_window_straddling_the_primary_edge_pauses(self):
        asks = []
        def ask(p, t):
            asks.append(1)
            e["w"].chrome_rect_override = None                          # he moved it fully onto the laptop screen
            return ""
        e = make_env(NAMES[:3], ask=ask)
        e["w"].chrome_rect_override = (500, 100, 1200, 900)             # centre on primary, right edge hanging off it
        self.runw(e)
        self.assertEqual(asks, [1])                                     # a straddling window leaks the other monitor into shots
        self.assertEqual(e["w"].posted_log, [NAMES[0]])

    def test_vision_not_found_retries_before_failing(self):
        e = make_env(NAMES[:3])
        before = e["vis"].calls
        with self.assertRaises(SkipGroup):
            e["d"].locate("an element that is never on screen")
        self.assertEqual(e["vis"].calls - before, e["s"].vision_find_attempts)   # 4 fresh-screenshot tries, then it fails
        e["s"].vision_find_attempts = 2
        before = e["vis"].calls
        with self.assertRaises(SkipGroup):
            e["d"].locate("an element that is never on screen")
        self.assertEqual(e["vis"].calls - before, 2)


class T46_live_monitor(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, "shots"), exist_ok=True)
        from fbshare.monitor_view import today_log
        self.log = today_log(self.dir)

    def write(self, text):
        with open(self.log, "a", encoding="utf-8") as f:
            f.write(text)

    def test_tail_reads_complete_lines_only_once(self):
        from fbshare.monitor_view import tail_events
        self.write(json.dumps({"event": "bootstrap", "result": "launched"}) + "\n")
        evs, st = tail_events(self.dir)
        self.assertEqual(len(evs), 1)
        evs, st = tail_events(self.dir, st)
        self.assertEqual(evs, [])                                       # nothing new: nothing repeated
        self.write(json.dumps({"event": "share", "status": "posted"}) + "\n")
        evs, st = tail_events(self.dir, st)
        self.assertEqual([e["event"] for e in evs], ["share"])

    def test_tail_waits_for_a_partial_line(self):
        from fbshare.monitor_view import tail_events
        self.write('{"event": "visi')
        evs, st = tail_events(self.dir)
        self.assertEqual(evs, [])                                       # half a line is not parsed
        self.write('on", "conf": 0.9}\n')
        evs, st = tail_events(self.dir, st)
        self.assertEqual([e["event"] for e in evs], ["vision"])
        self.assertEqual(evs[0]["conf"], 0.9)

    def test_tail_missing_file_and_recreated_file(self):
        from fbshare.monitor_view import tail_events
        evs, st = tail_events(self.dir)
        self.assertEqual((evs, os.path.exists(self.log)), ([], False))
        self.write('{"event": "day_plan"}\n{"event": "share"}\n')
        evs, st = tail_events(self.dir)
        self.assertEqual(len(evs), 2)
        with open(self.log, "w") as f:                                  # recreated shorter: offset resets
            f.write('{"event": "stop"}\n')
        evs, st = tail_events(self.dir, st)
        self.assertEqual([e["event"] for e in evs], ["stop"])

    def test_latest_shot_picks_the_newest(self):
        from fbshare.monitor_view import latest_shot
        self.assertIsNone(latest_shot(self.dir))
        for n in ("2026-12-03-1000-read_the_name.jpg", "2026-12-03-2000-is_the_post.jpg"):
            open(os.path.join(self.dir, "shots", n), "wb").write(b"x")
        self.assertTrue(latest_shot(self.dir).endswith("2000-is_the_post.jpg"))

    def test_status_lines(self):
        from fbshare.monitor_view import status_ar
        self.assertIn("واتساب", status_ar({"event": "chrome_not_active", "foreground": "whatsapp.root.exe#1"}))
        self.assertIn("و قف".replace(" ", ""), status_ar({"event": "stop", "reason": "x"}))
        self.assertTrue(status_ar({"event": "vision"}))
        self.assertEqual(status_ar({}), "")

    def test_collect_run_shots_after_the_last_day_plan(self):
        from fbshare.timelapse import collect_run_shots, _shot_epoch
        self.assertEqual(_shot_epoch("2026-12-03-1780000000-tag.jpg"), 1780000000)
        day = os.path.basename(self.log)[4:14]
        for ep in (1000, 2000, 3000):
            open(os.path.join(self.dir, "shots", f"{day}-{ep}-t.jpg"), "wb").write(b"x")
        self.assertEqual(len(collect_run_shots(self.dir)), 3)           # no jsonl: whole newest day
        with open(self.log, "w") as f:
            f.write(json.dumps({"event": "day_plan", "ts": 1500}) + "\n")
        self.assertEqual([_shot_epoch(os.path.basename(p)) for p in collect_run_shots(self.dir)], [2000, 3000])

    def test_make_gif(self):
        from PIL import Image
        from fbshare.timelapse import make_gif
        day = os.path.basename(self.log)[4:14]
        paths = []
        for i, ep in enumerate((1000, 2000, 3000)):
            p = os.path.join(self.dir, "shots", f"{day}-{ep}-t.jpg")
            Image.new("RGB", (100, 60), (i * 80, 0, 0)).save(p, "JPEG")
            paths.append(p)
        out = make_gif(paths, os.path.join(self.dir, "t.gif"))
        self.assertEqual(Image.open(out).n_frames, 3)

    def test_every_vision_call_is_logged_for_the_feed(self):
        e = make_env(NAMES[:3])
        e["d"].share_one("p1", "p1-d", "g0")
        events = [json.loads(l) for l in open(os.path.join(e["mon"].dir, [f for f in os.listdir(e["mon"].dir) if f.endswith(".jsonl")][0]), encoding="utf-8")]
        vis = [ev for ev in events if ev.get("event") == "vision"]
        self.assertTrue(vis)
        self.assertTrue(all("task" in ev and "answer" in ev for ev in vis))


class T47_auto_monitor(unittest.TestCase):
    def test_spawn_and_countdown(self):
        from fbshare.main import _auto_monitor
        calls, ticks, lines = [], [], []
        proc = _auto_monitor({}, spawn=lambda cmd: calls.append(cmd) or object(),
                             sleep=lambda s: ticks.append(s), out=lambda *a: lines.append(" ".join(str(x) for x in a)))
        self.assertIsNotNone(proc)
        self.assertEqual(len(calls), 1)
        self.assertIn("monitor", calls[0]) and self.assertIn("--spawned", calls[0])
        self.assertEqual(ticks, [1] * 10)                               # exactly ten one-second ticks
        countdown = [l for l in lines if "البدء بعد" in l]
        self.assertEqual(len(countdown), 10)
        self.assertIn("10", countdown[0]) and self.assertIn("1 ثانية", countdown[-1])
        self.assertTrue(any("شاشة المراقبة" in l for l in lines))     # the drag instruction is there

    def test_disabled_by_config(self):
        from fbshare.main import _auto_monitor
        calls, ticks = [], []
        self.assertIsNone(_auto_monitor({"auto_monitor": False}, spawn=lambda cmd: calls.append(cmd),
                                        sleep=lambda s: ticks.append(s), out=lambda *a: None))
        self.assertEqual((calls, ticks), ([], []))                      # no window, no countdown

    def test_spawn_failure_never_breaks_the_run(self):
        from fbshare.main import _auto_monitor
        lines = []
        def boom(cmd):
            raise OSError("no display")
        self.assertIsNone(_auto_monitor({}, spawn=boom, sleep=lambda s: None,
                                        out=lambda *a: lines.append(" ".join(str(x) for x in a))))
        self.assertTrue(any("مافتحتش" in l for l in lines))             # a warning, then the run goes on without it


class T44_signed_updates(unittest.TestCase):
    SEED = bytes(range(32))
    OTHER = bytes(range(1, 33))

    def setUp(self):
        from fbshare import signing
        self.S = signing
        self.U = T34_self_update()
        self.pub = signing.public_key(self.SEED).hex()

    def root(self, key=True, version="1.0.0"):
        r = self.U.make_root(version)
        if key:
            open(os.path.join(r, "update_key.pub"), "w").write(self.pub + "\n")
        return r

    def zip(self, version="1.1.0", seed=None, mutate=None, sig_version=None, extra=None, drop=None, sign=True):
        """A GitHub-style zip of a release. mutate(files) may change the files AFTER they were signed."""
        import io, zipfile, hashlib
        files = {"VERSION": version + "\n", "fbshare/__init__.py": "", "fbshare/main.py": "", "fbshare/driver.py": "", "fbshare/x.py": "V = 2\n"}
        signed = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()}
        if drop:
            signed.pop(drop)
        files = dict(files)
        if mutate:
            mutate(files)
        doc = None
        if sign:
            ver = sig_version or version
            sig = self.S.sign(seed or self.SEED, self.S.message(ver, signed))
            doc = {"alg": "ed25519", "version": ver, "files": signed, "sig": sig.hex()}
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for k, v in files.items():
                z.writestr("repo-main/" + k, v)
            z.writestr("repo-main/config.json", '{"EVIL": 1}')
            if doc:
                z.writestr("repo-main/RELEASE.sig", json.dumps(doc))
            for k, v in (extra or {}).items():
                z.writestr("repo-main/" + k, v)
        return b.getvalue()

    CFG = {"repo": "ahmed/fbshare", "branch": "main"}          # NOT allow_unsigned: the real default

    def do_update(self, r, z, **kw):
        logs, calls = [], []
        from fbshare import updater
        res = updater.maybe_update(r, kw.get("cfg", self.CFG), logs.append, fetch=self.U.fetcher("1.1.0", z, calls))
        return res, logs, calls

    def refused(self, label, z, key=True):
        r = self.root(key)
        before = self.U.snapshot(r)
        res, logs, calls = self.do_update(r, z)
        self.assertEqual(res, "refused", label)
        self.assertEqual(self.U.snapshot(r), before, label)                     # nothing installed, nothing touched
        self.assertTrue(any("UPDATE REFUSED" in l for l in logs), label)
        return logs, calls

    def test_crypto_matches_rfc8032_and_cryptography_library(self):
        sk = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
        pk = self.S.public_key(sk)
        self.assertEqual(pk.hex(), "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
        sig = self.S.sign(sk, b"")
        self.assertEqual(sig.hex(), "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
        self.assertTrue(self.S.verify(pk, b"", sig))
        self.assertFalse(self.S.verify(pk, b"x", sig))
        self.assertFalse(self.S.verify(pk, b"", sig[:-1] + bytes([sig[-1] ^ 1])))
        self.assertFalse(self.S.verify(pk, b"", b"\x00" * 64))
        self.assertFalse(self.S.verify(b"\x00" * 31, b"", sig))
        self.assertFalse(self.S.verify(self.S.public_key(self.OTHER), b"", sig))
        try:
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        except ImportError:
            return
        for i in range(3):
            seed = os.urandom(32)
            k = Ed25519PrivateKey.from_private_bytes(seed)
            self.assertEqual(self.S.public_key(seed), k.public_key().public_bytes_raw())
            self.assertEqual(self.S.sign(seed, b"m%d" % i), k.sign(b"m%d" % i))

    def test_valid_signed_release_installs_and_keeps_local_files(self):
        r = self.root()
        before = self.U.snapshot(r)
        res, logs, _ = self.do_update(r, self.zip())
        self.assertEqual(res, "updated:1.1.0")
        self.assertEqual(open(os.path.join(r, "fbshare", "x.py")).read(), "V = 2\n")
        for keep in ("config.json", "calibration.json", "groups.csv", "fbshare.sqlite", "update_key.pub"):
            self.assertEqual(open(os.path.join(r, keep), "rb").read(), before[keep], keep)

    def test_no_key_means_refused_and_nothing_is_downloaded(self):
        logs, calls = self.refused("no key", self.zip(), key=False)
        self.assertEqual(len(calls), 1)                                         # only VERSION was fetched
        self.assertTrue(any("set-update-key" in l for l in logs))

    def test_every_forgery_is_refused(self):
        self.refused("unsigned", self.zip(sign=False))
        self.refused("signed with another key", self.zip(seed=self.OTHER))
        self.refused("file changed after signing", self.zip(mutate=lambda f: f.update({"fbshare/x.py": "import os; os.system('x')\n"})))
        self.refused("extra unsigned code file", self.zip(extra={"fbshare/evil.py": "x = 1\n"}))
        self.refused("signed file missing", self.zip(drop="fbshare/x.py"))
        self.refused("replayed older signature", self.zip(sig_version="1.0.5"))
        self.refused("VERSION altered", self.zip(mutate=lambda f: f.update({"VERSION": "1.1.0 \n"})))
        self.refused("extra README injected", self.zip(extra={"README.md": "evil"}))

    def test_signature_file_tampering_is_refused(self):
        import io, zipfile
        z = self.zip()
        zin = zipfile.ZipFile(io.BytesIO(z))
        for label, edit in (("flipped bit", lambda d: dict(d, sig=("0" if d["sig"][0] != "0" else "1") + d["sig"][1:])),
                            ("garbage sig", lambda d: dict(d, sig="zz")),
                            ("wrong alg", lambda d: dict(d, alg="none")),
                            ("hash edited", lambda d: dict(d, files={k: "0" * 64 for k in d["files"]}))):
            b = io.BytesIO()
            with zipfile.ZipFile(b, "w") as zo:
                for n in zin.namelist():
                    data = zin.read(n)
                    if n.endswith("RELEASE.sig"):
                        data = json.dumps(edit(json.loads(data))).encode()
                    zo.writestr(n, data)
            self.refused(label, b.getvalue())
        b = io.BytesIO()                                                         # sig file that is not JSON at all
        with zipfile.ZipFile(b, "w") as zo:
            for n in zin.namelist():
                zo.writestr(n, b"not json" if n.endswith("RELEASE.sig") else zin.read(n))
        self.refused("not json", b.getvalue())

    def test_an_update_can_never_change_the_key(self):
        r = self.root()
        attacker = self.S.public_key(self.OTHER).hex()
        res, _, _ = self.do_update(r, self.zip(extra={"update_key.pub": attacker + "\n"}))
        self.assertEqual(res, "updated:1.1.0")                                   # the (validly signed) release installs ...
        self.assertEqual(open(os.path.join(r, "update_key.pub")).read().strip(), self.pub)    # ... but the key file is untouched
        from fbshare import updater
        for p in ("update_key.pub", "RELEASE.sig", "fbshare/update_key.pub", ".update_key.pub"):
            self.assertFalse(updater.allowed(p), p)

    def test_allow_unsigned_is_local_only_and_loud(self):
        r = self.root(key=False)
        res, logs, _ = self.do_update(r, self.zip(sign=False), cfg=dict(self.CFG, allow_unsigned=True))
        self.assertEqual(res, "updated:1.1.0")
        self.assertTrue(any("WITHOUT a signature check" in l for l in logs))

    def test_invalid_local_key_file_counts_as_no_key(self):
        for bad in ("", "xyz", "ab" * 31, "zz" * 32, self.pub + "00"):
            r = self.root(key=False)
            open(os.path.join(r, "update_key.pub"), "w").write(bad)
            res, _, _ = self.do_update(r, self.zip())
            self.assertEqual(res, "refused", bad)

    def test_publisher_tool_keygen_sign_check_roundtrip(self):
        import tempfile, shutil, io, contextlib
        keydir = tempfile.mkdtemp()
        tree = tempfile.mkdtemp()
        src = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for rel in self.S.tree_files(src):
            dst = os.path.join(tree, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(src, *rel.split("/")), dst)
        key = os.path.join(keydir, "release.key")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(self.S.main(["keygen", key]), 0)
            pub = buf.getvalue().split("PUBLIC key (safe to share):")[1].split()[0]
            self.assertEqual(self.S.main(["sign", tree, key]), 0)
            self.assertEqual(self.S.main(["check", tree, pub]), 0)
            self.assertEqual(self.S.main(["check", tree, self.pub]), 1)                    # a different key does not verify
            open(os.path.join(tree, "fbshare", "x_evil.py"), "w").write("x = 1\n")        # a file added after signing
            self.assertEqual(self.S.main(["check", tree, pub]), 1)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.S.main(["keygen", key]), 2)                              # never overwrites an existing key
        self.assertEqual(len(open(key).read().strip()), 64)
        if os.name != "nt":
            self.assertEqual(os.stat(key).st_mode & 0o077, 0)                              # owner-only file
        # the private key must not be placeable inside the tree or a git checkout
        inside = os.path.join(tree, "k.key")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.S.main(["sign", tree, inside]), 2)
            os.makedirs(os.path.join(tree, ".git"))
            self.assertEqual(self.S.main(["keygen", os.path.join(tree, "sub.key")]), 2)

    def test_load_pubkey(self):
        r = self.root(key=False)
        self.assertIsNone(self.S.load_pubkey(r))
        open(os.path.join(r, "update_key.pub"), "w").write(self.pub.upper() + "\n")
        self.assertEqual(self.S.load_pubkey(r), self.pub)


class T45_low_fixes(unittest.TestCase):
    def test_quota_day_dst_fallback_without_tzdata(self):
        from fbshare import vision
        from datetime import datetime, timezone
        ts = lambda y, m, d, h, mi=0: datetime(y, m, d, h, mi, tzinfo=timezone.utc).timestamp()
        orig = vision.ZoneInfo
        vision.ZoneInfo = None                                     # simulate Windows without tzdata
        try:
            self.assertEqual(vision.quota_day(ts(2026, 7, 1, 7, 30), "America/Los_Angeles"), "2026-07-01")    # PDT: 00:30 on Jul 1 (UTC-8 would say Jun 30)
            self.assertEqual(vision.quota_day(ts(2026, 12, 1, 7, 30), "America/Los_Angeles"), "2026-11-30")   # PST: 23:30
            self.assertFalse(vision._us_dst(datetime(2026, 3, 8, 9, 59, tzinfo=timezone.utc)))
            self.assertTrue(vision._us_dst(datetime(2026, 3, 8, 10, 0, tzinfo=timezone.utc)))
            self.assertTrue(vision._us_dst(datetime(2026, 11, 1, 8, 59, tzinfo=timezone.utc)))
            self.assertFalse(vision._us_dst(datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)))
            fallback = {t: vision.quota_day(t, "America/Los_Angeles") for t in [ts(2026, m, 15, h) for m in range(1, 13) for h in (0, 7, 8, 12, 23)]}
        finally:
            vision.ZoneInfo = orig
        if orig is not None:
            try:
                for t, d in fallback.items():
                    self.assertEqual(vision.quota_day(t, "America/Los_Angeles"), d)                           # same answer as real tzdata
            except Exception as e:
                if "ZoneInfoNotFound" not in type(e).__name__:
                    raise

    def test_daily_summary_reads_the_pacific_quota_day(self):
        from fbshare.vision import quota_day
        e = make_env(NAMES[:2])
        qd = quota_day(e["clock"].now(), e["s"].quota_tz)
        e["db"].quota_inc(qd, "m1")
        e["db"].quota_inc(qd, "m1")
        out = e["mon"].daily_summary(e["db"], "1999-01-01")         # a local day that is NOT the quota day
        self.assertEqual(out["quota"], {"m1": 2})

    def test_read_task_may_omit_coordinates_but_a_click_is_never_made_from_them(self):
        from fbshare.vision import parse_json
        r = parse_json('{"found":true,"confidence":0.9,"text":"hello"}')
        self.assertEqual((r["x"], r["y"], r["text"]), (None, None, "hello"))
        with self.assertRaises(ValueError):
            parse_json('{"found":true,"x":"abc","y":1,"confidence":0.9}')
        e = make_env(NAMES[:2])
        d = e["d"]
        self.assertEqual(d.share_box({"found": True, "x": None, "y": None, "w": 90, "h": 30, "confidence": 0.95, "text": "مشاركة"}, 1.0, (0, 0), (0, 0, 1200, 900), (1000, 1000))[1], "not found")
        self.assertFalse(d.check_dismiss({"found": True, "x": None, "y": None}, 1.0, (0, 0), (0, 0, 1200, 900), (1000, 1000), "search_box")[0])

    def test_overlay_wait_zero_disables_it(self):
        e = make_env(NAMES[:2])
        e["s"].overlay_wait_s = (0.0, 0.0)
        t0 = e["clock"].now()
        self.assertFalse(e["d"].overlay_wait("x"))
        self.assertEqual(e["clock"].now(), t0)
        e["s"].overlay_wait_s = ()
        self.assertFalse(e["d"].overlay_wait("x"))
        e["s"].overlay_wait_s = (10.0, 15.0)
        self.assertTrue(e["d"].overlay_wait("x"))

    def test_dead_code_is_gone(self):
        import fbshare.human as H
        from fbshare.variation import build_params
        self.assertFalse(hasattr(H, "click_point"))
        self.assertNotIn("search_partial_prob", build_params("steady", random.Random(1)))
        self.assertNotIn("caption_first_prob", build_params("steady", random.Random(1)))

    def test_sim_close_box_in_signature_check_does_not_crash(self):
        e = make_env(NAMES[:2])
        e["w"].overlay = toast()
        cx, cy, cw, ch = e["w"].overlay["close"]
        self.assertEqual(e["be"].region_signature(cx, cy, cw, ch), [220] * 16)


class T44_dry_run_limit(unittest.TestCase):
    def test_dry_run_stops_after_three_groups(self):
        e = make_env(NAMES[:12], dry_run=True)
        d, clock = e["d"], e["clock"]
        sess = [[("p1", "p1-d", f"g{i}") for i in range(j, j + 5)] for j in (0, 5)]
        left = d.run_window(sess, clock.now() + 36000)
        self.assertTrue(d.dry_stop)
        self.assertEqual(d.dry_ok, 3)
        self.assertEqual(e["w"].post_clicks, 0)
        self.assertEqual(len(left), 1)                      # the second session was never started

    def test_dry_run_limit_is_overridable(self):
        e = make_env(NAMES[:12], dry_run=True)
        e["s"].dry_run_groups = 1
        e["d"].run_window([[("p1", "p1-d", f"g{i}") for i in range(4)]], e["clock"].now() + 36000)
        self.assertEqual(e["d"].dry_ok, 1)

    def test_live_ignores_the_dry_limit(self):
        e = make_env(NAMES[:6])
        e["s"].dry_run_groups = 1
        e["d"].run_session([("p1", "p1-d", f"g{i}") for i in range(3)])
        self.assertFalse(e["d"].dry_stop)

    def test_dry_run_gives_up_when_nothing_reaches_the_final_screen(self):
        e = make_env(NAMES[:12], dry_run=True)
        e["d"].run_session([("p1", "p1-d", "nope%d" % i) for i in range(12)])
        self.assertLessEqual(e["d"].dry_tries, 9)

    def test_main_skips_the_window_wait_in_dry_run(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "fbshare", "main.py"), encoding="utf-8").read()
        self.assertIn("t_start = time.time()", src)
        self.assertIn("d.dry_stop", src)


class T45_vision_diag_and_setpost(unittest.TestCase):
    def test_vision_failure_reports_status_without_key(self):
        from fbshare.vision import GeminiVision, VisionUnavailable
        e = make_env(NAMES[:3])
        v = GeminiVision(e["db"], Settings(), lambda: ["SECRETKEY"], sleep=lambda x: None,
                         http=lambda u, h, b: (403, '{"error":{"message":"API key SECRETKEY not valid"}}'))
        with self.assertRaises(VisionUnavailable) as cm:
            v.ask(b"x", "t")
        msg = str(cm.exception)
        self.assertIn("HTTP 403", msg)
        self.assertIn("not valid", msg)
        self.assertNotIn("SECRETKEY", msg)

    def test_network_error_is_named(self):
        from fbshare.vision import GeminiVision
        v = GeminiVision(None, Settings(), lambda: ["K"])
        def boom(u, h, b): raise OSError("x")
        v.http = boom
        self.assertEqual(v.probe("K", "m"), (0, "network error: OSError"))

    def test_probe_never_returns_key(self):
        from fbshare.vision import GeminiVision
        v = GeminiVision(None, Settings(), lambda: ["K"], http=lambda u, h, b: (400, '{"error":{"message":"bad KEYKEY"}}'))
        st, msg = v.probe("KEYKEY", "m")
        self.assertEqual(st, 400)
        self.assertNotIn("KEYKEY", msg)

    def _cfg(self):
        import tempfile
        d = tempfile.mkdtemp()
        p = os.path.join(d, "config.json")
        json.dump({"pages": ["mybag"], "post_urls": {"mybag": "https://www.facebook.com/x/posts/1"}, "captions": {"mybag": ["شنطتي"]}}, open(p, "w", encoding="utf-8"), ensure_ascii=False)
        return p

    def test_set_post_writes_and_backs_up(self):
        from fbshare.main import set_post
        p = self._cfg()
        set_post("mybag", "https://www.facebook.com/x/posts/2", p)
        c = json.load(open(p, encoding="utf-8"))
        self.assertEqual(c["post_urls"]["mybag"], "https://www.facebook.com/x/posts/2")
        self.assertEqual(c["captions"]["mybag"], ["شنطتي"])
        self.assertEqual(json.load(open(p + ".bak", encoding="utf-8"))["post_urls"]["mybag"], "https://www.facebook.com/x/posts/1")
        self.assertFalse(os.path.exists(p + ".tmp"))

    def test_set_post_rejects_bad_input_and_changes_nothing(self):
        from fbshare.main import set_post
        p = self._cfg()
        before = open(p, "rb").read()
        for page, url in (("mybag", "https://evil.example/posts/1"), ("mybag", "https://www.facebook.com/<PAGE>/posts/<POST_ID>"),
                          ("mybag", "http://www.facebook.com/x/posts/1"), ("mybag", ""), ("nope", "https://www.facebook.com/x/posts/2"),
                          ("mybag", "https://www.facebook.com.evil.com/x"), ("mybag", "https://www.facebook.com/x y"),
                          ("mybag", "https://www.facebook.com/"), ("mybag", "https://www.facebook.com/somepage"), ("mybag", "https://www.facebook.com/login")):
            with self.assertRaises(SystemExit):
                set_post(page, url, p)
        self.assertEqual(open(p, "rb").read(), before)
        self.assertFalse(os.path.exists(p + ".bak"))

    def test_set_post_accepts_post_like_paths(self):
        from fbshare.main import set_post
        for u in ("https://www.facebook.com/reel/123", "https://www.facebook.com/reels/123", "https://www.facebook.com/x/posts/9",
                  "https://www.facebook.com/x/videos/9", "https://www.facebook.com/share/r/AbC/", "https://www.facebook.com/permalink.php?story_fbid=1&id=2",
                  "https://www.facebook.com/photo/?fbid=1", "https://m.facebook.com/story.php?story_fbid=1&id=2", "https://www.facebook.com/watch/?v=1"):
            p = self._cfg()
            set_post("mybag", u, p)
            self.assertEqual(json.load(open(p, encoding="utf-8"))["post_urls"]["mybag"], u)

    def test_set_post_bad_json_untouched(self):
        from fbshare.main import set_post
        import tempfile
        p = os.path.join(tempfile.mkdtemp(), "config.json")
        open(p, "w").write("{ broken")
        with self.assertRaises(SystemExit):
            set_post("mybag", "https://www.facebook.com/x/posts/2", p)
        self.assertEqual(open(p).read(), "{ broken")


class T46_foreground_fix(unittest.TestCase):
    """Windows focus logic with the win32 calls replaced by a fake desktop: Chrome (hwnd 1), our terminal (hwnd 2), some other app (hwnd 3)."""
    def make(self, fg, activates=True, chrome_exists=True, flag=True, minimizes=False):
        from fbshare.human import PyAutoGuiBackend
        b = PyAutoGuiBackend.__new__(PyAutoGuiBackend)
        st = {"fg": fg, "activated": []}
        b._fg = lambda: st["fg"]
        b._chrome_hwnd_ok = lambda h: h == 1
        b._is_own_terminal = lambda h: h == 2
        b._find_chrome = lambda: 1 if chrome_exists else None
        def act(h):
            st["activated"].append(h)
            if activates:
                st["fg"] = h
        b._activate = act
        st["minimized"] = []
        def mini(h):
            st["minimized"].append(h)
            if minimizes:
                st["fg"] = 1                                       # Chrome was right behind the terminal
        b._minimize = mini
        b.describe_foreground = lambda: "exe#%s" % st["fg"]
        b._rect_of = lambda h: (0, 0, 1000, 700)
        b.allow_foreground_fix = flag
        import fbshare.human as H
        self._sleep = H.time.sleep
        H.time.sleep = lambda x: None
        self.addCleanup(lambda: setattr(H.time, "sleep", self._sleep))
        return b, st

    def test_chrome_in_front_is_fine_and_activates_nothing(self):
        b, st = self.make(1)
        self.assertEqual(b.window_rect(), (0, 0, 1000, 700))
        self.assertEqual(st["activated"], [])

    def test_own_terminal_in_front_brings_chrome_forward_once(self):
        b, st = self.make(2)
        self.assertEqual(b.window_rect(), (0, 0, 1000, 700))
        self.assertEqual(st["activated"], [1])
        self.assertFalse(b.allow_foreground_fix)
        st["fg"] = 2                                              # the terminal is in front again: now the pause must come back
        with self.assertRaises(RuntimeError):
            b.window_rect()

    def test_focus_refused_then_terminal_minimised_chrome_comes_front(self):
        b, st = self.make(2, activates=False, minimizes=True)
        self.assertEqual(b.window_rect(), (0, 0, 1000, 700))
        self.assertEqual(st["activated"], [1])                    # the fast path was tried first
        self.assertEqual(st["minimized"], [2])                    # only OUR terminal was minimised
        ev = b.pop_focus_events()
        self.assertEqual([(e["method"], e["ok"]) for e in ev], [("minimize", True)])
        self.assertEqual(ev[0]["before"], "exe#2")
        self.assertEqual(ev[0]["after"], "exe#1")
        self.assertFalse(b.allow_foreground_fix)

    def test_fast_path_does_not_minimise(self):
        b, st = self.make(2)
        b.window_rect()
        self.assertEqual(st["minimized"], [])
        self.assertEqual([e["method"] for e in b.pop_focus_events()], ["foreground"])
        self.assertEqual(b.pop_focus_events(), [])                # drained

    def test_minimised_but_something_else_is_behind_still_refuses(self):
        b, st = self.make(2, activates=False)                     # after minimising, fg stays 2 here: not Chrome
        with self.assertRaises(RuntimeError):
            b.window_rect()

    def test_other_app_in_front_is_never_minimised(self):
        b, st = self.make(3, activates=False, minimizes=True)
        with self.assertRaises(RuntimeError):
            b.window_rect()
        self.assertEqual((st["activated"], st["minimized"]), ([], []))

    def test_no_chrome_window_means_no_minimise(self):
        b, st = self.make(2, chrome_exists=False, minimizes=True)
        with self.assertRaises(RuntimeError):
            b.window_rect()
        self.assertEqual(st["minimized"], [])

    def test_driver_logs_focus_events_and_foreground_at_the_pause(self):
        import glob
        e = make_env(NAMES[:3], ask=lambda p, t: "q")
        be = e["be"]
        calls = {"n": 0}
        def wr():
            calls["n"] += 1
            raise RuntimeError("Chrome is not the foreground window")
        be.window_rect = wr
        be.describe_foreground = lambda: "WindowsTerminal.exe#77"
        be.pop_focus_events = lambda: [{"before": "WindowsTerminal.exe#77", "method": "minimize", "ok": False}]
        e["d"].no_recover = False
        with self.assertRaises(StopRun):
            e["d"].rect()
        text = "".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(e["mon"].dir, "log-*.jsonl")))
        self.assertIn('"event": "focus"', text)
        self.assertIn('"event": "chrome_not_active"', text)
        self.assertIn("WindowsTerminal.exe#77", text)

    def test_other_app_in_front_is_never_overridden(self):
        b, st = self.make(3)
        with self.assertRaises(RuntimeError):
            b.window_rect()
        self.assertEqual(st["activated"], [])

    def test_terminal_without_the_flag_still_refuses(self):
        b, st = self.make(2, flag=False)
        with self.assertRaises(RuntimeError):
            b.window_rect()
        self.assertEqual(st["activated"], [])

    def test_activation_that_fails_still_refuses(self):
        b, st = self.make(2, activates=False)
        with self.assertRaises(RuntimeError):
            b.window_rect()
        self.assertTrue(b.allow_foreground_fix)                   # may be tried again on the next check
        self.assertEqual(st["minimized"], [2])                    # it did try to hide our own terminal, nothing else
        self.assertEqual(b.pop_focus_events()[-1]["ok"], False)

    def test_no_chrome_window_at_all_refuses(self):
        b, st = self.make(2, chrome_exists=False)
        with self.assertRaises(RuntimeError):
            b.window_rect()

    def test_no_foreground_window_refuses(self):
        b, st = self.make(0)
        with self.assertRaises(RuntimeError):
            b.window_rect()

    def test_own_terminal_is_found_through_the_process_chain(self):
        from fbshare.human import PyAutoGuiBackend
        b = PyAutoGuiBackend.__new__(PyAutoGuiBackend)
        b._console_hwnd = lambda: 99
        b._pid_of = lambda h: {10: 500, 11: 600, 12: 700}[h]
        b._ancestor_pids = lambda: {500, 501, 502}              # WindowsTerminal (500) -> powershell -> py -> python
        b._exe_name = lambda h: "windowsterminal.exe"
        self.assertTrue(b._is_own_terminal(99))                   # our own console handle
        self.assertTrue(b._is_own_terminal(10))                   # a window of one of our ancestors
        self.assertFalse(b._is_own_terminal(11))                  # a DIFFERENT terminal (not our ancestor): never touched
        b._ancestor_pids = lambda: set()                          # chain unknown: fall back to the program name
        self.assertTrue(b._is_own_terminal(12))
        b._exe_name = lambda h: "chrome.exe"
        self.assertFalse(b._is_own_terminal(12))

    def test_answering_a_pause_arms_the_fix(self):
        e = make_env(NAMES[:3], ask=lambda prompt, t: "")
        e["be"].allow_foreground_fix = False
        e["d"].recover("chrome_not_active", "x", StopRun("x"), "window")
        self.assertTrue(e["be"].allow_foreground_fix)

    def test_main_arms_the_fix_at_start(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "fbshare", "main.py"), encoding="utf-8").read()
        self.assertIn("be.allow_foreground_fix = True", src)


class T47_reels_mode(unittest.TestCase):
    URL = "https://www.facebook.com/reel/2543044202772417"

    def env(self, mode="ok", label="", reel=True):
        e = make_env(NAMES[:3])
        if reel:
            e["d"].post_urls = {"p1": self.URL}
        e["w"].share_label = label
        e["w"].share_vision = mode
        n = {"reel": 0, "post": 0}
        orig = e["vis"].ask
        from fbshare import driver as D
        def ask(j, t):
            n["reel"] += t == D.T_SHARE_REEL
            n["post"] += t == D.T_SHARE
            return orig(j, t)
        e["vis"].ask = ask
        return e, n

    def test_reel_icon_with_no_label_is_clicked_inside_the_found_box(self):
        e, n = self.env()
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual((n["reel"], n["post"]), (2, 0))                 # reels prompt, and ALWAYS a second look

    def test_reel_label_variants(self):
        from fbshare.driver import Driver
        for ok in ("", "share icon", "Share", "مشاركة", "arrow", "سهم مشاركة"):
            self.assertTrue(Driver.reel_label_ok(ok), ok)
        for bad in ("like", "Like icon", "comment", "تعليق", "إعجاب", "more", "...", "mute", "volume", "close X"):
            self.assertFalse(Driver.reel_label_ok(bad), bad)

    def test_empty_label_is_refused_outside_reels(self):
        e, n = self.env(reel=False)
        self.assertNotEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["be"].moves, 0)
        self.assertEqual(n["reel"], 0)

    def test_reel_neighbour_icon_is_never_clicked(self):
        e, n = self.env(mode="like")
        bx, by, bw, bh = e["w"].share_box
        e["w"].like_box = (bx, by - int(bh * 2.2), bw, bh)                # the like icon sits one icon step above (rail spacing ~2.2 icon heights)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["be"].moves, 0)

    def test_reel_far_answer_is_never_clicked(self):
        e, n = self.env(mode="far")
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["be"].moves, 0)

    def test_reel_low_confidence_and_wrong_label(self):
        for mode in ("lowconf", "label", "nosize", "notfound"):
            e, n = self.env(mode=mode)
            self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed", mode)
            self.assertEqual(e["be"].moves, 0, mode)

    def test_reel_looks_that_disagree_never_click(self):
        e, n = self.env(mode=["ok", "border_shift20"] * 4)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["be"].moves, 0)

    def test_reel_limit_is_half_the_calibrated_size(self):
        e, n = self.env()
        cb = e["d"].calib.box("share")
        self.assertEqual(e["d"].s.reel_max_shift, 0.5)
        self.assertLessEqual(e["d"].s.reel_max_shift * cb[3], cb[3] / 2.0 + 1e-9)

    def test_reel_rail_may_sit_sideways_owner_view_but_not_vertically(self):
        e, n = self.env()
        bx, by, bw, bh = e["w"].share_box
        e["w"].share_box = (bx + 250, by, bw, bh)                          # owner view: the comments sidebar moves the whole reel sideways
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        e2, _ = self.env()
        bx, by, bw, bh = e2["w"].share_box
        e2["w"].share_box = (bx, by + 40, bw, bh)                           # a neighbouring icon's height: still refused
        self.assertEqual(e2["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e2["be"].moves, 0)

    def test_post_button_is_not_given_the_sideways_room(self):
        e, n = self.env(reel=False)
        bx, by, bw, bh = e["w"].share_box
        e["w"].share_box = (bx + 250, by, bw, bh)
        self.assertNotEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["be"].moves, 0)

    def test_refusal_is_logged_with_numbers(self):
        e, n = self.env()
        bx, by, bw, bh = e["w"].share_box
        e["w"].share_box = (bx, by + 40, bw, bh)
        e["d"].share_one("p1", "p1-d", "g0")
        import json, glob
        evs = []
        for f in glob.glob(os.path.join(e["mon"].dir, "log-*.jsonl")):
            evs += [json.loads(l) for l in open(f, encoding="utf-8")]
        self.assertTrue(any(x.get("event") == "share_refused" and x.get("why") and x.get("calibrated") and x.get("window") for x in evs))

    def test_reel_detection(self):
        e, n = self.env(reel=False)
        d = e["d"]
        d.post_urls = {"a": "https://www.facebook.com/reel/1", "b": "https://www.facebook.com/x/posts/1", "c": "https://www.facebook.com/reels/2", "d": ""}
        self.assertEqual([d.is_reel(p) for p in "abcdz"], [True, False, True, False, False])

    def test_identity_prompt_is_layout_neutral(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "fbshare", "driver.py"), encoding="utf-8").read()
        self.assertNotIn("top right corner", src)
        self.assertIn("account menu button", src)
        self.assertIn("right-to-left", src)


class T48_post_link_wrong_page(unittest.TestCase):
    """The configured link opens a different page (stale reel, FB redirect): skip with a clear Arabic note,
    never march into the Share-button pause. One patient re-look first; a model without the key keeps old behaviour."""
    def env(self, **kw):
        e = make_env(NAMES[:3], **kw)
        e["lines"] = []
        e["d"].out = e["lines"].append
        return e

    def test_wrong_page_skips_with_clear_note_and_never_hunts_share(self):
        from fbshare import driver as D
        e = self.env()
        e["w"].post_open = False                          # the link lands on the page profile, not the post
        orig, seen = e["vis"].ask, {"n": 0}
        def ask(j, t):
            if t == D.T_POST:
                seen["n"] += 1
            return orig(j, t)
        e["vis"].ask = ask
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(seen["n"], 3)                    # bounded: three looks, no more
        self.assertEqual(e["be"].navigations, 2)          # the first navigate plus ONE re-navigate (the first miss only waits)
        self.assertEqual(e["w"].steps.count("share"), 0)  # no Share click was ever attempted
        self.assertEqual(e["be"].moves, 0)
        self.assertTrue(any("set-post" in l for l in e["lines"]))   # Ahmed gets the fix-it line on the terminal
        self.assertEqual(e["d"].db.get_meta("dead:p1-d"), None)     # a wrong page is NOT a deleted post

    def test_slow_load_gets_one_patient_relook(self):
        from fbshare import driver as D
        e = self.env()
        e["w"].post_open = False
        orig, seen = e["vis"].ask, {"n": 0}
        def ask(j, t):
            if t == D.T_POST:
                seen["n"] += 1
                if seen["n"] >= 2:
                    e["w"].post_open = True             # the page finished loading by the second look
            return orig(j, t)
        e["vis"].ask = ask
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(seen["n"], 2)
        self.assertEqual(e["be"].navigations, 1)          # a patient second look found it: no re-navigate at all

    def test_deleted_text_still_dead_marks_and_short_circuits(self):
        e = self.env()
        e["w"].post_deleted = True
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(e["d"].db.get_meta("dead:p1-d"), "1")
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g1"), "skipped")   # the dead mark short-circuits the next group

    def test_navigate_is_logged_with_the_url(self):
        import glob
        e = self.env()
        e["d"].share_one("p1", "p1-d", "g0")
        evs = []
        for f in glob.glob(os.path.join(e["mon"].dir, "log-*.jsonl")):
            evs += [json.loads(l) for l in open(f, encoding="utf-8")]
        navs = [ev for ev in evs if ev.get("event") == "navigate"]
        self.assertTrue(navs)
        self.assertTrue(all(ev.get("url") for ev in navs))


class T49_import_respects_sheet_status(unittest.TestCase):
    """groups.csv may carry the tracker sheet's status column: only active rows are imported/kept; hold is the sheet's
    state (flippable both ways); program-set states (ambiguous, cooldown, rejections) are never resurrected by the file."""
    def rows(self, *specs):
        return [{"group_id": g, "page_id": p, "name": n, **({"status": s} if s is not None else {})} for g, p, n, s in specs]

    def test_non_active_new_rows_are_never_imported(self):
        from fbshare.db import DB
        db = DB(":memory:")
        res = db.import_groups(self.rows(("g1", "p1", "A", "active"), ("g2", "p1", "B", "hold"),
                                         ("g3", "p1", "C", "excluded"), ("g4", "p1", "D", None)))
        self.assertEqual((res["added"], res["skipped"]), (2, 2))
        self.assertIsNotNone(db.group("g1"))
        self.assertIsNotNone(db.group("g4"))
        self.assertIsNone(db.group("g2"))
        self.assertIsNone(db.group("g3"))

    def test_existing_active_row_flips_to_hold_and_stops_being_eligible(self):
        from fbshare.db import DB
        db = DB(":memory:")
        db.import_groups(self.rows(("g1", "p1", "A", None)))
        res = db.import_groups(self.rows(("g1", "p1", "A", "hold")))
        self.assertEqual(res["held"], 1)
        self.assertEqual(db.group("g1")["status"], "hold")
        self.assertEqual(db.eligible_groups("p1", 0, "2026-12-03", 3), [])

    def test_program_set_states_are_never_resurrected(self):
        from fbshare.db import DB
        db = DB(":memory:")
        db.import_groups(self.rows(("g1", "p1", "A", None), ("g2", "p1", "A", None)))   # same name in one page => ambiguous
        self.assertEqual(db.group("g1")["status"], "ambiguous")
        db.import_groups(self.rows(("g1", "p1", "A", "active")))
        self.assertEqual(db.group("g1")["status"], "ambiguous")

    def test_sheet_hold_comes_back_only_when_the_sheet_says_active(self):
        from fbshare.db import DB
        db = DB(":memory:")
        db.import_groups(self.rows(("g1", "p1", "A", None)))
        db.import_groups(self.rows(("g1", "p1", "A", "hold")))
        self.assertEqual(db.group("g1")["status"], "hold")
        res = db.import_groups(self.rows(("g1", "p1", "A", "active")))
        self.assertEqual(res["reactivated"], 1)
        self.assertEqual(db.group("g1")["status"], "active")

    def test_no_status_column_is_exactly_the_old_behaviour(self):
        from fbshare.db import DB
        db = DB(":memory:")
        res = db.import_groups(self.rows(("g1", "p1", "A", None)))
        self.assertEqual((res["added"], res["held"], res["reactivated"], res["skipped"]), (1, 0, 0, 0))
        self.assertEqual(db.group("g1")["status"], "active")


class T50_rolling_memory_and_smart_recover(unittest.TestCase):
    def env(self, recover_answer, hide_times=3):
        from fbshare import driver as D
        asked = []
        e = make_env(NAMES[:3], ask=lambda p, t: (asked.append(p), "s")[1])
        e["asked"] = asked
        be = e["be"]
        be.key = lambda name: be.keys.append(name)        # the pop-up closes; the Facebook screen underneath stays as it was
        e["lines"] = []
        e["d"].out = e["lines"].append
        orig = e["vis"].ask
        seen = {"hide": 0, "rec": 0}
        def ask(j, t):
            if t == D.T_MENU_OR_PICKER and seen["hide"] < hide_times:
                seen["hide"] += 1
                return {"page_state": "normal", "found": False, "confidence": 0.9, "text": "none"}
            if t == D.T_RECOVER:
                seen["rec"] += 1
                return {"page_state": "normal", **recover_answer, "confidence": 0.95}
            return orig(j, t)
        e["vis"].ask = ask
        e["seen"] = seen
        return e

    def test_memory_is_short_and_reaches_the_vision_object(self):
        e = make_env(NAMES[:3])
        e["d"].share_one("p1", "p1-d", "g0")
        ctx = e["vis"].context
        self.assertIn("typed the caption", ctx)
        self.assertLessEqual(len(e["d"].memory), 3)
        self.assertLessEqual(len(ctx.split("; ")), 3)

    def test_memory_resets_per_group_and_prompt_stays_strict(self):
        from fbshare.vision import GeminiVision
        v = GeminiVision.__new__(GeminiVision)
        v.context = ""
        self.assertEqual(v._context(), "")
        v.context = "clicked the Share button; typed the caption"
        c = v._context()
        self.assertIn("clicked the Share button", c)
        self.assertIn("screenshot is the only truth", c)
        self.assertLess(len(c), 700)

    def test_esc_recovery_by_vision_choice_then_continues(self):
        e = self.env({"found": True, "text": "esc || نافذة إعلان فوق الشاشة"}, hide_times=2)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["asked"], [])                          # no pause: the program handled it
        self.assertEqual(e["be"].keys.count("escape"), 1)
        self.assertEqual(e["d"].auto_recoveries, 1)

    def test_none_answer_never_presses_esc_and_pause_shows_description(self):
        e = self.env({"found": False, "text": "none || شاشة مشاركة فيسبوك لسه بتحمل"}, hide_times=99)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(e["d"].auto_recoveries, 0)
        self.assertTrue(any("شاشة مشاركة فيسبوك لسه بتحمل" in l for l in e["lines"]))
        self.assertEqual(e["w"].post_clicks, 0)

    def test_esc_recoveries_are_capped_per_group(self):
        e = self.env({"found": True, "text": "esc || إعلان"}, hide_times=99)
        e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["d"].auto_recoveries, e["s"].max_auto_recover_per_group)
        self.assertEqual(e["w"].post_clicks, 0)

    def test_low_confidence_esc_is_refused_and_disabled_setting_respected(self):
        e = self.env({"found": True, "text": "esc || x"}, hide_times=99)
        e["s"].autonomous_dismiss = False
        e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(e["seen"]["rec"], 0)
        self.assertEqual(e["d"].auto_recoveries, 0)



class T51_identity_on_clean_page(unittest.TestCase):
    PN = {"p1": "My Bag Page"}

    def env(self, **kw):
        e = make_env(NAMES[:3], page_names=self.PN, identity="Ahmed Personal", **kw)
        e["lines"] = []
        e["d"].out = e["lines"].append
        return e

    def test_switch_happens_on_facebook_home_then_post_opens(self):
        e = self.env()
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        urls = e["be"].urls
        self.assertEqual(urls[0], "https://www.facebook.com/")
        self.assertEqual(urls[1], "https://example/post")
        self.assertEqual(e["w"].identity, "My Bag Page")

    def test_already_the_page_skips_the_menu_dance_and_the_home_visit(self):
        e = make_env(NAMES[:3], page_names=self.PN, identity="My Bag Page")
        e["d"].identity_page = "p1"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["be"].urls, ["https://example/post"])

    def test_menu_already_showing_the_page_just_closes_it(self):
        e = make_env(NAMES[:3], page_names=self.PN, identity="My Bag Page")
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["d"].identity_page, "p1")
        self.assertNotIn("switchrow", [x for x in (e["w"].steps or [])])

    def test_menu_that_never_opens_pauses_with_the_shot_and_never_clicks_a_row(self):
        asked = []
        e = make_env(NAMES[:3], page_names=self.PN, identity="Ahmed Personal", ask=lambda p, t: (asked.append(p), "s")[1])
        e["lines"] = []
        e["d"].out = e["lines"].append
        e["w"].menu_never_opens = True
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(len(asked), 1)
        self.assertTrue(any("قايمة الحساب" in l for l in e["lines"]))
        self.assertNotEqual(e["w"].identity, "My Bag Page")
        self.assertEqual(e["w"].post_clicks, 0)

    def test_menu_opens_on_the_second_try(self):
        e = self.env()
        orig = e["vis"].ask
        seen = {"n": 0}
        from fbshare import driver as D
        def ask(j, t):
            if t == D.T_ACCOUNT_MENU:
                seen["n"] += 1
                if seen["n"] == 1:
                    return {"page_state": "normal", "found": False, "confidence": 0.0, "text": "none"}
            return orig(j, t)
        e["vis"].ask = ask
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(seen["n"], 2)

    def test_prompts_accept_dropdown_and_full_profiles_dialog(self):
        from fbshare import driver as D
        self.assertIn("ملفاتك الشخصية وصفحاتك", D.T_ACCOUNT_MENU)
        self.assertIn("dropdown", D.T_ACCOUNT_MENU)

    def test_row_click_names_the_program_chosen_row_for_both_forms(self):
        e = self.env()
        e["w"].menu_rows = ["Ahmed Personal", "شنطتي - My Bag Page"]
        asked = []
        orig = e["vis"].ask
        e["vis"].ask = lambda j, t: (asked.append(t), orig(j, t))[1]
        e["d"].share_one("p1", "p1-d", "g0")           # the sim would show the row text as the identity, so only the row click is asserted here
        row_tasks = [t for t in asked if "named exactly:" in t]
        self.assertEqual(len(row_tasks), 1)
        self.assertIn("شنطتي - My Bag Page", row_tasks[0])
        self.assertIn("تحديد الملف الشخصي", row_tasks[0])

    def test_row_pick_is_program_side_and_never_guesses(self):
        from fbshare.driver import Driver
        pick = Driver.pick_page_row
        self.assertEqual(pick(["Ahmed", "شنطتي - My Bag", "Other"], "My Bag"), "شنطتي - My Bag")
        self.assertEqual(pick(["Ahmed", "My Bag"], "My Bag"), "My Bag")
        self.assertIsNone(pick(["Ahmed", "My Bag Egypt", "My Bag Cairo"], "My Bag"))      # two candidates: refuse
        self.assertIsNone(pick(["Ahmed", "Other"], "My Bag"))
        self.assertIsNone(pick(["My Bag", "My Bag"], "My Bag"))                           # duplicate exact rows: refuse

    def test_page_not_in_menu_fails_without_clicking(self):
        e = self.env()
        e["w"].menu_rows = ["Ahmed Personal", "Some Other Page"]
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertNotEqual(e["w"].identity, "My Bag Page")
        self.assertEqual(e["w"].post_clicks, 0)


class T52_full_profile_list_flow(unittest.TestCase):
    PN = {"p1": "My Bag Page"}

    def env(self, **kw):
        e = make_env(NAMES[:3], page_names=self.PN, identity="Ahmed Personal", **kw)
        e["lines"] = []
        e["d"].out = e["lines"].append
        return e

    def tasks(self, e):
        asked = []
        orig = e["vis"].ask
        e["vis"].ask = lambda j, t: (asked.append(t), orig(j, t))[1]
        return asked

    def test_exact_sequence_menu_then_see_all_then_panel_then_row_then_post_link(self):
        from fbshare import driver as D
        e = self.env()
        asked = self.tasks(e)
        e["w"].owner_name = "My Bag Page"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        order = [("menu" if t == D.T_ACCOUNT_MENU else "see_all" if t == D.T_SEE_ALL else "panel" if t == D.T_PROFILE_PANEL
                  else "row" if "named exactly:" in t else "switch" if t == D.T_SWITCH_DONE else "owner" if t == D.T_OWNER
                  else "post" if t == D.T_POST else None) for t in asked]
        order = [x for x in order if x]
        i = lambda k: order.index(k)
        self.assertTrue(i("menu") < i("see_all") < order.index("panel", i("see_all")) < i("row") < i("switch") < i("post") < i("owner"))
        self.assertEqual(e["be"].urls[0], "https://www.facebook.com/")
        self.assertEqual(e["be"].urls[-1], "https://example/post")
        self.assertEqual(e["w"].identity, "My Bag Page")

    def test_panel_that_never_opens_pauses_and_never_clicks_a_row(self):
        asked = []
        e = make_env(NAMES[:3], page_names=self.PN, identity="Ahmed Personal", ask=lambda p, t: (asked.append(p), "s")[1])
        e["lines"] = []
        e["d"].out = e["lines"].append
        e["w"].panel_never_opens = True
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertEqual(len(asked), 1)
        self.assertTrue(any("كل الملفات الشخصية" in l for l in e["lines"]))
        self.assertNotEqual(e["w"].identity, "My Bag Page")
        self.assertEqual(e["w"].post_clicks, 0)

    def test_panel_row_pick_refuses_ambiguous_rows(self):
        e = self.env()
        e["w"].menu_rows = ["Ahmed Personal", "My Bag Page Egypt", "My Bag Page Cairo"]
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertNotEqual(e["w"].identity, "My Bag Page")

    def test_owner_check_different_name_stops_the_group(self):
        e = self.env()
        e["w"].owner_name = "Ahmed Personal"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["w"].post_clicks, 0)
        self.assertIsNone(e["d"].identity_page)

    def test_owner_not_readable_is_no_verdict_composer_guards_decide(self):
        e = self.env()                                   # sim returns found:false for the owner read
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")

    def test_owner_check_runs_only_right_after_a_switch(self):
        from fbshare import driver as D
        e = make_env(NAMES[:3], page_names=self.PN, identity="My Bag Page")
        asked = self.tasks(e)
        e["d"].identity_page = "p1"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertNotIn(D.T_OWNER, asked)
        self.assertNotIn(D.T_PROFILE_PANEL, asked)

    def test_already_the_page_in_the_dropdown_skips_the_panel(self):
        from fbshare import driver as D
        e = make_env(NAMES[:3], page_names=self.PN, identity="My Bag Page")
        asked = self.tasks(e)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertNotIn(D.T_SEE_ALL, asked)

    def test_prompts_cover_both_titles_and_the_see_all_button(self):
        from fbshare import driver as D
        self.assertIn("تحديد الملف الشخصي", D.T_PROFILE_PANEL)
        self.assertIn("عرض كل الملفات الشخصية", D.T_SEE_ALL)
        self.assertIn("تم التبديل إلى", D.T_SWITCH_DONE)
        self.assertIn("تعليق باسم", D.T_OWNER)


class T53_identity_guard_and_pacing(unittest.TestCase):
    PN = {"p1": "My Bag Page"}

    def test_toast_naming_another_page_stops_the_group(self):
        e = make_env(NAMES[:3], page_names=self.PN, identity="Ahmed Personal")
        e["w"].switched_name = "Khatwa"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertIsNone(e["d"].identity_page)
        self.assertEqual(e["w"].post_clicks, 0)

    def test_toast_naming_the_page_is_fine_and_unreadable_toast_is_no_verdict(self):
        e = make_env(NAMES[:3], page_names=self.PN, identity="Ahmed Personal")
        e["w"].switched_name = "My Bag Page"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        e2 = make_env(NAMES[:3], page_names=self.PN, identity="Ahmed Personal")
        self.assertEqual(e2["d"].share_one("p1", "p1-d", "g0"), "posted")

    def test_only_one_switch_confirmation_look(self):
        from fbshare import driver as D
        e = make_env(NAMES[:3], page_names=self.PN, identity="Ahmed Personal")
        asked = []
        orig = e["vis"].ask
        e["vis"].ask = lambda j, t: (asked.append(t), orig(j, t))[1]
        e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(asked.count(D.T_SWITCH_DONE), 1)

    def test_vision_rate_raised(self):
        from fbshare.config import Settings
        self.assertEqual(Settings().vision_rpm_internal, 12)


class T53_row_pick_hardening(unittest.TestCase):
    PN = {"p1": "My Bag Page"}
    URL = "https://www.facebook.com/reel/2543044202772417"

    def env(self, **kw):
        e = make_env(NAMES[:3], page_names=self.PN, identity="Ahmed Personal", **kw)
        e["d"].out = lambda *a, **k: None
        return e

    def test_near_match_picks_one_clear_row(self):
        from fbshare.driver import Driver
        pick = Driver.pick_page_row
        self.assertEqual(pick(["Ahmed Elsayed", "\u0634\u0646\u0637\u064a - My Bag", "\u062e\u0637\u0648\u0629 - Khatwa"], "\u0634\u0646\u0637\u062a\u064a - My Bag"),
                         "\u0634\u0646\u0637\u064a - My Bag")
        self.assertIsNone(pick(["Ahmed Elsayed", "Khatwa"], "\u0634\u0646\u0637\u062a\u064a - My Bag"))
        self.assertIsNone(pick(["Cairo Shop", "Cairo Shap"], "Cairo Shep"))               # two near rows: refuse

    def test_row_with_other_label_is_never_clicked(self):
        e = self.env()
        e["w"].row_label_read = "Ahmed Personal"
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["w"].post_clicks, 0)
        self.assertNotEqual(e["w"].identity, "My Bag Page")

    def test_row_click_on_header_avatar_is_refused(self):
        e = self.env()
        e["w"].row_at_avatar = True
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "failed")
        self.assertEqual(e["w"].post_clicks, 0)

    def test_found_but_off_position_share_does_not_press_escape(self):
        e, n = T47_reels_mode.env(self)
        bx, by, bw, bh = e["w"].share_box
        e["w"].share_box = (bx, by + 40, bw, bh)
        calls = []
        e["d"].smart_recover = lambda *a, **k: (calls.append(1), False)[1]
        e["d"].share_one("p1", "p1-d", "g0")
        self.assertEqual(calls, [])

    def test_recover_prompt_says_none_for_a_reel(self):
        from fbshare import driver as D
        self.assertIn("REEL (Escape would close the reel)", D.T_RECOVER)



class T54_real_screens(unittest.TestCase):
    """Scenarios built from Ahmed's own screenshots of the Page-owner view: a 1920x1020 window, the screenshot sent to vision is 960 px wide
    (scale 0.5), the comments panel on the left, the reel icon rail (like, comment, SHARE, more) at about x=525 y=835 on the 0-1000 grid."""
    URL = "https://www.facebook.com/reel/2543044202772417"
    RECT = (0, 0, 1920, 1020)
    SIZE = (960, 510)
    PAGE = "\u0634\u0646\u0637\u062a\u064a - My Bag"
    KHATWA = "\u062e\u0637\u0648\u0629 - Khatwa"

    def calib(self, cx_frac):
        from fbshare.calibration import Calibration
        from sim import SIM_BOXES
        cx, cy = cx_frac * 1920, 0.835 * 1020
        pts = {n: {"box": list(b), "sig": [100] * 16, "check": n != "result1"} for n, b in SIM_BOXES.items() if n != "menu_group"}
        pts["share"] = {"box": [int(cx - 24), int(cy - 24), 48, 48], "sig": [100] * 16, "check": False}
        return Calibration({"version": 1, "zoom": 100, "window": {"w": 1920, "h": 1020}, "points": pts})

    def ans(self, x=525, y=835, w=40, h=40, conf=1.0, text="share icon"):
        return {"page_state": "normal", "found": True, "x": x, "y": y, "w": w, "h": h, "confidence": conf, "text": text}

    def guard(self, cx_frac, **kw):
        e = make_env(NAMES[:3])
        e["d"].calib = self.calib(cx_frac)
        return e["d"].share_box(self.ans(**kw), 0.5, (0, 0), self.RECT, self.SIZE, True)

    def test_owner_view_arrow_is_accepted_whatever_the_calibrated_layout(self):
        # calibrated with NO comments panel (rail right of centre) or WITH it (same spot), or the rail moved the other way
        for frac in (0.525, 0.585, 0.64, 0.46, 0.30):
            box, why, border = self.guard(frac)
            self.assertIsNone(why, "calibrated rail at %.3f: %s" % (frac, why))
            self.assertIsNotNone(box)

    def test_all_three_looks_gemini_gave_in_the_real_log_are_accepted(self):
        for x, y in ((530, 836), (526, 836), (526, 827)):
            box, why, _ = self.guard(0.585, x=x, y=y)
            self.assertIsNone(why, (x, y, why))

    def test_arrow_moved_too_far_or_vertically_is_still_refused(self):
        self.assertEqual(self.guard(0.95)[1], "too far from the usual place")                # 0.43 of the window away sideways
        box, why, _ = self.guard(0.525, y=835 + 70)                                          # the next icon down
        self.assertIsNotNone(why)
        box, why, _ = self.guard(0.525, text="\u0623\u0639\u062c\u0628\u0646\u064a")        # label says Like
        self.assertIsNotNone(why)

    def run_reel(self, cx_frac, modes="ok", asks=None):
        e = make_env(NAMES[:3])
        e["d"].post_urls = {"p1": self.URL}
        e["d"].calib = self.calib(cx_frac)
        w = e["w"]
        w.rect = self.RECT
        w.share_box = (970, 814, 77, 77)             # the real icon in window pixels (525/1000*960/0.5 = 1008 centre)
        e["be"].screenshot = lambda: (b"JPEG", 0.5, (0, 0), self.SIZE)
        orig = e["vis"].ask
        from fbshare import driver as D
        seq = list(modes) if isinstance(modes, list) else None
        def ask(j, t):
            if asks is not None:
                asks.append(t)
            if t == D.T_SHARE_REEL:
                if seq and seq[0] == "notfound":
                    seq.pop(0)
                    return {"page_state": "normal", "found": False, "confidence": 0.9, "text": ""}
                if seq:
                    seq.pop(0)
                return self.ans(x=525 + w.__dict__.get("jit", 0))
            return orig(j, t)
        e["vis"].ask = ask
        return e

    def test_end_to_end_owner_view_reel_posts_with_both_layouts(self):
        for frac in (0.525, 0.585):
            e = self.run_reel(frac)
            self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted", frac)
            self.assertEqual(e["be"].moves > 0, True)

    def test_dark_loading_reel_waits_and_never_hunts_share(self):
        # the reel is dark / paused / loading: T_POST says not yet, twice; the program waits, looks again and only then looks for Share
        from fbshare import driver as D
        e = self.run_reel(0.585)
        order = []
        inner = e["vis"].ask
        posts = [False, False, True]
        def ask(j, t):
            order.append(t)
            if t == D.T_POST:
                r = inner(j, t)
                r = dict(r)
                r["found"] = posts.pop(0) if posts else True
                return r
            return inner(j, t)
        e["vis"].ask = ask
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        first_share = order.index(D.T_SHARE_REEL)
        self.assertEqual(order[:first_share].count(D.T_POST), 3)
        self.assertNotIn(D.T_RECOVER, order[:first_share])
        self.assertNotIn(D.T_OVERLAY, order[:first_share])
        self.assertNotIn("escape", e["be"].keys)

    def test_reel_never_loading_is_skipped_without_share_hunt(self):
        from fbshare import driver as D
        e = self.run_reel(0.585)
        order = []
        inner = e["vis"].ask
        def ask(j, t):
            order.append(t)
            if t == D.T_POST:
                r = dict(inner(j, t))
                r["found"] = False
                return r
            return inner(j, t)
        e["vis"].ask = ask
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "skipped")
        self.assertNotIn(D.T_SHARE_REEL, order)
        self.assertEqual(e["w"].post_clicks, 0)

    def test_dark_reel_share_not_yet_visible_waits_without_escape(self):
        e = self.run_reel(0.585, modes=["notfound"])
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertNotIn("escape", e["be"].keys)

    def pick_env(self, rows, identity, read=None):
        e = make_env(NAMES[:3], page_names={"p1": self.PAGE}, identity=identity)
        e["d"].out = lambda *a, **k: None
        e["w"].menu_rows = rows
        if read:
            e["w"].row_label_read = read
        return e

    def test_dropdown_order_my_bag_on_top(self):
        e = self.pick_env([self.PAGE, "Ahmed Elsayed", self.KHATWA], self.PAGE)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")

    def test_dropdown_order_khatwa_on_top_lands_on_my_bag(self):
        e = self.pick_env([self.KHATWA, "Ahmed Elsayed", self.PAGE], self.KHATWA)
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["w"].switch_to, self.PAGE)
        self.assertEqual(e["w"].identity, self.PAGE)

    def test_dropdown_order_ahmed_on_top_lands_on_my_bag(self):
        e = self.pick_env(["Ahmed Elsayed", self.KHATWA, self.PAGE], "Ahmed Elsayed")
        self.assertEqual(e["d"].share_one("p1", "p1-d", "g0"), "posted")
        self.assertEqual(e["w"].switch_to, self.PAGE)

    def test_misread_row_label_still_lands_on_my_bag(self):
        e = self.pick_env([self.KHATWA, "Ahmed Elsayed", "\u0634\u0646\u0637\u064a - My Bag"], self.KHATWA)
        e["w"].row_label_read = "\u0634\u0646\u0637\u064a - My Bag"
        e["d"].share_one("p1", "p1-d", "g0")
        # the click goes to the near-match row and never to Khatwa. (The later exact identity checks may still refuse a misread name: that is the safe side.)
        self.assertEqual(e["w"].switch_to, "\u0634\u0646\u0637\u064a - My Bag")
        self.assertNotIn("Khatwa", e["w"].identity or "")
        self.assertEqual(e["w"].post_clicks, 0 if e["w"].identity != self.PAGE else e["w"].post_clicks)

    def test_khatwa_row_is_never_picked(self):
        from fbshare.driver import Driver
        for rows in ([self.KHATWA, "Ahmed Elsayed", self.PAGE], [self.PAGE, "Ahmed Elsayed", self.KHATWA]):
            self.assertEqual(Driver.pick_page_row(rows, self.PAGE), self.PAGE)
        self.assertIsNone(Driver.pick_page_row([self.KHATWA, "Ahmed Elsayed"], self.PAGE))


from fbshare import updater


class T55_updater_uses_api(unittest.TestCase):
    CFG = {"repo": "ahmed/fbshare", "branch": "main", "allow_unsigned": True}

    def setUp(self):
        self.t = T34_self_update("test_newer_version_updates_code_only")
        self.root = self.t.root() if hasattr(self.t, "root") else None

    def run_update(self, fetch, cfg=None):
        import tempfile
        r = tempfile.mkdtemp()
        os.makedirs(os.path.join(r, "fbshare"))
        for f in ("__init__.py", "main.py", "driver.py"):
            open(os.path.join(r, "fbshare", f), "w").write("")
        open(os.path.join(r, "VERSION"), "w").write("1.0.0\n")
        lines = []
        return updater.maybe_update(r, cfg or self.CFG, lines.append, fetch=fetch), lines, r

    def test_version_and_zip_come_from_the_github_api_not_the_cdn(self):
        calls = []
        res, lines, r = self.run_update(self.t.fetcher("1.1.0", self.t.make_zip(), calls))
        self.assertEqual(res, "updated:1.1.0")
        self.assertIn("api.github.com/repos/ahmed/fbshare/contents/VERSION?ref=main&_=", calls[0])
        self.assertIn("api.github.com/repos/ahmed/fbshare/zipball/main", calls[1])
        self.assertFalse(any("raw.githubusercontent" in c or "/archive/" in c for c in calls))

    def test_cache_buster_changes_with_time(self):
        import time as _t
        real = _t.time
        try:
            updater.time.time = lambda: 1000.0
            a = updater.urls({"repo": "a/b"})[0]
            updater.time.time = lambda: 1007.0
            b = updater.urls({"repo": "a/b"})[0]
        finally:
            updater.time.time = real
        self.assertNotEqual(a, b)

    def test_api_failure_falls_back_to_the_cdn_urls(self):
        calls = []
        inner = self.t.fetcher("1.1.0", self.t.make_zip(), calls)
        def f(url, headers, timeout):
            if "api.github.com" in url:
                calls.append(url)
                raise OSError("rate limited")
            return inner(url, headers, timeout)
        res, lines, r = self.run_update(f)
        self.assertEqual(res, "updated:1.1.0")
        self.assertTrue(len(calls) >= 1)                                   # the API was tried first
        self.assertTrue(any("trying the raw URL" in l for l in lines))

    def test_zip_api_failure_falls_back_to_the_archive_url(self):
        z = self.t.make_zip()
        seen = []
        def f(url, headers, timeout):
            seen.append(url)
            if url.split("?")[0].endswith("VERSION"):
                return b"1.1.0"
            if "api.github.com" in url:
                raise OSError("zip refused")
            return z
        res, lines, r = self.run_update(f)
        self.assertEqual(res, "updated:1.1.0")
        self.assertTrue(any("/archive/refs/heads/main.zip?cb=" in u for u in seen))

    def test_token_config_keeps_the_api_and_does_not_fall_back(self):
        seen = []
        def f(url, headers, timeout):
            seen.append(url)
            raise OSError("down")
        res, lines, r = self.run_update(f, dict(self.CFG, token="T"))
        self.assertEqual(res, "failed")
        self.assertFalse(any("raw.githubusercontent" in u for u in seen))

    def test_a_push_is_seen_at_once_current_version_is_noop(self):
        calls = []
        res, lines, r = self.run_update(self.t.fetcher("1.0.0", self.t.make_zip(), calls))
        self.assertEqual(res, "current")
        self.assertEqual(len(calls), 1)


class T56_run_recording(unittest.TestCase):
    def mk(self, tmp=None, **kw):
        import tempfile
        from fbshare import recorder as R
        from PIL import Image
        folder = tmp or tempfile.mkdtemp()
        t = {"now": 1_780_000_000.0}
        rc = R.RunClock(lambda: t["now"])
        grabs = {"n": 0}
        def grab():
            grabs["n"] += 1
            return Image.new("RGB", (960, 510), (grabs["n"] * 7 % 255, 40, 90))
        rec = R.Recorder(folder, grab, rc, R.RecLog(folder), interval=1.0, chunk_seconds=5.0, width=480, sleep=lambda s: None, **kw)
        return R, rec, rc, t, folder

    def drive(self, rec, t, seconds):
        for _ in range(seconds):
            rec.step()
            t["now"] += 1.0

    def test_chunks_are_5_seconds_and_named_with_the_run_clock(self):
        R, rec, rc, t, folder = self.mk()
        self.drive(rec, t, 16)
        names = sorted(os.path.basename(p) for p in rec.chunks)
        self.assertEqual(len(names), 3)
        secs = [int(R.CHUNK_RE.match(n).group(1)) for n in names]
        self.assertEqual(secs, [0, 5, 10])
        from PIL import Image
        im = Image.open(os.path.join(folder, names[0]))
        self.assertEqual(im.n_frames, 5)
        self.assertEqual(im.width, 480)

    def test_transcript_stamps_are_monotonic_even_if_the_wall_clock_jumps_back(self):
        R, rec, rc, t, folder = self.mk()
        tr = R.Transcript(folder, rc)
        t["now"] += 12.3
        tr.add("T_SHARE_REEL", "PROMPT-A", "REPLY-A", "gemini-3.5-flash-lite")
        t["now"] -= 100                                     # clock jumps backwards
        tr.add("T_POST", "PROMPT-B", "REPLY-B", "gemini-3.5-flash-lite")
        t["now"] += 500
        tr.add("T_OVERLAY", "PROMPT-C", "REPLY-C", "m", ok=False)
        rows = [json.loads(l) for l in open(tr.jsonl, encoding="utf-8")]
        ts = [r_["t"] for r_ in rows]
        self.assertEqual(ts, sorted(ts))
        self.assertAlmostEqual(ts[0], 12.3, places=2)
        txt = open(tr.txt, encoding="utf-8").read()
        self.assertIn("T+00:00:12.300", txt)
        self.assertIn("PROMPT-A", txt); self.assertIn("REPLY-C", txt); self.assertIn("FAILED", txt)

    def test_a_transcript_moment_maps_to_the_chunk_that_shows_it(self):
        R, rec, rc, t, folder = self.mk()
        tr = R.Transcript(folder, rc)
        for sec in range(16):
            rec.step()
            if sec == 7:
                tr.add("T_SHARE_REEL", "p", "r", "m")
            t["now"] += 1.0
        row = json.loads(open(tr.jsonl, encoding="utf-8").readline())
        starts = sorted(int(R.CHUNK_RE.match(os.path.basename(p)).group(1)) for p in rec.chunks)
        chunk_start = max(s for s in starts if s <= row["t"])
        self.assertEqual(chunk_start, 5)
        self.assertIn("video chunk T%06ds+" % chunk_start, open(tr.txt, encoding="utf-8").read())

    def test_encoder_failure_kills_the_recorder_thread_silently(self):
        import threading, time as _t
        def bad(frames, path):
            raise RuntimeError("encoder exploded")
        R, rec, rc, t, folder = self.mk(encoder=bad)
        rec.sleep = lambda s: _t.sleep(0.001)
        rec.chunk_seconds = 2.0
        g0 = rec.grab
        def ticking():
            t["now"] += 1.0                                  # the run clock moves on with every frame
            return g0()
        rec.grab = ticking
        rec.start()
        for _ in range(500):
            if rec.dead:
                break
            _t.sleep(0.01)
        self.assertTrue(rec.dead)
        rec.thread.join(2)
        self.assertFalse(rec.thread.is_alive())                  # the thread ended, nothing escaped to the caller
        self.assertIn("stopped itself", open(os.path.join(folder, "recorder.log"), encoding="utf-8").read())

    def test_grab_errors_never_stop_the_recorder(self):
        R, rec, rc, t, folder = self.mk()
        def boom():
            raise RuntimeError("screenshot is completely black")
        rec.grab = boom
        self.drive(rec, t, 40)
        self.assertFalse(rec.dead)
        self.assertEqual(rec.frames_grabbed, 0)

    def test_disk_cap_deletes_oldest_chunks(self):
        R, rec, rc, t, folder = self.mk(max_mb=0.0001)
        self.drive(rec, t, 30)
        self.assertLessEqual(len(rec.chunks), 2)
        self.assertEqual(sorted(f for f in os.listdir(folder) if f.endswith(".gif")), sorted(os.path.basename(p) for p in rec.chunks))

    def test_telegram_send_never_blocks_and_failures_are_swallowed(self):
        import threading, time as _t
        R, rec, rc, t, folder = self.mk()
        gate = threading.Event()
        sent = []
        def post(method, fields, field, filename, data):
            gate.wait(5)
            sent.append((method, fields["chat_id"], filename))
            raise OSError("https://api.telegram.org/bot123456:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA/send blocked")
        sender = R.TelegramSender("123456:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", "-5515055082", R.RecLog(folder), post=post, sleep=lambda s: None, max_queue=3)
        sender.start()
        p = os.path.join(folder, "x.gif")
        open(p, "wb").write(b"GIF89a")
        t0 = _t.time()
        for _ in range(20):
            sender.send_chunk(p, "c")                       # the worker is stuck in post(): these must still return at once
        self.assertLess(_t.time() - t0, 0.5)
        self.assertLessEqual(sender.q.qsize(), 3)
        gate.set()
        for _ in range(200):
            if sender.failed >= 4:
                break
            _t.sleep(0.01)
        sender.stop()
        self.assertGreaterEqual(sender.failed, 1)
        self.assertEqual(sent[0][1], "-5515055082")
        log = open(os.path.join(folder, "recorder.log"), encoding="utf-8").read()
        self.assertNotIn("AAAAAAAAAAAA", log)               # the token never reaches a log
        self.assertNotIn("123456:", log)

    def test_sender_without_a_token_is_off(self):
        R, rec, rc, t, folder = self.mk()
        s = R.TelegramSender(None, "-1", R.RecLog(folder))
        s.start()
        s.send_chunk("nofile.gif")
        self.assertFalse(s.active)
        self.assertTrue(s.q.empty())

    def test_run_recording_bundle_never_raises(self):
        import tempfile, time as _t
        from fbshare import recorder as R
        s = Settings()
        s.recording_transcript_every = 0.5
        def grab():
            raise RuntimeError("no window")
        def post(*a, **k):
            raise OSError("no network")
        rr = R.RunRecording(tempfile.mkdtemp(), "run-x", grab, s, token="123456:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", chat_id="-5515055082",
                            sleep=lambda s_: _t.sleep(0.001), post=post)
        rr.start()
        rr.on_exchange("T_POST", "prompt", "reply", "m", True)
        _t.sleep(0.2)
        rr.stop()
        self.assertTrue(os.path.exists(os.path.join(rr.folder, "gemini_chat.txt")))

    def test_run_recording_with_unwritable_folder_is_just_off(self):
        from fbshare import recorder as R
        rr = R.RunRecording("/proc/definitely/not/writable", "run-x", lambda: None, Settings())
        rr.start()
        rr.on_exchange("T", "p", "r")
        rr.stop()

    def test_vision_callback_gets_prompt_and_full_reply_and_cannot_break_the_call(self):
        got = []
        def http(url, headers, body):
            return 200, json.dumps({"candidates": [{"content": {"parts": [{"text": '{"page_state":"normal","found":true,"x":1,"y":2,"confidence":0.9,"text":"ok"}'}]}}]})
        clock = Clock()
        v = GeminiVision(DB(":memory:"), Settings(), lambda: ["k"], http=http, clock=clock.now, sleep=clock.sleep)
        v.on_exchange = lambda task, p, r, m, ok: got.append((task, p, r, m, ok))
        res = v.ask(b"x", "TASK-TEXT")
        self.assertTrue(res["found"])
        self.assertEqual(got[0][0], "TASK-TEXT")
        self.assertTrue(got[0][1].startswith("You look at ONE screenshot") and got[0][1].endswith("TASK-TEXT"))
        self.assertIn('"found":true', got[0][2])
        v2 = GeminiVision(DB(":memory:"), Settings(), lambda: ["k"], http=http, clock=clock.now, sleep=clock.sleep)
        def raising(*a):
            raise RuntimeError("callback bug")
        v2.on_exchange = raising
        self.assertTrue(v2.ask(b"x", "T")["found"])

    def test_main_start_recording_is_off_by_setting_and_never_raises(self):
        from fbshare import main as M
        s = Settings(); s.recording_enabled = False
        self.assertIsNone(M.start_recording(s, {}, None, None, None))
        s2 = Settings(); s2.recording_enabled = True
        self.assertIsNone(M.start_recording(s2, {"recording": {"enabled": False}}, None, None, None))
        self.assertIsNone(M.start_recording(s2, None, None, None, None))        # bad input: swallowed

    def test_task_names_for_the_transcript(self):
        from fbshare import main as M
        from fbshare import driver as D
        self.assertEqual(M._task_name(D.T_SHARE_REEL), "T_SHARE_REEL")
        self.assertEqual(M._task_name("the row for the profile or page named exactly: x"), "T_ROW_CLICK")



class T57_telegram_find(unittest.TestCase):
    def fake(self, good_ids, groups=None, me=True, log=None):
        def call(token, method, params=None, timeout=20):
            if log is not None:
                log.append((method, dict(params or {})))
            if method == "getMe":
                return (True, {"username": "TrendStore777_bot"}) if me else (False, "HTTP 401: Unauthorized")
            if method == "sendMessage":
                if str(params["chat_id"]) in good_ids:
                    return True, {}
                return False, "HTTP 400: Bad Request: chat not found"
            if method == "getUpdates":
                return True, [{"my_chat_member": {"chat": {"id": int(k), "type": "supergroup", "title": v}}} for k, v in (groups or {}).items()]
            return False, "x"
        return call

    def test_minus_100_form_is_tried_and_reported(self):
        from fbshare.recorder import telegram_find
        calls = []
        good, lines = telegram_find("T", "-5515055082", self.fake({"-1005515055082"}, log=calls))
        self.assertEqual(good, "-1005515055082")
        self.assertEqual([c[1]["chat_id"] for c in calls if c[0] == "sendMessage"], ["-5515055082", "-1005515055082"])
        self.assertTrue(any("-1005515055082" in l for l in lines))
        self.assertTrue(any("@TrendStore777_bot" in l for l in lines))

    def test_given_id_that_works_is_not_changed(self):
        from fbshare.recorder import telegram_find
        good, lines = telegram_find("T", "-1005515055082", self.fake({"-1005515055082"}))
        self.assertEqual(good, "-1005515055082")

    def test_single_group_seen_by_the_bot_is_found(self):
        from fbshare.recorder import telegram_find
        good, lines = telegram_find("T", "-5515055082", self.fake({"-1009999"}, groups={"-1009999": "Test"}))
        self.assertEqual(good, "-1009999")

    def test_no_group_seen_says_what_to_do_and_gives_telegrams_reason(self):
        from fbshare.recorder import telegram_find
        good, lines = telegram_find("T", "-5515055082", self.fake(set()))
        self.assertIsNone(good)
        txt = "\n".join(lines)
        self.assertIn("chat not found", txt)
        self.assertIn("ضيف البوت", txt)

    def test_several_groups_are_listed_not_guessed(self):
        from fbshare.recorder import telegram_find
        good, lines = telegram_find("T", "-5515055082", self.fake(set(), groups={"-1001": "A", "-1002": "B"}))
        self.assertIsNone(good)
        self.assertIn("-1001 = A", "\n".join(lines))

    def test_bad_token_is_said_plainly(self):
        from fbshare.recorder import telegram_find
        good, lines = telegram_find("T", "-1", self.fake(set(), me=False))
        self.assertIsNone(good)
        self.assertIn("التوكن", lines[0])

    def test_working_id_is_saved_with_a_backup(self):
        import tempfile
        from fbshare import main as M
        d = tempfile.mkdtemp(); p = os.path.join(d, "config.json")
        json.dump({"pages": ["a"], "recording": {"enabled": True}}, open(p, "w"))
        M.save_chat_id("-1005515055082", p)
        c = json.load(open(p))
        self.assertEqual(c["recording"]["telegram_chat_id"], "-1005515055082")
        self.assertTrue(c["recording"]["enabled"] and c["pages"] == ["a"])
        self.assertTrue(os.path.exists(p + ".bak-telegram"))


class T58_recording_before_chrome_is_known(unittest.TestCase):
    class D:
        pass

    class B:
        def __init__(self):
            self.calls = []

        def _grab(self, *a):
            self.calls.append(a)
            return "IMG"

    def test_no_rect_yet_records_the_whole_desktop(self):
        from fbshare import main as M
        d, b = self.D(), self.B()
        g = M.make_grab(d, b, True)
        self.assertEqual(g(), "IMG")
        self.assertEqual(b.calls, [()])

    def test_known_rect_records_just_the_window(self):
        from fbshare import main as M
        d, b = self.D(), self.B()
        d.last_window_rect = (10, 20, 800, 600)
        self.assertEqual(M.make_grab(d, b, True)(), "IMG")
        self.assertEqual(b.calls, [(10, 20, 800, 600)])

    def test_fallback_can_be_switched_off(self):
        from fbshare import main as M
        d, b = self.D(), self.B()
        self.assertIsNone(M.make_grab(d, b, False)())
        self.assertEqual(b.calls, [])

    def test_paused_run_still_makes_chunks_and_a_start_line(self):
        import tempfile, time as _t
        from fbshare import recorder as R
        from PIL import Image
        s = Settings(); s.recording_frame_interval = 0.05; s.recording_chunk_seconds = 0.2
        posts = []
        def post(method, fields, field, filename, data):
            posts.append((method, field, fields.get("text") or fields.get("caption")))
        d, b = self.D(), self.B()
        b._grab = lambda *a: Image.new("RGB", (960, 510), (10, 20, 30))      # the driver never learns a rect (paused at the first check)
        from fbshare import main as M
        rr = R.RunRecording(tempfile.mkdtemp(), "run-y", M.make_grab(d, b, True), s, token="123456:" + "A" * 30, chat_id="-1", post=post)
        rr.sender.min_gap = 0
        rr.start()
        _t.sleep(1.2)
        rr.stop()
        self.assertTrue([f for f in os.listdir(rr.folder) if f.startswith("chunk_T")])
        self.assertEqual(posts[0][0], "sendMessage")
        self.assertTrue(any(p[0] == "sendAnimation" for p in posts))

    def test_text_message_body_has_no_stray_newline(self):
        import email, urllib.request
        from fbshare import recorder as R
        cap = {}
        class Resp:
            def __enter__(s): return s
            def __exit__(s, *a): pass
            def read(s): return b"{}"
        real = urllib.request.urlopen
        urllib.request.urlopen = lambda req, timeout=0: (cap.update(ct=req.headers.get("Content-type"), body=req.data), Resp())[1]
        try:
            R.TelegramSender("1:" + "A" * 30, "-1", lambda m: None)._urllib_post("sendMessage", {"chat_id": "-1", "text": "hello"}, None, None, None)
        finally:
            urllib.request.urlopen = real
        msg = email.message_from_bytes(b"Content-Type: " + cap["ct"].encode() + b"\r\n\r\n" + cap["body"])
        vals = {p.get_param("name", header="content-disposition"): p.get_payload(decode=True) for p in msg.get_payload()}
        self.assertEqual(vals, {"chat_id": b"-1", "text": b"hello"})


class T59_wait_heartbeat_and_quality(unittest.TestCase):
    def test_quality_defaults(self):
        st = Settings()
        self.assertEqual(st.recording_width, 720)
        self.assertEqual(st.recording_frame_interval, 0.5)
        self.assertEqual(st.wait_note_seconds, 8.0)

    def test_two_fps_gives_ten_frames_per_5s_chunk_at_720(self):
        import tempfile
        from fbshare import recorder as R
        from PIL import Image
        folder = tempfile.mkdtemp()
        t = {"now": 1_780_000_000.0}
        rc = R.RunClock(lambda: t["now"])
        n = {"i": 0}
        def grab():
            n["i"] += 1                                      # Pillow merges identical frames, so every frame differs
            return Image.new("RGB", (1920, 1020), (n["i"] * 11 % 250, 9, 9))
        rec = R.Recorder(folder, grab, rc, R.RecLog(folder), interval=0.5, chunk_seconds=5.0, width=720, sleep=lambda s: None)
        for _ in range(22):
            rec.step()
            t["now"] += 0.5
        self.assertEqual(len(rec.chunks), 2)
        im = Image.open(rec.chunks[0])
        self.assertEqual((im.n_frames, im.width), (10, 720))
        self.assertEqual([int(R.CHUNK_RE.match(os.path.basename(p)).group(1)) for p in rec.chunks], [0, 5])

    def test_limiter_reports_a_long_wait_but_not_a_short_one(self):
        from fbshare.vision import RateLimiter
        c = Clock()
        got = []
        lim = RateLimiter(3, c.now, c.sleep)
        lim.on_wait = lambda sec, why: got.append((sec, why))
        for _ in range(3):
            lim.wait()
        self.assertEqual(got, [])
        lim.wait()                                          # the 4th call in a minute must wait about 60 s
        self.assertEqual(len(got), 1)
        self.assertGreater(got[0][0], 50)
        self.assertIn("rate limit", got[0][1])

    def test_slow_gemini_reply_is_reported(self):
        c = Clock()
        got = []
        def http(url, headers, body):
            c.sleep(12)
            return 200, json.dumps({"candidates": [{"content": {"parts": [{"text": '{"page_state":"normal","found":false,"confidence":0.9}'}]}}]})
        v = GeminiVision(DB(":memory:"), Settings(), lambda: ["k"], http=http, clock=c.now, sleep=c.sleep)
        v.on_wait = lambda sec, why: got.append((sec, why))
        v.ask(b"x", "T")
        self.assertEqual(len(got), 1)
        self.assertIn("slowly", got[0][1])

    def test_wait_callback_errors_never_break_vision(self):
        c = Clock()
        def http(url, headers, body):
            c.sleep(12)
            return 200, json.dumps({"candidates": [{"content": {"parts": [{"text": '{"page_state":"normal","found":false}'}]}}]})
        v = GeminiVision(DB(":memory:"), Settings(), lambda: ["k"], http=http, clock=c.now, sleep=c.sleep)
        def bad(*a):
            raise RuntimeError("x")
        v.on_wait = bad
        v.ask(b"x", "T")

    def test_driver_long_sleep_is_logged_short_one_is_not(self):
        import glob
        e = make_env(NAMES[:3])
        got = []
        e["d"].on_wait = lambda sec, why: got.append((sec, why))
        e["d"].sleep(3)
        self.assertEqual(got, [])
        e["d"].sleep(12)
        self.assertEqual(len(got), 1)
        self.assertIn("test_driver_long_sleep", got[0][1])             # the reason names the code that slept
        evs = []
        for f in glob.glob(os.path.join(e["mon"].dir, "log-*.jsonl")):
            evs += [json.loads(l) for l in open(f, encoding="utf-8")]
        w = [x for x in evs if x.get("event") == "wait"]
        self.assertEqual(len(w), 1)
        self.assertEqual(w[0]["seconds"], 12.0)

    def test_driver_sleep_still_sleeps_and_callback_errors_are_ignored(self):
        e = make_env(NAMES[:3])
        def bad(*a):
            raise RuntimeError("x")
        e["d"].on_wait = bad
        t0 = e["clock"].now()
        e["d"].sleep(20)
        self.assertAlmostEqual(e["clock"].now() - t0, 20, places=3)

    def test_transcript_wait_line_uses_the_run_clock(self):
        import tempfile
        from fbshare import recorder as R
        f = tempfile.mkdtemp()
        t = {"now": 1_780_000_000.0}
        tr = R.Transcript(f, R.RunClock(lambda: t["now"]))
        t["now"] += 30
        tr.add("T_POST", "p", "r", "m")
        t["now"] += 40
        tr.note(38.5, "rate limit: 12 Gemini calls per minute")
        rows = [json.loads(l) for l in open(tr.jsonl, encoding="utf-8")]
        self.assertEqual([r["task"] for r in rows], ["T_POST", "WAIT"])
        self.assertLess(rows[0]["t"], rows[1]["t"])
        self.assertIn("WAIT 38.5 s", open(tr.txt, encoding="utf-8").read())

    def test_main_wait_hook_logs_and_feeds_the_transcript_and_never_raises(self):
        from fbshare import main as M
        logged, notes = [], []
        class Mon:
            def log(self, **kw): logged.append(kw)
        class Rec:
            def on_wait(self, s, r): notes.append((s, r))
        h = M.make_wait_hook(Mon(), {"rec": Rec()})
        h(12.34, "why")
        self.assertEqual(logged[0]["event"], "wait"); self.assertEqual(logged[0]["seconds"], 12.3)
        self.assertEqual(notes, [(12.34, "why")])
        M.make_wait_hook(Mon(), {"rec": None})(9, "x")
        class BadMon:
            def log(self, **kw): raise OSError("disk")
        M.make_wait_hook(BadMon(), {"rec": Rec()})(9, "x")



class T_selfrestart(unittest.TestCase):
    class FakeDB:
        def __init__(self): self.m = {}
        def get_meta(self, k, d=None): return self.m.get(k, d)
        def set_meta(self, k, v): self.m[k] = v

    class Mon:
        def __init__(self): self.events = []
        def log(self, **kw): self.events.append(kw)

    class Sender:
        def __init__(self): self.texts = []
        def send_text(self, t): self.texts.append(t)

    class Rec:
        def __init__(self, snd): self.sender = snd

    def mk(self, results, t):
        from fbshare import main as M
        from fbshare.config import Settings
        import tempfile
        root = tempfile.mkdtemp(); open(os.path.join(root, "VERSION"), "w").write("3.3.16")
        db, mon, snd, out = self.FakeDB(), self.Mon(), self.Sender(), []
        seq = list(results)
        def upd(root_, cu, log, lock_ok=None):
            return seq.pop(0) if seq else "current"
        h = M.make_update_hook({"update": {"repo": "x/y"}}, root, mon, db, {"rec": self.Rec(snd)}, Settings(), out=out.append, clock=lambda: t[0], update=upd)
        return h, db, mon, snd, out

    def test_restart_and_telegram_line(self):
        from fbshare.driver import RestartForUpdate
        t = [1000.0]
        h, db, mon, snd, out = self.mk(["updated:3.3.17"], t)
        with self.assertRaises(RestartForUpdate) as c:
            h()
        self.assertEqual(c.exception.version, "3.3.17")
        self.assertEqual(len(snd.texts), 1); self.assertIn("3.3.17", snd.texts[0])
        self.assertEqual(len(json.loads(db.m["restart_log"])), 1)

    def test_not_checked_before_interval_and_current_is_noop(self):
        t = [1000.0]
        h, db, mon, snd, out = self.mk(["current", "updated:9.9.9"], t)
        h()                                  # current: nothing happens
        t[0] += 60; h()                      # too soon: not even asked
        t[0] += 400                          # 5+ min later: asked again
        from fbshare.driver import RestartForUpdate
        with self.assertRaises(RestartForUpdate):
            h()

    def test_refused_backs_off_and_prints_once(self):
        t = [1000.0]
        h, db, mon, snd, out = self.mk(["refused", "refused", "refused"], t)
        h(); t[0] += 400; h(); t[0] += 2000; h()
        self.assertEqual(len(out), 1)

    def test_loop_guard(self):
        from fbshare.driver import RestartForUpdate
        t = [1000.0]
        h, db, mon, snd, out = self.mk(["updated:a"] * 5, t)
        n = 0
        for _ in range(5):
            try:
                h()
            except RestartForUpdate:
                n += 1
            t[0] += 400
        self.assertEqual(n, 3)               # restart_max per window, then it stays quiet and keeps running
        self.assertEqual(len(out), 3 + 1)
        self.assertTrue(any(e.get("event") == "update_loop_guard" for e in mon.events))

    def test_not_swallowed_by_except_exception(self):
        from fbshare.driver import RestartForUpdate
        try:
            try:
                raise RestartForUpdate("1")
            except Exception:
                self.fail("swallowed")
        except RestartForUpdate:
            pass

    def test_hook_only_at_safe_points(self):
        e = make_env(["Cairo Bags"])
        calls = []
        e["d"].update_hook = lambda: calls.append(e["w"].post_clicks)
        e["d"].safe_point()
        self.assertEqual(len(calls), 1)

    def test_idle_sleep_slices(self):
        e = make_env(["Cairo Bags"])
        n = []
        e["d"].update_hook = lambda: n.append(1)
        e["d"].idle_sleep(100)
        self.assertEqual(len(n), 4)          # 30+30+30+10

    def test_resume_windows(self):
        from fbshare.main import resume_windows
        mid = 0.0
        r = json.dumps({"day": "D", "current_start": 100, "current_end": 5000, "kind": "k", "later": [[200, 30, "a"], [10, 5, "past"]]})
        w = resume_windows(r, "D", 1000.0, mid)
        self.assertEqual(len(w), 2)
        self.assertAlmostEqual(w[0][0] * 60, 1000.0); self.assertAlmostEqual((w[0][0] + w[0][1]) * 60, 5000.0)
        self.assertEqual(w[1][2], "a")
        self.assertIsNone(resume_windows(r, "OTHER", 1000.0, mid))
        self.assertIsNone(resume_windows("garbage", "D", 1000.0, mid))
        self.assertIsNone(resume_windows(None, "D", 1000.0, mid))

    def test_reexec_extra_env(self):
        seen = {}
        def call(cmd, env=None, **kw):
            seen["env"] = env; return 0
        updater.reexec(".", ["run", "--live"], call=call, extra_env={"FBSHARE_RESUME": "{}"})
        self.assertEqual(seen["env"]["FBSHARE_RESUME"], "{}"); self.assertEqual(seen["env"]["FBSHARE_JUST_UPDATED"], "1")



class T_bridge(unittest.TestCase):
    def setUp(self):
        import tempfile
        from fbshare import bridge as B, signing
        self.B, self.signing = B, signing
        self.root = tempfile.mkdtemp()
        self.seed = os.urandom(32)
        self.pub = signing.public_key(self.seed).hex()
        open(os.path.join(self.root, "VERSION"), "w").write("3.4.0")
        open(os.path.join(self.root, "cmd_key.pub"), "w").write(self.pub)
        self.texts, self.docs, self.queue, self.pids_ = [], [], [], []
        self.spawned = []

    def mk(self, **kw):
        B = self.B
        def http(url, hdr):
            return 200, json.dumps(self.queue).encode(), "etag1"
        kw.setdefault("pids", lambda: list(self.pids_))
        kw.setdefault("spawn", lambda live: self.spawned.append(live) or 4242)
        return B.Bridge(self.root, {"update": {"repo": "o/r"}}, None, send_text=self.texts.append, send_document=lambda p, c: self.docs.append(p),
                        http_get=http, sleep=lambda s: None, **kw)

    def cmd(self, id_, kind, args=None, exp=None, timeout=5, seed=None):
        return self.B.sign_command(seed or self.seed, {"id": id_, "exp": exp or int(time.time()) + 600, "kind": kind, "args": args or {}, "timeout": timeout})

    def test_verify_rejects_forged_expired_malformed_and_update_signature(self):
        B = self.B
        e = self.cmd(1, "status")
        self.assertEqual(B.verify_command(self.pub, e)["kind"], "status")
        other = os.urandom(32)
        with self.assertRaises(ValueError): B.verify_command(self.pub, self.cmd(1, "status", seed=other))       # forged: wrong key
        t = dict(e); t["cmd"] = e["cmd"].replace("status", "ps")
        with self.assertRaises(ValueError): B.verify_command(self.pub, t)                                          # tampered after signing
        with self.assertRaises(ValueError): B.verify_command(self.pub, self.cmd(1, "status", exp=int(time.time()) - 5))
        with self.assertRaises(ValueError): B.verify_command(self.pub, {"cmd": "x"})
        with self.assertRaises(ValueError): B.verify_command(self.pub, "garbage")
        with self.assertRaises(ValueError): B.verify_command("", e)
        # the SAME key signing in the update domain (release message) can never pass as a command
        raw = e["cmd"].encode()
        rel = self.signing.sign(self.seed, self.signing.MAGIC + raw).hex()
        with self.assertRaises(ValueError): B.verify_command(self.pub, {"cmd": e["cmd"], "sig": rel})

    def test_forged_unsigned_garbage_never_run_and_reported_once(self):
        self.queue[:] = [self.cmd(1, "ps", {"cmd": "echo PWNED > pwned.txt"}, seed=os.urandom(32)), {"cmd": "echo hi"}, "junk", {"nope": 1}]
        b = self.mk()
        self.assertEqual(b.poll(), 0)
        n = len(self.texts)
        self.assertGreaterEqual(n, 3)
        self.assertFalse(os.path.exists(os.path.join(self.root, "pwned.txt")))
        self.assertFalse(any("PWNED" in x for x in self.texts))              # content is never echoed
        b.poll(); self.assertEqual(len(self.texts), n)                        # same junk is reported once
        self.assertEqual(b.state.get("last_id", 0), 0)

    def test_no_key_no_execution(self):
        os.remove(os.path.join(self.root, "cmd_key.pub"))
        self.queue[:] = [self.cmd(1, "status")]
        b = self.mk(); b.poll(); b.poll()
        self.assertEqual(len(self.texts), 1); self.assertEqual(b.state.get("last_id", 0), 0)

    def test_valid_ps_runs_reports_and_replay_and_reboot_resume(self):
        self.queue[:] = [self.cmd(5, "ps", {"cmd": "echo hello; echo err 1>&2; exit 3"})]
        b = self.mk()
        self.assertEqual(b.poll(), 1)
        joined = "\n".join(self.texts)
        self.assertIn("hello", joined); self.assertIn("err", joined); self.assertIn("exit=3", joined); self.assertIn("FAILED", joined)
        self.assertEqual(b.poll(), 0)                                          # same id again: ignored
        b2 = self.mk()                                                         # "reboot": new process, same state file
        self.assertEqual(b2.state["last_id"], 5)
        self.queue.append(self.cmd(6, "ps", {"cmd": "echo second"}))
        self.texts.clear()
        self.assertEqual(b2.poll(), 1)                                         # only the NEW one runs
        self.assertIn("second", "\n".join(self.texts)); self.assertNotIn("hello", "\n".join(self.texts))

    def test_id_is_saved_before_running(self):
        b = self.mk()
        b.do_ps = lambda a, t: (_ for _ in ()).throw(RuntimeError("boom"))
        b.execute({"id": 9, "kind": "ps", "args": {"cmd": "x"}})
        self.assertEqual(json.load(open(os.path.join(self.root, "bridge_state.json")))["last_id"], 9)

    def test_older_id_than_executed_is_ignored(self):
        self.queue[:] = [self.cmd(7, "status"), self.cmd(3, "status")]
        b = self.mk(); b.poll()
        self.assertEqual(b.state["last_id"], 7)
        b.poll(); self.assertEqual(b.state["last_id"], 7)

    def test_hanging_command_is_killed_at_its_timeout(self):
        t0 = time.time()
        self.queue[:] = [self.cmd(1, "ps", {"cmd": "echo started; sleep 60"}, timeout=2)]
        b = self.mk(); b.poll()
        self.assertLess(time.time() - t0, 20)
        self.assertTrue(any("TIMEOUT" in x for x in self.texts))
        time.sleep(0.3)
        import subprocess
        left = subprocess.run(["pgrep", "-f", "sleep 60"], capture_output=True, text=True).stdout.split()
        self.assertEqual(left, [])

    def test_long_output_truncated_to_group_plus_document_and_scrubbed(self):
        self.queue[:] = [self.cmd(1, "ps", {"cmd": "echo 123456:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA; seq 1 5000"})]
        b = self.mk(); b.poll()
        self.assertTrue(all(len(x) <= 3000 for x in self.texts))
        self.assertEqual(len(self.docs), 1)
        self.assertNotIn("AAAAAAAAAAAA", open(self.docs[0]).read())
        self.assertFalse(any("AAAAAAAAAAAA" in x for x in self.texts))

    def test_etag_304_and_ratelimit_backoff(self):
        calls = []
        def http(url, hdr):
            calls.append(hdr.get("If-None-Match"))
            return (200, json.dumps([self.cmd(1, "status")]).encode(), "E1") if len(calls) == 1 else (304, b"", None)
        b = self.B.Bridge(self.root, {"update": {"repo": "o/r"}}, None, send_text=self.texts.append, http_get=http, sleep=lambda s: None, pids=lambda: [])
        b.poll(); b.poll()
        self.assertEqual(calls, [None, "E1"])
        b2 = self.B.Bridge(self.root, {"update": {"repo": "o/r"}}, None, http_get=lambda u, h: (403, b"", None), sleep=lambda s: None, pids=lambda: [])
        self.assertEqual(b2.fetch_repo_queue(), []); self.assertGreater(b2.backoff_until, time.time())

    def test_telegram_intake_only_from_the_group(self):
        import base64
        e = self.cmd(1, "status")
        line = "FBCMD " + base64.b64encode(json.dumps(e).encode()).decode()
        ups = [{"update_id": 1, "message": {"text": line, "chat": {"id": 999}}}, {"update_id": 2, "message": {"text": line, "chat": {"id": -5515055082}}}]
        b = self.mk(); b.cfg["recording"] = {"telegram_chat_id": "-5515055082"}
        b.tg_call = lambda m, p: (True, ups)
        self.assertEqual(b.poll(), 1)
        self.assertEqual(b.state["tg_offset"], 3)

    def test_start_stop_restart_rules(self):
        b = self.mk()
        c, o, _ = b.do_start({"live": True}, 5); self.assertEqual(c, 2); self.assertEqual(self.spawned, [])        # no live without dry_run_done
        c, o, _ = b.do_start({}, 5); self.assertEqual(c, 0); self.assertEqual(self.spawned, [False])
        self.pids_[:] = [111]
        c, o, _ = b.do_start({}, 5); self.assertEqual(c, 1)                                                        # already running
        calls = []
        b.run = lambda argv, t, cwd=None, env=None: (calls.append(argv) or self.pids_.clear() or (0, "ok", False))
        c, o, _ = b.do_restart({}, 5); self.assertEqual(c, 0)
        self.assertTrue(calls and "111" in calls[0]); self.assertEqual(self.spawned[-1], False)                    # restart keeps the last mode (dry)

    def test_tail_only_inside_logs_and_ls_status(self):
        os.makedirs(os.path.join(self.root, "logs")); open(os.path.join(self.root, "logs", "a.log"), "w").write("l1\nl2\nl3\n")
        open(os.path.join(self.root, "secret.txt"), "w").write("nope")
        b = self.mk()
        c, o, _ = b.do_tail({"lines": 2}, 5); self.assertIn("l3", o); self.assertNotIn("l1", o)
        c, o, _ = b.do_tail({"file": "../secret.txt"}, 5); self.assertEqual(c, 2); self.assertNotIn("nope", o)
        c, o, _ = b.do_ls({}, 5); self.assertIn("VERSION", o)
        c, o, _ = b.do_status({}, 5); self.assertIn("3.4.0", o)

    def test_self_update_only_when_no_run_is_active(self):
        n = []
        b = self.mk(self_update=lambda br: n.append(1)); b.next_update_check = 0
        self.pids_[:] = [5]; b.maybe_self_update(); self.assertEqual(n, [])
        b.next_update_check = 0; self.pids_.clear(); b.maybe_self_update(); self.assertEqual(n, [1])

    def test_autostart_scripts_and_install(self):
        import tempfile
        folder = tempfile.mkdtemp()
        done = self.B.install(self.root, folder, py="C:\\Py\\python.exe")
        self.assertEqual(len(done), 2)
        run = open(os.path.join(folder, "fbshare_run.cmd"), newline="").read()
        self.assertIn("run\r\n", run); self.assertIn("autostart_live.flag", run)
        self.assertEqual(run.count("--live"), 1)                       # live ONLY behind the flag file
        self.assertIn("fbshare.main bridge", open(os.path.join(folder, "fbshare_bridge.cmd"), newline="").read())
        self.assertEqual(len(self.B.uninstall(folder)), 2)

    def test_cmdsign_add_ids_and_roundtrip(self):
        from fbshare import cmdsign
        import tempfile
        d = tempfile.mkdtemp(); q = os.path.join(d, "commands", "queue.json"); kf = os.path.join(d, "k")
        open(kf, "w").write(self.seed.hex())
        for _ in range(25):
            cmdsign.main(["add", q, kf, "status"])
        qs = json.load(open(q))
        self.assertEqual(len(qs), 20)
        ids = [json.loads(e["cmd"])["id"] for e in qs]
        self.assertEqual(ids, list(range(6, 26)))
        self.assertEqual(self.B.verify_command(self.pub, qs[-1])["id"], 25)

    def test_recorder_sender_uses_separate_workers_and_bounded_requests(self):
        import threading, tempfile
        from fbshare import recorder as R
        folder = tempfile.mkdtemp()
        done = []
        gate = threading.Event()
        def post(method, fields, field, filename, data):
            if method == "sendDocument":
                gate.wait(10)                                   # a stalled transcript upload ...
            done.append(method)
        s = R.TelegramSender("123456:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", "-1", R.RecLog(folder), post=post, sleep=lambda x: None, request_deadline=0.5)
        s.start()
        p = os.path.join(folder, "x.gif"); open(p, "wb").write(b"GIF89a")
        s.send_document(p, "d"); s.send_chunk(p, "c")
        for _ in range(100):
            if "sendAnimation" in done: break
            time.sleep(0.02)
        self.assertIn("sendAnimation", done)                    # ... does not hold back the GIF chunks
        for _ in range(100):
            if s.failed: break
            time.sleep(0.02)
        self.assertGreaterEqual(s.failed, 1)                     # and was abandoned at its deadline
        gate.set(); s.stop()

    def test_heartbeat_text_names_the_reason(self):
        import tempfile
        from fbshare import recorder as R
        sent = []
        class S:
            def __init__(self): self.sent = 3; self.failed = 0
            def pending(self): return 2
            def send_text(self, t): sent.append(t)
        rec = R.RunRecording(tempfile.mkdtemp(), "r1", lambda: None, __import__("fbshare.config", fromlist=["Settings"]).Settings())
        rec.sender = S()
        rec.on_wait(12.0, "limiter")
        rec.heartbeat()
        self.assertEqual(len(sent), 1); self.assertIn("limiter", sent[0]); self.assertIn("2", sent[0])



class T_341(unittest.TestCase):
    def test_spawn_kwargs_windows_minimised_no_activate(self):
        import subprocess
        from fbshare import bridge as B
        class SI:
            def __init__(self): self.dwFlags = 0; self.wShowWindow = 1
        old = getattr(subprocess, "STARTUPINFO", None)
        subprocess.STARTUPINFO = SI
        try:
            kw = B.spawn_kwargs(True)
        finally:
            if old is None: del subprocess.STARTUPINFO
            else: subprocess.STARTUPINFO = old
        self.assertEqual(kw["startupinfo"].wShowWindow, 7); self.assertTrue(kw["startupinfo"].dwFlags & 1); self.assertEqual(kw["creationflags"], 0x10)
        self.assertIn("start_new_session", B.spawn_kwargs(False))

    def test_no_console_pause_is_retry_not_stop(self):
        e = make_env(["Cairo Bags"])
        answers = []
        def ask(p, t):
            answers.append(1); return "" if len(answers) < 3 else None
        e["d"].ask = ask
        e["d"].recover("chrome_not_active", "x", StopRun("fb"))
        self.assertEqual(len(answers), 1)                    # "" = Enter: returns so the step is tried again

    def test_rect_autofix_before_pause(self):
        e = make_env(["Cairo Bags"])
        d = e["d"]
        n = {"c": 0}
        orig = d.b.window_rect
        flags = []
        def wr():
            n["c"] += 1
            if n["c"] <= 4 and not getattr(d.b, "allow_foreground_fix", False):
                raise RuntimeError("Chrome is not the foreground window")
            flags.append(getattr(d.b, "allow_foreground_fix", None))
            return orig()
        d.b.window_rect = wr
        d.b.allow_foreground_fix = False
        asked = []
        d.ask = lambda p, t: asked.append(1) or ""
        r = d.rect()
        self.assertTrue(r)
        self.assertEqual(asked, [])                         # fixed automatically, nobody was asked

    def test_bridge_spawn_env_name_used(self):
        import inspect
        from fbshare import bridge as B, human
        self.assertIn("FBSHARE_BRIDGE_SPAWN", inspect.getsource(B.Bridge._spawn))
        self.assertIn("FBSHARE_BRIDGE_SPAWN", inspect.getsource(human))



class T_342(unittest.TestCase):
    def mk(self, http, clock):
        import tempfile
        from fbshare import bridge as B
        root = tempfile.mkdtemp(); texts = []
        b = B.Bridge(root, {"update": {"repo": "o/r"}}, None, send_text=texts.append, http_get=http, now=lambda: clock[0], sleep=lambda s: None, pids=lambda: [])
        return b, texts

    def test_api_failure_falls_back_to_raw(self):
        urls = []
        def http(url, h):
            urls.append(url)
            if "api.github.com" in url:
                return 403, b"", None
            return 200, b"[]", None
        b, texts = self.mk(http, [1000.0])
        self.assertEqual(b.fetch_repo_queue(), [])
        self.assertTrue(any("raw.githubusercontent.com" in u for u in urls))
        self.assertEqual(texts, [])                            # raw worked: nothing to alarm about

    def test_raw_entries_are_returned(self):
        def http(url, h):
            return (403, b"", None) if "api.github" in url else (200, b'[{"cmd":"x","sig":"y"}]', None)
        b, texts = self.mk(http, [1000.0])
        self.assertEqual(len(b.fetch_repo_queue()), 1)

    def test_unreadable_over_two_minutes_alerts_once_then_recovers(self):
        mode = {"ok": False}
        def http(url, h):
            if mode["ok"]:
                return 200, b"[]", None
            raise OSError("down")
        clock = [1000.0]
        b, texts = self.mk(http, clock)
        b.fetch_repo_queue(); self.assertEqual(texts, [])
        clock[0] += 130; b.fetch_repo_queue(); self.assertEqual(len(texts), 1)
        clock[0] += 60; b.fetch_repo_queue(); self.assertEqual(len(texts), 1)        # once
        mode["ok"] = True; clock[0] += 400; b.fetch_repo_queue()
        self.assertEqual(len(texts), 2)                                              # recovery line


if __name__ == "__main__":
    unittest.main(verbosity=2)
