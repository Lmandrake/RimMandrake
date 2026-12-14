#!/usr/bin/env python3
"""selftest_left_open_continue: a detached run that ends success with work left is continued by itself
(RIMMANDRAKE_CONTINUE_LEFT_OPEN_RUNS_WITHOUT_A_HAND_RELAUNCH, 2026-11-18: a four-ticket lane closed one ticket and
exited, a five-step split did step one and exited with a LEFT OPEN note, and the Conductor relaunched each by hand;
owner: "Why are you having to relaunch it?").

Hermetic: a temp run-record dir and conductor log; a fake launch, fake gates and a fake systemd runner. Cases:
  A  open item, LEFT OPEN note since the start   -> one continuation, same item and model, header quotes the note
  B  closed item, no lane                        -> none
  C  lane brief with open tickets                -> continuation listing them, on the first open ticket
  D  a continuation that landed no work commit  -> alarm line with the fixed id, no launch; one that landed is
                                                   continued again, with no count
  E  run stopped by the spend watchdog, no opt-in -> none; with --continue-on-cap 1 -> one, then none (opt-in used)
  F  killed run, voided run                      -> none
  G  owner-held mod, paused pipeline, `pipe off` -> none
  H  a second pass                               -> launches nothing (continued_by stands)
  I  no spend, cap or dollar figure in any header; finish kicks the continuation unit only when one is owed;
     launch records --continue-on-cap and the chain fields from creation
"""
import atexit
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_left_open_continue_")
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(TMP, "voids.jsonl")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(TMP, "work_bundle")     # a bundle restart writes only a test store     # a stop's void reaches the books, as live
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402
_LIVE_DRAIN = DH.drain_refusal


def _drain_refusal(now, extra=None, resume_session=None, path=None):
    """The account gate reads only a test's own notice: the machine's live plan is never this test's input. On a
    follower machine (SteveDesktop) the live notice is old, and every continuation here read 'waits for the account
    switch' (26 FAILs, 2026-11-25)."""
    return _LIVE_DRAIN(now, extra, resume_session, path) if path is not None else None


DH.drain_refusal = _drain_refusal
import left_open_continue as LOC  # noqa: E402

FAILS = []
T0 = 1_800_000_000.0
STATE = os.environ["RM_DISPATCHER_STATE"]
LOG = os.environ["RM_CONDUCTOR_LOG"]
ITEM = "RIMMANDRAKE_SPLIT_FIVE_STEPS_DID_ONE"
LANE = ["RUN_SELFTESTS_FIX_STDERR_EATS_MARKER", "OPS_WATCH_FIX_BLIND_READINGS_STILL_ZERO",
        "DISPATCHER_FIX_INCIDENT_BELLS_OVERWRITE", "RIMMANDRAKE_FIX_SLOT_ALLOCATOR_OVERRIDE_AND_BURN_PICK"]
LANE_BRIEF = ("# Lane watchers: pipeline upgrade tickets\n\nYou build the tickets below, IN THIS ORDER.\n\n"
              + "".join("- `%s` (triage NEEDS SPLIT)\n" % t for t in LANE) + "\n## For EACH ticket\n1. decide.\n")
