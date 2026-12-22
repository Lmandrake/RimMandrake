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

  8. Bar black: a second refuge chosen after a turn-back is watched (selftest_black_new_refuge_reassessed.py)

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


def _run(cmd: list[str], cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    """Run a step. A Windows exe from WSL goes through winbuild (a lost WSL launch of an exe is retried there); any other
    command runs plainly, so a room with its own dotnet and no repo Utils folder runs the suite: there a newer runtime may
    run the net8.0 harnesses (DOTNET_ROLL_FORWARD) and a machine without libicu runs them in invariant globalization.
    Polish lines of selftest_ignition.py (blind round 1 looks 7542cf, c5e3e0, 04c381)."""
    if cmd and str(cmd[0]).lower().endswith(".exe"):
        if str(UTILS_DIR) not in sys.path:
            sys.path.insert(0, str(UTILS_DIR))
        import winbuild  # noqa: E402
        return winbuild.run_interop_captured(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, env=env)
    env = dict(env if env is not None else os.environ)
    env.setdefault("DOTNET_ROLL_FORWARD", "Major")
    env.setdefault("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1")
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, env=env)


def _stage_root() -> Path:
    """WINBUILD_ROOT, else the repo's build stage; rmpaths is read only when the variable is unset."""
    root = os.environ.get("WINBUILD_ROOT")
    if root:
        return Path(root)
    if str(UTILS_DIR) not in sys.path:
        sys.path.insert(0, str(UTILS_DIR))
    from rmpaths import rm_str  # noqa: E402
    return Path(rm_str("build"))


def run_step(label: str, cmd: list[str], cwd: Path | None = None) -> tuple[bool, str]:
    proc = _run(cmd, cwd=cwd)
    combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    ok = proc.returncode == 0
    last_line = combined.splitlines()[-1] if combined else "(no output)"
    if ok:
        print(f"PASS [{label}]: {last_line}")
        if os.environ.get("IGNITION_SELFTEST_VERBOSE"):  # a pass's worst values, limits and case counts
            print(combined)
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


def check_allocate_surface_preserves_existing(dotnet: str, generated: Path) -> bool:
    """Fresh read of 7adb369036 (2026-12-17): AllocateSurface(n) guards every array with
    `if (arr == null || arr.Length != n)` so already-allocated arrays of length n keep their data,
    yet previously ran unguarded `-1` fill loops afterward that wiped all 15 `-1`-defaulted arrays
    back to -1 while leaving zero-defaulted arrays intact."""
    stage = None
    if dotnet.endswith(".exe"):
        stage = _stage_root()
        stage.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="ignition-alloc-", dir=stage) as tmp:
        folder = Path(tmp)
        project = folder / "AllocateSurface.csproj"
        project.write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            '<TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>',
            encoding="utf-8",
        )
        shutil.copyfile(generated, folder / generated.name)
        (folder / "Program.cs").write_text(ALLOCATE_SURFACE_PROGRAM, encoding="utf-8")
        project_arg = _wsl_to_win(project) if stage is not None else str(project)
        ok, _ = run_step("allocate_surface", [dotnet, "run", "--project", project_arg, "-c", "Release"], cwd=REPO)
        return ok


ALLOCATE_SURFACE_PROGRAM = """using System;
using System.Collections.Generic;
using System.Reflection;
using RimMandrake.Ignition;

var comp = new RM_IgnitionMapComponent();
comp.AllocateForTest(10);

var fields = typeof(RM_IgnitionMapComponent).GetFields(BindingFlags.Public | BindingFlags.Instance);
var minusNames = new HashSet<string>();
var arrayCount = 0;

foreach (var f in fields)
{
    if (!f.FieldType.IsArray) continue;
    arrayCount++;
    var arr = (Array)f.GetValue(comp);
    if (arr == null || arr.Length != 10)
        throw new Exception($"{f.Name}: expected length 10 after first AllocateSurface, got {arr?.Length}");
    if (arr is int[] ia)
    {
        if (ia[3] == -1) minusNames.Add(f.Name);
        ia[3] = 420;
    }
    else if (arr is float[] fa)
    {
        if (fa[3] == -1f) minusNames.Add(f.Name);
        fa[3] = 0.75f;
    }
    else if (arr is bool[] ba)
    {
        ba[3] = true;
    }
}

if (!minusNames.Contains("burnedTick") || !minusNames.Contains("portShare") || !minusNames.Contains("wallLitTick"))
    throw new Exception("Expected burnedTick, portShare, wallLitTick to initialize to -1 on fresh allocation.");

// Calling AllocateSurface with the same n must preserve every already-allocated array, including -1-defaulted ones.
comp.AllocateForTest(10);
foreach (var f in fields)
{
    if (!f.FieldType.IsArray) continue;
    var arr = (Array)f.GetValue(comp);
    if (arr is int[] ia && ia[3] != 420)
        throw new Exception($"{f.Name}[3] was wiped on same-size AllocateSurface(10): expected 420, got {ia[3]}");
    if (arr is float[] fa && fa[3] != 0.75f)
        throw new Exception($"{f.Name}[3] was wiped on same-size AllocateSurface(10): expected 0.75, got {fa[3]}");
    if (arr is bool[] ba && !ba[3])
        throw new Exception($"{f.Name}[3] was wiped on same-size AllocateSurface(10): expected true, got false");
}

// Calling AllocateSurface with a different n must reallocate and initialize every -1-defaulted array to -1.
comp.AllocateForTest(12);
foreach (var f in fields)
{
    if (!f.FieldType.IsArray) continue;
    var arr = (Array)f.GetValue(comp);
    if (arr == null || arr.Length != 12)
        throw new Exception($"{f.Name}: expected length 12 after resize, got {arr?.Length}");
    bool wantMinus = minusNames.Contains(f.Name);
    if (arr is int[] ia)
    {
        int want = wantMinus ? -1 : 0;
        for (int i = 0; i < 12; i++)
            if (ia[i] != want) throw new Exception($"{f.Name}[{i}] after resize: expected {want}, got {ia[i]}");
    }
    else if (arr is float[] fa)
    {
        float want = wantMinus ? -1f : 0f;
        for (int i = 0; i < 12; i++)
            if (fa[i] != want) throw new Exception($"{f.Name}[{i}] after resize: expected {want}, got {fa[i]}");
    }
    else if (arr is bool[] ba)
    {
        for (int i = 0; i < 12; i++)
            if (ba[i]) throw new Exception($"{f.Name}[{i}] after resize: expected false, got true");
    }
}

Console.WriteLine($"AllocateSurface preserves all {arrayCount} arrays ({minusNames.Count} -1-defaulted) on same-size call and resets on resize");

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        public void AllocateForTest(int n) => AllocateSurface(n);
    }
}
"""


