#!/usr/bin/env python3
"""selftest_flowworks_driver_rows.py -- validation.py's THIRST_LIVE / SPRINKLER_LIVE rows read the walk drivers' results.

northstar/thirst_live.py and northstar/sprinkler_live.py (2026-10-17 review walk) each run a subset of rows and write a
result JSON into northstar/. validation.py (driver_rows_at, _driver_live_report) turns them into components. This reds on:
a result at another mod hash, not live, or from a game running another DLL being read; an older row beating a newer one for the same id; T21/T22 (thirst rows
the sprinkler driver measures) not reaching the thirst chain; a missing row reading anything but UNMEASURED; a driver FAIL
not failing its component; one FAIL/UNMEASURED row blanking the rows after it; a live row losing its toggle declaration.
No game, no bridge, no files outside a temp dir.
"""
# selftest temp containment (BENCH, FLOWWORKS_SELFTESTS_FIX_TMPDIR_LEAKS): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_flowworks_driver_rows_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(os.path.dirname(HERE), "Utils"), os.path.join(HERE, "northstar"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import validation as V  # noqa: E402
from modcheck import status as ST  # noqa: E402
from modcheck import TestContext  # noqa: E402 - modcheck re-exports the top-level `suite` module's classes (identity matters)

FAILS = []


