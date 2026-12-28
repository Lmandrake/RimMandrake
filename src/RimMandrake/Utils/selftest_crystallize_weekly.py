#!/usr/bin/env python3
"""selftest for crystallize_weekly.py (RIMMANDRAKE_REVIVE_WEEKLY_CRYSTALLIZE_RAN_31_DAYS_APART). One test per promise of
design/specs/2026-11-25-weekly-crystallize-run/boundary.md. Fixtures only: no ledger write, no launch, no live timer.

    python3 src/RimMandrake/Utils/selftest_crystallize_weekly.py
"""
import datetime as DT
import io
import json
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="selftest_crystallize_weekly_")
CON = os.path.join(TMP, "rimmandrake", "conductor")
os.environ["RM_CRYSTALLIZE_DIR"] = CON
import crystallize_weekly as CW  # noqa: E402

FAILS = []
ON = lambda: (True, "rm-crystallize.timer is enabled/active")            # noqa: E731
OFF = lambda: (False, "rm-crystallize.timer is disabled/inactive")       # noqa: E731
BLIND = lambda: (None, "systemctl gave nothing")                         # noqa: E731


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def fresh_dir():
    shutil.rmtree(os.path.join(TMP, "rimmandrake"), ignore_errors=True)
    os.makedirs(CON)


def put(week, text):
    d = os.path.join(CON, "crystallize_" + week)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "CYCLE_REPORT.md"), "w") as f:
        f.write(text)


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = fn(*a, **k)
    return rc, buf.getvalue()


def plan(day):
    rc, out = quiet(CW.tick, False, day)
    return rc, json.loads(out.strip().splitlines()[-1])


def t_weeks_are_iso_weeks():
    check(CW.week_of(DT.date(2026, 11, 25)) == "2026W48", "2026-11-25 is 2026W48")
    check(CW.week_of(DT.date(2027, 1, 1)) == "2026W53", "ISO year: 2027-01-01 is 2026W53")
    check(CW.monday("2026W47") == DT.date(2026, 11, 16), "monday of 2026W47")


def t_a_final_report_is_the_stand_alone_status_line():
    fresh_dir()
    put("2026W43", "# Crystallize 2026-W43\n\nStatus: FINAL\n")
    put("2026W47", "# Crystallize 2026-W47\n\nStatus: FINAL\n")
    put("2026W48", "# Crystallize 2026-W48\n\nStatus: DRAFT (write `Status: FINAL` last)\n")
    put("2026W49", "Status:\nFINAL\n")
    put("notaweek", "Status: FINAL\n")
    rs = CW.reports(CON)
    check([r[0] for r in rs] == ["2026W43", "2026W47", "2026W48", "2026W49"], "reports sorted by week, a bad folder name skipped")
    check([r[2] for r in rs] == [True, True, False, False], "a quoted or split FINAL marker is not FINAL")
    check(CW.newest_final(CON)[0] == "2026W47", "newest FINAL")
    check(CW.newest_final(CON, before="2026W47")[0] == "2026W43", "newest FINAL before a week")
    check(quiet(CW.main, ["report", "2026W47"])[0] == 0, "report 2026W47 holds")
    check(quiet(CW.main, ["report", "2026W48"])[0] == 1, "report 2026W48 (DRAFT) fails")
    check(quiet(CW.main, ["report", "2026W49"])[0] == 1, "report 2026W49 (split marker) fails")


def t_a_week_with_a_final_report_launches_nothing():
    check(CW.decide("2026W48", True, None, False)[0] == "none", "decide: a FINAL report this week: nothing")
    check(CW.decide("2026W48", False, "done", False)[0] == "none", "decide: the week's item closed: nothing")
    fresh_dir()
    put("2026W50", "# x\nStatus: FINAL\n")
    CW.item_state = lambda iid: None
    check(plan(DT.datetime(2026, 12, 9, 6))[1]["act"] == "none", "tick: the week's FINAL report stops the launch")


