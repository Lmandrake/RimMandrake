#!/usr/bin/env python3
"""Acceptance test (RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES, ruling 4):
an X of Y scene with x_of_y_mark ('needed' or 'guard') decides its shortfall with no Conductor line,
and an X of Y scene without a mark still raises the shortfall to the Conductor.

Offline, temporary directories only.
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import live_kinds as LK  # noqa: E402
import maturation as M  # noqa: E402
import selftest_live_kinds as SLK  # noqa: E402
import shortfall as SF  # noqa: E402

MOD = SLK.MOD
ITEM = "RIMMANDRAKE_DRIVE_WMOD_IN_GAME_ACCEPTANCE_VISIT_ONE"


def _observe(ex):
    d = tempfile.mkdtemp(prefix="xofy_mark_")
    try:
        log = os.path.join(d, "log.md")
        notes = []
        facts = {MOD: {"stage": "in_game", "visit": 1, "exit": ex, "runs_seen": [
            {"unit": "u1", "item": ITEM, "at": 5.0},
        ]}}
        rd = {}
        SF.observe(facts, {}, 1000.0, rd, {"conductor_log": log, "note": lambda it, t: (notes.append((it, t)) or True, "ok"),
                                           "holds": set()})
        log_text = open(log, encoding="utf-8").read() if os.path.exists(log) else ""
        return log_text, notes, rd
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_needed_mark_fails_with_no_conductor_line():
    spec = dict(SLK.XY, x_of_y_mark="needed")
    ex = SLK.read(SLK.SHORT, **spec)
    assert ex["state"] == "not_met", ex["why"]
    assert SLK.cnt(ex) == "mod" and ex["rows"]["c1"] == "FAIL", (SLK.cnt(ex), ex["rows"], ex["why"])
    assert ex["shortfalls"] == [], f"marked needed scene must not raise shortfall: {ex['shortfalls']}"
    log_text, notes, rd = _observe(ex)
    assert log_text == "" and not notes and not rd.get("needs_conductor"), (log_text, notes, rd)


def t_guard_mark_records_shortfall_and_other_readings_decide():
    spec = dict(SLK.XY, x_of_y_mark="guard")
    # 1 SUCCESS + 3 RANDOM MISS: shortfall recorded, other readings (1 SUCCESS, no MOD FAILURE/UNRESOLVED) pass.
    ex_pass = SLK.read(SLK.SHORT, **spec)
    assert ex_pass["state"] == "met", f"guard scene with a standing SUCCESS should pass: {ex_pass['why']}"
    assert SLK.cnt(ex_pass) == "pass", (SLK.cnt(ex_pass), ex_pass["why"])
    assert ex_pass["shortfalls"] == [], f"marked guard scene must not raise shortfall: {ex_pass['shortfalls']}"
    assert ex_pass["lines"]["c1"].get("shortfall", {}).get("mark") == "guard", ex_pass["lines"]["c1"]
    assert len(ex_pass.get("guard_shortfalls") or []) == 1, ex_pass.get("guard_shortfalls")
    log_text, notes, rd = _observe(ex_pass)
    assert log_text == "" and not notes and not rd.get("needs_conductor"), (log_text, notes, rd)

    # 0 SUCCESS + 4 RANDOM MISS: shortfall recorded, other readings decide INCONCLUSIVE with no Conductor line.
    ex_zero = SLK.read([SLK.miss()] * 4, **spec)
    assert ex_zero["state"] == "not_met" and SLK.cnt(ex_zero) == "inconclusive", (SLK.cnt(ex_zero), ex_zero["why"])
    assert ex_zero["shortfalls"] == [], f"marked guard scene with 0 successes must not raise shortfall: {ex_zero['shortfalls']}"
    log_text, notes, rd = _observe(ex_zero)
    assert log_text == "" and not notes and not rd.get("needs_conductor"), (log_text, notes, rd)

    # A guard scene with an UNRESOLVED run still holds as unresolved.
    ex_unres = SLK.read(SLK.SHORT + [SLK.o(LK.UNRESOLVED)], **spec)
    assert ex_unres["state"] == "not_met" and SLK.cnt(ex_unres) == "unresolved", (SLK.cnt(ex_unres), ex_unres["why"])
    assert ex_unres["shortfalls"] == [], ex_unres["shortfalls"]


def t_unmarked_x_of_y_still_raises_to_conductor():
    ex = SLK.read(SLK.SHORT, **SLK.XY)
    assert ex["state"] == "not_met" and SLK.cnt(ex) == "inconclusive", (SLK.cnt(ex), ex["why"])
    assert len(ex["shortfalls"]) == 1, ex["shortfalls"]
    log_text, notes, rd = _observe(ex)
    assert "SHORT OF X OF Y (RAISE FIRST)" in log_text, log_text
    assert len(notes) == 1 and bool(rd.get("needs_conductor")), (notes, rd)


def t_invalid_x_of_y_mark_is_refused():
    flaws = LK.tag_flaws(dict(SLK.XY, x_of_y_mark="maybe"))
    assert flaws and any("x_of_y_mark" in f for f in flaws), flaws


def main():
    failed = 0
    for fn in (
        t_needed_mark_fails_with_no_conductor_line,
        t_guard_mark_records_shortfall_and_other_readings_decide,
        t_unmarked_x_of_y_still_raises_to_conductor,
        t_invalid_x_of_y_mark_is_refused,
    ):
        try:
            fn()
            print(f"PASS {fn.__name__}", flush=True)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {fn.__name__}: {type(exc).__name__}: {exc}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
