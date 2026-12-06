# Calibration (v2) and its report

One calibration per post kind, per machine, per Chrome window size. `py -m fbshare.main calibrate --kind normal|reel`.

The kind is chosen per post, before calibrating: `--kind reel` for a reel, `--kind normal` for a photo post, and
`post_kind` in `config.json` must name the same kind for that page. Calibrate on the exact post you will share,
opened by pasting its link, so the page renders the same way at calibration and at run time.

Controls (each gets a box and an anchor signature): share_button, share_dialog, search_field, first_result,
caption_box, post_button. Each one prints a short Arabic line saying what to point at, with the English control name on
the same line. Two more are optional and only make sense on a UI that has them: `chip` (a selected-group
pill inside the share dialog) and `next_button` (a Next step before the composer). Skip either with `s`; the run then
logs `chip not_calibrated` / `next_button not_calibrated` once and works from the group row, which is read twice
before it is clicked. A calibrated chip is an extra guard, never the only one.

`calibration.json` carries, besides the boxes:
- `profile` - the dedicated Chrome profile folder used
- `chrome.version` and `chrome.rect` - the Chrome build and the window rectangle at calibration time
- `screen` - the screen size in pixels: the whole virtual desktop, all monitors. Unplugging the external monitor or
  changing its resolution or scale changes it, and the run refuses with `screen_size_changed` until you recalibrate
- `dpi_scale` - the Windows scale factor (1.0 = 100%)
- `zoom` - 100 (the calibration assumes 100% zoom)
- `post_kind` - `normal` or `reel`; a run refuses when the configured kind differs
- `anchors_dir` - `anchors/`, one PNG per control (the exact pixels the anchor signature came from)
- `note` - states that a 3.4.2 calibration file is never reused
- `items[name].box` - the click coordinates, and `items[name].anchor` - the signature

Read them back with `py -m fbshare.main calibrate --check`. It checks geometry first (screen size and Chrome window
rectangle: both stop every click) and only then the controls, one at a time, each on the screen it lives on: the anchor
check compares the stored signature at the calibrated coordinates and does not search, so all six controls can never be
verified against one screenshot. Open each screen as the check prompts; a control reports `OK` when it matches on its
own screen, `MISMATCH` when it does not, and `NOT_ON_SCREEN` when that screen was never opened. The first group row is
the exception: it shows whichever group is in it, so it is reported as `OK first_result (row shape; the name is read at
run time)` when the box holds a rendered row, and `MISMATCH first_result row_not_rendered...` when the box is empty (it refuses only an empty or solid-filled box, never a short name). That
answer does not depend on the search term, so you can run the check again with another group name and get the same line.
Each control is also grabbed twice, 1.2 s apart, and compared with itself: a box that moved between the two grabs
prints `UNSTABLE <control>` and the check fails, because a box sitting on a playing video or an animating area can
never be an anchor. Point that box at the control only and run the check again. It passes when geometry
is fine, at least one control was checked, and none mismatched. The post link you calibrate on is the same one the run
opens: `post_urls` in `config.json`. Two forms are accepted there, a reel as
`https://www.facebook.com/reel/<reel id>` and a normal post as `https://www.facebook.com/<page>/posts/<post id>`; a
`share/r/<code>` link is refused, because it is the share copy of the post rather than the post's own address.

3.4.2 calibration is not reused: `anchors.load` refuses any file whose `version` is below 2. The 4.0.0 file also
carries the screen and the Chrome window rectangle, which a 3.4.2 file never had.
