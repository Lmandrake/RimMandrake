using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace SharedWorkSpots
{
    /// <summary>
    /// F7 (0.3.4), F8/F10 (0.3.5): the colonist working a bench that shares its spot with a nutrient paste dispenser
    /// makes room for an eater only when the eater is a few steps from the spot along their path (DispenserRule.EaterNear).
    /// The worker walks a couple of cells off the spot and stands there while any eater holds the dispenser; when the
    /// last of them has the meal in hand they take the same bill (or other work at the same building) back at once, and
    /// the work already done on a bill with no unfinished thing (a stone block) is kept. A forced job comes back forced.
    /// A worker just back from stepping aside (carrying the chunk off the bench first) who is caught by the next eater
    /// stands aside again after that haul instead of losing the bill.
    /// A worker away fetching ingredients (P3, 0.3.6) is stopped a few cells short of the spot while an eater holds the
    /// dispenser, and stands aside the same way.
    /// F12 (0.3.7): from the moment the dispenser is free until the worker's bill job has the bench again, the bench
    /// is kept for him (HeldForOther): nobody else starts unforced work there. And when the only things lying on the
    /// bench are the ingredients his bill would pick anyway, he takes the bill straight back instead of first
    /// carrying them off the bench (P1).
    /// Nothing of the mod is saved. The stand is a vanilla Wait tagged by its expiry (WaitTicks); after a load such a
    /// Wait ends as soon as no eater holds the dispenser next to it (P2, 0.3.6), and the worker looks for work as usual.
    /// N5 (0.3.9): the stand job itself carries, in plain vanilla job fields that a Wait does not use (targetC, bill,
    /// count), the bench he left, his bill and the work left on it, so a save made while he stands keeps them.
    /// </summary>
    public static class StepAside
    {
        /// <summary>Only a worker this close (squared cells) to the spot is asked to step off; one away fetching
        /// ingredients carries on.</summary>
        public const int WorkerNearSq = 9;
        /// <summary>Longest a worker stands aside if nobody tells them the meal is taken (a safety net; the stand
        /// normally ends when the last eater holding the dispenser has the meal).
        /// The odd number is the tag that tells our stand from other Waits (Patch_StandEndsWhenDispenserFree).</summary>
        public const int WaitTicks = 499;
        /// <summary>How often (ticks) a stand checks whether the dispenser beside it is still held.</summary>
        private const int StandCheckTicks = 30;
        /// <summary>How long after stepping aside a stand may still be stretched because an eater holds the dispenser.</summary>
        private const int StandMaxTicks = 1400;
        /// <summary>How long kept work waits for the worker's bill to start again.</summary>
        private const int KeepWorkTicks = 2500;

        private class Rec
        {
            public Pawn worker;
            public Building bench;
            public Building_NutrientPasteDispenser d;
            public Job go, wait;
            public Bill bill;
            public float workLeft = -1f;
            public bool forced;
            public WorkGiverDef giver;
            public int tick;
        }

        private class Kept
        {
            public Pawn worker;
            public Bill bill;
            public Thing bench;
            public float workLeft;
            public int tick;
            public WorkGiverDef giver;
            public bool forced;
        }

        /// <summary>F12: a bench kept for the worker who stepped aside, until his bill job reserves it again.</summary>
        private class Hold
        {
            public Pawn worker;
            public Building bench;
            public WorkGiverDef giver;
            public bool forced;
            public int until;
        }

        /// <summary>Longest a bench is kept for a worker on his way back (carrying stuff off it takes about 90 ticks).</summary>
        private const int HoldTicks = 600;
        /// <summary>The same after a load, when it is not known which bench he worked: shorter.</summary>
        private const int HoldTicksUnknown = 300;

        private static readonly List<Rec> recs = new List<Rec>();
        private static readonly List<Kept> kept = new List<Kept>();
        private static readonly List<Hold> holds = new List<Hold>();

        /// <summary>L9 (0.3.8): the lists are static and nothing is saved, so they are emptied when another game is loaded.</summary>
        private static Game listsOf;

        private static void Fresh()
        {
            Game g = Current.Game;
            if (listsOf == g) return;
            listsOf = g;
            recs.Clear();
            kept.Clear();
            holds.Clear();
        }

        /// <summary>N1 (0.3.8): may this worker still do this kind of work? The work type must not be disabled for
        /// him, and for work he chose himself it must still be switched on in the Work tab. A player's order stands
        /// whatever the Work tab says, as in vanilla.</summary>
        private static bool MayWork(Pawn w, WorkGiverDef giver, bool forced)
        {
            WorkTypeDef wt = giver?.workType;
            if (wt == null) return true;
            if (w.WorkTypeIsDisabled(wt)) return false;
            return forced || (w.workSettings != null && w.workSettings.WorkIsActive(wt));
        }

        private static void HoldBench(Pawn w, Building bench, WorkGiverDef giver, bool forced, int now, int ticks)
        {
            for (int i = holds.Count - 1; i >= 0; i--)
                if (holds[i].bench == bench) holds.RemoveAt(i);
            holds.Add(new Hold { worker = w, bench = bench, giver = giver, forced = forced, until = now + ticks });
        }

        private static void DropHold(Pawn w, Building bench)
        {
            for (int i = holds.Count - 1; i >= 0; i--)
                if (holds[i].bench == bench && holds[i].worker == w) holds.RemoveAt(i);
        }

        /// <summary>The hold stands while the worker is on his way back: carrying stuff off the bench (a job from the
        /// same work giver), or between two jobs. Any other job, or his bill job holding the bench, ends it.</summary>
        private static bool StillOnHisWayBack(Hold h, int now)
        {
            Pawn w = h.worker;
            if (now > h.until || now < h.until - HoldTicks || w.DestroyedOrNull() || !w.Spawned || w.Downed || w.Drafted) return false;
            if (!h.bench.Spawned || w.Map != h.bench.Map) return false;
            if (!MayWork(w, h.giver, h.forced)) return false;
            Job j = w.CurJob;
            // L4 (0.3.8): a "go here" order from the player is not his way back.
            if (j != null && j.def != JobDefOf.Wait_MaintainPosture && !(j.def == JobDefOf.Goto && !j.playerForced) && !IsStand(j))
            {
                bool hisWay = h.giver != null ? j.workGiverDef == h.giver : j.def == JobDefOf.HaulToCell;
                if (!hisWay) return false;
                // 0.3.9: a bill he started at another bench of the same kind is not his way back to this one.
                if (j.def == JobDefOf.DoBill && j.targetA.Thing != h.bench) return false;
            }
            return !h.bench.Map.reservationManager.ReservedBy(h.bench, w);
        }

        /// <summary>F12: true while this bench is kept for a worker (not asker) who stepped aside and is on his way back.
        /// N2 (0.3.8): the hold covers the whole stool, so it also counts when it is on one of the bench's partners.</summary>
        public static bool HeldForOther(Building b, List<Building> partners, Pawn asker)
        {
            if (holds.Count == 0) return false;
            Fresh();
            int now = Find.TickManager.TicksGame;
            bool held = false;
            for (int i = holds.Count - 1; i >= 0; i--)
            {
                Hold h = holds[i];
                if (!StillOnHisWayBack(h, now)) { holds.RemoveAt(i); continue; }
                if (h.worker != asker && (h.bench == b || (partners != null && partners.Contains(h.bench)))) held = true;
            }
            return held;
        }

        /// <summary>True while this bench is kept for this worker.</summary>
        public static bool HeldFor(Building b, Pawn w)
        {
            for (int i = holds.Count - 1; i >= 0; i--)
            {
                if (holds[i].bench != b || holds[i].worker != w) continue;
                if (StillOnHisWayBack(holds[i], Find.TickManager.TicksGame)) return true;
                holds.RemoveAt(i); // C2 (0.3.9): a hold that ended once does not come back
            }
            return false;
        }

        /// <summary>N2 (0.3.8): true while a bench he worked, on the same stool as b but not b, is kept for this worker:
        /// he finishes clearing that one and takes his own bill there before he starts on b.</summary>
        public static bool HoldsPartnerOf(Building b, List<Building> partners, Pawn w)
        {
            if (holds.Count == 0 || partners == null) return false;
            bool other = false;
            int now = Find.TickManager.TicksGame;
            bool own = false;
            for (int i = holds.Count - 1; i >= 0; i--)
            {
                Hold h = holds[i];
                if (h.worker != w) continue;
                if (!StillOnHisWayBack(h, now)) { holds.RemoveAt(i); continue; } // C2 (0.3.9)
                if (h.bench == b) own = true;
                else if (h.giver != null && partners.Contains(h.bench)) other = true;
            }
            return other && !own;
        }

        private static void Prune(int now)
        {
            for (int i = recs.Count - 1; i >= 0; i--)
            {
                Rec r = recs[i];
                if (r.worker.DestroyedOrNull()) { recs.RemoveAt(i); continue; }
                // C5 (0.3.9): the record of a worker who is still standing aside (or about to) is not dropped.
                if (now - r.tick > WaitTicks * 3 && !Active(r)) recs.RemoveAt(i);
            }
            for (int i = kept.Count - 1; i >= 0; i--)
                if (now - kept[i].tick > KeepWorkTicks || kept[i].worker.DestroyedOrNull()) kept.RemoveAt(i);
        }

        private static bool Active(Rec r)
        {
            Pawn w = r.worker;
            if (!w.Spawned || w.jobs == null) return false;
            return w.CurJob == r.wait || (r.go != null && w.CurJob == r.go) || w.jobs.jobQueue.Contains(r.wait);
        }

        /// <summary>The work giver of this colonist's that does bills at this bench, if that work is switched on for him.</summary>
        private static WorkGiverDef BillGiverFor(Pawn w, Building bench)
        {
            List<WorkGiver> givers = w.workSettings?.WorkGiversInOrderNormal;
            if (givers == null) return null;
            for (int i = 0; i < givers.Count; i++)
                if (givers[i] is WorkGiver_DoBill g && g.ThingIsUsableBillGiver(bench)) return g.def;
            return null;
        }

        /// <summary>True while this pawn is standing aside for an eater (so nothing else hands them work).</summary>
        public static bool IsWaiting(Pawn p)
        {
            for (int i = 0; i < recs.Count; i++)
            {
                Rec r = recs[i];
                if (r.worker == p && (p.CurJob == r.wait || p.CurJob == r.go)) return true;
            }
            return false;
        }

        /// <summary>The eater is close: whoever works a building on this dispenser's spot, and stands near it, steps off.</summary>
        public static void ClearFor(Building_NutrientPasteDispenser d, Pawn eater)
        {
            if (d == null || !d.Spawned) return;
            Fresh();
            int now = Find.TickManager.TicksGame;
            Prune(now);
            IntVec3 spot = d.InteractionCell;
            List<ReservationManager.Reservation> workers = DispenserRule.Workers(d, eater);
            for (int i = 0; i < workers.Count; i++)
            {
                Pawn w = workers[i].Claimant;
                if (HasRec(w, d)) continue;
                Job job = workers[i].Job;
                if (w.jobs == null || w.CurJob != job || !(workers[i].Target.Thing is Building bench)) continue;
                if (w.Position.DistanceToSquared(spot) > WorkerNearSq)
                {
                    WatchFarWorker(w, job, d, eater);
                    continue;
                }
                var rec = new Rec
                {
                    worker = w, bench = bench, d = d, bill = job.bill, forced = job.playerForced,
                    giver = job.workGiverDef, tick = now
                };
                if (w.jobs.curDriver is JobDriver_DoBill db && db.ticksSpentDoingRecipeWork > 0 && db.workLeft > 0f
                    && !(job.targetB.Thing is UnfinishedThing))
                {
                    rec.workLeft = db.workLeft;
                }
                rec.wait = MakeStand(bench, rec.bill, rec.workLeft);
                IntVec3 dest = CellOffSpot(w, spot, d.Map);
                if (dest.IsValid && dest != w.Position)
                {
                    rec.go = JobMaker.MakeJob(JobDefOf.Goto, dest);
                    rec.go.locomotionUrgency = LocomotionUrgency.Walk;
                    w.jobs.StartJob(rec.go, JobCondition.InterruptForced);
                    w.jobs.jobQueue.EnqueueFirst(rec.wait);
                }
                else if (dest.IsValid)
                {
                    w.jobs.StartJob(rec.wait, JobCondition.InterruptForced);
                }
                else
                {
                    // Nowhere to stand: the old way, the job ends and they look for other work.
                    w.jobs.EndCurrentJob(JobCondition.InterruptForced);
                    continue;
                }
                recs.Add(rec);
            }
            // A worker who stepped aside for an earlier eater and is on his way back (carrying leftovers off the bench,
            // vanilla's first job back, or between two jobs) would find the bench held and go off to other work: he
            // stands aside again after that haul instead. N3 (0.3.9): any worker the bench is kept for, whatever his
            // bill (a half-made jacket too), not only one with work kept on a stone block.
            List<Building> partners = SpotRegistry.For(d.Map).PartnersOf(d);
            for (int i = 0; i < holds.Count; i++)
            {
                Hold h = holds[i];
                Pawn w = h.worker;
                if (w == eater || h.giver == null || partners == null || !partners.Contains(h.bench)) continue;
                if (!StillOnHisWayBack(h, now) || w.jobs == null || HasRec(w, d)) continue;
                Job cj = w.CurJob;
                bool between = cj == null || cj.def == JobDefOf.Wait_MaintainPosture;
                if (!between && (cj.workGiverDef != h.giver || cj.def == JobDefOf.DoBill)) continue;
                if (w.Position.DistanceToSquared(spot) > 64) continue;
                Kept k = null;
                for (int j = 0; j < kept.Count; j++)
                    if (kept[j].worker == w && kept[j].bench == h.bench) { k = kept[j]; break; }
                var rec = new Rec { worker = w, bench = h.bench, d = d, bill = k?.bill, giver = h.giver, forced = h.forced, tick = now, workLeft = -1f };
                rec.wait = MakeStand(h.bench, k?.bill, k != null ? k.workLeft : -1f);
                w.jobs.jobQueue.EnqueueFirst(rec.wait);
                recs.Add(rec);
            }
        }

        /// <summary>P3: the worker holds the bench but is away (fetching the ingredient). If they come within reach of
        /// the spot while an eater still holds the dispenser, their job ends a few cells short and they stand aside
        /// (the carried ingredient is dropped there and picked up again when the bill restarts).</summary>
        private static void WatchFarWorker(Pawn w, Job job, Building_NutrientPasteDispenser d, Pawn eater)
        {
            JobDriver drv = w.jobs.curDriver;
            if (drv == null || drv.job != job || w.Map != d.Map) return;
            IntVec3 spot = d.InteractionCell;
            bool done = false;
            drv.AddEndCondition(() =>
            {
                if (done || !SharedWorkSpotsMod.Enabled || !d.Spawned || !w.Spawned) return JobCondition.Ongoing;
                if (w.Position.DistanceToSquared(spot) > WorkerNearSq) return JobCondition.Ongoing;
                done = true;
                if (!DispenserRule.HeldByOther(d, w) || HasRec(w, d) || !(job.targetA.Thing is Building bench)) return JobCondition.Ongoing;
                Fresh();
                int now = Find.TickManager.TicksGame;
                Prune(now);
                var rec = new Rec
                {
                    worker = w, bench = bench, d = d, bill = job.bill, forced = job.playerForced,
                    giver = job.workGiverDef, tick = now
                };
                rec.wait = MakeStand(bench, null, -1f);
                IntVec3 dest = CellOffSpot(w, spot, d.Map);
                if (!dest.IsValid) return JobCondition.Ongoing; // nowhere to stand: as before, the arrival fallback
                if (dest != w.Position)
                {
                    rec.go = JobMaker.MakeJob(JobDefOf.Goto, dest);
                    rec.go.locomotionUrgency = LocomotionUrgency.Walk;
                    w.jobs.jobQueue.EnqueueFirst(rec.wait);
                    w.jobs.jobQueue.EnqueueFirst(rec.go);
                }
                else w.jobs.jobQueue.EnqueueFirst(rec.wait);
                recs.Add(rec);
                return JobCondition.InterruptForced; // the queue starts the walk aside next
            });
        }

        /// <summary>N5 (0.3.9): the stand carries the bench (targetC), the bill and the work left on it (count) in
        /// fields a Wait does not use and the game saves anyway, so they survive a save made while he stands.</summary>
        private static Job MakeStand(Building bench, Bill bill, float workLeft)
        {
            Job wait = JobMaker.MakeJob(JobDefOf.Wait);
            wait.expiryInterval = WaitTicks;
            wait.checkOverrideOnExpire = false;
            if (bench != null) wait.targetC = bench;
            if (bill != null && !bill.deleted && workLeft > 0f)
            {
                wait.bill = bill;
                wait.count = (int)System.Math.Ceiling(workLeft);
            }
            return wait;
        }

        /// <summary>A Wait this mod started to stand aside (tagged by its expiry).</summary>
        public static bool IsStand(Job job) => job != null && job.def == JobDefOf.Wait && job.expiryInterval == WaitTicks && !job.checkOverrideOnExpire;

        /// <summary>P2: a stand ends when no eater holds a shared dispenser whose spot is within reach. Only decides
        /// when such a dispenser is found (any other Wait that happens to carry the tag is left alone).</summary>
        public static JobCondition StandCheck(Pawn w)
        {
            if (!SharedWorkSpotsMod.Enabled || !w.Spawned || !w.IsHashIntervalTick(StandCheckTicks)) return JobCondition.Ongoing;
            Fresh();
            // Nothing stale goes into a save: a removed bill or a bench that is gone is dropped from the stand.
            Job st = w.CurJob;
            if (st != null && IsStand(st))
            {
                if (st.bill != null && st.bill.deleted) { st.bill = null; st.count = -1; }
                if (st.targetC.HasThing && !st.targetC.Thing.Spawned) st.targetC = LocalTargetInfo.Invalid;
            }
            Rec mine = null;
            for (int i = 0; i < recs.Count; i++)
                if (recs[i].worker == w && w.CurJob == recs[i].wait) { mine = recs[i]; break; }
            // N1 (0.3.8): his work was switched off while he stood aside: the stand ends and he does something else.
            if (mine != null && !MayWork(w, mine.giver, mine.forced))
            {
                recs.Remove(mine);
                return JobCondition.Succeeded;
            }
            tmpFree.Clear();
            foreach (Thing t in GenRadial.RadialDistinctThingsAround(w.Position, w.Map, 5f, true))
            {
                if (!(t is Building_NutrientPasteDispenser d) || !DispenserRule.IsSharedDispenser(d, out _)) continue;
                if (w.Position.DistanceToSquared(d.InteractionCell) > WorkerNearSq) continue;
                if (DispenserRule.HeldByOther(d, w))
                {
                    tmpFree.Clear();
                    // L5 (0.3.8): eaters one after another can take longer than one stand; while one of them holds the
                    // dispenser the stand does not run out (up to StandMaxTicks since he stepped aside).
                    int now = Find.TickManager.TicksGame;
                    if (mine != null && now - mine.tick < StandMaxTicks) w.CurJob.startTick = now;
                    return JobCondition.Ongoing;
                }
                tmpFree.Add(d);
            }
            if (tmpFree.Count == 0) return JobCondition.Ongoing;
            StandEnded(w, tmpFree);
            tmpFree.Clear();
            return JobCondition.Succeeded;
        }

        private static readonly List<Building_NutrientPasteDispenser> tmpFree = new List<Building_NutrientPasteDispenser>();

        /// <summary>The stand ended by its own check (after a load, or the eater vanished): the worker looks for work
        /// as usual. Keep his bench for him meanwhile (F12), and the work done on his bill if it is still known.</summary>
        private static void StandEnded(Pawn w, List<Building_NutrientPasteDispenser> free)
        {
            int now = Find.TickManager.TicksGame;
            bool known = false;
            for (int i = recs.Count - 1; i >= 0; i--)
            {
                Rec r = recs[i];
                if (r.worker != w || w.CurJob != r.wait) continue;
                recs.RemoveAt(i);
                if (!r.bench.Spawned) continue;
                float older = KeptWork(w, r.bill); // always taken out, so no stale entry is left for a later block
                    float left = r.workLeft > 0f ? r.workLeft : older;
                if (left > 0f && r.bill != null)
                    kept.Add(new Kept { worker = w, bill = r.bill, bench = r.bench, workLeft = left, tick = now, giver = r.giver, forced = r.forced });
                HoldBench(w, r.bench, r.giver, r.forced, now, HoldTicks);
                known = true;
            }
            if (known) return;
            // After a load the record is gone. N5 (0.3.9): the stand itself says which bench he left, and for which
            // bill how much work was left.
            Job st = w.CurJob;
            Building leftBench = st != null && IsStand(st) ? st.targetC.Thing as Building : null;
            for (int i = 0; i < free.Count; i++)
            {
                List<Building> partners = SpotRegistry.For(w.Map).PartnersOf(free[i]);
                if (partners == null) continue;
                if (leftBench != null && leftBench.Spawned && partners.Contains(leftBench))
                {
                    WorkGiverDef g = BillGiverFor(w, leftBench);
                    if (g == null) return; // that work is switched off for him now
                    if (st.bill != null && !st.bill.deleted && st.count > 0)
                    {
                        KeptWork(w, st.bill);
                        kept.Add(new Kept { worker = w, bill = st.bill, bench = leftBench, workLeft = st.count, tick = now, giver = g, forced = false });
                    }
                    HoldBench(w, leftBench, g, false, now, HoldTicks);
                    return;
                }
            }
            // A stand from an older build (no bench on it). C6 (0.3.9): only benches whose bills he can do are kept.
            for (int i = 0; i < free.Count; i++)
            {
                List<Building> partners = SpotRegistry.For(w.Map).PartnersOf(free[i]);
                if (partners == null) continue;
                for (int k = 0; k < partners.Count; k++)
                {
                    if (!(partners[k] is IBillGiver) || HeldForOther(partners[k], null, w)) continue;
                    WorkGiverDef g = BillGiverFor(w, partners[k]);
                    if (g != null) HoldBench(w, partners[k], g, false, now, HoldTicksUnknown);
                }
            }
        }

        private static bool HasRec(Pawn w, Building_NutrientPasteDispenser d)
        {
            for (int i = 0; i < recs.Count; i++)
                if (recs[i].worker == w && recs[i].d == d && (w.CurJob == recs[i].wait || w.CurJob == recs[i].go
                    || w.jobs.jobQueue.Contains(recs[i].wait))) return true;
            return false;
        }

        /// <summary>A standable, reachable cell within 3 of the spot that is nobody's spot and has nobody on it.</summary>
        private static IntVec3 CellOffSpot(Pawn w, IntVec3 spot, Map map)
        {
            if (w.Position != spot && w.Position.DistanceToSquared(spot) >= 2 && !IsSomeSpot(w.Position, map)) return w.Position;
            int n = GenRadial.NumCellsInRadius(3f);
            for (int i = 1; i < n; i++)
            {
                IntVec3 c = spot + GenRadial.RadialPattern[i];
                if (!c.InBounds(map) || c.DistanceToSquared(spot) < 2 || !c.Standable(map) || c.GetFirstPawn(map) != null) continue;
                if (IsSomeSpot(c, map) || !map.pawnDestinationReservationManager.CanReserve(c, w)) continue;
                if (!w.CanReach(c, PathEndMode.OnCell, Danger.Some)) continue;
                return c;
            }
            return IntVec3.Invalid;
        }

        private static bool IsSomeSpot(IntVec3 c, Map map)
        {
            foreach (Thing t in GenRadial.RadialDistinctThingsAround(c, map, 3f, true))
            {
                if (t is Building b && b.def.hasInteractionCell && b.InteractionCell == c) return true;
            }
            return false;
        }

        /// <summary>The dispenser is free again (meal in hand, or the eater gave up): workers who stepped aside go back.</summary>
        public static void Resume(Building_NutrientPasteDispenser d, Pawn eater)
        {
            if (recs.Count == 0 || d == null) return;
            Fresh();
            if (DispenserRule.HeldByOther(d, eater)) return; // another eater is on the way; wait for them too
            int now = Find.TickManager.TicksGame;
            for (int i = recs.Count - 1; i >= 0; i--)
            {
                Rec r = recs[i];
                if (r.d != d) continue;
                recs.RemoveAt(i);
                Pawn w = r.worker;
                if (w.DestroyedOrNull() || !w.Spawned || w.Downed || w.Drafted || w.jobs == null) continue;
                if (w.CurJob == r.go) w.jobs.jobQueue.Extract(r.wait);
                else if (w.CurJob != r.wait)
                {
                    // Still on the haul before the stand: drop the stand; the bench is kept for him till the haul ends.
                    if (w.jobs.jobQueue.Contains(r.wait))
                    {
                        w.jobs.jobQueue.Extract(r.wait);
                        if (r.bench.Spawned && MayWork(w, r.giver, r.forced)) HoldBench(w, r.bench, r.giver, r.forced, now, HoldTicks);
                    }
                    continue;
                }
                Job back = null;
                // N1 (0.3.8): JobOnThing does not look at the Work tab (the work search does), so ask here.
                if (r.bench.Spawned && r.giver?.Worker is WorkGiver_Scanner sc && !r.bench.IsForbidden(w) && MayWork(w, r.giver, r.forced))
                {
                    // F12: the bench is his from now until his bill job reserves it (the first job back may be a haul).
                    HoldBench(w, r.bench, r.giver, r.forced, now, HoldTicks);
                    Patch_TakeTurns.resuming = true;
                    try { back = sc.JobOnThing(w, r.bench, r.forced); }
                    finally { Patch_TakeTurns.resuming = false; }
                }
                // The first job back may be vanilla's "haul stuff off the bench" (the dropped ingredient); the bill
                // follows it, so keep the work for the bill either way. 0.3.9: also when he cannot go straight back
                // (someone repairs the dispenser): it is there if he starts that bill again within KeepWorkTicks.
                float older = KeptWork(w, r.bill); // always taken out, so no stale entry is left for a later block
                float left = r.workLeft > 0f ? r.workLeft : older;
                if (left > 0f && r.bill != null && r.bench.Spawned)
                    kept.Add(new Kept { worker = w, bill = r.bill, bench = r.bench, workLeft = left, tick = now, giver = r.giver, forced = r.forced });
                if (back != null && w.CanReserve(r.bench, 1, -1, null, r.forced))
                {
                    back.workGiverDef = r.giver;
                    back.playerForced = r.forced;
                    w.jobs.StartJob(back, JobCondition.InterruptForced);
                }
                else
                {
                    DropHold(w, r.bench);
                    w.jobs.EndCurrentJob(JobCondition.InterruptForced);
                }
            }
        }

        /// <summary>P1: true when everything lying on the bench's ingredient cells is an ingredient the new bill job
        /// has chosen anyway, so there is no need to carry it off the bench first.</summary>
        public static bool OnlyChosenIngredientsOnBench(Pawn w, IBillGiver giver, List<ThingCount> chosen)
        {
            if (chosen == null || w?.Map == null) return false;
            bool any = false;
            foreach (IntVec3 c in giver.IngredientStackCells)
            {
                Thing t = w.Map.thingGrid.ThingAt(c, ThingCategory.Item);
                if (t == null) continue;
                bool isChosen = false;
                for (int i = 0; i < chosen.Count; i++)
                    if (chosen[i].Thing == t && chosen[i].Count >= t.stackCount) { isChosen = true; break; } // L7: the whole stack
                if (!isChosen) return false;
                any = true;
            }
            return any;
        }

        /// <summary>Work kept for this worker and bill from an earlier stand (they were caught again before the bill
        /// restarted); taken out of the kept list.</summary>
        private static float KeptWork(Pawn w, Bill bill)
        {
            for (int i = kept.Count - 1; i >= 0; i--)
            {
                if (kept[i].worker == w && kept[i].bill == bill)
                {
                    float f = kept[i].workLeft;
                    kept.RemoveAt(i);
                    return f;
                }
            }
            return -1f;
        }

        /// <summary>DoRecipeWork is starting: if this worker stepped aside in the middle of this bill, keep the work done.</summary>
        public static void RestoreWork(Pawn actor)
        {
            if (kept.Count == 0 || actor == null) return;
            Fresh();
            Job job = actor.CurJob;
            if (job == null) return;
            int now = Find.TickManager.TicksGame;
            for (int i = kept.Count - 1; i >= 0; i--)
            {
                Kept k = kept[i];
                // N6 (0.3.9): kept work is good for KeepWorkTicks, also when no eater came by meanwhile to prune it.
                if (now - k.tick > KeepWorkTicks || k.worker.DestroyedOrNull()) { kept.RemoveAt(i); continue; }
                // L3 (0.3.8): work kept for another bill (the player reordered the bills during the meal) stays kept
                // until he starts that bill again, or it ages out.
                if (k.worker != actor || job.bill != k.bill || job.targetA.Thing != k.bench) continue;
                kept.RemoveAt(i);
                if (job.targetB.Thing is UnfinishedThing) return;
                if (actor.jobs.curDriver is JobDriver_DoBill db && k.workLeft < db.workLeft) db.workLeft = k.workLeft;
                return;
            }
        }
    }

    /// <summary>P2 (0.3.6): our stand ends once the dispenser beside it is free, also after a load (when the record that
    /// would have ended it is gone). SetupToils runs when a job starts and again when a save is loaded.</summary>
    [HarmonyPatch(typeof(JobDriver), "SetupToils")]
    public static class Patch_StandEndsWhenDispenserFree
    {
        public static void Postfix(JobDriver __instance)
        {
            if (!(__instance is JobDriver_Wait) || !StepAside.IsStand(__instance.job)) return;
            Pawn w = __instance.pawn;
            if (w == null || !w.RaceProps.Humanlike) return;
            __instance.AddEndCondition(() => StepAside.StandCheck(w));
        }
    }

    /// <summary>Keeps the work done on a stone block (or any bill without an unfinished thing) when the worker stepped aside.</summary>
    [HarmonyPatch(typeof(Toils_Recipe), nameof(Toils_Recipe.DoRecipeWork))]
    public static class Patch_KeepWorkAfterSteppingAside
    {
        public static void Postfix(Toil __result)
        {
            if (__result == null) return;
            Toil toil = __result;
            System.Action orig = toil.initAction;
            toil.initAction = () =>
            {
                orig?.Invoke();
                if (SharedWorkSpotsMod.Enabled) StepAside.RestoreWork(toil.actor);
            };
        }
    }

    /// <summary>P1 (0.3.7): a worker taking his bill back after stepping aside does not first carry his own ingredient
    /// (the stone chunk) off the bench and fetch it again; the bill job picks it up where it lies.</summary>
    [HarmonyPatch(typeof(WorkGiver_DoBill), nameof(WorkGiver_DoBill.TryStartNewDoBillJob))]
    public static class Patch_NoHaulOffForReturningWorker
    {
        public static void Prefix(Pawn pawn, IBillGiver giver, List<ThingCount> chosenIngThings, ref bool dontCreateJobIfHaulOffRequired)
        {
            if (!dontCreateJobIfHaulOffRequired || !SharedWorkSpotsMod.Enabled || pawn == null) return;
            if (!(giver is Building b) || !StepAside.HeldFor(b, pawn)) return;
            if (StepAside.OnlyChosenIngredientsOnBench(pawn, giver, chosenIngThings)) dontCreateJobIfHaulOffRequired = false;
        }
    }
}
