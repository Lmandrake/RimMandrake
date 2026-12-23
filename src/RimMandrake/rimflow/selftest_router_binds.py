#!/usr/bin/env python3
"""Offline promises of step 1 of the one decider: the ticket lanes launch what the router chose
(design/specs/2026-12-07-one-decider/step1_lanes_launch_the_plan.md; page:
design/specs/2026-12-07-one-decider/boundary.md). Each test drives the real list_dispatch.tick, the real codex_lane
code and the real Work Desktop worker pass with a fake plan, fake readings and fake launchers. No test reads the live
control store, the live plan or the live lane state, starts a unit or writes the ledger."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_TMP = tempfile.mkdtemp(prefix="selftest_router_binds_")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "list_dispatch")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops_watch")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(_TMP, "work_bundles")

import codex_lane as CL  # noqa: E402
import gemini_lane as GL  # noqa: E402
import list_dispatch as LD  # noqa: E402

NOW = 1795800000.0
EASY = "cmd:python3 src/RimMandrake/rimflow/selftest_some_tool.py"      # a check that runs a test: Gemini first today
G_OK = {"state": "OK", "why": "yes: agy has 90% left, over its 60% line (line schedule)"}
C_OK = {"state": "OK", "why": "yes: codex has 80% left, over its 25% line"}
ARCH = "Archmagi"


def _item(**kw):
    d = {"state": "open", "effect": EASY, "verdict": "fails", "out": "FAIL t_x", "title": "Fix the tool",
         "mod_work": {"mod": None}, "mod": None, "off": False, "held": False, "blocked": False, "wait_until": None,
         "claimed": None, "home": "pipeline:tools", "events": 3, "depth": 0, "needs": "offline"}
    d.update(kw)
    return d


def _cfg():
    c = LD.load_cfg()
    c["codex_lane"] = dict(c.get("codex_lane") or {}, enabled=True, gemini=True)
    c["hosts"] = {}
    return c


def _row(item, provider, why, machine=ARCH):
    account = {"Gemini": GL.POOL, "Codex": "codex", "Claude": "system"}.get(provider)
    return {"item": item, "machine": machine if provider else None, "provider": provider,
            "account": account, "why": why}


class _Tick(object):
    """One tick's fakes: the router's switch and plan, Gemini's line and sign-in, and what each launcher started."""

    def __init__(self, binds=True, plan=None):
        self.binds, self.plan = binds, plan
        self.plan_reads = 0
        self.claude, self.packets, self.remote, self.needs = [], [], [], []

    def fx(self, items):
        def binds():
            if isinstance(self.binds, Exception):
                raise self.binds
            return self.binds

        def plan():
            self.plan_reads += 1
            if isinstance(self.plan, Exception):
                raise self.plan
            return self.plan

        def lane_launch(iid, job):
            with open(os.path.join(job, "job.json"), encoding="utf-8") as f:
                self.packets.append(json.load(f))
            return 0, "ok", "rm-codex-lane-%s" % iid

        def remote_launch(host, packet):
            self.remote.append((host, packet))
            return 0, "the job folder reached the worker's queue", "rm-gemini-job-%s" % packet["item"]

        facts = {"items": items, "runs": {}, "other_live": 0, "systems": None, "onboard": None, "load": 1.0,
                 "cores": 14, "recent": None, "hosts": {}, "pool": None, "games": None}
        return {"facts": lambda st: facts,
                "account": lambda: (True, ""),
                "launch": lambda *a, **k: (self.claude.append(a[0]) or (0, "DETACHED u-%s" % a[0], "u-" + a[0])),
                "codex_notice": lambda: {}, "codex_advice": lambda: C_OK,
                "codex_launch": lane_launch, "codex_alive": lambda unit: True,
                "codex_remote_launch": remote_launch, "codex_remote_read": lambda host, attempt: None,
                "patch_check": lambda path: (True, ""), "need": lambda text, now: self.needs.append(text),
                "gemini_first": lambda: True, "gemini_advice": lambda: G_OK, "claude_for_mod_builds": lambda: False,
                "gemini_available": lambda: True, "agy_pools": lambda now: {},
                "gemini_desktop_takes": lambda: set(),
                "whole_room": lambda host, provider: dict(load=1.0, cores=14),
                "whole_records": lambda: ([], {}), "routed_files": lambda iid, paths, take: None,
                "owned_paths": lambda iid, brief: [],
                "note": lambda iid, text: 0,
                "router_binds": binds, "router_plan": plan}


def _fresh():
    d = os.environ["RM_LIST_DISPATCH_DIR"]
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)


def _tick(items, t, apply=False):
    _fresh()
    return LD.tick(_cfg(), apply, fx=t.fx(items), now=NOW)


