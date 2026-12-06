#!/usr/bin/env python3
"""selftest_mod_build_provider.py: Stage 3 offline build provider (`mod_pipeline.build_provider`) promises.

Page: design/specs/2026-12-06-mod-build-provider/boundary.md
Item: RIMMANDRAKE_BUILD_TICK_SENDS_MOD_BUILDS_TO_GEMINI_BY_ONE_SETTING
"""
import json
import os
import shutil
import subprocess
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
import maturation as M  # noqa: E402
import maturation_dispatch as MD  # noqa: E402
import maturation_now as MN  # noqa: E402
import model  # noqa: E402
import selftest_maturation as SM  # noqa: E402
import selftest_maturation_dispatch as SMD  # noqa: E402

CLOCK = SMD.CLOCK
FAILS = []


def ok(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


def make_env():
    """Create an isolated temp tree, control.db, dispatch state dir, and conductor log."""
    root = tempfile.mkdtemp(prefix="mod_build_provider_")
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
    os.makedirs(sd, exist_ok=True)
    os.makedirs(dstate, exist_ok=True)
    os.makedirs(bdir, exist_ok=True)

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


def make_harness(root, sd, clog, *, mods=("FlowWorks",), autonomy=False):
    base = dict(MD.load_cfg(), advancing=list(mods), max_live=4,
                stage_ceiling_tokens=SMD.FIXTURE_CEILING, **SMD.FIXTURE_NUMBERS)
    # Remove any direct build_provider override so tick reads fresh from control.db unless overridden.
    base.pop("build_provider", None)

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
        "whole_sends": [],
        "filed": [],
        "send_mode": "sent",  # "sent" | "queued" | "refused"
        "send_why": "Archmagi has room",
        "override_stage": {},
        "override_refused": {},
    }

    def facts():
        out = {}
        for mod in base["advancing"]:
            f = M.build_facts(root, mod)
            if mod in world["override_stage"]:
                f.update(world["override_stage"][mod])
            if mod in world["override_refused"]:
                ov = world["override_refused"][mod]
                f.update(ov)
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
        unit = "rm-detached-bench-fake-%d" % n
        world["claude_launches"].append({"mod": mod, "cap": cap, "item": item, "kw": kw, "unit": unit})
        return 0, "DETACHED " + unit, unit

    def do_whole_send(item, provider, brief="", host=None, sandbox=None, model=None):
        n = len(world["whole_sends"]) + 1
        world["whole_sends"].append({"item": item, "provider": provider, "brief": brief, "host": host})
        mode = world["send_mode"]
        if mode == "refused":
            return {"item": item, "decision": "refused", "why": world["send_why"]}
        if mode == "queued":
            world["whole_lane"][item] = {
                "state": "queued", "direct": True, "whole": True,
                "request": {"provider": provider, "brief": brief},
                "why": world["send_why"], "at": CLOCK, "queued_at": CLOCK,
            }
            return {"item": item, "decision": "queued", "why": "queued, starts when a permitted machine has room. " + world["send_why"],
                    "host": None, "attempt": None, "unit": None}
        unit = "rm-%s-job-%032x" % (provider, n)
        attempt = "%s-%032x" % (item, n)
        world["whole_lane"][item] = {
            "state": "sent", "direct": True, "whole": True, "unit": unit, "attempt": attempt,
            "host": "Archmagi", "request": {"provider": provider, "brief": brief},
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
        "autonomy": autonomy,
        "convergence": SMD.no_convergence,
        "repair_launch": SMD.REPAIRED_IN_PLACE,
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
        "whole_send": do_whole_send,
        "whole_state": whole_state,
        "whole_room": whole_room,
        "host_switch": lambda host: None,
        "bridge": SMD.FREE_BRIDGE,
    }

    def run_tick(apply=True, at=0, cfg=None):
        return MD.tick(root, base if cfg is None else cfg, apply, fx=fx, now=CLOCK + at, page=False)

    return base, world, fx, run_tick


