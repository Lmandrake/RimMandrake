#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_ROUTE_MOD_RUNS_JUDGES_HAND_LAUNCHES_STEP_THREE
(design/specs/2026-12-07-one-decider/tickets.md).

Scenarios:
- one_version_one_route: a mod version run passes three report cards and one resume. The router was asked once.
- judge_is_never_the_maker: the route of the judge has another session than the builder.
- hand_launch_keeps_its_model: a launch with --model opus runs Opus; the journal has its line.
- pinned_game_is_kept: a start pinned to ArchSmall is never moved to ArchBig.
- held_mod_starts_nothing: a mod with an owner hold gets no route and shows the hold.
- mod_run_climb_stops_at_effort: a failed check on a mod version run raises the effort and starts no fresh run.
- setting_off_is_today: with the setting off, each of these starts picks as today.
- remote_leg_carries_the_decision: a launch the router sends to SteveDesktop carries its decision there.
- an_unread_gate_says_could_not_look: an unread gate is never worded "at its line".
- build_provider_codex_sends_stage3_to_codex: build_provider = codex wins over a stored Claude version route.

Runs the real work_router, maturation_dispatch, judge_beside, fresh_reader, fast_add and detached_helper code
against fake clocks, fake snapshots, fake launchers and throwaway state folders. Writes no live state.
"""
import atexit
import datetime as DT
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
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
# The cases name Archmagi's games (ArchBig = 'a', ArchSmall = 'b'). game_names reads a bare game as THIS machine's, so on
# SteveDesktop ArchSmall read 'archmagi.b' and pinned_game_is_kept failed there; pin the host the cases are about.
os.environ["RM_HOST"] = "archmagi"
_TMP = tempfile.mkdtemp(prefix="selftest_accept_step_three_")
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
import run_host as RH  # noqa: E402
import work_router as R  # noqa: E402

NOW = 1796715600.0
ARCH = R.ARCH
STEVE = R.STEVE


def _snapshot(*, claude_arch=True, claude_steve=True, gemini_arch=True, codex_open=True,
              arch_account="steven", steve_account="lukas"):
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
                load_open=True,
                gemini_account=GL.POOL if gemini_arch else None,
                gemini_why=None if gemini_arch else "Archmagi Gemini slots are full",
            ),
            STEVE: dict(
                live_account=steve_account,
                free_slots=4 if claude_steve else 0,
                gate=claude_steve,
                gate_why=None if claude_steve else f"NO: {steve_account} is at its line",
                load_open=True,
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


def _mod_cfg(mod="Pyrelands", **extra):
    cfg = {
        "advancing": [mod],
        "max_live": 4,
        "cap_tokens": 1_000_000,
        "blind_cap_tokens": 500_000,
        "ingame_cap_tokens": 500_000,
        "blind_enabled": True,
        "ingame_enabled": True,
        "settle_s": 0,
        "seat": "BENCH",
        "model": "opus",
        "ingame_model": "opus",
        "game_instances": ["a", "b"],
        "stage_ceiling_tokens": {"offline_build": 5_000_000, "blind_challenge": 5_000_000, "in_game": 5_000_000},
    }
    cfg.update(extra)
    return cfg


def one_version_one_route():
    """A mod version run passes three report cards and one resume. The router was asked once."""
    router_calls = []
    snap = _snapshot(gemini_arch=False, codex_open=False)

    def ask_router(req):
        router_calls.append(dict(req))
        return R.route_start(req, snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None)

    fx = {"router_binds": lambda: True, "router_route": ask_router}
    cfg = _mod_cfg("Pyrelands")
    st = {"mods": {}}

    # Report card 1: offline_build starts -> asks the router ONCE.
    facts1 = {
        "Pyrelands": {
            "mod": "Pyrelands", "version": "0.1.0", "stage": "offline_build", "owed": "build",
            "refused_bars": ["B1"], "bar_fp": {"B1": "fp1"},
            "live_units": [], "stage_tokens": 0,
        }
    }
    rows1, launches1 = MD.decide(cfg, st, facts1, NOW, account=(True, "ok"), fx=fx)
    assert launches1 == ["Pyrelands"], rows1
    assert len(router_calls) == 1, f"expected 1 router call on card 1 start, got {len(router_calls)}"
    first_route = dict(st["mods"]["Pyrelands"]["version_route"])
    assert first_route["provider"] == "Claude" and first_route["model"] == "opus"

    # Simulate card 1 launched and completed, then a resume on card 1 (killed/context-full): router STILL called once.
    facts_resume = {
        "Pyrelands": {
            "mod": "Pyrelands", "version": "0.1.0", "stage": "offline_build", "owed": "build",
            "refused_bars": ["B1"], "bar_fp": {"B1": "fp1"},
            "live_units": [], "stage_tokens": 100_000,
        }
    }
    rows_r, launches_r = MD.decide(cfg, st, facts_resume, NOW + 300, account=(True, "ok"), fx=fx)
    assert launches_r == ["Pyrelands"], rows_r
    assert len(router_calls) == 1, f"resume must NOT ask router again; got {len(router_calls)}"
    assert rows_r[0]["router_route"]["model"] == first_route["model"]
    assert rows_r[0]["router_route"]["machine"] == first_route["machine"]

    # Report card 2: offline_build passes -> blind_challenge card passes beside builder run (no new router call).
    st["mods"]["Pyrelands"].setdefault("launches", []).append(
        {"unit": "rm-pyrelands-card1", "stage": "offline_build", "cards": True, "version": "0.1.0"}
    )
    facts2 = {
        "Pyrelands": {
            "mod": "Pyrelands", "version": "0.1.0", "stage": "blind_challenge", "owed": "cycle",
            "cycle": 1, "visit_first": 1, "exit": {"state": "open"}, "certificate": {"ok": True},
            "live_units": ["rm-pyrelands-card1"], "stage_tokens": 0,
        }
    }
    rows2, launches2 = MD.decide(cfg, st, facts2, NOW + 600, account=(True, "ok"), fx=fx)
    assert launches2 == ["Pyrelands"] and rows2[0].get("beside") == ["rm-pyrelands-card1"], rows2
    assert len(router_calls) == 1, f"blind challenge asked the router again: {router_calls}"
    assert st["mods"]["Pyrelands"]["version_route"] == first_route, rows2

    # Report card 3: in_game acceptance of the same version 0.1.0 -> reuses the same route (router still called once).
    facts3 = {
        "Pyrelands": {
            "mod": "Pyrelands", "version": "0.1.0", "stage": "in_game", "owed": "run",
            "visit": 1, "exit": {"state": "open"}, "live_units": [], "ingame_live": [],
            "ingame_runs": [], "stage_tokens": 100_000, "certificate": {"ok": True},
        }
    }
    rows3, launches3 = MD.decide(cfg, st, facts3, NOW + 900, account=(True, "ok"),
                                 bridge=lambda _purpose, game="a": (True, "bridge free"), fx=fx)
    assert launches3 == ["Pyrelands"], rows3
    assert len(router_calls) == 1, f"3 report cards + 1 resume must ask router ONCE, got {len(router_calls)}"
    assert rows3[0]["router_route"]["provider"] == first_route["provider"]
    assert rows3[0]["router_route"]["model"] == first_route["model"]
    assert rows3[0]["router_route"]["machine"] == first_route["machine"]


def judge_is_never_the_maker():
    """The route of the judge (and fresh reader) has another session than the builder."""
    snap = _snapshot()
    builder_session = "aaaa1111-bbbb-2222-cccc-3333dddd4444"

    # Judge beside route excludes builder_session and never returns it.
    jroute = JB.route_judge_look(
        "Pyrelands", "blind_round", maker_session=builder_session,
        binds=True, snapshot=snap, holds=lambda _m: None, stops=lambda _s: None,
    )
    assert jroute["provider"] is not None, jroute
    assert jroute.get("session") != builder_session
    assert jroute.get("blind") is True
    assert builder_session in jroute.get("excluded_sessions", ())

    # Attempting to route a judge with pins.session == builder_session is refused.
    refused_route = R.route_start(
        {"item": "JUDGE_PYRELANDS", "kind": "judge", "mod": "Pyrelands", "blind_judge": True,
         "maker_session": builder_session, "pins": {"session": builder_session}},
        snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None,
    )
    assert refused_route["provider"] is None, refused_route
    assert "maker" in refused_route["why"].lower() or "blind" in refused_route["why"].lower(), refused_route

    # Fresh reader route also excludes builder_session.
    froute = FR.route_fresh_read(
        Path(REPO), "1234567890abcdef", ["src/RimMandrake/rimflow/work_router.py"],
        maker_sessions=[builder_session],
        router_fx={"router_binds": lambda: True, "router_snapshot": snap,
                   "holds": lambda _m: None, "stops": lambda _s: None, "skip_git_makers": True},
    )
    assert froute["provider"] is not None, froute
    assert froute.get("session") != builder_session
    assert builder_session in froute.get("excluded_sessions", ())


def fresh_reader_routes_its_prepared_codex_reader():
    """The real router keeps the prepared reader on Codex while every Claude start is paused."""
    snap = _snapshot(gemini_arch=False, codex_open=True)
    pause = R.claude_pause_of({"claude_pause": {"on": True, "reason": "Claude starts are stopped"}})
    for name in (ARCH, STEVE):
        snap["machines"][name]["claude_pause"] = pause
    fx = {"router_binds": True, "router_snapshot": snap, "skip_git_makers": True,
          "holds": lambda mod: None, "stops": lambda req: None}
    route = FR.route_fresh_read(Path(REPO), "1234567890abcdef", ["src/RimMandrake/rimflow/work_router.py"],
                                router_fx=fx)
    assert route["provider"] == "Codex" and route["model"] == FR.beside.READER_MODEL, route
    # The pause remains effective for a Claude request on those same machines.
    claude = R.route_start({"item": "PAUSED_CLAUDE", "needs": "offline", "model": "opus", "keep_model": True},
                           snapshot=snap, binds=True, holds=lambda mod: None, stops=lambda req: None)
    assert claude["provider"] is None and "Claude start pause" in claude["why"], claude
    # The fresh read obeys Codex's own account line instead of falling back to another provider.
    snap["accounts"]["codex"]["left"] = 10.0
    try:
        FR.route_fresh_read(Path(REPO), "1234567890abcdef", ["src/RimMandrake/rimflow/work_router.py"], router_fx=fx)
    except FR.beside.CouldNotLook as exc:
        assert "Codex" in str(exc) and "Claude start pause" not in str(exc), str(exc)
    else:
        raise AssertionError("a closed Codex account admitted a fresh read")
    snap["accounts"]["codex"]["left"] = 80.0
    # An owner hold or a pipe stop still refuses the fresh read even when Codex is open.
    mod_path = ["src/RimMandrake/Pyrelands/Source/Test.cs"]
    fx_hold = dict(fx, holds=lambda mod: {"mod": mod, "who": "owner", "why": "owner hold on Pyrelands"}
                   if mod == "Pyrelands" else None)
    try:
        FR.route_fresh_read(Path(REPO), "1234567890abcdef", mod_path, router_fx=fx_hold)
    except FR.beside.CouldNotLook as exc:
        assert "owner hold" in str(exc).lower() and "Pyrelands" in str(exc), str(exc)
    else:
        raise AssertionError("an owner hold admitted a fresh read")
    fx_stop = dict(fx, stops=lambda _req: "pipe off mod:Pyrelands (maintenance)")
    try:
        FR.route_fresh_read(Path(REPO), "1234567890abcdef", mod_path, router_fx=fx_stop)
    except FR.beside.CouldNotLook as exc:
        assert "pipe off" in str(exc), str(exc)
    else:
        raise AssertionError("a pipe stop admitted a fresh read")
    # A route that disagrees with the actual reader cannot silently start the Codex implementation.
    for provider, model in (("Gemini", "gemini-4-neon-high"), ("Codex", "gpt-6.1-sol")):
        wrong = dict(fx, router_route=lambda req, p=provider, m=model: {"provider": p, "model": m})
        try:
            FR.route_fresh_read(Path(REPO), "1234567890abcdef", ["src/RimMandrake/rimflow/work_router.py"],
                                router_fx=wrong)
        except FR.beside.CouldNotLook as exc:
            assert "prepared Codex reader" in str(exc), str(exc)
        else:
            raise AssertionError("the prepared Codex reader accepted a mismatched route")


def hand_launch_keeps_its_model():
    """A launch with --model opus runs Opus; the router adds machine+account and the journal has its line."""
    # Force a remote pick with the local Claude account closed and other providers open.
    snap = _snapshot(claude_arch=False)
    jpath = os.path.join(_TMP, "accept_hand_journal.jsonl")
    item = "RIMMANDRAKE_TEST_HAND_OPUS"
    unit = "rm-bench-accept-opus-1"
    launched = []

    def fake_ssh(argv, **_kw):
        words = shlex.split(argv[-1])
        launched.append(words[words.index(RH.LAUNCHER) + 1:])
        return subprocess.CompletedProcess(argv, 0, f"DETACHED {unit}\n", "")

    def read_host_facts(host, requested_item, picked):
        assert (host, requested_item, picked) == (STEVE, item, "lukas")
        return dict(reachable=True, claude="2", account="lukas", picked_account=picked,
                    push=True, launcher=True, clone="~/rm/runs/clones/TEST_HAND_OPUS.det", free_gb=9)

    router_fx = {"router_binds": lambda: True, "router_snapshot": snap, "on_stevedesktop": False,
                 "holds": lambda _m: None, "stops": lambda _s: None}
    launch_on_host = DH.launch_on_host
    with patch.dict(os.environ, {"RM_ROUTE_JOURNAL": jpath}), \
         patch.object(DH, "launch_on_host",
                      side_effect=lambda args, brief, env, **kw: launch_on_host(
                          args, brief, env, runner=fake_ssh, reader=read_host_facts, **kw)), \
         patch.object(DH, "launch", side_effect=AssertionError("expected a SteveDesktop launch")), \
         patch.object(DH, "pool_root", return_value=_TMP), \
         patch.object(DH, "state_dir", return_value=_TMP), \
         patch.object(DH, "item_held", return_value=None), \
         patch.object(DH, "order_hold", return_value=(None, None)), \
         patch.object(DH, "hand_park_hold", return_value=(None, {}, {})), \
         patch.object(DH, "hand_off_pass", return_value=(None, {})), \
         patch.object(DH, "hand_order_pass", return_value=(None, {})), \
         patch.object(DH, "hand_game_mods", return_value=(None, {})), \
         patch.object(DH, "hand_load_hold", return_value=(None, None, {})), \
         patch.object(DH, "HAND_ROUTER_FX", router_fx):
        rc = DH.main(["launch", "--seat", "BENCH", "--item", item, "--brief", "Run the Opus hand launch test.",
                      "--model", "opus", "--budget-usd", "5"])
    assert rc == 0 and len(launched) == 1, (rc, launched)
    assert launched[0][launched[0].index("--model") + 1] == "opus", launched
    assert "RM_PICKED_ACCOUNT=lukas" in launched[0], launched

    # A successful SSH receipt must cause the real launcher to write exactly one start.
    entries = RJ.read_entries(jpath)
    assert len(entries) == 1, entries
    assert (entries[0]["job"], entries[0]["unit"], entries[0]["model"],
            entries[0]["account"], entries[0]["machine"]) == (item, unit, "opus", "lukas", STEVE), entries


def pinned_game_is_kept():
    """A start pinned to ArchSmall is never moved to ArchBig."""
    snap = _snapshot()
    cfg = _mod_cfg("Pyrelands", pin_game="ArchSmall")
    st = {"mods": {}}

    # When ArchSmall is free, it gets ArchSmall (game 'b' / ArchSmall), never ArchBig.
    fx_open = {
        "router_binds": lambda: True,
        "router_snapshot": snap,
        "holds": lambda _m: None,
        "stops": lambda _s: None,
        "game_lock": lambda g: None,
    }
    facts = {
        "Pyrelands": {
            "mod": "Pyrelands", "version": "0.1.0", "stage": "in_game", "owed": "run",
            "visit": 1, "exit": {"state": "open"}, "live_units": [], "ingame_live": [],
            "ingame_runs": [], "stage_tokens": 0, "certificate": {"ok": True},
        }
    }
    rows_ok, launches_ok = MD.decide(cfg, st, facts, NOW, account=(True, "ok"),
                                     bridge=lambda _purpose, game="a": (True, "free"), fx=fx_open)
    assert launches_ok == ["Pyrelands"], rows_ok
    assert rows_ok[0]["game"] == "b", f"expected ArchSmall ('b'), got {rows_ok[0]}"

    # When ArchSmall is busy/locked while ArchBig IS free: must WAIT, NEVER move to ArchBig!
    st2 = {"mods": {}}
    fx_busy = {
        "router_binds": lambda: True,
        "router_snapshot": snap,
        "holds": lambda _m: None,
        "stops": lambda _s: None,
        "game_lock": lambda g: "ArchSmall held by another driver" if g == "ArchSmall" else None,
    }
    rows_wait, launches_wait = MD.decide(
        cfg, st2, facts, NOW, account=(True, "ok"),
        bridge=lambda _purpose, game="a": (True, "ArchBig free") if game == "a" else (False, "ArchSmall busy"),
        fx=fx_busy,
    )
    assert launches_wait == [], f"pinned ArchSmall must not launch on ArchBig: {rows_wait}"
    assert "ArchSmall" in (rows_wait[0].get("why") or ""), rows_wait[0]
    assert rows_wait[0].get("game") != "a", rows_wait[0]


def held_mod_starts_nothing():
    """A mod with an owner hold gets no route and shows the hold (mod stage, judge, fast add)."""
    snap = _snapshot()
    hold_fn = lambda m: {"mod": m, "who": "owner", "why": "owner hold on Pyrelands"} if m == "Pyrelands" else None

    # 1. Direct router call
    r = R.route_start(
        {"item": "RIMMANDRAKE_HELD_MOD_1", "kind": "mod_stage", "mod": "Pyrelands"},
        snapshot=snap, binds=True, holds=hold_fn, stops=lambda _s: None,
    )
    assert r["provider"] is None and r.get("held") is True, r
    assert "owner hold" in r["why"].lower() and "Pyrelands" in r["why"], r

    # 2. maturation_dispatch.decide with router.binds ON
    cfg = _mod_cfg("Pyrelands")
    st = {"mods": {}}
    facts = {
        "Pyrelands": {
            "mod": "Pyrelands", "version": "0.1.0", "stage": "offline_build", "owed": "build",
            "refused_bars": ["B1"], "bar_fp": {"B1": "fp1"},
            "live_units": [], "stage_tokens": 0,
        }
    }
    rows, launches = MD.decide(
        cfg, st, facts, NOW, account=(True, "ok"),
        fx={"router_binds": lambda: True, "router_snapshot": snap, "holds": hold_fn, "stops": lambda _s: None},
    )
    assert launches == [], f"held mod must start nothing: {rows}"
    assert rows[0]["decision"] == "held" and "owner hold" in rows[0]["why"].lower(), rows[0]

    # 3. fast_add.route_fast_add refuses a held mod
    fa_refused = False
    try:
        FA.route_fast_add("RIMMANDRAKE_FA_HELD_1", "Pyrelands",
                          router_fx={"router_binds": lambda: True, "router_snapshot": snap,
                                     "holds": hold_fn, "stops": lambda _s: None})
    except FA.Refused as exc:
        fa_refused = "owner hold" in str(exc).lower()
    assert fa_refused, "fast_add must refuse a held mod"

    # 4. judge_beside.route_judge_look refuses a held mod
    jb_refused = False
    try:
        JB.route_judge_look("Pyrelands", "blind_round", binds=True, snapshot=snap,
                            holds=hold_fn, stops=lambda _s: None)
    except JB.Refused as exc:
        jb_refused = "owner hold" in str(exc).lower()
    assert jb_refused, "judge_beside must refuse a held mod"


def mod_run_climb_stops_at_effort():
    """A failed check on a mod version run raises the effort and starts no fresh run."""
    cfg = _mod_cfg("Pyrelands")
    snap = _snapshot(gemini_arch=False, codex_open=False)
    st = {
        "mods": {
            "Pyrelands": {
                "version_route": {
                    "version": "0.1.0", "provider": "Claude", "machine": ARCH,
                    "account": "steven", "model": "opus", "effort": "high", "climb_step": 0,
                },
                "launches": [{"unit": "rm-pyrelands-b1", "stage": "offline_build", "refused": 1, "version": "0.1.0"}],
                "watch": {"unit": "rm-pyrelands-b1", "refused": 1, "ids": ["B1"], "at": NOW - 600,
                          "fp": {"B1": "fp1"}, "ours": True},
            }
        }
    }
    facts = {
        "Pyrelands": {
            "mod": "Pyrelands", "version": "0.1.0", "stage": "offline_build", "owed": "build",
            "refused_bars": ["B1"], "bar_fp": {"B1": "fp1"},
            "live_units": [], "stage_tokens": 100_000, "last_end": NOW - 300,
        }
    }
    router_calls = []
    fx = {
        "router_binds": lambda: True,
        "router_route": lambda req: (router_calls.append(req) or R.route_start(req, snapshot=snap, binds=True)),
        "holds": lambda _m: None,
        "stops": lambda _s: None,
    }
    rows1, launches1 = MD.decide(cfg, st, facts, NOW, account=(True, "ok"), fx=fx)
    s = st["mods"]["Pyrelands"]
    # First failed check raises effort high -> xhigh on the SAME run (same model/provider, no router re-ask).
    assert s["version_route"]["effort"] == "xhigh", s["version_route"]
    assert s["version_route"]["provider"] == "Claude" and s["version_route"]["model"] == "opus"
    assert len(router_calls) == 0, "effort climb must stay on the same version route without re-asking router"
    assert launches1 == ["Pyrelands"], rows1
    assert rows1[0]["router_route"]["effort"] == "xhigh", rows1[0]

    # Now simulate that xhigh run also ends without resolving B1 -> stops at Conductor, NO fresh run on another provider/model!
    s["launches"].append({"unit": "rm-pyrelands-b2", "stage": "offline_build", "refused": 1, "version": "0.1.0"})
    s["watch"] = {"unit": "rm-pyrelands-b2", "refused": 1, "ids": ["B1"], "at": NOW + 10,
                  "fp": {"B1": "fp1"}, "ours": True}
    rows2, launches2 = MD.decide(cfg, st, facts, NOW + 600, account=(True, "ok"), fx=fx)
    assert launches2 == [], f"past top effort must NOT start a fresh run on another provider/model: {rows2}"
    assert rows2[0]["decision"] == "stopped", rows2[0]
    assert "Conductor" in (rows2[0].get("why") or "") or "Conductor" in (rows2[0].get("need") or ""), rows2[0]


def setting_off_is_today():
    """With router.binds off, each of these starts picks as today and asks the router nothing."""
    router_calls = []

    def boom_router(req):
        router_calls.append(req)
        raise AssertionError("router must not be called when router.binds is off")

    fx_off = {"router_binds": lambda: False, "router_route": boom_router}

    # 1. Mod stage run picks build_provider setting (e.g. gemini) as today without calling router.
    cfg = _mod_cfg("Pyrelands", build_provider="claude")
    st = {"mods": {}}
    facts = {
        "Pyrelands": {
            "mod": "Pyrelands", "version": "0.1.0", "stage": "offline_build", "owed": "build",
            "refused_bars": ["B1"], "bar_fp": {"B1": "fp1"},
            "live_units": [], "stage_tokens": 0,
        }
    }
    rows, launches = MD.decide(cfg, st, facts, NOW, account=(True, "ok"), fx=fx_off)
    assert launches == ["Pyrelands"], rows
    assert "version_route" not in st["mods"]["Pyrelands"]

    # 2. Judge beside picks as today without calling router.
    jr = JB.route_judge_look("Pyrelands", "blind_round", model="opus", binds=False, router_fn=boom_router)
    assert jr["bound"] is False and jr["model"] == "opus"

    # 3. Fresh reader picks Codex READER_MODEL as today without calling router.
    fr = FR.route_fresh_read(Path(REPO), "1234567890abcdef", ["src/RimMandrake/rimflow/work_router.py"],
                             router_fx={"router_binds": lambda: False, "router_route": boom_router,
                                        "skip_git_makers": True})
    assert fr["bound"] is False and fr["provider"] == "Codex"

    # 4. Fast add picks Claude opus as today without calling router.
    fa = FA.route_fast_add("RIMMANDRAKE_FA_OFF_1", "Pyrelands", model="opus", router_fx=fx_off)
    assert fa["bound"] is False and fa["model"] == "opus"

    # 5. Hand launch skips router when setting is off.
    args = type("Args", (), {
        "item": "RIMMANDRAKE_HAND_OFF_1", "model": "sonnet", "effort": None,
        "host": None, "resume": None, "despite_off": None, "ordered_fix": None, "by_program": None,
    })()
    dh = DH.route_hand_launch(args, {}, model_stated=False, router_fx=fx_off)
    assert dh is None

    assert router_calls == [], f"router was called while router.binds is off: {router_calls}"


def remote_leg_carries_the_decision():
    """A hand launch that the router sends to SteveDesktop carries its decision there (seen 6:46 and 6:52 AM PST
    2026-12-08: the remote leg asked the router again, on a machine that cannot read the machine facts, and every Claude
    start placed on SteveDesktop was refused). The remote command must pass RM_ROUTER_DECIDED to the host's launcher."""
    snap = _snapshot(claude_steve=True)
    seen = []

    def fake_ssh(argv, **_kw):
        words = shlex.split(argv[-1])
        launch_args = words[words.index(RH.LAUNCHER) + 1:]
        env = DH.env_of(SimpleNamespace(env=[
            launch_args[i + 1] for i, arg in enumerate(launch_args) if arg == "--env"
        ]))
        seen.append(env)
        return subprocess.CompletedProcess(argv, 0, "DETACHED rm-bench-accept-remote-leg-1\n", "")

    def read_host_facts(host, _item, picked):
        assert host == STEVE, host
        return dict(reachable=True, claude="2", account="lukas", picked_account=picked,
                    push=True, launcher=True, clone="~/rm/runs/clones/REMOTE_LEG.det", free_gb=9)

    router_fx = {"router_binds": lambda: True, "router_snapshot": snap,
                 "holds": lambda _m: None, "stops": lambda _s: None, "on_stevedesktop": False}
    launch_on_host = DH.launch_on_host
    with patch.object(DH, "launch_on_host",
                      side_effect=lambda args, brief, env, **kw: launch_on_host(
                          args, brief, env, runner=fake_ssh, reader=read_host_facts, **kw)), \
         patch.object(DH, "pool_root", return_value=_TMP), \
         patch.object(DH, "state_dir", return_value=_TMP), \
         patch.object(DH, "item_held", return_value=None), \
         patch.object(DH, "caller_faults", return_value=(0, "", "", None)), \
         patch.object(DH, "order_hold", return_value=(None, None)), \
         patch.object(DH, "hand_park_hold", return_value=(None, {}, {})), \
         patch.object(DH, "hand_off_pass", return_value=(None, {})), \
         patch.object(DH, "hand_order_pass", return_value=(None, {})), \
         patch.object(DH, "hand_game_mods", return_value=(None, {})), \
         patch.object(DH, "hand_load_hold", return_value=(None, None, {})), \
         patch.object(DH, "HAND_ROUTER_FX", router_fx):
        rc = DH.main(["launch", "--seat", "BENCH", "--item", "RIMMANDRAKE_TEST_REMOTE_LEG", "--brief", "b",
                      "--model", "opus", "--budget-usd", "5", "--host", STEVE])
    assert rc == 0 and len(seen) == 1, (rc, seen)
    assert seen[0].get("RM_ROUTER_DECIDED") == "1", f"the remote leg lost the router's decision: {seen[0]}"
    # the host's own launcher, given that env, asks the router nothing
    args = type("Args", (), {"item": "RIMMANDRAKE_TEST_REMOTE_LEG", "model": "opus", "effort": None, "host": None,
                             "resume": None, "despite_off": None, "ordered_fix": None})()
    assert DH.route_hand_launch(args, seen[0], model_stated=True, router_fx=router_fx) is None
    # a launch typed on SteveDesktop itself (a run there starting a worker) never asks a router that cannot read
    # SteveDesktop's own account notice: it keeps its stated pick (red before: ok False, COULD NOT LOOK)
    args.host = None
    assert DH.route_hand_launch(args, {}, model_stated=True, router_fx=dict(router_fx, on_stevedesktop=True)) is None
    refused = DH.route_hand_launch(args, {}, model_stated=True, router_fx=dict(router_fx, on_stevedesktop=False))
    assert refused is not None and refused["ok"] is True, refused
    # the fresh reader and the other callers read the same switch: off on SteveDesktop, a plain reason
    on, why = R.router_binds_on({"on_stevedesktop": True})
    assert on is False and "Guardian" in why, (on, why)
    fr = FR.route_fresh_read(Path(REPO), "1234567890abcdef", ["src/RimMandrake/rimflow/work_router.py"],
                             router_fx={"skip_git_makers": True, "on_stevedesktop": True})
    assert fr["bound"] is False and fr["provider"] == "Codex", fr


