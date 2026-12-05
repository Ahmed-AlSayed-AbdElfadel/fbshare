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

Read them back with `py -m fbshare.main calibrate --check`, which also reports whether the screen size or the Chrome
window moved since calibration (both stop every click) and prints the report fields above.

3.4.2 calibration is not reused: `anchors.load` refuses any file whose `version` is below 2. The 4.0.0 file also
carries the screen and the Chrome window rectangle, which a 3.4.2 file never had.
