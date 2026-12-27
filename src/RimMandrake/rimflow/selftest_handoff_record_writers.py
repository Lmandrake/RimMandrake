#!/usr/bin/env python3
"""selftest_handoff_record_writers.py - verify §7 shadow writers match measure.py + census() with zero gaps.

Design: design/specs/2026-12-06-pipeline-integration/design.md §7 and §9.
Item: RIMMANDRAKE_MOVE_WRITERS_TO_HANDOFF_FORM_SINGLY.
Every test writes only temporary Conductor logs and temporary hand-off journals (never live files).
Exit 0 all pass; 1 a test failed (named).
"""
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import handoff_record as HR  # noqa: E402

os.environ["RM_UNDER_SELFTEST"] = "1"
T0 = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
TS = T0.timestamp()
FAILS = []
TMP = tempfile.mkdtemp(prefix="selftest_handoff_writers_")
_MEASURE = None
LIVE = False      # the second pass: every writer live in the writer state file beside the test journal (§7, 0.1.1)
os.environ.pop("RM_HANDOFF_WRITERS", None)


def _get_measure():
    global _MEASURE
    if _MEASURE is None:
        _MEASURE = HR._measure()
    return _MEASURE


def _env_ctx(tag):
    """Prepare isolated temp log + temp handoff journal + temp dispatcher state for one writer test."""
    d = os.path.join(TMP, tag + ("_live" if LIVE else ""))
    os.makedirs(d, exist_ok=True)
    log_p = os.path.join(d, "conductor_log.md")
    j_p = os.path.join(d, "handoffs.jsonl")
    open(log_p, "w", encoding="utf-8").close()
    # each pass pins every writer's state beside the test journal, so a cutover in the table's start states (work_bundle
    # went live in the table on 2026-12-14) leaves the shadow pass testing the shadow branch
    t = HR.load_routes()
    state = "live" if LIVE else "shadow"
    with open(os.path.join(d, HR.WRITERS_FILE), "w", encoding="utf-8") as f:
        json.dump({"writers": {w: {"state": state, "since": HR.iso(T0 - dt.timedelta(hours=1)), "why": "test",
                                   "by": "selftest"} for w in t["writers"]}, "last": {}}, f)
    return d, log_p, j_p


def _lines(log_p):
    """The classified lines of a test log, by the census's own rules (measure.py, and the writer's tag)."""
    M = _get_measure()
    orig_log = M.SRC["conductor_log"]
    M.SRC["conductor_log"] = log_p
    try:
        return HR.conductor_lines(T0 - dt.timedelta(hours=1), T0 + dt.timedelta(hours=1), M=M, tagged=True)
    finally:
        M.SRC["conductor_log"] = orig_log


def _check_live(log_p, j_p, writer):
    """Live pass: each record of `writer` has its old line only when it goes to the Conductor or the user."""
    with open(log_p, encoding="utf-8") as f:
        log = " ".join(f.read().split())
    firsts = {" ".join(ln["first"].split()) for ln in _lines(log_p) if ln["writer"] == writer}
    recs = [r for r in HR.state(HR.read_events(j_p)).values() if r.get("writer") == writer]
    assert recs, "%s wrote no record in the live pass" % writer
    owed = set()
    for r in recs:
        for t in r["texts"]:
            nt = " ".join(t.split())
            present = nt in firsts or nt in log
            if r["to"] in HR.KEEPS_OLD_LINE:
                owed.add(nt)
                assert present, "%s: a record to %s lost its old line: %r" % (writer, r["to"], t)
            else:
                assert not present, "%s: live, but wrote the old line of a record to %s: %r" % (writer, r["to"], t)
    assert not firsts - owed, "%s wrote old lines without a matching record: %r" % (writer, sorted(firsts - owed))
    gaps = [(r["kind"], r["reason"]) for r in recs if r.get("route_row") == "gap"]
    assert not gaps, "%s hit router table gap(s): %r" % (writer, gaps)
    return {"old": len(recs), "matched": len(recs)}, recs


