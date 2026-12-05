# Review copy 5: five fixes, each with the test that fails without it

| # | Bug | Fix | Test |
|---|---|---|---|
| 1 | Every page typed the My Bag caption (`captions.mybag`, falling back to `captions.post`) | `driver.caption_for` reads `captions[group["page"]]` only. A missing page, a missing caption or a group without a page stops the group before the click. There is no fallback to another page's caption. | `test_new_pieces.py::TFixes::test_fix1_caption_missing_for_that_page_stops_152x`, `test_fix1_caption_of_its_own_page_is_typed`, `test_fix1_group_without_page_refused` |
| 2 | A live order was consumed before the vision model check, so a failed check spent the order | `main._live_gate` checks the order, the prior dry run and the model, and only then burns the order. Still single-use, still spent before the first click. | `TFixes::test_fix2_model_down_does_not_burn_the_order` |
| 3 | `machine.load_checkpoint` existed but nothing called it: a crashed group restarted from `open_page` | `Driver.checkpoint` writes one `logs/checkpoints.json` for all groups, `driver.load_resume` reads it, `machine.run_session(resume=...)` passes the saved state into `run_group`, and a finished group clears its entry. | `TFixes::test_fix3_resume_skips_steps_already_done` |
| 4 | `wait_loaded` returned False on an unsettled screen and the step continued anyway | `machine.run_group` raises `GroupStop("screen_not_stable")` on a False. The signature covers only the calibrated control boxes, so a playing video elsewhere is not mistaken for an unsettled screen. | `TFixes::test_fix4_unstable_screen_stops_the_group` |
| 5 | `browser.open_url` used `endswith("facebook.com")`, so `evilfacebook.com` and `notfb.com` passed | `browser.host_ok` parses the URL, requires https, rejects userinfo, lowercases the host, strips the port, then accepts only `facebook.com`, `fb.com` or a real subdomain of either. | `TFixes::test_fix5_url_gate_refuses_lookalikes` |

## Copy 6 (tests and documentation, plus the changes Rio asked for)

| item | change | test |
|---|---|---|
| Calibration report | `calibrate` now writes profile path, Chrome version and window rect, screen size, DPI scale, zoom, post kind, one anchor PNG per control, and a note that 3.4.2 calibration is not reused. `calibrate --check` prints the fields. | test_copy6.py::TCalibrationReport |
| Reel versus normal | `config.json` carries `post_kind` per page; `calibrate --kind normal|reel` records the kind it was made for. A run refuses when the observed post kind or the calibration kind differs from the configured one. | TPostKind (4 tests) |
| Rollback | `fbshare/rollback.py` plus `py -m fbshare.main rollback --list/--restore/--dry-run`, with a pre-rollback snapshot. | TRollback (2 tests) |
| Signature before overwrite | proven by a tampered release being refused with the installed file unchanged, and by the good path backing up the replaced file. | TUpdateGate (2 tests) |
| Request coverage | 25 request numbers that had code and no test now have one. | tests/test_requests_extra.py (25 tests) |
| Guard proof sheet | docs/guard_proof.md, one test per guard. | tests/test_guards_proof.py (15 tests) |

## Copy 7 (Rio's second review, nine items)

| item | change | test |
|---|---|---|
| 1, 2 | docs/requests_table.md and docs/manifest.md are regenerated from the real tree as the last step before zipping, and docs/selfcheck.py verifies every manifest row (size and SHA-256) against the tree. The stale root table is gone. | docs/selfcheck.py (run, exit 0) |
| 3 | `bridge._spawn` builds only a dry argv; there is no `--live` string in bridge.py. | test_copy7.py::TBridgeSpawn |
| 4 | The live gate needs a successful `dry_ok` dry run for every page in the session. A failed dry attempt never counts. | TDryRunGate (2 tests) |
| 5 | A caption list is refused (`caption_must_be_a_string`), never silently reduced to its first item. | TCaptionShape |
| 6 | The `_step_open_post` docstring now says the kind is compared and can refuse. | TCaptionShape::test_post_kind_comment... |
| 7 | docs/launcher.md names who places the .cmd, the `certutil` hash check, and the VERSION check before and after. | docs only |
| 8 | `py -m fbshare.main import-key --from <path>` | TKeyImport (4 tests) |
| 9 | docs/laptop_sequence.md: one action per line with expected output and a refusal table. | docs only |
| personal data | The real Telegram chat id is out of config.py, recorder.py and the tests. | TNoPersonalData |

Nothing else changed in this copy: dry still cannot press Post, live still needs a signed single-use order, and nothing starts at boot.
