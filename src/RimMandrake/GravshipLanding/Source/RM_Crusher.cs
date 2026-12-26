// Touchdown: everything under the hull goes. "All of this just reads destroyed in the game, not tracked" (the owner, 2026-12-25), so
// nothing leaves rubble, chunks or drops.
using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.GravshipLanding
{
    public static class RM_Crusher
    {
        /// <summary>Returns how many things were destroyed. One thing whose own Destroy throws is named in the log and never stops the
        /// landing halfway, with the ship in neither place.</summary>
        public static int Crush(List<IntVec3> hull, Map map)
        {
            var hullSet = new HashSet<IntVec3>(hull);
            MovePeopleAside(hullSet, map);
            // Roofs first: a roof whose wall is gone would fall on the ship.
            foreach (IntVec3 c in hull) if (map.roofGrid.RoofAt(c) != null) map.roofGrid.SetRoof(c, null);
            var doomed = new HashSet<Thing>();
            foreach (IntVec3 c in hull) foreach (Thing t in map.thingGrid.ThingsListAt(c)) if (!(t is GravshipLandingMarker)) doomed.Add(t);
            int n = 0;
            foreach (Thing t in doomed)
            {
                if (t.Destroyed || !t.Spawned) continue;
                if (!t.def.destroyable && !RM_LandingJudge.Facts(t, map).floorVent) continue;
                bool before = Thing.allowDestroyNonDestroyable;
                try
                {
                    if (!t.def.destroyable) Thing.allowDestroyNonDestroyable = true;
                    t.Destroy();
                    n++;
                }
                catch (Exception e) { Log.Error("[RimMandrake.GravshipLanding] " + t + " could not be crushed under the ship: " + e); }
                finally { Thing.allowDestroyNonDestroyable = before; }
            }
            return n;
        }

        /// <summary>People, and every animal that belongs to someone friendly, step out from under the hull. The base game destroys a
        /// colony animal that walks there after the place was chosen.</summary>
        private static void MovePeopleAside(HashSet<IntVec3> hull, Map map)
        {
            List<Pawn> pawns = map.mapPawns.AllPawnsSpawned.Where(p => hull.Contains(p.Position) && StepsAside(p)).ToList();
            if (pawns.Count == 0) return;
            List<IntVec3> edge = FreeEdge(hull, map);
            foreach (Pawn p in pawns)
            {
                IntVec3 best = IntVec3.Invalid;
                int bestDist = int.MaxValue;
                foreach (IntVec3 c in edge)
                {
                    int d = (c - p.Position).LengthHorizontalSquared;
                    if (d < bestDist) { bestDist = d; best = c; }
                }
                if (!best.IsValid && !CellFinder.TryFindRandomCell(map, c => !hull.Contains(c) && c.Standable(map), out best))
                {
                    Log.Error("[RimMandrake.GravshipLanding] no free cell on the map for " + p + "; the ship lands on them.");
                    continue;
                }
                p.Position = best;
                p.Notify_Teleported();
            }
        }

        private static bool StepsAside(Pawn p)
        {
            return p.RaceProps.Humanlike || (p.Faction != null && !p.HostileTo(Faction.OfPlayer));
        }

        /// <summary>Standable cells in the first ring round the hull that has any, out to ten cells.</summary>
        private static List<IntVec3> FreeEdge(HashSet<IntVec3> hull, Map map)
        {
            foreach (List<IntVec3> ring in Rings(hull, map, 10))
            {
                List<IntVec3> free = ring.Where(c => c.Standable(map)).ToList();
                if (free.Count > 0) return free;
            }
            return new List<IntVec3>();
        }

        /// <summary>The base game's clearing round the hull (trees, and plants drawn over one and a half cells), but a great trunk stays.</summary>
        public static void ClearPlantsAround(Map map, HashSet<IntVec3> hull, int radius)
        {
            foreach (List<IntVec3> ring in Rings(hull, map, radius))
                foreach (IntVec3 c in ring)
                {
                    List<Thing> things = map.thingGrid.ThingsListAtFast(c);
                    for (int i = things.Count - 1; i >= 0; i--)
                    {
                        Thing t = things[i];
                        if (t.def.plant == null || !(t.def.plant.IsTree || Mathf.Max(t.DrawSize.x, t.DrawSize.y) > 1.5f)) continue;
                        if (!RM_LandingJudge.IsGreatTrunk(t)) t.DeSpawn();
                    }
                }
        }

        private static IEnumerable<List<IntVec3>> Rings(HashSet<IntVec3> hull, Map map, int count)
        {
            var seen = new HashSet<IntVec3>(hull);
            IEnumerable<IntVec3> border = hull;
            for (int i = 0; i < count; i++)
            {
                var ring = new List<IntVec3>();
                foreach (IntVec3 c in border)
                    foreach (IntVec3 d in GenAdj.AdjacentCells)
                        if ((c + d).InBounds(map) && seen.Add(c + d)) ring.Add(c + d);
                yield return ring;
                border = ring;
            }
        }
    }
}
