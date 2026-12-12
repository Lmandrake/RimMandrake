#!/usr/bin/env python3
"""Unit tests deciding every promise of design/specs/2026-12-07-one-decider/step3_every_start_asks_the_router.md
(RIMMANDRAKE_ROUTE_MOD_RUNS_JUDGES_HAND_LAUNCHES_STEP_THREE).

Runs the real work_router, maturation_dispatch, judge_beside, fresh_reader, fast_add and detached_helper code against
fake snapshots, fake clocks, fake launchers and throwaway state folders. Writes no live state.
"""
import atexit
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ["RM_UNDER_SELFTEST"] = "1"
_TMP = tempfile.mkdtemp(prefix="selftest_step_three_")
atexit.register(shutil.rmtree, _TMP, True)
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "list_dispatch")
os.environ["RM_ROUTE_JOURNAL"] = os.path.join(_TMP, "route_journal.jsonl")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.db")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(_TMP, "conductor.md")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(_TMP, "handoffs.jsonl")
os.environ["RM_CARDS_LOOK_STORE"] = os.path.join(_TMP, "look_store")
os.environ["RM_FAST_ADD_BRIEFS"] = os.path.join(_TMP, "fast_add_briefs")

import control as C  # noqa: E402
import detached_helper as DH  # noqa: E402

C.init(p=Path(os.environ["RM_CONTROL_DB"]))
import fast_add as FA  # noqa: E402
import fresh_reader as FR  # noqa: E402
import gemini_lane as GL  # noqa: E402
import judge_beside as JB  # noqa: E402
import maturation_dispatch as MD  # noqa: E402
import route_journal as RJ  # noqa: E402
import work_router as R  # noqa: E402

NOW = 1796715000.0
ARCH = R.ARCH
STEVE = R.STEVE


def _snapshot(*, claude_arch=True, claude_steve=True, gemini_arch=True, codex_open=True,
              arch_account="steven", steve_account="lukas", arch_load_open=True, steve_load_open=True):
    def meter(left=80.0, state="MEASURED"):
        return dict(state=state, left=left, stale=False, periods=[], session={})

    return dict(
        schema=1,
        at=NOW,
        accounts={
            "codex": dict(meter(80.0 if codex_open else 10.0), provider="Codex", line=25.0),
            arch_account: dict(meter(75.0 if claude_arch else 15.0), provider="Claude", line=20.0),
            steve_account: dict(meter(70.0 if claude_steve else 10.0), provider="Claude", line=20.0),
            GL.POOL: dict(meter(90.0 if gemini_arch else 0.0), provider="Gemini", line=None),
            GL.CLAUDE_POOL: dict(meter(85.0), provider="Claude", line=None),
        },
        machines={
            ARCH: dict(
                live_account=arch_account,
                free_slots=4 if claude_arch else 0,
                gate=claude_arch,
                gate_why=None if claude_arch else f"NO: {arch_account} is at its line",
                load_open=arch_load_open,
                load_why=None if arch_load_open else "Archmagi over its load line",
                gemini_account=GL.POOL if gemini_arch else None,
                gemini_why=None if gemini_arch else "Archmagi Gemini slots are full",
            ),
            STEVE: dict(
                live_account=steve_account,
                free_slots=4 if claude_steve else 0,
                gate=claude_steve,
                gate_why=None if claude_steve else f"NO: {steve_account} is at its line",
                load_open=steve_load_open,
                load_why=None if steve_load_open else "SteveDesktop over its load line",
                gemini_account=None,
                gemini_why="Gemini CLI or sign-in marker is missing",
            ),
        },
        lanes={
            "Claude": {"at": NOW, "ready": 0, "running": 0},
            "Codex": {"slots": {"build": 2 if codex_open else 0, "review": 2 if codex_open else 0}, "states": {}},
        },
        offers=[],
        runs=[],
        waits=[],
        errors={},
        route_marks=[],
        reservations=R.default_reservations(),
    )


def t_mod_version_run_asks_the_router_once():
    """mod_version_run_asks_the_router_once: version_route_for asks the router once for (mod, version) and reuses it."""
    calls = []
    snap = _snapshot()

    def router_fn(req):
        calls.append(dict(req))
        return R.route_start(req, snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None)

    st = {"mods": {"Pyrelands": {}}}
    s = st["mods"]["Pyrelands"]
    fx = {"router_binds": lambda: True, "router_route": router_fn}

    r1 = MD.version_route_for(s, "Pyrelands", "0.2.0",
                              {"item": "RIMMANDRAKE_AUTOBUILD_PYRELANDS_1", "mod": "Pyrelands",
                               "stage": "offline_build", "needs": "offline"},
                              now=NOW, fx=fx)
    assert r1["provider"] is not None, r1
    assert len(calls) == 1, f"expected 1 router call at start, got {len(calls)}"
    assert not r1.get("reused"), r1

    # Card 2 and Card 3 of the same version run must NOT call the router again.
    r2 = MD.version_route_for(s, "Pyrelands", "0.2.0",
                              {"item": "RIMMANDRAKE_AUTOBUILD_PYRELANDS_1", "mod": "Pyrelands",
                               "stage": "blind_challenge", "needs": "offline"},
                              now=NOW + 60, fx=fx)
    r3 = MD.version_route_for(s, "Pyrelands", "0.2.0",
                              {"item": "RIMMANDRAKE_AUTOBUILD_PYRELANDS_1", "mod": "Pyrelands",
                               "stage": "in_game", "needs": "bridge"},
                              now=NOW + 120, fx=fx)
    assert len(calls) == 1, f"router must not be asked again on later cards; got {len(calls)}"
    assert r2["reused"] is True and r3["reused"] is True
    assert (r2["provider"], r2["model"], r2["effort"], r2["machine"]) == (
        r1["provider"], r1["model"], r1["effort"], r1["machine"]
    )
    assert (r3["provider"], r3["model"], r3["effort"], r3["machine"]) == (
        r1["provider"], r1["model"], r1["effort"], r1["machine"]
    )

    # A NEW version (0.3.0) starts a fresh version run and asks the router once for the new version.
    r_new = MD.version_route_for(s, "Pyrelands", "0.3.0",
                                 {"item": "RIMMANDRAKE_AUTOBUILD_PYRELANDS_2", "mod": "Pyrelands",
                                  "stage": "offline_build", "needs": "offline"},
                                 now=NOW + 300, fx=fx)
    assert len(calls) == 2, f"new version should ask router once; got {len(calls)}"
    assert r_new["version"] == "0.3.0"


