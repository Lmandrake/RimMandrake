#!/usr/bin/env python3
"""selftest_fill_game_work_pause.py - the idle filler and the fault-window rerun obey the owner's game work pause.

Item RIMMANDRAKE_BIND_FILLER_TO_GAME_PAUSE_SCARLANDS_RAN_ANYWAY. The failure that happened, 2026-11-29/30: while the game
work pause was on (list_dispatch.py status: "game work is paused ... advancing: Pyrelands, FlowWorks"), the testq filler
queued `Scarlands guard chains=chotrix` 37 times on SteveDesktop, and guard jobs of twelve more mods. The ticket lane
reads the pause (list_dispatch.game_work); the filler did not. Page: design/specs/2026-11-30-testq-filler/boundary.md (each promise there is a t_ test here).

  python3 selftest_fill_game_work_pause.py     every check; exit 1 on any failure

A temp queue, a temp hold list and a temp pause file (RM_GAME_PAUSE_FILE, a list_dispatch.json with its game_work_pause
key) stand in for the real ones; no ssh, ledger or game is touched.
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
TMP = tempfile.mkdtemp(prefix="fill_game_pause_")
os.environ["TESTQ_QUEUE"] = os.path.join(TMP, "q")
os.environ["RIMFLOW_ITEMS"] = os.path.join(TMP, "items")
HOLDS = os.path.join(TMP, "mod_owner_hold.json")
with open(HOLDS, "w") as f:
    json.dump({"holds": []}, f)
os.environ["RM_OWNER_HOLD_FILE"] = HOLDS
os.environ.pop("RM_HOST_SWITCH_FILE", None)      # the host work switch is not this test's: it is not set
PAUSE = os.path.join(TMP, "list_dispatch.json")
os.environ["RM_GAME_PAUSE_FILE"] = PAUSE
NOW = 1795640000.0

import testq as T  # noqa: E402

FAILS = []


def check(ok, what):
    print("%s  %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def pause(on, advancing=("Pyrelands", "FlowWorks")):
    with open(PAUSE, "w") as f:
        json.dump({"game_work_pause": {"on": on, "reason": "one mod at a time (test)", "advancing_mods": list(advancing)}},
                  f)


def stub_rank():
    """What comes after the pause in fill_plan is not this test's: the ranking answers `pick`, and no stager or host-facts
    record holds the lane. A plan that reaches the ranking is a plan the pause passed."""
    T.fill_rank_declared = lambda mod, n, now, today=None: {"verdict": "pick", "pick": ["c1"], "rank": "fix",
                                                            "purpose": "guard", "row_items": {}, "dry": [], "blind": [],
                                                            "text": "would queue %s c1" % mod, "gone": []}
    T.companion_hold = lambda rev="origin/main": None
    T.facts_hold = lambda mod, now: None


def pause_refusal(j):
    """testq's pause door, or a FAIL row (never a crash) on a testq that has none."""
    f = getattr(T, "pause_refusal", None)
    return f(j) if f else {"text": "testq has no pause_refusal"}


def job(mod, by="BENCH", item="RIMMANDRAKE_X"):
    return {"id": "J1", "mod": mod, "selector": {"chains": ["chotrix"]}, "purpose": "guard", "requested_by": by,
            "lane": "stevedesktop", "item": item, "source_sha": "0123456789abcdef0123456789abcdef01234567"}


def quarantined(mod):
    """A done record of an item job that a machine fault window caught a minute ago: the fault-window rerun's input."""
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    return {"job": job(mod), "result": {"outcome": "INVALID", "started": iso(NOW - 120), "finished": iso(NOW - 60)}}


def pause_on():
    pause(True)
    T.ensure_dirs()
    p = T.fill_plan("Scarlands", 4, 200, now=NOW)
    check(p["verdict"] == "game_paused" and "game work is paused" in p["text"] and "Scarlands" in p["text"],
          "pause_on_fill_scarlands_refused: the pause refuses the fill plan of a mod that does not advance: %s"
          % p.get("text"))
    check("Pyrelands" in p["text"] and "FlowWorks" in p["text"], "  and the reason names the advancing mods")
    p = T.fill_plan("FlowWorks", 4, 200, now=NOW)
    check(p["verdict"] == "pick", "pause_on_fill_flowworks_passes: an advancing mod's fill plan passes: %s" % p.get("text"))
    check(T.hold_refusal(job("Pyrelands")) is None,
          "pause_on_submit_pyrelands_passes: a job that a pipeline run submits for an advancing mod passes")
    check(pause_refusal(job("Scarlands", by="Operations.canary")) is None, "an Ops job is not a test: never refused")
    import fault_monitor as FM
    check(FM.rerun_job(quarantined("Scarlands"), now=NOW) is None,
          "pause_on_rerun_scarlands_refused: the fault-window rerun queues no job of a mod that does not advance")
    check(FM.rerun_job(quarantined("FlowWorks"), now=NOW) is not None,
          "  and it queues the same rerun of an advancing mod (the refusal above is the pause's)")
    for f in os.listdir(T.q("pending")):    # the reruns queued above would make the lane busy for the checks below
        os.remove(T.q("pending", f))
    r = pause_refusal(job("Scarlands"))
    check(bool(r) and r.get("clause") == "game_work_pause" and "game work is paused" in r["text"],
          "  and its refusal record names the clause and the pause: %s" % (r or {}).get("text"))


