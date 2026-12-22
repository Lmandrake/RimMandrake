#!/usr/bin/env python3
"""selftest_campfire_plume_reads.py -- a lone lit campfire's plume shows at play zoom (bar plumes).

Bar plumes: "A player can see where smoke from fire or weather is going and tell a thin grass plume from a dense tar
bank." Judge look LOOK-Ignition-live_game-1-469e17 (sealed refusal plumes, 6b18b822c4519f97): on Steve1 at tick 2387 the
lit Campfire91110 at (6,6) under the ordinary north wind showed no plume. The capture's pixels 2 and 4 cells downwind of
it read (81,73,72) over bare ground of (70,64,65), a lift of about 10 of 255. The smoke was painted, but too faint
to see: ordinary fire smoke at a lone campfire's density painted at opacity 0.10 or less. The paint broke that into
"wisps" of 0.15, a mid grey (0.47) that over ground of luminance 0.26 stands out by 0.15 * 0.21 = 0.03.

This test runs the shipped kernel (Source/Kernel/*.cs, compiled as is into a scratch probe, so the tree is never edited)
on the smoke collected by Game/Air.cs for a fueled campfire with vanilla CompFireOverlay fireSize 1
under the scene's ordinary wind (RM_IgnitionFixture_WindScript_TurnNorth: strength 3). It paints each cell by the game's
law (RM_SmokePaint.Opacity of the ordinary-fire material, then .Wisp, as Game/SmokePaint.cs CellPaint does for a cell of
one material). It averages over 24 source positions, so the wisp hash's luck decides nothing. It reads how much each
painted cell stands out from the ground: opacity * |smoke luminance - ground luminance| in daylight.

Ground luminance 0.26 is the bare arid-shrubland soil of the judged capture (evidence/plumes_station-c287845e.png, mean
of cells (3,20), (12,24) and (14,4): about (70,64,65)). The test fails when any of these holds:
  readable     a painted cell of the plume within 3 cells downwind stands out by less than 0.07 (about 18 of 255, the
               least that shows over the soil's own pixel texture of about +-10)
  continuous   under half of the axis cells 1..3 cells downwind paint at all (a plume, not stray specks)
  thins        the mean painted opacity 6 cells downwind is not below the 2-cell mean, or nothing paints at 6 cells
  ends         the mean painted opacity 12 cells downwind is not below the 6-cell mean
Exit 0 green, 1 red, 2 could not run (no dotnet SDK, or the probe did not build).

    python3 src/RimMandrake/Ignition/selftest_campfire_plume_reads.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
KERNEL = HERE / "Source" / "Kernel"
AIR = HERE / "Source" / "Game" / "Air.cs"

GROUND_LUM = 0.26          # the judged capture's bare soil (see the docstring)
READABLE = 0.07            # least stand-out of a painted cell (about 18 of 255)
CONTINUOUS = 0.5           # least share of near axis cells that paint
WIND_STRENGTH = 3.0        # RM_IgnitionFixture_WindScript_TurnNorth, both segments
CAMPFIRE_FIRE_SIZE = 1.0   # vanilla Campfire CompProperties_FireOverlay fireSize (Data/Core Buildings_Temperature.xml)
STEPS = 40                 # air steps of steady emission before the read (the plume is steady by 20)
ORIGINS = 24

PROBE = r"""
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
namespace RimMandrake.Ignition.Probe
{
    internal static class Program
    {
        private static int Main(string[] args)
        {
            double size = double.Parse(args[0], CultureInfo.InvariantCulture);
            double strength = double.Parse(args[1], CultureInfo.InvariantCulture);
            int steps = int.Parse(args[2]), origins = int.Parse(args[3]);
            int m = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.OrdinaryFire);
            RM_SmokePaint.ColorOf(m, out double r, out double g, out double b);
            var sb = new StringBuilder();
            sb.Append("{\"lum\":").Append((0.3 * r + 0.59 * g + 0.11 * b).ToString("R", CultureInfo.InvariantCulture));
            sb.Append(",\"cells\":[");
            bool first = true;
            for (int o = 0; o < origins; o++)
            {
                int ox = 5 + 7 * (o % 6), oz = 5 + 11 * (o / 6);
                var k = new RM_PlumeKernel();
                var wind = new WindSample(strength, 0.0);
                var em = new RM_IgnitionMapComponent().CampfireEmissions(new Cell2(ox, oz), size);
                if (em.Count != 1)
                {
                    Console.WriteLine("FAIL campfire source: expected one emission from a lit campfire, got " + em.Count);
                    return 1;
                }
                if (em[0].Material != SmokeMaterialKind.OrdinaryFire)
                {
                    Console.WriteLine("FAIL campfire source: expected ordinary smoke, got " + em[0].Material);
                    return 1;
                }
                for (int s = 0; s < steps; s++) k.Step(s * IgnitionMath.AirStepTicks, wind, em);
                for (int dx = 1; dx <= 14; dx++)
                    for (int dz = -2; dz <= 2; dz++)
                    {
                        int x = ox + dx, z = oz + dz;
                        double d = k.OutdoorDensity(new Cell2(x, z));
                        double raw = RM_SmokePaint.Opacity(d, m);
                        double a = RM_SmokePaint.Wisp(raw, x, z);
                        if (!first) sb.Append(',');
                        first = false;
                        sb.Append('[').Append(o).Append(',').Append(dx).Append(',').Append(dz).Append(',')
                          .Append(d.ToString("R", CultureInfo.InvariantCulture)).Append(',')
                          .Append(raw.ToString("R", CultureInfo.InvariantCulture)).Append(',')
                          .Append(a.ToString("R", CultureInfo.InvariantCulture)).Append(']');
                    }
            }
            sb.Append("]}");
            Console.WriteLine("PROBE " + sb.ToString());
            return 0;
        }
    }
}
"""

CSPROJ = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net8.0</TargetFramework>
    <LangVersion>latest</LangVersion>
    <ImplicitUsings>disable</ImplicitUsings>
    <Nullable>disable</Nullable>
    <EnableDefaultCompileItems>false</EnableDefaultCompileItems>
  </PropertyGroup>
  <ItemGroup>
    <Compile Include="Kernel\\*.cs" />
    <Compile Include="Probe.cs" />
    <Compile Include="FireSource.cs" />
  </ItemGroup>
</Project>
"""