SPEND = re.compile(r"\$|usd|spend|spent|budget|cap\b|remain|weighted tokens", re.I)


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (": " + detail if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


N = [0]


def make_run(item=ITEM, brief="Do the five-step split of the code.", result="success (exited 0)", out=None,
             at=T0, model="opus", env=None, **extra):
    N[0] += 1
    unit = "rm-detached-bench-test-%d-%d" % (N[0], int(at))
    runs = DH.runs_dir()
    src = os.path.join(runs, unit + ".brief.src.md")
    with open(src, "w", encoding="utf-8") as f:
        f.write(brief)
    outp = os.path.join(runs, unit + ".out")
    with open(outp, "w", encoding="utf-8") as f:
        json.dump(out if out is not None else {"result": "did step one", "usage": {}}, f)
    rec = {"unit": unit, "seat": "BENCH", "item": item, "clone": os.path.join(TMP, "clones", item + ".det"),
           "clone_how": "reused", "model": model, "max_s": None, "budget_usd": 15.0, "at": at, "state": STATE,
           "status": "finished", "result": result, "ended": at + 600, "brief_src": src, "out": outp,
           "err": outp + ".err"}
    if env:
        rec["env"] = env
    rec.update(extra)
    DH.write_record(rec)
    return rec


def note(text, ts):
    return {"event": "note", "id": ITEM, "ts": DH.iso(ts), "text": text}


LEFT = "LEFT OPEN: steps 2-5 of the split (move dispatcher glue, rename the box, retire the shim, docs) are not done"


def states_for(item_state, lane_states=None):
    def reader(clone, ids):
        st = {ITEM: item_state}
        st.update(lane_states or {})
        return {i: st.get(i) for i in ids}
    return reader


class Gates(object):
    def __init__(self, paused=None, held=None, voided=(), blocked=None, not_advancing=None):
        self.p, self.h, self.v, self.b, self.na = paused, held, set(voided), blocked, not_advancing

    def as_dict(self):
        return {"paused": lambda mod: self.p, "held": lambda mod: self.h if mod else None,
                "not_advancing": lambda mod: self.na if mod else None,
                "voided": lambda unit: unit in self.v, "blocked": lambda spec: self.b,
                "ticket_switch": lambda rec, item: None,
                "landed": lambda rec, now: (1, "test: one work commit landed", ["0123456789"])}


LAUNCHES = []


def fake_launch(seat, item, brief, model, max_s, budget, **kw):
    LAUNCHES.append({"seat": seat, "item": item, "brief": brief, "model": model, "budget": budget, **kw})
    unit = "rm-detached-bench-cont-%d" % len(LAUNCHES)
    rec = {"unit": unit, "seat": seat, "item": item, "model": model, "at": kw.get("now") or T0, "state": STATE,
           "status": "running", "budget_usd": budget}
    rec.update(kw.get("extra") or {})
    DH.write_record(rec)
    return 0, "DETACHED %s\n  item %s" % (unit, item)


def open_reader(state="claimed", wait_until=None):
    """the step's recheck of its target: open, no wait, unless told otherwise."""
    return lambda target: {"state": state, "wait_until": wait_until, "notes": []}


def go(rec, got, states=None, gates=None, now=T0 + 700, reader=None):
    """plan at finish, then the continuation unit's step."""
    del LAUNCHES[:]
    gates = gates or Gates()
    gates = gates if isinstance(gates, dict) else gates.as_dict()     # a dict: only these gates are faked
    lane = (states or states_for(got.get("state")))(None, LOC.lane_tickets_of(rec))
    p = LOC.plan(rec, got, lane, now=now, gates=gates)
    if p["act"] == "continue":
        rec = DH.read_record(rec["unit"])
        rec["continue_plan"] = p
        DH.write_record(rec)
        res = LOC.run(rec["unit"], now=now + 30, launch_fn=fake_launch, gates=gates, reader=reader or open_reader())
    elif p["act"] == "alarm":
        res = LOC.alarm(rec, p, now)
    else:
        res = p
    return p, res


def log_text():
    try:
        with open(LOG, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def test_open_with_note():
    rec = make_run()
    p, res = go(rec, {"state": "claimed", "notes": [note(LEFT, T0 + 500)]})
    check("A: plan continues an open item with a LEFT OPEN note", p["act"] == "continue", str(p))
    check("A: exactly one launch", len(LAUNCHES) == 1, str(LAUNCHES))
    if LAUNCHES:
        L = LAUNCHES[0]
        check("A: same item, model and seat", (L["item"], L["model"], L["seat"]) == (ITEM, "opus", "BENCH"), str(L)[:300])
        check("A: header quotes the LEFT OPEN note", LEFT in L["brief"], L["brief"][:400])
        check("A: the original brief follows the header", "Do the five-step split of the code." in L["brief"])
        check("A: no spend figure in the header", not SPEND.search(L["brief"]), SPEND.search(L["brief"]) and
              L["brief"][max(0, SPEND.search(L["brief"]).start() - 60):SPEND.search(L["brief"]).end() + 60])
        x = L.get("extra") or {}
        check("A: the new run carries the chain from creation", x.get("continued_from") == rec["unit"]
              and x.get("continue_root_item") == ITEM and x.get("continue_n") == 1, str(x))
    old = DH.read_record(rec["unit"])
    check("A: the old record names its continuation", old.get("continued_by") == "rm-detached-bench-cont-1", str(old))
    check("A: a Conductor log line says so", "LEFT OPEN CONTINUE" in log_text() and rec["unit"] in log_text())
    # H: a second pass launches nothing
    del LAUNCHES[:]
    r2 = LOC.run(rec["unit"], now=T0 + 800, launch_fn=fake_launch, gates=Gates().as_dict(), reader=open_reader())
    check("H: a second continuation step launches nothing", not LAUNCHES and r2["act"] != "continued", str(r2))
    hand = make_run(at=T0 + 10)
    p = LOC.plan(hand, {"state": "claimed", "notes": [note(LEFT, T0 + 500)]}, {}, now=T0 + 700, gates=Gates().as_dict())
    rec2 = DH.read_record(hand["unit"])
    rec2["continue_plan"] = p
    DH.write_record(rec2)
    make_run(at=T0 + 650, status="running")     # the Conductor relaunched it by hand first
    del LAUNCHES[:]
    r3 = LOC.run(hand["unit"], now=T0 + 700, launch_fn=fake_launch, gates=Gates().as_dict(), reader=open_reader())
    check("H: a hand relaunch already made means no continuation", not LAUNCHES and "already relaunched" in r3["why"],
          str(r3))
    old_note = make_run()
    p, _ = go(old_note, {"state": "claimed", "notes": [note(LEFT, T0 - 3600)]})
    check("A: a LEFT OPEN note older than the run's start is no reason (the run is owed, the old note not quoted)",
          p.get("kind") == "owed" and not p.get("note"), str(p))


def test_closed():
    rec = make_run()
    p, _ = go(rec, {"state": "done", "notes": [note(LEFT, T0 + 500)]})
    check("B: a closed item is never continued", p["act"] == "none" and not LAUNCHES, str(p))


def test_lane():
    rec = make_run(item=LANE[0], brief=LANE_BRIEF)
    check("C: lane tickets are read off the brief", LOC.lane_tickets_of(rec) == LANE, str(LOC.lane_tickets_of(rec)))
    lane_states = {LANE[0]: "done", LANE[1]: "proposed", LANE[2]: "proposed", LANE[3]: "claimed"}
    p, _ = go(rec, {"state": "done", "notes": []}, states=states_for("done", lane_states))
    check("C: a lane with open tickets is continued", p["act"] == "continue" and len(LAUNCHES) == 1, str(p))
    if LAUNCHES:
        L = LAUNCHES[0]
        check("C: on the first open lane ticket", L["item"] == LANE[1], L["item"])
        check("C: the header lists every open ticket and not the closed one",
              all(t in L["brief"].split("---- the previous run's brief")[0] for t in LANE[1:])
              and LANE[0] not in L["brief"].split("Still open:")[1].split("\n")[0], L["brief"][:600])
    rec2 = make_run(item=LANE[0], brief=LANE_BRIEF)
    p, _ = go(rec2, {"state": "done", "notes": []}, states=states_for("done", {t: "done" for t in LANE}))
    check("C: a lane with every ticket closed is not continued", p["act"] == "none", str(p))
    plain = make_run(brief="Fix it. See also:\n- `OPS_WATCH_FIX_BLIND_READINGS_STILL_ZERO` for context\n")
    check("C: a bulleted id in a brief that is not a lane names no lane", LOC.lane_tickets_of(plain) == [],
          str(LOC.lane_tickets_of(plain)))


LANDING_REPO = os.path.join(TMP, "landing_repo")


def _git(*args, env=None):
    import subprocess
    return subprocess.run(["git"] + list(args), cwd=LANDING_REPO, capture_output=True, text=True, check=True,
                          env=dict(os.environ, **(env or {})), stdin=subprocess.DEVNULL)


def land(at, subject, path="src/work.txt"):
    """One commit on the test repo's origin/main at the fake time `at` (committer date), touching `path`."""
    if not os.path.isdir(os.path.join(LANDING_REPO, ".git")):
        os.makedirs(LANDING_REPO, exist_ok=True)
        _git("init", "-q")
        _git("config", "user.email", "selftest@example.invalid")
        _git("config", "user.name", "selftest")
    f = os.path.join(LANDING_REPO, path)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "a", encoding="utf-8") as fh:
        fh.write("%s %s\n" % (at, subject))
    stamp = "@%d +0000" % int(at)
    _git("add", "--", path)
    _git("commit", "-q", "-m", subject, "--", path, env={"GIT_COMMITTER_DATE": stamp, "GIT_AUTHOR_DATE": stamp})
    _git("update-ref", "refs/remotes/origin/main", "HEAD")


def landing_gates(repo=LANDING_REPO):
    """The real landing look (LOC.landed) on the test repo, with no fetch; every other gate faked open."""
    return dict(Gates().as_dict(), landed=lambda rec, now: LOC.landed(rec, now, repo=repo, fetch=False))


def t_a_continuation_that_landed_is_continued_without_a_count():
    """2026-12-03: the Ignition builder's chain had three continuations in the day, each landing 16-31 commits; the
    fourth was refused by the old count of three (DETACHED_CONTINUE_LIMIT_REACHED) and no builder ran for 3 h 17 min.
    A continuation that landed a work commit naming its item is continued again, whatever the count."""
    item = "RIMMANDRAKE_LANDING_TEST_EACH_SEGMENT_LANDS"
    base = T0 + 70000
    root = make_run(item=item, at=base)
    land(base + 300, "%s: segment 0 work" % item)
    prev = root
    for n in range(1, 5):
        at = base + n * 1000
        rec = make_run(item=item, at=at, continued_from=prev["unit"], continue_root=root["unit"],
                       continue_root_item=item, continue_n=n)
        land(at + 300, "%s: segment %d work" % (item, n))
        prev = rec
        if n < 3:
            continue
        open(LOG, "w").close()
        p, _ = go(rec, {"state": "claimed", "notes": [dict(note(LEFT, at + 500), id=item)]}, gates=landing_gates(),
                  now=at + 700)
        check("a-continuation-that-landed-is-continued-without-a-count: continuation %d after %d that each landed"
              % (n + 1, n), p["act"] == "continue" and LAUNCHES and LOC.ALARM_ID not in log_text(), str(p))


CLAIMS_PROGRESS = "LEFT OPEN: part 2 holds at 1a2b3c4d; parts 3-5 are left"     # a note that reads as work moved on


def t_a_continuation_that_landed_nothing_is_an_alarm():
    """A continued run that landed no work commit on origin/main (only ledger notes, only another item's commits, or
    commits from before it began) is not continued again: the Conductor log gets the alarm line, nothing launches."""
    item = "RIMMANDRAKE_LANDING_TEST_SEGMENT_LANDS_NOTHING"
    base = T0 + 80000
    land(base - 50, "%s: work landed before the continuation began" % item)
    first = make_run(item=item, at=base - 1000)
    rec = make_run(item=item, at=base, continued_from=first["unit"], continue_root=first["unit"],
                   continue_root_item=item, continue_n=1)
    land(base + 200, "ledger: %s note" % item, path="infrastructure/state/ledger/events/BENCH.jsonl")
    land(base + 250, "RIMMANDRAKE_SOME_OTHER_ITEM_ENTIRELY: its own work")
    land(base + 650, "%s: work another run published after this one ended (ended %d)" % (item, base + 600))
    open(LOG, "w").close()
    p, res = go(rec, {"state": "claimed", "notes": [dict(note(CLAIMS_PROGRESS, base + 500), id=item)]},
                gates=landing_gates(), now=base + 700)
    check("a-continuation-that-landed-nothing-is-an-alarm: no launch", p["act"] == "alarm" and not LAUNCHES, str(p))
    check("a-continuation-that-landed-nothing-is-an-alarm: the alarm line carries the fixed id and the item",
          LOC.ALARM_ID in log_text() and item in log_text() and "landed no" in log_text(), log_text()[-400:])
    # the first run of a chain is no continuation: it is continued once though it landed nothing
    lone = make_run(item="RIMMANDRAKE_LANDING_TEST_FIRST_RUN_LANDS_NOTHING", at=base + 2000)
    p, _ = go(lone, {"state": "claimed", "notes": [dict(note(LEFT, base + 2500), id=lone["item"])]},
              gates=landing_gates(), now=base + 2700)
    check("a-continuation-that-landed-nothing-is-an-alarm: a chain's first run is still continued once",
          p["act"] == "continue", str(p))
    # a landing that cannot be read is a named no: the alarm names it UNMEASURED
    blind = make_run(item=item, at=base + 3000, continued_from=first["unit"], continue_root=first["unit"],
                     continue_root_item=item, continue_n=2)
    open(LOG, "w").close()
    p, _ = go(blind, {"state": "claimed", "notes": [dict(note(CLAIMS_PROGRESS, base + 3500), id=item)]},
              gates=landing_gates(repo=os.path.join(TMP, "no_such_repo")), now=base + 3700)
    check("a-continuation-that-landed-nothing-is-an-alarm: a landing it could not read is the alarm, UNMEASURED",
          p["act"] == "alarm" and "UNMEASURED" in p.get("why", "") and not LAUNCHES, str(p))
    # a stuck continuation that landed nothing climbs the effort ladder: the ladder is its own guard, and its end is
    # the Conductor (ladder_step)
    stuck = make_run(item=item, at=base + 4000, continued_from=first["unit"], continue_root=first["unit"],
                     continue_root_item=item, continue_n=3)
    p, _ = go(stuck, {"state": "claimed", "notes": [dict(note(LEFT, base + 4500), id=item)]}, gates=landing_gates(),
              now=base + 4700)
    check("a-continuation-that-landed-nothing-is-an-alarm: a stuck one climbs the effort ladder instead",
          p["act"] == "continue" and (p.get("ladder") or {}).get("step") == "effort", str(p))
    # a-killed-continuation-spends-no-slot (failure_class page): continuations killed by a fleet stop stop nothing later
    kitem = "RIMMANDRAKE_LANDING_KILLED_ITEM_FLEET_STOP"
    for i in range(3):
        make_run(item=kitem, at=base + 5000 + i * 100, continued_from="k%d" % i, continue_root_item=kitem,
                 continue_n=i + 1, status="finished", result="killed: signal (exited 143)")
    p, _ = go(make_run(item=kitem, at=base + 5400, continued_from="k2", continue_root_item=kitem, continue_n=4),
              {"state": "claimed", "notes": [dict(note(CLAIMS_PROGRESS, base + 5500), id=kitem)]}, now=base + 5700)
    check("a-killed-continuation-spends-no-slot", p["act"] == "continue", str(p))


def capped_out():
    return {"type": "result", "subtype": "error_max_budget_usd", "is_error": True, "session_id": "s-1",
            "stopped_by": "spend_watchdog", "result": "Stopped by spend_watchdog."}


CAP_ITEM = "RIMMANDRAKE_CAP_TEST_ITEM_STOPPED_MIDJOB"


def test_capped():
    rec = make_run(item=CAP_ITEM, result="exit-code/claude-error (exited 1)", out=capped_out())
    check("E: the watchdog stop is recognised", LOC.capped(rec), str(rec))
    p, _ = go(rec, {"state": "claimed", "notes": [note(LEFT, T0 + 500)]})
    check("E: a capped run without the opt-in is not continued", p["act"] == "none" and not LAUNCHES, str(p))
    rec = make_run(item=CAP_ITEM, result="exit-code/claude-error (exited 1)", out=capped_out(), continue_on_cap=1,
                   at=T0 + 20000)
    p, _ = go(rec, {"state": "claimed", "notes": []}, now=T0 + 20700)
    check("E: with --continue-on-cap 1 it is continued once", p["act"] == "continue" and len(LAUNCHES) == 1, str(p))
    if LAUNCHES:
        check("E: its header names no spend", not SPEND.search(LAUNCHES[0]["brief"]), LAUNCHES[0]["brief"][:400])
        x = LAUNCHES[0].get("extra") or {}
        check("E: the continuation carries the opt-in used", x.get("continue_on_cap") == 1
              and x.get("cap_continues_used") == 1, str(x))
        nxt = DH.read_record("rm-detached-bench-cont-1")
        nxt.update(result="exit-code/claude-error (exited 1)", status="finished", out=rec["out"], err=rec["err"],
                   brief_src=rec["brief_src"], clone=rec["clone"], ended=T0 + 900)
        DH.write_record(nxt)
        p, _ = go(nxt, {"state": "claimed", "notes": []}, now=T0 + 20950)
        check("E: a second cap stop with the opt-in spent is not continued", p["act"] == "none", str(p))
    failed = make_run(result="exit-code/claude-error (exited 1)")
    p, _ = go(failed, {"state": "claimed", "notes": [note(LEFT, T0 + 500)]})
    check("E: a failed run (not a cap stop) is not continued", p["act"] == "none", str(p))


def test_killed_voided():
    rec = make_run(result="killed: signal (killed TERM)", out={})
    p, _ = go(rec, {"state": "claimed", "notes": [note(LEFT, T0 + 500)]})
    check("F: a killed run is never continued, and says why", p["act"] == "none" and not LAUNCHES
          and p["why"].startswith("killed runs are never continued"), str(p))
    rec = make_run(result="killed: pipe stop --kill", out={}, continue_on_cap=3)
    p, _ = go(rec, {"state": "claimed", "notes": [note(LEFT, T0 + 500)]})
    check("F: a killed run is never continued, opt-in or not", p["act"] == "none" and p["why"].startswith("killed runs are never continued"), str(p))
    rec = make_run()
    p, _ = go(rec, {"state": "claimed", "notes": [note(LEFT, T0 + 500)]}, gates=Gates(voided=[rec["unit"]]))
    check("F: a voided run is never continued", p["act"] == "none" and not LAUNCHES, str(p))


def test_gates():
    env = {"RM_CONTROL_MOD": "Graffiti"}
    for what, g in (("an owner-held mod", Gates(held="HELD BY OWNER: Graffiti")),
                    ("a paused pipeline", Gates(paused="PIPELINE PAUSED (all): by hand")),
                    ("a `pipe off` switch", Gates(blocked="off by control: all"))):
        rec = make_run(env=env)
        p, _ = go(rec, {"state": "claimed", "notes": [note(LEFT, T0 + 500)]}, gates=g)
        check("G: %s is never continued" % what, p["act"] == "none" and not LAUNCHES, str(p))
    # a gate that turns on between finish and the continuation step stops it too
    rec = make_run(env=env)
    p = LOC.plan(rec, {"state": "claimed", "notes": [note(LEFT, T0 + 500)]}, {}, now=T0 + 700, gates=Gates().as_dict())
    rec = DH.read_record(rec["unit"])
    rec["continue_plan"] = p
    DH.write_record(rec)
    del LAUNCHES[:]
    r = LOC.run(rec["unit"], now=T0 + 730, launch_fn=fake_launch, gates=Gates(held="HELD BY OWNER").as_dict(), reader=open_reader())
    check("G: a hold set after finish stops the continuation step", not LAUNCHES and r["act"] == "none", str(r))
    def boom(mod):
        raise RuntimeError("store unreadable")
    g = Gates().as_dict()
    g["paused"] = boom
    rec = make_run(env=env)
    p = LOC.plan(rec, {"state": "claimed", "notes": [note(LEFT, T0 + 500)]}, {}, now=T0 + 700, gates=g)
    check("G: an unreadable gate is a named no, never a launch", p["act"] == "none" and "could not" in p["why"], str(p))


def test_finish_kicks():
    """finish computes the plan with the clone it has and starts the continuation unit only when one is owed."""
    calls = []

    class R(object):
        def __init__(self, out=""):
            self.returncode, self.stdout, self.stderr = 0, out, ""

    def runner(argv, **kw):
        calls.append(list(argv))
        return R("PUBLISHED abcdef1234567")
    clone = os.path.join(TMP, "clones", "finishclone")
    os.makedirs(clone, exist_ok=True)
    for got, want in ((({"state": "claimed", "notes": [note(LEFT, T0 + 500)]}), True),
                      (({"state": "done", "notes": [note(LEFT, T0 + 500)]}), False)):
        del calls[:]
        rec = make_run(status="running", clone=clone)
        rec["status"] = "running"
        rec.pop("result")
        DH.write_record(rec)
        kicked = []
        DH.finish(rec["unit"], now=T0 + 700, env={"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"},
                  runner=runner, item_reader=lambda c, i, g=got: g, waker=lambda *a: None,
                  continuer=lambda r, p: kicked.append((r["unit"], p["act"])) or "continue kicked")
        after = DH.read_record(rec["unit"])
        check("I: finish %s the continuation (%s)" % ("kicks" if want else "does not kick", got["state"]),
              bool(kicked) == want and (after.get("continue_plan", {}).get("act") == "continue") == want,
              "%s %s" % (kicked, after.get("continue_plan")))
    argv = LOC.kick_argv({"unit": "rm-detached-bench-x-1", "state": STATE, "seat": "BENCH", "clone": clone})
    check("I: the kick is its own --no-block unit running `run --unit`",
          "--no-block" in argv and "--unit" not in argv[:argv.index("--")] and argv[-3:] == ["run", "--unit",
                                                                                             "rm-detached-bench-x-1"],
          str(argv))
    scripts = argv[argv.index("-c") + 2:len(argv) - 1 - argv[::-1].index("--")]     # the resolver's own `--`
    check("I: the step never runs first from the run's own clone (its return deletes it)",
          scripts and not scripts[0].startswith(clone + "/"), str(scripts))


def t_the_continuation_carries_the_machine_settings():
    """The kick's unit launches the continuation, whose unit takes the machine's settings from the kick's environment
    (DH.machine_setenv). SteveDesktop 2026-12-10: a kick without them started a resumed run whose publishes made two
    5.7 GB check trees in ~/rm/treecheck-kept on the 80 GB work disk, not in RM_TREECHECK_KEPT_ROOT, and the pool read
    SHORT (LIVE_RESTORE_RM_POOL_ROOM)."""
    clone = os.path.join(TMP, "clones", "kickenv")
    os.makedirs(clone, exist_ok=True)
    settings = {name: "fixture-%d" % i for i, name in enumerate(DH.MACHINE_ENV)}
    with patch.dict(os.environ, settings):
        argv = LOC.kick_argv({"unit": "rm-detached-bench-x-1", "state": STATE, "seat": "BENCH", "clone": clone})
    head = argv[:argv.index("--")]
    pairs = set(zip(head, head[1:]))
    missing = [name for name, value in settings.items() if ("--setenv", "%s=%s" % (name, value)) not in pairs]
    check("the-continuation-carries-the-machine-settings: the kick's unit carries them into the continuation's launch",
          not missing, str(missing))


def test_launch_records_opt_in():
    calls = []

    class R(object):
        returncode, stdout, stderr = 0, "", ""

    def runner(argv, **kw):
        calls.append(argv)
        if argv[:2] == ["git", "grep"]:     # the origin check: the item is filed on origin/main
            r = R()
            r.stdout = json.dumps({"seat": "BENCH", "event": "file", "id": ITEM}, separators=(",", ":"))
            return r
        return R()
    clone = os.path.join(TMP, "clones", "launchclone")
    os.makedirs(clone, exist_ok=True)
    os.makedirs(os.path.join(clone, "src", "RimMandrake", "Utils"), exist_ok=True)   # a clone a unit can start in
    open(os.path.join(clone, "src", "RimMandrake", "Utils", "claude_bounded.sh"), "w").close()
    import role_launch
    import subprocess
    orig = role_launch.unit_state
    role_launch.unit_state = lambda unit, runner=subprocess.run: "not-found"
    import run_host
    bind = run_host.bind_account
    try:
        # the login at launch is the test's own reading: ./publish refuses a check that reads the live account. It
        # follows the picked account, which comes from the machine (SteveDesktop picks "steven": a fixed "system" was
        # refused there, red on origin/main 2026-12-10)
        with patch.object(run_host, "bind_account", side_effect=lambda picked: bind(picked, lambda: picked or "system")):
            rc, text = DH.launch("BENCH", ITEM, "Build it.", "opus", None, 5, now=T0 + 5000, runner=runner,
                                 known={ITEM}, clone=clone, events_dir=os.path.join(TMP, "events"),
                                 skip_launch_checks="selftest", extra={"continue_on_cap": 2})
    finally:
        role_launch.unit_state = orig
    m = re.match(r"DETACHED (\S+)", text or "")
    rec = DH.read_record(m.group(1)) if m else {}
    check("I: launch records --continue-on-cap on the run", rc == 0 and rec.get("continue_on_cap") == 2, text[:300])
    out = []
    import io
    import contextlib
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            DH.main(["launch", "--seat", "BENCH", "--item", "NOPE_NOT_AN_ITEM_HERE", "--brief", "b",
                     "--continue-on-cap", "x"])
    except SystemExit as e:
        out.append(e.code)
    check("I: --continue-on-cap takes a number", out == [2], str(out))


def test_waiting():
    """A LEFT OPEN item under a dated `rimflow wait` still ahead is not continued; past its date it is."""
    rec = make_run(at=T0 + 20)
    got = {"state": "doing", "notes": [note(LEFT, T0 + 500)], "wait_until": DH.iso(T0 + 3 * 86400)}
    p = LOC.plan(rec, got, {}, now=T0 + 700, gates=Gates().as_dict())
    check("W: a running wait plans no continuation", p["act"] == "none" and "wait" in p["why"], str(p))
    got["wait_until"] = DH.iso(T0 + 600)
    p = LOC.plan(make_run(at=T0 + 21), got, {}, now=T0 + 700, gates=Gates().as_dict())
    check("W: a wait past its date continues", p["act"] == "continue", str(p))


# ---------------------------------------------------------------- design/specs/2026-11-19-run-end-continue/boundary.md
OWED_ITEM = "RIMMANDRAKE_OWED_TEST_ITEM_LEFT_SILENT"


def t_an_owed_run_is_continued_to_close_or_say():
    rec = make_run(item=OWED_ITEM, at=T0 + 40000)
    p, _ = go(rec, {"state": "claimed", "notes": []}, now=T0 + 40700)
    check("an-owed-run-is-continued-to-close-or-say: planned", p["act"] == "continue" and p.get("kind") == "owed",
          str(p))
    check("an-owed-run-is-continued-to-close-or-say: one launch", len(LAUNCHES) == 1, str(LAUNCHES)[:300])
    if LAUNCHES:
        L = LAUNCHES[0]
        head = L["brief"].split("---- the previous run's brief")[0]
        check("an-owed-run-is-continued-to-close-or-say: the header asks for a close on its sha or a LEFT OPEN note",
              "--sha" in head and "LEFT OPEN:" in head and "nothing" in head.lower(), head)
        check("an-owed-run-is-continued-to-close-or-say: no spend in the header", not SPEND.search(head), head)
        check("an-owed-run-is-continued-to-close-or-say: the new run is of kind owed",
              (L.get("extra") or {}).get("continue_kind") == "owed", str(L.get("extra")))


def t_an_owed_continuation_that_ends_owed_again_is_an_alarm():
    rec = {"unit": "rm-detached-bench-owed-first"}
    again = make_run(item=OWED_ITEM + "_AGAIN", at=T0 + 41000, continued_from=rec["unit"], continue_kind="owed",
                     continue_root_item=OWED_ITEM + "_AGAIN", continue_n=1)
    open(LOG, "w").close()
    p, _ = go(again, {"state": "claimed", "notes": []}, now=T0 + 41700)
    check("an-owed-continuation-that-ends-owed-again-is-an-alarm", p["act"] == "alarm" and not LAUNCHES
          and LOC.ALARM_ID in log_text(), "%s | %s" % (p, log_text()[-200:]))


def t_a_left_open_in_the_result_counts_as_the_note():
    text = ("Did step one. Spend was about $6.3 of the $20 bound. LEFT OPEN: step 2 is not done. It used 2,298,311 "
            "weighted tokens. Then step 3 needs a live visit.")
    rec = make_run(item=OWED_ITEM + "_RES", at=T0 + 42000, out={"result": text, "usage": {}})
    check("a-left-open-in-the-result-counts-as-the-note: owed_close says nothing",
          DH.owed_close(rec, "claimed", []) == "", DH.owed_close(rec, "claimed", []))
    p, _ = go(rec, {"state": "claimed", "notes": []}, now=T0 + 42700)
    check("a-left-open-in-the-result-counts-as-the-note: continued, not as owed",
          p["act"] == "continue" and p.get("kind") != "owed", str(p))
    check("a-left-open-in-the-result-counts-as-the-note: one launch", len(LAUNCHES) == 1, str(LAUNCHES)[:300])
    if LAUNCHES:
        head = LAUNCHES[0]["brief"].split("---- the previous run's brief")[0]
        check("a-left-open-in-the-result-counts-as-the-note: the header quotes it",
              "step 2 is not done" in head and "needs a live visit" in head, head)
        check("a-left-open-in-the-result-counts-as-the-note: without its spend sentences",
              "$" not in head and "weighted tokens" not in head, head)
        check("a-left-open-in-the-result-counts-as-the-note: the quote starts at LEFT OPEN:",
              "Did step one" not in head, head)


def t_a_left_open_mention_inside_a_sentence_is_not_a_note():
    """RIMMANDRAKE_FIX_LEFT_OPEN_PARSE_READS_ITS_OWN_DENIAL: run ...-1795144073 wrote "(no `LEFT OPEN:` note; ...)" and
    was continued with the carry-on brief, quoting its own denial. Red on db268445c0 (3 of 6)."""
    cases = [
        ("stays `doing` (no `LEFT OPEN:` note; its summary is below).", ""),
        ("LEFT OPEN: rerun mutants\nstill owed\n\nbye", "LEFT OPEN: rerun mutants\nstill owed"),
        ("Done.\n\nLEFT OPEN: two tickets\n\nend", "LEFT OPEN: two tickets"),
        ("Done.\n**LEFT OPEN:** two tickets", "**LEFT OPEN:** two tickets"),
        ("mentions no `LEFT OPEN:` note.\n\nLEFT OPEN: real one", "LEFT OPEN: real one"),
        ("", ""),
    ]
    for text, want in cases:
        rec = make_run(item=OWED_ITEM + "_DENY", at=T0 + 42900, out={"result": text, "usage": {}})
        got = DH.result_left_open(rec)
        check("a-left-open-in-the-result-counts-as-the-note: %r -> %r" % (text[:30], want[:30]), got == want,
              repr(got[:80]))
    rec = make_run(item=OWED_ITEM + "_DENY", at=T0 + 42900,
                   out={"result": "Item stays `doing` (no `LEFT OPEN:` note; its summary is below).", "usage": {}})
    check("a-left-open-in-the-result-counts-as-the-note: a denial leaves the run owed",
          DH.owed_close(rec, "claimed", []) != "", "owed_close said nothing")


def _transcript(clone, sid, turns):
    """A session transcript in the shape claude writes: each turn's assistant text, then a stop_hook_summary."""
    cfg = os.path.join(TMP, "claude_cfg")
    d = os.path.join(cfg, "projects", re.sub(r"[^A-Za-z0-9]", "-", clone))
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, sid + ".jsonl"), "w", encoding="utf-8") as f:
        for i, text in enumerate(turns):
            if i:
                f.write(json.dumps({"type": "user", "message": {"role": "user", "content": "<task-notification>"}})
                        + "\n")
            f.write(json.dumps({"type": "assistant", "isSidechain": False, "message": {"role": "assistant",
                    "content": [{"type": "tool_use", "name": "Bash", "input": {}}]}}) + "\n")
            f.write(json.dumps({"type": "assistant", "isSidechain": False, "message": {"role": "assistant",
                    "content": [{"type": "text", "text": text}]}}) + "\n")
            f.write(json.dumps({"type": "system", "subtype": "stop_hook_summary"}) + "\n")
    return cfg


