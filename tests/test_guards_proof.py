"""Guard proof sheet (Rio's review, item 5). One test per guard, named after the guard it proves."""
import json, os, sys, tempfile, time, types, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from fbshare import bridge, guards, orderfile, signing, winmouse, vision as V, appsettings, main as M, store as SM, gemini

SEED_CMD = bytes([7] * 32); SEED_UPDATE = bytes([9] * 32)
PUB_CMD = signing.public_key(SEED_CMD).hex(); PUB_UPDATE = signing.public_key(SEED_UPDATE).hex()

def order_at(root, now, ttl=600, oid=5, kind="live", seed=None):
    body = orderfile.make_body(oid, kind, ttl, "run-1", 1, now=now)
    sig = signing.sign(seed or SEED_UPDATE, orderfile.canon(body)).hex()
    p = os.path.join(root, "order.json"); json.dump({"alg": "ed25519", "body": body, "sig": sig}, open(p, "w")); return p

def dry_attempt(root):
    st = SM.Store(os.path.join(root, "fbshare.sqlite"))
    st.import_rows("mybag", [{"group_id": "1000000", "name": "g", "url": "https://www.facebook.com/groups/1000000"}], ("mybag",))
    st.record("1000000", "dry_ok", None, "", None, "r0", "dry")

class TOrderGuards(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(); open(os.path.join(self.root, "update_key.pub"), "w").write(PUB_UPDATE)
    def test_guard_order_expiry(self):
        p = order_at(self.root, 1000, ttl=60)
        self.assertEqual(orderfile.check(self.root, p, now=1050)["id"], 5)
        with self.assertRaises(guards.Refuse) as c: orderfile.check(self.root, p, now=1061)
        self.assertEqual(c.exception.why, "order_expired")
    def test_guard_order_id_must_increase(self):
        p = order_at(self.root, 1000, oid=5)
        orderfile.consume(self.root, orderfile.check(self.root, p, now=1010))
        p2 = order_at(self.root, 1000, oid=4)                       # a lower id than one already used
        with self.assertRaises(guards.Refuse) as c: orderfile.check(self.root, p2, now=1010)
        self.assertEqual(c.exception.why, "order_replayed")
    def test_guard_order_at_most_once_across_reboots(self):
        p = order_at(self.root, 1000)
        orderfile.consume(self.root, orderfile.check(self.root, p, now=1010))
        self.assertTrue(os.path.exists(orderfile.state_path(self.root)))   # the burn is on disk, not in memory
        with self.assertRaises(guards.Refuse) as c: orderfile.check(self.root, p, now=1010)   # a fresh read of the file
        self.assertEqual(c.exception.why, "order_replayed")

class TBridgeGuards(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        open(os.path.join(self.root, "cmd_key.pub"), "w").write(PUB_CMD)
        open(os.path.join(self.root, "update_key.pub"), "w").write(PUB_UPDATE)
    def br(self, now=1000.0):
        return bridge.Bridge(self.root, send_text=lambda t: None, run=lambda *a, **k: (0, "ok", False),
                             pids=lambda: [], spawn=lambda live: 1, now=lambda: now, sleep=lambda s: None)
    def entry(self, oid=1, exp=2000, kind="status", seed=None):
        return bridge.sign_command(seed or SEED_CMD, {"id": oid, "exp": exp, "kind": kind, "args": {}, "timeout": 30})
    def test_guard_bridge_expiry(self):
        with self.assertRaises(ValueError) as c: bridge.verify_command(PUB_CMD, self.entry(exp=999), now=1000)
        self.assertEqual(str(c.exception), "expired")
    def test_guard_bridge_domain_is_fbshare_cmd_v1(self):
        self.assertEqual(bridge.MAGIC, b"fbshare-cmd-v1\n")
        # a release signature over the same text is not a command
        rel = {"cmd": json.dumps({"id": 1, "exp": 2000, "kind": "status", "args": {}, "timeout": 30}, sort_keys=True, separators=(",", ":")), "sig": ""}
        rel["sig"] = signing.sign(SEED_CMD, signing.MAGIC + rel["cmd"].encode("ascii")).hex()
        with self.assertRaises(ValueError) as c: bridge.verify_command(PUB_CMD, rel, now=1000)
        self.assertEqual(str(c.exception), "bad signature")
        # and a command is not a release
        cmd = json.loads(self.entry()["cmd"])
        self.assertFalse(signing.verify(bytes.fromhex(PUB_CMD), signing.message("4.0.0", {}), bytes.fromhex(self.entry()["sig"])))
    def test_guard_command_key_is_not_the_update_key(self):
        self.assertEqual(bridge.load_cmd_pubkey(self.root), PUB_CMD)
        self.assertEqual(signing.load_pubkey(self.root), PUB_UPDATE)
        wrong = self.entry(seed=SEED_UPDATE)                       # signed with the update key
        with self.assertRaises(ValueError) as c: bridge.verify_command(bridge.load_cmd_pubkey(self.root), wrong, now=1000)
        self.assertEqual(str(c.exception), "bad signature")
    def test_guard_bridge_at_most_once_across_reboots(self):
        b = self.br()
        e = self.entry(oid=3)
        b.poll = types.MethodType(lambda self: None, b)
        b.execute(bridge.verify_command(PUB_CMD, e, now=1000))
        state = json.load(open(os.path.join(self.root, "bridge_state.json")))
        self.assertEqual(state["last_id"], 3)                        # written before the command ran
        b2 = self.br()                                               # a new process reads the same file
        b2.fetch_repo_queue = lambda: [e]; b2.fetch_telegram = lambda: []
        self.assertEqual(b2.poll(), 0)                               # the same id is not run again
        b2.fetch_repo_queue = lambda: [self.entry(oid=4)]
        self.assertEqual(b2.poll(), 1)
    def test_guard_no_remote_live_start(self):
        b = self.br()
        code, msg, _ = b.do_start({"live": True, "dry_run_done": True}, 10)
        self.assertEqual(code, 2); self.assertIn("never starts a live run", msg)

class TLivePathGuards(unittest.TestCase):
    def test_guard_live_needs_a_dry_run_first(self):
        root = tempfile.mkdtemp(); open(os.path.join(root, "update_key.pub"), "w").write(PUB_UPDATE)
        p = order_at(root, time.time(), ttl=10 ** 6)
        order, why = M._live_gate(root, p, models_ok=True)
        self.assertIsNone(order); self.assertEqual(why, "dry_run_required")
        dry_attempt(root)
        order, why = M._live_gate(root, p, models_ok=True)
        self.assertIsNotNone(order)
    def test_guard_no_other_live_path(self):
        """Where --live can come from, and why nothing else can reach it."""
        base = os.path.join(os.path.dirname(__file__), "..", "fbshare")
        hits = {}
        for f in sorted(os.listdir(base)):
            if not f.endswith(".py"): continue
            for n, line in enumerate(open(os.path.join(base, f), encoding="utf-8"), 1):
                if '"--live"' in line or "'--live'" in line: hits.setdefault(f, []).append(n)
        self.assertEqual(set(hits), {"main.py"})          # copy 7: bridge.py no longer builds a live argv at all
        self.assertEqual(len(hits["main.py"]), 1)                     # one parser entry in the CLI
        parser = M.build_parser()
        subs = [a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction"][0]
        live_flags = [name for name, sp in subs.choices.items() for a in sp._actions if "--live" in a.option_strings]
        self.assertEqual(live_flags, ["run"])
        run_args = [a.option_strings for a in subs.choices["run"]._actions]
        self.assertIn(["--order"], run_args)
        spawned = []
        b = bridge.Bridge(tempfile.mkdtemp(), send_text=lambda t: None, run=lambda *a, **k: (0, "", False),
                          pids=lambda: [], spawn=lambda live: spawned.append(live) or 1, now=lambda: 1000.0, sleep=lambda s: None)
        self.assertEqual(b.do_start({"live": True}, 10)[0], 2)
        self.assertEqual(spawned, [])
        self.assertFalse(os.path.exists(os.path.join(b.root, "autostart_live.flag")))
    def test_guard_models_check_is_fail_closed(self):
        root = tempfile.mkdtemp(); open(os.path.join(root, "update_key.pub"), "w").write(PUB_UPDATE)
        dry_attempt(root); p = order_at(root, time.time(), ttl=10 ** 6)
        order, why = M._live_gate(root, p, models_ok=False)
        self.assertIsNone(order); self.assertEqual(why, "vision_model_unavailable")
        self.assertFalse(gemini.check_models(appsettings.DEFAULTS, key=None)["ok"])

class TConfidenceGuards(unittest.TestCase):
    def test_guard_confidence_point_seven(self):
        self.assertEqual(guards.CONF_MIN, 0.7)
        self.assertEqual(guards.conf_gate(0.6999, False), "retake")
        self.assertEqual(guards.conf_gate(0.7, False), "ok")
        self.assertEqual(guards.conf_gate(0.5, True), "stop")
        self.assertFalse(guards.post_click_allowed(0.69, {"id": 1}))
        self.assertTrue(guards.post_click_allowed(0.7, {"id": 1}))
        self.assertFalse(guards.post_click_allowed(0.99, None))       # no order, no Post, whatever the confidence
    def test_guard_chip_is_not_the_search_box(self):
        self.assertTrue(guards.chip_guard("Group One", "Group One", "Group One", "Group One"))
        # the search box says the target but the chip does not: refuse
        with self.assertRaises(guards.Refuse) as c: guards.chip_guard("Other Group", "Group One", "Group One", "Other Group")
        self.assertEqual(c.exception.why, "chip_mismatch_A")
        with self.assertRaises(guards.Refuse) as c: guards.chip_guard("Group One", "Group One", "Group One", "")
        self.assertEqual(c.exception.why, "chip_unreadable")
    def test_guard_vision_40s_cap(self):
        self.assertEqual(guards.vision_call_ok(40.0, 0), (True, False))
        self.assertEqual(guards.vision_call_ok(40.1, 0), (False, False))
        self.assertEqual(guards.vision_call_ok(41.0, 1), (False, True))     # the second slow call stops the session
        clock = [0.0]
        def call(model, *a): clock[0] += 41.0; return json.dumps({"element": "x", "x": 1, "y": 1, "confidence": 0.9, "match": True})
        v = V.Vision(call, appsettings.DEFAULTS, clock=lambda: clock[0])
        with self.assertRaises(V.VisionStop) as c: v.ask(object(), object(), "t")
        self.assertEqual(c.exception.why, "vision_too_slow")

class TClipboardGuard(unittest.TestCase):
    def test_guard_clipboard_restored_after_arabic_paste(self):
        calls = []
        fake = types.ModuleType("pyautogui"); fake.hotkey = lambda *k: calls.append(("hotkey",) + k)
        old_mod = sys.modules.get("pyautogui"); sys.modules["pyautogui"] = fake
        old_get, old_set = winmouse.get_clipboard, winmouse.set_clipboard
        winmouse.get_clipboard = lambda: "before"
        winmouse.set_clipboard = lambda t: calls.append(("set", t))
        try:
            winmouse.paste_text("جروب البيع", rng=__import__("random").Random(1), sleep=lambda s: None)
        finally:
            sys.modules.pop("pyautogui", None) if old_mod is None else sys.modules.__setitem__("pyautogui", old_mod)
            winmouse.get_clipboard, winmouse.set_clipboard = old_get, old_set
        self.assertEqual(calls[0], ("set", "جروب البيع"))
        self.assertIn(("hotkey", "ctrl", "v"), calls)
        self.assertEqual(calls[-1], ("set", "before"))                # the owner's clipboard is put back
if __name__ == "__main__":
    unittest.main()
