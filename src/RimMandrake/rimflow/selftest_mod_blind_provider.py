#!/usr/bin/env python3
"""selftest_mod_blind_provider.py: Maturation blind cycle provider (`mod_pipeline.blind_provider`) promises.

Page: design/specs/2026-12-12-mod-blind-provider/boundary.md
Item: RIMMANDRAKE_ROUTE_BLIND_CYCLE_TO_ANY_PROVIDER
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

import control as C  # noqa: E402
import control_settings as S  # noqa: E402
import maturation as M  # noqa: E402
import maturation_dispatch as MD  # noqa: E402
import maturation_now as MN  # noqa: E402
import mod_live_count as MLC  # noqa: E402
import modledger  # noqa: E402
import selftest_maturation as SM  # noqa: E402
import selftest_maturation_dispatch as SMD  # noqa: E402
import whole_jobs as WJ  # noqa: E402

CLOCK = SMD.CLOCK
FAILS = []
SEALED_SECRET = "selftest-blind-steward-secret-decision-never-inline"
SEALED_PREAMBLE = "These are the Conductor's decisions as steward"


def ok(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


def make_env():
    """Isolated temp tree, control.db, dispatch state dir, and conductor log."""
    root = tempfile.mkdtemp(prefix="mod_blind_provider_")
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


def blind_brief_fixture(mod, cycle=1, *, with_seal=True):
    body = (
        "# Blind challenge (Stages 4 and 5): %s 0.1.0, cycle %d\n\n"
        "You are the blind judge: you did not build this mod.\n" % (mod, cycle)
    )
    if not with_seal:
        return body
    return (
        body + "\n---\n\n" + M.SEAL_MARK + "\n\n"
        + SEALED_PREAMBLE + "\n- " + SEALED_SECRET + "\n"
    )


def blind_facts_owed(mod="FlowWorks", cycle=1):
    return {
        "stage": "blind_challenge",
        "version": "0.1.0",
        "cycle": cycle,
        "visit_first": 1,
        "owed": "cycle",
        "exit": {"state": "not run", "why": [], "record": "version/blind_challenge/cycle_%d" % cycle},
        "refused_ids": [],
        "refused": 0,
    }


def make_harness(root, sd, clog, *, mods=("Pyrelands", "ExplosiveKnockback", "FlowWorks"), max_live=2,
                 accept_sealed_kw=True):
    base = dict(MD.load_cfg(), advancing=list(mods), max_live=max_live, blind_enabled=True,
                stage_ceiling_tokens=SMD.FIXTURE_CEILING, **SMD.FIXTURE_NUMBERS)
    base.pop("build_provider", None)
    base.pop("steward_provider", None)
    base.pop("blind_provider", None)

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
        "override_facts": {},
        "pilot_mods": set(),
        "records": {},
        "brief_with_seal": True,
        "router_binds": False,
        "router_route": None,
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
        unit = "rm-detached-bench-blind-%d" % n
        world["claude_launches"].append({"mod": mod, "cap": cap, "item": item, "kw": kw, "unit": unit})
        return 0, "DETACHED " + unit, unit

    def _send_body(item, provider, brief, host, build_mod, sealed_steward):
        n = len(world["whole_sends"]) + 1
        world["whole_sends"].append({
            "item": item, "provider": provider, "brief": brief, "host": host,
            "build_mod": build_mod, "sealed_steward": sealed_steward,
        })
        mode = world["send_mode"]
        if mode == "refused":
            return {"item": item, "decision": "refused", "why": world["send_why"]}
        if mode == "queued":
            world["whole_lane"][item] = {
                "state": "queued", "direct": True, "whole": True,
                "request": {"provider": provider, "brief": brief, "build_mod": build_mod,
                            **({"sealed_steward": sealed_steward} if sealed_steward else {})},
                "why": world["send_why"], "at": CLOCK, "queued_at": CLOCK,
            }
            return {"item": item, "decision": "queued",
                    "why": "queued, starts when a permitted machine has room. " + world["send_why"],
                    "host": None, "attempt": None, "unit": None}
        unit = "rm-%s-job-%032x" % (provider, n)
        attempt = "%s-%032x" % (item, n)
        world["whole_lane"][item] = {
            "state": "sent", "direct": True, "whole": True, "unit": unit, "attempt": attempt,
            "host": "Archmagi",
            "request": {"provider": provider, "brief": brief, "build_mod": build_mod,
                        **({"sealed_steward": sealed_steward} if sealed_steward else {})},
            "why": "Archmagi has room", "at": CLOCK,
        }
        return {"item": item, "decision": "queued",
                "why": "queued, starts when the selected machine confirms pickup. Archmagi has room",
                "host": "Archmagi", "attempt": attempt, "unit": unit}

    def do_whole_send_with_sealed(item, provider, brief="", host=None, sandbox=None, model=None,
                                  build_mod=None, sealed_steward=None):
        return _send_body(item, provider, brief, host, build_mod, sealed_steward)

    def do_whole_send_legacy(item, provider, brief="", host=None, sandbox=None, model=None, build_mod=None):
        return _send_body(item, provider, brief, host, build_mod, None)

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
        "launch_brief": lambda item, text, model, cap, seat="BENCH", env=None, session=None, host=None, **kw: (
            0, "DETACHED rm-detached-bench-brief-1", "rm-detached-bench-brief-1"),
        "whole_send": do_whole_send_with_sealed if accept_sealed_kw else do_whole_send_legacy,
        "whole_state": whole_state,
        "whole_room": whole_room,
        "host_switch": lambda host: None,
        "bridge": SMD.FREE_BRIDGE,
        "brief": lambda r, m, b=None: blind_brief_fixture(m, with_seal=world["brief_with_seal"]),
        "pilot": lambda r, m: m in world["pilot_mods"],
        "record": lambda u: world["records"].get(u),
        "land_ledger": lambda paths: "landed",
        "repair_launch": SMD.REPAIRED_IN_PLACE,
        "router_binds": lambda: world["router_binds"],
        "cards_states": lambda m: {c: ("COMPLETE", "fixture") for c in ("offline_build", "blind_challenge", "in_game")},
    }
    if world["router_route"] is not None:
        fx["router_route"] = lambda req: world["router_route"]

    def run_tick(apply=True, at=0, cfg=None):
        if world["router_route"] is not None:
            fx["router_route"] = lambda req: world["router_route"]
        else:
            fx.pop("router_route", None)
        return MD.tick(root, base if cfg is None else cfg, apply, fx=fx, now=CLOCK + at, page=False)

    return base, world, fx, run_tick


def t_blind_provider_gemini_launches_whole_job_at_full_claude_slots():
    """Acceptance test: a mod with a blind cycle owed and blind provider gemini launches a whole job at 2 of 2 live
    Claude runs (red before the change: slots_full)."""
    root, db, sd, clog, saved = make_env()
    try:
        base, world, fx, run_tick = make_harness(
            root, sd, clog, mods=("Pyrelands", "ExplosiveKnockback", "FlowWorks"), max_live=2,
        )
        # Two Claude slots already full driving live games (matches LeaningScrub 2026-12-12 8:23 PM PST).
        world["override_facts"]["Pyrelands"] = {"stage": "in_game", "owed": "run", "visit": 1}
        world["live"]["Pyrelands"] = ["rm-detached-bench-pyrelands-live-1"]
        world["override_facts"]["ExplosiveKnockback"] = {"stage": "in_game", "owed": "run", "visit": 1}
        world["live"]["ExplosiveKnockback"] = ["rm-detached-bench-ek-live-2"]
        world["override_facts"]["FlowWorks"] = blind_facts_owed("FlowWorks", cycle=1)

        # Control case (stays green): unset / default -> Claude -> reads slots_full at 2 of 2 live Claude runs.
        rd_claude = run_tick(apply=True, at=0)
        row_c = rd_claude["mods"]["FlowWorks"]
        ok(row_c["decision"] == "slots_full" and len(world["whole_sends"]) == 0 and len(world["claude_launches"]) == 0,
           "unset blind_provider stays Claude and reads slots_full at 2 of 2 live Claude runs (dec=%r)"
           % (row_c["decision"],))

        # Now switch mod_pipeline.blind_provider to gemini: launches a Gemini whole job at 2 of 2 live Claude runs!
        S.set_values({"mod_pipeline.blind_provider": "gemini"}, "route blind cycle to gemini", p=db)
        rd_gem = run_tick(apply=True, at=60)
        row_g = rd_gem["mods"]["FlowWorks"]
        ok(row_g["decision"] == "launched"
           and len(world["whole_sends"]) == 1 and len(world["claude_launches"]) == 0
           and world["whole_sends"][0]["provider"] == "gemini"
           and world["whole_sends"][0]["build_mod"] == "FlowWorks"
           and "BLIND_CYCLE" in world["whole_sends"][0]["item"]
           and world["filed"][0]["provider"] == "gemini",
           "blind_provider=gemini launches a Gemini whole job at 2 of 2 live Claude runs (dec=%r sends=%d claude=%d)"
           % (row_g["decision"], len(world["whole_sends"]), len(world["claude_launches"])))

        # Also launches under Claude account hold AND account drain (never depends on Claude account).
        os.remove(os.path.join(sd, "state.json"))
        world["whole_sends"].clear()
        world["whole_lane"].clear()
        world["filed"].clear()
        world["account"] = (False, "Claude account held at leave line")
        world["drain"] = "Claude account draining for switch"
        rd_hold = run_tick(apply=True, at=120)
        ok(rd_hold["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["whole_sends"]) == 1 and len(world["claude_launches"]) == 0,
           "blind_provider=gemini launches even under Claude account hold and drain (dec=%r)"
           % (rd_hold["mods"]["FlowWorks"]["decision"],))
    finally:
        cleanup_env(root, saved)


def t_blind_provider_codex_and_dry_run_forecast():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.blind_provider": "codex"}, "test codex blind", p=db)
        base, world, fx, run_tick = make_harness(
            root, sd, clog, mods=("Pyrelands", "ExplosiveKnockback", "FlowWorks"), max_live=2,
        )
        world["override_facts"]["Pyrelands"] = {"stage": "in_game", "owed": "run", "visit": 1}
        world["live"]["Pyrelands"] = ["rm-detached-bench-pyrelands-live-1"]
        world["override_facts"]["ExplosiveKnockback"] = {"stage": "in_game", "owed": "run", "visit": 1}
        world["live"]["ExplosiveKnockback"] = ["rm-detached-bench-ek-live-2"]
        world["override_facts"]["FlowWorks"] = blind_facts_owed("FlowWorks", cycle=1)

        # Dry-run forecast (apply=False) plans would_launch with blind_judge (codex whole job)
        rd_dry = run_tick(apply=False, at=0)
        row_d = rd_dry["mods"]["FlowWorks"]
        lk = row_d.get("launch") or {}
        ok(row_d["decision"] == "would_launch"
           and lk.get("model") == "codex"
           and "blind_judge" in str(lk.get("kind") or "")
           and "codex whole job" in str(lk.get("kind") or "")
           and len(world["whole_sends"]) == 0 and len(world["claude_launches"]) == 0,
           "dry-run forecast plans blind_judge (codex whole job) at full Claude slots (row=%r)" % (row_d,))

        # Applied tick sends Codex whole job
        rd_live = run_tick(apply=True, at=60)
        ok(rd_live["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["whole_sends"]) == 1 and world["whole_sends"][0]["provider"] == "codex"
           and len(world["claude_launches"]) == 0,
           "blind_provider=codex launches Codex whole job at full Claude slots (dec=%r)"
           % (rd_live["mods"]["FlowWorks"]["decision"],))
    finally:
        cleanup_env(root, saved)


def t_blind_review_independence_and_sealed_steward_section():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.blind_provider": "gemini"}, "test blind independence", p=db)

        # 1) Sealed Steward's decisions stripped from handed brief; delivered separately via sealed_steward -> job file.
        base, world, fx, run_tick = make_harness(root, sd, clog, mods=("FlowWorks",), max_live=2, accept_sealed_kw=True)
        world["override_facts"]["FlowWorks"] = blind_facts_owed("FlowWorks", cycle=1)
        rd = run_tick(apply=True, at=0)
        sent = world["whole_sends"][0] if world["whole_sends"] else {}
        brief_sent = sent.get("brief") or ""
        sealed_sent = sent.get("sealed_steward") or ""
        ok(rd["mods"]["FlowWorks"]["decision"] == "launched"
           and SEALED_SECRET not in brief_sent
           and SEALED_PREAMBLE not in brief_sent
           and M.SEAL_MARK not in brief_sent
           and "{job}/steward_decisions.sealed.md" in brief_sent
           and "only after lane 1 is committed" in brief_sent
           and SEALED_SECRET in sealed_sent and M.SEAL_MARK in sealed_sent,
           "whole-job blind brief strips sealed Steward's decisions and passes sealed_steward separately")

        # Verify codex_lane.queue_routed preserves sealed_steward and whole_jobs.run writes it
        # into {job}/steward_decisions.sealed.md outside prompt.md.
        import codex_lane as CL
        import route_journal as RJ
        import run_gemini_job
        item_id = sent.get("item") or "RIMMANDRAKE_JUDGE_FLOWWORKS_BLIND_CYCLE_ONE_TESTS_FIRST"
        cst = {"items": {}}
        qrec = CL.queue_routed(
            cst, item_id, "gemini", None, None, CLOCK,
            brief=brief_sent, build_mod="FlowWorks", sealed_steward=sealed_sent,
        )
        ok(qrec["request"].get("sealed_steward") == sealed_sent
           and SEALED_SECRET not in (qrec["request"].get("brief") or ""),
           "codex_lane.queue_routed keeps sealed_steward separate from brief")

        pkt = {
            "item": item_id,
            "title": "FlowWorks Stages 4 and 5: blind challenge cycle 1",
            "effect": "",
            "brief": brief_sent,
            "provider": "gemini",
            "build_mod": "FlowWorks",
            "attempt": item_id + "-00000000000000000000000000000001",
            "sealed_steward": sealed_sent,
        }
        prompt_text = WJ.job_prompt(pkt)
        ok(SEALED_SECRET not in prompt_text and M.SEAL_MARK not in prompt_text
           and "{job}/steward_decisions.sealed.md" in prompt_text,
           "whole_jobs.job_prompt never leaks sealed_steward into prompt.md")

        jobs_dir = Path(root) / "whole_jobs_run"
        seen_job = {}

        def fake_gemini_run(job_dir):
            seen_job["dir"] = Path(job_dir)
            seen_job["prompt"] = (Path(job_dir) / "prompt.md").read_text(encoding="utf-8")
            sfile = Path(job_dir) / "steward_decisions.sealed.md"
            seen_job["sealed_exists"] = sfile.is_file()
            seen_job["sealed_text"] = sfile.read_text(encoding="utf-8") if sfile.is_file() else ""
            (Path(job_dir) / "done.json").write_text('{"ok": true}', encoding="utf-8")
            return {"ok": True}

        with patch.dict(os.environ, {}, clear=False), \
                patch.object(CL, "mod_facts", return_value={"items": {item_id: {"needs": "offline"}}, "runs": {}}), \
                patch.object(WJ, "refusal", return_value=None), \
                patch.object(WJ, "local_room", return_value={"load": 1.0, "cores": 14}), \
                patch.object(WJ, "local_host", return_value=WJ.ARCH), \
                patch.object(WJ, "job_root", return_value=jobs_dir), \
                patch.object(RJ, "safe_record_start", lambda **kw: None), \
                patch.object(run_gemini_job, "run", fake_gemini_run):
            WJ.run(pkt)
        ok(seen_job.get("sealed_exists") is True
           and SEALED_SECRET in seen_job.get("sealed_text", "")
           and M.SEAL_MARK in seen_job.get("sealed_text", "")
           and SEALED_SECRET not in seen_job.get("prompt", "")
           and M.SEAL_MARK not in seen_job.get("prompt", "")
           and "{job}/steward_decisions.sealed.md" in seen_job.get("prompt", ""),
           "whole_jobs.run writes sealed_steward to {job}/steward_decisions.sealed.md outside prompt.md")

        # 2) Legacy whole_send without sealed_steward kwarg still seals via brief_dir() file!
        os.remove(os.path.join(sd, "state.json"))
        base2, world2, fx2, run_tick2 = make_harness(root, sd, clog, mods=("FlowWorks",), max_live=2, accept_sealed_kw=False)
        world2["override_facts"]["FlowWorks"] = blind_facts_owed("FlowWorks", cycle=1)
        rd2 = run_tick2(apply=True, at=60)
        sent2 = world2["whole_sends"][0] if world2["whole_sends"] else {}
        b2 = sent2.get("brief") or ""
        sealed_files = list(Path(os.environ["MATURATION_BRIEF_DIR"]).glob("FlowWorks-blind-*.sealed.md"))
        ok(rd2["mods"]["FlowWorks"]["decision"] == "launched"
           and SEALED_SECRET not in b2 and M.SEAL_MARK not in b2
           and len(sealed_files) == 1 and SEALED_SECRET in sealed_files[0].read_text(encoding="utf-8")
           and str(sealed_files[0]) in b2,
           "fallback sealing writes separate .sealed.md in brief_dir and omits sealed lines from brief")

        # 3) Missing SEAL_MARK refuses before whole-job send and launches nothing!
        os.remove(os.path.join(sd, "state.json"))
        world["whole_sends"].clear()
        world["whole_lane"].clear()
        world["claude_launches"].clear()
        world["brief_with_seal"] = False
        rd_miss = run_tick(apply=True, at=120)
        ok(rd_miss["mods"]["FlowWorks"]["decision"] in ("launch_failed", "repairing")
           and M.SEAL_MARK in str(rd_miss["mods"]["FlowWorks"].get("why") or "")
           and len(world["whole_sends"]) == 0 and len(world["claude_launches"]) == 0,
           "missing SEAL_MARK refuses before whole-job send and starts nothing (dec=%r)"
           % (rd_miss["mods"]["FlowWorks"]["decision"],))
        world["brief_with_seal"] = True

        # 4) Pilot mod opens blind JUDGE.<run> shard with NO holder lease and NO holder packet!
        os.remove(os.path.join(sd, "state.json"))
        world["whole_sends"].clear()
        world["whole_lane"].clear()
        world["pilot_mods"].add("FlowWorks")
        # Seed a minimal pilot modledger on FlowWorks so judge_open can write JUDGE.<run>
        modledger.append(root, "FlowWorks", "DISPATCH", "version.open", "version", version="0.1.0",
                         body={"version": "0.1.0"})
        with patch.object(MD, "pilot_ledger", side_effect=lambda r, m: m in world["pilot_mods"]):
            rd_pilot = run_tick(apply=True, at=180)
        st_p = MD.read_state(os.path.join(sd, "state.json"))
        lruns = st_p["mods"]["FlowWorks"].get("ledger_runs") or []
        pbrief = (world["whole_sends"][0]["brief"] if world["whole_sends"] else "")
        ok(rd_pilot["mods"]["FlowWorks"]["decision"] == "launched"
           and len(lruns) == 1 and str(lruns[0].get("writer") or "").startswith("JUDGE.")
           and not lruns[0].get("lease")
           and "JUDGE." in pbrief and SEALED_SECRET not in pbrief,
           "pilot mod blind whole job opens JUDGE.<run> with no holder lease and sealed brief (lruns=%r)" % (lruns,))
        world["pilot_mods"].discard("FlowWorks")

        # 5) Voided Claude judge with resumable Claude session stays on Claude (cannot resume Claude session on Gemini).
        os.remove(os.path.join(sd, "state.json"))
        world["whole_sends"].clear()
        world["whole_lane"].clear()
        world["claude_launches"].clear()
        world["override_facts"]["FlowWorks"] = {
            **blind_facts_owed("FlowWorks", cycle=1),
            "owed": "resume",
            "void_run": {"unit": "rm-detached-bench-voided-1", "run": "judge-100",
                         "entry": {"cycle": 1, "unit": "rm-detached-bench-voided-1", "at": CLOCK - 500},
                         "void": "killed by switch"},
            "void_session": ("sess-claude-void-1", 50000, "transcript read"),
        }
        rd_res = run_tick(apply=True, at=240)
        ok(rd_res["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["claude_launches"]) == 1 and len(world["whole_sends"]) == 0,
           "voided Claude judge with resumable Claude session stays Claude even under blind_provider=gemini "
           "(claude=%d whole=%d)" % (len(world["claude_launches"]), len(world["whole_sends"])))

        # 6) Voided judge with no resumable session opens fresh on blind_provider (not Claude).
        os.remove(os.path.join(sd, "state.json"))
        world["whole_sends"].clear()
        world["whole_lane"].clear()
        world["claude_launches"].clear()
        world["override_facts"]["FlowWorks"] = {
            **blind_facts_owed("FlowWorks", cycle=1),
            "owed": "resume",
            "void_run": {"unit": "rm-detached-bench-voided-2", "run": "judge-101",
                         "entry": {"cycle": 1, "unit": "rm-detached-bench-voided-2", "at": CLOCK - 500},
                         "void": "killed by switch"},
            "void_session": (None, None, "no session reading"),
        }
        rd_fresh = run_tick(apply=True, at=300)
        ok(rd_fresh["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["whole_sends"]) == 1 and world["whole_sends"][0]["provider"] == "gemini"
           and len(world["claude_launches"]) == 0,
           "voided judge with no resumable session routes fresh to blind_provider=gemini "
           "(dec=%r whole=%d claude=%d)"
           % (rd_fresh["mods"]["FlowWorks"]["decision"], len(world["whole_sends"]), len(world["claude_launches"])))
    finally:
        cleanup_env(root, saved)


def t_whole_job_blind_cycle_queued_live_end_and_handback_lifecycle():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.blind_provider": "gemini"}, "test blind lifecycle", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog, mods=("Pyrelands", "FlowWorks"), max_live=1)
        world["override_facts"]["Pyrelands"] = {"stage": "in_game", "owed": "run", "visit": 1}
        world["live"]["Pyrelands"] = ["rm-detached-bench-pyrelands-live-1"]
        world["override_facts"]["FlowWorks"] = blind_facts_owed("FlowWorks", cycle=1)

        # Tick 1: queued for room (unit=None)
        world["send_mode"] = "queued"
        rd1 = run_tick(apply=True, at=0)
        item = world["whole_sends"][0]["item"]
        ok(rd1["mods"]["FlowWorks"]["decision"] == "launched" and len(world["whole_sends"]) == 1,
           "tick 1 queues blind whole job")

        # Tick 2: still queued -> whole_job_queued with named waits_on, no second send, no Claude fallback
        rd2 = run_tick(apply=True, at=60)
        row2 = rd2["mods"]["FlowWorks"]
        ok(row2["decision"] == "whole_job_queued" and row2["klass"] == "wait" and bool(row2.get("waits_on"))
           and len(world["whole_sends"]) == 1 and len(world["claude_launches"]) == 0,
           "queued blind whole job waits as whole_job_queued with named waits_on (row=%r)" % (row2,))

        # Tick 3: picked up -> live, unit updated on blind_auto, counts 0 against Claude occupancy (max_live=1)
        world["whole_lane"][item].update(state="sent", unit="rm-gemini-job-blindlive01", host="Archmagi")
        world["live"]["Pyrelands"] = []
        world["override_facts"]["Pyrelands"] = {"stage": "passed", "owed": "none"}
        rd3 = run_tick(apply=True, at=120)
        st3 = MD.read_state(os.path.join(sd, "state.json"))
        ba3 = st3["mods"]["FlowWorks"].get("blind_auto") or []
        f_live = fx["facts"]()
        f_ov = MD.overlay_whole_jobs(dict(base, blind_provider="gemini"), st3, f_live, fx)
        occ = MD.occupancy(f_ov)
        ok(rd3["mods"]["FlowWorks"]["decision"] == "live"
           and any(e.get("unit") == "rm-gemini-job-blindlive01" for e in ba3)
           and occ == 0,
           "picked-up blind whole job reads live, updates blind_auto unit, and takes 0 Claude slots (dec=%r occ=%r)"
           % (rd3["mods"]["FlowWorks"]["decision"], occ))

        # Tick 4: handed back never_started -> retries same item on Gemini without spending the visit's cycle
        world["send_mode"] = "sent"
        world["whole_lane"][item].update(state="whole_returned", outcome="error", never_started=True,
                                         why="handed back before pickup", ended=CLOCK + 130)
        rd4 = run_tick(apply=True, at=400)
        ok(rd4["mods"]["FlowWorks"]["decision"] == "launched"
           and len(world["whole_sends"]) == 2
           and world["whole_sends"][1]["item"] == item
           and world["whole_sends"][1]["provider"] == "gemini"
           and len(world["claude_launches"]) == 0,
           "never_started blind hand-back retries same item on Gemini (dec=%r sends=%r)"
           % (rd4["mods"]["FlowWorks"]["decision"], [x["item"] for x in world["whole_sends"]]))

        # Tick 5: ended cleanly and wrote NO cycle record -> stopped (never loops, never falls back to Claude)
        world["whole_lane"][item].update(state="whole_returned", outcome="done", never_started=False,
                                         ended=CLOCK + 450)
        rd5 = run_tick(apply=True, at=700)
        ok(rd5["mods"]["FlowWorks"]["decision"] == "stopped"
           and len(world["whole_sends"]) == 2 and len(world["claude_launches"]) == 0,
           "blind whole job ended with no cycle record reads stopped without Claude fallback (dec=%r)"
           % (rd5["mods"]["FlowWorks"]["decision"],))

        # Tick 6: once cycle_1 exit met is landed -> reads exit_met
        world["override_facts"]["FlowWorks"] = {
            **blind_facts_owed("FlowWorks", cycle=1),
            "owed": "exit met",
            "exit": {"state": "met", "why": ["offline_bars 3, problems_open 0, exit_met true"],
                     "record": "version/blind_challenge/cycle_1"},
        }
        rd6 = run_tick(apply=True, at=760)
        ok(rd6["mods"]["FlowWorks"]["decision"] in ("exit_met", "steward", "launched")
           and rd6["mods"]["FlowWorks"].get("exit") == "met",
           "landed blind cycle exit record reads exit met (row=%r)" % (rd6["mods"]["FlowWorks"],))
    finally:
        cleanup_env(root, saved)


def t_no_signin_and_unreadable_store_never_fall_back_to_claude():
    root, db, sd, clog, saved = make_env()
    try:
        S.set_values({"mod_pipeline.blind_provider": "gemini"}, "test no signin", p=db)
        base, world, fx, run_tick = make_harness(root, sd, clog, mods=("FlowWorks",), max_live=2)
        world["override_facts"]["FlowWorks"] = blind_facts_owed("FlowWorks", cycle=1)
        world["room"] = {
            ("Archmagi", "gemini"): {"why": "Gemini CLI or sign-in marker is missing", "missing_provider": True},
            ("SteveDesktop", "gemini"): {"why": "Gemini CLI or sign-in marker is missing", "missing_provider": True},
        }
        rd = run_tick(apply=True, at=0)
        row = rd["mods"]["FlowWorks"]
        clog_text = Path(clog).read_text(encoding="utf-8") if os.path.exists(clog) else ""
        ok(row["decision"] == "provider_unavailable"
           and len(world["filed"]) == 0 and len(world["whole_sends"]) == 0 and len(world["claude_launches"]) == 0
           and MD.PROVIDER_STOP_HEAD in clog_text,
           "missing sign-in stops without filing or Claude fallback and posts Conductor line (dec=%r)"
           % (row["decision"],))

        # Queued blind whole job whose provider loses sign-in -> provider_unavailable, no Claude fallback
        world["room"] = {("Archmagi", "gemini"): {"load": 1.0, "cores": 14, "why": None}}
        world["send_mode"] = "queued"
        rd_q = run_tick(apply=True, at=60)
        ok(rd_q["mods"]["FlowWorks"]["decision"] == "launched", "queued blind job starts waiting")
        world["room"] = {
            ("Archmagi", "gemini"): {"why": "Gemini CLI or sign-in marker is missing", "missing_provider": True},
            ("SteveDesktop", "gemini"): {"why": "Gemini CLI or sign-in marker is missing", "missing_provider": True},
        }
        rd_q2 = run_tick(apply=True, at=120)
        ok(rd_q2["mods"]["FlowWorks"]["decision"] == "provider_unavailable" and len(world["claude_launches"]) == 0,
           "queued blind job stops on missing sign-in without Claude fallback (dec=%r)"
           % (rd_q2["mods"]["FlowWorks"]["decision"],))

        # Unreadable whole-job state -> blind, 0 launches
        os.remove(os.path.join(sd, "state.json"))
        world["whole_lane"].clear()
        world["whole_sends"].clear()
        world["room"] = {("Archmagi", "gemini"): {"load": 1.0, "cores": 14, "why": None}}
        world["whole_unread"] = "state.json corrupted"
        rd_bl = run_tick(apply=True, at=180)
        ok(rd_bl["mods"]["FlowWorks"]["decision"] == "blind"
           and len(world["whole_sends"]) == 0 and len(world["claude_launches"]) == 0,
           "unreadable whole-job state reads blind and launches nothing (dec=%r)"
           % (rd_bl["mods"]["FlowWorks"]["decision"],))

        # Unreadable control.db -> COULD NOT LOOK holds advancing mod rather than falling back to Claude
        world["whole_unread"] = None
        bad_db = os.path.join(root, "corrupt.db")
        with open(bad_db, "wb") as f:
            f.write(b"not a sqlite database")
        ans = MD.read_blind_provider(p=bad_db)
        ok(not ans.ok and ans.kind == "could_not_look",
           "unreadable control.db returns COULD NOT LOOK from read_blind_provider (got %r)" % (ans,))
        orig_read = MD.read_blind_provider
        with patch.object(MD, "read_blind_provider", side_effect=lambda: orig_read(p=bad_db)):
            rd_bad = run_tick(apply=True, at=240)
        ok(rd_bad["mods"]["FlowWorks"]["klass"] == "held"
           and "blind_provider" in rd_bad["mods"]["FlowWorks"]["why"]
           and len(world["claude_launches"]) == 0,
           "unreadable blind_provider holds advancing mod rather than falling back to Claude (row=%r)"
           % (rd_bad["mods"]["FlowWorks"],))
    finally:
        cleanup_env(root, saved)


def t_mod_live_count_and_launch_mod_obey_blind_provider():
    root, db, sd, clog, saved = make_env()
    try:
        # 1) mod_live_count._mod_wants_claude_slot excludes non-Claude blind_challenge mods.
        row_gem = {"stage": "blind_challenge", "owed": "cycle", "decision": "would_launch",
                   "blind_provider": "gemini", "live": []}
        row_cdx = {"stage": "blind_challenge", "owed": "cycle", "decision": "would_launch",
                   "blind_provider": "codex", "live": []}
        row_cld = {"stage": "blind_challenge", "owed": "cycle", "decision": "would_launch",
                   "blind_provider": "claude", "live": []}
        ok(MLC._mod_wants_claude_slot(row_gem) is False
           and MLC._mod_wants_claude_slot(row_cdx) is False
           and MLC._mod_wants_claude_slot(row_cld) is True,
           "mod_live_count._mod_wants_claude_slot excludes gemini/codex blind_challenge and includes claude")

        # 2) maturation.launch_mod refuses fresh Claude blind judge under blind_provider=gemini,
        #    while still allowing --resume of a voided Claude judge session.
        blind_root = os.path.join(root, "blind_tree")
        SM.copy_blind(blind_root)
        fake_dh = os.path.join(blind_root, "fake_dh.py")
        fake_log = os.path.join(blind_root, "fake_dh.log")
        Path(fake_dh).write_text(SM.FAKE_DH, encoding="utf-8")
        Path(fake_log).write_text("", encoding="utf-8")
        S.set_values({"mod_pipeline.blind_provider": "gemini"}, "test launch_mod gate", p=db)
        with patch.dict(os.environ, {"MATURATION_DETACHED_HELPER": fake_dh, "FAKE_DH_LOG": fake_log}):
            rc_ref, out_ref, unit_ref = M.launch_mod(blind_root, "GimmeSomeSlack", 20, SM.ITEM)
            ok(rc_ref == 2 and unit_ref is None and "blind_provider" in out_ref,
               "launch_mod refuses fresh Claude blind judge when mod_pipeline.blind_provider=gemini (rc=%s out=%r)"
               % (rc_ref, out_ref[:120]))
            rc_res, out_res, unit_res = M.launch_mod(blind_root, "GimmeSomeSlack", 20, SM.ITEM,
                                                     session="sess-claude-void-1")
            ok(rc_res == 0 and bool(unit_res),
               "launch_mod still permits --resume of a voided Claude judge session under blind_provider=gemini "
               "(rc=%s unit=%r)" % (rc_res, unit_res))

        # 3) pilot_launch at blind_challenge obeys mod_pipeline.blind_provider with sealed brief and JUDGE.<run>.
        base, world, fx, _run_tick = make_harness(root, sd, clog, mods=("GimmeSomeSlack",), max_live=2)
        modledger.append(blind_root, "GimmeSomeSlack", "DISPATCH", "version.open", "version", version="0.1.0",
                         body={"version": "0.1.0"})
        pf_fx = dict(fx, ready=lambda r, m: (True, "ok"), live_units=lambda r, m: [])
        with patch.object(modledger, "config", return_value=dict(modledger.config(), pilot_mods=["GimmeSomeSlack"])):
            rc_pl, out_pl = MD.pilot_launch(
                blind_root, base, "GimmeSomeSlack", "test pilot blind whole job",
                item="RIMMANDRAKE_JUDGE_GIMMESOMESLACK_BLIND_CYCLE_ONE_TESTS_FIRST", fx=pf_fx, now=CLOCK,
            )
        sent_p = world["whole_sends"][0] if world["whole_sends"] else {}
        ok(rc_pl == 0 and "gemini whole job" in out_pl
           and len(world["whole_sends"]) == 1 and len(world["claude_launches"]) == 0
           and M.SEAL_MARK not in (sent_p.get("brief") or "")
           and "{job}/steward_decisions.sealed.md" in (sent_p.get("brief") or "")
           and "JUDGE." in (sent_p.get("brief") or ""),
           "pilot_launch at blind_challenge sends sealed JUDGE.<run> whole job on blind_provider (rc=%s out=%r)"
           % (rc_pl, out_pl[:120]))
    finally:
        cleanup_env(root, saved)


def t_per_mod_map_and_visibility_name_blind_provider():
    root, db, sd, clog, saved = make_env()
    try:
        cfg_map = {"blind_provider": {"default": "gemini", "Pyrelands": "claude", "Ignition": "codex"}}
        ok(MD.blind_provider(cfg_map, "FlowWorks") == "gemini"
           and MD.blind_provider(cfg_map, "Pyrelands") == "claude"
           and MD.blind_provider(cfg_map, "Ignition") == "codex",
           "blind_provider resolves per-mod map with default fallback")
        ok(MD.blind_provider({}, "FlowWorks") == "claude"
           and MD.blind_provider({"blind_provider": None}, "FlowWorks") == "claude",
           "blind_provider defaults to claude when unset")
        bad_raised = False
        try:
            MD.blind_provider({"blind_provider": "bogus"}, "FlowWorks")
        except ValueError:
            bad_raised = True
        ok(bad_raised, "blind_provider raises ValueError on unknown provider string")

        S.set_values({"mod_pipeline.blind_provider": "gemini"}, "test visibility", p=db)
        why_line = C.why("FlowWorks", p=db, now=CLOCK)
        ok("blind provider: gemini" in why_line.lower(),
           "./pipe why <Mod> names blind provider: gemini (got %r)" % (why_line,))

        # Stale runner code warning when live dispatch clone predates BLIND_PROVIDER_SETTING
        fake_disp = Path(root) / "fake_dispatch"
        (fake_disp / "src" / "RimMandrake" / "rimflow").mkdir(parents=True)
        (fake_disp / "src" / "RimMandrake" / "rimflow" / "maturation_dispatch.py").write_text(
            "# old code without blind provider\n", encoding="utf-8")
        with patch.object(C, "is_live", return_value=True), \
             patch.object(C, "DISPATCH_ROOT", str(fake_disp)):
            why_stale = C.why("FlowWorks", p=db, now=CLOCK)
        ok("NOT ACTIVE ON LIVE TICK" in why_stale and "mod_pipeline.blind_provider" in why_stale,
           "./pipe why warns when live dispatch code predates mod_pipeline.blind_provider (got %r)" % (why_stale,))

        # Maturation page (maturation_now.py) displays configured blind provider
        data = MN.gather(root, live=False)
        d_stub = dict(data, needs={"pipeline": ["Slots: 1 live of max_live 2 (1 Claude)"]})
        pline = MN.pipeline_line(d_stub)
        ok(data.get("blind_provider") == "gemini"
           and any(m.get("blind_provider") == "gemini" for m in data.get("mods") or [])
           and "blind cycle provider: gemini" in pline.lower(),
           "maturation_now gather and pipeline_line include blind_provider=gemini (got %r / %r)"
           % (data.get("blind_provider"), pline))
    finally:
        cleanup_env(root, saved)


def main():
    tests = [
        t_blind_provider_gemini_launches_whole_job_at_full_claude_slots,
        t_blind_provider_codex_and_dry_run_forecast,
        t_blind_review_independence_and_sealed_steward_section,
        t_whole_job_blind_cycle_queued_live_end_and_handback_lifecycle,
        t_no_signin_and_unreadable_store_never_fall_back_to_claude,
        t_mod_live_count_and_launch_mod_obey_blind_provider,
        t_per_mod_map_and_visibility_name_blind_provider,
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
