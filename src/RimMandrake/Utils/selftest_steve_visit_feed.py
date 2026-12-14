#!/usr/bin/env python3
"""selftest_steve_visit_feed.py - an open in-game visit's testq checks go to the SteveDesktop lane ahead of filler
(RIMMANDRAKE_ROUTE_VISIT_TESTQ_CHECKS_AHEAD_OF_FILLER; page design/specs/2026-11-22-steve-idle-takeable/boundary.md).

The ticket's acceptance test: a dispatch reading naming one waiting script check, the lane idle or on a filler
job on another mod, one testq tick's feed step (testq.visit_feed_step), and then ops_watch.c_steve_takeable must read
state `busy`. Before the fix the tick had no such step and the reading stayed `waiting` (live: 633 min, 2026-11-23).
The fixtures are selftest_steve_idle_takeable.py's (temp dirs; nothing live is read). The fixture's checks are in no
real test table, so the feed's pick (visit_feed.pick_checks) and submit's fill from the table (testq.fill_checks) are
stubbed, as are modcheck's preview and the is-it-on-origin/main check; the rest of `testq.py submit` runs as it is: the
owner's hold, the job schema, the tier check, the duplicate check, the pending record. Chain checks are not the feed's
(design/RimMandrake/could_not_look_census_2026-12-13.md): every check here goes by its script."""
import json
import os
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import selftest_steve_idle_takeable as F  # noqa: E402  (sets TESTQ_QUEUE and the other fixture env first)
sys.path.insert(0, str(HERE / "testq"))
import testq as T  # noqa: E402
import coverage as C  # noqa: E402

FAILS = []
NOW = F.NOW


def check(cond, msg):
    print("%s %s" % ("ok  " if cond else "FAIL", msg))
    if not cond:
        FAILS.append(msg)


_reset = F.reset


SEEDED = F.TMP / "control_seeded.db"


def reset():
    """selftest_steve_idle_takeable's clean lane, with the control store made (the owner-hold list reads from it). The
    store is made and seeded once, then copied: a seeding per reset cost about 5 s, over 4 minutes a run."""
    _reset()
    sys.path.insert(0, str(HERE.parent / "rimflow"))
    import control
    if not SEEDED.is_file():
        control.init(str(SEEDED))
        con = sqlite3.connect(str(SEEDED))
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")      # the whole store in the one file that is copied
        con.close()
    db = Path(os.environ["RM_CONTROL_DB"])
    db.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(str(SEEDED), str(db))


F.reset = reset
T.preview = lambda mod, sel: {"refusal": None, "rows": None, "drivers": [], "chains": list(sel.get("chains") or []),
                              "driver_chains": None, "floor_uncovered": None}
T.published = lambda sha: True
sys.path.insert(0, str(HERE / "testq"))
import visit_feed as VF  # noqa: E402


def _fill(a, ids):
    a.profile = a.profile or "tier:" + F.TIER["tier"]     # the fixture's checks are on F.TIER, in no test table
    return None


T.fill_checks = _fill
VF.pick_checks = lambda mod, groups, root, n: sorted(groups[sorted(groups)[0]])[:n]     # one tier, at most N checks


def step():
    """One tick's feed step; None (and nothing done) where the tick has no such step."""
    fn = getattr(T, "visit_feed_step", None)
    if fn is None:
        print("     testq has no visit_feed_step: the tick does nothing for a waiting visit check")
        return None
    out = fn(now=NOW)
    print("     feed -> %s" % json.dumps(out)[:300])
    return out


def pending():
    return [T.read_json(str(p)) for p in sorted((F.TMP / "testq" / "pending").glob("*.json"))]


def visit_jobs():
    return [j for j in pending() if j and j.get("requested_by") != "BENCH.filler"]


