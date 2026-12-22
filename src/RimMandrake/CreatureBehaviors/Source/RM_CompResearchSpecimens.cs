using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // WEBWORK_TRACTION_LANCE_BUILD_1 step 4: a study that also finishes another mod's research row (the Sump's preserved
    // draw-joints finish the traction lance, which is otherwise ordinary bench research).
    //
    // RM_CompProperties_AnalyzableGrantResearch is the vanilla analyzable (Biotech signal-chip shape: its own
    // requiredAnalyzed unlocks still work, letters unchanged) plus a list of research rows FINISHED when this
    // analysis completes. Rows are named by defName STRING and looked up silently, so an item in one mod can
    // grant a row in another mod that may be absent (the def-existence guard the item asks for; never
    // MayRequire on an <Operation>, which is inert in 1.6).
    public class RM_CompProperties_AnalyzableGrantResearch : CompProperties_CompAnalyzableUnlockResearch
    {
        public List<string> grantsResearch = new List<string>();
        // {PAWN_labelShort} and {RESEARCH} (the granted row's label) resolve. Empty = no extra letter.
        public string grantLetterLabel;
        public string grantLetter;

        public RM_CompProperties_AnalyzableGrantResearch()
        {
            compClass = typeof(RM_CompAnalyzableGrantResearch);
        }
    }

    public class RM_CompAnalyzableGrantResearch : CompAnalyzableUnlockResearch
    {
        public RM_CompProperties_AnalyzableGrantResearch GrantProps => (RM_CompProperties_AnalyzableGrantResearch)props;

        public override void OnAnalyzed(Pawn pawn)
        {
            int id = AnalysisID;
            base.OnAnalyzed(pawn); // may destroy parent (destroyedOnAnalyzed); nothing below touches it
            if (!Find.AnalysisManager.HasAnalysisWithID(id) || !Find.AnalysisManager.TryGetAnalysisProgress(id, out AnalysisDetails details) || !details.Satisfied)
            {
                return;
            }
            Grant(GrantProps, pawn);
        }

        /// <summary>Finish every named row not already finished; returns how many were newly finished.</summary>
        public static int Grant(RM_CompProperties_AnalyzableGrantResearch p, Pawn pawn)
        {
            int granted = 0;
            if (p?.grantsResearch == null)
            {
                return 0;
            }
            foreach (string name in p.grantsResearch)
            {
                ResearchProjectDef proj = DefDatabase<ResearchProjectDef>.GetNamedSilentFail(name);
                if (proj == null || proj.IsFinished)
                {
                    continue;
                }
                Find.ResearchManager.FinishProject(proj, doCompletionDialog: false, pawn, doCompletionLetter: false);
                granted++;
                if (!p.grantLetterLabel.NullOrEmpty() && !p.grantLetter.NullOrEmpty())
                {
                    string label = pawn != null
                        ? p.grantLetterLabel.Formatted(pawn.Named("PAWN"), proj.label.Named("RESEARCH")).Resolve()
                        : p.grantLetterLabel.Formatted(proj.label.Named("RESEARCH")).Resolve();
                    string text = pawn != null
                        ? p.grantLetter.Formatted(pawn.Named("PAWN"), proj.label.Named("RESEARCH")).Resolve()
                        : p.grantLetter.Formatted(proj.label.Named("RESEARCH")).Resolve();
                    Find.LetterStack.ReceiveLetter(label, text, LetterDefOf.PositiveEvent);
                }
            }
            return granted;
        }
    }
}