def t_resume_keeps_the_route():
    """resume_keeps_the_route: resuming or rotating a mod version run keeps its route without calling the router."""
    calls = []
    snap = _snapshot(gemini_arch=False, codex_open=False)

    def router_fn(req):
        calls.append(dict(req))
        return R.route_start(req, snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None)

    s = {}
    fx = {"router_binds": lambda: True, "router_route": router_fn,
          "holds": lambda _m: None, "stops": lambda _s: None}
    r1 = MD.version_route_for(s, "Ignition", "0.1.0",
                              {"item": "RIMMANDRAKE_AUTOBUILD_IGNITION_1", "mod": "Ignition",
                               "stage": "offline_build", "model": "opus", "keep_model": True},
                              now=NOW, fx=fx)
    assert r1["provider"] == "Claude" and r1["model"] == "opus"
    assert len(calls) == 1

    # Resume of the same version run (including fresh session after full context rotation) keeps the route.
    r_res = MD.version_route_for(s, "Ignition", "0.1.0",
                                 {"item": "RIMMANDRAKE_AUTOBUILD_IGNITION_1", "mod": "Ignition",
                                  "stage": "offline_build", "resume": True, "pins": {"session": "sess-builder-1"}},
                                 now=NOW + 600, fx=fx)
    r_rot = MD.version_route_for(s, "Ignition", "0.1.0",
                                 {"item": "RIMMANDRAKE_AUTOBUILD_IGNITION_1", "mod": "Ignition",
                                  "stage": "offline_build", "context_full_fresh": True},
                                 now=NOW + 900, fx=fx)
    assert len(calls) == 1, f"resume/context-rotation must not ask router again; got {len(calls)}"
    assert r_res["reused"] is True and r_rot["reused"] is True
    assert r_res["model"] == "opus" and r_res["machine"] == r1["machine"] and r_res["account"] == r1["account"]
    assert r_rot["model"] == "opus" and r_rot["machine"] == r1["machine"] and r_rot["account"] == r1["account"]

    # detached_helper.route_hand_launch skips calling router when RM_ROUTER_DECIDED=1 (or RM_MOD_VERSION_ROUTE on resume).
    args = type("Args", (), {
        "item": "RIMMANDRAKE_AUTOBUILD_IGNITION_1", "model": "opus", "effort": "high",
        "host": None, "resume": "sess-builder-1", "despite_off": None, "ordered_fix": None,
        "by_program": "maturation",
    })()
    env = {"RM_CONTROL_MOD": "Ignition", "RM_ROUTER_DECIDED": "1",
           "RM_MOD_VERSION_ROUTE": json.dumps(s["version_route"])}
    dh_res = DH.route_hand_launch(args, env, model_stated=True, router_fx=fx)
    assert dh_res is None, f"already-routed mod version resume should not re-ask router: {dh_res}"
    assert len(calls) == 1


def t_a_beside_look_uses_the_builders_slot():
    """The staged-game judge starts with every run slot held; safety and ordinary slot gates still decide."""
    with patch.object(JB, "_local_machine", return_value=ARCH):        # the host the look runs on, whatever this host is
        _beside_look_cases()


