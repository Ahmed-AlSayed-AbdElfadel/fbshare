# What proves what

Nothing here is laptop-proven yet. Every line below says what the artifact shows and what it does not.

## Package
`fbshare/` is .py only. `VERSION` is 4.0.0. `RELEASE.sig` is produced by the release signer after review; the laptop
only holds the public key.

## Tests (135, simulator)
`python3 tests/test_<name>.py` for each file. They prove the decisions: dry never presses Post, a live Post needs a
signed single-use order and confidence >= 0.7, an anchor mismatch or a moved window means no click, the chip guard
refuses a wrong chip, three failures stop the session, verification or a restriction aborts, the order id cannot be
replayed, the audit fails on a flag or a tampered file.
They do not prove any real screen, mouse, Chrome or Gemini behaviour.

## A dry window (`logs/drywindows/wNN/`)
- `run.jsonl`: one line per step with wall time, step, note, and x/y for every click.
- `gemini_chat.jsonl`: every vision call with model, elapsed seconds, confidence, match and decision.
- shots: `dryrun_shots/<date>/` holds a screenshot after each step.
- `logs/drywindows/summary.md` and `.json`: the table of all windows.

## Screen table (`logs/screens/screen_table.md`)
20 cases: 12 normal, 4 refusals (login, checkpoint, restriction, blank), 4 video-motion (two frames plus the video
box, so a moving video must not count as a changed screen). A pass means the expected answer came back and the point
landed inside the expected box.

## Audit (`py -m fbshare.main audit`)
Version file, no `autostart_live.flag`, no startup entry, no pending order, dedicated Chrome profile, calibration v2,
release signature over every installed file, no key in config, dry pinned as the default.

## Preflight (`py -m fbshare.main preflight`)
Doctor, audit, model access, calibration presence. It clicks nothing. A failed audit blocks live, not dry.

## Readiness wording
A request counts as ready only when all 157 requests have logic evidence AND the laptop evidence exists (dry windows,
screen table, calibration report, mouse logs, Gemini chat). Copy 6 has logic evidence for 118 of 157 and laptop evidence
for 0 of 157. It is not "150 done": no count of done requests is claimed beyond what the table shows per row.

## Still missing for full evidence
Real laptop screenshots with the Chrome window rectangle, the calibration file that goes with them, the mouse logs
above, and the proof that the 3.4.2 `share_refused` ("too far from the usual place") failure is gone.