def check_edifice_fuel_reads_stuff(dotnet: str, adapter: Path) -> bool:
    """Exercise FuelAt with wall and door definitions whose material changes their flammability."""
    stage = None
    if dotnet.endswith(".exe"):
        stage = _stage_root()
        stage.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="ignition-edifice-", dir=stage) as tmp:
        folder = Path(tmp)
        project = folder / "EdificeFuel.csproj"
        project.write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            '<TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>',
            encoding="utf-8",
        )
        for source in (adapter.parent.parent / "Kernel").glob("*.cs"):
            shutil.copyfile(source, folder / source.name)
        shutil.copyfile(adapter, folder / adapter.name)
        (folder / "Program.cs").write_text(EDIFICE_FUEL_PROGRAM, encoding="utf-8")
        project_arg = _wsl_to_win(project) if stage is not None else str(project)
        ok, _ = run_step("edifice_fuel", [dotnet, "run", "--project", project_arg, "-c", "Release"], cwd=REPO)
        return ok


EDIFICE_FUEL_PROGRAM = """using System;
using System.Collections.Generic;
using RimMandrake.Ignition;
using RimWorld;
using Verse;

var component = new RM_IgnitionMapComponent();
var adapter = new RM_GameIgnitionMap(component);
foreach (var (edifice, expected) in new (Building, FuelKind)[]
{
    (new Building { StuffedFlammability = 0f }, FuelKind.Stone),
    (new Building { StuffedFlammability = 1f }, FuelKind.Wood),
    (new Building_Door { StuffedFlammability = 0f }, FuelKind.Stone),
    (new Building_Door { StuffedFlammability = 1f }, FuelKind.Door),
})
{
    component.map.Edifice = edifice;
    var actual = adapter.FuelAt(new Cell2());
    if (actual != expected)
        throw new Exception($"{edifice.GetType().Name}, flammability {edifice.StuffedFlammability}: expected {expected}, got {actual}");
}
Console.WriteLine("stone and flammable walls and doors classified by their material");

namespace Verse
{
    public enum FillCategory { Full }
    public class PlantProperties { public bool IsTree, Sowable; public string harvestTag; public (float min, float max) visualSizeRange; }
    public class ThingDef { public float BaseFlammability = 1f; public FillCategory Fillage; public PlantProperties plant; }
    public class Thing { public ThingDef def = new ThingDef(); }
    public class Building : Thing { public float StuffedFlammability; }
    public class Plant : Thing { public float Growth; }
    public class TerrainDef { public bool IsWater; }
    public class WeatherManager { public float RainRate, SnowRate; }
    public class Map { public WeatherManager weatherManager = new WeatherManager(); public Building Edifice; }
    public struct IntVec3
    {
        public TerrainDef GetTerrain(Map map) => null;
        public Building GetEdifice(Map map) => map.Edifice;
        public Plant GetPlant(Map map) => null;
        public List<Thing> GetThingList(Map map) => new List<Thing>();
    }
}

namespace RimWorld
{
    public class Building_Door : Building { public bool Open; }
    public static class StatDefOf { public static readonly object Flammability = new object(); }
    public static class ThingDefOf { public static readonly ThingDef Filth_FireFoam = new ThingDef(); }
    public static class Stats
    {
        public static float GetStatValue(this Building edifice, object stat) => edifice.StuffedFlammability;
    }
}

namespace RimMandrake.Ignition
{
    public static class RM_IgnitionSettings { public static bool fireKindsBehaviourEnabled = true; }
    public class RM_IgnitionMapComponent
    {
        public Map map = new Map();
        public int Width => 1;
        public int Height => 1;
        public int[] burnedTick = { -1 };
        public double[] wetness = { 0.0 };
        public const double WetFuelThreshold = 0.5;
        public int Idx(int x, int y) => 0;
        public static IntVec3 IV(Cell2 cell) => new IntVec3();
        public bool FuelSpent(int index) => false;
        public bool IsFloatingSpill(int index) => false;
        public bool IsDeclaredSubmerged(int index) => false;
        public bool HasDeclaredGroundFuel(int index) => false;
        public void MarkBurned(int index) { }
        public RM_FireKind SpillKindAt(IntVec3 cell) => RM_FireKind.None;
        internal FuelProfile FrontProfile(IntVec3 cell, FuelKind fuel, FuelProfile today) => today;
    }
}
"""