def _check_census(log_p, j_p, writer, expected_verdicts=("both", "cutover")):
    """Parse `log_p` with measure.py (exact census pipeline) and verify every line of `writer` matched and no gap row."""
    if LIVE:
        return _check_live(log_p, j_p, writer)
    lines = _lines(log_p)
    c = HR.census(days=7, path=j_p, now=T0 + dt.timedelta(minutes=5), lines=lines)
    got = c[writer]
    assert got["old"] > 0, "%s wrote 0 classified lines to %s (all lines: %r)" % (writer, log_p, lines)
    assert got["matched"] == got["old"], "%s matched %d of %d old lines (%r)" % (writer, got["matched"], got["old"], got)
    assert got["verdict"] in expected_verdicts, "%s verdict=%s, want one of %r (%r)" % (
        writer, got["verdict"], expected_verdicts, got)
    recs = [r for r in HR.state(HR.read_events(j_p)).values() if r.get("writer") == writer]
    gaps = [(r["kind"], r["reason"]) for r in recs if r.get("route_row") == "gap"]
    assert not gaps, "%s hit router table gap(s): %r" % (writer, gaps)
    return got, recs


def _with_env(env_updates, fn):
    saved = {k: os.environ.get(k) for k in env_updates}
    try:
        for k, v in env_updates.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return fn()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def run(fn):
    name = fn.__name__[2:] + ("_live" if LIVE else "")
    try:
        fn()
        print("PASS %s" % name)
    except Exception as e:  # noqa: BLE001
        FAILS.append(name)
        print("FAIL %s: %s: %s" % (name, type(e).__name__, e))


def t_work_bundle_other_lines_shadow_and_match_census():
    import work_bundle as WB
    import work_bundle_monitor as WBM
    d, log_p, j_p = _env_ctx("work_bundle")

    def go():
        WB.conductor_say("ALARM work bundle b-1 (rimflow) is not restarted: 3 failures", TS)
        WB.conductor_say("work bundle b-2 (rimflow) STOPPED: operator stopped", TS)
        WB.conductor_say("work bundle b-3 (rimflow) GATED: its restart never started (no slot)", TS)
        WBM._say("report written for b-1", TS)

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d}, go)
    got, recs = _check_census(log_p, j_p, "work_bundle")
    assert got["old"] == 4 and len(recs) == 4, (got, len(recs))


def t_list_dispatch_lines_shadow_and_match_census():
    import list_dispatch as LD
    d, log_p, j_p = _env_ctx("list_dispatch")

    def go():
        LD.conductor_need("the Workshop lane holds 2 ready tickets while SteveDesktop is free", TS, path=log_p)
        LD.conductor_need("RIMMANDRAKE_FAKE_ONE: Work runs r1, r2 ended and the check still fails", TS, path=log_p)
        LD.conductor_need("RIMMANDRAKE_FAKE_TWO: close-fix run r3 ended and rimflow close still refuses (a guard)", TS,
                          path=log_p)
        LD.conductor_need("RIMMANDRAKE_FAKE_THREE: 2 launches in a row never started", TS, path=log_p)
        row = {"item": "RIMMANDRAKE_FAKE_FOUR", "shape_failure": ("fix-unknown", "rm-shape-1"),
               "need": {"outcome": "RIMMANDRAKE_FAKE_FOUR: Shape run rm-shape-1 ended and the item still has neither",
                        "why_not_recovered": "ended unshaped", "smallest_act": "shape it"}}
        own = LD._report_shape_failure(row, TS)        # as the tick does: the row's own record decides its line
        LD.conductor_need(LD._need_text(row["need"]), TS, path=log_p, emit_handoff=False,
                          owed=HR.old_line_owed(own))

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d}, go)
    got, recs = _check_census(log_p, j_p, "list_dispatch")
    assert got["old"] == 5 and len(recs) == 5, (got, len(recs))