def _decision(rd, iid):
    row = rd["items"].get(iid) or {}
    return row.get("decision"), row.get("why") or ""


def _lane_record(iid):
    st = LD.saved_status("state.json")
    return ((st.get("codex_lane") or {}).get("items") or {}).get(iid) or {}


# ---- the promises ----------------------------------------------------------------------------------------------------

def t_a_ticket_the_plan_gives_to_gemini_starts_by_the_whole_job_send_and_no_claude_launch():
    """Step page, test 1. A ticket that Claude would launch today (its check is no test: pick_model's Claude run) is
    started by the whole-job Gemini send and by no Claude launch, because the plan gave it to Gemini."""
    items = {"A": _item(effect="path-has:design/x.md::y")}
    plan = {"rows": [_row("A", "Gemini", "unordered Sonnet-class offline work and this machine has Gemini room")]}
    rd = _tick(items, _Tick(binds=False, plan=plan))
    assert _decision(rd, "A")[0] == "would_launch", rd["items"]["A"]      # today's rule: a Claude run
    t = _Tick(plan=plan)
    rd = _tick(items, t)
    assert t.plan_reads == 1, t.plan_reads
    d, why = _decision(rd, "A")
    assert d == "would_route" and "Gemini" in why and "Sonnet-class" in why, (d, why)
    t = _Tick(plan=plan)
    rd = _tick(items, t, apply=True)
    d, why = _decision(rd, "A")
    assert t.claude == [], t.claude
    assert d == "router_sent" and "Gemini" in why, (d, why)
    assert len(t.packets) == 1, t.packets
    pk = t.packets[0]
    assert pk["provider"] == "gemini" and pk["whole"] is True and pk["direct"] is True, pk
    rec = _lane_record("A")
    assert rec.get("state") == "sent" and rec["request"]["provider"] == "gemini", rec
    assert rec["request"]["preferred"] == ARCH, rec


def t_a_gemini_route_uses_the_plans_work_desktop():
    items = {"A": _item(effect="path-has:design/x.md::y")}
    t = _Tick(plan={"rows": [_row("A", "Gemini", "Work Desktop has room", machine=GL.WORK_DESKTOP)]})
    rd = _tick(items, t, apply=True)
    assert _decision(rd, "A")[0] == "router_sent", rd["items"]["A"]
    assert t.claude == [] and t.packets == [], (t.claude, t.packets)
    (host, packet), = t.remote
    assert host == GL.WORK_DESKTOP, host
    assert packet["item"] == "A" and packet["provider"] == "gemini" and packet["whole"] is True, packet


def t_a_ticket_the_plan_gives_to_codex_starts_by_the_whole_job_send():
    """The cases order-router, order-rulings, order-droid and order-reviewer of router_sim_cases.json: a ticket
    ordered to Codex was started on Claude. With the setting on, the plan's Codex row starts it by the whole-job send
    and no Claude launch."""
    cases = json.loads(Path(HERE, "router_sim_cases.json").read_text(encoding="utf-8"))
    ordered = [c for c in cases if c["id"].startswith("order-")]
    assert len(ordered) == 4, [c["id"] for c in ordered]
    for case in ordered:
        filed = next(e[2] for e in case["events"] if e[1] == "file")
        iid = "ORDER_" + case["id"].replace("-", "_").upper()
        items = {iid: _item(provider=filed["provider"])}
        t = _Tick(plan={"rows": [_row(iid, "Codex", "ordered to Codex")]})
        rd = _tick(items, t, apply=True)
        d, why = _decision(rd, iid)
        assert t.claude == [], (case["id"], t.claude)
        assert d == "router_sent" and "Codex" in why, (case["id"], d, why)
        assert t.remote == [], (case["id"], t.remote)
        (packet,) = t.packets
        assert packet["item"] == iid and packet["provider"] == "codex", packet
        assert packet["whole"] is True and packet["direct"] is True, packet
        rec = _lane_record(iid)
        assert rec["state"] == "sent" and rec["request"]["preferred"] == ARCH, rec


def t_a_stage_three_build_is_never_started_by_the_lane():
    """The dry reading of 2026-12-07 5:30 PM PST: the plan gave two Stage 3 builds (RIMMANDRAKE_AUTOBUILD_*, which
    maturation_dispatch sends past the mod pipeline's gates) to Gemini, and the bound lane would have sent them. The
    lane keeps its own rule for them, bound or not: no whole-job send and no Claude launch."""
    iid = CL.MATURATION_BUILD_PREFIX + "SOMEMOD_TWO_BARS_LEFT"
    plan = {"rows": [_row(iid, "Gemini", "ordered to Gemini and this machine has room")]}
    items = {iid: _item(provider="gemini")}
    for binds in (True, False):
        t = _Tick(binds=binds, plan=plan)
        rd = _tick(items, t, apply=True)
        d, why = _decision(rd, iid)
        assert d == "ordered", (binds, d, why)
        assert t.claude == [] and t.packets == [] and t.remote == [], (binds, t.claude, t.packets, t.remote)
        assert not _lane_record(iid), (binds, _lane_record(iid))