def t_a_late_remark_keeps_the_report():
    """RIMMANDRAKE_KEEP_RUN_REPORT_WHEN_LATE_REMARK_FOLLOWS: two runs of 2026-11-19 (8:15 and 8:41 PM PST) wrote a full
    report, then a background watch ended and the run said one more line; out.json held only that line."""
    report = "Done: four items closed.\n\nLEFT OPEN: the in-game visit is owed."
    late = "The background wait loop was stopped at its time limit. It doesn't matter."
    item = OWED_ITEM + "_LATE"
    clone = os.path.join(TMP, "clones", item + ".det")
    cfg = _transcript(clone, "sess-late-1", [report, late])
    old = os.environ.get("CLAUDE_CONFIG_DIR")
    os.environ["CLAUDE_CONFIG_DIR"] = cfg
    try:
        rec = make_run(item=item, at=T0 + 43500, out={"result": late, "result_index": 1, "session_id": "sess-late-1",
                                                      "usage": {}})
        got = DH.run_report(rec) if hasattr(DH, "run_report") else ""
        check("a-late-remark-keeps-the-report: the report comes first, then the late line",
              got.startswith("Done: four items closed.") and got.rstrip().endswith("It doesn't matter."), repr(got))
        check("a-late-remark-keeps-the-report: its LEFT OPEN is read", DH.result_left_open(rec).startswith(
              "LEFT OPEN: the in-game visit is owed."), repr(DH.result_left_open(rec)))
        tail = DH.outcome(rec, {"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"})[2]
        check("a-late-remark-keeps-the-report: the ended line carries the report", "four items closed" in tail, tail)
        one = make_run(item=item, at=T0 + 43600, out={"result": "only turn", "session_id": "sess-none", "usage": {}})
        check("a-late-remark-keeps-the-report: a one-turn run reads its result as before",
              (DH.run_report(one) if hasattr(DH, "run_report") else "") == "only turn")
        lost = make_run(item=item, at=T0 + 43700, out={"result": late, "result_index": 1, "session_id": "sess-gone",
                                                       "usage": {}})
        got = DH.run_report(lost) if hasattr(DH, "run_report") else ""
        check("a-late-remark-keeps-the-report: an unreadable transcript says so beside the last result",
              late in got and "UNMEASURED" in got, repr(got))
    finally:
        if old is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = old


def t_a_lane_ticket_under_a_running_wait_is_skipped():
    future, past = DH.iso(T0 + 9 * 86400), DH.iso(T0 - 600)
    rec = make_run(item=LANE[0], brief=LANE_BRIEF, at=T0 + 43000)
    lane_states = {LANE[0]: "done", LANE[1]: {"state": "proposed", "wait_until": future},
                   LANE[2]: {"state": "proposed", "wait_until": past}, LANE[3]: "claimed"}
    p, _ = go(rec, {"state": "done", "notes": []}, states=states_for("done", lane_states), now=T0 + 43700)
    check("a-lane-ticket-under-a-running-wait-is-skipped: the next unwaited ticket", p.get("target") == LANE[2], str(p))
    rec = make_run(item=LANE[0], brief=LANE_BRIEF, at=T0 + 44000)
    waiting = {LANE[0]: "done"}
    waiting.update({t: {"state": "proposed", "wait_until": future} for t in LANE[1:]})
    p, _ = go(rec, {"state": "done", "notes": []}, states=states_for("done", waiting), now=T0 + 44700)
    check("a-lane-ticket-under-a-running-wait-is-skipped: every one waits -> none", p["act"] == "none"
          and "wait" in p["why"] and not LAUNCHES, str(p))


def _planned(rec, got, lane=None, now=T0 + 700):
    p = LOC.plan(rec, got, lane or {}, now=now, gates=Gates().as_dict())
    r = DH.read_record(rec["unit"])
    r["continue_plan"] = p
    DH.write_record(r)
    del LAUNCHES[:]
    return p


def t_the_step_rereads_the_target_before_launch():
    for what, reader, want in (("closed since", open_reader("done"), "done"),
                               ("now waiting", open_reader("claimed", DH.iso(T0 + 9 * 86400)), "wait"),
                               ("unreadable", lambda t: None, "could not")):
        rec = make_run(at=T0 + 45000)
        _planned(rec, {"state": "claimed", "notes": [note(LEFT, T0 + 45500)]}, now=T0 + 45700)
        r = LOC.run(rec["unit"], now=T0 + 45730, launch_fn=fake_launch, gates=Gates().as_dict(), reader=reader)
        check("the-step-rereads-the-target-before-launch: %s" % what, not LAUNCHES and r["act"] == "none"
              and want in r["why"], str(r))


def t_launch_checks_are_skipped_only_for_the_same_item():
    rec = make_run(item=LANE[0], brief=LANE_BRIEF, at=T0 + 46000)
    lane_states = {LANE[0]: "done", LANE[1]: "proposed", LANE[2]: "proposed", LANE[3]: "claimed"}
    go(rec, {"state": "done", "notes": []}, states=states_for("done", lane_states), now=T0 + 46700)
    check("launch-checks-are-skipped-only-for-the-same-item: another ticket runs its checks",
          LAUNCHES and LAUNCHES[0]["item"] == LANE[1] and not LAUNCHES[0].get("skip_launch_checks"),
          str(LAUNCHES and LAUNCHES[0].get("skip_launch_checks")))
    rec = make_run(at=T0 + 47000)
    go(rec, {"state": "claimed", "notes": [note(LEFT, T0 + 47500)]}, now=T0 + 47700)
    check("launch-checks-are-skipped-only-for-the-same-item: its own item skips them",
          LAUNCHES and LAUNCHES[0].get("skip_launch_checks"), str(LAUNCHES[:1])[:200])


def t_an_open_lane_item_is_its_own_target():
    own = "RIMMANDRAKE_LANE_OWN_ITEM_STILL_OPEN"
    rec = make_run(item=own, brief=LANE_BRIEF, at=T0 + 48000)
    lane_states = {LANE[0]: "done", LANE[1]: "proposed", LANE[2]: "proposed", LANE[3]: "claimed"}
    p, _ = go(rec, {"state": "claimed", "notes": []}, states=states_for("claimed", lane_states), now=T0 + 48700)
    check("an-open-lane-item-is-its-own-target", p.get("target") == own and LAUNCHES
          and LANE[1] in LAUNCHES[0]["brief"].split("---- the previous run's brief")[0], str(p))


def t_an_alarm_whose_log_write_failed_is_retried():
    rec = make_run(item="RIMMANDRAKE_ALARM_RETRY_TEST_ITEM_LOG_DOWN", at=T0 + 50000)
    p = {"unit": rec["unit"], "item": rec["item"], "act": "alarm", "why": "test"}
    orig = DH.conductor_line

    def down(*a, **k):
        raise OSError("disk full")
    DH.conductor_line = down
    try:
        r = LOC.alarm(rec, p, T0 + 50700)
    finally:
        DH.conductor_line = orig
    after = DH.read_record(rec["unit"])
    check("an-alarm-whose-log-write-failed-is-retried: no alarm mark", r["act"] == "alarm_failed"
          and not after.get("continue_alarm") and "disk full" in str(r), "%s %s" % (r, after.get("continue_alarm")))
    r = LOC.alarm(rec, p, T0 + 50800)
    check("an-alarm-whose-log-write-failed-is-retried: the next pass raises it", r["act"] == "alarmed"
          and DH.read_record(rec["unit"]).get("continue_alarm"), str(r))


def t_the_alarm_honours_the_run_root():
    rec = make_run(item="RIMMANDRAKE_ALARM_ROOT_TEST_ITEM_ELSEWHERE", at=T0 + 50050)
    p = {"unit": rec["unit"], "item": rec["item"], "act": "alarm", "why": "test"}
    with tempfile.TemporaryDirectory(prefix="loc_root_") as root:
        rr = dict(rec, unit="rm-detached-bench-rootonly-1")
        DH.write_record(rr, root)
        LOC.alarm(rr, dict(p, unit=rr["unit"]), T0 + 50900, root=root)
        check("the-alarm-honours-the-run-root", (DH.read_record(rr["unit"], root) or {}).get("continue_alarm")
              and DH.read_record(rr["unit"]) is None
              and os.path.exists(os.path.join(DH.runs_dir(root), "left_open_continue.jsonl")), root)


def t_the_run_end_note_carries_no_spend_sentence():
    calls = []

    class R(object):
        returncode, stdout, stderr = 0, "PUBLISHED abcdef1234567", ""

    def runner(argv, **kw):
        calls.append(list(argv))
        return R()
    clone = os.path.join(TMP, "clones", "notespend")
    os.makedirs(clone, exist_ok=True)
    rec = make_run(status="running", clone=clone, at=T0 + 51000,
                   out={"result": "Visit 1 ran. Spend was about $21.6 of the $30 budget. Record at 99ff70d.", "usage": {}})
    rec.pop("result")
    DH.write_record(rec)
    DH.finish(rec["unit"], now=T0 + 51700, env={"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"},
              runner=runner, item_reader=lambda c, i: {"state": "done", "notes": []}, waker=lambda *a: None,
              continuer=lambda r, p: "none")
    notes = [a[a.index("--text") + 1] for a in calls if "note" in a and "--text" in a]
    check("the-run-end-note-carries-no-spend-sentence", notes and "Record at 99ff70d" in notes[0]
          and "$" not in notes[0] and "budget" not in notes[0], str(notes)[:300])


# ---- resume of the ended session (RIMMANDRAKE_LAUNCH_SIX_CONTEXT_KEEPING_CHANGES_FROM_THE_SCAN, report change 1)
PROJECTS = os.path.join(TMP, "projects")
SID = "11111111-2222-3333-4444-555555555555"


def resumable(**kw):
    """A run record on an item of its own (an earlier case's later run on ITEM would read as a relaunch)."""
    N[0] += 1
    kw.setdefault("item", "RIMMANDRAKE_RESUME_CASE_%d_OF_THE_SCAN" % N[0])
    return make_run(at=T0, **kw)


def plant_session(sid=SID, context=300000):
    """A transcript under the fake projects dir whose last main-thread turn read `context` tokens (None: no usage)."""
    d = os.path.join(PROJECTS, "-old-clone")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, sid + ".jsonl"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "message": {"content": "brief"}}) + "\n")
        if context is not None:
            f.write(json.dumps({"type": "assistant", "message": {"usage": {
                "input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": context - 20,
                "output_tokens": 10}}}) + "\n")
            f.write(json.dumps({"type": "assistant", "isSidechain": True, "message": {"usage": {
                "input_tokens": 999999}}}) + "\n")


def clear_continuations():
    """Each case stands alone: the fake launches of earlier cases (same item, later start) would read as a relaunch."""
    import glob
    for f in glob.glob(os.path.join(DH.runs_dir(), "rm-detached-bench-cont-*.json")):
        os.remove(f)


