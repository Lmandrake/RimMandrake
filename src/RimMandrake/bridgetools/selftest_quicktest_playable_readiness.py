#!/usr/bin/env python3
"""Selftest for HARNESS_REPAIR_CAUSE_EF55BA80: quicktest debug-game starts must request readiness='playable'.

Sighting: testq J20261226T033124Z-6e12b4.a1 (LeaningScrub, SteveDesktop, RimWorld 1.7.5041 rev1065).
With readiness='mapData', rimworld/start_debug_game_ready returns mid-MapInitializing before RimWorld 1.7's
first-frame frame-rest completes (131.8 s in session bc5e43ff0bcc43a8a43809d357e1667e). The follow-up
rimworld/get_game_info then hits RimBridgeServer's 30 s per-call main-thread dispatch limit and aborts the
whole job as GAME: world_start_no_map even though the game recovers cleanly with 0 Player.log exceptions.
With readiness='playable', RimBridgeServer stays inside its own readiness retry loop until the game is
actually playable, without widening timeoutMs (stays 280000).

    python3 src/RimMandrake/bridgetools/selftest_quicktest_playable_readiness.py
"""
import contextlib
import io
import json
import os
import runpy
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
UTILS = os.path.join(ROOT, "src", "RimMandrake", "Utils")
MODCHECK = os.path.join(UTILS, "modcheck")
PROVE_SCRIPT = os.path.join(HERE, "prove_quicktest_world.py")

for p in (UTILS, MODCHECK):
    if p not in sys.path:
        sys.path.insert(0, p)

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s%s" % ("ok  " if cond else "FAIL", name, (" -- " + detail) if detail else ""))
    if not cond:
        FAILS.append(name)


def _run_prove(start_reply=None, map_count=1, fail_post_lifecycle_get_game_info=False,
               simulate_mapdata_stall=False):
    """Run the real prove_quicktest_world.py against a fake bridge recording every call and params."""
    calls = []
    state = {"programState": "Entry", "hasCurrentGame": False}
    info_calls = [0]
    started_readiness = [None]

    class FakeBridge:
        def __init__(self, **kw):
            pass

        def connect(self):
            pass

        def call(self, tool, params):
            p = dict(params or {})
            calls.append((tool, p))
            if tool == "rimworld/get_ui_state":
                return {"content": [{"text": json.dumps(dict(state))}]}
            if tool == "rimworld/start_debug_game_ready":
                started_readiness[0] = p.get("readiness")
                rep = dict(start_reply) if start_reply is not None else {"success": True}
                if rep.get("success") is True:
                    state.update(programState="Playing", hasCurrentGame=True)
                return {"content": [{"text": json.dumps(rep)}]}
            if tool == "rimworld/get_game_info":
                info_calls[0] += 1
                if simulate_mapdata_stall and started_readiness[0] != "playable" and info_calls[0] >= 2:
                    return {"content": [{"text": json.dumps({
                        "success": False,
                        "message": "RimWorld's main thread did not start this call within 30 seconds, so the bridge cancelled it.",
                    })}]}
                if fail_post_lifecycle_get_game_info and info_calls[0] >= 2:
                    return {"content": [{"text": json.dumps({"success": False, "message": "bridge refused"})}]}
                return {"content": [{"text": json.dumps({"status": "game_loaded", "ticksGame": 1, "mapCount": map_count})}]}
            raise AssertionError("unexpected bridge tool: %s" % tool)

    fake_rb = types.ModuleType("rimbridge_client")
    fake_rb.RimBridge = FakeBridge
    fake_rb.resolve_endpoint = lambda: ("127.0.0.1", 0, "fake-token")
    fake_rb.DeadlineError = type("DeadlineError", (Exception,), {})
    fake_rb.DriverHeldError = type("DriverHeldError", (Exception,), {})
    fake_rb.IndeterminateError = type("IndeterminateError", (Exception,), {})
    fake_rb.RetiredToolError = type("RetiredToolError", (Exception,), {})
    fake_rb.UnknownParameterError = type("UnknownParameterError", (Exception,), {})

    tm = __import__("time")
    saved_rb, saved_sleep, saved_mono = sys.modules.get("rimbridge_client"), tm.sleep, tm.monotonic
    sys.modules["rimbridge_client"] = fake_rb
    now = [tm.monotonic()]
    tm.sleep = lambda s: now.__setitem__(0, now[0] + max(float(s), 0.01))
    tm.monotonic = lambda: now[0]
    out = io.StringIO()
    code = 0
    try:
        with contextlib.redirect_stdout(out):
            runpy.run_path(PROVE_SCRIPT, run_name="__main__")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    finally:
        tm.sleep, tm.monotonic = saved_sleep, saved_mono
        if saved_rb is None:
            sys.modules.pop("rimbridge_client", None)
        else:
            sys.modules["rimbridge_client"] = saved_rb
    return code, out.getvalue(), calls


