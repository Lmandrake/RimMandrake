#!/usr/bin/env python3
"""Static guard for bootstrap.ps1 (no PowerShell here to run it): under $ErrorActionPreference='Stop'
Windows PowerShell 5.1 turns ANY native stderr line into a terminating error, so a native command must go
through Invoke-Native (which runs it under Continue). A bare `$x = & exe ... 2>&1` fails a step whose tool
succeeded but warned (pip: 'script not on PATH')."""
import re
import sys
from pathlib import Path

SRC = Path(__file__).with_name("bootstrap.ps1").read_text(encoding="utf-8").splitlines()
BARE = re.compile(r"^\s*\$\w+\s*=\s*&\s.*2>&1")


def main():
    bad = []
    in_native = False
    for n, line in enumerate(SRC, 1):
        if line.startswith("function "):
            in_native = line.startswith("function Invoke-Native")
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
