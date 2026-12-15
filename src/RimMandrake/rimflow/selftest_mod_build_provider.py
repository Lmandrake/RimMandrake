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
import detached_helper as DH  # noqa: E402
import left_open_continue as LOC  # noqa: E402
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
           and sent["brief"] == expected_brief,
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

        expected_codex_brief, _ = M.brief_text(root, "FlowWorks", bars=rd2["mods"]["FlowWorks"].get("batch"))
        ok(len(world2["whole_sends"]) == 1 and world2["whole_sends"][0]["brief"] == expected_codex_brief,
           "whole-job send uses maturation.py brief <Mod> for codex")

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
        # a queued whole job is a NAMED wait: a row with no waits_on reads "waiting on nothing running" and, past
        # stalled_min, raises maturation.stalled (OPS_MATURATION_MOD_STALLED_KHOT_RRON, 2026-12-06: GimmeSomeSlack and
        # Pyrelands, 16-18 min, a false stall)
        ok(row2.get("waits_on") and "whole job" in str(row2.get("waits_on")),
           "a queued whole job names its wait, so it is no stall (waits_on=%r)" % row2.get("waits_on"))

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
        base, world, fx, run_tick = make_harness(root, sd, clog, autonomy=True)
        # Keep the account open so a mistaken steward launch reaches the brief launcher.
        def unexpected_steward(*args, **kwargs):
            raise AssertionError("whole-job failure launched a Claude steward")

        fx["launch_brief"] = unexpected_steward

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


def t_work_desktop_hand_back_spends_no_try_and_sends_the_build_again():
    """RIMMANDRAKE_FIX_HANDED_BACK_GEMINI_BUILD_STILL_READS_LIVE: the send names the mod (so the route never offers the
    build to the Work Desktop), and a whole job that a machine handed back before pickup (never_started) is read as
    ended and sent again with no try spent: measured 2026-12-06, the Work Desktop hand-back of the UtilityCreatures
    build counted as 1 of WHOLE_JOB_MAX_FAILS, so one more hand-back would have stopped the mod."""
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "test hand-back retry", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog, autonomy=False)
        run_tick(apply=True, at=0)
        ok(len(world["whole_sends"]) == 1 and world["whole_sends"][0]["build_mod"] == "FlowWorks",
           "the Stage 3 whole-job send names its mod (got %r)" % ([x["build_mod"] for x in world["whole_sends"]],))
        item = world["whole_sends"][0]["item"]
        at = 0
        for n in (2, 3):
            world["whole_lane"][item].update(state="whole_returned", outcome="void", never_started=True,
                                             ended=CLOCK + at + 30, host="Work Desktop", why="asks for a live game")
            at += 350
            row = run_tick(apply=True, at=at)["mods"]["FlowWorks"]
            ok(row.get("decision") == "launched" and len(world["whole_sends"]) == n
               and world["whole_sends"][-1]["item"] == item and len(world["claude_launches"]) == 0,
               "hand-back %d is read as ended and the same build is sent again, no try spent (dec=%r why=%r sends=%d)"
               % (n - 1, row.get("decision"), row.get("why"), len(world["whole_sends"])))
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


