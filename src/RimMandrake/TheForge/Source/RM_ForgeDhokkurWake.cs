using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimMandrake.TheForge
{
    // ════════════════════════════════════════════════════════════════════
    // The dhokkur's wake as a show (FORGE_GPT_ENRICHMENT_1 §6). One comp on
    // RM_Dhokkur, beside RM_CompForgeCycleDormancy (which it only READS
    // through IsSealed): when it goes sealed -> awake while the boiling rain
    // falls, a stone groan (wakeGroanSound) and water pouring off its plates
    // (wakeWaterSound + WaterSplash/dust flecks for a few seconds). Sounds
    // are VANILLA SoundDefs named in the def. Every number INVENTED.
    // Its polished trails and its wall shoving were switched off by the user
    // on 2026-12-22 (design/RimMandrake/biome_switch_off_2026-12-22.md).
    // ════════════════════════════════════════════════════════════════════
    public class CompProperties_DhokkurWake : CompProperties
    {
        public SoundDef wakeGroanSound;
        public SoundDef wakeWaterSound;
        public int wakeWaterTicks = 300;
        public int checkIntervalTicks = 30;

        public CompProperties_DhokkurWake()
        {
            compClass = typeof(RM_CompDhokkurWake);
        }
    }

    public class RM_CompDhokkurWake : ThingComp
    {
        private bool wasSealed = true;
        private bool seenState;
        private int pourUntilTick = -1;

        public int StatWakes;

        public CompProperties_DhokkurWake Props => (CompProperties_DhokkurWake)props;

        private RM_CompForgeCycleDormancy Dormancy => parent.TryGetComp<RM_CompForgeCycleDormancy>();

        public override void CompTick()
        {
            base.CompTick();
            Pawn pawn = parent as Pawn;
            if (pawn == null || !pawn.Spawned || pawn.Dead)
            {
                return;
            }
            Map map = pawn.Map;
            int now = Find.TickManager.TicksGame;

            if (pourUntilTick > now && pawn.IsHashIntervalTick(20))
            {
                Pour(pawn, map, small: true);
            }

            if (!pawn.IsHashIntervalTick(Props.checkIntervalTicks))
            {
                return;
            }

            RM_CompForgeCycleDormancy d = Dormancy;
            bool sealedNow = d != null && d.IsSealed;
            DhokkurTransition tr = RM_DhokkurKernel.Transition(seenState, wasSealed, sealedNow,
                seenState && sealedNow != wasSealed && !sealedNow && RM_ForgeCycleUtility.RainingNow(map));
            if (tr == DhokkurTransition.Wake)
            {
                Wake(pawn, map);
            }
            else if (tr == DhokkurTransition.Seal)
            {
                pourUntilTick = -1;
            }
            wasSealed = sealedNow;
            seenState = true;
        }

        // ── rain wake ────────────────────────────────────────────────
        private void Wake(Pawn pawn, Map map)
        {
            if (!RM_TheForgeSettings.Active(RM_TheForgeSettings.dhokkurWakeEffectsEnabled))
            {
                return;
            }
            StatWakes++;
            if (!pawn.Position.Fogged(map))
            {
                TargetInfo at = new TargetInfo(pawn.Position, map);
                Props.wakeGroanSound?.PlayOneShot(SoundInfo.InMap(at));
                Props.wakeWaterSound?.PlayOneShot(SoundInfo.InMap(at));
            }
            Pour(pawn, map, small: false);
            pourUntilTick = Find.TickManager.TicksGame + Props.wakeWaterTicks;
        }

        private static void Pour(Pawn pawn, Map map, bool small)
        {
            if (pawn.Position.Fogged(map))
            {
                return;
            }
            Vector3 c = pawn.DrawPos;
            float size = pawn.BodySize;
            int n = small ? 2 : 6;
            for (int i = 0; i < n; i++)
            {
                Vector3 p = c + new Vector3(Rand.Range(-0.6f, 0.6f), 0f, Rand.Range(-0.6f, 0.6f)) * size * 0.5f;
                FleckMaker.WaterSplash(p, map, Rand.Range(0.8f, 1.6f) * (small ? 1f : 1.5f), Rand.Range(2f, 5f));
            }
            if (!small)
            {
                FleckMaker.ThrowDustPuffThick(c, map, 1.5f * Mathf.Sqrt(size), new Color(0.35f, 0.33f, 0.32f));
            }
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref wasSealed, "dhokkurWasSealed", true);
            Scribe_Values.Look(ref seenState, "dhokkurSeenState", false);
        }
    }
}
