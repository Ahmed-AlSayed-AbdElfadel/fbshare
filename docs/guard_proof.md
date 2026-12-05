# Guard proof sheet

Every row: the guard, the file and function that enforces it, and the test that exercises it.
All tests are simulator tests; none of them is laptop evidence.

| guard | file | function | test |
|---|---|---|---|
| Order expires | fbshare/orderfile.py, fbshare/guards.py | `orderfile.check` -> `guards.validate_order` | test_guards_proof.py::test_guard_order_expiry |
| Order id must increase | fbshare/guards.py | `validate_order` (raises `order_replayed`) | test_guard_order_id_must_increase |
| Order at most once, across reboots | fbshare/orderfile.py | `consume` writes `logs/live_order_state.json` before any click; `check` re-reads the file | test_guard_order_at_most_once_across_reboots |
| Bridge command at most once, across reboots | fbshare/bridge.py | `Bridge.execute` writes `last_id` to `bridge_state.json` before running | test_guard_bridge_at_most_once_across_reboots |
| Command domain is fbshare-cmd-v1 | fbshare/bridge.py | `MAGIC = b"fbshare-cmd-v1\n"`, `sign_command`, `verify_command` | test_guard_bridge_domain_is_fbshare_cmd_v1 |
| Command key is not the update key | fbshare/bridge.py, fbshare/signing.py | `load_cmd_pubkey` reads `cmd_key.pub`; `signing.load_pubkey` reads `update_key.pub` | test_guard_command_key_is_not_the_update_key |
| No live start without `dry_run_done` | fbshare/bridge.py | `Bridge.do_start` refuses every live start (4.0.0) | test_guard_no_remote_live_start |
| Live needs a dry run and a signed order | fbshare/main.py | `_live_gate` (order, prior dry run, model, then burn) | test_guard_live_needs_a_dry_run_first, test_fix2_model_down_does_not_burn_the_order |
| No other live path, no manual bypass | fbshare/main.py | one `--live` flag, only on `run`, only with `--order`; `Bridge.do_start` refuses before `_spawn` | test_guard_no_other_live_path |
| Confidence point 0.7 | fbshare/guards.py | `CONF_MIN`, `conf_gate`, `post_click_allowed` | test_guard_confidence_point_seven |
| Chip check independent of the search box | fbshare/guards.py | `chip_guard` (two chip reads; search text never satisfies it) | test_guard_chip_is_not_the_search_box |
| 40 s vision cap, second slow call stops the session | fbshare/guards.py, fbshare/vision.py | `vision_call_ok`, `Vision.ask` | test_guard_vision_40s_cap |
| Model check fails closed | fbshare/gemini.py, fbshare/main.py | `check_models`, `_live_gate(models_ok=False)` | test_guard_models_check_is_fail_closed |
| Clipboard cleared after the Arabic paste | fbshare/winmouse.py | `paste_text` restores the previous clipboard text | test_guard_clipboard_restored_after_arabic_paste |
| No autostart flag is ever created | fbshare/guards.py, whole package | `forbid_autostart`; no code writes the flag | test_guard_no_other_live_path, test_source_never_creates_flag_153 |

## Known residual, not changed in this copy

`bridge.Bridge._spawn(live)` still contains a `--live` branch. It is unreachable: `do_start` refuses every live start
before calling `_spawn`, and `test_guard_no_other_live_path` asserts nothing was spawned. Removing the dead branch is a
one-line change; it is not in copy 6 because it is a behaviour change and needs a go-ahead.