def _wsl_to_win(path: Path) -> str:
    p = str(path.resolve())
    if p.startswith("/mnt/") and len(p) > 6 and p[6] == "/":
        windows_tail = p[7:].replace("/", "\\")
        return f"{p[5].upper()}:\\{windows_tail}"
    return p


def _run_csharp_harness_staged(dotnet: str, only: str | None, stage: Path) -> tuple[bool, str]:
    """The C# kernel harness built and run by Windows dotnet.exe from `stage`, a folder of this run's own."""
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
    # the shipped Defs, staged beside the harness for the cases that read a shipped def (soot/pawn_soot_harms_nobody)
    shutil.rmtree(stage / "Defs", ignore_errors=True)
    shutil.copytree(HERE / "Defs", stage / "Defs")
    # and the shipped Patches beside them (fire_sense/shipped_defs_and_thinktree_wiring reads the step-away patch there)
    shutil.rmtree(stage / "Patches", ignore_errors=True)
    shutil.copytree(HERE / "Patches", stage / "Patches")
    cmd = [dotnet, "run", "--project", csproj, "-c", "Release", "--", "--cases", cases_arg,
           "--defs", _wsl_to_win(stage / "Defs")]
    if only:
        cmd += ["--only", only]
    return run_step(f"csharp_kernels:{only}" if only else "csharp_kernels", cmd, cwd=REPO)


def _run_csharp_harness(dotnet: str, only: str | None) -> tuple[bool, str]:
    extra = ["--cases", str(CASE_TABLES_DIR)]
    if only:
        extra += ["--only", only]

    if dotnet.endswith(".exe"):
        # WSL/Archmagi Windows-native dotnet.exe: stage into a folder of this run's own under WINBUILD_ROOT. One fixed
        # IgnitionSelfTest folder let two runs on one machine (two clones, or red-seen beside a certificate) build into the
        # same bin/obj: 2026-12-13 on SteveDesktop one of two concurrent `--only fire_start_mark` runs failed CS2012 and
        # another MSB3027 (the other run's exe held bin), and either could compile the other clone's staged sources.
        root = _stage_root()
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="IgnitionSelfTest-", dir=root, ignore_cleanup_errors=True) as tmp:
            return _run_csharp_harness_staged(dotnet, only, Path(tmp))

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
    ] + extra + ["--defs", str(HERE / "Defs")]
    return run_step(f"csharp_kernels:{only}" if only else "csharp_kernels", cmd, cwd=REPO)


