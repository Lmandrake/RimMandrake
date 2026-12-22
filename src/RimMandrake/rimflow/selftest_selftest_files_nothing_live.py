#!/usr/bin/env python3
"""selftest_selftest_files_nothing_live.py: a run of a maturation-dispatch selftest, or of anything that holds its fixture
world, files no ticket and publishes nothing in the live ledger. Item
RIMMANDRAKE_STOP_SELFTEST_FILING_FIXTURE_MOD_TICKET_IN_LIVE_LEDGER. Written before the fix and watched failing on the base.

The harm: on 2026-12-10 06:53:50Z RUNNER.jsonl took a spawn of RIMMANDRAKE_AUTOBUILD_BETA_ONE_BARS_LEFT ("Beta Stage 3:
build the checks for the 1 bars not runnable"). No mod Beta exists: Alpha, Beta and Gamma are the fixture mods that
selftest_maturation_idle_clock.py names in RM_CONTROL_MODS. The spawn came through maturation_dispatch.file_and_publish
with the real ledger, from a process that test_process.under_test() did not call a test (it was neither a program named
selftest*.py, nor marked, nor a child of one), and the Workshop lane held the stale ticket as bundle_hold for 30 min.

Two promises:
  1. A process that holds the fixture world (RM_CONTROL_MODS names mods: only a test sets it) is a test process, however it
     was started (a `python3 -c`, an import of a selftest module, a child with a walk that cannot be read).
  2. file_and_publish and publish_filed refuse a test process before any ledger line or git push, unless the test bound a
     ledger of its own (RIMFLOW_LEDGER).
  3. A hand run with no script (`python3 -c`, stdin, `-m unittest`) that has imported a selftest_* module is a test
     process. A real script that imports a selftest_* helper is not.

The harm behind 3: on 2026-12-22 00:23 PST a reader ran selftest_artpipe_signin's test functions through `python3 -c`;
its fixture AP.commit wrote the live control store five times and replaced the live account plan with first_plan().

    python3 src/RimMandrake/rimflow/selftest_selftest_files_nothing_live.py      exit 0 when every check prints PASS
"""
import os
import sys
import types
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_process as TP           # noqa: E402
import maturation_dispatch as MD    # noqa: E402
import dispatcher as D              # noqa: E402

FAILS = []


def check(cond, name, detail=None):
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else "   " + repr(detail)))
    if not cond:
        FAILS.append(name)


class _Lock:
    def close(self):
        pass


class _FakeIngest:
    """Stands for ingest.py: records each act that would write the live ledger or push."""
    def __init__(self):
        self.calls = []

    def rimflow(self, *args):
        self.calls.append(("rimflow",) + args)
        return 0, "ok"

    def publish(self, n, **kw):
        self.calls.append(("publish", n))
        return "pushed"


def t_hand_run_fixture_world_is_a_test():
    """A process with no selftest name, no mark and no readable parent chain, that holds the fixture mods, is a test."""
    saved = {k: os.environ.get(k) for k in (TP.MARK, "RM_CONTROL_MODS")}
    saved_argv, saved_ppid = sys.argv, os.getppid
    try:
        sys.argv = ["-c"]
        os.getppid = lambda: 1
        os.environ.pop(TP.MARK, None)
        os.environ.pop("RM_CONTROL_MODS", None)
        plain = TP.under_test()
        os.environ.pop(TP.MARK, None)
        os.environ["RM_CONTROL_MODS"] = ""
        empty = TP.under_test()
        os.environ.pop(TP.MARK, None)
        os.environ["RM_CONTROL_MODS"] = "Alpha,Beta,Gamma"
        fixture = TP.under_test()
    finally:
        sys.argv, os.getppid = saved_argv, saved_ppid
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check(not plain and not empty, "a bare `-c` process with no fixture mods is not a test (the guard stays narrow)",
          (plain, empty))
    check(fixture, "a bare `-c` process that holds RM_CONTROL_MODS=Alpha,Beta,Gamma is a test process", fixture)


