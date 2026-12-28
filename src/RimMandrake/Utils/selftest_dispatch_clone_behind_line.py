#!/usr/bin/env python3
"""selftest_dispatch_clone_behind_line.py [LINE] — the DISPATCH_CLONE_BEHIND alarm fires on a dispatch clone that stays
behind, never on one tick of ordinary lag.

Instance (OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW): with the line at 5 min, single readings of 5.4-7.0 min that level on
the next tick opened the alarm 22 times 2026-11-16..11-24 (ops_watch/series/maturation.jsonl on Archmagi: no reading over
5 min lasted past one tick after 2026-11-20). The danger is timers running old code for long: 40 min on 2026-11-15 and
86 min on 2026-11-19. `5` as an argument replays the instance's line and fails; with no argument the shipped rule is read
from ops_watch_rules.json."""
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ops_watch as OW  # noqa: E402

FAILS = []


def check(ok, what):
    print("%s %s" % ("ok  " if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def main(argv):
    rules = json.loads((FIXTURE_ROOT / "Utils/ops_watch_rules.json").read_text())
    rows = rules if isinstance(rules, list) else next(v for v in rules.values()
                                                      if isinstance(v, list) and any(isinstance(r, dict) and r.get("key") == "maturation.clone_behind_min" for r in v))
    rule = next(r for r in rows if isinstance(r, dict) and r.get("key") == "maturation.clone_behind_min")
    line = float(argv[0]) if argv else rule["value"]
    for blip in (5.4, 6.0, 6.8, 7.0):
        check(not OW._cmp(blip, rule["op"], line), "a one-tick lag of %.1f min does not alarm (line %s %g)" % (blip, rule["op"], line))
    for stuck in (40.0, 86.1):
        check(OW._cmp(stuck, rule["op"], line), "a clone stuck %.1f min behind alarms (line %s %g)" % (stuck, rule["op"], line))
    # RIMMANDRAKE_FIND_WHAT_DROPPED_REVIEW_RECORD_LINE_DISPATCH_CLONE_STUCK: a clone stuck by a refused sync said only
    # "behind 52"; the refusal (its text and the path) was in the reading's clone_sync and never reached the alarm line
    refusal = ("sync: REFUSED: 1 dirty file(s) really overlap upstream's change: "
               "infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl")
    now = 1796155358
    with tempfile.TemporaryDirectory() as td:
        Path(td, "reading.json").write_text(json.dumps({
            "at": now, "clone_sync": refusal,
            "clone": {"measured": True, "behind": 52, "ahead": 0, "behind_min": 40.0, "level_pac": "12:02 PM"},
            "hand_acts": {"overdue": 0}}), encoding="utf-8")
        with patch.dict(os.environ, {"RM_MATURATION_DISPATCH_DIR": td, "RM_UPKEEP_DIR": td}):
            got = OW.c_maturation(now, {}, {})["maturation.clone_behind_min"]
    check(got.get("v") == 40.0 and (got.get("x") or {}).get("sync") == refusal,
          "the clone alarm's reading carries the complete refusal: %r" % (got.get("x"),))
    print("FAIL %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