def t_a_stage_three_build_with_no_provider_order_is_never_started_by_the_lane():
    """RIMMANDRAKE_STOP_SELFTEST_FILING_FIXTURE_MOD_TICKET_IN_LIVE_LEDGER: a Stage 3 build that carries no provider order (a
    fixture mod's ticket, 2026-12-10; a build whose order was lost) was not "ordered", so it ran the lane's gates to the kind
    bundle's hold and read bundle_hold for 30 min (NEEDS CONDUCTOR). A Stage 3 build is maturation_dispatch's whatever its
    order: the lane reads it ordered, bound or not, and starts nothing."""
    iid = CL.MATURATION_BUILD_PREFIX + "BETA_ONE_BARS_LEFT"
    plan = {"rows": [_row(iid, "Claude", "the host has a free Claude slot and its live plan account has room")]}
    items = {iid: _item()}
    for binds in (True, False):
        t = _Tick(binds=binds, plan=plan)
        rd = _tick(items, t, apply=True)
        d, why = _decision(rd, iid)
        assert d == "ordered" and "Stage 3" in why, (binds, d, why)
        assert t.claude == [] and t.packets == [] and t.remote == [], (binds, t.claude, t.packets, t.remote)
        assert not _lane_record(iid), (binds, _lane_record(iid))


def t_a_ticket_with_no_route_waits_with_the_routers_reason():
    """Step page, test 2: a plan row with no route starts nothing, and the wait shows the router's reason."""
    reason = "Archmagi: a ticket ordered to Gemini with a check is the Work Desktop worker's own pick"
    items = {"A": _item(effect="path-has:design/x.md::y")}
    t = _Tick(plan={"rows": [_row("A", None, reason)]})
    rd = _tick(items, t, apply=True)
    d, why = _decision(rd, "A")
    assert d == "router_waits" and reason in why, (d, why)
    assert t.claude == [] and t.packets == [] and t.remote == [], (t.claude, t.packets, t.remote)
    assert not _lane_record("A"), _lane_record("A")
    assert "router_waits" in LD.READY_ROWS     # the next plan still offers it: a wait for a route, not a park


def t_a_ticket_the_plan_has_not_seen_waits_for_the_next_plan():
    """The plan reads the lane's last reading, so a ticket that became ready on this tick has no row yet. It waits for
    the next plan; no lane takes it by its own rule meanwhile."""
    items = {"A": _item(effect="path-has:design/x.md::y"), "B": _item(effect="path-has:design/y.md::z")}
    t = _Tick(plan={"rows": [_row("A", "Claude", "the host has a free Claude slot and its live plan account has room")]})
    rd = _tick(items, t, apply=True)
    assert t.plan_reads == 1, t.plan_reads
    d, why = _decision(rd, "B")
    assert d == "router_waits" and "no row" in why, (d, why)
    assert t.claude == ["A"], t.claude
    # a ticket that the lane's own pause holds keeps that hold's row: the plan never offers an `off` row, so a
    # no-row wait there would flip between the two on every tick (the dry reading of 2026-12-07, Claude start pause)
    cfg = dict(_cfg(), **{LD.CLAUDE_PAUSE_KEY: {"on": True, "reason": "a test pause"}})
    _fresh()
    rd = LD.tick(cfg, False, fx=_Tick(plan={"rows": []}).fx({"B": _item(effect="path-has:design/y.md::z")}), now=NOW)
    d, why = _decision(rd, "B")
    assert d == "off" and "Claude start pause" in why, (d, why)


