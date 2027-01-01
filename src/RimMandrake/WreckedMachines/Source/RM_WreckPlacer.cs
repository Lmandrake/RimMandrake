// Where wrecks are found (plan.md, order step 5; rule R_placement; bars wreck_is_found and last_repair_needs_component) and the stop
// of the base game's hand-outs (plan.md, order step 6; bar only_by_repair). The decisions are the Verse-free kernel's
// (Kernel/RM_WreckedMachinesPlacement.cs, fuzzed offline by SelfTest/PlacementFuzz.cs); this file reads the map and spawns.
//
// When: once, right after the game generates a new map (a postfix of MapGenerator.GenerateMap). A map in a save is never touched.
// Where: a map that holds rooms of an ancient ruin (a LayoutStructureSketch whose layout's defName starts with one of the def's
// prefixes: Odyssey's ancient ruins and structures, Ideology's and Biotech's ancient complexes) gets its wrecks in those rooms, and
// maybe one Ancient Component. A map with no such room gets, now and then, one wreck among rubble, on open ground that a colonist
// reaches on foot from the map's edge. Nothing reads a biome. Space maps and pocket maps get nothing.
// What: each wreck is the Wrecked level of a line that is on, picked by the line's placementWeight. A layer above changes the
// weights, the counts and the ruin prefixes by patching the defs; this mod does not know.
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.WreckedMachines
{
    /// <summary>The data of placement (Defs/Placement/Placement_WreckedMachines.xml, the def RM_WM_Placement).</summary>
    public class RM_WM_PlacementDef : Def
    {
        /// <summary>A structure whose layout's defName starts with one of these is an ancient ruin.</summary>
        public List<string> ruinLayoutPrefixes = new List<string> { "Ancient" };
        public IntRange wrecksPerRuinMap = new IntRange(1, 3);
        public float componentChancePerRuinMap = 0.5f;
        /// <summary>The ordinary wreck keeps this many cells from the map's edge and from each colonist.</summary>
        public int edgeMargin = 10, clearOfColonists = 12;
        /// <summary>Rubble lies around the ordinary wreck within this radius.</summary>
        public float rubbleRadius = 2.9f;

        public static RM_WM_PlacementDef Current =>
            DefDatabase<RM_WM_PlacementDef>.GetNamedSilentFail("RM_WM_Placement") ?? new RM_WM_PlacementDef { defName = "RM_WM_Placement" };
    }

    public static class RM_WreckPlacer
    {
        /// <summary>The lines as kernel candidates: key, switch, weight.</summary>
        public static List<RM_WreckedMachinesPlacement.Candidate> Table()
        {
            return RM_MachineLines.All.Where(l => l.wrecked != null)
                .Select(l => new RM_WreckedMachinesPlacement.Candidate { line = l.key, on = RM_MachineLines.IsOn(l), weight = l.placementWeight })
                .ToList();
        }

        public static RM_WreckedMachinesPlacement.Rules Rules(RM_WM_PlacementDef d)
        {
            return new RM_WreckedMachinesPlacement.Rules
            {
                wrecksPerRuinMapMin = d.wrecksPerRuinMap.min,
                wrecksPerRuinMapMax = d.wrecksPerRuinMap.max,
                componentChancePerRuinMap = d.componentChancePerRuinMap,
                ordinaryMapChance = WreckedMachinesSettings.ordinaryMapWreckChance,
            };
        }

        /// <summary>The rooms of the ancient ruins on the map.</summary>
        public static List<LayoutRoom> RuinRooms(Map map, RM_WM_PlacementDef d = null)
        {
            d = d ?? RM_WM_PlacementDef.Current;
            var rooms = new List<LayoutRoom>();
            if (map?.layoutStructureSketches == null) return rooms;
            foreach (LayoutStructureSketch s in map.layoutStructureSketches)
            {
                string name = s?.layoutDef?.defName;
                if (name == null || s.structureLayout?.Rooms == null) continue;
                if (!d.ruinLayoutPrefixes.Any(p => !p.NullOrEmpty() && name.StartsWith(p))) continue;
                rooms.AddRange(s.structureLayout.Rooms.Where(r => r?.rects != null && r.rects.Count > 0));
            }
            return rooms;
        }

        public static bool InRuinRoom(Map map, IntVec3 c)
        {
            return RuinRooms(map).Any(r => r.Contains(c));
        }

        /// <summary>Space maps and pocket maps hold no wreck.</summary>
        public static bool Skips(Map map)
        {
            if (map == null || map.IsPocketMap) return true;
            if (map.TileInfo?.Layer?.Def != null && map.TileInfo.Layer.Def.isSpace) return true;
            return map.Biome != null && map.Biome.inVacuum;
        }

        /// <summary>Place what the kernel's plan says on a map the game has just generated. Seeded by the world and the tile, so one tile
        /// always gets the same plan.</summary>
        public static void Place(Map map)
        {
            if (Skips(map)) return;
            RM_WM_PlacementDef d = RM_WM_PlacementDef.Current;
            List<LayoutRoom> rooms = RuinRooms(map, d);
            bool enemyBase = map.Parent is Settlement s && s.Faction != null && s.Faction != Faction.OfPlayer;
            Rand.PushState(Gen.HashCombineInt(Find.World?.info?.Seed ?? 0, Gen.HashCombineInt(map.Tile.GetHashCode(), 0x57A3C)));
            try
            {
                RM_WreckedMachinesPlacement.Plan plan = RM_WreckedMachinesPlacement.PlanFor(rooms.Count, WreckedMachinesSettings.placeInRuins,
                    WreckedMachinesSettings.placeOnOrdinaryMaps && !enemyBase, Table(), Rules(d), () => Rand.Value);
                if (rooms.Count > 0) PlaceInRuins(map, rooms, plan);
                else if (plan.ordinaryWreck != null) PlaceOrdinary(map, d, plan.ordinaryWreck);
            }
            finally
            {
                Rand.PopState();
            }
        }

        private static ThingDef WreckOf(string key) => RM_MachineLines.ByKey(key)?.wrecked;

        private static void PlaceInRuins(Map map, List<LayoutRoom> rooms, RM_WreckedMachinesPlacement.Plan plan)
        {
            var free = rooms.InRandomOrder().ToList();
            foreach (string key in plan.ruinWrecks)
            {
                ThingDef def = WreckOf(key);
                if (def == null) continue;
                Rot4 rot = def.rotatable ? Rot4.Random : def.defaultPlacingRot;
                for (int i = 0; i < free.Count; i++)
                {
                    if (!free[i].TryGetRandomCellInRoom(def, map, out IntVec3 cell, rot, 1)) continue;
                    GenSpawn.Spawn(ThingMaker.MakeThing(def), cell, map, rot);
                    free.RemoveAt(i);   // one wreck a room
                    break;
                }
            }
            ThingDef comp = DefDatabase<ThingDef>.GetNamedSilentFail(RM_MachineLines.AncientComponent);
            for (int n = 0; n < plan.components && comp != null; n++)
                foreach (LayoutRoom room in rooms.InRandomOrder())
                {
                    if (!room.TryGetRandomCellInRoom(map, out IntVec3 cell, 1, 0, c => c.Standable(map) && c.GetFirstItem(map) == null)) continue;
                    GenSpawn.Spawn(ThingMaker.MakeThing(comp), cell, map);
                    break;
                }
        }

        private static void PlaceOrdinary(Map map, RM_WM_PlacementDef d, string key)
        {
            ThingDef def = WreckOf(key);
            if (def == null) return;
            Rot4 rot = def.rotatable ? Rot4.Random : def.defaultPlacingRot;
            List<IntVec3> colonists = map.mapPawns.FreeColonistsSpawned.Select(p => p.Position).ToList();
            CellRect inner = CellRect.WholeMap(map).ContractedBy(d.edgeMargin);
            TraverseParms walk = TraverseParms.For(TraverseMode.PassDoors);
            bool Fits(IntVec3 c)
            {
                if (!inner.Contains(c) || !GenSpawn.CanSpawnAt(def, c, map, rot, false)) return false;
                CellRect footprint = GenAdj.OccupiedRect(c, rot, def.size);
                foreach (IntVec3 f in footprint)
                {
                    if (!f.InBounds(map) || !f.Standable(map) || f.GetEdifice(map) != null || f.GetTerrain(map).IsWater) return false;
                    if (f.Roofed(map) && f.GetRoof(map).isThickRoof) return false;
                }
                foreach (IntVec3 p in colonists) if (p.InHorDistOf(c, d.clearOfColonists)) return false;
                if (!map.reachability.CanReachMapEdge(c, walk)) return false;

                // Leave one guaranteed patch beyond the footprint, where spawning the wreck cannot wipe it.
                ThingDef rubble = ThingDefOf.Filth_RubbleBuilding;
                foreach (IntVec3 nearby in GenRadial.RadialCellsAround(c, d.rubbleRadius, false))
                    if (!footprint.Contains(nearby) && nearby.InBounds(map) && nearby.Standable(map)
                        && (nearby.GetFirstThing(map, rubble) != null || FilthMaker.TryMakeFilth(nearby, map, rubble)))
                        return true;
                return false;
            }
            if (!CellFinderLoose.TryGetRandomCellWith(Fits, map, 2000, out IntVec3 cell)) return;
            GenSpawn.Spawn(ThingMaker.MakeThing(def), cell, map, rot);
            foreach (IntVec3 c in GenRadial.RadialCellsAround(cell, d.rubbleRadius, true))
                if (c.InBounds(map) && c.Standable(map) && Rand.Chance(0.6f))
                    FilthMaker.TryMakeFilth(c, map, ThingDefOf.Filth_RubbleBuilding);
        }


        /// <summary>The proof's placement list: "PLACE <def> | where <ruin|ordinary>", read from the switches now.</summary>
        public static IEnumerable<string> PlacementLines()
        {
            foreach (var row in RM_WreckedMachinesPlacement.PlacementList(Table(), WreckedMachinesSettings.placeInRuins, WreckedMachinesSettings.placeOnOrdinaryMaps,
                Rules(RM_WM_PlacementDef.Current)))
            {
                string def = row.Key == RM_WreckedMachinesPlacement.ComponentRow ? row.Key : WreckOf(row.Key)?.defName;
                if (def != null) yield return "PLACE " + def + " | where " + row.Value;
            }
        }
    }

    /// <summary>While a line is on, its Original carries none of the tags by which reward makers and traders choose things
    /// (thingSetMakerTags, tradeTags), so a quest or a trader never picks it and then loses it to Patch_NoAncientHandouts; a line
    /// switched off gets its Original's tags back, as loaded. Re-derived from the captured tags on every Apply.</summary>
    public static class RM_HandoutTags
    {
        private static readonly Dictionary<ThingDef, KeyValuePair<List<string>, List<string>>> Shipped =
            new Dictionary<ThingDef, KeyValuePair<List<string>, List<string>>>();

        public static void Capture()
        {
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
                if (l.original != null && !Shipped.ContainsKey(l.original))
                    Shipped[l.original] = new KeyValuePair<List<string>, List<string>>(
                        l.original.thingSetMakerTags?.ToList(), l.original.tradeTags?.ToList());
        }

        public static void Apply()
        {
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
            {
                if (l.original == null || !Shipped.TryGetValue(l.original, out var tags)) continue;
                bool on = RM_MachineLines.IsOn(l);
                l.original.thingSetMakerTags = tags.Key == null ? null : on ? new List<string>() : tags.Key.ToList();
                l.original.tradeTags = tags.Value == null ? null : on ? new List<string>() : tags.Value.ToList();
            }
        }
    }

    /// <summary>A new map gets its wrecks once, when the game has finished generating it.</summary>
    [HarmonyPatch(typeof(MapGenerator), nameof(MapGenerator.GenerateMap))]
    [RimMandrake.Shared.PatchFeature("Wrecks lie in ancient ruins and now and then on a new map")]
    public static class Patch_PlaceWrecks
    {
        public static void Postfix(Map __result)
        {
            if (__result == null) return;
            try
            {
                RM_WreckPlacer.Place(__result);
            }
            catch (System.Exception e)
            {
                Log.Warning("[Wrecked Machines] could not place wrecks on the new map: " + e);
            }
        }
    }

    /// <summary>The base game's reward, loot and trader generators hand out no working ancient machine and no Ancient Component
    /// (bar only_by_repair; the kernel's StripsHandout). Every such generator ends in ThingSetMaker.Generate(parms): quest rewards,
    /// map loot lists that name the machines by defName (Ideology, Odyssey, Anomaly) and trader stock (ThingSetMakerDefOf.TraderStock).
    /// A minified machine is read by what it holds.</summary>
    [HarmonyPatch(typeof(ThingSetMaker), nameof(ThingSetMaker.Generate), new[] { typeof(ThingSetMakerParams) })]
    [RimMandrake.Shared.PatchFeature("No generator hands out a working ancient machine or an Ancient Component")]
    public static class Patch_NoAncientHandouts
    {
        public static void Postfix(List<Thing> __result)
        {
            if (__result == null || __result.Count == 0) return;
            __result.RemoveAll(Strips);
        }

        public static bool Strips(Thing t)
        {
            ThingDef def = (t as MinifiedThing)?.InnerThing?.def ?? t?.def;
            if (def == null) return false;
            RM_MachineLineDef line = RM_MachineLines.LineOf(def, out int level);
            return RM_WreckedMachinesPlacement.StripsHandout(def.defName == RM_MachineLines.AncientComponent, line != null, level,
                line != null && RM_MachineLines.IsOn(line));
        }
    }
}

