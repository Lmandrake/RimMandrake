#!/usr/bin/env python3
"""selftest_mod_in_game_provider.py: Maturation in-game visit provider (`mod_pipeline.in_game_provider`) and unified
launch-kind provider routing (`router.launch_providers`) promises.

Page: design/specs/2026-12-12-mod-in-game-provider/boundary.md
Item: RIMMANDRAKE_ROUTE_IN_GAME_VISIT_TO_ANY_PROVIDER
"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ["RM_UNDER_SELFTEST"] = "1"

import account_plan as AP  # noqa: E402
import codex_lane as CL  # noqa: E402
import control as C  # noqa: E402
import control_settings as S  # noqa: E402
import gemini_lane as GL  # noqa: E402
import list_dispatch as LD  # noqa: E402
import maturation as M  # noqa: E402
import maturation_dispatch as MD  # noqa: E402
import maturation_now as MN  # noqa: E402
import mod_live_count as MLC  # noqa: E402
import modledger  # noqa: E402
import run_end_wake as REW  # noqa: E402
import selftest_maturation as SM  # noqa: E402
import selftest_maturation_dispatch as SMD  # noqa: E402
import whole_jobs as WJ  # noqa: E402

CLOCK = SMD.CLOCK
FAILS = []


def ok(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


def make_env():
    """Isolated temp tree, control.db, dispatch state dir, and conductor log."""
    root = tempfile.mkdtemp(prefix="mod_in_game_provider_")
    keys = ("RM_CONTROL_DB", "RM_MATURATION_DISPATCH_DIR", "RM_CONDUCTOR_LOG", "MATURATION_CLOCK",
            "MATURATION_BRIEF_DIR", "RM_DISPATCHER_STATE", "RM_CONTROL_MODS", "RM_LIST_DISPATCH_DIR",
            "RM_HANDOFF_JOURNAL")
    saved = {k: os.environ.get(k) for k in keys}
    saved.update(SM.isolate(root))

    for mod in ("FlowWorks", "Pyrelands", "ExplosiveKnockback"):
        for rel in SMD.COPY:
            data = SMD.fixture(mod, rel)
            if data is not None:
                dst = os.path.join(root, "design", "concepts", mod, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as f:
                    f.write(data)
    SM.stub_built()
    SM.certify_fixture(root, ("FlowWorks", "Pyrelands", "ExplosiveKnockback"))

    db = os.path.join(root, "control.db")
    sd = os.path.join(root, "dispatch_state")
    ldir = os.path.join(root, "list_dispatch_state")
    dstate = os.path.join(root, "dstate")
    clog = os.path.join(root, "conductor.log")
    bdir = os.path.join(root, "briefs")
    for p in (sd, ldir, dstate, bdir):
        os.makedirs(p, exist_ok=True)

    os.environ.update(
        RM_CONTROL_DB=db,
        RM_MATURATION_DISPATCH_DIR=sd,
        RM_LIST_DISPATCH_DIR=ldir,
        RM_CONDUCTOR_LOG=clog,
        MATURATION_CLOCK=str(CLOCK),
        MATURATION_BRIEF_DIR=bdir,
        RM_DISPATCHER_STATE=dstate,
        RM_CONTROL_MODS="FlowWorks,Pyrelands,ExplosiveKnockback",
        RM_HANDOFF_JOURNAL=os.path.join(root, "handoffs.jsonl"),
    )
    C.init(db, seed_settings=True, seed_owner_holds=False)
    return root, db, sd, clog, saved


def cleanup_env(root, saved):
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    shutil.rmtree(root, ignore_errors=True)


def ingame_facts_owed(mod="FlowWorks", visit=1):
    return {
        "stage": "in_game",
        "version": "0.1.0",
        "visit": visit,
        "owed": "run",
        "exit": {"state": "not run", "why": [], "record": "version/in_game/visit_%d" % visit},
        "refused_ids": [],
        "refused": 0,
        "to_run": ["T_CHECK_A", "T_CHECK_B", "T_CHECK_C", "T_CHECK_D"],
        "visit_decided": [],
        "lane_scripts": [],
        "full_list": [],
        "ingame_live": [],
        "ingame_games": {},
        "share_live": [],
        "ingame_runs": [],
    }


def agy_pools_fixture(week_left=98.0, session_left=97.0, stale=False, now=CLOCK):
    return {
        GL.POOL: {
            "source": "MEASURED",
            "week_pct_left": 95.0,
            "week_resets_at": AP.iso(now + 86400 * 3),
            "session_pct_left": 90.0,
            "session_resets_at": AP.iso(now + 3600 * 4),
            "stale": False,
        },
        GL.CLAUDE_POOL: {
            "source": "MEASURED",
            "week_pct_left": week_left,
            "week_resets_at": AP.iso(now + 86400 * 3),
            "session_pct_left": session_left,
            "session_resets_at": AP.iso(now + 3600 * 4),
            "stale": stale,
        },
    }


def make_harness(root, sd, clog, *, mods=("Pyrelands", "ExplosiveKnockback", "FlowWorks"), max_live=2):
    base = dict(MD.load_cfg(), advancing=list(mods), max_live=max_live, ingame_enabled=True,
                ingame_share=True, blind_enabled=True, stage_ceiling_tokens=SMD.FIXTURE_CEILING,
                game_instances=["a", "b"], **SMD.FIXTURE_NUMBERS)
    for k in ("build_provider", "steward_provider", "blind_provider", "in_game_provider", "launch_providers"):
        base.pop(k, None)

    world = {
        "live": {},
        "last_end": {},
        "stage_runs": {},
        "account": (True, "test account KEEP"),
        "drain": None,
        "whole_lane": {},
        "whole_fleet": [],
        "whole_unread": None,
        "room": {
            ("Archmagi", "gemini"): {"load": 2.0, "cores": 14, "why": None},
            ("SteveDesktop", "gemini"): {"load": 1.0, "cores": 8, "why": None},
            ("Archmagi", "codex"): {"load": 2.0, "cores": 14, "why": None},
            ("SteveDesktop", "codex"): {"load": 1.0, "cores": 8, "why": None},
        },
        "bridge_free": {"a": True, "b": True},
        "agy_pools": agy_pools_fixture(),
        "machine_load": {"load1": 2.0, "load5": 2.0, "cores": 14},
        "claude_launches": [],
        "brief_launches": [],
        "whole_sends": [],
        "filed": [],
        "send_mode": "sent",  # "sent" | "queued" | "refused"
        "send_why": "Archmagi has room",
        "override_facts": {},
        "pilot_mods": set(),
        "records": {},
        "router_binds": False,
        "router_route": None,
        "listed_models": GL.KNOWN_MODELS,
    }

    def facts():
        out = {}
        for mod in base["advancing"]:
            f = M.build_facts(root, mod)
            if mod in world["override_facts"]:
                f.update(world["override_facts"][mod])
            f["live_units"] = list(world["live"].get(mod, []))
            f["last_end"] = world["last_end"].get(mod)
            f["stage_runs"] = dict(world["stage_runs"].get(mod, {}))
            f["run_tokens"] = {}
            out[mod] = f
        return out

    def bridge(purpose, seat="BENCH", game="a"):
        g = str(game or "a").lower()
        if world["bridge_free"].get(g, False):
            return True, "%s is FREE" % g
        return False, "%s is held" % g

    def do_file(item, title, why, needs="offline", spec=None, provider=None):
        world["filed"].append({"item": item, "title": title, "why": why, "needs": needs, "provider": provider})
        return True, "filed %s" % item

    def do_launch(mod, cap, item, **kw):
        n = len(world["claude_launches"]) + 1
        unit = "rm-detached-bench-ingame-%d" % n
        world["claude_launches"].append({"mod": mod, "cap": cap, "item": item, "kw": kw, "unit": unit})
        return 0, "DETACHED " + unit, unit

    def do_launch_brief(item, brief, model, cap, seat="BENCH", **kw):
        n = len(world["brief_launches"]) + 1
        unit = "rm-detached-bench-brief-%d" % n
        world["brief_launches"].append({"item": item, "brief": brief, "model": model, "cap": cap, "kw": kw, "unit": unit})
        return 0, "DETACHED " + unit, unit

    def do_whole_send(item, provider, brief="", host=None, sandbox=None, model=None,
                      build_mod=None, sealed_steward=None, game=None, wake_on_end=False):
        n = len(world["whole_sends"]) + 1
        world["whole_sends"].append({
            "item": item, "provider": provider, "brief": brief, "host": host, "model": model,
            "build_mod": build_mod, "sealed_steward": sealed_steward, "game": game, "wake_on_end": wake_on_end,
        })
        mode = world["send_mode"]
        if mode == "refused":
            return {"item": item, "decision": "refused", "why": world["send_why"]}
        req = {"provider": provider, "brief": brief, "model": model, "build_mod": build_mod,
               **({"game": game} if game else {}), **({"wake_on_end": True} if wake_on_end else {})}
        if mode == "queued":
            world["whole_lane"][item] = {
                "state": "queued", "direct": True, "whole": True, "request": req,
                "why": world["send_why"], "at": CLOCK, "queued_at": CLOCK,
            }
            return {"item": item, "decision": "queued",
                    "why": "queued, starts when a permitted machine has room. " + world["send_why"],
                    "host": None, "attempt": None, "unit": None}
        unit = "rm-%s-job-%032x" % (provider, n)
        attempt = "%s-%032x" % (item, n)
        world["whole_lane"][item] = {
            "state": "sent", "direct": True, "whole": True, "unit": unit, "attempt": attempt,
            "host": host or "Archmagi", "request": req,
            "why": "Archmagi has room", "at": CLOCK,
        }
        return {"item": item, "decision": "queued",
                "why": "queued, starts when the selected machine confirms pickup. Archmagi has room",
                "host": host or "Archmagi", "attempt": attempt, "unit": unit}

    def whole_state():
        return {"items": dict(world["whole_lane"]), "fleet": list(world["whole_fleet"]), "unread": world["whole_unread"]}

    def whole_room(host, provider):
        val = world["room"].get((host, provider), {"load": 2.0, "cores": 14, "why": None})
        return val() if callable(val) else dict(val)

    def run_tick(apply=True, now=CLOCK, cfg_extra=None, fx_extra=None, autonomy=False):
        cfg = dict(base, **(cfg_extra or {}))
        fx = {
            "facts": facts,
            "account": lambda: world["account"],
            "drain": lambda t: world["drain"],
            "bridge": bridge,
            "releases": lambda: {},
            "pause": lambda t: {},
            "pins": lambda: {},
            "file": do_file,
            "publish": lambda item: (True, "published %s" % item),
            "known": lambda: set(),
            "launch": do_launch,
            "launch_brief": do_launch_brief,
            "whole_send": do_whole_send,
            "whole_state": whole_state,
            "whole_room": whole_room,
            "agy_pools": lambda t: world["agy_pools"],
            "agy_models": lambda: world["listed_models"],
            "machine_load": lambda: world["machine_load"],
            "host_switch": lambda h: None,
            "conductor_log": clog,
            "autonomy": autonomy,
            "pilot": lambda r, m: m in world["pilot_mods"],
            "record": lambda u: world["records"].get(u, {}),
            "brief": lambda r, m, *a, **kw: M.brief_text(r, m)[0],
            "router_binds": world["router_binds"],
        }
        if world["router_route"] is not None:
            fx["router_route"] = world["router_route"]
        if fx_extra:
            fx.update(fx_extra)
        rd = MD.tick(root, cfg, apply, fx=fx, now=now)
        return rd, rd["mods"]

    return base, world, run_tick


# ---------------------------------------------------------------------------
# Promise 1 (Acceptance test): in-game-provider-gemini-launches-whole-job-at-full-claude-slots
# ---------------------------------------------------------------------------
def t_in_game_provider_gemini_launches_whole_job_at_full_claude_slots():
    root, db, sd, clog, saved = make_env()
    try:
        # 1a. Control store declaration exists, ships unset (null) -> default "claude"
        decl = S.DECLARATIONS["mod_pipeline.in_game_provider"]
        ok(decl.step == "mod-in-game-provider" and decl.value_type.nullable
           and set(decl.value_type.choices) == {"claude", "gemini", "codex"},
           "mod_pipeline.in_game_provider declared as nullable enum (claude, gemini, codex)")
        initial = S.setting("mod_pipeline.in_game_provider", p=db)
        ok(initial is None, "mod_pipeline.in_game_provider ships unset (null), got %r" % (initial,))

        _, world, run_tick = make_harness(root, sd, clog, max_live=2)
        # 2 of 2 live Claude runs occupy both Claude slots; FlowWorks owes in-game visit 1 on free ArchBig
        world["live"] = {
            "Pyrelands": ["rm-detached-bench-pyre-1"],
            "ExplosiveKnockback": ["rm-detached-bench-ek-1"],
            "FlowWorks": [],
        }
        world["override_facts"]["FlowWorks"] = ingame_facts_owed("FlowWorks", visit=1)

        # Case A (unset = claude): at 2 of 2 live Claude runs, FlowWorks MUST still read slots_full
        _, mods_unset = run_tick(apply=True, now=CLOCK)
        fw_unset = mods_unset["FlowWorks"]
        ok(fw_unset["decision"] == "slots_full" and not world["whole_sends"] and not world["claude_launches"],
           "in_game_provider unset at 2/2 live Claude runs reads slots_full (got %r, whole=%d, claude=%d)"
           % (fw_unset["decision"], len(world["whole_sends"]), len(world["claude_launches"])))

        # Case B (mod_pipeline.in_game_provider = "gemini"): launches a whole job on Archmagi with a runnable claude-
        # model from 'agy models' on a free game at 2 of 2 live Claude runs, taking ZERO Claude slots
        S.set_values({"mod_pipeline.in_game_provider": "gemini"}, "acceptance test", p=db)
        # Even while Claude account is held AND draining, gemini whole job launches outside Claude slots
        world["account"] = (False, "Claude account held for test")
        world["drain"] = "Claude account draining for switch"

        # Dry-run forecast first
        _, mods_dry = run_tick(apply=False, now=CLOCK + 10)
        fw_dry = mods_dry["FlowWorks"]
        ok(fw_dry["decision"] == "would_launch"
           and "whole job" in str((fw_dry.get("launch") or {}).get("kind") or "")
           and GL.is_claude_model((fw_dry.get("launch") or {}).get("model"))
           and fw_dry.get("in_game_provider") == "gemini",
           "dry-run forecast plans would_launch whole_job with claude- model (got %r)" % (fw_dry,))

        # Applied launch
        rd_gem, mods_gem = run_tick(apply=True, now=CLOCK + 20)
        fw_gem = mods_gem["FlowWorks"]
        ok(fw_gem["decision"] == "launched"
           and "whole job" in str((fw_gem.get("launch") or {}).get("kind") or "")
           and any(x.get("mod") == "FlowWorks" and x.get("provider") == "gemini" for x in rd_gem.get("launched") or [])
           and not world["claude_launches"] and len(world["whole_sends"]) == 1,
           "in_game_provider=gemini launches whole job at 2/2 live Claude runs with zero Claude launches "
           "(got dec=%r whole=%d claude=%d)" % (fw_gem["decision"], len(world["whole_sends"]), len(world["claude_launches"])))

        sent = world["whole_sends"][0]
        ok(sent["provider"] == "gemini" and sent["host"] == WJ.ARCH
           and GL.is_claude_model(sent["model"]) and sent["model"] in GL.KNOWN_CLAUDE_MODELS
           and sent["build_mod"] == "FlowWorks" and sent["game"] == "a" and sent["wake_on_end"] is True,
           "whole send pins Archmagi, runnable agy claude- model, game='a', wake_on_end=True (got %r)" % (sent,))
        ok(world["filed"] and world["filed"][-1]["needs"] == "game-up"
           and world["filed"][-1]["provider"] == "gemini",
           "filed item carries needs='game-up' and provider='gemini' (got %r)" % (world["filed"][-1] if world["filed"] else None,))
    finally:
        cleanup_env(root, saved)


# ---------------------------------------------------------------------------
# Promise 2: agy-five-hour-pool-short-waits-never-fails
# ---------------------------------------------------------------------------
def t_agy_five_hour_pool_short_waits_never_fails():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.in_game_provider": "gemini"}, "test 5h pool", p=db)
        _, world, run_tick = make_harness(root, sd, clog, max_live=2)
        world["live"] = {
            "Pyrelands": ["rm-detached-bench-pyre-1"],
            "ExplosiveKnockback": ["rm-detached-bench-ek-1"],
            "FlowWorks": [],
        }
        world["override_facts"]["FlowWorks"] = ingame_facts_owed("FlowWorks", visit=1)

        # Short 5h pool (30% < 50% default floor): MUST wait (pool_wait), never fail, zero sends, zero Claude fallback
        world["agy_pools"] = agy_pools_fixture(week_left=98.0, session_left=30.0)
        _, mods_short = run_tick(apply=True, now=CLOCK)
        fw_short = mods_short["FlowWorks"]
        ok(fw_short["decision"] == "pool_wait" and bool(fw_short.get("waits_on"))
           and not fw_short.get("need") and not world["whole_sends"] and not world["claude_launches"],
           "short agy 5h pool (30%%) reads pool_wait with waits_on, no failure, no fallback (got %r)" % (fw_short,))

        # Stale / missing agy pool reading: also waits, never fails
        world["agy_pools"] = agy_pools_fixture(week_left=98.0, session_left=97.0, stale=True)
        _, mods_stale = run_tick(apply=True, now=CLOCK + 60)
        ok(mods_stale["FlowWorks"]["decision"] == "pool_wait" and not world["whole_sends"] and not world["claude_launches"],
           "stale agy claude+gpt pool reading waits without failing (got %r)" % (mods_stale["FlowWorks"]["decision"],))

        # Pool recovers above floor (90% >= 50%): launches on next tick without spending prior tries
        world["agy_pools"] = agy_pools_fixture(week_left=98.0, session_left=90.0)
        _, mods_ok = run_tick(apply=True, now=CLOCK + 120)
        ok(mods_ok["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 1,
           "once 5h pool recovers to 90%%, visit launches cleanly on next tick (got %r)" % (mods_ok["FlowWorks"]["decision"],))

        # Also check codex_lane.dispatch_queued holds a queued bridge job while 5h pool is short
        cst = {"items": {}}
        iid = "RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_ACCEPTANCE_VISIT_ONE"
        CL.queue_routed(cst, iid, "gemini", "claude-opus-5-5-medium", WJ.ARCH, CLOCK,
                        brief="test", build_mod="FlowWorks", game="a", wake_on_end=True)
        facts_q = {"items": {iid: {"id": iid, "state": "proposed", "needs": "game-up", "provider": "gemini"}}, "runs": {}}
        dispatched = []
        CL.dispatch_queued(
            {"machine_load_per_core": 1.0}, cst, iid, facts_q, CLOCK,
            fx={
                "whole_records": lambda: ([], {}),
                "whole_room": lambda h, p: {"load": 1.0, "cores": 14, "why": None},
                "agy_pools": lambda t: agy_pools_fixture(week_left=98.0, session_left=20.0),
                "control_db": db,
                "routed_files": lambda *a: None,
                "codex_launch": lambda *a, **kw: dispatched.append(a),
            },
        )
        ok(cst["items"][iid]["state"] == "queued" and not dispatched
           and ("5-hour" in cst["items"][iid]["why"] or "short" in cst["items"][iid]["why"]),
           "codex_lane.dispatch_queued keeps bridge job queued when agy 5h pool is short (got %r)" % (cst["items"][iid],))
    finally:
        cleanup_env(root, saved)


# ---------------------------------------------------------------------------
# Promise 3: in-game-whole-job-claims-game-lock-and-reads-end-and-wake
# ---------------------------------------------------------------------------
def t_in_game_whole_job_claims_game_lock_and_reads_end_and_wake():
    root, db, sd, clog, saved = make_env()
    try:
        # 3a. whole_jobs.run claims game_lock before running, passes aimed env, and releases in finally
        claim_calls = []
        release_calls = []
        seen_env = {}

        def fake_claim(game, purpose, seat="BENCH", **kw):
            claim_calls.append((game, purpose, seat))
            return 0, {"game": game, "generation": 42, "line": "%s claimed" % game}

        def fake_release(game, **kw):
            release_calls.append(game)
            return 0, "%s released" % game

        def fake_aim_env(game, env=None):
            out = dict(env or {})
            out["RM_GAME_INSTANCE"] = game
            return out

        def fake_gemini_run(job_dir):
            seen_env["RM_GAME_INSTANCE"] = os.environ.get("RM_GAME_INSTANCE")
            seen_env["RM_HOST_GUARD_GEN"] = os.environ.get("RM_HOST_GUARD_GEN")
            seen_env["RM_HOST_GUARD_GAME"] = os.environ.get("RM_HOST_GUARD_GAME")
            Path(job_dir, "DONE.md").write_text("RESULT: TEST\n", encoding="utf-8")
            Path(job_dir, "done.json").write_text(json.dumps({"ok": True}), encoding="utf-8")
            return {"ok": True, "state": "done: the job wrote DONE.md", "model": "claude-opus-5-5-medium",
                    "account": GL.CLAUDE_POOL}

        iid = "RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_ACCEPTANCE_VISIT_ONE"
        packet = {
            "item": iid, "provider": "gemini", "model": "claude-opus-5-5-medium",
            "attempt": iid + "-" + ("a" * 32), "host": WJ.ARCH, "title": "Visit 1",
            "effect": None, "brief": "Drive FlowWorks visit 1", "build_mod": "FlowWorks",
            "game": "a", "wake_on_end": True,
        }
        job_root_tmp = Path(root) / "jobs"
        job_root_tmp.mkdir()
        fake_facts = {"items": {iid: {"id": iid, "state": "proposed", "needs": "game-up", "provider": "gemini"}}, "runs": {}}
        import game_lock as GLOCK
        import run_gemini_job as RGJ
        with patch.object(WJ, "local_host", return_value=WJ.ARCH), \
             patch.object(WJ, "job_root", return_value=job_root_tmp), \
             patch.object(WJ, "local_room", return_value={"load": 1.0, "cores": 14, "why": None}), \
             patch.object(CL, "mod_facts", return_value=fake_facts), \
             patch.object(LD, "load_cfg", return_value={"machine_load_per_core": 1.0}), \
             patch.object(GLOCK, "claim", side_effect=fake_claim), \
             patch.object(GLOCK, "release", side_effect=fake_release), \
             patch.object(GLOCK, "aim_env", side_effect=fake_aim_env), \
             patch.object(RGJ, "run", side_effect=fake_gemini_run):
            res = WJ.run(packet)
        ok(res["state"] == "whole_returned" and len(claim_calls) == 1 and claim_calls[0][0] == "a"
           and release_calls == ["a"] and seen_env.get("RM_GAME_INSTANCE") == "a"
           and seen_env.get("RM_HOST_GUARD_GEN") == "42",
           "whole_jobs.run claims game_lock, sets aimed env + generation, and releases in finally (res=%r, env=%r)"
           % (res, seen_env))

        # 3a-err. whole_jobs.run releases game_lock in finally even when the provider raises an exception
        err_releases = []
        packet_err = dict(packet, attempt=iid + "-" + ("e" * 32))
        res_err = None
        raised = False
        with patch.object(WJ, "local_host", return_value=WJ.ARCH), \
             patch.object(WJ, "job_root", return_value=job_root_tmp), \
             patch.object(WJ, "local_room", return_value={"load": 1.0, "cores": 14, "why": None}), \
             patch.object(CL, "mod_facts", return_value=fake_facts), \
             patch.object(LD, "load_cfg", return_value={"machine_load_per_core": 1.0}), \
             patch.object(GLOCK, "claim", side_effect=fake_claim), \
             patch.object(GLOCK, "release", side_effect=lambda g, **kw: err_releases.append(g) or (0, "released")), \
             patch.object(GLOCK, "aim_env", side_effect=fake_aim_env), \
             patch.object(RGJ, "run", side_effect=RuntimeError("bridge crashed mid-visit")):
            try:
                res_err = WJ.run(packet_err)
            except RuntimeError:
                raised = True
        ok((raised or (isinstance(res_err, dict) and res_err.get("state") == "void"
                       and res_err.get("outcome") == "error"))
           and err_releases == ["a"],
           "whole_jobs.run releases game_lock in finally even on error (raised=%s res=%r releases=%r)"
           % (raised, res_err, err_releases))

        # 3b. Contested game_lock at pickup re-queues cleanly without failing
        def contested_claim(game, purpose, seat="BENCH", **kw):
            return GLOCK.EX_HELD, {"game": game, "line": "held by another driver"}

        packet2 = dict(packet, attempt=iid + "-" + ("b" * 32))
        with patch.object(WJ, "local_host", return_value=WJ.ARCH), \
             patch.object(WJ, "job_root", return_value=job_root_tmp), \
             patch.object(WJ, "local_room", return_value={"load": 1.0, "cores": 14, "why": None}), \
             patch.object(CL, "mod_facts", return_value=fake_facts), \
             patch.object(LD, "load_cfg", return_value={"machine_load_per_core": 1.0}), \
             patch.object(GLOCK, "claim", side_effect=contested_claim):
            res2 = WJ.run(packet2)
        ok(res2["state"] == "queued" and "lock" in res2["reason"].lower(),
           "contested game_lock at whole_jobs.run pickup re-queues cleanly (got %r)" % (res2,))

        # 3c. whole_jobs.record_end posts run-end wake for wake_on_end / game whole job
        wakes = []
        job_dir = job_root_tmp / ("a" * 32)
        rec = {
            "unit": "rm-gemini-job-" + ("a" * 32), "host": WJ.ARCH, "job": str(job_dir),
            "request": {"provider": "gemini", "model": "claude-opus-5-5-medium",
                        "build_mod": "FlowWorks", "game": "a", "wake_on_end": True},
        }
        with patch.object(REW, "post", side_effect=lambda *a, **kw: wakes.append((a, kw)) or "wake.json"):
            WJ.record_end(iid, rec, {"state": "whole_returned", "outcome": "done", "result_path": str(job_dir / "done.json")},
                          {"ended_at": CLOCK + 600}, CLOCK + 600, path=Path(clog))
        ok(len(wakes) == 1 and wakes[0][0][0] == rec["unit"] and wakes[0][1].get("item") == iid,
           "whole_jobs.record_end posts run_end_wake for in-game whole job (wakes=%r)" % (wakes,))

        # 3d. Tick lifecycle: queued -> live (occupies game, 0 Claude slots) -> ended (exit_met / exit_not_met with UNRUN / never_started retry / clean no-record stopped)
        S.set_values({"mod_pipeline.in_game_provider": "gemini"}, "test lifecycle", p=db)
        _, world, run_tick = make_harness(root, sd, clog, max_live=2)
        world["live"] = {
            "Pyrelands": ["rm-detached-bench-pyre-1"],
            "ExplosiveKnockback": ["rm-detached-bench-ek-1"],
            "FlowWorks": [],
        }
        world["override_facts"]["FlowWorks"] = ingame_facts_owed("FlowWorks", visit=1)
        world["send_mode"] = "queued"
        world["send_why"] = "Archmagi load over line"
        _, mods_q = run_tick(apply=True, now=CLOCK)
        ok(mods_q["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 1,
           "queued in-game send records launched on send tick")
        item_id = world["whole_sends"][0]["item"]

        # Next tick while still queued -> whole_job_queued, zero Claude fallback
        _, mods_q2 = run_tick(apply=True, now=CLOCK + 30)
        ok(mods_q2["FlowWorks"]["decision"] == "whole_job_queued" and not world["claude_launches"],
           "queued in-game whole job reads whole_job_queued (got %r)" % (mods_q2["FlowWorks"]["decision"],))

        # Picked up and live -> reads live, populates ingame_live & ingame_games, counts 0 against Claude max_live
        live_unit = "rm-gemini-job-" + ("c" * 32)
        world["whole_lane"][item_id].update(state="sent", unit=live_unit, host=WJ.ARCH)
        rd_live, mods_live = run_tick(apply=True, now=CLOCK + 60)
        ok(mods_live["FlowWorks"]["decision"] == "live" and live_unit in (mods_live["FlowWorks"].get("why") or ""),
           "picked-up in-game whole job reads live (got %r)" % (mods_live["FlowWorks"],))
        # Verify another mod cannot take game 'a' while FlowWorks's whole job drives it
        world["override_facts"]["ExplosiveKnockback"] = ingame_facts_owed("ExplosiveKnockback", visit=1)
        world["live"]["ExplosiveKnockback"] = []
        world["bridge_free"] = {"a": True, "b": False}  # only 'a' looks free on bridge, but FlowWorks drives 'a'
        _, mods_drv = run_tick(apply=True, now=CLOCK + 90)
        ok(mods_drv["ExplosiveKnockback"]["decision"] in ("driver_busy", "bridge_held")
           and len(world["whole_sends"]) == 1,
           "live in-game whole job on game 'a' blocks a second driver on game 'a' (got %r)" % (mods_drv["ExplosiveKnockback"],))

        # Handed back never_started -> retries same item without spending visit's automatic run
        world["override_facts"].pop("ExplosiveKnockback", None)
        world["live"]["ExplosiveKnockback"] = ["rm-detached-bench-ek-1"]
        world["bridge_free"] = {"a": True, "b": True}
        world["whole_lane"][item_id].update(state="whole_returned", outcome="void", never_started=True, ended=CLOCK + 120)
        world["send_mode"] = "sent"
        _, mods_retry = run_tick(apply=True, now=CLOCK + 400)
        ok(mods_retry["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 2
           and world["whole_sends"][1]["item"] == item_id,
           "never_started hand-back retries same item on in_game_provider (got %r)" % (mods_retry["FlowWorks"],))

        # Ends with UNRUN / exit_not_met rows -> tick reads exit_not_met
        world["whole_lane"][item_id].update(state="whole_returned", outcome="done", never_started=False, ended=CLOCK + 500)
        world["override_facts"]["FlowWorks"] = dict(
            ingame_facts_owed("FlowWorks", visit=1),
            owed="exit not met",
            exit={"state": "not met", "why": ["T_CHECK_A: UNRUN", "T_CHECK_B: FAIL"], "record": "version/in_game/visit_1"},
        )
        _, mods_not_met = run_tick(apply=True, now=CLOCK + 800)
        ok(mods_not_met["FlowWorks"]["decision"] == "exit_not_met" and "UNRUN" in mods_not_met["FlowWorks"]["why"],
           "ended visit with UNRUN/FAIL rows reads exit_not_met (got %r)" % (mods_not_met["FlowWorks"],))

        # Ends with exit_met -> tick reads exit_met
        world["override_facts"]["FlowWorks"] = dict(
            ingame_facts_owed("FlowWorks", visit=1),
            owed="exit met",
            exit={"state": "met", "why": ["all 4 checks PASS"], "record": "version/in_game/visit_1"},
        )
        _, mods_met = run_tick(apply=True, now=CLOCK + 850)
        ok(mods_met["FlowWorks"]["decision"] == "exit_met",
           "ended visit with all checks PASS reads exit_met (got %r)" % (mods_met["FlowWorks"],))

        # Ends with no exit block (visit_unfinished) -> tick reads visit_unfinished with zero Claude fallback
        world["override_facts"]["FlowWorks"] = dict(
            ingame_facts_owed("FlowWorks", visit=1),
            owed="no exit block",
            exit={"state": "no exit block", "why": ["SUMMARY.md has no exit block"], "record": "version/in_game/visit_1"},
        )
        _, mods_unfin = run_tick(apply=True, now=CLOCK + 900)
        ok(mods_unfin["FlowWorks"]["decision"] == "visit_unfinished" and not world["claude_launches"],
           "ended visit with no exit block reads visit_unfinished without Claude fallback (got %r)"
           % (mods_unfin["FlowWorks"],))

        # Ends cleanly with no visit record written -> tick reads stopped with zero Claude fallback or relaunch
        sends_before_stopped = len(world["whole_sends"])
        world["override_facts"]["FlowWorks"] = ingame_facts_owed("FlowWorks", visit=1)
        _, mods_stop = run_tick(apply=True, now=CLOCK + 950)
        ok(mods_stop["FlowWorks"]["decision"] == "stopped" and not world["claude_launches"]
           and len(world["whole_sends"]) == sends_before_stopped,
           "clean no-record whole-job end reads stopped without Claude fallback (got %r)"
           % (mods_stop["FlowWorks"],))
    finally:
        cleanup_env(root, saved)


# ---------------------------------------------------------------------------
# Promise 4: machine-load-holds-and-codex-refusal-hold-on-in-game-route
# ---------------------------------------------------------------------------
def t_machine_load_holds_and_codex_refusal_hold_on_in_game_route():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.in_game_provider": "gemini"}, "test holds", p=db)
        _, world, run_tick = make_harness(root, sd, clog, max_live=2)
        world["live"] = {
            "Pyrelands": ["rm-detached-bench-pyre-1"],
            "ExplosiveKnockback": ["rm-detached-bench-ek-1"],
            "FlowWorks": [],
        }
        world["override_facts"]["FlowWorks"] = ingame_facts_owed("FlowWorks", visit=1)

        # 4a. Archmagi machine load over line -> waits, never launches
        world["room"][("Archmagi", "gemini")] = {"load": 20.0, "cores": 14, "why": None}
        world["machine_load"] = {"load1": 20.0, "load5": 20.0, "cores": 14}
        _, mods_load = run_tick(apply=True, now=CLOCK)
        ok(mods_load["FlowWorks"]["decision"] == "load_wait" and mods_load["FlowWorks"].get("klass") == "wait"
           and not world["whole_sends"] and not world["claude_launches"],
           "Archmagi over load line waits with load_wait (got %r)" % (mods_load["FlowWorks"],))

        # Reset load; 4b. No free Archmagi game (both held) -> bridge_held
        world["room"][("Archmagi", "gemini")] = {"load": 2.0, "cores": 14, "why": None}
        world["machine_load"] = {"load1": 2.0, "load5": 2.0, "cores": 14}
        world["bridge_free"] = {"a": False, "b": False}
        _, mods_held = run_tick(apply=True, now=CLOCK + 30)
        ok(mods_held["FlowWorks"]["decision"] == "bridge_held" and not world["whole_sends"] and not world["claude_launches"],
           "no free Archmagi game reads bridge_held (got %r)" % (mods_held["FlowWorks"],))

        # 4c. Missing Gemini sign-in on Archmagi -> provider_unavailable, zero Claude fallback
        world["bridge_free"] = {"a": True, "b": True}
        world["room"][("Archmagi", "gemini")] = {"why": "Gemini CLI or sign-in marker is missing", "missing_provider": True}
        _, mods_nosign = run_tick(apply=True, now=CLOCK + 60)
        ok(mods_nosign["FlowWorks"]["decision"] == "provider_unavailable"
           and not world["whole_sends"] and not world["claude_launches"],
           "missing Archmagi Gemini sign-in reads provider_unavailable with zero Claude fallback (got %r)"
           % (mods_nosign["FlowWorks"],))

        # 4d. mod_pipeline.in_game_provider = "codex" -> provider_unavailable, zero Claude fallback
        world["room"][("Archmagi", "gemini")] = {"load": 2.0, "cores": 14, "why": None}
        S.set_values({"mod_pipeline.in_game_provider": "codex"}, "test codex refusal", p=db)
        _, mods_codex = run_tick(apply=True, now=CLOCK + 90)
        ok(mods_codex["FlowWorks"]["decision"] == "provider_unavailable"
           and not world["whole_sends"] and not world["claude_launches"],
           "in_game_provider=codex refuses bridge work with provider_unavailable and zero Claude fallback (got %r)"
           % (mods_codex["FlowWorks"],))

        # 4e. Unreadable whole-job state -> blind, zero launches
        S.set_values({"mod_pipeline.in_game_provider": "gemini"}, "test unread", p=db)
        world["whole_unread"] = "corrupt state.json"
        _, mods_unread = run_tick(apply=True, now=CLOCK + 120)
        ok(mods_unread["FlowWorks"]["decision"] == "blind" and not world["whole_sends"] and not world["claude_launches"],
           "unreadable whole-job state reads blind with zero launches (got %r)" % (mods_unread["FlowWorks"],))

        # 4f. Owner hold / pipe off mod -> held out, zero launches
        world["whole_unread"] = None
        C.switch("mod:FlowWorks", True, "test hold", p=db)
        _, mods_off = run_tick(apply=True, now=CLOCK + 150)
        ok("FlowWorks" not in mods_off or mods_off["FlowWorks"]["decision"] in ("held", "off", "owner_hold"),
           "pipe off FlowWorks holds in-game visit launch (got %r)" % (mods_off.get("FlowWorks"),))

        # 4g. Unreadable control.db -> read_in_game_provider returns COULD NOT LOOK
        bad_db = os.path.join(root, "corrupt.db")
        Path(bad_db).write_bytes(b"not sqlite")
        ans = MD.read_in_game_provider(p=bad_db)
        ok(not ans.ok and ans.kind == "could_not_look",
           "unreadable control.db returns COULD NOT LOOK from read_in_game_provider (got %r)" % (ans,))
    finally:
        cleanup_env(root, saved)


# ---------------------------------------------------------------------------
# Promise 5: visibility-and-mod-live-count-and-launch-mod-obey-in-game-provider
# ---------------------------------------------------------------------------
def t_visibility_and_mod_live_count_and_launch_mod_obey_in_game_provider():
    root, db, sd, clog, saved = make_env()
    try:
        # mod_live_count._mod_wants_claude_slot
        row_gem = {"stage": "in_game", "owed": "run", "decision": "would_launch", "in_game_provider": "gemini", "live": []}
        row_cld = {"stage": "in_game", "owed": "run", "decision": "would_launch", "in_game_provider": "claude", "live": []}
        ok(MLC._mod_wants_claude_slot(row_gem) is False and MLC._mod_wants_claude_slot(row_cld) is True,
           "mod_live_count._mod_wants_claude_slot excludes non-Claude in_game_provider")

        # maturation.launch_mod refuses fresh Claude in-game driver when mod_pipeline.in_game_provider == "gemini"
        S.set_values({"mod_pipeline.in_game_provider": "gemini"}, "test launch_mod gate", p=db)
        ig_root = os.path.join(root, "ingame_tree")
        SM.copy_ingame(ig_root)
        rc, text, unit = M.launch_mod(
            ig_root, "Pyrelands", 25.0, "RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_ONE",
            model="opus", bridge=lambda *a, **kw: (True, "FREE"),
            repaired={"state": "ok", "text": "ok"},
        )
        ok(rc == 2 and unit is None and "mod_pipeline.in_game_provider" in text,
           "maturation.launch_mod refuses fresh Claude in-game driver when in_game_provider=gemini (got rc=%s text=%r)"
           % (rc, text))

        # pilot_launch at in_game routes to in_game_provider
        sends = []
        def fake_send(item, provider, brief="", host=None, sandbox=None, model=None,
                      build_mod=None, sealed_steward=None, game=None, wake_on_end=False):
            sends.append({"item": item, "provider": provider, "host": host, "model": model, "game": game})
            return {"item": item, "decision": "queued", "why": "Archmagi has room",
                    "host": WJ.ARCH, "attempt": item + "-1", "unit": "rm-gemini-job-" + ("d" * 32)}

        cfg = dict(MD.load_cfg(), advancing=["Pyrelands"], game_instances=["a", "b"], **SMD.FIXTURE_NUMBERS)
        cfg.pop("in_game_provider", None)
        modledger.append(ig_root, "Pyrelands", "DISPATCH", "version.open", "version", version="0.1.0",
                         body={"version": "0.1.0"})
        with patch.object(modledger, "config", return_value=dict(modledger.config(), pilot_mods=["Pyrelands"])):
            prc, ptext = MD.pilot_launch(
                ig_root, cfg, "Pyrelands", "test pilot in-game",
                item="RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_ONE",
                fx={
                    "ready": lambda r, m: (True, "ok"),
                    "live_units": lambda r, m: [],
                    "bridge": lambda purpose, seat="BENCH", game="a": (True, "FREE"),
                    "whole_send": fake_send,
                    "whole_room": lambda h, p: {"load": 2.0, "cores": 14, "why": None},
                    "agy_pools": lambda t: agy_pools_fixture(),
                    "agy_models": lambda: GL.KNOWN_MODELS,
                },
                now=CLOCK,
            )
        ok(prc == 0 and len(sends) == 1 and sends[0]["provider"] == "gemini"
           and sends[0]["host"] == WJ.ARCH and GL.is_claude_model(sends[0]["model"])
           and sends[0]["game"] == "a",
           "pilot_launch at in_game sends Archmagi agy claude- whole job (rc=%s text=%r sends=%r)"
           % (prc, ptext, sends))

        # ./pipe why <Mod> and stale dispatch clone warning
        why_line = C.why("FlowWorks", p=db, now=CLOCK)
        ok("in-game provider: gemini" in why_line.lower(),
           "./pipe why <Mod> displays in-game provider: gemini (got %r)" % (why_line,))

        fake_disp = Path(root) / "fake_dispatch"
        (fake_disp / "src" / "RimMandrake" / "rimflow").mkdir(parents=True)
        (fake_disp / "src" / "RimMandrake" / "rimflow" / "maturation_dispatch.py").write_text(
            "# old code without in_game_provider\n", encoding="utf-8")
        with patch.object(C, "is_live", return_value=True), \
             patch.object(C, "DISPATCH_ROOT", str(fake_disp)):
            why_stale = C.why("FlowWorks", p=db, now=CLOCK)
        ok("NOT ACTIVE ON LIVE TICK" in why_stale and "mod_pipeline.in_game_provider" in why_stale,
           "./pipe why warns when live dispatch code predates mod_pipeline.in_game_provider (got %r)" % (why_stale,))

        # maturation_now displays configured in-game provider
        data = MN.gather(root, live=False)
        d_stub = dict(data, needs={"pipeline": ["Slots: 1 live of max_live 2 (1 Claude)"]})
        pline = MN.pipeline_line(d_stub)
        ok(data.get("in_game_provider") == "gemini"
           and any(m.get("in_game_provider") == "gemini" for m in data.get("mods") or [])
           and "in-game visit provider: gemini" in pline.lower(),
           "maturation_now gather and pipeline_line include in_game_provider=gemini (got %r / %r)"
           % (data.get("in_game_provider"), pline))
    finally:
        cleanup_env(root, saved)


# ---------------------------------------------------------------------------
# Promise 6: unified-launch-providers-table-routes-remaining-maturation-and-list-kinds
# ---------------------------------------------------------------------------
def t_unified_launch_providers_table_routes_remaining_maturation_and_list_kinds():
    root, db, sd, clog, saved = make_env()
    try:
        import launch_providers as LP

        # router.launch_providers declared and ships empty {}
        lp_init = S.setting("router.launch_providers", p=db)
        ok(lp_init == {}, "router.launch_providers ships empty dict {}, got %r" % (lp_init,))

        # 6a. maturation.bar_text_repair routes to gemini whole job at full Claude slots via router.launch_providers
        S.set_values({"router.launch_providers": {"maturation.bar_text_repair": "gemini"}}, "test bar_text_repair", p=db)
        base, world, run_tick = make_harness(root, sd, clog, max_live=2)
        world["live"] = {
            "Pyrelands": ["rm-detached-bench-pyre-1"],
            "ExplosiveKnockback": ["rm-detached-bench-ek-1"],
            "FlowWorks": [],
        }
        # Put a card-look end with flawed bar text on FlowWorks
        st_path = os.path.join(sd, "state.json")
        MD._write(st_path, {"mods": {"FlowWorks": {"blind_auto": [{
            "visit_id": "0.1.0#1", "cycle": 1, "unit": "rm-card-look-fw-1", "program_look": True, "at": CLOCK - 500,
        }]}}})
        world["override_facts"]["FlowWorks"] = {
            "stage": "blind_challenge", "version": "0.1.0", "cycle": 1, "visit_first": 1, "owed": "cycle",
            "exit": {"state": "not run", "why": [], "record": "version/blind_challenge/cycle_1"},
            "refused_ids": [], "refused": 0,
            "look_ends": [{
                "unit": "rm-card-look-fw-1",
                "at": "2026-12-12T22:00:00Z", "stop": "flawed_bar_text", "looks": ["LOOK-1"],
                "flawed_bars": [{"bar": "bar_one", "reason": "ambiguous wording"}],
            }],
            "text_repairs": [],
        }
        import bar_text_repair as BTR
        with patch.object(BTR, "route", return_value={
            "state": "owed", "bars": ["bar_one"], "flaws": [{"bar": "bar_one", "reason": "ambiguous wording"}],
        }), patch.object(BTR, "brief", return_value="Repair flawed bar text of bar_one"):
            _, mods_btr = run_tick(apply=True, now=CLOCK)
        ok(mods_btr["FlowWorks"]["decision"] == "launched"
           and "whole job" in str((mods_btr["FlowWorks"].get("launch") or {}).get("kind") or "")
           and len(world["whole_sends"]) == 1 and not world["brief_launches"] and not world["claude_launches"],
           "maturation.bar_text_repair routes to gemini whole job via router.launch_providers (got %r, sends=%d)"
           % (mods_btr["FlowWorks"], len(world["whole_sends"])))

        # 6b. maturation.in_game_share routes to gemini Archmagi whole job beside a live driver
        S.set_values({"router.launch_providers": {"maturation.in_game_share": "gemini"}}, "test share", p=db)
        world["whole_sends"].clear()
        world["whole_lane"].clear()
        world["live"]["FlowWorks"] = ["rm-detached-bench-fw-drv"]
        world["override_facts"]["FlowWorks"] = dict(
            ingame_facts_owed("FlowWorks", visit=1),
            owed="no exit block",
            ingame_live=["rm-detached-bench-fw-drv"],
            ingame_games={"rm-detached-bench-fw-drv": "a"},
            share_live=[],
        )
        world["bridge_free"] = {"a": False, "b": True}
        _, mods_sh = run_tick(apply=True, now=CLOCK + 60)
        ok(mods_sh["FlowWorks"]["decision"] == "launched"
           and "whole job" in str((mods_sh["FlowWorks"].get("launch") or {}).get("kind") or "")
           and len(world["whole_sends"]) == 1 and world["whole_sends"][0]["game"] == "b"
           and GL.is_claude_model(world["whole_sends"][0]["model"]),
           "maturation.in_game_share routes to gemini whole job on free game 'b' (got %r, sends=%r)"
           % (mods_sh["FlowWorks"], world["whole_sends"]))

        # 6c. maturation.fixer_live routes via router.launch_providers to gemini Archmagi whole job + _execute_whole_one
        import maturation_autonomy as AUT
        fx_live_sends = []

        def fake_fixer_send(item, provider, brief="", host=None, sandbox=None, model=None,
                            build_mod=None, sealed_steward=None, game=None, wake_on_end=False):
            fx_live_sends.append({"item": item, "provider": provider, "host": host, "model": model,
                                  "build_mod": build_mod, "game": game, "wake_on_end": wake_on_end})
            return {"item": item, "decision": "queued", "why": "Archmagi has room",
                    "host": host or WJ.ARCH, "attempt": item + "-fl", "unit": "rm-gemini-job-" + ("f" * 32)}

        fl_cfg = dict(base, launch_providers={"maturation.fixer_live": "gemini"})
        fl_st = {"mods": {"FlowWorks": {}}}
        fl_row = {"mod": "FlowWorks", "aut": "fixer", "stage": "in_game",
                  "fix_item": "RIMMANDRAKE_FIX_FLOWWORKS_LIVE_PROVIDER_TEST", "why": "live road-back item"}
        fl_fx = {
            "whole_send": fake_fixer_send,
            "whole_room": lambda h, p: {"load": 1.0, "cores": 14, "why": None},
            "agy_pools": lambda t: agy_pools_fixture(),
            "agy_models": lambda: GL.KNOWN_MODELS,
            "bridge": lambda purpose, seat="BENCH", game="a": (True, "FREE"),
        }
        with patch.object(AUT, "fixer_needs_game", return_value=True):
            go_fl, why_fl = AUT._gate(fl_cfg, fl_st["mods"]["FlowWorks"], fl_row, 2, "0.1.0",
                                      live=[], f={"version": "0.1.0"}, root=root, fx=fl_fx)
        ok(go_fl and why_fl is None and fl_row.get("whole_job") is True and fl_row.get("provider") == "gemini"
           and GL.is_claude_model(fl_row.get("model")) and fl_row.get("host") == WJ.ARCH and fl_row.get("game") == "a",
           "maturation.fixer_live _gate plans gemini Archmagi whole job on free game 'a' (go=%s why=%r row=%r)"
           % (go_fl, why_fl, fl_row))
        AUT._execute_whole_one(root, fl_cfg, fl_st, fl_row, CLOCK, lambda *a, **kw: (True, "ok"), set(), fx=fl_fx)
        ok(fl_row.get("decision") == "launched" and len(fx_live_sends) == 1
           and fx_live_sends[0]["game"] == "a" and fx_live_sends[0]["wake_on_end"] is True
           and GL.is_claude_model(fx_live_sends[0]["model"]) and fx_live_sends[0]["host"] == WJ.ARCH,
           "maturation.fixer_live _execute_whole_one sends Archmagi agy claude- whole job (row=%r sends=%r)"
           % (fl_row, fx_live_sends))

        # 6d. maturation.holder_live routes via router.launch_providers to gemini Archmagi whole job at full Claude slots
        hl_cfg = dict(base, max_live=2, launch_providers={"maturation.holder_live": "gemini"})
        hl_st = {"mods": {"FlowWorks": {"road_back": {"at": CLOCK - 600, "stage": "offline_build", "item": "STEWARD_1"}}}}
        hl_item = "RIMMANDRAKE_FIX_FLOWWORKS_LIVE_HOLDER_TEST"
        hl_rows = [{"mod": "FlowWorks", "stage": "offline_build", "decision": "fixer_spent", "why": "fixers spent",
                    "need": "PAUSED", "road_back_at": CLOCK - 600}]
        hl_facts = {
            "Pyrelands": {"live_units": ["rm-detached-bench-pyre-1"]},
            "ExplosiveKnockback": {"live_units": ["rm-detached-bench-ek-1"]},
            "FlowWorks": {"live_units": [], "stage": "offline_build", "version": "0.1.0"},
        }
        hl_fx = {
            "account": lambda: (False, "Claude held"),
            "whole_room": lambda h, p: {"load": 1.0, "cores": 14, "why": None},
            "agy_pools": lambda t: agy_pools_fixture(),
            "agy_models": lambda: GL.KNOWN_MODELS,
            "bridge": lambda purpose, seat="BENCH", game="a": (True, "FREE"),
            "pilot": lambda r, m: True,
            "open_items": lambda ids, **kw: [{"id": hl_item, "needs": "game-up", "title": "live road-back item"}],
            "cannot_start": lambda iid: None,
        }
        with patch.object(modledger, "resume_plan", return_value={}):
            hl_out_rows, hl_launches = MD.pilot_holders(root, hl_cfg, hl_st, hl_facts, hl_rows, [], CLOCK, fx=hl_fx)
        hl_r = hl_out_rows[0]
        ok(hl_r["decision"] == "launch" and "FlowWorks" in hl_launches and hl_r.get("whole_job") is True
           and hl_r.get("provider") == "gemini" and GL.is_claude_model(hl_r.get("model"))
           and hl_r.get("host") == WJ.ARCH and hl_r.get("holder_game") == "a" and not MD.takes_slot(hl_r),
           "maturation.holder_live pilot_holders plans gemini Archmagi whole job at full Claude slots (row=%r)"
           % (hl_r,))

        # 6e. list_dispatch special kinds route via router.launch_providers (and execute sends whole_job via whole_send)
        iid = "RIMMANDRAKE_TEST_TAKE_PROVIDER"
        base_ld_cfg = dict(LD.load_cfg(), enabled=True, max_live=2, machine_load_per_core=1.0, hosts=[])
        it_tk = {
            "id": iid, "state": "proposed", "title": "Take run provider test", "needs": "offline",
            "effect": None, "verdict": None, "events": 2,
            "wait_until": "2026-11-10T00:00:00Z", "wait_reason": "Conductor decides next step",
            "conductor_wait": True,
        }
        st_tk = {"items": {}}
        facts_tk = {
            "items": {iid: it_tk}, "runs": {iid: {"live": [], "ended": []}},
            "live_total": 2, "load": 1.0, "cores": 14, "paused": None,
            "bundle_handoffs": {}, "close_handoffs": {}, "close_handoffs_all": {},
            "systems": {}, "bundles_live": {}, "join": {},
        }
        # Empty router.launch_providers -> Claude account_hold (unchanged Claude-only path)
        rows_cld, launches_cld = LD.decide(dict(base_ld_cfg, launch_providers={}), dict(st_tk), facts_tk, CLOCK,
                                           account=(False, "Claude held"))
        ok(rows_cld[0]["decision"] == "account_hold" and not launches_cld,
           "list.take with empty launch_providers still waits on Claude account_hold (got %r)" % (rows_cld[0],))

        # router.launch_providers={"list.take": "gemini"} -> routes as whole_job outside Claude slots!
        rows_gem, launches_gem = LD.decide(
            dict(base_ld_cfg, launch_providers={"list.take": "gemini"}),
            dict(st_tk), facts_tk, CLOCK, account=(False, "Claude held"))
        ok(rows_gem[0]["decision"] == "launch" and rows_gem[0].get("whole_job") is True
           and rows_gem[0].get("provider") == "gemini" and iid in launches_gem,
           "list.take with router.launch_providers='gemini' launches as whole job outside Claude slots (got %r)"
           % (rows_gem[0],))

        # list.live_check routes via router.launch_providers to gemini Archmagi whole job, guards 5h pool, refuses codex
        iid_lc = "RIMMANDRAKE_TEST_LIVE_CHECK_PROVIDER"
        it_lc = {
            "id": iid_lc, "state": "proposed", "title": "Live check provider test", "needs": "game-up",
            "effect": "cmd:python3 fake_live_check.py", "verdict": "unmeasured", "events": 2,
            "out": "exit 2 game is down",
        }
        facts_lc = dict(facts_tk, items={iid_lc: it_lc}, runs={iid_lc: {"live": [], "ended": []}},
                        games=[{"game": "a", "state": "FREE", "line": "a FREE"}],
                        agy_pools=agy_pools_fixture(week_left=98.0, session_left=20.0))
        with patch.object(GL, "bridge_claude_model", return_value="claude-opus-5-5-medium"):
            rows_lc_wait, l_lc_wait = LD.decide(
                dict(base_ld_cfg, launch_providers={"list.live_check": "gemini"}),
                {"items": {}}, facts_lc, CLOCK, account=(False, "Claude held"))
            ok(rows_lc_wait[0]["decision"] == "pool_wait" and not l_lc_wait,
               "list.live_check waits on short agy 5h pool (got %r)" % (rows_lc_wait[0],))
            rows_lc_codex, l_lc_codex = LD.decide(
                dict(base_ld_cfg, launch_providers={"list.live_check": "codex"}),
                {"items": {}}, dict(facts_lc, agy_pools=agy_pools_fixture()), CLOCK, account=(False, "Claude held"))
            ok(rows_lc_codex[0]["decision"] == "provider_waits" and not l_lc_codex,
               "list.live_check refuses codex with provider_waits and no Claude fallback (got %r)" % (rows_lc_codex[0],))
            rows_lc_go, l_lc_go = LD.decide(
                dict(base_ld_cfg, launch_providers={"list.live_check": "gemini"}),
                {"items": {}}, dict(facts_lc, agy_pools=agy_pools_fixture()), CLOCK, account=(False, "Claude held"))
            ok(rows_lc_go[0]["decision"] == "launch" and rows_lc_go[0].get("whole_job") is True
               and rows_lc_go[0].get("provider") == "gemini" and rows_lc_go[0].get("game") == "a"
               and rows_lc_go[0].get("host") == WJ.ARCH and GL.is_claude_model(rows_lc_go[0].get("model"))
               and iid_lc in l_lc_go,
               "list.live_check launches gemini Archmagi whole job on game 'a' (got %r)" % (rows_lc_go[0],))

        # list_dispatch.execute sends whole_job rows via whole_send (passing game, model, host, wake_on_end) with 0 Claude launches
        ld_exec_sends = []
        ld_claude_calls = []

        def fake_ld_send(item_id, prov, **kw):
            ld_exec_sends.append((item_id, prov, kw))
            return {"item": item_id, "decision": "queued", "why": "Archmagi has room",
                    "unit": "rm-gemini-job-" + ("1" * 32)}

        st_exec = {"items": {}}
        LD.execute(base_ld_cfg, st_exec, rows_lc_go, l_lc_go, dict(facts_lc, agy_pools=agy_pools_fixture()), CLOCK,
                   fx={"whole_send": fake_ld_send, "launch": lambda *a, **kw: ld_claude_calls.append(a) or (0, "", "u")})
        ok(rows_lc_go[0]["decision"] == "launched" and not ld_claude_calls and len(ld_exec_sends) == 1
           and ld_exec_sends[0][0] == iid_lc and ld_exec_sends[0][1] == "gemini"
           and ld_exec_sends[0][2].get("game") == "a" and ld_exec_sends[0][2].get("host") == WJ.ARCH
           and ld_exec_sends[0][2].get("wake_on_end") is True
           and GL.is_claude_model(ld_exec_sends[0][2].get("model")),
           "list_dispatch.execute sends whole_job row via whole_send with game/model/host/wake_on_end (sends=%r)"
           % (ld_exec_sends,))

        # list.judge, list.repair_check, list.close_fix, list.chain_take, list.lane_cause, list.bundle_recovery
        special_cases = [
            ("list.judge", "judge", {"needs": "offline", "effect": "cmd:echo ok", "verdict": "fails",
                                     "route": {"who": "judge", "ask": "check proof"},
                                     "judge": {"ask": "check proof", "live": False}}, {}, {}),
            ("list.repair_check", "launch", {"needs": "offline", "effect": "cmd:python3 broken.py",
                                             "verdict": "unmeasured", "out": "syntax error"},
             {"blind_n": 3}, {}),
            ("list.close_fix", "launch", {"needs": "offline", "effect": "cmd:echo ok", "verdict": "holds"},
             {"close_refused": {"fp": ["cmd:echo ok", 2],
                                "why": "REFUSED: close needs --sha"}}, {}),
            ("list.chain_take", "launch", {"needs": "offline", "effect": "cmd:echo ok", "verdict": "fails",
                                           "depth": 2}, {}, {}),
            ("list.lane_cause", "launch", {"needs": "offline", "effect": "cmd:echo ok", "verdict": "fails",
                                           "lane_cause": {"live": [], "ended": [{"at": CLOCK - 200}, {"at": CLOCK - 100}]}},
             {}, {}),
            ("list.bundle_recovery", "launch", {"needs": "offline", "effect": "cmd:echo ok", "verdict": "fails"},
             {}, {"bundle_handoffs": {"RIMMANDRAKE_TEST_SPECIAL": {
                 "key": "bh-1", "to": "BENCH", "route_row": "independent", "try": 1,
                 "next_act": "review member", "from_inbox": False}}}),
        ]
        for skind, want_dec, it_extra, st_extra, facts_extra in special_cases:
            sid = "RIMMANDRAKE_TEST_SPECIAL"
            sit = {"id": sid, "state": "proposed", "title": "Test " + skind, "events": 2, **it_extra}
            sfacts = dict(facts_tk, items={sid: sit}, runs={sid: {"live": [], "ended": []}}, **facts_extra)
            sst = {"items": {sid: dict(st_extra)}} if st_extra else {"items": {}}
            r_empty, l_empty = LD.decide(dict(base_ld_cfg, launch_providers={}),
                                         json.loads(json.dumps(sst)), sfacts, CLOCK, account=(False, "Claude held"))
            r_routed, l_routed = LD.decide(dict(base_ld_cfg, launch_providers={skind: "codex"}),
                                           json.loads(json.dumps(sst)), sfacts, CLOCK, account=(False, "Claude held"))
            ok(r_empty[0]["decision"] == "account_hold" and not l_empty
               and r_routed[0]["decision"] == want_dec and r_routed[0].get("whole_job") is True
               and r_routed[0].get("provider") == "codex" and sid in l_routed,
               "%s routes via router.launch_providers to codex whole job (empty=%r routed=%r)"
               % (skind, r_empty[0]["decision"], r_routed[0]))

        # 6f. Resolver precedence: table entry > stage setting > default "claude"
        cfg_prec = {"in_game_provider": "gemini", "launch_providers": {"maturation.in_game_visit": "claude"}}
        ok(LP.resolve("maturation.in_game_visit", cfg_prec, "FlowWorks") == "claude"
           and LP.resolve("maturation.in_game_share", cfg_prec, "FlowWorks") == "gemini"
           and LP.resolve("list.judge", {"launch_providers": {"list.judge": "codex"}}) == "codex",
           "launch_providers.resolve follows table > stage setting > claude precedence")
    finally:
        cleanup_env(root, saved)


# ---------------------------------------------------------------------------
# Promise 7: every-dispatcher-launch-kind-has-provider-route-or-reservation
# ---------------------------------------------------------------------------
def t_every_dispatcher_launch_kind_has_provider_route_or_reservation():
    import selftest_any_provider_launch_kinds as AUDIT
    passed, failures = AUDIT.check_all_launch_kinds()
    ok(passed, "every dispatcher launch kind has a provider route or recorded evidence-backed reservation"
       + (": " + "; ".join(failures) if failures else ""))


def main():
    tests = [
        t_in_game_provider_gemini_launches_whole_job_at_full_claude_slots,
        t_agy_five_hour_pool_short_waits_never_fails,
        t_in_game_whole_job_claims_game_lock_and_reads_end_and_wake,
        t_machine_load_holds_and_codex_refusal_hold_on_in_game_route,
        t_visibility_and_mod_live_count_and_launch_mod_obey_in_game_provider,
        t_unified_launch_providers_table_routes_remaining_maturation_and_list_kinds,
        t_every_dispatcher_launch_kind_has_provider_route_or_reservation,
    ]
    for fn in tests:
        print("=== %s ===" % fn.__name__)
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            FAILS.append("%s raised %s: %s" % (fn.__name__, type(exc).__name__, exc))
            print("FAIL  %s raised %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("\n%s (%d failures)" % ("OK" if not FAILS else "FAILED", len(FAILS)))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
