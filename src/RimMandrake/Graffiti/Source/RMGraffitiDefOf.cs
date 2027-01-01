using RimWorld;
using Verse;

namespace RimMandrake.Graffiti
{
    [DefOf]
    public static class RMGraffitiDefOf
    {
        public static ThingDef RM_Graffiti_Vandal, RM_Graffiti_RaiderLure, RM_Graffiti_CrossOut;
        public static JobDef RM_PaintGraffitiJob;
        public static MentalStateDef RM_GraffitiPaintingSpreeState;
        public static DesignationDef RM_PaintGraffitiHere, RM_ScrubGraffiti;
        public static ThingDef RM_Graffiti_Mockery, RM_Graffiti_Tribute, RM_Graffiti_Memorial;
        public static JobDef RM_ScrubMark, RM_DefaceMark, RM_ConfrontPainter;
        public static InteractionDef RM_Graffiti_Confront;
        public static HistoryEventDef RM_Graffiti_WallInsult, RM_Graffiti_SharedSign;
        public static ThoughtDef RM_Graffiti_ScrubbedBlood;

        static RMGraffitiDefOf()
        {
            DefOfHelper.EnsureInitializedInCtor(typeof(RMGraffitiDefOf));
        }
    }
}
