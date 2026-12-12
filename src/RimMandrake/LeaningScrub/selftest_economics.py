#!/usr/bin/env python3
"""Compile and run the shipped smother/fuel decisions; no game or Unity player."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'Utils'))
import winbuild

def main():
    project = HERE / 'Source/EconomicsCheck/EconomicsCheck.csproj'
    rc, record = winbuild.stage_build(str(project), stage_name='LeaningScrubEconomicsCheck')
    if rc:
        return rc
    dll = winbuild.staged_win(record, str(project.parent)) + r'\bin\Release\net8.0\EconomicsCheck.dll'
    return winbuild.run_interop([winbuild.dotnet_exe(), dll], timeout=120)

if __name__ == '__main__':
    raise SystemExit(main())