def t_ignition_one_bars_launch_paths_obey_build_provider():
    """Replay the 2026-12-06 04:38-04:42 AM PST Ignition 1-bar failure path and every Stage 3 builder launch path
    under mod_pipeline.build_provider = gemini: 0 Claude launches, whole-job sends on tick/cert/pilot paths,
    control.admit/condition and left_open_continue refusal of Claude Stage 3 builders, and stale-runner warning in
    ./pipe why Ignition."""
    root, db, sd, clog, saved = make_env()
    try:
        # Clone FlowWorks fixture into isolated Ignition concept dir so Ignition runs offline without live repo reads.
        shutil.copytree(os.path.join(root, "design", "concepts", "FlowWorks"),
                        os.path.join(root, "design", "concepts", "Ignition"))
        os.environ["RM_CONTROL_MODS"] = "FlowWorks,Pyrelands,ExplosiveKnockback,Ignition"
        S.set_values({"mod_pipeline.advancing": ["Ignition", "FlowWorks", "Pyrelands", "ExplosiveKnockback"]},
                     "include Ignition for replay", p=db)

        # 1. Replay ct_000697 (Ignition off) -> ct_000707 (build_provider=gemini) -> ct_000708 (Ignition on) -> tick
        C.switch("mod:Ignition", True, "ct_000697 replay: moving Ignition build to Gemini", p=db, now=CLOCK - 30)
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "ct_000707 replay: build_provider=gemini", p=db)
        C.switch("mod:Ignition", False, "ct_000708 replay: Ignition on after build_provider=gemini", p=db, now=CLOCK)
        base, world, fx, run_tick = make_harness(root, sd, clog, mods=("Ignition",), autonomy=True)
        world["override_refused"]["Ignition"] = {
            "stage": "offline_build", "version": "0.2.0", "owed": "build",
            "refused_bars": ["each_effect_once"], "other_refusals": [], "build_refusals": [],
        }
        world["account"] = (False, "Claude account held during Ignition replay")
        rd = run_tick(apply=True, at=5)
        row = rd["mods"]["Ignition"]
        ok(len(world["whole_sends"]) == 1 and len(world["claude_launches"]) == 0
           and row.get("decision") == "launched"
           and world["filed"][0]["item"] == "RIMMANDRAKE_AUTOBUILD_IGNITION_ONE_BARS_LEFT"
           and world["filed"][0]["provider"] == "gemini",
           "ignition_one_bars tick replay sends 1 gemini whole job and 0 Claude builders (whole=%d claude=%d dec=%r filed=%r)"
           % (len(world["whole_sends"]), len(world["claude_launches"]), row.get("decision"), world["filed"]))

        # 2. Exact rm-detached-bench-rimmandrake-autobuild-ignition-one-bars-1796560795 spec through control.admit,
        # control.condition (mid-tick race), and left_open_continue.gate_why
        ign_rec = {
            "unit": "rm-detached-bench-rimmandrake-autobuild-ignition-one-bars-1796560795",
            "item": "RIMMANDRAKE_AUTOBUILD_IGNITION_ONE_BARS_LEFT",
            "model": "opus", "seat": "BENCH",
            "env": {
                "RM_CONTROL_MOD": "Ignition", "RM_CONTROL_STAGE": "offline_build",
                "RM_MODLEDGER_TOKEN": "18", "RM_MODLEDGER_WRITER": "HOLDER.run-1796560662",
                "RM_REPORT_CARDS": "1",
            },
        }
        ign_spec = DH.control_spec(ign_rec, ign_rec["unit"], ign_rec["item"], ign_rec["model"], ign_rec["seat"])
        adm = C.admit(ign_spec, p=db, now=CLOCK + 10)
        ok(not adm["ok"] and "gemini" in str(adm.get("why") or "").lower(),
           "control.admit refuses Claude Ignition Stage 3 builder when build_provider=gemini (got %r)" % (adm,))

        gname, gwhy = LOC.gate_why(ign_rec, ign_rec["item"], gates={
            "voided": lambda u: False, "held": lambda m: None, "paused": lambda m: None,
            "not_advancing": lambda m: None, "blocked": lambda sp: C.blocked(sp, p=db, now=CLOCK + 11),
        })
        ok(gname == "blocked" and "gemini" in str(gwhy or "").lower(),
           "left_open_continue refuses to continue Claude Stage 3 builder when build_provider=gemini (got %r, %r)"
           % (gname, gwhy))

        # Mid-tick race: admitted while unset, then build_provider flips to gemini before systemd runs condition()
        S.set_values({"mod_pipeline.build_provider": None}, "race test: unset before admit", p=db)
        race_spec = dict(ign_spec, unit="rm-detached-bench-rimmandrake-autobuild-ignition-one-bars-race")
        adm_pre = C.admit(race_spec, p=db, now=CLOCK + 12)
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "race test: gemini before start", p=db)
        cond_rc, cond_line = C.condition(adm_pre["run"], p=db, now=CLOCK + 13)
        ok(adm_pre["ok"] and cond_rc == 1 and "gemini" in cond_line.lower(),
           "control.condition refuses Claude Stage 3 builder if build_provider became gemini after admit (rc=%r line=%r)"
           % (cond_rc, cond_line))

        # Non-builder runs (steward at offline_build, judge at blind_challenge) still pass admission under gemini
        stew_rec = {"unit": "rm-detached-bench-steward-ign", "item": "RIMMANDRAKE_STEWARD_IGNITION_TEST",
                    "model": "opus", "seat": "BENCH",
                    "env": {"RM_CONTROL_MOD": "Ignition", "RM_CONTROL_STAGE": "offline_build",
                            "RM_CONTROL_ROLE": "steward"}}
        stew_adm = C.admit(DH.control_spec(stew_rec, stew_rec["unit"], stew_rec["item"], "opus", "BENCH"),
                           p=db, now=CLOCK + 14)
        judge_rec = {"unit": "rm-detached-bench-judge-ign", "item": "RIMMANDRAKE_BLIND_IGNITION_CYCLE_ONE",
                     "model": "opus", "seat": "BENCH",
                     "env": {"RM_CONTROL_MOD": "Ignition", "RM_CONTROL_STAGE": "blind_challenge"}}
        judge_adm = C.admit(DH.control_spec(judge_rec, judge_rec["unit"], judge_rec["item"], "opus", "BENCH"),
                            p=db, now=CLOCK + 15)
        ok(stew_adm["ok"] and judge_adm["ok"],
           "stewards and judging stages are still admitted with build_provider=gemini (stew=%r judge=%r)"
           % (stew_adm.get("ok"), judge_adm.get("ok")))

        # 3. ./pipe why Ignition flags stale runner clone code overlaid before build_provider (98858597575f)
        stale_clone = os.path.join(root, "stale_dispatch")
        os.makedirs(os.path.join(stale_clone, "src", "RimMandrake", "rimflow"), exist_ok=True)
        os.makedirs(os.path.join(stale_clone, ".git"), exist_ok=True)
        Path(os.path.join(stale_clone, "src", "RimMandrake", "rimflow", "maturation_dispatch.py")).write_text(
            "# old maturation_dispatch without build provider support\n", encoding="utf-8")
        Path(os.path.join(stale_clone, ".git", "rm-verified-overlay.json")).write_text(
            json.dumps({"pointer": "98858597575fa20a7951af5e9697e5f624c5e027"}), encoding="utf-8")
        with patch.object(C, "DISPATCH_ROOT", stale_clone), patch.object(C, "is_live", lambda p=None: True):
            why_stale = C.why("Ignition", p=db, now=CLOCK + 16)
        ok("not active" in why_stale.lower() and "98858597575f" in why_stale,
           "./pipe why Ignition warns when live dispatch clone runs pre-build_provider code (got %r)" % why_stale)

        fresh_clone = os.path.join(root, "fresh_dispatch")
        os.makedirs(os.path.join(fresh_clone, "src", "RimMandrake", "rimflow"), exist_ok=True)
        Path(os.path.join(fresh_clone, "src", "RimMandrake", "rimflow", "maturation_dispatch.py")).write_text(
            'BUILD_PROVIDER_SETTING = "mod_pipeline.build_provider"\n', encoding="utf-8")
        with patch.object(C, "DISPATCH_ROOT", fresh_clone), patch.object(C, "is_live", lambda p=None: True):
            why_fresh = C.why("Ignition", p=db, now=CLOCK + 17)
        ok("build provider: gemini" in why_fresh.lower() and "not active" not in why_fresh.lower(),
           "./pipe why Ignition prints clean build provider when dispatch clone holds it (got %r)" % why_fresh)

        # 4. Stage 3 certificate red decider (cert_red_decide + cert_launch) routes to gemini whole job, 0 Claude
        # (even when Claude's account gate is open, AND also when Claude's account gate is held!)
        shutil.rmtree(sd, ignore_errors=True)
        os.makedirs(sd, exist_ok=True)
        base_c, world_c, fx_c, run_tick_c = make_harness(root, sd, clog, mods=("Ignition",), autonomy=False)
        brief_claude_calls = []
        fx_c["launch_brief"] = lambda *a, **k: (brief_claude_calls.append((a, k)) or (0, "DETACHED fake-cert", "fake-cert"))
        fx_c["pilot"] = lambda r, m: False
        fx_c["ended"] = lambda ids: set()
        world_c["override_refused"]["Ignition"] = {
            "stage": "offline_build", "version": "0.2.0", "owed": "certificate",
            "refused_bars": [], "other_refusals": [], "built": {"ok": True},
            "certificate": {"ok": False, "rows": [
                {"status": "REFUSED", "clause": "green", "test": "T_HANDOFF_CENSUS_OFFLINE",
                 "bar": "each_effect_once"},
            ]},
        }
        rd_c = run_tick_c(apply=True, at=20)
        ok(len(world_c["whole_sends"]) == 1 and len(brief_claude_calls) == 0 and len(world_c["claude_launches"]) == 0
           and rd_c["mods"]["Ignition"].get("decision") == "launched"
           and "T_HANDOFF_CENSUS_OFFLINE" in world_c["whole_sends"][0]["brief"]
           and world_c["filed"][0]["provider"] == "gemini",
           "cert_red_decide/cert_launch sends 1 gemini whole job and 0 Claude builders (whole=%d brief=%d claude=%d dec=%r)"
           % (len(world_c["whole_sends"]), len(brief_claude_calls), len(world_c["claude_launches"]),
              rd_c["mods"]["Ignition"].get("decision")))

        # 5. maturation_dispatch.pilot_launch and maturation.launch_mod at Stage 3 obey build_provider=gemini
        shutil.rmtree(sd, ignore_errors=True)
        os.makedirs(sd, exist_ok=True)
        pilot_claude, pilot_whole = [], []
        pfx = {
            "ready": lambda r, m: (True, "ready"),
            "launch": lambda *a, **k: (pilot_claude.append((a, k)) or (0, "DETACHED fake-pilot", "fake-pilot")),
            "whole_send": lambda item, prov, brief="", **k: (
                pilot_whole.append({"item": item, "provider": prov, "brief": brief})
                or {"item": item, "decision": "queued", "unit": "rm-gemini-job-pilot01", "host": "Archmagi",
                    "attempt": item + "-01", "why": "Archmagi has room"}),
            "whole_room": lambda host, prov: {"load": 1.0, "cores": 14, "why": None},
            "host_switch": lambda host: None,
        }
        with patch.object(MD.modledger, "config", lambda: {"pilot_mods": ["Ignition"]}):
            prc, ptext = MD.pilot_launch(root, base_c, "Ignition", "test pilot_launch under gemini",
                                         item="RIMMANDRAKE_AUTOBUILD_IGNITION_ONE_BARS_LEFT", fx=pfx, now=CLOCK + 30)
        ok(prc == 0 and len(pilot_whole) == 1 and len(pilot_claude) == 0
           and pilot_whole[0]["provider"] == "gemini",
           "pilot_launch at Stage 3 sends 1 gemini whole job and 0 Claude builders (rc=%r whole=%d claude=%d text=%r)"
           % (prc, len(pilot_whole), len(pilot_claude), ptext))

        lmod_calls = []
        lrc, ltext, lunit = M.launch_mod(root, "Ignition", 50.0, "RIMMANDRAKE_AUTOBUILD_IGNITION_ONE_BARS_LEFT",
                                         runner=lambda *a, **k: (lmod_calls.append(a) or subprocess.CompletedProcess(a, 0, "", "")))
        ok(lrc == 2 and lunit is None and len(lmod_calls) == 0 and "gemini" in ltext.lower(),
           "maturation.launch_mod refuses Claude Stage 3 builder when build_provider=gemini (rc=%r unit=%r calls=%d text=%r)"
           % (lrc, lunit, len(lmod_calls), ltext))
    finally:
        cleanup_env(root, saved)