def _beside_look_cases():
    record = dict(unit="rm-builder", item="RIMMANDRAKE_BUILD_GIMMESOMESLACK_VERSION", status="running",
                  observed="live", machine=ARCH, provider="Claude", at=NOW - 60,
                  env={"RM_CONTROL_MOD": "GimmeSomeSlack", "RM_CONTROL_STAGE": "offline_build"})

    def snap_for(rec=record):
        snap = _snapshot()
        snap["machines"][ARCH]["free_slots"] = 0
        snap["runs"] = R.run_rows([rec] if rec else [], {}, NOW, {})
        return snap

    def route(snap, **kw):
        return JB.route_judge_look("GimmeSomeSlack", "live_game", model="opus", game="ArchSmall",
                                   binds=True, snapshot=snap, holds={}, stops="", game_lock={}, **kw)

    started = route(snap_for())
    assert (started["provider"], started["machine"], started["game"]) == ("Claude", ARCH, "ArchSmall"), started
    assert "builder" in started["why"].lower(), started
    driver = copy.deepcopy(record)
    driver["env"]["RM_CONTROL_STAGE"] = "in_game"
    assert route(snap_for(driver))["provider"] == "Claude"
    bundle = copy.deepcopy(record)
    bundle["env"]["RM_WORK_BUNDLE"] = "WB-mod-GimmeSomeSlack"
    assert route(snap_for(bundle))["provider"] == "Claude"
    assert route(snap_for(dict(record, machine="archmagi")))["provider"] == "Claude"
    # Exercise preparation's actual launch boundary: a granted route reaches the fake launcher once.
    fx = dict(binds=True, router_snapshot=snap_for(), holds={}, stops="", game_lock={})
    with patch.object(JB, "prepare_session", return_value={"session_id": "fresh-judge"}) as launch:
        JB.prepare(REPO, "GimmeSomeSlack", "live_game", "fixture", "opus", lambda *a, **k: None,
                   game="ArchSmall", router_fx=fx)
        assert launch.call_count == 1
        try:
            JB.prepare(REPO, "GimmeSomeSlack", "live_game", "fixture", "opus", lambda *a, **k: None,
                       game="ArchSmall", router_fx=dict(fx, router_snapshot=snap_for(None)))
        except JB.RouteWait as exc:
            assert "no free Claude slots" in str(exc), str(exc)
        else:
            raise AssertionError("preparation launched without a builder or a free slot")
        assert launch.call_count == 1

    def waits(snap, reason):
        try:
            route(snap)
        except JB.Refused as exc:
            assert reason in str(exc), (reason, str(exc))
        else:
            raise AssertionError("look started despite " + reason)

    for field, value, reason in (("load_open", False, "load line"), ("load_open", None, "load"),
                                 ("claude_pause", "Claude start pause", "pause"),
                                 ("gate", False, "gate closed"), ("gate", None, "gate not read"),
                                 ("slots_stale", True, "stale"), ("account_stale", True, "stale"),
                                 ("free_slots", None, "unreadable")):
        snap = snap_for()
        snap["machines"][ARCH][field] = value
        if field == "load_open":
            snap["machines"][STEVE][field] = value      # a closed load line moves the look when the other machine is open
        waits(snap, reason)
    snap = snap_for()
    snap["accounts"]["steven"]["left"] = 20.0
    waits(snap, "at its line")
    snap = snap_for()
    snap["accounts"]["steven"]["left"] = None
    waits(snap, "unreadable")
    snap = snap_for()
    snap["accounts"]["steven"]["stale"] = True
    waits(snap, "stale")
    snap = snap_for()
    snap["accounts"]["steven"]["session"] = {"closed_until": NOW + 60}
    waits(snap, "window")
    with patch.object(R, "_route_mark_for", return_value={"cause": "route held down"}):
        waits(snap_for(), "route held down")
    for field, value in (("status", "finished"), ("observed", "dead"), ("observed", DH.UNIT_COULD_NOT_LOOK),
                         ("machine", STEVE), ("provider", "Codex"), ("next_act_owner", "list_dispatch"),
                         ("ended", NOW - 1)):
        waits(snap_for(dict(record, **{field: value})), "no free Claude slots")
    for field, value in (("RM_CONTROL_MOD", "OtherMod"), ("RM_CONTROL_STAGE", "blind_challenge"),
                         ("RM_READ_ONLY", "1"), ("RM_CONTROL_WORK", "pipeline"),
                         ("RM_WORK_BUNDLE", "WB-ticket-1")):
        rec = copy.deepcopy(record)
        rec["env"][field] = value
        waits(snap_for(rec), "no free Claude slots")
    waits(snap_for(None), "no free Claude slots")
    for holds, stops, reason in (({"GimmeSomeSlack": "owner hold"}, "", "owner hold"),
                                 ({}, "pipe stopped", "pipe stopped")):
        try:
            JB.route_judge_look("GimmeSomeSlack", "live_game", model="opus", game="ArchSmall", binds=True,
                               snapshot=snap_for(), holds=holds, stops=stops, game_lock={})
        except JB.Refused as exc:
            assert reason in str(exc), str(exc)
        else:
            raise AssertionError("look started despite " + reason)
    hand = R.route_start({"item": "HAND", "kind": "hand_launch", "mod": "GimmeSomeSlack",
                          "model": "opus", "keep_model": True, "pins": {"game": "ArchSmall"}},
                         snapshot=snap_for(), binds=True, holds={}, stops="", game_lock={})
    assert hand["provider"] is None and "no free Claude slots" in hand["why"], hand
    hand = DH.route_hand_launch(SimpleNamespace(item="HAND", model="opus", host=ARCH),
                                {"RM_CONTROL_MOD": "GimmeSomeSlack", "RM_GAME_INSTANCE": "ArchSmall"},
                                model_stated=True, router_fx=dict(fx, router_binds=True))
    assert not hand["ok"] and "no free Claude slots" in hand["why"], hand


def t_a_judge_look_moves_off_a_loaded_machine():
    """A look over its machine's load line starts on the other open machine; every other stop still stops it."""
    with patch.object(JB, "_local_machine", return_value=ARCH):        # the host the look runs on, whatever this host is
        _judge_look_moves_cases()