def resume_go(rec, now, checkpoint=LEFT):
    """plan at finish (gap 100 s), then the step at `now`, with the fake projects dir."""
    clear_continuations()
    del LAUNCHES[:]
    got = {"state": "claimed", "notes": [dict(note(checkpoint, T0 + 300), id=rec["item"])]}
    p = LOC.plan(rec, got, {}, now=T0 + 700, gates=Gates().as_dict())
    rec = DH.read_record(rec["unit"])
    rec["continue_plan"] = p
    DH.write_record(rec)
    return LOC.run(rec["unit"], now=now, launch_fn=fake_launch, gates=Gates().as_dict(), reader=open_reader(),
                   projects=PROJECTS)


# the resume-or-fresh choice: selftest_continuation_progress.py (design/specs/2026-11-21-live-sitting-context-burn/boundary.md)


def t_a_blind_role_never_resumes():
    plant_session(context=100000)
    cases = [("blind_challenge stage", dict(env={"RM_CONTROL_MOD": "Pyrelands", "RM_CONTROL_STAGE": "blind_challenge"})),
             ("BLIND judge item", dict(item="RIMMANDRAKE_JUDGE_PYRELANDS_BLIND_CYCLE_TWO")),
             ("fresh reader brief", dict(brief="# Fresh read of the probe page\n\nYou are a detached reader for the Conductor.")),
             ("second reader brief", dict(brief="# Second reader: check the rewritten designs\n\nRead them.")),
             ("examiner brief", dict(brief="# Exam\n\nYou are the examiner of this design; you did not write it.")),
             ("challenger brief", dict(brief="# Challenge\n\nYou are a blind challenger of the Designer's draft.")),
             ("coverage judge brief", dict(brief="# Coverage\n\nYou are the coverage judge of FlowWorks.")),
             ("judge brief", dict(brief="# Label claims\n\nYou are a detached judge for the Conductor."))]
    assignment = "Read the assigned files for this verdict."
    private = "The prior attempt concluded that the final check should pass."
    for name, kw in cases:
        kw["brief"] = kw.get("brief", "").rstrip() + "\n\n" + assignment
        rec = resumable(session=SID, **kw)
        r = resume_go(rec, T0 + 660, checkpoint="LEFT OPEN: " + private)
        L = LAUNCHES[-1] if LAUNCHES else {}
        ex = L.get("extra") or {}
        check("blind (%s): continued fresh" % name, r.get("act") == "continued" and not L.get("resume_session"),
              str((r, L.get("resume_session"))))
        check("blind (%s): why names the blind role" % name, "blind role" in str(ex.get("continue_fresh_why")), str(ex))
        brief = L.get("brief", "")
        check("blind (%s): only the original assignment carries forward" % name,
              assignment in brief and private not in brief, brief)
    # a builder whose brief only mentions a coverage judge as its subject is not a blind role
    rec = resumable(session=SID, brief="# Prove two coverage-judge faults\n\nYou are a detached builder. Fix the "
                                      "coverage judge's blind spot.")
    resume_go(rec, T0 + 660)
    check("a builder about the coverage judge still resumes", LAUNCHES and LAUNCHES[-1].get("resume_session") == SID,
          str(LAUNCHES[-1].get("extra") if LAUNCHES else None))


def t_a_builder_heading_about_blindness_keeps_its_checkpoint():
    brief = "# Fix blind boundary in left_open_continue.py\n\nRepair the continuation code."
    plant_session(context=300000)
    for sid, want_resume in ((SID, True), ("no-transcript-here", False)):
        rec = resumable(session=sid, brief=brief)
        res = resume_go(rec, T0 + 660)
        launch = LAUNCHES[-1] if LAUNCHES else {}
        check("a-builder-heading-about-blindness-keeps-its-checkpoint: " + ("resume" if want_resume else "fresh"),
              res.get("act") == "continued" and bool(launch.get("resume_session")) == want_resume
              and LEFT in launch.get("brief", "") and not (launch.get("env") or {}).get("RM_FRESH_ROLE"),
              str(launch.get("extra")))


# ---------------------------------------------------------------- a run that a Conductor stop order ended
# RIMMANDRAKE_CONTINUE_A_RUN_THE_CONDUCTOR_STOPPED_VOIDED_MEANS_NO_CARRY_ON (2:23 PM PST 2026-11-24): two runs stopped
# at an easy spot for the account switch wrote LEFT OPEN notes and read "the run is voided"; the Conductor relaunched
# both by hand. These use the real control store (a test's own file) and the real `pipe stop`.
STOP_GATES = {"paused": lambda mod: None, "held": lambda mod: None}


def stopped_run(at, mode="at_easy_spot", then=None, item_scope=False, **kw):
    import control as C
    rec = make_run(at=at, **kw)
    a = C.admit({"family": "detached", "unit": rec["unit"], "item": rec["item"]})
    C.condition(a["run"])
    extra = {} if then is None else {"then": then}
    C.stop("item:" + rec["item"] if item_scope else rec["unit"], mode, "the account switch waits for every live run",
           escalator=lambda *x: "-", **extra)
    C.ended(a["run"], "success/exited/0")
    return rec, a["run"]


def _plan_dir(name, notice):
    pd = os.path.join(TMP, name)
    os.makedirs(pd, exist_ok=True)
    with open(os.path.join(pd, "notice.json"), "w") as f:
        json.dump(notice, f)
    with open(os.path.join(pd, "log.jsonl"), "w") as f:
        f.write(json.dumps({"do": "normal", "at": notice["at"]}) + "\n")
    return pd


def switched_checkpoint(context, *, fresh_role=None):
    """Exercise the continuation and launch doors. Only systemd and the host login are simulated."""
    import control as C
    import run_host

    sid = "cccccccc-2222-3333-4444-%012d" % N[0]
    if context is not None:
        plant_session(sid, context)
    env = {"RM_PICKED_ACCOUNT": "old-account", "RM_ATTEMPT_ID": "old-remote-attempt"}
    if fresh_role:
        env["RM_FRESH_ROLE"] = fresh_role
    rec = resumable(env=env, brief="Read the assigned files.", account="old-account",
                    out={"session_id": sid, "result": "saved", "usage": {}})
    now = rec["at"] + 700
    gates = Gates().as_dict()
    checkpoint = "LEFT OPEN: the account switch interrupted this run. Prior attempt's private conclusion."
    _planned(rec, {"state": "doing", "notes": [dict(note(checkpoint, now - 60), id=rec["item"])]}, now=now)
    drain = _plan_dir(rec["unit"] + "-drain", {"state": "soft", "drain": True,
                                             "account": "old-account", "at": DH.iso(now)})
    switched = _plan_dir(rec["unit"] + "-switched", {"state": "none", "account": "new-account",
                                                    "at": DH.iso(now + 60)})
    clone = Path(TMP, "successors", rec["item"])
    bound = clone / "src/RimMandrake/Utils/claude_bounded.sh"
    bound.parent.mkdir(parents=True)
    bound.touch()
    admissions = []
    login = "old-account"
    bind = run_host.bind_account

    def runner(argv, **kwargs):
        if argv[:2] == ["git", "grep"]:
            event = json.dumps({"event": "file", "id": rec["item"]}, separators=(",", ":"))
            return CompletedProcess(argv, 0, event, "")
        return CompletedProcess(argv, 0, "", "")

    def admit(argv, spec, **kwargs):
        admissions.append((argv, spec))
        return CompletedProcess(argv, 0, "", "")

    def launch(*args, **kwargs):
        kwargs.update(runner=runner, known={rec["item"]}, clone=str(clone), events_dir=os.path.join(TMP, "events"))
        return DH.launch(*args, **kwargs)

    def step(at, plan_dir):
        return LOC.run(rec["unit"], now=at, gates=gates, reader=open_reader(), projects=PROJECTS,
                       plan_dir=plan_dir, launch_fn=launch)

    with (patch.object(C, "launch_unit", admit), patch.object(DH._RL(), "unit_state", return_value="not-found"),
          patch.object(run_host, "bind_account", side_effect=lambda picked: bind(picked, lambda: login))):
        with patch.dict(os.environ, {"RM_PICKED_ACCOUNT": login}):
            held = step(now + 10, drain)
        waited = DH.read_record(rec["unit"]).get("continue_waits")
        check("checkpoint parks without launching while the old account drains",
              waited and "waits for the account switch" in held.get("why", "") and not admissions, str(held))
        LOC.kick_waiting(now + 30, plan_dir=drain, gates=gates)
        check("the timed pass leaves a checkpoint parked during the drain", not admissions,
              str([spec["unit"] for _, spec in admissions]))
        login = "new-account"
        LOC.kick_waiting(now + 60, plan_dir=switched, gates=gates)
        unit = rec["unit"] + "-continue"
        kicks = [spec["unit"] for _, spec in admissions if spec["family"] == "left_open_continue"]
        check("the timed pass releases the checkpoint after the switch", kicks == [unit], str(kicks))
        with patch.dict(os.environ, {"RM_PICKED_ACCOUNT": login}):
            result = step(now + 61, switched)
            step(now + 62, switched)
    launches = [argv for argv, spec in admissions if spec["family"] == "detached"]
    child = DH.read_record(result["new"]) if result.get("act") == "continued" else {}
    check("one successor binds the new account with a new launch attempt",
          len(launches) == 1 and child.get("account") == login and child.get("attempt") != "old-remote-attempt",
          str(result))
    return child, launches[0] if launches else [], sid, checkpoint


def t_a_checkpoint_resumes_on_the_next_account():
    child, argv, sid, _ = switched_checkpoint(300000)
    copied = Path(DH.project_dir(child["clone"], PROJECTS), sid + ".jsonl") if child else None
    check("a-checkpoint-resumes-on-the-next-account",
          child.get("resume_session") == sid and "--resume" in argv and argv[argv.index("--resume") + 1] == sid
          and copied.is_file() and DH.context_tokens(copied) == 300000, str(child.get("continue_fresh_why")))


def t_an_unusable_checkpoint_starts_fresh():
    for context in (None, 350000):
        child, argv, _, checkpoint = switched_checkpoint(context)
        brief = Path(child["brief_src"]).read_text(encoding="utf-8") if child else ""
        why = "no transcript" if context is None else "at or over 350000"
        check("an-unusable-checkpoint-starts-fresh: %s" % why,
              argv and "--resume" not in argv and checkpoint in brief
              and why in child.get("continue_fresh_why", ""), str(child.get("continue_fresh_why")))


def t_a_blind_checkpoint_starts_fresh():
    child, argv, _, checkpoint = switched_checkpoint(100000, fresh_role="coverage judge")
    brief = Path(child["brief_file"]).read_text(encoding="utf-8") if child else ""
    check("a-blind-checkpoint-starts-fresh",
          argv and "--resume" not in argv and "coverage judge" in child.get("continue_fresh_why", "")
          and "Read the assigned files." in brief and checkpoint not in brief, str(child.get("continue_fresh_why")))


def t_a_drain_at_launch_parks_the_checkpoint_again():
    """The initial account check can pass before the launch door observes a new drain."""
    rec = resumable(session=SID)
    now = rec["at"] + 700
    _planned(rec, {"state": "doing", "notes": [dict(note(LEFT, now - 60), id=rec["item"])]}, now=now)
    switched = _plan_dir(rec["unit"] + "-open", {"state": "none", "at": DH.iso(now)})
    drain = _plan_dir(rec["unit"] + "-late-drain", {"state": "soft", "drain": True, "at": DH.iso(now)})

    def launch(*args, **kwargs):
        why = DH.drain_refusal(now, kwargs["extra"], kwargs.get("resume_session"),
                               path=os.path.join(drain, "notice.json"))
        return (2, why) if why else fake_launch(*args, **kwargs)

    result = LOC.run(rec["unit"], now=now, gates=Gates().as_dict(), reader=open_reader(), projects=PROJECTS,
                     plan_dir=switched, launch_fn=launch)
    saved = DH.read_record(rec["unit"])
    check("a-drain-at-launch-parks-the-checkpoint-again",
          not LAUNCHES and saved.get("continue_waits") and not saved.get("continue_claim")
          and "waits for the account switch" in result.get("why", ""), str(result))


def t_a_run_stopped_at_an_easy_spot_with_a_left_open_note_is_continued():
    for mode in ("at_easy_spot", "write_now"):
        clear_continuations()
        rec, _ = stopped_run(T0 + 80000 + (0 if mode == "at_easy_spot" else 50), mode)
        got = {"state": "doing", "notes": [note(LEFT, rec["at"] + 500)]}
        p, res = go(rec, got, gates=STOP_GATES, now=rec["at"] + 700)
        check("a-run-stopped-at-an-easy-spot-with-a-left-open-note-is-continued: %s plans a continuation" % mode,
              p["act"] == "continue" and (p.get("stopped") or {}).get("mode") == mode, str(p))
        check("a-run-stopped-at-an-easy-spot-with-a-left-open-note-is-continued: %s launches once, stopped" % mode,
              len(LAUNCHES) == 1 and "was stopped" in LAUNCHES[0]["brief"]
              and "interrupted" not in LAUNCHES[0]["brief"].split("---- the previous run's brief ----")[0]
              and not SPEND.search(LAUNCHES[0]["brief"].split("---- the previous run's brief ----")[0]),
              str(res))


def t_a_stop_that_ends_the_work_is_never_continued():
    clear_continuations()
    rec, _ = stopped_run(T0 + 81000, then="end")
    p, _ = go(rec, {"state": "doing", "notes": [note(LEFT, rec["at"] + 500)]}, gates=STOP_GATES, now=rec["at"] + 700)
    check("a-stop-that-ends-the-work-is-never-continued", p["act"] == "none" and "voided" in p["why"]
          and not LAUNCHES, str(p))
    import control as C
    try:
        C.stop(rec["unit"], "at_easy_spot", "x", then="later")
        refused = False
    except C.Refused:
        refused = True
    check("a-stop-that-ends-the-work-is-never-continued: an unknown --then is refused", refused)


def t_a_hand_void_beside_a_stop_still_bars_the_carry_on():
    import control as C
    clear_continuations()
    rec, run_id = stopped_run(T0 + 82000)
    C.void(rec["unit"], "the run measured a broken apparatus")
    p, _ = go(rec, {"state": "doing", "notes": [note(LEFT, rec["at"] + 500)]}, gates=STOP_GATES, now=rec["at"] + 700)
    check("a-hand-void-beside-a-stop-still-bars-the-carry-on: a second void act", p["act"] == "none"
          and "voided" in p["why"], str(p))
    clear_continuations()
    rec, _ = stopped_run(T0 + 82100)
    import run_void
    run_void._append({"act": "void", "ts": DH.iso(T0), "unit": rec["unit"], "mod": None, "item": None,
                      "why": "maturation_dispatch.py void by hand", "by": "test", "kind": "hand"})
    p, _ = go(rec, {"state": "doing", "notes": [note(LEFT, rec["at"] + 500)]}, gates=STOP_GATES, now=rec["at"] + 700)
    check("a-hand-void-beside-a-stop-still-bars-the-carry-on: a books void with no stop act", p["act"] == "none"
          and "voided" in p["why"], str(p))


