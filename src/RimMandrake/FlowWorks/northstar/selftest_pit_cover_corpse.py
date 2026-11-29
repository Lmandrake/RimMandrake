#!/usr/bin/env python3
"""extensions._corpse_on: sc_covered_pit reads a hostile the spikes killed as caught, never as 'not held'.

In-game visit 14 (ArchBig, 2026-11-28 22:54 PST): pit_cover_fall FAILed 'hostile not held after the cover gave way' with the
pirate gone from the map's pawns (3 pawns at tick 502, against 4 in the passing run). Staged again 44 times: 42 held, 2 dead
on a pit square (a corpse 'Crane, Digger (dead)'; the governor's 'died: Stab' at the fall), 0 out of the pit. A corpse is no
pawn, so _pit_held reads None; the chain now looks for the hostile's corpse on a pit square and reads that run UNMEASURED
(its Stab wounds cannot be read from a corpse) instead of FAIL. Offline, a fake bridge; no game.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.join(HERE, "..", "..", "Utils"), os.path.join(HERE, "..", "..", "Utils", "modcheck")):
    sys.path.insert(0, p)
import extensions as E  # noqa: E402

fails = []


class FakeT:
    def __init__(self, things):
        self.things = things

    def bridge_call(self, tool, **kw):
        assert tool == "jawa/list_things" and kw.get("defName") == "Corpse_Human", (tool, kw)
        return {"things": self.things}


def corpse(x, z, label):
    return {"x": x, "z": z, "label": label}


PIT = [(83 + i, 159 + j) for i in range(3) for j in range(3)]
CASES = [
    ("the hostile's corpse on a pit square is caught", [corpse(84, 160, "Crane, Digger (dead)")], "Crane", True),
    ("a corpse off the pit is not", [corpse(87, 160, "Crane, Digger (dead)")], "Crane", False),
    ("another pawn's corpse is not", [corpse(84, 160, "Toxo, Warrior (dead)")], "Crane", False),
    ("name unread: any corpse on a pit square", [corpse(83, 161, "Toxo (dead)")], None, True),
    ("no corpse at all", [], "Crane", False),
]
for label, things, name, want in CASES:
    got = E._corpse_on(FakeT(things), name, PIT)
    ok = got is want
    print(("ok    " if ok else "FAIL  ") + "%s (got %r)" % (label, got))
    if not ok:
        fails.append(label)
print("selftest_pit_cover_corpse.py: %d failure(s)" % len(fails))
sys.exit(1 if fails else 0)
