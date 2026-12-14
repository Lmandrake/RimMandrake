#!/usr/bin/env python3
"""Tests for the SteveDesktop Codex door. No network or model calls."""
import json
import os
import subprocess
import sys
import tempfile
import types
from unittest.mock import patch

os.environ.setdefault("RM_UNDER_SELFTEST", "1")
import codex_host as CH  # noqa: E402


HOT = {"load": 20, "cores": 14}      # Archmagi over a line of 1 per core
CALM = {"load": 1, "cores": 14}


def t_codex_placement_asks_the_remote_load_and_tools():
    hosts = {"SteveDesktop": {"codex": {"tools": True, "load": 1, "cores": 18, "pool": True}}}
    cfg = {"hosts": {"SteveDesktop": {}}, "machine_load_per_core": 1}
    assert CH.place(cfg, hosts, {}, HOT)[0] == "SteveDesktop"
    assert CH.place(cfg, hosts, {"needs": "bridge"}, HOT)[0] is None
    pinned_cfg = dict(cfg, archmagi_only_homes={"machine:Archmagi": "local tools"})
    assert CH.place(pinned_cfg, hosts, {"home": "machine:Archmagi"}, HOT)[0] is None
    hosts["SteveDesktop"]["codex"]["pool"] = False
    assert CH.place(cfg, hosts, {}, HOT)[0] is None
    hosts["SteveDesktop"]["codex"]["pool"] = True
    hosts["SteveDesktop"]["codex"]["tools"] = False
    assert CH.place(cfg, hosts, {}, HOT)[0] is None
    hosts["SteveDesktop"]["codex"].update(tools=True, load=18)
    assert CH.place(cfg, hosts, {}, HOT)[0] is None
    # room() reuses host_facts load/cores without re-running PowerShell REMOTE_CMD, and still checks codex tools
    cmds = []

    def ok_tools(argv, **kwargs):
        cmds.append(argv[-1])
        return subprocess.CompletedProcess(argv, 0, "", "")

    got = CH.room("SteveDesktop", 5, runner=ok_tools, load=3.0, cores=18)
    assert got == {"tools": True, "pool": True, "load": 3.0, "cores": 18}, got
    assert cmds and "command -v codex" in cmds[-1] and "powershell" not in cmds[-1].lower(), cmds[-1]
    got_bad = CH.room("SteveDesktop", 5,
                      runner=lambda argv, **kw: subprocess.CompletedProcess(argv, 1, "", "codex missing"),
                      load=3.0, cores=18)
    assert "could_not_look" in got_bad and not got_bad.get("tools"), got_bad
    # without pre-measured load/cores, room() still measures REMOTE_CMD
    got_full = CH.room("SteveDesktop", 5,
                       runner=lambda argv, **kw: (cmds.append(argv[-1])
                                                  or subprocess.CompletedProcess(argv, 0, "1.5 1.2 1.0 1/100 1\n18\n", "")))
    assert got_full == {"tools": True, "pool": True, "load": 1.5, "cores": 18}, got_full
    assert "powershell" in cmds[-1].lower(), cmds[-1]


