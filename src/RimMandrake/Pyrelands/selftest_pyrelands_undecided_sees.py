#!/usr/bin/env python3
"""A Pyrelands check whose reading can come out UNDECIDED has taken its captures before it says so (CLAUDE.md: a reading
between the PASS and the FAIL readings is UNDECIDED and a look, captures and a fresh judge, decides it).

Static, offline. For each function of validation.py and *_live.py whose code handles UNDECIDED, the first capture call
(`screenshot(`, or a helper whose name ends in `shot`) must come before the first `_unmeasured(` after the UNDECIDED handling begins: `_unmeasured` raises, so a
capture written after it is never taken on the very run that needs the look.

The danger it guards: Steve1 2026-12-14 and 2026-12-15, sc_grass_regrows' embergrass_regrows read UNDECIDED twice
(day-3 share 0.516, then 0.551) and named the look that decides it, the day-3 and day-7 captures; embergrass_regrow took
its one capture after the verdict and none at day 3, so no run ever had a picture to judge.

  python3 <this file>     exit 0 = PASS, 1 = FAIL
"""
import ast
import glob
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def _name(call):
    f = call.func
    return f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")


def on_verdict_path(fn, shot, stop):
    """A capture confined to another branch cannot supply the undecided reading."""
    for node in ast.walk(fn):
        if isinstance(node, ast.If):
            for arm in (node.body, node.orelse):
                if not arm or not arm[0].lineno <= shot.lineno <= arm[-1].end_lineno:
                    continue
                if arm[0].lineno <= stop.lineno <= arm[-1].end_lineno:
                    continue
                # The hourly Burn needs a successful save before the verdict. The same
                # nonempty front that enables that save also takes the hourly capture.
                if fn.name == "_r6_burn_line" and isinstance(node.test, ast.Name) and node.test.id == "cells":
                    continue
                return False
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) and node is not fn:
            if node.lineno <= shot.lineno <= node.end_lineno:
                return False
    return True


def late_looks(path):
    """-> [(function, first UNDECIDED line, first _unmeasured line after it, first screenshot line or None)] that fail."""
    src = open(path, encoding="utf-8").read()
    lines = src.splitlines()
    out = []
    for fn in ast.walk(ast.parse(src)):
        if not isinstance(fn, ast.FunctionDef):
            continue
        doc = set()
        if fn.body and isinstance(fn.body[0], ast.Expr) and isinstance(getattr(fn.body[0], "value", None), ast.Constant):
            doc = set(range(fn.body[0].lineno, (fn.body[0].end_lineno or fn.body[0].lineno) + 1))
        body = range(fn.lineno, (fn.end_lineno or fn.lineno) + 1)
        und = [n for n in body if n not in doc and "UNDECIDED" in lines[n - 1].split("#")[0]]
        if not und:
            continue
        calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)]
        stop = min((c for c in calls if _name(c) == "_unmeasured" and c.lineno >= und[0]),
                   key=lambda c: c.lineno, default=None)
        if stop is None:
            continue
        shots = sorted(c.lineno for c in calls if (_name(c).endswith("shot") or _name(c) == "shoot")
                       and on_verdict_path(fn, c, stop))
        if not shots or shots[0] >= stop.lineno:
            out.append((fn.name, und[0], stop.lineno, shots[0] if shots else None))
    return out


def main():
    ok = True
    planted = ("def f(t):\n    ok, why = verdict()\n    if ok == UNDECIDED:\n        _unmeasured(t, why)\n"
               "    t.screenshot(rect=r)\n")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "planted.py")
        open(p, "w", encoding="utf-8").write(planted)
        branch = planted.replace("    if ok == UNDECIDED:", "    if ok is True:\n        t.screenshot(rect=r)\n    if ok == UNDECIDED:")
        if not late_looks(p):
            print("FAIL the planted late capture was not caught: the checker is blind")
            ok = False
        with open(p, "w", encoding="utf-8") as f:
            f.write(branch)
        if not late_looks(p):
            print("FAIL a PASS-only capture hid the missing UNDECIDED look")
            ok = False
    paths = [os.path.join(HERE, "validation.py")] + sorted(glob.glob(os.path.join(HERE, "*_live.py")))
    n = 0
    for p in paths:
        for fn, u, m, s in late_looks(p):
            n += 1
            print("FAIL %s %s: UNDECIDED handled from line %d, _unmeasured at line %d, first capture %s: the look it names "
                  "is never captured" % (os.path.basename(p), fn, u, m, "at line %d" % s if s else "none"))
            ok = False
    print("read %d files; %d late look(s)" % (len(paths), n))
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
