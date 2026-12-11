#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_FIX_TIP_CHECK_DRAINS_DEADLINE_CUT_ONE_PER_RUN.

Boundary: design/specs/2026-12-04-test-time-budgets/boundary.md
Promise: tip_check_drains_a_large_cut_set_in_budget

Scenarios (all on isolated local Git fixtures and a temporary RM root; no live state read or written):
1. drains_50_cut_checks_in_600s_budget: a pinned state with 50 checks in state.deadline_cut (1 s recorded each) and a
   600 s budget drains all 50 in one run (1 lone full attempt + the other 49 fitted into the remaining budget) and
   moves the verified pointer. (Red on parent: runs 1 check and leaves 49.)
2. only_started_and_cut_check_joins_deadline_cut: when one check starts and is cut by the deadline while other checks
   never start (deferred), only the check that started and was cut joins state.deadline_cut. (Red on parent: every
   deferred check joins state.deadline_cut.)
3. truly_slow_cut_check_gets_lone_full_attempt_next_run: a check that truly exceeds the budget gets its lone full
   attempt with no deadline on the next run; if that lone attempt exhausts the budget, no second check runs past it,
   and the following run finishes the remaining checks and moves the pointer.
4. lone_attempt_within_budget_then_fits_remaining_checks: when the lone cut check finishes with budget left, the same
   run fits and runs the other open checks inside the remaining budget and moves the pointer.
5. lone_attempt_leaves_oversized_check_pending: an 8 s estimate fits the original 10 s budget, but stays pending
   when the lone attempt consumes 6 s.
