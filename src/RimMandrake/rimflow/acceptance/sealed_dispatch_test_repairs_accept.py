#!/usr/bin/env python3
"""Check the two dispatch test repairs requested by the sealed read of abf5f90f3101."""
import contextlib
import inspect
import io
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def t_shape_pause_test_catches_a_start():
    import selftest_list_dispatch as tests

    dispatch = tests.LD()
    with patch.object(tests, "FAILS", []), contextlib.redirect_stdout(io.StringIO()):
        tests.t_the_claude_pause_holds_starts_on_both_hosts()
        failures = tests.FAILS
    assert not failures, "\n".join(failures)

    source = inspect.getsource(dispatch._decide)
    guard = '        if claude_hold:\n            put("off", claude_hold)'
    if source.count(guard) != 1:
        raise RuntimeError("Could not plant the Shape start at the Claude pause gate")
    planted = source.replace(guard, guard.replace("if claude_hold:", "if claude_hold and not shape:"))
    namespace = {}
    exec(compile(planted, "<planted Shape start>", "exec"), vars(dispatch), namespace)
    with patch.object(dispatch, "_decide", namespace["_decide"]), patch.object(tests, "FAILS", []), \
            contextlib.redirect_stdout(io.StringIO()):
        tests.t_the_claude_pause_holds_starts_on_both_hosts()
        failures = tests.FAILS
    expected = {
        f"{host} plans no Claude Shape start with the hold on (['SHAPE'])"
        for host in ("Archmagi", "SteveDesktop")
    }
    assert set(failures) == expected, f"Expected the two planted Shape starts to fail, got {failures}"
    print("PASS: unmodified pause cases pass, and the planted Shape start fails on both hosts")


def t_whole_job_hold_test_runs_with_an_empty_ledger():
    import model
    import selftest_whole_jobs as tests

    with patch.object(model, "read", return_value=[]):
        tests.t_incidental_mod_mentions_do_not_hold_whole_jobs()
    print("PASS: whole-job hold cases pass with an empty host ledger")


def main():
    with tempfile.TemporaryDirectory() as directory, patch.object(tempfile, "tempdir", directory), \
            patch.dict(os.environ):
        t_shape_pause_test_catches_a_start()
        t_whole_job_hold_test_runs_with_an_empty_ledger()


if __name__ == "__main__":
    main()
