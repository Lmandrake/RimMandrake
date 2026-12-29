// JawaBenchWorldStateTools.cs - three generic world instruments for the Map Table
// (design/specs/2026-12-28-map-table/boundary.md):
//   jawa/world_selection   what the player has clicked on the globe (and, asked, selects a tile there)
//   jawa/world_state_get   the whole state of tiles as text lines, inline or to a file
//   jawa/world_state_put   writes exactly those states back: the write that undo and replay need
//
// Why put exists beside world_tile_set / world_links_set / world_mutators_set / world_landmarks_set:
// those go through the game's own Overlay*/Add* calls, which only ever RAISE riverDist, refuse a smaller
// river, throw out mutators of the same category and roll dice for a landmark's mutators. None of them can put a
// tile back as it was, and none can turn a river round. This one writes the raw fields and rolls nothing.

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;
using RimWorld;
using RimWorld.Planet;
using Verse;
using Core = JawaBench.BridgeTools.JawaBenchWorldStateCore;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        private static WorldTileState WorldStateOf(SurfaceTile t, int id)
        {
            var s = new WorldTileState
            {
                Tile = id, Biome = t.PrimaryBiome != null ? t.PrimaryBiome.defName : "", Elevation = t.elevation,
                Hilliness = (int)t.hilliness, Temperature = t.temperature, Rainfall = t.rainfall, Swampiness = t.swampiness,
                Pollution = t.pollution, RiverDist = t.riverDist, Feature = t.feature != null ? t.feature.uniqueID : -1,
            };
            if (t.potentialRivers != null)
                foreach (var l in t.potentialRivers) s.Rivers.Add(new KeyValuePair<int, string>(l.neighbor.tileId, l.river != null ? l.river.defName : ""));
            if (t.potentialRoads != null)
                foreach (var l in t.potentialRoads) s.Roads.Add(new KeyValuePair<int, string>(l.neighbor.tileId, l.road != null ? l.road.defName : ""));
            if (t.mutatorsNullable != null)
                foreach (var m in t.mutatorsNullable) if (m != null) s.Mutators.Add(m.defName);
            var lm = Find.World.landmarks != null ? Find.World.landmarks[new PlanetTile(id, Find.WorldGrid.Surface)] : null;
            if (lm != null && lm.def != null) { s.LandmarkDef = lm.def.defName; s.LandmarkName = lm.name ?? ""; s.LandmarkCombo = lm.isComboLandmark; }
            return s;
        }

        // Tile's private caches have no reset in the game; without this the planet's own tile panel goes on showing the
        // old hills and the old warmest and coldest day until the next load. A cache whose name changed is reported.
        private static readonly string[] TileCacheFields = { "hillinessLabelCached", "cachedMaxTemp", "cachedMinTemp", "tmpHasSecondaryBiome", "tmpSecondaryBiome" };

        private static List<string> ResetTileCaches(IEnumerable<Tile> tiles)
        {
            var missing = new List<string>();
            foreach (var name in TileCacheFields)
            {
                var f = typeof(Tile).GetField(name, BindingFlags.Instance | BindingFlags.NonPublic);
                if (f == null) { missing.Add(name); continue; }
                foreach (var t in tiles) f.SetValue(t, null);
            }
            return missing;
        }

        [Tool(
            "jawa/world_selection",
            Description =
                "What is SELECTED on the planet: the tile the player last clicked, or the world object. A click on a " +
                "settlement selects the object, not the tile, so 'tile' is the object's tile then and 'from' says which. " +
                "tile=-1 with success=true means that nothing is selected. Give 'select' to select a surface tile there " +
                "(the same field a click sets); it does not move the camera (jawa/world_view does).",
            ResultDescription = "success, tile (-1 = nothing selected), from (tile|object|nothing), layer, isSurface, objects[], worldShown, altitude.")]
        public static async Task<object> WorldSelection(
            IRimBridgeContext ctx, CancellationToken cancellationToken,
            [ToolParameter(Description = "Surface tile id to select first. -1 = only read.")] int select = -1)
        {
            return await ctx.OnMain(() =>
            {
                if (Find.World == null || Find.WorldGrid == null || Find.WorldSelector == null) return Fail("No world is loaded.");
                var sel = Find.WorldSelector;
                if (select != -1)
                {
                    string e;
                    if (SurfaceTileAt(select, out e) == null) return Fail(e);
                    sel.ClearSelection();
                    sel.SelectedTile = new PlanetTile(select, Find.WorldGrid.Surface);
                }
                var objects = sel.SelectedObjects.Select(WorldObjectRow).ToList();
                PlanetTile pt = sel.SelectedTile;
                string from = pt.Valid ? "tile" : "nothing";
                if (sel.FirstSelectedObject != null) { pt = sel.FirstSelectedObject.Tile; from = "object"; }
                bool any = pt.Valid;
                return (object)new
                {
                    success = true, tile = any ? pt.tileId : -1, from,
                    layer = any && pt.Layer != null && pt.Layer.Def != null ? pt.Layer.Def.defName : null,
                    isSurface = any && pt.Layer == Find.WorldGrid.Surface,
                    objects, worldShown = WorldRendererUtility.WorldSelected,
                    altitude = Find.WorldCameraDriver != null ? Find.WorldCameraDriver.altitude : -1f, ticksGame = TicksGameSafe(),
                };
            }, cancellationToken);
        }

        [Tool(
            "jawa/world_state_get",
            Description =
                "The WHOLE state of surface tiles, one text line each: biome, elevation, hilliness, temperature, rainfall, " +
                "swampiness, pollution, riverDist, river links, road links, mutators in order, landmark with its name, " +
                "region id. The format is in JawaBenchWorldStateCore.cs; jawa/world_state_put takes the same lines back. " +
                "Give 'path' for a big set (the whole planet is range 0-<last>): the lines go to that file, not to the answer. " +
                "World objects (settlements) and region names are not tile state: read them with jawa/world_objects_get and " +
                "jawa/world_features_get.",
            ResultDescription = "success, count, lines[] (without path) or path, errors[].")]
        public static async Task<object> WorldStateGet(
            IRimBridgeContext ctx, CancellationToken cancellationToken,
            [ToolParameter(Description = "Comma-separated tile ids.")] string tiles = null,
            [ToolParameter(Description = "Inclusive range 'from-to'.")] string range = null,
            [ToolParameter(Description = "Write the lines to this file (a path of the game's machine) instead of returning them.")] string path = null)
        {
            var res = await ctx.OnMain(() =>
            {
                if (Find.World == null || Find.WorldGrid == null) return (Fail("No world is loaded."), (List<string>)null, (List<string>)null);
                var errors = new List<string>();
                var ids = TileIdsArg(tiles, range, errors);
                if (ids.Count == 0) return (Fail("Give 'tiles' or 'range' naming at least one tile on the grid.", errors), null, null);
                if (path == null && ids.Count > 2000) return (Fail("More than 2000 tiles: give 'path'."), null, null);
                var lines = new List<string>(ids.Count);
                foreach (var id in ids)
                {
                    string e; var t = SurfaceTileAt(id, out e);
                    if (t == null) errors.Add(e); else lines.Add(Core.Format(WorldStateOf(t, id)));
                }
                return ((object)null, lines, errors);
            }, cancellationToken);
            if (res.Item1 != null) return res.Item1;
            if (path == null) return new { success = res.Item3.Count == 0, count = res.Item2.Count, lines = res.Item2, errors = res.Item3 };
            try { File.WriteAllLines(path, res.Item2, new UTF8Encoding(false)); }
            catch (Exception ex) { return Fail("Could not write '" + path + "': " + ex.GetType().Name + ": " + ex.Message); }
            return new { success = res.Item3.Count == 0, count = res.Item2.Count, path, errors = res.Item3 };
        }

        [Tool(
            "jawa/world_state_put",
            Description =
                "Write surface tiles to EXACTLY the given states (lines of jawa/world_state_get). Raw field writes: no dice, " +
                "no displaced mutators, riverDist can go DOWN, a link can be removed or made smaller. ALL OR NOTHING: a def that " +
                "is not loaded, a region id that does not exist, a riverDist over 255 or a river or road link with only one end " +
                "refuses the whole call and writes nothing. A changed link needs BOTH its tiles in the list. " +
                "Reads every tile back and compares. Does not redraw: call jawa/world_commit.",
            ResultDescription = "success, written, mismatches[] (tile, wanted, got), faults[] when refused, cachesNotReset[].")]
        public static async Task<object> WorldStatePut(
            IRimBridgeContext ctx, CancellationToken cancellationToken,
            [ToolParameter(Description = "State lines, one per line (newline between them).")] string lines = null,
            [ToolParameter(Description = "Or a file of state lines (a path of the game's machine).")] string path = null)
        {
            string text = lines;
            if (!string.IsNullOrEmpty(path))
            {
                try { text = File.ReadAllText(path); }
                catch (Exception ex) { return Fail("Could not read '" + path + "': " + ex.GetType().Name + ": " + ex.Message); }
            }
            var set = new List<WorldTileState>(); var faults = new List<string>();
            foreach (var line in (text ?? "").Split('\n'))
            {
                if (line.Trim().Length == 0) continue;
                string e; var s = Core.Parse(line, out e);
                if (s == null) faults.Add(e); else set.Add(s);
            }
            if (faults.Count > 0) return Fail("Nothing written: " + faults.Count + " line(s) do not parse.", faults.Take(50).ToList());
            if (set.Count == 0) return Fail("Give 'lines' or 'path' with at least one state line.");

            return await ctx.OnMain(() =>
            {
                if (Find.World == null || Find.WorldGrid == null) return Fail("No world is loaded.");
                var surface = Find.WorldGrid.Surface;
                var nbs = new List<PlanetTile>();
                Func<int, int, bool> adjacent = (a, b) =>
                {
                    if (b < 0 || b >= Find.WorldGrid.TilesCount) return false;
                    nbs.Clear(); Find.WorldGrid.GetTileNeighbors(new PlanetTile(a, surface), nbs);
                    return nbs.Any(n => n.tileId == b);
                };
                Func<int, WorldTileState> live = id => { string e; var t = SurfaceTileAt(id, out e); return t == null ? null : WorldStateOf(t, id); };
                faults.AddRange(Core.LinkFaults(set, live, adjacent));

                var features = new Dictionary<int, WorldFeature>();
                foreach (var f in Find.WorldFeatures.features) features[f.uniqueID] = f;
                foreach (var s in set)
                {
                    Need<BiomeDef>(s, s.Biome, faults);
                    foreach (var l in s.Rivers) Need<RiverDef>(s, l.Value, faults);
                    foreach (var l in s.Roads) Need<RoadDef>(s, l.Value, faults);
                    foreach (var m in s.Mutators) Need<TileMutatorDef>(s, m, faults);
                    if (s.LandmarkDef.Length > 0) Need<LandmarkDef>(s, s.LandmarkDef, faults);
                    if (s.Feature >= 0 && !features.ContainsKey(s.Feature)) faults.Add("tile " + s.Tile + ": no region with id " + s.Feature);
                }
                if (faults.Count > 0) return Fail("Nothing written: " + faults.Count + " fault(s).", faults.Take(50).ToList());

                var touched = new List<Tile>();
                foreach (var s in set)
                {
                    string e; var t = SurfaceTileAt(s.Tile, out e);
                    var pt = new PlanetTile(s.Tile, surface);
                    t.PrimaryBiome = DefDatabase<BiomeDef>.GetNamed(s.Biome);
                    t.elevation = s.Elevation; t.hilliness = (Hilliness)s.Hilliness; t.temperature = s.Temperature;
                    t.rainfall = s.Rainfall; t.swampiness = s.Swampiness; t.pollution = s.Pollution; t.riverDist = s.RiverDist;
                    t.potentialRivers = s.Rivers.Count == 0 ? null : s.Rivers.Select(l => new SurfaceTile.RiverLink
                        { neighbor = new PlanetTile(l.Key, surface), river = DefDatabase<RiverDef>.GetNamed(l.Value) }).ToList();
                    t.potentialRoads = s.Roads.Count == 0 ? null : s.Roads.Select(l => new SurfaceTile.RoadLink
                        { neighbor = new PlanetTile(l.Key, surface), road = DefDatabase<RoadDef>.GetNamed(l.Value) }).ToList();
                    t.mutatorsNullable = s.Mutators.Count == 0 ? null : s.Mutators.Select(m => DefDatabase<TileMutatorDef>.GetNamed(m)).ToList();
                    t.feature = s.Feature < 0 ? null : features[s.Feature];
                    if (Find.World.landmarks != null)
                    {
                        if (s.LandmarkDef.Length == 0) Find.World.landmarks.RemoveLandmark(pt);
                        else
                        {
                            var def = DefDatabase<LandmarkDef>.GetNamed(s.LandmarkDef);
                            var lm = Find.World.landmarks[pt];
                            if (lm == null || lm.def != def) lm = (Landmark)Activator.CreateInstance(def.workerClass, def);
                            lm.name = s.LandmarkName; lm.isComboLandmark = s.LandmarkCombo;
                            Find.World.landmarks[pt] = lm;
                        }
                    }
                    touched.Add(t);
                }
                var notReset = ResetTileCaches(touched);
                var mismatches = new List<object>();
                foreach (var s in set)
                {
                    string want = Core.Format(s), got = Core.Format(live(s.Tile));
                    if (want != got && mismatches.Count < 50) mismatches.Add(new { tile = s.Tile, wanted = want, got });
                }
                return (object)new
                {
                    success = mismatches.Count == 0, written = set.Count, mismatches, cachesNotReset = notReset,
                    note = "Not redrawn. Call jawa/world_commit.", ticksGame = TicksGameSafe(),
                };
            }, cancellationToken);
        }

        private static void Need<T>(WorldTileState s, string name, List<string> faults) where T : Def
        {
            if (string.IsNullOrEmpty(name) || DefDatabase<T>.GetNamedSilentFail(name) == null)
                faults.Add("tile " + s.Tile + ": no " + typeof(T).Name + " '" + name + "' is loaded");
        }
    }
}
