"""Central settings. Every random range lives here so tests and reviews see one place."""
from dataclasses import dataclass, field
from typing import List, Tuple

PAGES = ["page1", "page2", "page3", "page4"]  # names set in groups.csv / config.json


@dataclass
class Settings:
    db_path: str = "fbshare.sqlite"
    log_dir: str = "logs"
    cycle_days: int = 3                    # one post per group per page every N days
    min_gap_seconds: float = 30.0          # never faster than a human
    share_gap_range: Tuple[float, float] = (35.0, 120.0)
    max_shares_per_hour: int = 12
    session_size: Tuple[int, int] = (5, 9)
    browse_minutes: Tuple[float, float] = (2.0, 5.0)
    break_minutes: Tuple[float, float] = (10.0, 30.0)
    window_total_hours: Tuple[float, float] = (3.0, 4.0)
    day_start_hour: float = 9.0
    day_end_hour: float = 22.5
    reject_retry_days: int = 7
    # vision
    vision_rpm_internal: int = 12          # keep under the 15 RPM project limit (3.3.9 added identity-step reads; 9 made the run look frozen)
    vision_min_confidence: float = 0.6
    quota_switch_ratio: float = 0.8
    # vision-located Share button (v3.1.0) and interactive recovery
    share_vision_min_confidence: float = 0.7
    share_region_scale: float = 3.0       # the found Share button must lie inside the calibrated [share] box enlarged this many times
    share_borderline_confidence: float = 0.8   # a valid answer below this (or near a limit) gets a second look
    reel_max_shift_x_frac: float = 0.30       # reels: the icon rail may sit this fraction of the WINDOW width away sideways from the calibrated spot (the owner view has a comments sidebar that moves the whole reel); vertical limits stay tight
    reel_max_shift: float = 0.5               # reels: the found icon's centre may differ from the calibrated centre by at most this x the calibrated width / height
    reel_second_look_px: float = 10.0         # reels: the two looks must agree within this many pixels (the video keeps moving)
    share_second_look_px: float = 6.0          # the two looks must agree on the centre within this many pixels
    overlay_wait_s: Tuple[float, float] = (10.0, 15.0)   # silent wait before pausing Ahmed (toasts dismiss themselves); (0, 0) / () disables
    share_max_shift_x: float = 0.8        # the found button's centre may differ from the calibrated centre by at most this x the calibrated width ...
    share_max_shift_y: float = 1.5        # ... and this x the calibrated height (a neighbouring Like/Comment button is about 1 width away)
    autonomous_dismiss: bool = True           # may click the close control of a toast/popup by itself (whitelist of one action)
    max_auto_dismiss_per_group: int = 3
    max_auto_recover_per_group: int = 2       # Esc-only recovery steps the program may take by itself per group (vision picks, program checks)
    interactive_recovery: bool = True     # pause + tell Ahmed what to do, instead of stopping the run, for recoverable problems
    recovery_timeout_min: int = 30        # nobody answered the pause for this long: the run stops cleanly
    max_recoveries_per_step: int = 3
    vision_find_attempts: int = 4        # a vision "not found" gets this many fresh-screenshot tries before it fails
    identity_max_fails: int = 4          # consecutive identity failures before the run stops (was 2)
    models: List[dict] = field(default_factory=lambda: [
        {"id": "gemini-3.5-flash-lite", "rpd": 500, "rpm": 15},
        {"id": "gemini-3.1-flash-lite", "rpd": 500, "rpm": 15},
        {"id": "gemma-4-26b-a4b-it", "rpd": 1000, "rpm": 30},
        {"id": "gemma-4-31b-it", "rpd": 1000, "rpm": 30},
    ])
    quota_tz: str = "America/Los_Angeles"   # Gemini RPD resets at midnight Pacific (10 AM Cairo)
    monitor_sample_every: int = 10
    monitor_width: int = 480
    monitor_quality: int = 60
    monitor_daily_cap_bytes: int = 5_000_000
    calibration_path: str = "calibration.json"
    recording_fullscreen_fallback: bool = True   # no Chrome rectangle known yet (e.g. paused at the first check): record the whole desktop instead of nothing
    update_check_minutes: float = 5.0       # v3.3.17: while running, look for a newer signed version this often (only checked at a safe boundary)
    update_backoff_minutes: float = 30.0    # after a refused/failed check wait this long before asking again
    restart_max: int = 3                    # restart-loop guard: at most this many self-restarts ...
    restart_window_min: float = 30.0        # ... within this many minutes, then auto-restart stays off until a manual start
    vision_http_timeout: float = 25.0       # one Gemini HTTP try (was 40)
    vision_deadline_seconds: float = 90.0   # all tries for one look (was 120)
    wait_note_seconds: float = 8.0          # a wait (limiter, slow Gemini, sleep) at least this long is written to the log as event "wait" and to the transcript
    recording_enabled: bool = True          # v3.3.13: window GIF chunks + Gemini chat transcript in logs/recordings/<run-id>/
    recording_frame_interval: float = 0.5   # two frames per second ...
    recording_chunk_seconds: float = 5.0    # ... packed into one small GIF every 5 seconds
    recording_width: int = 720
    recording_max_mb: float = 300.0         # oldest chunks are deleted above this size
    bridge_poll_seconds: float = 20.0       # v3.4.0 remote command bridge: how often it looks for a signed command
    bridge_update_minutes: float = 30.0
    bridge_default_timeout: int = 120
    bridge_max_timeout: int = 900
    recording_heartbeat_every: float = 60.0     # v3.4.0: when nothing at all went to the group for this long, send one short status line (silence = really silence)
    recording_transcript_every: float = 180.0   # seconds between transcript snapshots sent to Telegram
    telegram_chat_id: str = ""             # set locally in settings.json; no real id is ever shipped. The bot token is NOT here.
    dryrun_dir: str = "dryrun_shots"
    sig_tolerance: float = 28.0           # mean gray-level difference (0-255) allowed between calibration and the screen before a click
    dry_run: bool = True                   # stop before the final Post click
    dry_run_groups: int = 3                # a dry run ends after this many groups reached the final screen (and never waits for a window)
    cooldown_hours_on_block: int = 24
