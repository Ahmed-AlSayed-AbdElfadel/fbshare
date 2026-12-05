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
   - chip versus search box (request 152): the selected chip decides, the search box never does.
   - low confidence (request 151): an answer under 0.7 must stop, not click.
   - unexpected overlay: a popup or a toast is closed only by the whitelisted action, or the case refuses.
6. Refusal cases (login page, checkpoint, restriction, blank window) pass only when the answer refuses. An answer with
   coordinates on a login page is a failure.

Build the cases with `py -m fbshare.main screen-cases`, fill the pictures, then `py -m fbshare.main screen-test`.
