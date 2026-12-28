#!/usr/bin/env python3
"""selftest for upkeep.py: one check per upkeep_* promise of design/specs/2026-12-27-stop-idle-machinery/boundary.md.
Offline: stand-in acts, a temporary folder; no live clone, store or timer."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import upkeep as U  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def boom(now):
    raise OSError("disk gone")


def level(st, now):
    st["seen"] = st.get("seen", 0) + 1
    return {"measured": True, "behind": 0, "behind_min": 0.0, "level_pac": "now", "n": st["seen"]}


def t_upkeep_one_fault_never_costs_the_others(d):
    ran = []
    acts = [("clone_sync", boom), ("temporary_stops_lifted", lambda now: (ran.append("stops") or ["mod:X (act 1)"], None)),
            ("pipe_offs_lifted", lambda now: (None, "store locked")), ("pauses_ended", lambda now: (ran.append("pauses") or [], None))]
    rd = U.run("/x", acts, level, now=100.0, d=d)
    check(ran == ["stops", "pauses"], "each act runs although the one before failed: %s" % ran)
    check(rd["faults"] == {"clone_sync": "OSError: disk gone", "pipe_offs_lifted": "store locked"},
          "each fault is named with its cause: %s" % rd["faults"])
    check(json.load(open(os.path.join(d, "reading.json")))["temporary_stops_lifted"] == ["mod:X (act 1)"],
          "the reading on disk holds what the pass did")


def t_the_clone_clock_is_kept_between_passes(d):
    for want in (1, 2):
        rd = U.run("/x", [], level, now=200.0 + want, d=d)
        check(rd["clone"]["n"] == want and not rd["faults"], "pass %d reads the state that the last pass wrote" % want)
    with open(os.path.join(d, "state.json"), "w") as f:
        f.write("{")
    rd = U.run("/x", [], level, now=300.0, d=d)
    check(rd["clone"]["n"] == 1 and "state" in rd["faults"], "a torn state is said, and the clock starts again")


def t_upkeep_a_blind_clone_is_unmeasured(d):
    rd = U.run("/x", [], lambda st, now: boom(now), now=1.0, d=d)
    check(rd["clone"]["measured"] is False and "disk gone" in rd["faults"]["clone"], "a clone that cannot be read is unmeasured, never level")


def t_upkeep_does_the_live_acts(d):
    """The names that the metronome's phase must do; the two ticks they came from are retired."""
    names = [n for n, _ in U.live_acts("/x")]
    check(names == ["clone_sync", "temporary_stops_lifted", "pipe_offs_lifted", "pauses_ended", "guardian_games"], "the live acts: %s" % names)
    here = os.path.join(HERE, "..", "Utils", "systemd")
    argv = json.load(open(os.path.join(here, "metronome_phases.json"), encoding="utf-8"))["phases"]["chores"]["argv"]
    check("src/RimMandrake/rimflow/upkeep.py" in argv and argv[-1] == "run", "the metronome's chores phase runs them: %s" % argv)


def t_upkeep_stops_an_idle_or_swollen_game(d):
    asked = []

    def ssh(cmd):
        asked.append(cmd)
        return 0, 'a warning line\n{"games": [{"game": "Steve1", "private_gb": 3.5, "act": "stopped", "free_min": 31.0}, ' \
                  '{"game": "Steve2", "private_gb": 4.0, "act": null, "free_min": null}]}'
    got = U.guardian_games(1000.0, d, ssh)
    check(got == (["Steve1: stopped (3.5 GB, free 31.0 min)"], None), "a stopped game is said: %s" % (got,))
    check("--idle-min 30" in asked[0] and "--over 16" in asked[0] and "--stop-free" in asked[0], "the look asks for both stops")
    check(U.guardian_games(1100.0, d, ssh) == (None, None) and len(asked) == 1, "between two looks nothing is asked")
    got = U.guardian_games(1400.0, d, lambda cmd: (255, "ssh: no route"))
    rec = json.load(open(os.path.join(d, "guardian_games.json")))
    check("no route" in (got[1] or "") and "games" not in rec and "no route" in rec["error"],
          "a look that failed is a fault with its cause, never an empty list of games")


def t_a_held_timer_stays_off(d):
    """timers_guard.keep_held; the whole selftest of the guard is selftest_timers_guard.py."""
    sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
    import selftest_timers_guard as G
    G.keeps_held_timers_off()
    check(not G.FAILS, "a held timer that something started is put off again: %s" % G.FAILS)


def main():
    for t in (t_upkeep_one_fault_never_costs_the_others, t_the_clone_clock_is_kept_between_passes, t_upkeep_a_blind_clone_is_unmeasured,
              t_upkeep_does_the_live_acts, t_upkeep_stops_an_idle_or_swollen_game, t_a_held_timer_stays_off):
        with tempfile.TemporaryDirectory(prefix="selftest_upkeep_") as d:
            t(d)
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
