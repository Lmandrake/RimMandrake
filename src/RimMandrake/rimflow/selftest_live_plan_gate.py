#!/usr/bin/env python3
"""selftest_live_plan_gate.py: the promises of design/specs/2026-12-03-live-plan-before-live-card/boundary.md, one test
of each name (item RIMMANDRAKE_ENACT_BUILD_FINISHES_THEN_OFFLINE_THEN_DENSE_LIVE_PLAN_BEFORE_ANY_LIVE_TEST).

The real code (live_plan.py, report_cards.live_card_gate / live_gate / live-gate, maturation.py live-row, the tick's
route at a met Blind challenge exit) against planted plans, card states and a throwaway git repository with a bare
origin. Offline: no game, bridge, model or landing.

    python3 src/RimMandrake/rimflow/selftest_live_plan_gate.py      exit 0 all pass, 1 a failure
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")     # control.db_path: a store of its own, never the live one
_TMP = tempfile.mkdtemp(prefix="selftest_live_plan_gate_")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.sqlite")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher_state")
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(_TMP, "maturation_dispatch")
os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(_TMP, "run_voids.jsonl")
os.environ["RM_STAGE_LAND"] = "0"
for _k in ("RM_MODLEDGER_WRITER", "RM_MODLEDGER_TOKEN", "RM_ROLE_UNIT"):
    os.environ.pop(_k, None)

import control as _CONTROL           # noqa: E402
_CONTROL.init(os.environ["RM_CONTROL_DB"])
import live_plan as LP               # noqa: E402
import report_cards as RC            # noqa: E402
# A fast add waits only for the plan among the cards; it also waits for the offline stage check of the build of now
# (2026-12-13), whose promises are in selftest_report_cards.py: here that check is planted GREEN.
RC.stage_check = lambda root, mod: {"state": "GREEN", "why": "planted: the offline stage check reads GREEN", "path": ""}
RC.rehearsal_read = lambda root, mod, plan: {"state": "OK", "why": ["planted complete rehearsal"]}
import maturation as M               # noqa: E402
import maturation_autonomy as AUT    # noqa: E402
# site_watch (RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED): the recorder reads the game's quiet readings over a PASS
# or FAIL row's run; these rows record runs on a quiet site, so the fake journal holds one quiet reading
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))
import site_watch  # noqa: E402
M.SITE_READER = lambda game, since, until: [site_watch.quiet_fixture(at=since)]


MOD, VER = "PlanMod", "0.1.0"
BARS = ["fire_spreads", "smoke_rises", "pawns_flee", "settings_switch"]
TESTS = {"sc_front": {"kind": "live_minimal", "stage": "6"}, "sc_room": {"kind": "live_minimal", "stage": "6"},
         "sc_switch": {"kind": "live", "stage": "6"}, "sc_fast": {"kind": "live", "stage": "6", "fast_add": "FA_X"},
         "T_KERNEL": {"kind": "offline", "stage": "2"}}
COMPLETE_STATES = {c: (RC.COMPLETE, "planted") for c in RC.CARDS}


def page(scenarios, matrix, version=VER):
    L = ["# Live plan", "", "version: %s" % version, "", "## Scenarios", "",
         "| scenario | runs | bars | PASS reads | FAIL reads |", "|---|---|---|---|---|"]
    L += ["| %s | %s | %s | %s | %s |" % s for s in scenarios]
    L += ["", "## Matrix", "", "| bar | decided by |", "|---|---|"]
    L += ["| %s | %s |" % m for m in matrix]
    return "\n".join(L) + "\n"


GOOD_SCEN = [("front", "sc_front", "fire_spreads, pawns_flee", "the front crosses the gap; pawns leave", "no cell burns"),
             ("room", "sc_room, sc_fast", "smoke_rises", "smoke reaches the roof", "smoke stays at the floor")]
GOOD_MATRIX = [("fire_spreads", "front"), ("smoke_rises", "room"), ("pawns_flee", "front"),
               ("settings_switch", "offline: T_KERNEL")]


def good():
    return page(GOOD_SCEN, GOOD_MATRIX)


def chk(text, ids=None, version=VER):
    return LP.check(LP.parse(text), BARS if ids is None else ids, version, TESTS)


def sh(*args, cwd):
    p = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("%s: %s" % (" ".join(args), p.stderr))
    return p.stdout


class Repo:
    """A clone with a bare origin, one mod's locked bars and test table, and (optionally) a plan."""

    def __init__(self, plan=None, land=True):
        self.base = tempfile.mkdtemp(dir=_TMP)
        self.origin = os.path.join(self.base, "origin.git")
        self.root = os.path.join(self.base, "clone")
        sh("git", "init", "-q", "--bare", "-b", "main", self.origin, cwd=self.base)
        sh("git", "init", "-q", "-b", "main", self.root, cwd=self.base)
        for k, v in (("user.email", "t@example.invalid"), ("user.name", "t")):
            sh("git", "config", k, v, cwd=self.root)
        sh("git", "remote", "add", "origin", self.origin, cwd=self.root)
        self.put("version/locked_bars.json", json.dumps({"mod": MOD, "version": VER, "ids": BARS}))
        self.put("version/test_table.json", json.dumps({"mod": MOD, "version": VER, "tests": TESTS}))
        self.put("version/stage_record.json", json.dumps({"mod": MOD, "version": VER, "stage": "blind_challenge",
                                                          "moves": []}))
        if plan is not None:
            self.put(LP.PLAN, plan)
        self.commit("seed")
        if land:
            sh("git", "push", "-q", "origin", "main", cwd=self.root)
            sh("git", "fetch", "-q", "origin", cwd=self.root)

    def put(self, rel, text):
        p = os.path.join(self.root, "design", "concepts", MOD, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)

    def commit(self, msg):
        sh("git", "add", "-A", cwd=self.root)
        sh("git", "commit", "-q", "-m", msg, cwd=self.root)