def _judge_look_moves_cases():
    def snap_for(**kw):
        snap = _snapshot(**kw)
        snap["machines"][ARCH]["free_slots"] = 0          # a live builder holds Archmagi's slot
        snap["runs"] = R.run_rows([dict(unit="rm-builder", item="RIMMANDRAKE_BUILD_GIMMESOMESLACK_VERSION",
                                        status="running", observed="live", machine=ARCH, provider="Claude",
                                        at=NOW - 60, env={"RM_CONTROL_MOD": "GimmeSomeSlack",
                                                          "RM_CONTROL_STAGE": "in_game"})], {}, NOW, {})
        return snap

    def route(snap, kind="live_game", game="ArchSmall", **kw):
        return JB.route_judge_look("GimmeSomeSlack", kind, model="opus", game=game, binds=True, snapshot=snap,
                                   holds={}, stops="", game_lock={}, **kw)

    def waits(snap, reason, **kw):
        try:
            route(snap, **kw)
        except JB.RouteWait as exc:
            assert reason in str(exc), (reason, str(exc))
            return str(exc)
        raise AssertionError("look started despite " + reason)

    # red before the change: Archmagi over its line, SteveDesktop open -> the look starts on SteveDesktop
    moved = route(snap_for(arch_load_open=False))
    assert (moved["provider"], moved["machine"], moved["account"], moved["game"]) == ("Claude", STEVE, "lukas", "ArchSmall"), moved
    assert "load line" in moved["why"] and ARCH in moved["why"], moved
    # every other look kind moves the same way
    for kind in ("code_fix", "repaired_check", "art", "walk_brief", "blind_round"):
        got = route(snap_for(arch_load_open=False), kind=kind, game=None)
        assert got["machine"] == STEVE and got["provider"] == "Claude", (kind, got)
    # green: the preferred machine under its line keeps the look, with SteveDesktop open too
    kept = route(snap_for())
    assert kept["machine"] == ARCH and "builder" in kept["why"].lower(), kept
    kept = route(snap_for(), kind="code_fix", game=None)
    assert kept["machine"] == ARCH, kept
    # the game's machine is the preferred one: a game on SteveDesktop moves to Archmagi when SteveDesktop is loaded
    snap = snap_for(steve_load_open=False)
    snap["machines"][ARCH]["free_slots"] = 4
    got = route(snap, game="Steve1")
    assert got["machine"] == ARCH, got
    # every machine over its line -> the look waits and names both load readings
    both = waits(snap_for(arch_load_open=False, steve_load_open=False), "load line")
    assert "Archmagi over its load line" in both and "SteveDesktop over its load line" in both, both
    # the other machine's own stops still stop the moved look
    snap = snap_for(arch_load_open=False)
    snap["machines"][STEVE]["claude_pause"] = "Claude start pause"
    waits(snap, "pause")
    snap = snap_for(arch_load_open=False, claude_steve=False)
    waits(snap, "line")
    snap = snap_for(arch_load_open=False)
    snap["machines"][STEVE]["free_slots"] = 0
    waits(snap, "no free Claude slots")
    snap = snap_for(arch_load_open=False)
    snap["machines"][STEVE]["load_open"] = None
    waits(snap, "load")
    snap = snap_for(arch_load_open=False)
    snap["machines"][STEVE]["slots_stale"] = True
    waits(snap, "stale")
    with patch.object(R, "_route_mark_for", side_effect=lambda marks, name, prov, acct: (
            {"cause": "%s route held down" % name} if name == STEVE else None)):
        waits(snap_for(arch_load_open=False), "route held down")
    # a stop of the preferred machine that is not its load line never moves the look
    for field, value, reason in (("claude_pause", "Claude start pause", "pause"), ("gate", False, "gate closed"),
                                 ("slots_stale", True, "stale")):
        snap = snap_for()
        snap["machines"][ARCH][field] = value
        waits(snap, reason)
    snap = snap_for(claude_arch=False, arch_load_open=True)
    waits(snap, "line")
    with patch.object(R, "_route_mark_for", side_effect=lambda marks, name, prov, acct: (
            {"cause": "%s route held down" % name} if name == ARCH else None)):
        waits(snap_for(), "route held down")
        waits(snap_for(arch_load_open=False), "route held down")
    # a pause beside a load line is the pause's stop: the look does not move
    snap = snap_for(arch_load_open=False)
    snap["machines"][ARCH]["claude_pause"] = "Claude start pause"
    waits(snap, "pause")
    # holds, pipe stops and a held game stop it before any machine is read
    for holds, stops, game_lock, reason in (({"GimmeSomeSlack": "owner hold"}, "", {}, "owner hold"),
                                            ({}, "pipe stopped", {}, "pipe stopped"),
                                            ({}, "", {"ArchSmall": "ArchSmall is held by rm-other"}, "held by rm-other")):
        try:
            JB.route_judge_look("GimmeSomeSlack", "live_game", model="opus", game="ArchSmall", binds=True,
                                snapshot=snap_for(arch_load_open=False), holds=holds, stops=stops, game_lock=game_lock)
        except JB.Refused as exc:
            assert reason in str(exc), str(exc)
        else:
            raise AssertionError("look started despite " + reason)
    lock_reason = "ArchSmall is held by rm-other-unit"
    try:
        JB.route_judge_look("GimmeSomeSlack", "live_game", model="opus", game="ArchSmall", binds=True,
                            snapshot=snap_for(arch_load_open=False), holds={}, stops="",
                            game_lock={"ArchSmall": lock_reason})
    except JB.Refused as exc:
        assert lock_reason in str(exc), str(exc)
    else:
        raise AssertionError("a live-game judge moved despite the held game")
    # an explicit machine pin and pipeline calibrations never move
    for kw, label in (({"machine": ARCH}, "a pinned look"),
                      ({"work": "pipeline", "game": None}, "a pipeline calibration")):
        try:
            route(snap_for(arch_load_open=False), **kw)
        except JB.RouteWait as exc:
            assert "load line" in str(exc), str(exc)
        else:
            raise AssertionError("%s moved" % label)