def t_setting_gemini_sends_whole_job_no_claude_launch():
    root, db, sd, clog, saved = make_env()
    try:
        # Setting via control store (`./pipe set mod_pipeline.build_provider gemini`)
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "test gemini build provider", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog)
        # Even when Claude's account gate is held and Claude is draining, Gemini builds still send!
        world["account"] = (False, "Claude account held for test")
        world["drain"] = "Claude account draining for test"

        rd = run_tick(apply=True, at=0)
        row = rd["mods"]["FlowWorks"]
        ok(len(world["whole_sends"]) == 1 and len(world["claude_launches"]) == 0,
           "setting gemini gives 1 whole-job send and 0 Claude launches (whole=%d claude=%d dec=%s)"
           % (len(world["whole_sends"]), len(world["claude_launches"]), row.get("decision")))
        ok(row.get("decision") == "launched",
           "FlowWorks decision is launched (got %r)" % row.get("decision"))
        ok(len(world["filed"]) == 1 and world["filed"][0]["provider"] == "gemini"
           and world["filed"][0]["item"].startswith("RIMMANDRAKE_AUTOBUILD_FLOWWORKS_"),
           "AUTOBUILD ticket filed with provider=gemini (got %r)" % (world["filed"][0] if world["filed"] else None))
        expected_brief, _ = M.brief_text(root, "FlowWorks", bars=row.get("batch"))
        sent = world["whole_sends"][0]
        ok(sent["provider"] == "gemini" and sent["item"] == world["filed"][0]["item"]
           and "# Offline build (Stage 3): FlowWorks" in sent["brief"]
           and sent["brief"].splitlines()[:2] == expected_brief.splitlines()[:2],
           "whole-job send uses maturation.py brief <Mod> for gemini")

        # Codex works the same way via the same setting
        S.set_values({"mod_pipeline.build_provider": "codex"}, "test codex build provider", p=db)
        shutil.rmtree(sd, ignore_errors=True)
        os.makedirs(sd, exist_ok=True)
        base2, world2, fx2, run_tick2 = make_harness(root, sd, clog)
        rd2 = run_tick2(apply=True, at=10)
        ok(len(world2["whole_sends"]) == 1 and world2["whole_sends"][0]["provider"] == "codex"
           and len(world2["claude_launches"]) == 0
           and world2["filed"][0]["provider"] == "codex",
           "setting codex sends 1 codex whole job and 0 Claude launches (dec=%s)"
           % rd2["mods"]["FlowWorks"].get("decision"))

        # Verify model.py spawn accepts provider field and folds it onto Item.provider
        w = model.replay([
            {"ts": "2026-12-06T00:00:00Z", "seat": "BENCH", "event": "file",
             "id": MD.ITEM, "for": "BENCH", "title": "parent", "kind": "task"},
            {"ts": "2026-12-06T00:01:00Z", "seat": "RUNNER", "event": "spawn",
             "from": MD.ITEM, "for": "BENCH", "name": "RIMMANDRAKE_AUTOBUILD_FLOWWORKS_TEST_PROVIDER",
             "title": "test", "needs": "offline", "provider": "gemini"},
        ], strict=True)
        ok(w.items["RIMMANDRAKE_AUTOBUILD_FLOWWORKS_TEST_PROVIDER"].provider == "gemini",
           "rimflow spawn event records provider on the spawned item")
    finally:
        cleanup_env(root, saved)


def t_setting_unset_or_claude_keeps_claude_launch():
    root, db, sd, clog, saved = make_env()
    try:
        # Unset (null from fixture seed) -> today's Claude launch
        ok(S.setting("mod_pipeline.build_provider", p=db) is None,
           "fixture control store seeds mod_pipeline.build_provider as null (unset)")
        base, world, fx, run_tick = make_harness(root, sd, clog)
        rd = run_tick(apply=True, at=0)
        ok(len(world["claude_launches"]) == 1 and len(world["whole_sends"]) == 0
           and rd["mods"]["FlowWorks"].get("decision") == "launched",
           "setting unset gives today's Claude launch and 0 whole-job sends (claude=%d whole=%d)"
           % (len(world["claude_launches"]), len(world["whole_sends"])))

        # Explicit "claude" -> today's Claude launch
        S.set_values({"mod_pipeline.build_provider": "claude"}, "explicit claude", p=db)
        shutil.rmtree(sd, ignore_errors=True)
        os.makedirs(sd, exist_ok=True)
        base2, world2, fx2, run_tick2 = make_harness(root, sd, clog)
        rd2 = run_tick2(apply=True, at=10)
        ok(len(world2["claude_launches"]) == 1 and len(world2["whole_sends"]) == 0
           and rd2["mods"]["FlowWorks"].get("decision") == "launched",
           "setting claude gives today's Claude launch and 0 whole-job sends")

        # Unmigrated store (no mod_pipeline.build_provider row yet) -> unset -> claude launch and valid pipe why
        unmig = os.path.join(root, "unmigrated.db")
        C.init(unmig, seed_settings=False, seed_owner_holds=False)
        ans_unmig = MD.read_build_provider(p=unmig)
        ok(ans_unmig.ok and ans_unmig.kind == "empty",
           "unmigrated store reads PR.empty() from read_build_provider (got %r)" % (ans_unmig,))
        why_unmig = C.why("FlowWorks", p=unmig, now=CLOCK)
        ok("build provider: claude" in why_unmig.lower(),
           "./pipe why <Mod> on unmigrated store names claude cleanly (got %r)" % why_unmig)
    finally:
        cleanup_env(root, saved)