# ------------------------------------------------------------------ the plan
def t_a_plan_decides_every_locked_bar():
    sound = chk(good())
    missing = chk(page(GOOD_SCEN, GOOD_MATRIX[:-1]))
    extra = chk(page(GOOD_SCEN, GOOD_MATRIX + [("not_a_bar", "offline: T_KERNEL")]))
    return (sound == [] and any("settings_switch" in w and "undecided" in w for w in missing)
            and any("not_a_bar" in w and "not locked" in w for w in extra)), {"sound": sound, "missing": missing,
                                                                               "extra": extra}


def t_a_plan_names_real_scenarios_and_checks():
    ghost = chk(page(GOOD_SCEN, [("fire_spreads", "front"), ("smoke_rises", "room"), ("pawns_flee", "front, ghost"),
                                 ("settings_switch", "offline: T_NONE")]))
    live_as_offline = chk(page(GOOD_SCEN, GOOD_MATRIX[:-1] + [("settings_switch", "offline: sc_front")]))
    bad_run = chk(page([("front", "sc_front, T_KERNEL", "fire_spreads, pawns_flee", "a", "b"), GOOD_SCEN[1]],
                       GOOD_MATRIX))
    disagree = chk(page([("front", "sc_front", "fire_spreads", "a", "b"), GOOD_SCEN[1]], GOOD_MATRIX))
    extra_bar = chk(page([("front", "sc_front", "fire_spreads, pawns_flee, smoke_rises", "a", "b"), GOOD_SCEN[1]],
                         GOOD_MATRIX))
    return (any("ghost" in w for w in ghost) and any("T_NONE" in w for w in ghost)
            and any("sc_front" in w and "not an offline check" in w for w in live_as_offline)
            and any("T_KERNEL" in w and "not a live check" in w for w in bad_run)
            and any("pawns_flee" in w and "scenario row does not name" in w for w in disagree)
            and any("smoke_rises" in w and "matrix row" in w for w in extra_bar)), {
        "ghost": ghost, "live_as_offline": live_as_offline, "bad_run": bad_run, "disagree": disagree,
        "extra_bar": extra_bar}


