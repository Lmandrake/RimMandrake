using RimWorld;
using Verse;

namespace RimMandrake.Utinni.Antiquities
{
    /// <summary>
    /// The ship researches beside the clan. Each stage of the antiquities that is read makes the ship a better researcher, and
    /// the ship puts its own points into the project that the clan has chosen, day and night. The ship is a second
    /// researcher: no research speed of a pawn or a bench changes, and the points go through the game's own
    /// ResearchManager.ResearchPerformed, so the difficulty setting holds for the ship as for a Jawa.
    /// </summary>
    public static class ShipResearch
    {
        public const int PulseTicks = 250;

        /// <summary>The base share of the furthest stage that is finished (RUT_Antiquities_Research.xml); 0 before LANGUAGE.</summary>
        public static float StageShare()
        {
            float best = 0f;
            foreach (ResearchProjectDef stage in AntiquityUtility.Stages)
            {
                if (stage == null || !stage.IsFinished) continue;
                AntiquityStageExtension ext = stage.GetModExtension<AntiquityStageExtension>();
                if (ext != null && ext.shipShare > best) best = ext.shipShare;
            }
            return best;
        }

        public static int StagesRead()
        {
            int n = 0;
            foreach (ResearchProjectDef stage in AntiquityUtility.Stages)
                if (stage != null && stage.IsFinished) n++;
            return n;
        }

        public static float Share()
        {
            return ShipResearchKernel.Share(StageShare(), AntiquitiesSettings.shipResearchSpeed, AntiquitiesSettings.shipResearchCap);
        }

        /// <summary>The points a day as the research screen counts them (the difficulty setting is in them).</summary>
        public static float PointsPerDay()
        {
            if (!AntiquitiesSettings.shipResearchEnabled) return 0f;
            return ShipResearchKernel.Points(Share(), AntiquitiesSettings.shipResearchPointsPerDay, ShipResearchKernel.TicksPerDay)
                * Find.Storyteller.difficulty.researchSpeedFactor;
        }

        /// <summary>The project that the ship works on now, or null: the clan's chosen project, when it may be worked on (the
        /// bench that it needs stands, its doors are open) and the ship's engine is with the clan.</summary>
        public static ResearchProjectDef CurrentWork()
        {
            if (!AntiquitiesSettings.shipResearchEnabled || Share() <= 0f) return null;
            ResearchProjectDef proj = Find.ResearchManager.GetProject();
            if (proj == null || !proj.CanStartNow || !GravshipUtility.PlayerHasGravEngine()) return null;
            return proj;
        }

        public static void Pulse(int ticks)
        {
            ResearchProjectDef proj = CurrentWork();
            if (proj == null) return;
            float points = ShipResearchKernel.Points(Share(), AntiquitiesSettings.shipResearchPointsPerDay, ticks);
            // ResearchPerformed divides by the clan's tech-level factor only when it is given a pawn. The ship has none, and it
            // finds a strange technology as hard as the clan does, so that its part of the research stays the same.
            points /= proj.CostFactor(Faction.OfPlayer.def.techLevel);
            Find.ResearchManager.ResearchPerformed(points / ResearchManager.ResearchPointsPerWorkTick, null);
        }

        public static string Line()
        {
            return "RUT_ShipResearch_Line".Translate(PointsPerDay().ToString("F0"));
        }

        public static string Why()
        {
            float perDay = PointsPerDay();
            // The difficulty setting speeds or slows a Jawa as it does the ship, so the count of Jawa is taken without it.
            float jawas = ShipResearchKernel.Points(Share(), AntiquitiesSettings.shipResearchPointsPerDay, ShipResearchKernel.TicksPerDay)
                / ShipResearchKernel.JawaPointsPerDay;
            return "RUT_ShipResearch_Why".Translate(StagesRead(), AntiquityUtility.Stages.Length, perDay.ToString("F0"),
                jawas.ToString("0.#"));
        }
    }

    public class GameComponent_ShipResearch : GameComponent
    {
        public GameComponent_ShipResearch(Game game)
        {
        }

        public override void GameComponentTick()
        {
            if (Find.TickManager.TicksGame % ShipResearch.PulseTicks == 0) ShipResearch.Pulse(ShipResearch.PulseTicks);
        }
    }
}