def t_superseded_item_lifts_whole_job_stop():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "test superseded whole-job stop lift", p=db)
        ended_ids = set()
        base, world, fx, run_tick = make_harness(root, sd, clog, autonomy=False)
        fx["ended"] = lambda ids: set(ids) & ended_ids

        # Tick 1 + 2 + 3: drive into a whole_job_failed stop on FlowWorks
        run_tick(apply=True, at=0)
        item = world["whole_sends"][0]["item"]
        world["whole_lane"][item].update(state="whole_returned", outcome="error", ended=CLOCK + 30, why="fail 1")
        run_tick(apply=True, at=300)
        world["whole_lane"][item].update(state="whole_returned", outcome="error", ended=CLOCK + 350, why="fail 2")
        rd_stop = run_tick(apply=True, at=650)
        ok(rd_stop["mods"]["FlowWorks"]["decision"] == "stopped",
           "precondition: two whole-job failures put FlowWorks into stopped (dec=%r)" % rd_stop["mods"]["FlowWorks"].get("decision"))

        # Tick 4: item still open -> stays stopped, no new send
        rd_open = run_tick(apply=True, at=750)
        ok(rd_open["mods"]["FlowWorks"]["decision"] == "stopped" and len(world["whole_sends"]) == 2,
           "while item is open, whole_job_failed stop stays (dec=%r sends=%d)"
           % (rd_open["mods"]["FlowWorks"].get("decision"), len(world["whole_sends"])))

        # Tick 4b: unreadable ledger -> fail closed, stop stays
        def boom(_ids):
            raise OSError("ledger unreadable in test")

        fx["ended"] = boom
        rd_unr = run_tick(apply=True, at=800)
        ok(rd_unr["mods"]["FlowWorks"]["decision"] == "stopped" and len(world["whole_sends"]) == 2,
           "when ledger cannot be read, whole_job_failed stop stays (dec=%r sends=%d)"
           % (rd_unr["mods"]["FlowWorks"].get("decision"), len(world["whole_sends"])))
        fx["ended"] = lambda ids: set(ids) & ended_ids

        # Tick 5: item superseded/done/dropped -> lifts stop and sends fresh whole job without Claude fallback
        ended_ids.add(item)
        rd_lift = run_tick(apply=True, at=850)
        ok(rd_lift["mods"]["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 3
           and len(world["claude_launches"]) == 0
           and item in str(rd_lift["mods"]["FlowWorks"].get("stop_lifted") or ""),
           "once item is ended, whole_job_failed stop lifts and launches next whole job (dec=%r sends=%d lifted=%r)"
           % (rd_lift["mods"]["FlowWorks"].get("decision"), len(world["whole_sends"]),
              rd_lift["mods"]["FlowWorks"].get("stop_lifted")))
    finally:
        cleanup_env(root, saved)


def t_readiness_row_reads_whole_job_stop():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.build_provider": "gemini"}, "test readiness row reads whole-job stop", p=db)
        ended_ids = set()
        sp = os.path.join(sd, "state.json")
        item = "RIMMANDRAKE_WATCH_FLOWWORKS_MOAT_WALKER"
        with open(sp, "w", encoding="utf-8") as fh:
            json.dump({"mods": {"FlowWorks": {"stopped": {
                "ids": ["mod_built"], "at": CLOCK - 3600, "whole_job_failed": True, "item": item,
                "provider": "gemini", "why": "gemini whole job failed 2 times",
            }}}}, fh)

        row_open = MD.readiness_stop_row("FlowWorks", root=root, state_path=sp,
                                         fx={"ended": lambda ids: set(ids) & ended_ids})
        ok(row_open["status"] == "blocks" and "BLOCKS" in row_open["reading"] and item in row_open["markdown_row"],
           "readiness_stop_row marks open whole_job_failed stop BLOCKS (got %r)" % (row_open,))

        ended_ids.add(item)
        row_sup = MD.readiness_stop_row("FlowWorks", root=root, state_path=sp,
                                        fx={"ended": lambda ids: set(ids) & ended_ids})
        ok(row_sup["status"] == "lifts_next_tick" and row_sup["item_ended"] is True and item in row_sup["markdown_row"],
           "readiness_stop_row marks ended whole_job_failed stop lifts_next_tick (got %r)" % (row_sup,))

        def boom(_ids):
            raise OSError("ledger unreadable in test")

        row_unr = MD.readiness_stop_row("FlowWorks", root=root, state_path=sp, fx={"ended": boom})
        ok(row_unr["status"] == "could_not_look" and "COULD NOT LOOK" in row_unr["reading"],
           "readiness_stop_row marks unreadable ledger could_not_look (got %r)" % (row_unr,))

        row_missing = MD.readiness_stop_row("FlowWorks", root=root, state_path=os.path.join(root, "absent_state.json"))
        ok(row_missing["status"] == "could_not_look" and "COULD NOT LOOK" in row_missing["reading"],
           "readiness_stop_row marks absent state.json could_not_look (got %r)" % (row_missing,))

        row_clear = MD.readiness_stop_row("Pyrelands", root=root, state_path=sp)
        ok(row_clear["status"] == "clear" and row_clear["stopped"] is False,
           "readiness_stop_row marks clear when no stop stands (got %r)" % (row_clear,))

        # Parked mods surface the standing stop in both held_rows (`pipe off`) and paused_rows (mod paused alone)
        base, world, fx, run_tick = make_harness(root, sd, clog, mods=("FlowWorks",), autonomy=False)
        C.switch("mod:FlowWorks", True, "parked for test", p=db, now=CLOCK, until=CLOCK + 3650 * 86400)  # no age-out in the test's clocks
        rd_held = run_tick(apply=False, at=10)
        held_row = rd_held["mods"]["FlowWorks"]
        ok(held_row.get("decision") == "owner_hold" and isinstance(held_row.get("stopped"), dict)
           and held_row["stopped"].get("item") == item and "standing stop:" in str(held_row.get("status") or ""),
           "held_rows surfaces standing stop on a parked mod (got %r)" % (held_row,))
        C.switch("mod:FlowWorks", False, "unpark for paused_rows test", p=db, now=CLOCK + 15)

        fx["pause"] = lambda _t: {"mods": {"FlowWorks": {"why": "paused alone for test", "by": "BENCH", "at": CLOCK}}}
        rd_paused = run_tick(apply=False, at=20)
        paused_row = rd_paused["mods"]["FlowWorks"]
        ok(paused_row.get("decision") == "pipeline_paused" and isinstance(paused_row.get("stopped"), dict)
           and paused_row["stopped"].get("item") == item and "standing stop:" in str(paused_row.get("status") or ""),
           "paused_rows surfaces standing stop on a paused mod (got %r)" % (paused_row,))

        # CLI `maturation_dispatch.py readiness FlowWorks --json` outputs the same row
        os.environ["RM_MATURATION_DISPATCH_DIR"] = sd
        buf = []
        with patch.object(MD, "_whole_job_item_ended", lambda iid, **kw: (False, None)), \
             patch("builtins.print", lambda *a, **k: buf.append(" ".join(str(x) for x in a))):
            rc = MD.main(["--root", root, "readiness", "FlowWorks", "--json"])
        cli_row = json.loads("\n".join(buf)) if buf else {}
        ok(rc == 0 and cli_row.get("status") == "blocks" and cli_row.get("item") == item,
           "maturation_dispatch.py readiness FlowWorks --json prints the stop row (rc=%r row=%r)" % (rc, cli_row))
    finally:
        cleanup_env(root, saved)


def main():
    t_setting_gemini_sends_whole_job_no_claude_launch()
    t_setting_unset_or_claude_keeps_claude_launch()
    t_whole_job_live_and_queued_wait_without_fallback()
    t_whole_job_end_is_read_like_claude_builder()
    t_two_whole_job_failures_stop_and_post_conductor()
    t_work_desktop_hand_back_spends_no_try_and_sends_the_build_again()
    t_no_room_and_no_signin_stops_and_posts_conductor()
    t_judging_stages_unchanged_by_build_provider()
    t_pipe_why_and_maturation_page_name_build_provider()
    t_map_by_mod_with_default_resolves_per_mod()
    t_ignition_one_bars_launch_paths_obey_build_provider()
    t_superseded_item_lifts_whole_job_stop()
    t_readiness_row_reads_whole_job_stop()
    print("\n%s (%d failures)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