def t_a_bar_may_name_two_offline_checks():
    """A bar decided offline by two checks lists both: `offline: A, offline: B` is two entries, not one."""
    tests = dict(TESTS, T_LOADS={"kind": "offline", "stage": "2"})
    two = LP.check(LP.parse(page(GOOD_SCEN, GOOD_MATRIX[:-1] + [("settings_switch", "offline: T_KERNEL, offline: T_LOADS")])),
                   BARS, VER, tests)
    ghost = LP.check(LP.parse(page(GOOD_SCEN, GOOD_MATRIX[:-1] + [("settings_switch", "offline: T_KERNEL; offline: T_NONE")])),
                     BARS, VER, tests)
    entries = LP.parse(page(GOOD_SCEN, GOOD_MATRIX[:-1] + [("settings_switch", "offline: `T_KERNEL`, offline:T_LOADS")]))[
        "matrix"].get("settings_switch")
    return (two == [] and any("T_NONE" in w for w in ghost) and not any("T_KERNEL" in w for w in ghost)
            and entries == ["offline:T_KERNEL", "offline:T_LOADS"]), {"two": two, "ghost": ghost, "entries": entries}


def t_each_scenario_has_its_readings_before_the_run():
    out = {}
    for name, scen in (("empty", ("front", "sc_front", "fire_spreads, pawns_flee", "", "no cell burns")),
                       ("placeholder", ("front", "sc_front", "fire_spreads, pawns_flee", "a", "<readings that mean FAIL>")),
                       ("same", ("front", "sc_front", "fire_spreads, pawns_flee", "x burns", "x burns"))):
        out[name] = chk(page([scen, GOOD_SCEN[1]], GOOD_MATRIX))
    nobar = chk(page(GOOD_SCEN + [("idle", "sc_switch", "", "a", "b")], GOOD_MATRIX))
    return (any("no PASS" in w for w in out["empty"]) and any("no FAIL" in w for w in out["placeholder"])
            and any("same PASS and FAIL" in w for w in out["same"])
            and any("idle decides no bar" in w for w in nobar)), dict(out, nobar=nobar)


def t_a_plan_is_minimal():
    extra = GOOD_SCEN + [("again", "sc_switch", "fire_spreads", "a", "b")]
    m = [("fire_spreads", "front, again")] + GOOD_MATRIX[1:]
    red = chk(page(extra, m))
    # overlap is allowed: a bar decided twice is fine while each scenario has a bar of its own
    ok_overlap = chk(page([GOOD_SCEN[0], ("room", "sc_room", "smoke_rises, pawns_flee", "a", "b")],
                          [("fire_spreads", "front"), ("smoke_rises", "room"), ("pawns_flee", "front, room"),
                           ("settings_switch", "offline: T_KERNEL")]))
    return any("again is not needed" in w for w in red) and ok_overlap == [], {"red": red, "overlap": ok_overlap}


def t_a_plan_is_of_the_locked_version():
    red = chk(page(GOOD_SCEN, GOOD_MATRIX, version="0.0.9"))
    return any("0.0.9" in w and VER in w for w in red), red


def t_a_plan_is_landed_only_on_origin():
    landed = Repo(good())
    r1 = LP.read(landed.root, MOD)
    unlanded = Repo(good(), land=False)
    sh("git", "push", "-q", "origin", "main", cwd=unlanded.root)     # origin has the tables ...
    unlanded.put(LP.PLAN, good().replace("smoke reaches the roof", "smoke reaches the ridge"))   # ... a newer page
    r2 = LP.read(unlanded.root, MOD)
    absent = Repo(None)
    absent.put(LP.PLAN, good())
    r3 = LP.read(absent.root, MOD)
    blind = Repo(good(), land=False)       # no origin/main ref at all
    r4 = LP.read(blind.root, MOD)
    unreadable = Repo(good())
    tree = sh("git", "rev-parse", "origin/main:design", cwd=unreadable.root).strip()
    os.unlink(os.path.join(unreadable.root, ".git", "objects", tree[:2], tree[2:]))
    r5 = LP.read(unreadable.root, MOD)
    return (r1["state"] == LP.OK and r2["state"] == LP.REFUSED and any("differs" in w for w in r2["why"])
            and r3["state"] == LP.REFUSED and r3["landed"] is False and r4["state"] == LP.CNL
            and r5["state"] == LP.CNL and r5["landed"] is None), {
        "r1": r1, "r2": r2, "r3": r3, "r4": r4, "r5": r5}


