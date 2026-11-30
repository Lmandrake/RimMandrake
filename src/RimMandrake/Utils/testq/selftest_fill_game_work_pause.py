#!/usr/bin/env python3
"""selftest_fill_game_work_pause.py - the idle filler and the fault-window rerun obey the owner's game work pause.

Item RIMMANDRAKE_BIND_FILLER_TO_GAME_PAUSE_SCARLANDS_RAN_ANYWAY. The failure that happened, 2026-11-29/30: while the game
work pause was on (list_dispatch.py status: "game work is paused ... advancing: Pyrelands, FlowWorks"), the testq filler
queued `Scarlands guard chains=chotrix` 37 times on SteveDesktop, and guard jobs of twelve more mods. The ticket lane
reads the pause (list_dispatch.game_work); the filler did not. Page: design/specs/2026-11-30-testq-filler/boundary.md (each promise there is a t_ test here).

  python3 selftest_fill_game_work_pause.py     every check; exit 1 on any failure

A temp queue, a temp hold list and a temp pause file (RM_GAME_PAUSE_FILE, a list_dispatch.json with its game_work_pause
key) stand in for the real ones; no ssh, ledger or game is touched.
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
TMP = tempfile.mkdtemp(prefix="fill_game_pause_")
os.environ["TESTQ_QUEUE"] = os.path.join(TMP, "q")
os.environ["RIMFLOW_ITEMS"] = os.path.join(TMP, "items")
HOLDS = os.path.join(TMP, "mod_owner_hold.json")
with open(HOLDS, "w") as f:
    json.dump({"holds": []}, f)
os.environ["RM_OWNER_HOLD_FILE"] = HOLDS
os.environ.pop("RM_HOST_SWITCH_FILE", None)      # the host work switch is not this test's: it is not set
PAUSE = os.path.join(TMP, "list_dispatch.json")
os.environ["RM_GAME_PAUSE_FILE"] = PAUSE
NOW = 1795640000.0

import testq as T  # noqa: E402

FAILS = []


def check(ok, what):
    print("%s  %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def pause(on, advancing=("Pyrelands", "FlowWorks")):
    with open(PAUSE, "w") as f:
        json.dump({"game_work_pause": {"on": on, "reason": "one mod at a time (test)", "advancing_mods": list(advancing)}},
                  f)


def stub_rank():
    """What comes after the pause in fill_plan is not this test's: the ranking answers `pick`, and no stager or host-facts
    record holds the lane. A plan that reaches the ranking is a plan the pause passed."""
    T.fill_rank_declared = lambda mod, n, now, today=None: {"verdict": "pick", "pick": ["c1"], "rank": "fix",
                                                            "purpose": "guard", "row_items": {}, "dry": [], "blind": [],
                                                            "text": "would queue %s c1" % mod, "gone": []}
    T.companion_hold = lambda rev="origin/main": None
    T.facts_hold = lambda mod, now: None


def pause_refusal(j):
    """testq's pause door, or a FAIL row (never a crash) on a testq that has none."""
    f = getattr(T, "pause_refusal", None)
    return f(j) if f else {"text": "testq has no pause_refusal"}


def job(mod, by="BENCH", item="RIMMANDRAKE_X"):
    return {"id": "J1", "mod": mod, "selector": {"chains": ["chotrix"]}, "purpose": "guard", "requested_by": by,
            "lane": "stevedesktop", "item": item, "source_sha": "0123456789abcdef0123456789abcdef01234567"}


def quarantined(mod):
    """A done record of an item job that a machine fault window caught a minute ago: the fault-window rerun's input."""
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    return {"job": job(mod), "result": {"outcome": "INVALID", "started": iso(NOW - 120), "finished": iso(NOW - 60)}}


