#!/usr/bin/env python3
"""Selftest: the shipped-settings matrix probe reads the SurfaceRandom report line as written by the fuzz.
Offline, no build, no game. Cause (2026-11-29, VV_MATRIX_RED): the fuzz line changed wording (464e69c624) and the
probe's one regex kept the old words, so every surface_random family read "unparsed" and UNMEASURED, and the matrix FAIL.
Proves:
  P1  FlowKernelFuzz.cs holds the report line and ShippedMatrixProbe.cs holds one count pattern per check in it
  P2  each probe pattern matches the line that the fuzz format makes, and captures the count of its own check
  P3  the old wording (before 464e69c624) is not what the fuzz writes now, so a stale pattern is a red here
Run: python3 src/RimMandrake/Utils/selftest_vv_surface_random_parse.py [--probe <ShippedMatrixProbe.cs copy>]
(--probe reads another copy of the probe, to replay the failing instance: the probe before the fix reads red)
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "FlowWorks", "Source", "SelfTest")
FUZZ = os.path.join(SRC, "FlowKernelFuzz.cs")
PROBE = os.path.join(SRC, "VV", "ShippedMatrixProbe.cs")
FAILS = []


def check(name, ok, detail=""):
    print("%s %s %s" % ("ok  " if ok else "FAIL", name, "" if ok else detail))
    if not ok:
        FAILS.append(name)


def main():
    fuzz = open(FUZZ, encoding="utf-8").read()
    path = sys.argv[sys.argv.index("--probe") + 1] if "--probe" in sys.argv else PROBE
    probe = open(path, encoding="utf-8").read()
    m = re.search(r'string line = \$"(\{total\} scenes: [^"]*)";', fuzz)
    check("P1 the fuzz report line is found", bool(m))
    a = probe.find('fam.StartsWith("surface_random"))\n')
    b = probe.find('fam == "hose"', a)
    block = probe[a:b] if a >= 0 and b > a else ""
    pats = re.findall(r'Regex\.Match\(r, @"([^"]*)"\)', block)
    check("P1 the probe holds count patterns for the surface_random family", len(pats) >= 1, "found %d" % len(pats))
    if not m or not pats:
        return
    # one distinct number per placeholder, in order of appearance
    counter = [100]

    def sub(mm):
        counter[0] += 1
        return str(counter[0])
    line = "OK: " + re.sub(r"\{[^}]*\}", sub, m.group(1))
    # the checks the line counts: each one's count is the number just before its own words
    want = {}
    for words in ("not at rest", "with a recurring state", "unbalanced", "with a wet step"):
        mm = re.search(r"(\d+) " + re.escape(words), line)
        check("P2 the line names the check '%s'" % words, bool(mm), line)
        if mm:
            want[words] = mm.group(1)
    got = []
    for p in pats:
        mm = re.search(p.replace("(\\d+)", "(\\d+)"), line)
        got.append(mm.group(1) if mm else None)
    for words, num in want.items():
        check("P2 some probe pattern captures the count of '%s'" % words, num in got, "line: %s | captured: %s" % (line, got))
    check("P2 every probe pattern matches the line", all(g is not None for g in got), "line: %s | captured: %s" % (line, got))
    check("P3 the fuzz no longer writes the old 'by pulse 150' wording", "not at rest by pulse 150" not in fuzz)


if __name__ == "__main__":
    main()
    print("FAILED: %s" % FAILS if FAILS else "ALL OK")
    sys.exit(1 if FAILS else 0)
