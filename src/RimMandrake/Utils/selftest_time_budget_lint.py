#!/usr/bin/env python3
"""time_budget_lint goes red on a planted tight budget and on one with no danger (fixtures and planted faults alone:
the live tree is the lint's own row in publish_tree_checks.json).

Page: design/specs/2026-11-24-time-budgets/boundary.md. exit 0 all pass, 1 a promise is broken.
"""
import io
import os
import sys
from contextlib import redirect_stdout
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import time_budget as T  # noqa: E402
import time_budget_lint as L  # noqa: E402

BAD = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        BAD.append(what)


def py(text, known=None):
    return L.judge(L.budgets_in_py("src/x.py", text), known or {})


CALL = "import subprocess\ndef f():\n    subprocess.run(['git', 'x'], timeout=%s)%s\n"
TAG = "  # budget: danger=a hung git holds the tick; evidence=x; longest=%s (a record)"
KNOWN = {"src/x.py::f::timeout": {"values": [30.0], "longest_s": 1}}
NEVER = "  # budget: danger=a hung git holds the tick; never reached in the 14 days to 2026-11-24; no record of its run"


def py_at(rel, text, known=None):
    return L.judge(L.budgets_in_py(rel, text), known or {})


def t_no_danger_is_refused():
    r = py(CALL % ("30", ""))
    check(len(r) == 1 and "names no danger" in r[0] and "src/x.py:3" in r[0], "no-danger-is-refused: a call (%s)" % r)
    check(len(py("LOAD_TIMEOUT_S = 90\n")) == 1, "no-danger-is-refused: a constant")
    check(len(py("def f(a, wait_s=5):\n    pass\n")) == 1, "no-danger-is-refused: a parameter default")
    check(len(py("ap.add_argument('--run-timeout', type=int, default=90)\n")) == 1, "no-danger-is-refused: an argparse default")
    check(len(L.judge(L.budgets_in_unit("a.service", "[Service]\nTimeoutStartSec=2min\n"), {})) == 1,
          "no-danger-is-refused: a unit")
    check(len(L.judge(L.budgets_in_unit("a.service", "ExecStart=x --max-seconds 1800\n"), {})) == 1,
          "no-danger-is-refused: --max-seconds in a unit")
    for directive in ("WatchdogSec", "RuntimeMaxSec"):
        text = "[Service]\n%s=30\n" % directive
        reds = L.judge(L.budgets_in_unit("a.service", text), {})
        check(len(reds) == 1 and "a.service:2" in reds[0] and "names no danger" in reds[0],
              "no-danger-is-refused: %s (%s)" % (directive, reds))
    check(len(L.judge(L.budgets_in_json("a.json", '{"p": {"run_max_s": 60}}'), {})) == 1, "no-danger-is-refused: a json key")
    check(len(L.judge(L.budgets_in_sh("a.sh", "timeout 70 x.exe\n"), {})) == 1, "no-danger-is-refused: a shell timeout")
    check(len(py(CALL % ("30", "  # budget: danger=none; longest=1s"))) == 1, "no-danger-is-refused: `danger=none` is no danger")
    check(len(py(CALL % ("30", "  # budget: danger=a hang"))) == 1, "no-danger-is-refused: a tag with no longest run")
    r = py(CALL % ("30", "  # budget: class=nosuch"))
    check(len(r) == 1 and "class=nosuch is not a class" in r[0],
          "no-danger-is-refused: an unknown class, named in the red line (codex_lane.py's class=hang stood red, 2026-12-03) (%s)" % r)


