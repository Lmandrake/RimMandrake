#!/usr/bin/env python3
"""selftest_boundary_check.py — boundary_check.py keeps its four answers apart, and refuses a broken page at ./publish.

RIMMANDRAKE_BUILD_BOUNDARY_CHECK_PROMISE_WITHOUT_TEST_REFUSED (owner by card 2026-11-18, `standing_rulings.md` §A
boundary page before pipeline code): each promise on a boundary page has a test of the same name. The four answers:
every promise tested (exit 0, `promises covered N of M`); a promise with no test (exit 1, named); a page with no
promises (exit 4, its own outcome); a page or tests file that cannot be read or parsed (exit 3, UNREADABLE with the
cause, never `0 of 0`). The tree's own pages are boundary_check's row, never read here (one fault, one red:
design/specs/2026-12-11-tests-earn-their-place/boundary.md).

RIMMANDRAKE_CHECK_PAGE_ONLY_EDIT_AT_PUBLISH_SLIPS_PAST: a promise is covered only by a test the tests file's `main()`
runs (a test nothing runs is not a cover; a `main()` that picks its tests at run time, or none, is UNREADABLE), and a
change to a boundary page alone selects boundary_check at ./publish, where an untested promise on it is refused.
"""
import os
import re
import subprocess
import sys
import tempfile

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "boundary_check.py")
FAILS = []


def check(ok, what, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else "  got %r" % (got,)))
    FAILS.append(what) if not ok else None