def t_detached_helper_run_ends_and_clone_kept_match_census():
    import detached_helper as DH
    d, log_p, j_p = _env_ctx("detached_helper")

    def go():
        DH.conductor_line("rm-detached-1 on RIMMANDRAKE_FAKE_ONE (BENCH seat): killed: killed by pipe stop, 10 s, 0 weighted tokens. -. Output /tmp/o. READ: rimflow show RIMMANDRAKE_FAKE_ONE.", TS, path=log_p)
        DH.conductor_line("rm-detached-2 on RIMMANDRAKE_FAKE_TWO (BENCH seat): timeout, 120 s, 0 weighted tokens. -. Output /tmp/o. READ: rimflow show RIMMANDRAKE_FAKE_TWO.", TS, path=log_p)
        DH.conductor_line("rm-detached-3 on RIMMANDRAKE_FAKE_THREE on stevedesktop: unknown (- -), 10 s. -. Output /tmp/o. READ: rimflow show RIMMANDRAKE_FAKE_THREE.", TS, path=log_p)
        rec = {"unit": "rm-detached-4", "item": "RIMMANDRAKE_FAKE_FOUR", "clone": "/tmp/clone-4"}
        steps = ["kept: busy"]
        DH.clone_return_handoff(rec, TS, steps, d, failure="busy")
        DH.conductor_line(DH.clone_return_text(rec, "KEPT", steps), TS, path=log_p)
        # a killed run's OWED words say "once its clone is returned" (STOP_RESUME_CARRIES): the line is a run end, not
        # a clone return, and keeps its record (the relayed SteveDesktop line of 2026-12-10T05:22:51Z had none)
        DH.conductor_line("rm-detached-5 on RIMMANDRAKE_FAKE_FIVE (BENCH seat): killed: success (killed TERM), 268 s, "
                          "UNMEASURED weighted tokens. no result JSON; stderr tail:. Output /tmp/o. READ: rimflow show "
                          "RIMMANDRAKE_FAKE_FIVE. OWED: direct line RIMMANDRAKE_FAKE_FIVE is still proposed. %s. "
                          "[on SteveDesktop]" % DH.STOP_RESUME_CARRIES, TS, path=log_p)

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d}, go)
    got, recs = _check_census(log_p, j_p, "detached_helper")
    assert got["old"] == 5 and len(recs) == 5, (got, len(recs))


def t_dispatcher_and_seat_restart_shadow_and_match_census():
    import dispatcher as DISP
    d, log_p, j_p = _env_ctx("dispatcher")
    sch = {"no_handoff": {"conductor_log": log_p}}

    def go():
        DISP.conductor_log(sch, {"kind": "restart:BENCH:held_first", "seat": "BENCH",
                                 "why": "background command(s) running: pid 99", "raise_first": "Wait."}, TS)
        DISP.conductor_log(sch, {"kind": "restart:BENCH:other_note", "seat": "BENCH",
                                 "why": "restart state strange", "raise_first": "Inspect."}, TS)
        DISP.conductor_log(sch, {"kind": "role:Operations:overspend_day",
                                 "why": "Operations spent over its expected day", "raise_first": "Check."}, TS)
        DISP.conductor_log(sch, {"kind": "scratch:sanity:start",
                                 "why": "scratch dirt at start of run", "raise_first": "Clean."}, TS)
        DISP.conductor_log(sch, {"kind": "long_helper:abc123",
                                 "why": "helper ran 4 hours", "raise_first": "Inspect."}, TS)
        DISP.conductor_log(sch, {"kind": "timer:rm-foo.timer",
                                 "why": "timer failed", "raise_first": "Repair."}, TS)
        DISP.conductor_log(sch, {"kind": "tick:ingest_lock",
                                 "why": "ingest lock held", "raise_first": "Check."}, TS)

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d}, go)
    got_sr, recs_sr = _check_census(log_p, j_p, "seat_restart")
    assert got_sr["old"] == 2 and len(recs_sr) == 2, (got_sr, len(recs_sr))
    got_d, recs_d = _check_census(log_p, j_p, "dispatcher")
    assert got_d["old"] == 5 and len(recs_d) == 5, (got_d, len(recs_d))