def t_a_check_the_host_cannot_run_is_not_sent():
    # ask-lane-after-host-facts: stale and absent are two answers; neither sends the check; whole facts do
    for what, kw, state, word in (
            ("stale facts", {"at": NOW - 3 * 3600}, "unmeasured", "could not look"),
            ("a part of the facts that was not read", {"mods": None}, "unmeasured", "could not look"),
            ("a mod the games lack", {"mods": ["brrainz.harmony", "brrainz.rimbridgeserver"]}, "refused", "absent"),
            ("the site save the games lack", {"saves": []}, "refused", "absent"),
            ("a Python package the host lacks", {"python": {"numpy": True, "lxml": False, "PIL": True}}, "refused", "absent")):
        F.reset()
        F.dispatch(F.one())
        F.facts(**kw)
        out = step() or {}
        check(out.get("state") == state and word in json.dumps(out.get("facts")) and not visit_jobs(),
              "a-check-the-host-cannot-run-is-not-sent: %s -> %s, %s" % (what, out.get("state"), out.get("facts")))
    F.reset()
    F.dispatch(F.one())
    os.remove(str(F.TMP / "testq" / "host_facts.json"))
    out = step() or {}
    check(out.get("state") == "unmeasured" and not visit_jobs(), "a-check-the-host-cannot-run-is-not-sent: no facts file -> %s" % out.get("state"))
    F.facts(mods=["brrainz.harmony", "brrainz.rimbridgeserver", "owlchemist.cherrypicker"])     # no lwm.deepstorage
    ws = {"ExplosiveKnockback": {"opened": 0, "visit": 1, "groups": {("explosiveknockback_visit", "proof"): ["a"], ("flowworks", "release"): ["b"]}}}
    got = VF.facts_gate(ws, NOW, T.REPO)
    check(list(got.get("ExplosiveKnockback", {})) == ["a"] and "lwm.deepstorage is absent" in str(got)
          and list(ws["ExplosiveKnockback"]["groups"]) == [("flowworks", "release")],
          "a-check-the-host-cannot-run-is-not-sent: only the script check whose tier lacks a mod is held (%s)" % got)
    F.facts(at=NOW - 3 * 3600)
    hold, plan = T.facts_hold("FlowWorks", NOW), T.fill_plan("FlowWorks", 4, 200, now=NOW)
    check("could not look" in str(hold) and plan["verdict"] == "facts", "a-check-the-host-cannot-run-is-not-sent: the filler holds on stale facts (%s)" % plan.get("text"))
    os.remove(str(F.TMP / "testq" / "host_facts.json"))
    other, real, T.LIVE_QHOME = T.facts_hold("FlowWorks", NOW), T.LIVE_QHOME, T.QHOME
    live, T.LIVE_QHOME = T.facts_hold("FlowWorks", NOW), real
    check("missing" in str(live) and other is None, "a-check-the-host-cannot-run-is-not-sent: no facts file holds the live queue's filler (%s)" % live)
    F.facts()
    check(T.facts_hold("FlowWorks", NOW) is None, "a-check-the-host-cannot-run-is-not-sent: whole facts hold no filler")


def t_a_waiting_check_is_queued_ahead_of_filler():
    # the ticket's case: one waiting check (p0) on Pyrelands visit 6, the lane idle
    F.reset()
    F.dispatch(F.one())
    step()
    p = F.read("idle lane, one check waits, after one tick")
    check((p.get("x") or {}).get("state") == "busy",
          "a-waiting-check-is-queued-ahead-of-filler: the lane reads busy after one tick (%s %s)"
          % (p.get("m"), (p.get("x") or {}).get("state")))
    js = visit_jobs()
    j = js[0] if js else {}
    check(len(js) == 1 and j.get("mod") == "Pyrelands" and "p0" in (j.get("selector") or {}).get("checks", [])
          and j.get("lane") == "stevedesktop" and j.get("requested_by") == "BENCH.visit"
          and j.get("priority", 0) > 20 and not j.get("owner_gate"),
          "a-waiting-check-is-queued-ahead-of-filler: one ready job on Pyrelands p0, by BENCH.visit, above the "
          "filler's priority (%s)" % {k: j.get(k) for k in ("mod", "selector", "requested_by", "priority", "lane")})
    check(T.fill_plan("CrackedLands", 4, 50, now=NOW)["verdict"] == "busy",
          "a-waiting-check-is-queued-ahead-of-filler: the filler then queues nothing (fill_plan busy)")
    # a filler job on another mod runs: the visit job still queues behind it, ready, and the lane reads busy
    F.reset()
    F.dispatch(F.one())
    F.running(F.job("J-fill", "CrackedLands", ["claim_crew"], by="BENCH.filler"))
    step()
    p = F.read("filler on CrackedLands, one check waits, after one tick")
    js = visit_jobs()
    check((p.get("x") or {}).get("state") == "busy" and len(js) == 1 and js[0].get("priority", 0) == 40,
          "a-waiting-check-is-queued-ahead-of-filler: beside a filler job on another mod (%s, priorities %s)"
          % ((p.get("x") or {}).get("state"), [j.get("priority") for j in js]))
    # a second tick queues no second job while the first waits or runs, even for another waiting mod
    F.reset()
    F.dispatch(F.today())
    step()
    again = step() or {}
    check(len(visit_jobs()) == 1 and again.get("state") == "busy",
          "a-waiting-check-is-queued-ahead-of-filler: one visit job at a time, the next tick reads busy (%d, %s)"
          % (len(visit_jobs()), again.get("state")))


def t_a_visit_opening_with_an_offset_reads():
    # the live form (maturation writes the opening in local time with its offset): 1 h ago as -08:00
    F.reset()
    b = F.one()
    b["Pyrelands"]["opened"] = time.strftime("%Y-%m-%dT%H:%M:%S-08:00", time.gmtime(NOW - 3600 - 8 * 3600))
    F.dispatch(b)
    F.done(F.job("J-early", "Pyrelands", ["p0"]), "DONE", NOW - 2 * 3600)      # before that opening: drains nothing
    out = step() or {}
    check(out.get("state") == "queued" and len(visit_jobs()) == 1,
          "a-visit-opening-with-an-offset-reads: %s queues its waiting check (%s)" % (b["Pyrelands"]["opened"],
                                                                                    out.get("state")))
    F.reset()
    b = F.one()
    b["Pyrelands"]["opened"] = "last tuesday"
    F.dispatch(b)
    out = step() or {}
    check(not visit_jobs() and out.get("state") == "unmeasured" and "Pyrelands" in str(out.get("why")),
          "a-visit-opening-with-an-offset-reads: an unreadable opening is named, never quiet (%s)" % out.get("state"))


