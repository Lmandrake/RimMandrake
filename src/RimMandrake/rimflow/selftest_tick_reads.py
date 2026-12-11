#!/usr/bin/env python3
"""selftest_tick_reads.py: the promises of design/specs/2026-12-11-dispatch-tick-reads/boundary.md.

    python3 src/RimMandrake/rimflow/selftest_tick_reads.py

Offline: a throwaway directory only; no live ledger, unit, game or model is read.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))

import tick_reads as TR  # noqa: E402

FAILS = []


def check(cond, what):
    if not cond:
        FAILS.append(what)
        print("FAIL: %s" % what)


def t_instrument_counts_opens_and_scans():
    with tempfile.TemporaryDirectory() as d:
        a, b, c = (os.path.join(d, n) for n in ("a.jsonl", "b.jsonl", "c.jsonl"))
        for p, n in ((a, 1048576), (b, 2 * 1048576), (c, 10)):
            with open(p, "w") as f:
                f.write("x" * n)
        rr = TR.Reads()
        for p in (a, b, a, b, a):
            rr.hook("open", (p, "r", os.O_RDONLY))
        rr.hook("open", (c, "a", os.O_WRONLY | os.O_APPEND))      # an append is no read
        rr.hook("open", (c, None, os.O_WRONLY | os.O_CREAT))      # os.open for writing is no read
        rr.hook("open", (3, "r", os.O_RDONLY))                    # a descriptor names no path
        check(rr.opens[a] == 3 and rr.opens[b] == 2, "opens counted per path: %s" % dict(rr.opens))
        check(c not in rr.opens, "a write open counted as a read")
        check(abs(rr.mb[a] - 3.0) < 1e-6 and abs(rr.mb[b] - 4.0) < 1e-6, "megabytes summed per open: %s" % dict(rr.mb))
        led = rr.ledger([a, b])
        check(led["ledger_scans_min"] == 2 and led["ledger_scans_max"] == 3 and led["ledger_opens"] == 5,
              "whole scans = opens of the least-opened ledger file: %s" % led)
        check(rr.ledger([a, b, c])["ledger_scans_min"] == 0, "a ledger file never opened means no whole scan")
        rr.hook("subprocess.Popen", ("git", ["git", "rev-parse", "HEAD", "--x"], None, None))
        check(rr.procs == ["git rev-parse HEAD"], "subprocess heads recorded: %s" % rr.procs)


def main():
    t_instrument_counts_opens_and_scans()
    if FAILS:
        print("FAILED %d" % len(FAILS))
        return 1
    print("selftest_tick_reads: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
