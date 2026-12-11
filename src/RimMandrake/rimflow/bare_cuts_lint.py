#!/usr/bin/env python3
"""bare_cuts_lint.py -- no new silent cut of stored text (RIMMANDRAKE_STORE_TEXT_WHOLE_NO_CUTS).

Owner, 2026-11-12, when 687 of 813 stored judge refusals ended at character 600: "WHY would anything cut off text at
600 characters?! please get rid of these arbitrary cuts!" Every such cut in rimflow was removed or routed through
`fulltext.fit` (a real bound: whole text to a side file, pointer + full length in the field) or `fulltext.clip`
(a display line that says it is cut and where the rest is). Census:
D:\\ClaudeWork\\rimmandrake\\refusal_contract\\truncation_census.md

The lint fails on a bare literal slice of 3+ digits (a head to 600, a tail from -1500) or a NOTE_MAX/SUMMARY_MAX slice in the
scanned files (rimflow and every Utils tool, top folder). A slice that is not a text cut (a list, a dedup key, a
filename, a search window) carries `# cut-ok: <why>` on its line. Selftests are not scanned (they build long strings on
purpose). Two-digit slices (`[:80]`) are not caught: most are ids, slugs and hashes.

This file is the lint (its whole-tree row in publish_tree_checks.json, and the style door's reading of a change's own
files: src/RimMandrake/Utils/style_door.py); selftest_no_bare_cuts.py tests it on fixtures and planted faults alone
(design/specs/2026-12-11-tests-earn-their-place/boundary.md, part 2: one fault, one red).

  bare_cuts_lint.py      exit 0 green, 1 a bare cut (each named), 2 UNMEASURED (the scan saw too few files)
"""
import io
import os
import re
import sys
import tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")

CUT = re.compile(r"\[\s*:\s*(\d{3,}|NOTE_MAX|SUMMARY_MAX)\b[^\]]*\]|\[\s*-\s*(\d{3,})\s*:\s*\]")
SKIP = {"fulltext.py"}
# Utils: every tool, fixed in the same pass (its evidence, verdicts, refusals, notes and reports are stored whole too).
SCAN_UTILS = True
# the scan sees the tree: a blind scan (a wrong folder) reads as UNMEASURED, never green (measured 2026-12-11: 1,600 or
# more files in the two folders)
FLOOR = 250


def scan_text(text, name):
    """-> ["name:line: source"] for every bare cut in `text`."""
    comments = {}
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT:
                row, column = token.start
                comments[row] = column, token.string
    except (tokenize.TokenError, SyntaxError):
        # Keep scanning lines when Python source is incomplete.
        pass
    bad = []
    for n, line in enumerate(text.splitlines(), 1):
        column, comment = comments.get(n, (len(line), ""))
        code = "" if "cut-ok:" in comment else line[:column]
        if not code:
            continue
        for m in CUT.finditer(code):
            if "fulltext." in code[max(0, m.start() - 200):m.start()]:
                continue
            bad.append("%s:%d: %s" % (name, n, line.strip()[:160]))   # cut-ok: a lint report line
            break
    return bad


def scanned(rel):
    """True when the repo-relative path is a file the lint scans."""
    d, f = os.path.dirname(rel) + "/", os.path.basename(rel)
    return f.endswith(".py") and (
        (d == "src/RimMandrake/rimflow/" and not f.startswith("selftest_") and f not in SKIP)
        or (SCAN_UTILS and d == "src/RimMandrake/Utils/" and not f.startswith(("selftest_", "test_"))))


def targets():
    here, utils = HERE, UTILS
    for f in sorted(os.listdir(here)):
        if f.endswith(".py") and not f.startswith("selftest_") and f not in SKIP:
            yield os.path.join(here, f)
    if SCAN_UTILS:
        for f in sorted(os.listdir(utils)):
            if f.endswith(".py") and not f.startswith(("selftest_", "test_")):
                yield os.path.join(utils, f)


def main(argv=None):
    bad, n = [], 0
    for p in targets():
        n += 1
        with open(p, encoding="utf-8") as f:
            bad += scan_text(f.read(), os.path.relpath(p, os.path.dirname(HERE)))
    if n < FLOOR:
        print("UNMEASURED: the scan saw %d files (fewer than %d): it is blind" % (n, FLOOR))
        return 2
    for b in bad:
        print("FAIL no bare cut of stored text: " + b)
    print("bare cuts lint: %d files, %s" % (n, "RED %d" % len(bad) if bad else "GREEN"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