def t_the_owners_hold_and_gate_still_stop_a_check():
    F.reset()
    b = F.one()
    b["Pyrelands"]["held"] = True
    F.dispatch(b)
    step()
    check(not visit_jobs(), "the-owners-hold-and-gate-still-stop-a-check: a held mod gets no job (%d)" % len(visit_jobs()))
    F.reset()
    F.dispatch(F.one())
    F.wjson(os.environ["RM_OWNER_HOLD_FILE"], {"holds": [{"mod": "Pyrelands", "date": "2026-11-22", "said": "hold"}]})
    step()
    check(not visit_jobs(), "the-owners-hold-and-gate-still-stop-a-check: the live hold list refuses it too (%d)"
          % len(visit_jobs()))
    F.reset()
    F.dispatch(F.one())
    F.pending(F.job("J-gate", "Pyrelands", ["p0"], owner_gate="his look first"))
    step()
    check(not visit_jobs()[1:] and all(j.get("owner_gate") for j in visit_jobs()),
          "the-owners-hold-and-gate-still-stop-a-check: a check whose job waits on his gate is not sent again (%s)"
          % [j.get("id") for j in visit_jobs()])
    F.reset()
    b = F.one()
    b["Pyrelands"]["blocked"] = ["a Conductor hold stands on stage 6"]
    F.dispatch(b)
    step()
    check(not visit_jobs(), "the-owners-hold-and-gate-still-stop-a-check: a blocked visit gets no job")
    F.reset()
    b = F.one()
    b["Pyrelands"]["owed"] = "exit not met"
    b["Pyrelands"]["scripts"] = {"p_sc": {"tier": "pyrelands", "build": "release"}}
    F.dispatch(b)
    step()
    check(not visit_jobs(), "the-owners-hold-and-gate-still-stop-a-check: a visit whose exit is written (exit not met) gets no job")


def t_nothing_waits_nothing_is_sent():
    F.reset()
    F.dispatch(F.one())
    _ran("J-a", "DONE", None, NOW - 20 * 60, rows=[{"row": "p0", "verdict": "PASS"}])
    step()
    check(not visit_jobs(), "nothing-waits-nothing-is-sent: a check read PASS since the opening is drained")
    F.reset()
    F.dispatch(F.one())
    _ran("J-early", "DONE", None, NOW - 2 * 3600, rows=[{"row": "p0", "verdict": "PASS"}])  # before the opening (1 h ago)
    step()
    check(len(visit_jobs()) == 1, "nothing-waits-nothing-is-sent: a run before the opening drains nothing")
    # two refusals of the job itself since the opening: not sent a third time (the filler brake's two-in-a-row evidence)
    F.reset()
    F.dispatch(F.one())
    for jid, at in (("J-i1", NOW - 40 * 60), ("J-i2", NOW - 20 * 60)):
        F.done(F.job(jid, "Pyrelands", ["p0"], by="BENCH.visit"), "INVALID", at)
        p = F.TMP / "testq" / "done" / (jid + ".json")
        rec = T.read_json(str(p))
        rec["result"]["cause"] = "BLOCKED_SELECTION"
        F.wjson(p, rec)
    out = step() or {}
    check(not visit_jobs() and "p0" in json.dumps(out.get("spent") or {}),
          "nothing-waits-nothing-is-sent: a check that failed twice since the opening is named, not sent (%s)"
          % out.get("spent"))
    # a DONE run whose row for the check was UNMEASURED (no site) drains nothing, and twice stops it
    F.reset()
    F.dispatch(F.one())
    p = F.TMP / "testq" / "done" / "J-dry.json"
    F.wjson(p, {"job": F.job("J-dry", "Pyrelands", ["p0"]), "result": {
        "outcome": "DONE", "started": F.iso(NOW - 900), "finished": F.iso(NOW - 600),
        "rows": [{"chain": "checks", "row": "p0", "verdict": "UNMEASURED", "detail": "UNMEASURED SITE"}]}})
    step()
    check(len(visit_jobs()) == 1, "nothing-waits-nothing-is-sent: a DONE run that measured nothing drains nothing (%d)"
          % len(visit_jobs()))
    F.reset()
    F.dispatch(F.one())
    for k in (1, 2):
        F.wjson(F.TMP / "testq" / "done" / ("J-dry%d.json" % k), {"job": F.job("J-dry%d" % k, "Pyrelands", ["p0"]),
                "result": {"outcome": "DONE", "started": F.iso(NOW - 900 * k), "finished": F.iso(NOW - 600 * k),
                           "rows": [{"chain": "checks", "row": "p0", "verdict": "UNMEASURED"}]}})
    out = step() or {}
    check(not visit_jobs() and out.get("state") == "backoff" and not (out.get("spent") or {}).get("Pyrelands"),
          "nothing-waits-nothing-is-sent: two DONE runs that measured nothing hold it back, spent nothing (%s %s)"
          % (out.get("state"), out.get("spent")))
    F.reset()
    F.dispatch(F.one())
    F.wjson(F.TMP / "testq" / "done" / "J-meas.json", {"job": F.job("J-meas", "Pyrelands", ["p0", "p1"]), "result": {
        "outcome": "DONE", "started": F.iso(NOW - 900), "finished": F.iso(NOW - 600),
        "rows": [{"chain": "checks", "row": "p0", "verdict": "FAIL"}, {"chain": "checks", "row": "p1", "verdict": "UNMEASURED"}]}})
    step()
    check(not visit_jobs(), "nothing-waits-nothing-is-sent: a DONE run with a FAIL row drains the check")
    # the stop file and a pause stop it
    F.reset()
    F.dispatch(F.one())
    (F.TMP / "testq" / "fill.stop").write_text("stop")
    step()
    check(not visit_jobs(), "nothing-waits-nothing-is-sent: fill.stop stops the feed")
    F.reset()
    F.dispatch(F.one())
    T.S.dump({"since": F.iso(NOW - 60), "reason": "test"}, str(F.TMP / "testq" / "paused.json"))
    step()
    check(not visit_jobs(), "nothing-waits-nothing-is-sent: a paused lane gets no job")


