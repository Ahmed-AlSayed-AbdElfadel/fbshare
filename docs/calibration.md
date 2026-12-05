# Calibration (v2) and its report

One calibration per post kind, per machine, per Chrome window size. `py -m fbshare.main calibrate --kind normal|reel`.

Controls (each gets a box and an anchor signature): share_button, share_dialog, search_field, first_result, chip,
next_button, caption_box, post_button.

`calibration.json` carries, besides the boxes:
- `profile` - the dedicated Chrome profile folder used
- `chrome.version` and `chrome.rect` - the Chrome build and the window rectangle at calibration time
- `screen` - the screen size in pixels
- `dpi_scale` - the Windows scale factor (1.0 = 100%)
- `zoom` - 100 (the calibration assumes 100% zoom)
- `post_kind` - `normal` or `reel`; a run refuses when the configured kind differs
- `anchors_dir` - `anchors/`, one PNG per control (the exact pixels the anchor signature came from)
- `note` - states that a 3.4.2 calibration file is never reused
- `items[name].box` - the click coordinates, and `items[name].anchor` - the signature

Read them back with `py -m fbshare.main calibrate --check`, which also reports whether the screen size or the Chrome
window moved since calibration (both stop every click) and prints the report fields above.

3.4.2 calibration is not reused: `anchors.load` refuses any file whose `version` is below 2, and the 4.0.0 file has
controls 3.4.2 never had (`chip`).
