# 4.0.0 (review copy 24)
- The post URL was typed into the group search field. Ahmed's copy 23 log: `ctrl+l` did not take the address bar while a
  Facebook dialog held the focus, so `browser.open_url`'s keystrokes went into that dialog's search field and the group
  search then matched nothing. `open_url` now presses Escape twice, opens a fresh tab (`ctrl+t`, whose address bar
  Chrome focuses itself), asks Windows which window holds the keyboard focus, and refuses
  `address_bar_not_focused:<class>` instead of typing the URL into whatever the page has focused. An unreadable or
  unfamiliar window class is not treated as evidence that the page has the focus.
- The group search was typed and trusted. Ahmed's log shows the list still unfiltered four to six seconds after the
  paste, so the run read Facebook's default list and reported `target_not_in_list` about a search that never happened.
  `winmouse.paste_text` now selects all and pastes twice with the text still on the clipboard, and waits longer before
  restoring the owner's clipboard, because the page reads the clipboard on its own schedule. Every group logs
  `search_typed` (the planned name and its length) and `search_rows changed=` (whether row 1's pixels changed), so the
  old reason can never be read as "the group is not in that list" again. No refusal reason was added or renamed.
- The Share button lives over playing video. The exact anchor refused twice on one post while the same box passed in
  between, so the control was there and the pixels inside it had moved: the anchor is a 16x16 grayscale signature of
  the box's inner area, which holds the video behind the glyph. `_anchor_retry` now gets three looks with a pointer
  wake over the reel, and every look logs `anchor_score` (differing cells out of 256, plus the glyph numbers).
- The one assertion that moved, for `share_button` only: `anchors.verify_glyph` accepts a bright-glyph match when the
  exact signature no longer matches, meaning the cells that were bright in the stored anchor must still be bright in
  at least 90% of the same cells, with the bright count within half to double. The mask is derived from the anchor the
  calibration already stored, so no re-calibration is needed. What compensates it: the click is still refused on a
  blank region, the very next step needs `search_field`'s exact anchor before anything is typed, and the Post button
  is a separate control behind the order gate. Every other control still needs the exact match, pinned by test.
- The build marker is `review-24`; the copy 23 marker test now pins the property and the exact string is pinned here.

# 4.0.0 (review copy 23)
- `calibrate --set-kind <kind> --drawn-on <kind>` relabels the post kind of a calibration that already exists, for the
  case Ahmed hit tonight: his walk ran without `--kind`, so the file says `normal` while the target post is a reel, and
  a run refuses that with `calibration_kind_mismatch`. Redrawing seven boxes to change one word is not worth it.
- It changes `post_kind` and the file's own `note`, and nothing else: every box, anchor, screenshot reference and other
  field is unchanged, the file is rewritten by the same writer every calibration uses, and the previous file is kept as
  `calibration.json.bak`. A file that already says the kind is left untouched and nothing is written.
- It refuses a file that is not a complete v2 calibration with the six required boxes (`calibration_old`,
  `calibration_incomplete:<names>`), a kind outside `normal` and `reel` (`unknown_kind:<kind>`), and a call without the
  assertion (`drawn_on_required`).
- The caller has to state which kind the boxes were drawn on, and a mismatch is refused
  (`drawn_on_mismatch:<drawn>!=<kind>`), so the command can never turn boxes drawn on a normal post into a reel
  calibration. The assertion is written into the file's note with the date and the command form, so the change is
  attributable, and the command prints the before and the after.
- The relabel is not proof on its own. The sequence is relabel, then a clean `calibrate --check` showing `post kind
  reel`, 7 OK with `second_result` OK-shape or OK-empty, 0 MISMATCH, 0 UNSTABLE, then `preflight`, then the dry run.
- `--check`, `--add` and `--set-kind` are three different jobs, so asking for two at once refuses `one_at_a_time`.
- The build marker is `review-23`; the copy 22 marker test now pins the property and the exact string is pinned here.

# 4.0.0 (review copy 22)
- `second_result` joins `anchors.CONTENT`, the shape-checked controls, so no pixel signature is used for it anywhere it
  is verified, `calibrate --check` included. Both entries are group rows: `first_result` is the row that is clicked,
  `second_result` is only a geometry reference for the row pitch.
- An empty row-pitch box is explicit and counted on its own: the line reads `OK-empty second_result (...)` and the
  summary reads `6 OK, 1 OK-empty, 0 MISMATCH, 0 UNSTABLE, 0 NOT_ON_SCREEN (7 calibrated)`, so a reader sees that no
  row was visible. `UNSTABLE` joins the summary as a count; the detail line is unchanged.
- Only near-empty is the exception. A box filled solid or by a dark overlay (ink above 0.98), a box off the screen, in
  another column, above the first row, several rows down or with a wrong height still fails, in `--check` and in
  `--add` alike. One edge the ink floor cannot decide: a box over a white panel reads as near-empty and passes as
  `OK-empty`. It is safe because the box is never clicked, so a row read from it finds no name and no click follows.
- The run is untouched: the pitch rule, the row scan, `MAX_ROWS`, the driver's use of the box and every guard are
  exactly copy 19's. `first_result` still reports `MISMATCH` when its box is empty.
- The build marker is `review-22`; the copy 21 marker test now pins the property and the exact string is pinned here.

# 4.0.0 (review copy 21)
- `calibrate --check` no longer fails a correct calibration on the optional row-pitch box. `second_result` is a group
  row: its pixels are whatever the search returned, another group's name and avatar, and when the list holds one result
  the box is empty, so `anchors.verify`'s pixel signature could never match it and the check reported
  `MISMATCH second_result anchor_mismatch:second_result` on Ahmed's laptop while the other six controls read OK. It is
  now verified the way the group row is: by shape (ink inside the same bounds `first_result` uses), plus the geometry
  that makes it a row pitch at all (below `first_result`, same column, a plausible gap and height). An empty box at
  check time is `OK second_result (no second row on screen ...)`, because the box is a geometry reference and never a
  control that is clicked.
- `calibrate --add second_result` reads the same verdict (`calibrate.second_row_verdict`), so the two paths cannot
  disagree: a box over a solid fill, over the search field, off the screen or several rows down is refused by both.
- Nothing about the run changed: the pitch rule, `add_control`'s other validations, the driver's use of the box and
  every guard are untouched, and `first_result` still reports `MISMATCH` when its box is empty.
- The build marker is `review-21`; the copy 20 marker test now pins the property and the exact string is pinned here.

# 4.0.0 (review copy 20)
- The top-up works on the calibration file Ahmed actually has. `add_control` checked completeness against every name
  in `anchors.ITEMS`, and that tuple includes `chip` and `next_button`, which this UI does not have, so
  `calibrate --add second_result` refused his own file with `calibration_incomplete:chip,next_button` while
  `calibrate --check` reported that file clean. The check now uses `anchors.REQUIRED`, the six controls a run cannot
  work without (share_button, share_dialog, search_field, first_result, caption_box, post_button); a missing optional
  control is not an incompleteness. Every other validation is unchanged: an incomplete required set is still refused
  with the missing names, a moved screen or Chrome window is still refused, and the new box is still validated before
  anything is written.
- The build marker is `review-20`; the copy 19 marker test now pins the property and the exact string is pinned here.

# 4.0.0 (review copy 19)
- A group name is read as a question, not as a control. `_read_text` passed the question to `Vision.ask` as the
  control's TARGET, and the row read answered with the question text itself, twice, with `match: true`; `row_guard`
  then refused correctly, so the group stopped as if the row showed another group. Name reads now go through
  `Vision.classify` (the text transport): a crop and a question in, a name out, no coordinates and no match flag. An
  answer that is empty, longer than 120 characters, equal to the question or inside it is not a read: one retake on a
  fresh grab, then `target_unreadable`. The crop is still the only image sent, so the search field stays out of view.
- Every visible row is read, not only the first. Facebook ranks other groups first for a long Arabic name, so a
  first-row-only rule could never match one. Row 1 is the calibrated `first_result`; rows 2 and 3 come from the
  calibrated pitch of the new OPTIONAL `second_result` box (the second visible row, never clicked). Row 1 is read
  twice as before, a later row costs one read and gets its second only when the first equals the plan, and the click
  still needs two reads that both equal the planned name. No visible row matching stops the group as
  `target_not_in_list`. A calibration without `second_result` reads exactly one row and keeps `target_mismatch`, so
  nothing moved for an existing calibration; that box is the one new thing Ahmed has to draw to get the wider scan.
- The anchor check gets one more look before it refuses, and the refusal names the control. Copy 18's log had the same
  `share_button` box pass on one group and refuse on the next two, with the control name stripped from the reason.
  `_anchor_retry` pauses, grabs again and runs the same `anchors.verify`; a second mismatch logs `anchor_refused` with
  the control's name in the note and in the reason. The reason the machine reads is still exactly `anchor_mismatch`,
  so a mismatch still stops its group at once.
- The Share button lives over playing video, whose control rail hides itself and wakes on pointer movement. On the
  retry, and only for `share_button`, the pointer is moved onto the calibrated box and 4 px off it, with no press and
  no click; the click that follows still needs a full signature match. The tolerance is unchanged: `sig_close` still
  accepts at most 6 of 256 cells differing by more than 1, and a test pins that.
- `calibrate --add <control>` adds one optional box to the calibration the run already uses, so measuring the row
  pitch does not cost six redrawn boxes. It refuses a control that is not optional, an incomplete or old file, and a
  moved screen or Chrome window; it validates the new box before writing (below `first_result`, same column, plausible
  pitch and height); it keeps the previous file as `calibration.json.bak`; and it never touches the other boxes.
- The row and chip questions have one definition, in `fbshare/screens.py`, shared by the driver and the 20-screen
  table, so a question cannot say "the FIRST row" while the driver reads the third. The build marker is `review-19`;
  the copy 18 marker test now pins the property (a marker exists and `version` prints it) and the exact string is
  pinned here.

# 4.0.0 (review copy 18)
- The vision call names a model the API accepts. `Vision._model()` handed out the configured NAME ("flash",
  "flash-lite") and `gemini.HttpVision` put that name straight into the request URL, so every call asked Gemini for
  `models/flash` and got a 404; `http_post` turned that into `RuntimeError("http_404")`, `classify` counted it twice
  per call, and two calls stopped the group with `vision_failing`. The check at the start of the run used `model_ids`
  and passed, so the run started and then every vision call failed. `appsettings.resolve_model` is now the one place a
  name becomes an id, and `Vision.ask`, `Vision.classify`, `HttpVision`, `HttpClassify`, `check_models` and the login
  check all go through it; `main._load` hands the run settings that already hold ids, so the request URL, the vision
  log row and the doctor line name the same id. An id passes through unchanged, so a settings.json that holds ids keeps
  working.
- Every vision log row now carries the failure: `error` is the scrubbed `Type: message` (never the key), `status` is
  the HTTP code when the transport has one (`gemini.HttpError` keeps it), `timeout` and `slow_call` name the other two,
  and a reply that is not the contract records `reply:<why>`. `vision_failing` used to name no cause at all.
- `doctor` gains a `vision` line that makes one real classify call through the same construction the run uses
  (`HttpVision` plus the text transport) and prints the last call's error when it fails, so `preflight` cannot pass on a
  path the run does not use.
- A broken vision transport no longer costs three groups. A kind read that fails for `vision_failing`,
  `vision_too_slow` or `vision_limit` stops the session on the first group, and the attempts row keeps the reason
  (`post_kind_unknown:<why>`); an unreadable kind still costs only its own group. `consecutive_fail_stop` is now wired
  from settings into the session, so it can be set to 1 and stop after the first failure of any kind, and the summary
  label follows the setting (`fail_stop` instead of `three_failures`). This is a behaviour change: fewer groups are
  spent proving a dead transport.
- A `GlobalLock` that returns NULL frees the clipboard block before `EnvError("clipboard_lock_failed")`, the way the
  failed `SetClipboardData` path already did.
- The build marker is `review-18`. The copy 17 test that pinned the literal `review-17` now pins the property (a marker
  exists and `version` prints it), because the marker names the build; the exact string is pinned here.

# 4.0.0 (review copy 17)
- The clipboard works on 64-bit Windows. `set_clipboard` called `GlobalAlloc` and `GlobalLock` through `ctypes.windll`
  with no prototype declared, so ctypes assumed a 32-bit int for every return value and argument and truncated the
  pointer-sized HGLOBAL; `GlobalLock` then failed on a value that was never a handle and the run died with
  `EnvError: clipboard_lock_failed` on the first Arabic group name. All nine Win32 signatures are now declared in one
  helper, so the handle stays 64 bits. The same truncation made `get_clipboard` return None, which is why the
  "restore the owner's clipboard" step never restored anything.
- A failed `SetClipboardData` frees the block instead of leaking it, and a busy clipboard is retried twice before it is
  a failure. `doctor` now writes and reads back BOTH shapes the run pastes, an Arabic group name and a caption over 80
  characters, through the real clipboard and fails the line if either comes back different, so the preflight proves the
  paste path before a run instead of failing in the middle of one.
- An unexpected exception during a step is one failed group, not a dead session: it is recorded as
  `failed / navigation / crash:<Type>:<message>` with the frame that raised it in a `crash` log line, and the three
  failure rule stops the session cleanly. The category stays inside the five req 145 fixes; the type is in the note.
- `EnvError` from the mouse or the browser becomes a named refusal (`env_<why>`) that is retried twice, and a pyautogui
  `FailSafeException` becomes `corner_stop`, which now stops the group at once instead of being retried.
- The post kind is read as a question, not as a control. The old read went through the control protocol, which demands a
  control's `x`, `y` and `match`; a classification has no control, so the model's `match: false` (or a confidence under
  0.7) surfaced as `VisionStop("anchor_mismatch")` / `("low_confidence")`, the step logged `unknown:VisionStop` and
  clicked Share anyway. `Vision.classify` asks the question in words, uses the text transport when there is one, and
  cannot answer `anchor_mismatch`. On the calibrated reel it now answers `reel`.
- A kind that cannot be read is now fail-closed: the step logs `post_kind unreadable:<why>` and refuses
  `post_kind_unknown:<why>` (retried like any other refusal, twice), so a group whose kind is unknown stops instead of
  sharing a post whose kind nobody read. `post_kind_unknown:unparsed` covers an answer that parses to nothing.
- `group_stop` and `session_abort` are log lines now, carrying the reason, the group id and the req 145 category, so a
  reviewer reads why a group stopped in the run log and not only in `attempts.note`.
- `fbshare.MARKER = "review-17"` is printed by `version` as `build: review-17`, so an install is confirmable on the
  laptop by the marker and `tests/test_copy17.py`, not by the version number alone (the version stays 4.0.0).

# 4.0.0 (review copy 16)
- The "has this screen settled" check before each step now samples ONE screen, the screen that step acts on, instead of
  every calibrated box on the desktop. The first dry run on 15 stopped three groups with `screen_not_stable` in 12
  seconds before any click: on the post screen the dialog and composer boxes were compared against a playing reel, so
  their pixels changed on every grab. Measured on the laptop, max pixel difference between shots taken seconds apart:
  share_button [0,0], share_dialog [0,0], search_field [131,161], first_result [154,142], caption_box [151,144],
  post_button [24,56]. The set comes from `SCREEN_OF` (the screen each control lives on) and `STEP_TARGETS` (the
  control each step acts on); a step that acts on nothing (a UI with no chip and no Next) has nothing to settle, and a
  step nobody wrote yet falls back to every control, which is the stricter check.
- `calibrate --check` now double-grabs each control 1.2 s apart and reports `UNSTABLE <name>` when the box moved, so a
  box sitting on a video can no longer pass the check and then stop the run. The old check grabbed once.
- No recalibration is needed: the calibration on the laptop is right, only the sampling was wrong.

# 4.0.0 (review copy 15)
- Evidence per group, so a reviewer can check a `dry_ok` against the picture instead of joining files later: the first
  group row is photographed just before it is clicked (`row_click`), the composer is photographed with the caption in
  it (`composer`), and both files carry the group id in their names and their paths in the log line.
- The `row_check` line now carries `want` (the planned group name) next to the two reads.
- A read that decides a NAME no longer sees the whole screen: the row read and the chip read hand the model the crop
  only, and a retake re-crops, so a retry cannot widen the view. The search field holds the very name being read, so
  the prompt line is now the second line of defence rather than the only one. The post-kind read keeps the whole
  screen, because it decides a kind, not a name.
- docs/evidence.md now describes the files the code actually writes.

# 4.0.0 (review copy 14)
- The shape gate is a blank detector and nothing else. Ahmed's laptop measured a valid row at ink 0.037 and span 0.23
  (a short group name in a wide row) and the copy 13 gate refused it on a 0.35 span floor, so the gate was
  name-dependent again. The span floor and the column-height rule are gone; only ink decides, between 0.005 and 0.98.
  0.005 is a seventh of the sparsest real row measured, and 0.98 only trips one solid fill. `row_shape` still returns
  span and levels, and the log line still records them, as evidence for the next diagnosis.
- A sparse row is now a named fixture: gate passes, both reads accept it, the row is clicked.

# 4.0.0 (review copy 13)
- The first group row is verified without its pixels. Its signature could only ever match the one group that was on
  screen at calibration time, so every other group refused `anchor_mismatch` before the click, and three of those end
  the session. `anchors.CONTENT` marks the row as a content control: `anchors.verify_shape` checks that the calibrated
  box is on this screen and holds a rendered row (ink spread across it, more than one column height) and refuses
  `row_not_rendered` when the list is empty or has not rendered, before any vision call. Which group the row is stays
  the two vision reads' job (`guards.row_guard`, two fresh screenshots, both must equal the planned name).
- `row_not_rendered` stops the group at once, like the other row reasons. A degenerate row box keeps its old reason
  (`row_region_unknown`), and every other control keeps its exact signature check.
- Negative tests for what the shape gate must not accept: an empty list refuses at the gate (`row_not_rendered`, no
  vision call). A loading spinner, a clipped row and a non-row element carry ink and column structure, so the gate
  passes them by design and the two reads refuse (`target_unreadable` / `target_mismatch`) with no click; each of
  those three pins that sequence, gate passes then guard refuses. Every threshold is pinned by a case that trips it
  alone (the ink floor, the span floor, one column height) and by the three numbers themselves.
- The row question is a constant that names no group and tells the model not to read the search field, so the search
  text cannot be parroted back as the row. A test fails if the planned name ever reaches the vision prompt.
- `calibrate --check` reports the row on its structure: `OK first_result (row shape; the name is read at run time)`,
  which is the same line for any search term, so the check can be run with two different terms.

# 4.0.0 (review copy 12b)
- `post_urls` accepts exactly two forms: a reel (`/reel/<reel id>`) and a normal post (`/<page>/posts/<post id>`).
  A `share/r/<code>` link is refused (`post_url_not_a_post`); it is the share copy, not the post's address.
- The host comes from `parts.hostname` (no `netloc.split(":")`), userinfo is refused and a port other than 443 is
  refused as `post_url_bad_port`.
- docs/laptop_sequence.md step 13, config.example.json and the README note state the two forms.

# 4.0.0 (review copy 12)
- The run starts on the page's own post: `post_urls` in config.json (page -> post link), opened for every group, and the
  post-kind read runs on it. 4.0.0 had no post URL at all and opened the group page instead.
- No code path navigates to a `/groups/` URL any more; the browser refuses one outright.
- A session refuses up front, before any window is touched, when a page has no usable post link
  (`REFUSED: post_url_missing:<page>`), instead of failing on the first group.
- `calibrate --check`: geometry first, then each control on its own screen (OK / MISMATCH / NOT_ON_SCREEN), because the
  anchor check does not search and the six controls live on three different screens.

# 4.0.0 (review copy 11)
- Groups that share a normalized name: the first planned one runs, the later ones are skipped and logged
  `duplicate_name` with the count in the summary. The name cannot tell two groups apart and the id is not on screen,
  so keeping all would post twice into the same group.
- The row path has its own reason (`row_region_unknown`); a row read never reports itself as a chip read.
- `confirm_group` says honestly whether a chip was checked: `name_matches` is None when no chip exists on the UI.
- The screen table: the chip case is replaced by four row cases (match, two mismatches, unreadable), required for
  the full 20/20 before any signed release.

# 4.0.0 (review copy 10)
- calibration prints one short Arabic line per control, English name on the same line, so the terminal itself says
  what to point at; the two optional controls say they are optional and how to skip.
- docs: the post kind is chosen per post, calibrate on the exact post link pasted in, the two-screen arrangement,
  and the virtual-desktop screen-size warning.
- req 152 moves to the group row: two independent reads of the first result row, from two fresh screenshots, must
  both equal the planned group before the row is clicked (`target_unreadable` / `target_mismatch`, no click).
- `chip` and `next_button` are optional controls: a UI without them logs `chip not_calibrated` once and never
  refuses a group, and a calibrated chip stays an extra guard.
- `py -m fbshare.main import-342`: the 3.4.2 accepted_groups.csv in, every page imported, one line per page and a
  total, nothing imported when a row is bad. No manual splitting and no URL column to fill.
- `docs/audit_public.py`: the public-tree audit, and the gate before any push. It refuses key material in every form
  we know, real group ids, captions and Telegram links, and every file that belongs only on the laptop (logs,
  databases, config.json, calibration, Chrome profile, group lists, screenshots, private keys, runtime state).
  `--list-rules` prints the exact patterns; a hit exits non-zero.
- docs/key_import.md: the Gemini key chain for review (who runs `import-key`, what it reads, what it stores
  encrypted, what it prints), with a test that the printed line holds no run of the key.
- docs/manifest.md carries a tree hash over its own rows, recomputed by docs/selfcheck.py.
- bridge: `_spawn` no longer builds a live command line at all; there is no `--live` anywhere in bridge.py.
- The live gate needs a successful dry run (`result='dry_ok'`) for every page in the session, not just any attempt.
- A caption list is refused instead of silently taking its first variant; captions are one string per page.
- `import-key --from <path>`: copies the Gemini key from the existing install into the DPAPI store, never printing it.
- Calibration report fields (profile, window, screen, DPI, zoom, post kind, anchor PNGs) and `calibrate --kind`.
- Reel/normal guard: the observed kind and the calibration kind must match the configured kind.
- `rollback --list/--restore/--dry-run`, with a pre-rollback snapshot.
- docs: guard proof sheet, test list, requests table with Logic Done and Laptop Done, file manifest, laptop sequence.
- No real chat id, group id, caption or personal data in the package.

- Clipboard typing for Arabic and long text; the owner's clipboard is restored.
- Chip has its own calibration item; `calibrate --check` verifies anchors without clicking; the file is saved after
  every control.
- `login` (manual login, never types credentials), `models-check` (read-only, runs before every run), `preflight`,
  `dry-windows`, `screen-test`, `screen-cases`.
- monitor.py: Telegram text/photos with scrubbing and a daily cap; chat id from settings.
- Read-only post-kind detection recorded as evidence.

Clean start. Package fbshare, .py only. Defaults in appsettings.py (hard clamps, dry pinned). Anchors/calibration v2.
Signed single-use live order (orderfile.py). Clean-state audit. Real adapters: capture, winmouse, chrome, gemini.
bridge: no install at boot, no remote live start. 3.4.2 calibration is not reused.
