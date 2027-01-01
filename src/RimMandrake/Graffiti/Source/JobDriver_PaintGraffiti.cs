using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.Graffiti
{
    // GRAFFITI_FRAMEWORK_BUILD_1's absorbed spree mechanic. Owner ruling,
    // 2026-08-31: "SUPERSEDE NOW... we absorb the vandal-spree mechanic
    // into our own framework C#". Vanilla models: JobDriver_RelaxAlone (joy
    // gain over a stay) and JobDriver_Floordrawing (filth made while ticking,
    // never on interruption).
    //
    // A job is a sitting at a wall. The painter walks onto the floor cell, faces
    // the wall and works on ONE chosen mark for as long as its form takes (a scrawl
    // is seconds, a piece is an afternoon); interrupted, nothing is left. Then a
    // spree or a joy sitting moves down the wall to the next bare stretch. The first
    // version stood on one cell for 8000 ticks and repainted it every 250, each new
    // mark erasing the last, so a whole spree left 3 to 6 marks and a colony could
    // never look written on.
    public class JobDriver_PaintGraffiti : JobDriver
    {
        private const TargetIndex MarkCellInd = TargetIndex.A;
        private const int ProgressPuffInterval = 45;

        private ThingDef markDef;
        private int paintTotal;
        private int paintLeft;
        private int marksThisSitting;
        private Pawn subject;
        private Faction targetFaction;
        private float markFit = 1f;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Defs.Look(ref markDef, "rmMarkDef");
            Scribe_Values.Look(ref paintTotal, "rmPaintTotal");
            Scribe_Values.Look(ref paintLeft, "rmPaintLeft");
            Scribe_Values.Look(ref marksThisSitting, "rmMarksThisSitting");
            Scribe_References.Look(ref subject, "rmPaintSubject", saveDestroyedThings: true);     // fix pass A-F13: a memorial's subject is dead
            Scribe_References.Look(ref targetFaction, "rmPaintTargetFaction");
            Scribe_Values.Look(ref markFit, "rmPaintFit", 1f);
        }

        public override bool TryMakePreToilReservations(bool errorOnFailed)
        {
            if (!pawn.Reserve(job.GetTarget(MarkCellInd), job, errorOnFailed: errorOnFailed)) return false;
            Thing pigment = Pigment;
            return pigment == null || pawn.Reserve(pigment, job, 10, RM_GraffitiKernel.LuminousPigmentPerMark, null, errorOnFailed);
        }

        /// <summary>Run 2, a luminous order: the pigment the painter fetches before walking to the wall (target B; a pawn there is a reply's).</summary>
        private Thing Pigment
        {
            get
            {
                Thing t = job.GetTarget(TargetIndex.B).Thing;
                return t != null && !(t is Pawn) && Luminous.IsPigment(t) ? t : null;
            }
        }

        /// <summary>Someone this job answers, painting back at them (JobGiver_AnswerMark): a single mark, not a sitting.</summary>
        private Pawn ReplyTo => job.GetTarget(TargetIndex.B).Thing as Pawn;

        /// <summary>Someone the painter came here to say something about (JoyGiver_PaintGraffiti found this wall wide enough for it): the
        /// sitting's first mark, then cleared.</summary>
        private Pawn Meant => job.GetTarget(TargetIndex.C).Thing as Pawn;

        public override string GetReport()
        {
            if (subject != null && markDef != null)
            {
                RM_Meaning meaning = markDef.GetModExtension<ModExtension_Graffiti>()?.meaning ?? RM_Meaning.None;
                if (meaning == RM_Meaning.Mockery) return "painting a mockery of " + subject.LabelShort + ".";
                if (meaning == RM_Meaning.Tribute) return "painting a tribute to " + subject.LabelShort + ".";
                if (meaning == RM_Meaning.Memorial) return "painting a memorial to " + subject.LabelShort + ".";
            }
            return base.GetReport();
        }

        private bool Designated(IntVec3 cell) => Map.designationManager.DesignationAt(cell, RMGraffitiDefOf.RM_PaintGraffitiHere) != null;

        private void FaceWall(IntVec3 cell)
        {
            int side = Filth_Mark.ReadWallSide(cell, Map);
            pawn.rotationTracker.FaceCell(side == RM_GraffitiKernel.NoWall ? cell : cell + new Rot4(side).FacingCell);
        }

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOnDespawnedOrNull(MarkCellInd);
            // 0.2.4 (live A-F20b): painting switched off ends the job in every toil, the walk and the pigment fetch too, not only at the brush.
#if !GRAFFITI_RED_023
            this.FailOn(() => !RM_GraffitiSettings.paintingEnabled);
#endif

            if (Pigment != null)
            {
                yield return Toils_Goto.GotoThing(TargetIndex.B, PathEndMode.ClosestTouch).FailOnDespawnedNullOrForbidden(TargetIndex.B);
                yield return Toils_Haul.StartCarryThing(TargetIndex.B);
            }

            Toil walk = Toils_Goto.GotoCell(MarkCellInd, PathEndMode.OnCell);
            yield return walk;

            Toil paint = ToilMaker.MakeToil("MakeNewToils");
            paint.defaultCompleteMode = ToilCompleteMode.Never;
            paint.handlingFacing = true;
            paint.initAction = delegate
            {
                IntVec3 cell = job.GetTarget(MarkCellInd).Cell;
                FaceWall(cell);
                if (paintLeft > 0 && markDef != null)
                {
                    return;     // resumed from a save
                }
                markDef = ChooseMark(cell);
                if (markDef == null)
                {
                    EndJobWith(JobCondition.Incompletable);
                    return;
                }
                paintTotal = paintLeft = RM_GraffitiKernel.PaintTicks(
                    markDef.GetModExtension<ModExtension_Graffiti>()?.form ?? GraffitiForm.Scrawl,
                    RM_GraffitiSettings.paintIntervalTicks);
            };
            paint.AddPreTickIntervalAction(delegate(int delta)
            {
                IntVec3 cell = job.GetTarget(MarkCellInd).Cell;
                FaceWall(cell);
                // Fix pass A-F15: only a pawn with a recreation need paints for joy; the game ends the job at once for one without (a slave,
                // a child), which made every spree job of theirs end at its first paint tick.
                if (pawn.needs?.joy != null) JoyUtility.JoyTickCheckEnd(pawn, delta, JoyTickFullJoyAction.None);
                // Fix pass A-F20: switching painting off stops the brush in hand too.
                if (!RM_GraffitiSettings.paintingEnabled && pawn.CurJob == job) { EndJobWith(JobCondition.InterruptForced); return; }
                if (pawn.CurJob != job)
                {
                    return;
                }
                if (pawn.IsHashIntervalTick(ProgressPuffInterval, delta))
                {
                    SprayPuff(cell);
                }
                paintLeft -= delta;
                if (paintLeft <= 0)
                {
                    FinishMark(cell, walk);
                }
            });
            paint.WithProgressBar(MarkCellInd, () => paintTotal <= 0 ? 0f : 1f - (float)paintLeft / paintTotal);
            yield return paint;
        }

        /// <summary>The mark for this stretch of wall: the player's order if this hand may paint it, else the pool's pick, never
        /// wider than the wall has room for. A job from the work giver whose order was cancelled paints nothing (GPT deep
        /// review 2026-10-22 #8).</summary>
        private ThingDef ChooseMark(IntVec3 cell)
        {
            // Live pass 18: an order on a doorway cell was painted as floor filth. No wall, no mark; an order there is spent.
            // An order outlives the wall it was placed against: its north wall taken down while one stands south, the cell now faces the
            // wall's hidden far side, which nobody on this side can see. The brush asks again what the designator asked (a front face in
            // view), and that order is spent too (RIMMANDRAKE_REFUSE_HIDDEN_FACE_PAINT_ORDER_OUTLIVED_ITS_WALL).
            if (!GraffitiJobUtility.OnFace(cell, Map))
            {
                int side = Filth_Mark.ReadWallSide(cell, Map);
                GraffitiSocial.Trace(pawn.LabelShort + " found no wall to paint at " + cell + (side == RM_GraffitiKernel.NoWall ? "" : " (side " + side + ", no face in view)"));
                if (Designated(cell)) MapComponent_GraffitiOrders.For(Map)?.WithdrawIfFaceless(cell);     // 0.3.6: with a message
                return null;
            }
            float room = GraffitiJobUtility.WallRoom(cell, Map);
            subject = null;
            markFit = 1f;
            targetFaction = null;
            if (!Designated(cell))
            {
                if (job.workGiverDef != null)
                {
                    return null;
                }
                if (ReplyTo != null)
                {
                    // An answer in paint may go over what it answers, that's the point of it, but nobody else's work.
                    subject = ReplyTo;
                    room = System.Math.Min(room, GraffitiJobUtility.BareRoom(cell, Map, ReplyTo));
                    return GraffitiPool.WidthOf(RMGraffitiDefOf.RM_Graffiti_Mockery) <= room ? RMGraffitiDefOf.RM_Graffiti_Mockery : null;
                }
                if (Meant != null)
                {
                    // Over nobody's work but the painter's own. If the gap has closed or the feeling has changed since, a plain mark instead.
                    ThingDef meant = GraffitiSocial.MeaningFor(pawn, Meant);
                    float mine = System.Math.Min(room, GraffitiJobUtility.BareRoom(cell, Map, pawn, meant == RMGraffitiDefOf.RM_Graffiti_Mockery ? Meant : null));
                    if (meant != null && GraffitiPool.WidthOf(meant) <= mine && GraffitiPool.PainterMayPaint(meant, pawn))
                    {
                        subject = Meant;
                        return meant;
                    }
                    job.SetTarget(TargetIndex.C, LocalTargetInfo.Invalid);
                }
                // Owner's pick, 2026-11-07: measure a mark's real width before painting, so nobody erases a neighbour by accident. A spree
                // has no such manners: going over is what it's for.
                // 0.2.2 (review C-F1): nor over the room a paint order still waiting beside it will need.
                if (!pawn.InMentalState) room = GraffitiJobUtility.CalmRoom(cell, Map, room);
                // Something said about someone goes where it can be read: never turned along an edge-on wall's top, where a head is a blot.
                ThingDef said = GraffitiJobUtility.OnFace(cell, Map) ? GraffitiSocial.SocialMark(pawn, pawn.InMentalState, room, out subject) : null;
                if (said != null) return said;
                ThingDef pick = pawn.InMentalState ? GraffitiPool.PickForSpree(pawn, room, cell) : GraffitiPool.PickForJoy(pawn, room, cell);
                markFit = pick != null ? GraffitiPool.FitFor(pick, room) : 1f;
                return pick;
            }
            MapComponent_GraffitiOrders orders = MapComponent_GraffitiOrders.For(Map);
            ThingDef ordered = orders?.OrderAt(cell);
            if (ordered != null)
            {
                // The ordered mark or nothing (live pass 18: a hand that couldn't paint the ordered throw-up painted a sigil in its place). Short of
                // room it's squeezed as any mark is; an order goes over what's there on purpose. Refused, the order stays for a hand that may.
                if (!GraffitiPool.PainterMayPaint(ordered, pawn))
                {
                    GraffitiSocial.Trace(pawn.LabelShort + " won't paint the ordered " + ordered.defName.Replace("RM_Graffiti_", "") + "@" + cell + ": " + GraffitiPool.WhyNot(ordered, pawn));
                    return null;
                }
                subject = orders.SubjectAt(cell);
                if (!RM_GraffitiKernel.GiverOffersAbout(subject == pawn))     // 0.2.4 (F5), as the work giver
                {
                    subject = null;
                    return null;
                }
                targetFaction = orders.FactionAt(cell);
                markFit = GraffitiPool.FitFor(ordered, room + 0.3f);
                return ordered;
            }
            // 0.2.0, "Any mark": the painter's pick is measured against what stands beside it and against the orders still waiting beside
            // it, so two "Any mark" orders side by side give two marks (before, a two- or three-cell pick went over its neighbour's
            // order, and that neighbour then went over it). On the very cell of an old mark the order still goes over that one mark.
            // 0.2.3 (F1): over the old mark on its own cell, never wider than the room beside it; with a wide neighbour over its cell, no room
            float bare = RM_GraffitiKernel.AnyOrderRoom(GraffitiJobUtility.BareRoom(cell, Map), GraffitiJobUtility.BareRoom(cell, Map, skipOwn: true),
                GraffitiJobUtility.WidthOfOwnMark(cell, Map));
            room = System.Math.Min(room, System.Math.Min(bare, GraffitiJobUtility.OrderRoom(cell, Map)));
            ThingDef chosen = GraffitiPool.PickForDesignator(pawn, room, cell);
            markFit = chosen != null ? GraffitiPool.FitFor(chosen, room) : 1f;
            if (chosen == null && RM_GraffitiKernel.SpendOrderWithoutMark(namedOrder: false))
            {
                // Review C-F1 (0.2.2): a mark painted since beside this order (an idle tag, a neighbour's order) has left it no room. Kept, the
                // work giver offered it again at once and this job ended at once, ten jobs a tick and a flooded log; the order is spent and the
                // player told, who can scrub the neighbour and order again.
                GraffitiSocial.Trace(pawn.LabelShort + " found no room for any mark at the order @" + cell + " (room " + room.ToString("0.0") + "): order withdrawn");
                Map.designationManager.TryRemoveDesignation(cell, RMGraffitiDefOf.RM_PaintGraffitiHere);
                orders?.Clear(cell);
                GraffitiSocial.Tell("No room left for a mark at a paint order: the marks beside it fill the wall there. The order was withdrawn.",
                    new LookTargets(cell, Map), MessageTypeDefOf.NeutralEvent, historical: false);
            }
            return chosen;
        }

        /// <summary>The mark a cross-out order on this floor cell strikes, or null: the widest painted from this cell onto its wall; else
        /// (0.3.5, review 034 F1) the nearest whose drawing the cross-out would lie on (a lure is drawn three cells wide, and an order beside
        /// its centre painted over it and ended the claim). A cross-out order never goes over a mark: it strikes it.</summary>
        private Filth_Mark MarkOnOwnFace(IntVec3 cell) { return MarkStruckFrom(cell, Map); }

        /// <summary>0.3.8 (N3): the same answer for the designator, before any job: the mark a cross-out order on this cell would strike.</summary>
        internal static Filth_Mark MarkStruckFrom(IntVec3 cell, Map Map)
        {
            int side = Filth_Mark.ReadWallSide(cell, Map);
            if (side == RM_GraffitiKernel.NoWall) return null;
            Filth_Mark best = null;
            foreach (Thing t in cell.GetThingList(Map))
            {
                if (t is Filth_Mark m && m.Spawned && m.wallSide == side && (best == null || m.Width > best.Width)) best = m;
            }
            // 0.3.7 (code lead 3): the mark on the order's own cell is one candidate among those the cross-out lies on, so a lure whose
            // drawing covers this cell is struck before a small tag that happens to sit on it (lure, then nearest, then widest)
            var under = Filth_Mark.MarksOverlapping(cell + new Rot4(side).FacingCell, side, GraffitiPool.WidthOf(RMGraffitiDefOf.RM_Graffiti_CrossOut) / 2f, Map, null);
            under.RemoveAll(m => !m.Spawned);
            if (best != null && !under.Contains(best)) under.Add(best);
            var offsets = new List<int>(under.Count);
            var widths = new List<float>(under.Count);
            var lures = new List<bool>(under.Count);
            var crossed = new List<bool>(under.Count);     // 0.3.9 (lead 3): an uncrossed mark under the order is struck before a crossed one
            foreach (Filth_Mark m in under)
            {
                offsets.Add(System.Math.Abs(m.Position.x - cell.x) + System.Math.Abs(m.Position.z - cell.z));
                widths.Add(m.Width);
                lures.Add(RaiderLure.IsLure(m));
                crossed.Add(m.defaced);
            }
            int k = RM_GraffitiKernel.CrossOutStrikes(offsets, widths, lures, crossed);
            return k >= 0 && under[k].Spawned ? under[k] : null;
        }

        private void FinishMark(IntVec3 cell, Toil walk)
        {
            bool designated = Designated(cell);
            if (!designated && job.workGiverDef != null)
            {
                EndJobWith(JobCondition.Incompletable);
                return;
            }
            // The gap was measured when the brush went up. A mark painted beside it since (two hands on one wall) may have narrowed it, and
            // finishing now would erase the neighbour by accident: live 2026-11-07, three "painted over my work" grudges in half a day, one
            // of them ending in a mockery. Whoever sees fresh paint there leaves it be. A spree and an order go over on purpose; a reply only over the work it answers.
            Pawn spare = ReplyTo ?? (Meant != null ? pawn : null);
            Pawn spare2 = Meant != null && markDef == RMGraffitiDefOf.RM_Graffiti_Mockery ? Meant : null;
            bool crowded = !designated && !pawn.InMentalState
                && GraffitiPool.WidthOf(markDef) * markFit > GraffitiJobUtility.BareRoom(cell, Map, spare, spare2) + 0.01f;
            job.SetTarget(TargetIndex.C, LocalTargetInfo.Invalid);
            if (crowded) GraffitiSocial.Trace(pawn.LabelShort + " left " + markDef.defName + "@" + cell + " unfinished: fresh paint beside it");
            // Run 2: a luminous order is painted luminous or not at all (the order waits for pigment and a trained hand).
            bool luminousOrder = designated && WorkGiver_PaintGraffitiDesignated.LuminousOrder(pawn, cell);
            if (designated && !RM_GraffitiKernel.LuminousOrderWorked(RM_GraffitiSettings.luminousEnabled, MapComponent_GraffitiOrders.For(Map)?.LuminousAt(cell) == true))
            {
                EndJobWith(JobCondition.Incompletable);     // 0.2.4 (F4): switched off while the brush was up; the order waits
                return;
            }
            if (luminousOrder && !RM_GraffitiKernel.LuminousAllowed(RM_GraffitiSettings.luminousEnabled, pawn.Faction == Faction.OfPlayer, Luminous.ArtisticOf(pawn), Luminous.Carried(pawn)))
            {
                GraffitiSocial.Trace(pawn.LabelShort + " has no luminous pigment in hand for the order @" + cell);
                EndJobWith(JobCondition.Incompletable);
                return;
            }
            // 0.2.4 (F2): the player's "crossed-out tag" order on a mark crosses that mark out, as a grudge's brush would: it stays, defaced,
            // and a lure under it keeps drawing (owner 2026-11-07: "Crossing out a lure shouldn't stop it"). Before, a new mark went over it.
            Filth_Mark struck = designated ? MarkOnOwnFace(cell) : null;
            if (RM_GraffitiKernel.CrossOutOrderActs(designated && MapComponent_GraffitiOrders.For(Map)?.OrderAt(cell) == RMGraffitiDefOf.RM_Graffiti_CrossOut, struck != null))
            {
                // 0.3.8 (review 037 N3, N4, lead 6): an order on a mark crossed out since is dropped in words, not silently; "beside" is said
                // only when the order's cell lies outside the struck mark's span; a lure struck from beside is named too.
                bool already = struck.defaced;
                int apart = System.Math.Abs(struck.Position.x - cell.x) + System.Math.Abs(struck.Position.z - cell.z);
                string told = RM_GraffitiKernel.CrossOutOrderText(pawn.LabelShort, already, RM_GraffitiKernel.CrossOutWentBeside(apart, struck.Width), RaiderLure.IsLure(struck));
                if (!already)
                {
                    struck.CrossOut(pawn);
                    GraffitiSocial.Notify_Answered(struck, pawn, crossedOut: true, chore: true);
                    GraffitiSocial.Notify_MockeryGone(struck);
                    GraffitiSocial.Trace(pawn.LabelShort + " crossed out " + struck.def.defName.Replace("RM_Graffiti_", "") + "@" + struck.Position + " on orders (order @" + cell + ")");
                }
                else GraffitiSocial.Trace(pawn.LabelShort + " found " + struck.def.defName.Replace("RM_Graffiti_", "") + "@" + struck.Position + " already crossed out: cross-out order @" + cell + " dropped");
                if (told != null) GraffitiSocial.Tell(told, GraffitiSocial.WallTargetOf(struck), MessageTypeDefOf.NeutralEvent, historical: false);
                markFit = 1f;
                markDef = null;
                subject = null;
                targetFaction = null;
                paintLeft = paintTotal = 0;
                Map.designationManager.TryRemoveDesignation(cell, RMGraffitiDefOf.RM_PaintGraffitiHere);
                MapComponent_GraffitiOrders.For(Map)?.Clear(cell);
                EndJobWith(JobCondition.Succeeded);
                return;
            }
            Filth_Mark made = crowded ? null : Filth_Mark.MakeMark(cell, Map, markDef, pawn, subject, targetFaction, ordered: designated, reply: ReplyTo != null, fit: markFit, luminous: luminousOrder);
            if (made != null && luminousOrder) Luminous.Spend(pawn);
            markFit = 1f;
            markDef = null;
            subject = null;
            targetFaction = null;
            paintLeft = paintTotal = 0;
            if (designated)
            {
                if (made == null)
                {
                    // GPT deep review 2026-10-22 #6: nothing was painted; keep the order for another try
                    EndJobWith(JobCondition.Incompletable);
                    return;
                }
                // A designated job is one mark, not a sitting.
                Map.designationManager.TryRemoveDesignation(cell, RMGraffitiDefOf.RM_PaintGraffitiHere);
                MapComponent_GraffitiOrders.For(Map)?.Clear(cell);
                EndJobWith(JobCondition.Succeeded);
                return;
            }
            if (ReplyTo != null)
            {
                if (made != null) MapComponent_GraffitiSocial.For(Map)?.Answered(pawn, null, ReplyTo);
                EndJobWith(made != null ? JobCondition.Succeeded : JobCondition.Incompletable);
                return;
            }
            if (made != null) marksThisSitting++;
            if (!RM_GraffitiKernel.SittingContinues(marksThisSitting, pawn.InMentalState, pawn.needs?.joy?.CurLevelPercentage ?? 1f)
                || !GraffitiJobUtility.TryFindWallMarkCell(pawn, out IntVec3 next, roomCap: !pawn.InMentalState)
                || !pawn.CanReserve(next))
            {
                EndJobWith(JobCondition.Succeeded);
                return;
            }
            Map.reservationManager.Release(cell, pawn, job);
            pawn.Reserve(next, job, errorOnFailed: false);
            job.SetTarget(MarkCellInd, next);
            JumpToToil(walk);
        }

        private void SprayPuff(IntVec3 cell)
        {
            Vector3 at = cell.ToVector3Shifted();
            int side = Filth_Mark.ReadWallSide(cell, Map);
            if (side != RM_GraffitiKernel.NoWall)
            {
                at += new Rot4(side).FacingCell.ToVector3() * 0.6f;
            }
            Color tint = markDef?.GetModExtension<ModExtension_Graffiti>()?.form == GraffitiForm.Paste
                ? new Color(0.85f, 0.8f, 0.68f, 0.5f)
                : new Color(0.75f, 0.75f, 0.75f, 0.45f);
            FleckMaker.ThrowDustPuffThick(at, Map, 0.55f, tint);
        }
    }
}
