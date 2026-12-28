#!/usr/bin/env python3
"""Selftest of the test time budgets: one test per promise of design/specs/2026-12-04-test-time-budgets/boundary.md.

Fixtures only: a temporary RM root, local Git repos with a bare origin, fake checks that sleep or fail. No live state is
read. Run: python3 src/RimMandrake/Utils/selftest_test_budgets.py
"""
import contextlib
import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import types
import weakref
from unittest import mock

TMP = tempfile.mkdtemp(prefix="selftest_test_budgets_")
os.environ["PUBLISH_RM_ROOT"] = os.path.join(TMP, "rm")
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ.pop("PUBLISH_TIMING_LOG", None)
# a check slot held by the caller (the door sets it for each check it runs; rm-tip-check's unit sets it) passes every
# check_slot at once, so the slot tests would read no wait: this test holds no slot of its caller's
os.environ.pop("RM_PUBLISH_CHECK_SLOT_HELD", None)
os.makedirs(os.environ["PUBLISH_RM_ROOT"], exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import publish as P              # noqa: E402
import test_budget as TB         # noqa: E402
import tip_check as TC           # noqa: E402
import tip_eject as TE           # noqa: E402
import treecheck_slots as TS     # noqa: E402
import verified_pointer as VP    # noqa: E402
import run_selftests as RS       # noqa: E402

ROOT = os.environ["PUBLISH_RM_ROOT"]
FAILS = []
# the fit reads the machine's check line and load (workers_now): a test brings its own reading, never the live load
# (rimflow/test_process.refuse_live_read under the door). Each case that needs another count patches it.
_REAL_WORKERS_NOW = TB.workers_now
TB.workers_now = lambda *a, **k: (TB.WORKERS, "fixture: the door's pool")


def ok(cond, what):
    if not cond:
        FAILS.append(what)
        print("FAIL " + what)


def git(cwd, *a):
    r = subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr))
    return r.stdout.strip()


def write(path, text, mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


def fresh_root():
    shutil.rmtree(ROOT, ignore_errors=True)
    os.makedirs(ROOT)


def rec_of(rows):
    """rows: {test: (runs, catches, seconds)} -> a Record."""
    r = TB.Record()
    for t, (runs, catches, s) in rows.items():
        for i in range(runs):
            r.add_run(t, s, catches / runs if runs else 0)
    return r


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        out = fn(*a, **k)
    return out, buf.getvalue()


def make_guarding(root=ROOT, runner="/runner", age=0):
    at = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - age))
    VP._write_json(os.path.join(root, VP.POINTER_REL), {"sha": "a" * 40, "at": at})
    VP._write_json(os.path.join(root, VP.READING_REL), {"at": at})
    VP._write_json(os.path.join(root, VP.RUNNERS_REL), {runner: {"synced_at": at, "ok": True, "pointer": "a" * 40}})


def check_script(tree, name, body):
    write(os.path.join(tree, name), "import sys, time, os\n" + body + "\n")
    return {"test": name}


# ---- the fit and the record --------------------------------------------------------------------------------------

def t_door_fits_its_budget():
    rec = rec_of({"slow.py": (10, 0, 100.0), "cheap.py": (10, 0, 5.0), "catcher.py": (10, 3, 50.0),
                  "edited.py": (10, 0, 90.0)})
    # every check has a recorded red, so EVER RED OR CHEAP keeps it and this case reads the fit alone
    # (design/specs/2026-12-11-tests-earn-their-place/boundary.md, the-door-runs-the-same-rule)
    rec.reds |= set(rec.runs)
    kept, left = TB.fit(["slow.py", "cheap.py", "catcher.py", "new.py", "edited.py"], rec, 120, first=["edited.py"],
                        workers=1)
    ok(kept[0] == "edited.py", "a check the change edits goes first: %s" % kept)
    ranked = TB.order(["slow.py", "cheap.py", "catcher.py", "new.py"], rec)
    ok(ranked.index("new.py") < ranked.index("catcher.py") < ranked.index("slow.py"),
       "a check with no record gets a trial place above checks with long green records: %s" % ranked)
    ok("slow.py" in left, "a slow check with no catch is left out: %s / %s" % (kept, left))
    total = sum(rec.median_s(t, rec.typical_s()) for t in kept)
    ok(total <= 120, "the kept set fits the budget on one worker: %.1f s" % total)
    kept6, _ = TB.fit(["slow.py", "cheap.py", "catcher.py", "edited.py"], rec, 120, workers=6)
    ok(set(kept6) == {"slow.py", "cheap.py", "catcher.py", "edited.py"}, "six workers fit all four: %s" % kept6)
    ok(TB.fit(["b", "a"], TB.Record(), 1000)[0] == ["a", "b"], "the order is the same on every run (by name on ties)")
    # the door keeps only the fit, and writes the left-out checks to its record
    ran = {}
    budget = {"deadline": time.monotonic() + 120, "rec": rec, "red": set()}
    tree_rows = [{"test": t} for t in ("slow.py", "cheap.py")]
    pipe_rows = [{"test": t} for t in ("catcher.py", "edited.py")]
    import door_timing as DT
    drec = DT.begin(TMP)
    try:
        with mock.patch.object(P, "_committed", return_value={"checks": tree_rows}), \
                mock.patch.object(P, "_tree_selected", return_value=tree_rows), \
                mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: ran.update(tree=k["selected"])), \
                mock.patch.object(P, "run_selected_pipeline", side_effect=lambda t, sel, *a, **k: ran.update(pipe=sel)), \
                mock.patch.object(TB, "fit", side_effect=_fit1):
            _, out = quiet(P._budgeted_checks, TMP, ["edited.py"], (None, None), pipe_rows, {}, budget, committed=True)
    finally:
        DT._STACK.remove(drec)
    ran_names = {c["test"] for c in ran.get("tree", [])} | {c["test"] for c in ran.get("pipe", [])}
    ok("slow.py" not in ran_names and "edited.py" in ran_names, "the door runs the fit only: %s" % sorted(ran_names))
    ok("slow.py" in (drec.get("deferred") or []), "the door's record names the deferred check: %s" % drec.get("deferred"))
    ok("slow.py" in out and "DEFERRED" in out, "the door prints the left-out check: %r" % out[-300:])


def t_door_runs_a_class_guard_first():
    """door_runs_a_class_guard_first: a tree-check row with `door_first` (the danger it guards) runs at the door ahead
    of the score order, so a cheap class guard with a long green record is not deferred behind checks that score higher.
    Instance: the door of 14b3ec8ae8 deferred selftest_tests_read_no_live_settings (3 s) with 370 others; a live
    dispatcher_schedule.json read landed and rang the tip check (RIMMANDRAKE_FIX_TIP_CHECK_RED_4C81A81B)."""
    ran = {}
    rec = rec_of({"guard.py": (400, 0, 3.0), "hot.py": (5, 3, 2.0), "hot2.py": (5, 3, 2.0)})
    budget = {"deadline": time.monotonic() + 4.5, "rec": rec, "red": set()}
    rows = [{"test": "hot.py"}, {"test": "hot2.py"}, {"test": "guard.py", "door_first": "a guarded danger"}]
    with mock.patch.object(P, "_committed", return_value={"checks": rows}), \
            mock.patch.object(P, "_tree_selected", return_value=rows), \
            mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: ran.update(tree=k["selected"])), \
            mock.patch.object(P, "run_selected_pipeline", side_effect=lambda *a, **k: None), \
            mock.patch.object(TB, "fit", side_effect=_fit1):
        quiet(P._budgeted_checks, TMP, ["x"], (None, None), [], {}, budget, committed=True)
    names = [c["test"] for c in ran.get("tree", [])]
    ok("guard.py" in names, "a door_first class guard runs inside a tight budget: %s" % names)
    real = json.load(open(os.path.join(HERE, "publish_tree_checks.json"), encoding="utf-8"))
    lint = [c for c in real["checks"] if c["test"].endswith("/selftest_tests_read_no_live_settings.py")]
    ok(lint and str(lint[0].get("door_first", "")).strip(), "the live-settings lint row names its door_first danger")
    # a pipeline test row with `door_first` goes first too: the doors of 23dd9d8e45, b163cfdc1f and 36e09b0e89 deferred
    # boundary_check, selftest_no_bare_cuts and selftest_failure_counter_lint with 170 to 294 others, and three form reds
    # landed and held the last-verified marker (RIMMANDRAKE_FIX_THREE_FORM_REDS_HOLD_MARKER_FIXES_NOT_LIVE)
    ran = {}
    rec = rec_of({"pguard.py": (400, 0, 3.0), "hot.py": (5, 3, 2.0), "hot2.py": (5, 3, 2.0)})
    budget = {"deadline": time.monotonic() + 4.5, "rec": rec, "red": set()}
    prows = [{"test": "hot.py"}, {"test": "hot2.py"}, {"test": "pguard.py", "door_first": "a guarded danger"}]
    with mock.patch.object(P, "_committed", return_value={"checks": []}), \
            mock.patch.object(P, "_tree_selected", return_value=[]), \
            mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: None), \
            mock.patch.object(P, "run_selected_pipeline", side_effect=lambda t, sel, *a, **k: ran.update(pipe=sel)), \
            mock.patch.object(TB, "fit", side_effect=_fit1):
        quiet(P._budgeted_checks, TMP, ["x"], (None, None), prows, {}, budget, committed=True)
    pnames = [c["test"] for c in ran.get("pipe", [])]
    ok("pguard.py" in pnames, "a door_first pipeline test runs inside a tight budget: %s" % pnames)
    tdir = os.path.join(HERE, "pipeline_tests.d", "tests")
    doc = json.load(open(os.path.join(tdir, "Utils.boundary_check.py.json"), encoding="utf-8"))
    ok(str(doc.get("door_first", "")).strip(), "the form check row Utils.boundary_check.py.json names its door_first danger")
    # the bare cuts and failure counter lints are read on the change's own files by the style door, before any fit
    # (design/specs/2026-12-11-tests-earn-their-place/boundary.md); their selftests read fixtures alone (one fault, one red)
    import style_door
    rows = {r for lint in style_door.LINTS for r in lint.rows}
    ok({"src/RimMandrake/rimflow/bare_cuts_lint.py", "src/RimMandrake/Utils/failure_counter_lint.py"} <= rows,
       "the style door reads the bare cuts and failure counter lints first: %s" % sorted(rows))


def t_door_never_defers_a_cheap_class_guard():
    """door_never_defers_a_cheap_class_guard: a door_first guard whose median is CHEAP_S or less runs with no deadline
    when it does not fit, as an edited check does; a costlier guard keeps the fit. Instance: the door of 7f4bb05f72
    (2026-12-12) began with 0 s left (a 145 s landing reserve against the 120 s budget), deferred tests_name_their_part
    (median 0.5 s) with 41 others, and a whole-folder test row landed and rang the tip check
    (RIMMANDRAKE_FIX_TIP_CHECK_RED_C17EA340)."""
    ran = {}
    rec = rec_of({"guard.py": (400, 0, 1.0), "dear.py": (400, 0, TB.CHEAP_S * 4), "hot.py": (5, 3, 2.0)})
    rec.reds |= {"dear.py"}       # EVER RED OR CHEAP keeps the dear guard at the landing, so this case reads the fit
    budget = {"deadline": time.monotonic() - 1, "rec": rec, "red": set()}
    rows = [{"test": "hot.py"}, {"test": "guard.py", "door_first": "a guarded danger"},
            {"test": "dear.py", "door_first": "a dear guarded danger"}]
    with mock.patch.object(P, "_committed", return_value={"checks": rows}), \
            mock.patch.object(P, "_tree_selected", return_value=rows), \
            mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: ran.update(tree=k["selected"])), \
            mock.patch.object(P, "run_selected_pipeline", side_effect=lambda *a, **k: None), \
            mock.patch.object(TB, "fit", side_effect=_fit1):
        _, out = quiet(P._budgeted_checks, TMP, ["x"], (None, None), [], {}, budget, committed=True)
    got = {c["test"]: c for c in ran.get("tree", [])}
    ok("guard.py" in got and got["guard.py"].get(P.NEVER_DEFERRED),
       "a cheap door_first guard runs with no deadline when the budget is spent: %s" % sorted(got))
    ok("hot.py" not in got and "dear.py" not in got,
       "a plain check and a guard dearer than CHEAP_S keep the fit (deferred): %s" % sorted(got))
    ok("dear.py" in out and "DEFERRED" in out, "the door prints the deferred dear guard: %r" % out[-300:])
    real = json.load(open(os.path.join(HERE, "publish_tree_checks.json"), encoding="utf-8"))
    row = [c for c in real["checks"] if c["test"].endswith("/tests_name_their_part.py")]
    ok(row and str(row[0].get("door_first", "")).strip(), "the whole-unit guard row names its door_first danger")
    # the shipped row of the Conductor card limits, at a door with no time left: the door of a6375c3c63 (2026-12-22)
    # deferred it with 127 others, and a card over its limit landed and rang the tip check
    ran = {}
    row_path = os.path.join(HERE, "pipeline_tests.d", "tests", "rimflow.selftest_conductor_cards.py.json")
    cards = json.load(open(row_path, encoding="utf-8"))
    budget = {"deadline": time.monotonic() - 1, "rec": rec_of({cards["test"]: (400, 0, 1.0)}), "red": set()}
    with mock.patch.object(P, "_committed", return_value={"checks": []}), \
            mock.patch.object(P, "_tree_selected", return_value=[]), \
            mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: None), \
            mock.patch.object(P, "run_selected_pipeline", side_effect=lambda t, sel, *a, **k: ran.update(pipe=sel)), \
            mock.patch.object(TB, "fit", side_effect=_fit1):
        quiet(P._budgeted_checks, TMP, ["x"], (None, None), [cards], {}, budget, committed=True)
    ok([c["test"] for c in ran.get("pipe", []) if c.get(P.NEVER_DEFERRED)] == [cards["test"]],
       "the Conductor card limits run at a door whose budget is spent: %s" % ran)


_REAL_FIT = TB.fit


def _fit1(tests, rec, budget_s, first=(), workers=1, **k):
    return _REAL_FIT(tests, rec, budget_s, first, workers=1, **k)


def t_door_fits_the_shortest_first():
    """door_fits_the_shortest_first: after the edited checks and the door_first guards, the door fits the shortest median
    first, so more selected checks run inside its time (a simulation over 544 publishes with deferrals ran 26% of the
    deferred check-runs in the same check-seconds); the tip check keeps the score order."""
    rec = rec_of({"catcher.py": (10, 5, 15.0), "b.py": (50, 0, 5.0), "c.py": (50, 0, 5.0), "d.py": (50, 0, 5.0),
                  "edited.py": (10, 0, 8.0)})
    names = ["catcher.py", "b.py", "c.py", "d.py"]
    by_score, _ = TB.fit(names, rec, 20, workers=1)
    by_short, _ = TB.fit(names, rec, 20, workers=1, by=TB.SHORTEST)
    ok(by_score == ["catcher.py", "b.py"] and by_short == ["b.py", "c.py", "d.py"],
       "the shortest-first fit runs more checks in the same time: score %s, shortest %s" % (by_score, by_short))
    kept, _ = TB.fit(names + ["edited.py"], rec, 20, first=["edited.py"], workers=1, by=TB.SHORTEST)
    ok(kept[0] == "edited.py", "an edited check still goes first: %s" % kept)
    # the door asks for the shortest-first order; the tip check does not
    seen = []
    budget = {"deadline": time.monotonic() + 20, "rec": rec, "red": set()}
    rows = [{"test": t} for t in names]
    with mock.patch.object(P, "_committed", return_value={"checks": rows}), \
            mock.patch.object(P, "_tree_selected", return_value=rows), \
            mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: seen.append(
                [c["test"] for c in k["selected"]])), \
            mock.patch.object(P, "run_selected_pipeline", side_effect=lambda *a, **k: None), \
            mock.patch.object(TB, "fit", side_effect=_fit1):
        quiet(P._budgeted_checks, TMP, ["x"], (None, None), [], {}, budget, committed=True)
    ok(seen and sorted(seen[0]) == ["b.py", "c.py", "d.py"], "the door runs the shortest first: %s" % seen)
    fresh_root()
    _, clone = tip_fixture()
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    land(clone, "good again", "a green change")
    asked = []
    with mock.patch.object(TC.TB, "fit", side_effect=lambda todo, rec_, s, first=(), workers=1, **k:
                           asked.append(k.get("by", TB.SCORE)) or _REAL_FIT(todo, rec_, s, first, workers=workers)):
        run_tip(clone, [])
    ok(asked and all(b == TB.SCORE for b in asked), "the tip check keeps the score order: %s" % asked)


def t_door_runs_the_checks_near_the_change_first():
    """door_runs_the_checks_near_the_change_first: a selected check whose row names a changed file literally, or whose
    own file imports a changed module (one step), earns its place at the landing and goes before the shortest-first
    rest. Instances (RIMMANDRAKE_FIX_PUBLISH_DOOR_LETS_BREAKS_LAND_POINTER_STALLS_AN_HOUR): the door of 74df0a76d2
    selected 405 checks and ran 41, the shortest; it deferred selftest_any_provider_launch_kinds.py (its row names
    maturation_dispatch.py, 0.5 s) and selftest_one_live_run_per_mod.py (imports maturation_dispatch, 2.0 s), and both
    went red on main. The door of c7e479e279 sent selftest_range_maps.py (its row names scene_range.py, 8.6 s, never red)
    to the nightly; it went red on main."""
    tree = os.path.join(TMP, "near")
    shutil.rmtree(tree, ignore_errors=True)
    write(os.path.join(tree, "hub.py"), "X = 1\n")
    write(os.path.join(tree, "mid.py"), "import hub\n")
    write(os.path.join(tree, "t_direct.py"), "import os\nimport hub\n")
    write(os.path.join(tree, "t_late.py"), "def f():\n    import hub as H\n    return H\n")   # imported inside a function
    write(os.path.join(tree, "t_row.py"), "print('reads hub.py as data')\n")
    write(os.path.join(tree, "t_glob.py"), "print('census')\n")
    write(os.path.join(tree, "t_transitive.py"), "import mid\n")
    far = ["t_far_%02d.py" % i for i in range(12)]
    for t in far:
        write(os.path.join(tree, t), "import mid\n")
    rows = {"t_direct.py": ("pipeline check", {"test": "t_direct.py"}),
            "t_late.py": ("pipeline check", {"test": "t_late.py"}),
            "t_row.py": ("pipeline check", {"test": "t_row.py", "inputs": ["hub.py", "other.py"]}),
            "t_glob.py": ("tree check", {"test": "t_glob.py", "inputs": ["*.py"]}),
            "t_transitive.py": ("pipeline check", {"test": "t_transitive.py"})}
    near = TB.near_the_change(tree, rows, ["hub.py"])
    ok(set(near) == {"t_direct.py", "t_late.py", "t_row.py"}, "near: a literal row input and a one-step import, never a "
       "glob or a two-step import: %s" % near)
    ok(TB.near_the_change(tree, rows, ["t_direct.py"]) == {}, "a test the change edits is not near (it is edited)")
    ok(TB.near_the_change(tree, rows, []) == {}, "no change, nothing near")
    # the door: twelve far checks of 0.5 s (each red before) fill the budget shortest first; the near checks are not
    # red before and not cheap, so before this rule t_row went to the nightly and t_direct was deferred
    rec = rec_of(dict({t: (10, 0, 0.5) for t in far}, **{"t_direct.py": (10, 0, 2.0), "t_row.py": (10, 0, 8.6),
                                                         "t_transitive.py": (10, 0, 6.0)}))
    rec.reds |= set(far)
    tree_rows = []
    pipe_rows = ([{"test": t} for t in far] + [{"test": "t_transitive.py"}, {"test": "t_direct.py"},
                                               {"test": "t_row.py", "inputs": ["hub.py"]}])
    ran = {}
    budget = {"deadline": time.monotonic() + 11, "rec": rec, "red": set()}
    import door_timing as DT
    drec = DT.begin(TMP)
    try:
        with mock.patch.object(P, "_committed", return_value={"checks": tree_rows}), \
                mock.patch.object(P, "_tree_selected", return_value=tree_rows), \
                mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: None), \
                mock.patch.object(P, "run_selected_pipeline", side_effect=lambda t, sel, *a, **k: ran.update(pipe=sel)), \
                mock.patch.object(TB, "fit", side_effect=_fit1):
            _, out = quiet(P._budgeted_checks, tree, ["hub.py"], (None, None), pipe_rows, {}, budget, committed=True)
    finally:
        DT._STACK.remove(drec)
    names = [c["test"] for c in ran.get("pipe", [])]
    ok("t_direct.py" in names and "t_row.py" in names, "the checks near the change run at the door: %s" % names)
    ok("t_row.py" not in (drec.get("to_nightly") or []), "a near check is not left to the nightly: %s"
       % drec.get("to_nightly"))
    ok("t_transitive.py" not in names, "a check two imports away keeps today's place: %s" % names)
    ok(any(t in (drec.get("deferred") or []) for t in far), "far checks that no longer fit are deferred: %s"
       % drec.get("deferred"))
    ok(sorted(drec.get("near") or []) == ["t_direct.py", "t_row.py"] and "near the change go first" in out,
       "the door prints and records the near checks: %s / %r" % (drec.get("near"), out[:200]))
    # the order: edited and guards first, then near, then the rest; the tip check passes no near and keeps its order
    o = TB.order(["t_far_00.py", "t_direct.py", "e.py"], rec, first=["e.py"], by=TB.SHORTEST, near=["t_direct.py"])
    ok(o == ["e.py", "t_direct.py", "t_far_00.py"], "edited, then near, then shortest: %s" % o)
    ok(TB.order(["t_far_00.py", "t_direct.py"], rec, by=TB.SHORTEST) == ["t_far_00.py", "t_direct.py"],
       "with no near the shortest-first order is today's")


def t_door_skips_red_on_main():
    ran = {}
    rec = rec_of({"red.py": (5, 5, 1.0), "green.py": (5, 0, 1.0)})
    budget = {"deadline": time.monotonic() + 120, "rec": rec, "red": {"red.py"}}
    rows = [{"test": "red.py"}, {"test": "green.py"}]
    with mock.patch.object(P, "_committed", return_value={"checks": rows}), \
            mock.patch.object(P, "_tree_selected", return_value=rows), \
            mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: ran.update(tree=k["selected"])), \
            mock.patch.object(P, "run_selected_pipeline", side_effect=lambda *a, **k: None):
        _, out = quiet(P._budgeted_checks, TMP, ["x"], (None, None), [], {}, budget, committed=True)
    names = [c["test"] for c in ran.get("tree", [])]
    ok(names == ["green.py"], "a check red on main does not run at the door: %s" % names)
    ok("red on main" in out, "the door says which checks are red on main: %r" % out[-300:])


def t_door_never_waits_for_a_slot():
    fresh_root()
    # (a) every independent tree held: the wait ends at the deadline, not later
    kroot = os.path.join(TMP, "kept-a")
    os.makedirs(kroot, exist_ok=True)
    held = []
    import fcntl
    for i in range(P.text_n()):
        fd = os.open(os.path.join(kroot, P.text_lane_name(i) + ".lock"), os.O_CREAT | os.O_RDWR)
        fcntl.flock(fd, fcntl.LOCK_EX)
        held.append(fd)
    P._LANE_DEADLINE[0] = time.monotonic() + 0.5
    t0 = time.monotonic()
    raised = False
    try:
        with mock.patch.object(P, "kept_root", return_value=kroot):
            quiet(P._take_lane, TMP, kroot, P.TEXT_LANE)
    except P.NoTreeInBudget:
        raised = True
    finally:
        P._LANE_DEADLINE[0] = None
        for fd in held:
            os.close(fd)
    ok(raised and time.monotonic() - t0 < 10, "a held tree ends the wait at the budget (%.1f s)" % (time.monotonic() - t0))
    # (b) every check slot held: the check is deferred at the deadline, no refusal
    tree = os.path.join(TMP, "slots")
    os.makedirs(tree, exist_ok=True)
    c = check_script(tree, "c.py", "sys.exit(1)")
    with mock.patch.object(TS, "checks_n", return_value=1):
        gate = TS.Gate(os.path.join(ROOT, P.CHECK_GATE), n=1, held_env=None, noun="check slot", n_env=None)
        quiet(gate.take, "holder")
        um = set()
        t0 = time.monotonic()
        try:
            _, out = quiet(P._run_tree_checks, tree, {"checks": [c]}, unmeasured=um, deadline=time.monotonic() + 1.5)
            refused = False
        except P.Refuse:
            refused = True
        finally:
            gate.drop()
    ok(not refused and "c.py" in um, "a check slot held past the budget defers the check, no refusal (%s)" % um)
    ok(time.monotonic() - t0 < 15, "the slot wait ends near the budget (%.1f s)" % (time.monotonic() - t0))
    # (c) the budget never takes the wide slot: the door's lane rule
    src = open(os.path.join(HERE, "publish.py")).read()
    ok("takes_wide_slot(len(selected), bool(is_text)) and budget is None" in src,
       "door_checks takes the wide slot only with no budget")


def t_door_cuts_a_check_at_the_budget():
    fresh_root()
    tree = os.path.join(TMP, "cut")
    os.makedirs(tree, exist_ok=True)
    c = check_script(tree, "sleeper.py", "time.sleep(60)")
    um = set()
    t0 = time.monotonic()
    try:
        _, out = quiet(P._run_tree_checks, tree, {"checks": [c]}, unmeasured=um, deadline=time.monotonic() + 2)
        refused = False
    except P.Refuse:
        refused = True
    took = time.monotonic() - t0
    ok(not refused and "sleeper.py" in um, "a check running at the budget's end reads UNMEASURED, not refused")
    ok(took < 30, "the check is ended near the budget, not at its own cap (%.1f s)" % took)


def t_door_never_defers_an_edited_check():
    """door_never_defers_an_edited_check: a selected check whose own file the change edits runs at the door whatever
    the budget, side by side with the fit, and is neither deferred nor cut. Instance: the door of 00d8599edd edited
    selftest_control_settings.py (84 s) and selftest_settings_legacy_readers.py (126 s), deferred both, and both went
    red on main (RIMMANDRAKE_RESCUE_STUCK_VERIFIED_POINTER_BEFORE_PIPELINE_FLAILS)."""
    ran = {}
    rec = rec_of({"edited_long.py": (10, 0, 100.0), "other.py": (10, 0, 100.0), "cheap.py": (10, 0, 1.0)})
    # every check has a recorded red, so EVER RED OR CHEAP keeps it and this case reads the fit alone
    # (design/specs/2026-12-11-tests-earn-their-place/boundary.md, the-door-runs-the-same-rule)
    rec.reds |= set(rec.runs)
    budget = {"deadline": time.monotonic() + 10, "rec": rec, "red": set()}
    tree_rows = [{"test": "other.py"}, {"test": "cheap.py"}]
    pipe_rows = [{"test": "edited_long.py"}]
    import door_timing as DT
    drec = DT.begin(TMP)
    try:
        with mock.patch.object(P, "_committed", return_value={"checks": tree_rows}), \
                mock.patch.object(P, "_tree_selected", return_value=tree_rows), \
                mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: ran.update(tree=k["selected"])), \
                mock.patch.object(P, "run_selected_pipeline", side_effect=lambda t, sel, *a, **k: ran.update(pipe=sel)), \
                mock.patch.object(TB, "fit", side_effect=_fit1):
            _, out = quiet(P._budgeted_checks, TMP, ["edited_long.py"], (None, None), pipe_rows, {}, budget,
                           committed=True)
    finally:
        DT._STACK.remove(drec)
    pipe = {c["test"]: c for c in ran.get("pipe", [])}
    tree_ran = {c["test"]: c for c in ran.get("tree", [])}
    ok("cheap.py" in tree_ran and not tree_ran["cheap.py"].get(P.NEVER_DEFERRED), "an unedited check that fits keeps "
       "the deadline: %s" % ran.get("tree"))
    ok("edited_long.py" in pipe and pipe["edited_long.py"].get(P.NEVER_DEFERRED),
       "an edited check that does not fit still runs, marked never deferred: %s" % ran.get("pipe"))
    ok("edited_long.py" not in (drec.get("deferred") or []), "the edited check is not deferred: %s" % drec.get("deferred"))
    # STAYS: a check the change does not edit is still deferred when it does not fit
    ok("other.py" in (drec.get("deferred") or []), "an unedited check that does not fit is deferred: %s"
       % drec.get("deferred"))
    ok(not any(c.get(P.NEVER_DEFERRED) for c in ran.get("tree", [])), "the fitted checks keep the budget: %s"
       % ran.get("tree"))
    # an edited check that fits the plan is marked too: the a1a53b031d2e door kept selftest_test_budgets.py in its fit
    # and deferred it at run time ("the budget ended") behind a check-slot wait
    ran.clear()
    budget = {"deadline": time.monotonic() + 1000, "rec": rec, "red": set()}
    drec = DT.begin(TMP)
    try:
        with mock.patch.object(P, "_committed", return_value={"checks": tree_rows}), \
                mock.patch.object(P, "_tree_selected", return_value=tree_rows), \
                mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: ran.update(tree=k["selected"])), \
                mock.patch.object(P, "run_selected_pipeline", side_effect=lambda t, sel, *a, **k: ran.update(pipe=sel)), \
                mock.patch.object(TB, "fit", side_effect=_fit1):
            quiet(P._budgeted_checks, TMP, ["edited_long.py"], (None, None), pipe_rows, {}, budget, committed=True)
    finally:
        DT._STACK.remove(drec)
    pipe = {c["test"]: c for c in ran.get("pipe", [])}
    ok(pipe.get("edited_long.py", {}).get(P.NEVER_DEFERRED), "an edited check that fits the plan is marked never "
       "deferred too: %s" % ran.get("pipe"))
    # the tree: a door that selects an edited check waits for its tree with no deadline; any other keeps the budget
    budget = {"deadline": 123.0}
    ok(P.lane_deadline(budget, [{"test": "edited_long.py"}], ["edited_long.py", "x.txt"]) is None,
       "an edited selected check waits for its tree with no deadline")
    ok(P.lane_deadline(budget, [{"test": "other.py"}], ["x.txt"]) == 123.0,
       "a door with no edited check keeps the budget's deadline for its tree")
    # the check runner: a never-deferred row starts and finishes past the deadline; a budgeted one is deferred
    fresh_root()
    tree = os.path.join(TMP, "never_deferred")
    os.makedirs(tree, exist_ok=True)
    late = dict(check_script(tree, "late.py", "time.sleep(1)"), **{P.NEVER_DEFERRED: "edited by the change"})
    plain = check_script(tree, "plain.py", "time.sleep(1)")
    um = set()
    quiet(P._run_tree_checks, tree, {"checks": [late, plain]}, unmeasured=um, deadline=time.monotonic() - 1)
    ok("late.py" not in um and "plain.py" in um, "past the deadline the never-deferred check runs and the other is "
       "deferred: unmeasured %s" % sorted(um))


def t_a_red_at_the_door_still_refuses():
    fresh_root()
    tree = os.path.join(TMP, "red")
    os.makedirs(tree, exist_ok=True)
    c = check_script(tree, "red.py", "print('FAIL planted'); sys.exit(1)")
    try:
        quiet(P._run_tree_checks, tree, {"checks": [c]}, deadline=time.monotonic() + 60)
        refused = False
    except P.Refuse:
        refused = True
    ok(refused, "a red check inside the budget still refuses")