def t_a_good_launch_is_not_repeated_in_its_week():
    check(CW.decide("2026W48", False, "doing", True)[0] == "none", "decide: a good launch: the run owns the week")
    fresh_dir()
    CW.item_state = lambda iid: "doing"
    CW.record(CW.reading_dir(CON), {"week": "2026W50", "act": "launch", "ok": True})
    check(plan(DT.datetime(2026, 12, 10, 6))[1]["act"] == "none", "tick: no second launch in the week")


def t_a_refused_launch_is_tried_again_next_tick():
    fresh_dir()
    CW.item_state = lambda iid: None
    CW.record(CW.reading_dir(CON), {"week": "2026W51", "act": "file+launch", "ok": False})
    rc, rec = plan(DT.datetime(2026, 12, 15, 6))
    check(rec["act"] == "file+launch" and rec["item"] == "RIMMANDRAKE_RUN_WEEKLY_CRYSTALLIZE_2026W51",
          "tick: a refused launch is planned again, the week's item named")
    CW.item_state = lambda iid: "proposed"
    check(plan(DT.datetime(2026, 12, 15, 6))[1]["act"] == "launch", "tick: a filed item is launched, not filed again")


def t_a_plan_writes_nothing():
    fresh_dir()
    CW.item_state = lambda iid: None
    plan(DT.datetime(2026, 12, 9, 6))
    check(not os.path.exists(os.path.join(CW.reading_dir(CON), "last.json")), "a plan writes no reading")
    check(not os.path.exists(os.path.join(CW.reading_dir(CON), "briefs")), "a plan writes no brief")


def t_fresh_needs_the_timer_and_a_report_of_this_or_last_week():
    fresh_dir()
    put("2026W47", "# x\nStatus: FINAL\n")
    nov25, dec2 = DT.datetime(2026, 11, 25, 12), DT.datetime(2026, 12, 2, 12)
    check(quiet(CW.fresh, nov25, ON)[0] == 0, "W48, FINAL W47, timer on: holds")
    check(quiet(CW.fresh, nov25, OFF)[0] == 1, "timer off: fails though the report is fresh")
    check(quiet(CW.fresh, dec2, ON)[0] == 1, "W49 with only W47 FINAL: a skipped week fails")
    put("2026W48", "# x\nStatus: FINAL\n")
    check(quiet(CW.fresh, dec2, ON)[0] == 0, "W49 with W48 FINAL: holds")
    fresh_dir()
    check(quiet(CW.fresh, nov25, ON)[0] == 1, "no report at all: fails")
    put("2027W01", "Status: FINAL\n")
    dec28 = DT.datetime(2026, 12, 28, 12)
    check(quiet(CW.fresh, dec28, ON)[0] == 1, "W53 with only next year's W01 FINAL: fails")


def t_an_unreadable_timer_is_could_not_look():
    check(quiet(CW.fresh, DT.datetime(2026, 11, 25, 12), BLIND)[0] == 2, "systemctl unreadable: exit 2, never a pass")


def t_the_brief_names_the_week_item_and_last_pass():
    fresh_dir()
    put("2026W48", "# x\nStatus: FINAL\n")
    b = CW.brief("2026W50", CON, CW.newest_final(CON))
    check("RIMMANDRAKE_RUN_WEEKLY_CRYSTALLIZE_2026W50" in b and "crystallize_2026W48" in b
          and "crystallize_2026W50" in b and "{" not in b, "brief: every slot filled, the last pass named")
    check("none: no earlier FINAL report" in CW.brief("2026W50", CON, None), "brief: no last pass is said")
    check(CW.opus_cap() > 0, "the cap is read from list_dispatch.json")


