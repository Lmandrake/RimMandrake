using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    /// <summary>Bridge probe for bar 11. State("") reads the nest (can a walker reach it from the map edge?), its eggs,
    /// and every soorrak (flight state, job, movement counters, distance to nest). SendOut("") sends one soorrak far
    /// across the map and back.</summary>
    public static class RM_SoorrakProbe
    {
        private static ThingDef NestDef => DefDatabase<ThingDef>.GetNamedSilentFail("RM_SoorrakNest");

        public static string State(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null)
            {
                return "no map";
            }
            var sb = new StringBuilder();
            sb.Append("soorrakNest switch=").Append(RM_ScopeAsk.SoorrakNest)
              .Append(" overFogHook=").Append(RM_SoorrakFlightPatches.cullHooked)
              .Append(" framesShownOverFog=").Append(RM_SoorrakFlightPatches.framesShownOverFog)
              .Append(" liftHook=").Append(RM_SoorrakFlightPatches.liftHooked)
              .Append(" tintHook=").Append(RM_SoorrakFlightPatches.tintHooked).Append(" framesTinted=").Append(RM_SoorrakFlightPatches.framesTinted)
              .Append(" framesLifted=").Append(RM_SoorrakFlightPatches.framesLifted).Append('\n');
            List<Thing> nests = NestDef == null ? new List<Thing>() : map.listerThings.ThingsOfDef(NestDef);
            if (nests.Count == 0)
            {
                sb.Append("no nest on this map\n");
            }
            foreach (Thing nest in nests)
            {
                IntVec3 c = nest.Position;
                bool walkPass = map.reachability.CanReachMapEdge(c, TraverseParms.For(TraverseMode.PassDoors));
                bool walkClosed = map.reachability.CanReachMapEdge(c, TraverseParms.For(TraverseMode.NoPassClosedDoors));
                int eggs = 0;
                var eggNames = new List<string>();
                foreach (IntVec3 cell in nest.OccupiedRect())
                {
                    foreach (Thing t in cell.GetThingList(map))
                    {
                        if (t.def.defName.StartsWith("RM_SoorrakEgg"))
                        {
                            eggs += t.stackCount;
                            eggNames.Add(t.def.defName + "x" + t.stackCount);
                        }
                    }
                }
                int rockRing = 0, ringCells = 0;
                foreach (IntVec3 cell in nest.OccupiedRect().ExpandedBy(1).EdgeCells)
                {
                    if (!cell.InBounds(map)) continue;
                    ringCells++;
                    if (!cell.Walkable(map)) rockRing++;
                }
                sb.Append("nest ").Append(nest.ThingID).Append(" cell=").Append(c)
                  .Append(" walkerReachesFromEdge(PassDoors)=").Append(walkPass)
                  .Append(" (NoPassClosedDoors)=").Append(walkClosed)
                  .Append(" wallCells=").Append(rockRing).Append('/').Append(ringCells)
                  .Append(" roofed=").Append(c.Roofed(map))
                  .Append(" fogged=").Append(c.Fogged(map))
                  .Append(" eggs=").Append(eggs).Append(eggNames.Count > 0 ? " [" + string.Join(", ", eggNames) + "]" : "")
                  .Append('\n');
            }
            int n = 0;
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                if (p.def.defName != "RM_Soorrak")
                {
                    continue;
                }
                n++;
                RM_CompSoorrakNest comp = p.TryGetComp<RM_CompSoorrakNest>();
                int air = comp?.ticksFlown ?? 0, foot = comp?.ticksOnFoot ?? 0;
                float share = air + foot > 0 ? (float)air / (air + foot) : 0f;
                sb.Append("soorrak ").Append(p.ThingID).Append(" cell=").Append(p.Position)
                  .Append(" flying=").Append(p.Flying)
                  .Append(" overFog=").Append(p.Position.Fogged(map))
                  .Append(" job=").Append(p.CurJobDef?.defName ?? "none")
                  .Append(" moving=").Append(p.pather != null && p.pather.Moving)
                  .Append(" ticksFlown=").Append(air).Append(" ticksOnFoot=").Append(foot)
                  .Append(" airShare=").Append(share.ToString("F2"))
                  .Append(" cellsSoared=").Append(comp?.cellsFlown ?? 0)
                  .Append(" home=").Append(comp != null && comp.HasHome ? comp.Home.ToString() : "none")
                  .Append(" distToNest=").Append(comp != null && comp.HasHome ? p.Position.DistanceTo(comp.Home).ToString("F1") : "-")
                  .Append(" food=").Append(p.needs?.food?.CurLevelPercentage.ToString("F2") ?? "-")
                  .Append(" rest=").Append(p.needs?.rest?.CurLevelPercentage.ToString("F2") ?? "-")
                  .Append(" mental=").Append(p.MentalStateDef?.defName ?? "none")
                  .Append(" decision=").Append(comp?.lastDecision ?? "-")
                  .Append('\n');
            }
            if (n == 0)
            {
                sb.Append("no soorrak on this map\n");
            }
            return sb.ToString();
        }

        public static string SendOut(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null)
            {
                return "no map";
            }
            Pawn p = map.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.def.defName == "RM_Soorrak" && !x.Dead && !x.Downed && x.jobs != null);
            if (p == null)
            {
                return "no soorrak";
            }
            RM_CompSoorrakNest comp = p.TryGetComp<RM_CompSoorrakNest>();
            IntVec3 far = IntVec3.Invalid;
            float bestD = 0f;
            TraverseParms walker = TraverseParms.For(TraverseMode.PassDoors);
            for (int i = 0; i < 200; i++)
            {
                IntVec3 c = CellFinder.RandomCell(map);
                if (!c.Standable(map) || c.Roofed(map) || !map.reachability.CanReachMapEdge(c, walker))
                {
                    continue;
                }
                float d = c.DistanceTo(p.Position);
                if (d > bestD)
                {
                    bestD = d;
                    far = c;
                }
            }
            if (!far.IsValid)
            {
                return "no far cell";
            }
            bool reachable = p.CanReach(far, PathEndMode.OnCell, Danger.Deadly);
            Job outJob;
            string how;
            if (reachable)
            {
                outJob = JobMaker.MakeJob(JobDefOf.GotoWander, far); // a vanilla move: core flight decides takeoff
                outJob.locomotionUrgency = LocomotionUrgency.Jog;
                how = "GotoWander (vanilla flight)";
            }
            else
            {
                outJob = RM_SoorrakFlightUtil.SoarTo(far);
                how = "soar (from the nest)";
            }
            if (outJob == null)
            {
                return "no soar JobDef";
            }
            outJob.playerForced = true; // the nest comp leaves a forced trip alone
            p.jobs.StartJob(outJob, JobCondition.InterruptForced, null, false, true);
            IntVec3 back = comp != null && comp.HasHome ? comp.Home : p.Position;
            Job backJob = comp != null && comp.HasHome ? RM_SoorrakFlightUtil.SoarTo(back) : JobMaker.MakeJob(JobDefOf.GotoWander, back);
            if (backJob != null)
            {
                backJob.playerForced = true;
                p.jobs.jobQueue.EnqueueLast(backJob);
            }
            return p.ThingID + " out to " + far + " (" + bestD.ToString("F0") + " cells) by " + how + ", then back to " + back + " by " + (backJob?.def.defName ?? "none");
        }
    }
}