def _refused(jid, cause, fin, checks=("p0",)):
    """A done record the worker refused before the check ran (live: Steve2's `Steve2 is running; it rewrites Prefs.xml
    on exit`, REFUSED LOAD, 46 of 53 Steve2 jobs 2026-11-23)."""
    p = F.TMP / "testq" / "done" / (jid + ".json")
    F.wjson(p, {"job": F.job(jid, "Pyrelands", list(checks), by="BENCH.visit"), "host": "stevedesktop.b",
                "result": {"outcome": "REFUSED", "cause": cause, "note": "Steve2 is running; it rewrites Prefs.xml",
                           "started": F.iso(fin - 60), "finished": F.iso(fin)}})
    os.utime(p, (fin, fin))


def t_a_lane_refusal_does_not_spend_a_check():
    # live 2026-11-23: four FlowWorks visit jobs refused LOAD on Steve2 at 15:57-16:03Z spent six checks; the feed
    # read `quiet` for six hours with the checks never run. A refusal before the check ran measured nothing about it.
    for cause in sorted(T.ARCH_BOUNCE | {"SYNC"}):
        F.reset()
        F.dispatch(F.one())
        _refused("J-r1", cause, NOW - 50 * 60)
        _refused("J-r2", cause, NOW - 40 * 60)
        out = step() or {}
        js = visit_jobs()
        check(out.get("state") == "queued" and len(js) == 1 and "p0" in js[0]["selector"]["checks"]
              and "p0" not in json.dumps(out.get("spent") or {}),
              "a-lane-refusal-does-not-spend-a-check: two REFUSED %s runs since the opening still queue p0 (%s, %s)"
              % (cause, out.get("state"), out.get("spent")))
    # just refused: held back a while (not resent into the same refusal every tick), and named, never `quiet`
    F.reset()
    F.dispatch(F.one())
    _refused("J-r3", "LOAD", NOW - 60)
    out = step() or {}
    check(not visit_jobs() and out.get("state") == "backoff" and "p0" in json.dumps(out.get("backoff") or {}),
          "a-lane-refusal-does-not-spend-a-check: a check refused 1 min ago waits out its backoff, named (%s %s)"
          % (out.get("state"), out.get("backoff")))
    F.reset()
    F.dispatch(F.one())
    _refused("J-r4", "LOAD", NOW - 60 - __import__("visit_feed").BOUNCE_BACKOFF_S)
    out = step() or {}
    check(out.get("state") == "queued" and len(visit_jobs()) == 1,
          "a-lane-refusal-does-not-spend-a-check: past the backoff it is sent again (%s)" % out.get("state"))
    # a refusal for a cause about the mod (not the lane) still counts: two stop it
    F.reset()
    F.dispatch(F.one())
    _refused("J-r5", "PREFLIGHT", NOW - 50 * 60)
    _refused("J-r6", "PREFLIGHT", NOW - 40 * 60)
    out = step() or {}
    check(not visit_jobs() and (out.get("spent") or {}).get("Pyrelands") == {"p0": 2},
          "a-lane-refusal-does-not-spend-a-check: two REFUSED PREFLIGHT runs still stop it (%s)" % out.get("spent"))


def _ran_job(j, at, rows):
    F.done(dict(j), "DONE", at)
    p = F.TMP / "testq" / "done" / (j["id"] + ".json")
    rec = T.read_json(str(p))
    rec["result"]["rows"] = rows
    p.write_text(json.dumps(rec))