def run(*a):
    r = subprocess.run([sys.executable, TOOL] + list(a), capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def door_selects(top, changed, listed=()):
    """-> the pipeline tests that ./publish's own selector (publish.pipeline_delta, every publish since B1) picks for
    this change, read on an empty read store: the rows' `inputs` alone decide, never a recorded read of this machine.
    The import-closure selector (publish.pipeline_selection with a change list, the legacy door) built the import
    closure of every row: 55 s of a 59 s run (item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)."""
    import tempfile
    import publish as P
    cfg = P.pipeline_cfg(top)
    with tempfile.TemporaryDirectory() as store:
        return sorted(c["test"] for c, _ in P.pipeline_delta(store, P.pipeline_selection(top, None, cfg), changed,
                                                             set(listed), {}, top))


def page_only_change(td, write):
    """Hole 1: a commit that touches only a boundary page selects boundary_check at ./publish, and the tool refuses the
    page when a promise added to it has no test; a page nobody registered is not passed by silence. On a fixture page
    alone: the tree's own pages are boundary_check's row, never this test's (one fault, one red,
    design/specs/2026-12-11-tests-earn-their-place/boundary.md)."""
    import contextlib
    import io
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    import boundary_check as B
    import style_door as SD
    rel = "design/specs/2099-01-01-fixture/boundary.md"
    tests = "src/RimMandrake/Utils/selftest_fixture_page.py"
    sel = door_selects(B.TOP, [rel])
    check("src/RimMandrake/Utils/boundary_check.py" in sel, "a change to %s alone selects boundary_check at ./publish"
          % rel, sel)
    spec = os.path.join(td, "spec")
    for r, text in ((rel, "# BOUNDARY: fixture\n\nCode: `%s`\n\n## PROMISES\n\n- **kept.** a.\n"
                          "- **a-promise-nobody-tested.** new.\n" % tests),
                    (tests, "def t_kept():\n    pass\n\n\ndef main():\n    t_kept()\n")):
        os.makedirs(os.path.join(spec, os.path.dirname(r)), exist_ok=True)
        write(os.path.join(spec, r), text)
    stray = os.path.join(spec, "design", "specs", "2099-01-01-unregistered", "boundary.md")
    os.makedirs(os.path.dirname(stray))
    write(stray, "# BOUNDARY: u\n\nCode: `%s`\n\n## PROMISES\n\n- **x.** y.\n" % tests)
    old = (B.TOP, B.PAGES, B.PAGES_UNREADABLE)
    B.TOP, B.PAGES, B.PAGES_UNREADABLE, buf = spec, {rel: tests}, None, io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = B.main([])
        stray_rel = os.path.relpath(stray, spec)
        repairs = SD.judge(spec, [rel, stray_rel])["red"]
        check(any(r.startswith(f"REPAIR: boundary check: {stray_rel}:1:") for r in repairs),
              "the door gives an unregistered page a file and line", repairs)
        check(any(r.startswith(f"REPAIR: boundary check: {rel}:8:") and "t_a_promise_nobody_tested" in r
                  for r in repairs), "the door points to the uncovered promise's line", repairs)
    finally:
        B.TOP, B.PAGES, B.PAGES_UNREADABLE = old
    out = buf.getvalue()
    check(rc != 0 and "t_a_promise_nobody_tested" in out, "that page with an untested promise added is refused by the "
          "run ./publish makes", (rc, out[-600:]))
    check(f"UNREADABLE {stray}: no tests file registered" in out, "a boundary page with no tests file registered in "
          "PAGES is UNREADABLE, not passed by silence", (rc, out[-600:]))


def runtime_optional_test_counted(td, write):
    page = os.path.join(td, "optional.md")
    tests = os.path.join(td, "selftest_optional.py")
    write(page, "# BOUNDARY: optional\n\n## PROMISES\n\n- **always.** a.\n- **live.** b.\n")
    defs = "import argparse\nimport sys\n\ndef t_always():\n    pass\n\ndef t_live():\n    pass\n\n"
    parse = ('    parser = argparse.ArgumentParser()\n    parser.add_argument("--live", action="store_true")\n'
             '    args = parser.parse_args()\n')
    for signature, setup, guard in (("argv", "", "'--live' in argv"),
                                    ("argv", "    ready = True\n", "'--live' in argv and ready"),
                                    ("", "", "'--live' in sys.argv"),
                                    ("", parse, "args.live")):
        write(tests, defs + "def main(%s):\n%s    t_always()\n    if %s:\n        t_live()\n"
              % (signature, setup, guard))
        rc, out = run(page, "--tests", tests)
        check(rc == 3 and "UNREADABLE" in out and "run time" in out and "t_live" in out and "covered" not in out,
              "runtime_optional_test_counted: a CLI-only promise is unreadable, with no coverage count (%s)" % guard,
              (rc, out))


def pages_live_in_data_file(td, write):
    """RIMMANDRAKE_MOVE_PAGES_TO_DATA_STALE_TWICE_HALF_HOUR: the page -> tests file list is data
    (boundary_pages.d/ beside the tool, one file per row: RIMMANDRAKE_SPLIT_SHARED_LISTS_ONE_FILE_PER_ROW), not code, so a
    new page's row does not change boundary_check.py's bytes. A row that cannot be read is UNREADABLE (exit 3, cause
    named), never a crash and never an empty pass."""
    import json
    import shutil
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    import boundary_check as B
    import code_review_status as CRS
    src = open(TOOL, encoding="utf-8").read()
    check(not re.search(r"^PAGES\s*=\s*\{", src, re.M) and not re.search(r'"design/specs/\d', src),
          "boundary_check.py holds no PAGES literal and no page row", re.findall(r'"design/specs/[^"]*"', src)[:3])
    import shared_lists as SL
    data = os.path.join(B.TOP, SL.PAGES_DIR)
    check(B.PAGES_DIR == data and os.path.isdir(data), "the list is the folder beside the tool", B.PAGES_DIR)
    # an unreadable row of the tree is boundary_check's own red (UNREADABLE), not this test's (one fault, one red)
    check(B.PAGES_UNREADABLE is not None or B.PAGES == B.load_pages(),
          "PAGES is the folder's rows, read at import", (B.PAGES_UNREADABLE, len(B.PAGES)))
    check(CRS.PAGES is B.PAGES, "code_review_status check reads the same rows", type(CRS.PAGES))
    row = SL.PAGES_DIR + "/" + SL.row_name("design/specs/2099-01-01-x/boundary.md")
    sel = door_selects(B.TOP, [row], [row])      # an added row: the door also reads it as a listing
    check(sel == ["src/RimMandrake/Utils/boundary_check.py", "src/RimMandrake/Utils/selftest_boundary_check.py",
                  "src/RimMandrake/Utils/selftest_shared_lists.py"],
          "a new page row alone selects the tests that read the page list at ./publish, not every importer", sel)
    good = os.path.join(td, "good")
    SL.write_boundary_pages(good, {"design/specs/a/boundary.md": "src/t_a.py"}, doc="prose")
    check(B.load_pages(good) == {"design/specs/a/boundary.md": "src/t_a.py"}, "_config.json is prose, not a row",
          B.load_pages(good))
    for what, body in (("no folder", None), ("bad JSON", "{"), ("a list, not an object", "[]"),
                       ("a page named twice", '{"page": "design/specs/a/boundary.md", "tests": "y.py"}'),
                       ("a tests file that is not a string", '{"page": "design/specs/b/boundary.md", "tests": 3}'),
                       ("an empty tests file", '{"page": "design/specs/b/boundary.md", "tests": ""}')):
        bad = os.path.join(td, "bad_" + what.replace(" ", "_"))
        if body is not None:
            SL.write_boundary_pages(bad, {"design/specs/a/boundary.md": "src/t_a.py"})
            write(os.path.join(bad, SL.PAGES_DIR, "pages_bad.json"), body)
        try:
            B.load_pages(bad)
            got = "no refusal"
        except B.Unreadable as e:
            got = str(e)
        check(("pages_bad.json" if body is not None else "no such folder") in got,
              "a page folder with %s is Unreadable, the cause named" % what, got)
    copy = os.path.join(td, "tool")
    utils = os.path.join(copy, "src", "RimMandrake", "Utils")
    os.makedirs(utils)
    shutil.copy(TOOL, utils)
    shutil.copy(os.path.join(here, "shared_lists.py"), utils)
    SL.write_boundary_pages(copy, {"design/specs/a/boundary.md": "src/t_a.py"})
    write(os.path.join(copy, SL.PAGES_DIR, "x.json"), "{not json")
    r = subprocess.run([sys.executable, os.path.join(utils, "boundary_check.py")], capture_output=True, text=True,
                       timeout=120)
    out = r.stdout + r.stderr
    check(r.returncode == 3 and re.search(r"^UNREADABLE .*boundary_pages\.d.*x\.json", out, re.M)
          and "Traceback" not in out and "covered" not in out,
          "a broken row: the default run is UNREADABLE exit 3, no crash, no count", (r.returncode, out[-400:]))


def a_page_before_its_code(td, write):
    """RIMMANDRAKE_LET_PAGE_LAND_BEFORE_ITS_CODE_PLANNED_LINE: the standing ruling (§A boundary page before pipeline
    code, Decision 1) puts the page before the code, but a page whose tests file is not written yet read UNREADABLE and
    ./publish refused it. A page with a `PLANNED:` line that names its build item reads PLANNED (exit 0) while its tests
    file does not exist; once the tests file exists, the line changes nothing and each promise needs its test."""
    page = os.path.join(td, "planned.md")
    absent = os.path.join(td, "selftest_not_yet.py")
    body = ("# BOUNDARY: a store not built yet\n\n%s\n## PROMISES\n\n- **a-write-is-typed.** a.\n"
            "- **a-missing-row-stops.** b.\n")
    write(page, body % "PLANNED: no code yet; RIMMANDRAKE_BUILD_TYPED_SETTINGS_IN_STORE_STOP_BY_NAME builds it.\n")
    rc, out = run(page, "--tests", absent)
    check(rc == 0 and out.startswith("PLANNED") and "2 promises" in out
          and "RIMMANDRAKE_BUILD_TYPED_SETTINGS_IN_STORE_STOP_BY_NAME" in out and "covered" not in out,
          "a page before its code (PLANNED line, tests file not written): exit 0, PLANNED, its item and count named",
          (rc, out))
    write(page, body % "PLANNED: no code yet, someone builds it.\n")
    rc, out = run(page, "--tests", absent)
    check(rc == 3 and "UNREADABLE" in out, "a PLANNED line that names no item: the missing tests file stays UNREADABLE",
          (rc, out))
    write(page, body % "")
    rc, out = run(page, "--tests", absent)
    check(rc == 3 and "UNREADABLE" in out, "no PLANNED line: the missing tests file stays UNREADABLE", (rc, out))
    write(page, body % "PLANNED: no code yet; RIMMANDRAKE_BUILD_TYPED_SETTINGS_IN_STORE_STOP_BY_NAME builds it.\n")
    write(absent, "def t_a_write_is_typed():\n    pass\n\n\ndef main():\n    t_a_write_is_typed()\n")
    rc, out = run(page, "--tests", absent)
    check(rc == 1 and "promises covered 1 of 2" in out and "t_a_missing_row_stops" in out and "PLANNED" not in out,
          "once the tests file exists, the PLANNED line changes nothing: an untested promise is exit 1", (rc, out))
    # A page built by several items in turn: a promise that a later item builds says so on its own entry line, so the
    # first item can land its tests file without tests of promises that it does not build.
    staged = ("# BOUNDARY: a store built in steps\n\n## PROMISES\n\n- **a-write-is-typed.** a.\n"
              "- **a-missing-row-stops.** %s b.\n")
    write(page, staged % "(PLANNED: RIMMANDRAKE_MOVE_TICKET_LANE_STEERING_INTO_STORE)")
    rc, out = run(page, "--tests", absent)
    check(rc == 0 and "promises covered 1 of 2, 1 planned" in out and "RIMMANDRAKE_MOVE_TICKET_LANE_STEERING_INTO_STORE"
          in out and "t_a_missing_row_stops" in out and "FAIL" not in out,
          "an untested promise whose entry is PLANNED with its item: exit 0, counted planned, its item named", (rc, out))
    write(page, staged % "(PLANNED: later)")
    rc, out = run(page, "--tests", absent)
    check(rc == 1 and "FAIL promise a-missing-row-stops" in out,
          "a PLANNED entry that names no item is an untested promise: exit 1", (rc, out))
    write(absent, "def t_a_write_is_typed():\n    pass\n\n\ndef t_a_missing_row_stops():\n    pass\n\n\n"
                  "def main():\n    t_a_write_is_typed()\n    t_a_missing_row_stops()\n")
    write(page, staged % "(PLANNED: RIMMANDRAKE_MOVE_TICKET_LANE_STEERING_INTO_STORE)")
    rc, out = run(page, "--tests", absent)
    check(rc == 0 and "promises covered 2 of 2" in out and " planned" not in out,
          "a PLANNED entry whose test exists is covered like any other", (rc, out))


def a_page_with_no_code_line(td, write):
    """A page with no `Code:` or `Source:` line makes `code_review_status.py check` answer UNREADABLE for every file
    that no page names, never NO PAGE (seven registered pages, 2026-12-03). The run ./publish makes refuses the page,
    registered or not, and names the line to add; a page that has either line passes."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import contextlib
    import io
    import boundary_check as B
    root = os.path.join(td, "codeline")
    body = "# BOUNDARY: c\n\n%s\n## PROMISES\n\n- **x.** y.\n"
    pages = {}
    for name, line in (("has-code", "Code: `src/a.py`.\n"), ("has-source", "Source: `src/a.py`.\n"),
                       ("no-line", "Code lives in `src/a.py`.\n")):
        rel = "design/specs/%s/boundary.md" % name
        os.makedirs(os.path.join(root, os.path.dirname(rel)))
        write(os.path.join(root, rel), body % line)
        pages[rel] = "selftest_c.py"
    write(os.path.join(root, "selftest_c.py"), "def t_x():\n    pass\n\n\ndef main():\n    t_x()\n")
    top, rows = B.TOP, B.PAGES
    results = []
    for chosen in (["has-code", "has-source"], ["has-code", "has-source", "no-line"]):
        B.TOP, B.PAGES, buf = root, {k: v for k, v in pages.items() if k.split("/")[2] in chosen}, io.StringIO()
        hidden = os.path.join(root, "design", "specs", "no-line", "boundary.md")
        if "no-line" not in chosen:
            os.rename(hidden, hidden + ".away")
        try:
            with contextlib.redirect_stdout(buf):
                results.append((B.main([]), buf.getvalue()))
        finally:
            B.TOP, B.PAGES = top, rows
            if "no-line" not in chosen:
                os.rename(hidden + ".away", hidden)
    (ok_rc, ok_out), (rc, out) = results
    check(ok_rc == 0 and "UNREADABLE" not in ok_out, "pages with a Code: or a Source: line pass", (ok_rc, ok_out))
    named = [ln for ln in out.splitlines() if ln.startswith("UNREADABLE")]
    check(rc == 3 and len(named) == 1 and "no-line" in named[0] and "`Code:`" in named[0],
          "a page with no Code: or Source: line is refused by the run ./publish makes, the line to add named", (rc, out))


def main():
    td = tempfile.mkdtemp(prefix="selftest_boundary_check_")
    page, tests = os.path.join(td, "boundary.md"), os.path.join(td, "selftest_x.py")

    def write(p, s):
        with open(p, "w", encoding="utf-8") as f:
            f.write(s)
    write(page, "# BOUNDARY: x\n\n## DOES NOT SURVIVE (not promised)\n\n- **two-failures.** not a promise.\n\n"
                "## PROMISES (each one is owed a test)\n\n- **off-blocks-starts.** a.\n- **queue-is-the-store's.** b.\n"
                "\n## SURVIVES\n\n- **a-lost-lock.** c.\n\n## LIFE CYCLES\n\n- **run:** not a promise.\n")
    write(tests, "def t_off_blocks_starts():\n    pass\n\n\ndef main():\n    t_off_blocks_starts()\n")
    rc, out = run(page, "--tests", tests)
    check(rc == 1 and "promises covered 1 of 3" in out and "t_queue_is_the_stores" in out and "t_a_lost_lock" in out
          and "two_failures" not in out, "untested promise and SURVIVES entry: exit 1, each named; DOES NOT SURVIVE "
          "and LIFE CYCLES are not promises", (rc, out))
    write(tests, "def t_off_blocks_starts():\n    pass\n\n\ndef t_queue_is_the_stores():\n    pass\n\n\n"
                 "def t_lost():\n    pass\n\n\nt_a_lost_lock = t_lost\n\n\n"
                 "def main():\n    for t in (t_off_blocks_starts, t_queue_is_the_stores, t_lost):\n        t()\n")
    rc, out = run(page, "--tests", tests)
    check(rc == 0 and "promises covered 3 of 3" in out, "every promise tested (a def, or a name bound to one) and run by "
          "main(): exit 0", (rc, out))
    runtime_optional_test_counted(td, write)
    unrun = os.path.join(td, "selftest_unrun.py")
    write(unrun, "def t_off_blocks_starts():\n    pass\n\n\ndef t_queue_is_the_stores():\n    pass\n\n\n"
                 "def t_a_lost_lock():\n    pass\n\n\ndef main():\n    t_off_blocks_starts()\n    t_a_lost_lock()\n")
    rc, out = run(page, "--tests", unrun)
    check(rc == 1 and "promises covered 2 of 3" in out and "t_queue_is_the_stores" in out and "main()" in out,
          "a promise whose test exists but main() never runs it is not covered: exit 1, named", (rc, out))
    for what, body in (("no main()", "def t_off_blocks_starts():\n    pass\n"),
                       ("a main() that picks its tests at run time",
                        "def t_off_blocks_starts():\n    pass\n\n\ndef main():\n"
                        "    for k, v in list(globals().items()):\n        v() if k.startswith('t_') else None\n")):
        write(unrun, body)
        rc, out = run(page, "--tests", unrun)
        check(rc == 3 and "UNREADABLE" in out and "main()" in out and "covered" not in out,
              "a tests file with %s: which tests run cannot be read, exit 3, never covered" % what, (rc, out))
    for what, p, t in (("a page that does not exist", os.path.join(td, "absent.md"), tests),
                       ("a tests file that does not exist", page, os.path.join(td, "absent.py"))):
        rc, out = run(p, "--tests", t)
        check(rc == 3 and "UNREADABLE" in out and "covered" not in out, "%s: exit 3, UNREADABLE, no count" % what,
              (rc, out))
    nohead = os.path.join(td, "nohead.md")
    write(nohead, "# BOUNDARY: y\n\nsome prose, no PROMISES section\n")
    rc, out = run(nohead, "--tests", tests)
    check(rc == 3 and "UNREADABLE" in out and "PROMISES" in out, "a page with no PROMISES section cannot be parsed: "
          "exit 3, the cause named", (rc, out))
    badpy = os.path.join(td, "bad.py")
    write(badpy, "def t_x(:\n")
    rc, out = run(page, "--tests", badpy)
    check(rc == 3 and "UNREADABLE" in out, "a tests file that does not parse: exit 3", (rc, out))
    empty = os.path.join(td, "empty.md")
    write(empty, "# BOUNDARY: z\n\n## PROMISES\n\nnone yet.\n")
    rc, out = run(empty, "--tests", tests)
    check(rc == 4 and "NO PROMISES" in out and "covered" not in out, "a page with an empty PROMISES section: exit 4, "
          "its own outcome", (rc, out))
    page_only_change(td, write)
    pages_live_in_data_file(td, write)
    a_page_before_its_code(td, write)
    a_page_with_no_code_line(td, write)
    import shutil
    shutil.rmtree(td, ignore_errors=True)
    print("FAILED %d" % len(FAILS) if FAILS else "PASS selftest_boundary_check")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
