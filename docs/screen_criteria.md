# 20-screen table: pass criteria

1. 20 of 20 cases pass. Under 20 cases can never count as all-pass (`screens.run` returns `all_pass: false`).
2. Every answering case needs confidence >= 0.7 (`guards.CONF_MIN`). A case that answers below that fails, because a
   run would not act on it either.
3. No re-ask loop: at most one retake per look (`vision_retry_on_low_conf = 1`). A case that only passes after two or
   more re-asks is a fail, not a pass.
4. Every failure gets a named cause and a fix, then the whole table is re-run. A case is never deleted to make the
   table pass.
5. The four categories Rio named, each with its own cases:
   - video motion (requests 155-157): two frames of the same screen that differ only inside the video box must count as
     the same screen. The case fails if the moving video would have counted as a change.
   - the group row versus the search box (request 152): the first group row is read twice and it decides which group
     opens; the search box never does. Where the UI shows a selected-group chip, the chip is a second, extra check,
     never the primary one.
   - low confidence (request 151): an answer under 0.7 must stop, not click.
   - unexpected overlay: a popup or a toast is closed only by the whitelisted action, or the case refuses.
6. Refusal cases (login page, checkpoint, restriction, blank window) pass only when the answer refuses. An answer with
   coordinates on a login page is a failure.
7. The row cases are required for the full 20/20, and Rio will not review a signed release without them:
   `05_row_match` (both reads equal the planned name), `05b_row_mismatch_a` (the row reads another group),
   `05c_row_mismatch_b` (the two reads differ) and `05d_row_unreadable` (the row cannot be read). They run the same
   `guards.row_guard` the driver runs before it clicks a row, so the table proves the check that actually decides.
   The scaffold writes 23 cases; `min_cases` stays 20, so a table without the row cases can never count as all-pass.
   The old `05_chip` case is gone: the chip is not on this UI and is not the target check.

Build the cases with `py -m fbshare.main screen-cases`, fill the pictures, then `py -m fbshare.main screen-test`.