def t_read_opens_the_page_once():
    """waste read 106 (2026-12-16): read() opened the page twice, once for the text and once for landed()'s bytes;
    one read serves both, with the same reading (a CRLF page parses as before)."""
    import builtins
    repo = Repo(good())
    crlf = Repo(good().replace("\n", "\r\n"))
    real, opened = builtins.open, []

    def counting(f, *a, **k):
        if str(f).endswith(LP.PLAN):
            opened.append(f)
        return real(f, *a, **k)
    with patch("builtins.open", counting):
        r = LP.read(repo.root, MOD)
    n = len(opened)
    r2 = LP.read(crlf.root, MOD)
    return (n == 1 and r["state"] == LP.OK and r2["state"] == LP.OK), {"page_opens": n, "r": r, "crlf": r2}


# ------------------------------------------------------------------ the gate
OK_PLAN = {"state": "OK", "why": ["planted"], "runs": {"sc_front": "front", "sc_fast": "room"}, "page": "p", "path": ""}


def t_the_live_card_waits_for_the_build_and_offline_cards():
    open_b = dict(COMPLETE_STATES, blind_challenge=(RC.OPEN, "the round is running"))
    g1 = RC.live_card_gate(open_b, OK_PLAN, MOD)
    met = dict(open_b, _met={"blind_challenge": True})
    g2 = RC.live_card_gate(met, OK_PLAN, MOD)
    blind = dict(COMPLETE_STATES, offline_build=(RC.CNL, "git could not be read"))
    g3 = RC.live_card_gate(blind, OK_PLAN, MOD)
    g4 = RC.live_card_gate(COMPLETE_STATES, OK_PLAN, MOD)
    return (g1["state"] == RC.GATE_REFUSED and any("Blind challenge" in w for w in g1["why"])
            and "report_cards.py show" in g1["path"] and g2["state"] == RC.GATE_OPEN and g3["state"] == RC.CNL
            and g4["state"] == RC.GATE_OPEN), {"g1": g1, "g2": g2, "g3": g3, "g4": g4}


def t_the_live_card_waits_for_a_landed_plan():
    absent = {"state": LP.REFUSED, "why": ["there is no live plan"], "path": LP.path_to_pass(MOD)}
    g = RC.live_card_gate(COMPLETE_STATES, absent, MOD)
    blind_plan = {"state": LP.CNL, "why": ["origin/main could not be read"], "path": LP.path_to_pass(MOD)}
    g_cnl = RC.live_card_gate(COMPLETE_STATES, blind_plan, MOD)
    real = RC.live_gate(Repo(None).root, MOD, fx_states=lambda m: COMPLETE_STATES)
    return (g["state"] == RC.GATE_REFUSED and g_cnl["state"] == RC.CNL and real["state"] == RC.GATE_REFUSED
            and all(x in real["path"] for x in ("live_plan.md", "live_plan.py draft", "live_plan.py check"))), {
        "g": g, "g_cnl": g_cnl, "real": real}