def t_a_stopped_run_waits_for_the_account_gate_as_a_new_run():
    """The cause of the 2026-11-24 stops was the account drain: a continuation of a live run passes a drain, but a
    run that a stop order ended is no longer live, so its carry-on waits for the switch like a new run."""
    import control as C
    clear_continuations()
    rec, _ = stopped_run(T0 + 83000)
    now = rec["at"] + 700
    p = LOC.plan(rec, {"state": "doing", "notes": [note(LEFT, rec["at"] + 500)]}, {}, now=now, gates=STOP_GATES)
    r = DH.read_record(rec["unit"])
    r["continue_plan"] = p
    DH.write_record(r)
    del LAUNCHES[:]
    drain = _plan_dir("plan_drain", {"state": "soft", "drain": True, "account": "lukas", "at": DH.iso(now)})
    res = LOC.run(rec["unit"], now=now + 30, launch_fn=fake_launch, gates=STOP_GATES, reader=open_reader("doing"),
                  plan_dir=drain)
    check("a-stopped-run-waits-for-the-account-gate-as-a-new-run: no launch while the account drains",
          not LAUNCHES and "waits for the account switch" in res["why"]
          and DH.read_record(rec["unit"]).get("continue_waits"), str(res))
    kicks = []

    class Ran:
        returncode, stdout, stderr, refused, why = 0, "", "", False, ""
    real, C.launch_unit = C.launch_unit, lambda argv, spec, **k: kicks.append(spec) or Ran()
    try:
        LOC.kick_waiting(now + 60, plan_dir=_plan_dir("plan_drain2", {"state": "soft", "drain": True,
                                                                      "account": "lukas", "at": DH.iso(now + 60)}),
                         gates=STOP_GATES)
        mine = [k for k in kicks if k["unit"].startswith(rec["unit"])]
        check("a-stopped-run-waits-for-the-account-gate-as-a-new-run: the timed pass does not kick it during the drain",
              not mine, str(kicks))
        LOC.kick_waiting(now + 120, plan_dir=_plan_dir("plan_switched", {"state": "none", "at": DH.iso(now + 120)}), gates=STOP_GATES)
        mine = [k for k in kicks if k["unit"].startswith(rec["unit"])]
        check("a-stopped-run-waits-for-the-account-gate-as-a-new-run: the first pass after the switch kicks it",
              [k["unit"] for k in mine] == [rec["unit"] + "-continue"], str(kicks))
    finally:
        C.launch_unit = real


def t_a_stopped_run_waits_for_its_stop_switch_to_lift():
    """A stop on a scope (`pipe stop item:X`) leaves its switch on: the carry-on waits for `pipe on`, then starts."""
    import control as C
    clear_continuations()
    rec, _ = stopped_run(T0 + 84000, item_scope=True, item="RIMMANDRAKE_STOPPED_ON_ITS_ITEM_SCOPE")
    now = rec["at"] + 700
    got = {"state": "doing", "notes": [dict(note(LEFT, rec["at"] + 500), id=rec["item"])]}
    p = LOC.plan(rec, got, {}, now=now, gates=STOP_GATES)
    check("a-stopped-run-waits-for-its-stop-switch-to-lift: planned, to wait", p["act"] == "continue", str(p))
    r = DH.read_record(rec["unit"])
    r["continue_plan"] = p
    DH.write_record(r)
    del LAUNCHES[:]
    free = _plan_dir("plan_free", {"state": "none", "at": DH.iso(now)})
    res = LOC.run(rec["unit"], now=now + 30, launch_fn=fake_launch, gates=STOP_GATES, reader=open_reader("doing"),
                  plan_dir=free)
    check("a-stopped-run-waits-for-its-stop-switch-to-lift: no launch while the switch is on",
          not LAUNCHES and DH.read_record(rec["unit"]).get("continue_waits"), str(res))
    kicks = []

    class Ran:
        returncode, stdout, stderr, refused, why = 0, "", "", False, ""
    real, C.launch_unit = C.launch_unit, lambda argv, spec, **k: kicks.append(spec) or Ran()
    try:
        LOC.kick_waiting(now + 60, plan_dir=_plan_dir("plan_free2", {"state": "none", "at": DH.iso(now + 60)}), gates=STOP_GATES)
        check("a-stopped-run-waits-for-its-stop-switch-to-lift: not kicked while the switch is on",
              not [k for k in kicks if k["unit"].startswith(rec["unit"])], str(kicks))
        C.switch("item:" + rec["item"], False, "the cause is gone")
        LOC.kick_waiting(now + 120, plan_dir=_plan_dir("plan_free3", {"state": "none", "at": DH.iso(now + 120)}), gates=STOP_GATES)
        check("a-stopped-run-waits-for-its-stop-switch-to-lift: kicked once the switch is lifted",
              [k["unit"] for k in kicks if k["unit"].startswith(rec["unit"])] == [rec["unit"] + "-continue"],
              str(kicks))
    finally:
        C.launch_unit = real


def t_a_bundle_restart_line_claims_no_daily_limit():
    """The FlowWorks bundle WB-mod-FlowWorks-20261126-113858 restarted 5 times and the Conductor log said "5 of at most
    3 today": a daily limit a bundle does not have (its guard is progress). The bundle's line names its restart and
    that guard; a lane continuation's line names its guard too, never a daily count."""
    rec = {"unit": "u-b5", "item": "RIMMANDRAKE_M1", "model": "opus"}
    b = LOC.continued_line("u-b5", rec, {"why": "work bundle WB-x: 1 member(s) still open", "target": "RIMMANDRAKE_M1",
                                         "n": 5, "bundle": "WB-mod-FlowWorks-20261126-113858"}, "u-b6", None, None,
                           "a work bundle restarts fresh")
    check("a-bundle-restart-line-claims-no-daily-limit: no daily count for a bundle",
          "of at most" not in b and "today" not in b, b)
    check("a-bundle-restart-line-claims-no-daily-limit: it names the restart and its guard",
          "restart 5 of work bundle WB-mod-FlowWorks-20261126-113858" in b and "progress" in b, b)
    lane = LOC.continued_line("u-l2", dict(rec, unit="u-l2"), {"why": "LEFT OPEN", "target": "RIMMANDRAKE_M1", "n": 2},
                              "u-l3", None, "sid", None)
    check("a-bundle-restart-line-claims-no-daily-limit: a lane continuation names its guard, no daily count",
          "of at most" not in lane and "today" not in lane and "(continuation 2; the next one starts only if this one "
          "lands a work commit)" in lane and "its session resumed" in lane, lane)


def t_a_brief_that_only_mentions_a_lane_names_no_lane():
    # 2026-11-27: a readying brief ("# Brief: make every scheduled infrastructure piece ready", which names "the ticket
    # lane" and bullets nine owed items it was to read) ended done and was continued on one of those items as if they
    # were its lane; judge briefs ("until your lane 1 is recorded") and mod packets ("the SteveDesktop test lane") read
    # the same way. A lane brief names itself a lane in its first heading ("# Lane watchers: ...").
    ids = ["RIMMANDRAKE_OWED_PIECE_ONE_READ_ONLY", "RIMMANDRAKE_OWED_PIECE_TWO_READ_ONLY"]
    bullets = "".join("- `%s`\n" % t for t in ids)
    briefs = {
        "a readying brief": "# Brief: make every piece ready (one run)\n\nThe ticket lane is the Workshop Pipeline.\n\n"
                            "## The pieces\n\n" + bullets,
        "a judge brief": "## You judge X blind\n\nStay blind until your lane 1 is recorded.\n\n" + bullets,
        "a mod packet": "# FlowWorks — mod ledger packet\n\nSteve1 takes work through the SteveDesktop test lane.\n\n"
                        + bullets,
    }
    for what, b in briefs.items():
        rec = make_run(item="RIMMANDRAKE_READYING_RUN_DONE_ITS_OWN", brief=b, at=T0 + 60000)
        check("a-brief-that-only-mentions-a-lane-names-no-lane: %s" % what, LOC.lane_tickets_of(rec) == [],
              str(LOC.lane_tickets_of(rec)))
    rec = make_run(item="RIMMANDRAKE_READYING_RUN_DONE_ITS_OWN", brief=briefs["a readying brief"], at=T0 + 60100)
    p, _ = go(rec, {"state": "done", "notes": []}, states=states_for("done", {t: "proposed" for t in ids}),
              now=T0 + 60700)
    check("a-brief-that-only-mentions-a-lane-names-no-lane: its done item is not continued", p["act"] == "none"
          and not LAUNCHES, str(p))
    numbered = make_run(item=LANE[0], brief="# Lane 3 meters: every limit shown\n\n" + bullets, at=T0 + 60200)
    check("a-brief-that-only-mentions-a-lane-names-no-lane: a numbered lane heading is still a lane",
          LOC.lane_tickets_of(numbered) == ids, str(LOC.lane_tickets_of(numbered)))


def t_a_context_reload_continues_fresh_without_owed_or_daily_limit():
    """A builder run that notes 'PROGRESS: state saved, restart me' (report_cards.CARDS_RULE / roles/builder.md) is
    reloading its context, NOT leaving its item unsaid (owed) and NOT stuck. It starts fresh (never --resume), never
    alarms on the 2nd reload, and is never held by the landing guard (a reload lands nothing by itself)."""
    item = "RIMMANDRAKE_AUTOBUILD_TESTMOD_THREE_BARS_LEFT"
    rec = make_run(item=item, at=T0 + 61000)
    rnote = {"ts": DH.iso(T0 + 61500), "event": "note", "id": item,
             "text": "PROGRESS: state saved, restart me — checkpoint written before in-game checks"}
    p, _ = go(rec, {"state": "claimed", "notes": [rnote]}, now=T0 + 61700)
    check("a-context-reload-continues-fresh: planned as reload, not owed or stuck",
          p.get("act") == "continue" and p.get("kind") == "reload" and not p.get("ladder"), str(p))
    check("a-context-reload-continues-fresh: launched fresh without --resume and without owed scolding",
          LAUNCHES and not LAUNCHES[0].get("resume_session")
          and "left the item open and said nothing" not in LAUNCHES[0]["brief"]
          and "reconcile" in LAUNCHES[0]["brief"].lower()
          and "$" not in LAUNCHES[0]["brief"].split("---- the previous run's brief")[0],
          str(LAUNCHES and LAUNCHES[0]["brief"][:300]))
    cl = LOC.continued_line(rec["unit"], rec, p, "u-next", None, None, "reloading context fresh")
    check("a-context-reload-continues-fresh: conductor line claims no daily limit",
          "of at most" not in cl and "reload" in cl.lower(), cl)
    old = dict(rnote, ts=DH.iso(T0 + 61400), text="LEFT OPEN: finish the remaining checks")
    newer = dict(old, ts=DH.iso(T0 + 61600))
    for note, expected in ((old, True), (newer, False)):
        reading, _ = go(rec, {"state": "claimed", "notes": [rnote, note]}, now=T0 + 61700)
        check("the newest continuation note wins (%s)" % note["ts"],
              (reading.get("kind") == "reload") == expected, str(reading))
    # A 2nd, 3rd, and 4th reload in 24 h still continue (never owed-alarm, never held by the landing guard)
    prev = rec
    for i in range(1, 5):
        rec_i = make_run(item=item, at=T0 + 61000 + i * 1000,
                         continued_from=prev["unit"], continue_root=rec["unit"],
                         continue_root_item=item, continue_kind="reload", continue_n=i)
        n_i = {"ts": DH.iso(T0 + 61500 + i * 1000), "event": "note", "id": item,
               "text": "PROGRESS: state saved, restart me (segment %d)" % (i + 1)}
        pi, _ = go(rec_i, {"state": "claimed", "notes": [rnote, n_i]}, now=T0 + 61700 + i * 1000)
        if pi.get("act") != "continue" or pi.get("kind") != "reload":
            check("a-context-reload-continues-fresh: reload %d continues" % (i + 1), False, str(pi))
            break
        prev = rec_i
    else:
        check("a-context-reload-continues-fresh: reloads all continue", True)
    # Result-text reload phrase (without a note) is also recognized as a reload, not owed
    rec_res = make_run(item="RIMMANDRAKE_AUTOBUILD_TESTMOD_RESULT_RELOAD", at=T0 + 69000,
                       out={"result": "Checkpoint written. state saved, restart me", "usage": {}})
    pr, _ = go(rec_res, {"state": "claimed", "notes": []}, now=T0 + 69700)
    check("a-context-reload-continues-fresh: result text reload phrase is kind reload",
          pr.get("act") == "continue" and pr.get("kind") == "reload", str(pr))
    result_left = make_run(item=item, at=T0 + 61000,
                           out={"result": "LEFT OPEN: finish the remaining checks", "usage": {}})
    result_plan, _ = go(result_left, {"state": "claimed", "notes": [rnote]}, now=T0 + 61700)
    check("the final LEFT OPEN result supersedes an older reload note",
          result_plan.get("act") == "continue" and result_plan.get("kind") != "reload", str(result_plan))
    wrapped = dict(rec, env={"RM_REPORT_CARDS": "1"})
    p_wrapped, _ = go(wrapped, {"state": "claimed", "notes": [rnote]}, now=T0 + 61700)
    check("an in-unit builder's consumed reload never starts an outside continuation",
          p_wrapped.get("act") == "none", str(p_wrapped))


# ---------------------------------------------------------------- a work bundle's restart resumes its own session
# RIMMANDRAKE_DECIDE_WORK_BUNDLE_RESTART_WARM_STILL_COLD_AFTER_WARM_RUNS: the warm-runs job (fc1444b5ff) left every
# bundle restart cold (resume_choice: "never in the old session"); the cold read (slender-pipeline cold_read_archmagi.md
# finding 8) counted 27 bundle restarts a week. Page: design/specs/2026-12-01-slender-pipeline/warm-runs/boundary.md.
BUNDLE_GATES = {k: (lambda a: None) for k in LOC.GATES}


def _bundle_transcript(sid, context, model):
    """A transcript under the fake projects dir: its last main-thread turn read `context` tokens on `model`."""
    d = os.path.join(PROJECTS, "-old-bundle-clone")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, sid + ".jsonl"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "message": {"content": "brief"}}) + "\n")
        if context is not None:
            f.write(json.dumps({"type": "assistant", "message": {"model": model, "usage": {
                "input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": context - 20,
                "output_tokens": 10}}}) + "\n")


def bundle_restart(context, result="success (exited 0)", window=1000000, model="claude-opus-5-5", said="did group one",
                   transcript=True, account_end=False):
    """One bundle run ends with two members open and one ticket waiting on the bundle; finish plans, the step launches.
    -> (the launch, the bundle record after it, the members, the joined ticket, the run's session id)."""
    import control as C
    import work_bundle as WB
    clear_continuations()
    del LAUNCHES[:]
    N[0] += 1
    m = ["RIMMANDRAKE_BUNDLE_MEMBER_%d_%s" % (N[0], x) for x in "ABC"]
    joined = "RIMMANDRAKE_BUNDLE_JOINED_%d_D" % N[0]
    b = WB.new_record("pipeline:ledger", m, "the test's bundle", "workshop", T0 - 100)
    b.update(state="live", units=[{"unit": "u-first", "at": T0 - 100, "kind": "launch", "ended_before": 0}], outcomes={})
    WB.store_write(b)
    WB.note_waiting(b["id"], [joined], T0)
    sid = "dddddddd-2222-3333-4444-%012d" % N[0]
    if transcript:
        _bundle_transcript(sid, context, model)
    out = {"session_id": sid, "result": said, "usage": {},
           "modelUsage": {model: {"contextWindow": window, "canonicalModel": model}}}
    rec = make_run(item=m[0], brief="# Work bundle WB-test\n\nMembers: %s" % ", ".join(m), result=result, out=out,
                   env={"RM_WORK_BUNDLE": b["id"]}, next_act_owner="list_dispatch")
    blank = {"state": "proposed", "wait_until": None, "wait_ts": None, "refusal": None, "refusal_ts": None}
    facts = {m[0]: dict(blank, state="done"), m[1]: dict(blank), m[2]: dict(blank), joined: dict(blank)}
    if account_end:
        # The prior segment closed A. This one saved at the account end without closing another member.
        WB.store_write(dict(WB.store_read(b["id"]), units=b["units"] + [
            {"unit": rec["unit"], "at": rec["at"], "kind": "restart", "ended_before": 1},
        ]))
    stop = {"act": "ct_fixture", "kind": "account_end", "mode": "at_easy_spot"} if account_end else None
    with patch.object(C, "run_stop", return_value=stop):
        p = LOC.plan(rec, {"state": "done", "notes": []}, facts, now=T0 + 700, gates=BUNDLE_GATES)
    if p.get("act") != "continue":
        return {"plan": p}, WB.store_read(b["id"]), m, joined, sid
    WB.store_write(dict(WB.store_read(b["id"]), state="restarting"))     # as finish's note_end writes it
    rec = DH.read_record(rec["unit"])
    rec["continue_plan"] = p
    DH.write_record(rec)
    LOC.run(rec["unit"], now=T0 + 760, launch_fn=fake_launch, gates=BUNDLE_GATES, reader=open_reader(),
            projects=PROJECTS)
    return (LAUNCHES[-1] if LAUNCHES else {}), WB.store_read(b["id"]), m, joined, sid