def t_a_ticket_the_plan_gives_to_claude_is_not_taken_by_the_gemini_or_codex_lane():
    """Step page, test 3. An easy ticket goes to Gemini first today. When the plan gives it to Claude, the Gemini
    lane and the Codex lane do not take it, and the lane's present Claude launch starts it with pick_model's model."""
    items = {"A": _item()}
    rd = _tick(items, _Tick(binds=False, plan={"rows": []}))
    assert _decision(rd, "A")[0] == "would_gemini", rd["items"]["A"]     # today: Gemini first
    t = _Tick(plan={"rows": [_row("A", "Claude", "the host has a free Claude slot and its live plan account has room")]})
    rd = _tick(items, t, apply=True)
    assert _decision(rd, "A")[0] == "launched", rd["items"]["A"]
    assert t.claude == ["A"] and t.packets == [] and t.remote == [], (t.claude, t.packets, t.remote)
    model, _ = LD.pick_model(_cfg(), EASY)
    assert rd["items"]["A"]["model"] == model, (rd["items"]["A"], model)   # step 1 changes no model choice
    # the lane's switch "Claude for mod builds only" is the lane's own provider pick: it holds nothing that the plan
    # routed, and still holds what the plan does not route in step 1 (old tickets by home; the dry reading of
    # 2026-12-07 showed onboarding and a lane-cause run losing the hold when the switch was dropped for every run)
    t = _Tick(plan={"rows": [_row("A", "Claude", "room")]})
    fx = t.fx(items)
    fx["claude_for_mod_builds"] = lambda: True
    base = fx["facts"]
    fx["facts"] = lambda st: dict(base(st), onboard={"homes": {}})
    _fresh()
    rd = LD.tick(_cfg(), True, fx=fx, now=NOW)
    assert _decision(rd, "A")[0] == "launched" and t.claude == ["A"], (rd["items"]["A"], t.claude)
    assert _decision(rd, "-onboard")[0] == "gemini_waits", rd["items"].get("-onboard")
    # offer_gemini (fresh-reader tickets) also skips when the plan binds: a fresh read given to Claude stays on Claude
    rf_id = "RIMMANDRAKE_READ_FIX_AABBCCDD01_WITH_FRESH_EYES"
    rf_items = {rf_id: _item(title="Fresh read of a fix: something",
                             effect="cmd:python3 src/RimMandrake/rimflow/fresh_reader.py holds abc foo.py")}
    cfg_rf = dict(_cfg(), code_review_pause={"on": False})
    _fresh()
    rd_off = LD.tick(cfg_rf, False, fx=_Tick(binds=False, plan={"rows": []}).fx(rf_items), now=NOW)
    assert _decision(rd_off, rf_id)[0] == "would_gemini", rd_off["items"][rf_id]
    t_rf = _Tick(plan={"rows": [_row(rf_id, "Claude", "room")]})
    _fresh()
    rd_on = LD.tick(cfg_rf, True, fx=t_rf.fx(rf_items), now=NOW)
    assert _decision(rd_on, rf_id)[0] == "launched" and t_rf.claude == [rf_id], (rd_on["items"][rf_id], t_rf.claude)
    assert t_rf.packets == [] and t_rf.remote == [], (t_rf.packets, t_rf.remote)


def t_the_work_desktop_worker_takes_no_ticket_the_plan_did_not_give_it():
    """Step page, test 3, the Work Desktop worker: with the setting on, the lane tells the worker through the door
    (`gemini-holds`), and the worker's pass takes only the whole jobs that the plan sent it: no unmarked ticket and no
    marked one by its own pick. With the setting off or the door unreadable, it takes both as today."""
    import gemini_worker as GW
    import selftest_gemini_worker_slots as GWS

    doc = CL.gemini_holds_doc(lane={"items": {}}, now=NOW, binds=lambda: True)
    assert doc["router_binds"] is True, doc
    doc = CL.gemini_holds_doc(lane={"items": {}}, now=NOW, binds=lambda: (_ for _ in ()).throw(RuntimeError("no row")))
    assert doc["router_binds"] is False and "no row" in doc["router_why"], doc
    for case, binds, provider, expect in (
        ("bound_unmarked", True, None, []),
        ("off", False, None, ["RM_FREE"]),
        ("door_unreadable", None, None, ["RM_FREE"]),
        # a marked ticket too: the plan routes it like any other (a whole job to Archmagi's Gemini or to this
        # worker), so a pick of the worker's own beside it would start a second run of the same ticket
        ("bound_marked", True, "gemini", []),
        ("off_marked", False, "gemini", ["RM_FREE"]),
        ("bound_whole", True, None, [GW.whole_job_claim_key("RM_JOB-0123abcd")]),
    ):
        fake = Path(GWS.TMP) / ("door_%s.sh" % case)
        body = json.dumps({"schema": 1, "at": 1, "holds": [], "router_binds": binds})
        script = "#!/bin/sh\nexit 1\n" if binds is None else (
            "#!/bin/sh\n[ \"$1\" = gemini-holds ] && echo '%s'\n" % body
        )
        fake.write_text(script, encoding="utf-8")
        fake.chmod(0o755)
        if binds is not None:
            reading = GW.door_gemini_reading(door_cmd=[str(fake)])
            assert reading == (set(), binds), (case, reading)
        upstream, coord, state = GWS._make_git_fixture("router_" + case)
        sync_repo, publish_repo, _ = GWS._make_git_sync_and_publish(upstream)
        events = [GWS._ev_file("RM_FREE", provider=provider, effect="path-has:docs/b.txt::B",
                               ts="2026-12-01T11:00:00Z")]
        job_rel = GW.JOBS_REL + "/RM_JOB-0123abcd"
        if case == "bound_whole":
            job = coord / job_rel
            job.mkdir(parents=True)
            (job / "item.txt").write_text("RM_JOB\n", encoding="utf-8")
            (job / "prompt.md").write_text("Write the result into {job}/DONE.md.\n", encoding="utf-8")
            (job / "progress.md").write_text("- queued\n", encoding="utf-8")
            ok, detail, _ = publish_repo(coord, "Queue routed whole job", [job_rel])
            assert ok, detail
        sessions = []

        def fake_session(prompt, model, cwd, session_dir, timeout=None):
            job = Path(cwd) / job_rel
            if case == "bound_whole":
                (job / "DONE.md").write_text("# Done\n", encoding="utf-8")
            else:
                (Path(cwd) / "docs").mkdir(parents=True, exist_ok=True)
                (Path(cwd) / "docs" / "b.txt").write_text("B\n", encoding="utf-8")
            sessions.append(cwd)
            return {"rc": 0, "answer": "done"}

        GW.run_slots_pass(
            repo=str(coord), state_dir=str(state), machine="WorkDesktop", slots=1, now_fn=lambda: GWS.NOW,
            signin_check=lambda: (True, "ok"), syncer=lambda: sync_repo(coord), slot_syncer=sync_repo,
            events_reader=lambda: events, slot_publisher=publish_repo, session_runner=fake_session,
            fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
            review_status_runner=lambda act, rel: (True, "OK"), modset_reader=lambda: set(), door_cmd=[str(fake)],
        )
        sync_repo(coord)
        takes = [r["ticket"] for r in GW.read_claims(str(coord / GW.CLAIMS_REL)) if r.get("event") == "take"]
        assert takes == expect and len(sessions) == len(expect), (case, takes, len(sessions))


