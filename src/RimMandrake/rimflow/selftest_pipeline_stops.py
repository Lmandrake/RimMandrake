#!/usr/bin/env python3
"""selftest_pipeline_stops.py: the count of pipeline stops per mod version, its column on the Maturation page, and the
Conductor's measures by date range.

Page: design/specs/2026-12-04-pipeline-stops/boundary.md (each promise has a test of its name). Item:
RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN.

    python3 src/RimMandrake/rimflow/selftest_pipeline_stops.py
"""
import contextlib
import datetime as dt
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
import pipeline_stops as PS  # noqa: E402
import conductor_measure as CM  # noqa: E402

FAILS = []
UTC = dt.timezone.utc


def check(ok, what, got=None):
    print("  %s %s%s" % ("PASS" if ok else "FAIL", what, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(what)


def row(cls="pipeline", source="item X", **kw):
    return dict({"at": "2026-12-02T01:00:00-08:00", "kind": "refused launch", "class": cls, "what": "w",
                 "source": source}, **kw)


def plant(root, mod, version, rows=None, raw=None):
    d = os.path.join(root, "design", "concepts", mod, "version")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "pipeline_stops.json"), "w") as f:
        f.write(raw if raw is not None else json.dumps({"mod": mod, "version": version, "stops": rows or []}))


def t_count_reads_the_record():
    t = tempfile.mkdtemp(prefix="stops_")
    try:
        check(PS.reading(t, "None") is None, "no record reads None (UNMEASURED, never 0)")
        plant(t, "A", "0.1.0", [row(), row(), row("unclassed")])
        r = PS.reading(t, "A", "0.1.0")
        check(r and r.get("count") == 2 and r.get("unclassed") == 1, "pipeline rows counted, unclassed apart", r)
        check(PS.line_text(r, short=True) == "2 stops +1?", "the short words", PS.line_text(r, short=True))
        check(PS.reading(t, "A", "0.2.0") is None, "a record of another version reads None")
        plant(t, "Z", "0.1.0", [])
        z = PS.reading(t, "Z", "0.1.0")
        check(z and z["count"] == 0 and PS.line_text(z, short=True) == "0 stops", "an empty record is a measured 0", z)
        plant(t, "BadStops", "0.1.0", raw='{"mod":"BadStops","version":"0.1.0","stops":{}}')
        with patch.object(PS, "ROOT", t), contextlib.redirect_stdout(io.StringIO()) as output:
            malformed_rc = PS.main(["count", "BadStops"])
            empty_rc = PS.main(["count", "Z"])
        check(malformed_rc == 2 and "COULD NOT LOOK" in output.getvalue() and "stops" in output.getvalue(),
              "a stops object exits 2 with the cause", (malformed_rc, output.getvalue()))
        check(empty_rc == 0 and "0 pipeline stops" in output.getvalue(),
              "an empty stops array exits 0", (empty_rc, output.getvalue()))
        plant(t, "B", "0.1.0", raw="{bad")
        check((PS.reading(t, "B") or {}).get("could_not_look"), "a record that cannot be parsed reads could not look")
        plant(t, "C", "0.1.0", [row(source="")])
        check((PS.reading(t, "C") or {}).get("could_not_look"), "a row with no source reads could not look")
        plant(t, "D", "0.1.0", [row("mod")])
        check((PS.reading(t, "D") or {}).get("could_not_look"), "a row of another class reads could not look")
    finally:
        shutil.rmtree(t, ignore_errors=True)
    exe = [sys.executable, os.path.join(HERE, "pipeline_stops.py"), "count"]
    # budget: danger=a hung child stops the selftest; longest=under 1 s
    rc = subprocess.run(exe + ["NoSuchModForTheSelftest"], capture_output=True, timeout=120).returncode
    check(rc == 3, "count exits 3 for a mod with no record", rc)
    r = subprocess.run(exe + ["Ignition"], capture_output=True, text=True, timeout=120)
    check(r.returncode == 0 and "pipeline stop" in r.stdout, "count reads the real Ignition record, exit 0",
          (r.returncode, r.stdout[:200]))


