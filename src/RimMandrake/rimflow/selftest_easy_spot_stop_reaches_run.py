#!/usr/bin/env python3
"""Two control stores and the real detached PostToolUse command, with no model or systemd unit."""
from argparse import Namespace
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

import control as C
import control_snapshot as snapshot
import detached_helper as detached
import run_host

UNIT = "rm-detached-bench-species-heads-probe"
ITEM = "SPECIES_HEADS_REDRAW_GREY_FOR_TINT"
WHY = "finish this unit of work and pause"
ENDED = "the run ended before it saw the order"


def start_run(db, unit):
    run = C.admit({"family": "detached", "unit": unit, "item": ITEM}, p=db)["run"]
    assert C.condition(run, p=db)[0] == C.OK
    return run


@contextmanager
def stop_world():
    with TemporaryDirectory(prefix="easy-spot-stop-") as temp:
        arch, steve, copy = (str(Path(temp) / name) for name in ("arch.db", "steve.db", "snapshot.json"))

        def host_command(argv, **kwargs):
            assert run_host.STOP_HOSTS["stevedesktop"] in argv, argv
            command = argv[-1].split("cd ~/rm/bench && ", 1)[1]
            return subprocess.run(
                command, shell=True, cwd=C.REPO, input=kwargs.get("input"), capture_output=True, text=True,
                env=dict(os.environ, RM_CONTROL_DB=steve, RM_CONTROL_SNAPSHOT=copy, RM_HOST="SteveDesktop"),
                timeout=20,  # budget: fixture
            )

        env = dict(RM_UNDER_SELFTEST="1", RM_CONTROL_DB=arch, RM_DISPATCHER_STATE=temp, RM_RUNS_ROOT=temp,
                   RM_CONTROL_SNAPSHOT="", RM_STOP_HERE="")
        with patch.dict(os.environ, env), patch.object(C, "HOST_RUNNER", host_command), \
                patch.object(C.socket, "gethostname", return_value="Archmagi"):
            for db in (arch, steve):
                C.init(db)
            start_run(steve, UNIT)
            snapshot.write_local(snapshot.build(arch), copy)
            yield arch, steve, copy


def tool_call(db, copy, unit):
    with patch.dict(os.environ, {"RM_CONTROL_DB": db, "RM_CONTROL_SNAPSHOT": copy}):
        settings = json.loads(detached._control_settings({"clone": C.REPO}))
        hook = shlex.split(settings["hooks"]["PostToolUse"][0]["hooks"][0]["command"])
        assert db in hook, hook
        return subprocess.run(
            hook, input=json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Read"}),
            capture_output=True, text=True, env=dict(os.environ, RM_ROLE_UNIT=unit), timeout=20,  # budget: fixture
        )


def t_a_remote_stop_reaches_the_next_tool_call():
    with stop_world() as (arch, steve, copy):
        assert C.run_state(UNIT, arch) is None
        assert detached.read_record(UNIT, create=False) is None
        order = Namespace(target=UNIT, why=WHY, at_easy_spot=True, write_now=False, kill=False,
                          deadline=None, owner_said=None, per_ruling=None, idem="pause-redraw", end=False)
        code, lines = C.cmd_stop(order)
        assert code == C.OK, lines
        reply = tool_call(steve, copy, UNIT)
        assert reply.returncode == 2, f"SteveDesktop hook saw no stop. Archmagi said {lines!r}"
        for expected in (ITEM, WHY, "start no other", "write where you are", "then end your turn", "LEFT OPEN"):
            assert expected in reply.stderr, reply.stderr
        assert C.run_stop(UNIT, steve) is not None
        assert not C._q("SELECT id FROM stops WHERE unit=?", (UNIT,), arch)
        assert C.cmd_stop(order)[0] == C.OK
        assert len(C._q("SELECT id FROM stops WHERE unit=?", (UNIT,), steve)) == 1


def t_an_ended_run_reports_an_unseen_order():
    with stop_world() as (arch, steve, _copy):
        local = "rm-detached-bench-flowworks-probe"
        run = start_run(arch, local)
        C.stop(local, "at_easy_spot", WHY, p=arch)
        assert f"stop order at_easy_spot on {local}: pending (seen not yet)" in C.show(p=arch)
        C.ended(run, "success", p=arch)
        late = C.order_runs([local], "at_easy_spot", "a report card raced the end", p=arch, kind="stop")
        with C.txn(arch) as db:
            # The old cross-host miss had no run ID and no hook receipt.
            act = C._act(db, "stop", "unit:" + UNIT, None, {}, WHY)
            db.execute("INSERT INTO stops (unit, mode, act, why, at, state) VALUES (?,?,?,?,?,'pending')",
                       (UNIT, "at_easy_spot", act["id"], WHY, act["at"]))
        assert f"stop order at_easy_spot on {UNIT}: delivery unconfirmed (no run receipt)" in C.show(p=arch)
        C.ended(C.run_state(UNIT, steve)["id"], "success", p=steve)
        lines = C.show(p=arch)
        for unit, count in ((local, 2), (UNIT, 1)):
            status = [line for line in lines if line.startswith(f"stop order at_easy_spot on {unit}:")]
            assert len(status) == count and all(ENDED in line for line in status), status
        assert not C.stop_order_active(late["id"], local, p=arch)
        for db, unit in ((arch, local), (steve, UNIT)):
            assert C.hook(p=db, unit=unit) == (0, "")


def t_a_relay_with_no_run_fails():
    with stop_world() as (arch, steve, _copy):
        unit = "rm-detached-bench-missing-probe"
        order = Namespace(target=unit, why=WHY, at_easy_spot=True, write_now=False, kill=False,
                          deadline=None, owner_said=None, per_ruling=None, idem=None, end=False)
        code, lines = C.cmd_stop(order)
        assert code == C.FAILED and any("no run" in line for line in lines), (code, lines)
        for db in (arch, steve):
            assert not C._q("SELECT id FROM stops WHERE unit=?", (unit,), db)


def t_a_reason_starting_with_dashes_reaches_the_host():
    with stop_world() as (_arch, steve, copy):
        order = Namespace(target=UNIT, why="--pause", at_easy_spot=True, write_now=False, kill=False,
                          deadline=None, owner_said=None, per_ruling=None, idem="--retry", end=False)
        code, lines = C.cmd_stop(order)
        assert code == C.OK, lines
        reply = tool_call(steve, copy, UNIT)
        assert reply.returncode == 2 and "--pause" in reply.stderr, reply.stderr


def main():
    for test in (t_a_remote_stop_reaches_the_next_tool_call, t_an_ended_run_reports_an_unseen_order,
                 t_a_relay_with_no_run_fails, t_a_reason_starting_with_dashes_reaches_the_host):
        test()
        print(f"ok   {test.__name__}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
