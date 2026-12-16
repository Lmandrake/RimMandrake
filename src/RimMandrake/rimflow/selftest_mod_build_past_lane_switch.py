#!/usr/bin/env python3
"""selftest_mod_build_past_lane_switch.py: `pipe off family:list_dispatch` stops ticket launching, not a mod's own
build or repair. list_dispatch._off asks only the families it is given; the default still asks the lane's family.

    python3 src/RimMandrake/rimflow/selftest_mod_build_past_lane_switch.py
"""
import os
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import control as C  # noqa: E402
import list_dispatch as LD  # noqa: E402

FAILS = []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def main():
    asked = []

    def blocked(spec, p=None, now=None):
        asked.append(spec["family"])
        return "OFF (family:list_dispatch, test)" if spec["family"] == LD.FAMILY else None

    with patch.object(C, "blocked", blocked), patch.object(LD, "_game_paused", lambda i, w, p=None: (None, None)), \
            patch.object(LD, "_paused_class", lambda i, w, p=None: (None, None)):
        why, cnl = LD._off("X_ITEM", "SomeMod", {})
        check(bool(why) and "family:list_dispatch" in why and cnl is None, "the default asks the lane's family: a ticket reads off (%r)" % why)
        del asked[:]
        why, cnl = LD._off("X_ITEM", "SomeMod", {}, families=("detached",))
        check(why is None and cnl is None, "mod work asks only 'detached': the lane's family switch does not refuse it (%r)" % why)
        check(asked == ["detached"], "only the given family was asked (%r)" % asked)

    def blocked_mod(spec, p=None, now=None):
        return "OFF (mod:SomeMod, test)" if spec.get("mod") == "SomeMod" else None

    with patch.object(C, "blocked", blocked_mod):
        why, _ = LD._off("X_ITEM", "SomeMod", {}, families=("detached",))
        check(bool(why) and "mod:SomeMod" in why, "a mod's own switch still refuses its build (%r)" % why)
    # the queue's pickup and run read the same switch (whole_jobs.mod_facts): a taken send must not sit queued on it
    import whole_jobs as WJ
    calls = []
    lane_stop = "OFF (family:%s, act ct_1 at now): test" % LD.FAMILY

    def facts(iid, now, families=None, *, provider="codex", model=None):
        assert provider == "codex" and model is None, (provider, model)
        calls.append(families)
        off = None if families == ("detached",) else lane_stop
        return {"items": {iid: {"off": off, "effect": "test-effect"}}, "runs": {}}

    with patch.object(WJ.CL, "hand_facts", facts):
        f = WJ.CL.mod_facts("X_ITEM", 0, "SomeMod")
        check(f["items"]["X_ITEM"]["off"] is None and calls == [None, ("detached",)],
              "a queued mod build is read past the lane's family switch (%r, %r)" % (f, calls))
        del calls[:]
        f = WJ.CL.mod_facts("X_ITEM", 0, None)
        check("family:" in str(f["items"]["X_ITEM"]["off"]) and calls == [None],
              "a queued ticket with no build_mod still reads off (%r)" % calls)
    # Pickup gets build_mod from the accepted send. Run gets it from the worker packet.
    claim = dict(item="X_ITEM", provider="codex", attempt="test-attempt", host=WJ.ARCH)
    sent = dict(state="sent", attempt=claim["attempt"], host=claim["host"],
                request=dict(provider=claim["provider"], build_mod="SomeMod"))
    with patch.object(WJ.CL, "hand_facts", facts), patch.object(WJ, "local_host", return_value=WJ.ARCH), \
            patch.object(WJ.CL, "saved_status", return_value={"items": {"X_ITEM": sent}}), \
            patch.object(WJ.CL, "read_advice", return_value={}), \
            patch.object(WJ.CL, "share", return_value=(True, None)):
        answer = WJ.pickup(claim)
        check(answer["why"] is None, "pickup admits the sent mod build past the lane switch (%r)" % answer)

        # An already-satisfied outcome check proves run passed admission without launching a worker.
        with patch.object(LD, "load_cfg", return_value={}), patch.object(WJ, "local_room", return_value={}), \
                patch.object(WJ, "room_refusal", return_value=None), \
                patch.object(WJ.CL, "run_check", return_value=("holds", None)), \
                patch.object(WJ, "job_root", side_effect=AssertionError("the self-test must not launch a worker")):
            answer = WJ.run(dict(claim, route_protocol=1, build_mod="SomeMod"))
        check(answer.get("state") == "whole_returned" and answer.get("outcome") == "done",
              "run reaches the mod build's outcome check past the lane switch (%r)" % answer)

    # Exercise the applied drain with the accepted build request and no live probes or starts.
    lane = WJ.CL
    queued = {
        "X_ITEM": dict(sent, state="queued"),
        "X_TICKET": dict(sent, state="queued", attempt="ticket-attempt", request={"provider": "codex"}),
    }
    state = {"codex_lane": {"items": queued}}
    off = {"items": {iid: {"off": "OFF (family:list_dispatch, test)"} for iid in queued}, "runs": {}}
    with patch.multiple(lane, sync_host_results=lambda *a, **k: None,
                        retry_routed_showings=lambda *a: None,
                        retire_closed_unpicked=lambda *a: False, reconcile_routed=lambda *a: None,
                        gemini_room=lambda *a: None, offer_gemini=lambda *a, **k: None,
                        plan=lambda *a, **k: {"take": [], "rows": []}, execute=lambda *a: None), \
            patch.object(C, "probe_marked_routes"), patch.object(lane, "hand_facts", facts), \
            patch.object(lane, "dispatch_queued") as dispatch:
        lane.step({}, state, off, 0, {"codex_notice": lambda: None, "codex_advice": lambda: {},
                                      "gemini_available": lambda: False}, True, (True, ""))
    drained = []
    for call in dispatch.call_args_list:
        iid, hand = call.args[2:4]
        drained.append((iid, hand["items"][iid]["off"]))
    check(sorted(drained) == [("X_ITEM", None), ("X_TICKET", lane_stop)],
          "the applied queue drain passes only the mod build past the lane switch (%r)" % drained)
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
