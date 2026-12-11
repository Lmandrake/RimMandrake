#!/usr/bin/env python3
"""selftest_load_per_cpu.py: the Claude run cap counts each machine's load room separately, and every line that a person
reads about machine load states load per CPU first.

Item: RIMMANDRAKE_FIX_MOD_RUN_CAP_COUNTS_ONLY_ARCHMAGI_LOAD_FLEET_HAS_ROOM.
Seen 2026-12-10 7:05 PM PST: mod_live_count read "max_live=0 (load): machine load 20.13 is at or over launch line 17.5
(14 cores)" for Archmagi alone while SteveDesktop read load 2.5 against its line of 22.5 (18 cores) with free Claude
slots. Written before the change; seen failing on the base.

    python3 src/RimMandrake/rimflow/selftest_load_per_cpu.py
"""
import os
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "Utils"))
os.environ["RM_UNDER_SELFTEST"] = "1"

import machine_line as ML  # noqa: E402
import mod_live_count as MLC  # noqa: E402
import list_dispatch as LD  # noqa: E402

KW = dict(launch_per_core=1.25, alarm_per_core=2.0, load_per_run=2.0)
ARCH, STEVE = "Archmagi", "SteveDesktop"


def _fleet(machines, live=0, ceiling=10):
    return MLC.fleet_load_capacity(machines, live, ceiling=ceiling, **KW)


def t_per_cpu_text_states_load_per_cpu_first():
    assert ML.per_cpu(20.13, 14) == 1.44, ML.per_cpu(20.13, 14)
    assert ML.per_cpu(None, 14) is None and ML.per_cpu(3.0, 0) is None and ML.per_cpu(3.0, None) is None
    text = ML.per_cpu_text(20.13, 14)
    assert text == "1.44 per CPU (load 20.13, 14 CPUs)", text
    assert ML.per_cpu_text(1.0, 1) == "1.00 per CPU (load 1, 1 CPU)", ML.per_cpu_text(1.0, 1)
    cnl = ML.per_cpu_text(None, 14)
    assert "COULD NOT LOOK" in cnl and "per CPU" not in cnl.split("COULD")[0], cnl


def t_an_over_line_machine_does_not_block_a_machine_with_room():
    machines = {ARCH: {"load": 20.13, "ncpu": 14}, STEVE: {"load": 2.5, "ncpu": 18}}
    res = _fleet(machines, live=1, ceiling=20)
    # Steve: line 22.5, headroom 20 -> 10 more runs; Archmagi: over its line of 17.5 -> none.
    assert res["status"] == "MEASURED" and res["cap"] == 11, res
    assert res["machines"][ARCH]["add_slots"] == 0 and res["machines"][ARCH]["over_line"] is True, res["machines"][ARCH]
    assert res["machines"][STEVE]["add_slots"] == 10, res["machines"][STEVE]
    ceil4 = _fleet(machines, live=1, ceiling=4)
    assert ceil4["cap"] == 4, ceil4


def t_room_of_two_machines_adds():
    machines = {ARCH: {"load": 14.5, "ncpu": 14}, STEVE: {"load": 16.5, "ncpu": 18}}
    res = _fleet(machines, live=2)
    # Archmagi headroom 3.0 -> 1 more; Steve headroom 6.0 -> 3 more.
    assert res["cap"] == 2 + 1 + 3, res


def t_every_machine_over_its_line_is_a_hard_stop():
    res = _fleet({ARCH: {"load": 20.13, "ncpu": 14}, STEVE: {"load": 30.0, "ncpu": 18}}, live=2)
    assert res["status"] == "MEASURED" and res["cap"] == 0, res


def t_an_unreadable_machine_gives_no_room_and_is_named():
    machines = {ARCH: {"load": 4.0, "ncpu": 14}, STEVE: {"load": None, "ncpu": None, "why": "ssh timed out"}}
    res = _fleet(machines, live=0)
    assert res["status"] == "MEASURED" and res["cap"] == 6, res        # Archmagi: floor(13.5 / 2) = 6
    assert res["machines"][STEVE]["status"] == "COULD NOT LOOK", res["machines"][STEVE]
    assert "SteveDesktop" in res["why"] and "COULD NOT LOOK" in res["why"] and "ssh timed out" in res["why"], res["why"]
    both = _fleet({ARCH: {"load": None, "ncpu": 14}, STEVE: {"load": None, "ncpu": 18}})
    assert both["status"] == "COULD NOT LOOK" and both["cap"] is None, both
    over_and_blind = _fleet({ARCH: {"load": 20.13, "ncpu": 14}, STEVE: {"load": None, "ncpu": 18}})
    assert over_and_blind["cap"] == 0 and "COULD NOT LOOK" in over_and_blind["why"], over_and_blind


def t_why_lines_state_load_per_cpu_first_then_the_raw_load_in_brackets():
    res = _fleet({ARCH: {"load": 20.13, "ncpu": 14}, STEVE: {"load": 2.5, "ncpu": 18}}, live=1)
    assert res["machines"][ARCH]["load_per_cpu"] == 1.44 and res["machines"][STEVE]["load_per_cpu"] == 0.14, res
    assert "Archmagi 1.44 per CPU (load 20.13, 14 CPUs)" in res["why"], res["why"]
    assert "SteveDesktop 0.14 per CPU (load 2.5, 18 CPUs)" in res["why"], res["why"]
    one = MLC.load_capacity(20.13, 14, 1, ceiling=4, **KW)
    assert one["load_per_cpu"] == 1.44 and one["load"] == 20.13 and one["ncpu"] == 14, one
    assert "1.44 per CPU (load 20.13, 14 CPUs)" in one["why"], one["why"]