"""
import atexit
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from unittest import mock

TMP = tempfile.mkdtemp(prefix="selftest_accept_tip_cut_")
atexit.register(lambda: shutil.rmtree(TMP, ignore_errors=True))

os.environ["PUBLISH_RM_ROOT"] = os.path.join(TMP, "rm")
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ.pop("PUBLISH_TIMING_LOG", None)
os.environ.pop("RM_PUBLISH_CHECK_SLOT_HELD", None)
os.makedirs(os.environ["PUBLISH_RM_ROOT"], exist_ok=True)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import publish as P            # noqa: E402
import test_budget as TB       # noqa: E402
import time_budget             # noqa: E402
import tip_check as TC         # noqa: E402
import verified_pointer as VP  # noqa: E402

ROOT = os.environ["PUBLISH_RM_ROOT"]


def git(cwd, *a):
    r = subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True, timeout=time_budget.CALL_S)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr))
    return r.stdout.strip()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def fresh_root():
    shutil.rmtree(ROOT, ignore_errors=True)
    os.makedirs(ROOT, exist_ok=True)


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        out = fn(*a, **k)
    return out, buf.getvalue()


@contextlib.contextmanager
def _checkout(top, rev):
    d = tempfile.mkdtemp(dir=TMP, prefix="tree_")
    git(top, "worktree", "add", "-q", "--detach", d, rev)
    try:
        yield d
    finally:
        git(top, "worktree", "remove", "--force", d)


def make_fixture(name, check_bodies):
    """-> (clone, first_sha, tip_sha): bare origin + clone with `check_bodies` ({filename: python source})."""
    base = os.path.join(TMP, name)
    origin, clone = os.path.join(base, "origin.git"), os.path.join(base, "clone")
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True, timeout=time_budget.CALL_S)
    subprocess.run(["git", "clone", "-q", origin, clone], check=True, capture_output=True, timeout=time_budget.CALL_S)
    git(clone, "config", "user.email", "t@t")
    git(clone, "config", "user.name", "t")
    git(clone, "checkout", "-q", "-b", "main")
    write(os.path.join(clone, "a.txt"), "v1\n")
    rows = []
    for fname, body in check_bodies.items():
        write(os.path.join(clone, fname), body)
        rows.append({"test": fname, "inputs": ["a.txt"]})
    write(os.path.join(clone, P.TREE_CHECKS), json.dumps({"checks": rows}))
    git(clone, "add", "-A")
    git(clone, "commit", "-qm", "base")
    git(clone, "push", "-q", "origin", "main")
    first = git(clone, "rev-parse", "HEAD")
    write(os.path.join(clone, "a.txt"), "v2\n")
    git(clone, "commit", "-qam", "tip")
    git(clone, "push", "-q", "origin", "main")
    tip = git(clone, "rev-parse", "HEAD")
    return clone, first, tip


def seed_record(durations):
    """Write a tip-check/record.jsonl giving each check its recorded median seconds."""
    rec_path = os.path.join(ROOT, TB.TIP_RECORD_REL)
    os.makedirs(os.path.dirname(rec_path), exist_ok=True)
    checks = [{"test": t, "s": float(s), "rc": 0} for t, s in durations.items()]
    with open(rec_path, "w", encoding="utf-8") as f:
        f.write(json.dumps({"at": "2026-12-08T00:00:00+00:00", "tip": "0" * 40, "checks": checks, "new_reds": []}) + "\n")
    # a nightly FAIL of each check gives it a recorded red, so EVER RED OR CHEAP keeps every check and these cases read
    # the drain alone (design/specs/2026-12-11-tests-earn-their-place/boundary.md)
    night = os.path.join(ROOT, TB.NIGHTLY_RECORD_REL)
    os.makedirs(os.path.dirname(night), exist_ok=True)
    with open(night, "w", encoding="utf-8") as f:
        f.write(json.dumps({"at": "2026-12-07T00:00:00Z", "tests": {t: ["FAIL", float(s)] for t, s in durations.items()}})
                + "\n")


def write_state(doc):
    path = os.path.join(ROOT, TC.STATE_REL, "state.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, sort_keys=True)


def read_state():
    path = os.path.join(ROOT, TC.STATE_REL, "state.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def run_tip(clone, *, budget_s, workers=3):
    with mock.patch.object(P, "full_head_tree", side_effect=lambda top, rev, **k: _checkout(top, rev)), \
            mock.patch.object(P, "RM_ROOT", ROOT), \
            mock.patch.object(P, "refresh_reds", return_value={}), \
            mock.patch.object(TB, "workers_now", return_value=(workers, "fixture")):
        return quiet(TC.check, clone, root=ROOT, fetch=False, budget_s=budget_s,
                     alarm_fn=lambda *a, **k: None, ticket_fn=lambda *a, **k: True)


def drains_50_cut_checks_in_600s_budget():
    fresh_root()
    names = ["check_%02d.py" % i for i in range(50)]
    bodies = {n: "print('ok')\n" for n in names}
    clone, first, tip = make_fixture("fifty_cut", bodies)
    VP.write(first, ROOT)
    seed_record({n: 1.0 for n in names})
    write_state({
        "tip": tip,
        "base": first,
        "finished": False,
        "done": [],
        "green_at": [],
        "deadline_cut": list(names),
    })

    reading, out = run_tip(clone, budget_s=600, workers=3)      # budget: fixture
    state = read_state()
    assert len(reading["ran"]) == 50, "expected all 50 checks to run, got %d (left=%d): %s" % (
        len(reading["ran"]), reading["left"], out[-400:])
    assert len(reading["green"]) == 50, "expected 50 green checks, got %d" % len(reading["green"])
    assert reading["left"] == 0, "expected 0 left, got %d" % reading["left"]
    assert reading["moved"] is True and VP.sha(ROOT) == tip, "expected pointer to move to %s, got %s (moved=%s)" % (
        tip[:12], VP.sha(ROOT), reading["moved"])
    assert state.get("deadline_cut") == [], "expected deadline_cut empty after draining, got %s" % state.get("deadline_cut")


def only_started_and_cut_check_joins_deadline_cut_and_retries_alone():
    fresh_root()
    started_dir = os.path.join(TMP, "started_marks")
    os.makedirs(started_dir, exist_ok=True)
    bodies = {
        "check_a_slow.py": (
            "import os, time\n"
            "open(%r, 'w').close()\n"
            "time.sleep(3.5)\n"
            "print('ok slow')\n"
        ) % os.path.join(started_dir, "check_a_slow.py"),
    }
    fast_names = ["check_b_fast_%d.py" % i for i in range(1, 5)]
    for n in fast_names:
        bodies[n] = (
            "open(%r, 'w').close()\n"
            "print('ok fast')\n"
        ) % os.path.join(started_dir, n)
    clone, first, tip = make_fixture("cut_and_retry", bodies)
    VP.write(first, ROOT)
    # Seed 0.2 s median so TB.fit admits all 5 checks into the 2.0 s budget, with check_a_slow.py ordered first.
    seed_record({n: 0.2 for n in bodies})

    # Run 1: check_a_slow.py starts and is cut by the 2.0 s deadline; check_b_fast_1..4 never start (deferred).
    r1, out1 = run_tip(clone, budget_s=2.0, workers=1)          # budget: fixture
    st1 = read_state()
    assert not r1["moved"] and VP.sha(ROOT) == first, "pointer must stay after cut run: %s" % out1[-400:]
    assert os.path.exists(os.path.join(started_dir, "check_a_slow.py")), "check_a_slow.py should have started"
    for n in fast_names:
        assert not os.path.exists(os.path.join(started_dir, n)), "%s should not have started (deferred)" % n
    assert st1.get("deadline_cut") == ["check_a_slow.py"], (
        "only the started-and-cut check may join deadline_cut, got %s" % st1.get("deadline_cut"))

    # Run 2: budget is still 2.0 s, shorter than check_a_slow.py's 3.5 s runtime.
    # check_a_slow.py still gets its lone full attempt with no deadline and finishes green;
    # because it consumed the whole 2.0 s budget, no second check starts past the budget.
    r2, out2 = run_tip(clone, budget_s=2.0, workers=1)          # budget: fixture
    st2 = read_state()
    assert r2["ran"] == ["check_a_slow.py"] and r2["green"] == ["check_a_slow.py"], (
        "expected lone full attempt of check_a_slow.py to finish green: %s %s" % (r2, out2[-400:]))
    assert not r2["moved"] and VP.sha(ROOT) == first, "pointer stays while 4 fast checks remain"
    assert r2["left"] == 4, "expected 4 remaining checks after exhausted lone attempt, got %d" % r2["left"]
    assert st2.get("deadline_cut") == [], "expected deadline_cut cleared after lone attempt, got %s" % st2.get("deadline_cut")
    for n in fast_names:
        assert not os.path.exists(os.path.join(started_dir, n)), "%s must not run past budget after lone attempt" % n

    # Run 3: deadline_cut is empty; all 4 remaining fast checks run and the pointer moves.
    r3, out3 = run_tip(clone, budget_s=20.0, workers=1)         # budget: fixture
    assert sorted(r3["green"]) == sorted(fast_names), "expected 4 fast checks green: %s" % r3
    assert r3["moved"] is True and VP.sha(ROOT) == tip, "expected pointer to move on run 3: %s %s" % (r3, out3[-400:])


def lone_attempt_within_budget_then_fits_remaining_checks():
    fresh_root()
    bodies = {"check_a_cut.py": "print('ok cut')\n"}
    for i in range(1, 5):
        bodies["check_b_open_%d.py" % i] = "print('ok open')\n"
    clone, first, tip = make_fixture("lone_then_fit", bodies)
    VP.write(first, ROOT)
    seed_record({n: 1.0 for n in bodies})
    write_state({
        "tip": tip,
        "base": first,
        "finished": False,
        "done": [],
        "green_at": [],
        "deadline_cut": ["check_a_cut.py"],
    })

    calls = []
    real_run = TC._run

    def spy_run(tree, checks, what, timeout_s, deadline, estimate=None, max_workers=None):
        calls.append(([c["test"] for c in checks], deadline is None, max_workers))
        return real_run(tree, checks, what, timeout_s, deadline, estimate=estimate, max_workers=max_workers)

    with mock.patch.object(TC, "_run", side_effect=spy_run):
        r, out = run_tip(clone, budget_s=60.0, workers=3)       # budget: fixture
    assert len(calls) == 2, "expected 2 _run phases (lone attempt then budgeted fit), got %s" % calls
    assert calls[0] == (["check_a_cut.py"], True, 1), "phase 1 must run cut check alone with no deadline: %s" % (calls[0],)
    assert sorted(calls[1][0]) == ["check_b_open_%d.py" % i for i in range(1, 5)] and calls[1][1] is False and calls[1][2] == 3, (
        "phase 2 must fit remaining checks inside budget on verifier workers: %s" % (calls[1],))
    assert len(r["ran"]) == 5 and len(r["green"]) == 5 and r["moved"] is True and VP.sha(ROOT) == tip, (
        "expected all 5 checks green and pointer moved in one run: %s %s" % (r, out[-400:]))



def lone_attempt_leaves_oversized_check_pending():
    fresh_root()
    cut, pending = "check_a_cut.py", "check_b_pending.py"
    clone, first, tip = make_fixture("remaining_budget", {cut: "print('ok')\n", pending: "print('ok')\n"})
    VP.write(first, ROOT)
    seed_record({cut: 1.0, pending: 8.0})
    write_state({
        "tip": tip,
        "base": first,
        "finished": False,
        "done": [],
        "green_at": [],
        "deadline_cut": [cut],
    })

    elapsed = 0.0
    real_run = TC._run
    start = time.monotonic()

    def run_and_advance(*args, **kwargs):
        nonlocal elapsed
        result = real_run(*args, **kwargs)
        elapsed = 6.0
        return result

    # Advance only the tip-check clock after the lone attempt. The fixture subprocesses use real time.
    with mock.patch.object(TC, "time", wraps=time) as clock, \
            mock.patch.object(TC, "_run", side_effect=run_and_advance):
        clock.monotonic.side_effect = lambda: start + elapsed
        reading, out = run_tip(clone, budget_s=10.0, workers=1)  # budget: fixture

    assert reading["ran"] == [cut] and reading["green"] == [cut] and reading["left"] == 1, (
        "8 s check must stay pending with 4 s left: %s %s" % (reading, out[-400:]))
    assert not reading["moved"] and VP.sha(ROOT) == first, "pointer must stay while the oversized check is pending"


SCENARIOS = [
    drains_50_cut_checks_in_600s_budget,
    only_started_and_cut_check_joins_deadline_cut_and_retries_alone,
    lone_attempt_within_budget_then_fits_remaining_checks,
    lone_attempt_leaves_oversized_check_pending,
]


def main():
    failed = 0
    for fn in SCENARIOS:
        try:
            fn()
            print("PASS  %s" % fn.__name__)
        except Exception as e:
            failed += 1
            print("FAIL  %s: %s: %s" % (fn.__name__, type(e).__name__, e))
    if failed:
        print("RESULT: FAIL (%d/%d failed)" % (failed, len(SCENARIOS)))
        return 1
    print("RESULT: PASS (%d/%d passed)" % (len(SCENARIOS), len(SCENARIOS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
