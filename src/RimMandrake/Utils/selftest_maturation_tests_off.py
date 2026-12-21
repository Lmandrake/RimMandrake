#!/usr/bin/env python3
"""selftest_maturation_tests_off.py: the promises of design/specs/2026-12-20-maturation-tests-off/boundary.md, one test
each, by name. Offline, in temp trees; the last two read the real switch file of this repo.

    python3 src/RimMandrake/Utils/selftest_maturation_tests_off.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import maturation_tests_off as M   # noqa: E402
import nightly_scope               # noqa: E402
import publish as P                # noqa: E402

REPO = M.TOP
FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)))
    if not ok:
        FAILS.append(name)


def put(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def switch(root, tests, off=True):
    put(root, M.SWITCH_REL, json.dumps({"off": off, "tests": tests}))


def captured(fn, *a, **k):
    """-> (result, stdout, stderr) of fn, with the once-per-process dedupe cleared."""
    M._SAID.clear()
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        r = fn(*a, **k)
    return r, out.getvalue(), err.getvalue()


def t_switch_on_leaves_every_row():
    with tempfile.TemporaryDirectory() as d:
        switch(d, ["a.py"], off=False)
        cfg = {"tests": [{"test": "a.py"}, {"test": "b.py"}]}
        got = M.apply_to_cfg(cfg, d)
        check("switch_on_leaves_every_row", got is cfg and M.off_set(d) == frozenset(), got)


def t_no_switch_file_leaves_every_row():
    with tempfile.TemporaryDirectory() as d:
        cfg = {"tests": [{"test": "a.py"}]}
        check("no_switch_file_leaves_every_row", M.apply_to_cfg(cfg, d) is cfg and M.read(d) is None)


def t_switch_off_removes_listed_rows_and_keeps_the_rest():
    with tempfile.TemporaryDirectory() as d:
        switch(d, ["a.py"])
        for test in ("a.py", "b.py"):
            put(d, os.path.join(P.PIPELINE_TESTS, "tests", test + ".json"), json.dumps({"test": test}))
        put(d, os.path.join(P.PIPELINE_TESTS, "pipeline_files", "x.json"), json.dumps({"glob": "x"}))
        got = P.pipeline_cfg(d)
        check("switch_off_removes_listed_rows_and_keeps_the_rest",
              got["tests"] == [{"test": "b.py"}] and got.get("switched_off") == [{"test": "a.py"}]
              and got["pipeline_files"] == ["x"], got)


def t_skip_line_names_the_switch_the_count_and_not_a_pass():
    line = M.skip_line(7, "the door")
    check("skip_line_names_the_switch_the_count_and_not_a_pass",
          M.SWITCH_REL in line and "skipped 7 " in line and "NOT passed" in line and M.ON_COMMAND in line, line)


def t_unreadable_switch_turns_nothing_off_and_says_so():
    with tempfile.TemporaryDirectory() as d:
        put(d, M.SWITCH_REL, "{not json")
        got, _out, err = captured(M.off_set, d)
        check("unreadable_switch_turns_nothing_off_and_says_so", got == frozenset() and "UNREADABLE" in err, err)


def t_malformed_test_path_turns_nothing_off_and_says_so():
    with tempfile.TemporaryDirectory() as d:
        switch(d, ["a.py", None])
        got, _out, err = captured(M.off_set, d)
        check("malformed_test_path_turns_nothing_off_and_says_so",
              got == frozenset() and "MALFORMED" in err, (got, err))


def _door_fixture(d):
    put(d, "src/RimMandrake/rimflow/maturation_x.py", "X = 1\n")
    for n in ("selftest_maturation_x.py", "selftest_live_y.py"):
        put(d, "src/RimMandrake/rimflow/" + n, "import maturation_x\n")
    put(d, "src/RimMandrake/rimflow/other.py", "Y = 1\n")
    put(d, "src/RimMandrake/rimflow/selftest_other.py", "import other\n")
    switch(d, ["src/RimMandrake/rimflow/selftest_maturation_x.py"])
    rows = [{"test": "src/RimMandrake/rimflow/" + n, "inputs": []}
            for n in ("selftest_maturation_x.py", "selftest_live_y.py", "selftest_other.py")]
    return M.apply_to_cfg({"tests": rows, "pipeline_files": ["src/RimMandrake/rimflow/*.py"]}, d)


def t_door_skips_a_change_to_a_maturation_file_and_prints_the_line():
    with tempfile.TemporaryDirectory() as d:
        cfg = _door_fixture(d)
        sel, out, _ = captured(P.selected_pipeline, d, ["src/RimMandrake/rimflow/maturation_x.py"], cfg, (None, "t"))
        names = [os.path.basename(c["test"]) for c in sel]
        check("door_skips_a_change_to_a_maturation_file_and_prints_the_line",
              "selftest_maturation_x.py" not in names and "selftest_live_y.py" in names
              and "skipped 1 test(s)" in out and M.SWITCH_REL in out, (names, out))


def t_door_leaves_a_live_change_unchanged_and_prints_no_skip_line():
    with tempfile.TemporaryDirectory() as d:
        cfg = _door_fixture(d)
        sel, out, _ = captured(P.selected_pipeline, d, ["src/RimMandrake/rimflow/other.py"], cfg, (None, "t"))
        check("door_leaves_a_live_change_unchanged_and_prints_no_skip_line",
              [os.path.basename(c["test"]) for c in sel] == ["selftest_other.py"] and "SWITCHED OFF" not in out,
              (sel, out))


def t_tree_checks_skip_the_listed_and_print_the_line():
    with tempfile.TemporaryDirectory() as d:
        switch(d, ["t2.py"])
        cfg = {"checks": [{"test": "t1.py"}, {"test": "t2.py"}]}
        got, out, _ = captured(P.tree_selection, d, None, cfg)
        check("tree_checks_skip_the_listed_and_print_the_line",
              [c["test"] for c in got] == ["t1.py"] and "skipped 1 check(s)" in out, (got, out))


def t_nightly_set_skips_the_listed_and_counts_them():
    with tempfile.TemporaryDirectory() as d:
        put(d, "design/concepts/Mod/version/stage_record.json", json.dumps({"stage": "passed"}))
        put(d, "src/RimMandrake/Mod/selftest_a.py", "")
        put(d, "src/RimMandrake/Mod/selftest_b.py", "")
        switch(d, ["src/RimMandrake/Mod/selftest_a.py"])
        got = nightly_scope.tests_for(d)
        check("nightly_set_skips_the_listed_and_counts_them",
              got["tests"] == ["src/RimMandrake/Mod/selftest_b.py"]
              and got["switched_off"] == ["src/RimMandrake/Mod/selftest_a.py"], got)


def t_nightly_door_list_skips_the_listed_pipeline_and_tree_rows():
    with tempfile.TemporaryDirectory() as d:
        switch(d, ["p_off.py", "t_off.py"])
        pipeline = M.apply_to_cfg({"tests": [{"test": "p_off.py"}, {"test": "p_on.py"}]}, d)
        tree = {"checks": [{"test": "t_off.py"}, {"test": "t_on.py"}]}
        saved = P.pipeline_cfg, P._committed
        P.pipeline_cfg, P._committed = (lambda top: pipeline), (lambda top, rel: tree)
        try:
            got, out, _ = captured(P.nightly_door_list, d)
        finally:
            P.pipeline_cfg, P._committed = saved
        check("nightly_door_list_skips_the_listed_pipeline_and_tree_rows",
              sorted(k[0] for k in got) == ["p_on.py", "t_on.py"] and "skipped 2 test(s)" in out, (got, out))


def t_real_switch_lists_only_files_that_exist():
    doc = M.read(REPO)
    gone = [t for t in (doc or {}).get("tests", ()) if not os.path.isfile(os.path.join(REPO, t))]
    check("real_switch_lists_only_files_that_exist", doc is not None and not gone, gone)


def t_real_switch_keeps_the_live_tests_on():
    live = ["selftest_game_lock.py", "selftest_account_plan.py", "selftest_account_end.py", "selftest_publish.py",
            "selftest_nightly_scope.py", "selftest_shared_lists.py", "selftest_list_dispatch.py",
            "selftest_dispatch_two_games.py", "selftest_detached_helper.py", "selftest_control.py"]
    listed = {os.path.basename(t) for t in M.read(REPO).get("tests", ())}
    check("real_switch_keeps_the_live_tests_on", not (set(live) & listed), sorted(set(live) & listed))


def main():
    for t in (t_switch_on_leaves_every_row, t_no_switch_file_leaves_every_row,
              t_switch_off_removes_listed_rows_and_keeps_the_rest,
              t_skip_line_names_the_switch_the_count_and_not_a_pass,
              t_unreadable_switch_turns_nothing_off_and_says_so,
              t_malformed_test_path_turns_nothing_off_and_says_so,
              t_door_skips_a_change_to_a_maturation_file_and_prints_the_line,
              t_door_leaves_a_live_change_unchanged_and_prints_no_skip_line,
              t_tree_checks_skip_the_listed_and_print_the_line, t_nightly_set_skips_the_listed_and_counts_them,
              t_nightly_door_list_skips_the_listed_pipeline_and_tree_rows,
              t_real_switch_lists_only_files_that_exist, t_real_switch_keeps_the_live_tests_on):
        t()
    print("FAIL %d" % len(FAILS) if FAILS else "PASS selftest_maturation_tests_off")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
