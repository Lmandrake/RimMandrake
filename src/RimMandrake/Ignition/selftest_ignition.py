#!/usr/bin/env python3
"""Offline selftest for RimMandrake: Ignition (`T_KERNEL_AND_CENSUS` in test_table.json).

Runs all offline proofs without RimWorld/Verse:
  1. Case table freshness against kept Python simulator (`generate_case_tables.py --check`)
  2. Kept Python simulator unit suite (`design/specs/2026-12-01-ignition-engine-proof/sim`)
  3. Pure C# kernel test harness (`Source/SelfTest/RimMandrakeIgnition.SelfTest.csproj` on net8.0)
  4. First functional script offline checks (`validation.py` STATIC + `--mock`)
  5. Three-tier naming lint check on `src/RimMandrake/Ignition` (`naming_lint.py`)
  6. Moving Dunes adapter depth callback (covered and cleared cells)
  7. Runtime surface: every promised name in the game-side source and defs (`selftest_ignition_surface.py`), generated
     field and fixture files current (`make_surface_fields.py --check`, `make_fixture_defs.py --check`)

Usage:
  python3 src/RimMandrake/Ignition/selftest_ignition.py
  python3 src/RimMandrake/Ignition/selftest_ignition.py --only wind
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SIM_DIR = REPO / "design" / "specs" / "2026-12-01-ignition-engine-proof" / "sim"
SELFTEST_CSPROJ = HERE / "Source" / "SelfTest" / "RimMandrakeIgnition.SelfTest.csproj"
CASE_TABLES_DIR = HERE / "Source" / "SelfTest" / "CaseTables"
UTILS_DIR = REPO / "src" / "RimMandrake" / "Utils"


def find_dotnet() -> str | None:
    for candidate in (
        shutil.which("dotnet"),
        "/opt/homebrew/bin/dotnet",
        "/usr/local/bin/dotnet",
        "/mnt/c/Users/Mandrake/.dotnet/dotnet.exe",
        "/mnt/c/Program Files/dotnet/dotnet.exe",
    ):
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


def run_step(label: str, cmd: list[str], cwd: Path | None = None) -> tuple[bool, str]:
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    ok = proc.returncode == 0
    last_line = combined.splitlines()[-1] if combined else "(no output)"
    if ok:
        print(f"PASS [{label}]: {last_line}")
    else:
        print(f"FAIL [{label}] (rc={proc.returncode}):")
        print(combined)
    return ok, combined


def check_naming_lint() -> bool:
    if str(UTILS_DIR) not in sys.path:
        sys.path.insert(0, str(UTILS_DIR))
    import naming_lint  # noqa: E402

    tiers, sanctioned = naming_lint.load_map()
    tier = naming_lint.resolve_tier(HERE, tiers)
    violations = naming_lint.lint_mod(HERE, tier, sanctioned)
    if violations:
        print(f"FAIL [naming_lint]: {len(violations)} violation(s) on {HERE.relative_to(REPO)} [{tier}]")
        for kind, msg in violations:
            print(f"  {kind:10s} {msg}")
        return False
    print(f"PASS [naming_lint]: 0 violations on {HERE.relative_to(REPO)} [{tier}]")
    return True


def check_edifice_fuel_reads_stuff() -> bool:
    """The front classes a wall or door as fuel by its STUFFED flammability. ThingDef.BaseFlammability is read with no stuff
    (Verse/ThingDef.cs), so a granite or plasteel wall (stuff factor 0) read 1.0 and the front relit fires inside stone
    walls forever (live pass 2, 2026-12-03: dn_steady_works granite wall cells relit about 40 times each; pass 1 dn_fire_edge's
    granite pen 39-80 times). The Game adapter builds only against the game, so this is a source read of FuelAt."""
    src = HERE / "Source" / "Game" / "RM_GameIgnitionMap.cs"
    text = src.read_text(encoding="utf-8")
    if "public FuelKind FuelAt(" not in text:
        print("UNMEASURED [edifice_fuel]: FuelAt not found in " + str(src.relative_to(REPO)))
        return False
    body = text[text.index("public FuelKind FuelAt("):]
    body = body[:body.index("\n        }\n")]
    code = [line.split("//")[0] for line in body.splitlines()]
    bad = [line.strip() for line in code if "ed.def.BaseFlammability" in line]
    stuffed = any("ed.GetStatValue(StatDefOf.Flammability)" in line for line in code)
    if bad or not stuffed:
        print("FAIL [edifice_fuel]: FuelAt reads the unstuffed flammability of an edifice: " + "; ".join(bad or ["no stuffed read"]))
        return False
    print("PASS [edifice_fuel]: FuelAt reads an edifice's stuffed flammability")
    return True


def _wsl_to_win(path: Path) -> str:
    p = str(path.resolve())
    if p.startswith("/mnt/") and len(p) > 6 and p[6] == "/":
        return f"{p[5].upper()}:\\{p[7:].replace('/', '\\')}"
    return p


def _run_csharp_harness(dotnet: str, only: str | None) -> tuple[bool, str]:
    extra = ["--cases", str(CASE_TABLES_DIR)]
    if only:
        extra += ["--only", only]

    if dotnet.endswith(".exe"):
        # WSL/Archmagi Windows-native dotnet.exe: stage into WINBUILD_ROOT/IgnitionSelfTest
        if str(UTILS_DIR) not in sys.path:
            sys.path.insert(0, str(UTILS_DIR))
        from rmpaths import rm_str  # noqa: E402
        stage = Path(os.environ.get("WINBUILD_ROOT", rm_str("build"))) / "IgnitionSelfTest"
        for d in ("bin", "obj"):
            shutil.rmtree(stage / "SelfTest" / d, ignore_errors=True)
        (stage / "Kernel").mkdir(parents=True, exist_ok=True)
        (stage / "SelfTest" / "CaseTables").mkdir(parents=True, exist_ok=True)
        for src in (HERE / "Source" / "Kernel").glob("*.cs"):
            shutil.copy(src, stage / "Kernel" / src.name)
        for src in (HERE / "Source" / "SelfTest").glob("*"):
            if src.is_file():
                shutil.copy(src, stage / "SelfTest" / src.name)
        for src in CASE_TABLES_DIR.glob("*.json"):
            shutil.copy(src, stage / "SelfTest" / "CaseTables" / src.name)
        csproj = _wsl_to_win(stage / "SelfTest" / "RimMandrakeIgnition.SelfTest.csproj")
        cases_arg = _wsl_to_win(stage / "SelfTest" / "CaseTables")
        cmd = [dotnet, "run", "--project", csproj, "-c", "Release", "--", "--cases", cases_arg]
        if only:
            cmd += ["--only", only]
        return run_step(f"csharp_kernels:{only}" if only else "csharp_kernels", cmd, cwd=REPO)

    for d in ("bin", "obj"):
        shutil.rmtree(HERE / "Source" / "SelfTest" / d, ignore_errors=True)
    cmd = [
        dotnet,
        "run",
        "--project",
        str(SELFTEST_CSPROJ),
        "-c",
        "Release",
        "--",
    ] + extra
    return run_step(f"csharp_kernels:{only}" if only else "csharp_kernels", cmd, cwd=REPO)


def check_ash_depth_provider(dotnet: str, adapter: Path) -> tuple[bool, str]:
    """Compile the game adapter with stand-ins for Verse and the Moving Dunes service."""
    stage = None
    if dotnet.endswith(".exe"):
        sys.path.insert(0, str(UTILS_DIR))
        from rmpaths import rm_str
        stage = Path(os.environ.get("WINBUILD_ROOT", rm_str("build")))
        stage.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="ignition-ash-", dir=stage) as tmp:
        folder = Path(tmp)
        project = folder / "AshProvider.csproj"
        project.write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            '<TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>',
            encoding="utf-8",
        )
        shutil.copyfile(adapter, folder / "DunesAdapter.cs")
        (folder / "Program.cs").write_text("""using System;
