using UnityEngine;
using Verse;
namespace RimMandrake.EnvironmentalHazards
{
    // Starting tuning and capacity from LeaningScrub plan.md; shared adapters
    // may use separate report confidence lifetimes after observing an act.
    public static class RM_WitnessSettings
    {
        public static bool enabled=true;
        public static float witnessRadius=24f, trailRadius=4f;
        public static int traceHorizon=2500, contactLoss=600, sampleTicks=30, maxEvents=64, maxTraces=256;
        public static void ExposeData()
        {
            Scribe_Values.Look(ref enabled,"witnessEvidenceEnabled",true);
            Scribe_Values.Look(ref witnessRadius,"witnessEvidenceRadius",24f);
            Scribe_Values.Look(ref trailRadius,"witnessTrailRadius",4f);
            Scribe_Values.Look(ref traceHorizon,"witnessTrailHorizon",2500);
            Scribe_Values.Look(ref contactLoss,"witnessContactLoss",600);
            Scribe_Values.Look(ref sampleTicks,"witnessSampleTicks",30);
            Scribe_Values.Look(ref maxEvents,"witnessMaxEvents",64);
            Scribe_Values.Look(ref maxTraces,"witnessMaxTraces",256);
        }
        public static void Draw(Listing_Standard list)
        {
            list.GapLine();
            list.CheckboxLabeled("Witness and physical-trail evidence",ref enabled,
                "Off: no new evidence is learned and existing evidence supplies no pursuit destination.");
            list.Label("Direct witness range: "+witnessRadius.ToString("0")+" cells"); witnessRadius=list.Slider(witnessRadius,0f,48f);
            list.Label("Local physical-trail range: "+trailRadius.ToString("0")+" cells"); trailRadius=list.Slider(trailRadius,0f,8f);
            list.Label("Fresh trail lifetime: "+traceHorizon+" ticks"); traceHorizon=Mathf.RoundToInt(list.Slider(traceHorizon,0,5000));
            list.Label("Contact loss timeout: "+contactLoss+" ticks"); contactLoss=Mathf.RoundToInt(list.Slider(contactLoss,0,1200));
            list.Label("Repeat-cell trace sampling interval: "+sampleTicks+" ticks"); sampleTicks=Mathf.RoundToInt(list.Slider(sampleTicks,0,60));
            list.Label("Recent events per map: "+maxEvents); maxEvents=Mathf.RoundToInt(list.Slider(maxEvents,0,128));
            list.Label("Physical traces per map: "+maxTraces); maxTraces=Mathf.RoundToInt(list.Slider(maxTraces,0,512));
            if(list.ButtonText("Reset witness and trail defaults")) {enabled=true; witnessRadius=24; trailRadius=4; traceHorizon=2500; contactLoss=600; sampleTicks=30; maxEvents=64; maxTraces=256;}
        }
    }
}
