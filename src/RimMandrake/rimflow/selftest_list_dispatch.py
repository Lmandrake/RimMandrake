#!/usr/bin/env python3
"""selftest_list_dispatch.py - the Workshop Pipeline's Waiting, Ready and Work stages (list_dispatch.py).

Item RIMMANDRAKE_BUILD_LIST_LANE_ON_RED_DISPATCH_GOALS_FIRST; page design/specs/2026-11-23-list-dispatch/boundary.md
(each t_ function is one promise of it, by name). Offline: fake facts, fake launch, close and need functions, a
throwaway state dir. Written before the code; seen failing on the base (list_dispatch.py absent).
"""
import json
import os
# The door refuses a read of the live load (rimflow/test_process.DOOR_MARK; selftest_live_read_guard.py): this test
# brings a quiet machine, so no verdict here moves with the load.
os.getloadavg = lambda: (0.5, 0.5, 0.5)
import sys
import tempfile
from unittest.mock import patch
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
from selftest_own_dirs import own_dir_for_run  # noqa: E402
own_dir_for_run("list_dispatch")
os.environ["RM_LIST_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="ld_selftest_")
os.environ["RM_POOL_ROOT"] = tempfile.mkdtemp(prefix="ld_pool_")  # gather measures only this fixture pool
os.environ["RM_WORK_BUNDLE_DIR"] = tempfile.mkdtemp(prefix="ld_bundles_")     # gather reads the work-bundle store
os.environ["RM_DISPATCHER_STATE"] = tempfile.mkdtemp(prefix="ld_state_")   # the tick's dead-run chore reads every run record
# of the state folder: on the live one, 58,000 opens a run on Archmagi (census 2026-11-28, wsl_move.md)

FAILS = []
CFG = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
       "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH"}
NOW = 1_800_000_000.0


def chk(cond_fn, what):
    try:
        cond = cond_fn()
    except Exception as e:  # noqa: BLE001
        cond, what = False, "%s (raised %s: %s)" % (what, type(e).__name__, str(e)[:300])
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def LD():
    import list_dispatch
    return list_dispatch


def it(state="open", blocked=False, effect="cmd:false", verdict="fails", depth=0, waits_on=(), **kw):
    d = {"state": state, "blocked": blocked, "effect": effect, "verdict": verdict, "depth": depth,
         "waits_on": list(waits_on), "out": "the text is not in the file", "title": "a title"}
    d.update(kw)
    return d


def run(items, runs=None, st=None, cfg=None, account=(True, ""), **top):
    facts = {"items": items, "runs": runs or {}, "other_live": 0}
    facts.update(top)
    st = st if st is not None else {"items": {}}
    rows, launches = LD().decide(dict(cfg or CFG), st, facts, NOW, account=account)
    return {r["item"]: r for r in rows}, launches, st


def dec(items, iid="A", **kw):
    rows, launches, _ = run(items, **kw)
    return rows[iid]["decision"], launches


def att(*specs):
    return {"items": {"A": {"attempts": [dict(s) for s in specs]}}}


# ---- promises -------------------------------------------------------------------------------------------------------

def t_decide_is_pure_and_says_why_on_every_row():
    items = {"A": it(), "B": it(verdict="holds"), "C": it(effect=None, verdict=None), "D": it(waits_on=["X"]),
             "E": it(blocked=True), "F": it(depth=5), "G": it(verdict="unmeasured")}
    snap = json.dumps(items, sort_keys=True)
    rows, launches, _ = run(items)
    chk(lambda: json.dumps(items, sort_keys=True) == snap, "decide does not change its facts")
    chk(lambda: all(str(r.get("why") or "").strip() for r in rows.values()), "every row says why in words")
    chk(lambda: set(rows) == set(items), "one row per item")
    r2, l2, _ = run(None)
    chk(lambda: len(r2) == 1 and list(r2.values())[0]["decision"] == "blind" and l2 == [],
        "an unreadable ledger is one blind row and no launch")


def t_the_check_runs_before_every_attempt():
    chk(lambda: dec({"A": it(verdict="holds")}, st=att({"unit": "u1", "failed": None, "next": None},
                                                       {"unit": "u2", "failed": None, "next": None}),
                    runs={"A": {"live": [], "ended": ["u1", "u2"]}}) == ("close", []),
        "a check that holds after two runs: close, not stopped")
    chk(lambda: dec({"A": it(verdict="unmeasured")}) == ("blind", []), "unmeasured: blind")
    # OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ, 2026-11-26 21:54Z: a live run shaped its item's check onto
    # the selftest it was still writing; the dispatch clone had no such file (exit 2) and the alarm rang on work that
    # was running. A live run or bundle on the item outranks an unmeasured check: nothing is held, nothing launches.
    chk(lambda: dec({"A": it(verdict="unmeasured")}, runs={"A": {"live": ["u1"]}})[0] == "live",
        "unmeasured with a live run: live, not blind")
    chk(lambda: dec({"A": it(verdict="unmeasured")}, runs={"A": {"live": [], "bundle": "WB-x"}})[0] == "in_bundle",
        "unmeasured in a live bundle: in_bundle, not blind")
    chk(lambda: dec({"A": it(effect=None, verdict=None)}) == ("no_effect", []), "no check: no_effect")
    calls = []
    fx = {"facts": lambda st: {"items": {"A": it(verdict="holds")}, "runs": {}, "other_live": 0},
          "account": lambda: (True, ""), "close": lambda *a: calls.append(a) or (0, "closed"),
          "launch": lambda *a: (_ for _ in ()).throw(AssertionError("launched on a passing item")),
          "need": lambda *a: None, "effect": lambda *a: (0, "")}
    rd = LD().tick(dict(CFG), apply=True, fx=fx, now=NOW)
    chk(lambda: len(calls) == 1 and calls[0][0] == "A" and rd["items"]["A"]["decision"] == "closed_by_check",
        "the tick closes a passing item and launches nothing")
    chk(lambda: LD().UNIT == "rm-list-dispatch.service", "the close is the lane unit's act")


def t_a_check_that_holds_is_not_closed_while_a_run_holds_the_item():
    """Item RIMMANDRAKE_HOLD_EFFECT_CLOSE_WHILE_RUN_LIVE_TWO_MISFIRES (2026-12-01): a tick closed an item whose check held
    while its run still worked it, twice; the second time the close filed a remainder from the run's 12:40Z progress note,
    and a run was spent to find that 13:04Z ef638f6e73 had done it. A live run, a live bundle or a lease (live, or a
    launched run's lapsed lease with no end note: run_hold) holds the close; the close comes after that run ends."""
    hold = "the launched run rm-detached-bench-x-1 took it at 2026-12-01T12:34:25Z; its lease lapsed"
    for runs, extra, want, what in (
            ({"A": {"live": ["rm-detached-bench-x-1"], "ended": []}}, {}, "live", "a live run"),
            ({"A": {"live": [], "ended": [], "bundle": "WB-x-20261201-123155"}}, {}, "in_bundle", "a live bundle"),
            ({}, {"run_hold": hold}, "live", "a launched run's lease (run_hold)")):
        rows, launches, _ = run({"A": it(verdict="holds", **extra)}, runs=runs)
        r = rows["A"]
        chk(lambda r=r, want=want: r["decision"] == want and "after" in r["why"] and launches == [],
            "%s on an item whose check holds: %s, no close (%s: %s)" % (what, want, r["decision"], r["why"][:160]))
    rows, _ = LD().decide(dict(CFG), {"items": {}}, {"items": {"A": it(verdict="holds")}, "runs": None, "other_live": 0,
                                                     "recent": "the run-record folder could not be listed"}, NOW)
    chk(lambda: rows[0]["decision"] == "blind", "whether a run is live cannot be read: blind, no close (%s)"
        % rows[0]["decision"])
    chk(lambda: dec({"A": it(verdict="holds")}, runs={"A": {"live": [], "ended": ["rm-detached-bench-x-1"]}})
        == ("close", []), "after the run ends: close")


def t_one_work_run_then_one_more_only_on_a_named_next_act():
    one = {"unit": "u1", "failed": None, "next": None}
    nxt = {"unit": "u1", "failed": None, "next": "apply the 103 commands"}
    chk(lambda: dec({"A": it()}) == ("launch", ["A"]), "a failing check, no run yet: launch")
    chk(lambda: dec({"A": it()}, st=att(nxt), runs={"A": {"live": [], "ended": ["u1"]}}) == ("launch", ["A"]),
        "a run ended with a next act: one more run")
    chk(lambda: dec({"A": it()}, st=att(one), runs={"A": {"live": [], "ended": ["u1"]}}) == ("stopped", []),
        "a run ended with no next act: stopped")
    two = att(dict(nxt), {"unit": "u2", "failed": None, "next": "more"})
    chk(lambda: dec({"A": it()}, st=two, runs={"A": {"live": [], "ended": ["u1", "u2"]}}) == ("stopped", []),
        "two runs is the most, even with a next act")
    chk(lambda: dec({"A": it()}, st=att(nxt), runs={"A": {"live": [], "ended": []}})[1] == [],
        "a run that is neither live nor seen ended: no second launch")


def t_a_launch_that_never_started_is_not_spent():
    never = {"unit": None, "failed": "never started: pool full", "at": NOW - 60}
    chk(lambda: dec({"A": it()}, st=att(never)) == ("launch", ["A"]), "one never-started launch: launch again")
    chk(lambda: dec({"A": it()}, st=att(never, dict(never))) == ("system_wait", []),
        "max_never_started never-started launches in a row: it waits, it is not stopped")
    rows, _, st2 = run({"A": it()}, st=att(never, dict(never)))
    chk(lambda: rows["A"].get("need") and "pool full" in rows["A"]["need"]["why_not_recovered"], "and says so to the Conductor")
    old = dict(never, at=NOW - 3700)
    chk(lambda: dec({"A": it()}, st=att(old, dict(old))) == ("launch", ["A"]), "past SYSTEM_WAIT_S: launch again")
    form = dict(never, failed="never started: REFUSED (form): no model named\nREPAIR: pass --model")
    chk(lambda: dec({"A": it()}, st=att(form, dict(form))) == ("stopped", []),
        "a refusal of form is never sent again unchanged: stopped, its repair named")


def t_a_list_run_that_died_spends_no_run():
    dead = {"A": {"live": [], "ended": ["u1", "u2"], "system": {"u2": "KILLED (killed: signal)"}}}
    nxt = {"unit": "u1", "failed": None, "next": "go on"}
    two = att(nxt, {"unit": "u2", "failed": None})
    rows, l, st2 = run({"A": it()}, st=two, runs=dead)
    chk(lambda: (rows["A"]["decision"], l) == ("system_wait", []) and "KILLED" in rows["A"]["why"],
        "a killed second run waits: it is not one of the two, and it does not stop the item")
    chk(lambda: st2["items"]["A"]["attempts"][1].get("void") and LD().spent(st2["items"]["A"]["attempts"]) == [nxt],
        "the killed run is marked void and is not spent")
    st2["items"]["A"]["attempts"][1]["void_at"] = NOW - 3700
    chk(lambda: dec({"A": it()}, st=st2, runs=dead) == ("launch", ["A"]), "past the wait: one more run")
    shp = att({"unit": "u2", "failed": None, "kind": "shape"})
    chk(lambda: dec({"A": it(effect=None, verdict=None, shape_due=True)}, st=shp, runs=dead) == ("system_wait", []),
        "a killed Shape run does not stop the item")
    chk(lambda: dec({"A": it()}, st=att({"unit": "u1", "failed": None, "next": None}),
                    runs={"A": {"live": [], "ended": ["u1"], "system": {}}}) == ("stopped", []),
        "a run that ended on its own merits with no next act still stops it")
    fx = {"facts": lambda st: {"items": {"A": it()}, "runs": {}, "other_live": 0}, "account": lambda: (True, ""),
          "launch": lambda *a: (2, "REFUSED by control", None), "need": lambda *a: None,
          "close": lambda *a: (0, ""), "effect": lambda *a: (0, "")}
    rd = LD().tick(dict(CFG), apply=True, fx=fx, now=NOW)
    st = json.load(open(os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")))
    a = st["items"]["A"]["attempts"][-1]
    chk(lambda: rd["items"]["A"]["decision"] == "launch_failed" and a.get("failed") and not a.get("unit"),
        "a refused launch is recorded with failed set and no unit")
    os.remove(os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json"))


POOL_NO = ("on SteveDesktop, rc 1: IN SYNC 769b53485 LAUNCH FAILED WB-x-1: clone failed: scratch_clone failed (exit 1): "
           "scratch_clone: FAILED: POOL REFUSED: disk floor: 10.44 GB free on the filesystem for "
           "/home/mandrake/rm/runs/clones, less the largest clone (5.74 GB), is under the 12 GB floor (RM_POOL_FLOOR_GB)")


def t_a_launch_refused_for_disk_room_is_a_wait():
    """2026-12-02 on SteveDesktop: launches that the host's clone pool refused for its disk floor were written as
    never-started attempts; two in a row sent the item to system_wait with a NEEDS CONDUCTOR line. No room is a wait."""
    p = os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")
    fx = {"facts": lambda st: {"items": {"A": it()}, "runs": {}, "other_live": 0}, "account": lambda: (True, ""),
          "launch": lambda *a, **k: (1, "COULD NOT LAUNCH: " + POOL_NO, None),
          "need": lambda *a: None, "close": lambda *a: (0, ""), "effect": lambda *a: (0, "")}
    for n in (1, 2, 3):
        rd = LD().tick(dict(CFG), apply=True, fx=fx, now=NOW + n)
    st = json.load(open(p)) if os.path.exists(p) else {}
    row = rd["items"]["A"]
    chk(lambda: row["decision"] == "pool_full" and "POOL REFUSED" in row["why"],
        "a launch the clone pool refused for room reads pool_full with the refusal (%s: %s)"
        % (row["decision"], str(row.get("why"))[:120]))
    chk(lambda: not ((st.get("items") or {}).get("A") or {}).get("attempts"),
        "three such launches write no attempt (never NEVER STARTED, never toward max_never_started)")
    chk(lambda: not row.get("need"), "and raise no need (no NEEDS CONDUCTOR line)")
    if os.path.exists(p):
        os.remove(p)
    # a work bundle placed on a host whose launch the pool refused: the same wait, for every member
    import work_bundle as WB
    st = {"items": {}}
    row = {"item": "A", "decision": "launch", "model": "opus", "cap": 12,
           "bundle": {"system": "S", "members": ["A", "B"], "host": "SteveDesktop"}}
    other = {"item": "B", "decision": "bundled"}
    items = {"A": it(), "B": it()}
    with patch.object(WB, "launch_remote", lambda *a, **k: (1, {"id": "WB-x-1", "launch_out": POOL_NO,
                                                                "members": ["A", "B"]})):
        LD().launch_bundle_row(dict(CFG), st, row, items, NOW, None, rows=[row, other])
    chk(lambda: row["decision"] == "pool_full" and "POOL REFUSED" in row["why"],
        "a bundle launch the pool refused reads pool_full (%s: %s)" % (row["decision"], str(row.get("why"))[:100]))
    chk(lambda: other["decision"] == "pool_full" and "POOL REFUSED" in other.get("why", "")
        and not other.get("need"), "a bundle member waits for pool room too (%s)" % other)
    chk(lambda: not any((st["items"].get(m) or {}).get("attempts") for m in "AB"),
        "and writes no attempt on any member")
    # planted: any other launch failure still counts as never started
    fx["launch"] = lambda *a, **k: (1, "COULD NOT LAUNCH: the host's seat clone could not sync", None)
    rd = LD().tick(dict(CFG), apply=True, fx=fx, now=NOW)
    st = json.load(open(p)) if os.path.exists(p) else {}
    chk(lambda: rd["items"]["A"]["decision"] == "launch_failed" and st["items"]["A"]["attempts"][-1].get("failed"),
        "another launch failure is still a never-started attempt")
    if os.path.exists(p):
        os.remove(p)


class _Ran:
    def __init__(self, rc, out):
        self.returncode, self.stdout, self.stderr = rc, out, ""


def t_a_host_reads_its_clone_room_fresh_at_the_tick():
    timer = {"verdict": "ROOM", "more_clones": 10, "new_clone_gb": 1.64, "why": "34.1 GB free at 9:31 PM"}

    def fake(reply, rc=0):
        return lambda argv, **k: _Ran(rc, json.dumps(reply) if not isinstance(reply, str) else reply)
    floor = "disk floor: 10.04 GB free on the filesystem for /home/mandrake/rm/runs/clones, less the largest clone"
    pr = LD().pool_room("SteveDesktop", runner=fake({"refusal": floor, "margin_bytes": -7.7e9, "timer": timer}))
    chk(lambda: pr.ok and pr.value["more"] == 0 and "disk floor" in pr.value["why"],
        "a fresh refusal is no room, in the host's words, though the hourly timer read ROOM 10 (%s)" % (pr,))
    pr = LD().pool_room("SteveDesktop", runner=fake({"refusal": None, "margin_bytes": 5e9, "timer": timer}))
    chk(lambda: pr.ok and pr.value["more"] == 4, "a fresh admission counts 1 + margin / new clone size: 4 (%s)" % (pr,))
    pr = LD().pool_room("SteveDesktop", runner=fake({"refusal": None, "margin_bytes": 5e9, "timer_error": "absent"}))
    chk(lambda: pr.ok and pr.value["more"] == 1, "a fresh admission with no clone size reads 1 (%s)" % (pr,))
    pr = LD().pool_room("SteveDesktop", runner=fake({"fresh_error": "PoolUnreadable: x", "timer": timer}))
    chk(lambda: pr.ok and pr.value["more"] == 10, "no fresh reading: the timer's count, as before (%s)" % (pr,))
    pr = LD().pool_room("SteveDesktop", runner=fake("", rc=255))
    chk(lambda: not pr.ok, "an ssh that fails is could not look (%s)" % (pr,))
    hcfg = dict(CFG, hosts={"SteveDesktop": {"max_live": 6}})
    r, l, _ = run({"A": it()}, cfg=hcfg, hosts={"SteveDesktop": {"live": 0, "left": 50.0, "gate": True,
                                                                  "pool_more": 0, "pool_why": floor}})
    chk(lambda: r["A"].get("host") != "SteveDesktop" and "disk floor" in r["A"]["why"],
        "no fresh room: the run is not placed there, and the row says the host's words (%s)" % r["A"]["why"][:200])


def t_a_launch_refused_by_a_live_run_reads_live_and_spends_nothing():
    """The launch reads the run records again under the item's clone lock (detached_helper.item_held). When a run that
    landed after the tick read the records holds the item (2026-11-30: the Conductor's run on Archmagi, the lane's second
    run on SteveDesktop 63 s later), the refusal reads `live`: no never-started attempt is written, so the item is not
    sent toward stopped (max_never_started) or system_wait for another run's life."""
    import detached_helper as DH
    fx = {"facts": lambda st: {"items": {"A": it()}, "runs": {}, "other_live": 0}, "account": lambda: (True, ""),
          "launch": lambda *a, **k: (2, DH.one_run_refusal("A", [("rm-detached-bench-a-1", "this machine")]), None),
          "need": lambda *a: None, "close": lambda *a: (0, ""), "effect": lambda *a: (0, "")}
    p = os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")
    rd = LD().tick(dict(CFG), apply=True, fx=fx, now=NOW)
    st = json.load(open(p)) if os.path.exists(p) else {}
    row = rd["items"]["A"]
    chk(lambda: row["decision"] == "live" and "rm-detached-bench-a-1" in row["why"], "a launch a live run refused reads "
        "live and names that run (%s: %s)" % (row["decision"], str(row.get("why"))[:120]))
    chk(lambda: not ((st.get("items") or {}).get("A") or {}).get("attempts"),
        "a launch a live run refused writes no attempt")
    if os.path.exists(p):
        os.remove(p)


def t_a_stop_names_the_outcome_the_reason_and_the_smallest_act():
    st = att({"unit": "u1", "failed": None, "next": None})
    rows, _, st2 = run({"A": it()}, runs={"A": {"live": [], "ended": ["u1"]}}, st=st)
    need = rows["A"].get("need") or {}
    chk(lambda: all(str(need.get(k) or "").strip() for k in ("outcome", "why_not_recovered", "smallest_act")),
        "a stopped row carries outcome, why_not_recovered and smallest_act")
    told = []
    fx = {"facts": lambda s: {"items": {"A": it()}, "runs": {"A": {"live": [], "ended": ["u1"]}}, "other_live": 0},
          "account": lambda: (True, ""), "launch": lambda *a: (0, "", "u9"), "need": lambda t, n: told.append(t),
          "close": lambda *a: (0, ""), "effect": lambda *a: (0, "")}
    p = os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")
    json.dump(st, open(p, "w"))
    LD().tick(dict(CFG), apply=True, fx=fx, now=NOW)
    LD().tick(dict(CFG), apply=True, fx=fx, now=NOW + 900)
    chk(lambda: len(told) == 1, "the stop is said once on the Needs Conductor line, not every tick (%d)" % len(told))
    os.remove(p)


def t_a_run_carries_a_mod_only_when_mod_work_reads_the_ticket_as_that_mods():
    """A ticket that names a mod only in its title (a pipeline-tool repair with the mod as its example) launches a run
    tied to no mod: the status page read such a run as work on the mod (RIMMANDRAKE_FIX_PASSED_MOD_BADGE_HELPER_WAS_TOOL_REPAIR)."""
    seen = []
    tool = it(mod="FlowWorks", mod_work={"mod": None, "why": "no home and no path inside one mod", "unreadable": None})
    fx = {"facts": lambda s: {"items": {"A": tool}, "runs": {}, "other_live": 0},
          "account": lambda: (True, ""), "launch": lambda *a, **k: seen.append(a) or (0, "", "u9"),
          "need": lambda *a: None, "close": lambda *a: (0, ""), "effect": lambda *a: (0, "")}
    LD().tick(dict(CFG), apply=True, fx=fx, now=NOW)
    chk(lambda: len(seen) == 1 and seen[0][5] is None,
        "a ticket that names a mod only by a word launches a run tied to no mod (got %r)" % (seen[0][5] if seen else "no launch"))
    p = os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")
    if os.path.exists(p):
        os.remove(p)


def t_a_close_fix_run_is_told_every_route_to_close():
    """The cases live in selftest_close_fix_sees_whole_refusal.py (two real alarm items of 2026-12-04); run here by name."""
    import subprocess
    r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_close_fix_sees_whole_refusal.py")],
                       # budget: danger=a hung child stops the selftest; longest=1s (one measured run, 2026-12-04)
                       capture_output=True, text=True, timeout=600)
    chk(lambda: r.returncode == 0, "the close-fix brief names every route to close (%s)" % (r.stdout.strip().splitlines()
                                                                                          or ["no output"])[-1])


def t_waits_are_not_launched():
    r, l, _ = run({"A": it(waits_on=["B_OPEN"])})
    chk(lambda: r["A"]["decision"] == "waits_on" and "B_OPEN" in r["A"]["why"] and l == [], "waits on an open item")
    chk(lambda: dec({"A": it(wait_until=NOW + 3600)}) == ("waiting", []), "a dated wait in the future: waiting")
    chk(lambda: dec({"A": it(wait_until=NOW - 3600)}) == ("reshape", []), "a dated wait passed: reshape, no launch")
    chk(lambda: dec({"A": it(blocked=True)}) == ("blocked", []), "blocked: nothing")


def t_a_passed_wait_gets_one_second_look():
    past = dict(wait_until=NOW - 3600, wait_reason="three more launches", second_look=True)
    rows, l, _ = run({"A": it(**past)})
    chk(lambda: rows["A"]["decision"] == "launch" and l == ["A"] and rows["A"]["model"] == "opus"
        and rows["A"].get("look") == "three more launches", "a wait passed on a lane item: one second look (%s)" % rows["A"])
    ended = {"A": {"live": [], "ended": ["u1"]}}
    own = att({"unit": "u1", "at": NOW - 90000, "failed": None, "next": None, "kind": "shape"})
    rows, l, _ = run({"A": it(**past)}, st=own, runs=ended)
    chk(lambda: rows["A"]["decision"] == "launch" and rows["A"]["run_n"] == 2,
        "the wait that its own run left counts as that run's next act (%s)" % rows["A"]["why"])
    two = att({"unit": "u0", "at": NOW - 95000, "failed": None, "next": "x"},
              {"unit": "u1", "at": NOW - 90000, "failed": None, "next": None})
    rows, l, _ = run({"A": it(**past)}, st=two, runs={"A": {"live": [], "ended": ["u0", "u1"]}})
    chk(lambda: rows["A"]["decision"] == "stopped" and rows["A"].get("need") and not l,
        "the two-run rule holds on a second look, and says so (%s)" % rows["A"]["why"])
    after = att({"unit": "u1", "at": NOW - 60, "failed": None, "next": None})
    rows, l, _ = run({"A": it(**past)}, st=after, runs=ended)
    chk(lambda: rows["A"]["decision"] == "stopped" and not l,
        "a run since the date is the look: its end decides (%s)" % rows["A"]["decision"])
    chk(lambda: dec({"A": it(wait_until=NOW - 3600)}) == ("reshape", []), "an old item with no name: a date launches nothing")
    chk(lambda: dec({"A": it(**past)}, account=(False, "drain")) == ("account_hold", []), "every gate still stops it")
    chk(lambda: dec({"A": it(**dict(past, route={"who": "owner", "ask": "a", "resumes": "b"}))})[0] == "routed",
        "a routed item gets no look")
    b = LD().brief_text("A", it(**past), {"run_n": 2, "look": "three more launches"})
    chk(lambda: "second look" in b and "three more launches" in b, "the brief says what the wait was for")
    chk(lambda: "second look" not in LD().brief_text("A", it(), {"run_n": 1}), "a plain Work brief has no second look")
    import shlex
    q = "cmd:python3 -c 'import sys; sys.exit(1)'"                    # a check that holds single quotes (polish line)
    line = next((x.strip() for x in LD().brief_text("A", it(effect=q), {"run_n": 1}).splitlines()
                 if "list_effect.py check" in x), "")
    chk(lambda: shlex.split(line)[-1] == q, "the brief's check command runs as written for a check with quotes (%s)" % line)



def t_a_passed_wait_that_names_the_conductor_gets_one_take_run():
    # boundary design/specs/2026-11-29-conductor-waits-taken-by-run/boundary.md
    cw = dict(wait_until=NOW - 3600, wait_reason="the Conductor reads the page and decides", conductor_wait=True)
    rows, l, _ = run({"A": it(**cw)})
    chk(lambda: rows["A"]["decision"] == "launch" and l == ["A"] and rows["A"].get("kind") == "take"
        and rows["A"]["model"] == "opus" and "the Conductor reads" in rows["A"].get("take", ""),
        "an old item whose passed wait names the Conductor: one take run, not reshape (%s)" % rows["A"])
    rows, l, _ = run({"A": it(effect=None, verdict=None, **cw)})
    chk(lambda: rows["A"]["decision"] == "launch" and rows["A"].get("kind") == "take",
        "an item with no check gets the take run too (%s)" % rows["A"])
    rows, l, _ = run({"A": it(route={"who": "conductor", "ask": "rule it", "resumes": "his rule"}, **cw)})
    chk(lambda: rows["A"].get("kind") == "take", "an open Conductor route does not hold the take run (%s)" % rows["A"])
    chk(lambda: dec({"A": it(wait_until=NOW + 3600, wait_reason="the Conductor reads", conductor_wait=True)})
        == ("waiting", []), "a date ahead: waiting")
    chk(lambda: dec({"A": it(waits_on=["B_OPEN"], **cw)})[0] == "waits_on", "an open predecessor still holds it")
    chk(lambda: dec({"A": it(blocked=True, **cw)})[0] == "blocked", "a block still holds it")
    chk(lambda: dec({"A": it(**cw)}, account=(False, "drain")) == ("account_hold", []), "every gate still stops it")
    chk(lambda: dec({"A": it(mod_work={"mod": "FlowWorks", "why": "its files"}, **cw)})[0] == "mod_work",
        "a mod's ticket is never taken by the lane")
    since = att({"unit": "u1", "at": NOW - 60, "failed": None, "next": None, "kind": "take"})
    rows, l, _ = run({"A": it(**cw)}, st=since, runs={"A": {"live": [], "ended": ["u1"]}})
    chk(lambda: not l and rows["A"].get("kind") != "take", "a lane run since the date spends the offer (%s)" % rows["A"])
    # OPS_SEAT_CLONE_DIRT_RESTORE_VTLF, 2026-12-12: an alarm item's clear moves its attempts under `cleared`; the next
    # ring reopens the item with the same passed wait, and the take run of that wait must stay spent (3 take runs on one
    # 2026-12-02 wait: 12-02, 12-10, 12-12)
    moved = {"items": {"A": {"attempts": [], "cleared": [{"at": NOW - 30, "why": "alarm read clear", "auto": True,
                                                            "attempts": [{"unit": "u1", "at": NOW - 60, "failed": None,
                                                                          "kind": "take"}]}]}}}
    moved["items"]["A"]["cleared"].append({
        "at": NOW - 15, "why": "alarm read clear again", "auto": True,
        "attempts": [{"unit": "u0", "at": NOW - 7200, "failed": None}],
    })
    rows, l, _ = run({"A": it(**cw)}, st=moved, runs={"A": {"live": [], "ended": ["u0", "u1"]}})
    chk(lambda: not l and rows["A"].get("kind") != "take",
        "a take run in an older clear still spends the offer when the newest clear has no run since the date (%s)"
        % rows["A"])
    old = att({"unit": "u0", "at": NOW - 95000, "failed": None, "next": None},
              {"unit": "u1", "at": NOW - 90000, "failed": None, "next": None})
    rows, l, _ = run({"A": it(**cw)}, st=old, runs={"A": {"live": [], "ended": ["u0", "u1"]}})
    chk(lambda: l == ["A"] and rows["A"].get("kind") == "take",
        "runs before the date do not spend the take run (%s)" % rows["A"].get("why"))
    chk(lambda: LD().listed(None, None, False, None, None, None, take=True),
        "an item with a passed Conductor wait gets a row with no check, script, Shape or route")


def t_a_window_act_note_keeps_the_wait_for_the_window():
    cw = dict(wait_until=NOW - 3600, wait_reason="the Conductor rules each bar; a looser bar", conductor_wait=True,
              window_act=True)
    chk(lambda: dec({"A": it(**cw)}) == ("reshape", []), "a WINDOW ACT: note since the wait: no take run")


def t_the_take_brief_carries_evidence_for_ask():
    b = LD().take_brief_text("A", it(), {"run_n": 1, "take": "the Conductor reads the page"})
    for need in ("RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME", "WINDOW ACT:", "looser bar",
                 "owner's acts", "hold", "the Conductor reads the page", "cli.py start A"):
        chk(lambda need=need: need in b, "the take brief holds %r" % need)
    b2 = LD().take_brief_text("A", it(effect=None, verdict=None), {"run_n": 1, "take": "x"})
    chk(lambda: "no outcome check" in b2, "the take brief of an item with no check says so")


def t_a_block_whose_predecessor_is_done_is_not_a_block():
    import model as LM
    def ev(**k):
        ev.n += 1
        return dict({"seat": "BENCH", "ts": "2026-11-23T%02d:%02d:00Z" % (ev.n // 60, ev.n % 60), "tsn": ev.n}, **k)
    ev.n = 0

    def world(*acts):
        ids = sorted({a["id"] for a in acts} | {"LD_FIRST_PART_OF_CHAIN_ONE", "LD_SECOND_PART_OF_CHAIN_TWO",
                                                 "LD_OTHER_PART_OF_CHAIN_THREE"})
        evs = [ev(event="file", id=i, title="t", kind="task", **{"for": "BENCH"}) for i in ids] + \
            [ev(**a) for a in acts]
        return LM.replay(evs)
    one, two, three = "LD_FIRST_PART_OF_CHAIN_ONE", "LD_SECOND_PART_OF_CHAIN_TWO", "LD_OTHER_PART_OF_CHAIN_THREE"
    blk = {"event": "block", "id": two, "reason": "runs after one", "on": one}
    fin = {"event": "close", "id": one, "sha": "a" * 40}

    def bf(*acts):
        w = world(*(a for a in acts if a is not fin))
        if fin in acts:
            w.items[one].state = "done"
        import start_check     # the facts of a park moved there from list_dispatch (one start check)
        return start_check.block_facts(w, w.items[two], NOW)
    chk(lambda: bf(blk) == ([one], False), "its predecessor is open: it waits on it")
    chk(lambda: bf(blk, fin) == ([], False), "its predecessor is done: no wait and no block (the block of 2026-11-23)")
    chk(lambda: bf(blk, {"event": "supersede", "id": one, "by": three}) == ([three], False),
        "its predecessor was superseded: it waits on the successor")
    chk(lambda: bf(blk, {"event": "drop", "id": one, "reason": "dead"}) == ([], True),
        "its predecessor was dropped with nothing released: still blocked")
    chk(lambda: bf({"event": "block", "id": two, "reason": "no event named", "kind": "external"}) == ([], True),
        "a block of another kind holds until unblock")
    chk(lambda: bf() == ([], False), "an item with no block")


def t_the_gates_launch_nothing():
    import contextlib
    ld, ids, cfg, patches = _lag_world()
    checked = []

    def record(effects, *args, **kwargs):
        checked.extend(effects)
        return {e: ("fails", "red") for e in effects}, {}

    with contextlib.ExitStack() as stack:
        for p in patches:
            stack.enter_context(p)
        stack.enter_context(patch.object(ld, "host_facts", return_value={}))
        stack.enter_context(patch.object(ld, "_paused", return_value="paused"))
        facts = ld.gather({}, NOW, run_many=record)
        rows, launches = ld.decide(cfg, {}, facts, NOW)
    chk(lambda: not checked and not launches and {r["item"] for r in rows if r["decision"] == "pipeline_paused"}
        == set(ids), "the pipeline pause runs no outcome checks (checked %r)" % checked)

    chk(lambda: dec({"A": it()}, cfg=dict(CFG, enabled=False)) == ("disabled", []), "disabled")
    chk(lambda: dec({"A": it()}, paused="paused by the Conductor") == ("pipeline_paused", []), "the pause")
    chk(lambda: dec({"A": it(off="pipe off family:list_dispatch")}) == ("off", []), "pipe off")
    chk(lambda: dec({"A": it(held="HELD BY OWNER: FeverWood")}) == ("held", []), "a held mod")
    chk(lambda: dec({"A": it(off_unreadable="control store unreadable")}) == ("blind", []), "an unreadable store")
    chk(lambda: dec({"A": it(verdict="holds")}, paused="paused") == ("pipeline_paused", []), "the pause closes nothing")
    chk(lambda: dec({"A": it(verdict="holds", off="pipe off item:A")}) == ("off", []), "pipe off closes nothing")
    chk(lambda: dec({"A": it(effect=None, verdict=None, accept="a/b_accept.py", off="pipe off all")}) == ("off", []),
        "pipe off attaches nothing")
    chk(lambda: dec({"A": it(verdict="holds")}, cfg=dict(CFG, enabled=False)) == ("disabled", []),
        "a disabled lane closes nothing")
    chk(lambda: dec({"A": it()}, account=(False, "drain")) == ("account_hold", []), "an account hold")
    chk(lambda: dec({"A": it()}, pool="pool full: 16 clones") == ("pool_full", []), "the pool refuses a new clone")
    chk(lambda: dec({"A": it(clone_exists=True)}, pool="pool full: 16 clones") == ("launch", ["A"]),
        "the pool does not stop a launch that reuses the item's own clone")
    chk(lambda: LD().account_gate(gate=lambda: (True, "KEEP"), drain=lambda now: "the plan drains steven")
        == (False, "the plan drains steven"), "the switching plan's drain is an account hold, before any launch")
    chk(lambda: LD().account_gate(gate=lambda: (True, "KEEP"), drain=lambda now: None) == (True, "KEEP"),
        "no drain: the Dispatcher's pick decides")
    ml = dict(CFG, machine_load_per_core=2)
    chk(lambda: dec({"A": it()}, cfg=ml, load=40.0, cores=14) == ("machine_load", []),
        "load 40 on 14 cores: a ready item reads machine_load and launches nothing, own slots free")
    chk(lambda: "load 40" in run({"A": it()}, cfg=ml, load=40.0, cores=14)[0]["A"]["why"], "and the row names the load")
    chk(lambda: dec({"A": it()}, cfg=ml, load=10.0, cores=14) == ("launch", ["A"]), "load 10 on 14 cores launches")
    chk(lambda: dec({"A": it()}, cfg=ml, load=28.0, cores=14) == ("machine_load", []), "at the line launches nothing")
    # 2026-12-12 8:45 PM PST: the first lane pass after `pipe on family:list_dispatch` crashed (TypeError: str + None).
    # SteveDesktop was closed by the user (machine_closed.py), so work_router.workshop_host left it out of the hosts
    # and gave (None, None), while the lane's own settings still named a host: the load refusal joined a missing
    # host reason to its text, and no ticket of the pass was decided.
    import work_router as _WR
    mlh = dict(ml, hosts={"SteveDesktop": {"max_live": 6}})
    with patch.object(_WR, "_closed_machines", return_value={"SteveDesktop": "closed by the user"}):
        closed_row = run({"A": it()}, cfg=mlh, load=40.0, cores=14)[0]["A"]
    chk(lambda: closed_row["decision"] == "machine_load" and "load 40" in closed_row["why"]
        and "None" not in closed_row["why"],
        "the only host closed by the user and Archmagi over its load line: the row reads machine_load and names the "
        "load, with no host reason to add (%r)" % (closed_row.get("why"),))
    for what, top in (("load", {"load": None, "cores": 14}), ("core count", {"load": 40.0, "cores": None})):
        r, l, _ = run({"A": it()}, cfg=ml, **top)
        chk(lambda r=r, l=l: l == ["A"] and "could not be read" in r["A"].get("load_could_not_look", "")
            and "could not look" in r["A"]["why"] and not r["A"].get("could_not_look"),
            "an unreadable %s says could not look and launches (never read as 0, never a hold)" % what)
    chk(lambda: dec({"A": it()}, cfg=dict(ml, hosts={"SteveDesktop": {"max_live": 2, "min_left_pct": 5}}), load=40.0,
                    cores=14, hosts={"SteveDesktop": {"live": 0, "left": 50.0}}) == ("launch", ["A"]),
        "over the line a host with room still takes the run: its load lands there")
    chk(lambda: LD().load_cfg(FIXTURE_ROOT / "rimflow/list_dispatch.json").get("machine_load_per_core") == 1, "the lane fixture carries the machine line")
    # the owner's order of 6:25 AM PST 2026-11-29 ('Load limit.'): 1 per core; at load 37 to 50 on 14 cores rm and a copy
    # to D: ran out of memory (item RIMMANDRAKE_LOWER_MACHINE_LOAD_LINE_TO_ONE_PER_CORE_TESTS_PIN_TWO)
    chk(lambda: LD().machine_load(LD().load_cfg(FIXTURE_ROOT / "rimflow/list_dispatch.json"), 14.0, 14)[0] is True,
        "the fixture line: load 14 on 14 cores reads machine_load")
    chk(lambda: LD().machine_load(LD().load_cfg(FIXTURE_ROOT / "rimflow/list_dispatch.json"), 13.9, 14)[0] is False, "the fixture line: load 13.9 on 14 cores launches")
    chk(lambda: dec({"A": it()}, cfg=dict(CFG, machine_load_per_core=LD().load_cfg(FIXTURE_ROOT / "rimflow/list_dispatch.json")["machine_load_per_core"]),
                    load=14.0, cores=14) == ("machine_load", []),
        "the fixture line through decide: at load 14 on 14 cores a ready item reads machine_load")
    chk(lambda: LD().load_cfg(FIXTURE_ROOT / "rimflow/list_dispatch.json")["load_line"] <= LD().load_cfg(FIXTURE_ROOT / "rimflow/list_dispatch.json")["machine_load_per_core"] * 14,
        "the spare-room line on Archmagi's 14 cores is not above its machine line")
    import control
    chk(lambda: "list_dispatch" in control.FAMILIES, "list_dispatch is a control family (pipe off family:list_dispatch)")


def t_the_lane_has_its_own_slots_and_chain_rule():
    runs = {"A": {"live": ["u1"], "ended": []}, "B": {"live": ["u2"], "ended": []}}
    chk(lambda: dec({"A": it(), "B": it(), "C": it()}, iid="C", runs=runs) == ("slots_full", []), "max_live")
    chk(lambda: dec({"A": it()}, runs={"Z": {"live": ["m1", "m2", "m3"], "ended": []}}) == ("launch", ["A"]),
        "other runs do not count: live runs on an item that is not the lane's (a mod run) fill no lane slot")
    chk(lambda: dec({"A": it(effect=None, verdict=None), "B": it(effect=None, verdict=None), "C": it()}, iid="C",
                    runs=runs) == ("launch", ["C"]), "live runs on items with no check do not fill the lane's slots")
    chk(lambda: dec({"A": it(depth=2)}) == ("chain_stop", []), "chain depth")
    rows, l, _ = run({"A": it(), "B": it(), "C": it()})
    chk(lambda: l == ["A", "B"] and rows["C"]["decision"] == "slots_full", "two launches in one tick, then full")
    spare = dict(CFG, load_line=28, load_per_run=2)
    five = {k: it() for k in "ABCDE"}
    rows, l, _ = run(five, cfg=spare, load=21.0)
    chk(lambda: l == ["A", "B", "C", "D"] and rows["E"]["decision"] == "slots_full" and "28" in rows["E"]["why"],
        "past its own slots the lane launches while the load, and its launches of this tick, stay under the line (%s)" % l)
    chk(lambda: dec(five, iid="C", cfg=spare, load=40.0) == ("slots_full", ["A", "B"]),
        "over the line the lane keeps its own slots and takes no more")
    chk(lambda: dec(five, iid="C", cfg=spare, load=24.0)[1] == ["A", "B"], "24 + two launches of 2 is at the line")
    chk(lambda: dec(five, iid="C", cfg=spare, load=None) == ("slots_full", ["A", "B"]),
        "a load that could not be read is no spare room")
    chk(lambda: "could not be read" in run(five, cfg=spare, load=None)[0]["C"]["why"], "and the row says so")
    chk(lambda: dec({"A": it(), "B": it(), "C": it()}, iid="C", runs=runs, cfg=spare, load=1.0) == ("launch", ["C"]),
        "live lane runs past max_live: the load decides")
    w = {"A": {"caused_by": None}, "B": {"caused_by": "A"}, "C": {"caused_by": "B"}}
    st = {"items": {"A": {"attempts": [{"unit": "u1", "failed": None}]},
                    "B": {"attempts": [{"unit": "u2", "failed": None}, {"unit": None, "failed": "never started"}]}}}
    chk(lambda: LD().chain_depth("C", lambda i: w.get(i, {}).get("caused_by"), st) == 2,
        "chain depth counts spent lane runs on the ancestors only")


def t_a_ticket_of_an_archmagi_only_home_runs_on_archmagi():
    """2026-11-26: game:art-canon tickets went to SteveDesktop, where the art queue, art_eval and the observed inventory
    are absent. A ticket whose home archmagi_only_homes names takes Archmagi's room though the host has room."""
    hcfg = dict(CFG, hosts={"SteveDesktop": {"max_live": 2, "min_left_pct": 5}},
                archmagi_only_homes={"game:art-canon": "fixture: the art tools are on Archmagi"})
    room = {"SteveDesktop": {"live": 0, "left": 50.0}}
    r, l, _ = run({"A": it(home="game:art-canon"), "B": it(home="game:audio")}, cfg=hcfg, hosts=room)
    chk(lambda: l == ["A", "B"] and not r["A"].get("host") and r["B"].get("host") == "SteveDesktop",
        "an art-canon ticket runs on Archmagi, another home's ticket still goes to the host (%s)"
        % {k: r[k].get("host") for k in "AB"})


def t_a_ready_ticket_goes_to_a_host_with_room_first():
    """A ready ticket that is not mod work goes to a host of cfg["hosts"] first, while the host has fewer live runs than
    its max_live, its account has more than min_left_pct of the week left, its disk holds another clone, its work switch
    allows the ticket, and the ticket needs nothing but offline work. Archmagi takes the run otherwise (its own slots,
    then spare load). Item RIMMANDRAKE_SEND_PIPELINE_TICKETS_TO_STEVEDESKTOP_FIRST_IT_SAT_IDLE: 2026-11-25 SteveDesktop
    sat idle all evening while every lane run started on Archmagi."""
    hcfg = dict(CFG, hosts={"SteveDesktop": {"max_live": 2, "min_left_pct": 5}})
    room = {"SteveDesktop": {"live": 0, "left": 50.0}}
    rows, l, _ = run({k: it() for k in "ABCDE"}, cfg=hcfg, hosts=room)
    chk(lambda: l == ["A", "B", "C", "D"] and rows["A"].get("host") == "SteveDesktop"
        and rows["B"].get("host") == "SteveDesktop" and not rows["C"].get("host") and not rows["D"].get("host")
        and rows["E"]["decision"] == "slots_full" and "Guardian" in rows["E"]["why"],
        "two on the host first, then two own slots, then full, and the row names the host (%s, %s)"
        % (l, [rows[k].get("host") for k in "ABCD"]))
    chk(lambda: "Guardian" in rows["A"]["why"], "the host row says where it runs")
    r, l, _ = run({"A": it()}, cfg=hcfg, hosts=room)
    chk(lambda: r["A"].get("host") == "SteveDesktop" and l == ["A"],
        "one ready ticket with Archmagi's own slots free still goes to the host (%s)" % r["A"].get("host"))
    r, l, _ = run({"A": it()}, cfg=hcfg, hosts={"SteveDesktop": {"live": 0, "left": 4.0}})
    chk(lambda: not r["A"].get("host") and l == ["A"], "an account at or under its line: Archmagi takes it")
    r, l, _ = run({"A": it()}, cfg=hcfg)
    chk(lambda: not r["A"].get("host") and l == ["A"], "a host that could not be read: Archmagi takes it")
    r, l, _ = run({"A": it()}, cfg=hcfg, hosts={"SteveDesktop": {"live": 2, "left": 50.0}})
    chk(lambda: not r["A"].get("host") and l == ["A"], "a host at its max_live: Archmagi takes it")
    r, l, _ = run({"A": it()}, cfg=hcfg, hosts={"SteveDesktop": {"live": 0, "left": 50.0, "pool_more": 0}})
    chk(lambda: not r["A"].get("host") and l == ["A"] and "clone" in r["A"]["why"],
        "a host whose disk holds no more clone (rm-pool-room): Archmagi takes it, and says why (%s)" % r["A"]["why"])
    r, l, _ = run({k: it() for k in "AB"}, cfg=hcfg, hosts={"SteveDesktop": {"live": 0, "left": 50.0, "pool_more": 1}})
    chk(lambda: r["A"].get("host") == "SteveDesktop" and not r["B"].get("host"),
        "a disk that holds one more clone takes one run this tick")
    r, l, _ = run({"A": it(needs="bridge")}, cfg=hcfg, hosts=room)
    chk(lambda: not r["A"].get("host") and l == ["A"] and "needs bridge" in r["A"]["why"],
        "a ticket whose needs is not offline stays on Archmagi and says so (%s)" % r["A"]["why"])
    r, l, _ = run({"A": it(needs="offline")}, cfg=hcfg, hosts=room)
    chk(lambda: r["A"].get("host") == "SteveDesktop", "needs offline goes to the host")
    with patch.object(LD(), "switch_refuses", lambda host, i: "SteveDesktop takes no mod work (Pyre)"):
        r, l, _ = run({"A": it()}, cfg=hcfg, hosts=room)
    chk(lambda: not r["A"].get("host") and l == ["A"] and "no mod work" in r["A"]["why"],
        "a host whose work switch refuses the ticket: Archmagi takes it and says why (%s)" % r["A"]["why"])
    with patch.object(LD(), "switch_refuses", lambda host, i: "SteveDesktop takes no mod work (Pyre)"):
        r, l, _ = run({k: it() for k in "ABC"}, cfg=hcfg, hosts=room)
    chk(lambda: r["C"]["decision"] == "slots_full", "refused by the host and Archmagi's slots full: slots_full")
    chk(lambda: dec({"A": it()}, cfg=hcfg, hosts=room, pool="pool full: 16 clones") == ("launch", ["A"]),
        "Archmagi's full clone pool does not stop a run placed on the host")
    runs = {"A": {"live": ["u1"], "ended": [], "host_live": ["u1"]}}
    chk(lambda: dec({"A": it(), "B": it(), "C": it()}, iid="C", runs=runs, cfg=hcfg) == ("launch", ["B", "C"]),
        "a live host run holds its item but no own slot")
    chk(lambda: LD().load_cfg(FIXTURE_ROOT / "rimflow/list_dispatch.json").get("hosts", {}).get("SteveDesktop"), "the shipped lane names SteveDesktop")


def t_router_places_offline_work_on_open_stevedesktop_when_archmagi_is_at_line():
    cfg = dict(CFG, hosts={"SteveDesktop": {"max_live": 2}})
    facts = {"SteveDesktop": {"live": 0, "left": 39.0, "gate": True, "pool_more": 2}}
    r, launches, _ = run({"A": it(), "B": it(needs="bridge")}, cfg=cfg, hosts=facts,
                         account=(False, "system at its line"))
    chk(lambda: launches == ["A"] and r["A"]["host"] == "SteveDesktop"
        and r["B"]["decision"] == "account_hold", str((r, launches)))
    facts["SteveDesktop"]["gate"] = False
    chk(lambda: dec({"A": it()}, cfg=cfg, hosts=facts, account=(False, "system at its line"))
        == ("account_hold", []), "both account gates refuse")


def t_the_reading_says_each_machines_room():
    """reading.json carries `machines`: Archmagi's own live lane runs, slots and load, and each host's facts with its
    max_live and leave line, so the page draws each machine's room as the tick measured it; a host that could not be
    read keeps its None (could not look), never 0."""
    # host_facts counts every live run the host itself reports, not only the lane's own records (polish line of
    # 2026-12-04: a plant that kept the lane's count stayed green)
    import run_host
    import probe_result as PR
    ld = LD()
    hc = {"hosts": {"SteveDesktop": {"max_live": 6}}}
    for there, want, what in ((5, 5, "the host reports 5 runs against the lane's 1: it reads 5"),
                              (0, 1, "the host reports 0 runs against the lane's 1: it keeps the lane's 1"),
                              (None, None, "the host's count cannot be read: no count, never the lane's 1")):
        with patch.object(run_host, "live_units", return_value=there), \
                patch.object(ld, "pool_room", return_value=PR.value({"more": 3, "why": "x"})), \
                patch.object(ld, "host_load", return_value=PR.value({"load": 4.0, "cores": 18})), \
                patch.object(run_host, "read_account", return_value=None), \
                patch.object(run_host, "host_gate", return_value=(True, "ok")):
            got = ld.host_facts(hc, {"SteveDesktop": 1})["SteveDesktop"]["live"]
        chk(lambda got=got, want=want: got == want, "host_facts: %s (%r)" % (what, got))
    hcfg = dict(CFG, hosts={"SteveDesktop": {"max_live": 6, "min_left_pct": 5}}, load_line=28)
    facts = {"items": {"A": it(), "B": it()}, "runs": {"A": {"live": ["u1"], "ended": []}}, "load": 6.6, "cores": 14,
             "hosts": {"SteveDesktop": {"live": None, "left": None, "left_why": "no ssh", "pool_more": None}}}
    m = LD().machine_reading(hcfg, facts)
    chk(lambda: m["Archmagi"]["live"] == 1 and m["Archmagi"]["max_live"] == 2 and m["Archmagi"]["load"] == 6.6
        and m["Archmagi"]["load_line"] == 28, "Archmagi's own runs, slots and load (%s)" % m.get("Archmagi"))
    chk(lambda: m["SteveDesktop"]["live"] is None and m["SteveDesktop"]["max_live"] == 6
        and m["SteveDesktop"]["min_left_pct"] == 5, "a host that could not be read stays None (%s)" % m.get("SteveDesktop"))
    fx = {"facts": lambda st: facts, "account": lambda: (True, ""), "launch": lambda *a, **k: (0, "DETACHED u9", "u9"),
          "need": lambda *a: None, "close": lambda *a: (0, ""), "effect": lambda *a: (0, "")}
    rd = LD().tick(hcfg, apply=False, fx=fx, now=NOW)
    chk(lambda: set(rd.get("machines") or {}) == {"Archmagi", "SteveDesktop"}, "the reading carries both machines")


def t_a_host_row_carries_its_load_and_machine_line():
    """Each reachable remote host row in reading.json carries its measured load (max of 1 and 5 min averages),
    core count, and machine_line (machine_load_per_core * cores). An unreachable host stays None with load_why."""
    import subprocess
    import run_host
    import probe_result as PR

    ld = LD()
    fake_ok = lambda argv, **k: subprocess.CompletedProcess(argv, 0, "4.20 5.56 7.00 2/300 123\n18\n", "")
    fake_bad = lambda argv, **k: subprocess.CompletedProcess(argv, 255, "", "ssh: connection refused")
    pr_ok = ld.host_load("SteveDesktop", runner=fake_ok)
    chk(lambda: pr_ok.ok and pr_ok.value == {"load": 5.56, "cores": 18}, "host_load parses loadavg+nproc (%r)" % (pr_ok,))
    pr_bad = ld.host_load("SteveDesktop", runner=fake_bad)
    chk(lambda: not pr_bad.ok and "connection refused" in pr_bad.cause, "host_load reports ssh failure (%r)" % (pr_bad,))

    hc = {"hosts": {"SteveDesktop": {"max_live": 6, "min_left_pct": 5}}, "machine_load_per_core": 1.25}
    with patch.object(run_host, "live_units", return_value=2), \
            patch.object(ld, "pool_room", return_value=PR.value({"more": 3, "why": None})), \
            patch.object(ld, "host_load", return_value=PR.value({"load": 5.56, "cores": 18})), \
            patch.object(run_host, "read_account", return_value="steven"), \
            patch.object(run_host, "host_gate", return_value=(True, "yes")):
        hf = ld.host_facts(hc, {"SteveDesktop": 1})
    chk(lambda: hf["SteveDesktop"].get("load") == 5.56 and hf["SteveDesktop"].get("cores") == 18
        and hf["SteveDesktop"].get("load_why") is None, "host_facts keeps host load and cores (%r)" % (hf,))

    facts = {"items": {}, "runs": {}, "load": 6.6, "cores": 14, "hosts": hf}
    m = ld.machine_reading(hc, facts)
    chk(lambda: m["SteveDesktop"].get("load") == 5.56 and m["SteveDesktop"].get("cores") == 18
        and m["SteveDesktop"].get("machine_line") == 22.5,
        "machine_reading publishes SteveDesktop load, cores, and machine_line (%r)" % (m.get("SteveDesktop"),))

    # Codex fallback when top-level load/cores are absent still yields machine_line; unread stays None.
    m_cx = ld.machine_reading(hc, {"items": {}, "runs": {}, "load": 6.6, "cores": 14,
                                   "hosts": {"SteveDesktop": {"live": 0, "codex": {"load": 9.5, "cores": 18}}}})
    chk(lambda: m_cx["SteveDesktop"].get("load") == 9.5 and m_cx["SteveDesktop"].get("cores") == 18
        and m_cx["SteveDesktop"].get("machine_line") == 22.5,
        "machine_reading derives machine_line from codex fallback (%r)" % (m_cx.get("SteveDesktop"),))
    m_none = ld.machine_reading(hc, {"items": {}, "runs": {}, "load": 6.6, "cores": 14,
                                     "hosts": {"SteveDesktop": {"live": None, "load": None, "cores": None}}})
    chk(lambda: m_none["SteveDesktop"].get("load") is None and m_none["SteveDesktop"].get("machine_line") is None,
        "unread host load stays None (%r)" % (m_none.get("SteveDesktop"),))


def t_a_chain_counts_only_links_that_a_lane_run_filed():
    """chain_stop guards a lane run that files an item that the lane then works. A link of the chain counts only when
    the child was filed by a lane run on its parent (the filing's role unit is one of the parent's lane attempts); a
    child that a hand, the Conductor or another run filed ends the chain there. Measured 2026-11-25 10:52 PM PST: 2 of 5
    chain_stop items had been filed by no lane run."""
    w = {"A": {"caused_by": None}, "B": {"caused_by": "A"}, "C": {"caused_by": "B"}}
    st = {"items": {"A": {"attempts": [{"unit": "u1", "failed": None}]},
                    "B": {"attempts": [{"unit": "u2", "failed": None}]}}}
    par = lambda i: w.get(i, {}).get("caused_by")  # noqa: E731
    chk(lambda: LD().chain_depth("C", par, st, filed_by={"C": "u2", "B": "u1"}.get) == 2,
        "each link filed by a lane run on its parent: both count")
    chk(lambda: LD().chain_depth("C", par, st, filed_by={"C": None, "B": "u1"}.get) == 0,
        "the item filed by a hand: no lane chain feeds it")
    chk(lambda: LD().chain_depth("C", par, st, filed_by={"C": "rm-detached-other-1", "B": "u1"}.get) == 0,
        "the item filed by a run that is no lane run on its parent: the chain ends there")
    chk(lambda: LD().chain_depth("C", par, st, filed_by={"C": "u2", "B": None}.get) == 1,
        "the parent filed by a hand: only the parent's runs count")
    chk(lambda: LD().chain_depth("C", par, st) == 2, "no filing reading: every ancestor counts, as before")


def t_a_clear_grants_one_run_past_the_chain_stop():
    """2026-11-27 5:54 AM PST: three Conductor clears of chain_stop items printed CLEARED and no run started in 50 min;
    the gate read depth and never read `cleared`. A clear by a hand grants one lane run past the chain stop, spent
    when that run launches; a run that never started or did not count (void) spends nothing."""
    clr = lambda at, why="Conductor: one more run": {"at": at, "why": why, "attempts": []}  # noqa: E731
    st = lambda **s: {"items": {"A": dict(s)}}  # noqa: E731
    chk(lambda: dec({"A": it(depth=2)}, st=st(cleared=[clr(NOW - 60)], attempts=[])) == ("launch", ["A"]),
        "cleared at the chain limit: one launch")
    rows, _, _ = run({"A": it(depth=2)}, st=st(cleared=[clr(NOW - 60, "the gravship call")], attempts=[]))
    chk(lambda: "clear" in rows["A"]["why"] and "the gravship call" in rows["A"]["why"],
        "and the row names the clear and its why (%s)" % rows["A"].get("why"))
    ran = {"at": NOW - 30, "unit": "u9", "failed": None, "next": "LEFT OPEN: more"}
    chk(lambda: dec({"A": it(depth=2)}, st=st(cleared=[clr(NOW - 60)], attempts=[dict(ran)]),
                    runs={"A": {"live": [], "ended": ["u9"]}}) == ("chain_stop", []),
        "the tick after that run ended: chain_stop again, the grant is spent")
    chk(lambda: dec({"A": it(depth=2)}, st=st(cleared=[clr(NOW - 60)], attempts=[dict(ran)]),
                    runs={"A": {"live": ["u9"], "ended": []}}) == ("live", []),
        "while the granted run is live: live, no second launch")
    chk(lambda: dec({"A": it(depth=2)}) == ("chain_stop", []), "never cleared: chain_stop")
    old = {"at": NOW - 300, "unit": "u1", "failed": None, "next": "LEFT OPEN: more"}
    chk(lambda: dec({"A": it(depth=2)}, st=st(cleared=[clr(NOW - 600)], attempts=[dict(old)]),
                    runs={"A": {"live": [], "ended": ["u1"]}}) == ("chain_stop", []),
        "a cleared record older than the item's last run grants nothing")
    chk(lambda: dec({"A": it(depth=2)}, st=st(attempts=[])) == ("chain_stop", []), "a state with no `cleared` key")
    chk(lambda: dec({"A": it(depth=2)}, st={}) == ("chain_stop", []), "a state with no items at all")
    never = {"at": NOW - 30, "unit": None, "failed": "never started: pool full"}
    chk(lambda: dec({"A": it(depth=2)}, st=st(cleared=[clr(NOW - 60)], attempts=[dict(never)])) == ("launch", ["A"]),
        "a granted launch that never started spends no grant")
    void = {"at": NOW - 7200, "unit": "u9", "failed": None, "void": "killed by a reboot", "void_at": NOW - 7000}
    chk(lambda: dec({"A": it(depth=2)}, st=st(cleared=[clr(NOW - 7300)], attempts=[dict(void)]),
                    runs={"A": {"live": [], "ended": ["u9"]}}) == ("launch", ["A"]),
        "a granted run that did not count (void) spends no grant")
    rows, l, _ = run({"A": it(depth=2), "B": it(depth=2)}, st=st(cleared=[clr(NOW - 60)], attempts=[]))
    chk(lambda: l == ["A"] and rows["B"]["decision"] == "chain_stop", "the grant is the cleared item's only")
    # the command itself: `clear` writes the record that the next tick reads
    p = os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")
    with patch.object(LD().time, "time", return_value=NOW - 5):
        LD().main(["clear", "A", "--why", "Conductor: one more run"])
    with open(p) as f:
        disk = json.load(f)
    chk(lambda: dec({"A": it(depth=2)}, st=disk) == ("launch", ["A"]), "`list_dispatch.py clear` then a tick: launch")
    os.remove(p)


def t_a_clear_is_never_lost_to_a_tick():
    """2026-11-27 10:10 AM PST: `clear` of the split-actuator ticket printed CLEARED while a tick ran; the tick had read
    state.json before the clear and wrote its own copy after, so the 11:00 AM tick still read the item `stopped` and
    the clear was gone. The clear takes the tick's lock: it waits for a running tick and writes on top of its state."""
    import fcntl
    import threading
    import time_budget
    from concurrent.futures import ThreadPoolExecutor
    d = os.environ["RM_LIST_DISPATCH_DIR"]
    p = os.path.join(d, "state.json")
    with open(p, "w") as f:
        json.dump({"items": {"C": {"attempts": [{"at": NOW - 900, "unit": "u7", "failed": None}]}}}, f)
    ld = LD()
    contended = threading.Event()
    flock = fcntl.flock

    def observe_clear(lock, operation):
        # Let the tick continue once clear is demonstrably waiting, or after an unlocked clear writes.
        if operation == fcntl.LOCK_EX and os.path.basename(lock.name) == "tick.lock":
            try:
                return flock(lock, operation | fcntl.LOCK_NB)
            except BlockingIOError:
                contended.set()
        return flock(lock, operation)

    def clear():
        with patch.object(fcntl, "flock", observe_clear):
            return ld.main(["clear", "C", "--why", "Conductor: one more run"])

    with ThreadPoolExecutor(max_workers=1) as worker:
        def facts(st):
            nonlocal pending
            st["ticked"] = True
            pending = worker.submit(clear)
            pending.add_done_callback(lambda result: contended.set())
            if not contended.wait(time_budget.CALL_S):
                raise AssertionError("clear never reached the tick lock or finished")
            return {"items": {}, "runs": {}, "other_live": 0, "bundle_handoffs": {}, "close_handoffs": {}}

        pending = None
        fx = {"facts": facts, "account": lambda: (True, ""), "router_binds": lambda: False,
              "reap_chore": lambda *a: [], "bundle_waits": lambda *a: None, "launch_providers": []}
        ld.tick(dict(CFG), apply=True, fx=fx, now=NOW)
        rc = pending.result(timeout=time_budget.CALL_S)
    with open(p) as f:
        disk = json.load(f)
    c = (disk.get("items") or {}).get("C") or {}
    chk(lambda: rc == 0 and c.get("cleared") and c["cleared"][-1]["why"] == "Conductor: one more run"
        and c.get("attempts") == [], "a clear made while a tick holds the lock survives the tick's write (%s)" % c)
    chk(lambda: disk.get("ticked") is True, "and the tick's own write is kept (%s)" % sorted(disk))


def t_a_ticket_at_the_chain_stop_gets_one_take_run():
    """Measured 2026-11-22 to 29 (design/specs/2026-11-29-dispatcher-grill/one_page.md section 2.2): four tickets waited
    26 to 52 h at chain_stop for a hand. With chain_take on, a ticket at the chain limit that no take run has judged gets
    ONE Opus take run (kind chain_take) that judges it: a real loop is dropped or reshaped, a ticket that is no loop is
    cleared. The limit stays: after that run, the ticket reads chain_stop until a hand (or that run's clear) grants one."""
    on = dict(CFG, chain_take=True)
    st = lambda **s: {"items": {"A": dict(s)}}  # noqa: E731
    rows, l, _ = run({"A": it(depth=2)}, cfg=on)
    chk(lambda: rows["A"]["decision"] == "launch" and l == ["A"] and rows["A"].get("kind") == "chain_take"
        and rows["A"]["model"] == "opus" and "chain" in rows["A"]["why"],
        "a ticket at the chain limit: one chain take run (%s)" % rows["A"])
    rows, l, _ = run({"A": it(depth=2, effect=None, verdict=None, shape_due=True, shape_why="old")}, cfg=on)
    chk(lambda: rows["A"].get("kind") == "chain_take", "a Shape-due ticket at the limit gets the take run too (%s)" % rows["A"])
    chk(lambda: dec({"A": it(depth=2)}) == ("chain_stop", []), "chain_take off (or unset): chain_stop as before")
    took = {"at": NOW - 600, "unit": "u7", "failed": None, "next": None, "kind": "chain_take"}
    rows, l, _ = run({"A": it(depth=2)}, cfg=on, st=st(attempts=[dict(took)]), runs={"A": {"live": [], "ended": ["u7"]}})
    chk(lambda: rows["A"]["decision"] == "chain_stop" and not l and "u7" in rows["A"]["why"],
        "the tick after the take run ended: chain_stop, naming the take run (%s)" % rows["A"])
    clr = {"at": NOW - 60, "why": "chain take u7: not a loop", "attempts": [dict(took)]}
    rows, l, _ = run({"A": it(depth=2)}, cfg=on, st=st(cleared=[clr], attempts=[]))
    chk(lambda: l == ["A"] and rows["A"].get("kind") != "chain_take" and "clear" in rows["A"]["why"],
        "the take run's clear grants the one Work run, and no second take (%s)" % rows["A"])
    ran = {"at": NOW - 30, "unit": "u9", "failed": None, "next": "LEFT OPEN: more"}
    rows, l, _ = run({"A": it(depth=2)}, cfg=on, st=st(cleared=[clr], attempts=[dict(ran)]),
                     runs={"A": {"live": [], "ended": ["u9"]}})
    chk(lambda: rows["A"]["decision"] == "chain_stop" and not l,
        "after the granted run: chain_stop, never a second take run (%s)" % rows["A"])
    never = {"at": NOW - 30, "unit": None, "failed": "never started: pool full", "kind": "chain_take"}
    chk(lambda: dec({"A": it(depth=2)}, cfg=on, st=st(attempts=[dict(never)])) == ("launch", ["A"]),
        "a take run that never started spends nothing")
    chk(lambda: dec({"A": it(depth=2, chain_taken_above="P")}, cfg=on) == ("chain_stop", []),
        "a ticket whose ancestor had its take run: chain_stop (the take run never feeds a chain)")
    par = {"C": "B", "B": "A"}.get
    tst = {"items": {"B": {"cleared": [{"at": NOW, "why": "x", "attempts": [dict(took)]}], "attempts": []}}}
    chk(lambda: LD().chain_taken_above("C", par, tst) == "B" and LD().chain_taken_above("B", par, tst) is None,
        "gather finds the nearest ancestor whose take run a clear moved under `cleared`")
    chk(lambda: LD().chain_taken_above("C", par, {"items": {"B": {"attempts": [dict(never)]}}}) is None,
        "an ancestor's take run that never started judged nothing")
    chk(lambda: dec({"A": it(depth=2)}, cfg=on, account=(False, "drain")) == ("account_hold", []),
        "every gate still stops the take run")
    chk(lambda: dec({"A": it(depth=2, blocked=True)}, cfg=on)[0] == "blocked", "a block still holds it")
    import work_bundle as WB
    rows, l, _ = run({"A": it(depth=2)}, cfg=on)
    g, gl = WB.group([rows["A"]], l, {"A": "pipeline:x"}, {})
    chk(lambda: gl == ["A"] and not g[0].get("bundle"), "a chain take run is never folded into a bundle (%s)" % g[0])
    # the fake-clock tick: one take run, and none on the next tick
    seen = []
    p = os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")
    if os.path.exists(p):
        os.remove(p)
    ended = []
    fx = {"facts": lambda s: {"items": {"A": it(depth=2)}, "runs": {"A": {"live": [], "ended": list(ended)}},
                              "other_live": 0},
          "account": lambda: (True, ""), "launch": lambda *a, **k: seen.append(a) or ended.append("u9") or (0, "", "u9"),
          "need": lambda *a: None, "close": lambda *a: (0, ""), "effect": lambda *a: (0, "")}
    rd1 = LD().tick(dict(on), apply=True, fx=fx, now=NOW)
    rd2 = LD().tick(dict(on), apply=True, fx=fx, now=NOW + 900)
    chk(lambda: len(seen) == 1 and "CHAIN TAKE" in seen[0][3] and rd1["items"]["A"]["decision"] == "launched"
        and rd2["items"]["A"]["decision"] == "chain_stop",
        "a fake-clock tick at chain_stop launches one take run, and the next tick none (%d launches; %s, %s)" % (
            len(seen), rd1["items"]["A"].get("decision"), rd2["items"]["A"].get("decision")))
    if os.path.exists(p):
        os.remove(p)


def t_chain_take_check_reads_red_on_an_untaken_chain_stop():
    import chain_take_check as CTC
    rd = {"items": {"A": {"decision": "chain_stop", "why": "its chain of causes already holds 2 lane runs; 2 is the most"},
                    "B": {"decision": "chain_stop", "why": "2 is the most; its chain take run u7 of x left it at the limit"},
                    "C": {"decision": "chain_stop", "why": "2 is the most; the chain take run on P judged its chain"},
                    "D": {"decision": "launch", "why": "the check fails"}}}
    chk(lambda: [i for i, _ in CTC.live_untaken(rd)] == ["A"], "the live reading: only the untaken chain_stop row is red")
    chk(lambda: CTC.live_untaken({}) == [], "a reading with no rows: nothing untaken")
    chk(lambda: CTC.shipped_lane(LD(), dict(CFG, chain_take=True)) is None, "the tick with chain_take on holds")
    chk(lambda: CTC.shipped_lane(LD(), dict(CFG)) is not None, "the tick with chain_take off reads red")


def t_the_chain_take_brief_judges_the_loop():
    b = LD().chain_take_brief_text("A", it(depth=3), {"run_n": 1})
    for need in ("list_dispatch.py clear A --why", "cli.py drop A", "cli.py shape A", "WINDOW ACT:",
                 "RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME", "looser bar", "owner's acts", "hold",
                 "cli.py start A", "Do not file", "3"):
        chk(lambda need=need: need in b, "the chain take brief holds %r" % need)
    b2 = LD().chain_take_brief_text("A", it(depth=2, effect=None, verdict=None), {"run_n": 1})
    chk(lambda: "no outcome check" in b2, "the chain take brief of an item with no check says so")


def t_a_clear_keeps_the_runs_in_the_chain():
    """A clear moves an item's attempts under `cleared`. Those runs still filed its children: a clear of the parent
    must not shorten a child's chain, or one clear lets the lane feed itself again through every child."""
    w = {"A": {"caused_by": None}, "B": {"caused_by": "A"}, "C": {"caused_by": "B"}}
    par = lambda i: w.get(i, {}).get("caused_by")  # noqa: E731
    st = {"items": {"A": {"attempts": [{"unit": "u1", "failed": None}]},
                    "B": {"attempts": [], "cleared": [{"at": NOW, "why": "w",
                                                       "attempts": [{"unit": "u2", "failed": None}]}]}}}
    chk(lambda: LD().chain_depth("C", par, st, filed_by={"C": "u2", "B": "u1"}.get) == 2,
        "the parent's cleared runs still count in the child's chain")
    st["items"]["B"]["cleared"][0]["attempts"][0]["void"] = "killed"
    chk(lambda: LD().chain_depth("C", par, st) == 1, "a cleared run that did not count still does not count")


def t_the_tick_counts_recent_lane_launches_before_taking_spare_room():
    import detached_helper as DH
    import list_effect as LE
    import model as LM
    import probe_result as PR

    ld = LD()
    ids = ["RIMMANDRAKE_TEST_LOAD_" + c for c in "ABC"]
    world = LM.replay([{"id": iid, "event": "file", "for": "BENCH", "seat": "BENCH", "kind": "task",
                        "title": iid, "effect": "cmd:false", "ts": "2026-11-22T00:00:00Z"} for iid in ids])
    cfg = dict(CFG, load_line=28, load_per_run=2, load_lag_s=90)
    fx = {"account": lambda: (True, "")}
    with tempfile.TemporaryDirectory(prefix="ld_load_") as d, patch.dict(os.environ, RM_DISPATCHER_STATE=d), \
            patch.object(LE, "_world", return_value=world), patch.object(ld, "_mods", return_value=[]), \
            patch.object(ld, "_off", return_value=(None, None)), patch.object(ld, "_paused", return_value=None), \
            patch.object(ld, "_held", return_value=None), patch.object(ld, "_pool", return_value=None), \
            patch.object(ld, "_clone_exists", return_value=False), \
            patch.object(DH, "live_status", lambda rec, *a: rec["status"]), \
            patch.object(ld, "load_now", return_value=PR.value(20)):
        def record(n, age, lane="list_dispatch", status="running"):
            DH.write_record({"unit": "u%d" % n, "item": ids[n] if n < 2 else "CLOSED%d" % n, "at": NOW - age,
                             "status": status, "next_act_owner": lane})

        def row():
            return ld.tick(cfg, apply=False, fx=fx, now=NOW, only=[ids[2]])["items"][ids[2]]

        for n, age in enumerate((1, 2, 3, 91)):
            record(n, age)
        record(4, 4, lane="quiet_scan")
        record(5, 5, status="done")
        chk(lambda: row()["decision"] == "would_launch", "three recent launches leave room; old, ended and other-lane runs do not count")
        record(3, 89)
        r = row()
        chk(lambda: r["decision"] == "slots_full" and "28" in r["why"],
            "the tick refuses spare room at load 20 plus four recent lane launches (got %s)" % r["decision"])
        with open(DH.record_path("unreadable"), "w", encoding="utf-8") as f:
            f.write("{")
        os.utime(DH.record_path("unreadable"), (NOW - 1, NOW - 1))     # written inside the lag: it could be recent
        record(3, 91)
        r = row()
        chk(lambda: r["decision"] == "slots_full" and "could not be read" in r["why"],
            "unreadable detached records are no spare room (got %s)" % r["decision"])


def t_the_run_records_are_read_once():
    """the-run-records-are-read-once (RIMMANDRAKE_SLIM_LIST_TICK_TWO_GIG_EVERY_RUN_SWAPS)."""
    import detached_helper as DH
    ld = LD()
    with tempfile.TemporaryDirectory(prefix="ld_cache_") as d, patch.dict(os.environ, RM_DISPATCHER_STATE=d):
        ids = {"A", "B"}
        for n, (item, status, result) in enumerate((("A", "finished", "success"), ("A", "finished", "killed: x"),
                                                    ("B", "refused", "no"), ("C", "finished", "success"))):
            DH.write_record({"unit": "e%d" % n, "item": item, "at": NOW - 9999, "status": status, "result": result})
        DH.write_record({"unit": "live", "item": "B", "at": NOW - 1, "status": "launching",
                         "next_act_owner": "list_dispatch"})
        opened, real = [], DH.read_record

        def kept(keep=True):
            del opened[:]
            out, rc = ld._runs_kept(ids, NOW, 90, {}, [], keep=keep)
            return (out, rc.ok, rc.value), sorted(opened)

        def every():
            out, rc = ld._runs(ids, NOW, 90, {}, [])
            return out, rc.ok, rc.value
        cpath = os.path.join(ld.sdir(create=False), ld.RECORD_CACHE)
        with patch.object(DH, "read_record", lambda u, root=None: opened.append(u) or real(u, root)):
            got, n = kept(keep=False)
            chk(lambda: got == every() and not os.path.exists(cpath),
                "the-run-records-are-read-once: a dry tick reads every record and writes no cache")
            got1, n1 = kept()
            got2, n2 = kept()
            chk(lambda: got1 == got2 == every() and len(n1) == 5 and n2 == ["live"],
                "the-run-records-are-read-once: the next kept tick opens only the record that is live on disk, and "
                "answers as a read of every record (%s, %s)" % (n1, n2))
            rec = real("e1")
            rec["result"] = "success"
            DH.write_record(rec)
            os.remove(DH.record_path("e2"))
            cache_path = Path(cpath)
            cache_before = (cache_path.stat().st_ino, cache_path.stat().st_mtime_ns, cache_path.read_bytes())
            dry, dry_opened = kept(keep=False)
            cache_after = (cache_path.stat().st_ino, cache_path.stat().st_mtime_ns, cache_path.read_bytes())
            chk(lambda: dry == every() and dry_opened == ["e1", "live"] and cache_after == cache_before,
                "the-run-records-are-read-once: a dry tick reuses the cache, reads the changed and live records, "
                "and leaves the cache untouched (%s; cache unchanged: %s)" % (dry_opened, cache_after == cache_before))
            got3, n3 = kept()
            chk(lambda: got3 == every() and n3 == ["e1", "live"] and "e1" not in (got3[0]["A"].get("system") or {})
                and "e2" not in str(got3),
                "the-run-records-are-read-once: a rewritten record is read again and a deleted one is gone (%s)" % n3)
            with open(cpath, "w", encoding="utf-8") as f:
                f.write("{")
            got4, n4 = kept()
            chk(lambda: got4 == every() and len(n4) == 4,
                "the-run-records-are-read-once: a cache that cannot be read reads every record (%s)" % n4)


def _lag_world():
    """The load-gate fixture: three lane items, two recent lane launches at load 20 (20 + 2 x 2 < 28: room)."""
    import detached_helper as DH
    import list_effect as LE
    import model as LM
    import probe_result as PR
    ld = LD()
    ids = ["RIMMANDRAKE_TEST_UNREAD_" + c for c in "ABC"]
    world = LM.replay([{"id": iid, "event": "file", "for": "BENCH", "seat": "BENCH", "kind": "task",
                        "title": iid, "effect": "cmd:false", "ts": "2026-11-22T00:00:00Z"} for iid in ids])
    cfg = dict(CFG, load_line=28, load_per_run=2, load_lag_s=90)
    pats = [patch.object(LE, "_world", return_value=world), patch.object(ld, "_mods", return_value=[]),
            patch.object(ld, "_off", return_value=(None, None)), patch.object(ld, "_paused", return_value=None),
            patch.object(ld, "_held", return_value=None), patch.object(ld, "_pool", return_value=None),
            patch.object(ld, "_clone_exists", return_value=False),
            patch.object(DH, "live_status", lambda rec, *a: rec["status"]),
            patch.object(ld, "load_now", return_value=PR.value(20))]
    return ld, ids, cfg, pats


def _plant(path, text, age):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    os.utime(path, (NOW - age, NOW - age))


def t_an_unreadable_record_blinds_only_what_it_can_change():
    import contextlib
    import detached_helper as DH
    ld, ids, cfg, pats = _lag_world()
    fx = {"account": lambda: (True, "")}
    with tempfile.TemporaryDirectory(prefix="ld_unread_") as d, patch.dict(os.environ, RM_DISPATCHER_STATE=d), \
            contextlib.ExitStack() as es:
        for p in pats:
            es.enter_context(p)
        for n in range(2):
            DH.write_record({"unit": "u%d" % n, "item": ids[n], "at": NOW - 1 - n, "status": "running",
                             "next_act_owner": "list_dispatch"})

        def row():
            return ld.tick(cfg, apply=False, fx=fx, now=NOW, only=[ids[2]])["items"][ids[2]]
        chk(lambda: row()["decision"] == "would_launch", "the fixture leaves room: load 20 plus two recent launches")
        _plant(os.path.join(DH.runs_dir(), "old.json"), "{", 3600)
        r = row()
        chk(lambda: r["decision"] == "would_launch",
            "an unreadable record last written an hour ago cannot be a launch inside the 90 s lag: room is still "
            "counted (got %s: %s)" % (r["decision"], r["why"]))
        facts = ld.gather({}, NOW, load_lag_s=90)
        chk(lambda: facts["unread_old"] == [os.path.join(DH.runs_dir(), "old.json")] and facts["recent"].ok,
            "the old unreadable record is kept in facts, out of the decision (%s)" % facts.get("unread_old"))
        _plant(os.path.join(DH.runs_dir(), "u0.heartbeat.json"), "{", 1)
        _plant(os.path.join(DH.runs_dir(), "u1.alive.json"), '{"act": "renewed"}', 1)
        r = row()
        chk(lambda: r["decision"] == "would_launch",
            "another writer's fresh file in the folder is not a record and blinds nothing (got %s: %s)"
            % (r["decision"], r["why"]))
        fresh = os.path.join(DH.runs_dir(), "fresh.json")
        _plant(fresh, "{", 5)
        r = row()
        chk(lambda: r["decision"] == "slots_full" and fresh in r["why"] and "could not be read" in r["why"],
            "an unreadable record written inside the lag is no spare room, and the row names its file (got %s: %s)"
            % (r["decision"], r["why"]))
        os.remove(fresh)
        notdir = os.path.join(d, "not_a_folder")
        _plant(notdir, "", 1)
        with patch.object(DH, "runs_dir", lambda root=None: notdir):
            r = row()
        chk(lambda: r["decision"] == "blind" and "could not be listed" in r["why"],
            "a run-record folder that cannot be listed hides which runs are live: the row is blind, said, and nothing "
            "launches (got %s: %s)" % (r["decision"], r["why"]))


def t_idle_room_beside_startable_work_is_told():
    """Item RIMMANDRAKE_LOAD_IDLE_MACHINES_FORTY_TICKETS_WAIT_STEVEDESKTOP_RUNS_NOTHING: 2026-11-28 7:45 PM PST seven
    ready tickets sat in bundle_hold up to 4 h while both machines had free slots, and nothing told. The planted fault
    is that night's: the hold does not yield to idle room (yield_to_room off)."""
    import ops_watch as OW
    prev_dir = os.environ.get("RM_LIST_DISPATCH_DIR")
    d = tempfile.mkdtemp(prefix="ld_idle_")
    os.environ["RM_LIST_DISPATCH_DIR"] = d
    cfg = dict(CFG, load_line=28, load_per_run=2, machine_load_per_core=2, bundle_hold_h=4, bundle_full_n=5, hosts={})
    facts = {"items": {"A1": it(mod_work={"mod": None}), "A2": it(mod_work={"mod": None})}, "runs": {}, "other_live": 0,
             "systems": {"A1": "pipeline:a", "A2": "pipeline:a"}, "bundles_live": {}, "join": {}, "load": 2.0,
             "cores": 14, "hosts": {}}
    told, acts = [], []
    fx = {"account": lambda: (True, ""), "launch": lambda *a, **k: acts.append("launch") or (0, "DETACHED u9", "u9"),
          "need": lambda text, now: told.append((now, text)), "close": lambda *a: (0, ""), "effect": lambda *a: (0, ""),
          "bundle_waits": lambda *a: None, "reap_chore": lambda *a: [],
          "bundle_launch": lambda *a, **k: acts.append("bundle") or {"ok": True, "unit": "u9", "id": "WB-x"}}
    keep = LD().yield_to_room
    try:
        LD().yield_to_room = lambda *a, **k: {}       # the planted fault: the hold ignores the free room
        try:
            rds = [LD().tick(dict(cfg), apply=True, fx=dict(fx, facts=lambda st: json.loads(json.dumps(facts))),
                             now=NOW + 600 * k) for k in range(6)]
        finally:
            LD().yield_to_room = keep
        ir = rds[-1].get("idle_room") or {}
        early_n = [(r.get("idle_room") or {}).get("n") for r in rds[:3]]
        chk(lambda: rds[0]["items"]["A1"]["decision"] == "bundle_hold" and early_n == [0, 0, 0],
            "the planted fault holds the home on idle room without alarming before 30 min (%s, %s)"
            % (rds[0]["items"]["A1"], early_n))
        chk(lambda: [t for t, _ in told] == [NOW + 1800] and "Archmagi" in told[0][1] and "A1" in told[0][1]
            and "bundle_hold" in told[0][1] and "smallest act" in told[0][1],
            "past 30 min one Needs Conductor line names the room, the tickets and the gate, "
            "and neither earlier nor later ticks of the same cause write one: %s" % told)
        chk(lambda: ir.get("n") == 2 and ir.get("free") == ["Archmagi"] and ir.get("minutes") >= 30,
            "the reading's idle_room block counts the two held tickets beside Archmagi's free room (%s)" % ir)
        pt = OW.list_idle_room(NOW + 600 * 5 + 60)
        tg = [t for t in json.load(open(str(FIXTURE_ROOT / "Utils/ops_watch_rules.json")))["targets"]
              if t.get("key") == OW.LIST_IDLE_KEY]
        chk(lambda: pt.get("m") == "MEASURED" and pt["v"] == 2 and "A1" in pt["x"]["said"],
            "ops_watch reads the count with the tickets in the alarm's title field (%s)" % pt)
        chk(lambda: len(tg) == 1 and tg[0]["name"] == "OPS_LANE_HOLDS_STARTABLE_WORK_BESIDE_IDLE_ROOM" and tg[0]["op"] == ">"
            and tg[0]["value"] == 0 and tg[0].get("alarm") is True and "danger" in tg[0].get("why", ""),
            "one alarm with one fixed item id crosses past 0, and its line names its danger (%s)" % tg)
        # the real code: the hold yields, the bundle starts, nothing is told
        told.clear()
        d2 = tempfile.mkdtemp(prefix="ld_idle2_")
        os.environ["RM_LIST_DISPATCH_DIR"] = d2
        rd = LD().tick(dict(cfg), apply=True, fx=dict(fx, facts=lambda st: json.loads(json.dumps(facts))), now=NOW)
        chk(lambda: rd["items"]["A1"]["decision"] == "launched" and not told and (rd.get("idle_room") or {}).get("n") == 0,
            "the real code: the held home starts on the free room and nothing is told (%s)" % rd["items"]["A1"])
        # every room busy: the held ticket is no alarm however long it waits
        os.environ["RM_LIST_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="ld_idle3_")
        busy = dict(facts, load=28.0)
        rds = [LD().tick(dict(cfg), apply=True, fx=dict(fx, facts=lambda st: json.loads(json.dumps(busy))),
                         now=NOW + 600 * k) for k in range(5)]
        chk(lambda: not told and (rds[-1].get("idle_room") or {}).get("n") == 0,
            "Archmagi at its machine line and no host: no free room, no line (%s)" % rds[-1].get("idle_room"))
    finally:
        if prev_dir is None:
            os.environ.pop("RM_LIST_DISPATCH_DIR", None)
        else:
            os.environ["RM_LIST_DISPATCH_DIR"] = prev_dir


def t_idle_room_counts_only_a_host_that_takes_the_ticket():
    """promise idle-room-beside-startable-work-is-told: a host fits a row only when the row's host_no names no reason
    for it. 2026-12-02 10:16 PM PST two kind-bundle tickets (Archmagi only) with Archmagi at its machine line raised the
    alarm for free room on SteveDesktop; a row that a host would take (host_no: None) was not counted."""
    hcfg = dict(CFG, load_line=28, load_per_run=2, machine_load_per_core=2,
                hosts={"SteveDesktop": {"max_live": 2, "min_left_pct": 5}})
    facts = {"load": 28.0, "cores": 14, "hosts": {"SteveDesktop": {"live": 0, "left": 50.0}}, "recent": None}
    kind_row = {"item": "K", "decision": "kind_ready", "why": "ready for a kind bundle"}

    row, _l, _r = run({"K": it(kind_bundle={"kind": "INSTALL", "mod": None})}, cfg=hcfg, hosts=facts["hosts"])
    got = row["K"]
    chk(lambda: got.get("local_only") is True, "a kind-bundle row says that it runs on Archmagi only (%s)" % got)
    held = dict(got, decision="slots_full")
    ir, tell = LD().idle_room(None, [held], [], hcfg, facts, {"K": NOW - 3600}, NOW)
    chk(lambda: ir["n"] == 0 and not tell, "free room on a host that never takes the ticket is no alarm (%s)" % ir)
    takes = dict(kind_row, item="T", decision="bundle_hold", host_no={"SteveDesktop": None})
    ir, tell = LD().idle_room(None, [takes], [], hcfg, facts, {"T": NOW - 3600}, NOW)
    chk(lambda: ir["n"] == 1 and ir["free"] == ["SteveDesktop"] and bool(tell),
        "a ticket that the free host would take is counted (%s)" % ir)


def t_a_gate_held_on_could_not_look_is_told():
    import list_effect as LE
    import probe_result as PR
    import ops_watch as OW
    d = tempfile.mkdtemp(prefix="ld_blind_")
    os.environ["RM_LIST_DISPATCH_DIR"] = d
    spare = dict(CFG, load_line=28, load_per_run=2)
    runs = {"A": {"live": ["u1"], "ended": []}, "B": {"live": ["u2"], "ended": []}}
    cause = "the run record /x/detached/rm-detached-y.json could not be read and it was written 5 s ago"
    blind = {"items": {"A": it(), "B": it(), "C": it()}, "runs": runs, "other_live": 0, "load": 20.0,
             "recent": PR.could_not_look(cause)}
    clear = dict(blind, recent=PR.value(0), load=99.0)      # no room, read: held, but not on a could-not-look
    acts = []
    fx = {"account": lambda: (True, ""), "launch": lambda *a: acts.append("launch") or (0, "", "u"),
          "need": lambda *a: acts.append("need"), "close": lambda *a: acts.append("close") or (0, ""),
          "effect": lambda *a: acts.append("effect") or (0, "")}

    def tick(facts, t):
        return LD().tick(dict(spare), apply=True, fx=dict(fx, facts=lambda st: facts), now=t)
    rd = None
    for k in range(4):
        rd = tick(blind, NOW + 600 * k)
    bh = rd.get("blind_hold") or {}
    chk(lambda: rd["items"]["C"]["decision"] == "slots_full" and bh.get("passes") == 4 and bh.get("held") == 1
        and bh.get("gate") == "list_dispatch slots_full" and "rm-detached-y.json" in str(bh.get("cause")),
        "four ticks held on an unreadable record: the reading counts 4 passes, 1 held item, the gate and the file (%s)" % bh)
    pt = OW.list_gate_blind(NOW + 1800)
    tg = [t for t in json.load(open(str(FIXTURE_ROOT / "Utils/ops_watch_rules.json")))["targets"]
          if t.get("key") == OW.LIST_BLIND_KEY]
    chk(lambda: pt.get("m") == "MEASURED" and pt["v"] == 4 and "rm-detached-y.json" in pt["x"]["said"]
        and "1 item" in pt["x"]["said"] and "list_dispatch slots_full" in pt["x"]["said"],
        "ops_watch reads the streak with the gate, the file and the count in the alarm's title field (%s)" % pt)
    chk(lambda: len(tg) == 1 and tg[0].get("alarm") is True and tg[0]["name"] ==
        "OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK" and tg[0]["op"] == ">" and tg[0]["value"] < pt["v"]
        and tg[0].get("title_field") == "said" and "danger" in tg[0].get("why", ""),
        "one alarm with one fixed item id crosses at 4 passes, and its line names its danger (%s)" % tg)
    chk(lambda: tg and tg[0]["value"] >= 3, "a pass or two held does not cross the line")
    rd = tick(clear, NOW + 2400)
    chk(lambda: rd["blind_hold"]["passes"] == 0 and rd["items"]["C"]["decision"] == "slots_full"
        and OW.list_gate_blind(NOW + 2500)["v"] == 0,
        "room used up, read, is no could-not-look: the streak ends at 0, measured (%s)" % rd["blind_hold"])
    rd = tick(dict(blind, recent=PR.value(0), load=None), NOW + 3000)
    chk(lambda: rd["blind_hold"]["passes"] == 1 and "load average" in rd["blind_hold"]["cause"],
        "a load that could not be read starts a new streak and says so (%s)" % rd["blind_hold"])
    chk(lambda: OW.list_gate_blind(NOW + 3000 + OW.LIST_READING_MAX_AGE_S + 1)["m"] == "UNMEASURED",
        "a stale reading is UNMEASURED, never 0")
    os.environ["RM_LIST_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="ld_none_")
    chk(lambda: OW.list_gate_blind(NOW)["m"] == "UNMEASURED", "no reading is UNMEASURED, never 0")
    chk(lambda: acts == [], "held ticks launched nothing (%s)" % acts)
    os.environ["RM_LIST_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="ld_blind2_")
    rd = None
    for k in range(2):
        rd = LD().tick(dict(spare), apply=True, fx=dict(fx, facts=lambda st: {"items": None}), now=NOW + 600 * k)
    chk(lambda: rd["blind_hold"]["passes"] == 2 and "ledger" in rd["blind_hold"]["cause"],
        "an unreadable ledger is a hold on a could-not-look too (%s)" % rd["blind_hold"])
    rd = LD().tick(dict(spare), apply=True, fx=dict(fx, facts=lambda st: clear), now=NOW + 1300, only=["C"])
    chk(lambda: rd["blind_hold"]["passes"] == 2,
        "a run-now (--only) tick sees part of the lane: it neither ends nor counts the streak (%s)" % rd["blind_hold"])
    rd = LD().tick(dict(spare), apply=True, now=NOW + 1900, fx=dict(
        fx, facts=lambda st: {"items": {"Z": it(verdict="holds", out="x")}, "runs": {}, "other_live": 0},
        close=lambda *a: (LE.LIVE_BLIND, "the check could not be read live")))
    chk(lambda: rd["items"]["Z"]["decision"] == "blind" and rd["blind_hold"]["passes"] == 3,
        "a close that the live check could not decide is a hold on a could-not-look (%s, %s)"
        % (rd["items"]["Z"], rd["blind_hold"]))


def t_a_lane_run_on_a_mod_takes_no_mod_slot():
    import maturation_dispatch as MD
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import maturation_now as MN
    v = MN.run_view({"unit": "u-lane", "item": "X", "status": "running", "at": NOW, "next_act_owner": "list_dispatch"}, NOW)
    chk(lambda: v.get("lane") == "list_dispatch", "a run's view carries the lane that launched it (%s)" % v.get("lane"))
    f = {"FlowWorks": {"live_units": ["u-drive", "u-lane"], "lane_units": ["u-lane"]},
         "Pyrelands": {"live_units": ["u-pyre"], "lane_units": []}, "ExplosiveKnockback": {"live_units": []}}
    chk(lambda: MD.occupancy(f) == 2, "the mod tick's slots count mod runs, not the Workshop Pipeline's (%s)" % MD.occupancy(f))
    chk(lambda: MD.occupancy({"A": {"live_units": MD.UNM, "lane_units": ["u"]}}) is None,
        "an unreadable mod is still an unknown occupancy")
    keep = MD.MN.gather, MD.M.build_facts, MD.M.load
    MD.MN.gather = lambda root, live=True, tick=False: {"mods": [{"name": "FlowWorks", "boxes": {}, "runs": [
        dict(v, unit="u-lane", live=True, end=None), dict(v, unit="u-drive", lane=None, live=True, end=None),
        dict(v, unit="u-old", live=False, end=NOW)]}]}
    MD.M.build_facts = lambda root, mod: {"mod": mod, "stage": "designer"}
    MD.M.load = lambda root, mod: {"stage": "designer"}
    try:
        g = MD.gather(REPO, {"advancing": ["FlowWorks"]})["FlowWorks"]
    finally:
        MD.MN.gather, MD.M.build_facts, MD.M.load = keep
    chk(lambda: g["live_units"] == ["u-lane", "u-drive"] and g["lane_units"] == ["u-lane"],
        "gather: the lane's run is live on the mod, and named as the lane's (%s, %s)" % (g.get("live_units"), g.get("lane_units")))


def t_an_owed_ticket_is_not_the_lanes():
    """RIMMANDRAKE_REMOVE_FILER_GRACE_WINDOW_TICKETS_WAITED_A_DAY: with no wait by time, the kind `owed` (the filer's own
    act) keeps the lane off a ticket by state."""
    import types
    chk(lambda: dec({"A": it(kind="task")}) == ("launch", ["A"]), "control: a task with a failing check launches")
    chk(lambda: dec({"A": it(kind="owed")}) == ("owed", []), "an owed ticket with a failing check: no launch")
    chk(lambda: dec({"A": it(kind="owed", effect=None, verdict=None, shape_due=True, shape_why="filed")})
        == ("owed", []), "an owed ticket with no check: no Shape run")
    chk(lambda: dec({"A": it(kind="owed", verdict="holds", out="ok")}) == ("owed", []),
        "an owed ticket whose check holds: the lane closes nothing")
    chk(lambda: dec({"A": it(kind="owed", effect=None, verdict=None, accept="a/b_accept.py")}) == ("owed", []),
        "an owed ticket with an acceptance script: nothing is adopted")
    rows, launches, _ = run({"A": it(kind="owed")}, systems={"A": "pipeline:test-lane"}, bundles_live={}, join={})
    chk(lambda: not rows["A"].get("bundle") and launches == [], "an owed ticket leads no bundle (%s)" % rows["A"])
    x = lambda **kw: types.SimpleNamespace(**dict({"wait_until": None, "title": "t", "kind": "bug",  # noqa: E731
                                                   "created_at": "2026-11-24T00:00:00Z"}, **kw))
    cands = {"B": x(), "W": x(kind="owed")}
    got = LD().join_candidates(cands, NOW, want={"pipeline:test-lane"}, system=lambda i: "pipeline:test-lane",
                               facts=lambda t: ([], False), lease=lambda t: None, off=lambda i: (None, None),
                               held=lambda i: None, refused=lambda i: None)
    chk(lambda: got == {"B": "pipeline:test-lane"}, "an owed ticket joins no bundle; its twin of kind bug does (%s)" % got)


def t_a_direct_line_ticket_is_not_the_lanes():
    """design/specs/2026-11-23-list-dispatch/boundary.md a-direct-line-ticket-is-not-the-lanes: a ticket the
    Conductor works in his window (kind direct, a DIRECT LINE note, or his own claim) gets no launch, no Shape run and
    no bundle, the same as an owed act. The lane's own run's claim holds nothing of the kind."""
    chk(lambda: dec({"A": it(kind="direct")}) == ("owed", []), "a ticket of kind direct with a failing check: no launch")
    chk(lambda: dec({"A": it(kind="bug", direct="DIRECT LINE: the Conductor works it")}) == ("owed", []),
        "a ticket marked DIRECT LINE: no launch")
    chk(lambda: dec({"A": it(kind="bug", direct="DIRECT LINE: x", effect=None, verdict=None, shape_due=True,
                             shape_why="filed")}) == ("owed", []), "a marked ticket with no check: no Shape run")
    chk(lambda: dec({"A": it(kind="bug", state="doing", window_claim=True)}) == ("owed", []),
        "a ticket the Conductor window claimed, its lease lapsed: no launch")
    chk(lambda: dec({"A": it(kind="direct", direct=None)}) == ("launch", ["A"]),
        "a direct line released (its row carries no mark): the lane may take it")
    chk(lambda: dec({"A": it(kind="bug", state="doing", window_claim=False)}) == ("launch", ["A"]),
        "control: a run's own claim, lease lapsed: the lane may launch")
    rows, launches, _ = run({"A": it(kind="bug", direct="DIRECT LINE: x")}, systems={"A": "pipeline:test-lane"},
                            bundles_live={}, join={})
    chk(lambda: not rows["A"].get("bundle") and launches == [], "a marked ticket leads no bundle (%s)" % rows["A"])
    chk(lambda: dec({"A": it(kind="direct", direct="mine", effect=None, verdict=None)}) == ("owed", []),
        "a line marked mine: never launched")


def t_an_open_direct_line_is_launched_once_by_one_worker():
    """design/specs/2026-11-23-list-dispatch/boundary.md an-open-direct-line-is-launched-once-by-one-worker (the
    owner's card 2026-12-05, "I mark each line"): an open line with no check gets one run with the short brief; once a
    run of it launched, never a second."""
    import contextlib
    from copy import deepcopy
    import list_effect as LE
    import model as LM

    ld, _ids, _cfg, patches = _lag_world()
    iid = "RIMMANDRAKE_TEST_OPEN_DIRECT_LINE"
    filing = {"event": "file", "id": iid, "seat": "BENCH", "for": "BENCH", "kind": "direct",
              "mark": "open", "title": "a known job", "ts": "2026-12-05T10:00:00Z"}
    with tempfile.TemporaryDirectory(prefix="ld_direct_") as directory, contextlib.ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ, RM_DISPATCHER_STATE=directory, RM_WORK_BUNDLE_DIR=directory))
        stack.enter_context(patch.object(LM, "ITEMS", directory))
        stack.enter_context(patch.object(LM, "read", return_value=[filing]))
        stack.enter_context(patch.object(ld, "host_facts", return_value={}))
        for fixture in patches[1:]:
            stack.enter_context(fixture)
        world = LM.replay([filing])
        stack.enter_context(patch.object(LE, "_world", return_value=world))
        # Make the fixture ineligible for ordinary Shape intake so only the open mark admits it.
        shipped = dict(ld._shipped(), shape_from="2026-12-06T00:00:00Z")
        stack.enter_context(patch.object(ld, "_shipped", return_value=shipped))
        facts = ld.gather({}, NOW)
        stack.enter_context(patch.dict(os.environ, RM_LIST_DISPATCH_DIR=directory))
        briefs = []

        def launch(item, model, cap, brief, seat, mod, **kwargs):
            briefs.append(brief)
            return 0, "DETACHED rm-detached-direct-fixture", "rm-detached-direct-fixture"

        fx = {"facts": lambda st: deepcopy(facts), "account": lambda: (True, ""),
              "launch": launch, "need": lambda *a: None, "reap_chore": lambda *a: [],
              "bundle_waits": lambda *a: None}
        first = ld.tick(dict(CFG), apply=True, fx=fx, now=NOW)
        second = ld.tick(dict(CFG), apply=True, fx=fx, now=NOW + 900)
        chk(lambda: first["items"][iid]["decision"] == "launched" and briefs
            and briefs[0].startswith("# Direct line " + iid + "\n")
            and filing["title"] in briefs[0] and "one worker" in briefs[0],
            "the applied tick sends the open line with its short direct brief")
        chk(lambda: len(briefs) == 1 and second["items"][iid]["decision"] == "owed",
            "the next applied tick remembers the launch while the mark is still open (%d launches)" % len(briefs))
    rows, launches = ld.decide(dict(CFG), {"items": {}}, facts, NOW, account=(True, ""))
    chk(lambda: launches == [iid] and any(r["item"] == iid and r.get("kind") == "direct" for r in rows),
        "a ledger filing marked open with no check reaches the direct launch through gather (%s)" % launches)

    rows, launches, _ = run({"A": it(kind="direct", direct="open", effect=None, verdict=None)})
    chk(lambda: launches == ["A"] and rows["A"].get("kind") == "direct",
        "an open line with no check: one short-path launch (%s, %s)" % (launches, rows["A"].get("why")))
    rows, launches, _ = run({"A": it(kind="direct", direct="open", effect=None, verdict=None)},
                            st=att({"at": NOW - 600, "unit": "rm-detached-bench-a-1"}))
    chk(lambda: launches == [] and rows["A"]["decision"] == "owed",
        "an open line whose run launched: no second run (%s: %s)" % (rows["A"]["decision"], rows["A"].get("why")))
    rows, launches, _ = run({"A": it(kind="direct", direct="open", effect=None, verdict=None)},
                            st=att({"at": NOW - 600, "unit": None, "failed": "never started: rc 1"}))
    chk(lambda: launches == ["A"], "control: a launch that never started is no run: the line is offered again")
    rows, launches, _ = run({"A": it(kind="direct", direct="taken", effect=None, verdict=None)})
    chk(lambda: launches == [] and rows["A"]["decision"] == "owed", "a line a run took: never offered again")
    rows, launches, _ = run({"A": it(kind="direct", direct="open", effect=None, verdict=None),
                             "B": it(kind="bug")}, systems={"A": "pipeline:x", "B": "pipeline:x"}, bundles_live={}, join={})
    chk(lambda: not rows["A"].get("bundle") and "A" in launches, "an open line runs alone, in no bundle (%s)" % rows["A"])


def t_a_claimed_item_is_not_the_lanes():
    chk(lambda: dec({"A": it(claimed="BENCH holds a live lease")}) == ("claimed", []), "a claimed item: no launch")
    chk(lambda: dec({"A": it(effect=None, verdict=None, accept="a/b_accept.py", claimed="BENCH holds a live lease")})
        == ("claimed", []), "a claimed item is not adopted")
    chk(lambda: dec({"A": it(claimed="BENCH")}, st=att({"unit": "u1", "failed": None, "next": "x"}),
                    runs={"A": {"live": [], "ended": ["u1"]}}) == ("launch", ["A"]),
        "the lane's own run's lease does not stop its second run")


def t_a_raised_item_goes_first():
    items = {"OLD": it(filed=1.0), "WAITED_ON": it(filed=2.0, blocks_others=True),
             "SECOND": it(filed=9.0, raised=(0, "2026-11-24T17:02:00Z", 0)),
             "FIRST": it(filed=8.0, raised=(0, "2026-11-24T17:01:00Z", 0))}
    chk(lambda: LD().order_ids(items) == ["FIRST", "SECOND", "WAITED_ON", "OLD"],
        "raised items first, in the order they were raised (%s)" % LD().order_ids(items))


def t_oldest_blocking_item_first():
    items = {"NEW": {"filed": 30, "blocks_others": False}, "OLD": {"filed": 10, "blocks_others": False},
             "BLK": {"filed": 20, "blocks_others": True}}
    chk(lambda: LD().order_ids(items) == ["BLK", "OLD", "NEW"], "blocking first, then oldest")


def t_the_run_owns_no_continuation():
    import left_open_continue as LOC
    rec = {"unit": "u1", "item": "A", "result": "success (exit 0)", "at": 1, "next_act_owner": "list_dispatch"}
    got = {"state": "doing", "notes": [{"id": "A", "event": "note", "ts": "2030-01-01T00:00:00Z",
                                        "text": "LEFT OPEN: do the rest"}]}
    p = LOC.plan(rec, got, {}, now=NOW, gates={})
    chk(lambda: p["act"] == "none" and "list_dispatch" in p["why"], "left_open_continue does not continue a lane run")
    import detached_helper as DH
    src = open(DH.__file__, encoding="utf-8").read()
    chk(lambda: "--next-act-owner" in src, "detached_helper launch takes --next-act-owner")
    calls = []
    import list_dispatch
    orig = list_dispatch.subprocess.run

    class R:
        returncode, stdout, stderr = 0, "DETACHED rm-detached-x\n", ""
    list_dispatch.subprocess.run = lambda argv, **k: calls.append(argv) or R()
    try:
        rc, out, unit = list_dispatch.launch("A", "sonnet", 5, "brief", "BENCH", None)
    finally:
        list_dispatch.subprocess.run = orig
    chk(lambda: unit == "rm-detached-x" and "--next-act-owner" in calls[0] and "list_dispatch" in calls[0],
        "the lane's launch passes --next-act-owner list_dispatch")


def t_the_tick_files_nothing():
    src = open(os.path.join(HERE, "list_dispatch.py"), encoding="utf-8").read()
    chk(lambda: '"file"' not in src and '"spawn"' not in src, "the module names no file or spawn verb")
    adopted = []
    fx = {"facts": lambda st: {"items": {"A": it(effect=None, verdict=None, accept="design/x/step9_accept.py")},
                               "runs": {}, "other_live": 0},
          "account": lambda: (True, ""), "launch": lambda *a: (_ for _ in ()).throw(AssertionError("launched")),
          "need": lambda *a: None, "close": lambda *a: (0, ""),
          "effect": lambda iid, check, why: adopted.append((iid, check)) or (0, "PUBLISHED x")}
    rd = LD().tick(dict(CFG), apply=True, fx=fx, now=NOW)
    chk(lambda: adopted == [("A", "cmd:python3 design/x/step9_accept.py")] and rd["items"]["A"]["decision"] == "adopted",
        "an acceptance script in ## verify is attached as the check; nothing is launched that tick")
    chk(lambda: LD().accept_script("## verify\npython3 src/RimMandrake/rimflow/acceptance/step1_outcome_check_accept.py"
                                   "   # exit 0\n", exists=lambda p: True)
        == "src/RimMandrake/rimflow/acceptance/step1_outcome_check_accept.py", "accept_script reads the verify line")
    chk(lambda: LD().accept_script("## spec\npython3 a/b_accept.py\n", exists=lambda p: True) is None,
        "accept_script reads only ## verify and ## criteria")
    chk(lambda: LD().accept_script("## verify\npython3 a/missing_accept.py\n", exists=lambda p: False) is None,
        "a script that does not exist is not adopted")
    os.remove(os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json"))


def t_a_heavy_acceptance_script_is_not_adopted():
    cfg = dict(CFG, max_adopt_check_s=60)
    chk(lambda: dec({"A": it(effect=None, verdict=None, accept="a/b_accept.py", accept_s=None)}, cfg=cfg)
        == ("adopt_too_heavy", []), "a script that outran the bound is not adopted")
    chk(lambda: dec({"A": it(effect=None, verdict=None, accept="a/b_accept.py", accept_s=3.0)}, cfg=cfg)
        == ("adopt", []), "a quick script is adopted")
    import subprocess as SP

    def slow(argv, **k):
        raise SP.TimeoutExpired(argv, k.get("timeout"))
    chk(lambda: not LD().time_script("a/b_accept.py", 60, runner=slow).ok
        and "60" in LD().time_script("a/b_accept.py", 60, runner=slow).cause, "a script past the bound: could not look, why")
    chk(lambda: isinstance(LD().time_script("a/b_accept.py", 60, runner=lambda argv, **k: None).value, float),
        "a script that ends inside the bound reads its seconds")
    st = {"items": {}}
    calls = []
    t = LD().timed_accept("A", "a/b_accept.py", 7, st, 60, runner=lambda argv, **k: calls.append(1))
    t2 = LD().timed_accept("A", "a/b_accept.py", 7, st, 60, runner=lambda argv, **k: calls.append(1))
    chk(lambda: len(calls) == 1 and t == t2, "a script is timed once per item state, not every tick")


def t_a_write_that_stands_unlanded_is_not_a_refusal():
    d = tempfile.mkdtemp(prefix="ld_rc4_")
    os.environ["RM_LIST_DISPATCH_DIR"] = d
    fx = {"facts": lambda st: {"items": {"A": it(verdict="holds"),
                                         "B": it(effect=None, verdict=None, accept="a/b_accept.py", accept_s=1.0)},
                               "runs": {}, "other_live": 0},
          "account": lambda: (True, ""), "launch": lambda *a: (0, "", "u"), "need": lambda *a: None,
          "close": lambda *a: (4, "closed at abc. WRITTEN, NOT PUBLISHED: ./publish exited 2: origin moved"),
          "effect": lambda *a: (4, "outcome check attached. WRITTEN, NOT PUBLISHED: ./publish exited 2")}
    rd = LD().tick(dict(CFG), apply=True, fx=fx, now=NOW)
    st = json.load(open(os.path.join(d, "state.json")))
    chk(lambda: rd["items"]["A"]["decision"] == "closed_by_check" and "close_refused" not in st["items"].get("A", {}),
        "exit 4 on close: the close stands (closed_by_check), not refused")
    chk(lambda: rd["items"]["B"]["decision"] == "adopted" and "adopt_refused" not in st["items"].get("B", {}),
        "exit 4 on attach: the check stands (adopted), not refused")
    chk(lambda: "not landed" in rd["items"]["A"]["why"], "the row says the write is not landed yet")


def t_a_refused_close_a_run_can_repair_gets_one_run():
    """Item RIMMANDRAKE_ROUTE_GUARD_REFUSED_CLOSE_TO_A_RUN_TWO_RANG_TONIGHT: a reopened alarm item whose check holds and
    whose close is refused for a cause that a run can repair (a guard owed, a live line, an owed criterion) reads launch,
    not close_refused; its brief carries the refusal; a live run on it owns the close; once that run ended and the close
    still refuses, the lane rings the Conductor once, quoting the refusal."""
    guard = ("close refused (an owed criterion): close: A has not earned its close at f7c41cab4e: guard this fix died 1 "
             "time(s), so it closes only with a class guard test shown failing on the instance; repair: verify the criterion")
    ref = lambda why, ev=5: {"items": {"A": {"close_refused": {"fp": ["cmd:x", ev], "why": why, "at": NOW - 600}}}}  # noqa: E731
    item = lambda ev=5: {"A": it(effect="cmd:x", verdict="holds", events=ev, out="holds")}  # noqa: E731
    rows, launches, _ = run(item(), st=ref(guard))
    r = rows["A"]
    chk(lambda: r["decision"] == "launch" and launches == ["A"] and r.get("kind") == "close_fix",
        "a guard-owed close refusal reads launch, not close_refused (%s, %s)" % (r.get("decision"), launches))
    chk(lambda: "guard" in (r.get("close_fix") or "") and "refused" in r.get("why", ""),
        "the row carries the refusal and says why it launches")
    brief = LD().brief_text("A", item()["A"], r)
    chk(lambda: "class guard test" in brief and "refused" in brief and "holds" in brief,
        "the run's brief carries the refusal and says the check holds")
    live_line = ("close refused (an operational item needs its live line): close: A needs a live line: it is an "
                 "Operations alarm; repair: close with --live naming what must stay alive")
    d, l2 = dec(item(), st=ref(live_line))
    chk(lambda: d == "launch" and l2 == ["A"], "a live-line refusal goes to a run too (%s)" % d)
    other = "close refused (a cause this tool does not know): something odd"
    d, l3 = dec(item(), st=ref(other))
    chk(lambda: d == "close_refused" and l3 == [], "a refusal of a cause no run is known to repair stays close_refused")
    rows, launches, _ = run(item(ev=7), st=ref(guard, ev=5), runs={"A": {"live": ["u-fix"]}})
    chk(lambda: rows["A"]["decision"] == "live" and launches == [],
        "while a run is live on a refused item it owns the close: no second close (%s)" % rows["A"]["decision"])
    st = ref(guard)
    st["items"]["A"]["attempts"] = [{"at": NOW - 300, "unit": "u-fix", "model": "opus", "cap": 12, "kind": "close_fix",
                                     "failed": None}]
    rows, launches, _ = run(item(), st=st, runs={"A": {"ended": ["u-fix"]}})
    r = rows["A"]
    chk(lambda: r["decision"] == "stopped" and launches == [] and r.get("need") and "guard" in str(r.get("need")),
        "after its close-fix run ended and the close still refuses: one stop that rings the Conductor with the refusal "
        "(%s)" % r.get("decision"))
    st["items"]["A"]["attempts"] = [{"at": NOW - 300, "unit": "u-shape", "model": "opus", "cap": 12, "kind": "shape",
                                     "failed": None}]
    d, l4 = dec(item(), st=st, runs={"A": {"ended": ["u-shape"]}})
    chk(lambda: d == "launch" and l4 == ["A"], "a Shape run that wrote the check is no close-fix run: the fix run still "
        "starts (%s)" % d)


def t_a_dry_tick_writes_nothing():
    d = tempfile.mkdtemp(prefix="ld_dry_")
    os.environ["RM_LIST_DISPATCH_DIR"] = d
    acts = []
    fx = {"facts": lambda st: {"items": {"A": it(), "B": it(verdict="holds"),
                                         "C": it(effect=None, verdict=None, accept="a/b_accept.py")},
                               "runs": {}, "other_live": 0},
          "account": lambda: (True, ""), "launch": lambda *a: acts.append("launch") or (0, "", "u"),
          "need": lambda *a: acts.append("need"), "close": lambda *a: acts.append("close") or (0, ""),
          "effect": lambda *a: acts.append("effect") or (0, "")}
    rd = LD().tick(dict(CFG), apply=False, fx=fx, now=NOW)
    chk(lambda: acts == [] and os.listdir(d) == [] and rd["items"]["A"]["decision"] == "would_launch",
        "a dry tick acts on nothing and writes no state (%s, %s)" % (acts, os.listdir(d)))


def t_a_dry_tick_asks_the_router_to_admit_nothing():
    """promise a-dry-tick-writes-nothing, the router's part: `work_router.py plan --admit` saves the waiting-start
    state, so only an applied tick passes it (seen 2026-12-11: a dry tick rewrote waiting_starts.json)."""
    argvs = []

    def fake_run(argv, **kw):
        argvs.append(argv)
        return type("R", (), {"returncode": 0, "stdout": json.dumps({"rows": []}), "stderr": ""})()
    ld = LD()
    binds = {"router_binds": lambda: True}
    with patch.object(ld.subprocess, "run", fake_run):
        ld._router_plan_run([{"system": "s"}], admit=False)
        ld._router_plan_run([{"system": "s"}], admit=True)
        ld.router_routes({}, bundles=[{"system": "s"}], apply=False)
        ld.router_routes({}, bundles=[{"system": "s"}], apply=True)
        ld.router_reading({}, binds, NOW, apply=False, only=None, bundles=[{"system": "s"}])
        ld.router_reading({}, binds, NOW, apply=True, only=None, bundles=[{"system": "s"}])
        with tempfile.TemporaryDirectory(prefix="ld_dry_router_") as d, \
                patch.dict(os.environ, RM_LIST_DISPATCH_DIR=d):
            fx = {"facts": lambda st: {"items": {"A": it()}, "runs": {}, "other_live": 0},
                  "account": lambda: (True, ""), "router_binds": lambda: True,
                  "gemini_desktop_takes": lambda: {}, "reap_chore": lambda *a: [], "bundle_waits": lambda *a: None,
                  "launch": lambda *a, **k: (0, "DETACHED u1", "u1"), "need": lambda *a: None,
                  "close": lambda *a: (0, ""), "effect": lambda *a: (0, "")}
            ld.tick(dict(CFG), apply=False, fx=fx, now=NOW)
            ld.tick(dict(CFG), apply=True, fx=fx, now=NOW)
    chk(lambda: ["--admit" in a for a in argvs] == [False, True, False, True, False, True, False, True],
        "--admit goes to the router child on an applied tick only (%s)" % [a[2:] for a in argvs])


def t_no_router_child_for_nothing_to_plan():
    """The router child answers an empty bundle list with no rows, and changes nothing when the waiting-start rule is
    off and no unit is frozen: no child then (17.0 s and 320 MB each tick, measured 2026-12-11). A frozen unit, the
    rule on, a non-empty list or a reading that cannot be made keeps the child."""
    runs = []

    def fake_run(argv, **kw):
        runs.append(argv)
        return type("R", (), {"returncode": 0, "stdout": json.dumps({"rows": []}), "stderr": ""})()

    def routes(bundles, idle):
        del runs[:]
        with patch.object(LD().subprocess, "run", fake_run):
            return LD().router_routes({"waiting_idle": idle}, bundles=bundles, apply=True), len(runs)
    chk(lambda: routes([], lambda: True) == (({}, None), 0), "an empty list with nothing waiting starts no child")
    chk(lambda: routes([], lambda: False)[1] == 1, "an empty list with a frozen unit or the rule on keeps the child")
    chk(lambda: routes(None, lambda: True)[1] == 1, "no bundle list at all (the router plans the offers) keeps the child")
    chk(lambda: routes([{"system": "s"}], lambda: True)[1] == 1, "a bundle to plan keeps the child")

    def boom():
        raise OSError("state unreadable")
    chk(lambda: routes([], boom)[1] == 1, "a waiting-start reading that cannot be made keeps the child")
    import waiting_starts as WS
    d = tempfile.mkdtemp(prefix="ld_ws_")
    old = os.environ.get("RM_WAITING_STARTS_STATE")
    os.environ["RM_WAITING_STARTS_STATE"] = os.path.join(d, "waiting_starts.json")
    try:
        with patch.object(WS, "policy", lambda: {"enabled": False}):
            chk(lambda: LD().router_child_idle({}), "the rule off and no state file reads idle")
            WS.save(dict(WS.empty(), frozen={"rm-u": {"unit": "rm-u"}}))
            chk(lambda: not LD().router_child_idle({}), "the rule off with a frozen unit is not idle: the child thaws it")
            with open(os.environ["RM_WAITING_STARTS_STATE"], "w") as f:
                f.write("not json")
            chk(lambda: not LD().router_child_idle({}), "a state that cannot be read is not idle")
        with patch.object(WS, "policy", lambda: {"enabled": True}):
            WS.save(WS.empty())
            chk(lambda: not LD().router_child_idle({}), "the rule on is not idle")
    finally:
        if old is None:
            os.environ.pop("RM_WAITING_STARTS_STATE", None)
        else:
            os.environ["RM_WAITING_STARTS_STATE"] = old


def t_a_switched_off_lane_reads_no_launch_room():
    """A family-wide switch (`pipe off family:list_dispatch`) holds every ticket, so the tick reads no host, no clone
    pool, no Codex room and no account gate (measured 2026-12-11: about 12 s of a 46 s tick, 12 ssh calls). The rows are the same."""
    import types
    import codex_host
    import list_effect as LE
    import probe_result as PR
    calls = []
    cfg = dict(LD().load_cfg(), hosts={"SteveDesktop": {"max_live": 2}},
               codex_lane={"whole_first": True}, machine_load_per_core=1)
    w = types.SimpleNamespace(items={})
    why = "OFF (family:list_dispatch, act ct_1 at 2026-12-10): the order"
    with patch.object(LE, "_world", lambda observe=None: w), \
            patch.object(LD(), "host_facts", lambda *a, **k: calls.append("host") or {"SteveDesktop": {"pool_more": 1}}), \
            patch.object(LD(), "_pool", lambda: calls.append("pool")), patch.object(LD(), "_shipped", lambda: cfg), \
            patch.object(LD(), "load_now", return_value=PR.value(99.0)), \
            patch.object(codex_host, "room", lambda *a, **k: calls.append("codex") or {"ok": True}):
        off = LD().gather({}, NOW, lane_off=why)
        chk(lambda: calls == [], "a gather for an off lane reads no host, no pool and no Codex room (%s)" % calls)
        chk(lambda: set(off["hosts"]) == {"SteveDesktop"} and off["hosts"]["SteveDesktop"]["left"] is None
            and why in off["hosts"]["SteveDesktop"]["left_why"] and why in off["pool"],
            "the unread host and pool say that the lane is off, and carry no room (%s)" % off["hosts"])
        on = LD().gather({}, NOW)
        chk(lambda: calls == ["host", "codex"] and "pool" not in on, "a gather for a lane that is on reads the hosts "
            "and Codex room, and leaves the pool to the first row that needs it (%s)" % calls)
        on["pool_fn"]()
        chk(lambda: calls == ["host", "codex", "pool"] and LD().pool_of(on) is None, "the pool is read when asked (%s)" % calls)
    seen = {}

    def fake_gather(st, now, **kw):
        seen.update(kw)
        return {"items": {"A": it()}, "runs": {}, "other_live": 0}
    d = tempfile.mkdtemp(prefix="ld_off_")
    os.environ["RM_LIST_DISPATCH_DIR"] = d
    gate_calls = []
    with patch.object(LD(), "gather", fake_gather), patch.object(LD(), "account_gate",
                                                                   lambda: gate_calls.append(1) or (True, "")):
        rd = LD().tick(dict(CFG), apply=False, fx={"lane_off": lambda: why}, now=NOW)
        chk(lambda: seen.get("lane_off") == why and gate_calls == [] and rd["account"][0] is False
            and "switched off" in rd["account"][1], "an off lane asks the account gate nothing (%s, %s)" % (seen, gate_calls))
        seen.clear()
        LD().tick(dict(CFG), apply=False, fx={"lane_off": lambda: None}, now=NOW)
        chk(lambda: seen.get("lane_off") is None and gate_calls == [1], "a lane that is on asks the gate (%s)" % gate_calls)
        gate_calls[:] = []
        seen.clear()
        LD().tick(dict(CFG), apply=False, fx={"lane_off": lambda: why}, now=NOW, only=["A"])
        chk(lambda: seen.get("lane_off") is None and gate_calls == [1],
            "a run-now is the Conductor's act: it reads every gate (%s)" % gate_calls)
    with patch("control.blocked", lambda spec, *a, **k: why if spec.get("family") == "list_dispatch" else None):
        chk(lambda: LD().lane_off({}) == why, "lane_off reads the family switch")
    with patch("control.blocked", lambda spec, *a, **k: why if spec.get("family") == "detached" else None):
        chk(lambda: LD().lane_off({}) == why, "lane_off reads the detached family switch")
    with patch("control.blocked", lambda spec, *a, **k: (_ for _ in ()).throw(OSError("store"))):
        chk(lambda: LD().lane_off({}) is None, "a store that cannot be read is no reading of off")


def t_a_host_row_asks_the_host_for_its_account_only():
    """host_facts read run_host.read_facts for one field: 7 ssh calls (echo up, claude, account, push route, launcher,
    free disk) to use `account` (2.7 s of a tick, 2026-12-11). It asks `read_account`: the one call of the account."""
    import run_host
    import probe_result as PR
    import account_usage as AU
    ssh = []
    hc = {"hosts": {"SteveDesktop": {"max_live": 6}}}
    with patch.object(run_host, "live_units", return_value=1), \
            patch.object(LD(), "pool_room", return_value=PR.value({"more": 1, "why": None})), \
            patch.object(LD(), "host_load", return_value=PR.value({"load": 1.0, "cores": 8})), \
            patch.object(run_host, "host_gate", return_value=(True, "ok")), \
            patch.object(run_host, "read_facts", side_effect=AssertionError("read_facts is the 7-call reader")), \
            patch.object(run_host, "read_account", side_effect=lambda h, runner=None: (ssh.append(h) or "steven")), \
            patch.object(AU, "read_now", return_value={"accounts": {"steven": {"week": 1}}}), \
            patch.object(AU, "week_left_for", return_value=(61.0, "ok")):
        row = LD().host_facts(hc, {"SteveDesktop": 1})["SteveDesktop"]
    chk(lambda: ssh == ["SteveDesktop"] and row.get("account") == "steven" and row.get("left") == 61.0,
        "the host row asks for the account once and reads the week left (%s, %s)" % (ssh, row))
    with patch.object(run_host, "live_units", return_value=1), \
            patch.object(LD(), "pool_room", return_value=PR.value({"more": 1, "why": None})), \
            patch.object(LD(), "host_load", return_value=PR.value({"load": 1.0, "cores": 8})), \
            patch.object(run_host, "host_gate", return_value=(True, "ok")), \
            patch.object(run_host, "read_account", return_value=None):
        unread = LD().host_facts(hc, {"SteveDesktop": 1})["SteveDesktop"]
    chk(lambda: unread.get("account") is None and unread.get("left") is None
        and "could not be read" in str(unread.get("left_why")),
        "an unreadable host login leaves account and left None with left_why (%s)" % unread)
    with patch.object(run_host, "door", lambda h: "fake-door"), \
            patch.dict("sys.modules", {}):
        import account_live as AL
        calls = []
        with patch.object(AL, "read", lambda target=None, run=None, **k: calls.append(target) or
                          PR.value({"live": "steven", "accounts": []})), \
                patch.object(AL, "name_of", lambda r: r.value["live"]):
            got = run_host.read_account("SteveDesktop", runner=lambda *a, **k: None)
        chk(lambda: got == "steven" and calls == ["fake-door"], "read_account reads `live` over the host's door (%s)" % calls)
    chk(lambda: run_host.read_account("NoSuchHost") is None, "a host with no door has no account")


def t_the_clone_pool_is_read_when_a_row_would_take_an_archmagi_slot():
    """gather leaves the pool as `pool_fn`; decide asks it at the first row that reaches the pool gate, once, and a
    tick whose rows stop earlier never walks the pool (9 `find` walks, 1.1 s, 2026-12-11). `_pool` reads cached sizes."""
    import scratch_clone as SC
    asked = []
    pool_fn = LD().once(lambda: asked.append(1) or "pool full: 9 clones, cap 9")
    base = {"items": {"A": it(), "B": it()}, "runs": {}, "other_live": 0, "pool_fn": pool_fn}
    # rows that stop before the pool gate: the ticket is off
    off = {"items": {"A": it(off="pipe off item:A"), "B": it(off="pipe off item:B")}, "runs": {}, "other_live": 0,
           "pool_fn": LD().once(lambda: asked.append(1) or "pool full")}
    rows, launches = LD().decide(dict(CFG), {}, off, NOW, (True, ""))
    chk(lambda: asked == [] and [r["decision"] for r in rows] == ["off", "off"],
        "rows that read off ask no pool (%s, %s)" % (asked, [r["decision"] for r in rows]))
    rows, launches = LD().decide(dict(CFG), {}, base, NOW, (True, ""))
    chk(lambda: asked == [1] and {r["decision"] for r in rows} == {"pool_full"} and not launches,
        "a row that would take an Archmagi slot asks the pool once; its refusal is the row (%s, %s)" % (asked, rows))
    chk(lambda: LD().pool_of({"pool": None, "pool_fn": pool_fn}) is None and LD().pool_of({}) is None,
        "a given `pool` wins over the lazy one; none given is no refusal")
    seen = {}
    real = SC.pool_reading

    def reading(**k):
        seen.update(k)
        return real(**k)
    with patch.object(SC, "pool_reading", reading), patch.object(SC, "pool_admit", lambda dest, r=None: None):
        LD()._pool()
    chk(lambda: seen.get("cached_sizes") is True and seen.get("risk") is False,
        "_pool reads the pool with cached sizes and no git (%s)" % seen)


def t_one_git_read_primes_every_readiness_time():
    """promise one-git-read-primes-every-readiness-time: the test is selftest_pipe_off_end.py's (the git repo it builds is
    that file's), run here by name so this page's promise has its test."""
    import selftest_pipe_off_end as SP
    try:
        SP.t_one_git_read_primes_every_readiness_time()
    except AssertionError as e:
        chk(lambda: False, "one git read primes every readiness time: %s" % e)
    else:
        chk(lambda: True, "one git read primes every readiness time, each equal to the one asked alone")


def t_the_handoff_journal_is_parsed_once_a_tick():
    """The ticket lane read handoffs.jsonl 5 times a tick (1,618 lines, 2.4 MB, 2026-12-11). Inside a tick scope the
    journal is parsed once while it keeps its size and time; a record written in the tick is read at once."""
    import handoff_record as HR
    import tick_scope as TS
    d = tempfile.mkdtemp(prefix="ld_hand_")
    path = os.path.join(d, "handoffs.jsonl")
    with open(path, "w") as f:
        f.write(json.dumps({"ev": "record", "key": "k1"}) + "\n")
    parsed = []
    real = HR._read_events
    with patch.object(HR, "_read_events", lambda p: parsed.append(p) or real(p)):
        with TS.scope():
            a, b, c = HR.read_events(path), HR.read_events(path), HR.read_events(path)
            with open(path, "a") as f:
                f.write(json.dumps({"ev": "record", "key": "k2"}) + "\n")
            e = HR.read_events(path)
        chk(lambda: a is b is c and len(parsed) == 2 and len(e) == 2 and len(a) == 1,
            "in a scope the journal is parsed once and again when it grew (%d parses)" % len(parsed))
        del parsed[:]
        HR.read_events(path), HR.read_events(path)
        chk(lambda: len(parsed) == 2, "outside a scope nothing is kept (%d parses)" % len(parsed))


def t_a_state_file_holds_no_empty_ticket_entry():
    """An applied tick wrote an empty entry for each row it only looked at (1,297 of 2,532 held nothing, 2026-12-11).
    The entries that hold something stay, and the file still reads."""
    d = tempfile.mkdtemp(prefix="ld_empty_")
    os.environ["RM_LIST_DISPATCH_DIR"] = d
    base = {"items": {"A": it(off="pipe off item:A"), "B": it(off="pipe off item:B"), "C": it()}, "runs": {},
            "other_live": 0}
    fx = {"facts": lambda st: json.loads(json.dumps(base)), "account": lambda: (True, ""),
          "launch": lambda *a, **k: (0, "DETACHED u1", "u1"), "need": lambda *a: None, "close": lambda *a: (0, ""),
          "effect": lambda *a: (0, ""), "reap_chore": lambda st, now, fx: [], "bundle_waits": lambda *a: None}
    with patch.object(LD(), "old_step", lambda *a, **k: {}):
        import codex_lane as CL
        with patch.object(CL, "step", lambda cfg, st, facts, now, fx, apply, account: (facts, [])):
            rd = LD().tick(dict(CFG), True, fx=fx, now=NOW)
    st = json.load(open(os.path.join(d, "state.json")))
    chk(lambda: set(st["items"]) == {"C"} and st["items"]["C"].get("attempts") and rd["items"]["A"]["decision"] == "off",
        "the state holds the launched ticket's entry and no empty one (%s)" % list(st["items"]))


def t_the_tick_reads_the_ledger_once():
    """One tick parses each ledger file once and folds it once (a tick read the whole ledger 10 times: the World, the
    visit-first waits, the ended runs, the cited bundles, the onboarding facts, four maturation scans and the router
    child's own read; measured 2026-12-11). The router child is handed the World that the tick folded."""
    import maturation_dispatch as MD
    import model
    import tick_scope as TS
    import selftest_tick_reads as STR
    import work_router as WR
    lines, _ = STR.fixture_events()
    lines = {k: [x for x in v if x.startswith("{")] for k, v in lines.items()}
    with tempfile.TemporaryDirectory() as root:
        base = STR.write_ledger(root, lines)
        was, calls = model.EVENTS, {"one": 0, "fold": 0}
        real_one, real_fold = model._read_one, model._replay_fresh

        def one(p):
            calls["one"] += 1
            return real_one(p)

        def fold(*a):
            calls["fold"] += 1
            return real_fold(*a)
        model.EVENTS = os.path.join(base, "events.jsonl")
        model._read_one, model._replay_fresh = one, fold
        d = tempfile.mkdtemp(prefix="ld_once_")
        os.environ["RM_LIST_DISPATCH_DIR"] = d
        state_was = os.environ.get("RM_LEDGER_STATE")
        os.environ["RM_LEDGER_STATE"] = "off"   # the tick's own reads, not the machine's kept state (main() shares it)
        try:
            n_files = len(model.ledger_files())
            fx = {"lane_off": lambda: "OFF (family:list_dispatch)"}
            rd = LD().tick(dict(CFG), apply=False, fx=fx, now=NOW)
            chk(lambda: calls["one"] == n_files and calls["fold"] == 1,
                "a tick parses each of the %d ledger files once and folds once (%s)" % (n_files, calls))
            with TS.scope():
                model.replay(model.read(), observe=lambda ev, w, ok: None)
                calls.update(one=0, fold=0)
                chk(lambda: model.replay(model.read()) is model.replay_clone() and calls["fold"] == 0,
                    "a fold made for an observer is the World that every later reader of the tick is given")
                path = LD()._world_for_child()
                child_env_paths = []
                child_worlds = []

                def fake_child(argv, **kw):
                    wp = (kw.get("env") or {}).get(LD().ROUTER_WORLD_ENV)
                    child_env_paths.append(wp)
                    if wp and os.path.isfile(wp):
                        with patch.dict(os.environ, {LD().ROUTER_WORLD_ENV: wp}):
                            child_worlds.append(WR.given_world())
                    return type("R", (), {"returncode": 0, "stdout": json.dumps({"rows": []}), "stderr": ""})()

                with patch.object(LD().subprocess, "run", fake_child):
                    LD()._router_plan_run([{"system": "s"}], admit=False)
            chk(lambda: child_env_paths and child_env_paths[0] and not os.path.exists(child_env_paths[0])
                and child_worlds and child_worlds[0] is not None
                and {k: (v.state, v.title) for k, v in child_worlds[0].items.items()}
                == {k: (v.state, v.title) for k, v in model.replay_clone().items.items()},
                "the router child receives RM_ROUTER_WORLD_PICKLE with the folded World and the tick removes the file after")
            kept_seen = []
            with patch.object(MD, "sdir", return_value=d), \
                    patch.object(LD(), "_tick", lambda *a, **k: kept_seen.append(TS.kept_dir()) or {}):
                LD().tick(dict(CFG), apply=False, now=NOW)
                LD().tick(dict(CFG), apply=True, now=NOW)
            chk(lambda: kept_seen == [None, os.path.join(d, "kept")],
                "a dry tick keeps nothing across ticks; an applied tick keeps the index in Dispatcher kept (%s)" % kept_seen)
            chk(lambda: path and os.path.isfile(path), "a tick scope hands the router child a file of its World")
            os.environ[LD().ROUTER_WORLD_ENV] = path
            try:
                got = WR.given_world()
            finally:
                del os.environ[LD().ROUTER_WORLD_ENV]
            chk(lambda: got is not None and {k: (v.state, v.title) for k, v in got.items.items()}
                == {k: (v.state, v.title) for k, v in model.replay_clone().items.items()},
                "the router child loads the World that the tick folded, item for item")
            with open(path, "wb") as f:
                f.write(b"not a pickle")
            os.environ[LD().ROUTER_WORLD_ENV] = path
            try:
                chk(lambda: WR.given_world() is None, "a World file that cannot be read is no World: the child reads")
            finally:
                del os.environ[LD().ROUTER_WORLD_ENV]
            os.remove(path)
            chk(lambda: LD()._world_for_child() is None, "outside a tick scope no World is handed on")
        finally:
            model._read_one, model._replay_fresh = real_one, real_fold
            model.EVENTS = was
            if state_was is None:
                os.environ.pop("RM_LEDGER_STATE", None)
            else:
                os.environ["RM_LEDGER_STATE"] = state_was
    chk(lambda: set(rd["items"]) <= {"-onboard"}, "the fixture ledger gives no ticket row (%s)" % list(rd["items"]))


def t_only_narrows_the_items_never_the_gates():
    base = {"items": {"A": it(), "B": it()}, "runs": {}, "other_live": 0}
    fx = {"facts": lambda st: json.loads(json.dumps(base)), "account": lambda: (True, "")}
    rd = LD().tick(dict(CFG), apply=False, fx=fx, now=NOW, only=["B", "GONE"])
    chk(lambda: set(rd["items"]) == {"B", "GONE"} and rd["items"]["B"]["decision"] == "would_launch"
        and rd["items"]["GONE"]["decision"] == "not_found", "--only works only the named items; an unknown one says so")
    fx2 = {"facts": lambda st: json.loads(json.dumps(base)), "account": lambda: (False, "drain")}
    rd2 = LD().tick(dict(CFG), apply=False, fx=fx2, now=NOW, only=["B"])
    chk(lambda: rd2["items"]["B"]["decision"] == "account_hold", "--only still passes every gate")
    ordered = LD().tick(dict(CFG, max_live=1), apply=False, fx=fx, now=NOW, only=["B", "A"])
    chk(lambda: ordered["items"]["B"]["decision"] == "would_launch"
        and ordered["items"]["A"]["decision"] == "slots_full",
        "--only B A gives B the first slot (%s)" % ordered["items"])


def t_a_run_now_tick_keeps_the_whole_lane_reading():
    """promise a-run-now-tick-keeps-the-whole-lane-reading: an applied --only tick merges its rows into the last full
    reading (its time, its other rows) and names itself under run_now; with no full reading before it, it writes a
    reading marked partial. Item RIMMANDRAKE_KEEP_LANE_RECORD_ONLY_TICK_READ_ALL_CLEAR (2026-11-29 4:03 AM PST: a run-now
    tick left 5 rows in reading.json, and repairs_told read "repairs complete" while 9 pipeline runs were live)."""
    d = tempfile.mkdtemp(prefix="ld_runnow_")
    old_dir = os.environ.get("RM_LIST_DISPATCH_DIR")
    os.environ["RM_LIST_DISPATCH_DIR"] = d
    try:
        base = {"items": {"P": it(home="pipeline:lane"), "B": it(home="pipeline:lane")}, "runs": {}, "other_live": 0}
        fx = {"facts": lambda st: json.loads(json.dumps(base)), "account": lambda: (True, ""),
              "launch": lambda *a, **k: (0, "DETACHED u1", "u1"), "need": lambda *a: None,
              "close": lambda *a: (0, ""), "effect": lambda *a: (0, ""), "reap_chore": lambda st, now, fx: [],
              "bundle_waits": lambda *a: None}
        with patch.object(LD(), "old_step", lambda *a, **k: {}):
            import codex_lane as CL
            with patch.object(CL, "step", lambda cfg, st, facts, now, fx, apply, account: (facts, [])):
                # a run-now with no full reading before it: the reading says it is partial
                LD().tick(dict(CFG), True, fx=fx, now=NOW - 100, only=["B"])
                first = json.load(open(os.path.join(d, "reading.json")))
                full = LD().tick(dict(CFG), True, fx=fx, now=NOW)
                base["items"]["B"] = it(home="pipeline:lane", off="pipe off item:B")
                LD().tick(dict(CFG), True, fx=fx, now=NOW + 60, only=["B", "GONE"])
        on_disk = json.load(open(os.path.join(d, "reading.json")))
    finally:
        if old_dir is None:
            os.environ.pop("RM_LIST_DISPATCH_DIR", None)
        else:
            os.environ["RM_LIST_DISPATCH_DIR"] = old_dir
    chk(lambda: first.get("partial") is True and set(first["items"]) == {"B"},
        "a run-now tick with no full reading before it writes a reading marked partial (%s)" % first.get("partial"))
    chk(lambda: on_disk["items"].get("P") == full["items"]["P"],
        "after a run-now tick the full tick's unselected P row is preserved")
    chk(lambda: full["items"]["B"]["decision"] != "off" and on_disk["items"]["B"]["decision"] == "off",
        "the run-now tick replaces B's old row with its new off decision (%s -> %s)"
        % (full["items"]["B"]["decision"], on_disk["items"]["B"]["decision"]))
    chk(lambda: on_disk["at"] == NOW and not on_disk.get("partial") and "GONE" not in on_disk["items"],
        "the merged reading keeps the full tick's time and takes no not_found row (at %s, partial %s)"
        % (on_disk.get("at"), on_disk.get("partial")))
    chk(lambda: (on_disk.get("run_now") or {}).get("items") == ["B", "GONE"]
        and (on_disk.get("run_now") or {}).get("at") == NOW + 60, "the reading names the run-now tick (%s)"
        % on_disk.get("run_now"))
    from collections import Counter
    expected_counts = dict(Counter(row["decision"] for row in on_disk["items"].values()))
    chk(lambda: on_disk["counts"] == expected_counts,
        "the merged counts match each decision (%s, expected %s)" % (on_disk["counts"], expected_counts))
    # the reader that told him "repairs complete": over this reading, the live pipeline ticket P still counts
    sys.path.insert(0, os.path.join(REPO, "design", "specs", "2026-11-28-pipeline-repairs-told"))
    import types
    import repairs_told as RT
    done = types.SimpleNamespace(state="done", kind="task", home=None, title="t")
    items = {t: done for t in RT.REPAIR_TICKETS}
    items.update(P=types.SimpleNamespace(state="doing", kind="task", home={"home": "pipeline:lane"}, title="t"),
                 B=types.SimpleNamespace(state="doing", kind="task", home={"home": "pipeline:lane"}, title="t"))
    ok, line = RT.repairs(items, on_disk, NOW + 120)
    chk(lambda: ok is False and "P " in line, "repairs_told over the reading after a run-now tick does not read "
        "complete while P is live (%s: %s)" % (ok, line))
    ok2, _l = RT.repairs(items, first, NOW - 50)
    chk(lambda: ok2 is None, "repairs_told reads a partial reading as could not look (%s)" % ok2)


def t_a_mod_ticket_is_not_the_list_pipelines():
    """A ticket whose home is mod:<folder>, or whose repo paths all lie in one mod's folder, is not offered, launched,
    checked or fed to Codex; its status line names the mod's Maturation Pipeline run. A pipeline ticket that names a
    mod only as its example stays. A home that cannot be read launches nothing and says could not look."""
    import list_effect as LE
    import list_home as LH
    import list_pipeline as LP
    import model as LM
    import mod_work as MW
    mods = {"HugeThings", "FlowWorks"}
    # the tick's stage of a mod ticket with a live run is Work, as list_pipeline.stage_of says over the ledger
    mwi = it(mod_work={"mod": "FlowWorks", "why": "home mod:FlowWorks"})
    rows, _l, _ = run({"A": mwi}, runs={"A": {"live": ["u1"], "ended": []}})
    chk(lambda: rows["A"]["decision"] == "mod_work" and LD().row_stage(mwi, rows["A"], NOW) == "work",
        "a mod ticket with a live run reads stage work on the tick, as on the page (%s)"
        % LD().row_stage(mwi, rows["A"], NOW))
    rows, _l, _ = run({"A": mwi})
    chk(lambda: LD().row_stage(mwi, rows["A"], NOW) == "waiting", "a mod ticket with no live run reads stage waiting")
    of = MW.of
    home = {"home": "mod:HugeThings", "group": "g", "flag": "LOOKS CURRENT"}
    chk(lambda: of({"home": home, "title": "keep the warned edge"}, mods)["mod"] == "HugeThings", "a home mod:X: X's work")
    chk(lambda: of({"title": "crash in src/RimMandrake/HugeThings/Source/Titan.cs"}, mods)["mod"] == "HugeThings",
        "no home, every path inside src/**/HugeThings/: HugeThings' work")
    chk(lambda: of({"title": "t"}, mods, "see design/concepts/FlowWorks/version/bars.md")["mod"] == "FlowWorks",
        "no home, a prose path inside design/concepts/FlowWorks/: FlowWorks' work")
    ex = of({"title": "list_dispatch launches HugeThings twice",
             "effect": "cmd:python3 src/RimMandrake/rimflow/selftest_list_dispatch.py"}, mods,
            "for example src/RimMandrake/HugeThings/About/About.xml")
    chk(lambda: ex["mod"] is None and not ex["unreadable"], "a pipeline ticket that names a mod as its example stays")
    chk(lambda: of({"title": "HugeThings titans rot"}, mods)["mod"] is None, "a mod named by a word only stays")
    chk(lambda: of({"title": "src/RimMandrake/HugeThings/a src/RimMandrake/FlowWorks/b"}, mods)["mod"] is None,
        "paths in two mods: not one mod's work")
    chk(lambda: of({"home": dict(home, home="pipeline:list"), "title": "src/RimMandrake/HugeThings/a"}, mods)["mod"]
        is None, "a home pipeline:<part> stays, whatever its paths")
    chk(lambda: all(of({"home": h, "title": "t"}, mods)["unreadable"] for h in ("mod:HugeThings", {"home": None}, {})),
        "a home that is not a {home: <kind>:<name>} record: could not look")
    chk(lambda: of({"title": "t"}, mods, None)["unreadable"], "prose that could not be read: could not look")
    pipeline = {"id": "PIPELINE_PROSE", "home": {"home": "pipeline:list-dispatch"}, "title": "repair the lane"}
    with patch("builtins.open", side_effect=PermissionError("read denied")):
        mw_pipeline_blind = MW.reading(pipeline, mods, HERE)
    chk(lambda: mw_pipeline_blind["mod"] is None
        and "PermissionError" in (mw_pipeline_blind["unreadable"] or "")
        and "PIPELINE_PROSE.md" in mw_pipeline_blind["unreadable"],
        "an explicit pipeline home with unreadable prose keeps the read failure")
    # the tick: no check, no launch; the row names the mod's run
    mw_mod, mw_ex = of({"home": home}, mods), ex
    mw_blind = of({"home": "x"}, mods)
    rows, launches, _ = run({"A": it(mod_work=mw_mod), "B": it(mod_work=mw_ex), "C": it(mod_work=mw_blind)})
    chk(lambda: rows["A"]["decision"] == "mod_work" and "Maturation Pipeline run of HugeThings" in rows["A"]["why"]
        and "A" not in launches, "decide: a mod ticket reads mod_work, names the mod's run, launches nothing (%s)"
        % rows["A"])
    chk(lambda: rows["B"]["decision"] == "launch" and "B" in launches, "decide: the pipeline example is launched")
    chk(lambda: rows["C"]["decision"] == "blind" and "could not look" in rows["C"]["why"] and "C" not in launches,
        "decide: an unreadable home is blind, could not look, no launch")
    rows2, _l, _ = run({"A": it(mod_work=mw_mod, effect=None, verdict=None, accept="x_accept.py")})
    chk(lambda: rows2["A"]["decision"] == "mod_work", "decide: a mod ticket's acceptance script is not adopted")
    # the status line on the page: one stage function
    st_mod = LP.stage_of(LP.facts({"state": "ready", "effect": "cmd:false"}, mod_work=mw_mod, now=NOW), NOW)
    st_bl = LP.stage_of(LP.facts({"state": "ready", "effect": "cmd:false"}, mod_work=mw_blind, now=NOW), NOW)
    st_ex = LP.stage_of(LP.facts({"state": "ready", "effect": "cmd:false"}, lane_row={"decision": "launch", "why": "w"},
                                 lane_at=NOW, mod_work=mw_ex, now=NOW), NOW)
    chk(lambda: st_mod["stage"] == "waiting" and "Maturation Pipeline run of HugeThings" in st_mod["why"],
        "stage_of: waits for the Maturation Pipeline run of the mod (%s)" % st_mod)
    chk(lambda: st_bl["stage"] == "unmeasured" and "could not look" in st_bl["why"], "stage_of: could not look (%s)" % st_bl)
    chk(lambda: st_ex["stage"] == "ready", "stage_of: the pipeline example stays ready (%s)" % st_ex)
    # the gather of a real tick: the mod ticket's check is not run
    ids = ["RIMMANDRAKE_TEST_MODWORK_" + c for c in "ABC"]
    evs = [{"id": iid, "event": "file", "for": "BENCH", "seat": "BENCH", "kind": "task", "title": t, "effect": "cmd:false",
            "ts": "2026-11-22T00:00:00Z"} for iid, t in zip(ids, ("keep the warned edge",
                                                                    "fix src/RimMandrake/HugeThings/Source/T.cs",
                                                                    "list_dispatch.py names HugeThings as an example"))]
    evs.append(dict(home, id=ids[0], event="home", seat="BENCH", ts="2026-11-22T00:01:00Z"))
    world = LM.replay(evs)
    ran = []
    ld = LD()
    with tempfile.TemporaryDirectory(prefix="ld_mw_") as d, patch.dict(os.environ, RM_DISPATCHER_STATE=d,
                                                                         RM_CONTROL_MOD_FOLDERS="HugeThings,FlowWorks",
                                                                         RM_CONTROL_MODS="FlowWorks"), \
            patch.object(LE, "_world", return_value=world), patch.object(ld, "_off", return_value=(None, None)), \
            patch.object(ld, "_paused", return_value=None), patch.object(ld, "_held", return_value=None), \
            patch.object(ld, "_pool", return_value=None), patch.object(ld, "_clone_exists", return_value=False), \
            patch.object(LE, "run", lambda eff, root: ran.append(eff) or ("fails", "red")):
        rd = ld.tick(dict(CFG), apply=False, fx={"account": lambda: (True, "")}, now=NOW)["items"]
        chk(lambda: [rd[i]["decision"] for i in ids] == ["mod_work", "mod_work", "would_launch"] and len(ran) == 1,
            "the tick: home and path tickets read mod_work and their checks never run; the example would launch (%s, %d "
            "checks run)" % ([rd.get(i, {}).get("decision") for i in ids], len(ran)))
        # the Codex feed: list_home offer hands out only the example; a broken home is not offered
        world.items[ids[2]].home, keep = "garbled", world.items[ids[2]].home
        o = LH.offer(world.items, ids, MW.mods())
        world.items[ids[2]].home = keep
        o2 = LH.offer(world.items, ids, MW.mods())
    chk(lambda: o2["offer"] == [ids[2]] and o2["mods"] == {"HugeThings": ids[:2]} and not o2["blind"],
        "list_home offer: only the pipeline ticket is offered; the two are counted under HugeThings (%s)" % o2)
    chk(lambda: o["offer"] == [] and list(o["blind"]) == [ids[2]], "list_home offer: an unreadable home is not offered")


def t_a_title_only_mod_hold_blocks_workshop_and_codex_dispatch():
    import contextlib
    import codex_lane as CL
    import detached_helper as DH
    import list_effect as LE
    import model as LM
    import start_check as SC
    import whole_jobs as WJ
    import work_bundle as WB

    iid = "SLIME_SCENE_FIXTURE"
    mod = "GelatinousSlime"
    mods = {mod, "Stillsand"}
    title = "GelatinousSlime (held): script the small scenes with Stillsand"
    effect = "cmd:python3 src/RimMandrake/rimflow/acceptance/oversized_scenes_accept.py GelatinousSlime"
    hold = "HELD BY OWNER: GelatinousSlime"
    fixture = {"id": iid, "title": title, "effect": effect}
    world = LM.replay([dict(fixture, event="file", seat="BENCH", kind="task", needs="offline",
                            ts="2026-11-22T00:00:00Z", **{"for": "BENCH"})])
    ld, _, cfg, patches = _lag_world()
    cfg = dict(cfg, codex_lane={"enabled": True}, hosts={})

    def run_many(effects, *args, **kwargs):
        return {e: ("fails", "red") for e in effects}, {}

    with tempfile.TemporaryDirectory(prefix="ld_title_hold_") as directory, contextlib.ExitStack() as stack:
        for p in patches[1:]:
            stack.enter_context(p)
        stack.enter_context(patch.dict(os.environ, RM_DISPATCHER_STATE=directory,
                                       RM_CONTROL_MOD_FOLDERS="GelatinousSlime,Stillsand",
                                       RM_CONTROL_MODS="GelatinousSlime,Stillsand"))
        stack.enter_context(patch.object(LM, "ITEMS", directory))
        stack.enter_context(patch.object(LE, "_world", return_value=world))
        stack.enter_context(patch.object(ld, "_held", side_effect=lambda name: hold if name == mod else None))
        stack.enter_context(patch.object(ld, "host_facts", return_value={}))
        for home in (None, {"home": "unplaced"}):
            chk(lambda: ld.held_work(dict(fixture, home=home), mods, directory) == hold,
                "shared acceptance check with home %r: the title supplies the hold target" % home)
        for heading in ("GelatinousSlime:", "GelatinousSlime (held, locked):"):
            chk(lambda: ld.held_work(dict(fixture, title=heading + " script the small scenes"),
                                     mods, directory) == hold, "%s supplies the mod heading" % heading)
        # The heading's mod holds a title that also mentions another mod (the launch under `pipe off
        # UtilityCreatures` of RIMMANDRAKE_SHOW_UTILITYCREATURES_SCENE_REPAIRS_BOTH_WAYS_LIVE, 2026-12-08)
        chk(lambda: ld.held_work(dict(fixture, title="GelatinousSlime: script scenes with Stillsand"),
                                 mods, directory) == hold, "the heading's mod holds a title that also names Stillsand")
        for changes in ({"home": {"home": "pipeline:list-dispatch"}},
                        {"title": "Stillsand: script scenes with GelatinousSlime"},
                        {"title": "When the hold on GelatinousSlime lifts: repair the art router"},
                        {"title": "Script scenes in OtherGelatinousSlime"}):
            chk(lambda: ld.held_work(dict(fixture, **changes), mods, directory) is None,
                "the title adds no hold for %r" % changes)
        chk(lambda: ld.held_work(dict(fixture, home={"home": "pipeline:list-dispatch"},
                                      effect="file:src/RimMandrake/GelatinousSlime/validation.py"),
                                 mods, directory) == hold, "a mod path still supplies hold evidence")
        facts = ld.gather({}, NOW, run_many=run_many)
        stack.enter_context(patch.object(SC, "read_items", return_value=world.items))
        stack.enter_context(patch.object(DH, "item_held", return_value=False))
        stack.enter_context(patch.object(WB, "all_bundles", return_value={}))
        hand = CL.hand_facts(iid, NOW)

    rows, launches = ld.decide(cfg, {}, facts, NOW)
    row = next(r for r in rows if r["item"] == iid)
    chk(lambda: row["decision"] == "held" and row["why"] == hold and not launches,
        "Workshop reports the owner hold and starts no work (%s)" % row["decision"])
    chk(lambda: WJ.refusal(hand, iid, "codex", NOW) == hold,
        "the hand Codex admission reads the owner hold from the same ledger item")
    out = CL.plan(cfg, {}, facts, NOW, (True, "room"), (True, "share"), (True, "account"), lambda unit: False)
    chk(lambda: not out["send"], "a failing verdict cannot send held work to Codex (%s)" % out["send"])
    built = {"items": {iid: {"state": "built"}}}
    out = CL.plan(cfg, built, facts, NOW, (True, "room"), (True, "share"), (True, "account"), lambda unit: False)
    chk(lambda: not out["land"] and built["items"][iid]["state"] == "built",
        "a Codex result already built waits under the same hold (%s)" % out["land"])


def t_a_lane_run_holds_its_mod_only_on_its_files():
    import subprocess
    import time
    import maturation_dispatch as MD
    git = lambda d, *a: subprocess.run(["git", "-C", d] + list(a), capture_output=True, text=True, check=True)  # noqa: E731
    with tempfile.TemporaryDirectory() as td:
        origin, clone = os.path.join(td, "o.git"), os.path.join(td, "c")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True)
        subprocess.run(["git", "clone", "-q", origin, clone], check=True, capture_output=True)
        for k, v in (("user.email", "t@t"), ("user.name", "t")):
            git(clone, "config", k, v)
        os.makedirs(os.path.join(clone, "src", "RimMandrake", "rimflow"))
        os.makedirs(os.path.join(clone, "src", "RimMandrake", "FlowWorks", "northstar"))
        os.makedirs(os.path.join(clone, "design", "concepts", "FlowWorks"))
        open(os.path.join(clone, "README"), "w").write("x\n")
        git(clone, "add", "README")
        git(clone, "commit", "-qm", "base")
        git(clone, "push", "-q", "origin", "HEAD:main")
        rec = {"clone": clone, "item": "RIMMANDRAKE_X_FLOWWORKS_Y", "at": time.time() - 60}
        on = lambda: (lambda a: a.value if a.ok else a.kind)(MD.lane_on_mod_files("u", "FlowWorks", record=lambda u: rec))  # noqa: E731
        chk(lambda: on() is False, "a lane run with no change is beside its mod, not on it (%s)" % on())
        p = os.path.join(clone, "src", "RimMandrake", "rimflow", "tick.py")
        open(p, "w").write("x\n")
        git(clone, "add", p)
        git(clone, "commit", "-qm", "RIMMANDRAKE_X_FLOWWORKS_Y: pipeline code")
        git(clone, "push", "-q", "origin", "HEAD:main")
        chk(lambda: on() is False, "a lane run on pipeline code only is not on its mod's files (%s)" % on())
        q = os.path.join(clone, "src", "RimMandrake", "FlowWorks", "northstar", "p.py")
        open(q, "w").write("x\n")
        chk(lambda: on() is True, "an untracked file in the mod's folder holds the mod (%s)" % on())
        git(clone, "add", q)
        git(clone, "commit", "-qm", "unnamed local commit")
        chk(lambda: on() is True, "a local commit on the mod's files holds the mod (%s)" % on())
        git(clone, "push", "-q", "origin", "HEAD:main")
        git(clone, "fetch", "-q")
        chk(lambda: on() is False, "a pushed commit that names no item is not this run's (%s)" % on())
        c = os.path.join(clone, "design", "concepts", "FlowWorks", "polish.md")
        open(c, "w").write("x\n")
        git(clone, "add", c)
        git(clone, "commit", "-qm", "RIMMANDRAKE_X_FLOWWORKS_Y: polish line")
        git(clone, "push", "-q", "origin", "HEAD:main")
        git(clone, "fetch", "-q")
        chk(lambda: on() is True, "a published commit that names its item, in the concept folder, holds the mod (%s)" % on())
        chk(lambda: MD.lane_on_mod_files("u", "Pyrelands", record=lambda u: rec).value is False,
            "another mod's files do not hold this mod")
        chk(lambda: MD.lane_on_mod_files("u", "FlowWorks", record=lambda u: None).kind == "could_not_look",
            "no record reads could-not-look (held)")
        chk(lambda: MD.lane_on_mod_files("u", "FlowWorks", record=lambda u: dict(rec, clone=os.path.join(td, "gone")))
            .kind == "could_not_look", "a missing clone reads could-not-look (held)")
        bad = lambda *a, **k: subprocess.CompletedProcess(a, 128, "", "fatal")  # noqa: E731
        chk(lambda: MD.lane_on_mod_files("u", "FlowWorks", record=lambda u: rec, run=bad).kind == "could_not_look",
            "a git error reads could-not-look (held)")
    # gather: a lane run beside its mod is not live on it; one held or unreadable stays live
    import maturation_now as MN
    v = MN.run_view({"unit": "u-lane", "item": "X", "status": "running", "at": NOW, "next_act_owner": "list_dispatch"}, NOW)
    keep = MD.MN.gather, MD.M.build_facts, MD.M.load, MD.lane_on_mod_files
    MD.MN.gather = lambda root, live=True, tick=False: {"mods": [{"name": "FlowWorks", "boxes": {}, "runs": [
        dict(v, unit="u-beside", live=True, end=None), dict(v, unit="u-on", live=True, end=None),
        dict(v, unit="u-blind", live=True, end=None), dict(v, unit="u-drive", lane=None, live=True, end=None)]}]}
    MD.M.build_facts = lambda root, mod: {"mod": mod, "stage": "designer"}
    MD.M.load = lambda root, mod: {"stage": "designer"}
    import probe_result as PR
    seen = {"u-beside": PR.value(False), "u-on": PR.value(True)}
    MD.lane_on_mod_files = lambda u, m: seen[u] if u in seen else PR.could_not_look("unread")
    try:
        g = MD.gather(REPO, {"advancing": ["FlowWorks"]})["FlowWorks"]
    finally:
        MD.MN.gather, MD.M.build_facts, MD.M.load, MD.lane_on_mod_files = keep
    chk(lambda: g["live_units"] == ["u-on", "u-blind", "u-drive"] and g["lane_beside"] == ["u-beside"]
        and g["lane_units"] == ["u-on", "u-blind"],
        "gather: only a lane run on the mod's files, or unreadable, is live on it (%s, %s, %s)"
        % (g.get("live_units"), g.get("lane_units"), g.get("lane_beside")))


def t_each_limit_names_its_danger():
    c = LD().load_cfg(FIXTURE_ROOT / "rimflow/list_dispatch.json")
    nums = [k for k, v in c.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and not k.startswith("_")]
    chk(lambda: nums and all(str(c.get("_%s_doc" % k) or "").strip() for k in nums),
        "every numeric setting has its _doc (%s)" % ", ".join(k for k in nums if not c.get("_%s_doc" % k)))


def t_blocked_idle_window_open_is_due():
    """The age line (P-5 of the retired Producer, revived by the Conductor 2026-11-25; table
    design/RimMandrake/retired_v3_role_duties_2026-11-23.md): a block idle past block_idle_days whose `needs` window
    opened block_window_min times or more since the item's last own event is due for Shape. Measured 2026-11-24: 30
    items blocked past 3 days, 18 of them with a window that had opened since, and no program looked at one."""
    import model as LM
    L = LD()
    cfg = dict(CFG, block_idle_days=3, block_window_min=2)
    day = 86400.0

    def ts(t):
        import datetime as dt
        return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def world(needs, block_at, opens, verb="game", state="UP", block=True, extra=(), kind="external"):
        n = [0]

        def ev(t, **k):
            n[0] += 1
            return dict({"seat": "BENCH", "ts": ts(t), "tsn": n[0]}, **k)
        evs = [ev(block_at - 60, event="file", id="LD_AGE_LINE_ITEM_ONE", title="t", kind="task", needs=needs,
                  **{"for": "BENCH"})]
        if block:
            evs.append(ev(block_at, event="block", id="LD_AGE_LINE_ITEM_ONE", reason="needs a live game", kind=kind,
                          **({"lift_at": ts(NOW + 30 * day)} if kind == "time" else {})))
        evs += [ev(t, event="bridge", state="released") if verb == "bridge" else
                dict(ev(t, event="game", state=state), seat="OWNER") for t in opens]     # only OWNER stamps the game
        evs += [ev(t, **k) for t, k in extra]
        evs.sort(key=lambda e: e["ts"])
        op = L.Openings()
        w = LM.replay(evs, observe=op.observe)
        return L.block_age(w.items["LD_AGE_LINE_ITEM_ONE"], op, NOW, cfg)

    old = NOW - 5 * day
    due, why = world("game-up", old, [old + day, old + 2 * day])
    chk(lambda: due and "2" in why and "5.0 d" in why and "unblock" in why and "--home mod:" in why,
        "a block idle 5 days whose game came UP twice since: due; the why names both, the repair, and the mod's home "
        "(an old mod ticket that mod_work.of misses: LONGSHADE_BEDAZZLE_MECHANICS_1, 2026-11-25) (%s)" % why)
    chk(lambda: world("bridge", old, [old + day, old + 2 * day], verb="bridge")[0],
        "needs bridge: two bridge releases since open its window")
    chk(lambda: not world("game-up", NOW - 2 * day, [NOW - day, NOW - 3600])[0],
        "idle 2 days: not due yet, however often the window opened")
    chk(lambda: not world("game-up", old, [old + day])[0], "the window opened once: not due")
    chk(lambda: not world("game-up", old, [old - 3 * day, old - 2 * day])[0],
        "openings before its last own event do not count")
    note = (old + 4 * day, {"event": "note", "id": "LD_AGE_LINE_ITEM_ONE", "text": "still blocked: checked"})
    chk(lambda: not world("game-up", old, [old + day, old + 2 * day], extra=[note])[0],
        "a later event of its own restarts the idle clock")
    chk(lambda: not world("game-up", old, [old + day, old + 2 * day], state="DOWN")[0], "a game DOWN opens nothing")
    for needs in ("offline", "deploy", "harvest", "owner", None):
        chk(lambda needs=needs: not world(needs, old, [old + day, old + 2 * day])[0],
            "needs %s: no ledger event opens that window, so the age line never fires" % needs)
    chk(lambda: not world("game-up", old, [old + day, old + 2 * day], block=False)[0], "an item with no block")
    for kind in ("owner", "time"):      # his word, or its own date, lifts it: a game window is never its lift event
        chk(lambda kind=kind: not world("game-up", old, [old + day, old + 2 * day], kind=kind)[0],
            "a block of kind %s never goes stale by its needs window (the faction-work park of 2026-11-26)" % kind)
    stale = "its block (needs a live game) idle 5.0 d; the game came UP 2 times since"
    r, l, _ = run({"A": it(blocked=True, effect=None, verdict=None, shape_due=True, shape_why=stale, block_stale=stale)})
    chk(lambda: r["A"]["decision"] == "launch" and l == ["A"] and r["A"].get("stale_block") == stale,
        "a stale block on an item with no check: one Work run, whose why is the age line (%s)" % r["A"])
    r, l, _ = run({"A": it(blocked=True, block_stale=stale)})
    chk(lambda: r["A"]["decision"] == "launch" and l == ["A"] and r["A"].get("stale_block") == stale,
        "a stale block on an item whose check fails: one Work run, and the row carries the age line (%s)" % r["A"])
    b = L.brief_text("A", it(blocked=True, block_stale=stale), {"run_n": 1, "stale_block": stale})
    chk(lambda: stale in b and "unblock" in b, "the Work brief names the stale block and how to lift it")
    chk(lambda: "stale block" not in L.brief_text("A", it(), {"run_n": 1}).lower(), "a plain Work brief names no block")
    chk(lambda: dec({"A": it(blocked=True)}) == ("blocked", []), "a block that is not stale still reads blocked")
    chk(lambda: dec({"A": it(blocked=True, block_stale=stale, held="held by the owner")})[0] == "held",
        "every later gate still stops a stale block (held)")
    # gather: an item already due for Shape by itself (filed after shape_from, past its grace) whose block is stale.
    # Before the age line its block held it; now it launches, so its Shape why must still name the block.
    import contextlib
    import list_effect as LE
    ld, _ids, _cfg, pats = _lag_world()
    iid = "LD_AGE_LINE_ITEM_ONE"
    base = NOW - 5 * day
    evs = [{"seat": "BENCH", "ts": ts(base - 60), "tsn": 1, "event": "file", "id": iid, "title": "t", "kind": "task",
            "needs": "game-up", "for": "BENCH"},
           {"seat": "BENCH", "ts": ts(base), "tsn": 2, "event": "block", "id": iid, "reason": "needs a live game",
            "kind": "external"}] + [{"seat": "OWNER", "ts": ts(base + k * day), "tsn": 2 + k, "event": "game",
                                     "state": "UP"} for k in (1, 2)]
    with tempfile.TemporaryDirectory(prefix="ld_age_") as d, patch.dict(os.environ, RM_DISPATCHER_STATE=d), \
            contextlib.ExitStack() as es:
        for p in pats[1:]:
            es.enter_context(p)
        es.enter_context(patch.object(LE, "_world", lambda observe=None: LM.replay(evs, observe=observe)))
        g = ld.gather({}, NOW, load_lag_s=90)["items"][iid]
    chk(lambda: g["shape_due"] and g["block_stale"] and "unblock" in (g["shape_why"] or ""),
        "an item already due for Shape whose block is stale: its Shape why still names the block and `rimflow "
        "unblock` (got due=%s, why=%s)" % (g["shape_due"], g["shape_why"]))


def t_a_shaped_old_item_gets_its_second_look():
    """RIMMANDRAKE_PREPARE_LANE_ROWS_THAT_WAIT_FOR_CONDUCTOR_SIXTEEN_OPEN: an old item that a Shape split gave its check is a
    lane item. On 2026-11-27 two such items (shaped 2026-11-26 by a work bundle) read `reshape` and were told to run
    `rimflow shape <ID> --enter`, which refuses an item that carries a check: no program and no hand could move them.
    An old item with a check from `file --effect` and no split stays out (a date never launches old work)."""
    import contextlib
    import list_effect as LE
    import datetime as _dt
    import model as LM
    ld, _ids, _cfg, pats = _lag_world()
    sh, fe = "LD_SHAPED_OLD_ITEM_SECOND_LOOK", "LD_FILED_EFFECT_OLD_ITEM_NO_LOOK"
    part = {"name": "p", "effect": "cmd:false", "fooled_by": "nothing", "route": None}
    evs = [{"seat": "BENCH", "ts": "2026-10-01T00:00:00Z", "tsn": 1, "event": "file", "id": sh, "title": "t",
            "kind": "task", "for": "BENCH"},
           {"seat": "BENCH", "ts": _dt.datetime.fromtimestamp(NOW - 86400, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "tsn": 2, "event": "shape", "id": sh, "parts": [part],
            "check": "cmd:false"},
           {"seat": "BENCH", "ts": "2026-10-01T00:00:00Z", "tsn": 3, "event": "file", "id": fe, "title": "t",
            "kind": "task", "for": "BENCH", "effect": "cmd:false"}]
    with tempfile.TemporaryDirectory(prefix="ld_look_") as d, patch.dict(os.environ, RM_DISPATCHER_STATE=d), \
            contextlib.ExitStack() as es:
        for p in pats[1:]:
            es.enter_context(p)
        es.enter_context(patch.object(LE, "_world", lambda observe=None: LM.replay(evs, observe=observe)))
        g = ld.gather({"shape_from": "2026-11-20T00:00:00Z"}, NOW, load_lag_s=90)["items"]
    chk(lambda: g[sh]["second_look"] is True, "an old item with a Shape split is a lane item: one second look (%s)"
        % g[sh].get("second_look"))
    chk(lambda: g[fe]["second_look"] is False, "an old item with a filed check, never named or split: no look (%s)"
        % g[fe].get("second_look"))


def t_a_lead_takes_the_ready_tickets_of_its_home():
    """RIMMANDRAKE_BUNDLE_LIST_TICKETS_BY_HOME_TEN_OF_TWELVE_HELD_ONE: an open ticket with no check (no lane row) of the
    lead's home joins the lead's bundle when it is ready; one that waits, is blocked, held, off, leased or refused stays
    out, and so does one whose system has no lead."""
    import types
    L = LD()
    x = lambda **kw: types.SimpleNamespace(**dict({"wait_until": None, "title": "t", "kind": "bug",  # noqa: E731
                                                   "created_at": "2026-11-24T00:00:00Z"}, **kw))
    # the owner's age filter (2026-11-25, work_bundle.age_refusal): a joiner has no check, so only a newer ticket with a
    # recorded failure joins; an old one (O) and a newer one with no recorded failure (N) stay out
    cands = {"B": x(), "C": x(wait_until="2099-01-01T00:00:00Z"), "D": x(), "E": x(), "F": x(), "G": x(), "H": x(),
             "I": x(), "J": x(), "K": x(wait_until="not a date"), "R": x(), "P": x(wait_until="2000-01-01T00:00:00Z"),
             "O": x(created_at="2026-10-01T00:00:00Z"), "N": x(kind="task")}
    sysmap = dict({i: "pipeline:test-lane" for i in cands}, I="pipeline:docs", J="item:J")
    got = L.join_candidates(cands, NOW, want={"pipeline:test-lane", "item:J"}, system=sysmap.get,
                            facts=lambda t: ([], True) if t is cands["E"] else (["Z"], False) if t is cands["G"] else ([], False),
                            lease=lambda t: "live" if t is cands["H"] else None,
                            off=lambda i: ("off by pipe", None) if i == "F" else (None, None),
                            held=lambda i: "HELD BY OWNER" if i == "D" else None,
                            refused=lambda i: "REFUSED BY BUNDLE: not this system" if i == "R" else None)
    chk(lambda: got == {"B": "pipeline:test-lane", "P": "pipeline:test-lane"},
        "join_candidates: a ready ticket and one whose wait passed join; a waiting, held, blocked, off, waiting-on, "
        "leased, refused, unreadable-date, no-lead, item:, old or unvetted ticket stays out (%s)" % got)
    items = {"A": it()}
    rows, launches, _ = run(items, systems={"A": "pipeline:test-lane"}, bundles_live={}, join={"B": "pipeline:test-lane"})
    chk(lambda: rows["A"].get("bundle", {}).get("members") == ["A", "B"] and launches == ["A"],
        "decide: one bundle of the home, with its ready ticket that has no check (%s, %s)"
        % (rows["A"].get("bundle"), launches))
    rows, launches, _ = run({}, systems={}, bundles_live={}, join={"B": "pipeline:test-lane"})
    chk(lambda: launches == [], "decide: a home with no ticket whose check fails launches nothing")

def t_each_row_says_since_when_it_took_its_decision():
    """conductor_stops reads the age of a stop from `since` (RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX)."""
    p = os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")
    st = att({"unit": "u1", "failed": None, "next": None})
    mw = it(mod_work={"mod": "GSS", "why": "its home is mod:GSS", "unreadable": None}, wait_until=NOW + 86400)
    items = {"A": it(), "M": mw}
    fx = {"facts": lambda s: {"items": items, "runs": {"A": {"live": [], "ended": ["u1"]}}, "other_live": 0},
          "account": lambda: (True, ""), "launch": lambda *a: (0, "", "u9"), "need": lambda *a: None,
          "close": lambda *a: (0, ""), "effect": lambda *a: (0, "")}
    json.dump(st, open(p, "w"))
    r1 = LD().tick(dict(CFG), apply=True, fx=fx, now=NOW)
    r2 = LD().tick(dict(CFG), apply=True, fx=fx, now=NOW + 900)
    chk(lambda: r1["items"]["A"]["decision"] == "stopped" and r2["items"]["A"].get("since") == NOW,
        "a row keeps the time it first took its decision (%s)" % r2["items"]["A"].get("since"))
    chk(lambda: r2["items"]["M"].get("mod") == "GSS" and r2["items"]["M"].get("wait_until") == NOW + 86400,
        "a mod_work row names its mod and its own dated wait")
    items["A"] = it(state="done")
    r3 = LD().tick(dict(CFG), apply=True, fx=fx, now=NOW + 1800)
    chk(lambda: r3["items"]["A"].get("since") == NOW + 1800, "a new decision restarts since")
    d = LD().tick(dict(CFG), apply=False, fx=fx, now=NOW + 2700)
    chk(lambda: d["items"]["M"].get("since") == NOW, "a dry tick reads since and writes nothing")
    os.remove(p)


def t_a_block_with_no_end_ages_whatever_its_needs():
    """block_end names what lifts a block; a block with none, idle block_idle_days, is stale whatever its needs, on an
    open route (the Conductor, 2026-11-26, design/specs/2026-11-26-testless-tickets/conductor_decisions.md question 2)."""
    import types
    import model as LM
    L = LD()
    day = 86400.0
    cfg = dict(CFG, block_idle_days=3, block_window_min=2, onboard_classes={"pipeline": "on", "game": "off", "mod": "on"},
               no_home_shape_from="2027-06-01T08:00:00Z")

    def b(kind=None, needs="offline", reason="r", lift=None):
        return types.SimpleNamespace(id="LD_ENDLESS", blocked=True, blocked_kind=kind, blocked_reason=reason,
                                     blocked_lift_at=lift, needs=needs)
    for x, has in ((b("owner"), True), (b("time", lift="2027-01-01"), True), (b("external"), True),
                   (b("live", needs="game-up"), True), (b(None), False), (b(""), False), (b("other"), False),
                   (b("item"), False), (b("judge"), False), (b("time"), False), (b("external", reason=None), False),
                   (b("live", needs="offline"), False)):
        chk(lambda x=x, has=has: bool(L.block_end(x)) == has,
            "block_end: kind %r needs %s lift %s reason %s -> %s" % (x.blocked_kind, x.needs, x.blocked_lift_at,
                                                                     x.blocked_reason, "an end" if has else "no end"))

    def ts(t):
        import datetime as dt
        return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def age(block_at, kind=None, needs="offline", system="pipeline:bridge", now=NOW, extra=()):
        evs = [{"seat": "BENCH", "ts": ts(block_at - 60), "tsn": 1, "event": "file", "id": "LD_ENDLESS", "title": "t",
                "kind": "task", "needs": needs, "for": "BENCH"},
               dict({"seat": "BENCH", "ts": ts(block_at), "tsn": 2, "event": "block", "id": "LD_ENDLESS",
                     "reason": "waits for something"}, **({"kind": kind} if kind else {}))]
        evs += [dict({"seat": "BENCH", "ts": ts(t), "tsn": 3 + n}, **k) for n, (t, k) in enumerate(extra)]
        op = L.Openings()
        w = LM.replay(evs, observe=op.observe)
        return L.block_age(w.items["LD_ENDLESS"], op, now, cfg, system=system)
    old = NOW - 5 * day
    due, why = age(old)
    chk(lambda: due and "no end" in why and "--kind" in why and "unblock" in why and "drop" in why,
        "no kind, needs offline, idle 5 d: due; the why asks to drop a stale ticket, type or lift the block (%s)" % why)
    for needs in ("offline", "deploy", "harvest", "owner", "bridge", "game-up"):
        chk(lambda needs=needs: age(old, needs=needs)[0], "needs %s: a block with no end ages all the same" % needs)
    chk(lambda: age(old, kind="other")[0], "kind other: no end, due (the ledger refuses a time block with no date)")
    chk(lambda: not age(NOW - 2 * day)[0], "idle 2 days: not due yet")
    note = (old + 4 * day, {"event": "note", "id": "LD_ENDLESS", "text": "still blocked"})
    chk(lambda: not age(old, extra=[note])[0], "a later event of its own restarts the idle clock")
    chk(lambda: not age(old, kind="owner")[0], "a block of kind owner never ages: his act lifts it")
    off, why_off = age(old, system="game:flight")
    chk(lambda: not off and "off" in why_off, "its home class is off: it waits for its class (%s)" % why_off)
    # the crossing of the two age rules: a block with no end decides before the needs window, so a window that opened
    # often enough does not take a ticket of an off class past its block
    ups = [(old + k * day, {"event": "game", "state": "UP"}) for k in (1, 2)]
    cross, why_x = age(old, needs="game-up", system="game:flight", extra=ups)
    chk(lambda: not cross and "off" in why_x and "no end" in why_x,
        "no kind, needs game-up, the window opened twice, idle 5 d, an off class: the no-end rule decides, and it "
        "waits for its class (%s)" % why_x)
    m, why_m = age(old, system="mod:FlowWorks")
    chk(lambda: not m and "mod_members" in why_m, "one mod's ticket: its mod's bundle settles it (%s)" % why_m)
    early, why_e = age(old, system="item:LD_ENDLESS")
    chk(lambda: not early and "2027-06-01" in why_e, "no home, before no_home_shape_from: waits for that date (%s)" % why_e)
    chk(lambda: age(L._epoch_of("2027-06-02T00:00:00Z") - 5 * day, system="cause:P",
                    now=L._epoch_of("2027-06-02T00:00:00Z"))[0], "no home, after that date: due")


def t_old_no_home_tickets_are_placed_then_named_for_shape():
    """The applied full tick writes the rule homes, then names for Shape at most no_home_shape_per_day in 24 h of the
    old tickets no rule places, oldest first, from no_home_shape_from (the Conductor, 2026-11-26, question 1)."""
    L = LD()
    frm = NOW - 86400
    cfg = dict(CFG, no_home_shape_from=frm, no_home_shape_per_day=2)
    cands = {"C3": 30.0, "C1": 10.0, "C2": 20.0}
    got, why = L.no_home_names(cands, cfg, {}, NOW)
    chk(lambda: got == ["C1", "C2"], "two a day, oldest first (%s: %s)" % (got, why))
    got, _ = L.no_home_names(cands, cfg, {"X": NOW - 3600}, NOW)
    chk(lambda: got == ["C1"], "a name in the last 24 h counts against the pace (%s)" % got)
    got, _ = L.no_home_names(cands, cfg, {"X": NOW - 90000, "Y": NOW - 90000}, NOW)
    chk(lambda: got == ["C1", "C2"], "names older than 24 h do not count (%s)" % got)
    got, why = L.no_home_names(cands, dict(cfg, no_home_shape_from=NOW + 60), {}, NOW)
    chk(lambda: got == [] and "from" in why, "before no_home_shape_from: none (%s)" % why)
    got, why = L.no_home_names(cands, dict(cfg, no_home_shape_from=None), {}, NOW)
    chk(lambda: got == [], "no date set: none (%s)" % why)
    import types

    def x(iid, **k):
        d = dict(id=iid, state="proposed", effect=None, shape=None, shape_named=None, created_at="2026-11-01T00:00:00Z",
                 home=None, title="t", wait_until=None, blocked=False, lease=None, owner=None)
        d.update(k)
        return types.SimpleNamespace(**d)
    items = {"OK": x("OK"), "OLDER": x("OLDER", created_at="2026-10-01T00:00:00Z"), "NAMED": x("NAMED", shape_named="2026-11-20T00:00:00Z"),
             "NEW": x("NEW", created_at="2026-11-25T00:00:00Z"), "TESTED": x("TESTED", effect="cmd:false"),
             "MOD": x("MOD"), "PARKED": x("PARKED"), "OFF": x("OFF"), "HELD": x("HELD"), "LEASED": x("LEASED"),
             "PLACED": x("PLACED"), "HOMED": x("HOMED"), "SHUT": x("SHUT", state="done")}
    c = L.no_home_cands(items, {"shape_from": "2026-11-23T14:00:00Z"},
                        system=lambda i: "pipeline:bridge" if i == "HOMED" else "mod:FlowWorks" if i == "MOD" else "item:%s" % i,
                        parked=lambda i: i == "PARKED", off=lambda i: "off" if i == "OFF" else None,
                        held=lambda i: "held" if i == "HELD" else None, leased=lambda i: i == "LEASED",
                        placed={"PLACED"})
    chk(lambda: sorted(c) == ["OK", "OLDER"] and c["OLDER"] < c["OK"],
        "the candidates: open, no test, never named, old, no home, no rule home, not parked, off, held or leased (%s)" % c)
    d = tempfile.mkdtemp(prefix="ld_nohome_")
    os.environ["RM_LIST_DISPATCH_DIR"] = d
    acts = []
    base = {"items": {}, "runs": {}, "other_live": 0,
            "old": {"homes": [("H1", {"home": "pipeline:bridge", "group": "by-rule-cause", "flag": "CANNOT TELL",
                                      "reason": "by rule"})], "cands": dict(cands)}}
    fx = {"facts": lambda st: json.loads(json.dumps(base)), "account": lambda: (True, ""),
          "home": lambda rows: acts.append(("home", [r[0] for r in rows])) or (0, "home: 1 written"),
          "name": lambda iid, why: acts.append(("name", iid)) or (0, "")}
    rd = L.tick(dict(cfg), apply=False, fx=fx, now=NOW)
    chk(lambda: acts == [] and "would" in json.dumps(rd.get("old")), "a dry tick writes no home and names none (%s)" % rd.get("old"))
    L.tick(dict(cfg), apply=True, fx=fx, now=NOW, only=["C1"])
    chk(lambda: acts == [], "a run-now tick writes no home and names none (%s)" % acts)
    rd = L.tick(dict(cfg), apply=True, fx=fx, now=NOW)
    chk(lambda: acts == [("home", ["H1"]), ("name", "C1"), ("name", "C2")] and rd["old"]["named"] == ["C1", "C2"],
        "an applied tick writes the homes, then names two, oldest first (%s, %s)" % (acts, rd.get("old")))
    st = json.load(open(os.path.join(d, "state.json")))
    chk(lambda: sorted(st.get("no_home_named") or {}) == ["C1", "C2"], "the names are kept in the state")
    del acts[:]
    L.tick(dict(cfg), apply=True, fx=fx, now=NOW + 60)
    chk(lambda: ("name", "C3") not in acts, "the next tick inside 24 h names none past the pace (%s)" % acts)
    base["old"] = {"could_not_look": "the ledger could not be read"}
    del acts[:]
    rd = L.tick(dict(cfg), apply=True, fx=fx, now=NOW + 120)
    chk(lambda: acts == [] and "could not look" in json.dumps(rd.get("old")), "could not look: nothing written, and said")
def t_a_judge_route_launches_one_fresh_judge_run():
    """A part routed to a judge: the old-work filter first, then one fresh judge run (owner by card 2026-11-26, "Ticket
    lane starts it (Recommended)"; RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX part 2). Before it, a judge route
    read `routed` and nothing ever launched (10 tickets at the 3:13 PM PST tick)."""
    jr = {"who": "judge", "ask": "rule design/x.md against design/RimMandrake/art_judge_brief.md", "resumes": "a KEEP"}
    off = {"stale": None, "live": False}
    for name, base in (("no check", it(effect=None, verdict=None, route=jr, judge=off)),
                       ("a failing check", it(route=jr, judge=off))):
        rows, launches, _ = run({"A": base})
        r = rows["A"]
        chk(lambda: r["decision"] == "judge" and launches == ["A"] and r.get("model") == "opus"
            and r.get("kind") == "judge", "a judge route with %s launches one opus judge run (%s: %s)"
            % (name, r["decision"], r.get("why")))
    rows, launches, _ = run({"A": it(effect=None, verdict=None, route=dict(jr, who="owner"))})
    chk(lambda: rows["A"]["decision"] == "routed" and launches == [], "an owner route still launches nothing")
    stale = dict(off, stale="every path the ask names is gone now: design/x.md")
    rows, launches, _ = run({"A": it(effect=None, verdict=None, route=jr, judge=stale)})
    chk(lambda: rows["A"]["decision"] == "stopped" and launches == [] and "stale" in rows["A"]["why"]
        and rows["A"].get("need"), "a stale judge ask is not launched and goes to the Conductor (%s)" % rows["A"].get("why"))
    live = {"stale": None, "live": True}
    held = [{"game": "ArchBig", "state": "HELD", "line": "ArchBig: HELD by BENCH"},
            {"game": "ArchSmall", "state": "HIS_HOLD", "line": "ArchSmall: HIS HOLD"}]
    rows, launches, _ = run({"A": it(effect=None, verdict=None, route=jr, judge=live)}, games=held)
    chk(lambda: rows["A"]["decision"] == "judge_waits_game" and launches == [] and "ArchBig: HELD" in rows["A"]["why"],
        "a judge that needs captures waits with the reason when no game is free (%s)" % rows["A"].get("why"))
    rows, launches, _ = run({"A": it(effect=None, verdict=None, route=jr, judge=live)}, games=None)
    chk(lambda: rows["A"]["decision"] == "blind" and launches == [], "games that could not be read launch no live judge")
    cnl = LD().PR_could_not_look("the lock folder is gone")
    rows, launches, _ = run({"A": it(effect=None, verdict=None, route=jr, judge=live)}, games=cnl)
    chk(lambda: rows["A"]["decision"] == "blind" and "the lock folder is gone" in rows["A"]["why"] and launches == [],
        "a could-not-look reading of the games names its cause (%s)" % rows["A"].get("why"))
    free = [dict(held[0], state="FREE", line="ArchBig: FREE"), held[1]]
    hcfg = dict(CFG, hosts={"SteveDesktop": {"max_live": 2, "min_left_pct": 5}})
    room = {"SteveDesktop": {"live": 0, "left": 50.0}}
    rows, launches, _ = run({"A": it(effect=None, verdict=None, route=jr, judge=live)}, games=free, cfg=hcfg, hosts=room)
    chk(lambda: rows["A"]["decision"] == "judge" and rows["A"].get("game") == "ArchBig" and not rows["A"].get("host"),
        "a live judge takes the free game, on Archmagi (%s)" % rows["A"])
    # two live judges in one tick: the second never takes the game that the first took this tick
    both = [dict(held[0], state="FREE", line="ArchBig: FREE"), dict(held[1], state="FREE", line="ArchSmall: FREE")]
    two = {"A": it(effect=None, verdict=None, route=jr, judge=live), "B": it(effect=None, verdict=None, route=jr, judge=live)}
    rows, launches, _ = run(two, games=both, cfg=dict(CFG, max_live=3))
    chk(lambda: launches == ["A", "B"] and rows["A"].get("game") == "ArchBig" and rows["B"].get("game") == "ArchSmall",
        "two live judges in one tick take two free games, not one (%s, %s)" % (rows["A"].get("game"), rows["B"].get("game")))
    rows, launches, _ = run(two, games=free, cfg=dict(CFG, max_live=3))
    chk(lambda: launches == ["A"] and rows["B"]["decision"] == "judge_waits_game" and "ArchBig" in rows["B"]["why"],
        "a second live judge waits when the one free game went to the first this tick (%s: %s)"
        % (rows["B"]["decision"], rows["B"].get("why")))
    rows, launches, _ = run({"A": it(effect=None, verdict=None, route=jr, judge=live, held="HELD BY OWNER: X"),
                             "B": it(effect=None, verdict=None, route=jr, judge=live)}, games=free, cfg=dict(CFG, max_live=3))
    chk(lambda: rows["A"]["decision"] == "held" and rows["B"].get("game") == "ArchBig",
        "a judge row that a gate stops takes no game (%s, %s)" % (rows["A"]["decision"], rows["B"].get("game")))
    # gather: a judge ticket with no check still reads the owner's mod hold and its chain depth (every gate of a launch)
    import contextlib
    import list_effect as LE
    import model as LM
    ld, _ids, _cfg, pats = _lag_world()
    jid = "RIMMANDRAKE_JUDGE_STILLSAND_DUNE_ART"
    evs = [{"seat": "BENCH", "ts": "2026-11-22T00:00:00Z", "tsn": 1, "event": "file", "id": jid, "for": "BENCH",
            "kind": "task", "title": "judge design/concepts/Stillsand/dune.md against design/specs/art.md"},
           {"seat": "BENCH", "ts": "2026-11-22T01:00:00Z", "tsn": 2, "event": "shape", "id": jid,
            "parts": [{"name": "rule", "route": {"who": "judge", "ask": "rule the dune art", "resumes": "a KEEP"}}]}]
    with tempfile.TemporaryDirectory(prefix="ld_judge_held_") as d, patch.dict(os.environ, RM_DISPATCHER_STATE=d), \
            contextlib.ExitStack() as es:
        for p in pats[1:]:
            es.enter_context(p)
        es.enter_context(patch.object(LE, "_world", lambda observe=None: LM.replay(evs, observe=observe)))
        es.enter_context(patch.object(ld, "_mods", return_value=["Stillsand"]))
        es.enter_context(patch.object(ld, "_held", lambda m: "HELD BY OWNER: %s" % m if m == "Stillsand" else None))
        g = ld.gather({}, NOW, load_lag_s=90)
    gi = (g.get("items") or {}).get(jid) or {}
    rows, launches, _ = run({jid: gi}, games=[])
    chk(lambda: gi.get("held") and "depth" in gi and rows[jid]["decision"] == "held" and launches == [],
        "gather reads the owner's hold and the chain depth of a judge ticket with no check, so it is not launched "
        "(held=%s, depth=%s, %s)" % (gi.get("held"), gi.get("depth"), rows[jid]["decision"]))
    rows, launches, _ = run({"A": it(effect=None, verdict=None, route=jr, judge=off)}, account=(False, "drain"))
    chk(lambda: rows["A"]["decision"] == "account_hold" and launches == [], "the account gate holds a judge launch")
    rows, launches, _ = run({"A": it(effect=None, verdict=None, route=jr, judge=off), "B": it()},
                            systems={"A": "fix:X", "B": "fix:X"})
    chk(lambda: rows["A"]["decision"] == "judge" and "A" in launches and not rows["A"].get("bundle")
        and rows["B"]["decision"] == "launch", "a judge run is never folded into a work bundle (%s)" % rows["A"])
    st = att({"unit": "j1", "failed": None, "next": None, "kind": "judge"})
    rows, launches, _ = run({"A": it(effect=None, verdict=None, route=jr, judge=off)},
                            runs={"A": {"live": [], "ended": ["j1"]}}, st=st)
    chk(lambda: rows["A"]["decision"] == "stopped" and launches == [],
        "a judge run that ended and left its route is not launched again (%s)" % rows["A"].get("why"))
    st = att({"unit": "w1", "failed": None, "next": None})
    rows, launches, _ = run({"A": it(effect=None, verdict=None, route=jr, judge=off)},
                            runs={"A": {"live": [], "ended": ["w1"]}}, st=st)
    chk(lambda: rows["A"]["decision"] == "judge" and launches == ["A"],
        "the Work run that routed it to a judge does not stop the first judge run (%s)" % rows["A"].get("why"))
    b = LD().judge_brief_text("A", it(effect=None, verdict=None, route=jr, judge=live, title="t"),
                              {"game": "ArchBig", "run_n": 1}, makers=["u0"])
    for need in ("stop", "polish", "You are not u0", "art_judge_brief.md", "game_lock.py claim ArchBig",
                 "not worth the touch", "STALE", "flight"):
        chk(lambda need=need: need in b, "the judge brief says %r" % need)
    sent = []
    fx = {"launch": lambda *a, **k: sent.append(a) or (0, "", "j9"), "need": lambda *a: None}
    st = {"items": {}}
    items = {"A": it(effect=None, verdict=None, route=jr, judge=off)}
    rows, launches = LD().decide(dict(CFG), st, {"items": items, "runs": {}, "other_live": 0}, NOW)
    LD().execute(dict(CFG), st, rows, launches, {"items": items}, NOW, fx=fx)
    chk(lambda: sent and "fresh judge" in sent[0][3] and st["items"]["A"]["attempts"][-1]["kind"] == "judge"
        and rows[0]["decision"] == "launched", "the tick launches the judge with the judge brief and records it")


def t_a_live_check_with_no_game_takes_a_free_game_or_waits():
    # OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ, outage 5 (2026-11-27 03:16Z): DONOR_MUTATORS_MIGRATE's live
    # check exited 2 ("not in the RUNNING mod list") because no game ran its mods. The row read blind, so the alarm rang
    # and nothing launched, while a game of Archmagi could take the work (Conductor, note 16: "a live check reads as
    # waiting for a game, not blind").
    out = "exit 2 (only 0 holds and 1 fails)\nUNMEASURED: not in the RUNNING mod list: mandrake.rsw.swbestiary"
    live = lambda **kw: it(effect="cmd:python.exe src/X/live_x.py", verdict="unmeasured", needs="bridge", out=out, **kw)
    free = [{"game": "ArchBig", "state": "FREE", "line": "ArchBig: FREE"},
            {"game": "ArchSmall", "state": "HIS_HOLD", "line": "ArchSmall: HIS HOLD"}]
    held = [dict(free[0], state="HELD", line="ArchBig: HELD by BENCH"), free[1]]
    hcfg = dict(CFG, hosts={"SteveDesktop": {"max_live": 2, "min_left_pct": 5}})
    room = {"SteveDesktop": {"live": 0, "left": 50.0}}
    rows, launches, _ = run({"A": live()}, games=free, cfg=hcfg, hosts=room)
    r = rows["A"]
    chk(lambda: r["decision"] == "launch" and launches == ["A"] and r.get("game") == "ArchBig" and not r.get("host")
        and not r.get("could_not_look"), "a live check that cannot look takes the free game, on Archmagi (%s)" % r)
    rows, launches, _ = run({"A": live()}, games=held)
    r = rows["A"]
    chk(lambda: r["decision"] == "waits_game" and launches == [] and not r.get("could_not_look")
        and "ArchBig: HELD" in r["why"], "no game free: waits_game with the games' lines, not blind (%s)" % r)
    bh = LD().blind_hold({"passes": 3}, list(rows.values()), NOW)
    chk(lambda: bh["passes"] == 0, "a row that waits for a game is no could-not-look hold (%s)" % bh)
    rows, launches, _ = run({"A": live()}, games=None)
    chk(lambda: rows["A"]["decision"] == "blind" and launches == [], "games that could not be read: blind")
    two = {"A": live(), "B": live()}
    both = [free[0], dict(free[1], state="FREE", line="ArchSmall: FREE")]
    rows, launches, _ = run(two, games=both, cfg=dict(CFG, max_live=3))
    chk(lambda: launches == ["A", "B"] and rows["A"].get("game") == "ArchBig" and rows["B"].get("game") == "ArchSmall",
        "two live checks in one tick take two games (%s, %s)" % (rows["A"].get("game"), rows["B"].get("game")))
    # what stays blind: an offline item's exit 2, a live item's other exits (127: a fault of the check's form), a
    # missing file; a live item's failing check is ordinary work and takes no game
    for name, x in (("an offline item's exit 2", it(verdict="unmeasured", out=out)),
                    ("a live item's exit 127", it(verdict="unmeasured", needs="bridge",
                                                  out="exit 127 (only 0 holds and 1 fails)\npython.exe: command not found")),
                    ("a live item's deadline", it(verdict="unmeasured", needs="game-up",
                                                  out="the command ran past its 60s deadline"))):
        chk(lambda x=x: dec({"A": x}, games=free) == ("blind", []), "%s stays blind" % name)
    rows, launches, _ = run({"A": it(needs="bridge")}, games=free)
    chk(lambda: launches == ["A"] and not rows["A"].get("game"), "a live item whose check fails takes no game")
    chk(lambda: LD().waits_for_game(live()) and not LD().waits_for_game(it(verdict="unmeasured", out=out)),
        "waits_for_game reads the needs and the exit")
    chk(lambda: LD().games_wanted({"A": live()}) and not LD().games_wanted({"A": it()}),
        "the tick reads the games for a live check that cannot look, and only then (with a live judge)")
    b = LD().brief_text("A", live(), dict(rows["A"], game="ArchBig"))
    chk(lambda: "game_lock.py claim ArchBig" in b and "small_list.json" in b and "game_lock.py release ArchBig" in b,
        "the Work brief tells the run to claim, deploy and release the game it was given")
    import work_bundle as WB
    grows = [{"item": "A", "decision": "launch", "game": "ArchBig"}, {"item": "B", "decision": "launch", "host": "SteveDesktop"}]
    _, gl = WB.group(grows, ["A", "B"], {"A": "s", "B": "s"}, {})
    chk(lambda: gl == ["A", "B"] and "bundle" not in grows[0] and grows[1].get("bundle", {}).get("members") == ["B"],
        "a row that takes a game is its own run, never in a bundle that may run on a host (%s)" % grows)


def t_a_check_on_code_the_pointer_holds_back_waits_for_the_pointer():
    # OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ, episode of 2026-12-10 20:31Z to 21:06Z: the runner clone
    # (/home/mandrake/rm/dispatch) runs the last-verified pointer's code (verified_pointer.py, the owner's card of
    # 2026-12-04 "Land first, pointer guards"). The pointer stood at b8c434fe05 (19:23Z); visit_fix_reads.py and its
    # selftest landed at 55753b6c06 (20:00Z), so the runner held both absent. At least eight items' checks named them, exited 2
    # ("can't open file"), read blind and rang LIST_GATE_BLIND at 4 passes, though no check had a fault: the code was
    # waiting for the tip check. Such a row reads system_wait (a cause outside the work), never blind and never a repair run.
    import contextlib
    import subprocess as sp
    import list_effect as LE
    import model as LM
    import verified_pointer as VP
    with tempfile.TemporaryDirectory(prefix="ld_pointer_") as root, \
            tempfile.TemporaryDirectory(prefix="ld_plain_") as plain:
        sp.run(["git", "init", "-q", root], check=True)
        os.makedirs(os.path.join(root, "src", "R"), exist_ok=True)
        with open(os.path.join(root, "src", "R", "old.py"), "w", encoding="utf-8") as f:
            f.write("x = 1\n")
        with open(os.path.join(root, "src", "R", "on_disk.py"), "w", encoding="utf-8") as f:
            f.write("y = 2\n")
        gd = sp.run(["git", "-C", root, "rev-parse", "--absolute-git-dir"], capture_output=True, text=True).stdout.strip()
        ov_path = os.path.join(gd, VP.OVERLAY_FILE)
        with open(ov_path, "w", encoding="utf-8") as f:
            json.dump({"pointer": "b8c434fe05", "head": "55753b6c06", "paths": {
                "src/R/new.py": {"h": "aaaa", "mode": None, "p": None},
                "src/R/on_disk.py": {"h": "dddd", "mode": None, "p": None},
                "src/R/old.py": {"h": "bbbb", "mode": "100644", "p": "cccc"}}}, f)
        held, ptr = VP.held_absent(root, ["src/R/new.py", "src/R/old.py", "src/R/on_disk.py", "src/R/other.py"])
        chk(lambda: held == {"src/R/new.py"} and ptr == "b8c434fe05",
            "held_absent names only a path the overlay lists absent at the pointer and that is absent on disk (%s, %s)"
            % (held, ptr))
        sp.run(["git", "init", "-q", plain], check=True)
        chk(lambda: VP.held_absent(plain, ["src/R/new.py"]) == (set(), None), "a clone with no overlay holds nothing absent")
        out = ("exit 2 (only 0 holds and 1 fails)\npython3: can't open file '%s/src/R/new.py': [Errno 2] No such file or "
               "directory" % root)
        other = out.replace("new.py", "other.py")
        items = {"A": it(verdict="unmeasured", out=out), "B": it(verdict="unmeasured", out=other),
                 "C": it(verdict="fails", out=out), "D": it(verdict="unmeasured",
                                                            out="exit 2 (only 0 holds and 1 fails)\nsrc/R/new.py: No such file or directory")}
        LD().mark_pointer_held(items, root)
        chk(lambda: items["A"].get("pointer_held", {}).get("path") == "src/R/new.py"
            and items["A"]["pointer_held"].get("pointer") == "b8c434fe05" and "pointer_held" not in items["B"]
            and "pointer_held" not in items["C"] and items["D"].get("pointer_held", {}).get("path") == "src/R/new.py",
            "mark_pointer_held marks an unmeasured check whose missing file the pointer holds absent, and only that (%s)"
            % {k: v.get("pointer_held") for k, v in items.items()})
        rows, launches, _ = run({"A": items["A"]}, st={"items": {"A": {"blind_n": 2}}}, cfg=dict(CFG, blind_repair_passes=3))
        r = rows["A"]
        chk(lambda: r["decision"] == "system_wait" and launches == [] and not r.get("could_not_look")
            and not r.get("check_blind") and "src/R/new.py" in r["why"] and "b8c434fe05" in r["why"],
            "a check on code the pointer holds back waits for the pointer: system_wait, no repair run, not blind (%s)" % r)
        bh = LD().blind_hold({"passes": 3}, list(rows.values()), NOW)
        chk(lambda: bh["passes"] == 0, "a row that waits for the pointer is no could-not-look hold (%s)" % bh)
        rows, launches, _ = run({"B": items["B"]})
        chk(lambda: rows["B"]["decision"] == "blind" and rows["B"].get("could_not_look"),
            "a missing file that the pointer does not hold stays blind: a fault of the check (%s)" % rows["B"])
        # gather wires mark_pointer_held onto ordered items before decide runs
        ld, _ids, _cfg, pats = _lag_world()
        gid = "LD_POINTER_HELD_GATHER_ITEM"
        evs = [{"seat": "BENCH", "ts": "2026-12-10T00:00:00Z", "tsn": 1, "event": "file", "id": gid, "title": "t",
                "kind": "task", "for": "BENCH", "effect": "cmd:python3 src/R/new.py"}]
        with tempfile.TemporaryDirectory(prefix="ld_ptr_state_") as sd, patch.dict(os.environ, RM_DISPATCHER_STATE=sd), \
                contextlib.ExitStack() as es:
            for p in pats[1:]:
                es.enter_context(p)
            es.enter_context(patch.object(LE, "_world", lambda observe=None: LM.replay(evs, observe=observe)))
            g = ld.gather({}, NOW, root=root, load_lag_s=90,
                          run_many=lambda effects, *a, **k: ({e: ("unmeasured", out) for e in effects}, {}))
        chk(lambda: (g["items"][gid].get("pointer_held") or {}) == {"path": "src/R/new.py", "pointer": "b8c434fe05"},
            "gather sets pointer_held via mark_pointer_held (%s)" % g["items"][gid].get("pointer_held"))
        # an overlay record that cannot be read leaves the item blind
        with open(ov_path, "w", encoding="utf-8") as f:
            f.write("{")
        chk(lambda: VP.held_absent(root, ["src/R/new.py"]) == (set(), None),
            "an unreadable overlay record holds nothing absent")
        bad_items = {"A": it(verdict="unmeasured", out=out)}
        LD().mark_pointer_held(bad_items, root)
        rows_bad, launches_bad, _ = run({"A": bad_items["A"]})
        chk(lambda: "pointer_held" not in bad_items["A"] and rows_bad["A"]["decision"] == "blind"
            and rows_bad["A"].get("could_not_look") and launches_bad == [],
            "an unreadable overlay record stays blind (%s)" % rows_bad["A"])


def t_a_check_that_stays_blind_gets_a_repair_run():
    # RELAPSE_MATURATION_FIX_DIED_TWICE: maturation.list_gate_blind_passes rang in six episodes on 2026-11-26 and 27,
    # each a new reason why one item's check could not look (a PATH, an unlanded file, a live bundle, no game, a bridge
    # profile). The row read blind on every tick; nothing repaired the check but an Operations read bought by the alarm.
    out = "exit 127 (only 0 holds and 1 fails)\npython.exe: command not found"
    blind = lambda **kw: it(verdict="unmeasured", out=out, **kw)
    acts = []
    fx = {"account": lambda: (True, ""), "launch": lambda *a: acts.append(a) or (0, "", "u-repair"),
          "need": lambda *a: None, "close": lambda *a: (0, ""), "effect": lambda *a: (0, "")}
    os.environ["RM_LIST_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="ld_repair_")
    cfg = dict(CFG, blind_repair_passes=3)
    world = {"items": {"A": blind(), "B": blind()}, "runs": {}, "other_live": 0}

    def tick(facts, t, apply=True, **kw):
        return LD().tick(dict(cfg), apply=apply, fx=dict(fx, facts=lambda st: facts), now=t, **kw)
    rd = [tick(world, NOW)]
    dry = tick(world, NOW + 100, apply=False)
    only = tick(world, NOW + 200, only=["A"])
    rd.append(tick(world, NOW + 600))
    chk(lambda: [r["items"]["A"]["decision"] for r in rd] == ["blind", "blind"] and rd[1]["blind_hold"]["passes"] == 2
        and acts == [], "the first ticks of a check that cannot look read blind and launch nothing (%s)"
        % [r["items"]["A"] for r in rd])
    chk(lambda: dry["items"]["A"]["decision"] == "blind" and only["items"]["A"]["decision"] == "blind" and acts == [],
        "a dry tick and a run-now tick neither count nor end the streak (else the second applied tick would launch)")
    world2 = dict(world, items={"A": blind(), "B": it(verdict="holds", out="x")})      # B's check reads: its streak ends
    rd3 = tick(world2, NOW + 1200)
    a = rd3["items"]["A"]
    chk(lambda: a["decision"] == "launched" and len(acts) == 1 and acts[0][0] == "A" and acts[0][1] == "opus"
        and rd3["blind_hold"]["passes"] == 0,
        "the third blind tick launches one repair run on opus, and the alarm's streak ends (%s, %s)" % (a, rd3["blind_hold"]))
    brief = acts[0][3] if acts else ""
    chk(lambda: "could not look" in brief and "python.exe: command not found" in brief and "repair" in brief
        and "cli.py shape A" in brief, "the repair run's brief names the check's output and the repair it owes")
    world3 = dict(world, items={"A": blind(), "B": blind()})
    rd4 = tick(world3, NOW + 1800)
    chk(lambda: rd4["items"]["B"]["decision"] == "blind",
        "a streak is per item: B's check read once, so it starts again at 1 (%s)" % rd4["items"]["B"])
    ended = dict(world3, runs={"A": {"live": [], "ended": ["u-repair"]}})
    rds = [tick(ended, NOW + 2400 + 600 * k) for k in range(3)]
    chk(lambda: rd4["items"]["A"]["decision"] == "blind" and [r["items"]["A"]["decision"] for r in rds] == [
        "blind", "stopped", "stopped"] and len(acts) == 2,
        "after the repair run ended with no next act and the check still cannot look, A reads stopped, never blind "
        "for ever (%s)" % [r["items"]["A"]["decision"] for r in rds])
    chk(lambda: acts[1][0] == "B", "B, blind three ticks in a row on its own, got its own repair run (%s)"
        % [x[0] for x in acts])
    rows, launches, _ = run({"A": blind()}, st={"items": {"A": {"blind_n": 2}}}, cfg=dict(CFG, blind_repair_passes=3),
                            runs={"A": {"live": ["u9"], "ended": []}})
    chk(lambda: rows["A"]["decision"] == "live" and launches == [], "a live run on the item outranks a repair run")
    rows, launches, _ = run({"A": blind()}, st={"items": {"A": {"blind_n": 2}}}, cfg=dict(CFG, blind_repair_passes=3,
                                                                                         max_live=0))
    chk(lambda: rows["A"]["decision"] == "slots_full" and not rows["A"].get("could_not_look") and rows["A"].get("check_blind"),
        "a repair run held by a gate keeps its streak and is no could-not-look hold (%s)" % rows["A"])
    chk(lambda: isinstance(LD().load_cfg(FIXTURE_ROOT / "rimflow/list_dispatch.json").get("blind_repair_passes"), int)
        and LD().load_cfg(FIXTURE_ROOT / "rimflow/list_dispatch.json")["blind_repair_passes"] <= [t for t in json.load(open(str(FIXTURE_ROOT / "Utils/ops_watch_rules.json")))["targets"]
            if t.get("key") == "maturation.list_gate_blind_passes"][0]["value"],
        "the shipped repair line comes before the alarm's line, so one item's check never rings it")
    os.environ["RM_LIST_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="ld_selftest_")


def t_the_judge_filter_reads_the_ask_against_now():
    root = tempfile.mkdtemp(prefix="ld_judge_")
    os.makedirs(os.path.join(root, "design"))
    open(os.path.join(root, "design", "here.md"), "w").close()
    jf = LD().judge_facts
    chk(lambda: jf("rule design/gone.md and design/gone2.json", root)["stale"],
        "an ask whose every named path is gone is stale")
    chk(lambda: jf("rule design/here.md, write design/gone.json", root)["stale"] is None,
        "an ask that names one path of now is not stale")
    chk(lambda: jf("pick a or b for RM_Murrelith", root)["stale"] is None, "an ask that names no path is not stale")
    chk(lambda: jf("On in-game captures of the sea-floor view, rule", root)["live"] is True,
        "an ask on in-game captures needs a game")
    chk(lambda: jf("From a screenshot of a fresh map on this build", root)["live"] is True, "a screenshot needs a game")
    chk(lambda: jf("rule design/here.md from the brief", root)["live"] is False, "a text judge needs no game")


PAUSE_RX = [r"^RIMMANDRAKE_READ_FIX_[0-9A-F]+(_[0-9A-F]{6})?_WITH_FRESH_EYES$"]
PAUSE_WHY = "the owner's order (test): the pipeline works before hardening"


def _pause_world(setting, extra_runs=(), tickets=None):
    """The code review pause fixture: a fresh-reader ticket (a made-up sha) and a fix ticket, both ready, the real `_off`
    over a settings file written from `setting` (a dict, a raw text, or None for no such file). `tickets`: instead of
    those two, a list of {"id", "kind", "title", "effect"} filings. -> (ids, tick)."""
    import contextlib
    import control
    import detached_helper as DH
    import list_effect as LE
    import model as LM
    import probe_result as PR
    ld = LD()
    tickets = tickets or [{"id": i} for i in ("RIMMANDRAKE_READ_FIX_ABCDEF1234_WITH_FRESH_EYES",
                                                "RIMMANDRAKE_FIX_SOME_OTHER_THING_ENTIRELY")]
    ids = [t["id"] for t in tickets]
    world = LM.replay([{"id": t["id"], "event": "file", "for": "BENCH", "seat": "BENCH", "kind": t.get("kind", "task"),
                        "title": t.get("title", t["id"]), "effect": t.get("effect", "cmd:false"),
                        "ts": "2026-11-22T00:00:00Z"} for t in tickets])
    d = tempfile.mkdtemp(prefix="ld_pause_")
    cfgp = os.path.join(d, "list_dispatch.json")
    if setting is not None:
        with open(cfgp, "w", encoding="utf-8") as f:
            f.write(setting if isinstance(setting, str) else json.dumps({"code_review_pause": setting}))
    cfg = dict(CFG, load_line=28, load_per_run=2, load_lag_s=90)
    fx = {"account": lambda: (True, "")}

    def tick(only=None):
        with patch.dict(os.environ, RM_DISPATCHER_STATE=d), contextlib.ExitStack() as es:
            for p in (patch.object(LE, "_world", return_value=world), patch.object(ld, "_mods", return_value=[]),
                      patch.object(ld, "CFG_PATH", cfgp), patch.object(control, "blocked", return_value=None),
                      patch.object(ld, "_paused", return_value=None), patch.object(ld, "_held", return_value=None),
                      patch.object(ld, "_pool", return_value=None), patch.object(ld, "_clone_exists", return_value=False),
                      patch.object(DH, "live_status", lambda rec, *a: rec["status"]),
                      patch.object(ld, "load_now", return_value=PR.value(1))):
                es.enter_context(p)
            for n, iid in enumerate(extra_runs):
                DH.write_record({"unit": "u%d" % n, "item": iid, "at": NOW - 5, "status": "running",
                                 "next_act_owner": "list_dispatch"})
            return ld.tick(cfg, apply=False, fx=fx, now=NOW, only=only)
    return ids, tick


def t_the_code_review_pause_holds_every_review_ticket():
    """RIMMANDRAKE_PAUSE_CODE_REVIEW_PIPELINE_WORKS_BEFORE_HARDENING (his order 2026-11-27): while list_dispatch.json's
    code_review_pause is on, the lane starts no run on a code review ticket, however late it was filed."""
    import io
    import contextlib
    on = {"on": True, "reason": PAUSE_WHY, "id_patterns": PAUSE_RX}
    ids, tick = _pause_world(on)
    rd = tick()
    rdr, fix = ids
    chk(lambda: rd["items"][rdr]["decision"] == "off" and "code review is paused" in rd["items"][rdr]["why"]
        and PAUSE_WHY in rd["items"][rdr]["why"] and not rd["launched"],
        "pause on: a ready fresh-reader ticket reads off, 'code review is paused' with the reason, and starts no run (%s)"
        % rd["items"][rdr])
    chk(lambda: rd["items"][fix]["decision"] == "would_launch",
        "pause on: a ready ticket of another kind (a fix) is launched as before (%s)" % rd["items"][fix])
    ids2, tick2 = _pause_world(dict(on, on=False))
    chk(lambda: tick2()["items"][ids2[0]]["decision"] == "would_launch", "pause off: the same reader ticket reads ready")
    ids4, tick4 = _pause_world("{}")
    chk(lambda: tick4()["items"][ids4[0]]["decision"] == "would_launch" and tick4()["pause"]["on"] is False,
        "no code_review_pause key in a readable file: the pause is off, measured")
    ids5, tick5 = _pause_world(on, extra_runs=[ids[0]])
    rd5 = tick5()
    chk(lambda: rd5["items"][ids5[0]]["decision"] == "off" and not rd5["launched"],
        "pause on, a reader ticket with a live run: the lane stops nothing and launches nothing (%s)" % rd5["items"][ids5[0]])
    chk(lambda: rd["pause"] == {"on": True, "reason": PAUSE_WHY, "held": 1}, "the reading names the pause, its reason and the "
        "count of held tickets (%s)" % rd.get("pause"))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        LD()._print(rd)
    chk(lambda: "code review is paused" in buf.getvalue() and PAUSE_WHY in buf.getvalue() and "1 ticket" in buf.getvalue(),
        "status prints that the pause is on, the reason and the count (%r)" % buf.getvalue()[-300:])
    for what, setting in (("a settings file that is not JSON", "{not json"), ("no settings file", None),
                          ("a pause whose id_patterns is not a list", {"on": True, "reason": "r", "id_patterns": 7})):
        ids6, tick6 = _pause_world(setting)
        rd6 = tick6()
        chk(lambda rd6=rd6, ids6=ids6: rd6["items"][ids6[0]]["decision"] == "blind"
            and "could not look" in rd6["items"][ids6[0]]["why"] and not rd6["launched"]
            and "could not look" in str((rd6.get("pause") or {}).get("could_not_look", "")),
            "%s: the lane says could not look for the pause and reads no 'pause off' (%s)" % (what, rd6["items"][ids6[0]]))


def t_the_code_review_pause_holds_a_review_by_what_it_is():
    """RIMMANDRAKE_PAUSE_REVIEWS_BY_KIND_HAND_NAMED_READER_RAN: the hand-named fresh read
    RIMMANDRAKE_READ_RERUN_IN_CHECKS_TREE_FIX_FRESH_ONCE matched no id pattern and ran during the pause (SteveDesktop,
    about 3:32 PM PST 2026-11-27). The pause holds a code review ticket by what it is: its filer's title or check, the
    code review brief that it names, or kind review with a title that says a fresh read or a code review."""
    import fresh_reader as FR
    import new_machinery_review as NMR
    held = [
        {"id": "RIMMANDRAKE_READ_RERUN_IN_CHECKS_TREE_FIX_FRESH_ONCE", "kind": "review",
         "title": "Fresh read, once, of 4176294c32 (publish.py _head_rerun_tree) by src/RimMandrake/rimflow/roles/"
                  "code_review.md, by a run that did not make it"},
        {"id": "RIMMANDRAKE_READ_ART_CANON_BUNDLE_FIXES_WITH_FRESH_EYES", "kind": "task",
         "title": "One fresh read (roles/code_review.md) of the code that work bundle WB-x changed"},
        {"id": "RIMMANDRAKE_CHECK_ODD_HAND_NAME_ONE", "kind": "task",
         "title": FR.title("abc1234", ["a.py"], "unit-x"), "effect": FR.effect("abc1234", ["a.py"])},
        {"id": "RIMMANDRAKE_CHECK_ODD_HAND_NAME_TWO", "kind": "task",
         "title": NMR.PREFIX + "src/a.py (written by unit-y)"},
        {"id": "CLEANER_SANITY_REVIEW_FINISH_FULL_FILES", "kind": "review",
         "title": "full-file review owed: scratch_reap.py is DIRTY"}]
    free = [
        {"id": "RIMMANDRAKE_REVIEW_RULE_FILE_LENGTH_CEILING_HE_LEFT_OFF", "kind": "owed",
         "title": "On 2026-12-05 bring the owner the line counts of the four rule files"},
        {"id": "INSITU_ART_JUDGE_SAVES_KEPT_WARM", "kind": "review",
         "title": "Joint in-game walk on staged keeper saves: sprinkler heads"},
        {"id": "RIMMANDRAKE_FIX_FRESH_READER_TWIN_RESOLVE", "kind": "bug",
         "title": "fresh_reader.py resolve files a twin",
         "effect": "cmd:test -e src/RimMandrake/rimflow/selftest_fresh_reader.py_not_there"}]
    on = {"on": True, "reason": PAUSE_WHY, "id_patterns": PAUSE_RX}
    ids, tick = _pause_world(on, tickets=held + free)
    rd = tick()
    for t in held:
        chk(lambda t=t: rd["items"][t["id"]]["decision"] == "off" and "code review is paused" in rd["items"][t["id"]]["why"],
            "pause on: the review ticket %s, whose name matches no pattern, reads off, 'code review is paused' (%s)"
            % (t["id"], rd["items"][t["id"]]))
    chk(lambda: not any(rd["items"][t["id"]]["decision"] in ("would_launch", "launch") for t in held),
        "pause on: no review ticket would launch")
    for t in free:
        chk(lambda t=t: "code review is paused" not in str(rd["items"][t["id"]].get("why") or ""),
            "pause on: %s is not a code review, whatever its name or kind says (%s)" % (t["id"], rd["items"][t["id"]]))
    ids2, tick2 = _pause_world(dict(on, on=False), tickets=held + free)
    rd2 = tick2()
    chk(lambda: not any("code review is paused" in str(r.get("why") or "") for r in rd2["items"].values()),
        "pause off: no ticket is held by the pause (%s)" % {i: r.get("decision") for i, r in rd2["items"].items()})
    ld = LD()
    d = tempfile.mkdtemp(prefix="ld_pause_kind_")
    cfgp = os.path.join(d, "list_dispatch.json")
    with open(cfgp, "w", encoding="utf-8") as f:
        json.dump({"code_review_pause": on}, f)
    with patch.object(ld, "CFG_PATH", cfgp):
        why, cnl = ld._paused_class("RIMMANDRAKE_SOME_TICKET_ANY_NAME", None)
        chk(lambda: why is None and cnl and "could not look" in cnl,
            "pause on, a ticket whose kind and title cannot be read: could not look (%r, %r)" % (why, cnl))
        why, cnl = ld._paused_class("RIMMANDRAKE_SOME_TICKET_ANY_NAME", {"home": None})
        chk(lambda: why is None and cnl and "could not look" in cnl,
            "pause on, facts without its kind and title: could not look (%r, %r)" % (why, cnl))
    with open(cfgp, "w", encoding="utf-8") as f:
        json.dump({"code_review_pause": dict(on, on=False)}, f)
    with patch.object(ld, "CFG_PATH", cfgp):
        chk(lambda: ld._paused_class("RIMMANDRAKE_SOME_TICKET_ANY_NAME", None) == (None, None),
            "pause off: an unreadable kind is never read, and holds nothing")


def t_the_shipped_pause_names_the_three_kinds_and_only_them():
    ld = LD()
    s = ld.load_cfg(FIXTURE_ROOT / "rimflow/list_dispatch.json").get("code_review_pause") or {}
    # The owner or the Conductor lifts and sets the pause, so the shipped value may be on or off. The test must not
    # refuse that act: it checks the switch, never its position.
    chk(lambda: isinstance(s.get("on"), bool) and s.get("reason"),
        "the shipped lane carries the pause switch, on or off, with its reason")
    import re
    held = ["RIMMANDRAKE_READ_FIX_1ECCD06DB0_WITH_FRESH_EYES", "RIMMANDRAKE_READ_FIX_5E0A5DB3_WITH_FRESH_EYES",
            "RIMMANDRAKE_READ_FIX_A01DAF8197_9F3C2B_WITH_FRESH_EYES",
            "RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_LIKE_FRESH_READER",
            "RIMMANDRAKE_REVIEW_NEW_SCRIPTS_THROUGH_CODEX_EIGHTY_THREE_UNREAD"]
    free = ["RIMMANDRAKE_FIX_RETURN_STEP_SAYS_FAILED", "RIMMANDRAKE_PAUSE_CODE_REVIEW_PIPELINE_WORKS_BEFORE_HARDENING",
            "RIMMANDRAKE_BUILD_LIST_LANE_ON_RED_DISPATCH_GOALS_FIRST", "RIMMANDRAKE_JUDGE_FLOWWORKS_BLIND_CYCLE"]
    rx = [re.compile(p) for p in s.get("id_patterns") or []]
    chk(lambda: all(any(r.search(i) for r in rx) for i in held), "the shipped patterns match the three kinds of review ticket")
    chk(lambda: not any(r.search(i) for r in rx for i in free), "and no fix, no build and no blind challenge")


# ---- the game work pause (item RIMMANDRAKE_SWITCH_OFF_LANE_GAME_TICKETS_CROWN_SHADOW_RAN; his order 2026-11-27) ---------

GAME_WHY = "the owner's order (test): one advancing mod, pipeline ticket cleanup first"
GAME_ON = {"on": True, "reason": GAME_WHY, "advancing_mods": ["FlowWorks"]}
CB = "src/RimMandrake/CreatureBehaviors/Source/CrownShadow.cs"      # a mod that does not advance
FW = "src/RimMandrake/FlowWorks/Source/Flow.cs"                     # the advancing mod
TOOL = "src/RimMandrake/rimflow/list_dispatch.py"                   # pipeline machinery
# id: (home, title, effect, filed)
GAME_TICKETS = {
    "RIMMANDRAKE_TRY_CROWN_SHADOW_GAME_HOME": ("game:direct-sun", "draw a crown shadow", "cmd:false", "2026-11-27T00:00:00Z"),
    "RIMMANDRAKE_SHAPE_CROWN_SHADOW_GAME_HOME": ("game:direct-sun", "shape the shade work", None, "2026-12-01T00:00:00Z"),
    "RIMMANDRAKE_JOIN_CROWN_SHADOW_GAME_HOME": ("game:direct-sun", "an old shade ticket", None, "2026-11-20T00:00:00Z"),
    "RIMMANDRAKE_FIX_SHADE_NAMES_OTHER_MOD": (None, "fix %s per %s" % (CB, TOOL), "cmd:false", "2026-11-27T00:00:00Z"),
    "RIMMANDRAKE_FIX_FLOW_NAMES_ADVANCING_MOD": (None, "fix %s per %s" % (FW, TOOL), "cmd:false", "2026-11-27T00:00:00Z"),
    "RIMMANDRAKE_FIX_LANE_PIPELINE_HOME": ("pipeline:list-dispatch", "fix %s, seen on %s" % (TOOL, CB), "cmd:false",
                                           "2026-11-27T00:00:00Z"),
    "RIMMANDRAKE_FIX_ARCHMAGI_MACHINE_HOME": ("machine:Archmagi", "fix the timer, seen on %s" % CB, "cmd:false",
                                              "2026-11-27T00:00:00Z"),
    "OPS_ALARM_DIAGNOSE_SHADE_TICK_SEEN_ON_OTHER_MOD": (None, "an alarm on %s and %s" % (CB, TOOL), "cmd:false",
                                                        "2026-11-27T00:00:00Z"),
    "RIMMANDRAKE_KEEP_TIMER_LIVE_PROMISE_BROKE": (None, "a live promise on %s and %s" % (CB, TOOL), "cmd:false",
                                                  "2026-11-27T00:00:00Z"),
    "RIMMANDRAKE_OLD_NO_HOME_NAMES_OTHER_MOD": (None, "old: %s per %s" % (CB, TOOL), None, "2026-11-20T00:00:00Z"),
    "RIMMANDRAKE_OLD_NO_HOME_PIPELINE_ONLY": (None, "old: %s only" % TOOL, None, "2026-11-20T00:00:00Z"),
    "RIMMANDRAKE_OLD_PIPELINE_HOME_NO_CHECK": ("pipeline:list-dispatch", "old: seen on %s" % CB, None,
                                               "2026-11-20T00:00:00Z"),
    "RIMMANDRAKE_FIX_SHADE_MOD_HOME_OTHER_MOD": ("mod:CreatureBehaviors", "a mod's own ticket", "cmd:false",
                                                 "2026-11-27T00:00:00Z"),
}
(G_LAUNCH, G_SHAPE, G_JOIN, G_NAMES, G_FW, G_PIPE, G_MACH, G_OPS, G_LIVE, G_OLD_CB, G_OLD_PIPE,
 G_OLD_PIPE_HOME, G_MODHOME) = list(GAME_TICKETS)


def _game_world(setting, extra=None, extra_events=()):
    """The game work pause fixture: GAME_TICKETS (and `extra`, of the same form) in a fake ledger, then `extra_events`,
    the real `_off` over a settings file that holds `game_work_pause: setting` (None: no such key, the parent's file),
    onboard_classes all on. -> (tick, gather)."""
    import contextlib
    import control
    import detached_helper as DH
    import list_effect as LE
    import model as LM
    import probe_result as PR
    import work_bundle as WB
    ld = LD()
    evs = []
    for iid, (home, title, effect, filed) in dict(GAME_TICKETS, **(extra or {})).items():
        e = {"id": iid, "event": "file", "for": "BENCH", "seat": "BENCH", "kind": "task", "title": title, "ts": filed}
        if effect:
            e["effect"] = effect
        evs.append(e)
        if home:
            evs.append({"id": iid, "event": "home", "home": home, "group": "test", "flag": "CANNOT TELL",
                        "seat": "BENCH", "ts": filed})
    evs += [{"id": G_LIVE, "event": "close", "sha": "abc1234", "live": "once: test", "seat": "BENCH",
             "ts": "2026-11-27T01:00:00Z"},
            {"id": G_LIVE, "event": "live", "result": "broken", "detail": "the timer died", "seat": "RUNNER",
             "ts": "2026-11-27T02:00:00Z"}]
    evs += list(extra_events)
    world = LM.replay(evs)
    d = tempfile.mkdtemp(prefix="ld_game_")
    cfgp = os.path.join(d, "list_dispatch.json")
    with open(cfgp, "w", encoding="utf-8") as f:
        f.write(json.dumps({} if setting is None else {"game_work_pause": setting}) if not isinstance(setting, str)
                else setting)
    shipped = dict(LD()._shipped(), onboard_classes={"pipeline": "on", "machine": "on", "mod": "on", "game": "on"})
    cfg = dict(CFG, max_live=40, load_line=1000, load_per_run=0, load_lag_s=90)
    fx = {"account": lambda: (True, "")}

    @contextlib.contextmanager
    def ctx():
        with patch.dict(os.environ, RM_DISPATCHER_STATE=d), contextlib.ExitStack() as es:
            for p in (patch.object(LE, "_world", return_value=world), patch.object(ld, "_mods", return_value=[]),
                      patch.object(ld, "CFG_PATH", cfgp), patch.object(ld, "_shipped", return_value=shipped),
                      patch.object(control, "blocked", return_value=None),
                      patch.object(ld, "_paused", return_value=None), patch.object(ld, "_held", return_value=None),
                      patch.object(ld, "_pool", return_value=None), patch.object(ld, "_clone_exists", return_value=False),
                      patch.object(LM, "read", return_value=[]), patch.object(WB, "age_refusal", return_value=None),
                      patch.object(DH, "live_status", lambda rec, *a: rec["status"]),
                      patch.object(ld, "load_now", return_value=PR.value(1))):
                es.enter_context(p)
            yield

    def tick():
        with ctx():
            return ld.tick(cfg, apply=False, fx=fx, now=NOW)

    def gather():
        with ctx():
            return ld.gather({}, NOW, load_lag_s=90, run_many=lambda effects, *a, **k: (
                {e: ("fails", "red") for e in effects}, {}))
    return tick, gather


def _dec(rd, iid):
    r = rd["items"].get(iid) or {}
    return r.get("decision"), r.get("why") or ""


def _onboard_members(facts, home):
    h = ((facts.get("onboard") or {}).get("homes") or {}).get(home) or {}
    return set(h.get("members") or []), h.get("left_out") or {}


def t_the_game_work_pause_holds_every_route_of_game_work():
    """While game_work_pause is on, the lane starts no run of any route for a ticket of game work, and the row says
    why, with the reason and the command that lifts the pause."""
    import codex_lane as CL
    import re
    tick, gather = _game_world(GAME_ON)
    rd = tick()
    for iid in (G_LAUNCH, G_SHAPE, G_NAMES):
        dcs, why = _dec(rd, iid)
        chk(lambda dcs=dcs, why=why: dcs == "off" and "game work is paused" in why and GAME_WHY in why
            and "pause game off" in why, "pause on: %s reads off, 'game work is paused', the reason and the lift (%s: %s)"
            % (iid, dcs, why))
    chk(lambda: not any(x["item"] in (G_LAUNCH, G_SHAPE, G_NAMES) for x in rd["launched"]), "no launch on game work")
    n_off = sum(1 for r in rd["items"].values() if r["decision"] == "off" and "game work is paused" in r["why"])
    chk(lambda: _dec(rd, G_MODHOME)[0] == "mod_work" and (rd.get("game_pause") or {}).get("held") == n_off == 3,
        "the reading counts the rows the pause holds, never a mod's own ticket, whose row reads mod_work (%s held, %d "
        "rows, %s)" % ((rd.get("game_pause") or {}).get("held"), n_off, _dec(rd, G_MODHOME)))
    facts = gather()
    chk(lambda: G_JOIN not in (facts.get("join") or {}), "pause on: an old game ticket joins no work bundle (%s)"
        % sorted(facts.get("join") or {}))
    mem, left = _onboard_members(facts, "game:direct-sun")
    chk(lambda: not mem and all("game work is paused" in str(left.get(i)) for i in (G_SHAPE, G_JOIN)),
        "pause on: a game home's old tickets start no onboarding run, though its class is on (members %s, left %s)"
        % (sorted(mem), left))
    cands = (facts.get("old") or {}).get("cands") or {}
    chk(lambda: G_OLD_CB not in cands and G_OLD_PIPE in cands,
        "pause on: an old no-home ticket that names a non-advancing mod's files is not named for Shape; a pipeline one "
        "is (%s)" % sorted(cands))
    rx = re.compile(LD()._shipped().get("sonnet_if_check_regex") or ".")
    cx = dict((facts["items"].get(G_LAUNCH) or {}), effect="cmd:python3 src/x/selftest_x.py", verdict="fails")
    ok, why = CL.eligible(cx, rx, NOW)
    chk(lambda: not ok, "pause on: the Codex lane takes no game ticket (%s)" % why)
    st = ((facts.get("game_pause") or {}))
    chk(lambda: st.get("on") is True and st.get("reason") == GAME_WHY, "the facts name the pause and its reason (%s)" % st)
    # could not look: a malformed setting holds the game ticket as blind, never as 'not game work'
    tick2, _g = _game_world({"on": True, "reason": "r", "advancing_mods": "FlowWorks"})
    rd2 = tick2()
    dcs, why = _dec(rd2, G_LAUNCH)
    chk(lambda: dcs == "blind" and "could not look" in why, "a setting that cannot be read: the game ticket reads blind, "
        "could not look (%s: %s)" % (dcs, why))
    chk(lambda: _dec(rd2, G_PIPE)[0] == "would_launch", "and a pipeline ticket still launches (%s)" % (_dec(rd2, G_PIPE),))


def t_the_game_work_pause_never_holds_pipeline_work():
    tick, gather = _game_world(GAME_ON)
    rd = tick()
    for iid in (G_FW, G_PIPE, G_MACH, G_OPS, G_LIVE):
        chk(lambda iid=iid: _dec(rd, iid)[0] == "would_launch", "pause on: %s still launches (%s)" % (iid, _dec(rd, iid)))
    tick0, _ = _game_world(None)
    rd0 = tick0()
    chk(lambda: _dec(rd0, G_LAUNCH)[0] == "would_launch" and _dec(rd0, G_NAMES)[0] == "would_launch"
        and _dec(rd0, G_SHAPE)[0] in ("would_launch", "bundled"), "no pause key (the parent's file): the game tickets launch and "
        "shape (%s, %s, %s)" % (_dec(rd0, G_LAUNCH), _dec(rd0, G_NAMES), _dec(rd0, G_SHAPE)))
    tick_off, gather_off = _game_world(dict(GAME_ON, on=False))
    rd_off = tick_off()
    same = lambda a, b: {i: (r["decision"], r["why"]) for i, r in a["items"].items()} == {  # noqa: E731
        i: (r["decision"], r["why"]) for i, r in b["items"].items()}
    chk(lambda: same(rd_off, rd0), "pause off: every row is as with no pause key")
    f_off, f0 = gather_off(), _game_world(None)[1]()
    chk(lambda: f_off.get("join") == f0.get("join") and _onboard_members(f_off, "game:direct-sun")[0]
        == _onboard_members(f0, "game:direct-sun")[0] and (f_off.get("old") or {}).get("cands")
        == (f0.get("old") or {}).get("cands"), "pause off: the bundle joins, onboarding members and Shape names are as "
        "with no pause key")
    # the exemptions hold in both layers: the pure reading, and the pause, which never reads its setting for them
    gw = LD().game_work
    names_cb = {"mod": None, "names": ["CreatureBehaviors"]}
    for iid, work in (("RIMMANDRAKE_X", {"home": "pipeline:list-dispatch", "mod_work": names_cb}),
                      ("RIMMANDRAKE_X", {"home": "machine:Archmagi", "mod_work": names_cb}),
                      ("OPS_ALARM_X", {"home": None, "mod_work": names_cb}),
                      ("RIMMANDRAKE_X", {"home": None, "live": True, "mod_work": names_cb}),
                      ("RIMMANDRAKE_X", {"home": None, "mod_work": {"mod": "FlowWorks", "names": ["FlowWorks"]}})):
        chk(lambda iid=iid, work=work: gw(iid, work, ["FlowWorks"])[0] is False,
            "game_work: %s %s is not game work (%s)" % (iid, work.get("home") or work, gw(iid, work, ["FlowWorks"])))
    chk(lambda: gw("RIMMANDRAKE_X", {"home": "game:direct-sun", "mod_work": {"mod": None}}, ["FlowWorks"])[0] is True
        and gw("RIMMANDRAKE_X", {"home": None, "mod_work": names_cb}, ["FlowWorks"])[0] is True,
        "game_work: a game: home and a ticket that names a non-advancing mod's files are game work")
    tick_bad, _ = _game_world({"on": True, "reason": "r", "advancing_mods": "FlowWorks"})
    rd_bad = tick_bad()
    for iid in (G_PIPE, G_MACH, G_OPS, G_LIVE):
        chk(lambda iid=iid: _dec(rd_bad, iid)[0] == "would_launch", "a setting that cannot be read holds no %s (%s)"
            % (iid, _dec(rd_bad, iid)))
    facts = gather()
    mem, _left = _onboard_members(facts, "pipeline:list-dispatch")
    chk(lambda: G_OLD_PIPE_HOME in mem, "pause on: a pipeline home's old ticket still joins its onboarding run (%s)" % sorted(mem))


G_HOMELESS = "RIMMANDRAKE_JUDGE_SPUN_PICTURES_NO_HOME_YET"
G_HOMELESS_GAME = "RIMMANDRAKE_SHRINK_LEANINGSCRUB_NO_HOME_YET"
G_HOMED = "RIMMANDRAKE_FIX_LANE_ROW_PIPELINE_HOME_NEW"
HOMELESS_TICKETS = {G_HOMELESS: (None, "judge nine spun pictures: draw sides or plan view", None, "2026-12-01T00:00:00Z"),
                    G_HOMELESS_GAME: (None, "LeaningScrub: shrink walk scenes", None, "2026-12-01T00:00:00Z"),
                    G_HOMED: ("pipeline:list-dispatch", "fix a lane row", None, "2026-12-01T00:00:00Z")}


def t_a_homeless_game_ticket_waits_during_the_game_work_pause():
    tick, _gather = _game_world(GAME_ON, extra=HOMELESS_TICKETS)
    rd = tick()
    dec, why = _dec(rd, G_HOMELESS)
    chk(lambda: dec in ("would_launch", "bundled"),
        "pause on: a homeless ticket that is not game work runs (%s: %s)" % (dec, why))
    gdec, gwhy = _dec(rd, G_HOMELESS_GAME)
    chk(lambda: gdec == "off" and GAME_WHY in gwhy and "LeaningScrub" in gwhy,
        "pause on: a homeless ticket with a waiting mod heading is held (%s: %s)" % (gdec, gwhy))
    h = rd["items"].get(G_HOMED) or {}
    chk(lambda: h.get("decision") in ("would_launch", "bundled"),
        "pause on: a known pipeline ticket can work (%s: %s)" % (h.get("decision"), h.get("why")))
    tick0, _g0 = _game_world(dict(GAME_ON, on=False), extra=HOMELESS_TICKETS)
    r0 = tick0()["items"].get(G_HOMELESS_GAME) or {}
    chk(lambda: r0.get("decision") == "would_launch",
        "pause off: the homeless game ticket can work (%s)" % r0.get("decision"))
    # A ticket assigned a game home remains held under the pause, with or without a split.
    shaped = [{"id": G_HOMELESS, "event": "home", "home": "game:art-canon", "group": "pictures", "flag": "LOOKS CURRENT",
               "seat": "BENCH", "ts": "2026-12-01T01:00:00Z"},
              {"id": G_HOMELESS, "event": "shape", "size": "large", "check": "cmd:false",
               "parts": [{"name": "sides", "effect": "cmd:false", "fooled_by": "x", "route": None}],
               "seat": "BENCH", "ts": "2026-12-01T01:00:01Z"}]
    tick2, _g2 = _game_world(GAME_ON, extra=HOMELESS_TICKETS, extra_events=shaped)
    rd2 = tick2()
    dcs, why = _dec(rd2, G_HOMELESS)
    chk(lambda: dcs == "off" and "game work is paused" in why and "game:art-canon" in why
        and not any(x["item"] == G_HOMELESS for x in rd2["launched"]),
        "a ticket with a game: home gets no Work run and reads held by the pause (%s: %s)"
        % (dcs, why))


def t_the_game_pause_command_writes_the_store_and_counts_the_held():
    import io
    import contextlib
    import control_settings as CS
    ld = LD()
    with open(FIXTURE_ROOT / "rimflow/list_dispatch.json", encoding="utf-8") as f:
        text = f.read()
    s = json.loads(text).get("game_work_pause") or {}
    chk(lambda: isinstance(s.get("on"), bool) and s.get("reason") and isinstance(s.get("advancing_mods"), list),
        "the shipped lane carries the game pause switch, on or off, with its reason and its advancing mods (%s)" % s)
    names = ("ticket_lane.game_work_pause.on", "ticket_lane.game_work_pause.reason", "ticket_lane.game_work_pause.since",
             "ticket_lane.code_review_pause.on")
    was = {n: CS.setting(n) for n in names}
    sd = tempfile.mkdtemp(prefix="ld_gcmd_state_")

    def cli(*argv):
        buf = io.StringIO()
        with patch.dict(os.environ, RM_LIST_DISPATCH_DIR=sd), contextlib.redirect_stdout(buf):
            rc = ld.main(list(argv))
        return rc, buf.getvalue()
    try:
        rc, out = cli("pause", "game", "off", "--why", "lifted in a test")
        chk(lambda: rc == 0 and "control store" in out and CS.setting(names[0]) is False and CS.setting(names[2]) == ""
            and CS.setting(names[3]) is was[names[3]], "`pause game off` switches only the game pause, in the store (%s)"
            % out.strip())
        rc, out = cli("pause", "game", "status")
        chk(lambda: rc == 2 and "UNMEASURED" in out and "game work pause" in out, "status with no reading: the pause and "
            "UNMEASURED for the count (%s)" % out.strip())
        rc, out = cli("pause", "game", "on", "--why", GAME_WHY)
        chk(lambda: rc == 0 and CS.setting(names[0]) is True and CS.setting(names[1]) == GAME_WHY
            and CS.setting(names[2]), "`pause game on` from off writes the reason and stamps `since` (%s)" % out.strip())
        since = CS.setting(names[2])
        cli("pause", "game", "on", "--why", GAME_WHY)
        chk(lambda: CS.setting(names[2]) == since, "a pause already on keeps its `since`")
        rc, out = cli("pause", "off", "--why", "lifted in a test")
        chk(lambda: rc == 0 and CS.setting("ticket_lane.code_review_pause.on") is False and CS.setting(names[0]) is True,
            "`pause off` keeps its words: the code review pause only (%s)" % out.strip())
        with open(os.path.join(sd, "reading.json"), "w", encoding="utf-8") as f:
            json.dump({"at": NOW, "at_pac": "then", "game_pause": {"on": True, "reason": GAME_WHY, "held": 7,
                                                                   "advancing_mods": ["FlowWorks"]}}, f)
        rc, out = cli("pause", "game", "status")
        chk(lambda: rc == 0 and "on" in out and GAME_WHY in out and "7 ticket" in out and "FlowWorks" in out,
            "status prints the pause, its reason, its advancing mods and the held count of the last tick (%s)" % out.strip())
    finally:
        CS.set_values(was, "selftest: put the pause settings back")


# ---- a lane-cause ticket whose cause was seen in two incidents gets one Work run between incidents -------------------
# (item RIMMANDRAKE_OFFER_TWICE_SEEN_LANE_CAUSE_NOTHING_WORKS_IT; page design/specs/2026-11-23-lane-cause-once/boundary.md)

def _lt():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "lane_ticket_under_test", os.path.join(REPO, "src", "RimMandrake", "Utils", "testq", "lane_ticket.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CAUSE = "STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_YVBFTB"
WAITTXT = "steward: waiting for lane cause IDLEEMPTY_YVBFTB (SteveDesktop lane IDLE_EMPTY)"


def _ts(n):
    import time as _t
    return _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime(1_799_000_000 + n))


def _incident(n, t0, live_at_end=False):
    """The ledger events of incident number n starting at offset t0: its alarm, its recovery and the steward's block."""
    ev = []
    if n == 1:
        ev.append({"event": "spawn", "name": CAUSE, "title": "alarm one: lane IDLE_EMPTY since 11:56", "ts": _ts(t0)})
    else:
        ev.append({"event": "unblock", "id": CAUSE, "reason": "steward: lane cause returned", "ts": _ts(t0)})
        ev.append({"event": "note", "id": CAUSE, "text": "steward: lane IDLE_EMPTY again since 18:03 (alarm %d)" % n,
                   "ts": _ts(t0 + 5)})
    if not live_at_end:
        ev.append({"event": "note", "id": CAUSE, "text": "steward: SteveDesktop lane proven again: job J%d DONE" % n,
                   "ts": _ts(t0 + 100)})
        ev.append({"event": "block", "id": CAUSE, "reason": WAITTXT, "ts": _ts(t0 + 110)})
    return ev


def t_a_lane_cause_ticket_seen_in_two_incidents_gets_one_work_run():
    LT = _lt()
    one = _incident(1, 0)
    two = one + _incident(2, 1000)
    three = two + _incident(3, 2000)

    def verdict(events, runs=()):
        return LT.offer(LT.incidents(events), list(runs))[0]
    chk(lambda: verdict(two) == "offer", "two ended incidents and no live incident: offered to the ticket lane")
    chk(lambda: verdict(one) == "blocked" and "1 ended" in LT.offer(LT.incidents(one), [])[1],
        "one ended incident stays blocked by the steward, and says how many ended")
    chk(lambda: verdict(two + _incident(3, 2000, live_at_end=True)) == "live" and verdict(three[:-2] + _incident(4, 3000, True)) == "live",
        "a live incident stays with the steward, however many incidents ended before")
    last2 = LT.incidents(two)["ended"][-1]["at"]
    chk(lambda: verdict(two, [last2 + 30]) == "spent", "a ticket that had its one Work run is not offered again for the same two incidents")
    chk(lambda: verdict(two, [last2 - 5000]) == "offer", "a Work run before the second incident ended is no run between incidents")
    last3 = LT.incidents(three)["ended"][-1]["at"]
    chk(lambda: verdict(three, [last2 + 30]) == "offer" and verdict(three, [last2 + 30, last3 + 30]) == "spent",
        "a third ended incident makes one more offer, and its run spends it")
    chk(lambda: verdict(one + [{"event": "unblock", "id": CAUSE, "ts": _ts(500)}] ) == "live", "a return after the last block is a live incident")
    bad = two[:3] + [dict(two[3], ts="not a time")] + two[4:]
    chk(lambda: LT.offer(LT.incidents(bad), [])[0] == "could_not_look", "an incident record with an unreadable time reads could not look")
    chk(lambda: LT.offer(LT.incidents([{"event": "block", "id": CAUSE, "reason": WAITTXT}] * 2), [])[0] == "could_not_look",
        "a steward block with no time reads could not look, never ended")
    chk(lambda: LT.offer(LT.incidents(None), [])[0] == "could_not_look", "no record at all reads could not look")
    ev = LT.incidents(two)["ended"]
    chk(lambda: len(ev) == 2 and "alarm one" in ev[0]["alarm"] and "alarm 2" in ev[1]["alarm"]
        and "J1 DONE" in ev[0]["recovery"] and "J2 DONE" in ev[1]["recovery"] and ev[0]["at"] < ev[1]["at"],
        "each ended incident keeps its alarm text, its recovery and its end time")
    chk(lambda: verdict(two + [{"event": "block", "id": CAUSE, "reason": "a hand block", "ts": _ts(3000)}]) == "offer",
        "a block that is not the steward's wait ends no incident and starts none")

    # decide: the ticket has no outcome check and is blocked; the offer, and only the offer, launches it
    def row(events, runs=(), blocked=True):
        lc = LT.incidents(events)
        return dec_row({"A": it(state="ready", blocked=blocked, effect=None, verdict=None, lane_cause=lc,
                                blocked_reason=WAITTXT, title="SteveDesktop lane IDLE_EMPTY")},
                       st={"items": {"A": {"attempts": [{"at": r, "unit": "u%d" % k, "model": "opus", "cap": 12, "kind": "lane_cause"}
                                                        for k, r in enumerate(runs)]}}},
                       runs={"A": {"ended": ["u%d" % k for k in range(len(runs))]}})
    r = row(two)
    chk(lambda: r["decision"] == "launch" and r.get("kind") == "lane_cause" and r.get("model") == "opus",
        "decide: two ended incidents read launch, a lane_cause run, opus (case 1)")
    chk(lambda: row(one)["decision"] == "blocked" and "waiting for lane cause" in row(one)["why"],
        "decide: one ended incident reads blocked with the steward's reason (case 2)")
    chk(lambda: row(two + _incident(3, 2000, True))["decision"] == "blocked", "decide: a live incident reads blocked (case 3)")
    chk(lambda: row(two, runs=[last2 + 30])["decision"] == "blocked" and row(three, runs=[last2 + 30])["decision"] == "launch",
        "decide: the one run spends the offer, and a third incident offers one more (case 4)")
    chk(lambda: row(three, runs=[last2 + 30])["why"] != "" and "run 2" in row(three, runs=[last2 + 30])["why"],
        "decide: the second offer is no 'ended with no LEFT OPEN' stop, and counts its own run")
    cnl = dec_row({"A": it(state="ready", blocked=True, effect=None, verdict=None, lane_cause={"unreadable": "ts bad"},
                           blocked_reason=WAITTXT)})
    chk(lambda: cnl["decision"] == "blind" and cnl.get("could_not_look"), "decide: an unreadable incident record reads blind (could not look), never launch")
    plain = dec_row({"A": it(state="ready", blocked=True, effect=None, verdict=None, blocked_reason="owner said wait")})
    chk(lambda: plain["decision"] != "launch", "decide: a blocked ticket with no check and no lane_cause facts is not launched")
    chk(lambda: row(two)["decision"] == "launch" and dec_row({"A": it(state="ready", blocked=True, effect=None, verdict=None,
        lane_cause=LT.incidents(two), blocked_reason=WAITTXT)}, cfg=dict(CFG, enabled=False))["decision"] == "disabled",
        "decide: the lane's own gates still bind an offer")

    # the brief the offered run gets: both incidents' times, alarm text and recovery
    d = LD()
    br = d.lane_cause_brief_text("A", it(state="ready", effect=None, title="SteveDesktop lane IDLE_EMPTY"), dict(r))
    chk(lambda: "alarm one" in br and "alarm 2" in br and "J1 DONE" in br and "J2 DONE" in br and _ts(110) in br,
        "the offered run's brief carries both incidents: end time, alarm text and recovery")
    chk(lambda: "cmd:" not in br and "check holds" not in br, "the offered run's brief names no outcome check (the ticket has none)")

    # gather: the observer keeps the events of a cause ticket; the facts read from them
    op = d.Openings()
    for e in two:
        op.observe(e, None, True)
    op.observe({"event": "note", "id": "SOME_OTHER_ITEM", "text": "x", "ts": _ts(1)}, None, True)
    chk(lambda: list(op.cause_events) == [CAUSE] and len(op.cause_events[CAUSE]) == len(two),
        "the replay observer keeps the events of lane-cause tickets only")
    x = type("X", (), {"id": CAUSE, "blocked": True, "blocked_reason": WAITTXT})()
    chk(lambda: d.lane_cause_facts(x, op) == LT.incidents(two), "lane_cause_facts reads a steward-blocked cause ticket's incidents")
    x2 = type("X", (), {"id": CAUSE, "blocked": False, "blocked_reason": None})()
    x3 = type("X", (), {"id": "RIMMANDRAKE_SOME_OTHER_ITEM_X", "blocked": True, "blocked_reason": WAITTXT})()
    chk(lambda: d.lane_cause_facts(x2, op) is None and d.lane_cause_facts(x3, op) is None,
        "lane_cause_facts reads nothing for a ticket the steward does not hold blocked")
    op.cause_events[CAUSE][2]["ts"] = "garbage"      # the first incident's steward block
    chk(lambda: "unreadable" in (d.lane_cause_facts(x, op) or {}), "lane_cause_facts says could not look when an event time cannot be read")


def t_a_lane_cause_counts_the_incidents_of_its_copies_and_joined_tickets():
    """2026-11-29 (RIMMANDRAKE_JOIN_STEVE_LANE_IDLE_ITEMS_SEVEN_EACH_WAIT_ALONE): STEVE_LANE_UNSTICK_..._HBVIWH_R2 read
    '1 ended incident' while its closed copy HBVIWH had ended three of the same cause, and four copies of one companion
    hold each read 1. The incidents of a cause are those of every ticket of its key (the _R2 copies) and of every
    ticket superseded into it, in ledger order; a copy's own spawn begins a live incident."""
    d = LD()
    R2 = CAUSE + "_R2"
    OTHER = "STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_APBPPZ"

    def inc(item, t0, first=True):
        return [{"event": "spawn", "name": item, "title": "alarm of %s" % item, "ts": _ts(t0)},
                {"event": "note", "id": item, "text": "steward: SteveDesktop lane proven again: job J%d DONE" % t0,
                 "ts": _ts(t0 + 100)},
                {"event": "block", "id": item, "reason": WAITTXT, "ts": _ts(t0 + 110)}]
    op = d.Openings()
    evs = (inc(CAUSE, 0) + [{"event": "close", "id": CAUSE, "ts": _ts(150)}] + inc(OTHER, 200)
           + [{"event": "supersede", "id": OTHER, "by": R2, "ts": _ts(320)}] + inc(R2, 400))
    for e in evs:
        op.observe(e, None, True)
    x = type("X", (), {"id": R2, "blocked": True, "blocked_reason": WAITTXT})()
    lc = d.lane_cause_facts(x, op)
    LT = _lt()
    chk(lambda: lc and len(lc.get("ended") or []) == 3 and not lc.get("live"),
        "a copy counts its key's closed copy and the ticket joined into it: %s" % lc)
    chk(lambda: LT.offer(lc, [])[0] == "offer", "so the copy is offered its one Work run: %s" % (LT.offer(lc, []),))
    live = d.Openings()
    for e in inc(CAUSE, 0) + [{"event": "close", "id": CAUSE, "ts": _ts(150)}, inc(R2, 400)[0]]:
        live.observe(e, None, True)
    chk(lambda: (d.lane_cause_facts(x, live) or {}).get("live") is True,
        "a copy spawned after its closed copy's last block holds a live incident")
    alone = d.Openings()
    for e in inc(R2, 400):
        alone.observe(e, None, True)
    chk(lambda: len((d.lane_cause_facts(x, alone) or {}).get("ended") or []) == 1,
        "a ticket with no copy and nothing joined still counts only its own incidents")


def dec_row(items, iid="A", **kw):
    rows, _launches, _ = run(items, **kw)
    return rows[iid]


# ---- the dead lane run chore (RIMMANDRAKE_REAP_DEAD_LANE_RUN_HOLDS_CLONE_AND_ITEM) ---------------------------------

def _lane_rec(unit, status="launching", age=1000, **kw):
    d = {"unit": unit, "item": "ITEM_" + unit, "status": status, "at": NOW - age, "next_act_owner": "list_dispatch",
         "clone": "/pool/%s.det" % unit}
    d.update(kw)
    return d


def _systemctl(states):
    """A fake systemctl: ActiveState per unit from `states`; a unit not named reads 'active'. "unknown" is a bus
    error (rc 1, no not-found words), which unit_state reads as "unknown"."""
    from subprocess import CompletedProcess

    def run(argv, **kw):
        u = argv[-1]
        st = states.get(u, "active")
        if st == "unknown":
            return CompletedProcess(argv, 1, "", "Failed to connect to bus: No such file or directory")
        if "LoadState" in argv:
            return CompletedProcess(argv, 0, ("not-found" if st == "not-found" else "loaded") + "\n", "")
        return CompletedProcess(argv, 0, ("inactive" if st == "not-found" else st) + "\n", "")
    return run


def _reap_pass(recs, states, st, now):
    reaped = []
    fx = {"records": lambda: list(recs), "runner": _systemctl(states),
          "reap": lambda u: reaped.append(u) or "reaped %s: finish exit 0, return started exit 0" % u}
    said = LD().reap_dead_lane_runs(st, now, fx)
    return reaped, said


def t_a_dead_lane_run_is_finished_and_its_clone_returned():
    """Case 1 (red on the base: no program ended the record, 2:05 to 2:57 AM PST 2026-11-28). A lane run's record reads
    launching past the launch grace, or running, and its unit is dead: the tick finishes it and returns its clone
    (maturation_dispatch.reap_run), once it has been seen dead DEAD_WAIT_S. A run of another owner, a run on another
    host and a finished (killed on purpose) run are not touched."""
    import maturation_dispatch as MD
    recs = [_lane_rec("rm-a", "launching"), _lane_rec("rm-b", "running"),
            _lane_rec("rm-m", "running", next_act_owner="maturation_dispatch"),
            _lane_rec("rm-h", "running", host="SteveDesktop"),
            # the host's own end, copied into this machine's record (remote_live_status): three such records read
            # `dead` on 2026-11-28 and the first build of this chore started their dead clocks
            _lane_rec("rm-hd", "dead", host="SteveDesktop"),
            _lane_rec("rm-k", "finished", result="killed: pipe stop --kill", finish_owed=True)]
    states = {"rm-a": "not-found", "rm-b": "failed", "rm-m": "inactive", "rm-h": "inactive", "rm-hd": "inactive",
              "rm-k": "inactive"}
    st = {}
    first, _ = _reap_pass(recs, states, st, NOW)
    chk(lambda: first == [], "dead lane run: nothing is finished the first time it is seen dead (its own finish may run)")
    later, said = _reap_pass(recs, states, st, NOW + MD.DEAD_WAIT_S)
    chk(lambda: sorted(later) == ["rm-a", "rm-b"],
        "dead lane run: a launching record past the grace and a running record with dead units are finished and "
        "returned; no other owner's, host's or killed run (%s)" % later)
    chk(lambda: sorted(st["reap"]["seen"]) == ["rm-a", "rm-b"],
        "dead lane run: only this machine's launching or running records get a dead clock (%s)" % st["reap"]["seen"])
    chk(lambda: any("reaped rm-a" in x for x in said) and (st.get("reap") or {}).get("said"),
        "dead lane run: the tick says what it reaped (%s)" % said)


def t_reap_opens_no_record_that_the_cache_says_ended():
    """The dead-run chore opened every run record (2,712, 10.1 s of an applied tick, 2026-12-11) to look at the ones that
    can be dead. A record that RECORD_CACHE says ended (same inode) is not opened; a record the cache does not know, or
    whose file was replaced, is. The records it gives are the unended ones the full read gives."""
    import detached_helper as DH
    d = tempfile.mkdtemp(prefix="ld_reapcache_")
    old = os.environ.get("RM_DISPATCHER_STATE")
    os.environ["RM_DISPATCHER_STATE"] = d
    os.environ["RM_LIST_DISPATCH_DIR"] = d
    try:
        DH._RUNS_DIRS.clear()
        recs = [_lane_rec("rm-live", "running"), _lane_rec("rm-end1", "finished"), _lane_rec("rm-end2", "failed"),
                _lane_rec("rm-new", "finished")]
        for r in recs:
            DH.write_record(r)
        ino = lambda u: os.stat(DH.record_path(u)).st_ino  # noqa: E731
        cache = {"rm-end1": [ino("rm-end1"), "ITEM_rm-end1", None], "rm-end2": [ino("rm-end2") + 1, "x", None]}
        LD()._write(os.path.join(d, LD().RECORD_CACHE), {"v": LD().RECORD_CACHE_V, "ended": cache})
        opened = []
        real = DH.read_record
        with patch.object(DH, "read_record", lambda u, *a, **k: opened.append(u) or real(u, *a, **k)):
            got = [r["unit"] for r in LD().reapable_records()]
        chk(lambda: sorted(opened) == ["rm-end2", "rm-live", "rm-new"] and sorted(got) == sorted(opened),
            "the chore opens the records that the cache does not say ended (%s)" % opened)
        full = [r["unit"] for r in DH.all_records() if r["status"] in ("launching", "running")]
        chk(lambda: set(full) <= set(got), "every live-on-disk record is among those it gives (%s, %s)" % (full, got))
        os.remove(os.path.join(d, LD().RECORD_CACHE))
        opened[:] = []
        with patch.object(DH, "read_record", lambda u, *a, **k: opened.append(u) or real(u, *a, **k)):
            got = [r["unit"] for r in LD().reapable_records()]
        chk(lambda: len(opened) == 4, "with no cache every record is opened, as before (%d)" % len(opened))
    finally:
        DH._RUNS_DIRS.clear()
        if old is None:
            os.environ.pop("RM_DISPATCHER_STATE", None)
        else:
            os.environ["RM_DISPATCHER_STATE"] = old


def t_own_live_now_counts_what_holds_a_slot_now():
    """work_router counts this machine's own slots again when the tick's reading is stale (2026-12-24). The count is
    own_live's, of now: live local runs on the items that held a slot at the reading, and each run started since the
    reading unless it is a direct line. An older hand run on no lane item, an ended run and a remote run take no slot. A
    record written since the reading that cannot be read, or a reading that names no slot items, is no count."""
    import detached_helper as DH
    import time
    d = tempfile.mkdtemp(prefix="ld_ownlive_")
    env = {"RM_DISPATCHER_STATE": d, "RM_LIST_DISPATCH_DIR": d}
    with patch.dict(os.environ, env):
        try:
            DH._RUNS_DIRS.clear()
            since = time.time() - 1500

            def put(unit, status="running", at=since - 600, **kw):
                rec = dict(_lane_rec(unit, status), at=at, **kw)
                rec = {k: v for k, v in rec.items() if v is not None}
                DH.write_record(rec)
            put("rm-lane", item="LANE_ITEM")
            put("rm-ended", "finished", item="LANE_ITEM")
            put("rm-dead", item="LANE_ITEM")
            put("rm-remote", item="LANE_ITEM", host="SteveDesktop")
            put("rm-old-hand", item="NO_LANE_ITEM", next_act_owner=None)
            put("rm-new-direct", item="A_DIRECT_LINE", at=since + 60, next_act_owner=None, direct="a known job")
            put("rm-new-hand", item="FILED_SINCE", at=since + 60, next_act_owner=None)
            status = lambda rec, *a, **k: "dead" if rec["unit"] == "rm-dead" else rec["status"]  # noqa: E731
            with patch.object(DH, "live_status", status):
                got = LD().own_live_now(["LANE_ITEM"], since)
                chk(lambda: got.ok and got.value == 2, "own_live_now counts rm-lane and rm-new-hand (%s)" % got)
                none = LD().own_live_now(None, since)
                chk(lambda: not none.ok, "a reading with no slot items is no count (%s)" % none)
                bad = DH.record_path("rm-broken")
                with open(bad, "w", encoding="utf-8") as f:
                    f.write("{")
                os.utime(bad, (since - 900, since - 900))
                old = LD().own_live_now(["LANE_ITEM"], since)
                chk(lambda: old.ok and old.value == 2, "an unreadable record older than the reading blinds nothing (%s)" % old)
                os.utime(bad, None)
                new = LD().own_live_now(["LANE_ITEM"], since)
                chk(lambda: not new.ok, "an unreadable record written since the reading is no count (%s)" % new)
            with patch.object(LD(), "reapable_records", side_effect=OSError("no folder")):
                gone = LD().own_live_now(["LANE_ITEM"], since)
                chk(lambda: not gone.ok, "a folder that cannot be listed is no count (%s)" % gone)
        finally:
            DH._RUNS_DIRS.clear()


def t_a_young_launching_record_is_not_touched():
    """Case 2: a launching record younger than LAUNCH_GRACE_S may not have its unit yet: it is not finished, and its dead
    clock does not start."""
    import detached_helper as DH
    import maturation_dispatch as MD
    recs = [_lane_rec("rm-y", "launching", age=DH.LAUNCH_GRACE_S // 4)]
    st = {"reap": {"seen": {"rm-y": NOW - MD.DEAD_WAIT_S - 1}}}     # even a clock an older tick left
    reaped, _ = _reap_pass(recs, {"rm-y": "not-found"}, st, NOW)
    chk(lambda: reaped == [] and "rm-y" not in (st["reap"].get("seen") or {}),
        "young launching record: not finished, no dead clock (reaped %s, seen %s)" % (reaped, st["reap"].get("seen")))


def t_a_unit_that_cannot_be_read_finishes_nothing():
    """Case 3: systemd cannot be read for the unit: that is no proof of death. Nothing is finished, and the tick says
    could not look."""
    import maturation_dispatch as MD
    recs = [_lane_rec("rm-u", "running")]
    st = {"reap": {"seen": {"rm-u": NOW - MD.DEAD_WAIT_S - 1}}}
    reaped, said = _reap_pass(recs, {"rm-u": "unknown"}, st, NOW)
    chk(lambda: reaped == [] and any("could not look" in x and "rm-u" in x for x in said),
        "unreadable unit: nothing finished, the tick says could not look (reaped %s, said %s)" % (reaped, said))
    chk(lambda: "rm-u" not in (st["reap"].get("seen") or {}),
        "unreadable unit: its old dead clock is dropped, so a later dead reading waits DEAD_WAIT_S again (seen %s)"
        % st["reap"].get("seen"))

    def unlisted():
        raise OSError(5, "Input/output error")
    reaped, st = [], {"reap": {"seen": {"rm-u": NOW - MD.DEAD_WAIT_S - 1}}}
    said = LD().reap_dead_lane_runs(st, NOW, {"records": unlisted, "runner": _systemctl({}),
                                             "reap": lambda u: reaped.append(u) or "reaped"})
    chk(lambda: reaped == [] and any("could not look" in x for x in said),
        "unlistable record folder: nothing finished on an older tick's clock (reaped %s, said %s)" % (reaped, said))


def t_the_tick_runs_the_dead_run_chore():
    """The applied tick calls the chore after its launches, so the next tick offers the ticket again; a dry tick and a
    run-now (--only) tick reap nothing."""
    calls = []
    fx = {"facts": lambda st: {"items": {}, "runs": {}, "other_live": 0}, "account": lambda: (True, ""),
          "reap_chore": lambda st, now, fx: calls.append(now) or ["reaped rm-x: finish exit 0"]}
    with patch.object(LD(), "old_step", lambda *a, **k: {}):
        import codex_lane as CL
        with patch.object(CL, "step", lambda cfg, st, facts, now, fx, apply, account: (facts, [])):
            rd = LD().tick(dict(CFG), True, fx=fx, now=NOW)
            dry = LD().tick(dict(CFG), False, fx=fx, now=NOW + 1)
            only = LD().tick(dict(CFG), True, fx=fx, now=NOW + 2, only=["X"])

            def boom(st, now, fx):
                raise RuntimeError("records gone")
            raised = LD().tick(dict(CFG), True, fx=dict(fx, reap_chore=boom), now=NOW + 3)
    chk(lambda: calls == [NOW] and rd.get("reap") == ["reaped rm-x: finish exit 0"],
        "the applied tick reaps once and the reading says it; the dry tick does not (calls %s, reading %s)"
        % (calls, rd.get("reap")))
    chk(lambda: dry.get("reap") is None and only.get("reap") is None,
        "a dry tick and a run-now (--only) tick reap nothing: reap None (dry %s, only %s)"
        % (dry.get("reap"), only.get("reap")))
    chk(lambda: str((raised.get("reap") or [""])[0]).startswith("could not look") and "records gone" in
        str(raised.get("reap")), "a chore that raises is a could-not-look line, never a lost tick (%s)" % raised.get("reap"))


def t_a_ready_row_says_which_host_would_take_it():
    """promise a-ready-row-says-which-host-would-take-it: each row that reaches the host gate carries host_no, None for a
    host that takes the ticket once it has room, else why it never does; room is not in it. Item
    RIMMANDRAKE_SHOW_NONMOD_COUNT_BY_STATE_FORTY_EIGHT_READ_WORKABLE (2026-11-28: the page could not say how many ready
    tickets SteveDesktop can take)."""
    hcfg = dict(CFG, hosts={"SteveDesktop": {"max_live": 2, "min_left_pct": 5}})
    full = {"SteveDesktop": {"live": 2, "left": 50.0}}
    r, l, _ = run({"A": it(), "B": it(), "C": it()}, cfg=hcfg, hosts=full)
    chk(lambda: r["C"]["decision"] == "slots_full" and r["C"].get("host_no") == {"SteveDesktop": None},
        "a ready row on a full host: the host would take it (%s)" % r["C"].get("host_no"))
    with patch.object(LD(), "switch_refuses", lambda host, i: "SteveDesktop takes no mod work (Pyre)"):
        r, l, _ = run({"A": it(), "B": it(), "C": it()}, cfg=hcfg, hosts=full)
    chk(lambda: "no mod work" in str((r["C"].get("host_no") or {}).get("SteveDesktop")),
        "a ready row its switch refuses: host_no names the switch (%s)" % r["C"].get("host_no"))
    r, l, _ = run({"A": it(needs="bridge")}, cfg=hcfg, hosts={"SteveDesktop": {"live": 0, "left": 50.0}})
    chk(lambda: "needs bridge" in str((r["A"].get("host_no") or {}).get("SteveDesktop")),
        "a ticket that needs Archmagi: host_no says so (%s)" % r["A"].get("host_no"))
    r, l, _ = run({"A": it(blocked=True, blocked_reason="x")}, cfg=hcfg, hosts=full)
    chk(lambda: "host_no" not in r["A"], "a row decided before the host gate carries no host_no")
    # a ready row that a home's bundle hold keeps is ready too: it says which host would take it (seen live 2026-11-28
    # 11:21 AM PST: three bundle_hold rows read UNMEASURED on SteveDesktop's line)
    facts = {"items": {"A": it()}, "runs": {}, "other_live": 0, "hosts": full, "systems": {"A": "pipeline:read-x"}}
    rows, _l = LD()._decide(dict(hcfg), {"items": {}}, facts, NOW, (True, ""), {"pipeline:read-x": "holds for a larger bundle"})
    chk(lambda: rows[0]["decision"] == "bundle_hold" and rows[0].get("host_no") == {"SteveDesktop": None},
        "a bundle_hold row says which host would take it (%s, %s)" % (rows[0]["decision"], rows[0].get("host_no")))
    # The status page reads host_no from the applied tick's reading.json.
    tf = {"items": {"A": it(), "B": it(), "C": it()}, "runs": {}, "other_live": 0, "hosts": full,
          "bundle_handoffs": {}, "close_handoffs": {}}
    fx = {"facts": lambda st: tf, "account": lambda: (True, ""),
          "launch": lambda iid, *a, **k: (0, "DETACHED u-" + iid, "u-" + iid),
          "need": lambda *a: None, "close": lambda *a: (0, ""), "effect": lambda *a: (0, ""),
          "reap_chore": lambda *a: [], "bundle_waits": lambda *a: None}
    with tempfile.TemporaryDirectory(prefix="ld_host_no_") as d, patch.dict(os.environ, RM_LIST_DISPATCH_DIR=d):
        LD().tick(hcfg, apply=True, fx=fx, now=NOW)
        rd = json.loads(Path(d, "reading.json").read_text(encoding="utf-8"))
    chk(lambda: rd["items"]["C"].get("host_no") == {"SteveDesktop": None},
        "the written reading carries host_no (%s)" % rd["items"]["C"])



def t_the_claude_pause_holds_starts_on_both_hosts():
    import contextlib
    import io
    import fresh_reader as FR

    ld = LD()
    pause = {"reason": "save the account", "until": "Wed 2026-12-02 12:00 PM PST"}
    base = dict(CFG, codex_lane={"enabled": True, "whole_first": True, "gemini": True})
    items = {"CLAUDE": it(), "CODEX": it(effect="cmd:python3 x/selftest_example.py"),
             "GEMINI": it(title=FR.title("1234567890", ["x.py"], "maker")),
             "LANDER": it(), "LIVE": it(), "PASS": it(verdict="holds"),
             "ADOPT": it(effect=None, verdict=None, accept="a/b_accept.py", accept_s=1.0)}
    facts = {"items": items, "runs": {"LIVE": {"live": ["u-live"]}}, "load": 0.5, "cores": 8}
    fx = {"facts": lambda st: facts, "account": lambda: (True, "free"),
          "codex_notice": lambda: None, "codex_advice": lambda: {"state": "OK"}, "gemini_available": lambda: True,
          "gemini_first": lambda: False}      # the pause, not Gemini first (selftest_gemini_lane), is tested here
    state = {"codex_lane": {"items": {"LANDER": {"state": "built"}}}}
    with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"RM_LIST_DISPATCH_DIR": d}), \
            patch.object(ld, "switch_refuses", return_value=None):
        Path(d, "state.json").write_text(json.dumps(state), encoding="utf-8")
        for host in ("Archmagi", "SteveDesktop"):
            cfg = dict(base, hosts={"SteveDesktop": {"max_live": 6}} if host == "SteveDesktop" else {})
            facts["hosts"] = {"SteveDesktop": {"live": 0, "left": 50.0}}
            off = ld.tick(dict(cfg, claude_pause=dict(pause, on=False)), False, fx=fx, now=NOW)["items"]
            reading = ld.tick(dict(cfg, claude_pause=dict(pause, on=True)), False, fx=fx, now=NOW)
            on = reading["items"]
            chk(lambda: off["CLAUDE"]["decision"] == "would_launch"
                and (host == "Archmagi" or "Guardian" in off["CLAUDE"]["why"]),
                "%s has room and plans a Claude start with the hold off" % host)
            chk(lambda: on["CLAUDE"]["decision"] == "off" and pause["reason"] in on["CLAUDE"]["why"],
                "%s plans no Claude start with the hold on (got %s)" % (host, on["CLAUDE"]["decision"]))
            for item, decision in (("CODEX", "would_codex"), ("GEMINI", "would_gemini")):
                chk(lambda: on[item]["decision"] == off[item]["decision"] == decision
                    and on[item]["why"] == off[item]["why"], "%s keeps its send plan on %s" % (item, host))
            chk(lambda: off["LANDER"]["decision"] == "would_land" and on["LANDER"]["decision"] == "codex_built"
                and pause["reason"] in on["LANDER"]["why"], "a built result's Sonnet lander waits under the hold")
            chk(lambda: on["LIVE"]["decision"] == "live" and on["PASS"]["decision"] == "would_close",
                "the hold leaves live runs in place and the lane can still close passing checks")
            chk(lambda: on["ADOPT"]["decision"] == off["ADOPT"]["decision"] == "would_adopt",
                "%s preserves acceptance-script adoption during the hold" % host)

            system = "pipeline:pause-fixture"
            judge = it(effect=None, verdict=None, route={"who": "judge", "ask": "rule the work"},
                       judge={"stale": None, "live": False})
            shape = it(effect=None, verdict=None, shape_due=True, shape_why="named")
            routes = (
                ("judge", "JUDGE", {"JUDGE": judge}, {}, "judge"),
                ("Shape", "SHAPE", {"SHAPE": shape}, {}, "intake"),
                ("bundle", "BUNDLE", {"BUNDLE": it()}, {"systems": {"BUNDLE": system}}, "bundle"),
                ("onboarding", "OLD", {}, {"onboard": {"homes": {system: {"members": ["OLD"]}}}}, "bundle"),
            )
            route_cfg = dict(cfg, onboard_classes={"pipeline": "on"})
            for route, iid, tickets, extra, expected in routes:
                open_rows, starts, _ = run(tickets, cfg=dict(route_cfg, claude_pause=dict(pause, on=False)),
                                           hosts=facts["hosts"], **extra)
                row = open_rows.get(iid, {})
                chk(lambda: starts == [iid] and row.get(expected)
                    and (row.get("host") or "Archmagi") == host,
                    "%s plans a Claude %s start with the hold off (%s)" % (host, route, row))
                _, starts, _ = run(tickets, cfg=dict(route_cfg, claude_pause=dict(pause, on=True)),
                                   hosts=facts["hosts"], **extra)
                chk(lambda: not starts, "%s plans no Claude %s start with the hold on (%s)" % (host, route, starts))


def t_the_lane_flags_and_the_claude_pause_live_in_the_store():
    # item RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS: claude_pause and codex_lane's whole_first,
    # gemini and climb sat in list_dispatch.json beside their store-held siblings; they now have one home, step
    # lane-flags, and the lane reads them from it (no file key, no fallback)
    import io
    import contextlib
    import control_settings as CS
    ld = LD()
    # No read of the shipped list_dispatch.json here: the door refuses a test that opens a live settings file
    # (door_reads_hook/live_settings_guard.py), and the frozen input (fixtures/settings/rimflow/list_dispatch.json) keeps
    # both keys because it seeds the test store. That the shipped file holds no copy is the item's own grep acceptance.
    before = ld.load_cfg()["codex_lane"]
    flip = {"ticket_lane.codex_lane.%s" % k: not before[k] for k in ("whole_first", "gemini", "climb")}
    CS.set_values(flip, "selftest: the lane reads its flags from the store")
    after = ld.load_cfg()["codex_lane"]
    chk(lambda: all(after[k] is (not before[k]) for k in ("whole_first", "gemini", "climb")),
        "a lane flag set in the store binds at the next read (%s -> %s)" % (before, after))
    CS.set_values({k: not v for k, v in flip.items()}, "selftest: put the flags back")
    prev_until = CS.setting("ticket_lane.claude_pause.until")
    until = "Thu 2026-12-10 12:00 PM PST"
    try:
        for mode in ("on", "off"):
            with patch.object(ld, "_override_cfg_path", lambda _p: None), contextlib.redirect_stdout(io.StringIO()) as buf:
                rc = ld.main(["pause", "claude", mode, "--why", "selftest %s" % mode])
            if mode == "on":
                CS.set_values({"ticket_lane.claude_pause.until": until}, "selftest: set claude_pause.until")
            reason = ld.claude_pause_reason(ld.load_cfg())
            chk(lambda: rc == 0 and "control store" in buf.getvalue() and CS.setting("ticket_lane.claude_pause.on") is
                (mode == "on") and (
                    CS.setting("ticket_lane.claude_pause.reason") == "selftest on"
                    and (reason or "").startswith("Claude start pause: on")
                    and "selftest on" in (reason or "")
                    and until in (reason or "")
                    if mode == "on" else reason is None),
                "`pause claude %s` writes the store and the lane reads it (%s; %s)" % (mode, buf.getvalue().strip(), reason))
            with tempfile.TemporaryDirectory(prefix="ld_claude_store_") as d, \
                    patch.dict(os.environ, {"RM_LIST_DISPATCH_DIR": d}), \
                    patch.object(ld, "_override_cfg_path", lambda _p: None):
                Path(d, "reading.json").write_text(
                    json.dumps({"at": NOW, "at_pac": "then", "apply": True, "counts": {}, "items": {}}),
                    encoding="utf-8",
                )
                for args in (("pause", "claude", "status"), ("status",)):
                    with contextlib.redirect_stdout(io.StringIO()) as sbuf:
                        src = ld.main(list(args))
                    out = sbuf.getvalue()
                    line = (out.splitlines() or [""])[0]
                    if mode == "on":
                        chk(lambda: src == 0 and line.startswith("Claude start pause: on")
                            and "selftest on" in line and until in line,
                            "`%s` reads the Claude pause reason and end from the store (%r)" % (" ".join(args), line))
                    else:
                        chk(lambda: src == 0 and line == "Claude start pause: off"
                            and "Claude start pause: on" not in out and until not in out,
                            "`%s` reads the Claude pause off from the store without stale end (%r)"
                            % (" ".join(args), line))
    finally:
        CS.set_values({"ticket_lane.claude_pause.until": prev_until}, "selftest: restore claude_pause.until")


def t_an_advancing_mod_path_ticket_starts_at_the_load_line():
    # item RIMMANDRAKE_PASS_ADVANCING_MOD_BLOCKERS_OVER_LOAD_LINE_LIST_WORK_FILLED_IT: on 2026-12-03 a ticket that
    # blocked Ignition's breathing scene read machine_load from 1:59 to 8:51 AM PST (load 18.9, line 17.5) while list
    # tickets had taken the room; and a live bundle of its cause made a second fix of the same cause wait behind it
    P = LD().advancing_path_why
    adv = ["Ignition"]
    chk(lambda: "Ignition" in (P("A", {"mod": None}, {"mod": "Ignition"}, "BUILD_X", adv, {}) or ""),
        "a ticket caused by the work of an advancing mod is on its path")
    chk(lambda: P("A", {"mod": None}, {"mod": "Other"}, "BUILD_X", adv, {}) is None,
        "a ticket caused by the work of a mod that does not advance is not")
    chk(lambda: P("A", {"mod": None}, None, None, adv, {}) is None, "a ticket with no mod tie is not")
    chk(lambda: "BLOCKS" in (P("A", {"mod": None}, None, None, adv, {"A": "Ignition"}) or ""),
        "a ticket that an advancing mod's readiness list marks BLOCKS is on its path")
    chk(lambda: "Ignition" in (P("A", {"mod": None, "heading": ["Ignition"]}, None, None, adv, {}) or ""),
        "a ticket whose title heading names an advancing mod is on its path")
    chk(lambda: "Ignition" in (P("A", {"mod": None, "parent": {"id": "B", "home": "mod:Ignition", "mods": ["Ignition"]}},
                                 None, None, adv, {}) or ""),
        "a ticket whose parent's home is an advancing mod is on its path")
    chk(lambda: P("A", {"mod": None}, {"mod": "Ignition"}, "BUILD_X", None, {}) is None,
        "an advancing list that could not be read puts no ticket on a path (it waits the line, as before)")
    path = "it was caused by BUILD_X, the work of the advancing mod Ignition"
    ml = dict(CFG, machine_load_per_core=1, alarm_load_per_core=2)
    items = {"LIST": it(filed=1.0), "PATH": it(filed=9.0, mod_path=path, urgent=path)}
    rows, l, _ = run(dict(items), cfg=ml, load=18.9, cores=14)
    chk(lambda: rows["PATH"]["decision"] == "launch" and "PATH" in l,
        "at the machine line (load 18.9 on 14 cores) the advancing mod path ticket starts (%s)" % rows["PATH"])
    chk(lambda: rows["LIST"]["decision"] == "machine_load" and "LIST" not in l,
        "and the list ticket does not (%s)" % rows["LIST"].get("decision"))
    chk(lambda: "advancing" in rows["PATH"]["why"] and "18.9" in rows["PATH"]["why"],
        "the path row says why it passed the machine line (%s)" % rows["PATH"]["why"])
    rows, l, _ = run(dict(items), cfg=ml, load=28.0, cores=14)
    chk(lambda: rows["PATH"]["decision"] == "machine_load" and not l,
        "at the alarm line (load 28 on 14 cores) the path ticket waits too: the line of ENOMEM holds every launch")
    rows, l, _ = run(dict(items), cfg=dict(ml, max_live=0), load=18.9, cores=14)
    chk(lambda: rows["PATH"]["decision"] == "machine_load" and not l,
        "over the machine line the path ticket takes only the lane's own slots, none past them")
    rows, l, _ = run(dict(items), cfg=dict(CFG, machine_load_per_core=1), load=18.9, cores=14)
    chk(lambda: rows["PATH"]["decision"] == "machine_load" and not l,
        "with no alarm line the path ticket holds at the machine line, as before")
    two = {"LIST": it(filed=1.0), "PATH": it(filed=9.0, mod_path=path, urgent=path)}
    rows, l, _ = run(two, cfg=dict(CFG, max_live=1), load=1.0, cores=14)
    chk(lambda: l == ["PATH"] and rows["LIST"]["decision"] == "slots_full",
        "one free slot goes to the path ticket before older list work (%s)" % l)
    # one live bundle of its cause does not make a path ticket wait behind an unrelated fix of the same cause
    sysf = {"PATH": "cause:BUILD_X", "LIST": "cause:BUILD_X"}
    rows, l, _ = run({"LIST": it(filed=1.0), "PATH": it(filed=9.0, mod_path=path, urgent=path)}, cfg=CFG, load=1.0,
                     cores=14, systems=dict(sysf), bundles_live={"cause:BUILD_X": "WB-live"})
    chk(lambda: "PATH" in l and (rows["PATH"].get("bundle") or {}).get("system") == "item:PATH",
        "a path ticket whose cause has a live bundle leads its own bundle (%s)" % rows["PATH"])
    chk(lambda: rows["LIST"]["decision"] == "bundle_live",
        "and a list ticket of that cause still waits for the live bundle (%s)" % rows["LIST"].get("decision"))
    rows, l, _ = run({"PATH": it(filed=9.0, mod_path=path, urgent=path)}, cfg=CFG, load=1.0, cores=14,
                     systems={"PATH": "pipeline:x"}, bundles_live={"pipeline:x": "WB-live"})
    chk(lambda: rows["PATH"]["decision"] == "bundle_live",
        "a path ticket of a real home with a live bundle still waits for it: one live bundle per home")
    # gather marks the ticket: a real parent whose paths lie in an advancing mod's folder puts its child on the path
    import contextlib
    import control
    import list_effect as LE
    import model as LM
    ld, _ids, _cfg, pats = _lag_world()
    par, kid, other = "LD_BUILD_IGNITION_PARENT_ITEM", "LD_PIPELINE_FIX_CAUSED_BY_BUILD", "LD_PLAIN_LIST_TICKET_NO_TIE"
    evs = [{"seat": "BENCH", "ts": "2026-12-03T00:00:00Z", "tsn": 1, "event": "file", "id": par, "kind": "task",
            "for": "BENCH", "title": "build src/RimMandrake/Ignition/Source/x.cs"},
           {"seat": "BENCH", "ts": "2026-12-03T00:00:00Z", "tsn": 2, "event": "file", "id": kid, "kind": "task",
            "for": "BENCH", "title": "a lane fix", "effect": "cmd:false", "caused_by": par},
           {"seat": "BENCH", "ts": "2026-12-03T00:00:00Z", "tsn": 3, "event": "file", "id": other, "kind": "task",
            "for": "BENCH", "title": "a list fix", "effect": "cmd:false"}]
    for adv, want in ((["Ignition"], True), ([], False)):
        with tempfile.TemporaryDirectory(prefix="ld_path_") as d, patch.dict(os.environ, RM_DISPATCHER_STATE=d), \
                contextlib.ExitStack() as es:
            for p in pats[1:]:
                es.enter_context(p)
            es.enter_context(patch.object(LE, "_world", lambda observe=None: LM.replay(evs, observe=observe)))
            es.enter_context(patch.object(control, "known_mods",
                                          lambda advancing_only=False, adv=adv: list(adv) if advancing_only else ["Ignition"]))
            g = ld.gather({}, NOW, load_lag_s=90)["items"]
        chk(lambda g=g, want=want: bool("Ignition" in str(g[kid].get("mod_path")) and g[kid].get("urgent")) == want
            and not g[other].get("mod_path"),
            "gather: a ticket caused by Ignition's work reads on its path %s when Ignition %s (got %r, %r)" % (
                "and urgent" if want else "not", "advances" if want else "does not advance",
                g[kid].get("mod_path"), g[other].get("mod_path")))


def t_a_remote_run_is_classed_by_its_hosts_end_at_first_sight():
    """Trial C (design/specs/2026-11-29-one-week-of-mods/trial_c_result.md): a lane run on another host is classed by
    the end its host reported on the tick that first sees it. The cases run in selftest_list_remote_end_first_sight.py,
    in a process of its own, because they set its own state folders and stand in for run_host.remote_status."""
    import subprocess
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                     "selftest_list_remote_end_first_sight.py")],
                       capture_output=True, text=True, timeout=300)  # budget: class=call
    chk(lambda: r.returncode == 0, "a remote run's end is classed at first sight (%s)"
        % (r.stdout + r.stderr).strip().splitlines()[-3:])


def t_a_remote_contradiction_is_not_cached_as_an_end():
    """A version 1 cache can hide a host success indefinitely while the local inode stays the same."""
    import detached_helper as DH
    ld = LD()
    unit = "rm-detached-bench-delayed-cache"
    with tempfile.TemporaryDirectory(prefix="ld_remote_cache_") as d, patch.dict(os.environ, RM_DISPATCHER_STATE=d):
        DH.write_record(_lane_rec(unit, "dead", item="A", host="SteveDesktop", host_end={"status": "running"}))
        path = os.path.join(d, ld.RECORD_CACHE)
        inode = os.stat(DH.record_path(unit)).st_ino
        ld._write(path, {"v": 1, "ended": {unit: [inode, "A", "UNCLASSED"]}})
        end = {"unit": unit, "status": "finished", "result": "success", "ended": NOW - 30, "rc": 0}
        with patch("run_host.remote_status", return_value=("finished", end)) as host:
            runs, _ = ld._runs_kept({"A"}, NOW, 90, keep=True, path=path)
        row = runs.get("A", {})
        chk(lambda: host.called and unit in row.get("ended", []) and unit not in (row.get("system") or {})
            and DH.read_record(unit)["status"] == "finished",
            "the first tick bypasses a version 1 cached death and counts the host success (%s)" % row)


def t_a_done_alarm_item_with_a_clear_reading_clears_its_lane_stop():
    """RIMMANDRAKE_CLEAR_LANE_STOP_WHEN_ALARM_RING_ENDS_WITH_NO_FIX: a done alarm item with ops_watch's clear note
    clears its own stop in state.json (no stop row, no close-fix run, no NEEDS CONDUCTOR line); without ops_watch's
    clear note it does not clear early; a reading-settled open alarm with a stale-guard refusal waits instead of stopping."""
    ld = LD()
    st = {"items": {"A": {"attempts": [{"at": NOW - 86400, "unit": "u-old", "kind": "close_fix", "failed": None}],
                          "close_refused": {"fp": ["cmd:x", 5], "why": "close refused (a guard): is not the test shown failing",
                                            "at": NOW - 600, "ring_n": 2},
                          "told": [1, 5]}}}
    done_clear = it(state="done", verdict="holds", alarm=True, ring_clear=True, ring_n=2,
                    guard_owed=False, reading_settled=True, clear_note="ops_watch: cleared at 2026-12-07T20:20:00Z (k now 0)")
    rows, launches = ld.decide(dict(CFG), st, {"items": {"A": done_clear}, "runs": {}, "other_live": 0}, NOW)
    s = st["items"]["A"]
    chk(lambda: rows[0]["decision"] == "closed" and not rows[0].get("need") and not launches,
        "done+clear alarm item reads closed with no need and no launch (%s)" % rows[0])
    chk(lambda: s.get("attempts") == [] and "close_refused" not in s and "told" not in s
        and len(s.get("cleared") or []) == 1 and s["cleared"][0].get("auto") is True,
        "done+clear alarm item clears its lane stop and archives attempts under auto cleared (%s)" % s)
    chk(lambda: ld.chain_depth("C", {"C": "A"}.get, st) == 1 and ld.chain_grant(s, []) is None,
        "auto-clear preserves chain_depth without acting as a hand chain_grant")
    st_unclear = {"items": {"A": {"attempts": [{"at": NOW - 86400, "unit": "u-old", "kind": "close_fix", "failed": None}],
                                  "close_refused": {"fp": ["cmd:x", 5], "why": "guard", "at": NOW - 600, "ring_n": 2},
                                  "told": [1, 5]}}}
    done_unclear = dict(done_clear, ring_clear=False)
    done_unclear.pop("clear_note", None)
    ld.decide(dict(CFG), st_unclear, {"items": {"A": done_unclear}, "runs": {}, "other_live": 0}, NOW)
    chk(lambda: len(st_unclear["items"]["A"].get("attempts") or []) == 1 and "close_refused" in st_unclear["items"]["A"],
        "done alarm item without ops_watch clear note keeps its stop")
    st_open = {"items": {"A": {"attempts": [{"at": NOW - 86400, "unit": "u-old", "kind": "close_fix", "failed": None}],
                               "close_refused": {"fp": ["cmd:x", 5],
                                                 "why": "close refused (a guard): selftest_x.py at abcdef1 is not the test shown failing",
                                                 "at": NOW - 600, "ring_n": 2}}}}
    open_rs = it(state="ready", verdict="holds", events=5, alarm=True, ring_clear=False, ring_n=2,
                 guard_owed=False, reading_settled=True)
    r_open, l_open = ld.decide(dict(CFG), st_open, {"items": {"A": open_rs}, "runs": {"A": {"ended": ["u-old"]}}, "other_live": 0}, NOW)
    chk(lambda: r_open[0]["decision"] == "alarm_clear_wait" and not r_open[0].get("need") and not l_open,
        "reading-settled open alarm with stale-guard refusal waits in alarm_clear_wait (%s)" % r_open[0])


def t_the_pacific_time_the_lane_prints_follows_the_clock_change():
    import datetime as _dt
    ld = LD()
    summer = _dt.datetime(2027, 7, 1, 19, 0, tzinfo=_dt.timezone.utc).timestamp()    # after 2027-03-14: 12:00 PM PDT
    winter = _dt.datetime(2027, 1, 15, 20, 0, tzinfo=_dt.timezone.utc).timestamp()   # 12:00 PM PST
    chk(lambda: ld.pac(summer) == "2027-07-01 12:00 PM PDT", "pac prints a summer date in Pacific daylight time (%s)" % ld.pac(summer))
    chk(lambda: ld.pac(winter) == "2027-01-15 12:00 PM PST", "pac prints a winter date in Pacific standard time (%s)" % ld.pac(winter))


def _one_gate_tests():
    import selftest_list_dispatch_one_gate as G
    G.FAILS.clear()
    for t in (G.t_a_run_that_ended_by_a_system_cause_is_marked_void_in_place_or_in_a_copy,
              G.t_a_passed_wait_that_names_the_conductor_is_one_take, G.t_intake_reads_a_ticket_with_no_check_one_way,
              G.t_the_gates_after_the_check_refuse_in_one_order, G.t_check_gate_reads_a_check_that_cannot_say_fails,
              G.t_a_ticket_that_decide_parks_is_in_no_bundle,
              G.t_a_run_that_ended_by_a_system_cause_is_not_offered_in_the_tick_that_marks_it,
              G.t_a_ticket_refused_twice_for_one_input_is_offered_and_decide_says_the_rest):
        t()
    return G.FAILS


def t_a_ticket_is_ready_by_one_gate():
    """Promise a-ticket-is-ready-by-one-gate: ready_bundles and decide ask the same gate functions (selftest_list_dispatch_one_gate.py)."""
    fails = _one_gate_tests()
    chk(lambda: not fails, "ready_bundles and decide ask each ticket gate once (%s)" % fails[:3])


def t_one_function_reads_archmagis_room():
    """Promise one-function-reads-archmagis-room: the row, room() and free_room ask archmagi_room (selftest_list_dispatch_one_gate.py)."""
    import selftest_list_dispatch_one_gate as G
    n = len(G.FAILS)
    G.t_archmagi_room_is_one_answer()
    G.t_free_room_reads_the_account_gate()
    chk(lambda: len(G.FAILS) == n, "the room on Archmagi is one answer, and free_room reads the account gate (%s)" % G.FAILS[n:][:3])
    ld = LD()
    cfg = dict(CFG, load_line=8, load_per_run=1, machine_load_per_core=1.0, hosts={})
    facts = {"load": 1.0, "cores": 8, "recent": None, "pool": None, "items": {}, "runs": {}, "other_live": 0}
    held = [{"item": "A", "decision": "slots_full", "why": "held"}]
    ir_open, tell_open = ld.idle_room(None, held, [], cfg, facts, {"A": NOW - 3600}, NOW, account=(True, ""))
    ir_shut, tell_shut = ld.idle_room(None, held, [], cfg, facts, {"A": NOW - 3600}, NOW, account=(False, "gate"))
    chk(lambda: ir_open["free"] == ["Archmagi"] and ir_open["n"] == 1 and bool(tell_open)
        and ir_shut["free"] == [] and ir_shut["n"] == 0 and tell_shut is None,
        "idle_room passes the account gate to free_room: open tells Archmagi, refused tells no free Archmagi slot (%s, %s)"
        % (ir_open, ir_shut))
    with tempfile.TemporaryDirectory(prefix="ld_acc_ir_") as d, patch.dict(os.environ, RM_LIST_DISPATCH_DIR=d):
        base_fx = {"facts": lambda st: dict(facts), "need": lambda *a: None, "reap_chore": lambda *a: [],
                   "bundle_waits": lambda *a: None}
        rd_open = ld.tick(dict(cfg), apply=True, fx=dict(base_fx, account=lambda: (True, "")), now=NOW)
        rd_shut = ld.tick(dict(cfg), apply=True, fx=dict(base_fx, account=lambda: (False, "gate")), now=NOW + 60)
    chk(lambda: (rd_open.get("idle_room") or {}).get("free") == ["Archmagi"]
        and (rd_shut.get("idle_room") or {}).get("free") == [],
        "an applied tick passes its account reading to idle_room (%s, %s)"
        % (rd_open.get("idle_room"), rd_shut.get("idle_room")))


def t_scan_onboard_obeys_router():
    system = 'pipeline:scan-router'
    cfg = dict(CFG, onboard_classes={'pipeline': 'on'})
    ob = {'homes': {system: {'members': ['OLD']}}}
    for provider in ('Gemini', 'Codex'):
        rows, starts, _ = run({'READY': it()}, cfg=cfg, systems={'READY': system}, onboard=ob,
                             router_routes={'READY': {'provider': provider, 'why': 'planned'}})
        chk(lambda: rows['READY']['decision'] == 'router_send' and not starts,
            '%s router send starts no duplicate Claude home (%s)' % (provider, starts))
    rows, starts, _ = run({'READY': it()}, cfg=cfg, systems={'READY': system}, onboard=ob,
                         router_routes={'READY': {'provider': 'Claude', 'why': 'planned'}})
    members = (rows['READY'].get('bundle') or {}).get('members')
    chk(lambda: starts == ['READY'] and members == ['READY', 'OLD'],
        'bound router: the Claude lead takes its old home member (%s, %s)' % (starts, members))
    rows, starts, _ = run({}, cfg=cfg, onboard=ob, router_routes={})
    chk(lambda: not starts, 'bound router: unplanned old home starts no Claude bundle')
    rows, starts, _ = run({}, cfg=cfg, onboard=ob)
    chk(lambda: starts == ['OLD'], 'unbound router preserves standalone onboarding')


def t_scan_live_lane_cause_reads_work():
    lc = _lt().incidents(_incident(1, 0) + _incident(2, 1000))
    ticket = it(state='ready', blocked=True, effect=None, verdict=None, lane_cause=lc,
                blocked_reason=WAITTXT)
    for busy, expected in (({'live': ['u1']}, 'live'), ({'bundle': 'WB-scan'}, 'in_bundle')):
        rows, starts, _ = run({'A': ticket}, st={'items': {'A': {'attempts': [
            {'at': NOW - 10, 'unit': 'u1', 'kind': 'lane_cause'}]}}}, runs={'A': busy})
        r = rows['A']
        chk(lambda: r['decision'] == expected and r.get('live_run') and not starts,
            'offered lane-cause run stays visible as %s (%s)' % (expected, r))
        chk(lambda: LD().row_stage(ticket, r, NOW) == 'work', 'live lane-cause stage is work')


def t_scan_judge_word_boundaries():
    with tempfile.TemporaryDirectory() as root:
        for word in ('redesign/texture', 'underworld/icon.png', 'foo_src/a.py', 'édesign/texture'):
            f = LD().judge_facts('Judge ' + word, root)
            chk(lambda: f['paths'] == [] and f['stale'] is None,
                'judge extracts no invented path from %s (%s)' % (word, f))
        f = LD().judge_facts('Judge design/missing.md', root)
        chk(lambda: f['paths'] == ['design/missing.md'] and f['stale'],
            'judge still holds an actual missing repo path')


def t_scan_failed_bundle_members_wait():
    import work_bundle as WB
    ld = LD()
    def rows(extra_c='bundled', host=None):
        bundle = {'system': 'pipeline:scan', 'members': ['A', 'B', 'C']}
        if host:
            bundle['host'] = host
        return [{'item': 'A', 'decision': 'launch', 'model': 'opus', 'cap': 12, 'bundle': bundle},
                {'item': 'B', 'decision': 'bundled'},
                {'item': 'C', 'decision': extra_c},
                {'item': 'OTHER', 'decision': 'bundled'}]
    records = [(0, {'id': 'WB-ok', 'units': [{'unit': 'u1'}], 'members': ['A', 'B', 'C']}, 'launched', None, 'bundled'),
               (2, 'already live', 'bundle_live', None, 'live'),
               (3, {'decision': 'host_wait', 'launch_out': 'host refused', 'left_out': {'C': 'other lease'}},
                'host_wait', 'SteveDesktop', 'host_left_out'),
               (1, {'id': 'WB-scan', 'launch_out': 'broken', 'left_out': {'C': 'held by live run'}},
                'launch_failed', None, 'live')]
    for rc, rec, expected, host, c_expected in records:
        rr = rows(extra_c='live' if rc == 2 else 'bundled', host=host)
        fn = 'launch_remote' if host else 'launch_bundle'
        with patch.object(WB, fn, return_value=(rc, rec)):
            ld.launch_bundle_row(CFG, {}, rr[0], {'A': it(), 'B': it(), 'C': it()}, NOW, lambda *a: None, rows=rr)
        chk(lambda: rr[0]['decision'] == expected and rr[1]['decision'] == ('bundled' if rc == 0 else expected),
            'failed bundle updates lead and member to %s (%s)' % (expected, rr))
        chk(lambda: rr[2]['decision'] == c_expected,
            'individual %s member retains its decision on %s (%s)' % (c_expected, expected, rr[2]))
        chk(lambda: rr[3]['decision'] == 'bundled', 'unrelated bundle member is unchanged')
    for reason in ('model', 'slots', 'paths'):
        rr = rows(extra_c='live'); rr[0]['decision'] = 'router_send'; rr[0]['why'] = 'planned'
        route = {'provider': 'Gemini', 'model': 'unused'}
        with patch.object(ld, '_validate_plan_model', return_value=('unused', 'high', 'bad' if reason == 'model' else None)), \
             patch.object(ld, 'gemini_slots_full', return_value='full' if reason == 'slots' else None):
            ld.router_sends(CFG, {}, rr, {'A': route}, NOW,
                            {'owned_paths': lambda *a: (_ for _ in ()).throw(ValueError('unreadable'))}, True)
        chk(lambda: rr[0]['decision'] == rr[1]['decision'] == 'router_waits' and rr[2]['decision'] == 'live'
            and rr[3]['decision'] == 'bundled',
            'router %s refusal updates bundled members while keeping live and unrelated rows (%s)' % (reason, rr))


def t_scan_pause_reads_once_per_gather():
    import re
    ld = LD()
    rev_id = 'RIMMANDRAKE_READ_FIX_ABCDEF1234_WITH_FRESH_EYES'
    rev_setting = {'on': True, 'reason': 'fixture review pause', 'id_patterns': list(PAUSE_RX)}
    _, gather = _game_world(
        {'on': True, 'reason': 'fixture pause', 'advancing_mods': []},
        extra={rev_id: ('pipeline:list-dispatch', rev_id, 'cmd:false', '2026-11-27T00:00:00Z')},
    )
    compiled, seen_patterns = [], []
    real_compile = ld.re.compile
    real_review = ld.review_reading

    def spy_compile(pat, *args, **kwargs):
        if pat in PAUSE_RX:
            compiled.append(pat)
        return real_compile(pat, *args, **kwargs)

    def spy_review(iid, facts, patterns):
        seen_patterns.append(list(patterns))
        return real_review(iid, facts, patterns)

    with patch.object(ld, '_pause_setting', side_effect=lambda: dict(rev_setting, id_patterns=list(PAUSE_RX))) as review, \
         patch.object(ld, '_game_pause_setting', wraps=ld._game_pause_setting) as game, \
         patch.object(ld.re, 'compile', side_effect=spy_compile), \
         patch.object(ld, 'review_reading', side_effect=spy_review), \
         patch.object(ld, 'host_facts', return_value={}):
        facts = gather()
        counts = (review.call_count, game.call_count)
        chk(lambda: counts == (1, 1), 'one gather reads each pause once; observed %s' % (counts,))
        chk(lambda: compiled == list(PAUSE_RX) and seen_patterns
            and all(isinstance(p, re.Pattern) for pats in seen_patterns for p in pats),
            'review patterns compile once for the shared reading (compiled=%d, calls=%d)' % (len(compiled), len(seen_patterns)))
        chk(lambda: facts['items'][G_LAUNCH]['off'].startswith(ld.GAME_PAUSE_PREFIX)
            and facts['items'][rev_id]['off'].startswith(ld.PAUSE_PREFIX)
            and not facts['items'][G_PIPE].get('off')
            and (facts.get('pause') or {}).get('held') == 1
            and (facts.get('game_pause') or {}).get('held', 0) >= 1,
            'shared pauses keep review/game holds, published counts, and pipeline exemption')
        review.reset_mock(); game.reset_mock(); compiled.clear(); seen_patterns.clear()
        gather()
        chk(lambda: (review.call_count, game.call_count) == (1, 1) and compiled == list(PAUSE_RX),
            'next gather refreshes both pauses and recompiles once')
    with patch.object(ld, '_pause_setting', side_effect=ValueError('unreadable')) as review, \
         patch.object(ld, '_game_pause_setting', side_effect=ValueError('unreadable')) as game, \
         patch.object(ld, 'host_facts', return_value={}):
        facts = gather()
        chk(lambda: (review.call_count, game.call_count) == (1, 1), 'unreadable pauses are read once per gather')
        chk(lambda: facts['items'][G_LAUNCH].get('off_unreadable')
            and (facts.get('pause') or {}).get('could_not_look')
            and (facts.get('game_pause') or {}).get('could_not_look'),
            'unreadable pauses still hold work blind and publish could_not_look')


def t_scan_game_pause_has_one_decider():
    """_game_paused decides game work once for an intake ticket: an unreadable mod reading holds it blind (slot 1, the
    could-not-look text), never as a plain off; a ticket that is not game work runs game_work once, not twice."""
    ld = LD()
    pause = {'on': True, 'reason': 'fixture pause', 'advancing_mods': ['Ignition']}

    def work(mw):
        return {'home': None, 'group': None, 'live': False, 'mod_work': mw, 'kind': 'task', 'title': 't',
                'effect': None, 'intake': True}
    with patch.object(ld, '_game_pause_setting', return_value=pause):
        why, cnl = ld._game_paused('RIMMANDRAKE_X', work({'unreadable': 'fixture: no mod reading'}))
        chk(lambda: why is None and str(cnl or '').startswith('could not look whether it is game work'),
            'an intake ticket whose mod reading is unreadable is held blind, not off (read %r / %r)' % (why, cnl))
        with patch.object(ld, 'game_work', wraps=ld.game_work) as gw:
            why, cnl = ld._game_paused('RIMMANDRAKE_X', work({'mod': None, 'names': [], 'heading': []}))
            n = gw.call_count
        chk(lambda: (why, cnl, n) == (None, None, 1),
            'a non-game intake ticket is not held and game_work runs once (read %r / %r, %d calls)' % (why, cnl, n))
        why, cnl = ld._game_paused('RIMMANDRAKE_X', work({'mod': 'GimmeSomeSlack', 'names': [], 'heading': []}))
        chk(lambda: str(why or '').startswith(ld.GAME_PAUSE_PREFIX) and 'GimmeSomeSlack' in why and cnl is None,
            'an intake ticket of a waiting mod stays held (read %r / %r)' % (why, cnl))



def t_scan_gather_scans_the_ledger_once_per_question():
    """One gather asks the ledger's refusals and ended runs once each (onboard_facts takes gather's answers), and
    _read_next builds its id set once, not once per ledger event. Measured 2026-12-13 on Archmagi's ledger (115,271
    events): the second WB.refusals + WB.ended_runs cost 0.15 s a tick."""
    import model as LM
    import work_bundle as WB
    ld = LD()
    _, gather = _game_world(None, extra={'RIMMANDRAKE_SCAN_DOING_ONE': ('pipeline:list', 'a doing ticket', 'cmd:false',
                                                                      '2026-11-01T00:00:00Z')})
    with patch.object(WB, 'refusals', wraps=WB.refusals) as ref, \
         patch.object(WB, 'ended_runs', wraps=WB.ended_runs) as ended, \
         patch.object(ld, 'host_facts', return_value={}):
        gather()
        counts = (ref.call_count, ended.call_count)
    chk(lambda: counts[0] <= 1 and counts[1] <= 1,
        'one gather reads refusals and ended runs at most once each; observed %s' % (counts,))
    need_ids = []
    real_set = set

    class CountingSet(set):
        def __init__(self, *a):
            need_ids.append(1)
            real_set.__init__(self, *a)
    st = {'items': {'A': {'attempts': [{'unit': 'u1', 'at': 1.0}]}}}
    evs = [{'id': 'B', 'event': 'note', 'text': 'x', 'ts': '2026-11-01T00:00:00Z'}] * 50
    with patch.object(LM, 'read', return_value=evs), patch('builtins.set', CountingSet):
        ld._read_next(st, ['A'], {'A': {'ended': ['u1']}})
    chk(lambda: len(need_ids) <= 2, '_read_next builds its id set once, not once per event (%d sets for 50 events)'
        % len(need_ids))



def t_scan_a_full_cfg_reads_no_shipped_settings():
    """A cfg that holds a key is not backed by a fresh read of the shipped settings (load_cfg: the settings file and
    five control-store reads, 3.4 ms on Archmagi, 2026-12-13); only a key the cfg leaves out reads them."""
    ld = LD()
    full = dict(ld._shipped(), **CFG)
    items = {"A": it(), "B": it(verdict="unmeasured"), "C": it(effect="cmd:python3 selftest_x.py")}
    with patch.object(ld, 'load_cfg', wraps=ld.load_cfg) as lc:
        rows, launches, _ = run(items, cfg=full)
        ld.pick_model(full, "cmd:python3 selftest_x.py")
        n = lc.call_count
    chk(lambda: launches and n == 0, 'a decide with a full cfg reads the shipped settings 0 times (read %d; launches %s)'
        % (n, launches))
    with patch.object(ld, 'load_cfg', wraps=ld.load_cfg) as lc:
        part = dict(full)
        part.pop("blind_repair_passes")
        ld.check_gate(part, {}, {}, {})
        chk(lambda: lc.call_count == 1, 'a key the cfg leaves out still reads the shipped value (%d)' % lc.call_count)



def t_scan_gather_reads_each_mod_reading_once():
    """One gather reads each ticket's mod reading (mod_work.reading: its prose from disk) once, whichever of its
    routes asks: the ticket loop, a block's age, old_facts, onboard_facts, the join candidates and the parents.
    Measured 2026-12-13 on a dry tick of the live ledger: 3,791 reads, 0.44 s."""
    import collections
    import mod_work as MW
    ld = LD()
    blocked = {'RIMMANDRAKE_SCAN_BLOCKED_OLD': ('', 'an old blocked ticket', None, '2026-10-01T00:00:00Z'),
               'RIMMANDRAKE_SCAN_PRED_OLD': ('', 'its predecessor', None, '2026-10-01T00:00:00Z')}
    ev = [{'id': 'RIMMANDRAKE_SCAN_BLOCKED_OLD', 'event': 'block', 'on': 'RIMMANDRAKE_SCAN_PRED_OLD', 'kind': 'order',
           'reason': 'fixture', 'seat': 'BENCH', 'ts': '2026-10-01T00:00:00Z'}]
    _, gather = _game_world(None, extra=blocked, extra_events=ev)
    seen = collections.Counter()
    real = MW.reading

    def counting(item, *a, **k):
        seen[getattr(item, 'id', None)] += 1
        return real(item, *a, **k)
    with patch.object(MW, 'reading', side_effect=counting), patch.object(ld, 'host_facts', return_value={}):
        gather()
    twice = {i: n for i, n in seen.items() if n > 1}
    chk(lambda: seen and not twice, 'one gather reads each mod reading once (%d tickets read; read again: %s)'
        % (len(seen), twice))



def t_room_is_published_before_launches():
    """A launch must see this tick's room even while ticket results are still from the prior tick."""
    import copy
    import codex_lane as CL
    import maturation_nonmod as MN
    ld = LD()
    prior = {"schema": 1, "apply": True, "at": NOW - 3600, "at_pac": ld.pac(NOW - 3600),
             "items": {"OLD": {"decision": "live"}}, "counts": {"live": 1},
             "machines": {"Archmagi": {"live": 99}}, "launched": []}
    facts = {"items": {}, "runs": {}, "other_live": 0, "load": 1.0, "cores": 4,
             "bundle_handoffs": {}, "close_handoffs": {}}
    fx = {"facts": lambda st: copy.deepcopy(facts), "account": lambda: (True, ""),
          "launch_providers": [], "reap_chore": lambda *a: []}
    for only, previous in ((None, prior), (["MISSING"], prior), (None, None)):
        with tempfile.TemporaryDirectory(prefix="ld_early_room_") as d, \
                patch.object(ld, "sdir", return_value=d):
            path = os.path.join(d, "reading.json")
            if previous:
                ld._write(path, previous)
            seen = []

            def observe(name):
                rd = ld._read(path, {})
                seen.append(name)
                chk(lambda: rd.get("machines_at") == NOW and rd.get("machines") == ld.machine_reading(CFG, facts),
                    "room is published before %s (only=%s)" % (name, only))
                chk(lambda: rd.get("at") == (prior["at"] if previous else NOW)
                    and rd.get("items") == (prior["items"] if previous else {})
                    and (previous is not None or rd.get("partial") is True),
                    "early room preserves dated ticket rows or marks missing rows partial")
                if previous is not None:
                    chk(lambda: rd.get("counts") == previous["counts"],
                        "early room preserves ticket counts before %s (only=%s)" % (name, only))
                page = MN.machines({"lane": rd, "records": []}, NOW)
                chk(lambda: any(MN.pac(NOW) in line for m in page for line in m["lines"]),
                    "the machine page dates room by machines_at")

            def route(*a, **kw):
                observe("router plan")
                return {}, {}

            def step(cfg, st, facts, *a):
                observe("Codex/Gemini starts")
                return facts, []

            def sends(cfg, st, rows, *a, **kw):
                observe("router sends")
                return rows

            def execute(*a):
                observe("Claude execution")

            with patch.object(ld, "router_reading", side_effect=route), \
                    patch.object(ld, "router_binds_on", return_value=(False, "off")), \
                    patch.object(CL, "step", side_effect=step), \
                    patch.object(ld, "router_sends", side_effect=sends), \
                    patch.object(ld, "execute", side_effect=execute):
                final = ld.tick(dict(CFG), apply=True, fx=fx, now=NOW, only=only)
            saved = ld._read(path, {})
            chk(lambda: seen == (["router plan", "router sends", "Claude execution"] if only else
                                 ["router plan", "Codex/Gemini starts", "router sends", "Claude execution"]),
                "all start paths observed")
            chk(lambda: saved.get("machines_at") == NOW and final.get("machines_at") == NOW,
                "the final reading keeps the room measurement date")
            chk(lambda: (saved["at"] == prior["at"] and "OLD" in saved["items"]) if only else
                         (saved["at"] == NOW and saved["items"] == {} and not saved.get("partial")),
                "run-now keeps full ticket rows; a full tick replaces preliminary rows")
            before_dry = Path(path).read_bytes()
            with patch.object(ld, "router_reading", return_value=(None, {})), \
                    patch.object(CL, "step", side_effect=lambda cfg, st, facts, *a: (facts, [])):
                ld.tick(dict(CFG), apply=False, fx=fx, now=NOW + 60, only=only)
            chk(lambda: Path(path).read_bytes() == before_dry, "a dry tick does not publish room")


FIXTURE_MODS = ("Pyrelands", "ExplosiveKnockback", "FlowWorks", "GimmeSomeSlack", "Graffiti", "Contagion", "Ignition",
                "Stillsand", "GelatinousSlime", "HugeThings", "CreatureBehaviors", "LeaningScrub")


def fixture_mod_tree():
    """The mods' folders and their readiness lists come from a fixture: an empty concepts folder and a named list of
    shipping folders. Read live, every tick ran `git log` over the advancing mods' readiness lists (2.7 s a tick, 60% of
    the test's 142 s on SteveDesktop, 2026-12-20), and a mod folder or visit added on main selected this test at the door
    (2026-12-14..20: 128 of its 398 door selections came from a listing of src/RimMandrake or design/concepts). A case
    that reads a mod's records builds its own (RM_CONTROL_CONCEPTS or a root it hands in)."""
    import pipe_off_end as POE
    import visit_first as VF
    root = tempfile.mkdtemp(prefix="ld_repo_")
    concepts = os.path.join(root, "design", "concepts")
    os.makedirs(concepts)
    POE.CONCEPTS = concepts
    os.environ["RM_CONTROL_CONCEPTS"] = concepts
    os.environ["RM_CONTROL_MOD_FOLDERS"] = ",".join(FIXTURE_MODS)
    real = VF.Waits.__init__     # the visit-first reader of a mod's version folder: the fixture's, unless a case names one

    def waits(self, items, root=root, **kw):
        real(self, items, root, **kw)
    VF.Waits.__init__ = waits


def main():
    import selftest_maturation as _SM     # the ledger and run records of its own: no live state, and no 2 s read
    _SM.own_world(tempfile.mkdtemp(prefix="list_dispatch_world_"))   # of them per tick (item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)
    import run_host                      # and no host over ssh: gather() read SteveDesktop's live facts on each tick
    for _h in list(run_host.HOSTS):      # (180 ssh calls, 90 s); the doors stay, at a name that never resolves, and a
        run_host.HOSTS[_h] = "rm-selftest-no-host.invalid"     # case that needs a host's facts hands in its runner
    fixture_mod_tree()
    for t in (t_room_is_published_before_launches,
              t_scan_gather_reads_each_mod_reading_once,
              t_scan_a_full_cfg_reads_no_shipped_settings,
              t_scan_gather_scans_the_ledger_once_per_question,
              t_scan_game_pause_has_one_decider,
              t_scan_pause_reads_once_per_gather,
              t_scan_failed_bundle_members_wait,
              t_scan_judge_word_boundaries,
              t_scan_live_lane_cause_reads_work,
              t_scan_onboard_obeys_router,
              t_decide_is_pure_and_says_why_on_every_row,
              t_the_check_runs_before_every_attempt,
              t_a_check_that_holds_is_not_closed_while_a_run_holds_the_item,
              t_a_lead_takes_the_ready_tickets_of_its_home,
              t_one_work_run_then_one_more_only_on_a_named_next_act,
              t_a_launch_that_never_started_is_not_spent, t_a_list_run_that_died_spends_no_run,
              t_a_stop_names_the_outcome_the_reason_and_the_smallest_act, t_a_close_fix_run_is_told_every_route_to_close,
              t_a_run_carries_a_mod_only_when_mod_work_reads_the_ticket_as_that_mods,
              t_a_title_only_mod_hold_blocks_workshop_and_codex_dispatch,
              t_waits_are_not_launched,
              t_a_block_whose_predecessor_is_done_is_not_a_block,
              t_the_gates_launch_nothing,
              t_the_lane_has_its_own_slots_and_chain_rule,
              t_a_ready_ticket_goes_to_a_host_with_room_first, t_router_places_offline_work_on_open_stevedesktop_when_archmagi_is_at_line,
              t_a_ticket_of_an_archmagi_only_home_runs_on_archmagi,
              t_a_ready_row_says_which_host_would_take_it,
              t_a_chain_counts_only_links_that_a_lane_run_filed,
              t_a_clear_grants_one_run_past_the_chain_stop, t_a_clear_keeps_the_runs_in_the_chain,
              t_a_ticket_at_the_chain_stop_gets_one_take_run, t_the_chain_take_brief_judges_the_loop,
              t_chain_take_check_reads_red_on_an_untaken_chain_stop,
              t_a_clear_is_never_lost_to_a_tick,
              t_the_lane_flags_and_the_claude_pause_live_in_the_store,
              t_the_reading_says_each_machines_room,
              t_the_tick_counts_recent_lane_launches_before_taking_spare_room,
              t_an_unreadable_record_blinds_only_what_it_can_change,
              t_the_run_records_are_read_once,
              t_a_gate_held_on_could_not_look_is_told, t_idle_room_beside_startable_work_is_told,
              t_idle_room_counts_only_a_host_that_takes_the_ticket,
              t_a_raised_item_goes_first,
              t_an_advancing_mod_path_ticket_starts_at_the_load_line,
              t_a_lane_run_on_a_mod_takes_no_mod_slot,
              t_a_lane_run_holds_its_mod_only_on_its_files,
              t_a_passed_wait_gets_one_second_look,
              t_a_shaped_old_item_gets_its_second_look,
              t_a_passed_wait_that_names_the_conductor_gets_one_take_run,
              t_a_window_act_note_keeps_the_wait_for_the_window, t_the_take_brief_carries_evidence_for_ask,
              t_an_owed_ticket_is_not_the_lanes, t_a_direct_line_ticket_is_not_the_lanes, t_an_open_direct_line_is_launched_once_by_one_worker,
              t_a_claimed_item_is_not_the_lanes,
              t_oldest_blocking_item_first,
              t_the_run_owns_no_continuation,
              t_the_tick_files_nothing,
              t_a_heavy_acceptance_script_is_not_adopted,
              t_a_write_that_stands_unlanded_is_not_a_refusal, t_a_refused_close_a_run_can_repair_gets_one_run,
              t_a_dry_tick_writes_nothing,
              t_a_dry_tick_asks_the_router_to_admit_nothing,
              t_a_switched_off_lane_reads_no_launch_room,
              t_the_tick_reads_the_ledger_once,
              t_the_handoff_journal_is_parsed_once_a_tick,
              t_a_state_file_holds_no_empty_ticket_entry,
              t_a_host_row_asks_the_host_for_its_account_only,
              t_one_git_read_primes_every_readiness_time,
              t_the_clone_pool_is_read_when_a_row_would_take_an_archmagi_slot,
              t_no_router_child_for_nothing_to_plan,
              t_only_narrows_the_items_never_the_gates,
              t_a_run_now_tick_keeps_the_whole_lane_reading,
              t_a_mod_ticket_is_not_the_list_pipelines,
              t_each_limit_names_its_danger,
              t_blocked_idle_window_open_is_due,
              t_a_block_with_no_end_ages_whatever_its_needs,
              t_old_no_home_tickets_are_placed_then_named_for_shape,
              t_each_row_says_since_when_it_took_its_decision,
              t_a_judge_route_launches_one_fresh_judge_run,
              t_the_judge_filter_reads_the_ask_against_now,
              t_a_live_check_with_no_game_takes_a_free_game_or_waits,
              t_a_check_that_stays_blind_gets_a_repair_run,
              t_a_check_on_code_the_pointer_holds_back_waits_for_the_pointer,
              t_the_code_review_pause_holds_every_review_ticket,
              t_the_code_review_pause_holds_a_review_by_what_it_is,
              t_the_shipped_pause_names_the_three_kinds_and_only_them,
              t_the_game_work_pause_holds_every_route_of_game_work,
              t_the_game_work_pause_never_holds_pipeline_work,
              t_the_game_pause_command_writes_the_store_and_counts_the_held,
              t_the_claude_pause_holds_starts_on_both_hosts,
              t_a_homeless_game_ticket_waits_during_the_game_work_pause,
              t_a_lane_cause_ticket_seen_in_two_incidents_gets_one_work_run,
              t_a_lane_cause_counts_the_incidents_of_its_copies_and_joined_tickets,
              t_a_dead_lane_run_is_finished_and_its_clone_returned,
              t_reap_opens_no_record_that_the_cache_says_ended,
              t_own_live_now_counts_what_holds_a_slot_now,
              t_a_young_launching_record_is_not_touched,
              t_a_unit_that_cannot_be_read_finishes_nothing,
              t_the_tick_runs_the_dead_run_chore,
              t_a_launch_refused_by_a_live_run_reads_live_and_spends_nothing,
              t_a_launch_refused_for_disk_room_is_a_wait,
              t_a_host_reads_its_clone_room_fresh_at_the_tick,
              t_a_host_row_carries_its_load_and_machine_line,
              t_a_done_alarm_item_with_a_clear_reading_clears_its_lane_stop,
              t_a_remote_run_is_classed_by_its_hosts_end_at_first_sight,
              t_a_remote_contradiction_is_not_cached_as_an_end,
              t_the_pacific_time_the_lane_prints_follows_the_clock_change,
              t_a_ticket_is_ready_by_one_gate,
              t_one_function_reads_archmagis_room):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a promise whose test cannot run is a FAIL, never a crash
            chk(lambda: False, "%s could not run (%s: %s)" % (t.__name__, type(e).__name__, str(e)[:300]))
    print("selftest_list_dispatch: %s (%d fail)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
