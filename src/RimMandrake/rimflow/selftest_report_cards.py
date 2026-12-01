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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")     # control.db_path: a store of its own, never the live one
_TMP = tempfile.mkdtemp(prefix="selftest_report_cards_")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.sqlite")

import control as _CONTROL           # noqa: E402
_CONTROL.init(os.environ["RM_CONTROL_DB"])   # decide reads the stage spend and its limit from this store

import report_cards as RC            # noqa: E402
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


def _route_row(stage, decision, why="every exit test passes"):
    row = {"mod": MOD, "stage": stage, "decision": decision, "why": why, "refused_ids": [], "live": []}
    s = {}
    AUT._route(_TMP, cfg(), s, {"stage": stage}, row, "0.3.0", lambda m: {}, lambda m: True, lambda ids, **k: [],
               fx_signed=lambda m: True, fx_ticket_runs=lambda i: [], fx_cannot_start=lambda *a, **k: None)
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
    return ok(len(fx.orders) == 1 and fx.orders[0][0] == ["rm-b1"] and "his hold" in fx.orders[0][1]
              and not launches and "rm-b1" in st["mods"][MOD].get("stop_ordered", {})
              and len(fx_off.orders) == 1 and "pipe off" in fx_off.orders[0][1] and not fx_bad.orders,
              "a-hold-reaches-a-live-run: his hold or a pipe off writes ONE stop order to a live run and starts "
              "nothing; an unreadable hold writes none (%s; %s; %s)" % (fx.orders, fx_off.orders, fx_bad.orders))


def t_a_passed_spend_line_reaches_a_live_run():
    st = {"mods": {MOD: {}}}
    fx = Fx(acts_of={"rm-b1": [NOW - 100]}, ceil="30M spent at the offline build, past the 20M ceiling")
    lines, rd = observe(st, live_facts(), [], fx, NOW)
    observe(st, live_facts(), [], fx, NOW + 60)
    facts = live_facts(stage_runs={"rm-b1": 25_000_000})
    over = MD.live_ceiling(cfg(stage_ceiling_tokens=20_000_000), {"mods": {MOD: {}}}, facts, MOD)
    under = MD.live_ceiling(cfg(stage_ceiling_tokens=30_000_000), {"mods": {MOD: {}}}, facts, MOD)
    needs = [x for x in rd["needs_conductor"] if "spend line" in x]
    return ok(len(fx.orders) == 1 and len(needs) == 1 and over and under is None,
              "a-passed-spend-line-reaches-a-live-run: the live spend past the ceiling is read; one stop order and ONE "
              "NEEDS CONDUCTOR line (%s; %s; over %s; under %s)" % (fx.orders, needs, over, under))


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
    sp = RC.kill_split([(100, 400), (200, 300), (300, 250)], [150, 210], killed_at=320)
    none = RC.kill_split([(100, 400)], [], killed_at=320)
    blind = RC.kill_split(None, [150])
    f = offline_facts(killed={"rm-k": {"why": "killed"}}, stage_runs={"rm-k": 950, "rm-ok": 100})
    s = {"kill_split": {"rm-k": sp}}
    counted = MD.offline_tokens(f, s)
    whole = MD.offline_tokens(f, {"kill_split": {"rm-k": blind}})
    unread = MD.offline_tokens(f, {})
    return ok(sp["kept"] == 700 and sp["in_flight"] == 250 and none["kept"] == 0 and "unmeasured" in blind
              and counted == 800 and whole == 1050 and unread == 100,
              "a-kill-gives-back-only-the-attempt-in-flight: the tokens to the last recorded act stay on the stage, "
              "only those after it go back; a split read UNMEASURED gives back nothing (%s; counted %s, unmeasured %s, "
              "not yet read %s)" % (sp, counted, whole, unread))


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
    fx = Fx(acts_of={"rm-b1": [NOW - 10]}, session_of={"rm-b1": "s1"})
    rows = [{"mod": MOD, "stage": "offline_build", "refused_ids": ["B1", "B2"], "bar_fp": {"B1": "x", "B2": "y"}}]
    observe(st, live_facts(), rows, fx, NOW)
    fx.session_of["rm-b1"] = "s2"
    l1, rd1 = observe(st, live_facts(), rows, fx, NOW + 60)
    st2 = {"mods": {MOD: {}}}
    fx2 = Fx(acts_of={"rm-b1": [NOW - 10]}, session_of={"rm-b1": "s1"})
    observe(st2, live_facts(), rows, fx2, NOW)
    fx2.session_of["rm-b1"] = "s2"
    rows_b = [{"mod": MOD, "stage": "offline_build", "refused_ids": ["B2"], "bar_fp": {"B1": "z", "B2": "y"}}]
    l2, rd2 = observe(st2, live_facts(), rows_b, fx2, NOW + 60)
    return ok(len(fx.orders) == 1 and len(rd1["needs_conductor"]) == 1 and not fx2.orders
              and not rd2["needs_conductor"],
              "a-segment-is-judged-as-a-run-is-today: a segment that ends with the open set it started with gets the "
              "stop order and one line; one that closed a line item gets neither (%s; %s)" % (fx.orders, fx2.orders))




def main(argv=None):
    tests = [t_report_cards_use_the_delta_across_versions,
             t_a_complete_card_ends_no_run,
             t_a_program_completes_a_card,
             t_an_unmet_reading_completes_nothing,
             t_a_completion_on_an_older_commit_counts_by_the_delta_only,
             t_one_builder_run_for_a_version,
             t_a_judge_owed_and_not_asked_is_started,
             t_a_failed_line_item_opens_its_cards,
             t_the_walk_brief_waits_for_the_other_cards,
             t_a_hold_reaches_a_live_run,
             t_a_passed_spend_line_reaches_a_live_run,
             t_a_run_that_does_not_take_the_order_is_cut,
             t_a_kill_gives_back_only_the_attempt_in_flight,
             t_the_rows_of_a_killed_run_stand,
             t_a_live_run_is_read_each_hour_and_not_ended,
             t_a_segment_is_judged_as_a_run_is_today]   # named here: boundary_check reads which tests main() runs
    argv = sys.argv[1:] if argv is None else argv
    only = None
    if "--only" in argv:
        only = set(argv[argv.index("--only") + 1].split(","))
    try:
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
