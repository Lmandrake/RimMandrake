#!/usr/bin/env python3
"""Compile/run the shipped healing decision; range: version/evidence/healing/range.md."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Utils'))
import winbuild

def main():
    project=HERE/'Source/HealingCheck/HealingCheck.csproj'
    rc,record=winbuild.stage_build(str(project),stage_name='LeaningScrubHealingCheck',extra_dirs=[str(HERE/'Source/Kernel')])
    if rc:return rc
    dll=winbuild.staged_win(record,str(project.parent))+r'\bin\Release\net8.0\HealingCheck.dll'
    return winbuild.run_interop([winbuild.dotnet_exe(),dll],timeout=None)
if __name__=='__main__':sys.exit(main())
