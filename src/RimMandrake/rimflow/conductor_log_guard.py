#!/usr/bin/env python3
"""conductor_log_guard.py -- a test process never appends to the real Conductor log.

Twice a selftest kept a writer's real path and rang fake alarms in the log the Conductor reads at wake: selftest_dispatcher
(CONDUCTOR_LOG_FIX_FAKE_ALARMS_SINCE_1970S, 422 lines) and selftest_known_reds (SELFTEST_ALARM_FIX_ESCAPES_INTO_REAL_LOG,
18 lines). Each test was redirected in turn; this closes the class. Every writer calls append(path, text), or
refuse_if_test(path) before a longer job, and a refusal is an OSError, which each writer already handles as a log it could not write.

What a test process is: test_process.py, the one definition. selftest_conductor_log_guard.py holds every rules file's
path equal to LIVE, so the guard cannot go blind.
"""
import os
import sys

try:
    from . import test_process
except ImportError:
    import test_process


def under_test():
    """test_process.under_test, looked up at each call, so a test's patch of it ends with the patch."""
    return test_process.under_test()


sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))  # appended: shadows nothing
import shared_append  # noqa: E402

LIVE = "/mnt/d/ClaudeWork/rimmandrake/conductor/log.md"


class TestWroteLiveLog(OSError):
    """A test process tried to append to the real Conductor log."""


def refuse_if_test(path, live=None):
    """Raise TestWroteLiveLog when this is a test process and `path` is the real log. Any other path or process passes."""
    if under_test() and path and os.path.realpath(path) == os.path.realpath(live or LIVE):
        print("conductor_log_guard: refused a test's append to the real Conductor log: %s" % path, file=sys.stderr)
        raise TestWroteLiveLog("a test process may not append to the real Conductor log: point its rules at a temp path: %s" % path)


def append(path, text):
    """Write `text` at the end of the Conductor log at `path`. Many programs write this log, so each one writes it here
    (shared_append.py: on the Windows drive a plain append can cover the line of another program). A folder that is not
    there raises, so a line is never written where nobody reads: the caller keeps it owed."""
    refuse_if_test(path)
    os.stat(os.path.dirname(os.path.abspath(path)))
    shared_append.append(path, text)