def t_a_bundle_restart_resumes_its_session():
    for end, account_end in (("success (exited 0)", False),
                             ("killed by the spend watchdog at its cap", False),
                             ("account end", True)):
        result = "success (exited 0)" if account_end else end
        L, b, m, joined, sid = bundle_restart(200000, result=result, account_end=account_end)
        ex = L.get("extra") or {}
        check("a-bundle-restart-resumes-its-session (%s): the restart resumes the ended run's session" % end,
              L.get("resume_session") == sid and ex.get("continue_how") == "resume", str((L.get("resume_session"), ex)))
        check("a-bundle-restart-resumes-its-session (%s): the bundle records the restart" % end,
              b["units"][-1].get("kind") == "restart" and b["units"][-1].get("unit") == "rm-detached-bench-cont-1"
              and b.get("state") == "live", str(b))


def t_a_resumed_bundle_reads_its_members_from_the_restart():
    L, b, m, joined, sid = bundle_restart(200000)
    brief = L.get("brief", "")
    head = brief.split("---- the previous run's brief")[0]
    check("a-resumed-bundle-reads-its-members-from-the-restart: launched as a resume", L.get("resume_session") == sid,
          str(L.get("extra")))
    check("a-resumed-bundle-reads-its-members-from-the-restart: the open members and the joined ticket are named",
          all(t in head for t in (m[1], m[2], joined)) and m[0] not in head.split("Members still open")[-1].split("\n")[0],
          head)
    check("a-resumed-bundle-reads-its-members-from-the-restart: the list replaces the brief's member list",
          "replaces" in head and "same session" in head.lower(), head)
    check("a-resumed-bundle-reads-its-members-from-the-restart: the state file is named",
          b["state_file"] in head, head)
    check("a-resumed-bundle-reads-its-members-from-the-restart: the show command is given for the joined ticket",
          any("src/RimMandrake/rimflow/cli.py show <ID>" in line and joined in line for line in head.splitlines()),
          head)
    check("a-resumed-bundle-reads-its-members-from-the-restart: the joined ticket is a member",
          joined in b.get("members", []), str(b.get("members")))
    check("a-resumed-bundle-reads-its-members-from-the-restart: no previous brief rides on a resume",
          "---- the previous run's brief" not in brief and "fresh session" not in brief.lower(), brief)
    check("a-resumed-bundle-reads-its-members-from-the-restart: no spend word", not SPEND.search(head), head)


def t_a_bundle_that_asked_for_a_fresh_context_restarts_fresh():
    cases = (("its context is at the checkpoint limit", dict(context=LOC.CS.setting("context.checkpoint_resume_max_tokens") + 1000)),
             ("its guard read SAVE AND RESTART", dict(context=200000, window=300000, model="claude-test-small")),
             ("it said 'state saved, restart me'", dict(context=200000, said="PROGRESS: state saved, restart me")),
             ("its transcript is gone", dict(context=200000, transcript=False)),
             ("its transcript has no measured context", dict(context=None)))
    for name, kw in cases:
        L, b, m, joined, sid = bundle_restart(**kw)
        ex = L.get("extra") or {}
        brief = L.get("brief", "")
        check("a-bundle-that-asked-for-a-fresh-context-restarts-fresh (%s): fresh" % name,
              L and not L.get("resume_session") and ex.get("continue_how") == "fresh", str((L.get("resume_session"), ex)))
        check("a-bundle-that-asked-for-a-fresh-context-restarts-fresh (%s): from the state file and the first brief"
              % name, b["state_file"] in brief and "---- the previous run's brief" in brief
              and "# Work bundle WB-test" in brief and all(t in brief for t in (m[1], m[2], joined)), brief[:600])

# ---- a run that a machine restart killed (RIMMANDRAKE_CONTINUE_RUNS_KILLED_BY_MACHINE_RESTART_NOT_LEFT_DEAD: Archmagi's
# WSL stopped at 4:29 AM PST 2026-12-04 and killed the Ignition builder; `plan --again` answered "killed runs are never
# continued", and the Conductor relaunched it by hand at 4:41 AM PST)
BOOT_AT = T0 + 90000        # the fake machine's boot
RESTART_BRIEF = "Build the fire step of the version."


def booted(boot=BOOT_AT, prev_end=BOOT_AT - 90, why=""):
    return lambda: {"boot": boot, "prev_end": prev_end, "why": why}


def restart_run(item, at=BOOT_AT - 2000, ended=BOOT_AT + 400, result="killed: unknown (- -)", out_text="", **kw):
    """A run record as finish leaves a run that a restart killed: no result JSON (an empty out file)."""
    rec = make_run(item=item, at=at, result=result, ended=ended, brief=RESTART_BRIEF, **kw)
    with open(rec["out"], "w", encoding="utf-8") as f:
        f.write(out_text)
    return rec


def restart_gates(**kw):
    return dict(landing_gates(), boot=booted(**kw))


def t_a_run_a_machine_restart_killed_is_continued_fresh():
    item = "RIMMANDRAKE_RESTART_TEST_KILLED_MID_BUILD"
    rec = restart_run(item, session=SID)
    plant_session(context=100000)       # a resumable session: a restart kill starts fresh all the same
    land(BOOT_AT - 1500, "%s: step one of the build" % item)
    shas = LOC.landed(rec, BOOT_AT, repo=LANDING_REPO, fetch=False)[2]
    got = {"state": "claimed", "notes": [dict(note("PROGRESS: step one landed; step two next", BOOT_AT - 1400), id=item)]}
    g = restart_gates()
    p = LOC.plan(rec, got, {}, now=BOOT_AT + 500, gates=g)
    check("a-run-a-machine-restart-killed-is-continued-fresh: plan continues it, kind restart",
          p.get("act") == "continue" and p.get("kind") == "restart" and p.get("target") == item, str(p))
    if p.get("act") != "continue":
        return
    rec = DH.read_record(rec["unit"])
    rec["continue_plan"] = p
    DH.write_record(rec)
    clear_continuations()
    del LAUNCHES[:]
    r = LOC.run(rec["unit"], now=BOOT_AT + 530, launch_fn=fake_launch, gates=g, reader=open_reader(), projects=PROJECTS)
    L = LAUNCHES[0] if LAUNCHES else {}
    b = L.get("brief") or ""
    check("a-run-a-machine-restart-killed-is-continued-fresh: one launch, fresh (no resumed session)",
          len(LAUNCHES) == 1 and not L.get("resume_session") and r.get("act") == "continued", "%s %s" % (r, L.get("resume_session")))
    check("a-run-a-machine-restart-killed-is-continued-fresh: the brief says a machine restart killed the run",
          "machine restart" in b and rec["unit"] in b, b[:500])
    check("a-run-a-machine-restart-killed-is-continued-fresh: the brief lists the commits the run landed",
          bool(shas) and all(s in b for s in shas), "%s %s" % (shas, b[:600]))
    check("a-run-a-machine-restart-killed-is-continued-fresh: the brief keeps the progress record and the first brief",
          "step two next" in b and RESTART_BRIEF in b, b[:800])
    check("a-run-a-machine-restart-killed-is-continued-fresh: the new record carries continue_kind restart",
          (L.get("extra") or {}).get("continue_kind") == "restart", str(L.get("extra")))
    # its finish ran at the machine's stop: its end lies before the boot, inside the stop window
    rec2 = restart_run(item + "_AT_STOP", ended=BOOT_AT - 120, result="killed: signal (killed TERM)")
    p2 = LOC.plan(rec2, {"state": "claimed", "notes": []}, {}, now=BOOT_AT + 500, gates=restart_gates())
    check("a-run-a-machine-restart-killed-is-continued-fresh: a finish that ran at the machine's stop counts",
          p2.get("act") == "continue" and p2.get("kind") == "restart", str(p2))
    # a continuation that a restart killed before it landed anything is not the landed alarm: it did not end
    first = restart_run(item + "_CHAIN", at=BOOT_AT - 9000, ended=BOOT_AT - 8000, result="success (exited 0)")
    rec3 = restart_run(item + "_CHAIN", continued_from=first["unit"], continue_root=first["unit"],
                       continue_root_item=item + "_CHAIN", continue_n=2)
    p3 = LOC.plan(rec3, {"state": "claimed", "notes": []}, {}, now=BOOT_AT + 500, gates=restart_gates())
    check("a-run-a-machine-restart-killed-is-continued-fresh: a killed continuation that landed nothing is continued",
          p3.get("act") == "continue" and p3.get("kind") == "restart" and "landed none" in LOC.header(rec3, p3, BOOT_AT + 500),
          "%s %s" % (p3, p3.get("act") == "continue" and LOC.header(rec3, p3, BOOT_AT + 500)[:400]))


def t_a_kill_that_was_not_a_restart_plans_none():
    item = "RIMMANDRAKE_RESTART_TEST_OTHER_KILLS"
    got = {"state": "claimed", "notes": [dict(note(LEFT, BOOT_AT - 1000), id=item)]}
    cases = [
        ("pipe stop --kill", restart_run(item, result="killed: killed by pipe stop --kill (ct_000001): drain"), Gates()),
        ("the spend watchdog", restart_run(item, result="killed: signal (killed TERM)", out_text=json.dumps(
            {"stopped_by": "spend_watchdog", "result": "", "usage": {}})), Gates()),
        ("a void", restart_run(item), "void"),
        ("a kill in the same boot as its launch", restart_run(item, at=BOOT_AT + 100, ended=BOOT_AT + 400), Gates()),
        ("a kill long before the machine's stop", restart_run(item, ended=BOOT_AT - 1500), Gates()),
    ]
    for what, rec, gates in cases:
        g = Gates(voided=[rec["unit"]]) if gates == "void" else gates
        p = LOC.plan(rec, got, {}, now=BOOT_AT + 500, gates=dict(g.as_dict(), boot=booted()))
        check("a-kill-that-was-not-a-restart-plans-none: %s" % what, p.get("act") == "none", str(p))


def t_a_restart_killed_run_whose_item_closed_plans_none():
    rec = restart_run("RIMMANDRAKE_RESTART_TEST_ITEM_CLOSED")
    for st in ("done", "dropped", "superseded"):
        p = LOC.plan(rec, {"state": st, "notes": []}, {}, now=BOOT_AT + 500, gates=restart_gates())
        check("a-restart-killed-run-whose-item-closed-plans-none: %s" % st, p.get("act") == "none", str(p))


def t_an_unreadable_boot_is_a_named_no():
    rec = restart_run("RIMMANDRAKE_RESTART_TEST_BOOT_UNREAD")
    g = dict(Gates().as_dict(), boot=booted(boot=None, prev_end=None, why="/proc/stat has no btime line"))
    p = LOC.plan(rec, {"state": "claimed", "notes": []}, {}, now=BOOT_AT + 500, gates=g)
    check("an-unreadable-boot-is-a-named-no", p.get("act") == "none" and "/proc/stat has no btime line" in p.get("why", ""),
          str(p))


def t_finish_continues_a_restart_killed_run():
    calls = []

    class R(object):
        returncode, stdout, stderr = 0, "PUBLISHED abcdef1234567", ""

    def runner(argv, **kw):
        calls.append(list(argv))
        return R()
    clone = os.path.join(TMP, "clones", "restartclone")
    os.makedirs(clone, exist_ok=True)
    rec = restart_run("RIMMANDRAKE_RESTART_TEST_FINISH_AFTER_BOOT", status="running", clone=clone)
    rec.pop("result")
    rec.pop("ended")
    DH.write_record(rec)
    kicked = []
    DH.finish(rec["unit"], now=BOOT_AT + 400, env={}, runner=runner,
              item_reader=lambda c, i: {"state": "claimed", "notes": []}, waker=lambda *a: None,
              continuer=lambda r, p: kicked.append((r["unit"], p.get("act"), p.get("kind"))) or "continue kicked",
              plan_gates=restart_gates())
    after = DH.read_record(rec["unit"])
    notes = [a[a.index("--text") + 1] for a in calls if "note" in a and "--text" in a]
    check("finish-continues-a-restart-killed-run: it plans and kicks the continuation",
          kicked == [(rec["unit"], "continue", "restart")]
          and (after.get("continue_plan") or {}).get("kind") == "restart", "%s %s" % (kicked, after.get("continue_plan")))
    check("finish-continues-a-restart-killed-run: the item note says a machine restart killed it",
          bool(notes) and "machine restart" in notes[0], str(notes)[:400])


def t_the_tick_finishes_a_restart_killed_run_at_once():
    import maturation_dispatch as MD
    before = restart_run("RIMMANDRAKE_RESTART_TEST_TICK_BEFORE_BOOT", status="running")
    after = restart_run("RIMMANDRAKE_RESTART_TEST_TICK_AFTER_BOOT", at=BOOT_AT + 100, status="running")
    now = BOOT_AT + 300
    reaped = []
    said = MD.reap_dead({before["unit"]: now - 5, after["unit"]: now - 5}, now, reap=lambda u: reaped.append(u) or u,
                        boot=booted())
    check("the-tick-finishes-a-restart-killed-run-at-once: reap_dead skips DEAD_WAIT_S for a run launched before the boot",
          reaped == [before["unit"]], "%s %s" % (reaped, said))
    del reaped[:]
    MD.reap_dead({after["unit"]: now - MD.DEAD_WAIT_S - 1}, now, reap=lambda u: reaped.append(u) or u, boot=booted())
    check("the-tick-finishes-a-restart-killed-run-at-once: a run of this boot still waits DEAD_WAIT_S, then is reaped",
          reaped == [after["unit"]], str(reaped))
    del reaped[:]
    st = {"chores": {"at": now - 60}}       # the last chore pass is younger than CHORES_S
    facts = {"Ignition": {"dead_unfinished": [before["unit"], after["unit"]]}}
    out = MD.slow_chores(st, facts, now, fx={"reap": lambda u: reaped.append(u) or u, "backfill": lambda: "backfill",
                                             "boot": booted()})
    check("the-tick-finishes-a-restart-killed-run-at-once: slow_chores reaps it between its CHORES_S passes",
          reaped == [before["unit"]] and out, "%s %s" % (reaped, out))
    del reaped[:]
    MD.reap_dead({before["unit"]: now - 5}, now, reap=lambda u: reaped.append(u) or u,
                 boot=booted(boot=None, prev_end=None, why="unreadable"))
    check("the-tick-finishes-a-restart-killed-run-at-once: an unreadable boot keeps the DEAD_WAIT_S wait",
          reaped == [], str(reaped))