def t_judge_route_is_blind_to_the_maker():
    """judge_route_is_blind_to_the_maker: router never gives the maker's session to a judge or fresh reader."""
    snap = _snapshot()
    maker_sid = "11111111-2222-3333-4444-555555555555"

    # 1. Direct router refusal if someone tries to pin a judge to the maker's session.
    bad = R.route_start(
        {"item": "LOOK_PYRELANDS", "kind": "judge", "mod": "Pyrelands", "blind_judge": True,
         "maker_session": maker_sid, "pins": {"session": maker_sid}},
        snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None,
    )
    assert bad["provider"] is None, f"router must refuse maker session for judge: {bad}"
    assert "blind" in bad["why"].lower() or "maker" in bad["why"].lower(), bad

    # 2. Normal judge_beside routing gets a valid route with session != maker_sid and excluded_sessions recorded.
    jroute = JB.route_judge_look(
        "Pyrelands", "blind_round", maker_session=maker_sid,
        binds=True, snapshot=snap, holds=lambda _m: None, stops=lambda _s: None,
    )
    assert jroute["provider"] is not None, jroute
    assert jroute.get("session") != maker_sid
    assert maker_sid in (jroute.get("excluded_sessions") or ())

    # 3. judge_launch_spec refuses forking the maker's session directly.
    refused = False
    try:
        JB.judge_launch_spec(os.path.join(_TMP, "room"), "blind_round", model="opus",
                             fork_session_id=maker_sid, maker_sessions=[maker_sid])
    except JB.Refused as exc:
        refused = "maker" in str(exc).lower() or "blind" in str(exc).lower()
    assert refused, "judge_launch_spec must refuse maker session as fork target"

    # 4. fresh_reader.route_fresh_read excludes the maker session.
    fr_calls = []

    def fr_router(req):
        fr_calls.append(dict(req))
        return R.route_start(req, snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None)

    froute = FR.route_fresh_read(
        Path(REPO), "abcdef1234567890", ["src/RimMandrake/rimflow/work_router.py"],
        maker_sessions=[maker_sid],
        router_fx={"router_binds": lambda: True, "router_route": fr_router, "skip_git_makers": True},
    )
    assert froute["provider"] is not None, froute
    assert froute.get("session") != maker_sid
    assert maker_sid in fr_calls[0].get("maker_session", ())


def t_stated_model_of_a_hand_launch_is_kept():
    """stated_model_of_a_hand_launch_is_kept: hand launch with --model opus keeps Opus, gets machine+account, journals."""
    snap = _snapshot(gemini_arch=True, codex_open=True, claude_arch=True, arch_account="steven")
    route = R.route_start(
        {"item": "RIMMANDRAKE_HAND_TEST_ONE", "kind": "hand_launch", "model": "opus", "keep_model": True,
         "needs": "offline"},
        snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None,
    )
    assert route["provider"] == "Claude", f"stated --model opus must stay Claude, not {route}"
    assert route["model"] == "opus", route
    assert route["machine"] in (ARCH, STEVE), route
    assert route["account"] in ("steven", "lukas"), route

    # Via detached_helper.route_hand_launch + journal start line.
    jpath = os.path.join(_TMP, "unit_hand_journal.jsonl")
    old_j = os.environ.get("RM_ROUTE_JOURNAL")
    os.environ["RM_ROUTE_JOURNAL"] = jpath
    try:
        args = type("Args", (), {
            "item": "RIMMANDRAKE_HAND_TEST_ONE", "model": "opus", "effort": None,
            "host": None, "resume": None, "despite_off": None, "ordered_fix": None,
            "by_program": None,
        })()
        res = DH.route_hand_launch(
            args, {}, model_stated=True,
            router_fx={"router_binds": lambda: True, "router_snapshot": snap,
                       "holds": lambda _m: None, "stops": lambda _s: None},
        )
        assert res["ok"] is True, res
        assert res["route"]["model"] == "opus"
        assert res["route"]["machine"] in (ARCH, STEVE)
        assert res["route"]["account"] in ("steven", "lukas")

        rec = {"item": "RIMMANDRAKE_HAND_TEST_ONE", "model": res["route"]["model"],
               "effort": res["route"]["effort"], "account": res["route"]["account"],
               "why_chosen": res["route"]["why"], "at": NOW, "env": {}}
        DH._journal_detached_start(rec, "rm-bench-hand-1", NOW, machine=res["route"]["machine"])
        entries = RJ.read_entries(jpath)
        assert len(entries) == 1, entries
        assert entries[0]["model"] == "opus"
        assert entries[0]["machine"] == res["route"]["machine"]
        assert entries[0]["account"] == res["route"]["account"]
    finally:
        if old_j is None:
            os.environ.pop("RM_ROUTE_JOURNAL", None)
        else:
            os.environ["RM_ROUTE_JOURNAL"] = old_j


