#!/usr/bin/env python3
"""Check the caller decisions and lint review for the pipe-off landing."""
import contextlib
import io
import os
from pathlib import Path
import tempfile
from unittest import mock

import could_not_look_lint as lint
import publish
import run_selftests as runner


def t_unreadable_header_refuses_tier_selection():
    with tempfile.TemporaryDirectory() as tmp:
        test = Path(tmp) / "selftest_header.py"
        test.write_text("# no tier tag\n", encoding="utf-8")
        assert runner.tier_of(test) == "default"
        test.write_text("# selftest-tier: deployed\n", encoding="utf-8")
        assert runner.tier_of(test) == "deployed"
        test.unlink()
        test.mkdir()
        try:
            tier = runner.tier_of(test)
        except IsADirectoryError:
            pass
        else:
            raise AssertionError(f"tier_of returned {tier!r} for a directory")
        try:
            selected = runner.select_tier([test], "default")
        except ValueError as exc:
            assert str(test) in str(exc), exc
        else:
            raise AssertionError(f"select_tier admitted a directory: {selected!r}")


def t_unreadable_slice_refuses_a_second_worker():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "memory.current"
        path.mkdir()
        with mock.patch.multiple(runner, _HARNESS={"slice_cg": tmp, "max": 8 * runner.GiB},
                                 _RUNNING={1: runner.GiB}), mock.patch.object(runner, "_cgroup_of", return_value=""):
            assert not runner.admit(runner.GiB), "admitted another worker without a slice memory reading"
            with mock.patch.object(runner, "_RUNNING", {}):
                assert runner.admit(runner.GiB), "refused the first worker without a slice memory reading"
            path.rmdir()
            path.write_text(str(runner.GiB), encoding="utf-8")
            assert runner.admit(runner.GiB), "known headroom should still admit another worker"


def t_admission_reads_slice_after_worker_reservations():
    gib = runner.GiB
    counters = {"/fixture/memory.current": gib, "/sys/fs/cgroup/worker/memory.current": gib}

    def read_counter(path):
        if path == "/sys/fs/cgroup/worker/memory.current":
            counters["/fixture/memory.current"] = 7 * gib
        return counters.get(path)

    with mock.patch.multiple(runner, _HARNESS={"slice_cg": "/fixture", "max": 8 * gib}, _RUNNING={1: gib}), \
         mock.patch.object(runner, "_cgroup_of", return_value="/worker"), \
         mock.patch.object(runner, "_read_int", side_effect=read_counter):
        assert not runner.admit(gib), "admitted from slice usage sampled before the worker allocation"


def t_unreadable_events_cannot_pass():
    stderr = io.StringIO()
    with mock.patch.object(runner, "_cgroup_of", return_value=f"/{runner.HARNESS_SLICE}/fixture.scope"), \
         mock.patch.object(runner, "_kv", return_value={}), mock.patch.object(runner, "_read_int", return_value=0), \
         contextlib.redirect_stderr(stderr):
        rc = runner._harness_child([])
    _, report = runner._split_marker(stderr.getvalue())
    state, why = runner.classify(rc, "ok", report)
    assert state == "CRASH" and "memory.events" in why, (state, why)


def t_unreadable_bypass_runs_checks_with_a_diagnostic():
    env = "RM_PUBLISH_SKIP_TREE_CHECKS"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "publish_bypass"
        stderr = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(publish, "DOOR_BYPASS_FILE", str(path)), \
             mock.patch.object(publish.tempfile, "gettempdir", return_value=str(Path(tmp) / "fixture-repos")), \
             contextlib.redirect_stderr(stderr):
            top = Path(tmp)
            assert publish.door_bypass(env, top) == ""
            assert stderr.getvalue() == "", stderr.getvalue()
            path.write_text("owner reason\n", encoding="utf-8")
            assert publish.door_bypass(env, top) == "host bypass file: owner reason"
            error = IsADirectoryError("fixture bypass read failed because the path is a directory")
            with mock.patch.object(publish, "open", side_effect=error, create=True):
                assert publish.door_bypass(env, top) == ""
            diagnostic = stderr.getvalue()
            assert str(path) in diagnostic and str(error) in diagnostic, diagnostic


def t_the_review_covers_the_historical_findings():
    historical = {
        "publish": "door_bypass",
        "run_selftests": "_head load_peaks load_timings _is_file _rel _read_int _kv _slice_in_use _signal_code "
                         "dep_hash load_quick _known_start _cov_clone",
        "scene": "Session._stage_kind",
        "seat_sync": "_restore_noreplace",
        "test_budget": "door_log_path tip_reds",
        "verified_pointer": "_age_s laid_paths",
    }
    expected = {(f"{module}.py", name) for module, names in historical.items() for name in names.split()}
    page = Path(lint.REPO) / "design/specs/2026-12-04-runner-unreadable-fallbacks/boundary.md"
    rows = [line.split("|")[1:5] for line in page.read_text(encoding="utf-8").splitlines() if line.startswith("| `")]
    reviewed = {(file.strip(" `"), scope.strip(" `")): (result.strip(), caller.strip())
                for file, scope, result, caller in rows}
    assert len(rows) == len(expected) and reviewed.keys() == expected, (expected - reviewed.keys(), reviewed.keys() - expected)
    allow = lint.load_allowlist(lint.ALLOWLIST)
    for (file, scope), (result, caller) in reviewed.items():
        assert caller, (file, scope)
        path = f"src/RimMandrake/Utils/{file}"
        shape = "or-empty" if scope == "_slice_in_use" else "except-returns-empty"
        key = f"{path}::{scope}::{shape}"
        live = sum((func, kind) == (scope, shape) for _, func, kind in lint.places_in(Path(lint.REPO) / path))
        if result in {"Retained", "Fixed and retained"}:
            reasons = allow.get("reasons", {}).get(key, [])
            assert live == 1 and allow["places"].get(key) == live and len(reasons) == live and all(reasons), key
        else:
            assert result in {"Fixed", "Separate repair"} and live == 0 and key not in allow["places"], key


def main():
    failures = 0
    for test in (t_unreadable_header_refuses_tier_selection, t_unreadable_slice_refuses_a_second_worker,
                 t_admission_reads_slice_after_worker_reservations, t_unreadable_events_cannot_pass,
                 t_unreadable_bypass_runs_checks_with_a_diagnostic,
                 t_the_review_covers_the_historical_findings):
        try:
            test()
        except AssertionError as exc:
            print(f"FAIL {test.__name__}: {exc or 'assertion failed'}")
            failures += 1
        else:
            print(f"PASS {test.__name__}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