def t_a_fast_add_row_waits_only_for_the_plan():
    r = Repo(good())
    open_states = dict(COMPLETE_STATES, offline_build=(RC.OPEN, "a fast add touched it"))
    card_reads = []

    def read_fast_cards(mod):
        card_reads.append(mod)
        return open_states

    # a mod under development with no standing save refuses even a fast add's scene (Standing saves, quiet-range page)
    nosave = RC.live_gate(r.root, MOD, check="sc_fast", fx_states=read_fast_cards)
    man = os.path.join(r.root, "design", "concepts", MOD, "version", "range_saves.json")
    with open(man, "w", encoding="utf-8") as f:
        json.dump({"schema": 1, "mod": MOD, "saves": [{"save": "RM_Range_" + MOD}]}, f)
    fast = RC.live_gate(r.root, MOD, check="sc_fast", fx_states=read_fast_cards)
    plain = RC.live_gate(r.root, MOD, check="sc_front", fx_states=lambda m: open_states)
    noplan = RC.live_gate(Repo(None).root, MOD, check="sc_fast", fx_states=read_fast_cards)
    room_without_fast = ("room", "sc_room", *GOOD_SCEN[1][2:])
    without_fast = Repo(page([GOOD_SCEN[0], room_without_fast], GOOD_MATRIX))
    unplanned = RC.live_gate(without_fast.root, MOD, check="sc_fast", fx_states=read_fast_cards)
    return (nosave["state"] == RC.GATE_REFUSED and any("no standing save" in w for w in nosave["why"])
            and fast["state"] == RC.GATE_OPEN and plain["state"] == RC.GATE_REFUSED
            and noplan["state"] == RC.GATE_REFUSED and unplanned["state"] == RC.GATE_REFUSED
            and any("sc_fast is in no scenario" in w for w in unplanned["why"])
            and not card_reads), {"nosave": nosave, "fast": fast, "plain": plain, "noplan": noplan, "unplanned": unplanned,
                                  "card_reads": card_reads}


def _live_row(root, gate, test="sc_front", verdict="PASS"):
    row = {"test": test, "verdict": "PASS", "outcome": "SUCCESS", "game": "ArchSmall", "mod_sha": "abc",
           "command": "python3 x", "evidence": "e", "site_checked": True, "held": [], "mod_hash": "h",
           "game_build": "1.6", "active_mods": ["ludeon.rimworld"], "tier": "t", "run_started": 1.0}
    if verdict == "FAIL":
        row.update({"verdict": "FAIL", "outcome": "MOD FAILURE", "class": "MOD"})
    old = M.LIVE_GATE
    M.LIVE_GATE = gate
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            rc = M.main(["--root", root, "live-row", MOD, "--item", "I", "--row", json.dumps(row)])
    finally:
        M.LIVE_GATE = old
    early = os.path.join(root, "design", "concepts", MOD, M.EARLY_FILE)
    return rc, out.getvalue(), os.path.exists(early)


def t_live_row_refuses_a_run_the_gate_refuses():
    r = Repo(good())
    refused = lambda root, mod, check=None: RC.live_card_gate(     # noqa: E731
        dict(COMPLETE_STATES, blind_challenge=(RC.OPEN, "running")), LP.read(root, mod), mod, False, check)
    rc1, out1, wrote1 = _live_row(r.root, refused)
    blind = lambda root, mod, check=None: {     # noqa: E731
        "state": RC.CNL, "why": ["git could not be read"], "path": "read again when the cause clears"}
    rc_cnl, out_cnl, wrote_cnl = _live_row(r.root, blind)
    not_in_plan = lambda root, mod, check=None: RC.live_card_gate(     # noqa: E731
        COMPLETE_STATES, LP.read(root, mod), mod, False, check)
    rc2, out2, wrote2 = _live_row(r.root, not_in_plan, test="sc_switch")
    rc3, out3, wrote3 = _live_row(r.root, not_in_plan, test="sc_front")
    return (rc1 == 2 and not wrote1 and "path to pass" in out1 and "report_cards.py show" in out1
            and rc_cnl == 2 and not wrote_cnl and "path to pass: read again" in out_cnl
            and rc2 == 2 and not wrote2 and "in no scenario" in out2
            and rc3 == 0 and wrote3), {
        "1": (rc1, out1[-300:]), "cnl": (rc_cnl, out_cnl[-300:]), "2": (rc2, out2[-300:]), "3": (rc3, out3[-300:])}


