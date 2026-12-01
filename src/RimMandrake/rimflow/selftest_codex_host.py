#!/usr/bin/env python3
"""Tests for the SteveDesktop Codex door. No network or model calls."""
import json
import subprocess
import sys

import codex_host as CH


def t_codex_placement_asks_the_remote_load_and_tools():
    hosts = {"SteveDesktop": {"codex": {"tools": True, "load": 1, "cores": 18, "pool": True}}}
    cfg = {"hosts": {"SteveDesktop": {}}, "machine_load_per_core": 1}
    assert CH.place(cfg, hosts, {}, True)[0] == "SteveDesktop"
    assert CH.place(cfg, hosts, {"needs": "bridge"}, True)[0] is None
    assert CH.place(cfg, hosts, {}, False)[0] is None
    hosts["SteveDesktop"]["codex"]["load"] = 18
    assert CH.place(cfg, hosts, {}, True)[0] is None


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
    tests = (t_codex_placement_asks_the_remote_load_and_tools,
             t_remote_launches_use_the_synced_checkout_and_one_stable_attempt,
             t_a_remote_result_returns_as_one_attempt)
    for test in tests:
        test()
        print("PASS", test.__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
