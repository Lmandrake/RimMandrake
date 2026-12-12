#!/usr/bin/env python3
"""selftest_flowworks_source_patterns.py - every source-text pattern that a FlowWorks SelfTest case asserts is still in
the file that it names (item OPS_VV_MATRIX_REPAIR_VAHX, its class guard).

    python3 src/RimMandrake/Utils/selftest_flowworks_source_patterns.py [--checks <a .cs file>]...

The class: many FlowWorks SelfTest cases read a source file (FlowWorks' own, or GimmeSomeSlack's) and assert that a
literal or a regex is in it, e.g. `comp.Contains("...")` or `RiverSwitchFlipChecks.Has(walls, @"...", ...)`. When
another change rewrites that source line, the case goes stale. FlowWorks' C# suite runs at no door, so the nightly
vv matrix (its AUTHORED suite) was the first reader: the alarm VV_MATRIX_RED rang on 2026-11-28 (WaterLookChecks,
ReliefCell call grew an argument), on 2026-12-02 (PipePoleChecks, GSS moved its link verdict into LinkClick) and on
2026-12-12 (BlindCycle3/4Checks: 5cf5a121c5 moved retention's conversion out of SyncParams, under a Body()-bound
Regex.IsMatch that this test did not yet read). This
test reads the same assertions statically, so ./publish refuses the stale pattern on the change that makes it, from
either side (its row in pipeline_tests.d is any_change, with both source trees as inputs).

What it reads: in each SelfTest .cs, a local `string v = Src(...)/GssSrc(...)/RiverSwitchFlipChecks.Src(...)` with
literal arguments or one `Path.Combine` of literals, or `string v = Body(<such a source>, "signature")` (the nearest
binding above the use; a lambda parameter of the same name hides it), then each positive `v.Contains("lit")`,
`Has(v, @"regex"...)` and `Regex.IsMatch(v, ...)`. A Body piece is a substring of its file, so its patterns are read on
the whole file: a pattern gone from the file is gone from the piece, and a pattern anchored to the piece's ends (^, $,
\\A, \\z) is skipped. A negated, OR-ed or computed use is skipped and counted, never guessed. The file's own Src or
GssSrc decides if the text is whitespace-flattened, as the C# does. SheetSyncParams() reads the actual SyncParams
body, matching the C# reader. Exit 0: every read pattern holds. Exit 1: a pattern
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
MIN_READ = 50  # fewer read patterns than this means the reader broke, not that the suite shrank (2187 read on 2026-12-12)

STR = r'"((?:[^"\\\n]|\\.)*)"'
VSTR = r'@"((?:[^"]|"")*)"'
LITS = r'(?:"[^"\n]*"\s*,?\s*)+'
SRC_CALL = r'(RiverSwitchFlipChecks\.Src|GssSrc|Src)\(\s*(?:(?:System\.IO\.)?Path\.Combine\(\s*(' + LITS + r')\)|(' + LITS + r'))\s*\)'
BIND = re.compile(r'\b(?:string|var)\s+(\w+)\s*=\s*' + SRC_CALL + r'\s*;')
# a method body of a source (`Body(src, "signature")` or `Body(Src(...), "signature")`): its text is a piece of the
# file, so a pattern found in it is in the whole file, and a pattern gone from the whole file is gone from it
BODY_BIND = re.compile(r'\b(?:string|var)\s+(\w+)\s*=\s*Body\(\s*(?:' + SRC_CALL + r'|(\w+))\s*,\s*"[^"\n]*"\s*\)\s*;')
SHEET_SYNC_BIND = re.compile(r'\b(?:string|var)\s+(\w+)\s*=\s*(?:BlindCycle3Checks\.)?SheetSyncParams\(\s*\)\s*;')
SHEET_SOURCE = "Sheet/RM_MapComponent_Sheet.cs"
LAMBDA = re.compile(r'(?:\(([\w\s,]*)\)|\b(\w+))\s*=>')
ANCHOR = re.compile(r'(?<![\\\[])\^|(?<!\\)\$|\\[AzZG]')  # tied to the piece's own start or end ([^ is a class, not an anchor)
ANY_BIND = re.compile(r'(?:\b(?:string|var)\s+|[;{}]\s*)(\w+)\s*=(?![=>])')  # every (re)binding of a name: a later one that is no source ends the source
CONTAINS = re.compile(r'\b(\w+)\.Contains\(\s*' + STR + r'\s*(?:,\s*StringComparison\.Ordinal\s*)?\)')
HAS = re.compile(r'\b(?:RiverSwitchFlipChecks\.)?Has\(\s*(\w+)\s*,\s*' + VSTR)
ISMATCH = re.compile(r'(?:\bSystem\.Text\.RegularExpressions\.)?\bRegex\.IsMatch\(\s*(\w+)\s*,\s*(?:' + VSTR + r'|' + STR + r')\s*[,)]')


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


def sheet_sync_params(src):
    """Read the same method body as BlindCycle3Checks.SheetSyncParams."""
    head = src.find("private void SyncParams()")
    if head < 0:
        return ""
    start = src.find("{", head)
    if start < 0:
        return ""
    depth = 0
    for end in range(start, len(src)):
        depth += (src[end] == "{") - (src[end] == "}")
        if depth == 0:
            return src[start:end + 1]
    return ""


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
    binds = []  # (pos, var, fn, rel, piece); fn None = bound to something that is not a source file or a piece of one
    src_at = {}

    def lits(m, a, b):
        return "/".join(re.findall(r'"([^"\n]*)"', m.group(a) or m.group(b)))

    def bound(var, pos):
        hit = None
        for b in binds:
            if b[0] < pos and b[1] == var:
                hit = b
        return hit if hit and hit[2] is not None else None

    for m in BIND.finditer(text):
        src_at[m.start(1)] = (m.group(2), lits(m, 3, 4), False)
    for m in SHEET_SYNC_BIND.finditer(text):
        src_at[m.start(1)] = ("RiverSwitchFlipChecks.Src", SHEET_SOURCE, "sheet_sync")
    for m in LAMBDA.finditer(text):  # a lambda's parameter hides an outer source of its name inside the lambda
        for name in re.findall(r"\w+", m.group(1) if m.group(1) is not None else m.group(2)):
            binds.append((m.start(), name, None, None, False))
    for m in ANY_BIND.finditer(text):
        fn, rel, piece = src_at.get(m.start(1), (None, None, False))
        if fn is None and m.start(1) not in src_at:
            b = BODY_BIND.match(text, m.start(0) if text[m.start(0)] not in ";{}" else m.start(1))
            b = b if b and b.start(1) == m.start(1) else None
            if b and b.group(2):
                fn, rel, piece = b.group(2), lits(b, 3, 4), True
            elif b and b.group(5):
                inner = bound(b.group(5), m.start(1))
                if inner:
                    fn, rel, piece = inner[2], inner[3], True
        binds.append((m.start(1), m.group(1), fn, rel, piece))
    binds.sort(key=lambda b: b[0])
    rows, skipped = [], 0

    def source(var, pos):
        hit = bound(var, pos)
        if not hit:
            return None
        fn, rel, piece = hit[2], hit[3], hit[4]
        p = os.path.join(BASES[fn], *rel.split("/"))
        if p not in cache:
            try:
                with open(p, encoding="utf-8-sig") as f:
                    cache[p] = f.read()
            except OSError:
                cache[p] = None
        body = cache[p]
        if body is None:
            return (fn, rel, None, piece)
        body = flat(body) if flattens(text, fn) else body
        if piece == "sheet_sync":
            body = sheet_sync_params(body)
        return (fn, rel, body, piece)

    for kind, rx in (("Contains", CONTAINS), ("Has", HAS), ("IsMatch", ISMATCH)):
        for m in rx.finditer(text):
            src = source(m.group(1), m.start())
            if src is None:
                continue  # not a source binding (a body, a def, a fixture): not this test's
            if negated_or_ored(text, m.start(), m.end()):
                skipped += 1
                continue
            fn, rel, body, piece = src
            line = text.count("\n", 0, m.start()) + 1
            if kind == "Contains":
                pat = cs_unescape(m.group(2))
                found = body is not None and pat in body
            else:
                pat = m.group(2).replace('""', '"') if m.group(2) is not None else cs_unescape(m.group(3))
                if piece is True and ANCHOR.search(pat):
                    skipped += 1
                    continue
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
    head = 'string b = Body(Src(System.IO.Path.Combine("Rivers", "RM_RiverMath.cs")), "sig");\n'
    piece_good = head + 'Assert(Regex.IsMatch(b, @"%s"), "x");\n' % re.escape(line)
    piece_stale = head + 'Assert(Regex.IsMatch(b, @"NoSuchCall_\\(xyz\\)"), "x");\n'
    piece_anchored = head + 'Assert(Regex.IsMatch(b, @"NoSuchCall_xyz\\s*$"), "x");\n'
    piece_neg = head + 'Assert(!System.Text.RegularExpressions.Regex.IsMatch(b, @"NoSuchCall_xyz"), "x");\n'
    shadowed = head + 'Func<string, bool> f = b => b.Contains("NoSuchCall_xyz");\n'
    fails = []
    for name, text, want in (("true literal", good, [True]), ("stale literal", stale, [False]),
                             ("stale regex", stale_rx, [False]), ("negated", neg, []), ("or-ed", ored, []),
                             ("true piece regex", piece_good, [True]), ("stale piece regex", piece_stale, [False]),
                             ("anchored piece regex", piece_anchored, []), ("negated IsMatch", piece_neg, []),
                             ("lambda-shadowed name", shadowed, [])):
        rows, _ = read_file("planted.cs", text, {})
        got = [r[4] for r in rows]
        if got != want:
            fails.append("planted %s: read %s, want %s" % (name, got, want))
    # The two caller forms read the raw assignment. The companion source law
    # detects when a block-bodied helper makes the pinned conversion stale.
    sheet_path = os.path.join(BASES["Src"], *SHEET_SOURCE.split("/"))
    sheet = ("private void SyncParams() { prm.RetentionDl = RetentionFromSettings(); } "
             "private static int RetentionFromSettings() => RM_SheetSettings.retentionCm * DlPerCm;")
    block = sheet.replace("=> RM_SheetSettings.retentionCm * DlPerCm;",
                          "{ var cm = RM_SheetSettings.retentionCm; return cm * DlPerCm; }")
    for call in ("SheetSyncParams()", "BlindCycle3Checks.SheetSyncParams()"):
        check = ('string sync = %s;\n'
                 r'Assert(Regex.IsMatch(sync, @"prm\.RetentionDl = RetentionFromSettings\(\);"), "x");'
                 '\nstring sheet = Src("Sheet/RM_MapComponent_Sheet.cs");\n'
                 r'Assert(Regex.IsMatch(sheet, @"RetentionFromSettings\(\) => [^;]*RM_SheetSettings\.retentionCm \* DlPerCm"), "x");'
                 % call)
        for sample, want in ((sheet, [True, True]), (block, [True, False])):
            rows, _ = read_file("planted.cs", check, {sheet_path: sample})
            got = [row[4] for row in rows]
            if got != want:
                fails.append("planted %s: read %s, want %s" % (call, got, want))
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
              "test at ./publish. REPAIR: add \"%s\" to that row's inputs (the file itself or a family glob `dir/name*`; "
              "a whole-folder glob is refused by tests_name_their_part.py)." % (rel, os.path.relpath(ROW, ROOT), rel))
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
