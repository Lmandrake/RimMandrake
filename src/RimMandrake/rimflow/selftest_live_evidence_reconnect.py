#!/usr/bin/env python3
"""selftest_live_evidence_reconnect.py - a live look outlives the game restart its own fixer makes.

The judge loop of a live look (judge_beside.live_look) opens one bridge before the first look. A sealed refusal starts a fixer
that deploys the repair, restarts the game and restages the scene in the same game; the loop then reads the loaded build on
its first bridge. Three FlowWorks judge loops on 2026-12-11 (looks LOOK-FlowWorks-live_game-1-8cb80e, -805b2d, -9deb51)
each stopped there as real_stop on "jawa/running_mods: ReplyLost ... connection forcibly closed", so no fresh judge ever
looked at the published repair. Two faults made that stop:
  RETRY   LiveEvidence.call turned the first ReplyLost into CouldNotLook, with no second call on a new connection.
  TOKEN   scene_world.RealBridge kept the endpoint (the bridge token) it read when it was made, so a reopen after the
          restart would offer the dead launch's token (a new launch writes a new token).
Cases: each fault planted fails its case; the fixed code passes both, and a second lost reply still reads CouldNotLook.
Exit 0 all PASS, 1 a FAIL.
"""
import os
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
for d in (HERE, UTILS):
    if d not in sys.path:
        sys.path.insert(0, d)

import judge_beside as JB  # noqa: E402
import scene_world  # noqa: E402
from scene_core import ReplyLost  # noqa: E402

RESULTS = []


def case(name, ok, detail=""):
    RESULTS.append((name, ok))
    print("%-4s %-44s %s" % ("PASS" if ok else "FAIL", name, detail))


class LosesFirst(object):
    """A bridge whose first `lost` calls lose their reply (the game restarted under it), then answers."""

    def __init__(self, lost):
        self.lost, self.calls = lost, []

    def call(self, tool, args):
        self.calls.append(tool)
        if len(self.calls) <= self.lost:
            raise ReplyLost("%s: bridge send failed ([WinError 10054] connection forcibly closed)" % tool)
        return {"success": True, "loaded": {"pid": 7}}


def retry_cases():
    live = JB.LiveEvidence("/repo", "Mod", "b", {}, "/tmp", LosesFirst(1), "abc")
    try:
        answer = live.call("jawa/running_mods", loadedOf="ours")
        case("RETRY one lost reply, then the answer", answer.get("loaded") == {"pid": 7}, "calls %s" % live.bridge.calls)
    except JB.CouldNotLook as exc:
        case("RETRY one lost reply, then the answer", False, "CouldNotLook: %s" % exc)
    live = JB.LiveEvidence("/repo", "Mod", "b", {}, "/tmp", LosesFirst(2), "abc")
    try:
        live.call("jawa/running_mods", loadedOf="ours")
        case("RETRY two lost replies read CouldNotLook", False, "an answer came from a bridge that never answered")
    except JB.CouldNotLook:
        case("RETRY two lost replies read CouldNotLook", live.bridge.calls == ["jawa/running_mods"] * 2,
             "calls %s" % live.bridge.calls)


class FakeRB(object):
    """rimbridge_client with no socket: each RimBridge records the token it was opened with."""

    class RimBridgeError(Exception):
        pass

    DriverHeldError = DeadlineError = UnknownParameterError = RetiredToolError = IndeterminateError = type(
        "Never", (Exception,), {})
    opened = []

    class RimBridge(object):
        def __init__(self, host, port, token, timeout, client_name):
            FakeRB.opened.append(token)
            self.sock = object()

        def connect(self):
            pass

        def close(self):
            self.sock = None


class FakeGI(object):
    DEFAULT = "a"
    tokens = ["tok-launch-1"]

    @staticmethod
    def env(letter):
        return {}

    @staticmethod
    def port(letter):
        return 5175

    @staticmethod
    def read_token(letter):
        return FakeGI.tokens[-1]


def token_cases():
    real_import = scene_world._import

    def fake_import(name, *dirs):
        return {"game_instance": FakeGI, "rimbridge_client": FakeRB}.get(name) or real_import(name, *dirs)

    FakeRB.opened[:] = []
    FakeGI.tokens[:] = ["tok-launch-1"]
    with patch.object(scene_world, "_import", fake_import), patch.dict(os.environ, {}, clear=False):
        rb = scene_world.RealBridge("b")
        rb.close()                          # a lost reply closes the socket (RealBridge.call)
        FakeGI.tokens.append("tok-launch-2")   # the fixer restarted the game: a new launch, a new token
        rb._open()
    case("TOKEN a reopen offers the token of the game now", FakeRB.opened == ["tok-launch-1", "tok-launch-2"],
         "tokens opened %s" % FakeRB.opened)


def main():
    retry_cases()
    token_cases()
    bad = [n for n, ok in RESULTS if not ok]
    print("%d PASS, %d FAIL" % (len(RESULTS) - len(bad), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
