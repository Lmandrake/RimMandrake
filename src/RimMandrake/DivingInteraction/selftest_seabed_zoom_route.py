#!/usr/bin/env python3
"""Zooming in on the planet never drops the view to the sea floor. Offline: the real RM_SeabedLayer.cs, played by a small engine.

    python3 src/RimMandrake/DivingInteraction/selftest_seabed_zoom_route.py            the shipped file, then the planted faults
    python3 src/RimMandrake/DivingInteraction/selftest_seabed_zoom_route.py --rev REV  the file at a git revision, no planted faults

The fault it guards (the user, 2026-12-30: "zooming ALL the way in drops you into the Sea Floor layer where there's absolutely
nothing to see"): a save written before 2026-11-04 holds the route surface -> sea floor (PlanetLayer.zoomInToLayer). The game reads
that route AFTER World.FinalizeInit, so a repair that runs there finds nothing to repair, and the route comes back on every load.

The engine below is a stub that keeps the ORDER of the game (Game.LoadGame, ScribeLoader.FinalizeLoading, Game.FinalizeInit and
WorldCameraDriver.WorldCameraDriverOnGUI of RimWorld 1.7, read in its source) and runs each postfix of the file on Game.FinalizeInit.

Cases, by name:
  old_save_zooms_in          a save with the route and both connections: the load adds no second one, and after a zoom all the
                             way in the surface stays selected
  scenario_sets_the_route    a new game whose scenario links the surface to the floor with ZoomIn
  orbit_route_to_the_floor   the orbit layer zooms in to the floor: refused too, for every layer above
  save_without_the_layer     an older save with no floor layer: after the load the two layers are connected both ways
  other_route_is_kept        STAYS GREEN: surface -> orbit on zoom-out, orbit -> surface on zoom-in, a surface route to another layer
  standing_on_the_floor      STAYS GREEN: a player on the floor layer gets back to the surface by zooming out
  view_floor_on_purpose      STAYS GREEN: selecting the floor (its gizmo) shows it, and zooming in there stays there

  live_*                     the exit code of northstar/prove_zoom_route_live.py on a stub game: 2 when nothing was measured, 1 when
                             a row had already failed

Exit 0 green, 1 a case failed or a planted fault stayed green, 2 could not look (no compiler).
"""
import contextlib
import io
import os
import runpy
import shutil
import subprocess
import sys
import time
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import winbuild  # noqa: E402
from rmpaths import rm_str  # noqa: E402

SOURCE = "src/RimMandrake/DivingInteraction/Source/RM_SeabedLayer.cs"
LIVE = "src/RimMandrake/DivingInteraction/northstar/prove_zoom_route_live.py"