def t_door_keeps_its_budget_when_the_pointer_is_stale():
    fresh_root()
    ok(not VP.guarding(ROOT)[0], "no pointer: no guard")
    make_guarding(age=0)
    stale = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - TB.POINTER_FRESH_S - 100))
    VP._write_json(os.path.join(ROOT, VP.READING_REL), {"at": stale})
    ok(not VP.guarding(ROOT)[0], "a stale tip reading (the runner fresh): no guard")
    make_guarding(age=0)
    VP._write_json(os.path.join(ROOT, VP.RUNNERS_REL), {"/runner": {"synced_at": stale, "ok": True, "pointer": "a" * 40}})
    ok(not VP.guarding(ROOT)[0], "a stale runner sync (the reading fresh): no guard")
    make_guarding(age=0)
    ok(VP.guarding(ROOT)[0], "a fresh pointer, reading and runner: the pointer guards (%s)" % (VP.guarding(ROOT),))
    VP._write_json(os.path.join(ROOT, VP.RUNNERS_REL), {})
    ok(not VP.guarding(ROOT)[0], "no runner clone synced: no guard")
    make_guarding(age=0)
    ok(TB.budget_on(ROOT)[0], "the setting absent and the pointer guarding: the budget is on")
    with mock.patch.object(P, "RM_ROOT", ROOT), mock.patch.object(P, "refresh_reds", return_value={}):
        b, _ = quiet(P.door_budget, TMP)
    ok(b is not None and b["deadline"] - time.monotonic() <= TB.DOOR_BUDGET_S, "door_budget gives the deadline")
    # the owner, 2026-12-06: "Less tests within time > too many tests." A stale pointer keeps the budget; it is said
    for stale in ("no pointer", "stale reading", "stale runner"):
        fresh_root()
        if stale != "no pointer":
            make_guarding(age=0)
            old = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - TB.POINTER_FRESH_S - 100))
            rel = VP.READING_REL if stale == "stale reading" else VP.RUNNERS_REL
            VP._write_json(os.path.join(ROOT, rel), {"at": old} if stale == "stale reading" else
                           {"/runner": {"synced_at": old, "ok": True, "pointer": "a" * 40}})
        with mock.patch.object(P, "RM_ROOT", ROOT), mock.patch.object(P, "refresh_reds", return_value={}):
            b, out = quiet(P.door_budget, TMP)
        ok(b is not None and b["deadline"] - time.monotonic() <= TB.DOOR_BUDGET_S and "does not guard" in out,
           "%s: the door keeps its budget and says the pointer does not guard: %r" % (stale, out))


def t_door_counts_from_the_publish_start():
    """door_counts_from_the_publish_start: the deadline is the publish's start + DOOR_BUDGET_S - the landing's tail."""
    fresh_root()
    import door_timing as DT
    drec = DT.begin(TMP)
    drec["_t0"] = time.monotonic() - 50          # the publish started 50 s ago (commit, fetch, selection)
    try:
        with mock.patch.object(P, "RM_ROOT", ROOT), mock.patch.object(P, "refresh_reds", return_value={}), \
                mock.patch.object(TB, "record", return_value=TB.Record()):
            b, out = quiet(P.door_budget, TMP)
    finally:
        DT._STACK.remove(drec)
    want = drec["_t0"] + TB.DOOR_BUDGET_S - TB.DOOR_TAIL_S
    ok(b is not None and abs(b["deadline"] - want) < 1.0,
       "the deadline counts from the publish's start, less the landing's reserve: %s vs %s (%r)"
       % (b and round(b["deadline"] - drec["_t0"], 1), round(want - drec["_t0"], 1), out))
    # the reserve is the measured tail: the 90th percentile of total_s - checks_end_s of landed publishes
    log = os.path.join(TMP, "door_tail.jsonl")
    with open(log, "w") as f:
        for i in range(10):
            f.write(json.dumps({"checks": [], "result": "PUBLISHED x", "checks_end_s": 50.0, "total_s": 50.0 + 10 + i})
                    + "\n")
        f.write(json.dumps({"checks": [], "result": "REFUSED: red", "checks_end_s": 1.0, "total_s": 900.0}) + "\n")
    rec = TB.record(door_log=log, root=ROOT)
    ok(rec.tail_s() == 18.0, "the landing reserve is the 90th percentile of the landed tails: %s" % rec.tail_s())
    with open(log, "w") as f:
        for _ in range(10):
            f.write(json.dumps({"checks": [], "result": "PUBLISHED old", "checks_end_s": 1.0, "total_s": 901.0}) + "\n")
        for _ in range(TB.TAIL_SAMPLE):
            f.write(json.dumps({"checks": [], "result": "PUBLISHED new", "checks_end_s": 10.0, "total_s": 25.0}) + "\n")
    ok(TB.record(door_log=log, root=ROOT).tail_s() == 15.0,
       "the landing reserve uses only the last TAIL_SAMPLE landed publishes")
    ok(TB.Record().tail_s() == TB.DOOR_TAIL_S, "with no record, the reserve is DOOR_TAIL_S")
    src = open(os.path.join(HERE, "publish.py")).read()
    ok("checks_end_s=" in src, "the publish records where its checks ended, so the tail is measured")


def t_fit_uses_the_checks_free_now():
    """door_fits_its_budget: the fit places checks on the number the machine's check line lets run now."""
    W = _REAL_WORKERS_NOW
    ok(W(cap_fn=lambda: (1, "at the alarm line"), n_fn=lambda: 7)[0] == 1, "a load cap of 1: one worker")
    ok(W(cap_fn=lambda: (3, "idle 66%"), n_fn=lambda: 7)[0] == 3, "a load cap of 3: three workers")
    ok(W(cap_fn=lambda: (False, "under"), n_fn=lambda: 7)[0] == TB.WORKERS, "under the line: the pool")
    ok(W(cap_fn=lambda: (False, "under"), n_fn=lambda: 2)[0] == 2, "the count bound under the pool")
    ok(W(cap_fn=lambda: (None, "blind"), n_fn=lambda: 7)[0] == TB.WORKERS, "a blind load: the count bound")

    def boom():
        raise OSError("no /proc")
    ok(W(cap_fn=boom, n_fn=lambda: 7)[0] == 1, "an unreadable load: one at a time")
    rec = rec_of({"a.py": (5, 0, 50.0), "b.py": (5, 0, 50.0), "c.py": (5, 0, 50.0), "d.py": (5, 0, 50.0)})
    rec.reds |= set(rec.runs)       # each has a red: EVER RED OR CHEAP keeps it, so the case reads the fit alone
    rows = [{"test": t} for t in ("a.py", "b.py", "c.py", "d.py")]
    ran = {}
    budget = {"deadline": time.monotonic() + 110, "rec": rec, "red": set()}
    with mock.patch.object(P, "_committed", return_value={"checks": rows}), \
            mock.patch.object(P, "_tree_selected", return_value=rows), \
            mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: ran.update(tree=k["selected"])), \
            mock.patch.object(P, "run_selected_pipeline", side_effect=lambda *a, **k: None), \
            mock.patch.object(TB, "workers_now", return_value=(1, "at the alarm line")):
        _, out = quiet(P._budgeted_checks, TMP, ["x"], (None, None), [], {}, budget, committed=True)
    names = [c["test"] for c in ran.get("tree", [])]
    ok(len(names) == 2, "one check at a time: 2 checks of 50 s fit 110 s, not 4: %s" % names)


def t_a_budgeted_check_starts_only_if_it_can_finish():
    fresh_root()
    tree = os.path.join(TMP, "cannot_finish")
    os.makedirs(tree, exist_ok=True)
    mark = os.path.join(tree, "started")
    c = check_script(tree, "long.py", "open(%r, 'w').close(); time.sleep(30)" % mark)
    short = check_script(tree, "short.py", "print('ok')")
    um = set()
    t0 = time.monotonic()
    try:
        _, out = quiet(P._run_tree_checks, tree, {"checks": [c, short]}, unmeasured=um,
                       deadline=time.monotonic() + 8, estimate=lambda t: 60.0 if t == "long.py" else 0.1)
        refused = False
    except P.Refuse:
        refused = True
    ok(not refused and "long.py" in um and not os.path.exists(mark),
       "a check whose record does not fit the time left is deferred, not started: um=%s started=%s"
       % (um, os.path.exists(mark)))
    ok("short.py" not in um, "a check that fits still runs: %s" % um)
    ok(time.monotonic() - t0 < 8, "nothing waits for the deadline (%.1f s)" % (time.monotonic() - t0))
    # after taking a check slot, a check whose estimate no longer fits the time left is deferred without starting
    mark2 = os.path.join(tree, "started_after_slot")
    after = check_script(tree, "after_slot.py", "open(%r, 'w').close()" % mark2)
    real_mono, offset, entered = time.monotonic, [0.0], []

    @contextlib.contextmanager
    def slow_slot(gate_dir, name, say_once=None, deadline=None, recovery=False):
        entered.append(name)
        offset[0] += 10.0
        yield

    um2 = set()
    with mock.patch.object(time, "monotonic", side_effect=lambda: real_mono() + offset[0]), \
            mock.patch.object(TS, "check_slot", side_effect=slow_slot):
        quiet(P._run_tree_checks, tree, {"checks": [after]}, unmeasured=um2,
              deadline=real_mono() + 20.0, estimate=lambda t: 15.0)
    ok(entered == ["after_slot.py"] and "after_slot.py" in um2 and not os.path.exists(mark2),
       "a check that no longer fits after taking a check slot is deferred, not started: entered=%s um=%s started=%s"
       % (entered, um2, os.path.exists(mark2)))
    # the door passes an estimate that gives an unrecorded check the median of all recorded checks
    rec = rec_of({"known.py": (5, 0, 12.0), "other.py": (5, 0, 28.0)})
    seen_est = {}
    rows = [{"test": "known.py"}, {"test": "unknown.py"}]
    budget = {"deadline": time.monotonic() + 120, "rec": rec, "red": set()}
    with mock.patch.object(P, "_committed", return_value={"checks": rows}), \
            mock.patch.object(P, "_tree_selected", return_value=rows), \
            mock.patch.object(P, "_run_selected_tree", side_effect=lambda *a, **k: seen_est.update(fn=k.get("estimate"))), \
            mock.patch.object(P, "run_selected_pipeline", side_effect=lambda *a, **k: None):
        quiet(P._budgeted_checks, TMP, ["x"], (None, None), [], {}, budget, committed=True)
    est_fn = seen_est.get("fn")
    ok(callable(est_fn) and est_fn("known.py") == 12.0 and est_fn("unknown.py") == rec.typical_s(),
       "the door's estimate uses recorded median and typical_s for unrecorded checks: %r" % (est_fn,))


def t_guard_requires_current_runner_and_successful_reading():
    fresh_root()
    make_guarding()
    VP.write("b" * 40, ROOT)
    ok(not VP.guarding(ROOT)[0], "a runner synced to the previous pointer cannot guard the current pointer")
    make_guarding()
    VP._write_json(os.path.join(ROOT, VP.READING_REL),
                   {"at": VP._now_iso(), "could_not_look": "git fetch: offline"})
    ok(not VP.guarding(ROOT)[0], "a failed tip reading cannot guard the pointer")


def t_one_setting_restores_today():
    fresh_root()
    make_guarding()
    ok(TB.budget_on(ROOT)[0], "on before the setting")
    TB.write_setting(False, "selftest", ROOT)
    ok(not TB.setting(ROOT)[0] and not TB.budget_on(ROOT)[0], "the setting off turns the budget off")
    with mock.patch.object(P, "RM_ROOT", ROOT):
        b, _ = quiet(P.door_budget, TMP)
    ok(b is None, "the setting off gives the door's full checks")
    args = types.SimpleNamespace(remainder=False)
    with mock.patch.dict(os.environ, {"PUBLISH_RM_ROOT": ROOT}):
        plan, _ = quiet(RS.nightly_plan, RS.REPO_ROOT, args)
    ok(plan is None, "the setting off gives today's nightly")
    write(os.path.join(ROOT, TB.SETTING_REL), "{not json")
    ok(not TB.setting(ROOT)[0], "an unreadable setting reads as off")
    TB.write_setting(True, "selftest", ROOT)
    ok(TB.budget_on(ROOT)[0], "on again")


# ---- the tip check on a Git fixture ------------------------------------------------------------------------------

CHECK_BODY = "v = open('a.txt').read().strip()\nprint('FAIL a is bad' if v == 'bad' else 'ok')\nsys.exit(1 if v == 'bad' else 0)"


def tip_fixture():
    """-> (origin, clone): a bare origin and a clone; the clone's tree has a.txt and a whole-tree check that reads it."""
    base = tempfile.mkdtemp(dir=TMP, prefix="tip_")
    origin, clone = os.path.join(base, "origin.git"), os.path.join(base, "clone")
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True)
    subprocess.run(["git", "clone", "-q", origin, clone], check=True, capture_output=True)
    git(clone, "config", "user.email", "t@t"), git(clone, "config", "user.name", "t")
    git(clone, "checkout", "-q", "-b", "main")
    write(os.path.join(clone, "a.txt"), "good\n")
    write(os.path.join(clone, "check_a.py"), "import sys\n" + CHECK_BODY + "\n")
    write(os.path.join(clone, P.TREE_CHECKS), json.dumps({"checks": [{"test": "check_a.py", "inputs": ["a.txt"]}]}))
    git(clone, "add", "-A"), git(clone, "commit", "-qm", "one"), git(clone, "push", "-q", "origin", "main")
    return origin, clone


def land(clone, text, msg):
    write(os.path.join(clone, "a.txt"), text + "\n")
    git(clone, "commit", "-qam", msg)
    git(clone, "push", "-q", "origin", "main")
    return git(clone, "rev-parse", "HEAD")


HOLD = {"setting": lambda root: (False, "selftest: the hold, as before the ejection")}


def run_tip(clone, alarms, tickets=None, refresh=None, **kwargs):
    """tickets: a list that takes (test, text) for each fix ticket the tip check files for a red already red on main.
    The ejection is off (the hold) unless the case passes its own eject_hooks."""
    tickets = [] if tickets is None else tickets
    kwargs.setdefault("eject_hooks", HOLD)
    with mock.patch.object(P, "full_head_tree", side_effect=lambda top, rev, **k: _checkout(top, rev)), \
            mock.patch.object(P, "RM_ROOT", ROOT), mock.patch.object(P, "refresh_reds", return_value=refresh or {}):
        reading, out = quiet(TC.check, clone, root=ROOT, alarm_fn=lambda top, t, why, rev, **k: alarms.append((t, why, rev)),
                             ticket_fn=lambda top, t, text, say=print, **k: tickets.append((t, text)) or True, **kwargs)
    return reading, out


@contextlib.contextmanager
def _checkout(top, rev):
    d = tempfile.mkdtemp(dir=TMP, prefix="tree_")
    git(top, "worktree", "add", "-q", "--detach", d, rev)
    try:
        yield d
    finally:
        git(top, "worktree", "remove", "--force", d)


def t_tip_check_starts_the_pointer():
    fresh_root()
    origin, clone = tip_fixture()
    tip = land(clone, "bad", "a standing red before the pointer")
    alarms = []
    reading, out = run_tip(clone, alarms)
    ok(VP.sha(ROOT) == tip, "the first pass sets the pointer to its tip: %s %s" % (VP.sha(ROOT), out[-400:]))
    ok("check_a.py" in TB.tip_reds(ROOT) and not alarms, "a red of the first pass is red on main, no alarm")


def t_tip_check_waits_for_code():
    """Records alone run no check and leave the pointer; the next code commit reads the whole range from the pointer."""
    fresh_root()
    origin, clone = tip_fixture()
    alarms = []
    run_tip(clone, alarms)
    pointer = VP.sha(ROOT)
    os.makedirs(os.path.join(clone, "infrastructure/state/ledger"))
    write(os.path.join(clone, "infrastructure/state/ledger/BENCH.jsonl"), "{}\n")
    git(clone, "add", "-A"), git(clone, "commit", "-qm", "ledger line"), git(clone, "push", "-q", "origin", "main")
    with mock.patch.object(P, "_tree_selected", side_effect=AssertionError("a check was selected")):
        reading, out = run_tip(clone, alarms)
    ok(reading.get("waits_for_code") and not reading["ran"] and not reading["could_not_look"]
       and VP.sha(ROOT) == pointer, "a record-only range runs nothing and leaves the pointer: %s" % out[-300:])
    ok(VP._read_json(os.path.join(ROOT, VP.READING_REL))[0].get("at") == reading["at"],
       "the skipped pass still writes its reading, so the pointer keeps its guard")
    tip = land(clone, "good again", "code after the record")
    reading, out = run_tip(clone, alarms)
    ok("check_a.py" in reading["green"] and VP.sha(ROOT) == tip,
       "the next code commit reads the range and moves the pointer: %s" % out[-300:])


def t_tip_check_red_on_main_files_its_fix_ticket():
    """A red already red on main holds no pointer and raises no alarm, but it files the one fix ticket, once, with the
    failing output (selftest_start_check was red on main from 2026-12-08 03:37Z and nobody saw it)."""
    fresh_root()
    origin, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    land(clone, "bad", "a change that breaks the check; the door refresh already read the red")
    alarms, tickets = [], []
    reading, out = run_tip(clone, alarms, tickets, refresh={"check_a.py": "red"})
    ok(reading["red_on_main"] == ["check_a.py"] and not alarms, "a known red raises no alarm: %s %s" % (alarms, out[-300:]))
    ok([t for t, _ in tickets] == ["check_a.py"], "a known red files its fix ticket: %s" % tickets)
    ok(tickets and "FAIL" in tickets[0][1], "the ticket carries the failing output: %s" % tickets)
    ok(json.load(open(os.path.join(ROOT, "tip-check", "state.json")))["alarmed"].get("check_a.py") == TC.fix_item("check_a.py"),
       "the ticket is kept in the state, so the check runs every pass until green")
    run_tip(clone, alarms, tickets, refresh={"check_a.py": "red"})
    ok(len(tickets) == 1, "the same red files no second ticket: %s" % tickets)
    # a red of the first pass (no pointer yet) is red on main and files its ticket too
    fresh_root()
    origin, clone = tip_fixture()
    land(clone, "bad", "a standing red before the pointer")
    tickets = []
    run_tip(clone, [], tickets)
    ok([t for t, _ in tickets] == ["check_a.py"], "a red of the first pass files its fix ticket: %s" % tickets)
    # STAYS GREEN: a green check files no ticket
    fresh_root()
    origin, clone = tip_fixture()
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    land(clone, "good again", "a green change")
    tickets = []
    run_tip(clone, [], tickets)
    ok(not tickets, "a green check files no ticket: %s" % tickets)


def t_tip_check_alarm_carries_a_reason_without_fail_lines():
    """A red check that prints no FAIL line (a guard that says REFUSED, a crash) still gives its alarm and its fix
    ticket the reason it printed. From 2026-12-04 to 2026-12-11, 8 rings on 6 tip-check items said only "no FAIL line"
    (tests_name_their_part.py printed REFUSED lines), so each reader ran the check again to learn why."""
    ok(TC.red_text("FAIL a is bad\nok b\n") == "FAIL a is bad", "FAIL lines are the reason, as before: %r"
       % TC.red_text("FAIL a is bad\n"))
    why = TC.red_text("tests name their part: 510 read\nREFUSED  x.json T_A inputs: 'src/*' names a whole tree\n\n")
    ok(why.startswith("REFUSED  x.json T_A"), "a REFUSED line is the reason, read as a red line: %r" % why)
    why = TC.red_text("checked 4 files\nTraceback (most recent call last):\nValueError: x\n")
    ok(why.startswith("no FAIL line") and "ValueError: x" in why, "a crash with no red line ends the reason: %r" % why)
    ok(TC.red_text("") == "no FAIL line; no output", "an empty output says so: %r" % TC.red_text(""))
    fresh_root()
    origin, clone = tip_fixture()
    write(os.path.join(clone, "check_a.py"), "import sys\nv = open('a.txt').read().strip()\nprint('read 1 file')\n"
          "print('REFUSED  a.txt names a whole unit' if v == 'bad' else 'ok')\nsys.exit(1 if v == 'bad' else 0)\n")
    git(clone, "commit", "-qam", "a guard that refuses"), git(clone, "push", "-q", "origin", "main")
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    land(clone, "bad", "a change that the guard refuses")
    alarms, tickets = [], []
    reading, out = run_tip(clone, alarms, tickets, refresh={"check_a.py": "red"})
    ok(tickets and "REFUSED  a.txt names a whole unit" in tickets[0][1],
       "the fix ticket carries the REFUSED line: %s %s" % (tickets, out[-300:]))


def t_tip_check_moves_the_pointer_on_green():
    fresh_root()
    origin, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    tip = land(clone, "good again", "a green change")
    alarms = []
    reading, out = run_tip(clone, alarms)
    ok(reading["moved"] and VP.sha(ROOT) == tip, "a green pass moves the pointer: %s" % out[-400:])
    ok(reading["ran"] == ["check_a.py"], "the range's check ran: %s" % reading["ran"])
    with open(os.path.join(ROOT, TB.TIP_RECORD_REL)) as f:
        ok(any("check_a.py" in ln for ln in f), "the run is in the tip check's record")
    # If the first check is estimated to be too long, it still runs alone.
    fresh_root()
    VP.write(first, ROOT)
    with mock.patch.object(TC.TB, "fit", side_effect=lambda todo, rec, s, first=(), workers=1: ([], list(todo))):
        r1, _ = run_tip(clone, alarms)
    ok(r1["moved"] and r1["ran"] == ["check_a.py"], "nothing fits: one check still runs alone: %s" % r1["ran"])


BLIND_BODY = ("v = open('a.txt').read().strip()\n"
              "if v == 'blind':\n"
              "    print('ok   a wrong answer stays a FAIL')\n"
              "    print('COULD NOT LOOK the probe: no SDK - %s')\n"
              "    sys.exit(%d)\n")


def t_a_check_that_could_not_look_is_unmeasured_at_the_door():
    """tip_check_holds_the_pointer_on_a_check_that_could_not_look, the door's half: a check that prints the unmeasured
    phrase and exits the could-not-look status reads UNMEASURED at the door and the nightly door, never a red and never
    green; the same status without the phrase is still a red."""
    import unmeasured_exit as UE
    fresh_root()
    tree = os.path.join(TMP, "blind_door")
    os.makedirs(tree, exist_ok=True)
    write(os.path.join(tree, "a.txt"), "blind\n")
    blind = check_script(tree, "blind.py", BLIND_BODY % (UE.UNMEASURED_PHRASE, UE.UNMEASURED_RC))
    bare = check_script(tree, "bare.py", "print('no phrase'); sys.exit(%d)" % UE.UNMEASURED_RC)
    for nightly in (False, True):
        um, refused = set(), None
        try:
            _, out = quiet(P._run_tree_checks, tree, {"checks": [blind]}, nightly=nightly, unmeasured=um)
        except P.Refuse as e:
            refused, out = e, str(e)
        ok(refused is None and um == {"blind.py"} and "could not look" in out,
           "a check that could not look reads UNMEASURED, not refused (nightly=%s): refused=%r unmeasured=%s %s"
           % (nightly, refused, sorted(um), out[-300:]))
    try:
        quiet(P._run_tree_checks, tree, {"checks": [bare]}, unmeasured=set())
        refused = False
    except P.Refuse:
        refused = True
    ok(refused, "the could-not-look status without the unmeasured phrase is still a red")
    ok(TB._red(1) and not TB._red(0) and not TB._red(None) and not TB._red(UE.UNMEASURED_RC),
       "the budget record counts the could-not-look status as no red")


def t_tip_check_holds_the_pointer_on_a_check_that_could_not_look():
    """tip_check_holds_the_pointer_on_a_check_that_could_not_look: a check of the pass that could not look reads
    unmeasured; the pointer stays, no alarm, no ticket; once the check looks and reads green, the pointer moves."""
    import unmeasured_exit as UE
    fresh_root()
    _, clone = tip_fixture()
    write(os.path.join(clone, "check_a.py"),
          "import sys\n" + BLIND_BODY % (UE.UNMEASURED_PHRASE, UE.UNMEASURED_RC) + CHECK_BODY + "\n")
    git(clone, "commit", "-qam", "a check that can say it could not look"), git(clone, "push", "-q", "origin", "main")
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    land(clone, "blind", "a change the check cannot look at")
    alarms, tickets = [], []
    r1, out = run_tip(clone, alarms, tickets)
    ok(not r1["moved"] and VP.sha(ROOT) == first and r1["unmeasured"] == ["check_a.py"] and not r1["green"]
       and not r1["new_reds"] and not r1["red_on_main"] and not alarms and not tickets,
       "a check that could not look holds the pointer with no red: %s %s" % (r1, out[-400:]))
    tip = land(clone, "good", "the check can look again")
    r2, out = run_tip(clone, alarms, tickets)
    ok(VP.sha(ROOT) == tip and not alarms and not tickets,
       "once the check looks and reads green the pointer moves: %s %s" % (r2, out[-400:]))


def t_nightly_door_checks_results_row_reads_unmeasured_for_a_check_that_could_not_look():
    """RIMMANDRAKE_MEASURE_THEN_REPAIR_THE_FIVE_SKIPPED_SUB_CHECKS: the nightly door's own results dict (the
    `results[c["test"]] = (...)` ternary in publish.nightly_door_checks) must label a check that could not look
    UNMEASURED, a green check PASS, and never fold either into a silent pass or a false fail. Exercises the real
    function directly (no mock of nightly_door_checks itself), unlike selftest_tests_earn_their_place.py's door()
    stub, which replaces the whole function and so never reads this ternary at all."""
    import unmeasured_exit as UE
    base = tempfile.mkdtemp(dir=TMP, prefix="nightly_door_")
    origin, clone = os.path.join(base, "origin.git"), os.path.join(base, "clone")
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True)
    subprocess.run(["git", "clone", "-q", origin, clone], check=True, capture_output=True)
    git(clone, "config", "user.email", "t@t"), git(clone, "config", "user.name", "t")
    # BLIND_BODY takes the could-not-look branch only when a.txt reads "blind" (as in the two existing BLIND_BODY
    # tests above); a passing green check needs only the exit code below, so one shared a.txt serves both.
    write(os.path.join(clone, "a.txt"), "blind\n")
    blind = check_script(clone, "blind.py", BLIND_BODY % (UE.UNMEASURED_PHRASE, UE.UNMEASURED_RC))
    passing = check_script(clone, "pass.py", "print('ok'); sys.exit(0)")
    write(os.path.join(clone, P.TREE_CHECKS), json.dumps({"checks": [blind, passing]}))
    git(clone, "add", "-A"), git(clone, "commit", "-qm", "one"), git(clone, "push", "-q", "origin", "main")
    # a push to a bare remote does not by itself move the pusher's own refs/remotes/origin/main (plain git behaviour,
    # confirmed empirically against a throwaway repo before writing this test): nightly_door_checks refuses to run
    # without a checkout *of* origin/main, so the fixture must fetch to make that true, same as level()/origin_tip().
    git(clone, "fetch", "-q", "origin")
    ok(git(clone, "rev-parse", "HEAD") == git(clone, "rev-parse", "refs/remotes/origin/main"),
       "the fixture is a checkout of origin/main before the door runs")
    results = {}
    rc, alarm = quiet(P.nightly_door_checks, clone, results=results)[0]
    ok(rc == 0 and alarm is None, "a could-not-look check does not refuse the nightly door: rc=%r alarm=%r" % (rc, alarm))
    ok(results.get("pass.py", (None,))[0] == "PASS", "the green check's results row reads PASS: %s" % (results,))
    ok(results.get("blind.py", (None,))[0] == "UNMEASURED",
       "the could-not-look check's results row reads UNMEASURED, never PASS or FAIL: %s" % (results,))
    ok(isinstance(results.get("blind.py", (None, None))[1], (int, float)),
       "the UNMEASURED row still carries its seconds, not a placeholder: %s" % (results,))


def t_tip_check_resumes_pinned_pass():
    fresh_root()
    _, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    write(os.path.join(clone, "check_b.py"), "print('ok')\n")
    write(os.path.join(clone, P.TREE_CHECKS), json.dumps(
        {"checks": [{"test": t, "inputs": ["a.txt"]} for t in ("check_a.py", "check_b.py")]}))
    git(clone, "add", "-A")
    git(clone, "commit", "-qm", "add second check")
    pinned = land(clone, "still good", "change both checks' input")
    with mock.patch.object(TC.TB, "fit", side_effect=lambda todo, *a, **k: (sorted(todo)[:1], sorted(todo)[1:])):
        r1, _ = run_tip(clone, [])
        newest = land(clone, "also good", "advance main during the pass")
        r2, _ = run_tip(clone, [])
    ok(r1["ran"] == ["check_a.py"] and not r1["moved"], "the first run cuts the pass after one check")
    ok(r2["tip"] == pinned and r2["newest"] == newest and r2["ran"] == ["check_b.py"] and VP.sha(ROOT) == pinned,
       "the next run finishes the pinned pass without repeating a completed check: %s" % r2)


def t_tip_check_retries_deadline_cut_alone():
    fresh_root()
    _, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    tip = land(clone, "still good", "check takes longer than its record")
    clock = types.SimpleNamespace(monotonic=lambda: clock.now, now=0.0)

    def run_check(tree, checks, what, timeout_s, deadline, estimate=None, max_workers=None):
        if deadline is not None:
            clock.now = deadline
            return {}, {"check_a.py"}, [{"test": "check_a.py", "s": 600.0, "rc": None}]
        return {}, set(), []

    with mock.patch.object(TC, "time", clock), mock.patch.object(TC, "_run", side_effect=run_check):
        r1, _ = run_tip(clone, [])
        r2, _ = run_tip(clone, [])
    ok(r1["unmeasured"] == ["check_a.py"] and not r1["moved"], "the underestimated check is cut at the deadline")
    ok(r2["green"] == ["check_a.py"] and VP.sha(ROOT) == tip,
       "the deadline-cut check next runs alone and can finish the pass: %s" % r2)


def t_tip_check_drains_a_large_cut_set_in_budget():
    """tip_check_drains_a_large_cut_set_in_budget: a run with many checks in state.deadline_cut gives one its lone
    full attempt, then fits the remaining open checks into the rest of the budget; only checks that started and were
    cut by the deadline join deadline_cut (deferred checks that never started do not)."""
    fresh_root()
    _, clone = tip_fixture()
    names = ["check_%02d.py" % i for i in range(50)]
    for n in names:
        write(os.path.join(clone, n), "print('ok')\n")
    write(os.path.join(clone, P.TREE_CHECKS), json.dumps(
        {"checks": [{"test": n, "inputs": ["a.txt"]} for n in names]}))
    git(clone, "add", "-A"), git(clone, "commit", "-qm", "fifty checks"), git(clone, "push", "-q", "origin", "main")
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    tip = land(clone, "still good", "touch all fifty")
    rec_path = os.path.join(ROOT, TB.TIP_RECORD_REL)
    write(rec_path, json.dumps({"at": "2026-12-08T00:00:00+00:00", "tip": first,
                                "checks": [{"test": n, "s": 1.0, "rc": 0} for n in names], "new_reds": []}) + "\n")
    state_path = os.path.join(ROOT, TC.STATE_REL, "state.json")
    write(state_path, json.dumps({"tip": tip, "base": first, "finished": False, "done": [], "green_at": [],
                                  "deadline_cut": list(names)}))
    clock = types.SimpleNamespace(monotonic=lambda: clock.now, now=0.0)
    calls = []

    def run_fast(tree, checks, what, timeout_s, deadline, estimate=None, max_workers=None):
        batch = [c["test"] for c in checks]
        calls.append((batch, deadline is None, max_workers))
        clock.now += float(len(batch))
        return {}, set(), [{"test": t, "s": 1.0, "rc": 0} for t in batch]

    with mock.patch.object(TC, "time", clock), mock.patch.object(TC, "_run", side_effect=run_fast):
        r, _ = run_tip(clone, [], budget_s=600)     # budget: fixture
    st = json.load(open(state_path))
    ok(len(calls) == 2 and len(calls[0][0]) == 1 and calls[0][1] is True and calls[0][2] == 1,
       "phase 1 runs one cut check alone with no deadline: %s" % (calls[:1],))
    ok(len(calls) == 2 and len(calls[1][0]) == 49 and calls[1][1] is False,
       "phase 2 fits the remaining 49 checks into the rest of the 600 s budget: %s" % (calls[1:] and len(calls[1][0]),))
    ok(len(r["ran"]) == 50 and r["moved"] and VP.sha(ROOT) == tip and st.get("deadline_cut") == [],
       "all 50 cut checks drain in one run and the pointer moves: ran=%d moved=%s cut=%s"
       % (len(r["ran"]), r["moved"], st.get("deadline_cut")))

    # Only checks that started and were cut by the deadline join deadline_cut; never-started (deferred) checks do not.
    fresh_root()
    VP.write(first, ROOT)
    write(rec_path, json.dumps({"at": "2026-12-08T00:00:00+00:00", "tip": first,
                                "checks": [{"test": n, "s": 1.0, "rc": 0} for n in names], "new_reds": []}) + "\n")
    clock2 = types.SimpleNamespace(monotonic=lambda: clock2.now, now=0.0)

    def run_cut(tree, checks, what, timeout_s, deadline, estimate=None, max_workers=None):
        batch = [c["test"] for c in checks]
        if deadline is not None:
            # First check started and was cut at deadline; remaining 49 were deferred before starting (no timing entry).
            clock2.now = deadline
            return {}, set(batch), [{"test": batch[0], "s": 600.0, "rc": None}]
        # Lone full attempt exceeds the 600 s budget: finishes at 700 s so no second check runs in the same run.
        clock2.now += 700.0
        return {}, set(), [{"test": t, "s": 700.0, "rc": 0} for t in batch]

    with mock.patch.object(TC, "time", clock2), mock.patch.object(TC, "_run", side_effect=run_cut):
        r1, _ = run_tip(clone, [], budget_s=600)    # budget: fixture
        st1 = json.load(open(state_path))
        r2, _ = run_tip(clone, [], budget_s=600)    # budget: fixture
        st2 = json.load(open(state_path))
    ok(not r1["moved"] and st1.get("deadline_cut") == [names[0]],
       "only the started-and-cut check joins deadline_cut, not the 49 deferred checks: %s" % st1.get("deadline_cut"))
    ok(r2["ran"] == [names[0]] and r2["green"] == [names[0]] and not r2["moved"] and r2["left"] == 49
       and st2.get("deadline_cut") == [],
       "a lone attempt that exhausts the budget finishes alone without starting another check past it: %s %s" % (r2, st2.get("deadline_cut")))