namespace RimMandrake.WreckedMachines
{
    /// <summary>A relic's value is left out of colony wealth (0.2.0 bar "A relic brings no raids"): after the game has counted a
    /// map's wealth, what it counted for Wrecked, Kludged and Refurbished machines of a line is taken out again, standing
    /// (buildings) or minified (items). The machine keeps its market value for trade. Rule: RM_WreckedMachinesLights.OutOfWealth.</summary>
    [HarmonyPatch(typeof(WealthWatcher), nameof(WealthWatcher.ForceRecount))]
    [RimMandrake.Shared.PatchFeature("A relic's value is left out of colony wealth")]
    public static class Patch_RelicWealth
    {
        private static readonly AccessTools.FieldRef<WealthWatcher, float> Items = AccessTools.FieldRefAccess<WealthWatcher, float>("wealthItems");
        private static readonly AccessTools.FieldRef<WealthWatcher, float> Buildings = AccessTools.FieldRefAccess<WealthWatcher, float>("wealthBuildings");
        private static readonly AccessTools.FieldRef<WealthWatcher, Map> MapOf = AccessTools.FieldRefAccess<WealthWatcher, Map>("map");
        private static readonly List<Thing> tmp = new List<Thing>();

        public static bool IsRelic(ThingDef def)
        {
            RM_MachineLineDef line = RM_MachineLines.LineOf(def, out int level);
            return RM_WreckedMachinesLights.OutOfWealth(WreckedMachinesSettings.relicsOutOfWealth, line != null, level);
        }