def t_a_role_alarm_on_a_closed_ticket_still_reaches_the_conductor():
    """2026-12-26: the ledger ticket of the role Operations was closed, so each alarm that Operations was down went to
    nobody for 25 h. An alarm about a thing that ends with its ticket still goes to nobody."""
    import dispatcher as DISP
    d, log_p, j_p = _env_ctx("role_closed")
    shadow_write = HR.shadow_write
    got = {}

    def go():
        with patch.object(HR, "shadow_write", side_effect=lambda r, **k: shadow_write(r, state_of=lambda _: "done", **k)):
            for kind in ("role:Operations:stop_failed", "role:Operations:not_running", "helper_lost:abc"):
                got[kind] = DISP._shadow_escalation({"kind": kind, "ticket": "RIMMANDRAKE_FAKE_ROLE_ITEM"}, "down", TS)
    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d}, go)
    said = {k: (r["ticket_state"], r["to"]) for k, r in got.items()}
    assert said == {"role:Operations:stop_failed": ("done", "Conductor"),
                    "role:Operations:not_running": ("done", "Conductor"),
                    "helper_lost:abc": ("done", "nobody")}, said


def t_maturation_dispatch_rescue_and_build_provider_shadow_and_match_census():
    import hunt_open as HO
    import maturation_autonomy as MA
    import maturation_dispatch as MD
    import maturation_rescue as MR
    import run_peek as RP
    d, log_p, j_p = _env_ctx("maturation")

    def go():
        st = {}
        MD.raise_ceilings(
            st,
            [{"ceiling_raise": {"key": "k1", "mod": "Pyrelands", "stage": "in_game_acceptance",
                                "spent": 1000, "ceiling": 1000, "game": "ArchBig", "checks": ["c1"],
                                "release": "release cmd"}}],
            TS, {}, fx={"conductor_log": log_p})
        MR.write_log("RESCUE PROPOSED: %s Pyrelands — C1 test x1 (bar_a); evidence /tmp/e\n" % HR.iso(T0),
                     fx={"conductor_log": log_p})
        MD.post_provider_stops(
            st,
            [{"provider_stop": {"key": "p1", "mod": "Pyrelands", "provider": "gemini",
                                "why": "build provider gemini has no room"}}],
            TS, {}, fx={"conductor_log": log_p})
        marker = "HUNT OPENED (RAISE FIRST): RIMMANDRAKE_FAKE_HUNT:"
        shadow_write = HR.shadow_write

        def closed_ticket_handoff(record, **kwargs):
            if LIVE:
                with open(log_p, encoding="utf-8") as f:
                    assert marker not in f.read(), "the live hunt alert appeared before its handoff record write"
            return shadow_write(record, state_of=lambda _: "done", **kwargs)

        with patch.object(HR, "shadow_write", side_effect=closed_ticket_handoff):
            assert HO.main(["RIMMANDRAKE_FAKE_HUNT", "--what", "flicker", "--why-it-matters", "visual",
                            "--next-step", "capture", "--cost", "10 min"]) == 0
        with open(log_p, encoding="utf-8") as f:
            assert f.read().count(marker) == 1, "opening a hunt on a closed ticket must alert the Conductor once"
        RP.observe(TS, {}, fx={"seen": os.path.join(d, "peek_seen.json"),
                               "peek": lambda now, units: [{"unit": "rm-detached-peek",
                                                            "item": "RIMMANDRAKE_FAKE_PEEK", "seat": "BENCH",
                                                            "long": ["T_CHECK"], "checks": [("T_CHECK", 3900)],
                                                            "progress": None, "message": None}]})
        MA.post_cards([{"mod": "Pyrelands", "klass": "owner", "card": "Approve walk?"}], st, TS)

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d,
               "RM_HUNT_OPEN_NO_NOTE": "1"}, go)
    got_mr, recs_mr = _check_census(log_p, j_p, "maturation_rescue")
    assert got_mr["old"] == 1 and len(recs_mr) == 1, (got_mr, len(recs_mr))
    got_wj, recs_wj = _check_census(log_p, j_p, "whole_jobs")
    assert got_wj["old"] == 1 and len(recs_wj) == 1, (got_wj, len(recs_wj))
    got_md, recs_md = _check_census(log_p, j_p, "maturation_dispatch")
    assert got_md["old"] == 4 and len(recs_md) == 4, (got_md, len(recs_md))


