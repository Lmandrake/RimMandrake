#!/usr/bin/env python3
"""Selftest: the Stage 6 exit reader's `_site_shown` reads an evidence string that names several paths.

Danger guarded: a visit row whose `evidence` lists its files as one string ("a.log; b.json") or as a glob
("grav_*.json") read "site_checked true with nothing to show it" though every file is on disk, so the exit reader
refused eleven GimmeSomeSlack 0.4.0 visit 1 checks for form alone (2026-12-10). The reader must still refuse a row
whose named files are all missing, and a row with no evidence and no site reading.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import maturation as M  # noqa: E402

FAILS = []


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def main():
    with tempfile.TemporaryDirectory() as root:
        d = os.path.join(root, "ev")
        os.makedirs(os.path.join(d, "caps"))
        for n in ("a.log", "grav_on.json", "grav_off.json"):
            open(os.path.join(d, n), "w").write("x")
        a, gon = os.path.join(d, "a.log"), os.path.join(d, "grav_on.json")
        miss = os.path.join(d, "missing.log")
        ok(M._site_shown(root, {"evidence": a}), "one path on disk: shown")
        ok(M._site_shown(root, {"evidence": "%s; %s" % (miss, a)}),
           "two paths joined by '; ', the second on disk: shown")
        ok(M._site_shown(root, {"evidence": "%s; grav_off.json" % gon}), "first of a '; ' list on disk: shown")
        ok(M._site_shown(root, {"evidence": os.path.join(d, "grav_*.json")}), "a glob that matches a file: shown")
        ok(M._site_shown(root, {"evidence": "ev/a.log; other"}), "a repo-relative path in a '; ' list: shown")
        ok(M._site_shown(root, {"evidence": [miss, a]}), "a list, one path on disk: shown")
        # must stay refused
        ok(not M._site_shown(root, {"evidence": "%s; %s" % (miss, os.path.join(d, "gone.json"))}),
           "every path of a '; ' list missing: not shown")
        ok(not M._site_shown(root, {"evidence": os.path.join(d, "nomatch_*.json")}),
           "a glob that matches nothing: not shown")
        ok(not M._site_shown(root, {"evidence": os.path.join(d, "caps")}), "a folder alone is not a file: not shown")
        ok(not M._site_shown(root, {"evidence": "ev/cap*"}), "a glob matching only a folder: not shown")
        ok(not M._site_shown(root, {}), "no evidence and no site reading: not shown")
        ok(not M._site_shown(root, {"evidence": " ; "}), "an evidence string of separators only: not shown")
        ok(M._site_shown(root, {"site": {"cells": 3}}), "a non-empty site reading: shown")
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