def build_provider_codex_sends_stage3_to_codex():
    """With mod_pipeline.build_provider = codex and router.binds on, a Stage 3 build goes to Codex as a whole job, even
    when the version's stored route is Claude (LeaningScrub, 2026-12-11: the tick launched a Claude builder and
    maturation.py refused it, `REFUSED: mod_pipeline.build_provider is codex`). The version's Claude route stays for
    its in-game visit. Pyrelands stands in: it is on the store's advancing list."""
    router_calls = []
    snap = _snapshot(gemini_arch=False)

    def ask_router(req):
        router_calls.append(dict(req))
        return R.route_start(req, snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None)

    fx = {"router_binds": lambda: True, "router_route": ask_router}
    facts = {
        "Pyrelands": {
            "mod": "Pyrelands", "version": "0.1.0", "stage": "offline_build", "owed": "build",
            "refused_bars": ["B1", "B2"], "bar_fp": {"B1": "fp1", "B2": "fp2"},
            "live_units": [], "stage_tokens": 0,
        }
    }
    claude_route = {"version": "0.1.0", "provider": "Claude", "machine": ARCH, "account": "steven",
                    "model": "opus", "effort": "high", "game": None, "why": "earlier", "at": NOW - 600,
                    "climb_step": 0}
    for stored in (dict(claude_route), None):
        router_calls.clear()
        st = {"mods": {"Pyrelands": {"version_route": stored} if stored else {}}}
        cfg = _mod_cfg("Pyrelands", build_provider="codex")
        rows, launches = MD.decide(cfg, st, facts, NOW, account=(True, "ok"), fx=fx)
        row = rows[0]
        assert launches == ["Pyrelands"], rows
        assert row.get("whole_job") is True and row.get("provider") == "codex", row
        assert row["build_provider"] == "codex", row
        assert router_calls and router_calls[-1].get("provider_order") == "codex", router_calls
        assert st["mods"]["Pyrelands"].get("version_route") == stored, st["mods"]["Pyrelands"]