def _ran(jid, outcome, cause, at, rows=None, cancelled=False):
    F.done(F.job(jid, "Pyrelands", ["p0"], by="BENCH.visit"), outcome, at)
    p = F.TMP / "testq" / "done" / (jid + ".json")
    rec = T.read_json(str(p))
    rec["result"].update(cause=cause, rows=rows or [])
    if cancelled:
        rec["cancelled"] = True
    p.write_text(json.dumps(rec))


def t_visit_feed_spends_a_check_only_on_its_own_fault():
    """One failure classifier: an outcome that is not the check's own spends nothing, and is named."""
    tag = "visit-feed-spends-a-check-only-on-its-own-fault"
    dry = [{"chain": "checks", "row": "p0", "verdict": "UNMEASURED"}]
    for label, kw, word in (("two INTERRUPTED/CRASH", dict(outcome="INTERRUPTED", cause="CRASH"), "KILLED"),
                            ("two INVALID/GAME_DIED", dict(outcome="INVALID", cause="GAME_DIED"), "UNRESOLVED"),
                            ("two INVALID/CANARY", dict(outcome="INVALID", cause="CANARY"), "APPARATUS FAULT"),
                            ("two DONE, every row UNMEASURED", dict(outcome="DONE", cause=None, rows=dry),
                             "COULD NOT LOOK")):
        F.reset()
        F.dispatch({"Pyrelands": F.entry(6, NOW - 6 * 3600, ["p0"])})
        _ran("J-x1", at=NOW - 5 * 3600, **kw)
        _ran("J-x2", at=NOW - 4 * 3600, **kw)
        out = step() or {}
        js = visit_jobs()
        check(out.get("state") == "queued" and len(js) == 1 and "p0" in js[0]["selector"]["checks"]
              and "p0" not in json.dumps(out.get("spent") or {})
              and ((out.get("faults") or {}).get("Pyrelands") or {}).get("p0") == {word: 2},
              "%s: %s spend nothing, named %s (%s, spent %s, faults %s)"
              % (tag, label, word, out.get("state"), out.get("spent"), out.get("faults")))
    # each such run in a row doubles the wait, so a check the lane cannot measure never spins it
    F.reset()
    F.dispatch({"Pyrelands": F.entry(6, NOW - 6 * 3600, ["p0"])})
    for k, at in enumerate((4 * 3600, 3 * 3600, 25 * 60)):
        _ran("J-y%d" % k, "INTERRUPTED", "CRASH", NOW - at)
    out = step() or {}
    check(not visit_jobs() and out.get("state") == "backoff" and "p0" in json.dumps(out.get("backoff") or {})
          and (out.get("faults") or {}).get("Pyrelands", {}).get("p0") == {"KILLED": 3},
          "%s: three in a row wait 40 min, named, never `quiet` (%s %s)" % (tag, out.get("state"), out.get("backoff")))
    F.reset()
    F.dispatch({"Pyrelands": F.entry(6, NOW - 6 * 3600, ["p0"])})
    for k in range(9):
        _ran("J-z%d" % k, "INTERRUPTED", "CRASH", NOW - 5 * 3600 + k * 600)
    _ran("J-z9", "INTERRUPTED", "CRASH", NOW - 2 * 3600 - 60)
    out = step() or {}
    check(out.get("state") == "queued", "%s: the wait is never longer than FAULT_BACKOFF_MAX_S (%s)" % (tag, out.get("state")))
    # an outcome nobody can class spends nothing and is named
    F.reset()
    F.dispatch({"Pyrelands": F.entry(6, NOW - 6 * 3600, ["p0"])})
    _ran("J-w1", "EXPLODED", None, NOW - 5 * 3600)
    _ran("J-w2", "EXPLODED", None, NOW - 4 * 3600)
    out = step() or {}
    check(out.get("state") == "queued" and (out.get("faults") or {}).get("Pyrelands", {}).get("p0") == {"UNCLASSED": 2},
          "%s: an unknown outcome spends nothing and is named (%s %s)" % (tag, out.get("state"), out.get("faults")))


def t_could_not_look_sends_nothing():
    for label, setup in (("no dispatch reading", lambda: None),
                         ("a stale reading", lambda: F.dispatch(F.one(), age=3600)),
                         ("no ingame_testq block", lambda: F.dispatch(F.one(), drop=True))):
        F.reset()
        setup()
        out = step() or {}
        check(not visit_jobs() and out.get("state") == "unmeasured" and out.get("why"),
              "could-not-look-sends-nothing: %s -> no job, the cause named (%s)" % (label, out.get("why")))
    # a temp queue that names no dispatch reading never reads the live one
    F.reset()
    F.dispatch(F.one())
    saved = os.environ.pop("RM_MATURATION_DISPATCH_DIR")
    try:
        out = step() or {}
    finally:
        os.environ["RM_MATURATION_DISPATCH_DIR"] = saved
    check(not visit_jobs() and out.get("state") == "unmeasured" and "not the live one" in str(out.get("why")),
          "could-not-look-sends-nothing: a test queue with no dispatch reading of its own reads none (%s)"
          % out.get("why"))