# Compile the shipped collector with only the game services it calls.
SOURCE_FIXTURE = r"""
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    internal class RM_IgnitionMapComponent
    {
        private readonly Listings map = new Listings();
        private RM_FireEdgeKernel fireEdge = null;
        private static Cell2 C2(Cell2 cell) => cell;
        private static int Idx(Cell2 cell) => 0;

        public List<SmokeEmission> CampfireEmissions(Cell2 cell, double size)
        {
            var building = new Thing { Position = cell };
            building.Components.Add(new CompFireOverlay { Props = new OverlayProps { fireSize = size } });
            building.Components.Add(new CompRefuelable { HasFuel = true });
            map.listerThings.Buildings.Add(building);
            var emissions = new List<SmokeEmission>();
            CollectFireEmissions(emissions);
            return emissions;
        }

        // SHIPPED_SOURCE
    }

    internal class Listings
    {
        public readonly Listings listerThings;
        public readonly List<Thing> Buildings = new List<Thing>();
        public Listings() { listerThings = this; }
        public List<Thing> ThingsOfDef(object def) => new List<Thing>();
        public List<Thing> ThingsInGroup(ThingRequestGroup group) => Buildings;
    }
    internal enum ThingRequestGroup { BuildingArtificial }
    internal static class ThingDefOf { public static readonly object Fire = new object(); }
    internal class Thing
    {
        public Cell2 Position;
        public readonly List<object> Components = new List<object>();
        public T TryGetComp<T>() where T : class => Components.Find(c => c is T) as T;
    }
    internal class Fire : Thing { public bool Spawned; public double fireSize; }
    internal static class RM_IgnitionSettings { public static bool fireKindsBehaviourEnabled = true; }
    internal static class CompRM_IgnitionFireKind { public static RM_FireKind KindOf(Fire f) => RM_FireKind.None; }
    internal class OverlayProps { public double fireSize; }
    internal class CompFireOverlay { public OverlayProps Props; }
    internal class CompRefuelable { public bool HasFuel; }
    internal class CompPowerTrader { public bool PowerOn; }
}
"""


def source_fixture(air: str) -> str:
    constant = re.search(r"^        public const double CampfireSmokePerStep[^;]*;", air, re.M)
    collector = re.search(r"^        private void CollectFireEmissions\(.*?^        }", air, re.M | re.S)
    if not constant or not collector:
        raise ValueError("CampfireSmokePerStep or CollectFireEmissions missing from Air.cs")
    return SOURCE_FIXTURE.replace("// SHIPPED_SOURCE", constant[0] + "\n" + collector[0])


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


