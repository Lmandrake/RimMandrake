using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using JawaBench.BridgeTools;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.PaintedPlanet
{
    // THE PAINTED PLANET UNDER EVERY WALK (the user, 2026-12-31: "Can I ask you simply to push the currently best worldmap to main so I could review
    // it in any future game I happen to be in?"). Page: design/specs/2026-12-31-planet-in-every-walk/boundary.md.
    // A debug game makes a random planet of 119,904 tiles. With this mod it is made at the size of Ash'karr and the planet of main is put in, before
    // the game counts the cost of its paths. A game that was made so is brought to the planet of a newer build when it is loaded. No other game is touched.
    public class PaintedPlanetMod : Mod
    {
        public static ModContentPack Pack;
        public PaintedPlanetMod(ModContentPack content) : base(content) { Pack = content; }
    }

    /// <summary>In the save: which planet this world was given. "" in a world that this mod did not make.</summary>
    public class RM_PaintedPlanet : WorldComponent
    {
        public string planet = "";
        public RM_PaintedPlanet(World world) : base(world) { }
        public override void ExposeData() => Scribe_Values.Look(ref planet, "planet", "");
    }

    [StaticConstructorOnStartup]
    public static class Planter
    {
        const string Log_ = "[Painted Planet] ";
        const int Subdivisions = 7;                     // with a coverage of 1 this is the 21,872 tiles of Ash'karr
        // make_site.py of a HanSolo run looks for the place of its map at these steps from the tile of the debug colony
        const int StepFrom = 40, StepTo = 400, Step = 7;

        static PlanetFile file;
        static bool making;                             // a debug game is being made
        static int subdivisionsWere;
        public static string lastInfo = "no planet was put in";

        static Planter()
        {
            try
            {
                file = PlanetFile.Read(File.ReadLines(Path.Combine(PaintedPlanetMod.Pack.RootDir, "Planet", "planet.txt")));
                var h = new Harmony("mandrake.rm.paintedplanet");
                h.Patch(Must(typeof(Root_Play), nameof(Root_Play.SetupForQuickTestPlay)), prefix: My(nameof(Begin)), finalizer: My(nameof(End)));
                h.Patch(Must(typeof(WorldGenerator), nameof(WorldGenerator.GenerateWorld)), prefix: My(nameof(WholePlanet)));
                h.Patch(Must(typeof(World), nameof(World.FinalizeInit)), prefix: My(nameof(PutIn)), postfix: My(nameof(PutRocks)));
                h.Patch(Must(typeof(Game), nameof(Game.FinalizeInit)), prefix: My(nameof(Refresh)));
                h.Patch(Must(typeof(GameInitData), nameof(GameInitData.ChooseRandomStartingTile)), postfix: My(nameof(StartTile)));
                h.Patch(Must(typeof(GenCelestial), nameof(GenCelestial.CurSunPositionInWorldSpace)), postfix: My(nameof(SunOfTheGlobe)));
                Type line = AccessTools.TypeByName("RimMandrake.Biomes.RM_AsteroidLine");
                if (line != null)
                {
                    h.Patch(AccessTools.PropertyGetter(line, "SunStandsStill"), postfix: My(nameof(StandsStill)));
                    h.Patch(AccessTools.Method(line, "SunPoint"), prefix: My(nameof(SunPoint)));
                }
                // the crowns of great trees are a look of maps, not of the globe: a walk keeps the look that its own mods give
                if (!ModsConfig.IsActive("mandrake.rm.biomes")) AccessTools.Field(AccessTools.TypeByName("RimMandrake.Biomes.RM_BiomesSettings"), "canopyEnabled")?.SetValue(null, false);
                Log.Message(Log_ + "ready: planet " + file.key + ", " + file.tiles.Count + " tiles");
            }
            catch (Exception e)
            {
                file = null;
                Log.Error(Log_ + "off, a debug game gets a random planet: " + e);
            }
        }

        static MethodInfo Must(Type t, string name) => AccessTools.Method(t, name) ?? throw new MissingMethodException(t.Name, name);
        static HarmonyMethod My(string name) => new HarmonyMethod(typeof(Planter), name);

        // ---------------------------------------------------------------- a debug game: the size
        static void Begin()
        {
            making = file != null;
            PlanetLayerSettings s = PlanetLayerSettingsDefOf.Surface.settings;
            subdivisionsWere = s.subdivisions;
            if (making) s.subdivisions = Subdivisions;
        }

        static void End()
        {
            making = false;
            PlanetLayerSettingsDefOf.Surface.settings.subdivisions = subdivisionsWere;
        }

        static void WholePlanet(ref float planetCoverage)
        {
            if (making) planetCoverage = 1f;
        }

        // ---------------------------------------------------------------- the planet
        static bool IsPainted(World w) => w != null && !(w.GetComponent<RM_PaintedPlanet>()?.planet).NullOrEmpty();

        static void PutIn(World __instance, bool fromLoad)
        {
            if (!fromLoad && making) Put(__instance, true);
        }

        /// <summary>A loaded game on an older planet. Not at World.FinalizeInit: there a load has not yet joined a settlement to its people, nor a land to its
        /// layer, so each town would count as a place of the player and each old land would stay beside its new one.</summary>
        static void Refresh(Game __instance)
        {
            World world = __instance.World;
            if (making || file == null || !IsPainted(world) || world.GetComponent<RM_PaintedPlanet>().planet == file.key) return;
            Put(world, false);
            world.pathGrid.RecalculateAllLayersPathCosts();
            world.grid.Surface.FastTileFinder.DirtyCache();
            world.reachability.ClearCache();
            LongEventHandler.ExecuteWhenFinished(() => world.renderer.SetAllLayersDirty());
        }

        static void Put(World __instance, bool fresh)
        {
            RM_PaintedPlanet mark = __instance.GetComponent<RM_PaintedPlanet>();
            if (file == null || mark == null) return;
            Stopwatch clock = Stopwatch.StartNew();
            try
            {
                if (__instance.grid.Surface.TilesCount != file.tiles.Count)
                    throw new InvalidOperationException("the globe has " + __instance.grid.Surface.TilesCount + " tiles, the planet " + file.tiles.Count);
                HashSet<Settlement> busy = fresh ? new HashSet<Settlement>() : Busy(__instance);
                string said = Paint(__instance, fresh, busy);
                mark.planet = file.key;
                said += Settle(__instance, fresh, busy);
                lastInfo = "planet " + file.key + (fresh ? "" : " in place of an older one") + " in " + clock.ElapsedMilliseconds + " ms" + said;
                Log.Message(Log_ + lastInfo);
            }
            catch (Exception e)
            {
                lastInfo = "failed: " + e;
                Log.Error(Log_ + "the planet could not be put in: " + e);
            }
        }

        /// <summary>The towns that a refresh leaves as they are, for the player or a quest has something there: an open map, a trade request that
        /// waits, or a quest that still runs and points to the town.</summary>
        static HashSet<Settlement> Busy(World world)
        {
            var quested = new HashSet<WorldObject>(Find.QuestManager.QuestsListForReading.Where(q => !q.Historical)
                .SelectMany(q => q.QuestLookTargets).Where(t => t.HasWorldObject).Select(t => t.WorldObject));
            return new HashSet<Settlement>(world.worldObjects.Settlements.Where(s => s.HasMap || s.GetComponent<TradeRequestComp>()?.ActiveRequest == true || quested.Contains(s)));
        }

        static string Paint(World world, bool fresh, HashSet<Settlement> busy)
        {
            PlanetLayer surface = world.grid.Surface;
            // a tile on which the player or a quest has something stays as the game has it
            var kept = new HashSet<int>(fresh ? Enumerable.Empty<int>() : world.worldObjects.AllWorldObjects
                .Where(o => o.Tile.Valid && o.Tile.Layer == surface && !(o is Settlement s && s.Faction != null && !s.Faction.IsPlayer && !busy.Contains(s))).Select(o => o.Tile.tileId));

            world.features.features.RemoveAll(f => f.layer == surface);
            var regions = new Dictionary<int, WorldFeature>();
            foreach (PlanetFile.Region r in file.regions)
            {
                var f = new WorldFeature(DefDatabase<FeatureDef>.GetNamed(r.def), surface)
                    { name = r.name, drawCenter = new Vector3(r.x, r.y, r.z), drawAngle = r.angle, maxDrawSizeInTiles = r.size };
                regions[r.id] = f;
                world.features.features.Add(f);
            }
            world.features.textsCreated = false;

            foreach (PlanetTile t in world.landmarks.landmarks.Keys.Where(t => t.Layer == surface && !kept.Contains(t.tileId)).ToList()) world.landmarks.RemoveLandmark(t);
            var unknown = new SortedSet<string>();
            T Get<T>(string name) where T : Def
            {
                T d = DefDatabase<T>.GetNamedSilentFail(name);
                if (d == null) unknown.Add(typeof(T).Name + " " + name);
                return d;
            }
            List<T> Links<T, D>(List<KeyValuePair<int, string>> from, Func<PlanetTile, D, T> make) where D : Def =>
                from.Count == 0 ? null : from.Select(l => new { l.Key, def = Get<D>(l.Value) }).Where(l => l.def != null).Select(l => make(new PlanetTile(l.Key, surface), l.def)).ToList();
            foreach (WorldTileState s in file.tiles)
            {
                var t = (SurfaceTile)surface[s.Tile];
                t.feature = s.Feature < 0 ? null : regions[s.Feature];
                // the two ends of a link are two tiles, so a kept tile takes the roads and rivers of the planet too
                t.potentialRivers = Links<SurfaceTile.RiverLink, RiverDef>(s.Rivers, (n, d) => new SurfaceTile.RiverLink { neighbor = n, river = d });
                t.potentialRoads = Links<SurfaceTile.RoadLink, RoadDef>(s.Roads, (n, d) => new SurfaceTile.RoadLink { neighbor = n, road = d });
                t.riverDist = s.RiverDist;
                if (kept.Contains(s.Tile)) continue;
                t.PrimaryBiome = Get<BiomeDef>(s.Biome) ?? BiomeDefOf.Desert;
                t.elevation = s.Elevation; t.hilliness = (Hilliness)s.Hilliness; t.temperature = s.Temperature;
                t.rainfall = s.Rainfall; t.swampiness = s.Swampiness; t.pollution = s.Pollution;
                t.mutatorsNullable = s.Mutators.Count == 0 ? null : s.Mutators.Select(Get<TileMutatorDef>).Where(m => m != null).ToList();
                LandmarkDef mark = s.LandmarkDef.Length == 0 ? null : Get<LandmarkDef>(s.LandmarkDef);
                if (mark == null) continue;
                var l = (Landmark)Activator.CreateInstance(mark.workerClass, mark);
                l.name = s.LandmarkName; l.isComboLandmark = s.LandmarkCombo;
                world.landmarks[new PlanetTile(s.Tile, surface)] = l;
            }
            if (unknown.Count > 0) Log.Error(Log_ + "not loaded, so left out of the planet: " + string.Join(", ", unknown));
            return "; " + regions.Count + " lands, " + world.landmarks.landmarks.Count + " landmarks" + (kept.Count > 0 ? ", " + kept.Count + " tiles kept as they were" : "");
        }

        /// <summary>The towns of the planet under their peoples. A people that the list does not load comes with this mod, for the map alone.</summary>
        static string Settle(World world, bool fresh, HashSet<Settlement> busy)
        {
            PlanetLayer surface = world.grid.Surface;
            if (fresh && !file.world.NullOrEmpty()) world.info.name = file.world;
            var peoples = new Dictionary<string, Faction>();
            foreach (PlanetFile.People p in file.peoples)
            {
                FactionDef def = DefDatabase<FactionDef>.GetNamedSilentFail(p.def);
                if (def == null) continue;
                Faction f = world.factionManager.FirstFactionOfDef(def);
                if (f == null)
                {
                    FactionGenerator.CreateFactionAndAddToManager(def);
                    f = world.factionManager.FirstFactionOfDef(def);
                    f.Name = p.name; f.colorFromSpectrum = p.colour;
                }
                else if (fresh) { f.Name = p.name; f.colorFromSpectrum = p.colour; }
                peoples[p.def] = f;
            }
            var have = new Dictionary<int, Settlement>();
            foreach (Settlement s in world.worldObjects.Settlements.Where(s => s.Tile.Layer == surface && s.Faction != null && !s.Faction.IsPlayer).ToList()) have[s.Tile.tileId] = s;
            int stand = 0;
            foreach (PlanetFile.Town t in file.towns)
            {
                if (!peoples.TryGetValue(t.faction, out Faction f)) continue;
                if (have.TryGetValue(t.tile, out Settlement s)) have.Remove(t.tile);
                else
                {
                    var at = new PlanetTile(t.tile, surface);
                    if (world.worldObjects.AnyWorldObjectAt(at)) continue;      // the player was there first
                    s = (Settlement)WorldObjectMaker.MakeWorldObject(WorldObjectDefOf.Settlement);
                    s.Tile = at;
                    s.SetFaction(f);
                    world.worldObjects.Add(s);
                }
                if (!busy.Contains(s))
                {
                    if (s.Faction != f) s.SetFaction(f);
                    s.Name = t.name;
                }
                stand++;
            }
            foreach (Settlement s in have.Values.Where(s => !busy.Contains(s))) world.worldObjects.Remove(s);
            return ", " + stand + " of " + file.towns.Count + " towns";
        }

        /// <summary>The asteroids stand where the planet has them, and no trade station beside them, for Ash'karr has none. After FinalizeInit, in which the game puts its own. New worlds only.</summary>
        static void PutRocks(World __instance, bool fromLoad)
        {
            if (fromLoad || !making || !IsPainted(__instance) || file.rocks.Count == 0) return;
            try
            {
                PlanetLayer orbit = __instance.grid.PlanetLayers.Values.FirstOrDefault(l => l.Def == PlanetLayerDefOf.Orbit);
                if (orbit == null) return;
                foreach (WorldObject o in __instance.worldObjects.AllWorldObjects.Where(o => o.Tile.Layer == orbit && (o.isGeneratedLocation || o is Settlement && o.Faction?.IsPlayer != true)).ToList()) __instance.worldObjects.Remove(o);
                foreach (PlanetFile.Rock r in file.rocks)
                {
                    WorldObjectDef def = DefDatabase<WorldObjectDef>.GetNamedSilentFail(r.def);
                    if (def == null || r.tile >= orbit.TilesCount) continue;
                    WorldObject o = WorldObjectMaker.MakeWorldObject(def);
                    o.Tile = new PlanetTile(r.tile, orbit);
                    o.isGeneratedLocation = true;
                    if (o is SpaceMapParent m) { m.nameInt = r.name; m.preciousResource = DefDatabase<ThingDef>.GetNamedSilentFail(r.ore); }
                    __instance.worldObjects.Add(o);
                }
            }
            catch (Exception e) { Log.Error(Log_ + "the asteroids could not be put in: " + e); }
        }

        // ---------------------------------------------------------------- where the debug colony stands
        /// <summary>A tile whose neighbours in the order of ids give a run's own map a real place: the first tile that make_site.py takes is land of the biome
        /// that the list brings, or else any good land. The colony's own tile is made a temperate forest, as the game's debug colony has it.</summary>
        static void StartTile(GameInitData __instance)
        {
            if (!making || !IsPainted(Find.World)) return;
            try
            {
                PlanetLayer surface = Find.WorldGrid.Surface;
                int n = surface.TilesCount;
                bool Good(int i)
                {
                    Tile t = surface[i];
                    return !t.WaterCovered && TileFinder.IsValidTileForNewSettlement(new PlanetTile(i, surface));
                }
                bool Plain(int i) => Good(i) && surface[i].Landmark == null && surface[i].hilliness <= Hilliness.LargeHills && ((SurfaceTile)surface[i]).potentialRoads == null && ((SurfaceTile)surface[i]).potentialRivers == null;
                int Site(int home)
                {
                    for (int i = home + StepFrom; i < home + StepTo && i < n; i += Step) if (Good(i)) return i;
                    return -1;
                }
                List<int> homes = Enumerable.Range(1, n - 1).Where(Plain).Where(i => Site(i) >= 0).ToList();
                List<int> own = homes.Where(i => surface[Site(i)].PrimaryBiome.modContentPack != PaintedPlanetMod.Pack).ToList();
                int home = (own.Count > 0 ? own : homes).RandomElement();
                Tile at = surface[home];
                at.PrimaryBiome = BiomeDefOf.TemperateForest;
                at.temperature = 18f; at.rainfall = 1200f; at.swampiness = 0f; at.pollution = 0f; at.mutatorsNullable = null;
                __instance.startingTile = new PlanetTile(home, surface);
                lastInfo += "; the debug colony on tile " + home + ", the place for a map " + Site(home) + " (" + surface[Site(home)].PrimaryBiome.defName + ")";
            }
            catch (Exception e) { Log.Error(Log_ + "no good tile for the debug colony, the game's own choice stays: " + e); }
        }

        // ---------------------------------------------------------------- the sun stands still over latitude 0, longitude 0
        static void SunOfTheGlobe(ref Vector3 __result)
        {
            if (Current.ProgramState == ProgramState.Playing && IsPainted(Find.World)) __result = new Vector3(0f, 0f, -1f);
        }

        static void StandsStill(ref bool __result) => __result = __result || IsPainted(Find.World);

        static bool SunPoint(ref float latitude, ref float longitude)
        {
            if (!IsPainted(Find.World)) return true;
            latitude = 0f; longitude = 0f;
            return false;
        }
    }
}
