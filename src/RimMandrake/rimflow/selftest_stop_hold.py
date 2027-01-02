#!/usr/bin/env python3
"""Selftest for stop_hold.py (slice 33: RIMMANDRAKE_BUILD_STOP_HOLD_THREE_HARNESSES_START_CANARY).

Page: design/specs/2026-12-07-stop-hold-three-harnesses/boundary.md.
Each promise on that page has a `t_` test of the same name here. Offline: runs the real Stop hold subprocess,
start canary, repo hook installer, launchers with fake providers, and real Augur tap scripts against isolated
temporary directories.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "src" / "RimMandrake" / "Utils"))

import filing_gate as FG  # noqa: E402
import job_clone_return as JCR  # noqa: E402
import model  # noqa: E402
import refusal_contract as RC  # noqa: E402
import time_budget  # noqa: E402
import stop_hold as SH  # noqa: E402

AUGUR_BIN = Path.home() / "dev" / "MandrakeWorkflows" / "augur" / "bin"
CODEX_TAP = AUGUR_BIN / "codex_hook_tap.sh"
AGY_TAP = AUGUR_BIN / "agy_status_tap.sh"

FAILS = []


def check(what, ok, got=None):
    print("  %s  %s" % ("PASS" if ok else "FAIL", what) + ("" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def _clean_env(extra):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("RM_ROLE_UNIT", "RM_STOP_BLOCKS", "RM_DISPATCHER_STATE",
                                "RIMFLOW_LEDGER", "RM_REFUSAL_DIR", "RM_STOP_HOLD_ROUTE_DOWN",
                                "AUGUR_CODEX_STATUS_DIR", "AUGUR_AGY_STATUS_DIR",
                                "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"))}
    env.update(extra)
    return env


def _run_hook(harness, env, script=None):
    cmd = [sys.executable, str(script or (HERE / "stop_hold.py"))]
    if script is None:
        cmd += ["--harness", harness]
    p = subprocess.run(cmd, input="{}", capture_output=True, text=True, env=_clean_env(env),
                       timeout=time_budget.CALL_S)
    parsed = None
    if p.stdout.strip():
        try:
            parsed = json.loads(p.stdout)
        except ValueError:
            parsed = {"_unparsed": p.stdout}
    return p.returncode, parsed, p.stdout, p.stderr


def _refuse(state, unit, iid, title="unfinished work item"):
    return FG.at_door(
        "file", iid, title, "bug", unit=unit, owner=False, program="",
        not_now=None, did_it=None, not_worth_it=None, state_dir=state,
        facts_fn=lambda: ([], lambda m: False),
        look_sha=lambda sha: {"looked": False, "why": "test"},
    )


def _init_git_repo(path):
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=path, check=True, timeout=time_budget.CALL_S)
    subprocess.run(["git", "config", "user.name", "Stop Hold Test"], cwd=path, check=True, timeout=time_budget.CALL_S)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=path, check=True,
                   timeout=time_budget.CALL_S)
    (path / "tracked.txt").write_text("hello\n", encoding="utf-8")
    subprocess.run(["git", "add", "tracked.txt"], cwd=path, check=True, timeout=time_budget.CALL_S)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=path, check=True, timeout=time_budget.CALL_S)


def _make_job_fixture(base):
    pool = base / "scratch"
    clone = pool / "BENCH" / f"cx-stop-hold-test-{base.name}"
    clone.parent.mkdir(parents=True)
    remote = base / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True, timeout=time_budget.CALL_S)
    subprocess.run(["git", "clone", "-q", str(remote), str(clone)], check=True, timeout=time_budget.CALL_S)
    subprocess.run(["git", "config", "user.name", "Stop Hold Test"], cwd=clone, check=True, timeout=time_budget.CALL_S)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=clone, check=True,
                   timeout=time_budget.CALL_S)
    (clone / "tracked").write_text("landed\n", encoding="utf-8")
    subprocess.run(["git", "add", "tracked"], cwd=clone, check=True, timeout=time_budget.CALL_S)
    subprocess.run(["git", "commit", "-q", "-m", "landed"], cwd=clone, check=True, timeout=time_budget.CALL_S)
    subprocess.run(["git", "push", "-q", "origin", "main"], cwd=clone, check=True, timeout=time_budget.CALL_S)
    job = base / "jobs" / "example"
    job.mkdir(parents=True)
    (job / "item.txt").write_text("RIMMANDRAKE_CANARY_TEST_ITEM\n", encoding="utf-8")
    (job / "prompt.md").write_text("Do work in {clone}.\n", encoding="utf-8")
    (job / "DONE.md").touch()
    bin_dir = base / "bin"
    bin_dir.mkdir()
    systemctl = bin_dir / "systemctl"
    systemctl.write_text('#!/bin/sh\nprintf ""\n', encoding="utf-8")
    systemctl.chmod(0o755)
    return pool, clone, job, bin_dir


def t_each_harness_holds_on_unanswered_refusal_and_allows_clean_end():
    expected_hold = {"claude": "block", "codex": "block", "agy": "continue"}
    expected_allow = {"claude": None, "codex": {}, "agy": {"decision": "stop"}}

    with tempfile.TemporaryDirectory() as tmp:
        state = os.path.join(tmp, "state")
        blocks = os.path.join(tmp, "blocks")
        ledger = os.path.join(tmp, "events.jsonl")
        Path(ledger).write_text("", encoding="utf-8")

        for harness in SH.HARNESSES:
            unit = f"rm-stop-hold-test-{harness}-1"
            env = {
                "RM_ROLE_UNIT": unit,
                "RM_DISPATCHER_STATE": state,
                "RM_STOP_BLOCKS_DIR": blocks,
                "RIMFLOW_LEDGER": ledger,
            }
            # Clean unit (no refusals): allowed to end in harness's own form
            rc, parsed, raw, err = _run_hook(harness, env)
            check(f"{harness}: no refusal allows end (exit 0)", rc == 0 and parsed == expected_allow[harness],
                  (rc, parsed, raw, err))

            # Unanswered refusal: held with exit 0 + JSON on stdout
            iid = f"RIMMANDRAKE_STOP_HOLD_{harness.upper()}_OPEN"
            _refuse(state, unit, iid, title="open refusal title")
            rc, parsed, raw, err = _run_hook(harness, env)
            reason = (parsed or {}).get("reason", "") if isinstance(parsed, dict) else ""
            check(f"{harness}: open refusal held with exit 0 and JSON decision={expected_hold[harness]}",
                  rc == 0 and isinstance(parsed, dict) and parsed.get("decision") == expected_hold[harness],
                  (rc, parsed, err))
            check(f"{harness}: reason names id, title and three ways",
                  f"{iid}: open refusal title" in reason
                  and all(flag in reason for flag in ("--did-it", "--not-now", "--not-worth-it")),
                  reason)

            # Empty RM_ROLE_UNIT (window): allowed even when another unit has open refusals
            win_env = dict(env)
            win_env.pop("RM_ROLE_UNIT")
            rc, parsed, raw, err = _run_hook(harness, win_env)
            check(f"{harness}: empty RM_ROLE_UNIT allows end", rc == 0 and parsed == expected_allow[harness],
                  (rc, parsed, err))

            # Resolved refusal: allowed to end
            FG.at_door(
                "file", iid, "t", "bug", unit=unit, owner=False, program="",
                not_now=None, did_it=None, not_worth_it="cosmetic typo in a log nobody reads",
                state_dir=state, facts_fn=lambda: ([], lambda m: False),
                look_sha=lambda sha: {"looked": False, "why": "test"},
            )
            rc, parsed, raw, err = _run_hook(harness, env)
            check(f"{harness}: resolved refusal allows end", rc == 0 and parsed == expected_allow[harness],
                  (rc, parsed, err))

        # Unknown harness raises ValueError
        raised = False
        try:
            SH.adapt_answer("unknown-harness", True, "why")
        except ValueError:
            raised = True
        check("unknown harness raises ValueError", raised)


def t_hold_allows_end_after_three_blocks_with_refusals_on_end_record():
    expected_hold = {"claude": "block", "codex": "block", "agy": "continue"}
    expected_allow = {"claude": None, "codex": {}, "agy": {"decision": "stop"}}

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        state = str(base / "state")
        blocks = str(base / "blocks")
        ledger = str(base / "events.jsonl")
        Path(ledger).write_text("", encoding="utf-8")

        for harness in SH.HARNESSES:
            unit = f"rm-stop-hold-3blocks-{harness}"
            iid = f"RIMMANDRAKE_THREE_BLOCKS_{harness.upper()}"
            _refuse(state, unit, iid, title="still open after 3 blocks")
            env = {
                "RM_ROLE_UNIT": unit,
                "RM_DISPATCHER_STATE": state,
                "RM_STOP_BLOCKS_DIR": blocks,
                "RIMFLOW_LEDGER": ledger,
            }
            for step in (1, 2, 3):
                rc, parsed, _, err = _run_hook(harness, env)
                reason = (parsed or {}).get("reason", "") if isinstance(parsed, dict) else ""
                check(f"{harness}: stop {step} of 3 blocks",
                      rc == 0 and isinstance(parsed, dict) and parsed.get("decision") == expected_hold[harness]
                      and f"stop {step} of 3" in reason,
                      (rc, parsed, err))
            # 4th stop lets the run end
            rc, parsed, _, err = _run_hook(harness, env)
            check(f"{harness}: 4th stop lets run end and logs to stderr",
                  rc == 0 and parsed == expected_allow[harness] and "letting the run end" in err and iid in err,
                  (rc, parsed, err))

            # End record still carries the unanswered refusal
            if harness in ("codex", "agy"):
                job = base / f"job_{harness}"
                job.mkdir()
                with patch.dict(os.environ, {"RM_ROLE_UNIT": unit, "RM_DISPATCHER_STATE": state}):
                    JCR.finish_job(str(job), str(base), {"ok": True}, borrowed=True)
                done = json.loads((job / "done.json").read_text(encoding="utf-8"))
                lines = done.get("filing_refusals") or []
                check(f"{harness}: done.json carries unanswered refusal after 3 blocks",
                      any(iid in ln and "REFUSED FILING NOT RESOLVED" in ln for ln in lines), done)
            else:
                lines = FG.run_end_lines(unit, state)
                check("claude: run_end_lines carries unanswered refusal after 3 blocks",
                      any(iid in ln and "REFUSED FILING NOT RESOLVED" in ln for ln in lines), lines)


def _timeout_with_child_holding_pipes():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        cfg = SH.hook_config_path(base, "agy")
        cfg.parent.mkdir()
        # The child keeps the captured pipes open if cleanup only kills its shell.
        cfg.write_text(json.dumps({"stop_hold": {"Stop": [
            {"type": "command", "command": "sleep 5 & wait"}
        ]}}), encoding="utf-8")
        route = base / "routes.json"
        elapsed = None
        mark_route_down = SH.mark_route_down

        def mark(*args, **kwargs):
            nonlocal elapsed
            elapsed = time.monotonic() - start
            return mark_route_down(*args, **kwargs)

        with patch.dict(os.environ, {"RM_REFUSAL_DIR": str(base / "alarms")}), \
                patch.object(SH, "mark_route_down", side_effect=mark):
            start = time.monotonic()
            res = SH.start_canary("agy", base, host="PipeTestHost", route_down_path=route,
                                  timeout_s=0.4)  # budget: fixture
            check("canary reports the timeout promptly when a child holds the pipes",
                  res.get("cause") == "timeout" and elapsed is not None and elapsed < 3, (res, elapsed))
            row = SH.read_routes_down(route).get("PipeTestHost:agy", {})
            check("canary child timeout marks the route down",
                  row.get("status") == "down" and row.get("cause") == "timeout", row)
            alarm = RC._read(RC.alarms_path()).get("stop_hold_canary:PipeTestHost:agy", {})
            check("canary child timeout opens the alarm", alarm.get("open") is True, alarm)


def t_crashing_bad_json_or_timeout_hook_fails_canary_and_blocks_start():
    _timeout_with_child_holding_pipes()
    import control
    import detached_helper as DH
    import machine_route
    import run_host
    import run_codex_job as RCJ
    import run_gemini_job as RGJ
    import scratch_reap

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        state = base / "state"
        refusal_dir = base / "refusal_contract"
        route_book = base / "routes_down.json"
        env_patch = {
            "RM_DISPATCHER_STATE": str(state),
            "RM_REFUSAL_DIR": str(refusal_dir),
            "RM_STOP_HOLD_ROUTE_DOWN": str(route_book),
            "SCRATCH_REAP_SCAN": str(base),
        }

        real_walk = scratch_reap.Borrows._walk

        def fixture_walk(tops):
            assert all(Path(top).resolve().is_relative_to(base) for top in tops), \
                "fixture clone return must not scan live roots: %r" % tops
            return real_walk(tops)

        with patch.dict(os.environ, env_patch), patch.object(scratch_reap.Borrows, "_walk", side_effect=fixture_walk):
            # 1. Healthy installed hooks pass canary for all three harnesses without polluting real state
            for harness in SH.HARNESSES:
                ws = base / f"healthy_{harness}"
                ws.mkdir()
                _init_git_repo(ws)
                if harness == "claude":
                    (ws / ".claude").mkdir()
                    shutil.copy2(REPO / ".claude" / "settings.json", ws / ".claude" / "settings.json")
                    hooks_dir = ws / ".claude" / "hooks"
                    hooks_dir.mkdir()
                    shutil.copy2(REPO / ".claude" / "hooks" / "filing_refusal_before_stop.py",
                                 hooks_dir / "filing_refusal_before_stop.py")
                    # Symlink src so the copied hook imports repo's stop_hold.py
                    os.symlink(str(REPO / "src"), str(ws / "src"))
                else:
                    SH.install_hooks(ws, harness, script=HERE / "stop_hold.py")
                res = SH.start_canary(harness, ws, host="TestHost", state_dir=str(state),
                                      route_down_path=route_book)
                check(f"{harness}: healthy hook passes start canary", res["ok"] is True, res)
                check(f"{harness}: passing canary leaves no refusal files in real state",
                      not (state / "filing_refusals").exists(), list(state.rglob("*")) if state.exists() else [])

            # A hook that always blocks must still prove it saw the planted refusal.
            hold_decisions = {"claude": "block", "codex": "block", "agy": "continue"}
            # 2. Failure modes, including a hold that ignores the planted refusal.
            bad_cases = [
                ("crash", "import sys; sys.stderr.write('boom\\n'); sys.exit(1)", "hook_crashed"),
                ("bad_json", "print('{not json')", "bad_json"),
                ("wrong_decision", "import json; print(json.dumps({'decision': 'allow', 'reason': 'nope'}))", "not_refused"),
                ("timeout", "import time; time.sleep(5)", "timeout"),
            ]
            def _reset_canary_marks():
                for p in (route_book, Path(RC.alarms_path())):
                    if p.exists():
                        p.unlink()

            for harness in SH.HARNESSES:
                unrelated_hold = {"decision": hold_decisions[harness], "reason": "always hold"}
                ignores_refusal = ("ignores_refusal", f"print({json.dumps(unrelated_hold)!r})", "not_refused")
                for label, code, want_cause in [*bad_cases, ignores_refusal]:
                    _reset_canary_marks()
                    ws = base / f"bad_{harness}_{label}"
                    ws.mkdir()
                    bad_script = ws / "bad_hook.py"
                    bad_script.write_text(f"#!/usr/bin/env python3\n{code}\n", encoding="utf-8")
                    cmd = f"{sys.executable} {bad_script}"
                    if harness == "claude":
                        (ws / ".claude").mkdir()
                        (ws / ".claude" / "settings.json").write_text(json.dumps({
                            "hooks": {"Stop": [{"hooks": [{"type": "command", "command": cmd}]}]}
                        }), encoding="utf-8")
                    elif harness == "codex":
                        (ws / ".codex").mkdir()
                        (ws / ".codex" / "hooks.json").write_text(json.dumps({
                            "hooks": {"Stop": [{"hooks": [{"type": "command", "command": cmd}]}]}
                        }), encoding="utf-8")
                    else:
                        (ws / ".agents").mkdir()
                        (ws / ".agents" / "hooks.json").write_text(json.dumps({
                            "stop_hold": {"Stop": [{"type": "command", "command": cmd}]}
                        }), encoding="utf-8")
                    res = SH.start_canary(
                        harness, ws, host="TestHost", state_dir=str(state),
                        route_down_path=route_book, timeout_s=0.4 if label == "timeout" else 5.0,
                    )
                    check(f"{harness}: {label} fails canary ({want_cause})",
                          res["ok"] is False and res.get("cause") == want_cause, res)
                    down = SH.read_routes_down(route_book)
                    key = f"TestHost:{harness}"
                    check(f"{harness}: {label} marks route down",
                          key in down and down[key]["status"] == "down" and down[key].get("cause") == want_cause,
                          down)
                    alarms = RC._read(RC.alarms_path())
                    subj = f"stop_hold_canary:TestHost:{harness}"
                    check(f"{harness}: {label} rings one alarm ({RC.ALARM_ID})",
                          subj in alarms and alarms[subj]["open"] is True and alarms[subj]["id"] == RC.ALARM_ID,
                          alarms.get(subj))

                # Missing hook config fails canary
                _reset_canary_marks()
                empty_ws = base / f"missing_{harness}"
                empty_ws.mkdir()
                res = SH.start_canary(harness, empty_ws, host="TestHost", state_dir=str(state),
                                      route_down_path=route_book)
                check(f"{harness}: missing hook config fails canary",
                      res["ok"] is False and res.get("cause") == "missing_hook_config", res)
                down = SH.read_routes_down(route_book)
                key = f"TestHost:{harness}"
                check(f"{harness}: missing hook config marks route down",
                      key in down and down[key]["status"] == "down"
                      and down[key].get("cause") == "missing_hook_config", down)
                alarms = RC._read(RC.alarms_path())
                subj = f"stop_hold_canary:TestHost:{harness}"
                check(f"{harness}: missing hook config rings one alarm ({RC.ALARM_ID})",
                      subj in alarms and alarms[subj]["open"] is True and alarms[subj]["id"] == RC.ALARM_ID,
                      alarms.get(subj))

                # Subsequent passing canary clears route-down and alarm
                good_ws = base / f"recover_{harness}"
                good_ws.mkdir()
                if harness == "claude":
                    (good_ws / ".claude").mkdir()
                    (good_ws / ".claude" / "settings.json").write_text(json.dumps({
                        "hooks": {"Stop": [{"hooks": [{
                            "type": "command",
                            "command": f"{sys.executable} {HERE / 'stop_hold.py'} --harness claude"
                        }]}]}
                    }), encoding="utf-8")
                else:
                    SH.install_hooks(good_ws, harness, script=HERE / "stop_hold.py")
                res = SH.start_canary(harness, good_ws, host="TestHost", state_dir=str(state),
                                      route_down_path=route_book)
                check(f"{harness}: passing canary clears route-down and alarm",
                      res["ok"] is True
                      and SH.read_routes_down(route_book).get(f"TestHost:{harness}", {}).get("status") == "up"
                      and RC._read(RC.alarms_path()).get(f"stop_hold_canary:TestHost:{harness}", {}).get("open") is False,
                      (res, SH.read_routes_down(route_book), RC._read(RC.alarms_path())))

            # 3. Launcher blocking: crashing hook prevents run_codex_job, run_gemini_job, detached_helper from starting
            crash_script = base / "launcher_crash.py"
            crash_script.write_text("#!/usr/bin/env python3\nimport sys; sys.exit(1)\n", encoding="utf-8")

            # 3a. run_codex_job
            codex_base = base / "launcher_codex"
            codex_base.mkdir()
            pool, clone, job, bin_dir = _make_job_fixture(codex_base)
            (clone / ".codex").mkdir()
            (clone / ".codex" / "hooks.json").write_text(json.dumps({
                "hooks": {"Stop": [{"hooks": [{"type": "command", "command": f"{sys.executable} {crash_script}"}]}]}
            }), encoding="utf-8")
            started = []
            with patch.dict(os.environ, {"RM_SCRATCH_ROOT": str(pool), "RM_RUNS_ROOT": str(codex_base / "runs"),
                                         "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]}), \
                    patch.object(RCJ.CL, "make_clone", return_value=str(clone)), \
                    patch.object(RCJ.CL, "run_codex", side_effect=lambda *a, **k: started.append("codex")), \
                    contextlib.redirect_stdout(io.StringIO()):
                res = RCJ.run(str(job))
            check("run_codex_job: crashing hook fails canary and does NOT start Codex",
                  res["ok"] is False and not started and "canary" in str(res.get("state", "")).lower(), (res, started))

            # 3b. run_gemini_job
            gem_base = base / "launcher_gemini"
            gem_base.mkdir()
            pool, clone, job, bin_dir = _make_job_fixture(gem_base)
            (clone / ".agents").mkdir()
            (clone / ".agents" / "hooks.json").write_text(json.dumps({
                "stop_hold": {"Stop": [{"type": "command", "command": f"{sys.executable} {crash_script}"}]}
            }), encoding="utf-8")
            started = []
            with patch.dict(os.environ, {"RM_SCRATCH_ROOT": str(pool), "RM_RUNS_ROOT": str(gem_base / "runs"),
                                         "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]}), \
                    patch.object(RGJ.CL, "make_clone", return_value=str(clone)), \
                    patch.object(RGJ, "AGY", sys.executable), \
                    patch.object(RGJ, "run_rounds", side_effect=lambda *a, **k: started.append("agy")), \
                    contextlib.redirect_stdout(io.StringIO()):
                res = RGJ.run(str(job))
            check("run_gemini_job: crashing hook fails canary and does NOT start agy",
                  res["ok"] is False and not started and "canary" in str(res.get("state", "")).lower(), (res, started))

            # 3c. detached_helper.launch must refuse before handing off to control.
            cl_dir = base / "launcher_claude"
            cl_dir.mkdir()
            (cl_dir / ".claude").mkdir()
            (cl_dir / ".claude" / "settings.json").write_text(json.dumps({
                "hooks": {"Stop": [{"hooks": [{"type": "command", "command": f"{sys.executable} {crash_script}"}]}]}
            }), encoding="utf-8")
            bounded = cl_dir / "src" / "RimMandrake" / "Utils" / "claude_bounded.sh"
            bounded.parent.mkdir(parents=True)
            bounded.touch()
            item = "RIMMANDRAKE_CANARY_TEST_ITEM"
            # Keep the real runner so the launch takes the canary path. Stub unrelated
            # live services and intercept the provider handoff itself.
            with contextlib.ExitStack() as stack:
                for name in ("drain_refusal", "origin_gate", "hold_until_returned", "clone_holders",
                             "item_held", "account_warning"):
                    stack.enter_context(patch.object(DH, name, return_value=None))
                stack.enter_context(patch.object(run_host, "live_account", return_value=None))
                stack.enter_context(patch.object(machine_route, "launch_text", return_value={
                    "text": "", "printed": "", "answer": machine_route.OPEN,
                }))
                stack.enter_context(patch.object(DH.run_tmp, "prepare", return_value=str(base)))
                provider = stack.enter_context(patch.object(
                    control, "launch_unit", return_value=subprocess.CompletedProcess([], 0, "", ""),
                ))
                rc, refusal = DH.launch("BENCH", item, "Test stop canary.", "sonnet", None, 0,
                                        known={item}, clone=str(cl_dir), skip_launch_checks="Stop hold fixture")
            check("detached_helper.launch: crashing Claude hook refuses before provider start",
                  rc == 2 and "canary failed (hook_crashed)" in refusal and not provider.called,
                  (rc, refusal, provider.call_count))


def t_augur_tap_still_writes_session_record_with_hold_installed():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        state = str(base / "state")
        blocks = str(base / "blocks")
        ledger = str(base / "events.jsonl")
        Path(ledger).write_text("", encoding="utf-8")

        # 1. Codex: pre-existing Augur tap in .codex/hooks.json is preserved when install_hooks runs,
        # and running every Stop hook handler writes Augur's session file AND returns our Stop block.
        codex_ws = base / "codex_ws"
        codex_ws.mkdir()
        (codex_ws / ".codex").mkdir()
        tap_cmd = f"{CODEX_TAP} Stop" if CODEX_TAP.is_file() else (
            f"{sys.executable} -c \"import json,os,pathlib,sys; p=json.loads(sys.stdin.read()); "
            f"d=pathlib.Path(os.environ['AUGUR_CODEX_STATUS_DIR'])/'sessions'; d.mkdir(parents=True,exist_ok=True); "
            f"(d/(p['session_id']+'.json')).write_text(json.dumps({{'session_id':p['session_id'],'event':'Stop','state':'idle'}}))\""
        )
        (codex_ws / ".codex" / "hooks.json").write_text(json.dumps({
            "hooks": {
                "SessionStart": [{"hooks": [{"type": "command", "command": f"{CODEX_TAP} SessionStart"}]}],
                "Stop": [{"hooks": [{"type": "command", "command": tap_cmd}]}],
            }
        }, indent=2), encoding="utf-8")
        SH.install_hooks(codex_ws, "codex", script=HERE / "stop_hold.py")
        cfg = json.loads((codex_ws / ".codex" / "hooks.json").read_text(encoding="utf-8"))
        stop_cmds = [h["command"] for g in cfg["hooks"]["Stop"] for h in g.get("hooks", [])]
        check("codex: install_hooks preserves Augur tap on SessionStart and Stop",
              "SessionStart" in cfg["hooks"] and any(tap_cmd == c for c in stop_cmds)
              and any("stop_hold.py" in c for c in stop_cmds), cfg)

        # Execute all Stop handlers (as Codex does) with an open filing refusal
        unit_c = "rm-codex-job-augur-tap-test"
        _refuse(state, unit_c, "RIMMANDRAKE_AUGUR_CODEX_OPEN", title="codex refusal")
        augur_codex_dir = base / "augur_codex"
        sid = "01a2527d-0000-4000-8000-000000000001"
        payload = json.dumps({"session_id": sid, "hook_event_name": "Stop", "cwd": str(codex_ws), "model": "gpt-6-luna"})
        env_c = _clean_env({
            "RM_ROLE_UNIT": unit_c,
            "RM_DISPATCHER_STATE": state,
            "RM_STOP_BLOCKS_DIR": blocks,
            "RIMFLOW_LEDGER": ledger,
            "AUGUR_CODEX_STATUS_DIR": str(augur_codex_dir),
        })
        answers = []
        for cmd in stop_cmds:
            p = subprocess.run(["/bin/sh", "-c", cmd], input=payload, cwd=codex_ws, env=env_c,
                               capture_output=True, text=True, timeout=time_budget.CALL_S)
            check(f"codex Stop handler exits 0 ({cmd[:40]})", p.returncode == 0, (p.returncode, p.stderr))
            if p.stdout.strip():
                answers.append(json.loads(p.stdout))
        sess_file = augur_codex_dir / "sessions" / f"{sid}.json"
        check("codex: Augur tap wrote session record with Stop hold installed", sess_file.is_file(), sess_file)
        if sess_file.is_file():
            rec = json.loads(sess_file.read_text(encoding="utf-8"))
            check("codex: Augur session record has session_id, Stop event, idle state",
                  rec.get("session_id") == sid and rec.get("event") == "Stop" and rec.get("state") == "idle", rec)
        check("codex: Stop hold still returned JSON block beside Augur tap",
              any(a.get("decision") == "block" and "RIMMANDRAKE_AUGUR_CODEX_OPEN" in a.get("reason", "")
                  for a in answers), answers)

        # 2. agy: pre-existing hook group in .agents/hooks.json is preserved, statusLine tap is untouched and still writes
        agy_ws = base / "agy_ws"
        agy_ws.mkdir()
        (agy_ws / ".agents").mkdir()
        (agy_ws / ".agents" / "hooks.json").write_text(json.dumps({
            "existing_group": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "true"}]}]}
        }, indent=2), encoding="utf-8")
        agy_home = base / "agy_home"
        agy_home.mkdir()
        settings = agy_home / "settings.json"
        status_line = {"type": "command", "command": str(AGY_TAP), "stack_with_default": True}
        settings.write_text(json.dumps({"statusLine": status_line}), encoding="utf-8")
        with patch.dict(os.environ, {"AGY_HOME": str(agy_home)}):
            SH.install_hooks(agy_ws, "agy", script=HERE / "stop_hold.py")
        installed_status_line = json.loads(settings.read_text(encoding="utf-8")).get("statusLine")
        check("agy: install_hooks preserves the statusLine setting", installed_status_line == status_line,
              installed_status_line)
        agy_cfg = json.loads((agy_ws / ".agents" / "hooks.json").read_text(encoding="utf-8"))
        check("agy: install_hooks preserves existing groups and adds stop_hold",
              "existing_group" in agy_cfg and "stop_hold" in agy_cfg
              and any("stop_hold.py" in h.get("command", "") for h in agy_cfg["stop_hold"]["Stop"]), agy_cfg)

        # Run Augur's real agy_status_tap.sh alongside the installed Stop hold
        augur_agy_dir = base / "augur_agy"
        cid = "11112222-3333-4444-5555-666677778888"
        agy_status_payload = json.dumps({
            "conversation_id": cid,
            "cwd": str(agy_ws),
            "model": {"id": "gemini-4-neon-high"},
            "context_window": {"total_input_tokens": 1000, "context_window_size": 1000000, "remaining_percentage": 99},
        })
        env_a = _clean_env({
            "RM_ROLE_UNIT": "rm-gemini-job-augur-tap-test",
            "RM_DISPATCHER_STATE": state,
            "RM_STOP_BLOCKS_DIR": blocks,
            "RIMFLOW_LEDGER": ledger,
            "AUGUR_AGY_STATUS_DIR": str(augur_agy_dir),
            "AUGUR_AGY_STATUS_SILENT": "1",
        })
        if AGY_TAP.is_file() and installed_status_line == status_line:
            p = subprocess.run([installed_status_line["command"]], input=agy_status_payload, cwd=agy_ws,
                               env=env_a, capture_output=True, text=True, timeout=time_budget.CALL_S)
            check("agy: Augur status tap exits 0", p.returncode == 0, (p.returncode, p.stderr))
            agy_sess = augur_agy_dir / "sessions" / f"{cid}.json"
            check("agy: Augur tap wrote session record and latest.json with Stop hold installed",
                  agy_sess.is_file() and (augur_agy_dir / "latest.json").is_file(),
                  (agy_sess.is_file(), (augur_agy_dir / "latest.json").is_file()))
        elif not AGY_TAP.is_file():
            check("agy: Augur tap script present on host", False, str(AGY_TAP))

        # Stop hold in .agents/hooks.json still holds open refusal for agy
        _refuse(state, "rm-gemini-job-augur-tap-test", "RIMMANDRAKE_AUGUR_AGY_OPEN", title="agy refusal")
        agy_cmd = agy_cfg["stop_hold"]["Stop"][0]["command"]
        p = subprocess.run(["/bin/sh", "-c", agy_cmd], input="{}", cwd=agy_ws, env=env_a,
                           capture_output=True, text=True, timeout=time_budget.CALL_S)
        ans = json.loads(p.stdout) if p.stdout.strip() else {}
        check("agy: Stop hold returns decision=continue beside Augur tap",
              p.returncode == 0 and ans.get("decision") == "continue"
              and "RIMMANDRAKE_AUGUR_AGY_OPEN" in ans.get("reason", ""), (p.returncode, ans, p.stderr))


def t_repo_hooks_installed_codex_trust_flags_and_no_claude_bare():
    import detached_helper as DH

    # 1. Repo-level hook files exist and parse cleanly
    for harness, rel in (("claude", ".claude/settings.json"),
                         ("codex", ".codex/hooks.json"),
                         ("agy", ".agents/hooks.json")):
        path = REPO / rel
        check(f"{harness}: repo hook config {rel} exists", path.is_file(), str(path))
        cmds = SH.stop_hold_commands(REPO, harness)
        check(f"{harness}: repo hook config registers Stop hold command", len(cmds) == 1, cmds)

    # 2. Installing into a clean scratch clone and cleaning up leaves zero untracked dirt
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "clone"
        ws.mkdir()
        _init_git_repo(ws)
        for harness in ("codex", "agy"):
            token = SH.ensure_repo_hooks(ws, harness, script=HERE / "stop_hold.py")
            check(f"{harness}: ensure_repo_hooks installs config in scratch clone",
                  len(SH.stop_hold_commands(ws, harness)) == 1 and token["created"] is True, token)
            SH.cleanup_repo_hooks(token)
            status = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=all"],
                                             cwd=ws, text=True, timeout=time_budget.CALL_S)
            check(f"{harness}: cleanup_repo_hooks leaves zero untracked dirt", status == "", status)

    # 3. codex_trust_args reads supported flags without inventing unsupported ones
    args_174 = SH.codex_trust_args(help_text="Options:\n  --trust\n  --dangerously-bypass-hook-trust\n")
    check("codex 0.174 help -> --trust and --dangerously-bypass-hook-trust",
          "--trust" in args_174 and "--dangerously-bypass-hook-trust" in args_174, args_174)
    args_167 = SH.codex_trust_args(help_text="Options:\n  --dangerously-bypass-hook-trust\n")
    check("codex 0.167 help -> --dangerously-bypass-hook-trust only (no unsupported --trust)",
          args_167 == ["--dangerously-bypass-hook-trust"], args_167)
    args_none = SH.codex_trust_args(help_text="Options:\n  --json\n")
    check("codex help with neither flag -> []", args_none == [], args_none)

    # 4. check_no_claude_bare refuses --bare; detached_helper.launch_argv never emits --bare
    raised = False
    try:
        SH.check_no_claude_bare(["claude", "-p", "--bare", "hi"])
    except ValueError:
        raised = True
    check("check_no_claude_bare refuses --bare", raised)
    SH.check_no_claude_bare(["claude", "-p", "--dangerously-skip-permissions", "hi"])
    check("check_no_claude_bare accepts normal claude argv", True)

    with tempfile.TemporaryDirectory() as tmp:
        rec = {
            "unit": "rm-detached-bench-bare-check", "seat": "BENCH", "item": "RIMMANDRAKE_TEST",
            "model": "sonnet", "clone": tmp, "out": tmp + "/out.json", "err": tmp + "/err.log",
            "state": tmp, "budget_usd": 0, "max_s": None, "env": {},
        }
        argv = DH.launch_argv(rec, "hello", "/usr/bin/claude")
        check("detached_helper.launch_argv never passes --bare", "--bare" not in argv, argv)


def t_unreadable_refusals_or_unwritable_counter_never_loops():
    expected_allow = {"claude": None, "codex": {}, "agy": {"decision": "stop"}}
    expected_hold = {"claude": "block", "codex": "block", "agy": "continue"}

    with tempfile.TemporaryDirectory() as tmp:
        state = os.path.join(tmp, "state")
        blocks = os.path.join(tmp, "blocks")
        ledger = os.path.join(tmp, "events.jsonl")
        Path(ledger).write_text("", encoding="utf-8")

        # 1. Unreadable refusal record: could not look on stderr, allows end
        for harness in SH.HARNESSES:
            unit = f"rm-unreadable-{harness}"
            p = FG.refusals_path(unit, state)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            Path(p).write_text("{not valid json\n", encoding="utf-8")
            rc, parsed, _, err = _run_hook(harness, {
                "RM_ROLE_UNIT": unit, "RM_DISPATCHER_STATE": state,
                "RM_STOP_BLOCKS_DIR": blocks, "RIMFLOW_LEDGER": ledger,
            })
            check(f"{harness}: unreadable refusal record allows end and prints could not look",
                  rc == 0 and parsed == expected_allow[harness] and "could not look" in err, (rc, parsed, err))

        # 2. Unwritable counter path: did not run on stderr, allows end
        not_a_dir = os.path.join(tmp, "a_file")
        Path(not_a_dir).write_text("x", encoding="utf-8")
        for harness in SH.HARNESSES:
            unit = f"rm-nocounter-{harness}"
            _refuse(state, unit, f"RIMMANDRAKE_NOCOUNTER_{harness.upper()}")
            rc, parsed, _, err = _run_hook(harness, {
                "RM_ROLE_UNIT": unit, "RM_DISPATCHER_STATE": state,
                "RM_STOP_BLOCKS_DIR": not_a_dir, "RIMFLOW_LEDGER": ledger,
            })
            check(f"{harness}: unwritable counter allows end and prints did not run",
                  rc == 0 and parsed == expected_allow[harness] and "did not run" in err, (rc, parsed, err))

        # 3. Unordered ticket set under one parent held on all three harnesses
        unit_set = "rm-unordered-set-unit"
        evs = [
            {"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_PARENT_SET", "title": "parent", "kind": "task",
             "for": "BENCH", "ts": "2026-12-07T10:00:00Z"},
            {"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_CHILD_ONE", "title": "c1", "kind": "task",
             "for": "BENCH", "caused_by": "RIMMANDRAKE_PARENT_SET", "role_unit": unit_set, "ts": "2026-12-07T10:01:00Z"},
            {"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_CHILD_TWO", "title": "c2", "kind": "task",
             "for": "BENCH", "caused_by": "RIMMANDRAKE_PARENT_SET", "role_unit": unit_set, "ts": "2026-12-07T10:02:00Z"},
        ]
        Path(ledger).write_text("\n".join(json.dumps(e) for e in evs) + "\n", encoding="utf-8")
        for harness in SH.HARNESSES:
            bdir = os.path.join(tmp, f"blocks_set_{harness}")
            rc, parsed, _, err = _run_hook(harness, {
                "RM_ROLE_UNIT": unit_set, "RM_DISPATCHER_STATE": state,
                "RM_STOP_BLOCKS_DIR": bdir, "RIMFLOW_LEDGER": ledger,
            })
            reason = (parsed or {}).get("reason", "") if isinstance(parsed, dict) else ""
            check(f"{harness}: unordered set under one parent is held",
                  rc == 0 and isinstance(parsed, dict) and parsed.get("decision") == expected_hold[harness]
                  and "RIMMANDRAKE_PARENT_SET" in reason and "A SET WITH NO ORDER" in reason,
                  (rc, parsed, err))


def t_a_unit_absent_from_the_ledger_skips_the_ledger_parse():
    """Waste read 58 (2026-12-16): every Stop parsed the whole ledger (69.9 MB, 0.45 s CPU, 243 MB RSS measured on
    the Desktop) to find the run's own filings, although a run whose unit appears in no ledger file can have none. The
    answer is the same; the parse runs 0 times for an absent unit and still once for a present one."""
    with tempfile.TemporaryDirectory() as tmp:
        state = os.path.join(tmp, "state")
        ledger = os.path.join(tmp, "events.jsonl")
        other = {"seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_OTHER_CHILD", "title": "o", "kind": "task",
                 "for": "BENCH", "caused_by": "RIMMANDRAKE_P", "role_unit": "rm-some-other-unit",
                 "ts": "2026-12-07T10:00:00Z"}
        Path(ledger).write_text(json.dumps(other) + "\n", encoding="utf-8")
        real_read = model.read
        for harness in SH.HARNESSES:
            for unit, want_reads in (("rm-absent-unit-%s" % harness, 0), ("rm-some-other-unit", 1)):
                env = {"RM_ROLE_UNIT": unit, "RM_DISPATCHER_STATE": state, "RIMFLOW_LEDGER": ledger,
                       "RM_STOP_BLOCKS_DIR": os.path.join(tmp, "blocks_" + harness)}
                calls = []
                with patch.object(model, "read", side_effect=lambda *a, **k: calls.append(1) or real_read(*a, **k)):
                    rc, out = SH.evaluate_stop("{}", harness=harness, env=env, stderr=io.StringIO())
                check(f"{harness}: {unit} allows end with the same answer", (rc, out) ==
                      (0, SH.adapt_answer(harness, False)), (rc, out))
                check(f"{harness}: {unit} parses the ledger {want_reads} time(s)", len(calls) == want_reads, calls)
        # A unit with JSON escapes or an unreadable ledger path falls through to model.read() (1 parse).
        escaped_env = {"RM_ROLE_UNIT": 'rm-escaped-"unit"', "RM_DISPATCHER_STATE": state, "RIMFLOW_LEDGER": ledger,
                       "RM_STOP_BLOCKS_DIR": os.path.join(tmp, "blocks_escaped")}
        esc_calls = []
        with patch.object(model, "read", side_effect=lambda *a, **k: esc_calls.append(1) or real_read(*a, **k)):
            rc_e, out_e = SH.evaluate_stop("{}", harness="claude", env=escaped_env, stderr=io.StringIO())
        check("escaped unit falls through to ledger parse (1 time)",
              len(esc_calls) == 1 and (rc_e, out_e) == (0, SH.adapt_answer("claude", False)), (esc_calls, rc_e, out_e))
        bad_ledger = os.path.join(tmp, "unreadable_ledger_dir")
        os.makedirs(bad_ledger, exist_ok=True)
        bad_env = {"RM_ROLE_UNIT": "rm-absent-on-unreadable", "RM_DISPATCHER_STATE": state,
                   "RIMFLOW_LEDGER": bad_ledger, "RM_STOP_BLOCKS_DIR": os.path.join(tmp, "blocks_unreadable")}
        bad_calls, bad_err = [], io.StringIO()
        with patch.object(model, "read", side_effect=lambda *a, **k: bad_calls.append(1) or real_read(*a, **k)):
            rc_b, out_b = SH.evaluate_stop("{}", harness="claude", env=bad_env, stderr=bad_err)
        check("unreadable ledger falls through to ledger parse and reports could not look",
              len(bad_calls) == 1 and (rc_b, out_b) == (0, SH.adapt_answer("claude", False))
              and "could not look" in bad_err.getvalue(), (bad_calls, rc_b, out_b, bad_err.getvalue()))


def t_agy_hook_runs_from_its_hooks_folder():
    """agy runs a Stop hook with its cwd in the folder of .agents/hooks.json (a probe on Archmagi, 2026-12-14, printed
    `<ws>/.agents`), so the repo's relative command failed 4,249 times in Archmagi's agy logs and never held a job.
    The canary runs agy's hook from that folder, and the committed command holds from there."""
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "clone"
        ws.mkdir()
        _init_git_repo(ws)
        (ws / ".agents").mkdir()
        seen = Path(tmp) / "cwd.txt"
        (ws / ".agents" / "hooks.json").write_text(json.dumps({"stop_hold": {"Stop": [{"type": "command", "command":
            "pwd > %s; python3 %s --harness agy" % (seen, HERE / "stop_hold.py")}]}}), encoding="utf-8")
        state = Path(tmp) / "state"
        SH.start_canary("agy", ws, host="TestHost", state_dir=str(state), route_down_path=str(Path(tmp) / "down.json"))
        got = seen.read_text(encoding="utf-8").strip() if seen.is_file() else None
        check("agy: the canary runs the hook from the hooks.json folder, as agy does",
              got == str((ws / ".agents").resolve()), got)
        os.symlink(REPO / "src", ws / "src")
        (ws / ".agents" / "hooks.json").write_text((REPO / ".agents" / "hooks.json").read_text(encoding="utf-8"),
                                                   encoding="utf-8")
        res = SH.start_canary("agy", ws, host="TestHost", state_dir=str(state),
                              route_down_path=str(Path(tmp) / "down.json"))
        check("agy: the committed .agents/hooks.json command holds from the hooks.json folder", res.get("ok") is True, res)
        cmd = SH.hook_command_for(ws, "agy")
        (ws / ".agents" / "hooks.json").write_text(json.dumps({"stop_hold": {"Stop": [{"type": "command",
                                                                                     "command": cmd}]}}), encoding="utf-8")
        res = SH.start_canary("agy", ws, host="TestHost", state_dir=str(state),
                              route_down_path=str(Path(tmp) / "down.json"))
        check("agy: the installed command holds from the hooks.json folder", res.get("ok") is True, (cmd, res))


