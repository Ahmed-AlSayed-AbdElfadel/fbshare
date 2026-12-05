"""Daily plan + ramp (req 57-74). Numbers come from settings.json only (req 74). Dry days use the same plan (req 73)."""
import random

def day_cap(settings, day_index):
    """day_index 0 = first day. Week1 ~30 total, week2 40-50, week3+ 50-70 (hard ceiling, req 61). Day 0 is light (req 66)."""
    r = settings["ramp"]
    if day_index == 0: return r["day1_groups"][1]
    if day_index < 7: return r["week1_total"]
    if day_index < 14: return r["week2_total"][1]
    return r["week3_total"][1]

def day_target(settings, day_index, rng):
    r = settings["ramp"]
    if day_index == 0: lo, hi = r["day1_groups"]
    elif day_index < 7: lo, hi = r["week1_total"] - 4, r["week1_total"] + 2        # "about 30"
    elif day_index < 14: lo, hi = r["week2_total"]
    else: lo, hi = r["week3_total"]
    return min(rng.randint(lo, hi), day_cap(settings, day_index))

def make_day_plan(settings, day_index, pages_lists, rng, seed):
    """pages_lists: {page: [group_ids in rotation order]}. One post per page (57), groups only from that page (68)."""
    total = day_target(settings, day_index, rng)
    pages = [p for p, g in pages_lists.items() if g]
    if not pages: return {"seed": seed, "windows": [], "total": 0, "per_page": {}}
    per = {p: 0 for p in pages}
    avail = {p: len(pages_lists[p]) for p in pages}
    n = 0
    while n < total and any(per[p] < avail[p] for p in pages):
        for p in rng.sample(pages, len(pages)):
            if n < total and per[p] < avail[p]: per[p] += 1; n += 1
    queue = []
    for p in pages: queue += [(p, g) for g in pages_lists[p][:per[p]]]
    rng.shuffle(queue)
    lo, hi = settings["session_groups"]
    sessions = []
    while queue:
        k = min(rng.randint(lo, hi), len(queue)); sessions.append(queue[:k]); queue = queue[k:]
    wmin, wmax = settings["windows_per_day"]
    nwin = max(1, min(rng.randint(wmin, wmax), len(sessions)))
    windows = [[] for _ in range(nwin)]
    for i, s in enumerate(sessions): windows[i % nwin].append(s)
    windows = [w for w in windows if w]
    plan = {"seed": seed, "total": n, "per_page": per, "windows": []}
    hours_left = settings["daily_hours_max"] * 3600
    for w in windows:
        est = sum(len(s) * settings["step_pace_s"][1] for s in w) + sum(rng.randint(*[m * 60 for m in settings["break_min"]]) for _ in w[1:])
        plan["windows"].append({"sessions": [[{"page": p, "group": g} for p, g in s] for s in w],
                                "breaks_s": [rng.randint(*[m * 60 for m in settings["break_min"]]) for _ in w[1:]], "est_s": est})
    plan["est_total_s"] = sum(x["est_s"] for x in plan["windows"]); plan["hours_ok"] = plan["est_total_s"] <= hours_left * 1.0
    return plan

def check_plan(settings, day_index, plan):
    """Req 25,61,70: returns list of violations (empty = ok)."""
    v = []
    if plan["total"] > day_cap(settings, day_index): v.append("over_cap")
    for w in plan["windows"]:
        for s in w["sessions"]:
            if not (1 <= len(s)): v.append("empty_session")
            if len(s) > settings["session_groups"][1]: v.append("session_too_long")
    seen = set()
    for w in plan["windows"]:
        for s in w["sessions"]:
            for it in s:
                if it["group"] in seen: v.append("group_twice")
                seen.add(it["group"])
    if not (1 <= len(plan["windows"]) <= settings["windows_per_day"][1]): v.append("windows_count")
    return v

def sleeping(settings, hour, explicit_ok=False):
    """Req 67: no run in declared sleep hours unless explicit decision for that day. sleep_hours=[start,end) wrapping midnight not needed here."""
    a, b = settings["sleep_hours"]
    inside = (a <= hour < b) if a < b else (hour >= a or hour < b)
    return inside and not explicit_ok

def counter(plan_total_per_page, done_per_page):
    """Req 69: visible per-page counter."""
    return {p: {"done": done_per_page.get(p, 0), "left": max(0, t - done_per_page.get(p, 0))} for p, t in plan_total_per_page.items()}

def diff_plan_vs_done(plan, done_groups):
    """Req 71: end-of-day difference."""
    planned = [it["group"] for w in plan["windows"] for s in w["sessions"] for it in s]
    return {"planned": len(planned), "done": len(set(done_groups) & set(planned)), "missing": [g for g in planned if g not in done_groups],
            "extra": [g for g in done_groups if g not in planned]}