def t_lander_left_open_and_publish_watchdog_shadow_and_match_census():
    import left_open_continue as LOC
    import outside_review_lander as ORL
    import publish_watchdog as PW
    d, log_p, j_p = _env_ctx("lander_loc_pw")

    def go():
        ORL._need("outside-review branch outside-review/FAKE_TICKET (tip abc1234) is not landed: src touched.", TS)
        rec = {"unit": "rm-detached-loc", "item": "RIMMANDRAKE_FAKE_LOC"}
        LOC.alarm(rec, {"why": "continue limit reached"}, TS, log_path=log_p, root=d)
        PW.write_line("archmagi: origin/main cannot be read (network down)", TS, log_p)
        PW.write_line("archmagi: stuck waiter poked", TS, log_p)

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d}, go)
    got_orl, recs_orl = _check_census(log_p, j_p, "outside_review_lander")
    assert got_orl["old"] == 1 and len(recs_orl) == 1, (got_orl, len(recs_orl))
    got_loc, recs_loc = _check_census(log_p, j_p, "left_open_continue")
    assert got_loc["old"] == 1 and len(recs_loc) == 1, (got_loc, len(recs_loc))
    got_pw, recs_pw = _check_census(log_p, j_p, "publish_watchdog")
    assert got_pw["old"] == 2 and len(recs_pw) == 2, (got_pw, len(recs_pw))


def t_small_table1_writers_shadow_and_match_census():
    import importlib.util
    import subprocess
    import account_end as AE
    import ops_watch as OW
    import overmeasure as OM
    import pager as PG
    import red_dispatch as RD
    rt_path = os.path.join(REPO, "design", "specs", "2026-11-28-pipeline-repairs-told", "repairs_told.py")
    spec = importlib.util.spec_from_file_location("repairs_told_test", rt_path)
    RT = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(RT)

    d, log_p, j_p = _env_ctx("small_writers")
    door_dir = os.path.join(d, "door")

    def go():
        ow_log = []
        OW.tell_conductor(log_p, "- %s ops_watch ALARM OPS_FAKE_ALARM: disk high\n" % HR.iso(T0),
                          "disk:pool", TS, ow_log)
        OW.tell_conductor(log_p, "- %s ops_watch WORSE OPS_FAKE_ALARM: 90 -> 95\n" % HR.iso(T0),
                          "disk:pool", TS, ow_log)
        AE.conductor_line("ruling: account A needs your ruling on reset order", TS)
        PG.conductor_line("SENT critical:disk (ops): disk full", T0)
        OM.conductor_need("ModA ran 3 extra checks", TS, path=log_p)
        RD.conductor_need("RIMMANDRAKE_FAKE_RED: fix attempt ended, item still ready", TS, path=log_p)
        RT.raise_line("tell him in one line: pipeline repairs complete")
        door = os.path.join(REPO, "src", "RimMandrake", "Utils", "work_desktop_door.sh")
        for msg in ("DONE: order 1 complete", "Hourly status check", "URGENT: disk low", "plain note"):
            r = subprocess.run(["bash", door, "say"], input=msg + "\n", text=True, capture_output=True,
                               timeout=30)  # budget: danger=hung work_desktop_door.sh in test; evidence=local bash + python3 call; longest=2s (measured run)
            assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_PAGER_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p,
               "RM_DISPATCHER_STATE": d, "RM_WORK_DESKTOP_DOOR_DIR": door_dir}, go)
    for w_name, want_n in (("ops_watch", 2), ("account_plan", 1), ("pager", 1), ("overmeasure", 1),
                           ("red_dispatch", 1), ("repairs_told", 1), ("work_desktop_door", 4)):
        got, recs = _check_census(log_p, j_p, w_name)
        assert got["old"] == want_n and len(recs) == want_n, (w_name, got, len(recs))
        if w_name == "repairs_told" and not LIVE:
            assert recs[0]["to"] == "Conductor", recs[0]


