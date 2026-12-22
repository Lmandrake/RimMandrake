// Fire sense & meal before fire duty (bar fire_sense, Ignition 0.2.0; moved from Pyrelands).
// Works on any map by physical conditions (fire burns on the map, no biome gate), governed by plain Mod Settings switches
// RM_IgnitionSettings.fireSenseEnabled and RM_IgnitionSettings.mealBeforeFireDutyEnabled.
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Ignition
{
    [DefOf]
    public static class RM_IgnitionFireSenseDefOf
    {
        public static JobDef RM_IgnitionStepAwayFromFire;
        static RM_IgnitionFireSenseDefOf() => DefOfHelper.EnsureInitializedInCtor(typeof(RM_IgnitionFireSenseDefOf));
    }

    public static class RM_IgnitionFireSense
    {
        internal static bool HasFire(Map map) =>
            map != null && map.listerThings.ThingsOfDef(ThingDefOf.Fire).Count > 0;

        public static bool FireWithin(Map map, IntVec3 c, float radius)
        {
            int n = GenRadial.NumCellsInRadius(radius);
            for (int i = 0; i < n; i++)
            {
                IntVec3 x = c + GenRadial.RadialPattern[i];
                if (x.InBounds(map) && x.ContainsStaticFire(map)) return true;
            }
            return false;
        }
    }

    [HarmonyPatch(typeof(RCellFinder), "CanWanderToCell")]
    public static class Patch_RCellFinder_CanWanderToCell_FireSense
    {
        public static void Postfix(IntVec3 c, Pawn pawn, int tryIndex, ref bool __result)
        {
            if (!__result || pawn == null) return;
            Map map = pawn.Map;
            if (!RM_IgnitionFireSense.HasFire(map)) return;
            if (RM_FireSenseKernel.ShouldBlockWander(
                RM_IgnitionSettings.fireSenseEnabled,
                true,
                pawn.RaceProps.Humanlike,
                tryIndex,
                RM_IgnitionFireSense.FireWithin(map, c, (float)RM_FireSenseKernel.WanderClear)))
            {
                __result = false;
            }
        }
    }

    [HarmonyPatch(typeof(JoyGiver_GoForWalk), nameof(JoyGiver_GoForWalk.TryGiveJob))]
    public static class Patch_JoyGiver_GoForWalk_FireSense
    {
        public static void Postfix(Pawn pawn, ref Job __result)
        {
            if (__result == null || pawn == null) return;
            Map map = pawn.Map;
            if (!RM_IgnitionFireSense.HasFire(map)) return;
            if (!RM_FireSenseKernel.ShouldBlockWander(
                RM_IgnitionSettings.fireSenseEnabled, true, pawn.RaceProps.Humanlike, 0, true))
                return;
            float clear = (float)RM_FireSenseKernel.WanderClear;
            if (RM_IgnitionFireSense.FireWithin(map, __result.targetA.Cell, clear))
            {
                __result = null;
                return;
            }
            if (__result.targetQueueA == null) return;
            for (int i = 0; i < __result.targetQueueA.Count; i++)
            {
                if (RM_IgnitionFireSense.FireWithin(map, __result.targetQueueA[i].Cell, clear))
                {
                    __result = null;
                    return;
                }
            }
        }
    }

    /// <summary>Inserted into HumanlikeConstant after JobGiver_FleePotentialExplosion: a person steps off ground
    /// that fire has reached or is about to reach, on their side of any wall.</summary>
    public class JobGiver_RM_IgnitionStepAwayFromFire : ThinkNode_JobGiver
    {
        private static readonly List<Cell2> nearFireCells = new List<Cell2>();
        private static readonly List<Thing> nearFireThings = new List<Thing>();

        protected override Job TryGiveJob(Pawn pawn)
        {
            Map map = pawn?.Map;
            bool hasFire = RM_IgnitionFireSense.HasFire(map);
            Job cur = pawn?.CurJob;
            bool exemptJob = cur != null && (
                cur.def == RM_IgnitionFireSenseDefOf.RM_IgnitionStepAwayFromFire
                || cur.def == JobDefOf.Flee
                || cur.def == JobDefOf.BeatFire
                || cur.def == JobDefOf.ExtinguishSelf
                || cur.playerForced
                || cur.workGiverDef?.workType == WorkTypeDefOf.Firefighter);
            bool friendly = pawn?.Faction != null && !pawn.HostileTo(Faction.OfPlayer);
            bool carryingPawn = pawn?.carryTracker?.CarriedThing is Pawn;
            bool forcedSoon = pawn != null && PawnUtility.PlayerForcedJobNowOrSoon(pawn);
            bool aiming = RM_IgnitionMapComponent.AimingSprayer(pawn);

            // Fast pre-gate before scanning nearby cells.
            RM_StepAwayVerdict pre = RM_FireSenseKernel.StepAwayGate(
                RM_IgnitionSettings.fireSenseEnabled,
                hasFire,
                pawn != null && pawn.RaceProps.Humanlike,
                pawn != null && pawn.Drafted,
                pawn != null && pawn.Downed,
                pawn != null && pawn.health != null && pawn.health.CanCrawl,
                friendly,
                exemptJob,
                carryingPawn,
                forcedSoon,
                aiming,
                hasThreateningFire: true);
            if (pre != RM_StepAwayVerdict.StepAway && pre != RM_StepAwayVerdict.CrawlAway) return null;
            // A pawn that cannot catch fire has nothing to step away from (a people whose wraps do not burn work the black
            // beside the flames). Read after the gate, so the stat is only asked when a move was about to be given.
            if (pawn.GetStatValue(StatDefOf.Flammability) <= 0f) return null;

            IntVec3 p = pawn.Position;
            Room room = p.GetRoom(map);
            int pawnRoom = room != null ? room.ID : -1;
            RM_IgnitionMapComponent comp = RM_IgnitionMapComponent.Of(map);
            WindSample wind = comp != null ? comp.WindAt(p) : new WindSample(0.0, 0.0);

            nearFireCells.Clear();
            nearFireThings.Clear();
            int scan = GenRadial.NumCellsInRadius(2.9f);
            for (int i = 0; i < scan; i++)
            {
                IntVec3 c = p + GenRadial.RadialPattern[i];
                if (!c.InBounds(map)) continue;
                Fire f = c.GetFirstThing<Fire>(map);
                if (f == null) continue;
                Room fr = c.GetRoom(map);
                int fireRoom = fr != null ? fr.ID : -1;
                bool lineClear = c == p || GenSight.LineOfSight(p, c, map, skipFirstCell: true);
                if (RM_FireSenseKernel.IsThreateningFire(p.x, p.z, pawnRoom, c.x, c.z, fireRoom, wind, lineClear))
                {
                    nearFireCells.Add(new Cell2(c.x, c.z));
                    nearFireThings.Add(f);
                }
            }
            if (nearFireCells.Count == 0) return null;

            bool crawl = pre == RM_StepAwayVerdict.CrawlAway;
            bool ClearAndReachable(int cx, int cz, double clr)
            {
                var c = new IntVec3(cx, 0, cz);
                return c.InBounds(map) && c.Standable(map) && !c.IsForbidden(pawn)
                    && !RM_IgnitionFireSense.FireWithin(map, c, (float)clr)
                    && pawn.CanReach(c, PathEndMode.OnCell, Danger.Some);
            }

            IntVec3 dest;
            if (RM_FireSenseKernel.PickStepAwayDest(p.x, p.z, nearFireCells, crawl, ClearAndReachable, out Cell2 picked))
            {
                dest = new IntVec3(picked.X, 0, picked.Y);
            }
            else if (!crawl)
            {
                dest = CellFinderLoose.GetFleeDest(pawn, nearFireThings, 10f);
                if (!dest.IsValid || dest == p || !ClearAndReachable(dest.x, dest.z, RM_FireSenseKernel.SafeClear))
                    return null;
            }
            else
            {
                return null;
            }

            if (comp != null) comp.fireSenseSteps++;
            Job job = JobMaker.MakeJob(RM_IgnitionFireSenseDefOf.RM_IgnitionStepAwayFromFire, dest);
            job.locomotionUrgency = LocomotionUrgency.Jog;
            job.expiryInterval = 600;
            return job;
        }
    }

    /// <summary>Gates RM_IgnitionEatBeforeFireDuty: an urgently hungry undrafted colonist eats before taking
    /// emergency fire duty on any map where a fire burns (physical conditions, no biome gate).</summary>
    public class ThinkNode_ConditionalIgnitionFireDutyColonist : ThinkNode_Conditional
    {
        protected override bool Satisfied(Pawn pawn)
        {
            if (pawn == null) return false;
            bool hungry = pawn.needs?.food != null && pawn.needs.food.CurCategory >= HungerCategory.UrgentlyHungry;
            return RM_FireSenseKernel.ShouldEatBeforeFireDuty(
                RM_IgnitionSettings.mealBeforeFireDutyEnabled,
                RM_IgnitionFireSense.HasFire(pawn.Map),
                pawn.IsColonist,
                pawn.Drafted,
                hungry);
        }
    }
}
