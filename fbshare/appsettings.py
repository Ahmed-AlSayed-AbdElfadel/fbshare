"""All tunable numbers of fbshare 4 in ONE place (req 4, 74). Each value is explained next to it.
A local settings.json (created next to the program, never overwritten by an update) may override values, but every override is clamped
by HARD limits below: a local file can make the program stricter, never looser (req 25)."""
import copy, json, os

DEFAULTS = {
    "mode_default": "dry",                 # req 7: the default of every run is the dry run (never presses Post)
    "confidence_min": 0.7,                 # req 151: Gemini answers below this never act
    "vision_call_timeout_s": 40,           # req 154: one vision call may take at most this long
    "vision_retry_on_low_conf": 1,         # req 114/151: one retake, then the group is stopped
    "stability_gap_s": [1, 2],             # req 155: gap between the two screenshots before asking Gemini
    "stability_requeries_max": 1,          # req 157: one retake after instability, then "uncertain" and skip
    "step_pace_s": [30, 60],               # req 79: seconds per group step, whatever Gemini's speed
    "session_groups": [5, 9],              # req 62
    "break_min": [10, 30],                 # req 63: minutes between sessions
    "windows_per_day": [2, 4],             # req 64
    "daily_hours_max": 4,                  # req 64
    "ramp": {"week1_total": 30, "week2_total": [40, 50], "week3_total": [50, 70], "day1_groups": [7, 14]},   # req 58-61, 66
    "posts_per_page_per_day": 1,           # req 57
    "jitter_pct": 15,                      # req 77
    "retries_technical_max": 2,            # req 146
    "consecutive_fail_stop": 3,            # req 103
    "mass_reject_day": 3,                  # req 142
    "reject_cooldown_days": 7,             # req 138
    "monitor": {"sample_one_in": 10, "width_px": 480, "jpeg_quality": 60, "daily_target_mb": [1, 1.5], "daily_hard_max_mb": 5},   # req 123-127
    "vision_limits": {"per_session": 60, "per_day": 400, "base_model_switch_pct": 80},    # req 111, 120
    "models": {"primary": "flash", "fallback": "flash-lite"},          # req 110 (model ids live in vision adapter map below)
    "model_ids": {"flash": "gemini-3.5-flash-lite", "flash-lite": "gemini-3.1-flash-lite"},   # the ids 3.4.2 shipped (config.py models list); never guessed, and checked at the start of every run
    "sleep_hours": [1, 9],                 # req 67: no runs in these local hours
    "autostart_live_flag_allowed": False,  # req 153: always False; the code also refuses the flag file
    "chrome_profile_dir": "chrome_profile",   # req 29: dedicated profile folder under the program folder
    "chrome_language": "ar",               # req 36: the UI language the program expects (TO CONFIRM)
    "telegram_chat_id": "",                # req 128: set locally (settings.json); empty = no monitoring
}

# HARD limits: (min, max). A local override outside these is clamped. Never loosen a guard (rule from the owner).
def resolve_model(model, ids=None):
    """Copy 18: a configured model NAME ("flash") resolved to the id the API accepts ("gemini-3.5-flash-lite").
    The run used to put the name itself in the request URL, so every vision call asked Gemini for models/flash and got
    a 404, and the only trace was a `vision_failing` that named no cause. An id passes through unchanged, so a
    settings.json that already holds ids keeps working. This is the ONE place a name becomes an id: Vision (ask and
    classify), HttpVision, HttpClassify and check_models all call it."""
    ids = ids or DEFAULTS["model_ids"]
    name = str(model or "").strip()
    if not name:
        raise RuntimeError("no_model_name")
    return ids.get(name, name)


def with_model_ids(cfg, ids=None):
    """The run's settings with `models` holding ids, so the request URL, the vision log row and the doctor line all
    name the same model id. The caller's dict and the defaults are left untouched."""
    ids = ids or (cfg.get("model_ids") or DEFAULTS["model_ids"])
    out = dict(cfg)
    out["models"] = {k: resolve_model(v, ids) for k, v in (cfg.get("models") or {}).items()}
    return out


HARD = {
    "confidence_min": (0.7, 1.0),
    "vision_call_timeout_s": (1, 40),
    "stability_requeries_max": (0, 1),
    "retries_technical_max": (0, 2),
    "consecutive_fail_stop": (1, 3),
    "mass_reject_day": (1, 3),
    "reject_cooldown_days": (7, 365),
    "daily_hours_max": (0, 4),
    "jitter_pct": (0, 15),
    "posts_per_page_per_day": (1, 1),
}
NEVER_OVERRIDE = {"mode_default", "autostart_live_flag_allowed"}


def load(root):
    s = copy.deepcopy(DEFAULTS); notes = []
    p = os.path.join(root, "settings.json")
    if os.path.exists(p):
        try: loc = json.load(open(p, encoding="utf-8"))
        except Exception: loc = {}; notes.append("settings.json unreadable: defaults used")
        for k, v in loc.items():
            if k.startswith("_"): continue
            if k not in DEFAULTS: notes.append("unknown key ignored: " + k); continue
            if k in NEVER_OVERRIDE: notes.append("not overridable: " + k); continue
            if k in HARD and isinstance(v, (int, float)):
                lo, hi = HARD[k]; nv = max(lo, min(hi, v))
                if nv != v: notes.append(f"{k} clamped to {nv}")
                v = nv
            elif k in ("session_groups", "windows_per_day", "step_pace_s", "break_min"):
                lo0 = DEFAULTS[k]
                v = [max(lo0[0], min(lo0[1], v[0])), max(lo0[0], min(lo0[1], v[1]))] if isinstance(v, list) and len(v) == 2 else lo0   # ranges may only narrow
            elif k == "ramp": notes.append("ramp is not overridable (needs Ahmed's documented decision, req 61)"); continue
            s[k] = v
    s["_notes"] = notes
    return s