def t_run_alive_lane_lines_shadow_and_match_census():
    """The lane look's NEEDS CONDUCTOR lines (run_alive._tell_lane: a local hang, a local unowned freeze, a relayed hang)
    each carry a run_alive record; none counts for the writer hand."""
    import run_alive as RA
    d, log_p, j_p = _env_ctx("run_alive_lane")
    u = "rm-codex-job-00e1470d29184c879eb2a9586e1fc419"

    def go():
        RA._tell_lane("%s (lane job /j): NO SIGN OF WORK: silent 3 h 0 min since 2:00 AM" % u, TS, log_p, RA.NO_SIGN, u,
                      "run_alive lane look of %s" % u)
        RA._tell_lane("%s (lane job /j): FROZEN: frozen, no freeze record names it (seen frozen 5 min since 2:00 AM)" % u,
                      TS + 1, log_p, RA.FROZEN, u, "run_alive lane look of %s" % u)
        RA._tell_lane("%s (relayed from SteveDesktop; lane job, clone /c): NO SIGN OF WORK: silent 3 h" % (u + "x"),
                      TS + 2, log_p, RA.NO_SIGN, u + "x", "relayed")

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d}, go)
    got, recs = _check_census(log_p, j_p, "run_alive")
    assert got["old"] == 3 and len(recs) == 3, (got, len(recs))
    assert not [ln for ln in _lines(log_p) if ln["writer"] == "hand"], "a lane line counted for hand"


def t_zero_router_gaps_across_all_measure_rules():
    M = _get_measure()
    T = HR.load_routes()
    gaps = []
    for comp, orig, kind, oc, rc, _ in M.RULES:
        w = HR.writer_of({"component": comp, "origin": orig, "kind": kind})
        if not w or rc not in ("Conductor", "owner") or oc == "act":
            continue
        outcome = HR.OUTCOME_OF[oc]
        reason = HR.reason_of({"kind": kind, "outcome": oc, "first": ""})
        rec = {"writer": w, "ticket": "none", "ticket_state": "none", "about": "run:" + w,
               "kind": kind, "outcome": outcome, "reason": reason, "try": 1}
        _, _, row = HR.route(rec, T)
        if row == "gap":
            gaps.append((w, kind, outcome, reason))
    assert not gaps, "measure.py rules still hitting router gap: %r" % gaps


def t_a_line_that_measure_leaves_unclassified_counts_by_its_tag():
    """A NEEDS CONDUCTOR line in a wording that measure.py does not know (2026-12-07T12:45:53Z, list_dispatch: `its
    outcome check ... holds, but rimflow close refused it`) still counts for its writer in the census."""
    import list_dispatch as LD
    d, log_p, j_p = _env_ctx("unclassified_tag")
    text = ("OPS_FAKE_THING_ABCD: its outcome check cmd:python3 x.py --at origin/main holds, but `rimflow close` "
            "refused it (the stop is the close, not the check) | not recovered: the check holds but the alarm has not "
            "read clear in 70 min since `rimflow close` refused")

    def go():
        LD.conductor_need(text, TS, path=log_p)

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d}, go)
    got, recs = _check_census(log_p, j_p, "list_dispatch", expected_verdicts=("both", "cutover", "form"))
    assert len(recs) == 1 and recs[0]["reason"] == "close-refused", recs


def t_relay_ends_reads_the_journal_for_a_run_end_with_no_old_line():
    """A live launcher writes no DETACHED RUN ENDED line for a record that a program takes, so the relay of another
    host's run ends must read the journal too, or it writes the same end (and its wake) at every beat."""
    import run_host as RH
    d, log_p, j_p = _env_ctx("relay")
    ended = {"unit": "rm-detached-steve-killed-1", "item": "RIMMANDRAKE_FAKE_RELAY", "ended": TS - 60,
             "state": "killed", "result": "exit-code"}
    calls = []

    def go():
        orig = (RH.door, RH.host_ends, RH._class_relayed, RH.wakes_here)
        RH.door = lambda h: True
        RH.host_ends = lambda h, since, runner: [dict(ended)]
        RH._class_relayed = lambda x, now: calls.append(x["unit"])
        RH.wakes_here = lambda x: False
        try:
            RH.relay_ends("stevedesktop", now=TS, log_path=log_p)
            RH.relay_ends("stevedesktop", now=TS + 300, log_path=log_p)
        finally:
            RH.door, RH.host_ends, RH._class_relayed, RH.wakes_here = orig

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d}, go)
    assert calls == ["rm-detached-steve-killed-1"], "the relay wrote the run end %d times: %r" % (len(calls), calls)