def t_a_test_that_patches_under_test_rings_no_live_alarm():
    """A test patched under_test to False and ran the real canary. When
    that canary failed, it wrote the live alarm row stop_hold_canary:Archmagi:agy, and the open row (2026-12-07 to
    2026-12-24) would have hidden the first real failure."""
    import test_process
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        live = base / "live"
        down_book = base / "down.json"
        fail_ws = base / "fail_ws"
        fail_ws.mkdir()
        pass_ws = base / "pass_ws"
        pass_ws.mkdir()
        SH.install_hooks(pass_ws, "agy", script=HERE / "stop_hold.py")
        rang, cleared = [], []
        env = {k: v for k, v in os.environ.items() if k not in ("RM_REFUSAL_DIR", "RM_OPS_WATCH_DIR")}
        env["RM_STOP_HOLD_ROUTE_DOWN"] = str(down_book)
        with patch.dict(os.environ, env, clear=True), patch.object(RC, "REAL_DIR", str(live)), \
                patch.object(test_process, "under_test", return_value=False), \
                patch.object(RC, "alarm", side_effect=lambda subject, *a, **k: rang.append(subject)), \
                patch.object(RC, "clear", side_effect=lambda subject, *a, **k: cleared.append(subject)):
            fail_res = SH.start_canary("agy", fail_ws, host="PatchHost")
            rows_down = SH.read_routes_down(down_book)
            check("patched under_test: failing canary does not ring the live alarm store",
                  fail_res["ok"] is False and rang == [] and not live.exists(), (fail_res, rang, live.exists()))
            check("patched under_test: failing canary still writes the test's own route book",
                  rows_down.get("PatchHost:agy", {}).get("status") == "down", rows_down)
            pass_res = SH.start_canary("agy", pass_ws, host="PatchHost")
            rows_up = SH.read_routes_down(down_book)
            check("patched under_test: passing canary does not clear the live alarm store",
                  pass_res["ok"] is True and cleared == [] and not live.exists(), (pass_res, cleared, live.exists()))
            check("patched under_test: passing canary still clears the test's own route book",
                  rows_up.get("PatchHost:agy", {}).get("status") == "up", rows_up)


