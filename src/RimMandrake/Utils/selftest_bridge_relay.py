#!/usr/bin/env python3
"""selftest_bridge_relay.py - a WSL python reaches a game's bridge through a python.exe relay (scene_world.RelayBridge).

Page: design/specs/2026-11-23-scene-library/boundary.md, promise wsl-reaches-the-bridge-through-a-relay. Item:
RIMMANDRAKE_ROUTE_LIVE_LOOK_TO_BRIDGE_FROM_WSL (WSL2 in NAT mode refuses 127.0.0.1:<bridge port>, so judge_beside's live
look ended NO_GAME on Archmagi, 2026-12-04). The relay child here is this machine's python3 running scene_world's own
relay loop with a fake RealBridge in place of the socket: no game, no python.exe, no network.
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.join(HERE, "..", "rimflow")
for d in (HERE, RIMFLOW):
    if d not in sys.path:
        sys.path.insert(0, d)

import scene_world as SW  # noqa: E402
from scene_core import CallFailed, Fault, ReplyLost  # noqa: E402

# The fake socket half, run in the relay child. MODE picks how it behaves.
FAKE = r'''
import os, sys, time
sys.path.insert(0, %(here)r)
import scene_world as SW
from scene_core import CallFailed, Fault, ReplyLost
MODE = %(mode)r

class Fake(object):
    def __init__(self, letter):
        if MODE == "no_game":
            raise Fault("NO_GAME", detail="the bridge did not answer")
        self.letter = letter
    def call(self, tool, args):
        print("noise on stdout from a client print")          # the relay must keep its own channel clean
        if tool == "fail":
            raise CallFailed("fail: the bridge answered an error")
        if tool == "lost":
            raise ReplyLost("lost: no reply")
        if tool == "boom":
            raise RuntimeError("boom")
        if tool == "hang":
            time.sleep(30)
        return {"success": True, "tool": tool, "args": args, "letter": self.letter}
    def tools(self):
        return [{"name": "jawa/map_info"}]
    def close(self):
        pass

if MODE == "no_read":
    out = sys.stdout.buffer
    out.write(SW.RELAY_MARK + b'{"ready": true}\n')
    out.flush()
    time.sleep(4)
    sys.exit(0)

SW.RealBridge = Fake
sys.exit(SW.main(["relay", "b"]))
'''


def relay(mode="ok", **kw):
    argv = [sys.executable, "-c", FAKE % {"here": HERE, "mode": mode}]
    return SW.RelayBridge("b", argv=argv, env=dict(os.environ), **kw)


def test_relay_answers_a_call():
    b = relay()
    try:
        assert b.tools() == [{"name": "jawa/map_info"}]
        d = b.call("rimworld/get_game_info", {"x": 1})
        assert d == {"success": True, "tool": "rimworld/get_game_info", "args": {"x": 1}, "letter": "b"}, d
        args = {"payload": "x" * (2 ** 20)}
        assert b.call("jawa/map_info", args)["args"] == args     # one child serves many calls
    finally:
        b.close()
    assert b.P is None


def test_relay_carries_each_kind_of_failure():
    b = relay()
    try:
        for tool, kind in (("fail", CallFailed), ("lost", ReplyLost), ("boom", ReplyLost)):
            try:
                b.call(tool, {})
            except kind as e:
                assert tool in str(e) or "boom" in str(e), e
            else:
                raise AssertionError("%s did not raise %s" % (tool, kind.__name__))
        assert b.call("after", {})["tool"] == "after"                     # a failed call leaves the relay usable
    finally:
        b.close()


def test_relay_no_game_is_a_fault_at_open():
    try:
        relay("no_game")
    except Fault as e:
        assert e.name == "NO_GAME", e
    else:
        raise AssertionError("a relay whose bridge did not answer opened")


def test_relay_hang_is_reply_lost_and_the_child_ends():
    b = relay(call_s=1.0)
    child = b.P
    t0 = time.time()
    try:
        b.call("hang", {})
    except ReplyLost:
        pass
    else:
        raise AssertionError("a hung relay call returned")
    assert time.time() - t0 < 10, "the hang guard did not end the wait"
    assert b.P is None and child.poll() is not None, "the hung child was left running"
    try:
        assert b.call("again", {})["tool"] == "again"                     # the next call opens a fresh relay
    finally:
        b.close()


def test_relay_write_stall_ends_the_child_at_the_call_deadline():
    b = relay("no_read", call_s=0.25)
    child = b.P
    started = time.monotonic()
    try:
        try:
            b.call("rimworld/get_game_info", {"payload": "x" * (2 ** 20)})
        except ReplyLost:
            assert time.monotonic() - started < 3, "the write outlasted the call guard"
            assert b.P is None and child.poll() is not None, "the blocked child was left running"
        else:
            raise AssertionError("a relay that never read the request returned")
    finally:
        b.close()


def test_relay_python_that_will_not_start_is_no_game():
    try:
        SW.RelayBridge("b", argv=["/nonexistent/python.exe", "x"], env=dict(os.environ))
    except Fault as e:
        assert e.name == "NO_GAME" and "python.exe" in str(e), e
    else:
        raise AssertionError("a relay with no interpreter opened")


def test_wsl_picks_the_relay_windows_the_socket():
    made = []

    class Rec(object):
        def __init__(self, letter):
            made.append((self.kind, letter))

    class R(Rec):
        kind = "real"

    class L(Rec):
        kind = "relay"

    real, rel, osname = SW.RealBridge, SW.RelayBridge, SW.os.name
    SW.RealBridge, SW.RelayBridge = R, L
    try:
        SW.os.name = "posix"
        SW.bridge("b")
        SW.os.name = "nt"
        SW.bridge("b")
    finally:
        SW.RealBridge, SW.RelayBridge, SW.os.name = real, rel, osname
    assert made == [("relay", "b"), ("real", "b")], made


def test_live_look_opens_the_bridge_through_the_chooser():
    from unittest.mock import patch

    import judge_beside as JB

    # Stop at bridge open so the selected game is checked without a live game or card run.
    with tempfile.TemporaryDirectory() as store, \
            patch.object(JB, "look_store", return_value=store), \
            patch.object(JB, "scene_contract_at", return_value={}), \
            patch.object(SW, "bridge", side_effect=Fault("NO_GAME", detail="offline test")) as connector:
        try:
            JB.live_look(".", "test-mod", "test-commit", None, None, "b", "test-scene")
        except JB.CouldNotLook:
            pass
        else:
            raise AssertionError("live look continued after bridge open failed")
        connector.assert_called_once_with("b")


def test_relay_env_crosses_the_take():
    env = SW.relay_env("a", base={"RM_HOST_GUARD_GEN": "7", "RM_HOST_GUARD_GAME": "a", "RIMFLOW_SEAT": "BENCH",
                                   "GABP_TOKEN": "stale", "WSLENV": "FOO"})
    names = [w.split("/")[0] for w in env["WSLENV"].split(":")]
    for k in ("RM_HOST_GUARD_GEN", "RM_HOST_GUARD_GAME", "RIMFLOW_SEAT", "FOO"):
        assert k in names, (k, env["WSLENV"])
    assert "GABP_TOKEN" not in env, "ArchBig's relay kept another game's token"
    assert "GABP_TOKEN" not in names


def test_scene_open_connects_through_the_platform_bridge():
    from unittest.mock import patch
    with patch.object(SW, "bridge", return_value="relay") as connector:
        assert SW.RealWorld().connect("b") == "relay"
        connector.assert_called_once_with("b")


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_")]


def platform_tests():
    return (test_wsl_picks_the_relay_windows_the_socket,) if os.name == "nt" else TESTS


def main():
    tests = platform_tests()
    bad = 0
    for t in tests:
        try:
            t()
            print("PASS %s" % t.__name__)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL %s: %s: %s" % (t.__name__, type(e).__name__, e))
    print("BRIDGE_RELAY: %s (%d/%d)" % ("PASS" if not bad else "FAIL", len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
