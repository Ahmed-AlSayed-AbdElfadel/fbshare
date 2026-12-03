"""Run recording (v3.3.13): "نسخة للمتابعة".

* Recorder: a background thread grabs the Chrome window about once a second, packs every ~5 seconds into one small animated GIF chunk
  (Pillow only: a real video recorder needs a new install, so this is GIF chunks, not MP4). Chunk names carry the RUN clock:
  chunk_T000123s_153012.gif = first frame was 123 s after the run started, wall time 15:30:12.
* Transcript: every Gemini exchange (run clock, task name, the exact prompt, the full reply) in gemini_chat.txt (+ .jsonl), on the SAME run clock.
* TelegramSender: sends each finished chunk and periodic transcript snapshots to a Telegram group, from its own thread.

HARD RULES: nothing here may slow, block or crash the run. Every public method swallows its errors and writes them to recorder.log
(never a token, never an API key). The recorder stops itself after repeated failures; the run goes on.
"""
import json
import os
import queue
import re
import threading
import time
from datetime import datetime

KEY_RE = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")
TOKEN_RE = re.compile(r"\d{6,}:[A-Za-z0-9_\-]{20,}")
CHUNK_RE = re.compile(r"^chunk_T(\d{6})s_(\d{6})\.gif$")


def scrub(text):
    return TOKEN_RE.sub("[token]", KEY_RE.sub("[redacted]", str(text)))


class RunClock:
    """Seconds since the run started. Never goes backwards (a wall-clock jump must not scramble the order)."""

    def __init__(self, clock=time.time):
        self.clock = clock
        self.t0 = clock()
        self.last = 0.0
        self.lock = threading.Lock()

    def rel(self):
        with self.lock:
            r = max(self.last, self.clock() - self.t0)
            self.last = r
            return r

    def wall(self, rel=None):
        return datetime.fromtimestamp(self.t0 + (self.last if rel is None else rel))

    @staticmethod
    def fmt(rel):
        ms = int(round((rel - int(rel)) * 1000))
        s = int(rel)
        return "T+%02d:%02d:%02d.%03d" % (s // 3600, (s // 60) % 60, s % 60, ms if ms < 1000 else 999)


class RecLog:
    def __init__(self, folder):
        self.path = os.path.join(folder, "recorder.log")
        self.lock = threading.Lock()

    def __call__(self, msg):
        try:
            with self.lock, open(self.path, "a", encoding="utf-8") as f:
                f.write("%s %s\n" % (datetime.now().strftime("%H:%M:%S"), scrub(msg)[:300]))
        except Exception:
            pass


class Transcript:
    """Human-readable Gemini chat. One entry per exchange, stamped with the run clock (same clock as the chunk names)."""

    def __init__(self, folder, rclock, log=None):
        self.folder, self.rc = folder, rclock
        self.txt = os.path.join(folder, "gemini_chat.txt")
        self.jsonl = os.path.join(folder, "gemini_chat.jsonl")
        self.log = log or RecLog(folder)
        self.lock = threading.Lock()
        self.count = 0

    def add(self, task_name, prompt, reply, model="", ok=True):
        try:
            rel = self.rc.rel()
            wall = self.rc.wall(rel)
            prompt, reply = scrub(prompt), scrub(reply)
            head = "[%s | %s | video chunk T%06ds+ | %s | %s%s]" % (
                RunClock.fmt(rel), wall.strftime("%H:%M:%S"), int(rel) // 5 * 5, task_name, model or "?", "" if ok else " | FAILED")
            body = "%s\n>>> PROMPT (sent with the screenshot):\n%s\n<<< REPLY:\n%s\n%s\n" % (head, prompt, reply, "-" * 70)
            with self.lock:
                os.makedirs(self.folder, exist_ok=True)
                with open(self.txt, "a", encoding="utf-8") as f:
                    f.write(body)
                with open(self.jsonl, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"t": round(rel, 3), "wall": wall.isoformat(timespec="milliseconds"), "task": task_name, "model": model,
                                        "ok": ok, "prompt": prompt, "reply": reply}, ensure_ascii=False) + "\n")
                self.count += 1
        except Exception as e:
            self.log("transcript write failed: %s" % type(e).__name__)