def t_a_run_is_held_while_a_scratch_clone_it_made_holds_work():
    import scratch_clone
    left = [("/home/x/rm/scratch/made-by-the-run", ["3 dirty file(s)"])]
    with tempfile.TemporaryDirectory() as tmp:
        ledger = os.path.join(tmp, "events.jsonl")
        Path(ledger).write_text("", encoding="utf-8")
        env = {"RM_ROLE_UNIT": "rm-stop-hold-test-clone-1", "RM_DISPATCHER_STATE": os.path.join(tmp, "state"),
               "RM_STOP_BLOCKS_DIR": os.path.join(tmp, "blocks"), "RIMFLOW_LEDGER": ledger}
        with patch.object(scratch_clone, "left_by_run", return_value=left):
            answers = [SH.evaluate_stop("{}", env=env, stderr=io.StringIO())[1] for _ in range(SH.MAX_BLOCKS + 1)]
        for step, answer in enumerate(answers[:-1], start=1):
            parsed = json.loads(answer) if answer else {}
            reason = parsed.get("reason", "")
            check(f"clone work holds Stop {step} of {SH.MAX_BLOCKS} and names the folder and its work",
                  parsed.get("decision") == "block" and f"stop {step} of {SH.MAX_BLOCKS}" in reason
                  and left[0][0] in reason and "3 dirty file(s)" in reason, parsed)
        check("the hold ends after MAX_BLOCKS", answers[-1] == "", answers[-1])
        err = io.StringIO()
        with patch.object(scratch_clone, "left_by_run", side_effect=RuntimeError("no mirror")):
            out = SH.evaluate_stop("{}", env=env, stderr=err)[1]
        check("a scan that cannot look lets the run end and says so", out == "" and "could not look" in err.getvalue(),
              (out, err.getvalue()))


