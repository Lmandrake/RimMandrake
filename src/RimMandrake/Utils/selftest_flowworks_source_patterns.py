#!/usr/bin/env python3
"""selftest_flowworks_source_patterns.py - every source-text pattern that a FlowWorks SelfTest case asserts is still in
the file that it names (item OPS_VV_MATRIX_REPAIR_VAHX, its class guard).

    python3 src/RimMandrake/Utils/selftest_flowworks_source_patterns.py [--checks <a .cs file>]...

The class: many FlowWorks SelfTest cases read a source file (FlowWorks' own, or GimmeSomeSlack's) and assert that a
literal or a regex is in it, e.g. `comp.Contains("...")` or `RiverSwitchFlipChecks.Has(walls, @"...", ...)`. When
another change rewrites that source line, the case goes stale. FlowWorks' C# suite runs at no door, so the nightly
vv matrix (its AUTHORED suite) was the first reader: the alarm VV_MATRIX_RED rang on 2026-11-28 (WaterLookChecks,
ReliefCell call grew an argument) and on 2026-12-02 (PipePoleChecks, GSS moved its link verdict into LinkClick). This
test reads the same assertions statically, so ./publish refuses the stale pattern on the change that makes it, from
either side (its row in pipeline_tests.d is any_change, with both source trees as inputs).

What it reads: in each SelfTest .cs, a local `string v = Src(...)/GssSrc(...)/RiverSwitchFlipChecks.Src(...)` with
literal arguments (the nearest such binding above the use), then each positive `v.Contains("lit")` and each
`Has(v, @"regex"...)`. A negated, OR-ed or computed use is skipped and counted, never guessed. The file's own Src or
GssSrc decides if the text is whitespace-flattened, as the C# does. Exit 0: every read pattern holds. Exit 1: a pattern
is gone (each named with its file:line, the source file and the repair). Exit 2: the test could not look (no SelfTest
folder, or too few patterns read to mean anything).

--checks FILE: read FILE in place of the SelfTest file of the same name (the guard's instance: the pre-fix check).
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
FW = os.path.join(ROOT, "src", "RimMandrake", "FlowWorks")
SELFTEST = os.path.join(FW, "Source", "SelfTest")
BASES = {"Src": os.path.join(FW, "Source"), "RiverSwitchFlipChecks.Src": os.path.join(FW, "Source"),
         "GssSrc": os.path.join(ROOT, "src", "RimMandrake", "GimmeSomeSlack", "Source")}
ROW = os.path.join(HERE, "pipeline_tests.d", "tests", "Utils.selftest_flowworks_source_patterns.py.json")
MIN_READ = 50  # fewer read patterns than this means the reader broke, not that the suite shrank (1246 read on 2026-12-03)

STR = r'"((?:[^"\\\n]|\\.)*)"'
VSTR = r'@"((?:[^"]|"")*)"'
BIND = re.compile(r'\b(?:string|var)\s+(\w+)\s*=\s*(RiverSwitchFlipChecks\.Src|GssSrc|Src)\(\s*((?:"[^"\n]*"\s*,?\s*)+)\)\s*;')
ANY_BIND = re.compile(r'(?:\b(?:string|var)\s+|[;{}]\s*)(\w+)\s*=(?![=>])')  # every (re)binding of a name: a later one that is no source ends the source
CONTAINS = re.compile(r'\b(\w+)\.Contains\(\s*' + STR + r'\s*(?:,\s*StringComparison\.Ordinal\s*)?\)')
HAS = re.compile(r'\b(?:RiverSwitchFlipChecks\.)?Has\(\s*(\w+)\s*,\s*' + VSTR)


def cs_unescape(s):
    out, i = [], 0
    simple = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"', "'": "'"}
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            if n == "u" and i + 5 < len(s):
                out.append(chr(int(s[i + 2:i + 6], 16)))
                i += 6
                continue
            out.append(simple.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def flat(t):
    return re.sub(r"\s+", " ", t)


def flattens(text, fn):
    """True when this .cs file's `fn` returns whitespace-flattened text, as RiverSwitchFlipChecks.Src and every GssSrc
    do. Only a local expression body that reads the file raw (SprinklerChecks: `=> File.ReadAllText(...)`) is not."""
    if fn == "RiverSwitchFlipChecks.Src":
        return True
    m = re.search(r"static string " + fn + r"\([^)]*\)\s*=>([^;]*);", text)
    return not (m and "File.ReadAllText" in m.group(1) and "Flat(" not in m.group(1) and "Regex.Replace" not in m.group(1))


def negated_or_ored(text, start, end):
    """True when the use at [start, end) is negated, or an operand of || (either may hold without this one)."""
    before = text[max(0, start - 3):start].rstrip()
    if before.endswith("!"):
        return True
    i = start - 1  # inside an enclosing `!(` ... or a || chain on the same expression
    depth = 0
    while i >= 0 and text[i] not in ";{}":
        ch = text[i]
        if ch == ")":
            depth += 1
        elif ch == "(":
            if depth == 0:
                if text[max(0, i - 1)] == "!":
                    return True
                if re.search(r"\bAssert\s*$", text[max(0, i - 20):i]):
                    break
            else:
                depth -= 1
        elif text.startswith("||", i) and depth == 0:
            return True
        i -= 1
    j, depth = end, 0
    while j < len(text) and text[j] not in ";{}":
        ch = text[j]
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth == 0:
                break
            depth -= 1
        elif text.startswith("||", j) and depth == 0:
            return True
        elif text.startswith("&&", j) and depth == 0:
            pass
        elif ch == "?" and depth == 0:
            return True  # a ternary's condition: either branch may be the case
        j += 1
    return False


def read_file(path, text, cache):
    """[(line, rel_source, kind, pattern, found)] and a count of skipped uses, for one SelfTest .cs text."""
    binds = []  # (pos, var, fn, rel); fn None = bound to something that is not a whole source file
    src_at = {}
    for m in BIND.finditer(text):
        args = re.findall(r'"([^"\n]*)"', m.group(3))
        src_at[m.start(1)] = (m.group(2), "/".join(args))
    for m in ANY_BIND.finditer(text):
        fn, rel = src_at.get(m.start(1), (None, None))
        binds.append((m.start(1), m.group(1), fn, rel))
    rows, skipped = [], 0

    def source(var, pos):
        hit = None
        for b in binds:
            if b[0] < pos and b[1] == var:
                hit = b
        if not hit or hit[2] is None:
            return None
        fn, rel = hit[2], hit[3]
        p = os.path.join(BASES[fn], *rel.split("/"))
        if p not in cache:
            try:
                with open(p, encoding="utf-8-sig") as f:
                    cache[p] = f.read()
            except OSError:
                cache[p] = None
        body = cache[p]
        if body is None:
            return (fn, rel, None)
        return (fn, rel, flat(body) if flattens(text, fn) else body)

    for kind, rx in (("Contains", CONTAINS), ("Has", HAS)):
        for m in rx.finditer(text):
            src = source(m.group(1), m.start())
            if src is None:
                continue  # not a source binding (a body, a def, a fixture): not this test's
            if negated_or_ored(text, m.start(), m.end()):
                skipped += 1
                continue
            fn, rel, body = src
            line = text.count("\n", 0, m.start()) + 1
            if kind == "Contains":
                pat = cs_unescape(m.group(2))
                found = body is not None and pat in body
            else:
                pat = m.group(2).replace('""', '"')
                try:
                    found = body is not None and re.search(pat, body) is not None
                except re.error:
                    skipped += 1
                    continue
            rel_repo = os.path.relpath(os.path.normpath(os.path.join(BASES[fn], *rel.split("/"))), ROOT)
            rows.append((line, rel_repo.replace(os.sep, "/"), kind, pat, found))
    return rows, skipped


def scan(overrides):
    files = []
    for d, _, names in os.walk(SELFTEST):
        for n in sorted(names):
            if n.endswith(".cs") and os.sep + "bin" not in d and os.sep + "obj" not in d:
                files.append(os.path.join(d, n))
    if not files:
        return None
    by_name = {os.path.basename(o): o for o in overrides}
    cache, rows, skipped = {}, [], 0
    for p in sorted(files):
        q = by_name.get(os.path.basename(p), p)
        with open(q, encoding="utf-8-sig") as f:
            r, s = read_file(p, f.read(), cache)
        rows += [(os.path.relpath(p, ROOT),) + x for x in r]
        skipped += s
    return rows, skipped


def unwatched(rows):
    """The source files the checks read that this test's own door row does not watch (so a change there runs no test)."""
    import fnmatch
    import json
    try:
        with open(ROW, encoding="utf-8") as f:
            globs = json.load(f)["inputs"]
    except (OSError, ValueError, KeyError) as e:
        return ["(its row could not be read: %s: %s)" % (type(e).__name__, e)]
    return sorted({r[2] for r in rows if not any(fnmatch.fnmatch(r[2], g) for g in globs)})


