using System.Collections.Generic;
using RimWorld;
using Verse;
using RimMandrake.Shared;
using Verse.AI;

namespace RimMandrake.TerminalBiomes
{
    // GREYSEA_LAMP_RESPONSE_BUILD_1 layer 1: finds the brightest player-owned
    // light on the map (anything with a live CompGlower) and sends the animal
    // to linger at it.
    //
    // Inserted GLOBALLY via RM_ThinkTree_SeekGlow (insertTag Animal_PreMain —
    // the same vanilla extension point CreatureBehaviors' own
    // RM_ThinkTree_VerminBehaviors already proves safe for this exact
    // shape): no-ops instantly for any pawn whose race lacks
    // RM_SeekGlowExtension.
    public class RM_JobGiver_SeekGlow : ThinkNode_JobGiver
    {
        protected override Job TryGiveJob(Pawn pawn)
        {
            RM_SeekGlowExtension ext = pawn.def?.GetModExtension<RM_SeekGlowExtension>();
            if (ext == null || pawn.Map == null)
            {
                return null;
            }
            if (!RM_TerminalBiomesSettings.GreyLampDrawnActive)
            {
                return null;
            }
            if (!ext.onlyBiome.NullOrEmpty() && pawn.Map.Biome?.defName != ext.onlyBiome)
            {
                return null;
            }
            if (!Rand.Chance(ext.seekChancePerCheck))
            {
                return null;
            }

            Thing best = FindBrightestGlower(pawn, ext);
            if (best == null)
            {
                return null;
            }
            JobDef bask = DefDatabase<JobDef>.GetNamedSilentFail("RM_BaskInGlow");
            return bask == null ? null : JobMaker.MakeJob(bask, best);
        }

        // Map-wide scan: the population of things carrying a live CompGlower
        // on one map is a handful of lamps, not thousands of things, so this
        // is cheap even at this JobGiver's own rare-fire rate (gated above by
        // seekChancePerCheck). DEEPFIRE_WORLD_LIGHT_1 (a): a lit deepfire light
        // counts whoever owns it — its proxies are factionless — read from the
        // shared light ledger's "deepfire" tag (LuminousPigment sets it).
        private static Thing FindBrightestGlower(Pawn pawn, RM_SeekGlowExtension ext)
        {
            Map map = pawn.Map;
            List<Thing> allThings = map.listerThings.AllThings;
            Thing best = null;
            float bestRadius = ext.minGlowRadiusToTarget;
            bool deepfireDraws = RM_TerminalBiomesSettings.seekGlowDrawnToDeepfire;
            for (int i = 0; i < allThings.Count; i++)
            {
                Thing t = allThings[i];
                bool player = t.Faction == Faction.OfPlayer;
                if (!player && !deepfireDraws)
                {
                    continue;
                }
                CompGlower glower = t.TryGetComp<CompGlower>();
                if (glower == null || glower.GlowRadius <= bestRadius)
                {
                    continue;
                }
                bool deepfire = deepfireDraws && LightLedger.HasTag(glower, "deepfire");
                if (!player && !deepfire)
                {
                    continue;
                }
                if (!glower.Glows)
                {
                    continue;
                }
                if (t.IsForbidden(pawn) || !pawn.CanReach(t, PathEndMode.Touch, Danger.Some))
                {
                    continue;
                }
                best = t;
                bestRadius = glower.GlowRadius;
            }
            return best;
        }
    }
}
