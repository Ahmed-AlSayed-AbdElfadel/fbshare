# Laptop sequence: a fresh empty folder, one action per line

Folder to use: `C:\Users\<your Windows user>\fbshare4` (a new folder, nothing copied from the 3.4.2 folder).
Run everything in Windows Terminal, not the old CMD, which mangles Arabic.
If any line prints `REFUSED` or `FAIL`, stop and send Main that exact line. Never add `--live` anywhere.

Three things must be true before step 10, because the calibration is drawn on one exact screen:

- Calibrate on the exact post you are going to share, opened by pasting its link into Chrome, never by navigating to it
  through the page or the feed. Paste the same link every time: the post page has to render the same way at
  calibration and at run time. Use the link Main gave you for this run.
- That same link goes into `config.json` as `post_urls` in step 13. The run opens it for every group, and it refuses
  before touching any window when a page has no usable post link.
- Chrome maximized on the laptop screen, WhatsApp and the terminal on the external screen. That is the arrangement the
  calibration is made in, and a run refuses instead of clicking if the Chrome window moves (`chrome_window_moved`).
- Chrome stays signed in to the account that can share, and nothing else has to be open: the run presses Escape, opens
  its own tab and types the post link into that tab's address bar, so a dialog or a half-typed search box left open in
  another tab cannot swallow the link. If the address bar still does not take the focus, the group stops with
  `REFUSED: address_bar_not_focused:<window class>` and no URL is typed anywhere.
- The external monitor stays plugged in at the same resolution and scale. The recorded screen size is the whole virtual
  desktop (all monitors), so unplugging it or changing its resolution or scaling makes the run refuse with
  `screen_size_changed` until you recalibrate.

1. Open Windows Terminal.
2. `mkdir "%USERPROFILE%\fbshare4"`
3. `cd /d "%USERPROFILE%\fbshare4"`
4. `py -m pip install --upgrade pyautogui pillow pygetwindow tzdata`
   Expect `Successfully installed ...` or `Requirement already satisfied`.