def planted():
    """The reader itself can fail and pass: a planted stale literal and a planted stale regex go red, true ones green."""
    real = os.path.join(BASES["Src"], "Rivers", "RM_RiverMath.cs")
    with open(real, encoding="utf-8-sig") as f:
        line = next(x.strip() for x in f if len(x.strip()) > 20 and '"' not in x and "\\" not in x)
    good = 'string s = Src("Rivers", "RM_RiverMath.cs");\nAssert(s.Contains("%s"), "x");\n' % line
    stale = 'string s = Src("Rivers", "RM_RiverMath.cs");\nAssert(s.Contains("%s // gone"), "x");\n' % line
    stale_rx = 'string s = Src("Rivers", "RM_RiverMath.cs");\nRiverSwitchFlipChecks.Has(s, @"NoSuchCall_\\(xyz\\)", "x");\n'
    neg = 'string s = Src("Rivers", "RM_RiverMath.cs");\nAssert(!s.Contains("NoSuchCall_xyz"), "x");\n'
    ored = 'string s = Src("Rivers", "RM_RiverMath.cs");\nAssert(s.Contains("NoSuchCall_xyz") || s.Contains("%s"), "x");\n' % line
    fails = []
    for name, text, want in (("true literal", good, [True]), ("stale literal", stale, [False]),
                             ("stale regex", stale_rx, [False]), ("negated", neg, []), ("or-ed", ored, [])):
        rows, _ = read_file("planted.cs", text, {})
        got = [r[4] for r in rows]
        if got != want:
            fails.append("planted %s: read %s, want %s" % (name, got, want))
    return fails


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--checks", action="append", default=[], help="a .cs file read in place of the SelfTest file of its name")
    a = ap.parse_args(argv)
    fails = planted()
    for f in fails:
        print("FAIL", f)
    got = scan(a.checks)
    if got is None:
        print("COULD NOT LOOK: no SelfTest .cs under %s" % SELFTEST)
        return 2
    rows, skipped = got
    unguarded = unwatched(rows)
    for rel in unguarded:
        if rel.startswith("("):
            print("FAIL %s: %s" % (os.path.relpath(ROW, ROOT), rel))
            continue
        print("FAIL a check reads %s, which no `inputs` glob of %s names: a change to it would not run this "
              "test at ./publish. REPAIR: add a glob for it to that row's inputs." % (rel, os.path.relpath(ROW, ROOT)))
    fails += ["unwatched %s" % r for r in unguarded]
    if len(rows) < MIN_READ:
        print("COULD NOT LOOK: read only %d source patterns (the reader broke; at least %d expected)" % (len(rows), MIN_READ))
        return 2
    stale = [r for r in rows if not r[5]]
    for path, line, rel, kind, pat, _ in stale:
        print("FAIL %s:%d: %s pattern no longer in %s: %r" % (path, line, kind, rel, pat[:160]))
    if stale:
        print("REPAIR: the source line changed under the FlowWorks check. Update the check to the source as it is now "
              "(keep it able to fail), or restore the source line if the change was wrong.")
    print("%s: %d source patterns read in %d checked files, %d stale, %d negated/or-ed/computed uses skipped"
          % ("FAIL" if stale or fails else "PASS", len(rows), len({r[0] for r in rows}), len(stale), skipped))
    return 1 if stale or fails else 0


if __name__ == "__main__":
    sys.exit(main())