        /// <summary>What the game's own count holds for relics on this map: standing ones of the player (buildings) and minified
        /// ones anywhere the game counts items (on the ground unfogged, carried, stored).</summary>
        public static void Sum(Map map, out float buildings, out float items, out int count)
        {
            buildings = 0f; items = 0f; count = 0;
            if (map == null || !WreckedMachinesSettings.relicsOutOfWealth) return;
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
                foreach (ThingDef d in new[] { l.wrecked, l.kludged, l.refurbished })
                {
                    if (d == null || !IsRelic(d)) continue;
                    foreach (Thing t in map.listerThings.ThingsOfDef(d))
                        if (t.Faction == Faction.OfPlayer) { buildings += t.GetStatValue(StatDefOf.MarketValueIgnoreHp); count++; }
                }
            tmp.Clear();
            ThingOwnerUtility.GetAllThingsRecursively(map, ThingRequest.ForGroup(ThingRequestGroup.MinifiedThing), tmp, false, WealthWatcher.WealthItemsFilter);
            foreach (Thing t in tmp)
                if (t is MinifiedThing m && m.InnerThing != null && IsRelic(m.InnerThing.def) && t.SpawnedOrAnyParentSpawned && !t.PositionHeld.Fogged(map))
                { items += t.MarketValue * t.stackCount; count++; }
            tmp.Clear();
        }