class TelegramSender:
    """Non-blocking: send_* only puts the file in a small queue (the oldest waiting chunk is dropped when it is full); one worker thread sends.
    A failure is logged (class name and HTTP status only, never the URL, which contains the token)."""

    def __init__(self, token, chat_id, log, post=None, min_gap=3.0, sleep=time.sleep, max_queue=30):
        self.token, self.chat_id, self.log = token, str(chat_id), log
        self.post = post or self._urllib_post
        self.min_gap, self.sleep = min_gap, sleep
        self.q = queue.Queue(maxsize=max_queue)
        self.stop_flag = False
        self.sent = 0
        self.failed = 0
        self.thread = None

    @property
    def active(self):
        return bool(self.token and self.chat_id)

    def start(self):
        if not self.active:
            return
        self.thread = threading.Thread(target=self._worker, name="fbshare-telegram", daemon=True)
        self.thread.start()

    def _put(self, item):
        try:
            self.q.put_nowait(item)
        except queue.Full:
            try:
                self.q.get_nowait()                      # drop the oldest, keep the newest
            except queue.Empty:
                pass
            try:
                self.q.put_nowait(item)
            except queue.Full:
                pass

    def send_chunk(self, path, caption=""):
        if self.active:
            self._put(("sendAnimation", "animation", path, caption))

    def send_document(self, path, caption=""):
        if self.active:
            self._put(("sendDocument", "document", path, caption))

    def _worker(self):
        while not self.stop_flag:
            try:
                item = self.q.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self._send(*item)
                self.sent += 1
            except Exception as e:
                self.failed += 1
                self.log("telegram send failed: %s %s" % (type(e).__name__, getattr(e, "code", "")))
            self.sleep(self.min_gap)

    def _send(self, method, field, path, caption):
        with open(path, "rb") as f:
            data = f.read()
        self.post(method, {"chat_id": self.chat_id, "caption": caption[:900]}, field, os.path.basename(path), data)

    def _urllib_post(self, method, fields, field, filename, data, timeout=30):
        import urllib.request
        boundary = "----fbshare%d" % int(time.time() * 1000)
        parts = []
        for k, v in fields.items():
            parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (boundary, k, v)).encode("utf-8"))
        parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\nContent-Type: application/octet-stream\r\n\r\n"
                      % (boundary, field, filename)).encode("utf-8"))
        parts.append(data)
        parts.append(("\r\n--%s--\r\n" % boundary).encode())
        body = b"".join(parts)
        req = urllib.request.Request("https://api.telegram.org/bot%s/%s" % (self.token, method), data=body, method="POST",
                                     headers={"Content-Type": "multipart/form-data; boundary=" + boundary})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read()

    def stop(self):
        self.stop_flag = True


def telegram_test(token, chat_id, post=None):
    """One text message to the group. Returns 'ok' or a short reason (never the token)."""
    try:
        import urllib.request
        import urllib.parse
        data = urllib.parse.urlencode({"chat_id": chat_id, "text": "fbshare: اختبار الاتصال تمام"}).encode()
        req = urllib.request.Request("https://api.telegram.org/bot%s/sendMessage" % token, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=20) as r:
            r.read()
        return "ok"
    except Exception as e:
        return "failed: %s %s" % (type(e).__name__, getattr(e, "code", ""))


class Recorder:
    """grab() -> a PIL image of the Chrome window, or None when the window position is not known yet. Runs in its own daemon thread."""

    def __init__(self, folder, grab, rclock, log=None, interval=1.0, chunk_seconds=5.0, width=480, max_mb=300, sender=None, sleep=time.sleep,
                 max_failures=5, encoder=None):
        self.folder, self.grab, self.rc = folder, grab, rclock
        self.log = log or RecLog(folder)
        self.interval, self.chunk_seconds, self.width, self.max_bytes = interval, chunk_seconds, width, int(max_mb * 1024 * 1024)
        self.sender, self.sleep = sender, sleep
        self.max_failures = max_failures
        self.encoder = encoder or self._encode_gif
        self.frames = []                     # [(rel, PIL image)]
        self.chunks = []
        self.failures = 0
        self.grab_failures = 0
        self.dead = False
        self.stop_flag = False
        self.thread = None
        self.frames_grabbed = 0

    def start(self):
        try:
            os.makedirs(self.folder, exist_ok=True)
            self.thread = threading.Thread(target=self._loop, name="fbshare-recorder", daemon=True)
            self.thread.start()
        except Exception as e:
            self.dead = True
            self.log("recorder could not start: %s" % type(e).__name__)

    def stop(self, wait=3.0):
        self.stop_flag = True
        try:
            if self.thread is not None:
                self.thread.join(wait)
        except Exception:
            pass

    def _loop(self):
        try:
            while not self.stop_flag and not self.dead:
                self.step()
                self.sleep(self.interval)
            if not self.dead:
                self._flush()
        except BaseException as e:           # nothing may leave this thread
            self.dead = True
            self.log("recorder thread ended: %s" % type(e).__name__)

    def step(self):
        """One tick: grab a frame, and when the chunk is full, write it. Public so tests can drive it without threads."""
        try:
            img = self.grab()
            if img is not None:
                rel = self.rc.rel()
                if img.width > self.width:
                    from PIL import Image
                    img = img.resize((self.width, max(1, int(img.height * self.width / img.width))), Image.BILINEAR)
                self.frames.append((rel, img.convert("RGB")))
                self.frames_grabbed += 1
        except Exception as e:                # a black/locked screen or a moved window: skip the frame, keep going (logged 1, 2, 4, 8 ... times)
            self.grab_failures += 1
            if self.grab_failures & (self.grab_failures - 1) == 0:
                self.log("grab failed (%d so far): %s" % (self.grab_failures, type(e).__name__))
        try:
            if self.frames and self.frames[-1][0] - self.frames[0][0] >= self.chunk_seconds - self.interval - 1e-6:
                self._flush()
        except Exception as e:
            self._fail("chunk: %s" % type(e).__name__)

    def _fail(self, why):
        self.failures += 1
        self.log("recorder failure %d: %s" % (self.failures, why))
        if self.failures >= self.max_failures:
            self.dead = True
            self.log("recorder stopped itself after %d failures; the run is unaffected" % self.failures)

    def _flush(self):
        frames, self.frames = self.frames, []
        if not frames:
            return
        start = frames[0][0]
        name = "chunk_T%06ds_%s.gif" % (int(start), self.rc.wall(start).strftime("%H%M%S"))
        path = os.path.join(self.folder, name)
        try:
            self.encoder(frames, path)
        except Exception as e:
            self._fail("encoder: %s" % type(e).__name__)
            return
        self.failures = 0
        self.chunks.append(path)
        self._rotate()
        if self.sender is not None:
            try:
                self.sender.send_chunk(path, "%s  (%s)" % (RunClock.fmt(start), name))
            except Exception:
                pass

    def _encode_gif(self, frames, path):
        ims = [im for _t, im in frames]
        dur = max(200, int(1000 * (frames[-1][0] - frames[0][0]) / max(1, len(frames) - 1))) if len(frames) > 1 else 1000
        ims[0].save(path, save_all=True, append_images=ims[1:], duration=dur, loop=0, optimize=False)

    def _rotate(self):
        try:
            total = sum(os.path.getsize(p) for p in self.chunks if os.path.exists(p))
            while total > self.max_bytes and len(self.chunks) > 1:
                old = self.chunks.pop(0)
                try:
                    total -= os.path.getsize(old)
                    os.remove(old)
                except OSError:
                    pass
        except Exception:
            pass


