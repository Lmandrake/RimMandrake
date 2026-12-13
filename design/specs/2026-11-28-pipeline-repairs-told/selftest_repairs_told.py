#!/usr/bin/env python3
"""selftest_repairs_told.py: the promises of repairs_told.py, on fixtures (no ledger, no log, no network).

    python3 design/specs/2026-11-28-pipeline-repairs-told/selftest_repairs_told.py        exit 0 all pass, 1 a failure
"""
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile
import types
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repairs_told as R  # noqa: E402

NOW = dt.datetime(2026, 11, 30, 12, 0, tzinfo=dt.timezone.utc).timestamp()
FAILS = []


def it(state="done", kind="task", home=None):
    return types.SimpleNamespace(state=state, kind=kind, home={"home": home} if home else None, title="t")


def world(**over):
    items = {t: it() for t in R.REPAIR_TICKETS}
    items.update(over)
    return items


def reading(rows, age_min=5):
    return {"apply": True, "at": NOW - age_min * 60, "at_pac": "x", "items": rows}


def note(part, ts):
    return {"verb": "note", "id": R.ITEM, "text": R.TOLD[part] + ": x", "ts": ts}


def check(name, cond):
    if not cond:
        FAILS.append(name)
    print("%s %s" % ("PASS" if cond else "FAIL", name))


def t_a_live_machine_ticket_fails_the_first_part():
    items = world(STEVE_X=it("doing"))
    ok, line = R.repairs(items, reading({"STEVE_X": {"decision": "live"}}), NOW)
    check("a_live_machine_ticket_fails_the_first_part", ok is False and "STEVE_X live" in line)


def t_settled_mod_owed_and_closed_rows_do_not_count():
    items = world(A=it("doing", home="mod:Pyrelands"), B=it("doing", kind="owed"), C=it("done"),
                  D=it("proposed"), E=it("doing", home="game:direct-sun"))
    rows = {"A": {"decision": "launch"}, "B": {"decision": "launched"}, "C": {"decision": "live"},
            "D": {"decision": "waiting"}, "E": {"decision": "stopped"}, "-onboard": {"decision": "onboard"}}
    ok, _ = R.repairs(items, reading(rows), NOW)
    check("settled_mod_owed_and_closed_rows_do_not_count", ok is True)


def t_a_pipeline_ticket_behind_an_off_switch_counts():
    """An open pipeline or machine ticket whose lane row reads `off` is a repair that waits, not a repair that is done.
    Measured 2026-12-12 5:12 PM PST: with the whole ticket lane switched off (family:list_dispatch, since 2:42 PM) the
    check raised 'pipeline repairs complete' while 13 open tickets read off, OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW,
    LIVE_RESTORE_RM_POOL_ROOM and three RIMMANDRAKE_FIX_TIP_CHECK_RED_* among them. A mod ticket behind the same switch
    still does not count."""
    items = world(OPS_X=it("proposed", home="pipeline:dispatch"), NOHOME=it("proposed"),
                  MODT=it("proposed", home="mod:Pyrelands"))
    rows = {"OPS_X": {"decision": "off"}, "NOHOME": {"decision": "off"}, "MODT": {"decision": "off"}}
    ok, line = R.repairs(items, reading(rows), NOW)
    check("a_pipeline_ticket_behind_an_off_switch_counts",
          ok is False and "OPS_X off" in line and "NOHOME off" in line and "MODT" not in line)


def t_a_partial_reading_is_could_not_look():
    """A reading that a run-now (--only) tick wrote with no full tick under it (list_dispatch.run_now_reading) holds a
    few rows, not the lane: never "complete" (2026-11-29 4:03 AM PST, RIMMANDRAKE_KEEP_LANE_RECORD_ONLY_TICK_READ_ALL_CLEAR)."""
    rd = dict(reading({"B": {"decision": "waiting"}}), partial=True, run_now={"items": ["B"]})
    ok, line = R.repairs(world(B=it("doing", home="pipeline:lane")), rd, NOW)
    check("a_partial_reading_is_could_not_look", ok is None and "run-now" in line)


def t_an_unknown_decision_counts():
    items = world(P=it("doing", home="pipeline:lane"))
    ok, _ = R.repairs(items, reading({"P": {"decision": "something_new"}}), NOW)
    check("an_unknown_decision_counts", ok is False)


def t_an_open_repair_ticket_fails():
    items = world()
    items[R.REPAIR_TICKETS[0]] = it("doing")
    ok, _ = R.repairs(items, reading({}), NOW)
    check("an_open_repair_ticket_fails", ok is False)


def t_a_stale_or_missing_reading_could_not_look():
    a, _ = R.repairs(world(), reading({}, age_min=R.MAX_AGE_MIN + 1), NOW)
    b, _ = R.repairs(world(), None, NOW)
    items = world()
    del items[R.REPAIR_TICKETS[2]]
    c, _ = R.repairs(items, reading({}), NOW)
    check("a_stale_or_missing_reading_could_not_look", a is None and b is None and c is None)


