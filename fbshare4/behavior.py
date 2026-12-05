"""Per-window behavior profile + jitter (req 75-90). Goal: no repeating pattern. Not a promise of being undetectable (req 90)."""
import math, random, statistics
NOTE = "Variation reduces repeated patterns. It does not promise the program cannot be detected."          # req 90

BASE = {"click_speed": 1.0, "scroll_dist": 600.0, "scroll_pause_s": 2.5, "think_pause_s": 1.8, "mouse_speed": 1.0, "browse_s": 12.0, "step_pace_s": 45.0}
SAFE = {"click_speed": (0.6, 1.5), "scroll_dist": (250.0, 1100.0), "scroll_pause_s": (0.8, 6.0), "think_pause_s": (0.6, 5.0), "mouse_speed": (0.6, 1.6),
        "browse_s": (4.0, 40.0), "step_pace_s": (30.0, 60.0)}           # req 78 (would live in settings; mirrored here for tests)
JIT = 0.15

def clip(k, v): lo, hi = SAFE[k]; return max(lo, min(hi, v))

def new_profile(rng, previous, seed):
    """Req 76: differs from each of the 5 previous profiles (reject close copies), req 77 +-15% jitter, req 78 clipped."""
    for _ in range(200):
        prof = {}
        for k, c in BASE.items():
            centre = c * rng.uniform(0.75, 1.25)
            prof[k] = clip(k, centre * (1 + rng.uniform(-JIT, JIT)))
        prof["order_variant"] = rng.randint(0, 3)
        prof["end_style"] = rng.choice(["long_browse", "quiet_exit", "short_browse"])      # req 86
        if all(_dist(prof, p) > 0.12 for p in previous[-5:]): break
    prof["seed"] = seed
    return prof

def _dist(a, b):
    return max(abs(a[k] - b[k]) / BASE[k] for k in BASE)

def fresh_seed(used, rng):
    """Req 87: new documented seed each window, never reused."""
    while True:
        s = rng.getrandbits(48)
        if s not in used: used.add(s); return s

def jitter(rng, v, key):
    return clip(key, v * (1 + rng.uniform(-JIT, JIT)))

class GapMaker:
    """Req 85: never the same gap twice in a row (to the millisecond), req 79 pace 30-60 s regardless of Gemini speed."""
    def __init__(self, rng): self.rng, self.last = rng, None
    def next(self, lo, hi):
        while True:
            g = round(self.rng.uniform(lo, hi), 3)
            if g != self.last: self.last = g; return g
    def pace(self, elapsed_vision_s, prof):
        target = clip("step_pace_s", prof["step_pace_s"] * (1 + self.rng.uniform(-JIT, JIT)))
        return max(0.0, target - elapsed_vision_s)

def mouse_path(rng, p0, p1, speed=1.0):
    """Req 82: curved path with variable speed, never a straight line or a jump. Returns [(x,y,dt)]."""
    n = rng.randint(18, 34); dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L; bend = rng.uniform(0.08, 0.22) * L * rng.choice([-1, 1])
    pts = []
    for i in range(1, n + 1):
        t = i / n; ease = t * t * (3 - 2 * t); off = math.sin(math.pi * t) * bend
        pts.append((p0[0] + dx * ease + nx * off + rng.uniform(-1.2, 1.2), p1[1] if False else p0[1] + dy * ease + ny * off + rng.uniform(-1.2, 1.2),
                    max(0.004, rng.uniform(0.006, 0.02) / max(0.3, speed) * (1.4 - abs(0.5 - t)))))
    pts[-1] = (float(p1[0]), float(p1[1]), pts[-1][2])
    return pts

def straightness(path, p0, p1):
    d = math.hypot(p1[0] - p0[0], p1[1] - p0[1]); pl = 0.0; prev = p0
    for x, y, _ in path: pl += math.hypot(x - prev[0], y - prev[1]); prev = (x, y)
    return d / pl if pl else 1.0

def click_point(rng, box):
    """Req (calibrated box rule): random point strictly inside the box."""
    x0, y0, x1, y1 = box; mx, my = (x1 - x0) * 0.15, (y1 - y0) * 0.15
    return (rng.uniform(x0 + mx, x1 - mx), rng.uniform(y0 + my, y1 - my))

def step_order(rng, variant, steps):
    """Req 84: sub-step order may vary only among order-independent steps; guarded steps keep their fixed place."""
    free = [s for s in steps if s.get("free")]; fixed_idx = [i for i, s in enumerate(steps) if not s.get("free")]
    rng2 = random.Random(variant * 7919 + rng.getrandbits(16)); rng2.shuffle(free)
    out, fi = [], iter(free)
    for s in steps: out.append(s if not s.get("free") else next(fi))
    return out

def compare_windows(profiles):
    """Req 88: statistics over 10 windows. Flags any key with near-zero spread or duplicate rounded values (a repeating pattern, req 89)."""
    rep = {"n": len(profiles), "flags": [], "stats": {}}
    for k in BASE:
        vals = [p[k] for p in profiles]; sd = statistics.pstdev(vals) if len(vals) > 1 else 0.0
        rep["stats"][k] = {"mean": round(statistics.mean(vals), 3), "sd": round(sd, 3), "min": round(min(vals), 3), "max": round(max(vals), 3)}
        if sd / BASE[k] < 0.03: rep["flags"].append(f"low_variation:{k}")
        if len({round(v, 4) for v in vals}) < len(vals): rep["flags"].append(f"duplicate_values:{k}")
    if len({p["seed"] for p in profiles}) < len(profiles): rep["flags"].append("seed_reused")
    return rep