def an_unread_gate_says_could_not_look():
    """A gate that was not read is never worded as `at its line` (the router printed `Archmagi: account steven gate
    closed (at its line)` for a plan it could not read)."""
    unread = dict(live_account="steven", gate=None, gate_why=None, load_open=True, slots_stale=False, free_slots=2)
    why = R._claude_wait_reason(ARCH, unread, {"left": 29.0, "line": 5.0}, {}, None)
    assert "could not look" in why.lower() and "at its line" not in why, why
    refused = dict(unread, gate=False, gate_why=None)
    why2 = R._claude_wait_reason(ARCH, refused, {"left": 29.0, "line": 5.0}, {}, None)
    assert "at its line" not in why2, why2


def main():
    scenarios = [
        remote_leg_carries_the_decision,
        an_unread_gate_says_could_not_look,
        one_version_one_route,
        judge_is_never_the_maker,
        fresh_reader_routes_its_prepared_codex_reader,
        hand_launch_keeps_its_model,
        pinned_game_is_kept,
        held_mod_starts_nothing,
        mod_run_climb_stops_at_effort,
        setting_off_is_today,
        build_provider_codex_sends_stage3_to_codex,
    ]
    failed = 0
    for fn in scenarios:
        try:
            fn()
            print("PASS %s" % fn.__name__)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("\n%d/%d scenarios passed" % (len(scenarios) - failed, len(scenarios)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
