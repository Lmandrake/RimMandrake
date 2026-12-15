#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_JOURNAL_EVERY_START_WITH_ITS_OUTCOME.

Spec: design/specs/2026-12-07-one-decider/tickets.md (section RIMMANDRAKE_JOURNAL_EVERY_START_WITH_ITS_OUTCOME).
Boundary: design/specs/2026-12-07-one-decider/route_journal_boundary.md.

Runs the real route_journal.py, detached_helper.py, whole_jobs.py and codex_lane.py code against fakes
(fake clock, fake launchers/runners, temporary clones, temporary hand-off journal, temporary Conductor log,
temporary RM_ROUTE_JOURNAL) on all six scenarios of the section. Never touches live state.
"""
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ.pop("RM_PICKED_ACCOUNT", None)  # a launching run's own pick refused these launches (see run_selftests.LAUNCH_PICK_VARS)
HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

_TMP = tempfile.mkdtemp(prefix="rm-accept-route-journal-")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(_TMP, "conductor.md")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(_TMP, "handoffs.jsonl")
os.environ["RM_HANDOFF_WRITERS"] = os.path.join(_TMP, "writers.json")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.db")
os.environ["RM_ROUTE_JOURNAL"] = os.path.join(_TMP, "route_journal.jsonl")

import codex_lane as CL  # noqa: E402
import control as C  # noqa: E402
import detached_helper as DH  # noqa: E402
import route_journal as RJ  # noqa: E402
import whole_jobs as WJ  # noqa: E402

TOOL = os.path.join(HERE, "route_journal.py")
FAILS = []
T0 = 1796700000.0


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)


def _fresh_scenario(name):
    root = Path(_TMP) / name
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    state = root / "state"
    state.mkdir()
    clone = root / "clone"
    (clone / "src" / "RimMandrake" / "Utils").mkdir(parents=True)
    (clone / "src" / "RimMandrake" / "Utils" / "claude_bounded.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    journal = root / "route_journal.jsonl"
    clog = root / "conductor.md"
    hjournal = root / "handoffs.jsonl"
    writers = root / "writers.json"
    db = root / "control.db"
    os.environ["RM_DISPATCHER_STATE"] = str(state)
    os.environ["RM_CONDUCTOR_LOG"] = str(clog)
    os.environ["RM_HANDOFF_JOURNAL"] = str(hjournal)
    os.environ["RM_HANDOFF_WRITERS"] = str(writers)
    os.environ["RM_CONTROL_DB"] = str(db)
    os.environ["RM_ROUTE_JOURNAL"] = str(journal)
    C.init(str(db))
    return root, state, clone, journal, clog


def _fake_runner(argv, **kwargs):
    cmd = list(argv or ())
    if cmd[:2] == ["git", "grep"] and "-e" in cmd:
        idx = cmd.index("-e")
        item = cmd[idx + 1] if idx + 1 < len(cmd) else ""
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"event": "file", "id": item}) + "\n", "")
    if cmd and cmd[0] == "systemctl":
        return subprocess.CompletedProcess(cmd, 0, "inactive\n", "")
    if cmd and cmd[0] == "./publish":
        return subprocess.CompletedProcess(cmd, 0, "PUBLISHED 1111111\n", "")
    return subprocess.CompletedProcess(cmd, 0, "", "")


def _run_card(*args, journal):
    env = dict(os.environ, RM_ROUTE_JOURNAL=str(journal), RM_UNDER_SELFTEST="1")
    return subprocess.run(
        [sys.executable, TOOL, "card", *args],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=30,
        env=env,
    )


def three_providers_three_lines():
    """A job fails on Gemini, fails on Codex and lands on Claude: 3 lines, each with model, cause and outcome."""
    root, state, clone, journal, clog = _fresh_scenario("three_providers")
    iid = "RIMMANDRAKE_THREE_PROVIDERS_ITEM"
    lane_dir = root / "codex_lane"
    lane_dir.mkdir()

    # 1) Start + end on Gemini via real codex_lane.execute + whole_jobs.record_end.
    cst = {"items": {iid: {
        "request": {"provider": "gemini", "model": "gemini-4-neon-high", "effort": "high", "brief": "fix"},
        "queued_at": T0,
    }}}
    facts = {"items": {iid: {"title": "Fix it", "effect": "cmd:true", "needs": "offline"}}}
    cfg = {"codex_lane": {"enabled": True}}
    out_g = {
        "send": [iid], "land": [], "kinds": {iid: "gemini"},
        "rows": [{"item": iid, "why": "Gemini first: check runs a test"}],
        "hand": {"provider": "gemini", "model": "gemini-4-neon-high", "effort": "high",
                 "account": "agy", "direct": True, "whole": True},
        "send_hosts": {},
    }
    fx_g = {"codex_launch": lambda _i, _j: (0, "started", "rm-gemini-job-11111111111111111111111111111111")}
    with patch.object(CL, "lane_dir", return_value=str(lane_dir)):
        CL.execute(cfg, cst, out_g, facts, T0, fx=fx_g)
    rec_g = cst["items"][iid]
    with patch("handoff_record.ledger_state", return_value="open"):
        WJ.record_end(
            iid, rec_g,
            {"state": "whole_returned", "outcome": "done", "why": "Gemini finished; check red"},
            {"result": "success/exited/0", "ended_at": T0 + 60},
            T0 + 60, path=str(clog), check=("fails", "selftest failed on Gemini"),
        )

    # 2) Climb to Codex via real codex_lane.execute + whole_jobs.record_end.
    cst["items"][iid].update({
        "routes_tried": ["gemini:gemini-4-neon-high:high"],
        "climb": {"at": T0 + 70, "step": "provider", "to": "codex:gpt-6.1-sol:high", "why": "Gemini check failed"},
        "request": {"provider": "codex", "model": "gpt-6.1-sol", "effort": "high", "brief": "fix"},
        "queued_at": T0 + 70,
    })
    out_c = {
        "send": [iid], "land": [], "kinds": {iid: "build"},
        "rows": [{"item": iid, "why": "climbed to Codex after Gemini failed"}],
        "hand": {"provider": "codex", "model": "gpt-6.1-sol", "effort": "high",
                 "account": "codex", "direct": True, "whole": True},
        "send_hosts": {},
    }
    fx_c = {"codex_launch": lambda _i, _j: (0, "started", "rm-codex-job-22222222222222222222222222222222")}
    with patch.object(CL, "lane_dir", return_value=str(lane_dir)):
        CL.execute(cfg, cst, out_c, facts, T0 + 80, fx=fx_c)
    rec_c = cst["items"][iid]
    with patch("handoff_record.ledger_state", return_value="open"):
        WJ.record_end(
            iid, rec_c,
            {"state": "whole_returned", "outcome": "done", "why": "Codex finished; check still red"},
            {"result": "success/exited/0", "ended_at": T0 + 180},
            T0 + 180, path=str(clog), check=("fails", "selftest still failed on Codex"),
        )

    # 3) Climb to Claude via real detached_helper.launch + detached_helper.finish.
    rc, msg = DH.launch(
        "BENCH", iid, "Climbed from Codex; finish and close.", "opus", 0, 10.0,
        now=T0 + 200, runner=_fake_runner, known={iid}, clone=str(clone),
        skip_launch_checks="test",
        extra={"by_program": "list_dispatch", "climb_step": "model",
               "why_chosen": "climbed to Claude Opus after Gemini and Codex failed"},
    )
    check(rc == 0, f"three_providers_three_lines: Claude launch failed ({rc}): {msg}")
    unit_claude = msg.splitlines()[0].split()[1]
    rec_cl = DH.read_record(unit_claude)
    Path(rec_cl["out"]).write_text(json.dumps({
        "result": "Fixed and closed.",
        "modelUsage": {"claude-opus-4-6": {"inputTokens": 4000, "outputTokens": 1000}},
    }), encoding="utf-8")
    Path(rec_cl["err"]).write_text("", encoding="utf-8")
    fake_item = {"state": "done", "notes": [], "rest": {"unit": unit_claude, "sha": "cafe9876543"}}
    with patch.object(DH, "unlanded_work", return_value="none"):
        frc, fmsg = DH.finish(
            unit_claude, now=T0 + 320,
            env={"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"},
            runner=_fake_runner, log_path=str(clog),
            item_reader=lambda _c, _i: fake_item,
            waker=lambda *a, **kw: "quiet",
            plan_gates={"boot": lambda: (None, None, [])},
        )
    check(frc == 0, f"three_providers_three_lines: Claude finish failed ({frc}): {fmsg}")

    raw_lines = [ln for ln in journal.read_text(encoding="utf-8").splitlines() if ln.strip()]
    check(len(raw_lines) == 3, f"three_providers_three_lines: expected 3 journal lines, got {len(raw_lines)}: {raw_lines}")
    entries = RJ.read_entries(str(journal))
    if len(entries) == 3:
        g, c, cl = entries
        check(g["provider"] == "gemini" and g["model"] == "gemini-4-neon-high" and g["outcome"] == RJ.OUTCOME_FAILED,
              f"three_providers: bad gemini row: {g}")
        check("selftest failed" in (g.get("cause") or ""), f"three_providers: gemini cause missing: {g}")
        check(c["provider"] == "codex" and c["model"] == "gpt-6.1-sol" and c["outcome"] == RJ.OUTCOME_FAILED,
              f"three_providers: bad codex row: {c}")
        check("still failed" in (c.get("cause") or ""), f"three_providers: codex cause missing: {c}")
        check(cl["provider"] == "claude" and cl["model"] == "opus" and cl["outcome"] == RJ.OUTCOME_LANDED_CLIMB,
              f"three_providers: bad claude row: {cl}")
        check(cl.get("cause") == "closed (done)", f"three_providers: wrong Claude landing cause: {cl}")
        check(cl.get("landed_sha") == "cafe9876543", f"three_providers: claude landed_sha missing: {cl}")


def system_kill_is_not_a_model_failure():
    """A run killed by the system counts under 'killed by the system' and not 'failed'."""
    root, state, clone, journal, clog = _fresh_scenario("system_kill")
    iid = "RIMMANDRAKE_SYSKILL_ITEM"

    # Codex run killed by SIGKILL via whole_jobs.record_end.
    unit_c = "rm-codex-job-33333333333333333333333333333333"
    RJ.record_start(job=iid, kind="build", machine="Archmagi", harness="codex", model="gpt-6.1-sol",
                    effort="high", account="codex", unit=unit_c, why_chosen="lane", climb_step=0,
                    now=T0, path=str(journal))
    rec_c = {"unit": unit_c, "host": "Archmagi", "job": str(root / "cjob"),
             "request": {"provider": "codex", "model": "gpt-6.1-sol", "effort": "high"}}
    (root / "cjob").mkdir()
    with patch("handoff_record.ledger_state", return_value="open"):
        WJ.record_end(iid, rec_c, None, {"result": "signal/killed/9", "state": "killed", "ended_at": T0 + 30},
                      T0 + 30, path=str(clog))

    # Claude run killed by machine restart via detached_helper.finish.
    rc, msg = DH.launch(
        "BENCH", iid, "Do work.", "sonnet", 0, 5.0,
        now=T0 + 40, runner=_fake_runner, known={iid}, clone=str(clone),
        skip_launch_checks="test", extra={"by_program": "list_dispatch"},
    )
    check(rc == 0, f"system_kill: launch failed: {msg}")
    unit_cl = msg.splitlines()[0].split()[1]
    rec_cl = DH.read_record(unit_cl)
    Path(rec_cl["err"]).write_text("terminated by reboot", encoding="utf-8")
    with patch.object(DH, "unlanded_work", return_value="none"):
        DH.finish(
            unit_cl, now=T0 + 90,
            env={"SERVICE_RESULT": "signal", "EXIT_CODE": "killed", "EXIT_STATUS": "TERM"},
            runner=_fake_runner, log_path=str(clog),
            item_reader=lambda _c, _i: {"state": "open", "notes": [], "rest": {}},
            waker=lambda *a, **kw: "quiet",
            plan_gates={"boot": lambda: (T0 + 85, T0 + 80, [])},
        )

    entries = RJ.read_entries(str(journal))
    check(len(entries) == 2, f"system_kill: expected 2 entries, got {len(entries)}")
    for e in entries:
        check(e["outcome"] == RJ.OUTCOME_KILLED_SYSTEM, f"system_kill: expected killed by the system, got {e}")

    res = _run_card("--json", journal=journal)
    check(res.returncode == 0, f"system_kill: card --json failed: {res.stderr}")
    card = json.loads(res.stdout) if res.returncode == 0 else {}
    for cell in card.get("cells", []):
        check(cell["killed_by_system"] == 1 and cell["failed"] == 0,
              f"system_kill: cell counted system kill wrong: {cell}")
    txt = _run_card(journal=journal)
    check(txt.returncode == 0 and "killed by the system" in txt.stdout.lower(),
          f"system_kill: card text missing 'killed by the system':\n{txt.stdout}")


def thin_cell_shows_no_rate():
    """A cell with 7 ended jobs shows counts only (no rate); different kinds say better provider is unknown."""
    root, state, clone, journal, clog = _fresh_scenario("thin_cell")
    for i in range(7):
        u = f"rm-gemini-job-thin{i:02d}"
        RJ.record_start(job=f"RIMMANDRAKE_THIN_{i}", kind="build", machine="Archmagi", harness="agy",
                        model="gemini-4-neon-high", effort="high", account="agy", unit=u,
                        why_chosen="Gemini first", climb_step=0, now=T0 + i, path=str(journal))
        RJ.record_end(unit=u, job=f"RIMMANDRAKE_THIN_{i}",
                      outcome="landed at first start" if i < 5 else "failed",
                      cause="ok" if i < 5 else "test red", now=T0 + i + 10, path=str(journal))
    # Another provider on a different kind of work.
    RJ.record_start(job="RIMMANDRAKE_REV_0", kind="review", machine="Archmagi", harness="codex",
                    model="gpt-6.1-sol", effort="high", account="codex", unit="rm-codex-rev-0",
                    why_chosen="review", climb_step=0, now=T0 + 50, path=str(journal))
    RJ.record_end(unit="rm-codex-rev-0", job="RIMMANDRAKE_REV_0", outcome="landed at first start",
                  cause="clean", now=T0 + 60, path=str(journal))

    res = _run_card(journal=journal)
    check(res.returncode == 0, f"thin_cell: card CLI exited {res.returncode}: {res.stderr}")
    lines = [ln for ln in res.stdout.splitlines() if "gemini-4-neon-high" in ln]
    check(len(lines) == 1, f"thin_cell: expected 1 gemini line, got: {lines}\nfull:\n{res.stdout}")
    if lines:
        check("%" not in lines[0], f"thin_cell: 7-job cell must show counts only with no '%': {lines[0]!r}")
        check("7" in lines[0] and "5" in lines[0] and "2" in lines[0],
              f"thin_cell: counts 7/5/2 missing from line: {lines[0]!r}")
    check("better provider is unknown" in res.stdout.lower(),
          f"thin_cell: different kinds must state better provider is unknown:\n{res.stdout}")


def unreadable_usage_is_unmeasured():
    """A Gemini run with no usage record reads UNMEASURED, never 0."""
    root, state, clone, journal, clog = _fresh_scenario("unreadable_usage")
    iid = "RIMMANDRAKE_GEMINI_NO_USAGE"
    job_dir = root / "gemini_job_no_usage"
    job_dir.mkdir()
    unit = "rm-gemini-job-44444444444444444444444444444444"
    RJ.record_start(job=iid, kind="gemini", machine="Archmagi", harness="agy", model="gemini-4-neon-high",
                    effort="high", account="agy", unit=unit, why_chosen="Gemini first", climb_step=0,
                    now=T0, path=str(journal))
    rec = {"unit": unit, "host": "Archmagi", "job": str(job_dir),
           "request": {"provider": "gemini", "model": "gemini-4-neon-high", "effort": "high"}}
    with patch("handoff_record.ledger_state", return_value="done"):
        WJ.record_end(
            iid, rec,
            {"state": "whole_returned", "outcome": "done", "why": "Gemini published"},
            {"result": "success/exited/0", "ended_at": T0 + 45},
            T0 + 45, path=str(clog), check=("holds", "green"),
        )
    entries = RJ.read_entries(str(journal))
    check(len(entries) == 1, f"unreadable_usage: expected 1 entry, got {len(entries)}")
    if entries:
        u = entries[0]["usage"]
        check(u == RJ.UNMEASURED and u != 0, f"unreadable_usage: expected 'UNMEASURED', got {u!r}")


def end_without_start_line_is_kept():
    """An end record with no start line still gives a journal line, marked as such."""
    root, state, clone, journal, clog = _fresh_scenario("end_without_start")
    iid = "RIMMANDRAKE_END_NO_START"
    job_dir = root / "orphan_job"
    job_dir.mkdir()
    unit = "rm-codex-job-55555555555555555555555555555555"
    rec = {"unit": unit, "host": "SteveDesktop", "job": str(job_dir),
           "request": {"provider": "codex", "model": "gpt-6.1-sol", "effort": "high"}}
    with patch("handoff_record.ledger_state", return_value="open"):
        WJ.record_end(
            iid, rec,
            {"state": "whole_returned", "outcome": "done", "why": "finished without prior start line"},
            {"result": "success/exited/0", "ended_at": T0 + 90},
            T0 + 90, path=str(clog), check=("fails", "check red"),
        )
    entries = RJ.read_entries(str(journal))
    check(len(entries) == 1, f"end_without_start: expected 1 entry, got {len(entries)}")
    if entries:
        e = entries[0]
        check(e["missing_start"] is True, f"end_without_start: missing_start must be True: {e}")
        check(e["job"] == iid and e["unit"] == unit, f"end_without_start: job/unit mismatch: {e}")
        check(e["outcome"] == RJ.OUTCOME_FAILED, f"end_without_start: outcome mismatch: {e}")
        check(e["usage"] == RJ.UNMEASURED, f"end_without_start: missing usage must be UNMEASURED: {e}")


def hand_launch_is_in_the_journal():
    """A hand launch by the Conductor has its line in the route journal."""
    root, state, clone, journal, clog = _fresh_scenario("hand_launch")
    iid = "RIMMANDRAKE_CONDUCTOR_HAND_LAUNCH"
    rc, msg = DH.launch(
        "BENCH", iid, "Conductor hand-launched repair.", "opus", 0, 15.0,
        now=T0, runner=_fake_runner, known={iid}, clone=str(clone),
        skip_launch_checks="conductor hand launch test",
    )
    check(rc == 0, f"hand_launch: launch failed ({rc}): {msg}")
    entries = RJ.read_entries(str(journal))
    check(len(entries) == 1, f"hand_launch: expected 1 entry, got {len(entries)}")
    if entries:
        e = entries[0]
        check(e["job"] == iid, f"hand_launch: job mismatch: {e}")
        check(e["harness"] == "claude" and e["provider"] == "claude", f"hand_launch: harness/provider: {e}")
        check(e["model"] == "opus" and e["effort"] == "high", f"hand_launch: model/effort: {e}")
        check(e["kind"] == "hand_launch", f"hand_launch: expected kind='hand_launch', got {e['kind']!r}")
        check("hand" in (e.get("why_chosen") or "").lower(), f"hand_launch: why_chosen should note hand launch: {e}")
        check(e["climb_step"] == 0, f"hand_launch: climb_step should be 0: {e}")


def list_dispatch_records_router_plan_reason():
    """A list_dispatch Claude launch (local, remote host, and local bundle) records the router plan's why; hand and direct keep theirs."""
    root, state, clone, journal, clog = _fresh_scenario("list_dispatch_router_reason")
    ld_dir = root / "list_dispatch"
    wb_dir = root / "work_bundles"
    ld_dir.mkdir()
    wb_dir.mkdir()
    with patch.dict(os.environ, {"RM_LIST_DISPATCH_DIR": str(ld_dir), "RM_WORK_BUNDLE_DIR": str(wb_dir)}):
        import list_dispatch as LD
        import run_host as RH

        steve_item = "RIMMANDRAKE_FIX_LOOK_SCOPING_UNTOUCHED_PASSED_ITEMS"
        arch_item = "RIMMANDRAKE_ACCEPT_ARCH_ROUTER_WHY"
        bundle_lead = "RIMMANDRAKE_ACCEPT_BUNDLE_ROUTER_WHY"
        steve_why = "Gemini preferred, but Archmagi and Work Desktop Gemini slots are busy; Claude Sonnet on SteveDesktop has room"
        arch_why = "Codex and Gemini at leave line; Claude Sonnet on Archmagi has room"
        bundle_why = "work bundle of pipeline:tools goes to Claude Opus on Archmagi because Gemini is full"
        ssh_launches = []

        def fake_ssh(argv, **kwargs):
            words = shlex.split(argv[-1])
            ssh_launches.append(words[words.index(RH.LAUNCHER) + 1:])
            return subprocess.CompletedProcess(argv, 0, "DETACHED rm-detached-bench-steve-accept-1\n", "")

        def fake_host_facts(host, requested_item, picked):
            return dict(reachable=True, claude="2", account="steven", picked_account=picked or "steven",
                        push=True, launcher=True, clone=f"~/rm/runs/clones/{requested_item}.det", free_gb=25)

        orig_dh_launch = DH.launch
        orig_dh_host = DH.launch_on_host

        def fake_subproc(argv, **kwargs):
            cmd = list(argv or ())
            if len(cmd) < 2 or os.path.basename(str(cmd[1])) != "detached_helper.py":
                return _fake_runner(cmd, **kwargs)
            buf = io.StringIO()
            with patch.object(DH, "launch",
                              side_effect=lambda seat, item, brief, model, max_s, budget, **kw: orig_dh_launch(
                                  seat, item, brief, model, max_s, budget, now=T0, runner=_fake_runner,
                                  known={item}, clone=str(clone), skip_launch_checks="accept test",
                                  env=kw.get("env"), extra=kw.get("extra"), admit=None)), \
                 patch.object(DH, "launch_on_host",
                              side_effect=lambda args, brief, env, **kw: orig_dh_host(
                                  args, brief, env, runner=fake_ssh, reader=fake_host_facts, **kw)), \
                 patch.object(DH, "pool_root", return_value=str(root)), \
                 patch.object(DH, "state_dir", return_value=str(state)), \
                 patch.object(DH, "item_held", return_value=None), \
                 patch.object(DH, "order_hold", return_value=(None, None)), \
                 patch.object(DH, "hand_park_hold", return_value=(None, {}, {})), \
                 patch.object(DH, "hand_off_pass", return_value=(None, {})), \
                 patch.object(DH, "hand_order_pass", return_value=(None, {})), \
                 patch.object(DH, "hand_game_mods", return_value=(None, {})), \
                 patch.object(DH, "hand_load_hold", return_value=(None, None, {})), \
                 patch.object(DH, "HAND_ROUTER_FX", {"router_binds": lambda: False}), \
                 patch("sys.stdout", buf):
                rc = DH.main(list(cmd[2:]))
            return subprocess.CompletedProcess(cmd, rc, buf.getvalue(), "")

        def _make_item(iid):
            return {
                "state": "open", "effect": "cmd:python3 src/RimMandrake/rimflow/selftest_x.py",
                "verdict": "fails", "out": "FAIL", "title": f"Fix {iid}",
                "mod_work": {"mod": None}, "mod": None, "off": False, "held": False,
                "blocked": False, "wait_until": None, "claimed": None, "home": "pipeline:tools",
                "events": 2, "depth": 0, "needs": "offline",
            }

        def _fx(items, plan_rows, *, hosts_facts=None, systems=None):
            facts = {
                "items": items, "runs": {}, "other_live": 0, "systems": systems, "onboard": None,
                "load": 1.0, "cores": 14, "recent": None, "hosts": hosts_facts or {},
                "pool": None, "games": None,
            }
            return {
                "facts": lambda _st: facts,
                "account": lambda: (True, ""),
                "codex_notice": lambda: {},
                "codex_advice": lambda: {"state": "NO", "why": "test"},
                "codex_launch": lambda *a, **k: (1, "no", None),
                "codex_alive": lambda _u: False,
                "codex_remote_launch": lambda *a, **k: (1, "no", None),
                "codex_remote_read": lambda *a, **k: None,
                "patch_check": lambda _p: (True, ""),
                "need": lambda _t, _n: None,
                "gemini_first": lambda: True,
                "gemini_advice": lambda: {"state": "NO", "why": "test"},
                "claude_for_mod_builds": lambda: False,
                "gemini_available": lambda: False,
                "agy_pools": lambda _n: {},
                "gemini_desktop_takes": lambda: set(),
                "whole_room": lambda _h, _p: {"load": 1.0, "cores": 14},
                "whole_records": lambda: ([], {}),
                "routed_files": lambda _i, _p, _t: None,
                "owned_paths": lambda _i, _b: [],
                "note": lambda _i, _t: 0,
                "router_binds": lambda: True,
                "router_plan": lambda _b=None: {"rows": plan_rows},
            }

        # 1) SteveDesktop launch (measured 2026-12-08 scenario)
        cfg_steve = LD.load_cfg()
        cfg_steve["codex_lane"] = dict(cfg_steve.get("codex_lane") or {}, enabled=False, gemini=False)
        cfg_steve["hosts"] = {"SteveDesktop": {"max_live": 4, "min_left_pct": 5}}
        with patch.object(LD.subprocess, "run", side_effect=fake_subproc):
            rd_s = LD.tick(
                cfg_steve, True,
                fx=_fx({steve_item: _make_item(steve_item)},
                       [{"item": steve_item, "provider": "Claude", "model": "sonnet", "effort": "high",
                         "machine": "SteveDesktop", "account": "steven", "why": steve_why}],
                       hosts_facts={"SteveDesktop": {"live": 0, "left": 80, "gate": True, "pool_more": 3}}),
                now=T0,
            )
        check(rd_s["items"][steve_item]["decision"] == "launched",
              f"list_dispatch SteveDesktop launch failed: {rd_s['items'][steve_item]}")

        # 2) Archmagi local launch
        shutil.rmtree(ld_dir, ignore_errors=True)
        ld_dir.mkdir()
        cfg_arch = LD.load_cfg()
        cfg_arch["codex_lane"] = dict(cfg_arch.get("codex_lane") or {}, enabled=False, gemini=False)
        cfg_arch["hosts"] = {}
        with patch.object(LD.subprocess, "run", side_effect=fake_subproc):
            rd_a = LD.tick(
                cfg_arch, True,
                fx=_fx({arch_item: _make_item(arch_item)},
                       [{"item": arch_item, "provider": "Claude", "model": "sonnet", "effort": "high",
                         "machine": "Archmagi", "account": "steven", "why": arch_why}]),
                now=T0 + 10,
            )
        check(rd_a["items"][arch_item]["decision"] == "launched",
              f"list_dispatch Archmagi launch failed: {rd_a['items'][arch_item]}")

        # 3) Local Claude work bundle launch
        shutil.rmtree(ld_dir, ignore_errors=True)
        ld_dir.mkdir()
        with patch.object(LD.subprocess, "run", side_effect=fake_subproc):
            rd_b = LD.tick(
                cfg_arch, True,
                fx=_fx({bundle_lead: _make_item(bundle_lead)},
                       [{"item": bundle_lead, "provider": "Claude", "model": "opus", "effort": "high",
                         "machine": "Archmagi", "account": "steven", "why": bundle_why}],
                       systems={bundle_lead: "pipeline:tools"}),
                now=T0 + 20,
            )
        check(rd_b["items"][bundle_lead]["decision"] == "launched",
              f"list_dispatch local bundle launch failed: {rd_b['items'][bundle_lead]}")

        # 4) Stays green: hand launch and direct line keep their own text.
        hand_item = "RIMMANDRAKE_ACCEPT_HAND_OWN_TEXT"
        direct_item = "RIMMANDRAKE_ACCEPT_DIRECT_OWN_TEXT"
        rc_h, msg_h = DH.launch(
            "BENCH", hand_item, "Hand launch.", "opus", 0, 5.0,
            now=T0 + 30, runner=_fake_runner, known={hand_item}, clone=str(clone),
            skip_launch_checks="accept test",
        )
        check(rc_h == 0, f"hand launch failed: {msg_h}")
        rc_d, msg_d = DH.launch(
            "BENCH", direct_item, "Direct line fix.", "sonnet", 0, 5.0,
            now=T0 + 40, runner=_fake_runner, known={direct_item}, clone=str(clone),
            skip_launch_checks="accept test", extra={"direct": "fix the one bug"},
        )
        check(rc_d == 0, f"direct line launch failed: {msg_d}")

        by_job = {e["job"]: e for e in RJ.read_entries(str(journal))}
        check(by_job.get(steve_item, {}).get("why_chosen") == steve_why,
              f"SteveDesktop list_dispatch why_chosen expected plan reason, got: {by_job.get(steve_item)}")
        check(by_job.get(arch_item, {}).get("why_chosen") == arch_why,
              f"Archmagi list_dispatch why_chosen expected plan reason, got: {by_job.get(arch_item)}")
        check(by_job.get(bundle_lead, {}).get("why_chosen") == bundle_why,
              f"bundle list_dispatch why_chosen expected plan reason, got: {by_job.get(bundle_lead)}")
        check(by_job.get(hand_item, {}).get("why_chosen") == "hand launch by Conductor",
              f"hand launch why_chosen changed unexpectedly: {by_job.get(hand_item)}")
        check(by_job.get(direct_item, {}).get("why_chosen") == "direct line launch",
              f"direct line why_chosen changed unexpectedly: {by_job.get(direct_item)}")
        check(len(ssh_launches) == 1 and "--why-chosen" in ssh_launches[0]
              and ssh_launches[0][ssh_launches[0].index("--why-chosen") + 1] == steve_why,
              f"remote ssh launch must pass --why-chosen with plan reason: {ssh_launches}")


def main():
    try:
        three_providers_three_lines()
        system_kill_is_not_a_model_failure()
        thin_cell_shows_no_rate()
        unreadable_usage_is_unmeasured()
        end_without_start_line_is_kept()
        hand_launch_is_in_the_journal()
        list_dispatch_records_router_plan_reason()
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    if FAILS:
        print(f"FAILED ({len(FAILS)}): " + "; ".join(FAILS))
        return 1
    print("OK: all 7 route_journal acceptance scenarios pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
