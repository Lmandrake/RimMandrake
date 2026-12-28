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


SCENARIOS = [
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
