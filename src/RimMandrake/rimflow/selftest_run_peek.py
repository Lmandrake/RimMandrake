#!/usr/bin/env python3
"""selftest_run_peek.py: the promises of design/specs/2026-11-25-run-peek/boundary.md, one check of each name.
Planted transcripts, run records and a control store in a temp folder; no real run, log or state is read or written."""
import datetime as dt
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# in memory where the machine has it: each control-store commit on the seat's disk costs about 50 ms (5.2 s against 0.5 s
# for the whole test, measured 2026-12-16 on SteveDesktop)
TMP = tempfile.mkdtemp(prefix="run_peek_", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
DB = os.path.join(TMP, "control.db")
os.makedirs(os.path.join(TMP, "ledger"), exist_ok=True)
# an empty ledger: each alarm line's hand-off record looks its item up there (the real one replays in about 8 s a call)
os.environ.update(RM_UNDER_SELFTEST="1", RM_CONTROL_DB=DB, RM_CONTROL_SNAPSHOT="",
                  RIMFLOW_LEDGER=os.path.join(TMP, "ledger", "events.jsonl"),
                  RM_CONDUCTOR_RECORDS=os.path.join(TMP, "records.jsonl"), RM_RUN_VOIDS_FILE=os.path.join(TMP, "voids.jsonl"))
import control as C  # noqa: E402
import detached_helper as DH  # noqa: E402
import run_peek as RP  # noqa: E402
C.init(DB)

FAILS = []
T0 = 1795600000.0
MOD = "Knock"
IDS = ["sc_barrage", "sc_spared", "sc_gas", "T_KERNEL"]


def check(name, ok, said=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  (%s)" % said) if said and not ok else ""))
    if not ok:
        FAILS.append(name)


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def call(t, cmd):
    return {"type": "assistant", "timestamp": iso(t), "message": {"content": [
        {"type": "tool_use", "name": "Bash", "input": {"command": cmd}}]}}


def say(t, text):
    return {"type": "assistant", "timestamp": iso(t), "message": {"content": [{"type": "text", "text": text}]}}


def world(tmp, unit, lines, table=True):
    """-> a run record whose clone holds the test table and whose project folder holds the transcript."""
    clone = os.path.join(tmp, "clones", unit)
    if table:
        p = os.path.join(clone, "design", "concepts", MOD, "version")
        os.makedirs(p, exist_ok=True)
        with open(os.path.join(p, "test_table.json"), "w") as fh:
            json.dump({"tests": {i: {"id": i} for i in IDS}}, fh)
    else:
        os.makedirs(clone, exist_ok=True)
    proj = os.path.join(tmp, "projects")
    d = DH.project_dir(clone, proj)
    os.makedirs(d, exist_ok=True)
    if lines is not None:
        with open(os.path.join(d, "s1.jsonl"), "w") as fh:
            for ln in lines:
                fh.write(json.dumps(ln) + "\n")
    return {"unit": unit, "item": "ITEM_" + unit, "clone": clone, "at": T0 - 10, "status": "running",
            "env": {"RM_CONTROL_MOD": MOD}}, proj


def long_run():
    """70 min on sc_barrage: a scene run named once, then its long command, then the run's PROGRESS note."""
    return [call(T0, "ls"), call(T0 + 60, "python3 scene.py run sc_barrage --game ArchSmall"),
            call(T0 + 60 + 4000, 'python3 src/RimMandrake/rimflow/cli.py note X --text "PROGRESS: theory: perf | '
                                  'experiment: sc_barrage again | reading: 3 fps | next: retry" --publish'),
            say(T0 + 4100, "Retrying sc_barrage on ArchSmall.")]


NOW = T0 + 4200


def fixture():
    """-> (the long run's record, projects folder, run-record root, the tick's facts); built once in TMP."""
    if not hasattr(fixture, "got"):
        rec, proj = world(TMP, "u-long", long_run())
        short, _ = world(TMP, "u-short", [call(T0, "python3 scene.py run sc_spared"), call(T0 + 600, "ls")])
        root = os.path.join(TMP, "state")
        os.makedirs(DH.runs_dir(root), exist_ok=True)
        with open(os.path.join(DH.runs_dir(root), "u-long.json"), "w") as fh:
            json.dump(rec, fh)
        with open(os.path.join(DH.runs_dir(root), "u-other.json"), "w") as fh:
            json.dump(dict(short, unit="u-other"), fh)
        facts = {MOD: {"live_units": ["u-long", "u-gone"]}, "Other": {"live_units": "UNMEASURED"}}
        fixture.got = (rec, proj, root, facts, short)
    return fixture.got


def t_a_long_check_is_named():
    rec, proj, _, _, short = fixture()
    now, tmp = NOW, TMP
    row = RP.peek_run(rec, now, proj, repo=tmp)
    shown = RP.show_text([row], now)
    check("a-long-check-is-named", row.get("long") == ["sc_barrage"] and row.get("checks") == [["sc_barrage", 4140]]
          and row.get("progress") ==
          "PROGRESS: theory: perf | experiment: sc_barrage again | reading: 3 fps | next: retry"
          and row.get("message") == "Retrying sc_barrage on ArchSmall."
          and row.get("mod") == MOD and row.get("item") == "ITEM_u-long"
          and all(s in shown for s in ("u-long", "sc_barrage 69 min", "ITEM_u-long",
                                       "PROGRESS: theory: perf", "Retrying sc_barrage on ArchSmall.")),
          json.dumps(row)[:400] + " | " + shown[:300])
    r2 = RP.peek_run(short, T0 + 900, proj, repo=tmp)
    check("a-long-check-is-named: 15 min is not long", r2.get("long") == [] and r2["checks"][0][0] == "sc_spared",
          json.dumps(r2)[:300])


def t_a_check_time_is_never_longer_than_the_run():
    """A resumed run's transcript holds the old session's calls; a check's time comes only from this run's own calls."""
    old = [call(T0 - 70000, "python3 scene.py run sc_barrage"), call(T0 - 69990, "python3 scene.py run sc_barrage")]
    rec, proj = world(TMP, "u-resumed", old + [call(T0, "ls"), call(T0 + 60, "ls")])
    rec["at"] = T0 - 10         # the run began 10 s before its first call; the old calls are 19 h older
    now = rec["at"] + 240       # the run is 4 min old
    row = RP.peek_run(rec, now, proj, repo=TMP)
    secs = [s for _, s in row.get("checks", [])]
    check("a-check-time-is-never-longer-than-the-run", row.get("long") == [] and all(s <= 240 for s in secs)
          and row.get("calls") == 2, json.dumps(row)[:300])
    rec2, proj2 = world(TMP, "u-own", [call(T0 - 5, "python3 scene.py run sc_gas"), call(T0 + 100, "ls")])
    r2 = RP.peek_run(rec2, rec2["at"] + 240, proj2, repo=TMP)
    check("a-check-time-is-never-longer-than-the-run: its own call at the launch still counts",
          r2.get("checks") == [["sc_gas", 235]], json.dumps(r2)[:300])


def t_the_focus_lapses():
    evs = [(T0, "run sc_gas")] + [(T0 + i, "ls") for i in range(1, RP.LAPSE_CALLS + 1)]
    tot, focus = RP.dwell(evs, set(IDS), T0 + 4000)
    check("the-focus-lapses: clears on the tenth unnamed call", tot == {"sc_gas": RP.LAPSE_CALLS} and focus == [],
          "%s %s" % (tot, focus))
    evs = [(T0, "run sc_gas")] + [(T0 + 10 * (i + 1), "ls") for i in range(11)] + [(T0 + 7200, "ls")]
    tot, focus = RP.dwell(evs, set(IDS), T0 + 7300)
    check("the-focus-lapses", tot.get("sc_gas", 0) <= 110 and focus == [], "%s %s" % (tot, focus))
    evs = [(T0, "run sc_gas")] + [(T0 + 10 * (i + 1), "ls") for i in range(9)] + [(T0 + 4000, "ls")]
    tot, _ = RP.dwell(evs, set(IDS), T0 + 4000)
    check("the-focus-lapses: within the lapse the time counts", tot.get("sc_gas", 0) >= 3990, str(tot))


def t_bookkeeping_is_not_focus():
    evs = [(T0, "run sc_gas"), (T0 + 10, "edit table sc_gas sc_spared sc_barrage"), (T0 + 5000, "ls")]
    tot, _ = RP.dwell(evs, set(IDS), T0 + 5000)
    check("bookkeeping-is-not-focus: three checks named", tot.get("sc_gas", 0) == 10 and not tot.get("sc_spared"),
          str(tot))
    evs = [(T0, "run sc_gas"), (T0 + 10, "python3 src/RimMandrake/rimflow/cli.py claim NEXT_ITEM --seat BENCH"),
           (T0 + 5000, "ls")]
    tot, _ = RP.dwell(evs, set(IDS), T0 + 5000)
    check("bookkeeping-is-not-focus: a claim clears it", tot.get("sc_gas", 0) == 10, str(tot))
    evs = [(T0, "run sc_gas and sc_spared"), (T0 + 3700, "ls")]
    tot, _ = RP.dwell(evs, set(IDS), T0 + 3700)
    check("bookkeeping-is-not-focus: two checks are both in focus", tot.get("sc_gas") == 3700 and
          tot.get("sc_spared") == 3700, str(tot))
    tot, _ = RP.dwell([(T0, "run sc_gas_extra"), (T0 + 4000, "ls")], set(IDS), T0 + 4000)
    check("bookkeeping-is-not-focus: a longer word is not the check", not tot, str(tot))


def plant_rows(rec, rel, rows):
    """Write `rows` as JSON lines at design/concepts/<MOD>/version/in_game/<rel> in the run's clone."""
    p = os.path.join(rec["clone"], "design", "concepts", MOD, "version", "in_game", rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def idle_after_row(unit, row_unit):
    """The FlowWorks run of 2026-12-09: sc_gas runs 30 s and writes its PASS row, then the run makes three calls that
    name no check over an hour (its own row is `row_unit`'s; a row of another unit is not its own)."""
    rec, proj = world(TMP, unit, [call(T0, "python3 run_row.py sc_gas -- python.exe scenes.py --scene gas"),
                                  call(T0 + 600, "git status"), call(T0 + 1800, "ls"), say(T0 + 1900, "Waiting.")])
    plant_rows(rec, "early_rows.jsonl", [
        {"test": "sc_gas", "verdict": "PASS", "at": iso(T0 - 100000), "unit": unit},   # an older run's: before `at`
        {"test": "sc_gas", "verdict": "PASS", "at": iso(T0 + 30), "unit": row_unit}])
    return rec, proj


def t_a_check_ends_at_its_row():
    """The 61-minute LONG ON ONE CHECK for sc_lake_endless (2026-12-09 9:22 PM): the check had passed in 23.6 s."""
    now = T0 + 3700
    rec, proj = idle_after_row("u-row", "u-row")
    row = RP.peek_run(rec, now, proj, repo=TMP)
    check("a-check-ends-at-its-row", row.get("checks") == [["sc_gas", 30]] and row.get("long") == []
          and row.get("focus") == [], json.dumps(row)[:400])
    rec2, proj2 = idle_after_row("u-notmine", "u-elsewhere")
    r2 = RP.peek_run(rec2, now, proj2, repo=TMP)
    check("a-check-ends-at-its-row: another run's row ends nothing", r2.get("long") == ["sc_gas"]
          and r2.get("checks") == [["sc_gas", 3700]], json.dumps(r2)[:400])
    rec3, proj3 = world(TMP, "u-rerun", [call(T0, "python3 scene.py run sc_gas"), call(T0 + 1000, "python3 scene.py "
                                                                                       "run sc_gas --again")])
    plant_rows(rec3, os.path.join("visit_1", "rows.jsonl"), [{"test": "sc_gas", "verdict": "FAIL", "at": iso(T0 + 30)}])
    r3 = RP.peek_run(rec3, T0 + 1000 + RP.LONG_S, proj3, repo=TMP)
    check("a-check-ends-at-its-row: a later call naming it runs it again (a visit row, no unit)",
          r3.get("checks") == [["sc_gas", 30 + RP.LONG_S]] and r3.get("long") == ["sc_gas"]
          and r3.get("focus") == ["sc_gas"], json.dumps(r3)[:400])
    tot, focus = RP.dwell([(T0, "run sc_gas sc_spared"), (T0 + 100, "ls")], set(IDS), T0 + 200, ends={"sc_gas": [T0 + 40]})
    check("a-check-ends-at-its-row: the other check in focus keeps its time", tot == {"sc_gas": 40, "sc_spared": 200}
          and focus == ["sc_spared"], "%s %s" % (tot, focus))
    rec4, proj4 = world(TMP, "u-oldrow", [call(T0 + 100, "python3 scene.py run sc_gas")])
    plant_rows(rec4, "early_rows.jsonl", [{"test": "sc_gas", "verdict": "PASS", "at": iso(T0 + 10), "unit": "u-oldrow"}])
    r4 = RP.peek_run(rec4, T0 + 100 + RP.LONG_S, proj4, repo=TMP)
    check("a-check-ends-at-its-row: a row after launch but older than the call ends nothing",
          r4.get("checks") == [["sc_gas", RP.LONG_S]] and r4.get("long") == ["sc_gas"]
          and r4.get("focus") == ["sc_gas"], json.dumps(r4)[:400])


def t_a_wait_is_not_a_long_check():
    now = T0 + 3700
    rec, proj = idle_after_row("u-wait", "u-wait")
    row = RP.peek_run(rec, now, proj, repo=TMP)
    shown = RP.show_text([row], now)
    w = row.get("waits") or {}
    check("a-wait-is-not-a-long-check", w.get("after") == "sc_gas" and w.get("by") == "row" and w.get("min") == 61
          and "WAITS 61 min after sc_gas" in shown and RP.HEAD not in shown, json.dumps(row)[:400] + " | " + shown)
    logged = []
    rd = RP.observe(now, {}, {"peek": lambda n, u: [row], "log": logged.append}, os.path.join(TMP, "tick_wait"), {})
    check("a-wait-is-not-a-long-check: the tick asks nothing and keeps the wait", not logged
          and not rd.get("needs_conductor") and rd["peek"]["waits"].get("u-wait", {}).get("after") == "sc_gas",
          "%s | %s" % (logged, rd.get("peek")))
    rec2, proj2 = fixture()[:2]
    r2 = RP.peek_run(rec2, NOW, proj2, repo=TMP)
    check("a-wait-is-not-a-long-check: a check still running is no wait", "waits" not in r2
          and r2.get("long") == ["sc_barrage"], json.dumps(r2)[:300])
    lapse_at = T0 + 10 * RP.LAPSE_CALLS
    rec_l, proj_l = world(TMP, "u-wait-lapse", [call(T0, "python3 scene.py run sc_gas")]
                          + [call(T0 + 10 * i, "ls") for i in range(1, RP.LAPSE_CALLS + 1)])
    rl = RP.peek_run(rec_l, lapse_at + 3700, proj_l, repo=TMP)
    sl = RP.show_text([rl], lapse_at + 3700)
    wl = rl.get("waits") or {}
    check("a-wait-is-not-a-long-check: stopped by lapse", wl.get("after") == "sc_gas" and wl.get("by") == "lapse"
          and wl.get("min") == 61 and "WAITS 61 min after sc_gas" in sl and RP.HEAD not in sl,
          json.dumps(rl)[:400] + " | " + sl)
    rec_b, proj_b = world(TMP, "u-wait-book", [call(T0, "python3 scene.py run sc_spared"),
                                               call(T0 + 60, "python3 src/RimMandrake/rimflow/cli.py claim NEXT_ITEM --seat BENCH")])
    rb = RP.peek_run(rec_b, T0 + 60 + 3700, proj_b, repo=TMP)
    sb = RP.show_text([rb], T0 + 60 + 3700)
    wb = rb.get("waits") or {}
    check("a-wait-is-not-a-long-check: stopped by bookkeeping", wb.get("after") == "sc_spared"
          and wb.get("by") == "bookkeeping" and wb.get("min") == 61 and "WAITS 61 min after sc_spared" in sb
          and RP.HEAD not in sb, json.dumps(rb)[:400] + " | " + sb)


def t_a_blind_run_says_so():
    _, proj, _, _, _ = fixture()
    nt, _ = world(TMP, "u-notable", long_run(), table=False)
    r3 = RP.peek_run(nt, NOW, proj, repo=os.path.join(TMP, "norepo"))
    check("a-blind-run-says-so: no test table", str(r3.get("blind", "")).startswith("could not look") and
          "long" not in r3, json.dumps(r3)[:300])
    nx, _ = world(TMP, "u-notranscript", None)
    r4 = RP.peek_run(nx, NOW, proj, repo=TMP)
    check("a-blind-run-says-so: no transcript", str(r4.get("blind", "")).startswith("could not look") and
          "long" not in r4, json.dumps(r4)[:300])


def _tick_rows():
    _, proj, root, facts, _ = fixture()
    units = RP.tick_units(facts)
    rows = RP.peek(NOW, root=root, projects=proj, repo=TMP, units=units)
    return units, rows, {r["unit"]: r for r in rows}


def t_the_tick_reads_its_own_runs():
    units, rows, by = _tick_rows()
    check("the-tick-reads-its-own-runs", units == {"u-long": MOD, "u-gone": MOD} and set(by) == {"u-long", "u-gone"}
          and by["u-long"].get("long") == ["sc_barrage"], json.dumps(rows)[:400])


def t_one_run_never_stops_the_others():
    _, rows, by = _tick_rows()
    check("one-run-never-stops-the-others", str(by["u-gone"].get("blind", "")).startswith("could not look")
          and by["u-long"].get("long") == ["sc_barrage"], json.dumps(rows)[:400])
    _, proj, root, _, _ = fixture()
    orig = RP.peek_run

    def flaky(rec, now, projects=None, repo=RP.REPO, mod=None):
        if rec.get("unit") == "u-other":
            raise RuntimeError("boom")
        return orig(rec, now, projects, repo, mod)
    RP.peek_run = flaky
    try:
        rows2 = RP.peek(NOW, root=root, projects=proj, repo=TMP, units={"u-other": MOD, "u-long": MOD})
    finally:
        RP.peek_run = orig
    by2 = {r["unit"]: r for r in rows2}
    check("one-run-never-stops-the-others: a raising look reads blind",
          str(by2["u-other"].get("blind", "")).startswith("could not look")
          and "RuntimeError" in str(by2["u-other"].get("blind", ""))
          and by2["u-long"].get("long") == ["sc_barrage"], json.dumps(rows2)[:400])


def t_the_conductor_is_asked_once():
    _, proj, root, facts, _ = fixture()
    now = NOW
    logged = []
    sd = os.path.join(TMP, "tick")
    fx = {"peek": lambda n, u: RP.peek(n, root=root, projects=proj, repo=TMP, units=u), "log": logged.append}
    rd = RP.observe(now, {}, fx, sd, facts)
    rd2 = RP.observe(now + 60, {}, fx, sd, facts)
    line = logged[0] if logged else ""
    asks = all(w in line for w in ("sensible", "Defer", "re-examine", "cheaper test", "raise it with him"))
    check("the-conductor-is-asked-once", len(logged) == 1 and line.startswith(RP.HEAD + ": u-long") and asks
          and "69 min on check sc_barrage" in line and len(rd.get("needs_conductor") or []) == 1 and not rd2.get("needs_conductor")
          and rd2["peek"]["long"] == {"u-long": ["sc_barrage"]}, "%s | %s" % (logged, rd2.get("needs_conductor")))
    def peek_with_second_long(n, units):
        rows = fx["peek"](n, units)
        return [
            dict(row, long=row["long"] + ["sc_gas"], checks=row["checks"] + [["sc_gas", RP.LONG_S]])
            if row["unit"] == "u-long" else row for row in rows
        ]

    later = RP.observe(now + 120, {}, dict(fx, peek=peek_with_second_long), sd, facts)
    new_lines = logged[1:]
    check("the-conductor-is-asked-once: a second check on the same run is new",
          len(new_lines) == 1 and "on check sc_gas." in new_lines[0]
          and later.get("needs_conductor") == new_lines, "%s | %s" % (new_lines, later.get("needs_conductor")))

    failing = []

    def bad_log(text):
        failing.append(text)
        raise OSError("disk full")
    sd2 = os.path.join(TMP, "tick2")
    RP.observe(now, {}, dict(fx, log=bad_log), sd2, facts)
    RP.observe(now + 60, {}, dict(fx, log=bad_log), sd2, facts)
    check("the-conductor-is-asked-once: an unwritten line is tried again", len(failing) == 2, str(failing))


def started(unit, item, db=DB):
    """A run of `unit` admitted and started in the control store, as detached_helper.launch leaves it."""
    run = C.admit({"family": "detached", "unit": unit, "item": item}, p=db)["run"]
    assert C.condition(run, p=db)[0] == C.OK
    return run


def pause_world(name):
    """-> (row of a run 69 min on sc_barrage, the tick folder, the run-record root, the store); the run is started there.
    One store for every world (its setup is the slow part); each world has its own unit and item."""
    db = DB
    unit, item = "rm-detached-" + name, "ITEM_" + name.upper()
    started(unit, item, db)
    root = os.path.join(TMP, name + "_state")
    rec = {"unit": unit, "item": item, "at": T0 - 10, "status": "running", "env": {"RM_CONTROL_MOD": MOD}}
    os.makedirs(DH.runs_dir(root), exist_ok=True)
    DH.write_record(rec, root)
    row = {"unit": unit, "mod": MOD, "item": item, "at": T0 - 10, "checks": [["sc_barrage", 4140]],
           "long": ["sc_barrage"], "focus": ["sc_barrage"], "progress": None, "message": "x"}
    return row, os.path.join(TMP, name + "_tick"), root, db


def observe_in(row, tick, db, now=NOW, logged=None):
    return RP.observe(now, {}, {"peek": lambda n, u: [row], "log": (logged if logged is not None else []).append,
                                "store": db}, tick, {})


def held(item, db, family="detached", unit="rm-detached-next"):
    return C.blocked({"family": family, "unit": unit, "item": item}, p=db)


def pending_orders(unit, db):
    return [r for r in C._q("SELECT * FROM stops WHERE unit=?", (unit,), p=db) if r["state"] in ("pending", "seen")]


def t_the_alarm_pauses_the_run():
    row, tick, root, db = pause_world("pause_a")
    logged = []
    rd = observe_in(row, tick, db, logged=logged)
    orders = pending_orders(row["unit"], db)
    line = logged[0] if logged else ""
    cmd = "run_peek.py decide %s:sc_barrage" % row["unit"]
    check("the-alarm-pauses-the-run", len(orders) == 1 and orders[0]["mode"] == "at_easy_spot"
          and held(row["item"], db) and "PAUSED" in line and "NOT PAUSED" not in line and cmd in line
          and all(d in line for d in ("go-on", "defer", "cheaper-test", "end"))
          and rd["peek"]["told"][0].get("paused") == "paused", "%s | orders %s | %s" % (line, orders, rd["peek"]))
    hold = [s for s in C.switches(p=db) if s["scope"] == "item:" + row["item"]]
    import temporary_stop as TS
    check("the-alarm-pauses-the-run: the hold is standing (it never ages out)",
          len(hold) == 1 and TS.kind(hold[0]) == "standing" and hold[0]["until"] is None, str(hold))
    # a pause that could not be written says so, and the next tick writes it
    row2, tick2, _, db2 = pause_world("pause_b")
    logged2 = []
    rd1 = observe_in(row2, tick2, os.path.join(TMP, "no_such_dir", "x.db"), logged=logged2)
    rd2 = observe_in(row2, tick2, db2, now=NOW + 60, logged=logged2)
    check("the-alarm-pauses-the-run: NOT PAUSED is said, and the next tick pauses it",
          len(logged2) >= 1 and "NOT PAUSED" in logged2[0] and rd1["peek"]["told"][0].get("paused") != "paused"
          and len(pending_orders(row2["unit"], db2)) == 1 and held(row2["item"], db2)
          and RP.read_paused(tick2).get(row2["unit"] + ":sc_barrage", {}).get("state") == "paused",
          "%s | %s" % (logged2, rd2["peek"]))


def t_a_paused_run_is_not_relaunched():
    row, tick, root, db = pause_world("relaunch")
    item = row["item"]
    before = held(item, db)
    observe_in(row, tick, db)
    refused = {"the tick's builder or driver": held(item, db),
               "the list lane": held(item, db, unit="rm-detached-bench-lane-1"),
               "a bundle's continuation step": held(item, db, family="left_open_continue", unit=row["unit"] + "-continue"),
               "the carry step": held(item, db, family="left_open_continue", unit="rm-detached-x-continue")}
    for _ in range(3):                  # later ticks lift nothing
        observe_in(row, tick, db, now=NOW + 3 * 86400)
    import temporary_stop as TS
    swept = TS.sweep(apply=True, now=NOW + 3 * 86400, p=db, log=os.path.join(TMP, "ts_log.md"))
    check("a-paused-run-is-not-relaunched", before is None and all(refused.values())
          and held(item, db, unit="rm-detached-later"), "before %s | %s | sweep %s" % (before, refused, swept))


def decided(name, decision, live=False):
    row, tick, root, db = pause_world(name)
    observe_in(row, tick, db)
    if not live:        # the run obeyed: it ended, and its continuation step waits for the hold to lift
        C._q("SELECT 1", p=db)
        with C.txn(db) as c:
            c.execute("UPDATE runs SET state='ended', ended_at=? WHERE unit=?", (NOW + 30, row["unit"]))
            c.execute("UPDATE stops SET state='done', seen_n=1, seen_at=?, ended_at=? WHERE unit=?",
                      (NOW + 10, NOW + 30, row["unit"]))
        rec = DH.read_record(row["unit"], root)
        rec.update(status="done", result="success (exited 0)", continue_plan={"act": "continue", "target": row["item"]},
                   continue_waits={"at": NOW + 40, "why": "switch: held", "on": "switch"})
        DH.write_record(rec, root)
    kicked = []
    out = RP.decide("%s:sc_barrage" % row["unit"], decision, "the Conductor's reason", tick_dir=tick, root=root, p=db,
                    kicker=lambda: kicked.append(1) or "left_open: continue kicked", now=NOW + 100)
    return row, tick, root, db, out, kicked


def t_each_decision_does_what_it_says():
    import conductor_record as CR
    row, tick, root, db, out, kicked = decided("go_on", "go-on")
    rec = DH.read_record(row["unit"], root)
    check("each-decision-does-what-it-says: go-on lifts the hold and kicks the continuation",
          out["ok"] and not held(row["item"], db) and kicked == [1]
          and (rec.get("long_check_decision") or {}).get("decision") == "go-on"
          and RP.read_paused(tick)[row["unit"] + ":sc_barrage"]["state"] == "go-on", json.dumps(out)[:500])
    import left_open_continue as LOC
    lead = LOC.decision_lead(rec)
    check("each-decision-does-what-it-says: the continuation's brief opens with the decision",
          "GO ON" in lead and "sc_barrage" in lead and "the Conductor's reason" in lead, lead)
    recs, _ = CR.read()
    check("each-decision-does-what-it-says: one Conductor record", any(
        r.get("item") == row["item"] and "go-on" in r.get("decision", "") for r in recs), str(recs[-2:]))
    # a live run that has not obeyed: go-on withdraws its order, and the run keeps working
    row, tick, root, db, out, kicked = decided("go_on_live", "go-on", live=True)
    check("each-decision-does-what-it-says: go-on withdraws an order the live run has not obeyed",
          out["ok"] and not pending_orders(row["unit"], db) and not held(row["item"], db), json.dumps(out)[:500])
    for d, word in (("defer", "DEFER"), ("cheaper-test", "CHEAPER TEST")):
        row, tick, root, db, out, kicked = decided("d_" + d.replace("-", "_"), d)
        rec = DH.read_record(row["unit"], root)
        lead = LOC.decision_lead(rec)
        check("each-decision-does-what-it-says: %s orders the continuation and lifts the hold" % d,
              out["ok"] and not held(row["item"], db) and kicked == [1] and word in lead and "sc_barrage" in lead,
              "%s | %s" % (json.dumps(out)[:300], lead))
    for d, word in (("defer", "DEFER"), ("cheaper-test", "CHEAPER TEST")):
        row, tick, root, db, out, kicked = decided("d_%s_live" % d.replace("-", "_"), d, live=True)
        warns = [r for r in C._q("SELECT * FROM stops WHERE unit=? AND mode='warn'", (row["unit"],), p=db)]
        pending = pending_orders(row["unit"], db)
        check("each-decision-does-what-it-says: %s sends a live run a warn order and lifts the hold" % d,
              out["ok"] and len(warns) == 1 and word in warns[0]["why"]
              and [r["mode"] for r in pending] == ["warn"] and not held(row["item"], db),
              "%s | warns %s | pending %s" % (json.dumps(out)[:300], warns, pending))
    row, tick, root, db, out, kicked = decided("d_end", "end")
    rec = DH.read_record(row["unit"], root)
    check("each-decision-does-what-it-says: end voids by hand, so no stop carries it on",
          out["ok"] and C.carry_stop(row["unit"], p=db) is None and row["unit"] in C.voided(p=db)
          and not rec.get("continue_waits") and kicked == [] and not held(row["item"], db),
          "%s | carry %s" % (json.dumps(out)[:300], C.carry_stop(row["unit"], p=db)))
    bad = RP.decide("rm-nobody:sc_x", "go-on", "why", tick_dir=tick, root=root, p=db, kicker=lambda: "", now=NOW)
    check("each-decision-does-what-it-says: an alarm with no pause is refused by name",
          not bad["ok"] and "rm-nobody:sc_x" in " ".join(bad["said"]), json.dumps(bad))


def t_a_second_alarm_pauses_again():
    for d in ("go-on", "defer", "cheaper-test"):
        row, tick, root, db, out, kicked = decided("again_" + d.replace("-", "_"), d, live=True)
        logged = []
        observe_in(row, tick, db, now=NOW + 200, logged=logged)
        quiet = not logged
        row2 = dict(row, checks=[["sc_barrage", 4140 + RP.LONG_S]])
        observe_in(row2, tick, db, now=NOW + RP.LONG_S + 300, logged=logged)
        stops = [r for r in pending_orders(row["unit"], db) if r["mode"] == "at_easy_spot"]
        check("a-second-alarm-pauses-again: after %s" % d,
              quiet and len(logged) == 1 and "PAUSED" in logged[0]
              and held(row["item"], db) and len(stops) == 1, "%s | %s | %s" % (quiet, logged, stops))


def t_the_peek_fails_quiet_in_the_tick():
    src = open(os.path.join(HERE, "maturation_dispatch.py"), encoding="utf-8").read()
    tm = re.search(r"(?m)^def _tick\([^\n]*\n(.*?)(?=^(?:def |class )|\Z)", src, re.S)
    tick = tm.group(1) if tm else ""
    m = re.search(r"try:[^\n]*\n\s+import run_peek as RP[^\n]*\n\s+RP\.observe\(now, rd, fx\.get\(\"peek\"\), d, "
                  r"facts\)\n\s+except Exception as e:[^\n]*\n\s+rd\[\"peek_error\"\]", tick)
    write_at = tick.find('_write(os.path.join(d, "reading.json"), rd)', m.end()) if m else -1
    has_ret = write_at != -1 and bool(re.search(r"(?m)^\s*return\b", tick[m.end():write_at]))
    ok = bool(m) and write_at != -1 and not has_ret
    said = ("no try/except RP.observe -> peek_error in _tick" if not m else
            "return before reading.json write after RP.observe" if has_ret else
            "no reading.json write after RP.observe in _tick")
    check("the-peek-fails-quiet-in-the-tick", ok, said)


def t_live_says_the_tick_runs_it():
    now = NOW
    rp = os.path.join(TMP, "reading.json")

    def live_of(obj):
        if obj is None:
            if os.path.exists(rp):
                os.remove(rp)
        else:
            with open(rp, "w") as fh:
                json.dump(obj, fh)
        return RP.live(now, rp)[0]
    got = [live_of({"peek": {"at": now - 60, "runs": 1}}), live_of({"peek": {"at": now - RP.FRESH_S - 1}}),
           live_of({"peek": {"at": now - 60}, "peek_error": "OSError: x"}), live_of({"at": now}), live_of(None)]
    check("live-says-the-tick-runs-it", got == [0, 1, 1, 1, 2], str(got))


def t_it_stops_only_at_its_alarm():
    me = open(os.path.join(HERE, "run_peek.py"), encoding="utf-8").read()
    stops = re.findall(r"\bC\.stop\((?:[^()]|\([^()]*\))*\)", me)
    check("it-stops-only-at-its-alarm", not re.search(r"\bsubprocess\b|systemctl|cli\.py\"|\.launch\(|kill\(", me)
          and len(stops) == 1 and '"at_easy_spot"' in stops[0], str(stops))


def t_a_transcript_is_read_line_by_line():
    """The tick reads each live run's transcript each minute; one 49 MB transcript held whole peaked at 443 MB."""
    import tracemalloc
    rec, proj = world(TMP, "u-big", None)
    p = os.path.join(DH.project_dir(rec["clone"], proj), "s1.jsonl")
    with open(p, "w") as fh:
        fh.write(json.dumps(say(T0, "Still on sc_gas.")) + "\n")
        pad = json.dumps({"type": "user", "message": {"content": "x" * 4000}})
        for i in range(1500):
            fh.write(pad + "\n")
            if i % 500 == 0:
                fh.write(json.dumps(call(T0 + i, "run sc_gas")) + "\n")
    size = os.path.getsize(p)
    tracemalloc.start()
    row = RP.peek_run(rec, T0 + 2000, proj, repo=TMP)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    check("a-transcript-is-read-line-by-line", row.get("calls") == 3 and not row.get("undated_calls")
          and row.get("message") == "Still on sc_gas." and peak < size // 4,
          "calls %s, msg %r, peak %d bytes against a %d-byte file" % (row.get("calls"), row.get("message"), peak, size))


def main():
    tests = (t_a_long_check_is_named, t_the_conductor_is_asked_once, t_the_focus_lapses, t_a_check_time_is_never_longer_than_the_run,
             t_bookkeeping_is_not_focus, t_a_check_ends_at_its_row, t_a_wait_is_not_a_long_check,
             t_a_blind_run_says_so, t_the_tick_reads_its_own_runs, t_one_run_never_stops_the_others,
             t_the_peek_fails_quiet_in_the_tick, t_live_says_the_tick_runs_it, t_it_stops_only_at_its_alarm,
             t_the_alarm_pauses_the_run, t_a_paused_run_is_not_relaunched, t_each_decision_does_what_it_says,
             t_a_second_alarm_pauses_again,
             t_a_transcript_is_read_line_by_line)
    try:
        for fn in tests:
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                import traceback
                check("%s raised %s: %s" % (fn.__name__, type(e).__name__, e), False, traceback.format_exc()[-600:])
        with open(os.path.join(HERE, "..", "..", "..", "design/specs/2026-11-25-run-peek/boundary.md"),
                  encoding="utf-8") as fh:
            text = fh.read().split("## PROMISES")[1].split("## LIMITS")[0]
        named = set(re.findall(r"^- \*\*([a-z-]+)\.\*\*", text, re.M))
        mine = {f.__name__[2:].replace("_", "-") for f in tests}
        check("each promise of the page has its test", named == mine, str(named ^ mine))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("ALL PASS" if not FAILS else "FAILED: %s" % ", ".join(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