def t_mods_take_turns():
    F.reset()
    b = F.today()
    b["FlowWorks"]["opened"] = F.iso(NOW - 3600)      # Pyrelands opened 6 h ago, FlowWorks 1 h ago
    F.dispatch(b)
    step()
    first = [j["mod"] for j in visit_jobs()]
    js = visit_jobs()
    for j in js:        # the first job ran DONE and read its checks; Pyrelands' other checks still wait, the turn passes
        os.remove(str(F.TMP / "testq" / "pending" / (j["id"] + ".json")))
        _ran_job(j, NOW - 30, [{"chain": "checks", "row": k, "verdict": "PASS"} for k in j["selector"]["checks"]])
    step()
    second = [j["mod"] for j in visit_jobs()]
    check(first == ["Pyrelands"] and second == ["FlowWorks"],
          "mods-take-turns: the earliest-opened visit first, then the mod fed longest ago (%s, %s)" % (first, second))


def t_filler_prefers_advancing_mods():
    saved = os.environ.get("TESTQ_FILL_MODS")
    os.environ["TESTQ_FILL_MODS"] = "Abyss Pyrelands Cuisine FlowWorks Sarlacc"
    old = getattr(C, "advancing", None)
    try:
        C.advancing = lambda: ["Pyrelands", "FlowWorks", "GimmeSomeSlack"]
        got = C.fill_order(C.fill_mods(), "Cuisine")
        check(got[:2] == ["Pyrelands", "FlowWorks"] and sorted(got) == sorted(os.environ["TESTQ_FILL_MODS"].split()),
              "filler-prefers-advancing-mods: the advancing mods walk first, every mod still walked (%s)" % got)
        got = C.fill_order(C.fill_mods(), "Pyrelands")
        check(got[:2] == ["FlowWorks", "Pyrelands"],
              "filler-prefers-advancing-mods: the advancing mods take turns among themselves (%s)" % got)
    finally:
        if old is not None:
            C.advancing = old
        if saved is None:
            os.environ.pop("TESTQ_FILL_MODS", None)
        else:
            os.environ["TESTQ_FILL_MODS"] = saved


def t_site_saves_ship_when_the_registry_changes():
    saved = T.def_settings_digest
    T.def_settings_digest = lambda: "cuts-v1"       # the real one reads ArchBig's Config (over ssh from SteveDesktop)
    try:
        _site_saves_ship()
    finally:
        T.def_settings_digest = saved


def _site_saves_ship():
    calls = []

    def run_ok():
        calls.append("ok")
        return 0, "same site calm"

    def run_bad():
        calls.append("bad")
        return 1, "UNMEASURED site pyrelands"
    stage = F.TMP / "testq" / T.SITE_STAGE
    if stage.exists():
        stage.unlink()
    a = T.site_stage_step(now=NOW, run=run_ok)
    b = T.site_stage_step(now=NOW + 60, run=run_ok)
    check(a.get("state") == "ran" and b.get("state") == "unchanged" and calls == ["ok"],
          "site-saves-ship-when-the-registry-changes: a new registry ships once, then not every tick (%s)" % calls)
    d = T.read_json(str(stage))
    d["registry"] = "0" * 64                                    # the registry changed since the last copy
    T.S.dump(d, str(stage))
    T.site_stage_step(now=NOW + 120, run=run_bad)
    T.site_stage_step(now=NOW + 180, run=run_bad)
    T.site_stage_step(now=NOW + 120 + T.SITE_RETRY_S + 1, run=run_ok)
    check(calls == ["ok", "bad", "ok"],
          "site-saves-ship-when-the-registry-changes: a failed copy is retried after %d s, not every tick (%s)"
          % (T.SITE_RETRY_S, calls))
    # RIMMANDRAKE_CHECK_STEVEDESKTOP_CHERRY_PICKER_SETTINGS_ARCHSMALL_HAD_NONE: the same copy ships ArchBig's Cherry
    # Picker removal list to the Steve games; a new list on ArchBig ships once more, the registry unchanged
    calls.clear()
    os.utime(str(stage), (1, 1))
    T.site_stage_step(now=NOW + 7200, run=run_ok)             # the last good copy shipped "cuts-v1": nothing
    check(os.path.getmtime(str(stage)) > 1 and calls == [],
          "site-saves-ship-when-the-registry-changes: a tick with nothing to copy still stamps the stage file's mtime, "
          "the reading of the item's --live promise (%s)" % os.path.getmtime(str(stage)))
    T.def_settings_digest = lambda: "cuts-v2"
    T.site_stage_step(now=NOW + 7260, run=run_ok)
    T.site_stage_step(now=NOW + 7320, run=run_ok)
    check(calls == ["ok"], "site-saves-ship-when-the-registry-changes: a new Cherry Picker removal list on "
                                 "ArchBig ships once more, then not every tick (%s)" % calls)


