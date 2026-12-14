#!/usr/bin/env python3
"""selftest_testq_steve3.py - the SteveDesktop lane drives Steve3 beside Steve1 and Steve2, offline.

Page: design/specs/2026-11-23-steve-two-games-lane/boundary.md (Design Version 0.2.0, the Steve3 promises). One test per
promise, each named after it. The rig is selftest_testq_steve2.py's (temp queue, a fake ssh that runs the REAL worker.py
locally, a mock modcheck), with a third worker home and driver lock for Steve3.
Item: RIMMANDRAKE_ADD_STEVE3_AND_MEASURE_HELD_GAME_USE.
"""
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_testq_steve2 as S2  # noqa: E402

check = S2.check


class Rig3(S2.Rig):
    def __init__(self, tmp):
        super().__init__(tmp)
        os.makedirs(self.p("home_c"))
        self.env.update(
            TESTQ_REMOTE_RUNNER_C=S2.REPO,
            TESTQ_STEVE3_PREFIX="export TESTQ_HOME=%s TESTQ_WORKER_HOST=stevedesktop.c RIMFLOW_DRIVER_LOCK=%s && " % (
                self.p("home_c"), self.p("LOCK_C.json")))

    def reset(self):
        super().reset()
        for f in ("steve3.on", "steve3.stop", "stevedesktop.c_paused.json", "stevedesktop.c_train.json"):
            if os.path.exists(self.p("queue", f)):
                os.remove(self.p("queue", f))


def hosts_running(r, jobs):
    return sorted((r.rec(x).get("host") or "stevedesktop") for x in jobs if r.where(x) == "running")


def t_steve3_is_a_named_game(r):
    got = r.py("import os, sys; sys.path.insert(0, %r)\n"
               "import game_names, game_lock, testq\n"
               "print(json.dumps([game_names.key('Steve3'), game_names.show_key('stevedesktop.c'),\n"
               "  list(game_lock.REMOTE_GAMES), testq.GAME_NAMES.get('stevedesktop.c'), list(testq.STEVE_HOSTS)]))"
               % os.path.join(S2.REPO, "src", "RimMandrake", "rimflow"))
    ok = isinstance(got, list) and got[0] == "stevedesktop.c" and got[1] == "Steve3" and "stevedesktop.c" in got[2] \
        and got[3] == "Steve3" and got[4] == ["stevedesktop", "stevedesktop.b", "stevedesktop.c"]
    check(ok, "steve3-is-a-named-game: Steve3 <-> stevedesktop.c in game_names, game_lock and the lane (%s)" % (got,))


def t_steve3_off_by_default(r):
    subprocess.run(["rm", "-rf", r.p("home_c")])      # an earlier test's drain (with steve3.on) may have made it
    os.makedirs(r.p("home_c"))
    open(r.p("queue", "steve2.on"), "w").close()
    jobs = [r.job(), r.job(), r.job()]
    r.tq("tick")
    hosts = hosts_running(r, jobs)
    check(hosts == ["stevedesktop", "stevedesktop.b"],
          "steve3-off-by-default: no steve3.on -> two jobs admitted, none to Steve3 (%s)" % hosts)
    check(not os.path.isdir(r.p("home_c", "attempts")), "steve3-off-by-default: Steve3's worker home was never touched")
    r.reset()


def t_three_jobs_run_at_once_one_per_game(r):
    open(r.p("queue", "steve2.on"), "w").close()
    open(r.p("queue", "steve3.on"), "w").close()
    jobs = [r.job(), r.job(), r.job()]
    r.tq("tick")
    hosts = hosts_running(r, jobs)
    check(hosts == ["stevedesktop", "stevedesktop.b", "stevedesktop.c"],
          "three-jobs-run-at-once-one-per-game: one tick admits one job per game (%s)" % hosts)
    time.sleep(1.5)
    alive = [r.alive(h) for h in ("home_a", "home_b", "home_c")]
    check([len(a) for a in alive] == [1, 1, 1],
          "three-jobs-run-at-once-one-per-game: three attempts alive at the same time (%s)" % alive)
    games = json.load(open(r.p("queue", "steve_games.json")))
    check(sorted(games.get("games", {})) == ["Steve1", "Steve2", "Steve3"] and games.get("both_busy") is True,
          "three-jobs-run-at-once-one-per-game: steve_games.json reads Steve3 as the others (%s)" % games.get("games"))
    r.drain()
    done = [r.rec(x) for x in jobs if r.where(x) == "done"]
    rh = sorted(d["result"].get("host") for d in done)
    check(rh == ["stevedesktop", "stevedesktop.b", "stevedesktop.c"],
          "three-jobs-run-at-once-one-per-game: each result lands in done/ with its own host (%s)" % rh)
    r.reset()


def t_steve3_stop_file_wins(r):
    open(r.p("queue", "steve3.on"), "w").close()
    open(r.p("queue", "steve3.stop"), "w").close()
    jobs = [r.job(), r.job()]
    r.tq("tick")
    check("stevedesktop.c" not in hosts_running(r, jobs),
          "steve3-stop-file-wins: no admission to Steve3 under steve3.stop (%s)" % hosts_running(r, jobs))
    r.reset()


def t_steve3_command_carries_its_game(r):
    got = r.py("import testq, idle_stop; print(json.dumps([testq.remote_cmd(['status'], testq.STEVE3), "
               "idle_stop.down_cmd(testq, testq.STEVE3)]))", TESTQ_STEVE3_PREFIX=None, TESTQ_REMOTE_RUNNER_C=None,
               TESTQ_STEVE3_HOME=None)
    c, down = got if isinstance(got, list) else ("", "")
    check(c.startswith("cd ~/rm/runner_c && ") and "game_instance.py env c) && eval" in c
          and "TESTQ_HOME=/mnt/d/RimTest/testq.c" in c and "TESTQ_WORKER_HOST=stevedesktop.c" in c
          and "TESTQ_COMPANION_INBOX=/mnt/d/RimTest/testq/companion" in c,
          "steve3-command-carries-its-game: runner_c, env c fail-closed, its own home and host (%s)" % c)
    check(down.startswith("cd ~/rm/runner_c && ") and "game_instance.py env c) && eval" in down
          and down.endswith("rw_game.sh down"),
          "steve3-command-carries-its-game: the idle stop stops Steve3's own game (%s)" % down)


def t_site_saves_reach_steve3(r):
    open(r.p("queue", "steve3.on"), "w").close()
    got = r.py("import testq; print(json.dumps(testq.site_stage_argv()))")
    check(isinstance(got, list) and "/mnt/d/ClaudeWork/rimmandrake/instances/c/Saves" in got
          and "/mnt/d/ClaudeWork/rimmandrake/instances/b/Saves" not in got,
          "site-saves-reach-steve3: the tick's copy names Steve3's Saves while steve3.on (%s)" % got)
    r.reset()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        r = Rig3(tmp)
        for t in (t_steve3_is_a_named_game, t_steve3_command_carries_its_game, t_site_saves_reach_steve3,
                  t_steve3_off_by_default, t_steve3_stop_file_wins, t_three_jobs_run_at_once_one_per_game):
            try:
                t(r)
            except Exception as e:  # noqa: BLE001 - one broken test is a FAIL, the rest still run
                check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("%d FAIL" % len(S2.FAILS) if S2.FAILS else "ALL OK")
    return 1 if S2.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
