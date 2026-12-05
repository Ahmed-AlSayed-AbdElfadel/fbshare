"""Telegram monitoring for 4.0.0 (req 123-129, 135). Text lines and small pictures only, capped per day.
The bot token comes from secrets_store (DPAPI); the chat id from settings (never from an update).
Every line is scrubbed of keys/tokens before it leaves the machine (req 17)."""
import os
import time

from . import guards, secrets_store
from .recorder import TelegramSender


class Monitor:
    def __init__(self, settings, log=None, sender=None, now=time.time, chat_id=None, token=None):
        self.s = settings
        self.log = log or (lambda *a, **k: None)
        self.now = now
        self.chat_id = chat_id if chat_id is not None else str(settings.get("telegram_chat_id") or "")
        self.token = token if token is not None else secrets_store.load_telegram_token()
        self.sender = sender
        self.sent_bytes = 0
        self.sent = 0
        self.day = time.strftime("%Y-%m-%d", time.localtime(self.now()))
        self.last_ts = 0.0
        self.errors = []

    @property
    def active(self):
        return bool(self.token and self.chat_id)

    def _sender(self):
        if self.sender is None:
            if not self.active:
                return None
            self.sender = TelegramSender(self.token, self.chat_id, self.log)
            self.sender.start()
        return self.sender

    def _budget_ok(self, extra=0):
        today = time.strftime("%Y-%m-%d", time.localtime(self.now()))
        if today != self.day:
            self.day, self.sent_bytes = today, 0
        hard = self.s["monitor"]["daily_hard_max_mb"] * 1_000_000
        return self.sent_bytes + extra <= hard

    def _gap_ok(self, min_gap=3.0):
        return (self.now() - self.last_ts) >= min_gap

    def text(self, line, min_gap=3.0):
        """One short line. Never raises: monitoring must not break a run (req 135)."""
        try:
            if not self.active or not self._budget_ok() or not self._gap_ok(min_gap):
                return False
            body = guards.scrub(str(line))[:900]
            s = self._sender()
            if s is None:
                return False
            s.send_text(body)
            self.last_ts = self.now()
            self.sent += 1
            self.sent_bytes += len(body.encode("utf-8"))
            return True
        except Exception as e:
            self.errors.append(type(e).__name__)
            self.log("monitor_failed", type(e).__name__)
            return False

    def photo(self, path, caption=""):
        """A small JPEG. Refused above the daily hard cap; the caller keeps the file locally either way."""
        try:
            if not self.active:
                return False
            size = os.path.getsize(path) if os.path.exists(path) else 0
            if not size or not self._budget_ok(size):
                return False
            s = self._sender()
            if s is None:
                return False
            s.send_document(path, guards.scrub(str(caption))[:200])
            self.sent_bytes += size
            self.last_ts = self.now()
            return True
        except Exception as e:
            self.errors.append(type(e).__name__)
            return False

    def session_line(self, summary, run_id=""):
        """Req 130-135: one line per session with the counts, so silence means silence."""
        return self.text("fbshare %s | ok %s | pending %s | rejected %s | failed %s | stopped %s" % (
            run_id or "run", summary.get("ok", 0), summary.get("pending", 0), summary.get("rejected", 0),
            summary.get("failed", 0), summary.get("aborted") or "-"))
