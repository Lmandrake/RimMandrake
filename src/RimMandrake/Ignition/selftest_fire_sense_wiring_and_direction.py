#!/usr/bin/env python3
"""selftest_fire_sense_wiring_and_direction.py -- T_FIRE_SENSE_OFFLINE sees the step-away wiring and its direction.

Bar fire_sense: "A person steps off ground that the fire has reached or is about to reach instead of standing in it, and a
starving colonist eats before taking fire duty." A person steps away only when JobGiver_RM_IgnitionStepAwayFromFire is
patched into HumanlikeConstant (Patches/RM_Ignition_StepAwayFromFire.xml) and RM_FireSenseKernel.PickStepAwayDest leads
away from the fire. Judge look LOOK-Ignition-blind_round-1 (sealed refusal fire_sense, 37c47ab373) planted three faults
and the fire_sense suite passed 5/5 on each: the patch operation replaced by a comment that still names the job giver (the
suite only searched the text), the patch file deleted (the suite skipped a missing file), and the destination picked on
the far side of the fire (the suite checked only the destination's clearance from the fire).

This test copies the kernel, the C# harness, the Defs and the Patches to a scratch folder (the tree is never edited),
plants each fault in the copy, and runs the fire_sense suite there. Green: the unplanted copy passes, and each plant fails
its named case. Red: a plant passes. Exit 0 green, 1 red, 2 could not run (no dotnet SDK).

    python3 src/RimMandrake/Ignition/selftest_fire_sense_wiring_and_direction.py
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
PATCH = "Patches/RM_Ignition_StepAwayFromFire.xml"
OPERATION = """  <Operation Class="PatchOperationInsert">
    <xpath>Defs/ThinkTreeDef[defName="HumanlikeConstant"]/thinkRoot/subNodes/li[@Class="ThinkNode_ConditionalCanDoConstantThinkTreeJobNow"]/subNodes/li[@Class="JobGiver_FleePotentialExplosion"]</xpath>
    <order>Append</order>
    <value>
      <li Class="RimMandrake.Ignition.JobGiver_RM_IgnitionStepAwayFromFire" />
    </value>
  </Operation>"""

# (id, file under the staged copy, old text, planted text or None to delete the file, the fire_sense case that must fail)
PLANTS = [
    ("P_PATCH_COMMENTED_OUT", PATCH, OPERATION,
     '  <!-- removed: <li Class="RimMandrake.Ignition.JobGiver_RM_IgnitionStepAwayFromFire" /> -->',
     "fire_sense/shipped_defs_and_thinktree_wiring"),
    ("P_PATCH_DELETED", PATCH, None, None, "fire_sense/shipped_defs_and_thinktree_wiring"),
    ("P_DEST_TOWARD_FIRE", "Kernel/RM_FireSenseKernel.cs",
     "double baseRad = (ax * ax + az * az < 1e-4) ? 0.0 : Math.Atan2(az, ax);",
     "double baseRad = (ax * ax + az * az < 1e-4) ? 0.0 : Math.Atan2(-az, -ax);",
     "fire_sense/pick_step_away_dest_all_directions_and_crawler"),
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
    """Run `--only fire_sense` on a scratch copy (Kernel, SelfTest, Defs, Patches side by side, as the suite reads the
    Patches folder beside --defs), with `plant` applied to the copy."""
    win = dotnet.endswith(".exe")
    with tempfile.TemporaryDirectory(prefix="ignition-firesense-", dir=_stage_root(dotnet)) as tmp:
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
        shutil.copytree(HERE / "Patches", stage / "Patches")
        if plant is not None:
            pid, rel, old, new, _ = plant
            f = stage / rel
            if new is None:
                f.unlink()
            else:
                text = f.read_text(encoding="utf-8")
                if text.count(old) != 1:
                    return 2, "%s: the planted text is not in %s once (%d times)" % (pid, rel, text.count(old))
                f.write_text(text.replace(old, new), encoding="utf-8")
        arg = _wsl_to_win if win else str
        cmd = [dotnet, "run", "--project", arg(stage / "SelfTest" / "RimMandrakeIgnition.SelfTest.csproj"), "-c", "Release",
               "--", "--cases", arg(stage / "SelfTest" / "CaseTables"), "--defs", arg(stage / "Defs"), "--only", "fire_sense"]
        env = {**os.environ, "DOTNET_CLI_UI_LANGUAGE": "en-US", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1",
               "DOTNET_ROLL_FORWARD": os.environ.get("DOTNET_ROLL_FORWARD", "Major"), "DOTNET_NOLOGO": "1"}
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")) if "winbuild" not in sys.modules else None
        import winbuild  # noqa: E402   # a lost WSL launch of dotnet.exe is retried there
        proc = winbuild.run_interop_captured(cmd, cwd=str(REPO), capture_output=True, text=True, env=env, timeout=1800)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main() -> int:
    sys.path.insert(0, str(HERE))
    from selftest_ignition import find_dotnet  # noqa: E402
    dotnet = find_dotnet()
    if dotnet is None:
        print("selftest_fire_sense_wiring_and_direction: UNMEASURED (no dotnet SDK on this machine)")
        return 2
    rc, out = run_suite(dotnet, None)
    if rc != 0:
        print(out)
        print("selftest_fire_sense_wiring_and_direction: UNMEASURED (the unplanted fire_sense suite is red, rc %d)" % rc)
        return 2
    print("ok    unplanted: fire_sense passes")
    fails = []
    for plant in PLANTS:
        pid, rel, _, _, case = plant
        rc, out = run_suite(dotnet, plant)
        if rc == 2 and "planted text" in out:
            print("selftest_fire_sense_wiring_and_direction: UNMEASURED (%s)" % out)
            return 2
        caught = rc != 0 and ("FAIL [%s]" % case) in out
        last = next((ln.strip() for ln in reversed(out.splitlines()) if "IGNITION_KERNELS" in ln), "(no verdict line)")
        print("%s  %s (%s): %s" % ("ok  " if caught else "FAIL", pid, rel, last))
        if not caught:
            fails.append(pid)
    print("selftest_fire_sense_wiring_and_direction: %s (%d of %d planted faults caught)"
          % ("PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
