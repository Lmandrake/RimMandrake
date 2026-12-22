#!/usr/bin/env python3
"""test_process.py -- the one definition of "this process is a test", and the refusal of a live effect from one.

A test process is: a program named selftest*.py or run_selftests.py; a process with RM_UNDER_SELFTEST in its
environment (run_selftests.py sets it); or any descendant of such a program. The descendant clause is the one a mark in
the environment cannot give: on 2026-11-21 a selftest run by hand started a helper with a clean environment, and that
helper reached the real launcher (two real runs and real items on a fixture mod).

The doors to a live effect ask here, each in one line: control.launch_unit (a real unit), model.append (this checkout's
ledger), conductor_log_guard.refuse_if_test (the Conductor's log). A test that wants an effect brings its own target: a
runner, a ledger path, a log path. Page: design/specs/2026-11-18-pipeline-control-surface/boundary.md.

A live READ is refused only under the door's flag, DOOR_MARK, which ./publish sets on each check it runs
(publish.door_env): the readers of the machine load (machine_line.loadavg), of the live account (account_live.read)
and of a live game (rimbridge_client.RimBridge.connect) ask refuse_live_read and raise TestReadLiveState. A test that
read the live load went red only when the machine was busy (census.md table 5 of
design/specs/2026-11-29-one-control-store/); under the flag it is red at its first run. Item
RIMMANDRAKE_GUARD_LIVE_READS_IN_TESTS_FAIL_AT_AUTHOR; test selftest_live_read_guard.py.

A hand run (`python3 -c`, stdin, `-m unittest`) that has imported a selftest_* module is a test too. On 2026-12-22
08:23Z a `-c` run of selftest_artpipe_signin's test functions wrote its fixture plan over the live account plan.

A fourth mark: RM_CONTROL_MODS naming mods. Only a test sets it (control.known_mods: "names them for a test"), and
selftest_maturation_idle_clock.py sets it at import (Alpha,Beta,Gamma). A process that holds it is a test, however it was
started (a `python3 -c`, an import of a selftest module), so its children carry it too. On 2026-12-10 06:53:50Z such a
process filed RIMMANDRAKE_AUTOBUILD_BETA_ONE_BARS_LEFT in the live ledger, for a mod that does not exist.
Test: selftest_selftest_files_nothing_live.py.

A parent whose /proc entry cannot be read ends the walk as "not a test": the walk guards against a leak and must never
stop real work on a reading it could not make.
"""
import os
import sys

MARK = "RM_UNDER_SELFTEST"
DOOR_MARK = "RM_DOOR_NO_LIVE_READS"


class TestLiveEffect(OSError):
    """A test process tried to make a live effect."""


class TestReadLiveState(RuntimeError):
    """A check run by the door read the live machine. Not an OSError: a reader's `except OSError` must not turn it into
    a could-not-look and pass."""


def _test_program(argv):
    """True when argv is a Python run of selftest*.py or run_selftests.py (the script, not text after -c or -m)."""
    if not argv or not os.path.basename(argv[0]).startswith("python"):
        return False
    args = iter(argv[1:])
    for a in args:
        if a == "-W":
            next(args, None)
            continue
        if a in ("-c", "-m"):
            return False
        if not a.startswith("-"):
            b = os.path.basename(a)
            return b.startswith("selftest") or b == "run_selftests.py"
    return False


def _hand_run_of_a_test():
    """True in a process with no script (`-c`, stdin, `-m unittest`) that has imported a selftest_* module. A real
    script may import a selftest_* helper (publish.py, scratch_reap.py) and stays live."""
    if str(sys.argv[0] if sys.argv else "").endswith(".py"):
        return False
    return any(m.rsplit(".", 1)[-1].startswith("selftest_") for m in list(sys.modules))


def under_test():
    if os.environ.get(MARK):
        return True
    if os.environ.get("RM_CONTROL_MODS"):       # fixture mods: only a test names them
        return True
    b = os.path.basename(sys.argv[0] if sys.argv else "")
    if b.startswith("selftest") or b == "run_selftests.py":
        return True
    if _hand_run_of_a_test():
        os.environ[MARK] = "1"      # this process's own children need no walk
        return True
    pid = os.getppid()
    while pid > 1:
        try:
            with open("/proc/%d/cmdline" % pid, "rb") as f:
                argv = [x.decode("utf-8", "replace") for x in f.read().split(b"\0") if x]
            with open("/proc/%d/stat" % pid) as f:
                pid = int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            return False
        if _test_program(argv):
            os.environ[MARK] = "1"      # this process's own children need no walk
            return True
    return False


# Unpatched alias for settings_source: a test that patches test_process.under_test to False to exercise a non-test
# branch in another module still runs in a test process and must read frozen settings fixtures, never live fleet files.
is_test_process = under_test


def refuse_live_read(what):
    """Raise TestReadLiveState under the door's flag. `what` names the live state the caller was about to read."""
    if os.environ.get(DOOR_MARK):
        raise TestReadLiveState("TEST READ LIVE STATE: %s. A check run by ./publish brings its own reading (a stub, a "
                                "fixture, a fake); the live value differs from run to run." % what)


def refuse(what, repair):
    """Raise TestLiveEffect when this is a test process. `what` names the live effect, `repair` what the test does."""
    if under_test():
        raise TestLiveEffect("a test process may not %s: %s" % (what, repair))
