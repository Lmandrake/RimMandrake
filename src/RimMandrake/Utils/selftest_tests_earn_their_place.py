#!/usr/bin/env python3
"""selftest_tests_earn_their_place.py -- the promises of design/specs/2026-12-11-tests-earn-their-place/boundary.md.

Part 1, style lints first at the door: the style door (style_door.py, publish.style_gate) judges the change's own files
before any other check and with no deadline; a fault refuses as a fault of form with a REPAIR line; a lint row read
green on the change is not run again at that door; a lint whose own code or list the change edits is owed its whole-tree
row, never deferred. The danger: 30 of the 38 form-lint breaks of 2026-12-04..11 whose culprit was bisected landed with
the lint deferred by the door's budget fit, and each held the last-verified pointer (the page's evidence).

Part 2, one fault, one red: a style fault in the tree is a red of its lint's whole-tree run alone; each lint's selftest
reads fixtures and planted faults and stays green with the fault in the tree.

Offline: a shared sparse clone of this repo's HEAD, with this working tree's style door and lints laid over it, stands in
for a candidate. Exit 0 = every case passes, 1 = a case failed.
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
os.environ.setdefault("PUBLISH_RM_ROOT", tempfile.mkdtemp(prefix="tests-earn-root-"))
import publish as P  # noqa: E402
import style_door as SD  # noqa: E402

P.RM_ROOT = os.environ["PUBLISH_RM_ROOT"]
BAD = []
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null"]


def check(ok, what, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else "  -- %s" % (str(got)[-900:],)))
    if not ok:
        BAD.append(what)


def git(cwd, *a):
    return subprocess.run(GIT + list(a), cwd=cwd, capture_output=True, text=True, check=True, timeout=600).stdout.strip()


# the working tree's own style door and lints (and what they read), laid over the fixture: the test judges this code
LAID = ["src/RimMandrake/Utils/style_door.py", "src/RimMandrake/rimflow/selftest_no_bare_cuts.py",
        "src/RimMandrake/Utils/time_budget_lint.py", "src/RimMandrake/Utils/time_budget.py",
        "src/RimMandrake/Utils/time_budgets.json", "src/RimMandrake/Utils/call_deadline_lint.py",
        "src/RimMandrake/Utils/call_deadline_allowlist.json", "src/RimMandrake/Utils/failure_counter_lint.py",
        "src/RimMandrake/Utils/failure_counter_list.json", "src/RimMandrake/Utils/boundary_check.py",
        "src/RimMandrake/Utils/shared_lists.py", "src/RimMandrake/Utils/selftest_tests_earn_their_place.py",
        "src/RimMandrake/Utils/boundary_pages.d/2026-12-11-tests-earn-their-place.boundary.md.json",
        "src/RimMandrake/rimflow/bare_cuts_lint.py", "src/RimMandrake/Utils/selftest_call_deadline_lint.py",
        "src/RimMandrake/Utils/selftest_time_budget_lint.py", "src/RimMandrake/Utils/selftest_failure_counter_lint.py",
        "src/RimMandrake/Utils/selftest_boundary_check.py", "src/RimMandrake/Utils/publish_tree_checks.json"]
# each lint: its fixture selftest and its whole-tree run (the lint's own row)
ONE_RED = [("bare cuts", "src/RimMandrake/rimflow/selftest_no_bare_cuts.py", ["src/RimMandrake/rimflow/bare_cuts_lint.py"]),
           ("time budget", "src/RimMandrake/Utils/selftest_time_budget_lint.py",
            ["src/RimMandrake/Utils/time_budget_lint.py"]),
           ("call deadline", "src/RimMandrake/Utils/selftest_call_deadline_lint.py",
            ["src/RimMandrake/Utils/call_deadline_lint.py"]),
           ("failure counter", "src/RimMandrake/Utils/selftest_failure_counter_lint.py",
            ["src/RimMandrake/Utils/failure_counter_lint.py"]),
           ("boundary check", "src/RimMandrake/Utils/selftest_boundary_check.py",
            ["src/RimMandrake/Utils/boundary_check.py"])]
PAGE = "design/specs/2026-12-11-tests-earn-their-place/boundary.md"
# the plants go into a pipeline file each lint scans (a new file is outside the time budget lint's scope until it is
# registered as a pipeline file: its own rule)
PLANT = "src/RimMandrake/Utils/publish.py"
PLANTED = ('\n\ndef planted_style(s, fails):\n'
           '    note = s[:600]\n'                                       # bare cut
           '    subprocess.run(["git", "status"], timeout=37)\n'        # a time budget with no danger
           '    subprocess.run(["git", "log"])\n'                       # a call with no deadline
           '    if fails >= MAX_TRIES:\n'                               # an unclassed failure counter
           '        return note\n')
CLEAN = ('\n\ndef planted_style(s, fails):\n'
         '    note = s[:600]  # cut-ok: a display line\n'
         '    subprocess.run(["git", "status"], timeout=time_budget.CALL_S)\n'
         '    return note\n')


@contextlib.contextmanager
def fixture():
    """-> a git repo: a sparse shared clone of HEAD with the working tree's style door laid over it, committed."""
    room = tempfile.mkdtemp(prefix="tests-earn-")
    try:
        fx = os.path.join(room, "fx")
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", REPO, fx], check=True, timeout=600)
        git(fx, "sparse-checkout", "set", "--no-cone", *P.STYLE_TREE)
        git(fx, "checkout", "-q", "-B", "work", "HEAD")
        for rel in LAID + [PAGE]:
            src = os.path.join(REPO, rel)
            if os.path.isfile(src):
                os.makedirs(os.path.dirname(os.path.join(fx, rel)), exist_ok=True)
                shutil.copy(src, os.path.join(fx, rel))
        git(fx, "add", "-f", "--sparse", *[p for p in LAID + [PAGE] if os.path.isfile(os.path.join(fx, p))])
        git(fx, "commit", "-q", "--allow-empty", "-m", "base: the working tree's style door")
        yield fx
    finally:
        shutil.rmtree(room, ignore_errors=True)