ENGINE = r"""
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using RimMandrake.DivingInteraction;

namespace HarmonyLib
{
    [AttributeUsage(AttributeTargets.Class)]
    public sealed class HarmonyPatch : Attribute
    {
        public readonly Type type; public readonly string method;
        public HarmonyPatch(Type t, string m) { type = t; method = m; }
    }
}
namespace UnityEngine { public struct Vector3 { } }
namespace RimWorld
{
    public class DefOf : Attribute { }
    public static class DefOfHelper { public static void EnsureInitializedInCtor(Type t) { } }
}
namespace Verse
{
    public enum LoadSaveMode { Inactive, Saving, LoadingVars, ResolvingCrossRefs, PostLoadInit }
    public static class Scribe { public static LoadSaveMode mode; }
    public class Def { public string defName; }
    public class DefModExtension { }
    public static class Log { public static void Message(string s) { } public static void Warning(string s) { } public static void Error(string s) { throw new Exception(s); } }
    public static class Rand { public static void PushState() { } public static void PopState() { } }
    public static class Find
    {
        public static World World; public static WorldGrid WorldGrid => World?.grid; public static WorldObjectsHolder WorldObjects => World?.objects;
    }
    public class Game { public void FinalizeInit() { } }
}
namespace RimWorld.Planet
{
    public enum Hilliness { Undefined, Flat, Impassable }
    public class BiomeDef : Def { public float? constantOutdoorTemperature; public T GetModExtension<T>() where T : DefModExtension => null; }
    public class WorldObjectDef : Def { }
    public class PlanetLayerDef : Def { }
    public abstract class GameSetupStep { public abstract int SeedPart { get; } public abstract void GenerateFresh(); }
    public abstract class WorldGenStep { public abstract int SeedPart { get; } public abstract void GenerateFresh(string seed, PlanetLayer layer); }
    public class WorldComponent { public World world; public WorldComponent(World w) { world = w; } public virtual void FinalizeInit(bool fromLoad) { } }
    public class WorldInfo { public int Seed; }
    public class WorldObjectsHolder { public bool AnyWorldObjectAt(PlanetTile t) => false; }
    public class World { public WorldInfo info = new WorldInfo(); public WorldGrid grid = new WorldGrid(); public WorldObjectsHolder objects = new WorldObjectsHolder(); }
    public struct PlanetTile
    {
        public int tileId; public PlanetLayer Layer; public static readonly PlanetTile Invalid = new PlanetTile(-1, null);
        public PlanetTile(int id, PlanetLayer l) { tileId = id; Layer = l; }
        public bool Valid => tileId >= 0; public Tile Tile => Layer.Tiles[tileId];
        public static implicit operator int(PlanetTile t) => t.tileId;
    }
    public class Tile { public float elevation, temperature, rainfall; public BiomeDef PrimaryBiome; public Hilliness hilliness; public bool WaterCovered => elevation <= 0; }
    public class SurfaceTile : Tile { public SurfaceTile(PlanetTile t) { } }
    public class PlanetLayer
    {
        public static PlanetLayer Selected;
        private int subdivisions = 10;
        public PlanetLayerDef Def; public PlanetLayer zoomInToLayer, zoomOutToLayer; public List<Tile> Tiles = new List<Tile>(); public int TilesCount => 3;
        public Vector3 Origin; public Vector3? ViewCenter; public float Radius, ViewAngle, ExtraCameraAltitude, BackgroundWorldCameraOffset, BackgroundWorldCameraParallaxDistancePer100Cells;
        private readonly HashSet<PlanetLayer> links = new HashSet<PlanetLayer>();
        public bool HasConnectionFromTo(PlanetLayer l) => links.Contains(l);
        public void AddConnection(PlanetLayer l, float cost) { if (!links.Add(l)) Log.Error("a connection that already exists"); }
        public void RunWorldGeneration(int seed) => RM_SeabedLayerUtility.MirrorSurfaceOnto(this);
        public void Standardize() { }
        public void Fill() { for (int i = 0; i < TilesCount; i++) Tiles.Add(new Tile { elevation = -10 }); }
        public int Sub => subdivisions;
    }
    public class SurfaceLayer : PlanetLayer { }
    public class WorldGrid
    {
        public SurfaceLayer Surface; private readonly Dictionary<int, PlanetLayer> layers = new Dictionary<int, PlanetLayer>();
        public Dictionary<int, PlanetLayer> PlanetLayers => layers;
        public PlanetLayer Add(PlanetLayer l) { layers[layers.Count] = l; return l; }
        public PlanetLayer FirstLayerOfDef(PlanetLayerDef d) => d == null ? Surface : layers.Values.FirstOrDefault(l => l.Def == d);
        public PlanetLayer RegisterPlanetLayer(PlanetLayerDef d, Vector3? o, float r, float va, float alt, int sub, float bo, float bp, Vector3? vc) => Add(new PlanetLayer { Def = d });
    }
}

class Program
{
    static readonly PlanetLayerDef Orbit = new PlanetLayerDef { defName = "Orbit" }, Other = new PlanetLayerDef { defName = "Other" };
    static SurfaceLayer surface; static PlanetLayer orbit, floor;

    static void NewWorld(bool withFloor)
    {
        Scribe.mode = LoadSaveMode.Inactive;
        Find.World = new World();
        surface = new SurfaceLayer { Def = new PlanetLayerDef { defName = "Surface" } }; surface.Fill();
        Find.WorldGrid.Surface = surface; Find.WorldGrid.Add(surface);
        orbit = Find.WorldGrid.Add(new PlanetLayer { Def = Orbit });
        floor = null;
        if (withFloor) { floor = Find.WorldGrid.Add(new PlanetLayer { Def = RM_SeabedDefOf.RM_SeabedLayer }); floor.Fill(); }
        PlanetLayer.Selected = surface;
    }

    // Game.LoadGame of 1.7: World.FinalizeInit in LoadingVars; then the references of the save; then PostLoadInit; then Game.FinalizeInit.
    static void Load(Action referencesOfTheSave)
    {
        Scribe.mode = LoadSaveMode.LoadingVars;
        new WorldComponent_SeabedLayer(Find.World).FinalizeInit(true);
        Scribe.mode = LoadSaveMode.ResolvingCrossRefs; referencesOfTheSave();
        Scribe.mode = LoadSaveMode.PostLoadInit;
        Scribe.mode = LoadSaveMode.Inactive;
        GameFinalizeInit();
        floor = RM_SeabedLayerUtility.Layer;
    }

    // WorldGrid.CreateRequiredLayers (the scenario), our setup step, World.FinalizeInit, and the map's Game.FinalizeInit.
    static void NewGame(Action scenario)
    {
        scenario();
        new GameSetupStep_SeabedLayer().GenerateFresh();
        new WorldComponent_SeabedLayer(Find.World).FinalizeInit(false);
        GameFinalizeInit();
        floor = RM_SeabedLayerUtility.Layer;
    }

    static void GameFinalizeInit()
    {
        foreach (Type t in typeof(RM_SeabedLayerUtility).Assembly.GetTypes())
        {
            var p = t.GetCustomAttribute<HarmonyLib.HarmonyPatch>();
            if (p != null && p.type == typeof(Game) && p.method == "FinalizeInit") t.GetMethod("Postfix").Invoke(null, null);
        }
    }

    // WorldCameraDriver.WorldCameraDriverOnGUI: past the nearest or the farthest view, the route of the selected layer is taken.
    static void ZoomIn(int steps) { for (; steps > 0; steps--) if (PlanetLayer.Selected.zoomInToLayer != null) PlanetLayer.Selected = PlanetLayer.Selected.zoomInToLayer; }
    static void ZoomOut() { if (PlanetLayer.Selected.zoomOutToLayer != null) PlanetLayer.Selected = PlanetLayer.Selected.zoomOutToLayer; }
    static void VanillaRoutes() { surface.zoomOutToLayer = orbit; orbit.zoomInToLayer = surface; }

    static void Main()
    {
        RM_SeabedDefOf.RM_SeabedLayer = new PlanetLayerDef { defName = "RM_SeabedLayer" };
        int bad = 0;
        void Case(string name, Func<string> run)
        {
            string said; try { said = run(); } catch (Exception e) { said = (e.InnerException ?? e).ToString(); }
            if (said != null) bad++;
            Console.WriteLine((said == null ? "ok   " : "FAIL ") + name + (said == null ? "" : ": " + said));
        }
        string View(PlanetLayer want, string when) => PlanetLayer.Selected == want ? null : when + ", the view is on " + PlanetLayer.Selected.Def.defName + ", not on " + want.Def.defName;

        Case("old_save_zooms_in", () => { NewWorld(true); Load(() => { VanillaRoutes(); surface.zoomInToLayer = floor; floor.zoomOutToLayer = surface; surface.AddConnection(floor, 0f); floor.AddConnection(surface, 0f); }); ZoomIn(3); return View(surface, "zoomed all the way in"); });
        Case("scenario_sets_the_route", () => { NewWorld(true); NewGame(() => { VanillaRoutes(); surface.AddConnection(floor, 0f); surface.zoomInToLayer = floor; }); ZoomIn(3); return View(surface, "zoomed all the way in"); });
        Case("orbit_route_to_the_floor", () => { NewWorld(true); Load(() => { VanillaRoutes(); orbit.zoomInToLayer = floor; }); PlanetLayer.Selected = orbit; ZoomIn(3); return View(orbit, "zoomed in from orbit"); });
        Case("save_without_the_layer", () => { NewWorld(false); Load(VanillaRoutes); return floor == null ? "no floor layer" : !surface.HasConnectionFromTo(floor) || !floor.HasConnectionFromTo(surface) ? "the surface and the floor are not connected both ways" : floor.zoomOutToLayer != surface ? "no way back from the floor" : null; });
        Case("other_route_is_kept", () =>
        {
            NewWorld(true); var other = Find.WorldGrid.Add(new PlanetLayer { Def = Other }); Load(() => { VanillaRoutes(); surface.zoomInToLayer = other; });
            return surface.zoomInToLayer != other ? "a route to another layer was cleared" : surface.zoomOutToLayer != orbit || orbit.zoomInToLayer != surface ? "a route of the game was changed" : null;
        });
        Case("standing_on_the_floor", () => { NewWorld(true); Load(() => { VanillaRoutes(); surface.zoomInToLayer = floor; }); PlanetLayer.Selected = floor; ZoomOut(); return View(surface, "zoomed all the way out from the floor"); });
        Case("view_floor_on_purpose", () => { NewWorld(true); Load(() => { VanillaRoutes(); surface.zoomInToLayer = floor; floor.zoomOutToLayer = surface; }); PlanetLayer.Selected = floor; ZoomIn(3); return View(floor, "the floor viewed by its gizmo, zoomed in"); });
        Console.WriteLine("CASES 7 BAD " + bad);
    }
}
"""

