#!/usr/bin/env python3
"""No Pyrelands live check pays a clock wait that no read uses (his order of 2026-12-14 11:14 PM: remove every
redundant or wasteful pause and delay from every test).

Static, offline. Reads validation.py and every *_live.py beside it. A `for` or `while` loop ending in a clock wait apart from local bookkeeping
(`_wait`, `_wait_raw`, `t.wait_ticks`) pays that wait once more after its last pass; that last wait feeds
a read only when the code after the loop reads what the time made. Each such loop is either listed in KEEP with the
read that needs its last wait, or it is a FAIL: the last pass's wait is waste.

Measured on Steve1, 2026-12-15 (RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_2): `_ten_ash_fertility_watered`
waited 10,000 ticks after its fifth and last read (sc_ash_watered: 55,200 ticks, 138 s), and `ashfall_drifts` 2,500
ticks after its fourth (P_ashfall_drifts: 14,000 ticks, 58 s); nothing after either loop reads the map's clock.

The danger it guards: a wait with no read costs game-clock time on every live run (83% of a Pyrelands run is the clock,
design/RimMandrake/scene_sitting_Pyrelands_2026-12-14.md), and a long clock advance is a risk of its own (a downed
colonist stops a chain; his order).

  python3 <this file>     exit 0 = PASS, 1 = FAIL
"""
import ast
import glob
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
WAITS = ("_wait", "_wait_raw", "wait_ticks")

# function -> why the loop's last wait is read after the loop
KEEP = {
    "rite_hook_alone": "the second forced beat's offer happens inside that wait; ProbeHook after the loop reads it",
    "_ten_walk_season": "the bar reads 'over a day': four reads a quarter-day apart and the last quarter closes the day",
}


# (chain function, the call that needs a clock window, the call that only spends clock) -> why the first goes first.
# sc_three_skies, Steve1 2026-12-15: the site loads at 13.2h; _sky_lightning spends ~8 game hours (two skies, ten
# 1,000-tick windows each) and then _ten_cinderfall waited ~13 h for its 10h-14h capture window (run 1381 s, 60,489
# ticks). Lightning strikes do not read the hour, so the window-bound captures go first.
ORDER = [
    ("cinderfall", "_ten_cinderfall", "_sky_lightning",
     "the 10h-14h capture window is open when the site loads; the lightning windows do not read the hour"),
    # the after-run of 2026-12-15: cinderfall_distinct (two weathers blended in) spent ~2 h from the quiet save's 10.9h,
    # skies_noon was saved at ~12.9h, and the AshFall capture after its 1.8 h sky settle read 14.70h: a FAIL by the clock
    ("cinderfall", "_ten_cinderfall", "_weather_pair",
     "the distinct check blends two weathers in (~2 game hours) and does not read the hour"),
]


def call_order(path, fn_name, first, then):
    """-> (line of `first`, line of `then`) inside function fn_name, each None when absent."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef) and fn.name == fn_name:
            lines = {}
            for node in ast.walk(fn):
                if isinstance(node, ast.Call) and _name(node) in (first, then):
                    lines.setdefault(_name(node), node.lineno)
            return lines.get(first), lines.get(then)
    return None, None


def _name(call):
    f = call.func
    return f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")


def trailing_waits(path):
    """-> [(function, loop line, wait line)] for loops ending in a clock wait apart from local bookkeeping."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    out = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for node in ast.walk(fn):
            if isinstance(node, (ast.For, ast.While)) and node.body:
                # A local counter or saved sample after the wait consumes no game time or game state.
                last = None
                for statement in reversed(node.body):
                    if isinstance(statement, (ast.Assign, ast.AnnAssign, ast.AugAssign)) and not any(
                            isinstance(child, (ast.Call, ast.Attribute, ast.Await)) for child in ast.walk(statement)):
                        continue
                    last = statement
                    break
                if isinstance(last, ast.Expr) and isinstance(last.value, ast.Call) and _name(last.value) in WAITS:
                    out.append((fn.name, node.lineno, last.lineno))
    return out


def check(paths):
    """-> (fails, kept, n_files)."""
    fails, kept = [], []
    for p in paths:
        for fn, loop, wait in trailing_waits(p):
            row = "%s:%d %s (loop line %d)" % (os.path.basename(p), wait, fn, loop)
            (kept if fn in KEEP else fails).append(row)
    return fails, kept, len(paths)


def main():
    paths = [os.path.join(HERE, "validation.py")] + sorted(glob.glob(os.path.join(HERE, "*_live.py")))
    fails, kept, n = check(paths)
    # planted: a loop that waits after its last read must be caught (the checker can see the fault)
    planted = "def f(t):\n    for _ in range(3):\n        read(t)\n        _wait(t, 100)\n"
    with tempfile.TemporaryDirectory() as d:
        tmp = os.path.join(d, "planted.py")
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(planted)
        caught = trailing_waits(tmp)
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(planted + "        last_sample = _\n")
        if not trailing_waits(tmp):
            print("FAIL bookkeeping hid the planted trailing wait")
            return 1
    ok = True
    if not caught:
        print("FAIL the planted trailing wait was not caught: the checker is blind")
        ok = False
    print("read %d files; kept %d loop(s) whose last wait a later read uses: %s" % (n, len(kept), "; ".join(kept)))
    for row in fails:
        print("FAIL a clock wait after the loop's last read, which nothing reads: %s" % row)
        ok = False
    for fn, first, then, why in ORDER:
        a, b = call_order(os.path.join(HERE, "validation.py"), fn, first, then)
        if a is None or b is None:
            print("FAIL %s: cannot find %s and %s in it (the order check is blind)" % (fn, first, then))
            ok = False
        elif a > b:
            print("FAIL %s calls %s (line %d) after %s (line %d): %s" % (fn, first, a, then, b, why))
            ok = False
        else:
            print("ok %s: %s before %s (%s)" % (fn, first, then, why))
    # skies_noon is saved only while each sky's capture, SKY_SETTLE_TICKS later, still falls inside 10h-14h
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
    import validation as V
    hi = getattr(V, "SKY_SAVE_HI", None)
    src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    body = src[src.index("def _ten_cinderfall("):src.index("def plant_growth_of_lines(")]
    room = hi is not None and hi + V.SKY_SETTLE_TICKS / float(V.TEN_HOUR) <= 14 - 0.25
    if not (room and "_ten_noon_hour(t, 10, SKY_SAVE_HI)" in body.split('save_game", saveName="skies_noon"')[0]):
        print("FAIL _ten_cinderfall saves skies_noon without room for the %d-tick sky settle inside 10h-14h (SKY_SAVE_HI %r)"
              % (V.SKY_SETTLE_TICKS, hi))
        ok = False
    else:
        print("ok skies_noon is saved before %.2fh: each sky's capture lands by %.2fh" % (hi, hi + V.SKY_SETTLE_TICKS / 2500.0))
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
