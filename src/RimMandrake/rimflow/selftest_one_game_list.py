#!/usr/bin/env python3
"""Every program that lists Guardian's games reads them from game_names.GAMES (Steve4, 2026-12-22).

Danger guarded: a game that one program does not know is a game whose hold, wait, screenshots or saves nobody reads.
Steve3 (2026-12-13) was typed into 14 programs by hand and three were missed: the fleet board called the lock list broken
(3c48de81387), `query all` left Steve3 out in a detached shell, and a refusal named two games (53c369b6762).

Each test loops over the registry's own list, so the next game needs one line in GAMES and no change here.
Run: python3 src/RimMandrake/rimflow/selftest_one_game_list.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for p in (HERE, UTILS, os.path.join(UTILS, "testq")):
    if p not in sys.path:
        sys.path.append(p)
os.environ.pop("RM_GAME_INSTANCES", None)
import game_names as GN  # noqa: E402

M = "stevedesktop"
GAMES = [(n, k, l) for n, k, m, l in GN.GAMES if m == M]
FAILS = []


def check(ok, msg, got=""):
    print(("ok    " if ok else "FAIL  ") + msg + ("" if ok else " -- got %s" % (got,)))
    if not ok:
        FAILS.append(msg)


def t_steve4_is_a_named_game():
    check(("Steve4", "stevedesktop.d", "d") in GAMES, "steve4-is-a-named-game: Steve4 is stevedesktop.d, letter d", GAMES)
    import game_lock
    import game_instance
    check("stevedesktop.d" in game_lock.REMOTE_GAMES, "game_lock.REMOTE_GAMES holds Steve4", game_lock.REMOTE_GAMES)
    check(game_instance.port("d") == 5177, "Steve4's bridge port is 5177", game_instance.port("d"))
    check(GN.name_text("game d is held", M) == "Steve4 is held", "a message's 'game d' reads Steve4", GN.name_text("game d is held", M))


def t_the_lane_has_a_row_for_every_game():
    import testq as T
    check(list(T.STEVE_HOSTS) == [k for _n, k, _l in GAMES], "testq.STEVE_HOSTS is the registry's list", T.STEVE_HOSTS)
    check([T.GAME_NAMES.get(k) for _n, k, _l in GAMES] == [n for n, _k, _l in GAMES], "testq.GAME_NAMES names each", T.GAME_NAMES)
    runners = [T.game_runner(k)[0] for _n, k, _l in GAMES]
    homes = [T.EXTRA_GAMES[k]["home"] for _n, k, l in GAMES if l != "a"]
    check(len(set(runners)) == len(runners) and len(set(homes)) == len(homes), "each game has its own clone and worker home",
          (runners, homes))
    import run_host
    check(["~/" + c for c in run_host.LANE_CLONES] == runners, "run_host.LANE_CLONES is the lane's clones", run_host.LANE_CLONES)


def t_the_watchers_read_every_game():
    import ops_watch as OW
    keys = tuple(k for _n, k, _l in GAMES)
    check(tuple(OW.STEVE_HOLD_GAMES) == keys, "ops_watch.STEVE_HOLD_GAMES is the registry's list", OW.STEVE_HOLD_GAMES)
    import json
    rows = [{"game": l, "waiting": []} for _n, _k, l in GAMES]
    late = {"game": GAMES[-1][2], "waiting": [{"since": "2026-12-22T10:00:00Z", "purpose": "last game's waiter"}]}
    now = OW.epoch("2026-12-22T12:00:00Z")
    r = OW.c_steve_waits(now, {OW.STEVE_WAIT_FRAME: json.dumps({"games": rows[:-1] + [late]})})[OW.STEVE_WAIT_KEY]
    check(r.get("v") == 120.0, "a 120 min waiter of the last game is read", r)
    r = OW.c_steve_waits(now, {OW.STEVE_WAIT_FRAME: json.dumps({"games": rows[:-1]})})[OW.STEVE_WAIT_KEY]
    check(r.get("m") == "UNMEASURED", "an answer without the last game reads UNMEASURED, never 0", r)


def t_the_name_readers_know_every_game():
    import control_snapshot
    import filing_gate
    import host_work_switch as H
    import router_sim
    import visit_rows
    for n, k, _l in GAMES:
        check(H.known(n) and H.host_key(n) == M, "host_work_switch knows %s" % n)
        check(visit_rows.game_of({"host": k}) == n, "visit_rows names %s" % n, visit_rows.game_of({"host": k}))
        check(filing_gate._HELD_GAME.search("no free %s" % n) is not None, "filing_gate reads 'no free %s' as a held game" % n)
        old = os.environ.get("RM_HOST")
        os.environ["RM_HOST"] = n
        try:
            check(control_snapshot.is_stevedesktop(), "control_snapshot reads RM_HOST=%s as Guardian" % n)
        finally:
            os.environ.pop("RM_HOST") if old is None else os.environ.__setitem__("RM_HOST", old)
    check(set(router_sim.Simulation().games) == {g[0] for g in GN.GAMES}, "router_sim holds every game", router_sim.Simulation().games)


def t_the_host_probe_reads_every_game():
    """host_facts.PROBE runs on Guardian: run it here over a fake instances root with every game's folder."""
    import json
    import subprocess
    import tempfile
    import host_facts
    with tempfile.TemporaryDirectory() as d:
        steam = os.path.join(d, "steam", "common", "RimWorld")
        for root, data in [(steam, os.path.join(d, "ud"))] + [
                (os.path.join(d, "inst", l, "game"), os.path.join(d, "inst", l)) for _n, _k, l in GAMES if l != "a"]:
            for s in (os.path.join(root, "Mods"), os.path.join(root, "Data"), os.path.join(data, "Saves")):
                os.makedirs(s)
        env = dict(os.environ, RM_STEAMAPPS=os.path.join(d, "steam"), RM_INSTANCES_ROOT=os.path.join(d, "inst"),
                   RM_GAME_USERDATA=os.path.join(d, "ud"))
        r = subprocess.run([sys.executable, "-c", host_facts.PROBE], env=env, capture_output=True, text=True, timeout=60)
        got = json.loads(r.stdout.strip().splitlines()[-1])["games"] if r.stdout.strip() else r.stderr[-400:]
    check(sorted(got) == sorted(n for n, _k, _l in GAMES), "host_facts reads each game's mods and saves", got)