def commit(fx, files):
    for rel, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(fx, rel)), exist_ok=True)
        with open(os.path.join(fx, rel), "w", encoding="utf-8") as f:
            f.write(text)
    git(fx, "add", "-f", "--sparse", *files)
    git(fx, "commit", "-q", "-m", "change")
    return git(fx, "rev-parse", "HEAD")


def gate(fx, rev, changed):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            return P.style_gate(fx, rev, changed, True), None, buf.getvalue()
        except P.Refuse as e:
            return None, e, buf.getvalue()


def t_style_lints_judge_the_changes_own_files():
    with fixture() as fx:
        base = open(os.path.join(fx, PLANT), encoding="utf-8").read()
        rev = commit(fx, {PLANT: base + PLANTED})
        got, err, out = gate(fx, rev, [PLANT])
        text = str(err)
        for lint in ("bare cuts", "time budget", "call deadline", "failure counter"):
            check(err is not None and ("REPAIR: %s: %s" % (lint, PLANT)) in text,
                  "style-lints-judge-the-changes-own-files: a planted %s in the changed file is a REPAIR line naming it"
                  % lint, text or out)
        check(err is not None and ":%d:" % (len(base.splitlines()) + 4) in text and ":%d " % (len(base.splitlines()) + 6) in text,
              "style-lints-judge-the-changes-own-files: the REPAIR lines name the planted lines", text)
        # the same faults in a file this change does not edit are not this change's
        rev2 = commit(fx, {"design/specs/2026-12-11-tests-earn-their-place/note.md": "a note\n"})
        got, err, out = gate(fx, rev2, ["design/specs/2026-12-11-tests-earn-their-place/note.md"])
        check(err is None and got is not None, "style-lints-judge-the-changes-own-files: a fault in an unchanged file is "
              "not read; a change to a page only is green", (err, out))
        rev3 = commit(fx, {PLANT: base + CLEAN})
        got, err, out = gate(fx, rev3, [PLANT])
        check(err is None and got and "src/RimMandrake/Utils/time_budget_lint.py" in got["judged"],
              "style-lints-judge-the-changes-own-files: a marked cut, a named budget and a bounded call stay green, and "
              "each lint read green is judged", (err, got, out))
        page = open(os.path.join(fx, PAGE), encoding="utf-8").read()
        rev4 = commit(fx, {PAGE: page.replace("## Promises\n", "## Promises\n\n- **a-promise-nobody-tested.** x.\n", 1)})
        got, err, out = gate(fx, rev4, [PAGE])
        check(err is not None and "REPAIR: boundary check: %s" % PAGE in str(err) and "a_promise_nobody_tested" in str(err),
              "style-lints-judge-the-changes-own-files: a promise added to a page with no test is refused", (err, out))
        git(fx, "reset", "-q", "--hard", rev3)
        tests = "src/RimMandrake/Utils/selftest_tests_earn_their_place.py"
        body = open(os.path.join(fx, tests), encoding="utf-8").read()
        cut = "".join(body.rsplit(" t_a_style_red_touches_no_mod_stage,", 1))     # the run of it in main()
        rev5 = commit(fx, {tests: cut}) if cut != body else None
        got, err, out = gate(fx, rev5, [tests]) if rev5 else (None, None, "the plant did not apply")
        check(err is not None and "a-style-red-touches-no-mod-stage" in str(err),
              "style-lints-judge-the-changes-own-files: an edit of a page's tests file alone reads that page", (err, out))
        import json as _json
        listed = _json.load(open(os.path.join(fx, "src/RimMandrake/Utils/failure_counter_list.json")))["counters"]
        gone = sorted({k.split("::", 1)[0] for k in listed if os.path.isfile(os.path.join(fx, k.split("::", 1)[0]))})[0]
        git(fx, "rm", "-q", "--sparse", gone)
        git(fx, "commit", "-q", "-m", "remove a listed file")
        got, err, out = gate(fx, git(fx, "rev-parse", "HEAD"), [gone])
        check(err is not None and "stale entry of failure_counter_list.json" in str(err) and gone in str(err),
              "style-lints-judge-the-changes-own-files: removing a file leaves its counter list entries stale: refused",
              (err, out))
        # a call the change bounds leaves its allowlist entry: slack of the change's own file is refused at the door
        allow_rel = "src/RimMandrake/Utils/call_deadline_allowlist.json"
        allow = _json.load(open(os.path.join(fx, allow_rel)))
        allow["calls"][PLANT + "::planted_style::run"] = 1
        git(fx, "reset", "-q", "--hard", rev3)
        commit(fx, {allow_rel: _json.dumps(allow, indent=1) + "\n",
                    PLANT: base + PLANTED.replace("    if fails >= MAX_TRIES:\n        return note\n", "    return note\n")})
        rev6 = commit(fx, {PLANT: base + CLEAN})
        got, err, out = gate(fx, rev6, [PLANT])
        check(err is not None and "allowlist slack %s::planted_style::run" % PLANT in str(err),
              "style-lints-judge-the-changes-own-files: a call the change bounds leaves allowlist slack: refused", (err, out))