def pause_off():
    pause(False)
    p = T.fill_plan("Scarlands", 4, 200, now=NOW)
    check(p["verdict"] == "pick", "pause_off_fill_scarlands_passes: with the pause off Scarlands fills as before: %s"
          % p.get("text"))
    os.remove(PAUSE)
    with open(PAUSE, "w") as f:
        json.dump({"other": 1}, f)
    p = T.fill_plan("Scarlands", 4, 200, now=NOW)
    check(p["verdict"] == "pick", "a settings file with no game_work_pause key is a pause that is off: %s" % p.get("text"))


def unreadable():
    with open(PAUSE, "w") as f:
        f.write("{ torn")
    for mod in ("Scarlands", "FlowWorks"):
        p = T.fill_plan(mod, 4, 200, now=NOW)
        check(p["verdict"] == "game_paused" and "could not look" in p["text"] and "list_dispatch.json" in p["text"],
              "pause_unreadable_admits_nothing: %s: an unreadable pause admits nothing, and says could not look with "
              "the cause: %s" % (mod, p.get("text")))
    with open(PAUSE, "w") as f:
        json.dump({"game_work_pause": {"on": True, "advancing_mods": "Pyrelands"}}, f)
    p = T.fill_plan("Pyrelands", 4, 200, now=NOW)
    check(p["verdict"] == "game_paused" and "could not look" in p["text"],
          "a malformed pause (advancing_mods not a list) is could not look too: %s" % p.get("text"))


def t_steward_reads_the_pause_as_settled():
    pause(True)
    import steward as ST
    ST.tick_timer_state = lambda: "active"     # the host's real timer is not this test's
    ls = ST.lane_state(NOW, mods=["Scarlands", "Greentide", "TheForge"])
    check(ls["state"] == "GAME_PAUSED" and ls["fault_at"] is None and ls["settled"],
          "steward_pause_settled_not_idle_empty: every mod refused by the pause is a settled state, never IDLE_EMPTY: %s"
          % {k: ls.get(k) for k in ("state", "fault_at", "settled", "reason")})
    with open(HOLDS, "w") as f:
        json.dump({"holds": [{"mod": "Greentide", "date": "2026-11-16", "said": "hold it"}]}, f)
    ls = ST.lane_state(NOW, mods=["Scarlands", "Greentide"])
    check(ls["state"] == "GAME_PAUSED" and ls["fault_at"] is None and ls["settled"],
          "a lane whose mods are each paused or on the owner's hold is settled too: %s" % ls.get("state"))
    with open(HOLDS, "w") as f:
        json.dump({"holds": []}, f)


def t_steward_reads_order_refused_mods_as_settled():
    """STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_YDVPHS, 2026-12-05 21:45Z: the game work pause read off on the
    steward's host, and the one-mod rule refused every mod of the filler's list (fill_plan verdict `held`: "NOT
    ADVANCING: TerminalBiomes is not on"). With no mod at `game_paused`, the steward fell through to IDLE_EMPTY, a fault
    at once, raised the lane at T+30 and woke a repair run for a lane that idled on his order. Here the owner's hold
    stands in for the one-mod rule: both are the same `held` verdict of fill_plan."""
    pause(False)
    import steward as ST
    ST.tick_timer_state = lambda: "active"
    with open(HOLDS, "w") as f:
        json.dump({"holds": [{"mod": m, "date": "2026-11-16", "said": "hold it"} for m in ("Scarlands", "Greentide")]}, f)
    try:
        ls = ST.lane_state(NOW, mods=["Scarlands", "Greentide"])
        check(ls["state"] == "ORDER_HELD" and ls["fault_at"] is None and ls["settled"]
              and "Scarlands" in ls["reason"],
              "steward_order_refused_mods_settled: with the pause off, a lane whose every mod an owner order refuses "
              "(held) is settled, never IDLE_EMPTY: %s" % {k: ls.get(k) for k in ("state", "fault_at", "settled", "reason")})
        ls = ST.lane_state(NOW, mods=["Scarlands", "Greentide", "TheForge"])
        check(ls["state"] != "ORDER_HELD",
              "  a mod that no order refuses keeps the lane's own state: %s" % ls.get("state"))
    finally:
        with open(HOLDS, "w") as f:
            json.dump({"holds": []}, f)


