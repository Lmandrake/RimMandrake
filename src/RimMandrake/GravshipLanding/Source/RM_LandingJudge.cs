// The landing rule on the live map. It reads each hull cell once, asks RM_CrushKernel, and keeps the answer for half a second: the ghost
// asks about every hull cell on every frame, and a big ship has thousands.
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.GravshipLanding
{
    public sealed class CellVerdict
    {
        public GroundVerdict ground;
        public string refusal;          // null when the cell lets the ship down (deep water has its own count and no refusal here)
        public List<Thing> losses;      // the player's own things and quest things that the landing destroys; null when none
    }

    /// <summary>One whole place for the ship.</summary>
    public sealed class LandingReport
    {
        public int hullCells;
        public readonly List<IntVec3> refusedCells = new List<IntVec3>();
        public readonly List<IntVec3> waterCells = new List<IntVec3>();
        public readonly List<string> reasons = new List<string>();
        public readonly HashSet<Thing> losses = new HashSet<Thing>();

        public bool Accepted { get { return reasons.Count == 0; } }
        public string Reason { get { return string.Join("\n", reasons.ToArray()); } }

        public void Add(IntVec3 cell, CellVerdict v)
        {
            hullCells++;
            if (v.losses != null) losses.UnionWith(v.losses);
            if (v.refusal != null)
            {
                refusedCells.Add(cell);
                if (reasons.Count < RM_LandingJudge.MaxReasons && !reasons.Contains(v.refusal)) reasons.Add(v.refusal);
            }
            else if (v.ground == GroundVerdict.DeepWater) waterCells.Add(cell);
        }

        /// <summary>Called once after the last cell: too much hull over water refuses every water cell.</summary>
        public bool CloseWater()
        {
            int allowed = RM_CrushKernel.WaterAllowance(hullCells, GravshipLandingSettings.waterOverhangShare);
            if (waterCells.Count <= allowed) return true;
            refusedCells.AddRange(waterCells);
            reasons.Add("RM_GravshipLanding_TooMuchWater".Translate(((float)waterCells.Count / hullCells).ToStringPercent(), GravshipLandingSettings.waterOverhangShare.ToStringPercent()));
            return false;
        }
    }

    public static class RM_LandingJudge
    {
        public const int MaxReasons = 3;
        private const float KeepSeconds = 0.5f;

        private static readonly Dictionary<int, CellVerdict> kept = new Dictionary<int, CellVerdict>();
        private static Map keptMap;
        private static float keptSince;
        private static readonly List<Thing> tmpHeld = new List<Thing>();
        private static readonly List<ThingVerdict> tmpVerdicts = new List<ThingVerdict>();

        public static bool Active { get { return ModsConfig.OdysseyActive && GravshipLandingSettings.crushOnLanding; } }

        public static void Forget() { kept.Clear(); keptMap = null; }

        public static CellVerdict Judge(IntVec3 cell, Map map)
        {
            float now = Time.realtimeSinceStartup;
            if (keptMap != map || now - keptSince > KeepSeconds || now < keptSince) { kept.Clear(); keptMap = map; keptSince = now; }
            if (!cell.InBounds(map)) return JudgeNow(cell, map);
            int key = map.cellIndices.CellToIndex(cell);
            if (!kept.TryGetValue(key, out CellVerdict v)) kept[key] = v = JudgeNow(cell, map);
            return v;
        }

        /// <summary>The whole hull at one place, for the panel over the confirm button and for the confirm itself.</summary>
        public static LandingReport Report(IEnumerable<IntVec3> hull, IntVec3 root, Map map)
        {
            var report = new LandingReport();
            foreach (IntVec3 c in hull) report.Add(root + c, Judge(root + c, map));
            report.CloseWater();
            return report;
        }

        /// <summary>The answer for one cell as one byte, with no text made: the whole map is read so. `crushRock` is the rock rule's answer for
        /// this cell, asked once for the whole map (RM_RockKernel.Crushable). `resists` is true for the refusing thing itself, wherever it stands.</summary>
        internal static FieldCode CodeOf(IntVec3 cell, Map map, bool crushRock, out bool resists)
        {
            GroundVerdict ground = JudgeGround(cell, map, out TerrainDef terrain);
            CellOutcome o = Outcome(cell, map, ground, crushRock, null);
            resists = o.refused;
            if (!cell.InBounds(map, 1) || cell.InNoBuildEdgeArea(map)) return FieldCode.Edge;
            if (InZone(cell, map)) return FieldCode.Zone;
            if (!o.refused) return ground == GroundVerdict.DeepWater ? FieldCode.DeepWater : terrain == TerrainDefOf.Space ? FieldCode.Space : FieldCode.Free;
            if (o.blockedByMountain) return FieldCode.MountainRoof;
            if (o.blockerIndex < 0) return ground == GroundVerdict.Lava ? FieldCode.Lava : FieldCode.Unlandable;
            switch (o.blocker)
            {
                case ThingVerdict.MountainRock: return FieldCode.MountainRock;
                case ThingVerdict.Trunk: return FieldCode.Trunk;
                case ThingVerdict.GreatHeart: return FieldCode.GreatHeart;
                case ThingVerdict.Occupied: return FieldCode.Occupied;
                case ThingVerdict.Forbidden: return FieldCode.Forbidden;
                default: return FieldCode.Unbreakable;
            }
        }

        private static bool InZone(IntVec3 cell, Map map)
        {
            if (map.landingBlockers != null)
                foreach (CellRect r in map.landingBlockers)
                    if (r.Contains(cell)) return true;
            return false;
        }

        /// <summary>Everything on one cell against the rule. `crushRock` null: the rock rule is asked of the map near the cell.</summary>
        private static CellOutcome Outcome(IntVec3 cell, Map map, GroundVerdict ground, bool? crushRock, CellVerdict losses)
        {
            tmpVerdicts.Clear();
            bool fogged = cell.Fogged(map);
            if (ground != GroundVerdict.Lava && ground != GroundVerdict.Unlandable)
            {
                List<Thing> things = map.thingGrid.ThingsListAt(cell);
                for (int i = 0; i < things.Count; i++)
                {
                    Thing t = things[i];
                    if (t is GravshipLandingMarker) { tmpVerdicts.Add(ThingVerdict.Crush); continue; }
                    ThingVerdict tv = RM_CrushKernel.JudgeThing(Facts(t, map, crushRock), GravshipLandingSettings.trunkRefusalSize);
                    tmpVerdicts.Add(tv);
                    if (tv == ThingVerdict.Crush)
                    {
                        if (losses != null && !fogged && IsLoss(t, map)) (losses.losses ?? (losses.losses = new List<Thing>())).Add(t);
                    }
                    else if (tv != ThingVerdict.Person) break;
                }
            }
            RoofDef roof = map.roofGrid.RoofAt(cell);
            // After the things, so that a wall of rock or the heart of a great bole is named and not only the mountain over it.
            CellOutcome o = RM_CrushKernel.CombineCell(ground, tmpVerdicts, roof != null && roof.isThickRoof, fogged);
            tmpVerdicts.Clear();
            return o;
        }

        private static CellVerdict JudgeNow(IntVec3 cell, Map map)
        {
            var v = new CellVerdict();
            // The base game's own four, unchanged: off the map, the no-build edge, a zone a quest or a site keeps free, a mountain above.
            if (!cell.InBounds(map)) { v.refusal = "GravshipOutOfBounds".Translate(); return v; }
            if (!cell.InBounds(map, 1) || cell.InNoBuildEdgeArea(map)) { v.refusal = "GravshipInNoBuildArea".Translate(); return v; }
            if (InZone(cell, map)) { v.refusal = "GravshipInBlockedArea".Translate(); return v; }
            TerrainDef ground;
            v.ground = JudgeGround(cell, map, out ground);
            CellOutcome o = Outcome(cell, map, v.ground, null, v);
            if (o.refused)
            {
                v.refusal = o.blockedByFog ? (string)"GravshipBlockedByFog".Translate()
                    : o.blockedByMountain ? (string)"RM_GravshipLanding_Mountain".Translate()
                    : o.blockerIndex >= 0 ? Name(o.blocker, map.thingGrid.ThingsListAt(cell)[o.blockerIndex])
                    : (string)"GravshipBlockedByTerrain".Translate(ground);
            }
            return v;
        }

        public static GroundVerdict JudgeGround(IntVec3 cell, Map map, out TerrainDef ground)
        {
            ground = cell.GetTerrain(map);
            bool accepts = GenConstruct.CanBuildOnTerrain(TerrainDefOf.Substructure, cell, map, Rot4.North);
            // A bridge or a burnt floor is crushed with the rest: what lies under it decides.
            if (!accepts && (map.terrainGrid.FoundationAt(cell) != null || map.terrainGrid.CanRemoveTopLayerAt(cell))) ground = map.terrainGrid.BaseTerrainAt(cell);
            return RM_CrushKernel.JudgeGround(new GroundFacts
            {
                dangerous = ground.dangerous,
                water = ground.IsWater,
                walkable = ground.affordances != null && ground.affordances.Contains(TerrainAffordanceDefOf.Walkable),
                baseGameAccepts = accepts,
                space = ground == TerrainDefOf.Space,
                solidOrFixed = ground.passability == Traversability.Impassable || !ground.changeable,
            });
        }

        public static ThingFacts Facts(Thing t, Map map, bool? crushRock = null)
        {
            var f = new ThingFacts { destroyable = t.def.destroyable, forbidsLanding = t.def.preventGravshipLandingOn };
            if (t is Pawn pawn)
            {
                f.isPawn = true;
                f.protectedPawn = pawn.RaceProps.Humanlike || pawn.HostileTo(Faction.OfPlayer);
                return f;
            }
            if (t is IThingHolder holder && !(t is Corpse)) f.holdsPeople = HoldsPeople(holder);
            if (t is Plant plant)
            {
                f.hasTrunk = HasTrunk(plant.def);
                if (f.hasTrunk) f.drawnSize = DrawnSize(plant);
                return f;
            }
            BuildingProperties b = t.def.building;
            if (b == null) return f;
            f.naturalRock = IsRock(t.def);
            if (f.naturalRock) f.rockIsBoulder = crushRock ?? RM_RockKernel.CrushableAt(new RockWorld(map), t.Position.x, t.Position.z, GravshipLandingSettings.boulderCells, GravshipLandingSettings.rockSpurCells);
            f.heartOfGreatThing = t.def.drawerType == DrawerType.None && t.def.passability == Traversability.Impassable && t.def.holdsRoof && !b.IsDeconstructible;
            f.floorVent = !b.isEdifice && t.def.altitudeLayer == AltitudeLayer.Floor && !(t is MapPortal);
            return f;
        }

        /// <summary>A structural trunk: the game calls the plant a tree, or it is cut for wood, or no roof can cover it.</summary>
        public static bool HasTrunk(ThingDef def)
        {
            if (!trunks.TryGetValue(def, out bool has)) trunks[def] = has = ReadTrunk(def);
            return has;
        }

        private static readonly Dictionary<ThingDef, bool> trunks = new Dictionary<ThingDef, bool>();

        private static bool ReadTrunk(ThingDef def)
        {
            PlantProperties p = def.plant;
            if (p == null) return false;
            if (p.IsTree || p.interferesWithRoof || p.harvestTag == "Wood") return true;
            StuffProperties stuff = p.harvestedThingDef?.stuffProps;
            return stuff?.categories != null && stuff.categories.Contains(StuffCategoryDefOf.Woody);
        }

        public static float DrawnSize(Plant plant)
        {
            FloatRange r = plant.def.plant.visualSizeRange;
            return RM_CrushKernel.DrawnSize(plant.def.graphicData?.drawSize.x ?? 1f, r.min, r.max, plant.Growth);
        }

        /// <summary>A plant whose trunk the ship may not crush. Read by the clearing round the hull as well.</summary>
        public static bool IsGreatTrunk(Thing t)
        {
            return t is Plant p && HasTrunk(p.def) && DrawnSize(p) >= GravshipLandingSettings.trunkRefusalSize;
        }

        internal static bool IsRock(ThingDef def) { return def.building != null && (def.building.isNaturalRock || def.IsSmoothed); }

        private static bool HoldsPeople(IThingHolder holder)
        {
            tmpHeld.Clear();
            ThingOwnerUtility.GetAllThingsRecursively(holder, tmpHeld);
            bool found = false;
            for (int i = 0; i < tmpHeld.Count && !found; i++)
                found = tmpHeld[i] is Pawn p && !p.Dead && (p.RaceProps.Humanlike || p.Faction == Faction.OfPlayer);
            tmpHeld.Clear();
            return found;
        }

        /// <summary>What the player must hear about before the ship comes down: their own buildings and stores, and quest things (a
        /// quest hears "destroyed" and can fail).</summary>
        private static bool IsLoss(Thing t, Map map)
        {
            if (t.questTags != null && t.questTags.Count > 0) return true;
            if (t is Pawn) return false;     // the player's animals and people are moved aside, not destroyed
            if (t.Faction == Faction.OfPlayer) return true;
            return t.def.category == ThingCategory.Item && map.IsPlayerHome && t.IsInAnyStorage();
        }

        private static string Name(ThingVerdict v, Thing t)
        {
            switch (v)
            {
                case ThingVerdict.Trunk: return "RM_GravshipLanding_Trunk".Translate(t.def.label, DrawnSize((Plant)t).ToString("0.#"));
                case ThingVerdict.MountainRock: return "RM_GravshipLanding_Rock".Translate(t.def.label);
                case ThingVerdict.GreatHeart: return "RM_GravshipLanding_Heart".Translate(t.def.label);
                case ThingVerdict.Occupied: return "RM_GravshipLanding_Occupied".Translate(t.def.label);
                case ThingVerdict.Unbreakable: return "RM_GravshipLanding_Unbreakable".Translate(t.def.label);
                default: return "GravshipBlockedBy".Translate(t);
            }
        }

        private sealed class RockWorld : IRockWorld
        {
            private readonly Map map;
            public RockWorld(Map map) { this.map = map; }
            public bool IsRock(int x, int z)
            {
                var c = new IntVec3(x, 0, z);
                if (!c.InBounds(map)) return false;
                Building e = c.GetEdifice(map);
                return e != null && RM_LandingJudge.IsRock(e.def);
            }
            public bool UnderMountain(int x, int z)
            {
                RoofDef r = map.roofGrid.RoofAt(new IntVec3(x, 0, z));
                return r != null && r.isThickRoof;
            }
        }
    }
}
