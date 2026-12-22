// Fire orders and their companions (bar fire_orders; contract IgnitionLaw): a pawn lights a cell, throws a burning rag,
// wets ground fuel, or sweeps ash. A refused order shows its plain reason where it was aimed (refusedTick/refusedReason).
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.Ignition
{
    public static class RM_FireOrderReason
    {
        public const int Unreachable = 0;
        public const int Wet = 1;
        public const int NotFuel = 2;

        public static string Text(int reason)
        {
            switch (reason)
            {
                case Unreachable: return "Can't reach";
                case Wet: return "Too wet to catch";
                default: return "Nothing here will burn";
            }
        }
    }

    public partial class RM_IgnitionMapComponent
    {
        /// <summary>Why fire will not take on this cell now, or -1 when it can (the plain reason a refusal shows).</summary>
        public int RefusalReason(IntVec3 c)
        {
            if (CanIgnite(c)) return -1;
            FuelKind f = gameMap.FuelAt(C2(c));
            if (f == FuelKind.Wet || (wetness[Idx(c)] >= WetFuelThreshold)) return RM_FireOrderReason.Wet;
            if (ThingFuelCanLight(c)) return -1;
            return RM_FireOrderReason.NotFuel;
        }

        /// <summary>Show a refused fire order: a text at the cell and the stored reason.</summary>
        public void ShowRefusal(IntVec3 c, int reason)
        {
            if (!c.InBounds(map)) return;
            int i = Idx(c);
            refusedTick[i] = Now;
            refusedReason[i] = reason;
            MoteMaker.ThrowText(c.ToVector3Shifted(), map, RM_FireOrderReason.Text(reason), new Color(1f, 0.75f, 0.4f), 3.5f);
        }

        /// <summary>A light-fire order lit this cell from where the pawn stood.</summary>
        public void RecordOrderLit(IntVec3 c, IntVec3 from)
        {
            int i = Idx(c);
            litFromDX[i] = from.x - c.x;
            litFromDZ[i] = from.z - c.z;
        }

        /// <summary>Sweeping clears ash only (sand and snow keep their depth). Returns the depth removed.</summary>
        public float SweepAsh(IntVec3 c)
        {
            if (!c.InBounds(map)) return 0f;
            if (ash == null) InitAsh();
            float d = (float)ash.Sweep(ashDepth, c.x, c.z);
            OnAshCleared(c);
            return d;
        }
    }

    public abstract class JobDriver_RM_CellWork : JobDriver
    {
        protected abstract int WorkTicks { get; }
        protected abstract void Act(RM_IgnitionMapComponent m, IntVec3 cell);
        protected virtual PathEndMode EndMode => PathEndMode.Touch;

        public override bool TryMakePreToilReservations(bool errorOnFailed) => true;

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOn(() => RM_IgnitionMapComponent.Of(pawn.Map) == null);
            yield return Toils_Goto.GotoCell(TargetIndex.A, EndMode);
            yield return Toils_General.Wait(WorkTicks).WithProgressBarToilDelay(TargetIndex.A);
            var act = ToilMaker.MakeToil("RM_Act");
            act.initAction = () => Act(RM_IgnitionMapComponent.Of(pawn.Map), job.targetA.Cell);
            act.defaultCompleteMode = ToilCompleteMode.Instant;
            yield return act;
        }
    }

    public class JobDriver_RM_LightFire : JobDriver_RM_CellWork
    {
        protected override int WorkTicks => 90;

        /// <summary>Stand on the upwind neighbour chosen at the order (targetB); without one, touch the target.</summary>
        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOn(() => RM_IgnitionMapComponent.Of(pawn.Map) == null);
            if (job.targetB.IsValid) yield return Toils_Goto.GotoCell(TargetIndex.B, PathEndMode.OnCell);
            else yield return Toils_Goto.GotoCell(TargetIndex.A, PathEndMode.Touch);
            yield return Toils_General.Wait(WorkTicks).WithProgressBarToilDelay(TargetIndex.A);
            var act = ToilMaker.MakeToil("RM_Act");
            act.initAction = () => Act(RM_IgnitionMapComponent.Of(pawn.Map), job.targetA.Cell);
            act.defaultCompleteMode = ToilCompleteMode.Instant;
            yield return act;
            // Step back from the fire just lit. A player's pawn that stands still beside a fire beats it out by reflex
            // (JobDriver_Wait.CheckForAutoAttack), so a drafted lighter left on the stand cell put out the fire it had
            // been ordered to light (seen 2026-12-20: lit at +150 ticks, gone by +220, fuel unburned).
            var back = ToilMaker.MakeToil("RM_StepBack");
            back.initAction = () =>
            {
                IntVec3 dest = lit ? StepBackCell() : IntVec3.Invalid;
                if (dest.IsValid) pawn.pather.StartPath(dest, PathEndMode.OnCell);
                else ReadyForNextToil();
            };
            back.defaultCompleteMode = ToilCompleteMode.PatherArrival;
            yield return back;
        }

        private bool lit;
        public const int StepBackCells = 3;

        /// <summary>The farthest standable, reachable, unburning cell up to StepBackCells away from the lit cell, on the
        /// line from it through the pawn (the stand cell is the upwind neighbour, so this is upwind); Invalid if none.</summary>
        private IntVec3 StepBackCell()
        {
            IntVec3 from = pawn.Position, target = job.targetA.Cell;
            int dx = System.Math.Sign(from.x - target.x), dz = System.Math.Sign(from.z - target.z);
            if (dx == 0 && dz == 0) return IntVec3.Invalid;
            IntVec3 best = IntVec3.Invalid;
            for (int k = 1; k <= StepBackCells; k++)
            {
                IntVec3 c = new IntVec3(from.x + dx * k, 0, from.z + dz * k);
                if (!c.InBounds(pawn.Map) || !c.Standable(pawn.Map) || c.ContainsStaticFire(pawn.Map)) break;
                if (!pawn.CanReach(c, PathEndMode.OnCell, Danger.Deadly)) break;
                best = c;
            }
            return best;
        }

        protected override void Act(RM_IgnitionMapComponent m, IntVec3 cell)
        {
            int why = m.RefusalReason(cell);
            if (why >= 0) { m.ShowRefusal(cell, why); return; }
            if (m.TryIgnite(cell, "order", pawn)) { lit = true; m.RecordOrderLit(cell, pawn.Position); }
            else m.ShowRefusal(cell, m.RefusalReason(cell) < 0 ? RM_FireOrderReason.NotFuel : m.RefusalReason(cell));
        }
    }

    public class JobDriver_RM_WetGround : JobDriver_RM_CellWork
    {
        protected override int WorkTicks => 120;

        protected override void Act(RM_IgnitionMapComponent m, IntVec3 cell)
        {
            m.WetCell(cell, 1f);
            FleckMaker.ThrowDustPuffThick(cell.ToVector3Shifted(), pawn.Map, 1.2f, new Color(0.6f, 0.75f, 0.9f));
        }
    }

    /// <summary>The player's order to clear ash (bar ash): offered on a cell that holds ash, gated by the ash switch.</summary>
    public class FloatMenuOptionProvider_RM_SweepAsh : FloatMenuOptionProvider
    {
        protected override bool Drafted => true;
        protected override bool Undrafted => true;
        protected override bool Multiselect => false;
        protected override bool RequiresManipulation => true;

        protected override bool AppliesInt(FloatMenuContext context) =>
            RM_IgnitionSettings.ashEnabled && RM_IgnitionMapComponent.Of(context.map) != null;

        public override IEnumerable<FloatMenuOption> GetOptions(FloatMenuContext context)
        {
            Pawn pawn = context.FirstSelectedPawn;
            IntVec3 cell = context.ClickedCell;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(context.map);
            if (pawn == null || m == null || !cell.InBounds(context.map) || m.ashDepth[m.Idx(cell)] <= 0f) yield break;
            JobDef sweep = DefDatabase<JobDef>.GetNamedSilentFail("RM_SweepAsh");
            if (sweep != null && pawn.CanReach(cell, PathEndMode.OnCell, Danger.Deadly))
                yield return new FloatMenuOption("Sweep the ash here", () =>
                    pawn.jobs.TryTakeOrderedJob(JobMaker.MakeJob(sweep, cell), JobTag.Misc));
        }
    }

    public class JobDriver_RM_SweepAsh : JobDriver_RM_CellWork
    {
        protected override int WorkTicks => 150;
        protected override PathEndMode EndMode => PathEndMode.OnCell;

        protected override void Act(RM_IgnitionMapComponent m, IntVec3 cell)
        {
            m.SweepAsh(cell);
        }
    }

    /// <summary>A pawn throws a burning rag: it flies with a cinder and smoke trail and resolves where it lands. A pawn out
    /// of the rag's reach (RM_RagThrowRule) first walks to the in-sight stand cell nearest itself.</summary>
    public class JobDriver_RM_ThrowBurningRag : JobDriver
    {
        public override bool TryMakePreToilReservations(bool errorOnFailed) => true;

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOn(() => RM_IgnitionMapComponent.Of(pawn.Map) == null);
            yield return GotoThrowCell();
            yield return Toils_General.Wait(45).WithProgressBarToilDelay(TargetIndex.A);
            var toss = ToilMaker.MakeToil("RM_Throw");
            toss.initAction = () =>
            {
                ThingDef projDef = DefDatabase<ThingDef>.GetNamed("RM_BurningRagProjectile");
                var proj = (Projectile)GenSpawn.Spawn(projDef, pawn.Position, pawn.Map);
                proj.Launch(pawn, pawn.DrawPos, job.targetA, job.targetA, ProjectileHitFlags.IntendedTarget);
            };
            toss.defaultCompleteMode = ToilCompleteMode.Instant;
            yield return toss;
        }

        /// <summary>Toils_Combat.GotoCastPosition skips ahead for a cell target, so the rag needs its own walk: stay when
        /// the aim is in reach and in sight, else walk to the reachable in-sight stand cell nearest the pawn; with none,
        /// show "Can't reach" at the aim and end the job.</summary>
        private Toil GotoThrowCell()
        {
            Toil toil = ToilMaker.MakeToil("RM_GotoThrowCell");
            toil.initAction = () =>
            {
                Map map = pawn.Map;
                IntVec3 aim = job.targetA.Cell;
                Cell2 aim2 = RM_IgnitionMapComponent.C2(aim);
                if (RM_RagThrowRule.InReach(RM_IgnitionMapComponent.C2(pawn.Position), aim2)
                    && GenSight.LineOfSight(pawn.Position, aim, map, skipFirstCell: true))
                {
                    pawn.pather.StopDead();
                    ReadyForNextToil();
                    return;
                }
                var cells = new List<IntVec3>();
                var cells2 = new List<Cell2>();
                foreach (IntVec3 c in GenRadial.RadialCellsAround(aim, (float)RM_RagThrowRule.Reach, true))
                {
                    if (!c.InBounds(map) || !c.Standable(map) || !GenSight.LineOfSight(c, aim, map, skipFirstCell: true)) continue;
                    cells.Add(c);
                    cells2.Add(RM_IgnitionMapComponent.C2(c));
                }
                foreach (int k in RM_RagThrowRule.StandOrder(cells2, RM_IgnitionMapComponent.C2(pawn.Position), aim2))
                {
                    if (!pawn.CanReach(cells[k], PathEndMode.OnCell, Danger.Deadly)) continue;
                    pawn.pather.StartPath(cells[k], PathEndMode.OnCell);
                    return;
                }
                RM_IgnitionMapComponent.Of(map)?.ShowRefusal(aim, RM_FireOrderReason.Unreachable);
                EndJobWith(JobCondition.Incompletable);
            };
            toil.defaultCompleteMode = ToilCompleteMode.PatherArrival;
            return toil;
        }
    }

    public class RM_Projectile_BurningRag : Projectile
    {
        protected override void Tick()
        {
            base.Tick();
            if (Spawned && this.IsHashIntervalTick(4))
            {
                FleckMaker.ThrowMicroSparks(DrawPos, Map);
                FleckMaker.ThrowSmoke(DrawPos, Map, 0.4f);
            }
        }

        protected override void Impact(Thing hitThing, bool blockedByShield = false)
        {
            Map m0 = Map;
            IntVec3 cell = Position;
            base.Impact(hitThing, blockedByShield);
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(m0);
            if (m == null || !cell.InBounds(m0)) return;
            // a deck over the landing: a solid deck catches the rag (no fuel on it); a grated one lets it fall through to
            // whatever lies below, at its real depth
            if (m.TryGetDeck(m.Idx(cell), out DeckKind deck) && deck == DeckKind.Solid)
            {
                m.ShowRefusal(cell, RM_FireOrderReason.NotFuel);
                return;
            }
            int why = m.RefusalReason(cell);
            if (why >= 0) { m.ShowRefusal(cell, why); return; }
            m.TryIgnite(cell, "rag", launcher);
        }
    }

    /// <summary>Eye protection a worn apparel gives against smoke (BreathingHarm: eye coverage is read on its own).</summary>
    public class RM_SmokeProtectionExtension : DefModExtension
    {
        public float eyeProtection;
        public float breathProtection;
    }
}
