#!/usr/bin/env python3
"""selftest_blast_show_pinned_limits.py -- T_BLAST_SHOW_SMOKE_OFFLINE's two outer limits are the test's own.

Bar blast_show_smoke: "... gone in a while. It does not spin, and it does not hide the pawns and goods in flight."
BlastShowTests.cs (`selftest_ignition.py --only blast_show`) decides the bar offline. Its opacity and puff-life limits must
not move with the kernel it judges. Judge look LOOK-Ignition-blind_round-1 (sealed refusal blast_show_smoke, 37c47ab373)
planted two faults in RM_BlastKernel.cs that the suite passed 6/6:
  P_ALPHA  FlightSightAlpha = 0.95: blast smoke paints at 95% opacity over a thrown pawn (the suite's limit was the same
           constant, so "worst cell opacity 0.95 (limit 0.95)" passed);
  P_LIFE   BaseSeconds = 1200, MaxSeconds = 4000: the puffs of a radius-12 blast last about 2078 s (the limit was MaxSeconds).

This test copies the kernel and the C# harness to a scratch folder (the tree is never edited), plants each fault in the
copy, and runs the blast_show suite there. Green: the unplanted copy passes, and each plant fails its named case
(does_not_hide_what_flies, gone_in_a_while). Red: a plant passes. Exit 0 green, 1 red, 2 could not run (no dotnet SDK).

    python3 src/RimMandrake/Ignition/selftest_blast_show_pinned_limits.py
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
BLAST = "RM_BlastKernel.cs"

# (id, old text in RM_BlastKernel.cs, planted text, the blast_show case that must fail)
PLANTS = [
    ("P_ALPHA", "public const double FlightSightAlpha = 0.5;", "public const double FlightSightAlpha = 0.95;",
     "blast_show/does_not_hide_what_flies"),
    ("P_LIFE", "BaseSeconds = 12.0, BaseRadius = 4.0, MinSeconds = 6.0, MaxSeconds = 40.0;",
     "BaseSeconds = 1200.0, BaseRadius = 4.0, MinSeconds = 6.0, MaxSeconds = 4000.0;",
     "blast_show/gone_in_a_while"),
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
    """Run `--only blast_show` on a scratch copy of the kernel and harness, with `plant` applied to the copy."""
    win = dotnet.endswith(".exe")
    with tempfile.TemporaryDirectory(prefix="ignition-blastshow-", dir=_stage_root(dotnet)) as tmp:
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
            pid, old, new, _ = plant
            f = stage / "Kernel" / BLAST
            text = f.read_text(encoding="utf-8")
            if text.count(old) != 1:
                return 2, "%s: the planted line is not in %s once (%d times)" % (pid, BLAST, text.count(old))
            f.write_text(text.replace(old, new), encoding="utf-8")
        arg = _wsl_to_win if win else str
        cmd = [dotnet, "run", "--project", arg(stage / "SelfTest" / "RimMandrakeIgnition.SelfTest.csproj"), "-c", "Release",
               "--", "--cases", arg(stage / "SelfTest" / "CaseTables"), "--defs", arg(stage / "Defs"), "--only", "blast_show"]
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
        print("selftest_blast_show_pinned_limits: UNMEASURED (no dotnet SDK on this machine)")
        return 2
    fails = []
    rc, out = run_suite(dotnet, None)
    if rc != 0:
        print(out)
        print("selftest_blast_show_pinned_limits: UNMEASURED (the unplanted blast_show suite is red, rc %d)" % rc)
        return 2
    print("ok    unplanted: blast_show passes")
    for plant in PLANTS:
        pid, _, new, case = plant
        rc, out = run_suite(dotnet, plant)
        if rc == 2 and "planted line" in out:
            print("selftest_blast_show_pinned_limits: UNMEASURED (%s)" % out)
            return 2
        caught = rc != 0 and ("FAIL [%s]" % case) in out
        last = next((ln.strip() for ln in reversed(out.splitlines()) if "IGNITION_KERNELS" in ln), "(no verdict line)")
        print("%s  %s (%s): %s" % ("ok  " if caught else "FAIL", pid, new, last))
        if not caught:
            fails.append(pid)
            for ln in out.splitlines():
                if case.split("/")[1] in ln:
                    print("      " + ln.strip())
    print("selftest_blast_show_pinned_limits: %s (%d of %d planted faults caught)"
          % ("PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
