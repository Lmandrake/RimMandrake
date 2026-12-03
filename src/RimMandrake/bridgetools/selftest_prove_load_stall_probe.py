#!/usr/bin/env python3
"""Offline test of prove_load_stall_probe.spinners: the cpuSeconds delta between two jawa/load_stall_probe readings.

Found live 2026-12-02 on ArchSmall: the companion's native thread rows (Toolhelp32 + GetThreadTimes, C# finding 17 of
the 2026-12-01 bridge review) carry id and cpuSeconds and no state, so the old delta step died on KeyError('state') and
named no spinner. No game is needed. Exit 0 = PASS."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prove_load_stall_probe as P  # noqa: E402  importing must not connect to a game

FAILS = []


def check(ok, msg):
    print("%s %s" % ("ok  " if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def reading(rows):
    return {"probe": {"topThreads": rows}}


def main():
    a = reading([{"id": 1, "cpuSeconds": 10.0}, {"id": 2, "cpuSeconds": 5.0}])
    b = reading([{"id": 1, "cpuSeconds": 11.0}, {"id": 2, "cpuSeconds": 25.0}, {"id": 3, "cpuSeconds": 4.0}])
    lines = P.spinners(a, b)
    check(lines and "thread 2: +20.0s" in lines[0], "native rows with no state name the biggest spinner first: %s" % lines[:1])
    check(any("thread 3: +4.0s" in x for x in lines), "a thread absent from the first reading counts from 0 s")
    check(not any("state=" in x for x in lines), "a row with no state prints no invented state")
    old = reading([{"id": 7, "cpuSeconds": 1.0, "state": "Running", "waitReason": None}])
    new = reading([{"id": 7, "cpuSeconds": 3.0, "state": "Running", "waitReason": None}])
    check(any("state=Running" in x for x in P.spinners(old, new)), "a managed row keeps its state")
    empty = P.spinners(reading([]), reading([]))
    check(len(empty) == 1 and "UNMEASURED" in empty[0], "no thread rows is UNMEASURED, never an empty table: %s" % empty)
    bad = P.spinners({"probe_error": "x"}, reading([]))
    check(len(bad) == 1 and "UNMEASURED" in bad[0], "a failed reading is UNMEASURED: %s" % bad)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
