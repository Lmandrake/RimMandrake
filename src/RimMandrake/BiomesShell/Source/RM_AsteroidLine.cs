using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using System.Text;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using RimWorld.QuestGen;
using UnityEngine;
using Verse;

namespace RimMandrake.Biomes
{
    public class RM_AsteroidLineDef : Def
    {
        public class Stray { public float longitude, latitude; }

        public PlanetLayerDef layer;
        public int rocks;
        public float first;                                              // where the first rock stands, in steps of the line
        public List<Stray> strays = new List<Stray>();
        public RM_AsteroidBelt belt;                                     // the rubble round them, which RM_WorldBelt.cs draws; none: no belt
        [MustTranslate] public string inLine, outInSun, outInDark;       // the line of text of an asteroid that is selected

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            if (layer == null) yield return "no layer";
            if (rocks < 1) yield return "no rocks";
            if (belt != null) foreach (string e in belt.ConfigErrors()) yield return e;
        }
    }

    // THE LINE OF ASTEROIDS (the user, 2026-12-30: "They should orbit around the terminator so that each of them has a day and night side that's fixed, just
    // like the planet, though a few are out of that configuration").
    // Page: design/specs/2026-12-30-asteroid-line/boundary.md. The numbers stand in RM_AsteroidLine.xml, the geometry in RM_AsteroidLineKernel.cs.
    [StaticConstructorOnStartup]
    public static class RM_AsteroidLine
    {
        // The game's own reach for the asteroid of a quest, in orbit tiles from the colony (QuestNode_Root_Asteroid: 1 and 3). A full transport pod flies 3.
        const float QuestNear = 1f, QuestFar = 3f;

        sealed class Ring
        {
            public RM_AsteroidLineKernel kernel;
            public List<int> line, strays;
        }

        // weak: a world that is left drops its layers
        static readonly System.Runtime.CompilerServices.ConditionalWeakTable<PlanetLayer, Ring> rings =
            new System.Runtime.CompilerServices.ConditionalWeakTable<PlanetLayer, Ring>();

        static readonly PropertyInfo fixedSun;
        static readonly MethodInfo sunPoint;
        static readonly MethodInfo addOne = AccessTools.Method(typeof(WorldComponent_LocationGenerator), "GenerateLocationForLayer");

        static RM_AsteroidLine()
        {
            // The one reader of the planet's sun. CreatureBehaviors ships inside Baroque Biomes, but this assembly does not reference it.
            Type sun = GenTypes.GetTypeInAnyAssembly("RimMandrake.CreatureBehaviors.RM_PlanetSunGeometry");
            fixedSun = sun == null ? null : AccessTools.Property(sun, "FixedSun");
            sunPoint = sun == null ? null : AccessTools.Method(sun, "SubstellarPoint");
            try
            {
                var h = new Harmony("mandrake.rm.biomes.asteroidline");
                h.Patch(AccessTools.Method(typeof(WorldComponent_LocationGenerator), "TryFindSiteTile"),
                    prefix: new HarmonyMethod(typeof(RM_AsteroidLine), nameof(NewAsteroid)));
                h.Patch(AccessTools.Method(typeof(QuestNode_Root_Asteroid), "TryFindSiteTile"),
                    postfix: new HarmonyMethod(typeof(RM_AsteroidLine), nameof(QuestAsteroid)));
                h.Patch(AccessTools.Method(typeof(BasicAsteroidMapParent), "GetInspectString"),
                    postfix: new HarmonyMethod(typeof(RM_AsteroidLine), nameof(InspectText)));
            }
            catch (Exception e)
            {
                Log.Warning(RM_BiomesMod.LogPrefix + "the line of asteroids is off, the game places asteroids as it always did: " + e);
            }
        }

        static RM_AsteroidLineDef Def => DefDatabase<RM_AsteroidLineDef>.AllDefsListForReading.FirstOrDefault();

        public static bool SunStandsStill => fixedSun != null && sunPoint != null && (bool)fixedSun.GetValue(null);

        /// <summary>Where the sun that stands still stands. Ask SunStandsStill first.</summary>
        public static void SunPoint(out float latitude, out float longitude)
        {
            object[] point = { 0f, 0f, 0f, 0f };
            sunPoint.Invoke(null, point);
            latitude = (float)point[2]; longitude = (float)point[3];
        }

        /// <summary>The ring of this layer, or null: the switch is off, the sun moves, or the layer is not that of the line.</summary>
        static Ring On(PlanetLayer layer)
        {
            RM_AsteroidLineDef def = Def;
            return RM_BiomesSettings.asteroidLine && def != null && layer != null && layer.Def == def.layer && SunStandsStill ? rings.GetValue(layer, Make) : null;
        }

        static Ring Make(PlanetLayer layer)
        {
            RM_AsteroidLineDef def = Def;
            SunPoint(out float latitude, out float longitude);
            var tiles = new double[layer.TilesCount][];
            for (int i = 0; i < tiles.Length; i++)
            {
                Vector3 v = layer.GetTileCenter(i).normalized;
                tiles[i] = new double[] { v.x, v.y, v.z };
            }
            var ring = new Ring { kernel = new RM_AsteroidLineKernel(tiles, latitude, longitude) };
            ring.line = ring.kernel.Line(def.rocks, def.first);
            var all = new List<int>(ring.line);
            foreach (RM_AsteroidLineDef.Stray s in def.strays) ring.kernel.Add(all, RM_AsteroidLineKernel.Direction(s.latitude, s.longitude), false);
            ring.strays = all.Skip(ring.line.Count).ToList();
            return ring;
        }

        static bool Free(PlanetLayer layer, int tile)
        {
            PlanetTile t = layer.PlanetTileForID(tile);
            return !Find.WorldObjects.AnyWorldObjectAt(t) && TileFinder.IsValidTileForNewSettlement(t);
        }

        /// <summary>The place of the next asteroid: the widest gap of the line, or now and then the place of a stray.</summary>
        static int NextPlace(PlanetLayer layer, Ring ring)
        {
            List<int> strays = ring.strays.Where(t => Free(layer, t)).ToList();
            int gap = ring.kernel.WidestGap(ring.line, t => Free(layer, t), Rand.Range(0, Mathf.Max(1, ring.line.Count)));
            if (strays.Count > 0 && (gap < 0 || Rand.Chance((float)ring.strays.Count / (ring.line.Count + ring.strays.Count)))) return strays.RandomElement();
            return gap;
        }

        /// <summary>False for an asteroid that has left the line. With no line on this planet none has.</summary>
        public static bool InLine(WorldObject o)
        {
            Ring ring = On(o.Tile.Layer);
            return ring == null || ring.line.Contains(o.Tile.tileId) || ring.kernel.OnRing(o.Tile.tileId);
        }

        // ---------------------------------------------------------------- the patches
        static bool NewAsteroid(PlanetLayer layer, ref PlanetTile tile, ref bool __result)
        {
            try
            {
                Ring ring = On(layer);
                if (ring == null) return true;
                int place = NextPlace(layer, ring);
                tile = place < 0 ? PlanetTile.Invalid : layer.PlanetTileForID(place);
                __result = place >= 0;
                return false;
            }
            catch (Exception e)
            {
                Log.ErrorOnce(RM_BiomesMod.LogPrefix + "the line of asteroids found no place; the game takes its own: " + e, 0x524d414c);
                return true;
            }
        }

        static void QuestAsteroid(ref PlanetTile tile, bool __result)
        {
            if (!__result || !tile.Valid) return;
            try
            {
                PlanetLayer layer = tile.Layer;
                Ring ring = On(layer);
                if (ring == null) return;
                Vector3 found = layer.GetTileCenter(tile);
                List<Vector3> homes = Find.Maps.Where(m => m.IsPlayerHome && m.Tile.Valid).Select(m => m.Tile.Layer.GetTileCenter(m.Tile)).ToList();
                if (homes.Count == 0) return;
                float Far(Vector3 a, Vector3 b) => Vector3.Angle(a, b) * Mathf.Deg2Rad * layer.Radius / layer.AverageTileSize;      // as FastTileFinder measures it
                // the game does not say which colony it took, only that its tile is in reach of that one: the new tile is in reach of each that can be it
                List<Vector3> from = homes.Where(h => Far(h, found) <= QuestFar).ToList();
                if (from.Count == 0) return;
                var near = new List<int>();
                for (int i = 0; i < layer.TilesCount; i++)
                {
                    Vector3 at = layer.GetTileCenter(i);
                    if (from.All(h => Far(h, at) >= QuestNear && Far(h, at) <= QuestFar) && ring.kernel.OnRing(i) && Free(layer, i)) near.Add(i);
                }
                if (near.Count > 0) tile = layer.PlanetTileForID(near.RandomElement());
            }
            catch (Exception e)
            {
                Log.ErrorOnce(RM_BiomesMod.LogPrefix + "the asteroid of a quest stays where the game put it: " + e, 0x524d414d);
            }
        }

        static void InspectText(WorldObject __instance, ref string __result)
        {
            try
            {
                Ring ring = On(__instance.Tile.Layer);
                if (ring == null) return;
                int t = __instance.Tile.tileId;
                RM_AsteroidLineDef def = Def;
                string text = InLine(__instance) ? def.inLine : ring.kernel.SunHeight(t) > 0 ? def.outInSun : def.outInDark;
                __result = (__result + "\n" + text).Trim();
            }
            catch (Exception e)
            {
                Log.ErrorOnce(RM_BiomesMod.LogPrefix + "text of an asteroid: " + e, 0x524d414e);
            }
        }

        // ---------------------------------------------------------------- the bridge (jawa/static_call)
        static PlanetLayer Layer => Find.WorldGrid?.FirstLayerOfDef(Def?.layer);

        static string At(PlanetLayer layer, int tile)
        {
            Vector2 at = layer.LongLatOf(tile);
            return string.Format(CultureInfo.InvariantCulture, "{0} {1:0.00} {2:0.00}", tile, at.x, at.y);
        }

        static List<WorldObject> Rocks(PlanetLayer layer) => Find.WorldObjects.AllWorldObjects.Where(o => o.isGeneratedLocation && o.Tile.Layer == layer).ToList();

        /// <summary>One line for the state, then one for each asteroid of the game's generator: tile, longitude, latitude, where it stands, name, ore, last line of its text.</summary>
        public static string Info()
        {
            PlanetLayer layer = Layer;
            Ring ring = On(layer);
            var s = new StringBuilder("switch=" + RM_BiomesSettings.asteroidLine + " sunStandsStill=" + SunStandsStill + " layer=" + (layer == null ? "none" : layer.TilesCount + " tiles"));
            if (layer == null) return s.ToString();
            if (ring != null) s.Append(" line=" + string.Join(",", ring.line) + " strays=" + string.Join(",", ring.strays));
            foreach (WorldObject o in Rocks(layer))
            {
                int t = o.Tile.tileId;
                s.Append("\n" + At(layer, t) + " " + (ring == null ? "off" : ring.line.Contains(t) ? "line" : ring.strays.Contains(t) ? "stray" : "loose")
                         + " | " + o.LabelCap + " | " + ((o as SpaceMapParent)?.preciousResource?.defName ?? "none")
                         + " | " + (o.GetInspectString() ?? "").Split('\n').Last());
            }
            return s.ToString();
        }

        public static string Tiles()
        {
            PlanetLayer layer = Layer;
            return layer == null ? "none" : string.Join("\n", Enumerable.Range(0, layer.TilesCount).Select(i => At(layer, i)));
        }

        /// <summary>Puts the asteroids of this world on the nearest free places and lets the game's generator fill the rest. For the hand-made save.</summary>
        public static string Arrange(string bannedOres)
        {
            PlanetLayer layer = Layer;
            Ring ring = On(layer);
            if (ring == null) return "refused: the line is off here. " + Info();
            var generator = Find.World.GetComponent<WorldComponent_LocationGenerator>();
            if (generator == null || addOne == null) return "refused: the game has no generator of asteroids";
            List<int> places = ring.line.Concat(ring.strays).ToList();
            FieldInfo drawnAt = AccessTools.Field(typeof(WorldObject), "drawPosCacheTick");
            int moved = 0, added = 0;
            foreach (WorldObject o in Rocks(layer))
            {
                if (places.Contains(o.Tile.tileId) || (o as MapParent)?.HasMap == true) continue;
                int from = o.Tile.tileId;
                List<int> free = places.Where(t => Free(layer, t)).ToList();
                if (free.Count == 0) break;
                o.Tile = layer.PlanetTileForID(free.MinBy(t => (float)ring.kernel.Between(from, t)));
                drawnAt?.SetValue(o, -1);      // the game keeps the drawn place until the next tick
                moved++;
            }
            List<WorldObject> old = Rocks(layer);
            for (int i = 0; i < places.Count && places.Any(t => Free(layer, t)); i++) addOne.Invoke(generator, new object[] { layer });
            string[] banned = (bannedOres ?? "").Split(',').Select(b => b.Trim()).ToArray();
            foreach (WorldObject o in Rocks(layer).Except(old))
            {
                added++;
                if (o is SpaceMapParent rock && rock.preciousResource != null && banned.Contains(rock.preciousResource.defName))
                    rock.preciousResource = DefDatabase<GeneratedLocationDef>.AllDefs.First(d => d.worldObjectDef == o.def).preciousResources
                        .Where(r => !banned.Contains(r.defName)).RandomElement();
            }
            return "moved " + moved + ", added " + added + "\n" + Info();
        }
    }
}
