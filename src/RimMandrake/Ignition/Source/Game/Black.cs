// The black as a refuge (bar black): each air step the shared read blackSafe marks spent ground that is cool, breathable
// and connected to open ground (RM_BlackSafetyKernel.IsSafeBlackCell). A pawn or animal that flees a fire (vanilla's
// FleeUtility.FleeLargeFireJob) or leaves harmful air (Breathing.cs CleanAirNear) retreats to the nearest such cell it can
// reach when the air on the way is safe and no flame burns beside it; otherwise the vanilla destination stands.
// Off (movingFireEnabled): nothing qualifies and every flee is vanilla.
using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        /// <summary>How far a fleeing pawn looks for black: vanilla flees 10 to 24 cells, and the smoke retreat looks this
        /// far (AvoidSearchRadius), so a refuge is never farther than an ordinary retreat.</summary>
        public const int RefugeSearchRadius = AvoidSearchRadius;
        /// <summary>A flame this close to a black cell (cells) scorches whoever stands there: not a refuge.</summary>
        public const float FlameNearRadius = 2f;

        private readonly List<int> blackSafeCells = new List<int>();
        private readonly Dictionary<int, bool> districtOpen = new Dictionary<int, bool>();

        private bool SpentAt(int i) => burnedTick[i] >= 0 && !FuelRegrown(i);

        private bool FireAt(IntVec3 c) =>
            (fireEdge != null && fireEdge.Fires.ContainsKey(C2(c))) || c.GetFirstThing(map, ThingDefOf.Fire) != null;

        private IEnumerable<bool> BurnedFlags(District d)
        {
            foreach (IntVec3 c in d.Cells)
            {
                int i = Idx(c);
                yield return !RM_BlackSafetyKernel.OpenGroundCell(burnedTick[i], burnedTick[i] >= 0 && FuelRegrown(i));
            }
        }

        private bool ConnectedToOpenGround(IntVec3 c)
        {
            District d = c.GetDistrict(map);
            if (d == null) return false;
            if (!districtOpen.TryGetValue(d.ID, out bool open))
                districtOpen[d.ID] = open = RM_BlackSafetyKernel.ConnectedToOpenGround(BurnedFlags(d));
            return open;
        }

        /// <summary>The shared read blackSafe, rewritten each air step after the air and heat fields.</summary>
        private void TickBlack(int t)
        {
            if (t % IgnitionMath.AirStepTicks != 0) return;
            for (int k = 0; k < blackSafeCells.Count; k++) blackSafe[blackSafeCells[k]] = false;
            blackSafeCells.Clear();
            if (!S.MovingFireEnabled) { refugeOf.Clear(); return; }
            districtOpen.Clear();
            if (spentCells == null)
            {
                spentCells = new List<int>();
                for (int i = 0; i < N; i++) if (burnedTick[i] >= 0) spentCells.Add(i);
            }
            // a quiet map (no spent ground) does no work; only the spent cells are visited
            for (int k = spentCells.Count - 1; k >= 0; k--)
            {
                int i = spentCells[k];
                if (burnedTick[i] < 0) { spentCells.RemoveAt(k); continue; }
                if (!SpentAt(i)) continue;
                IntVec3 c = CellOf(i);
                double heat = Math.Max(sourceHeat[i], RM_BlackSafetyKernel.ResidualHeat(t - burnedTick[i]));
                bool reachable = c.Standable(map) && ConnectedToOpenGround(c);
                if (!RM_BlackSafetyKernel.IsSafeBlackCell(FuelKind.Burned, FireAt(c), heat, hazardHead[i], reachable)) continue;
                blackSafe[i] = true;
                blackSafeCells.Add(i);
            }
            ReassessFlees();
        }

        /// <summary>Spent cells (burnedTick set): the only cells the black step visits. Rebuilt once after a load.</summary>
        private List<int> spentCells;
        public void NoteSpent(int i)
        {
            if (spentCells != null && !spentCells.Contains(i)) spentCells.Add(i);
        }

        /// <summary>The black refuge each fleeing pawn was sent to (Patch_FleeUtility_FleeLargeFireJob).</summary>
        private readonly Dictionary<Pawn, IntVec3> refugeOf = new Dictionary<Pawn, IntVec3>();
        public void NoteRefuge(Pawn p, IntVec3 c) { if (p != null) refugeOf[p] = c; }

        private void ReassessFlees()
        {
            if (refugeOf.Count == 0) return;
            // a copy: ending a job starts the pawn's next one at once (EndCurrentJob), and a new flee notes its refuge here
            foreach (KeyValuePair<Pawn, IntVec3> kv in new List<KeyValuePair<Pawn, IntVec3>>(refugeOf))
            {
                Pawn p = kv.Key;
                IntVec3 c = kv.Value;
                Job j = p.CurJob;
                bool heading = p.Spawned && !p.Dead && p.Map == map && j != null && j.def == JobDefOf.Flee && j.targetA.Cell == c;
                bool arrived = heading && p.Position == c;
                if (!heading) { refugeOf.Remove(p); continue; }
                // the refuge still qualifies, no flame burns beside it, and the rest of the walk there is breathable
                bool still = arrived || (c.InBounds(map) && blackSafe[Idx(c)] && !FlameNear(c) && WalkedRouteAirSafe(p, c));
                if (RM_BlackSafetyKernel.Reassess(heading, still, arrived))
                {
                    // removed first: the flee the pawn starts as it thinks again notes its new refuge, which is then watched
                    refugeOf.Remove(p);
                    p.jobs.EndCurrentJob(JobCondition.InterruptForced);
                }
            }
        }

        private bool UnsafeAirAt(int x, int z)
        {
            if (!InBounds(x, z)) return true;
            var c = new IntVec3(x, 0, z);
            return hazardHead[Idx(c)] >= IgnitionMath.HarmThreshold || FireAt(c);
        }

        /// <summary>The route the pawn would really walk to `to` is breathable (fresh read of 9f5cb473: a straight line
        /// through a wall missed a smoky doorway on the walked route).</summary>
        private bool WalkedRouteAirSafe(Pawn p, IntVec3 to)
        {
            PawnPath path = map.pathFinder.FindPathNow(p.Position, to, p);
            try
            {
                if (path == null || !path.Found) return false;
                var cells = new List<Cell2>(path.NodesLeftCount + 1) { C2(p.Position) };
                List<IntVec3> nodes = path.NodesReversed;
                for (int k = nodes.Count - 1; k >= 0; k--) cells.Add(C2(nodes[k]));
                return RM_BlackSafetyKernel.RouteCellsAirSafe(cells, UnsafeAirAt);
            }
            finally
            {
                path?.ReleaseToPool();
            }
        }

        private bool FlameNear(IntVec3 c)
        {
            int n = GenRadial.NumCellsInRadius(FlameNearRadius);
            for (int k = 0; k < n; k++)
            {
                IntVec3 f = c + GenRadial.RadialPattern[k];
                if (f.InBounds(map) && FireAt(f)) return true;
            }
            return false;
        }

        /// <summary>The nearest black refuge for this pawn (RM_BlackSafetyKernel.IsRefuge), or Invalid. With cleanAirOnly
        /// the refuge must also be clean air (the smoke retreat's own standard).</summary>
        public IntVec3 BlackRefugeFor(Pawn p, bool cleanAirOnly)
        {
            if (!S.MovingFireEnabled || p == null || p.Map != map || blackSafeCells.Count == 0) return IntVec3.Invalid;
            var cands = new List<IntVec3>();
            int n = GenRadial.NumCellsInRadius(RefugeSearchRadius);
            for (int k = 1; k < n; k++)
            {
                IntVec3 c = p.Position + GenRadial.RadialPattern[k];
                if (c.InBounds(map) && blackSafe[Idx(c)]) cands.Add(c);
            }
            // nearest first; the cheap reads first, and a path is found only for a reachable cell with no flame beside it
            int pick = RM_BlackSafetyKernel.RefugePick(cands.Count, i => RefugeCellAt(cands[i]),
                cleanAirOnly ? RM_BreathingRule.CleanAir : double.MaxValue,
                i => p.CanReach(cands[i], PathEndMode.OnCell, Danger.Some), i => WalkedRouteAirSafe(p, cands[i]));
            return pick >= 0 ? cands[pick] : IntVec3.Invalid;
        }

        /// <summary>The kernel's cheap reads of one cell (RM_BlackSafetyKernel.RefugeCell).</summary>
        public RefugeCell RefugeCellAt(IntVec3 c)
        {
            if (!c.InBounds(map)) return new RefugeCell();
            int i = Idx(c);
            return new RefugeCell
            {
                InBounds = true, Standable = c.Standable(map), Burned = !RM_BlackSafetyKernel.OpenGroundCell(burnedTick[i], false),
                BlackSafe = blackSafe[i], FlameNear = blackSafe[i] && FlameNear(c), Air = hazardHead[i],
            };
        }
    }

    /// <summary>A pawn or animal fleeing a fire runs to the nearest safe black instead of over unburned fuel.</summary>
    [HarmonyPatch(typeof(FleeUtility), nameof(FleeUtility.FleeLargeFireJob))]
    public static class Patch_FleeUtility_FleeLargeFireJob
    {
        public static void Postfix(Pawn pawn, ref Job __result)
        {
            if (__result == null || __result.def != JobDefOf.Flee || !RM_IgnitionSettings.movingFireEnabled) return;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(pawn?.Map);
            if (m == null) return;
            IntVec3 refuge = m.BlackRefugeFor(pawn, false);
            if (refuge.IsValid) { __result.targetA = refuge; m.NoteRefuge(pawn, refuge); }
        }
    }
}
