// SEASHORES_COVERAGE_GAPS_1 -- live proof hook for the north-star script (jawa/static_call).
// ProofShore runs the SHIPPED rules against the live world without changing it: the real CoastDirectionAt result
// beside a modded sea with seasCountAsCoast on and off, the real TryAddMutator prefix, the shore-suppression
// switch, the healer's plan (Heal with apply=false), FishBiomeFor's off arm, and the PATCHED IL of
// FishingUtility.GetCatchesFor (via Harmony) for the rare-catch redirect. Settings restored in finally.
// Tile-dependent bars read "-" when the planet has no land tile beside a modded sea.
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.SeaShores
{
    public static class RM_SeaShoresProof
    {
        private static string B(bool v) => v ? "True" : "False";

        /// <summary>The neighbours of a surface tile as "tile:heading:biome;...", the heading in degrees (0 north, 90 east) from the
        /// tile to the neighbour. For prove_coast_shapes_live.py: where the globe has the sea.</summary>
        public static string Neighbours(int tile)
        {
            WorldGrid grid = Find.WorldGrid;
            PlanetTile t = new PlanetTile(tile, grid.Surface);
            var found = new List<PlanetTile>();
            grid.GetTileNeighbors(t, found);
            return string.Join(";", found.Select(n => n.tileId + ":"
                + grid.GetHeadingFromTo(t, n).ToString("0.0", System.Globalization.CultureInfo.InvariantCulture) + ":" + grid[n].PrimaryBiome.defName));
        }

        private static Map MapAt(int tile) => Find.Maps.FirstOrDefault(m => m.Tile.tileId == tile && m.Tile.Layer == Find.WorldGrid.Surface);

        /// <summary>The cells of a tile's map where the game lets a gravship come down (its own test, Designator_MoveGravship.IsValidCell),
        /// as "width,height|run,run,...": the lengths of the runs in reading order, row by row from the south, the first run refused.
        /// For prove_islands_and_harbors_live.py.</summary>
        public static string LandableCells(int tile)
        {
            Map map = MapAt(tile);
            MethodInfo valid = AccessTools.Method(typeof(Designator_MoveGravship), "IsValidCell");
            if (map == null || valid == null) return map == null ? "no map" : "no IsValidCell";
            var runs = new List<int>();
            bool now = false;
            int run = 0;
            var args = new object[] { null, map };
            for (int z = 0; z < map.Size.z; z++)
                for (int x = 0; x < map.Size.x; x++)
                {
                    args[0] = new IntVec3(x, 0, z);
                    bool ok = ((AcceptanceReport)valid.Invoke(null, args)).Accepted;
                    if (ok != now) { runs.Add(run); run = 0; now = ok; }
                    run++;
                }
            runs.Add(run);
            return map.Size.x + "," + map.Size.z + "|" + string.Join(",", runs);
        }

        /// <summary>Why the game lets no gravship down on the cells of a rect ("x,z,w,h") of a tile's map: "count reason (first cell)" per reason.</summary>
        public static string WhyNoShip(int tile, string rect)
        {
            int[] r = rect.Split(',').Select(int.Parse).ToArray();
            Map map = MapAt(tile);
            MethodInfo valid = AccessTools.Method(typeof(Designator_MoveGravship), "IsValidCell");
            if (map == null || valid == null) return map == null ? "no map" : "no IsValidCell";
            return string.Join("; ", new CellRect(r[0], r[1], r[2], r[3]).Cells
                .Select(c => new { c, a = (AcceptanceReport)valid.Invoke(null, new object[] { c, map }) }).Where(x => !x.a.Accepted)
                .GroupBy(x => x.a.Reason).OrderByDescending(g => g.Count())
                .Select(g => g.Count() + " " + g.Key + " " + g.First().c + " on " + g.First().c.GetTerrain(map).defName));
        }

        /// <summary>The things of the named defs (comma-separated) on a tile's map as "def:x,z,w,h;...", the occupied rect of each.
        /// The word Rock stands for every natural rock and Ore for every natural rock that yields a resource and
        /// Building for every building that is not natural.</summary>
        public static string ThingsOn(int tile, string defNames)
        {
            Map map = MapAt(tile);
            if (map == null) return "no map";
            var want = new HashSet<string>(defNames.Split(','));
            return string.Join(";", map.listerThings.AllThings.Where(t => want.Contains(t.def.defName)
                    || (want.Contains("Rock") && t.def.building != null && t.def.building.isNaturalRock)
                    || (want.Contains("Ore") && t.def.building != null && t.def.building.isResourceRock)
                    || (want.Contains("Building") && t.def.IsBuildingArtificial))
                .Select(t => { CellRect r = t.OccupiedRect(); return t.def.defName + ":" + r.minX + "," + r.minZ + "," + r.Width + "," + r.Height; }));
        }

        /// <summary>The animals on a tile's map as "all,stuck": stuck is an animal on a cell that nothing can walk on, such as deep water.</summary>
        public static string AnimalsOn(int tile)
        {
            Map map = MapAt(tile);
            if (map == null) return "no map";
            List<Pawn> animals = map.mapPawns.AllPawnsSpawned.Where(p => p.IsAnimal).ToList();
            return animals.Count + "," + animals.Count(p => !p.Position.Walkable(map));
        }

        /// <summary>The rooms of the ancient structures that were laid on a tile's map, as "x,z,w,h;...": the rect of each structure.</summary>
        public static string StructuresOn(int tile)
        {
            Map map = MapAt(tile);
            if (map == null) return "no map";
            return string.Join(";", map.layoutStructureSketches.Select(s => s.structureLayout.container)
                .Select(r => r.minX + "," + r.minZ + "," + r.Width + "," + r.Height));
        }

        /// <summary>Sets the switch landformsFaceSeas for this session (nothing is written to the settings file) and reads it back.</summary>
        public static string SetLandformsFaceSeas(bool on)
        {
            RM_SeaShoresSettings.Cur.landformsFaceSeas = on;
            return B(RM_SeaShoresSettings.Cur.landformsFaceSeas);
        }

        public static string ProofShore(string args)
        {
            RM_SeaShoresSettings cur = RM_SeaShoresSettings.Cur;
            bool wasCoast = cur.seasCountAsCoast, wasGen = cur.generateSeaShores, wasCatch = cur.seaCatchTables, wasHeal = cur.healFrozenWorldOnLoad, wasShapes = cur.landformsFaceSeas;
            try
            {
                string s = "seas=" + DefDatabase<BiomeDef>.AllDefsListForReading.Count(b => RM_SeaShoreUtility.IsSea(b))
                    + " heal_setting=" + B(cur.healFrozenWorldOnLoad) + " coast_def=" + B(RM_SeaShoresDefOf.RM_SeaCoast != null);

                // --- the patched IL of GetCatchesFor
                MethodInfo getBiome = AccessTools.PropertyGetter(typeof(Map), nameof(Map.Biome));
                MethodInfo redirect = AccessTools.Method(typeof(RM_SeaShoreUtility), nameof(RM_SeaShoreUtility.FishBiomeFor));
                MethodBase target = AccessTools.Method(typeof(FishingUtility), nameof(FishingUtility.GetCatchesFor));
                int origLoads = PatchProcessor.GetOriginalInstructions(target).Count(ci => ci.Calls(getBiome));
                List<CodeInstruction> now = PatchProcessor.GetCurrentInstructions(target);
                s += " rare_orig_biome_loads=" + origLoads + " rare_redirects=" + now.Count(ci => ci.Calls(redirect))
                    + " rare_biome_loads_left=" + now.Count(ci => ci.Calls(getBiome));

                // --- generateSeaShores switch (mapSea is null on a bare worker, so only the setting speaks)
                RM_TileMutatorWorker_SeaCoast worker = RM_SeaShoresDefOf.RM_SeaCoast?.Worker as RM_TileMutatorWorker_SeaCoast;
                if (worker == null) s += " shore_on=- shore_off=-";
                else
                {
                    cur.generateSeaShores = true;
                    bool on = worker.ShoreSuppressed;
                    cur.generateSeaShores = false;
                    bool off = worker.ShoreSuppressed;
                    cur.generateSeaShores = wasGen;
                    s += " shore_suppressed_when_on=" + B(on) + " shore_suppressed_when_off=" + B(off);
                }

                // --- seaCatchTables off arm of the cell resolver, on the current map
                Map map = Find.CurrentMap;
                if (map == null) s += " fish_off_is_land=- fish_land_cell_is_land=-";
                else
                {
                    IntVec3 c = map.Center;
                    cur.seaCatchTables = false;
                    BiomeDef offB = RM_SeaShoreUtility.FishBiomeFor(map, c);
                    cur.seaCatchTables = true;
                    BiomeDef onB = RM_SeaShoreUtility.FishBiomeFor(map, c);
                    cur.seaCatchTables = wasCatch;
                    bool seaCell = RM_SeaShoreUtility.SeaForCell(map, c) != null;
                    s += " fish_off_is_land=" + B(offB == map.Biome) + " fish_centre_is_sea_water=" + B(seaCell)
                        + " fish_on_is_land_when_not_sea=" + B(seaCell || onB == map.Biome);
                }

                // --- tile-dependent rules: a buildable land tile beside a coasting sea
                WorldGrid grid = Find.WorldGrid;
                PlanetLayer layer = grid?.Surface;
                if (layer == null) return s + " tiles=-";
                PlanetTile seaTile = PlanetTile.Invalid, vanillaTile = PlanetTile.Invalid;
                int beside = 0;
                foreach (Tile tile in layer.Tiles)
                {
                    if (tile?.PrimaryBiome == null || !tile.PrimaryBiome.canBuildBase) continue;
                    if (RM_SeaShoreUtility.PrimarySeaFor(tile.tile) == null) continue;
                    beside++;
                    bool vanilla = RM_Patch_TryAddMutator.HasVanillaOceanNeighbour(tile.tile, layer);
                    if (vanilla) { if (!vanillaTile.Valid) vanillaTile = tile.tile; }
                    else if (!seaTile.Valid && RM_SeaShoreUtility.HasCoastingSeaNeighbour(tile.tile)) seaTile = tile.tile;
                }
                s += " tiles_beside_sea=" + beside;
                if (!seaTile.Valid) s += " coast_on=- coast_off=- angle_on=- angle_off=- sub_sea=- sub_other_mutator=- sub_vanilla=-";
                else
                {
                    cur.seasCountAsCoast = true;
                    bool on = Find.World.CoastDirectionAt(seaTile).IsValid;
                    cur.seasCountAsCoast = false;
                    bool off = Find.World.CoastDirectionAt(seaTile).IsValid;
                    cur.seasCountAsCoast = wasCoast;
                    s += " coast_on=" + B(on) + " coast_off=" + B(off);
                    // the coast angle that every bay, peninsula, island and delta asks for: the sea's own with the switch on, none with it off
                    cur.landformsFaceSeas = true;
                    float? shapeOn = Find.World.CoastAngleAt(seaTile, BiomeDefOf.Ocean);
                    cur.landformsFaceSeas = false;
                    float? shapeOff = Find.World.CoastAngleAt(seaTile, BiomeDefOf.Ocean);
                    cur.landformsFaceSeas = wasShapes;
                    float? seaAngle = Find.World.CoastAngleAt(seaTile, RM_SeaShoreUtility.PrimarySeaFor(seaTile));
                    s += " angle_on=" + B(shapeOn.HasValue && shapeOn == seaAngle) + " angle_off=" + B(shapeOff.HasValue);
                    TileMutatorDef m = TileMutatorDefOf.Coast;
                    RM_Patch_TryAddMutator.Prefix(layer[seaTile], layer, ref m);
                    s += " sub_sea=" + B(m == RM_SeaShoresDefOf.RM_SeaCoast);
                    TileMutatorDef other = TileMutatorDefOf.River;
                    RM_Patch_TryAddMutator.Prefix(layer[seaTile], layer, ref other);
                    s += " sub_other_mutator=" + B(other == TileMutatorDefOf.River);
                    if (vanillaTile.Valid)
                    {
                        TileMutatorDef v = TileMutatorDefOf.Coast;
                        RM_Patch_TryAddMutator.Prefix(layer[vanillaTile], layer, ref v);
                        s += " sub_vanilla=" + B(v == TileMutatorDefOf.Coast);
                    }
                    else s += " sub_vanilla=-";
                }

                int healed, replaced, already;
                RM_WorldComponent_SeaShoreHealer.Heal(layer, false, out healed, out replaced, out already);
                s += " heal_left=" + healed + " heal_stale_left=" + replaced + " heal_already=" + already;
                return s;
            }
            catch (System.Exception e)
            {
                return "ERROR " + e.GetType().Name + ": " + e.Message;
            }
            finally
            {
                cur.seasCountAsCoast = wasCoast;
                cur.generateSeaShores = wasGen;
                cur.seaCatchTables = wasCatch;
                cur.healFrozenWorldOnLoad = wasHeal;
                cur.landformsFaceSeas = wasShapes;
            }
        }
    }
}