def t_tip_check_fits_its_budget():
    """tip_check_fits_its_budget: the fit uses the checks free now, and a red met at the deadline is confirmed alone in
    the same run, past the budget (tip_check_confirms_every_red_of_a_pass)."""
    fresh_root()
    _, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    land(clone, "bad", "a red past the deadline")
    clock = types.SimpleNamespace(monotonic=lambda: clock.now, now=0.0)
    calls = []

    def run_check(tree, checks, what, timeout_s, deadline, estimate=None, max_workers=None):
        calls.append(deadline)
        bad = open(os.path.join(tree, "a.txt")).read().strip() == "bad"
        if deadline is not None:                    # the pass: red, and the budget ends with it
            clock.now = deadline
        return ({"check_a.py": "FAIL a is bad"} if bad else {}), set(), []

    seen = {}
    real_fit = TB.fit

    def fit_spy(todo, rec, s, first=(), workers=TB.WORKERS):
        seen["workers"] = workers
        return real_fit(todo, rec, s, first, workers=workers)
    alarms = []
    with mock.patch.object(TC, "time", clock), mock.patch.object(TC, "_run", side_effect=run_check), \
            mock.patch.object(TC.TB, "fit", side_effect=fit_spy), \
            mock.patch.object(TC.TB, "workers_now", return_value=(2, "fixture")):
        r1, out1 = run_tip(clone, alarms)
    ok(seen.get("workers") == 2, "the tip check fits on the checks free now: %s" % seen)
    ok(len(calls) >= 2 and calls[0] is not None and calls[1] is None,
       "the pass runs under the deadline and the confirmation past it: %s" % calls)
    ok(len(alarms) == 1 and r1["new_reds"] == ["check_a.py"] and not r1["moved"],
       "a red met at the deadline is confirmed in the same run and raises the alarm: %s %s" % (alarms, out1[-300:]))


def t_tip_check_clears_its_alarm_on_green():
    fresh_root()
    origin, clone = tip_fixture()
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    land(clone, "bad", "a change that breaks the check")
    cleared = []
    with mock.patch.object(TC, "clear", side_effect=lambda top, t, why, say=print: cleared.append((t, why))):
        run_tip(clone, [])
        ok(cleared == [], "no clear while the check is red: %s" % cleared)
        # Revert the checked input to its verified bytes, leaving only an unrelated path in the range diff.
        write(os.path.join(clone, "unrelated.txt"), "unrelated change\n")
        git(clone, "add", "unrelated.txt")
        tip = land(clone, "good", "restore the verified input and change an unrelated file")
        reading, out = run_tip(clone, [])
        ok(reading["moved"] and "check_a.py" in reading["green"] and [t for t, _ in cleared] == ["check_a.py"],
           "an alarmed check outside the range runs green and clears its alarm once: %s %s" % (cleared, out[-200:]))
        ok(cleared and tip[:12] in cleared[0][1], "the clear names the tip that read green: %s" % cleared)
        land(clone, "still good", "another green change")
        later, _ = run_tip(clone, [])
        ok(later["moved"] and "check_a.py" in later["green"], "the later tip runs the check green")
        ok(len(cleared) == 1, "a later green does not clear the same alarm again: %s" % cleared)

    # Ejection with no commit item falls back to filing/reopening the check's fix ticket: the check must enter
    # state["alarmed"] so the next green tip (holding the revert) writes the clear note once, letting the ticket
    # close --ring-class true-reading.
    fresh_root()
    clone = _checks_fixture(["a", "b"])
    land(clone, "bad", "unattached commit that breaks check_a")
    seen, alarms, tickets, ej_cleared = {}, [], [], []
    with mock.patch.object(TC, "clear", side_effect=lambda top, t, why, say=print: ej_cleared.append((t, why))):
        r1, out1 = run_tip(clone, alarms, tickets, eject_hooks=eject_hooks(seen, item=None))
        up = origin_tip(clone)
        ok((r1.get("ejected") or {}).get("check_a.py"), "ejection lands without a commit item: %s" % out1[-400:])
        ok(not alarms and not seen["reopen"] and [t for t, _ in tickets] == ["check_a.py"],
           "fallback ejection files the check's fix ticket with no alarm: alarms=%s tickets=%s" % (alarms, tickets))
        st1 = json.load(open(os.path.join(ROOT, "tip-check", "state.json")))
        ok("check_a.py" in (st1.get("alarmed") or {}),
           "fallback ejection marks the check alarmed so its fix ticket will be cleared on green: %s" % st1.get("alarmed"))
        ok(ej_cleared == [], "no clear before the reverted tip is checked green: %s" % ej_cleared)
        r2, out2 = run_tip(clone, alarms, tickets, eject_hooks=eject_hooks(seen, item=None))
        ok(r2["moved"] and VP.sha(ROOT) == up and [t for t, _ in ej_cleared] == ["check_a.py"]
           and up[:12] in ej_cleared[0][1],
           "the green reverted tip clears the fallback fix ticket once: cleared=%s %s" % (ej_cleared, out2[-400:]))
        level(clone)
        land(clone, "still good", "later green change after ejection clear")
        r3, _ = run_tip(clone, alarms, tickets, eject_hooks=eject_hooks(seen, item=None))
        ok(r3["moved"] and len(ej_cleared) == 1, "a later green does not clear the fallback fix ticket again: %s" % ej_cleared)

    # Ejection WITH a commit item reopens that item rather than the check's fix ticket, so no fix-ticket clear runs.
    fresh_root()
    clone = _checks_fixture(["a", "b"])
    land(clone, "bad", "RIMMANDRAKE_FIX_THE_BREAKING_THING_HERE: item-owned break")
    seen_owned, owned_tickets, owned_cleared = {}, [], []
    with mock.patch.object(TC, "clear", side_effect=lambda top, t, why, say=print: owned_cleared.append((t, why))):
        r_own, _ = run_tip(clone, [], owned_tickets, eject_hooks=eject_hooks(seen_owned))
        ok((r_own.get("ejected") or {}).get("check_a.py") and not owned_tickets,
           "item-owned ejection reopens the commit's item, not the check's fix ticket")
        r_own2, _ = run_tip(clone, [], owned_tickets, eject_hooks=eject_hooks(seen_owned))
        ok(r_own2["moved"] and owned_cleared == [],
           "item-owned ejection writes no fix-ticket clear on green: %s" % owned_cleared)

    ok(TC.CLEARED_PREFIX == "ops_watch: cleared at", "the clear note has the prefix that rimflow reads as a clear reading")


def t_verifiers_do_not_overlap_on_shared_lock():
    """verifiers_do_not_overlap: tip_check and door_reads_refresh share one verifier.lock under RM_ROOT, so they
    never run at the same time in rm-verifier.slice. A tip check that finds it held waits for it (bounded, then exits 0);
    a refresh that finds it held exits 0. A holder that gives way (door_reads_refresh.give_way) hands it to the waiting
    tip check, which runs its pass, and gets it back after. (2026-12-07 04:33-06:51 PST: the tip check was refused 41
    times in 3 hours while refresh passes held the lock, and the pointer stood.)"""
    import fcntl
    import threading
    import door_reads_refresh as DRR
    fresh_root()
    _, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    tip = land(clone, "good again", "waiting for verifier lock")
    vlock = os.path.join(ROOT, "verifier.lock")
    fd = os.open(vlock, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with mock.patch.object(DRR, "TIP_WAIT_S", 1):
            reading, _ = run_tip(clone, [])
        ok(reading["stopped"] == "another verifier holds the lock" and not reading["ran"]
           and reading.get("waited_s", 0) >= 0.9,
           "a tip check waits its bound for a held verifier.lock, then stops cleanly: %s" % reading)
        ok(not DRR.tip_waiting(ROOT), "a tip check that stopped waiting no longer reads as waiting")
        with mock.patch.object(P, "RM_ROOT", ROOT):
            r_ref, _ = quiet(DRR.refresh, clone, state_dir=os.path.join(ROOT, "door-reads-refresh"), fetch=False)
            ok(r_ref["stopped"] == "another verifier holds the lock" and not r_ref["ran"],
               "door_reads_refresh stops cleanly when verifier.lock is held: %s" % r_ref)
            with mock.patch.object(DRR, "refresh", return_value=r_ref):
                rc = DRR.main(["run", "--top", clone])
            ok(rc == 0, "door_reads_refresh exits 0 when another verifier holds the lock: rc=%d" % rc)
        given = {}

        def holder_gives_way():
            end = time.monotonic() + 30
            while not DRR.tip_waiting(ROOT) and time.monotonic() < end:
                time.sleep(0.02)
            if DRR.tip_waiting(ROOT):
                given["s"] = DRR.give_way(fd, ROOT)     # back when the tip check is done

        th = threading.Thread(target=holder_gives_way, daemon=True)
        th.start()
        with mock.patch.object(DRR, "TIP_WAIT_S", 30):
            reading, _ = run_tip(clone, [])
        th.join(30)
        ok(not reading["stopped"] and reading["moved"] and reading["pointer"] == tip,
           "a waiting tip check gets the lock from a holder that gives way, and moves the pointer: %s" % reading)
        ok("s" in given, "the holder that gave way has the lock back after the tip check: %s" % given)
        probe = os.open(vlock, os.O_RDWR)
        try:
            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
            ok(False, "the holder that gave way holds verifier.lock again")
        except BlockingIOError:
            pass
        finally:
            os.close(probe)
    finally:
        os.close(fd)
    reading, _ = run_tip(clone, [])
    ok(not reading["stopped"], "a tip check takes a free verifier.lock at once: %s" % reading)


def t_verifier_caps_its_worker_pool():
    """verifier_caps_its_worker_pool: _run_tree_checks honours max_workers, and tip_check/bounded refresh cap their
    pool to VERIFIER_MAX_WORKERS (and workers_now) instead of spawning 6+6=12 checks in rm-verifier.slice."""
    import concurrent.futures
    import door_reads_refresh as DRR
    fresh_root()
    _, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    land(clone, "good again", "cap workers")
    seen_pools = []
    real_tpe = concurrent.futures.ThreadPoolExecutor

    def spy_tpe(*args, **kwargs):
        seen_pools.append(kwargs.get("max_workers", args[0] if args else None))
        return real_tpe(*args, **kwargs)

    with mock.patch.object(concurrent.futures, "ThreadPoolExecutor", side_effect=spy_tpe), \
            mock.patch.object(TC.TB, "workers_now", return_value=(6, "under the load line")):
        reading, _ = run_tip(clone, [])
    ok(reading["moved"] and seen_pools and all(w is not None and w <= TC.VERIFIER_MAX_WORKERS for w in seen_pools),
       "tip_check caps its worker pool at VERIFIER_MAX_WORKERS (%s): pools=%s"
       % (getattr(TC, "VERIFIER_MAX_WORKERS", None), seen_pools))

    seen_pools.clear()
    with mock.patch.object(concurrent.futures, "ThreadPoolExecutor", side_effect=spy_tpe), \
            mock.patch.object(TC.TB, "workers_now", return_value=(1, "at the alarm line")):
        land(clone, "good third", "cap at workers_now=1")
        reading2, _ = run_tip(clone, [])
    ok(reading2["moved"] and seen_pools and all(w == 1 for w in seen_pools),
       "tip_check obeys workers_now=1 in its worker pool: pools=%s" % seen_pools)

    ok(hasattr(DRR, "VERIFIER_MAX_WORKERS") and DRR.VERIFIER_MAX_WORKERS <= 3,
       "door_reads_refresh defines VERIFIER_MAX_WORKERS <= 3: %r" % getattr(DRR, "VERIFIER_MAX_WORKERS", None))


@mock.patch.object(TB, "setting", lambda *a, **k: (False, "fixture: proof carrying independent of admission"))
def t_tip_check_carries_green_checks_while_red_holds_pointer():
    """tip_check_carries_green_checks_while_red_holds_pointer: when a red holds the pointer, the next tip carries
    forward checks that passed on the previous tip and are untouched by prev_tip..tip, re-running only red/alarmed
    checks and checks touched by the new commits."""
    fresh_root()
    _, clone = tip_fixture()
    write(os.path.join(clone, "b.txt"), "b1\n")
    write(os.path.join(clone, "c.txt"), "c1\n")
    write(os.path.join(clone, "check_b.py"), "print('ok b')\n")
    write(os.path.join(clone, "check_c.py"), "print('ok c')\n")
    write(os.path.join(clone, P.TREE_CHECKS), json.dumps({"checks": [
        {"test": "check_a.py", "inputs": ["a.txt"]},
        {"test": "check_b.py", "inputs": ["b.txt"]},
        {"test": "check_c.py", "inputs": ["c.txt"]},
    ]}))
    git(clone, "add", "-A"), git(clone, "commit", "-qm", "three checks"), git(clone, "push", "-q", "origin", "main")
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)

    # These green fixtures have a deliberately slow historical median. Carrying their proof must not
    # depend on how quickly the host ran them (the landing admission rule is tested separately).
    write(os.path.join(ROOT, TB.TIP_RECORD_REL), json.dumps({
        "checks": [{"test": t, "s": 30.0, "rc": 0} for t in ("check_b.py", "check_c.py")],
        "new_reds": []}) + "\n")

    # Commit 1: breaks a.txt, touches b.txt and c.txt (both green).
    write(os.path.join(clone, "a.txt"), "bad\n")
    write(os.path.join(clone, "b.txt"), "b2\n")
    write(os.path.join(clone, "c.txt"), "c2\n")
    git(clone, "commit", "-qam", "break a, touch b and c"), git(clone, "push", "-q", "origin", "main")
    alarms = []
    r1, _ = run_tip(clone, alarms)
    ok(sorted(r1["ran"]) == ["check_a.py", "check_b.py", "check_c.py"] and not r1["moved"] and VP.sha(ROOT) == first,
       "pass 1 runs all three, check_a fails and holds pointer: %s" % r1)

    # Commit 2: touches only b.txt; check_c was green on pass 1 and untouched by prev_tip..tip.
    write(os.path.join(clone, "b.txt"), "b3\n")
    git(clone, "commit", "-qam", "touch b only"), git(clone, "push", "-q", "origin", "main")
    r2, _ = run_tip(clone, alarms)
    ok(sorted(r2["ran"]) == ["check_a.py", "check_b.py"] and "check_c.py" not in r2["ran"] and not r2["moved"],
       "pass 2 carries check_c forward and runs only red check_a + touched check_b: %s" % r2)

    # Commit 3: fixes a.txt; neither b.txt nor c.txt changed since pass 2.
    tip3 = land(clone, "good", "fix a")
    r3, _ = run_tip(clone, alarms)
    ok(sorted(r3["ran"] + r3.get("fix_read_first", [])) == ["check_a.py"] and r3["moved"] and VP.sha(ROOT) == tip3,
       "pass 3 runs only check_a, carries check_b and check_c, and moves the pointer: %s" % r3)


def _two_check_fixture():
    """-> clone: check_a reads a.txt, check_b reads b.txt ('bad' fails either); the pointer is the first commit."""
    _, clone = tip_fixture()
    write(os.path.join(clone, "b.txt"), "b1\n")
    write(os.path.join(clone, "check_b.py"), "import sys\n" + CHECK_BODY.replace("a.txt", "b.txt") + "\n")
    write(os.path.join(clone, P.TREE_CHECKS), json.dumps({"checks": [
        {"test": "check_a.py", "inputs": ["a.txt"]}, {"test": "check_b.py", "inputs": ["b.txt"]}]}))
    git(clone, "add", "-A"), git(clone, "commit", "-qm", "two checks"), git(clone, "push", "-q", "origin", "main")
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    return clone


def land_b(clone, text, msg):
    write(os.path.join(clone, "b.txt"), text + "\n")
    git(clone, "commit", "-qam", msg)
    git(clone, "push", "-q", "origin", "main")
    return git(clone, "rev-parse", "HEAD")


def t_tip_check_moves_the_pointer_to_the_commit_before_a_break():
    """tip_check_moves_the_pointer_to_the_commit_before_a_break: one break must not hold back the verified commits
    before it (2026-12-09: the pointer sat at 3e43d6b3bf0a for three hours while five checks went red in turn)."""
    # MOVES: b1 b2 (green), a breaks, b3 (green): the pointer moves to b2, the commit before the break
    fresh_root()
    clone = _two_check_fixture()
    land_b(clone, "b2", "green b")
    before = land_b(clone, "b3", "green b again")
    land(clone, "bad", "the break of check_a")
    land_b(clone, "b4", "green b after the break")
    alarms = []
    reading, out = run_tip(clone, alarms)
    fb = reading.get("fallback") or {}
    ok(VP.sha(ROOT) == before, "a break moves the pointer to the commit before it: pointer %s, want %s; %s %s"
       % ((VP.sha(ROOT) or "")[:12], before[:12], fb, out[-600:]))
    ok(fb.get("target") == before and fb.get("moved"), "the reading names the target and the move: %s" % fb)
    ok(alarms and alarms[0][0] == "check_a.py", "the new red still raises its alarm: %s" % alarms)
    # ONE SEARCH: the same pointer and the same new reds are not searched again
    reading2, _ = run_tip(clone, alarms)
    ok(not (reading2.get("fallback") or {}).get("probes"), "no second search for the same pointer and reds: %s"
       % reading2.get("fallback"))
    ok(VP.sha(ROOT) == before, "the pointer stays at the commit before the break while check_a is red")
    # the fix lets the pointer reach the tip
    tip = land(clone, "good", "the fix of check_a")
    reading3, out3 = run_tip(clone, alarms)
    ok(reading3["moved"] and VP.sha(ROOT) == tip, "the fix moves the pointer to the tip: %s" % out3[-300:])

    # STEPS BACK: b breaks, a breaks, b is fixed: at the commit before a's break b is red, so the target steps back
    fresh_root()
    clone = _two_check_fixture()
    good_b = land_b(clone, "b2", "green b")
    land_b(clone, "bad", "the break of check_b")
    land(clone, "bad", "the break of check_a")
    land_b(clone, "b3", "the fix of check_b")
    reading, out = run_tip(clone, [])
    ok(VP.sha(ROOT) == good_b, "a red at the target steps the target back to the commit before its break: pointer %s, "
       "want %s; %s %s" % ((VP.sha(ROOT) or "")[:12], good_b[:12], reading.get("fallback"), out[-600:]))

    # STAYS: the break is the first commit after the pointer
    fresh_root()
    clone = _two_check_fixture()
    first = VP.sha(ROOT)
    land(clone, "bad", "the break, first after the pointer")
    land_b(clone, "b2", "green b")
    reading, _ = run_tip(clone, [])
    fb = reading.get("fallback") or {}
    ok(VP.sha(ROOT) == first and not fb.get("moved") and fb.get("why"),
       "a break first after the pointer leaves the pointer, and says why: %s" % fb)

    # WAITS: the target's checks that do not fit the budget run first at the next run
    fresh_root()
    clone = _two_check_fixture()
    before = land_b(clone, "b2", "green b")
    land(clone, "bad", "the break of check_a")
    land_b(clone, "b3", "green b")
    with mock.patch.object(TC, "_fallback_room", return_value=0.0):
        reading, _ = run_tip(clone, [])
    ok(VP.sha(ROOT) != before and (reading.get("fallback") or {}).get("waits"),
       "a target whose checks do not fit waits: %s" % reading.get("fallback"))
    reading, out = run_tip(clone, [])
    ok(VP.sha(ROOT) == before, "the next run verifies the target first and moves the pointer: %s %s"
       % (reading.get("fallback"), out[-400:]))


def t_tip_check_discards_a_fallback_without_held_reds():
    """An old target must not spend the pass's budget after its red was repaired, including a fix read first now."""
    for fixed_first, finished in ((False, False), (True, False), (True, True)):
        fresh_root()
        clone = _checks_fixture(["a", "b", "c"])
        base = VP.sha(ROOT)
        target = land_files(clone, {"b.txt": "b2", "c.txt": "c2"}, "green before the break")
        broken = land(clone, "bad", "the old break")
        # The tip owes both other checks even if the obsolete target is verified: their inputs changed after it.
        tip = land_files(clone, {"a.txt": "good", "b.txt": "b3", "c.txt": "c3"}, "repair and change both inputs")
        state = {"base": base, "tip": broken if fixed_first else tip, "finished": finished,
                 "new_reds": {"check_a.py": "old red"} if fixed_first else {}, "reds_on_main": {},
                 "fallback": {"base": base, "tip": broken, "key": [base, ["check_a.py"]],
                              "reds": ["check_a.py"], "breaks": {"check_a.py": broken},
                              "target": target, "done": [], "greens": []}}
        state_path = os.path.join(ROOT, "tip-check", "state.json")
        write(state_path, json.dumps(state))
        clock = types.SimpleNamespace(monotonic=lambda: clock.now, now=time.monotonic())
        real_run = TC._run
        targets = []

        def run_with_old_target_cost(tree, *args, **kwargs):
            result = real_run(tree, *args, **kwargs)
            if git(tree, "rev-parse", "HEAD") == target:
                targets.append(target)
                clock.now += TB.TIP_BUDGET_S  # the old target's checks consume the run
            return result

        with mock.patch.object(TC, "time", clock), mock.patch.object(TC, "_run", side_effect=run_with_old_target_cost):
            reading, out = run_tip(clone, [])
        ok(not targets, "a fallback without held reds never checks its old target (fix first=%s)" % fixed_first)
        ok({"check_b.py", "check_c.py"} <= set(reading["ran"]) and reading["left"] == 0,
           "no red on main: the pass retains budget for both remaining checks (fix first=%s): %s %s"
           % (fixed_first, reading, out[-400:]))
        ok(reading["moved"] and VP.sha(ROOT) == tip,
           "every selected check is verified before the pointer moves to the repaired tip: %s" % reading)
        saved = json.load(open(state_path))
        ok("fallback" not in saved, "the obsolete fallback is removed from saved state")
        if fixed_first:
            ok(reading.get("fix_read_first") == ["check_a.py"], "the fix-first reading ends the fallback's hold")

    # STAYS GREEN: one repaired red does not throw away the safe prefix while another red still holds the pointer.
    fresh_root()
    clone = _two_check_fixture()
    base = VP.sha(ROOT)
    target = land_b(clone, "b2", "safe prefix")
    broken = land(clone, "bad", "a still holds the pointer")
    tip = land_b(clone, "b3", "b is repaired, a stays red")
    state_path = os.path.join(ROOT, "tip-check", "state.json")
    write(state_path, json.dumps({"base": base, "tip": tip, "finished": False,
          "new_reds": {"check_a.py": "still red"}, "reds_on_main": {},
          "fallback": {"base": base, "tip": tip, "key": [base, ["check_a.py", "check_b.py"]],
                       "reds": ["check_a.py", "check_b.py"], "breaks": {"check_a.py": broken},
                       "target": target, "done": [], "greens": []}}))
    clock = types.SimpleNamespace(monotonic=lambda: clock.now, now=time.monotonic())
    real_run = TC._run

    def spend_on_tip(tree, *args, **kwargs):
        result = real_run(tree, *args, **kwargs)
        if git(tree, "rev-parse", "HEAD") == tip:
            clock.now += TB.TIP_BUDGET_S
        return result

    with mock.patch.object(TC, "time", clock), mock.patch.object(TC, "_run", side_effect=spend_on_tip):
        reading, out = run_tip(clone, [])
    ok(VP.sha(ROOT) == target and not reading["moved"],
       "a partly repaired fallback verifies the safe prefix first; the remaining red still holds the tip: %s %s"
       % (reading, out[-400:]))


def _checks_fixture(names, outside=None):
    """-> clone: one check per name, check_<n>.py reads <n>.txt ('bad' fails it); `outside`: an absolute path that the
    check of the name 'o' reads instead (a state outside the repo). The pointer is the first commit."""
    _, clone = tip_fixture()
    rows = []
    for n in names:
        if n != "a":
            write(os.path.join(clone, n + ".txt"), n + "1\n")
            body = CHECK_BODY.replace("a.txt", outside if (n == "o" and outside) else n + ".txt")
            write(os.path.join(clone, "check_%s.py" % n), "import sys\n" + body + "\n")
        rows.append({"test": "check_%s.py" % n, "inputs": [n + ".txt"]})
    write(os.path.join(clone, P.TREE_CHECKS), json.dumps({"checks": rows}))
    git(clone, "add", "-A"), git(clone, "commit", "-q", "--allow-empty", "-m", "checks")
    git(clone, "push", "-q", "origin", "main")
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    return clone


def land_files(clone, files, msg):
    for n, text in files.items():
        write(os.path.join(clone, n), text + "\n")
    git(clone, "add", "-A"), git(clone, "commit", "-qm", msg), git(clone, "push", "-q", "origin", "main")
    return git(clone, "rev-parse", "HEAD")


def t_tip_check_holds_no_pointer_for_a_red_with_no_break():
    """tip_check_holds_no_pointer_for_a_red_with_no_break: a new red that reads red at the pointer's own commit too is
    no commit's fault (2026-12-09: selftest_designer_mend.py read the live Codex meter and held the pointer). It is red on
    main with the cause class no-break, its fix ticket is filed, and the pointer moves."""
    fresh_root()
    outside = os.path.join(TMP, "outside_state.txt")
    write(outside, "good\n")
    clone = _checks_fixture(["a", "o"], outside=outside)
    first = VP.sha(ROOT)
    tip = land_files(clone, {"o.txt": "o2", "a.txt": "good too"}, "a change that selects check_o")
    write(outside, "bad\n")                           # the outside state turns: red at every commit
    alarms, tickets = [], []
    reading, out = run_tip(clone, alarms, tickets)
    ok(VP.sha(ROOT) == tip and reading["moved"], "a red with no break holds no pointer: %s -> %s; %s"
       % (first[:12], (VP.sha(ROOT) or "")[:12], out[-500:]))
    ok(not alarms and reading.get("no_break") == ["check_o.py"] and "check_o.py" in reading["red_on_main"],
       "it raises no alarm and reads as red on main, cause no-break: %s %s" % (alarms, reading))
    ok([t for t, _ in tickets] == ["check_o.py"] and "no-break" in tickets[0][1],
       "its fix ticket is filed with the cause class: %s" % tickets)
    ok("check_o.py" in TB.tip_reds(ROOT), "the check is recorded red on main")
    # HOLDS: a red green at the pointer's commit is a new red, as before
    write(outside, "good\n")
    fresh_root()
    clone = _checks_fixture(["a", "o"], outside=outside)
    first = VP.sha(ROOT)
    land_files(clone, {"a.txt": "bad"}, "a real break")
    alarms = []
    reading, _ = run_tip(clone, alarms)
    ok(VP.sha(ROOT) == first and [a[0] for a in alarms] == ["check_a.py"] and not reading.get("no_break"),
       "a red green at the pointer still holds it and raises its alarm: %s %s" % (alarms, reading.get("no_break")))


def t_tip_check_confirms_every_red_of_a_pass():
    """tip_check_confirms_every_red_of_a_pass: every red of a pass is confirmed in the same run, past the budget
    (2026-12-09 7:49 PM to 8:53 PM PST: three reds on one tip took three runs)."""
    fresh_root()
    clone = _checks_fixture(["a", "b", "c"])
    land_files(clone, {"a.txt": "bad", "b.txt": "bad", "c.txt": "bad"}, "one commit breaks three checks")
    class Clock:                                    # the real clock, moved on by `skip` once the pass's batch ends
        skip = 0.0

        def __getattr__(self, name):
            return getattr(time, name)

        def monotonic(self):
            return time.monotonic() + self.skip
    clock = Clock()
    real_run = TC._run

    def run_then_end(tree, checks, what, timeout_s, deadline, estimate=None, max_workers=None):
        got = real_run(tree, checks, what, timeout_s, deadline, estimate, max_workers=max_workers)
        if deadline is not None:
            clock.skip = TB.TIP_BUDGET_S + 1.0      # the pass's batch ends the budget
        return got
    alarms = []
    with mock.patch.object(TC, "time", clock), mock.patch.object(P, "time", clock), \
            mock.patch.object(TC, "_run", side_effect=run_then_end):
        reading, out = run_tip(clone, alarms)
    ok(sorted(reading["new_reds"]) == ["check_a.py", "check_b.py", "check_c.py"],
       "the three reds are confirmed in one run: %s %s" % (reading["new_reds"], out[-500:]))
    ok(sorted(a[0] for a in alarms) == ["check_a.py", "check_b.py", "check_c.py"], "each raises its alarm: %s" % alarms)


