"""The 20-screen table (req 121, Rio's evidence bar). Each case is one folder:

  cases/<id>/screen.jpg      the screenshot Gemini sees
  cases/<id>/anchor.jpg      the reference picture of the control
  cases/<id>/case.json       {"target": "Share button", "expect_match": true, "expect_box": [x1,y1,x2,y2]}

`kind: "row"` cases are the req 152 row check: two reads of one group row, then the same `guards.row_guard`
the driver runs before it clicks. They carry `row_box`, `planned_name` and `expect` ("pass", "target_mismatch" or
"target_unreadable"); the second read comes from screen2.jpg when it exists, otherwise from the same screenshot.
`expect_match: false` cases are the ones that must be refused: a login page, a checkpoint, a video-only screen.
A case passes only when the answer is the expected one and the point lands inside expect_box.
The table is written as JSON and Markdown, and it is laptop evidence only when it runs on the laptop."""
import json
import os

from . import guards
from .vision import VisionStop, run_screen_test

# Copy 19: one definition, used by the driver and by this table, so a question cannot say "the FIRST row" while the
# driver is reading the third one. A question, not a target: the answer is a name, never a box and never a match flag.
ROW_QUESTION = ("Read the group name in this row of the group list. Answer with that name only, exactly as written, "
                "and nothing else. Do not read the search field.")
CHIP_QUESTION = ("Read the group name on the selected chip above the search field. Answer with that name only, "
                 "exactly as written, and nothing else.")


def load_cases(folder):
    cases = []
    for name in sorted(os.listdir(folder)):
        d = os.path.join(folder, name)
        if not os.path.isdir(d):
            continue
        meta_p = os.path.join(d, "case.json")
        if not os.path.exists(meta_p):
            continue
        meta = json.load(open(meta_p, encoding="utf-8"))
        screen_p = os.path.join(d, "screen.jpg")
        anchor_p = os.path.join(d, "anchor.jpg")
        if not (os.path.exists(screen_p) and os.path.exists(anchor_p)):
            continue
        cases.append({"id": name, "screen_path": screen_p, "anchor_path": anchor_p,
                      "screen2_path": os.path.join(d, "screen2.jpg") if os.path.exists(os.path.join(d, "screen2.jpg")) else "",
                      "target": meta.get("target", ""), "expect_match": bool(meta.get("expect_match")),
                      "expect_box": list(meta.get("expect_box") or [0, 0, 0, 0]),
                      "video_box": list(meta.get("video_box") or []), "kind": meta.get("kind", "still"),
                      "row_box": list(meta.get("row_box") or []), "planned_name": meta.get("planned_name") or "",
                      "expect": meta.get("expect") or "pass"})
    return cases


def run(folder, ask, min_cases=20, ask_text=None):
    """ask(snapshot, anchor, target) -> dict from vision.Vision.ask. `ask_text(snapshot, question) -> str` is the text
    transport (`vision.Vision.classify`); copy 19: a row case is a name read, so it goes through the same question the
    driver asks, on the same transport, instead of the control protocol with the question as the target."""
    cases = load_cases(folder)
    out = []
    for c in cases:
        if c.get("kind") == "row":
            out.append(_row_case(c, ask, ask_text))
            continue
        from PIL import Image
        snap, anc = Image.open(c["screen_path"]), Image.open(c["anchor_path"])
        try:
            d = ask(snap, anc, c["target"])
            got, pt = True, (d["x"], d["y"])
        except VisionStop as e:
            got, pt = False, None
            c["why"] = getattr(e, "why", "")
        if c.get("video_box") and c.get("screen2_path"):
            from PIL import Image as _I
            from . import imagelogic
            two = _I.open(c["screen2_path"])
            whole = (0, 0, snap.size[0], snap.size[1])
            stable = imagelogic.stable_pair(snap, two, whole, [tuple(c["video_box"])])
            out_stable = imagelogic.stable_pair(snap, two, whole, [])
            c["video_ignored"] = bool(stable)
            c["video_mattered_without_mask"] = not out_stable
        box = c["expect_box"]
        inside = bool(pt) and box[0] <= pt[0] <= box[2] and box[1] <= pt[1] <= box[3]
        ok = (got == c["expect_match"]) and (inside if c["expect_match"] else True)
        if c.get("video_box") and c.get("screen2_path") and not c.get("video_ignored"):
            ok = False
            c["why"] = "video_motion_counted_as_change"
        out.append({"id": c["id"], "target": c["target"], "expected": c["expect_match"], "actual": got,
                    "point": list(pt) if pt else None, "pass": ok, "why": c.get("why", ""),
                    "kind": c.get("kind", "still"), "video_ignored": c.get("video_ignored")})
    rec = {"folder": folder, "n": len(out), "passed": sum(1 for r in out if r["pass"]),
           "all_pass": all(r["pass"] for r in out) and len(out) >= int(min_cases), "min_cases": int(min_cases), "rows": out}
    return rec


def _row_case(c, ask, ask_text=None):
    """Req 152 row case: read the first row twice, then run the guard the driver runs. Passes only when the guard's
    outcome is the expected one. An unfilled row_box is a fail, never a silent pass."""
    from PIL import Image
    rec = {"id": c["id"], "target": c["target"], "expected": c["expect"], "actual": "", "point": None,
           "pass": False, "why": "", "kind": "row", "video_ignored": None}
    box = list(c.get("row_box") or [])
    if len(box) != 4 or box[2] - box[0] < 8 or box[3] - box[1] < 8:
        rec["why"] = "row_box_not_filled"
        return rec
    try:
        first = Image.open(c["screen_path"]).crop(tuple(box))
        second = Image.open(c["screen2_path"]).crop(tuple(box)) if c.get("screen2_path") else first
        if ask_text is not None:
            a = ask_text(first, ROW_QUESTION) or ""
            b = ask_text(second, ROW_QUESTION) or ""
        else:
            a = (ask(first, first, ROW_QUESTION) or {}).get("element") or ""
            b = (ask(second, second, ROW_QUESTION) or {}).get("element") or ""
    except VisionStop as e:
        rec.update(actual="vision_refused", why=getattr(e, "why", ""))
        return rec
    try:
        guards.row_guard(a, b, c.get("planned_name") or "")
        got = "pass"
    except guards.Refuse as e:
        got = e.why
    rec["actual"] = got
    rec["pass"] = got == rec["expected"]
    if not rec["pass"]:
        rec["why"] = "expected %s, got %s" % (rec["expected"], got)
    return rec


def write(rec, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    jp = os.path.join(out_dir, "screen_table.json")
    with open(jp, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    lines = ["# Screen table", "", "cases %d, passed %d, all pass: %s" % (rec["n"], rec["passed"], rec["all_pass"]),
             "", "| case | target | expected | actual | point | pass | why |", "|---|---|---|---|---|---|---|"]
    for r in rec["rows"]:
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (r["id"], r["target"], r["expected"], r["actual"],
                                                                r["point"] or "-", "yes" if r["pass"] else "no", r["why"] or ""))
    mp = os.path.join(out_dir, "screen_table.md")
    with open(mp, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return {"json": jp, "md": mp}