def t_the_setting_off_keeps_todays_routes_and_reads_no_plan():
    """Step page, test 4: with the setting off (or unreadable), each lane does what it does today, and the plan is not
    read at all."""
    items = {"A": _item(), "B": _item(effect="path-has:design/x.md::y")}
    for binds in (False, RuntimeError("COULD NOT LOOK: no row router.binds")):
        t = _Tick(binds=binds, plan=AssertionError("the plan was read with the setting off"))
        rd = _tick(items, t)
        assert t.plan_reads == 0, binds
        assert _decision(rd, "A")[0] == "would_gemini" and _decision(rd, "B")[0] == "would_launch", rd["items"]
        assert rd["router"]["binds"] is False, rd["router"]


def t_the_setting_ships_off():
    """The declaration ships the setting off: a store migrated from today's list_dispatch.json reads false."""
    import control_settings as S
    d = S.DECLARATIONS[LD.ROUTER_BINDS]
    assert d.step == "router-binds" and d.value_type.kind == "bool", d
    assert S._OPTIONAL_SOURCE_DEFAULTS[(d.source, d.key)] is False
    fixture = Path(HERE, "fixtures/settings/rimflow", os.path.basename(d.source))     # the tests' copy of the source
    assert json.loads(fixture.read_text(encoding="utf-8")).get("router_binds") is False


def t_an_unreadable_plan_falls_back_to_the_lanes_own_rule_with_one_note():
    """A plan that cannot be read (an error, a timeout, a malformed plan) does not stop every ticket start: for that
    pass the lane uses its own rule, and the reading carries one note of the fault. A fault that stays is noted once,
    not on every tick."""
    items = {"A": _item(), "B": _item(effect="path-has:design/x.md::y")}
    faults = (RuntimeError("work_router.py plan exited 2"),
              subprocess.TimeoutExpired(["work_router.py", "plan"], LD.ROUTER_PLAN_HANG_S),
              {"rows": "not a list"},
              {"rows": [{"item": "A", "provider": "Carrier pigeon", "why": "x"}]},
              {"rows": [{"provider": "Claude", "why": "no item"}]},
              None)
    for fault in faults:
        t = _Tick(plan=fault)
        rd = _tick(items, t)
        assert _decision(rd, "A")[0] == "would_gemini" and _decision(rd, "B")[0] == "would_launch", (fault, rd["items"])
        note = rd["router"].get("fault") or ""
        assert note.startswith("COULD NOT LOOK") and rd["router"]["binds"] is True, (fault, rd["router"])
    # the same fault on two applied ticks: one note
    notes = []
    real = LD.router_fault_note
    LD.router_fault_note = lambda text: notes.append(text)
    try:
        _fresh()
        for _ in range(2):
            t = _Tick(plan=RuntimeError("work_router.py plan exited 2"))
            LD.tick(_cfg(), True, fx=t.fx({"A": _item()}), now=NOW)
    finally:
        LD.router_fault_note = real
    assert len(notes) == 1 and "exited 2" in notes[0], notes


