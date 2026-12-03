"""Run timelapse (v3.3.0): stitch a run's decision shots into an animated GIF, Pillow only.
No new dependencies - real screen video needs mss/imageio, which the install does not have."""
import json
import os
import time


def _shot_epoch(name):
    """{yyyy}-{mm}-{dd}-{epoch}-{tag}.jpg -> the epoch (index 3: the day itself contains dashes)."""
    try:
        return int(name.split("-")[3])
    except (IndexError, ValueError):
        return 0


def collect_run_shots(log_dir, now=None):
    """Shots of the newest run on the newest day: everything saved after the last day_plan event.
    Fallback when the log is missing: all shots of the newest day."""
    sd = os.path.join(log_dir, "shots")
    try:
        names = sorted(f for f in os.listdir(sd) if f.endswith(".jpg"))
    except OSError:
        return []
    if not names:
        return []
    day = names[-1][:10]
    after = 0.0
    try:
        with open(os.path.join(log_dir, f"log-{day}.jsonl"), encoding="utf-8") as f:
            for line in f:
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if ev.get("event") == "day_plan":
                    after = max(after, float(ev.get("ts") or 0))
    except OSError:
        pass
    sel = [f for f in names if f[:10] == day and _shot_epoch(f) >= after]
    return [os.path.join(sd, f) for f in sel]


def make_gif(shots, out_path, max_frames=300, width=640, frame_ms=400):
    """Write the animated GIF; returns out_path. Evenly samples down to max_frames for long runs."""
    from PIL import Image
    if not shots:
        raise ValueError("no shots to stitch")
    if len(shots) > max_frames:
        step = len(shots) / float(max_frames)
        shots = [shots[int(i * step)] for i in range(max_frames)]
    frames = []
    for p in shots:
        im = Image.open(p).convert("RGB")
        im.thumbnail((width, 100000))
        frames.append(im)
    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=frame_ms, loop=0)
    return out_path