def t_pin_is_never_moved():
    """pin_is_never_moved: pinned game (ArchSmall) or pinned machine is kept; when closed it waits and never moves."""
    snap = _snapshot(claude_arch=True, claude_steve=True)

    # 1. Pinned game ArchSmall when open -> stays ArchSmall on Archmagi.
    r_ok = R.route_start(
        {"item": "RIMMANDRAKE_GAME_PIN_1", "kind": "mod_stage", "mod": "Pyrelands", "needs": "bridge",
         "pins": {"game": "ArchSmall"}},
        snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None,
        game_lock=lambda g: None,
    )
    assert r_ok["provider"] is not None, r_ok
    assert r_ok["game"] == "ArchSmall", r_ok
    assert r_ok["machine"] == ARCH, r_ok

    # 2. Pinned game ArchSmall when ArchSmall is busy/locked (even though ArchBig is free) -> WAITS, never ArchBig.
    r_busy = R.route_start(
        {"item": "RIMMANDRAKE_GAME_PIN_2", "kind": "mod_stage", "mod": "Pyrelands", "needs": "bridge",
         "pins": {"game": "ArchSmall"}},
        snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None,
        game_lock=lambda g: "ArchSmall is held by rm-other-unit" if g == "ArchSmall" else None,
    )
    assert r_busy["provider"] is None, f"busy pinned game must wait, not move: {r_busy}"
    assert r_busy["game"] == "ArchSmall", r_busy
    assert "ArchSmall" in r_busy["why"], r_busy
    assert "ArchBig" not in (r_busy.get("game") or "")

    # 3. Pinned machine Archmagi when both machines are open (offline prefers SteveDesktop without a pin) -> stays Archmagi.
    r_mach_open = R.route_start(
        {"item": "RIMMANDRAKE_MACH_PIN_ARCH", "kind": "hand_launch", "model": "opus", "keep_model": True,
         "pins": {"machine": ARCH}},
        snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None,
    )
    assert r_mach_open["provider"] == "Claude" and r_mach_open["machine"] == ARCH, r_mach_open

    # 4. Pinned machine SteveDesktop when SteveDesktop is over load line (while Archmagi is open) -> WAITS, never Archmagi.
    snap_steve_over = _snapshot(claude_arch=True, claude_steve=True, steve_load_open=False)
    r_mach = R.route_start(
        {"item": "RIMMANDRAKE_MACH_PIN_1", "kind": "hand_launch", "model": "opus", "keep_model": True,
         "pins": {"machine": STEVE}},
        snapshot=snap_steve_over, binds=True, holds=lambda _m: None, stops=lambda _s: None,
    )
    assert r_mach["provider"] is None, f"closed pinned machine must wait, never move to Archmagi: {r_mach}"
    assert STEVE in r_mach["why"], r_mach

    # 5. Pinned session keeps the session pin on Archmagi when open, and waits (never moves to SteveDesktop) when Archmagi is closed.
    r_sess_open = R.route_start(
        {"item": "RIMMANDRAKE_SESS_PIN_1", "kind": "hand_launch", "model": "opus", "keep_model": True,
         "pins": {"session": "sess-pinned-1"}},
        snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None,
    )
    assert r_sess_open["provider"] == "Claude" and r_sess_open["machine"] == ARCH, r_sess_open
    assert r_sess_open.get("session") == "sess-pinned-1", r_sess_open

    snap_arch_closed = _snapshot(claude_arch=False, claude_steve=True)
    r_sess_closed = R.route_start(
        {"item": "RIMMANDRAKE_SESS_PIN_2", "kind": "hand_launch", "model": "opus", "keep_model": True,
         "pins": {"session": "sess-pinned-1"}},
        snapshot=snap_arch_closed, binds=True, holds=lambda _m: None, stops=lambda _s: None,
    )
    assert r_sess_closed["provider"] is None, f"closed pinned session must wait, never move to SteveDesktop: {r_sess_closed}"
    assert r_sess_closed.get("session") == "sess-pinned-1" and ARCH in r_sess_closed["why"], r_sess_closed


def t_mod_run_climb_is_effort_only():
    """mod_run_climb_is_effort_only: failed check raises effort on the same run; past top effort hands to Conductor."""
    s = {
        "version_route": {
            "version": "0.2.0", "provider": "Claude", "machine": ARCH,
            "account": "steven", "model": "opus", "effort": "high", "climb_step": 0,
        }
    }
    step1 = MD.climb_mod_version_run(s, "Pyrelands", "offline check failed on bar B3", failed_check=True, now=NOW)
    assert step1["act"] == "effort_up", step1
    assert step1["step"] == "effort", step1
    assert step1["fresh_run"] is False, step1
    assert step1["same_run"] is True, step1
    assert step1["provider"] == "Claude" and step1["model"] == "opus", step1
    assert step1["effort"] == "xhigh" and step1["previous_effort"] == "high", step1
    assert s["version_route"]["effort"] == "xhigh"

    # Second failure at top effort (xhigh) must NOT start a fresh run on another provider or model (e.g. Fable).
    step2 = MD.climb_mod_version_run(s, "Pyrelands", "offline check still failed on bar B3", failed_check=True, now=NOW + 60)
    assert step2["act"] == "conductor", step2
    assert step2["fresh_run"] is False, step2
    assert step2["provider"] == "Claude" and step2["model"] == "opus" and step2["effort"] == "xhigh", step2
    assert "Conductor" in step2["why"] and "context" in step2["why"].lower(), step2

    # Non-work fault (failed_check=False, e.g. system kill) never climbs.
    s_sys = {
        "version_route": {
            "version": "0.2.0", "provider": "Claude", "machine": ARCH,
            "account": "steven", "model": "opus", "effort": "high", "climb_step": 0,
        }
    }
    no_step = MD.climb_mod_version_run(s_sys, "Pyrelands", "system kill", failed_check=False, now=NOW)
    assert no_step["act"] == "none" and s_sys["version_route"]["effort"] == "high", no_step


