#!/usr/bin/env python3
"""Selftest of check_readings.verdict: green only on plant FAIL + real PASS with game, scene and existing evidence."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_readings as C

P = "PF_GS_FUEL_CANE_HEAT_ALWAYS"
ok = lambda p: p == "ev.json"
row = lambda build, reading, **k: dict(dict(plant=P, build=build, reading=reading, scene="loaded_colony", game="Steve1",
                                            evidence="ev.json"), **k)
CASES = [
    ("both readings stand", [row("plant", "FAIL"), row("real", "PASS")], True),
    ("no record", [], False),
    ("plant stayed green (wrong scene)", [row("plant", "PASS"), row("real", "PASS")], False),
    ("real build red", [row("plant", "FAIL"), row("real", "FAIL")], False),
    ("plant unmeasured is not red", [row("plant", "UNMEASURED"), row("real", "PASS")], False),
    ("only the plant reading", [row("plant", "FAIL")], False),
    ("evidence path missing", [row("plant", "FAIL", evidence="gone.json"), row("real", "PASS")], False),
    ("no game named", [row("plant", "FAIL", game=""), row("real", "PASS")], False),
    ("another plant's rows", [dict(row("plant", "FAIL"), plant="PF_GS_ROUTE_ALLOWS_AFTER_END"), row("real", "PASS")], False),
    ("newest reading decides", [row("plant", "FAIL"), row("real", "FAIL"), row("real", "PASS")], True),
]
bad = 0
for name, rows, want in CASES:
    got, why = C.verdict(P, rows, ok)
    if got != want:
        bad += 1
        print("FAIL %s: got %s (%s)" % (name, got, why))
print("check_readings: %d of %d cases right" % (len(CASES) - bad, len(CASES)))
sys.exit(1 if bad else 0)
