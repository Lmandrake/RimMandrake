#!/usr/bin/env python3
"""Regression tests for infrastructure/stevedesktop/selftest_bootstrap_ps1.py.

Each mutant copies selftest_bootstrap_ps1.py, bootstrap.ps1, and kit/automation.ps1 into a scratch directory so this
repo's files are never written, then checks that the selftest catches the planted fault:

  M0   control: unmutated files pass
  M1a  syntax error in seats_watch.ps1 -> selftest must fail (not print COULD NOT LOOK and exit 0)
  M1b  6 unanswered PowerShell calls (no BEGIN) -> seats_watch_faults() must report a fault
  M2   seats_watch.ps1 capturing 2>&1 and gating on `if (-not $said -or $said -match 'seats_up')` ->
       selftest must fail on 'the call never reached WSL' (native stderr enters $said under 2>&1)
  M3   bare `$x = & exe ... 2>&1` in top-level code after `function Invoke-Native` closes at `}` ->
       selftest must fail
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SELFTEST = HERE / "selftest_bootstrap_ps1.py"
BOOTSTRAP = HERE / "bootstrap.ps1"
AUTOMATION = HERE / "kit" / "automation.ps1"
FAILS = []


def check(ok, msg, detail=""):
    print(("PASS " if ok else "FAIL ") + msg + ("" if ok or not detail else "  [%s]" % detail))
    if not ok:
        FAILS.append(msg)


def run_copy(bs_text, cwd=None):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        shutil.copy2(SELFTEST, root / "selftest_bootstrap_ps1.py")
        (root / "bootstrap.ps1").write_text(bs_text, encoding="utf-8")
        (root / "kit").mkdir()
        shutil.copy2(AUTOMATION, root / "kit" / "automation.ps1")
        return subprocess.run(
            [sys.executable, str(root / "selftest_bootstrap_ps1.py")],
            cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True,
        )


def load_module():
    spec = importlib.util.spec_from_file_location("selftest_bootstrap_ps1_under_test", SELFTEST)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    bs = BOOTSTRAP.read_text(encoding="utf-8")
    exe = shutil.which("powershell.exe") or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    has_ps = Path(exe).exists() and Path("/mnt/d/ClaudeWork").is_dir()

    # M0: control
    r0 = run_copy(bs)
    check(r0.returncode == 0, "M0 control: unmutated bootstrap.ps1 passes", r0.stdout.strip() + " " + r0.stderr.strip())

    # M1a: PowerShell syntax error in seats_watch.ps1 must fail, not pass as COULD NOT LOOK
    old_guard = "if ($said -notmatch 'seat_missing') { exit 0 }"
    assert old_guard in bs, "expected seat_missing guard in bootstrap.ps1"
    if has_ps:
        r1a = run_copy(bs.replace(old_guard, "if ($said -notmatch 'seat_missing' { exit 0 }", 1))
        check(r1a.returncode != 0, "M1a syntax error in seats_watch.ps1 fails selftest",
              "rc=%d out=%r err=%r" % (r1a.returncode, r1a.stdout.strip(), r1a.stderr.strip()))

    # M1b: 6 unanswered PowerShell calls (no BEGIN) must return faults, not []
    mod = load_module()
    fake = subprocess.CompletedProcess(args=["powershell.exe"], returncode=1, stdout="", stderr="accept4 failed 110")
    with tempfile.TemporaryDirectory() as real_d:
        with mock.patch.object(mod.subprocess, "run", return_value=fake), \
                mock.patch.object(mod.shutil, "which", return_value=sys.executable), \
                mock.patch.object(mod.Path, "is_dir", return_value=True), \
                mock.patch.object(mod.tempfile, "TemporaryDirectory") as td:
            td.return_value.__enter__.return_value = real_d
            td.return_value.__exit__.return_value = False
            faults = mod.seats_watch_faults()
    check(bool(faults), "M1b 6 unanswered PowerShell calls report a fault", "faults=%r" % (faults,))

    # M2: native stderr under 2>&1 must reach $said in 'the call never reached WSL'
    old_block = (
        "$said = @(& wsl.exe -d Ubuntu -u mandrake --exec bash -c "
        "'tmux has-session -t seat-server && tmux has-session -t seat-runner && echo seats_up || echo seat_missing' "
        "2>$null) -join ' '\n"
        "if ($said -notmatch 'seat_missing') { exit 0 }"
    )
    assert old_block in bs, "expected seats_watch wsl.exe block in bootstrap.ps1"
    broken_block = (
        "$said = @(& wsl.exe -d Ubuntu -u mandrake --exec bash -c "
        "'tmux has-session -t seat-server && tmux has-session -t seat-runner && echo seats_up || echo seat_missing' "
        "2>&1) -join ' '\n"
        "if (-not $said -or $said -match 'seats_up') { exit 0 }"
    )
    if has_ps:
        r2 = run_copy(bs.replace(old_block, broken_block, 1), cwd="/mnt/d/ClaudeWork")
        check(r2.returncode != 0, "M2 2>&1 stderr false-start in seats_watch.ps1 fails selftest",
              "rc=%d out=%r err=%r" % (r2.returncode, r2.stdout.strip(), r2.stderr.strip()))

    # M3: bare native call after function Invoke-Native closes at '}' must fail
    anchor = "    return (($o -replace \"`0\", '').Trim())\n}\n"
    assert anchor in bs, "expected Invoke-Native closing brace in bootstrap.ps1"
    r3 = run_copy(bs.replace(anchor, anchor + "$pip = & pip.exe install pillow 2>&1\n", 1))
    check(r3.returncode != 0, "M3 bare native call right after Invoke-Native fails selftest",
          "rc=%d out=%r err=%r" % (r3.returncode, r3.stdout.strip(), r3.stderr.strip()))

    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