def t_a_work_bundle_is_asked_once_not_member_by_member():
    """RIMMANDRAKE_ROUTE_WHOLE_BUNDLE_ONCE_NOT_EACH_MEMBER: ready tickets of one system without conflicting provider
    orders group into one work bundle first and take the bundle's one route, rather than splitting member by member."""
    sys_items = {"A": _item(effect="path-has:design/a.md::y"), "B": _item(effect="path-has:design/b.md::y"),
                 "C": _item(effect="path-has:design/c.md::y")}
    t = _Tick(plan={"rows": [_row("A", "Claude", "room"), _row("B", "Gemini", "Gemini room"),
                             _row("C", "Claude", "room")]})
    _fresh()
    fx = t.fx(sys_items)
    requests = []

    def plan(bundles):
        requests.append([sorted(bundle["members"]) for bundle in bundles])
        return t.plan

    fx["router_plan"] = plan
    base = fx["facts"]
    fx["facts"] = lambda st: dict(base(st), systems={"A": "pipeline:tools", "B": "pipeline:tools",
                                                     "C": "pipeline:tools"}, bundles_live={})
    rd = LD.tick(_cfg(), True, fx=fx, now=NOW)
    assert requests == [[["A", "B", "C"]]], requests
    assert len(t.claude) == 1, t.claude      # one Claude bundle run for all three members
    assert t.packets == [] and t.remote == [], (t.packets, t.remote)
    assert _decision(rd, "A")[0] == "launched", rd["items"]["A"]
    assert _decision(rd, "B")[0] == "bundled" and _decision(rd, "C")[0] == "bundled", rd["items"]
    st = LD.saved_status("state.json")
    bundles = {iid: [a.get("bundle") for a in ((st.get("items") or {}).get(iid) or {}).get("attempts") or ()]
               for iid in ("A", "B", "C")}
    assert bundles["A"] and bundles["A"] == bundles["B"] == bundles["C"], bundles


def t_a_kind_bundle_is_asked_member_by_member():
    import work_bundle as WB

    items = {iid: _item(effect="path-has:design/%s.md::y" % iid, urgent=True,
                        kind_bundle={"kind": "INSTALL", "mod": None}) for iid in ("K1", "K2", "K3")}
    t = _Tick(plan={"rows": [_row("K1", "Claude", "room"), _row("K2", "Gemini", "Gemini room"),
                             _row("K3", "Claude", "room")]})
    cfg = _cfg()
    cfg["kind_bundles"] = dict(cfg["kind_bundles"], N_INSTALL={"value": 3})
    _fresh()
    rd = LD.tick(cfg, True, fx=t.fx(items), now=NOW)
    assert _decision(rd, "K2")[0] == "router_sent", rd["items"]["K2"]
    (packet,) = t.packets
    assert packet["item"] == "K2" and packet["provider"] == "gemini" and packet["whole"] is True, packet
    assert t.claude == ["K1"], (t.claude, rd["items"])
    assert _decision(rd, "K1")[0] == "launched" and _decision(rd, "K3")[0] == "bundled", rd["items"]
    attempt = LD.saved_status("state.json")["items"]["K1"]["attempts"][-1]
    bundle = WB.store_read(attempt["bundle"])
    assert set(bundle["members"]) == {"K1", "K3"}, bundle


def _plan_of(items, takes=()):
    """The real work_router.offer_rows and plan over ledger Items, on router_sim's machines (Archmagi with Gemini room,
    the Work Desktop at its line). takes: the Work Desktop worker's open takes."""
    from unittest import mock
    import router_sim as RS
    import work_router as R

    sim = RS.Simulation()
    sim.hosts[ARCH].gemini = True
    snap = sim.snapshot()
    candidates = {i: {"decision": "launch", "stage": "ready", "host_no": {}} for i in items}
    errors = {}
    takes_kw = {"side_effect": takes} if isinstance(takes, Exception) else {"return_value": set(takes)}
    with mock.patch.object(R.order_signals, "prose_text", return_value=""), \
            mock.patch.object(R.MW, "mods", return_value=set()), \
            mock.patch.object(R.MW, "reading", side_effect=R.MW.of), \
            mock.patch.object(R.CL, "desktop_takes", **takes_kw):
        snap["offers"] = R.offer_rows(items, {"items": candidates}, {}, sim.cfg, sim.now, errors)
    return {r["item"]: r for r in R.plan(snap)}, errors