def t_relay_copies_the_hosts_end_record_and_the_census_matches_it():
    """A run end relayed from the host keeps the host's own hand-off record (design.md §7, "A writer on SteveDesktop"):
    this journal gets a copy with the host's kind and the relayed line as its text, settled at once (the host's receiver
    acts), and the census matches the line to it. Measured 2026-12-10T05:22:51Z: the relayed line of a killed direct run
    had no record here, so `census --check` read detached_helper `partial`; a record parsed from the line routes to
    another program and reads `both`."""
    import detached_helper as DH
    import run_host as RH
    d, log_p, j_p = _env_ctx("relay_copy")
    unit = "rm-detached-steve-killed-2"
    host_rec = {"key": "02a4a62306e8", "kind": "direct line run ended", "outcome": "info", "reason": "-",
                "ticket": "none", "ticket_state": "none", "about": "run:" + unit, "evidence": "run:" + unit,
                "to": "Conductor"}
    ended = {"unit": unit, "item": "RIMMANDRAKE_FAKE_RELAY_COPY", "seat": "BENCH", "ended": TS - 60,
             "result": "killed: success (killed TERM)", "end_record": host_rec,
             "conductor_text": "%s on RIMMANDRAKE_FAKE_RELAY_COPY (BENCH seat): killed: success (killed TERM), 268 s, "
                               "UNMEASURED weighted tokens. no result JSON. OWED: direct line is still proposed. %s."
                               % (unit, DH.STOP_RESUME_CARRIES)}

    def go():
        orig = (RH.door, RH.host_ends, RH._class_relayed, RH.wakes_here)
        RH.door = lambda h: True
        RH.host_ends = lambda h, since, runner: [dict(ended)]
        RH._class_relayed = lambda x, now: None
        RH.wakes_here = lambda x: False
        try:
            RH.relay_ends("stevedesktop", now=TS, log_path=log_p)
            RH.relay_ends("stevedesktop", now=TS + 300, log_path=log_p)
        finally:
            RH.door, RH.host_ends, RH._class_relayed, RH.wakes_here = orig

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d}, go)
    recs = [r for r in HR.state(HR.read_events(j_p)).values() if r.get("writer") == "detached_helper"]
    assert len(recs) == 1, "want one copied record, got %r" % recs
    r = recs[0]
    assert r["kind"] == "direct line run ended" and r["to"] == "Conductor", r
    for field in ("outcome", "reason", "ticket_state"):
        assert r[field] == host_rec[field], (field, r[field], host_rec[field])
    assert r["settled"] and "02a4a62306e8" in r["settled"]["act"], "the copy is settled as a copy: %r" % r["settled"]
    c = HR.census(days=7, path=j_p, now=T0 + dt.timedelta(minutes=5), lines=_lines(log_p))["detached_helper"]
    assert c["old"] == 1 and c["matched"] == 1 and c["verdict"] == "cutover", c


def t_host_ends_script_carries_the_hosts_end_record():
    """run_host._ENDS_PY, run as the host runs it, gives each finished run its own hand-off record (END_FIELDS)."""
    import subprocess
    import run_host as RH
    d, log_p, j_p = _env_ctx("ends_script")
    unit = "rm-detached-steve-ends-1"
    os.makedirs(os.path.join(d, "detached"), exist_ok=True)
    with open(os.path.join(d, "detached", unit + ".json"), "w", encoding="utf-8") as f:
        json.dump({"unit": unit, "item": "RIMMANDRAKE_FAKE_ENDS", "seat": "BENCH", "status": "finished",
                   "ended": TS - 30, "result": "killed: success", "conductor_text": "x"}, f)
    _with_env({"RM_HANDOFF_JOURNAL": j_p}, lambda: HR.shadow_write(
        {"writer": "detached_helper", "kind": "direct line run ended", "outcome": "info", "reason": "-",
         "ticket": "none", "ticket_state": "none", "about": "run:" + unit, "evidence": "run:" + unit,
         "text": "DETACHED RUN ENDED: run:" + unit}, now=TS - 30))
    env = dict(os.environ, RM_DISPATCHER_STATE=d, RM_HANDOFF_JOURNAL=j_p)
    out = subprocess.run([sys.executable, "-c", RH._ENDS_PY % float(TS - 3600)], cwd=REPO, env=env,
                         capture_output=True, text=True, timeout=120)  # budget: class=python-start (hang guard)
    assert out.returncode == 0, out.stderr[-800:]
    ends = json.loads(out.stdout.strip().splitlines()[-1])
    mine = [x for x in ends if x.get("unit") == unit]
    assert len(mine) == 1 and (mine[0].get("end_record") or {}).get("kind") == "direct line run ended", ends
    assert set(mine[0]["end_record"]) == set(RH.END_FIELDS), mine[0]["end_record"]