def t_the_tick_takes_the_other_machines_reports_first():
    """The pass runs on the machine with room; its report stays there. 2026W51 to 2026W53: the tick on Archmagi named W50
    as the last pass three weeks in a row, because the W51 and W52 reports were on Guardian only."""
    fresh_dir()
    put("2026W48", "# local\nStatus: FINAL\n")
    put("2026W49", "# local draft\n")
    import tarfile
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for name, text in (("crystallize_2026W48/CYCLE_REPORT.md", "# theirs\nStatus: FINAL\n"),
                           ("crystallize_2026W49/CYCLE_REPORT.md", "# theirs\nStatus: FINAL\n"),
                           ("crystallize_2026W51/CYCLE_REPORT.md", "# theirs\nStatus: FINAL\n"),
                           ("../crystallize_2026W52/CYCLE_REPORT.md", "# out\nStatus: FINAL\n"),
                           ("log.md", "x")):
            b = text.encode()
            i = tarfile.TarInfo(name)
            i.size = len(b)
            t.addfile(i, io.BytesIO(b))
    out = CW.pull_reports(CON, runner=lambda *a, **k: type("R", (), {"returncode": 0, "stdout": buf.getvalue(), "stderr": b""})())
    weeks = {w: open(p).read().split("\n")[0] for w, p, _ in CW.reports(CON)}
    check(weeks == {"2026W48": "# local", "2026W49": "# theirs", "2026W51": "# theirs"},
          "pull: a missing or unfinished report is taken, a FINAL one here stays, no other name is written (%s; %s)" % (weeks, out))
    check(sorted(os.listdir(CON)) == ["crystallize_2026W48", "crystallize_2026W49", "crystallize_2026W51"]
          and not os.path.exists(os.path.join(TMP, "rimmandrake", "crystallize_2026W52")), "pull: nothing else is written")
    check(CW.newest_final(CON, before="2026W52")[0] == "2026W51", "pull: the last pass is the one that ran on the other machine")
    down = CW.pull_reports(CON, runner=lambda *a, **k: type("R", (), {"returncode": 255, "stdout": b"", "stderr": b"no route"})())
    check(down.startswith("could not look") and "no route" in down, "pull: an unreachable machine reads could not look (%s)" % down)
    def pull_current_week(conductor):
        put("2026W52", "Status: FINAL\n")
        return "took 2026W52"

    with patch.object(CW, "pull_reports", side_effect=pull_current_week), \
            patch.object(CW, "item_state", return_value="proposed"), \
            patch.object(CW, "run", return_value=(1, "unexpected command")) as runner:
        rc, o = quiet(CW.tick, True, DT.datetime(2026, 12, 22, 6))
        rec = json.loads(o.strip().splitlines()[-1])
        check(rc == 0 and rec["act"] == "none" and not runner.called,
              "tick: a pulled FINAL report for an open item prevents launch")

    real, CW.pull_reports = CW.pull_reports, lambda c: "could not look: no route"
    CW.item_state = lambda iid: "done"
    try:
        rc, o = quiet(CW.tick, True, DT.datetime(2026, 12, 22, 6))
        check(rc == 0 and json.loads(o.strip().splitlines()[-1])["pulled"] == "could not look: no route",
              "tick: a failed pull is named in the reading and does not stop the tick")
        CW.pull_reports = lambda c: FAILS.append("a plan pulled reports")
        plan(DT.datetime(2026, 12, 22, 6))
    finally:
        CW.pull_reports = real


