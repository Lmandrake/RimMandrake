#!/usr/bin/env python3
"""Guard against a writing stop stranded in the sender's store while a host job keeps working.

Two temporary stores and the real stop/hook commands; no SSH, model, game or systemd unit starts.
"""
from argparse import Namespace
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

import control as C
import run_host

ITEM = "RIMMANDRAKE_FIX_PIPE_STOP_MISSES_CODEX_JOB_ON_STEVEDESKTOP"
WHY = "release the game and write where the job stopped"
UNITS = ("rm-codex-host-stop-probe", "rm-codex-job-stop-probe", "rm-codex-lane-stop-probe",
         "rm-gemini-job-stop-probe")


@contextmanager
def world():
    with TemporaryDirectory(prefix="codex-stop-") as temp:
        arch, steve = (str(Path(temp) / name) for name in ("arch.db", "steve.db"))
        timer = Path(temp) / "systemd-run"
        timer.write_text("#!/bin/sh\nexit 0\n")
        timer.chmod(0o755)
        env = dict(RM_UNDER_SELFTEST="1", RM_CONTROL_DB=arch, RM_CONTROL_SNAPSHOT="",
                   RM_DISPATCHER_STATE=temp, RM_RUNS_ROOT=temp, RM_STOP_HERE="",
                   PATH=temp + os.pathsep + os.environ["PATH"])
        calls = []

        def host_command(argv, **kwargs):
            assert run_host.STOP_HOSTS["stevedesktop"] in argv, argv
            calls.append(argv)
            command = argv[-1].split("cd ~/rm/bench && ", 1)[1]
            return subprocess.run(command, shell=True, cwd=C.REPO, capture_output=True, text=True,
                                  env=dict(os.environ, RM_CONTROL_DB=steve, RM_HOST="SteveDesktop"),
                                  timeout=20)  # budget: fixture

        with patch.dict(os.environ, env), patch.object(C, "HOST_RUNNER", host_command), \
                patch.object(C.socket, "gethostname", return_value="Archmagi"):
            for db in (arch, steve):
                C.init(db)
            yield arch, steve, calls


def start(db, unit):
    run = C.admit(dict(unit=unit, family="detached", item=ITEM), p=db)["run"]
    assert C.condition(run, p=db)[0] == C.OK
    return run


def order(unit, mode="at_easy_spot", **changes):
    args = dict(target=unit, why=WHY, at_easy_spot=mode == "at_easy_spot", write_now=mode == "write_now",
                kill=False, deadline="5m" if mode == "write_now" else None, owner_said=None,
                per_ruling="ticket repair", idem="stop-" + unit, end=True)
    return Namespace(**dict(args, **changes))


def hook(db, unit):
    return subprocess.run(["python3", "src/RimMandrake/rimflow/control.py", "hook"], cwd=C.REPO,
                          capture_output=True, text=True,
                          env=dict(os.environ, RM_CONTROL_DB=db, RM_ROLE_UNIT=unit, RM_HOST="SteveDesktop"),
                          timeout=20)  # budget: fixture


def t_a_writing_stop_reaches_the_codex_host_job():
    for mode in ("at_easy_spot", "write_now"):
        for unit in UNITS:
            with world() as (arch, steve, calls):
                start(steve, unit)
                assert C.run_state(unit, arch) is None
                code, lines = C.cmd_stop(order("unit:" + unit + ".service", mode))
                assert code == C.OK, lines
                reply = hook(steve, unit)
                assert reply.returncode == 2, f"{unit} missed {mode}: sender said {lines!r}"
                assert ITEM in reply.stderr and WHY in reply.stderr, reply.stderr
                assert "no run carries it on" in reply.stderr, reply.stderr
                assert calls, "the stop never reached the host"
                assert not C._q("SELECT id FROM stops WHERE unit=?", (unit,), arch)
                row = C._q("SELECT * FROM stops WHERE unit=?", (unit,), steve, one=True)
                assert row["state"] == "seen" and row["run"] and row["seen_n"] == 1, row
                expected_deadline = row["at"] + 5 * 60 if mode == "write_now" else None
                assert row["deadline"] == expected_deadline, (unit, mode, row["deadline"], expected_deadline)
                assert C.cmd_stop(order("unit:" + unit + ".service", mode))[0] == C.OK
                assert len(C._q("SELECT id FROM stops WHERE unit=?", (unit,), steve)) == 1
                key = "stop-unit:" + unit + ".service"
                assert C._q("SELECT id FROM acts WHERE kind='stop' AND idem=?", (key,), steve)
                next_key = key + "-again"
                assert C.cmd_stop(order("unit:" + unit + ".service", mode, idem=next_key))[0] == C.OK
                assert C._q("SELECT id FROM acts WHERE kind='stop' AND idem=?", (next_key,), steve)


def t_a_local_job_keeps_its_stop_local():
    with world() as (arch, _steve, calls):
        unit = UNITS[1]
        start(arch, unit)
        code, lines = C.cmd_stop(order(unit))
        assert code == C.OK and not calls, lines
        assert hook(arch, unit).returncode == 2


def t_an_unreachable_host_reports_failure_without_a_stranded_order():
    with world() as (arch, steve, _calls):
        unit = UNITS[1]
        start(steve, unit)
        with patch.object(C, "HOST_RUNNER", return_value=subprocess.CompletedProcess([], 255, "", "offline")):
            code, lines = C.cmd_stop(order(unit))
        assert code == C.FAILED and "COULD NOT LOOK" in "\n".join(lines), lines
        assert not C._q("SELECT id FROM stops WHERE unit=?", (unit,), arch)
        # Repeating the same order after transport recovers must still reach the host.
        assert C.cmd_stop(order(unit))[0] == C.OK
        assert hook(steve, unit).returncode == 2


def t_a_missing_job_reports_failure_without_an_order():
    with world() as (arch, steve, _calls):
        code, lines = C.cmd_stop(order(UNITS[1]))
        assert code == C.FAILED and "no run" in "\n".join(lines), lines
        for db in (arch, steve):
            assert not C._q("SELECT id FROM stops", (), db)


def main():
    for test in (t_a_writing_stop_reaches_the_codex_host_job, t_a_local_job_keeps_its_stop_local,
                 t_an_unreachable_host_reports_failure_without_a_stranded_order,
                 t_a_missing_job_reports_failure_without_an_order):
        test()
        print("ok  " + test.__name__)


if __name__ == "__main__":
    main()