def t_a_gemini_order_with_a_check_gets_a_route():
    """The dry reading of 2026-12-07 5:50 PM PST: three tickets ordered to Gemini with a check had no route, with the
    reason "the Work Desktop worker's own pick", a pick that the setting turns off: a wait that no event ends. The plan
    gives such a ticket a route like any other (Gemini on Archmagi when it has room), and the bound lane sends it."""
    import model
    it = model.Item("RM_CHECKED", 0)
    it.title, it.provider, it.effect, it.state = "Fix the tool", "gemini", EASY, "ready"
    rows, errors = _plan_of({"RM_CHECKED": it})
    row = rows["RM_CHECKED"]
    assert row["provider"] == "Gemini" and row["machine"] == ARCH, (row, errors)
    assert "own pick" not in row["why"], row
    t = _Tick(plan={"rows": [row]})
    rd = _tick({"RM_CHECKED": _item(provider="gemini")}, t, apply=True)
    assert _decision(rd, "RM_CHECKED")[0] == "router_sent", rd["items"]["RM_CHECKED"]
    assert t.claude == [] and len(t.packets) == 1, (t.claude, t.packets)


def t_a_ticket_the_lane_holds_is_a_plan_wait_with_the_lanes_reason():
    """The polish line of 2026-12-07 (the dry reading of 5:30 PM PST): the plan offered tickets that the lane's own
    gates hold: an owed act, a Stage 3 build and a ticket with an open Work Desktop take. The plan reads the same holds
    from the same function (list_dispatch.lane_hold) and shows each as a wait with the lane's reason, so the plan and
    the bound lane agree, and the lane starts none of them."""
    import model
    stage3 = CL.MATURATION_BUILD_PREFIX + "SOMEMOD_TWO_BARS_LEFT"
    items, lane = {}, {}
    for iid, kw in (("RM_OWED", dict(kind="owed")), (stage3, dict(provider="gemini")), ("RM_TAKEN", {})):
        it = model.Item(iid, 0)
        it.title, it.effect, it.state = "Fix the tool", "path-has:design/x.md::y", "ready"
        for k, v in kw.items():
            setattr(it, k, v)
        items[iid] = it
        lane[iid] = _item(effect="path-has:design/x.md::y", **kw)
    rows, errors = _plan_of(items, takes={"RM_TAKEN"})
    # an owed act is its filer's own (list_shape.filer_owns): the offer parks it before the plan (9a0e5032cc), so the
    # plan has no row for it and the lane's reason is the same filer_owns text
    import list_shape as LS
    owns = {iid: LS.filer_owns(items[iid]) for iid in items if LS.filer_owns(items[iid])}
    assert set(owns) == {"RM_OWED"}, owns
    hold = {}
    for iid in items:
        hold[iid] = LD.lane_hold(iid, items[iid], {"RM_TAKEN"})
        if iid in owns:
            assert iid not in rows and hold[iid] == owns[iid], (iid, rows.get(iid), hold[iid], errors)
            continue
        row = rows[iid]
        assert row["provider"] is None and row["why"] == hold[iid], (iid, row, errors)
    t = _Tick(plan={"rows": list(rows.values())})
    fx = t.fx(lane)
    fx["gemini_desktop_takes"] = lambda: {"RM_TAKEN"}
    _fresh()
    rd = LD.tick(_cfg(), True, fx=fx, now=NOW)
    for iid in items:
        d, why = _decision(rd, iid)
        assert hold[iid] in why, (iid, d, why, hold[iid])
    assert t.claude == [] and t.packets == [] and t.remote == [], (t.claude, t.packets, t.remote)
    # an unreadable Work Desktop take is no take, in the plan as in the lane
    rows_err, errs = _plan_of({"RM_TAKEN": items["RM_TAKEN"]}, takes=OSError("bad claims"))
    assert "Work Desktop takes" in errs and "COULD NOT LOOK" in errs["Work Desktop takes"], errs
    row_err = rows_err["RM_TAKEN"]
    assert row_err["provider"] == "Gemini" and CL.DESKTOP_TAKE_WHY not in row_err["why"], row_err
    t_err = _Tick(plan={"rows": [row_err]})
    fx_err = t_err.fx({"RM_TAKEN": lane["RM_TAKEN"]})
    fx_err["gemini_desktop_takes"] = lambda: (_ for _ in ()).throw(OSError("bad claims"))
    _fresh()
    rd_err = LD.tick(_cfg(), True, fx=fx_err, now=NOW)
    assert _decision(rd_err, "RM_TAKEN")[0] == "router_sent" and len(t_err.packets) == 1, (rd_err["items"], t_err.packets)
    # unbound lane: unreadable takes also treats it as no take and records COULD NOT LOOK
    t_unb = _Tick(binds=False, plan={"rows": []})
    fx_unb = t_unb.fx({"RM_TAKEN": _item()})
    fx_unb["gemini_desktop_takes"] = lambda: (_ for _ in ()).throw(OSError("bad claims"))
    _fresh()
    rd_unb = LD.tick(_cfg(), True, fx=fx_unb, now=NOW)
    assert _decision(rd_unb, "RM_TAKEN")[0] == "gemini_sent" and len(t_unb.packets) == 1, (rd_unb["items"], t_unb.packets)
    st_unb = LD.saved_status("state.json")
    assert "COULD NOT LOOK" in ((st_unb.get("codex_lane") or {}).get("gemini_takes_why") or ""), st_unb.get("codex_lane")


