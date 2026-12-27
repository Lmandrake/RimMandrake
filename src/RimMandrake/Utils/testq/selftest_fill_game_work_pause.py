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
import atexit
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
sys.path.insert(0, os.path.dirname(HERE))
TMP = tempfile.mkdtemp(prefix="fill_game_pause_")
atexit.register(shutil.rmtree, TMP, True)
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
        RG.git = fake_git(["src/RimMandrake/bridgetools/JawaBench.BridgeTools/Bridge.cs"])
        held = T.repeat_holds("Scarlands", None, recs, done=True)
        check("chotrix" not in held, "  a companion-source-only change releases the DONE hold")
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


def t_named_merge_commit_releases_merged_red_hold():
    """A repair made while resolving a merge must count as a named fix."""
    import repeat_guard as RG

    item = "RIMMANDRAKE_REPAIR_FLOWWORKS_HARNESS_SEVEN_RED_OR_BLIND_ROWS"
    path = "src/RimMandrake/Utils/modcheck/runner.py"
    with tempfile.TemporaryDirectory(dir=TMP) as repo:
        def git(*args):
            result = subprocess.run(["git", "-C", repo, "-c", "user.name=Selftest",
                                     "-c", "user.email=selftest@example.invalid", "-c", "commit.gpgSign=false",
                                     *args], capture_output=True, text=True)
            if result.returncode:
                raise RuntimeError("git %s: %s" % (args[0], result.stderr))
            return result.stdout.strip()

        git("init", "-b", "main")
        filename = os.path.join(repo, path)
        os.makedirs(os.path.dirname(filename))

        def commit(content, message):
            with open(filename, "w", encoding="utf-8") as f:
                f.write(content + "\n")
            git("add", "--", path)
            git("commit", "-m", message)
            return git("rev-parse", "HEAD")

        since = commit("base", "failing run source")
        git("checkout", "-b", "side")
        side = commit("side", "side change")
        git("checkout", "main")
        first = commit("main", "main change")
        resolved = commit("fixed", "prepare resolved tree")
        merged = git("commit-tree", resolved + "^{tree}", "-p", first, "-p", side, "-m", item + ": fix runner")
        git("update-ref", "refs/remotes/origin/main", merged)
        check(RG._targeted_fix_landed(since, item, [path], git) is True,
              "  named merge resolution changing the harness releases the merged-red hold")