5. Put the release files in this folder: `fbshare\`, `tests\`, `docs\`, `VERSION`, `README.md`,
   `config.example.json`, `.gitignore`, `fbshare_update_to_4.cmd`. `dir` must show them.
6. `py -m fbshare.main version`
   Expect `fbshare 4.0.0`.
7. `py -m fbshare.main import-key`
   Expect `key imported from .fbshare_gemini.key (keyfile, N characters). ...`
   If it says `REFUSED: source_not_found`, this Windows user has no saved key: run `py -m fbshare.main set-key`,
   paste the key once at the hidden prompt, then continue with step 8.
8. `py -m fbshare.main models-check`
   Expect two `OK` lines with the model ids and `primary model usable: yes`.
9. `py -m fbshare.main login`
   Chrome opens with the fbshare profile. Log in to Facebook by hand, open the page, come back to the terminal and
   press Enter. Expect `login ok: owner_confirmed`.
10. `py -m fbshare.main calibrate --kind <the kind of the post you are sharing>`
    The kind is chosen per post, before you calibrate, and it has to match `post_kind` in step 13. This run shares a
    reel, so the line is `py -m fbshare.main calibrate --kind reel`.
    Every control prints one Arabic line saying what to point at, then asks for the top-left corner and then the
    bottom-right corner of that control. Three controls are optional. `chip` and `next_button` may not exist on this
    UI; for those, press `s`. `second_result` is the SECOND group row in the search list: draw a box on it, and the
    run can then read rows 1 to 3 and click whichever row is the planned group, which a long Arabic name needs. Skip
    it with `s` and only the first row is read, as before. Expect
    `not calibrated, the run does not use them: chip, next_button`, then
    `wrote ...\calibration.json (7 controls, Chrome ..., screen WxH, post kind reel)`.
    If you already have a calibration and only want to add the row pitch box, do not redraw the other six:
    `py -m fbshare.main calibrate --add second_result`. It loads the file you have, checks the screen and Chrome window
    are still the ones it was made on, asks for that one box, and prints
    `second_result box saved, the other 6 controls are untouched` plus `previous file kept as ...calibration.json.bak`.
    It refuses with `REFUSED: screen_size_changed` or `chrome_window_moved` if the window moved, and with
    `REFUSED: second_result_not_below_first_result` if the box was drawn on the first row. A refusal changes nothing.
10b. If the calibration's kind is wrong (the walk ran without `--kind`, so the file says `normal` while the post is a
    reel), relabel it instead of redrawing seven boxes:
    `py -m fbshare.main calibrate --set-kind reel --drawn-on reel`
    Expect `post kind: normal -> reel`, `the note records the assertion: the boxes were drawn on a reel post`, and
    `previous file kept as ...calibration.json.bak`. It refuses with `REFUSED: drawn_on_required` if you leave out
    `--drawn-on`, and with `REFUSED: drawn_on_mismatch:...` if the two disagree. It changes nothing else: the boxes,
    the anchors and the screenshots are the ones you drew. This is not proof on its own, so it is followed by 11, 15
    and 16 in that order, and the check must show `post kind reel`.
11. `py -m fbshare.main calibrate --check`
    Geometry first: `geometry: ok (WxH)`, or it stops with `geometry: screen_size_changed` / `chrome_window_moved` and
    does not check the controls at all. Then one control at a time: it prints `check: <control>` with an Arabic line
    saying which screen that control lives on, you open that screen, press Enter, and it reads that screen. `OK` means
    the anchor matched on its own screen, `MISMATCH` means it did not, `NOT_ON_SCREEN` means you pressed `s` because
    that screen never opened. Expect a line
    `checked on their own screens: N OK, 0 OK-empty, 0 MISMATCH, 0 UNSTABLE, M NOT_ON_SCREEN`, then the
    report line with profile, window, screen, dpi, zoom, chrome version and post kind, then `check passed`. The controls
    sit on three different screens, so this walks them the same way the calibration does. One line reads
    `OK-empty second_result (no second row on screen ...)` is a pass, not a failure, and it is counted as `OK-empty` in
    the summary line: that box only measures the row pitch, so a search that returned one result is fine.
    `OK first_result (row shape; the name is read at run time)`: the group row shows whichever group is in it, so the
    check only refuses an empty box, not its pixels or its richness, so the same line comes back for any name you type,
    a short one and a long one alike. Each control is also grabbed twice 1.2 s apart: `UNSTABLE <control>` means that
    box moved between the two grabs (it sits on a video or an animating area), and the check fails until you point it
    at the control only. A box like that passes a single grab and then stops every group, which is exactly what
    happened on the first dry run. Typing a second
    group name and running the check again gives the same line, which is worth doing once.
12. `copy config.example.json config.json`
13. `notepad config.json`
    Fill `captions` (one string per page), `post_kind` (`reel` for this run, the same kind as step 10), `post_urls`,
    `update.repo` and `update.branch` (`clean-start`). Save and close.
    `post_urls` is one post link per page, and it has exactly two accepted forms:
    - a reel: `https://www.facebook.com/reel/<reel id>`
    - a normal post: `https://www.facebook.com/<page>/posts/<post id>`
    A `share/r/<code>` link is NOT the configured value: it is the share copy of the post, not the post's own address.
    If the link you have is a `share/r` one, paste it into Chrome once and copy the address Chrome lands on; that
    address is what goes in. A `/groups/` link is refused, and so is any other shape (`/videos/`, a profile, a bare
    host).
14. Bring the group lists in from the 3.4.2 folder, one command, no editing:
    `py -m fbshare.main import-342`
    Expect one line per page and a total, for example
    `page mybag: 62 groups` / `page khatwa: 59 groups` / `total: 121 groups imported for 2 pages`.
    It reads `%USERPROFILE%\fbshare\accepted_groups.csv`; if the 3.4.2 folder is somewhere else, run
    `py -m fbshare.main lists` there first and then `py -m fbshare.main import-342 --from "<that folder>\accepted_groups.csv"`.
    If any row is bad it prints `REFUSED: bad_rows_in_source`, the row numbers and why, and imports nothing.
    A list you built by hand still goes in with `py -m fbshare.main groups groups.csv`.