# ---------------------------------------------------------------- a run that ended its own work
# RIMMANDRAKE_FIX_LEFT_OPEN_CONTINUE_RELAUNCHES_FINISHED_RUN_AS_INTERRUPTED (2026-12-04): the gather run ...1796390058
# and the review run ...1796394895 each wrote "LEFT FOR THE CONDUCTOR: ... the item stays open" and exited 0. Both were
# relaunched as owed, and the reviewer's relaunch brief began "An earlier attempt was interrupted."
HANDED_ITEM = "RIMMANDRAKE_HANDED_OVER_TEST_ITEM_STAYS_OPEN"


def run_note(rec, text, at, unit=None):
    """A note as the ledger holds a run's own: stamped with the unit that wrote it."""
    return {"event": "note", "id": rec["item"], "ts": DH.iso(at), "text": text, "role_unit": unit or rec["unit"]}


def t_a_run_that_ended_its_own_work_starts_no_continuation():
    name = "a-run-that-ended-its-own-work-starts-no-continuation"
    handed = (
        "LEFT FOR THE CONDUCTOR: steps 2 and 3 are done; the item stays open for you (read both pages).",
        "**LEFT FOR THE OWNER:** the page is landed; the pick on it is next.",
        "LEFT OPEN for the Conductor to close (10:15 PM PST).",
        "LEFT OPEN: only the Conductor's close is left. The probe work is done.",
        "LEFT OPEN: the one part is the Conductor's act, the lift of the Graffiti owner hold.",
        "LEFT OPEN: the rest is the owner's.",
        "LEFT OPEN: what is left is for the Conductor: the talk with him.",
        "LEFT OPEN: waits for the owner's act 2 (replace a kept picture).",
        "LEFT OPEN: only his yes is left.",
    )
    at = T0 + 90000
    for i, text in enumerate(handed):
        clear_continuations()
        rec = make_run(item=HANDED_ITEM, at=at + i * 1000)
        open(LOG, "w").close()
        own = run_note(rec, text, rec["at"] + 500)
        # the program's own run-end note carries the run's unit too (written after the run's last note)
        end = run_note(rec, "DETACHED run %s ended success (exited 0) after 600 s." % rec["unit"], rec["at"] + 600)
        del LAUNCHES[:]
        p, line = LOC.at_finish(DH.read_record(rec["unit"]), {"state": "doing", "notes": [own, end]}, rec["clone"],
                                rec["at"] + 700, continuer=lambda r, q: "continue kicked", gates=Gates().as_dict())
        check("%s: none planned (%r)" % (name, text[:50]), p["act"] == "none" and "kicked" not in line, str((p, line))[:400])
        logged = [ln for ln in log_text().splitlines() if ln.strip()]
        check("%s: one Conductor log line says why (%r)" % (name, text[:50]), len(logged) == 1 and rec["unit"] in
              logged[0] and HANDED_ITEM in logged[0] and "no continuation" in logged[0], str(logged)[:400])
    # work left, a note that only mentions the Conductor, or another's hand-off: the run is still continued
    carried = (
        "LEFT OPEN: steps 2-5 are not done; the Conductor ordered them in this order.",
        "LEFT OPEN: only the owner-hold test still fails.",
        "LEFT OPEN: what is left is the Conductor's log parser, not yet fixed.",
        "LEFT OPEN: the one part is the Conductor tick, which still fails.",
        "PROGRESS: Part A done | next: Part B for the Conductor",
    )
    for i, text in enumerate(carried):
        clear_continuations()
        rec = make_run(item=HANDED_ITEM + "_CARRIED", at=at + 20000 + i * 1000)
        p, _ = go(rec, {"state": "doing", "notes": [run_note(rec, text, rec["at"] + 500)]}, now=rec["at"] + 700)
        check("%s: work left is continued (%r)" % (name, text[:50]), p["act"] == "continue" and len(LAUNCHES) == 1,
              str(p)[:300])
    hand = handed[0]
    for what, notes in (
            ("a later note of the run says work is left", lambda r: [run_note(r, hand, r["at"] + 400),
                                                                    run_note(r, LEFT, r["at"] + 500)]),
            ("another writer's hand-off", lambda r: [run_note(r, hand, r["at"] + 500, unit="another-unit")]),
            ("an earlier run's hand-off", lambda r: [run_note(r, hand, r["at"] - 500)])):
        clear_continuations()
        N[0] += 1
        rec = make_run(item=HANDED_ITEM + "_%d" % N[0], at=at + 40000)
        p, _ = go(rec, {"state": "doing", "notes": notes(rec)}, now=rec["at"] + 700)
        check("%s: %s is no end of this run's work" % (name, what), p["act"] == "continue" and len(LAUNCHES) == 1,
              str(p)[:300])
    # a run that did not end success was really interrupted, whatever it wrote first
    clear_continuations()
    capped = make_run(item=HANDED_ITEM + "_CAPPED", result="exit-code/claude-error (exited 1)", out=capped_out(),
                      continue_on_cap=1, at=at + 50000)
    p, _ = go(capped, {"state": "doing", "notes": [run_note(capped, hand, capped["at"] + 500)]},
              now=capped["at"] + 700)
    check("%s: an interrupted run still gets its continuation" % name, p["act"] == "continue" and len(LAUNCHES) == 1,
          str(p)[:300])
    # work that is still the run's own: another open lane ticket, a reload it asked for, a refused set-down it left
    clear_continuations()
    lane = make_run(item=HANDED_ITEM + "_LANE", brief=LANE_BRIEF, at=at + 52000)
    p, _ = go(lane, {"state": "doing", "notes": [run_note(lane, hand, lane["at"] + 500)]},
              states=states_for("doing", {LANE[1]: "proposed"}), now=lane["at"] + 700)
    check("%s: a run with another open lane ticket is still continued" % name, p["act"] == "continue"
          and p.get("open_lane") == [LANE[1]] and len(LAUNCHES) == 1, str(p)[:300])
    clear_continuations()
    reload = make_run(item=HANDED_ITEM + "_RELOAD", at=at + 54000,
                      out={"result": "PROGRESS: state saved, restart me", "usage": {}})
    p, _ = go(reload, {"state": "doing", "notes": [run_note(reload, hand, reload["at"] + 500)]},
              now=reload["at"] + 700)
    check("%s: a run that asked for a context reload is still continued" % name, p["act"] == "continue"
          and p.get("kind") == "reload" and len(LAUNCHES) == 1, str(p)[:300])
    clear_continuations()
    refused = make_run(item=HANDED_ITEM + "_REFUSED", at=at + 56000)
    with patch.object(LOC, "refused_why", lambda r: (True, "test: a refused set-down left open")):
        p, _ = go(refused, {"state": "doing", "notes": [run_note(refused, hand, refused["at"] + 500)]},
                  now=refused["at"] + 700)
    check("%s: a run with an unresolved filing refusal is still continued" % name, p["act"] == "continue"
          and len(LAUNCHES) == 1, str(p)[:300])
    # an owed continuation that ends by handing over said what is left: no alarm
    clear_continuations()
    again = make_run(item=HANDED_ITEM + "_OWED", at=at + 60000, continued_from="u-first", continue_kind="owed",
                     continue_n=1)
    open(LOG, "w").close()
    p, _ = go(again, {"state": "doing", "notes": [run_note(again, hand, again["at"] + 500)]}, now=again["at"] + 700)
    check("%s: an owed continuation that hands over is no alarm" % name, p["act"] == "none" and not LAUNCHES
          and LOC.ALARM_ID not in log_text(), str(p)[:300])


def t_the_first_line_of_a_relaunch_brief_says_what_the_record_shows():
    name = "the-first-line-of-a-relaunch-brief-says-what-the-record-shows"
    now = T0 + 100000

    def first_line(rec, **p):
        clear_continuations()
        del LAUNCHES[:]
        plan = dict({"act": "continue", "target": rec["item"], "open_lane": [], "n": 1, "kind": None, "note": None,
                     "progress": [], "capped": False, "stopped": None, "why": "test"}, **p)
        r = DH.read_record(rec["unit"])
        r["continue_plan"] = plan
        DH.write_record(r)
        LOC.run(rec["unit"], now=now, launch_fn=fake_launch, gates=Gates().as_dict(), reader=open_reader("doing"),
                projects=os.path.join(TMP, "no_projects"), plan_dir=_plan_dir("plan_line", {"state": "none",
                                                                                          "at": DH.iso(now)}))
        return (LAUNCHES[-1]["brief"].splitlines() or [""])[0] if LAUNCHES else "(no launch)"

    ok, died = "success (exited 0)", "killed: unknown (- -)"
    stop = {"act": "ct_000001", "mode": "write_now"}
    cases = (("work left", ok, {}, "ended with work left"),
             ("owed", ok, {"kind": "owed"}, "ended with its item still open"),
             ("stopped", ok, {"stopped": stop}, "was stopped"),
             ("stopped, nothing said", ok, {"stopped": stop, "kind": "owed"}, "was stopped"),
             ("context reload", ok, {"kind": "reload"}, "ended with work left"),
             ("a claude error that exited 0", "success/claude-error (exited 0)", {"bundle": "WB-x"},
              "ended with work left"),
             ("spend stop", "exit-code/claude-error (exited 1)", {"capped": True}, "was interrupted"),
             ("machine restart", died, {"kind": "restart"}, "was interrupted"),
             ("bundle after a death", died, {"bundle": "WB-x"}, "was interrupted"))
    briefs = (("a builder", "# Fix the probe\n\nRepair the code."),
              ("a blind role", "# Review\n\nYou are a reviewer. Write the review page."))
    for who, brief in briefs:
        for i, (what, result, extra, want) in enumerate(cases):
            if who == "a blind role" and "bundle" in extra:     # a bundle's restart takes no blind role
                continue
            N[0] += 1
            rec = make_run(item="RIMMANDRAKE_FIRST_LINE_CASE_%d" % N[0], brief=brief, result=result, at=T0 + 99000)
            line = first_line(rec, **extra)
            check("%s: %s, %s" % (name, who, what), want in line and ("interrupted" in line) == (want ==
                  "was interrupted") and not SPEND.search(line), repr(line))


# ---------------------------------------------------------------- an offline fixer whose item now needs the game
# RIMMANDRAKE_PRUNE_JELLY_FROM_OLD_DRUG_POLICIES (2026-12-11): the road-back fixer ...1797034227 ran under the offline
# fixer's brief ("Run no live test in this run"), did its offline work, set its item to `needs game-up` and wrote
# "LEFT OPEN: only criterion A1 (L2, live) is left", as offline_close tells it to. The end continued it with the same
# brief, one effort step up, and the continuation (...1797037100) could do nothing: the rest needs a game, which its
# brief forbids, and the Maturation tick already held the mod's road back for a run with the game.
NEEDS_ITEM = "RIMMANDRAKE_OFFLINE_FIXER_NEEDS_GAME_TEST_ITEM"
NEEDS_LEFT = ("LEFT OPEN: only criterion A1 (L2, live) is left; the offline test is green. Live command for A1: "
              "python.exe prove.py --load. needs set to game-up.")


def t_an_offline_fixer_whose_item_needs_the_game_starts_no_continuation():
    name = "an-offline-fixer-whose-item-needs-the-game-starts-no-continuation"
    import maturation_autonomy as AUT
    off = AUT.fixer_brief(NEEDS_ITEM, "Pyrelands", 0, None, live=False)
    on = AUT.fixer_brief(NEEDS_ITEM, "Pyrelands", 0, None, live=True)
    at = T0 + 120000

    def case(what, brief, needs, notes=None, states=None, **kw):
        clear_continuations()
        N[0] += 1
        rec = make_run(item="%s_%d" % (NEEDS_ITEM, N[0]), brief=brief, at=at + N[0] * 100, **kw)
        got = {"state": "ready", "notes": notes(rec) if notes else [run_note(rec, NEEDS_LEFT, rec["at"] + 500)]}
        if needs is not None:
            got["needs"] = needs
        p, _ = go(rec, got, states=states, now=rec["at"] + 700)
        return p, rec
    for needs in ("game-up", "bridge"):
        p, rec = case("the offline fixer", off, needs)
        check("%s: needs %s, none planned" % (name, needs), p["act"] == "none" and not LAUNCHES, str(p)[:300])
        check("%s: needs %s, the why names the game and the Maturation tick" % (name, needs),
              needs in p["why"] and rec["item"] in p["why"] and "Maturation tick" in p["why"], p["why"][:300])
    p, _ = case("a continuation of it", "CONTINUED BY ITSELF: continuation 1\n\n" + off, "game-up")
    check("%s: a continuation's brief that carries the offline brief is read the same" % name,
          p["act"] == "none" and not LAUNCHES, str(p)[:300])
    # work it may still do: carried on as before
    for what, brief, needs in (("an offline item", off, "offline"), ("no needs read", off, None),
                               ("a live brief", on, "game-up"), ("a plain builder", "# Fix the probe\n\nRepair.", "game-up")):
        p, _ = case(what, brief, needs)
        check("%s: %s is still continued" % (name, what), p["act"] == "continue" and len(LAUNCHES) == 1, str(p)[:300])
    p, _ = case("nothing said", off, "game-up", notes=lambda r: [])
    check("%s: an offline fixer that said nothing is still owed its one continuation" % name,
          p["act"] == "continue" and p.get("kind") == "owed", str(p)[:300])
    p, _ = case("a reload", off, "game-up", out={"result": "PROGRESS: state saved, restart me", "usage": {}},
                notes=lambda r: [])
    check("%s: a context reload it asked for is still continued" % name, p["act"] == "continue"
          and p.get("kind") == "reload", str(p)[:300])
    p, _ = case("a reload after LEFT OPEN", off, "game-up",
                notes=lambda r: [run_note(r, NEEDS_LEFT, r["at"] + 400),
                                 run_note(r, "PROGRESS: state saved, restart me", r["at"] + 500)])
    check("%s: a newer context reload alongside LEFT OPEN is still continued" % name, p["act"] == "continue"
          and p.get("kind") == "reload" and len(LAUNCHES) == 1, str(p)[:300])
    lane_brief = LANE_BRIEF + "\n" + off
    p, _ = case("another open lane ticket", lane_brief, "game-up", states=states_for("ready", {LANE[1]: "proposed"}))
    check("%s: another open lane ticket still permits a continuation" % name,
          p["act"] == "continue" and p.get("open_lane") == [LANE[1]] and len(LAUNCHES) == 1, str(p)[:300])
    with patch.object(LOC, "refused_why", return_value=(True, "test: an unresolved filing refusal")):
        p, _ = case("an unresolved filing refusal", off, "game-up")
    check("%s: an unresolved filing refusal still permits a continuation" % name,
          p["act"] == "continue" and len(LAUNCHES) == 1, str(p)[:300])
    p, _ = case("a watchdog stop with opt-in", off, "game-up", result="exit-code/claude-error (exited 1)",
                out=capped_out(), continue_on_cap=1)
    check("%s: a watchdog stop with unused opt-in still permits a continuation" % name,
          p["act"] == "continue" and len(LAUNCHES) == 1, str(p)[:300])
    # the item read carries the ledger's needs (detached_helper.READ_ITEM)
    led = os.path.join(TMP, "needs_ledger.jsonl")
    with open(led, "w", encoding="utf-8") as f:
        for ev in ({"event": "file", "id": NEEDS_ITEM, "ts": "2026-12-11T00:00:00Z", "seat": "BENCH", "title": "t",
                    "for": "BENCH", "kind": "build"},
                   {"event": "needs", "id": NEEDS_ITEM, "ts": "2026-12-11T00:01:00Z", "seat": "BENCH", "to": "game-up"}):
            f.write(json.dumps(ev) + "\n")
    import subprocess
    prog = DH.READ_ITEM.replace("import model\n", "import model\nmodel.EVENTS = %r\n" % led, 1)
    r = subprocess.run([sys.executable, "-c", prog, NEEDS_ITEM], cwd=os.path.dirname(os.path.dirname(os.path.dirname(
        HERE))), capture_output=True, text=True, timeout=120)
    try:
        got = json.loads(r.stdout)
    except ValueError:
        got = {}
    check("%s: the item read carries its needs" % name, got.get("needs") == "game-up",
          "rc %d %s %s" % (r.returncode, str(got)[:200], r.stderr[-300:]))


