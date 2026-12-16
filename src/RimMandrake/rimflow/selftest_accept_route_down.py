#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_MARK_ROUTE_DOWN_ONCE_WITH_ONE_ALARM.

Spec: design/specs/2026-12-07-one-decider/tickets.md (section RIMMANDRAKE_MARK_ROUTE_DOWN_ONCE_WITH_ONE_ALARM).
Boundary: design/specs/2026-12-07-one-decider/route_down_boundary.md.

Runs the real control.py, gemini_lane.py, codex_lane.py, work_router.py and refusal_contract.py code against fakes
(fake clock, fake launchers/runners/probes, temporary control store, temporary alarm store) on all six scenarios of the
section. Never touches live state.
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
_TMP = tempfile.mkdtemp(prefix="rm-accept-route-down-")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.db")
os.environ["RM_REFUSAL_DIR"] = os.path.join(_TMP, "refusal")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "state")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(_TMP, "handoffs.jsonl")

import codex_lane as CL  # noqa: E402
import control as C  # noqa: E402
import gemini_lane as GL  # noqa: E402
import refusal_contract as RC  # noqa: E402
import work_router as WR  # noqa: E402

T0 = 1796700000.0


def _fresh_env(name):
    """Give each scenario its own isolated control.db, refusal_contract dir and job dir."""
    root = Path(_TMP) / name
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    db = str(root / "control.db")
    refusal = str(root / "refusal")
    state = str(root / "state")
    os.environ["RM_CONTROL_DB"] = db
    os.environ["RM_REFUSAL_DIR"] = refusal
    os.environ["RM_DISPATCHER_STATE"] = state
    os.environ["RM_HANDOFF_JOURNAL"] = str(root / "handoffs.jsonl")
    ledger = root / "ledger" / "events.jsonl"
    ledger.parent.mkdir()
    ledger.write_text("", encoding="utf-8")
    os.environ["RIMFLOW_LEDGER"] = str(ledger)  # an empty ledger of its own: no fold of the checkout's real ledger
    C.init(db)
    return root, db, refusal


def _snapshot(offers, *, arch_gemini=True, arch_claude=True, steve_claude=True, arch_codex=False, route_marks=None):
    """Minimal realistic work_router snapshot with Archmagi Gemini + Claude/SteveDesktop routes."""
    accounts = {
        "agy": {"state": "MEASURED", "stale": False, "left": 80.0, "session": {}},
        "system": {"state": "MEASURED", "stale": False, "left": 60.0, "line": 10.0, "session": {}},
        "codex": {"state": "MEASURED", "stale": False, "left": 50.0, "line": 25.0, "session": {}},
    }
    machines = {
        "Archmagi": {
            "live_account": "system" if arch_claude else None,
            "load": 2.0,
            "load_open": True,
            "free_slots": 4 if arch_claude else 0,
            "slots_stale": False,
            "gate": True if arch_claude else False,
            "gemini_account": "agy" if arch_gemini else None,
            "gemini_why": None if arch_gemini else "no Gemini room",
        },
        "SteveDesktop": {
            "live_account": "system" if steve_claude else None,
            "load": 1.0,
            "load_open": True,
            "free_slots": 2 if steve_claude else 0,
            "slots_stale": False,
            "gate": True if steve_claude else False,
            "gemini_account": None,
            "gemini_why": "no Gemini on SteveDesktop",
        },
    }
    snap = {
        "accounts": accounts,
        "machines": machines,
        "lanes": {"Codex": {"slots": {"build": 2 if arch_codex else 0, "review": 0}}},
        "offers": offers,
    }
    if route_marks is not None:
        snap["route_marks"] = route_marks
    return snap


def _offer(iid, *, provider_order=None, has_check=True, model=None):
    return {
        "item": iid,
        "codex_only": False,
        "provider_order": provider_order,
        "model": model,
        "blind_judge": False,
        "art": False,
        "has_check": has_check,
        "home": "pipeline",
        "picture": False,
        "test_proven": False,
        "codex_kind": "build",
        "needs": "offline",
        "read_only": False,
        "host_no": {},
    }


def _missing_agy_runner(*args, **kwargs):
    raise FileNotFoundError(2, "No such file or directory", "agy")


def _ok_canary(_clone):
    return {"ok": True, "harness": "agy", "host": "Archmagi"}


