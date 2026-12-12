#!/usr/bin/env python3
# selftest-timeout: 1800   (queues on the shared dotnet_lock behind flowworks_stock 445 s + trench_cover 546 s under the sweep; 240 s CRASHed [timeout] while merely waiting)
"""Offline selftest of the FlowWorks sheet-water kernel (CANAL_OVERFLOW_BUILD_EVERY_PUDDLE_AUDITED, Stage 0).

Runs only SheetWaterChecks (FlowWorks/Source/SelfTest/SheetWaterChecks.cs) against the PRODUCTION
FlowWorks/Source/RM_SheetMath.cs, through the same staged dotnet.exe path as selftest_flowworks_stock.py
(which also runs these checks inside the full SelfTest sweep).

    python3 selftest_flowworks_sheet.py
"""
from __future__ import annotations

import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from selftest_flowworks_stock import CSPROJ, REPO, _find_dotnet, dotnet_lock  # noqa: E402
from winbuild import run_interop_captured  # noqa: E402  (WSL lost-launch retry)


def main():
    if os.environ.get('RM_NATIVE_DOTNET'):
        import tempfile
        from native_selftest import run
        with tempfile.TemporaryDirectory(prefix='flowworks-sheet-') as stage:
            result = run(REPO, CSPROJ, ['--sheet'], stage=stage)
            if result.returncode == 0:
                for mode in ('--sheet', '--hose-splice', '--hose-draw', '--hose-curves', '--hose-layouts', '--hose-fuzz'):
                    miss = run(REPO, CSPROJ,
                               [mode, '--only', 'Typo'], no_build=True, stage=stage)
                    if miss.returncode != 3:
                        sys.exit(f'{mode} --only Typo returned {miss.returncode}, expected 3\n{miss.stdout}{miss.stderr}')
        print(result.stdout, end='')
        print(result.stderr, end='', file=sys.stderr)
        sys.exit(result.returncode)
    dotnet = _find_dotnet()
    if dotnet is None:
        sys.exit("dotnet.exe not found; UNMEASURED, not a pass or a fail")
    from selftest_winstage import windows_project_path
    with dotnet_lock():     # the stage rsync inside the lock too (SELFTEST_FILTER_BUILD_SERIAL_DLL)
        cmd = [dotnet, "run", "--project", windows_project_path(CSPROJ), "-c", "Release", "--", "--sheet"]
        result = run_interop_captured(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            for mode in ("--sheet", "--hose-splice", "--hose-draw", "--hose-curves", "--hose-layouts", "--hose-fuzz"):
                filtered = cmd[:6] + ["--no-build", "--", mode, "--only", "Typo"]
                miss = run_interop_captured(filtered, capture_output=True, text=True)
                if miss.returncode != 3:
                    sys.exit(f"{mode} --only Typo returned {miss.returncode}, expected 3\n{miss.stdout}{miss.stderr}")
    print(result.stdout, end="")
    if result.stderr.strip():
        print(result.stderr, end="", file=sys.stderr)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
