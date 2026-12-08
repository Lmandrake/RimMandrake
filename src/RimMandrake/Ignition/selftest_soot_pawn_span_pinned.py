#!/usr/bin/env python3
"""selftest_soot_pawn_span_pinned.py -- T_SOOT_ON_PAWNS_OFFLINE reads how long the shipped soot hediff lasts.

Bar blast_show_soot_on_pawns: "... The soot wears off in time and washes off sooner in rain or water. It harms nobody."
Game/Soot.cs only ever raises the soot's HediffComp_Disappears span to RM_PawnSootKernel.Span, so the shipped HediffDef's
disappearsAfterTicks decides the longest the soot stays. Judge look LOOK-Ignition-blind_round-1 (sealed refusal
blast_show_soot_on_pawns, 37c47ab373) planted disappearsAfterTicks 6000000~9000000 (100 to 150 days) in
Defs/HediffDefs/RM_Ignition_Soot.xml and the soot suite passed 12/12: it checked only that the comp is there.

This test copies the kernel, the C# harness and the Defs to a scratch folder (the tree is never edited), plants the
span in the copy's soot HediffDef, and runs the soot suite there. Green: the unplanted copy passes, and the plant fails
soot/pawn_soot_harms_nobody. Red: the plant passes. Exit 0 green, 1 red, 2 could not run (no dotnet SDK).

    python3 src/RimMandrake/Ignition/selftest_soot_pawn_span_pinned.py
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
SOOT_DEF = Path("HediffDefs") / "RM_Ignition_Soot.xml"
CASE = "soot/pawn_soot_harms_nobody"

# (id, old text in Defs/HediffDefs/RM_Ignition_Soot.xml, planted text)
PLANTS = [
    ("P_SPAN_100_DAYS", "<disappearsAfterTicks>60000~90000</disappearsAfterTicks>",
     "<disappearsAfterTicks>6000000~9000000</disappearsAfterTicks>"),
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
    """Run `--only soot` on a scratch copy of the kernel, harness and Defs, with `plant` applied to the copy's def."""
    win = dotnet.endswith(".exe")
    with tempfile.TemporaryDirectory(prefix="ignition-sootspan-", dir=_stage_root(dotnet)) as tmp:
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
            pid, old, new = plant
            f = stage / "Defs" / SOOT_DEF
            text = f.read_text(encoding="utf-8")
            if text.count(old) != 1:
                return 2, "%s: the planted line is not in %s once (%d times)" % (pid, SOOT_DEF, text.count(old))
            f.write_text(text.replace(old, new), encoding="utf-8")
        arg = _wsl_to_win if win else str
        cmd = [dotnet, "run", "--project", arg(stage / "SelfTest" / "RimMandrakeIgnition.SelfTest.csproj"), "-c", "Release",
               "--", "--cases", arg(stage / "SelfTest" / "CaseTables"), "--defs", arg(stage / "Defs"), "--only", "soot"]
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
        print("selftest_soot_pawn_span_pinned: UNMEASURED (no dotnet SDK on this machine)")
        return 2
    rc, out = run_suite(dotnet, None)
    if rc != 0:
        print(out)
        print("selftest_soot_pawn_span_pinned: UNMEASURED (the unplanted soot suite is red, rc %d)" % rc)
        return 2
    print("ok    unplanted: soot passes")
    fails = []
    for plant in PLANTS:
        pid, _, new = plant
        rc, out = run_suite(dotnet, plant)
        if rc == 2 and "planted line" in out:
            print("selftest_soot_pawn_span_pinned: UNMEASURED (%s)" % out)
            return 2
        caught = rc != 0 and ("FAIL [%s]" % CASE) in out
        last = next((ln.strip() for ln in reversed(out.splitlines()) if "IGNITION_KERNELS" in ln), "(no verdict line)")
        print("%s  %s (%s): %s" % ("ok  " if caught else "FAIL", pid, new, last))
        if not caught:
            fails.append(pid)
    print("selftest_soot_pawn_span_pinned: %s (%d of %d planted faults caught)"
          % ("PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
