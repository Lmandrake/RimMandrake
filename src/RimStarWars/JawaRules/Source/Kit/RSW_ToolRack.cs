using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.Shared;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.StarWars.JawaRules
{
    public class CompProperties_RSW_RackLantern : CompProperties
    {
        public float reach = 6f, metresUp = 1.4f;
        public Color color = new Color(1f, 0.74f, 0.38f);
        public CompProperties_RSW_RackLantern() { compClass = typeof(CompRSW_RackLantern); }
    }

    /// <summary>The lantern of a worn rack lights the ground round its wearer while he is awake. The light mod carries it (its contract is
    /// RM_OneLight.CarryWorn); without that mod only a rack that stands on the ground gives light, by the game's own lamp.</summary>
    public class CompRSW_RackLantern : ThingComp
    {
        private static bool looked;
        private static Action<Thing, Thing, float, Color, float, bool> carry;
        private static Action<Thing> stop;
        private int next;
        private Pawn by;
        private bool lit;

        private static void Look()
        {
            looked = true;
            Type t = GenTypes.GetTypeInAnyAssembly("RimMandrake.OneLight.RM_OneLight");
            if (t == null) return;
            try
            {
                carry = (Action<Thing, Thing, float, Color, float, bool>)Delegate.CreateDelegate(typeof(Action<Thing, Thing, float, Color, float, bool>), t.GetMethod("CarryWorn"));
                stop = (Action<Thing>)Delegate.CreateDelegate(typeof(Action<Thing>), t.GetMethod("CarryNoMore"));
            }
            catch (Exception e) { carry = null; stop = null; Log.Warning("[JawaRules] the light mod has changed; the lantern of a worn tool rack gives no light: " + e.Message); }
        }

        public override void CompTickInterval(int delta)
        {
            int now = Find.TickManager.TicksGame;
            if (now < next) return;
            next = now + 30;
            if (!looked) Look();
            if (carry == null) return;
            Pawn w = (parent as Apparel)?.Wearer;
            if (w != null && !w.Spawned) w = null;
            bool on = w != null && !w.Dead && w.Awake();
            if (w == by && on == lit) return;
            if (w == null) stop(parent);
            else { var p = (CompProperties_RSW_RackLantern)props; carry(parent, w, p.reach, p.color, p.metresUp, on); }
            by = w; lit = on;
        }

        private void Out() { if (by != null) { stop?.Invoke(parent); by = null; lit = false; } }
        public override void Notify_Unequipped(Pawn pawn) => Out();
        public override void Notify_WearerDied() => Out();
        public override void PostDestroy(DestroyMode mode, Map previousMap) => Out();
    }

    /// <summary>The bed roll on the frame: who wears the rack has not slept on the bare ground.</summary>
    public static class Patch_RackBedRoll
    {
        public static void Postfix(Pawn actor)
        {
            if (actor.apparel != null && JawaKit.Wears(actor, JawaGear.Rack)) actor.needs?.mood?.thoughts.memories.RemoveMemoriesOfDef(ThoughtDefOf.SleptOnGround);
        }
    }

    /// <summary>The field vice: the wearer takes a find apart where it lies. What comes out is what a bench would give (the salvage rule).</summary>
    public static class RSW_FieldVice
    {
        public const float Work = 1600f;
        private static StatDef MechYield => DefDatabase<StatDef>.GetNamed("ButcheryMechanoidEfficiency");
        public static bool Takes(Thing t) => t.Spawned && t.def.category == ThingCategory.Item && t.def.stackLimit == 1 && !t.def.IsStuff
            && (t is Corpse c ? c.InnerPawn.RaceProps.IsMechanoid : t.Smeltable);
        public static List<Thing> Yield(Thing t, Pawn by) => t is Corpse c ? c.ButcherProducts(by, by.GetStatValue(MechYield)).ToList() : RM_SalvageRule.YieldOf(t);
    }

    public class JobDriver_RSW_TakeApart : JobDriver
    {
        private float left = RSW_FieldVice.Work;
        public override void ExposeData() { base.ExposeData(); Scribe_Values.Look(ref left, "left", RSW_FieldVice.Work); }
        public override bool TryMakePreToilReservations(bool errorOnFailed) => pawn.Reserve(job.targetA, job, 1, -1, null, errorOnFailed);

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOnDespawnedNullOrForbidden(TargetIndex.A);
            this.FailOn(() => !JawaKit.Wears(pawn, JawaGear.Rack));
            yield return Toils_Goto.GotoThing(TargetIndex.A, PathEndMode.Touch);
            Toil work = ToilMaker.MakeToil("RSW_TakeApart");
            work.defaultCompleteMode = ToilCompleteMode.Never;
            work.handlingFacing = true;
            work.tickIntervalAction = delta =>
            {
                pawn.rotationTracker.FaceTarget(TargetA);
                pawn.skills?.Learn(SkillDefOf.Crafting, 0.05f * delta);
                left -= pawn.GetStatValue(StatDefOf.GeneralLaborSpeed) * delta;
                if (left <= 0f) ReadyForNextToil();
            };
            work.WithEffect(EffecterDefOf.ConstructMetal, TargetIndex.A);
            work.WithProgressBar(TargetIndex.A, () => 1f - left / RSW_FieldVice.Work);
            yield return work;
            yield return Toils_General.Do(() =>
            {
                Thing t = TargetThingA;
                IntVec3 at = t.Position;
                Map map = t.Map;
                List<Thing> got = RSW_FieldVice.Yield(t, pawn);
                if (t is Corpse c) c.Strip();
                t.Destroy();
                foreach (Thing g in got) RM_SalvageRule.Place(g, at, map);
            });
        }
    }

    public class FloatMenuOptionProvider_RSW_TakeApart : FloatMenuOptionProvider
    {
        protected override bool Drafted => false;
        protected override bool Undrafted => true;
        protected override bool Multiselect => false;
        protected override bool RequiresManipulation => true;
        public override bool SelectedPawnValid(Pawn pawn, FloatMenuContext context) => base.SelectedPawnValid(pawn, context) && pawn.apparel != null && JawaKit.Wears(pawn, JawaGear.Rack);

        protected override FloatMenuOption GetSingleOptionFor(Thing t, FloatMenuContext context)
        {
            if (!RSW_FieldVice.Takes(t)) return null;
            Pawn p = context.FirstSelectedPawn;
            string label = "RSW_Rack_TakeApart".Translate(t.LabelShort);
            if (t.IsForbidden(p)) return new FloatMenuOption(label + ": " + "ForbiddenLower".Translate(), null);
            if (!p.CanReach(t, PathEndMode.Touch, Danger.Deadly)) return new FloatMenuOption(label + ": " + "NoPath".Translate(), null);
            return FloatMenuUtility.DecoratePrioritizedTask(new FloatMenuOption(label, () => p.jobs.TryTakeOrderedJob(JobMaker.MakeJob(JawaKitDefOf.RSW_TakeApart, t), JobTag.Misc)), p, t);
        }
    }
}
