"""Smart variation: coherent behaviour profiles, remembered history, bounded jitter, slow drift."""
import json
import random

# every parameter has a global sane range; nothing can leave it
BOUNDS = {
    "click_dwell_ms": (80, 320),
    "overshoot_prob": (0.1, 0.35),
    "move_speed": (0.7, 1.5),          # relative speed multiplier
    "tremor_px": (0.4, 2.2),
    "scroll_step_px": (200, 900),
    "scroll_pause_s": (0.6, 4.0),
    "share_gap_s": (35.0, 120.0),
    "type_delay_ms": (60, 220),
    "typo_prob": (0.0, 0.06),
    "search_partial_prob": (0.0, 0.6),
    "caption_first_prob": (0.0, 1.0),
    "browse_minutes": (2.0, 5.0),
    "break_minutes_mode": (10.0, 16.0),
}

PROFILES = {
    "steady": dict(click_dwell_ms=150, overshoot_prob=0.2, move_speed=1.0, tremor_px=1.0, scroll_step_px=450, scroll_pause_s=1.6,
                   share_gap_s=70, type_delay_ms=110, typo_prob=0.03, search_partial_prob=0.3, caption_first_prob=0.5,
                   browse_minutes=3.0, break_minutes_mode=12),
    "hurried": dict(click_dwell_ms=100, overshoot_prob=0.3, move_speed=1.35, tremor_px=1.6, scroll_step_px=700, scroll_pause_s=0.9,
                    share_gap_s=45, type_delay_ms=80, typo_prob=0.05, search_partial_prob=0.5, caption_first_prob=0.3,
                    browse_minutes=2.2, break_minutes_mode=10),
    "relaxed": dict(click_dwell_ms=250, overshoot_prob=0.15, move_speed=0.8, tremor_px=0.7, scroll_step_px=320, scroll_pause_s=2.8,
                    share_gap_s=100, type_delay_ms=170, typo_prob=0.02, search_partial_prob=0.15, caption_first_prob=0.7,
                    browse_minutes=4.5, break_minutes_mode=15),
    "careful": dict(click_dwell_ms=210, overshoot_prob=0.12, move_speed=0.9, tremor_px=0.6, scroll_step_px=380, scroll_pause_s=2.2,
                    share_gap_s=85, type_delay_ms=140, typo_prob=0.01, search_partial_prob=0.1, caption_first_prob=0.8,
                    browse_minutes=3.6, break_minutes_mode=13),
    "scattered": dict(click_dwell_ms=130, overshoot_prob=0.33, move_speed=1.15, tremor_px=2.0, scroll_step_px=620, scroll_pause_s=1.2,
                      share_gap_s=60, type_delay_ms=95, typo_prob=0.06, search_partial_prob=0.55, caption_first_prob=0.2,
                      browse_minutes=2.8, break_minutes_mode=11),
    "evening": dict(click_dwell_ms=190, overshoot_prob=0.18, move_speed=0.85, tremor_px=0.9, scroll_step_px=340, scroll_pause_s=3.0,
                    share_gap_s=95, type_delay_ms=150, typo_prob=0.03, search_partial_prob=0.25, caption_first_prob=0.6,
                    browse_minutes=4.2, break_minutes_mode=14),
}


def clip(name, v):
    lo, hi = BOUNDS[name]
    return max(lo, min(hi, v))


def pick_profile(recent, rng: random.Random, history_n=5):
    """Excludes the last N profiles, prefers the one unused longest. `recent` is newest-first list of names."""
    banned = set(recent[:history_n])
    cands = [p for p in PROFILES if p not in banned]
    if not cands:  # fewer profiles than history window: ban only the most recent one
        cands = [p for p in PROFILES if p != (recent[0] if recent else None)] or list(PROFILES)
    def age(p):
        return recent.index(p) if p in recent else len(recent) + 5
    weights = [1 + age(p) for p in cands]
    return rng.choices(cands, weights=weights)[0]


def build_params(profile, rng: random.Random, prev_params=None, jitter=0.15, drift=0.25):
    """Profile centre, +-15% jitter, clipped to bounds. If the previous run's params are given, the result is
    pushed away when any parameter lands within 3% of yesterday's value (never an identical pattern)."""
    base = PROFILES[profile]
    out = {}
    for k, centre in base.items():
        v = centre * (1 + rng.uniform(-jitter, jitter))
        if prev_params and k in prev_params:
            pv = prev_params[k]
            if abs(v - pv) <= 0.03 * max(abs(pv), 1e-9):
                v = v * (1.08 if rng.random() < 0.5 else 0.92)
        out[k] = clip(k, v)
    return out


def next_run(db, rng, run_id, day):
    recent = db.recent_profiles(5)
    prev = db.last_run_params()
    prev = json.loads(prev) if prev else None
    profile = pick_profile(recent, rng)
    params = build_params(profile, rng, prev)
    db.add_run(run_id, day, profile, json.dumps(params))
    return profile, params
