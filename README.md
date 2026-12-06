# fbshare 4.0.0 (dry by default)

Windows laptop only. Python 3.10+, then: pip install pyautogui pillow pygetwindow tzdata
config.json needs, per page: a caption (`captions`), the post kind (`post_kind`: `normal` or `reel`) and the link of
the post to share (`post_urls`). The run opens that post; a page without it is refused before anything starts.
`post_urls` accepts two forms only: a reel as `https://www.facebook.com/reel/<reel id>`, a normal post as
`https://www.facebook.com/<page>/posts/<post id>`. A `share/r/<code>` link is not accepted (it is the share copy, not
the post's address); open it in Chrome once and copy the address it lands on.

Commands (Windows Terminal, in the program folder):
- py -m fbshare.main doctor        checks Python, packages, Chrome, profile, key, the vision path, calibration
- py -m fbshare.main audit         clean-state audit (autostart flag, startup entries, signature, secrets, calibration)
- py -m fbshare.main remove-startup  removes old 3.x startup scripts
- py -m fbshare.main set-key       saves the Gemini key (hidden prompt, DPAPI)
- py -m fbshare.main calibrate     fresh calibration v2 in the dedicated Chrome profile
- py -m fbshare.main calibrate --add second_result   add one optional box to the calibration you already have
- py -m fbshare.main calibrate --set-kind reel --drawn-on reel   relabel the post kind, change nothing else
- py -m fbshare.main groups groups.csv   all-or-nothing import of one page
- py -m fbshare.main import-342   one command: the 3.4.2 accepted_groups.csv in, every page imported
- py -m fbshare.main run           DRY run: every step except Post
- py -m fbshare.main update        signed update check

Live: there is no setting, flag or remote command that starts a live run. It needs one signed single-use order file
and a previous dry run: py -m fbshare.main run --live --order live_order.json. Nothing starts at boot.
