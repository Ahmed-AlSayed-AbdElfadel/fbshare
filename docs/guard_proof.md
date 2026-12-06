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
| Group row check before the click (req 152) | fbshare/guards.py, fbshare/driver.py | `row_guard` inside `_step_select_group`: two reads of the first row, two fresh screenshots, both must equal the planned group; the row is clicked only after that | test_copy10.py::TRowGuard, test_adapters.py::test_row_mismatch_stops_group_before_the_click_152 |
| The screen must settle before a step acts, and only that screen is compared (req 101, 155-157) | fbshare/driver.py, fbshare/machine.py | `SCREEN_OF`, `STEP_TARGETS`, `stability_items(step)`, `wait_loaded(step)`: the comparison covers the controls of the screen the step acts on; a step that acts on nothing returns True; an unknown step falls back to every control | test_copy16.py::TTheStabilityCheckSamplesOneScreen, TTheDryRunReachesTheEnd |
| A box that moves cannot be used as an anchor (req 148, 155) | fbshare/calibrate.py | `_motion`: after a control passes its anchor check it is grabbed again 1.2 s later and compared with itself; `UNSTABLE <name>` fails the check | test_copy16.py::TCalibrateCheckReportsAMovingBox |
| A name read cannot see the search field (req 152) | fbshare/driver.py | `_read_text(..., full_screen=False)`: the row and the chip hand vision the crop only, and the retake re-crops; the prompt line that says not to read the search field is the second defence, not the only one | test_copy15.py::TTheNameReadsGetTheCropOnly |
| A dry result is attributable to a group (req 9, 121) | fbshare/driver.py, fbshare/machine.py | `shot(group, tag)`: `row_click` before the row click, `composer` at the end of the preview, `shot` at the end of the group; the group id is in the file name and the path is in the log line and in `attempts.shot`; `row_check` carries `want` next to both reads | test_copy15.py::TTheRowClickShotIsAttributable, TTheComposerShotIsAttributable |
| The first row is checked for being a row, not for a group (req 152) | fbshare/anchors.py, fbshare/imagelogic.py, fbshare/driver.py | `anchors.CONTENT`; `verify_shape` (box on screen + ink between 0.005 and 0.98, a blank detector only) refuses `row_not_rendered`; the row's identity is `row_guard`'s two reads | test_copy13.py::TRowShape, TTwoGroupNamesInOneSession, TRowRefusals, TTheShapeGateFailsClosedOnNumbers, TWhatTheShapeGateCannotSee, TTheRowQuestionCannotParrotTheQuery |
| Chip check independent of the search box (extra guard where the UI has a chip) | fbshare/guards.py, fbshare/driver.py | `chip_guard` (two chip reads; search text never satisfies it); runs only when `chip` was calibrated | test_guard_chip_is_not_the_search_box, test_copy10.py::TMissingControls::test_a_calibrated_chip_is_still_an_extra_guard |
| A name two groups share posts once, in the first planned group | fbshare/planner.py, fbshare/machine.py | `duplicate_name_exclusions` runs before the first group: the first planned group per normalized name is kept, later ones are skipped and logged `duplicate_name`, counted in the summary | test_copy11.py::TDuplicateNames, test_copy11.py::TSessionSummary |
| A row read never reports itself as a chip read | fbshare/driver.py, fbshare/machine.py | `_read_text(..., reason=...)`; the row passes `row_region_unknown`, which stops the group with no click | test_copy11.py::TRowRegionReason |
| The flow starts on the page's own post, never on a group (req 91) | fbshare/posturl.py, fbshare/driver.py, fbshare/main.py, fbshare/browser.py | `posturl.check` / `for_page`; `_step_open_page` opens `post_urls[page]`; `main.post_urls_gate` refuses the whole session before any window is touched; `Browser.open_url` refuses a `/groups/` URL (`group_url_not_opened`) | test_copy12.py::TPostUrl, TSessionNavigatesToThePost, TGateBeforeAnyWindow |
| Each calibrated control is checked on its own screen | fbshare/calibrate.py | `verify`: geometry first, then one control at a time, `OK` / `MISMATCH` / `NOT_ON_SCREEN`, pass only with geometry fine, one control checked and no mismatch; a content control (`anchors.CONTENT`, the group row) reports its row shape instead of its pixels, so the line is the same for any search term | test_copy12.py::TCalibrateCheckOnEachScreen, test_copy13.py::TCalibrateCheckIsTheSameForAnySearchTerm |
| 40 s vision cap, second slow call stops the session | fbshare/guards.py, fbshare/vision.py | `vision_call_ok`, `Vision.ask` | test_guard_vision_40s_cap |
| Model check fails closed | fbshare/gemini.py, fbshare/main.py | `check_models`, `_live_gate(models_ok=False)` | test_guard_models_check_is_fail_closed |
| Clipboard cleared after the Arabic paste | fbshare/winmouse.py | `paste_text` restores the previous clipboard text | test_guard_clipboard_restored_after_arabic_paste |
| No autostart flag is ever created | fbshare/guards.py, whole package | `forbid_autostart`; no code writes the flag | test_guard_no_other_live_path, test_source_never_creates_flag_153 |

## Known residual, not changed in this copy

`bridge.Bridge._spawn` no longer builds a live command line at all: the `--live` branch was removed in copy 7, and
`test_copy7.py::TBridgeSpawn::test_bridge_source_has_no_live_flag` asserts the string is not in bridge.py. The vestigial
`live=False` parameter on `_spawn` is still there and is queued for removal.