def t_hand_run_import_of_a_selftest_is_a_test():
    """`-c`, stdin and `-m unittest` with a selftest_* module imported are tests; a `.py` script that imports one is not."""
    def ask(argv0, module):
        mods = {module: types.ModuleType(module)} if module else {}
        with patch.object(sys, "argv", [argv0]), patch.object(os, "getppid", return_value=1), \
                patch.dict(sys.modules, mods), patch.dict(os.environ):
            os.environ.pop(TP.MARK, None)
            os.environ.pop("RM_CONTROL_MODS", None)
            return TP.under_test(), os.environ.get(TP.MARK)

    for argv0 in ("-c", "-", "", "python3 -m unittest"):
        got = ask(argv0, "selftest_planted")
        check(got == (True, "1"), "%r that imported a selftest_* module is a test, and marks its children" % argv0, got)
    got = ask("-c", "pkg.selftest_planted")
    check(got[0], "a selftest_* module inside a package counts too", got)
    got = ask("-c", None)
    check(not got[0], "a bare `-c` with no selftest module imported is not a test", got)
    got = ask("/repo/src/publish.py", "selftest_planted")
    check(not got[0], "a real script that imports a selftest_* helper is not a test", got)


def _with_fake_world(ledger, *, fixture_only=False):
    """Run file_and_publish and publish_filed against a fake ingest; -> (file result, publish result, ingest calls)."""
    saved = (MD._ingest, D.git_lock, os.environ.get("RIMFLOW_LEDGER"))
    fake = _FakeIngest()
    MD._ingest = lambda: fake
    D.git_lock = lambda: _Lock()
    if ledger:
        os.environ["RIMFLOW_LEDGER"] = ledger
    else:
        os.environ.pop("RIMFLOW_LEDGER", None)
    try:
        if fixture_only:
            os.environ.pop(TP.MARK, None)
        f = MD.file_and_publish("RIMMANDRAKE_AUTOBUILD_BETA_ONE_BARS_LEFT", "Beta Stage 3: build", "why")
        if fixture_only:
            os.environ.pop(TP.MARK, None)
        p = MD.publish_filed("RIMMANDRAKE_AUTOBUILD_BETA_ONE_BARS_LEFT")
    finally:
        MD._ingest, D.git_lock = saved[0], saved[1]
        if saved[2] is None:
            os.environ.pop("RIMFLOW_LEDGER", None)
        else:
            os.environ["RIMFLOW_LEDGER"] = saved[2]
    return f, p, fake.calls


def t_a_test_process_files_and_publishes_nothing_live():
    f, p, calls = _with_fake_world(None)
    check(not calls, "in a selftest with no ledger of its own, file_and_publish and publish_filed write and push nothing", calls)
    check(f[0] is False and p[0] is False and "test process" in (f[1] + p[1]),
          "both refuse and say a test process may not", (f, p))


def t_a_bare_fixture_process_files_and_publishes_nothing_live():
    with patch.object(sys, "argv", ["-c"]), patch.object(os, "getppid", return_value=1), \
            patch.dict(os.environ, {"RM_CONTROL_MODS": "Alpha,Beta,Gamma"}):
        f, p, calls = _with_fake_world(None, fixture_only=True)
    check(not calls, "a bare fixture process writes and pushes nothing", calls)
    check(all(ok is False and "test process" in why for ok, why in (f, p)),
          "both entry points refuse a bare fixture process", (f, p))


def t_a_test_with_its_own_ledger_is_served():
    f, p, calls = _with_fake_world(os.path.join(os.environ.get("TMPDIR", "/tmp"), "own-ledger", "x.jsonl"))
    check(f[0] is True and p[0] is True and [c[0] for c in calls] == ["rimflow", "publish", "publish"],
          "a test that bound its own ledger (RIMFLOW_LEDGER) still files and publishes through its fake", (f, p, calls))


def main():
    for t in (t_hand_run_fixture_world_is_a_test, t_hand_run_import_of_a_selftest_is_a_test, t_a_test_process_files_and_publishes_nothing_live,
              t_a_bare_fixture_process_files_and_publishes_nothing_live, t_a_test_with_its_own_ledger_is_served):
        try:
            t()
        except Exception as e:      # noqa: BLE001
            check(False, t.__name__ + " raised", repr(e))
    print("ALL PASS" if not FAILS else "FAILED: %d" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