def check_game_smoke(dotnet: str, only: str | None = None) -> bool:
    """Exercise game initialization, save records and section meshes with stand-ins for Verse and Unity."""
    stage = None
    if dotnet.endswith(".exe"):
        stage = _stage_root()
        stage.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="ignition-smoke-", dir=stage) as tmp:
        folder = Path(tmp)
        project = folder / "GameSmoke.csproj"
        project.write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            '<TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>',
            encoding="utf-8",
        )
        for source in (HERE / "Source" / "Kernel").glob("*.cs"):
            shutil.copyfile(source, folder / source.name)
        game = HERE / "Source" / "Game"
        for name in ("SmokePaint.cs", "SmokeReadout.cs", "RM_IgnitionMapComponent.cs", "AshCover.cs"):
            shutil.copyfile(game / name, folder / name)
        program = (HERE / "Source" / "SelfTest" / "GameSmokeChecks.cs.txt").read_text(encoding="utf-8")
        for declared in ("public class TickManager", "public static class Scribe_Values", "static class RM_DunesAdapter"):   # GAME_SMOKE_STUBS adds to these
            if program.count(declared) != 1:
                raise ValueError(f"GameSmokeChecks.cs.txt does not declare {declared!r} once")
            program = program.replace(declared, declared.replace("class", "partial class"))
        (folder / "Program.cs").write_text(program, encoding="utf-8")
        (folder / "GameSmokeStubs.cs").write_text(GAME_SMOKE_STUBS, encoding="utf-8")
        shutil.copyfile(HERE / "Source" / "SelfTest" / "SmokeReadoutChecks.cs.txt", folder / "SmokeReadoutChecks.cs")
        air = (game / "Air.cs").read_text(encoding="utf-8")
        # The room and plume samplers have their own tests. Compile the actual save and load wiring here.
        methods = []
        for signature in ("internal void RebuildAirFieldsAfterLoad()", "private void ExposeAir()", "private void RebuildBlockSum()",
                          "private bool ClearBetween(", "internal void FinishAirWrite()"):
            start = air.index(signature)
            methods.append(air[start:air.index("\n        }", start) + len("\n        }")])
        (folder / "AirLoad.cs").write_text(
            "using System; using System.Collections.Generic; using Verse; namespace RimMandrake.Ignition {"
            "public partial class RM_IgnitionMapComponent {\n" + "\n".join(methods) + "\n}}",
            encoding="utf-8",
        )
        wind = (game / "Wind.cs").read_text(encoding="utf-8")
        methods = []
        for signature in ("private void InitWind()", "private void RegisterBiomeWind()",
                          "public void RegisterPrevailingBearing(", "private void ExposeWind()"):
            start = wind.index(signature)
            methods.append(wind[start:wind.index("\n        }", start) + len("\n        }")])
        start = wind.index("public class RM_IgnitionBiomeWind")
        extension = wind[start:wind.index("\n    }", start) + len("\n    }")]
        (folder / "WindLoad.cs").write_text(
            "using Verse; namespace RimMandrake.Ignition {\n" + extension
            + "\npublic partial class RM_IgnitionMapComponent {\n" + "\n".join(methods) + "\n}}",
            encoding="utf-8",
        )
        soot = (game / "Soot.cs").read_text(encoding="utf-8")
        start = soot.index("        private void LaySoot(")
        end = soot.index("        private static void SootPawn(", start)
        (folder / "LaySoot.cs").write_text(
            "using System.Collections.Generic; using Verse; namespace RimMandrake.Ignition {"
            "public partial class RM_IgnitionMapComponent {\n" + soot[start:end] + "}}",
            encoding="utf-8",
        )
        shutil.copyfile(HERE / "Source" / "SelfTest" / "SootReachChecks.cs.txt", folder / "SootReachChecks.cs")
        patches = (game / "Patches.cs").read_text(encoding="utf-8")
        patch_classes = []
        for cls in ("Patch_Plant_Print_AshHides", "Patch_Thing_Print_AshCoverHidesClumps"):
            start = patches.index("public static class " + cls)
            end = patches.index("\n    }", start) + len("\n    }")
            patch_classes.append(patches[start:end])
        (folder / "AshClumpPrint.cs").write_text(
            "using RimWorld; using Verse; namespace RimMandrake.Ignition {\n" + "\n".join(patch_classes) + "\n}",
            encoding="utf-8",
        )
        ash = (game / "HeatAshSky.cs").read_text(encoding="utf-8")
        # ShowAsh, the surface reads and the world edge of RM_AshShow (AshShowWorld): the shipped game side of the drawn ash
        start = ash.index("        private void ShowAsh(int t)")
        end = ash.index("        private void ExposeAsh()", start)
        cleared = ash.index("        public void OnAshCleared(IntVec3 c)")
        cleared_end = ash.index("\n        }", cleared) + len("\n        }")
        (folder / "ShowAsh.cs").write_text(
            "using System; using System.Collections.Generic; using RimWorld; using UnityEngine; using Verse; namespace RimMandrake.Ignition {"
            "public partial class RM_IgnitionMapComponent {\n" + ash[start:end] + ash[cleared:cleared_end] + "\n}}",
            encoding="utf-8",
        )
        start = soot.index("    public class RM_PawnSootDrawer")
        end = soot.index("\n    }", start) + len("\n    }")
        (folder / "PawnSootDrawer.cs").write_text(
            "using System.Collections.Generic; using RimWorld; using UnityEngine; using Verse;"
            "namespace RimMandrake.Ignition {\n" + soot[start:end] + "\n}",
            encoding="utf-8",
        )
        # 0.2.0: a grown plant hides only under RM_AshKernel.GrownHideFactor (6) times its show-through depth, so the grass
        # of ash_filth, hidden under 0.3 of ash and standing at 0.1, needs one of 0.04 (it was 0.2).
        visual = (HERE / "Source" / "SelfTest" / "GameVisualChecks.cs.txt").read_text(encoding="utf-8")
        old = "grassPlant.def.hideAtSnowOrSandDepth = 0.2f;"
        if visual.count(old) != 1:
            raise ValueError(f"GameVisualChecks.cs.txt does not hold {old!r} once")
        (folder / "GameVisualChecks.cs").write_text(visual.replace(old, old.replace("0.2f", "0.04f")), encoding="utf-8")
        project_arg = _wsl_to_win(project) if stage is not None else str(project)
        checks = (only,) if only else ("ember_draw_tick", "load_biome", "section", "room", "paused", "hover_wisp", "hover_patch", "soot_reach", "ash_filth", "tar_flow", "pawn_soot_overlay")
        results = []
        for check in checks:
            ok, _ = run_step(f"game_smoke:{check}", [dotnet, "run", "--project", project_arg,
                                                    "-c", "Release", "--", check], cwd=REPO)
            results.append(ok)
        return all(results)


