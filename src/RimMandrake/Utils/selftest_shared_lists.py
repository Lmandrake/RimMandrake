#!/usr/bin/env python3
"""selftest_shared_lists.py - the promises of design/specs/2026-11-30-shared-lists-one-file-per-row/boundary.md.

Each test builds its folders in a temp dir and runs the real reader, writer and git. Exit 0 when every check passes."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shared_lists as S  # noqa: E402

FAILS = []


def check(ok, what, got=None):
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(what)


CFG = {"_doc": "prose", "nightly": False, "timeout_s": 60, "live_excluded": {"pipe/t_live.py": "live"},
       "tests": [{"test": "pipe/t_a.py", "seconds": 1, "inputs": ["x/*"]},
                 {"test": "src/RimMandrake/rimflow/t_b.py", "seconds": 2, "any_change": True, "inputs": ["y.md"]}],
       "pipeline_files": ["pipe/*.py", "src/RimMandrake/rimflow/*.py"]}
PAGES = {"design/specs/a/boundary.md": "pipe/t_a.py", "design/specs/b/boundary.md": "pipe/t_b.py"}


def by_name(rows, key):
    return sorted(rows, key=lambda r: S.row_name(r[key] if isinstance(r, dict) else r))


def git(cwd, *a):
    return subprocess.run(["git", "-C", cwd] + list(a), capture_output=True, text=True, timeout=120)
    # budget: danger=a git call that hangs holds this test with no end; longest=0.2s


def t_the_folder_reads_as_the_old_list():
    with tempfile.TemporaryDirectory() as d:
        check(S.read_pipeline_tests(d) is None and S.read_boundary_pages(d) is None, "an absent folder reads as None")
        S.write_pipeline_tests(d, CFG)
        S.write_boundary_pages(d, PAGES, doc="prose")
        got = S.read_pipeline_tests(d)
        want = dict(CFG, tests=by_name(CFG["tests"], "test"), pipeline_files=sorted(CFG["pipeline_files"],
                                                                                    key=S.row_name))
        check(got == want, "the pipeline folder reads as the one list did", got)
        check(S.read_boundary_pages(d) == PAGES, "the page folder reads as {page: tests file}")
        names = sorted(os.listdir(os.path.join(d, S.PIPELINE_DIR, "tests")))
        check(names == ["pipe.t_a.py.json", "rimflow.t_b.py.json"], "a test row's file is row_name of its test", names)


def t_a_bad_row_is_unreadable():
    for what, rel, body in (
            ("a row that does not parse", "tests/x.json", "{not json"),
            ("a row that is not an object", "tests/x.json", "[1]"),
            ("a test row with no test", "tests/x.json", '{"seconds": 1}'),
            ("a test row whose test is empty", "tests/x.json", '{"test": ""}'),
            ("a glob row with no glob", "pipeline_files/x.json", '{"path": "a"}'),
            ("a twin test row", "tests/x.json", '{"test": "pipe/t_a.py"}'),
            ("a twin glob row", "pipeline_files/x.json", '{"glob": "pipe/*.py"}'),
            ("a config that is not an object", "_config.json", "[]")):
        with tempfile.TemporaryDirectory() as d:
            S.write_pipeline_tests(d, CFG)
            with open(os.path.join(d, S.PIPELINE_DIR, rel), "w") as f:
                f.write(body)
            try:
                S.read_pipeline_tests(d)
                check(False, "%s is Unreadable" % what, "read")
            except S.Unreadable as e:
                check(rel.split("/")[-1] in str(e), "%s is Unreadable, the file named" % what, str(e))
    for what, body in (("a page row with no tests", '{"page": "design/specs/c/boundary.md"}'),
                       ("a twin page row", '{"page": "design/specs/a/boundary.md", "tests": "z.py"}')):
        with tempfile.TemporaryDirectory() as d:
            S.write_boundary_pages(d, PAGES)
            with open(os.path.join(d, S.PAGES_DIR, "x.json"), "w") as f:
                f.write(body)
            try:
                S.read_boundary_pages(d)
                check(False, "%s is Unreadable" % what, "read")
            except S.Unreadable as e:
                check("x.json" in str(e), "%s is Unreadable, the file named" % what, str(e))


def t_the_retired_file_is_refused():
    for folder, retired, read, write in ((S.PIPELINE_DIR, S.RETIRED[S.PIPELINE_DIR], S.read_pipeline_tests,
                                          lambda d: S.write_pipeline_tests(d, CFG)),
                                         (S.PAGES_DIR, S.RETIRED[S.PAGES_DIR], S.read_boundary_pages,
                                          lambda d: S.write_boundary_pages(d, PAGES))):
        with tempfile.TemporaryDirectory() as d:
            write(d)
            with open(os.path.join(d, retired), "w") as f:
                f.write("{}")
            try:
                read(d)
                check(False, "%s beside its folder is refused" % retired, "read")
            except S.Unreadable as e:
                check(folder in str(e) and os.path.basename(retired) in str(e),
                      "%s beside its folder is refused, the folder named" % os.path.basename(retired), str(e))
        with tempfile.TemporaryDirectory() as d:        # the retired file alone (no folder) is refused too
            os.makedirs(os.path.dirname(os.path.join(d, retired)))
            with open(os.path.join(d, retired), "w") as f:
                f.write("{}")
            try:
                read(d)
                check(False, "%s alone is refused" % retired, "read")
            except S.Unreadable:
                check(True, "%s alone is refused" % os.path.basename(retired))


def _repo(d):
    git(d, "init", "-q", "-b", "main")
    git(d, "config", "user.email", "t@t")
    git(d, "config", "user.name", "t")
    S.write_pipeline_tests(d, CFG)
    S.write_boundary_pages(d, PAGES)
    git(d, "add", "-A")
    git(d, "commit", "-qm", "base")


def _add(d, branch, argv):
    git(d, "checkout", "-q", "-b", branch, "main")
    rc = S.main(["--root", d] + argv)
    git(d, "add", "-A")
    git(d, "commit", "-qm", branch)
    return rc


def t_two_writers_of_two_rows_merge_clean():
    with tempfile.TemporaryDirectory() as d:
        _repo(d)
        r1 = _add(d, "one", ["add-test", "pipe/t_c.py", "--seconds", "3", "--input", "c/t_c*"])   # a family glob: a whole folder is refused (tests_name_their_part.py)
        r2 = _add(d, "two", ["add-test", "pipe/t_d.py", "--seconds", "4"])
        r3 = _add(d, "three", ["add-page", "design/specs/c/boundary.md", "pipe/t_c.py"])
        r4 = _add(d, "four", ["add-file", "lib/*.py"])
        git(d, "checkout", "-q", "main")
        m = [git(d, "merge", "-q", "--no-edit", b).returncode for b in ("one", "two", "three", "four")]
        check((r1, r2, r3, r4) == (0, 0, 0, 0) and m == [0, 0, 0, 0], "four writers of four rows merge clean",
              ((r1, r2, r3, r4), m))
        got = S.read_pipeline_tests(d)
        check({t["test"] for t in got["tests"]} == {"pipe/t_a.py", "src/RimMandrake/rimflow/t_b.py", "pipe/t_c.py",
                                                    "pipe/t_d.py"} and "lib/*.py" in got["pipeline_files"]
              and S.read_boundary_pages(d).get("design/specs/c/boundary.md") == "pipe/t_c.py",
              "the merged folders read with every row")
        check(S.main(["--root", d, "add-test", "pipe/t_d.py", "--seconds", "1"]) == 2,
              "add-test of a row that is there already exits 2")
    with tempfile.TemporaryDirectory() as d:
        _repo(d)
        _add(d, "one", ["add-test", "pipe/t_c.py", "--seconds", "3"])
        _add(d, "two", ["add-test", "pipe/t_c.py", "--seconds", "5"])
        git(d, "checkout", "-q", "main")
        git(d, "merge", "-q", "--no-edit", "one")
        r = git(d, "merge", "-q", "--no-edit", "two")
        check(r.returncode != 0, "two writers of the same row conflict", r.returncode)


def t_distinct_paths_with_the_same_flattened_name():
    nested, dotted = "pipe/a/b.py", "pipe/a.b.py"
    with tempfile.TemporaryDirectory() as d:
        _repo(d)
        r1 = _add(d, "nested", ["add-test", nested, "--seconds", "3"])
        r2 = _add(d, "dotted", ["add-test", dotted, "--seconds", "4"])
        git(d, "checkout", "-q", "main")
        first = git(d, "merge", "-q", "--no-edit", "nested")
        second = git(d, "merge", "-q", "--no-edit", "dotted")
        check((r1, r2, first.returncode, second.returncode) == (0, 0, 0, 0),
              "different paths with the same flattened name merge clean", second.stderr)
        if second.returncode == 0:
            check({nested, dotted} <= {row["test"] for row in S.read_pipeline_tests(d)["tests"]},
                  "both paths survive the merge")
    with tempfile.TemporaryDirectory() as d:
        rows = [{"test": nested, "seconds": 3}, {"test": dotted, "seconds": 4}]
        S.write_pipeline_tests(d, {"tests": rows})
        check(by_name(S.read_pipeline_tests(d)["tests"], "test") == by_name(rows, "test"),
              "bulk writing paths with the same flattened name keeps both")

    with tempfile.TemporaryDirectory() as d:
        legacy = os.path.join(d, S.PIPELINE_DIR, S.TESTS, "pipe.a.b.py.json")
        S._write(legacy, {"test": dotted, "seconds": 4})
        rc = S.main(["--root", d, "add-test", nested, "--seconds", "3"])
        check(rc == 0 and {row["test"] for row in S.read_pipeline_tests(d)["tests"]} == {nested, dotted},
              "a legacy filename for the dotted path leaves room for the nested path")


def t_write_then_read_is_equal():
    with tempfile.TemporaryDirectory() as d:
        S.write_pipeline_tests(d, CFG)
        S.write_pipeline_tests(d, dict(CFG, tests=CFG["tests"][:1]))     # a rewrite removes the rows it lacks
        got = S.read_pipeline_tests(d)
        check(got == dict(CFG, tests=CFG["tests"][:1], pipeline_files=sorted(CFG["pipeline_files"], key=S.row_name)),
              "a rewrite reads back equal, the dropped row gone", got)
        lead = dict(CFG, pipeline_files=["design/specs/*/boundary.md", "_x.py", "a.py"])
        S.write_pipeline_tests(d, lead)
        check(sorted(S.read_pipeline_tests(d)["pipeline_files"]) == sorted(lead["pipeline_files"]),
              "a row whose file name starts with _ is a row, not prose (only _config.json is)",
              S.read_pipeline_tests(d)["pipeline_files"])
        S.write_boundary_pages(d, PAGES)
        check(S.read_boundary_pages(d) == PAGES, "pages read back equal")
        odd = {"design/specs/a*b/boundary.md": "t.py", "design/specs/a?b/boundary.md": "u.py"}
        S.write_boundary_pages(d, odd)
        names = os.listdir(os.path.join(d, S.PAGES_DIR))
        check(S.read_boundary_pages(d) == odd and not any(c in n for n in names for c in '*?:<>|"\\'),
              "keys with characters Windows refuses get two distinct legal names", names)


def t_the_git_tree_reads_as_the_checkout():
    with tempfile.TemporaryDirectory() as d:
        _repo(d)
        run = lambda *a: git(d, *a)  # noqa: E731
        check(S.read_pipeline_tests_at(run, "HEAD") == S.read_pipeline_tests(d), "the committed tree reads as its checkout")
        git(d, "rm", "-rq", S.PIPELINE_DIR)
        git(d, "commit", "-qm", "gone")
        check(S.read_pipeline_tests_at(run, "HEAD") is None, "a tree with no folder reads as None")
        try:
            S.read_pipeline_tests_at(run, "no-such-rev")
            check(False, "an unknown rev is Unreadable", "read")
        except S.Unreadable:
            check(True, "an unknown rev is Unreadable")


def t_the_git_tree_reads_in_two_git_calls():
    with tempfile.TemporaryDirectory() as d:
        _repo(d)
        cfg = S.read_pipeline_tests(d)
        cfg["tests"] = cfg["tests"] + [{"test": "pipe/t_%02d.py" % i, "seconds": i, "_why": "caf\u00e9 \"q\"\n"}
                                       for i in range(12)]
        S.write_pipeline_tests(d, cfg)
        git(d, "add", "-A")
        git(d, "commit", "-qm", "many rows")
        calls = []

        def run(*a):
            calls.append(a[0])
            return subprocess.run(["git", "-C", d] + list(a), capture_output=True, text=True,
                                  timeout=120)
        got = S.read_pipeline_tests_at(run, "HEAD")
        check(got == S.read_pipeline_tests(d), "a tree of many rows reads as its checkout")
        check(len(calls) <= 2, "the git tree is read in two git calls, not one per row", calls)
        calls.clear()
        old_limit = S.SHOW_ARG_BYTES
        S.SHOW_ARG_BYTES = 400
        try:
            got_chunked = S.read_pipeline_tests_at(run, "HEAD")
        finally:
            S.SHOW_ARG_BYTES = old_limit
        check(got_chunked == S.read_pipeline_tests(d), "a tree over SHOW_ARG_BYTES still reads as its checkout")
        check(2 < len(calls) < 12, "a tree over SHOW_ARG_BYTES splits into multiple batched git show calls", calls)
        with open(os.path.join(d, S.PIPELINE_DIR, S.FILES, "crlf.json"), "w", newline="") as f:
            f.write('{\r\n  "glob": "crlf/*.py"\r\n}\r\n')
        git(d, "add", "-A")
        git(d, "commit", "-qm", "a CRLF row")
        check(S.read_pipeline_tests_at(run, "HEAD") == S.read_pipeline_tests(d),
              "a row whose text git's text mode changes (CRLF) still reads as its checkout")
        with open(os.path.join(d, S.PIPELINE_DIR, S.FILES, "empty.json"), "w"):
            pass
        git(d, "add", "-A")
        git(d, "commit", "-qm", "an empty row")
        try:
            S.read_pipeline_tests_at(run, "HEAD")
            check(False, "an empty committed row is Unreadable", "read")
        except S.Unreadable as e:
            check("empty.json" in str(e), "an empty committed row is Unreadable, named", str(e))


def t_the_digest_moves_with_each_row():
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as e:
        S.write_pipeline_tests(d, CFG)
        S.write_pipeline_tests(e, CFG)
        a = S.digest(d, S.PIPELINE_DIR)
        check(a == S.digest(e, S.PIPELINE_DIR), "equal folders have one digest")
        S.main(["--root", d, "add-file", "z/*.py"])
        b = S.digest(d, S.PIPELINE_DIR)
        S.write_pipeline_tests(d, dict(CFG, tests=[dict(CFG["tests"][0], seconds=9), CFG["tests"][1]]))
        c = S.digest(d, S.PIPELINE_DIR)
        S.write_pipeline_tests(d, dict(CFG, tests=CFG["tests"][:1]))
        f = S.digest(d, S.PIPELINE_DIR)
        check(len({a, b, c, f}) == 4, "an added, a changed and a removed row each move the digest", (a, b, c, f))


def t_the_real_folders_read():
    top = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    p, b = S.read_pipeline_tests(top), S.read_boundary_pages(top)
    check(p is not None and len(p["tests"]) > 0 and len(p["pipeline_files"]) > 0 and "timeout_s" in p,
          "the repo's pipeline folder reads", None if p is None else len(p["tests"]))
    check(b is not None and len(b) > 0, "the repo's page folder reads")


def main():
    for t in (t_the_folder_reads_as_the_old_list, t_a_bad_row_is_unreadable, t_the_retired_file_is_refused,
              t_two_writers_of_two_rows_merge_clean, t_distinct_paths_with_the_same_flattened_name,
              t_write_then_read_is_equal, t_the_git_tree_reads_as_the_checkout, t_the_git_tree_reads_in_two_git_calls,
              t_the_digest_moves_with_each_row, t_the_real_folders_read):
        t()
    print("FAIL: %d check(s) failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
