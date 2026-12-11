#!/usr/bin/env python3
"""selftest_no_bare_cuts.py -- the bare cuts lint (bare_cuts_lint.py) on fixtures and planted faults alone.

The live tree is the lint's own row (publish_tree_checks.json) and the style door's reading of a change's own files;
this selftest never reads it, so a bare cut anywhere in the tree makes one red, the lint's, and not two
(design/specs/2026-12-11-tests-earn-their-place/boundary.md, part 2: one fault, one red).
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bare_cuts_lint as L   # noqa: E402


def main():
    fails = 0

    def check(name, cond, detail=""):
        nonlocal fails
        print("%s  %s%s" % ("PASS" if cond else "FAIL", name, ("  " + str(detail)) if detail and not cond else ""))
        fails += 0 if cond else 1

    # the instrument can see: a planted cut is caught, a marked or routed one is not
    planted = 'rec["detail"] = why[:600]\nrec["why"] = text[-1500:]\nnote = s[:NOTE_MAX]\n'
    check("planted bare cuts are caught (3 of 3)", len(L.scan_text(planted, "planted")) == 3, L.scan_text(planted, "planted"))
    marker_in_string = "rec['detail'] = why[:600]; label = 'cut-ok: display'\n"
    check("a string does not exempt a bare cut", len(L.scan_text(marker_in_string, "planted")) == 1)
    fine = ('keys = sorted(names)[:200]  # cut-ok: a list\n'
            'rec["detail"] = fulltext.fit(why, 600)\n'
            'h = sha[:12]\n'
            '# an old comment said [:600]\n')
    check("cut-ok, fulltext.fit, short slices and comments pass", L.scan_text(fine, "fine") == [], L.scan_text(fine, "fine"))

    # the scope: tools in rimflow and Utils are read; selftests, fulltext.py and other folders are not
    check("scope: a rimflow tool and a Utils tool are scanned",
          L.scanned("src/RimMandrake/rimflow/publish_x.py") and L.scanned("src/RimMandrake/Utils/tool.py"))
    check("scope: selftests, test_ files, fulltext.py and other folders are not",
          not any(L.scanned(r) for r in ("src/RimMandrake/rimflow/selftest_x.py", "src/RimMandrake/Utils/test_x.py",
                                         "src/RimMandrake/rimflow/fulltext.py", "src/RimMandrake/Utils/sub/tool.py",
                                         "src/RimMandrake/Utils/notes.md")))

    # the whole-tree main on a fixture tree: a planted cut is red and named, a clean tree green, a blind scan UNMEASURED
    with tempfile.TemporaryDirectory() as d:
        here, utils = os.path.join(d, "rimflow"), os.path.join(d, "Utils")
        os.makedirs(here), os.makedirs(utils)
        for i in range(L.FLOOR):
            with open(os.path.join(utils, "tool%03d.py" % i), "w") as f:
                f.write("x = 1\n")
        with open(os.path.join(here, "selftest_long.py"), "w") as f:
            f.write("s = t[:600]\n")   # a selftest is not scanned
        old = (L.HERE, L.UTILS)
        L.HERE, L.UTILS = here, utils
        try:
            check("a clean fixture tree reads green (exit 0)", L.main([]) == 0)
            with open(os.path.join(here, "store.py"), "w") as f:
                f.write("rec['why'] = why[:600]\n")
            check("a planted cut in a fixture tool reads red (exit 1)", L.main([]) == 1)
            L.UTILS = os.path.join(d, "nowhere")
            os.makedirs(L.UTILS)
            check("a scan that sees too few files reads UNMEASURED (exit 2), never green", L.main([]) == 2)
        finally:
            L.HERE, L.UTILS = old
    print("%d fail(s)" % fails)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
