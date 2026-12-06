import os, sys, json, tempfile, unittest, time
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from fbshare import machine as M, status as S, guards
from fbshare.vision import VisionStop
from fbshare.store import Store
class Env:
    def __init__(self, script=None, name_ok=True):
        self.script = script or {}; self.calls = []; self.slept = []; self.logs = []; self.alerts = []; self.cp = []; self.name_ok = name_ok
    def wait_loaded(self, step=""): pass
    def do(self, step, g):
        self.calls.append((g["group_id"], step)); beh = self.script.get((g["group_id"], step))
        if isinstance(beh, list) and beh:
            b = beh.pop(0)
            if isinstance(b, Exception): raise b
            return b
        if isinstance(beh, Exception): raise beh
        if isinstance(beh, dict): return dict(beh)
        out = {"result": "posted"} if step == "verify_result" else {}
        if step == "confirm_group": out["name_matches"] = self.name_ok
        return out
    def checkpoint(self, st): self.cp.append(json.loads(json.dumps(st)))
    def sleep(self, s): self.slept.append(s)
    def log(self, *a, **k): self.logs.append(a + (tuple(sorted(k.items())),))
    def close_popup(self): self.logs.append(("popup",))
    def shot(self, g): return None
    def alert(self, m): self.alerts.append(m)
G = lambda i="1000000": {"group_id": i}
class T(unittest.TestCase):
    def test_dry_never_posts_7_20(self):
        e = Env(); r = M.run_group(e, G(), "dry"); self.assertNotIn(("1000000", "post_click"), e.calls); self.assertEqual(r["result"], "dry_ok")
    def test_live_posts_and_verifies_94(self):
        e = Env(); r = M.run_group(e, G(), "live"); self.assertIn(("1000000", "post_click"), e.calls); self.assertEqual(r["result"], "posted")
    def test_live_unclear_is_uncertain_96(self):
        e = Env({("1000000", "verify_result"): {"result": "???"}}); self.assertEqual(M.run_group(e, G(), "live")["result"], "uncertain")
    def test_name_mismatch_stops_93(self):
        with self.assertRaises(M.GroupStop) as c: M.run_group(Env(name_ok=False), G(), "live")
        self.assertEqual(c.exception.why, "group_name_mismatch")
    def test_low_conf_stops_group_not_post_114(self):
        e = Env({("1000000", "share_button"): VisionStop("low_confidence")})
        with self.assertRaises(M.GroupStop): M.run_group(e, G(), "live")
        self.assertNotIn(("1000000", "post_click"), e.calls)
    def test_retry_max_two_with_growing_gaps_146(self):
        e = Env({("1000000", "open_page"): [VisionStop("x"), VisionStop("x"), {}]}); M.run_group(e, G(), "dry")
        self.assertEqual(len(e.slept), 2); self.assertLess(e.slept[0], e.slept[1])
        e = Env({("1000000", "open_page"): VisionStop("x")})
        with self.assertRaises(M.GroupStop): M.run_group(e, G(), "dry")
        self.assertEqual(sum(1 for c in e.calls if c[1] == "open_page"), 3)
    def test_verification_aborts_23_24_143(self):
        for flag in ("verification", "restriction", "session_expired"):
            with self.assertRaises(M.Abort): M.run_group(Env({("1000000", "open_page"): {flag: True}}), G(), "dry")
    def test_popup_closed_without_action_100(self):
        e = Env({("1000000", "open_page"): {"unexpected_popup": True}}); M.run_group(e, G(), "dry"); self.assertIn(("popup",), e.logs)
    def test_network_abort_after_retries_147(self):
        with self.assertRaises(M.Abort) as c: M.run_group(Env({("1000000", "open_page"): ConnectionError()}), G(), "dry")
        self.assertEqual(c.exception.category, "network")
    def test_resume_from_checkpoint_147_148(self):
        e = Env(); e2 = Env({("1000000", "share_dialog"): ConnectionError()})
        with self.assertRaises(M.Abort): M.run_group(e2, G(), "dry")
        saved = e2.cp[-1]; self.assertEqual(saved["done"], ["open_page", "open_post", "share_button"])
        e3 = Env(); M.run_group(e3, G(), "dry", state=saved)
        self.assertEqual([c[1] for c in e3.calls][0], "share_dialog"); self.assertNotIn("open_page", [c[1] for c in e3.calls])
    def test_checkpoint_file_atomic(self):
        p = os.path.join(tempfile.mkdtemp(), "cp.json"); M.save_checkpoint(p, {"a": 1}); self.assertEqual(M.load_checkpoint(p), {"a": 1}); self.assertIsNone(M.load_checkpoint(p + "x"))
    def test_post_click_position_enforced(self):
        with self.assertRaises(ValueError): M.run_group(Env(), G(), "dry", order=("post_click", "open_page", "verify_result"))
    def store(self, n):
        s = Store(); rows = [{"group_id": str(1000000 + i), "name": f"g{i}", "url": f"https://www.facebook.com/groups/{1000000+i}"} for i in range(n)]
        s.import_rows("p", rows, ("p",)); return s, [{"group_id": r["group_id"]} for r in rows]
    def test_session_three_failures_stop_103_105(self):
        s, gs = self.store(6); e = Env({(g["group_id"], "open_page"): VisionStop("anchor_mismatch") for g in gs[:3]})
        r = M.run_session(e, s, gs, "dry", "r1"); self.assertEqual(r["aborted"], "three_failures"); self.assertEqual(r["failed"], 3); self.assertTrue(e.alerts)
    def test_failure_resets_streak_102(self):
        s, gs = self.store(6); sc = {(gs[0]["group_id"], "open_page"): VisionStop("anchor_mismatch"), (gs[2]["group_id"], "open_page"): VisionStop("anchor_mismatch")}
        r = M.run_session(Env(sc), s, gs, "dry", "r1"); self.assertIsNone(r["aborted"]); self.assertEqual((r["failed"], r["ok"]), (2, 4))
    def test_one_attempt_per_group_95(self):
        s, gs = self.store(2); M.run_session(Env(), s, gs + gs, "dry", "r1"); self.assertEqual(s.db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 2)
    def test_abort_alerts_135(self):
        s, gs = self.store(2); e = Env({(gs[0]["group_id"], "open_page"): {"verification": True}}); r = M.run_session(e, s, gs, "dry", "r1")
        self.assertEqual(r["aborted"], "verification_or_restriction"); self.assertEqual(len(e.alerts), 1)

