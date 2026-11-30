#!/usr/bin/env python3
"""selftest_ops_alarm_line.py -- ops watch's load alarm reads its own line, not the launch gates' line.

Page: design/specs/2026-11-29-machine-load-watch/boundary.md (promise the-alarm-reads-its-own-line). Item:
RELAPSE_DISK_FIX_DIED_TWICE. Incident disk-20261130002131 relapsed twice in 24 h on 2026-11-30 because the alarm rang
at the line that every launch gate steers the load to: the load hovers on that line, and each crossing read as a fix
that died. list_dispatch.json alarm_load_per_core gives the alarm a line of its own; absent, it is the launch line.
The unit cases call machine_line with a stated cfg; the last case runs the real `ops_watch.py run --family disk` CLI on
the rules fixture (the harness of selftest_ops_watch_machine_load.py). No ssh runs."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import selftest_ops_watch_machine_load as T  # noqa: E402  (its harness: cli_pass, the fixture, check)

ML, KEY = T.ML, T.KEY


def t_the_alarm_reads_its_own_line():
    lane = {"machine_load_per_core": 1, "alarm_load_per_core": 2}
    between = {"load1": 20, "load5": 20, "load15": 20, "cores": 14}
    over, why = ML.sustained_over(between, lane)
    T.check("alarm line: a load between the launch line (14) and the alarm line (28) rings nothing", over is False, why)
    over, why = ML.sustained_over({"load1": 30, "load5": 29, "load15": 28, "cores": 14}, lane)
    T.check("alarm line: a load that stays at or over the alarm line rings", over is True, why)
    T.check("alarm line: the cause names the alarm line and its key",
            "28" in str(why) and "alarm_load_per_core" in str(why), why)
    over, why = ML.sustained_over(between, {"machine_load_per_core": 1})
    T.check("alarm line: with no alarm_load_per_core the alarm line is the launch line", over is True, why)
    for bad in ({"machine_load_per_core": 1, "alarm_load_per_core": 0},
                {"machine_load_per_core": 1, "alarm_load_per_core": "two"},
                {"machine_load_per_core": 1, "alarm_load_per_core": True},
                {"machine_load_per_core": 2, "alarm_load_per_core": 1}):
        over, why = ML.sustained_over(between, bad)
        T.check("alarm line: %r is no verdict, with its cause" % (bad,),
                over is None and "alarm_load_per_core" in str(why), why)
    held, _n = ML.hand_hold(between, lane)
    o2, _w = ML.over_line(between, lane)
    T.check("alarm line: the launch gates still hold at the launch line", bool(held) and o2 is True, (held, o2))


def t_the_real_pass_rings_at_the_alarm_line():
    fx = ML.lane_cfg(T.FIXTURE_ROOT / "rimflow/list_dispatch.json")
    line = float(fx.get("alarm_load_per_core") or fx["machine_load_per_core"]) * 14
    k, al, _b = T.cli_pass("alarm_line", dict(T.all_quiet(), here=T.text(line + 3, line + 2, line + 1, 14)))
    pt = k.get(KEY) or {}
    T.check("pass: the real disk pass rings over the fixture's alarm line and names it in the cause",
            pt.get("v") == 1 and ("%g" % line) in str((pt.get("x") or {}).get("cause"))
            and len(T.alarms_for(al)) == 1, pt)
    lp = k.get("disk.load5_here") or {}
    T.check("pass: the load point carries the alarm line beside the launch line",
            (lp.get("x") or {}).get("alarm_line") == line, lp.get("x"))


def main():
    t_the_alarm_reads_its_own_line()
    t_the_real_pass_rings_at_the_alarm_line()
    print("\n%s: %d failure(s)" % ("FAIL" if T.FAILS else "PASS", len(T.FAILS)))
    return 1 if T.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