def pause_on():
    pause(True)
    T.ensure_dirs()
    p = T.fill_plan("Scarlands", 4, 200, now=NOW)
    check(p["verdict"] == "game_paused" and "game work is paused" in p["text"] and "Scarlands" in p["text"],
          "pause_on_fill_scarlands_refused: the pause refuses the fill plan of a mod that does not advance: %s"
          % p.get("text"))
    check("Pyrelands" in p["text"] and "FlowWorks" in p["text"], "  and the reason names the advancing mods")
    p = T.fill_plan("FlowWorks", 4, 200, now=NOW)
    check(p["verdict"] == "pick", "pause_on_fill_flowworks_passes: an advancing mod's fill plan passes: %s" % p.get("text"))
    check(T.hold_refusal(job("Pyrelands")) is None,
          "pause_on_submit_pyrelands_passes: a job that a pipeline run submits for an advancing mod passes")
    check(pause_refusal(job("Scarlands", by="Operations.canary")) is None, "an Ops job is not a test: never refused")
    import fault_monitor as FM
    check(FM.rerun_job(quarantined("Scarlands"), now=NOW) is None,
          "pause_on_rerun_scarlands_refused: the fault-window rerun queues no job of a mod that does not advance")
    check(FM.rerun_job(quarantined("FlowWorks"), now=NOW) is not None,
          "  and it queues the same rerun of an advancing mod (the refusal above is the pause's)")
    for f in os.listdir(T.q("pending")):    # the reruns queued above would make the lane busy for the checks below
        os.remove(T.q("pending", f))
    r = pause_refusal(job("Scarlands"))
    check(bool(r) and r.get("clause") == "game_work_pause" and "game work is paused" in r["text"],
          "  and its refusal record names the clause and the pause: %s" % (r or {}).get("text"))


def pause_off():
    pause(False)
    p = T.fill_plan("Scarlands", 4, 200, now=NOW)
    check(p["verdict"] == "pick", "pause_off_fill_scarlands_passes: with the pause off Scarlands fills as before: %s"
          % p.get("text"))
    os.remove(PAUSE)
    with open(PAUSE, "w") as f:
        json.dump({"other": 1}, f)
    p = T.fill_plan("Scarlands", 4, 200, now=NOW)
    check(p["verdict"] == "pick", "a settings file with no game_work_pause key is a pause that is off: %s" % p.get("text"))


def unreadable():
    with open(PAUSE, "w") as f:
        f.write("{ torn")
    for mod in ("Scarlands", "FlowWorks"):
        p = T.fill_plan(mod, 4, 200, now=NOW)
        check(p["verdict"] == "game_paused" and "could not look" in p["text"] and "list_dispatch.json" in p["text"],
              "pause_unreadable_admits_nothing: %s: an unreadable pause admits nothing, and says could not look with "
              "the cause: %s" % (mod, p.get("text")))
    with open(PAUSE, "w") as f:
        json.dump({"game_work_pause": {"on": True, "advancing_mods": "Pyrelands"}}, f)
    p = T.fill_plan("Pyrelands", 4, 200, now=NOW)
    check(p["verdict"] == "game_paused" and "could not look" in p["text"],
          "a malformed pause (advancing_mods not a list) is could not look too: %s" % p.get("text"))


def t_steward_reads_the_pause_as_settled():
    pause(True)
    import steward as ST
    ST.tick_timer_state = lambda: "active"     # the host's real timer is not this test's
    ls = ST.lane_state(NOW, mods=["Scarlands", "Greentide", "TheForge"])
    check(ls["state"] == "GAME_PAUSED" and ls["fault_at"] is None and ls["settled"],
          "steward_pause_settled_not_idle_empty: every mod refused by the pause is a settled state, never IDLE_EMPTY: %s"
          % {k: ls.get(k) for k in ("state", "fault_at", "settled", "reason")})
    with open(HOLDS, "w") as f:
        json.dump({"holds": [{"mod": "Greentide", "date": "2026-11-16", "said": "hold it"}]}, f)
    ls = ST.lane_state(NOW, mods=["Scarlands", "Greentide"])
    check(ls["state"] == "GAME_PAUSED" and ls["fault_at"] is None and ls["settled"],
          "a lane whose mods are each paused or on the owner's hold is settled too: %s" % ls.get("state"))
    with open(HOLDS, "w") as f:
        json.dump({"holds": []}, f)


def t_filler_obeys_the_game_work_pause():
    pause_on()
    pause_off()
    unreadable()


def main():
    stub_rank()
    t_filler_obeys_the_game_work_pause()
    t_steward_reads_the_pause_as_settled()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