def t_the_feed_runs_after_reconcile_before_admission():
    # live 2026-11-23 07:28Z: the feed ran before reconcile, read a finished visit job as still running ("busy"), and
    # the fill loop then queued filler while 30 Pyrelands checks waited
    order = []
    saved = {k: getattr(T, k) for k in ("ssh_reachable", "steve_running", "reconcile", "drain_outbox", "remote",
                                        "admit", "archmagi_tick", "visit_feed_step", "site_stage_step")}
    try:
        T.ssh_reachable = lambda: {"busy": False}
        T.steve_running = lambda: [{"job": {"id": "J-x"}}]
        T.reconcile = lambda rec: order.append("reconcile")
        T.drain_outbox = lambda ob: order.append("outbox")
        T.remote = lambda args: (0, {"outbox": []})
        T.admit = lambda st: order.append("admit")
        T.archmagi_tick = lambda **kw: order.append("archmagi")
        T.visit_feed_step = lambda now=None: order.append("feed")
        T.site_stage_step = lambda now=None: order.append("sites")
        T.cmd_tick(None)
    finally:
        for k, v in saved.items():
            setattr(T, k, v)
    ok = all(k in order for k in ("reconcile", "outbox", "feed", "admit")) and (
        max(i for i, step in enumerate(order) if step in ("reconcile", "outbox"))
        < order.index("feed") < order.index("admit")
    )
    check(ok, "the-feed-runs-after-reconcile-before-admission: %s" % order)
    order.clear()
    try:
        T.ssh_reachable = lambda: None              # SteveDesktop unreachable: the feed still queues for later
        T.archmagi_tick = lambda **kw: order.append("archmagi")
        T.visit_feed_step = lambda now=None: order.append("feed")
        T.site_stage_step = lambda now=None: order.append("sites")
        T.cmd_tick(None)
    finally:
        for k, v in saved.items():
            setattr(T, k, v)
    check(order[:1] == ["feed"] and "sites" not in order,
          "the-feed-runs-after-reconcile-before-admission: with ssh down it still runs, sites do not (%s)" % order)


