#!/usr/bin/env python3
"""Every program that lists Guardian's games reads them from game_names.GAMES (Steve4, 2026-12-22).

Danger guarded: a game that one program does not know is a game whose hold, wait, screenshots or saves nobody reads.
Steve3 (2026-12-13) was typed into 14 programs by hand and three were missed: the fleet board called the lock list broken
(3c48de81387), `query all` left Steve3 out in a detached shell, and a refusal named two games (53c369b6762).

Each test loops over the registry's own list, so the next game needs one line in GAMES and no change here.
Run: python3 src/RimMandrake/rimflow/selftest_one_game_list.py
"""
import contextlib
import io
import json
import os
from unittest.mock import patch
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


def t_the_watchers_read_every_game():
    import ops_watch as OW
    keys = tuple(k for _n, k, _l in GAMES)
    check(tuple(OW.STEVE_HOLD_GAMES) == keys, "ops_watch.STEVE_HOLD_GAMES is the registry's list", OW.STEVE_HOLD_GAMES)
    rows = [{"game": l, "waiting": []} for _n, _k, l in GAMES]
    late = {"game": GAMES[-1][2], "waiting": [{"since": "2026-12-22T10:00:00Z", "purpose": "last game's waiter"}]}
    now = OW.epoch("2026-12-22T12:00:00Z")
    r = OW.c_steve_waits(now, {OW.STEVE_WAIT_FRAME: json.dumps({"games": rows[:-1] + [late]})})[OW.STEVE_WAIT_KEY]
    check(r.get("v") == 120.0, "a 120 min waiter of the last game is read", r)
    r = OW.c_steve_waits(now, {OW.STEVE_WAIT_FRAME: json.dumps({"games": rows[:-1]})})[OW.STEVE_WAIT_KEY]
    check(r.get("m") == "UNMEASURED", "an answer without the last game reads UNMEASURED, never 0", r)


def t_a_run_brief_names_every_game_of_its_machine():
    import game_instance
    text = game_instance.brief("d", mach="stevedesktop")
    check(all(n in text for n, _k, _l in GAMES) and "drives **Steve4**" in text,
          "game_instance.brief names each Guardian game, and Steve4 as the run's own: %s" % text[:300])


def t_detached_query_all_reports_every_guardian_game():
    import game_lock

    def reading(letter, **kwargs):
        return {"game": letter, "state": "HELD", "code": game_lock.EX_HELD, "line": "game %s is held" % letter}

    with patch.dict(os.environ, RM_HOST=M, RM_ROLE_UNIT="rm-detached-bench-fixture"), \
            patch.object(game_lock, "query", side_effect=reading), \
            patch.object(game_lock, "query_headless", return_value=[]), \
            contextlib.redirect_stdout(io.StringIO()) as out:
        rc = game_lock.main(["query", "all", "--json"])
    rows = json.loads(out.getvalue())["games"]
    check(rc == 0 and [r["game"] for r in rows] == [letter for _, _, letter in GAMES],
          "query all in a detached Guardian shell reports every game's hold", rows)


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