def check(what, ok):
    print("%s  %s" % ("ok  " if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def write(d, name, started, h, rows, mode="live", dll="DLL"):
    with open(os.path.join(d, name), "w", encoding="utf-8") as f:
        json.dump({"mode": mode, "mod_hash": h, "started": started, "rows": rows, "env": {"assembly_sha256": dll}}, f)


class _T(TestContext):
    def __init__(self):
        super(_T, self).__init__(session=None)


def main():
    d = tempfile.mkdtemp(prefix="fw_driver_rows_")
    write(d, "thirst_live_result_a.json", "2026-10-17T10:00:00", "H",
          [{"id": "T15_slime_effects", "status": "PASS"}, {"id": "T2_one_thirst_need", "status": "PASS", "detail": {"x": 1}}])
    write(d, "thirst_live_result_b.json", "2026-10-17T11:00:00", "H", [{"id": "T15_slime_effects", "status": "FAIL",
                                                                         "class": "MOD", "detail": {"bad": ["red drank white"]}}])
    write(d, "sprinkler_live_result_c.json", "2026-10-17T09:00:00", "H", [{"id": "T21_drinking_reserve", "status": "PASS"}])
    write(d, "thirst_live_result_d.json", "2026-10-17T12:00:00", "OLD", [{"id": "T2_one_thirst_need", "status": "FAIL"}])
    write(d, "thirst_live_result_e.json", "2026-10-17T12:00:00", "H", [{"id": "T3_need_falls", "status": "PASS"}], mode="partial")
    write(d, "thirst_live_result_f.json", "2026-10-17T12:30:00", "H", [{"id": "T4_bottle_satisfies", "status": "UNMEASURED",
                                                                         "class": "SITE"}])
    write(d, "thirst_live_result_g.json", "2026-10-17T13:00:00", "H", [{"id": "T5_salt_water_quality", "status": "PASS"}],
          dll="OLDDLL")
    write(d, "thirst_live_result_h.json", "2026-10-17T13:00:00", "H", [{"id": "T6_dehydration_readable", "status": "PASS"}],
          dll=None)
    g = V.driver_rows_at("H", ns=d, dll_sha="dll")
    check("newest row per id wins (later FAIL over earlier PASS)", g.get("T15_slime_effects", ({},))[0].get("status") == "FAIL")
    check("a result at another mod hash is not read", g.get("T2_one_thirst_need", ({},))[0].get("status") == "PASS")
    check("a non-live result is not read", "T3_need_falls" not in g)
    check("the sprinkler driver's T21 is in the pool", "T21_drinking_reserve" in g)
    check("no mod hash -> nothing read", V.driver_rows_at(None, ns=d, dll_sha="DLL") == {})
    check("a game running another DLL is not read (an undeployed fix certifies nothing)", "T5_salt_water_quality" not in g)
    check("a result without the assembly sha is not read", "T6_dehydration_readable" not in g)
    check("no repo DLL sha -> nothing read", V.driver_rows_at("H", ns=d) == {})

    # the chain half, on a real TestContext with the pool and the hash pinned
    real_at, real_hash = V.driver_rows_at, ST.mod_hash
    V.driver_rows_at = lambda h, ns=None, dll_sha=None: real_at("H", ns=d, dll_sha="DLL")
    ST.mod_hash = lambda _dir: "H"
    try:
        t = _T()
        V._driver_live_report(t, V.THIRST_LIVE, "thirst_live.py", "ITEM")
    finally:
        V.driver_rows_at, ST.mod_hash = real_at, real_hash
    by = {c.name: c for c in t.components}
    check("one component per THIRST_LIVE row", [c.name for c in t.components] == [r[0] for r in V.THIRST_LIVE])
    check("driver FAIL -> FAIL", by["T15_slime_effects"].verdict == "FAIL")
    check("driver PASS -> PASS (after a FAIL row: not blanked)", by["T2_one_thirst_need"].verdict == "PASS")
    check("T21 read from the sprinkler driver -> PASS", by["T21_drinking_reserve"].verdict == "PASS")
    check("driver UNMEASURED -> UNMEASURED", by["T4_bottle_satisfies"].verdict == "UNMEASURED")
    check("absent row -> UNMEASURED naming the driver",
          by["T16_living_slime"].verdict == "UNMEASURED" and "thirst_live.py" in (by["T16_living_slime"].detail or ""))
    check("absent T22 names the sprinkler driver", "sprinkler_live.py" in (by["T22_no_brine_spray"].detail or ""))
    check("PASS carries its evidence", any("T2_one_thirst_need" in e.get("call", "") for e in by["T2_one_thirst_need"].evidence))

    # HARNESS_REPAIR_CAUSE_5F134E3C: a row its driver's PLAN never emits is an honest GAP, not an undelivered driver.
    # testq/retest.py holds a chain whose row reads "no <driver> result at the current mod hash" until a rerun delivers it;
    # for a row the driver never writes, that hold could never end.
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils", "testq"))
    import retest as R  # noqa: E402
    emits = V.driver_emits("sprinkler_live.py")
    check("sprinkler_live.py's PLAN is read (draws_and_wets, T21)",
          emits is not None and {"sprinkler.draws_and_wets", "T21_drinking_reserve"} <= emits)
    check("a driver with no PLAN -> None (every row named on it stays its)", V.driver_emits("no_such_driver.py") is None)
    V.driver_rows_at = lambda h, ns=None, dll_sha=None: {}
    ST.mod_hash = lambda _dir: "H"
    try:
        t = _T()
        V._driver_live_report(t, V.SPRINKLER_LIVE, "sprinkler_live.py", "ITEM")
        tt = _T()
        V._driver_live_report(tt, V.THIRST_LIVE, "thirst_live.py", "ITEM")
    finally:
        V.driver_rows_at, ST.mod_hash = real_at, real_hash
    by = {c.name: c for c in t.components + tt.components}

    def cause(rid):
        c = by[rid]
        return R.row_cause({"chain": "x", "verdict": c.verdict, "detail": c.detail})
    for rid in ("sprinkler.liquid_key", "sprinkler.vfe_boost_skipped", "sprinkler.vfe_valve", "T30_pipe_faucet"):
        check("%s (no driver writes it) -> UNMEASURED live check owed, a GAP testq keeps (cause %s)" % (rid, cause(rid)),
              by[rid].verdict == "UNMEASURED" and "live check owed" in (by[rid].detail or "") and cause(rid) is None)
    for rid in ("sprinkler.draws_and_wets", "T22_no_brine_spray", "T16_living_slime"):
        check("%s (its driver writes it, no result) -> still driver_undelivered" % rid,
              by[rid].verdict == "UNMEASURED" and str(cause(rid)).startswith("driver_undelivered"))
    for spec, drv in ((V.THIRST_LIVE, "thirst_live.py"), (V.SPRINKLER_LIVE, "sprinkler_live.py")):
        for rid, _, _ in spec:
            e = V.driver_emits(V.DRIVER_OF.get(rid, drv))
            if e is not None and rid in e:
                check("emitted row %s is a driver row" % rid, str(cause(rid)).startswith("driver_undelivered"))

    # HARNESS_REPAIR_CAUSE_825B3A99: a driver row recorded NOT_RUN with the raid-pause word reports NOT_RUN (execution
    # "not_run", never UNMEASURED or driver_undelivered), leaves following rows unblanked, grades GREEN in spoil_gate,
    # and passes retest.repaired_by; a NOT_RUN without the pause word stays UNMEASURED, and an absent row stays
    # driver_undelivered.
    from modcheck import spoil_gate as SG  # noqa: E402
    from modcheck.suite import RAID_PAUSED  # noqa: E402
    d_db = tempfile.mkdtemp(prefix="fw_drawbridge_paused_")
    paused_ids = {"HOSTILE_LOCKS", "RAID_UP"}
    db_rows = [
        {"id": rid, "status": "NOT_RUN", "class": "HARNESS",
         "detail": {"why": RAID_PAUSED + ". Refused: jawa/lord_assault_spawn: pawns under an assault lord"}}
        if rid in paused_ids else {"id": rid, "status": "PASS", "class": "MOD", "detail": {"ok": True}}
        for rid, _, _ in V.DRAWBRIDGE_LIVE
    ]
    write(d_db, "drawbridge_result_paused.json", "2026-12-12T22:00:00", "H", db_rows)
    V.driver_rows_at = lambda h, ns=None, dll_sha=None: real_at("H", ns=d_db, dll_sha="DLL")
    ST.mod_hash = lambda _dir: "H"
    try:
        td = _T()
        V._driver_live_report(td, V.DRAWBRIDGE_LIVE, "drawbridge_proof.py", "DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS")
    finally:
        V.driver_rows_at, ST.mod_hash = real_at, real_hash
    by_db = {c.name: c for c in td.components}
    for rid in paused_ids:
        c = by_db[rid]
        check("raid-paused driver row %s -> NOT_RUN / not_run with pause word" % rid,
              c.verdict == "NOT_RUN" and c.execution == "not_run" and RAID_PAUSED in (c.detail or ""))
    for rid, _, _ in V.DRAWBRIDGE_LIVE:
        if rid not in paused_ids:
            c = by_db[rid]
            check("non-raid drawbridge row %s after paused row -> PASS / ran" % rid,
                  c.verdict == "PASS" and c.execution == "ran")
    res_rows = [{"chain": "drawbridges", "row": c.name, "verdict": c.verdict, "detail": c.detail} for c in td.components]
    check("no drawbridge row carries a retest cause when raid rows are NOT_RUN",
          all(R.row_cause(r) is None for r in res_rows))
    ok_rep, why_rep = R.repaired_by({"outcome": "DONE", "rows": res_rows}, "HARNESS_REPAIR_CAUSE_825B3A99")
    check("retest.repaired_by passes HARNESS_REPAIR_CAUSE_825B3A99 (%s)" % why_rep, ok_rep)
    grade = SG.grade({"chains": [{"name": "drawbridges", "components": [c.as_dict() for c in td.components],
                                  "modal_check": {"dialogs": {"pause": False}, "found_open": False, "errors": []},
                                  "situational": {"runValidity": {"verdict": "CLEAN"}}}]},
                     situational=True)
    check("spoil_gate grades 12 PASS + 2 raid-paused NOT_RUN as GREEN (%s)" % grade["overall"],
          grade["overall"] == SG.GREEN and grade["counts"][SG.PASS] == 12
          and grade["counts"][SG.NOT_RUN] == 2 and grade["counts"][SG.UNMEASURED] == 0)

    # Stays green / negative controls: arbitrary NOT_RUN without RAID_PAUSED stays UNMEASURED; absent row stays driver_undelivered.
    d_neg = tempfile.mkdtemp(prefix="fw_drawbridge_neg_")
    write(d_neg, "drawbridge_result_neg.json", "2026-12-12T22:00:00", "H", [
        {"id": "RAISE_PATH", "status": "NOT_RUN", "class": "HARNESS", "detail": {"why": "skipped for another reason"}},
        {"id": "STEEL_UNPOWERED_FREEZES", "status": "FAIL", "class": "MOD", "detail": {"why": "moved unpowered"}},
    ])
    V.driver_rows_at = lambda h, ns=None, dll_sha=None: real_at("H", ns=d_neg, dll_sha="DLL")
    ST.mod_hash = lambda _dir: "H"
    try:
        tn = _T()
        V._driver_live_report(tn, V.DRAWBRIDGE_LIVE, "drawbridge_proof.py", "DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS")
    finally:
        V.driver_rows_at, ST.mod_hash = real_at, real_hash
    by_neg = {c.name: c for c in tn.components}
    check("NOT_RUN without pause word stays UNMEASURED",
          by_neg["RAISE_PATH"].verdict == "UNMEASURED" and by_neg["RAISE_PATH"].execution == "ran")
    check("absent drawbridge row stays driver_undelivered",
          str(R.row_cause({"chain": "drawbridges", "verdict": by_neg["HOSTILE_LOCKS"].verdict,
                           "detail": by_neg["HOSTILE_LOCKS"].detail})).startswith("driver_undelivered:"))
    check("FAIL drawbridge row stays FAIL", by_neg["STEEL_UNPOWERED_FREEZES"].verdict == "FAIL")

    decl = {}
    probe_t = V.suite.components_declared()
    check("the declaration probe still runs", len(probe_t) > 0)
    for rid, toggle, _ in V.THIRST_LIVE + V.SPRINKLER_LIVE:
        decl[rid] = toggle
    toggles = {x["toggle"] for x in probe_t if x["toggle"]}
    check("every live row's toggle is declared", all(tg in toggles for tg in decl.values() if tg))
    print("%s: %d failing" % (os.path.basename(__file__), len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