# ---------------------------------------------------------------- a visit driver with no free game
# DirectSun visit 2, 2026-12-13: continuation 1 (...1797217044) of RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_VISIT_TWO_RUN_TWO
# started 6:57 PM PST with ArchBig and ArchSmall both held, could not rehearse, landed nothing in 4 minutes, and the
# landed guard closed the chain for good (RIMMANDRAKE_A_VISIT_WHOSE_DRIVER_ENDED_BECAUSE_NO_GAME_WAS).
DS_ITEM = "RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_VISIT_TWO_RUN_TWO"
NO_GAME = ("LEFT OPEN: Rehearsal 9 did not run: ArchBig and ArchSmall were both held, and the brief says not to wait "
           "for a game.")


def game_gates(holds=None, free=(["ArchSmall"], None)):
    """Gates of a visit driver's continuation: it landed nothing; `holds` is the hold history of its games in its life
    ({shown game: rows, or None when unread}); `free` is the free-game reading now."""
    g = Gates().as_dict()
    g["landed"] = lambda rec, now: (0, "0 work commit(s) naming %s on origin/main" % rec["item"], [])
    g["holds"] = lambda rec, since, until: dict({"ArchBig": [], "ArchSmall": []} if holds is None else holds)
    g["games"] = lambda rec: free
    return g


def ds_run(at, **extra):
    first = make_run(item=DS_ITEM, at=at - 97000)
    return make_run(item=DS_ITEM, at=at, model="sonnet", continued_from=first["unit"], continue_root=first["unit"],
                    continue_root_item=DS_ITEM, continue_n=1, **extra)


def ds_plan(rec, gates):
    return LOC.plan(rec, {"state": "doing", "notes": [dict(note(NO_GAME, rec["at"] + 240), id=DS_ITEM)]}, {},
                    now=rec["at"] + 700, gates=gates)


def take(at, unit=None, clone=None, seat="BENCH"):
    row = {"event": "take", "at": DH.iso(at), "seat": seat, "purpose": "a test hold"}
    if unit:
        row["role_unit"] = unit
    if clone:
        row["clone"] = clone
    return row


def t_a_continuation_that_had_no_game_is_not_landed_nothing():
    """A visit driver's continuation that landed no work commit, took no game in its life, and had no game free for it
    is carried on (when a game frees); one that took a game, or had one free that nobody else took, is the alarm as
    before; a hold history that cannot be read keeps the alarm."""
    base = T0 + 97000
    rec = ds_run(base)                                    # launched before the game gate: no reading at its launch
    p = ds_plan(rec, game_gates())
    check("a-continuation-that-had-no-game-is-not-landed-nothing: no game in its life, launched before the gate -> "
          "continued", p["act"] == "continue" and "no game" in str(p.get("no_game")), str(p))
    rec = ds_run(base + 1000)
    p = ds_plan(rec, game_gates({"ArchBig": [], "ArchSmall": [take(base + 1100, unit=rec["unit"])]}))
    check("a-continuation-that-had-no-game-is-not-landed-nothing: it took ArchSmall and landed nothing -> the alarm",
          p["act"] == "alarm" and "landed no work commit" in p["why"] and "ArchSmall" in str(p.get("game")), str(p))
    rec = ds_run(base + 2000, clone="/home/x/clones/ds.det")
    p = ds_plan(rec, game_gates({"ArchBig": [take(base + 2100, clone="/home/x/clones/ds.det/")], "ArchSmall": []}))
    check("a-continuation-that-had-no-game-is-not-landed-nothing: a take from its own clone is its own -> the alarm",
          p["act"] == "alarm", str(p))
    rec = ds_run(base + 3000)
    p = ds_plan(rec, game_gates({"ArchBig": [take(base + 3100)], "ArchSmall": []}))
    check("a-continuation-that-had-no-game-is-not-landed-nothing: a take no run is named on may be its own -> the alarm",
          p["act"] == "alarm" and "not attributed" in str(p.get("game")), str(p))
    rec = ds_run(base + 4000, continue_games_free=["ArchBig"])
    p = ds_plan(rec, game_gates())
    check("a-continuation-that-had-no-game-is-not-landed-nothing: ArchBig free at its launch, nobody took it -> the "
          "alarm", p["act"] == "alarm" and "ArchBig" in str(p.get("game")), str(p))
    rec = ds_run(base + 5000, continue_games_free=["ArchBig"])
    p = ds_plan(rec, game_gates({"ArchBig": [take(base + 5060, unit="rm-detached-bench-another-1", clone="/home/y")],
                                 "ArchSmall": []}))
    check("a-continuation-that-had-no-game-is-not-landed-nothing: the game free at its launch was taken by another "
          "run first -> continued", p["act"] == "continue" and "ArchBig" in str(p.get("no_game")), str(p))
    rec = ds_run(base + 6000)
    p = ds_plan(rec, game_gates({"ArchBig": None, "ArchSmall": []}))
    check("a-continuation-that-had-no-game-is-not-landed-nothing: a hold history it could not read keeps the alarm",
          p["act"] == "alarm" and "could not be read" in str(p.get("game")), str(p))


def t_an_in_game_continuation_starts_only_when_a_game_is_free():
    """The continuation step of an in-game run launches only when a game it may take is free, and records the free
    games; with none free it waits (no skip); a reading it could not make is a named no; other runs never read games."""
    base = T0 + 105000
    rec = ds_run(base)
    g = game_gates(free=([], "no game it may take is free (ArchBig: HELD by BENCH; ArchSmall: HELD by BENCH)"))
    p = ds_plan(rec, g)
    r = DH.read_record(rec["unit"])
    r["continue_plan"] = p
    DH.write_record(r)
    del LAUNCHES[:]
    res = LOC.run(rec["unit"], now=base + 730, launch_fn=fake_launch, gates=g, reader=open_reader("doing"))
    saved = DH.read_record(rec["unit"])
    check("an-in-game-continuation-starts-only-when-a-game-is-free: none free -> no launch, a wait on the game",
          not LAUNCHES and (saved.get("continue_waits") or {}).get("on") == "game" and not saved.get("continue_skipped")
          and "free game" in res.get("why", ""), "%s %s" % (res, saved.get("continue_waits")))
    res = LOC.run(rec["unit"], now=base + 800, launch_fn=fake_launch, gates=game_gates(), reader=open_reader("doing"))
    x = (LAUNCHES[0].get("extra") or {}) if LAUNCHES else {}
    check("an-in-game-continuation-starts-only-when-a-game-is-free: a free game -> launched, the free games recorded",
          len(LAUNCHES) == 1 and x.get("continue_games_free") == ["ArchSmall"], "%s %s" % (res, x))
    rec = ds_run(base + 1000)
    p = ds_plan(rec, game_gates())
    r = DH.read_record(rec["unit"])
    r["continue_plan"] = p
    DH.write_record(r)
    del LAUNCHES[:]
    res = LOC.run(rec["unit"], now=base + 1730, launch_fn=fake_launch, reader=open_reader("doing"),
                  gates=game_gates(free=(None, "ArchBig: COULD NOT LOOK: the lock is UNREADABLE")))
    check("an-in-game-continuation-starts-only-when-a-game-is-free: a reading it could not make -> no launch, named",
          not LAUNCHES and "COULD NOT LOOK" in res.get("why", "") and not DH.read_record(rec["unit"]).get("continue_waits"),
          str(res))
    other = make_run(at=base + 2000)
    p = LOC.plan(other, {"state": "claimed", "notes": [note(LEFT, base + 2500)]}, {}, now=base + 2700,
                 gates=Gates().as_dict())
    r = DH.read_record(other["unit"])
    r["continue_plan"] = p
    DH.write_record(r)
    del LAUNCHES[:]

    def never(rec):
        raise AssertionError("an offline run read the games")
    res = LOC.run(other["unit"], now=base + 2730, launch_fn=fake_launch, reader=open_reader(),
                  gates=dict(Gates().as_dict(), games=never))
    check("an-in-game-continuation-starts-only-when-a-game-is-free: a run that is not in-game reads no game",
          len(LAUNCHES) == 1 and "continue_games_free" not in (LAUNCHES[0].get("extra") or {}), str(res))
    # the account plan's timed pass kicks a run that waits on the game only once a game is free
    import control as C
    kicks = []

    class Ran:
        returncode, stdout, stderr, refused, why = 0, "", "", False, ""
    w = ds_run(base + 3000)
    r = DH.read_record(w["unit"])
    r.update(continue_plan=ds_plan(w, game_gates()), continue_waits={"at": base + 3700, "why": "game: none", "on": "game"})
    DH.write_record(r)
    real, C.launch_unit = C.launch_unit, lambda argv, spec, **k: kicks.append(spec) or Ran()
    try:
        LOC.kick_waiting(base + 3760, plan_dir=_plan_dir("plan_game1", {"state": "none", "at": DH.iso(base + 3760)}),
                         gates=game_gates(free=([], "no game it may take is free (ArchBig: HELD)")))
        check("an-in-game-continuation-starts-only-when-a-game-is-free: the timed pass does not kick it while no game "
              "is free", not [k for k in kicks if k["unit"].startswith(w["unit"])], str(kicks))
        LOC.kick_waiting(base + 3820, plan_dir=_plan_dir("plan_game2", {"state": "none", "at": DH.iso(base + 3820)}),
                         gates=game_gates())
        check("an-in-game-continuation-starts-only-when-a-game-is-free: the timed pass kicks it once a game is free",
              [k["unit"] for k in kicks if k["unit"].startswith(w["unit"])] == [w["unit"] + "-continue"], str(kicks))
    finally:
        C.launch_unit = real


# ---------------------------------------------------------------- a later driver of the same visit
# Pyrelands visit 6, 2026-12-14: RUN_THREE ended at 8:46 AM PST with a LEFT OPEN note (every game held); the Dispatch
# step filed and launched RUN_FOUR at 9:08, which drove the visit on Steve3; at 9:50 the continuation step launched
# RUN_THREE's continuation anyway, with Steve2 kept for it: a second driver of one visit_6 folder. relaunched() read
# only later runs of RUN_THREE's own item.
PV_MOD = "Pyrelands"


def pv_run(item, at, mod=PV_MOD, **extra):
    return make_run(item=item, at=at, env={"RM_CONTROL_MOD": mod, "RM_CONTROL_STAGE": "in_game"}, **extra)


def t_a_later_driver_of_the_same_visit_stops_the_continuation():
    """The continuation step of a visit's driver launches nothing when a later in-game driver of the same mod was
    launched after the run began (another item: the Dispatch step's next RUN_<N>); a later share run of the visit, or a
    later driver of another mod, does not stop it. A share can continue beside a later driver."""
    base = T0 + 113000
    three = "RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_THREE"
    four = "RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR"
    share = "RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_SHARE"
    for what, prior, later, want_launch in (
            ("a later driver of the same mod", three, lambda b: pv_run(four, b + 1300, status="running"), False),
            ("a later share run of the same visit", three, lambda b: pv_run(share, b + 1300, status="running"), True),
            ("a later driver of another mod", three,
             lambda b: pv_run("RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_VISIT_TWO_RUN_THREE", b + 1300, mod="DirectSun",
                              status="running"), True),
            ("a later driver beside a share run", share, lambda b: pv_run(four, b + 1300, status="running"), True)):
        base += 10000
        rec = pv_run(prior, base)
        g = game_gates()
        g["landed"] = lambda rec, now: (1, "test: one work commit landed", ["0123456789"])
        p = LOC.plan(rec, {"state": "doing", "notes": [dict(note(NO_GAME, base + 240), id=prior)]}, {},
                     now=base + 700, gates=g)
        r = DH.read_record(rec["unit"])
        r["continue_plan"] = p
        DH.write_record(r)
        other = later(base)
        del LAUNCHES[:]
        res = LOC.run(rec["unit"], now=base + 1400, launch_fn=fake_launch, gates=g, reader=open_reader("doing"))
        if want_launch:
            check("a-later-driver-of-the-same-visit-stops-the-continuation: %s -> launched" % what,
                  len(LAUNCHES) == 1, "%s %s" % (p.get("act"), res))
        else:
            check("a-later-driver-of-the-same-visit-stops-the-continuation: %s -> no launch, named" % what,
                  not LAUNCHES and other["unit"] in str(res.get("why")), "%s %s" % (p.get("act"), res))


def main():
    for t in (test_open_with_note, test_closed, test_lane, t_a_continuation_that_landed_is_continued_without_a_count,
              t_a_continuation_that_landed_nothing_is_an_alarm, test_capped, test_killed_voided, test_gates,
              test_finish_kicks, t_the_continuation_carries_the_machine_settings, test_launch_records_opt_in,
              test_waiting,
              t_an_owed_run_is_continued_to_close_or_say, t_an_owed_continuation_that_ends_owed_again_is_an_alarm,
              t_a_left_open_in_the_result_counts_as_the_note, t_a_left_open_mention_inside_a_sentence_is_not_a_note,
              t_a_late_remark_keeps_the_report,
              t_a_lane_ticket_under_a_running_wait_is_skipped,
              t_the_step_rereads_the_target_before_launch, t_launch_checks_are_skipped_only_for_the_same_item,
              t_an_open_lane_item_is_its_own_target,
              t_an_alarm_whose_log_write_failed_is_retried, t_the_alarm_honours_the_run_root,
              t_the_run_end_note_carries_no_spend_sentence, t_a_blind_role_never_resumes,
              t_a_builder_heading_about_blindness_keeps_its_checkpoint,
              t_a_checkpoint_resumes_on_the_next_account, t_an_unusable_checkpoint_starts_fresh,
              t_a_blind_checkpoint_starts_fresh, t_a_drain_at_launch_parks_the_checkpoint_again,
              t_a_run_stopped_at_an_easy_spot_with_a_left_open_note_is_continued,
              t_a_stop_that_ends_the_work_is_never_continued, t_a_hand_void_beside_a_stop_still_bars_the_carry_on,
              t_a_stopped_run_waits_for_the_account_gate_as_a_new_run, t_a_stopped_run_waits_for_its_stop_switch_to_lift,
              t_a_brief_that_only_mentions_a_lane_names_no_lane,
              t_a_bundle_restart_line_claims_no_daily_limit,
              t_a_context_reload_continues_fresh_without_owed_or_daily_limit,
              t_a_bundle_restart_resumes_its_session, t_a_resumed_bundle_reads_its_members_from_the_restart,
              t_a_bundle_that_asked_for_a_fresh_context_restarts_fresh,
              t_a_run_a_machine_restart_killed_is_continued_fresh, t_a_kill_that_was_not_a_restart_plans_none,
              t_a_restart_killed_run_whose_item_closed_plans_none, t_an_unreadable_boot_is_a_named_no,
              t_finish_continues_a_restart_killed_run, t_the_tick_finishes_a_restart_killed_run_at_once,
              t_a_run_that_ended_its_own_work_starts_no_continuation,
              t_an_offline_fixer_whose_item_needs_the_game_starts_no_continuation,
              t_the_first_line_of_a_relaunch_brief_says_what_the_record_shows,
              t_a_continuation_that_had_no_game_is_not_landed_nothing,
              t_an_in_game_continuation_starts_only_when_a_game_is_free,
              t_a_later_driver_of_the_same_visit_stops_the_continuation):
        try:
            t()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(t.__name__ + " raised", False, "%s: %s" % (type(e).__name__, e))
    print("selftest_left_open_continue: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
