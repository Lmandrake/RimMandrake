#!/usr/bin/env python3
"""selftest_tick_steward_provider.py: Maturation tick steward, route-back, form-repair and fix provider
(`mod_pipeline.steward_provider`) promises.

Page: design/specs/2026-12-07-tick-steward-provider/boundary.md
Item: RIMMANDRAKE_ROUTE_TICK_STEWARD_REPAIR_ROUTE_RUNS_TO_GEMINI
"""
import json
import os
import re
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

import control as C  # noqa: E402
import control_settings as S  # noqa: E402
import form_fault as FF  # noqa: E402
import maturation as M  # noqa: E402
import maturation_autonomy as AUT  # noqa: E402
import maturation_dispatch as MD  # noqa: E402
import maturation_now as MN  # noqa: E402
import selftest_maturation as SM  # noqa: E402
import selftest_maturation_dispatch as SMD  # noqa: E402

CLOCK = SMD.CLOCK
FAILS = []


def ok(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


def make_env():
    """Isolated temp tree, control.db, dispatch state dir, and conductor log."""
    root = tempfile.mkdtemp(prefix="tick_steward_provider_")
    keys = ("RM_CONTROL_DB", "RM_MATURATION_DISPATCH_DIR", "RM_CONDUCTOR_LOG", "MATURATION_CLOCK",
            "MATURATION_BRIEF_DIR", "RM_DISPATCHER_STATE", "RM_CONTROL_MODS")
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
    dstate = os.path.join(root, "dstate")
    clog = os.path.join(root, "conductor.log")
    bdir = os.path.join(root, "briefs")
    for p in (sd, dstate, bdir):
        os.makedirs(p, exist_ok=True)

    os.environ.update(
        RM_CONTROL_DB=db,
        RM_MATURATION_DISPATCH_DIR=sd,
        RM_CONDUCTOR_LOG=clog,
        MATURATION_CLOCK=str(CLOCK),
        MATURATION_BRIEF_DIR=bdir,
        RM_DISPATCHER_STATE=dstate,
        RM_CONTROL_MODS="FlowWorks,Pyrelands,ExplosiveKnockback",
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


def make_harness(root, sd, clog, *, mods=("FlowWorks",), use_real_repair=False):
    base = dict(MD.load_cfg(), advancing=list(mods), max_live=4,
                stage_ceiling_tokens=SMD.FIXTURE_CEILING, **SMD.FIXTURE_NUMBERS)
    base.pop("build_provider", None)
    base.pop("steward_provider", None)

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
        "claude_launches": [],
        "brief_launches": [],
        "whole_sends": [],
        "filed": [],
        "send_mode": "sent",  # "sent" | "queued" | "refused"
        "send_why": "Archmagi has room",
        "override_facts": {},
        "open_items": [],
        "live_endings": {},
        "item_needs": {},
        "pilot_mods": set(),
        "resume_plan": {"action": "packet", "session_id": None, "reconcile": False, "why": "fresh"},
        "records": {},
        "live_status": {},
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

    def do_file(item, title, why, needs="offline", spec=None, provider=None):
        world["filed"].append({"item": item, "title": title, "why": why, "needs": needs, "provider": provider})
        return True, "filed %s" % item

    def do_launch(mod, cap, item, **kw):
        n = len(world["claude_launches"]) + 1
        unit = "rm-detached-bench-stage-%d" % n
        world["claude_launches"].append({"mod": mod, "cap": cap, "item": item, "kw": kw, "unit": unit})
        return 0, "DETACHED " + unit, unit

    def do_launch_brief(item, text, model, cap, seat="BENCH", env=None, session=None, host=None, **kw):
        n = len(world["brief_launches"]) + 1
        unit = "rm-detached-bench-brief-%d" % n
        world["brief_launches"].append({"item": item, "brief": text, "model": model, "cap": cap,
                                        "env": env, "session": session, "host": host, "unit": unit})
        return 0, "DETACHED " + unit, unit

    def do_whole_send(item, provider, brief="", host=None, sandbox=None, model=None, build_mod=None):
        n = len(world["whole_sends"]) + 1
        world["whole_sends"].append({"item": item, "provider": provider, "brief": brief, "host": host,
                                     "build_mod": build_mod})
        mode = world["send_mode"]
        if mode == "refused":
            return {"item": item, "decision": "refused", "why": world["send_why"]}
        if mode == "queued":
            world["whole_lane"][item] = {
                "state": "queued", "direct": True, "whole": True,
                "request": {"provider": provider, "brief": brief, "build_mod": build_mod},
                "why": world["send_why"], "at": CLOCK, "queued_at": CLOCK,
            }
            return {"item": item, "decision": "queued",
                    "why": "queued, starts when a permitted machine has room. " + world["send_why"],
                    "host": None, "attempt": None, "unit": None}
        unit = "rm-%s-job-%032x" % (provider, n)
        attempt = "%s-%032x" % (item, n)
        world["whole_lane"][item] = {
            "state": "sent", "direct": True, "whole": True, "unit": unit, "attempt": attempt,
            "host": "Archmagi", "request": {"provider": provider, "brief": brief, "build_mod": build_mod},
            "why": "Archmagi has room", "at": CLOCK,
        }
        return {"item": item, "decision": "queued",
                "why": "queued, starts when the selected machine confirms pickup. Archmagi has room",
                "host": "Archmagi", "attempt": attempt, "unit": unit}

    def whole_state():
        return {"items": dict(world["whole_lane"]), "fleet": list(world["whole_fleet"]), "unread": world["whole_unread"]}

    def whole_room(host, provider):
        return dict(world["room"].get((host, provider), {"why": "unconfigured test host", "missing_provider": True}))

    fx = {
        "autonomy": True,
        "discovered": lambda: [],
        "designer_state": lambda m: None,
        "convergence": SMD.no_convergence,
        "facts": facts,
        "account": lambda: world["account"],
        "drain": lambda now: world["drain"],
        "known": lambda: set(),
        "conductor_log": clog,
        "rescue": {"conductor_log": clog},
        "shortfall": {"conductor_log": clog},
        "clone": lambda: (0, 0),
        "file": do_file,
        "publish": lambda item: (True, "published %s" % item),
        "launch": do_launch,
        "launch_brief": do_launch_brief,
        "whole_send": do_whole_send,
        "whole_state": whole_state,
        "whole_room": whole_room,
        "host_switch": lambda host: None,
        "bridge": SMD.FREE_BRIDGE,
        "open_items": lambda ids, **kw: list(world["open_items"]),
        "live_endings": lambda ids: dict(world["live_endings"]),
        "ticket_runs": lambda item: [],
        "cannot_start": lambda item: None,
        "item_needs": lambda ids: {i: world["item_needs"].get(i, "offline") for i in ids},
        "pilot": lambda r, m: m in world["pilot_mods"],
        "record": lambda u: world["records"].get(u),
        "live": lambda rec: world["live_status"].get((rec or {}).get("unit"), "alive"),
        "land_ledger": lambda paths: "landed",
        "bundle_extra": lambda m, ex: [],
        "item_live": lambda item: None,
        "cards_states": lambda m: {c: ("COMPLETE", "fixture") for c in ("offline_build", "blind_challenge", "in_game")},
    }
    if use_real_repair:
        fx["repair_launch"] = lambda r, c, m, recs, kind="form", item=None: MD.repair_launch(
            r, c, m, recs, kind=kind, item=item, fx=fx)
    else:
        fx["repair_launch"] = SMD.REPAIRED_IN_PLACE

    def run_tick(apply=True, at=0, cfg=None):
        return MD.tick(root, base if cfg is None else cfg, apply, fx=fx, now=CLOCK + at, page=False)

    return base, world, fx, run_tick


def t_steward_setting_gemini_plans_and_sends_whole_job_no_claude(provider):
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.steward_provider": provider}, "test steward provider", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog)
        world["account"] = (False, "Claude account held for test")
        world["drain"] = "Claude account draining for test"
        world["override_facts"]["FlowWorks"] = {
            "stage": "offline_build", "owed": "hand step", "hand_steps": ["confirm_something"],
            "observed": {"confirm_something": "needs steward"}, "refused_ids": [], "refused": 0,
        }

        with patch.object(MD, "reading", wraps=MD.reading) as reading:
            run_tick(apply=False)
        row_dry = next(row for row in reading.call_args.args[1] if row["mod"] == "FlowWorks")
        page = Path(REPO, "design/specs/2026-12-07-tick-steward-provider/boundary.md").read_text()
        promise = page.split("**steward-setting-gemini-plans-and-sends-whole-job-no-claude.**", 1)[1]
        promise = promise.split("\n- **", 1)[0]
        for field, value in re.findall(r'(provider|launch\["model"\])\s*={1,2}\s*"([a-z]+)"', promise):
            planned = row_dry.get("provider") if field == "provider" else row_dry["launch"]["model"]
            ok(planned == value, f"{provider} plan {field}={planned!r} agrees with boundary {value!r}")

        ok(row_dry["decision"] == "would_launch"
           and row_dry.get("whole_job") is True and row_dry.get("provider") == provider
           and (row_dry.get("launch") or {}).get("model") == provider
           and "whole job" in str((row_dry.get("launch") or {}).get("kind", "")).lower()
           and len(world["brief_launches"]) == 0 and len(world["whole_sends"]) == 0,
           f"dry-run with {provider} plans a whole job and no Claude launch (got {row_dry.get('launch')!r})")

        rd = run_tick(apply=True)
        row = rd["mods"]["FlowWorks"]
        ok(row["decision"] == "launched" and len(world["whole_sends"]) == 1
           and world["whole_sends"][0]["provider"] == provider
           and world["whole_sends"][0]["build_mod"] == "FlowWorks"
           and len(world["brief_launches"]) == 0 and len(world["claude_launches"]) == 0,
           f"apply with {provider} sends one whole job with build_mod and zero Claude launches "
           "(dec=%r sends=%d brief=%d)" % (row["decision"], len(world["whole_sends"]), len(world["brief_launches"])))
        ok(len(world["filed"]) == 1 and world["filed"][0]["provider"] == provider,
           f"steward item is filed ordered to {provider} (got {world['filed']!r})")
        ok("# Maturation steward run: FlowWorks" in world["whole_sends"][0]["brief"],
           f"{provider} steward whole job carries the steward brief")

        # 2. With setting off (unset / null or explicit claude): today's Claude Opus steward plan and launch
        S.set_values({"mod_pipeline.steward_provider": None}, "unset steward provider", p=db)
        st_file = os.path.join(sd, "state.json")
        if os.path.exists(st_file):
            os.remove(st_file)
        world["whole_sends"].clear()
        world["brief_launches"].clear()
        world["filed"].clear()
        world["whole_lane"].clear()
        world["account"] = (True, "test account KEEP")
        world["drain"] = None

        rd_off_dry = run_tick(apply=False, at=60)
        row_off_dry = rd_off_dry["mods"]["FlowWorks"]
        ok(row_off_dry["decision"] == "would_launch"
           and (row_off_dry.get("launch") or {}).get("model") == "opus"
           and "whole job" not in str((row_off_dry.get("launch") or {}).get("kind", "")).lower(),
           "dry-run with steward_provider unset plans today's Opus steward (got %r)" % (row_off_dry.get("launch"),))

        rd_off = run_tick(apply=True, at=120)
        ok(rd_off["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["brief_launches"]) == 1 and world["brief_launches"][0]["model"] == "opus"
           and len(world["whole_sends"]) == 0,
           "apply with steward_provider unset launches Claude Opus steward and 0 whole-job sends")
    finally:
        cleanup_env(root, saved)


def t_route_back_and_open_set_fix_go_to_gemini():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.steward_provider": "gemini"}, "test route-back and batch_fix", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog)
        world["account"] = (False, "Claude held")
        world["drain"] = "Claude draining"

        # Route-back: Stage 6 visit ended exit_not_met
        world["override_facts"]["FlowWorks"] = {
            "stage": "in_game", "version": "0.1.0", "visit": 2, "owed": "exit not met",
            "exit": {"state": "not met", "why": ["bar_1 FAIL: broken"], "record": "version/in_game/visit_2"},
            "refused_ids": [], "refused": 0,
        }
        rd = run_tick(apply=True)
        row = rd["mods"]["FlowWorks"]
        st = MD.read_state(os.path.join(sd, "state.json"))
        ok(row["decision"] == "launched" and len(world["whole_sends"]) == 1
           and world["whole_sends"][0]["provider"] == "gemini"
           and "RIMMANDRAKE_ROUTE_" in world["whole_sends"][0]["item"]
           and len(world["brief_launches"]) == 0
           and bool((st.get("mods", {}).get("FlowWorks") or {}).get("road_back")),
           "exit_not_met route-back sends Gemini whole job, 0 Claude launches, and opens road_back "
           "(dec=%r sends=%r)" % (row["decision"], [x["item"] for x in world["whole_sends"]]))

        # Open-set fix (batch_fix) on Stage 6
        os.remove(os.path.join(sd, "state.json"))
        world["whole_sends"].clear()
        world["whole_lane"].clear()
        world["override_facts"]["FlowWorks"] = {
            "stage": "in_game", "version": "0.1.0", "visit": 3, "owed": "fix",
            "open_set": {"blocking": [{"ref": "RIMMANDRAKE_FIX_SOMETHING", "source": "ticket"}]},
            "batch_fix": "open set holds 1 blocking item",
            "exit": {"state": "not run", "why": [], "record": "version/in_game/visit_3"},
            "refused_ids": [], "refused": 0,
        }
        rd2 = run_tick(apply=True, at=60)
        ok(rd2["mods"]["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 1
           and world["whole_sends"][0]["provider"] == "gemini"
           and "RIMMANDRAKE_FIX_" in world["whole_sends"][0]["item"]
           and len(world["brief_launches"]) == 0,
           "batch_fix open-set fix sends Gemini whole job and 0 Claude launches (dec=%r sends=%r)"
           % (rd2["mods"]["FlowWorks"]["decision"], [x["item"] for x in world["whole_sends"]]))
    finally:
        cleanup_env(root, saved)


def t_offline_fixer_goes_to_gemini_live_and_pilot_stay_claude():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.steward_provider": "gemini"}, "test fixers", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog)
        # Seed an open road back with an offline item
        st_path = os.path.join(sd, "state.json")
        MD._write(st_path, {"mods": {"FlowWorks": {"road_back": {"caused_by": "RIMMANDRAKE_ROUTE_FW_VISIT_ONE_BACK",
                                                                  "at": CLOCK - 100, "from": "in_game"}}}})
        world["override_facts"]["FlowWorks"] = {
            "stage": "in_game", "version": "0.1.0", "visit": 2, "owed": "run",
            "exit": {"state": "not run", "why": [], "record": "version/in_game/visit_2"},
            "refused_ids": [], "refused": 0,
        }
        world["open_items"] = [{"id": "RIMMANDRAKE_FIX_FLOWWORKS_OFFLINE_BUG", "needs": "offline"}]
        world["item_needs"] = {"RIMMANDRAKE_FIX_FLOWWORKS_OFFLINE_BUG": "offline"}
        world["account"] = (False, "Claude held")
        world["drain"] = "Claude draining"

        rd = run_tick(apply=True)
        ok(rd["mods"]["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 1
           and world["whole_sends"][0]["item"] == "RIMMANDRAKE_FIX_FLOWWORKS_OFFLINE_BUG"
           and world["whole_sends"][0]["provider"] == "gemini"
           and len(world["brief_launches"]) == 0,
           "offline road-back fixer sends Gemini whole job and 0 Claude launches (dec=%r sends=%r)"
           % (rd["mods"]["FlowWorks"]["decision"], [x["item"] for x in world["whole_sends"]]))

        # Road-back fixer with needs=deploy (offline mod code fix, UNRUN live check) goes to Gemini and passes real whole_jobs.refusal!
        import whole_jobs as WJ
        MD._write(st_path, {"mods": {"FlowWorks": {"road_back": {"caused_by": "RIMMANDRAKE_ROUTE_FW_VISIT_ONE_BACK",
                                                                  "at": CLOCK - 100, "from": "in_game"}}}})
        world["whole_sends"].clear()
        world["brief_launches"].clear()
        world["whole_lane"].clear()
        world["open_items"] = [{"id": "RIMMANDRAKE_FIX_FLOWWORKS_DEPLOY_BUG", "needs": "deploy"}]
        world["item_needs"] = {"RIMMANDRAKE_FIX_FLOWWORKS_DEPLOY_BUG": "deploy"}
        rd_dep = run_tick(apply=True, at=30)
        dep_refusal = WJ.refusal(
            {"items": {"RIMMANDRAKE_FIX_FLOWWORKS_DEPLOY_BUG": {"title": "deploy bug", "needs": "deploy"}}, "runs": {}},
            "RIMMANDRAKE_FIX_FLOWWORKS_DEPLOY_BUG", "gemini", CLOCK + 30, build_mod="FlowWorks")
        ok(rd_dep["mods"]["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 1
           and world["whole_sends"][0]["item"] == "RIMMANDRAKE_FIX_FLOWWORKS_DEPLOY_BUG"
           and world["whole_sends"][0]["build_mod"] == "FlowWorks"
           and dep_refusal is None and len(world["brief_launches"]) == 0,
           "needs=deploy road-back fixer sends Gemini whole job with build_mod and passes whole_jobs.refusal "
           "(dec=%r sends=%r refusal=%r)" % (rd_dep["mods"]["FlowWorks"]["decision"],
                                             [x["item"] for x in world["whole_sends"]], dep_refusal))

        # Live fixer (needs game-up) MUST stay on Claude!
        MD._write(st_path, {"mods": {"FlowWorks": {"road_back": {"caused_by": "RIMMANDRAKE_ROUTE_FW_VISIT_ONE_BACK",
                                                                  "at": CLOCK - 100, "from": "in_game"}}}})
        world["whole_sends"].clear()
        world["brief_launches"].clear()
        world["whole_lane"].clear()
        world["account"] = (True, "Claude ok")
        world["drain"] = None
        world["open_items"] = [{"id": "RIMMANDRAKE_FIX_FLOWWORKS_LIVE_BUG", "needs": "game-up"}]
        world["item_needs"] = {"RIMMANDRAKE_FIX_FLOWWORKS_LIVE_BUG": "game-up"}
        rd_live = run_tick(apply=True, at=60)
        ok(rd_live["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["brief_launches"]) == 1 and len(world["whole_sends"]) == 0,
           "live-game fixer stays on Claude with 0 whole-job sends (brief=%d sends=%d)"
           % (len(world["brief_launches"]), len(world["whole_sends"])))

        # Test Pilot sitting MUST stay on Claude!
        MD._write(st_path, {"mods": {"FlowWorks": {"road_back": {"caused_by": "RIMMANDRAKE_ROUTE_FW_VISIT_ONE_BACK",
                                                                  "at": CLOCK - 100, "from": "in_game"}}}})
        world["whole_sends"].clear()
        world["brief_launches"].clear()
        world["live_endings"] = {
            "RIMMANDRAKE_FIX_FLOWWORKS_LIVE_BUG": {
                "sat": 0, "ends": [{"tsn": 1001, "unit": "u1"}, {"tsn": 1002, "unit": "u2"}, {"tsn": 1003, "unit": "u3"}]
            }
        }
        with patch.object(AUT, "pilot_after", return_value=3), \
             patch.object(AUT, "pilot_brief", return_value="# Test Pilot brief"), \
             patch.object(AUT, "pilot_run_model", return_value="opus"):
            rd_pilot = run_tick(apply=True, at=120)
        ok(rd_pilot["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["brief_launches"]) == 1 and len(world["whole_sends"]) == 0,
           "Test Pilot sitting stays on Claude with 0 whole-job sends (brief=%d sends=%d)"
           % (len(world["brief_launches"]), len(world["whole_sends"])))
    finally:
        cleanup_env(root, saved)


def t_offline_holder_goes_to_gemini_resuming_or_live_holder_stays_claude():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.steward_provider": "gemini"}, "test pilot holders", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog)
        world["pilot_mods"].add("FlowWorks")
        st_path = os.path.join(sd, "state.json")

        fake_led = {"run": "run-1", "stage": "offline_build", "packet": "# pkt", "landed": "ok",
                    "brief": "# holder packet\n\n---\n\n# fixer brief",
                    "env": {"RM_MODLEDGER_WRITER": "HOLDER.run-1", "RM_MODLEDGER_TOKEN": "1"}}

        # 1. Offline non-resuming holder -> Gemini whole job even when Claude is held/draining
        MD._write(st_path, {"mods": {"FlowWorks": {"road_back": {"caused_by": "RIMMANDRAKE_ROUTE_FW_VISIT_ONE_BACK",
                                                                  "at": CLOCK - 100, "from": "offline_build"}}}})
        world["open_items"] = [{"id": "RIMMANDRAKE_FIX_FW_A", "needs": "offline"},
                               {"id": "RIMMANDRAKE_FIX_FW_B", "needs": "offline"}]
        world["item_needs"] = {"RIMMANDRAKE_FIX_FW_A": "offline", "RIMMANDRAKE_FIX_FW_B": "offline"}
        world["account"] = (False, "Claude held")
        world["drain"] = "Claude draining"
        world["resume_plan"] = {"action": "packet", "session_id": None, "reconcile": False, "why": "fresh"}
        with patch.object(MD.modledger, "resume_plan", side_effect=lambda r, m: dict(world["resume_plan"])), \
             patch.object(MD, "ledger_open", return_value=fake_led), \
             patch.object(MD, "ledger_after", return_value="ledger run-1"), \
             patch.object(MD, "pilot_ledger", return_value=True):
            rd = run_tick(apply=True)
        ok(rd["mods"]["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 1
           and world["whole_sends"][0]["provider"] == "gemini"
           and len(world["brief_launches"]) == 0,
           "offline non-resuming pilot holder sends Gemini whole job and 0 Claude launches (dec=%r sends=%d brief=%d)"
           % (rd["mods"]["FlowWorks"]["decision"], len(world["whole_sends"]), len(world["brief_launches"])))

        # 2. Resuming holder (must resume a Claude session) -> stays on Claude!
        MD._write(st_path, {"mods": {"FlowWorks": {"road_back": {"caused_by": "RIMMANDRAKE_ROUTE_FW_VISIT_ONE_BACK",
                                                                  "at": CLOCK - 100, "from": "offline_build"}}}})
        world["whole_sends"].clear()
        world["brief_launches"].clear()
        world["whole_lane"].clear()
        world["account"] = (True, "Claude ok")
        world["drain"] = None
        world["resume_plan"] = {"action": "resume", "session_id": "sess-claude-123", "reconcile": False, "why": "warm"}
        with patch.object(MD.modledger, "resume_plan", side_effect=lambda r, m: dict(world["resume_plan"])), \
             patch.object(MD, "ledger_open", return_value=fake_led), \
             patch.object(MD, "ledger_after", return_value="ledger run-1"), \
             patch.object(MD, "pilot_ledger", return_value=True):
            rd_res = run_tick(apply=True, at=60)
        ok(rd_res["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["brief_launches"]) == 1 and world["brief_launches"][0]["session"] == "sess-claude-123"
           and len(world["whole_sends"]) == 0,
           "resuming pilot holder stays on Claude with session and 0 whole-job sends")

        # 3. Live-game holder -> stays on Claude!
        MD._write(st_path, {"mods": {"FlowWorks": {"road_back": {"caused_by": "RIMMANDRAKE_ROUTE_FW_VISIT_ONE_BACK",
                                                                  "at": CLOCK - 100, "from": "in_game"}}}})
        world["whole_sends"].clear()
        world["brief_launches"].clear()
        world["whole_lane"].clear()
        world["override_facts"]["FlowWorks"] = {
            "stage": "in_game", "version": "0.1.0", "visit": 2, "owed": "run",
            "exit": {"state": "not run", "why": [], "record": "version/in_game/visit_2"},
            "refused_ids": [], "refused": 0,
        }
        world["open_items"] = [{"id": "RIMMANDRAKE_FIX_FW_LIVE", "needs": "game-up"}]
        world["item_needs"] = {"RIMMANDRAKE_FIX_FW_LIVE": "game-up"}
        world["resume_plan"] = {"action": "packet", "session_id": None, "reconcile": False, "why": "fresh"}
        with patch.object(MD.modledger, "resume_plan", side_effect=lambda r, m: dict(world["resume_plan"])), \
             patch.object(MD, "ledger_open", return_value=fake_led), \
             patch.object(MD, "ledger_after", return_value="ledger run-1"), \
             patch.object(MD, "pilot_ledger", return_value=True), \
             patch.object(M, "ledger_needs", return_value={"RIMMANDRAKE_FIX_FW_LIVE": "game-up"}):
            rd_live = run_tick(apply=True, at=120)
        ok(rd_live["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["brief_launches"]) == 1 and len(world["whole_sends"]) == 0,
           "live-game pilot holder stays on Claude with 0 whole-job sends")

        # 4. Mixed Stage 6 holder (one game-up item + one deploy item): offline holder picks the non-live lead item!
        import whole_jobs as WJ
        MD._write(st_path, {"mods": {"FlowWorks": {"road_back": {"caused_by": "RIMMANDRAKE_ROUTE_FW_VISIT_ONE_BACK",
                                                                  "at": CLOCK - 100, "from": "in_game"}}}})
        world["whole_sends"].clear()
        world["brief_launches"].clear()
        world["whole_lane"].clear()
        world["open_items"] = [{"id": "RIMMANDRAKE_FIX_FW_A_LIVE", "needs": "game-up"},
                               {"id": "RIMMANDRAKE_FIX_FW_B_DEPLOY", "needs": "deploy"}]
        world["item_needs"] = {"RIMMANDRAKE_FIX_FW_A_LIVE": "game-up", "RIMMANDRAKE_FIX_FW_B_DEPLOY": "deploy"}
        world["resume_plan"] = {"action": "packet", "session_id": None, "reconcile": False, "why": "fresh"}
        with patch.object(MD.modledger, "resume_plan", side_effect=lambda r, m: dict(world["resume_plan"])), \
             patch.object(MD, "ledger_open", return_value=fake_led), \
             patch.object(MD, "ledger_after", return_value="ledger run-1"), \
             patch.object(MD, "pilot_ledger", return_value=True), \
             patch.object(M, "ledger_needs", return_value=dict(world["item_needs"])):
            rd_mix = run_tick(apply=True, at=180)
        mix_item = world["whole_sends"][0]["item"] if world["whole_sends"] else None
        mix_refusal = (WJ.refusal({"items": {mix_item: {"title": "t", "needs": world["item_needs"][mix_item]}}, "runs": {}},
                                  mix_item, "gemini", CLOCK + 180, build_mod="FlowWorks") if mix_item else "no send")
        ok(rd_mix["mods"]["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 1
           and mix_item == "RIMMANDRAKE_FIX_FW_B_DEPLOY" and mix_refusal is None
           and len(world["brief_launches"]) == 0,
           "mixed Stage 6 holder picks non-live lead item for Gemini whole job (item=%r refusal=%r)"
           % (mix_item, mix_refusal))
    finally:
        cleanup_env(root, saved)


def t_form_and_fault_repair_runs_go_to_gemini_and_sync():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.steward_provider": "gemini"}, "test form repair gemini", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog, use_real_repair=True)
        st_path = os.path.join(sd, "state.json")
        st0 = {"mods": {"FlowWorks": {}}}
        FF.owe_repair(st0["mods"]["FlowWorks"], "REFUSED (form): bad flag\nREPAIR: pass --x", "FlowWorks launch", CLOCK - 30)
        MD._write(st_path, st0)

        # Dry-run plans a Gemini whole-job repair
        rd_dry = run_tick(apply=False)
        ok("gemini whole-job repair" in rd_dry["mods"]["FlowWorks"]["why"].lower()
           and len(world["brief_launches"]) == 0 and len(world["whole_sends"]) == 0,
           "dry-run of owed form repair plans Gemini whole-job repair (got %r)" % (rd_dry["mods"]["FlowWorks"]["why"],))

        # Apply when queued for room: sends Gemini whole job, keeps state='running' (NOT marked done!)
        world["send_mode"] = "queued"
        rd_q = run_tick(apply=True, at=10)
        st1 = MD.read_state(st_path)
        rep1 = st1["mods"]["FlowWorks"]["form_repairs"][0]
        ok(len(world["whole_sends"]) == 1 and world["whole_sends"][0]["provider"] == "gemini"
           and len(world["brief_launches"]) == 0
           and rep1["state"] == "running" and rep1.get("whole_job") is True and bool(rep1.get("item")),
           "queued Gemini form repair stays running (not marked in-place done) with 0 Claude launches (rep=%r)" % (rep1,))
        item_rep = rep1["item"]

        # Next tick while still queued: stays running, no second send
        run_tick(apply=True, at=60)
        st2 = MD.read_state(st_path)
        ok(st2["mods"]["FlowWorks"]["form_repairs"][0]["state"] == "running" and len(world["whole_sends"]) == 1,
           "queued form repair waits without second send")

        # Handed back never_started -> resets form repair to owed so next tick retries with no try spent
        world["whole_lane"][item_rep] = {
            "state": "whole_returned", "direct": True, "whole": True, "outcome": "error",
            "never_started": True, "why": "handed back before pickup", "ended": CLOCK + 90,
            "request": {"provider": "gemini"},
        }
        world["send_mode"] = "sent"
        run_tick(apply=True, at=120)
        st3 = MD.read_state(st_path)
        rep3 = st3["mods"]["FlowWorks"]["form_repairs"][0]
        ok(len(world["whole_sends"]) == 2 and rep3["state"] == "running"
           and str(rep3.get("unit", "")).startswith("rm-gemini-job-"),
           "never_started form repair resets to owed and resends on Gemini (sends=%d rep=%r)"
           % (len(world["whole_sends"]), rep3))

        # Finished whole job -> repair_sync marks it done with landing=True
        world["whole_lane"][item_rep]["state"] = "whole_returned"
        world["whole_lane"][item_rep]["outcome"] = "done"
        world["whole_lane"][item_rep]["ended"] = CLOCK + 200
        ended = MD.repair_sync(st3, CLOCK + 210, fx)
        ok(len(ended) == 1 and st3["mods"]["FlowWorks"]["form_repairs"][0]["state"] == "done"
           and st3["mods"]["FlowWorks"]["form_repairs"][0].get("landing") is True,
           "finished Gemini form repair syncs to done with landing=True (ended=%r rep=%r)"
           % (ended, st3["mods"]["FlowWorks"]["form_repairs"][0]))

        # Fault-loop repair on Gemini: void leaves fault count untouched; done appends auto_cleared
        st_flt = {"mods": {"FlowWorks": {
            "fault_repairs": [{"at": CLOCK + 215, "unit": "rm-gemini-job-fault01", "item": "RIMMANDRAKE_REPAIR_FLOWWORKS_FAULT_LOOP_AT_THE_GATE",
                               "state": "running", "n": 3, "whole_job": True, "provider": "gemini"}]
        }}}
        world["whole_lane"]["RIMMANDRAKE_REPAIR_FLOWWORKS_FAULT_LOOP_AT_THE_GATE"] = {
            "state": "whole_returned", "direct": True, "whole": True, "outcome": "void",
            "why": "machine rebooted", "ended": CLOCK + 216, "request": {"provider": "gemini"},
        }
        MD.repair_sync(st_flt, CLOCK + 217, fx)
        ok(st_flt["mods"]["FlowWorks"]["fault_repairs"][0]["state"] == "void"
           and not st_flt["mods"]["FlowWorks"].get("auto_cleared"),
           "voided Gemini fault repair marks state=void and does not reset auto_cleared")
        st_flt["mods"]["FlowWorks"]["fault_repairs"].append(
            {"at": CLOCK + 218, "unit": "rm-gemini-job-fault02", "item": "RIMMANDRAKE_REPAIR_FLOWWORKS_FAULT_LOOP_AT_THE_GATE_TWO",
             "state": "running", "n": 3, "whole_job": True, "provider": "gemini"})
        world["whole_lane"]["RIMMANDRAKE_REPAIR_FLOWWORKS_FAULT_LOOP_AT_THE_GATE_TWO"] = {
            "state": "whole_returned", "direct": True, "whole": True, "outcome": "done",
            "ended": CLOCK + 219, "request": {"provider": "gemini"},
        }
        MD.repair_sync(st_flt, CLOCK + 220, fx)
        ok(st_flt["mods"]["FlowWorks"]["fault_repairs"][1]["state"] == "done"
           and bool(st_flt["mods"]["FlowWorks"].get("auto_cleared")),
           "finished Gemini fault repair marks state=done and appends auto_cleared")

        # Unset -> Claude Opus repair launch
        S.set_values({"mod_pipeline.steward_provider": None}, "unset repair provider", p=db)
        st_off = {"mods": {"FlowWorks": {}}}
        FF.owe_repair(st_off["mods"]["FlowWorks"], "REFUSED (form): another\nREPAIR: fix", "FlowWorks launch", CLOCK + 220)
        MD._write(st_path, st_off)
        world["whole_sends"].clear()
        world["brief_launches"].clear()
        run_tick(apply=True, at=230)
        ok(len(world["brief_launches"]) == 1 and world["brief_launches"][0]["model"] == "opus"
           and len(world["whole_sends"]) == 0,
           "unset steward_provider keeps Claude Opus form repair launch")
    finally:
        cleanup_env(root, saved)


def t_whole_job_steward_live_queued_and_end_lifecycle():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.steward_provider": "gemini"}, "test lifecycle", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog)
        world["override_facts"]["FlowWorks"] = {
            "stage": "offline_build", "owed": "hand step", "hand_steps": ["confirm_something"],
            "observed": {"confirm_something": "needs steward"}, "refused_ids": [], "refused": 0,
        }

        # Tick 1: queued for room (unit=None)
        world["send_mode"] = "queued"
        rd1 = run_tick(apply=True, at=0)
        item = world["whole_sends"][0]["item"]
        ok(rd1["mods"]["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 1,
           "tick 1 queues steward whole job")

        # Tick 2: still queued -> whole_job_queued (named waits_on), NOT steward_spent, 0 Claude launches
        rd2 = run_tick(apply=True, at=60)
        row2 = rd2["mods"]["FlowWorks"]
        ok(row2["decision"] == "whole_job_queued" and row2["klass"] == "wait" and bool(row2.get("waits_on"))
           and len(world["whole_sends"]) == 1 and len(world["brief_launches"]) == 0,
           "queued steward waits as whole_job_queued with named waits_on (got %r)" % (row2,))

        # Tick 3: picked up -> live, unit updated on steward book entry
        world["whole_lane"][item].update(state="sent", unit="rm-gemini-job-pickedup01", host="Archmagi")
        rd3 = run_tick(apply=True, at=120)
        st3 = MD.read_state(os.path.join(sd, "state.json"))
        steward_entries = list((st3["mods"]["FlowWorks"].get("steward") or {}).values())
        ok(rd3["mods"]["FlowWorks"]["decision"] == "live"
           and any(e.get("unit") == "rm-gemini-job-pickedup01" for e in steward_entries)
           and len(world["brief_launches"]) == 0,
           "picked-up steward reads live and records unit on steward book (dec=%r book=%r)"
           % (rd3["mods"]["FlowWorks"]["decision"], steward_entries))

        # Tick 4: ended cleanly (done) past settle_s with state unchanged -> steward_spent, NOT Stage 3 builder stop!
        world["whole_lane"][item].update(state="whole_returned", outcome="done", ended=CLOCK + 150)
        rd4 = run_tick(apply=True, at=400)
        st4 = MD.read_state(os.path.join(sd, "state.json"))
        ok(rd4["mods"]["FlowWorks"]["decision"] == "steward_spent"
           and not st4["mods"]["FlowWorks"].get("stopped")
           and len(world["brief_launches"]) == 0 and len(world["whole_sends"]) == 1,
           "ended steward with unchanged state reads steward_spent (no builder stop, no Claude fallback) "
           "(dec=%r stopped=%r)" % (rd4["mods"]["FlowWorks"]["decision"], st4["mods"]["FlowWorks"].get("stopped")))

        # Hand-back never_started retries same item without spending state key
        os.remove(os.path.join(sd, "state.json"))
        world["whole_sends"].clear()
        world["whole_lane"].clear()
        world["send_mode"] = "sent"
        run_tick(apply=True, at=500)
        item2 = world["whole_sends"][0]["item"]
        world["whole_lane"][item2].update(state="whole_returned", outcome="error", never_started=True,
                                          why="handed back", ended=CLOCK + 510)
        rd5 = run_tick(apply=True, at=750)
        ok(rd5["mods"]["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 2
           and world["whole_sends"][1]["item"] == item2 and len(world["brief_launches"]) == 0,
           "never_started steward hand-back retries same item on Gemini (dec=%r sends=%r)"
           % (rd5["mods"]["FlowWorks"]["decision"], [x["item"] for x in world["whole_sends"]]))
    finally:
        cleanup_env(root, saved)


def t_no_signin_and_unreadable_store_never_fall_back_to_claude():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.steward_provider": "gemini"}, "test no signin", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog)
        world["override_facts"]["FlowWorks"] = {
            "stage": "offline_build", "owed": "hand step", "hand_steps": ["confirm_something"],
            "observed": {"confirm_something": "needs steward"}, "refused_ids": [], "refused": 0,
        }
        world["room"] = {
            ("Archmagi", "gemini"): {"why": "Gemini CLI or sign-in marker is missing", "missing_provider": True},
            ("SteveDesktop", "gemini"): {"why": "Gemini CLI or sign-in marker is missing", "missing_provider": True},
        }
        rd = run_tick(apply=True)
        row = rd["mods"]["FlowWorks"]
        clog_text = Path(clog).read_text(encoding="utf-8") if os.path.exists(clog) else ""
        ok(row["decision"] == "provider_unavailable"
           and len(world["filed"]) == 0 and len(world["whole_sends"]) == 0 and len(world["brief_launches"]) == 0
           and MD.PROVIDER_STOP_HEAD in clog_text,
           "missing sign-in stops without filing/Claude fallback and posts Conductor line (dec=%r log=%r)"
           % (row["decision"], clog_text[:120]))

        # Unreadable whole-job state -> blind, 0 launches
        world["room"] = {("Archmagi", "gemini"): {"load": 1.0, "cores": 14, "why": None}}
        world["whole_unread"] = "state.json corrupted"
        rd_bl = run_tick(apply=True, at=60)
        ok(rd_bl["mods"]["FlowWorks"]["decision"] == "blind"
           and len(world["brief_launches"]) == 0 and len(world["whole_sends"]) == 0,
           "unreadable whole-job state reads blind and launches nothing (dec=%r)"
           % (rd_bl["mods"]["FlowWorks"]["decision"],))

        # Unreadable control.db -> COULD NOT LOOK holds advancing mods, never falls back to Claude
        world["whole_unread"] = None
        bad_db = os.path.join(root, "corrupt.db")
        with open(bad_db, "wb") as f:
            f.write(b"not a sqlite database")
        ans = MD.read_steward_provider(p=bad_db)
        ok(not ans.ok and ans.kind == "could_not_look",
           "unreadable control.db returns COULD NOT LOOK from read_steward_provider (got %r)" % (ans,))
        orig_read = MD.read_steward_provider
        with patch.object(MD, "read_steward_provider", side_effect=lambda: orig_read(p=bad_db)):
            rd_bad = run_tick(apply=True, at=120)
        ok(rd_bad["mods"]["FlowWorks"]["klass"] == "held"
           and "steward_provider" in rd_bad["mods"]["FlowWorks"]["why"]
           and len(world["brief_launches"]) == 0,
           "unreadable steward_provider holds advancing mod rather than falling back to Claude (got %r)"
           % (rd_bad["mods"]["FlowWorks"],))
    finally:
        cleanup_env(root, saved)


def t_blind_judge_and_ingame_driver_unchanged_by_steward_provider():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.steward_provider": "gemini"}, "test judging unchanged", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog)
        base["blind_enabled"] = True
        base["ingame_enabled"] = True

        # Blind challenge (Stage 4/5) stays Claude
        world["override_facts"]["FlowWorks"] = {
            "stage": "blind_challenge", "version": "0.1.0", "cycle": 1, "visit_first": 1, "owed": "cycle",
            "exit": {"state": "not run", "why": [], "record": "version/blind/cycle_1"},
            "refused_ids": [], "refused": 0,
        }
        rd_b = run_tick(apply=True)
        ok(rd_b["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["claude_launches"]) == 1 and len(world["whole_sends"]) == 0,
           "blind challenge judge stays Claude under steward_provider=gemini (claude=%d whole=%d)"
           % (len(world["claude_launches"]), len(world["whole_sends"])))

        # In-game acceptance (Stage 6) stays Claude
        os.remove(os.path.join(sd, "state.json"))
        world["claude_launches"].clear()
        world["override_facts"]["FlowWorks"] = {
            "stage": "in_game", "version": "0.1.0", "visit": 1, "owed": "run",
            "exit": {"state": "not run", "why": [], "record": "version/in_game/visit_1"},
            "refused_ids": [], "refused": 0,
        }
        rd_g = run_tick(apply=True, at=60)
        ok(rd_g["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["claude_launches"]) == 1 and len(world["whole_sends"]) == 0,
           "in-game acceptance driver stays Claude under steward_provider=gemini (claude=%d whole=%d)"
           % (len(world["claude_launches"]), len(world["whole_sends"])))
    finally:
        cleanup_env(root, saved)


def t_per_mod_map_and_visibility_name_steward_provider():
    root, db, sd, clog, saved = make_env()
    try:
        cfg_map = {"steward_provider": {"default": "gemini", "Pyrelands": "claude", "Ignition": "codex"}}
        ok(MD.steward_provider(cfg_map, "FlowWorks") == "gemini"
           and MD.steward_provider(cfg_map, "Pyrelands") == "claude"
           and MD.steward_provider(cfg_map, "Ignition") == "codex",
           "steward_provider resolves per-mod map with default fallback")
        ok(MD.steward_provider({}, "FlowWorks") == "claude"
           and MD.steward_provider({"steward_provider": None}, "FlowWorks") == "claude",
           "steward_provider defaults to claude when unset")
        bad_raised = False
        try:
            MD.steward_provider({"steward_provider": "bogus"}, "FlowWorks")
        except ValueError:
            bad_raised = True
        ok(bad_raised, "steward_provider raises ValueError on unknown provider string")

        S.set_values({"mod_pipeline.steward_provider": "gemini"}, "test visibility", p=db)
        why_line = C.why("FlowWorks", p=db, now=CLOCK)
        ok("steward provider: gemini" in why_line.lower(),
           "./pipe why <Mod> names steward provider: gemini (got %r)" % (why_line,))

        # Stale runner code warning when live dispatch clone predates STEWARD_PROVIDER_SETTING
        fake_disp = Path(root) / "fake_dispatch"
        (fake_disp / "src" / "RimMandrake" / "rimflow").mkdir(parents=True)
        (fake_disp / "src" / "RimMandrake" / "rimflow" / "maturation_dispatch.py").write_text(
            "# old code without steward provider\n", encoding="utf-8")
        with patch.object(C, "is_live", return_value=True), \
             patch.object(C, "DISPATCH_ROOT", str(fake_disp)):
            why_stale = C.why("FlowWorks", p=db, now=CLOCK)
        ok("not active on live tick" in why_stale.lower() and "steward_provider" in why_stale.lower(),
           "./pipe why warns when live dispatch clone predates steward_provider (got %r)" % (why_stale,))

        # Maturation page shows steward provider
        g = MN.gather(root, live=False)
        d_stub = dict(g, needs={"pipeline": ["Slots: 1 live of max_live 4 (1 Claude)"]})
        pline = MN.pipeline_line(d_stub)
        ok(g.get("steward_provider") == "gemini" and "steward/repair provider: gemini" in pline.lower()
           and any(m.get("steward_provider") == "gemini" for m in g.get("mods") or []),
           "maturation_now gather and pipeline_line include steward_provider=gemini (got %r / %r)"
           % (g.get("steward_provider"), pline))
    finally:
        cleanup_env(root, saved)


def main():
    for provider in ("gemini", "codex"):
        t_steward_setting_gemini_plans_and_sends_whole_job_no_claude(provider)
    t_route_back_and_open_set_fix_go_to_gemini()
    t_offline_fixer_goes_to_gemini_live_and_pilot_stay_claude()
    t_offline_holder_goes_to_gemini_resuming_or_live_holder_stays_claude()
    t_form_and_fault_repair_runs_go_to_gemini_and_sync()
    t_whole_job_steward_live_queued_and_end_lifecycle()
    t_no_signin_and_unreadable_store_never_fall_back_to_claude()
    t_blind_judge_and_ingame_driver_unchanged_by_steward_provider()
    t_per_mod_map_and_visibility_name_steward_provider()
    if FAILS:
        print("FAIL (%d): %s" % (len(FAILS), "; ".join(FAILS)))
        return 1
    print("PASS selftest_tick_steward_provider (all 9 promises)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