def t_filler_holds_chain_merged_into_open_repair_three_days():
    """RIMMANDRAKE_ROUTE_UNWORKED_REPAIR_ITEM_FILLER_REDS_DAILY: when the findings judge merges a failing chain's reds
    into the same open repair item (proposed/ready/doing) on 3 distinct UTC days within 7 days, the idle filler holds
    that chain even after unrelated mod/harness commits, until the repair moves or a later run has no FAIL rows."""
    import findings_fold as FF
    import gaps
    import repeat_guard as RG

    class Item:
        def __init__(self, state):
            self.state = state

    class World:
        def __init__(self, items):
            self.items = items

    rules = FF.load_rules()
    mod, chain = "FlowWorks", "core_live_rows"
    d1_text = "pulse-0 vector != oracle (depth 12)"
    d2_text = "pulse-0 vector != oracle (depth 19)"
    d3_text = "rain leaves E6_open at 0 vs expected 1"
    sig1 = FF.signature(FF.row_key(mod, chain, "E6_rain_fills_unroofed", d1_text, rules))
    sig2 = FF.signature(FF.row_key(mod, chain, "E6_rain_fills_unroofed", d2_text, rules))
    sig3 = FF.signature(FF.row_key(mod, chain, "E4_engine_on_scheduled", d3_text, rules))

    def fail_rec(jid, rows_spec, sha=SHA_OLD, finished="2026-12-10T19:15:57Z", outcome="DONE"):
        rows = [{"chain": chain, "row": r, "verdict": v, "detail": d} for r, v, d in rows_spec]
        counts = {}
        for _, v, _ in rows_spec:
            counts[v] = counts.get(v, 0) + 1
        return {"job": {"id": jid, "mod": mod, "selector": {"chains": [chain]}, "purpose": "fix",
                        "requested_by": "BENCH.filler", "source_sha": sha},
                "result": {"outcome": outcome, "counts": counts, "rows": rows, "started": finished,
                           "finished": finished},
                "finished": finished}

    recs = [
        fail_rec("J20261207T031921Z-aa0001", [("E6_rain_fills_unroofed", "FAIL", d1_text)],
                 finished="2026-12-07T03:37:00Z"),
        fail_rec("J20261207T153311Z-aa0002", [("E6_rain_fills_unroofed", "FAIL", d2_text)],
                 finished="2026-12-07T15:46:00Z"),
        fail_rec("J20261209T230358Z-aa0003", [("E4_engine_on_scheduled", "FAIL", d3_text),
                                              ("E2_channels", "PASS", "")],
                 finished="2026-12-09T23:18:00Z"),
    ]

    def mk_dec(sig, into, ts, kind="merge"):
        d = {"sig": sig, "as": kind, "by": "BENCH", "ts": ts, "why": "test decision"}
        if into is not None:
            d["into"] = into
        return d

    item_id = "RIMMANDRAKE_REPAIR_FLOWWORKS_HARNESS_SEVEN_RED_OR_BLIND_ROWS"
    decs_3days = [
        mk_dec(sig1, item_id, "2026-12-07T15:25:32Z"),
        mk_dec(sig2, item_id, "2026-12-08T15:21:15Z"),
        mk_dec(sig3, item_id, "2026-12-10T15:22:23Z"),
    ]
    dec_file = os.path.join(TMP, "merged_red_decisions.jsonl")

    def write_decs(lines):
        with open(dec_file, "w", encoding="utf-8") as fh:
            for line in lines:
                fh.write(json.dumps(line, sort_keys=True) + "\n")

    def git_with_commits(moved_paths, commits=()):
        """Fake git: MOVED_PATHS for diff, COMMITS = [(hash, msg, [touched_paths])] for log/show/diff-tree."""
        def g(*args):
            cmd = args[0]
            if cmd == "cat-file":
                return ""
            if cmd == "rev-parse":
                return "2222222222222222222222222222222222222222"
            if cmd == "diff":
                specs = list(args[args.index("--") + 1:])
                return "\n".join(f for f in moved_paths if any(f == p or f.startswith(p.rstrip("/") + "/") for p in specs))
            if cmd == "log":
                needle = next((a[len("--grep="):] for a in args if a.startswith("--grep=")), "")
                specs = list(args[args.index("--") + 1:]) if "--" in args else []
                hits = []
                for h, msg, paths in commits:
                    if needle and needle not in msg:
                        continue
                    if specs and not any(f == p or f.startswith(p.rstrip("/") + "/") for f in paths for p in specs):
                        continue
                    hits.append(h)
                return "\n".join(hits)
            if cmd == "show":
                h = args[-1]
                return next((msg for hh, msg, _ in commits if hh == h), "")
            if cmd == "diff-tree":
                specs = list(args[args.index("--") + 1:]) if "--" in args else []
                h = args[args.index("--") - 1] if "--" in args else args[-1]
                paths = next((ps for hh, _, ps in commits if hh == h), [])
                return "\n".join(f for f in paths if not specs or any(f == p or f.startswith(p.rstrip("/") + "/") for p in specs))
            return None
        return g

    real_git = RG.git
    real_ledger = gaps.ledger
    prev_dec_env = os.environ.get("FINDINGS_FOLD_DECISIONS")
    os.environ["FINDINGS_FOLD_DECISIONS"] = dec_file
    items_box = [{item_id: Item("proposed")}]
    gaps.ledger = lambda: (None, [], World(items_box[0]))
    try:
        write_decs(decs_3days)
        # 1. Held even when an unrelated commit touched the mod (done_hold alone would release it)
        RG.git = git_with_commits(["src/RimMandrake/FlowWorks/Source/Unrelated.cs"], commits=[])
        held = T.repeat_holds(mod, None, recs, done=True)
        why = held.get(chain) or ""
        check(chain in held and item_id in why and "proposed" in why and "3 day" in why and "runs again" in why,
              "filler_holds_chain_merged_into_open_repair_three_days: 3 distinct merge days in 7 into proposed item "
              "holds chain even after unrelated mod commits, naming item/state/days/release: %s" % why)

        # 2. One signature re-merged on 3 distinct days in 7 also holds
        write_decs([
            mk_dec(sig1, item_id, "2026-12-07T15:25:32Z"),
            mk_dec(sig1, item_id, "2026-12-08T15:21:15Z"),
            mk_dec(sig1, item_id, "2026-12-10T15:22:23Z"),
        ])
        check(chain in T.repeat_holds(mod, None, recs, done=True),
              "  one signature re-merged on 3 distinct days in 7 also holds the chain")

        # 3. Also holds across ready and doing (all pre-fix cover_states)
        write_decs(decs_3days)
        for st in ("ready", "doing"):
            items_box[0] = {item_id: Item(st)}
            check(chain in T.repeat_holds(mod, None, recs, done=True),
                  "  open pre-fix state %s still holds the chain" % st)
        items_box[0] = {item_id: Item("proposed")}

        # 4. fill_rank excludes the held chain and records it in repeat_hold
        seen, real_rank, real_records = {}, gaps.rank, T.records

        def rank(mod_, n, now, recs_, dry, exclude=()):
            seen["exclude"] = set(exclude)
            return {"rank": None, "pick": [], "purpose": None, "row_items": {}, "dry": [], "held": {}, "ident": {},
                    "counts": {r: 0 for r in gaps.RANKS}, "flaky": [], "blind": [], "why": "", "all_dry": False,
                    "text": "nothing owed"}
        gaps.rank, T.records = rank, (lambda st: recs if st == "done" else [])
        try:
            plan = T.fill_rank(mod, 4, NOW)
        finally:
            gaps.rank, T.records = real_rank, real_records
        check(chain in seen.get("exclude", ()) and chain in (plan.get("repeat_hold") or {}),
              "  fill_rank excludes the merged-red held chain: %s" % plan.get("text"))

        # 5. Submit (done=False) is never refused by merged_red_hold
        check(chain not in T.repeat_holds(mod, [chain], recs, done=False),
              "  explicit submit (repeat_holds without done) is never refused by merged_red_hold")

        # 6. Fewer than 3 distinct days in 7 -> NOT held (2 days with 5 merges; or 3 days > 7 days apart)
        write_decs([
            mk_dec(sig1, item_id, "2026-12-07T10:00:00Z"),
            mk_dec(sig2, item_id, "2026-12-07T15:00:00Z"),
            mk_dec(sig3, item_id, "2026-12-08T10:00:00Z"),
            mk_dec(sig1, item_id, "2026-12-08T15:00:00Z"),
        ])
        check(chain not in T.repeat_holds(mod, None, recs, done=True),
              "  only 2 distinct UTC days in 7 (even 4 merges) does not hold")
        write_decs([
            mk_dec(sig1, item_id, "2026-11-14T15:00:00Z"),
            mk_dec(sig2, item_id, "2026-11-22T15:00:00Z"),
            mk_dec(sig3, item_id, "2026-11-23T15:00:00Z"),
        ])
        check(chain not in T.repeat_holds(mod, None, recs, done=True),
              "  3 distinct days spread past a 7-day window (max 2 in 7) does not hold")

        # 7. undo or retire drops active days below 3; memory annotation preserves merge
        write_decs(decs_3days + [mk_dec(sig3, None, "2026-12-10T16:00:00Z", kind="undo")])
        check(chain not in T.repeat_holds(mod, None, recs, done=True),
              "  undo of day-3 merge leaves 2 active days and releases the hold")
        write_decs(decs_3days + [mk_dec(sig3, None, "2026-12-10T16:00:00Z", kind="retire")])
        check(chain not in T.repeat_holds(mod, None, recs, done=True),
              "  later retire on day-3 sig leaves 2 active days and releases the hold")
        write_decs(decs_3days + [
            mk_dec(sig3, "infrastructure/state/facts/operations.md:140", "2026-12-10T16:00:00Z", kind="memory"),
            mk_dec(sig3, None, "2026-12-10T16:05:00Z", kind="undo"),
        ])
        check(chain in T.repeat_holds(mod, None, recs, done=True),
              "  memory annotation and undo of memory keep the standing merge active")

        # 8. Leaving pre-fix states releases the hold; standing lane_item never holds
        write_decs(decs_3days)
        for st in ("built", "validated", "done", "dropped", "superseded"):
            items_box[0] = {item_id: Item(st)}
            check(chain not in T.repeat_holds(mod, None, recs, done=True),
                  "  repair item in state %s releases the hold" % st)
        items_box[0] = {}
        check(chain not in T.repeat_holds(mod, None, recs, done=True),
              "  absent repair item releases the hold")
        lane_item = rules["lane_item"]
        items_box[0] = {lane_item: Item("proposed")}
        write_decs([
            mk_dec(sig1, lane_item, "2026-12-07T15:25:32Z"),
            mk_dec(sig2, lane_item, "2026-12-08T15:21:15Z"),
            mk_dec(sig3, lane_item, "2026-12-10T15:22:23Z"),
        ])
        check(chain not in T.repeat_holds(mod, None, recs, done=True),
              "  standing lane_item never holds a chain")

        # 9. Targeted code commit naming the item releases; non-code/selftest/prefix-collision commits do NOT
        items_box[0] = {item_id: Item("proposed")}
        write_decs(decs_3days)
        RG.git = git_with_commits(
            ["src/RimMandrake/FlowWorks/Source/Unrelated.cs"],
            commits=[("c1", "findings judge: merge into %s" % item_id,
                      ["infrastructure/state/findings/decisions.jsonl",
                       "src/RimMandrake/FlowWorks/selftest_foo.py",
                       "src/RimMandrake/FlowWorks/README.md"])],
        )
        check(chain in T.repeat_holds(mod, None, recs, done=True),
              "  commit naming item that touches only decisions/selftest/prose does not release hold")
        RG.git = git_with_commits(
            ["src/RimMandrake/FlowWorks/Source/Unrelated.cs"],
            commits=[("c2", "%s_2: fix something else" % item_id, ["src/RimMandrake/FlowWorks/validation.py"])],
        )
        check(chain in T.repeat_holds(mod, None, recs, done=True),
              "  commit naming %s_2 (prefix collision, not whole token) does not release hold" % item_id)
        RG.git = git_with_commits(
            ["src/RimMandrake/FlowWorks/Source/Unrelated.cs"],
            commits=[("c3", "%s: repair pulse-0 sync" % item_id, ["src/RimMandrake/FlowWorks/validation.py"])],
        )
        check(chain not in T.repeat_holds(mod, None, recs, done=True),
              "  targeted non-inert code commit naming the item releases the hold")

        # 10. Later DONE run with no FAIL rows releases; UNMEASURED-only run is not merged_red_hold's
        RG.git = git_with_commits(["src/RimMandrake/FlowWorks/Source/Unrelated.cs"], commits=[])
        recs_pass = recs + [fail_rec("J20261211T100000Z-aa0004", [("E6_rain_fills_unroofed", "PASS", "")],
                                     finished="2026-12-11T10:00:00Z")]
        check(chain not in T.repeat_holds(mod, None, recs_pass, done=True),
              "  later DONE run with no FAIL rows releases the hold")
        recs_unm = recs + [fail_rec("J20261211T110000Z-aa0005", [("E6_rain_fills_unroofed", "UNMEASURED", "gap")],
                                    finished="2026-12-11T11:00:00Z")]
        check(chain not in T.repeat_holds(mod, None, recs_unm, done=True),
              "  later DONE run with only UNMEASURED rows (no FAIL) is not held by merged_red_hold")

        # 11. Blind inputs (unreadable ledger, git error, corrupt decisions) hold nothing
        gaps.ledger = lambda: (_ for _ in ()).throw(RuntimeError("ledger unreadable"))
        check(chain not in T.repeat_holds(mod, None, recs, done=True),
              "  unreadable ledger holds nothing (never a silent hold)")
        gaps.ledger = lambda: (None, [], World(items_box[0]))
        RG.git = lambda *a: None
        check(chain not in T.repeat_holds(mod, None, recs, done=True),
              "  unreadable git/source sha holds nothing (blind, never a silent hold)")
        RG.git = git_with_commits(["src/RimMandrake/FlowWorks/Source/Unrelated.cs"], commits=[])
        with open(dec_file, "w", encoding="utf-8") as fh:
            fh.write("{corrupt json\n")
        check(chain not in T.repeat_holds(mod, None, recs, done=True),
              "  corrupt decisions file does not crash or silently hold")
    finally:
        RG.git = real_git
        gaps.ledger = real_ledger
        if prev_dec_env is None:
            os.environ.pop("FINDINGS_FOLD_DECISIONS", None)
        else:
            os.environ["FINDINGS_FOLD_DECISIONS"] = prev_dec_env