def t_tight_is_refused():
    r = py(CALL % ("99", TAG % "10s"))
    check(len(r) == 1 and "9.9 times" in r[0], "tight-is-refused: 99 s over a 10 s run (%s)" % r)
    check(py(CALL % ("100", TAG % "10s")) == [], "tight-is-refused: 100 s over a 10 s run is green")
    check(len(py(CALL % ("599", TAG % "1min"))) == 1 and py(CALL % ("600", TAG % "1min")) == [], "tight-is-refused: a unit in min")
    check(len(py(CALL % ("60 * 9", TAG % "60"))) == 1, "tight-is-refused: an arithmetic number is read")
    check(len(L.judge(L.budgets_in_unit("a.service", "# budget: danger=a hang; longest=90.3s\nTimeoutStartSec=90\n"), {})) == 1,
          "tight-is-refused: a page timer of 2026-11-23 (90 s over a 90.3 s run)")
    check(len(L.judge(L.budgets_in_json("a.json", '{"_limit_s": "danger=a hang; longest=5.7s", "limit_s": 4}'), {})) == 1,
          "tight-is-refused: the metronome's 4 s over a 5.7 s run")
    check(len(py(CALL % (str(T.PUBLISH_S // 20), "  # budget: class=publish"))) == 1 and
          py(CALL % (str(T.PUBLISH_S), "  # budget: class=publish")) == [], "tight-is-refused: a class's own longest run")
    check(py(CALL % (str(T.PUBLISH_S // 20), "  # budget: class=publish; stays=an owner's limit")) == [],
          "tight-is-refused: `stays=` after a class keeps the number, as the docstring says")


def t_a_class_tag_carries_the_class_number_at_most():
    """2026-12-07: codex_lane.GIT_TIMEOUT_S = 3600 carried `# budget: class=call` (a class of 1800 s, longest run 4 s) and
    stood green; gemini_lane then borrowed it as an agy session's wall and 7 Gemini jobs were cut at 3,600 s. The label gave
    the lint a longest run of 4 s, so any number above 40 s passed. A class names its number once (time_budget.CLASSES[..]["s"]):
    a bigger number is a different limit and takes a tag of its own."""
    call_s = T.CLASSES["call"]["s"]
    r = py(CALL % (str(call_s * 2), "  # budget: class=call"))
    check(len(r) == 1 and "class=call" in r[0] and str(call_s) in r[0] and "src/x.py:3" in r[0],
          "class-number: twice the class's number is red and names the class and its number (%s)" % r)
    check(py(CALL % (str(call_s), "  # budget: class=call")) == [], "class-number: the class's own number is green")
    check(py(CALL % ("60", "  # budget: class=call")) == [], "class-number: a smaller number above 10x the longest run is green")
    check(py(CALL % (str(call_s * 2), "  # budget: class=call; stays=an owner's limit")) == [],
          "class-number: `stays=` keeps a bigger number")
    own = "  # budget: danger=a hung agy session holds a slot; evidence=x; longest=300s (journal)"
    check(py(CALL % (str(call_s * 2), own)) == [], "class-number: a tag of its own with a measured longest run is green")


def t_a_systemd_run_property_is_a_budget():
    """2026-12-07: `-p RuntimeMaxSec=3600` in detached_helper.return_argv cut 3 clone returns that were working (51 min to
    2 h 50 min of CPU; 1251 returns in 14 days, the longest uncut 1174 s). The lint read unit files and Python numbers but not
    a property string in a systemd-run argument list, so no tag was ever asked of it."""
    text = "ARGV = ['systemd-run', '-p', 'RuntimeMaxSec=3600', '--', 'x']\n"
    r = py(text)
    check(len(r) == 1 and "RuntimeMaxSec" in r[0] and "names no danger" in r[0] and "src/x.py:1" in r[0],
          "systemd-run-property: RuntimeMaxSec=3600 in an argument list is a budget with no danger (%s)" % r)
    check(len(py("A = ['-p', 'TimeoutStopSec=90']\n")) == 1, "systemd-run-property: TimeoutStopSec")
    check(len(py("A = ['-p', 'TimeoutStartSec=600']\n")) == 1, "systemd-run-property: TimeoutStartSec")
    for directive in ("TimeoutSec", "WatchdogSec"):
        r = py("ARGV = ['systemd-run', '-p', '%s=90', '--', 'x']\n" % directive)
        check(len(r) == 1 and directive in r[0] and "names no danger" in r[0],
              "systemd-run-property: %s=90 in an argument list is a budget with no danger (%s)" % (directive, r))
    tagged = ("# budget: danger=a hung return holds its clone; evidence=x; longest=300s (a record)\n"
              "ARGV = ['systemd-run', '-p', 'RuntimeMaxSec=3600', '--', 'x']\n")
    check(py(tagged) == [], "systemd-run-property: a tag above it, 10x its longest run, is green")
    tight = tagged.replace("longest=300s", "longest=1200s")
    r = py(tight)
    check(len(r) == 1 and "times its longest real run" in r[0], "systemd-run-property: a tag under 10x is red (%s)" % r)
    check(py("A = ['-p', 'RuntimeMaxSec=%d' % bound]\nB = 'the unit has RuntimeMaxSec=3600 set'\n") == [],
          "systemd-run-property: a formatted value and a sentence are no number")
    check(L.budgets_in_py("src/RimMandrake/rimflow/selftest_x.py", text) == [],
          "systemd-run-property: a test's own argument list is not read")


def t_a_call_that_waits_for_a_long_unit_is_held_to_that_unit_not_to_a_small_call():
    """2026-12-07: `systemctl --user start rm-dispatcher.service` (seat_restart.py, a oneshot: start waits for the whole tick,
    111.5 s at the longest, rm-dispatcher.service in the unit list) stood in time_budgets.json at 60 s with the record of a
    small call (0.014 s) and timed out 3 times in 14 days. `systemctl stop` of a run unit waits for its stop steps (584 s at
    the longest, detached_helper.STOP_S) and stood at 120 s the same way. Each carries a tag of its own now, with the
    longest run of the thing it waits for."""
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
    want = (("src/RimMandrake/rimflow/seat_restart.py", "rm-dispatcher.service", 100.0),
            ("src/RimMandrake/rimflow/maturation_dispatch.py", '"stop", u]', 500.0),
            ("infrastructure/stevedesktop/worker.py", '"stop", st["unit"]]', 500.0))
    for rel, needle, floor in want:
        text = open(os.path.join(root, rel), encoding="utf-8").read()
        lines = text.splitlines()
        hits = [b for b in L.budgets_in_py(rel, text) if b.name == "timeout" and needle in " ".join(lines[max(0, b.line - 8):b.line])]
        hit = hits[-1] if hits else None     # seat_restart.py also starts the tick once, in its goodbye path, at 10 s
        tag = L.parse_tag(hit.tag) if hit else None
        check(bool(hits) and bool(tag) and tag["longest"] is not None and tag["longest"] >= floor and
              hit.value >= T.FACTOR * tag["longest"],
              "long-unit-wait: %s `%s` has its own tag, a longest run of at least %g s and a number 10x it (%s)" % (
                  rel.rsplit("/", 1)[-1], needle, floor, [(h.line, h.value, h.tag[:60]) for h in hits]))


def t_one_constant():
    keep = T.FACTOR
    try:
        T.FACTOR = 3
        check(py(CALL % ("30", TAG % "10s")) == [], "one-constant: FACTOR alone moves the line")
        T.FACTOR = 12
        check(len(py(CALL % ("100", TAG % "10s"))) == 1, "one-constant: FACTOR can raise the line above 10")
        check(py(CALL % ("120", TAG % "10s")) == [], "one-constant: the raised line is inclusive")
    finally:
        T.FACTOR = keep


def t_stays_green():
    check(py(CALL % ("5", TAG.replace("%s", "4s") + "; stays=his per-run stop")) == [], "stays-green: `stays` with its reason")
    check(py(CALL % ("time_budget.CALL_S", "")) == [], "stays-green: a name from time_budget.py")
    check(py("# budget: danger=a hang; longest=2s\n# more text\nX_TIMEOUT_S = 20\n") == [], "stays-green: a tag above the line")
    check(py("POLL_S = 3\nSTALE_COUNT = 3\nWINDOW_DAYS = 7\nBUDGET_USD = 5\nretries = 3\nx = dict(size=4)\n") == [],
          "stays-green: a poll, a window, a spend and a count are no time budget")


def t_known_stands():
    check(py(CALL % ("30", ""), KNOWN) == [], "known-stands: at its value")
    check(py(CALL % ("60", ""), KNOWN) == [], "known-stands: raised")
    budgets = L.budgets_in_py("src/x.py", CALL % ("60", ""))
    check(L.prune(budgets, KNOWN) == KNOWN, "known-stands: pruning a raised budget preserves its baseline")


def t_lowered_is_refused():
    r = py(CALL % ("20", ""), KNOWN)
    check(len(r) == 1 and "lowered" in r[0], "lowered-is-refused: 30 s to 20 s")
    budgets = L.budgets_in_py("src/x.py", CALL % ("20", ""))
    check(len(L.judge(budgets, L.prune(budgets, KNOWN))) == 1,
          "lowered-is-refused: pruning cannot accept a lower value")


def t_added_is_refused():
    two = CALL % ("30", "") + "    subprocess.run(['git', 'y'], timeout=30)\n"
    check(len(py(two, KNOWN)) == 1, "added-is-refused: a second call in the same function")
    budgets = L.budgets_in_py("src/x.py", two)
    check(len(L.judge(budgets, L.prune(budgets, KNOWN))) == 1,
          "added-is-refused: pruning cannot accept another call")


def t_known_is_held_to_the_factor():
    check(len(py(CALL % ("30", ""), {"src/x.py::f::timeout": {"values": [30.0], "longest_s": 3.8}})) == 1,
          "known-is-held-to-the-factor: 30 s over a 3.8 s record")


def t_no_class_is_refused():
    r = py(CALL % ("30", TAG % "UNMEASURED"))
    check(len(r) == 1 and "no class" in r[0], "no-class-is-refused: an UNMEASURED longest run (%s)" % r)
    r = py(CALL % ("30", ""), {"src/x.py::f::timeout": {"values": [30.0]}})
    check(len(r) == 1 and "no class" in r[0], "no-class-is-refused: a known budget with no longest_s (%s)" % r)
    check(len(py(CALL % ("30", "  # budget: danger=a hang; no record of its run"))) == 1,
          "no-class-is-refused: `no record` alone does not say if the budget was reached")
    check(len(py(CALL % ("30", "  # budget: never reached in the 14 days to 2026-11-24; no record of its run"))) == 1,
          "no-class-is-refused: never reached with no danger")
    check(len(py(CALL % ("30", "  # budget: danger=a hang; ends no work:"))) == 1, "no-class-is-refused: ends no work, and nothing said")
    two = CALL % ("30", "") + "    subprocess.run(['git', 'y'], timeout=60)\n"
    r = py(two, {"src/x.py::f::timeout": {"values": [30.0, 60.0], "longest_s": 1}})
    check(len(r) == 2 and "unlike" in r[0], "no-class-is-refused: one record for two unlike budgets (%s)" % r)
    b, known = L.budgets_in_py("src/x.py", CALL % ("30", "")), {"src/x.py::f::timeout": {"values": [30.0]}}
    check(L.classes(b, known) == {"NO CLASS": 1}, "no-class-is-refused: the count says NO CLASS")


def t_a_class_with_no_record_is_green():
    for text, state in ((NEVER, "NEVER REACHED"), (NEVER.replace("never reached in the 14 days to 2026-11-24", "its reach leaves no record"), "REACH NOT RECORDED"),
                        ("  # budget: danger=a dead timer; ends no work: the page says so", "ENDS NO WORK")):
        b = L.budgets_in_py("src/x.py", CALL % ("5", text))
        check(L.judge(b, {}) == [] and L.classes(b, {}) == {state: 1}, "a-class-with-no-record-is-green: %s" % state)
    b = L.budgets_in_py("src/x.py", "# budget: danger=a hung git holds the tick; never reached in the 14\n"
                                    "# budget: days to 2026-11-24; no record of its run\nX_TIMEOUT_S = 20\n")
    check(L.judge(b, {}) == [], "a-class-with-no-record-is-green: the words over two comment lines")


def t_a_test_budget_is_read():
    for rel in ("src/selftest_x.py", "src/acceptance/y.py", "src/z_accept.py", "src/z_mutants.py"):
        check(len(py_at(rel, CALL % ("30", ""))) == 1, "a-test-budget-is-read: a new one in %s" % rel)
        key = rel + "::f::timeout"
        check(py_at(rel, CALL % ("30", ""), {key: {"values": [30.0], "in_test": True}}) == [], "a-test-budget-is-read: a known one in %s" % rel)
        check(len(py_at(rel, CALL % ("20", ""), {key: {"values": [30.0], "in_test": True}})) == 1, "a-test-budget-is-read: a lowered one in %s" % rel)
        check(py_at(rel, CALL % ("0.1", "  # budget: fixture")) == [], "a-test-budget-is-read: a fixture in %s" % rel)
    check(len(py(CALL % ("0.1", "  # budget: fixture"))) == 1, "a-test-budget-is-read: no fixture outside a test")
    check(len(py(CALL % ("30", ""), {"src/x.py::f::timeout": {"values": [30.0], "in_test": True}})) == 1,
          "a-test-budget-is-read: in_test excuses nothing outside a test")
    budgets = L.scan(files=["src/RimMandrake/Utils/selftest_waitalive.py"])[0]
    check(len(budgets or ()) >= 1, "a-test-budget-is-read: the scan reads a selftest (%d budgets)" % len(budgets or ()))


def t_a_name_that_is_no_budget_costs_no_evaluation():
    """a-name-that-is-no-budget-costs-no-evaluation: a keyword or constant whose name is no time budget is not evaluated,
    and a call with no budget keyword is not unparsed (2026-12-16 waste read 76: the live tree evaluated 118,027 values and
    unparsed 230,950 calls to find 952 budgets)."""
    text = ("def f():\n" + "    g(x=1, y=2 * 3, name='a')\n" * 50 + "    count = 5\n"
            "    subprocess.run(['git'], timeout=30)  # budget: danger=a hung git; evidence=x; longest=1s (a record)\n")
    seen = {"num": 0, "unparse": 0}
    real_num, real_unparse = L._num, L.ast.unparse

    def num(n):
        seen["num"] += 1
        return real_num(n)

    def unparse(n):
        seen["unparse"] += 1
        return real_unparse(n)
    with patch.object(L, "_num", num), patch.object(L.ast, "unparse", unparse):
        got = L.budgets_in_py("src/x.py", text)
    check([(b.name, b.value, b.kind) for b in got] == [("timeout", 30.0, "argument of subprocess.run()")]
          and seen == {"num": 1, "unparse": 1},
          "a-name-that-is-no-budget-costs-no-evaluation: one budget found, %d evaluations, %d unparses (want 1, 1): %s"
          % (seen["num"], seen["unparse"], [(b.name, b.value, b.kind) for b in got]))


def t_blind():
    empty = L.scan(files=["nothing.txt"])
    check(empty == ([], []), "blind: no file in scope finds nothing")
    out = io.StringIO()
    with patch.object(L, "scan", return_value=empty), redirect_stdout(out):
        status = L.main([])
    check(status == 2 and "UNMEASURED" in out.getvalue(), "blind: an empty scan reports UNMEASURED and exits 2")


def t_the_tree_is_the_lints_own_row():
    """the-tree-is-the-lint's-own-row: the lint's own row reads the whole tree; no row runs this selftest on it."""
    import json
    rows = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "publish_tree_checks.json"),
                          encoding="utf-8"))["checks"]
    own = [c for c in rows if c["test"] == "src/RimMandrake/Utils/time_budget_lint.py"]
    check(own and own[0].get("form") and not own[0].get("nightly_only"),
          "the-tree-is-the-lint's-own-row: time_budget_lint.py is a form row of publish_tree_checks.json")
    check(not [c for c in rows if c["test"].endswith("/selftest_time_budget_lint.py")],
          "the-tree-is-the-lint's-own-row: no tree row runs this selftest on the live tree")
    check("L.scan(path_for" not in open(os.path.abspath(__file__), encoding="utf-8").read().replace(
        '"L.scan(path_for"', ""), "the-tree-is-the-lint's-own-row: this selftest never scans the live tree")


SCOPE_FLOOR = 10        # measured: a blind tree read keeps 0 (the edge paths alone); 46-56 kept on a real tree


def t_the_scope_is_the_globs():
    """scope_files matches the pipeline globs through one compiled pattern: it keeps exactly the files that fnmatch keeps,
    glob by glob, on a sample of the tracked tree and on paths at the edge of a glob."""
    import fnmatch
    import subprocess
    import shared_lists
    files = [f for f in subprocess.run(["git", "-C", L.REPO, "ls-files", "-z"], capture_output=True, text=True,
                                       timeout=T.CALL_S).stdout.split("\0") if f][::40]
    files += ["src/RimMandrake/rimflow/x.py", "src/RimMandrake/rimflow/x.pyc", "src/RimMandrake/rimflow/x.py/y",
              "xsrc/RimMandrake/rimflow/x.py", "src/RimMandrake/Utils/a b.sh", "src/RimMandrake/rimflow/sub/x.py",
              "design/specs/2026-11-24-time-budgets/x.md.bak", "design/specs/2026-11-23-agent-work-to-code/census/window.pyc"]
    globs = tuple(shared_lists.need_pipeline_tests(L.REPO)["pipeline_files"]) + L.ALSO
    want = [f for f in files if any(fnmatch.fnmatch(f, g) for g in globs)
            and not f.startswith(("src/RimMandrake/Utils/scene_contracts/", "infrastructure/state/",
                                  "src/RimMandrake/rimflow/fixtures/settings/"))
            and f != "src/RimMandrake/Utils/time_budgets.json"]
    got = L.scope_files(files=files)
    # a floor, not a count: the sample is every 40th tracked file, so how many it keeps moves with the tree (56 in a seat
    # clone, 46 in the publish checkout of 2026-12-04, both lists empty); 10 still refuses a blind read or empty globs
    check(got == want and len(want) >= SCOPE_FLOOR, "the-scope-is-the-globs: %d of %d sampled files kept, as fnmatch keeps them "
          "(only in scope_files: %s; only in fnmatch: %s)" % (len(got or ()), len(files), sorted(set(got or ()) - set(want))[:3],
                                                              sorted(set(want) - set(got or ()))[:3]))


def main():
    for t in (t_no_danger_is_refused, t_tight_is_refused, t_a_class_tag_carries_the_class_number_at_most,
              t_a_systemd_run_property_is_a_budget,
              t_a_call_that_waits_for_a_long_unit_is_held_to_that_unit_not_to_a_small_call, t_one_constant, t_stays_green,
              t_known_stands, t_lowered_is_refused, t_added_is_refused,
              t_known_is_held_to_the_factor, t_no_class_is_refused, t_a_class_with_no_record_is_green,
              t_a_test_budget_is_read, t_a_name_that_is_no_budget_costs_no_evaluation, t_blind, t_the_scope_is_the_globs, t_the_tree_is_the_lints_own_row):
        t()
    print("RESULT: %s" % ("FAIL %d" % len(BAD) if BAD else "PASS"))
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
