#!/usr/bin/env python3
"""Selftest of tests_name_their_part.py: the guard that refuses a new test declaration that names a whole unit.

Each case is named after a promise of design/specs/2026-12-04-tests-name-their-part/boundary.md. The cases run on a
throwaway git repo of their own (a mod with a test table and exercises.json, a pipeline test row, a publish tree-check
list and the guard's list), never on the live tree. Then three planted faults in the guard run, each in its own process
(`--mutate NAME`), and each must turn a case red: the checker is seen to see.

    python3 src/RimMandrake/rimflow/selftest_tests_name_their_part.py              every case, then the three mutants
    python3 src/RimMandrake/rimflow/selftest_tests_name_their_part.py --mutate X   the cases with fault X planted
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import tests_name_their_part as T  # noqa: E402

MUTANTS = {
    # a folder reads as narrow: a row that reads Source/ lands
    "blind_folders": lambda: setattr(T, "_dir_kind", lambda p: None),
    # the list is read by check, not by entry: a new whole entry on a listed check lands
    "list_by_check": lambda: setattr(T, "refusals", lambda found, listed: [
        e for e in found if not e["why"] and (e["place"], e["check"]) not in {(a, b) for a, b, _ in listed}]),
    # the list's growth is never read
    "growth_unread": lambda: setattr(T, "base_list", lambda root, base: None),
}

fails = []


def ok(cond, name, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(detail)[:600]))
    if not cond:
        fails.append(name)


MOD = "Mod"
TABLE = "design/concepts/Mod/version/test_table.json"
EXER = "design/concepts/Mod/version/exercises.json"
PROW = "src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_x.py.json"


def git(root, *a):
    r = subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, timeout=T.time_budget.CALL_S)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def write(root, rel, obj):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(obj if isinstance(obj, str) else json.dumps(obj, indent=1) + "\n")


def read(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return json.load(f)


def fixture():
    """-> (root, base sha): a repo whose test table holds one narrow row and one old row that reads the whole Source/
    folder, with the list made at the base commit."""
    root = tempfile.mkdtemp(prefix="tnp_")
    git(root, "init", "-q")
    git(root, "config", "user.email", "t@t")
    git(root, "config", "user.name", "t")
    write(root, "src/RimMandrake/Mod/Source/A.cs", "class A { void M() {} }\n")
    write(root, "src/RimMandrake/Mod/Source/B.cs", "class B {}\n")
    write(root, "src/RimMandrake/Mod/validation.py", "def sc_a():\n    pass\n")
    write(root, TABLE, {"tests": {
        "sc_a": {"id": "sc_a", "kind": "live_minimal", "file": "src/RimMandrake/Mod/validation.py",
                 "reads": ["src/RimMandrake/Mod/Source/A.cs::A,M"]},
        "T_old": {"id": "T_old", "kind": "offline", "file": "src/RimMandrake/Mod/validation.py",
                  "reads": ["src/RimMandrake/Mod/Source/"]}}})
    write(root, EXER, {"checks": {"sc_a": ["src/RimMandrake/Mod/Source/A.cs"]}})
    write(root, PROW, {"test": "src/RimMandrake/rimflow/selftest_x.py", "seconds": 1,
                       "inputs": ["src/RimMandrake/rimflow/x.py"]})
    write(root, "src/RimMandrake/Utils/pipeline_tests.d/_config.json", {"nightly": False})
    os.makedirs(os.path.join(root, "src/RimMandrake/Utils/pipeline_tests.d/pipeline_files"), exist_ok=True)
    write(root, T.TREE_CHECKS, {"checks": [{"test": "src/RimMandrake/Utils/lint_x.py", "inputs": ["src/RimMandrake/Utils/lint_x.py"]}]})
    write(root, "README", "fixture\n")
    T.write_list(root, "fixture")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    return root, git(root, "rev-parse", "HEAD")


def add_row(root, tid, row):
    d = read(root, TABLE)
    d["tests"][tid] = dict({"id": tid}, **row)
    write(root, TABLE, d)


def _fx(fn):
    """Run fn(root, base) on a fresh fixture, then remove it."""
    root, base = fixture()
    try:
        fn(root, base)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_whole_units_read_right():
    cases = [("*", "everything"), ("src/RimMandrake/Mod/Source/", "a whole source folder"),
             ("src/RimMandrake/Mod/Source/A.cs", None), ("src/RimMandrake/Mod/Source/A.cs::A,M", None),
             ("none", None), ("src/*.cs", "a whole tree"), ("src/RimMandrake/Utils/*.py", "a whole folder"),
             ("src/RimMandrake/Utils/scene*", None), ("src/RimMandrake (every ThingDef)", "a whole tree"),
             ("/mnt/c/Somewhere/", None), ("design/concepts/*/version/test_table.json", None),
             ("src/RimMandrake/fixtures/settings/**", "a whole folder"), ("src/*/Textures/*.[Pp][Nn][Gg]", "a whole tree"),
             ("c/t_c*", None), ("*[Rr][Aa][Ll][Pp][Hh]*", None), ("*.service.d/*.conf", "a whole tree"),
             ("design/concepts/*", "a whole folder")]
    got = [(e, T.whole_kind(e, REPO)) for e, _ in cases]     # src/RimMandrake is a folder of the real tree
    ok(got == cases, "whole-units-read-right", [g for g, c in zip(got, cases) if g != c])
    ok(T.suite_command("python3 src/RimMandrake/Utils/run_selftests.py") and
       T.suite_command("python3 -m unittest discover -s sim") and
       not T.suite_command("python3 src/RimMandrake/Utils/run_selftests.py --only selftest_x") and
       not T.suite_command("python3 lint.py --files src/RimMandrake/Utils/run_selftests.py"),
       "whole-units-read-right: a suite command is the runner run whole")

    def slim(root, base):       # a slim clone: git tracks the folder, the disk holds none of it
        shutil.rmtree(os.path.join(root, "src/RimMandrake/Mod/Source"))
        T._DIRS.pop(os.path.abspath(root), None)
        ok(T.whole_kind("src/RimMandrake/Mod/Source", root) == "a whole source folder",
           "whole-units-read-right: a tracked folder that the disk lacks is a folder")
    _fx(slim)

    def pytest_folder(root, base):
        write(root, "tests/test_one.py", "def test_one(): pass\n")
        add_row(root, "T_pytest", {"kind": "offline", "command": "pytest tests"})
        lines, rc = T.check(root, base)
        ok(rc == 1 and any("T_pytest command" in ln for ln in lines),
           "whole-units-read-right: pytest runs a directory without a trailing slash", lines)
        add_row(root, "T_pytest", {"kind": "offline", "command": "pytest tests/test_one.py"})
        lines, rc = T.check(root, base)
        ok(rc == 0, "whole-units-read-right: pytest on one file is narrow", lines)
    _fx(pytest_folder)


def t_an_old_listed_entry_nobody_changed_stays_green():
    def go(root, base):
        lines, rc = T.check(root, base)
        ok(rc == 0, "an-old-listed-entry-nobody-changed-stays-green", lines)
    _fx(go)


def t_a_commit_that_touches_no_declaration_stays_green():
    def go(root, base):
        write(root, "README", "changed\n")
        lines, rc = T.check(root, base)
        ok(rc == 0, "a-commit-that-touches-no-declaration-stays-green", lines)
    _fx(go)


def t_a_new_row_that_reads_a_whole_source_folder_is_refused_with_its_path_to_pass():
    def go(root, base):
        add_row(root, "sc_new", {"kind": "live_minimal", "reads": ["src/RimMandrake/Mod/Source/"]})
        lines, rc = T.check(root, base)
        ref = [ln for ln in lines if ln.startswith("REFUSED")]
        ok(rc == 1 and len(ref) == 1 and "sc_new" in ref[0] and "Path to pass" in ref[0]
           and "declaration_check.py --mod Mod --recall" in ref[0] and "whole_why" in ref[0],
           "a-new-row-that-reads-a-whole-source-folder-is-refused-with-its-path-to-pass", lines)
        flines, frc = T.check(root, None, [TABLE])
        ok(frc == 1 and any("sc_new" in ln for ln in flines), "the one-file check reads the same rule", flines)
        add_row(root, "sc_new", {"kind": "live_minimal", "reads": ["src/RimMandrake/Mod/Source/B.cs"]})
        lines, rc = T.check(root, base)
        ok(rc == 0, "the narrowed row lands", lines)
    _fx(go)


def t_a_new_whole_entry_on_a_listed_check_is_refused():
    def go(root, base):
        d = read(root, TABLE)
        d["tests"]["T_old"]["exercises"] = ["*"]
        write(root, TABLE, d)
        lines, rc = T.check(root, base)
        ok(rc == 1 and any("T_old" in ln and "'*'" in ln for ln in lines),
           "a-new-whole-entry-on-a-listed-check-is-refused", lines)
    _fx(go)


def t_a_whole_why_is_accepted():
    def go(root, base):
        d = read(root, TABLE)
        d["tests"]["T_old"]["exercises"] = ["*"]
        d["tests"]["T_old"]["whole_why"] = "a log budget reads every line the mod writes"
        write(root, TABLE, d)
        e = read(root, EXER)
        e["checks"]["sc_b"] = ["*"]
        e["whole_why"] = {"sc_b": "reads the whole load of the mod"}
        write(root, EXER, e)
        tc = read(root, T.TREE_CHECKS)
        tc["checks"].append({"test": "src/RimMandrake/Utils/lint_y.py", "inputs": ["*.md"],
                             "whole_why": "a prose lint reads every page"})
        write(root, T.TREE_CHECKS, tc)
        lines, rc = T.check(root, base)
        ok(rc == 0, "a-whole-why-is-accepted: on the row, in exercises.json by check id, on a tree check", lines)
        e["whole_why"] = {"sc_b": "   "}
        write(root, EXER, e)
        lines, rc = T.check(root, base)
        ok(rc == 1, "a-whole-why-is-accepted: an empty reason is no reason", lines)
    _fx(go)


def t_exercises_and_chains_are_read():
    def go(root, base):
        e = read(root, EXER)
        e["checks"]["sc_b"] = ["*"]
        e["chains"] = {"ch1": {"file": "src/RimMandrake/Mod/validation.py", "exercises": ["src/RimMandrake/Mod/Source"]}}
        write(root, EXER, e)
        lines, rc = T.check(root, base)
        ok(rc == 1 and any("sc_b" in ln for ln in lines) and any("chain:ch1" in ln for ln in lines),
           "exercises-and-chains-are-read", lines)
    _fx(go)


def t_door_inputs_are_read():
    def go(root, base):
        write(root, PROW, {"test": "src/RimMandrake/rimflow/selftest_x.py", "seconds": 1,
                           "inputs": ["src/RimMandrake/rimflow/*.py"]})
        tc = read(root, T.TREE_CHECKS)
        tc["checks"].append({"test": "src/RimMandrake/Utils/lint_y.py", "inputs": ["*.md"]})
        write(root, T.TREE_CHECKS, tc)
        lines, rc = T.check(root, base)
        ok(rc == 1 and any("selftest_x.py" in ln for ln in lines) and any("lint_y.py" in ln for ln in lines),
           "door-inputs-are-read", lines)
        write(root, PROW, {"test": "src/RimMandrake/rimflow/selftest_x.py", "seconds": 1,
                           "inputs": ["src/RimMandrake/rimflow/x*.py"]})
        tc["checks"].pop()
        write(root, T.TREE_CHECKS, tc)
        lines, rc = T.check(root, base)
        ok(rc == 0, "door-inputs-are-read: a family glob passes", lines)
    _fx(go)


def t_the_list_only_gets_shorter():
    def go(root, base):
        keep = open(os.path.join(root, T.LIST), encoding="utf-8").read()
        write(root, T.LIST, T.list_text(T.current_list(root) | {(TABLE, "sc_sneak", "src/RimMandrake/Mod/Source/")},
                                        "grown"))
        lines, rc = T.check(root, base)
        ok(rc == 1 and any("may only get shorter" in ln for ln in lines), "the-list-only-gets-shorter: growth refused",
           lines)
        write(root, T.LIST, T.list_text(set(), "emptied"))
        d = read(root, TABLE)
        d["tests"]["T_old"]["reads"] = ["src/RimMandrake/Mod/Source/A.cs"]
        write(root, TABLE, d)
        lines, rc = T.check(root, base)
        ok(rc == 0, "the-list-only-gets-shorter: a shorter list passes", lines)
        write(root, T.LIST, keep)
        lines, rc = T.check(root, base)
        ok(rc == 0 and any(ln.startswith("NOTE") and "prune" in ln for ln in lines),
           "the-list-only-gets-shorter: a stale entry is a note", lines)
        T.write_list(root, "pruned")
        ok(T.current_list(root) == set(), "the-list-only-gets-shorter: prune keeps no undeclared entry",
           T.current_list(root))
        d["tests"]["sc_new"] = {"id": "sc_new", "kind": "offline", "reads": ["src/RimMandrake/Mod/Source/"]}
        write(root, TABLE, d)
        T.write_list(root, "census again")
        ok(T.current_list(root) == set(), "the-list-only-gets-shorter: a census takes no new entry onto a list",
           T.current_list(root))
    _fx(go)


def t_a_base_with_no_list_is_the_commit_that_makes_it():
    def go(root, base):
        empty = git(root, "hash-object", "-t", "tree", "/dev/null")
        first = git(root, "commit-tree", empty, "-m", "nolist")
        write(root, T.LIST, T.list_text(T.current_list(root) | {(TABLE, "x", "src/RimMandrake/Mod/Source/")}, "new"))
        lines, rc = T.check(root, first)
        ok(rc == 0, "a-base-with-no-list-is-the-commit-that-makes-it", lines)
    _fx(go)


def t_could_not_look_is_exit_two():
    def go(root, base):
        ok(T.main(["check", "--root", root, "--base", "no-such-ref"]) == 2, "could-not-look-is-exit-two: a base git "
           "cannot resolve")
        write(root, EXER, "{ not json")
        ok(T.main(["check", "--root", root, "--base", base]) == 2,
           "could-not-look-is-exit-two: a declaration file that does not parse")
    _fx(go)


def t_the_tools_that_add_rows_refuse():
    def go(root, base):
        rr = T.refuse_rows({"sc_gen": {"kind": "live_minimal", "reads": ["src/RimMandrake/Mod/Source/"]}}, TABLE, root)
        ok(len(rr) == 1 and "Path to pass" in rr[0], "the-tools-that-add-rows-refuse: a generator's new row", rr)
        rr = T.refuse_rows({"T_old": {"kind": "offline", "reads": ["src/RimMandrake/Mod/Source/"]}}, TABLE, root)
        ok(rr == [], "the-tools-that-add-rows-refuse: a listed old row is written", rr)
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
        import shared_lists as SL
        out = io.StringIO()
        so, sys.stdout = sys.stdout, out
        try:
            rc_w = SL.main(["--root", root, "add-test", "src/RimMandrake/rimflow/selftest_w.py", "--seconds", "1",
                            "--input", "src/RimMandrake/rimflow/*"])
            refused_rows = SL.read_pipeline_tests(root)["tests"]
            rc_ok = SL.main(["--root", root, "add-test", "src/RimMandrake/rimflow/selftest_v.py", "--seconds", "1",
                             "--input", "src/RimMandrake/rimflow/*", "--whole-why", "a lint of every rimflow file"])
        finally:
            sys.stdout = so
        rows = {row["test"]: row for row in SL.read_pipeline_tests(root)["tests"]}
        ok(all(row["test"] != "src/RimMandrake/rimflow/selftest_w.py" for row in refused_rows),
           "the-tools-that-add-rows-refuse: refusal writes no row", refused_rows)
        ok(rows.get("src/RimMandrake/rimflow/selftest_v.py", {}).get("whole_why") == "a lint of every rimflow file",
           "the-tools-that-add-rows-refuse: the accepted row stores its reason", rows)
        ok(rc_w == 1 and "REFUSED" in out.getvalue() and rc_ok == 0,
           "the-tools-that-add-rows-refuse: shared_lists add-test", (rc_w, rc_ok, out.getvalue()))
    _fx(go)


def t_the_edit_hook_returns_the_fault_to_the_run():
    def go(root, base):
        sys.path.insert(0, os.path.join(REPO, ".claude", "hooks"))
        import declaration_names_part as H
        add_row(root, "sc_hook", {"kind": "live_minimal", "reads": ["*"]})
        previous = "design/concepts/Mod/previous/v1/version/test_table.json"
        write(root, previous, read(root, TABLE))
        err = io.StringIO()
        se, sys.stderr = sys.stderr, err
        try:
            hrc = H.main(io.StringIO(json.dumps({"tool_input": {"file_path": os.path.join(root, TABLE)}})), root)
            nrc = H.main(io.StringIO(json.dumps({"tool_input": {"file_path": os.path.join(root, "README")}})), root)
            previous_err = io.StringIO()
            sys.stderr = previous_err
            prc = H.main(io.StringIO(json.dumps({"tool_input": {"file_path": os.path.join(root, previous)}})), root)
            sys.stderr = err
            grc = H.main(io.StringIO("not json"), root)
        finally:
            sys.stderr = se
        ok(hrc == 2 and "sc_hook" in err.getvalue() and nrc == 0 and grc == 0,
           "the-edit-hook-returns-the-fault-to-the-run", (hrc, nrc, grc, err.getvalue()))
        ok(prc == 0 and not previous_err.getvalue(),
           "the-edit-hook-returns-the-fault-to-the-run: previous versions are ignored", previous_err.getvalue())
    _fx(go)


def t_the_census_counts_each_place():
    def go(root, base):
        c = T.census(root)
        live, off = c["test_table"]["Mod live"], c["test_table"]["Mod offline"]
        ok(live["whole_entries"] == 0 and len(live["checks"]) == 1 and off["whole_entries"] == 1
           and len(off["whole_checks"]) == 1 and c["door"]["publish_tree_checks tree"]["whole_entries"] == 0,
           "the-census-counts-each-place", {k: (v["whole_entries"], len(v["checks"])) for g in c.values()
                                             for k, v in g.items()})
    _fx(go)


def t_a_ticket_names_one_test_or_is_marked():
    acc = [("Fix x. Acceptance test: python3 src/RimMandrake/Utils/selftest_x.py goes green", None, "named"),
           ("Fix x", "cmd:python3 src/RimMandrake/rimflow/selftest_y.py", "named"),
           ("Fix x. Acceptance test: red on the parent, a planted row lands; after, it is refused", None, "case"),
           ("Fix x. Acceptance test: all selftests pass", None, "suite"),
           ("Fix x", "cmd:python3 src/RimMandrake/Utils/run_selftests.py", "suite"),
           ("Fix x. Acceptance test: none, a reading of the rules", None, "stated_none"),
           ("Fix x", None, "missing")]
    got = [(t, e, T.acceptance(t, e)[0]) for t, e, _ in acc]
    ok(got == acc, "a-ticket-names-one-test-or-is-marked: classes", [g for g, a in zip(got, acc) if g != a])
    ok(T.ticket_fault("Fix x. Acceptance test: all selftests pass") is not None and
       T.ticket_fault("Fix x") is not None and "rimflow shape" in T.ticket_fault("Fix x") and
       T.ticket_fault("Fix x. Acceptance test: red on the parent; green after") is None and
       T.ticket_fault("Owed act", kind="owed") is None,
       "a-ticket-names-one-test-or-is-marked: the fault")
    import cli
    import model
    import item_packet
    said = io.StringIO()
    ex = {"event": "file", "id": "RIMMANDRAKE_TEST_X"}
    ey = {"event": "file", "id": "RIMMANDRAKE_TEST_Y"}
    so, sys.stdout = sys.stdout, said
    try:
        cli._test_scope(ex, "Fix x. Acceptance test: all selftests pass", None, "task")
        cli._test_scope(ey, "Fix y. Acceptance test: python3 a/selftest_y.py", None, "task")
    finally:
        sys.stdout = so
    ok(str(ex.get("test_scope", "")).startswith("TEST SCOPE:") and "test_scope" not in ey
       and "TEST SCOPE" in said.getvalue() and "test_scope" in model.VERBS["file"]["opt"]
       and "test_scope" in model.VERBS["spawn"]["opt"]
       and "TEST SCOPE:" in item_packet._event_note(dict(ex, seat="BENCH", ts="t"))["text"],
       "a-ticket-names-one-test-or-is-marked: rimflow file marks the filing event, and the packet shows it", (ex, ey))

    with tempfile.TemporaryDirectory(prefix="tnp_spawn_") as root:
        env = {k: v for k, v in os.environ.items() if not k.startswith("RIMFLOW_")}
        env.update(RIMFLOW_LEDGER=os.path.join(root, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(root, "items"),
                   RIMFLOW_SEAT="BENCH", RM_DISPATCHER_STATE=os.path.join(root, "dispatcher"), RM_ROLE_UNIT="")
        name = "RIMMANDRAKE_TEST_SCOPE_SPAWN"
        r = subprocess.run([sys.executable, os.path.join(HERE, "cli.py"), "spawn", "--for", "BENCH",
                            "--from", "RIMMANDRAKE_TEST_SCOPE_PARENT/run-1@offline", "--name", name,
                            "--title", "Fix x. Acceptance test: all selftests pass"],
                           env=env, capture_output=True, text=True, timeout=T.time_budget.CALL_S)
        shard = os.path.join(root, "events", "BENCH.jsonl")
        events = []
        if os.path.isfile(shard):
            with open(shard, encoding="utf-8") as f:
                events = [json.loads(line) for line in f]
        ok(r.returncode == 0 and any(e.get("event") == "spawn" and e.get("name") == name
                                     and e.get("test_scope", "").startswith("TEST SCOPE:") for e in events),
           "a-ticket-names-one-test-or-is-marked: spawn records the suite fault", (r.stderr, r.stdout, events))


def t_the_check_reads_each_file_once():
    """The publish check parses each declaration file once and asks git two questions of the base (it resolves, and
    what list it holds); the waste read of 2026-12-16 measured two parses of each of 601 files and three git calls."""
    def go(root, base):
        loads, gits = [], []
        load, g = T._load, T._git
        T._load = lambda r, rel: (loads.append(rel), load(r, rel))[1]
        T._git = lambda r, *a: (gits.append(a[0]), g(r, *a))[1]
        try:
            lines, rc = T.check(root, base)
        finally:
            T._load, T._git = load, g
        ok(rc == 0 and len(loads) == len(set(loads)) == len(T.declaration_files(root)),
           "the-check-reads-each-file-once: one parse of each declaration file", (lines, sorted(loads)))
        ok(len(gits) == 2, "the-check-reads-each-file-once: two git calls of the base", gits)
    _fx(go)


def t_the_guard_sees_its_planted_faults():
    for name in MUTANTS:
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "--mutate", name], capture_output=True,
                           text=True, timeout=T.time_budget.CALL_S)    # the selftest runs in about 1 s
        red = [ln for ln in r.stdout.splitlines() if ln.startswith("FAIL")]
        ok(r.returncode == 1 and red, "the-guard-sees-its-planted-faults: %s is caught" % name,
           r.stdout[-600:] + r.stderr[-600:])
        if red:
            print("     %s turns red: %s" % (name, "; ".join(x[5:70] for x in red[:3])))


def main(argv):
    cases = (t_whole_units_read_right, t_an_old_listed_entry_nobody_changed_stays_green,
             t_a_commit_that_touches_no_declaration_stays_green,
             t_a_new_row_that_reads_a_whole_source_folder_is_refused_with_its_path_to_pass,
             t_a_new_whole_entry_on_a_listed_check_is_refused, t_a_whole_why_is_accepted, t_exercises_and_chains_are_read,
             t_door_inputs_are_read, t_the_list_only_gets_shorter, t_a_base_with_no_list_is_the_commit_that_makes_it,
             t_could_not_look_is_exit_two, t_the_tools_that_add_rows_refuse, t_the_edit_hook_returns_the_fault_to_the_run,
             t_the_census_counts_each_place, t_a_ticket_names_one_test_or_is_marked, t_the_check_reads_each_file_once)
    if "--mutate" in argv:
        MUTANTS[argv[argv.index("--mutate") + 1]]()
    for t in cases:
        t()
    if "--mutate" not in argv:
        t_the_guard_sees_its_planted_faults()
    print("tests name their part: %d case(s) failed" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