def t_a_run_without_unbounded_bg_wait_is_held_while_its_subagent_runs():
    with tempfile.TemporaryDirectory() as tmp:
        ledger = os.path.join(tmp, "events.jsonl")
        Path(ledger).write_text("", encoding="utf-8")
        tp = Path(tmp) / "sess-1.jsonl"
        tp.write_text('{"type":"assistant","message":{"stop_reason":"end_turn","content":[{"type":"text","text":"waiting"}]}}\n',
                      encoding="utf-8")
        sub = Path(tmp) / "sess-1" / "subagents"
        sub.mkdir(parents=True)
        # Active subagent: last record is a tool_result (user), not assistant end_turn
        active = sub / "agent-abc123.jsonl"
        active.write_text('{"type":"user","message":{"role":"user","content":[{"type":"tool_result","content":"running"}]}}\n',
                          encoding="utf-8")
        (sub / "agent-abc123.meta.json").write_text('{"description":"Repair Graffiti range rehearsal failures"}',
                                                     encoding="utf-8")
        stdin_payload = json.dumps({"session_id": "sess-1", "transcript_path": " " + str(tp) + " "})
        state = os.path.join(tmp, "state")
        blocks = os.path.join(tmp, "blocks")
        base_env = {"RM_ROLE_UNIT": "rm-detached-bench-graffiti-1", "RM_DISPATCHER_STATE": state,
                    "RM_STOP_BLOCKS_DIR": blocks, "RIMFLOW_LEDGER": ledger}
        # Without CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0, Stop holds 1..MAX_BLOCKS and allows on MAX_BLOCKS+1.
        answers = [SH.evaluate_stop(stdin_payload, harness="claude", env=base_env, stderr=io.StringIO())[1]
                   for _ in range(SH.MAX_BLOCKS + 1)]
        for step, ans in enumerate(answers[:-1], start=1):
            parsed = json.loads(ans) if ans else {}
            reason = parsed.get("reason", "")
            check(f"alive subagent holds Stop {step} of {SH.MAX_BLOCKS} and names subagent",
                  parsed.get("decision") == "block" and f"stop {step} of {SH.MAX_BLOCKS}" in reason
                  and "agent-abc123" in reason and "Repair Graffiti range rehearsal failures" in reason, parsed)
        check("alive subagent hold caps at MAX_BLOCKS", answers[-1] == "", answers[-1])
        # Subagent-only blocks must NOT consume the filing-refusal MAX_BLOCKS counter.
        _refuse(state, "rm-detached-bench-graffiti-1", "RIMMANDRAKE_AFTER_SUBAGENT_ITEM")
        active.write_text('{"type":"assistant","message":{"role":"assistant","stop_reason":"end_turn","content":[{"type":"text","text":"done"}]}}\n',
                          encoding="utf-8")
        rc_ref, out_ref = SH.evaluate_stop(stdin_payload, harness="claude", env=base_env, stderr=io.StringIO())
        parsed_ref = json.loads(out_ref) if out_ref else {}
        check("subagent blocks leave filing-refusal counter at stop 1 of MAX_BLOCKS",
              rc_ref == 0 and parsed_ref.get("decision") == "block"
              and f"stop 1 of {SH.MAX_BLOCKS}" in parsed_ref.get("reason", ""), parsed_ref)
        # Restore active subagent on a fresh unit for remaining checks.
        active.write_text('{"type":"user","message":{"role":"user","content":[{"type":"tool_result","content":"running"}]}}\n',
                          encoding="utf-8")
        clean_env = {"RM_ROLE_UNIT": "rm-detached-bench-graffiti-2", "RM_DISPATCHER_STATE": os.path.join(tmp, "state2"),
                     "RM_STOP_BLOCKS_DIR": os.path.join(tmp, "blocks2"), "RIMFLOW_LEDGER": ledger}
        # Non-zero ceiling (e.g. 600000 ms) still holds via real Claude adapter subprocess.
        hook_script = REPO / ".claude" / "hooks" / "filing_refusal_before_stop.py"
        p_sub = subprocess.run([sys.executable, str(hook_script)], input=stdin_payload, capture_output=True, text=True,
                               env=_clean_env(dict(clean_env, CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS="600000")),
                               timeout=time_budget.CALL_S)
        parsed_sub = json.loads(p_sub.stdout) if p_sub.stdout.strip() else {}
        check("claude Stop adapter subprocess holds on non-zero ceiling with live subagent",
              p_sub.returncode == 0 and parsed_sub.get("decision") == "block"
              and "agent-abc123" in parsed_sub.get("reason", ""), (p_sub.returncode, p_sub.stdout, p_sub.stderr))
        # With CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0, Claude -p waits and wakes the model itself: Stop allows end.
        rc3, out3 = SH.evaluate_stop(stdin_payload, harness="claude",
                                     env=dict(clean_env, CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS="0"),
                                     stderr=io.StringIO())
        check("CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 lets Claude -p wait without burning Stop blocks",
              rc3 == 0 and out3 == "", (rc3, out3))
        # Non-Claude harnesses ignore a live Claude transcript_path.
        for other, want in (("codex", "{}"), ("agy", json.dumps({"decision": "stop"}))):
            rc_o, out_o = SH.evaluate_stop(stdin_payload, harness=other, env=clean_env, stderr=io.StringIO())
            check(f"{other} ignores Claude live subagent transcript_path", rc_o == 0 and out_o == want, (rc_o, out_o))
        # Stale subagent (mtime > SUBAGENT_STALE_S = 3600) and API-error tail allow Stop; 1800 s active subagent still holds.
        check("SUBAGENT_STALE_S is 3600 s", SH.SUBAGENT_STALE_S == 3600, SH.SUBAGENT_STALE_S)
        mid = time.time() - 1800
        os.utime(active, (mid, mid))
        rc_mid, out_mid = SH.evaluate_stop(stdin_payload, harness="claude", env=clean_env, stderr=io.StringIO())
        parsed_mid = json.loads(out_mid) if out_mid else {}
        check("subagent aged 1800 s (< SUBAGENT_STALE_S) still holds Stop",
              rc_mid == 0 and parsed_mid.get("decision") == "block", (rc_mid, parsed_mid))
        old = time.time() - SH.SUBAGENT_STALE_S - 60
        os.utime(active, (old, old))
        rc_stale, out_stale = SH.evaluate_stop(stdin_payload, harness="claude", env=clean_env, stderr=io.StringIO())
        check("stale subagent past SUBAGENT_STALE_S allows Stop", rc_stale == 0 and out_stale == "", (rc_stale, out_stale))
        active.write_text('{"type":"assistant","isApiErrorMessage":true,"message":{"role":"assistant","content":[]}}\n',
                          encoding="utf-8")
        rc_api, out_api = SH.evaluate_stop(stdin_payload, harness="claude", env=clean_env, stderr=io.StringIO())
        check("subagent ended on API error allows Stop", rc_api == 0 and out_api == "", (rc_api, out_api))
        # Finished subagent (assistant end_turn) allows Stop cleanly.
        active.write_text('{"type":"assistant","message":{"role":"assistant","stop_reason":"end_turn","content":[{"type":"text","text":"done"}]}}\n',
                          encoding="utf-8")
        rc4, out4 = SH.evaluate_stop(stdin_payload, harness="claude", env=clean_env, stderr=io.StringIO())
        check("finished subagent allows Stop cleanly", rc4 == 0 and out4 == "", (rc4, out4))
        # Real None return (corrupt subagent jsonl AND missing transcript_path) and malformed stdin report could not look.
        active.write_text("{corrupt json\n", encoding="utf-8")
        err_corrupt = io.StringIO()
        rc5, out5 = SH.evaluate_stop(stdin_payload, harness="claude", env=clean_env, stderr=err_corrupt)
        check("corrupt subagent jsonl returns None, lets run end and reports could not look",
              rc5 == 0 and out5 == "" and "could not look" in err_corrupt.getvalue(), (rc5, out5, err_corrupt.getvalue()))
        err_missing = io.StringIO()
        rc6, out6 = SH.evaluate_stop(json.dumps({"transcript_path": os.path.join(tmp, "missing.jsonl")}),
                                     harness="claude", env=clean_env, stderr=err_missing)
        check("missing transcript_path lets run end and reports could not look",
              rc6 == 0 and out6 == "" and "could not look" in err_missing.getvalue(), (rc6, out6, err_missing.getvalue()))
        err_bad = io.StringIO()
        rc7, out7 = SH.evaluate_stop("{bad stdin json", harness="claude", env=clean_env, stderr=err_bad)
        check("malformed Stop hook stdin lets run end and reports could not look",
              rc7 == 0 and out7 == "" and "could not look" in err_bad.getvalue(), (rc7, out7, err_bad.getvalue()))
        # claude_bounded.sh defaults CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 and preserves an explicit caller value.
        cb_bin = Path(tmp) / "cb_bin"
        cb_bin.mkdir()
        (cb_bin / "claude").write_text(
            '#!/bin/sh\nprintf "%s\\n" "${CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS-UNSET}"\n',
            encoding="utf-8",
        )
        (cb_bin / "systemd-run").write_text(
            '#!/bin/bash\nwhile [ $# -gt 0 ] && [ "$1" != -- ]; do shift; done\nshift; exec "$@"\n',
            encoding="utf-8",
        )
        (cb_bin / "systemctl").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        for tool in cb_bin.iterdir():
            tool.chmod(0o755)
        cb_home = Path(tmp) / "cb_home"
        cb_home.mkdir()
        cb_base = _clean_env({
            "PATH": str(cb_bin) + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(cb_home),
            "SEAT_TMP_ROOT": str(Path(tmp) / "cb_seat_tmp"),
            "XDG_CONFIG_HOME": str(Path(tmp) / "cb_xdg"),
            "AGENT_SEAT": "selftest",
            "CLAUDE_CODE_TOOL_MEMORY_LIMIT": "none",
            "RM_ACCOUNT_ROUTE": "off",
        })
        cb_cmd = ["bash", str(REPO / "src" / "RimMandrake" / "Utils" / "claude_bounded.sh"),
                  "-p", "--effort", "high", "--dangerously-skip-permissions", "x"]
        p_def = subprocess.run(cb_cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                               env=cb_base, timeout=time_budget.CALL_S)
        check("claude_bounded.sh exports default CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0",
              p_def.returncode == 0 and p_def.stdout.strip() == "0", (p_def.returncode, p_def.stdout, p_def.stderr))
        p_keep = subprocess.run(cb_cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                env=dict(cb_base, CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS="600000"),
                                timeout=time_budget.CALL_S)
        check("claude_bounded.sh preserves explicit CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS",
              p_keep.returncode == 0 and p_keep.stdout.strip() == "600000",
              (p_keep.returncode, p_keep.stdout, p_keep.stderr))


def main():
    tests = (
        t_a_run_without_unbounded_bg_wait_is_held_while_its_subagent_runs,
        t_a_run_is_held_while_a_scratch_clone_it_made_holds_work,
        t_a_test_that_patches_under_test_rings_no_live_alarm,
        t_each_harness_holds_on_unanswered_refusal_and_allows_clean_end,
        t_hold_allows_end_after_three_blocks_with_refusals_on_end_record,
        t_crashing_bad_json_or_timeout_hook_fails_canary_and_blocks_start,
        t_augur_tap_still_writes_session_record_with_hold_installed,
        t_repo_hooks_installed_codex_trust_flags_and_no_claude_bare,
        t_unreadable_refusals_or_unwritable_counter_never_loops,
        t_agy_hook_runs_from_its_hooks_folder,
        t_a_unit_absent_from_the_ledger_skips_the_ledger_parse,
    )
    want = set(sys.argv[1:])
    for fn in tests:
        if want and fn.__name__ not in want:
            continue
        print(fn.__name__)
        fn()
    if FAILS:
        print(f"FAILED ({len(FAILS)}): {', '.join(FAILS)}")
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
