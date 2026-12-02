"""Daily plan: one post per page per day, random group counts, 3-day rotation, gradual ramp."""
import random
import time
from datetime import datetime


def ramp_for_day(day_index: int):
    """day_index: 0 for the first run day. Returns (pages_active, (lo, hi) groups per post).
    Ahmed: day 1 random ~7-14, grow slowly, stay random, toward 12-18 per post (one post per page per day)."""
    if day_index == 0:
        return 1, (7, 14)
    if day_index == 1:
        return 2, (7, 14)
    if day_index <= 3:
        return 2, (8, 14)
    if day_index <= 6:
        return 3, (9, 15)
    if day_index <= 13:
        return 4, (12, 16)
    return 4, (12, 18)


def plan_day(db, pages, day: str, day_index: int, now: float, rng: random.Random, cycle_days=3, ramp=ramp_for_day, post_keys=None):
    """Returns list of {page, post_id, groups:[group_id,...]}. Never assigns a group the same page twice in a day,
    never within cycle_days, never a non-active group. If the eligible list is short, the volume is CUT (rule is never broken)."""
    n_pages, (lo, hi) = ramp(day_index)
    # rotate which pages are active so all pages get a turn
    offset = day_index % len(pages)
    active = [pages[(offset + i) % len(pages)] for i in range(min(n_pages, len(pages)))]
    plan = []
    for page in active:
        want = rng.randint(lo, hi)
        elig = db.eligible_groups(page, now, day, cycle_days, (post_keys or {}).get(page))
        # oldest-first, but shuffle inside buckets of 5 so the order is never perfectly predictable
        ids = [g["group_id"] for g in elig]
        buckets = [ids[i:i + 5] for i in range(0, len(ids), 5)]
        for b in buckets:
            rng.shuffle(b)
        ordered = [g for b in buckets for g in b]
        chosen = ordered[:want]
        if not chosen:
            continue
        post_id = f"{page}-{day}"
        db.c.execute("INSERT OR REPLACE INTO posts(post_id,page_id,day,groups_assigned) VALUES(?,?,?,?)",
                     (post_id, page, day, len(chosen)))
        db.c.commit()
        plan.append({"page": page, "post_id": post_id, "groups": chosen})
    return plan


def interleave_sessions(plan, rng, size_range, weights=None):
    """Split the plan into sessions of random size, alternating pages. Returns list of sessions,
    each a list of (page, post_id, group_id). Session size is weighted toward the middle (6-7), not flat."""
    queues = {p["page"]: [(p["page"], p["post_id"], g) for g in p["groups"]] for p in plan}
    sessions = []
    pages = [p["page"] for p in plan]
    i = 0
    lo, hi = size_range
    sizes = list(range(lo, hi + 1))
    mid = (lo + hi) / 2
    w = weights or [1.0 / (1 + abs(s - mid)) for s in sizes]
    while any(queues.values()):
        page = pages[i % len(pages)]
        i += 1
        q = queues[page]
        if not q:
            continue
        n = rng.choices(sizes, weights=w)[0]
        sessions.append(q[:n])
        queues[page] = q[n:]
    return sessions
