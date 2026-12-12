#!/usr/bin/env python3
"""selftest_paused_alarm_line.py [LINE] — the MATURATION_PAUSED alarm fires on a mod that stays paused, never on a pause
that the pipeline clears by itself within the hour.

Instance (OPS_MATURATION_MOD_PAUSED_FYEB_TQUY): with the line at "any paused mod" (count > 0), the alarm rang five times
on 2026-12-11 (ops_watch/alarms_log.jsonl on Archmagi: crossed 06:52Z, 09:52Z, 14:34Z, 19:58Z, 22:45Z), each ring an
Operations run and a work bundle. Two of the five rang on pauses that cleared within the hour with no hand
(maturation dispatch ticks.jsonl: FlowWorks cards_open 06:38Z-07:07Z, 29 min; Ignition stopped 14:20Z-15:02Z, 42 min;
DirectSun stopped 20:32Z-21:05Z, 33 min). Over 2026-11-15..12-12, 320 pause episodes: median 17 min, 75% under 54 min.
The danger is a mod that sits paused with nobody acting: DirectSun stopped 149 min (12-11 15:19Z), FlowWorks ceiling
2933 min (11-16), Graffiti coverage_stop 1387 min (11-17). The line is 60 min, the same hour as the idle-advancing
alarm (OPS_MATURATION_IDLE_ADVANCING_MOD, the owner 2026-11-14).

`0` as an argument replays the old line (any pause rings) and fails; with no argument the shipped rule is read from
ops_watch_rules.json. The paused clock is maturation_autonomy._klass's paused_since: it runs while the mod stays in the
paused class, whatever pause reason the tick gives it, and ends when the mod leaves that class."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from unittest.mock import DEFAULT, patch

HERE = Path(__file__).resolve().parent
FIXTURE_ROOT = HERE.parent / "rimflow/fixtures/settings"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
import ops_watch as OW  # noqa: E402
import maturation_autonomy as MA  # noqa: E402

FAILS = []


def check(ok, what):
    print("%s %s" % ("ok  " if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def rule_rows():
    rules = json.loads((FIXTURE_ROOT / "Utils/ops_watch_rules.json").read_text())
    return rules, next(r for r in rules["targets"] if isinstance(r, dict) and r.get("key") == "maturation.paused")


def reading(paused):
    """paused: {mod: minutes paused} -> the dispatch reading.json that ops_watch reads."""
    return {"at": 1797040000, "clone": {"measured": True, "behind": 0, "ahead": 0, "behind_min": 0.0},
            "hand_acts": {"overdue": 0},
            "paused": ["%s: PAUSED x" % m for m in paused],
            "mods": {m: {"klass": "paused", "paused_min": n, "for_min": n} for m, n in paused.items()}}


def alarm_for(rd, rules):
    with tempfile.TemporaryDirectory() as td:
        Path(td, "reading.json").write_text(json.dumps(rd), encoding="utf-8")
        # The other readings can consult live state, and the tick journal check can write a live receipt.
        with (
            patch.dict(os.environ, {"RM_MATURATION_DISPATCH_DIR": td}),
            patch.multiple(OW, list_gate_blind=DEFAULT, list_idle_room=DEFAULT,
                           placeholder_switches=DEFAULT, tick_peak_reading=DEFAULT),
        ):
            got = OW.c_maturation(rd["at"], rules, {})["maturation.paused"]
    return got


LINE_ARG = []


def rule_under_test():
    rules, rule = rule_rows()
    if LINE_ARG:
        rule["paused_min"] = float(LINE_ARG[0])
    return rules, rule, rule.get("paused_min", 0)


def t_a_pause_the_pipeline_clears_within_the_line_does_not_ring():
    rules, rule, line = rule_under_test()
    # the measured pauses that cleared by themselves within the hour (2026-12-11)
    for mod, n in (("FlowWorks", 29), ("Ignition", 42), ("DirectSun", 33), ("WreckedMachines", 1)):
        got = alarm_for(reading({mod: n}), rules)
        check(got.get("m") == "MEASURED" and not OW._cmp(got.get("v"), rule["op"], rule["value"]),
              "a %s pause of %d min does not ring (line %s min; read %r)" % (mod, n, line, got.get("v")))
    if not LINE_ARG:
        got = alarm_for(reading({"DirectSun": 59}), rules)
        check(got.get("v") == 0 and (got.get("x") or {}).get("brief") == 1,
              "a 59-minute pause is brief and does not count (read %r)" % got)
    got = alarm_for(reading({"DirectSun": 149, "Ignition": 20}), rules)
    check(got.get("v") == 1 and (got.get("x") or {}).get("brief") == 1,
          "two paused mods, one past the line: the count is 1 and the brief one is still said (read %r %r)" % (
              got.get("v"), got.get("x")))


def t_a_pause_past_the_line_rings_and_names_the_mod():
    rules, rule, line = rule_under_test()
    if not LINE_ARG:
        check(line == 60, "the alarm rule fixture uses 60 min (read %r)" % line)
        rd = reading({"DirectSun": 60})
        rd["mods"]["DirectSun"]["for_min"] = 0  # its pause reason just changed
        got = alarm_for(rd, rules)
        first = (got.get("x") or {}).get("first") or []
        check(got.get("v") == 1 and OW._cmp(got.get("v"), rule["op"], rule["value"])
              and any("DirectSun" in entry and re.search(r"\b60 min\b", entry) for entry in first),
              "a 60-minute pause with a reset class clock rings and names its duration (read %r)" % got)
    # the measured pauses that sat with nobody acting
    for mod, n in (("DirectSun", 149), ("FlowWorks", 2933), ("Graffiti", 1387)):
        got = alarm_for(reading({mod: n}), rules)
        check(OW._cmp(got.get("v"), rule["op"], rule["value"]) and mod in str((got.get("x") or {}).get("first")),
              "a %s pause of %d min rings and names the mod (read %r %r)" % (mod, n, got.get("v"), got.get("x")))


def t_the_paused_clock_spans_pause_reasons():
    # one paused stretch, whatever the pause reason; it ends when the mod leaves the paused class
    s, t0 = {}, 1797000000.0
    row = {"decision": "cards_open", "why": "card open"}
    MA._klass({}, s, row, t0, {})
    check(row.get("klass") == "paused" and row.get("paused_min") == 0, "a new pause reads 0 min (read %r %r)" % (
        row.get("klass"), row.get("paused_min")))
    row = {"decision": "blocked", "why": "no walk_stage.json"}
    MA._klass({}, s, row, t0 + 40 * 60, {})
    check(row.get("paused_min") == 40 and row.get("for_min") == 0,
          "a new pause reason keeps the paused clock (40 min) though the class clock restarts (read %r, for %r)" % (
              row.get("paused_min"), row.get("for_min")))
    row = {"decision": "owner", "why": "his walk"}
    MA._klass({}, s, row, t0 + 50 * 60, {})
    check(row.get("paused_min") is None and "paused_since" not in s,
          "a mod that leaves the paused class has no paused clock (read %r, state %r)" % (row.get("paused_min"), s))
    row = {"decision": "stopped", "why": "run x ended"}
    MA._klass({}, s, row, t0 + 55 * 60, {})
    check(row.get("paused_min") == 0, "a later pause starts its own clock (read %r)" % row.get("paused_min"))
    rd = MA.annotate({"mods": {}}, [dict(row, mod="M")])
    check(rd["mods"]["M"].get("paused_min") == 0, "the dispatch reading carries paused_min (read %r)" % rd["mods"]["M"])


def t_a_reading_without_paused_min_reads_the_class_clock():
    rules, _, line = rule_under_test()
    for n in (149, 0):
        old = reading({"DirectSun": n})
        del old["mods"]["DirectSun"]["paused_min"]
        got = alarm_for(old, rules)
        check(got.get("v") == int(n >= line),
              "a legacy pause uses its %d-minute class clock (read %r)" % (n, got.get("v")))
    old["mods"]["DirectSun"].pop("for_min")
    got = alarm_for(old, rules)
    check(got.get("v") == 1, "a pause with neither clock counts (read %r)" % got.get("v"))


def main(argv):
    LINE_ARG[:] = argv
    t_a_pause_the_pipeline_clears_within_the_line_does_not_ring()
    t_a_pause_past_the_line_rings_and_names_the_mod()
    t_the_paused_clock_spans_pause_reasons()
    t_a_reading_without_paused_min_reads_the_class_clock()
    print("FAIL %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