def t_whole_job_live_and_queued_wait_without_fallback():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "test queued and live wait", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog, autonomy=False)
        # First send queues for room (high load on hosts, but Archmagi has sign-in)
        world["room"][("Archmagi", "gemini")] = {"load": 25.0, "cores": 14, "why": "load 25.0 > 14.0"}
        world["room"][("SteveDesktop", "gemini")] = {"load": 20.0, "cores": 8, "why": "load 20.0 > 8.0"}
        world["send_mode"] = "queued"
        world["send_why"] = "Archmagi: load 25.0 > 14.0; SteveDesktop: load 20.0 > 8.0"

        rd1 = run_tick(apply=True, at=0)
        ok(len(world["whole_sends"]) == 1 and len(world["claude_launches"]) == 0,
           "tick 1 sends one queued whole job and no Claude builder")

        # Tick 2: still queued -> waits as whole_job_queued, no second send, no Claude fallback
        rd2 = run_tick(apply=True, at=60)
        row2 = rd2["mods"]["FlowWorks"]
        ok(row2.get("decision") == "whole_job_queued" and row2.get("klass") == "wait"
           and len(world["whole_sends"]) == 1 and len(world["claude_launches"]) == 0,
           "tick 2 stays queued without second send or Claude fallback (dec=%r klass=%r)"
           % (row2.get("decision"), row2.get("klass")))

        # Tick 3: picked up and running -> tick reads whole job as live run on the mod
        item = world["whole_sends"][0]["item"]
        unit = "rm-gemini-job-%032x" % 99
        world["whole_lane"][item].update(state="sent", unit=unit, host="Archmagi", attempt=item + "-0001")
        rd3 = run_tick(apply=True, at=120)
        row3 = rd3["mods"]["FlowWorks"]
        ok(row3.get("decision") == "live" and unit in (row3.get("live") or [])
           and len(world["whole_sends"]) == 1 and len(world["claude_launches"]) == 0,
           "tick 3 reads live whole job on the mod and launches nothing else (dec=%r live=%r)"
           % (row3.get("decision"), row3.get("live")))
    finally:
        cleanup_env(root, saved)


