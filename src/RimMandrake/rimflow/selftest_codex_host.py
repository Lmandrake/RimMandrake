#!/usr/bin/env python3
"""Tests for the SteveDesktop Codex door. No network or model calls."""
import json
import subprocess
import sys

import codex_host as CH


HOT = {"load": 20, "cores": 14}      # Archmagi over a line of 1 per core
CALM = {"load": 1, "cores": 14}


def t_codex_placement_asks_the_remote_load_and_tools():
    hosts = {"SteveDesktop": {"codex": {"tools": True, "load": 1, "cores": 18, "pool": True}}}
    cfg = {"hosts": {"SteveDesktop": {}}, "machine_load_per_core": 1}
    assert CH.place(cfg, hosts, {}, HOT)[0] == "SteveDesktop"
    assert CH.place(cfg, hosts, {"needs": "bridge"}, HOT)[0] is None
    hosts["SteveDesktop"]["codex"]["pool"] = False
    assert CH.place(cfg, hosts, {}, HOT)[0] is None
    hosts["SteveDesktop"]["codex"]["pool"] = True
    hosts["SteveDesktop"]["codex"]["tools"] = False
    assert CH.place(cfg, hosts, {}, HOT)[0] is None
    hosts["SteveDesktop"]["codex"].update(tools=True, load=18)
    assert CH.place(cfg, hosts, {}, HOT)[0] is None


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
