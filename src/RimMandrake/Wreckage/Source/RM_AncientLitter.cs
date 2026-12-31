using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.Wreckage
{
    // RIMMANDRAKE_TURN_OFF_THE_BASE_GAME_S_ANCIENT_OBJECTS_ON. No new map shows the base game's old Earth scenery (pipelines, cars, tanks,
    // vending machines, dead war machines). Two acts, both while a map is made:
    //   1. a gen step that lays nothing but such things does not run (RM_AncientLitterDef.skipSteps);
    //   2. a sweep takes out what the other makers lay (ruin layouts, prefabs, sites, orbital maps, roads, tile mutators).
    // The rule names what STAYS (kept), not what goes: a building of the game or its expansions with "Ancient" in its defName goes unless
    // a row keeps it, so an object that a game update adds is off from its first day.
    // The data is Defs/RM_AncientLitterDefs/RM_AncientLitter.xml. All of it is names in text: a name that is not loaded is skipped.
    public class RM_AncientKept
    {
        [NoTranslate] public string thing;
        [NoTranslate] public string why;
    }

    // The mark on the world map that promises old things to strip, and the wreck field of ours that keeps the promise.
    public class RM_SalvagePlace
    {
        [NoTranslate] public string mutator;
        [NoTranslate] public string step;
    }

    public class RM_AncientLitterDef : Def
    {
        [NoTranslate] public List<string> skipSteps = new List<string>();
        [NoTranslate] public List<string> dangerSteps = new List<string>();
        [NoTranslate] public List<string> wallSteps = new List<string>();
        [NoTranslate] public List<string> relicSteps = new List<string>();
        [NoTranslate] public List<string> relicThings = new List<string>();
        [NoTranslate] public List<string> alsoLitter = new List<string>();
        public List<RM_AncientKept> kept = new List<RM_AncientKept>();
        public List<RM_SalvagePlace> salvagePlaces = new List<RM_SalvagePlace>();

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            foreach (RM_AncientKept k in kept)
                if (k.thing.NullOrEmpty() || k.why.NullOrEmpty()) yield return "a kept object needs its name and the reason: " + k.thing;
        }
    }

    [StaticConstructorOnStartup]
    public static class RM_AncientLitter
    {
        private static readonly RM_AncientLitterDef def = DefDatabase<RM_AncientLitterDef>.GetNamedSilentFail("RM_AncientLitter");
        private static readonly List<ThingDef> litter = new List<ThingDef>();
        private static readonly HashSet<ThingDef> relics = new HashSet<ThingDef>();

        static RM_AncientLitter()
        {
            if (def == null) return;
            var kept = new HashSet<string>(def.kept.Select(k => k.thing));
            var also = new HashSet<string>(def.alsoLitter);
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                bool building = d.category == ThingCategory.Building && !d.IsFrame && !d.IsBlueprint;
                bool official = d.modContentPack != null && d.modContentPack.IsOfficialMod;
                if (RM_WreckageKernel.IsAncientLitter(d.defName, building, official, kept, also)) litter.Add(d);
            }
            relics.AddRange(litter.Where(d => def.relicThings.Contains(d.defName)));
        }

        public static bool SweepOn => def != null && RM_WreckageSettings.noAncientLitter;

        /// <summary>The objects that the sweep takes out under the settings of this moment.</summary>
        public static IEnumerable<ThingDef> Litter => litter.Where(d => !RM_WreckageSettings.mechanitorRelic || !relics.Contains(d));

        public static bool Skips(GenStepDef step)
        {
            if (def == null || step?.defName == null) return false;
            return RM_WreckageSettings.noAncientLitter && def.skipSteps.Contains(step.defName)
                || RM_WreckageSettings.noAncientDangers && def.dangerSteps.Contains(step.defName)
                || RM_WreckageSettings.noWallScraps && def.wallSteps.Contains(step.defName)
                || RM_WreckageSettings.noAncientLitter && !RM_WreckageSettings.mechanitorRelic && def.relicSteps.Contains(step.defName);
        }

        /// <summary>The steps of one map: without the ones that lay old scenery, with the sweep, and with our own wrecks where the tile's mark promises them.</summary>
        public static IEnumerable<GenStepWithParams> StepsFor(IEnumerable<GenStepWithParams> steps, Map map)
        {
            if (def == null) return steps;
            List<GenStepWithParams> list = steps.Where(s => !Skips(s.def)).ToList();
            if (!RM_WreckageSettings.noAncientLitter) return list;
            if (!map.IsPocketMap && map.Tile.Valid)
                foreach (RM_SalvagePlace p in def.salvagePlaces)
                    if (map.TileInfo.Mutators.Any(m => m.defName == p.mutator)) Add(list, p.step);
            Add(list, "RM_AncientSweep");
            Add(list, "RM_AncientSweep_Last");
            return list;
        }

        private static void Add(List<GenStepWithParams> list, string name)
        {
            GenStepDef step = DefDatabase<GenStepDef>.GetNamedSilentFail(name);
            if (step != null && !list.Any(s => s.def == step)) list.Add(new GenStepWithParams(step, default));
        }

        /// <summary>The wrecks that suit this map: those of its biome's own field, else the general list. Empty when neither is loaded.</summary>
        public static List<RM_WreckFieldEntry> WrecksOf(Map map)
        {
            foreach (GenStepDef s in map.Biome.extraGenSteps)
                if (s.genStep is RM_GenStep_WreckField f && f.wrecks.Any(Fits)) return f.wrecks.Where(Fits).ToList();
            RM_WreckListDef any = DefDatabase<RM_WreckListDef>.GetNamedSilentFail("RM_WreckList_AnyLand");
            return any == null ? new List<RM_WreckFieldEntry>() : any.wrecks.Where(Fits).ToList();
        }

        private static bool Fits(RM_WreckFieldEntry w) => w.thing != null && w.weight > 0f;
    }

    // Every map goes through here: a colony, a site, a map under a map, an orbital map, a tile that a ship lands on.
    [HarmonyPatch(typeof(MapGenerator), nameof(MapGenerator.GenerateContentsIntoMap))]
    public static class RM_Patch_AncientSteps
    {
        public static void Prefix(ref IEnumerable<GenStepWithParams> genStepDefs, Map map)
        {
            genStepDefs = RM_AncientLitter.StepsFor(genStepDefs, map);
        }
    }

    // Takes the old scenery out. It runs twice: before the fog, and after the steps that sites and mutators run last.
    // Under the open sky a few of the emptied spots get a wreck of ours, so that a place with a story still has something to strip.
    public class RM_GenStep_AncientSweep : GenStep
    {
        private const int Near = 5;

        public override int SeedPart => 748201963;

        public override void Generate(Map map, GenStepParams parms)
        {
            if (!RM_AncientLitter.SweepOn) return;
            var open = new List<IntVec3>();
            foreach (ThingDef d in RM_AncientLitter.Litter)
                foreach (Thing t in map.listerThings.ThingsOfDef(d).ToList())
                {
                    if (t.Faction == Faction.OfPlayerSilentFail) continue;      // what the clan brought or owns is the clan's
                    if (!t.Position.Roofed(map)) open.Add(t.Position);
                    t.Destroy();
                }
            if (map.IsPocketMap || !map.Tile.Valid || map.Tile.LayerDef.isSpace || !RM_WreckageSettings.wreckFields) return;
            List<RM_WreckFieldEntry> wrecks = RM_AncientLitter.WrecksOf(map);
            int want = wrecks.Count == 0 ? 0 : RM_WreckageKernel.WrecksForSwept(open.Count, RM_WreckageSettings.wreckDensity);
            foreach (IntVec3 spot in open.InRandomOrder())
            {
                if (want <= 0) return;
                ThingDef wreck = wrecks.RandomElementByWeight(w => w.weight).thing;
                if (CellFinder.TryFindRandomCellNear(spot, map, Near, c => c.InBounds(map) && !c.Roofed(map) && RM_GenStep_WreckField.CanStand(wreck, c, map, out _), out IntVec3 at, 40)
                    && RM_GenStep_WreckField.TryStand(wreck, at, map)) want--;
            }
        }
    }

    // A wreck field that belongs to a mark on the world map and not to a biome: it lays the wrecks that suit the map.
    public class RM_GenStep_PlaceSalvage : RM_GenStep_WreckField
    {
        public override void Generate(Map map, GenStepParams parms)
        {
            wrecks = RM_AncientLitter.WrecksOf(map);
            base.Generate(map, parms);
        }
    }

    // What a live proof reads and stages. Changes no rule.
    public static class RM_AncientLitterReadout
    {
        private static string Count(Map map) => string.Join(";", map.listerThings.AllThings
            .Where(t => t.def.category == ThingCategory.Building && t.def.building != null && !t.def.building.isNaturalRock && !(t is Mineable))
            .GroupBy(t => t.def.defName).OrderBy(g => g.Key)
            .Select(g => g.Key + ":" + g.Count() + ":" + g.Count(t => t.Position.Roofed(map))));

        /// <summary>"defName:count:indoors;..." of every building on the current map that is no natural rock.</summary>
        public static string Buildings() => Count(Find.CurrentMap);

        /// <summary>The same for each map under the current one: it opens every way down, counts, and closes it again.</summary>
        public static string Below()
        {
            var said = new List<string>();
            foreach (MapPortal way in Find.CurrentMap.listerThings.AllThings.OfType<MapPortal>().Where(p => !(p is PocketMapExit)).ToList())
            {
                Map below = way.GetOtherMap();
                if (below == null) continue;
                said.Add(way.def.defName + "=" + Count(below));
                if (below.IsPocketMap) PocketMapUtility.DestroyPocketMap(below);
            }
            return string.Join("|", said);
        }

        /// <summary>"id:tile:layer:quest state:site part,...;..." of the sites on the planet that a quest made.</summary>
        public static string QuestSites() => string.Join(";", Find.WorldObjects.Sites.Select(s => new { s, q = Find.QuestManager.QuestsListForReading
            .FirstOrDefault(q => q.QuestLookTargets.Any(t => t.WorldObject == s)) }).Where(x => x.q != null).Select(x => x.s.ID + ":" + x.s.Tile.tileId + ":"
            + x.s.Tile.LayerDef.defName + ":" + x.q.root.defName + ":" + x.q.State + ":" + string.Join(",", x.s.parts.Select(p => p.def.defName))));

        /// <summary>The objects that the rule takes out now, and the steps that do not run now.</summary>
        public static string Rule() => string.Join(" ", RM_AncientLitter.Litter.Select(d => d.defName)) + " | "
            + string.Join(" ", DefDatabase<GenStepDef>.AllDefsListForReading.Where(RM_AncientLitter.Skips).Select(s => s.defName));

        private static PlanetLayer LayerOf(string name) => Find.WorldGrid.PlanetLayers.Values.FirstOrDefault(l => l.Def.defName == name);

        /// <summary>Takes away every world object of a tile that holds no map, so that the same tile can be made again.</summary>
        public static string ClearTile(int tile, string layer)
        {
            List<WorldObject> there = Find.WorldObjects.AllWorldObjects.Where(o => o.Tile.tileId == tile && o.Tile.Layer == LayerOf(layer) && !(o is MapParent p && p.HasMap)).ToList();
            foreach (WorldObject o in there) o.Destroy();
            return "ok " + there.Count;
        }

        /// <summary>Makes a site of one kind on a tile of a layer; the map comes when the tile is entered.</summary>
        public static string MakeSite(string sitePart, int tile, string layer, string faction)
        {
            SitePartDef part = DefDatabase<SitePartDef>.GetNamedSilentFail(sitePart);
            PlanetLayer on = LayerOf(layer);
            if (part == null || on == null) return "ERR no site part " + sitePart + " or no layer " + layer;
            Faction who = Find.FactionManager.AllFactions.FirstOrDefault(f => f.def.defName == faction);
            // a debug world without that faction: the camp of any other people is laid by the same steps
            if (who == null && faction.Length > 0) who = Find.FactionManager.AllFactions.FirstOrDefault(f => !f.IsPlayer && !f.Hidden && f.def.humanlikeFaction);
            Site site = SiteMaker.MakeSite(part, new PlanetTile(tile, on), who, true, 400f, on.Def.isSpace ? DefDatabase<WorldObjectDef>.GetNamedSilentFail("SpaceSite") : null);
            Find.WorldObjects.Add(site);
            return "ok " + site.ID + " size " + site.PreferredMapSize.x;
        }

        /// <summary>The same for a world object that brings a map of its own, such as an asteroid.</summary>
        public static string MakeObject(string worldObject, int tile, string layer)
        {
            WorldObjectDef d = DefDatabase<WorldObjectDef>.GetNamedSilentFail(worldObject);
            PlanetLayer on = LayerOf(layer);
            if (d == null || on == null) return "ERR no world object " + worldObject + " or no layer " + layer;
            WorldObject o = WorldObjectMaker.MakeWorldObject(d);
            o.Tile = new PlanetTile(tile, on);
            if (o is ResourceAsteroidMapParent rock) rock.preciousResource = ThingDefOf.MineableSteel;     // the game names an ore before it lays one
            Find.WorldObjects.Add(o);
            return "ok " + o.ID;
        }
    }
}
