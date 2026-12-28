#!/usr/bin/env python3
"""Selftest of tests_name_their_part.py: the guard that refuses a new test declaration that names a whole unit.

Each case is named after a promise of design/specs/2026-12-04-tests-name-their-part/boundary.md. The cases run on a
throwaway git repo of their own (a pipeline test row, a publish tree-check list and the guard's list), never on the live tree. Then three planted faults in the guard run, each in its own process
(`--mutate NAME`), and each must turn a case red: the checker is seen to see.

    python3 src/RimMandrake/rimflow/selftest_tests_name_their_part.py              every case, then the three mutants
    python3 src/RimMandrake/rimflow/selftest_tests_name_their_part.py --mutate X   the cases with fault X planted
"""
from contextlib import redirect_stdout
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


def listed(keys):
    entries = {}
    for pl, ch, en in sorted(keys):
        entries.setdefault(pl, {}).setdefault(ch, []).append(en)
    return {"made": "fixture", "entries": entries}


def fixture():
    """-> (root, base sha): a repo whose tree checks hold one narrow row and one old row that reads the whole Source/
    folder, with the list made at the base commit."""
    root = tempfile.mkdtemp(prefix="tnp_")
    git(root, "init", "-q")
    git(root, "config", "user.email", "t@t")
    git(root, "config", "user.name", "t")
    write(root, "src/RimMandrake/Mod/Source/A.cs", "class A { void M() {} }\n")
    write(root, "src/RimMandrake/Mod/Source/B.cs", "class B {}\n")
    write(root, "src/RimMandrake/Mod/validation.py", "def sc_a():\n    pass\n")
    write(root, PROW, {"test": "src/RimMandrake/rimflow/selftest_x.py", "seconds": 1,
                       "inputs": ["src/RimMandrake/rimflow/x.py"]})
    write(root, "src/RimMandrake/Utils/pipeline_tests.d/_config.json", {"nightly": False})
    os.makedirs(os.path.join(root, "src/RimMandrake/Utils/pipeline_tests.d/pipeline_files"), exist_ok=True)
    write(root, T.TREE_CHECKS, {"checks": [
        {"test": "src/RimMandrake/Utils/lint_x.py", "inputs": ["src/RimMandrake/Utils/lint_x.py"]},
        {"test": "T_old", "inputs": ["src/RimMandrake/Mod/Source/"]}]})
    write(root, "README", "fixture\n")
    write(root, T.LIST, listed({(e["place"], e["check"], e["entry"]) for rel in T.declaration_files(root)
                                 for e in T.wholes(root, rel) if not e["why"]}))
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    return root, git(root, "rev-parse", "HEAD")


def set_row(root, tid, **row):
    """The tree check `tid`, added or replaced."""
    d = read(root, T.TREE_CHECKS)
    d["checks"] = [c for c in d["checks"] if c["test"] != tid] + [dict(row, test=tid)]
    write(root, T.TREE_CHECKS, d)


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
        ok(T.suite_command("pytest tests", root) and not T.suite_command("pytest tests/test_one.py", root),
           "whole-units-read-right: pytest runs a directory without a trailing slash, and one file is narrow")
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
        set_row(root, "sc_new", inputs=["src/RimMandrake/Mod/Source/"])
        lines, rc = T.check(root, base)
        ref = [ln for ln in lines if ln.startswith("REFUSED")]
        ok(rc == 1 and len(ref) == 1 and "sc_new" in ref[0] and "Path to pass" in ref[0] and "whole_why" in ref[0],
           "a-new-row-that-reads-a-whole-source-folder-is-refused-with-its-path-to-pass", lines)
        flines, frc = T.check(root, None, [T.TREE_CHECKS])
        ok(frc == 1 and any("sc_new" in ln for ln in flines), "the one-file check reads the same rule", flines)
        set_row(root, "sc_new", inputs=["src/RimMandrake/Mod/Source/B.cs"])
        lines, rc = T.check(root, base)
        ok(rc == 0, "the narrowed row lands", lines)
    _fx(go)


def t_a_new_whole_entry_on_a_listed_check_is_refused():
    def go(root, base):
        set_row(root, "T_old", inputs=["src/RimMandrake/Mod/Source/", "*"])
        lines, rc = T.check(root, base)
        ok(rc == 1 and any("T_old" in ln and "'*'" in ln for ln in lines),
           "a-new-whole-entry-on-a-listed-check-is-refused", lines)
    _fx(go)


def t_a_whole_why_is_accepted():
    def go(root, base):
        set_row(root, "T_old", inputs=["*"], whole_why="a log budget reads every line the mod writes")
        write(root, PROW, {"test": "src/RimMandrake/rimflow/selftest_x.py", "seconds": 1, "inputs": ["*.md"],
                           "whole_why": "a prose lint reads every page"})
        lines, rc = T.check(root, base)
        ok(rc == 0, "a-whole-why-is-accepted: on a tree check, on a pipeline row", lines)
        set_row(root, "T_old", inputs=["*"], whole_why="   ")
        lines, rc = T.check(root, base)
        ok(rc == 1, "a-whole-why-is-accepted: an empty reason is no reason", lines)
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


def t_could_not_look_is_exit_two():
    def go(root, base):
        def check_cause(ref, cause):
            out = io.StringIO()
            with redirect_stdout(out):
                rc = T.main(["check", "--root", root, "--base", ref])
            said = out.getvalue()
            ok(rc == 2 and "COULD NOT LOOK" in said and cause in said,
               "could-not-look-is-exit-two: names " + cause, (rc, said))

        check_cause("no-such-ref", "no-such-ref")
        write(root, PROW, "{ not json")
        check_cause(base, PROW)
    _fx(go)


def t_the_tools_that_add_rows_refuse():
    def go(root, base):
        rr = T.refuse_rows({"sc_gen": {"inputs": ["src/RimMandrake/Mod/Source/"]}}, T.TREE_CHECKS, root)
        ok(len(rr) == 1 and "Path to pass" in rr[0], "the-tools-that-add-rows-refuse: a generator's new row", rr)
        rr = T.refuse_rows({"T_old": {"inputs": ["src/RimMandrake/Mod/Source/"]}}, T.TREE_CHECKS, root)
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
             t_a_new_whole_entry_on_a_listed_check_is_refused, t_a_whole_why_is_accepted,
             t_door_inputs_are_read, t_could_not_look_is_exit_two, t_the_tools_that_add_rows_refuse, t_a_ticket_names_one_test_or_is_marked, t_the_check_reads_each_file_once)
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
