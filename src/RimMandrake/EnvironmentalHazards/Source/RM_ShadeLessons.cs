using System;
using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    // ════════════════════════════════════════════════════════════════════
    // Shade gear learned by study. Design of record:
    // design/RimMandrake/shadecraft_lessons_design_2026-10-31.md.
    //
    //   - Two gear projects (RM_Research_Parasol, RM_Research_ShadeTent) are
    //     plain research and always visible: nothing here hides them.
    //   - Three idea projects (RM_ShadeIdea_*). Dew off and deep cloth are
    //     hidden found-tech projects (RM_FoundTechStudy), revealed by studying
    //     a biome's own source (the comps come from Patches/
    //     RM_ShadeLessons_Sources.xml); portable shade is ordinary research.
    //   - When the second idea of a pair is finished, RM_ResearchMod_RaiseProject
    //     raises that piece's gear project to 75%. It RAISES, never adds:
    //     vanilla re-runs every finished project's mods on each FinishProject
    //     and on game load (decompiled 1.6: ResearchManager.FinishProject ->
    //     ReapplyAllMods; Game.LoadGame -> researchManager.ReapplyAllMods).
    //
    // Gate (Mod Settings "Shade gear is learned by study", key below): off,
    // sources are not studiable, and all three idea projects are ordinary
    // visible research whose discount still works.
    // ════════════════════════════════════════════════════════════════════
    public static class RM_ShadeLessons
    {
        public const string GateKey = "EnvironmentalHazards.ShadeLessons";
    }

    // Pure arithmetic, no game state, so the selftest can read it as written.
    public static class RM_ShadeLessonMath
    {
        // Progress to ADD so the project stands at fraction × cost, never less
        // than zero: a second Apply at the same progress adds nothing.
        public static float RaiseAmount(float current, float cost, float fraction)
        {
            if (cost <= 0f || fraction <= 0f)
            {
                return 0f;
            }
            float target = Math.Min(fraction, 1f) * cost;
            return Math.Max(0f, target - current);
        }
    }

    // Raise `project` to `fraction` of its cost once every project in
    // `requires` is finished. Carried by each idea of a pair, listing both, so
    // whichever finishes second triggers it and one idea alone buys nothing.
    public class RM_ResearchMod_RaiseProject : ResearchMod
    {
        public ResearchProjectDef project;
        public List<ResearchProjectDef> requires = new List<ResearchProjectDef>();
        public float fraction = 0.75f;

        public override void Apply()
        {
            if (project == null || project.IsFinished || Find.ResearchManager == null)
            {
                return;
            }
            if (requires != null)
            {
                for (int i = 0; i < requires.Count; i++)
                {
                    if (requires[i] == null || !requires[i].IsFinished)
                    {
                        return;
                    }
                }
            }
            float add = RM_ShadeLessonMath.RaiseAmount(project.ProgressReal, project.Cost, fraction);
            if (add > 0f)
            {
                Find.ResearchManager.AddProgress(project, add);
            }
        }
    }
}