def t_site_saves_refresh_host_facts_after_copy():
    # STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_FCVNSD (2026-12-10): site_stage_step copied Pyrelands' new v030 save
    # (exit 0 at 16:30:57Z) while rm-host-facts.service had probed 33 s earlier, so host_facts.json stayed stale and
    # held the filler and visit feed IDLE_EMPTY for 20+ min until the next half-hourly timer beat.
    import host_facts as HF
    saved_def = T.def_settings_digest
    saved_live = T.LIVE_QHOME
    T.def_settings_digest = lambda: "cuts-v1"
    try:
        F.reset()
        F.dispatch(F.one())
        F.facts(saves=[])       # stale pre-copy host facts: Pyrelands' registered save is absent
        check(HF.unmet("Pyrelands", kept=HF.read(T.q("host_facts.json"), NOW)) is not None,
              "site-saves-refresh-host-facts-after-copy: before copy, host facts hold Pyrelands")
        check((step() or {}).get("state") == "refused",
              "site-saves-refresh-host-facts-after-copy: before copy, visit feed refuses Pyrelands")

        run_calls, ref_calls = [], []

        def run_ok():
            run_calls.append("ok")
            return 0, "copy site pyrelands ok"

        def run_bad():
            run_calls.append("bad")
            return 1, "UNMEASURED site pyrelands"

        def ref_ok():
            ref_calls.append("ok")
            F.facts(at=NOW)     # fresh facts now include the registered saves
            return F.FACTS

        def ref_bad():
            ref_calls.append("bad")
            raise OSError("ssh blip")

        stage = F.TMP / "testq" / T.SITE_STAGE
        if stage.exists():
            stage.unlink()

        a = T.site_stage_step(now=NOW, run=run_ok, refresh=ref_ok)
        check(a.get("state") == "ran" and a.get("facts_refreshed") is True and run_calls == ["ok"]
              and ref_calls == ["ok"],
              "site-saves-refresh-host-facts-after-copy: a good copy refreshes host_facts in the same step "
              "(a=%s run=%s ref=%s)" % (a, run_calls, ref_calls))
        check(HF.unmet("Pyrelands", kept=HF.read(T.q("host_facts.json"), NOW)) is None,
              "site-saves-refresh-host-facts-after-copy: host facts see the copied save right after the step")
        check((step() or {}).get("state") == "queued",
              "site-saves-refresh-host-facts-after-copy: visit feed queues Pyrelands right after the step")

        # Stays-green case: unchanged tick does not copy or refresh again
        b = T.site_stage_step(now=NOW + 60, run=run_ok, refresh=ref_ok)
        check(b.get("state") == "unchanged" and run_calls == ["ok"] and ref_calls == ["ok"],
              "site-saves-refresh-host-facts-after-copy: an unchanged tick refreshes nothing (%s %s)"
              % (b, ref_calls))

        # Failed copy does not refresh host facts
        d = T.read_json(str(stage))
        d["registry"] = "0" * 64
        T.S.dump(d, str(stage))
        run_calls.clear()
        ref_calls.clear()
        c = T.site_stage_step(now=NOW + 120, run=run_bad, refresh=ref_ok)
        check(c.get("rc") == 1 and run_calls == ["bad"] and ref_calls == [],
              "site-saves-refresh-host-facts-after-copy: a failed copy does not refresh host facts (%s %s)"
              % (c, ref_calls))

        # Failed refresh after a good copy never breaks the tick; next tick retries only refresh, not the copy
        run_calls.clear()
        ref_calls.clear()
        e = T.site_stage_step(now=NOW + 120 + T.SITE_RETRY_S + 1, run=run_ok, refresh=ref_bad)
        check(e.get("state") == "ran" and e.get("rc") == 0 and e.get("facts_refreshed") is False
              and run_calls == ["ok"] and ref_calls == ["bad"],
              "site-saves-refresh-host-facts-after-copy: a failed facts refresh keeps rc 0 and marks "
              "facts_refreshed False (%s %s %s)" % (e, run_calls, ref_calls))
        f = T.site_stage_step(now=NOW + 120 + T.SITE_RETRY_S + 61, run=run_ok, refresh=ref_ok)
        check(f.get("state") == "facts_refreshed" and f.get("facts_refreshed") is True
              and run_calls == ["ok"] and ref_calls == ["bad", "ok"],
              "site-saves-refresh-host-facts-after-copy: next tick retries only the facts refresh, not the copy "
              "(%s %s %s)" % (f, run_calls, ref_calls))
        g = T.site_stage_step(now=NOW + 120 + T.SITE_RETRY_S + 121, run=run_ok, refresh=ref_ok)
        check(g.get("state") == "unchanged" and run_calls == ["ok"] and ref_calls == ["bad", "ok"],
              "site-saves-refresh-host-facts-after-copy: after retry succeeds, later ticks do nothing (%s %s)"
              % (g, ref_calls))

        # External timer already refreshed host_facts.json since the copy -> retry is skipped and marked refreshed
        d = T.read_json(str(stage))
        d["facts_refreshed"] = False
        d["epoch"] = NOW + 5000
        T.S.dump(d, str(stage))
        F.facts(at=NOW + 5010)
        run_calls.clear()
        ref_calls.clear()
        h = T.site_stage_step(now=NOW + 5060, run=run_ok, refresh=ref_ok)
        check(h.get("state") == "unchanged" and run_calls == [] and ref_calls == []
              and (T.read_json(str(stage)) or {}).get("facts_refreshed") is True,
              "site-saves-refresh-host-facts-after-copy: an external timer refresh since the copy clears the retry "
              "(%s %s %s)" % (h, ref_calls, T.read_json(str(stage))))

        # The default refresh must persist the probe's saves for the next feed step.
        F.reset()
        F.dispatch(F.one())
        F.facts(saves=[])
        probe = {"games": {"Steve1": {"mods": F.FACTS["mods"], "saves": F.FACTS["saves"]}},
                 "python": F.FACTS["python"], "unread": []}
        with patch.object(HF, "_ssh", return_value=json.dumps(probe)), \
                patch.object(HF, "_companions", return_value=[]), \
                patch.object(HF, "_logins", return_value={}), \
                patch.object(HF, "time") as clock:
            clock.time.return_value = NOW
            T.LIVE_QHOME = T.QHOME
            live = T.site_stage_step(now=NOW, run=run_ok)
        T.LIVE_QHOME = saved_live
        kept = HF.read(T.q("host_facts.json"), NOW)
        check(live.get("facts_refreshed") is True and HF.unmet("Pyrelands", kept=kept) is None,
              "site-saves-refresh-host-facts-after-copy: the default refresh writes the copied save (%s)" % kept)
        check((step() or {}).get("state") == "queued",
              "site-saves-refresh-host-facts-after-copy: the feed queues Pyrelands after the default refresh")
    finally:
        T.def_settings_digest = saved_def
        T.LIVE_QHOME = saved_live


def main():
    for t in (t_a_waiting_check_is_queued_ahead_of_filler, t_a_check_the_host_cannot_run_is_not_sent, t_a_visit_opening_with_an_offset_reads, t_the_owners_hold_and_gate_still_stop_a_check,
              t_nothing_waits_nothing_is_sent, t_a_lane_refusal_does_not_spend_a_check, t_visit_feed_spends_a_check_only_on_its_own_fault, t_could_not_look_sends_nothing, t_mods_take_turns,
              t_filler_prefers_advancing_mods, t_site_saves_ship_when_the_registry_changes,
              t_site_saves_refresh_host_facts_after_copy,
              t_the_feed_runs_after_reconcile_before_admission):
        try:
            t()
        except (Exception, SystemExit) as e:  # noqa: BLE001  a test that raises is a red, named
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("modules: %s %s" % (T.__file__, C.__file__))
    print("selftest_steve_visit_feed: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
