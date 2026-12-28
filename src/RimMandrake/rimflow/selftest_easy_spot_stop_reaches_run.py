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


def t_a_state_reading_hides_an_order_on_an_ended_run():
    with stop_world() as (arch, _steve, _copy):
        ended = []
        for n in range(30):
            unit = f"rm-detached-bench-ended-probe-{n}"
            run = start_run(arch, unit)
            C.stop(unit, "at_easy_spot", WHY, p=arch)
            C.ended(run, "success", p=arch)
            ended.append(unit)
        live = "rm-detached-bench-live-probe"
        start_run(arch, live)
        C.stop(live, "at_easy_spot", WHY, p=arch)
        shown = [x for x in C.show(p=arch) if x.startswith("stop order ")]
        assert len(shown) == 1 and live in shown[0], shown
        counted = [x for x in C.show(p=arch) if x.startswith("stop orders kept, not shown")]
        assert len(counted) == 1 and ": 30 on ended runs" in counted[0] and "pipe show --all" in counted[0], counted
        every = [x for x in C.show(p=arch, all_stops=True) if x.startswith("stop order ")]
        assert len(every) == 31 and sum(ENDED in x for x in every) == 30, len(every)
        assert not [x for x in C.show(p=arch, all_stops=True) if x.startswith("stop orders kept")]


def t_no_count_line_when_no_order_is_kept():
    with stop_world() as (arch, _steve, _copy):
        empty = C.show(p=arch)
        assert not [x for x in empty if x.startswith(("stop order ", "stop orders kept"))], empty
        live = "rm-detached-bench-live-only-probe"
        start_run(arch, live)
        C.stop(live, "at_easy_spot", WHY, p=arch)
        active = C.show(p=arch)
        assert [x for x in active if x.startswith("stop order ") and live in x], active
        assert not [x for x in active if x.startswith("stop orders kept")], active


def t_a_warn_order_on_a_run_ended_elsewhere_reads_as_ended():
    with stop_world() as (arch, steve, _copy):
        with C.txn(arch) as db:
            act = C._act(db, "stop", "unit:" + UNIT, None, {}, WHY)
            db.execute("INSERT INTO stops (unit, mode, act, why, at, state) VALUES (?,?,?,?,?,'pending')",
                       (UNIT, "warn", act["id"], WHY, act["at"]))
        live = [x for x in C.show(p=arch) if x.startswith("stop order warn on " + UNIT)]
        assert len(live) == 1 and "pending (seen not yet)" not in live[0], live   # the run is live: it stays
        C.ended(C.run_state(UNIT, steve)["id"], "success", p=steve)
        assert not [x for x in C.show(p=arch) if x.startswith("stop order ")], C.show(p=arch)
        assert any(x.startswith("stop orders kept, not shown: 1 on ended runs") for x in C.show(p=arch))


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
        receipt, = C._q("SELECT state, seen_at, seen_n FROM stops WHERE unit=?", (UNIT,), steve)
        assert receipt["state"] == "seen" and receipt["seen_at"] is not None and receipt["seen_n"] == 1, dict(receipt)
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
        C.order_runs([local], "at_easy_spot", "a report card raced the end", p=arch, kind="stop")
        with C.txn(arch) as db:
            # The old cross-host miss had no run ID and no hook receipt.
            act = C._act(db, "stop", "unit:" + UNIT, None, {}, WHY)
            db.execute("INSERT INTO stops (unit, mode, act, why, at, state) VALUES (?,?,?,?,?,'pending')",
                       (UNIT, "at_easy_spot", act["id"], WHY, act["at"]))
        assert f"stop order at_easy_spot on {UNIT}: delivery unconfirmed (no run receipt)" in C.show(p=arch)
        C.ended(C.run_state(UNIT, steve)["id"], "success", p=steve)
        assert not [x for x in C.show(p=arch) if x.startswith("stop order ")], C.show(p=arch)
        lines = C.show(p=arch, all_stops=True)
        for unit, count in ((local, 2), (UNIT, 1)):
            status = [line for line in lines if line.startswith(f"stop order at_easy_spot on {unit}:")]
            assert len(status) == count and all(ENDED in line for line in status), status
        for db, unit in ((arch, local), (steve, UNIT)):
            assert C.hook(p=db, unit=unit) == (0, "")


def main():
    for test in (t_a_state_reading_hides_an_order_on_an_ended_run, t_no_count_line_when_no_order_is_kept,
                 t_a_warn_order_on_a_run_ended_elsewhere_reads_as_ended,
                 t_a_relay_with_no_run_fails, t_a_reason_starting_with_dashes_reaches_the_host,
                 t_a_remote_stop_reaches_the_next_tool_call,
                 t_an_ended_run_reports_an_unseen_order):
        test()
        print(f"ok   {test.__name__}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
