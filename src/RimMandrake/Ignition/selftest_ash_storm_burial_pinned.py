#!/usr/bin/env python3
"""selftest_ash_storm_burial_pinned.py -- T_ASH_STORM_OFFLINE decides which loose supplies the storm buries.

Bar ash_storm: "During an ash storm the player watches wind-driven ash cross the map and bury open paths and loose
supplies while roofed ground stays clear, and sweeps the paths and the supplies clear after it."
T_ASH_STORM_OFFLINE runs `selftest_ignition.py --only ash_storm`. Which supplies the storm buries is decided by
RM_AshKernel.IsBurialCandidate (called by BuryAt in Game/HeatAshSky.cs). Judge look LOOK-Ignition-blind_round-1 (sealed
refusal ash_storm, 2f79264bb1) planted `return false;` there: no loose supply is ever buried. The ash_storm suite still
passed 8/8, because only the 'ash' suite tested the rule.

This test copies the kernel and the C# harness to a scratch folder (the tree is never edited), plants each fault in the
copy, and runs the ash_storm suite there:
  P_NEVER     no loose supply is ever buried;
  P_ROOFED    a stack under a roof is buried;
  P_RESERVED  a stack that a pawn is carrying off is buried;
  P_NOT_ITEM  a pawn, plant or building is buried.
Green: the unplanted copy passes, and each plant fails the case ash_storm/buries_loose_supplies_only. Red: a plant
passes. Exit 0 green, 1 red, 2 could not run (no dotnet SDK, or the unplanted suite is red).

    python3 src/RimMandrake/Ignition/selftest_ash_storm_burial_pinned.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
KERNEL = HERE / "Source" / "Kernel"
SELFTEST = HERE / "Source" / "SelfTest"
ASH = "RM_AshKernel.cs"
CASE = "ash_storm/buries_loose_supplies_only"
RULE = "return spawned && isItem && haulable && !destroyOnDrop && !reserved && !roofed;"

# (id, planted text in place of RULE)
PLANTS = [
    ("P_NEVER", "return false;"),
    ("P_ROOFED", "return spawned && isItem && haulable && !destroyOnDrop && !reserved;"),
    ("P_RESERVED", "return spawned && isItem && haulable && !destroyOnDrop && !roofed;"),
    ("P_NOT_ITEM", "return spawned && !destroyOnDrop && !reserved && !roofed;"),
]


def _wsl_to_win(path: Path) -> str:
    p = str(path.resolve())
    if p.startswith("/mnt/") and len(p) > 6 and p[6] == "/":
        return p[5].upper() + ":\\" + p[7:].replace("/", "\\")
    return p


def _stage_root(dotnet: str) -> str | None:
    """A Windows dotnet.exe builds only on a Windows path: stage under the build root, as selftest_ignition.py does."""
    if not dotnet.endswith(".exe"):
        return None
    sys.path.insert(0, str(REPO / "src" / "RimMandrake" / "Utils"))
    from rmpaths import rm_str  # noqa: E402
    root = Path(os.environ.get("WINBUILD_ROOT", rm_str("build")))
    root.mkdir(parents=True, exist_ok=True)
    return str(root)


def run_suite(dotnet: str, plant: tuple | None) -> tuple[int, str]:
    """Run `--only ash_storm` on a scratch copy of the kernel and harness, with `plant` applied to the copy."""
    win = dotnet.endswith(".exe")
    with tempfile.TemporaryDirectory(prefix="ignition-ashstorm-", dir=_stage_root(dotnet)) as tmp:
        stage = Path(tmp)
        (stage / "Kernel").mkdir()
        (stage / "SelfTest" / "CaseTables").mkdir(parents=True)
        for src in KERNEL.glob("*.cs"):
            shutil.copyfile(src, stage / "Kernel" / src.name)
        for src in SELFTEST.iterdir():
            if src.is_file():
                shutil.copyfile(src, stage / "SelfTest" / src.name)
        for src in (SELFTEST / "CaseTables").glob("*.json"):
            shutil.copyfile(src, stage / "SelfTest" / "CaseTables" / src.name)
        shutil.copytree(HERE / "Defs", stage / "Defs")
        if plant is not None:
            pid, new = plant
            f = stage / "Kernel" / ASH
            text = f.read_text(encoding="utf-8")
            if text.count(RULE) != 1:
                return 2, "%s: the planted line is not in %s once (%d times)" % (pid, ASH, text.count(RULE))
            f.write_text(text.replace(RULE, new), encoding="utf-8")
        arg = _wsl_to_win if win else str
        cmd = [dotnet, "run", "--project", arg(stage / "SelfTest" / "RimMandrakeIgnition.SelfTest.csproj"), "-c", "Release",
               "--", "--cases", arg(stage / "SelfTest" / "CaseTables"), "--defs", arg(stage / "Defs"), "--only", "ash_storm"]
        env = {**os.environ, "DOTNET_CLI_UI_LANGUAGE": "en-US", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1",
               "DOTNET_ROLL_FORWARD": os.environ.get("DOTNET_ROLL_FORWARD", "Major"), "DOTNET_NOLOGO": "1"}
        # hang guard: one suite build and run takes about 30 s; 1800 s is far above it
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")) if "winbuild" not in sys.modules else None
        import winbuild  # noqa: E402   # a lost WSL launch of dotnet.exe is retried there
        proc = winbuild.run_interop_captured(cmd, cwd=str(REPO), capture_output=True, text=True, env=env, timeout=1800)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main() -> int:
    sys.path.insert(0, str(HERE))
    from selftest_ignition import find_dotnet  # noqa: E402
    dotnet = find_dotnet()
    if dotnet is None:
        print("selftest_ash_storm_burial_pinned: UNMEASURED (no dotnet SDK on this machine)")
        return 2
    rc, out = run_suite(dotnet, None)
    if rc != 0:
        print(out)
        print("selftest_ash_storm_burial_pinned: UNMEASURED (the unplanted ash_storm suite is red, rc %d)" % rc)
        return 2
    print("ok    unplanted: ash_storm passes")
    fails = []
    for plant in PLANTS:
        pid, new = plant
        rc, out = run_suite(dotnet, plant)
        if rc == 2 and "planted line" in out:
            print("selftest_ash_storm_burial_pinned: UNMEASURED (%s)" % out)
            return 2
        caught = rc != 0 and ("FAIL [%s]" % CASE) in out
        last = next((ln.strip() for ln in reversed(out.splitlines()) if "IGNITION_KERNELS" in ln), "(no verdict line)")
        print("%s  %s (%s): %s" % ("ok  " if caught else "FAIL", pid, new, last))
        if not caught:
            fails.append(pid)
    print("selftest_ash_storm_burial_pinned: %s (%d of %d planted faults caught)"
          % ("PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