def t_a_live_writer_writes_no_old_line_off_the_conductor():
    """Every §7 writer site, each writer live (LIVE): its record first, its old line only for a record to the Conductor
    or the user (handoff_record.old_line_owed)."""
    assert LIVE, "runs in the live pass"
    shadow_write = HR.shadow_write
    early_lines = []

    def check_record_order(record, *args, **kwargs):
        # Read before the real write. The fixtures use distinct texts in each log.
        with open(os.environ["RM_CONDUCTOR_LOG"], encoding="utf-8") as f:
            before = " ".join(f.read().split())
        rec, result = shadow_write(record, *args, **kwargs)
        if rec is not None and rec["to"] in HR.KEEPS_OLD_LINE:
            text = " ".join(record["text"].split())
            if text and text in before:
                early_lines.append((rec["writer"], text))
        return rec, result

    for fn in (t_work_bundle_other_lines_shadow_and_match_census,
               t_list_dispatch_lines_shadow_and_match_census,
               t_detached_helper_run_ends_and_clone_kept_match_census,
               t_dispatcher_and_seat_restart_shadow_and_match_census,
               t_maturation_dispatch_rescue_and_build_provider_shadow_and_match_census,
               t_lander_left_open_and_publish_watchdog_shadow_and_match_census,
               t_small_table1_writers_shadow_and_match_census,
               t_run_alive_lane_lines_shadow_and_match_census):
        try:
            with patch.object(HR, "shadow_write", side_effect=check_record_order):
                fn()
            assert not early_lines, "old line appeared before its handoff record: %r" % (early_lines,)
        except AssertionError as e:
            raise AssertionError("%s: %s" % (fn.__name__[2:], e))


def main():
    global LIVE
    for fn in (
            t_work_bundle_other_lines_shadow_and_match_census,
            t_list_dispatch_lines_shadow_and_match_census,
            t_detached_helper_run_ends_and_clone_kept_match_census,
            t_dispatcher_and_seat_restart_shadow_and_match_census,
            t_maturation_dispatch_rescue_and_build_provider_shadow_and_match_census,
            t_lander_left_open_and_publish_watchdog_shadow_and_match_census,
            t_small_table1_writers_shadow_and_match_census,
            t_run_alive_lane_lines_shadow_and_match_census,
            t_zero_router_gaps_across_all_measure_rules,
            t_a_role_alarm_on_a_closed_ticket_still_reaches_the_conductor,
            t_a_line_that_measure_leaves_unclassified_counts_by_its_tag,
    ):
        run(fn)
    LIVE = True       # the same writers, each live: the old line only beside a record to the Conductor or the user
    for fn in (
            t_a_live_writer_writes_no_old_line_off_the_conductor,
            t_relay_ends_reads_the_journal_for_a_run_end_with_no_old_line,
            t_relay_copies_the_hosts_end_record_and_the_census_matches_it,
            t_host_ends_script_carries_the_hosts_end_record,
    ):
        run(fn)
    shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print("FAILED: %s" % ", ".join(FAILS))
        return 1
    print("ALL PASS (%s)" % os.path.basename(__file__))
    return 0


if __name__ == "__main__":
    sys.exit(main())