def t_the_page_shows_the_count():
    import maturation_now as M
    t = tempfile.mkdtemp(prefix="stops_page_")
    try:
        os.makedirs(os.path.join(t, "design", "RimMandrake", "validation_holding"), exist_ok=True)
        open(os.path.join(t, "design", "RimMandrake", "validation_holding", "README.md"), "w").write("# holding\n")
        for name, rows in (("ModCounted", [row(), row(), row(), row("unclassed")]), ("ModNoRecord", None),
                           ("ModBad", "bad"), ("ModOld", "old")):
            c = os.path.join(t, "design", "concepts", name)
            os.makedirs(os.path.join(c, "version"), exist_ok=True)
            json.dump({"mod": name, "version": "0.2.0", "state": "locked"},
                      open(os.path.join(c, "version", "VERSION.json"), "w"))
            json.dump({"stage": 5, "status": "locked", "history": []}, open(os.path.join(c, "stage.json"), "w"))
            json.dump({"stage": "offline_build"}, open(os.path.join(c, "version", "stage_record.json"), "w"))
            if rows == "bad":
                plant(t, name, "0.2.0", raw="{bad")
            elif rows == "old":
                plant(t, name, "0.1.0", [row()])
            elif rows is not None:
                plant(t, name, "0.2.0", rows)
        d = M.gather(t, live=False)
        svg = M.picture(d)
        check("0.2.0 · locked · 3 stops +1?" in svg, "the counted mod's row shows its count beside its version",
              svg[svg.find("0.2.0"):svg.find("0.2.0") + 60])
        check(svg.count("stops UNMEASURED") == 2, "no record, and a record of another version, read UNMEASURED",
              svg.count("stops UNMEASURED"))
        check("stops COULD NOT LOOK" in svg, "a bad record reads COULD NOT LOOK")
        orig = PS.reading
        PS.reading = lambda *a, **k: 1 / 0
        try:
            check(M.stops_text(t, "ModCounted", "0.2.0") == "stops COULD NOT LOOK", "a reader that raises reads "
                  "COULD NOT LOOK, and the page still builds")
        finally:
            PS.reading = orig
    finally:
        shutil.rmtree(t, ignore_errors=True)


LOG_LINES = [
    "# Conductor log\n",
    "2026-11-26T23:00:00Z — NEEDS CONDUCTOR (list_dispatch): ITEM_ONE_A_B: its outcome check still fails\n",
    "2026-11-27T12:00:00Z — NEEDS CONDUCTOR (list_dispatch): ITEM_ONE_A_B: its outcome check still fails\n",
    "a second line of that entry\n",
    "2026-11-28T09:00:00Z — NEEDS CONDUCTOR (list_dispatch): ITEM_ONE_A_B: its outcome check still fails\n",
    "2026-11-28T10:00:00Z — NEEDS CONDUCTOR (outside_review_lander): outside-review branch outside-review/x (tip a) is "
    "not landed: changes src/x.py\n",
    "2026-12-04 7:59 PM PST — ACCOUNT END switch\n",
    "2026-12-05T08:00:00Z — NEEDS CONDUCTOR (repairs_told): REPAIR_TOLD_ONE: told\n",
]


def t_a_range_takes_the_log_entries_in_it():
    es = CM.entries(LOG_LINES, CM.day_bound("2026-11-27T12:00:00Z"), CM.day_bound("2026-12-04", end=True))
    check(len(es) == 4, "the range keeps the four entries inside it (start inclusive, end exclusive)", len(es))
    check("a second line" in es[0]["text"], "a line in no form continues the entry above it", es[0]["text"])
    check(any(e["ts"] == dt.datetime(2026, 12, 5, 3, 59, tzinfo=UTC) for e in es),
          "a Pacific day as --until takes the whole day (7:59 PM PST 12-04 is in)")
    summer = CM.entries(["2026-07-05T06:59:59Z — last entry of July 4",
                         "2026-07-05T07:30:00Z — first entry of July 5"],
                        until=CM.day_bound("2026-07-04", end=True))
    check([e["body"] for e in summer] == ["last entry of July 4"],
          "a summer Pacific day ends at midnight daylight time", summer)
    check(CM.entries(LOG_LINES, CM.day_bound("2027-01-01"), None) == [], "a range with no entry reads 0 entries")
    t = tempfile.mkdtemp(prefix="cm_log_")
    try:
        p = os.path.join(t, "log.md")
        open(p, "w").writelines(LOG_LINES)
        exe = [sys.executable, os.path.join(HERE, "conductor_measure.py")]
        # budget: danger=a hung child stops the selftest; longest=under 1 s
        r = subprocess.run(exe + ["needs", "--log", p, "--since", "2027-01-01"], capture_output=True, text=True,
                           timeout=120)
        check(r.returncode == 0 and r.stdout.startswith("0 entries"), "an empty range exits 0 with 0 entries",
              (r.returncode, r.stdout))
        r = subprocess.run(exe + ["kinds", "--log", os.path.join(t, "absent.md")], capture_output=True, text=True,
                           timeout=120)
        check(r.returncode == 2 and "COULD NOT LOOK" in r.stdout, "a log that cannot be read exits 2 with its cause",
              (r.returncode, r.stdout))
    finally:
        shutil.rmtree(t, ignore_errors=True)


