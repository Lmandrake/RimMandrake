using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.EnvironmentalHazards
{
    public static class RM_RouteSettings
    {
        public static bool enabled=true;
        public static void ExposeData() => Scribe_Values.Look(ref enabled,"routineHazardAvoidanceEnabled",true);
        public static void Draw(Listing_Standard list) => list.CheckboxLabeled("Routine work avoids armed physical hazards",ref enabled,
            "On: routine player tasks detour or refuse; the named expedition order authorizes only its own trip and return.");
    }
    public static class RM_ExpeditionRoute
    {
        public static bool Allowed(Pawn pawn)
        {
            var driver = pawn?.jobs?.curDriver as RM_JobDriver_ExpeditionRoute;
            return driver != null && driver.Allows(pawn);
        }

        [ThreadStatic] private static bool checkingReachability;

        // ReservationUtility.CanReserveAndReach calls Pawn.CanReach before
        // ReservationManager.CanReserve. Reachability's region cache does not
        // know custom offsets; a positive coarse answer is refined by the real
        // shipped pathfinder, with the same customizer as execution. Validate
        // itself calls CanReach, hence the narrow re-entry scope.
        public static void Reachability_Postfix(IntVec3 start, LocalTargetInfo dest,
            PathEndMode peMode, TraverseParms traverseParams, ref bool __result)
        {
            Pawn p=traverseParams.pawn;
            if(!__result || checkingReachability || p?.Map==null || p.Flying) return;
            bool routine=RM_RouteSettings.enabled && p.Faction==Faction.OfPlayer && !Allowed(p);
            bool filtered=RM_RouteCellFilters.Key(p).Length>0;
            bool armed=false;
            if(routine) foreach(var c in p.Map.GetComponent<MapComponent_ContactVenom>().RoutineHazardCells()) {armed=true;break;}
            if(!armed && !filtered) return;
            checkingReachability=true;
            PawnPath path=null;
            try
            {
                path=p.Map.pathFinder.FindPathNow(start,dest,traverseParams,null,peMode);
                __result=path!=null && path.Found;
            }
            finally { if(path!=null)path.ReleaseToPool(); checkingReachability=false; }
        }

        // Original customizers remain untouched. Even if one plans across new
        // hazards, the execution boundary refuses the step before Position changes.
        public static bool Enter_Prefix(Pawn_PathFollower __instance, Pawn ___pawn)
        {
            Pawn p = ___pawn;
            if (p?.Map == null || p.Flying) return true;
            bool armed = p.Map.GetComponent<MapComponent_ContactVenom>().ArmedForRoutine(__instance.nextCell);
            bool physical = RM_EnvironmentalHazardsSettings.bodySizeBarrierEnabled
                && p.Map.GetComponent<RM_MapComponent_BodySizeBarrier>().Blocks(__instance.nextCell, p.BodySize);
            physical |= RM_RouteCellFilters.Forbidden(p, __instance.nextCell);
            if (RM_RoutePermissionKernel.MayEnter(RM_RouteSettings.enabled, p.Faction == Faction.OfPlayer, p.Flying,
                armed, physical, Allowed(p))) return true;
            __instance.StopDead();
            p.jobs.EndCurrentJob(JobCondition.Incompletable);
            if (p.Faction == Faction.OfPlayer)
                Messages.Message(p.LabelShortCap + " refuses an unauthorized or physically blocked thicket crossing.", p, MessageTypeDefOf.RejectInput, false);
            return false;
        }
    }

    // The saved job is the permission token. An unrelated forced haul, designation
    // or new job cannot share it. Origin and map are the actual issued chain scope.
    public class RM_JobDriver_ExpeditionRoute : JobDriver
    {
        protected int scopePawn = -1, scopeMap = -1, scopeJob = -1, phase = -1;
        protected IntVec3 origin = IntVec3.Invalid, destination = IntVec3.Invalid;
        protected virtual string TaskName => "travel";

        public string ReadToken(Pawn actual)
        {
            bool active=Allows(actual);
            return "{\"pawn\":"+RM_RuntimeEvidenceExports.Quote(scopePawn.ToString())+
                ",\"map\":"+RM_RuntimeEvidenceExports.Quote(scopeMap.ToString())+
                ",\"job\":"+RM_RuntimeEvidenceExports.Quote(scopeJob.ToString())+
                ",\"active\":"+(active?"true":"false")+",\"phase\":"+phase+
                ",\"issued\":"+job.startTick+",\"origin\":"+RM_RuntimeEvidenceExports.Cell(origin)+
                ",\"destination\":"+RM_RuntimeEvidenceExports.Cell(destination)+
                ",\"tasks\":["+RM_RuntimeEvidenceExports.Quote(TaskName)+"]}";
        }

        public bool Allows(Pawn actual) => actual != null && actual.Map != null && actual.CurJob == job
            && !ended && origin.IsValid
            && RM_RoutePermissionKernel.Matches(scopePawn, scopeMap, scopeJob,
                actual.thingIDNumber, actual.Map.uniqueID, actual.CurJob.loadID, phase);

        public override bool TryMakePreToilReservations(bool errorOnFailed) => true;

        protected Toil BeginTrip()
        {
            Toil begin = ToilMaker.MakeToil("ExpeditionScope");
            begin.initAction = () => {
                origin = pawn.Position; destination = job.targetA.Cell;
                scopePawn = pawn.thingIDNumber; scopeMap = pawn.Map.uniqueID; scopeJob = job.loadID; phase = 0;
            };
            begin.defaultCompleteMode = ToilCompleteMode.Instant;
            return begin;
        }
        protected override IEnumerable<Toil> MakeNewToils()
        {
            yield return BeginTrip();
            yield return Toils_Goto.GotoCell(TargetIndex.A, PathEndMode.OnCell);
            Toil turn = ToilMaker.MakeToil("ExpeditionReturn");
            turn.initAction = () => { phase = 1; job.targetB = origin; };
            turn.defaultCompleteMode = ToilCompleteMode.Instant;
            yield return turn;
            yield return Toils_Goto.GotoCell(TargetIndex.B, PathEndMode.OnCell);
            Toil revoke = ToilMaker.MakeToil("ExpeditionFinished");
            revoke.initAction = () => phase = 2;
            revoke.defaultCompleteMode = ToilCompleteMode.Instant;
            yield return revoke;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref scopePawn, "routeScopePawn", -1);
            Scribe_Values.Look(ref scopeMap, "routeScopeMap", -1);
            Scribe_Values.Look(ref scopeJob, "routeScopeJob", -1);
            Scribe_Values.Look(ref phase, "routePhase", -1);
            Scribe_Values.Look(ref origin, "routeOrigin", IntVec3.Invalid);
            Scribe_Values.Look(ref destination, "routeDestination", IntVec3.Invalid);
        }
    }

    public class RM_JobDriver_ExpeditionHaul : RM_JobDriver_ExpeditionRoute
    {
        protected override string TaskName => "haul";
        public override bool TryMakePreToilReservations(bool errorOnFailed)
            => pawn.Reserve(job.targetA,job,1,-1,null,errorOnFailed);
        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOnDestroyedOrNull(TargetIndex.A);
            yield return BeginTrip();
            yield return Toils_Goto.GotoThing(TargetIndex.A,PathEndMode.ClosestTouch);
            yield return Toils_Haul.StartCarryThing(TargetIndex.A);
            Toil turn=ToilMaker.MakeToil("ExpeditionHaulReturn");
            turn.initAction=()=>{phase=1;job.targetB=origin;};
            turn.defaultCompleteMode=ToilCompleteMode.Instant;
            yield return turn;
            yield return Toils_Goto.GotoCell(TargetIndex.B,PathEndMode.OnCell);
            yield return Toils_Haul.PlaceHauledThingInCell(TargetIndex.B,null,false);
            Toil end=ToilMaker.MakeToil("ExpeditionHaulFinished");
            end.initAction=()=>phase=2;
            end.defaultCompleteMode=ToilCompleteMode.Instant;
            yield return end;
        }
    }

    public class RM_FloatMenuOptionProvider_ExpeditionRoute : FloatMenuOptionProvider
    {
        protected override bool Drafted => true;
        protected override bool Undrafted => true;
        protected override bool Multiselect => false;
        protected override FloatMenuOption GetSingleOptionFor(Thing item,FloatMenuContext context)
        {
            Pawn p=context.FirstSelectedPawn;
            if (!RM_RouteSettings.enabled || p?.Map==null || p.Faction!=Faction.OfPlayer
                || item==null || !item.Spawned || !item.def.EverHaulable || item.stackCount<=0
                || !p.CanReserve(item) || !p.health.capacities.CapableOf(PawnCapacityDefOf.Manipulation)) return null;
            bool any=false;
            foreach(var c in p.Map.GetComponent<MapComponent_ContactVenom>().RoutineHazardCells()) {any=true;break;}
            if(!any)return null;
            return new FloatMenuOption("Expedition: bring this stack back here",()=>{
                Job job=JobMaker.MakeJob(DefDatabase<JobDef>.GetNamed("RM_ExpeditionHaul"),item,p.Position);
                job.count=item.stackCount;
                if(p.jobs.TryTakeOrderedJob(job))
                    Messages.Message(p.LabelShortCap+" takes an expedition haul for this stack and return only.",p,MessageTypeDefOf.TaskCompletion,false);
            });
        }
        protected override FloatMenuOption GetSingleOption(FloatMenuContext context)
        {
            Pawn p = context.FirstSelectedPawn;
            if (!RM_RouteSettings.enabled || p?.Map == null || p.Faction != Faction.OfPlayer || p.Dead || p.Downed) return null;
            var hazards = p.Map.GetComponent<MapComponent_ContactVenom>();
            // Offer only on maps with opted-in physical hazards, never every map.
            bool any = false;
            foreach (var c in hazards.RoutineHazardCells()) { any = true; break; }
            if (!any) return null;
            IntVec3 destination = context.ClickedCell;
            if (!destination.Standable(p.Map)) return null;
            return new FloatMenuOption("Expedition: cross hazards to this cell and return", () => {
                JobDef def = DefDatabase<JobDef>.GetNamed("RM_ExpeditionRoute");
                Job job = JobMaker.MakeJob(def, destination);
                if (p.jobs.TryTakeOrderedJob(job))
                    Messages.Message(p.LabelShortCap + " takes an expedition order for this trip and return only.", p, MessageTypeDefOf.TaskCompletion, false);
            });
        }
    }
}