def t_a_style_red_touches_no_mod_stage():
    with fixture() as fx:
        rev = commit(fx, {PLANT: open(os.path.join(fx, PLANT), encoding="utf-8").read() + PLANTED})
        before = git(fx, "status", "--porcelain", "--ignored")
        got, err, out = gate(fx, rev, [PLANT])
        check(err is not None and err.form_only and err.reds == [P.STYLE_DOOR],
              "a-style-red-touches-no-mod-stage: the refusal is a fault of form of this publish alone", err)
        check(git(fx, "status", "--porcelain", "--ignored") == before,
              "a-style-red-touches-no-mod-stage: the style door wrote nothing in the clone")
    src = open(os.path.join(HERE, "style_door.py"), encoding="utf-8").read()
    gate_src = __import__("inspect").getsource(P.style_gate)
    names = ("maturation", "report_cards", "judge_certificate", "test_table", "rimflow/cli", "ledger")
    check(not [n for n in names if ("import " + n) in src or n in gate_src],
          "a-style-red-touches-no-mod-stage: neither the style door nor the gate reads or writes a mod's stage, card, "
          "row or the ledger", [n for n in names if ("import " + n) in src or n in gate_src])


def t_style_lints_first_at_the_door():
    """door_checks calls the style gate before its selection, any wait, the budget and every check; a red stops it."""
    calls = []
    room = tempfile.mkdtemp(prefix="tests-earn-door-")
    try:
        os.makedirs(os.path.join(room, os.path.dirname(P.TREE_CHECKS)))
        with open(os.path.join(room, P.TREE_CHECKS), "w") as f:
            f.write('{"checks": [{"test": "marker.py", "fix": "x"}]}')
        with open(os.path.join(room, "marker.py"), "w") as f:
            f.write("open(__file__ + '.ran', 'w').write('1')\n")

        def style(top, rev, changed, clone):
            calls.append(("style", tuple(changed)))
            raise P.Refuse("style door: 1 fault(s) of form", reds=[P.STYLE_DOOR], form_only=True)

        def noted(name):
            def f(*a, **k):
                calls.append((name,))
                raise AssertionError("%s ran after a style red" % name)
            return f
        with patch.object(P, "style_gate", style), patch.object(P, "is_clone_top", lambda top: False), \
                patch.object(P, "_tree_selected", noted("selection")), patch.object(P, "door_budget", noted("budget")), \
                patch.object(P, "selected_pipeline", noted("pipeline")), patch.object(P, "_run_tree_checks", noted("run")):
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    P.door_checks(room, [PLANT, "infrastructure/state/ledger/events/BENCH.jsonl"])
                err = None
            except Exception as e:      # a Refuse, or the AssertionError of a step that ran after a style red
                err = e
        check(isinstance(err, P.Refuse) and err.form_only and calls == [("style", (PLANT,))]
              and not os.path.exists(os.path.join(room, "marker.py.ran")),
              "style-lints-first-at-the-door: the style gate runs first, on the change's paths less the ledger, and its "
              "red stops the door before any selection, budget or check", (err, calls))
    finally:
        shutil.rmtree(room, ignore_errors=True)


