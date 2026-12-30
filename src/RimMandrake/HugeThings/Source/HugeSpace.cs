using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.HugeThings
{
    /// <summary>What a plant kind is to the reserved room: read once per def.</summary>
    public sealed class PlantRoomInfo
    {
        /// <summary>Drawn side in cells at full growth.</summary>
        public float side;

        /// <summary>Huge and signed up: it reserves room.</summary>
        public bool reserves;

        /// <summary>Drawn width of the crown in cells at full growth, before spacing.</summary>
        public float crown;

        public RM_HugePlantExtension ext;

        private float boundScale = -1f, bound;

        /// <summary>How far its full-grown trunk can reach at this trunk setting; 0 = its trunk is its own cell.</summary>
        public float TrunkBound(float blockScale)
        {
            if (boundScale == blockScale) return bound;
            boundScale = blockScale;
            return bound = !ext.keepTrunkClear || !ext.blockingSupported ? 0f
                : HugeSpaceRule.TrunkBound(ext.Union.Mask(ext.measuredSize, wholeQuad: true).Contact, ext.measuredSize, side, blockScale);
        }
    }

    /// <summary>
    /// The room that every huge plant of one map reserves (owner, 2026-12-29). The rule and its cost stand in Kernel/RM_HugeSpaceKernel.cs.
    ///
    /// WHERE IT HOLDS. The game asks one question before it puts a plant in a cell: PlantUtility.CanEverPlantAt. A new map, wild regrowth, a
    /// sowing colonist, a replanted tree, a seed, a spreading subplant and our own sowers all ask it, so the room is kept there, once
    /// (Patch_CanEverPlantAt_Room). Three things that question cannot settle are settled here:
    ///  * a new map is filled cell by cell in random order, so grass and shrubs would take every place before a giant comes: while the map is
    ///    being made a giant may come up anywhere, the higher rank of two that meet keeps the place (HugeSpaceRule.Rank), what may not stand
    ///    there goes, and the freed cells are offered again (MakeRoom, Refill);
    ///  * a map maker that spawns a plant without asking: one pass over the giants when the map is ready (MapGenerated);
    ///  * a living map: a sprout may come up among shrubs; as its crown grows over them they die in its shade (Shade).
    /// A plant that a person sowed, and a plant that is not in the biome's wild list, is never taken away.
    /// Nothing is saved: the rooms are made again from the plants.
    /// </summary>
    public class MapComponent_HugeSpace : MapComponent
    {
        /// <summary>Plants that one giant shades to death in one of its long ticks (2000 ticks): an old map changes slowly.</summary>
        public const int ShadedPerLongTick = 2;

        /// <summary>A giant that comes up in the refill may clear a shrub under it, whose cell is offered once more.</summary>
        private const int RefillRounds = 2;

        private static readonly Dictionary<ThingDef, PlantRoomInfo> infos = new Dictionary<ThingDef, PlantRoomInfo>();
        private static Map lastMap;
        private static MapComponent_HugeSpace lastSpace;

        private HugeSpaceIndex index;
        private readonly Dictionary<int, CompHugeFootprint> giants = new Dictionary<int, CompHugeFootprint>();
        private HashSet<ThingDef> wild;
        private readonly List<IntVec3> freed = new List<IntVec3>();

        /// <summary>The game's own plant step draws kinds for this map now: a giant's kind is then drawn as if no wild giant stood near.</summary>
        public bool drawing;
        private int clearedGiants, clearedSmall, shaded, refilled;

        /// <summary>Milliseconds that the game's plant step took for this map, with the refill, and that the last pass took.</summary>
        public long plantStepMs, lastPassMs;

        public MapComponent_HugeSpace(Map map) : base(map) { }

        private HugeSpaceIndex Index => index ?? (index = new HugeSpaceIndex(map.Size.x, map.Size.z));

        public static bool Active => RM_HugeThingsSettings.PlantRoomActive;

        public static MapComponent_HugeSpace For(Map map)
        {
            if (map == null) return null;
            if (lastMap != map || lastSpace == null)
            {
                lastSpace = map.GetComponent<MapComponent_HugeSpace>();
                lastMap = map;
            }
            return lastSpace;
        }

        public static PlantRoomInfo Info(ThingDef def)
        {
            if (infos.TryGetValue(def, out PlantRoomInfo i)) return i;
            i = new PlantRoomInfo { side = (def.graphicData?.drawSize.x ?? 1f) * def.plant.visualSizeRange.max, ext = def.GetModExtension<RM_HugePlantExtension>() };
            i.crown = i.ext == null ? i.side : i.ext.CrownWidth(i.side);
            i.reserves = i.ext != null && i.side >= HugeSpaceRule.HugeSide - 0.001f;
            infos[def] = i;
            return i;
        }

        private static float LowMax(PlantRoomInfo i) => i.ext.underCrownMaxSize > 0f ? i.ext.underCrownMaxSize : HugeSpaceRule.DefaultLowMax(i.side);

        private static float Radius(PlantRoomInfo i) => HugeSpaceRule.Radius(i.crown, i.ext.spacing, RM_HugeThingsSettings.plantRoomScale);

        /// <summary>True for a kind that grows wild on this map by itself. Every other plant was put there on purpose.</summary>
        private bool Wild(ThingDef def)
        {
            if (wild == null)
            {
                wild = new HashSet<ThingDef>(map.wildPlantSpawner.AllWildPlants);
                wild.UnionWith(map.wildPlantSpawner.MutatorWildPlants);
            }
            return wild.Contains(def);
        }

        private bool MayGo(Plant p) => p != null && !p.Destroyed && p.Spawned && !p.sown && p.def.destroyable && Wild(p.def)
            && p.def.plant.treeCategory != TreeCategory.Super;

        // ---- the rooms -------------------------------------------------------------------------------------------------------

        public void Register(CompHugeFootprint c)
        {
            PlantRoomInfo i = Info(c.parent.def);
            if (!i.reserves) return;
            giants[c.OwnerId] = c;
            Index.Add(RoomOf(c, i));
        }

        public void Deregister(CompHugeFootprint c)
        {
            giants.Remove(c.OwnerId);
            index?.Remove(c.OwnerId);
        }

        private HugeRoom RoomOf(CompHugeFootprint c, PlantRoomInfo i) => new HugeRoom
        {
            Id = c.OwnerId, X = c.parent.Position.x, Z = c.parent.Position.z, Side = i.side, Crown = i.crown / 2f, Radius = Radius(i), LowMax = LowMax(i),
            Rank = RankAt(c.parent.def, i, c.parent.Position, c.Plant.sown),
            Trunk = i.ext.keepTrunkClear ? c.GroundKeys(fullGrown: true) : new List<long>(),
        };

        /// <summary>The draw is the cell's own number, so the rank of a plant is known before it is made (Loses).</summary>
        private float RankAt(ThingDef def, PlantRoomInfo i, IntVec3 c, bool sown)
            => HugeSpaceRule.Rank(Radius(i), sown || !Wild(def), Rand.ValueSeeded(Gen.HashCombineInt(map.uniqueID, map.cellIndices.CellToIndex(c))));

        private RoomVerdict AskHuge(ThingDef def, PlantRoomInfo i, IntVec3 c, float minRank, out HugeRoom blocker)
        {
            float far = i.TrunkBound(RM_HugeThingsSettings.plantTrunkScale);
            if (far <= 0f) return index.AskHuge(c.x, c.z, Radius(i), i.side, LowMax(i), minRank, out blocker);
            return index.AskHuge(c.x, c.z, Radius(i), i.side, LowMax(i), minRank, out blocker, far, () => CompHugeFootprint.FullGrownGroundKeys(def, i.ext, c));
        }

        /// <summary>While a map is being made: this wild giant would go again at once (MakeRoom), so it is not made. Making and removing them took
        /// three quarters of the plant step of a crowded map.</summary>
        public bool Loses(ThingDef def, IntVec3 c)
        {
            PlantRoomInfo i = Info(def);
            if (!Active || !drawing || index == null || !i.reserves || !Wild(def)) return false;
            if (AskHuge(def, i, c, RankAt(def, i, c, false), out _) == RoomVerdict.Free) return false;
            freed.Add(c);
            clearedGiants++;
            return true;
        }

        /// <summary>Mod Settings changed: every room is measured again.</summary>
        public static void RebuildAllMaps()
        {
            if (Current.Game == null) return;
            foreach (Map m in Find.Maps)
            {
                MapComponent_HugeSpace s = For(m);
                if (s == null) continue;
                s.index = null;
                foreach (CompHugeFootprint c in new List<CompHugeFootprint>(s.giants.Values)) s.Register(c);
            }
        }

        // ---- the question ----------------------------------------------------------------------------------------------------

        /// <summary>May this kind stand here, as far as the rooms go? blocker: the giant in the way.</summary>
        public RoomVerdict Ask(ThingDef def, IntVec3 c, out Plant blocker)
        {
            blocker = null;
            if (index == null || index.Count == 0) return RoomVerdict.Free;
            PlantRoomInfo i = Info(def);
            RoomVerdict v;
            if (i.reserves)
            {
                // while the game's plant step draws, only a plant that was put there on purpose is in the way: the kind is drawn as the biome's
                // list weighs it, and MakeRoom then settles who stays. Refused here, the kinds would hand their share to the widest ones. Every
                // other asker, a sower of ours on a new map too, gets the whole answer.
                v = AskHuge(def, i, c, drawing ? HugeSpaceRule.Placed : float.MinValue, out HugeRoom by);
                if (by != null && giants.TryGetValue(by.Id, out CompHugeFootprint g)) blocker = g.Plant;
                return v;
            }
            return index.AskSmall(c.x, c.z, i.side);
        }

        public Plant Over(IntVec3 c)
        {
            HugeRoom r = index?.Over(c.x, c.z);
            return r != null && giants.TryGetValue(r.Id, out CompHugeFootprint g) ? g.Plant : null;
        }

        // ---- a new map -------------------------------------------------------------------------------------------------------

        /// <summary>While a map is being made: a giant came up. If a giant of higher rank is in its way it goes again; else it stands, and what may
        /// not stand in its room goes. Each cell that comes free is kept for Refill.</summary>
        public void MakeRoom(Plant p)
        {
            if (!Active || index == null || !p.Spawned || !index.TryGet(p.thingIDNumber, out HugeRoom r)) return;
            List<HugeRoom> rivals = index.Meeting(r);
            if (MayGo(p) && (rivals.Exists(o => o.Rank > r.Rank || o.Rank == r.Rank && o.Id < r.Id) || OverOneThatStays(r)))
            {
                Clear(p);
                clearedGiants++;
                return;
            }
            foreach (HugeRoom o in rivals)
            {
                if (giants.TryGetValue(o.Id, out CompHugeFootprint g) && MayGo(g.Plant)) { Clear(g.Plant); clearedGiants++; }
            }
            for (int i = 0; i < r.Trunk.Count; i++) ClearSmall(new IntVec3(RM_HugeFootprintKernel.KeyX(r.Trunk[i]), 0, RM_HugeFootprintKernel.KeyZ(r.Trunk[i])), 0f);
            foreach (IntVec3 c in Disc(r, r.Radius)) ClearSmall(c, r.LowMax);
        }

        /// <summary>A plant that may never be taken away (an anima tree, a sown one) stands where this giant's trunk would be.</summary>
        private bool OverOneThatStays(HugeRoom r)
        {
            for (int i = 0; i < r.Trunk.Count; i++)
            {
                var c = new IntVec3(RM_HugeFootprintKernel.KeyX(r.Trunk[i]), 0, RM_HugeFootprintKernel.KeyZ(r.Trunk[i]));
                Plant q = c.InBounds(map) ? c.GetPlant(map) : null;
                if (q != null && !Info(q.def).reserves && !MayGo(q)) return true;
            }
            return false;
        }

        private void ClearSmall(IntVec3 c, float lowMax)
        {
            if (!c.InBounds(map)) return;
            Plant q = c.GetPlant(map);
            if (q == null || Info(q.def).reserves || Info(q.def).side <= lowMax || !MayGo(q)) return;
            Clear(q);
            clearedSmall++;
        }

        private void Clear(Plant q)
        {
            freed.Add(q.Position);
            q.Destroy(DestroyMode.Vanish);
        }

        private IEnumerable<IntVec3> Disc(HugeRoom r, float radius)
        {
            int reach = Mathf.CeilToInt(radius);
            for (int z = r.Z - reach; z <= r.Z + reach; z++)
                for (int x = r.X - reach; x <= r.X + reach; x++)
                    if ((x != r.X || z != r.Z) && (x - r.X) * (x - r.X) + (z - r.Z) * (z - r.Z) <= radius * radius) yield return new IntVec3(x, 0, z);
        }

        /// <summary>The game's own plant step visits each cell once. A cell that a giant's crown cleared is visited again, now with the crown over
        /// it, so low growth comes up there and the floor is as full as the biome wants it.</summary>
        public void Refill()
        {
            if (!Active || freed.Count == 0) { freed.Clear(); return; }
            float density = map.wildPlantSpawner.CurrentPlantDensityFactor, want = map.wildPlantSpawner.CurrentWholeMapNumDesiredPlants;
            for (int round = 0; round < RefillRounds && freed.Count > 0; round++)      // every giant that stands stays now, and a new one comes only where it fits
            {
                var cells = new List<IntVec3>(new HashSet<IntVec3>(freed));
                freed.Clear();
                cells.Shuffle();
                // a trunk's cells take nothing: skipped here, before the game counts the plants round each
                foreach (IntVec3 c in cells) if (index.AskSmall(c.x, c.z, 0f) != RoomVerdict.Trunk && map.wildPlantSpawner.CheckSpawnWildPlantAt(c, density, want, setRandomGrowth: true)) refilled++;
            }
            freed.Clear();
        }

        public override void MapGenerated()
        {
            base.MapGenerated();
            if (!Active || index == null) return;
            var clock = System.Diagnostics.Stopwatch.StartNew();
            var order = new List<HugeRoom>(index.Rooms);
            order.Sort((a, b) => a.Rank != b.Rank ? b.Rank.CompareTo(a.Rank) : a.Id.CompareTo(b.Id));
            foreach (HugeRoom r in order) if (giants.TryGetValue(r.Id, out CompHugeFootprint g) && g.Plant.Spawned) MakeRoom(g.Plant);
            freed.Clear();
            lastPassMs = clock.ElapsedMilliseconds;
        }

        // ---- a living map ----------------------------------------------------------------------------------------------------

        /// <summary>A giant grown over plants that may not stand there kills them, a few in each of its long ticks. Its trunk is Huge Things'
        /// blockers' work when it is solid; a trunk that stays walkable clears its own cells here.</summary>
        public void Shade(CompHugeFootprint c)
        {
            if (!Active || index == null || !index.TryGet(c.OwnerId, out HugeRoom r)) return;
            Plant p = c.Plant;
            if (p.Growth < c.Ext.minGrowthToBlock) return;
            float grown = p.def.plant.visualSizeRange.LerpThroughRange(p.Growth) / p.def.plant.visualSizeRange.max;
            int left = ShadedPerLongTick;
            if (c.Ext.keepTrunkClear) foreach (long k in c.GroundKeys(fullGrown: false))
            {
                if (left == 0) return;
                if (Kill(new IntVec3(RM_HugeFootprintKernel.KeyX(k), 0, RM_HugeFootprintKernel.KeyZ(k)), 0f)) left--;
            }
            foreach (IntVec3 cell in Disc(r, r.Radius * grown))
            {
                if (left == 0) return;
                if (Kill(cell, r.LowMax)) left--;
            }
        }

        private bool Kill(IntVec3 c, float lowMax)
        {
            if (!c.InBounds(map)) return false;
            Plant q = c.GetPlant(map);
            if (q == null || Info(q.def).reserves || Info(q.def).side <= lowMax || !MayGo(q)) return false;
            q.Destroy(DestroyMode.Vanish);
            shaded++;
            return true;
        }

        // ---- counts, for a probe and a live check ------------------------------------------------------------------------------

        /// <summary>Read-only, whether the switch is on or off: how many giants, how many pairs whose DRAWN crowns meet (spacing left out), those of
        /// them where neither is low growth to the other, pairs whose reserved rooms meet, plants in a trunk, plants under a crown that are not low growth.</summary>
        public static string DebugCensus(Map map)
        {
            MapComponent_HugeSpace s = For(map);
            if (s == null) return "FAIL no component";
            HugeSpaceIndex ix = s.Index;
            int inTrunk = 0, tall = 0, plants = 0, low = 0;
            var kinds = new HashSet<ThingDef>();
            foreach (Thing t in map.listerThings.ThingsInGroup(ThingRequestGroup.Plant))
            {
                if (!(t is Plant p)) continue;
                plants++;
                kinds.Add(p.def);
                PlantRoomInfo i = Info(p.def);
                if (i.reserves) continue;
                RoomVerdict v = ix.AskSmall(p.Position.x, p.Position.z, i.side);
                if (v == RoomVerdict.Trunk) inTrunk++;
                else if (v == RoomVerdict.UnderCrown) tall++;
                else if (ix.AskSmall(p.Position.x, p.Position.z, 1000f) != RoomVerdict.Free) low++;
            }
            return "active=" + Active + " plants=" + plants + " kinds=" + kinds.Count + " giants=" + ix.Count
                + " crownPairsMeeting=" + ix.CountMeeting(r => r.Crown) + " ofThemNeitherLow=" + ix.CountMeeting(r => r.Crown, lowToo: false)
                + " roomPairsMeeting=" + ix.CountMeeting(r => r.Radius, lowToo: false)
                + " plantsInTrunks=" + inTrunk + " tallUnderCrowns=" + tall + " lowUnderCrowns=" + low
                + " clearedGiants=" + s.clearedGiants + " clearedSmall=" + s.clearedSmall + " refilled=" + s.refilled + " shaded=" + s.shaded
                + " plantStepMs=" + s.plantStepMs + " lastPassMs=" + s.lastPassMs;
        }

        /// <summary>Read-only: each huge kind on the map with its number, one per line.</summary>
        public static string DebugKinds(Map map)
        {
            var n = new SortedDictionary<string, int>();
            foreach (Thing t in map.listerThings.ThingsInGroup(ThingRequestGroup.Plant)) n[t.def.defName] = (n.TryGetValue(t.def.defName, out int k) ? k : 0) + 1;
            var sb = new System.Text.StringBuilder();
            foreach (KeyValuePair<string, int> kv in n)
            {
                PlantRoomInfo i = Info(DefDatabase<ThingDef>.GetNamed(kv.Key));
                sb.Append(kv.Key).Append('=').Append(kv.Value).Append(i.reserves ? " huge side=" : " side=").Append(i.side.ToString("0.##"));
                if (i.reserves) sb.Append(" crown=").Append(i.crown.ToString("0.##")).Append(" radius=").Append(Radius(i).ToString("0.##")).Append(" low=").Append(LowMax(i).ToString("0.##"));
                sb.Append('\n');
            }
            return sb.ToString();
        }
    }

    /// <summary>The one gate: every path of the game, and every sower of ours that asks first, asks here.</summary>
    [HarmonyPatch(typeof(PlantUtility), nameof(PlantUtility.CanEverPlantAt),
        new[] { typeof(ThingDef), typeof(IntVec3), typeof(Map), typeof(Thing), typeof(bool), typeof(bool), typeof(bool) },
        new[] { ArgumentType.Normal, ArgumentType.Normal, ArgumentType.Normal, ArgumentType.Out, ArgumentType.Normal, ArgumentType.Normal, ArgumentType.Normal })]
    public static class Patch_CanEverPlantAt_Room
    {
        public static void Postfix(ThingDef plantDef, IntVec3 c, Map map, ref Thing blockingThing, bool writeNoReason, ref AcceptanceReport __result)
        {
            if (!__result.Accepted || !MapComponent_HugeSpace.Active) return;
            MapComponent_HugeSpace space = MapComponent_HugeSpace.For(map);
            if (space == null) return;
            RoomVerdict v = space.Ask(plantDef, c, out Plant by);
            if (v == RoomVerdict.Free || c.GetEdifice(map) is Building_PlantGrower) return;
            if (writeNoReason) { __result = false; return; }
            by = by ?? space.Over(c);
            blockingThing = by;
            string who = by?.LabelNoCount ?? "";
            __result = (v == RoomVerdict.Trunk ? "RM_HugeThings_RoomTrunk" : v == RoomVerdict.UnderCrown ? "RM_HugeThings_RoomUnderCrown" : "RM_HugeThings_RoomCrownsMeet").Translate(who).ToString();
        }
    }

    [HarmonyPatch(typeof(WildPlantSpawner), nameof(WildPlantSpawner.SpawnPlant))]
    public static class Patch_WildPlantSpawner_SpawnPlant_Room
    {
        /// <summary>The game's plant step does not read the plant that it gets back.</summary>
        public static bool Prefix(ThingDef plant, Map map, IntVec3 cell)
            => MapGenerator.mapBeingGenerated != map || !MapComponent_HugeSpace.Info(plant).reserves || MapComponent_HugeSpace.For(map)?.Loses(plant, cell) != true;

        public static void Postfix(Plant __result, Map map)
        {
            if (__result == null || MapGenerator.mapBeingGenerated != map || !MapComponent_HugeSpace.Info(__result.def).reserves) return;
            MapComponent_HugeSpace.For(map)?.MakeRoom(__result);
        }
    }

    [HarmonyPatch(typeof(GenStep_Plants), nameof(GenStep_Plants.Generate))]
    public static class Patch_GenStep_Plants_Room
    {
        public static void Prefix(Map map, out System.Diagnostics.Stopwatch __state)
        {
            __state = System.Diagnostics.Stopwatch.StartNew();
            MapComponent_HugeSpace s = MapComponent_HugeSpace.For(map);
            if (s != null) s.drawing = MapComponent_HugeSpace.Active;
        }

        /// <summary>Also after a throw: a map that went on drawing would let giants into each other for good.</summary>
        public static void Finalizer(Map map, bool __runOriginal, System.Diagnostics.Stopwatch __state)
        {
            MapComponent_HugeSpace s = MapComponent_HugeSpace.For(map);
            if (s == null) return;
            s.drawing = false;
            if (!__runOriginal) return;
            s.Refill();
            s.plantStepMs = __state.ElapsedMilliseconds;
        }
    }
}