def t_whole_job_end_is_read_like_claude_builder():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "test whole job end reading", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog)

        # Tick 1: launch whole job
        rd1 = run_tick(apply=True, at=0)
        item = world["whole_sends"][0]["item"]
        unit = world["whole_lane"][item]["unit"]

        # Tick 2: job is live
        rd2 = run_tick(apply=True, at=60)
        ok(rd2["mods"]["FlowWorks"]["decision"] == "live", "whole job observed live before end")

        # Tick 3: job ended cleanly 30s ago (< settle_s=180) -> settling!
        world["whole_lane"][item].update(state="whole_returned", outcome="done", ended=CLOCK + 100, why="finished")
        rd3 = run_tick(apply=True, at=130)
        ok(rd3["mods"]["FlowWorks"]["decision"] == "settling" and len(world["whole_sends"]) == 1,
           "just-ended whole job waits through settle_s (dec=%r)" % rd3["mods"]["FlowWorks"].get("decision"))

        # Tick 4: after settle_s, with NO progress (same refused bars) -> stops like Claude builder, no Claude launch
        rd4 = run_tick(apply=True, at=400)
        row4 = rd4["mods"]["FlowWorks"]
        ok(row4.get("decision") == "stopped" and len(world["claude_launches"]) == 0 and len(world["whole_sends"]) == 1,
           "clean whole-job end with no progress stops mod without Claude fallback (dec=%r why=%r)"
           % (row4.get("decision"), row4.get("why")))

        # Tick 5: if bars drop (progress!), stop lifts and next batch sends to Gemini
        cur = M.build_facts(root, "FlowWorks")
        fewer = list(cur["refused_bars"])[:-1]
        world["override_refused"]["FlowWorks"] = {"refused_bars": fewer, "owed": "build"}
        rd5 = run_tick(apply=True, at=500)
        ok(rd5["mods"]["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 2
           and len(world["claude_launches"]) == 0,
           "progress lifts stop and sends next batch to gemini (dec=%r sends=%d claude=%d)"
           % (rd5["mods"]["FlowWorks"].get("decision"), len(world["whole_sends"]), len(world["claude_launches"])))
    finally:
        cleanup_env(root, saved)


def t_two_whole_job_failures_stop_and_post_conductor():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "test two failures stop", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog, autonomy=False)

        # Tick 1: first send
        rd1 = run_tick(apply=True, at=0)
        item = world["whole_sends"][0]["item"]
        ok(len(world["whole_sends"]) == 1, "first attempt sent on %s" % item)

        # Tick 2: first attempt fails (outcome="error") and settles
        world["whole_lane"][item].update(state="whole_returned", outcome="error", ended=CLOCK + 30,
                                         why="gemini exited 1")
        rd2 = run_tick(apply=True, at=300)
        ok(len(world["whole_sends"]) == 2 and world["whole_sends"][1]["item"] == item
           and len(world["claude_launches"]) == 0 and rd2["mods"]["FlowWorks"]["decision"] == "launched",
           "first failure retries the SAME ticket once without Claude fallback (sends=%d same=%s dec=%r)"
           % (len(world["whole_sends"]),
              len(world["whole_sends"]) >= 2 and world["whole_sends"][1]["item"] == item,
              rd2["mods"]["FlowWorks"].get("decision")))

        # Tick 3: second attempt fails on the SAME ticket -> stops, posts for Conductor, named on pipe why, no Claude!
        world["whole_lane"][item].update(state="whole_returned", outcome="error", ended=CLOCK + 350,
                                         why="gemini exited 1 again")
        rd3 = run_tick(apply=True, at=650)
        row3 = rd3["mods"]["FlowWorks"]
        ok(row3.get("decision") == "stopped" and len(world["whole_sends"]) == 2 and len(world["claude_launches"]) == 0,
           "second failure on same ticket stops mod and starts no Claude builder (dec=%r)" % row3.get("decision"))
        ok(any("FlowWorks" in x and "gemini" in x.lower() and item in x and "2" in x
               for x in rd3.get("needs_conductor") or []),
           "second failure posts Needs Conductor entry naming mod, provider, ticket and count (got %r)"
           % (rd3.get("needs_conductor"),))
        clog_text = Path(clog).read_text(encoding="utf-8") if os.path.isfile(clog) else ""
        ok("FlowWorks" in clog_text and "gemini" in clog_text.lower() and item in clog_text,
           "second failure posts to the Conductor log")
        why_line = C.why("FlowWorks", p=db, now=CLOCK + 660)
        ok("gemini" in why_line.lower() and item in why_line and "failed 2" in why_line.lower(),
           "./pipe why FlowWorks names the 2x whole-job failure (got %r)" % why_line)
    finally:
        cleanup_env(root, saved)


def t_no_room_and_no_signin_stops_and_posts_conductor():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "test no signin stop", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog)
        world["room"][("Archmagi", "gemini")] = {"why": "Gemini CLI or sign-in marker is missing", "missing_provider": True}
        world["room"][("SteveDesktop", "gemini")] = {"why": "Gemini CLI or sign-in marker is missing", "missing_provider": True}

        rd = run_tick(apply=True, at=0)
        row = rd["mods"]["FlowWorks"]
        ok(row.get("decision") == "provider_unavailable"
           and len(world["whole_sends"]) == 0 and len(world["claude_launches"]) == 0 and len(world["filed"]) == 0,
           "no room and no sign-in on any permitted host files and starts nothing (dec=%r whole=%d claude=%d filed=%d)"
           % (row.get("decision"), len(world["whole_sends"]), len(world["claude_launches"]), len(world["filed"])))
        ok(any("FlowWorks" in x and "gemini" in x.lower() and "sign-in" in x.lower()
               for x in rd.get("needs_conductor") or []),
           "no sign-in posts Needs Conductor entry naming mod and provider (got %r)" % (rd.get("needs_conductor"),))
        clog_text = Path(clog).read_text(encoding="utf-8") if os.path.isfile(clog) else ""
        ok("FlowWorks" in clog_text and "gemini" in clog_text.lower() and "sign-in" in clog_text.lower(),
           "no sign-in posts to Conductor log")
        why_line = C.why("FlowWorks", p=db, now=CLOCK + 10)
        ok("gemini" in why_line.lower() and "sign-in" in why_line.lower(),
           "./pipe why FlowWorks names the missing sign-in (got %r)" % why_line)
    finally:
        cleanup_env(root, saved)


