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

## Copy 8 (Rio's two audit conditions)

| item | change | test |
|---|---|---|
| 1 | `docs/audit_public.py`: the public-tree audit. Its exact patterns are printed by `--list-rules`: Google API keys, `ghp_` and `github_pat_` tokens, PEM private-key blocks, Telegram bot tokens as `id:secret`, 64-hex strings, 43-character base64 and urlsafe-base64 seeds, and both signing keys in raw, hex, base64 and urlsafe-base64 form. It also fails on a real group URL, a bare 15-17 digit id, a Telegram link, a real-looking caption, a long Arabic run in a data file, a log, a database, `config.json`, `settings.json`, a calibration file, a Chrome profile, a group list, a screenshot, a private key file, runtime state or a binary file. | test_copy8.py::TAuditGate (10 tests) |
| 2 | It is the gate: the audit exits non-zero on a hit and docs/evidence.md says no push happens without it, on the tree and on the staged index. | TAuditGate::test_the_staged_index_is_checked_before_a_push, test_evidence_says_no_push_happens_without_the_audit |
| 3 | `docs/key_import.md` writes out the whole chain for Rio: who runs `import-key`, the three sources it reads, the DPAPI store it writes, the source/kind/character-count line it prints, and everything the key never reaches. | TImportPrivacy (3 tests): the result and the printed line are searched for the key and for every 8-character run of it. |
| 4 | `docs/manifest.md` carries a tree hash: the SHA-256 of the sorted `"<sha256>  <path>"` lines of its own table, with the commit line kept as the placeholder. `docs/selfcheck.py` recomputes it and fails when it does not match. | TManifestTreeHash (2 tests) |

## Copy 9 (the group lists, one command)

| item | change | test |
|---|---|---|
| import-342 | `py -m fbshare.main import-342 [--from PATH]`: reads the 3.4.2 `accepted_groups.csv` (group_id, page_id, name, post_count), groups the rows by page_id, builds the URL from the group_id, imports every page into the 4.0.0 store, and prints one line per page plus a total. Default source `%USERPROFILE%\fbshare\accepted_groups.csv`. A single bad row refuses the whole file with the row number and a named reason (`bad_or_missing_id`, `duplicate_id`, `empty_name`, `bad_page`, `bad_url`) and imports nothing. | test_copy9.py::TConvert (3), TImport342 (6), TImport342Cli (3) |

Additive only: a new module `fbshare/import342.py` and a new CLI command. Nothing on the run path changed.

## Copy 10 (the group row is the target check)

| item | change | test |
|---|---|---|
| 1 | The target check moved to the group row. `_step_select_group` reads the first row twice, from two fresh screenshots, and both reads must equal the planned group name (`guards.row_guard`, the same comparison `chip_guard` uses) before the row is clicked. An unreadable or different row refuses with `target_unreadable` or `target_mismatch`, stops that group, and clicks nothing. | test_copy10.py::TRowGuard (8 tests), test_adapters.py::test_row_mismatch_stops_group_before_the_click_152 |
| 2 | `chip` and `next_button` are optional controls. A calibration without them logs `chip not_calibrated` and `next_button not_calibrated` once per run and never refuses a group; a calibrated chip is still an extra guard. `calibrate` prints what it skipped and `calibrate --check` lists it. | TMissingControls (5), TCalibrationSkips (1), test_adapters.py::test_uncalibrated_chip_logs_once_and_does_not_refuse_152 |
| 3 | Every control prints one short Arabic line before its prompt, with the English control name on the same line (`calibrate.prompt_for`, `CONTROL_AR`). `chip` and `next_button` print that they are optional and how to skip. | TCalibrationPrompts (3 tests) |
| 4 | docs/laptop_sequence.md and docs/calibration.md: the kind is chosen per post before calibrating, calibrate on the exact post link pasted in, the two-screen arrangement, and the warning that the recorded screen is the whole virtual desktop so unplugging or rescaling the external monitor refuses with `screen_size_changed`. | docs only |
| why | The chip came from req 152's own wording and was never on a real screen: 3.4.2 has no chip at all, and its driver already recorded that the composer shows no group name. Ahmed's December 2026 UI goes from the group row straight to the composer, so the row is the element that can be read twice. | - |