def t_style_lints_are_never_deferred():
    import inspect
    import progress_guard
    seen = {}
    real = progress_guard.run

    def spy(argv, *a, **k):
        seen.update(k)
        return real(argv, *a, **k)
    check("deadline" not in inspect.signature(P.style_gate).parameters,
          "style-lints-are-never-deferred: the style gate takes no deadline")
    with fixture() as fx:
        rev = commit(fx, {PLANT: open(os.path.join(fx, PLANT), encoding="utf-8").read() + CLEAN})
        with patch.object(progress_guard, "run", spy):
            got, err, out = gate(fx, rev, [PLANT])
        check(err is None and "cap_s" not in seen, "style-lints-are-never-deferred: the style door runs with no wall "
              "cap (only progress_guard's silence guard)", (seen, err))
        rev2 = commit(fx, {"src/RimMandrake/Utils/call_deadline_allowlist.json":
                           open(os.path.join(fx, "src/RimMandrake/Utils/call_deadline_allowlist.json")).read() + "\n"})
        got, err, out = gate(fx, rev2, ["src/RimMandrake/Utils/call_deadline_allowlist.json"])
        whole = got["whole"] if got else set()
        check(err is None and "src/RimMandrake/Utils/call_deadline_lint.py" in whole
              and "src/RimMandrake/Utils/call_deadline_lint.py" not in got["judged"],
              "style-lints-are-never-deferred: an edit of a lint's list owes its whole-tree row, not judged", (got, out))
    # the door marks an owed row as an edited check: never deferred, run even when red on main
    row = "src/RimMandrake/Utils/call_deadline_lint.py"
    ran = {}

    class Rec:
        def median_s(self, t, d=None):
            return 9999.0

        def typical_s(self):
            return 9999.0

    def fit(rest, rec, left_s, first=(), workers=1, by=None):
        return [], list(rest)       # nothing fits the budget
    TB = P._test_budget()
    with patch.dict(P._STYLE, judged=frozenset(), whole=frozenset([row])), \
            patch.object(P, "_committed", lambda *a: {"checks": [{"test": row}, {"test": "other.py"}]}), \
            patch.object(P, "_tree_selected", lambda *a, **k: [{"test": row}, {"test": "other.py"}]), \
            patch.object(TB, "fit", fit), patch.object(TB, "workers_now", lambda: (1, "test")), \
            patch.object(P, "_run_selected_tree", lambda *a, **k: ran.update(sel=k.get("selected"))), \
            patch.object(P, "_door_timing", lambda: type("D", (), {"note": staticmethod(lambda **k: None)})):
        with contextlib.redirect_stdout(io.StringIO()):
            P._budgeted_checks("/nonexistent", ["x.json"], (None, ""), [], {}, {
                "deadline": 0.0, "rec": Rec(), "red": {row}, "t0": 0.0}, committed=False)
    sel = ran.get("sel") or []
    check([c["test"] for c in sel] == [row] and sel[0].get(P.NEVER_DEFERRED),
          "style-lints-are-never-deferred: an owed lint row runs past the budget and red on main, never deferred; the "
          "other check is deferred", sel)
    with patch.dict(P._STYLE, judged=frozenset(), whole=frozenset([row])):
        check(P.lane_deadline({"deadline": 1.0}, [], ["x.json"]) is None,
              "style-lints-are-never-deferred: an owed lint row waits for its tree with no deadline")