def t_tip_check_reads_a_landed_fix_first():
    """tip_check_reads_a_landed_fix_first: a new red holds the pointer on a pinned pass, and a later commit touches the
    red check: the next run reads it on the newest tip first, and green there ends the hold (2026-12-09: a pass pinned
    on an old tip ended before the tip check read a fix that landed after it)."""
    fresh_root()
    clone = _checks_fixture(["a", "b"])
    write(os.path.join(clone, P.TREE_CHECKS), json.dumps({"checks": [
        {"test": "check_a.py", "inputs": ["a.txt"]}, {"test": "check_b.py", "inputs": ["a.txt", "b.txt"]}]}))
    git(clone, "commit", "-qam", "check_b reads a.txt too"), git(clone, "push", "-q", "origin", "main")
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    first = VP.sha(ROOT)
    pinned = land(clone, "bad", "the break of check_a")
    one = lambda todo, *a, **k: (sorted(todo)[:1], sorted(todo)[1:])     # noqa: E731 - one check per run
    with mock.patch.object(TC.TB, "fit", side_effect=one):
        r1, _ = run_tip(clone, [])
        ok(r1["new_reds"] == ["check_a.py"] and r1["left"] == 1, "run 1 holds the pointer, its pass cut: %s" % r1)
        # STAYS PINNED: a later commit that does not touch the red check leaves the pinned pass as it was
        unrelated = os.path.join(clone, "unrelated.txt")
        write(unrelated, "x\n")
        git(clone, "add", "-A"), git(clone, "commit", "-qm", "unrelated"), git(clone, "push", "-q", "origin", "main")
        fresh_root_state = json.load(open(os.path.join(ROOT, "tip-check", "state.json")))
        r2, _ = run_tip(clone, [])
        ok(r2["tip"] == pinned and not r2.get("fix_read_first"),
           "a later commit that does not touch the red leaves the pass pinned: %s" % r2)
        # READS THE FIX FIRST: the fix lands; the next run reads check_a on the newest tip and the hold ends
        json.dump(fresh_root_state, open(os.path.join(ROOT, "tip-check", "state.json"), "w"))
        fix = land(clone, "good", "the fix of check_a")
        r3, out3 = run_tip(clone, [])
    ok(r3.get("fix_read_first") == ["check_a.py"] and r3["tip"] == fix,
       "the landed fix is read first on the newest tip: %s %s" % (r3, out3[-500:]))
    ok(VP.sha(ROOT) == fix, "the pointer moves to the newest tip: %s, want %s (was %s)"
       % ((VP.sha(ROOT) or "")[:12], fix[:12], first[:12]))

    # A check cut at the deadline can have a landed repair too; retrying its old version alone must not hide it.
    fresh_root()
    clone = _two_check_fixture()
    base = VP.sha(ROOT)
    pinned = land_files(clone, {"a.txt": "still good", "b.txt": "b2"}, "the unfinished pass")
    write(os.path.join(ROOT, "tip-check", "state.json"), json.dumps({
        "base": base, "tip": pinned, "finished": False, "done": ["check_b.py"], "green_at": ["check_b.py"],
        "new_reds": {}, "deadline_cut": ["check_a.py"]}))
    fixed = land_files(clone, {"check_a.py": "print('fixed check')"}, "repair the cut check")
    real_run = TC._run
    old_reads = []

    def cut_old_version(tree, checks, *args, **kwargs):
        if git(tree, "rev-parse", "HEAD") == pinned:
            old_reads.append(pinned)
            return {}, {"check_a.py"}, [{"test": "check_a.py", "s": 1.0, "rc": None}]
        return real_run(tree, checks, *args, **kwargs)

    with mock.patch.object(TC, "_run", side_effect=cut_old_version):
        r4, out4 = run_tip(clone, [])
    ok(not old_reads and r4.get("fix_read_first") == ["check_a.py"] and VP.sha(ROOT) == fixed,
       "a cut check's landed fix is read first, with untouched greens carried: %s %s" % (r4, out4[-400:]))

    # A broadly declared input changing is not evidence that the cut test itself was repaired.
    fresh_root()
    clone = _two_check_fixture()
    land_files(clone, {P.TREE_CHECKS: json.dumps({"checks": [
        {"test": "check_a.py", "inputs": ["a.txt", "b.txt"]},
        {"test": "check_b.py", "inputs": ["b.txt"]}]})}, "broad input on a")
    base = git(clone, "rev-parse", "HEAD")
    VP.write(base, ROOT)
    pinned = land_files(clone, {"a.txt": "still good", "b.txt": "b2"}, "pinned cut pass")
    write(os.path.join(ROOT, "tip-check", "state.json"), json.dumps({
        "base": base, "tip": pinned, "finished": False, "done": ["check_b.py"], "green_at": ["check_b.py"],
        "new_reds": {}, "deadline_cut": ["check_a.py"]}))
    land_b(clone, "b3", "later traffic selects a but does not edit its file")
    r5, out5 = run_tip(clone, [])
    ok(r5["tip"] == pinned and VP.sha(ROOT) == pinned and not r5.get("fix_read_first"),
       "a cut pass keeps its progress through unrelated broad-input traffic: %s %s" % (r5, out5[-400:]))

    # Promoting a partly repaired pass clears new_reds, but its unresolved alarms must still read later fixes first.
    for red_on_main in (False, True):
        fresh_root()
        clone = _checks_fixture(["a", "b", "c"])
        base = VP.sha(ROOT)
        land_files(clone, {"a.txt": "bad", "b.txt": "bad", "c.txt": "c2"}, "two old reds")
        pinned = land_b(clone, "good", "b repaired and pass promoted")
        write(os.path.join(ROOT, "tip-check", "state.json"), json.dumps({
            "base": base, "tip": pinned, "finished": False, "done": ["check_b.py"],
            "green_at": ["check_b.py"], "new_reds": {},
            "alarmed": {"check_a.py": TC.fix_item("check_a.py")},
            "reds_on_main": {"check_a.py": "known red"} if red_on_main else {}}))
        fixed = land(clone, "good", "a repaired after the earlier promotion")
        with mock.patch.object(TC.TB, "fit", side_effect=one):
            r6, out6 = run_tip(clone, [])
        if red_on_main:
            ok(r6["tip"] == pinned and not r6.get("fix_read_first"),
               "an alarm classified red on main does not promote the pinned pass: %s" % r6)
        else:
            ok(r6.get("fix_read_first") == ["check_a.py"] and VP.sha(ROOT) == fixed,
               "an unresolved alarm reads its landed fix even after new_reds was cleared: %s %s"
               % (r6, out6[-400:]))


# ---- tip_check_ejects_a_break (design 0.2.0, part 1): the seven cases of the design's offline simulation ----------

def eject_hooks(seen, item="RIMMANDRAKE_FIX_THE_BREAKING_THING_HERE"):
    """The ejection on, with its reopen, log and item lookup taken by `seen` (no ledger, no Conductor log)."""
    seen.setdefault("reopen", []), seen.setdefault("log", [])
    return {"setting": lambda root: (True, "selftest: on"),
            "item_of": lambda top, brk: (item, "the fixture names it") if item else (None, "no item"),
            "item_state": lambda iid: "done",
            "reopen": lambda top, iid, st, text, say=print: seen["reopen"].append((iid, st, text)),
            "log": lambda line, **k: seen["log"].append(line)}


def level(clone):
    """The fixture clone takes origin/main (a revert the tip check landed), as a seat's sync does."""
    git(clone, "fetch", "-q", "origin"), git(clone, "reset", "-q", "--hard", "origin/main")
    return git(clone, "rev-parse", "HEAD")


def origin_tip(clone):
    git(clone, "fetch", "-q", "origin")
    return git(clone, "rev-parse", "origin/main")


def t_tip_check_ejects_a_break():
    """tip_check_ejects_a_break: a new red's breaking commit is reverted on origin/main by the tip check, its item is
    reopened, one Conductor log line is written, and the pointer moves on the next tip, which holds the revert. Three
    reds of three breaks on one tip are three ejections in one run."""
    fresh_root()
    clone = _checks_fixture(["a", "b"])
    land_b(clone, "b2", "green b")
    brk = land(clone, "bad", "RIMMANDRAKE_FIX_THE_BREAKING_THING_HERE: the break of check_a")
    land_b(clone, "b3", "green b after the break")
    seen, alarms, tickets = {}, [], []
    reading, out = run_tip(clone, alarms, tickets, eject_hooks=eject_hooks(seen))
    rec = (reading.get("ejected") or {}).get("check_a.py") or {}
    up = origin_tip(clone)
    ok(rec.get("commit") == brk and rec.get("revert") == up, "the break is ejected by a revert on origin/main: %s %s"
       % (reading.get("ejected"), out[-800:]))
    body = git(clone, "log", "-1", "--format=%B", up)
    ok(brk[:12] in body.splitlines()[0] and "check_a.py" in body.splitlines()[0] and "FAIL a is bad" in body
       and "%s: %s" % (TE.TRAILER, brk) in body, "the revert's subject names the commit, the check and the red: %s" % body)
    ok(git(clone, "show", "%s:a.txt" % up) == "good again" or git(clone, "show", "%s:a.txt" % up) == "good",
       "the revert takes back the break's change: %s" % git(clone, "show", "%s:a.txt" % up))
    ok(git(clone, "show", "%s:b.txt" % up) == "b3", "the later commits stay")
    ok(not alarms, "an ejected red raises no alarm: %s" % alarms)
    ok(seen["reopen"] and seen["reopen"][0][0] == "RIMMANDRAKE_FIX_THE_BREAKING_THING_HERE" and up[:12] in seen["reopen"][0][2]
       and "revert the revert" in seen["reopen"][0][2], "the item of the commit is reopened with the way back: %s"
       % seen["reopen"])
    ok(len(seen["log"]) == 1 and "TIP CHECK EJECT" in seen["log"][0] and brk[:12] in seen["log"][0]
       and up[:12] in seen["log"][0] and "check_a.py" in seen["log"][0], "one Conductor log line: %s" % seen["log"])
    lines = TE.ejections(ROOT)
    ok(len(lines) == 1 and lines[0]["commit"] == brk and lines[0]["check"] == "check_a.py", "the ejection is recorded")
    ok(VP.sha(ROOT) != up, "the pointer does not move onto the broken tip")
    r2, out2 = run_tip(clone, alarms, tickets, eject_hooks=eject_hooks(seen))
    ok(VP.sha(ROOT) == up and r2["moved"], "the next tip holds the revert and the pointer moves to it: %s" % out2[-600:])
    ok(not (json.load(open(os.path.join(ROOT, "tip-check", "state.json"))).get("ejected")),
       "the ejected check read green and leaves the state")

    # REPLAYED ON A MOVED ORIGIN: another publish lands between the test of the revert and its push (live, about one
    # publish each three minutes); the revert is replayed onto it, and a replay that does not apply is not landed
    for other, lands in (({"c.txt": "c1"}, True), ({"a.txt": "rewritten by a later publish"}, False)):
        fresh_root()
        clone = _checks_fixture(["a", "b"])
        brk = land(clone, "bad", "the break of check_a")
        peer = clone + "-peer"
        subprocess.run(["git", "clone", "-q", os.path.join(os.path.dirname(clone), "origin.git"), peer], check=True,
                       capture_output=True)
        git(peer, "config", "user.email", "p@p"), git(peer, "config", "user.name", "p")

        seen_moved = []

        def land_after_a_peer(top, revert, base, say=print, other=other, peer=peer):
            seen_moved.append(land_files(peer, other, "a publish that lands during the ejection"))
            return TE.land(top, revert, base, say)
        hooks = dict(eject_hooks({}), land=land_after_a_peer)
        reading, out = run_tip(clone, [], [], eject_hooks=hooks)
        up = origin_tip(clone)
        if lands:
            ok((reading.get("ejected") or {}).get("check_a.py") and git(clone, "rev-parse", up + "~1") == seen_moved[0]
               and git(clone, "show", "%s:a.txt" % up) != "bad" and git(clone, "show", "%s:c.txt" % up) == "c1",
               "the revert is replayed onto the moved origin/main and keeps the peer's work: %s %s"
               % (reading.get("not_ejected"), out[-500:]))
        else:
            ok(not reading.get("ejected") and up == seen_moved[0]
               and "does not replay" in (reading.get("not_ejected") or {}).get("check_a.py", ""),
               "a revert that does not replay onto the moved origin/main is not landed: %s" % reading.get("not_ejected"))

    # THREE REDS, THREE BREAKS, ONE RUN
    fresh_root()
    clone = _checks_fixture(["a", "b", "c"])
    breaks = [land_files(clone, {n + ".txt": "bad"}, "the break of check_" + n) for n in ("a", "b", "c")]
    seen = {}
    reading, out = run_tip(clone, [], [], eject_hooks=eject_hooks(seen))
    got = {t: r["commit"] for t, r in (reading.get("ejected") or {}).items()}
    ok(got == {"check_a.py": breaks[0], "check_b.py": breaks[1], "check_c.py": breaks[2]},
       "three breaks are ejected in one run: %s %s" % (got, out[-800:]))
    up = origin_tip(clone)
    ok(all(git(clone, "show", "%s:%s.txt" % (up, n)) != "bad" for n in ("a", "b", "c")),
       "origin/main holds the three reverts")
    run_tip(clone, [], [], eject_hooks=eject_hooks(seen))
    ok(VP.sha(ROOT) == up, "the pointer moves to the tip with the three reverts")


def t_tip_check_ejects_only_a_clean_green_revert():
    """tip_check_ejects_only_a_clean_green_revert: the fall back is the hold, whole (the alarm, the pointer held, the
    move to the commit before the break), when the revert does not apply cleanly, when the reverted tree is not green,
    when the search finds no single break, and a red at the pointer's own commit is no break to eject."""
    # NOT CLEAN: a later commit changes the same lines
    fresh_root()
    clone = _checks_fixture(["a", "b"])
    write(os.path.join(clone, "check_a.py"), "import sys\n" + CHECK_BODY.replace("v == 'bad'", "v.startswith('bad')") + "\n")
    git(clone, "commit", "-qam", "check_a reads a prefix"), git(clone, "push", "-q", "origin", "main")
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    first = VP.sha(ROOT)
    land(clone, "bad", "the break of check_a")
    land(clone, "bad, and worse", "a later change of the same lines")
    seen, alarms = {}, []
    before = origin_tip(clone)
    reading, out = run_tip(clone, alarms, [], eject_hooks=eject_hooks(seen))
    ok(not reading.get("ejected") and "does not apply cleanly" in (reading.get("not_ejected") or {}).get("check_a.py", ""),
       "a revert that does not apply is not made: %s %s" % (reading.get("not_ejected"), out[-500:]))
    ok(origin_tip(clone) == before and [a[0] for a in alarms] == ["check_a.py"] and VP.sha(ROOT) == first,
       "origin/main is untouched, the alarm rings and the pointer is held: %s" % alarms)
    ok("not ejected" in alarms[0][1] if alarms else False, "the alarm says why it was not ejected: %s" % alarms)
    # REVERTED TREE RED: check_b is red when a.txt is good and b.txt is b2; the tip is green for it
    fresh_root()
    clone = _checks_fixture(["a", "b"])
    write(os.path.join(clone, "check_b.py"), "import sys\nv = open('a.txt').read().strip() + '/' + "
          "open('b.txt').read().strip()\nprint('FAIL pair' if v == 'good/b2' else 'ok')\nsys.exit(1 if v == 'good/b2' "
          "else 0)\n")
    write(os.path.join(clone, P.TREE_CHECKS), json.dumps({"checks": [
        {"test": "check_a.py", "inputs": ["a.txt"]}, {"test": "check_b.py", "inputs": ["a.txt", "b.txt"]}]}))
    git(clone, "add", "-A"), git(clone, "commit", "-qm", "check_b reads the pair"), git(clone, "push", "-q", "origin", "main")
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    land(clone, "bad", "the break of check_a")
    land_b(clone, "b2", "b2, green only while a.txt is not good")
    before, alarms = origin_tip(clone), []
    reading, out = run_tip(clone, alarms, [], eject_hooks=eject_hooks({}))
    ok(not reading.get("ejected") and "not green" in (reading.get("not_ejected") or {}).get("check_a.py", "")
       and "check_b.py" in (reading.get("not_ejected") or {}).get("check_a.py", ""),
       "a revert whose tree is red does not land: %s %s" % (reading.get("not_ejected"), out[-600:]))
    ok(origin_tip(clone) == before and [a[0] for a in alarms] == ["check_a.py"], "the hold: %s" % alarms)
    # NO SINGLE BREAK: the break is the pointer's next commit but the check cannot be read there -> the search says so
    fresh_root()
    clone = _checks_fixture(["a"])
    land(clone, "bad", "the break")
    alarms = []
    with mock.patch.object(TC, "_find_break", side_effect=lambda top, base, sus, t, row, say, fb:
                           fb.update(why="%s could not be read at x" % t) or None):
        reading, _ = run_tip(clone, alarms, [], eject_hooks=eject_hooks({}))
    ok(not reading.get("ejected") and "no single break" in (reading.get("not_ejected") or {}).get("check_a.py", "")
       and alarms, "no single break falls back to the hold: %s" % reading.get("not_ejected"))
    # RED AT THE POINTER'S COMMIT: no break, nothing ejected
    fresh_root()
    outside = os.path.join(TMP, "outside_eject.txt")
    write(outside, "bad\n")
    clone = _checks_fixture(["a", "o"], outside=outside)
    land_files(clone, {"o.txt": "o2"}, "a change that selects check_o")
    before = origin_tip(clone)
    reading, _ = run_tip(clone, [], [], eject_hooks=eject_hooks({}))
    ok(not reading.get("ejected") and reading.get("no_break") == ["check_o.py"] and origin_tip(clone) == before,
       "a red at the pointer's own commit ejects nothing: %s" % reading)


def t_tip_check_never_reverts_its_own_revert():
    """tip_check_never_reverts_its_own_revert: a break that is a revert the tip check made falls back to the hold, so two
    runs never undo each other without end."""
    fresh_root()
    clone = _checks_fixture(["a"])
    write(os.path.join(clone, "a.txt"), "bad\n")
    git(clone, "commit", "-qam", "Tip check ejects 0123456789ab: check_b.py red: FAIL\n\n%s: %s" % (TE.TRAILER, "1" * 40))
    git(clone, "push", "-q", "origin", "main")
    before, alarms = origin_tip(clone), []
    reading, out = run_tip(clone, alarms, [], eject_hooks=eject_hooks({}))
    ok(not reading.get("ejected") and "revert of a revert" in (reading.get("not_ejected") or {}).get("check_a.py", ""),
       "a revert of the tip check is not reverted: %s %s" % (reading.get("not_ejected"), out[-400:]))
    ok(origin_tip(clone) == before and [a[0] for a in alarms] == ["check_a.py"], "the hold, with its alarm")


def t_tip_check_ejects_a_commit_once_a_day():
    """tip_check_ejects_a_commit_once_a_day: the same change (its sha or its patch id) ejected for the same check inside
    24 hours is not ejected again; the hold takes over and the Conductor log names both commits."""
    fresh_root()
    clone = _checks_fixture(["a"])
    brk = land(clone, "bad", "the break, landed again after its ejection")
    pid = TE.patch_id(clone, brk)
    ok(bool(pid), "the patch id of a commit reads")
    TE.record(ROOT, {"at": TC._now(), "commit": "e" * 40, "patch_id": pid, "check": "check_a.py", "revert": "f" * 40,
                     "item": "RIMMANDRAKE_FIX_THE_BREAKING_THING_HERE"})
    seen, alarms = {}, []
    before = origin_tip(clone)
    reading, _ = run_tip(clone, alarms, [], eject_hooks=eject_hooks(seen))
    ok(not reading.get("ejected") and "24 hours" in (reading.get("not_ejected") or {}).get("check_a.py", ""),
       "a second ejection of the same change inside 24 hours falls back: %s" % reading.get("not_ejected"))
    ok(origin_tip(clone) == before and [a[0] for a in alarms] == ["check_a.py"], "the hold, with its alarm")
    ok(len(seen["log"]) == 1 and "REFUSED" in seen["log"][0] and brk[:12] in seen["log"][0] and "eeeeeeeeeeee" in seen["log"][0],
       "the Conductor log names both commits: %s" % seen["log"])
    # past 24 hours the same change is ejected again
    fresh_root()
    clone = _checks_fixture(["a"])
    brk = land(clone, "bad", "the break")
    old = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - TE.ONCE_S - 60))
    TE.record(ROOT, {"at": old, "commit": brk, "patch_id": TE.patch_id(clone, brk), "check": "check_a.py"})
    reading, _ = run_tip(clone, [], [], eject_hooks=eject_hooks({}))
    ok((reading.get("ejected") or {}).get("check_a.py"), "an ejection older than 24 hours does not stop the next: %s"
       % reading.get("not_ejected"))


def t_one_setting_restores_the_hold():
    """one_setting_restores_the_hold: `tip_eject.py off` writes <RM_ROOT>/tip-check/eject.json {"on": false}; then a
    new red holds the pointer as before the design. Absent reads on; unreadable reads off."""
    fresh_root()
    ok(TE.setting(ROOT)[0], "no setting written: the ejection is on")
    with mock.patch.dict(os.environ, {"PUBLISH_RM_ROOT": ROOT}):
        quiet(TE.main, ["off", "--why", "selftest"])
    ok(not TE.setting(ROOT)[0], "tip_eject.py off turns it off")
    clone = _checks_fixture(["a"])
    first = VP.sha(ROOT)
    land(clone, "bad", "the break")
    before, alarms = origin_tip(clone), []
    hooks = dict(eject_hooks({}))
    hooks.pop("setting")                                # the real setting, read from the fixture's root
    reading, _ = run_tip(clone, alarms, [], eject_hooks=hooks)
    ok(not reading.get("ejected") and origin_tip(clone) == before and VP.sha(ROOT) == first and alarms,
       "the setting off: the hold, with its alarm: %s" % reading.get("not_ejected"))
    write(os.path.join(ROOT, TE.SETTING_REL), "{not json")
    ok(not TE.setting(ROOT)[0], "an unreadable setting reads as off")
    with mock.patch.dict(os.environ, {"PUBLISH_RM_ROOT": ROOT}):
        quiet(TE.main, ["on"])
    ok(TE.setting(ROOT)[0], "tip_eject.py on turns it on again")


