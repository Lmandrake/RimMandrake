#!/usr/bin/env python3
"""Unit tests for the route-down promises in design/specs/2026-12-07-one-decider/route_down_boundary.md.

Each promise on the boundary page has one unit test of the same name (`t_<promise>`). Never touches live state.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ["RM_UNDER_SELFTEST"] = "1"
_TMP = tempfile.mkdtemp(prefix="rm-unit-route-down-")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.db")
os.environ["RM_REFUSAL_DIR"] = os.path.join(_TMP, "refusal")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "state")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(_TMP, "handoffs.jsonl")

import codex_lane as CL  # noqa: E402
import control as C  # noqa: E402
import control_settings as S  # noqa: E402
import gemini_lane as GL  # noqa: E402
import refusal_contract as RC  # noqa: E402
import work_router as WR  # noqa: E402

T0 = 1796710000.0


def _fresh(name):
    root = Path(_TMP) / name
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    db = str(root / "control.db")
    refusal = str(root / "refusal")
    os.environ["RM_CONTROL_DB"] = db
    os.environ["RM_REFUSAL_DIR"] = refusal
    os.environ["RM_DISPATCHER_STATE"] = str(root / "state")
    os.environ["RM_HANDOFF_JOURNAL"] = str(root / "handoffs.jsonl")
    C.init(db)
    return root, db, refusal


def _snapshot(offers, *, route_marks=None):
    accounts = {
        "agy": {"state": "MEASURED", "stale": False, "left": 75.0, "session": {}},
        "system": {"state": "MEASURED", "stale": False, "left": 55.0, "line": 10.0, "session": {}},
        "codex": {"state": "MEASURED", "stale": False, "left": 45.0, "line": 25.0, "session": {}},
    }
    machines = {
        "Archmagi": {
            "live_account": "system",
            "load": 2.0,
            "load_open": True,
            "free_slots": 3,
            "slots_stale": False,
            "gate": True,
            "gemini_account": "agy",
            "gemini_why": None,
        },
        "SteveDesktop": {
            "live_account": "system",
            "load": 1.0,
            "load_open": True,
            "free_slots": 2,
            "slots_stale": False,
            "gate": True,
            "gemini_account": None,
            "gemini_why": "no Gemini on SteveDesktop",
        },
    }
    snap = {
        "accounts": accounts,
        "machines": machines,
        "lanes": {"Codex": {"slots": {"build": 2, "review": 2}}},
        "offers": offers,
    }
    if route_marks is not None:
        snap["route_marks"] = route_marks
    return snap


def _offer(iid, *, provider_order=None, codex_only=False):
    return {
        "item": iid,
        "codex_only": codex_only,
        "provider_order": provider_order,
        "model": None,
        "blind_judge": False,
        "art": False,
        "has_check": True,
        "home": "pipeline",
        "picture": False,
        "test_proven": False,
        "codex_kind": "build",
        "needs": "offline",
        "read_only": False,
        "host_no": {},
    }


def t_first_route_failure_sets_one_mark():
    """Promise first_route_failure_sets_one_mark: first route failure writes one down mark with cause, time and probe;
    a second failure keeps that single mark."""
    _, db, _ = _fresh("first_route_failure_sets_one_mark")
    r1 = C.mark_route_down("Archmagi", "agy", "agy", "agy program not found",
                           reason_kind="missing_program", p=db, now=T0)
    assert r1["marked"] is True and r1["fresh"] is True, r1
    r2 = C.mark_route_down("Archmagi", "agy", "agy", "agy program not found",
                           reason_kind="missing_program", p=db, now=T0 + 60.0)
    assert r2["marked"] is True and r2["fresh"] is False, r2

    marks = C.route_marks(p=db, only_down=True)
    assert len(marks) == 1, marks
    m = marks[0]
    assert (m["machine"], m["harness"], m["account"]) == ("Archmagi", "agy", "agy"), m
    assert m["state"] == "down" and m["cause"] == "agy program not found", m
    assert m["marked_at"] == T0 and m["last_failure_at"] == T0 + 60.0 and m["failures"] == 2, m
    assert m["probe"] and "agy" in m["probe"], m

    # Harness alias 'gemini' normalises to 'agy' on both mark_route_down and route_down_mark.
    r2_alias = C.mark_route_down("Archmagi", "gemini", "agy", "agy program not found",
                                 reason_kind="missing_program", p=db, now=T0 + 65.0)
    assert r2_alias["marked"] is True and r2_alias["fresh"] is False, r2_alias
    assert r2_alias["route"]["harness"] == "agy" and r2_alias["route"]["failures"] == 3, r2_alias
    assert len(C.route_marks(p=db, only_down=True)) == 1
    dm_alias = C.route_down_mark("Archmagi", "gemini", "agy", p=db)
    assert dm_alias is not None and dm_alias["harness"] == "agy", dm_alias

    # Also verify missing_signin and canary_failed are accepted route reasons.
    r3 = C.mark_route_down("Archmagi", "codex", "codex", "Codex sign-in missing",
                           reason_kind="missing_signin", p=db, now=T0 + 70.0)
    r4 = C.mark_route_down("SteveDesktop", "claude", "system", "start canary not refused",
                           reason_kind="canary_failed", p=db, now=T0 + 80.0)
    assert r3["fresh"] and r4["fresh"]
    assert "~/.claude-accounts/system/.credentials.json" in r4["route"]["probe"], r4["route"]
    assert len(C.route_marks(p=db, only_down=True)) == 3

    # Verify gemini_lane.run marks canary_failed and missing_signin automatically.
    root2, db2, _ = _fresh("first_route_failure_gemini_canary_signin")
    clone = root2 / "clone"
    job = root2 / "job"
    clone.mkdir()
    job.mkdir()
    res_c = GL.run(str(clone), "Work", GL.DEFAULT_MODEL, str(job), "cmd:true",
                   runner=lambda *a, **k: (_ for _ in ()).throw(AssertionError("should not run after bad canary")),
                   canary=lambda _c: {"ok": False, "why": "hook printed nothing"},
                   machine="Archmagi", control_db=db2, now=T0)
    assert res_c["state"] == "void" and res_c.get("route_down") is True, res_c
    marks2 = C.route_marks(p=db2, only_down=True)
    assert len(marks2) == 1 and marks2[0]["reason_kind"] == "canary_failed", marks2

    _, db3, _ = _fresh("first_route_failure_gemini_signin")
    job3 = root2 / "job3"
    job3.mkdir()
    signin_err = lambda argv, **kw: subprocess.CompletedProcess(argv, 1, stdout="", stderr="agy sign-in oauth-token missing")
    res_s = GL.run(str(clone), "Work", GL.DEFAULT_MODEL, str(job3), "cmd:true",
                   runner=signin_err, canary=lambda _c: {"ok": True},
                   machine="Archmagi", control_db=db3, now=T0)
    assert res_s["state"] == "void" and res_s.get("route_down") is True, res_s
    marks3 = C.route_marks(p=db3, only_down=True)
    assert len(marks3) == 1 and marks3[0]["reason_kind"] == "missing_signin", marks3


def t_marked_route_rings_one_alarm():
    """Promise marked_route_rings_one_alarm: first mark rings one alarm through refusal_contract; a second failure on
    the already-marked route rings nothing."""
    _, db, _ = _fresh("marked_route_rings_one_alarm")
    calls = []

    def spy_alarm(subject, why, **kwargs):
        calls.append((subject, why))
        return RC.alarm(subject, why, **kwargs)

    r1 = C.mark_route_down("Archmagi", "agy", "agy", "agy program not found",
                           reason_kind="missing_program", p=db, now=T0, alarm_fn=spy_alarm)
    r2 = C.mark_route_down("Archmagi", "agy", "agy", "agy program not found",
                           reason_kind="missing_program", p=db, now=T0 + 30.0, alarm_fn=spy_alarm)
    assert r1["alarm_rung"] is True and r2["alarm_rung"] is False, (r1, r2)
    assert len(calls) == 1 and calls[0][0] == "route_down:Archmagi:agy:agy", f"expected one alarm with route_down subject, got {calls}"
    open_rows = RC.open_alarms()
    assert len(open_rows) == 1 and open_rows[0]["trips"] == 1 and open_rows[0]["subject"] == "route_down:Archmagi:agy:agy", open_rows


def t_work_failure_never_marks_a_route():
    """Promise work_failure_never_marks_a_route: failed outcome checks, empty diffs and quota refusals never mark a
    route down."""
    root, db, _ = _fresh("work_failure_never_marks_a_route")
    # Classifier rejects work failures and quota refusals.
    for case in (
        dict(why="its check reads fails in Codex's clone: assertion error", state="failed"),
        dict(why="unit test red", state="whole_returned", outcome="fails"),
        dict(why="Codex changed nothing in its clone", state="failed"),
        dict(why="resource exhausted: rate limit", state="void", quota_refusal=True),
        dict(why="refused before Codex ran: leave line", state="void", refused=True),
    ):
        kind, _ = C.classify_route_failure(**case)
        assert kind is None, (case, kind)

    # Real gemini_lane.run with a failing outcome check leaves route open and rings no alarm.
    clone = root / "clone"
    job = root / "job"
    clone.mkdir()
    job.mkdir()
    ok_proc = lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout="done\n", stderr="")
    res = GL.run(str(clone), "Fix bug", GL.DEFAULT_MODEL, str(job), "cmd:false",
                 runner=ok_proc, check=lambda e, c: ("fails", "test failed"),
                 canary=lambda _c: {"ok": True}, machine="Archmagi", control_db=db, now=T0)
    assert res["outcome"] == "fails"
    assert C.route_marks(p=db, only_down=True) == []
    assert RC.open_alarms() == []


def t_a_failed_scratch_clone_never_marks_a_route():
    """Promise work_failure_never_marks_a_route, real records: two outside-review jobs of 2026-12-02 ended with
    `no scratch clone: ... fatal: cannot create directory at '.claude': No such file or directory`. A git error of the
    clone is no missing program. Its words `No such file or directory` must not mark `agy` down; the real agy words must."""
    real = (
        "no scratch clone: RuntimeError: scratch_clone.py clone exit 1: scratch_clone: FAILED: git read-tree -mu HEAD: "
        "fatal: cannot create directory at '.claude': No such file or directory",
        "no scratch clone: RuntimeError: scratch_clone.py clone exit 1: scratch_clone: FAILED: git remote set-url origin "
        "git@github.com:Lmandrake/RimMandrake.git: fatal: Unable to read current working directory: No such file or directory",
    )
    for why in real:
        for harness in ("agy", "codex", "claude"):
            kind, _ = C.classify_route_failure(why, harness=harness, state="void")
            assert kind is None, (harness, why[:60], kind)
    # The real missing-program words still mark the route.
    for harness, why in (("agy", "[Errno 2] No such file or directory: 'agy'"),
                         ("codex", "[Errno 2] No such file or directory: 'codex'"),
                         ("agy", "[Errno 2] No such file or directory: '/home/mandrake/.local/bin/agy'")):
        kind, _ = C.classify_route_failure(why, harness=harness, state="void")
        assert kind == "missing_program", (harness, why, kind)


def t_plan_skips_a_marked_route():
    """Promise plan_skips_a_marked_route: work_router.plan skips a marked route; unordered tickets route elsewhere;
    ordered tickets wait with the cause."""
    _, db, _ = _fresh("plan_skips_a_marked_route")
    C.mark_route_down("Archmagi", "agy", "agy", "agy program not found",
                      reason_kind="missing_program", p=db, now=T0)
    rows = WR.plan(_snapshot([
        _offer("RM_UNORDERED"),
        _offer("RM_ORDERED_GEMINI", provider_order="gemini"),
    ]))
    by_id = {r["item"]: r for r in rows}
    assert by_id["RM_UNORDERED"]["provider"] == "Claude", by_id["RM_UNORDERED"]
    assert by_id["RM_ORDERED_GEMINI"]["provider"] is None, by_id["RM_ORDERED_GEMINI"]
    assert "agy program not found" in by_id["RM_ORDERED_GEMINI"]["why"], by_id["RM_ORDERED_GEMINI"]

    # Account-specific missing_signin mark on a host's live Claude account (steven) must NOT block a model-routed
    # healthy account (system with Fable room) in either normal or climb placement, while opus (which stays on steven)
    # and a harness-wide missing_program mark still skip Archmagi with the mark's cause.
    _, db_cl, _ = _fresh("plan_claude_account_specific_mark")
    C.mark_route_down("Archmagi", "claude", "steven", "steven sign-in missing",
                      reason_kind="missing_signin", p=db_cl, now=T0)
    snap_cl = {
        "accounts": {
            "steven": {"state": "MEASURED", "stale": False, "left": 25.0, "line": 5.0, "provider": "Claude",
                       "session": {}, "model_weeks": {"Fable": {"pct_left": 0.0}}},
            "system": {"state": "MEASURED", "stale": False, "left": 80.0, "line": 5.0, "provider": "Claude",
                       "session": {}, "model_weeks": {"Fable": {"pct_left": 81.0}}},
        },
        "machines": {
            "Archmagi": {
                "live_account": "steven",
                "vaults": ["steven", "system"],
                "load": 1.0,
                "load_open": True,
                "free_slots": 2,
                "slots_stale": False,
                "gate": True,
                "gemini_account": None,
                "gemini_why": "no Gemini",
            },
        },
        "lanes": {"Codex": {"slots": {"build": 0, "review": 0}}},
        "offers": [
            {**_offer("RM_FABLE_NORMAL", provider_order="claude"), "model": "fable"},
            {**_offer("RM_FABLE_CLIMB"), "climb": {"to": "claude/fable/high", "at": T0}},
            {**_offer("RM_OPUS_LIVE", provider_order="claude"), "model": "opus"},
        ],
    }
    rows_cl = {r["item"]: r for r in WR.plan(snap_cl)}
    assert rows_cl["RM_FABLE_NORMAL"]["provider"] == "Claude" and rows_cl["RM_FABLE_NORMAL"]["account"] == "system", rows_cl["RM_FABLE_NORMAL"]
    assert rows_cl["RM_FABLE_CLIMB"]["provider"] == "Claude" and rows_cl["RM_FABLE_CLIMB"]["account"] == "system", rows_cl["RM_FABLE_CLIMB"]
    assert rows_cl["RM_OPUS_LIVE"]["provider"] is None and "steven sign-in missing" in rows_cl["RM_OPUS_LIVE"]["why"], rows_cl["RM_OPUS_LIVE"]

    # Harness-wide missing_program mark still skips Archmagi with its cause even when an earlier account-specific
    # missing_signin mark exists on live_account (steven) and the missing_program mark was recorded under system.
    C.mark_route_down("Archmagi", "claude", "system", "claude program not found",
                      reason_kind="missing_program", p=db_cl, now=T0 + 10.0)
    rows_mixed = {r["item"]: r for r in WR.plan(snap_cl)}
    assert rows_mixed["RM_FABLE_NORMAL"]["provider"] is None and "claude program not found" in rows_mixed["RM_FABLE_NORMAL"]["why"], rows_mixed["RM_FABLE_NORMAL"]
    assert rows_mixed["RM_FABLE_CLIMB"]["provider"] is None and "claude program not found" in rows_mixed["RM_FABLE_CLIMB"]["why"], rows_mixed["RM_FABLE_CLIMB"]

    # Standalone harness-wide missing_program mark still skips Archmagi even for Fable on system.
    _, db_mp, _ = _fresh("plan_claude_missing_program_mark")
    C.mark_route_down("Archmagi", "claude", "steven", "claude program not found",
                      reason_kind="missing_program", p=db_mp, now=T0)
    rows_mp = {r["item"]: r for r in WR.plan(snap_cl)}
    assert rows_mp["RM_FABLE_NORMAL"]["provider"] is None and "claude program not found" in rows_mp["RM_FABLE_NORMAL"]["why"], rows_mp["RM_FABLE_NORMAL"]
    assert rows_mp["RM_FABLE_CLIMB"]["provider"] is None and "claude program not found" in rows_mp["RM_FABLE_CLIMB"]["why"], rows_mp["RM_FABLE_CLIMB"]


def t_probe_clears_the_mark():
    """Promise probe_clears_the_mark: spaced probe clears the mark when it passes, records route_up, closes the alarm,
    and reopens the route in work_router.plan."""
    _, db, _ = _fresh("probe_clears_the_mark")
    C.mark_route_down("Archmagi", "agy", "agy", "agy program not found",
                      reason_kind="missing_program", p=db, now=T0)
    assert len(RC.open_alarms()) == 1

    # Passing probe clears mark and closes alarm.
    ok_ver = lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout="agy 2.0\n", stderr="")
    res = C.probe_marked_routes(
        p=db, now=T0 + 10.0,
        probe_fn=lambda mark: C.probe_route(mark, runner=ok_ver, stat_fn=lambda _p: True, local_machine="Archmagi"),
    )
    assert len(res) == 1 and res[0]["action"] == "cleared", res
    assert C.route_marks(p=db, only_down=True) == []
    assert RC.open_alarms() == []
    # Check clearing was recorded in acts.
    conn = C.read(db)
    try:
        up_acts = conn.execute("SELECT kind, why FROM acts WHERE kind='route_up'").fetchall()
    finally:
        conn.close()
    assert len(up_acts) == 1, up_acts

    # Route is open again in plan.
    rows = WR.plan(_snapshot([_offer("RM_GEMINI_AGAIN", provider_order="gemini")]))
    assert rows[0]["provider"] == "Gemini" and rows[0]["machine"] == "Archmagi", rows

    # A route marked down for canary_failed must re-run the default start canary (even with canary_fn=None, as
    # probe_marked_routes runs in codex_lane.step and `./pipe routes probe`): failing canary keeps it down,
    # passing canary clears it.
    from unittest.mock import Mock, patch
    import stop_hold

    _, db_c, _ = _fresh("probe_clears_canary_failed")
    C.mark_route_down("Archmagi", "agy", "agy", "start canary not refused: hook printed nothing",
                      reason_kind="canary_failed", p=db_c, now=T0)
    assert len(RC.open_alarms()) == 1
    with patch.object(stop_hold, "start_canary", return_value={"ok": False, "why": "hook still broken"}) as sc:
        res_fail = C.probe_marked_routes(
            p=db_c, now=T0 + 20.0,
            probe_fn=lambda mark: C.probe_route(mark, runner=ok_ver, stat_fn=lambda _p: True, local_machine="Archmagi"),
        )
    assert sc.call_count == 1, f"probe_route must run stop_hold.start_canary for canary_failed: {sc.call_args_list}"
    assert len(res_fail) == 1 and res_fail[0]["action"] == "still_down", res_fail
    assert "hook still broken" in res_fail[0]["detail"], res_fail
    assert len(C.route_marks(p=db_c, only_down=True)) == 1
    assert len(RC.open_alarms()) == 1

    with patch.object(stop_hold, "start_canary", return_value={"ok": True, "harness": "agy"}) as sc_ok:
        tracked_probe = Mock(side_effect=lambda mark: C.probe_route(mark, runner=ok_ver, stat_fn=lambda _p: True, local_machine="Archmagi"))
        res_early = C.probe_marked_routes(p=db_c, now=T0 + 80.0, probe_fn=tracked_probe)
        tracked_probe.assert_not_called()
        assert len(res_early) == 1 and res_early[0]["action"] == "skipped_spacing", res_early
        assert len(C.route_marks(p=db_c, only_down=True)) == 1
        res_pass = C.probe_marked_routes(
            p=db_c, now=T0 + 20.0 + 300.0, probe_fn=tracked_probe,
        )
        tracked_probe.assert_called_once()
    assert sc_ok.call_count == 1
    assert len(res_pass) == 1 and res_pass[0]["action"] == "cleared", res_pass
    assert C.route_marks(p=db_c, only_down=True) == []
    assert RC.open_alarms() == []

    # Guardian normalises to stored machine SteveDesktop; probing a remote SSH machine runs over SSH rather than
    # probing Archmagi locally, and a remote machine with no SSH door (Work Desktop) never clears via local probe.
    _, db_r, _ = _fresh("probe_remote_routes")
    r_g = C.mark_route_down("Guardian", "agy", "agy", "agy program not found",
                            reason_kind="missing_program", p=db_r, now=T0)
    assert r_g["route"]["machine"] == "SteveDesktop", r_g
    assert C.route_down_mark("SteveDesktop", "agy", "agy", p=db_r) is not None
    assert C.route_down_mark("Guardian", "agy", "agy", p=db_r) is not None
    ssh_calls = []

    def ssh_missing(argv, **kw):
        ssh_calls.append(list(argv))
        assert argv[0] == "ssh" and "stevedesktop-wsl" in " ".join(argv), argv
        return subprocess.CompletedProcess(argv, 11, stdout="PROBE_PROG_FAIL:agy: not found\n", stderr="")

    res_rem_fail = C.probe_marked_routes(
        p=db_r, now=T0 + 10.0,
        probe_fn=lambda mark: C.probe_route(mark, runner=ssh_missing, stat_fn=lambda _p: True, local_machine="Archmagi"),
    )
    assert len(ssh_calls) == 1, ssh_calls
    assert len(res_rem_fail) == 1 and res_rem_fail[0]["action"] == "still_down", res_rem_fail
    assert len(C.route_marks(p=db_r, only_down=True)) == 1
    assert len(RC.open_alarms()) == 1

    def ssh_ok(argv, **kw):
        ssh_calls.append(list(argv))
        assert argv[0] == "ssh" and "stevedesktop-wsl" in " ".join(argv), argv
        return subprocess.CompletedProcess(argv, 0, stdout="agy 2.1\n", stderr="")

    res_rem_pass = C.probe_marked_routes(
        p=db_r, now=T0 + 10.0 + C.ROUTE_PROBE_SPACING_S,
        probe_fn=lambda mark: C.probe_route(mark, runner=ssh_ok, stat_fn=lambda _p: True, local_machine="Archmagi"),
    )
    assert len(ssh_calls) == 2, ssh_calls
    assert len(res_rem_pass) == 1 and res_rem_pass[0]["action"] == "cleared", res_rem_pass
    assert C.route_marks(p=db_r, only_down=True) == []
    assert RC.open_alarms() == []

    # Explicit clear_route_down normalises 'Guardian' to stored machine 'SteveDesktop' and closes its alarm.
    _, db_cg, _ = _fresh("clear_route_down_guardian")
    r_cg_down = C.mark_route_down("Guardian", "agy", "agy", "agy program not found",
                                  reason_kind="missing_program", p=db_cg, now=T0)
    assert r_cg_down["route"]["machine"] == "SteveDesktop", r_cg_down
    assert len(RC.open_alarms()) == 1
    r_cg_up = C.clear_route_down("Guardian", "agy", "agy", why="manual clear", p=db_cg, now=T0 + 5.0, by="operator")
    assert r_cg_up["cleared"] is True and r_cg_up["alarm_closed"] is True, r_cg_up
    assert r_cg_up["route"]["machine"] == "SteveDesktop" and r_cg_up["route"]["state"] == "up", r_cg_up
    assert C.route_marks(p=db_cg, only_down=True) == []
    assert RC.open_alarms() == []

    # Remote canary_failed on Guardian runs start_canary over SSH, never locally on Archmagi.
    _, db_rc, _ = _fresh("probe_remote_canary")
    C.mark_route_down("Guardian", "agy", "agy", "start canary not refused: hook broken",
                      reason_kind="canary_failed", p=db_rc, now=T0)
    canary_ssh_calls = []

    def ssh_canary_ok(argv, **kw):
        canary_ssh_calls.append(list(argv))
        assert argv[0] == "ssh" and "stevedesktop-wsl" in " ".join(argv), argv
        if "stop_hold" in " ".join(argv):
            return subprocess.CompletedProcess(argv, 0, stdout='{"ok": true, "harness": "agy"}\n', stderr="")
        return subprocess.CompletedProcess(argv, 0, stdout="agy 2.1\n", stderr="")

    with patch.object(stop_hold, "start_canary", side_effect=AssertionError("must not run local canary for remote host")):
        res_rc = C.probe_marked_routes(
            p=db_rc, now=T0 + 10.0,
            probe_fn=lambda mark: C.probe_route(mark, runner=ssh_canary_ok, stat_fn=lambda _p: True, local_machine="Archmagi"),
        )
    assert len(canary_ssh_calls) == 2 and "stop_hold" in " ".join(canary_ssh_calls[1]), canary_ssh_calls
    assert len(res_rc) == 1 and res_rc[0]["action"] == "cleared", res_rc

    # A remote machine without an SSH door (Work Desktop) is never cleared by probing Archmagi locally.
    _, db_wd, _ = _fresh("probe_no_ssh_door")
    C.mark_route_down("Work Desktop", "agy", "agy", "agy program not found",
                      reason_kind="missing_program", p=db_wd, now=T0)
    res_wd = C.probe_marked_routes(
        p=db_wd, now=T0 + 10.0,
        probe_fn=lambda mark: C.probe_route(mark, runner=ok_ver, stat_fn=lambda _p: True, local_machine="Archmagi"),
    )
    assert len(res_wd) == 1 and res_wd[0]["action"] == "still_down", res_wd
    assert "no ssh door" in res_wd[0]["detail"].lower(), res_wd
    assert len(C.route_marks(p=db_wd, only_down=True)) == 1
    assert len(RC.open_alarms()) == 1

    # Per-account Claude vault sign-in check: missing credential file keeps the mark down even when ~/.claude.json
    # (config, not credentials) and ~/.claude/.credentials.json (machine/other login) exist; present
    # ~/.claude-accounts/<account>/.credentials.json clears it.
    _, db_cl, _ = _fresh("probe_claude_vault_signin")
    C.mark_route_down("Archmagi", "claude", "work", "Claude sign-in missing",
                      reason_kind="missing_signin", p=db_cl, now=T0)
    assert len(RC.open_alarms()) == 1
    ok_claude = lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout="claude 1.0.0\n", stderr="")
    vault_root = os.environ.get("RM_ACCOUNTS_DIR") or os.path.join(os.path.expanduser("~"), ".claude-accounts")
    expected_vault = os.path.join(vault_root, "work", ".credentials.json")
    home = os.path.expanduser("~")
    other_paths = {
        os.path.join(home, ".claude", ".credentials.json"),
        os.path.join(home, ".claude.json"),
    }
    seen_missing = []

    def stat_missing_work_only(path):
        seen_missing.append(path)
        return path in other_paths

    res_cl_fail = C.probe_marked_routes(
        p=db_cl, now=T0 + 10.0,
        probe_fn=lambda mark: C.probe_route(mark, runner=ok_claude, stat_fn=stat_missing_work_only, local_machine="Archmagi"),
    )
    assert expected_vault in seen_missing, f"probe_route must check per-account Claude vault {expected_vault}: {seen_missing}"
    assert len(res_cl_fail) == 1 and res_cl_fail[0]["action"] == "still_down", res_cl_fail
    assert "sign-in" in res_cl_fail[0]["detail"].lower(), res_cl_fail
    assert len(C.route_marks(p=db_cl, only_down=True)) == 1
    assert len(RC.open_alarms()) == 1

    seen_ok = []

    def stat_only_vault(path):
        seen_ok.append(path)
        return path == expected_vault

    res_cl_pass = C.probe_marked_routes(
        p=db_cl, now=T0 + 10.0 + C.ROUTE_PROBE_SPACING_S,
        probe_fn=lambda mark: C.probe_route(mark, runner=ok_claude, stat_fn=stat_only_vault, local_machine="Archmagi"),
    )
    assert expected_vault in seen_ok, seen_ok
    assert len(res_cl_pass) == 1 and res_cl_pass[0]["action"] == "cleared", res_cl_pass
    assert C.route_marks(p=db_cl, only_down=True) == []
    assert RC.open_alarms() == []

    # Generic Claude route ('claude') checks ~/.claude/.credentials.json, never non-credential ~/.claude.json.
    _, db_cl_gen, _ = _fresh("probe_claude_generic_signin")
    C.mark_route_down("Archmagi", "claude", "claude", "Claude sign-in missing",
                      reason_kind="missing_signin", p=db_cl_gen, now=T0)
    res_gen_fail = C.probe_marked_routes(
        p=db_cl_gen, now=T0 + 10.0,
        probe_fn=lambda mark: C.probe_route(mark, runner=ok_claude,
                                            stat_fn=lambda p: p == os.path.join(home, ".claude.json"),
                                            local_machine="Archmagi"),
    )
    assert len(res_gen_fail) == 1 and res_gen_fail[0]["action"] == "still_down", res_gen_fail

    # Remote Guardian Claude vault probe checks only $HOME/.claude-accounts/<account>/.credentials.json, never
    # falling back to $HOME/.claude/.credentials.json or $HOME/.claude.json.
    _, db_cl_rem, _ = _fresh("probe_remote_claude_vault_signin")
    C.mark_route_down("Guardian", "claude", "work", "Claude sign-in missing",
                      reason_kind="missing_signin", p=db_cl_rem, now=T0)
    rem_claude_cmds = []

    def ssh_claude_check(argv, **kw):
        rem_claude_cmds.append(argv[-1])
        return subprocess.CompletedProcess(argv, 12, stdout="PROBE_SIGNIN_FAIL\n", stderr="")

    res_rem_cl = C.probe_marked_routes(
        p=db_cl_rem, now=T0 + 10.0,
        probe_fn=lambda mark: C.probe_route(mark, runner=ssh_claude_check, local_machine="Archmagi"),
    )
    assert len(rem_claude_cmds) == 1, rem_claude_cmds
    assert '$HOME/.claude-accounts/work/.credentials.json' in rem_claude_cmds[0], rem_claude_cmds[0]
    assert '$HOME/.claude/.credentials.json' not in rem_claude_cmds[0], rem_claude_cmds[0]
    assert '$HOME/.claude.json' not in rem_claude_cmds[0], rem_claude_cmds[0]
    assert len(res_rem_cl) == 1 and res_rem_cl[0]["action"] == "still_down", res_rem_cl


def t_silence_never_kills_and_never_doubles():
    """Promise silence_never_kills_and_never_doubles: silent run becomes unknown, keeps its claim, rings one alarm,
    is never killed, and never starts a second run."""
    root, db, _ = _fresh("silence_never_kills_and_never_doubles")
    iid = "RM_SILENT"
    unit = "rm-gemini-job-deadbeefdeadbeefdeadbeefdeadbeef"
    job = root / "job"
    job.mkdir()
    cst = {
        "items": {
            iid: {
                "state": "sent",
                "job": str(job),
                "unit": unit,
                "at": T0,
                "queued_at": T0 - 1.0,
                "kind": "gemini",
                "whole": True,
                "direct": True,
                "host": None,
                "attempt": f"{iid}-deadbeefdeadbeefdeadbeefdeadbeef",
                "request": {"provider": "gemini", "model": GL.DEFAULT_MODEL},
            }
        }
    }
    kills = []
    CL.reconcile_routed(cst, iid, T0 + 300.0, {"control_db": db, "kill": lambda *a: kills.append(a)},
                        alive=lambda _u: None)
    assert cst["items"][iid]["state"] == "unknown"
    assert CL.claim_refusal(iid, cst) is not None
    assert kills == []
    alarms_1 = RC.open_alarms()
    assert len(alarms_1) == 1 and alarms_1[0]["subject"] == f"unknown_run:{unit}", alarms_1
    # Repeated silence past a 45-minute lease does not double-alarm, kill, or release claim.
    later = T0 + 3600.0
    CL.reconcile_routed(cst, iid, later, {"control_db": db, "kill": lambda *a: kills.append(a)},
                        alive=lambda _u: None)
    assert cst["items"][iid]["state"] == "unknown"
    assert CL.claim_refusal(iid, cst) is not None
    assert kills == []
    alarms_2 = RC.open_alarms()
    assert len(alarms_2) == 1 and alarms_2[0]["trips"] == 1, alarms_2

    # Past a 45-minute lease, work_router.offer_rows and codex_lane.plan start no second run for an unknown item.
    from unittest.mock import patch

    item_obj = WR.model.Item(iid, 0)
    item_obj.title = "Silent item"
    item_obj.home = {"home": "pipeline:test"}
    lane_view = {"items": {iid: {"decision": "launch", "stage": "ready", "why": "ready"}}}
    with patch.object(WR.MW, "mods", return_value=set()), \
            patch.object(WR.order_signals, "prose_text", return_value=""), \
            patch.object(WR.CL, "desktop_takes", return_value={}):
        offers_unclaimed = WR.offer_rows({iid: item_obj}, lane_view, {}, {}, later, {})
        offers_unknown = WR.offer_rows({iid: item_obj}, lane_view, cst, {}, later, {})
    assert [o["item"] for o in offers_unclaimed] == [iid], offers_unclaimed
    assert [o["item"] for o in offers_unknown] == [], offers_unknown

    cfg_plan = {"codex_lane": {"enabled": True, "max_live": 4, "max_live_reviews": 4}, "machine_load_per_core": 2.0}
    facts_plan = {
        "items": {iid: {"title": "Silent item", "effect": "cmd:false", "verdict": "fails", "needs": "offline"}},
        "load": 1.0,
        "cores": 14,
        "runs": {},
    }
    planned = CL.plan(cfg_plan, cst, facts_plan, later, (True, "ok"), (True, "ok"), (True, "ok"), lambda _u: None)
    assert iid in planned["take"] and iid not in planned["send"], planned
    assert any(r.get("item") == iid and r.get("decision") == "unknown" for r in planned["rows"]), planned["rows"]

    # Even if codex_lane.step raises on a tick past a 45-minute lease, an unknown direct routed run keeps its claim.
    st_err = {"codex_lane": cst}
    facts_err = {"items": {iid: {"title": "Silent item", "effect": "cmd:false"}}}
    out_facts, err_rows = CL.step(
        {"codex_lane": {"enabled": True}}, st_err, facts_err, later,
        {"codex_advice": lambda: (_ for _ in ()).throw(RuntimeError("advice broken"))},
        False, (True, "ok"),
    )
    assert iid not in (out_facts.get("items") or {}), (out_facts, err_rows)
    assert any(r.get("decision") == "blind" for r in err_rows), err_rows

    # Work Desktop refinement 1: sync_host_results keeps the claim before DESKTOP_NO_FOLDER_S, and marks a send whose
    # job folder never reached origin/main as refused before pickup once DESKTOP_NO_FOLDER_S elapses.
    wd_nf = "RM_WD_NO_FOLDER"
    cst_nf = {
        "items": {
            wd_nf: {
                "state": "sent",
                "at": T0,
                "queued_at": T0,
                "host": GL.WORK_DESKTOP,
                "attempt": f"{wd_nf}-1111",
                "direct": True,
                "request": {"provider": "gemini", "model": GL.DEFAULT_MODEL},
            }
        }
    }
    CL.sync_host_results(
        cst_nf,
        reader=lambda _h, _a: {"alive": None, "no_folder": True, "why": "job folder absent"},
        now=T0 + CL.DESKTOP_NO_FOLDER_S - 60.0,
    )
    assert cst_nf["items"][wd_nf]["remote_alive"] is None, cst_nf["items"][wd_nf]
    assert not cst_nf["items"][wd_nf].get("remote_refused"), cst_nf["items"][wd_nf]
    CL.sync_host_results(
        cst_nf,
        reader=lambda _h, _a: {"alive": None, "no_folder": True, "why": "job folder absent"},
        now=T0 + CL.DESKTOP_NO_FOLDER_S + 1.0,
    )
    assert cst_nf["items"][wd_nf]["remote_alive"] is False, cst_nf["items"][wd_nf]
    assert "origin/main" in (cst_nf["items"][wd_nf].get("remote_refused") or ""), cst_nf["items"][wd_nf]

    # Work Desktop refinements 2 & 3: desktop_awaiting_pass delays unknown for no_receipt sends up to
    # DESKTOP_NO_PASS_ALARM_S while keeping the claim; retire_closed_unpicked retires closed unpicked items and clears
    # any open unknown_run alarm.
    _, db_wd, _ = _fresh("silence_work_desktop_refinements")
    wd_id = "RM_WD_UNPICKED"
    wd_unit = "rm-wd-job-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    cst_wd = {
        "items": {
            wd_id: {
                "state": "sent",
                "at": T0,
                "queued_at": T0,
                "host": GL.WORK_DESKTOP,
                "unit": wd_unit,
                "attempt": f"{wd_id}-aaaa",
                "direct": True,
                "remote_alive": None,
                "no_receipt": True,
                "worker_last_pass": T0 - 60.0,
                "request": {"provider": "gemini", "model": GL.DEFAULT_MODEL, "paths": ["src/example.py"]},
            }
        }
    }
    before_alarm = T0 + 600.0
    assert CL.desktop_awaiting_pass(cst_wd["items"][wd_id], before_alarm) is True
    CL.reconcile_routed(cst_wd, wd_id, before_alarm, {"control_db": db_wd})
    assert cst_wd["items"][wd_id]["state"] == "sent", cst_wd["items"][wd_id]
    assert CL.claim_refusal(wd_id, cst_wd) is not None
    assert RC.open_alarms() == []

    after_alarm = T0 + CL.DESKTOP_NO_PASS_ALARM_S + 1.0
    assert CL.desktop_awaiting_pass(cst_wd["items"][wd_id], after_alarm) is False
    CL.reconcile_routed(cst_wd, wd_id, after_alarm, {"control_db": db_wd})
    assert cst_wd["items"][wd_id]["state"] == "unknown", cst_wd["items"][wd_id]
    assert CL.claim_refusal(wd_id, cst_wd) is not None
    wd_alarms = RC.open_alarms()
    assert len(wd_alarms) == 1 and wd_alarms[0]["subject"] == f"unknown_run:{wd_unit}", wd_alarms

    returned_files = []
    # Open ticket is NOT retired.
    assert CL.retire_closed_unpicked(
        cst_wd, wd_id, after_alarm + 10.0,
        fx={"ledger_state": lambda _i: "proposed", "routed_files": lambda i, p, b: returned_files.append((i, p, b))},
    ) is False
    assert wd_id in cst_wd["items"] and len(RC.open_alarms()) == 1
    # Closed unpicked ticket IS retired, its files returned, and its unknown_run alarm cleared.
    assert CL.retire_closed_unpicked(
        cst_wd, wd_id, after_alarm + 20.0,
        fx={"ledger_state": lambda _i: "done", "routed_files": lambda i, p, b: returned_files.append((i, p, b))},
    ) is True
    assert wd_id not in cst_wd["items"]
    assert any(w["item"] == wd_id for w in cst_wd.get("withdrawn") or []), cst_wd
    assert returned_files == [(wd_id, ["src/example.py"], False)], returned_files
    assert RC.open_alarms() == [], RC.open_alarms()

    # Unknown run with no unit (e.g. lost launch receipt or Work Desktop receipt without unit): alarm opens under
    # attempt, does not double-ring if unit arrives later while still silent, and closes on confirmed sign of life or end.
    _, db_nu, _ = _fresh("silence_unknown_no_unit_clears")
    nu_id = "RM_NO_UNIT_UNKNOWN"
    nu_attempt = f"{nu_id}-bbbb"
    cst_nu = {
        "items": {
            nu_id: {
                "state": "sent",
                "at": T0,
                "queued_at": T0,
                "host": GL.WORK_DESKTOP,
                "unit": None,
                "attempt": nu_attempt,
                "direct": True,
                "remote_alive": None,
                "request": {"provider": "gemini", "model": GL.DEFAULT_MODEL},
            }
        }
    }
    CL.reconcile_routed(cst_nu, nu_id, T0 + 300.0, {"control_db": db_nu})
    assert cst_nu["items"][nu_id]["state"] == "unknown", cst_nu["items"][nu_id]
    nu_alarms = RC.open_alarms()
    assert len(nu_alarms) == 1 and nu_alarms[0]["subject"] == f"unknown_run:{nu_attempt}", nu_alarms
    # Even if a later tick learns a unit name while still silent, no second alarm opens; once alive, the original closes.
    cst_nu["items"][nu_id]["unit"] = "rm-wd-discovered-unit"
    CL.reconcile_routed(cst_nu, nu_id, T0 + 600.0, {"control_db": db_nu})
    assert len(RC.open_alarms()) == 1, RC.open_alarms()
    cst_nu["items"][nu_id]["remote_alive"] = True
    CL.reconcile_routed(cst_nu, nu_id, T0 + 900.0, {"control_db": db_nu})
    assert cst_nu["items"][nu_id]["state"] == "sent", cst_nu["items"][nu_id]
    assert RC.open_alarms() == [], RC.open_alarms()

    # Also verify confirmed end (life=False) with unit still None closes the unknown_run:<attempt> alarm.
    _, db_nu_end, _ = _fresh("silence_unknown_no_unit_end_clears")
    cst_nu_end = {
        "items": {
            nu_id: {
                "state": "sent",
                "at": T0,
                "queued_at": T0,
                "host": GL.WORK_DESKTOP,
                "unit": None,
                "attempt": nu_attempt,
                "direct": True,
                "remote_alive": None,
                "request": {"provider": "gemini", "model": GL.DEFAULT_MODEL},
            }
        }
    }
    CL.reconcile_routed(cst_nu_end, nu_id, T0 + 300.0, {"control_db": db_nu_end})
    assert len(RC.open_alarms()) == 1 and RC.open_alarms()[0]["subject"] == f"unknown_run:{nu_attempt}"
    cst_nu_end["items"][nu_id]["remote_alive"] = False
    cst_nu_end["items"][nu_id]["remote_result"] = {"state": "whole_returned", "outcome": "done", "why": "landed"}
    import detached_helper as DH
    orig_log = DH.conductor_log_path
    DH.conductor_log_path = lambda: str(root / "nu_conductor.log")
    try:
        CL.reconcile_routed(cst_nu_end, nu_id, T0 + 600.0, {
            "control_db": db_nu_end,
            "routed_files": lambda *_a: None,
            "end_check": lambda _i: ("holds", "ok"),
        })
    finally:
        DH.conductor_log_path = orig_log
    assert cst_nu_end["items"][nu_id]["state"] == "whole_returned", cst_nu_end["items"][nu_id]
    assert RC.open_alarms() == [], RC.open_alarms()


def t_switch_ships_on_and_off_behaves_as_today():
    """Switch router.route_marks ships ON; setting it OFF disables route marking, plan skipping, and unknown alarms."""
    root, db, _ = _fresh("switch_ships_on_and_off_behaves_as_today")
    assert C.ROUTE_MARKS_SETTING in S.DECLARATIONS
    assert S.setting(C.ROUTE_MARKS_SETTING, p=db) is True

    # Turn switch off in temp control store.
    S.set_values({C.ROUTE_MARKS_SETTING: False}, "test switch off", p=db)
    assert S.setting(C.ROUTE_MARKS_SETTING, p=db) is False
    on, _ = C.route_marks_enabled(p=db)
    assert on is False

    # Missing program does NOT set a mark or ring an alarm when switch is off.
    r = C.mark_route_down("Archmagi", "agy", "agy", "agy program not found",
                          reason_kind="missing_program", p=db, now=T0)
    assert r["enabled"] is False and r["marked"] is False and r["alarm_rung"] is False, r
    assert C.route_marks(p=db, only_down=True) == []
    assert RC.open_alarms() == []

    # Silent run stays 'sent' (today's behaviour) and rings no alarm when switch is off.
    job = root / "job_off"
    job.mkdir()
    cst = {
        "items": {
            "RM_OFF": {
                "state": "sent", "job": str(job), "unit": "rm-gemini-job-00001111222233334444555566667777",
                "at": T0, "queued_at": T0, "kind": "gemini", "whole": True, "direct": True, "host": None,
                "attempt": "RM_OFF-00001111222233334444555566667777",
                "request": {"provider": "gemini", "model": GL.DEFAULT_MODEL},
            }
        }
    }
    CL.reconcile_routed(cst, "RM_OFF", T0 + 120.0, {"control_db": db}, alive=lambda _u: None)
    assert cst["items"]["RM_OFF"]["state"] == "sent"
    assert RC.open_alarms() == []

    # Pre-existing down mark is skipped while switch is ON, and ignored by route_down_mark and work_router.plan when OFF.
    _, db_pre, _ = _fresh("switch_off_ignores_existing_mark")
    r_pre = C.mark_route_down("Archmagi", "agy", "agy", "agy program not found",
                              reason_kind="missing_program", p=db_pre, now=T0)
    assert r_pre["marked"] is True, r_pre
    rows_on = WR.plan(_snapshot([_offer("RM_SWITCH_PLAN", provider_order="gemini")]))
    assert rows_on[0]["provider"] is None and "agy program not found" in rows_on[0]["why"], rows_on
    S.set_values({C.ROUTE_MARKS_SETTING: False}, "test switch off with existing mark", p=db_pre)
    assert C.route_down_mark("Archmagi", "agy", "agy", p=db_pre) is None
    rows_off = WR.plan(_snapshot([_offer("RM_SWITCH_PLAN", provider_order="gemini")]))
    assert rows_off[0]["provider"] == "Gemini" and rows_off[0]["machine"] == "Archmagi", rows_off


def t_healthy_route_stays_green():
    """STAYS GREEN: a healthy route with a passing run and live sign of life sets no mark and rings no alarm."""
    root, db, _ = _fresh("healthy_route_stays_green")
    clone = root / "clone"
    job = root / "job"
    clone.mkdir()
    job.mkdir()
    ok_proc = lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout="landed\n", stderr="")
    res = GL.run(str(clone), "Healthy ticket", GL.DEFAULT_MODEL, str(job), "cmd:true",
                 runner=ok_proc, check=lambda e, c: ("holds", "all green"),
                 canary=lambda _c: {"ok": True}, machine="Archmagi", control_db=db, now=T0)
    assert res["state"] == "whole_returned" and res["outcome"] == "holds", res
    assert C.route_marks(p=db, only_down=True) == []
    assert RC.open_alarms() == []
    rows = WR.plan(_snapshot([_offer("RM_HEALTHY", provider_order="gemini")]))
    assert rows[0]["provider"] == "Gemini" and rows[0]["machine"] == "Archmagi", rows


def main():
    tests = [
        t_first_route_failure_sets_one_mark,
        t_marked_route_rings_one_alarm,
        t_work_failure_never_marks_a_route,
        t_a_failed_scratch_clone_never_marks_a_route,
        t_plan_skips_a_marked_route,
        t_probe_clears_the_mark,
        t_silence_never_kills_and_never_doubles,
        t_switch_ships_on_and_off_behaves_as_today,
        t_healthy_route_stays_green,
    ]
    failed = 0
    try:
        for fn in tests:
            try:
                fn()
                print("ok   %s" % fn.__name__)
            except Exception as exc:  # noqa: BLE001 - report every test
                failed += 1
                print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, str(exc)[:600]))
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    print("%d of %d route-down unit tests passed" % (len(tests) - failed, len(tests)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