def t_steward_reads_worker_held_games_as_no_stall():
    """STEVE_LANE_UNSTICK_STALLED_UNOWNED_READY_QWVYRZ_R2, 2026-12-11: both Steve1 and Steve2 were held by live BENCH
    runs via host_guard, so worker.py start returned EX_BUSY with deferred=True and busy_with='guard: BENCH (...)'.
    admit logged it and returned without recording the hold; games_reading reported both games idle and steward cried
    READY and spawned a false alarm. When every eligible Steve game is held outside testq (guard or pipe hold), the
    steward reads HELD (not READY, settled), games_reading marks each game held with free_beside_work=[], and fill_plan
    reads busy. A free game beside work, a non-deferred busy worker, or a stopped tick still flags as before."""
    import steward as ST
    ST.tick_timer_state = lambda: "active"
    pause(False)
    with open(HOLDS, "w") as f:
        json.dump({"holds": []}, f)
    T.ensure_dirs()
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    jid = "J%s-wh01" % time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(NOW - 3600))
    j = dict(job("FlowWorks"), id=jid, schema=T.S.JOB_SCHEMA, submitted=iso(NOW - 3600), profile="minimal", priority=40)
    T.S.dump(j, T.q("pending", jid + ".json"))
    open(T.q("steve2.on"), "w").close()
    real_wf = T.worker_for
    real_comp = T.companion_unready
    real_snap = T.snapshot_stop
    real_pend_ref = T.pending_refusals
    T.companion_unready = lambda cand, probe: None
    T.snapshot_stop = lambda now=None: None
    T.pending_refusals = lambda cands: {}
    calls = []

    def fake_workers(resp_by_host):
        def wf(host):
            def call(args, stdin=None, timeout=None):
                calls.append((host, list(args)))
                return resp_by_host[host]
            return call
        return wf

    try:
        # 1. Older worker.py (no deferred_by on status): EX_BUSY with deferred=True from start records the hold on both games
        T.worker_for = fake_workers({
            T.STEVE: (T.EX_BUSY, {"state": "busy", "busy_with": "guard: BENCH (quiet test maps)", "deferred": True}),
            T.STEVE2: (T.EX_BUSY, {"state": "busy", "busy_with": "guard: BENCH (FlowWorks visit 3)", "deferred": True}),
        })
        T.admit({"busy": False}, host=T.STEVE)
        T.admit({"busy": False}, host=T.STEVE2)
        T.games_reading()
        ls = ST.lane_state(NOW, mods=["FlowWorks"])
        sg = T.read_json(T.q("steve_games.json")) or {}
        check(ls["state"] == "HELD" and ls["fault_at"] is None and ls["settled"]
              and "quiet test maps" in ls["reason"] and "FlowWorks visit 3" in ls["reason"],
              "steward_worker_held_both_games_no_stall: both games deferred by host_guard -> HELD, not READY: %s"
              % {k: ls.get(k) for k in ("state", "fault_at", "settled", "reason")})
        check((sg.get("games") or {}).get("Steve1", {}).get("state") == "held"
              and (sg.get("games") or {}).get("Steve2", {}).get("state") == "held"
              and sg.get("free_beside_work") == [],
              "  games_reading marks both held games held with no free_beside_work: %s" % sg)

        # 2. With 0 pending jobs, fill_plan also reads busy while every eligible Steve game has a worker hold
        os.remove(T.q("pending", jid + ".json"))
        fp = T.fill_plan("FlowWorks", 4, 200, now=NOW)
        check(fp["verdict"] == "busy",
              "  fill_plan reads busy while every eligible Steve game is held outside testq: %s" % fp.get("verdict"))
        T.S.dump(j, T.q("pending", jid + ".json"))

        # 3. TICK_STOPPED still outranks HELD
        ST.tick_timer_state = lambda: "inactive"
        ls_stop = ST.lane_state(NOW, mods=["FlowWorks"])
        check(ls_stop["state"] == "TICK_STOPPED" and ls_stop["fault_at"] == 0,
              "  TICK_STOPPED outranks HELD when testq-tick.timer is inactive: %s" % ls_stop.get("state"))
        ST.tick_timer_state = lambda: "active"

        # 4. Newer worker.py (deferred_by in status): records pipe hold without calling start, clears when deferred_by is None
        calls.clear()
        T.worker_for = fake_workers({
            T.STEVE: (T.EX_BUSY, {"state": "busy", "busy_with": "guard: BENCH (quiet test maps)", "deferred": True}),
            T.STEVE2: (1, {"error": "simulated start failure on free Steve2"}),
        })
        T.admit({"busy": False, "deferred_by": "pipe hold: game:a held for look"}, host=T.STEVE)
        T.admit({"busy": False, "deferred_by": None}, host=T.STEVE2)
        T.games_reading()
        ls_one = ST.lane_state(NOW, mods=["FlowWorks"])
        sg_one = T.read_json(T.q("steve_games.json")) or {}
        check(not any(h == T.STEVE and a == ["start"] for h, a in calls),
              "  status with deferred_by skips worker start on the held game: %s" % calls)
        check(ls_one["state"] == "READY" and ls_one["fault_at"] == NOW - 3600 + ST.READY_GRACE_S,
              "  one game held and one eligible game free beside a ready job stays READY (fault): %s"
              % {k: ls_one.get(k) for k in ("state", "fault_at", "reason")})
        check(sg_one.get("free_beside_work") == ["Steve2"],
              "  games_reading names the free game Steve2 beside the waiting job: %s" % sg_one)

        # 5. Non-deferred EX_BUSY (an orphaned/not-ours testq attempt) clears any hold and stays READY
        T.worker_for = fake_workers({
            T.STEVE: (T.EX_BUSY, {"state": "busy", "busy_with": "J20261211T000000Z-orphan.a1"}),
            T.STEVE2: (T.EX_BUSY, {"state": "busy", "busy_with": "J20261211T000000Z-orphan2.a1"}),
        })
        T.admit({"busy": False}, host=T.STEVE)
        T.admit({"busy": False}, host=T.STEVE2)
        ls_not_ours = ST.lane_state(NOW, mods=["FlowWorks"])
        check(ls_not_ours["state"] == "READY" and ls_not_ours["fault_at"] == NOW - 3600 + ST.READY_GRACE_S,
              "  non-deferred EX_BUSY (not-ours attempt) is not a hold and stays READY: %s"
              % {k: ls_not_ours.get(k) for k in ("state", "fault_at", "reason")})
    finally:
        T.worker_for = real_wf
        T.companion_unready = real_comp
        T.snapshot_stop = real_snap
        T.pending_refusals = real_pend_ref
        ST.tick_timer_state = lambda: "active"
        for fn in (T.q("pending", jid + ".json"), T.q("steve2.on"),
                   T.lane_file(T.STEVE, "worker_hold.json"), T.lane_file(T.STEVE2, "worker_hold.json")):
            if os.path.exists(fn):
                os.remove(fn)