def t_steward_reads_an_order_held_job_as_no_stall():
    """STEVE_LANE_UNSTICK_STALLED_UNOWNED_READY_QWVYRZ, 2026-12-04: a pending GimmeSomeSlack job waited at admission
    because its mod left the advancing list 2 s after it was queued; the steward read READY, a stall, and raised the
    lane at T+31 min and woke a repair run. A job that an owner order holds at admission is not the lane's stall."""
    import steward as ST
    ST.tick_timer_state = lambda: "active"
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    T.ensure_dirs()

    def queue(mod):
        j = dict(job(mod), id="J%s-%s" % (time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(NOW - 3600)), mod.lower()[:6]),
                 submitted=iso(NOW - 3600))
        T.S.dump(j, T.q("pending", j["id"] + ".json"))
        return j["id"]
    pause(True)
    with open(HOLDS, "w") as f:
        json.dump({"holds": [{"mod": "Greentide", "date": "2026-11-16", "said": "hold it"}]}, f)
    cause_without_job = ST.cause_of(ST.lane_state(NOW, mods=["Scarlands"]))
    held = queue("Greentide")
    try:
        ls = ST.lane_state(NOW, mods=["Scarlands"])
        check(ls["state"] == "GAME_PAUSED" and ls["fault_at"] is None and held in (ls.get("held") or [])
              and "held at admission" in ls["reason"] and "Greentide" in ls["reason"],
              "steward_order_held_job_no_stall: a ready job that his hold refuses at admission is no READY stall; the "
              "lane reads what it would read without it, and the reason names the held job: %s"
              % {k: ls.get(k) for k in ("state", "fault_at", "held", "reason")})
        check(ST.cause_of(ls) == cause_without_job,
              "  the held note does not change the lane cause key: %s" % ST.cause_of(ls))
        with open(HOLDS, "w") as f:
            f.write("{ torn")
        ls = ST.lane_state(NOW, mods=["Scarlands"])
        check(ls["state"] == "READY" and ls["fault_at"] == NOW - 3600 + ST.READY_GRACE_S,
              "steward_could_not_look_hold_stays_ready: a refusal that could not look (a torn hold list) is no order: "
              "READY, a fault after the grace: %s" % {k: ls.get(k) for k in ("state", "fault_at", "reason")})
        with open(HOLDS, "w") as f:
            json.dump({"holds": []}, f)
        T.S.dump({held: {"reason": "companion abc not staged on SteveDesktop", "since": iso(NOW - 3000)}},
                 T.q(T.ADMISSION_WAITS))
        ls = ST.lane_state(NOW, mods=["Scarlands"])
        check(ls["state"] == "READY" and "companion abc not staged" in ls["reason"],
              "steward_ready_names_admission_wait: a READY stall names the wait that admission recorded for its job: "
              "%s" % ls["reason"])
    finally:
        os.remove(T.q("pending", held + ".json"))
        if os.path.exists(T.q(T.ADMISSION_WAITS)):
            os.remove(T.q(T.ADMISSION_WAITS))
        with open(HOLDS, "w") as f:
            json.dump({"holds": []}, f)


def t_filler_obeys_the_game_work_pause():
    pause_on()
    pause_off()
    unreadable()


SHA_OLD = "1111111111111111111111111111111111111111"


def done_rec(jid, mod, chain, verdicts, sha=SHA_OLD, finished="2026-11-30T14:50:21Z", outcome="DONE"):
    """A finished filler job of MOD on CHAIN whose rows read VERDICTS (the shape of J20261130T144140Z-defd01)."""
    rows = [{"chain": chain, "row": "%s_row%d" % (chain, i), "verdict": v} for i, v in enumerate(verdicts)]
    counts = {}
    for v in verdicts:
        counts[v] = counts.get(v, 0) + 1
    return {"job": {"id": jid, "mod": mod, "selector": {"chains": [chain]}, "purpose": "guard",
                    "requested_by": "BENCH.filler", "source_sha": sha},
            "result": {"outcome": outcome, "counts": counts, "rows": rows, "started": "2026-11-30T14:42:08Z",
                       "finished": finished},
            "finished": finished}


