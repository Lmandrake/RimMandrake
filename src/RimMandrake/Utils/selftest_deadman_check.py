#!/usr/bin/env python3
"""selftest for deadman_check.py (DISPATCHER_BUILD_OUTSIDE_DEADMAN_HEARTBEAT, LIVE_PROOF_ENFORCE_DONE_MEANS_RUNNING). Fixtures only; no ledger/systemd touched.

    python3 src/RimMandrake/Utils/selftest_deadman_check.py
"""
import json
import os
import re
import sys
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = Path(tempfile.mkdtemp(prefix="selftest_deadman_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["RM_DISPATCHER_STATE"] = str(TMP / "disp")
os.environ["TESTQ_QUEUE"] = str(TMP / "q")
import deadman_check as DM  # noqa: E402
import ops_watch as OW  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


NOW = 1_800_000_000.0


def write_stamps(ops_t, disp_t, dry=False):
    (TMP / "ops").mkdir(parents=True, exist_ok=True)
    if ops_t is not None:
        (TMP / "ops/status.json").write_text(json.dumps({"t": ops_t}))
    d = TMP / "disp" / ("dry" if dry else "")
    d.mkdir(parents=True, exist_ok=True)
    if disp_t is not None:
        (d / "state.json").write_text(json.dumps({"last_tick": OW.iso(disp_t)}))


class It:
    def __init__(self, state="done", live=None, live_broken=None, live_repeats=0):
        self.state, self.live, self.live_broken, self.live_repeats = state, live, live_broken, live_repeats


GOOD = "unit=rm-good.timer max_age=1h"
DEAD = "unit=rm-dead.timer max_age=1h"


def sweeps():
    calls = []

    def filer(todo, conf):
        calls.append(todo)
        return {t["item"]: None for t in todo}

    chk = lambda line: "it died" if "dead" in line else None
    # the promise the ledger holds: reopen the SAME item
    items = {"A_FIX_1": It(live=DEAD), "B_FIX_1": It(live=GOOD)}
    r = DM.sweep(NOW, filer, items, [], {}, chk)
    check(len(calls) == 1 and calls[0] == [{"item": "A_FIX_1", "result": "broken", "detail": "it died"}],
          "a dead promise reopens its own item and files nothing new")
    check(r["line"] == "2 promises, 1 kept, 1 broken", "the one report line: " + r["line"])
    check(json.loads((TMP / "ops/live_sweep.json").read_text())["line"] == r["line"], "the line reaches live_sweep.json")
    # already reopened: nothing to say, the ledger is the state
    calls.clear()
    items["A_FIX_1"] = It(state="ready", live=DEAD, live_broken="it died", live_repeats=1)
    DM.sweep(NOW, filer, items, [], {}, chk)
    check(not calls, "still dead: no second event")
    # recovery puts it back
    items["A_FIX_1"].live = GOOD
    DM.sweep(NOW, filer, items, [], {}, chk)
    check(calls and calls[0][0]["item"] == "A_FIX_1" and calls[0][0]["result"] == "kept", "recovery closes the item itself")
    # a promise with no item: fixed id, spawned once
    calls.clear()
    DM.sweep(NOW, filer, {}, [DEAD], {}, chk)
    check(calls[0][0]["item"] == "LIVE_RESTORE_RM_DEAD" and calls[0][0].get("spawn"), "a baseline promise files its fixed id")
    calls.clear()
    DM.sweep(NOW, filer, {"LIVE_RESTORE_RM_DEAD": It(state="done", live_repeats=1)}, [DEAD], {}, chk)
    check(calls[0][0]["item"] == "LIVE_RESTORE_RM_DEAD" and not calls[0][0].get("spawn"), "a returning outage reuses the id")
    # the second outage asks for a fold
    r = DM.sweep(NOW, filer, {"LIVE_RESTORE_RM_DEAD": It(state="done", live_repeats=1)}, [DEAD], {}, chk)
    check(r["fold"] == ["LIVE_RESTORE_RM_DEAD"] and "1 need a fold" in r["line"], "repeat 2 reads needs-fold")
    # arms take the same road
    calls.clear()
    r = DM.sweep(NOW, filer, {}, [], {"dispatcher": "too old", "ops_watch": None}, chk)
    check([t["item"] for t in calls[0]] == ["LIVE_RESTORE_DISPATCHER"], "a dead arm has a fixed id too")
    # once, retired and worked items are not swept; one pass never floods
    p = DM.promises({"O": It(live="once: repair"), "D": It(state="dropped", live=DEAD), "W": It(state="doing", live=DEAD)}, [])
    check(p == [], "once, dropped and an item in work are not swept")
    check(DM.promises({"LIVE_RESTORE_RM_DEAD": It(state="superseded")}, [DEAD]) == [], "a retired fixed id is not swept")
    calls.clear()
    many = ["unit=rm-dead%d.timer max_age=1h" % i for i in range(14)]
    kinds = lambda line: "fault kind %s" % "abcdefghijklmn"[int(re.search(r"dead(\d+)", line).group(1))]
    r = DM.sweep(NOW, filer, {}, many, {}, kinds)
    check(len(calls[0]) == DM.MAX_PER_PASS and r["held"] == 4 and len(r["broken"]) == 14, "a mass outage is capped and counted")
    calls.clear()
    r = DM.sweep(NOW, filer, {}, many, {}, chk)
    check(len(calls[0]) == 1 and calls[0][0]["item"].startswith("LIVE_RESTORE_CAUSE_") and len(r["broken"]) == 14,
          "14 promises broken for one reason are one ticket, and the report still counts 14")
    # one shared timer down under two fixes is ONE outage: only the host is filed (RIMMANDRAKE_CHARGE_SHARED_OUTAGE_
    # ONCE_FORTY_FIVE_DEATHS, then RIMMANDRAKE_KEY_AUTO_FILERS_ONE_FAULT_ONE_TICKET: the fixes are not reopened)
    calls.clear()
    r = DM.sweep(NOW, filer, {"A_FIX_1": It(live=DEAD), "C_FIX_1": It(live=DEAD)}, [], {}, chk)
    got = [(t["item"], bool(t.get("spawn"))) for t in calls[0]]
    check(got == [("LIVE_RESTORE_RM_DEAD", True)], "a shared outage files its host alone: %s" % got)
    check(r["line"] == "2 promises, 0 kept, 2 broken", "the host filed for a shared outage is not a promise: " + r["line"])
    calls.clear()
    DM.sweep(NOW, filer, {"A_FIX_1": It(live=DEAD), "C_FIX_1": It(live=DEAD),
                          "LIVE_RESTORE_RM_DEAD": It(state="ready", live_broken=DM.SHARED_MARK + "it died",
                                                     live_repeats=1)}, [], {}, chk)
    check(not calls, "a host already broken is not filed again, and its sharers file nothing: %s" % calls)
    calls.clear()
    DM.sweep(NOW, filer, {"A_FIX_1": It(live=DEAD)}, [], {}, chk)
    check(calls[0] == [{"item": "A_FIX_1", "result": "broken", "detail": "it died"}], "one fix alone shares nothing")
    # blind: nothing moves
    calls.clear()
    r = DM.sweep(NOW, filer, {"A": It(live=DEAD)}, [], {}, chk, sees=False)
    check(not calls and r.get("blind") and "unread" in r["line"], "a blind pass reopens nothing and says so")
    # a failed filing is reported, and repeats next pass because the ledger did not move
    def boom(todo, conf):
        raise RuntimeError("no")
    r = DM.sweep(NOW, boom, {"A": It(live=DEAD)}, [], {}, chk)
    check(r["errors"].get("A"), "a filer that raises is reported")
    # a reading that could not be pushed is retried by the next pass, with nothing new to file
    seen = []
    def stuck(todo, conf):
        seen.append(todo)
        return {"_publish": "pushed" if len(seen) > 1 else "publish stopped: no"}
    ok_chk = lambda line: None
    r = DM.sweep(NOW, stuck, {"A": It(live=DEAD)}, [], {}, chk)
    check(r["unpublished"] == "publish stopped: no", "a failed publish is on the report")
    r = DM.sweep(NOW, stuck, {"A": It(state="ready", live=DEAD, live_broken="x")}, [], {}, chk)
    check(seen[1] == [] and r["unpublished"] is None, "the next pass pushes it, and the flag clears")
    check(DM.unpushed({"_publish": "nothing to publish"}, {"unpublished": "no"}) == "no", "nothing tried settles nothing")
    (TMP / "ops/live_sweep.json").write_text(json.dumps({"unpublished": "no"}))
    r = DM.sweep(NOW, stuck, {}, [], {}, chk, sees=False)
    check(r["unpublished"] == "no", "a blind pass keeps the debt")
    (TMP / "ops/live_sweep.json").write_text("{}")
    # paused: not broken, and not recovered either
    calls.clear()
    r = DM.sweep(NOW, filer, {"A": It(state="ready", live=DEAD, live_broken="x")}, [], {}, lambda l: DM.EXCUSED)
    check(not calls and "1 paused" in r["line"] and not r["broken"], "a paused promise neither reopens nor ends an outage")
    # a fixed id answers for its baseline line whatever it closed with
    p = DM.promises({"LIVE_RESTORE_RM_DEAD": It(live=GOOD)}, [DEAD])
    check(p == [{"item": "LIVE_RESTORE_RM_DEAD", "line": DEAD}], "a ledger line cannot hide a baseline line")
    keep_moved = dict(DM.MOVED_READINGS)
    DM.MOVED_READINGS["/d/OLD_PAGE.md"] = "/d/NEW_PAGE.md"
    OLD = "unit=rm-x.timer reading=/d/OLD_PAGE.md max_age=5m"
    p = DM.promises({"I": It(live=OLD)}, [])
    DM.MOVED_READINGS.clear()
    DM.MOVED_READINGS.update(keep_moved)
    check(p == [{"item": "I", "line": OLD.replace("OLD_PAGE", "NEW_PAGE")}], "a moved reading= path is swept at its new home")
    # the run store moved to ~/rm/runs and the old link was removed (21f6576f92): the closed timer-guard promises still
    # name the old path, and read absent (LIVE_RESTORE_TIMER_GUARD); they are swept where timers_guard now writes
    import timers_guard as TG
    keep_env = os.environ.pop("RM_TIMER_GUARD_READING", None)
    TGP = "unit=timer-guard.timer reading=/home/mandrake/rm/relentless/store/timer_guard_reading max_age=1h"
    p = DM.promises({"I": It(live=TGP)}, [])
    check(p == [{"item": "I", "line": "unit=timer-guard.timer reading=%s max_age=1h" % TG.reading_file()}],
          "the old timer-guard promise is swept at the guard's own reading: %r" % p)
    if keep_env is not None:
        os.environ["RM_TIMER_GUARD_READING"] = keep_env
    # the Dispatcher's journal is an event log: it sat quiet 30 to 94 min while the metronome beat each minute
    # (LIVE_RESTORE_RM_METRONOME); a promise on it is swept against the one line each tick writes
    JRN = "unit=rm-metronome.timer reading=/mnt/d/ClaudeWork/rimmandrake/dispatcher/journal.jsonl max_age=30m"
    p = DM.promises({"I": It(live=JRN)}, [])
    check(p == [{"item": "I", "line": JRN.replace("journal.jsonl", "tick_steps.jsonl")}],
          "a promise on the Dispatcher's event journal is swept against its per-tick heartbeat: %r" % p)
    # testq's tick.log is an event log too: it sat quiet 6.3 h while testq-tick.timer ran each minute with game work
    # paused (RIMMANDRAKE_ADMIT_LIVE_MOD_TESTS_STEVEDESKTOP_GAMES_SAT_IDLE rang twice); steward.json is written every tick
    TQ = "unit=testq-tick.timer reading=/mnt/d/ClaudeWork/rimmandrake/testq/tick.log max_age=6h"
    p = DM.promises({"I": It(live=TQ)}, [])
    check(p == [{"item": "I", "line": TQ.replace("tick.log", "steward.json")}],
          "a promise on testq's event tick.log is swept against the steward.json each tick writes: %r" % p)
    # Cadence floors (RIMMANDRAKE_CUT_IDLE_UPKEEP_CPU_TICKS_RECOMPUTE_UNCHANGED_FACTS):
    # rm-codebase-now.timer moved to daily (floor 36h); rm-maturation-page.timer moved to 15min fallback (floor 45m).
    CB = "unit=rm-codebase-now.timer reading=/mnt/d/ClaudeWork/rimmandrake/conductor/CODEBASE_NOW.html max_age=1h"
    check(DM.promises({"I": It(live=CB)}, []) == [{"item": "I", "line": CB.replace("max_age=1h", "max_age=36h")}],
          "rm-codebase-now.timer max_age=1h is raised to its 36h daily floor")
    MP5 = "unit=rm-maturation-page.timer reading=/mnt/d/ClaudeWork/rimmandrake/dispatcher/owner_view/view.json max_age=5m"
    MP30 = "unit=rm-maturation-page.timer reading=/mnt/d/ClaudeWork/rimmandrake/conductor/MATURATION_NOW.md max_age=30m"
    MP1H = "unit=rm-maturation-page.timer reading=/mnt/d/ClaudeWork/rimmandrake/conductor/MATURATION_NOW.md max_age=1h"
    check(DM.promises({"I": It(live=MP5)}, []) == [{"item": "I", "line": MP5.replace("max_age=5m", "max_age=45m")}],
          "rm-maturation-page.timer max_age=5m is raised to its 45m floor")
    check(DM.promises({"I": It(live=MP30)}, []) == [{"item": "I", "line": MP30.replace("max_age=30m", "max_age=45m")}],
          "rm-maturation-page.timer max_age=30m is raised to its 45m floor")
    check(DM.promises({"I": It(live=MP1H)}, []) == [{"item": "I", "line": MP1H}],
          "rm-maturation-page.timer max_age=1h stays 1h (floor never tightens a looser limit)")
    # an old pause record excuses nothing; a pending restart does
    (TMP / "ops/timers_pauses.json").write_text(json.dumps({"timer-resume-1.timer": ["rm-dead.timer"]}))
    import subprocess as SP
    # the promised timer itself is stopped; `state` is what its armed restart reads
    run = lambda state: (lambda argv, **kw: SP.CompletedProcess(argv, 0, "inactive" if argv[-1] == "rm-dead.timer" else state, ""))
    check(not DM.excused(DEAD, run("inactive")), "a pause whose restart is gone excuses nothing")
    check(DM.excused(DEAD, run("active")), "a pause with its restart armed is excused")
    check(DM.duration_s("{ OnBootUSec=3min ; x }\n{ OnUnitInactiveUSec=1h 30min ; next }") == 5400, "timer period parsed")
    check(DM.duration_s("{ OnBootUSec=3min ; x }") is None, "no period is unknown")
    base = DM.load_baseline()
    names = [i for i, _ in DM.fixed_ids(base)]
    check(names.count("LIVE_RESTORE_RM_METRONOME") == 1 and "LIVE_RESTORE_RM_METRONOME_TEMPORARY_STOP_SWEEP" in names,
          "two promises of one timer have two ids")
    check([r["item"] for r in DM.promises({}, base)] == names, "the sweep reads the baseline under those ids")
    check(len(base) > 30 and len(set(names)) == len(names), "baseline: %d lines, one id each" % len(base))
    bad = TMP / "bad.txt"
    bad.write_text("unit=rm-x.timer\n")
    try:
        DM.load_baseline(bad)
        check(False, "a bad baseline line must raise")
    except ValueError:
        check(True, "a bad baseline line raises")


# ---- one fault files one ticket (RIMMANDRAKE_KEY_AUTO_FILERS_ONE_FAULT_ONE_TICKET), one test per promise on
# design/specs/2026-11-19-one-fault-one-ticket/boundary.md

HOOKS = ["hook=a_one.py", "hook=b_two.py", "hook=c_three.py"]


def unwired(line):
    """The 2026-11-08 flood's reason: every hook reads unwired because the settings path moved."""
    return "hook %s is not wired in /x/.claude/settings.json" % line.split("=", 1)[1]


def filed(baseline, items=None, chk=unwired):
    calls = []
    DM.sweep(NOW, lambda todo, conf: calls.append(todo) or {t["item"]: None for t in todo},
             items or {}, baseline, {}, chk)
    return calls[0] if calls else []


def t_one_cause_files_one_ticket():
    todo = filed(HOOKS)
    ids = [t["item"] for t in todo]
    check(len(todo) == 1 and ids[0].startswith("LIVE_RESTORE_CAUSE_") and todo[0].get("spawn"),
          "three hooks unwired for one reason file one cause ticket: %s" % ids)
    check(todo and all(DM.item_id(h) in todo[0]["detail"] for h in HOOKS),
          "the cause ticket names every promise it holds: %s" % (todo[0]["detail"] if todo else None))


def t_a_repeat_reopens_the_same_ticket():
    first = filed(HOOKS)
    cid = first[0]["item"] if first else None
    again = filed(list(reversed(HOOKS)), {cid: It(state="done", live_repeats=1)} if cid else {})
    check(cid is not None and [t["item"] for t in again] == [cid] and not again[0].get("spawn"),
          "the same fault fed again reopens the same ticket, whatever the order: %s" % again)
    held = filed(HOOKS, {cid: It(state="ready", live_broken=DM.SHARED_MARK + "x", live_repeats=1)} if cid else {})
    check(held == [], "a fault still open files nothing more: %s" % held)


def t_two_causes_stay_two_tickets():
    why = lambda line: unwired(line) if line in HOOKS[:2] else "hook %s file is missing" % line.split("=", 1)[1]
    todo = filed(HOOKS + ["hook=d_four.py"], chk=why)
    ids = sorted(t["item"] for t in todo)
    check(len(ids) == 2 and all(i.startswith("LIVE_RESTORE_CAUSE_") for i in ids) and ids[0] != ids[1],
          "two reasons, two pairs: two cause tickets: %s" % ids)
    todo = filed([HOOKS[0], DEAD], chk=lambda line: "it died")
    check(sorted(t["item"] for t in todo) == ["LIVE_RESTORE_A_ONE", "LIVE_RESTORE_RM_DEAD"],
          "a hook and a timer with the same words are two kinds, two tickets: %s" % [t["item"] for t in todo])


def t_a_lone_fault_keeps_its_own_ticket():
    why = lambda line: unwired(line) if line == HOOKS[0] else ("hook b_two.py is wired in /x but /y is absent"
                                                              if line == HOOKS[1] else None)
    todo = filed(HOOKS, chk=why)
    check(sorted(t["item"] for t in todo) == ["LIVE_RESTORE_A_ONE", "LIVE_RESTORE_B_TWO"],
          "two promises broken for two reasons stay two tickets, each its own id: %s" % [t["item"] for t in todo])


def t_members_file_no_ticket_of_their_own():
    todo = filed([], {"A_FIX_1": It(live=DEAD), "C_FIX_1": It(live=DEAD)}, chk=lambda line: "it died")
    got = [(t["item"], bool(t.get("spawn"))) for t in todo]
    check(got == [("LIVE_RESTORE_RM_DEAD", True)], "one shared timer under two fixes files its host only: %s" % got)
    todo = filed(HOOKS, {"LIVE_RESTORE_A_ONE": It(state="done", live_repeats=1)})
    check(len(todo) == 1 and todo[0]["item"].startswith("LIVE_RESTORE_CAUSE_"),
          "a member that has its own item is not reopened: %s" % [t["item"] for t in todo])


def t_the_cause_ticket_is_put_back_when_the_cause_clears():
    cid = filed(HOOKS)[0]["item"]
    todo = filed(HOOKS, {cid: It(state="ready", live_broken=DM.SHARED_MARK + "x", live_repeats=1)}, chk=lambda l: None)
    check([(t["item"], t["result"]) for t in todo] == [(cid, "kept")], "the cause clears, its ticket is kept: %s" % todo)
    why = lambda line: unwired(line) if line == HOOKS[0] else None
    todo = filed(HOOKS, {cid: It(state="ready", live_broken=DM.SHARED_MARK + "x", live_repeats=1)}, chk=why)
    got = sorted((t["item"], t["result"]) for t in todo)
    check(got == sorted([(cid, "kept"), ("LIVE_RESTORE_A_ONE", "broken")]),
          "one member left: the cause ticket is kept and the member files its own: %s" % got)


def t_a_retired_cause_ticket_gets_a_successor():
    cid = filed(HOOKS)[0]["item"]
    todo = filed(HOOKS, {cid: It(state="dropped")})
    nid = todo[0]["item"] if todo else None
    check(nid and nid != cid and nid.startswith("LIVE_RESTORE_CAUSE_") and todo[0].get("spawn"),
          "a dropped cause ticket is not reopened; the cause files its successor: %s" % nid)
    again = filed(HOOKS, {cid: It(state="dropped"), nid: It(state="done", live_repeats=1)} if nid else {})
    check([t["item"] for t in again] == [nid], "the successor is the cause's ticket from then on: %s" % again)


def arm_filed(arms, items=None):
    calls = []
    DM.sweep(NOW, lambda todo, conf: calls.append(todo) or {t["item"]: None for t in todo}, items or {}, [], arms,
             lambda line: None)
    return calls[0] if calls else []


def t_no_filing_lands_on_a_retired_item():
    """The class of OPS_TIMER_REPAIR_PRXC_XKGA's deaths of 2026-11-25 12:18, 2026-11-26 10:48 and 22:33 PST: an arm's
    fixed id (LIVE_RESTORE_UNITS superseded, LIVE_RESTORE_OPS_WATCH dropped) was written to, the ledger refused ("a
    retired item holds no promise"), and rm-deadman.service exited 1, so TIMER_FAILED rang for a sweep that worked."""
    import importlib
    sys.path.insert(0, str(HERE.parent / "rimflow"))
    model = importlib.import_module("model")
    arms = {"units": "2 unit text(s) out of their one home", "ops_watch": "ops_watch has no readable last-run stamp",
            "dispatcher": "Dispatcher last ticked 40 min ago"}
    retired = {"LIVE_RESTORE_UNITS": It(state="superseded"), "LIVE_RESTORE_OPS_WATCH": It(state="dropped")}
    todo = arm_filed(arms, retired)
    ids = {t["item"] for t in todo}
    check(len(todo) == 3 and not ids & set(retired), "no arm reading is filed onto a retired fixed id: %s" % sorted(ids))
    succ = {a: next((t for t in todo if t["item"].startswith("LIVE_RESTORE_%s_" % a.upper())), None) for a in
            ("units", "ops_watch")}
    check(all(t and t.get("spawn") and not model.mint_problems(t["item"], set()) for t in succ.values()),
          "a retired arm id files its successor, spawned, and the successor is an item name: %s" % succ)
    check("LIVE_RESTORE_DISPATCHER" in ids, "an arm whose fixed id lives still files that id: %s" % sorted(ids))
    nid = succ["units"]["item"] if succ["units"] else None
    again = arm_filed({"units": arms["units"]}, dict(retired, **({nid: It(state="done", live_repeats=1)} if nid else {})))
    check([(t["item"], bool(t.get("spawn"))) for t in again] == [(nid, False)],
          "the successor is the arm's ticket from then on, reopened, not spawned again: %s" % again)
    put_back = arm_filed({"units": None}, dict(retired, **({nid: It(state="ready", live_broken="x")} if nid else {})))
    check([(t["item"], t["result"]) for t in put_back] == [(nid, "kept")], "the successor is put back: %s" % put_back)
    third = arm_filed({"units": arms["units"]}, dict(retired, **({nid: It(state="dropped")} if nid else {})))
    check(len(third) == 1 and third[0]["item"] not in (nid, "LIVE_RESTORE_UNITS") and third[0].get("spawn"),
          "a retired successor gets the next generation: %s" % third)
    # the class, every road at once: arms, a baseline line, a ledger promise and a cause host
    cid = filed(HOOKS)[0]["item"]
    every = dict(retired, **{cid: It(state="dropped"), "LIVE_RESTORE_RM_DEAD": It(state="superseded"),
                                      "Z_FIX": It(state="dropped", live=DEAD)})
    calls = []
    DM.sweep(NOW, lambda t, c: calls.append(t) or {x["item"]: None for x in t}, every, HOOKS + [DEAD], arms,
             lambda line: unwired(line) if line.startswith("hook=") else ("it died" if "dead" in line else None))
    bad = [t["item"] for t in (calls[0] if calls else []) if t["item"] in every and every[t["item"]].state in DM.RETIRED]
    check(calls and not bad, "no road files onto a dropped or superseded item: %s" % bad)
    # a same-subject host: one timer under many live fixes whose fixed id is retired (measured 2026-11-27:
    # LIVE_RESTORE_RM_OPS_WATCH dropped while 30 swept promises name rm-ops-watch.timer; a metronome stop breaks them all)
    sub = {"LIVE_RESTORE_RM_DEAD": It(state="dropped"), "A_FIX_1": It(live=DEAD), "C_FIX_1": It(live=DEAD)}
    todo = filed([], sub, chk=lambda line: "it died")
    got = [(t["item"], bool(t.get("spawn"))) for t in todo]
    hid = got[0][0] if len(got) == 1 else None
    check(hid and hid.startswith("LIVE_RESTORE_RM_DEAD_") and got[0][1] and not model.mint_problems(hid, set()),
          "a retired same-subject host files its successor, spawned, an item name, members silent: %s" % got)
    again = filed([], dict(sub, **({hid: It(state="done", live_repeats=1)} if hid else {})), chk=lambda line: "it died")
    check([(t["item"], bool(t.get("spawn"))) for t in again] == [(hid, False)],
          "the host's successor is that subject's ticket from then on, reopened, not spawned again: %s" % again)
    # Retiring an open host leaves its broken reading in the replayed item.
    broken = DM.SHARED_MARK + "it died"
    hosts = {cid: It(state="superseded", live_broken=broken),
             "LIVE_RESTORE_RM_DEAD": It(state="dropped", live_broken=broken)}
    if hid:
        hosts[hid] = It(state="ready", live_broken=broken)
    recovered = filed([], hosts, chk=lambda line: None)
    check(hid is not None and [(t["item"], t["result"]) for t in recovered] == [(hid, "kept")],
          "a cleared outage files kept on its active successor only: %s" % recovered)


def t_a_stale_reading_is_no_restart_wait():
    """2026-11-28: testq-tick.timer restarted every 0.5-4 h; steve_both_busy.json (max_age 6 h) was last written
    02:44 AM PST and read 'kept' in every sweep until the item was reclosed 10:14 PM. A restart excuses only a reading
    that was still within its max_age when the timer restarted."""
    import subprocess as SP
    import time as T
    now = T.time()
    rd = TMP / "restart_reading.json"
    rd.write_text("{}")

    def timer(started):
        def run(argv, **kw):
            if "show" in argv:
                return SP.CompletedProcess(argv, 0, "@%d\n" % started, "")
            return SP.CompletedProcess(argv, 0, {"is-enabled": "enabled", "is-active": "active"}.get(argv[2], ""), "")
        return run

    line = "unit=rm-selftest-restart.timer reading=%s max_age=6h" % rd
    os.utime(rd, (now - 13 * 3600, now - 13 * 3600))       # dead 7 h before the restart, as on 2026-11-28
    check(DM.just_restarted(line, timer(now - 1800)) is False,
          "a-stale-reading-is-no-restart-wait: a reading 13 h old under a restart 30 min ago is broken, not a wait")
    check(DM.real_check(line, timer(now - 1800)) not in (None, DM.EXCUSED),
          "a-stale-reading-is-no-restart-wait: the sweep's checker reads that promise broken")
    line1 = "unit=rm-selftest-restart.timer reading=%s max_age=1h" % rd
    os.utime(rd, (now - 70 * 60, now - 70 * 60))           # 40 min old at a restart 30 min ago: a wait for its first run
    check(DM.just_restarted(line1, timer(now - 1800)) is True,
          "a-stale-reading-is-no-restart-wait: a reading fresh at the restart still waits one max_age (must stay green)")
    check(DM.real_check(line1, timer(now - 1800)) == DM.EXCUSED,
          "a-stale-reading-is-no-restart-wait: the sweep's checker excuses that wait (must stay green)")


def t_a_timer_awaiting_its_first_firing_after_boot_waits():
    """2026-12-04: Archmagi booted 04:30:50 AM PST; rm-clone-return.timer (OnBootSec=25min, not Persistent) had no
    LastTriggerUSec until 04:56, and the 04:48 sweep read 'rm-clone-return.timer has no last firing' and reopened
    RIMMANDRAKE_SWEEP_DEAD_RUN_CLONES_FINISH_NEVER_RAN. A boot wipes a timer's last firing: a timer that started
    within one max_age and has not fired yet waits; one started longer ago that never fired is broken."""
    import subprocess as SP
    import time as T
    now = T.time()

    def timer(started, last=""):
        def run(argv, **kw):
            if "show" in argv:
                prop = argv[argv.index("-P") + 1]
                return SP.CompletedProcess(argv, 0, {"ActiveEnterTimestamp": "@%d\n" % started,
                                                     "LastTriggerUSec": last}.get(prop, ""), "")
            return SP.CompletedProcess(argv, 0, {"is-enabled": "enabled", "is-active": "active"}.get(argv[2], ""), "")
        return run

    line = "unit=rm-clone-return.timer max_age=3h"
    booted = timer(now - 18 * 60)                       # the instance: started at boot 18 min before the sweep
    check(DM.just_restarted(line, booted) is True,
          "a-timer-awaiting-its-first-firing-after-boot-waits: no firing 18 min after boot waits one max_age")
    check(DM.real_check(line, booted) == DM.EXCUSED,
          "a-timer-awaiting-its-first-firing-after-boot-waits: the sweep's checker excuses that wait")
    never = timer(now - 4 * 3600)                       # started 4 h ago, max_age 3 h, never fired: dead
    check(DM.just_restarted(line, never) is False and DM.real_check(line, never) not in (None, DM.EXCUSED),
          "a-timer-awaiting-its-first-firing-after-boot-waits: a timer up longer than max_age that never fired is broken")
    future = timer(now + 3600)
    check(DM.real_check(line, future) not in (None, DM.EXCUSED),
          "a-timer-awaiting-its-first-firing-after-boot-waits: a start dated in the future buys nothing")
    blind = lambda argv, **kw: SP.CompletedProcess(argv, 0, "" if "show" in argv else
                                                   {"is-enabled": "enabled", "is-active": "active"}.get(argv[2], ""), "")
    check(DM.real_check(line, blind) not in (None, DM.EXCUSED),
          "a-timer-awaiting-its-first-firing-after-boot-waits: an unreadable start excuses nothing")


def t_cause_ids_are_item_names():
    import importlib
    sys.path.insert(0, str(HERE.parent / "rimflow"))
    model = importlib.import_module("model")
    cid = filed(HOOKS)[0]["item"]
    check(not model.mint_problems(cid, set()), "%s parses as an item name: %s" % (cid, model.mint_problems(cid, set())))


def t_windows_and_wsl_paths_group_into_one_outage():
    """2026-12-06T07:18-07:19Z: rm-maturation-dispatch.timer's reading.json went 2800 s stale. 22 promises using
    /mnt/d/... grouped into LIVE_RESTORE_RM_MATURATION_DISPATCH, while RIMMANDRAKE_AUTOMATE_MATURATION_HAND_STEPS_MODS_SAT_WAITING
    used D:\\... for the same file and reopened alone as a separate death. Windows drive paths and their WSL mount
    paths refer to the same file and must group into one outage."""
    wsl_line = "unit=rm-maturation-dispatch.timer reading=/mnt/d/ClaudeWork/rimmandrake/dispatcher/maturation/reading.json max_age=10m"
    win_line = r"unit=rm-maturation-dispatch.timer reading=D:\ClaudeWork\rimmandrake\dispatcher\maturation\reading.json max_age=30m"
    other_line = r"unit=rm-maturation-dispatch.timer reading=D:\ClaudeWork\rimmandrake\dispatcher\maturation\other.json max_age=30m"
    reasons = {
        wsl_line: "reading /mnt/d/ClaudeWork/rimmandrake/dispatcher/maturation/reading.json is 2800 s old (max 600)",
        win_line: r"reading D:\ClaudeWork\rimmandrake\dispatcher\maturation\reading.json is 2801 s old (max 1800)",
        other_line: r"reading D:\ClaudeWork\rimmandrake\dispatcher\maturation\other.json is 2801 s old (max 1800)",
    }
    todo = filed([], {"A_WSL_FIX": It(live=wsl_line), "B_WIN_FIX": It(live=win_line)}, chk=lambda l: reasons[l])
    got = [(t["item"], bool(t.get("spawn"))) for t in todo]
    check(got == [("LIVE_RESTORE_RM_MATURATION_DISPATCH", True)],
          "windows-and-wsl-paths-group-into-one-outage: same file in D:\\ and /mnt/d files one host only: %s" % got)
    check(todo and "A_WSL_FIX" in todo[0]["detail"] and "B_WIN_FIX" in todo[0]["detail"],
          "windows-and-wsl-paths-group-into-one-outage: host detail names both members: %s"
          % (todo[0]["detail"] if todo else None))
    k_wsl = DM.cause_key("unit=rm-one.timer reading=/mnt/d/ClaudeWork/shared.json max_age=10m",
                         "reading /mnt/d/ClaudeWork/shared.json is 900 s old (max 600)")
    k_win = DM.cause_key(r"unit=rm-two.timer reading=D:\ClaudeWork\shared.json max_age=30m",
                         r"reading D:\ClaudeWork\shared.json is 1900 s old (max 1800)")
    k_fwd = DM.cause_key("unit=rm-three.timer reading=d:/ClaudeWork/shared.json max_age=30m",
                         "reading d:/ClaudeWork/shared.json is 1901 s old (max 1800)")
    check(k_wsl == k_win == k_fwd,
          "windows-and-wsl-paths-group-into-one-outage: cause_key matches WSL, D:\\ and d:/: %r vs %r vs %r"
          % (k_wsl, k_win, k_fwd))
    diff = filed([], {"A_WSL_FIX": It(live=wsl_line), "C_OTHER_FIX": It(live=other_line)}, chk=lambda l: reasons[l])
    check(sorted(t["item"] for t in diff) == ["A_WSL_FIX", "C_OTHER_FIX"],
          "windows-and-wsl-paths-group-into-one-outage: different files stay separate tickets: %s"
          % [t["item"] for t in diff])
    k_url = DM.cause_key("unit=rm-one.timer max_age=10m", "fetch http://host/p failed 500")
    k_mnt = DM.cause_key("unit=rm-two.timer max_age=10m", "fetch /mnt/p/host/p failed 500")
    check(k_url != k_mnt,
          "windows-and-wsl-paths-group-into-one-outage: URL scheme is not rewritten as a drive path: %r" % k_url)


def no_todoist():
    """Owner, 2026-11-19: Todoist is retired as an alert route. With RM_TODOIST_ALARM_POSTS unset the real pusher's
    sweep attempts no HTTP call to Todoist, the sweep still reports, and the report says the phone route is off."""
    import types
    import urllib.request
    sys.path.insert(0, str(HERE / "ops_core"))
    import phone_push as pp
    keep_t, keep_ul = pp.todoist_transport, urllib.request.urlopen
    keep_mod = sys.modules.get("todoist_api")
    import importlib
    importlib.reload(pp)
    pp.STATE = TMP / "phone_push_off.json"
    os.environ.pop("RM_TODOIST_ALARM_POSTS", None)
    calls = []

    def boom(*a, **k):
        calls.append(a)
        raise AssertionError("HTTP to Todoist attempted")
    sys.modules["todoist_api"] = types.SimpleNamespace(Todoist=boom)
    urllib.request.urlopen = boom
    try:
        pusher = DM.real_pusher()
        chk = lambda line: "rm-dead.timer is inactive" if "dead" in line else None
        refused = lambda todo, conf: {t["item"]: "ledger write refused" for t in todo}
        arms = {"dispatcher": None, "ops_watch": "ops_watch last ran 61 min ago (limit 50 min)"}
        r = DM.sweep(NOW, refused, {}, [DEAD], arms, chk, pusher=pusher)
        check(not calls, "deadman with Todoist retired attempts no HTTP call: %r" % calls)
        check(r["phone"] and all(x.startswith("phone off") for x in r["phone"]),
              "the report says the phone route is off, never 'pushed': %r" % r.get("phone"))
        check(r["line"], "the sweep still reports with the phone off")
    finally:
        urllib.request.urlopen = keep_ul
        if keep_mod is None:
            sys.modules.pop("todoist_api", None)
        else:
            sys.modules["todoist_api"] = keep_mod
        pp.todoist_transport = keep_t


def phones():
    """DEADMAN_WIRE_PHONE_WITHOUT_AI: a dead arm or a broken timer rings the phone through the real phone_push (its
    transport faked, its state in TMP), once per outage, whatever the filer did; recovery closes the key."""
    sys.path.insert(0, str(HERE / "ops_core"))
    import phone_push as pp
    pp.STATE = TMP / "phone_push.json"
    sent = []
    pp.todoist_transport = lambda title, body: sent.append((title, body))
    os.environ["RM_TODOIST_ALARM_POSTS"] = "1"  # the routing is tested with the retired Todoist route switched back on
    chk = lambda line: "rm-dead.timer is inactive" if "dead" in line else None
    refused = lambda todo, conf: {t["item"]: "ledger write refused" for t in todo}
    arms = {"dispatcher": None, "ops_watch": "ops_watch last ran 61 min ago (limit 50 min)"}
    r = DM.sweep(NOW, refused, {"B_FIX_1": It(live=GOOD)}, [DEAD], arms, chk, pusher=pp)
    titles = sorted(t for t, _ in sent)
    check(titles == ["RimMandrake: dead-man LIVE_RESTORE_OPS_WATCH is red", "RimMandrake: dead-man LIVE_RESTORE_RM_DEAD is red"],
          "a dead ops_watch and a broken timer each ring the phone, though the ledger write was refused: %s" % titles)
    body = dict((t, b) for t, b in sent)["RimMandrake: dead-man LIVE_RESTORE_OPS_WATCH is red"]
    check(body == "deadman_check (no AI): ops_watch last ran 61 min ago (limit 50 min). The ledger holds "
                  "LIVE_RESTORE_OPS_WATCH; restore it, then the sweep puts it back.", "the fixed phone line: " + body)
    check(sorted(r["phone"]) == ["pushed deadman:LIVE_RESTORE_OPS_WATCH", "pushed deadman:LIVE_RESTORE_RM_DEAD"],
          "the report says what was pushed: %s" % r["phone"])
    DM.sweep(NOW, refused, {}, [DEAD], arms, chk, pusher=pp)
    check(len(sent) == 2, "still dead: no second ring")
    DM.sweep(NOW, refused, {}, [DEAD], {"dispatcher": "dispatcher last ran 20 min ago (limit 15 min)",
                                        "ops_watch": None}, chk, pusher=pp)
    check(len(sent) == 3 and "LIVE_RESTORE_DISPATCHER" in sent[-1][0], "a dead Dispatcher rings too")
    DM.sweep(NOW, refused, {}, [DEAD], arms, chk, pusher=pp)
    check(len(sent) == 4 and "OPS_WATCH" in sent[-1][0], "ops_watch recovered then died again: a new ring")
    sent.clear()
    DM.sweep(NOW, refused, {"X": It(live="hook=block_x.py")}, [], {}, lambda l: "hook missing", pusher=pp)
    check(not sent, "a broken non-timer promise goes to the ledger only")

    class Boom:
        def send(self, row):
            raise OSError("no network")

        def close(self, key):
            pass
    r = DM.sweep(NOW, refused, {}, [], arms, chk, pusher=Boom())
    check(r["phone"] and r["phone"][0].startswith("push failed LIVE_RESTORE_OPS_WATCH: OSError")
          and json.loads((TMP / "ops/live_sweep.json").read_text()).get("phone") == r["phone"],
          "a failing phone is reported and the sweep still writes its line: %s" % r["phone"])
    r = DM.sweep(NOW, refused, {}, [], arms, chk)
    check("phone" not in r, "no pusher (run without --file-alarms): no phone")


def receivers():
    """T2 (ALARMS_REWIRE_OFF_RETIRED_BENCH): the real live_filer against a stub ingest in a stub clone."""
    stub = TMP / "stubclone/src/RimMandrake/Utils/testq"
    stub.mkdir(parents=True, exist_ok=True)
    (TMP / "q").mkdir(exist_ok=True)
    log = TMP / "stub.log"
    os.environ["STUB_LOG"] = str(log)
    (stub / "ingest.py").write_text("import json, os\ndef rimflow(*a):\n    open(os.environ['STUB_LOG'], 'a').write("
                                    "json.dumps(a) + '\\n')\n    return 0, ''\ndef publish(n, message=''):\n    return 'ok'\n")
    conf = {"clone": str(TMP / "stubclone"), "parent": "P", "for": "BENCH", "needs": "offline", "lock_wait_s": 1}
    todo = [{"item": "LIVE_RESTORE_X", "spawn": True, "title": "t", "result": "broken", "detail": "d"},
            {"item": "LIVE_RESTORE_Y", "result": "kept", "detail": "back"}]
    # nothing drains BENCH offline in the real table now (RIMMANDRAKE_FIX_ALARM_RECEIVER_TRUSTS_RETIRED_RELENTLESS_POOL):
    # the filing path runs against a fixture table with a drainer row
    routes = json.loads((FIXTURE_ROOT / "rimflow/alarm_routes.json").read_text(encoding="utf-8"))
    routes["drainers"] = [{"by": "fixture", "seat": "BENCH", "needs": ["offline"]}]
    (TMP / "routes.json").write_text(json.dumps(routes), encoding="utf-8")
    rt = os.environ.get("RIMFLOW_ROUTES")
    os.environ["RIMFLOW_ROUTES"] = str(TMP / "routes.json")
    res = DM.live_filer(todo, conf)
    seen = [json.loads(x) for x in log.read_text().splitlines()]
    check(res.get("LIVE_RESTORE_X") is None and [s[:2] for s in seen] == [["spawn", "--from"], ["live", "LIVE_RESTORE_X"],
          ["raise", "LIVE_RESTORE_X"], ["live", "LIVE_RESTORE_Y"]] and seen[0][seen[0].index("--for") + 1] == "BENCH",
          "a broken promise is spawned for a drainer, recorded, then raised; a kept one is not raised: %s" % seen)
    lives = [x for x in seen if x[0] == "live"]
    check(lives and all(x[x.index("--by") + 1] == "sweep" for x in lives if "--by" in x) and all("--by" in x for x in lives),
          "each reading the sweep records names it `--by sweep`, so its kept clears its own ring: %s" % lives)
    log.write_text("")
    res = DM.live_filer(todo, dict(conf, needs="live"))
    seen = [json.loads(x) for x in log.read_text().splitlines()]
    check("no receiver" in str(res.get("LIVE_RESTORE_X")) and [s[:2] for s in seen] == [["live", "LIVE_RESTORE_Y"]],
          "a new item nobody would pick up is not spawned; a reading on a filed item still goes: %s %s" % (res, seen))
    if rt is None:
        os.environ.pop("RIMFLOW_ROUTES", None)
    else:
        os.environ["RIMFLOW_ROUTES"] = rt
    # RIMMANDRAKE_NAME_RECEIVER_FOR_SEAT_ALARMS_PENDING_WITH_NONE: the Conductor seat receives BENCH offline alarms, so the
    # dead-man's new items are filed on the real table (797a08f5e7 had left them unfiled with "no receiver")
    nobody = OW.alarm_receiver_problem(dict(OW.alarm_conf(OW.load_rules()), clone=str(TMP)))
    check(nobody is None, "the real alarm conf (ops_watch_rules.json) files for a receiver, the Conductor seat: %s" % nobody)


def waits_out_a_long_publish():
    """rm-deadman exited 1 twice on 2026-12-10 (20:49 and 21:05 PST) with "ingest.lock busy for 90 s": a Dispatcher
    publish holds that lock for minutes (261 s measured). The sweep waits it out with its own wait, longer than the
    conf's, and the wait still ends."""
    import fcntl
    import threading
    stub = TMP / "stubclone/src/RimMandrake/Utils/testq"
    stub.mkdir(parents=True, exist_ok=True)
    (stub / "ingest.py").write_text("def rimflow(*a):\n    return 0, ''\ndef publish(n, message=''):\n    return 'ok'\n")
    conf = {"clone": str(TMP / "stubclone"), "parent": "P", "for": "BENCH", "needs": "offline", "lock_wait_s": 1}
    todo = [{"item": "LIVE_RESTORE_Y", "result": "kept", "detail": "back"}]
    OW.qhome().mkdir(parents=True, exist_ok=True)
    with open(OW.qhome() / "ingest.lock", "w") as peer:
        fcntl.flock(peer, fcntl.LOCK_EX)
        release = threading.Timer(3.0, fcntl.flock, (peer, fcntl.LOCK_UN))
        release.start()
        res = DM.live_filer(todo, conf)
        release.join()
        check(res.get("LIVE_RESTORE_Y") is None,
              "a reading is filed once a peer's publish that outlasts the conf wait ends: %s" % res)
        fcntl.flock(peer, fcntl.LOCK_EX)
        with patch.object(DM, "SWEEP_LOCK_WAIT_S", 1, create=True):
            res = DM.live_filer(todo, conf)
        check(res == {"LIVE_RESTORE_Y": "ingest.lock busy for 1 s"}, "a lock that stays busy ends the wait: %s" % res)


def exit_names_its_cause():
    """rm-deadman exited 1 on 2026-11-25 12:18 and 2026-11-26 10:48 PST with only the sweep line and the broken list in
    its journal: the filing errors that made the exit were never printed. Every cause of a non-zero exit is a line."""
    rep = {"line": "3 promises, 1 kept, 2 broken", "broken": [{"item": "LIVE_RESTORE_X", "why": "it died"}],
           "errors": {"LIVE_RESTORE_X": "ingest.lock busy for 60 s"}, "raise_failed": {"LIVE_RESTORE_X": "raise refused"},
           "unpublished": "git push exited 1"}
    lines = DM.report_lines(rep)
    text = "\n".join(lines)
    check(lines[0] == "sweep: 3 promises, 1 kept, 2 broken" and "LIVE_RESTORE_X: it died" in text,
          "the report still leads with the sweep line and the broken list: %r" % lines)
    check("not filed LIVE_RESTORE_X: ingest.lock busy for 60 s" in text,
          "a filing error that makes the exit 1 is printed with its item and cause: %r" % lines)
    check("not raised LIVE_RESTORE_X: raise refused" in text and "not published: git push exited 1" in text,
          "a failed raise and an unpublished reading are printed too: %r" % lines)
    check(DM.report_lines({"line": "1 promises, 1 kept, 0 broken", "broken": [], "errors": {}}) ==
          ["sweep: 1 promises, 1 kept, 0 broken"], "a clean sweep prints its one line")


def t_remote_stevedesktop_deployment_is_read_from_runner():
    import live_line
    from types import SimpleNamespace

    with patch.object(live_line, "_via") as via:
        via.return_value.return_value = SimpleNamespace(returncode=0)
        check(DM.deployed_fix("published-sha", "unit=rm-scratch-reap.timer max_age=3h host=stevedesktop")
              and via.return_value.call_args.args[0] == ["git", "-C", "/home/mandrake/rm/runner", "merge-base",
                                                        "--is-ancestor", "published-sha", "HEAD"],
              "the deadman checks the SteveDesktop runner's deployed SHA")


def t_reopen_needs_two_failures_on_the_same_deployed_fix():
    DM.sweep_file().unlink(missing_ok=True)
    it = It(live=DEAD)
    it.closed_sha = "a" * 40
    calls = []

    def filer(todo, _conf):
        calls.extend(todo)
        return {}

    deployed = {it.closed_sha}

    def run(n, why="it died", sees=True):
        with patch.object(DM, "deployed_fix", side_effect=lambda sha, line: sha in deployed, create=True):
            return DM.sweep(NOW + n, filer, {"FIX": it}, [], {}, lambda line: why, sees=sees)

    try:
        run(1)
        check(not calls, "first failure keeps the fix closed")
        run(2, None)
        run(3)
        check(not calls, "recovery clears the failure streak")
        run(4, sees=False)
        run(5)
        check(not calls, "a blind sweep clears the failure streak")
        it.state = "built"
        it.built_sha = "b" * 40
        run(6)
        run(7)
        check(not calls, "the old close cannot certify the new build is deployed")
        deployed.add(it.built_sha)
        run(8)
        check(not calls, "a new deployed fix starts a new streak")
        run(9)
        check([c["item"] for c in calls] == ["FIX"], "the second consecutive deployed failure reopens the same ticket")
    finally:
        DM.sweep_file().unlink(missing_ok=True)


def t_pending_members_do_not_clear_a_shared_outage():
    DM.sweep_file().unlink(missing_ok=True)
    items = {"FIX_A": It(live=DEAD), "FIX_B": It(live=DEAD),
             "LIVE_RESTORE_RM_DEAD": It(state="ready", live_broken=DM.SHARED_MARK + "it died", live_repeats=1)}
    items["FIX_A"].closed_sha, items["FIX_B"].closed_sha = "a" * 40, "b" * 40
    calls = []

    def filer(todo, _conf):
        calls.extend(todo)
        return {}

    with patch.object(DM, "deployed_fix", return_value=True):
        DM.sweep(NOW, filer, items, [], {}, lambda line: "it died", sees=False)
        DM.sweep(NOW + 1, filer, items, [], {}, lambda line: "it died")
        check(not calls, "a shared host stays open while its members are still failing")
        DM.sweep(NOW + 2, filer, items, [], {}, lambda line: None)
        check([(row["item"], row["result"]) for row in calls] == [("LIVE_RESTORE_RM_DEAD", "kept")],
              "recovery of the shared members clears the host")
    DM.sweep_file().unlink(missing_ok=True)


def t_deployed_fix_checks_runner_overlay_pointer():
    """2026-12-09 (RIMMANDRAKE_SET_LIVE_RUN_COUNT_FROM_SUPPLY_AND_DEMAND): the fix closed at 793013eb2b2d while
    /home/mandrake/rm/dispatch was a verified-pointer runner clone (rm.runsVerified=true) whose HEAD held 793013eb2b2d
    but whose overlay still ran 3a323b5fe64d. deployed_fix checked HEAD instead of the overlay pointer, read the fix
    as deployed, and reopened the item after two sweeps."""
    import subprocess as SP
    import verified_pointer as VP

    DM.sweep_file().unlink(missing_ok=True)
    repo = TMP / "runner_overlay_repo"
    rm_root = TMP / "runner_overlay_root"
    repo.mkdir(parents=True, exist_ok=True)
    rm_root.mkdir(parents=True, exist_ok=True)

    def git(*a):
        return SP.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                      capture_output=True, text=True, check=True, timeout=60).stdout.strip()

    git("init", "-q", "-b", "main")
    code = repo / "src/RimMandrake/Utils/account_plan.py"
    code.parent.mkdir(parents=True, exist_ok=True)
    code.write_text("v = 1\n", encoding="utf-8")
    git("add", "src/RimMandrake/Utils/account_plan.py")
    git("commit", "-qm", "v1: before fix")
    v1 = git("rev-parse", "HEAD")

    code.write_text("v = 2\n", encoding="utf-8")
    git("add", "src/RimMandrake/Utils/account_plan.py")
    git("commit", "-qm", "v2: landed fix")
    v2 = git("rev-parse", "HEAD")

    git("config", VP.MARK_KEY, "true")
    VP.write(v1, str(rm_root), why="fixture pointer at v1")
    n_laid, why = VP.lay(str(repo), str(rm_root), say=lambda _m: None)
    check(why is None and n_laid == 1,
          "deployed-fix-checks-runner-overlay-pointer: fixture laid v1 overlay over v2 HEAD (%r, %r)" % (n_laid, why))

    fake_here = repo / "src/RimMandrake/Utils"
    line = "unit=account-plan.timer reading=/tmp/mod_live_count.json max_age=20m"
    it = It(live=line)
    it.closed_sha = v2
    calls = []

    def filer(todo, _conf):
        calls.extend(todo)
        return {}

    keep_here = DM.HERE
    try:
        DM.HERE = fake_here
        check(DM.deployed_fix(v2, line) is False,
              "deployed-fix-checks-runner-overlay-pointer: v2 in HEAD but absent from v1 overlay is not deployed")
        check(DM.deployed_fix(v1, line) is True,
              "deployed-fix-checks-runner-overlay-pointer: v1 present in the v1 overlay is deployed")
        r1 = DM.sweep(NOW, filer, {"FIX": it}, [], {}, lambda _l: "reading stale")
        r2 = DM.sweep(NOW + 900, filer, {"FIX": it}, [], {}, lambda _l: "reading stale")
        check(not calls and r1["pending"] == ["FIX"] and r2["pending"] == ["FIX"],
              "deployed-fix-checks-runner-overlay-pointer: two sweeps on overlaid runner keep item pending, no reopen")

        # Advance the verified pointer to v2: now v2 really runs and two consecutive failures reopen it.
        VP.write(v2, str(rm_root), why="fixture pointer at v2")
        VP.lay(str(repo), str(rm_root), say=lambda _m: None)
        check(DM.deployed_fix(v2, line) is True,
              "deployed-fix-checks-runner-overlay-pointer: once overlay pointer reaches v2, deployed_fix is True")
        DM.sweep(NOW + 1800, filer, {"FIX": it}, [], {}, lambda _l: "reading stale")
        check(not calls, "deployed-fix-checks-runner-overlay-pointer: first deployed failure starts streak")
        DM.sweep(NOW + 2700, filer, {"FIX": it}, [], {}, lambda _l: "reading stale")
        check([c["item"] for c in calls] == ["FIX"],
              "deployed-fix-checks-runner-overlay-pointer: second deployed failure reopens the item")

        # Corrupt overlay record in a runner clone fails closed (False), never falsely reopening.
        (repo / ".git" / VP.OVERLAY_FILE).write_text("{corrupt\n", encoding="utf-8")
        check(DM.deployed_fix(v2, line) is False,
              "deployed-fix-checks-runner-overlay-pointer: unreadable overlay in runner clone returns False")

        # Non-runner clone uses HEAD directly (must stay green).
        (repo / ".git" / VP.OVERLAY_FILE).unlink()
        git("config", "--unset", VP.MARK_KEY)
        check(DM.deployed_fix(v2, line) is True,
              "deployed-fix-checks-runner-overlay-pointer: non-runner clone checks HEAD")
    finally:
        DM.HERE = keep_here
        DM.sweep_file().unlink(missing_ok=True)


def t_the_service_command_starts_cold():
    """The unit runs `python3 deadman_check.py` with no PYTHONPATH: main() imports ops_ledger, which lives in
    ops_core/, so the file puts ops_core/ on the path itself (2026-12-12: the sweep died at the import for 45 min
    and failed rm-deadman.service)."""
    r = subprocess.run([sys.executable, str(Path(DM.__file__).resolve()), "--help"], capture_output=True, text=True,
                       env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"}, timeout=60)
    check(r.returncode == 0, "a cold start of the service command reaches its parser: %s" % r.stderr.strip()[-200:])


def t_an_item_with_two_promises_gets_one_verdict():
    """2026-12-19 16:03 PST: LIVE_RESTORE_UNITS_5B47353D holds its own `live` line and is the `units` arm's ticket. Both
    read kept, the pass wrote `kept` twice, the ledger refused the second (no outage left to end) and rm-deadman.service
    exited 1. One item gets one verdict a pass: broken while any of its promises is broken, kept only when all are."""
    DM.sweep_file().unlink(missing_ok=True)
    calls = []

    def filer(todo, _conf):
        calls.extend(todo)
        return {t["item"]: None for t in todo}
    iid = DM.arm_id("units", {})
    items = {iid: It(state="doing", live=GOOD, live_broken="65 unit text(s) out of their one home", live_repeats=1)}
    chk = lambda line: "it died" if "dead" in line else None
    DM.sweep(NOW, filer, items, [], {"units": None}, chk)
    check([(t["item"], t["result"]) for t in calls] == [(iid, "kept")], "two kept promises of one item: one `kept`")
    calls.clear()
    DM.sweep(NOW + 1, filer, items, [], {"units": "1 unit text(s) out of their one home"}, chk)
    check(not calls, "one promise kept, one still broken: no `kept` ends the outage")
    calls.clear()
    items[iid] = It(state="done", live=DEAD)
    DM.sweep(NOW + 2, filer, items, [], {"units": "1 unit text(s) out of their one home"}, chk)
    check([(t["item"], t["result"]) for t in calls] == [(iid, "broken")]
          and "it died" in calls[0]["detail"] and "unit text" in calls[0]["detail"],
          "two broken promises of one item: one `broken` naming both: %r" % calls)
    DM.sweep_file().unlink(missing_ok=True)


def t_an_open_ops_alarm_holds_its_item_broken():
    """2026-12-26: OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL got `kept` from the sweep and `broken` from ops_watch by turns
    every 12 minutes, 329 outages, because its live timer ran while its alarm stood over the line."""
    DM.sweep_file().unlink(missing_ok=True)
    calls = []

    def filer(todo, _conf):
        calls.extend(todo)
        return {t["item"]: None for t in todo}
    alarms = DM.ops_dir() / "alarms.json"
    before = alarms.read_text() if alarms.exists() else None
    said = "Ops alarm CLONE_POOL_BREACH: disk.pool_breach = 1"
    try:
        items = {"OPS_A": It(state="ready", live=GOOD, live_broken=said, live_repeats=1),
                 "B_FIX_1": It(state="ready", live=GOOD, live_broken="it died", live_repeats=1)}
        alarms.write_text(json.dumps({"X:x": {"item": "OPS_A", "state": "OPEN"}, "Y:y": {"item": "B_FIX_1", "state": "OPEN"}}))
        DM.sweep(NOW, filer, items, [], {}, lambda line: None)
        check([(t["item"], t["result"]) for t in calls] == [("B_FIX_1", "kept")],
              "an open alarm holds its item broken; an outage of the live line itself still ends: %s" % calls)
        for text in ("{}", "not json"):
            calls.clear()
            alarms.write_text(text)
            DM.sweep(NOW, filer, {"OPS_A": items["OPS_A"]}, [], {}, lambda line: None)
            check([(t["item"], t["result"]) for t in calls] == [("OPS_A", "kept")],
                  "the alarm gone or unreadable (%s): the sweep ends the outage" % text)
    finally:
        alarms.unlink(missing_ok=True) if before is None else alarms.write_text(before)
        DM.sweep_file().unlink(missing_ok=True)


def main():
    j = DM.judge({"ops_watch": NOW - 600, "dispatcher": NOW - 60}, NOW)
    check(j == {"ops_watch": None, "dispatcher": None}, "fresh stamps: both alive")
    j = DM.judge({"ops_watch": NOW - 3600, "dispatcher": None}, NOW)
    check("60 min ago" in j["ops_watch"] and "no readable" in j["dispatcher"], "stale and missing stamps are faults")
    check(DM.judge({"ops_watch": NOW + 3600, "dispatcher": NOW}, NOW)["ops_watch"], "future stamp is a fault")

    # OPS_DEADMAN_REVIVE_17EC: this pass restarts beside the arm after a mass stop, 3 s before its first tick
    began = lambda t: (lambda argv, **kw: __import__("subprocess").CompletedProcess(argv, 0, "@%d\n" % t, ""))
    st = {"ops_watch": NOW - 600, "dispatcher": NOW - 21 * 60}
    check(DM.arm_faults(st, NOW, began(NOW - 3))["dispatcher"] is None, "arm: a timer started 3 s ago is not dead")
    check("21 min" in DM.arm_faults(st, NOW, began(NOW - 86400))["dispatcher"], "arm: stale stamp + old timer still alarms")
    check("16 min" in DM.arm_faults({"ops_watch": NOW, "dispatcher": NOW - 40 * 60}, NOW, began(NOW - 16 * 60))["dispatcher"],
          "arm: a restart buys one limit, not silence")
    check("no readable" in DM.arm_faults({"ops_watch": NOW, "dispatcher": None}, NOW, began(NOW - 3))["dispatcher"],
          "arm: a missing stamp stays a fault beside a fresh timer")
    check("21 min" in DM.judge(DM.arm_clocks(st, NOW, began(NOW + 9999)), NOW)["dispatcher"], "arm: a future start buys nothing")
    orig_excused, DM.excused = DM.excused, lambda line, runner=None: DM.ARM_UNITS["dispatcher"] in line
    check("dispatcher" not in DM.arm_faults(st, NOW, began(NOW - 86400)), "arm: paused with its restart armed is excused")
    DM.excused = orig_excused

    write_stamps(NOW - 60, NOW - 60, dry=True)
    s = DM.stamps(mode="dry")
    check(abs(s["dispatcher"] - (NOW - 60)) < 1 and abs(s["ops_watch"] - (NOW - 60)) < 1, "stamps read (dry dispatcher counts)")
    # review Q 12: the timer's mode is monitored, a fresh dry stamp never masks a dead live one
    write_stamps(NOW - 60, NOW - 3600, dry=False)
    s = DM.stamps(mode="live")
    check(abs(s["dispatcher"] - (NOW - 3600)) < 1, "live mode: the live stamp, not the fresher dry one")
    check(DM.judge(s, NOW)["dispatcher"], "live mode: a stale live Dispatcher is a fault despite fresh dry ticks")
    import subprocess as SP
    fake = lambda out, rc=0: (lambda argv, **kw: SP.CompletedProcess(argv, rc, out, ""))
    os.environ.pop("RM_DISPATCHER_MODE", None)
    ex = "{ path=/home/mandrake/ClaudeWork/python/py ; argv[]=/home/mandrake/ClaudeWork/python/py /x/dispatcher.py tick%s ; ignore_errors=no }"
    tbl = lambda name, phases: (TMP / name).write_text(json.dumps({"phases": phases})) and (TMP / name)
    unowned = tbl("t_unowned.json", {"dispatch": {"argv": ["x", "tick", "--json"]}})
    owned = lambda apply: tbl("t_owned.json", {"dispatch": {"owns": ["rm-dispatcher.timer"],
                                                             "argv": ["x", "tick"] + (["--apply"] if apply else [])}})
    check(DM.dispatcher_mode(fake(ex % ""), owned(True)) == "live", "mode: an owning phase with --apply -> live, ExecStart ignored")
    check(DM.dispatcher_mode(fake(ex % " --apply"), owned(False)) == "dry", "mode: an owning phase without --apply -> dry")
    check(DM.dispatcher_mode(fake("", 1)) == "live", "mode: the shipped table's dispatch phase ticks --apply -> live")
    check(DM.dispatcher_mode(fake(ex % " --apply"), unowned) == "live", "mode: --apply in ExecStart -> live")
    check(DM.dispatcher_mode(fake(ex % ""), unowned) == "dry", "mode: no --apply -> dry")
    check(DM.dispatcher_mode(fake("", 1), unowned) is None, "mode: systemctl failure -> unknown, not dry")
    # review Q 11: last_ok_tick wins; last_tick only for a state with no last_ok_tick key
    check(DM.dispatcher_stamp({"last_tick": OW.iso(NOW), "last_ok_tick": None}) is None,
          "last_ok_tick null (every tick raised): no stamp, last_tick does not count")
    check(abs(DM.dispatcher_stamp({"last_tick": OW.iso(NOW), "last_ok_tick": OW.iso(NOW - 999)}) - (NOW - 999)) < 1,
          "last_ok_tick is the stamp, not last_tick")
    check(abs(DM.dispatcher_stamp({"last_tick": OW.iso(NOW)}) - NOW) < 1, "pre-Q state (no last_ok_tick key): last_tick")
    # review Q 10: non-finite stamps are no stamps
    for bad in (float("nan"), float("inf"), True):
        check(DM.judge({"ops_watch": bad, "dispatcher": NOW}, NOW)["ops_watch"], "stamp %r is a fault" % (bad,))
    (TMP / "ops/status.json").write_text('{"t": NaN}')
    check(DM.stamps(mode="dry")["ops_watch"] is None, "status.json t NaN -> None, not alive")
    (TMP / "ops/status.json").write_text("{torn")
    check(DM.stamps(mode="dry")["ops_watch"] is None, "torn status.json -> None, not fresh")

    sweeps()
    for t in (t_one_cause_files_one_ticket, t_a_repeat_reopens_the_same_ticket, t_two_causes_stay_two_tickets,
              t_a_lone_fault_keeps_its_own_ticket, t_members_file_no_ticket_of_their_own,
              t_the_cause_ticket_is_put_back_when_the_cause_clears, t_a_retired_cause_ticket_gets_a_successor,
              t_cause_ids_are_item_names, t_no_filing_lands_on_a_retired_item, t_a_stale_reading_is_no_restart_wait,
              t_a_timer_awaiting_its_first_firing_after_boot_waits, t_windows_and_wsl_paths_group_into_one_outage,
              t_remote_stevedesktop_deployment_is_read_from_runner,
              t_reopen_needs_two_failures_on_the_same_deployed_fix, t_pending_members_do_not_clear_a_shared_outage,
              t_an_item_with_two_promises_gets_one_verdict, t_an_open_ops_alarm_holds_its_item_broken,
              t_deployed_fix_checks_runner_overlay_pointer):
        try:
            t()
        except Exception as e:  # noqa: BLE001  a test that raises on the base code is a red, not a crash of the rest
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    phones()
    no_todoist()
    receivers()
    try:
        waits_out_a_long_publish()
    except Exception as e:  # noqa: BLE001  red on the base code, not a crash of the rest
        check(False, "waits_out_a_long_publish raised %s: %s" % (type(e).__name__, e))
    try:
        exit_names_its_cause()
    except Exception as e:  # noqa: BLE001  red on the base code, not a crash of the rest
        check(False, "exit_names_its_cause raised %s: %s" % (type(e).__name__, e))
    t_the_service_command_starts_cold()
    # the pass reads the shard it files into, from a clone no other reader lists
    import ops_ledger as pc
    seen, keep_rl, keep_cl, keep_here = [], pc.read_ledger, pc.CLONES, DM.HERE
    pc.read_ledger = lambda clones: seen.extend(clones) or []
    pc.CLONES, DM.HERE = [Path("/a")], Path("/d/src/RimMandrake/Utils")
    DM.read_items()
    pc.read_ledger, pc.CLONES, DM.HERE = keep_rl, keep_cl, keep_here
    check(seen == [Path("/a"), Path("/d")], "a sweep reads its own clone's shards as well: %r" % seen)
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