## Copy 11 (Rio's four conditions on copy 10)

| item | change | test |
|---|---|---|
| 1 | Duplicate names. Before the first group runs, `planner.duplicate_name_exclusions` compares every group in the session by a normalized name (NFKC, Arabic diacritics and tatweel removed, whitespace collapsed, casefolded). The first planned group with that name stays and runs normally; the later ones are skipped, each logged `duplicate_name:<group_id>`, and the summary carries `duplicate_name` (the count) plus `skipped_duplicate_name` (the ids). First-one-wins, accepted explicitly by Ahmed: the name alone cannot tell two groups with the same name apart and the group id is not on screen, keeping all would post twice into the same group, and skipping all would drop a planned post. | test_copy11.py::TDuplicateNames (8), TSessionSummary (2) |
| 2 | Docs: `docs/screen_criteria.md` and `docs/evidence.md` now say the group row decides and a chip is an extra check where one exists; `docs/gemini_prompts.md` documents the row read as the target check and the chip read as the optional second one. | docs only |
| 3 | Honest reasons. `_read_text` takes the missing-region reason from its caller, so the row path refuses `row_region_unknown` (a new reason in the machine's immediate-stop list) and never reports itself as a chip read. `_step_confirm_group` returns `name_matches: None` when no chip was checked (`chip_checked: false`, `row_checked: true`), `True` only after a chip was read and matched, and the machine stops a group on `name_matches is False` only. | test_copy11.py::TRowRegionReason (4), TConfirmGroupIsHonest (4) |
| 4 | The 20-screen table. `05_chip` is gone; the scaffold writes four row cases instead: `05_row_match`, `05b_row_mismatch_a`, `05c_row_mismatch_b` (the two reads disagree), `05d_row_unreadable`. A row case runs `guards.row_guard` on two reads of the row box, exactly as the driver does, and passes only when the guard's outcome is the expected one. The table is 23 cases with `min_cases` 20, so it cannot be all-pass without the row cases, and docs/screen_criteria.md says the row cases are required before any signed release. | test_copy11.py::TScreenRowCases (6), TScaffoldHasTheRowCases (2) |
| why | Rio's review of copy 10: a name-only row check cannot tell two groups with the same name apart, the docs still described the chip as the target check, two reason strings lied about which region was missing, and the screen table's only chip case never ran. | - |

## Copy 12 (the run starts on the post)

| item | change | test |
|---|---|---|
| 1 | `post_urls` in config.json: one post link per page, the same shape 3.4.2 had, and the same link the calibration was made on. It is in `config.example.json` as a placeholder that is deliberately refused (`<` and `>` are bad characters), so the example cannot be run unchanged. | test_copy12.py::TPostUrl (8) |
| 2 | `_step_open_page` opens the post URL of the group's page, never `group["url"]`. `fbshare/posturl.py` holds the rules: https, facebook host, not `/groups/...`, a real path. `Browser.open_url` refuses any `/groups/` URL with `group_url_not_opened`, so no future code path can navigate to a group; the only route to a group is the share dialog's search. | TSessionNavigatesToThePost (5) |
| 3 | The post-kind read runs on that post and logs `post_page` with the URL and the page, so the evidence shows which post was on screen. | TSessionNavigatesToThePost::test_the_kind_read_runs_on_the_post_of_that_page_91 |
| 4 | `main.post_urls_gate` checks every page of the session before the driver, the browser or any window exists: `REFUSED: post_url_missing:<page>` (or `post_url_is_a_group:<page>` and friends), one `page <name>: <reason>` line each, then `nothing started: no window was touched`. `dry-windows` uses the same gate and reports the reason as `aborted`. | TGateBeforeAnyWindow (3) |
| 5 | `calibrate --check` reworked: geometry first and it must pass; then each control on its own screen, opened by the owner as the check prompts; `OK` / `MISMATCH` / `NOT_ON_SCREEN`; passes when geometry is fine, at least one control was checked, and none mismatched. The old "all six against one screenshot" expectation could never pass and is gone from the docs. | TCalibrateCheckOnEachScreen (6) |
| 6 | The public audit's `facebook_group_id` rule (a bare 15-17 digit number) fired on a sha256 inside `docs/manifest.md`, because a hash can contain a run that long. The rule now skips digits that sit inside a 64-character hash (`_inside_a_hash`). This is a loosened assertion, so it comes with three tests: a bare number of that length still fails, the same digits inside a hash do not, and a bare number next to a hash still fails. No other rule moved. | test_copy12.py::TAuditLongNumberInsideAHash (3) |
| 7 | Post URL shapes tightened after Rio's read of 12: `posturl.check` now accepts exactly two forms, `https://www.facebook.com/reel/<reel id>` and `https://www.facebook.com/<page>/posts/<post id>` (also `/posts/pfbid...`), instead of any non-group path. A `share/r/<code>` link, `/videos/`, `/permalink.php`, a profile path and a bare host all refuse `post_url_not_a_post`. The host is read from `parts.hostname` instead of `netloc.split(":")[0]`, a userinfo part refuses `post_url_not_facebook`, and a port other than 443 refuses the new `post_url_bad_port`. docs/laptop_sequence.md step 13, config.example.json and the README note name the two forms and say a `share/r` link is not the configured value. | test_copy12.py::TPostUrl (10) |
| why | The first dry run would have opened a group page instead of the post: `_step_open_page` used `group["url"]`, and 4.0.0 had no post URL anywhere, while 3.4.2 navigated to `post_urls[page]` and req 91 says the source is a specific post from the brand's page, checked visually. Found before Ahmed's first run. Also Rio's finding that `calibrate --check` compared all controls against one grab. | - |

## Copy 13 (the group row is checked without its pixels)

| item | change | test |
|---|---|---|
| 1 | `first_result` is a content control (`anchors.CONTENT`). Its calibrated signature was compared before the click, and a group row is a different group's name and avatar every run, so any group but the calibration group refused `anchor_mismatch`; that is a GroupStop and three in a row end the session. `anchors.verify_shape` now checks what holds for any group: the calibrated box is on this screen and holds a rendered row (`imagelogic.row_shape`: ink between 1% and 98%, ink spread over at least 35% of the columns, more than one column height). No row, an empty list area or one flat block refuses `row_not_rendered`, and that happens before any vision call. | test_copy13.py::TRowShape, TRowRefusals |
| 2 | Which group the row is stays `guards.row_guard`: two reads of that box from two fresh screenshots, both must equal the planned name exactly (casefold and whitespace collapsed, nothing else). A row of another group refuses `target_mismatch`, an unreadable one `target_unreadable`, both before the click. `row_not_rendered` stops the group at once; a degenerate row box keeps `row_region_unknown`. | TTwoGroupNamesInOneSession (4), TRowRefusals::test_the_machine_stops_the_group_on_the_first_missing_row |
| 3 | `calibrate --check` reports `OK first_result (row shape; the name is read at run time)` and `MISMATCH first_result row_not_rendered...` for an empty box, so the check answers the same for two different search terms and can be run that way on the laptop. Every other control keeps its plain `OK <control>` and its signature check. | TCalibrateCheckIsTheSameForAnySearchTerm (4) |
| 4 | Rio's four negative cases, as tests only: an empty list refuses at the gate (no vision call); a loading spinner, a clipped row and a non-row element all pass the shape gate by design and are refused by the two reads (`target_unreadable` for the spinner, `target_mismatch` for the other two) with no click, so the fail-closed claim is proven rather than assumed. Each numeric threshold is pinned by a case that trips it alone, and the three numbers are pinned by name. The row question is a constant: it names no group, excludes the search field, and a test fails if the planned name reaches the vision prompt, so the query cannot be parroted. No behaviour changed in this item. | TTheShapeGateFailsClosedOnNumbers (5), TWhatTheShapeGateCannotSee (3), TTheRowQuestionCannotParrotTheQuery (1) |
| why | Rio's verdict on 12b: the row signature is a dry-run blocker, not a check artefact. On Ahmed's laptop the check reported `MISMATCH first_result anchor_mismatch`, and the same comparison runs inside `_click_item` before every row click, so the first group of the session would have stopped it. The 310 tests used one fake screen for every group and never had two names in one session. | - |

## Copy 14 (the shape gate stops judging richness)

| item | change | test |
|---|---|---|
| 1 | A valid row measured on the laptop came in at ink 0.037, span 0.23, levels 17, and the copy 13 gate refused it on its 0.35 span floor: a short group name in a wide row. The gate is now a blank detector: ink between 0.005 and 0.98, no span floor, no column-height rule. 0.005 is a seventh of the sparsest real row measured and about 400 dark pixels in a typical row box; 0.98 only trips a single solid fill. `row_shape` still returns span and levels and the run still logs them as evidence. | test_copy13.py::TTheShapeGateFailsClosedOnNumbers (5), TASparseRowIsAValidRow |
| 2 | Everything that decides identity stays as it was: the two reads with exact equality after casefold and whitespace collapse, `blank_region` before the click, `target_mismatch` / `target_unreadable`, `row_not_rendered` for a truly blank region, the chip guard, and every other control's signature check. | test_copy13.py::TWhatTheShapeGateCannotSee (3), TRowRefusals (4), TTwoGroupNamesInOneSession (4) |
| why | The laptop's own check: `row_not_rendered:first_result (ink 0.037, span 0.23, levels 17)` on a valid row. The gate had started to decide richness, which made it depend on the group name again, the property copy 13 set out to remove. | - |

## Copy 15 (attributable evidence, and a name read that cannot see the query)

| item | change | test |
|---|---|---|
| 1 | `shot(group, "row_click")` in `_step_select_group`, after `row_guard` passes and before the click: the row that is about to be clicked, named `<HHMMSS>-<nn>-<group_id>-row_click.jpg`, its path in a `row_click` log line. | test_copy15.py::TTheRowClickShotIsAttributable |
| 2 | `shot(group, "composer")` at the end of the preview step, after the caption is typed, with the path in the `preview` line. | TTheComposerShotIsAttributable |
| 3 | The `row_check` line carries `want=<planned name>` next to `read_a` and `read_b`, so the planned name no longer has to be joined from the store. | TTheRowClickShotIsAttributable::test_the_row_check_line_carries_the_planned_name |
| 4 | `_read_text` hands the model the crop only unless `full_screen=True`; the retake re-crops, so a retry cannot widen the view. The row and chip reads (the ones that decide a name) are crops; the post-kind read keeps the screen. Before this, the model saw the search field holding the exact name it was asked to read, and only the prompt kept it off. | TTheNameReadsGetTheCropOnly (3) |
| 5 | docs/evidence.md corrected: it claimed a screenshot after each step, which was never true. It now lists `run-<ts>.jsonl`, `gemini_chat-<ts>.jsonl`, the three shot tags and the `attempts.shot` column. | - |
| why | Rio on copy 14: the row read passed the full screenshot to the model, so the search field with the typed name was in the image and the prompt was the only defence; and a dry window had no click-moment picture, so a reviewer could not compare a `dry_ok` with the row that was actually clicked. | - |

## Copy 16 (the stability check samples one screen)

| item | change | test |
|---|---|---|
| 1 | `wait_loaded` compared every calibrated box on every screen, so on the post screen the dialog and composer boxes were compared against a playing reel and three groups stopped with `screen_not_stable` before any click. It now compares only the controls of the screen the step acts on: `SCREEN_OF` maps each control to its screen (post / dialog / composer, the three screens the calibration walks) and `STEP_TARGETS` maps each step to the control it uses. `stability_items(step)` returns the calibrated controls on that screen. A step that acts on nothing (no chip, no Next) returns `()` and `wait_loaded` returns True; an unknown step falls back to every control. `machine.run_group` passes the step name. | test_copy16.py::TTheStabilityCheckSamplesOneScreen (6), TTheDryRunReachesTheEnd |
| 2 | `calibrate --check` grabs each control once, so a box over a playing reel passed the check and then killed the run. It now grabs the box a second time 1.2 s later and compares it with itself: `UNSTABLE <name> (this box changed between two grabs 1.2 s apart ...)`, the check fails, and the summary keeps its existing shape with one extra line naming the unstable controls. | TCalibrateCheckReportsAMovingBox (5) |
| why | The first dry window on copy 15: three groups failed in 12 seconds, `attempts.note = screen_not_stable`, no per-group log line, so they died before the first click. Ahmed's per-box motion read confirmed four boxes sit on moving pixels on the post screen. The anchor check before each click is untouched, and no recalibration is needed. | - |

## Copy 23 (a supported relabel instead of a re-walk)

| item | change | test |
|---|---|---|
| 1 | `calibrate --set-kind <kind> --drawn-on <kind>` changes `post_kind` and the file's note, and nothing else: every box, anchor and other field is unchanged, and the old file is kept as `calibration.json.bak`. | test_copy23.py::TCondition1OnlyTheKindChanges (3) |
| 2 | It refuses a file that is not a complete v2 calibration with the six required boxes. | test_copy23.py::TCondition2AnIncompleteFileIsRefused (2) |
| 3 | It prints the before and the after, and writes the change and the caller's assertion into the file's own note with the date and the command form. | test_copy23.py::TCondition3ItPrintsAndRecords (2) |
| 4 | The relabel is not proof on its own: the documented sequence is relabel, `calibrate --check` (`post kind reel`, 7 OK, `second_result` OK-shape or OK-empty, 0 MISMATCH, 0 UNSTABLE), `preflight`, then the dry run. | docs/laptop_sequence.md step 10b, docs/calibration.md |
| 5 | It cannot claim boxes drawn on a normal post are a reel calibration: `--drawn-on` is required, a mismatch is refused, and the assertion is recorded in the note. A kind outside `normal`/`reel` is refused on either side, and two jobs in one command refuse `one_at_a_time`. | test_copy23.py::TCondition5ItCannotClaimWhatWasNotDrawn (4), TTheCommand (4) |
| why | Ahmed's calibration says `post_kind normal` while the target post is a reel, so a run refuses it with `calibration_kind_mismatch`. Rio approved a relabel with conditions rather than a full re-walk. | - |

## Copy 22 (Rio's four conditions on the row-shape check)

| item | change | test |
|---|---|---|
| 1 | `second_result` joins `anchors.CONTENT`, so no pixel signature is used for it anywhere it is verified. A test patches `anchors.verify` to raise and the check still passes the row box. | test_copy22.py::TCondition1NoPixelSignature (2) |
| 2 | An empty row box is explicit and counted on its own: `OK-empty second_result (...)` in the line and `6 OK, 1 OK-empty, 0 MISMATCH, 0 UNSTABLE, 0 NOT_ON_SCREEN (7 calibrated)` in the summary. `UNSTABLE` joins the summary as a count. | test_copy22.py::TCondition2TheEmptyRowIsCounted (2) |
| 3 | Only near-empty is the exception: a solid or dark-overlay fill (ink above 0.98), a box off the screen, in another column, above the first row, several rows down, or with a wrong height still fails, and `--add` refuses the same boxes. A box over a white panel reads as near-empty and passes, which is stated here rather than hidden: the box is never clicked, so nothing can follow from it. | test_copy22.py::TCondition3OnlyNearEmptyIsTheException (8) |
| 4 | The run is untouched: `second_result` is in no step's click targets, the pitch rule is the same, the row scan still clicks the row two reads call the plan, `MAX_ROWS` is still 3, and `row_guard` plus the anchor tolerance are unchanged. | test_copy22.py::TCondition4TheRunIsUntouched (4) |
| 5 | `--check` and `--add` return the same verdict for the same box, through `calibrate.second_row_verdict`. | test_copy22.py::TTheTwoPathsStillAgree (3) |
| why | Rio agreed with row-shape verification and set four conditions on it. Two of them the copy 21 diff did not meet: `second_result` was outside `CONTENT`, and an empty box was reported as a plain `OK`. | - |

## Copy 21 (the row-pitch box is a row, not a picture)

| item | change | test |
|---|---|---|
| 1 | `calibrate --check` verified `second_result` with `anchors.verify`, a pixel signature of the box. That box is a group row: another group's name and avatar, or nothing at all when the search returned one result, so the signature could never match and a correct calibration failed with `MISMATCH second_result anchor_mismatch:second_result` while the other six controls read OK. It is verified by shape now, the same bounds `first_result` uses, plus the geometry that makes it a row pitch at all, and an empty box is a pass with a note. | test_copy21.py::TTheRowBoxIsCheckedByShape (7) |
| 2 | `--add` and `--check` read one verdict, `calibrate.second_row_verdict`, so a box over a solid fill, over the search field, off the screen or several rows down is refused by both paths. | test_copy21.py::TTheTwoPathsAgree (3) |
| 3 | Nothing else moved: the pitch rule, the other `add_control` validations, the driver's use of the box and every guard are unchanged, and `first_result` still reports `MISMATCH` on an empty box. | test_copy21.py::TNothingElseMoved (2), TTheRowBoxIsCheckedByShape::test_the_first_row_is_still_refused_when_it_is_empty |
| why | The box was added so a long Arabic group name could be found in row 2 or 3. It was then checked as if it were a fixed control, and it failed on the laptop on a calibration that was right. The verification method was the bug, not the drawing. | - |

## Copy 20 (the top-up on the file that actually exists)

| item | change | test |
|---|---|---|
| 1 | `add_control` checked completeness against every name in `anchors.ITEMS`, which includes `chip` and `next_button`, so `calibrate --add second_result` refused Ahmed's own calibration with `calibration_incomplete:chip,next_button` while `calibrate --check` reported the same file clean. The check now uses `anchors.REQUIRED`, the six controls a run cannot work without; a missing optional control is not an incompleteness, and a missing required one is still refused by name. Nothing else in the top-up changed. | test_copy20.py::TTheTopUpOnTheLaptopFile (6), TTheRequiredSet (2) |
| 2 | The build marker is `review-20`; the copy 19 marker test now pins the property (a marker exists) rather than the literal string. | test_copy20.py::TTheBuildIsReview20 (2) |
| why | The top-up was built so Ahmed would not redraw six boxes, and it refused on exactly the file it was built for. The tests that shipped with it used a calibration that held all eight names, so they could not see it. The new tests build the file Ahmed has (six boxes, no chip, no next_button) and pin both directions: the add succeeds there, and a file missing a required box is still refused. | - |

## Copy 19 (the name read, every visible row, and a control that hides over video)

| item | change | test |
|---|---|---|
| 1 | A name read is a question answered in words, through the text transport (`Vision.classify`), never a control search. `_read_text` handed the question to `ask` as the control's TARGET, so "answer with the target string" was a natural answer, and copy 18's log shows exactly that: the row read came back as the question text, twice, with `match: true`. An answer that is the question, contains it, or is empty is not a read: one retake on a fresh grab, then `target_unreadable`. The crop is still the only thing sent, so the search field on the same screen is still out of view. | test_copy19.py::TTheNameReadIsAQuestion (7) |
| 2 | Every visible row is read, not only the first. Facebook ranks other groups first for a long Arabic name, so a first-row-only rule could never match a 15-character name. Row 1 is the calibrated `first_result`; rows 2 and 3 are derived from the calibrated pitch of the optional `second_result` box. Row 1 is read twice, as before; a later row costs one read unless its first read equals the plan, and only a row that two reads both call the plan is clicked. No visible row matching stops the group as `target_not_in_list`. Without `second_result` exactly one row is read and the refusal stays `target_mismatch`, so nothing moved for an existing calibration. | test_copy19.py::TEveryVisibleRow (12) |
| 3 | The anchor check gets one more look before it refuses: a short pause, a fresh grab, the same exact check. The refusal now logs `anchor_refused` with the control's name in the note and in the reason, so a bare `anchor_mismatch` in the run log no longer leaves which control it was to be inferred from the neighbouring rows. The reason the machine reads is still exactly `anchor_mismatch`, so a mismatch still stops its group at once. The screen that refused is kept as `<HHMMSS>-<nn>-<group_id>-anchor_refused.jpg` and its path is in the `anchor_refused` row, so the next dry run shows whether the control was dimmed or hidden rather than moved. | test_copy19.py::TTheAnchorRetry (5) |
| 4 | The Share button lives over playing video, whose control rail hides itself and wakes on pointer movement. On the retry, and only for `share_button`, the pointer is moved onto the calibrated box and moved 4 px: no button is pressed and no click is sent, and the click after it still needs a full signature match. The tolerance itself is unchanged: `sig_close` still accepts at most 6 of 256 cells differing by more than 1, pinned by a test. | test_copy19.py::TTheShareButtonOverVideo (4) |
| 5 | The two name questions have one definition, in `fbshare/screens.py`, shared by the driver and the 20-screen table, so a question cannot say "the FIRST row" while the driver reads the third. The screen table's row cases now go through the text transport too (`screens.run(..., ask_text=)`, and `main` passes `v.classify`), so the table tests the path the run uses instead of the control protocol with the question as the target. The build marker is `review-19`; the copy 18 marker test now pins the property (a marker exists and `version` prints it). | test_copy19.py::TTheBuildIsReview19 (4), test_copy11.py::TScreenRowCases::test_the_question_is_the_one_the_driver_asks |
| 6 | `calibrate --add second_result` adds ONE optional box to the calibration the run already uses, so a row pitch does not cost six redrawn boxes. It refuses a control that is not optional (a required one is a full calibration), a file that is not a complete v2 calibration, and a screen or Chrome window that moved (`screen_size_changed`, `chrome_window_moved`), because every box in the file is only meaningful there. The new box is validated before anything is written (below `first_result`, same column, plausible pitch and height), the previous file is kept as `calibration.json.bak` so the add is undone by copying it back, and the other boxes are never touched. `REFUSED: <why>` and exit 1 on any refusal. | test_copy19.py::TAddingOneBox (10) |
| why | The copy 18 dry window stopped 3 of 9 groups before any click: two `anchor_mismatch` on `share_button` over a reel, and one `target_mismatch` where the row read echoed the question back. Ahmed's own measurements and the run log named all three: the same share_button box passed on one group and failed on the next two, and the row reads returned the question text itself. Item 1 removes the mechanism that produced the echo, item 2 removes the reason a long name could never match, and items 3 and 4 address a control that is there but not drawn when it is looked at. | - |

## Copy 18 (the vision call names a model the API accepts)

| item | change | test |
|---|---|---|
| 1 | `Vision._model()` returned the configured NAME ("flash", "flash-lite") and `gemini.HttpVision` put it straight into the URL, so every call asked for `models/flash` and got a 404. `appsettings.resolve_model` is now the one mapping (name to id, an id passes through), used by `Vision.ask`, `Vision.classify`, `HttpVision`, `HttpClassify`, `check_models` and the login check, and `main._load` hands the run settings that already hold ids. | test_copy18.py::TTheModelNameBecomesAnId (7), test_vision_image.py::test_model_switch_80pct_111, test_requests_extra.py::TReq110 |
| 2 | `gemini.HttpError` keeps the HTTP status, and every vision log row records `error` (scrubbed `Type: message`), `status` when there is one, `timeout`, `slow_call`, or `reply:<why>`. | TTheVisionLogNamesTheError (5), TTheLogRowNamesTheStatusAndTheId (3) |
| 3 | `doctor` makes one real classify call through the same construction the run uses, prints the last call's error when it fails, and `preflight` (which runs doctor) therefore cannot pass on a path the run does not use. | TTheDoctorProvesTheRunsOwnVisionPath (3), TTheDoctorLineNamesTheCause (1) |
| 4 | A kind read that failed for `vision_failing`, `vision_too_slow` or `vision_limit` now aborts the session on the first group instead of costing three; `consecutive_fail_stop` is wired from settings into `run_session`, and the summary label follows it (`fail_stop`). | TOneDeadTransportDoesNotBurnThreeGroups (4) |
| 5 | A NULL `GlobalLock` frees the HGLOBAL before raising `clipboard_lock_failed`. | TTheClipboardBlockIsFreed (2) |
| 6 | The build marker is `review-18`; the copy 17 marker test now pins the property rather than the literal string. | TTheBuildIsIdentifiable (2) |
| why | The copy 17 dry window failed all three groups with `post_kind_unknown:vision_failing` and no click. Ahmed's probe printed `vision sends {'primary': 'flash'}`, `real ids {'flash': 'gemini-3.5-flash-lite'}`, which is the whole bug: the run asked for a model that does not exist, and the fail-closed kind read was the only reason it stopped instead of clicking. The same failure was underneath copy 16's swallowed `post_kind unknown:VisionStop`. | - |

## Copy 17 (the clipboard, and a crash that costs one group)

| item | change | test |
|---|---|---|
| 1 | `set_clipboard` and `get_clipboard` call `GlobalAlloc`, `GlobalLock`, `GetClipboardData` and `SetClipboardData` through `ctypes.windll` with no prototype, so ctypes assumes `c_int` for every return value and argument and truncates the pointer-sized HGLOBAL. `GlobalLock` then fails on a value that was never a handle: `EnvError: clipboard_lock_failed`, on the first Arabic group name, deterministically on 64-bit Python. All nine signatures are now declared in `_clip_api`, which both functions call. | test_copy17.py::TTheClipboardDeclarations (2), TTheClipboardWorksWithA64BitHandle (4) |
| 2 | A failed `SetClipboardData` frees the HGLOBAL with `GlobalFree` (it leaked before), and `paste_text` retries `clipboard_busy` twice before treating it as a failure, so real contention costs a moment rather than a group. | TPasteRetriesABusyClipboard (3) |
| 3 | `doctor` gains a clipboard round-trip line on Windows. It writes and reads back both shapes the run pastes, an Arabic group name and a caption over 80 characters, and fails if either comes back different, so the preflight proves the paste path before a run. | TPasteRetriesABusyClipboard::test_a_round_trip_helper_reports_both_ways, test_the_helper_covers_an_arabic_name_and_a_caption_over_eighty_characters |
| 4 | An unexpected exception during a step is recorded as `failed / navigation / crash:<Type>:<message>`, with the frame that raised it in a `crash` log line, and counts toward the three-failure rule instead of ending the session with a traceback. The category stays inside the five req 145 fixes. | TACrashIsOneGroupNotTheSession (6) |
| 5 | `EnvError` from the mouse or browser becomes `guards.Refuse("env_<why>")`, which the machine already retries twice; a pyautogui `FailSafeException` becomes `corner_stop`, which is now in the immediate-stop set, so an emergency stop is not retried. | TAnOsFailureIsANamedRefusal (3), TACrashIsOneGroupNotTheSession::test_a_corner_stop_ends_the_group_at_once |
| 6 | The post kind is a question, not a control. The read went through the control protocol (`ask`, which demands a control's `x`, `y` and `match`), so a classification's `match: false` or a confidence under 0.7 surfaced as `VisionStop("anchor_mismatch")` / `("low_confidence")`. `Vision.classify` asks the question in words and uses the text transport when there is one; it cannot answer `anchor_mismatch`. On the calibrated reel the model's answer is now `reel`. | TThePostKindIsAQuestion (5) |
| 7 | An unreadable kind is fail-closed. `_step_open_post` logs `post_kind unreadable:<why>` and refuses `post_kind_unknown:<why>`, which is retried like any other refusal and then stops the group; an answer that parses to nothing refuses `post_kind_unknown:unparsed`. Nothing is clicked on an unknown kind. This moves one copy 6 assertion: `test_unknown_observed_kind_is_not_guessed_and_stops_the_group` used to accept the swallowed `unknown:<Type>` note and now expects `post_kind_unknown:unparsed`. No click guard was loosened. | TThePostKindIsAQuestion::test_an_unreadable_answer_stops_the_group_and_clicks_nothing, test_a_failed_kind_read_names_the_reason_and_stops, test_a_classification_cannot_fail_with_anchor_mismatch |
| 8 | `group_stop` and `session_abort` are log lines, each carrying the reason, the group id and the req 145 category, so every stop is visible in the run log and not only in `attempts.note`. | TEveryStopIsVisible (2) |
| 9 | `fbshare.MARKER = "review-17"`, printed by `version` as `build: review-17`, and `tests/test_copy17.py`, so an install is confirmable on the laptop without trusting the version number (the version stays 4.0.0). The one-line check: `py -m fbshare.main version` prints `build: review-17`. | TTheBuildIsIdentifiable (2) |
| why | The first copy 16 dry run reached the group row, typed the Arabic name, and died with `fbshare.winmouse.EnvError: clipboard_lock_failed`. It was not contention: the clipboard path had never worked on 64-bit Windows, and the Arabic caption would have failed the same way one step later. In the same run both groups logged `post_kind unknown:VisionStop` on the calibrated reel and the run clicked Share anyway, which is why the kind read and its fail-closed path are in this copy. | - |