def hundred_and_ten_missing_program():
    """110 ready tickets with no order and a missing agy program give one mark, one alarm and no second failed start
    on that route. The tickets start on other routes."""
    root, db, _ = _fresh_env("hundred_and_ten_missing_program")
    clone = root / "clone"
    clone.mkdir()
    now = T0
    agy_starts = 0
    started_other = []

    def counting_missing_runner(argv, **kwargs):
        nonlocal agy_starts
        agy_starts += 1
        raise FileNotFoundError(2, "No such file or directory", argv[0])

    tickets = [f"RIMMANDRAKE_TICKET_{i:03d}" for i in range(1, 111)]
    for idx, iid in enumerate(tickets):
        now += 5.0
        rows = WR.plan(_snapshot([_offer(iid)]))
        assert len(rows) == 1, rows
        row = rows[0]
        if row["provider"] == "Gemini":
            job_dir = root / f"job_{idx}"
            job_dir.mkdir()
            res = GL.run(str(clone), f"Work {iid}", GL.DEFAULT_MODEL, str(job_dir), "cmd:true",
                         runner=counting_missing_runner, canary=_ok_canary, machine="Archmagi",
                         control_db=db, now=now)
            assert res["state"] == "void", res
            # Re-plan the first ticket immediately: it must now route to another open provider.
            retry_rows = WR.plan(_snapshot([_offer(iid)]))
            assert retry_rows[0]["provider"] == "Claude", retry_rows
            started_other.append((iid, retry_rows[0]["provider"], retry_rows[0]["machine"]))
        else:
            assert row["provider"] == "Claude", row
            started_other.append((iid, row["provider"], row["machine"]))

    assert agy_starts == 1, f"expected exactly 1 failed start on missing agy route, got {agy_starts}"
    marks = C.route_marks(p=db, only_down=True)
    assert len(marks) == 1, f"expected 1 down route mark, got {marks}"
    assert (marks[0]["machine"], marks[0]["harness"], marks[0]["account"]) == ("Archmagi", "agy", "agy"), marks[0]
    assert marks[0]["reason_kind"] == "missing_program", marks[0]
    assert "agy" in marks[0]["cause"].lower(), marks[0]
    alarms = RC.open_alarms()
    assert len(alarms) == 1, f"expected 1 open alarm, got {alarms}"
    assert alarms[0]["trips"] == 1, alarms[0]
    assert len(started_other) == 110, f"expected all 110 tickets routed elsewhere, got {len(started_other)}"


def ordered_ticket_waits_with_cause():
    """A ticket ordered to Gemini waits and shows 'agy program not found'."""
    root, db, _ = _fresh_env("ordered_ticket_waits_with_cause")
    clone = root / "clone"
    job_dir = root / "job"
    clone.mkdir()
    job_dir.mkdir()
    GL.run(str(clone), "Trigger missing agy", GL.DEFAULT_MODEL, str(job_dir), "cmd:true",
           runner=_missing_agy_runner, canary=_ok_canary, machine="Archmagi", control_db=db, now=T0)

    rows = WR.plan(_snapshot([_offer("RIMMANDRAKE_ORDERED_GEMINI", provider_order="gemini")]))
    assert len(rows) == 1, rows
    row = rows[0]
    assert row["provider"] is None and row["machine"] is None, f"ordered ticket must wait: {row}"
    assert "agy program not found" in row["why"], f"wait must show 'agy program not found': {row}"


def failed_work_check_sets_no_mark():
    """A job whose outcome check fails leaves the route open."""
    root, db, _ = _fresh_env("failed_work_check_sets_no_mark")
    clone = root / "clone"
    job_dir = root / "job"
    clone.mkdir()
    job_dir.mkdir()

    def ok_runner(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, stdout="worked on ticket\n", stderr="")

    res = GL.run(str(clone), "Work ticket", GL.DEFAULT_MODEL, str(job_dir), "cmd:false",
                 runner=ok_runner, check=lambda eff, cl: ("fails", "unit test red"),
                 canary=_ok_canary, machine="Archmagi", control_db=db, now=T0)
    assert res["state"] == "whole_returned" and res["outcome"] == "fails", res
    assert C.route_marks(p=db, only_down=True) == [], C.route_marks(p=db, only_down=True)
    assert RC.open_alarms() == [], RC.open_alarms()
    rows = WR.plan(_snapshot([_offer("RIMMANDRAKE_NEXT_AFTER_WORK_FAIL")]))
    assert rows[0]["provider"] == "Gemini" and rows[0]["machine"] == "Archmagi", rows