def t_the_tick_writes_the_concepts_card_line_once_a_week():
    """An applied tick appends `PRE-DESIGN CONCEPTS: card due` and the due concepts to <conductor>/log.md once per ISO
    week (design/specs/2026-11-26-pre-design-concepts/boundary.md); a plan writes no line; the reading is written on
    every applied tick; a store that cannot be read writes no line and does not stop the tick."""
    fresh_dir()
    store = os.path.join(TMP, "store")
    shutil.rmtree(store, ignore_errors=True)
    os.makedirs(store)
    with open(os.path.join(store, "planted.md"), "w") as f:
        f.write("# Planted\n\n- **Name:** Planted\n- **Kind:** tool\n- **Gets:** x\n- **Added:** 2026-11-01\n"
                "- **From ticket:** none\n- **Code:** none\n- **Last offered:** never\n- **His answer:** none yet\n")
    CW.CONCEPTS_STORE = store
    CW.item_state = lambda iid: None
    put("2026W50", "# x\nStatus: FINAL\n")      # the week's pass is done: the tick launches nothing
    log = os.path.join(CON, "log.md")
    reading = os.path.join(os.path.dirname(CON), "pre_design_concepts", "last_sweep.json")
    plan(DT.datetime(2026, 12, 9, 6))
    check(not os.path.exists(log), "a plan writes no card line")
    rc, out = quiet(CW.tick, True, DT.datetime(2026, 12, 9, 6))
    text = open(log).read() if os.path.exists(log) else ""
    check(text.count("PRE-DESIGN CONCEPTS: card due") == 1 and "Planted" in text, "the first tick of the week writes the line")
    quiet(CW.tick, True, DT.datetime(2026, 12, 10, 6))
    text = open(log).read() if os.path.exists(log) else ""
    check(text.count("PRE-DESIGN CONCEPTS: card due") == 1, "a second tick in the same week writes no second line")
    check(os.path.exists(reading) and json.load(open(reading)).get("at", "").startswith("2026-12-10"),
          "the reading is written on every applied tick")
    put("2026W51", "# x\nStatus: FINAL\n")
    quiet(CW.tick, True, DT.datetime(2026, 12, 15, 6))
    text = open(log).read() if os.path.exists(log) else ""
    check(text.count("PRE-DESIGN CONCEPTS: card due") == 2, "the next week writes the line again")
    with patch.object(CW, "run", return_value=(1, "filing refused")) as runner:
        rc, out = quiet(CW.tick, True, DT.datetime(2026, 12, 22, 6))
    text = open(log).read()
    lines_after_refusal = text.count("PRE-DESIGN CONCEPTS: card due")
    rec = json.loads(out.strip().splitlines()[-1])
    with open(reading) as f:
        sweep = json.load(f)
    check(rc == 1 and runner.call_count == 1 and runner.call_args.args[0][2] == "file",
          "a refused filing still fails the tick")
    check(lines_after_refusal == 3 and sweep.get("at", "").startswith("2026-12-22")
          and rec.get("concepts") == sweep.get("act"),
          "a refused filing still writes the card line and both readings")
    CW.CONCEPTS_STORE = os.path.join(TMP, "no_such_store")
    put("2026W53", "# x\nStatus: FINAL\n")
    rc, out = quiet(CW.tick, True, DT.datetime(2026, 12, 28, 6))
    text = open(log).read() if os.path.exists(log) else ""
    check(rc == 0 and text.count("PRE-DESIGN CONCEPTS: card due") == lines_after_refusal, "an unreadable store writes no line, the tick goes on")
    check(json.load(open(reading)).get("act") == "could not look", "an unreadable store's reading says could not look")


def main():
    t_weeks_are_iso_weeks()
    t_a_final_report_is_the_stand_alone_status_line()
    t_a_week_with_a_final_report_launches_nothing()
    t_a_good_launch_is_not_repeated_in_its_week()
    t_a_refused_launch_is_tried_again_next_tick()
    t_a_plan_writes_nothing()
    t_fresh_needs_the_timer_and_a_report_of_this_or_last_week()
    t_an_unreadable_timer_is_could_not_look()
    t_the_brief_names_the_week_item_and_last_pass()
    t_the_tick_takes_the_other_machines_reports_first()
    CW.pull_reports = lambda c: "not in this test"      # no test reaches the other machine
    t_the_tick_writes_the_concepts_card_line_once_a_week()
    shutil.rmtree(TMP, ignore_errors=True)
    print("FAIL %d" % len(FAILS) if FAILS else "PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