def t_judging_stages_unchanged_by_build_provider():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "test judging stages unchanged", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog, mods=("Pyrelands",))
        # Stage 4/5 blind challenge still launches Claude judge, NOT a whole job
        world["override_stage"]["Pyrelands"] = {
            "stage": "blind_challenge", "owed": "cycle", "cycle": 1, "visit_id": "v1", "visit_first": 1,
            "opened": "2026-11-14T20:00:00Z", "total": 0, "blind_runs": [], "blind_live": [],
            "certificate": {"ok": True, "rows": []}, "refused_bars": [], "other_refusals": [],
        }
        rd_blind = run_tick(apply=True, at=0)
        ok(len(world["claude_launches"]) == 1 and len(world["whole_sends"]) == 0
           and rd_blind["mods"]["Pyrelands"].get("decision") == "launched",
           "blind_challenge still launches Claude judge with build_provider=gemini (claude=%d whole=%d dec=%r)"
           % (len(world["claude_launches"]), len(world["whole_sends"]), rd_blind["mods"]["Pyrelands"].get("decision")))

        # Stage 6 in_game still launches Claude live driver, NOT a whole job
        shutil.rmtree(sd, ignore_errors=True)
        os.makedirs(sd, exist_ok=True)
        base2, world2, fx2, run_tick2 = make_harness(root, sd, clog, mods=("Pyrelands",))
        world2["override_stage"]["Pyrelands"] = {
            "stage": "in_game", "owed": "run", "visit": 1, "visit_id": "v1",
            "opened": "2026-11-14T20:00:00Z", "ingame_runs": [], "ingame_live": [], "ingame_games": {},
            "share_live": [], "ingame_live_other": [], "checks": ["c1"], "to_run": ["c1"],
            "full_list": [], "testq": [], "certificate": {"ok": True, "rows": []},
            "refused_bars": [], "other_refusals": [],
        }
        rd_ig = run_tick2(apply=True, at=10)
        ok(len(world2["claude_launches"]) == 1 and len(world2["whole_sends"]) == 0
           and rd_ig["mods"]["Pyrelands"].get("decision") == "launched",
           "in_game still launches Claude driver with build_provider=gemini (claude=%d whole=%d dec=%r)"
           % (len(world2["claude_launches"]), len(world2["whole_sends"]), rd_ig["mods"]["Pyrelands"].get("decision")))
    finally:
        cleanup_env(root, saved)


