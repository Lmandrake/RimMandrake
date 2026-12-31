#!/usr/bin/env python3
"""The arithmetic of Living Faces (Source/Logic: blinks, looks, mouths, lamps, lost parts), no game: builds and runs Source/Tests/Tests.cs.

    python3 src/RimMandrake/Faces/selftest_faces_logic.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Utils"))
import winbuild  # noqa: E402

TESTS = HERE / "Source/Tests"


def main():
    rc, rec = winbuild.stage_build(str(TESTS / "FacesLogicTests.csproj"), stage_name="FacesLogicSelfTest", extra_dirs=[str(HERE / "Source/Logic"), str(HERE / "Defs")])
    if rc:
        print("FAIL the tests of the face logic do not build")
        return rc
    dll = winbuild.staged_win(rec, str(TESTS)) + "\\bin\\Release\\net8.0\\FacesLogicTests.dll"
    return winbuild.run_interop([winbuild.dotnet_exe(), dll, winbuild.staged_win(rec, str(HERE / "Defs"))], cwd="/mnt/d/Luke/dev", timeout=None)


if __name__ == "__main__":
    sys.exit(main())