def test_prove_quicktest_world_requests_playable_readiness():
    code, out, calls = _run_prove(simulate_mapdata_stall=True)
    starts = [p for t, p in calls if t == "rimworld/start_debug_game_ready"]
    check("prove_quicktest_world_requests_playable_readiness",
          code == 0 and len(starts) == 1
          and starts[0].get("readiness") == "playable"
          and starts[0].get("pauseIfNeeded") is True
          and starts[0].get("timeoutMs") == 280000,
          "rc=%s starts=%r out=%r" % (code, starts, out.strip()[-160:]))


def test_prove_quicktest_world_still_refuses_bad_outcomes():
    code_refused, out_ref, _ = _run_prove(start_reply={"success": False, "message": "start refused"}, map_count=1)
    code_two_maps, _, _ = _run_prove(map_count=2)
    code_unmeasured, out_unm, _ = _run_prove(fail_post_lifecycle_get_game_info=True)
    check("prove_quicktest_world_still_refuses_bad_outcomes",
          code_refused == 2 and "UNMEASURED:" in out_ref
          and code_two_maps == 1
          and code_unmeasured == 2 and "UNMEASURED:" in out_unm,
          "refused=%s two_maps=%s unmeasured=%s" % (code_refused, code_two_maps, code_unmeasured))