def probe_passes_route_reopens():
    """The program returns; the next probe clears the mark, and a waiting ticket starts."""
    root, db, _ = _fresh_env("probe_passes_route_reopens")
    clone = root / "clone"
    job_dir = root / "job"
    clone.mkdir()
    job_dir.mkdir()
    GL.run(str(clone), "Trigger missing agy", GL.DEFAULT_MODEL, str(job_dir), "cmd:true",
           runner=_missing_agy_runner, canary=_ok_canary, machine="Archmagi", control_db=db, now=T0)

    # Waiting ticket cannot start while marked down.
    waiting = WR.plan(_snapshot([_offer("RIMMANDRAKE_WAIT_REOPEN", provider_order="gemini")]))
    assert waiting[0]["provider"] is None and "agy program not found" in waiting[0]["why"], waiting

    # Probe fails while agy is still missing -> mark stays down, no second alarm.
    first_probe = C.probe_marked_routes(
        p=db, now=T0 + 60.0,
        probe_fn=lambda mark: C.probe_route(mark, runner=_missing_agy_runner, stat_fn=lambda _p: True),
    )
    assert len(first_probe) == 1 and first_probe[0]["action"] == "still_down", first_probe
    assert len(C.route_marks(p=db, only_down=True)) == 1
    assert len(RC.open_alarms()) == 1 and RC.open_alarms()[0]["trips"] == 1

    # Spacing limit: another probe 30 s later is skipped so a sick machine is not hammered.
    spaced = C.probe_marked_routes(
        p=db, now=T0 + 90.0,
        probe_fn=lambda _m: (_ for _ in ()).throw(AssertionError("probe ran inside spacing window")),
    )
    assert len(spaced) == 1 and spaced[0]["action"] == "skipped_spacing", spaced

    # Program returns; after spacing window, probe passes -> mark clears, clearing recorded, alarm closes.
    def version_ok(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, stdout="agy 1.2.3\n", stderr="")

    reopen_at = T0 + 60.0 + C.ROUTE_PROBE_SPACING_S + 1.0
    cleared = C.probe_marked_routes(
        p=db, now=reopen_at,
        probe_fn=lambda mark: C.probe_route(mark, runner=version_ok, stat_fn=lambda _p: True),
    )
    assert len(cleared) == 1 and cleared[0]["action"] == "cleared", cleared
    assert C.route_marks(p=db, only_down=True) == []
    assert RC.open_alarms() == [], f"alarm must close on probe pass: {RC.open_alarms()}"
    # Clearing is recorded in control store acts.
    conn = C.read(db)
    try:
        acts = [dict(r) for r in conn.execute("SELECT kind, scope, why FROM acts ORDER BY rev").fetchall()]
    finally:
        conn.close()
    assert any(a["kind"] == "route_up" for a in acts), acts

    # Waiting ticket now gets the Gemini route on Archmagi.
    reopened = WR.plan(_snapshot([_offer("RIMMANDRAKE_WAIT_REOPEN", provider_order="gemini")]))
    assert reopened[0]["provider"] == "Gemini" and reopened[0]["machine"] == "Archmagi", reopened


def silent_run_keeps_its_claim():
    """A run with no sign of life is unknown, keeps its claim and rings one alarm."""
    root, db, _ = _fresh_env("silent_run_keeps_its_claim")
    iid = "RIMMANDRAKE_SILENT_RUN"
    unit = "rm-gemini-job-abcdef0123456789abcdef0123456789"
    job_dir = root / "silent_job"
    job_dir.mkdir()
    cst = {
        "items": {
            iid: {
                "state": "sent",
                "job": str(job_dir),
                "unit": unit,
                "at": T0,
                "queued_at": T0 - 5.0,
                "kind": "gemini",
                "whole": True,
                "direct": True,
                "host": None,
                "attempt": f"{iid}-abcdef0123456789abcdef0123456789",
                "request": {"provider": "gemini", "model": GL.DEFAULT_MODEL},
            }
        }
    }
    kills = []
    fx = {
        "control_db": db,
        "kill": lambda *a, **k: kills.append((a, k)),
    }
    # First silent tick: alive returns None (no sign of life).
    CL.reconcile_routed(cst, iid, T0 + 120.0, fx, alive=lambda _u: None)
    rec = cst["items"][iid]
    assert rec["state"] == "unknown", rec
    assert CL.claim_refusal(iid, cst), "silent/unknown run must keep its claim"
    assert kills == [], f"silence must never kill a run: {kills}"
    alarms = RC.open_alarms()
    assert len(alarms) == 1 and alarms[0]["subject"] == f"unknown_run:{unit}", alarms

    # Second silent tick: still unknown, claim stays, NO second alarm trip.
    CL.reconcile_routed(cst, iid, T0 + 240.0, fx, alive=lambda _u: None)
    assert cst["items"][iid]["state"] == "unknown"
    assert CL.claim_refusal(iid, cst)
    alarms = RC.open_alarms()
    assert len(alarms) == 1 and alarms[0]["trips"] == 1, alarms