def t_the_door_does_not_run_a_lint_row_twice():
    rows = [{"test": "src/RimMandrake/Utils/time_budget_lint.py"}, {"test": "src/RimMandrake/Utils/selftest_x.py"}]
    with patch.dict(P._STYLE, judged=frozenset(["src/RimMandrake/Utils/time_budget_lint.py"]), whole=frozenset()):
        with contextlib.redirect_stdout(io.StringIO()):
            kept = P.style_judged_out(list(rows))
    check([c["test"] for c in kept] == ["src/RimMandrake/Utils/selftest_x.py"],
          "the-door-does-not-run-a-lint-row-twice: a lint row read green on the change leaves the door's selection", kept)
    with patch.dict(P._STYLE, judged=frozenset(), whole=frozenset()):
        check(P.style_judged_out(list(rows)) == rows,
              "the-door-does-not-run-a-lint-row-twice: outside a door (a tip check, a nightly) every row stays")
    with fixture() as fx:
        rev = commit(fx, {"src/RimMandrake/Utils/time_budget_lint.py":
                          open(os.path.join(fx, "src/RimMandrake/Utils/time_budget_lint.py")).read() + "\n"})
        got, err, out = gate(fx, rev, ["src/RimMandrake/Utils/time_budget_lint.py"])
        check(err is None and "src/RimMandrake/Utils/time_budget_lint.py" not in got["judged"]
              and "src/RimMandrake/Utils/time_budget_lint.py" in got["whole"],
              "the-door-does-not-run-a-lint-row-twice: a change that edits a lint row's own file keeps that row", got)