def t_needs_are_counted_by_cause_and_item():
    es = CM.entries(LOG_LINES)
    got = {c: (n, u) for c, n, u, _ in CM.needs(es)}
    check(got.get("check still fails") == (3, 1), "three lines on one item: 3 lines, 1 item", got)
    check(got.get("outside-review branch not landed") == (1, 1), "the lander's line has its own cause", got)
    check(got.get("other: repairs_told") == (1, 1), "a line no pattern knows is 'other: <source>'", got)


def _rec(ts, **kw):
    return json.dumps(dict({"timestamp": ts}, **kw)) + "\n"


def t_windows_are_counted_in_the_range():
    t = tempfile.mkdtemp(prefix="cm_win_")
    try:
        typed = {"type": "user", "promptSource": "typed", "origin": {"kind": "human"},
                 "message": {"role": "user", "content": "how is Ignition?"}}
        wake = dict(typed, message={"role": "user", "content": "wake. Fresh CONDUCTOR window: nobody typed this"})
        ring = {"type": "user", "origin": {"kind": "task-notification"}, "promptSource": "system",
                "message": {"role": "user", "content": "<task-notification>run ended</task-notification>"}}

        def asst(ctx, cmd=None):
            content = [{"type": "tool_use", "name": "Bash", "id": "x", "input": {"command": cmd}}] if cmd else []
            return {"type": "assistant", "message": {"usage": {"input_tokens": ctx}, "content": content}}
        with open(os.path.join(t, "w1.jsonl"), "w") as f:
            f.write(_rec("2026-11-26T10:00:00Z", **typed))                       # before the range
            f.write(_rec("2026-11-28T10:00:00Z", **wake))
            f.write(_rec("2026-11-28T10:01:00Z", **typed))
            f.write(_rec("2026-11-28T10:02:00Z", **ring))
            f.write(_rec("2026-11-28T10:03:00Z", **asst(410000, "python3 detached_helper.py launch A; "
                                                        "python3 fast_add.py open B --dry-run")))
            f.write(_rec("2026-11-28T12:03:00Z", **asst(1000, "python3 fast_add.py open C")))
        with open(os.path.join(t, "sdk.jsonl"), "w") as f:
            f.write(_rec("2026-11-28T10:00:00Z", **dict(typed, promptSource="sdk")))
        with open(os.path.join(t, "old.jsonl"), "w") as f:
            f.write(_rec("2026-11-20T10:00:00Z", **typed))
        ws = CM.windows(t, CM.day_bound("2026-11-27"), CM.day_bound("2026-11-30", end=True), peers=[])
        check(len(ws) == 1, "one window: the claude -p run and the window outside the range are not counted", ws)
        w = ws[0] if ws else {}
        check(w.get("his") == 1, "his typed message counts once; the wake prompt and the record before the range do not",
              w.get("his"))
        check(w.get("other") == 2, "the wake prompt and the task notification are inputs he did not send", w.get("other"))
        check(w.get("launches") == 2, "two launch commands (the --dry-run is not one)", w.get("launches"))
        lines = CM.window_lines(ws)
        check("1 reached the 400000-token line" in lines[1] and "2.0 hours" in lines[2], "the figures read", lines)
        try:
            CM.windows(os.path.join(t, "absent"), None, None, peers=[])
            check(False, "an absent folder raises")
        except OSError:
            check(True, "an absent folder raises")
    finally:
        shutil.rmtree(t, ignore_errors=True)


def main():
    for t in (t_count_reads_the_record, t_the_page_shows_the_count, t_a_range_takes_the_log_entries_in_it,
              t_needs_are_counted_by_cause_and_item, t_windows_are_counted_in_the_range):
        print(t.__name__)
        t()
    print("FAIL: %d check(s) failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