def t_a_reserve_job_starts_only_on_the_machine_of_its_expiring_account():
    """Danger (2026-12-23, incident reserve-work:steven): the plan gave two reserve jobs to Archmagi, whose live account
    was expiring, and the lane's host-first rule started both on SteveDesktop, so they spent another account."""
    steve, other, iid = "SteveDesktop", "WorkDesktop", "RIMMANDRAKE_RESERVE_OLD_TICKETS_0123456789ABCDEF"
    open_host = {"live": 0, "left": 50, "gate": True, "pool_more": 5}
    closed_host = dict(open_host, gate=False, gate_why="the plan refused it")
    room = {steve: open_host}
    full = {steve: closed_host}
    two_cfg = {steve: {"max_live": 3}, other: {"max_live": 3}}
    # (item, the plan's machine, cfg hosts, host readings) -> (decision, remote host started on or None); the reading
    # names the host in its reason
    cases = (
        (iid, ARCH, {steve: {"max_live": 3}}, room, ("would_launch", None)),
        (iid, steve, {steve: {"max_live": 3}}, room, ("would_launch", steve)),
        (iid, steve, {steve: {"max_live": 3}}, full, ("router_waits", None)),
        ("NORMAL", ARCH, {steve: {"max_live": 3}}, room, ("would_launch", steve)),  # host-first stands for the rest
        (iid, other, two_cfg, {steve: open_host, other: closed_host}, ("router_waits", None)),
        (iid, other, two_cfg, {steve: open_host, other: open_host}, ("would_launch", other)),
    )
    for item, machine, cfg_hosts, hosts, want in cases:
        t = _Tick(plan={"rows": [_row(item, "Claude", "room", machine=machine)]})
        fx = t.fx({item: _item()})
        base = fx["facts"]
        fx["facts"] = lambda st: dict(base(st), hosts=hosts)
        _fresh()
        rd = LD.tick(dict(_cfg(), hosts=cfg_hosts), False, fx=fx, now=NOW)
        row = rd["items"][item]
        placed_on = next((h for h in cfg_hosts if "; on %s: the host goes first" % LD._shown(h) in row["why"]), None)
        assert (row["decision"], placed_on) == want, (item, machine, want, row)


def main():
    tests = [t_a_ticket_the_plan_gives_to_gemini_starts_by_the_whole_job_send_and_no_claude_launch,
             t_a_gemini_route_uses_the_plans_work_desktop,
             t_a_ticket_the_plan_gives_to_codex_starts_by_the_whole_job_send,
             t_a_stage_three_build_is_never_started_by_the_lane,
             t_a_stage_three_build_with_no_provider_order_is_never_started_by_the_lane,
             t_a_ticket_with_no_route_waits_with_the_routers_reason,
             t_a_ticket_the_plan_has_not_seen_waits_for_the_next_plan,
             t_a_ticket_the_plan_gives_to_claude_is_not_taken_by_the_gemini_or_codex_lane,
             t_the_work_desktop_worker_takes_no_ticket_the_plan_did_not_give_it,
             t_the_setting_off_keeps_todays_routes_and_reads_no_plan,
             t_the_setting_ships_off,
             t_an_unreadable_plan_falls_back_to_the_lanes_own_rule_with_one_note,
             t_a_work_bundle_is_asked_once_not_member_by_member,
             t_a_kind_bundle_is_asked_member_by_member,
             t_a_gemini_order_with_a_check_gets_a_route,
             t_a_ticket_the_lane_holds_is_a_plan_wait_with_the_lanes_reason,
             t_a_reserve_job_starts_only_on_the_machine_of_its_expiring_account]
    failed = 0
    try:
        for test in tests:
            try:
                test()
                print("ok   %s" % test.__name__)
            except Exception as e:  # noqa: BLE001 - every case reports
                failed += 1
                print("FAIL %s: %s: %s" % (test.__name__, type(e).__name__, str(e)[:600]))
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    print("%d of %d router-binds promises passed" % (len(tests) - failed, len(tests)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