def t_holds_and_stops_bind():
    """holds_and_stops_bind: owner hold, ./pipe stop, game lock and account leave line each block with their reason."""
    snap = _snapshot()

    # 1. Owner hold
    r_hold = R.route_start(
        {"item": "RIMMANDRAKE_MOD_HOLD_1", "kind": "mod_stage", "mod": "SolarVault"},
        snapshot=snap, binds=True,
        holds=lambda m: {"mod": m, "who": "owner", "why": "owner hold on SolarVault"} if m == "SolarVault" else None,
        stops=lambda _s: None,
    )
    assert r_hold["provider"] is None and r_hold.get("held") is True, r_hold
    assert "owner hold" in r_hold["why"].lower() and "SolarVault" in r_hold["why"], r_hold

    # 2. ./pipe stop
    r_stop = R.route_start(
        {"item": "RIMMANDRAKE_MOD_STOP_1", "kind": "fast_add", "mod": "Pyrelands"},
        snapshot=snap, binds=True,
        holds=lambda _m: None,
        stops=lambda _s: "pipe off mod:Pyrelands (maintenance)",
    )
    assert r_stop["provider"] is None and r_stop.get("stopped") is True, r_stop
    assert "pipe off" in r_stop["why"], r_stop

    # 3. Account at its leave line (Claude and Gemini and Codex closed)
    snap_closed = _snapshot(claude_arch=False, claude_steve=False, gemini_arch=False, codex_open=False)
    r_acct = R.route_start(
        {"item": "RIMMANDRAKE_ACCT_LINE_1", "kind": "hand_launch", "model": "opus", "keep_model": True},
        snapshot=snap_closed, binds=True, holds=lambda _m: None, stops=lambda _s: None,
    )
    assert r_acct["provider"] is None, r_acct
    assert "line" in r_acct["why"].lower() or "slot" in r_acct["why"].lower(), r_acct

    # 4. Stays-green: unheld, unstopped, account open -> gets a route.
    r_green = R.route_start(
        {"item": "RIMMANDRAKE_OPEN_1", "kind": "fast_add", "mod": "Pyrelands"},
        snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None,
    )
    assert r_green["provider"] is not None, r_green


def t_ordered_fix_passes_a_pipe_off_never_his_hold():
    """holds_and_stops_bind, the ordered fix: a fresh read that carries an ordered fix (a WHY string from the Conductor
    window, or the order dict a launched run's gate resolved) is not refused as held by a `pipe off <Mod>` row; the stop
    check decides it with the order. His owner hold and an unreadable store still refuse it, and so does a pipe off when
    no order is given (item RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD)."""
    import control as C
    snap = _snapshot(codex_open=True)
    off = lambda m: {"mod": m, "said": "paused", "control": True, "act": "ct_1", "at_pacific": "now"}
    stops = lambda spec: None if C.valid_order(spec.get("ordered_fix")) else "pipe off mod:Pyrelands (maintenance)"
    base = {"item": "X", "kind": "fresh_reader", "provider_order": "codex", "needs": "offline", "mod": "Pyrelands",
            "mods": ["Pyrelands"], "read_only": True, "fresh_reader": True, "blind_judge": True}
    for order in ("the owner ordered it", {"why": "the owner ordered it", "by": "conductor"}):
        r = R.route_start(dict(base, ordered_fix=order), snapshot=snap, binds=True, holds=off, stops=stops)
        assert not r.get("held") and not r.get("stopped") and r["provider"], (order, r)
    r = R.route_start(dict(base), snapshot=snap, binds=True, holds=off, stops=stops)
    assert r["provider"] is None and (r.get("held") or r.get("stopped")), r
    for blank in ("", "  ", {"by": "conductor"}):
        r = R.route_start(dict(base, ordered_fix=blank), snapshot=snap, binds=True, holds=off, stops=stops)
        assert r["provider"] is None, (blank, r)
    owner = lambda m: {"mod": m, "date": "2026-12-01", "said": "hold it"}
    r = R.route_start(dict(base, ordered_fix="why"), snapshot=snap, binds=True, holds=owner, stops=stops)
    assert r["provider"] is None and r.get("held") and "hold it" in r["why"], r
    unread = lambda m: {"mod": m, "said": "db locked", "control": True, "unreadable": True}
    r = R.route_start(dict(base, ordered_fix="why"), snapshot=snap, binds=True, holds=unread, stops=stops)
    assert r["provider"] is None and r.get("held"), r