def test_await_lifecycle_start_requests_playable_readiness():
    import await_lifecycle as AL
    seen = []
    started = [False]

    def fake_call(tool, **params):
        seen.append((tool, dict(params)))
        if tool == "rimworld/get_ui_state":
            return {"programState": "Playing" if started[0] else "Entry", "hasCurrentGame": started[0]}
        if tool == "rimworld/start_debug_game_ready":
            started[0] = True
            return {"success": True}
        if tool == "rimworld/get_game_info":
            return {"mapCount": 1}
        raise AssertionError("unexpected tool: %s" % tool)

    now = [0.0]
    lc = AL.await_lifecycle(fake_call, state="map_ready", deadline_s=300.0, start=True, poll_s=1.0,
                            clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
    starts = [p for t, p in seen if t == "rimworld/start_debug_game_ready"]
    check("await_lifecycle_start_requests_playable_readiness",
          lc.ok and AL.START_PARAMS.get("readiness") == "playable"
          and len(starts) == 1
          and starts[0].get("readiness") == "playable"
          and starts[0].get("pauseIfNeeded") is True
          and starts[0].get("timeoutMs") == 280000,
          "START_PARAMS=%r starts=%r lc=%r" % (AL.START_PARAMS, starts, lc))


def test_modcheck_runner_ensure_live_colony_requests_playable_readiness():
    import runner as R
    seen = []
    colonist_calls = [0]

    class FakeClient:
        def call(self, tool, params=None):
            seen.append((tool, dict(params or {})))
            if tool == "jawa/list_pawns":
                colonist_calls[0] += 1
                if colonist_calls[0] == 1:
                    return {"success": True, "truncated": False, "pawns": []}
                return {"success": True, "truncated": False,
                        "pawns": [{"id": "Human1", "isPlayer": True, "intelligence": "Humanlike", "dead": False}]}
            if tool == "rimworld/go_to_main_menu":
                return {"success": True}
            if tool == "rimworld/start_debug_game_ready":
                return {"success": True}
            if tool == "rimworld/get_ui_state":
                return {"programState": "Playing", "hasCurrentGame": True}
            if tool == "rimworld/get_game_info":
                return {"mapCount": 1}
            if tool == "rimbridge/get_bridge_status":
                return {"state": {"automationReady": True, "longEventPending": False}}
            if tool == "jawa/companion_handshake":
                return {"effectiveProfile": "test"}
            raise AssertionError("unexpected tool: %s" % tool)

    rec = {"driver": "test_driver"}
    res = R.ensure_live_colony(rec, _client=FakeClient(), _patience_s=10, _sleep=lambda s: None)
    starts = [p for t, p in seen if t == "rimworld/start_debug_game_ready"]
    check("modcheck_runner_ensure_live_colony_requests_playable_readiness",
          res == "restored" and len(starts) == 1
          and starts[0].get("readiness") == "playable"
          and starts[0].get("pauseIfNeeded") is True
          and starts[0].get("timeoutMs") == 280000,
          "res=%r starts=%r" % (res, starts))


def test_modcheck_runner_load_site_again_requests_playable_readiness():
    import runner as R
    seen = []
    started = [False]

    class FakeSession:
        _rb = None

        def call(self, tool, **params):
            seen.append((tool, dict(params)))
            if tool == "jawa/map_info":
                return {"success": True, "tile": 999999, "mapBiome": "TemperateForest", "sizeX": 250, "sizeZ": 250}
            if tool == "rimworld/go_to_main_menu":
                return {"success": True}
            if tool == "rimworld/get_ui_state":
                return {"programState": "Playing" if started[0] else "Entry"}
            if tool == "rimworld/start_debug_game_ready":
                started[0] = True
                return {"success": True}
            raise AssertionError("unexpected tool: %s" % tool)

    out = R._load_site_again(FakeSession())
    starts = [p for t, p in seen if t == "rimworld/start_debug_game_ready"]
    check("modcheck_runner_load_site_again_requests_playable_readiness",
          "fresh debug map" in out and len(starts) == 1
          and starts[0].get("readiness") == "playable"
          and starts[0].get("pauseIfNeeded") is True
          and starts[0].get("timeoutMs") == 280000,
          "out=%r starts=%r" % (out, starts))


def test_test_site_saves_fresh_quicktest_requests_playable_readiness():
    import test_site_saves as T
    seen = []
    started = [False]

    def fake_call(tool, **params):
        seen.append((tool, dict(params)))
        if tool == "rimworld/go_to_main_menu":
            return {"success": True}
        if tool == "rimworld/get_ui_state":
            return {"programState": "Playing" if started[0] else "Entry"}
        if tool == "rimworld/start_debug_game_ready":
            started[0] = True
            return {"success": True}
        if tool == "jawa/map_info":
            return {"success": True, "tile": 42, "mapBiome": "TemperateForest",
                    "sizeX": 250, "sizeZ": 250, "outdoorTempNow": 21.0}
        raise AssertionError("unexpected tool: %s" % tool)

    res = T.fresh_quicktest(fake_call, sleep=lambda s: None, budget_s=10)
    starts = [p for t, p in seen if t == "rimworld/start_debug_game_ready"]
    check("test_site_saves_fresh_quicktest_requests_playable_readiness",
          res.get("start") is True and len(starts) == 1
          and starts[0].get("readiness") == "playable"
          and starts[0].get("pauseIfNeeded") is True
          and starts[0].get("timeoutMs") == 280000,
          "res=%r starts=%r" % (res, starts))


def main():
    test_prove_quicktest_world_requests_playable_readiness()
    test_prove_quicktest_world_still_refuses_bad_outcomes()
    test_await_lifecycle_start_requests_playable_readiness()
    test_modcheck_runner_ensure_live_colony_requests_playable_readiness()
    test_modcheck_runner_load_site_again_requests_playable_readiness()
    test_test_site_saves_fresh_quicktest_requests_playable_readiness()
    print("RESULT %s (%d failure(s))" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
