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
    vision_rpm_internal: int = 9           # keep under the 15 RPM project limit
    vision_min_confidence: float = 0.6
    quota_switch_ratio: float = 0.8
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
    dryrun_dir: str = "dryrun_shots"
    sig_tolerance: float = 28.0           # mean gray-level difference (0-255) allowed between calibration and the screen before a click
    dry_run: bool = True                   # stop before the final Post click
    cooldown_hours_on_block: int = 24
