#!/usr/bin/env python3
"""selftest_doc_roster.py -- offline selftest for doc_roster.py.

Verifies that:
1. Check-only mode (default, without --write) is strictly read-only:
   - detects drift (exit 1) without modifying the file's mtime or content on disk
   - works on a read-only (0o444) drifted target without raising PermissionError
   - does NOT create a missing target file on disk (unmodified code wrote an empty file)
2. --write mode updates only the BEGIN..END region, preserves hand-written prose, and makes
   a subsequent check-only run exit 0.
3. splice() does not crash with ValueError when an END marker precedes BEGIN.
4. Core helpers (first_sentence, doc_status) keep their documented behavior.
"""
from __future__ import annotations

import os
import pathlib
import stat
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import doc_roster as dr  # noqa: E402

FAILS = []
CHECKED = [0]


def check(label, cond, detail=""):
    CHECKED[0] += 1
    if cond:
        print("  ok   %s" % label)
    else:
        print("  FAIL %s%s" % (label, ("  -- " + str(detail)) if detail else ""))
        FAILS.append(label)


def _run_main(repo: pathlib.Path, argv: list[str]) -> int:
    old_repo, old_argv = dr.REPO, sys.argv
    try:
        dr.REPO = repo
        sys.argv = ["doc_roster.py"] + argv
        return dr.main()
    finally:
        dr.REPO = old_repo
        sys.argv = old_argv


def main() -> int:
    # Core helper checks
    check("first_sentence keeps .py and 1.6 intact",
          dr.first_sentence("Use foo.py on RimWorld 1.6 builds. Second sentence.")
          == "Use foo.py on RimWorld 1.6 builds")
    check("doc_status: unmarked returns em-dash", dr.doc_status("# Title\nBody\n") == "—")
    check("doc_status: live returns empty string",
          dr.doc_status("<!-- status: live -->\n# Title\n") == "")
    check("doc_status: dead + retired era",
          "dead" in dr.doc_status("<!-- status: dead -->\nHISTORY: retired era\n")
          and "retired era" in dr.doc_status("<!-- status: dead -->\nHISTORY: retired era\n"))
    check("doc_status: superseded-by names successor",
          "`new.md`" in dr.doc_status("<!-- status: superseded-by: design/new.md -->\n"))
    check("doc_status: live + numbers-superseded-by warns",
          "do not quote its numbers" in dr.doc_status(
              "<!-- status: live ; numbers-superseded-by: design/v2.md -->\n"))

    with tempfile.TemporaryDirectory() as td:
        repo = pathlib.Path(td)
        (repo / "skills" / "demo-skill").mkdir(parents=True)
        (repo / "skills" / "demo-skill" / "SKILL.md").write_text(
            "---\nname: demo-skill\ndescription: Handles demo tasks. More text.\n---\n# Demo\n",
            encoding="utf-8",
        )
        (repo / "design").mkdir(parents=True)
        (repo / "design" / "sample.md").write_text(
            "<!-- status: live -->\n# Sample Doc\n", encoding="utf-8"
        )

        # Case A: skills/README.md is MISSING, design/INDEX.md exists and is STALE + backdated + read-only
        index_path = repo / "design" / "INDEX.md"
        stale_text = (
            "Hand-written preamble.\n\n"
            f"{dr.BEGIN}\nstale content\n{dr.END}\n\n"
            "Hand-written footer.\n"
        )
        index_path.write_text(stale_text, encoding="utf-8")
        old_mtime = 1_600_000_000
        os.utime(index_path, (old_mtime, old_mtime))
        skills_readme = repo / "skills" / "README.md"

        # Check-only run on drifted writable file + missing file
        rc = _run_main(repo, [])
        check("check-only returns 1 on drift", rc == 1, rc)
        check("check-only does NOT create a missing target file on disk",
              not skills_readme.exists(),
              "skills/README.md was created by check-only mode!")
        check("check-only does NOT touch mtime of drifted target on disk",
              int(index_path.stat().st_mtime) == old_mtime,
              f"mtime changed: {index_path.stat().st_mtime} != {old_mtime}")
        check("check-only preserves exact bytes of drifted target",
              index_path.read_text(encoding="utf-8") == stale_text)

        # Check-only on a read-only (0o444) drifted file must not raise PermissionError
        os.chmod(index_path, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
        try:
            rc_ro = _run_main(repo, [])
            check("check-only works on a read-only drifted target without PermissionError",
                  rc_ro == 1, rc_ro)
        except PermissionError as exc:
            check("check-only works on a read-only drifted target without PermissionError",
                  False, exc)
        finally:
            os.chmod(index_path, stat.S_IRUSR | stat.S_IWUSR)

        # Case B: --write updates both files and preserves hand-written text
        rc_w = _run_main(repo, ["--write"])
        check("--write exits 0", rc_w == 0, rc_w)
        idx_after = index_path.read_text(encoding="utf-8")
        check("--write preserves hand-written preamble and footer",
              "Hand-written preamble." in idx_after and "Hand-written footer." in idx_after
              and "`sample.md`" in idx_after and "stale content" not in idx_after)
        check("--write creates skills/README.md with demo-skill",
              skills_readme.exists() and "`demo-skill`" in skills_readme.read_text(encoding="utf-8"))

        # Subsequent check-only returns 0
        rc_clean = _run_main(repo, [])
        check("check-only returns 0 once in sync", rc_clean == 0, rc_clean)

        # Case C: END before BEGIN does not crash splice()
        weird = repo / "weird.md"
        weird.write_text(f"{dr.END}\ntext\n{dr.BEGIN}\n", encoding="utf-8")
        try:
            dr.splice(weird, "body", "")
            check("splice() handles END preceding BEGIN without ValueError", True)
        except ValueError as exc:
            check("splice() handles END preceding BEGIN without ValueError", False, exc)

        stray = repo / "stray.md"
        handwritten = f"{dr.BEGIN}\nHand-written prose after an unmatched marker.\n"
        stray.write_text(handwritten, encoding="utf-8")
        dr.splice(stray, "first generation")
        dr.splice(stray, "second generation")
        after = stray.read_text(encoding="utf-8")
        check("repeated writes preserve prose after the unmatched marker",
              handwritten in after and "second generation" in after and "first generation" not in after)

    print("\n%d assertion(s) checked, %d failed" % (CHECKED[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
