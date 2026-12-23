#!/usr/bin/env python3
"""selftest_idle_stop.py - a SteveDesktop game that no job uses is stopped after the idle time, and a game in use never is
(page design/specs/2026-11-25-steve-idle-game-stop/boundary.md; one t_ test per promise). A throwaway queue for each test;
the ssh call is a stub."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["TESTQ_QUEUE"] = tempfile.mkdtemp(prefix="idle_stop_")
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import schema as S  # noqa: E402
import testq as T  # noqa: E402

FAILS = []
T0 = 1_800_000_000.0


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def fresh():
    """-> (idle_stop, the list of sent commands, run): a new empty queue, and a stub ssh that records each command."""
    T.QHOME = tempfile.mkdtemp(prefix="idle_stop_")
    T.ensure_dirs()
    import idle_stop as I
    sent = []

    def run(_T, cmd):
        sent.append(cmd)
        return (2, "REFUSED: BENCH holds the bridge") if os.environ.get("IDLE_MOCK") == "REFUSE" else (0, "stopped (graceful)")
    os.environ.pop("IDLE_MOCK", None)
    return I, sent, run


def put(state, rec, name):
    with open(T.q(state, name + ".json"), "w") as f:
        json.dump(rec, f)


def t_a_game_in_use_is_never_stopped():
    I, sent, run = fresh()
    job = S.make_job("Mock", {"rows": ["r1"]}, "commission", "BENCH", "a" * 40)
    put("running", {"job": job, "host": T.STEVE, "attempt": job["id"] + ".a1"}, job["id"])
    for dt in (0, I.IDLE_STOP_S + 60, 3 * I.IDLE_STOP_S):
        I.step(T, now=T0 + dt, run=run)
    check(not any(T.REMOTE_RUNNER + " &&" in c for c in sent),
          "a-game-in-use-is-never-stopped: Steve1 runs a job, no down to Steve1 %s" % sent)
    os.remove(T.q("running", job["id"] + ".json"))
    pend = S.make_job("Mock", {"rows": ["r1"]}, "commission", "BENCH", "a" * 40)
    put("pending", pend, pend["id"])
    del sent[:]
    for dt in (4 * I.IDLE_STOP_S, 6 * I.IDLE_STOP_S):
        I.step(T, now=T0 + dt, run=run)
    check(sent == [], "a-game-in-use-is-never-stopped: a ready pending job keeps both games up %s" % sent)

    I, sent, run = fresh()
    I.step(T, now=T0, run=run)
    put("running", {"job": job, "host": T.STEVE, "attempt": job["id"] + ".a1"}, job["id"])
    started = T0 + I.IDLE_STOP_S + 1
    I.step(T, now=started, run=run)
    os.remove(T.q("running", job["id"] + ".json"))
    sent.clear()
    finished = started + 60
    prefix = "cd %s &&" % T.REMOTE_RUNNER
    I.step(T, now=finished, run=run)
    I.step(T, now=finished + I.IDLE_STOP_S - 1, run=run)
    check(not any(c.startswith(prefix) for c in sent),
          "a running job clears Steve1's idle clock, giving it the full idle interval after the job")
    sent.clear()
    I.step(T, now=finished + I.IDLE_STOP_S, run=run)
    check(any(c.startswith(prefix) for c in sent), "Steve1 stops when the new idle interval expires")


def t_an_idle_game_is_stopped_after_the_idle_time():
    I, sent, run = fresh()
    I.step(T, now=T0, run=run)
    I.step(T, now=T0 + I.IDLE_STOP_S - 60, run=run)
    check(sent == [], "an-idle-game-is-stopped-after-the-idle-time: nothing before the idle time %s" % sent)
    I.step(T, now=T0 + I.IDLE_STOP_S + 1, run=run)
    s1 = [c for c in sent if c.startswith("cd %s &&" % T.REMOTE_RUNNER)]
    s2 = [c for c in sent if c.startswith("cd %s &&" % T.REMOTE_RUNNER_B)]
    check(len(s1) == 1 and len(s2) == 1 and all(c.endswith("infrastructure/stevedesktop/rw_game.sh down") for c in sent)
          and T.STEVE2_PREFIX in s2[0] and T.STEVE2_PREFIX not in s1[0],
          "an-idle-game-is-stopped-after-the-idle-time: one down per game, Steve2 through its own clone and instance %s"
          % sent)
    I.step(T, now=T0 + I.IDLE_STOP_S + 120, run=run)
    check(len(sent) == len(T.STEVE_HOSTS),
          "an-idle-game-is-stopped-after-the-idle-time: once per game, then a new idle clock %s" % len(sent))


def t_a_refused_stop_waits_and_is_named():
    I, sent, run = fresh()
    os.environ["IDLE_MOCK"] = "REFUSE"
    I.step(T, now=T0, run=run)
    t2 = T0 + I.IDLE_STOP_S + 1
    I.step(T, now=t2, run=run)
    n = len(sent)
    I.step(T, now=t2 + 60, run=run)
    I.step(T, now=t2 + I.RETRY_S - 60, run=run)
    g = len(T.STEVE_HOSTS)          # one ask per Steve game
    check(n == g and len(sent) == g, "a-refused-stop-waits-and-is-named: no second ask before RETRY_S %s %s" % (n, len(sent)))
    I.step(T, now=t2 + I.RETRY_S + 1, run=run)
    check(len(sent) == 2 * g, "a-refused-stop-waits-and-is-named: asked again after RETRY_S %s" % len(sent))
    log = open(T.q("tick.log")).read() if os.path.exists(T.q("tick.log")) else ""
    check("BENCH holds the bridge" in log, "a-refused-stop-waits-and-is-named: the refusal's words are in the tick log")
    os.environ.pop("IDLE_MOCK", None)


def t_the_next_job_starts_the_game():
    """No code of idle_stop's: the worker's load starts a game that is down, and the tick runs the stop after admission."""
    worker = open(os.path.join(HERE, "..", "..", "..", "..", "infrastructure", "stevedesktop", "worker.py")).read()
    check('"%s init && %s up --wait" % (GAME, GAME)' in worker,
          "the-next-job-starts-the-game: the worker's load is `rw_game.sh init && up --wait`")
    src = open(os.path.join(HERE, "testq.py")).read()
    tick = src[src.index("def cmd_tick("):src.index("GAME_NAMES = ")]
    check("admit(" in tick and "idle_stop" in tick and tick.index("idle_stop") > tick.rindex("admit("),
          "the-next-job-starts-the-game: the tick runs the idle stop after this tick's admission")


def t_the_lanes_own_guard_does_not_refuse_its_stop():
    """The real `rw_game.sh down` on a fake machine (fake_two_games), sent as the idle stop sends it: no RW_GAME_GUARDED,
    so the script takes its own RUNNER guard and stops under it. Measured 2026-11-26: that guard read as another seat's
    live hold, 7 refusals and 0 stops in tick.log. A foil first: a job's live guard on the game still refuses the stop."""
    import subprocess
    sys.path.insert(0, os.path.dirname(HERE))
    import fake_two_games as F
    I, _sent, _run = fresh()
    w = F.World(F.REPO)
    sh = os.path.join(w.repo, "infrastructure", "stevedesktop", "rw_game.sh")
    lock_b = os.path.join(w.root, "b", "DRIVER_LOCK.json")

    def run(_T, _cmd):
        if T.REMOTE_RUNNER_B not in _cmd:
            return 0, "already stopped"          # Steve1: no game on this fake machine
        import time_budget
        r = w.run([sh, "down"], instance="b", timeout=time_budget.CALL_S)
        return r.returncode, (r.stdout + r.stderr).strip()
    try:
        b = w.start_b()
        holder = subprocess.Popen([sys.executable, os.path.join(w.repo, "src", "RimMandrake", "rimflow", "host_guard.py"),
                                   "run", "--seat", "RUNNER", "--for", "a job drives b", "--", "sleep", "120"],
                                  env=dict(w.env, RM_GAME_INSTANCE="b", RIMFLOW_DRIVER_LOCK=lock_b),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(200):
                if os.path.exists(lock_b):
                    break
                F.time.sleep(0.05)
            rc, text = run(T, T.REMOTE_RUNNER_B)
            check(rc == 75 and F.alive(b) and w.kills() == [],
                  "the-lanes-own-guard-does-not-refuse-its-stop: foil, a job's guard on the game refuses, it lives: %s %s"
                  % (rc, text[-200:]))
        finally:
            holder.kill()
            holder.wait()
        I.step(T, now=T0, run=run)
        out = I.step(T, now=T0 + I.IDLE_STOP_S + 1, run=run)
        check(out.get(T.STEVE2) == "stopped" and F.wait_dead(b) and w.kills() == ["taskkill /PID %d" % b],
              "the-lanes-own-guard-does-not-refuse-its-stop: an idle game, no job, no other holder: stopped %s %s"
              % (out, w.kills()))
    finally:
        w.close()


def t_a_swollen_game_is_looked_at_every_five_minutes_and_named():
    I, _sent, _run = fresh()
    asked = []
    answer = {"games": [{"game": "Steve1", "pid": 4, "private_gb": 23.9, "over": True, "holder": "BENCH holds it", "act": "held"},
                        {"game": "Steve2", "pid": 5, "private_gb": 17.0, "over": True, "holder": None, "act": "stopped"}]}

    def run(_T, cmd):
        asked.append(cmd)
        return 0, "a warning line\n" + json.dumps(answer)
    rec = I.size_step(T, now=T0, run=run)
    check(asked[0].startswith("cd ~/rm/dispatch && "), "the look runs in the clone a timer keeps current, never in a lane "
          "runner, which stands still while no job runs (7 days, runner_c, 2026-12-22): %s" % asked)
    check(len(asked) == 1 and "game_instance.py sizes --over 16 --stop-free" in asked[0] and rec["games"] == answer["games"]
          and T.read_json(T.q("steve_game_sizes.json"))["games"] == answer["games"],
          "a-swollen-game-is-looked-at: one ask over ssh, its answer kept %s" % asked)
    log = open(T.q("tick.log")).read()
    check("Steve2 swollen at 17.0 GB" in log and "Steve1" not in log,
          "a-swollen-game-is-looked-at: a stop is logged, a held game is not called stopped: %s" % log)
    check(I.size_step(T, now=T0 + I.SIZE_EVERY_S - 1, run=run) is None and len(asked) == 1,
          "a-swollen-game-is-looked-at: no second ask inside SIZE_EVERY_S")
    rec = I.size_step(T, now=T0 + I.SIZE_EVERY_S, run=lambda _T, _c: (2, "BLIND: the process list did not answer"))
    check("games" not in rec and "BLIND" in rec["error"], "a-failed-look-is-written-with-its-cause, never as no game %s" % rec)
    src = open(os.path.join(HERE, "testq.py")).read()
    tick = src[src.index("def cmd_tick("):src.index("GAME_NAMES = ")]
    check("idle_stop.size_step(" in tick and tick.index("idle_stop.size_step(") > tick.index("games_reading()"),
          "a-swollen-game-is-looked-at: cmd_tick runs idle_stop.size_step after games_reading")


def sizes_look(holder, **k):
    """game_instance.sizes over two games of 23.9 GB and 3.5 GB private, with the process list, the sizes, the holder and
    the stop replaced. -> ([act of each], [the stops that were sent])."""
    import game_instance as G
    import idle_stop
    keep, stops = G.games, []
    G.games = lambda: [{"instance": "a", "pid": 11, "start": 1.0}, {"instance": "c", "pid": 13, "start": 3.0}]
    try:
        rows = G.sizes(over=idle_stop.SWOLLEN_GB, sizer=lambda pids: {11: 23.9, 13: 3.5}, holder=holder,
                       stopper=lambda pid, **kw: stops.append((pid, kw.get("expected_start"))) or (0, "stopped"), **k)
    finally:
        G.games = keep
    return [r["act"] for r in rows], stops


def t_a_held_swollen_game_is_reported_never_ended():
    got = sizes_look(lambda g: "a run holds it", stop_free=True)
    check(got == (["held", None], []), "a held game of 23.9 GB is reported as held and no stop is sent: %s" % (got,))


def t_a_free_swollen_game_is_ended():
    import game_instance as G
    import idle_stop
    got = sizes_look(lambda g: None, stop_free=True)
    check(got == (["stopped", None], [(11, 1.0)]), "a free game of 23.9 GB is stopped, pinned to the measured process: %s" % (got,))
    got = sizes_look(lambda g: None)
    check(got == (["free", None], []), "without --stop-free nothing is stopped: %s" % (got,))
    got = sizes_look(lambda g: "UNMEASURED: holder could not be read", stop_free=True)
    check(got == (["held", None], []), "a game whose holder reads UNMEASURED is not ended: %s" % (got,))
    stops = []

    def blind_holder(_g):
        raise G.Blind("cannot read holder")
    keep = G.games
    G.games = lambda: [{"instance": "a", "pid": 11, "start": 1.0}, {"instance": "c", "pid": 13, "start": 3.0}]
    try:
        try:
            G.sizes(over=idle_stop.SWOLLEN_GB, stop_free=True, sizer=lambda pids: {11: 23.9, 13: 3.5}, holder=blind_holder,
                    stopper=lambda pid, **kw: stops.append((pid, kw.get("expected_start"))) or (0, "stopped"))
            check(False, "a holder read that raises Blind ends nothing")
        except G.Blind:
            check(stops == [], "a holder read that raises Blind ends nothing: %s" % (stops,))
    finally:
        G.games = keep


def main():
    for t in (t_a_held_swollen_game_is_reported_never_ended, t_a_free_swollen_game_is_ended,
              t_a_swollen_game_is_looked_at_every_five_minutes_and_named, t_a_game_in_use_is_never_stopped, t_an_idle_game_is_stopped_after_the_idle_time,
              t_a_refused_stop_waits_and_is_named, t_the_next_job_starts_the_game,
              t_the_lanes_own_guard_does_not_refuse_its_stop):
        t()
    print("FAIL %d" % len(FAILS) if FAILS else "PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
