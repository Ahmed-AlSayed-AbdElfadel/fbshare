"""Scaffold for the 20-screen table (req 121). Writes one folder per case with the case.json filled in and empty
slots for the two pictures, so the laptop run only has to drop screenshots in.
12 normal screens, 4 refusal screens (login, checkpoint, restriction, empty), 4 video-motion screens."""
import json
import os

NORMAL = [
    ("01_post_with_share", "the Share button under the post", [0, 0, 0, 0]),
    ("02_share_dialog", "the Share to a group option", [0, 0, 0, 0]),
    ("03_search_field", "the search field in the share dialog", [0, 0, 0, 0]),
    ("04_first_result", "the first group result after typing a name", [0, 0, 0, 0]),
    ("05_chip", "the selected group chip", [0, 0, 0, 0]),
    ("06_next_button", "the Next button", [0, 0, 0, 0]),
    ("07_caption_box", "the caption text box on the preview screen", [0, 0, 0, 0]),
    ("08_post_button", "the Post button", [0, 0, 0, 0]),
    ("09_success_toast", "the confirmation after posting", [0, 0, 0, 0]),
    ("10_pending_notice", "a pending-review notice", [0, 0, 0, 0]),
    ("11_group_feed", "the group feed after opening the group", [0, 0, 0, 0]),
    ("12_page_post", "the page post on its own page", [0, 0, 0, 0]),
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
    for name, target, why in REFUSE:
        made.append(_one(folder, name, {"target": target, "expect_match": False, "expect_box": [0, 0, 0, 0], "kind": "refusal", "why": why}))
    for name, target, box in VIDEO:
        made.append(_one(folder, name, {"target": target, "expect_match": True, "expect_box": box, "kind": "video_motion",
                                        "video_box": [0, 0, 0, 0], "note": "screen.jpg and screen2.jpg are two frames of the same screen; the video box is where the moving video is"}))
    readme = os.path.join(folder, "README.md")
    with open(readme, "w", encoding="utf-8") as f:
        f.write("# Screen cases\n\nOne folder per case: screen.jpg, anchor.jpg, case.json (screen2.jpg for video cases).\n"
                "Fill expect_box with the real pixel box of the control, and video_box with the moving area.\n"
                "Then: py -m fbshare.main screen-test --dir screen_cases\n")
    return {"cases": made, "readme": readme}


def _one(folder, name, meta):
    d = os.path.join(folder, name)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "case.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    return d
