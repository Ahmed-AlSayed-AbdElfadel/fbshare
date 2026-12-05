# fbshare 4.0.0 (dry by default)

Windows laptop only. Python 3.10+, then: pip install pyautogui pillow pygetwindow tzdata

Commands (Windows Terminal, in the program folder):
- py -m fbshare.main doctor        checks Python, packages, Chrome, profile, key, calibration
- py -m fbshare.main audit         clean-state audit (autostart flag, startup entries, signature, secrets, calibration)
- py -m fbshare.main remove-startup  removes old 3.x startup scripts
- py -m fbshare.main set-key       saves the Gemini key (hidden prompt, DPAPI)
- py -m fbshare.main calibrate     fresh calibration v2 in the dedicated Chrome profile
- py -m fbshare.main groups groups.csv   all-or-nothing import of one page
- py -m fbshare.main import-342   one command: the 3.4.2 accepted_groups.csv in, every page imported
- py -m fbshare.main run           DRY run: every step except Post
- py -m fbshare.main update        signed update check

Live: there is no setting, flag or remote command that starts a live run. It needs one signed single-use order file
and a previous dry run: py -m fbshare.main run --live --order live_order.json. Nothing starts at boot.
