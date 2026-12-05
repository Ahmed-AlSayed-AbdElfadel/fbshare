"""The 20-screen table (req 121, Rio's evidence bar). Each case is one folder:

  cases/<id>/screen.jpg      the screenshot Gemini sees
  cases/<id>/anchor.jpg      the reference picture of the control
  cases/<id>/case.json       {"target": "Share button", "expect_match": true, "expect_box": [x1,y1,x2,y2]}

`expect_match: false` cases are the ones that must be refused: a login page, a checkpoint, a video-only screen.
A case passes only when the answer is the expected one and the point lands inside expect_box.
The table is written as JSON and Markdown, and it is laptop evidence only when it runs on the laptop."""
import json
import os

from .vision import VisionStop, run_screen_test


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
                      "video_box": list(meta.get("video_box") or []), "kind": meta.get("kind", "still")})
    return cases


def run(folder, ask, min_cases=20):
    """ask(snapshot, anchor, target) -> dict from vision.Vision.ask. Returns the table record."""
    cases = load_cases(folder)
    out = []
    for c in cases:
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