def t_late_guard_held_running_job_reads_held_not_running():
    """STEVE_LANE_UNSTICK_OFFLINE_UNOWNED_UNREACHABLE_FZANQD, 2026-12-22: after Guardian returned from its Linux hang,
    testq admitted a queued FlowWorks job to Steve1 moments before HANSOLO took Steve1's game guard (while HANSOLO
    also held Steve2 and Steve3). The attempt ended REFUSED/GUARD_HELD (late), so testq kept the job in running/ and
    retried start --retry every tick against EX_BUSY deferred=True. Because reconcile did not record worker_hold,
    admit cleared worker_hold whenever lane_running was non-empty, games_reading preferred running over worker_hold,
    and steward checked steve_running before HELD, the lane stayed RUNNING instead of HELD and its open incident clock
    kept climbing toward L3 even though every Steve game was held by HANSOLO."""
    import steward as ST
    ST.tick_timer_state = lambda: "active"
    pause(False)
    with open(HOLDS, "w") as f:
        json.dump({"holds": []}, f)
    T.ensure_dirs()
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    jid = "J%s-aa0001" % time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(NOW - 3600))
    jid2 = "J%s-aa0002" % time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(NOW - 3500))
    aid1 = jid + ".a1"
    aid2 = jid + ".a2"
    j = dict(job("FlowWorks"), id=jid, schema=T.S.JOB_SCHEMA, submitted=iso(NOW - 3600), profile="targeted",
             priority=20, canary=True, validity=True, deploy=[], proof_build=[],
             timeout_s=21600,  # budget: fixture
             situational=False, row_items={}, not_before=None, supersedes=None, owner_gate=None, gate=None, visit=None)
    rec = {"job": j, "attempt": aid1, "attempts": [aid1], "sent": iso(NOW - 1800), "auto_retries": 0, "cancel": False}
    T.S.dump(rec, T.q("running", jid + ".json"))
    open(T.q("steve2.on"), "w").close()

    res_guard = {
        "schema": T.S.RESULT_SCHEMA, "job": jid, "attempt": aid1, "mod": "FlowWorks",
        "source_sha": j["source_sha"], "runner_sha": j["source_sha"],
        "started": iso(NOW - 1790), "finished": iso(NOW - 1785), "outcome": "REFUSED", "cause": "GUARD_HELD",
        "counts": {}, "rows": [], "artifacts": [], "phase_s": {}, "note": "guard held by HANSOLO",
    }
    real_wf = T.worker_for
    real_comp = T.companion_unready
    real_snap = T.snapshot_stop
    real_pend_ref = T.pending_refusals
    real_settle = ST.settle_wake
    real_retire = ST.retire
    real_esc = ST.escalate
    T.companion_unready = lambda cand, probe: None
    T.snapshot_stop = lambda now=None: None
    T.pending_refusals = lambda cands: {}
    state_box = {"retry": (T.EX_BUSY, {"state": "busy", "busy_with": "guard: HANSOLO (SOLO: GelatinousSlime review)",
                                       "deferred": True}),
                 "status_job": (0, {"attempt": aid1, "state": "finished"}),
                 "result": res_guard,
                 "acked": []}

    def wf(host):
        def call(args, stdin=None, timeout=None):
            if host == T.STEVE:
                if args[:2] == ["status", "--job"]:
                    return state_box["status_job"]
                if args[:2] == ["result", "--attempt"]:
                    return 0, state_box["result"]
                if args[:2] == ["start", "--retry"]:
                    return state_box["retry"]
                if args[:2] == ["ack", "--attempt"]:
                    state_box["acked"].append(args[2])
                    return 0, {"acked": args[2]}
            return 0, {}
        return call

    T.worker_for = wf
    try:
        # 1. Late REFUSED/GUARD_HELD with deferred=True records worker_hold on Steve1; admit updates from deferred_by and preserves without it
        T.reconcile(T.read_json(T.q("running", jid + ".json")))
        wh1 = T.worker_hold(T.STEVE)
        check(bool(wh1) and "GelatinousSlime" in wh1.get("reason", ""),
              "late_guard_held_records_worker_hold: reconcile records deferred guard hold on Steve1: %s" % (wh1,))
        T.admit({"busy": False, "deferred_by": "pipe hold: game:a held for look"}, host=T.STEVE)
        wh1_updated = T.worker_hold(T.STEVE)
        check(bool(wh1_updated) and wh1_updated.get("reason") == "pipe hold: game:a held for look",
              "  admit updates Steve1 worker_hold from a new deferred_by while running job is deferred: %s"
              % (wh1_updated,))
        T.admit({"busy": False, "deferred_by": "guard: HANSOLO (SOLO: GelatinousSlime review)"}, host=T.STEVE)
        wh1_after = T.worker_hold(T.STEVE)
        check(bool(wh1_after) and "GelatinousSlime" in wh1_after.get("reason", ""),
              "  admit updates Steve1 worker_hold back to deferred_by when running job is deferred: %s" % (wh1_after,))
        T.admit({"busy": False}, host=T.STEVE)
        wh1_old = T.worker_hold(T.STEVE)
        check(bool(wh1_old) and "GelatinousSlime" in wh1_old.get("reason", ""),
              "  admit preserves Steve1 worker_hold when running job is deferred (older worker without deferred_by): %s"
              % (wh1_old,))

        # 2. With Steve2 also held, games_reading reports both held (not busy) and steward reads HELD (not RUNNING)
        T.admit({"busy": False, "deferred_by": "guard: HANSOLO (SOLO: BlueDesert review)"}, host=T.STEVE2)
        T.games_reading()
        sg = T.read_json(T.q("steve_games.json")) or {}
        g1 = (sg.get("games") or {}).get("Steve1") or {}
        g2 = (sg.get("games") or {}).get("Steve2") or {}
        check(g1.get("state") == "held" and g1.get("job") == jid and "GelatinousSlime" in g1.get("why", "")
              and g2.get("state") == "held" and sg.get("both_busy") is False and sg.get("free_beside_work") == [],
              "  games_reading marks deferred running Steve1 as held with its job, not busy: %s" % sg)
        ls = ST.lane_state(NOW, mods=["FlowWorks"])
        check(ls["state"] == "HELD" and ls["fault_at"] is None and ls["settled"]
              and jid in (ls.get("jobs") or []) and "GelatinousSlime" in ls["reason"],
              "  steward reads HELD (not RUNNING) when every Steve game is worker-held: %s"
              % {k: ls.get(k) for k in ("state", "fault_at", "settled", "jobs", "reason")})
        j2 = dict(j, id=jid2, submitted=iso(NOW - 3500))
        T.S.dump(j2, T.q("pending", jid2 + ".json"))
        ls_both = ST.lane_state(NOW, mods=["FlowWorks"])
        check(ls_both["state"] == "HELD" and ls_both["fault_at"] is None and ls_both["settled"]
              and jid in (ls_both.get("jobs") or []) and jid2 in (ls_both.get("jobs") or []),
              "  HELD lists deferred running jobs beside ready pending jobs: %s"
              % {k: ls_both.get(k) for k in ("state", "jobs", "reason")})
        os.remove(T.q("pending", jid2 + ".json"))

        # 3. Inside an open incident, HELD freezes the unowned clock and never re-escalates
        esc_calls = []
        ST.settle_wake = lambda inc, now, src="steward": None
        ST.retire = lambda items, why, now: []
        ST.escalate = lambda inc, ls_, now, last_item, src="steward": esc_calls.append((inc["state"], ls_["state"]))
        T.S.dump({
            "epoch": NOW - 600, "written": NOW - 595, "state": "RUNNING", "fault": False,
            "reason": "running " + jid, "jobs": [jid], "since": iso(NOW - 1800),
            "last_item": "STEVE_LANE_UNSTICK_OFFLINE_UNOWNED_UNREACHABLE_TESTAA", "to_retire": [],
            "incident": {"state": "UNREACHABLE", "since": iso(NOW - 3600), "opened": iso(NOW - 3000),
                         "unowned_s": 3500, "impact_s": 3000, "claim_paused_s": 0, "level": 2,
                         "item": "STEVE_LANE_UNSTICK_OFFLINE_UNOWNED_UNREACHABLE_TESTAA",
                         "key": "UNREACHABLE_TESTAA", "told": None, "error": None,
                         "cause_reason": "ssh to Guardian down", "cause_text": "ssh to Guardian down"},
        }, T.q("steward.json"))
        srec = ST.steward_pass(now=NOW, mods=["FlowWorks"])
        check(srec["state"] == "HELD" and srec["fault"] is False
              and (srec.get("incident") or {}).get("unowned_s") == 3500 and not esc_calls,
              "  steward_pass freezes open incident unowned_s and skips escalate while HELD: %s esc=%s"
              % ({k: srec.get(k) for k in ("state", "fault", "incident")}, esc_calls))

        # 4. TICK_STOPPED still outranks HELD when a deferred job is in running/
        ST.tick_timer_state = lambda: "inactive"
        ls_stop = ST.lane_state(NOW, mods=["FlowWorks"])
        check(ls_stop["state"] == "TICK_STOPPED" and ls_stop["fault_at"] == 0,
              "  TICK_STOPPED outranks HELD with a deferred running job: %s" % ls_stop.get("state"))
        ST.tick_timer_state = lambda: "active"

        # 5. Steve1 deferred-held, Steve2 FREE beside a ready pending job -> READY (fault), not HELD or RUNNING
        T.set_worker_hold(T.STEVE2, None)
        j2 = dict(j, id=jid2, submitted=iso(NOW - 3500))
        T.S.dump(j2, T.q("pending", jid2 + ".json"))
        ls_free = ST.lane_state(NOW, mods=["FlowWorks"])
        check(ls_free["state"] == "READY" and ls_free["fault_at"] == NOW - 3500 + ST.READY_GRACE_S,
              "  one deferred-held game and one free game beside a ready job reads READY: %s"
              % {k: ls_free.get(k) for k in ("state", "fault_at", "reason")})
        os.remove(T.q("pending", jid2 + ".json"))
        T.admit({"busy": False, "deferred_by": "guard: HANSOLO (SOLO: BlueDesert review)"}, host=T.STEVE2)

        # 6. Non-deferred EX_BUSY (orphaned attempt) clears worker_hold so the lane stays RUNNING, not HELD
        state_box["retry"] = (T.EX_BUSY, {"state": "busy", "busy_with": "J_ORPHAN.a1"})
        T.reconcile(T.read_json(T.q("running", jid + ".json")))
        check(T.worker_hold(T.STEVE) is None and ST.lane_state(NOW, mods=["FlowWorks"])["state"] == "RUNNING",
              "  non-deferred EX_BUSY clears worker_hold and stays RUNNING: wh=%s state=%s"
              % (T.worker_hold(T.STEVE), ST.lane_state(NOW, mods=["FlowWorks"]).get("state")))

        # 7. Fresh attempt start, admit seeing busy=True, and attempt finish each clear worker_hold independently
        T.set_worker_hold(T.STEVE, "guard: HANSOLO (SOLO: GelatinousSlime review)")
        state_box["retry"] = (0, {"attempt": aid2, "state": "running"})
        T.reconcile(T.read_json(T.q("running", jid + ".json")))
        check(T.worker_hold(T.STEVE) is None and aid1 in state_box["acked"],
              "  start --retry launching a fresh attempt clears worker_hold on its own: wh=%s acked=%s"
              % (T.worker_hold(T.STEVE), state_box["acked"]))

        T.set_worker_hold(T.STEVE, "guard: HANSOLO (SOLO: GelatinousSlime review)")
        T.admit({"busy": True, "current": aid2}, host=T.STEVE)
        T.games_reading()
        sg_run = T.read_json(T.q("steve_games.json")) or {}
        ls_run = ST.lane_state(NOW, mods=["FlowWorks"])
        check(T.worker_hold(T.STEVE) is None and ls_run["state"] == "RUNNING"
              and (sg_run.get("games") or {}).get("Steve1", {}).get("state") == "busy",
              "  admit(busy=True) clears worker_hold while lane_running is non-empty, restoring RUNNING and Steve1 busy: "
              "wh=%s state=%s g1=%s"
              % (T.worker_hold(T.STEVE), ls_run.get("state"), (sg_run.get("games") or {}).get("Steve1")))

        T.set_worker_hold(T.STEVE, "guard: HANSOLO (SOLO: GelatinousSlime review)")
        state_box["status_job"] = (0, {"attempt": aid2, "state": "finished"})
        state_box["result"] = {
            "schema": T.S.RESULT_SCHEMA, "job": jid, "attempt": aid2, "mod": "FlowWorks",
            "source_sha": j["source_sha"], "runner_sha": j["source_sha"],
            "started": iso(NOW - 600), "finished": iso(NOW - 10), "outcome": "DONE", "cause": None,
            "counts": {"PASS": 1}, "rows": [{"chain": "chotrix", "row": "r1", "verdict": "PASS"}],
            "artifacts": [], "phase_s": {}, "note": "",
        }
        T.reconcile(T.read_json(T.q("running", jid + ".json")))
        check(T.worker_hold(T.STEVE) is None and aid2 in state_box["acked"]
              and os.path.exists(T.q("done", jid + ".json")),
              "  finishing attempt clears worker_hold on its own: wh=%s acked=%s done=%s"
              % (T.worker_hold(T.STEVE), state_box["acked"], os.path.exists(T.q("done", jid + ".json"))))
    finally:
        T.worker_for = real_wf
        T.companion_unready = real_comp
        T.snapshot_stop = real_snap
        T.pending_refusals = real_pend_ref
        ST.settle_wake = real_settle
        ST.retire = real_retire
        ST.escalate = real_esc
        ST.tick_timer_state = lambda: "active"
        for fn in (T.q("running", jid + ".json"), T.q("done", jid + ".json"), T.q("pending", jid2 + ".json"),
                   T.q("steve2.on"), T.q("steward.json"), T.q("steward.jsonl"),
                   T.lane_file(T.STEVE, "worker_hold.json"), T.lane_file(T.STEVE2, "worker_hold.json")):
            if os.path.exists(fn):
                os.remove(fn)