class RunRecording:
    """Bundle used by main.run: folder, clock, transcript, recorder, telegram. start()/stop() never raise."""

    def __init__(self, root_logs, run_id, grab, settings, token=None, chat_id=None, clock=time.time, sleep=time.sleep, post=None):
        self.folder = os.path.join(root_logs, "recordings", run_id)
        self.ok = False
        self.s = settings
        try:
            os.makedirs(self.folder, exist_ok=True)
            self.log = RecLog(self.folder)
            self.rc = RunClock(clock)
            self.transcript = Transcript(self.folder, self.rc, self.log)
            self.sender = TelegramSender(token, chat_id, self.log, post=post, sleep=sleep) if token and chat_id else None
            self.recorder = Recorder(self.folder, grab, self.rc, self.log, interval=settings.recording_frame_interval,
                                     chunk_seconds=settings.recording_chunk_seconds, width=settings.recording_width,
                                     max_mb=settings.recording_max_mb, sender=self.sender, sleep=sleep)
            self.snap_every = settings.recording_transcript_every
            self._snap_thread = None
            self._snap_stop = False
            self.ok = True
        except Exception:
            self.ok = False

    def start(self):
        if not self.ok:
            return
        try:
            if self.sender is not None:
                self.sender.start()
            self.recorder.start()
            self._snap_thread = threading.Thread(target=self._snapshots, name="fbshare-transcript-snap", daemon=True)
            self._snap_thread.start()
            self.log("recording started: %s (telegram %s)" % (self.folder, "on" if self.sender is not None else "off"))
        except Exception as e:
            self.log("recording start failed: %s" % type(e).__name__)

    def _snapshots(self):
        last_count, waited = -1, 0.0
        try:
            while not self._snap_stop:
                time.sleep(0.5)
                waited += 0.5
                if waited >= self.snap_every:
                    waited = 0.0
                    last_count = self.snapshot(last_count)
        except BaseException:
            pass

    def snapshot(self, last_count=-1):
        """Send the transcript file when it has new entries. Returns the entry count it saw."""
        try:
            n = self.transcript.count
            if n != last_count and self.sender is not None and os.path.exists(self.transcript.txt):
                snap = os.path.join(self.folder, "gemini_chat_snapshot.txt")
                import shutil
                shutil.copyfile(self.transcript.txt, snap)
                self.sender.send_document(snap, "Gemini chat, %d exchanges, up to %s" % (n, RunClock.fmt(self.rc.rel())))
            return n
        except Exception as e:
            self.log("snapshot failed: %s" % type(e).__name__)
            return last_count

    def on_exchange(self, task_name, prompt, reply, model="", ok=True):
        if self.ok:
            self.transcript.add(task_name, prompt, reply, model, ok)

    def stop(self):
        try:
            self._snap_stop = True
            if self.ok:
                self.recorder.stop()
                self.snapshot(-1)
                if self.sender is not None:
                    deadline = time.time() + 8
                    while not self.sender.q.empty() and time.time() < deadline:
                        time.sleep(0.2)
                    self.sender.stop()
        except Exception:
            pass
