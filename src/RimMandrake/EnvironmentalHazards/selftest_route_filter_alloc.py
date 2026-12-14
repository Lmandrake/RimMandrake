#!/usr/bin/env python3
"""Route cell filters cost no garbage per cell, and one filtered grid is built at most once per key per tick.

The danger (LeaningScrub visit 1, 2026-12-13, Steve1, jawa/alloc_probe on the thread counter): on the 24-map range
save every filtered path request rebuilt its 62,500-cell grid and asked RM_RouteCellFilters.Forbidden of each cell,
which enumerated a SortedDictionary (72 bytes per call). 12,812 path requests made 785,562,895 Forbidden calls and
one contact-venom sample allocated 108 GB: the collector ran 5,287 times in one frame and one tick took 90 s.

Compiles the shipped route filters, permission kernel and body-size barrier component on CoreCLR beside stubs.
  forbidden_no_garbage        100,000 Forbidden calls allocate 0 bytes
  key_no_garbage              Key of a pawn no rule applies to allocates 0 bytes
  mark_asks_applies_once      MarkForbidden asks each rule's Applies once per grid, not once per cell, and marks
                              exactly the forbidden cells
  grid_built_once_per_tick    the kernel says rebuild for a never-built grid and on a later tick, never twice in a tick
  customizer_reuses_grid      repeated requests for the same key scan the map once per tick
Exit 0 all pass, 1 a check failed, 2 could not run (no dotnet.exe or the build failed).
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src/RimMandrake/Utils"))
FILTERS = HERE / "Source/RM_RouteCellFilters.cs"
KERNEL = HERE / "Source/RM_RoutePermissionKernel.cs"
BARRIER = HERE / "Source/RM_MapComponent_BodySizeBarrier.cs"

PROGRAM = r'''
using System;
using System.Collections.Generic;
using System.Reflection;
using RimMandrake.EnvironmentalHazards;
using Verse;
namespace Unity.Collections {
 public enum Allocator { Persistent }
 public struct NativeArray<T> {
  T[] data;
  public NativeArray(int length, Allocator allocator) { data = new T[length]; }
  public bool IsCreated => data != null;
  public int Length => data.Length;
  public T this[int i] { get => data[i]; set => data[i] = value; }
  public void Dispose() { data = null; }
 }
}
namespace Verse {
 public struct IntVec3 {
  public int x, z;
  public IntVec3(int x, int z) { this.x = x; this.z = z; }
  public bool IsValid => x >= 0 && z >= 0;
 }
 public class Map {
  public CellIndices cellIndices = new CellIndices();
  public IEnumerable<IntVec3> AllCells {
   get { for (int x = 0; x < cellIndices.NumGridCells; x++) yield return new IntVec3(x, 0); }
  }
  public T GetComponent<T>() where T : new() => new T();
 }
 public class CellIndices {
  public int NumGridCells => 3;
  public int CellToIndex(IntVec3 cell) => cell.x;
 }
 public class MapComponent {
  protected readonly Map map;
  public MapComponent(Map map) { this.map = map; }
  public virtual void MapRemoved() {}
 }
 public class TickManager { public int TicksGame; }
 public static class Find { public static TickManager TickManager = new TickManager(); }
 public class Pawn { public Map Map; public bool Marked; }
 public class Thing { public object def; }
 public class PathRequest {
  public interface IPathGridCustomizer { Unity.Collections.NativeArray<ushort> GetOffsetGrid(); }
 }
}
namespace RimMandrake.EnvironmentalHazards {
 public class RM_CompBodySizeBarrier {
  public RM_CompProperties_BodySizeBarrier Props;
  public Thing parent;
 }
 public class RM_CompProperties_BodySizeBarrier {
  public float blockBodySize, passFreelyBodySize;
  public int trappedMoveCost, threadMoveCost;
 }
 public static class RM_MechanicGates { public static bool Enabled(object def) => true; }
 public class MapComponent_ContactVenom {
  public IEnumerable<IntVec3> RoutineHazardCells() => Array.Empty<IntVec3>();
 }
}
public static class Program {
 static int fails;
 static void Check(string name, bool ok, string detail) { Console.WriteLine((ok ? "PASS " : "FAIL ") + name + " " + detail); if (!ok) fails++; }
 static int applies;
 public static int Main() {
  var map = new Map(); var pawn = new Pawn { Map = map }; var other = new Pawn { Map = map };
  RM_RouteCellFilters.Register("a.canopy", p => { applies++; return p == pawn; }, (m, c) => (c.x + c.z) % 3 == 0);
  RM_RouteCellFilters.RegisterPawn("b.thorns", p => { applies++; return p == pawn; }, (p, m, c) => c.x == 7, p => p.Marked ? "marked" : "unmarked");
  var cell = new IntVec3(1, 1);
  for (int i = 0; i < 1000; i++) RM_RouteCellFilters.Forbidden(pawn, cell);   // JIT and first-call costs outside the window
  long b0 = GC.GetAllocatedBytesForCurrentThread();
  for (int i = 0; i < 100000; i++) RM_RouteCellFilters.Forbidden(pawn, new IntVec3(i % 250, i / 250));
  long fb = GC.GetAllocatedBytesForCurrentThread() - b0;
  Check("forbidden_no_garbage", fb == 0, "bytes=" + fb + " over 100000 calls");
  RM_RouteCellFilters.Key(other);
  b0 = GC.GetAllocatedBytesForCurrentThread();
  for (int i = 0; i < 10000; i++) RM_RouteCellFilters.Key(other);
  long kb = GC.GetAllocatedBytesForCurrentThread() - b0;
  Check("key_no_garbage", kb == 0, "bytes=" + kb + " over 10000 calls for a pawn no rule applies to");
  MethodInfo mark = typeof(RM_RouteCellFilters).GetMethod("MarkForbidden");
  if (mark == null) Check("mark_asks_applies_once", false, "RM_RouteCellFilters.MarkForbidden(Pawn, Map, IEnumerable<IntVec3>, Action<IntVec3>) is absent");
  else {
   var cells = new List<IntVec3>(); for (int x = 0; x < 50; x++) for (int z = 0; z < 50; z++) cells.Add(new IntVec3(x, z));
   int marked = 0, expect = 0; foreach (var c in cells) if ((c.x + c.z) % 3 == 0 || c.x == 7) expect++;
   applies = 0;
   mark.Invoke(null, new object[] { pawn, map, cells, (Action<IntVec3>)(c => marked++) });
   Check("mark_asks_applies_once", applies == 2 && marked == expect, "applies=" + applies + " (2 rules) marked=" + marked + " expected=" + expect);
  }
  MethodInfo stale = typeof(RM_RoutePermissionKernel).GetMethod("FilteredGridStale");
  if (stale == null) Check("grid_built_once_per_tick", false, "RM_RoutePermissionKernel.FilteredGridStale(int builtTick, int now) is absent");
  else {
   Func<int, int, bool> s = (b, n) => (bool)stale.Invoke(null, new object[] { b, n });
   Check("grid_built_once_per_tick", s(-1, 100) && !s(100, 100) && s(100, 101) && s(100, 99),
    "never=" + s(-1, 100) + " same=" + s(100, 100) + " next=" + s(100, 101) + " back=" + s(100, 99));
  }
  var component = new RM_MapComponent_BodySizeBarrier(map);
  int filterCalls = 0, appliesCalls = 0;
  RM_RouteCellFilters.Register("counting", p => { appliesCalls++; return p == other; },
   (m, c) => { filterCalls++; return c.x == 1; });
  try {
   Find.TickManager.TicksGame = 100;
   var first = component.CustomizerFor(1f, cell, pawn: other);
   int firstCalls = filterCalls;
   var second = component.CustomizerFor(1f, cell, pawn: other);
   int sameTickCalls = filterCalls - firstCalls;
   Find.TickManager.TicksGame++;
   var third = component.CustomizerFor(1f, cell, pawn: other);
   int nextTickCalls = filterCalls - firstCalls - sameTickCalls;
   int expectedCalls = map.cellIndices.NumGridCells;
   Check("customizer_reuses_grid",
    firstCalls == expectedCalls && sameTickCalls == 0 && nextTickCalls == expectedCalls
    // One Applies call per request for the cache key, plus one per rebuild.
    && appliesCalls == 5
    && ReferenceEquals(first, second) && ReferenceEquals(first, third)
    && third.GetOffsetGrid()[1] == 10000,
    "first=" + firstCalls + " same tick=" + sameTickCalls + " next tick=" + nextTickCalls
    + " expected=" + expectedCalls + "/0/" + expectedCalls + " applies=" + appliesCalls + " expected=5");
  } finally {
   component.MapRemoved();
  }
  return fails == 0 ? 0 : 1;
 }
}
'''


def main():
    import winbuild
    try:
        dotnet = winbuild.dotnet_exe()
    except SystemExit as e:
        print("COULD NOT RUN: %s" % e)
        return 2
    os.makedirs(winbuild.BUILD_ROOT, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="route_filter_alloc_", dir=winbuild.BUILD_ROOT))
    try:
        shutil.copy(FILTERS, work / FILTERS.name)
        shutil.copy(KERNEL, work / KERNEL.name)
        shutil.copy(BARRIER, work / BARRIER.name)
        (work / "Program.cs").write_text(PROGRAM, encoding="utf-8")
        (work / "check.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>'
            '<Nullable>disable</Nullable><Optimize>true</Optimize><EnableDefaultCompileItems>false</EnableDefaultCompileItems>'
            '<RollForward>Major</RollForward></PropertyGroup><ItemGroup><Compile Include="Program.cs"/><Compile Include="%s"/>'
            '<Compile Include="%s"/><Compile Include="%s"/></ItemGroup></Project>'
            % (FILTERS.name, KERNEL.name, BARRIER.name), encoding="utf-8")
        pr = winbuild.run_interop_captured([dotnet, "run", "-c", "Release", "--project", winbuild.win(str(work / "check.csproj"))],
                                           capture_output=True, text=True, cwd=str(work), timeout=600,
                                           env=dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1"))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    out = (pr.stdout or "").replace("\r", "")
    rows = [ln for ln in out.splitlines() if ln.startswith(("PASS ", "FAIL "))]
    for ln in rows:
        print(ln)
    if not rows:
        print("COULD NOT RUN: the check did not build or run (rc %s)\n%s" % (pr.returncode, (out + (pr.stderr or ""))[-1500:]))
        return 2
    failed = pr.returncode != 0 or any(r.startswith("FAIL ") for r in rows) or len(rows) != 5
    print("selftest_route_filter_alloc: " + ("FAIL" if failed else "PASS"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