def t_the_units_and_env_name_every_game():
    unit = open(os.path.join(REPO, "infrastructure/stevedesktop/family_clean/rm-family-clean.service"), encoding="utf-8").read()
    for n, _k, l in GAMES:
        if l != "a":
            check("instances/%s/Screenshots" % l in unit and "testq.%s/outbox" % l in unit,
                  "rm-family-clean.service cleans %s's screenshots" % n)
    env = open(os.path.join(REPO, "infrastructure/stevedesktop/testcentre_env.sh"), encoding="utf-8").read()
    m = re.search(r"^export RM_GAME_INSTANCES=(\S+)", env, re.M)
    check(m is None or m.group(1).split(",") == [l for _n, _k, l in GAMES],
          "testcentre_env.sh does not narrow the games to an old list", m and m.group(1))
    sys.path.insert(0, os.path.join(REPO, "infrastructure", "stevedesktop"))
    import worker
    keep, had = worker.CLONE, os.environ.pop("TESTQ_CLONE", None)
    try:
        for n, _k, l in GAMES:
            worker.CLONE = "/home/x/" + ("runner" if l == "a" else "runner_" + l)
            check(worker.runner_clone_only(), "worker.py knows %s's runner clone" % n)
        worker.CLONE = "/home/x/bench"
        check(not worker.runner_clone_only(), "worker.py: a seat clone is no runner clone")
    finally:
        worker.CLONE = keep
        if had is not None:
            os.environ["TESTQ_CLONE"] = had


def t_a_run_brief_names_every_game_of_its_machine():
    import game_instance
    text = game_instance.brief("d", mach="stevedesktop")
    check(all(n in text for n, _k, _l in GAMES) and "drives **Steve4**" in text,
          "game_instance.brief names each Guardian game, and Steve4 as the run's own: %s" % text[:300])


def main():
    for name, t in sorted(globals().items()):
        if name.startswith("t_"):
            try:
                t()
            except Exception as e:  # noqa: BLE001 - a crash is a failed promise, named
                check(False, "%s crashed: %s: %s" % (name, type(e).__name__, str(e)[:300]))
    print("%s: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
