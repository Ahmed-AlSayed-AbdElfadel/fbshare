# Laptop sequence: a fresh empty folder, one action per line

Folder to use: `C:\Users\<your Windows user>\fbshare4` (a new folder, nothing copied from the 3.4.2 folder).
Run everything in Windows Terminal, not the old CMD, which mangles Arabic.
If any line prints `REFUSED` or `FAIL`, stop and send Main that exact line. Never add `--live` anywhere.

Three things must be true before step 10, because the calibration is drawn on one exact screen:

- Calibrate on the exact post you are going to share, opened by pasting its link into Chrome, never by navigating to it
  through the page or the feed. Paste the same link every time: the post page has to render the same way at
  calibration and at run time. Use the link Main gave you for this run.
- Chrome maximized on the laptop screen, WhatsApp and the terminal on the external screen. That is the arrangement the
  calibration is made in, and a run refuses instead of clicking if the Chrome window moves (`chrome_window_moved`).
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
    bottom-right corner of that control. Two controls may not exist on this UI: `chip` and `next_button`. For those,
    press `s` to skip. Expect `not calibrated, the run does not use them: chip, next_button`, then
    `wrote ...\calibration.json (6 controls, Chrome ..., screen WxH, post kind reel)`.
11. `py -m fbshare.main calibrate --check`
    Expect `OK` for every calibrated control, `anchors ok: 6/6`, a line naming the controls that were skipped, then one
    line with profile, window, screen, dpi, zoom, chrome version and post kind.
12. `copy config.example.json config.json`
13. `notepad config.json`
    Fill `captions` (one string per page), `post_kind` (`reel` for this run, the same kind as step 10), `update.repo`
    and `update.branch` (`clean-start`). Save and close.
14. Bring the group lists in from the 3.4.2 folder, one command, no editing:
    `py -m fbshare.main import-342`
    Expect one line per page and a total, for example
    `page mybag: 62 groups` / `page khatwa: 59 groups` / `total: 121 groups imported for 2 pages`.
    It reads `%USERPROFILE%\fbshare\accepted_groups.csv`; if the 3.4.2 folder is somewhere else, run
    `py -m fbshare.main lists` there first and then `py -m fbshare.main import-342 --from "<that folder>\accepted_groups.csv"`.
    If any row is bad it prints `REFUSED: bad_rows_in_source`, the row numbers and why, and imports nothing.
    A list you built by hand still goes in with `py -m fbshare.main groups groups.csv`.
15. `py -m fbshare.main preflight`
    Expect `preflight: ready for a dry run`. A failed audit blocks live, not dry.
16. `py -m fbshare.main run`
    Expect `DRY RUN: every step is done except Post. Nothing is published.`, then `N groups this session`, then
    `summary: {...}`, then `dry run only: nothing was posted.`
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
| `caption_missing:<page>` | that page has no caption in config.json | add one string for that page, repeat step 13 |
| `post_kind_mismatch` | the post on screen is not the configured kind | fix `post_kind`, or recalibrate with the right `--kind` |
| `three_failures`, `verification_or_restriction`, `session_expired` | the session stopped itself | stop, send Main the summary line |