def run_probe(dotnet: str, fixture: str) -> tuple[int, str]:
    with tempfile.TemporaryDirectory(prefix="ignition-campfire-", dir=_stage_root(dotnet)) as tmp:
        stage = Path(tmp)
        (stage / "Kernel").mkdir()
        for src in KERNEL.glob("*.cs"):
            shutil.copyfile(src, stage / "Kernel" / src.name)
        (stage / "FireSource.cs").write_text(fixture, encoding="utf-8")
        (stage / "Probe.cs").write_text(PROBE, encoding="utf-8")
        (stage / "Probe.csproj").write_text(CSPROJ, encoding="utf-8")
        arg = _wsl_to_win if dotnet.endswith(".exe") else str
        cmd = [dotnet, "run", "--project", arg(stage / "Probe.csproj"), "-c", "Release", "--",
               repr(CAMPFIRE_FIRE_SIZE), repr(WIND_STRENGTH), str(STEPS), str(ORIGINS)]
        env = {**os.environ, "DOTNET_CLI_UI_LANGUAGE": "en-US", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1",
               "DOTNET_ROLL_FORWARD": os.environ.get("DOTNET_ROLL_FORWARD", "Major"), "DOTNET_NOLOGO": "1"}
        sys.path.insert(0, str(REPO / "src" / "RimMandrake" / "Utils"))
        import winbuild  # noqa: E402   # a lost WSL launch of dotnet.exe is retried there
        proc = winbuild.run_interop_captured(cmd, cwd=str(REPO), capture_output=True, text=True, env=env, timeout=1800)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def judge(lum: float, cells: list) -> list[str]:
    """The failed criteria (empty: green); prints the readings."""
    stand = abs(lum - GROUND_LUM)
    by_dx: dict[int, list] = {}
    for _o, dx, dz, d, raw, a in cells:
        by_dx.setdefault(dx, []).append((dz, d, raw, a))

    def axis(dx):
        return [c for c in by_dx[dx] if c[0] == 0]

    def mean_alpha(dx):
        v = [c[3] for c in axis(dx)]
        return sum(v) / len(v)

    def mean_density(dx):
        v = [c[1] for c in axis(dx)]
        return sum(v) / len(v)

    near_axis = [c for dx in (1, 2, 3) for c in axis(dx)]
    painted_near = [c for dx in (1, 2, 3) for c in by_dx[dx] if c[3] > 0]
    faintest = min((c[3] for c in painted_near), default=0.0)
    share = sum(1 for c in near_axis if c[3] > 0) / len(near_axis)
    a2, a6, a12 = mean_alpha(2), mean_alpha(6), mean_alpha(12)
    print("readings: smoke luminance %.3f over ground %.2f (difference %.3f)" % (lum, GROUND_LUM, stand))
    print("readings: axis density 2/6/12 cells downwind %.4f / %.4f / %.4f" % (mean_density(2), mean_density(6), mean_density(12)))
    print("readings: axis mean painted opacity 2/6/12 cells downwind %.3f / %.3f / %.3f" % (a2, a6, a12))
    print("readings: faintest painted cell within 3 cells: opacity %.3f, stands out %.3f (least %.2f)"
          % (faintest, faintest * stand, READABLE))
    print("readings: near axis cells that paint: %.2f (least %.2f)" % (share, CONTINUOUS))
    fails = []
    if not painted_near or faintest * stand < READABLE:
        fails.append("readable: a painted cell within 3 cells downwind stands out by %.3f < %.2f" % (faintest * stand, READABLE))
    if share < CONTINUOUS:
        fails.append("continuous: %.2f of the near axis cells paint < %.2f" % (share, CONTINUOUS))
    if not (a2 > a6 > 0):
        fails.append("thins: axis mean opacity 2 cells %.3f, 6 cells %.3f (want 2 > 6 > 0)" % (a2, a6))
    if not (a12 < a6):
        fails.append("ends: axis mean opacity 12 cells %.3f not below 6 cells %.3f" % (a12, a6))
    return fails


def main() -> int:
    sys.path.insert(0, str(HERE))
    from selftest_ignition import find_dotnet  # noqa: E402
    dotnet = find_dotnet()
    if dotnet is None:
        print("selftest_campfire_plume_reads: UNMEASURED (no dotnet SDK on this machine)")
        return 2
    try:
        fixture = source_fixture(AIR.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"selftest_campfire_plume_reads: UNMEASURED ({exc})")
        return 2
    rc, out = run_probe(dotnet, fixture)
    failure = next((ln for ln in out.splitlines() if ln.startswith("FAIL campfire source:")), None)
    if rc == 1 and failure:
        print(failure)
        return 1
    line = next((ln for ln in out.splitlines() if ln.startswith("PROBE ")), None)
    if rc != 0 or line is None:
        print(out[-4000:])
        print("selftest_campfire_plume_reads: UNMEASURED (the probe did not run, rc %d)" % rc)
        return 2
    data = json.loads(line[len("PROBE "):])
    print("campfire fire size %.1f, wind strength %.1f, %d steps, %d source positions"
          % (CAMPFIRE_FIRE_SIZE, WIND_STRENGTH, STEPS, ORIGINS))
    fails = judge(data["lum"], data["cells"])
    for f in fails:
        print("FAIL  " + f)
    print("selftest_campfire_plume_reads: %s" % ("PASS" if not fails else "FAIL (%d of 4 criteria)" % len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
