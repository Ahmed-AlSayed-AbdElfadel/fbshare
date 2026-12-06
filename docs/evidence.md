# What proves what

Nothing here is laptop-proven yet. Every line below says what the artifact shows and what it does not.

## Package
`fbshare/` is .py only. `VERSION` is 4.0.0. `RELEASE.sig` is produced by the release signer after review; the laptop
only holds the public key.

## Tests (simulator)
`python3 tests/run_all.py` runs every test file and writes the count into docs/test_list.md; the count is not
repeated here, so it cannot go stale. They prove the decisions: dry never presses Post, a live Post needs a
signed single-use order and confidence >= 0.7, an anchor mismatch or a moved window means no click, the run starts on
the page's own post from `config.json` `post_urls` and refuses before touching a window when a page has none
(`post_url_missing:<page>`), no code path navigates to a `/groups/` URL, the group row is
read twice before it is clicked and a different or unreadable row stops the group (`target_mismatch`,
`target_unreadable`) with no click, a name read is a question answered in words and an answer that is the question
is not a read, every visible row is read and only a row that two reads both call the plan is clicked (a list where
none matches stops as `target_not_in_list`), a name two groups share is posted once, in the first planned group, with the later ones skipped as `duplicate_name`, a calibrated
chip is a second check on top of the row and never the only one, three failures stop the session, verification or a
restriction aborts, the order id cannot be replayed, the audit fails on a flag or a tampered file.
They do not prove any real screen, mouse, Chrome or Gemini behaviour.

## A dry window
A plain `py -m fbshare.main run` writes, under `logs/`:
- `run-<timestamp>.jsonl`: one line per step with wall time, run id, step, note, the group id, and x/y for every click.
  The row check line carries `want` (the planned group name) next to `read_a` and `read_b`, the two vision reads.
  A group that stops writes a `group_stop` line with the reason and the spec category, a session that aborts writes a
  `session_abort` line the same way, and an unexpected exception writes a `crash` line with the frame that raised it,
  so why a group stopped is in the log and not only in `attempts.note`. The `post_kind` line carries the kind that was
  read, or `unreadable:<why>` when the kind could not be read and the group stopped instead of sharing.
- `gemini_chat-<timestamp>.jsonl`: every vision call with the model id, elapsed seconds, target, confidence and
  decision, and on a failure `error` (the scrubbed type and message), `status` when the HTTP answer was not 200,
  `timeout`, `slow_call`, or `reply:<why>` when the reply was not the contract. The key never appears in it.

The `dry-windows` harness writes the same lines into `logs/drywindows/wNN/run.jsonl` and `gemini_chat.jsonl`, plus
`logs/drywindows/summary.md` and `.json`, the table of all windows.

Shots go to `dryrun_shots/<YYYY-MM-DD>/<HHMMSS>-<nn>-<group_id>-<tag>.jpg`, one file per shot, the group id in the
name, so every picture is attributable without the log. Three tags exist:
- `row_click`: the group row that is about to be clicked, taken just before the click. This is the picture to compare
  with the planned name; it shows the search field and the row that was actually there. It is row 1 when the plan is in
  row 1, and the `row_check` line next to it says which row it was.
- `composer`: the composer with the caption in it, taken at the end of the preview step.
- `anchor_refused`: the screen at the moment an anchor refused after its retry, with the control's name in the
  `anchor_refused` log row. It shows whether the control was dimmed or hidden when it was looked at.
- `shot`: the end-of-group screen, taken when the group's result is recorded. Its path is also stored in the
  `attempts.shot` column of `fbshare.sqlite` next to the group id, result, run id and mode.

A shot is evidence of a screen, never of a decision: a `dry_ok` is proven by its log lines plus the `row_click` and
`composer` pictures for that group id.

## Screen table (`logs/screens/screen_table.md`)
23 cases: 11 normal, 4 row cases (req 152: a matching row, two different rows, one unreadable row), 4 refusals
(login, checkpoint, restriction, blank), 4 video-motion (two frames plus the video box, so a moving video must not
count as a changed screen). A normal case passes when the expected answer came back and the point landed inside the
expected box. A row case passes when two reads of the first group row give the expected guard outcome (`pass`,
`target_mismatch`, `target_unreadable`), which is the check that decides the click. The row cases are required for the
full 20/20: `min_cases` is 20 and the table cannot be all-pass without them.