def t_filler_fills_no_mod_at_count_zero():
    """filler-fills-no-mod-at-count-zero: his order of 2026-12-16 set the count of mods at once to 0 ("0 works no mod"), and
    the filler went on: on 2026-12-27 it ranked two mods on each idle tick (the tick took up to 569 processor-seconds) and
    queued LeaningScrub jobs on Guardian's games. A count over 0, or one not yet set, fills as before."""
    import steward as ST
    ST.tick_timer_state = lambda: "active"
    pause(False)
    rimflow = os.path.abspath(os.path.join(HERE, "..", "..", "rimflow"))
    with patch.object(sys, "path", [*sys.path, rimflow]):
        import control
        import control_settings as settings

    db = os.path.join(TMP, "filler_count.db")
    control.init(db, seed_settings=False)
    settings.seed_fixture_store(db, steps=["mod-pipeline-steering"])
    settings.set_values({"mod_pipeline.advancing": ["FlowWorks", "LeaningScrub"]},
                        "both test mods advance", p=db)
    with patch.dict(os.environ, {"RM_TESTQ_ADVANCING_DB": db}):
        p = T.fill_plan("FlowWorks", 4, 200, now=NOW)
        check(p["verdict"] == "pick", "an unset count fills as before: %s" % p.get("text"))

        fixture = os.path.join(TMP, "src", "RimMandrake", "rimflow", "maturation_dispatch.json")
        os.makedirs(os.path.dirname(fixture), exist_ok=True)
        with open(fixture, "w", encoding="utf-8") as f:
            json.dump({"mods_at_once": 0}, f)
        settings.migrate("mods-at-once", root=TMP, p=db)
        with patch.object(T, "fill_rank_declared", wraps=T.fill_rank_declared) as rank:
            p = T.fill_plan("FlowWorks", 4, 200, now=NOW)
            check(p["verdict"] == "game_paused" and "count of mods at once is 0" in p["text"],
                  "a count of 0 fills no mod, an advancing one included: %s" % p.get("text"))
            ls = ST.lane_state(NOW, mods=["FlowWorks", "LeaningScrub"])
            check(ls["state"] == "GAME_PAUSED" and ls["settled"] and ls["fault_at"] is None,
                  "  the steward reads a settled lane with no fault: %s" % ls["state"])
            check(not rank.called, "  a count of 0 never ranks a chain: %s" % rank.call_args_list)

        settings.set_values({"mod_pipeline.mods_at_once": 1}, "one mod at once", p=db)
        p = T.fill_plan("FlowWorks", 4, 200, now=NOW)
        check(p["verdict"] == "pick", "a count of 1 fills as before: %s" % p.get("text"))


def main():
    stub_rank()
    t_filler_fills_no_mod_at_count_zero()
    t_filler_obeys_the_game_work_pause()
    t_steward_reads_the_pause_as_settled()
    t_steward_reads_order_refused_mods_as_settled()
    t_steward_reads_an_order_held_job_as_no_stall()
    t_steward_reads_worker_held_games_as_no_stall()
    t_late_guard_held_running_job_reads_held_not_running()
    t_no_rerun_of_a_same_result_selection()
    t_filler_holds_chain_merged_into_open_repair_three_days()
    t_named_merge_commit_releases_merged_red_hold()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
