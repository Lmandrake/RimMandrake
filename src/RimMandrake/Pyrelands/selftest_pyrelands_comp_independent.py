#!/usr/bin/env python3
"""selftest_pyrelands_comp_independent -- Pyrelands' row wrapper `_comp` with the suite's independent rows
(src/RimMandrake/Utils/modcheck/suite.py, `independent=True`; design/specs/2026-12-15-scene-telemetry/boundary.md §Suite).

Two faults it guards, found when Pyrelands' rows were first marked independent (RIMMANDRAKE_LIVE_TESTS_STOP_AT_THE_FIRST_
FAULT_413_OF): the wrapper did its pre-row work while the chain was still latched, so an independent row after a FAIL got
no vitals read, no food top-up, no damage check and lost its own UNMEASURED reason; and a row whose colonist died left
the suite's latch_kind "fail", so a later independent row ran on the dead colony. The colony and bridge are stubs.

    python3 src/RimMandrake/Pyrelands/selftest_pyrelands_comp_independent.py
"""
import contextlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.join(HERE, "..", "Utils")):
    if p not in sys.path:
        sys.path.insert(0, p)
import validation as V  # noqa: E402
from modcheck.suite import TestContext, FAIL, PASS, UNMEASURED  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print("  %s %s  %s" % ("ok  " if cond else "FAIL", name, "" if cond else str(detail)[:600]))
    if not cond:
        FAILURES.append(name)


class Session(object):
    def __init__(self):
        self.sent = []

    def call(self, tool, **kw):
        self.sent.append(tool)
        return {"success": True}


@contextlib.contextmanager
def stubs(vitals, **overrides):
    """vitals(t, force) -> the colony rows; every other pre/post-row helper is a no-op."""
    names = dict(_r6_log_calls=lambda t: None, _on_site=lambda t: None, _heat_guarded=lambda t: False,
                 _offsite=lambda t: 0, _hostiles_seen=lambda t: "hostiles on the map: none", _top_up=lambda t, v: None,
                 _note=lambda t, label, data: None, _vitals=vitals)
    names.update(overrides)
    old = {k: getattr(V, k) for k in names}
    for k, v in names.items():
        setattr(V, k, v)
    V._GEN.pop("restart", None)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(V, k, v)
        V._GEN.pop("restart", None)


def _t():
    t = TestContext(Session())
    t.watch = None
    return t


def t_an_independent_row_after_a_fail_gets_its_pre_row_work():
    reads = []

    def vitals(t, force=False):
        if t.upstream_failed and not force:
            return None
        reads.append(force)
        return {"p1": {"dead": False, "downed": False, "food": 1.0, "mental": None}}

    t = _t()
    work = []
    with stubs(vitals, _top_up=lambda t, v: work.append("food"), _heat_guarded=lambda t: True,
               _heat_guard=lambda t, when: work.append(when)):
        with V._comp(t, "first"):
            V._fail("the first claim is wrong")
        reads.clear()
        work.clear()
        with V._comp(t, "second", independent=True):
            check("food and heat checks ran before the independent body", sorted(work) == ["food", "row start"], work)
            V._unmeasured(t, "its own reason")
        with V._comp(t, "third"):
            pass
    rows = {c.name: c for c in t.components}
    check("the first row FAILs", rows["first"].verdict == FAIL, rows["first"].as_dict())
    check("the independent row read the colony before and after", reads == [False, True], reads)
    check("the independent row keeps its own UNMEASURED reason", rows["second"].verdict == UNMEASURED
          and "its own reason" in str(rows["second"].detail), rows["second"].as_dict())
    check("after the independent row's own UNMEASURED nothing more runs (the suite's rule)", rows["third"].verdict == UNMEASURED
          and rows["third"].as_dict().get("spoiled_by") == "second", rows["third"].as_dict())


def t_a_death_stops_independent_rows():
    state = {"dead": False}

    def vitals(t, force=False):
        if t.upstream_failed and not force:
            return None
        return {"p1": {"dead": state["dead"], "downed": False, "food": 1.0, "mental": None}}

    t = _t()
    with stubs(vitals):
        with V._comp(t, "kills"):
            state["dead"] = True
            V._fail("the claim failed and the colonist died")
        with V._comp(t, "after_suite_flag", independent=True):
            t.bridge_call("jawa/suite_flag_row")
        V._independent(t)
        with V._comp(t, "after_independent_call"):
            t.bridge_call("jawa/independent_call_row")
    ran = [c for c in t.session.sent if c.endswith("_row")]
    rows = {c.name: c for c in t.components}
    check("the row that killed a colonist reads RESTART", rows["kills"].verdict == UNMEASURED
          and "RESTART" in str(rows["kills"].detail), rows["kills"].as_dict())
    check("no later row ran on the dead colony", ran == [], ran)
    check("both later rows are UNMEASURED", rows["after_suite_flag"].verdict == UNMEASURED
          and rows["after_independent_call"].verdict == UNMEASURED, [c.as_dict() for c in t.components])


def t_a_fail_without_damage_still_lets_an_independent_row_pass():
    def vitals(t, force=False):
        if t.upstream_failed and not force:
            return None
        return {"p1": {"dead": False, "downed": False, "food": 1.0, "mental": None}}

    t = _t()
    with stubs(vitals):
        with V._comp(t, "first"):
            V._fail("wrong")
        with V._comp(t, "second", independent=True):
            t.bridge_call("jawa/second_row")
    check("the independent row is scored PASS", [c.verdict for c in t.components] == [FAIL, PASS],
          [c.as_dict() for c in t.components])
    check("its bridge call was sent", "jawa/second_row" in t.session.sent, t.session.sent)
    check("the chain stays latched after it", t.upstream_failed is True)


TESTS = (t_an_independent_row_after_a_fail_gets_its_pre_row_work, t_a_death_stops_independent_rows,
         t_a_fail_without_damage_still_lets_an_independent_row_pass)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = argv[argv.index("--only") + 1] if "--only" in argv else None    # one test, for the page's tests file
    for fn in TESTS:
        if only and fn.__name__ != only:
            continue
        print(fn.__name__)
        fn()
    print("FAIL: %s" % FAILURES if FAILURES else "all passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