def t_tip_check_rescues_a_held_pointer_at_once():
    """tip_check_rescues_a_held_pointer_at_once: a new red that holds the pointer starts its fix run in the same pass
    and writes a Conductor log line; a second reading with the pointer still held writes it again with the age
    (2026-12-09: RIMMANDRAKE_FIX_TIP_CHECK_RED_29EC5267 sat with no run from 5:15 PM to 7:01 PM PST)."""
    fresh_root()
    origin, clone = tip_fixture()
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    land(clone, "bad", "a change that breaks the check")
    calls = []
    with mock.patch.object(TC, "rescue", side_effect=lambda top, root, t, item, pointer, first, say=print:
                           calls.append((t, item, pointer, first))):
        run_tip(clone, [])
        ok(calls == [("check_a.py", TC.fix_item("check_a.py"), VP.sha(ROOT), True)],
           "a new red that holds the pointer starts its rescue in the same pass, once as new: %s" % calls)
        run_tip(clone, [])
        ok(len(calls) == 2 and calls[1][3] is False, "a second reading still held rescues again, not as new: %s" % calls)
        land(clone, "good", "the fix")
        run_tip(clone, [])
        ok(len(calls) == 2, "a green check that moved the pointer starts no rescue: %s" % calls)
    # the rescue itself: clear and raise once, the run-now each reading, one Conductor log line each with the danger
    log = os.path.join(TMP, "conductor.md")
    argvs = []

    def fake_run(argv, **k):
        argvs.append(list(argv))
        return types.SimpleNamespace(returncode=0, stdout="ok", stderr="")
    at = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - 3 * 3600))
    VP._write_json(os.path.join(ROOT, VP.POINTER_REL), {"sha": "c" * 40, "at": at})
    item = TC.fix_item("check_a.py")
    rf = os.path.join(HERE, "..", "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import control as C
    cdb = os.path.join(TMP, "rescue_control.db")
    if os.path.exists(cdb):
        os.unlink(cdb)
    C.init(cdb, seed_settings=False, seed_owner_holds=False)
    with mock.patch.dict(os.environ, {"RM_CONTROL_DB": cdb, "RM_CONTROL_UNSEEDED": "1"}):
        quiet(TC.start_rescue, "/top", ROOT, "check_a.py", item, "c" * 40, True, run=fake_run, log_path=log)
        joined = [" ".join(a) for a in argvs]
        ok(any("list_dispatch.py clear " + item in j for j in joined), "a new red lifts the ticket's stop: %s" % joined)
        ok(any(" raise " + item in j for j in joined), "a new red raises the ticket: %s" % joined)
        ok(any(j.startswith("systemd-run --user") and "tick --apply --only " + item in j for j in joined),
           "the run-now starts in its own user unit: %s" % joined)
        ok(any("ExecCondition=" in j and "ExecStopPost=" in j for j in joined),
           "the rescue unit carries control.launch_unit hooks: %s" % joined)
        argvs.clear()
        quiet(TC.start_rescue, "/top", ROOT, "check_a.py", item, "c" * 40, False, run=fake_run, log_path=log)
        joined = [" ".join(a) for a in argvs]
        ok(not any(" clear " in j or " raise " in j for j in joined) and any("--only " + item in j for j in joined),
           "a later reading starts the run-now again, with no second clear or raise: %s" % joined)
        lines = [ln for ln in open(log).read().splitlines() if "TIP CHECK RESCUE" in ln]
        ok(len(lines) == 2, "one Conductor log line per reading: %s" % lines)
        ok(lines and all("cccccccccccc" in ln and "3h" in ln and "danger" in ln.lower() for ln in lines),
           "each line names the pointer, its age and the danger it guards: %s" % lines)
        # control.launch_unit reuse_name: live unit refused as DUPLICATE; ended unit admitted again
        unit = TC.RESCUE_UNIT + TC.hashlib.sha1(item.encode()).hexdigest()[:8]
        st = C.run_state(unit, p=cdb)
        C.condition(st["id"], p=cdb)
        argvs.clear()
        did_dup, _ = quiet(TC.start_rescue, "/top", ROOT, "check_a.py", item, "c" * 40, False, run=fake_run, log_path=log)
        ok(not argvs and "refused by control" in did_dup and "DUPLICATE" in did_dup,
           "a live rescue unit refuses a duplicate before systemd-run: %r %s" % (did_dup, argvs))
        C.ended(st["id"], "success/exited/0", p=cdb)
        argvs.clear()
        did_again, _ = quiet(TC.start_rescue, "/top", ROOT, "check_a.py", item, "c" * 40, False, run=fake_run, log_path=log)
        ok(len(argvs) == 1 and did_again.startswith("started "),
           "after the previous rescue unit ends, reuse_name admits the next reading: %r" % did_again)
        # pipe off scopes refuse before systemd-run runs
        for scope in ("all", "family:list_dispatch", "item:" + item):
            C.switch(scope, True, "test rescue off", p=cdb)
            argvs.clear()
            did_off, _ = quiet(TC.start_rescue, "/top", ROOT, "check_a.py", item, "c" * 40, False, run=fake_run, log_path=log)
            ok(not argvs and "refused by control" in did_off,
               "pipe off %s refuses rescue before systemd-run: %r %s" % (scope, did_off, argvs))
            C.switch(scope, False, "test rescue on", p=cdb)


def t_tip_check_retries_failed_ticket_commands():
    """A failed spawn, reopen or note never counts as a filed ticket; successful paths still file once."""
    for failing in ("spawn", "live", "note"):
        calls = []

        def cli(*args):
            calls.append(args[0])
            if args[0] == failing:
                return 9, "write failed"
            return (1, "item already exists") if args[0] == "spawn" else (0, "ok")

        failed = False
        try:
            TC.file_fix(cli, "ITEM", "check.py", "red", "PARENT", state=lambda _: "done")
        except TC.TicketNotFiled:
            failed = True
        ok(failed, "failed %s raises TicketNotFiled so the caller retries: %s" % (failing, calls))
        ok(failing != "live" or "note" not in calls, "failed reopen is not hidden by a successful later note: %s" % calls)
    for st in (None, "open", "done"):
        calls = []

        def cli(*args):
            calls.append(args[0])
            return (1, "item already exists") if args[0] == "spawn" and st else (0, "ok")

        filed = TC.file_fix(cli, "ITEM", "check.py", "red", "PARENT", state=lambda _: st)
        wanted = ["spawn"] if st is None else (["spawn", "live", "note"] if st == "done" else ["spawn", "note"])
        ok(filed and calls == wanted, "successful ticket path state=%s files with the required effects: %s" % (st, calls))


def t_tip_check_alone_uses_record_order():
    """No-fit progress chooses the first recorded or edited check, in both the pass and fallback."""
    fresh_root()
    _, clone = tip_fixture()
    write(os.path.join(clone, "check_b.py"), "print('ok')\n")
    write(os.path.join(clone, P.TREE_CHECKS), json.dumps(
        {"checks": [{"test": t, "inputs": ["a.txt"]} for t in ("check_a.py", "check_b.py")]}))
    git(clone, "add", "-A"), git(clone, "commit", "-qm", "second check")
    git(clone, "push", "-q", "origin", "main")
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    write(os.path.join(clone, "check_b.py"), "print('edited and green')\n")
    land(clone, "green", "edit later check and shared input")
    with mock.patch.object(TB, "fit", side_effect=lambda todo, *a, **k: ([], list(todo))):
        reading, _ = run_tip(clone, [])
    ok(reading["ran"] == ["check_b.py"] and reading["left"] == 1 and VP.sha(ROOT) == first,
       "pass runs the edited check first when neither fits: %s" % reading["ran"])

    tree = tempfile.mkdtemp(dir=TMP)
    names = ["check_a.py", "check_b.py"]
    for t in names:
        write(os.path.join(tree, t), "print('ok')")
    cfg = {"checks": [{"test": t} for t in names]}
    rows = {c["test"]: ("tree check", c) for c in cfg["checks"]}
    rec = rec_of({"check_a.py": (20, 0, 1), "check_b.py": (1, 1, 1)})
    state = {"fallback": {"base": "base", "target": "target", "reds": ["check_b.py"]}}
    ran = []

    def run(tree, checks, *a, **k):
        ran.extend(c["test"] for c in checks)
        return {}, set(), []

    with mock.patch.object(P, "full_head_tree", return_value=contextlib.nullcontext(tree)), \
            mock.patch.object(TC, "_selected", return_value=(rows, cfg, None)), \
            mock.patch.object(TC, "_diff", return_value=[]), mock.patch.object(TC, "_run", side_effect=run), \
            mock.patch.object(TB, "fit", side_effect=lambda todo, *a, **k: ([], list(todo))):
        moved = TC._fallback(tree, ROOT, state, {}, time.monotonic() + 100, set(), print, True, rec=rec)
    ok(ran == ["check_b.py"] and not moved and state["fallback"].get("waits"),
       "fallback runs the higher-score check first when neither fits, retaining the other: %s" % ran)


def t_tip_check_reuses_revert_inputs_for_suspects():
    """The suspect search reuses the offer's touched inputs and runs only its required first-parent log."""
    fresh_root()
    _, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    tip = land(clone, "bad", "break for suspect counts")
    actual = TC._suspects
    costs = []

    def suspects(*a, **kw):
        with mock.patch.object(P, "door_inputs", wraps=P.door_inputs) as inputs, \
                mock.patch.object(P, "run", wraps=P.run) as commands:
            got = actual(*a, **kw)
        logs = [c for c in commands.call_args_list if c.args[1] == "log"]
        costs.append((inputs.call_count, len(logs), got))
        return got

    with mock.patch.object(TC, "_suspects", side_effect=suspects), \
            mock.patch.object(TC, "_settle_new_reds", return_value=[]) as settle, \
            mock.patch.object(TC, "_plan_fallback", return_value=False):
        reading, _ = run_tip(clone, [])
    pending = settle.call_args.args[4]["check_a.py"]
    print("MEASURE suspect input reads / git logs / commits: %s" % costs)
    ok(costs == [(0, 1, [tip])] and tip[:12] in pending["revert"] and "a.txt" in pending["why"],
       "new red reuses offer inputs and one chronological log, preserving offer and suspects: %s" % costs)
    row = {"test": "check_a.py", "inputs": ["a.txt"]}
    with mock.patch.object(P, "door_inputs", wraps=P.door_inputs) as inputs, \
            mock.patch.object(P, "run", wraps=P.run) as commands:
        got = actual(clone, first, tip, row, ["a.txt"])
    logs = [c for c in commands.call_args_list if c.args[1] == "log"]
    ok(got == [tip] and inputs.call_count == len(logs) == 1,
       "standalone suspect search computes inputs once and only its useful log: %d %d" % (inputs.call_count, len(logs)))
    write(os.path.join(ROOT, TC.STATE_REL, "state.json"), json.dumps(
        {"tip": tip, "finished": False, "done": ["check_a.py"], "new_reds": {"check_a.py": "red"},
         "ejected": {"check_a.py": {"tip": tip}}}))
    with mock.patch.object(TC, "_suspects", wraps=actual) as searched:
        run_tip(clone, [])
    ok(searched.call_count == 0, "an already-ejected red performs no unused suspect search: %d" % searched.call_count)


def t_tip_check_shares_ledger_reads():
    """Share a ledger snapshot only where no intervening ledger write needs a fresher answer."""
    rf = os.path.join(HERE, "..", "rimflow")
    sys.path.insert(0, rf)
    import model as M
    import incident as INC
    fresh_root()
    top = tempfile.mkdtemp(dir=TMP)
    write(os.path.join(top, "src", "RimMandrake", "Utils", "ops_watch_rules.json"),
          json.dumps({"alarm": {"parent": "PARENT"}}))
    names = ["check_%s.py" % n for n in ("a", "b", "c")]
    world = types.SimpleNamespace(items={TC.fix_item(t): types.SimpleNamespace(
        state="done", closed_sha="closed", built_sha=None) for t in names})
    env = dict(os.environ)
    env.pop("RM_UNDER_SELFTEST", None)
    with mock.patch.dict(os.environ, env, clear=True), \
            mock.patch.object(P, "holds_the_door", return_value=True), \
            mock.patch.object(P, "kept_root", return_value=ROOT), \
            mock.patch.object(M, "read", return_value=[]), mock.patch.object(M, "replay", return_value=world) as replays, \
            mock.patch.object(TC, "_strict_ancestor", return_value=False) as ancestry, \
            mock.patch.object(INC, "signal") as signal, \
            mock.patch.object(TC.subprocess, "run", return_value=types.SimpleNamespace(returncode=0, stdout="ok", stderr="")) as cli:
        TC.alarm(top, names[0], "red", None, tip="tip")
        print("MEASURE alarm/ticket ledger replays=%d ancestry checks=%d" % (replays.call_count, ancestry.call_count))
        ok(replays.call_count == 1 and ancestry.call_count == 1 and signal.call_count == 1 and cli.call_count == 1,
           "alarm shares the ticket record and stale decision while signaling and filing: %d %d" %
           (replays.call_count, ancestry.call_count))
        replays.reset_mock()
        state = {"new_reds": dict.fromkeys(names, "red"), "alarmed": {t: TC.fix_item(t) for t in names}}
        starts = []
        with mock.patch.object(VP, "sha", return_value="base"):
            TC._rescue_held(top, ROOT, state, "tip", print, lambda *a, **k: starts.append(a), tip="tip")
        print("MEASURE three held reds ledger replays=%d rescue starts=%d" % (replays.call_count, len(starts)))
        ok(replays.call_count == 1 and len(starts) == 3, "three held reds share one ledger read and all start rescue")
        replays.reset_mock()
        pending = {t: {"out": "red", "why": "red", "revert": None} for t in names}
        alarms = []
        with mock.patch.object(TC, "_red_at", return_value=False), \
                mock.patch.object(TC, "_eject_new_reds", return_value=set()):
            new = TC._settle_new_reds(top, ROOT, state, {"revert": {}, "unrecorded": [], "red_on_main": []},
                                       pending, {t: ("tree check", {"test": t}) for t in names}, "base", "tip", print,
                                       lambda *a, **k: alarms.append(a), lambda *a, **k: True)
        print("MEASURE three pre-ejection stale checks ledger replays=%d alarms=%d" % (replays.call_count, len(alarms)))
        ok(replays.call_count == 1 and len(new) == len(alarms) == 3,
           "pre-ejection stale checks share one ledger read and preserve all new-red alarms")
        # Reading once must not keep unrelated ledger items alive through incident and CLI effects.
        class Surplus:
            pass

        refs, retained = [], []

        def snapshot(_events):
            unused = Surplus()
            refs.append(weakref.ref(unused))
            return types.SimpleNamespace(items={TC.fix_item(names[0]): types.SimpleNamespace(
                state="done", closed_sha="closed", built_sha=None), "UNRELATED": unused})

        with mock.patch.object(M, "replay", side_effect=snapshot), \
                mock.patch.object(INC, "signal", side_effect=lambda *a: retained.append(refs[-1]() is not None)):
            TC.alarm(top, names[0], "red", None, tip="tip")
        print("MEASURE unrelated ledger item retained during incident signal: %s" % retained)
        ok(retained == [False], "one-item alarm releases unrequested ledger objects before external effects")


def t_tip_check_fallback_single_check_keeps_deadline():
    """A fitted singleton keeps its deadline; only a forced first-in-run attempt runs past it."""
    fresh_root()
    tree = tempfile.mkdtemp(dir=TMP)
    write(os.path.join(tree, "check.py"), "print('ok')")
    row = {"test": "check.py"}
    rec = rec_of({"check.py": (1, 1, 1.0)})
    for forced in (False, True):
        state = {"fallback": {"base": "base", "target": "target", "reds": ["check.py"]}}
        calls = []

        def run(tree, checks, what, cap, deadline, estimate, **kw):
            calls.append((deadline, estimate("check.py") if estimate else None))
            return {}, set(), []

        with mock.patch.object(P, "full_head_tree", return_value=contextlib.nullcontext(tree)), \
                mock.patch.object(TC, "_selected", return_value=({"check.py": ("tree check", row)},
                                                                {"checks": [row]}, None)), \
                mock.patch.object(TC, "_diff", return_value=[]), mock.patch.object(TC, "_run", side_effect=run), \
                mock.patch.object(TB, "fit", return_value=([], ["check.py"]) if forced else (["check.py"], [])), \
                mock.patch.object(TC.time, "monotonic", return_value=0.0):
            moved = TC._fallback(tree, ROOT, state, {}, 10.0, set(), print, forced, rec=rec)
        wanted = (None, None) if forced else (10.0, 1.0)
        ok(calls == [wanted] and moved, "fallback singleton forced=%s preserves scheduling bounds: %s" % (forced, calls))


def t_tip_check_skips_redundant_fix_first():
    """A finished pass with no saved fallback target already reads newest in its ordinary pass."""
    fresh_root()
    _, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    tip = land(clone, "still good", "next ordinary pass")
    write(os.path.join(ROOT, TC.STATE_REL, "state.json"), json.dumps(
        {"tip": first, "finished": True, "new_reds": {"check_a.py": "old red"},
         "fallback": {"base": first, "target": None, "reds": ["check_a.py"]}}))
    with mock.patch.object(TC, "_read_fix_first", wraps=TC._read_fix_first) as probes:
        reading, _ = run_tip(clone, [])
    print("MEASURE fix-first probes without a pin or fallback target: %d" % probes.call_count)
    ok(probes.call_count == 0 and reading["moved"] and reading["tip"] == tip and VP.sha(ROOT) == tip,
       "ordinary newest pass advances without an extra fix-first checkout: %d" % probes.call_count)


def t_tip_check_fallback_uses_landing_selection():
    """The fallback obeys the landing's nightly-only and EVER RED OR CHEAP rules."""
    fresh_root()
    tree = tempfile.mkdtemp(dir=TMP)
    names = ["cheap.py", "slow.py", "night.py"]
    for t in names:
        write(os.path.join(tree, t), "print('ok')")
    cfg = {"checks": [{"test": t, **({"nightly_only": True} if t == "night.py" else {})} for t in names]}
    rows = {c["test"]: ("tree check", c) for c in cfg["checks"] if not c.get("nightly_only")}
    rec = rec_of({"cheap.py": (1, 1, 1), "slow.py": (20, 0, 30)})
    for enabled in (True, False):
        state = {"alarmed": {"night.py": "item"},
                 "fallback": {"base": "base", "target": "target", "reds": ["cheap.py"]}}
        ran = []

        def run(tree, checks, *a, **k):
            ran.extend(c["test"] for c in checks)
            return {}, set(), []

        with mock.patch.object(P, "full_head_tree", return_value=contextlib.nullcontext(tree)), \
                mock.patch.object(TC, "_selected", side_effect=lambda *a: (dict(rows), cfg, None)), \
                mock.patch.object(TC, "_diff", return_value=[]), mock.patch.object(TC, "_run", side_effect=run), \
                mock.patch.object(TB, "setting", return_value=(enabled, "fixture")):
            moved = TC._fallback(tree, ROOT, state, {}, time.monotonic() + 100, set(), print, False, rec=rec)
        wanted = {"cheap.py"} if enabled else {"cheap.py", "slow.py"}
        print("MEASURE fallback selection setting=%s: %s" % (enabled, ran))
        ok(set(ran) == wanted and moved, "fallback runs the landing's selection, never nightly-only: %s" % ran)
        if enabled:
            deferred = TB.read_landing_left(ROOT)[0].get("tests", {})
            ok("slow.py" in deferred, "fallback records the slow green check for the nightly: %s" % deferred)


def t_tip_check_refreshes_timing_after_append():
    """Fallback scheduling after this pass's timing append uses the newly measured median."""
    fresh_root()
    _, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    target = land(clone, "safe", "safe commit before break")
    land(clone, "bad", "break after the safe commit")
    write(os.path.join(ROOT, TB.TIP_RECORD_REL), json.dumps(
        {"checks": [{"test": "check_a.py", "s": 1.0, "rc": 0}], "new_reds": []}) + "\n")
    fallback_estimates = []

    def run(tree, checks, what, cap, deadline, estimate=None, **kw):
        value = read(os.path.join(tree, "a.txt")).strip()
        if value == "safe" and deadline is not None:
            fallback_estimates.append(estimate("check_a.py") if estimate else None)
        bad = value == "bad"
        return ({"check_a.py": "FAIL bad"} if bad else {}), set(), [
            {"test": c["test"], "s": 9.0, "rc": int(bad)} for c in checks]

    with mock.patch.object(TC, "_run", side_effect=run):
        reading, _ = run_tip(clone, [])
    ok(fallback_estimates == [9.0] and VP.sha(ROOT) == target and reading.get("fallback", {}).get("moved"),
       "fallback observes the appended median, then verifies the safe prefix: %s" % fallback_estimates)


def t_tip_check_reads_timing_record_once():
    """One unchanged timing snapshot serves selection, scheduling and every fallback target of a pass."""
    fresh_root()
    _, clone = tip_fixture()
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    tip = land(clone, "green", "timing record read count")
    with mock.patch.object(TB, "setting", return_value=(True, "fixture")), \
            mock.patch.object(TB, "record", wraps=TB.record) as reads:
        reading, _ = run_tip(clone, [])
    print("MEASURE timing snapshots for one green pass: %d" % reads.call_count)
    ok(reads.call_count == 1 and reading["moved"] and VP.sha(ROOT) == tip,
       "one green pass reads timing history once and still advances: %d" % reads.call_count)

    trees = {rev: tempfile.mkdtemp(dir=TMP) for rev in ("one", "two")}
    for tree in trees.values():
        write(os.path.join(tree, "check_a.py"), "print('ok')")
    rows = {"check_a.py": ("tree check", {"test": "check_a.py"})}
    rec = rec_of({"check_a.py": (1, 1, 1.0)})
    state = {"fallback": {"base": "base", "target": "one", "reds": ["check_a.py"]}}

    def run(tree, checks, *a, **k):
        return ({"check_a.py": "FAIL one"} if tree == trees["one"] else {}), set(), []

    with mock.patch.object(P, "full_head_tree", side_effect=lambda top, rev, **k: contextlib.nullcontext(trees[rev])), \
            mock.patch.object(TC, "_selected", return_value=(rows, {"checks": [rows["check_a.py"][1]]}, None)), \
            mock.patch.object(TC, "_diff", return_value=[]), mock.patch.object(TC, "_suspects", return_value=["break"]), \
            mock.patch.object(TC, "_find_break", return_value="break"), \
            mock.patch.object(TC, "_parent", return_value=("two", None)), \
            mock.patch.object(TC, "_run", side_effect=run), mock.patch.object(TB, "record", return_value=rec) as reads:
        moved = TC._fallback(clone, ROOT, state, {}, time.monotonic() + 100, set(), print, False)
    print("MEASURE timing snapshots for two fallback targets: %d" % reads.call_count)
    ok(reads.call_count == 1 and moved and VP.sha(ROOT) == "two",
       "stepping a red target back reuses its record and moves to the green target: %d" % reads.call_count)


def t_tip_check_ejected_red_starts_no_rescue():
    """An earlier hold's alarm must not launch a rescue after the red was ejected on this tip."""
    t = "check_a.py"
    state = {"new_reds": {t: "red"}, "alarmed": {t: TC.fix_item(t)},
             "ejected": {t: {"tip": "tip"}}, "rescue": {t: {"pointer": "base"}}}
    started = []
    with mock.patch.object(VP, "sha", return_value="base"):
        TC._rescue_held("/fixture", ROOT, state, "tip", print,
                        lambda *a, **k: started.append(a), tip="tip")
    ok(not started and not state["rescue"], "ejected red removes the saved rescue and starts none: %s" % started)
    started.clear()
    # A later regression remains eligible for rescue: the old ejection is not a permanent exemption.
    with mock.patch.object(VP, "sha", return_value="base"):
        TC._rescue_held("/fixture", ROOT, state, "later", print,
                        lambda *a, **k: started.append(a), tip="later")
    ok(len(started) == 1, "a red on a later tip still starts its rescue")


def t_tip_check_runs_under_the_door_bypass():
    fresh_root()
    origin, clone = tip_fixture()
    VP.write(git(clone, "rev-parse", "HEAD"), ROOT)
    tip = land(clone, "good again", "a change the door skipped")
    with mock.patch.dict(os.environ, {"RM_PUBLISH_SKIP_TREE_CHECKS": "the owner's bypass",
                                      "RM_PUBLISH_SKIP_PIPELINE_CHECKS": "the owner's bypass"}):
        reading, out = run_tip(clone, [])
    ok(reading["ran"] == ["check_a.py"] and reading["moved"], "the door's bypass does not empty the tip check: %s %s"
       % (reading["ran"], out[-300:]))
    # RM_PUBLISH_MEASURE_PAST_BYPASS makes one publish run its checks past both env and host-file bypasses
    bypass_file = os.path.join(TMP, "publish_bypass")
    write(bypass_file, "host bypass reason\n")
    with mock.patch.object(P, "DOOR_BYPASS_FILE", bypass_file):
        with mock.patch.dict(os.environ, {"RM_PUBLISH_SKIP_TREE_CHECKS": "env bypass"}, clear=False):
            os.environ.pop(P.MEASURE_PAST_BYPASS, None)
            ok(P.door_bypass("RM_PUBLISH_SKIP_TREE_CHECKS", HERE) == "env bypass", "env bypass active without measure var")
            os.environ[P.MEASURE_PAST_BYPASS] = "measure three publishes"
            ok(P.door_bypass("RM_PUBLISH_SKIP_TREE_CHECKS", HERE) == "", "measure var runs checks past env bypass")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("RM_PUBLISH_SKIP_TREE_CHECKS", None)
            os.environ.pop(P.MEASURE_PAST_BYPASS, None)
            ok("host bypass reason" in P.door_bypass("RM_PUBLISH_SKIP_TREE_CHECKS", HERE), "host bypass active without measure var")
            os.environ[P.MEASURE_PAST_BYPASS] = "measure three publishes"
            ok(P.door_bypass("RM_PUBLISH_SKIP_TREE_CHECKS", HERE) == "", "measure var runs checks past host bypass file")


def t_tip_check_red_holds_the_pointer():
    fresh_root()
    origin, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    bad = land(clone, "bad", "a change that breaks the check")
    alarms = []
    reading, out = run_tip(clone, alarms)
    ok(VP.sha(ROOT) == first and not reading["moved"], "a new red holds the pointer: %s" % out[-300:])
    ok(alarms and alarms[0][0] == "check_a.py", "the alarm names the check: %s" % alarms)
    ok(alarms and alarms[0][2] and bad[:12] in alarms[0][2], "the revert offer names the bad commit: %s" % alarms)
    ok(TC.fix_item("check_a.py") == TC.fix_item("check_a.py") and TC.fix_item("check_a.py").startswith(TC.FIX_PREFIX),
       "the fix ticket has one fixed name per check")
    land(clone, "good", "the fix")
    reading, out = run_tip(clone, alarms)
    ok(reading["moved"], "the fix lets the pointer move: %s" % out[-300:])


def t_tip_check_reopens_a_closed_fix_ticket():
    """tip_check_red_holds_the_pointer: a red whose fix ticket is closed reopens that ticket; a note alone on a done
    item reached no worker (restart.md 4008 chars noted 17 times on the done RIMMANDRAKE_FIX_TIP_CHECK_RED_691F2E98,
    2026-12-08)."""
    for state, want in (("done", ["spawn", "live", "note"]), ("ready", ["spawn", "note"]),
                        ("dropped", ["spawn", "note"])):
        calls = []

        def cli(*argv):
            calls.append(argv[0])
            return (1, "item already exists") if argv[0] == "spawn" else (0, "ok")
        TC.file_fix(cli, "RIMMANDRAKE_FIX_TIP_CHECK_RED_X", "check_a.py", "red on the tip", "PARENT",
                    state=lambda iid, s=state: s, say=lambda *_: None)
        ok(calls == want, "fix ticket %s: %s, want %s" % (state, calls, want))
    calls = []
    TC.file_fix(lambda *a: (calls.append(a[0]) or (0, "filed")), "RIMMANDRAKE_FIX_TIP_CHECK_RED_X", "check_a.py",
                "red on the tip", "PARENT", state=lambda iid: None, say=lambda *_: None)
    ok(calls == ["spawn"], "a new red files the ticket once: %s" % calls)


def t_tip_check_does_not_reopen_for_stale_tip():
    """tip_check_does_not_reopen_for_stale_tip: a pinned pass on an older tip that predates a closed ticket's fix commit
    still holds the pointer, but never reopens the closed ticket, notes it, signals an incident or launches a rescue
    (2026-12-09: RIMMANDRAKE_FIX_TIP_CHECK_RED_B55B68BB closed at 55d87e21cece, then pinned pass at 03486f5b2f0a
    reopened it as outage 3). A red AT or AFTER the closing commit (including a 12-char short closed_sha) or on a
    no-code close still reopens."""
    rf = os.path.join(HERE, "..", "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import incident as INC
    import model as M

    item = TC.fix_item("check_a.py")

    def setup_repo():
        fresh_root()
        _, clone = tip_fixture()
        write(os.path.join(clone, "check_b.py"), "print('ok')\n")
        write(os.path.join(clone, P.TREE_CHECKS), json.dumps(
            {"checks": [{"test": t, "inputs": ["a.txt"]} for t in ("check_a.py", "check_b.py")]}))
        write(os.path.join(clone, "src", "RimMandrake", "Utils", "ops_watch_rules.json"),
              json.dumps({"alarm": {"parent": "PARENT"}}))
        git(clone, "add", "-A")
        git(clone, "commit", "-qm", "add second check and alarm parent")
        git(clone, "push", "-q", "origin", "main")
        first = git(clone, "rev-parse", "HEAD")
        VP.write(first, ROOT)
        return clone, first

    def run_real_tip(clone, item_rec, refresh=None, fit_override=None):
        signals, cli_calls, rescues = [], [], []
        real_run = subprocess.run

        def fake_subproc(argv, *a, **k):
            if len(argv) >= 2 and str(argv[1]).endswith("cli.py"):
                verb = argv[2]
                cli_calls.append(verb)
                if verb == "spawn":
                    return types.SimpleNamespace(returncode=1, stdout="", stderr="item already exists\n")
                return types.SimpleNamespace(returncode=0, stdout="ok\n", stderr="")
            return real_run(argv, *a, **k)

        env = dict(os.environ, PUBLISH_RM_ROOT=ROOT, PUBLISH_TIMING_LOG=os.path.join(TMP, "stale_tip_timing.jsonl"))
        env.pop("RM_UNDER_SELFTEST", None)
        fake_world = types.SimpleNamespace(items={item: item_rec} if item_rec is not None else {})
        stack = contextlib.ExitStack()
        with stack:
            stack.enter_context(mock.patch.dict(os.environ, env, clear=True))
            stack.enter_context(mock.patch.object(P, "full_head_tree",
                                                  side_effect=lambda top, rev, **k: _checkout(top, rev)))
            stack.enter_context(mock.patch.object(P, "RM_ROOT", ROOT))
            stack.enter_context(mock.patch.object(P, "holds_the_door", return_value=True))
            stack.enter_context(mock.patch.object(P, "kept_root", return_value=ROOT))
            stack.enter_context(mock.patch.object(P, "refresh_reds", return_value=refresh or {}))
            stack.enter_context(mock.patch.object(INC, "signal",
                                                  side_effect=lambda cfg, subj, text, ts: signals.append((subj, text))))
            stack.enter_context(mock.patch.object(M, "read", return_value=[]))
            stack.enter_context(mock.patch.object(M, "replay", return_value=fake_world))
            stack.enter_context(mock.patch.object(TC.subprocess, "run", side_effect=fake_subproc))
            if fit_override is not None:
                stack.enter_context(mock.patch.object(TC.TB, "fit", side_effect=fit_override))
            ejections = stack.enter_context(mock.patch.object(TC, "_eject_new_reds", wraps=TC._eject_new_reds))
            reading, out = quiet(TC.check, clone, root=ROOT, eject_hooks=HOLD,
                                 rescue_fn=lambda *a, **k: rescues.append(a))
            reading["ejection_attempts"] = ejections.call_count
        return reading, out, signals, cli_calls, rescues

    # 1. Exact incident: pinned pass at bad_pinned (strict ancestor of fix_sha) finishes after fix_sha closed the ticket.
    clone, first = setup_repo()
    bad_pinned = land(clone, "bad", "break check_a")
    r1, _, _, _, _ = run_real_tip(
        clone, None,
        fit_override=lambda todo, *a, **k: (["check_b.py"], [t for t in todo if t != "check_b.py"]))
    ok(r1["tip"] == bad_pinned and r1["ran"] == ["check_b.py"], "pass pins bad_pinned after check_b: %s" % r1)
    fix_sha = land(clone, "good", "fix check_a")
    closed_item = types.SimpleNamespace(state="done", closed_sha=fix_sha, built_sha=None)
    r2, out2, sigs2, calls2, rescues2 = run_real_tip(clone, closed_item)
    ok(r2["tip"] == bad_pinned and r2["newest"] == fix_sha, "second run finishes pinned bad_pinned: %s" % r2)
    ok(VP.sha(ROOT) == first and not r2["moved"], "stale red still holds the pointer at first: %s" % VP.sha(ROOT))
    ok("live" not in calls2 and "note" not in calls2,
       "stale pinned red before closing fix does not reopen or note the closed ticket: %s" % calls2)
    ok(not sigs2, "stale pinned red before closing fix signals no new incident: %s" % sigs2)
    ok(not rescues2, "stale pinned red before closing fix starts no rescue: %s" % rescues2)
    ok(r2["ejection_attempts"] == 0, "stale pinned red performs no ejection search: %s" % r2)
    st = json.load(open(os.path.join(ROOT, TC.STATE_REL, "state.json")))
    ok(not st.get("alarmed"), "stale pinned red leaves no alarm to clear on the closed ticket: %s" % st)
    ok("skipped" in out2 and bad_pinned[:12] in out2 and fix_sha[:12] in out2,
       "skip message names both stale tip and closing fix: %s" % out2[-400:])
    # Next pass moves to newest (fix_sha), runs check_a green and advances the pointer.
    r3, _, sigs3, _, _ = run_real_tip(clone, closed_item)
    ok(r3["tip"] == fix_sha and r3["moved"] and VP.sha(ROOT) == fix_sha and not sigs3,
       "after pinned pass ends, next run verifies fix_sha green and moves pointer: %s" % r3)

    # 2. Known red_on_main path on a stale pinned tip also skips reopening the closed ticket.
    clone, first = setup_repo()
    bad_pinned = land(clone, "bad", "break check_a")
    run_real_tip(clone, None,
                 fit_override=lambda todo, *a, **k: (["check_b.py"], [t for t in todo if t != "check_b.py"]))
    fix_sha = land(clone, "good", "fix check_a")
    closed_short = types.SimpleNamespace(state="done", closed_sha=fix_sha[:12], built_sha=None)
    _, _, _, calls_m, _ = run_real_tip(clone, closed_short, refresh={"check_a.py": "red"})
    ok("live" not in calls_m and "note" not in calls_m,
       "known red_on_main on stale pinned tip before short closed_sha does not reopen: %s" % calls_m)

    # 3. STAYS GREEN: a red AT the closing commit itself (even with a 12-char short closed_sha) MUST reopen.
    clone, first = setup_repo()
    bad_fix = land(clone, "bad", "supposed fix still red")
    still_bad_item = types.SimpleNamespace(state="done", closed_sha=bad_fix[:12], built_sha=None)
    _, _, sigs_same, calls_same, rescues_same = run_real_tip(clone, still_bad_item)
    ok("live" in calls_same and "note" in calls_same and bool(sigs_same) and bool(rescues_same),
       "red AT the closing commit (12-char closed_sha) still reopens, signals and rescues: %s %s %s"
       % (calls_same, sigs_same, rescues_same))

    # 4. STAYS GREEN: a regression AFTER the closing commit MUST reopen.
    clone, first = setup_repo()
    fix_sha = land(clone, "still good", "real fix")
    VP.write(fix_sha, ROOT)
    land(clone, "bad", "later regression")
    after_item = types.SimpleNamespace(state="done", closed_sha=fix_sha, built_sha=None)
    _, _, sigs_after, calls_after, rescues_after = run_real_tip(clone, after_item)
    ok("live" in calls_after and "note" in calls_after and bool(sigs_after) and bool(rescues_after),
       "regression AFTER the closing commit still reopens, signals and rescues: %s %s %s"
       % (calls_after, sigs_after, rescues_after))

    # 5. STAYS GREEN: a closed ticket with no closed_sha (no-code close) fails safe and still reopens.
    clone, first = setup_repo()
    land(clone, "bad", "break after no-code close")
    nocode_item = types.SimpleNamespace(state="done", closed_sha=None, built_sha=None)
    _, _, sigs_nc, calls_nc, _ = run_real_tip(clone, nocode_item)
    ok("live" in calls_nc and "note" in calls_nc and bool(sigs_nc),
       "closed ticket with no closed_sha fails safe and still reopens: %s %s" % (calls_nc, sigs_nc))


def t_tip_check_accepts_green_solo_rerun():
    fresh_root()
    _, clone = tip_fixture()
    first = git(clone, "rev-parse", "HEAD")
    VP.write(first, ROOT)
    runs = os.path.join(ROOT, "flaky-runs")
    write(os.path.join(clone, "check_a.py"),
          "from pathlib import Path\n"
          "runs = Path(%r)\n"
          "first = not runs.exists()\n"
          "with runs.open('a') as f:\n"
          "    f.write('run\\n')\n"
          "print('FAIL first invocation' if first else 'ok')\n"
          "raise SystemExit(int(first))\n" % runs)
    tip = land(clone, "changed input", "check fails once")
    state_path = os.path.join(ROOT, TC.STATE_REL, "state.json")
    write(state_path, json.dumps({"tip": tip, "finished": False, "new_reds": {"check_a.py": "old red"},
                                  "reds_on_main": {"check_a.py": "old red"},
                                  "ejected": {"check_a.py": {"tip": first}},
                                  "alarmed": {"check_a.py": TC.fix_item("check_a.py")}}))
    alarms, cleared = [], []
    with mock.patch.object(TC, "clear", side_effect=lambda top, t, *a, **k: cleared.append(t)), \
            mock.patch.object(TC, "_plan_fallback", return_value=False):
        _, out = run_tip(clone, alarms)
    state = json.load(open(state_path))
    ok(cleared == ["check_a.py"] and all("check_a.py" not in state.get(k, {})
       for k in ("alarmed", "reds_on_main", "new_reds", "ejected")),
       "solo green clears the ticket once and removes every red marker: %s %s" % (cleared, state))
    ok(read(runs).splitlines() == ["run", "run"] and VP.sha(ROOT) == tip and not alarms,
       "a red that passes its solo rerun advances the pointer without an alarm: %s %s" % (alarms, out[-400:]))


# ---- the runner clone --------------------------------------------------------------------------------------------

def runner_fixture():
    base = tempfile.mkdtemp(dir=TMP, prefix="runner_")
    origin, work, runner = (os.path.join(base, n) for n in ("origin.git", "work", "runner"))
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True)
    subprocess.run(["git", "clone", "-q", origin, work], check=True, capture_output=True)
    for d in (work,):
        git(d, "config", "user.email", "t@t"), git(d, "config", "user.name", "t")
    git(work, "checkout", "-q", "-b", "main")
    write(os.path.join(work, "src/RimMandrake/Utils/tool.py"), "v1\n", 0o755)
    write(os.path.join(work, "src/RimMandrake/Utils/old.py"), "old\n")
    write(os.path.join(work, "infrastructure/state/data.txt"), "d1\n")
    git(work, "add", "-A"), git(work, "commit", "-qm", "v1"), git(work, "push", "-q", "origin", "main")
    v1 = git(work, "rev-parse", "HEAD")
    subprocess.run(["git", "clone", "-q", origin, runner], check=True, capture_output=True)
    git(runner, "config", "user.email", "t@t"), git(runner, "config", "user.name", "t")
    write(os.path.join(work, "src/RimMandrake/Utils/tool.py"), "v2\n", 0o755)
    os.remove(os.path.join(work, "src/RimMandrake/Utils/old.py"))
    write(os.path.join(work, "src/RimMandrake/Utils/new.py"), "new\n")
    write(os.path.join(work, "infrastructure/state/data.txt"), "d2\n")
    git(work, "add", "-A"), git(work, "commit", "-qm", "v2"), git(work, "push", "-q", "origin", "main")
    return origin, work, runner, v1


def read(path):
    with open(path) as f:
        return f.read()


def t_runner_clone_runs_verified_code():
    fresh_root()
    origin, work, runner, v1 = runner_fixture()
    VP.write(v1, ROOT)
    git(runner, "pull", "-q", "--ff-only", "origin", "main")
    n, why = quiet(VP.lay, runner, ROOT)[0]
    ok(why is None and n == 3, "three code paths overlaid (changed, deleted, and added): %s %s" % (n, why))
    ok(read(os.path.join(runner, "src/RimMandrake/Utils/tool.py")) == "v1\n", "the changed code holds the pointer's bytes")
    ok(os.access(os.path.join(runner, "src/RimMandrake/Utils/tool.py"), os.X_OK), "the pointer's mode is kept")
    ok(read(os.path.join(runner, "src/RimMandrake/Utils/old.py")) == "old\n", "code HEAD deleted is written back")
    ok(read(os.path.join(runner, "infrastructure/state/data.txt")) == "d2\n", "data stays the newest")
    ok(not os.path.exists(os.path.join(runner, "src/RimMandrake/Utils/new.py")), "code the pointer lacks is hidden until verified")
    import ops_clocks
    ok(ops_clocks.deploy_dirty(runner) == [], "the overlay is not a local edit of the deploy: %s" % ops_clocks.deploy_dirty(runner))
    write(os.path.join(runner, "src/RimMandrake/Utils/new.py"), "hand\n")
    ok(len(ops_clocks.deploy_dirty(runner)) == 1, "a hand edit beside the overlay is still a local edit")
    os.remove(os.path.join(runner, "src/RimMandrake/Utils/new.py"))
    kept = quiet(VP.give_back, runner)[0]
    ok(kept == [] and read(os.path.join(runner, "src/RimMandrake/Utils/tool.py")) == "v2\n"
       and read(os.path.join(runner, "src/RimMandrake/Utils/new.py")) == "new\n" and not os.path.exists(
        os.path.join(runner, "src/RimMandrake/Utils/old.py")), "give_back returns HEAD's bytes")
    ok(git(runner, "status", "--porcelain") == "", "after give_back the clone is clean: %r" % git(runner, "status", "--porcelain"))
    quiet(VP.lay, runner, ROOT)
    write(os.path.join(runner, "src/RimMandrake/Utils/tool.py"), "hand\n")
    write(os.path.join(runner, "src/RimMandrake/Utils/new.py"), "hand-new\n")
    kept = quiet(VP.give_back, runner)[0]
    ok(kept == ["src/RimMandrake/Utils/new.py", "src/RimMandrake/Utils/tool.py"]
       and read(os.path.join(runner, "src/RimMandrake/Utils/tool.py")) == "hand\n"
       and read(os.path.join(runner, "src/RimMandrake/Utils/new.py")) == "hand-new\n",
       "a hand edit is never overwritten: %s" % kept)


def t_runner_code_ref_reads_overlay_pointer():
    fresh_root()
    origin, work, runner, v1 = runner_fixture()
    git(runner, "pull", "-q", "--ff-only", "origin", "main")
    v2 = git(runner, "rev-parse", "HEAD")
    # Non-runner clone runs HEAD's code.
    got = VP.running_code_ref(work)
    ok(got.ok and got.value == "HEAD", "non-runner clone reports HEAD: %r" % (got,))
    git(runner, "config", VP.MARK_KEY, "true")
    # Runner clone before any overlay is laid runs HEAD's code.
    got = VP.running_code_ref(runner)
    ok(got.ok and got.value == "HEAD", "runner clone with no overlay reports HEAD: %r" % (got,))
    # Runner clone with overlay at v1 while HEAD is v2 reports v1.
    VP.write(v1, ROOT)
    quiet(VP.lay, runner, ROOT)
    got = VP.running_code_ref(runner)
    ok(got.ok and got.value == v1, "runner clone with v1 overlay over v2 HEAD reports v1: %r" % (got,))
    # Data-only commit v3 on top of v2: with pointer moved to v2, paths is empty and head matches, so HEAD runs.
    write(os.path.join(work, "infrastructure/state/data.txt"), "d3\n")
    git(work, "add", "infrastructure/state/data.txt")
    git(work, "commit", "-qm", "data only")
    git(work, "push", "-q", "origin", "main")
    git(runner, "pull", "-q", "--ff-only", "origin", "main")
    v3 = git(runner, "rev-parse", "HEAD")
    # Before re-laying overlay, overlay head (v2) != current HEAD (v3), so ref stays v1.
    got = VP.running_code_ref(runner)
    ok(got.ok and got.value == v1, "un-synced overlay head keeps pointer v1: %r" % (got,))
    VP.write(v2, ROOT)
    quiet(VP.lay, runner, ROOT)
    got = VP.running_code_ref(runner)
    ok(got.ok and got.value == "HEAD", "pointer v2 with only data commit v3 ahead (0 overlaid paths) reports HEAD: %r" % (got,))
    # Overlay record with empty paths but stale head (HEAD moved past code commit without apply) still reports pointer.
    ov = os.path.join(runner, ".git", VP.OVERLAY_FILE)
    write(ov, json.dumps({"pointer": v1, "head": v1, "at": "", "paths": {}}))
    got = VP.running_code_ref(runner)
    ok(got.ok and got.value == v1, "stale overlay head with empty paths keeps pointer v1: %r" % (got,))
    # Corrupt overlay record in a runner clone returns could_not_look.
    write(ov, "{corrupt\n")
    got = VP.running_code_ref(runner)
    ok(not got.ok and got.kind == "could_not_look", "corrupt overlay record returns could_not_look: %r" % (got,))
    os.remove(ov)
    # HEAD behind pointer (empty overlay) reports HEAD.
    git(runner, "reset", "-q", "--hard", v1)
    VP.write(v3, ROOT)
    quiet(VP.lay, runner, ROOT)
    got = VP.running_code_ref(runner)
    ok(got.ok and got.value == "HEAD", "HEAD behind pointer reports HEAD: %r" % (got,))


def t_runner_clone_leaves_mod_code_at_head():
    """A mod's own folder is the mod's build, never the pipeline's code: the overlay leaves it at HEAD's bytes, so every
    clone hashes a mod's deciders alike. RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_EIGHT: the dispatch clone
    held FlowWorks' selftests at the pointer's bytes, its certificate refused 43 bars as stale stamps that every other
    clone certified, and the zero-token rerun (in a pool clone at HEAD) could never clear them (2026-12-06)."""
    fresh_root()
    origin, work, runner, v1 = runner_fixture()
    mod, pipe, other = ("src/RimMandrake/FlowWorks/selftest_x.py", "src/RimMandrake/rimflow/tick.py",
                        "src/RimStarWars/Mod/tool.py")
    for rel in (mod, pipe, other):
        write(os.path.join(work, rel), "p\n")
    git(work, "add", "-A"), git(work, "commit", "-qm", "pointer"), git(work, "push", "-q", "origin", "main")
    pointer = git(work, "rev-parse", "HEAD")
    for rel in (mod, pipe, other):
        write(os.path.join(work, rel), "h\n")
    git(work, "add", "-A"), git(work, "commit", "-qm", "head"), git(work, "push", "-q", "origin", "main")
    VP.write(pointer, ROOT)
    git(runner, "pull", "-q", "--ff-only", "origin", "main")
    ok(VP.is_code(pipe) and VP.is_code("src/RimMandrake/Utils/x.py") and VP.is_code(".claude/hooks/x.py")
       and not VP.is_code(mod) and not VP.is_code(other), "a mod's folder is no pipeline code")
    # a clone laid by the older rule holds the mod's bytes at the pointer; the next lay gives them back to HEAD
    old_rule = VP.is_code
    VP.is_code = lambda p: p.startswith(VP.CODE_DIRS) and p.endswith(VP.CODE_SUFFIXES)
    try:
        quiet(VP.lay, runner, ROOT)
    finally:
        VP.is_code = old_rule
    ok(read(os.path.join(runner, mod)) == "p\n", "fixture: the older rule held the mod's file at the pointer")
    n, why = quiet(VP.lay, runner, ROOT)[0]
    ok(why is None and read(os.path.join(runner, pipe)) == "p\n", "the pipeline's code holds the pointer's bytes")
    ok(read(os.path.join(runner, mod)) == "h\n" and read(os.path.join(runner, other)) == "h\n",
       "a mod's code holds HEAD's bytes, so its certificate reads as in every clone: %r %r" % (
           read(os.path.join(runner, mod)), read(os.path.join(runner, other))))
    ok(mod not in VP.laid_paths(runner), "the overlay record no longer owns the mod's file")


def _parked(runner, rel):
    """-> the bytes of each parked copy of `rel` under the runner's git dir (rm-dirty-parked-hand-*)."""
    gd = os.path.join(runner, ".git")
    return [read(os.path.join(gd, d, rel)) for d in sorted(os.listdir(gd))
            if d.startswith(VP.HAND_PARK) and os.path.isfile(os.path.join(gd, d, rel))]


def t_runner_clone_parks_a_hand_path():
    # The incident of 2026-12-05 22:32 to 23:47 PST (RIMMANDRAKE_REPAIR_RUNNER_HAND_PATH_FROZE_TICK): the dispatch clone
    # held form_fault.py at bytes no commit had, while maturation_dispatch.py moved on to call a name those bytes lacked.
    fresh_root()
    _, work, runner, _ = runner_fixture()
    git(runner, "config", VP.MARK_KEY, "true")
    import seat_sync

    def land(files, msg):
        for rel, text in files.items():
            write(os.path.join(work, rel), text)
        git(work, "add", "-A"), git(work, "commit", "-qm", msg), git(work, "push", "-q", "origin", "main")
        return git(work, "rev-parse", "HEAD")

    VP.write(land({"src/RimMandrake/Utils/a.py": "def landing():\n    return 1\n", "src/RimMandrake/Utils/b.py": "from a import landing\n"}, "a and b"), ROOT)
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0, "the runner syncs to the commit that adds landing: %s" % out[-300:])
    foreign = "def other():\n    return 0\n"
    write(os.path.join(runner, "src/RimMandrake/Utils/a.py"), foreign)          # a hand: bytes of no commit, without landing
    VP.write(land({"infrastructure/state/data.txt": "d3\n"}, "data only"), ROOT)
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0, "a sync over a hand path passes: %s" % out[-300:])
    r = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, 'src/RimMandrake/Utils'); import b"], cwd=runner,
                       capture_output=True, text=True, timeout=60)  # budget: danger=a hung import holds the selftest; longest=0.1 s; 600x
    ok(r.returncode == 0, "the runner runs one commit's code (import b): %s" % r.stderr[-300:])
    ok(_parked(runner, "src/RimMandrake/Utils/a.py") == [foreign], "the hand's bytes are parked, not lost: %s" % _parked(runner, "src/RimMandrake/Utils/a.py"))
    ok("parked" in out and "src/RimMandrake/Utils/a.py" in out, "the sync says what it parked: %s" % out[-400:])
    rec, _ = VP._read_json(os.path.join(ROOT, VP.RUNNERS_REL))
    ok(any("src/RimMandrake/Utils/a.py" in (v.get("parked") or []) for v in rec.values()), "runners.json names the parked path: %s" % rec)
    # a hand on a path that the overlay holds: the pointer's bytes come back, the hand's are parked
    VP.write(git(work, "rev-parse", "HEAD"), ROOT)
    land({"src/RimMandrake/Utils/a.py": "def landing():\n    return 2\n"}, "a v2")
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0 and read(os.path.join(runner, "src/RimMandrake/Utils/a.py")) == "def landing():\n    return 1\n",
       "the overlay holds a.py at the pointer's bytes: %s" % out[-300:])
    write(os.path.join(runner, "src/RimMandrake/Utils/a.py"), "hand\n")
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0 and read(os.path.join(runner, "src/RimMandrake/Utils/a.py")) == "def landing():\n    return 1\n",
       "a hand on a held path gives way to the pointer's bytes: %r %s" % (read(os.path.join(runner, "src/RimMandrake/Utils/a.py")), out[-300:]))
    ok("hand\n" in _parked(runner, "src/RimMandrake/Utils/a.py"), "the held path's hand bytes are parked: %s" % _parked(runner, "src/RimMandrake/Utils/a.py"))
    ok(git(runner, "status", "--porcelain", "--", "src/RimMandrake/Utils/b.py") == "", "a path with no hand is not touched")
    # a dry run writes nothing
    write(os.path.join(runner, "src/RimMandrake/Utils/b.py"), "hand\n")
    rc, out = quiet(seat_sync.main, ["--repo", runner, "--dry-run"])
    ok(read(os.path.join(runner, "src/RimMandrake/Utils/b.py")) == "hand\n", "a dry run parks nothing: %s" % out[-300:])