15. `py -m fbshare.main preflight`
    Expect `preflight: ready for a dry run`. A failed audit blocks live, not dry. The doctor block must show
    `OK vision` with the model id it used: that line is one real classify call through the same path the run uses, so
    a model name the run cannot use fails here instead of in the middle of a run.
16. `py -m fbshare.main run`
    Expect `DRY RUN: every step is done except Post. Nothing is published.`, then `N groups this session`, then
    `summary: {...}`, then `dry run only: nothing was posted.`
    In `logs\run-<timestamp>.jsonl`, each group now shows `row_pitch` (the row pitch and where it came from),
    `rows` (how many rows were read), one `row_check` per row read twice, and `row_click` for the row that was
    clicked. A row read that came back as the question itself shows as `read_unusable`, and a group whose list holds
    none of the planned name stops as `target_not_in_list` with nothing clicked.
    Two lines say whether the search itself worked: `search_typed` carries the name that was typed, and
    `search_rows changed=true` means the list under it actually changed. `search_rows changed=false` means Facebook
    never acted on the typing, so `target_not_in_list` on that group is about a list that was never filtered, not about
    a missing group. `anchor_score` appears when the Share button did not match: `diff` is how many of the 256 cells
    moved, and `how=glyph` means the button was found by its bright glyph because the video behind it had changed.
17. Open `dryrun_shots\<today>\` and look at the screenshots: every click must have landed on the right control.
18. `py -m fbshare.main dry-windows --count 10 --groups 3`
    Expect a JSON line starting `{"count": 10, "planned": 10, "stopped_early": null, ...}` and a table at
    `logs\drywindows\summary.md`. If `stopped_early` names a reason, stop and send Main that line.

## What to do when a step refuses

| line | meaning | action |
|---|---|---|
| `REFUSED: source_not_found` | no 3.4.2 key file for this Windows user | run `set-key` once, then step 8 |
| `REFUSED: the vision model does not answer with this key` | wrong key or model id not available | stop, send Main the two model lines |
| `REFUSED: calibration_missing` or `calibration_old` | no v2 calibration | run step 10 |
| `geometry: screen_size_changed` or `chrome_window_moved` | the window moved since calibration | maximize Chrome, do not move it, repeat step 11 |
| `FAIL ...` in `audit` | a startup entry, a flag, or a missing calibration | send Main the FAIL line |
| `no groups to work on` | groups not imported | run step 14 |
| `REFUSED: second_result_not_below_first_result` / `..._pitch_out_of_range` / `..._not_aligned_with_first_result` | the added box is not the row under the first row | draw a box on the SECOND group row in the list, in the same column as the first |
| `REFUSED: drawn_on_required` | `--set-kind` was called without saying which kind the boxes were drawn on | add `--drawn-on <the kind you calibrated on>` |
| `REFUSED: drawn_on_mismatch:normal!=reel` | the kind you asked for differs from the kind you said the boxes were drawn on | relabel only when the boxes really were drawn on that kind, otherwise run the walk again with `--kind` |
| `REFUSED: one_at_a_time` | two of `--check`, `--add`, `--set-kind` in one command | run them one at a time |
| `REFUSED: address_bar_not_focused:<class>` | Chrome's page holds the keyboard focus instead of its address bar, so the post link would be typed into the page | click once on Chrome's address bar, close any Facebook dialog, repeat the run. Send Main the class name if it repeats |
| `search_rows changed=false` in the log | the typed group name never reached the search field, or Facebook never acted on it | send Main the log line; the group stopped without clicking anything |
| `caption_missing:<page>` | that page has no caption in config.json | add one string for that page, repeat step 13 |
| `post_kind_mismatch` | the post on screen is not the configured kind | fix `post_kind`, or recalibrate with the right `--kind` |
| `three_failures`, `verification_or_restriction`, `session_expired` | the session stopped itself | stop, send Main the summary line |