def t_pipe_why_and_maturation_page_name_build_provider():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "test visibility", p=db)
        why_line = C.why("FlowWorks", p=db, now=CLOCK)
        ok("build provider: gemini" in why_line.lower(),
           "./pipe why <Mod> names the Stage 3 build provider (got %r)" % why_line)

        S.set_values({"mod_pipeline.build_provider": None}, "test default visibility", p=db)
        why_claude = C.why("FlowWorks", p=db, now=CLOCK)
        ok("build provider: claude" in why_claude.lower(),
           "./pipe why <Mod> names claude when unset (got %r)" % why_claude)

        # Maturation page: pipeline_line and card name the build provider, and runs_for_mods places whole-job runs
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "test page visibility", p=db)
        d_stub = {
            "needs": {"pipeline": ["Slots: 1 live of max_live 4 (1 Claude)"]},
            "mods": [],
            "build_provider": "gemini",
        }
        pline = MN.pipeline_line(d_stub)
        ok("build provider: gemini" in pline.lower(),
           "Maturation page pipeline_line names the Stage 3 build provider (got %r)" % pline)

        placed = MN.runs_for_mods(
            ["FlowWorks"],
            [{"unit": "rm-gemini-job-abcd1234", "item": "RIMMANDRAKE_AUTOBUILD_FLOWWORKS_SEVEN_BARS_LEFT",
              "model": "gemini", "provider": "Gemini", "at": CLOCK - 60, "status": "running", "live_state": "running",
              "env": {"RM_CONTROL_MOD": "FlowWorks", "RM_CONTROL_STAGE": "offline_build"}}],
            [], {"FlowWorks": {}}, CLOCK,
        )
        ok(len(placed["FlowWorks"]) == 1 and placed["FlowWorks"][0]["live"]
           and placed["FlowWorks"][0]["unit"] == "rm-gemini-job-abcd1234",
           "Maturation page runs_for_mods places live whole-job run on FlowWorks")

        m_stub = {
            "name": "FlowWorks", "label": "FlowWorks", "level": "ok", "versionless": False, "held": False,
            "version": "0.1.0", "state": "locked", "scope": "", "column": "3", "at_door": False,
            "status": "helper", "status_what": "at Stage 3", "disagree": [], "his": [], "questions": "",
            "waits_on": "nothing", "next": "NEXT", "stage_text": "Stage 3", "stage_from": "record",
            "designer_step": 1, "designer_step_name": "done", "designer_status": "done", "designer_why": "",
            "bars_total": 10, "bars_met": 3, "judge_rounds": 0, "table": None, "tokens": 0, "estimates": 0,
            "held_statements": 0, "runs": placed["FlowWorks"], "last_move": "today", "last_move_what": "",
            "records": [], "unread": [], "files": [], "boxes": {}, "build_provider": "gemini",
        }
        card_html = MN.card(m_stub)
        ok("Build provider" in card_html and "gemini" in card_html.lower(),
           "Maturation page mod card names the Stage 3 build provider")
    finally:
        cleanup_env(root, saved)


def t_map_by_mod_with_default_resolves_per_mod():
    root, db, sd, clog, saved = make_env()
    try:
        cfg_map = {"build_provider": {"default": "gemini", "Pyrelands": "claude", "Ignition": "codex"}}
        ok(MD.build_provider(cfg_map, "FlowWorks") == "gemini"
           and MD.build_provider(cfg_map, "Pyrelands") == "claude"
           and MD.build_provider(cfg_map, "Ignition") == "codex",
           "build_provider resolves per-mod map with default fallback")
        ok(MD.build_provider({}, "FlowWorks") == "claude"
           and MD.build_provider({"build_provider": None}, "FlowWorks") == "claude",
           "build_provider defaults to claude when unset")

        # Unreadable control store holds every advancing mod (never falls back to Claude)
        bad_db = os.path.join(root, "corrupt.db")
        with open(bad_db, "w", encoding="utf-8") as f:
            f.write("not sqlite")
        mods = ("FlowWorks", "Pyrelands", "ExplosiveKnockback")
        _, world, _, run_tick = make_harness(root, sd, clog, mods=mods)
        read_provider = MD.read_build_provider
        ans = read_provider(p=bad_db)
        ok(not ans.ok and ans.kind == "could_not_look",
           "unreadable control store returns COULD NOT LOOK from read_build_provider (got %r)" % (ans,))

        # Other store readers have their own holds. Keep them healthy to exercise the provider read's hold.
        with patch.object(MD, "read_build_provider", side_effect=lambda: read_provider(p=bad_db)):
            rows = run_tick(apply=True)["mods"]
        ok(all(rows[mod].get("klass") == "held" and "build_provider" in rows[mod].get("why", "")
               for mod in mods),
           "an unreadable provider setting holds every advancing mod")
        ok(not world["claude_launches"] and not world["whole_sends"],
           "an unreadable provider setting starts neither builder")
    finally:
        cleanup_env(root, saved)


def main():
    t_setting_gemini_sends_whole_job_no_claude_launch()
    t_setting_unset_or_claude_keeps_claude_launch()
    t_whole_job_live_and_queued_wait_without_fallback()
    t_whole_job_end_is_read_like_claude_builder()
    t_two_whole_job_failures_stop_and_post_conductor()
    t_no_room_and_no_signin_stops_and_posts_conductor()
    t_judging_stages_unchanged_by_build_provider()
    t_pipe_why_and_maturation_page_name_build_provider()
    t_map_by_mod_with_default_resolves_per_mod()
    print("\n%s (%d failures)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