# What 0.2.0's compiled sources ask of the game beside GameSmokeChecks.cs.txt: the dev timer (off), the clock, and the
# state of the methods taken from Air.cs, Wind.cs and HeatAshSky.cs.
GAME_SMOKE_STUBS = """using System;
using Verse;

namespace RimMandrake.Ignition
{
    static class RM_IgnitionProf   // Game/Prof.cs: a Harmony timer, off in play
    {
        public static bool On, NoFix;
        public static long Stamp() => 0;
        public static long Mem() => 0;
        public static void Add(int part, long since) { }
        public static long AddNamed(string name, long since) => 0;
        public static void NoteFrame() { }
        public static void NoteMem() { }
    }
    static partial class RM_DunesAdapter { public static void RegisterAshField() { } }
    public partial class RM_IgnitionMapComponent
    {
        private int[] blockSum;
        private int airApplyTick = -1;   // no write is ever pending: WriteAirFields is a stand-in that lands at once
        private System.Threading.Tasks.Task airSumTask = null;
        private void SumAir() { }
        private void ApplyAirWrite() { }
        private int frontCellCount = 0;
        private bool windDialActive;
        private double windDialStrength, windDialBearing;
        private void TickViolentLook(int t) { }
        internal bool AshHolds(int x, int z) => InBounds(x, z);   // the smoke map is open ground
    }
}

namespace Verse
{
    public static partial class Scribe_Values { public static void Look<T>(ref T value, string label, T unset) { } }
    public enum TimeSpeed { Paused, Normal, Fast, Superfast, Ultrafast }
    public partial class TickManager
    {
        public bool Paused => false;
        public TimeSpeed CurTimeSpeed => TimeSpeed.Normal;
    }
}

namespace UnityEngine
{
    public static class Time { public static float realtimeSinceStartup => 0f; }
}
"""