using System.Collections.Generic;
using RimMandrake.Ignition;
using RimMandrake.MovingDunes;
using Verse;

var map = new Map { AshDepth = 1.5f };
var cell = new IntVec3();
RM_DunesAdapter.RegisterAsh();
Console.WriteLine($"covered={DuneBurialUtility.Depth(map, cell):R}");
map.AshDepth = 0f;
Console.WriteLine($"cleared={DuneBurialUtility.Depth(map, cell):R}");

namespace Verse
{
    public struct IntVec3 { }
    public class Map { public float AshDepth; }
    public class Thing { }
    public static class Log { public static void Warning(string text) { } }
    public static class GenTypes
    {
        public static Type GetTypeInAnyAssembly(string name) => typeof(GenTypes).Assembly.GetType(name);
    }
}

namespace RimMandrake.Ignition
{
    public static class RM_AshKernel { public const float RevealDepth = 0.125f; }
    public class RM_IgnitionMapComponent
    {
        private readonly Map map;
        private RM_IgnitionMapComponent(Map map) { this.map = map; }
        public static RM_IgnitionMapComponent Of(Map map) => new RM_IgnitionMapComponent(map);
        public float AshDepthAt(IntVec3 cell) => map.AshDepth;
    }
}

namespace RimMandrake.MovingDunes
{
    public static class DuneBurialUtility
    {
        public static Func<Map, IntVec3, float> Depth;
        public static void RegisterDepthProvider(string id, Func<Map, IntVec3, float> depth, float revealDepth)
        {
            Depth = depth;
        }
        public static Thing BuryThingsAt(IntVec3 cell, Map map, IEnumerable<Thing> things, float depth) => null;
        public static Thing BuryThingsAt(IntVec3 cell, Map map, IEnumerable<Thing> things, float depth, string provider) => null;
        public static Thing CacheAt(IntVec3 cell, Map map, string provider) => null;
    }
}
""", encoding="utf-8")
        project_arg = _wsl_to_win(project) if stage is not None else str(project)
        proc = subprocess.run(
            [dotnet, "run", "--project", project_arg, "-c", "Release"],
            cwd=REPO, capture_output=True, text=True,
            env={**os.environ, "DOTNET_CLI_UI_LANGUAGE": "en-US", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"},
        )
        readings = [line for line in proc.stdout.splitlines() if line.startswith(("covered=", "cleared="))]
        ok = proc.returncode == 0 and readings == ["covered=1.5", "cleared=0"]
        print(f"{'PASS' if ok else 'FAIL'} [ash_depth_provider]: expected covered=1.5 and cleared=0, got {readings}")
        if proc.returncode:
            print(proc.stdout + proc.stderr)
        return ok, proc.stdout + proc.stderr


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", help="run only a single C# kernel suite (wind|fire_edge|embers|plumes|rooms|contracts|settings)")
    args = ap.parse_args(argv)

    dotnet = find_dotnet()
    if dotnet is None:
        print("UNMEASURED: dotnet SDK not found on this machine; cannot run pure-C# kernel harness")
        return 1

    if args.only:
        ok, _ = _run_csharp_harness(dotnet, args.only)
        return 0 if ok else 1

    results: list[tuple[str, bool]] = []

    ok, _ = run_step(
        "case_tables",
        [sys.executable, str(HERE / "generate_case_tables.py"), "--check"],
        cwd=REPO,
    )
    results.append(("case_tables", ok))

    ok, _ = run_step(
        "python_sim",
        [sys.executable, "-m", "unittest", "discover", "-s", str(SIM_DIR), "-q"],
        cwd=REPO,
    )
    results.append(("python_sim", ok))

    ok, _ = _run_csharp_harness(dotnet, None)
    results.append(("csharp_kernels", ok))

    ok_static, _ = run_step(
        "validation_static",
        [sys.executable, str(HERE / "validation.py")],
        cwd=REPO,
    )
    ok_mock, _ = run_step(
        "validation_mock",
        [sys.executable, str(HERE / "validation.py"), "--mock"],
        cwd=REPO,
    )
    results.append(("validation_script", ok_static and ok_mock))

    ok_lint = check_naming_lint()
    results.append(("naming_lint", ok_lint))

    results.append(("edifice_fuel", check_edifice_fuel_reads_stuff()))

    ok_ash, _ = check_ash_depth_provider(dotnet, HERE / "Source" / "Game" / "DunesAdapter.cs")
    results.append(("ash_depth_provider", ok_ash))

    # 7. the game-side build keeps the runtime surface: every promised name present, generated files current
    ok_s, _ = run_step("surface", [sys.executable, str(HERE / "selftest_ignition_surface.py")], cwd=REPO)
    ok_f, _ = run_step("surface_fields_current", [sys.executable, str(HERE / "make_surface_fields.py"), "--check"], cwd=REPO)
    ok_x, _ = run_step("fixture_defs_current", [sys.executable, str(HERE / "make_fixture_defs.py"), "--check"], cwd=REPO)
    results.append(("surface", ok_s and ok_f and ok_x))

    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    verdict = "PASS" if passed == total else "FAIL"
    print(f"IGNITION_SELFTEST: {verdict} ({passed}/{total} checks passed)")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