        public static void Postfix(WealthWatcher __instance, bool allowDuringInit)
        {
            if (!allowDuringInit && Verse.Current.ProgramState != ProgramState.Playing) return;   // the game counted nothing
            if (!WreckedMachinesSettings.relicsOutOfWealth) return;
            try
            {
                Sum(MapOf(__instance), out float b, out float i, out int _);
                Buildings(__instance) = System.Math.Max(0f, Buildings(__instance) - b);
                Items(__instance) = System.Math.Max(0f, Items(__instance) - i);
            }
            catch (System.Exception e)
            {
                Log.WarningOnce("[Wrecked Machines] could not leave relics out of the colony wealth: " + e, 77120901);
            }
        }
    }
    /// <summary>A relic carried home in a caravan is left out of the caravan's wealth too, so the walk home with a wreck draws
    /// no stronger ambush. Mirrors Caravan.PlayerWealthForStoryteller: inventory value times 0.7.</summary>
    [HarmonyPatch(typeof(RimWorld.Planet.Caravan), nameof(RimWorld.Planet.Caravan.PlayerWealthForStoryteller), MethodType.Getter)]
    [RimMandrake.Shared.PatchFeature("A relic in a caravan is left out of the caravan's wealth")]
    public static class Patch_RelicCaravanWealth
    {
        public static float Relics(RimWorld.Planet.Caravan caravan)
        {
            float sum = 0f;
            if (caravan == null || !caravan.IsPlayerControlled || !WreckedMachinesSettings.relicsOutOfWealth) return 0f;
            foreach (Pawn p in caravan.PawnsListForReading)
            {
                if (p.inventory == null) continue;
                foreach (Thing t in p.inventory.innerContainer)
                    if (t is MinifiedThing m && m.InnerThing != null && Patch_RelicWealth.IsRelic(m.InnerThing.def))
                        sum += t.MarketValue * t.stackCount;
            }
            return sum;
        }

        public static void Postfix(RimWorld.Planet.Caravan __instance, ref float __result)
        {
            try
            {
                float r = Relics(__instance);
                if (r > 0f) __result = System.Math.Max(0f, __result - r * 0.7f);
            }
            catch (System.Exception e)
            {
                Log.WarningOnce("[Wrecked Machines] could not take relics out of a caravan's wealth: " + e, 0x52C4A1);
            }
        }
    }
}
