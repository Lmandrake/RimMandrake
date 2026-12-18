#!/usr/bin/env python3
"""selftest_scratch_reap_pressure_line.py — the root disk's two-days line has one decider
(design/specs/2026-12-17-root-two-days-line/boundary.md; RIMMANDRAKE_CENSUS_WHAT_HOLDS_THE_ARCHMAGI_ROOT_DISK_FLAG).

Reads temp rules files and the frozen settings fixture only (selftest_tests_read_no_live_settings bars the shipped
file); changes nothing on the machine.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scratch_reap as s  # noqa: E402

FAILS = []
WORST_DAY_GB = 166.7    # growth.jsonl, 2026-11-05 to 2026-12-17: the worst fall of free space on / in any 24 h
FIXTURE = HERE.parent / "rimflow" / "fixtures" / "settings" / "Utils" / "ops_watch_rules.json"


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def target(path, tag):
    return [t for t in json.loads(Path(path).read_text())["targets"]
            if t.get("tag") == tag and t.get("key") == "disk.root_free_gb"]


def rules_with(value):
    d = tempfile.mkdtemp(prefix="selftest_scratch_reap_pressure_line_")
    p = Path(d) / "rules.json"
    p.write_text(json.dumps({"targets": [{"key": "disk.root_free_gb", "op": "<", "value": 210, "tag": "DISK_LOW"},
                                         {"key": "disk.root_free_gb", "op": "<", "value": value,
                                          "tag": "DISK_TWO_DAYS"}]}))
    return p


def t_the_line_is_read_from_the_rule():
    os.environ.pop("SCRATCH_REAP_PRESSURE_GB", None)
    os.environ["RM_OPS_WATCH_RULES"] = str(rules_with(123))
    ok(s.pressure_line_gb() == 123.0, "the-line-is-read-from-the-rule: a rule of 123 gives 123 (%s)" % s.pressure_line_gb())
    real_free, real_tmp = s.free_gb, s.tmp_reading
    s.free_gb, s.tmp_reading = (lambda path=None: 200.0), (lambda: None)
    try:
        calm = s.apply_pressed()
        os.environ["RM_OPS_WATCH_RULES"] = str(rules_with(300))
        pressed = s.apply_pressed()
    finally:
        s.free_gb, s.tmp_reading = real_free, real_tmp
    ok(not calm and pressed, "the-line-is-read-from-the-rule: 200 GB free is calm under a rule of 123 and pressed under "
                             "a rule of 300 (%s, %s)" % (calm, pressed))


def t_an_unreadable_rule_falls_back():
    os.environ.pop("SCRATCH_REAP_PRESSURE_GB", None)
    os.environ["RM_OPS_WATCH_RULES"] = "/nonexistent/ops_watch_rules.json"
    ok(s.pressure_line_gb() == s.PRESSURE_GB, "an-unreadable-rule-falls-back: no rules file gives PRESSURE_GB (%s)"
       % s.pressure_line_gb())
    os.environ["SCRATCH_REAP_PRESSURE_GB"] = "7"
    ok(s.pressure_line_gb() == 7.0, "an-unreadable-rule-falls-back: SCRATCH_REAP_PRESSURE_GB overrides the fallback (%s)"
       % s.pressure_line_gb())
    os.environ["RM_OPS_WATCH_RULES"] = str(rules_with(123))
    ok(s.pressure_line_gb() == 7.0, "an-unreadable-rule-falls-back: SCRATCH_REAP_PRESSURE_GB overrides the rule")
    os.environ.pop("SCRATCH_REAP_PRESSURE_GB", None)


def t_the_fallback_equals_the_rule():
    fixture = target(FIXTURE, "DISK_TWO_DAYS")
    ok(len(fixture) == 1 and float(fixture[0]["value"]) == s.PRESSURE_GB,
       "the-fallback-equals-the-rule: PRESSURE_GB %s equals the rule in the settings fixture %s" % (s.PRESSURE_GB,
                                                                                                  fixture))


def t_the_line_holds_two_measured_worst_days():
    line = float(target(FIXTURE, "DISK_TWO_DAYS")[0]["value"])
    low = float(target(FIXTURE, "DISK_LOW")[0]["value"])
    ok(line >= 2 * WORST_DAY_GB and line > low,
       "the-line-holds-two-measured-worst-days: %s >= 2 x %s and > the DISK_LOW line %s" % (line, WORST_DAY_GB, low))


def main():
    saved = {k: os.environ.get(k) for k in ("RM_OPS_WATCH_RULES", "SCRATCH_REAP_PRESSURE_GB")}
    try:
        t_the_line_is_read_from_the_rule()
        t_an_unreadable_rule_falls_back()
        t_the_fallback_equals_the_rule()
        t_the_line_holds_two_measured_worst_days()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