## Doctor and preflight (`py -m fbshare.main doctor`, `preflight`)
Eleven lines on Windows: python, PIL, pyautogui, pygetwindow, chrome, chrome_profile, gemini_key, vision, calibration,
live_order, plus `clipboard`. The clipboard line is a real round trip of both shapes the run pastes: an Arabic group
name and a caption over 80 characters, each written and read back through the Windows clipboard, with the owner's own
clipboard restored afterwards. The line fails when either comes back different, so a broken clipboard is caught by the
preflight instead of in the middle of a run. The `vision` line makes one real classify call through the same
construction the run uses (`HttpVision` plus the text transport), names the model id it used, and prints the last
call's error when it fails, so the preflight cannot pass on a model the run cannot use. `version` also prints
`build: review-18`, which is how an install is confirmed on the laptop.

## Audit (`py -m fbshare.main audit`)
Version file, no `autostart_live.flag`, no startup entry, no pending order, dedicated Chrome profile, calibration v2,
release signature over every installed file, no key in config, dry pinned as the default.

## Public audit: the gate before any push (`python3 docs/audit_public.py`)

No push happens without it. Whoever pushes runs it on the tree, then again on the staged index (`--staged`), and a
non-zero exit stops the push. `--list-rules` prints every rule with its exact pattern, so the search can be
reproduced by hand, line by line.

- Key material: a Google API key (`AIza` plus 35 characters), `ghp_` and `github_pat_` tokens, a PEM private-key
  block, a Telegram bot token as `id:secret`, a 64-hex string, a 43-character base64 or urlsafe-base64 seed, and both
  signing keys in raw, hex, base64 and urlsafe-base64 form whenever their key file is present (`--key-file`, or
  `update_key.pub` / `cmd_key.pub` next to the program).
- Real personal data: a Facebook group URL whose id is 8 or more digits, a bare number of 15 to 17 digits, a Telegram
  link (the real caption carries it), a `captions` value long enough to be a real caption, and a long Arabic run
  inside a data file.
- Files that never leave the laptop: `logs/` and `*.log`, `config.json`, `settings.json`, `*.sqlite` and `*.db`,
  `calibration.json` and `anchors/`, a Chrome profile, `groups.csv`, a screenshot, a private key file, a live order, a
  bridge state, a command queue, and any binary file.
- It prints the rule, the file, the line and a redacted preview, and never the value it caught, so running the audit
  cannot leak what it found. Exit 0 is clean, 1 is a hit, 2 is a check that could not run (no git, bad argument); 1 and
  2 both stop the push.
- The key import chain it protects is written out in docs/key_import.md: who runs `import-key`, what it reads, what it
  stores encrypted, what it prints, and the test that proves the printed line holds no run of the key.

The tree hash in docs/manifest.md is the SHA-256 of the sorted `"<sha256>  <path>"` lines of that table, one per row,
two spaces, each ending with a newline. Recompute it from the tree and compare:

```
python3 - <<'EOF'
import hashlib, re
rows = []
for line in open("docs/manifest.md", encoding="utf-8"):
    m = re.match(r"^\| ([^|]+) \| (\d+) \| ([0-9a-f]{64}) \|$", line.strip())
    if m:
        rows.append((m.group(1).strip(), m.group(3)))
print(hashlib.sha256("".join("%s  %s\n" % (d, r) for r, d in sorted(rows)).encode()).hexdigest())
EOF
```

`python3 docs/selfcheck.py` does the same thing and also checks every row against the real file.

## Preflight (`py -m fbshare.main preflight`)
Doctor, audit, model access, calibration presence. It clicks nothing. A failed audit blocks live, not dry.

## Readiness wording
A request counts as ready only when all 157 requests have logic evidence AND the laptop evidence exists (dry windows,
screen table, calibration report, mouse logs, Gemini chat). This copy has logic evidence for 118 of 157 and laptop evidence
for 0 of 157. It is not "150 done": no count of done requests is claimed beyond what the table shows per row.

## Still missing for full evidence
Real laptop screenshots with the Chrome window rectangle, the calibration file that goes with them, the mouse logs
above, and the proof that the 3.4.2 `share_refused` ("too far from the usual place") failure is gone.
