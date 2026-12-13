#!/usr/bin/env python3
"""selftest_outside_reviewer_keeper.py — promises of design/specs/2026-12-05-outside-reviewer-keeper/boundary.md.

Runs entirely on fake runners and temp directories; never calls real systemctl, agy, or live state paths.

    python3 src/RimMandrake/rimflow/selftest_outside_reviewer_keeper.py
"""
import json
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
REPO = HERE.parents[2]
for _p in (str(HERE), str(UTILS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import outside_reviewer_keeper as K  # noqa: E402

FAILS = []
T0 = 1796523000.0


def check(cond, msg, detail=""):
    print(("ok    " if cond else "FAIL  ") + msg + ("" if cond else f"  [{detail}]"))
    if not cond:
        FAILS.append(msg)


def _cp(rc=0, stdout="", stderr=""):
    return types.SimpleNamespace(returncode=rc, stdout=stdout, stderr=stderr)


def _fx(agy_rc=0, agy_out="gemini-4-neon-high   Gemini 4 Neon (High)\n", agy_err="", agy_exc=None,
        units_rc=0, units_out="", units_err="", units_exc=None,
        off_reason=None, off_exc=None,
        launch_rc=0, launch_refused=False, launch_why=None, launch_out="", launch_err=None, launch_exc=None,
        alarm_err=None):
    calls = {"order": [], "launch": [], "alarms": [], "reset_failed": []}

    def runner(argv, **kw):
        if len(argv) >= 2 and argv[1] == "models":
            calls["order"].append("agy_models")
            if agy_exc is not None:
                raise agy_exc
            return _cp(agy_rc, agy_out, agy_err)
        if argv[:2] == ["systemctl", "--user"] and "list-units" in argv:
            calls["order"].append("systemctl_list")
            if units_exc is not None:
                raise units_exc
            return _cp(units_rc, units_out, units_err)
        if argv[:2] == ["systemctl", "--user"] and "reset-failed" in argv:
            calls["order"].append("systemctl_reset_failed")
            calls["reset_failed"].append(list(argv))
            return _cp(0, "", "")
        raise AssertionError(f"unexpected runner argv: {argv!r}")

    def off():
        calls["order"].append("off")
        if off_exc is not None:
            raise off_exc
        return off_reason

    def launch(args, spec):
        calls["order"].append("launch")
        calls["launch"].append((list(args), dict(spec)))
        if launch_exc is not None:
            raise launch_exc
        return types.SimpleNamespace(
            returncode=75 if launch_refused else launch_rc,
            refused=launch_refused,
            why=launch_why,
            stdout=launch_out,
            stderr=launch_err if launch_err is not None else ("" if launch_rc == 0 else (launch_why or "systemd-run failed")),
        )

    def alarm_fn(why, now):
        calls["order"].append("alarm")
        calls["alarms"].append((why, now))
        if alarm_err is not None:
            raise alarm_err
        return True

    # over_line: the machine's load line as the keeper reads it; a case never reads the real machine's load
    return {"runner": runner, "off": off, "launch": launch, "alarm": alarm_fn,
            "waiting_policy": {"enabled": False}, "over_line": lambda: (False, "under the line")}, calls


def t_plans_start_when_idle_and_signed_in():
    fx, calls = _fx(agy_rc=0, units_out="")
    p = K.plan(fx=fx, now=T0)
    check(p["action"] == "start", "plans a start when no reviewer unit is live and agy is signed in", p)
    check(p["unit"] == f"rm-gemini-outside-reviewer-{int(T0)}", "names a unique transient reviewer unit", p)
    check(p["alarm"] is False and p["signed_in"] is True, "no alarm when idle and signed in", p)
    check(calls["order"][:3] == ["off", "agy_models", "systemctl_list"], "reads switches, agy models, then units", calls["order"])

    # Also verifies an inactive/dead old unit does not block planning a fresh start
    dead_line = "rm-gemini-outside-reviewer-1796520000.service loaded inactive dead Outside reviewer\n"
    fx2, _ = _fx(agy_rc=0, units_out=dead_line)
    p2 = K.plan(fx=fx2, now=T0 + 60)
    check(p2["action"] == "start" and not p2["live_units"], "inactive/dead unit does not count as live", p2)


def t_plans_none_when_reviewer_live():
    for state in ("active", "activating", "reloading"):
        line = f"rm-gemini-outside-reviewer-1796520000.service loaded {state} running Archmagi outside reviewer\n"
        fx, calls = _fx(agy_rc=0, units_out=line)
        p = K.plan(fx=fx, now=T0)
        check(p["action"] == "none" and p["status"] == "live" and p["alarm"] is False,
              f"plans none when a reviewer unit is {state}", p)
        check(p["live_units"] == ["rm-gemini-outside-reviewer-1796520000.service"],
              f"reports live unit for {state}", p)

    # Also matches the legacy exact unit name rm-gemini-outside-reviewer.service
    with tempfile.TemporaryDirectory() as tmp:
        line = "rm-gemini-outside-reviewer.service loaded active running Hand-started reviewer\n"
        fx, calls = _fx(agy_rc=0, units_out=line)
        rc, rec = K.tick(apply=True, state_dir=tmp, fx=fx, now=T0)
        check(rc == 0 and rec["action"] == "none" and not calls["launch"] and not calls["alarms"],
              "tick(apply=True) with a live reviewer launches nothing and raises no alarm", (rc, rec, calls))
        healthy = Path(tmp) / "healthy.json"
        check(healthy.is_file() and json.loads(healthy.read_text(encoding="utf-8"))["status"] == "live",
              "live reviewer beat writes healthy.json", healthy.exists())


    with tempfile.TemporaryDirectory() as tmp:
        failed = "rm-gemini-outside-reviewer-1796520000.service loaded failed failed Outside reviewer\n"
        fx, _ = _fx(units_out=failed)
        K.tick(apply=True, state_dir=tmp, fx=fx, now=T0)
        live = "rm-gemini-outside-reviewer.service loaded active running Outside reviewer\n"
        fx, calls = _fx(units_out=live + failed)
        rc, rec = K.tick(apply=True, state_dir=tmp, fx=fx, now=T0 + 60)
        check(rc == 0 and rec["action"] == "none" and rec["alarm_open"] is False
              and not calls["launch"] and not calls["alarms"],
              "live reviewer clears an open alarm even with an older failed unit", (rc, rec, calls))
        check((Path(tmp) / "healthy.json").is_file(),
              "live reviewer with an older failed unit writes healthy.json")


def t_sign_in_read_first_and_alarm_on_failure():
    # Non-zero exit from agy models: must NOT even start a unit, must check sign-in before systemctl
    with tempfile.TemporaryDirectory() as tmp:
        fx, calls = _fx(agy_rc=1, agy_out="", agy_err="not signed in; run agy auth login")
        p = K.plan(fx=fx, now=T0)
        check(p["action"] == "alarm" and p["cause"] == "signed_out" and p["signed_in"] is False,
              "plans alarm (signed_out) when agy models exits non-zero", p)
        check("systemctl_list" not in calls["order"],
              "reads agy models first and short-circuits before querying units or starting", calls["order"])

        rc, rec = K.tick(apply=True, state_dir=tmp, fx=fx, now=T0)
        check(rc == K.ALARM_RC and rec["status"] == "signed_out", "tick returns alarm rc when agy models fails", (rc, rec))
        check(len(calls["alarms"]) == 1 and not calls["launch"], "raises one alarm and launches nothing", calls)
        check(not (Path(tmp) / "healthy.json").exists(), "signed-out beat does not write healthy.json")
        check((Path(tmp) / "reading.json").is_file(), "signed-out beat still writes reading.json")

    # Timeout and missing binary also read as signed_out alarm
    for label, exc in (("timeout", subprocess.TimeoutExpired(["agy", "models"], 30)),
                       ("missing", FileNotFoundError("no such file: agy"))):
        fx, _ = _fx(agy_exc=exc)
        p = K.plan(fx=fx, now=T0)
        check(p["action"] == "alarm" and p["cause"] == "signed_out", f"agy models {label} raises signed_out alarm", p)


def t_stopped_or_failed_reviewer_raises_one_alarm():
    # 1. Launch failure raises one alarm; repeated failure deduplicates; healthy beat clears so a later outage alarms again
    with tempfile.TemporaryDirectory() as tmp:
        fx1, c1 = _fx(agy_rc=0, units_out="", launch_rc=1, launch_why="unit start failed")
        rc1, r1 = K.tick(apply=True, state_dir=tmp, fx=fx1, now=T0)
        check(rc1 == K.ALARM_RC and r1["status"] == "launch_failed" and len(c1["alarms"]) == 1,
              "launch failure raises one alarm", (rc1, r1, c1))
        check(not (Path(tmp) / "healthy.json").exists(), "launch failure writes no healthy.json")

        # Second unhealthy beat while alarm is already open -> no duplicate signal
        fx2, c2 = _fx(agy_rc=0, units_out="", launch_refused=True, launch_why="control refused")
        rc2, r2 = K.tick(apply=True, state_dir=tmp, fx=fx2, now=T0 + 900)
        check(rc2 == K.ALARM_RC and len(c2["alarms"]) == 0 and r2["alarm_open"] is True and r2["alarm_trips"] == 2,
              "repeat unhealthy beat keeps the single open alarm without spamming", (rc2, r2, c2))

        # Healthy beat clears the open alarm
        live_line = "rm-gemini-outside-reviewer-1796523900.service loaded active running Reviewer\n"
        fx3, c3 = _fx(agy_rc=0, units_out=live_line)
        rc3, r3 = K.tick(apply=True, state_dir=tmp, fx=fx3, now=T0 + 1800)
        check(rc3 == 0 and r3["alarm_open"] is False and (Path(tmp) / "healthy.json").is_file(),
              "healthy beat clears the open alarm", (rc3, r3))

        # After clearing, a new failure (systemctl could-not-look) signals again once
        fx4, c4 = _fx(agy_rc=0, units_rc=1, units_err="Failed to connect to bus")
        rc4, r4 = K.tick(apply=True, state_dir=tmp, fx=fx4, now=T0 + 2700)
        check(rc4 == K.ALARM_RC and r4["status"] == "could_not_look" and len(c4["alarms"]) == 1,
              "systemctl failure after recovery raises one new alarm", (rc4, r4, c4))

    # 2. A failed reviewer unit raises the one alarm, resets the failed unit, and attempts restart
    with tempfile.TemporaryDirectory() as tmp:
        failed_line = "rm-gemini-outside-reviewer-1796520000.service loaded failed failed Archmagi outside reviewer\n"
        fx, calls = _fx(agy_rc=0, units_out=failed_line, launch_rc=0)
        rc, rec = K.tick(apply=True, state_dir=tmp, fx=fx, now=T0)
        check(len(calls["alarms"]) == 1 and rec["alarm_open"] is True,
              "failed reviewer unit raises the one alarm", (rc, rec, calls))
        check(len(calls["reset_failed"]) == 1 and "rm-gemini-outside-reviewer-1796520000.service" in calls["reset_failed"][0],
              "failed reviewer unit is reset-failed before restart", calls["reset_failed"])
        check(len(calls["launch"]) == 1 and not (Path(tmp) / "healthy.json").exists(),
              "failed unit beat restarts the reviewer but withholds healthy.json until a healthy run is seen",
              (calls["launch"], (Path(tmp) / "healthy.json").exists()))


def t_preserves_reviewer_failure_detail():
    preamble = "initial diagnostics\n" + "checking configuration\n" * 30
    agy_stdout = "model lookup context\n"
    agy_stderr = preamble + "Run agy auth login.\n"
    units_stdout = "unit list preamble\n"
    units_stderr = preamble + "Failed to connect to user bus.\n"
    launch_stdout = "launcher stdout detail\n"
    launch_stderr = preamble + "Check the user unit permissions.\n"
    cases = (
        ("signed_out", "agy models exited 1", (("stdout", agy_stdout), ("stderr", agy_stderr)),
         _fx(agy_rc=1, agy_out=agy_stdout, agy_err=agy_stderr)),
        ("could_not_look", "systemctl list-units exited 1", (("stdout", units_stdout), ("stderr", units_stderr)),
         _fx(units_rc=1, units_out=units_stdout, units_err=units_stderr)),
        ("launch_failed", "launch exited 1", (("stdout", launch_stdout), ("stderr", launch_stderr)),
         _fx(launch_rc=1, launch_why="control launch summary", launch_out=launch_stdout, launch_err=launch_stderr)),
    )
    for status, command_failure, streams, (fx, _) in cases:
        with tempfile.TemporaryDirectory() as tmp:
            rc, _ = K.tick(apply=True, state_dir=tmp, fx=fx, now=T0)
            reading = json.loads((Path(tmp) / "reading.json").read_text(encoding="utf-8"))
            why = reading["why"]
            check(rc == K.ALARM_RC and reading["status"] == status and command_failure in why,
                  f"stored reading identifies {status} and its exit code", (rc, reading))
            for stream, output in streams:
                check(" ".join(output.split()) in why,
                      f"stored reading retains all of {command_failure} {stream}", why)

    clone_stdout = preamble + "Checked the scratch pool.\n"
    clone_stderr = preamble + "No scratch slots are free.\n"
    with tempfile.TemporaryDirectory() as tmp:
        with patch.object(K.subprocess, "run", return_value=_cp(1, stdout=clone_stdout, stderr=clone_stderr)):
            rc, _ = K.run_reviewer(unit="test-clone-failure", state_dir=tmp, now_fn=lambda: T0)
        reading = json.loads((Path(tmp) / "last_run.json").read_text(encoding="utf-8"))
        error = reading["error"]
        check(rc == K.ERROR_RC and "scratch_clone.py exited 1" in error,
              "stored run identifies the scratch clone command failure", reading)
        for stream, output in (("stdout", clone_stdout), ("stderr", clone_stderr)):
            check(" ".join(output.split()) in error,
                  f"stored run retains all of the scratch clone command {stream}", error)


def t_launch_uses_control_and_permissive_agy():
    # 1. No literal 'systemd-run' in outside_reviewer_keeper.py (goes exclusively through control.launch_unit)
    src = (HERE / "outside_reviewer_keeper.py").read_text(encoding="utf-8")
    check("systemd-run" not in src, "outside_reviewer_keeper.py has no literal systemd-run (uses control.launch_unit)")
    check("launch_unit(" in src, "outside_reviewer_keeper.py calls control.launch_unit")

    # 2. Launch family picks outside_reviewer_keep when present, falls back to outside_review_land on older overlay
    import control as C
    check(K.launch_family(C) == "outside_reviewer_keep", "uses outside_reviewer_keep family when in control.FAMILIES")
    old_ctrl = types.SimpleNamespace(FAMILIES={"outside_review_land": "old"})
    check(K.launch_family(old_ctrl) == "outside_review_land",
          "falls back to outside_review_land if overlaid control.FAMILIES lacks outside_reviewer_keep")

    # 3. tick(apply=True) passes valid control spec and launch args to control.launch_unit
    with tempfile.TemporaryDirectory() as tmp:
        fx, calls = _fx(agy_rc=0, units_out="")
        rc, rec = K.tick(apply=True, state_dir=tmp, fx=fx, now=T0)
        check(rc == 0 and rec["status"] == "started" and len(calls["launch"]) == 1,
              "tick(apply=True) launches one reviewer unit when idle and signed in", (rc, rec))
        args, spec = calls["launch"][0]
        check(spec["family"] == K.FAMILY and spec["unit"] == rec["unit"],
              "control spec names family and unit", spec)
        check("--" in args and "--user" in args, "launch args carry --user and -- separator", args)
        check("--collect" not in args[:args.index("--")],
              "failed transient reviewer units remain visible to the next beat", args)
        payload = args[args.index("--") + 1:]
        check("outside_reviewer_keeper.py" in " ".join(payload) and "run" in payload,
              "payload runs outside_reviewer_keeper.py run", payload)

    # 4. run_reviewer creates a scratch clone, invokes agy with --dangerously-skip-permissions + --model + RIMFLOW_SEAT,
    #    and returns the clone in finally even if agy exits non-zero
    with tempfile.TemporaryDirectory() as tmp:
        clone_dir = Path(tmp) / "fake_clone"
        clone_dir.mkdir()
        seen = {"clone_called": 0, "agy_argv": None, "agy_cwd": None, "agy_env": None, "returned": []}

        def fake_make_clone(unit_name):
            seen["clone_called"] += 1
            return str(clone_dir)

        def fake_return_clone(clone_path, unit_name):
            seen["returned"].append((clone_path, unit_name))
            return {"status": "freed"}

        def fake_agy_run(argv, **kw):
            seen["agy_argv"] = list(argv)
            seen["agy_cwd"] = kw.get("cwd")
            seen["agy_env"] = dict(kw.get("env") or {})
            return _cp(0, "reviewed cleanly\n", "")

        rc, run_rec = K.run_reviewer(
            unit="rm-gemini-outside-reviewer-1796523000",
            state_dir=tmp,
            model="gemini-4-neon-high",
            make_clone=fake_make_clone,
            return_clone=fake_return_clone,
            runner=fake_agy_run,
            now_fn=lambda: T0,
        )
        check(rc == 0 and seen["clone_called"] == 1 and len(seen["returned"]) == 1,
              "run_reviewer makes one clone and returns it after exit", (rc, seen))
        check(seen["agy_cwd"] == str(clone_dir), "agy runs inside its own scratch clone", seen["agy_cwd"])
        check("--dangerously-skip-permissions" in seen["agy_argv"] and "--print" in seen["agy_argv"],
              "agy receives --dangerously-skip-permissions and --print", seen["agy_argv"])
        check("--model" in seen["agy_argv"] and "gemini-4-neon-high" in seen["agy_argv"],
              "agy receives --model", seen["agy_argv"])
        check(seen["agy_env"].get("RIMFLOW_SEAT") == "OUTSIDE_REVIEWER",
              "agy runs with RIMFLOW_SEAT=OUTSIDE_REVIEWER", seen["agy_env"].get("RIMFLOW_SEAT"))
        last_run = Path(tmp) / "last_run.json"
        check(last_run.is_file() and json.loads(last_run.read_text(encoding="utf-8"))["rc"] == 0,
              "run_reviewer writes last_run.json", run_rec)

        seen_fail = {"returned": []}
        rc_fail, run_fail = K.run_reviewer(
            unit="rm-gemini-outside-reviewer-1796523001",
            state_dir=tmp,
            model="gemini-4-neon-high",
            make_clone=lambda _unit_name: str(clone_dir),
            return_clone=lambda clone_path, unit_name: (seen_fail["returned"].append((clone_path, unit_name))
                                                        or {"status": "freed"}),
            runner=lambda argv, **kw: _cp(1, "", "agy failed\n"),
            now_fn=lambda: T0 + 1,
        )
        check(rc_fail == 1 and seen_fail["returned"] == [(str(clone_dir), "rm-gemini-outside-reviewer-1796523001")],
              "run_reviewer returns the scratch clone even when agy exits non-zero", (rc_fail, seen_fail))
        check(json.loads(last_run.read_text(encoding="utf-8"))["rc"] == 1,
              "run_reviewer records non-zero rc in last_run.json", run_fail)


def t_pause_and_off_stop_it():
    with tempfile.TemporaryDirectory() as tmp:
        fx, calls = _fx(off_reason="family:outside_reviewer_keep is off")
        rc, rec = K.tick(apply=True, state_dir=tmp, fx=fx, now=T0)
        check(rc == K.PAUSED_RC and rec["status"] == "paused" and not calls["launch"] and not calls["alarms"],
              "pipe off stops launch and raises no alarm", (rc, rec, calls))
        check("agy_models" not in calls["order"], "paused beat skips agy models and systemd", calls["order"])

        # Unreadable control store also stops without launching or raising a broken-reviewer alarm
        fx2, calls2 = _fx(off_exc=RuntimeError("db locked"))
        rc2, rec2 = K.tick(apply=True, state_dir=tmp, fx=fx2, now=T0 + 60)
        check(rc2 == K.PAUSED_RC and rec2["status"] == "paused" and not calls2["launch"] and not calls2["alarms"],
              "unreadable control store pauses without launching", (rc2, rec2, calls2))


def t_healthy_reading_written_only_when_healthy():
    with tempfile.TemporaryDirectory() as tmp:
        healthy = Path(tmp) / "healthy.json"
        reading = Path(tmp) / "reading.json"

        # Signed out -> no healthy.json
        fx1, _ = _fx(agy_rc=1, agy_err="logged out")
        K.tick(apply=True, state_dir=tmp, fx=fx1, now=T0)
        check(not healthy.exists() and reading.is_file(), "signed-out leaves healthy.json absent", healthy.exists())

        # Healthy start -> writes healthy.json
        fx2, _ = _fx(agy_rc=0, units_out="", launch_rc=0)
        K.tick(apply=True, state_dir=tmp, fx=fx2, now=T0 + 60)
        check(healthy.is_file(), "clean start writes healthy.json")
        first_at = json.loads(healthy.read_text(encoding="utf-8"))["at"]

        # Subsequent launch failure -> leaves previous healthy.json untouched (does not refresh timestamp)
        fx3, _ = _fx(agy_rc=0, units_out="", launch_rc=1, launch_why="failed")
        K.tick(apply=True, state_dir=tmp, fx=fx3, now=T0 + 120)
        check(json.loads(healthy.read_text(encoding="utf-8"))["at"] == first_at,
              "launch failure does not refresh healthy.json")
        check(json.loads(reading.read_text(encoding="utf-8"))["at"] == T0 + 120,
              "launch failure still updates reading.json")

        # Subsequent live beat -> refreshes healthy.json
        live = "rm-gemini-outside-reviewer-1796523060.service loaded active running Reviewer\n"
        fx4, _ = _fx(agy_rc=0, units_out=live)
        K.tick(apply=True, state_dir=tmp, fx=fx4, now=T0 + 180)
        check(json.loads(healthy.read_text(encoding="utf-8"))["at"] == T0 + 180,
              "live beat refreshes healthy.json")

        # Subsequent could_not_look beat -> leaves healthy.json untouched while updating reading.json
        fx5, _ = _fx(agy_rc=0, units_rc=1, units_err="bus unavailable")
        K.tick(apply=True, state_dir=tmp, fx=fx5, now=T0 + 240)
        check(json.loads(healthy.read_text(encoding="utf-8"))["at"] == T0 + 180,
              "could_not_look beat does not refresh healthy.json")
        check(json.loads(reading.read_text(encoding="utf-8"))["at"] == T0 + 240,
              "could_not_look beat still updates reading.json")

        # Subsequent paused beat -> refreshes healthy.json
        fx6, _ = _fx(off_reason="family:outside_reviewer_keep is off")
        K.tick(apply=True, state_dir=tmp, fx=fx6, now=T0 + 300)
        paused_healthy = json.loads(healthy.read_text(encoding="utf-8"))
        check(paused_healthy["at"] == T0 + 300 and paused_healthy["status"] == "paused",
              "paused beat refreshes healthy.json", paused_healthy)

    # Fresh paused beat with no prior healthy.json still writes healthy.json
    with tempfile.TemporaryDirectory() as tmp:
        fx, _ = _fx(off_reason="family:outside_reviewer_keep is off")
        K.tick(apply=True, state_dir=tmp, fx=fx, now=T0)
        healthy = Path(tmp) / "healthy.json"
        check(healthy.is_file() and json.loads(healthy.read_text(encoding="utf-8"))["status"] == "paused",
              "paused beat writes healthy.json when absent", healthy.exists())


def t_a_machine_over_its_load_line_starts_no_reviewer():
    """The danger (2026-12-13, 12:55 to 3:40 AM PST, Archmagi): with the waiting-start policy off the keeper started a
    reviewer at each 15 minute beat, 10 in a row, with no reading of the machine's load line, while the same line
    refused Pyrelands' fixer at every tick for 151 minutes. The line is a brake on every launch on the machine."""
    with tempfile.TemporaryDirectory() as tmp:
        fx, calls = _fx(agy_rc=0, units_out="")
        fx["over_line"] = lambda: (True, "1.62 per CPU (load 22.7, 14 CPUs): at or over the line of 17.5")
        rc, rec = K.tick(apply=True, state_dir=tmp, fx=fx, now=T0)
        check(rc == 0 and rec.get("action") == "wait" and rec.get("status") == "waiting" and not calls["launch"]
              and not calls["alarms"] and "load line" in str(rec.get("why")) and "22.7" in str(rec.get("why")),
              "a-machine-over-its-load-line-starts-no-reviewer: no launch, no alarm, the wait names the line and the "
              "reading", (rc, rec.get("action"), rec.get("why"), calls["launch"]))
        check(not (Path(tmp) / "healthy.json").is_file() or
              json.loads((Path(tmp) / "healthy.json").read_text(encoding="utf-8")).get("status") != "started",
              "...and no healthy reading says a reviewer started", None)
        fx2, calls2 = _fx(agy_rc=0, units_out="")
        fx2["over_line"] = lambda: (None, "powershell.exe rc=1")
        rc2, rec2 = K.tick(apply=True, state_dir=tmp, fx=fx2, now=T0 + 900)
        check(rc2 == 0 and calls2["launch"] and rec2.get("status") == "started",
              "...a load that cannot be read is no verdict: the reviewer starts, as a hand launch does", (rc2, rec2.get("status")))
        fx3, calls3 = _fx(agy_rc=0, units_out="")
        rc3, rec3 = K.tick(apply=True, state_dir=tmp, fx=fx3, now=T0 + 1800)
        check(rc3 == 0 and calls3["launch"], "...under the line the reviewer starts", (rc3, rec3.get("status")))

    # A prior failed reviewer unit does not bypass the machine's load line
    with tempfile.TemporaryDirectory() as tmp:
        failed_line = "rm-gemini-outside-reviewer-1796520000.service loaded failed failed Outside reviewer\n"
        fx_fail, calls_fail = _fx(agy_rc=0, units_out=failed_line)
        fx_fail["over_line"] = lambda: (True, "1.62 per CPU (load 22.7, 14 CPUs): at or over the line of 17.5")
        rc_fail, rec_fail = K.tick(apply=True, state_dir=tmp, fx=fx_fail, now=T0 + 2700)
        check(rc_fail == 0 and rec_fail.get("action") == "wait" and rec_fail.get("status") == "waiting"
              and not calls_fail["launch"],
              "...over the load line with a failed reviewer unit launches nothing",
              (rc_fail, rec_fail.get("action"), rec_fail.get("status"), calls_fail["launch"]))
        check(not (Path(tmp) / "healthy.json").is_file() or
              json.loads((Path(tmp) / "healthy.json").read_text(encoding="utf-8")).get("status") != "started",
              "...and writes no healthy reading saying a failed-unit replacement started", None)


def t_shipped_unit_and_alarm_route_registered():
    import control as C
    import incident as IN
    import ops_clocks as OC

    svc = UTILS / "systemd" / "rm-outside-reviewer-keep.service"
    tmr = UTILS / "systemd" / "rm-outside-reviewer-keep.timer"
    check(svc.is_file() and tmr.is_file(), "unit files exist in src/RimMandrake/Utils/systemd/")
    if svc.is_file():
        text = svc.read_text(encoding="utf-8")
        check(OC.judge(text, OC.load_conf()["deploy"]) == [],
              "rm-outside-reviewer-keep.service runs from the deploy", OC.judge(text, OC.load_conf()["deploy"]))
        check("outside_reviewer_keeper.py tick --apply" in text,
              "service ExecStart invokes outside_reviewer_keeper.py tick --apply")
    conf = OC.load_conf()
    check(conf["clocks"].get("rm-outside-reviewer-keep") == "rm-outside-reviewer-keep.timer",
          "rm-outside-reviewer-keep is registered in ops_clocks.json", conf["clocks"].get("rm-outside-reviewer-keep"))
    check("outside_reviewer_keep" in C.FAMILIES, "outside_reviewer_keep is in control.FAMILIES")
    rt = IN.route_of(IN.load_table(), K.SIGNAL)
    check(rt is not None and rt.get("route") == "role" and rt.get("cause") == "outside_reviewer",
          "outside_reviewer:down resolves to a role route in alarm_routes.json", rt)


def main():
    t_plans_start_when_idle_and_signed_in()
    t_plans_none_when_reviewer_live()
    t_sign_in_read_first_and_alarm_on_failure()
    t_stopped_or_failed_reviewer_raises_one_alarm()
    t_preserves_reviewer_failure_detail()
    t_launch_uses_control_and_permissive_agy()
    t_pause_and_off_stop_it()
    t_healthy_reading_written_only_when_healthy()
    t_a_machine_over_its_load_line_starts_no_reviewer()
    t_shipped_unit_and_alarm_route_registered()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