def t_runner_clone_hides_unverified_added_code():
    """OPS_STEVE_RUNNER_SYNC_RESTORE_AAED: a commit after the pointer that adds a new pipeline module calling new
    functions in a held module (like fresh_read_gemini.py -> fresh_read_beside.py on 2026-12-09) must not leave the
    unverified new file on disk beside the held callee or refuse the runner sync. The overlay hides the unverified
    added file (absent on disk, tracked in rm-verified-overlay.json and laid_paths, invisible to deploy_dirty, never
    materialized during sync), keeps it absent across follow-up edits to it, and restores it cleanly on give_back or
    when the pointer advances past it. A hand-kept caller that imports a hidden module is still refused."""
    fresh_root()
    _, work, runner, _ = runner_fixture()
    git(runner, "config", VP.MARK_KEY, "true")
    import ops_clocks
    import seat_sync

    def land(files, msg):
        for rel, text in files.items():
            write(os.path.join(work, rel), text)
        git(work, "add", "-A"), git(work, "commit", "-qm", msg), git(work, "push", "-q", "origin", "main")
        return git(work, "rev-parse", "HEAD")

    beside_rel = "src/RimMandrake/rimflow/fresh_read_beside.py"
    reader_rel = "src/RimMandrake/rimflow/fresh_reader.py"
    gemini_rel = "src/RimMandrake/rimflow/fresh_read_gemini.py"
    ops_dir = os.path.join(ROOT, "ops_watch")
    os.makedirs(ops_dir, exist_ok=True)
    told_file = os.path.join(ops_dir, "told.jsonl")

    def read_alarms():
        if not os.path.isfile(told_file):
            return []
        with open(told_file, encoding="utf-8") as fh:
            return [json.loads(ln) for ln in fh if ln.strip()]

    v1 = land({
        beside_rel: "def read_fix():\n    return 'ok'\n",
        reader_rel: "import fresh_read_beside as beside\n\ndef go():\n    return beside.read_fix()\n",
    }, "v1 before fresh_read_gemini")
    VP.write(v1, ROOT)
    rc0, out0 = quiet(seat_sync.main, ["--repo", runner])
    ok(rc0 == 0, "runner syncs to v1: %s" % out0[-300:])

    # v2 adds fresh_read_gemini.py calling three new functions on fresh_read_beside.py (the exact 2026-12-09 alarm).
    v2 = land({
        beside_rel: "def read_fix():\n    return 'ok'\n\ndef repair_findings():\n    return []\n\n"
                    "def repair_prompt():\n    return ''\n\ndef finish_repair():\n    return 'done'\n",
        gemini_rel: "import fresh_read_beside as beside\n\ndef repair():\n    beside.repair_findings()\n"
                    "    beside.repair_prompt()\n    return beside.finish_repair()\n",
        reader_rel: "import fresh_read_beside as beside\nimport fresh_read_gemini as gemini\n\n"
                    "def go():\n    return beside.read_fix() + gemini.repair()\n",
    }, "v2 adds fresh_read_gemini and three beside helpers")

    with mock.patch.dict(os.environ, {"RM_OPS_WATCH_DIR": ops_dir, "RM_DISPATCHER_STATE": os.path.join(ROOT, "state")}):
        # 1) seat_sync from v1 -> v2 with pointer=v1 succeeds, never writes gemini_rel to disk, raises no alarm.
        seen_on_disk = []
        orig_run = seat_sync.Git.run

        def watch_git(g, *args, **kwargs):
            res = orig_run(g, *args, **kwargs)
            if os.path.lexists(os.path.join(runner, gemini_rel)):
                seen_on_disk.append(args[0] if args else "")
            return res

        with mock.patch.object(seat_sync.Git, "run", watch_git):
            rc2, out2 = quiet(seat_sync.main, ["--repo", runner])
        ok(rc2 == 0 and "REFUSED" not in out2,
           "seat_sync across new module calling new callee functions succeeds: rc=%s out=%s" % (rc2, out2[-400:]))
        ok(git(runner, "rev-parse", "HEAD") == v2, "runner HEAD advanced to v2")
        ok(not os.path.lexists(os.path.join(runner, gemini_rel)), "unverified added module is absent on disk")
        ok(not seen_on_disk, "unverified added module never touched disk during sync: %s" % seen_on_disk)
        ok("repair_findings" not in read(os.path.join(runner, beside_rel)), "held callee keeps pointer bytes")
        ok("fresh_read_gemini" not in read(os.path.join(runner, reader_rel)), "held caller keeps pointer bytes")
        ok(gemini_rel in VP.laid_paths(runner), "absent overlaid path is tracked in laid_paths: %s" % sorted(VP.laid_paths(runner)))
        ok(ops_clocks.deploy_dirty(runner) == [], "absent overlaid path is not a local deploy edit: %s" % ops_clocks.deploy_dirty(runner))
        ok(len(read_alarms()) == 0, "no overlay incompatibility alarm fired: %s" % read_alarms())
        rec, _ = VP._read_json(os.path.join(ROOT, VP.RUNNERS_REL))
        entry = rec.get(os.path.realpath(runner)) or {}
        ok(entry.get("ok") is True and entry.get("rc") == 0, "runners.json records ok=True rc=0: %s" % entry)

        # 2) Follow-up commit v3 edits fresh_read_gemini.py while pointer stays at v1: sync still passes and keeps it absent.
        v3 = land({
            gemini_rel: "import fresh_read_beside as beside\n\ndef repair():\n    beside.repair_findings()\n"
                        "    beside.repair_prompt()\n    return beside.finish_repair() + '!'\n",
            "infrastructure/state/data.txt": "d-v3\n",
        }, "v3 edits fresh_read_gemini")
        rc3, out3 = quiet(seat_sync.main, ["--repo", runner])
        ok(rc3 == 0 and git(runner, "rev-parse", "HEAD") == v3, "sync past edit to hidden module passes: rc=%s out=%s" % (rc3, out3[-300:]))
        ok(not os.path.lexists(os.path.join(runner, gemini_rel)), "hidden module stays absent after follow-up edit")
        ok(read(os.path.join(runner, "infrastructure/state/data.txt")) == "d-v3\n", "data still advances")

        # 3) give_back restores the hidden added module and leaves the clone clean; VP.lay hides it again.
        kept = quiet(VP.give_back, runner)[0]
        ok(kept == [] and os.path.isfile(os.path.join(runner, gemini_rel)) and "!" in read(os.path.join(runner, gemini_rel)),
           "give_back restores hidden added module: kept=%s" % kept)
        ok(git(runner, "status", "--porcelain") == "", "clone clean after give_back: %r" % git(runner, "status", "--porcelain"))
        (n_lay, why_lay), _ = quiet(VP.lay, runner, ROOT)
        ok(why_lay is None and not os.path.lexists(os.path.join(runner, gemini_rel)),
           "VP.lay removes unverified added module already on disk: n=%s why=%r" % (n_lay, why_lay))

        # 4) Stays green: a hand-kept caller importing the overlay-removed module is still refused.
        quiet(VP.give_back, runner)
        ov = VP.plan_overlay(seat_sync.Git(runner), v3, v3, ROOT)
        write(os.path.join(runner, reader_rel), "import fresh_read_gemini\n")
        refused = None
        try:
            quiet(ov.apply)
        except Exception as exc:  # noqa: BLE001
            refused = exc
        ok(refused is not None and reader_rel in str(refused) and gemini_rel in str(refused)
           and "module removed by overlay" in str(refused),
           "hand caller importing overlay-removed module is refused naming both files: %r" % (refused,))
        git(runner, "checkout", "-q", "--", reader_rel)
        quiet(VP.lay, runner, ROOT)

        # 5) Advancing the pointer to v3 restores the added module and retires the overlay cleanly.
        VP.write(v3, ROOT)
        rc4, out4 = quiet(seat_sync.main, ["--repo", runner])
        ok(rc4 == 0 and os.path.isfile(os.path.join(runner, gemini_rel)) and "!" in read(os.path.join(runner, gemini_rel)),
           "pointer advance restores verified added module: rc=%s out=%s" % (rc4, out4[-300:]))
        ok("repair_findings" in read(os.path.join(runner, beside_rel)), "pointer advance updates callee")
        ok(git(runner, "status", "--porcelain") == "", "clone clean after pointer catches up: %r" % git(runner, "status", "--porcelain"))


def t_runner_show_names_overlaid_paths():
    """RIMMANDRAKE_FIX_POINTER_OVERLAY_NEW_FILE_STALLS_DISPATCH_CLONE: `verified_pointer.py show` prints the overlaid
    paths of each runner clone by name (marking newly-added held-out paths as held absent), prints `none` when no
    paths are overlaid, and prints `COULD NOT LOOK` when an overlay record is unreadable."""
    fresh_root()
    _, work, runner, _ = runner_fixture()
    git(runner, "config", VP.MARK_KEY, "true")
    import seat_sync

    def land(files, msg):
        for rel, text in files.items():
            write(os.path.join(work, rel), text)
        git(work, "add", "-A"), git(work, "commit", "-qm", msg), git(work, "push", "-q", "origin", "main")
        return git(work, "rev-parse", "HEAD")

    beside_rel = "src/RimMandrake/rimflow/fresh_read_beside.py"
    gemini_rel = "src/RimMandrake/rimflow/fresh_read_gemini.py"
    v1 = land({beside_rel: "def read_fix():\n    return 'v1'\n"}, "v1 show fixture")
    VP.write(v1, ROOT)
    quiet(seat_sync.main, ["--repo", runner])
    v2 = land({
        beside_rel: "def read_fix():\n    return 'v2'\n\ndef finish_repair():\n    return 'ok'\n",
        gemini_rel: "from fresh_read_beside import finish_repair\n",
    }, "v2 show fixture")
    rc2, out2 = quiet(seat_sync.main, ["--repo", runner])
    ok(rc2 == 0, "show fixture syncs to v2: %s" % out2[-200:])

    rc_show, out_show = quiet(VP.main, ["show"])
    ok(rc_show == 0 and beside_rel in out_show and gemini_rel in out_show and "held absent" in out_show,
       "verified_pointer show names overlaid paths and marks held-absent path: %s" % out_show)

    rc_arg, out_arg = quiet(VP.main, ["show", runner])
    ok(rc_arg == 0 and beside_rel in out_arg and gemini_rel in out_arg,
       "verified_pointer show <clone> names overlaid paths for the given clone: %s" % out_arg)

    ov_path = VP._overlay_path(runner)
    saved_ov = read(ov_path)
    write(ov_path, "{corrupt json\n")
    rc_bad, out_bad = quiet(VP.main, ["show"])
    ok(rc_bad == 0 and "COULD NOT LOOK" in out_bad,
       "verified_pointer show prints COULD NOT LOOK on unreadable overlay record: %s" % out_bad)
    write(ov_path, saved_ov)

    VP.write(v2, ROOT)
    quiet(seat_sync.main, ["--repo", runner])
    rc_clean, out_clean = quiet(VP.main, ["show"])
    ok(rc_clean == 0 and ("overlaid (%s): none" % os.path.realpath(runner)) in out_clean
       and beside_rel not in out_clean and gemini_rel not in out_clean,
       "verified_pointer show prints none when zero paths are overlaid: %s" % out_clean)


def t_runner_overlay_refuses_incompatible_imports():
    """RIMMANDRAKE_VERIFIED_POINTER_PY_OVERLAY_REFUSE_TO_LAY_AN: verified_pointer refuses to lay an overlay whose
    Python files do not import together (e.g. dropping a function its caller uses), leaves the tree untouched, and
    raises an alarm naming both files."""
    fresh_root()
    _, work, runner, _ = runner_fixture()
    git(runner, "config", VP.MARK_KEY, "true")
    import seat_sync

    def land(files, msg):
        for rel, text in files.items():
            write(os.path.join(work, rel), text)
        git(work, "add", "-A"), git(work, "commit", "-qm", msg), git(work, "push", "-q", "origin", "main")
        return git(work, "rev-parse", "HEAD")

    ff_rel = "src/RimMandrake/rimflow/form_fault.py"
    md_rel = "src/RimMandrake/rimflow/maturation_dispatch.py"
    cb_rel = "src/RimMandrake/rimflow/caller_b.py"
    ops_dir = os.path.join(ROOT, "ops_watch")
    os.makedirs(ops_dir, exist_ok=True)
    told_file = os.path.join(ops_dir, "told.jsonl")

    def read_alarms():
        if not os.path.isfile(told_file):
            return []
        with open(told_file, encoding="utf-8") as fh:
            return [json.loads(ln) for ln in fh if ln.strip()]

    # v1 (pointer): form_fault lacks landing(); maturation_dispatch and caller_b only use refusal().
    v1 = land({
        ff_rel: "def refusal():\n    return 'r'\n",
        md_rel: "import form_fault as FF\n\ndef landing_wait():\n    return FF.refusal()\n",
        cb_rel: "from form_fault import refusal\n",
    }, "v1 form_fault without landing")
    VP.write(v1, ROOT)
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0, "runner syncs to v1: %s" % out[-300:])

    # v2 (HEAD): form_fault adds landing(); maturation_dispatch calls FF.landing().
    md_v2 = "import form_fault as FF\n\ndef landing_wait():\n    return FF.landing()\n"
    v2 = land({
        ff_rel: "def refusal():\n    return 'r'\n\ndef landing():\n    return 'ok'\n",
        md_rel: md_v2,
    }, "v2 adds landing and maturation_dispatch caller")

    with mock.patch.dict(os.environ, {"RM_OPS_WATCH_DIR": ops_dir, "RM_DISPATCHER_STATE": os.path.join(ROOT, "state")}):
        # 1) seat_sync from v1 -> v2 with pointer=v1 when maturation_dispatch already holds v2 bytes in the working
        # tree (kept in self.hand beside form_fault overlaid to v1): REFUSED.
        write(os.path.join(runner, md_rel), md_v2)
        rc, out = quiet(seat_sync.main, ["--repo", runner])
        ok(rc != 0 and "REFUSED" in out and md_rel in out and ff_rel in out,
           "seat_sync refuses an overlay that drops a function its caller uses and names both files: rc=%s out=%s"
           % (rc, out[-400:]))
        ok(git(runner, "rev-parse", "HEAD") == v1, "refused sync does not advance HEAD into a broken mix")
        alarms = read_alarms()
        ok(len(alarms) >= 1 and md_rel in alarms[-1].get("why", "") and ff_rel in alarms[-1].get("why", "")
           and "landing" in alarms[-1].get("why", ""),
           "alarm names both files and the dropped function: %s" % alarms)

        # 2) Direct VP.lay when runner is already at v2 and maturation_dispatch is a non-file symlink (kept in hand
        # while form_fault overlays to v1): must refuse, keep form_fault at v2, and exit 1 via CLI.
        git(runner, "checkout", "-q", "--", md_rel)
        git(runner, "pull", "-q", "--ff-only", "origin", "main")
        ok(git(runner, "rev-parse", "HEAD") == v2, "runner pulled to v2")
        ext_md = os.path.join(TMP, "external_maturation_dispatch.py")
        write(ext_md, md_v2)
        os.remove(os.path.join(runner, md_rel))
        os.symlink(ext_md, os.path.join(runner, md_rel))
        before_count = len(read_alarms())
        refused = None
        try:
            quiet(VP.lay, runner, ROOT)
        except Exception as exc:  # noqa: BLE001
            refused = exc
        ok(refused is not None and md_rel in str(refused) and ff_rel in str(refused),
           "VP.lay refuses incompatible overlay naming both files: %r" % (refused,))
        ok("def landing" in read(os.path.join(runner, ff_rel)),
           "refused VP.lay leaves form_fault.py untouched at HEAD bytes")
        alarms = read_alarms()
        ok(len(alarms) > before_count and md_rel in alarms[-1].get("why", "") and ff_rel in alarms[-1].get("why", ""),
           "VP.lay refusal writes an alarm naming both files: %s" % alarms[-1:])
        rec, _ = VP._read_json(os.path.join(ROOT, VP.RUNNERS_REL))
        entry = rec.get(os.path.realpath(runner)) or {}
        ok(entry.get("ok") is False and ff_rel in (entry.get("why") or ""),
           "runners.json records ok=False with refusal detail: %s" % entry)
        rc_cli, cli_out = quiet(VP.main, ["lay", runner])
        ok(rc_cli == 1 and md_rel in cli_out and ff_rel in cli_out,
           "CLI `verified_pointer.py lay` exits 1 on refusal naming both files: rc=%s out=%s" % (rc_cli, cli_out[-300:]))
        os.remove(os.path.join(runner, md_rel))
        git(runner, "checkout", "-q", "--", md_rel)

        # 3) Direct `from form_fault import landing` when caller_b is skipped as a hand edit during Overlay.apply(): REFUSED.
        # Remove maturation_dispatch in v3, update caller_b to import landing directly.
        os.remove(os.path.join(work, md_rel))
        v3 = land({cb_rel: "from form_fault import landing\n"}, "v3 caller_b imports landing")
        git(runner, "pull", "-q", "--ff-only", "origin", "main")
        ok(git(runner, "rev-parse", "HEAD") == v3, "runner pulled to v3")
        # Clean overlay of form_fault, caller_b, and restored maturation_dispatch back to v1 IS compatible and raises no alarm.
        before_count = len(read_alarms())
        (laid_n, why), _ = quiet(VP.lay, runner, ROOT)
        ok(why is None and laid_n == 3 and "def landing" not in read(os.path.join(runner, ff_rel))
           and "refusal" in read(os.path.join(runner, cb_rel)),
           "compatible overlay laying caller and callee together succeeds: n=%s why=%r" % (laid_n, why))
        ok(len(read_alarms()) == before_count, "compatible overlay writes no alarm")
        quiet(VP.give_back, runner)

        # Now plan overlay at v3, then dirty caller_b on disk before apply() so apply() skips caller_b into self.hand
        # while trying to lay form_fault back to v1 (dropping landing).
        ov = VP.plan_overlay(seat_sync.Git(runner), v3, v3, ROOT)
        write(os.path.join(runner, cb_rel), "from form_fault import landing  # hand edit\n")
        before_count = len(read_alarms())
        refused2 = None
        try:
            quiet(ov.apply)
        except Exception as exc:  # noqa: BLE001
            refused2 = exc
        ok(refused2 is not None and cb_rel in str(refused2) and ff_rel in str(refused2),
           "Overlay.apply refuses when a hand-skipped caller uses a dropped direct import: %r" % (refused2,))
        ok("def landing" in read(os.path.join(runner, ff_rel)),
           "refused Overlay.apply leaves form_fault.py untouched")
        alarms = read_alarms()
        ok(len(alarms) > before_count and cb_rel in alarms[-1].get("why", "") and ff_rel in alarms[-1].get("why", ""),
           "Overlay.apply refusal alarm names both caller_b and form_fault: %s" % alarms[-1:])

        # 4) A dry-run seat_sync never writes an alarm.
        git(runner, "checkout", "-q", "--", cb_rel)
        before_count = len(read_alarms())
        quiet(seat_sync.main, ["--repo", runner, "--dry-run"])
        ok(len(read_alarms()) == before_count, "dry-run sync writes no alarm")

        # 5) A test caller (even if kept in hand beside a held callee) is not a refusal: only code that a tick or a
        # command imports can die of a held callee; a hand-kept non-test caller still refuses.
        git(runner, "pull", "-q", "--ff-only", "origin", "main")
        quiet(VP.give_back, runner)
        st_rel = "src/RimMandrake/rimflow/selftest_uses_newer.py"
        tk_rel = "src/RimMandrake/rimflow/tick_like.py"
        v4 = land({ff_rel: "def refusal():\n    return 'r'\n\ndef landing():\n    return 'ok'\n\ndef extra():\n    return 1\n",
                   cb_rel: "from form_fault import refusal\n",
                   st_rel: "import form_fault as FF\n\nassert FF.extra() == 1\n",
                   tk_rel: "import form_fault as FF\n\ndef go():\n    return FF.extra()\n"},
                  "v4 form_fault grows extra() with test and tick callers")
        VP.write(v4, ROOT)
        v5 = land({ff_rel: "def refusal():\n    return 'r'\n\ndef landing():\n    return 'ok'\n\ndef extra():\n    return 1\n"
                           "\ndef newer():\n    return 2\n",
                   st_rel: "import form_fault as FF\n\nassert FF.newer() == 2\n"},
                  "v5 selftest uses newer(), held callee lacks it")
        git(runner, "pull", "-q", "--ff-only", "origin", "main")
        ov5 = VP.plan_overlay(seat_sync.Git(runner), v5, v5, ROOT)
        write(os.path.join(runner, st_rel), "import form_fault as FF\n\nassert FF.newer() == 2  # hand\n")
        before_count = len(read_alarms())
        (n5, why5), _ = quiet(ov5.apply)
        ok(why5 is None and len(read_alarms()) == before_count,
           "a hand-kept selftest that calls a function the held callee lacks is no refusal and no alarm: n=%s why=%r" % (n5, why5))
        git(runner, "checkout", "-q", "--", st_rel)
        quiet(VP.give_back, runner)
        # The same hand-kept call from a non-test module stays refused (the 2026-12-05 harm).
        v6 = land({tk_rel: "import form_fault as FF\n\ndef go():\n    return FF.newer()\n"},
                  "v6 a tick-like module uses newer()")
        git(runner, "pull", "-q", "--ff-only", "origin", "main")
        ov6 = VP.plan_overlay(seat_sync.Git(runner), v6, v6, ROOT)
        write(os.path.join(runner, tk_rel), "import form_fault as FF\n\ndef go():\n    return FF.newer()  # hand\n")
        refused6 = None
        try:
            quiet(ov6.apply)
        except Exception as exc:  # noqa: BLE001
            refused6 = exc
        ok(refused6 is not None and "tick_like.py" in str(refused6) and ff_rel in str(refused6),
           "a hand-kept non-test module calling the held callee's missing function is still refused: %r" % (refused6,))