def t_an_incomplete_range_refuses_only_the_authorized_pass():
    r = Repo(good())
    incomplete = {"state": "REFUSED", "why": ["saved range incomplete"], "path": "finish the rehearsal"}
    with patch.object(RC, "rehearsal_read", return_value=incomplete):
        authorized = RC.live_gate(r.root, MOD, check="sc_fast", records_run=True)
        passed = _live_row(r.root, None, test="sc_fast")
        failed = _live_row(r.root, None, test="sc_fast", verdict="FAIL")
    rows = M._jsonl(os.path.join(M.mod_dir(r.root, MOD), M.EARLY_FILE)) or []
    return (authorized["state"] == RC.GATE_OPEN and passed[0] == 2 and not passed[2]
            and "path to pass: finish the rehearsal" in passed[1] and failed[0] == 0
            and [(row["test"], row["verdict"]) for row in rows] == [("sc_fast", "FAIL")]), (
        authorized, passed, failed, rows)


def _route(plan_state, live=(), s=None):
    row = {"mod": MOD, "stage": "blind_challenge", "decision": "exit_met", "why": "the round is met",
           "refused_ids": [], "live": list(live)}
    cfg = {"advancing": [MOD], "cap_tokens": 1_000_000, "max_live": 4, "stage_ceiling_tokens": 10_000_000,
           "settle_s": 180, "model": "opus", "_pins": {}, "blind_enabled": True, "blind_cap_tokens": 1_000_000,
           "blind_auto_cycles_per_visit": 1, "enabled": True}
    plan = {"state": plan_state, "why": ["planted %s" % plan_state], "path": LP.path_to_pass(MOD)}
    AUT._route(_TMP, cfg, s or {}, {"stage": "blind_challenge", "live_units": list(live)}, row, VER, lambda m: {}, lambda m: True,
               lambda ids, **k: [], fx_signed=lambda m: True, fx_ticket_runs=lambda i: [],
               fx_cannot_start=lambda *a, **k: None, fx_plan=lambda m: plan)
    return row


def t_the_move_into_in_game_waits_for_the_plan():
    owed = _route(LP.REFUSED)
    blind = _route(LP.CNL)
    goes = _route(LP.OK)
    return (owed.get("aut") != "autocard" and "live_plan.py draft" in (owed.get("steward_need") or owed.get("need") or "")
            and blind.get("decision") == "live_plan_owed" and blind.get("aut") is None
            and goes.get("aut") == "autocard" and goes.get("card_to") == "in_game"), {
        "owed": owed, "blind": blind, "goes": goes}


BUILDER = "rm-detached-bench-rimmandrake-autobuild-planmod-one-bars-1"
JUDGE = "rm-card-look-planmod-1-abc"


def t_an_owed_plan_starts_one_run_or_waits_on_the_builder():
    """OPS_MATURATION_MOD_PAUSED_FYEB_TQUY (2026-12-10 03:30Z): FlowWorks' Blind challenge exit read met with no landed
    plan, so the row read live_plan_owed (a PAUSED mod, the alarm rang) while the mod's own builder run, whose brief
    writes the plan (roles/builder.md, The live plan), was live and landed it two minutes later; with no run live, no
    program ever wrote it (live_plan_owed was in no launch set). Now: a live builder run -> the row waits on it (WAIT,
    never paused); nothing live -> one steward run of kind live_plan, which drafts, checks and lands the plan; another
    run live (a judge) -> the row keeps live_plan_owed until it ends; an unreadable plan launches nothing."""
    s = {"launches": [{"unit": BUILDER, "stage": "offline_build"}]}
    waits = _route(LP.REFUSED, live=[BUILDER], s=s)
    none_live = _route(LP.REFUSED)
    judge = _route(LP.REFUSED, live=[JUDGE], s=s)
    blind = _route(LP.CNL)
    return (waits.get("decision") == "live" and waits.get("decision") in AUT.WAIT
            and BUILDER in (waits.get("waits_on") or "") and waits.get("aut") is None
            and none_live.get("aut") == "steward" and none_live.get("steward_kind") == "live_plan"
            and "live_plan.py check" in (none_live.get("steward_need") or "")
            and judge.get("decision") == "live_plan_owed" and judge.get("aut") is None
            and blind.get("decision") == "live_plan_owed" and blind.get("aut") is None
            and "live_plan.py draft" in AUT.steward_brief(_TMP, MOD, dict(none_live, version=VER))
            ), {"waits": waits, "none_live": none_live, "judge": judge, "blind": blind}


