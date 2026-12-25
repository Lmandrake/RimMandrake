#!/usr/bin/env python3
"""selftest_report_cards.py: the promises of design/specs/2026-12-01-stages-are-report-cards/boundary.md.

Each test is named for its promise (boundary_check.py: `t_<promise>`). Every test runs offline: the real code
(report_cards.py, maturation_dispatch.decide, maturation_autonomy's card act) against planted facts, a fake clock, fake
stop orders and kills, a temporary git repository and a temporary control store. No model call, no game.

    python3 src/RimMandrake/rimflow/selftest_report_cards.py [--only t_name,...]     exit 0 all pass, 1 a failure
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")     # control.db_path: a store of its own, never the live one
_TMP = tempfile.mkdtemp(prefix="selftest_report_cards_")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.sqlite")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher_state")
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(_TMP, "maturation_dispatch")
os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(_TMP, "run_voids.jsonl")
os.environ["RM_REFUSAL_DIR"] = os.path.join(_TMP, "refusal_contract")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops_watch")
os.makedirs(os.environ["RM_OPS_WATCH_DIR"], exist_ok=True)

import control as _CONTROL           # noqa: E402
_CONTROL.init(os.environ["RM_CONTROL_DB"])   # decide reads the stage spend and its limit from this store
import control_settings as _SETTINGS  # noqa: E402



def _packet_in(prompt):
    """-> the judge packet that follows the line "Judge packet" of a fake judge's prompt (other text may follow it)."""
    return json.JSONDecoder().raw_decode(prompt.split("\n", 1)[1])[0]


def _pass_of(packet, **extra):
    """A fake judge's well-formed PASS: each bar of the packet's scope in passed, each citing the packet's files
    (judge_beside.validate_verdict refuses a bare PASS and a passed entry with no evidence path)."""
    files = list((packet or {}).get("files") or ())
    passed = [{"clause": c, "evidence": files} for c in (packet or {}).get("scope") or ()]
    return dict({"verdict": "PASS", "passed": passed}, **extra)

def _advance_fixture_mod(db=None):
    """The fixture mod TestMod is on the store's advancing list: the one-mod rule (one_mod_rule.py) admits its runs."""
    _SETTINGS.set_values({"mod_pipeline.advancing": _SETTINGS.setting("mod_pipeline.advancing", p=db) + ["TestMod"]},
                         "selftest: the fixture mod TestMod is on the advancing list", p=db)


_advance_fixture_mod()

import report_cards as RC            # noqa: E402
import judge_beside as JB            # noqa: E402
import fresh_reader as FR            # noqa: E402
import fast_add as FA                # noqa: E402
import refusal_contract as RCON      # noqa: E402
import maturation_dispatch as MD     # noqa: E402
import maturation_autonomy as AUT    # noqa: E402

NOW = 1_800_000_000.0
MOD = "TestMod"
FAILS = []


def ok(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)
    return cond


def cfg(**kw):
    c = {"advancing": [MOD], "cap_tokens": 1_000_000, "max_live": 4, "stage_ceiling_tokens": 10_000_000,
         "settle_s": 180, "model": "opus", "_pins": {}, "blind_enabled": True, "blind_cap_tokens": 1_000_000,
         "blind_auto_cycles_per_visit": 1, "enabled": True}
    c.update(kw)
    return c


def offline_facts(**kw):
    f = {"mod": MOD, "stage": "offline_build", "version": "0.3.0", "owed": "build", "refused_bars": ["B1", "B2"],
         "build_refusals": [], "live_units": [], "last_end": None, "stage_runs": {}, "box_runs": {}, "run_tokens": {},
         "runs_seen": [], "killed": {}, "bar_fp": {"B1": "x", "B2": "y"}}
    f.update(kw)
    return f


class Fx:
    """Fakes for report_cards.observe: the stop orders written, the kills, the acts and sessions of each run."""

    def __init__(self, **kw):
        self.orders, self.kills, self.acts_of, self.session_of = [], [], {}, {}
        self.usage_of, self.pipe, self.ceil = {}, None, None
        self.__dict__.update(kw)

    def fx(self):
        return {"order": lambda units, why: (self.orders.append((list(units), why)) or "act%d" % len(self.orders)),
                "kill": lambda u: (self.kills.append(u) or "1 process(es) killed"),
                "acts": lambda u: list(self.acts_of.get(u, [])), "session": lambda u: self.session_of.get(u),
                "usage": lambda u: self.usage_of.get(u), "pipe_off": lambda mod, stage: self.pipe,
                "ceiling": lambda mod: self.ceil, "progressed": MD.progressed,
                "killed": lambda mod, f, s: sorted(MD.system_killed(f, s))}


def observe(st, facts, rows, fx, now, holds=None):
    rd = {"needs_conductor": []}
    lines = RC.observe(cfg(), st, facts, rows, holds or {}, now, rd, fx.fx())
    return lines, rd


def git(root, *a):
    return subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, check=True).stdout.strip()


def temp_repo():
    root = tempfile.mkdtemp(prefix="cards_repo_", dir=_TMP)
    git(root, "init", "-q")
    git(root, "config", "user.email", "t@example.invalid")
    git(root, "config", "user.name", "t")
    return root


def commit_file(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)
    git(root, "add", rel)
    git(root, "commit", "-q", "-m", "c " + rel)
    return git(root, "rev-parse", "HEAD")


TABLE = {"version": "0.3.0", "tests": {
    "T_OFF": {"id": "T_OFF", "kind": "offline", "stage": "4-5", "file": "tests/t_off.py", "reads": ["src/core.cs"]},
    "T_GAME": {"id": "T_GAME", "kind": "live_minimal", "stage": "6", "file": "tests/t_game.py",
               "reads": ["src/draw.cs"]}}}


# ------------------------------------------------------------------ the cards and the tick
def t_report_cards_use_the_delta_across_versions():
    first = RC.checks_owed(True, ["A", "B"])
    earlier = {"A": {"result": "pass"}, "B": {"result": "pass"}, "C": {"result": "fail"}}
    rel = {"A": False, "B": True, "C": False, "D": False}
    later = RC.checks_owed(False, ["A", "B", "C", "D"], earlier, lambda c, e: rel[c])
    blind = RC.checks_owed(False, ["A"], earlier, lambda c, e: None)
    return ok(first["run"] == ["A", "B"] and not first["carried"]
              and later["carried"] == ["A"] and later["run"] == ["B", "C", "D"] and blind["run"] == ["A"],
              "report-cards-use-the-delta-across-versions: a first version runs every applicable check; a later one "
              "carries the untouched earlier pass and runs the touched, the failed and the new; an unreadable relation "
              "runs again (%s; %s; %s)" % (first, later, blind))


def t_a_complete_card_ends_no_run():
    st = {"mods": {MOD: {"launches": [{"unit": "rm-b1", "stage": "offline_build"}]}}}
    f = offline_facts(owed="ready to advance", refused_bars=[], live_units=["rm-b1"])
    rows, launches = MD.decide(cfg(), st, {MOD: f}, NOW)
    fx = Fx()
    observe(st, {MOD: f}, rows, fx, NOW)
    s = st["mods"][MOD]
    return ok(rows[0]["decision"] == "ready" and rows[0].get("beside") == ["rm-b1"] and not launches
              and not s.get("stopped") and not fx.orders and not fx.kills,
              "a-complete-card-ends-no-run: the Offline build exit met with the builder live reads ready beside it; "
              "nothing launches, no stop, no stop order (%s: %s; launches %s; orders %s)" % (
                  rows[0]["decision"], rows[0].get("why"), launches, fx.orders))


def _route_row(stage, decision, why="every exit test passes"):  # the live plan reads landed (selftest_live_plan_gate.py owns the owed case)
    row = {"mod": MOD, "stage": stage, "decision": decision, "why": why, "refused_ids": [], "live": []}
    s = {}
    AUT._route(_TMP, cfg(), s, {"stage": stage}, row, "0.3.0", lambda m: {}, lambda m: True, lambda ids, **k: [],
               fx_signed=lambda m: True, fx_ticket_runs=lambda i: [], fx_cannot_start=lambda *a, **k: None,
               fx_plan=lambda m: {"state": "OK", "why": ["planted"]})
    return row


def t_a_program_completes_a_card():
    root = temp_repo()
    head = commit_file(root, "design/concepts/%s/version/stage_record.json" % MOD,
                       json.dumps({"stage": "offline_build", "version": "0.3.0", "moves": []}))
    moved = []

    def advance(r, mod, to, by, why, **kw):
        moved.append((to, by, kw.get("confirmed_extra")))
        return {"ok": True}
    text = AUT.card_and_land(root, MOD, "offline_build", "blind_challenge", "every exit test passes", now=NOW,
                             land=lambda subject, rels: "PUBLISHED fake (%s)" % ",".join(rels), advance=advance,
                             head=lambda r: head)
    rec = json.load(open(os.path.join(root, "design/concepts/%s/version/stage_record.json" % MOD)))
    c = (rec.get("cards") or {}).get("offline_build") or {}
    rows = {st: _route_row(st, d) for st, d in (("offline_build", "ready"), ("blind_challenge", "exit_met"),
                                                ("in_game", "exit_met"))}
    return ok(c.get("by") == "program" and c.get("commit") == head and moved
              and moved[0][1] == "RUNNER" and moved[0][2].get("card_by") == "program"
              and moved[0][2].get("card_commit") == head and "PUBLISHED" in text
              and len(rows) == 3
              and all(r.get("aut") == "autocard" and r.get("decision") == "autocard" for r in rows.values()),
              "a-program-completes-a-card: the stage record gets the completion by program with its commit, the move "
              "names it, and each met exit becomes the program's act, not a steward run (%s; %s; %s)" % (
                  c, moved, {k: (v.get("aut"), v.get("decision")) for k, v in rows.items()}))


def t_a_card_is_stamped_on_a_published_commit():
    """The tick's clone commits its ledger lines locally and ./publish replays them onto origin/main with new shas. A card
    stamped on that local HEAD names a commit no other clone has: every reader elsewhere read the card COULD NOT LOOK
    ("git diff exited 128"), and the tick never completes a card that reads COULD NOT LOOK again (WreckedMachines'
    Offline build card on 8ebba02ec09b, 2026-12-12, a dispatch clone's 'ledger: ops_watch' commit). The card is stamped
    on the newest commit that HEAD shares with origin/main."""
    root = temp_repo()
    published = commit_file(root, "design/concepts/%s/version/stage_record.json" % MOD,
                            json.dumps({"stage": "offline_build", "version": "0.3.0", "moves": []}))
    git(root, "update-ref", "refs/remotes/origin/main", published)
    local = commit_file(root, "infrastructure/state/ledger/events/RUNNER.jsonl", "{}\n")

    def advance(r, mod, to, by, why, **kw):
        return {"ok": True}
    AUT.card_and_land(root, MOD, "offline_build", "blind_challenge", "every exit test passes", now=NOW,
                      land=lambda subject, rels: "PUBLISHED fake", advance=advance)
    c = (json.load(open(os.path.join(root, "design/concepts/%s/version/stage_record.json" % MOD))).get("cards")
         or {}).get("offline_build") or {}
    on_main = RC.published_head(root)
    git(root, "update-ref", "refs/remotes/origin/main", local)
    level = RC.published_head(root)
    return ok(c.get("commit") == published and on_main == published and level == local,
              "a-card-is-stamped-on-a-published-commit: a local ledger commit on top of origin/main is not the stamp "
              "(stamped %s, published %s, local %s; level clone reads %s)" % (
                  str(c.get("commit"))[:12], published[:12], local[:12], str(level)[:12]))


def t_an_unmet_reading_completes_nothing():
    out = []
    for reading, commit in (({"met": False, "steward": "confirms it met"}, "a" * 40), ({"met": None}, "a" * 40),
                            ({"met": "yes"}, "a" * 40), ({"met": True}, None), ({"met": True}, "not a commit")):
        rec = {"version": "0.3.0"}
        state, c = RC.complete_card(rec, "in_game", reading, commit, NOW)
        out.append((state, c, rec.get("cards")))
    good = RC.complete_card({"version": "0.3.0"}, "in_game", {"met": True}, "b" * 40, NOW)
    return ok(all(c is None and cards is None for _s, c, cards in out) and out[1][0] == RC.CNL
              and out[0][0] == RC.OPEN and out[3][0] == RC.CNL and good[0] == RC.COMPLETE,
              "an-unmet-reading-completes-nothing: not met, could not be read, a steward's word, no commit: nothing "
              "is completed; could not read is COULD NOT LOOK (%s)" % [x[0] for x in out])


def t_a_completion_on_an_older_commit_counts_by_the_delta_only():
    root = temp_repo()
    a = commit_file(root, "src/core.cs", "one")
    rec = {"version": "0.3.0"}
    RC.complete_card(rec, "offline_build", {"met": True}, a, NOW)
    reads = RC.exit_reads(TABLE, "offline_build")
    b = commit_file(root, "src/draw.cs", "a drawing file the offline exit does not read")
    on_b = RC.card_state(rec, "offline_build", b, RC.git_touched(root, reads))
    c = commit_file(root, "src/core.cs", "two")
    on_c = RC.card_state(rec, "offline_build", c, RC.git_touched(root, reads))
    lost = RC.card_state(rec, "offline_build", "f" * 40, RC.git_touched(root, reads))
    return ok(on_b[0] == RC.COMPLETE and on_c[0] == RC.OPEN and lost[0] == RC.CNL and "src/core.cs" in reads,
              "a-completion-on-an-older-commit-counts-by-the-delta-only: complete on A reads complete at B (nothing "
              "it reads changed), open at C (its read changed), COULD NOT LOOK on an unknown commit (%s; %s; %s)" % (
                  on_b, on_c, lost))


def t_whole_version_build_launch_gets_all_owed_bars():
    mod = "Ignition"
    bars = [f"B{i}" for i in range(8)]
    settings = cfg(advancing=[mod], build_batch_bars=6)
    current = {mod: offline_facts(mod=mod, version="0.1.0", refused_bars=bars)}
    later = {mod: offline_facts(mod=mod, version="0.2.0", refused_bars=bars)}
    row, launches = MD.decide(settings, {}, current, NOW)
    other, other_launches = MD.decide(settings, {}, later, NOW)
    return ok(launches == other_launches == [mod] and "batch" not in row[0]
              and other[0].get("batch") == bars[:4],
              "whole-version-build-launch-gets-all-owed-bars: the listed version takes all bars and a later version "
              "keeps the configured split (%s; %s)" % (row[0].get("batch"), other[0].get("batch")))


def t_one_builder_run_for_a_version():
    st = {"mods": {MOD: {}}}
    rows, launches = MD.decide(cfg(), st, {MOD: offline_facts()}, NOW)
    first = (rows[0]["decision"], list(launches))
    st["mods"][MOD]["launches"] = [{"unit": "rm-b1", "stage": "offline_build"}]
    rows, launches = MD.decide(cfg(), st, {MOD: offline_facts(live_units=["rm-b1"])}, NOW + 60)
    second = (rows[0]["decision"], list(launches))
    st2 = {"mods": {MOD: {}}}
    rows, launches = MD.decide(cfg(stage_ceiling_tokens=10), st2, {MOD: offline_facts(stage_runs={"rm-old": 50})}, NOW)
    third = (rows[0]["decision"], list(launches))
    return ok(first == ("launch", [MOD]) and second == ("live", []) and third[1] == [],
              "one-builder-run-for-a-version: a builder starts on open work with nothing live; never a second beside "
              "a live one; none past a real stop (%s; %s; %s)" % (first, second, third))


def blind_facts(**kw):
    f = {"mod": MOD, "stage": "blind_challenge", "version": "0.3.0", "owed": "cycle", "cycle": 1, "visit_first": 1,
         "exit": {"state": "absent"}, "live_units": ["rm-b1"], "last_end": None, "box_runs": {}, "run_tokens": {},
         "runs_seen": [], "killed": {}, "certificate": {"ok": True}}
    f.update(kw)
    return f


def t_a_judge_owed_and_not_asked_is_started():
    st = {"mods": {MOD: {"launches": [{"unit": "rm-b1", "stage": "offline_build"}]}}}
    rows, launches = MD.decide(cfg(), st, {MOD: blind_facts()}, NOW)
    beside = (rows[0]["decision"], rows[0].get("beside"), list(launches), rows[0].get("why"))
    st2 = {"mods": {MOD: {}}}
    rows, launches = MD.decide(cfg(), st2, {MOD: blind_facts(live_units=["rm-judge"])}, NOW)
    judge = (rows[0]["decision"], list(launches))
    fence = MD.one_run_fence({MOD: {"own_live": ["rm-b1"]}}, [dict(mod=MOD, beside=["rm-b1"], decision="launch")],
                             [MOD])
    # a red certificate with the builder live: the builder is repairing it, so no judge and no second builder start
    st3 = {"mods": {MOD: {"launches": [{"unit": "rm-b1", "stage": "offline_build"}]}}}
    red = {"ok": False, "rows": [{"status": "REFUSED", "bar": "B1", "test": "T1", "clause": "c", "observed": "red",
                                    "would_pass": "green", "smallest_fix": "fix it"}]}
    rows, launches = MD.decide(cfg(), st3, {MOD: blind_facts(certificate=red)}, NOW + 7200)
    red_cert = (rows[0]["decision"], list(launches))
    return ok(beside[0] in ("launch", "cert_rerun") and beside[1] == ["rm-b1"] and MOD in beside[2]
              and judge == ("live", []) and fence == [MOD] and red_cert == ("live", []),
              "a-judge-owed-and-not-asked-is-started: the blind card's judge is started beside the live builder run "
              "(the one-run fence lets it by); a live judge is not started twice; a red certificate with the builder "
              "live starts nothing (%s; %s; %s; %s)" % (beside, judge, fence, red_cert))


def t_an_id_only_repair_does_not_hold_the_blind_look():
    # DirectSun's source-name repair must observe its retry before the repair job itself ends.
    unit = "rm-codex-job-pipeline-repair"
    f = blind_facts(live_units=[unit], id_units=[unit])
    rows, launches = MD.decide(cfg(), {"mods": {MOD: {}}}, {MOD: f}, NOW)
    ok(rows[0]["decision"] in ("launch", "cert_rerun") and MOD in launches,
       "an-id-only-repair-does-not-hold-the-blind-look: an item-id association is no stage worker")
    explicit = blind_facts(live_units=[unit], id_units=[])
    rows, launches = MD.decide(cfg(), {"mods": {MOD: {}}}, {MOD: explicit}, NOW)
    ok(rows[0]["decision"] == "live" and not launches,
       "an-id-only-repair-does-not-hold-the-blind-look: an explicit mod worker still holds the look")


def t_a_hand_launched_builder_gets_its_judge_beside():
    # Ignition 0.1.0, 2026-12-03 4:21 PM PST: the Conductor launched the version's builder by hand (detached_helper, item
    # RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR); the tick knew only its own launches as builders, so it read
    # the run as a foreign writer and waited ("live (wait) for 95 min ... (blind cycle 1)"): the blind card's judge never
    # started beside it and the live gate could not open while the builder lived
    unit = "rm-detached-bench-rimmandrake-build-ignition-first-version-1"
    runs = [{"unit": unit, "live": True, "item": "RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR"},
            {"unit": "rm-fix-1", "live": True, "item": "RIMMANDRAKE_FIX_IGNITION_SMOKE_PAINT_ORDINAL"}]
    lf = MD.live_unit_facts(runs[:1])
    rows, launches = MD.decide(cfg(), {"mods": {MOD: {}}}, {MOD: blind_facts(**lf)}, NOW)
    hand = (rows[0]["decision"], rows[0].get("beside"), list(launches))
    rows, launches = MD.decide(cfg(), {"mods": {MOD: {}}}, {MOD: blind_facts(**MD.live_unit_facts(runs))}, NOW)
    fixer = (rows[0]["decision"], list(launches))
    return ok(lf.get("build_units") == [unit] and hand[0] in ("launch", "cert_rerun") and hand[1] == [unit]
              and MOD in hand[2] and fixer == ("live", []),
              "a-hand-launched-builder-gets-its-judge-beside: a live run on the mod whose item's verb is BUILD (the "
              "version's builder, launched by the tick or by hand) gets the blind card's judge beside it; another live "
              "run on the mod (a fix) still holds the judge (%s; %s)" % (hand, fixer))


def t_a_refused_card_look_whose_loop_passed_is_looked_again():
    """Ignition 2026-12-03 4:57 PM PST: the tick's card look of cycle 1 REFUSED (CALIBRATED: a repair starts); the judge
    loop repaired and its validation look (code_fix) PASSED on the new head, but that look is not the card's cycle look
    and writes no cycle record. The tick read only the card look's REFUSE and paused for the Conductor. The loop passed,
    so a fresh card look on HEAD is owed (it writes the cycle record), as after a real stop with tries left."""
    unit = "rm-card-look-testmod-1-aaaaaaaaaaaa"
    at0 = NOW - 7200
    stamp = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))      # noqa: E731

    def run(fixes):
        x = {"cycle": 1, "visit_id": "0.3.0#1", "at": at0, "program_look": True, "unit": unit, "cap_tokens": 1_000_000}
        st = {"mods": {MOD: {"blind_auto": [x]}}}
        refused = {"sealed": True, "kind": "blind_round", "verdict": "REFUSE", "starts_fix": True,
                   "calibration_status": "CALIBRATED", "look_id": "LOOK-1", "at": stamp(NOW - 5400)}
        rows, launches = MD.decide(cfg(), st, {MOD: blind_facts(live_units=[], look_ends=[], look_rows=[refused],
                                                                fix_look_rows=fixes)}, NOW)
        return rows[0], list(launches)

    def fix(verdict, at):
        return {"sealed": True, "kind": "code_fix", "verdict": verdict, "look_id": "LOOK-F", "at": stamp(at),
                "calibration_status": "CALIBRATED"}

    passed = run([fix("REFUSE", NOW - 3600), fix("PASS", NOW - 600)])
    # DirectSun 2026-12-11 2:27 PM PST: the judge loop wrote its own record, cause "validated" (it refused inv_settings,
    # repaired it and its validation look passed), and the tick read that record as STOPPED and paused the mod
    x = {"cycle": 1, "visit_id": "0.3.0#1", "at": at0, "program_look": True, "unit": unit, "cap_tokens": 1_000_000}
    v_rows, v_launches = MD.decide(cfg(), {"mods": {MOD: {"blind_auto": [x]}}}, {MOD: blind_facts(
        live_units=[], look_rows=[], fix_look_rows=[], look_ends=[
            {"kind": "judge_loop", "cause": "validated", "unit": unit, "at": stamp(NOW - 600), "stopped": {},
             "needs_conductor": [], "looks": ["LOOK-1", "LOOK-2"]}])}, NOW)
    validated = v_rows[0]["decision"] in ("launch", "cert_rerun") and MOD in list(v_launches)
    circle = MD.loop_passed({"fix_look_rows": []}, {"cause": "circle", "at": stamp(NOW - 600)})
    still = run([fix("PASS", NOW - 3600), fix("REFUSE", NOW - 600)])
    before = run([fix("PASS", NOW - 6000)])
    # a time that cannot be read cannot be placed after the refusal: no fresh look on a blind read (could_not_look_lint)
    blind_end = MD.loop_passed({"fix_look_rows": [fix("PASS", NOW - 600)]},
                               {"cause": "look_refuse", "at": "not a time"})
    blind_row = MD.loop_passed({"fix_look_rows": [fix("PASS", NOW - 600), dict(fix("REFUSE", 0), at="not a time")]},
                               {"cause": "look_refuse", "at": stamp(NOW - 5400)})
    if not validated or circle is not False:
        return ok(False, "a-refused-card-look-whose-loop-passed-is-looked-again: a judge loop record with cause "
                         "'validated' must get a fresh card look (got decision %r), and a 'circle' record must not "
                         "(got %r)" % (v_rows[0].get("decision"), circle))
    return ok(passed[0]["decision"] in ("launch", "cert_rerun") and MOD in passed[1]
              and still[0]["decision"] == "stopped" and not still[1]
              and before[0]["decision"] == "stopped" and not before[1]
              and blind_end is False and blind_row is True,
              "a-refused-card-look-whose-loop-passed-is-looked-again: a card look that REFUSED and whose judge loop's "
              "newest validation look after it PASSED gets a fresh card look on HEAD; a loop whose newest look refused, "
              "or a PASS older than the refusal, or a refusal whose time cannot be read, still stops; a loop row whose "
              "time cannot be read is not placed after the refusal (%s; %s; %s; blind end %s; blind row %s)" % (
                  (passed[0]["decision"], passed[1]), (still[0]["decision"], still[1]),
                  (before[0]["decision"], before[1]), blind_end, blind_row))


def t_a_stopped_look_is_read_by_its_cause():
    """The tick's look launched cycle 1 and ended STOPPED: its judge_loop record says why. Ignition 2026-12-03 read
    'ended and wrote no record' on a real_stop (the fixer found the refused fault already repaired) and paused."""
    unit = "rm-card-look-testmod-1-aaaaaaaaaaaa"
    at0 = NOW - 7200

    def run(events, looks=(), **entry):
        x = dict({"cycle": 1, "visit_id": "0.3.0#1", "at": at0, "program_look": True, "unit": unit,
                  "cap_tokens": 1_000_000}, **entry)
        st = {"mods": {MOD: {"blind_auto": [x]}}}
        rows, launches = MD.decide(cfg(), st, {MOD: blind_facts(live_units=[], look_ends=events,
                                                                look_rows=list(looks))}, NOW)
        return rows[0], list(launches), x

    def look_row(verdict, at=NOW - 3600, **kw):
        return dict({"sealed": True, "kind": "blind_round", "verdict": verdict, "starts_fix": False,
                     "calibration_status": "UNTESTED", "look_id": "LOOK-2",
                     "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))}, **kw)

    def ev(cause, at=NOW - 3600, **kw):
        return dict({"kind": "judge_loop", "look_kind": "blind_round", "mod": MOD, "cause": cause,
                     "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at)),
                     "commit": "b" * 40, "looks": ["LOOK-1"], "repairs": []}, **kw)

    none = run([])
    stale = run([ev("real_stop", at=at0 - 60, why="an older look")])
    real = run([ev("real_stop", unit=unit, why="fault_not_present_at_baseline: already repaired")])
    legacy = run([ev("real_stop", why="fault_not_present_at_baseline: already repaired")])
    spent = run([ev("real_stop", unit=unit, why="again")], stopped_before=["rm-x1", "rm-x2"])
    circle = run([ev("circle", unit=unit, needs_conductor=["stop 2: fault key B1/x returned"])])
    loop_reading = run([ev("loop_reading", unit=unit)])
    spend = run([ev("spend_line", unit=unit, why="the blind_challenge card reached its spend line")])
    other = run([ev("real_stop", unit="rm-card-look-testmod-1-cccccccccccc", why="another look")])
    untested = run([], looks=[look_row("REFUSE")])
    untested_spent = run([], looks=[look_row("REFUSE")], stopped_before=["rm-x1", "rm-x2"])
    old_look = run([], looks=[look_row("REFUSE", at=at0 - 60)])
    loop_wins = run([ev("circle", unit=unit, needs_conductor=["stop 3"])], looks=[look_row("REFUSE")])
    entry = MD.card_look_entry({"cycle": 1, "visit_id": "0.3.0#1", "cap": 5,
                                "retry_of": dict(real[2], stopped_before=["rm-x0"]), "retry_kind": "stopped"},
                               NOW, "rm-new")
    entry_k = MD.card_look_entry({"cycle": 1, "visit_id": "0.3.0#1", "cap": 5, "retry_of": real[2],
                                  "retry_kind": "killed"}, NOW, "rm-new")
    said = lambda r: "%s %s" % (r[0].get("why"), r[0].get("need"))       # noqa: E731
    root = tempfile.mkdtemp(dir=_TMP)
    vf = os.path.join(root, MD.LOOK_RECORD % MOD)
    os.makedirs(os.path.dirname(vf))
    with open(vf, "w") as fh:
        fh.write(json.dumps({"sealed": True, "kind": "blind_round", "verdict": "REFUSE"}) + "\nnot json\n"
                 + json.dumps(ev("real_stop", why="w")) + "\n" + json.dumps(dict(ev("circle"), look_kind="live_game"))
                 + "\n")
    read = MD.loop_events(root, MOD, "blind_round")
    read_looks = MD.look_rows(root, MOD, "blind_round")
    checks = [
        ("the reader takes only the kind's judge_loop records", [e.get("why") for e in read] == ["w"]
         and MD.loop_events(root, "NoSuchMod", "blind_round") == []),
        ("the look reader takes only the kind's sealed look rows", [r.get("verdict") for r in read_looks] == ["REFUSE"]
         and MD.look_rows(root, "NoSuchMod", "blind_round") == []),
        ("no record at all still reads 'wrote no record'", none[0]["decision"] == "stopped"
         and "wrote no record" in said(none) and not none[1]),
        ("a record older than the launch is not this look's", stale[0]["decision"] == "stopped"
         and "wrote no record" in said(stale)),
        ("a real stop relaunches a fresh look, named as such", real[0]["decision"] == "launch" and MOD in real[1]
         and real[0].get("retry_kind") == "stopped" and real[0].get("retry_of", {}).get("unit") == unit
         and "fault_not_present_at_baseline" in said(real)),
        ("an older record with no unit is matched by time", legacy[0]["decision"] == "launch"),
        ("a real stop with its tries spent stops and names the record, not 'no record'",
         spent[0]["decision"] == "stopped" and "wrote no record" not in said(spent)
         and "real_stop" in said(spent) and "verdicts.jsonl" in said(spent) and not spent[1]),
        ("a circle stops for the Conductor and names the circle", circle[0]["decision"] == "stopped"
         and "circle" in said(circle) and "stop 2" in said(circle) and not circle[1]),
        ("a loop reading stops for the Conductor and names its record", loop_reading[0]["decision"] == "stopped"
         and "loop_reading" in said(loop_reading) and "verdicts.jsonl" in said(loop_reading)
         and "Conductor" in (loop_reading[0].get("need") or "")
         and "wrote no record" not in said(loop_reading) and not loop_reading[1]),
        ("the card's spend line stops and says so", spend[0]["decision"] == "stopped"
         and "spend line" in said(spend) and "wrote no record" not in said(spend) and not spend[1]),
        ("another unit's record is not this look's", other[0]["decision"] == "stopped"
         and "wrote no record" in said(other)),
        ("a REFUSE from an UNTESTED brief with tries left relaunches a fresh look (calibrating first if needed)",
         untested[0]["decision"] == "launch" and MOD in untested[1]
         and untested[0].get("retry_kind") == "stopped" and untested[0].get("retry_of", {}).get("unit") == unit
         and "UNTESTED" in said(untested)),
        ("a REFUSE from an UNTESTED brief with tries spent stops naming the calibration",
         untested_spent[0]["decision"] == "stopped" and "wrote no record" not in said(untested_spent)
         and "UNTESTED" in said(untested_spent) and "calibrate" in said(untested_spent) and not untested_spent[1]),
        # RIMMANDRAKE_REWORD_CHART_PAUSE_NAMES_WHO_ACTS_NOT_HOLDING_FOR_USER: his chart read this pause as a wait for
        # him, and "a paid run" as a wait for spend. The row names the Conductor and the smallest act that clears it.
        ("an uncalibrated refusal at spent tries names the Conductor and its smallest act (one more look; the tick "
         "calibrates the brief itself), not spend",
         "the Conductor" in (untested_spent[0].get("need") or "") and "paid" not in said(untested_spent)
         and "refusal_contract.py calibrate" not in (untested_spent[0].get("act") or "")
         and "calibrates the look judges' brief itself" in (untested_spent[0].get("act") or "")
         and "./pipe add %s launch_tries -1" % MOD in (untested_spent[0].get("act") or "")),
        ("a look row older than the launch is not this look's", "wrote no record" in said(old_look)),
        ("the loop record wins over the look row it began with", "circle" in said(loop_wins)),
        ("the relaunch's book entry carries the stops before it", entry.get("stopped_before") == ["rm-x0", unit]
         and entry.get("unit") == "rm-new" and not entry.get("killed_before")),
        ("the relaunch of a killed look carries its kills", entry_k.get("killed_before") == [unit]
         and not entry_k.get("stopped_before")),
        ("a card look's relaunch is a fresh look, never a session resume (the apply step takes launch_card_look)",
         MD.resume_kw(real[0]) == {} and MD.resume_kw({"retry_of": {"unit": "rm-holder-1"}}) == {"resume": "rm-holder-1"}),
    ]
    bad = [name for name, good in checks if not good]
    return ok(not bad, "a-stopped-look-is-read-by-its-cause: a card look that ended STOPPED is read by its judge_loop "
              "record's cause (real stop: a fresh look while tries are left; circle and loop reading: the Conductor; "
              "spend line: stopped, said); only a look with no record reads 'wrote no record' (failed: %s; rows %s)"
              % (bad, [(n, r[0].get("decision"), (r[0].get("why") or "")[:90]) for n, r in
                       (("none", none), ("real", real), ("spent", spent), ("circle", circle), ("spend", spend))]))


def t_a_clear_answers_the_stopped_look_it_read():
    """Ignition 2026-12-07: `maturation_dispatch.py clear Ignition` at 12:17 AM PST lifted only an old stored stop. The
    circle stop of look rm-card-look-ignition-1-37c47ab3730f is derived on each tick from its blind_auto entry and its
    judge_loop record, and clear kept that entry (a card look has no detached record), so the tick read the same stop
    again at 12:21 AM PST. A clear now answers each ended card look: its end at or before the clear gets a fresh look
    on HEAD; an end recorded after the clear still stops."""
    import contextlib
    import io
    unit = "rm-card-look-testmod-1-cccccccccccc"
    end_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 3600))
    circle = {"kind": "judge_loop", "look_kind": "blind_round", "mod": MOD, "cause": "circle", "at": end_at,
              "unit": unit, "commit": "b" * 40, "looks": ["LOOK-1"], "repairs": [],
              "needs_conductor": ["fault key returned"]}
    x = {"cycle": 1, "visit_id": "0.3.0#1", "at": NOW - 7200, "program_look": True, "unit": unit,
         "cap_tokens": 1_000_000}

    def tick(state, events):
        rows, launches = MD.decide(cfg(), state, {MOD: blind_facts(live_units=[], look_ends=events)}, NOW)
        return rows[0], list(launches)

    before = tick({"mods": {MOD: {"blind_auto": [dict(x)]}}}, [circle])
    sd = tempfile.mkdtemp(prefix="clear_answers_", dir=_TMP)
    was = os.environ.get("RM_MATURATION_DISPATCH_DIR")
    try:
        os.environ["RM_MATURATION_DISPATCH_DIR"] = sd
        with open(os.path.join(sd, "state.json"), "w") as fh:
            json.dump({"mods": {MOD: {"blind_auto": [dict(x)]}}}, fh)
        with patch.object(MD.DH, "read_record", return_value=None), patch.object(MD.time, "time", return_value=NOW), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = MD.main(["clear", MOD, "--why", "selftest: the circle was answered"])
        with open(os.path.join(sd, "state.json")) as fh:
            cleared = json.load(fh)
    finally:
        if was is None:
            os.environ.pop("RM_MATURATION_DISPATCH_DIR", None)
        else:
            os.environ["RM_MATURATION_DISPATCH_DIR"] = was
    after = tick(cleared, [circle])
    later = dict(circle, at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 60)))
    entry = cleared["mods"][MOD]["blind_auto"][-1]
    new_end = tick({"mods": {MOD: {"blind_auto": [dict(entry, cleared_at=NOW - 1800)]}}}, [later])
    return ok(before[0]["decision"] == "stopped" and rc == 0
              and after[0]["decision"] == "launch" and MOD in after[1]
              and after[0].get("retry_kind") == "stopped" and (after[0].get("retry_of") or {}).get("unit") == unit
              and entry.get("cleared_at") == NOW and new_end[0]["decision"] == "stopped" and not new_end[1],
              "a-clear-answers-the-stopped-look-it-read: a circle stops; after `clear` the next tick launches a fresh "
              "look on HEAD for the look whose end the clear answered; an end recorded after the clear stops again "
              "(before=%s; rc=%s; after=%s %s; new_end=%s)" % (
                  before[0]["decision"], rc, after[0]["decision"], (after[0].get("why") or "")[:120],
                  new_end[0]["decision"]))


def t_no_card_look_starts_under_an_uncalibrated_brief():
    """ExplosiveKnockback 0.3.0, 2026-12-06: the tick launched a card look (about 1.5 M tokens) under a blind_round
    brief that read UNTESTED; its REFUSE could start nothing, and the tick paused for a hand calibration. The tick now
    calibrates the look judges' brief in its own unit first, and starts no card look until the brief reads CALIBRATED."""
    cal = {f: "CALIBRATED" for f in MD.LOOK_CAL_FAMILIES}
    unt = dict(cal, blind_round="UNTESTED")
    key = "blind_round:k1,code_fix:k2"

    def lc(status, **kw):
        return dict({"status": status, "key": key, "book": None, "result": None, "live": False, "landed": None}, **kw)

    def run(look_cal, execute=False):
        st = {"mods": {MOD: {}}}
        rows, launches = MD.decide(cfg(), st, {MOD: blind_facts(live_units=[], look_cal=look_cal)}, NOW)
        looks, cals = [], []
        if execute and MOD in launches:
            fx = {"judge_unit_runner": lambda *a, **k: looks.append(a), "known": lambda: {"X"},
                  "look_cal": lambda fams, k, code=None: (cals.append((list(fams), k)) or (0, "STARTED rm-look-cal-1",
                                                                                 "rm-look-cal-1"))}
            with patch.object(MD, "launch_card_look", lambda *a, **k: (looks.append(a) or (0, "STARTED", "rm-card"))):
                MD.execute(_TMP, cfg(), st, rows, launches, NOW, fx)
        return rows[0], list(launches), looks, cals

    book_path = os.path.join(MD.look_cal_dir(), "book.json")
    if os.path.exists(book_path):
        os.remove(book_path)
    ready = run(lc(cal))
    untested, u_launch, u_looks, u_cals = run(lc(unt), execute=True)
    with open(book_path) as fh:
        book = json.load(fh)
    live = run(lc(unt, book={"key": key, "unit": "rm-look-cal-1", "tries": 1}, live=True))
    failed = run(lc(unt, book={"key": key, "unit": "rm-look-cal-1", "tries": 1},
                    result={"unit": "rm-look-cal-1", "status": {"blind_round": "FAILED", "code_fix": "CALIBRATED"},
                            "published": "abc1234"}))
    syncing = run(lc(unt, book={"key": key, "unit": "rm-look-cal-1", "tries": 1}, landed=False,
                     result={"unit": "rm-look-cal-1", "status": cal, "published": "abc1234"}))
    spent = run(lc(unt, book={"key": key, "unit": "rm-look-cal-2", "tries": MD.CS.setting("mod_pipeline.look_cal_tries")},
                   result={"unit": "rm-look-cal-2", "error": "RuntimeError: calibrate exit 1"}))
    new_brief = run(lc(unt, book={"key": "blind_round:old,code_fix:old", "unit": "rm-look-cal-2",
                                  "tries": MD.CS.setting("mod_pipeline.look_cal_tries")}))
    blind = run({"error": "OSError: the registry"})
    with open(book_path, "w") as fh:      # the booked unit was killed before its result: it spends no try
        json.dump({"key": key, "unit": "rm-look-cal-killed", "at": NOW - 600, "tries": 1}, fh)
    run(lc(unt, book={"key": key, "unit": "rm-look-cal-killed", "tries": 1}), execute=True)
    with open(book_path) as fh:
        after_kill = json.load(fh)
    checks = [
        ("a CALIBRATED brief launches the card look", ready[0]["decision"] == "launch" and MOD in ready[1]
         and not ready[0].get("look_cal_key")),
        ("an UNTESTED brief starts the calibration unit and no card look",
         MOD in u_launch and untested.get("decision") == "live" and untested.get("waits_on") == "rm-look-cal-1"
         and u_cals == [(list(MD.LOOK_CAL_FAMILIES), key)] and not u_looks),
        ("the launch is booked against the brief's key", book.get("key") == key and book.get("unit") == "rm-look-cal-1"
         and book.get("tries") == 1),
        ("a live calibration unit holds the card look", live[0]["decision"] == "live" and not live[1]
         and "rm-look-cal-1" in live[0]["why"]),
        ("a FAILED calibration stops and names the brief's repair, no look", failed[0]["decision"] == "stopped"
         and "FAILED" in failed[0]["why"] and "judge_beside.py" in (failed[0].get("need") or "") and not failed[1]),
        ("a published calibration that this tree has not synced waits", syncing[0]["decision"] == "live"
         and "not synced" in syncing[0]["why"] and not syncing[1]),
        ("the tries on one brief spent: stopped, saying why", spent[0]["decision"] == "stopped"
         and "calibrate exit 1" in spent[0]["why"] and not spent[1]),
        ("a changed brief is calibrated again", new_brief[0]["decision"] == "launch" and new_brief[0].get("look_cal_key")
         == key),
        ("an unreadable registry launches nothing", blind[0]["decision"] == "blind" and not blind[1]),
        ("a unit killed before its result spends no try", after_kill.get("tries") == 1
         and after_kill.get("unit") == "rm-look-cal-1"),
    ]
    bad = [name for name, good in checks if not good]
    return ok(not bad, "no-card-look-starts-under-an-uncalibrated-brief: the tick calibrates the look judges' brief in "
              "its own unit before a card look, waits for it, stops on FAILED or spent tries, and launches the look "
              "only on CALIBRATED (failed: %s; %s)" % (bad, [(r[0].get("decision"), (r[0].get("why") or "")[:100]) for r in
                                                            (ready, live, failed, syncing, spent, new_brief, blind)]
                                                          + [(untested.get("decision"), untested.get("why"))]))


def t_the_calibration_unit_publishes_its_rows():
    """The calibration unit's body (look_cal_worker): calibrate --model in its own pool clone, publish the rows it
    changed by path, and write the result the tick reads; a calibrate that fails publishes nothing and says why."""
    reg = "infrastructure/state/judge_calibration"

    def clone_with_rows():
        c = tempfile.mkdtemp(prefix="look_cal_clone_", dir=_TMP)
        os.makedirs(os.path.join(c, reg))
        for fam in MD.LOOK_CAL_FAMILIES:
            with open(os.path.join(c, reg, fam + ".json"), "w") as fh:
                json.dump({"status": "UNTESTED"}, fh)
        return c

    def runner_for(clone, calibrate_rc=0, verdict="CALIBRATED"):
        calls = []

        def run(argv, cwd=None, **kw):
            calls.append(list(argv))
            if "calibrate" in argv:
                if calibrate_rc == 0:
                    for fam in argv[argv.index("--model") + 1].split(","):
                        with open(os.path.join(clone, reg, fam + ".json"), "w") as fh:
                            json.dump({"status": verdict}, fh)
                return subprocess.CompletedProcess(argv, calibrate_rc, "blind_round %s\n" % verdict, "")
            if argv[:2] == ["git", "status"]:
                return subprocess.CompletedProcess(argv, 0, "".join(" M %s/%s.json\n" % (reg, f)
                                                                    for f in MD.LOOK_CAL_FAMILIES), "")
            if argv[0] == "./publish":
                return subprocess.CompletedProcess(argv, 0, "PUBLISHED abcdef1234\n", "")
            raise AssertionError(argv)
        return run, calls

    fams = list(MD.LOOK_CAL_FAMILIES)
    c1 = clone_with_rows()
    run1, calls1 = runner_for(c1)
    k = MD.look_cal_key(RCON.load_calibration(os.path.join(c1, reg))["families"], c1)     # the brief the tick reads
    good = MD.look_cal_worker(fams, k, "rm-look-cal-9", runner=run1, take=lambda item: (c1, "made"))
    with open(os.path.join(MD.look_cal_dir(), "result.json")) as fh:
        written = json.load(fh)
    pub = [a for a in calls1 if a[0] == "./publish"]
    c2 = clone_with_rows()
    run2, calls2 = runner_for(c2, calibrate_rc=1)
    bad = MD.look_cal_worker(fams, k, "rm-look-cal-10", runner=run2, take=lambda item: (c2, "made"))
    c3 = clone_with_rows()
    run3, _calls3 = runner_for(c3, verdict="FAILED")
    failed = MD.look_cal_worker(fams, k, "rm-look-cal-11", runner=run3, take=lambda item: (c3, "made"))
    return ok(good["published"] == "abcdef1234" and good["status"] == {f: "CALIBRATED" for f in fams}
              and not good["error"] and written["unit"] == "rm-look-cal-9"
              and pub and all("%s/%s.json" % (reg, f) in pub[0] for f in fams)
              and ["--model", ",".join(fams)] == [a for a in calls1 if "calibrate" in a][0][-2:]
              and bad["error"] and "calibrate exit 1" in bad["error"] and not bad["published"]
              and not [a for a in calls2 if a[0] == "./publish"]
              and failed["status"] == {f: "FAILED" for f in fams} and failed["published"] == "abcdef1234",
              "the-calibration-unit-publishes-its-rows: calibrate --model in a pool clone, the changed rows published "
              "by path, the result written; a failed calibrate publishes nothing and says why; a FAILED row is "
              "published as read (%s; %s; %s)" % (good, bad, failed))


def t_the_calibration_unit_calibrates_the_brief_the_tick_reads():
    """Ignition 2026-12-07 6:05 AM PST: stopped at blind_challenge, "calibrated 2 times and gave no CALIBRATED row". The
    tick runs in ~/rm/dispatch under the verified-pointer overlay, so it (and the card look it launches) reads
    judge_beside.py at the pointer's bytes (key b347538ad3b5669e), while the unit calibrated its pool clone at
    origin/main (rows at c05ba83a731dbf82): two CALIBRATED publishes the tick could never read. The unit now lays the
    code of the commit the tick runs, checks its brief hash against the key before it spends, calibrates, puts the clone
    back and publishes only the asked families' rows; a unit that would calibrate another hash names itself, spends
    nothing, and the tick counts no try for it."""
    reg = "infrastructure/state/judge_calibration"
    brief = "src/RimMandrake/rimflow/judge_beside.py"
    fams = list(MD.LOOK_CAL_FAMILIES)
    c = tempfile.mkdtemp(prefix="look_cal_code_", dir=_TMP)

    def git(*a):
        return subprocess.run(["git", "-C", c, *a], capture_output=True, text=True, check=True).stdout.strip()

    git("init", "-q", "-b", "main")
    git("config", "user.email", "selftest@example.invalid")
    git("config", "user.name", "selftest")
    os.makedirs(os.path.join(c, reg))
    os.makedirs(os.path.dirname(os.path.join(c, brief)))
    with open(os.path.join(c, brief), "w") as fh:
        fh.write("POINTER = 1\n")
    for fam in fams + ["other_family"]:
        with open(os.path.join(c, reg, fam + ".json"), "w") as fh:
            json.dump({"brief": [brief], "status": "UNTESTED"}, fh)
    git("add", "-A")
    git("commit", "-q", "-m", "pointer")
    pointer = git("rev-parse", "HEAD")
    rows = RCON.load_calibration(os.path.join(c, reg))["families"]
    key = MD.look_cal_key(rows, c)
    with open(os.path.join(c, brief), "w") as fh:
        fh.write("MAIN = 2\n")
    git("commit", "-q", "-am", "main moves the brief")
    main_key = MD.look_cal_key(rows, c)

    def runner_for():
        calls, seen = [], []

        def run(argv, cwd=None, **kw):
            calls.append(list(argv))
            if "calibrate" in argv:
                with open(os.path.join(c, brief)) as fh:
                    seen.append(fh.read())
                for fam in argv[argv.index("--model") + 1].split(",") + ["other_family"]:
                    row = dict(rows[fam], status="CALIBRATED" if fam in fams else "UNTESTED",
                               hash=RCON.brief_hash([brief], c))
                    with open(os.path.join(c, reg, fam + ".json"), "w") as fh:
                        json.dump(row, fh)
                return subprocess.CompletedProcess(argv, 0, "blind_round CALIBRATED\n", "")
            if argv[0] == "./publish":
                return subprocess.CompletedProcess(argv, 0, "PUBLISHED abcdef1234\n", "")
            return subprocess.run(argv, cwd=cwd, **kw)
        return run, calls, seen

    run1, calls1, seen1 = runner_for()
    good = MD.look_cal_worker(fams, key, "rm-look-cal-21", runner=run1, take=lambda item: (c, "made"), code=pointer)
    pub = [a for a in calls1 if a[0] == "./publish"]
    with open(os.path.join(c, brief)) as fh:
        after = fh.read()
    left = git("status", "--porcelain", "--", brief, "%s/other_family.json" % reg)
    git("checkout", "-q", "HEAD", "--", reg)
    run2, calls2, _seen2 = runner_for()
    wrong = MD.look_cal_worker(fams, key, "rm-look-cal-22", runner=run2, take=lambda item: (c, "made"))
    with open(os.path.join(c, brief)) as fh:
        after_wrong = fh.read()

    def lc(**kw):
        return dict({"status": {f: "UNTESTED" for f in fams}, "key": key, "book": None, "result": None, "live": False,
                     "landed": None}, **kw)
    said = MD.look_cal_said(lc(book={"key": key, "unit": "rm-look-cal-22", "tries": 1}, result=wrong))
    book_path = os.path.join(MD.look_cal_dir(), "book.json")
    with open(book_path, "w") as fh:
        json.dump({"key": key, "unit": "rm-look-cal-22", "at": NOW - 600, "tries": 1}, fh)
    with open(os.path.join(MD.look_cal_dir(), "result.json"), "w") as fh:
        json.dump(wrong, fh)
    sent = []
    MD.look_cal_launch({"mod": MOD, "look_cal_key": key, "look_cal_families": fams, "look_cal_code": pointer}, NOW,
                       {"look_cal": lambda f, k, code=None: (sent.append((k, code)) or (0, "STARTED u", "rm-look-cal-23"))})
    with open(book_path) as fh:
        booked = json.load(fh)
    os.remove(book_path)
    rows_d, launches = MD.decide(cfg(), {"mods": {MOD: {}}}, {MOD: blind_facts(live_units=[], look_cal=lc(code=pointer))},
                                 NOW)
    checks = [
        ("the brief's two hashes differ (the fixture is the fault)", key != main_key),
        ("the unit calibrated the bytes of the commit the tick runs", seen1 == ["POINTER = 1\n"]
         and not good.get("error") and good.get("status") == {f: "CALIBRATED" for f in fams}),
        ("the unit's result names the key it calibrated", good.get("calibrated_key") == key),
        ("the clone is put back after the calibration", after == "MAIN = 2\n" and not left),
        ("only the asked families' rows are published", pub and all("%s/%s.json" % (reg, f) in pub[0] for f in fams)
         and "%s/other_family.json" % reg not in pub[0]),
        ("a unit at another hash spends nothing and names itself", not [a for a in calls2 if "calibrate" in a]
         and wrong.get("key_mismatch") and "rm-look-cal-22" in (wrong.get("error") or "")
         and after_wrong == "MAIN = 2\n" and not wrong.get("published")),
        ("the tick stops on it as the unit's fault, not the brief's", said and said[0] == "stopped"
         and "rm-look-cal-22" in said[1] and "look_cal_worker" in (said[2] or "")),
        ("the tick counts no try for it", booked.get("tries") == 1),
        ("the tick hands the unit the commit it runs", sent == [(key, pointer)]
         and rows_d[0].get("look_cal_code") == pointer and MOD in launches),
    ]
    bad = [name for name, good_ in checks if not good_]
    return ok(not bad, "the-calibration-unit-calibrates-the-brief-the-tick-reads: the unit lays the tick's running "
              "code, checks the key before it spends, publishes only its families' rows; a unit at another hash names "
              "itself and costs no try (failed: %s; good=%s; wrong=%s; said=%s; booked=%s; sent=%s)"
              % (bad, {k: good.get(k) for k in ("error", "status", "calibrated_key")}, wrong.get("error"), said,
                 booked, sent))


def t_a_failed_line_item_opens_its_cards():
    rec = {"version": "0.3.0", "stage": "pre_human", "moves": [{"from": "in_game", "to": "pre_human", "at": "x"}]}
    before = json.dumps(rec, sort_keys=True)
    RC.complete_card(rec, "offline_build", {"met": True}, "a" * 40, NOW)
    RC.complete_card(rec, "in_game", {"met": True}, "a" * 40, NOW)
    reds = RC.cards_reading(TABLE, ["T_GAME"])
    states = {c: RC.card_state(rec, c, "a" * 40, lambda a, b: False, reds.get(c, ())) for c in ("offline_build",
                                                                                                  "in_game")}
    return ok(reds == {"in_game": ["T_GAME"]} and states["in_game"][0] == RC.OPEN
              and states["offline_build"][0] == RC.COMPLETE and rec["stage"] == "pre_human"
              and len(rec["moves"]) == len(json.loads(before)["moves"]),
              "a-failed-line-item-opens-its-cards: a red in-game line item opens the In-game card only; the record "
              "does not move back (%s; %s)" % (reds, states))


def t_the_walk_brief_waits_for_the_other_cards():
    done = {c: (RC.COMPLETE, "") for c in RC.CARDS}
    one_open = dict(done, in_game=(RC.OPEN, "line item T_GAME went red"))
    one_open["_met"] = {}
    row = {"mod": MOD, "stage": "pre_human", "decision": "not_offline"}
    waits = AUT._cards_wait(_TMP, row, "0.3.0", lambda m: one_open)
    row2 = {"mod": MOD, "stage": "pre_human", "decision": "not_offline"}
    goes = AUT._cards_wait(_TMP, row2, "0.3.0", lambda m: dict(done))
    row3 = {"mod": MOD, "stage": "pre_human", "decision": "not_offline"}
    redo = AUT._cards_wait(_TMP, row3, "0.3.0", lambda m: dict(one_open, _met={"in_game": True}))
    # with all earlier cards complete and the builder still live, _route marks the walk-brief reader beside the builder
    row4 = {"mod": MOD, "stage": "pre_human", "decision": "not_offline", "why": "", "refused_ids": [], "live": ["rm-b1"]}
    s4 = {"launches": [{"unit": "rm-b1", "stage": "offline_build"}]}
    AUT._route(_TMP, cfg(), s4, {"stage": "pre_human", "live_units": ["rm-b1"]}, row4, "0.3.0", lambda m: {},
               lambda m: True, lambda ids, **k: [], fx_signed=lambda m: True, fx_ticket_runs=lambda i: [],
               fx_cannot_start=lambda *a, **k: None, fx_walk_prep=lambda *a, **k: [], fx_cards=lambda m: dict(done))
    return ok(waits is True and row["decision"] == "cards_open" and goes is False and row2["decision"] == "not_offline"
              and redo is True and row3.get("aut") == "autocard" and row3.get("card") == "in_game"
              and row3.get("card_to") is None and row4.get("beside") == ["rm-b1"],
              "the-walk-brief-waits-for-the-other-cards: an open In-game card holds the walk brief; all complete lets "
              "it start (beside a live builder); an open card whose exit reads met again is completed again with no "
              "move (%s; %s; %s; beside=%s)" % (
                  row.get("why"), row2["decision"], (row3.get("aut"), row3.get("card")), row4.get("beside")))


def t_an_earlier_card_met_again_completes_in_a_later_stage():
    # Ignition 0.1.0, 2026-12-03: the Offline build card was completed on 88a1be1b, a later change opened it, and its
    # certificate read green again on the published head; the mod stood in Stages 4 and 5, where no tick ever completed
    # it again, so `live-gate` stayed REFUSED (only the walk-brief stage re-completed a met open card)
    done = {c: (RC.COMPLETE, "") for c in RC.CARDS}
    opened = dict(done, offline_build=(RC.OPEN, "completed on 88a1be1b8027, and a change since touches what its exit reads"),
                  blind_challenge=(RC.OPEN, "Blind challenge has no completion"))
    args = (lambda m: {}, lambda m: True, lambda ids, **k: [])
    kw = dict(fx_signed=lambda m: True, fx_ticket_runs=lambda i: [], fx_cannot_start=lambda *a, **k: None,
              fx_walk_prep=lambda *a, **k: [])
    row = {"mod": MOD, "stage": "blind_challenge", "decision": "cycle_unfinished", "why": "", "refused_ids": []}
    AUT._route(_TMP, cfg(), {}, {"stage": "blind_challenge"}, row, "0.3.0", *args,
               fx_cards=lambda m: dict(opened, _met={"offline_build": True}), **kw)
    # its own card (Blind challenge) is never completed by this path: it completes by its own exit
    row2 = {"mod": MOD, "stage": "blind_challenge", "decision": "cycle_unfinished", "why": "", "refused_ids": []}
    AUT._route(_TMP, cfg(), {}, {"stage": "blind_challenge"}, row2, "0.3.0", *args,
               fx_cards=lambda m: dict(opened, offline_build=(RC.COMPLETE, ""), _met={"blind_challenge": True}), **kw)
    # an earlier card that reads not met stays open and the stage goes on as before
    row3 = {"mod": MOD, "stage": "blind_challenge", "decision": "cycle_unfinished", "why": "", "refused_ids": []}
    AUT._route(_TMP, cfg(), {}, {"stage": "blind_challenge"}, row3, "0.3.0", *args,
               fx_cards=lambda m: dict(opened, _met={}), **kw)
    return ok(row.get("aut") == "autocard" and row.get("card") == "offline_build" and row.get("card_to") is None
              and row2.get("card") != "blind_challenge" and row3.get("aut") != "autocard",
              "an-earlier-card-met-again-completes-in-a-later-stage: in Stages 4 and 5 an open Offline build card whose "
              "exit reads met again is completed again with no move; the stage's own card is not; an unmet one stays "
              "open (%s; %s; %s)" % ((row.get("aut"), row.get("card"), row.get("card_to")), row2.get("card"),
                                     row3.get("aut")))


def t_a_card_opened_again_after_its_completion_gets_a_new_try():
    # Ignition 0.1.0, 2026-12-04: the program completed the Blind challenge card on d291fc9020bd (PUBLISHED 06cc4c973d9);
    # later commits changed Ignition's source and opened it again. The redo's act key held only the constant "its exit
    # reads met on the mod now", so the new completion read as the same act tried before and the tick paused the mod
    # ("was tried and the record still reads it open"). A card opened again against a new completion is a new state.
    done = {c: (RC.COMPLETE, "") for c in RC.CARDS}
    args = (lambda m: {}, lambda m: True, lambda ids, **k: [])
    kw = dict(fx_signed=lambda m: True, fx_ticket_runs=lambda i: [], fx_cannot_start=lambda *a, **k: None,
              fx_walk_prep=lambda *a, **k: [])

    def key(opened_why, stage="in_game"):
        row = {"mod": MOD, "stage": stage, "decision": "exit_not_met", "why": "", "refused_ids": []}
        st = dict(done, blind_challenge=(RC.OPEN, opened_why), in_game=(RC.OPEN, "In-game acceptance has no completion"),
                  pre_human=(RC.OPEN, "Walk brief has no completion"), _met={"blind_challenge": True})
        AUT._route(_TMP, cfg(), {}, {"stage": stage}, row, "0.1.0", *args, fx_cards=lambda m: st, **kw)
        return row.get("aut"), row.get("card"), row.get("steward_key")
    first = key("completed on ae5e668ed5b2, and a change since touches what its exit reads")
    again = key("completed on d291fc9020bd, and a change since touches what its exit reads")
    same = key("completed on d291fc9020bd, and a change since touches what its exit reads")
    # the walk-brief stage's redo (_cards_wait) keys the same way
    def wkey(opened_why):
        row = {"mod": MOD, "stage": "pre_human", "decision": "not_offline"}
        st = dict(done, in_game=(RC.OPEN, opened_why), _met={"in_game": True})
        AUT._cards_wait(_TMP, row, "0.1.0", lambda m: st)
        return row.get("aut"), row.get("steward_key")
    w1, w2 = wkey("completed on aaaa11112222, and a change since"), wkey("completed on bbbb11112222, and a change since")
    return ok(first[:2] == ("autocard", "blind_challenge") and again[:2] == first[:2] and first[2] != again[2]
              and again[2] == same[2] and w1[0] == w2[0] == "autocard" and w1[1] != w2[1],
              "a-card-opened-again-after-its-completion-gets-a-new-try: a card that a later change opened again after "
              "a landed completion is a new act (new key); the same open reading keeps its key, so a completion that "
              "did not stick still pauses (%s; %s; %s; %s; %s)" % (first, again, same, w1, w2))


def live_facts(unit="rm-b1", **kw):
    f = offline_facts(live_units=[unit], **kw)
    return {MOD: f}


def t_a_hold_reaches_a_live_run():
    st = {"mods": {MOD: {}}}
    fx = Fx(acts_of={"rm-b1": [NOW - 100]})
    holds = {MOD: {"mod": MOD, "said": "hold it"}}
    observe(st, live_facts(), [], fx, NOW, holds)
    observe(st, live_facts(), [], fx, NOW + 60, holds)
    rows, launches = MD.decide(cfg(advancing=[]), st, live_facts(), NOW + 60)
    # pipe off also reaches a live run as one stop order
    st_off = {"mods": {MOD: {}}}
    fx_off = Fx(acts_of={"rm-b2": [NOW - 100]}, pipe="off by hand")
    observe(st_off, live_facts("rm-b2"), [], fx_off, NOW, {})
    # an unreadable hold (COULD NOT LOOK) never writes a stop order
    st_bad = {"mods": {MOD: {}}}
    fx_bad = Fx(acts_of={"rm-b3": [NOW - 100]})
    observe(st_bad, live_facts("rm-b3"), [], fx_bad, NOW, {MOD: {"mod": MOD, "said": "err", "unreadable": True}})
    # Control store scope isolation (blind judge #2 #11): mod stop order carries scope='mod:TestMod',
    # owner-hold order carries scope='hold:TestMod' so `pipe on all` does not clear an owner hold
    import control as CTL
    db = os.path.join(tempfile.mkdtemp(prefix="ctl_scope_", dir=_TMP), "control.sqlite")
    CTL.init(db)
    a_mod = CTL.order_runs(["rm-m1"], RC.STOP_MODE, "pipe off TestMod", p=db, now=NOW, kind="stop",
                           scope="mod:%s" % MOD)
    a_hold = CTL.order_runs(["rm-h1"], RC.STOP_MODE, "his hold on TestMod", p=db, now=NOW, kind="stop",
                            scope="hold:%s" % MOD)
    scope_ok = (a_mod.get("scope") == "mod:%s" % MOD and a_hold.get("scope") == "hold:%s" % MOD)
    # run_acts reads mod-ledger acts via env.RM_CONTROL_MOD when rec has no top-level 'mod' (blind judge #2 #12)
    rrepo = tempfile.mkdtemp(prefix="acts_mod_", dir=_TMP)
    os.makedirs(os.path.join(rrepo, "infrastructure/state/ledger/events"), exist_ok=True)
    with open(os.path.join(rrepo, "infrastructure/state/ledger/events/BENCH.jsonl"), "w", encoding="utf-8") as fh:
        fh.write("")
    ldir = os.path.join(rrepo, "design/concepts/%s/ledger" % MOD)
    os.makedirs(ldir, exist_ok=True)
    with open(os.path.join(ldir, "HOLDER.L1.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"run": "rm-env1", "kind": "test.run", "ts": RC.iso(NOW + 10)}) + "\n")
    env_rec = {"unit": "rm-env1", "item": "ITEM_X", "seat": "BENCH", "at": NOW,
               "env": {"RM_CONTROL_MOD": MOD}}
    env_acts = RC.run_acts("rm-env1", root=rrepo, record=lambda _u: env_rec)
    return ok(len(fx.orders) == 1 and fx.orders[0][0] == ["rm-b1"] and "his hold" in fx.orders[0][1]
              and not launches and "rm-b1" in st["mods"][MOD].get("stop_ordered", {})
              and len(fx_off.orders) == 1 and "pipe off" in fx_off.orders[0][1] and not fx_bad.orders
              and scope_ok and env_acts == [float(NOW + 10)],
              "a-hold-reaches-a-live-run: his hold or a pipe off writes ONE stop order to a live run and starts "
              "nothing; an unreadable hold writes none; scope isolated & RM_CONTROL_MOD acts read "
              "(%s; scope_ok=%s; env_acts=%s)" % (fx.orders, scope_ok, env_acts))


def t_a_passed_spend_line_reaches_a_live_run():
    st = {"mods": {MOD: {}}}
    fx = Fx(acts_of={"rm-b1": [NOW - 100]}, ceil="30M spent at the offline build, past the 20M ceiling")
    lines, rd = observe(st, live_facts(), [], fx, NOW)
    observe(st, live_facts(), [], fx, NOW + 60)
    facts = live_facts(stage_runs={"rm-b1": 25_000_000})
    read25 = lambda u: [(NOW, 25_000_000)] if u == "rm-b1" else None     # noqa: E731  the live run's read spend
    over = MD.live_ceiling(cfg(stage_ceiling_tokens=20_000_000), {"mods": {MOD: {}}}, facts, MOD, live_usage=read25)
    under = MD.live_ceiling(cfg(stage_ceiling_tokens=30_000_000), {"mods": {MOD: {}}}, facts, MOD, live_usage=read25)
    # Growing live transcript spend when stage_runs is still below ceiling (blind judge #2 #9):
    facts_live = live_facts(stage_runs={"rm-b1": 5_000_000})
    over_live = MD.live_ceiling(cfg(stage_ceiling_tokens=20_000_000), {"mods": {MOD: {}}}, facts_live, MOD,
                                live_usage=lambda u: [(NOW, 24_000_000)] if u == "rm-b1" else None)
    # In-game live run already counted in box_runs['6'] at its 12M cap with 9M live transcript spend must NOT
    # double-count (12M + 9M = 21M > 20M) and must return None; growing to 22M past 20M DOES trigger ceiling.
    ig_facts = {"mod": MOD, "stage": "in_game", "version": "0.3.0", "live_units": ["rm-ig-1"],
                "stage_runs": {}, "box_runs": {"6": {"rm-ig-1": 12_000_000}}, "run_tokens": {},
                "runs_seen": [], "killed": {}}
    ig_under = MD.live_ceiling(cfg(stage_ceiling_tokens=20_000_000), {"mods": {MOD: {}}}, {MOD: ig_facts}, MOD,
                               live_usage=lambda u: [(NOW, 9_000_000)] if u == "rm-ig-1" else None)
    ig_over = MD.live_ceiling(cfg(stage_ceiling_tokens=20_000_000), {"mods": {MOD: {}}}, {MOD: ig_facts}, MOD,
                              live_usage=lambda u: [(NOW, 22_000_000)] if u == "rm-ig-1" else None)
    # Offline live run counted via s['launches'] cap (12M, not yet in stage_runs) with 9M transcript spend must NOT
    # double-count either.
    off_st = {"mods": {MOD: {"launches": [{"unit": "rm-b1", "stage": "offline_build", "cap_tokens": 12_000_000}]}}}
    off_no_sr = live_facts(stage_runs={})
    off_under = MD.live_ceiling(cfg(stage_ceiling_tokens=20_000_000), off_st, off_no_sr, MOD,
                                live_usage=lambda u: [(NOW, 9_000_000)] if u == "rm-b1" else None)
    needs = [x for x in rd["needs_conductor"] if "spend line" in x]
    return ok(len(fx.orders) == 1 and len(needs) == 1 and over and under is None and over_live
              and ig_under is None and bool(ig_over) and off_under is None,
              "a-passed-spend-line-reaches-a-live-run: the live spend past the ceiling is read (incl. live "
              "transcript growth, no double-count at in_game or launches cap); one stop order and ONE NEEDS "
              "CONDUCTOR line (%s; %s; over=%s; under=%s; over_live=%s; ig_under=%s; ig_over=%s; off_under=%s)"
              % (fx.orders, needs, over, under, over_live, ig_under, ig_over, off_under))


def t_a_live_builders_launch_cap_is_not_its_spend():
    """RIMMANDRAKE_SIZE_BUILDER_STOP_FROM_MEASURED_TOKENS_PER_BAR, 5:47 PM PST 2026-12-02: a pilot builder launched at a
    75M line took the whole line as its cap (holder_cap), the status page placed it at that cap, a 0.1M landing run sat
    beside it, and the stage read 75.1M "spent" four minutes in: a stop order on a reservation. A fresh stage with one
    live builder reads only that builder's real spend; a live run whose spend cannot be read is could-not-look (no
    stop order), unless the spend that is read passes the line by itself."""
    import probe_result as PR
    line = 75_000_000
    st = {"mods": {MOD: {"launches": [{"unit": "rm-b1", "stage": "offline_build", "cap_tokens": line}]}}}
    facts = live_facts(stage_runs={"rm-b1": line, "rm-l1": 100_000})
    c = cfg(stage_ceiling_tokens=line)
    real = MD.live_ceiling(c, st, facts, MOD, live_usage=lambda u: [(NOW, 1_500_000), (NOW + 60, 500_000)]
                           if u == "rm-b1" else None)
    over = MD.live_ceiling(c, st, facts, MOD, live_usage=lambda u: [(NOW, 80_000_000)] if u == "rm-b1" else None)
    blind = MD.live_ceiling(c, st, facts, MOD, live_usage=lambda u: None)
    beside = live_facts(stage_runs={"rm-b1": line, "rm-l1": 76_000_000})
    read_over = MD.live_ceiling(c, st, beside, MOD, live_usage=lambda u: None)
    return ok(real is None and isinstance(over, str) and "80" in over
              and isinstance(blind, PR.Answer) and not blind.ok
              and isinstance(read_over, str) and "76" in read_over,
              "a-live-builders-launch-cap-is-not-its-spend: the builder at its 75M cap with 2M read reads under the "
              "line; 80M read stops; unread is could-not-look; 76M read beside it stops (real=%r; over=%r; "
              "blind=%r; read_over=%r)" % (real, over, blind, read_over))


def t_a_run_that_does_not_take_the_order_is_cut():
    st = {"mods": {MOD: {}}}
    fx = Fx(acts_of={"rm-b1": [NOW - 100]},
            usage_of={"rm-b1": [(NOW - 200, 500), (NOW + 15, 300), (NOW + 25, 200), (NOW + 90, 150)]})
    holds = {MOD: {"mod": MOD}}
    observe(st, live_facts(), [], fx, NOW, holds)
    fx.acts_of["rm-b1"] = [NOW - 100, NOW + 10]
    observe(st, live_facts(), [], fx, NOW + 60, holds)
    one = list(fx.kills)
    fx.acts_of["rm-b1"] = [NOW - 100, NOW + 10, NOW + 70]
    observe(st, live_facts(), [], fx, NOW + 120, holds)
    observe(st, live_facts(), [], fx, NOW + 180, holds)
    sp = st["mods"][MOD].get("kill_split", {}).get("rm-b1") or {}
    return ok(one == [] and fx.kills == ["rm-b1"] and sp.get("kept") == 1000 and sp.get("in_flight") == 150
              and "rm-b1" in st["mods"][MOD].get("cut", {}),
              "a-run-that-does-not-take-the-order-is-cut: one act after the order cuts nothing; two cut it once from "
              "outside, and only what follows its last act is void (%s; %s)" % (fx.kills, sp))


def t_a_kill_gives_back_only_the_attempt_in_flight():
    import probe_result as PR
    sp = RC.kill_split([(100, 400), (200, 300), (300, 250)], [150, 210], killed_at=320)
    none = RC.kill_split([(100, 400)], [], killed_at=320)
    blind = RC.kill_split(None, [150])
    blind_acts_none = RC.kill_split([(100, 400)], None)
    blind_acts_cnl = RC.kill_split([(100, 400)], PR.could_not_look("shard unreadable"))
    f = offline_facts(killed={"rm-k": {"why": "killed"}}, stage_runs={"rm-k": 950, "rm-ok": 100})
    s = {"kill_split": {"rm-k": sp}}
    counted = MD.offline_tokens(f, s)
    whole = MD.offline_tokens(f, {"kill_split": {"rm-k": blind}})
    unread = MD.offline_tokens(f, {})
    return ok(sp["kept"] == 700 and sp["in_flight"] == 250 and none["kept"] == 0 and "unmeasured" in blind
              and "unmeasured" in blind_acts_none and "unmeasured" in blind_acts_cnl
              and counted == 800 and whole == 1050 and unread == 100,
              "a-kill-gives-back-only-the-attempt-in-flight: the tokens to the last recorded act stay on the stage, "
              "only those after it go back; a split read UNMEASURED (usage or acts) gives back nothing "
              "(%s; acts_none=%s; acts_cnl=%s)" % (sp, blind_acts_none, blind_acts_cnl))


def t_the_rows_of_a_killed_run_stand():
    rows = [{"check": "T_GAME", "result": "PASS", "build": "b1"}, {"check": "T_X", "result": "PASS"}]
    acc = RC.killed_run_account(rows, [100, 200], [(50, 10), (150, 10), (250, 10)], killed_at=260)
    st = {"mods": {MOD: {"launches": [{"unit": "rm-b1", "stage": "offline_build"}],
                         "cut": {"rm-b1": {"at": NOW}}}}}
    MD.decide(cfg(), st, live_facts(), NOW)
    rows2, _l = MD.decide(cfg(), st, {MOD: offline_facts(last_end=NOW + 1)}, NOW + 400)
    s = st["mods"][MOD]
    return ok([r["check"] for r in acc["stand"]] == ["T_GAME"] and acc["void_attempt"]["after"] == 200
              and not s.get("stopped") and "VOID" in str((s.get("last_run") or {}).get("not_judged")),
              "the-rows-of-a-killed-run-stand: its rows with a build identity stand; the attempt in flight is void, "
              "and the cut run's end spends no trial (%s; %s; %s)" % (acc["stand"], acc["void_attempt"],
                                                                      s.get("last_run")))


def t_a_live_run_is_read_each_hour_and_not_ended():
    st = {"mods": {MOD: {}}}
    fx = Fx(acts_of={"rm-b1": [NOW - 10]})
    rows = [{"mod": MOD, "stage": "offline_build", "refused_ids": ["B1"]}]
    observe(st, live_facts(), rows, fx, NOW)
    l1, rd1 = observe(st, live_facts(), rows, fx, NOW + 3601)
    fx.acts_of["rm-b1"] = [NOW - 10, NOW + 4000]
    l2, rd2 = observe(st, live_facts(), rows, fx, NOW + 7300)
    l3, rd3 = observe(st, live_facts(), rows, fx, NOW + 7400)
    return ok(len(rd1["needs_conductor"]) == 1 and not rd2["needs_conductor"] and not rd3["needs_conductor"]
              and not fx.orders and not fx.kills,
              "a-live-run-is-read-each-hour-and-not-ended: an hour with the same open set and no act is ONE line and no "
              "stop order; an hour with an act is none (%s; %s)" % (rd1["needs_conductor"], rd2["needs_conductor"]))


def t_a_segment_is_judged_as_a_run_is_today():
    st = {"mods": {MOD: {}}}
    scopes_seen = []
    fx = Fx(acts_of={"rm-b1": [NOW - 10]}, session_of={"rm-b1": "s1"})
    fx_d = fx.fx()
    fx_d["order"] = lambda units, why, scope=None: (
        fx.orders.append((list(units), why)) or scopes_seen.append(scope) or "act%d" % len(fx.orders))
    rows = [{"mod": MOD, "stage": "offline_build", "refused_ids": ["B1", "B2"], "bar_fp": {"B1": "x", "B2": "y"}}]
    rd0 = {"needs_conductor": []}
    RC.observe(cfg(), st, live_facts(), rows, {}, NOW, rd0, fx_d)
    fx.session_of["rm-b1"] = "s2"
    rd1 = {"needs_conductor": []}
    RC.observe(cfg(), st, live_facts(), rows, {}, NOW + 60, rd1, fx_d)
    st2 = {"mods": {MOD: {}}}
    fx2 = Fx(acts_of={"rm-b1": [NOW - 10]}, session_of={"rm-b1": "s1"})
    observe(st2, live_facts(), rows, fx2, NOW)
    fx2.session_of["rm-b1"] = "s2"
    rows_b = [{"mod": MOD, "stage": "offline_build", "refused_ids": ["B2"], "bar_fp": {"B1": "z", "B2": "y"}}]
    l2, rd2 = observe(st2, live_facts(), rows_b, fx2, NOW + 60)
    return ok(len(fx.orders) == 1 and len(rd1["needs_conductor"]) == 1 and not fx2.orders
              and not rd2["needs_conductor"] and scopes_seen == ["segment:%s" % MOD],
              "a-segment-is-judged-as-a-run-is-today: a segment that ends with the open set it started with gets the "
              "stop order (scope-isolated) and one line; one that closed a line item gets neither "
              "(%s; %s; scopes=%s)" % (fx.orders, fx2.orders, scopes_seen))


def t_a_segment_that_crosses_stages_or_acts_is_not_a_rename():
    """Replay of WreckedMachines builder rm-detached-bench-rimmandrake-autobuild-wreckedmachines-on-1796536771
    (ct_000710, 2026-12-06 5:21 AM PST): segment 1 started in offline_build with refused_ids=['mod_built'], landed
    commits and acts, completed the Offline build card, advanced to blind_challenge, and reloaded into segment 2 while
    blind look 4 was live (refused_ids=None, so open_set fell back to ['blind_challenge:live:absent']). That synthetic
    stage key is not a renamed bar."""
    u = "rm-b1"
    s1, s2, s3 = "de658a69-c2b3-4b99-bf14-041288cb9c16", "9fed51f0-bbff-400f-9377-1f36519f6f5c", "s3-seg"
    fp = {"levels_of_function": "aaa", "study_opens_research": "bbb"}
    row_s1 = [{"mod": MOD, "stage": "offline_build", "decision": "live", "refused_ids": ["mod_built"], "bar_fp": fp}]
    row_bc_live = [{"mod": MOD, "stage": "blind_challenge", "decision": "live", "exit": "absent",
                    "refused_ids": None, "bar_fp": None}]
    row_bc_load = [{"mod": MOD, "stage": "blind_challenge", "decision": "load_wait", "exit": "absent",
                    "refused_ids": None, "bar_fp": None}]
    row_bc_refused = [{"mod": MOD, "stage": "blind_challenge", "decision": "exit_not_met", "exit": "not_met",
                       "refused_ids": None, "bar_fp": None}]
    # 1. Exact two-segment replay: offline_build (mod_built) -> blind_challenge (live:absent) with recorded acts.
    st = {"mods": {MOD: {}}}
    fx = Fx(acts_of={u: [NOW - 10]}, session_of={u: s1})
    observe(st, live_facts(), row_s1, fx, NOW)
    fx.acts_of[u] = [NOW - 10, NOW + 600, NOW + 1800, NOW + 3600]
    fx.session_of[u] = s2
    _l, rd_cross = observe(st, live_facts(stage="blind_challenge"), row_bc_live, fx, NOW + 4000)
    cross_ok = not fx.orders and not rd_cross["needs_conductor"]

    # 2. Legacy watch record on disk (no seg_stage / seg_at) crossing offline_build -> blind_challenge: no stop.
    st_leg = {"mods": {MOD: {}}, "cards": {"watch": {u: {
        "seg_open": ["mod_built"], "seg_fp": fp, "session": s1, "hour": {"at": NOW, "open": ["mod_built"]}}}}}
    fx_leg = Fx(acts_of={u: [NOW + 600]}, session_of={u: s2})
    _l, rd_leg = observe(st_leg, live_facts(stage="blind_challenge"), row_bc_live, fx_leg, NOW + 4000)
    legacy_ok = not fx_leg.orders and not rd_leg["needs_conductor"]

    # 3a. Reload within blind_challenge with a recorded act (same synthetic key): no stop.
    fx.acts_of[u].append(NOW + 4500)
    fx.session_of[u] = s3
    _l, rd_acted = observe(st, live_facts(stage="blind_challenge"), row_bc_live, fx, NOW + 5000)
    acted_ok = not fx.orders and not rd_acted["needs_conductor"]

    # 3b. Reload within blind_challenge with NO act, but exit state changed (absent -> not_met): no stop.
    fx.session_of[u] = "s4-seg"
    _l, rd_exit = observe(st, live_facts(stage="blind_challenge"), row_bc_refused, fx, NOW + 5500)
    exit_ok = not fx.orders and not rd_exit["needs_conductor"]

    # 3c. Reload within blind_challenge with NO act and unchanged exit (live:absent -> load_wait:absent): STOP.
    st_idle = {"mods": {MOD: {}}}
    fx_idle = Fx(acts_of={u: [NOW - 10]}, session_of={u: s1})
    observe(st_idle, live_facts(stage="blind_challenge"), row_bc_live, fx_idle, NOW)
    fx_idle.session_of[u] = s2
    _l, rd_idle = observe(st_idle, live_facts(stage="blind_challenge"), row_bc_load, fx_idle, NOW + 60)
    idle_stop_ok = (len(fx_idle.orders) == 1 and len(rd_idle["needs_conductor"]) == 1
                    and "no act recorded" in fx_idle.orders[0][1])

    # 4a. Control: a real bar rename inside offline_build still stops as a rename.
    st_ren = {"mods": {MOD: {}}}
    fx_ren = Fx(acts_of={u: [NOW - 10]}, session_of={u: s1})
    observe(st_ren, live_facts(), [{"mod": MOD, "stage": "offline_build", "refused_ids": ["B1", "B2"],
                                    "bar_fp": {"B1": "x", "B2": "y"}}], fx_ren, NOW)
    fx_ren.session_of[u] = s2
    observe(st_ren, live_facts(), [{"mod": MOD, "stage": "offline_build", "refused_ids": ["B_RENAMED", "B2"],
                                    "bar_fp": {"B_RENAMED": "x", "B2": "y"}}], fx_ren, NOW + 60)
    rename_still_stops = len(fx_ren.orders) == 1 and "rename is not progress" in fx_ren.orders[0][1]

    # 4b. Unreadable stage or unreadable offline_build refused_ids never stops; road back in_game -> offline_build never stops.
    st_unr = {"mods": {MOD: {}}}
    fx_unr = Fx(acts_of={u: [NOW - 10]}, session_of={u: s1})
    observe(st_unr, live_facts(), row_s1, fx_unr, NOW)
    fx_unr.session_of[u] = s2
    observe(st_unr, live_facts(), [{"mod": MOD, "stage": "offline_build", "decision": "blind",
                                    "refused_ids": None}], fx_unr, NOW + 60)
    st_unm = {"mods": {MOD: {}}}
    fx_unm = Fx(acts_of={u: [NOW - 10]}, session_of={u: s1})
    observe(st_unm, live_facts(), row_s1, fx_unm, NOW)
    fx_unm.session_of[u] = s2
    observe(st_unm, live_facts(), [{"mod": MOD, "stage": "UNMEASURED", "decision": "blind",
                                    "refused_ids": None}], fx_unm, NOW + 60)
    st_back = {"mods": {MOD: {}}}
    fx_back = Fx(acts_of={u: [NOW - 10]}, session_of={u: s1})
    observe(st_back, live_facts(stage="in_game"), [{"mod": MOD, "stage": "in_game", "decision": "live",
                                                    "exit": "not_met", "refused_ids": None}], fx_back, NOW)
    fx_back.session_of[u] = s2
    observe(st_back, live_facts(), row_s1, fx_back, NOW + 60)
    safe_ok = not fx_unr.orders and not fx_unm.orders and not fx_back.orders

    return ok(cross_ok and legacy_ok and acted_ok and exit_ok and idle_stop_ok and rename_still_stops and safe_ok,
              "a-segment-that-crosses-stages-or-acts-is-not-a-rename: crossing offline_build -> blind_challenge "
              "(WreckedMachines ct_000710 replay), legacy watch upgrade, acting or exit change in a later stage, "
              "unreadable readings and road-back transitions do not stop; an idle reload in a later stage and a "
              "real bar rename in offline_build still stop (cross=%s orders=%s; legacy=%s; acted=%s; exit=%s; "
              "idle=%s %s; rename=%s %s; safe=%s)" % (
                  cross_ok, fx.orders, legacy_ok, acted_ok, exit_ok, idle_stop_ok, fx_idle.orders,
                  rename_still_stops, fx_ren.orders, safe_ok))


def _placed_live_facts(**kw):
    """The facts of the real chain: maturation_now.runs_for_mods places a hand-launched repair run (no RM_CONTROL_MOD;
    its item id names the mod) and a pipeline builder run (RM_CONTROL_MOD), and maturation_dispatch.live_unit_facts
    turns the placement into the facts that report_cards.observe reads."""
    import maturation_now as MN
    recs = [{"unit": "rm-hand", "item": "RIMMANDRAKE_FIX_TESTMOD_READINESS_LIST", "at": NOW - 600,
             "live_state": "running", "env": {"RM_CONTROL_WORK": "pipeline"}},
            {"unit": "rm-b1", "item": "RIMMANDRAKE_BUILD_TESTMOD_VERSION", "at": NOW - 600, "live_state": "running",
             "env": {"RM_CONTROL_MOD": MOD}}]
    runs = MN.runs_for_mods([MOD], recs, [], {}, NOW, spend=lambda r: (0, None, False))[MOD]
    f = offline_facts(**kw)
    f.update(MD.live_unit_facts(runs, beside=()))
    return {MOD: f}


def t_a_mod_stop_reaches_only_a_run_that_works_the_mod():
    facts = _placed_live_facts()
    placed = sorted(facts[MOD]["live_units"])
    got = {}
    for kind, kw, holds in (("pipe_off", {"pipe": "off by hand"}, {}),
                            ("ceiling", {"ceil": "30M spent, past the 20M ceiling"}, {}),
                            ("hold", {}, {MOD: {"mod": MOD, "said": "hold it"}})):
        st = {"mods": {MOD: {}}}
        fx = Fx(acts_of={"rm-hand": [NOW - 100], "rm-b1": [NOW - 100]}, **kw)
        observe(st, facts, [], fx, NOW, holds)
        got[kind] = sorted(u for units, _w in fx.orders for u in units)
    # a segment of the repair run that ends with the mod's open set unchanged is no stop either
    rows = [{"mod": MOD, "stage": "offline_build", "refused_ids": ["B1"], "bar_fp": {"B1": "x"}}]
    st = {"mods": {MOD: {}}}
    fx = Fx(acts_of={"rm-hand": [NOW - 10], "rm-b1": [NOW - 10]}, session_of={"rm-hand": "s1", "rm-b1": "s1"})
    observe(st, facts, rows, fx, NOW)
    fx.session_of.update({"rm-hand": "s2", "rm-b1": "s2"})
    observe(st, facts, rows, fx, NOW + 60)
    got["segment"] = sorted(u for units, _w in fx.orders for u in units)
    return ok(placed == ["rm-b1", "rm-hand"] and got["pipe_off"] == ["rm-b1"] and got["ceiling"] == ["rm-b1"]
              and got["segment"] == ["rm-b1"] and got["hold"] == ["rm-b1"],
              "a-mod-stop-reaches-only-a-run-that-works-the-mod: his hold, a pipe off, a passed spend line and a "
              "segment stop reach the run whose launch recorded the mod, never a run that only its item id places on "
              "the mod (placed=%s; %s)" % (placed, got))


def t_a_design_pass_on_his_hold_leaves_a_text_run_alone():
    """The cases: acts ct_000625 and ct_000628 (2026-12-04, Graffiti). His hold on Graffiti stopped a text-only run,
    the second time three minutes after `mod_owner_hold.py allow-design Graffiti` recorded a design-only pass. The real
    chain: the store's hold row (control.hold_owner, allow_design_owner) read by report_cards.pipe_off, the launch
    records placed by maturation_now.runs_for_mods, the facts of maturation_dispatch.live_unit_facts."""
    import control as CTL
    import maturation_now as MN
    said = "Stop that Graffiti work. Unauthorized item until the token reset."
    allow = 'PLEASe do adversarial review of the "prepared graffiti" after you get it ready'
    text_u = "rm-detached-bench-rimmandrake-prepare-graffiti-for-report-1796454272"     # ct_000628, --env design
    ro_u = "rm-detached-bench-rimmandrake-prepare-graffiti-for-report-1796453913"       # ct_000625, --read-only
    bare_u = "rm-detached-bench-rimmandrake-prepare-graffiti-for-report-bare"            # declares nothing
    item = "RIMMANDRAKE_PREPARE_%s_FOR_REPORT_CARD_PIPELINE_ONE_BUNDLE" % MOD.upper()
    recs = [{"unit": text_u, "item": item, "at": NOW - 600, "live_state": "running",
             "env": {"RM_CONTROL_MOD": MOD, "RM_CONTROL_WORK": "design"}},
            {"unit": ro_u, "item": item, "at": NOW - 600, "live_state": "running",
             "env": {"RM_CONTROL_MOD": MOD, "RM_READ_ONLY": "1"}},
            {"unit": bare_u, "item": item, "at": NOW - 600, "live_state": "running",
             "env": {"RM_CONTROL_MOD": MOD}},
            {"unit": "rm-b1", "item": "RIMMANDRAKE_BUILD_TESTMOD_VERSION", "at": NOW - 600, "live_state": "running",
             "env": {"RM_CONTROL_MOD": MOD}}]
    runs = MN.runs_for_mods([MOD], recs, [], {}, NOW, spend=lambda r: (0, None, False))[MOD]
    f = offline_facts(stage="blind_cycle")
    f.update(MD.live_unit_facts(runs, beside=()))
    facts = {MOD: f}
    got, whys = {}, {}
    saved = os.environ.get("RM_CONTROL_DB")
    try:
        for case, design in (("no_pass", False), ("pass", True)):
            os.environ["RM_CONTROL_DB"] = os.path.join(tempfile.mkdtemp(prefix="ctl_design_", dir=_TMP), "c.sqlite")
            CTL.init(os.environ["RM_CONTROL_DB"])
            CTL.hold_owner(MOD, said, date="2026-11-18", now=NOW - 3000)
            if design:
                CTL.allow_design_owner(MOD, allow, "2026-12-04", now=NOW - 200)
            holds = {MOD: dict(CTL.mod_holds().get(MOD) or {})}
            st = {"mods": {MOD: {}}}
            fx = Fx(acts_of={u: [NOW - 100] for u in (text_u, ro_u, bare_u, "rm-b1")}).fx()
            fx["pipe_off"] = RC.pipe_off        # the store's real owner row, as the tick reads it
            RC.observe(cfg(), st, facts, [], holds, NOW, {"needs_conductor": []}, fx)
            orders = [o for o in st["cards"]["orders"].items()]
            got[case] = sorted(u for u, _o in orders)
            whys[case] = {u: o["why"] for u, o in orders}
    finally:
        if saved is None:
            os.environ.pop("RM_CONTROL_DB", None)
        else:
            os.environ["RM_CONTROL_DB"] = saved
    hint = "RM_CONTROL_WORK=design"
    return ok(got.get("no_pass") == sorted([text_u, ro_u, bare_u, "rm-b1"])
              and got.get("pass") == sorted([bare_u, "rm-b1"])
              and hint in (whys.get("pass") or {}).get(bare_u, "")
              and hint not in (whys.get("no_pass") or {}).get(bare_u, ""),
              "a-design-pass-on-his-hold-leaves-a-text-run-alone: with his hold and a recorded design pass the "
              "hold's stop reaches the builder and a run that declared nothing (its stop names the declaration), "
              "never a run declared design text (RM_CONTROL_WORK=design) or read-only; with no design pass all "
              "four are stopped (%s)" % got)


def t_completion_of_ignores_backward_moves():
    """completion_of accepts only forward stage moves as legacy completions, ignoring backward, same-stage, and unknown moves."""
    rec_back = {
        "stage": "offline_build",
        "version": "0.3.0",
        "moves": [
            {"from": "offline_build", "to": "blind_challenge", "by": "steward", "at": RC.iso(NOW - 300)},
            {"from": "blind_challenge", "to": "in_game", "by": "steward", "at": RC.iso(NOW - 200)},
            {"from": "in_game", "to": "offline_build", "by": "conductor", "at": RC.iso(NOW - 100)},
            {"from": "pre_human", "to": "in_game", "by": "conductor", "at": RC.iso(NOW - 50)},
            {"from": "in_game", "to": "in_game", "by": "steward", "at": RC.iso(NOW - 20)},
            {"from": "in_game", "to": "unknown_stage", "by": "steward", "at": RC.iso(NOW - 10)},
        ],
    }
    ig_back = RC.completion_of(rec_back, "in_game")
    ph_back = RC.completion_of(rec_back, "pre_human")
    off_fwd = RC.completion_of(rec_back, "offline_build")
    bld_fwd = RC.completion_of(rec_back, "blind_challenge")
    ig_state = RC.card_state(rec_back, "in_game")
    rec_fwd = {
        "stage": "his_walk",
        "version": "0.3.0",
        "moves": [{"from": "in_game", "to": "pre_human", "by": "steward", "at": RC.iso(NOW - 10)}],
    }
    ig_fwd = RC.completion_of(rec_fwd, "in_game")
    return ok(ig_back is None and ph_back is None and ig_state[0] == RC.OPEN
              and isinstance(off_fwd, dict) and off_fwd.get("legacy") is True
              and isinstance(bld_fwd, dict) and bld_fwd.get("legacy") is True
              and isinstance(ig_fwd, dict) and ig_fwd.get("legacy") is True,
              "completion-of-ignores-backward-moves: backward/same/unknown moves return None (OPEN); "
              "forward moves keep legacy completion (ig_back=%s; ph_back=%s; ig_state=%s; ig_fwd=%s)" % (
                  ig_back, ph_back, ig_state[0], bool(ig_fwd)))


def t_split_spend_by_cards_precomputes_intervals():
    """split_spend_by_cards scans acts once instead of rescanning all acts per usage request, preserving every edge case."""
    reads = [0]

    class _CountingAct(dict):
        def __getitem__(self, k):
            if k == "at":
                reads[0] += 1
            return super().__getitem__(k)

    # Edge cases: pre-mark tokens, duplicate mark timestamp (t=200), mismatching single-card interval,
    # multi-card interval with usage before first act, at act, between acts, and after last act
    marks_edge = [
        {"card": "offline_build", "at": 100},
        {"card": "blind_challenge", "at": 200},
        {"card": "in_game", "at": 200},  # duplicate timestamp supersedes blind_challenge at [200, 300)
        {"card": "pre_human", "at": 300},
    ]
    acts_edge = [
        {"at": 120, "card": "blind_challenge"},  # single mismatching card in [100, 200)
        {"at": 220, "card": "in_game"},
        {"at": 250, "card": "pre_human"},
    ]
    usage_edge = [
        (50, 100),   # pre-mark -> prev_last_card ('offline_build')
        (110, 200),  # [100, 200) -> single mismatching act card ('blind_challenge')
        (200, 300),  # [200, 300) before first act -> first act card ('in_game')
        (230, 400),  # [200, 300) after 220 -> 'in_game'
        (250, 500),  # [200, 300) at 250 -> 'pre_human'
        (280, 600),  # [200, 300) after 250 -> 'pre_human'
        (350, 700),  # [300, inf) no acts -> nominal 'pre_human'
    ]
    edge_got = RC.split_spend_by_cards(usage_edge, marks_edge, acts=acts_edge, prev_last_card="offline_build")
    edge_want = {"offline_build": 100, "blind_challenge": 200, "in_game": 700, "pre_human": 1800}

    # Scale measurement: U=500 usage items, M=12 marks, A=200 acts across all intervals
    marks = [{"card": RC.CARDS[i % 4], "at": (i + 1) * 100} for i in range(12)]
    acts = [_CountingAct(at=50 + i * 6, card=RC.CARDS[(i // 3) % 4]) for i in range(200)]
    usage = [(20 + i * 3, 10) for i in range(500)]
    reads[0] = 0
    got = RC.split_spend_by_cards(usage, marks, acts=acts, prev_last_card="offline_build")
    at_reads = reads[0]
    scale_want = {"offline_build": 1110, "blind_challenge": 1030, "in_game": 1890, "pre_human": 970}
    return ok(edge_got == edge_want and got == scale_want and at_reads <= 2 * len(acts),
              "split-spend-by-cards-precomputes-intervals: at_reads=%d for U=500,A=200 (want <=%d); "
              "got=%s; edge=%s" % (at_reads, 2 * len(acts), got, edge_got))


GREEN_STAGE = {"state": "GREEN", "why": "planted: the offline stage check reads GREEN", "path": ""}


def t_read_states_caches_git_diff_per_commit():
    """read_states runs one git diff per distinct completion commit across cards while keeping per-card touch and rename results."""
    import mod_built as MB
    root = temp_repo()
    tt = {
        "tests": {
            "T_OFF": {"stage": "2", "kind": "offline", "reads": ["src/core.cs"]},
            "T_BLD": {"stage": "4-5", "kind": "blind", "reads": ["src/blind.cs"]},
            "T_IG": {"stage": "6", "kind": "live", "reads": ["src/live.cs"]},
        }
    }
    commit_file(root, "design/concepts/%s/version/test_table.json" % MOD, json.dumps(tt))
    commit_file(root, "src/core.cs", "v1")
    commit_file(root, "src/blind.cs", "v1")
    a = commit_file(root, "src/live.cs", "v1")
    b = commit_file(root, "src/blind.cs", "v2")
    rec_same = {"stage": "pre_human", "version": "0.3.0", "moves": []}
    for c in RC.CARDS:
        RC.complete_card(rec_same, c, {"met": True}, a, NOW)
    built_ok = {"state": MB.BUILT, "faults": [], "notes": [], "why": "ok"}

    diffs = []
    real_run = RC.subprocess.run

    def spy_run(cmd, *args, **kwargs):
        if isinstance(cmd, (list, tuple)) and "diff" in cmd:
            diffs.append(list(cmd))
        return real_run(cmd, *args, **kwargs)

    with patch.object(RC.subprocess, "run", side_effect=spy_run):
        st_same = RC.read_states(root, MOD, rec=rec_same, tt=tt, built=built_ok, stage=GREEN_STAGE)
    same_diffs = len(diffs)

    # Rename src/live.cs -> src/live_moved.cs: in_game must open even though the old path is renamed away
    git(root, "mv", "src/live.cs", "src/live_moved.cs")
    git(root, "commit", "-qm", "rename live")
    diffs.clear()
    with patch.object(RC.subprocess, "run", side_effect=spy_run):
        st_ren = RC.read_states(root, MOD, rec=rec_same, tt=tt, built=built_ok, stage=GREEN_STAGE)
    ren_diffs = len(diffs)

    # Two distinct base commits (a and b) across 4 cards -> 2 git diff calls, not 4
    rec_two = {"stage": "pre_human", "version": "0.3.0", "moves": []}
    for c in ("offline_build", "blind_challenge"):
        RC.complete_card(rec_two, c, {"met": True}, a, NOW)
    for c in ("in_game", "pre_human"):
        RC.complete_card(rec_two, c, {"met": True}, b, NOW)
    diffs.clear()
    with patch.object(RC.subprocess, "run", side_effect=spy_run):
        st_two = RC.read_states(root, MOD, rec=rec_two, tt=tt, built=built_ok, stage=GREEN_STAGE)
    two_diffs = len(diffs)

    same_ok = (st_same["offline_build"][0] == RC.COMPLETE and st_same["blind_challenge"][0] == RC.OPEN
               and st_same["in_game"][0] == RC.COMPLETE and st_same["pre_human"][0] == RC.COMPLETE)
    ren_ok = (st_ren["offline_build"][0] == RC.COMPLETE and st_ren["blind_challenge"][0] == RC.OPEN
              and st_ren["in_game"][0] == RC.OPEN and st_ren["pre_human"][0] == RC.COMPLETE)
    two_ok = (st_two["offline_build"][0] == RC.COMPLETE and st_two["blind_challenge"][0] == RC.OPEN
              and st_two["in_game"][0] == RC.OPEN and st_two["pre_human"][0] == RC.COMPLETE)
    return ok(same_diffs == 1 and ren_diffs == 1 and two_diffs == 2 and same_ok and ren_ok and two_ok,
              "read-states-caches-git-diff-per-commit: same_diffs=%d (want 1), ren_diffs=%d (want 1), "
              "two_diffs=%d (want 2), states=(%s,%s,%s)" % (
                  same_diffs, ren_diffs, two_diffs, same_ok, ren_ok, two_ok))


def t_states_with_rereads_and_live_gate_avoid_redundant_reads():
    """states_with_rereads loads stage_record once; live_gate skips fast_add table read when check is falsy and skips in_game reread."""
    import live_plan as LP
    import maturation as M
    import site_watch
    M.SITE_READER = lambda game, since, until: [site_watch.quiet_fixture(at=since)]   # a quiet site (site_watch)
    import mod_built as MB
    root = temp_repo()
    rec = {"stage": "blind_challenge", "version": "0.3.0", "cycles": {"total": 1}, "moves": []}
    tt = {"tests": {"T1": {"stage": "2", "kind": "offline", "reads": ["src/core.cs"]},
                    "FA1": {"stage": "6", "kind": "live", "fast_add": True}}}
    commit_file(root, "design/concepts/%s/version/stage_record.json" % MOD, json.dumps(rec))
    commit_file(root, "design/concepts/%s/version/test_table.json" % MOD, json.dumps(tt))
    commit_file(root, "src/core.cs", "v1")
    built_ok = {"state": MB.BUILT, "faults": [], "notes": [], "why": "ok"}
    plan_ok = {"state": "OK", "runs": {"FA1": "sc1"}, "why": [], "path": ""}

    loads, rereads, lp_reads = [], [], []
    orig_load = M.load
    orig_reread = RC.reread_met
    orig_lp_json = LP._json

    def count_load(r, m):
        loads.append((r, m))
        return orig_load(r, m)

    def count_reread(r, m, c, rec=None, built=None):
        rereads.append(c)
        return orig_reread(r, m, c, rec=rec, built=built)

    def count_lp_json(r, m, rel):
        lp_reads.append(rel)
        return orig_lp_json(r, m, rel)

    with patch.object(M, "load", side_effect=count_load), \
         patch.object(RC, "reread_met", side_effect=count_reread), \
         patch.object(MB, "read", return_value=built_ok), \
         patch.object(M, "read_exit", return_value={"state": "absent"}), \
         patch.object(M, "read_ingame_exit", return_value={"state": "absent"}), \
         patch.object(M, "game_build", return_value={"state": "none", "why": "fixture"}):
        st_all = RC.states_with_rereads(root, MOD)
    loads_rereads = len(loads)
    in_game_in_default = "in_game" in rereads

    loads.clear()
    rereads.clear()
    lp_reads.clear()
    with patch.object(M, "load", side_effect=count_load), \
         patch.object(RC, "reread_met", side_effect=count_reread), \
         patch.object(LP, "_json", side_effect=count_lp_json), \
         patch.object(MB, "read", return_value=built_ok), \
         patch.object(M, "read_exit", return_value={"state": "absent"}), \
         patch.object(M, "read_ingame_exit", return_value={"state": "absent"}), \
         patch.object(M, "game_build", return_value={"state": "none", "why": "fixture"}):
        gate = RC.live_gate(root, MOD, fx_plan=lambda _m: plan_ok)
        fa_true = RC.fast_add_check(root, MOD, "FA1")
        fa_none = RC.fast_add_check(root, MOD, None)
    loads_gate = len(loads)
    in_game_in_gate = "in_game" in rereads
    lp_reads_for_none = len(lp_reads)  # only the FA1 call should read test_table.json (1), not live_gate(check=None) or fast_add_check(None)

    return ok(loads_rereads == 1 and in_game_in_default and loads_gate == 1 and not in_game_in_gate
              and lp_reads_for_none == 1 and fa_true is True and fa_none is False
              and st_all["in_game"][0] == RC.OPEN and gate["state"] == RC.GATE_REFUSED,
              "states-with-rereads-and-live-gate-avoid-redundant-reads: "
              "loads_rereads=%d (want 1), in_game_default=%s, loads_gate=%d (want 1), "
              "in_game_gate=%s (want False), lp_reads=%d (want 1), fa=(%s,%s), gate=%s" % (
                  loads_rereads, in_game_in_default, loads_gate, in_game_in_gate,
                  lp_reads_for_none, fa_true, fa_none, gate["state"]))


def t_the_offline_stage_check_holds_the_offline_card_and_the_live_gate():
    """No rehearsal and no visit takes a game while the mod's offline stage check is red or did not run on the build of
    now (owner 2026-12-13: "So long as the offline tests are fast, they should always be checked to save the expensive
    live testing time."). The Offline build card reads OPEN then (COULD NOT LOOK when the check cannot be read), and a
    fast add, which waits for no card, is refused by the check itself."""
    import mod_built as MB
    reading = lambda state: {"state": state, "why": "planted %s" % state, "path": "python3 src/RimMandrake/Utils/stage_check.py run X --write"}
    card = {st: RC.stage_on_card(RC.COMPLETE, "completed by program", reading(st), MOD)[0]
            for st in ("GREEN", "RED", "STALE", "NOT RUN", RC.CNL)}
    open_stays = RC.stage_on_card(RC.OPEN, "open", reading("GREEN"), MOD)[0]
    plan_ok = {"state": "OK", "runs": {"FA1": "scene"}, "page": "live_plan.md"}
    built_ok = {"state": MB.BUILT, "faults": [], "notes": [], "why": "ok"}
    gates = {st: RC.live_gate(_TMP, MOD, fast_add=True, check="FA1", fx_plan=lambda _m: plan_ok,
                              fx_built=lambda _m: built_ok, fx_stage=lambda _m, st=st: reading(st))
             for st in ("GREEN", "RED", "NOT RUN")}
    states = {c: (RC.COMPLETE, "planted") for c in RC.CARDS}
    states["offline_build"] = RC.stage_on_card(RC.COMPLETE, "completed by program", reading("RED"), MOD)
    states["_met"] = {}
    card_gate = RC.live_gate(_TMP, MOD, fast_add=False, fx_states=lambda _m: states, fx_plan=lambda _m: plan_ok,
                             fx_built=lambda _m: built_ok)
    want = {"GREEN": RC.COMPLETE, "RED": RC.OPEN, "STALE": RC.OPEN, "NOT RUN": RC.OPEN, RC.CNL: RC.CNL}
    return ok(card == want and open_stays == RC.OPEN
              and gates["GREEN"]["state"] == RC.GATE_OPEN and gates["RED"]["state"] == RC.GATE_REFUSED
              and gates["NOT RUN"]["state"] == RC.GATE_REFUSED and "stage_check.py run" in gates["RED"]["path"]
              and card_gate["state"] == RC.GATE_REFUSED and card_gate["path"].startswith("python3 src/RimMandrake/Utils/stage_check.py run"),
              "the-offline-stage-check-holds-the-offline-card-and-the-live-gate: card=%s open_stays=%s gates=%s card_gate=%s" % (
                  card, open_stays, {k: v["state"] for k, v in gates.items()}, (card_gate["state"], card_gate["path"][:80])))


def t_run_acts_reads_non_holder_writer():
    """run_acts reads mod-ledger acts written by a non-HOLDER RM_MODLEDGER_WRITER even when unit is absent from the line."""
    rrepo = tempfile.mkdtemp(prefix="acts_writer_", dir=_TMP)
    os.makedirs(os.path.join(rrepo, "infrastructure/state/ledger/events"), exist_ok=True)
    with open(os.path.join(rrepo, "infrastructure/state/ledger/events/BENCH.jsonl"), "w", encoding="utf-8") as fh:
        fh.write("")
    ldir = os.path.join(rrepo, "design/concepts/%s/ledger" % MOD)
    os.makedirs(ldir, exist_ok=True)
    with open(os.path.join(ldir, "DRIVER.1.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"writer": "DRIVER.1", "kind": "test.run", "ts": RC.iso(NOW + 10)}) + "\n")
        fh.write(json.dumps({"writer": "DRIVER.1", "kind": "claim", "ts": RC.iso(NOW + 15)}) + "\n")
        fh.write(json.dumps({"writer": "OTHER.2", "kind": "test.run", "ts": RC.iso(NOW + 20)}) + "\n")
    with open(os.path.join(ldir, "JUDGE.LOOK-1.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"writer": "JUDGE.LOOK-1", "kind": "verdict", "ts": RC.iso(NOW + 25)}) + "\n")
    with open(os.path.join(ldir, "HOLDER.L1.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"run": "L1", "kind": "test.run", "ts": RC.iso(NOW + 30)}) + "\n")
    drv_rec = {"unit": "rm-drv1", "item": "ITEM_DRV", "seat": "BENCH", "at": NOW,
               "env": {"RM_CONTROL_MOD": MOD, "RM_MODLEDGER_WRITER": "DRIVER.1"}}
    jdg_rec = {"unit": "rm-jdg1", "item": "ITEM_JDG", "seat": "BENCH", "at": NOW,
               "env": {"RM_CONTROL_MOD": MOD, "RM_MODLEDGER_WRITER": "JUDGE.LOOK-1"}}
    hld_rec = {"unit": "rm-hld1", "item": "ITEM_HLD", "seat": "BENCH", "at": NOW,
               "env": {"RM_CONTROL_MOD": MOD, "RM_MODLEDGER_WRITER": "HOLDER.L1"}}
    drv_acts = RC.run_acts("rm-drv1", root=rrepo, record=lambda _u: drv_rec)
    jdg_acts = RC.run_acts("rm-jdg1", root=rrepo, record=lambda _u: jdg_rec)
    hld_acts = RC.run_acts("rm-hld1", root=rrepo, record=lambda _u: hld_rec)
    return ok(drv_acts == [float(NOW + 10)] and jdg_acts == [float(NOW + 25)] and hld_acts == [float(NOW + 30)],
              "run-acts-reads-non-holder-writer: non-HOLDER writers keep their non-bookkeeping acts while HOLDER stays "
              "working (drv=%s; jdg=%s; hld=%s)" % (drv_acts, jdg_acts, hld_acts))


def t_ordinary_ticks_read_no_acts():
    """Count reads on the recorded hour/segment fixture, preserving its orders and hour lines."""
    st, fake = {}, Fx(session_of={"rm-b1": "s1"})
    fx = fake.fx()
    reads = []
    fx["acts"] = lambda u: (reads.append(u) or [])
    facts = live_facts(stage="blind_challenge")
    rows = [{"mod": MOD, "stage": "blind_challenge", "refused_ids": []}]
    for dt in (0, 1, 60):
        RC.observe(cfg(), st, facts, rows, {}, NOW + dt, {}, fx)
    ordinary = len(reads)
    rd = {}
    RC.observe(cfg(), st, facts, rows, {}, NOW + 3601, rd, fx)
    hour_ok = len(reads) == ordinary + 1 and len(rd.get("needs_conductor", [])) == 1
    fake.session_of["rm-b1"] = "s2"
    fx["acts"] = lambda u: (reads.append(u) or None)
    RC.observe(cfg(), st, facts, rows, {}, NOW + 3602, {}, fx)
    blind_ok = not fake.orders and st["cards"]["watch"]["rm-b1"]["session"] == "s1"
    fx["acts"] = lambda u: (reads.append(u) or [NOW + 3602])
    RC.observe(cfg(), st, facts, rows, {}, NOW + 3603, {}, fx)
    acted_ok = not fake.orders
    RC.observe(cfg(), st, facts, rows, {MOD: {"said": "hold"}}, NOW + 3604, {}, fx)
    stop_ok = len(fake.orders) == 1 and not fake.kills
    fx["acts"] = lambda u: (reads.append(u) or [NOW + 3605, NOW + 3606])
    RC.observe(cfg(), st, facts, rows, {}, NOW + 3607, {}, fx)
    return ok(ordinary == 0 and hour_ok and blind_ok and acted_ok and stop_ok and fake.kills == ["rm-b1"],
              "ordinary-ticks-read-no-acts: 3 ordinary ticks read %d; hour, reload, stop and cut retain effects (%s)" % (
                  ordinary, (hour_ok, blind_ok, acted_ok, stop_ok, fake.kills)))


def t_later_card_segments_use_acts_with_empty_refusals():
    got = []
    for stage in ("blind_challenge", "in_game", "pre_human"):
        seg = {"open": [], "stage": stage, "stage_now": stage, "at": NOW, "acts": [NOW + 1]}
        acted = RC.segment_reading(seg, [], MD.progressed)
        seg["acts"] = []
        idle = RC.segment_reading(seg, [], MD.progressed)
        seg["acts"] = None
        blind = RC.segment_reading(seg, [], MD.progressed)
        got.append((stage, acted[0], idle[0], blind[0]))
    return ok(all(not acted and idle and not blind for _, acted, idle, blind in got),
              "later-card-segments-use-acts-with-empty-refusals: acting and unreadable reloads continue; idle stops (%s)" % got)


def t_a_design_pass_never_hides_pipe_off():
    """Owner and control switches coexist; only the owner's hold permits design work."""
    got = {}
    for scope in ("all", "mod:" + MOD, "stage:offline_build"):
        db = os.path.join(tempfile.mkdtemp(dir=_TMP), "control.sqlite")
        with patch.dict(os.environ, {"RM_CONTROL_DB": db}):
            _CONTROL.init(db)
            _CONTROL.hold_owner(MOD, "hold this mod", date="2026-12-12", now=NOW)
            _CONTROL.allow_design_owner(MOD, "allow design work", "2026-12-12", now=NOW)
            _CONTROL.switch(scope, True, "stop all work", now=NOW)
            st, fx = {}, Fx().fx()
            fx["pipe_off"] = RC.pipe_off
            facts = {MOD: offline_facts(live_units=["text"], text_units=["text"])}
            RC.observe(cfg(), st, facts, [], _CONTROL.mod_holds(), NOW, {}, fx)
            order = st["cards"]["orders"].get("text") or {}
            got[scope] = (order.get("kinds"), order.get("scope"))
    return ok(all(k == ["pipe_off"] and s == scope for scope, (k, s) in got.items()),
              "a-design-pass-never-hides-pipe-off: text runs receive each control stop with its scope (%s)" % got)


def t_a_whole_job_placed_by_its_item_id_is_not_stopped():
    """The case: act ct_000907 (2026-12-10T13:04Z). A pipe off on MachineLooks stopped rm-gemini-job-9bd404bf..., a
    Gemini whole job on the pipeline item RIMMANDRAKE_ROUTE_WHOLE_JOBS_TO_ROOMY_MACHINE_STEVEDESKTOP_IDLE, which
    maturation_dispatch.overlay_whole_jobs placed on the mod only by the word MACHINE in its id. Whole jobs whose lane
    or fleet record names the mod, and tracked whole jobs of the mod's own books (lane or fleet, with no `mod` key),
    are still stopped; id-placed ones (lane or fleet) are not."""
    id_u, fleet_u, mod_u = "rm-gemini-job-id", "rm-codex-job-id", "rm-gemini-job-mod"
    fleet_mod_u, book_lane_u, book_fleet_u = "rm-codex-job-mod", "rm-gemini-job-book", "rm-codex-job-book"
    book_lane_item = "RIMMANDRAKE_BOOK_LANE_%s_JOB" % MOD.upper()
    book_fleet_item = "RIMMANDRAKE_BOOK_FLEET_%s_JOB" % MOD.upper()
    items = {"RIMMANDRAKE_ROUTE_WHOLE_JOBS_TO_ROOMY_%s_STEVEDESKTOP_IDLE" % MOD.upper():
             {"state": "sent", "unit": id_u, "whole": True, "direct": True, "kind": "gemini", "at": NOW - 60},
             "RIMMANDRAKE_BUILD_ALPHA_VERSION": {"state": "sent", "unit": mod_u, "whole": True, "direct": True,
                                                 "kind": "gemini", "mod": MOD, "at": NOW - 60},
             book_lane_item: {"state": "sent", "unit": book_lane_u, "whole": True, "direct": True,
                              "kind": "gemini", "at": NOW - 60}}
    fleet = [{"item": "RIMMANDRAKE_FIX_%s_ROUTER_PAGE" % MOD.upper(), "unit": fleet_u, "status": "running",
              "provider": "codex", "at": NOW - 60},
             {"item": "RIMMANDRAKE_BUILD_BETA_VERSION", "unit": fleet_mod_u, "status": "running",
              "provider": "codex", "mod": MOD, "at": NOW - 60},
             {"item": book_fleet_item, "unit": book_fleet_u, "status": "running",
              "provider": "codex", "at": NOW - 60}]
    book_st = {"mods": {MOD: {"whole_job": {"item": book_lane_item, "whole_job": True},
                              "steward": {"s1": {"item": book_fleet_item, "whole_job": True}}}}}
    facts = MD.overlay_whole_jobs(cfg(), book_st, {MOD: offline_facts()},
                                  {"whole_state": {"items": items, "fleet": fleet, "unread": None}})
    f = facts[MOD]
    all_u = [id_u, fleet_u, mod_u, fleet_mod_u, book_lane_u, book_fleet_u]
    st = {"mods": {MOD: {}}}
    fx = Fx(acts_of={u: [NOW - 30] for u in all_u},
            pipe="pipe off: OFF (mod:%s, act ct_000665)" % MOD)
    observe(st, facts, [], fx, NOW)
    stopped = sorted(u for units, _w in fx.orders for u in units)
    want_stopped = sorted([mod_u, fleet_mod_u, book_lane_u, book_fleet_u])
    return ok(sorted(f["live_units"]) == sorted(all_u)
              and sorted(f.get("id_units") or []) == sorted([id_u, fleet_u]) and stopped == want_stopped,
              "a-whole-job-placed-by-its-item-id-is-not-stopped: a pipe off writes no stop order for a whole job that "
              "only a word in its item id places on the mod (lane record or fleet row), while a whole job whose "
              "record names the mod or that lives in the mod's own books is still stopped "
              "(live=%s id_units=%s stopped=%s)" % (f["live_units"], f.get("id_units"), stopped))


def t_his_hold_ignores_a_mod_word_in_item_id():
    """The cases: acts ct_000724 and ct_000726 (2026-12-06, Cauldron hold). Two staging runs of the crown shadow look
    on ArchSmall had no RM_CONTROL_MOD and were placed on the held mod only because their item id held the mod's word.
    report_cards.observe must write no stop order for such a run (whether via holds dict or control store pipe_off,
    with or without a design pass), while a run launched on the held mod itself (RM_CONTROL_MOD) is still stopped."""
    import control as CTL
    import maturation_now as MN
    stage_u = "rm-detached-bench-rimmandrake-stage-crown-shadow-and-testmod-1796576566"
    mod_u = "rm-b1"
    recs = [{"unit": stage_u, "item": "RIMMANDRAKE_STAGE_CROWN_SHADOW_AND_%s_SOIL_LOOKS_ON_ARCHSMALL" % MOD.upper(),
             "at": NOW - 600, "live_state": "running"},
            {"unit": mod_u, "item": "RIMMANDRAKE_BUILD_%s_VERSION" % MOD.upper(),
             "at": NOW - 600, "live_state": "running", "env": {"RM_CONTROL_MOD": MOD}}]
    runs = MN.runs_for_mods([MOD], recs, [], {}, NOW, spend=lambda r: (0, None, False))[MOD]
    f = offline_facts()
    f.update(MD.live_unit_facts(runs, beside=()))
    facts = {MOD: f}
    got = {}
    # 1. Direct holds dict (no pipe_off owner row)
    st = {"mods": {MOD: {}}}
    fx = Fx(acts_of={stage_u: [NOW - 100], mod_u: [NOW - 100]})
    observe(st, facts, [], fx, NOW, {MOD: {"mod": MOD, "said": "hold new biome mods"}})
    got["holds_dict"] = sorted(u for units, _w in fx.orders for u in units)
    # 2. Real control store owner hold read through report_cards.pipe_off, without and with allow-design
    saved = os.environ.get("RM_CONTROL_DB")
    try:
        for case, design in (("store_hold", False), ("store_hold_design", True)):
            os.environ["RM_CONTROL_DB"] = os.path.join(tempfile.mkdtemp(prefix="ctl_id_hold_", dir=_TMP), "c.sqlite")
            CTL.init(os.environ["RM_CONTROL_DB"])
            CTL.hold_owner(MOD, "And stop the new biome mods work.", date="2026-11-16", now=NOW - 3000)
            if design:
                CTL.allow_design_owner(MOD, "design text is allowed", "2026-11-19", now=NOW - 200)
            holds = {MOD: dict(CTL.mod_holds().get(MOD) or {})}
            st_s = {"mods": {MOD: {}}}
            fx_s = Fx(acts_of={stage_u: [NOW - 100], mod_u: [NOW - 100]}).fx()
            fx_s["pipe_off"] = RC.pipe_off
            RC.observe(cfg(), st_s, facts, [], holds, NOW, {"needs_conductor": []}, fx_s)
            got[case] = sorted(st_s["cards"]["orders"].keys())
    finally:
        if saved is None:
            os.environ.pop("RM_CONTROL_DB", None)
        else:
            os.environ["RM_CONTROL_DB"] = saved
    return ok(sorted(f["live_units"]) == sorted([stage_u, mod_u]) and f["id_units"] == [stage_u]
              and got["holds_dict"] == [mod_u] and got["store_hold"] == [mod_u]
              and got["store_hold_design"] == [mod_u],
              "his-hold-ignores-a-mod-word-in-item-id: an owner hold writes no stop order for a run placed on the "
              "held mod only by a word in its item id (no RM_CONTROL_MOD), while a run launched on the held mod "
              "itself is still stopped (id_units=%s; got=%s)" % (f["id_units"], got))


# ------------------------------------------------------------------ the judge beside the run (ticket 2)
def _make_mod_repo():
    root = temp_repo()
    commit_file(root, "src/RimMandrake/%s/Kernel.cs" % MOD, "class Kernel { int ok() => 1; }\n")
    commit_file(root, "src/RimMandrake/%s/ModSettings.cs" % MOD, "class ModSettings { bool on = true; }\n")
    commit_file(root, "src/RimMandrake/%s/Ui.cs" % MOD, "class Ui { void Draw() {} }\n")
    commit_file(root, "src/RimMandrake/Utils/shared_helper.py", "VAL = 'v1'\n")
    commit_file(root, "design/concepts/%s/version/bars.md" % MOD, "# Bars\n- B1: works cleanly\n")
    commit_file(root, "design/concepts/%s/version/polish.md" % MOD, "- earlier verdict: looked bad\n")
    commit_file(root, "design/concepts/%s/version/blind_challenge/cycle_1/SUMMARY.md" % MOD, "REFUSED B1\n")
    commit_file(root, "design/concepts/%s/version/evidence/fault_B1.patch" % MOD, "planted fault\n")
    commit_file(root, "design/concepts/%s/version/passes/pass_1.json" % MOD, "{}\n")
    commit_file(root, "design/concepts/%s/version/scene_runs.jsonl" % MOD, "{}\n")
    commit_file(root, "design/concepts/%s/version/gaps_sorted.md" % MOD, "gap\n")
    commit_file(root, "design/concepts/%s/ledger/HOLDER.1.jsonl" % MOD, "{\"kind\":\"cause.tried\"}\n")
    sha = commit_file(root, "src/RimMandrake/Utils/shared_helper.py", "VAL = 'v2-after-lock'\n")
    tt = {"version": "0.3.0", "tests": {
        "B1": {"id": "B1", "bar": "B1", "kind": "offline", "stage": "4-5", "command": "pytest",
               "file": "src/RimMandrake/%s/Kernel.cs" % MOD,
               "reads": ["src/RimMandrake/Utils/shared_helper.py"],
               "secret_builder_note": "should be stripped from room"},
    }}
    return root, sha, tt


def _write_transcript(path, entries):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for e in entries:
            fh.write(json.dumps(e) + "\n")
    return path


def _tool_entry(name, inp, msg_id="m1"):
    return {"type": "assistant", "message": {"id": msg_id, "role": "assistant",
                                             "content": [{"type": "tool_use", "id": "t_" + msg_id,
                                                          "name": name, "input": inp}]}}


def _valid_refusal(sha, clause="B1", crit_text="B1: works cleanly", ev_ref="src/RimMandrake/TestMod/Kernel.cs",
                   key_override=None, crit_verdict="sound"):
    rec = {
        "clause": clause,
        "criterion_hash": RCON.criterion_hash(crit_text),
        "evidence": [ev_ref],
        "observed": "Kernel class ok method returns wrong number when called",
        "would_pass": "Kernel class ok method returns expected positive value on zero input",
        "smallest_fix": {"what": "change Kernel ok method return value to match bar",
                         "attainable": "yes", "cost": "edit"},
        "criterion_verdict": crit_verdict,
        "criterion_why": "The bar states a clear observable behaviour.",
        "grounds": "player", "player_sees": "Kernel class ok method returns wrong number when called",
        "key": key_override if key_override is not None else {
            "line_item": clause, "target_id": "zero_input", "fault_class": "wrong value"},
        # a live look's refusal names its fault source (judge_beside.check_fault_source);
        # other looks ignore the two fields
        "fault_source": "MOD FAULT",
        "fault_source_why": "the scene staged its parts and the mod's own value is wrong",
    }
    return {"verdict": "REFUSE", "item": "ITEM_1", "family": "judge_beside_test", "sha": sha,
            "passed": [], "refusals": [rec]}


class FakeBridge:
    def __init__(self, build="b1", tick=100, fp="fp1", fail_capture=None, tick_after=None, fp_after=None):
        self._build, self._tick, self._fp = build, tick, fp
        self._fail_capture = fail_capture
        self._tick_after = tick_after
        self._fp_after = fp_after
        self.paused = False
        self._tick_reads = 0
        self._fp_reads = 0

    def loaded_build(self):
        return self._build

    def pause(self):
        self.paused = True

    def read_tick(self):
        self._tick_reads += 1
        if self._tick_after is not None and self._tick_reads == 2:
            return self._tick_after
        return self._tick

    def site_census(self):
        import site_watch as SW     # a quiet site (judge_beside.site_reading: no look without the quiet reading)
        return SW.quiet_fixture(tick=self._tick)

    def scene_fingerprint(self):
        self._fp_reads += 1
        if self._fp_after is not None and self._fp_reads == 2:
            return self._fp_after
        return self._fp

    def take_capture(self, name):
        if self._fail_capture == name:
            return {"error": "capture failed"}
        return {"path": "/captures/%s.png" % name}

    def read_state(self, name):
        return {"ok": True, "state": name}


class FakeGameLock:
    def __init__(self, initial="builder-1"):
        self.current = {"ArchBig": initial}
        self.events = []

    def holder(self, game):
        return self.current.get(game)

    def acquire_for_look(self, game, look_id):
        self.events.append(("acquire", game, look_id, self.current.get(game)))
        self.current[game] = look_id

    def restore_builder(self, game, prev_holder, look_id):
        self.events.append(("restore", game, prev_holder, self.current.get(game)))
        self.current[game] = prev_holder


def t_bar_source_aliases_build_the_room():
    """Guard the observed DirectSun real_stop: a missing suffix must not spend a look."""
    root, _, tt = _make_mod_repo()
    prefix = "design/concepts/%s/" % MOD
    commit_file(root, prefix + "record.json", json.dumps({"inventory": [{"id": "B1", "what": "record words"}]}))
    commit_file(root, prefix + "tree.json", json.dumps({"leaves": [{"id": "B2", "what": "tree words"}]}))
    tt["bars"] = [{"id": "B1", "source": "record", "decides": ["B1"]},
                  {"id": "B2", "source": "tree", "decides": ["B1"]}]
    sha = commit_file(root, prefix + "version/test_table.json", json.dumps(tt))
    table, scope, words = JB.look_inputs(root, MOD, "blind_round", sha)
    room = tempfile.mkdtemp(prefix="alias_room_", dir=_TMP)
    JB.build_room(root, sha, MOD, "blind_round", room, scope, test_table=table, bars=words)
    ok(words == {"B1": "record words", "B2": "tree words"},
       "bar-source-aliases-build-the-room: record and tree read the committed JSON words and build a room")
    later = commit_file(root, prefix + "record.json",
                        json.dumps({"inventory": [{"id": "B1", "what": "changed record words"}]}))
    ok(JB._item_touched_since(root, MOD, tt, {b["id"]: b for b in tt["bars"]}, "B1", sha, later) is True,
       "bar-source-aliases-build-the-room: a changed aliased file owes another look")


def t_bar_source_labels_are_not_files():
    root, _, tt = _make_mod_repo()
    prefix = "design/concepts/%s/" % MOD
    commit_file(root, prefix + "record.json", json.dumps({"inventory": [{"id": "B1", "what": "record words"}]}))
    commit_file(root, prefix + "tree.json", json.dumps({"leaves": [{"id": "B2", "what": "tree words"}]}))
    tt["bars"] = [{"id": "B1", "source": "record.json"},
                  {"id": "B2", "source": "tree.json + record.json"},
                  {"id": "B3", "source": "OWNER:example", "text": "owner words"},
                  {"id": "B4", "source": "the owner's walk", "text": "walk words"}]
    sha = commit_file(root, prefix + "version/test_table.json", json.dumps(tt))
    _, _, words = JB.look_inputs(root, MOD, "blind_round", sha)
    ok(words == {"B1": "record words", "B2": "tree words", "B3": "owner words", "B4": "walk words"},
       "bar-source-labels-are-not-files: JSON paths, combined sources, OWNER provenance and prose keep their words")


def t_the_room_holds_only_its_allowed_list():
    root, sha, tt = _make_mod_repo()
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    man = JB.build_room(root, sha, MOD, "blind_round", room, ["B1"], test_table=tt)
    walked = sorted(os.path.relpath(os.path.join(dp, f), room).replace("\\", "/")
                    for dp, _ds, fs in os.walk(room) for f in fs)
    tt_in_room = json.load(open(os.path.join(room, "design/concepts/%s/version/test_table.json" % MOD)))
    forbidden_hit = [p for p in walked if any(x in p for x in (
        "polish.md", "blind_challenge", "fault_", "passes/", "scene_runs", "gaps_sorted", "ledger/"))]
    return ok(not forbidden_hit and ("src/RimMandrake/%s/Kernel.cs" % MOD) in walked
              and "secret_builder_note" not in tt_in_room["tests"]["B1"] and bool(man["files"]),
              "the-room-holds-only-its-allowed-list: only allowed files and cut test_table fields enter room; "
              "polish/blind_challenge/fault_patch/ledger absent (hit=%s; walked=%s)" % (forbidden_hit, walked))


def t_the_room_holds_the_code_and_defs_of_the_source_tree():
    """DirectSun's blind round of 2026-12-11 (look rm-card-look-directsun-1-4516a78b51a4, 1 h 46 min): 22 bars ended
    COULD NOT LOOK. Each check stopped on something under src/ that its table row did not declare: "No module named
    'rmpaths'", a module loaded by path, "no BiomeDef found under src/", defs of other mods."""
    root, _, tt = _make_mod_repo()
    commit_file(root, "src/RimMandrake/Utils/rmpaths_fx.py", "X = 1\n")
    commit_file(root, "src/RimMandrake/contracts/jsonl_fx.py", "Y = 2\n")
    commit_file(root, "src/RimUtinni/Weather/Defs/Geometry_fx.xml", "<Defs/>\n")
    commit_file(root, "src/RimMandrake/OtherMod/Source/Other_fx.cs", "class A {}\n")
    commit_file(root, "src/RimMandrake/OtherMod/OtherMod_fx.csproj", "<Project/>\n")
    commit_file(root, "src/RimMandrake/OtherMod/small_list_fx.json", "{}\n")
    commit_file(root, "src/RimMandrake/OtherMod/Assemblies/Other_fx.dll", "not an assembly\n")
    commit_file(root, "src/RimMandrake/OtherMod/Textures/pic_fx.png", "not a picture\n")
    commit_file(root, "src/RimMandrake/OtherMod/notes_fx.md", "builder notes\n")
    commit_file(root, "src/RimMandrake/OtherMod/fault_one_fx.py", "planted\n")
    commit_file(root, "src/RimMandrake/OtherMod/blind_challenge/case_fx.py", "earlier cycle\n")
    commit_file(root, "infrastructure/state/thing_fx.json", "{}\n")
    sha = commit_file(root, "design/concepts/%s/version/build_state_fx.json" % MOD, "{}\n")
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    man = JB.build_room(root, sha, MOD, "blind_round", room, ["B1"], test_table=tt)
    lane1 = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    lane1_man = JB.build_room(root, sha, MOD, "blind_round", lane1, ["B1"], test_table=tt, lane="lane1")
    want = ["src/RimMandrake/Utils/rmpaths_fx.py", "src/RimMandrake/contracts/jsonl_fx.py",
            "src/RimUtinni/Weather/Defs/Geometry_fx.xml", "src/RimMandrake/OtherMod/Source/Other_fx.cs",
            "src/RimMandrake/OtherMod/OtherMod_fx.csproj", "src/RimMandrake/OtherMod/small_list_fx.json",
            "src/RimMandrake/OtherMod/Assemblies/Other_fx.dll"]
    have = [rel for rel in want if os.path.isfile(os.path.join(room, rel)) and rel in man["support"]]
    judged = [rel for rel in want if rel in man["files"]]
    walked = sorted(os.path.relpath(os.path.join(dp, f), room).replace("\\", "/")
                    for dp, _ds, fs in os.walk(room) for f in fs)
    stray = [rel for rel in walked if rel.endswith(("pic_fx.png", "notes_fx.md", "fault_one_fx.py", "case_fx.py",
                                                    "thing_fx.json", "build_state_fx.json"))]
    in_lane1 = [rel for rel in want if os.path.exists(os.path.join(lane1, rel))] + lane1_man["support"]
    JB.expand_after_lane_one(root, sha, MOD, lane1, ["B1"], test_table=tt, lane1_committed=True)
    expanded = [rel for rel in want if os.path.isfile(os.path.join(lane1, rel))]
    return ok(have == want and not judged and not set(man["files"]) & set(man["support"]) and not stray
              and not in_lane1 and expanded == want,
              "the-room-holds-the-code-and-defs-of-the-source-tree: a blind room with a test table holds the code, "
              "build files, defs, data and committed assemblies under src/ at the judged commit (a shared module, a "
              "module loaded by path, another mod's defs and code; a kind with no file in the tree stops nothing), "
              "listed under support and never under files; it holds no picture, no note, no planted-fault or "
              "earlier-cycle file, nothing outside src/ beyond the allowed list; lane 1 holds none of it until its "
              "tests are committed (have=%s; judged=%s; stray=%s; lane1=%s; expanded=%s)"
              % (have, judged, stray, in_lane1, expanded))


def t_the_room_support_files_are_never_owed_and_a_cited_folder_means_its_judged_files():
    root, sha, tt = _make_mod_repo()
    sha = commit_file(root, "src/RimMandrake/%s/data_fx/other_fx.json" % MOD, "{}\n")
    man = {"files": ["scope_bars.json", "src/RimMandrake/M/Kernel.cs"],
           "support": ["src/RimMandrake/M/Ui.cs", "src/RimMandrake/Other/Defs.xml"]}
    given = JB.look_given(sha, ["B1"], {"B1": "works"}, man, _TMP, False)
    owed = sorted(set(given["inputs"]) - set(given["optional"]))
    verdict = {"passed": [{"clause": "B1", "evidence": ["src/RimMandrake/M", "src/RimMandrake/Other",
                                                       "src/RimMandrake/Other/Defs.xml"]}]}
    JB.expand_folder_evidence(verdict, given)
    cited = verdict["passed"][0]["evidence"]
    pkt = JB.build_packet({"mod": MOD, "kind": "blind_round", "sha": sha}, ["B1"], "judge.md", {"B1": "works"}, {},
                          dict(man, room=_TMP), "L1")
    return ok(owed == ["src/RimMandrake/M/Kernel.cs"] and "src/RimMandrake/Other/Defs.xml" in given["inputs"]
              and cited == ["src/RimMandrake/M/Kernel.cs", "src/RimMandrake/Other/Defs.xml"]
              and pkt["files"] == man["files"] and pkt.get("support_note") == JB.SUPPORT_NOTE
              and "support files" in JB.JUDGE_INSTRUCTIONS,
              "the-room-support-files-are-never-owed-and-a-cited-folder-means-its-judged-files: a support file may be "
              "cited and is never owed, a cited folder is its judged files, the packet lists no support file and says "
              "what they are (owed=%s; cited=%s)" % (owed, cited))


def t_rooms_are_not_built_on_a_windows_drive_and_the_dry_room_has_no_support_tree():
    """Measured 2026-12-11: DirectSun's room with its support tree (14,555 files) built in 619 s under the look store on
    /mnt/d and in 12.2 s on the Linux disk; the tick builds a dry room before it starts a look."""
    drive = os.path.join(os.sep, "mnt", "d", "store_fx")
    local = tempfile.mkdtemp(prefix="store_", dir=_TMP)
    with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": drive}):
        off_drive = JB.look_rooms()
    with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": local}):
        beside = JB.look_rooms()
    root, sha, tt = _make_mod_repo()
    tt["bars"] = [{"id": "B1", "source": "OWNER:fx", "text": "works", "decides": ["B1"]}]
    sha = commit_file(root, "design/concepts/%s/version/test_table.json" % MOD, json.dumps(tt))
    asked = []
    with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": local}), \
            patch.object(JB, "copy_source_text", lambda *a: asked.append(1) or []), \
            patch.object(JB, "_look_owed", return_value=(tt, ["B1"])):
        faults = JB.dry_room_faults(root, MOD, "blind_round", sha)
    # the dry room itself is made where rooms are made, never in the store: measured 2026-12-11 5:09 PM PST, the tick
    # sat 6 min in disk wait building WreckedMachines' dry room (494 files) under the look store on /mnt/d
    rooms, made = tempfile.mkdtemp(prefix="rooms_", dir=_TMP), []
    with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": local}), patch.object(JB, "look_rooms", return_value=rooms), \
            patch.object(JB, "build_room", lambda root, commit, mod, kind, room, owed, **kw: made.append(room)), \
            patch.object(JB, "_look_owed", return_value=(tt, ["B1"])):
        JB.dry_room_faults(root, MOD, "blind_round", sha)
    dry_in_rooms = len(made) == 1 and os.path.dirname(made[0]) == rooms and not os.path.exists(made[0])
    return ok(not off_drive.startswith(os.sep + "mnt" + os.sep) and beside == local and faults == [] and not asked
              and dry_in_rooms,
              "rooms-are-not-built-on-a-windows-drive-and-the-dry-room-has-no-support-tree: a look store on a Windows "
              "drive keeps its records and its rooms are made on the Linux disk; the dry room copies no support tree "
              "(off=%s; beside=%s; faults=%s; support_built=%d; dry room under look_rooms()=%s)" % (
                  off_drive, beside == local, faults, len(asked), dry_in_rooms))


def t_the_room_holds_the_shared_files_of_the_judged_commit():
    root, sha, tt = _make_mod_repo()
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    JB.build_room(root, sha, MOD, "blind_round", room, ["B1"], test_table=tt)
    p = os.path.join(room, "src/RimMandrake/Utils/shared_helper.py")
    content = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
    # Real mod test_table.json schema (blind judge #1 P2): bars mapped via top-level tt["bars"] decides/supports
    # with NO "bar" field on the test dict itself
    real_tt = {
        "version": "0.3.0",
        "bars": [{"id": "inv_dig_depth", "decides": ["T_DIG"], "supports": []}],
        "tests": {
            "T_DIG": {"id": "T_DIG", "kind": "offline", "stage": "4-5", "command": "pytest",
                      "file": "src/RimMandrake/Utils/shared_helper.py"},
        },
    }
    room2 = tempfile.mkdtemp(prefix="room_real_", dir=_TMP)
    JB.build_room(root, sha, MOD, "blind_round", room2, ["inv_dig_depth"], test_table=real_tt)
    p2 = os.path.join(room2, "src/RimMandrake/Utils/shared_helper.py")
    content2 = open(p2, encoding="utf-8").read() if os.path.isfile(p2) else ""
    return ok("v2-after-lock" in content and "v2-after-lock" in content2,
              "the-room-holds-the-shared-files-of-the-judged-commit: shared read file at judged commit is copied "
              "for both spec['bar'] and real tt['bars'] decides schema (%r; %r)" % (content.strip(), content2.strip()))


def t_the_room_has_no_history():
    root, sha, tt = _make_mod_repo()
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    JB.build_room(root, sha, MOD, "blind_round", room, ["B1"], test_table=tt)
    has_git = os.path.exists(os.path.join(room, ".git"))
    r = subprocess.run(["git", "-C", room, "rev-parse", "--git-dir"], capture_output=True, text=True)
    # room is under /tmp, outside repo, so git must not find a repo inside room
    in_room_git = (r.returncode == 0 and os.path.realpath(r.stdout.strip()).startswith(os.path.realpath(room)))
    return ok(not has_git and not in_room_git,
              "the-room-has-no-history: no .git folder and no git history in room")


def t_the_room_holds_the_code_of_a_homed_mod():
    """A mod built inside another mod's folder (DirectSun in Creature Behaviors) names it in code_home.json; its room
    holds its own code from there (each home's `only`), and its judged list (`files`) none of the rest of that folder (item
    RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER). Red before: the room copied src/RimMandrake/<Mod>, which
    does not exist, so the judge got no code of the mod."""
    root, _sha, tt = _make_mod_repo()
    homed = "Homed"
    sha = commit_file(root, "design/concepts/%s/code_home.json" % homed, json.dumps({"homes": [
        {"folder": "src/RimMandrake/%s" % MOD, "only": ["src/RimMandrake/%s/Kernel.cs" % MOD,
                                                         "src/RimMandrake/%s/ModSettings.cs" % MOD]}]}))
    room = tempfile.mkdtemp(prefix="room_homed_", dir=_TMP)
    judged = JB.build_room(root, sha, homed, "blind_round", room, ["B1"], test_table=tt)["files"]
    walked = sorted(os.path.relpath(os.path.join(dp, f), room).replace("\\", "/")
                    for dp, _ds, fs in os.walk(room) for f in fs)
    room2 = tempfile.mkdtemp(prefix="room_homed_l1_", dir=_TMP)
    JB.build_room(root, sha, homed, "blind_round", room2, ["B1"], test_table=tt, lane="lane1", kernels=[], settings=[])
    added = JB.expand_after_lane_one(root, sha, homed, room2, ["B1"], test_table=tt, lane1_committed=True)
    k, ui = "src/RimMandrake/%s/ModSettings.cs" % MOD, "src/RimMandrake/%s/Ui.cs" % MOD     # Kernel.cs: the test's file
    return ok(k in walked and k in judged and ui not in judged and k in added and ui not in added,
              "the-room-holds-the-code-of-a-homed-mod: the room of a mod with code_home.json holds its own code from "
              "the named folder, and its judged list no other file of that folder (judged=%s; added=%s)"
              % (judged, added))


def t_the_room_of_lane_one_holds_no_file_outside_its_list():
    root, sha, tt = _make_mod_repo()
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    kernels = ["src/RimMandrake/%s/Kernel.cs" % MOD]
    settings = ["src/RimMandrake/%s/ModSettings.cs" % MOD]
    JB.build_room(root, sha, MOD, "blind_round", room, ["B1"], test_table=tt, lane="lane1",
                  kernels=kernels, settings=settings)
    before = sorted(os.path.relpath(os.path.join(dp, f), room).replace("\\", "/")
                    for dp, _ds, fs in os.walk(room) for f in fs)
    refused_early = False
    try:
        JB.expand_after_lane_one(root, sha, MOD, room, ["B1"], test_table=tt, lane1_committed=False)
    except JB.Refused:
        refused_early = True
    JB.expand_after_lane_one(root, sha, MOD, room, ["B1"], test_table=tt, lane1_committed=True)
    after = sorted(os.path.relpath(os.path.join(dp, f), room).replace("\\", "/")
                   for dp, _ds, fs in os.walk(room) for f in fs)
    ui_rel = "src/RimMandrake/%s/Ui.cs" % MOD
    return ok(ui_rel not in before and kernels[0] in before and settings[0] in before
              and refused_early and ui_rel in after,
              "the-room-of-lane-one-holds-no-file-outside-its-list: lane 1 holds bars/kernels/settings only until "
              "committed, then full allowed list enters (before=%s; refused=%s; after_has_ui=%s)"
              % (before, refused_early, ui_rel in after))


def t_the_program_computes_the_scope():
    owed = ["B1", "B2"]
    small_err = large_err = ""
    try:
        JB.validate_request({"mod": MOD, "kind": "blind_round", "sha": "a" * 40, "scope": ["B1"]}, owed)
    except JB.Refused as e:
        small_err = str(e)
    try:
        JB.validate_request({"mod": MOD, "kind": "blind_round", "sha": "a" * 40, "scope": ["B1", "B2", "B3"]}, owed)
    except JB.Refused as e:
        large_err = str(e)
    exact = JB.validate_request({"mod": MOD, "kind": "blind_round", "sha": "a" * 40}, owed)
    return ok(exact is True and "B1, B2" in small_err and "B1, B2" in large_err,
              "the-program-computes-the-scope: smaller or larger scope refused with owed scope printed (%r; %r)"
              % (small_err[:80], large_err[:80]))


def t_a_look_is_owed_only_for_the_delta():
    walk_passes = {"B_OLD_CLEAN": {"verdict": "PASS", "commit": "1" * 40},
                   "B_OLD_TOUCHED": {"verdict": "PASS", "commit": "1" * 40},
                   "B_OLD_REPASSED": {"verdict": "PASS", "commit": "1" * 40}}
    last_passes = {"B_NEW_PASSED": {"verdict": "PASS", "commit": "2" * 40},
                   "B_OLD_REPASSED": {"verdict": "PASS", "commit": "2" * 40}}
    # B_OLD_REPASSED was touched since walk pass (1*40) but already passed Look 1 (2*40) and is untouched since (P3)
    def touched(item, p):
        if item == "B_OLD_CLEAN":
            return False
        if item == "B_OLD_REPASSED":
            return p.get("commit") == "1" * 40
        if item == "B_NEW_PASSED":
            return False
        return True
    sc = JB.compute_scope(
        ["B_OLD_CLEAN", "B_OLD_TOUCHED", "B_OLD_REPASSED", "B_NEW_PASSED", "B_NEW"],
        round_scope={"B_NEW_PASSED", "B_NEW"},
        last_passes=last_passes,
        walk_passes=walk_passes,
        touched=touched,
        kind="code_fix",
    )
    return ok(sc["owed"] == ["B_OLD_TOUCHED", "B_NEW"] and "B_OLD_CLEAN" in sc["skipped"]
              and "B_OLD_REPASSED" in sc["skipped"] and "B_NEW_PASSED" in sc["skipped"],
              "a-look-is-owed-only-for-the-delta: walk-passed untouched bar and repassed bar are in no scope; "
              "new and touched are owed (%s)" % sc)


def t_a_blind_round_owes_only_the_round_scope():
    """ExplosiveKnockback 0.3.0, 2026-12-06: the version's round held 11 bars (2 new, 9 changed), but every other bar
    read touched since his 0.2.0 walk (the version edited shared source files), so the blind look judged all 72. The
    round challenges only the checks of the bars that are new or changed (CLAUDE.md §Each mod version gets one blind
    round); a code change alone is out of the round (design/specs/2026-11-30-one-blind-round-new-tests/boundary.md
    a-change-in-code-only). Other look kinds keep the touched rule (a-look-is-owed-only-for-the-delta)."""
    items = ["B_NEW", "B_CHANGED", "B_WALKED_TOUCHED", "B_NEVER_PASSED"]
    walk = {"B_NEW": {"verdict": "PASS", "commit": "1" * 40}, "B_WALKED_TOUCHED": {"verdict": "PASS", "commit": "1" * 40}}
    blind = JB.compute_scope(items, round_scope=["B_NEW", "B_CHANGED"], walk_passes=walk,
                             touched=lambda item, p: True, kind="blind_round")
    first = JB.compute_scope(items, round_scope=None, walk_passes=walk, touched=lambda item, p: True,
                             kind="blind_round")
    other = JB.compute_scope(items, round_scope=["B_NEW", "B_CHANGED"], walk_passes=walk,
                             touched=lambda item, p: True, kind="code_fix")
    return ok(blind["owed"] == ["B_NEW", "B_CHANGED"] and sorted(blind["skipped"]) == ["B_NEVER_PASSED",
                                                                                          "B_WALKED_TOUCHED"]
              and "not new or changed" in blind["why"]["B_WALKED_TOUCHED"]
              and first["owed"] == items and "B_WALKED_TOUCHED" in other["owed"],
              "a-blind-round-owes-only-the-round-scope: a blind_round look owes only the bars of the version's round, "
              "whatever touched the rest; a first version (no round_scope) owes every bar; another kind keeps the "
              "touched rule (%s; %s; %s)" % (blind, first["owed"], other["owed"]))


def t_a_card_reads_a_look_for_each_owed_line_item():
    sha = "a" * 40
    v1 = {"sealed": True, "void": False, "kind": "blind_round", "verdict": "PASS", "commit": sha, "scope": ["B1"],
          "passed": [{"clause": "B1", "evidence": ["a.txt"]}]}
    v2 = {"sealed": True, "void": False, "kind": "blind_round", "verdict": "PASS", "commit": sha, "scope": ["B2"],
          "passed": [{"clause": "B2", "evidence": ["a.txt"]}]}
    v_cf = {"sealed": True, "void": False, "kind": "code_fix", "verdict": "PASS", "commit": sha,
            "scope": ["B1"], "passed": [{"clause": "B1", "evidence": ["a.txt"]}], "loaded_build": "build1"}
    one_missing = JB.card_looks_complete(["B1", "B2"], [v1], sha, kind="blind_round")
    all_done = JB.card_looks_complete(["B1", "B2"], [v1, v2], sha, kind="blind_round")
    # Blind judge #1 P4: a code_fix PASS must NOT satisfy blind_round or live_game
    wrong_kind_blind = JB.card_looks_complete(["B1"], [v_cf], sha, kind="blind_round")
    wrong_kind_live = JB.card_looks_complete(["B1"], [v_cf], sha, current_build="build1", kind="live_game")
    return ok(one_missing == (False, ["B2"]) and all_done == (True, [])
              and wrong_kind_blind == (False, ["B1"]) and wrong_kind_live == (False, ["B1"]),
              "a-card-reads-a-look-for-each-owed-line-item: missing owed item or wrong look kind keeps card open "
              "(%s; %s; blind=%s; live=%s)" % (one_missing, all_done, wrong_kind_blind, wrong_kind_live))


def t_the_packet_holds_no_word_of_the_builder():
    err = ""
    try:
        JB.build_packet({"mod": MOD, "kind": "code_fix", "sha": "a" * 40, "reasoning": "trust me it works"},
                        ["B1"], "roles/code_review.md", {"B1": "works"}, {}, {"room": _TMP, "files": []}, "L1")
    except JB.Refused as e:
        err = str(e)
    pkt = JB.build_packet({"mod": MOD, "kind": "code_fix", "sha": "a" * 40},
                          ["B1"], "roles/code_review.md", {"B1": "works"}, {}, {"room": _TMP, "files": []}, "L1")
    return ok("reasoning" in err and "reasoning" not in pkt and pkt["scope"] == ["B1"],
              "the-packet-holds-no-word-of-the-builder: free-text field refused by name (%r)" % err)


def t_a_look_packet_folds_large_rooms_under_a_size_guard():
    """WreckedMachines blind look (2026-12-07T00:53Z): 4,943 room files listed twice made an 834 KB packet.
    Large rooms fold directory prefixes under FOLD_FILES_LIMIT (preserving pinned files and own mod files before
    foreign folders), non-live evidence drops duplicate files, and any packet still over PACKET_MAX_CHARS raises
    CouldNotLook."""
    sha = "a" * 40
    many = [
        "scope_bars.json",
        "design/concepts/%s/version/test_table.json" % MOD,
        "evidence/shot.png",
        "src/RimMandrake/%s/Kernel.cs" % MOD,
    ] + ["src/RimStarWars/Armoury/Textures/t_%04d.png" % i for i in range(200)]
    pkt = JB.build_packet({"mod": MOD, "kind": "blind_round", "sha": sha}, ["B1"], "judge.md",
                          {"B1": "works"}, {"commit": sha}, {"room": _TMP, "files": many}, "L-FOLD")
    folded_ok = (len(pkt["files"]) <= JB.FOLD_FILES_LIMIT
                 and "scope_bars.json" in pkt["files"]
                 and "evidence/shot.png" in pkt["files"]
                 and "src/RimMandrake/%s/Kernel.cs" % MOD in pkt["files"]
                 and sum(1 for f in pkt["files"] if not f.endswith("/")) + sum((pkt.get("files_folded") or {}).values()) == len(many))
    too_big = False
    try:
        JB.build_packet({"mod": MOD, "kind": "blind_round", "sha": sha}, ["B1"], "judge.md",
                        {"B1": "x" * (JB.PACKET_MAX_CHARS + 500)}, {"commit": sha},
                        {"room": _TMP, "files": ["scope_bars.json"]}, "L-BIG")
    except JB.CouldNotLook:
        too_big = True
    root, rsha, tt = _make_mod_repo()
    seen_ev = []
    JB.run_look(root, {"mod": MOD, "kind": "blind_round", "sha": rsha}, tempfile.mkdtemp(dir=_TMP), ["B1"],
                "judge.md", {"B1": "works"},
                lambda packet, **_: (seen_ev.append(packet["evidence"])
                                     or {"verdict_obj": _pass_of(packet), "usage": {"input_tokens": 10, "output_tokens": 5}}),
                test_table=tt)
    no_dup = len(seen_ev) == 1 and "files" not in seen_ev[0]
    return ok(folded_ok and too_big and no_dup,
              "a-look-packet-folds-large-rooms-under-a-size-guard: folded=%s too_big=%s no_dup=%s"
              % (folded_ok, too_big, no_dup))


def t_the_program_takes_the_evidence_of_a_live_look():
    br = FakeBridge(build="buildB", tick=500)
    contract = {"captures": ["cap1", "cap2"], "state_reads": ["st1"]}
    ev = JB.gather_live_evidence(contract, br, "buildB")
    # Hostile case 1: builder hands in pictures of build A for build B -> refused
    stale_refused = False
    try:
        JB.gather_live_evidence(contract, br, "buildB",
                                builder_captures=[{"name": "cap1", "build": "buildA", "tick": 500}])
    except JB.Refused:
        stale_refused = True
    # Hostile case 2: 4 of 5 captures (one capture fails) -> COULD NOT LOOK
    br_bad = FakeBridge(build="buildB", tick=500, fail_capture="cap5")
    cnl = False
    try:
        JB.gather_live_evidence({"captures": ["cap1", "cap2", "cap3", "cap4", "cap5"]}, br_bad, "buildB")
    except JB.CouldNotLook:
        cnl = True
    return ok(br.paused and len(ev["captures"]) == 2
              and all(c["build"] == "buildB" and c["tick"] == 500 for c in ev["captures"])
              and stale_refused and cnl,
              "the-program-takes-the-evidence-of-a-live-look: program stamps captures with build/tick; stale builder "
              "capture refused; missing capture is COULD NOT LOOK (stale=%s, cnl=%s)" % (stale_refused, cnl))


def t_a_live_look_cites_its_evidence_not_the_mod_tree():
    """A look at a live game judges its captures and state reads: the coverage of its verdict asks every evidence file to
    be cited, and gives the mod tree and shared pages as optional context. Two of four looks of Ignition's
    sc_second_look_smoke (2026-12-05, RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK) ended real_stop
    on 'given inputs in no passed or refused evidence' naming only source files, after a judge's whole work. Every
    other kind keeps every input owed."""
    room = tempfile.mkdtemp(prefix="room_cov_", dir=_TMP)
    os.makedirs(os.path.join(room, "evidence"))
    with open(os.path.join(room, "evidence", "reads.json"), "w") as f:
        f.write('{"A1": "a pale plume leaves the fire downwind and thins"}\n')
    files = ["scope_bars.json", "src/RimMandrake/M/Source/A.cs", "design/concepts/M/contracts.md", "evidence/reads.json"]
    manifest = {"files": files}
    live = JB.look_given("c0ffee", ["plumes"], {"plumes": "see where smoke goes"}, manifest, room, True)
    other = JB.look_given("c0ffee", ["plumes"], {"plumes": "see where smoke goes"}, manifest, room, False)
    def refuse(cited):
        return {"verdict": "REFUSE", "item": "M", "family": "look", "sha": "c0ffee", "passed": [],
                "refusals": [{"clause": "plumes", "evidence": cited, "observed": "a pale plume leaves the fire downwind"}]}

    def coverage(verdict, given):
        return [e for e in JB.validate_verdict(verdict, given) if e.startswith("coverage")]
    ok(not coverage(refuse(["evidence/reads.json"]), live),
       "a live look's refusal that cites its evidence passes coverage without citing source: %s"
       % coverage(refuse(["evidence/reads.json"]), live))
    ok(any("src/RimMandrake/M/Source/A.cs" in e for e in coverage(refuse(["evidence/reads.json"]), other)),
       "any other look kind still owes every given input")
    ok(any("evidence/reads.json" in e for e in coverage(refuse(["src/RimMandrake/M/Source/A.cs"]), live)),
       "a live look that cites no evidence file still fails coverage")


def t_the_look_holds_the_games_lock():
    root, sha, tt = _make_mod_repo()
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    br = FakeBridge(build="b1", tick=200, fp="fp1")
    gl = FakeGameLock("builder-unit-1")
    seen_holder = []

    def runner(packet, launch, attempt, retry_errors):
        seen_holder.append(gl.holder("ArchBig"))
        return {"verdict_obj": _pass_of(packet), "usage": {"input_tokens": 100, "output_tokens": 20}}

    sealed_holder = []
    res = JB.run_look(
        root, {"mod": MOD, "kind": "live_game", "sha": sha, "game": "ArchBig"}, room, ["B1"],
        "roles/live_look.md", {"B1": "works"}, runner, test_table=tt, bridge=br, game_lock=gl,
        scene_contract={"captures": ["c1"]}, deployed_build="b1",
        on_sealed=lambda r: sealed_holder.append(gl.holder("ArchBig")),
    )
    return ok(seen_holder == [res["look_id"]] and sealed_holder == [res["look_id"]]
              and gl.holder("ArchBig") == "builder-unit-1",
              "the-look-holds-the-games-lock: lock names look from start through seal, then returns to builder "
              "(during=%s; at_seal=%s; after=%s)" % (seen_holder, sealed_holder, gl.holder("ArchBig")))


def t_a_look_whose_tick_or_scene_moved_is_taken_again():
    root, sha, tt = _make_mod_repo()
    results = []
    for moved, bridge in (
        ("tick", FakeBridge(build="b1", tick=200, tick_after=205)),
        ("scene fingerprint", FakeBridge(build="b1", tick=200, fp="fp1", fp_after="fp2")),
    ):
        room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
        calls = []

        def runner(packet, launch, attempt, retry_errors):
            calls.append(attempt)
            return {"verdict_obj": _pass_of(packet), "usage": {"input_tokens": 100, "output_tokens": 10}}

        res = JB.run_look(
            root, {"mod": MOD, "kind": "live_game", "sha": sha, "game": "ArchBig"}, room, ["B1"],
            "roles/live_look.md", {"B1": "works"}, runner, test_table=tt, bridge=bridge,
            game_lock=FakeGameLock("builder-1"), scene_contract={"captures": ["c1"]}, deployed_build="b1",
        )
        results.append(ok(
            calls == [1, 2] and res["verdict"] == "PASS" and res["attempts"] == 2 and len(res["void_reasons"]) == 1,
            "a-look-whose-tick-or-scene-moved-is-taken-again: moved %s voids attempt 1 and retakes once "
            "(calls=%s; attempts=%s; void=%s)" % (moved, calls, res["attempts"], res["void_reasons"]),
        ))
    return all(results)


def t_a_look_on_a_build_that_the_game_has_not_loaded_is_refused():
    root, sha, tt = _make_mod_repo()
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    br = FakeBridge(build="buildA", tick=200)
    gl = FakeGameLock("builder-1")
    err = ""
    try:
        JB.run_look(
            root, {"mod": MOD, "kind": "live_game", "sha": sha, "game": "ArchBig"}, room, ["B1"],
            "roles/live_look.md", {"B1": "works"}, lambda **k: {}, test_table=tt, bridge=br, game_lock=gl,
            scene_contract={"captures": ["c1"]}, deployed_build="buildB",
        )
    except JB.Refused as e:
        err = str(e)
    verdicts = JB.read_sealed_verdicts(root, MOD)
    return ok("load the game" in err and "buildB" in err and not verdicts,
              "a-look-on-a-build-that-the-game-has-not-loaded-is-refused: refused with path to pass and no verdict "
              "recorded (%r; verdicts=%d)" % (err, len(verdicts)))


def t_a_link_among_the_files_to_copy_is_refused():
    ev_dir = tempfile.mkdtemp(prefix="ev_", dir=_TMP)
    outside = os.path.join(_TMP, "secret_outside.txt")
    open(outside, "w").write("builder secret")
    link_path = os.path.join(ev_dir, "cap_link.png")
    os.symlink(outside, link_path)
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    link_refused = outside_refused = False
    try:
        JB.copy_evidence_no_links([link_path], [ev_dir], room)
    except JB.Refused:
        link_refused = True
    try:
        JB.copy_evidence_no_links([outside], [ev_dir], room)
    except JB.Refused:
        outside_refused = True
    real_cap = os.path.join(ev_dir, "real.png")
    open(real_cap, "wb").write(b"PNG")
    copied = JB.copy_evidence_no_links([real_cap], [ev_dir], room)
    return ok(link_refused and outside_refused and copied == ["evidence/real.png"]
              and not os.path.islink(os.path.join(room, "evidence/real.png")),
              "a-link-among-the-files-to-copy-is-refused: symlink and outside path refused; regular copy succeeds "
              "(link=%s; outside=%s; copied=%s)" % (link_refused, outside_refused, copied))


def t_the_prepared_session_reads_only_its_list():
    allowed = [os.path.join(_TMP, "role.md")]
    open(allowed[0], "w").write("role text")
    argv = JB.prepare_argv("s1", allowed)
    clean_tp = _write_transcript(os.path.join(_TMP, "prep_ok.jsonl"), [_tool_entry("Read", {"file_path": allowed[0]})])
    grep_tp = _write_transcript(os.path.join(_TMP, "prep_grep.jsonl"),
                                [_tool_entry("Read", {"file_path": allowed[0]}, "m1"),
                                 _tool_entry("Grep", {"pattern": "foo"}, "m2")])
    r_ok = JB.check_prepared_blindness(clean_tp, allowed, [])
    r_bad = JB.check_prepared_blindness(grep_tp, allowed, [])
    return ok("--allowedTools" in argv and argv[argv.index("--allowedTools") + 1] == "Read"
              and r_ok["ok"] and not r_bad["ok"] and bool(r_bad["off_list"]),
              "the-prepared-session-reads-only-its-list: launched Read-only; grep off-list turns blindness check red "
              "(ok=%s; bad=%s)" % (r_ok, r_bad))


def t_a_prepared_session_that_holds_the_work_is_red():
    allowed = [os.path.join(_TMP, "role2.md")]
    open(allowed[0], "w").write("role text")
    clean_tp = _write_transcript(os.path.join(_TMP, "p_clean.jsonl"), [_tool_entry("Read", {"file_path": allowed[0]})])
    dirty_tp = _write_transcript(os.path.join(_TMP, "p_dirty.jsonl"),
                                 [_tool_entry("Read", {"file_path": allowed[0]}, "m1"),
                                  {"type": "assistant", "message": {"id": "m2", "content": "checked src/RimMandrake/TestMod/Kernel.cs"}}])
    markers = ["src/RimMandrake/TestMod/Kernel.cs", "deadbeef1234", "RIMMANDRAKE_TEST_ITEM"]
    g = JB.check_prepared_blindness(clean_tp, allowed, markers)
    r = JB.check_prepared_blindness(dirty_tp, allowed, markers)
    return ok(g["ok"] and not r["ok"] and bool(r["marker_hits"]),
              "a-prepared-session-that-holds-the-work-is-red: work marker turns blindness red, absent is green "
              "(green=%s; red=%s)" % (g["ok"], r["marker_hits"]))


def t_only_the_recorded_prepared_session_is_forked():
    allowed = [os.path.join(_TMP, "role3.md")]
    open(allowed[0], "w").write("role")
    tp = _write_transcript(os.path.join(_TMP, "p_sha.jsonl"), [_tool_entry("Read", {"file_path": allowed[0]})])
    rec = JB.prepare_session(MOD, "code_fix", _TMP, allowed,
                             lambda **k: {"session_id": k["session_id"], "transcript": tp})
    ok_same = JB.verify_fork_target(rec, requested_session_id=rec["session_id"])
    wrong_id = JB.verify_fork_target(rec, requested_session_id="other-session")
    with open(tp, "a", encoding="utf-8") as fh:
        fh.write('{"mutated": true}\n')
    mutated = JB.verify_fork_target(rec, requested_session_id=rec["session_id"])
    return ok(ok_same[0] is True and wrong_id[0] is False and mutated[0] is False and "sha256" in mutated[1],
              "only-the-recorded-prepared-session-is-forked: recorded id ok, wrong id or mutated sha refused "
              "(%s; %s; %s)" % (ok_same, wrong_id, mutated))


def t_a_session_that_was_given_a_packet_is_never_forked():
    allowed = [os.path.join(_TMP, "role4.md")]
    open(allowed[0], "w").write("role")
    tp = _write_transcript(os.path.join(_TMP, "p_used.jsonl"), [_tool_entry("Read", {"file_path": allowed[0]})])
    rec = JB.prepare_session(MOD, "code_fix", _TMP, allowed,
                             lambda **k: {"session_id": k["session_id"], "transcript": tp})
    rec["given_packet"] = True
    r1 = JB.verify_fork_target(rec)
    rec2 = dict(rec, given_packet=False, verdict_returned=True)
    r2 = JB.verify_fork_target(rec2)
    return ok(r1[0] is False and r2[0] is False,
              "a-session-that-was-given-a-packet-is-never-forked: used or verdict-returned session refused (%s; %s)"
              % (r1, r2))


def t_a_fork_holds_nothing_of_an_earlier_fork():
    root, sha, tt = _make_mod_repo()
    allowed = [os.path.join(_TMP, "role5.md")]
    open(allowed[0], "w").write("role")
    prep_tp = _write_transcript(os.path.join(_TMP, "p_fork.jsonl"), [_tool_entry("Read", {"file_path": allowed[0]})])
    prep = JB.prepare_session(MOD, "code_fix", _TMP, allowed,
                              lambda **k: {"session_id": k["session_id"], "transcript": prep_tp})
    prep_bytes = open(prep_tp, "rb").read()
    fork_tps = []

    def fake_fork_runner(packet, launch, attempt, retry_errors):
        # Simulate real claude --fork-session: copies prep_tp (never earlier forks) + appends this look's line
        tp = os.path.join(_TMP, "fork_%s.jsonl" % packet["look_id"])
        with open(tp, "wb") as fh:
            fh.write(prep_bytes)
            fh.write((json.dumps({"look_id": packet["look_id"]}) + "\n").encode("utf-8"))
        fork_tps.append((packet["look_id"], tp))
        return {"verdict_obj": _pass_of(packet), "transcript": tp, "prep_message_ids": ["m1"],
                "usage": {"input_tokens": 500, "output_tokens": 50}}

    r1 = JB.run_look(root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"],
                     allowed[0], {"B1": "works"}, fake_fork_runner, test_table=tt, prep_rec=prep)
    r2 = JB.run_look(root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"],
                     allowed[0], {"B1": "works"}, fake_fork_runner, test_table=tt, prep_rec=prep)
    tp2_text = open(fork_tps[1][1], encoding="utf-8").read()
    return ok(r1["mode"] == "fork" and r2["mode"] == "fork" and r1["look_id"] not in tp2_text
              and JB.sha256_file(prep_tp) == prep["transcript_sha256"],
              "a-fork-holds-nothing-of-an-earlier-fork: fork 2 holds no line of fork 1 and prep unchanged")


def t_a_forks_spend_is_its_own():
    import role_launch as RL
    res = {
        "usage": {"input_tokens": 1000, "cache_creation_input_tokens": 500,
                  "cache_read_input_tokens": 80000, "output_tokens": 200},
        "modelUsage": {"claude-opus-5-5": {"inputTokens": 10000, "cacheCreationInputTokens": 70000,
                                           "cacheReadInputTokens": 80000, "outputTokens": 2000}},
    }
    own = JB.fork_spend(res, model="opus")
    with_parent = RL.run_tokens(res)
    # Opus 5.5 weights: 1*1000 + 2*500 + 0.05*80000 + 5*200 = 7000; modelUsage is 164,000
    return ok(own == 7000 and with_parent > 100_000,
              "a-forks-spend-is-its-own: spend read from usage (%s), not modelUsage (%s)" % (own, with_parent))


def t_no_prepared_session_means_a_cold_start():
    root, sha, tt = _make_mod_repo()
    r_none = JB.run_look(
        root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"],
        "roles/code_review.md", {"B1": "works"},
        lambda **k: {"verdict_obj": _pass_of(k["packet"]), "usage": {"input_tokens": 100, "output_tokens": 10}},
        test_table=tt, prep_rec=None,
    )
    bad_prep = {"session_id": "bad", "transcript": os.path.join(_TMP, "missing.jsonl"), "transcript_sha256": "00"}
    r_bad = JB.run_look(
        root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"],
        "roles/code_review.md", {"B1": "works"},
        lambda **k: {"verdict_obj": _pass_of(k["packet"]), "usage": {"input_tokens": 100, "output_tokens": 10}},
        test_table=tt, prep_rec=bad_prep,
    )
    return ok(r_none["mode"] == "cold" and r_none["verdict"] == "PASS"
              and r_bad["mode"] == "cold" and r_bad["verdict"] == "PASS",
              "no-prepared-session-means-a-cold-start: absent or refused prepared session starts cold and returns "
              "verdict (%s; %s)" % (r_none["mode"], r_bad["mode"]))


def t_the_judges_unit_gets_a_clean_environment():
    dirty = {"PATH": "/usr/bin", "HOME": "/home/x", "RM_DETACHED_UNIT": "rm-b1", "RM_ROLE_UNIT": "rm-b1",
             "RM_WORK_BUNDLE": "WB-1", "RM_MODLEDGER_WRITER": "HOLDER.1", "CLAUDE_CODE_SESSION_ID": "abc",
             "RIMFLOW_SEAT": "BENCH"}
    spec = JB.judge_launch_spec("/tmp/room1", "code_fix", base_env=dirty)
    env, argv = spec["env"], spec["argv"]
    leaked = [k for k in env if any(k.startswith(p) for p in JB.BUILDER_ENV_PREFIXES)]
    dis = argv[argv.index("--disallowedTools") + 1] if "--disallowedTools" in argv else ""
    return ok(not leaked and "PATH" in env and "session_search" in dis,
              "the-judges-unit-gets-a-clean-environment: no builder env vars leaked and session_search disallowed "
              "(leaked=%s; dis=%s)" % (leaked, dis))


def t_the_verdict_is_sealed_before_any_exchange():
    root, sha, tt = _make_mod_repo()
    order = []

    def runner(packet, launch, attempt, retry_errors):
        return {"verdict_obj": _valid_refusal(sha), "usage": {"input_tokens": 100, "output_tokens": 20}}

    res = JB.run_look(
        root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"],
        "roles/code_review.md", {"B1": "B1: works cleanly"}, runner, test_table=tt,
        given_builder=lambda pkt: {"sha": sha, "criteria": {"B1": "B1: works cleanly"},
                                   "inputs": {"src/RimMandrake/TestMod/Kernel.cs": None}, "root": pkt["room"]},
        on_sealed=lambda r: order.append(("sealed", r["writer"], r["sealed"])),
        on_exchange=lambda r: order.append(("exchange", r["sealed"])),
    )
    return ok(len(order) == 2 and order[0][0] == "sealed" and order[0][1].startswith("JUDGE.")
              and order[0][2] is True and order[1] == ("exchange", True) and res["sealed"],
              "the-verdict-is-sealed-before-any-exchange: verdict sealed under JUDGE.<id> before builder exchange "
              "(%s)" % (order,))


def t_a_refusal_is_a_record_of_the_refusal_contract():
    root, sha, tt = _make_mod_repo()
    def rejects_first(break_refusal, expected_error):
        calls = []

        def runner(packet, launch, attempt, retry_errors):
            calls.append(retry_errors)
            verdict = _valid_refusal(sha)
            if retry_errors is None:
                break_refusal(verdict["refusals"][0])
            return {"verdict_obj": verdict, "usage": {"input_tokens": 100, "output_tokens": 10}}

        res = JB.run_look(
            root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"],
            "roles/code_review.md", {"B1": "B1: works cleanly"}, runner, test_table=tt,
            given_builder=lambda pkt: {"sha": sha, "criteria": {"B1": "B1: works cleanly"},
                                       "inputs": {"src/RimMandrake/TestMod/Kernel.cs": None}, "root": pkt["room"]},
        )
        return ok(len(calls) == 2 and calls[0] is None
                  and any(expected_error in error for error in calls[1] or []) and res["reasked_for_contract"]
                  and res["verdict"] == "REFUSE" and res["refusals"][0]["key"]["fault_class"] == "wrong value",
                  "a-refusal-is-a-record-of-the-refusal-contract: %s triggers one re-ask (%s)" % (expected_error, calls))

    missing_key = rejects_first(lambda refusal: refusal.pop("key"), "missing fault key")
    empty_would_pass = rejects_first(lambda refusal: refusal.update(would_pass="fix it"), "would_pass")
    return missing_key and empty_would_pass


def t_a_fault_class_outside_the_list_is_repaired_to_other():
    """A fault of form is repaired where it is found (standing_rulings.md §A fault of form is repaired where it is found).
    Measured 2026-12-07 08:48-09:07 PST: ExplosiveKnockback's blind look (rm-card-look-explosiveknockback-1-bb3c79a4cdb5)
    returned three refusals, each keyed fault_class 'check_blind_spot' (the list has 'other' for a fault of no listed
    class), stopped as a real stop, and spent the fifth of its tries. The program writes 'other' and keeps the judge's
    word in key.fault_class_said; a refusal with no class at all is still a form error."""
    root, sha, tt = _make_mod_repo()
    calls = []

    def runner(packet, launch, attempt, retry_errors):
        calls.append(retry_errors)
        v = _valid_refusal(sha, key_override={"line_item": "B1", "target_id": "zero_input",
                                              "fault_class": "check_blind_spot"})
        return {"verdict_obj": v, "usage": {"input_tokens": 100, "output_tokens": 10}}

    given = lambda pkt: {"sha": sha, "criteria": {"B1": "B1: works cleanly"},
                         "inputs": {"src/RimMandrake/TestMod/Kernel.cs": None}, "root": pkt["room"]}
    stopped = None
    res = {}
    try:
        res = JB.run_look(root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"],
                          "roles/code_review.md", {"B1": "B1: works cleanly"}, runner, test_table=tt,
                          given_builder=given)
    except JB.Refused as exc:
        stopped = str(exc)
    key = ((res.get("refusals") or [{}])[0]).get("key") or {}
    bare = _valid_refusal(sha, key_override={"line_item": "B1", "target_id": "zero_input", "fault_class": ""})
    notes = JB.repair_fault_classes(bare)
    return ok(stopped is None and calls == [None] and res.get("verdict") == "REFUSE"
              and key.get("fault_class") == "other" and key.get("fault_class_said") == "check_blind_spot"
              and notes == [] and any("fault key" in e or "fault_class" in e for e in JB.validate_verdict(
                  bare, given({"room": "x"}))),
              "a-fault-class-outside-the-list-is-repaired-to-other: no stop, no re-ask, key other (stopped=%s, calls=%s, "
              "key=%s, empty class left alone: %s)" % (stopped, calls, key, notes))


def t_a_refusal_still_malformed_after_the_reask_is_set_aside():
    """A fault of form never stops the work (standing_rulings.md §A fault of form is repaired where it is found). Measured
    2026-12-06: the WreckedMachines blind look (rm-card-look-wreckedmachines-1-5ab5bc1e58df) returned 25 refusals; after the
    one re-ask 4 still quoted too few words of their evidence, and the whole loop stopped as a real stop, losing 21 sound
    refusals. A refusal still malformed after the re-ask is set aside with its form errors (refusals_set_aside, it binds
    nothing) and the look goes on with the sound ones; when no sound refusal is left it refuses as before."""
    root, sha, tt = _make_mod_repo()
    crit = {"B1": "B1: works cleanly", "B2": "B2: stays quiet"}

    def look(n_good):
        def runner(packet, launch, attempt, retry_errors):
            v = _valid_refusal(sha)
            bad = _valid_refusal(sha, clause="B2", crit_text="B2: stays quiet")["refusals"][0]
            bad.pop("would_pass")
            v["refusals"] = v["refusals"][:n_good] + [bad]
            return {"verdict_obj": v, "usage": {"input_tokens": 100, "output_tokens": 10}}
        try:
            return JB.run_look(
                root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1", "B2"],
                "roles/code_review.md", crit, runner, test_table=tt,
                given_builder=lambda pkt: {"sha": sha, "criteria": crit,
                                           "inputs": {"src/RimMandrake/TestMod/Kernel.cs": None}, "root": pkt["room"]})
        except JB.Refused as exc:
            return {"refused": str(exc)}
    kept = look(1)
    # `lone` is refused as malformed, which writes a judge stop: in its own store, or every later look of this kind on
    # B1 and B2 in this file is refused
    with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": tempfile.mkdtemp(dir=_TMP)}):
        lone = look(0)
    aside = kept.get("refusals_set_aside") or []
    return ok(kept.get("verdict") == "REFUSE" and len(kept.get("refusals") or []) == 1
              and len(aside) == 1 and aside[0]["refusal"]["clause"] == "B2"
              and any("would_pass" in e for e in aside[0]["form_errors"])
              and "malformed judge verdict after re-ask" in lone.get("refused", ""),
              "a-refusal-still-malformed-after-the-reask-is-set-aside: kept %d, set aside %d; a verdict of malformed "
              "refusals only still refuses (%s)" % (len(kept.get("refusals") or []), len(aside), lone.get("refused", lone)))


def _repeated_clause_look(second_changes, reask=None):
    """A look whose first answer holds two refusal records of clause B1 (and a well-formed B2 one when `reask` is
    'with_b2'). -> (result or {'refused': text}, the retry_errors of each call)."""
    root, sha, tt = _make_mod_repo()
    crit = {"B1": "B1: works cleanly"}
    if reask == "with_b2":
        crit["B2"] = "B2: stays quiet"
    calls = []

    def two_records():
        v = _valid_refusal(sha)
        second = _valid_refusal(sha)["refusals"][0]
        second["observed"] = "Kernel class ok method also returns wrong number under second input"
        second["key"] = {"line_item": "B1", "target_id": "second_input", "fault_class": "wrong value"}
        second.update(second_changes)
        v["refusals"].append(second)
        return v

    def runner(packet, launch, attempt, retry_errors):
        calls.append(retry_errors)
        v = two_records()
        if retry_errors is not None and reask == "one_record":
            v = _valid_refusal(sha)
        if reask == "with_b2":
            v["refusals"].append(_valid_refusal(sha, clause="B2", crit_text="B2: stays quiet")["refusals"][0])
        return {"verdict_obj": v, "usage": {"input_tokens": 100, "output_tokens": 10}}
    try:
        res = JB.run_look(
            root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), list(crit),
            "roles/code_review.md", crit, runner, test_table=tt,
            given_builder=lambda pkt: {"sha": sha, "criteria": crit,
                                       "inputs": {"src/RimMandrake/TestMod/Kernel.cs": None}, "root": pkt["room"]})
    except JB.Refused as exc:
        res = {"refused": str(exc)}
    return res, calls


def t_a_clause_repeated_with_one_verdict_is_kept_once():
    """A fault of form is repaired where it is found (standing_rulings.md). Measured 2026-12-10 PST: the Ignition blind
    look rm-card-look-ignition-1-217d2cbdd869 (880,929 weighted tokens) got two refusal records of clause each_effect_once,
    both criterion_verdict sound and each with its own observed, evidence and fix; after the one re-ask 'one record per
    clause; repeated: each_effect_once' stopped the look as a real stop. Two records of one clause with one
    criterion_verdict are one refusal said twice: the tool merges them (observed, evidence, would_pass and fixes of both
    kept, one record, one counted refusal), notes it in evidence_repaired, and asks nothing."""
    res, calls = _repeated_clause_look({})
    refs = res.get("refusals") or []
    one = refs[0] if len(refs) == 1 else {}
    return ok(calls == [None] and res.get("verdict") == "REFUSE" and len(refs) == 1 and one.get("clause") == "B1"
              and "returns wrong number when called" in str(one.get("observed"))
              and "also returns wrong number under second input" in str(one.get("observed"))
              and "second_input" in json.dumps(one.get("also_keyed"))
              and any("B1" in n and "merged" in n for n in res.get("evidence_repaired") or []),
              "a-clause-repeated-with-one-verdict-is-kept-once: no re-ask, one record keeps both observed texts "
              "(res=%s, calls=%s)" % (res.get("refused") or [r.get("clause") for r in refs], calls))


def t_a_clause_repeated_with_differing_verdicts_goes_back_to_the_judge():
    """Two records of one clause whose criterion_verdict differ (sound / flawed) are a contradiction the tool will not
    settle for the judge (a repair never invents a verdict): the one re-ask carries a REPAIR line that names the clause
    and the verdict of each record, the judge's single record is taken, and a clause still repeated after the re-ask is set
    aside with its form errors while the look goes on with the well-formed refusals."""
    differ = {"criterion_verdict": "flawed", "criterion_why": "The bar names no case a reader could decide on."}
    res, calls = _repeated_clause_look(differ, reask="one_record")
    asked = " ".join(str(e) for e in (calls[1] if len(calls) == 2 and calls[1] else []))
    back_ok = (len(calls) == 2 and "REPAIR:" in asked and "B1" in asked and "sound" in asked and "flawed" in asked
               and res.get("verdict") == "REFUSE" and [r.get("clause") for r in res.get("refusals") or []] == ["B1"])
    res2, calls2 = _repeated_clause_look(differ, reask="with_b2")
    aside = res2.get("refusals_set_aside") or []
    return ok(back_ok and len(calls2) == 2 and res2.get("verdict") == "REFUSE"
              and [r.get("clause") for r in res2.get("refusals") or []] == ["B2"] and len(aside) == 2
              and all("REPAIR:" in " ".join(a["form_errors"]) for a in aside),
              "a-clause-repeated-with-differing-verdicts-goes-back-to-the-judge: REPAIR line to the judge (%s); still "
              "repeated -> both set aside, B2 goes on (res2=%s)" % (asked[:200], res2.get("refused") or len(aside)))


class _NeutralAnswers:
    """Stands for judge_beside._judge_process: gives the next answer text to each neutral read."""
    def __init__(self, texts):
        self.texts, self.prompts = list(texts), []

    def __call__(self, argv, cwd, env, prompt, runner, **kw):
        self.prompts.append(prompt)
        return {"result": self.texts.pop(0)}


def t_a_neutral_reader_with_no_verdict_is_asked_again():
    """Measured 2026-12-10 PST: the Ignition blind look rm-card-look-ignition-1-6f7ab0f585eb (1,354,741 weighted tokens)
    reached the third refusal of each_effect_once; its neutral reader (no tools) answered with tool calls for a room it
    does not have (its transcript: an empty message, then four Bash calls as text) and the look stopped with 'the neutral
    reader returned no criterion verdict'. The ask now says that no tool or file exists and that only the words are
    judged; a verdict held in another form (prose around the JSON, key 'verdict') is read; an answer with none is asked
    once again with a REPAIR line; an answer with none after that is an UNREAD read, never a made-up verdict."""
    verdict = '{"criterion_verdict": "sound", "reason": "clear"}'
    calls = []
    with patch.object(JB, "judge_launch_spec", return_value={"argv": ["claude"], "env": {}}), \
            patch.object(JB.tempfile, "TemporaryDirectory", lambda **kw: _TempDir()):
        def read(texts):
            fake = _NeutralAnswers(texts)
            with patch.object(JB, "_judge_process", fake):
                try:
                    return JB.neutral_read("B1", {"B1": "works"}, "blind_round", "opus", _TMP, None), fake.prompts
                except JB.CouldNotLook as exc:
                    return {"raised": str(exc)}, fake.prompts
        tool_calls = "<invoke name=\"Bash\"><parameter name=\"command\">ls</parameter></invoke>"
        again, p_again = read([tool_calls, verdict])
        prose, p_prose = read(["My reading: " + verdict + " That is all."])
        said_verdict, _ = read(['{"verdict": "flawed", "reason": "vague"}'])
        none_twice, p_none = read([tool_calls, tool_calls])
    first = p_again[0] if p_again else ""
    return ok(again.get("criterion_verdict") == "sound" and len(p_again) == 2 and "REPAIR:" in p_again[1]
              and "no tool" in first.lower() and prose.get("criterion_verdict") == "sound" and len(p_prose) == 1
              and said_verdict.get("criterion_verdict") == "flawed"
              and none_twice.get("criterion_verdict") is None and none_twice.get("unread") and len(p_none) == 2,
              "a-neutral-reader-with-no-verdict-is-asked-again: asked again (%d asks), prose read, verdict key read, "
              "twice none -> unread (%s)" % (len(p_again), none_twice))


class _TempDir:
    def __enter__(self):
        return tempfile.mkdtemp(dir=_TMP)

    def __exit__(self, *a):
        return False


def t_an_unread_neutral_read_does_not_stop_the_loop_and_is_asked_again():
    """The loop never reads an UNREAD neutral read as sound or as flawed: it stops nothing, keeps the alarm of the bar's
    refusal, and asks the neutral reader again at the bar's next refusal until it returns a verdict."""
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)
    reads = iter([{"criterion_verdict": None, "unread": "no verdict twice"}, {"criterion_verdict": "sound"}])
    asked = []
    verdicts = iter([
        {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.U1", "refusals": [_loop_ref("B1", "case_one")]},
        {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.U2", "refusals": [_loop_ref("B1", "case_two")]},
        {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.U3"}])

    def neutral(*a):
        asked.append(a[0])
        return next(reads)

    def mod_fixer(refusal, launch, judge_session_id, commit, refusals=None):
        return {"commit": "b" * 40, "published_from": clone, "changed_files": ["Kernel.cs"],
                "test_id": "T_%d" % len(asked), "red_on_judged": True, "green_on_fix": True}
    out = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1"], tempfile.mkdtemp(dir=_TMP),
                            "roles/code_review.md", {"B1": "works"}, lambda **kw: next(verdicts),
                            mod_fixer_fn=mod_fixer, neutral_fixer_fn=neutral, fixer_clone=clone,
                            prior_bar_refusals={"B1": JB.CS.setting("judge.bar_refusals") - 1})
    return ok(asked == ["B1", "B1"] and out["passed"] == ["B1"] and not out["stopped"] and len(out["alarms"]) == 1
              and not out["needs_conductor"],
              "an-unread-neutral-read-does-not-stop-the-loop-and-is-asked-again: asked %s, passed %s, stopped %s, "
              "alarms %d" % (asked, out["passed"], out["stopped"], len(out["alarms"])))


def t_a_look_that_ended_on_a_wait_spends_no_trial():
    """Measured 2026-12-10 PST: Ignition's look rm-card-look-ignition-1-87f2479a46f8 ended on 'wait for a Claude host with
    room on its plan account' (0 tokens, cause real_stop) and was counted as one of the visit's three tries; with the two
    stops of the same night the tries were spent and nothing launched. A wait ends by itself and spends no trial
    (standing_rulings.md §No trial is spent by a system failure): the look records it as cause wait, the tick starts a fresh
    look even with its tries spent, and the relaunch's book entry does not count it."""
    unit = "rm-card-look-testmod-1-aaaaaaaaaaaa"
    at0 = NOW - 7200
    wait_end = {"kind": "judge_loop", "look_kind": "blind_round", "mod": MOD, "cause": "wait", "unit": unit,
                "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 3600)), "commit": "b" * 40,
                "looks": [], "repairs": [], "why": "wait for a Claude host with room on its plan account"}
    x = {"cycle": 1, "visit_id": "0.3.0#1", "at": at0, "program_look": True, "unit": unit, "cap_tokens": 1_000_000,
         "stopped_before": ["rm-x1", "rm-x2"]}
    rows, launches = MD.decide(cfg(), {"mods": {MOD: {"blind_auto": [dict(x)]}}},
                               {MOD: blind_facts(live_units=[], look_ends=[wait_end], look_rows=[])}, NOW)
    row = rows[0]
    entry = MD.card_look_entry(dict(row, cycle=1, cap=5), NOW, "rm-new")
    stop_end = dict(wait_end, cause="real_stop")
    rows2, launches2 = MD.decide(cfg(), {"mods": {MOD: {"blind_auto": [dict(x)]}}},
                                 {MOD: blind_facts(live_units=[], look_ends=[stop_end], look_rows=[])}, NOW)
    # the loop itself: a router wait inside the look is recorded as cause wait, not real_stop
    root = tempfile.mkdtemp(dir=_TMP)
    old_prepare = JB.prepare

    def waiting(*a, **k):
        raise JB.RouteWait("wait for a Claude host with room on its plan account")
    JB.prepare = waiting
    try:
        out = JB.run_card_remediation(root, MOD, "blind_round", "a" * 40, "opus", None, None)
    finally:
        JB.prepare = old_prepare
    rec = [json.loads(l) for l in open(os.path.join(root, "design", "concepts", MOD, JB.SEALED_REL)) if l.strip()]
    return ok(row["decision"] == "launch" and MOD in launches and row.get("retry_wait") is True
              and entry.get("stopped_before") == ["rm-x1", "rm-x2"] and "no trial spent" in str(row.get("why"))
              and rows2[0]["decision"] == "stopped" and not launches2
              and [r.get("cause") for r in rec] == ["wait"] and out.get("verdict") == "STOPPED",
              "a-look-that-ended-on-a-wait-spends-no-trial: wait -> fresh look (%s), tries kept %s; the same look as a "
              "real_stop with the tries spent still stops (%s); the loop writes %s" % (
                  row["decision"], entry.get("stopped_before"), rows2[0]["decision"], [r.get("cause") for r in rec]))


def t_a_cited_folder_is_read_as_the_given_files_in_it():
    """Measured 2026-12-06: the third WreckedMachines blind look (rm-card-look-wreckedmachines-1-d4ff897a0339) cited a
    folder in 18 of its 29 refusals ('src/RimMandrake/WreckedMachines/Defs/ThoughtDefs'); each was 'not one of the inputs',
    and the look stopped. A cited folder that holds given inputs is read as those inputs, with a note, and asks no re-ask.
    And a set-aside that leaves given inputs uncited (the input-coverage error, which names no refusal) still goes on."""
    root, sha, tt = _make_mod_repo()
    calls = []
    crit = {"B1": "B1: works cleanly", "B2": "B2: stays quiet"}

    def runner(packet, launch, attempt, retry_errors):
        calls.append(retry_errors)
        v = _valid_refusal(sha)
        v["refusals"][0]["evidence"] = ["src/RimMandrake/TestMod"]
        bad = _valid_refusal(sha, clause="B2", crit_text="B2: stays quiet", ev_ref="src/RimMandrake/Other/Third.cs")
        bad = bad["refusals"][0]
        bad.pop("would_pass")
        v["refusals"].append(bad)
        return {"verdict_obj": v, "usage": {"input_tokens": 100, "output_tokens": 10}}
    res = JB.run_look(
        root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1", "B2"],
        "roles/code_review.md", crit, runner, test_table=tt,
        given_builder=lambda pkt: {"sha": sha, "criteria": crit, "root": pkt["room"],
                                   "inputs": {"src/RimMandrake/TestMod/Kernel.cs": None,
                                              "src/RimMandrake/TestMod/Other.cs": "Kernel class ok method returns",
                                              "src/RimMandrake/Other/Third.cs": "Third class ok method body"}})
    kept = res.get("refusals") or []
    return ok(len(kept) == 1 and kept[0]["evidence"] == ["src/RimMandrake/TestMod/Kernel.cs", "src/RimMandrake/TestMod/Other.cs"]
              and len(res.get("refusals_set_aside") or []) == 1 and res.get("evidence_repaired")
              and any("coverage: given inputs" in n for n in res.get("form_notes") or []),
              "a-cited-folder-is-read-as-the-given-files-in-it: kept %s; set aside %d; repaired %s; notes %s"
              % ([r.get("evidence") for r in kept], len(res.get("refusals_set_aside") or []), res.get("evidence_repaired"),
                 res.get("form_notes")))


def t_an_input_coverage_error_alone_becomes_a_form_note():
    """ExplosiveKnockback blind look 2026-12-06 21:13Z stopped on `coverage: given inputs in no passed or refused
    evidence` alone after re-ask even though every refusal was well-formed."""
    root, sha, tt = _make_mod_repo()
    crit = {"B1": "B1: works cleanly"}

    def runner(packet, launch, attempt, retry_errors):
        return {"verdict_obj": _valid_refusal(sha), "usage": {"input_tokens": 100, "output_tokens": 10}}

    res = JB.run_look(
        root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"],
        "roles/code_review.md", crit, runner, test_table=tt,
        given_builder=lambda pkt: {"sha": sha, "criteria": crit, "root": pkt["room"],
                                   "inputs": {"src/RimMandrake/TestMod/Kernel.cs": None,
                                              "src/RimMandrake/TestMod/Uncited.cs": "extra context file"}})
    return ok(res.get("verdict") == "REFUSE" and len(res.get("refusals") or []) == 1
              and not (res.get("refusals_set_aside") or [])
              and any("coverage: given inputs" in n for n in (res.get("form_notes") or [])),
              "an-input-coverage-error-alone-becomes-a-form-note: verdict=%s refs=%d notes=%s"
              % (res.get("verdict"), len(res.get("refusals") or []), res.get("form_notes")))


def t_a_look_classes_missing_inputs_later_stage_flawed_bars_and_polish():
    """RIMMANDRAKE_FIX_LOOK_JUDGE_REFUSES_FOR_MISSING_INPUTS_AND_LATER_STAGE: look verdicts distinguish COULD NOT LOOK
    (with one-shot room repair for commit files, refusing forbidden paths), LATER STAGE (owed work, never holds offline
    card), BAR FLAWED (criteria repair via neutral fixer), and POLISH (one line on version/polish.md) beside REFUSE."""
    root, sha, tt = _make_mod_repo()
    # Add a shared helper outside src/ (so outside the support tree) to the commit for room repair testing
    helper_rel = "design/RimMandrake/_Shared/Extra_fx.md"
    helper_abs = os.path.join(root, helper_rel)
    os.makedirs(os.path.dirname(helper_abs), exist_ok=True)
    with open(helper_abs, "w", encoding="utf-8") as fh:
        fh.write("public static class Extra { public static int V => 1; }\n")
    subprocess.run(["git", "-C", root, "add", helper_rel], check=True, capture_output=True)
    subprocess.run(["git", "-C", root, "commit", "-q", "-m", "add shared helper"], check=True, capture_output=True)
    sha = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()

    # 1. COULD NOT LOOK -> repairs room once from commit and re-asks
    crit = {"B1": "B1: works cleanly"}
    calls = []

    def repair_runner(packet, launch, attempt, retry_errors):
        calls.append(len(packet["files"]))
        if not os.path.isfile(os.path.join(packet["room"], helper_rel)):
            return {"verdict_obj": {"verdict": "COULD NOT LOOK", "passed": [], "refusals": [],
                                    "could_not_look": [{"clause": "B1", "missing": [helper_rel],
                                                        "why": "FileNotFoundError: Extra.cs absent"}]},
                    "usage": {"input_tokens": 50, "output_tokens": 10}}
        return {"verdict_obj": {"verdict": "PASS", "passed": [{"clause": "B1", "evidence": [helper_rel]}],
                                "refusals": []},
                "usage": {"input_tokens": 50, "output_tokens": 10}}

    rep_res = JB.run_look(root, {"mod": MOD, "kind": "blind_round", "sha": sha},
                          tempfile.mkdtemp(dir=_TMP), ["B1"], "judge.md", crit, repair_runner, test_table=tt)
    repaired_ok = (len(calls) == 2 and rep_res.get("verdict") == "PASS"
                   and helper_rel in (rep_res.get("repaired_room_files") or []))
    # a path under src/ that the support tree holds is in the room: a judge that still misses it gets no second ask
    sha = commit_file(root, "src/RimMandrake/_Shared/Extra_fx.cs", "class Extra {}\n")
    asked = []
    held_res = JB.run_look(
        root, {"mod": MOD, "kind": "blind_round", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"], "judge.md", crit,
        lambda **kw: asked.append(1) or {
            "verdict_obj": {"verdict": "COULD NOT LOOK", "passed": [], "refusals": [], "could_not_look": [
                {"clause": "B1", "missing": ["src/RimMandrake/_Shared/Extra_fx.cs"], "why": "absent"}]},
            "usage": {"input_tokens": 50, "output_tokens": 10}},
        test_table=tt,
    )
    repaired_ok = repaired_ok and len(asked) == 1 and not held_res.get("repaired_room_files")

    # 2. LATER STAGE -> seals LATER STAGE, starts_fix=False, card_looks_complete reads met
    later_res = JB.run_look(
        root, {"mod": MOD, "kind": "blind_round", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"], "judge.md", crit,
        lambda **kw: {"verdict_obj": {"verdict": "LATER STAGE", "passed": [], "refusals": [],
                                      "later_stage": [{"clause": "B1", "stage": "in_game",
                                                       "why": "Needs live game scene"}]},
                      "usage": {"input_tokens": 50, "output_tokens": 10}},
        test_table=tt,
    )
    later_ok = (later_res.get("verdict") == "LATER STAGE" and later_res.get("starts_fix") is False
                and JB.card_looks_complete(["B1"], [later_res], sha, kind="blind_round")[0])

    # 3. BAR FLAWED -> seals BAR FLAWED, loop routes to neutral_fixer_fn and starts 0 mod fixers
    flawed_res = JB.run_look(
        root, {"mod": MOD, "kind": "blind_round", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"], "judge.md",
        {"B1": "B1"},
        lambda **kw: {"verdict_obj": {"verdict": "BAR FLAWED", "passed": [], "refusals": [],
                                      "bar_flawed": [{"clause": "B1", "criterion_verdict": "flawed",
                                                      "why": "Bar text is only its id"}]},
                      "usage": {"input_tokens": 50, "output_tokens": 10}},
        test_table=tt,
    )
    nf_seen, fx_seen = [], []
    loop_flawed = JB.run_judge_loop(
        root, MOD, "blind_round", sha, ["B1"], tempfile.mkdtemp(dir=_TMP), "judge.md", {"B1": "B1"},
        look_fn=lambda **kw: flawed_res,
        mod_fixer_fn=lambda **kw: fx_seen.append(kw) or {},
        neutral_fixer_fn=lambda li, ref, looks: nf_seen.append(li) or {"criterion_verdict": "flawed"},
        fixer_clone=tempfile.mkdtemp(dir=_TMP),
    )
    flawed_ok = (flawed_res.get("verdict") == "BAR FLAWED" and flawed_res.get("starts_fix") is False
                 and nf_seen == ["B1"] and not fx_seen and not loop_flawed.get("bar_refusals"))

    # 4. POLISH -> appends one line to design/concepts/<Mod>/version/polish.md, starts no fix
    polish_res = JB.run_look(
        root, {"mod": MOD, "kind": "blind_round", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"], "judge.md", crit,
        lambda **kw: {"verdict_obj": {"verdict": "POLISH",
                                      "passed": [{"clause": "B1", "evidence": list(kw["packet"]["files"])}],
                                      "refusals": [],
                                      "polish": [{"clause": "B1", "file": "src/RimMandrake/TestMod/Kernel.cs",
                                                  "what": "rename helper parameter for readability"}]},
                      "usage": {"input_tokens": 50, "output_tokens": 10}},
        test_table=tt,
    )
    ptxt = open(os.path.join(root, "design", "concepts", MOD, "version", "polish.md"), encoding="utf-8").read()
    polish_ok = (polish_res.get("verdict") == "POLISH" and polish_res.get("starts_fix") is False
                 and "rename helper parameter for readability" in ptxt)

    return ok(repaired_ok and later_ok and flawed_ok and polish_ok,
              "a-look-classes-missing-inputs-later-stage-flawed-bars-and-polish: repaired=%s later=%s flawed=%s polish=%s"
              % (repaired_ok, later_ok, flawed_ok, polish_ok))


def t_an_untested_briefs_refusal_starts_no_fix():
    root, sha, tt = _make_mod_repo()
    exchanged = []

    def runner(packet, launch, attempt, retry_errors):
        return {"verdict_obj": _valid_refusal(sha), "usage": {"input_tokens": 100, "output_tokens": 10}}

    res = JB.run_look(
        root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"],
        "roles/live_look.md", {"B1": "B1: works cleanly"}, runner, test_table=tt,
        calibration_status="UNTESTED",
        given_builder=lambda pkt: {"sha": sha, "criteria": {"B1": "B1: works cleanly"},
                                   "inputs": {"src/RimMandrake/TestMod/Kernel.cs": None}, "root": pkt["room"]},
        on_exchange=lambda r: exchanged.append(r),
    )
    stored = JB.read_sealed_verdicts(root, MOD)
    return ok(res["verdict"] == "REFUSE" and res["starts_fix"] is False and res["holds_card"] is False
              and not exchanged and len(stored) == 1,
              "an-untested-briefs-refusal-starts-no-fix: stored and shown, starts no fix, holds no card "
              "(starts_fix=%s; holds_card=%s; exchanged=%d)" % (res["starts_fix"], res["holds_card"], len(exchanged)))


def t_a_verdict_names_what_it_judged():
    root, sha, tt = _make_mod_repo()
    br = FakeBridge(build="build42", tick=777, fp="fp7")
    gl = FakeGameLock("builder-1")
    res = JB.run_look(
        root, {"mod": MOD, "kind": "live_game", "sha": sha, "game": "ArchBig"}, tempfile.mkdtemp(dir=_TMP), ["B1"],
        "roles/live_look.md", {"B1": "works"},
        lambda **k: {"verdict_obj": _pass_of(k["packet"]), "usage": {"input_tokens": 100, "output_tokens": 10}},
        test_table=tt, bridge=br, game_lock=gl, scene_contract={"captures": ["c1"]}, deployed_build="build42",
    )
    return ok(res["commit"] == sha and res["game"] == "ArchBig" and res["loaded_build"] == "build42"
              and res["tick_start"] == 777 and res["tick_end"] == 777
              and res.get("criterion_hashes") == {"B1": RCON.criterion_hash("works")},
              "a-verdict-names-what-it-judged: records commit, game, loaded_build, tick_start and tick_end (%s)"
              % {k: res.get(k) for k in ("commit", "game", "loaded_build", "tick_start", "tick_end")})


def t_a_picture_look_counts_on_the_build_that_it_saw():
    v = {"sealed": True, "void": False, "kind": "live_game", "verdict": "PASS", "commit": "a" * 40,
         "scope": ["B1"], "passed": [{"clause": "B1", "evidence": ["evidence/c1.png"]}], "loaded_build": "buildA",
         "mod_list_hash": "ml1"}
    same = JB.picture_look_valid(v, "buildA", "ml1")
    diff_build = JB.picture_look_valid(v, "buildB", "ml1")       # shared GUI style def changed deployed build
    diff_list = JB.picture_look_valid(v, "buildA", "ml2")        # another mod on the list changed
    card_on_a = JB.card_looks_complete(["B1"], [v], v["commit"], current_build="buildA", kind="live_game",
                                       mod_list_hash="ml1")
    card_on_b = JB.card_looks_complete(["B1"], [v], "b" * 40, touched=lambda i, x: False,
                                       current_build="buildB", kind="live_game", mod_list_hash="ml1")
    return ok(same is True and diff_build is True and diff_list is True
              and card_on_a == (True, []) and card_on_b == (True, []),
              "a-picture-look-counts-on-the-build-that-it-saw: build and mod-list stamps are provenance for an in-scope "
              "picture look until concrete evidence sets the pass aside (same=%s; diff_build=%s; diff_list=%s; A=%s; B=%s)"
              % (same, diff_build, diff_list, card_on_a, card_on_b))


def t_a_fix_that_a_look_has_read_gets_no_fresh_reader_ticket():
    root, sha, tt = _make_mod_repo()
    fixed_path = "src/RimMandrake/%s/Kernel.cs" % MOD
    JB.seal_verdict(root, MOD, {"look_id": "L-FIX-1", "mod": MOD, "kind": "code_fix", "commit": sha,
                                "verdict": "PASS", "scope": ["B1"], "files": [fixed_path], "paths": [fixed_path],
                                "void": False})
    owed = FR.owed_paths(sha, [fixed_path], holds_fn=lambda s, ps: 1,
                         look_fn=lambda s, ps: JB.has_sealed_look(s, ps, root=root, mod=MOD))
    # fast_add.parts accepts the sealed look in place of a fresh-reader ticket
    vdir = os.path.join(root, "design", "concepts", MOD, "version")
    os.makedirs(os.path.join(vdir, "in_game"), exist_ok=True)
    # Build minimal fast-add fixture where all 4 other parts pass and tickets() is empty
    fa_id = "RIMMANDRAKE_FAST_ADD_SEALED_LOOK_TEST"
    tt_fa = {"version": "0.3.0", "tests": {
        "T_OFF": {"id": "T_OFF", "kind": "offline", "fast_add": fa_id, "command": "true",
                  "runs_today": {"ran": True, "rc": 0, "result": "PASS", "command": "true", "build": "x"}},
        "T_LIVE": {"id": "T_LIVE", "kind": "live_minimal", "fast_add": fa_id},
    }}
    open(os.path.join(vdir, "test_table.json"), "w").write(json.dumps(tt_fa))
    open(os.path.join(vdir, "locked_bars.json"), "w").write(json.dumps({"ids": ["B_FA"]}))
    open(os.path.join(vdir, "in_game", "early_rows.jsonl"), "w").write(
        json.dumps({"test": "T_LIVE", "verdict": "PASS"}) + "\n")
    st_file = "design/concepts/%s/version/walk_station.md" % MOD
    open(os.path.join(root, st_file), "w").write(fa_id + "\n")
    rec = {"id": fa_id, "mod": MOD, "version": "0.3.0", "idea": "test",
           "parts": {"bar_id": "B_FA", "station": "1", "station_file": st_file, "fix_sha": sha}}
    miss_with_look, _ = FA.parts(root, rec, run=True, tickets=lambda: {},
                                 look_fn=lambda r, s, m: JB.has_sealed_look(s, root=r, mod=m))
    miss_without, _ = FA.parts(root, rec, run=True, tickets=lambda: {}, look_fn=lambda r, s, m: None)
    return ok(owed == [] and miss_with_look == []
              and any("MISSING fresh reader" in m for m in miss_without),
              "a-fix-that-a-look-has-read-gets-no-fresh-reader-ticket: fresh_reader owes nothing and fast_add "
              "counts sealed look (owed=%s; with=%s; without=%s)" % (owed, miss_with_look, miss_without))


def t_a_bad_seal_does_not_hide_an_earlier_pass():
    root, sha, _ = _make_mod_repo()
    path = "src/RimMandrake/%s/Kernel.cs" % MOD
    valid = JB.seal_verdict(root, MOD, {"look_id": "valid", "commit": sha, "verdict": "PASS", "files": [path]})
    malformed = JB.seal_verdict(root, MOD, {"look_id": "malformed", "commit": sha, "verdict": "PASS",
                                           "files": [{"path": path}]})
    verdicts = os.path.join(root, "design", "concepts", MOD, JB.SEALED_REL)
    with open(verdicts, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(dict(valid, look_id="altered")) + "\n")
    return ok(JB.has_sealed_look(sha, [path], root=root, mod=MOD) == valid
              and FR.sealed_look(root, sha, [path], mod=MOD) == valid
              and malformed != valid, "an altered or malformed covering row cannot hide a good earlier seal")


def t_live_wait_uses_only_actionable_orders():
    db = os.path.join(tempfile.mkdtemp(dir=_TMP), "control.sqlite")
    _CONTROL.init(db)
    with patch.dict(os.environ, {"RM_CONTROL_DB": db, "RM_DETACHED_UNIT": "rm-wait"}):
        _CONTROL.order_runs(["rm-wait"], "warn", "save before switching", p=db)
        warning_rc = RC.main(["wait", "--max-s", "0"])
        _CONTROL.order_runs(["rm-wait"], "write_now", "switching now", p=db)
        stop_rc = RC.main(["wait", "--max-s", "0"])
    return ok(warning_rc == 4 and stop_rc == 7,
              "CLI wait keeps waiting through a warning and returns the write-now order")


def t_a_withdrawn_scope_does_not_cut_a_live_run():
    db = os.path.join(tempfile.mkdtemp(dir=_TMP), "control.sqlite")
    _CONTROL.init(db)
    st = {"mods": {MOD: {}}}
    facts = live_facts()
    fx = MD.cards_fx(cfg(), st, facts, [], _TMP)
    cuts = []
    fx.update(ceiling=lambda _m: None, session=lambda _u: None, usage=lambda _u: [],
              acts=lambda _u: [], kill=lambda unit: cuts.append(unit))
    with patch.dict(os.environ, {"RM_CONTROL_DB": db}):
        _CONTROL.switch("all", True, "pause all fixture runs", p=db)
        RC.observe(cfg(), st, facts, [], {}, NOW, {}, fx)
        order = st["cards"]["orders"]["rm-b1"]
        _CONTROL.order_runs(["rm-other"], "at_easy_spot", "his hold", kind="stop", scope="hold:Other", p=db)
        withdrawn = _CONTROL.switch("all", False, "carry on", p=db)
        fx["acts"] = lambda _u: [NOW + 1, NOW + 2]
        RC.observe(cfg(), st, facts, [], {}, NOW + 60, {}, fx)
        other = RC.unit_stop_check("rm-other", db)()
    return ok(order["scope"] == "all" and len(withdrawn.get("withdrawn", [])) == 1 and not cuts
              and other == "at_easy_spot: his hold", "lifting the fixture's all scope lifts its stop only")


def t_the_stop_follows_the_switch_that_issued_it():
    root = tempfile.mkdtemp(dir=_TMP)
    db = os.path.join(root, "control.sqlite")
    hold_file = os.path.join(root, "holds.json")
    with open(hold_file, "w", encoding="utf-8") as fh:
        json.dump({"holds": []}, fh)
    _CONTROL.init(db)
    readings = []
    with patch.dict(os.environ, {"RM_CONTROL_DB": db, "RM_OWNER_HOLD_FILE": hold_file}):
        for layer in ("control", "owner"):
            for scope in ("mod:" + MOD, "all"):
                st, facts, cuts = {"mods": {MOD: {}}}, live_facts(), []
                fx = MD.cards_fx(cfg(), st, facts, [], _TMP)
                fx.update(ceiling=lambda _m: None, session=lambda _u: None, usage=lambda _u: [],
                          acts=lambda _u: [], kill=lambda unit: cuts.append(unit))
                _CONTROL.switch(scope, True, "pause", layer=layer, owner_said="fixture pause", p=db)
                RC.observe(cfg(), st, facts, [], MD.OH.load(), NOW, {}, fx)
                withdrawn = _CONTROL.switch(scope, False, "carry on", layer=layer, owner_said="fixture lift", p=db)
                fx["acts"] = lambda _u: [NOW + 1, NOW + 2]
                RC.observe(cfg(), st, facts, [], MD.OH.load(), NOW + 60, {}, fx)
                readings.append((layer, scope, len(withdrawn.get("withdrawn", [])), cuts))
    return ok(all(count == 1 and not cuts for _, _, count, cuts in readings),
              "each real switch lifts its own pending stop: %s" % readings)


def t_ticketless_judge_backstop_books_its_failed_launch():
    root, _, _ = _make_mod_repo()
    st = {"mods": {MOD: {}}}
    facts = {MOD: offline_facts(owed="build", refused_bars=["B1"], live_units=[])}
    with patch.object(MD, "launch_stage", return_value=(0, "STARTED rm-builder", "rm-builder")):
        rows, _ = MD.decide(cfg(), st, facts, NOW)
        MD.execute(root, cfg(), st, rows, [MOD], NOW, fx={"file": lambda *_: (True, "filed")})
    book = st["mods"][MOD].get("launches") or []
    facts = {MOD: offline_facts(stage="blind_challenge", owed="cycle", cycle=1, visit_first=1, live_units=[],
                               certificate={"ok": True})}
    rows, launches = MD.decide(cfg(), st, facts, NOW + 60)
    with patch.object(MD, "launch_card_look", return_value=(1, "fixture refused", None)) as launch:
        MD.execute(root, cfg(), st, rows, launches, NOW + 60)
    after, again = MD.decide(cfg(), st, facts, NOW + 120)
    return ok(book and book[-1]["version"] == "0.3.0" and launch.call_count == 1 and rows[0].get("need")
              and after[0]["decision"] == "stopped" and not again,
              "the finished builder's version starts a ticketless backstop with a bounded failure")


def t_ticketless_judge_waits_for_certificate_rerun():
    root, _, _ = _make_mod_repo()
    st = {"mods": {MOD: {"launches": [{"unit": "rm-builder", "stage": "offline_build",
                                     "version": "0.3.0", "cards": True}]}}}
    stale = {"bar": "B1", "test": "T_OFF", "clause": "ran_on_this_build", "status": "REFUSED",
             "observed": "the recorded run was on build-old",
             "would_pass": "runs_today.build == build-new",
             "smallest_fix": "maturation.py certificate TestMod --run"}
    facts = {MOD: blind_facts(live_units=[], certificate={"ok": False, "rows": [stale]})}
    rows, launches = MD.decide(cfg(), st, facts, NOW)
    row = rows[0]
    calls = []

    def rerun(mod, key):
        calls.append((mod, key))
        return 0, "STARTED rm-cert-rerun", "rm-cert-rerun"

    with patch.object(MD, "launch_card_look") as judge:
        done = MD.execute(root, cfg(), st, rows, launches, NOW, fx={"known": set, "cert_rerun": rerun})
    key = row.get("cert_rerun_key")
    return ok(key and "cap" not in row and calls == [(MOD, key)] and done == [row]
              and not judge.called and st["mods"][MOD]["cert_rerun"]["unit"] == "rm-cert-rerun",
              "a finished report-card build with stale certificate stamps runs the zero-token rerun before any judge")


def t_prepared_role_resolves_its_room_and_concrete_model():
    import role_launch as RL
    root = tempfile.mkdtemp(dir=_TMP)
    room = tempfile.mkdtemp(dir=_TMP)
    role, tp = os.path.join(room, "judge.md"), os.path.join(room, "transcript.jsonl")
    with open(tp, "w", encoding="utf-8") as fh:
        json.dump({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": "judge.md"}}]}}, fh)
    seen = []
    def read(argv, **_):
        seen.append(argv[argv.index("--model") + 1])
        return {"transcript": tp}
    with patch.dict(os.environ, {RL.MODEL_VARS["fable"]: "claude-fable-5-2"}):
        try:
            record = JB.prepare_session(MOD, "blind_round", room, [role], read, model="fable", repo_root=root)
            valid = JB.verify_fork_target(record, repo_root=root)[0]
        except JB.Refused:
            valid = False
    return ok(valid and seen == ["claude-fable-5-2"],
              "a relative Read is checked in the actual room on the configured model")


def t_a_fork_watchdog_measures_the_forks_session():
    import spend_watchdog as SW
    argv = JB.judge_launch_spec(_TMP, "blind_round", fork_session_id="prepared")["argv"]
    pinned, sid, resumed = SW.pin_session([*argv, "--session-id", "fork"])
    return ok(sid == "fork" and resumed and pinned.count("--session-id") == 1,
              "the watchdog measures the new fork transcript")


def t_a_readable_exit_does_not_wait_for_settle():
    results = {}
    for stage, number in (("offline_build", {}), ("blind_challenge", {"cycle": 1}), ("in_game", {"visit": 1})):
        facts = offline_facts(stage=stage, owed="ready to advance" if not number else "exit met", last_end=NOW - 1,
                              refused_bars=[], exit={"state": "met", "why": ["the recorded rows pass"]}, **number)
        state = {"mods": {MOD: {"watch": {"unit": "rm-ended", "refused": 1, "ids": ["B1"]}}}}
        rows, launches = MD.decide(cfg(), state, {MOD: facts}, NOW)
        results[stage] = (rows[0]["decision"], launches)
    facts = offline_facts(last_end=NOW - 1, exit={"state": "open", "why": ["B1 still needs its recorded row"]})
    state = {"mods": {MOD: {"watch": {"unit": "rm-ended", "refused": 2, "ids": ["B1", "B2"]}}}}
    rows, launches = MD.decide(cfg(), state, {MOD: facts}, NOW)
    pending = (rows[0]["decision"], launches)
    return ok(results == {"offline_build": ("ready", []), "blind_challenge": ("exit_met", []),
                          "in_game": ("exit_met", [])} and pending == ("settling", []),
              "readable exits bypass settling and an incomplete exit waits (%s; pending=%s)" % (results, pending))


def t_live_judge_launch_seals_its_look():
    root, _, table = _make_mod_repo()
    table["bars"] = [{"id": "B1", "proves_at": "4-5", "decides": ["B1"]}]
    sha = commit_file(root, "design/concepts/%s/version/test_table.json" % MOD, json.dumps(table))
    git(root, "update-ref", "refs/remotes/origin/main", sha)
    seen = []

    def model(argv, *, cwd, env, input, **_):
        seen.append((argv, cwd, json.loads(input.split("\n", 1)[1]) if input.startswith("Judge packet\n") else None))
        sid = argv[argv.index("--session-id") + 1]
        path = os.path.join(_TMP, sid + ".jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{}\n")
        reply = {"session_id": sid, "result": json.dumps(_pass_of(seen[-1][2])),
                 "usage": {"input_tokens": 100, "output_tokens": 10}}
        return subprocess.CompletedProcess(argv, 0, json.dumps(reply), "")

    import detached_helper as DH
    with patch.object(DH, "find_transcript", side_effect=lambda sid: os.path.join(_TMP, sid + ".jsonl")), \
         patch.object(DH, "carry_session", return_value="prepared transcript"), \
         patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": tempfile.mkdtemp(dir=_TMP)}):
        prep_rc = JB.main(["prepare", MOD, "blind_round", "--sha", sha], root=root, runner=model)
        look_rc = JB.main(["look", MOD, "blind_round", "--sha", sha], root=root, runner=model)
    verdict = JB.has_sealed_look(sha, root=root, mod=MOD)
    return ok(prep_rc == look_rc == 0 and len(seen) == 2 and "--fork-session" in seen[-1][0]
              and seen[-1][2]["mod"] == MOD and verdict and verdict.get("kind") == "blind_round",
              "production prepare and look fork once and seal a covering verdict")


def t_repaired_check_look_reads_the_two_published_runs():
    import detached_helper as DH
    import maturation as M

    root, _, table = _make_mod_repo()
    commit = commit_file(root, "design/concepts/%s/version/test_table.json" % MOD, json.dumps(table))
    path = "design/concepts/%s/%s" % (MOD, M.EARLY_FILE)
    row = {"test": "B1", "builder_repaired": True, "repair_commit": commit,
           "repair": {"red": {"rc": 1, "command": "read the plant"}, "green": {"rc": 0, "command": "read the build"}}}
    head = commit_file(root, path, json.dumps(row) + "\n")
    git(root, "update-ref", "refs/remotes/origin/main", head)
    packets = []

    def model(argv, *, input, **_):
        answer = "READY"
        if input.startswith("Judge packet\n"):
            packets.append(json.loads(input.split("\n", 1)[1]))
            answer = json.dumps(_pass_of(_packet_in(input)))
        sid = argv[argv.index("--session-id") + 1]
        with open(os.path.join(_TMP, sid + ".jsonl"), "w", encoding="utf-8") as fh:
            fh.write("{}\n")
        # a real `claude -p` result carries usage; a CALIBRATED row books it (this test read UNTESTED before)
        return subprocess.CompletedProcess(argv, 0, json.dumps({"session_id": sid, "result": answer, "usage": {
            "input_tokens": 100, "output_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0},
            "modelUsage": {"claude-opus-4-7": {}}}), "")

    with patch.object(DH, "find_transcript", side_effect=lambda sid: os.path.join(_TMP, sid + ".jsonl")), \
         patch.object(DH, "carry_session", return_value="prepared transcript"), \
         patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": tempfile.mkdtemp(dir=_TMP)}):
        rc = JB.main(["look", MOD, "repaired_check", "--sha", commit], root=root, runner=model)
    verdict = JB.read_sealed_verdicts(root, MOD)
    return ok(rc == 0 and len(packets) == 1 and packets[0]["evidence"]["repair_readings"] == {"B1": row["repair"]}
              and JB.repaired_check_row_counts(row, verdict)[0], "the repaired check look seals both recorded readings")


def t_program_live_look_takes_the_picture_in_the_held_game():
    import detached_helper as DH
    import game_lock as GL
    import game_names
    import scene_world

    second_game = game_names.show("b")
    root, _, table = _make_mod_repo()
    base = "design/concepts/%s/version/" % MOD
    table["bars"] = [{"id": "B1", "proves_at": "6", "decides": ["B1"]}]
    commit_file(root, base + "test_table.json", json.dumps(table))
    sha = commit_file(root, base + "judge_look_scenes.json", json.dumps({"scenes": {"fixture": {
        "bars": ["B1"], "captures": {"station": [1, 2, 3, 4]}, "state_reads": ["station"]}}}))
    git(root, "update-ref", "refs/remotes/origin/main", sha)
    calls, pictures, closed = [], [], []
    # One capture, for the judge's packet: the look's identity reads no game (look_input_identity.py).
    import io
    from PIL import Image
    pixels = io.BytesIO()
    Image.new("RGB", (3, 4), (12, 34, 56)).save(pixels, format="PNG")
    image_bytes = pixels.getvalue()

    class Bridge:
        def call(self, tool, args):
            calls.append(tool)
            if tool == "jawa/artboard_capture":
                with open(args["path"], "wb") as fh:
                    fh.write(image_bytes)
                return {"fileSizeBytes": len(image_bytes), "cameraRestored": True}
            if tool == "rimworld/get_game_info":
                return {"ticksGame": 42}
            if tool == "jawa/site_census":       # a quiet site: one map, nothing on it (judge_beside.site_reading)
                import site_watch as SW
                return {"success": True, "ticksGame": 42, "storyteller": False, "queued": 0,
                        "maps": SW.quiet_fixture()["maps"]}
            return {"success": True, "isCompleteList": True}

        def close(self):
            closed.append(True)

    def model(argv, *, cwd, input, **_):
        answer = "READY"
        if input.startswith("Judge packet\n"):
            cap, = json.loads(input.split("\n", 1)[1])["evidence"]["captures"]
            with open(os.path.join(cwd, cap["path"]), "rb") as fh:
                pictures.append((cap["build"], cap["tick"], fh.read()))
            answer = json.dumps(_pass_of(_packet_in(input)))
        sid = argv[argv.index("--session-id") + 1]
        with open(os.path.join(_TMP, sid + ".jsonl"), "w", encoding="utf-8") as fh:
            fh.write("{}\n")
        # a real `claude -p` result carries usage; a CALIBRATED row books it (this test read UNTESTED before)
        return subprocess.CompletedProcess(argv, 0, json.dumps({"session_id": sid, "result": answer, "usage": {
            "input_tokens": 100, "output_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0},
            "modelUsage": {"claude-opus-4-7": {}}}), "")

    with patch.object(DH, "find_transcript", side_effect=lambda sid: os.path.join(_TMP, sid + ".jsonl")), \
         patch.object(DH, "carry_session", return_value="prepared transcript"), \
         patch.object(GL, "query", return_value={"mine": True, "generation": 23}), \
         patch.object(JB.LiveEvidence, "identity", return_value=("fixture-build", "fixture-list")), \
         patch.object(scene_world, "bridge", return_value=Bridge()) as connector, \
         patch.object(scene_world.RealWorld, "picture_path", side_effect=lambda root, name: os.path.join(root, name + ".png")), \
         patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": tempfile.mkdtemp(dir=_TMP)}):
        rc = JB.main(["look", MOD, "live_game", "--sha", sha, "--game", second_game, "--scene", "fixture"],
                     root=root, runner=model)
    return ok(rc == 0 and connector.call_count == 1 and connector.call_args.args == ("b",) and closed == [True]
              and pictures == [("fixture-build", 42, image_bytes)]
              and calls.count("jawa/artboard_capture") == 1 and calls[0] == "rimworld/pause_game"
              and "jawa/site_census" in calls,
              "the program takes, stamps, fences and sends the named game's fresh capture, after its quiet reading")


def t_live_look_reads_every_thing_of_a_crowded_station():
    """A station that holds more things than the tool's default cap is read whole. The fake answers as
    jawa/list_things does: `limit` things at most (200 when the caller names none), and isCompleteList false when it
    cut the list. Seen live 2026-12-04: a burning grass bank held 774 things and the look stopped before any judge."""
    asked = []

    class Bridge:
        def __init__(self, held):
            self.held = held

        def call(self, tool, args):
            if tool != "jawa/list_things":
                return {"success": True}
            asked.append(dict(args))
            limit = max(1, int(args.get("limit", 200)))
            return {"success": True, "things": [{"id": "T%d" % i} for i in range(min(limit, self.held))],
                    "countMatched": self.held, "isCompleteList": self.held <= limit}

    contract = {"bars": ["B1"], "captures": {"station": [113, 1, 40, 30]}}
    read = {}
    for held in (3, 774):
        live = JB.LiveEvidence(_TMP, MOD, "b", contract, _TMP, Bridge(held), "fixture")
        try:
            read[held] = len(live.read_state("station")["things"])
        except JB.CouldNotLook as exc:
            read[held] = "could not look: %s" % exc

    class Cut(Bridge):      # a tool that still cuts the list is never read as the whole station
        def call(self, tool, args):
            answer = Bridge.call(self, tool, args)
            return dict(answer, isCompleteList=False) if tool == "jawa/list_things" else answer

    try:
        JB.LiveEvidence(_TMP, MOD, "b", contract, _TMP, Cut(774), "fixture").read_state("station")
        cut = "read"
    except JB.CouldNotLook:
        cut = "could not look"
    return ok(read == {3: 3, 774: 774} and cut == "could not look"
              and all(a.get("rect") == "113,1,40,30" and a.get("includePawns") is True for a in asked),
              "the live look reads every thing of a crowded station, and a cut list stops it: %s, cut list %s"
              % (read, cut))


def t_a_scene_contract_reads_things_and_earlier_states():
    """A live look's contract may name read-only thing reads (jawa/thing_read over one of its rects) and earlier states of
    the scene whose evidence `judge_beside.py capture` sealed before the look; the look attaches each earlier state,
    stamped with its own build and tick. GimmeSomeSlack sc_wall_lamp_looks, ArchSmall 2026-12-10 10:14 PST (look
    LOOK-GimmeSomeSlack-live_game-1-61b91b): the judge could decide none of wall_lamp_takes_looks, because the packet read
    only def, x, z and rot per lamp (no look) and one frozen look cannot show the master switch off. Red before: no
    check_scene_contract, no thing read, no earlier state."""
    rect = [10, 20, 8, 4]
    good = {"bars": ["B1"], "captures": {"wall": rect},
            "thing_reads": {"lamps": {"rect": "wall", "members": ["StyleDef", "Rotation", "Graphic"], "defName": ["WallLamp"]}},
            "state_reads": ["map", "wall", "lamps"],
            "states": {"master_off": {"captures": ["wall"], "state_reads": ["lamps"]}}}
    accepted = JB.check_scene_contract(json.loads(json.dumps(good))) == good
    bad_cases = {
        "a thing read over an unknown rect": dict(good, thing_reads={"lamps": {"rect": "nowhere", "members": ["StyleDef"]}}),
        "a member that is a path": dict(good, thing_reads={"lamps": {"rect": "wall", "members": ["Graphic.path"]}}),
        "a thing read named like a rect": dict(good, thing_reads={"wall": {"rect": "wall", "members": ["StyleDef"]}}),
        "a state of an unknown capture": dict(good, states={"master_off": {"captures": ["roof"]}}),
        "a state read nobody can take": dict(good, states={"master_off": {"captures": ["wall"], "state_reads": ["ghost"]}}),
        "a state with no capture": dict(good, states={"master_off": {"captures": []}}),
    }
    refused = {}
    for what, contract in bad_cases.items():
        try:
            JB.check_scene_contract(contract)
            refused[what] = False
        except JB.Refused:
            refused[what] = True

    asked = []

    class Bridge:
        def __init__(self, truncated=False):
            self.truncated = truncated

        def call(self, tool, args):
            asked.append((tool, dict(args)))
            if tool != "jawa/thing_read":
                return {"success": True}
            row = {"success": True, "rows": [{"id": "WallLamp1", "values": {"StyleDef": "WallLamp_Modern"}}], "matched": 1,
                   "operation": {"OperationId": "op_1"}}
            if self.truncated is not None:
                row["truncated"] = self.truncated
            return row

    read = JB.LiveEvidence(_TMP, MOD, "b", good, _TMP, Bridge(), "fixture").read_state("lamps")
    tool, args = asked[-1]
    read_ok = (tool == "jawa/thing_read" and args.get("members") == "StyleDef,Rotation,Graphic" and args.get("rect") == "10,20,8,4"
               and args.get("defName") == "WallLamp" and args.get("limit") == JB.EVERY_THING
               and read.get("rows") and "operation" not in read)
    cut = {}
    for label, flag in (("cut", True), ("unsaid", None)):
        try:
            JB.LiveEvidence(_TMP, MOD, "b", good, _TMP, Bridge(truncated=flag), "fixture").read_state("lamps")
            cut[label] = "read"
        except JB.CouldNotLook:
            cut[label] = "could not look"

    store = tempfile.mkdtemp(prefix="states_", dir=_TMP)
    look_folder = tempfile.mkdtemp(prefix="look_", dir=_TMP)
    process = {"pid": 7, "start": 1000.0}

    def shoot(self, name):
        path = os.path.join(self.folder, "%s-%s.png" % (name, "ab12"))
        with open(path, "wb") as fh:
            fh.write(b"PNG of " + name.encode())
        return {"path": path}

    def live(contract=good, folder=look_folder):
        return JB.LiveEvidence(_TMP, MOD, "b", json.loads(json.dumps(contract)), folder, Bridge(), "fixture", scene="sc_wall")

    with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": store}), \
            patch.object(JB.LiveEvidence, "identity", return_value=("fixture-build", "fixture-list")), \
            patch.object(JB.LiveEvidence, "process", lambda self: dict(process)), \
            patch.object(JB.LiveEvidence, "read_tick", lambda self: 40), \
            patch.object(JB.LiveEvidence, "pause", lambda self: None), \
            patch.object(JB.LiveEvidence, "take_capture", shoot):
        rec = live().save_state("master_off")
        got = live().earlier_state("master_off")
        round_trip = (rec.get("tick") == 40 and rec.get("build") == "fixture-build" and got and got["build"] == "fixture-build"
                      and got["tick"] == 40 and [c["name"] for c in got["captures"]] == ["wall"]
                      and all(os.path.dirname(c["path"]) == look_folder and open(c["path"], "rb").read() == b"PNG of wall"
                              for c in got["captures"])
                      and [r["name"] for r in got["state_reads"]] == ["lamps"])
        unknown_state = False
        try:
            live().save_state("master_on")
        except JB.Refused:
            unknown_state = True
        stale = {}
        process["start"] = 2000.0                    # the game was started again since the capture
        try:
            live().earlier_state("master_off")
            stale["another game process"] = "read"
        except JB.CouldNotLook:
            stale["another game process"] = "could not look"
        process["start"] = 1000.0
        moved = dict(good, states={"master_off": {"captures": ["wall"]}})     # the contract's state changed since
        try:
            live(moved).earlier_state("master_off")
            stale["another contract part"] = "read"
        except JB.CouldNotLook:
            stale["another contract part"] = "could not look"
        kept = JB.state_dir(MOD, "b", "sc_wall", "master_off")
        shot = [f for f in os.listdir(kept) if f.endswith(".png")][0]
        with open(os.path.join(kept, shot), "wb") as fh:
            fh.write(b"another picture")
        try:
            live().earlier_state("master_off")
            stale["a changed capture"] = "read"
        except JB.CouldNotLook:
            stale["a changed capture"] = "could not look"
        missing = live().earlier_state("no_such_state")

    class Earlier(FakeBridge):
        def __init__(self, state, **kw):
            FakeBridge.__init__(self, **kw)
            self.state = state

        def earlier_state(self, name):
            return self.state

    then = {"build": "buildB", "tick": 450, "captures": [{"name": "wall", "path": "/captures/off.png"}],
            "state_reads": [{"name": "lamps", "data": {"rows": []}}]}
    states_contract = {"captures": ["wall"], "state_reads": ["lamps"], "states": {"master_off": {"captures": ["wall"]}}}
    ev = JB.gather_live_evidence(states_contract, Earlier(then, build="buildB", tick=500), "buildB")
    attached = ([(c["name"], c.get("state"), c["tick"]) for c in ev["captures"]]
                == [("wall", None, 500), ("master_off.wall", "master_off", 450)]
                and [(r["name"], r.get("state"), r["tick"]) for r in ev["state_reads"]]
                == [("lamps", None, 500), ("master_off.lamps", "master_off", 450)])
    outcomes = {}
    for label, state, exc in (("absent", None, JB.CouldNotLook), ("another build", dict(then, build="buildA"), JB.Refused),
                              ("after the look's start", dict(then, tick=501), JB.CouldNotLook)):
        try:
            JB.gather_live_evidence(states_contract, Earlier(state, build="buildB", tick=500), "buildB")
            outcomes[label] = "taken"
        except exc:
            outcomes[label] = exc.__name__
    return ok(accepted and all(refused.values()) and read_ok and cut == {"cut": "could not look", "unsaid": "could not look"}
              and round_trip and unknown_state and set(stale.values()) == {"could not look"} and missing is None
              and attached and outcomes == {"absent": "CouldNotLook", "another build": "Refused",
                                            "after the look's start": "CouldNotLook"},
              "a scene contract reads things and earlier states: accepted %s, refused %s, thing read %s, cut %s, round trip %s, "
              "unknown state refused %s, stale %s, missing %s, attached %s, outcomes %s"
              % (accepted, refused, read_ok, cut, round_trip, unknown_state, stale, missing, attached, outcomes))


def t_a_scene_contract_reads_a_map_component_whole():
    """A live look's contract may name read-only map component reads (jawa/map_comp_read of named fields, whole collections,
    nested to a declared depth); a reply that the tool cut, or one that cannot say whether it cut, or that misses a named
    member, stops the look as COULD NOT LOOK. GimmeSomeSlack sc_fallen_wire_curve_look, 2026-12-12 (look
    LOOK-GimmeSomeSlack-live_game-1-57d6d5): the judge could not decide fallen_wire_curves_onto_ground, because the packet held
    no shock cells and no drawn wire points (RM_MapComponent_Aerial.shockCells, 38 entries, and its fallen lays). Red before: no
    comp read in a contract."""
    rect = [10, 20, 8, 4]
    good = {"bars": ["B1"], "captures": {"wires": rect},
            "comp_reads": {"shock": {"comp": "RM_MapComponent_Aerial", "members": ["shockCells", "liveTips"]},
                           "lays": {"comp": "RM_MapComponent_Aerial", "members": ["lays"], "depth": 4}},
            "state_reads": ["map", "wires", "shock", "lays"],
            "states": {"before": {"captures": ["wires"], "state_reads": ["shock"]}}}
    try:
        accepted = JB.check_scene_contract(json.loads(json.dumps(good))) == good
    except JB.Refused as exc:
        accepted = "refused: %s" % exc
    bad_cases = {
        "a comp read with no members": dict(good, comp_reads={"shock": {"comp": "Aerial", "members": []}}),
        "a member that is a path": dict(good, comp_reads={"shock": {"comp": "Aerial", "members": ["lays.Pts"]}}),
        "a component that is a pattern": dict(good, comp_reads={"shock": {"comp": "Aer.*", "members": ["lays"]}}),
        "a depth past four": dict(good, comp_reads={"shock": {"comp": "Aerial", "members": ["lays"], "depth": 5}}),
        "a depth below one": dict(good, comp_reads={"shock": {"comp": "Aerial", "members": ["lays"], "depth": 0}}),
        "a comp read named like a rect": dict(good, comp_reads={"wires": {"comp": "Aerial", "members": ["lays"]}}),
        "a comp read named map": dict(good, comp_reads={"map": {"comp": "Aerial", "members": ["lays"]}}),
        "a comp read named like a thing read": dict(good, thing_reads={"shock": {"rect": "wires", "members": ["Position"]}}),
        "a state read nobody can take": dict(good, state_reads=["map", "ghost"]),
    }
    refused = {}
    for what, contract in bad_cases.items():
        try:
            JB.check_scene_contract(json.loads(json.dumps(contract)))
            refused[what] = False
        except JB.Refused:
            refused[what] = True

    asked = []

    class Bridge:
        def __init__(self, cut=(), missing=()):
            self.cut, self.missing = cut, missing

        def call(self, tool, args):
            asked.append((tool, dict(args)))
            if tool != "jawa/map_comp_read":
                return {"success": True}
            row = {"success": True, "compType": "RimMandrake.RM_MapComponent_Aerial", "values": {"lays": "[...]"},
                   "missing": list(self.missing), "operation": {"OperationId": "op_1"}}
            if self.cut is not None:
                row["cut"] = list(self.cut)
            return row

    read = JB.LiveEvidence(_TMP, MOD, "b", good, _TMP, Bridge(), "fixture").read_state("lays")
    tool, args = asked[-1]
    read_ok = (tool == "jawa/map_comp_read" and args.get("comp") == "RM_MapComponent_Aerial" and args.get("members") == "lays"
               and args.get("depth") == 4 and args.get("limit") == JB.EVERY_THING and read.get("values") and "operation" not in read)
    JB.LiveEvidence(_TMP, MOD, "b", good, _TMP, Bridge(), "fixture").read_state("shock")
    shallow_ok = asked[-1][1].get("depth") == 1 and asked[-1][1].get("members") == "shockCells,liveTips"
    stops = {}
    for label, bridge in (("cut", Bridge(cut=["lays"])), ("unsaid", Bridge(cut=None)), ("missing", Bridge(missing=["lays"]))):
        try:
            JB.LiveEvidence(_TMP, MOD, "b", good, _TMP, bridge, "fixture").read_state("lays")
            stops[label] = "read"
        except JB.CouldNotLook:
            stops[label] = "could not look"
    return ok(accepted is True and all(refused.values()) and read_ok and shallow_ok
              and stops == {"cut": "could not look", "unsaid": "could not look", "missing": "could not look"},
              "a scene contract reads a map component whole: accepted %s, malformed refused %s, read asked %s (shallow %s), "
              "stops %s" % (accepted, refused, asked[-1] if asked else None, shallow_ok, stops))


def t_a_screen_scene_is_pictured_by_the_games_screen_capture():
    """A scene whose contract says `capture_with: screen` is pictured by the game's own screen capture
    (rimworld/screenshot_cell_rect), copied into the judge's room; any other scene keeps the off-screen artboard. Seen live
    2026-12-06 on ArchBig (RIMMANDRAKE_REPAIR_ARTBOARD_CAPTURE_DRAWS_ONE_GRAFFITI_ROW): jawa/artboard_capture drew one of
    five Graffiti wall rows of the gallery, the screen capture of the same rect at the same tick drew all, and the judge
    refused reads_at_play_zoom on 47 marks it could not see. A screen capture that writes no file stops the look as
    COULD NOT LOOK. Red before: the screen scene was asked of jawa/artboard_capture."""
    folder = tempfile.mkdtemp(dir=_TMP)
    shots = tempfile.mkdtemp(dir=_TMP)
    asked = []

    class Bridge:
        def __init__(self, writes=True):
            self.writes = writes

        def call(self, tool, args):
            asked.append((tool, dict(args)))
            if tool == "rimworld/screenshot_cell_rect":
                p = os.path.join(shots, "shot_%d__cell_rect.png" % len(asked))
                if self.writes:
                    with open(p, "wb") as f:
                        f.write(b"\x89PNG every row")
                return {"success": True, "path": p}
            if tool == "jawa/artboard_capture":
                with open(os.path.join(folder, os.path.basename(str(args.get("path")).replace("\\", "/"))), "wb") as f:
                    f.write(b"\x89PNG artboard")
                return {"success": True, "fileSizeBytes": 15, "cameraRestored": True}
            return {"success": True}

    import scene_world

    def board(run_dir, name):
        return os.path.join(run_dir, name + ".png")

    screen = {"bars": ["B1"], "captures": {"wall": [111, 12, 28, 11]}, "capture_with": "screen"}
    plain = {"bars": ["B1"], "captures": {"wall": [111, 12, 28, 11]}}
    with patch.object(scene_world.RealWorld, "picture_path", side_effect=lambda self, d, n: board(d, n), autospec=True):
        got = JB.LiveEvidence(_TMP, MOD, "b", screen, folder, Bridge(), "fixture").take_capture("wall")
        screen_asked = list(asked)
        del asked[:]
        art = JB.LiveEvidence(_TMP, MOD, "b", plain, folder, Bridge(), "fixture").take_capture("wall")
        plain_asked = [t for t, _ in asked]
        try:
            JB.LiveEvidence(_TMP, MOD, "b", screen, folder, Bridge(writes=False), "fixture").take_capture("wall")
            blank = "taken"
        except JB.CouldNotLook:
            blank = "could not look"
    body = open(got["path"], "rb").read() if os.path.isfile(got.get("path", "")) else None
    tools = [t for t, _ in screen_asked]
    first = screen_asked[0][1] if screen_asked else {}
    return ok(tools == ["rimworld/screenshot_cell_rect"] and body == b"\x89PNG every row"
              and os.path.dirname(got["path"]) == folder
              and (first.get("x"), first.get("z"), first.get("width"), first.get("height"), first.get("paddingCells")) == (111, 12, 28, 11, 0)
              and plain_asked == ["jawa/artboard_capture"] and blank == "could not look"
              and JB.game_path_here("C:\\Users\\M\\Screenshots\\a.png") == "/mnt/c/Users/M/Screenshots/a.png"
              and JB.game_path_here("/tmp/a.png") == "/tmp/a.png",
              "a screen scene is pictured by the game's screen capture into the room, any other by the artboard, and a "
              "missing screen picture stops the look: asked %s, copied %s, plain %s, no file %s" % (tools, body, plain_asked, blank))


def t_a_screen_scene_with_ppc_is_shot_at_that_measured_zoom():
    """A screen scene whose contract names `ppc` is shot by the play-zoom path (modcheck/play_zoom.py): a probe at the
    current zoom learns px per cell, then each rect is shot with the rootSize that gives `ppc`, measured on the reply, and
    copied into the room. Seen live 2026-12-06 (ArchBig, sc_gallery on the walk save): the plain screen capture of a 28-cell
    rect came out at about 38 px per cell, and the judge refused reads_at_play_zoom, no_english and not_dirt because the
    bars are read at 64 px. A shot that misses the zoom twice stops the look as COULD NOT LOOK. Red before: the screen
    scene was shot once at the current zoom with no rootSize."""
    folder = tempfile.mkdtemp(dir=_TMP)
    shots = tempfile.mkdtemp(dir=_TMP)
    asked = []

    class Bridge:
        def __init__(self, k=64.0 * 24, honest=True):
            self.k, self.honest = k, honest

        def call(self, tool, args):
            asked.append((tool, dict(args)))
            if tool != "rimworld/screenshot_cell_rect":
                return {"success": True}
            root = float(args.get("rootSize") or 24)
            ppc = self.k / root if self.honest else 19.7
            w, h = args["width"], args["height"]
            p = os.path.join(shots, "%s__cell_rect.png" % args.get("fileName", "x"))
            with open(p, "wb") as f:
                f.write(("ppc %.1f" % ppc).encode())
            return {"success": True, "path": p, "appliedRootSize": root, "clipRect": {"width": w * ppc, "height": h * ppc},
                    "paddedRect": {"width": w, "height": h}}

    contract = {"bars": ["B1"], "captures": {"page": [10, 10, 6, 4]}, "capture_with": "screen", "ppc": 64}
    got = JB.LiveEvidence(_TMP, MOD, "b", contract, folder, Bridge(), "fixture").take_capture("page")
    roots = [a.get("rootSize") for t, a in asked if t == "rimworld/screenshot_cell_rect"]
    body = open(got["path"], "rb").read() if os.path.isfile(got.get("path", "")) else b""
    del asked[:]
    try:
        JB.LiveEvidence(_TMP, MOD, "b", contract, folder, Bridge(honest=False), "fixture").take_capture("page")
        off = "taken"
    except JB.CouldNotLook:
        off = "could not look"
    return ok(roots[:1] == [None] and roots[1:] == [24.0] and body == b"ppc 64.0" and os.path.dirname(got["path"]) == folder
              and off == "could not look",
              "a screen scene with ppc is probed, then shot at the rootSize that gives ppc, and a zoom it cannot reach stops "
              "the look: rootSizes %s, copied %r, wrong zoom %s" % (roots, body, off))


def t_live_look_fingerprint_ignores_the_call_envelope():
    """The bridge stamps every reply with its own operation id and duration. A paused game read twice has one
    fingerprint; a thing that changed gives another. Seen live 2026-12-04: two looks on a paused game were voided as
    'live state moved during look (tick 2600->2600)', and only the operation id and DurationMs differed."""
    serial = []

    class Bridge:
        def __init__(self):
            self.things = [{"id": "Fire1", "x": 5, "z": 5}]

        def call(self, tool, args):
            serial.append(tool)
            answer = {"success": True, "operation": {"OperationId": "op_%d" % len(serial), "DurationMs": len(serial) % 7}}
            if tool == "jawa/list_things":
                answer.update(things=list(self.things), isCompleteList=True)
            if tool == "jawa/map_info":
                answer.update(mapBiome="fixture", sizeX=10)
            return answer

    bridge = Bridge()
    contract = {"bars": ["B1"], "captures": {"station": [1, 1, 4, 4]}}
    with patch.object(JB.LiveEvidence, "identity", return_value=("fixture-build", "fixture-list")):
        live = JB.LiveEvidence(_TMP, MOD, "b", contract, _TMP, bridge, "fixture")
        first, second = live.scene_fingerprint(), live.scene_fingerprint()
        bridge.things = [{"id": "Fire1", "x": 5, "z": 6}]
        moved = live.scene_fingerprint()
        state = live.read_state("station")
    return ok(first == second and moved != first and "operation" not in state and state.get("things") == bridge.things,
              "the live look's fingerprint ignores the reply envelope and still sees a moved thing: same %s, moved %s"
              % (first == second, moved != first))


def t_the_deployed_payload_of_a_homed_mod_is_read_home_by_home():
    """A mod built inside other mods' folders (code_home.json) has no folder of its own in the game: deployed_commit reads
    each home's deployed folder, the whole payload of a whole home and, of a home with an `only` list, only the files that
    `only` names, beside the files of that folder that are not the mod's (item
    RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY). Red before: 'the commit has no deployed payload'."""
    root = temp_repo()
    a, b, homed = "src/RimMandrake/HomeA", "src/RimMandrake/HomeB", "HomedTwo"
    commit_file(root, a + "/Defs/A.xml", "a def")
    commit_file(root, a + "/Source/A.cs", "class A {}")                       # Source never ships
    commit_file(root, b + "/Defs/Mine.xml", "mine")
    commit_file(root, b + "/Defs/Theirs.xml", "theirs")
    commit_file(root, b + "/Patches/MinePatch.xml", "patch")
    homes = [{"folder": a, "only": None}, {"folder": b, "only": [b + "/Defs/Mine.xml", b + "/Patches"]}]
    commit = commit_file(root, "design/concepts/%s/code_home.json" % homed, json.dumps({"homes": homes}))
    dep = tempfile.mkdtemp(prefix="homed_deploy_", dir=_TMP)
    da, db = os.path.join(dep, "HomeA"), os.path.join(dep, "Biomes", "_Kits", "HomeB")
    shipped = {(da, "Defs/A.xml"): "a def", (db, "Defs/Mine.xml"): "mine", (db, "Patches/MinePatch.xml"): "patch",
               (db, "Defs/Theirs.xml"): "theirs, as another mod deployed it", (db, "Defs/Other.xml"): "not the mod's"}

    def put(folder, rel, text):
        p = os.path.join(folder, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
    for (folder, rel), text in shipped.items():
        put(folder, rel, text)
    found = [dict(homes[0], deployed=da, member=False), dict(homes[1], deployed=db, member=True)]
    start = time.time() + 600                                                 # the game started after every write

    def read(folders):
        try:
            return JB.deployed_commit(root, homed, commit, folders, start)
        except JB.Refused as e:
            return "refused: %s" % e
        except JB.CouldNotLook as e:
            return "unreadable: %s" % e
    good = read(found)
    put(db, "Defs/Mine.xml", "stale")
    stale = read(found)
    put(db, "Defs/Mine.xml", "mine")
    os.remove(os.path.join(db, "Patches", "MinePatch.xml"))
    missing = read(found)
    put(db, "Patches/MinePatch.xml", "patch")
    put(da, "Defs/Extra.xml", "left from an older build")
    extra = read(found)
    os.remove(os.path.join(da, "Defs", "Extra.xml"))
    blind = read([found[0], dict(found[1], deployed=None)])
    again = read(found)
    return ok(str(good).startswith("sha256:") and good == again and stale.startswith("refused")
              and missing.startswith("refused") and extra.startswith("refused") and blind.startswith("unreadable"),
              "the-deployed-payload-of-a-homed-mod-is-read-home-by-home: each home's deployed folder, a whole home whole "
              "and an only-home's named files only (good=%s; stale=%s; missing=%s; extra=%s; blind=%s)"
              % (good, stale, missing, extra, blind))


def t_live_look_refuses_stale_xml_and_accepts_the_loaded_commit():
    import build_match as BM
    import game_instance as GI
    import loaded_build as LB
    import time

    root = temp_repo()
    item = "src/RimMandrake/%s/Defs/Item.xml" % MOD
    commit_file(root, item, "old def")
    commit = commit_file(root, item, "new def")
    folder = tempfile.mkdtemp(dir=_TMP)
    os.makedirs(os.path.join(folder, "Defs"))
    deployed = os.path.join(folder, "Defs", "Item.xml")
    with open(deployed, "w", encoding="utf-8") as fh:
        fh.write("old def")

    class Bridge:
        def call(self, tool, args):
            return {"success": True, "loaded": {"pid": 21}}

    calls = []
    def read(start):
        with patch.object(GI, "game_dir", return_value=_TMP), patch.object(GI, "data_dir", return_value=_TMP), \
             patch.object(GI, "procs", return_value=[{"pid": 21, "start": start}]), \
             patch.object(BM, "_mod_folder", return_value=("fixture.mod", folder)), \
             patch.object(LB, "loaded", return_value={"verdict": LB.NO_ASM, "fingerprint": "fixture", "why": []}):
            live = JB.LiveEvidence(root, MOD, "b", {}, folder, Bridge(), commit)
            try:
                calls.append(bool(live.identity()[0]))
            except JB.Refused:
                calls.append("refused")
            except JB.CouldNotLook:
                calls.append("unreadable")

    read(time.time() + 1)
    start = time.time() - 1
    with open(deployed, "w", encoding="utf-8") as fh:
        fh.write("new def")
    read(start)
    read(time.time() + 1)
    return ok(calls == ["refused", "refused", True],
              "a live XML-only look requires committed deployed bytes from before the named process: %s" % calls)


def t_live_builder_reloads_under_one_unit():
    import detached_helper as DH
    import game_lock as GL
    import maturation as M

    root = temp_repo()
    base = "design/concepts/%s/version/" % MOD
    commit_file(root, "src/RimMandrake/%s/Kernel.cs" % MOD, "class Kernel { int Ok() => 1; }")
    # a loadable build, so the Stage 3 exit's game_side_build clause passes (RIMMANDRAKE_FIX_STAGE_THREE_EXIT_PASSES_WITH_NO_RUNTIME)
    commit_file(root, "src/RimMandrake/%s/About/About.xml" % MOD, "<ModMetaData/>\n")
    commit_file(root, "src/RimMandrake/%s/Defs/Fixture.xml" % MOD, "<Defs/>\n")
    commit_file(root, base + "VERSION.json", json.dumps({"version": "0.3.0"}))
    commit_file(root, base + "stage_record.json", json.dumps({"version": "0.3.0", "stage": "offline_build",
                                                              "cycles": {"total": 0, "visit": 0}, "moves": []}))
    table = {"version": "0.3.0", "bars": [{"id": "B1", "proves_at": "4-5", "decides": ["T1"],
                                          "every_decider_runnable_today": False}],
             "tests": {"T1": {"id": "T1", "kind": "offline", "command": "true"},
                       "T_GAME": {"id": "T_GAME", "kind": "live_minimal", "stage": "6", "tier": "fixture",
                                  "reads": ["src/RimMandrake/%s/Kernel.cs" % MOD]}}}
    sha = commit_file(root, base + "test_table.json", json.dumps(table))
    git(root, "update-ref", "refs/remotes/origin/main", sha)
    st = {"mods": {MOD: {}}}
    starts, models, published, readings, segments, done = [], [], [], [], [], []
    in_game = []

    def model(argv, *, cwd, env, input, **_):
        models.append(input)
        answer = "READY"
        if input.startswith("Run the independent lane-1"):
            answer = json.dumps({"lane1_rows": [{"id": "lane1", "bars": ["B1"], "verdict": "PASS",
                                                 "kind": "check", "cases": 1, "detail": "fixture response"}]})
        elif input.startswith("Judge packet\n"):
            answer = json.dumps(_pass_of(_packet_in(input), blind_receipt={
                "reruns": [{"test": "T1", "command": "true", "rc": 0, "result": "PASS"}],
                "faults": [], "tests_edited": [], "planted_results": [{"id": "fixture-plant", "caught": True,
                                                                        "tree_clean_after": True}]}))
        sid = argv[argv.index("--session-id") + 1]
        with open(os.path.join(_TMP, sid + ".jsonl"), "w", encoding="utf-8") as fh:
            fh.write("{}\n")
        return subprocess.CompletedProcess(argv, 0, json.dumps({"session_id": sid, "result": answer,
            "modelUsage": {"claude-opus-4-7": {}}, "usage": {"input_tokens": 100, "output_tokens": 10,
            "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}}), "")

    def start(argv, **_):
        starts.append(argv)
        script = next(i for i, word in enumerate(argv) if word.endswith("/judge_beside.py"))
        readings.append(JB.main(argv[script + 1:], root=root, runner=model, take=lambda _: (root, "fixture"),
                                publish=land_look))
        return subprocess.CompletedProcess(argv, 0, "", "")

    def old_launch(*_args, **_kwargs):
        raise AssertionError("the stage path filed a cold judge ticket")

    unit = "rm-builder"
    pending = []
    launch_mod = M.launch_mod

    def detach(argv, **_):
        pending.append(argv)
        return subprocess.CompletedProcess(argv, 0, "DETACHED %s\n" % unit, "")

    def launch_builder(*args, **kw):
        return launch_mod(*args, **kw, runner=detach, twins=lambda *_: ([], "fixture"))

    with patch.object(M, "brief_dir", return_value=root), patch.object(M, "launch_mod", side_effect=launch_builder):
        rows, launches = MD.decide(cfg(), st, {MOD: offline_facts(refused_bars=["B1"])}, NOW)
        first = MD.execute(root, cfg(), st, rows, launches, NOW,
                           fx={"known": lambda: set(), "file": lambda *_: (True, "filed fixture")})
    if not first or len(pending) != 1:
        return ok(False, "the offline builder did not launch: %s" % rows)
    request = pending[0]
    brief = request[request.index("--brief-file") + 1]
    unit_env = dict(request[n + 1].split("=", 1) for n, value in enumerate(request) if value == "--env")
    rec = {"unit": unit, "clone": root, "seat": "BENCH", "item": request[request.index("--item") + 1],
           "state": root, "brief_file": brief, "out": brief + ".out", "err": brief + ".err",
           "budget_usd": float(request[request.index("--budget-usd") + 1]),
           "model": "opus", "env": unit_env}

    def land_stage(subject, paths):
        git(root, "add", *paths)
        git(root, "commit", "-q", "-m", subject)
        git(root, "update-ref", "refs/remotes/origin/main", git(root, "rev-parse", "HEAD"))
        return "PUBLISHED fixture"

    def land_look(_clone, paths):
        published.extend(paths)
        return land_stage("seal the fixture look", paths)

    def builder(argv, *, cwd, env, input, **_):
        nonlocal sha
        segments.append((cwd, env["RM_DRIVER_PID"], env.get(GL.GEN_ENV), input))
        if len(segments) == 1:
            table["bars"][0]["every_decider_runnable_today"] = True
            commit_file(root, base + "test_table.json", json.dumps(table))
            AUT.card_and_land(root, MOD, "offline_build", "blind_challenge", "fixture offline decider is green", NOW,
                              land=land_stage, stage="offline_build")
            sha = git(root, "rev-parse", "HEAD")
            f = {MOD: offline_facts(stage="blind_challenge", owed="cycle", cycle=1, visit_first=1,
                                   live_units=[unit], certificate={"ok": True})}
            blind_cfg = cfg(blind_cap_tokens=1_000_000.0)
            rows, launches = MD.decide(blind_cfg, st, f, NOW)
            done.extend(MD.execute(root, blind_cfg, st, rows, launches, NOW, fx={"known": lambda: set(), "file": old_launch,
                                                                            "judge_unit_runner": start}))
            with open(env["RM_CARDS_STATE"] + ".json", "w", encoding="utf-8") as fh:
                json.dump({"game": "ArchSmall", "deployed_build": "fixture-build", "scene_save": "fixture-save"}, fh)
            early = os.path.join(M.mod_dir(root, MOD), M.EARLY_FILE)
            os.makedirs(os.path.dirname(early), exist_ok=True)
            with open(early, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"test": "T1", "build": "fixture-build", "verdict": "PASS"}) + "\n")
            reply = "state saved, restart me"
        else:
            exit_read = M.read_exit(root, MOD, 1)
            if exit_read["state"] == "met":
                AUT.card_and_land(root, MOD, "blind_challenge", "in_game", exit_read["why"][0], NOW + 60,
                                  land=land_stage, stage="blind_challenge")
            M.record_early_row(root, MOD, rec["item"], {
                "test": "T_GAME", "verdict": "PASS", "outcome": "SUCCESS", "site_checked": True,
                "site": {"fixture": True}, "mod_sha": sha, "game": "ArchSmall", "command": "fixture scene",
                "evidence": "fixture", "mod_hash": "fixture-build", "game_build": "fixture game",
                "held": [], "active_mods": ["fixture.mod"], "tier": "fixture", "run_started": 1.0})
            reading = M.read_ingame_exit(root, MOD, 1)
            in_game.append(reading)
            if reading["state"] == "met":
                AUT.card_and_land(root, MOD, "in_game", "pre_human", reading["why"][0], NOW + 61,
                                  land=land_stage, stage="in_game")
            reply = "build cards complete"
        sid = argv[argv.index("--session-id") + 1]
        return subprocess.CompletedProcess(argv, 0, json.dumps({"result": reply, "session_id": sid,
            "modelUsage": {"claude-opus-4-7": {}}, "usage": {"input_tokens": 100, "output_tokens": 10}}), "")

    launch = DH.launch_argv(rec, "", "fixture transport")
    if "segments" not in launch:
        return ok(False, "the builder's production unit starts no segment service")
    with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": tempfile.mkdtemp(dir=_TMP)}), \
         patch.object(DH, "find_transcript", side_effect=lambda sid: os.path.join(_TMP, sid + ".jsonl")), \
         patch.object(DH, "carry_session", return_value="prepared transcript"), \
         patch.object(DH, "read_item", return_value=None), \
         patch.object(M, "certificate", return_value={"ok": True, "rows": []}), \
         patch.object(GL, "query_all", return_value=[{"game": "b", "holder": {"pid": os.getpid()}, "generation": 23}]), \
         patch.object(GL, "aim_env", side_effect=lambda _, env: env), patch.object(GL, "release") as release:
        builder_rc = DH.run_card_unit(rec, launch[launch.index("segments") + 4:], runner=builder)
    seal = JB.has_sealed_look(sha, root=root, mod=MOD)
    exit_state = M.read_exit(root, MOD, 1)["state"]
    unrelated = commit_file(root, "unrelated.txt", "an unrelated change")
    stale = commit_file(root, "src/RimMandrake/%s/Kernel.cs" % MOD, "class Kernel { int Ok() => 0; }")
    still_current = JB.cycle_inputs_current(root, MOD, 1, unrelated)
    new_commit_needs_look = JB.cycle_inputs_current(root, MOD, 1, stale)
    return ok(len(starts) == 1 and sha in starts[0] and readings == [0] and len(models) == 3
              and len(done) == 1 and done[0].get("beside") == ["rm-builder"]
              and len(published) == 2 and seal and seal.get("cycle") == 1 and exit_state == "met"
              and still_current is True and new_commit_needs_look is False and builder_rc == 0
              and first[0]["version"] == "0.3.0" and unit_env.get("RM_REPORT_CARDS") == "1"
              and len(st["mods"][MOD]["launches"]) == 1 and M.load(root, MOD)["cycles"]["total"] == 1
              and len(segments) == 2 and segments[0][:2] == segments[1][:2] == (root, str(os.getpid()))
              and segments[1][2] == "23"
              and len({r["session"] for r in DH.card_segment_records(rec)}) == 2
              and "Standing rows" in segments[1][3] and release.call_count == 1
              and in_game and in_game[0]["state"] == "met" and M.load(root, MOD)["stage"] == "pre_human"
              and all(RC.completion_of(M.load(root, MOD), c) for c in ("offline_build", "blind_challenge", "in_game")),
              "one fixture builder completes its build cards with a reload and a sealed program look: %s"
              % ([reading["state"] for reading in in_game],))


def t_publish_reads_the_judges_room_and_file_hold():
    import publish as P

    root = temp_repo()
    room = tempfile.mkdtemp(dir=_TMP)
    store = tempfile.mkdtemp(dir=_TMP)
    path = "src/RimMandrake/TestMod/Kernel.cs"
    calls = []
    readings = []
    with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": store, "RM_JUDGE_ROOM": room}), \
         patch.object(P, "_publish", side_effect=lambda *a, **k: calls.append(a[1])):
        try:
            P.publish(root, [path], "fixture", cwd=room)
        except P.Refuse as exc:
            readings.append(str(exc))
        hold = JB.FileHold(os.path.join(store, "file_holds"))
        hold.hold("B1", "fixture-fixer", [path])
        try:
            try:
                P.publish(root, [path], "fixture", cwd=root)
            except P.Refuse as exc:
                readings.append(str(exc))
            P.publish(root, ["README.md"], "fixture", cwd=root)
        finally:
            hold.release("B1")
        P.publish(root, [path], "fixture", cwd=root)
    return ok(len(readings) == 2 and "judge room" in readings[0] and "fixture-fixer" in readings[1]
              and calls == [["README.md"], [path]], "publish refuses the room and a held path, and other files can land")


def t_live_stops_and_entry_holds():
    import detached_helper as DH
    import game_lock as GL

    exits = {}
    for mode in ("at_easy_spot", "write_now", "kill"):
        root = tempfile.mkdtemp(dir=_TMP)
        db = os.path.join(root, "control.sqlite")
        _CONTROL.init(db)
        _advance_fixture_mod(db)
        brief = os.path.join(root, "fixture.md")
        with open(brief, "w", encoding="utf-8") as fh:
            fh.write("Fixture build")
        unit = "rm-detached-fixture-" + mode.replace("_", "-")
        rec = {"unit": unit, "clone": root, "seat": "BENCH", "item": "RIMMANDRAKE_AUTOBUILD_TESTMOD_1_BARS_LEFT",
               "state": root, "at": NOW, "brief_file": brief, "out": brief + ".out", "err": brief + ".err",
               "budget_usd": 0, "model": "opus", "env": {"RM_REPORT_CARDS": "1", "RM_CONTROL_MOD": MOD}}
        wanted = {"family": "detached", "unit": unit, "mod": MOD, "stage": "offline_build"}
        live = _CONTROL.admit(wanted, p=db)["run"]
        _CONTROL.condition(live, p=db)
        calls, killed, waits = [], [], []

        def kill(units):
            killed.extend(units)
            return [{"unit": u, "dead": True, "survivors": [], "ms": 0, "said": "fixture process ended"} for u in units]

        def session(argv, **_):
            calls.append(argv)
            _CONTROL.stop(unit, mode, "fixture stop", p=db, then="end", killer=kill,
                          escalator=lambda *_: "no fixture timer", reaper=lambda *_: "fixture reaped")
            if killed:
                return subprocess.CompletedProcess(argv, -9, "")
            waits.append(RC.main(["wait", "--max-s", "0"]))
            return subprocess.CompletedProcess(argv, 0, json.dumps({"result": "state saved, restart me"}))

        with patch.dict(os.environ, {"RM_CONTROL_DB": db, "RM_DETACHED_UNIT": unit}), \
             patch.object(GL, "query_all", return_value=[]), patch.object(DH, "read_item", return_value=None):
            rc = DH.run_card_unit(rec, ["fixture-transport", "-p"], runner=session)
            if mode != "kill":
                _CONTROL.ended(live, result="success/exited/0", p=db)
                exits[mode] = (rc, len(calls), waits, _CONTROL.run_state(live, p=db)["state"])
                continue
            dead = dict(rec, status="finished", result="killed: fixture", returned=True)
            run = {"unit": unit, "item": rec["item"], "live": False}
            runs = MD.killed_runs([run], read=lambda _: dead)
            state = {"mods": {MOD: {}}}
            RC.read_kill_splits(state, {MOD: {"killed": runs}}, {"killed": lambda _, f, s: MD.system_killed(f, s),
                                "acts": lambda _: [NOW + 1], "usage": lambda _: [(NOW, 10), (NOW + 2, 20)]})
            exits[mode] = (rc, len(calls), killed, (state["mods"][MOD].get("kill_split") or {}).get(unit, {}).get("kept"))

    entries = {}
    for layer in ("control", "owner"):
        root = tempfile.mkdtemp(dir=_TMP)
        db = os.path.join(root, "control.sqlite")
        _CONTROL.init(db)
        with patch.dict(os.environ, {"RM_CONTROL_DB": db, "RM_MATURATION_DISPATCH_DIR": root}):
            _CONTROL.switch("mod:" + MOD, True, "fixture is held", layer=layer, said="fixture owner said hold", p=db)
            result = MD.tick(root, cfg(), False, now=NOW, fx={
                "autonomy": False, "facts": lambda: {MOD: offline_facts()}, "account": lambda: (True, "ok"),
                "releases": lambda: ([], 0), "pins": lambda: {}, "pause": lambda _: {}, "record": lambda _: None,
                "convergence": lambda *_: None})
            starts = []
            refused = _CONTROL.launch_unit(["--", "fixture-transport"],
                {"family": "detached", "unit": "rm-detached-fixture-held", "mod": MOD}, p=db,
                runner=lambda *a, **kw: starts.append(a))
            entries[layer] = (result["mods"][MOD]["decision"], result["launched"], refused.refused, starts)
    return ok(entries == {"control": ("owner_hold", [], True, []), "owner": ("owner_hold", [], True, [])}
              and exits == {"at_easy_spot": (0, 1, [7], "ended"), "write_now": (0, 1, [7], "ended"),
                        "kill": (-9, 1, ["rm-detached-fixture-kill"], 10)},
              "stop orders reach the unit, kill keeps finished spend, and entry holds start nothing: %s %s" % (exits, entries))


def t_legacy_stage_path_still_advances():
    root = temp_repo()
    state = {"mods": {MOD: {}}}
    facts = {MOD: blind_facts(live_units=[])}
    rows, launches = MD.decide(cfg(), state, facts, NOW)
    calls = []

    def launch(mod, cap, item, **kw):
        calls.append((mod, item))
        return 0, "fixture legacy judge", "rm-legacy-judge"

    result = MD.execute(root, cfg(), state, rows, launches, NOW, fx={"known": lambda: set(),
                        "file": lambda *_: (True, "fixture item"), "publish": lambda *_: (True, "fixture publish"),
                        "launch": launch})
    facts[MOD].update(owed="exit met", exit={"state": "met", "why": ["legacy cycle rows agree"]})
    next_rows, next_launches = MD.decide(cfg(), state, facts, NOW + 200)
    return ok(len(calls) == 1 and result and result[0]["unit"] == "rm-legacy-judge"
              and next_rows[0]["decision"] == "exit_met" and not next_launches,
              "a stage-path mod keeps its original launch and advance decision")


def t_a_look_that_read_outside_its_room_is_void():
    root, sha, tt = _make_mod_repo()
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    outside_file = os.path.join(_TMP, "builder_clone_file.cs")
    open(outside_file, "w").write("secret")
    calls = []

    def runner(packet, launch, attempt, retry_errors):
        calls.append(attempt)
        tp = os.path.join(_TMP, "look_out_%d.jsonl" % attempt)
        if attempt == 1:
            _write_transcript(tp, [_tool_entry("Read", {"file_path": outside_file}, "m_out")])
        else:
            in_room = os.path.join(room, "src/RimMandrake/%s/Kernel.cs" % MOD)
            _write_transcript(tp, [_tool_entry("Read", {"file_path": in_room}, "m_in")])
        return {"verdict_obj": _pass_of(packet), "transcript": tp,
                "usage": {"input_tokens": 100, "output_tokens": 10}}

    res = JB.run_look(
        root, {"mod": MOD, "kind": "code_fix", "sha": sha}, room, ["B1"],
        "roles/code_review.md", {"B1": "works"}, runner, test_table=tt,
    )
    # Also test when both attempts read outside -> stays VOID (neither PASS nor REFUSE)
    room2 = tempfile.mkdtemp(prefix="room2_", dir=_TMP)

    def always_outside(packet, launch, attempt, retry_errors):
        tp = os.path.join(_TMP, "look_out_both_%d.jsonl" % attempt)
        _write_transcript(tp, [_tool_entry("Read", {"file_path": outside_file}, "m_out")])
        return {"verdict_obj": _pass_of(packet), "transcript": tp,
                "usage": {"input_tokens": 100, "output_tokens": 10}}

    res2 = JB.run_look(
        root, {"mod": MOD, "kind": "code_fix", "sha": sha}, room2, ["B1"],
        "roles/code_review.md", {"B1": "works"}, always_outside, test_table=tt,
    )
    return ok(calls == [1, 2] and res["verdict"] == "PASS" and len(res["void_reasons"]) == 1
              and res2["void"] is True and res2["verdict"] == "VOID" and not res2["sealed"],
              "a-look-that-read-outside-its-room-is-void: outside read voids attempt and retakes; repeated stays "
              "VOID (%s; %s)" % (res["void_reasons"], res2["verdict"]))



def _lane_one_reply(root, entries_for_room):
    """Run the production read_lane_one with a fake claude whose transcript is `entries_for_room(room)`.
    -> ("rows", rows) or ("refused", message)."""
    sha = git(root, "rev-parse", "HEAD").strip()
    tt = {"version": "0.1.0", "tests": {}}
    store = tempfile.mkdtemp(prefix="lane_one_store_", dir=_TMP)
    transcripts = tempfile.mkdtemp(prefix="lane_one_tx_", dir=_TMP)

    def runner(argv, cwd=None, input=None, **_):
        sid = argv[argv.index("--session-id") + 1]
        _write_transcript(os.path.join(transcripts, sid + ".jsonl"), entries_for_room(cwd))
        answer = {"lane1_rows": [{"id": "probe", "bars": ["B1"], "kind": "kernel", "verdict": "PASS", "cases": 1,
                                  "detail": "fixture"}]}
        return subprocess.CompletedProcess(argv, 0, json.dumps({"session_id": sid, "result": json.dumps(answer)}),
                                           "")

    with patch.object(__import__("detached_helper"), "find_transcript",
                      side_effect=lambda sid: os.path.join(transcripts, sid + ".jsonl")):
        try:
            return "rows", JB.read_lane_one(root, MOD, sha, tt, ["B1"], {"B1": "works cleanly"}, "opus", runner,
                                            store)
        except JB.Refused as exc:
            return "refused", str(exc)


def _tool_result(tool_id, is_error=False):
    return {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tool_id, "is_error": is_error, "content": "ok"}]}}


def t_lane_one_may_reread_its_own_probe_files():
    # Replay of Ignition's blind cycle 1 (rm-card-look-ignition-1-89658dca9d63, 2026-12-02): lane 1 had no compiler,
    # installed one, wrote its probe sources under /tmp/lane1_probe with Write, and read one of them back. The wall
    # refused those 15 paths, all the judge's own.
    root, _, _ = _make_mod_repo()
    probe = tempfile.mkdtemp(prefix="lane1_probe_", dir=_TMP)

    def entries(room):
        kernel = os.path.join(room, "src/RimMandrake/%s/Kernel.cs" % MOD)
        out = [_tool_entry("Read", {"file_path": kernel}, "m0")]
        for n, name in enumerate(("Stubs.cs", "Program.cs", "Probes/Embers.cs")):
            out.append(_tool_entry("Write", {"file_path": os.path.join(probe, name), "content": "x"}, "w%d" % n))
            out.append(_tool_result("t_w%d" % n))
        out.append(_tool_entry("Read", {"file_path": os.path.join(probe, "Probes/Embers.cs")}, "r1"))
        out.append(_tool_entry("Edit", {"file_path": os.path.join(probe, "Stubs.cs"), "old_string": "x",
                                        "new_string": "y"}, "e1"))
        return out

    got, val = _lane_one_reply(root, entries)
    return ok(got == "rows" and val and val[0]["id"] == "probe",
              "lane-one-may-reread-its-own-probe-files: a Write of the judge's own probe outside the room, and a "
              "Read or Edit of the file that it wrote, do not stop lane 1 (%s: %s)" % (got, val))


def t_lane_one_may_read_its_own_saved_output():
    # Replay of Ignition's blind cycle 1 look rm-card-look-ignition-1-c3b1693fc049 (2026-12-03 15:12Z): lane 1 made
    # /tmp/lane1_tools with its own Bash, built a report there, and read it back; the harness saved two of its large
    # outputs under its own session's tool-results folder, and it read those. The wall refused all three, all its own.
    base = tempfile.mkdtemp(prefix="wall_", dir=_TMP)
    room = os.path.join(base, "room")
    os.makedirs(room)
    tx = os.path.join(base, "proj", "sess-1.jsonl")
    t0 = time.time() - 60
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))     # noqa: E731
    results = os.path.join(base, "proj", "sess-1", "tool-results")
    other_results = os.path.join(base, "proj", "sess-0", "tool-results")
    scratch = os.path.join(base, "lane1_tools", "report")
    for d in (results, other_results, scratch):
        os.makedirs(d)
    saved, foreign, report, leftover = (os.path.join(results, "b1.txt"), os.path.join(other_results, "b0.txt"),
                                        os.path.join(scratch, "rows.json"), os.path.join(scratch, "old.json"))
    for f in (saved, foreign, report, leftover):
        with open(f, "w") as fh:
            fh.write("x")
    for f in (leftover, foreign):       # an earlier look's leftover and session: written before this session
        os.utime(f, (t0 - 3600, t0 - 3600))

    def wall(paths, stamped=True, name="Read", key="file_path"):
        entries = []
        for n, p in enumerate(paths):
            e = _tool_entry(name, {key: p}, "m%d" % n)
            if stamped:
                e["timestamp"] = iso(t0 + n)
            entries.append(e)
        _write_transcript(tx, entries)
        return JB.check_look_transcript_in_room(tx, room)

    checks = [
        ("its own saved tool results pass", wall([saved]) == []),
        ("a file its own Bash wrote after the session began passes", wall([report]) == []),
        ("an earlier session's tool results are refused", wall([foreign]) == [foreign]),
        ("a leftover written before the session began is refused", wall([leftover]) == [leftover]),
        ("a directory outside the room is refused (a busy folder's time says nothing)",
         wall([scratch], name="Grep", key="path") == [scratch]),
        ("with no timestamps the session's start is unknown: a Bash-made file is refused",
         wall([report], stamped=False) == [report]),
    ]
    bad = [n for n, good in checks if not good]
    return ok(not bad, "lane-one-may-read-its-own-saved-output: the wall passes the judge's own harness-saved tool "
              "results and files written after its session began; an earlier session's files, older leftovers and "
              "outside folders are still refused (failed: %s)" % bad)


def t_a_wall_stop_names_the_refused_paths():
    root, _, _ = _make_mod_repo()
    probe = tempfile.mkdtemp(prefix="lane1_probe_", dir=_TMP)
    foreign = os.path.join(probe, "left_by_another.cs")
    open(foreign, "w").write("an earlier run's file")
    builder_clone = tempfile.mkdtemp(prefix="builder_clone_", dir=_TMP)
    open(os.path.join(builder_clone, "notes.md"), "w").write("why the builder thinks it is right")
    cases = {
        "concept folder": [_tool_entry("Read", {"file_path": os.path.join(root, "design/concepts/%s/version/bars.md"
                                                                           % MOD)}, "c1")],
        "builder clone": [_tool_entry("Grep", {"pattern": "why", "path": builder_clone}, "c2")],
        "ledger": [_tool_entry("Read", {"file_path": os.path.join(root, "design/concepts/%s/ledger/HOLDER.1.jsonl"
                                                                  % MOD)}, "c3")],
        "edit of a file it did not write": [_tool_entry("Edit", {"file_path": foreign, "old_string": "a",
                                                                 "new_string": "b"}, "c4")],
        "read before a successful write": [
            _tool_entry("Read", {"file_path": foreign}, "c7"),
            _tool_entry("Write", {"file_path": foreign, "content": "x"}, "c8"),
            _tool_result("t_c8"),
        ],
        "read after a failed write": [_tool_entry("Write", {"file_path": foreign, "content": "x"}, "c5"),
                                      _tool_result("t_c5", is_error=True),
                                      _tool_entry("Read", {"file_path": foreign}, "c6")],
    }
    results = {}
    for name, ents in cases.items():
        got, val = _lane_one_reply(root, lambda room, ents=ents: ents)
        named = [e["message"]["content"][0]["input"].get("file_path") or e["message"]["content"][0]["input"].get(
            "path") for e in ents if e["type"] == "assistant"][-1]
        results[name] = (got == "refused" and named in val and ".jsonl" in val, got, str(val)[:160])
    return ok(all(r[0] for r in results.values()),
              "a-wall-stop-names-the-refused-paths: a read of builder evidence outside the room still stops lane 1, "
              "and the stop names the refused path and the transcript (%s)" % {k: v for k, v in results.items()
                                                                               if not v[0]})

# ------------------------------------------------------------------ the judge loop (ticket 3)
def _loop_ref(li, target, fclass="wrong value", observed="returns wrong number on input", cver="sound"):
    return {"clause": li, "observed": observed, "criterion_verdict": cver,
            "key": {"line_item": li, "target_id": target, "fault_class": fclass}}


def t_a_pass_ends_the_loop():
    calls = []

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        calls.append(round_no)
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.L1"}

    out = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1"], tempfile.mkdtemp(dir=_TMP),
                            "roles/code_review.md", {"B1": "works"}, look_fn)
    return ok(calls == [1] and out["rounds"] == 1 and out["passed"] == ["B1"] and not out["stopped"],
              "a-pass-ends-the-loop: loop ends at first PASS (%s)" % out)


def t_a_refusal_needs_its_concrete_case():
    calls, fix_called = [], []

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        calls.append((round_no, retry_concrete))
        # No concrete input (target_id="") and vague observed ("looks meh") on both initial and retry
        return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L1",
                "refusals": [_loop_ref("B1", "", observed="meh")]}

    out = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1"], tempfile.mkdtemp(dir=_TMP),
                            "roles/code_review.md", {"B1": "works"}, look_fn,
                            mod_fixer_fn=lambda **k: fix_called.append(k))
    # Blind judge #1 P5: mixed round (B1 concrete, B2 vague) records B2 as polish and stops B2 so Round 2
    # only re-looks B1 (never B2 again)
    mix_calls = []
    clone = tempfile.mkdtemp(prefix="mix_clone_", dir=_TMP)

    def mix_look(packet, mode, commit, round_no, retry_concrete):
        mix_calls.append((round_no, retry_concrete, list(packet["scope"])))
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.M1",
                    "refusals": [_loop_ref("B1", "zero_input"), _loop_ref("B2", "", observed="meh")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.M2"}

    out_mix = JB.run_judge_loop(
        _TMP, MOD, "blind_round", "a" * 40, ["B1", "B2"], tempfile.mkdtemp(dir=_TMP),
        "roles/code_review.md", {"B1": "works", "B2": "clean"}, mix_look,
        mod_fixer_fn=lambda **k: {"commit": "b" * 40, "published_from": clone, "changed_files": ["K.cs"],
                                  "test_id": "T1", "red_on_judged": True, "green_on_fix": True},
        fixer_clone=clone,
    )
    mix_ok = (len(mix_calls) == 3 and mix_calls[2] == (2, False, ["B1"])
              and out_mix["passed"] == ["B1"] and "B2" in out_mix["stopped"]
              and any(p["line_item"] == "B2" for p in out_mix["polish"]))
    return ok(calls == [(1, False), (1, True)] and not fix_called and out["rounds"] == 1
              and len(out["polish"]) == 1 and out["polish"][0]["line_item"] == "B1" and mix_ok,
              "a-refusal-needs-its-concrete-case: vague refusal returned once, then recorded as polish with no fix "
              "and no second look (solo=%s; mix_calls=%s)" % (calls, mix_calls))


def t_the_judge_fixes_a_fault_of_the_mod_test_first():
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)
    fixer_seen = []

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.J1",
                    "judge_session": {"session_id": "judge-sess-1"},
                    "refusals": [_loop_ref("B1", "zero_input")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.J2"}

    def mod_fixer(refusal, launch, judge_session_id, commit):
        fixer_seen.append((judge_session_id, launch["argv"]))
        return {"commit": "b" * 40, "published_from": clone, "changed_files": ["Kernel.cs"],
                "test_id": "T_ZERO", "red_on_judged": True, "green_on_fix": True}

    out = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1"], room, "roles/code_review.md",
                            {"B1": "works"}, look_fn, mod_fixer_fn=mod_fixer, fixer_clone=clone)
    # Without a red-before / green-after test, verify_mod_fix refuses
    no_red_refused = False
    try:
        JB.verify_mod_fix({"commit": "b" * 40, "published_from": clone, "red_on_judged": False, "green_on_fix": True}, room)
    except JB.Refused:
        no_red_refused = True
    return ok(out["passed"] == ["B1"] and fixer_seen and fixer_seen[0][0] == "judge-sess-1"
              and "--resume" in fixer_seen[0][1] and "judge-sess-1" in fixer_seen[0][1] and no_red_refused,
              "the-judge-fixes-a-fault-of-the-mod-test-first: same judge session continued as fixer; fix requires "
              "red-before and green-after test (seen=%s; no_red_refused=%s)" % (fixer_seen[0][0], no_red_refused))


def t_a_refusing_judge_gets_one_fix_step_per_round():
    """Multiple refusals in one look are fixed in ONE step for the refusing judge (holding all refused bars' files),
    then handed to a fresh blind judge; the same refusing judge session is never resumed a second time."""
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)
    holds = JB.FileHold()
    calls = []

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.ONE1",
                    "judge_session": {"session_id": "judge-one-1"},
                    "refusals": [_loop_ref("B1", "c1"), _loop_ref("B2", "c2"), _loop_ref("B3", "c3")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.ONE2"}

    def mod_fixer(refusal, launch, judge_session_id, commit, refusals=None):
        calls.append((len(refusals or []), holds.held_by("a.cs")[0], holds.held_by("b.cs")[0], holds.held_by("c.cs")[0]))
        return {"commit": "b" * 40, "published_from": clone, "changed_files": ["a.cs", "b.cs", "c.cs"],
                "test_id": "t_all.py", "red_on_judged": True, "green_on_fix": True}

    out = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1", "B2", "B3"], room, "judge.md",
                            {"B1": "1", "B2": "2", "B3": "3"}, look_fn, mod_fixer_fn=mod_fixer,
                            file_holds=holds, line_item_files={"B1": ["a.cs"], "B2": ["b.cs"], "B3": ["c.cs"]},
                            fixer_clone=clone)
    return ok(calls == [(3, "B1", "B2", "B3")] and sorted(out["passed"]) == ["B1", "B2", "B3"]
              and all(holds.held_by(f) == (None, None) for f in ("a.cs", "b.cs", "c.cs")),
              "a-refusing-judge-gets-one-fix-step-per-round: calls=%s passed=%s" % (calls, out["passed"]))


def t_a_session_at_500k_context_gets_a_fresh_fixer():
    """At >= FIXER_CONTEXT_ESCAPE_TOKENS (500,000), fixer_launch_spec and run_judge_loop do not --resume the bloated
    judge session; they launch a fresh fixer session with its own session_id."""
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)
    under = JB.fixer_launch_spec("js-low", room, clone, context_tokens=499_999)
    over = JB.fixer_launch_spec("js-high", room, clone, context_tokens=500_000)
    seen = []

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.HI1",
                    "judge_session": {"session_id": "js-high", "context_tokens": 520_000},
                    "refusals": [_loop_ref("B1", "big_case")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.HI2"}

    def mod_fixer(refusal, launch, judge_session_id, commit, refusals=None):
        seen.append((launch["fresh"], "--resume" in launch["argv"], judge_session_id, launch.get("escaped_from")))
        return {"commit": "b" * 40, "published_from": clone, "changed_files": ["K.cs"],
                "test_id": "t_hi.py", "red_on_judged": True, "green_on_fix": True}

    out = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1"], room, "judge.md",
                            {"B1": "works"}, look_fn, mod_fixer_fn=mod_fixer, fixer_clone=clone)
    return ok(not under["fresh"] and "--resume" in under["argv"]
              and over["fresh"] and "--resume" not in over["argv"] and over["escaped_from"] == "js-high"
              and len(seen) == 1 and seen[0][0] is True and seen[0][1] is False and seen[0][2] != "js-high"
              and seen[0][3] == "js-high" and out["passed"] == ["B1"],
              "a-session-at-500k-context-gets-a-fresh-fixer: under=%s over=%s seen=%s"
              % (under["fresh"], over["fresh"], seen))


def t_the_judge_repairs_the_check_it_finds_wrong():
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    repaired = []

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.J1",
                    "judge_session": {"session_id": "judge-chk-1"},
                    "refusals": [_loop_ref("B1", "scene_1", cver="flawed")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.J2"}

    def repair_fn(refusal, judge_session):
        repaired.append(judge_session["session_id"])
        return {"commit": "c" * 40, "pass_at_threshold": True, "fail_at_threshold": True,
                "evidence_in_hand_determined": False}

    out = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1"], room, "roles/code_review.md",
                            {"B1": "works"}, look_fn, check_repair_fn=repair_fn)
    biased_refused = one_sided_refused = False
    try:
        JB.verify_check_repair({"pass_at_threshold": True, "fail_at_threshold": True, "evidence_in_hand_determined": True})
    except JB.Refused:
        biased_refused = True
    try:
        JB.verify_check_repair({"pass_at_threshold": True, "fail_at_threshold": False, "evidence_in_hand_determined": False})
    except JB.Refused:
        one_sided_refused = True
    return ok(out["passed"] == ["B1"] and repaired == ["judge-chk-1"] and biased_refused and one_sided_refused,
              "the-judge-repairs-the-check-it-finds-wrong: judge repairs wrong check fairly showing PASS & FAIL; "
              "biased or one-sided repair refused (repaired=%s; biased=%s; one_sided=%s)"
              % (repaired, biased_refused, one_sided_refused))


def t_a_fix_reported_by_exit_codes_counts():
    """A fixer that reports its red and green runs by exit code (red_rc non-zero on the judged commit, green_rc 0 on the
    fix) and not as booleans has shown the test both ways: the fix counts. Danger: LOOK-UtilityCreatures-live_game-1-
    70c4e4 (2026-12-10) published a test-first fix (43ca46b6, red rc 1, green rc 0) whose result named shas in
    red_on_judged/green_on_fix, and the loop refused it; a fix with no red run (red_rc 0) or a red fix (green_rc 1)
    still never counts, and neither does a sha in place of a boolean."""
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)
    base = {"commit": "b" * 40, "published_from": clone}

    def counts(extra):
        try:
            return JB.verify_mod_fix(dict(base, **extra), room) is True
        except JB.Refused:
            return False

    by_rc = counts({"red_on_judged": "a" * 40, "green_on_fix": "b" * 40, "red_rc": 1, "green_rc": 0})
    no_red = counts({"red_rc": 0, "green_rc": 0})
    still_red = counts({"red_rc": 1, "green_rc": 1})
    shas_only = counts({"red_on_judged": "a" * 40, "green_on_fix": "b" * 40})
    bool_says_no = counts({"red_on_judged": False, "green_on_fix": True, "red_rc": 1, "green_rc": 0})
    rc_as_bool = counts({"red_rc": True, "green_rc": False})
    return ok(by_rc and not no_red and not still_red and not shas_only and not bool_says_no and not rc_as_bool,
              "a-fix-reported-by-exit-codes-counts: rc pair counts (%s); red_rc 0 (%s), green_rc 1 (%s), shas only (%s), "
              "a boolean that says no (%s), booleans as rcs (%s) never count"
              % (by_rc, no_red, still_red, shas_only, bool_says_no, rc_as_bool))


def t_the_fixer_publishes_from_a_clone_not_from_the_room():
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)
    spec = JB.fixer_launch_spec("js-1", room, clone)
    room_refused = False
    try:
        JB.verify_mod_fix({"commit": "b" * 40, "published_from": room, "red_on_judged": True, "green_on_fix": True}, room)
    except JB.Refused:
        room_refused = True
    clone_ok = JB.verify_mod_fix({"commit": "b" * 40, "published_from": clone, "red_on_judged": True, "green_on_fix": True}, room)
    return ok("--add-dir" in spec["argv"] and spec["argv"][spec["argv"].index("--add-dir") + 1] == clone
              and room_refused and clone_ok is True,
              "the-fixer-publishes-from-a-clone-not-from-the-room: fixer names pool clone via --add-dir; room "
              "publish refused (clone=%s; room_refused=%s)" % (clone, room_refused))


def t_the_builder_does_not_publish_a_held_file():
    fh = JB.FileHold()
    fh.hold("B1", "fixer-1", ["src/RimMandrake/TestMod/Kernel.cs"])
    err = ""
    try:
        fh.check_builder_publish(["src/RimMandrake/TestMod/Kernel.cs"])
    except JB.Refused as e:
        err = str(e)
    other_ok = fh.check_builder_publish(["src/RimMandrake/TestMod/Other.cs"])
    fh.release("B1")
    after_release = fh.check_builder_publish(["src/RimMandrake/TestMod/Kernel.cs"])
    return ok("Path to pass" in err and "Kernel.cs" in err and other_ok is True and after_release is True,
              "the-builder-does-not-publish-a-held-file: held file refused with path to pass; unheld file lands "
              "(%r)" % err[:90])


def t_the_next_look_judges_the_published_commit():
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)
    allowed = [os.path.join(_TMP, "role_loop.md")]
    open(allowed[0], "w").write("role")
    tp = _write_transcript(os.path.join(_TMP, "p_loop.jsonl"), [_tool_entry("Read", {"file_path": allowed[0]})])
    prep = JB.prepare_session(MOD, "blind_round", _TMP, allowed,
                              lambda **k: {"session_id": k["session_id"], "transcript": tp})
    seen = []

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        seen.append((round_no, mode, commit, list(packet["scope"]), dict(packet)))
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L1",
                    "judge_session": {"session_id": "js-1"},
                    "refusals": [_loop_ref("B1", "zero_input", observed="unique_problem_xyz_phrase wrong value returned")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.L2"}

    def mod_fixer(refusal, launch, judge_session_id, commit):
        return {"commit": "d" * 40, "published_from": clone, "changed_files": ["Kernel.cs"],
                "test_id": "T1", "red_on_judged": True, "green_on_fix": True}

    out = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1"], room, "roles/code_review.md",
                            {"B1": "b1", "B2": "b2"}, look_fn, mod_fixer_fn=mod_fixer,
                            touched_since_fn=lambda old, new: ["B1", "B2"],  # B2 touched by builder alongside fix
                            prep_rec=prep, fixer_clone=clone)
    r2 = seen[1]
    pkt2_str = json.dumps(r2[4])
    return ok(r2[1] == "fork" and r2[2] == "d" * 40 and sorted(r2[3]) == ["B1", "B2"]
              and "unique_problem_xyz_phrase" not in pkt2_str and sorted(out["passed"]) == ["B1", "B2"],
              "the-next-look-judges-the-published-commit: look n+1 is a fork on published sha, includes builder-"
              "touched B2, and names no prior Problem (%s)" % (r2[:4],))


def t_a_fix_that_breaks_an_earlier_fix_stops_both_line_items():
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L1",
                    "refusals": [_loop_ref("BAR_A", "sort_alpha")]}
        if round_no == 2:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L2",
                    "passed": [{"clause": "BAR_A"}],
                    "refusals": [_loop_ref("BAR_B", "sort_entry")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.L3"}

    commits = iter(["b" * 40, "c" * 40])

    def mod_fixer(refusal, launch, judge_session_id, commit):
        li = refusal["key"]["line_item"]
        return {"commit": next(commits), "published_from": clone, "changed_files": ["Sort.cs"],
                "test_id": "T_" + li, "red_on_judged": True, "green_on_fix": True}

    out = JB.run_judge_loop(
        _TMP, MOD, "blind_round", "a" * 40, ["BAR_A", "BAR_B", "BAR_C"], room, "roles/code_review.md",
        {"BAR_A": "alpha", "BAR_B": "entry", "BAR_C": "other"}, look_fn, mod_fixer_fn=mod_fixer,
        earlier_tests_fn=lambda sha, tests: [t for t in tests if sha == "c" * 40 and t["line_item"] == "BAR_A"],
        class_red_test_fn=lambda et, fix: {"class": "real_return"},
        fixer_clone=clone,
    )
    return ok("BAR_A" in out["stopped"] and "BAR_B" in out["stopped"] and "BAR_C" in out["passed"]
              and len(out["needs_conductor"]) == 1,
              "a-fix-that-breaks-an-earlier-fix-stops-both-line-items: BAR_A and BAR_B stopped with one NEEDS "
              "CONDUCTOR line while BAR_C passes (stopped=%s; passed=%s; nc=%d)"
              % (sorted(out["stopped"]), out["passed"], len(out["needs_conductor"])))


def t_a_test_classed_wrong_stops_no_line_item():
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L1",
                    "refusals": [_loop_ref("BAR_A", "msg_text")]}
        if round_no == 2:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L2",
                    "passed": [{"clause": "BAR_A"}],
                    "refusals": [_loop_ref("BAR_B", "msg_in_range")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.L3"}

    commits = iter(["b" * 40, "c" * 40])

    def mod_fixer(refusal, launch, judge_session_id, commit):
        li = refusal["key"]["line_item"]
        return {"commit": next(commits), "published_from": clone, "changed_files": ["Msg.cs"],
                "test_id": "T_" + li, "red_on_judged": True, "green_on_fix": True}

    out = JB.run_judge_loop(
        _TMP, MOD, "blind_round", "a" * 40, ["BAR_A", "BAR_B"], room, "roles/code_review.md",
        {"BAR_A": "a", "BAR_B": "b"}, look_fn, mod_fixer_fn=mod_fixer,
        earlier_tests_fn=lambda sha, tests: [t for t in tests if sha == "c" * 40 and t["line_item"] == "BAR_A"],
        class_red_test_fn=lambda et, fix: {"class": "wrong_test", "pass_at_threshold": True,
                                           "fail_at_threshold": True, "evidence_in_hand_determined": False},
        fixer_clone=clone,
    )
    return ok(not out["stopped"] and sorted(out["passed"]) == ["BAR_A", "BAR_B"] and not out["needs_conductor"],
              "a-test-classed-wrong-stops-no-line-item: earlier test classed wrong is repaired with both outcomes "
              "and stops nothing (stopped=%s; passed=%s)" % (out["stopped"], out["passed"]))


def t_the_same_key_again_stops_its_line_item():
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)
    commits = iter(["b" * 40, "c" * 40, "d" * 40])

    def mod_fixer(refusal, launch, judge_session_id, commit):
        return {"commit": next(commits), "published_from": clone, "changed_files": ["Kernel.cs"],
                "test_id": "T_" + refusal["key"]["target_id"], "red_on_judged": True, "green_on_fix": True}

    # Case 1: same key returns -> stops line item with 1 NEEDS CONDUCTOR line
    def look_same(packet, mode, commit, round_no, retry_concrete):
        return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L%d" % round_no,
                "refusals": [_loop_ref("B1", "scene_x", "overlap", observed="different words round %d" % round_no)]}

    out1 = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1"], room, "roles/code_review.md",
                             {"B1": "works"}, look_same, mod_fixer_fn=mod_fixer, fixer_clone=clone)

    # Case 2: identical prose words, DIFFERENT keys -> stops nothing, finishes PASS
    def look_diff(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L1",
                    "refusals": [_loop_ref("B1", "scene_1", "overlap", observed="same exact prose description")]}
        if round_no == 2:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L2",
                    "refusals": [_loop_ref("B1", "scene_2", "overlap", observed="same exact prose description")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.L3"}

    out2 = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1"], room, "roles/code_review.md",
                             {"B1": "works"}, look_diff, mod_fixer_fn=mod_fixer, fixer_clone=clone)
    return ok("B1" in out1["stopped"] and len(out1["needs_conductor"]) == 1
              and not out2["stopped"] and out2["passed"] == ["B1"],
              "the-same-key-again-stops-its-line-item: same key stops B1; same prose with different keys passes "
              "(out1_stopped=%s; out2_passed=%s)" % (sorted(out1["stopped"]), out2["passed"]))


def t_a_check_id_key_is_not_the_same_fault_again():
    """Ignition's blind round of 2026-12-07 (look rm-card-look-ignition-1-37c47ab3730f): the refusing judge keyed the fault by
    its check (target_id T_..._OFFLINE, class missing). A fresh judge validates that repair without a second hunt;
    repeated keys in live looks retain their stop."""
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)

    def run_with(kind, check_ids):
        commits = iter(["b" * 40, "c" * 40, "d" * 40])

        def mod_fixer(refusal, launch, judge_session_id, commit):
            return {"commit": next(commits), "published_from": clone, "changed_files": ["Tests.cs"],
                    "test_id": "selftest_hole_%s.py" % commit[:1], "red_on_judged": True, "green_on_fix": True}

        def look(packet, mode, commit, round_no, retry_concrete):
            if round_no == 1 or (kind == "live_game" and round_no == 2):
                return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L%d" % round_no,
                        "refusals": [_loop_ref("B1", "T_B1_OFFLINE", "missing",
                                               observed="planted fault HOLE_%d left the check green" % round_no)]}
            return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.L3"}

        return JB.run_judge_loop(_TMP, MOD, kind, "a" * 40, ["B1"], room, "roles/code_review.md",
                                 {"B1": "works"}, look, mod_fixer_fn=mod_fixer, fixer_clone=clone,
                                 check_ids=check_ids)

    blind = run_with("blind_round", {"T_B1_OFFLINE", "sc_b1"})
    live = run_with("live_game", {"T_B1_OFFLINE", "sc_b1"})
    return ok(not blind["stopped"] and blind["passed"] == ["B1"] and not blind["needs_conductor"]
              and "B1" in live["stopped"] and len(live["needs_conductor"]) == 1,
              "a-check-id-key-is-not-the-same-fault-again: one repaired check passes validation without a new hunt; "
              "a repeated key still stops a live look (blind_stopped=%s blind_passed=%s; live_stopped=%s)"
              % (sorted(blind["stopped"]), blind["passed"], sorted(live["stopped"])))


def t_a_repaired_check_is_not_hunted_again():
    """Ignition's blind round of 2026-12-11 (looks 04c1b6 to 489dca, six looks and five repairs in five hours): each
    judge planted a new hole in one check, T_HANDOFF_CENSUS_OFFLINE, and named it with a different target_id (the id,
    the id with a suffix, the check's file). No two keys matched until look 6, so nothing stopped the loop. The danger:
    a check that reads an open class by source patterns is holed without end, and each hole costs a judge and a fix."""
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)
    checks = {"T_B1_OFFLINE": "src/Mod/selftest_b1.py", "T_B1": "src/Mod/selftest_other.py", "sc_b1": None}
    names = ["T_B1_OFFLINE:smoke_column:drawn_in_code", "T_B1_OFFLINE", "src/Mod/selftest_b1.py",
             "T_B1_OFFLINE/second_call"]

    def run_with(kind, targets, check_ids=checks):
        commits = iter(["b" * 40, "c" * 40, "d" * 40, "e" * 40])
        seen = []

        def mod_fixer(refusal, launch, judge_session_id, commit):
            return {"commit": next(commits), "published_from": clone, "changed_files": ["Tests.cs"],
                    "test_id": "selftest_hole_%s.py" % commit[:1], "red_on_judged": True, "green_on_fix": True}

        def look(packet, mode, commit, round_no, retry_concrete):
            seen.append(round_no)
            if round_no <= len(targets):
                return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L%d" % round_no,
                        "refusals": [_loop_ref("B1", targets[round_no - 1], "other",
                                               observed="planted fault HOLE_%d left the check green" % round_no)]}
            return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.LP"}

        out = JB.run_judge_loop(_TMP, MOD, kind, "a" * 40, ["B1"], room, "roles/code_review.md",
                                {"B1": "works"}, look, mod_fixer_fn=mod_fixer, fixer_clone=clone,
                                check_ids=check_ids)
        return out, seen

    holed, holed_looks = run_with("blind_round", names)             # validation refuses: no second repair
    two, _ = run_with("blind_round", names[:2])                     # a second hole cannot start another hunt
    other, _ = run_with("blind_round", ["scene_1", "scene_2", "scene_3"])   # three faults that name no check
    spread, _ = run_with("blind_round", ["T_B1_OFFLINE", "T_B1:x", "sc_b1"])  # three different checks, one hole each
    why = holed["stopped"].get("B1", "")
    return ok("B1" in holed["stopped"] and holed_looks == [1, 2] and len(holed["needs_conductor"]) == 1
              and "T_B1_OFFLINE" in why and "validation" in why
              and "B1" in two["stopped"]
              and not other["stopped"] and other["passed"] == ["B1"]
              and not spread["stopped"] and spread["passed"] == ["B1"]
              and JB.challenged_check("T_B1_OFFLINE_EXTRA", checks) == ""
              and JB.challenged_check("T_B1:x", checks) == "T_B1"
              and JB.challenged_check("src/Mod/selftest_b1.py", checks) == "T_B1_OFFLINE"
              and JB.challenged_check("T_B1_OFFLINE", {"T_B1_OFFLINE"}) == "T_B1_OFFLINE",
              "a-repaired-check-is-not-hunted-again: validation refuses a repaired check without another repair; "
              "faults on distinct checks still proceed (stopped=%s looks=%s; two=%s; other=%s; spread=%s)"
              % (sorted(holed["stopped"]), holed_looks, two["passed"], other["passed"], spread["passed"]))


def _interleaved_repair_loop(shared=False):
    """Real git history and production repair/stop code; model answers are fixture data only."""
    root, _, table = _make_mod_repo()
    table["bars"] = [{"id": b, "text": "works " + b} for b in ("B1", "B2")]
    initial = commit_file(root, "design/concepts/%s/version/test_table.json" % MOD, json.dumps(table))
    git(root, "update-ref", "refs/remotes/origin/main", initial)
    looks, tests = [], []

    def inspect(pin, prep, room, scope):
        n = len(looks)
        looks.append(pin)
        ref = _loop_ref("B2" if n == 1 else "B1", "case_%d" % n)
        return {"verdict": "REFUSE" if n < 3 else "PASS", "starts_fix": n < 3,
                "scope": ["B1", "B2"], "version": table["version"], "commit": pin,
                "look_id": "fixture-%d" % n, "refusals": [ref] if n < 3 else []}

    def model(argv, cwd, env, prompt, runner, **kw):
        n = len(tests)
        # The same other-run file changes before each repair. It belongs to neither bar's repair.
        commit_file(root, "other run.txt", "other run %d\n" % n)
        source = "shared.cs" if shared else ("B2.cs" if n == 1 else "B1.cs")
        test = "test_fix_%d.py" % n
        for path in (source, test):
            with open(os.path.join(root, path), "w") as fh:
                fh.write("repair %d\n" % n)
        git(root, "add", "--", source, test)
        git(root, "commit", "-q", "-m", "repair", "--", source, test)
        fixed = git(root, "rev-parse", "HEAD")
        git(root, "update-ref", "refs/remotes/origin/main", fixed)
        answer = {"commit": fixed, "published_from": root, "test_id": test,
                  "red_on_judged": True, "green_on_fix": True,
                  "test_command": "fixture regression", "red_rc": 1, "green_rc": 0,
                  "earlier_tests": {t: {"class": "green"} for t in tests}}
        tests.append(test)
        return {"result": json.dumps(answer)}

    with patch.object(JB, "prepare", return_value=None), \
            patch.object(JB, "valid_seal", return_value=True), \
            patch.object(JB, "look_store", return_value=tempfile.mkdtemp(dir=_TMP)), \
            patch.object(JB, "_room_parent", return_value=_TMP), \
            patch.object(JB, "_judge_process", side_effect=model), \
            patch.object(JB, "_bar_words", return_value={"B1": "works B1", "B2": "works B2"}), \
            patch.object(JB, "look_inputs", return_value=(table, ["B1", "B2"], {})):
        return JB.run_card_remediation(root, MOD, "blind_round", initial, "opus", None, inspect,
                                       fixer_clone=root), looks


def t_other_runs_files_do_not_count_as_shared_fix_files():
    out, looks = _interleaved_repair_loop()
    return ok(out["verdict"] == "PASS" and out["loop"]["cause"] == "validated" and len(looks) == 4
              and not out["loop"]["stopped"],
              "other-runs-files-do-not-count-as-shared-fix-files: disjoint published repairs with interleaved "
              "other-run changes reach PASS (verdict=%s, loop=%s, looks=%d)" %
              (out["verdict"], out["loop"], len(looks)))


def t_shared_published_repair_files_still_stop_both():
    out, looks = _interleaved_repair_loop(shared=True)
    stopped = out["loop"].get("stopped") or {}
    return ok(out["verdict"] == "STOPPED" and out["loop"]["cause"] == "circle"
              and sorted(stopped) == ["B1", "B2"] and len(looks) == 3
              and all("shared.cs" in why and "other run.txt" not in why for why in stopped.values()),
              "shared-published-repair-files-still-stop-both: only shared.cs stops B1 and B2 "
              "(stopped=%s, looks=%d)" % (stopped, len(looks)))


def t_two_line_items_that_take_turns_stop_both():
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)

    def make_look():
        def look_fn(packet, mode, commit, round_no, retry_concrete):
            if round_no == 1:
                return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L1",
                        "refusals": [_loop_ref("NIGHT", "night_1", "cannot be read")]}
            if round_no == 2:
                return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L2",
                        "refusals": [_loop_ref("TERRAIN", "terr_1", "overlap")]}
            if round_no == 3:
                return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L3",
                        "refusals": [_loop_ref("NIGHT", "night_2", "cannot be read")]}
            return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.L4"}
        return look_fn

    c1 = iter(["b" * 40, "c" * 40, "d" * 40])
    out_shared = JB.run_judge_loop(
        _TMP, MOD, "blind_round", "a" * 40, ["NIGHT", "TERRAIN"], room, "roles/code_review.md",
        {"NIGHT": "readable", "TERRAIN": "visible"}, make_look(),
        mod_fixer_fn=lambda refusal, **k: {"commit": next(c1), "published_from": clone,
                                           "changed_files": ["OverlayBackdrop.cs"],
                                           "red_on_judged": True, "green_on_fix": True},
        fixer_clone=clone,
    )
    c2 = iter(["b" * 40, "c" * 40, "d" * 40])
    out_disjoint = JB.run_judge_loop(
        _TMP, MOD, "blind_round", "a" * 40, ["NIGHT", "TERRAIN"], room, "roles/code_review.md",
        {"NIGHT": "readable", "TERRAIN": "visible"}, make_look(),
        mod_fixer_fn=lambda refusal, **k: {"commit": next(c2), "published_from": clone,
                                           "changed_files": ["File_%s.cs" % refusal["key"]["line_item"]],
                                           "red_on_judged": True, "green_on_fix": True},
        fixer_clone=clone,
    )
    # Realistic mixed verdict: Round 3 passes TERRAIN while refusing NIGHT -> A->B->A stops BOTH and
    # neither NIGHT nor TERRAIN remains in out["passed"].
    c3 = iter(["b" * 40, "c" * 40, "d" * 40])

    def mixed_turn_look(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L1",
                    "passed": [{"clause": "TERRAIN"}],
                    "refusals": [_loop_ref("NIGHT", "night_1", "cannot be read")]}
        if round_no == 2:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L2",
                    "passed": [{"clause": "NIGHT"}],
                    "refusals": [_loop_ref("TERRAIN", "terr_1", "overlap")]}
        return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L3",
                "passed": [{"clause": "TERRAIN"}],
                "refusals": [_loop_ref("NIGHT", "night_2", "cannot be read")]}

    out_mixed = JB.run_judge_loop(
        _TMP, MOD, "blind_round", "a" * 40, ["NIGHT", "TERRAIN"], room, "roles/code_review.md",
        {"NIGHT": "readable", "TERRAIN": "visible"}, mixed_turn_look,
        mod_fixer_fn=lambda refusal, **k: {"commit": next(c3), "published_from": clone,
                                           "changed_files": ["OverlayBackdrop.cs"],
                                           "red_on_judged": True, "green_on_fix": True},
        touched_since_fn=lambda old, new: ["NIGHT", "TERRAIN"],
        fixer_clone=clone,
    )
    return ok("NIGHT" in out_shared["stopped"] and "TERRAIN" in out_shared["stopped"]
              and len(out_shared["needs_conductor"]) == 1
              and not out_disjoint["stopped"] and sorted(out_disjoint["passed"]) == ["NIGHT", "TERRAIN"]
              and "NIGHT" in out_mixed["stopped"] and "TERRAIN" in out_mixed["stopped"]
              and not out_mixed["passed"],
              "two-line-items-that-take-turns-stop-both: A->B->A on shared file stops both (and neither stays "
              "passed); disjoint files stop nothing (shared=%s; disjoint=%s; mixed_passed=%s)"
              % (sorted(out_shared["stopped"]), out_disjoint["passed"], out_mixed["passed"]))


def t_three_faults_on_one_bar_do_not_stop_the_loop():
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)
    commits = iter(["b" * 40, "c" * 40, "d" * 40])

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L1",
                    "refusals": [_loop_ref("B1", "empty_target", "crash")]}
        if round_no == 2:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L2",
                    "refusals": [_loop_ref("B1", "through_wall", "wrong place")]}
        if round_no == 3:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L3",
                    "refusals": [_loop_ref("B1", "after_save_load", "wrong after save and load")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.L4"}

    out = JB.run_judge_loop(
        _TMP, MOD, "blind_round", "a" * 40, ["B1"], room, "roles/code_review.md", {"B1": "works"}, look_fn,
        mod_fixer_fn=lambda refusal, **k: {"commit": next(commits), "published_from": clone,
                                           "changed_files": ["Kernel.cs"], "test_id": "T_" + refusal["key"]["target_id"],
                                           "red_on_judged": True, "green_on_fix": True},
        earlier_tests_fn=lambda sha, tests: [],
        neutral_fixer_fn=lambda li, ref, looks: {"criterion_verdict": "sound"},
        fixer_clone=clone,
    )
    return ok(not out["stopped"] and out["passed"] == ["B1"] and out["rounds"] == 4,
              "three-faults-on-one-bar-do-not-stop-the-loop: 3 distinct keys on one bar keep going to PASS "
              "(rounds=%d; passed=%s; stopped=%s)" % (out["rounds"], out["passed"], out["stopped"]))


def t_the_third_refusal_of_a_bar_brings_the_neutral_fixer_and_the_alarm():
    room = tempfile.mkdtemp(prefix="room_", dir=_TMP)
    clone = tempfile.mkdtemp(prefix="clone_", dir=_TMP)
    commits = iter(["b" * 40, "c" * 40])
    alarmed, neutral = [], []

    # Simulate 2 earlier refusals followed by a PASS earlier in the version (`prior_bar_refusals={"B1": 2}`)
    def look_fn(packet, mode, commit, round_no, retry_concrete):
        if round_no == 1:
            return {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.L3",
                    "refusals": [_loop_ref("B1", "case_3", "wrong value")]}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.L4"}

    out = JB.run_judge_loop(
        _TMP, MOD, "blind_round", "a" * 40, ["B1"], room, "roles/code_review.md", {"B1": "works"}, look_fn,
        mod_fixer_fn=lambda refusal, **k: {"commit": next(commits), "published_from": clone,
                                           "changed_files": ["Kernel.cs"], "red_on_judged": True, "green_on_fix": True},
        neutral_fixer_fn=lambda li, ref, looks: (neutral.append(li) or {"criterion_verdict": "sound"}),
        alarm_fn=lambda li, why: alarmed.append((li, why)),
        prior_bar_refusals={"B1": 2},
        fixer_clone=clone,
    )
    return ok(neutral == ["B1"] and len(alarmed) == 1
              and out["alarms"][0]["id"] == "REFUSAL_NOTHING_COULD_EVER_PASS"
              and out["passed"] == ["B1"] and not out["stopped"],
              "the-third-refusal-of-a-bar-brings-the-neutral-fixer-and-the-alarm: 3rd refusal across PASS sends "
              "criterion to neutral fixer, raises alarm, and goes on when sound (neutral=%s; alarms=%s; passed=%s)"
              % (neutral, out["alarms"], out["passed"]))


def t_a_repaired_check_owes_a_look():
    row = {"check": "T_GAME", "verdict": "PASS", "repaired_by": "builder"}
    before = JB.repaired_check_row_counts(row, [])
    one_reading = JB.repaired_check_row_counts(row, [{
        "sealed": True, "void": False, "kind": "repaired_check", "verdict": "PASS",
        "scope": ["T_GAME"], "both_readings_shown": False,
    }])
    passed = JB.repaired_check_row_counts(row, [{
        "sealed": True, "void": False, "kind": "repaired_check", "verdict": "PASS",
        "scope": ["T_GAME"], "both_readings_shown": True,
    }])
    normal = JB.repaired_check_row_counts({"check": "T_OTHER", "verdict": "PASS"}, [])
    return ok(before[0] is False and one_reading[0] is False and passed[0] is True and normal[0] is True,
              "a-repaired-check-owes-a-look: builder-repaired check does not count until repaired_check look with "
              "both readings passes (%s; %s; %s; %s)" % (before[0], one_reading[0], passed[0], normal[0]))


def t_a_dead_fork_spends_no_trial():
    calls = []

    def look_fn(packet, mode, commit, round_no, retry_concrete):
        calls.append(round_no)
        if len(calls) == 1:
            return {"dead": True, "status": "killed", "why": "SIGKILL"}
        return {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.L1"}

    out = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1"], tempfile.mkdtemp(dir=_TMP),
                            "roles/code_review.md", {"B1": "works"}, look_fn)
    return ok(calls == [1, 1] and out["dead_forks"] == 1 and out["rounds"] == 1 and out["passed"] == ["B1"],
              "a-dead-fork-spends-no-trial: killed fork is void, counts as no round, and forks again "
              "(calls=%s; dead=%d; rounds=%d)" % (calls, out["dead_forks"], out["rounds"]))


def t_the_loop_never_writes_a_pass_of_its_own():
    refused = []
    for actor in ("program", "fixer", "builder"):
        try:
            JB.assert_only_judge_writes_pass(actor, "PASS", writer="JUDGE.X")
        except JB.Refused:
            refused.append(actor)
    loop_refused = False
    try:
        JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, ["B1"], tempfile.mkdtemp(dir=_TMP),
                          "roles/code_review.md", {"B1": "works"},
                          lambda **k: {"verdict": "PASS", "actor": "fixer", "writer": "FIXER.1"})
    except JB.Refused:
        loop_refused = True
    judge_ok = JB.assert_only_judge_writes_pass("judge", "PASS", writer="JUDGE.L1")
    return ok(refused == ["program", "fixer", "builder"] and loop_refused and judge_ok is True,
              "the-loop-never-writes-a-pass-of-its-own: program, fixer and builder cannot write PASS; only judge "
              "can (refused=%s; loop_refused=%s)" % (refused, loop_refused))


# ---- Ticket 4: The builder run and its reload -----------------------------------------------------------------------
class _FakeUnitGameLock:
    def __init__(self):
        self.events = []
        self.holder = {}

    def acquire(self, game, unit):
        assert game not in self.holder, "game %s already held by %s" % (game, self.holder[game])
        self.holder[game] = unit
        self.events.append(("acquire", game, unit))

    def release(self, game, unit):
        assert self.holder.get(game) == unit, "unit %s does not hold %s" % (unit, game)
        del self.holder[game]
        self.events.append(("release", game, unit))


def t_a_reload_keeps_the_unit():
    lock = _FakeUnitGameLock()
    seen = []

    def run_seg(unit, clone, brief, segment, resume, game, standing_rows):
        seen.append({"unit": unit, "clone": clone, "segment": segment, "resume": resume,
                     "game": game, "lock_held": lock.holder.get(game) == unit})
        if segment == 1:
            return {"session_id": "sess-seg-1", "output": "PROGRESS: state saved, restart me",
                    "checkpoint": {"game": "ArchBig", "deployed_build": "b111", "staged_scene": "S1",
                                   "scene_save": "saves/S1.rws"}}
        return {"session_id": "sess-seg-2", "output": "all cards complete"}

    out = RC.run_unit_segments("rm-b1", "/fake/clone/TestMod", "build the mod", run_seg,
                               game_lock=lock, game="ArchBig")
    same_unit = [s["unit"] for s in seen] == ["rm-b1", "rm-b1"]
    same_clone = [s["clone"] for s in seen] == ["/fake/clone/TestMod", "/fake/clone/TestMod"]
    fresh_sessions = [s["resume"] for s in seen] == [False, False] and len({s["session_id"] for s in out["segments"]}) == 2
    lock_kept = all(s["lock_held"] for s in seen) and lock.events == [("acquire", "ArchBig", "rm-b1"), ("release", "ArchBig", "rm-b1")]
    return ok(same_unit and same_clone and fresh_sessions and lock_kept and out["reloads"] == 1
              and out["lock_releases_between_segments"] == 0,
              "a-reload-keeps-the-unit: 'state saved, restart me' starts fresh segment in same unit, same clone, "
              "under the same game lock (events=%s; reloads=%s)" % (lock.events, out["reloads"]))


def t_a_reload_spends_no_trial():
    lock = _FakeUnitGameLock()
    trials = {"trials": 0, "turns": 0, "looks": 0, "cycles": 0}

    def run_seg(unit, clone, brief, segment, resume, game, standing_rows):
        if segment < 3:
            return {"session_id": "s-%d" % segment, "output": "state saved, restart me",
                    "checkpoint": {"game": "ArchBig", "deployed_build": "b1", "scene_save": "saves/s1.rws"}}
        return {"session_id": "s-3", "output": "done"}

    out = RC.run_unit_segments("rm-b2", "/fake/clone", "base", run_seg, game_lock=lock, game="ArchBig")
    cost = out["reload_cost"]
    zero = all(cost.get(k) == 0 for k in ("trials", "turns", "looks", "cycles"))
    for k in trials:
        trials[k] += cost[k]
    return ok(out["reloads"] == 2 and zero and all(v == 0 for v in trials.values()),
              "a-reload-spends-no-trial: 2 reloads spend 0 trials, 0 turns, 0 looks, 0 cycles (cost=%s)" % (cost,))


def t_a_reload_measures_nothing_again():
    prev_rows = [
        {"test": "IG_BAR_1", "verdict": "PASS", "build": "sha111", "site_checked": True},
        {"test": "IG_BAR_2", "verdict": "PASS", "build": "sha111", "site_checked": True},
    ]
    seen_standing = []

    def run_seg(unit, clone, brief, segment, resume, game, standing_rows):
        seen_standing.append(list(standing_rows))
        if segment == 1:
            return {"session_id": "s1", "output": "state saved, restart me", "rows": prev_rows}
        return {"session_id": "s2", "output": "done"}

    out = RC.run_unit_segments("rm-b3", "/fake/clone", "base", run_seg)
    owed = RC.rows_standing_after_reload(out["standing_rows"], ["IG_BAR_1", "IG_BAR_2"],
                                         touched=lambda _c, _e: False)
    return ok(len(seen_standing) == 2 and len(seen_standing[1]) == 2
              and owed["run"] == [] and owed["carried"] == ["IG_BAR_1", "IG_BAR_2"]
              and "IG_BAR_1" in out["segments"][1]["brief"],
              "a-reload-measures-nothing-again: rows recorded by last segment stand for next segment "
              "(owed=%s)" % (owed,))


def t_the_checkpoint_names_the_game_state():
    import modledger as ML
    # 1. Missing game fields refused before reload at a game
    bad_ok, bad_why = RC.validate_game_checkpoint({"done": "staged", "next": "run", "ruled_out": "none"},
                                                  holding_game=True)
    # 2. Complete game checkpoint accepted
    good_cp = {"done": "staged S1", "next": "take look", "ruled_out": "none",
               "game": "ArchBig", "deployed_build": "abcdef123456", "staged_scene": "S1",
               "scene_save": "saves/S1_staged.rws"}
    good_ok, _ = RC.validate_game_checkpoint(good_cp, holding_game=True)
    # 3. modledger reduces & prints the game state fields in the packet
    events = [
        {"id": "D:1", "key": "g1", "ts": "2026-12-01T09:59:00Z", "tsn": 1, "mod": MOD, "version": "0.3.0",
         "writer": "DISPATCH", "kind": "lease.grant", "subject": "lease", "body": {"lease": "L1", "token": 1}},
        {"id": "H:1", "key": "k1", "ts": "2026-12-01T10:00:00Z", "tsn": 2, "mod": MOD, "version": "0.3.0",
         "writer": "HOLDER.L1", "token": 1, "kind": "session.checkpoint", "subject": "session", "body": good_cp},
    ]
    st = ML.reduce(events)
    pk, _info = ML.packet_from(MOD, events)
    cp_st = st.get("checkpoint") or {}
    has_fields = (cp_st.get("game") == "ArchBig" and cp_st.get("deployed_build") == "abcdef123456"
                  and cp_st.get("scene_save") == "saves/S1_staged.rws")
    in_packet = ("ArchBig" in pk and "abcdef123456" in pk and "saves/S1_staged.rws" in pk)
    return ok((not bad_ok) and "game" in bad_why and "deployed_build" in bad_why and "scene_save" in bad_why
              and good_ok and has_fields and in_packet,
              "the-checkpoint-names-the-game-state: game, deployed_build and scene_save required at a game and "
              "preserved in modledger packet (bad=%s; has_fields=%s; in_packet=%s)" % (bad_why, has_fields, in_packet))


def t_a_new_segment_reconciles_first():
    cp = {"game": "ArchBig", "deployed_build": "sha111", "staged_scene": "NightOverlay",
          "scene_save": "saves/night_overlay.rws", "staged_items": ["PawnA", "TorchB"]}
    live_diff = {"game": "ArchBig", "loaded_build": "sha111", "staged_scene": "NightOverlay",
                 "staged_items": ["PawnA"]}   # TorchB is gone!
    brief = RC.build_segment_brief("## Work\nRun checks.", cp, live_game=live_diff)
    starts_reconcile = brief.lstrip().startswith("## Reconcile first")
    stage_pos = brief.find("stage again from the save")
    work_pos = brief.find("## Work")
    # Also verify matching live game does not ask to stage again
    live_same = {"game": "ArchBig", "loaded_build": "sha111", "staged_scene": "NightOverlay",
                 "staged_items": ["PawnA", "TorchB"]}
    brief_same = RC.build_segment_brief("## Work\nRun checks.", cp, live_game=live_same)
    return ok(starts_reconcile and 0 <= stage_pos < work_pos and "saves/night_overlay.rws" in brief
              and "stage again from the save" not in brief_same,
              "a-new-segment-reconciles-first: opens with reconcile; missing staged item says 'stage again from "
              "the save' before any other act (starts=%s; pos=%s<%s)" % (starts_reconcile, stage_pos, work_pos))


def t_a_cause_record_of_an_older_build_is_marked():
    import modledger as ML
    causes = [
        {"subject": "cause:stale-order", "status": "refuted", "text": "event order not the bug",
         "code_sha": "old111", "depends_on": ["src/Mod/Kernel.cs"]},
        {"subject": "cause:fresh-cache", "status": "refuted", "text": "cache key already unique",
         "code_sha": "cur222", "depends_on": ["src/Mod/Cache.cs"]},
    ]
    brief = RC.build_segment_brief("base", cause_records=causes,
                                   changed_files_since=lambda sha, _f: sha == "old111")
    stale_line = [ln for ln in brief.splitlines() if "cause:stale-order" in ln][0]
    fresh_line = [ln for ln in brief.splitlines() if "cause:fresh-cache" in ln][0]
    # Also check modledger.packet_from marks stale cause with 'found on an older build'
    events = [
        {"id": "D:1", "key": "g1", "ts": "2026-12-01T09:59:00Z", "tsn": 1, "mod": MOD, "version": "0.3.0",
         "writer": "DISPATCH", "kind": "lease.grant", "subject": "lease", "body": {"lease": "L1", "token": 1}},
        {"id": "H:1", "key": "c1", "ts": "2026-12-01T10:00:00Z", "tsn": 2, "mod": MOD, "version": "0.3.0",
         "writer": "HOLDER.L1", "token": 1, "kind": "cause.refuted", "subject": "cause:stale-order",
         "code_sha": "old111", "body": {"text": "event order not the bug", "depends_on": ["src/Mod/Kernel.cs"]}},
    ]
    pk, _ = ML.packet_from(MOD, events, stale=lambda c: c.get("code_sha") == "old111")
    return ok("found on an older build" in stale_line and "found on an older build" not in fresh_line
              and "found on an older build" in pk,
              "a-cause-record-of-an-older-build-is-marked: stale cause carries 'found on an older build', fresh "
              "cause does not (stale_line=%r)" % (stale_line,))


def t_a_full_context_is_not_a_stop():
    import modledger as ML
    ceiling = ML.config()["holder_context_ceiling_tokens"]
    # Context at 450k > 400k triggers reload_due, NEVER a tick stop order or cut
    due_over = RC.context_reload_due(ceiling + 50_000)
    due_under = RC.context_reload_due(ceiling - 50_000)
    st, rd, orders, kills = {"mods": {MOD: {}}}, {}, [], []
    facts = {MOD: {"stage": "offline_build", "live_units": ["rm-b1"], "lane_units": [],
                   "context_tokens": ceiling + 50_000}}
    rows = [{"mod": MOD, "stage": "offline_build", "decision": "live", "refused_ids": ["B1"]}]
    fx = {
        "order": lambda units, why: orders.append((units, why)) or "act-1",
        "kill": lambda u: kills.append(u) or "killed",
        "acts": lambda u: [1000],
        "session": lambda u: "sess-1",
        "pipe_off": lambda m, stg: None,
        "ceiling": lambda m: None,
        "usage": lambda u: [(1000, 10_000)],
        "progressed": MD.progressed,
    }
    RC.observe({}, st, facts, rows, holds={}, now=1100, rd=rd, fx=fx)
    return ok(due_over and not due_under and not orders and not kills,
              "a-full-context-is-not-a-stop: 450k context triggers reload_due (%s), tick writes 0 stop orders and "
              "0 kills (orders=%s; kills=%s)" % (due_over, orders, kills))


def t_a_waiting_run_wakes_within_fifty_minutes():
    t = [0.0]

    def fake_clock():
        return t[0]

    def fake_sleep(dt):
        t[0] += dt

    # Caller asks for 2 hours (7200s), wait_for caps at 50 min (3000s) and returns 'still waiting'
    out = RC.wait_for(lambda: False, what="look", max_s=7200, poll_s=600,
                      clock=fake_clock, sleeper=fake_sleep)
    # Also test early ready return
    t2 = [0.0]
    calls = [0]

    def ready_at_two():
        calls[0] += 1
        return calls[0] >= 3

    out_ready = RC.wait_for(ready_at_two, what="game", max_s=3000, poll_s=60,
                            clock=lambda: t2[0], sleeper=lambda dt: t2.__setitem__(0, t2[0] + dt))
    # Blind judge #2 #10: stop order wakes wait_for immediately via unit_stop_check
    import control as CTL
    db = os.path.join(tempfile.mkdtemp(prefix="wait_stop_", dir=_TMP), "control.sqlite")
    CTL.init(db)
    CTL.order_runs(["rm-wait-1"], RC.STOP_MODE, "his hold on TestMod", p=db, now=NOW, kind="stop",
                   scope="hold:%s" % MOD)
    t3 = [0.0]
    out_stop = RC.wait_for(lambda: False, what="look", max_s=3000, poll_s=60,
                           clock=lambda: t3[0], sleeper=lambda dt: t3.__setitem__(0, t3[0] + dt),
                           stop_check=RC.unit_stop_check("rm-wait-1", db_path=db))
    return ok(out["status"] == "still_waiting" and out["elapsed_s"] <= 3000
              and "still waiting" in out["message"]
              and out_ready["status"] == "ready" and out_ready["elapsed_s"] == 120.0
              and out_stop["status"] == "stop_ordered" and out_stop["elapsed_s"] == 0.0,
              "a-waiting-run-wakes-within-fifty-minutes: wait capped at %ds with 'still waiting'; early ready "
              "returns at %ds; stop order wakes immediately (stop=%s)"
              % (int(out["elapsed_s"]), int(out_ready["elapsed_s"]), out_stop["status"]))


def t_a_wait_returns_when_the_tick_waits_on_the_waiting_run():
    """A builder run in `report_cards.py wait` while the Dispatch tick waits on that same run (a red certificate with the
    builder live: decide_blind) is a deadlock: measured 2026-12-06 on WreckedMachines, about 100 min of waiting while the
    tick's row read 'waits on: <the waiting unit>'. The wait returns 'owed' on a reading taken after the wait began that
    names only this run; a reading from before the wait, one that also names another run, or another mod's row does not."""
    me = "rm-detached-bench-x-1"
    t = [1000.0]

    def reading(at, waits, mod=MOD):
        return lambda: ({"at": at, "mods": {mod: {"decision": "live", "waits_on": waits,
                                                  "why": "%s is live on it (blind cycle 1)" % waits}}}, "reading.json", None)

    def run(rd_fn, mod=MOD):
        t[0] = 1000.0
        chk = RC.tick_waits_on_check(me, mod, reader=rd_fn, now=lambda: t[0])
        return RC.wait_for(lambda: False, what="look", max_s=3000, poll_s=60,
                           clock=lambda: t[0], sleeper=lambda dt: t.__setitem__(0, t[0] + dt), owed_check=chk)
    fresh = run(reading(1061.0, me))
    old = run(reading(999.0, me))
    other = run(reading(1061.0, "%s, rm-card-look-x-1-abc" % me))
    elsewhere = run(reading(1061.0, me, mod="OtherMod"))
    unread = run(lambda: (None, "reading.json", "no reading.json yet"))
    return ok(fresh["status"] == "owed" and me in fresh["message"]
              and old["status"] == "still_waiting" and other["status"] == "still_waiting"
              and elsewhere["status"] == "still_waiting" and unread["status"] == "still_waiting",
              "a-wait-returns-when-the-tick-waits-on-the-waiting-run: fresh=%s old=%s other=%s elsewhere=%s unread=%s"
              % (fresh["status"], old["status"], other["status"], elsewhere["status"], unread["status"]))



# ---- Ticket 5: Spend on the card, slots & game release --------------------------------------------------------------
def t_a_look_rides_on_its_runs_slot():
    load_cfg = {"machine_load_per_core": 1.0}
    under = {"load1": 6.0, "load5": 5.0, "load15": 4.0, "cores": 14}
    over = {"load1": 18.0, "load5": 15.0, "load15": 12.0, "cores": 14}
    # All 4 of 4 run slots are held by builder runs waiting for looks
    admitted = [RC.admit_look_slot("Mod%d" % i, ["rm-b%d" % i], max_live=4, live_total=4,
                                   load_reading=under, load_cfg=load_cfg) for i in range(4)]
    waited = RC.admit_look_slot("Mod0", ["rm-b0"], max_live=4, live_total=4,
                                load_reading=over, load_cfg=load_cfg)
    # Blind judge #1 P6 & #2 #4: verify MD.decide + MD.prioritise actually launch all 4 beside-builder blind
    # judges on max_live=4 when load is under line, and wait when load is over line
    mods = ["M1", "M2", "M3", "M4"]
    st_u = {"mods": {m: {"launches": [{"unit": "rm-b-%s" % m, "stage": "offline_build"}]} for m in mods}}
    facts_u = {m: {
        "stage": "blind_challenge", "live_units": ["rm-b-%s" % m], "own_live": ["rm-b-%s" % m],
        "owed": "cycle", "cycle": 1, "visit_id": "v1", "blind_runs": [], "blind_live": [],
        "certificate": {"ok": True, "stage": "blind_challenge"},
        "machine_load": under,
    } for m in mods}
    c_u = cfg(advancing=mods, max_live=4, blind_enabled=True, load_cfg=load_cfg)
    rows_u, launches_u = MD.decide(c_u, st_u, facts_u, NOW)
    launches_u = MD.prioritise(c_u, st_u, facts_u, rows_u, launches_u)
    st_o = {"mods": {m: {"launches": [{"unit": "rm-b-%s" % m, "stage": "offline_build"}]} for m in mods}}
    facts_o = {m: dict(facts_u[m], machine_load=over) for m in mods}
    rows_o, launches_o = MD.decide(c_u, st_o, facts_o, NOW)
    # Also verify _tick injects machine_load from fx["machine_load"] when facts omits it (as gather() does live)
    facts_no_ml = {m: {k: v for k, v in facts_u[m].items() if k != "machine_load"} for m in mods}
    td = tempfile.mkdtemp(prefix="tick_ml_", dir=_TMP)
    with patch.dict(os.environ, {"RM_DISPATCHER_STATE": td,
                                 "RM_MATURATION_DISPATCH_DIR": os.path.join(td, "maturation")}):
        s_dir = MD.sdir()
        os.makedirs(s_dir, exist_ok=True)
        with open(os.path.join(s_dir, "state.json"), "w", encoding="utf-8") as fh:
            json.dump({"mods": {m: {"launches": [{"unit": "rm-b-%s" % m, "stage": "offline_build"}]} for m in mods}}, fh)
        tick_fx_base = {
            "autonomy": False, "facts": lambda: {m: dict(v) for m, v in facts_no_ml.items()},
            "account": lambda: (True, "ok"), "releases": lambda: ([], 0), "pins": lambda: {},
            "pause": lambda now: {}, "record": lambda u: None,
            "convergence": lambda root, rd: None,
        }
        rd_tick_over = MD.tick(_TMP, c_u, False, fx=dict(tick_fx_base, machine_load=lambda: over), now=NOW)
        rd_tick_under = MD.tick(_TMP, c_u, False, fx=dict(tick_fx_base, machine_load=lambda: under), now=NOW)
    tick_rows_over = [(rd_tick_over.get("mods") or {}).get(m) or {} for m in mods]
    tick_rows_under = [(rd_tick_under.get("mods") or {}).get(m) or {} for m in mods]
    tick_over_waited = len(tick_rows_over) == 4 and all(r.get("decision") == "load_wait" for r in tick_rows_over)
    tick_under_launched = len(tick_rows_under) == 4 and all(r.get("decision") == "would_launch" for r in tick_rows_under)
    return ok(all(a["admit"] and not a["takes_slot"] and a["slot"] == "builder_run" for a in admitted)
              and (not waited["admit"]) and waited["wait"] and "load" in waited["why"].lower()
              and launches_u == mods and launches_o == []
              and all(r["decision"] == "load_wait" for r in rows_o)
              and tick_over_waited and tick_under_launched,
              "a-look-rides-on-its-run's-slot: all 4 looks start via MD.decide with 4/4 slots held when "
              "load<line; over line waits (incl. via MD.tick) (launches_u=%s; launches_o=%s; tick_wait=%s; tick_go=%s)"
              % (launches_u, launches_o, tick_over_waited, tick_under_launched))


def t_a_look_with_no_live_run_takes_the_mods_slot():
    load_cfg = {"machine_load_per_core": 1.0}
    under = {"load1": 4.0, "load5": 4.0, "load15": 4.0, "cores": 14}
    # Mod has NO live builder run: takes a run slot (3 -> 4), and at 4/4 is refused slots_full
    ok_res = RC.admit_look_slot(MOD, [], max_live=4, live_total=3, load_reading=under, load_cfg=load_cfg)
    full_res = RC.admit_look_slot(MOD, [], max_live=4, live_total=4, load_reading=under, load_cfg=load_cfg)
    return ok(ok_res["admit"] and ok_res["takes_slot"] and ok_res["slot"] == "mod_slot"
              and ok_res["live_after"] == 4 and (not full_res["admit"]) and "slots_full" in full_res["why"],
              "a-look-with-no-live-run-takes-the-mod's-slot: tick look without live run takes mod slot and "
              "respects max_live (ok=%s; full=%s)" % (ok_res["live_after"], full_res["why"]))


def t_a_card_mark_with_no_game_work_releases_the_game():
    marks = []
    # Marking offline_build (no game work) while holding ArchBig -> 'save the scene and release the game'
    off = RC.record_card_mark(marks, "offline_build", 1000, holding_game="ArchBig")
    # Marking in_game (has game work) while holding ArchBig -> no release message
    ig = RC.record_card_mark(marks, "in_game", 1100, holding_game="ArchBig")
    # Marking offline_build with no game held -> no release message
    no_g = RC.record_card_mark(marks, "offline_build", 1200, holding_game=None)
    return ok(off["release_game"] and "save the scene and release the game" in off["message"]
              and (not ig["release_game"]) and ig["message"] == ""
              and (not no_g["release_game"]) and no_g["message"] == "",
              "a-card-mark-with-no-game-work-releases-the-game: non-game card while holding game says "
              "'save the scene and release the game'; game card says nothing (off=%r)" % (off["message"],))


def t_the_ceiling_is_read_on_the_card():
    marks = [{"card": "offline_build", "at": 100}, {"card": "in_game", "at": 200}]
    usage = [(110, 400_000), (150, 300_000), (210, 800_000), (250, 700_000)]
    split = RC.split_spend_by_cards(usage, marks, first_open_card="offline_build")
    orders = []
    res = RC.check_card_ceilings(MOD, split, ceiling_tokens=1_000_000, live_units=["rm-b1"],
                                 order_fn=lambda units, why: orders.append((units, why)) or "act-1")
    # offline_build=700k (under 1M), in_game=1.5M (over 1M -> 1 stop order + 1 NEEDS CONDUCTOR naming in_game)
    under_res = RC.check_card_ceilings(MOD, split, ceiling_tokens=2_000_000, live_units=["rm-b1"],
                                       order_fn=lambda units, why: "unexpected")
    return ok(split == {"offline_build": 700_000, "in_game": 1_500_000}
              and list(res["over"].keys()) == ["in_game"] and res["stop_ordered"] and len(orders) == 1
              and len(res["needs_conductor"]) == 1 and "in_game" in res["needs_conductor"][0]
              and not under_res["over"] and not under_res["stop_ordered"],
              "the-ceiling-is-read-on-the-card: run split at card marks; in_game over ceiling triggers stop + "
              "NEEDS CONDUCTOR naming in_game; under ceiling stops nothing (split=%s; nc=%s)"
              % (split, res["needs_conductor"]))


def t_a_mark_is_checked_against_the_acts():
    # Run marked completed card 'offline_build' at t=100 while actually recording in_game acts at t=120, t=150
    marks = [{"card": "offline_build", "at": 100}, {"card": "pre_human", "at": 200}]
    acts = [{"at": 120, "card": "in_game", "kind": "live.run"},
            {"at": 150, "card": "in_game", "kind": "look"}]
    usage = [(110, 500_000), (140, 600_000), (220, 50_000)]
    split = RC.split_spend_by_cards(usage, marks, acts=acts, first_open_card="offline_build")
    return ok(split.get("in_game") == 1_100_000 and split.get("offline_build", 0) == 0
              and split.get("pre_human") == 50_000,
              "a-mark-is-checked-against-the-acts: tokens in interval marked offline_build but holding in_game "
              "acts count on in_game (split=%s)" % (split,))


def t_every_launch_has_a_card():
    ledger = []
    for kind, tok in (("look", 600_000), ("judge_fix", 500_000), ("neutral_fixer", 400_000),
                      ("preparation", 300_000), ("reload", 200_000)):
        RC.book_launch_spend(ledger, kind, "in_game", tok, run_id="r-" + kind)
    # Missing/invalid card is refused
    missing_refused = False
    try:
        RC.book_launch_spend(ledger, "look", None, 100_000)
    except ValueError:
        missing_refused = True
    # Case from boundary.md: builder spends 20k + judges/launches spend 2M -> passes 2M ceiling on in_game
    totals = RC.sum_card_spend({"in_game": 20_000}, ledger)
    chk = RC.check_card_ceilings(MOD, totals, ceiling_tokens=2_000_000, live_units=["rm-b1"],
                                 order_fn=lambda u, w: "act-2")
    # Blind judge #1 P7: walk_brief look defaults to card 'pre_human', NOT 'offline_build'
    repo, sha, _tt = _make_mod_repo()
    wb_ledger = []
    JB.run_look(
        repo, {"mod": MOD, "kind": "walk_brief", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["B1"],
        "roles/code_review.md", {"B1": "works"},
        lambda **kw: {"session_id": "s-wb", "verdict_obj": _pass_of(kw["packet"]),
                      "usage": {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 0,
                                "cache_creation_input_tokens": 0},
                      "modelUsage": {"claude-opus-5-5": {"inputTokens": 1000, "outputTokens": 200}}},
        spend_ledger=wb_ledger,
    )
    wb_card = wb_ledger[0]["card"] if wb_ledger else None
    return ok(missing_refused and totals["in_game"] == 2_020_000 and "in_game" in chk["over"]
              and chk["stop_ordered"] and len(chk["needs_conductor"]) == 1 and wb_card == "pre_human",
              "every-launch-has-a-card: look/judge_fix/neutral_fixer/preparation/reload all booked on card; "
              "builder 20k + launches 2M passes 2M ceiling; walk_brief -> %r (totals=%s)"
              % (wb_card, totals))


def t_a_segments_first_tokens_count_on_the_last_card():
    # Segment 2: tokens before first mark at t=200 count on prev_last_card ('in_game')
    seg2_usage = [(110, 120_000), (150, 80_000), (220, 300_000)]
    seg2 = RC.split_spend_by_cards(seg2_usage, [{"card": "pre_human", "at": 200}],
                                   prev_last_card="in_game", first_open_card="offline_build")
    # Run with NO marks at all: all tokens count on first_open_card ('blind_challenge')
    nomark = RC.split_spend_by_cards([(10, 50_000), (20, 75_000)], [],
                                     prev_last_card=None, first_open_card="blind_challenge")
    no_orphan = all(k in RC.CARDS for k in seg2) and all(k in RC.CARDS for k in nomark)
    return ok(seg2 == {"in_game": 200_000, "pre_human": 300_000}
              and nomark == {"blind_challenge": 125_000} and no_orphan
              and sum(seg2.values()) == 500_000 and sum(nomark.values()) == 125_000,
              "a-segment's-first-tokens-count-on-the-last-card: pre-mark tokens count on prev segment's last "
              "card; unmarked run counts on first open card; zero orphan tokens (seg2=%s; nomark=%s)"
              % (seg2, nomark))


def t_a_look_taken_again_for_our_fault_counts_and_stops_at_two():
    repo, sha, _tt = _make_mod_repo()
    # Case A: refused blindness check twice in a row -> counts BOTH looks' tokens on card, stops at 2 with
    # NEEDS CONDUCTOR, never sends a 3rd look
    ledger_a = []
    calls_a = [0]

    def blind_fault_runner(**kw):
        calls_a[0] += 1
        return {
            "session_id": "s-bl-%d" % calls_a[0],
            "blindness_refused": "work marker found in prep",
            "usage": {"input_tokens": 2000, "output_tokens": 500, "cache_read_input_tokens": 0,
                      "cache_creation_input_tokens": 0},
            "modelUsage": {"claude-opus-5-5": {"inputTokens": 2000, "outputTokens": 500}},
        }

    out_a = JB.run_look(
        repo, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=_TMP), ["BAR1"],
        "roles/code_review.md", {"BAR1": "works"},
        blind_fault_runner, card="offline_build", spend_ledger=ledger_a,
    )
    # Case B: live tick moved twice in a row -> counts BOTH looks' tokens on in_game, stops at 2 with NEEDS CONDUCTOR
    ledger_b = []
    calls_b = [0]

    class _MovingBridge:
        def __init__(self):
            self.t = 100
        def pause(self): pass
        def loaded_build(self): return "b1"
        def read_tick(self):
            self.t += 5
            return self.t
        def scene_fingerprint(self): return "fp1"
        def site_census(self):
            import site_watch as SW
            return SW.quiet_fixture(tick=self.t)
        def capture(self, name): return os.path.join(_TMP, name + ".png")
        def state_read(self, name): return {"ok": True}

    class _Lock:
        def __init__(self): self.h = "rm-b1"
        def holder(self, g): return self.h
        def acquire_for_look(self, g, lid): self.h = lid
        def restore_builder(self, g, prev, lid): self.h = prev

    def live_runner(**kw):
        calls_b[0] += 1
        return {
            "session_id": "s-mv-%d" % calls_b[0],
            "verdict_obj": _pass_of(kw["packet"]),
            "usage": {"input_tokens": 3000, "output_tokens": 500, "cache_read_input_tokens": 0,
                      "cache_creation_input_tokens": 0},
            "modelUsage": {"claude-opus-5-5": {"inputTokens": 3000, "outputTokens": 500}},
        }

    out_b = JB.run_look(
        repo, {"mod": MOD, "kind": "live_game", "sha": sha, "game": "ArchBig"}, tempfile.mkdtemp(dir=_TMP), ["BAR1"],
        "roles/code_review.md", {"BAR1": "works"},
        live_runner, bridge=_MovingBridge(), game_lock=_Lock(),
        scene_contract={"captures": [], "state_reads": []}, deployed_build="b1",
        card="in_game", spend_ledger=ledger_b,
    )
    a_ok = (calls_a[0] == 2 and out_a.get("void") and out_a.get("attempts") == 2
            and len(ledger_a) == 2 and all(e["card"] == "offline_build" and e["tokens"] > 0 for e in ledger_a)
            and "NEEDS CONDUCTOR" in str(out_a.get("needs_conductor") or ""))
    b_ok = (calls_b[0] == 2 and out_b.get("void") and out_b.get("attempts") == 2
            and len(ledger_b) == 2 and all(e["card"] == "in_game" and e["tokens"] > 0 for e in ledger_b)
            and "NEEDS CONDUCTOR" in str(out_b.get("needs_conductor") or ""))
    return ok(a_ok and b_ok,
              "a-look-taken-again-for-our-fault-counts-and-stops-at-two: blindness fault and moved tick each "
              "count both looks' tokens on card, stop at 2 with NEEDS CONDUCTOR, never send 3rd "
              "(a_calls=%d ledger_a=%d; b_calls=%d ledger_b=%d)"
              % (calls_a[0], len(ledger_a), calls_b[0], len(ledger_b)))


# ---- Ticket 6: Over-measure for looks, his walk pass, and reloaded segments ----------------------------------------
def t_a_look_with_an_untouched_passed_line_item_is_over():
    import overmeasure as OM
    raised, needs = [], []
    st, rd = {}, {}
    looks = [{
        "look_id": "LOOK-1",
        "commit": "b" * 40,
        "scope": ["BAR_TOUCHED", "BAR_UNTOUCHED"],
        "prior_passes": {
            "BAR_TOUCHED": {"verdict": "PASS", "commit": "a" * 40},
            "BAR_UNTOUCHED": {"verdict": "PASS", "commit": "a" * 40},
        },
        "relate": lambda passed: {li: ("touched" if li == "BAR_TOUCHED" else "untouched") for li in passed},
    }]
    OM.observe_looks_and_reloads(
        st, MOD, "0.3.0", looks, [], now=2000, rd=rd,
        fx={"raise": lambda kind, text: (raised.append((kind, OM.FIXED[kind][0], text)) or (True, "filed")),
            "need": lambda msg, now: needs.append(msg)},
    )
    # Control: look with ONLY touched item files nothing
    raised_ok = []
    OM.observe_looks_and_reloads(
        {}, MOD, "0.3.0",
        [{"look_id": "LOOK-2", "commit": "b" * 40, "scope": ["BAR_TOUCHED"],
          "prior_passes": {"BAR_TOUCHED": {"verdict": "PASS", "commit": "a" * 40}},
          "relate": lambda passed: {"BAR_TOUCHED": "touched"}}],
        [], now=2000, rd={},
        fx={"raise": lambda kind, text: (raised_ok.append(kind) or (True, "filed")), "need": lambda m, n: None},
    )
    # Voided prior pass, empty verdict, or missing relate must NOT raise over-measure
    raised_void, rd_void = [], {}
    OM.observe_looks_and_reloads(
        {}, MOD, "0.3.0",
        [{"look_id": "LOOK-VOID", "commit": "b" * 40, "scope": ["BAR_VOID", "BAR_EMPTY"],
          "prior_passes": {
              "BAR_VOID": {"verdict": "PASS", "void": True, "commit": "a" * 40},
              "BAR_EMPTY": {"verdict": "", "commit": "a" * 40},
          },
          "relate": lambda passed: {li: "untouched" for li in passed}},
         {"look_id": "LOOK-NOREL", "commit": "b" * 40, "scope": ["BAR_VOID"],
          "prior_passes": {"BAR_VOID": {"verdict": "PASS", "commit": "a" * 40}}}],
        [], now=2000, rd=rd_void,
        fx={"raise": lambda kind, text: (raised_void.append(kind) or (True, "filed")), "need": lambda m, n: None},
    )
    return ok(len(raised) == 1 and raised[0][0] == "look" and raised[0][1] == OM.FIXED["look"][0]
              and "BAR_UNTOUCHED" in raised[0][2] and "BAR_TOUCHED" not in raised[0][2]
              and len(needs) == 1 and not raised_ok and not raised_void
              and bool((rd_void.get("overmeasure") or {}).get("unmeasured")),
              "a-look-with-an-untouched-passed-line-item-is-over: untouched passed item in look scope files "
              "fixed ticket %s; touched-only, voided, empty verdict and missing relate file nothing "
              "(raised=%s; raised_void=%s)" % (OM.FIXED["look"][0], raised, raised_void))


def t_his_walk_pass_counts_as_the_earlier_pass():
    import overmeasure as OM
    raised, needs = [], []
    st, rd = {}, {}
    looks = [{
        "look_id": "LOOK-WALK-1",
        "commit": "c" * 40,
        "scope": ["BAR_WALKED", "BAR_NEW"],
        "prior_passes": {},
        "walk_passes": {"BAR_WALKED": {"verdict": "PASS", "version": "0.2.0", "commit": "a" * 40}},
        "relate": lambda passed: {li: "untouched" for li in passed},
    }]
    OM.observe_looks_and_reloads(
        st, MOD, "0.3.0", looks, [], now=2100, rd=rd,
        fx={"raise": lambda kind, text: (raised.append((kind, OM.FIXED[kind][0], text)) or (True, "filed")),
            "need": lambda msg, now: needs.append(msg)},
    )
    # A newer REFUSE in prior_passes supersedes the older walk PASS: re-looking at the refused bar is owed, not OVER
    raised_ref = []
    OM.observe_looks_and_reloads(
        {}, MOD, "0.3.0",
        [{"look_id": "LOOK-WALK-REFUSED", "commit": "c" * 40, "scope": ["BAR_WALKED"],
          "prior_passes": {"BAR_WALKED": {"verdict": "REFUSE", "commit": "b" * 40}},
          "walk_passes": {"BAR_WALKED": {"verdict": "PASS", "version": "0.2.0", "commit": "a" * 40}},
          "relate": lambda passed: {li: "untouched" for li in passed}}],
        [], now=2100, rd={},
        fx={"raise": lambda kind, text: (raised_ref.append(kind) or (True, "filed")), "need": lambda m, n: None},
    )
    return ok(len(raised) == 1 and raised[0][0] == "look" and raised[0][1] == OM.FIXED["look"][0]
              and "BAR_WALKED" in raised[0][2] and "BAR_NEW" not in raised[0][2] and len(needs) == 1
              and not raised_ref,
              "his-walk-pass-counts-as-the-earlier-pass: bar passed by his walk of last version and untouched "
              "since files fixed over-measure ticket when scoped into a look; newer REFUSE supersedes walk pass "
              "(raised=%s; raised_ref=%s)" % (raised, raised_ref))


def t_a_check_run_again_only_for_a_new_session_is_over():
    import overmeasure as OM
    tests = {
        "CHK_A": {"kind": "live", "stage": "6"},
        "CHK_B": {"kind": "live", "stage": "6"},
    }
    prev_rows = [
        {"test": "CHK_A", "verdict": "PASS", "outcome": "SUCCESS", "site_checked": True, "mod_sha": "a" * 40},
        {"test": "CHK_B", "verdict": "PASS", "outcome": "SUCCESS", "site_checked": True, "mod_sha": "a" * 40},
    ]
    # Segment 2 after reload re-runs CHK_A (untouched!) and CHK_B (touched)
    seg2_rows = [
        {"test": "CHK_A", "verdict": "PASS", "outcome": "SUCCESS", "site_checked": True, "mod_sha": "b" * 40},
        {"test": "CHK_B", "verdict": "PASS", "outcome": "SUCCESS", "site_checked": True, "mod_sha": "b" * 40},
    ]
    raised, needs = [], []
    st, rd = {}, {}
    OM.observe_looks_and_reloads(
        st, MOD, "0.3.0", [],
        [{"segment_id": "seg-2", "rows": seg2_rows, "prev_rows": prev_rows, "tests": tests,
          "relate": lambda passed: {t: ("untouched" if t == "CHK_A" else "touched") for t in passed}}],
        now=2200, rd=rd,
        fx={"raise": lambda kind, text: (raised.append((kind, OM.FIXED[kind][0], text)) or (True, "filed")),
            "need": lambda msg, now: needs.append(msg)},
    )
    # Control: segment 2 runs ONLY touched CHK_B -> files nothing
    raised_ok = []
    OM.observe_looks_and_reloads(
        {}, MOD, "0.3.0", [],
        [{"segment_id": "seg-2-ok", "rows": [seg2_rows[1]], "prev_rows": prev_rows, "tests": tests,
          "relate": lambda passed: {"CHK_B": "touched"}}],
        now=2200, rd={},
        fx={"raise": lambda kind, text: (raised_ok.append(kind) or (True, "filed")), "need": lambda m, n: None},
    )
    return ok(len(raised) == 1 and raised[0][0] == "reload" and raised[0][1] == OM.FIXED["reload"][0]
              and "CHK_A" in raised[0][2] and "CHK_B" not in raised[0][2]
              and len(needs) == 1 and not raised_ok,
              "a-check-run-again-only-for-a-new-session-is-over: untouched check re-run after reload files "
              "fixed ticket %s; touched-only reload files nothing (raised=%s)" % (OM.FIXED["reload"][0], raised))


def t_launchers_wait_for_the_report_card_switch():
    import detached_helper as DH
    import dispatcher as DP
    import left_open_continue as LOC
    import red_dispatch as RD
    import role_launch as RL

    item = "SELFTEST_FIX_FLOWWORKS_STOCK_ELFQ_JHJJ"
    mod = "FlowWorks"
    scope = "mod:" + mod
    test = "src/RimMandrake/FlowWorks/selftest_flowworks_stock.py"
    name = "launchers wait for the report card switch"
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
        "RM_CONTROL_DB": os.path.join(tmp, "control.db"), "RM_DISPATCHER_STATE": tmp,
        "RM_MATURATION_DISPATCH_DIR": os.path.join(tmp, "maturation"),
        "RM_RUN_VOIDS_FILE": os.path.join(tmp, "voids.jsonl"),
    }):
        _CONTROL.init(os.environ["RM_CONTROL_DB"])
        _CONTROL.switch(scope, True, "FlowWorks waits", now=NOW)
        role = {"name": "Operations", "enabled": True, "instructions": "src/RimMandrake/rimflow/roles/operations.md",
                "seat": "BENCH", "clone": tmp, "model": "sonnet", "ledger_item": "OPS_TEST", "off_file": "unused",
                "runs_local": [], "alarm_runs": True, "alarm_run_gap_s": 600, "run_max_s": 1800,
                "run_token_cap": 60000}
        schedule = {"roles": [role], "ledger_notes": True}
        alarm = {"state": "OPEN", "item": item, "title": "nightly red", "noted": [test]}
        role_state = {"alarms": {}}
        red_state = {}
        facts = {"reds": RD.red_alarms({"NIGHTLY_RED:testing.red_test": alarm}),
                 "items": {item: {"state": "ready"}}, "mods": [mod], "mod_runs": {}, "runs": {}}
        red_cfg = {"enabled": True, "sonnet_cap_usd": 50, "opus_cap_usd": 50}
        rec = {"unit": "rm-previous-red", "item": item, "seat": "BENCH", "model": "sonnet", "state": tmp,
               "result": "success (exited 0)", "status": "finished", "at": NOW - 100, "env": {},
               "continue_plan": {"act": "continue", "target": item, "n": 1, "why": "LEFT OPEN note"}}
        DH.write_record(rec, tmp)
        starts, notes, rings = [], [], []

        def note(iid, words):
            notes.append((iid, words))
            return True, ""

        def start(lane, unit):
            starts.append((lane, unit))
            return 0, "started", unit

        def tick(now):
            rows, launches = RD.decide(red_cfg, red_state, facts, now)
            RD.execute(red_cfg, red_state, rows, launches, now, {}, {
                "launch": lambda *args: start("red", "rm-red"), "need": lambda *args: rings.append(args),
                "note": lambda iid, words: (0 if note(iid, words)[0] else 1, ""),
            })
            LOC.run(rec["unit"], now=now, root=tmp, reader=lambda i: {"state": "ready"},
                    launch_fn=lambda *args, **kw: start("continuation", "rm-continuation")[:2])
            status = {"at": DH.iso(now), "alarms": {"NIGHTLY_RED:testing.red_test": alarm},
                      "points": {"accounts.acct.runway": {"m": "MEASURED", "v": 2.0},
                                 "accounts.acct.week_left_pct": {"m": "MEASURED", "v": 40.0}}}
            acts = []
            RL.decide_roles(schedule, role_state, {"ops": lambda: status, "account": lambda: "acct",
                                                  "off": lambda p: None}, now,
                            lambda **a: acts.append(dict(a, at=DH.iso(now))), busy=set())
            DP.execute(acts, schedule, role_state, tmp, True, now,
                       fx={"note": note, "lock": tempfile.TemporaryFile,
                           "off": lambda p: None, "paused": lambda: None,
                           "role_launch": lambda role, unit, *args: (start("alarm", unit)[0] == 0, "started", {}),
                           "conductor_log": lambda *args: rings.append(args)})

        # Every process reads the same temporary store and writes only through fixture effects.
        with patch.object(LOC, "account_end_wait", return_value=None), patch.object(
                RC, "_write_switch_note", side_effect=note, create=True):
            tick(NOW)
            live = [u for lane, u in starts if lane in ("red", "continuation")]
            fx = Fx()
            stop_fx = dict(fx.fx(), pipe_off=MD.cards_fx({}, {}, {}, None, None)["pipe_off"])
            RC.observe(cfg(), {}, {mod: {"live_units": live}}, [], {}, NOW, {}, stop_fx)
            ok(not starts and not fx.orders, "%s: OFF launchers=%s, ensuing report-card stops=%s" %
               (name, [lane for lane, _ in starts], fx.orders))
            ok(len(notes) == 1 and notes[0][0] == item and scope in notes[0][1]
               and "./pipe on mod:FlowWorks" in notes[0][1] and not rings,
               "%s: OFF notes=%d, hand rings=%d" % (name, len(notes), len(rings)))
            before = list(notes)
            tick(NOW + 1)
            ok(notes == before and not rings, "%s: next tick adds %d notes" % (name, len(notes) - len(before)))
            _CONTROL.switch(scope, False, "fixture lifts the switch", now=NOW + 2)
            starts.clear()
            tick(NOW + 2)
            ok(sorted(lane for lane, _ in starts) == ["alarm", "continuation", "red"],
               "%s: ON launches=%s" % (name, sorted(lane for lane, _ in starts)))


def t_a_report_card_stop_spends_no_red_trial():
    import detached_helper as DH
    import red_dispatch as RD

    item = "SELFTEST_FIX_FLOWWORKS_STOCK_ELFQ_JHJJ"
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
        "RM_CONTROL_DB": os.path.join(tmp, "control.db"), "RM_DISPATCHER_STATE": tmp,
        "RM_MATURATION_DISPATCH_DIR": os.path.join(tmp, "maturation"),
        "RM_RUN_VOIDS_FILE": os.path.join(tmp, "voids.jsonl"),
    }):
        _CONTROL.init(os.environ["RM_CONTROL_DB"])
        units = ["rm-stopped-red", "rm-ordinary-red"]
        records = [{"unit": u, "item": item, "status": "finished", "result": "success (exited 0)"} for u in units]
        # A detached launch recorded its item, as in the incident, and the mod switch reached it only after launch.
        admitted = _CONTROL.admit({"family": "detached", "unit": units[0], "item": item})
        _CONTROL.condition(admitted["run"])
        _CONTROL.switch("mod:FlowWorks", True, "FlowWorks waits")
        RC.order_run(units[:1], "report card stop: pipe off", scope="mod:FlowWorks")
        _CONTROL.hook(unit=units[0])
        _CONTROL.ended(admitted["run"], "success/exited/0")
        with patch.object(DH, "all_records", return_value=records), patch.object(DH, "live_status", return_value="finished"):
            classified = RD.detached_runs({item})[item]
        system = classified.get("system", {})
        ok(set(classified["ended"]) == set(units) and set(system) == {units[0]}
           and system[units[0]].startswith("STOPPED"),
           "a report card stop spends no red trial: %s" % classified)

        _CONTROL.switch("mod:FlowWorks", False, "fixture lifts the switch")
        facts = {"reds": [{"item": item, "tests": [], "due": None}],
                 "items": {item: {"state": "ready"}}, "runs": {item: classified}}
        for unit, expected in zip(units, ("system_wait", "stopped")):
            trial = {"unit": unit, "at": NOW - 60, "night": RD.night_of(NOW), "model": "sonnet"}
            state = {"items": {item: {"attempts": [trial]}}}
            rows, launches = RD.decide({"enabled": True}, state, facts, NOW)
            ok(rows[0]["decision"] == expected and not launches,
               "%s: expected %s, got %s" % (unit, expected, rows[0]))


def t_only_rejects_unknown_test_names():
    unknown = "t_a_stopped_look_is_read_by_its_caus"
    known = "t_a_stopped_look_is_read_by_its_cause"
    for selection in (unknown, f"{known},{unknown}"):
        result = subprocess.run([sys.executable, os.path.abspath(__file__), "--only", selection],
                                capture_output=True, text=True)
        ok(result.returncode != 0 and unknown in result.stderr and not result.stdout,
           "unknown --only selection %r is rejected before running tests (exit=%s, stdout=%r, stderr=%r)"
           % (selection, result.returncode, result.stdout, result.stderr))


# ---- a look that ends with a flawed bar text (design/specs/2026-12-01-stages-are-report-cards/boundary.md §A look that
# ends with a flawed bar text) ------------------------------------------------------------------------------------------

WM_UNIT = "rm-card-look-wreckedmachines-1-9afc6745f194"     # WreckedMachines 0.1.0, its loop ended circle 2026-12-12 00:06:59Z
WM_LAUNCH = "2026-12-11T22:00:00Z"                          # before its first sealed row (22:48:14Z)


# The WreckedMachines verdicts file as these tests read it, from git: the live file grows with every look, and a test
# that read it would turn on whatever a builder last wrote there (2026-12-15: a cut and torn live copy turned three of
# these tests red, and a publish of that file alone selected this whole selftest).
WM_VERDICTS_SHA = "d1d45c75ed87b7caeb87c1dbef50c46fcf0c3bd2"


def _wm_rows():
    """-> (look_ends, look_rows) of the WreckedMachines look WM_UNIT, read from its recorded verdicts file at
    WM_VERDICTS_SHA (the unit's rows as they were written; the live file is never read)."""
    r = subprocess.run(["git", "-C", os.path.join(HERE, "..", "..", ".."), "show",
                        WM_VERDICTS_SHA + ":design/concepts/WreckedMachines/version/judge_looks/verdicts.jsonl"],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode != 0:
        raise RuntimeError("the pinned WreckedMachines verdicts could not be read: " + r.stderr.strip())
    ends, rows = [], []
    for ln in r.stdout.splitlines():
        rec = json.loads(ln)
        if rec.get("unit") != WM_UNIT:
            continue
        if rec.get("kind") == "judge_loop" and rec.get("look_kind") == "blind_round":
            ends.append(rec)
        elif rec.get("sealed") and rec.get("kind") == "blind_round":
            rows.append(rec)
    return ends, rows


def _btr_entry(**kw):
    return dict({"cycle": 1, "visit_id": "0.3.0#1", "at": MD._ts(WM_LAUNCH), "program_look": True, "unit": WM_UNIT,
                 "cap_tokens": 1_000_000}, **kw)


def _btr_decide(entry, look_ends=(), look_rows=(), repairs=(), live=(), execute=None, killed=None):
    """decide (and, when `execute` is a dict of fakes, execute) one tick for MOD at the blind card with one card look
    `entry` booked. -> (row, launches, st)."""
    st = {"mods": {MOD: {"blind_auto": [dict(entry)]}}}
    cal = {"status": {f: "CALIBRATED" for f in MD.LOOK_CAL_FAMILIES}, "key": "blind_round:k1,code_fix:k2",
           "book": None, "result": None, "live": False, "landed": None}
    f = blind_facts(live_units=list(live), look_ends=list(look_ends), look_rows=list(look_rows), fix_look_rows=[],
                    look_cal=cal, blind_runs=[], text_repairs=list(repairs), killed=dict(killed or {}))
    c = cfg(steward_cap_tokens=2_000_000)
    rows, launches = MD.decide(c, st, {MOD: f}, NOW)
    if execute is not None and MOD in launches:
        MD.execute(_TMP, c, st, rows, launches, NOW, execute)
    return rows[0], list(launches), st


def _btr_fakes(filed, briefs):
    return {"known": lambda: set(),
            "file": lambda name, title, why, **kw: (filed.append((name, title, why)) or (True, "filed %s" % name)),
            "launch_brief": lambda item, text, model, cap, seat="BENCH", **kw: (
                briefs.append((item, text, model, cap, kw.get("env"))) or (0, "DETACHED rm-detached-btr-1",
                                                                          "rm-detached-btr-1"))}


def t_a_look_that_ends_bar_flawed_starts_one_bar_text_repair():
    """WreckedMachines 0.1.0, 2026-12-12 00:06:59Z: the loop of look rm-card-look-wreckedmachines-1-9afc6745f194 ended
    circle on inv_smelter_line classed BAR FLAWED and no_setting_named read flawed by the neutral fixer, and the tick
    stopped the mod until the Conductor restated the text by hand (cad15ef1bcde) and cleared it. Replayed from the
    recorded rows: the tick starts one bar-text repair run, and after its record a fresh look on HEAD, no hand clear."""
    ends, rows = _wm_rows()
    filed, briefs = [], []
    first, la1, st = _btr_decide(_btr_entry(), ends, rows, execute=_btr_fakes(filed, briefs))
    want = ["inv_smelter_line", "no_setting_named"]
    plan = first.get("bar_text_repair") or {}
    booked = (st["mods"][MOD]["blind_auto"][0].get("text_repair") or {})
    brief = briefs[0][1] if briefs else ""
    end_at = ends[-1]["at"] if ends else None
    # the run is live: the mod waits on it; it ended with no record: the Conductor reads it
    entry2 = _btr_entry(text_repair={"unit": "rm-detached-btr-1", "item": "X", "at": NOW - 900, "end_at": end_at,
                                     "bars": want})
    live, la_live, _ = _btr_decide(entry2, ends, rows, live=["rm-detached-btr-1"])
    norec, la_norec, _ = _btr_decide(entry2, ends, rows)
    entry_failed = _btr_entry(text_repair={"unit": None, "item": "X", "at": NOW - 900, "end_at": end_at,
                                           "bars": want, "failed": "no free clone"})
    failed, la_failed, _ = _btr_decide(entry_failed, ends, rows)
    killed, la_killed, _ = _btr_decide(entry2, ends, rows, killed={"rm-detached-btr-1": {"why": "account switch"}})
    # its record is on the tree: a fresh look on HEAD, no try spent, the repaired bars carried on the new entry
    rec = {"kind": "bar_text_repair", "mod": MOD, "look_unit": WM_UNIT, "end_at": end_at, "at": "2026-12-12T00:40:00Z",
           "bars": [{"bar": "inv_smelter_line", "outcome": "restated", "old": "the one factory machine treated",
                     "new": "the first of the treated machines", "old_source": "record.json",
                     "new_source": "OWNER:1795761534460592124"},
                    {"bar": "no_setting_named", "outcome": "unchanged", "why": "its meant and range answer the doubts"}]}
    fresh, la_fresh, _ = _btr_decide(entry2, ends, rows, repairs=[rec])
    new_entry = MD.card_look_entry(fresh, NOW, "rm-card-look-testmod-1-bbbbbbbbbbbb") if fresh.get("retry_of") else {}
    # the same route for a look whose first verdict was BAR FLAWED (no loop record: its sealed row alone)
    solo = {"sealed": True, "kind": "blind_round", "verdict": "BAR FLAWED", "starts_fix": False,
            "calibration_status": "CALIBRATED", "look_id": "LOOK-TestMod-blind_round-1-aaaaaa", "unit": WM_UNIT,
            "at": "2026-12-11T23:00:00Z", "refusals": [], "could_not_look": [], "later_stage": [],
            "bar_flawed": [{"clause": "B1", "criterion_verdict": "flawed", "why": "B1 says one machine; B4 says 18"}]}
    one, la_one, _ = _btr_decide(_btr_entry(), (), [solo])
    checks = [
        ("the recorded end plans one bar-text repair run, not a stop", first.get("decision") == "launched"
         and la1 == [MOD] and sorted(plan.get("bars") or []) == want and not first.get("retry_of")),
        ("one item filed and one run started on it, placed on the mod", len(filed) == 1 and len(briefs) == 1
         and filed[0][0].startswith("RIMMANDRAKE_RESTATE_") and briefs[0][0] == filed[0][0]
         and (briefs[0][4] or {}).get("RM_CONTROL_MOD") == MOD),
        ("the run is booked on the look's entry", booked.get("unit") == "rm-detached-btr-1"
         and booked.get("end_at") == end_at and sorted(booked.get("bars") or []) == want),
        ("the brief names each bar, its reason, the record command and no check change",
         all(b in brief for b in want) and "bar_text_repair.py record" in brief and "owner_rulings.py --grep" in brief
         and "no check" in brief.lower() and WM_UNIT in brief and "inert, no comps" in brief),
        ("a live repair run holds the mod", live.get("decision") == "live" and not la_live),
        ("a repair run that ended with no record stops for the Conductor", norec.get("decision") == "stopped"
         and "rm-detached-btr-1" in (norec.get("why") or "") and "no record" in (norec.get("why") or "")
         and not la_norec),
        ("a repair run that did not start stops for the Conductor naming its failure",
         failed.get("decision") == "stopped" and "did not start" in (failed.get("why") or "")
         and "no free clone" in (failed.get("why") or "") and not la_failed),
        ("a repair run killed by a system failure is started again", killed.get("decision") == "launch"
         and la_killed == [MOD] and sorted((killed.get("bar_text_repair") or {}).get("bars") or []) == want),
        ("with its record on the tree, a fresh look on HEAD launches", fresh.get("decision") == "launch"
         and la_fresh == [MOD] and (fresh.get("retry_of") or {}).get("unit") == WM_UNIT
         and fresh.get("retry_kind") == "stopped" and not fresh.get("bar_text_repair")),
        ("the fresh look spends no try and carries the repaired bars", not new_entry.get("stopped_before")
         and sorted(new_entry.get("text_repaired") or []) == want),
        ("a first verdict BAR FLAWED with no loop takes the same route", one.get("decision") == "launch"
         and la_one == [MOD] and (one.get("bar_text_repair") or {}).get("bars") == ["B1"]),
    ]
    bad = [name for name, good in checks if not good]
    return ok(not bad, "a-look-that-ends-bar-flawed-starts-one-bar-text-repair: replay of WreckedMachines %s: one "
              "repair run, then a fresh look on HEAD with no hand clear (failed: %s; %s)" % (
                  WM_UNIT, bad, [(r.get("decision"), str(r.get("why"))[:160]) for r in (first, live, norec, fresh, one)]))


def t_two_texts_of_the_user_that_differ_wait_for_his_choice():
    ends, rows = _wm_rows()
    end_at = ends[-1]["at"]
    rec = {"kind": "bar_text_repair", "mod": MOD, "look_unit": WM_UNIT, "end_at": end_at, "at": "2026-12-12T00:40:00Z",
           "bars": [{"bar": "inv_smelter_line", "outcome": "his_choice",
                     "old": "the smelter alone is treated", "old_source": "OWNER:1795755673273656447",
                     "new": "all 18 machines are treated", "new_source": "OWNER:1795761534460592124",
                     "why": "the first card treats one machine, the later card eighteen"},
                    {"bar": "no_setting_named", "outcome": "unchanged", "why": "its meant answers the doubts"}]}
    entry = _btr_entry(text_repair={"unit": "rm-detached-btr-1", "item": "X", "at": NOW - 900, "end_at": end_at,
                                    "bars": ["inv_smelter_line", "no_setting_named"]})
    row, la, _ = _btr_decide(entry, ends, rows, repairs=[rec])
    why = row.get("why") or ""
    return ok(row.get("decision") == "owner" and not la and "the smelter alone is treated" in why
              and "all 18 machines are treated" in why and "OWNER:1795755673273656447" in why
              and "OWNER:1795761534460592124" in why and "chooses" in why and not row.get("retry_of"),
              "two-texts-of-the-user-that-differ-wait-for-his-choice: the mod waits in the class owner on a line that "
              "names both texts and their sources (%s: %s)" % (row.get("decision"), why[:300]))


def t_a_bar_flawed_again_after_its_repair_stops_for_the_conductor():
    ends, rows = _wm_rows()
    again, la, _ = _btr_decide(_btr_entry(text_repaired=["inv_smelter_line"]), ends, rows)
    # a flawed text on a bar that no repair read gets its own run
    other, la_other, _ = _btr_decide(_btr_entry(text_repaired=["inv_more_factory_machines"]), ends, rows)
    return ok(again.get("decision") == "stopped" and not la and not again.get("bar_text_repair")
              and "inv_smelter_line" in (again.get("why") or "") and "again" in (again.get("why") or "")
              and other.get("decision") == "launch" and la_other == [MOD],
              "a-bar-flawed-again-after-its-repair-stops-for-the-conductor: a second flawed text on a repaired bar "
              "stops for the Conductor, no second repair (%s: %s; other bar: %s)" % (
                  again.get("decision"), str(again.get("why"))[:200], other.get("decision")))


def t_a_look_end_with_another_stop_takes_no_bar_text_repair():
    base = {"kind": "judge_loop", "look_kind": "blind_round", "mod": MOD, "cause": "circle",
            "at": "2026-12-12T00:06:59Z", "unit": WM_UNIT, "commit": "c" * 40, "looks": ["LOOK-1"], "repairs": []}
    flawed = "TestMod: bar B1 classed BAR FLAWED (criteria repair route): B1 says one machine; B4 says 18"
    cases = {
        "could not look": {"B1": flawed, "B2": "COULD NOT LOOK: room lacks required input"},
        "a refusal's circle": {"B1": flawed, "B2": "TestMod: fault key ('B2', 'x', 'wrong') returned on B2 after an "
                                                   "earlier fix claimed to repair it"},
        "polish": {"B1": flawed, "B2": "recorded as polish (no concrete case)"},
    }
    out = {}
    for name, stopped in cases.items():
        end = dict(base, stopped=stopped, needs_conductor=list(stopped.values()))
        row, la, _ = _btr_decide(_btr_entry(), [end], [])
        out[name] = (row.get("decision"), bool(row.get("bar_text_repair")), la)
    real = dict(base, cause="real_stop", why="the repair must publish from its assigned clone")
    row, la, _ = _btr_decide(_btr_entry(stopped_before=["a", "b", "c"]), [real], [])
    out["real stop"] = (row.get("decision"), bool(row.get("bar_text_repair")), la)
    cnl = {"sealed": True, "kind": "blind_round", "verdict": "COULD NOT LOOK", "starts_fix": False,
           "calibration_status": "CALIBRATED", "look_id": "LOOK-TestMod-blind_round-1-bbbbbb", "unit": WM_UNIT,
           "at": "2026-12-11T23:00:00Z", "refusals": [], "later_stage": [],
           "could_not_look": [{"clause": "B2", "why": "the room lacks Defs/"}],
           "bar_flawed": [{"clause": "B1", "criterion_verdict": "flawed", "why": "stale"}]}
    row, la, _ = _btr_decide(_btr_entry(), [], [cnl])
    out["a first verdict COULD NOT LOOK"] = (row.get("decision"), bool(row.get("bar_text_repair")), la)
    bad = [k for k, v in out.items() if v != ("stopped", False, [])]
    return ok(not bad, "a-look-end-with-another-stop-takes-no-bar-text-repair: an end with any other stop beside its "
              "flawed texts stops as before (failed: %s; %s)" % (bad, out))


def t_a_bar_text_repair_record_refuses_a_changed_check_or_mod_file():
    import bar_text_repair as BTR
    root = tempfile.mkdtemp(prefix="btr_record_", dir=_TMP)
    concept = os.path.join(root, "design", "concepts", MOD)
    os.makedirs(os.path.join(concept, "version", "judge_looks"))
    os.makedirs(os.path.join(root, "src", "M"))
    table = {"bars": [{"id": "B1", "text": "one machine"}],
             "tests": {"T1": {"id": "T1", "bar": "B1", "command": "python3 t1.py", "runs_today": {"rc": 0}}}}
    files = {"record.json": json.dumps({"inventory": [{"id": "B1", "what": "one machine"}]}),
             "journal.md": "# journal\n", "version/test_table.json": json.dumps(table, indent=1),
             "version/bars.md": "| x | y |\n",
             "version/judge_looks/verdicts.jsonl": json.dumps({"kind": "judge_loop", "unit": WM_UNIT}) + "\n"}
    for rel, text in files.items():
        with open(os.path.join(concept, rel), "w") as fh:
            fh.write(text)
    with open(os.path.join(root, "src", "M", "Mod.cs"), "w") as fh:
        fh.write("class A {}\n")
    for cmd in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"], ["add", "-A"],
                ["commit", "-qm", "base"]):
        subprocess.run(["git", "-C", root] + cmd, check=True, capture_output=True)
    good = [{"bar": "B1", "outcome": "restated", "old": "one machine", "new": "eighteen machines",
             "old_source": "record.json", "new_source": "OWNER:1"}]
    written = []

    def attempt(bars, edits, stage_only=None):
        for rel, text in edits.items():
            with open(os.path.join(root, rel), "w") as fh:
                fh.write(text)
        if stage_only:
            git(root, "add", "--", stage_only)
            git(root, "restore", "--source=HEAD", "--worktree", "--", stage_only)
        try:
            row = BTR.record(root, MOD, WM_UNIT, "2026-12-12T00:06:59Z", bars, expect=["B1"])
            why = None
        except BTR.Refused as exc:
            row, why = None, str(exc)
        with open(os.path.join(concept, "version", "judge_looks", "verdicts.jsonl")) as fh:
            written.append([json.loads(ln) for ln in fh if ln.strip()])
        if stage_only:
            git(root, "restore", "--staged", "--", stage_only)
        subprocess.run(["git", "-C", root, "checkout", "-q", "--", "."], check=True, capture_output=True)
        return row, why

    rec = "design/concepts/%s/record.json" % MOD
    tt = "design/concepts/%s/version/test_table.json" % MOD
    new_text = json.dumps({"inventory": [{"id": "B1", "what": "eighteen machines"}]})
    src_row, src_why = attempt(good, {rec: new_text, "src/M/Mod.cs": "class B {}\n"})
    new_row, new_why = attempt(good, {rec: new_text, "src/M/NewCheck.py": "assert True\n"})
    os.remove(os.path.join(root, "src", "M", "NewCheck.py"))
    moved = json.loads(json.dumps(table))
    moved["tests"]["T1"]["command"] = "python3 t1.py --loose"
    chk_row, chk_why = attempt(good, {rec: new_text, tt: json.dumps(moved)})
    staged_row, staged_why = attempt(good, {rec: new_text, tt: json.dumps(moved)}, stage_only=tt)
    stamped = json.loads(json.dumps(table))
    stamped["tests"]["T1"]["runs_today"] = {"rc": 0, "at": "2026-12-12T00:29:08Z"}
    stamped["bars"][0]["text"] = "eighteen machines"
    no_old_row, no_old_why = attempt([dict(good[0], old="")], {rec: new_text})
    choice_row, choice_why = attempt([{"bar": "B1", "outcome": "his_choice", "old": "one", "new": "eighteen",
                                       "old_source": "OWNER:1"}], {})
    missing_row, missing_why = attempt([], {rec: new_text})
    ok_row, ok_why = attempt(good, {rec: new_text, tt: json.dumps(stamped), "scratch.json": "[]"})
    with open(os.path.join(concept, "version", "judge_looks", "verdicts.jsonl"), "a") as fh:
        fh.write(json.dumps(ok_row, sort_keys=True) + "\n")
    read_back = BTR.records(root, MOD)
    bars_file = os.path.join(root, "bars_cli.json")
    with open(bars_file, "w") as fh:
        json.dump(good, fh)
    with open(os.path.join(root, "src", "M", "Mod.cs"), "w") as fh:
        fh.write("class C {}\n")
    cli_bad_rc = BTR.main(["record", MOD, "--look-unit", WM_UNIT, "--end-at", "2026-12-12T00:06:59Z",
                           "--expect", "B1", "--bars-file", bars_file, "--root", root])
    subprocess.run(["git", "-C", root, "checkout", "-q", "--", "."], check=True, capture_output=True)
    with open(os.path.join(root, rec), "w") as fh:
        fh.write(new_text)
    cli_ok_rc = BTR.main(["record", MOD, "--look-unit", WM_UNIT, "--end-at", "2026-12-12T00:06:59Z",
                          "--expect", "B1", "--bars-file", bars_file, "--root", root])
    cli_recs = BTR.records(root, MOD)
    checks = [
        ("a changed mod file is refused by its path", src_row is None and "src/M/Mod.cs" in (src_why or "")),
        ("a new file under src/ is refused by its path", new_row is None and "src/M/NewCheck.py" in (new_why or "")),
        ("a changed check is refused by its id", chk_row is None and "T1" in (chk_why or "")),
        ("a staged-only check change is refused by its id", staged_row is None and "T1" in (staged_why or "")),
        ("a restated bar with no old text is refused", no_old_row is None and "old" in (no_old_why or "")),
        ("a choice for the user needs both sources", choice_row is None and "new_source" in (choice_why or "")),
        ("an expected bar with no outcome is refused", missing_row is None and "B1" in (missing_why or "")),
        ("text, a run stamp and a bar's table text are taken", ok_row is not None and ok_why is None),
        ("only the taken record is written", [len(w) for w in written] == [1, 1, 1, 1, 1, 1, 1, 2]
         and written[-1][-1].get("kind") == "bar_text_repair" and written[-1][-1].get("look_unit") == WM_UNIT
         and written[-1][-1]["bars"][0]["outcome"] == "restated"
         and sorted(written[-1][-1]["paths"]) == sorted([rec, tt])),
        ("records() reads back only bar_text_repair rows and CLI record obeys the same refusal/write rules",
         len(read_back) == 1 and read_back[0].get("look_unit") == WM_UNIT and cli_bad_rc == 1 and cli_ok_rc == 0
         and len(cli_recs) == 1 and cli_recs[0].get("look_unit") == WM_UNIT),
    ]
    bad = [name for name, good_ in checks if not good_]
    return ok(not bad, "a-bar-text-repair-record-refuses-a-changed-check-or-mod-file (failed: %s; %s)" % (
        bad, [src_why, chk_why, staged_why, no_old_why, choice_why, missing_why, ok_why]))


def t_a_wait_for_a_game_is_the_games_own_queue():
    """`wait --for game` read the games FREE and said "take it by name now": the run then raced every other poller for a
    game that was free for a moment. A free game is claimed through `game_lock.py wait`, first come first served
    (design/specs/2026-12-14-queued-game-wait/boundary.md); this command no longer offers it."""
    import contextlib
    import io
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            RC.main(["wait", "--for", "game", "--max-s", "0"])
        code = None
    except SystemExit as e:
        code = e.code
    ok(code == 2, "a wait for a game by report_cards is refused: the one wait for a held game is game_lock.py wait (exit %s)" % code)


def t_selftest_isolates_refusal_store():
    """selftest_report_cards writes refusal_contract rows only under its own temp root, never the live store."""
    real = os.path.realpath(RCON.REAL_DIR)
    got = os.path.realpath(RCON.state_dir())
    tmp = os.path.realpath(_TMP)
    env_dir = os.environ.get("RM_REFUSAL_DIR") or ""
    ops_dir = os.environ.get("RM_OPS_WATCH_DIR") or ""
    isolated = (bool(env_dir) and bool(ops_dir)
                and got.startswith(tmp + os.sep) and got != real and not got.startswith(real + os.sep)
                and os.path.realpath(ops_dir).startswith(tmp + os.sep))
    return ok(isolated,
              "selftest-isolates-refusal-store: RM_REFUSAL_DIR and RM_OPS_WATCH_DIR stay under temp root "
              "(state_dir=%s, real=%s, env=%r, ops=%r)" % (got, real, env_dir, ops_dir))


def main(argv=None):
    import selftest_maturation as SM
    SM.stub_built()     # the cards' fixtures stand for a built mod; the mod-built cases: selftest_mod_built.py
    tests = [t_a_wait_for_a_game_is_the_games_own_queue, t_completion_of_ignores_backward_moves, t_split_spend_by_cards_precomputes_intervals, t_read_states_caches_git_diff_per_commit, t_states_with_rereads_and_live_gate_avoid_redundant_reads,
             t_the_offline_stage_check_holds_the_offline_card_and_the_live_gate, t_run_acts_reads_non_holder_writer, t_ordinary_ticks_read_no_acts, t_later_card_segments_use_acts_with_empty_refusals, t_a_design_pass_never_hides_pipe_off, t_only_rejects_unknown_test_names,
             t_an_id_only_repair_does_not_hold_the_blind_look,
             t_bar_source_aliases_build_the_room, t_bar_source_labels_are_not_files,
             t_launchers_wait_for_the_report_card_switch,
             t_a_blind_round_owes_only_the_round_scope,
             t_no_card_look_starts_under_an_uncalibrated_brief,
             t_the_calibration_unit_publishes_its_rows, t_the_calibration_unit_calibrates_the_brief_the_tick_reads,
             t_a_report_card_stop_spends_no_red_trial,
             t_a_bad_seal_does_not_hide_an_earlier_pass,
             t_live_wait_uses_only_actionable_orders,
             t_a_withdrawn_scope_does_not_cut_a_live_run,
             t_the_stop_follows_the_switch_that_issued_it,
             t_ticketless_judge_backstop_books_its_failed_launch,
             t_ticketless_judge_waits_for_certificate_rerun,
             t_prepared_role_resolves_its_room_and_concrete_model,
             t_a_fork_watchdog_measures_the_forks_session,
             t_a_readable_exit_does_not_wait_for_settle,
             t_live_judge_launch_seals_its_look,
             t_repaired_check_look_reads_the_two_published_runs,
             t_program_live_look_takes_the_picture_in_the_held_game,
             t_live_look_reads_every_thing_of_a_crowded_station,
             t_live_look_fingerprint_ignores_the_call_envelope,
             t_a_scene_contract_reads_things_and_earlier_states,
             t_a_scene_contract_reads_a_map_component_whole,
             t_a_screen_scene_is_pictured_by_the_games_screen_capture,
             t_a_screen_scene_with_ppc_is_shot_at_that_measured_zoom,
             t_live_look_refuses_stale_xml_and_accepts_the_loaded_commit,
             t_the_deployed_payload_of_a_homed_mod_is_read_home_by_home,
             t_live_builder_reloads_under_one_unit,
             t_publish_reads_the_judges_room_and_file_hold,
             t_live_stops_and_entry_holds,
             t_legacy_stage_path_still_advances,
             t_report_cards_use_the_delta_across_versions,
             t_a_complete_card_ends_no_run,
             t_a_program_completes_a_card,
             t_a_card_is_stamped_on_a_published_commit,
             t_an_unmet_reading_completes_nothing,
             t_a_completion_on_an_older_commit_counts_by_the_delta_only,
             t_one_builder_run_for_a_version,
             t_whole_version_build_launch_gets_all_owed_bars,
             t_a_judge_owed_and_not_asked_is_started,
             t_a_stopped_look_is_read_by_its_cause,
             t_a_clear_answers_the_stopped_look_it_read,
             t_a_failed_line_item_opens_its_cards,
             t_the_walk_brief_waits_for_the_other_cards,
             t_an_earlier_card_met_again_completes_in_a_later_stage,
             t_a_card_opened_again_after_its_completion_gets_a_new_try,
             t_a_hand_launched_builder_gets_its_judge_beside,
             t_a_refused_card_look_whose_loop_passed_is_looked_again,
             t_a_hold_reaches_a_live_run,
             t_a_passed_spend_line_reaches_a_live_run,
             t_a_live_builders_launch_cap_is_not_its_spend,
             t_a_run_that_does_not_take_the_order_is_cut,
             t_a_kill_gives_back_only_the_attempt_in_flight,
             t_the_rows_of_a_killed_run_stand,
             t_a_live_run_is_read_each_hour_and_not_ended,
             t_a_segment_is_judged_as_a_run_is_today,
             t_a_segment_that_crosses_stages_or_acts_is_not_a_rename,
             t_a_mod_stop_reaches_only_a_run_that_works_the_mod,
             t_a_design_pass_on_his_hold_leaves_a_text_run_alone,
             t_his_hold_ignores_a_mod_word_in_item_id,
             t_a_whole_job_placed_by_its_item_id_is_not_stopped,
             t_the_room_holds_only_its_allowed_list,
             t_the_room_holds_the_code_and_defs_of_the_source_tree,
             t_the_room_support_files_are_never_owed_and_a_cited_folder_means_its_judged_files,
             t_rooms_are_not_built_on_a_windows_drive_and_the_dry_room_has_no_support_tree,
             t_the_room_holds_the_shared_files_of_the_judged_commit,
             t_the_room_has_no_history,
             t_the_room_of_lane_one_holds_no_file_outside_its_list, t_the_room_holds_the_code_of_a_homed_mod,
             t_the_program_computes_the_scope,
             t_a_look_is_owed_only_for_the_delta,
             t_a_card_reads_a_look_for_each_owed_line_item,
             t_the_packet_holds_no_word_of_the_builder,
             t_a_look_packet_folds_large_rooms_under_a_size_guard,
             t_the_program_takes_the_evidence_of_a_live_look,
             t_the_look_holds_the_games_lock, t_a_live_look_cites_its_evidence_not_the_mod_tree,
             t_a_fault_class_outside_the_list_is_repaired_to_other,
             t_a_look_whose_tick_or_scene_moved_is_taken_again,
             t_a_look_on_a_build_that_the_game_has_not_loaded_is_refused,
             t_a_link_among_the_files_to_copy_is_refused,
             t_the_prepared_session_reads_only_its_list,
             t_a_prepared_session_that_holds_the_work_is_red,
             t_only_the_recorded_prepared_session_is_forked,
             t_a_session_that_was_given_a_packet_is_never_forked,
             t_a_fork_holds_nothing_of_an_earlier_fork,
             t_a_forks_spend_is_its_own,
             t_no_prepared_session_means_a_cold_start,
             t_the_judges_unit_gets_a_clean_environment,
             t_the_verdict_is_sealed_before_any_exchange,
             t_a_refusal_is_a_record_of_the_refusal_contract,
             t_a_refusal_still_malformed_after_the_reask_is_set_aside,
             t_a_clause_repeated_with_one_verdict_is_kept_once,
             t_a_clause_repeated_with_differing_verdicts_goes_back_to_the_judge,
             t_a_neutral_reader_with_no_verdict_is_asked_again,
             t_an_unread_neutral_read_does_not_stop_the_loop_and_is_asked_again,
             t_a_look_that_ended_on_a_wait_spends_no_trial,
             t_an_input_coverage_error_alone_becomes_a_form_note,
             t_a_look_classes_missing_inputs_later_stage_flawed_bars_and_polish,
             t_a_cited_folder_is_read_as_the_given_files_in_it,
             t_an_untested_briefs_refusal_starts_no_fix,
             t_a_verdict_names_what_it_judged,
             t_a_picture_look_counts_on_the_build_that_it_saw,
             t_a_fix_that_a_look_has_read_gets_no_fresh_reader_ticket,
             t_a_look_that_read_outside_its_room_is_void,
             t_lane_one_may_reread_its_own_probe_files,
             t_lane_one_may_read_its_own_saved_output,
             t_a_wall_stop_names_the_refused_paths,
             t_a_pass_ends_the_loop,
             t_a_refusal_needs_its_concrete_case,
             t_the_judge_fixes_a_fault_of_the_mod_test_first,
             t_a_refusing_judge_gets_one_fix_step_per_round,
             t_a_fix_reported_by_exit_codes_counts,
             t_a_session_at_500k_context_gets_a_fresh_fixer,
             t_the_judge_repairs_the_check_it_finds_wrong,
             t_the_fixer_publishes_from_a_clone_not_from_the_room,
             t_the_builder_does_not_publish_a_held_file,
             t_the_next_look_judges_the_published_commit,
             t_a_fix_that_breaks_an_earlier_fix_stops_both_line_items,
             t_a_test_classed_wrong_stops_no_line_item,
             t_the_same_key_again_stops_its_line_item,
             t_a_check_id_key_is_not_the_same_fault_again,
             t_a_repaired_check_is_not_hunted_again,
             t_two_line_items_that_take_turns_stop_both,
             t_other_runs_files_do_not_count_as_shared_fix_files,
             t_shared_published_repair_files_still_stop_both,
             t_three_faults_on_one_bar_do_not_stop_the_loop,
             t_the_third_refusal_of_a_bar_brings_the_neutral_fixer_and_the_alarm,
             t_a_repaired_check_owes_a_look,
             t_a_dead_fork_spends_no_trial,
             t_the_loop_never_writes_a_pass_of_its_own,
             t_a_look_that_ends_bar_flawed_starts_one_bar_text_repair,
             t_two_texts_of_the_user_that_differ_wait_for_his_choice,
             t_a_bar_flawed_again_after_its_repair_stops_for_the_conductor,
             t_a_look_end_with_another_stop_takes_no_bar_text_repair,
             t_a_bar_text_repair_record_refuses_a_changed_check_or_mod_file,
             t_a_reload_keeps_the_unit,
             t_a_reload_spends_no_trial,
             t_a_reload_measures_nothing_again,
             t_the_checkpoint_names_the_game_state,
             t_a_new_segment_reconciles_first,
             t_a_cause_record_of_an_older_build_is_marked,
             t_a_full_context_is_not_a_stop,
             t_a_waiting_run_wakes_within_fifty_minutes,
             t_a_wait_returns_when_the_tick_waits_on_the_waiting_run,
             t_a_look_rides_on_its_runs_slot,
             t_a_look_with_no_live_run_takes_the_mods_slot,
             t_a_card_mark_with_no_game_work_releases_the_game,
             t_the_ceiling_is_read_on_the_card,
             t_a_mark_is_checked_against_the_acts,
             t_every_launch_has_a_card,
             t_a_segments_first_tokens_count_on_the_last_card,
             t_a_look_taken_again_for_our_fault_counts_and_stops_at_two,
             t_a_look_with_an_untouched_passed_line_item_is_over,
             t_his_walk_pass_counts_as_the_earlier_pass,
             t_a_check_run_again_only_for_a_new_session_is_over,
             t_selftest_isolates_refusal_store]   # named here: boundary_check reads which tests main() runs
    argv = sys.argv[1:] if argv is None else argv
    only = None
    try:
        if "--only" in argv:
            selection = argv[argv.index("--only") + 1:]
            if not selection or not selection[0]:
                print("FAIL: --only requires a comma-separated list of test names", file=sys.stderr)
                return 1
            only = set(selection[0].split(","))
            unknown = only - {t.__name__ for t in tests}
            if unknown:
                print("FAIL: unknown --only test names: " + ", ".join(repr(name) for name in sorted(unknown)),
                      file=sys.stderr)
                return 1
        for t in tests:
            if only and t.__name__ not in only:
                continue
            try:
                t()
            except Exception as e:      # noqa: BLE001  a crash is that test's failure, named
                import traceback
                traceback.print_exc()
                ok(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    print("%s: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
