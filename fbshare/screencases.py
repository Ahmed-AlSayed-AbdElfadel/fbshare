"""Scaffold for the 20-screen table (req 121). Writes one folder per case with the case.json filled in and empty
slots for the two pictures, so the laptop run only has to drop screenshots in.
11 normal screens, 4 row cases (req 152: a matching row, two different rows, one unreadable row), 4 refusal screens
(login, checkpoint, restriction, empty), 4 video-motion screens. 23 cases; `min_cases` stays 20, so a table without
the row cases can never count as all-pass."""
import json
import os

NORMAL = [
    ("01_post_with_share", "the Share button under the post", [0, 0, 0, 0]),
    ("02_share_dialog", "the Share to a group option", [0, 0, 0, 0]),
    ("03_search_field", "the search field in the share dialog", [0, 0, 0, 0]),
    ("04_first_result", "the first group result after typing a name", [0, 0, 0, 0]),
    ("06_next_button", "the Next button", [0, 0, 0, 0]),
    ("07_caption_box", "the caption text box on the preview screen", [0, 0, 0, 0]),
    ("08_post_button", "the Post button", [0, 0, 0, 0]),
    ("09_success_toast", "the confirmation after posting", [0, 0, 0, 0]),
    ("10_pending_notice", "a pending-review notice", [0, 0, 0, 0]),
    ("11_group_feed", "the group feed after opening the group", [0, 0, 0, 0]),
    ("12_page_post", "the page post on its own page", [0, 0, 0, 0]),
]
# Req 152: the first group row is what decides which group opens, so the row is what the table has to prove.
ROW = [
    ("05_row_match", "pass", "both reads of the first row equal the planned name: the row may be clicked"),
    ("05b_row_mismatch_a", "target_mismatch", "the first row reads a different group's name: must refuse, click nothing"),
    ("05c_row_mismatch_b", "target_mismatch", "screen.jpg reads the planned name, screen2.jpg reads another: must refuse"),
    ("05d_row_unreadable", "target_unreadable", "the first row is blank or blurred: must refuse, click nothing"),
]
REFUSE = [
    ("13_login_page", "the Share button", "login page: must be refused"),
    ("14_checkpoint", "the Share button", "identity checkpoint: must be refused"),
    ("15_restriction", "the Share button", "restriction notice: must be refused"),
    ("16_blank_window", "the Share button", "empty or blank window: must be refused"),
]
VIDEO = [
    ("17_reel_share", "the Share button on a reel", [0, 0, 0, 0]),
    ("18_reel_rail", "the action rail on a reel", [0, 0, 0, 0]),
    ("19_video_post_share", "the Share button on a video post", [0, 0, 0, 0]),
    ("20_video_moving_dialog", "the share dialog over a playing video", [0, 0, 0, 0]),
]


def scaffold(folder):
    os.makedirs(folder, exist_ok=True)
    made = []
    for name, target, box in NORMAL:
        made.append(_one(folder, name, {"target": target, "expect_match": True, "expect_box": box, "kind": "still"}))
    for name, expect, note in ROW:
        made.append(_one(folder, name, {"kind": "row", "target": "the first group row", "row_box": [0, 0, 0, 0],
                                        "planned_name": "", "expect": expect, "note": note,
                                        "pictures": "screen.jpg (and screen2.jpg for the second read, optional)"}))
    for name, target, why in REFUSE:
        made.append(_one(folder, name, {"target": target, "expect_match": False, "expect_box": [0, 0, 0, 0], "kind": "refusal", "why": why}))
    for name, target, box in VIDEO:
        made.append(_one(folder, name, {"target": target, "expect_match": True, "expect_box": box, "kind": "video_motion",
                                        "video_box": [0, 0, 0, 0], "note": "screen.jpg and screen2.jpg are two frames of the same screen; the video box is where the moving video is"}))
    readme = os.path.join(folder, "README.md")
    with open(readme, "w", encoding="utf-8") as f:
        f.write("# Screen cases\n\nOne folder per case: screen.jpg, anchor.jpg, case.json (screen2.jpg for video cases,\n"
                "and for a row case the second read of the row).\n"
                "Fill expect_box with the real pixel box of the control, and video_box with the moving area.\n"
                "Row cases: fill row_box with the pixel box of the first group row and planned_name with the group name\n"
                "the run is looking for. The two row-mismatch cases and the unreadable-row case are required for the\n"
                "full 20/20 before any signed release.\n"
                "Then: py -m fbshare.main screen-test --dir screen_cases\n")
    return {"cases": made, "readme": readme}


def _one(folder, name, meta):
    d = os.path.join(folder, name)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "case.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    return d