def t_complete_raises_once_then_holds_on_the_told_note():
    lines, st = [], {}
    rc1, _ = R.decide("first", world(), [], reading({}), None, NOW, st, lines.append)
    rc2, _ = R.decide("first", world(), [], reading({}), None, NOW + 60, st, lines.append)
    rc3, _ = R.decide("first", world(), [note("first", NOW + 120)], reading({}), None, NOW + 180, st, lines.append)
    check("complete_raises_once_then_holds_on_the_told_note",
          (rc1, rc2, rc3) == (1, 1, 0) and len(lines) == 1 and R.ITEM in lines[0] and R.TOLD["first"] in lines[0])


def t_an_unanswered_line_is_raised_again():
    st2, l2 = {}, []
    R.decide("first", world(), [], reading({}), None, NOW, st2, l2.append)
    r2 = {"apply": True, "at": NOW + R.RERAISE_H * 3600, "at_pac": "x", "items": {}}
    R.decide("first", world(), [], r2, None, NOW + R.RERAISE_H * 3600, st2, l2.append)
    check("an_unanswered_line_is_raised_again", len(l2) == 2)


def t_a_note_older_than_the_reading_does_not_hold():
    st, lines = {}, []
    rc, _ = R.decide("first", world(), [note("first", NOW - 3600)], reading({}), None, NOW, st, lines.append)
    check("a_note_older_than_the_reading_does_not_hold", rc == 1 and len(lines) == 1)


def t_not_complete_raises_nothing():
    lines = []
    rc, _ = R.decide("first", world(X=it("doing")), [], reading({"X": {"decision": "launch"}}), None, NOW, {},
                     lines.append)
    rc2, _ = R.decide("first", world(), [], None, None, NOW, {}, lines.append)
    check("not_complete_raises_nothing", rc == 1 and rc2 == 2 and not lines)


def _size(b, now):
    sizes = [len(r["members"]) for r in b.values()]
    if not sizes:
        return {"ended": 0}
    sizes.sort()
    return {"ended": len(sizes), "median": sizes[len(sizes) // 2], "singles": sizes.count(1)}


def t_second_waits_for_the_first_and_a_day_with_a_bundle():
    a28, b28 = R.day_bounds(dt.date(2026, 11, 28))
    a29, b29 = R.day_bounds(dt.date(2026, 11, 29))
    bundles = {"W1": {"end": a29 + 100, "members": [1, 2, 3, 4, 5]}, "W2": {"end": a29 + 200, "members": [1]},
               "W3": {"end": a29 + 300, "members": [1, 2, 3, 4, 5, 6]}}
    end = lambda r: r["end"]  # noqa: E731
    lines = []
    rc0, _ = R.decide("second", world(), [], None, bundles, b29 + 60, {}, lines.append, _size, end)
    st = {}
    rc1, _ = R.decide("second", world(), [note("first", a28)], None, bundles, b29 - 60, st, lines.append, _size, end)
    rc2, _ = R.decide("second", world(), [note("first", a28)], None, bundles, b29 + 60, st, lines.append, _size, end)
    rc3, _ = R.decide("second", world(), [note("first", a28), note("second", b29 + 120)], None, bundles, b29 + 180,
                      st, lines.append, _size, end)
    check("second_waits_for_the_first_and_a_day_with_a_bundle",
          (rc0, rc1, rc2, rc3) == (1, 1, 1, 0) and len(lines) == 1 and "2026-11-29" in lines[0]
          and "median 5" in lines[0])


def t_state_update_excludes_overlapping_checks():
    model = types.SimpleNamespace(read=lambda: [], replay=lambda _: types.SimpleNamespace(items={}))
    bundles = types.SimpleNamespace(all_bundles=lambda: {})
    figures = types.SimpleNamespace(bundle_size=None, _bundle_end=None)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "state.json"
        reading_path = Path(directory) / "reading.json"
        reading_path.write_text("{}")
        locked_at = []

        def probe(stage):
            with open(str(path) + ".lock", "a") as competing_check:
                try:
                    fcntl.flock(competing_check, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    locked_at.append(stage)

        read_json = R._read_json
        replace = os.replace

        def read(p):
            if p == str(path):
                probe("read")
            return read_json(p)

        def save(source, target):
            probe("replace")
            return replace(source, target)

        def decide(part, items, events, reading, bundles, now, state, raise_line, **kwargs):
            state[part] = {"held_at": NOW}
            return 0, "fixture recorded"

        with patch.dict(sys.modules, model=model, work_bundle=bundles, maturation_nonmod=figures), \
                patch.object(R, "state_path", return_value=str(path)), \
                patch.object(R, "reading_path", return_value=str(reading_path)), \
                patch.object(R, "_read_json", side_effect=read), \
                patch.object(R, "decide", side_effect=decide), \
                patch.object(R.os, "replace", side_effect=save):
            rc = [R.main(["repairs_told.py", part]) for part in ("first", "second")]
        check("state_update_excludes_overlapping_checks",
              rc == [0, 0] and locked_at == ["read", "replace"] * 2
              and set(json.loads(path.read_text())) == {"first", "second"})


def main():
    for n, f in sorted(globals().items()):
        if n.startswith("t_") and callable(f):
            f()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
