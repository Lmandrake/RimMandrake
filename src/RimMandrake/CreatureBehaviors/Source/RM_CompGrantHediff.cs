using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>ROT_WOUND_SHARING_WIRING_1: gives a pawn a permanent racial hediff when it spawns (so a HediffComp such as
    /// RM_HediffComp_KinMending has a carrier), and shows one inspect line saying what the wiring does.</summary>
    public class CompProperties_GrantHediff : CompProperties
    {
        public HediffDef hediff;
        public string inspectLine;

        /// <summary>Optional pair of keyed names: the line with enough kin close by to mend, and the line without.
        /// Set both to replace inspectLine on a kin-mending creature.</summary>
        public string kinNearKey;
        public string kinAwayKey;

        public CompProperties_GrantHediff()
        {
            compClass = typeof(RM_CompGrantHediff);
        }
    }

    public class RM_CompGrantHediff : ThingComp
    {
        private CompProperties_GrantHediff Props => (CompProperties_GrantHediff)props;

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            if (Props.hediff == null || !(parent is Pawn pawn) || pawn.health == null)
            {
                return;
            }
            if (pawn.health.hediffSet.GetFirstHediffOfDef(Props.hediff) == null)
            {
                pawn.health.AddHediff(Props.hediff);
            }
        }

        // ONE_CLICK_KEYS: RM_Pane_Mullgoth_*
        public override string CompInspectStringExtra()
        {
            Pawn pawn = RM_PaneText.ActivePawn(parent);
            if (Props.kinNearKey.NullOrEmpty() || Props.kinAwayKey.NullOrEmpty())
            {
                return Props.inspectLine.NullOrEmpty() ? null : Props.inspectLine;
            }
            if (pawn == null)
            {
                return null;
            }
            return RM_HediffComp_KinMending.HasEnoughKinNearby(pawn) ? Props.kinNearKey.Translate() : Props.kinAwayKey.Translate();
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            RM_WoundLinkExtension link = parent.def.GetModExtension<RM_WoundLinkExtension>();
            if (link == null || !RM_CreatureBehaviorsSettings.kinMendingEnabled || Props.hediff?.CompProps<CompProperties_KinMending>() == null)
            {
                yield break;
            }
            yield return RM_PaneText.Row(parent, "RM_Card_KinMending_Label".Translate(), "RM_Card_KinMending_Value".Translate(),
                "RM_Card_KinMending_Report".Translate(link.kinMendingMinKin, link.radius.ToString("0.#")), 0);
        }
    }
}