def t_codex_placement_takes_the_machine_with_more_room():
    """Both machines under their lines: the one with more room takes the job, counting the jobs placed this tick."""
    hosts = {"SteveDesktop": {"codex": {"tools": True, "load": 3, "cores": 18, "pool": True}}}
    cfg = {"hosts": {"SteveDesktop": {}}, "machine_load_per_core": 1}
    assert CH.place(cfg, hosts, {}, CALM)[0] == "SteveDesktop"      # 15 under its line against Archmagi's 13
    assert CH.place(cfg, hosts, {}, CALM, {"SteveDesktop": 2})[0] is None      # 13 against 13: Archmagi keeps a tie
    assert CH.place(cfg, hosts, {}, CALM, {"SteveDesktop": 3, "Archmagi": 2})[0] == "SteveDesktop"
    assert CH.place(cfg, hosts, {}, HOT, {"SteveDesktop": 15})[0] is None      # Archmagi over, no room left there
    assert CH.place(cfg, hosts, {}, {"load": None, "cores": 14})[0] is None      # Archmagi unread: old rule
    hosts["SteveDesktop"]["codex"]["load"] = None
    assert CH.place(cfg, hosts, {}, CALM)[0] is None      # the remote unread: no comparison
    burst = {}
    for _ in range(21):
        host = CH.place(cfg, {"SteveDesktop": {"codex": {"tools": True, "load": 3, "cores": 18, "pool": True}}},
                        {}, CALM, burst)[0] or "Archmagi"
        burst[host] = burst.get(host, 0) + 1
    assert burst == {"SteveDesktop": 11, "Archmagi": 10}, burst
    # Real tick gather() path with Archmagi UNDER its load line: gather must still read Codex room so SteveDesktop
    # takes jobs when it has more room (seen 2026-12-13: gather skipped codex_room whenever Archmagi was under its line)
    import account_plan as AP
    import list_dispatch as LD
    import list_effect as LE
    import probe_result as PR
    import work_router as WR

    with tempfile.TemporaryDirectory(prefix="selftest_codex_host_") as tmp:
        env_keys = ("RM_DISPATCHER_STATE", "RM_LIST_DISPATCH_DIR", "RM_POOL_ROOT",
                    "RM_WORK_BUNDLE_DIR", "RM_HANDOFF_JOURNAL", "RM_ROUTE_JOURNAL")
        saved_env = {k: os.environ.get(k) for k in env_keys}
        for k in env_keys:
            os.environ[k] = os.path.join(tmp, k.lower())
        try:
            gcfg = dict(LD.load_cfg(), hosts={"SteveDesktop": {"max_live": 6}},
                        codex_lane={"enabled": True, "whole_first": True}, machine_load_per_core=1.25)
            w = types.SimpleNamespace(items={})
            seen_room = []

            def fake_room(name, pool_more, load=None, cores=None):
                seen_room.append((name, pool_more, load, cores))
                return {"tools": True, "pool": bool(pool_more), "load": load, "cores": cores}

            now = 1795800000.0
            iid = "TEST_CODEX_HOST_PLACEMENT"
            offer = {"state": "open", "effect": "cmd:python3 selftest_fixture.py", "verdict": "fails",
                     "home": "pipeline:tools", "title": "Fix the fixture", "needs": "offline"}
            launches = []

            def launch(machine):
                def record(*args, **kwargs):
                    launches.append(machine)
                    return 0, "ok", "test-placement-unit"
                return record

            def facts(st):
                return dict(LD.gather(st, now), items={iid: offer})

            fx = {"facts": facts, "account": lambda: (True, ""), "launch": launch("Claude"),
                  "codex_notice": lambda: {"state": "none", "at": AP.iso(now - 60), "account": "system",
                                           "line": 5, "pct_left": 79.0, "why": "no account can take over"},
                  "codex_advice": lambda: {"state": "OK", "why": "Codex has room"},
                  "codex_policy": lambda: ({"rev": 1}, None),
                  "codex_launch": launch("Archmagi"),
                  "codex_remote_launch": lambda name, packet: launch(name)(packet),
                  "reap_chore": lambda *_: [], "need": lambda *_: None,
                  "control_db": os.path.join(tmp, "control.json")}
            with patch.object(LE, "_world", lambda observe=None: w), \
                    patch.object(LD, "host_facts", lambda *a, **k: {
                        "SteveDesktop": {"live": 0, "pool_more": 10, "load": 3.0, "cores": 18, "gate": True}}), \
                    patch.object(LD, "_shipped", lambda: gcfg), \
                    patch.object(LD, "load_now", return_value=PR.value(2.0)), \
                    patch.object(LD.os, "cpu_count", return_value=14), \
                    patch.object(CH, "room", fake_room), \
                    patch.object(LD, "lane_off", return_value=None), \
                    patch.object(LD, "router_binds_on", return_value=(False, "fixture")), \
                    patch.object(LD, "router_reading", return_value=(None, {})), \
                    patch.object(WR, "_closed_machines", return_value=set()):
                reading = LD.tick(gcfg, True, fx=fx, now=now)
            assert seen_room == [("SteveDesktop", 10, 3.0, 18)], seen_room
            assert launches == ["SteveDesktop"], (launches, reading["items"])
        finally:
            for k, v in saved_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def t_remote_launches_use_the_synced_checkout_and_one_stable_attempt():
    packet = {"item": "TEST", "attempt": "attempt-123", "whole": True}

    def runner(argv, **kwargs):
        assert "./sync" in argv[-1] and "host-start attempt-123" in argv[-1]
        assert json.loads(kwargs["input"]) == packet
        return subprocess.CompletedProcess(argv, 0, '{"unit": "rm-codex-test"}\n', "")

    assert CH.start("SteveDesktop", packet, runner=runner)[2] == "rm-codex-test"


def t_a_remote_result_returns_as_one_attempt():
    reply = {"alive": False, "result": {"state": "built"}, "patch": "diff --git a/x b/x"}

    def runner(argv, **kwargs):
        assert "host-read attempt-123" in argv[-1]
        return subprocess.CompletedProcess(argv, 0, json.dumps(reply), "")

    assert CH.read("SteveDesktop", "attempt-123", runner=runner) == reply

    def lost(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 255, "", "closed")

    assert CH.read("SteveDesktop", "attempt-123", runner=lost) is None


def main():
    tests = (t_codex_placement_asks_the_remote_load_and_tools, t_codex_placement_takes_the_machine_with_more_room,
             t_remote_launches_use_the_synced_checkout_and_one_stable_attempt,
             t_a_remote_result_returns_as_one_attempt)
    for test in tests:
        test()
        print("PASS", test.__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
