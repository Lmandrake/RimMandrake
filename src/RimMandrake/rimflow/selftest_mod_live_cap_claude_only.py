#!/usr/bin/env python3
"""selftest_mod_live_cap_claude_only.py: mod_pipeline.max_live counts only Claude runs on the Claude account.

Item: RIMMANDRAKE_COUNT_ONLY_CLAUDE_RUNS_AGAINST_MOD_LIVE_CAP
Seen 2026-12-07 6:20 AM PST: FlowWorks visit plus rm-codex-lane-rimmandrake-rebuild-flowworks-live-proof-1796652436
filled both slots of max_live=2 so Ignition, Pyrelands, GimmeSomeSlack, and UtilityCreatures waited as slots_full.
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ["RM_UNDER_SELFTEST"] = "1"

import control as C  # noqa: E402
import maturation as M  # noqa: E402
import maturation_dispatch as MD  # noqa: E402
import maturation_now as MN  # noqa: E402
import mod_next  # noqa: E402
import selftest_maturation as SM  # noqa: E402
import selftest_maturation_dispatch as SMD  # noqa: E402

CLOCK = SMD.CLOCK
FAILS = []


def ok(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


def make_env():
    root = tempfile.mkdtemp(prefix="mod_live_cap_claude_")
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
    for d in (sd, dstate, bdir):
        os.makedirs(d, exist_ok=True)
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


def make_harness(root, mods=("FlowWorks", "Pyrelands", "ExplosiveKnockback"), max_live=2, autonomy=False):
    cfg = dict(MD.load_cfg(), advancing=list(mods), max_live=max_live, enabled=True,
               stage_ceiling_tokens=SMD.FIXTURE_CEILING, **SMD.FIXTURE_NUMBERS)
    cfg.pop("build_provider", None)
    cfg.pop("steward_provider", None)
    world = {
        "live": {},
        "whole_lane": {},
        "whole_fleet": [],
        "claude_launches": [],
        "whole_sends": [],
        "room": {
            ("Archmagi", "gemini"): {"load": 2.0, "cores": 14, "why": None},
            ("SteveDesktop", "gemini"): {"load": 1.0, "cores": 8, "why": None},
            ("Archmagi", "codex"): {"load": 2.0, "cores": 14, "why": None},
            ("SteveDesktop", "codex"): {"load": 1.0, "cores": 8, "why": None},
        },
        "seq": 0,
    }

    def facts():
        out = {}
        for mod in mods:
            f = M.build_facts(root, mod)
            if not M.refused_ids(f):
                f["owed"] = "build"
                f["refused"] = [{"id": "B_%s_UNBUILT" % mod.upper(), "kind": "build", "why": "not built yet"}]
                f["bar_fp"] = {"B_%s_UNBUILT" % mod.upper(): "fp1"}
            f["live_units"] = list(world["live"].get(mod) or [])
            f["last_end"] = None
            f["stage_runs"] = {}
            f["box_runs"] = {}
            f["run_tokens"] = {}
            f["ended_runs"] = []
            f["runs_seen"] = []
            f["dead_unfinished"] = []
            f["killed"] = {}
            f["ingame_live_other"] = []
            f["arrived"] = []
            out[mod] = MD.add_ingame(root, mod, MD.add_blind(root, mod, f, []), [])
        return out

    def do_file(item, title, why, needs="offline", spec=None, provider=None):
        return True, "filed %s" % item

    def do_launch(mod, cap, item, **kw):
        world["seq"] += 1
        unit = "rm-detached-claude-%s-%d" % (mod.lower(), world["seq"])
        world["claude_launches"].append({"mod": mod, "item": item, "unit": unit})
        return 0, "DETACHED " + unit, unit

    def do_whole_send(item, prov, brief="", host=None, sandbox=None, model=None, build_mod=None):
        world["seq"] += 1
        unit = "rm-%s-job-%032x" % (prov, world["seq"])
        world["whole_sends"].append({"item": item, "provider": prov, "unit": unit, "build_mod": build_mod})
        return {"item": item, "decision": "queued", "unit": unit, "host": "Archmagi",
                "attempt": "%s-att-%d" % (item, world["seq"]), "why": "Archmagi has room"}

    fx = {
        "autonomy": autonomy,
        "facts": facts,
        "account": lambda: (True, "test account KEEP"),
        "drain": lambda _now: None,
        "holds": lambda: {},
        "pause": lambda _now: {"all": None, "mods": {}},
        "pins": lambda: {},
        "releases": lambda: ([], 0),
        "convergence": lambda _r, _rd: None,
        "code": lambda: "a" * 40,
        "clone": lambda: (0, 0),
        "clone_head": lambda: "a" * 40,
        "record": lambda _u: None,
        "file": do_file,
        "launch": do_launch,
        "whole_state": lambda: {"items": dict(world["whole_lane"]), "fleet": list(world["whole_fleet"]), "unread": None},
        "whole_send": do_whole_send,
        "whole_room": lambda host, prov: world["room"].get((host, prov), {"why": "missing", "missing_provider": True}),
        "brief": lambda _r, _m, _b=None: "fixture brief",
        "spend_lines": {},
    }
    return cfg, world, fx


def test_incident_flowworks_visit_plus_codex_lane():
    """Incident 2026-12-07 6:20 AM PST: FlowWorks live Claude run + rm-codex-lane-... leaves 1 of 2 Claude slots free."""
    root, db, sd, clog, saved = make_env()
    try:
        cfg, world, fx = make_harness(root, max_live=2)
        codex_unit = "rm-codex-lane-rimmandrake-rebuild-flowworks-live-proof-1796652436"
        world["live"]["FlowWorks"] = ["rm-detached-bench-flowworks-visit-1"]
        # Mirrors codex_lane.py attempt_record for a non-direct ticket-lane run (no request/provider key).
        world["whole_lane"]["RIMMANDRAKE_REBUILD_FLOWWORKS_LIVE_PROOF"] = {
            "state": "sent",
            "unit": codex_unit,
            "whole": True,
            "direct": False,
            "kind": "build",
            "at": CLOCK - 120,
        }
        overlaid = MD.overlay_whole_jobs(cfg, {"mods": {}}, fx["facts"](), fx)
        ok(MD.occupancy(overlaid) == 1,
           "incident: occupancy counts only FlowWorks' Claude visit (1), not rm-codex-lane (got %r)"
           % (MD.occupancy(overlaid),))
        wl = overlaid["FlowWorks"].get("whole_live") or []
        ok(bool(wl) and wl[0].get("provider") == "codex",
           "incident: overlay_whole_jobs infers codex (not claude) for codex_lane record (%r)" % (wl,))

        rd = MD.tick(root, cfg, True, fx=fx, now=CLOCK)
        mods = rd["mods"]
        ok(mods["FlowWorks"]["decision"] == "live",
           "incident: FlowWorks still waits on its own live runs (%s)" % mods["FlowWorks"]["decision"])
        ok(mods["Pyrelands"]["decision"] == "launched",
           "incident: Pyrelands launches into the second Claude slot instead of slots_full (%s: %s)"
           % (mods["Pyrelands"]["decision"], mods["Pyrelands"]["why"]))
        ok(mods["ExplosiveKnockback"]["decision"] == "slots_full",
           "incident: ExplosiveKnockback still reads slots_full once 2 Claude slots fill (%s)"
           % mods["ExplosiveKnockback"]["decision"])
    finally:
        cleanup_env(root, saved)


def test_occupancy_excludes_all_non_claude_and_preserves_fail_closed():
    """Gemini/Codex runs (codex-lane, gemini-job, codex-job, whole-job, live_unit_facts) count 0 against max_live."""
    facts = {
        "FlowWorks": {
            "live_units": [
                "rm-detached-bench-flowworks-visit-1",
                "rm-codex-lane-rimmandrake-rebuild-flowworks-live-proof-1796652436",
            ],
            "lane_units": [],
        },
        "Pyrelands": {
            "live_units": ["rm-gemini-job-abcdef0123456789abcdef0123456789"],
            "lane_units": [],
        },
        "Ignition": {
            "live_units": ["rm-codex-job-11112222333344445555666677778888", "whole-job:RIMMANDRAKE_X"],
            "lane_units": [],
        },
        "GimmeSomeSlack": {
            "live_units": ["rm-detached-lane-1"],
            "lane_units": ["rm-detached-lane-1"],
        },
    }
    ok(MD.occupancy(facts) == 1,
       "occupancy counts only the one Claude mod run (got %r)" % (MD.occupancy(facts),))

    # live_unit_facts from maturation_now.runs_for_mods (whole_jobs.fleet_runs record with provider/model Gemini/Codex)
    luf = MD.live_unit_facts([
        {"unit": "custom-gemini-unit", "live": True, "model": "Gemini", "lane": None, "item": "RIMMANDRAKE_X"},
        {"unit": "custom-codex-unit", "live": True, "model": "Codex", "lane": None, "item": "RIMMANDRAKE_Y"},
        {"unit": "rm-detached-bench-opus-1", "live": True, "model": "opus", "lane": None, "item": "RIMMANDRAKE_Z"},
    ])
    ok(MD.occupancy({"FlowWorks": luf}) == 1,
       "live_unit_facts marks Gemini/Codex model runs non-Claude so occupancy counts only opus (got %r)"
       % (MD.occupancy({"FlowWorks": luf}),))

    # Gemini ticket-lane run (kind=gemini-build, no provider key, rm-codex-lane- unit)
    facts_gem_lane = MD.overlay_whole_jobs(
        {"advancing": ["FlowWorks"], "max_live": 2},
        {"mods": {}},
        {"FlowWorks": {"live_units": []}},
        {"whole_state": {"items": {"RIMMANDRAKE_FIX_FLOWWORKS_THING": {
            "state": "sent", "unit": "rm-codex-lane-rimmandrake-fix-flowworks-thing-1",
            "whole": True, "direct": False, "kind": "gemini-build", "at": CLOCK,
        }}, "fleet": [], "unread": None}},
    )
    ok(MD.occupancy(facts_gem_lane) == 0,
       "gemini-build ticket-lane run counts 0 against max_live (got %r)" % (MD.occupancy(facts_gem_lane),))
    wl_g = facts_gem_lane["FlowWorks"].get("whole_live") or []
    ok(bool(wl_g) and wl_g[0].get("provider") == "gemini",
       "gemini-build ticket-lane run gets provider='gemini' (%r)" % (wl_g,))

    # Fail closed on unreadable live_units
    ok(MD.occupancy({"FlowWorks": {"live_units": MD.UNM}}) is None,
       "unreadable live_units still returns None (fails closed)")


def test_whole_job_launches_ignore_full_claude_max_live():
    """A full Claude cap blocks the Claude build and admits either whole-job provider."""
    for provider in ("gemini", "codex"):
        root, db, sd, clog, saved = make_env()
        try:
            cfg, world, fx = make_harness(root, max_live=1)
            cfg["build_provider"] = {"Pyrelands": provider, "default": "claude"}
            world["live"]["FlowWorks"] = ["rm-detached-bench-flowworks-1"]
            rd = MD.tick(root, cfg, True, fx=fx, now=CLOCK)
            decision = rd["mods"]["Pyrelands"]["decision"]
            sends = [(send["build_mod"], send["provider"]) for send in world["whole_sends"]]
            ok(decision == "launched" and sends == [("Pyrelands", provider)],
               "full Claude max_live=1 admits Pyrelands' %s build (%s, sends=%r)"
               % (provider, decision, sends))
            decision = rd["mods"]["ExplosiveKnockback"]["decision"]
            ok(decision == "slots_full",
               "with %s configured for Pyrelands, ExplosiveKnockback's Claude build still waits (%s)"
               % (provider, decision))
        finally:
            cleanup_env(root, saved)


def test_whole_job_launches_do_not_consume_claude_max_live():
    """Whole jobs leave the Claude slot free and still respect the one-run fence."""
    root, db, sd, clog, saved = make_env()
    try:
        cfg, world, fx = make_harness(root, max_live=1)
        # Case B: max_live=1, 0 live Claude runs; FlowWorks launches Gemini build AND Pyrelands launches Claude build
        # in the SAME tick without FlowWorks' Gemini launch taking Pyrelands' Claude slot.
        cfg2, world2, fx2 = make_harness(root, mods=("FlowWorks", "Pyrelands"), max_live=1)
        cfg2["build_provider"] = {"FlowWorks": "gemini", "Pyrelands": "claude"}
        # Use a clean state dir for Case B
        os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(root, "dispatch_state_b")
        os.makedirs(os.environ["RM_MATURATION_DISPATCH_DIR"], exist_ok=True)
        rd2 = MD.tick(root, cfg2, True, fx=fx2, now=CLOCK)
        ok(rd2["mods"]["FlowWorks"]["decision"] == "launched" and len(world2["whole_sends"]) == 1,
           "Case B: FlowWorks launches its Gemini build (%s)" % rd2["mods"]["FlowWorks"]["decision"])
        ok(rd2["mods"]["Pyrelands"]["decision"] == "launched" and len(world2["claude_launches"]) == 1,
           "Case B: FlowWorks' Gemini launch does not consume Pyrelands' Claude slot (%s: %s)"
           % (rd2["mods"]["Pyrelands"]["decision"], rd2["mods"]["Pyrelands"]["why"]))

        # Case C: one_run_fence STILL fences a whole_job on a mod that already has own_live.
        fenced_rows = [{"mod": "FlowWorks", "whole_job": True, "decision": "launch", "why": "gemini build"}]
        fenced_launches = MD.one_run_fence({"FlowWorks": {"own_live": ["rm-detached-own-1"]}},
                                           fenced_rows, ["FlowWorks"])
        ok(fenced_launches == [] and fenced_rows[0]["decision"] == "live",
           "one_run_fence still fences a whole_job on a mod with own_live (%r, %r)"
           % (fenced_launches, fenced_rows[0]["decision"]))

        # Case D: AUT._gate for steward_provider=gemini does not block on full Claude max_live=1.
        import maturation_autonomy as AUT
        cfg_s = dict(cfg, max_live=1, steward_provider="gemini", steward_enabled=True)
        row_s = {"mod": "Pyrelands", "aut": "steward", "steward_kind": "hand_step", "steward_key": "0.1.0#hand_step"}
        st_ok, st_why = AUT._gate(cfg_s, {}, row_s, live_total=1, ver="0.1.0", live=[], f={}, root=root, fx=fx)
        ok(st_ok and row_s.get("whole_job") is True,
           "AUT._gate admits a Gemini whole-job steward even when Claude max_live=1 is full (%r, %r)"
           % (st_ok, st_why))
        # Meanwhile a Claude steward still waits as slots_full at live_total=1 == max_live=1.
        cfg_sc = dict(cfg, max_live=1, steward_provider="claude", steward_enabled=True, steward_cap_tokens=1_000_000)
        row_sc = {"mod": "Pyrelands", "aut": "steward", "steward_kind": "hand_step", "steward_key": "0.1.0#hand_step"}
        sc_ok, sc_why = AUT._gate(cfg_sc, {}, row_sc, live_total=1, ver="0.1.0", live=[], f={}, root=root, fx=fx)
        ok(not sc_ok and sc_why and sc_why[0] == "slots_full",
           "AUT._gate still holds a Claude steward as slots_full when Claude max_live=1 is full (%r, %r)"
           % (sc_ok, sc_why))
    finally:
        cleanup_env(root, saved)


def test_slots_line_and_mod_next_busy_count_only_claude():
    """maturation_now.slots_line and mod_next.tick_reading.busy count only Claude runs against max_live."""
    codex_unit = "rm-codex-lane-rimmandrake-rebuild-flowworks-live-proof-1796652436"
    gemini_unit = "rm-gemini-job-abcdef0123456789abcdef0123456789"
    rd = {
        "at": CLOCK,
        "at_pac": "now",
        "mods": {
            "FlowWorks": {
                "decision": "live",
                "why": "live",
                "live": ["rm-detached-bench-flowworks-visit-1", codex_unit],
            },
            "Pyrelands": {
                "decision": "live",
                "why": "live",
                "live": [gemini_unit],
            },
            "Ignition": {
                "decision": "slots_full",
                "why": "slots",
                "live": [],
            },
        },
    }
    line = MN.slots_line(rd, {"rm-detached-bench-flowworks-visit-1"}, 2)
    ok(line.startswith("Slots: 1 live of max_live 2"),
       "slots_line counts 1 Claude live run of max_live 2, not 3 (%s)" % line)
    ok("0 by the Conductor (none)" in line,
       "slots_line does not mislabel Codex-lane or Gemini runs as Conductor launches (%s)" % line)
    ok("outside cap" in line and codex_unit in line and gemini_unit in line,
       "slots_line still reports non-Claude runs outside cap (%s)" % line)

    # Claude-only reading preserves exact existing formatting with no extra suffix
    rd_claude = {"at": CLOCK, "mods": {"FlowWorks": {"live": ["rm-detached-1"]}}}
    line_claude = MN.slots_line(rd_claude, {"rm-detached-1"}, 2)
    ok("outside cap" not in line_claude and line_claude.startswith("Slots: 1 live of max_live 2"),
       "slots_line keeps exact Claude-only format when no non-Claude run is live (%s)" % line_claude)

    # mod_next busy excludes mods with only non-Claude live runs
    tr = mod_next.tick_of("Ignition", rd, "reading.json", "", CLOCK)
    ok(tr["busy"] == ["FlowWorks"],
       "mod_next.busy lists only mods holding Claude slots, excluding Gemini-only Pyrelands (%r)" % (tr["busy"],))


def main():
    test_incident_flowworks_visit_plus_codex_lane()
    test_occupancy_excludes_all_non_claude_and_preserves_fail_closed()
    test_whole_job_launches_ignore_full_claude_max_live()
    test_whole_job_launches_do_not_consume_claude_max_live()
    test_slots_line_and_mod_next_busy_count_only_claude()
    if FAILS:
        print("\n%d FAILED: %s" % (len(FAILS), "; ".join(FAILS)))
        return 1
    print("\nALL PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
