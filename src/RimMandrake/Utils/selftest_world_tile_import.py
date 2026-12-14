#!/usr/bin/env python3
"""Run the production tile CSV importer offline with a one-tile grid."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

BRIDGE = Path(__file__).resolve().parent.parent / "bridgetools" / "JawaBench.BridgeTools"

# Compile the real CSV reader and endpoint. The stand-ins provide only the
# game thread, one tile, and the game APIs the endpoint needs.
STUBS = """
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using JawaBench.BridgeTools;

class MainThread { public Task<object> InvokeAsync(Func<object> run) => Task.FromResult(run()); }
class IRimBridgeContext {
    public MainThread MainThread = new MainThread();
    // the companion's main-thread door (JawaBenchMainQueue.cs), run inline
    public Task<T> OnMain<T>(Func<T> run, CancellationToken token) => Task.FromResult(run());
}
class ToolAttribute : Attribute {
    public ToolAttribute(string name) {}
    public string Description { get; set; }
    public string ResultDescription { get; set; }
}
class ToolParameterAttribute : Attribute { public string Description { get; set; } }
enum Hilliness { Flat }
class BiomeDef {}
class DefDatabase<T> where T : class { public static T GetNamedSilentFail(string name) => null; }
class SurfaceTile {
    public BiomeDef PrimaryBiome;
    public Hilliness hilliness;
    public float elevation, temperature, rainfall, swampiness, pollution;
}
class Grid { public int TilesCount = 1; }
class Find { public static object World = new object(); public static Grid WorldGrid = new Grid(); }
class Mathf {
    public static float Clamp(float x, float lo, float hi) => Math.Clamp(x, lo, hi);
    public static float Clamp01(float x) => Clamp(x, 0, 1);
}
class ImportTest {
    static readonly SurfaceTile tile = new SurfaceTile();
    static SurfaceTile SurfaceTileAt(int id, out string error) {
        error = id == 0 ? null : "Unknown tile";
        return id == 0 ? tile : null;
    }
    static object Fail(string error) => throw new Exception(error);
    static int TicksGameSafe() => 0;

    static async Task<int> Main(string[] args) {
        string csv = args[0];
        File.WriteAllText(csv, "tile,elevation\\n0,\\n");
        dynamic dry = await WorldTileImport(new IRimBridgeContext(), default, csv);
        dynamic applied = await WorldTileImport(new IRimBridgeContext(), default, csv, apply: true);
        bool blank = !dry.success && dry.wouldApply == 0 && dry.rowsWithNothingWritten == 1
                  && !applied.success && applied.applied == 0 && applied.rowsWithNothingWritten == 1;
        Console.WriteLine($"{(blank ? "PASS" : "FAIL")} blank row: dry success={dry.success}, wouldApply={dry.wouldApply}, rowsWithNothingWritten={dry.rowsWithNothingWritten}");

        File.WriteAllText(csv, "tile,elevation,rainfall\\n0,12,nan\\n");
        dry = await WorldTileImport(new IRimBridgeContext(), default, csv);
        bool dryDidNotWrite = tile.elevation == 0;
        applied = await WorldTileImport(new IRimBridgeContext(), default, csv, apply: true);
        bool mixed = dryDidNotWrite && !dry.success && dry.wouldApply == 1 && dry.badCells == 1
                  && !applied.success && applied.applied == 1 && applied.badCells == 1 && tile.elevation == 12;
        Console.WriteLine($"{(mixed ? "PASS" : "FAIL")} one writable and one invalid cell");
        return blank && mixed ? 0 : 1;
    }
"""


def source_between(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first)]


def main():
    dotnet = shutil.which("dotnet") or str(Path.home() / ".dotnet" / "dotnet")
    source = (BRIDGE / "JawaBenchWorldTools.cs").read_text(encoding="utf-8")
    parser = source_between(source, "private static bool TryHilliness(", '[Tool(\n            "jawa/world_tile_get"')
    csv = source_between(source, "private sealed class TileCsv", "/// <summary>\n        /// Set a display name")
    importer = source_between(source, "private static bool F(", '[Tool(\n            "jawa/world_tile_validate"')
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "ImportTest.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            '<OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework>'
            '</PropertyGroup></Project>', encoding="utf-8")
        (root / "Program.cs").write_text(STUBS + parser + csv + importer + "}", encoding="utf-8")
        shutil.copyfile(BRIDGE / "JawaBenchWorldArgsCore.cs", root / "JawaBenchWorldArgsCore.cs")
        return subprocess.run([dotnet, "run", "--project", str(root), "--", str(root / "tiles.csv")],
                              cwd=root, env={**os.environ, "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
                                                   "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"})   # a Linux SDK with no libicu dies before the build (SteveDesktop, 2026-12-13).returncode


if __name__ == "__main__":
    raise SystemExit(main())