class TS(unittest.TestCase):
    def test_status_scrubs_9_17(self):
        p = os.path.join(tempfile.mkdtemp(), "status.json"); S.write_status(p, {"last": "ok", "k": "AIza" + "b" * 30}); self.assertNotIn("AIza", open(p).read())
    def test_append_only_129(self):
        l = S.AppendLog(os.path.join(tempfile.mkdtemp(), "m.jsonl")); l.add("a", x=1); l.add("b", token="1234567890:" + "A" * 35)
        self.assertEqual([r["kind"] for r in l.read()], ["a", "b"]); self.assertNotIn("A" * 35, open(l.path).read()); self.assertFalse(hasattr(l, "delete"))
    def test_daily_summary_130_131(self):
        rows = [{"result": "dry_ok", "category": None}, {"result": "failed", "category": "vision"}, {"result": "failed", "category": "vision"}]
        d = S.daily_summary(rows, [{"why": "x"}]); self.assertEqual((d["ok"], d["errors"]["vision"], d["incidents"][0]["why"]), (1, 2, "x"))
    def test_weekly_133(self):
        r = S.weekly_report([{"missing": ["a"], "extra": []}, {"missing": ["a"], "extra": []}, {"missing": [], "extra": []}], []); self.assertEqual(r["repeated_missing"], ["a"])
    def test_backup_12(self):
        d = tempfile.mkdtemp(); open(os.path.join(d, "x.txt"), "w").write("1"); b = S.backup(d, "4.0.0", 1_800_000_000)
        self.assertTrue(os.path.exists(os.path.join(b, "x.txt"))); self.assertIn("v4.0.0", b); self.assertFalse(os.path.exists(os.path.join(b, "backups")))
    def test_prune_keeps_30_132(self):
        d = tempfile.mkdtemp(); old, new = os.path.join(d, "o"), os.path.join(d, "n"); open(old, "w"); open(new, "w"); now = time.time()
        os.utime(old, (now - 40 * 86400,) * 2); os.utime(new, (now - 10 * 86400,) * 2); self.assertEqual(S.prune_logs(d, now), ["o"]); self.assertTrue(os.path.exists(new))
if __name__ == "__main__": unittest.main()
