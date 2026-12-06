"""One-group share flow as a state machine (req 91-106, 137, 145-148). All side effects go through an injected `env`
(real mouse/vision on the laptop, a simulator in tests). Dry mode never presses Post (req 7, 20, 21)."""
import json
import traceback, os
from . import guards, planner
from .vision import VisionStop

STEPS = ("open_page", "open_post", "share_button", "share_dialog", "select_group", "confirm_group", "preview", "post_click", "verify_result")
MAXRETRY = 2          # req 146
BACKOFF = (2.0, 6.0)

class Abort(Exception):                       # whole session/run stops (req 23, 24, 103, 143)
    def __init__(self, why, category): super().__init__(why); self.why, self.category = why, category

class GroupStop(Exception):                   # only this group stops (req 102)
    def __init__(self, why, category): super().__init__(why); self.why, self.category = why, category

def run_group(env, group, mode, state=None, order=None):
    """env methods: do(step) -> dict(result) ; wait_loaded(step) ; checkpoint(state) ; screens(); sleep(s).
    `state` resumes from a saved checkpoint (req 147). Returns dict(result, category, note)."""
    st = dict(state or {"group": group["group_id"], "done": [], "retries": {}})
    seq = list(order or STEPS)
    if "post_click" in seq and seq.index("post_click") != len(seq) - 2: raise ValueError("post_click must be second to last")
    for step in seq:
        if step in st["done"]: continue
        if step == "post_click" and mode != "live": st["done"].append(step); env.checkpoint(st); env.log(step, "skipped_dry"); continue   # req 7
        tries = 0
        while True:
            if env.wait_loaded(step) is False:                                                                                  # req 101, 155-157
                raise GroupStop("screen_not_stable", "vision")
            try:
                out = env.do(step, group)
                break
            except (VisionStop, guards.Refuse) as e:
                why = getattr(e, "why", str(e)); cat = "vision" if isinstance(e, VisionStop) else "navigation"
                if why.startswith("post_kind_unknown:") and why.split(":", 1)[1] in ("vision_failing", "vision_too_slow", "vision_limit"):
                    raise Abort(why, "vision")     # copy 18: the transport is down for every group, so the session stops here
                if why in ("anchor_mismatch", "blank_region", "caption_placeholder", "post_outside_box", "low_confidence", "chip_mismatch_A", "chip_mismatch_B", "chip_unreadable", "vision_limit",
                        "target_mismatch", "target_unreadable", "target_region_unknown", "row_region_unknown", "row_not_rendered",
                        "target_not_in_list", "corner_stop"):
                    raise GroupStop(why, cat)                                                                              # req 102, 114, 117, 152
                if why in ("vision_too_slow", "vision_failing"): raise Abort(why, "vision")                                 # req 120, 154
                tries += 1
                if tries > MAXRETRY: raise GroupStop(why, cat)
                env.sleep(BACKOFF[0] * (3 ** (tries - 1)))                                                                  # increasing gaps, req 146
            except ConnectionError as e:
                tries += 1
                if tries > MAXRETRY: raise Abort("network", "network")
                env.sleep(BACKOFF[0] * (3 ** (tries - 1)))
            except Exception as e:                                                                                     # req 102, copy 17
                why = "crash:%s:%s" % (type(e).__name__, str(e)[:120])                                                 # a crash is one group, not the session
                env.log("crash", why, group=group.get("group_id"), frame=innermost_frame(e))
                raise GroupStop(why, "navigation")        # req 145 fixes the five categories: the type is in the note
        if out.get("unexpected_popup"): env.close_popup(); env.log(step, "popup_closed_no_action")                         # req 100
        if out.get("verification") or out.get("restriction"): raise Abort("verification_or_restriction", "session")         # req 23, 24, 143
        if out.get("session_expired"): raise Abort("session_expired", "session")                                            # req 33
        if step == "confirm_group" and out.get("name_matches") is False: raise GroupStop("group_name_mismatch", "vision")    # req 93
        # name_matches None means this UI has no chip: the group row already decided before the click (req 152)
        st["done"].append(step); st["last"] = out; env.checkpoint(st)                                                         # req 147
    res = st.get("last", {}).get("result", "dry_ok" if mode != "live" else "uncertain")
    if mode == "live" and res not in ("posted", "pending", "rejected"): res = "uncertain"                                      # req 96
    return {"result": "dry_ok" if mode != "live" else res, "category": None, "note": "", "state": st}

def run_session(env, store, groups, mode, run_id, max_consecutive=3, resume=None):
    """Req 95, 102, 103, 104, 105: one try per group, 3 failures in a row stop the session."""
    summary = {"ok": 0, "pending": 0, "failed": 0, "uncertain": 0, "rejected": 0, "duplicate_name": 0, "aborted": None}; fails = 0
    groups, dup = planner.duplicate_name_exclusions(groups)                  # req 152 follow-up: first one wins, later dups skip
    for d in dup: env.log("skip", "duplicate_name:%s" % d["group_id"])
    summary["duplicate_name"] = len(dup)
    if dup: summary["skipped_duplicate_name"] = [d["group_id"] for d in dup]
    for g in groups:
        if not store.targetable(g["group_id"]): env.log("skip", f"not_targetable:{g['group_id']}"); continue
        store.touch(g["group_id"])
        try:
            r = run_group(env, g, mode, state=(resume or {}).get(g["group_id"]))      # req 147, 148
            store.record(g["group_id"], r["result"], None, "", env.shot(g), run_id, mode)
            if hasattr(env, "clear_checkpoint"):
                env.clear_checkpoint(g["group_id"])                     # a finished group is not resumed tomorrow
            fails = 0
            summary["ok" if r["result"] in ("dry_ok", "posted") else r["result"] if r["result"] in summary else "uncertain"] += 1
        except GroupStop as e:
            env.log("group_stop", e.why, group=g["group_id"], category=e.category)     # copy 17: the reason is in the log
            store.record(g["group_id"], "failed", e.category, e.why, env.shot(g), run_id, mode); summary["failed"] += 1; fails += 1
            if fails >= max_consecutive:                                                                                            # req 103
                summary["aborted"] = "three_failures" if max_consecutive >= 3 else "fail_stop"                                       # copy 18: the label follows the setting
                env.alert("session_stopped:" + summary["aborted"]); break
        except Abort as e:
            env.log("session_abort", e.why, group=g["group_id"], category=e.category)
            store.record(g["group_id"], "failed", e.category, e.why, env.shot(g), run_id, mode); summary["failed"] += 1; summary["aborted"] = e.why
            env.alert("session_aborted:" + e.why); break                                                                          # req 23, 135, 143
    env.log("summary", json.dumps(summary)); return summary

def innermost_frame(e):
    """The frame that raised, as `file:line in function`, so a crash is diagnosable from the run log alone."""
    tb = traceback.extract_tb(getattr(e, "__traceback__", None))
    if not tb:
        return ""
    f = tb[-1]
    return "%s:%d in %s" % (f.filename, f.lineno, f.name)


def save_checkpoint(path, state):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(state, f); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
def load_checkpoint(path):
    try: return json.load(open(path, encoding="utf-8"))
    except (FileNotFoundError, ValueError): return None