def fake_git(moved):
    """git for repeat_guard: every sha is readable, origin/main is HEAD2, and `diff --name-only` lists the paths of MOVED
    that fall under the pathspecs asked."""
    def g(*args):
        if args[0] == "cat-file":
            return ""
        if args[0] == "rev-parse":
            return "2222222222222222222222222222222222222222"
        if args[0] == "diff":
            specs = list(args[args.index("--") + 1:])
            return "\n".join(f for f in moved if any(f == p or f.startswith(p.rstrip("/") + "/") for p in specs))
        return None
    return g


def t_no_rerun_of_a_same_result_selection():
    import repeat_guard as RG
    real = RG.git
    recs = [done_rec("J20261130T144140Z-defd01", "Scarlands", "chotrix", ["PASS", "UNMEASURED", "UNMEASURED"])]
    try:
        RG.git = fake_git([])
        held = T.repeat_holds("Scarlands", None, recs, done=True)
        why = held.get("chotrix") or ""
        check("chotrix" in held and "DONE" in why and "not PASS" in why and "runs again after a commit" in why,
              "no_rerun_of_a_same_result_selection: a chain whose last job ended DONE with two rows UNMEASURED, source "
              "and harness unchanged, is held, and the reason names what lets it run again: %s" % why)
        RG.git = fake_git(["src/RimMandrake/Scarlands/northstar/chotrix.py"])
        held = T.repeat_holds("Scarlands", None, recs, done=True)
        check("chotrix" not in held, "  after a change in the mod's source it is queued again: %s" % held)
        RG.git = fake_git(["src/RimMandrake/Utils/modcheck/runner.py"])
        held = T.repeat_holds("Scarlands", None, recs, done=True)
        check("chotrix" not in held, "  after a change in the test harness (repeat_guard.HARNESS) it is queued again")
        RG.git = fake_git(["src/RimMandrake/Greentide/Defs/x.xml", "design/notes.md"])
        held = T.repeat_holds("Scarlands", None, recs, done=True)
        check("chotrix" in held, "  a change in another mod or in prose does not release it")
        passed = [done_rec("J2", "Scarlands", "chotrix", ["PASS", "PASS"])]
        RG.git = fake_git([])
        check(not T.repeat_holds("Scarlands", None, passed, done=True), "  a chain whose last job PASSED every row is not this rule's (the gap scan never ranks it)")
        check("chotrix" not in T.repeat_holds("Scarlands", None, recs),
              "  a submit (repeat_holds without done) is not refused by this rule: a pipeline run or a person may rerun")
        real_tags, T.tagged_repeats = T.tagged_repeats, lambda mod, chains: {"chotrix"}
        try:
            held = T.repeat_holds("Scarlands", None, recs, done=True)
        finally:
            T.tagged_repeats = real_tags
        check("chotrix" not in held, "  a kind B or C chain with runs left on its code version (tagged_repeats) may repeat")
        RG.git = lambda *a: None
        held = T.repeat_holds("Scarlands", None, recs, done=True)
        check("chotrix" not in held, "  a source sha this checkout cannot read holds nothing (blind, never a silent hold)")
        RG.git = fake_git([])
        import gaps
        seen, real_rank, real_records = {}, gaps.rank, T.records

        def rank(mod, n, now, recs_, dry, exclude=()):
            seen["exclude"] = set(exclude)
            return {"rank": None, "pick": [], "purpose": None, "row_items": {}, "dry": [], "held": {}, "ident": {},
                    "counts": {r: 0 for r in gaps.RANKS}, "flaky": [], "blind": [], "why": "", "all_dry": False,
                    "text": "nothing owed"}
        gaps.rank, T.records = rank, (lambda st: recs if st == "done" else [])
        try:
            plan = T.fill_rank("Scarlands", 4, NOW)
        finally:
            gaps.rank, T.records = real_rank, real_records
        check("chotrix" in seen.get("exclude", ()) and "chotrix" in (plan.get("repeat_hold") or {}),
              "  the filler's ranking excludes the held chain, so the filler does not queue it: %s" % plan.get("text"))
    finally:
        RG.git = real


def main():
    stub_rank()
    t_filler_obeys_the_game_work_pause()
    t_steward_reads_the_pause_as_settled()
    t_steward_reads_order_refused_mods_as_settled()
    t_steward_reads_an_order_held_job_as_no_stall()
    t_no_rerun_of_a_same_result_selection()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
