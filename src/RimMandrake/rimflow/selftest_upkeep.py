#!/usr/bin/env python3
"""selftest for upkeep.py: one check per upkeep_* promise of design/specs/2026-12-27-stop-idle-machinery/boundary.md.
Offline: stand-in acts, a temporary folder; no live clone, store or timer."""
import json
import os
import sys
import tempfile
from unittest.mock import patch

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
            ("pipe_offs_lifted", lambda now: (None, "store locked")), ("guardian_games", lambda now: (ran.append("pauses") or [], None))]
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


def t_upkeep_a_refused_fetch_with_a_recent_ref_is_unmeasured(d):
    import clone_level as CL

    reflog = os.path.join(d, "logs", "refs", "remotes", "origin", "main")
    os.makedirs(os.path.dirname(reflog))
    with open(reflog, "w"):
        pass

    def git(argv, **kwargs):
        answers = {"fetch": (1, "", "origin unavailable"), "rev-parse": (0, d, ""), "rev-list": (0, "0 0", "")}
        return CL.subprocess.CompletedProcess(argv, *answers[argv[3]])

    with patch.object(CL.subprocess, "run", side_effect=git):
        got = CL.clone_counts(d)
    check(got[0] is None and "origin unavailable" in str(got[1]),
          "a failed fetch is unmeasured even with a recent cached ref: %s" % (got,))


def t_upkeep_starts_the_pages_pass_apart(d):
    ran = []
    start = lambda *a: ran.append(a) or True        # noqa: E731
    got = [U.review_pages(t, d, start)[0] for t in (1000.0, 1136.0, 1272.0)]
    check(got == [["pass started"], None, ["pass started"]] and len(ran) == 2, "the pages pass starts each 5 minutes: %s" % got)
    check(os.path.isfile(os.path.join(HERE, ran[0][1])) and ran[0][2:] == ("run", "--apply"), "it is review_pages.py: %s" % (ran[0],))


def t_upkeep_does_the_live_acts(d):
    """The names that the metronome's phase must do; the two ticks they came from are retired."""
    names = [n for n, _ in U.live_acts("/x")]
    check(names == ["clone_sync", "temporary_stops_lifted", "pipe_offs_lifted", "guardian_games",
                     "queued_launches", "finished_tickets", "host_memory", "review_pages"], "the live acts: %s" % names)
    here = os.path.join(HERE, "..", "Utils", "systemd")
    argv = json.load(open(os.path.join(here, "metronome_phases.json"), encoding="utf-8"))["phases"]["chores"]["argv"]
    check("src/RimMandrake/rimflow/upkeep.py" in argv and argv[-1] == "run", "the metronome's chores phase runs them: %s" % argv)


def t_upkeep_each_live_act_reaches_its_own_program(d):
    import clone_level as CL
    import pipe_off_end as POE
    import temporary_stop as TS

    reached = []

    def stand_in(tag, answer):
        return lambda *a, **k: reached.append(tag) or answer

    targets = [("clone_sync", CL, "sync_clone", "level"), ("temporary_stops_lifted", TS, "safe_sweep", ([], None)),
               ("pipe_offs_lifted", POE, "safe_sweep", ([], None))]
    targets += [(n, U, n, (None, None)) for n in ("guardian_games", "queued_launches", "finished_tickets", "host_memory",
                                                  "review_pages")]
    patches = [patch.object(mod, fn, stand_in(name, answer)) for name, mod, fn, answer in targets]
    for p in patches:
        p.start()
    try:
        for name, call in U.live_acts("/x"):
            del reached[:]
            call(1000.0)
            check(reached == [name], "the live act %s reaches its own program: %s" % (name, reached))
    finally:
        for p in reversed(patches):
            p.stop()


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
    _, cause = U.guardian_games(1800.0, d, lambda cmd: (0, "a warning line"))
    with open(os.path.join(d, "guardian_games.json"), encoding="utf-8") as f:
        rec = json.load(f)
    check("a warning line" in (cause or "") and rec.get("error") == cause and "games" not in rec,
          "an answer with no game list is a fault, even at exit 0: %s" % rec)


def t_upkeep_rejects_game_output_from_a_failed_call(d):
    payload = '{"games": []}'
    _, cause = U.guardian_games(1000.0, d, lambda cmd: (255, payload))
    with open(os.path.join(d, "guardian_games.json"), encoding="utf-8") as f:
        rec = json.load(f)
    check("255" in (cause or "") and payload in (cause or "") and "games" not in rec and rec.get("error") == cause,
          "a failed call with valid JSON records the exit and output as a fault: %s" % rec)


def t_a_held_timer_stays_off(d):
    """timers_guard.keep_held; the whole selftest of the guard is selftest_timers_guard.py."""
    sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
    import selftest_timers_guard as G
    G.keeps_held_timers_off()
    check(not G.FAILS, "a held timer that something started is put off again: %s" % G.FAILS)


def t_upkeep_starts_what_waits(d):
    began = []

    def start(*a):
        began.append(a)
        return len(began) < 3
    check(U.queued_launches(1000.0, d, [], start) == (None, None) and not began, "an empty hand queue starts nothing")
    check(U.queued_launches(1000.0, d, ["e"], start)[0] == ["1 waiting; drain started"], "a waiting launch starts the drain")
    check(U.queued_launches(1060.0, d, ["e"], start) == (None, None), "no second drain within the interval")
    again = []
    U.queued_launches(1121.0, d, ["e"], lambda *a: again.append(a) or True)
    check(len(again) == 1, "a launch that still waits after 2 minutes starts the drain again: %s" % again)
    check(U.TICKETS_EVERY_S == 3600, "a pass over the tickets starts each hour: %s s" % U.TICKETS_EVERY_S)
    U.finished_tickets(1000.0, d, start)
    check(U.finished_tickets(1000.0 + U.TICKETS_EVERY_S - 1, d, start) == (None, None), "no second ticket pass within the hour")
    check(U.finished_tickets(1000.0 + U.TICKETS_EVERY_S, d, start)[0] == ["pass still runs"], "a pass that still runs is said")
    check([a[1:] for a in began[:2]] == [("hand_queue.py", "drain", "--apply"), ("ticket_close.py", "run", "--apply")],
          "the two programs that start: %s" % began)

    class R:
        returncode, stdout, stderr = 1, "", "Failed to start transient service unit: Unit x.service was already loaded"
    check(U.start_unit("x", "y.py", runner=lambda *a, **k: R) is False, "a unit that still runs is not a fault")
    R.stderr = "no bus"
    try:
        U.start_unit("x", "y.py", runner=lambda *a, **k: R)
        check(False, "a start that failed is a fault")
    except OSError as e:
        check("no bus" in str(e), "a start that failed is a fault with its cause")


def main():
    for t in (t_upkeep_one_fault_never_costs_the_others, t_the_clone_clock_is_kept_between_passes, t_upkeep_a_blind_clone_is_unmeasured,
              t_upkeep_a_refused_fetch_with_a_recent_ref_is_unmeasured, t_upkeep_does_the_live_acts, t_upkeep_starts_the_pages_pass_apart,
              t_upkeep_each_live_act_reaches_its_own_program,
              t_upkeep_stops_an_idle_or_swollen_game, t_upkeep_rejects_game_output_from_a_failed_call, t_a_held_timer_stays_off,
              t_upkeep_starts_what_waits):
        with tempfile.TemporaryDirectory(prefix="selftest_upkeep_") as d:
            t(d)
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
