#!/usr/bin/env python3
"""selftest_tar_sheet_fire_live.py -- offline cases of tar_sheet_fire_live.verdicts (sc_tar_sheet_fire), no game.

The readings of the three live runs of FlowWorks visit 14 (2026-11-29, ArchBig) are the cases: the real build, and the two
planted faults of blind challenge cycle 5 that each row must see. Exit 0 all pass, 1 a case failed.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tar_sheet_fire_live as T  # noqa: E402

FAILS = []


def case(name, probe_lit, t_reach, g_reach, want, lit_out=None):
    got = {cid: st for cid, st, _ in T.verdicts(probe_lit, t_reach, g_reach, lit_out)}
    ok = got == want
    print("%-4s %s %s" % ("ok" if ok else "FAIL", name, "" if ok else "got %s want %s" % (got, want)))
    if not ok:
        FAILS.append(name)


A, B_, C = "TS_a_fire_beside_tar_not_at_once", "TS_b_tar_sheet_creeps", "TS_c_tar_no_sooner_than_grass"
# the real build (run tar_sheet_try3): the tar reached square 2 at 750 ticks, the grass never left square 1
case("real build", False, {0: 0, 1: 750}, {0: 0}, {A: "PASS", B_: "PASS", C: "PASS"})
# PF_SHEETFIRE_TAR_FIRE_BESIDE_LIGHTS_AT_ONCE (run tar_sheet_pf_beside): the probe tar lit with the fire beside it
case("plant: beside lights at once", True, {0: 0, 1: 250, 6: 4000}, {0: 0}, {A: "FAIL", B_: "PASS", C: "PASS"})
# PF_SHEETFIRE_TAR_CATCHES_EVERY_CHECK (run tar_sheet_pf_every): square 10 at 750 ticks, the grass never
case("plant: catches every check", False, {k: 250 * (k // 3 + 1) for k in range(10)}, {0: 0},
     {A: "PASS", B_: "PASS", C: "FAIL"})
# the tar never left its first square while that square burned the whole race: no creep seen
case("tar does not creep", False, {0: 0}, {0: 0}, {A: "PASS", B_: "FAIL", C: "PASS"})
# FlowWorks visit 2 run 1 (2026-12-10, ArchSmall): the lit square burned out before any catch roll landed: the opportunity
# spoiled, so (b) could not ask (about 13% of runs on a healthy build: 0.96^50)
case("lit square burned out first", False, {0: 0}, {0: 0, 9: 2500}, {A: "PASS", B_: "UNMEASURED", C: "PASS"}, lit_out=3250)
# a burn-out read after the second square caught changes nothing: the creep was seen
case("burned out after the catch", False, {0: 0, 1: 750}, {0: 0}, {A: "PASS", B_: "PASS", C: "PASS"}, lit_out=3000)
# both strips reach the end, the grass first: no whoosh; the tar first: a whoosh
case("grass first", False, {k: 400 * k for k in range(10)}, {k: 300 * k for k in range(10)}, {A: "PASS", B_: "PASS", C: "PASS"})
case("tar first", False, {k: 300 * k for k in range(10)}, {k: 400 * k for k in range(10)}, {A: "PASS", B_: "PASS", C: "FAIL"})
case("same read", False, {k: 300 * k for k in range(10)}, {k: 300 * k for k in range(10)}, {A: "PASS", B_: "PASS", C: "PASS"})
print("FAIL %d: %s" % (len(FAILS), FAILS) if FAILS else "PASS 9 cases")
sys.exit(1 if FAILS else 0)