def t_fast_add_forwards_the_worker_route_once():
    """A SteveDesktop worker must receive the picked route and skip the launcher's routing pass."""
    from selftest_fast_add import fake_root, opened

    decisions = []
    launches = []

    def router(req):
        decisions.append(req)
        return {"bound": True, "provider": "Claude", "model": "sonnet", "effort": "xhigh",
                "machine": STEVE, "account": "lukas", "game": "Steve1"}

    fx = {"router_binds": lambda: True, "router_route": router, "on_stevedesktop": False}

    def runner(argv, cwd=None):
        if Path(argv[1]).name != "detached_helper.py":
            return 0, ""
        launches.append(argv)
        model = argv[argv.index("--model") + 1]
        effort = argv[argv.index("--effort") + 1]
        host = argv[argv.index("--host") + 1]
        env = DH.env_of(SimpleNamespace(env=[argv[i + 1] for i, arg in enumerate(argv) if arg == "--env"]))
        assert (model, effort, host) == ("sonnet", "xhigh", STEVE), argv
        assert env.get("RM_PICKED_ACCOUNT") == "lukas", env
        assert env.get("RM_GAME_INSTANCE") == "Steve1", env
        args = SimpleNamespace(item=argv[argv.index("--item") + 1], model=model, effort=effort, host=host)
        assert DH.route_hand_launch(args, env, model_stated=True, router_fx=fx) is None, env
        return 0, "DETACHED rm-fast-add-routed-worker"

    result, refusal, _, output = opened(fake_root("step-three-route"), runner=runner, router_fx=fx)
    assert refusal is None and result["unit"] == "rm-fast-add-routed-worker", (refusal, output)
    assert len(launches) == 1, launches
    assert len(decisions) == 1 and decisions[0]["kind"] == "fast_add", decisions


def t_fresh_reader_routes_its_prepared_codex_reader():
    # The acceptance case drives the real router and fresh-reader entry point with paused Claude hosts.
    from selftest_accept_step_three import fresh_reader_routes_its_prepared_codex_reader
    fresh_reader_routes_its_prepared_codex_reader()


def t_despite_load_passes_the_load_line_only():
    """despite_load_passes_the_load_line: the Conductor's --despite-load passes a measured machine load line in the
    router as --despite-off passes a control off; never a disk floor, never an unreadable load, never a program's launch.
    2026-12-12: fifteen hand launches with --despite-load were refused 'pinned machine Archmagi is closed: ... at or
    over the machine's line' before hand_load_hold read the flag (RIMMANDRAKE_FIX_DISPATCHER_CLONES_RUN_OLD_CODE_FILES_REWRITTEN)."""
    def over(**kw):
        snap = _snapshot(arch_load_open=False)
        snap["machines"][ARCH].update(load=30.0, load_line=24.0,
                                      load_why="load 30 is at or over the machine's line of 24", **kw)
        return snap

    def route(snap, despite=None):
        req = {"item": "RIMMANDRAKE_HAND_DESPITE_LOAD", "kind": "hand_launch", "model": "opus", "keep_model": True,
               "pins": {"machine": ARCH}}
        if despite:
            req["despite_load"] = despite
        return R.route_start(req, snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None)

    held = route(over())
    assert held["provider"] is None and "pinned machine" in held["why"], held
    passed = route(over(), despite="the Conductor's troubleshooter")
    assert passed["provider"] == "Claude" and passed["machine"] == ARCH, passed
    assert "despite-load" in passed["why"], passed
    disk = route(over(disk_open=False, disk_why="disk floor"), despite="x")
    assert disk["provider"] is None and "disk floor" in disk["why"], disk
    blind = _snapshot(arch_load_open=None)
    blind["machines"][ARCH].update(load=None, load_line=24.0)
    unread = route(blind, despite="x")
    assert unread["provider"] is None, unread

    class_limited = _snapshot()
    class_limited["waiting_policy"] = dict(enabled=True, c_share=0.75, d_share=0.5, e_share=0.25, freeze_wait_s=60)  # budget: fixture
    class_limited["machines"][ARCH].update(load=20.0, load_line=24.0)
    # Use the real planner without admitting a wait into the waiting-start store.
    with patch.object(R.WS, "admit", side_effect=R.WS.plan):
        class_wait = route(class_limited, despite="the Conductor's troubleshooter")
    assert class_wait["provider"] is None and "class C start line" in class_wait["why"], class_wait

    seen = []

    def capture(req):
        seen.append(req)
        return {"provider": None, "why": "stand-in"}
    for by_program, want in ((None, "the Conductor's troubleshooter"), ("list_dispatch", None)):
        args = SimpleNamespace(item="RIMMANDRAKE_HAND_DESPITE_LOAD", model="opus", effort=None, host="archmagi",
                               resume=None, despite_off=None, ordered_fix=None, by_program=by_program,
                               despite_load="the Conductor's troubleshooter")
        DH.route_hand_launch(args, {}, model_stated=True,
                             router_fx={"router_binds": lambda: True, "router_route": capture})
        assert seen[-1].get("despite_load") == want, (by_program, seen[-1])


def main():
    tests = [
        t_mod_version_run_asks_the_router_once,
        t_resume_keeps_the_route,
        t_judge_route_is_blind_to_the_maker,
        t_a_beside_look_uses_the_builders_slot,
        t_a_judge_look_moves_off_a_loaded_machine,
        t_stated_model_of_a_hand_launch_is_kept,
        t_pin_is_never_moved,
        t_mod_run_climb_is_effort_only,
        t_holds_and_stops_bind,
        t_ordered_fix_passes_a_pipe_off_never_his_hold,
        t_fast_add_forwards_the_worker_route_once,
        t_fresh_reader_routes_its_prepared_codex_reader,
        t_despite_load_passes_the_load_line_only,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print("PASS %s" % fn.__name__)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("\n%d/%d passed" % (len(tests) - failed, len(tests)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
