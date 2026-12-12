#!/usr/bin/env python3
"""Selftest: modset_builder refuses to write a game's ModsConfig.xml while another live driver holds that game.

Danger: two runs of one seat on one game. The seat gate (bridge_ok's rfmodel.bridge_gate) passes a run of the same seat,
so a run whose `./game down` was refused by the other run's driver lock still wrote the list, and the other run's
restart then loaded it (2026-12-12 05:01 PST, ArchSmall: the DirectSun run's tier under WreckedMachines' rehearsal).
Run: python3 src/RimMandrake/Utils/selftest_modset_driver_gate.py   (exit 0 every case green, 1 otherwise)
"""
import io
import os
import sys
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "rimflow"))
import modset_builder as MB  # noqa: E402
import game_lock  # noqa: E402


def _gate(answer, override=None):
    real = game_lock.query, game_lock.mine
    game_lock.query = lambda g, pipe=True, path=None: dict(answer, game=g)
    game_lock.mine = lambda g, path=None: (0 if answer.get("mine") else 1, "")
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            ok = MB.driver_ok(override)
    finally:
        game_lock.query, game_lock.mine = real
    return ok, out.getvalue()


def main():
    bad = []
    other = {"state": "HELD", "seat": "BENCH", "purpose": "full WM range rehearsal", "alive": True, "mine": False}
    cases = [
        ("another live driver holds the game: refused", other, None, False),
        ("this process holds it: written", dict(other, mine=True), None, True),
        ("the game is free: written", {"state": "FREE"}, None, True),
        ("the lock cannot be looked at: written, as before this gate (the seat gate still stands)",
         {"state": "UNKNOWN", "cause": "no lock path"}, None, True),
        ("another live driver, overridden with a reason: written", other, "the holder asked me to", True),
    ]
    for name, answer, override, want in cases:
        ok, said = _gate(answer, override)
        if ok is not want:
            bad.append("%s: driver_ok -> %s (%s)" % (name, ok, said.strip()[:200]))
        elif not want and "full WM range rehearsal" not in said:
            bad.append("%s: the refusal does not name the holder's purpose: %s" % (name, said.strip()[:200]))
        print("%s %s" % ("PASS" if ok is want else "FAIL", name))
    print("%d of %d green" % (len(cases) - len(bad), len(cases)))
    for b in bad:
        print("FAIL " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