def stale_lease():
    """No second start while the first machine has not confirmed the end (the failure stale-lease)."""
    root, db, _ = _fresh_env("stale_lease")
    iid = "RIMMANDRAKE_STALE_LEASE"
    unit = "rm-codex-job-11112222333344445555666677778888"
    job_dir = root / "stale_job"
    job_dir.mkdir()
    cst = {
        "items": {
            iid: {
                "state": "sent",
                "job": str(job_dir),
                "unit": unit,
                "at": T0,
                "queued_at": T0 - 5.0,
                "kind": "build",
                "whole": True,
                "direct": True,
                "host": "SteveDesktop",
                "attempt": f"{iid}-11112222333344445555666677778888",
                "request": {"provider": "codex"},
            }
        }
    }
    # 50 minutes elapse (past a 45-minute lease), and SteveDesktop has not confirmed the end.
    later = T0 + 50 * 60.0
    CL.sync_host_results(cst, reader=lambda host, attempt: {"alive": None, "why": "COULD NOT LOOK: ssh unreachable"})
    CL.reconcile_routed(cst, iid, later, {"control_db": db})

    assert cst["items"][iid]["state"] == "unknown", cst["items"][iid]
    assert CL.claim_refusal(iid, cst), "claim must remain held past 45-minute lease until machine confirms end"

    # codex_lane.plan must keep the item claimed and launch NO second start.
    cfg = {"codex_lane": {"enabled": True, "max_live": 4, "max_live_reviews": 4}, "machine_load_per_core": 2.0}
    facts = {
        "items": {iid: {"title": "Stale lease ticket", "effect": "cmd:false", "verdict": "fails", "needs": "offline"}},
        "load": 1.0,
        "cores": 14,
        "runs": {},
    }
    out = CL.plan(cfg, cst, facts, later, (True, "ok"), (True, "ok"), (True, "ok"), lambda _u: None)
    assert iid in out["take"], f"unknown run must stay taken: {out}"
    assert iid not in out["send"], f"stale lease must never trigger a second start: {out}"

    # Once SteveDesktop confirms the end, the unknown alarm closes and the job settles.
    CL.sync_host_results(cst, reader=lambda host, attempt: {
        "alive": False,
        "result": {"state": "whole_returned", "outcome": "done", "why": "landed"},
        "finished_at": later + 10.0,
    })
    log_path = root / "conductor.log"
    orig_log = None
    import detached_helper as DH
    orig_log = DH.conductor_log_path
    DH.conductor_log_path = lambda: str(log_path)
    try:
        CL.reconcile_routed(cst, iid, later + 15.0, {
            "control_db": db,
            "routed_files": lambda *_a: None,
            "end_check": lambda _i: ("holds", "ok"),
        })
    finally:
        DH.conductor_log_path = orig_log

    assert cst["items"][iid]["state"] == "whole_returned", cst["items"][iid]
    assert CL.claim_refusal(iid, cst) is None, "claim releases once machine confirms end"
    assert RC.open_alarms() == [], f"unknown alarm must close after confirmed end: {RC.open_alarms()}"


def _ledger_reads():
    """Record every ledger file that model._read_one parses while the scenarios run. -> (list, undo)."""
    import model as LM
    seen = []
    orig = LM._read_one

    def spy(path, *a, **k):
        seen.append(os.path.abspath(path))
        return orig(path, *a, **k)

    LM._read_one = spy
    return seen, lambda: setattr(LM, "_read_one", orig)


def main():
    seen, undo = _ledger_reads()
    scenarios = [
        hundred_and_ten_missing_program,
        ordered_ticket_waits_with_cause,
        failed_work_check_sets_no_mark,
        probe_passes_route_reopens,
        silent_run_keeps_its_claim,
        stale_lease,
    ]
    failed = 0
    try:
        for fn in scenarios:
            try:
                fn()
                print("ok   %s" % fn.__name__)
            except Exception as exc:  # noqa: BLE001 - report every scenario
                failed += 1
                print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, str(exc)[:600]))
        outside = sorted({p for p in seen if not p.startswith(os.path.abspath(_TMP) + os.sep)})
        if outside:
            failed += 1
            print("FAIL ledger_reads_stay_in_temp: the scenarios parsed %d ledger file(s) outside the temporary root, "
                  "e.g. %s" % (len(outside), outside[0]))
        else:
            print("ok   ledger_reads_stay_in_temp (%d ledger file reads, all temporary)" % len(seen))
    finally:
        undo()
        shutil.rmtree(_TMP, ignore_errors=True)
    print("%d of %d route-down acceptance scenarios passed" % (len(scenarios) + 1 - failed, len(scenarios) + 1))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