HOOK = "[HarmonyPatch(typeof(Game), nameof(Game.FinalizeInit))]"
PLANTED = {   # name: (text in the shipped file, what replaces it, a case that must go red)
    "no repair after the load": (HOOK, "", "old_save_zooms_in"),
    "only the surface is repaired": ("if (above.zoomInToLayer == layer)", "if (above == surface && above.zoomInToLayer == layer)", "orbit_route_to_the_floor"),
    "every way in is cleared": ("if (above.zoomInToLayer == layer)", "if (above.zoomInToLayer != null)", "other_route_is_kept"),
    "no way back": ("layer.zoomOutToLayer = surface;", "", "standing_on_the_floor"),
    "linked while the save is still loading": ("if (Scribe.mode == LoadSaveMode.Inactive)", "", "old_save_zooms_in"),
    "no connection down": ("surface.AddConnection(layer, 0f);", "", "save_without_the_layer"),
}


class CouldNotLook(Exception):
    pass


def live_exit(enter_says=None, replies=None, says=""):
    """-> the exit code of the live script, run on a stub of the game module: it refuses to open, or answers each tool from replies."""
    stub = types.ModuleType("game")
    stub.GameSays = type("GameSays", (RuntimeError,), {})

    class Game:
        def __init__(self, folder=None):
            pass

        def __enter__(self):
            if enter_says:
                raise stub.GameSays(enter_says)
            return self

        def __exit__(self, *exc):
            pass

        def call(self, tool, **params):
            if tool not in (replies or {}):
                raise stub.GameSays("%s refused" % tool)
            return replies[tool]

    stub.Game, stub.use_game = Game, lambda name: None
    saved = sys.argv, sys.path[:], sys.modules.get("game"), time.sleep
    time.sleep = lambda s: None     # the script polls; the stub never changes
    out = io.StringIO()
    sys.argv, sys.modules["game"] = [LIVE, "--game", "stub"], stub
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            runpy.run_path(os.path.join(REPO, LIVE), run_name="__main__")
    except SystemExit as e:
        return e.code if says in out.getvalue() else "%s without '%s'" % (e.code, says)
    except Exception:
        return 1  # what python3 itself exits with on an exception nobody catches
    finally:
        sys.argv, sys.path[:], time.sleep = saved[0], saved[1], saved[3]
        if saved[2] is None:
            del sys.modules["game"]
        else:
            sys.modules["game"] = saved[2]
    return 0