def t_tick_launches_the_owed_plan_once():
    state = {"mods": {}}
    row = {"mod": MOD, "stage": "blind_challenge", "decision": "exit_met", "why": "round met",
           "refused_ids": [], "live": []}
    cfg = {"advancing": [MOD], "cap_tokens": 1_000_000, "max_live": 4, "enabled": True,
           "stage_ceiling_tokens": 10_000_000, "steward_cap_tokens": 100_000, "model": "opus", "_pins": {}}
    facts = {MOD: {"version": VER, "stage": "blind_challenge", "live_units": []}}
    filed, started = [], []

    def file(item, title, why, **kwargs):
        filed.append(title)
        return True, "filed"

    def launch(item, brief, model, cap, seat, **kwargs):
        started.append(brief)
        return 0, "started", "rm-fake-plan"

    fx = {"file": file, "launch_brief": launch, "known": set, "designer_state": lambda m: None,
          "version_locked": lambda m: True, "coverage_signed": lambda m: True,
          "cannot_start": lambda *a, **kw: None, "live_plan": lambda m: {
              "state": LP.REFUSED, "why": ["missing"], "path": LP.path_to_pass(m)}}
    rows, launches = AUT.resolve(_TMP, cfg, state, facts, [row], [], 1000, fx=fx)
    AUT.execute(_TMP, cfg, state, rows, launches, 1000, fx=fx)
    return (len(filed) == len(started) == 1 and "live_plan at blind_challenge" in filed[0]
            and "live_plan.py check" in started[0] and "Do not run any live test" in started[0]
            and row.get("unit") == "rm-fake-plan"), (row, filed, started)


def t_live_gate_cli_exits_by_state():
    codes = {}
    for name, g in (("open", {"state": RC.GATE_OPEN, "why": ["x"], "path": ""}),
                    ("refused", {"state": RC.GATE_REFUSED, "why": ["x"], "path": "do y"}),
                    ("blind", {"state": RC.CNL, "why": ["x"], "path": "z"})):
        real = RC.live_gate
        RC.live_gate = lambda root, mod, check=None, _g=g, **_kw: _g
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                codes[name] = (RC.main(["live-gate", MOD]), out.getvalue())
        finally:
            RC.live_gate = real
    return ([codes[k][0] for k in ("open", "refused", "blind")] == [0, 1, 2]
            and "path to pass: do y" in codes["refused"][1]), codes


def main():
    tests = (t_a_plan_decides_every_locked_bar, t_a_plan_names_real_scenarios_and_checks,
             t_a_bar_may_name_two_offline_checks,
             t_each_scenario_has_its_readings_before_the_run, t_a_plan_is_minimal, t_a_plan_is_of_the_locked_version,
             t_a_plan_is_landed_only_on_origin, t_read_opens_the_page_once, t_the_live_card_waits_for_the_build_and_offline_cards,
             t_the_live_card_waits_for_a_landed_plan, t_a_fast_add_row_waits_only_for_the_plan,
             t_live_row_refuses_a_run_the_gate_refuses, t_an_incomplete_range_refuses_only_the_authorized_pass,
             t_the_move_into_in_game_waits_for_the_plan,
             t_an_owed_plan_starts_one_run_or_waits_on_the_builder,
             t_tick_launches_the_owed_plan_once, t_live_gate_cli_exits_by_state)
    failed = 0
    for t in tests:
        try:
            ok, detail = t()
        except Exception:     # noqa: BLE001  a crash is this test's FAIL
            ok, detail = False, traceback.format_exc()[-1500:]
        print("%-6s %s%s" % ("ok" if ok else "FAIL", t.__name__, "" if ok else "  " + str(detail)[:1500]))
        failed += 0 if ok else 1
    print("%d of %d tests failed" % (failed, len(tests)))
    shutil.rmtree(_TMP, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