def t_the_could_not_look_lint_reports_and_does_not_block():
    """Part 3: the could-not-look lint's row is nightly-only with --report; the door's and the tip check's selection
    never takes it (a change that edits it included, and an unknown change set); the nightly's list keeps it."""
    import json
    cfg = json.load(open(os.path.join(HERE, "publish_tree_checks.json"), encoding="utf-8"))
    rows = [c for c in cfg["checks"] if c["test"].endswith("could_not_look_lint.py")]
    check(len(rows) == 1 and str(rows[0].get("nightly_only") or "").strip() and "--report" in rows[0].get("args", ()),
          "the-could-not-look-lint-reports-and-does-not-block: its row is nightly-only, with --report, and names why", rows)
    lint = "src/RimMandrake/Utils/could_not_look_lint.py"
    for changed in ([lint], None, [P.TREE_CHECKS], ["src/RimMandrake/rimflow/maturation.py"]):
        got = [c["test"] for c in P.tree_selection(REPO, changed, cfg)]
        check(lint not in got, "the-could-not-look-lint-reports-and-does-not-block: the door's and the tip check's "
              "selection never takes it (changed=%s)" % (changed if changed is None else changed[0]), got[:5])
    check(any(c["test"] == lint and "--report" in (c.get("args") or ()) for c in P.nightly_door_list(REPO).values()),
          "the-could-not-look-lint-reports-and-does-not-block: the nightly runs it, as a report")
    src = open(os.path.join(HERE, "tip_check.py"), encoding="utf-8").read()
    check('if c["test"] in always and not c.get("nightly_only")' in src,
          "the-could-not-look-lint-reports-and-does-not-block: an alarm on it does not make the tip check run it")
    r = subprocess.run([sys.executable, os.path.join(HERE, "could_not_look_lint.py"), "--files",
                        os.path.join(HERE, "could_not_look_lint.py"), "--report", os.path.join(tempfile.mkdtemp(), "r.json")],
                       capture_output=True, text=True, timeout=600)
    check(r.returncode == 0 and "REPORT:" in r.stdout, "the-could-not-look-lint-reports-and-does-not-block: --report "
          "exits 0 and says where it wrote", r.stdout[-300:])


def _py(fx, rel, *args):
    r = subprocess.run([sys.executable, os.path.join(fx, rel)] + list(args), cwd=fx, capture_output=True, text=True,
                       timeout=600, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    return r.returncode, r.stdout + r.stderr


def t_one_fault_one_red():
    """one-fault-one-red: a style fault planted in the tree is a red of the lint's whole-tree run alone; each lint's
    selftest reads fixtures and planted faults and stays green."""
    with fixture() as fx:
        base = open(os.path.join(fx, PLANT), encoding="utf-8").read()
        page = open(os.path.join(fx, PAGE), encoding="utf-8").read()
        commit(fx, {PLANT: base + PLANTED,
                    PAGE: page.replace("## Promises\n", "## Promises\n\n- **a-promise-nobody-tested.** x.\n", 1)})
        line = len(base.splitlines())
        for lint, selftest, whole in ONE_RED:
            rc, out = _py(fx, selftest)
            check(rc == 0, "one-fault-one-red: the %s selftest stays green with a %s fault in the tree" % (lint, lint),
                  out)
            rc, out = _py(fx, *whole)
            if lint == "boundary check":
                # the sparse fixture lacks some pages' tests outside its tree (UNREADABLE, exit 3): the planted page is
                # named either way, and exit 0 never comes
                hit, red = "t_a_promise_nobody_tested" in out, rc in (1, 3)
            else:
                rel = PLANT.split("src/RimMandrake/", 1)[1] if lint == "bare cuts" else PLANT
                hit, red = any("%s:%d" % (rel, n) in out for n in range(line + 1, line + 8)), rc == 1
            check(red and hit, "one-fault-one-red: the %s lint's whole-tree run is red and names the planted fault"
                  % lint, (rc, [ln for ln in out.splitlines() if "planted" in ln or "nobody" in ln or PLANT in ln][:5]))


def main():
    for t in (t_one_fault_one_red, t_style_lints_first_at_the_door, t_style_lints_judge_the_changes_own_files, t_style_lints_are_never_deferred,
              t_a_style_red_touches_no_mod_stage, t_the_door_does_not_run_a_lint_row_twice,
              t_the_could_not_look_lint_reports_and_does_not_block):
        t()
    print("RESULT: %s" % ("FAIL %d" % len(BAD) if BAD else "PASS"))
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