def check_ash_depth_provider(dotnet: str, adapter: Path) -> tuple[bool, str]:
    """Compile the game adapter with stand-ins for Verse and the Moving Dunes service. It also reads the adapter's burial
    eligibility: plan.md §Scope "Keep the existing sand eligibility rules. Ash buries eligible loose, exposed supplies", so
    RM_DunesAdapter.IsCandidate answers with Moving Dunes' own DuneBurialUtility.IsBurialCandidate (its home-area, storage,
    forbidden and reserved exemptions), and ash is unavailable without it. Run the real BuryAt and PlaceAshMound together because
    a no-op placement lets burial succeed while leaving the player with no visible mound (locked ash bar)."""
    stage = None
    if dotnet.endswith(".exe"):
        stage = _stage_root()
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
        for source in (adapter.parent.parent / "Kernel").glob("*.cs"):
            shutil.copyfile(source, folder / source.name)
        methods = []
        for name, signature in (("Jobs.cs", "public float SweepAsh(IntVec3 c)"),
                                ("HeatAshSky.cs", "public void OnAshCleared(IntVec3 c)"),
                                ("HeatAshSky.cs", "private void BuryAt(IntVec3 c)"),
                                ("HeatAshSky.cs", "public void SetAshDepth(IntVec3 c, float depth)"),
                                ("HeatAshSky.cs", "public float AshTotalDepth()"),
                                ("AshMound.cs", "public const string AshMoundDefName"),
                                ("AshMound.cs", "private static ThingDef AshMoundDef"),
                                ("AshMound.cs", "private void PlaceAshMound(IntVec3 c)")):
            source = adapter.with_name(name).read_text(encoding="utf-8")
            start = source.index(signature)
            end = source.index("\n", start) if " const " in signature else source.index("\n        }", start) + len("\n        }")
            methods.append(source[start:end])
        jobs = adapter.with_name("Jobs.cs").read_text(encoding="utf-8")
        start = jobs.index("public class JobDriver_RM_SweepAsh :")
        driver = jobs[start:jobs.index("\n    }", start) + len("\n    }")]
        (folder / "SweepAsh.cs").write_text(
            "using System.Collections.Generic; using Verse; namespace RimMandrake.Ignition { public partial class RM_IgnitionMapComponent {\n"
            + "\n".join(methods) + "\n}\n" + driver + "\n}",
            encoding="utf-8",
        )
        (folder / "Program.cs").write_text("""using System;
using System.Collections.Generic;
using RimMandrake.Ignition;
using RimMandrake.MovingDunes;
using Verse;

var map = new Map();
var cell = new IntVec3(1);
RM_DunesAdapter.RegisterAsh();
Console.WriteLine($"covered={DuneBurialUtility.Depth(map, cell):R}");
var stack = new Thing { DunesEligible = true };
map.Loose = stack;
RM_IgnitionMapComponent.Of(map).BuryForTest(cell);
Console.WriteLine($"buried={map.AshCache != null && map.Loose == null}");
Console.WriteLine($"mound={cell.GetFirstThing(map, DefDatabase<ThingDef>.GetNamedSilentFail("RM_AshMound")) != null}");
new JobDriver_RM_SweepAsh().FinishWork(RM_IgnitionMapComponent.Of(map), cell);
Console.WriteLine($"cleared={DuneBurialUtility.Depth(map, cell):R}");
Console.WriteLine($"eligible={RM_DunesAdapter.IsCandidate(new Thing { DunesEligible = true }, map)}");
Console.WriteLine($"exempt={RM_DunesAdapter.IsCandidate(new Thing { DunesEligible = false }, map)}");

Console.WriteLine($"recovered={map.AshCache == null && ReferenceEquals(map.Loose, stack)}");

namespace Verse
{
    public record struct IntVec3(int x)
    {
        public int z => 0;
        public bool InBounds(Map map) => true;
        public List<Thing> GetThingList(Map map) => map.Loose == null ? new List<Thing>() : new List<Thing> { map.Loose };
        public Thing GetFirstThing(Map map, ThingDef def) =>
            this == map.MoundCell && map.Mound?.def == def ? map.Mound : null;
    }
    public class Map
    {
        public Thing Mound;
        public IntVec3 MoundCell, CacheCell;
        public readonly RoofGrid roofGrid = new();
        public readonly ReservationManager reservationManager = new();
        public readonly float[] AshDepth = { 0f, 1.5f };
        public Thing AshCache;
        public Thing Loose;
    }
    public class RoofGrid { public bool Roofed(IntVec3 cell) => false; }
    public class ReservationManager { public bool IsReservedByAnyoneOf(Thing thing, Faction faction) => false; }
    public class Faction { public static readonly Faction OfPlayer = new(); }
    public enum ThingCategory { Item }
    public class ThingDef
    {
        public ThingCategory category = ThingCategory.Item;
        public bool EverHaulable = true;
        public bool destroyOnDrop = false;
    }
    public static class DefDatabase<T>
    {
        private static readonly ThingDef Mound = new();
        public static ThingDef GetNamedSilentFail(string name) => name == "RM_AshMound" ? Mound : null;
    }
    public class Thing
    {
        public ThingDef def = new();
        public bool Spawned = true;
        public bool DunesEligible;
    }
    public static class ThingMaker { public static Thing MakeThing(ThingDef def) => new Thing { def = def }; }
    public static class GenSpawn
    {
        public static void Spawn(Thing thing, IntVec3 cell, Map map)
        {
            map.Mound = thing;
            map.MoundCell = cell;
        }
    }
    public static class Log
    {
        public static void Warning(string text) { }
        public static void Message(string text) { }
        public static void ErrorOnce(string text, int key) { }
    }
    public static class Find { public static readonly TickManager TickManager = new TickManager(); }
    public class TickManager { public int TicksGame => 0; }
    public static class GenTypes
    {
        public static Type GetTypeInAnyAssembly(string name) => typeof(GenTypes).Assembly.GetType(name);
    }
}

namespace UnityEngine
{
    public record struct Vector3(float x, float y, float z) { public static Vector3 zero => default; }
}

namespace RimMandrake.Ignition
{
    public enum PathEndMode { OnCell }
    public abstract class JobDriver_RM_CellWork
    {
        protected abstract int WorkTicks { get; }
        protected abstract PathEndMode EndMode { get; }
        protected abstract void Act(RM_IgnitionMapComponent component, IntVec3 cell);
        public void FinishWork(RM_IgnitionMapComponent component, IntVec3 cell) => Act(component, cell);
    }

    public partial class RM_IgnitionMapComponent
    {
        private readonly Map map;
        private RM_IgnitionMapComponent(Map map) { this.map = map; }
        public static RM_IgnitionMapComponent Of(Map map) => new RM_IgnitionMapComponent(map);
        private RM_AshKernel ash;
        private float[] ashDepth => map.AshDepth;
        private void InitAsh() => ash = new RM_AshKernel(2, 1);
        private int Idx(IntVec3 cell) => cell.x;
        internal RM_IgnitionSettingsData S = new RM_IgnitionSettingsData();
        public WindSample WeatherWind = default;
        private readonly HashSet<int> ashPendingBury = new HashSet<int>(), ashPendingReveal = new HashSet<int>();
        // OnAshCleared shows the swept cell through the drawn-ash book (Kernel/RM_AshShow.cs); this check reads the burial
        private readonly RM_AshShow ashShow = new RM_AshShow(2, 0.03);
        private readonly int[] ashPathCost = new int[2];
        private readonly bool[] ashHidesPlant = new bool[2];
        private readonly IAshShowWorld ashShowWorld = new NoWorld();
        private sealed class NoWorld : IAshShowWorld
        {
            public int FilthAt(int i) => 0;
            public bool MakeFilth(int i) => false;
            public void SetFilthThickness(int i, int k) { }
            public void RemoveFilth(int i) { }
            public bool SootShows(int i) => false;
            public int PathCost(float depth) => 0;
            public void PathCostChanged(int i) { }
            public bool ReadPlant(int i, out double hideDepth, out bool tree, out double growth, out bool sown)
            { hideDepth = 0; tree = false; growth = 0; sown = false; return false; }
            public void HideChanged(int i) { }
            public void CoverChanged(int i, bool clumpsFlip) { }
        }
        private static ThingDef ashMoundDef;
        private static bool ashMoundDefLooked;
        public void BuryForTest(IntVec3 cell) => BuryAt(cell);
        private void ClearGoneAshMounds() { }   // Game/AshMound.cs: the mound goes with its opened cache
        private void FlushAshCover() { }        // Game/AshCover.cs: the cover redraw marks sections only
        public float AshDepthAt(IntVec3 cell) => ashDepth[Idx(cell)];
    }
}

namespace RimMandrake.MovingDunes
{
    public class BuriedCache(Map map, Thing stack) : Thing
    {
        public void Reveal()
        {
            map.Loose = stack;
            map.AshCache = null;
        }
    }

    public static class DuneBurialUtility
    {
        public static Func<Map, IntVec3, float> Depth;
        public static void RegisterDepthProvider(string id, Func<Map, IntVec3, float> depth, float revealDepth)
        {
            Depth = depth;
        }
        public static Thing BuryThingsAt(IntVec3 cell, Map map, IEnumerable<Thing> things, float depth) => null;
        public static Thing BuryThingsAt(IntVec3 cell, Map map, IEnumerable<Thing> things, float depth, string provider)
        {
            if (provider != RM_DunesAdapter.AshProvider) return null;
            foreach (Thing stack in things)
            {
                map.CacheCell = cell;
                map.Loose = null;
                return map.AshCache = new BuriedCache(map, stack);
            }
            return null;
        }
        public static Thing CacheAt(IntVec3 cell, Map map, string provider) =>
            provider == RM_DunesAdapter.AshProvider && cell == map.CacheCell ? map.AshCache : null;
        // the sand eligibility rules (MovingDunes/Source/DuneBurialUtility.cs): this stand-in answers the thing's own mark
        public static bool IsBurialCandidate(Thing t, Map map, float minMarketValue) => t.DunesEligible;
    }
}
""", encoding="utf-8")
        project_arg = _wsl_to_win(project) if stage is not None else str(project)
        proc = _run([dotnet, "run", "--project", project_arg, "-c", "Release"], cwd=REPO,
                    env={**os.environ, "DOTNET_CLI_UI_LANGUAGE": "en-US", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"})
        readings = [line for line in proc.stdout.splitlines()
                    if line.startswith(("covered=", "cleared=", "eligible=", "exempt=", "recovered=", "buried=", "mound="))]
        want = ["covered=1.5", "buried=True", "mound=True", "cleared=0", "eligible=True", "exempt=False", "recovered=True"]
        ok = proc.returncode == 0 and readings == want
        print(f"{'PASS' if ok else 'FAIL'} [ash_depth_provider]: expected {' '.join(want)}, got {readings}")
        if proc.returncode:
            print(proc.stdout + proc.stderr)
        return ok, proc.stdout + proc.stderr


def check_black_new_refuge_reassessed() -> bool:
    """bar black: a pawn turned back from a refuge that went unsafe and sent at once to a second refuge has that second
    refuge watched too. selftest_black_new_refuge_reassessed.py compiles the shipped ReassessFlees and NoteRefuge (red when
    ReassessFlees drops the new refuge after ending the flee); it is run here so the registered kernel check decides it.
    Its exit 2 (no dotnet, or the probe did not build) is UNMEASURED, a failure here, never a pass."""
    ok, _ = run_step("black_new_refuge_reassessed", [sys.executable, str(HERE / "selftest_black_new_refuge_reassessed.py")], cwd=REPO)
    return ok


def check_staged_pall_matches_sky_test() -> bool:
    """sc_red_sun's staged pall (RM_IgnitionFixture_PallScript in make_fixture_defs.py) is the pall that SkyTests reads
    through the real plume and sky kernels (PallSide and the full emission schedule): the offline case that shows the pall
    reads warm stands for the live scene only while the two agree."""
    import re
    sys.path.insert(0, str(HERE))
    import make_fixture_defs as MF  # noqa: E402
    fx = MF.F.get("RM_IgnitionFixture_PallScript")
    cs = (HERE / "Source" / "SelfTest" / "SkyTests.cs").read_text(encoding="utf-8")
    side = re.search(r"const int PallSide = (\d+);", cs)
    amt = re.search(r"const double PallLowAmount = ([\d.]+), PallHighAmount = ([\d.]+);", cs)
    bounds = re.search(r"const int PallLowStart = (\d+), PallHighStart = (\d+), PallEnd = (\d+);", cs)
    if fx is None or not side or not amt or not bounds:
        print("UNMEASURED [staged_pall_matches_sky_test]: the fixture or the SkyTests constants were not found")
        return False
    low_start, high_start, end = map(int, bounds.groups())
    low, high = map(float, amt.groups())
    schedule = [(0, low_start, 0.0), (low_start, high_start, low), (high_start, end, high), (end, -1, 0.0)]
    want = (int(side.group(1)), int(side.group(1)), "Overhead", schedule)
    got = (fx.get("w"), fx.get("h"), fx.get("layer"), fx.get("schedule"))
    ok = got == want
    print("%s [staged_pall_matches_sky_test]: fixture (w, h, layer, schedule) %s, SkyTests %s" % (
        "PASS" if ok else "FAIL", got, want))
    return ok


def check_ash_burial_keeps_sand_eligibility(src: Path) -> bool:
    """plan.md §Scope: "Keep the existing sand eligibility rules. Ash buries eligible loose, exposed supplies". The game
    side's BuryAt builds only against the game, so this is a source read: every thing that ash buries passes
    RM_DunesAdapter.IsCandidate (Moving Dunes' home-area, storage, forbidden and reserved exemptions; compiled and exercised
    in ash_depth_provider). Fresh read of 0187fe656ed (2026-12-04): BuryAt had dropped it, so ash buried the colony's
    stockpiles in its home area."""
    text = src.read_text(encoding="utf-8")
    head = "private void BuryAt(IntVec3 c)"
    if head not in text:
        print("UNMEASURED [ash_keeps_sand_eligibility]: BuryAt not found in " + str(src))
        return False
    body = text[text.index(head):]
    body = body[:body.index("\n        }\n")]
    code = "\n".join(line.split("//")[0] for line in body.splitlines())
    if "RM_DunesAdapter.IsCandidate(" not in code:
        print("FAIL [ash_keeps_sand_eligibility]: BuryAt buries without Moving Dunes' eligibility (RM_DunesAdapter.IsCandidate)")
        return False
    print("PASS [ash_keeps_sand_eligibility]: BuryAt buries only what Moving Dunes' eligibility allows")
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", help="run one C# kernel suite or the game_smoke checks")
    args = ap.parse_args(argv)

    dotnet = find_dotnet()
    if dotnet is None:
        print("UNMEASURED: dotnet SDK not found on this machine; cannot run pure-C# kernel harness")
        return 1

    if args.only == "black_refuge":
        return 0 if check_black_new_refuge_reassessed() else 1

    if args.only == "allocate_surface":
        return 0 if check_allocate_surface_preserves_existing(
            dotnet, HERE / "Source" / "Game" / "Generated" / "RM_SurfaceFields.g.cs"
        ) else 1

    if args.only == "game_smoke":
        return 0 if check_game_smoke(dotnet) else 1

    if args.only in ("ember_draw_tick", "load_biome", "hover_wisp", "hover_patch", "soot_reach", "ash_filth", "tar_flow", "pawn_soot_overlay"):
        return 0 if check_game_smoke(dotnet, args.only) else 1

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
    results.append(("game_smoke", check_game_smoke(dotnet)))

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

    ok_fuel = check_edifice_fuel_reads_stuff(dotnet, HERE / "Source" / "Game" / "RM_GameIgnitionMap.cs")
    results.append(("edifice_fuel", ok_fuel))

    ok_ash, _ = check_ash_depth_provider(dotnet, HERE / "Source" / "Game" / "DunesAdapter.cs")
    results.append(("ash_depth_provider", ok_ash))
    results.append(("ash_keeps_sand_eligibility", check_ash_burial_keeps_sand_eligibility(HERE / "Source" / "Game" / "HeatAshSky.cs")))

    results.append(("black_new_refuge_reassessed", check_black_new_refuge_reassessed()))

    results.append(("staged_pall_matches_sky_test", check_staged_pall_matches_sky_test()))

    # 7. the game-side build keeps the runtime surface: every promised name present, generated files current
    ok_s, _ = run_step("surface", [sys.executable, str(HERE / "selftest_ignition_surface.py")], cwd=REPO)
    ok_f, _ = run_step("surface_fields_current", [sys.executable, str(HERE / "make_surface_fields.py"), "--check"], cwd=REPO)
    ok_x, _ = run_step("fixture_defs_current", [sys.executable, str(HERE / "make_fixture_defs.py"), "--check"], cwd=REPO)
    ok_a = check_allocate_surface_preserves_existing(dotnet, HERE / "Source" / "Game" / "Generated" / "RM_SurfaceFields.g.cs")
    results.append(("surface", ok_s and ok_f and ok_x and ok_a))

    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    verdict = "PASS" if passed == total else "FAIL"
    print(f"IGNITION_SELFTEST: {verdict} ({passed}/{total} checks passed)")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
