#!/usr/bin/env python3
"""Selftest for sekkulaath_rising_note_check.py: portable POSIX ERE prefix matching in in_src() and real-note pass."""
import os
import pathlib
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sekkulaath_rising_note_check as S  # noqa: E402

FAILS = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, timeout=60)


def main():
    # Real repo: the cited NAME_* family resolves in src/ on both GNU and BSD git grep (no literal token in this file)
    fam = "RM_" + "Sekkulaath_"
    check("in_src resolves real RM_* family prefix in src/", S.in_src(fam))

    # Isolated git repo: start-of-line match, XML-tag match, mid-word rejection, whole-word match
    with tempfile.TemporaryDirectory() as td:
        repo = pathlib.Path(td).resolve()
        _git(repo, "init", "-q")
        _git(repo, "config", "user.email", "t@example.invalid")
        _git(repo, "config", "user.name", "t")
        (repo / "src").mkdir()
        (repo / "src" / "defs.xml").write_text(
            "<Defs>\n"
            "  <defName>RM_TestFam_One</defName>\n"
            "RM_LineStart_Two\n"
            "  <defName>PRE_MidWord_Three</defName>\n"
            "  <defName>WholeSymbolExact</defName>\n"
            "</Defs>\n",
            encoding="utf-8",
        )
        _git(repo, "add", "src/defs.xml")
        _git(repo, "commit", "-q", "-m", "fixture")
        orig_root, orig_file = S.ROOT, S.__file__
        try:
            S.ROOT = repo
            S.__file__ = str(repo / "src" / "checker.py")
            check("in_src prefix matches after XML delimiter", S.in_src("RM_TestFam_"))
            check("in_src prefix matches at start of line", S.in_src("RM_LineStart_"))
            check("in_src prefix rejects mid-word match", not S.in_src("MidWord_"))
            check("in_src prefix rejects absent family", not S.in_src("RM_AbsentFam_"))
            actual_run = subprocess.run

            def posix_grep(argv, **kwargs):
                if "-E" in argv and r"\b" in argv[argv.index("-E") + 1]:
                    return subprocess.CompletedProcess(argv, 2)
                return actual_run(argv, **kwargs)

            with patch.object(S.subprocess, "run", posix_grep):
                check("in_src works without the GNU word-boundary escape", S.in_src("RM_TestFam_"))
            check("in_src whole-word matches exact symbol", S.in_src("WholeSymbolExact"))
            check("in_src whole-word rejects partial symbol", not S.in_src("WholeSymbol"))
        finally:
            S.ROOT, S.__file__ = orig_root, orig_file

    check("event_list_defects flags missing XML tags without crashing", len(S.event_list_defects("")) == 2)
    print("FAILED: " + ", ".join(FAILS) if FAILS else "PASS selftest_sekkulaath_rising_note_check")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
