using Verse;

namespace RimMandrake.TerminalBiomes
{
    // GREYSEA_LAMP_RESPONSE_BUILD_1 layer 1: tunables for the light-seekers of the Grey (nissik, sallik, immu).
    // RM_JobGiver_SeekGlow finds the brightest light and gives RM_BaskInGlow (go near, linger, wander off: the lamp
    // is bait, not food). Attach to a RACE ThingDef, not the PawnKindDef: the JobGiver is inserted for every animal
    // through RM_ThinkTree_SeekGlow and does nothing for a race without this extension.
    public class RM_SeekGlowExtension : DefModExtension
    {
        // Chance per AI check that this pawn looks for a light at all: keeps the map-wide scan rare.
        public float seekChancePerCheck = 0.05f;

        // Below this GlowRadius a light is not worth crossing the map for.
        public float minGlowRadiusToTarget = 1.5f;

        // When set, the brain only acts on a map of this biome.
        public string onlyBiome;
    }
}