# the floor's route still stands (a measured FAIL), and the run stops at the next call
ROUTE_STANDS = {"jawa/world_layers": {"layers": [{"def": "RM_SeabedLayer"}]},
                "jawa/seabed_layer_probe": {"zoomInDefName": "RM_SeabedLayer", "hasConnSurfaceToLayer": True, "hasConnLayerToSurface": True}}
# the repair holds, and the planet is never built (a mod of the save is missing): its pictures would show stars
NOT_DRAWN = {"jawa/world_layers": {"layers": [{"def": "RM_SeabedLayer"}]}, "jawa/world_view": {}, "jawa/world_selection": {"altitude": 125.0},
             "jawa/seabed_layer_probe": {"zoomInDefName": None, "hasConnSurfaceToLayer": True, "hasConnLayerToSurface": True},
             "jawa/static_call": {"result": "busy=True"}, "rimworld/press_key": {}}
LIVE_CASES = {   # name: (the stub, the exit code the live script promises)
    "live_no_game_is_unmeasured": ({"enter_says": "no game answers"}, 2),
    "live_no_world_is_unmeasured": ({}, 2),
    "live_reply_without_layers_is_unmeasured": ({"replies": {"jawa/world_layers": {}}}, 2),
    "live_planet_not_drawn_is_unmeasured": ({"replies": NOT_DRAWN, "says": "the planet is not drawn"}, 2),
    "live_measured_fail_stays_fail": ({"replies": ROUTE_STANDS}, 1),
}


