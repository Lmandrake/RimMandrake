// Verse-free kernel of the landing rule: what a landing gravship crushes, and what refuses it. RM_LandingJudge fills the facts from the
// live map; SelfTest/CrushRuleTests.cs compiles this file alone. Keep it free of Verse/RimWorld/UnityEngine/HarmonyLib.
//
// The rule (the owner, 2026-12-25): the ship "can utterly crush most things without inconvenience". Only huge things with a structural
// trunk, mountain rock, lava, a great bole and a significant body of water stop it; a little overhang over water is allowed.
// Every fact is a property of the thing, never a def name, so the rule works in every biome and with every mod.
using System.Collections.Generic;

namespace RimMandrake.GravshipLanding
{
    /// <summary>What one thing under the hull does to the landing. Only Crush lets the ship down.</summary>
    public enum ThingVerdict { Crush, Person, Occupied, Trunk, MountainRock, GreatHeart, Unbreakable, Forbidden }

    /// <summary>What the ground of one hull cell does to the landing. DeepWater counts toward the overhang and refuses only past it.</summary>
    public enum GroundVerdict { Ground, DeepWater, Lava, Unlandable }

    /// <summary>Combined verdict of one cell's ground, things, thick roof and fog.</summary>
    public struct CellOutcome
    {
        public bool refused;
        public bool refusedByPawn;      // true only when every refusal on the cell is a pawn and the cell is not fogged
        public int blockerIndex;        // index into the cell's thing verdicts when a thing refused; -1 otherwise
        public ThingVerdict blocker;
        public bool blockedByMountain;
        public bool blockedByFog;
    }

    public struct ThingFacts
    {
        public bool isPawn, protectedPawn;      // protectedPawn: humanlike, or hostile to the player (the base game's own test)
        public bool holdsPeople;                // a casket, a pod or a transporter with a living protected pawn inside
        public bool hasTrunk;                   // a plant that is a tree, gives timber, or that no roof can cover
        public float drawnSize;                 // cells across, as the plant is drawn now
        public bool naturalRock;                // natural or smoothed rock, ore and ice walls included
        public bool rockIsBoulder;              // the rock stands in a mass no bigger than the boulder limit, with no mountain over it
        public bool heartOfGreatThing;          // an impassable building that draws nothing: the core inside a trunk of many cells
        public bool destroyable;
        public bool floorVent;                  // a hole in the ground that buildings can stand over (a steam geyser)
        public bool forbidsLanding;             // the thing's own def says no gravship may land on it (a toxic wastepack)
    }

    public struct GroundFacts
    {
        public bool dangerous;                  // the game's own word for ground that burns (lava, acid)
        public bool water;
        public bool walkable;
        public bool baseGameAccepts;
        public bool space;
        public bool solidOrFixed;               // impassable, or ground the game never lets change
    }

    /// <summary>The rock of the map as the boulder test sees it.</summary>
    public interface IRockWorld
    {
        bool IsRock(int x, int z);
        bool UnderMountain(int x, int z);
    }

    public static class RM_CrushKernel
    {
        /// <summary>Cells across as the game prints a plant: the def's draw size times the size of its present growth. A sapling of a
        /// giant is small and is crushed.</summary>
        public static float DrawnSize(float defDrawSize, float minSize, float maxSize, float growth)
        {
            float t = growth < 0f ? 0f : growth > 1f ? 1f : growth;
            return defDrawSize * (minSize + (maxSize - minSize) * t);
        }

        public static ThingVerdict JudgeThing(ThingFacts f, float trunkLimit)
        {
            if (f.isPawn) return f.protectedPawn ? ThingVerdict.Person : ThingVerdict.Crush;
            if (f.holdsPeople) return ThingVerdict.Occupied;
            if (f.forbidsLanding) return ThingVerdict.Forbidden;
            if (f.hasTrunk && f.drawnSize >= trunkLimit) return ThingVerdict.Trunk;
            if (f.naturalRock && !f.rockIsBoulder) return ThingVerdict.MountainRock;
            if (f.heartOfGreatThing) return ThingVerdict.GreatHeart;
            if (!f.destroyable && !f.floorVent) return ThingVerdict.Unbreakable;
            return ThingVerdict.Crush;
        }

        public static GroundVerdict JudgeGround(GroundFacts f)
        {
            if (f.water) return f.walkable || f.baseGameAccepts ? GroundVerdict.Ground : GroundVerdict.DeepWater;
            if (f.dangerous) return GroundVerdict.Lava;
            if (f.baseGameAccepts) return GroundVerdict.Ground;
            return f.space || f.solidOrFixed ? GroundVerdict.Unlandable : GroundVerdict.Ground;
        }

        /// <summary>Combines ground, every thing verdict on one cell, thick roof and fog. Any non-pawn blocker, thick mountain roof,
        /// or fog beats a pawn refusal so confirm can never bypass them by moving the pawn aside.</summary>
        public static CellOutcome CombineCell(GroundVerdict ground, IList<ThingVerdict> things, bool thickRoof, bool fogged)
        {
            var o = new CellOutcome { blockerIndex = -1 };
            if (ground == GroundVerdict.Lava || ground == GroundVerdict.Unlandable) o.refused = true;
            if (!o.refused && things != null)
                for (int i = 0; i < things.Count && (!o.refused || o.refusedByPawn); i++)
                {
                    ThingVerdict tv = things[i];
                    if (tv == ThingVerdict.Crush) continue;
                    if (!o.refused || tv != ThingVerdict.Person)
                    {
                        o.refused = true;
                        o.refusedByPawn = tv == ThingVerdict.Person;
                        o.blockerIndex = i;
                        o.blocker = tv;
                    }
                }
            if ((!o.refused || o.refusedByPawn) && thickRoof)
            {
                o.refused = true;
                o.refusedByPawn = false;
                o.blockerIndex = -1;
                o.blocker = ThingVerdict.Crush;
                o.blockedByMountain = true;
            }
            if (fogged && o.refused)
            {
                o.blockedByFog = true;
                o.refusedByPawn = false;
            }
            return o;
        }

        /// <summary>How many hull cells may hang over deep water: a share of the hull, rounded down.</summary>
        public static int WaterAllowance(int hullCells, float share)
        {
            if (hullCells <= 0 || share <= 0f) return 0;
            return (int)(hullCells * (double)share + 1e-4);
        }

        /// <summary>True when the rock at (x, z) belongs to a mass of at most `limit` cells and no cell of it lies under a mountain.
        /// The walk stops at limit + 1 cells, so a mountain costs no more than a boulder.</summary>
        public static bool IsBoulder(IRockWorld w, int x, int z, int limit)
        {
            if (limit <= 0) return false;
            var seen = new HashSet<long> { Key(x, z) };
            var open = new Queue<long>();
            open.Enqueue(Key(x, z));
            while (open.Count > 0)
            {
                long k = open.Dequeue();
                int cx = (int)(k >> 32), cz = (int)(k & 0xffffffffL);
                if (w.UnderMountain(cx, cz)) return false;
                for (int dx = -1; dx <= 1; dx++)
                    for (int dz = -1; dz <= 1; dz++)
                    {
                        if ((dx == 0 && dz == 0) || !w.IsRock(cx + dx, cz + dz) || !seen.Add(Key(cx + dx, cz + dz))) continue;
                        if (seen.Count > limit) return false;
                        open.Enqueue(Key(cx + dx, cz + dz));
                    }
            }
            return true;
        }

        private static long Key(int x, int z)
        {
            return ((long)x << 32) | (uint)z;
        }
    }
}