def t_runner_publish_keeps_verified_code():
    """RIMMANDRAKE_FIND_WRITER_OF_NO_COMMIT_BYTES_IN_DISPATCH_RUNNER: publish.py's branch moves (rebase,
    _carry_landed_repair, _end_on_main) must hold rm-seat-sync.lock and protect the runner clone's verified overlay.
    Without this, rebase() ran seat_sync.reset_merging with protected=(), 3-way merging a later upstream hunk onto the
    pointer's overlaid bytes (creating bytes of no commit in /home/mandrake/rm/dispatch, 8 times on 2026-12-06) and
    overwriting newly-changed code paths with unverified HEAD bytes."""
    import threading
    import seat_sync
    fresh_root()
    _, work, runner, _ = runner_fixture()
    git(runner, "config", VP.MARK_KEY, "true")

    def land_work(files, msg):
        for rel, text in files.items():
            write(os.path.join(work, rel), text)
        git(work, "add", "-A"), git(work, "commit", "-qm", msg), git(work, "push", "-q", "origin", "main")
        return git(work, "rev-parse", "HEAD")

    base_lines = "".join(f"line {i}\n" for i in range(1, 13))
    tool_rel = "src/RimMandrake/Utils/tool.py"
    fresh_rel = "src/RimMandrake/Utils/fresh.py"
    data_rel = "infrastructure/state/data.txt"
    pointer = land_work({tool_rel: base_lines, fresh_rel: "fresh v1\n", data_rel: "d1\n"}, "pointer base")
    VP.write(pointer, ROOT)
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0, "initial runner sync to pointer passes: %s" % out[-300:])

    # Commit 1 changes top of tool.py; runner syncs past it so tool.py is overlaid at pointer bytes.
    c1_lines = base_lines.replace("line 2\n", "commit1 2\n")
    land_work({tool_rel: c1_lines}, "hunk 1 on tool.py")
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0 and read(os.path.join(runner, tool_rel)) == base_lines,
       "runner overlays tool.py at pointer bytes after commit 1: %s" % out[-300:])

    # Commit 2 changes bottom of tool.py (non-overlapping hunk) and fresh.py (first change since pointer).
    c2_lines = c1_lines.replace("line 11\n", "commit2 11\n")
    land_work({tool_rel: c2_lines, fresh_rel: "fresh v2\n"}, "hunk 2 on tool.py and fresh.py")

    # Runner commits local data (as ingest.py / dispatcher.py do) and calls publish.rebase(runner).
    write(os.path.join(runner, data_rel), "runner local 1\n")
    git(runner, "add", "--", data_rel)
    git(runner, "commit", "-qm", "ledger: local runner note 1", "--", data_rel)
    _, reb_out = quiet(P.rebase, runner)
    ok(read(os.path.join(runner, tool_rel)) == base_lines,
       "publish.rebase keeps overlaid tool.py at pointer bytes (no 3-way merged no-commit bytes): %r %s"
       % (read(os.path.join(runner, tool_rel)), reb_out[-300:]))
    ok(read(os.path.join(runner, fresh_rel)) == "fresh v1\n",
       "publish.rebase keeps newly-changed fresh.py at pointer bytes (never unverified HEAD): %r"
       % (read(os.path.join(runner, fresh_rel)),))
    ok(fresh_rel in VP.laid_paths(runner) and tool_rel in VP.laid_paths(runner),
       "both code paths are recorded in the runner overlay after rebase: %s" % sorted(VP.laid_paths(runner)))
    ok(read(os.path.join(runner, data_rel)) == "runner local 1\n", "local data commit stays in place")
    git(runner, "push", "-q", "origin", "main")
    rc, sync_out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0 and _parked(runner, tool_rel) == [] and "changed by a hand" not in sync_out,
       "next runner sync sees no hand bytes and parks nothing: %s" % sync_out[-300:])

    # _carry_landed_repair and _end_on_main over another non-overlapping upstream hunk keep pointer bytes too.
    git(work, "pull", "-q", "--ff-only", "origin", "main")
    c3_lines = c2_lines.replace("line 6\n", "commit3 6\n")
    c3 = land_work({tool_rel: c3_lines}, "hunk 3 on tool.py")
    git(runner, "fetch", "-q", "origin")
    unrepaired = git(runner, "rev-parse", "HEAD")
    err, _ = quiet(P._carry_landed_repair, runner, unrepaired, c3)
    ok(err is None and git(runner, "rev-parse", "HEAD") == c3 and read(os.path.join(runner, tool_rel)) == base_lines,
       "_carry_landed_repair keeps tool.py at pointer bytes: err=%r content=%r"
       % (err, read(os.path.join(runner, tool_rel))))

    c4_lines = c3_lines.replace("line 9\n", "commit4 9\n")
    c4 = land_work({tool_rel: c4_lines}, "hunk 4 on tool.py")
    git(runner, "fetch", "-q", "origin")
    head4 = git(runner, "rev-parse", "HEAD")
    found = P.OnMain(c4, "origin/main", "already on main")
    _, eom_out = quiet(P._end_on_main, runner, head4, found)
    ok(git(runner, "rev-parse", "HEAD") == c4 and read(os.path.join(runner, tool_rel)) == base_lines,
       "_end_on_main keeps tool.py at pointer bytes: %r %s" % (read(os.path.join(runner, tool_rel)), eom_out[-300:]))

    # publish.rebase serializes on rm-seat-sync.lock so it cannot race a live seat_sync.
    land_work({data_rel: "d5\n"}, "data 5")
    write(os.path.join(runner, "infrastructure/state/other.txt"), "o1\n")
    git(runner, "add", "--", "infrastructure/state/other.txt")
    git(runner, "commit", "-qm", "local other", "--", "infrastructure/state/other.txt")
    lk_path = seat_sync.sync_lock_path(seat_sync.Git(runner))
    lk_fd = os.open(lk_path, os.O_CREAT | os.O_RDWR, 0o644)
    import fcntl
    fcntl.flock(lk_fd, fcntl.LOCK_EX)
    done = []
    released_at = []

    def run_rebase():
        quiet(P.rebase, runner)
        done.append(time.monotonic())

    t = threading.Thread(target=run_rebase)
    t.start()
    time.sleep(0.25)
    ok(not done, "publish.rebase waits while rm-seat-sync.lock is held")
    released_at.append(time.monotonic())
    os.close(lk_fd)
    t.join(timeout=30)  # budget: danger=deadlocked publish.rebase thread hangs selftest; evidence=local git fixture finishes in <1s; longest=1s (2026-12-07)
    ok(bool(done) and done[0] >= released_at[0],
       "publish.rebase finishes only after rm-seat-sync.lock is released: %s vs %s" % (done, released_at))
    ok(read(os.path.join(runner, tool_rel)) == base_lines, "tool.py still holds pointer bytes after serialized rebase")


def t_runner_displaced_move_keeps_overlay_recorded():
    """Archmagi 2026-12-09 06:51-06:53 AM PST (OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW): when seat_sync or
    publish._move_branch moves HEAD to target under overlay.protected and _check_displaced then raises Refused
    (a concurrent commit landed on the branch during the move), overlay.apply() must still run while HEAD == target
    so newly-protected code paths are recorded in rm-verified-overlay.json, while the displaced refusal still stands.
    A refusal before HEAD moves must leave rm-verified-overlay.json untouched."""
    import seat_sync
    fresh_root()
    _, work, runner, _ = runner_fixture()
    git(runner, "config", VP.MARK_KEY, "true")

    def land_work(files, msg):
        for rel, text in files.items():
            write(os.path.join(work, rel), text)
        git(work, "add", "-A"), git(work, "commit", "-qm", msg), git(work, "push", "-q", "origin", "main")
        return git(work, "rev-parse", "HEAD")

    old_rel = "src/RimMandrake/Utils/already_overlaid.py"
    new_rel = "src/RimMandrake/Utils/newly_changed.py"
    pub_rel = "src/RimMandrake/Utils/publish_newly_changed.py"
    data_rel = "infrastructure/state/displaced_data.txt"
    pointer = land_work({old_rel: "old v1\n", new_rel: "new v1\n", pub_rel: "pub v1\n", data_rel: "d1\n"}, "pointer")
    VP.write(pointer, ROOT)
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0, "initial sync to pointer passes: %s" % out[-200:])

    # Sync past c1 so old_rel is recorded in rm-verified-overlay.json.
    land_work({old_rel: "old v2\n"}, "c1 old_rel changes")
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0 and old_rel in VP.laid_paths(runner), "old_rel overlaid at c1: %s" % out[-200:])

    # 1) seat_sync: origin changes new_rel; a concurrent commit lands right before _reset_worktree moves HEAD,
    # causing _check_displaced to raise Refused AFTER HEAD has moved to target.
    c2 = land_work({new_rel: "new v2\n"}, "c2 new_rel changes")
    real_reset_wt = seat_sync._reset_worktree
    displaced_sha = {}

    def commit_then_reset(g, head, target, protected):
        write(os.path.join(runner, data_rel), "concurrent commit 1\n")
        git(runner, "add", "--", data_rel)
        git(runner, "commit", "-qm", "concurrent ledger commit during seat_sync", "--", data_rel)
        displaced_sha["seat"] = git(runner, "rev-parse", "HEAD")
        return real_reset_wt(g, head, target, protected)

    seat_sync._reset_worktree = commit_then_reset
    try:
        rc, out = quiet(seat_sync.main, ["--repo", runner])
    finally:
        seat_sync._reset_worktree = real_reset_wt
    ok(rc == 1 and "a commit landed during the move" in out,
       "seat_sync still refuses on displaced commit (rc=%d): %s" % (rc, out[-300:]))
    ok(git(runner, "rev-parse", "HEAD") == c2,
       "seat_sync moved HEAD to c2 before _check_displaced raised")
    ok(read(os.path.join(runner, new_rel)) == "new v1\n",
       "new_rel keeps verified pointer bytes after displaced seat_sync")
    ok(new_rel in VP.laid_paths(runner) and old_rel in VP.laid_paths(runner),
       "displaced seat_sync still records newly-protected new_rel in rm-verified-overlay.json: %s"
       % sorted(VP.laid_paths(runner)))
    ok(git(runner, "rev-parse", "-q", "--verify", "refs/rm-rescued/" + displaced_sha["seat"]) == displaced_sha["seat"],
       "displaced commit is still pinned under refs/rm-rescued/")

    # 2) publish._move_branch: same displaced-commit sequence during a publish branch move.
    c3 = land_work({pub_rel: "pub v2\n"}, "c3 pub_rel changes")
    git(runner, "fetch", "-q", "origin")
    head_before_pub = git(runner, "rev-parse", "HEAD")

    def commit_then_reset_pub(g, head, target, protected):
        write(os.path.join(runner, data_rel), "concurrent commit 2\n")
        git(runner, "add", "--", data_rel)
        git(runner, "commit", "-qm", "concurrent ledger commit during publish move", "--", data_rel)
        displaced_sha["pub"] = git(runner, "rev-parse", "HEAD")
        return real_reset_wt(g, head, target, protected)

    seat_sync._reset_worktree = commit_then_reset_pub
    pub_err = None
    try:
        quiet(P._move_branch, runner, head_before_pub, c3)
    except Exception as exc:  # noqa: BLE001
        pub_err = exc
    finally:
        seat_sync._reset_worktree = real_reset_wt
    ok(pub_err is not None and "a commit landed during the move" in str(pub_err),
       "publish._move_branch still raises displaced-commit refusal: %r" % (pub_err,))
    ok(git(runner, "rev-parse", "HEAD") == c3 and read(os.path.join(runner, pub_rel)) == "pub v1\n",
       "publish._move_branch kept pub_rel at verified pointer bytes after displaced move")
    ok(pub_rel in VP.laid_paths(runner),
       "displaced publish._move_branch still records pub_rel in rm-verified-overlay.json: %s"
       % sorted(VP.laid_paths(runner)))

    # 3) Stays green: a refusal BEFORE HEAD moves (real dirty overlap) does not overwrite rm-verified-overlay.json.
    overlay_before = read(VP._overlay_path(runner))
    land_work({data_rel: "upstream conflict line\n"}, "c4 data_rel upstream")
    write(os.path.join(runner, data_rel), "local conflicting line\n")
    rc4, out4 = quiet(seat_sync.main, ["--repo", runner])
    ok(rc4 == 1 and "overlap" in out4 and git(runner, "rev-parse", "HEAD") == c3,
       "real dirty conflict refuses before moving HEAD (rc=%d): %s" % (rc4, out4[-200:]))
    ok(read(VP._overlay_path(runner)) == overlay_before,
       "refusal before HEAD moves leaves rm-verified-overlay.json untouched")


def t_runner_reset_worktree_rolls_back_on_mixed_reset_failure():
    """OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW (Archmagi 2026-12-09 23:11:53 PST):
    When _reset_worktree runs under overlay.protected, read-tree -m -u base target writes target's files to both
    .git/index and the working tree before reset --mixed moves HEAD. If reset --mixed fails:
      1) transient .git/index.lock contention is retried and completes the move cleanly;
      2) a persistent refusal before HEAD moves rolls back every non-protected, non-carried path read-tree moved
         (added, modified, deleted) in both .git/index and the working tree, keeping protected pointer bytes,
         carried union-shard inodes, and unrelated dirty edits intact, so later syncs move level instead of wedging
         on a third version in the index;
      3) seat_sync retries transient fetch ref-update races ('incorrect old value provided')."""
    fresh_root()
    origin, work, runner, _ = runner_fixture()
    git(runner, "config", VP.MARK_KEY, "true")
    import seat_sync

    def land_work(files, msg, deletes=()):
        for rel, body in files.items():
            write(os.path.join(work, rel), body)
        for rel in deletes:
            p = os.path.join(work, rel)
            if os.path.exists(p):
                os.remove(p)
        git(work, "add", "-A")
        git(work, "commit", "-qm", msg)
        git(work, "push", "-q", "origin", "main")
        return git(work, "rev-parse", "HEAD")

    code_rel = "src/RimMandrake/Utils/overlaid_guard.py"
    shard_rel = "infrastructure/state/ledger/events/OWNER.jsonl"
    mod_rel = "infrastructure/state/control/snapshot.json"
    del_rel = "infrastructure/state/old_note.txt"
    add_rel = "design/specs/pointer_new_design.md"
    unrel_rel = "infrastructure/state/unrelated_dirty.txt"

    pointer = land_work({
        ".gitattributes": "infrastructure/state/ledger/events/*.jsonl merge=union\n",
        code_rel: "ptr v1\n",
        shard_rel: '{"e":1}\n',
        mod_rel: '{"rev":1}\n',
        del_rel: "old note\n",
        unrel_rel: "base unrelated\n",
    }, "pointer")
    VP.write(pointer, ROOT)
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0, "initial runner sync to pointer passes: %s" % out[-200:])

    # Unrelated dirty edit that must survive rollback untouched.
    write(os.path.join(runner, unrel_rel), "local unrelated edit\n")

    # Upstream advances: changes protected code, appends to shard, adds add_rel, modifies mod_rel, deletes del_rel.
    head_before = git(runner, "rev-parse", "HEAD")
    shard_ino_before = os.stat(os.path.join(runner, shard_rel)).st_ino
    c1 = land_work({
        code_rel: "unverified v2\n",
        shard_rel: '{"e":1}\n{"e":2}\n',
        mod_rel: '{"rev":2}\n',
        add_rel: "# added by c1\n",
    }, "c1 upstream changes", deletes=(del_rel,))

    # 1) Persistent reset --mixed failure after read-tree -m -u succeeded: rollback must restore index & worktree.
    real_git_run = seat_sync.Git.run
    mixed_calls = []

    def fail_mixed_reset(self, *a, **kw):
        if len(a) >= 3 and a[0] == "reset" and "--mixed" in a:
            mixed_calls.append(a)
            raise seat_sync.Refused("git reset -q --mixed failed: fatal: simulated ref lock refusal")
        return real_git_run(self, *a, **kw)

    seat_sync.Git.run = fail_mixed_reset
    try:
        rc1, out1 = quiet(seat_sync.main, ["--repo", runner])
    finally:
        seat_sync.Git.run = real_git_run

    ok(rc1 == 1 and mixed_calls, "simulated reset --mixed refusal fails sync (rc=%d, calls=%d): %s"
       % (rc1, len(mixed_calls), out1[-200:]))
    ok(git(runner, "rev-parse", "HEAD") == head_before, "HEAD stayed at head_before after reset --mixed failure")
    staged_after = git(runner, "diff", "--cached", "--name-only", "HEAD").splitlines()
    ok(not staged_after, "no files remain staged in .git/index after reset --mixed rollback: %r" % (staged_after,))
    ok(not os.path.exists(os.path.join(runner, add_rel)),
       "added file %s was removed from worktree on rollback" % add_rel)
    ok(read(os.path.join(runner, mod_rel)) == '{"rev":1}\n',
       "modified file %s was restored to head bytes on rollback" % mod_rel)
    ok(os.path.exists(os.path.join(runner, del_rel)) and read(os.path.join(runner, del_rel)) == "old note\n",
       "deleted file %s was restored to head bytes on rollback" % del_rel)
    ok(read(os.path.join(runner, shard_rel)) == '{"e":1}\n'
       and os.stat(os.path.join(runner, shard_rel)).st_ino == shard_ino_before,
       "carried union shard %s rolled back to head bytes keeping its inode" % shard_rel)
    ok(read(os.path.join(runner, code_rel)) == "ptr v1\n",
       "protected code %s kept verified pointer bytes on rollback" % code_rel)
    ok(read(os.path.join(runner, unrel_rel)) == "local unrelated edit\n",
       "unrelated dirty edit %s stayed untouched on rollback" % unrel_rel)

    # Origin advances again on the same files (the exact sequence that wedged Archmagi on 2026-12-09).
    c2 = land_work({
        shard_rel: '{"e":1}\n{"e":2}\n{"e":3}\n',
        mod_rel: '{"rev":3}\n',
    }, "c2 further upstream edits")

    # 2) Transient index.lock on reset --mixed + transient fetch race both retry and complete cleanly.
    fetch_fails = [0]
    lock_fails = [0]
    saved_step = getattr(seat_sync, "LOCK_RETRY_STEP_S", None)

    def flaky_locks(self, *a, **kw):
        if a and a[0] == "fetch" and fetch_fails[0] < 2:
            fetch_fails[0] += 1
            raise seat_sync.Refused(
                "git fetch -q origin failed: error: fetching ref refs/remotes/origin/main failed: "
                "incorrect old value provided"
            )
        if len(a) >= 3 and a[0] == "reset" and "--mixed" in a and lock_fails[0] < 2:
            lock_fails[0] += 1
            raise seat_sync.Refused(
                "git reset -q --mixed failed: fatal: Unable to create '%s/.git/index.lock': File exists." % runner
            )
        return real_git_run(self, *a, **kw)

    seat_sync.Git.run = flaky_locks
    if saved_step is not None:
        seat_sync.LOCK_RETRY_STEP_S = 0.001
    try:
        rc2, out2 = quiet(seat_sync.main, ["--repo", runner])
    finally:
        seat_sync.Git.run = real_git_run
        if saved_step is not None:
            seat_sync.LOCK_RETRY_STEP_S = saved_step

    ok(rc2 == 0 and fetch_fails[0] == 2 and lock_fails[0] == 2,
       "transient fetch race and index.lock on reset --mixed retry and succeed (rc=%d, f=%d, l=%d): %s"
       % (rc2, fetch_fails[0], lock_fails[0], out2[-250:]))
    ok(git(runner, "rev-parse", "HEAD") == c2, "runner moved level to c2 after retry")
    ok(read(os.path.join(runner, code_rel)) == "ptr v1\n" and code_rel in VP.laid_paths(runner),
       "protected code kept verified pointer bytes and overlay record after retry")
    ok(read(os.path.join(runner, mod_rel)) == '{"rev":3}\n' and read(os.path.join(runner, add_rel)) == "# added by c1\n"
       and not os.path.exists(os.path.join(runner, del_rel)),
       "data files hold c2 bytes after retry")
    ok(read(os.path.join(runner, unrel_rel)) == "local unrelated edit\n",
       "unrelated dirty edit survived sync")

    # 3) Stays green: a real dirty overlap on mod_rel still refuses and keeps local bytes.
    write(os.path.join(runner, mod_rel), '{"rev":999,"local":true}\n')
    land_work({mod_rel: '{"rev":4}\n'}, "c3 conflicting edit")
    rc3, out3 = quiet(seat_sync.main, ["--repo", runner])
    ok(rc3 == 1 and "overlap" in out3 and read(os.path.join(runner, mod_rel)) == '{"rev":999,"local":true}\n',
       "real dirty overlap still refuses and preserves local bytes (rc=%d): %s" % (rc3, out3[-200:]))


def t_runner_clone_holds_rules_with_their_code():
    fresh_root()
    origin, work, runner, _ = runner_fixture()
    code, rules = "src/RimMandrake/Utils/ops_watch.py", "src/RimMandrake/Utils/ops_watch_rules.json"

    def land(files, msg):
        for rel, text in files.items():
            write(os.path.join(work, rel), text)
        git(work, "add", "-A"), git(work, "commit", "-qm", msg), git(work, "push", "-q", "origin", "main")
        git(runner, "pull", "-q", "--ff-only", "origin", "main")
        return git(work, "rev-parse", "HEAD")

    verified = land({code: "code1\n", rules: "rules1\n"}, "pair")
    VP.write(verified, ROOT)
    land({rules: "rules2\n"}, "rules only")
    quiet(VP.lay, runner, ROOT)
    ok(read(os.path.join(runner, rules)) == "rules2\n", "a rules change with no held code stays the newest")
    quiet(VP.give_back, runner)
    land({code: "code2\n", rules: "rules3\n"}, "code and its rules")
    quiet(VP.lay, runner, ROOT)
    ok(read(os.path.join(runner, code)) == "code1\n", "the code is the pointer's")
    ok(read(os.path.join(runner, rules)) == "rules1\n", "the rules of held-back code are the pointer's too")
    ok(quiet(VP.give_back, runner)[0] == [] and git(runner, "status", "--porcelain") == "",
       "give_back returns the pair and leaves the clone clean")


def t_runner_sync_is_one_command():
    fresh_root()
    origin, work, runner, v1 = runner_fixture()
    VP.write(v1, ROOT)
    git(runner, "config", VP.MARK_KEY, "true")
    import seat_sync
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0 and git(runner, "rev-parse", "HEAD") == git(work, "rev-parse", "HEAD"), "seat_sync moved the runner: %s" % out)
    ok(read(os.path.join(runner, "src/RimMandrake/Utils/tool.py")) == "v1\n", "seat_sync laid the overlay after the sync")
    write(os.path.join(work, "src/RimMandrake/Utils/tool.py"), "v3\n", 0o755)
    write(os.path.join(work, "infrastructure/state/data.txt"), "d3\n")
    git(work, "commit", "-qam", "v3"), git(work, "push", "-q", "origin", "main")
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0 and "SYNCED" in out, "a second sync passes over the overlay: %s" % out[-400:])
    ok(read(os.path.join(runner, "infrastructure/state/data.txt")) == "d3\n", "the data moved to v3")
    ok(read(os.path.join(runner, "src/RimMandrake/Utils/tool.py")) == "v1\n", "the code stays the pointer's")
    rec, _ = VP._read_json(os.path.join(ROOT, VP.RUNNERS_REL))
    ok(any(v.get("ok") for v in rec.values()), "the sync is recorded for the guard: %s" % rec)
    VP.write("f" * 40, ROOT)  # This commit is absent from the fixture runner and its origin.
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc != 0, f"sync refuses an unavailable pointer with an existing overlay: {out}")
    ok(read(os.path.join(runner, "src/RimMandrake/Utils/tool.py")) == "v1\n" and read(os.path.join(runner, "src/RimMandrake/Utils/old.py")) == "old\n",
       "the refused sync preserves both held files")
    VP.write(git(work, "rev-parse", "HEAD"), ROOT)
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0 and "IN SYNC" in out, f"a pointer-only advance syncs: {out}")
    ok(read(os.path.join(runner, "src/RimMandrake/Utils/tool.py")) == "v3\n", "the code advances with the pointer")
    ok(not os.path.exists(os.path.join(runner, "src/RimMandrake/Utils/old.py")), "a verified deletion takes effect")
    ok(git(runner, "status", "--porcelain") == "", "retiring an overlay leaves HEAD's index and files in place")


def t_a_runner_read_never_sees_head_bytes_during_sync():
    fresh_root()
    _, work, runner, v1 = runner_fixture()
    VP.write(v1, ROOT)
    git(runner, "config", VP.MARK_KEY, "true")
    tool = os.path.join(runner, "src/RimMandrake/Utils/tool.py")
    deleted = os.path.join(runner, "src/RimMandrake/Utils/old.py")
    added = os.path.join(runner, "src/RimMandrake/Utils/new.py")
    import seat_sync
    run = seat_sync.Git.run
    bad_reads = []

    def read_during_git(g, *args, **kwargs):
        result = run(g, *args, **kwargs)
        for path, expected in ((tool, "v1\n"), (deleted, "old\n"), (added, None)):
            actual = read(path) if os.path.isfile(path) else None
            if actual != expected:
                bad_reads.append(f"{args[0]} at {os.path.basename(path)}: {actual!r}")
        return result

    with mock.patch.object(seat_sync.Git, "run", read_during_git):
        for _ in range(2):
            rc, out = quiet(seat_sync.main, ["--repo", runner])
            ok(rc == 0 and git(runner, "rev-parse", "HEAD") == git(work, "rev-parse", "HEAD"),
               f"runner synced with its code held in place: {out}")
        os.remove(os.path.join(work, "src/RimMandrake/Utils/tool.py"))
        write(os.path.join(work, "src/RimMandrake/Utils/old.py"), "new incarnation\n")
        write(os.path.join(work, "infrastructure/state/data.txt"), "d3\n")
        git(work, "add", "-A"), git(work, "commit", "-qm", "v3"), git(work, "push", "-q", "origin", "main")
        rc, out = quiet(seat_sync.main, ["--repo", runner])
        ok(rc == 0 and "SYNCED" in out, f"runner synced across a held deletion and re-addition: {out}")
    ok(read(os.path.join(runner, "infrastructure/state/data.txt")) == "d3\n", "runner advances its data")
    ok(git(runner, "write-tree") == git(work, "rev-parse", "HEAD^{tree}"),
       "the runner index matches origin, so the held bytes cannot ride a staged commit")
    ok(not bad_reads, f"a reader saw code change during sync: {bad_reads[:6]}")


# ---- the nightly -------------------------------------------------------------------------------------------------

def t_runner_sync_reports_overlay_write_failure():
    fresh_root()
    _, _, runner, v1 = runner_fixture()
    VP.write(v1, ROOT)
    git(runner, "pull", "-q", "--ff-only", "origin", "main")
    git(runner, "config", VP.MARK_KEY, "true")
    import seat_sync
    with mock.patch.object(VP, "_write_blob", side_effect=OSError("fixture disk full")):
        rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc != 0 and "fixture disk full" in out and "IN SYNC" not in out,
       "a failed overlay write cannot report a successful runner sync: %s %s" % (rc, out))
    rc, out = quiet(seat_sync.main, ["--repo", runner])
    ok(rc == 0 and read(os.path.join(runner, "src/RimMandrake/Utils/tool.py")) == "v1\n",
       f"retry finishes the interrupted overlay update: {out}")


def t_runner_sync_refusal_records_not_ok():
    fresh_root()
    _, _, runner, v1 = runner_fixture()
    VP.write(v1, ROOT)
    VP._write_json(os.path.join(ROOT, VP.READING_REL), {"at": VP._now_iso(), "tip": v1})
    git(runner, "config", VP.MARK_KEY, "true")
    # Seed a passing sync first so runners.json starts ok: True and guarding() is True
    import seat_sync
    rc0, _ = quiet(seat_sync.main, ["--repo", runner])
    ok(rc0 == 0, "initial sync passes")
    rec0, _ = VP._read_json(os.path.join(ROOT, VP.RUNNERS_REL))
    key = os.path.realpath(runner)
    ok(rec0.get(key, {}).get("ok") is True, "initial sync recorded ok=True: %s" % rec0)
    ok(VP.guarding(ROOT)[0] is True, "guarding is True when runner ok=True: %s" % (VP.guarding(ROOT),))
    # Clear runners.json synced_at to prove refusal writes a fresh synced_at itself
    rec0[key].pop("synced_at", None)
    VP._write_json(os.path.join(ROOT, VP.RUNNERS_REL), rec0)
    # Now seat_sync refuses (rc=2): verified_pointer.sync must record ok=False, rc, synced_at, and refusal line
    refusal = "REFUSED: 1 dirty file(s) really overlap upstream's change: src/RimMandrake/Utils/tool.py"
    fake = lambda argv, **kw: subprocess.CompletedProcess(argv, 2, refusal + "\n", "")
    said = []
    rc1, last1 = VP.sync(runner, root=ROOT, say=said.append, runner=fake)
    ok(rc1 == 2 and last1 == refusal, "sync returns rc=2 and the refusal line: %s %r" % (rc1, last1))
    rec1, _ = VP._read_json(os.path.join(ROOT, VP.RUNNERS_REL))
    entry = rec1.get(key) or {}
    ok(entry.get("ok") is False and entry.get("rc") == 2 and bool(entry.get("synced_at"))
       and refusal in (entry.get("why") or ""),
       "refused seat_sync leaves runners.json ok=False with rc, synced_at and refusal line: %s" % entry)
    ok(VP.guarding(ROOT)[0] is False, "guarding turns False when runner ok=False: %s" % (VP.guarding(ROOT),))
    # A subsequent passing sync restores ok=True, guarding=True, and clears the prior refusal
    rc2, _ = quiet(seat_sync.main, ["--repo", runner])
    ok(rc2 == 0, "retry sync passes")
    rec2, _ = VP._read_json(os.path.join(ROOT, VP.RUNNERS_REL))
    entry2 = rec2.get(key) or {}
    ok(entry2.get("ok") is True and not entry2.get("why"), "passing sync clears prior refusal: %s" % entry2)
    ok(VP.guarding(ROOT)[0] is True, "guarding returns to True after passing retry: %s" % (VP.guarding(ROOT),))


def t_nightly_ends_a_running_mod_test_at_the_deadline():
    from pathlib import Path

    with tempfile.TemporaryDirectory(dir=TMP) as d:
        probe = Path(d, "selftest_slow.py")
        probe.write_text("import time\ntime.sleep(1)\nprint('PASS')\n")
        plan = {"deadline": time.monotonic() + 0.2}
        with mock.patch.object(RS, "_NIGHTLY", [plan]), mock.patch.object(RS, "_HARNESS", None):
            result = RS._run_one(probe)
        ok(result[1] == "UNMEASURED" and result[2] < 0.9 and "deadline" in result[3],
           "the nightly ends a running mod test at its deadline: %s" % (result[1:],))


def t_nightly_does_not_start_a_test_the_hour_cannot_hold():
    """2026-12-06 nightly: selftest_flowworks_stock (median ~1000 s) started with 59 s of the hour left and was cut:
    UNMEASURED, a red alarm for a test that nothing was wrong with. A test whose median is longer than what the hour
    has left is deferred to the weekly remainder pass instead of started; a test with no record still starts."""
    rec = rec_of({"src/RimMandrake/Utils/m_long.py": (3, 0, 1000.0), "src/RimMandrake/Utils/m_short.py": (3, 0, 5.0)})
    long_t, short_t, new_t = (RS.REPO_ROOT / ("src/RimMandrake/Utils/%s.py" % n) for n in ("m_long", "m_short", "m_new"))
    too_short = getattr(RS, "_hour_too_short", lambda _path: False)   # a runner without it reads red here, not a crash
    with mock.patch.object(RS, "_NIGHTLY", [{"deadline": time.monotonic() + 59, "rec": rec}]):
        ok(too_short(long_t), "a 1000 s test with 59 s of the hour left is not started")
        ok(not too_short(short_t), "a 5 s test with 59 s of the hour left is started")
        ok(not too_short(new_t), "a test with no record is started (its length is not known)")
    with mock.patch.object(RS, "_NIGHTLY", [None]):
        ok(not too_short(long_t), "outside a nightly nothing is held back")


def t_nightly_fits_one_hour():
    rec = rec_of({"d_fast.py": (3, 0, 10.0), "m_huge.py": (3, 0, 4000.0), "m_mid.py": (3, 1, 1000.0)})
    dk, mk, dl, ml = TB.nightly_plan(["d_fast.py"], ["m_huge.py", "m_mid.py"], rec, budget_s=3600)  # budget: fixture
    ok(dk == ["d_fast.py"] and mk == ["m_mid.py"] and ml == ["m_huge.py"], "the hour keeps what fits: %s" %
       ((dk, mk, dl, ml),))
    fresh_root()
    TB.write_left_out(dl, ml, "selftest", ROOT)
    with mock.patch.object(TB, "rm_root", return_value=ROOT):
        quiet(RS._nightly_left, [RS.REPO_ROOT / "src/RimMandrake/Utils/m_late.py"])
        doc, _ = TB.read_left_out(ROOT)
    ok("m_huge.py" in doc["mods"] and "src/RimMandrake/Utils/m_late.py" in doc["mods"],
       "a test the hour ended before joins the left-out list: %s" % doc)