def play(source):
    """-> {case: '' or what was wrong} of the engine above run on this text of RM_SeabedLayer.cs."""
    base = os.environ.get("RM_SELFTEST_EXEC_SCRATCH", "").strip() or rm_str("selftest_tmp")
    os.makedirs(base, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="seabed_zoom_", dir=base)
    try:
        for name, text in (("RM_SeabedLayer.cs", source), ("Engine.cs", ENGINE),
                           ("p.csproj", '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0'
                                        '</TargetFramework><LangVersion>latest</LangVersion><NoWarn>CS0649;CS0169;CS0414</NoWarn></PropertyGroup></Project>')):
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
                fh.write(text)
        r = winbuild.run_interop_captured([winbuild.dotnet_exe(), "run", "--project", "p.csproj", "--disable-build-servers",
                                           "-p:UseSharedCompilation=false"], cwd=tmp, capture_output=True, text=True, timeout=600)
        rows = [ln.strip() for ln in r.stdout.splitlines()]
        if not any(ln.startswith("CASES 7 ") for ln in rows):
            raise CouldNotLook((r.stdout + r.stderr).strip()[-1500:])
        return {ln[5:].split(":")[0]: ("" if ln.startswith("ok") else ln[5:]) for ln in rows if ln.startswith(("ok   ", "FAIL "))}
    finally:
        shutil.rmtree(tmp, True)


def main(argv):
    rev = argv[argv.index("--rev") + 1] if "--rev" in argv else None
    if rev:
        source = subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (rev, SOURCE)], capture_output=True, check=True).stdout.decode("utf-8-sig")
    else:
        with open(os.path.join(REPO, SOURCE), encoding="utf-8-sig") as fh:
            source = fh.read()
    fails = []
    if not rev:
        for name, (stub, want) in LIVE_CASES.items():
            got = live_exit(**stub)
            print("ok   " + name if got == want else "FAIL %s: exit %s, not %d" % (name, got, want))
            if got != want:
                fails.append(name)
    live_red = len(fails)
    for case, wrong in play(source).items():
        print(("FAIL " + wrong) if wrong else ("ok   " + case))
        if wrong:
            fails.append(case)
    if not rev and len(fails) == live_red:
        for name, (old, new, case) in PLANTED.items():
            if source.count(old) != 1:
                fails.append("planted fault '%s': its text stands %d times in the file" % (name, source.count(old)))
                continue
            red = play(source.replace(old, new))
            print("%s planted: %s -> %s" % ("ok  " if red[case] else "FAIL", name, red[case] or case + " stayed green"))
            if not red[case]:
                fails.append(name)
    print("RESULT: " + ("FAIL: " + "; ".join(fails) if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except CouldNotLook as e:
        print("UNMEASURED: the engine did not run: %s" % e)
        sys.exit(2)