def t_compute_live_count_sums_machine_rooms_and_stored_fields_stay():
    sys.path.insert(0, str(HERE))
    import selftest_mod_live_count as T
    plan = T._make_plan(steven_line=10.0)
    frame = T._make_frame(steven_left=90.0, steven_reset=T.RESET_15H, system_reset=T.RESET_15H, load=20.13, ncpu=14)
    frame["machine_loads"] = {ARCH: {"load": 20.13, "ncpu": 14}, STEVE: {"load": 2.5, "ncpu": 18}}
    mat = T._mat_reading({"A": {"decision": "live", "live": ["rm-detached-a"]},
                          "B": {"decision": "slots_full", "owed": "build", "live": []},
                          "C": {"decision": "slots_full", "owed": "build", "live": []}})
    res = MLC.compute_live_count(plan, frame, mat_reading=mat, ceiling=4, fallback_max_live=2, now=T.NOW, **KW)
    assert res["max_live"] > 0 and res["limiting_factor"] != "load", res
    ld = res["load"]
    assert ld["load"] == 20.13 and ld["ncpu"] == 14 and ld["launch_line"] == 17.5, ld        # stored fields keep meaning
    assert ld["load_per_cpu"] == 1.44 and set(ld["machines"]) == {ARCH, STEVE}, ld
    text = MLC.format_live_count(res, now=T.NOW, auto_enabled=True)
    assert "1.44 per CPU (load 20.13, 14 CPUs)" in text and "0.14 per CPU (load 2.5, 18 CPUs)" in text, text
    # the same frame with no machine_loads (the old shape) counts the local machine alone
    solo = dict(frame)
    solo.pop("machine_loads")
    res0 = MLC.compute_live_count(plan, solo, mat_reading=mat, ceiling=4, fallback_max_live=2, now=T.NOW, **KW)
    assert res0["max_live"] == 0 and res0["limiting_factor"] == "load", res0


def t_timed_pass_reads_remote_load_before_computing_the_cap():
    import probe_result as PR
    import selftest_mod_live_count as T

    plan = T._make_plan(steven_line=10.0)
    frame = T._make_frame(steven_left=90.0, steven_reset=T.RESET_15H, system_reset=T.RESET_15H,
                          load=20.13, ncpu=14)
    mat = T._mat_reading({"A": {"decision": "slots_full", "owed": "build", "live": []}})
    # Exercise the live gathering branch with a fake probe and no state writes.
    with patch.dict(os.environ), patch.object(MLC._ml(), "lane_cfg", return_value={"hosts": {STEVE: {}}}), \
            patch.object(LD, "host_load", return_value=PR.value({"load": 2.5, "cores": 18})):
        os.environ.pop("RM_UNDER_SELFTEST", None)
        res = MLC.timed_pass(plan=plan, frame=frame, mat_reading=mat, demand_reading={}, out_dir=HERE,
                             ceiling=4, fallback_max_live=2, now=T.NOW, dry=True, **KW)
    assert res["max_live"] > 0 and res["load"]["machines"][STEVE]["load"] == 2.5, res


def t_other_line_texts_state_load_per_cpu_first():
    why = LD.machine_load({"machine_load_per_core": 1.25}, 20.13, 14)[1]
    assert why.startswith("1.44 per CPU (load 20.13, 14 CPUs)"), why
    reading = {"load1": 20.13, "load5": 18.0, "load15": 15.0, "cores": 14}
    held, _ = ML.hand_hold(reading, {"machine_load_per_core": 1.25}, host="Archmagi")
    assert "1.44 per CPU (load 20.13, 14 CPUs)" in held, held
    _over, line_why = ML.over_line(reading, {"machine_load_per_core": 1.25})
    assert "1.44 per CPU" in line_why, line_why
    _over, sus = ML.sustained_over(reading, {"machine_load_per_core": 1.25, "alarm_load_per_core": 2.0})
    assert "per CPU" in sus, sus
    import idle_assets_check as IA
    import game_lock as GL
    with patch.object(ML, "read_local", return_value=reading), \
            patch.object(ML, "line_of", return_value=(17.5, 1.25, None)), patch.object(GL, "query_all", return_value=[]):
        assets = IA._assets()
    assert "1.44 per CPU (load 20.13, 14 CPUs)" in assets[0], assets


TESTS = [t_per_cpu_text_states_load_per_cpu_first, t_an_over_line_machine_does_not_block_a_machine_with_room,
         t_room_of_two_machines_adds, t_every_machine_over_its_line_is_a_hard_stop,
         t_an_unreadable_machine_gives_no_room_and_is_named,
         t_why_lines_state_load_per_cpu_first_then_the_raw_load_in_brackets,
         t_compute_live_count_sums_machine_rooms_and_stored_fields_stay, t_timed_pass_reads_remote_load_before_computing_the_cap,
         t_other_line_texts_state_load_per_cpu_first]


def main():
    bad = 0
    for fn in TESTS:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL", fn.__name__, "%s: %s" % (type(e).__name__, e))
    print("ALL %d PASSED" % len(TESTS) if not bad else "%d FAILED" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