def t_nightly_fits_on_the_check_line():
    """nightly_fits_one_hour: door checks fit on the check line's workers, mod tests on the runner's; the hour counts
    from the runner's start, less NIGHTLY_TAIL_S."""
    rec = rec_of({"d1.py": (3, 0, 1000.0), "d2.py": (3, 0, 1000.0), "d3.py": (3, 0, 1000.0), "d4.py": (3, 0, 1000.0)})
    dk, mk, dl, ml = TB.nightly_plan(["d1.py", "d2.py", "d3.py", "d4.py"], [], rec, budget_s=3600,  # budget: fixture
                                     door_workers=1, mod_workers=6)
    ok(len(dk) == 3 and len(dl) == 1, "one door check at a time: 3 of 4 checks of 1000 s fit the hour: %s" % ((dk, dl),))
    fresh_root()
    import nightly_scope as NS
    args = types.SimpleNamespace(remainder=False, workers=None)
    with mock.patch.object(P, "nightly_door_list", return_value={}), \
            mock.patch.object(NS, "tests_for", return_value={"tests": []}), \
            mock.patch.object(TB, "record", return_value=TB.Record()), \
            mock.patch.object(TB, "workers_now", return_value=(1, "fixture")), \
            mock.patch.object(RS, "_T0", time.monotonic() - 1000):
        plan, out = quiet(RS.nightly_plan, RS.REPO_ROOT, args)
    ok(plan is not None and abs(plan["deadline"] - (time.monotonic() - 1000 + TB.NIGHTLY_BUDGET_S - TB.NIGHTLY_TAIL_S))
       < 5, "the nightly's hour counts from the runner's start, less its end reserve: %s %r"
       % (plan and round(plan["deadline"] - time.monotonic()), out[-300:]))


def t_left_out_goes_to_the_weekly_pass():
    fresh_root()
    TB.write_left_out(["d1.py"], ["m1.py"], "selftest", ROOT)
    args = types.SimpleNamespace(remainder=True)
    with mock.patch.object(TB, "rm_root", return_value=ROOT):
        plan, _ = quiet(RS.nightly_plan, RS.REPO_ROOT, args)
    ok(plan and plan["door"] == {"d1.py"} and plan["mods"] == {"m1.py"} and plan["deadline"] is None,
       "the weekly pass runs only the left-out list, with no budget: %s" % plan)
    unit = read(os.path.join(HERE, "systemd", "rm-selftests-weekly.service"))
    ok("nightly_scope.py run --remainder" in unit,
       "the weekly unit runs the remainder pass on the clean clone via nightly_scope.py run --remainder")


def t_weekly_service_reports_failure():
    unit = read(os.path.join(HERE, "systemd", "rm-selftests-weekly.service"))
    exec_start = next(line.split("=", 1)[1] for line in unit.splitlines() if line.startswith("ExecStart="))
    command = shlex.split(exec_start.replace("%%", "%"))
    with tempfile.TemporaryDirectory(dir=TMP) as work:
        fake_clone = os.path.join(work, "unit_nightly_clone")
        write(os.path.join(work, "python3"), "#!/bin/sh\nexit 1\n", mode=0o755)
        # Stub git and isolate RM_NIGHTLY_CLONE so this test never fetches or checks out the live nightly clone.
        write(os.path.join(work, "git"), "#!/bin/sh\nprintf '%s\\n' \"$*\" >> git_args\nexit 0\n", mode=0o755)
        env = dict(os.environ, PATH=work + os.pathsep + os.environ["PATH"], RM_NIGHTLY_CLONE=fake_clone)
        result = subprocess.run(command, cwd=work, env=env, capture_output=True, text=True)
        log = read(os.path.join(work, "Transient", "selftests_weekly.log"))
        git_args = read(os.path.join(work, "git_args"))
    ok("exit 1" in log and result.returncode == 0
       and git_args.count(fake_clone) == 2 and "/home/mandrake/rm/nightly" not in git_args,
       "the weekly wrapper logs the failed run's status and exits 0 without touching the live nightly clone: %s %r"
       % (result.returncode, git_args))


def t_weekly_reds_route_to_build_cop():
    result = subprocess.run([sys.executable, os.path.join(HERE, "selftest_weekly_reds.py")],
                            capture_output=True, text=True, timeout=900,  # budget: danger=selftest_weekly_reds subprocess hang; evidence=11.6s on Guardian at load 17 (disk waits of its sqlite file), over 60s at load 50, 2026-12-22; longest=61s
                            stdin=subprocess.DEVNULL)
    ok(result.returncode == 0, "selftest_weekly_reds failed:\n%s\n%s" % (result.stdout[-800:], result.stderr[-400:]))


def t_record_skips_malformed_tip_line():
    fresh_root()
    path = os.path.join(ROOT, TB.TIP_RECORD_REL)
    write(path, '{"checks":42}\n{"checks":[{"test":"good.py","rc":0,"s":2}]}\n')
    rec = TB.Record()
    TB.read_tip(path, rec)
    ok(rec.skipped == 1 and rec.runs == {"good.py": 1}, "a malformed tip line is skipped and counted")


def t_nightly_catch_requires_previous_night_pass():
    fresh_root()
    path = os.path.join(ROOT, TB.NIGHTLY_RECORD_REL)
    write(path, '{"tests":{"deferred.py":["PASS",1]}}\n{"tests":{"other.py":["PASS",1]}}\n'
                '{"tests":{"deferred.py":["FAIL",1],"other.py":["FAIL",1]}}\n')
    rec = TB.Record()
    TB.read_nightly(path, rec)
    ok(rec.catches == {"deferred.py": 0, "other.py": 1}, "only a pass in the immediately preceding night earns a catch")


def t_record_counts_catches_not_noise():
    d = os.path.join(TMP, "logs")
    os.makedirs(d, exist_ok=True)
    door = os.path.join(d, "door.jsonl")
    with open(door, "w") as f:
        f.write(json.dumps({"result": "PUBLISHED abc", "checks": [{"test": "noisy.py", "rc": 1, "s": 2}]}) + "\n")
        f.write(json.dumps({"result": "REFUSED: 2 reds", "checks": [
            {"test": "catcher.py", "rc": 1, "s": 3},
            {"test": "catcher.py", "rc": 0, "s": 3},
            {"test": "second_red.py", "rc": 1, "s": 2},
            {"test": "quiet.py", "rc": 0, "s": 1},
        ]}) + "\n")
        f.write("not json\n")
    rec = TB.Record()
    TB.read_door(door, rec)
    ok(rec.catches["noisy.py"] == 0 and rec.runs["noisy.py"] == 1, "a red in a landed publish is no catch")
    ok(rec.catches["catcher.py"] == rec.catches["second_red.py"] == 0.5,
       "two distinct reds of a refused publish split one catch equally: %s" % rec.catches)
    ok(rec.runs["catcher.py"] == 1, "a check listed twice in one publish counts as one run")
    ok(rec.catches["quiet.py"] == 0 and rec.skipped == 1, "a green is no catch; a bad line is counted")
    tip = os.path.join(d, "tip.jsonl")
    with open(tip, "w") as f:
        f.write(json.dumps({"checks": [{"test": "t.py", "rc": 1, "s": 1}], "new_reds": ["t.py"]}) + "\n")
    TB.read_tip(tip, rec)
    ok(rec.catches["t.py"] == 1, "a new red at the tip is a catch")
    nightly = os.path.join(d, "nightly.jsonl")
    with open(nightly, "w") as f:
        f.write(json.dumps({"tests": {"n.py": ["PASS", 1], "s.py": ["FAIL", 1]}}) + "\n")
        f.write(json.dumps({"tests": {"n.py": ["FAIL", 1], "s.py": ["FAIL", 1]}}) + "\n")
    TB.read_nightly(nightly, rec)
    ok(rec.catches["n.py"] == 1 and rec.catches["s.py"] == 0, "a FAIL after a PASS is a catch; a standing FAIL is not")
    rec2 = TB.Record()
    TB.read_door(os.path.join(d, "absent.jsonl"), rec2)
    ok(rec2.sources[os.path.join(d, "absent.jsonl")] == "none yet", "a missing log reads as no record, not zero")


def t_pointer_pull_copies_the_project_pointer():
    """One tip check for the project: another machine copies its pointer, its reading, its red record and its catch log
    over ssh, never its runners; a source it cannot read, or a pointer or reading that does not parse, copies nothing."""
    import pointer_pull as PP
    fresh_root()
    src = os.path.join(TMP, "source rm")
    shutil.rmtree(src, ignore_errors=True)
    at = VP._now_iso()
    VP._write_json(os.path.join(src, VP.POINTER_REL), {"sha": "c" * 40, "at": at})
    VP._write_json(os.path.join(src, VP.READING_REL), {"at": at, "could_not_look": None})
    VP._write_json(os.path.join(src, "tip-check", "state.json"), {"reds_on_main": {"x.py": "red"}})
    write(os.path.join(src, "tip-check", "record.jsonl"), '{"test": "x.py", "seconds": 1}\n')
    VP._write_json(os.path.join(src, VP.RUNNERS_REL), {"/source-runner": {"ok": True}})
    calls = []

    def over_ssh(argv, **kw):
        calls.append(argv)
        # SSH joins command arguments before the remote shell parses them.
        command = shlex.split(" ".join(argv[argv.index("archmagi-wsl") + 1:]))
        if len(command) != 3 or command[:2] != ["cat", "--"]:
            return subprocess.CompletedProcess(argv, 1, b"", b"cat: No such file or directory")
        try:
            with open(command[2], "rb") as f:
                return subprocess.CompletedProcess(argv, 0, f.read(), b"")
        except FileNotFoundError:
            return subprocess.CompletedProcess(argv, 1, b"", b"cat: No such file or directory")

    (copied, why), out = quiet(PP.pull, "archmagi-wsl", root=ROOT, remote_root=src, runner=over_ssh)
    ok(why is None and sorted(copied) == sorted(PP.REQUIRED + PP.OPTIONAL), "pull copies the four files: %r %r" % (copied, why))
    ok(VP.sha(ROOT) == "c" * 40, "the copied pointer is this machine's pointer")
    ok("x.py" in TB.tip_reds(ROOT), "the tip check's red record is copied, so the door skips a red on main")
    ok(not os.path.exists(os.path.join(ROOT, VP.RUNNERS_REL)), "the source's runners are never copied")
    ok(calls and all(c[0] == "ssh" and "BatchMode=yes" in c and "archmagi-wsl" in c for c in calls),
       "each read is one batch-mode ssh to the source: %r" % calls[:1])
    ok(os.path.exists(os.path.join(ROOT, PP.PULLED_REL)), "a good pull writes its stamp")
    VP._write_json(os.path.join(ROOT, VP.RUNNERS_REL), {"/local": {"synced_at": at, "ok": True, "pointer": "c" * 40}})
    ok(VP.guarding(ROOT)[0], "the copied pointer guards with this machine's own runner synced to it")

    VP._write_json(os.path.join(src, VP.POINTER_REL), {"sha": "d" * 40, "at": at})
    os.remove(os.path.join(ROOT, PP.PULLED_REL))

    def down(argv, **kw):
        return subprocess.CompletedProcess(argv, 255, b"", b"ssh: connect to host archmagi-wsl: timed out")

    def hung(argv, **kw):
        ok(kw.get("timeout") == 60, "each SSH read has a 60-second timeout")
        raise subprocess.TimeoutExpired(argv, kw.get("timeout"))

    for name, fake in (("unreachable", down), ("hung", hung)):
        (copied, why), out = quiet(PP.pull, "archmagi-wsl", root=ROOT, remote_root=src, runner=fake)
        ok(why and not copied and VP.sha(ROOT) == "c" * 40, "a %s source copies nothing: %r" % (name, why))
    ok(not os.path.exists(os.path.join(ROOT, PP.PULLED_REL)), "a failed pull writes no stamp")
    VP._write_json(os.path.join(src, VP.POINTER_REL), {"at": at})
    (copied, why), _ = quiet(PP.pull, "archmagi-wsl", root=ROOT, remote_root=src, runner=over_ssh)
    ok(why and not copied and VP.sha(ROOT) == "c" * 40, "a pointer with no sha copies nothing: %r" % why)
    VP._write_json(os.path.join(src, VP.POINTER_REL), {"sha": "d" * 40, "at": at})
    os.remove(os.path.join(src, VP.READING_REL))
    (copied, why), _ = quiet(PP.pull, "archmagi-wsl", root=ROOT, remote_root=src, runner=over_ssh)
    ok(why and not copied and VP.sha(ROOT) == "c" * 40, "a missing reading copies nothing, the pointer included: %r" % why)
    stale = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - TB.POINTER_FRESH_S - 100))
    VP._write_json(os.path.join(src, VP.READING_REL), {"at": stale})
    os.remove(os.path.join(src, "tip-check", "state.json"))
    (copied, why), _ = quiet(PP.pull, "archmagi-wsl", root=ROOT, remote_root=src, runner=over_ssh)
    ok(why is None and "state.json" not in copied and VP.sha(ROOT) == "d" * 40,
       "an absent optional file is skipped, the rest copied: %r %r" % (copied, why))
    ok(not VP.guarding(ROOT)[0], "a stale source reading, copied as it is, does not guard")

    order = []
    rc, _ = quiet(PP.run, "archmagi-wsl", "/clone", root=ROOT, remote_root=src, runner=down,
                  sync=lambda repo, root=None, say=print: (order.append(("sync", repo)) or (0, "synced")))
    ok(rc == 3 and order == [("sync", "/clone")], "run syncs the runner even when the pull fails, and says 3: %r %r" % (rc, order))
    order.clear()
    rc, _ = quiet(PP.run, "archmagi-wsl", "/clone", root=ROOT, remote_root=src, runner=over_ssh,
                  sync=lambda repo, root=None, say=print: (order.append(("sync", repo)) or (1, "refused")))
    ok(rc == 1 and order == [("sync", "/clone")], "run gives the sync's failure: %r" % rc)


def t_maturation_page_shows_door_time():
    """maturation_page_shows_door_time: the line is right on a fixture log and reading; a source that cannot be read
    says COULD NOT LOOK, never 0; the page carries the line."""
    fresh_root()
    log = os.path.join(TMP, "logs", "door_time.jsonl")
    rows = [("on: 120 s", s) for s in (10, 20, 30, 40, 50, 60, 70, 80, 90, 100)]
    rows += [("off: no runner clone synced", 999), (None, 888)]       # not under the budget: not in the line
    write(log, "".join(json.dumps({"budget": b, "total_s": s, "result": "PUBLISHED x"}) + "\n" for b, s in rows)
          + "not json\n" + json.dumps({"budget": "on: 120 s", "result": "ERROR: X"}) + "\n")   # no total_s: left out
    write(os.path.join(ROOT, "tip-check", "reading.json"), json.dumps({"at": "2026-12-05T03:48:12+00:00", "seconds": 384.0}))
    line = TB.door_time_line(root=ROOT, door_log=log)
    ok(all(w in line for w in ("10 publishes", "median 55 s", "90th percentile 90 s", "worst 100 s", "budget 120 s",
                               "384 s", "budget %d s" % TB.TIP_BUDGET_S)), "the line holds count, median, p90, worst, both budgets: %s" % line)
    ok("COULD NOT LOOK" not in line and "999" not in line and "888" not in line, "a readable line has no COULD NOT LOOK: %s" % line)
    # a missing log and a missing reading each say so, and print no 0
    line = TB.door_time_line(root=os.path.join(TMP, "norm"), door_log=os.path.join(TMP, "nolog.jsonl"))
    ok(line.count("COULD NOT LOOK") == 2 and " 0 " not in line and "median" not in line,
       "a missing log and a missing reading each say COULD NOT LOOK, never 0: %s" % line)
    # a log with no publish under the budget is a measured zero, said in words
    write(log, json.dumps({"budget": "off: x", "total_s": 5}) + "\n")
    line = TB.door_time_line(root=ROOT, door_log=log)
    ok("no publish" in line and "COULD NOT LOOK" not in line.split("Tip check")[0], "an empty budgeted set is a measured zero: %s" % line)
    # a reading with no number
    write(os.path.join(ROOT, "tip-check", "reading.json"), json.dumps({"at": "x", "could_not_look": "git failed"}))
    ok("COULD NOT LOOK" in TB.door_time_line(root=ROOT, door_log=log).split("Tip check")[1], "a reading with no seconds says COULD NOT LOOK")
    # no log named at all (None) is COULD NOT LOOK too
    ok("COULD NOT LOOK" in TB.door_time_line(root=ROOT, door_log=""), "no door log named: COULD NOT LOOK")
    # the page carries the line, from the same module: the page's own door_time reads the fixtures, and its build puts
    # that line in both the Markdown and the HTML. In-process on a page dict of no mod: a page gathered from this repo
    # read every concept folder (306 files) and imported the page's whole closure, so an edit of any mod's record on
    # main selected this 50 s test at the door (2026-12-14..20: 563 selections, 103 runs)
    import datetime as dt
    import maturation_now as MN
    import maturation_nonmod as MNM
    write(log, json.dumps({"budget": "on: 120 s", "total_s": 7}) + "\n")
    write(os.path.join(ROOT, "tip-check", "reading.json"), json.dumps({"seconds": 33.0}))
    with mock.patch.dict(os.environ, PUBLISH_TIMING_LOG=log, PUBLISH_RM_ROOT=ROOT):
        line = MN.door_time(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
    now = time.time()
    d = {"mods": [], "others": [], "held": {"total": 0, "counted": 0, "counted_files": 0, "uncounted": [], "per_mod": {}},
         "needs": {"mandrake": [], "conductor": [], "pipeline": []}, "now": now, "errors": [], "convergence": None,
         "intake": {"count": 0, "questions_total": 0}, "nonmod": MNM.section(MNM.off_stores("fixture"), now),
         "door_time": line}
    md, page = MN.build(d, dt.datetime.fromtimestamp(now, dt.timezone.utc))
    want = ("Publish door: 1 publish ran with the budget on: median 7 s",
            "Tip check: its last pass took 33 s (budget %d s)" % TB.TIP_BUDGET_S)
    ok(all(w in line and w in md and w in page for w in want),
       "the Maturation page carries the door time line in its Markdown and HTML: %s" % line)


def t_nightly_yields_to_the_machine_line():
    """nightly_yields_to_the_machine_line: the nightly keeps one check running always, and starts another only while the
    machine load plus one launch's room is under the launch line; the door phase and the mod pool both ask. 2026-12-14
    3:30 AM PST: six at a time took 7.1 of Archmagi's 13.3 busy CPUs and held two mods' fix runs behind the line."""
    import threading
    import nightly_room as NR
    cfg = {"machine_load_per_core": 1.25, "load_per_run": 2}
    under = {"load1": 10.0, "load5": 15.0, "load15": 15.0, "cores": 14}         # 15 + 2 = 17 < 17.5
    near = {"load1": 10.0, "load5": 15.6, "load15": 15.0, "cores": 14}          # 17.6: a launch would not fit
    ok(NR.room(under, cfg)[0] is True and NR.room(near, cfg)[0] is False,
       "room: under the line by one launch's room, else not: %s / %s" % (NR.room(under, cfg), NR.room(near, cfg)))
    ok(NR.room({"could_not_look": "x"}, cfg)[0] is None and NR.room(under, {"machine_load_per_core": 1.25})[0] is None,
       "room: a reading or a load_per_run that cannot be read is no verdict")
    now = [0.0]
    box = {"r": near}
    y = NR.Yield(read=lambda: box["r"], cfg=cfg, clock=lambda: now[0], out=io.StringIO(), poll_s=0.01)
    ok(y.may_start(0), "the floor: with nothing of its own running the sweep starts one even at the line")
    ok(not y.may_start(1), "at the line the sweep starts no second check")
    box["r"], now[0] = under, now[0] + NR.READ_S
    ok(y.may_start(1) and y.may_start(5), "under the line by a launch's room the sweep starts more")
    box["r"], now[0] = {"could_not_look": "fixture"}, now[0] + NR.READ_S
    ok(y.may_start(3), "a load that cannot be read is said and the sweep runs on its own bound")
    # the door phase: threads wait for their turn; the deadline defers
    box["r"], now[0] = near, now[0] + NR.READ_S
    y2 = NR.Yield(read=lambda: box["r"], cfg=cfg, out=io.StringIO(), poll_s=0.01)
    ok(y2.enter(None), "the first door check enters at once")
    ok(not y2.enter(time.monotonic() + 0.1), "a second door check at the line waits, and the deadline defers it")
    y2.leave()
    ok(y2.enter(time.monotonic() + 0.1), "when the first leaves, the next enters (the floor)")
    y2.leave()
    # A wait can wake late even if its sleep was capped. The floor must still respect the deadline.
    now[0] = 99.0
    waiting = NR.Yield(read=lambda: near, cfg=cfg, clock=lambda: now[0], out=io.StringIO())
    ok(waiting.enter(None), "the fixture starts one door check at high load")
    sleeps = []

    def wake_late(seconds):
        sleeps.append(seconds)
        now[0] = max(now[0] + seconds, 101.0)
        waiting.leave()

    with mock.patch.object(NR.time, "sleep", side_effect=wake_late):
        admitted = waiting.enter(100.0)
    ok(not admitted and waiting.live == 0, "room opening after the deadline does not admit the waiting check")
    ok(sleeps == [1.0], "the room wait sleeps only up to the time left: %s" % sleeps)

    # An under-line sample that finishes after the deadline cannot admit a second check either.
    now[0] = 99.0

    def slow_read():
        now[0] = 101.0
        return under

    sampling = NR.Yield(read=slow_read, cfg=cfg, clock=lambda: now[0], out=io.StringIO())
    ok(sampling.enter(None), "the fixture starts one door check before the load sample")
    ok(not sampling.enter(100.0) and sampling.live == 1, "a load sample crossing the deadline admits no check")
    # the line comes from the store through nightly_scope, never from the runner's own (fixture) settings: 2026-12-14
    # 4:01 AM PST the first hand sweep held at a line of 14 (the fixture's 1.0 per core) while the store said 17.5
    with mock.patch.dict(os.environ, {NR.ENV: ""}):
        blind = NR.Yield(read=lambda: under, out=io.StringIO())
        got = blind.reading()
        ok(got[0] is None and NR.ENV in got[1] and blind.may_start(3),
           "with no line handed down the yield could not look and the sweep runs on its own bound: %s" % (got,))
    with mock.patch.dict(os.environ, {NR.ENV: json.dumps({"machine_load_per_core": 1.25, "load_per_run": 2})}):
        ok(NR.Yield(read=lambda: under, out=io.StringIO()).reading()[0] is True
           and NR.Yield(read=lambda: near, out=io.StringIO()).reading()[0] is False,
           "the yield reads the line handed down in %s" % NR.ENV)
    store = {"ticket_lane.machine_load_per_core": 1.25, "ticket_lane.load_per_run": 2.0}
    text, why = NR.line_env(setting=store.__getitem__)
    ok(text is not None and json.loads(text) == {"machine_load_per_core": 1.25, "load_per_run": 2.0},
       "line_env reads both numbers from the store: %s %s" % (text, why))
    ok(NR.line_env(setting=lambda name: {}[name])[0] is None, "a store that cannot be read is no line")
    import nightly_scope as NS
    seen = []
    with mock.patch.object(NS, "refresh_clone", return_value=None):
        quiet(NS.run, ROOT, clone=os.path.join(TMP, "nightly_clone"), origin="/nonexistent", remainder=True,
              runner=lambda argv, **kw: seen.append(kw["env"].get(NR.ENV)) or types.SimpleNamespace(returncode=0),
              line_reader=lambda: ('{"machine_load_per_core": 1.25, "load_per_run": 2.0}', None))
    ok(seen and seen[0] and json.loads(seen[0])["machine_load_per_core"] == 1.25,
       "nightly_scope.run hands the store's line to the runner: %s" % seen)
    # the log: a floor start says nothing; a hold and its end are said at most once a SAY_S
    log = io.StringIO()
    t = [0.0]
    box2 = {"r": near}
    y3 = NR.Yield(read=lambda: box2["r"], cfg=cfg, clock=lambda: t[0], out=log)
    for i in range(6):
        y3.may_start(0)
        y3.may_start(1)
        t[0] += NR.READ_S
        box2["r"] = under if i % 2 else near
        y3.may_start(1)
        t[0] += NR.READ_S
    ok(log.getvalue().count("\n") <= 2, "a flapping line says at most a hold and its end per SAY_S: %r" % log.getvalue())
    # wiring: the mod pool asks the shared yield only in a nightly; the door phase of a nightly runs one at a time at
    # the line
    held = NR.Yield(read=lambda: near, cfg=cfg, out=io.StringIO(), poll_s=0.05)
    room_to_start = getattr(RS, "_room_to_start", None)
    ok(room_to_start is not None, "run_selftests has _room_to_start, the mod pool's question")
    if room_to_start is not None:
        with mock.patch.object(NR, "_SHARED", [held]), mock.patch.object(RS, "_NIGHTLY", [{"deadline": None}]):
            ok(room_to_start(0) and not room_to_start(1), "the nightly's mod pool holds at one running at the line")
        with mock.patch.object(NR, "_SHARED", [held]), mock.patch.object(RS, "_NIGHTLY", [None]):
            ok(room_to_start(4), "outside a nightly the pool is not held by the line")
    fresh_root()
    tree = os.path.join(TMP, "nightly_room")
    os.makedirs(tree, exist_ok=True)
    log = os.path.join(tree, "spans.log")
    body = ("t0 = time.time(); time.sleep(0.4)\n"
            "open(%r, 'a').write('%%f %%f\\n' %% (t0, time.time()))\n" % log)
    checks = [check_script(tree, "n%d.py" % i, body) for i in range(3)]
    for wide, yld in (("at the line", held), ("under the line", NR.Yield(read=lambda: under, cfg=cfg,
                                                                           out=io.StringIO(), poll_s=0.05))):
        if os.path.exists(log):
            os.remove(log)
        with mock.patch.object(NR, "_SHARED", [yld]), mock.patch.object(TS, "checks_n", return_value=3):
            quiet(P._run_tree_checks, tree, {"checks": list(checks)}, nightly=True, max_workers=3)
        spans = [tuple(map(float, ln.split())) for ln in open(log).read().split("\n") if ln.strip()]
        most = max(sum(1 for a, b in spans if a <= s < b) for s, _e in spans) if spans else 0
        if wide == "at the line":
            ok(len(spans) == 3 and most == 1, "a nightly's door checks at the line run one at a time: %d ran, %d at "
               "once" % (len(spans), most))
        else:
            ok(len(spans) == 3 and most >= 2, "a nightly's door checks under the line run beside each other: %d ran, "
               "%d at once" % (len(spans), most))


def main():
    tests = [t_door_fits_its_budget, t_door_fits_the_shortest_first, t_door_runs_the_checks_near_the_change_first, t_door_skips_red_on_main, t_door_never_waits_for_a_slot,
             t_door_runs_a_class_guard_first, t_door_never_defers_a_cheap_class_guard, t_door_cuts_a_check_at_the_budget, t_door_never_defers_an_edited_check, t_a_red_at_the_door_still_refuses,
             t_door_keeps_its_budget_when_the_pointer_is_stale, t_door_counts_from_the_publish_start,
             t_fit_uses_the_checks_free_now, t_a_budgeted_check_starts_only_if_it_can_finish, t_tip_check_fits_its_budget,
             t_nightly_fits_on_the_check_line,
             t_guard_requires_current_runner_and_successful_reading, t_one_setting_restores_today, t_tip_check_moves_the_pointer_on_green, t_a_check_that_could_not_look_is_unmeasured_at_the_door,
             t_tip_check_holds_the_pointer_on_a_check_that_could_not_look,
             t_nightly_door_checks_results_row_reads_unmeasured_for_a_check_that_could_not_look, t_tip_check_red_holds_the_pointer, t_tip_check_reopens_a_closed_fix_ticket, t_tip_check_does_not_reopen_for_stale_tip, t_tip_check_runs_under_the_door_bypass, t_tip_check_clears_its_alarm_on_green,
             t_verifiers_do_not_overlap_on_shared_lock, t_verifier_caps_its_worker_pool,
             t_tip_check_carries_green_checks_while_red_holds_pointer,
             t_tip_check_moves_the_pointer_to_the_commit_before_a_break, t_tip_check_rescues_a_held_pointer_at_once,
             t_tip_check_discards_a_fallback_without_held_reds,
             t_tip_check_holds_no_pointer_for_a_red_with_no_break, t_tip_check_confirms_every_red_of_a_pass,
             t_tip_check_reads_a_landed_fix_first, t_tip_check_ejects_a_break,
             t_tip_check_ejects_only_a_clean_green_revert, t_tip_check_never_reverts_its_own_revert,
             t_tip_check_ejects_a_commit_once_a_day, t_one_setting_restores_the_hold,
             t_tip_check_retries_failed_ticket_commands, t_tip_check_alone_uses_record_order, t_tip_check_reuses_revert_inputs_for_suspects, t_tip_check_shares_ledger_reads, t_tip_check_fallback_single_check_keeps_deadline, t_tip_check_skips_redundant_fix_first, t_tip_check_fallback_uses_landing_selection, t_tip_check_reads_timing_record_once, t_tip_check_refreshes_timing_after_append,
             t_tip_check_accepts_green_solo_rerun, t_tip_check_ejected_red_starts_no_rescue,
             t_tip_check_resumes_pinned_pass, t_tip_check_retries_deadline_cut_alone,
             t_tip_check_drains_a_large_cut_set_in_budget, t_tip_check_starts_the_pointer, t_tip_check_waits_for_code, t_tip_check_red_on_main_files_its_fix_ticket, t_tip_check_alarm_carries_a_reason_without_fail_lines, t_runner_clone_runs_verified_code, t_runner_clone_hides_unverified_added_code, t_runner_show_names_overlaid_paths, t_runner_code_ref_reads_overlay_pointer, t_runner_clone_leaves_mod_code_at_head, t_runner_clone_parks_a_hand_path, t_runner_overlay_refuses_incompatible_imports, t_runner_publish_keeps_verified_code,
             t_runner_displaced_move_keeps_overlay_recorded,
             t_runner_reset_worktree_rolls_back_on_mixed_reset_failure,
             t_runner_clone_holds_rules_with_their_code, t_runner_sync_is_one_command,
             t_runner_sync_refusal_records_not_ok,
             t_a_runner_read_never_sees_head_bytes_during_sync,
             t_runner_sync_reports_overlay_write_failure, t_nightly_ends_a_running_mod_test_at_the_deadline,
             t_nightly_does_not_start_a_test_the_hour_cannot_hold,
             t_nightly_fits_one_hour, t_nightly_yields_to_the_machine_line, t_left_out_goes_to_the_weekly_pass, t_weekly_service_reports_failure,
             t_weekly_reds_route_to_build_cop,
             t_record_skips_malformed_tip_line, t_nightly_catch_requires_previous_night_pass, t_record_counts_catches_not_noise,
             t_pointer_pull_copies_the_project_pointer, t_maturation_page_shows_door_time]
    names = set(sys.argv[1:])           # optional: run only the named tests (a mutation pass names one)
    unknown = sorted(names - {t.__name__ for t in tests})
    if unknown:                         # a misspelt or absent case would otherwise run nothing and read OK
        print("COULD NOT LOOK: no such test: %s" % ", ".join(unknown))
        sys.exit(2)
    try:
        for t in [t for t in tests if not names or t.__name__ in names]:
            before = len(FAILS)
            try:
                t()
            except Exception as e:  # noqa: BLE001 - a crash of one test is that test's FAIL
                import traceback
                traceback.print_exc()
                FAILS.append("%s crashed: %s: %s" % (t.__name__, type(e).__name__, e))
                print("FAIL %s crashed: %s" % (t.__name__, e))
            print("%s %s" % ("PASS" if len(FAILS) == before else "FAIL", t.__name__))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("%s: %d failure(s)" % ("FAILED" if FAILS else "OK", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
