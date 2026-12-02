"""Daily windows spread over the day, human pace, skewed (not uniform) breaks and gaps."""
import math
import random


def skewed_break(rng: random.Random, lo=10.0, hi=30.0, mode=12.0):
    """Beta-shaped: most breaks near `mode`, a long tail up to `hi` (a triangular one has median ~16 and is too flat)."""
    m = (mode - lo) / (hi - lo)
    m = max(0.02, min(0.6, m))
    a = 1.6
    b = 1 + (a - 1) * (1 - m) / m
    return lo + (hi - lo) * rng.betavariate(a, b)


def lognormal_gap(rng: random.Random, lo=35.0, hi=120.0, centre=70.0):
    v = rng.lognormvariate(math.log(centre), 0.35)
    return max(lo, min(hi, v))


KINDS = {"light": (20, 30), "medium": (45, 60), "heavy": (60, 90)}


def make_windows(rng: random.Random, total_hours=(3.0, 4.0), day_start=9.0, day_end=22.5, prev_starts=None):
    """Returns list of (start_minute_of_day, duration_min, kind) sorted, non-overlapping, with 1-3h gaps.
    Total active time in [3h, 4h]. Starts never equal yesterday's starts (>= 30 min apart)."""
    prev_starts = prev_starts or []
    for _ in range(500):
        target = rng.uniform(*total_hours) * 60
        n = rng.choice([2, 3, 3, 4])
        kinds = [rng.choice(list(KINDS)) for _ in range(n)]
        durs = [rng.uniform(*KINDS[k]) for k in kinds]
        s = sum(durs)
        durs = [d * target / s for d in durs]
        # clamp every window back into its kind range; if that breaks the total, retry
        ok = all(KINDS[k][0] - 5 <= d <= KINDS[k][1] + 5 for k, d in zip(kinds, durs))
        if not ok:
            continue
        gaps = [60 + 120 * rng.betavariate(1.5, 3.0) for _ in range(n - 1)]   # skewed, not flat-uniform
        span = sum(durs) + sum(gaps)
        room = (day_end - day_start) * 60 - span
        if room < 0:
            continue
        t = day_start * 60 + rng.uniform(0, room)
        wins = []
        for i in range(n):
            wins.append((t, durs[i], kinds[i]))
            t += durs[i] + (gaps[i] if i < n - 1 else 0)
        if any(abs(w[0] - p) < 30 for w in wins for p in prev_starts):
            continue
        return wins
    raise RuntimeError("could not build windows")
