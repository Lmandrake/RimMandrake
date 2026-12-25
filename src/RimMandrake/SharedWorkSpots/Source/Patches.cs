using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace SharedWorkSpots
{
    /// <summary>
    /// Bar 1. Vanilla refuses a placement whose worker spot equals another thing's worker spot
    /// ("InteractionSpotOverlaps" / "InteractionSpotWillOverlap"). With the switch on, accept it.
    /// The two other vanilla rules live in GenConstruct (InteractionCellStandable,
    /// NotBlockingAnyInteractionCells) and are not touched.
    /// </summary>
    [HarmonyPatch(typeof(PlaceWorker_PreventInteractionSpotOverlap), nameof(PlaceWorker_PreventInteractionSpotOverlap.AllowsPlacing))]
    public static class Patch_AllowSharedSpot
    {
        public static bool Prefix(ref AcceptanceReport __result)
        {
            if (!SharedWorkSpotsMod.Enabled) return true;
            __result = AcceptanceReport.WasAccepted;
            return false;
        }
    }

    /// <summary>
    /// Bar 2. A building whose spot is shared cannot be reserved while another pawn holds a
    /// reservation on a building that shares that spot. Vanilla already does this for bill and
    /// research jobs (they reserve the spot cell itself); this covers every other job that
    /// reserves only the building.
    /// </summary>
    [HarmonyPatch(typeof(ReservationManager), nameof(ReservationManager.CanReserve))]
    public static class Patch_PartnerBusy
    {
        public static void Postfix(ReservationManager __instance, ref bool __result, Pawn claimant, LocalTargetInfo target, bool ignoreOtherReservations)
        {
            if (!__result || ignoreOtherReservations || !SharedWorkSpotsMod.Enabled) return;
            if (!(target.Thing is Building b) || !b.def.HasSingleOrMultipleInteractionCells) return;
            Map map = b.Map;
            if (map == null) return;
            SpotRegistry reg = SpotRegistry.For(map);
            List<Building> partners = reg.PartnersOf(b);
            if (partners == null) return;
            // A pawn that already holds this building keeps it.
            if (__instance.ReservedBy(b, claimant)) return;
            // F12: a bench kept for the worker who stepped aside for an eater and is on his way back.
            // N2 (0.3.8): the hold covers every building on the stool (taking paste is never refused).
            if (!(b is Building_NutrientPasteDispenser) && StepAside.HeldForOther(b, partners, claimant))
            {
                __result = false;
                return;
            }
            for (int i = 0; i < partners.Count; i++)
            {
                Pawn other = __instance.FirstRespectedReserver(partners[i], claimant);
                if (other != null && other != claimant && other.Spawned)
                {
                    __result = false;
                    return;
                }
            }
        }
    }

    /// <summary>
    /// Bar 2, the part a watcher sees. Vanilla lets an idle colonist wander onto a bench's worker spot and
    /// stand beside whoever works there. On a shared spot that looks like two colonists using one cell, so
    /// idle wandering does not pick a shared spot while one of its buildings is held by someone else.
    /// </summary>
    [HarmonyPatch(typeof(RCellFinder), "CanWanderToCell")]
    public static class Patch_NoWanderOntoBusySharedSpot
    {
        public static void Postfix(ref bool __result, IntVec3 c, Pawn pawn)
        {
            if (!__result || !SharedWorkSpotsMod.Enabled || pawn == null) return;
            Map map = pawn.Map;
            if (map == null) return;
            if (SpotRegistry.For(map).IsClaimedSharedSpot(c, map, pawn)) __result = false;
        }
    }

    /// <summary>
    /// The idle "stand here a moment" choice. A colonist whose last job ended on a shared spot that someone else
    /// holds (they cleaned there, or walked in as the worker took the bench) walks a few cells on instead.
    /// </summary>
    [HarmonyPatch(typeof(JobGiver_Wander), "TryGiveJob")]
    public static class Patch_NoIdlingOnBusySharedSpot
    {
        public static void Postfix(ref Job __result, Pawn pawn)
        {
            if (__result == null || __result.def != JobDefOf.Wait_Wander || !SharedWorkSpotsMod.Enabled) return;
            if (pawn == null || !pawn.Spawned || !pawn.RaceProps.Humanlike) return;
            Map map = pawn.Map;
            if (!SpotRegistry.For(map).IsClaimedSharedSpot(pawn.Position, map, pawn)) return;
            IntVec3 dest = RCellFinder.RandomWanderDestFor(pawn, pawn.Position, 4f, null, Danger.None);
            if (!dest.IsValid || dest == pawn.Position) return;
            Job go = JobMaker.MakeJob(JobDefOf.GotoWander, dest);
            go.locomotionUrgency = LocomotionUrgency.Walk;
            go.checkOverrideOnExpire = true;
            __result = go;
        }
    }

    /// <summary>
    /// Bar 2 again: when a pawn stops on a shared spot, the one who came to work has the cell alone and
    /// one who came only to idle or relax there beside a worker moves on. See SpotRegistry.Notify_Arrived.
    /// </summary>
    [HarmonyPatch(typeof(Pawn_PathFollower), "PatherArrived")]
    public static class Patch_ArrivedOnSharedSpot
    {
        public static void Postfix(Pawn ___pawn)
        {
            if (!SharedWorkSpotsMod.Enabled || ___pawn == null || !___pawn.Spawned || ___pawn.pather.Moving) return;
            if (!___pawn.RaceProps.Humanlike) return;
            SpotRegistry.For(___pawn.Map).Notify_Arrived(___pawn);
        }
    }

    /// <summary>
    /// A player-forced order takes its target even when it is reserved, and vanilla then ends the job
    /// of whoever held that target or its spot. Do the same for whoever holds a building that shares
    /// the spot, so a forced order never leaves two pawns on one spot.
    /// </summary>
    [HarmonyPatch(typeof(ReservationManager), nameof(ReservationManager.Reserve))]
    public static class Patch_ForcedOrderClearsPartner
    {
        private static readonly List<ReservationManager.Reservation> tmp = new List<ReservationManager.Reservation>();

        public static void Postfix(ReservationManager __instance, bool __result, Pawn claimant, Job job, LocalTargetInfo target)
        {
            if (!__result || job == null || !job.playerForced || !SharedWorkSpotsMod.Enabled) return;
            if (!(target.Thing is Building b) || !b.Spawned || !b.def.HasSingleOrMultipleInteractionCells) return;
            // F11 (0.3.6): an ordered eater's hold on a shared dispenser is DispenserRule.Claim's; the worker there
            // steps aside and comes back (StepAside) instead of losing his bill.
            if (b is Building_NutrientPasteDispenser && DispenserRule.IsEaterJob(job)) return;
            List<Building> partners = SpotRegistry.For(b.Map).PartnersOf(b);
            if (partners == null) return;
            tmp.Clear();
            List<ReservationManager.Reservation> all = __instance.ReservationsReadOnly;
            for (int i = 0; i < all.Count; i++)
            {
                ReservationManager.Reservation r = all[i];
                if (r.Claimant != claimant && r.Target.Thing is Building other && partners.Contains(other)
                    && __instance.FirstRespectedReserver(other, claimant) != null)
                {
                    tmp.Add(r);
                }
            }
            for (int i = 0; i < tmp.Count; i++)
            {
                tmp[i].Claimant.jobs?.EndCurrentOrQueuedJob(tmp[i].Job, JobCondition.InterruptForced);
            }
            tmp.Clear();
        }
    }

    /// <summary>
    /// Bar 3. Only one of the buildings on a shared spot can be worked at a time, and a pawn standing
    /// on the spot is equally near both, so without help the same bench wins every time and its
    /// partner never gets worked. Two rules, both only for unforced work:
    /// 1. When a pawn could do a bill at this bench, and a partner bench that was worked less recently
    ///    also has a bill this pawn could do right now, this bench stands back and the pawn takes the partner.
    /// 2. When the pawn cannot work that partner but an idle colonist can, this bench stands back and
    ///    the idle colonist is sent looking for work at once, so the spot changes hands. The bench keeps
    ///    standing back for PromiseTicks or until the partner is taken. Tried at most once per partner
    ///    per HandOverRetryTicks until the partner has been worked.
    /// 3. When nobody is idle but a colonist busy with work that ranks lower for them than that partner's bills
    ///    can work it, this bench stands back for BusyPromiseTicks so that colonist finds the spot free when
    ///    their current job ends. Same once-per-HandOverRetryTicks limit.
    /// </summary>
    [HarmonyPatch(typeof(WorkGiver_DoBill), nameof(WorkGiver_DoBill.JobOnThing))]
    public static class Patch_TakeTurns
    {
        private static bool asking;

        /// <summary>Set while a worker who stepped aside for a paste eater asks for his bill back: that is not a new turn.</summary>
        internal static bool resuming;

        private static readonly System.Func<WorkGiver_DoBill, Pawn, IBillGiver, bool, Job> startOrResume =
            AccessTools.MethodDelegate<System.Func<WorkGiver_DoBill, Pawn, IBillGiver, bool, Job>>(
                AccessTools.Method(typeof(WorkGiver_DoBill), "StartOrResumeBillJob"));

        /// <summary>P4: would vanilla give this pawn a job at this bench if no eater held the spot? Vanilla's own
        /// checks, minus the reservations; a refusal leaves vanilla's own reason (or none) in JobFailReason.</summary>
        private static readonly List<int> tmpNext = new List<int>();

        private static bool WouldWorkIfSpotFree(WorkGiver_DoBill wg, Pawn pawn, Building bench)
        {
            if (!(bench is IBillGiver bg) || !wg.ThingIsUsableBillGiver(bench) || !bg.BillStack.AnyShouldDoNow
                || !bg.UsableForBillsAfterFueling() || bench.IsBurning()) return false;
            // L8 (0.3.8): a bench he may not or cannot get to is not "waiting for the meal".
            if (bench.IsForbidden(pawn) || !pawn.CanReach(bench, PathEndMode.InteractionCell, Danger.Deadly)) return false;
            CompRefuelable fuel = bench.TryGetComp<CompRefuelable>();
            if (fuel != null && !fuel.HasFuel) return RefuelWorkGiverUtility.CanRefuel(pawn, bench, true);
            // L8: vanilla's bill check pushes a bill's next ingredient search back when it fails for a pawn the menu
            // is not being made for; this is only a question, so put those times back.
            BillStack stack = bg.BillStack;
            tmpNext.Clear();
            for (int i = 0; i < stack.Count; i++) tmpNext.Add(stack[i].nextTickToSearchForIngredients);
            asking = true;
            try { return startOrResume(wg, pawn, bg, true) != null; }
            finally
            {
                asking = false;
                if (stack.Count == tmpNext.Count)
                    for (int i = 0; i < tmpNext.Count; i++) stack[i].nextTickToSearchForIngredients = tmpNext[i];
                tmpNext.Clear();
            }
        }

        public static void Postfix(WorkGiver_DoBill __instance, ref Job __result, Pawn pawn, Thing thing, bool forced)
        {
            // F9: a player order on a bench whose spot is held for an eater at the shared dispenser shows greyed,
            // with the reason, instead of no entry at all. P4 (0.3.7): only when the pawn could work there otherwise.
            if (__result == null && forced && !asking && SharedWorkSpotsMod.Enabled && thing is Building fb && fb.Spawned
                && !JobFailReason.HaveReason)
            {
                Pawn eater = DispenserRule.EaterHolding(fb, pawn);
                if (eater != null && WouldWorkIfSpotFree(__instance, pawn, fb)) JobFailReason.Is("SWS_WaitingForMeal".Translate(eater.LabelShort));
            }
            if (__result == null || forced || asking || resuming || !SharedWorkSpotsMod.Enabled) return;
            if (!(thing is Building b) || !b.Spawned) return;
            SpotRegistry reg = SpotRegistry.For(b.Map);
            List<Building> partners = reg.PartnersOf(b);
            if (partners == null) return;
            // A pawn already working this bench re-asks now and then (job override checks); that is not a new turn.
            if (b.Map.reservationManager.ReservedBy(b, pawn)) return;
            // Nor is a worker coming back to the bench he stepped aside from.
            if (StepAside.HeldFor(b, pawn)) return;
            // N2 (0.3.8): while another bench on this stool is kept for him, he finishes there first.
            if (StepAside.HoldsPartnerOf(b, partners, pawn))
            {
                __result = null;
                return;
            }
            int mine = reg.LastBillTick(b);
            for (int i = 0; i < partners.Count; i++)
            {
                Building p = partners[i];
                if (!(p is IBillGiver) || reg.LastBillTick(p) >= mine) continue;
                if (PawnHasBillJobAt(pawn, p))
                {
                    __result = null;
                    return;
                }
            }
            int now = Find.TickManager.TicksGame;
            for (int i = 0; i < partners.Count; i++)
            {
                Building p = partners[i];
                if (!(p is IBillGiver) || reg.LastBillTick(p) >= mine) continue;
                // Still waiting for the colonist it was handed to: keep standing back (the work search asks more than once).
                if (reg.Promised(p, now))
                {
                    __result = null;
                    return;
                }
                if (!reg.MayTryHandOver(p, now)) continue;
                reg.NoteHandOverTried(p, now);
                Pawn taker = IdleColonistWithBillAt(pawn, p);
                if (taker != null)
                {
                    reg.Promise(p, now, SpotRegistry.PromiseTicks);
                    // The idle job ends on the taker's own next tick and the normal work search follows.
                    taker.CurJob.expiryInterval = 1;
                    taker.CurJob.checkOverrideOnExpire = false;
                    __result = null;
                    return;
                }
                // Nobody idle. A colonist in the middle of work that ranks below the partner's bills in their own
                // work order would have been at the partner had the spot been free. Keep the spot free for a while
                // so they find it when their current job ends. Their job is not interrupted.
                if (BusyColonistWhoWouldRatherWork(pawn, p) != null)
                {
                    reg.Promise(p, now, SpotRegistry.BusyPromiseTicks);
                    __result = null;
                    return;
                }
            }
        }

        private static Pawn IdleColonistWithBillAt(Pawn asker, Building bench)
        {
            List<Pawn> colonists = bench.Map.mapPawns.FreeColonistsSpawned;
            for (int i = 0; i < colonists.Count; i++)
            {
                Pawn x = colonists[i];
                if (x == asker || StepAside.IsWaiting(x)) continue;
                bool idle = x.CurJob != null && !x.Drafted && x.mindState.IsIdle;
                bool has = idle && PawnHasBillJobAt(x, bench);
                if (has) return x;
            }
            return null;
        }

        private static Pawn BusyColonistWhoWouldRatherWork(Pawn asker, Building bench)
        {
            List<Pawn> colonists = bench.Map.mapPawns.FreeColonistsSpawned;
            for (int i = 0; i < colonists.Count; i++)
            {
                Pawn x = colonists[i];
                if (x == asker || x.Drafted || x.Downed || x.InMentalState || !x.Awake() || x.workSettings == null) continue;
                Job j = x.CurJob;
                if (j == null || j.playerForced || j.workGiverDef == null) continue;
                // Their current work must come after this bench's bills in their own order.
                List<WorkGiver> givers = x.workSettings.WorkGiversInOrderNormal;
                bool benchFirst = false;
                for (int k = 0; k < givers.Count; k++)
                {
                    if (givers[k].def == j.workGiverDef) break;
                    if (givers[k] is WorkGiver_DoBill g && g.ThingIsUsableBillGiver(bench)) { benchFirst = true; break; }
                }
                bool has = benchFirst && PawnHasBillJobAt(x, bench);
                if (has) return x;
            }
            return null;
        }

        private static bool PawnHasBillJobAt(Pawn pawn, Building bench)
        {
            if (pawn.workSettings == null) return false;
            List<WorkGiver> givers = pawn.workSettings.WorkGiversInOrderNormal;
            asking = true;
            try
            {
                for (int i = 0; i < givers.Count; i++)
                {
                    if (givers[i] is WorkGiver_DoBill g && g.ThingIsUsableBillGiver(bench) && !bench.IsForbidden(pawn)
                        && g.JobOnThing(pawn, bench) != null)
                    {
                        return true;
                    }
                }
            }
            finally
            {
                asking = false;
            }
            return false;
        }
    }
}
