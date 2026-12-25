#!/usr/bin/env python3
"""Static guard for bootstrap.ps1 (no PowerShell here to run it): under $ErrorActionPreference='Stop'
Windows PowerShell 5.1 turns ANY native stderr line into a terminating error, so a native command must go
through Invoke-Native (which runs it under Continue). A bare `$x = & exe ... 2>&1` fails a step whose tool
succeeded but warned (pip: 'script not on PATH')."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SRC = Path(__file__).with_name("bootstrap.ps1").read_text(encoding="utf-8").splitlines()
BARE = re.compile(r"^\s*\$\w+\s*=\s*&\s.*2>&1")


# seats_watch.ps1 with every door it opens replaced: what WSL answers is `body`, a start of a task prints its name.
STUBS = """function Get-CimInstance { [pscustomobject]@{ CommandLine = 'wsl.exe sleep infinity'; LastBootUpTime = (Get-Date).AddDays(-1) } }
function Get-ScheduledTask { [pscustomobject]@{ State = 'Ready' } }
function Start-ScheduledTask($TaskName) { Write-Output ('STARTED ' + $TaskName) }
function Add-Content { }
function wsl.exe { %s }
"""
ANSWERS = (("both seats up", "cmd /c exit 0; 'seats_up'", False),
           ("a seat is gone", "cmd /c exit 0; 'seat_missing'", True),
           ("the call never reached WSL", "cmd /c '>&2 echo accept4 failed 110 & exit 1'", False))


def seats_watch_faults():
    """The watch may start the Fleet only when WSL itself said that a seat is missing (2026-12-24: 216 false starts)."""
    watch = re.search(r"\$psText = @'\n(.*?seats_watch\.log.*?)\n'@", "\n".join(SRC), re.S).group(1)
    exe = shutil.which("powershell.exe") or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    if not Path(exe).exists() or not Path("/mnt/d/ClaudeWork").is_dir():
        said = re.search(r"\$said = .*echo seat_missing", watch) and "if ($said -notmatch 'seat_missing') { exit 0 }" in watch
        print("seats watch: no PowerShell here, its text only")
        return [] if said else ["seats_watch.ps1 does not wait for WSL's own word that a seat is missing"]
    out = []
    with tempfile.TemporaryDirectory(dir="/mnt/d/ClaudeWork") as d:
        for name, body, starts in ANSWERS:
            ps = Path(d) / "w.ps1"
            ps.write_text("'BEGIN'\n" + STUBS % body + watch + "\n", encoding="ascii")
            for _ in range(6):   # a start that WSL lost prints no BEGIN: asked again, never read as an answer
                p = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                    "D:" + str(ps)[len("/mnt/d"):].replace("/", "\\")],
                                   cwd=d, stdin=subprocess.DEVNULL, capture_output=True, text=True)
                if "BEGIN" in p.stdout:
                    break
                if "ParserError" in p.stderr or "w.ps1:" in p.stderr:
                    break
            if "BEGIN" not in p.stdout:
                err = " ".join(p.stderr.split())[:200]
                out.append("seats_watch.ps1, %s: PowerShell produced no BEGIN (%s)" % (name, err or "no stderr"))
                continue
            if ("STARTED Claude Fleet" in p.stdout) != starts:
                out.append("seats_watch.ps1, %s: Fleet %sstarted" % (name, "not " if starts else ""))
    return out


def main():
    bad = seats_watch_faults()
    in_native = False
    for n, line in enumerate(SRC, 1):
        if line.startswith("function "):
            in_native = line.startswith("function Invoke-Native")
        elif in_native and line.rstrip() == "}":
            in_native = False
        if not in_native and BARE.match(line):
            bad.append("line %d: %s" % (n, line.strip()[:100]))
    print("%d bare native call(s) under Stop" % len(bad))
    for b in bad:
        print("  FAIL:", b)
    # HARNESS_REPAIR_CAUSE_4C678AD7_2 (2026-12-07): RimWorld 1.7 (Waylith) stops OnGUI/rendering when Windows turns off
    # the console display (DisplayOff -> _occluded -> ShouldPresent=false). Bootstrap and automation must disable AC
    # monitor sleep (monitor-timeout-ac 0) so unattended runs never hit get_ui_layout / screenshot timeouts.
    bs_text = "\n".join(SRC)
    auto_text = (Path(__file__).parent / "kit" / "automation.ps1").read_text(encoding="utf-8")
    commands = (
        ("bootstrap.ps1", bs_text,
         r"^[ \t]*(?:\$\w+ = )?Invoke-Native 'powercfg\.exe' @\('/change', 'monitor-timeout-ac', '0'\)"),
        ("kit/automation.ps1", auto_text,
         r"^[ \t]*powercfg /change monitor-timeout-ac 0\b"),
    )
    for path, text, command in commands:
        match = re.search(command, text, re.MULTILINE)
        if not match:
            bad.append(f"{path} does not set monitor-timeout-ac to 0")
        elif not re.match(r"[^\n]*\n[ \t]*if \(\$LASTEXITCODE -ne 0\) \{ throw ", text[match.end():]):
            bad.append(f"{path} does not fail immediately when setting monitor-timeout-ac fails")
        else:
            continue
        print("  FAIL:", bad[-1])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
