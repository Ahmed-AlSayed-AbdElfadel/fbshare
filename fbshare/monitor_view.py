"""Live read-only monitor window (v3.3.0): tails today's jsonl and the decision shots.
Reads files only - no input capture, no clicks, nothing that can touch the run.
tkinter is imported lazily inside run_window() so the parsers stay testable anywhere."""
import json
import os
import time
from datetime import datetime


def today_log(log_dir, now=None):
    day = datetime.fromtimestamp(now if now is not None else time.time()).strftime("%Y-%m-%d")
    return os.path.join(log_dir, f"log-{day}.jsonl")


def tail_events(log_dir, state=None, now=None):
    """Read the new complete lines of today's jsonl. state carries {"path", "offset"} between calls.
    Returns (events, state). Rotation-safe (a new day restarts), truncation-safe, and a partial
    last line waits for its newline instead of parsing garbage."""
    state = dict(state or {})
    path = today_log(log_dir, now)
    if state.get("path") != path:
        state = {"path": path, "offset": 0}
    events = []
    try:
        if os.path.getsize(path) < state["offset"]:
            state["offset"] = 0                         # the file was recreated
        with open(path, "rb") as f:
            f.seek(state["offset"])
            data = f.read()
    except OSError:
        return events, state
    cut = data.rfind(b"\n")
    if cut < 0:
        return events, state                            # only a half-written line so far
    state["offset"] += cut + 1
    for ln in data[:cut].decode("utf-8", "replace").split("\n"):
        ln = ln.strip()
        if ln:
            try:
                events.append(json.loads(ln))
            except ValueError:
                pass
    return events, state


def latest_shot(log_dir):
    """Newest decision screenshot. Names start with the day and the epoch, so lexical order is chronological."""
    sd = os.path.join(log_dir, "shots")
    try:
        names = [f for f in os.listdir(sd) if f.endswith(".jpg")]
    except OSError:
        return None
    return os.path.join(sd, max(names)) if names else None


def status_ar(ev):
    """One Arabic status line for the newest meaningful event."""
    e = ev.get("event")
    if e == "stop":
        return "البرنامج وقف: %s" % (ev.get("reason") or "")
    if e == "pause":
        return "مستنيك في وقفة - بص على التيرمنال"
    if e == "bootstrap":
        return "بيجهز ويفتح كروم..."
    if e == "navigate":
        return "فاتح لينك البوست..."
    if e == "chrome_not_active":
        exe = (ev.get("foreground") or "?").split("#")[0].lower()
        app = {"whatsapp.root.exe": "واتساب", "whatsapp.exe": "واتساب"}.get(exe, exe.replace(".exe", ""))
        return "كروم مش قدام (اللي قدام: %s)" % app
    if e == "chrome_not_primary":
        return "كروم على الشاشة التانية - مستنيك تحركه"
    if e == "share":
        return "جروب %s: %s" % (ev.get("group") or "", ev.get("status") or "")
    if e == "auto_dismiss":
        return "بيقفل نافذة منبثقة لوحده..."
    if e == "vision":
        return "بيبص على الشاشة ويفكر..."
    if e == "focus":
        return "بيجيب كروم قدام..."
    if e == "day_plan":
        return "خطة النهاردة اتجهزت، الشغل بيبدأ..."
    return e or ""


def run_window(log_dir, poll_ms=1000):
    """The always-on-top monitor window. Park it on the second screen; it only reads files."""
    import tkinter as tk
    from PIL import Image, ImageTk

    root = tk.Tk()
    root.title("fbshare - متابعة الشغل")
    root.attributes("-topmost", True)
    root.configure(bg="#111")

    banner = tk.Label(root, text="⏸ وقفة! البرنامج مستنيك - بص على التيرمنال", fg="white",
                      bg="#c00", font=("Segoe UI", 14, "bold"), wraplength=460, justify="center", pady=6)
    status = tk.Label(root, text="بيدور على شغل... شغّل البرنامج من التيرمنال التاني", fg="#7ff",
                      bg="#111", font=("Segoe UI", 12, "bold"), wraplength=460, justify="center")
    status.pack(fill="x", padx=8, pady=(8, 2))
    img_label = tk.Label(root, bg="#111")
    img_label.pack(padx=8, pady=4)
    prompt = tk.Message(root, text="", fg="#ccc", bg="#111", width=460, font=("Segoe UI", 9))
    prompt.pack(fill="x", padx=8)
    answer = tk.Message(root, text="", fg="#9d9", bg="#111", width=460, font=("Consolas", 9))
    answer.pack(fill="x", padx=8, pady=(0, 8))

    state = {"path": None, "offset": 0}
    seen = {"shot": None, "img": None}

    def tick():
        events, _ = tail_events(log_dir, state)
        for ev in events:
            if ev.get("event") == "pause":
                banner.pack(fill="x", before=status)   # a pause must be impossible to miss
            elif status_ar(ev):
                banner.pack_forget()                   # anything newer: the pause was answered
            status.config(text=status_ar(ev) or status.cget("text"))
            if ev.get("event") == "vision":
                prompt.config(text="السؤال لجيميني: " + str(ev.get("task") or "")[:600])
                ans = ev.get("answer")
                answer.config(text="رد جيميني (ثقة %s): %s" % (ev.get("conf"), json.dumps(ans, ensure_ascii=False)[:600]))
        shot = latest_shot(log_dir)
        if shot and shot != seen["shot"]:
            try:
                im = Image.open(shot)
                im.thumbnail((460, 460))
                seen["img"] = ImageTk.PhotoImage(im)     # keep a reference or Tk drops it
                img_label.config(image=seen["img"])
                seen["shot"] = shot
            except OSError:
                pass                                     # the shot is being written right now: next tick
        root.after(poll_ms, tick)

    tick()
    root.mainloop()
