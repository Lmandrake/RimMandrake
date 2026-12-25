using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // STILLSAND_SOLAR_STILL_1 — the solar still and the wringing still.
    //
    // A storage building (hauled feedstock sits on its cells) that carries two comps:
    //   RM_CompSunPowered  (kind=still) is the sun gate. REUSED, not reinvented: roof, shade grid,
    //                      pinned-sun elevation and the gale by name all come from RM_SunPower.
    //   RM_CompSolarStill  turns the sun factor into progress, and a full cycle consumes one
    //                      batch of feedstock and makes water.
    // A pearl lens (RM_PearlLens) lying in the still doubles the rate. It is not consumed.
    //
    // Feedstock (see RM_CompProperties_SolarStill.feeds): eggs, raw meat. A wringing
    // still (allowCorpses) also takes corpses: water by body size, and a witness thought
    // (RM_Thought_DeadDistilled) for every colonist on the map. Output: Dubs Bad Hygiene's
    // water bottle when that def is live, otherwise the mod's own RM_StilledWater item.
    // ════════════════════════════════════════════════════════════════════
    public class RM_StillFeed
    {
        public string defName;        // a ThingDef name, or a ThingCategoryDef name
        public int perCycle = 1;      // units consumed per cycle
        public int litres = 2;        // water produced per cycle
    }

    public class RM_CompProperties_SolarStill : CompProperties
    {
        public int ticksPerCycle = 6000;     // at full sun, no pearl lens, rate slider 1
        public bool allowCorpses = false;    // the wringing still
        public float litresPerBodySize = 4f; // corpse water = bodySize x this
        public string pearlLensDef = "RM_PearlLens";
        public float pearlFactor = 2f;
        public string thoughtDef = "RM_Thought_DeadDistilled";
        public List<RM_StillFeed> feeds = new List<RM_StillFeed>();

        public RM_CompProperties_SolarStill()
        {
            compClass = typeof(RM_CompSolarStill);
        }

        public override IEnumerable<string> ConfigErrors(ThingDef parentDef)
        {
            foreach (string e in base.ConfigErrors(parentDef))
            {
                yield return e;
            }
            // SOLARSTILL_TICKER_REPAIR_NEVER_DISTILS: the cycle runs on CompTickRare; any other ticker never distils.
            if (parentDef.tickerType != TickerType.Rare)
            {
                yield return "RM_CompProperties_SolarStill needs tickerType Rare (the cycle runs on CompTickRare), has " + parentDef.tickerType;
            }
        }
    }

    public class RM_CompSolarStill : ThingComp
    {
        private const int StepTicks = 250;   // CompTickRare
        private float progress;              // 0..1
        public RM_CompProperties_SolarStill Props => (RM_CompProperties_SolarStill)props;

        public override void PostExposeData()
        {
            Scribe_Values.Look(ref progress, "stillProgress", 0f);
        }

        public bool EnabledInSettings
        {
            get { return RM_GlassChainSettings.solarStillEnabled && (!Props.allowCorpses || RM_GlassChainSettings.wringingStillEnabled); }
        }

        private IEnumerable<Thing> Contents()
        {
            Map map = parent.Map;
            foreach (IntVec3 c in parent.OccupiedRect())
                foreach (Thing t in c.GetThingList(map))
                    if (t != parent && t.def.category != ThingCategory.Building) yield return t;
        }

        public bool HasPearlLens()
        {
            ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(Props.pearlLensDef);
            if (d == null) return false;
            foreach (Thing t in Contents()) if (t.def == d) return true;
            return false;
        }

        public float RateFactor()
        {
            RM_CompSunPowered sun = parent.TryGetComp<RM_CompSunPowered>();
            if (sun == null) return 0f;
            bool can = sun.CanWork;
            return RM_SunKernel.StillRate(can, can ? sun.SunFactor : 0f, RM_GlassChainSettings.stillRateMultiplier,
                can && HasPearlLens(), Props.pearlFactor);
        }

        public override void CompTickRare()
        {
            base.CompTickRare();
            if (!parent.Spawned || !EnabledInSettings) return;
            bool hasFeed = FindFeed(out Thing stock, out int units, out int litres);
            float rate = hasFeed ? RateFactor() : 0f;
            progress = RM_SunKernel.StillStep(progress, hasFeed, rate, StepTicks, Props.ticksPerCycle, out bool fired);
            if (fired) Consume(stock, units, litres);
        }

        /// <summary>Public so a test can run one cycle outright.</summary>
        public bool FindFeed(out Thing stock, out int units, out int litres)
        {
            stock = null; units = 0; litres = 0;
            foreach (Thing t in Contents())
            {
                Corpse corpse = t as Corpse;
                if (corpse != null)
                {
                    if (!Props.allowCorpses || corpse.InnerPawn == null) continue;
                    // nothing to wring out of a machine or out of bones
                    if (!corpse.InnerPawn.RaceProps.IsFlesh || corpse.GetRotStage() == RotStage.Dessicated) continue;
                    stock = t; units = 1;
                    litres = RM_SunKernel.CorpseLitres(corpse.InnerPawn.BodySize, Props.litresPerBodySize);
                    return true;
                }
                foreach (RM_StillFeed f in Props.feeds)
                {
                    if (!Matches(t, f.defName) || t.stackCount < f.perCycle) continue;
                    stock = t; units = f.perCycle; litres = f.litres;
                    return true;
                }
            }
            return false;
        }

        private static bool Matches(Thing t, string name)
        {
            if (t.def.defName == name) return true;
            if (t.def.thingCategories == null) return false;
            foreach (ThingCategoryDef c in t.def.thingCategories)
                for (ThingCategoryDef p = c; p != null; p = p.parent)
                    if (p.defName == name) return true;
            return false;
        }

        public void Consume(Thing stock, int units, int litres)
        {
            Map map = parent.Map;
            IntVec3 at = parent.Position;
            if (stock is Corpse)
            {
                stock.Destroy();
                WitnessDeadDistilled(map);
            }
            else
            {
                stock.SplitOff(units).Destroy();
            }
            ThingDef water = WaterDef();
            if (water != null)
            {
                Thing w = ThingMaker.MakeThing(water);
                w.stackCount = litres;
                // beside the still, never in its own tray (the flask would take a place of the feed)
                CellRect own = parent.OccupiedRect();
                if (!GenPlace.TryPlaceThing(w, at, map, ThingPlaceMode.Near, null, c => !own.Contains(c))
                    && !GenPlace.TryPlaceThing(w, at, map, ThingPlaceMode.Near))
                {
                    return;     // nowhere at all to set the flask down
                }
                made += litres;
                cycles++;
            }
        }

        /// <summary>The mod's own flask: FlowWorks' thirst drinks it (1 L of fresh water each).</summary>
        public static ThingDef WaterDef()
        {
            return DefDatabase<ThingDef>.GetNamedSilentFail("RM_StilledWater");
        }

        public int made, cycles;
        public float Progress => progress;

        private void WitnessDeadDistilled(Map map)
        {
            ThoughtDef thought = DefDatabase<ThoughtDef>.GetNamedSilentFail(Props.thoughtDef);
            if (thought == null) return;
            foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)
                p.needs?.mood?.thoughts?.memories?.TryGainMemory(thought);
        }

        public override string CompInspectStringExtra()
        {
            if (!parent.Spawned) return null;
            if (!EnabledInSettings) return "Switched off in the mod's settings.";
            if (!FindFeed(out Thing s, out int u, out int l))
                return "The tray is dry and empty. It takes " + (Props.allowCorpses ? "eggs, raw meat or a corpse." : "eggs or raw meat.");
            return RateFactor() > 0f
                ? "Water beads under the glass, drawn out of the " + s.LabelNoCount + "."
                : "The " + s.LabelNoCount + " lies in the tray. No sun reaches it, and nothing drips.";
        }

        /// <summary>The card (the i button): how far the flask has filled. The pane says it in words only.</summary>
        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            if (!parent.Spawned || !EnabledInSettings) yield break;
            yield return new StatDrawEntry(StatCategoryDefOf.Building, "water drawn so far", progress.ToStringPercent(),
                "How far the still has come toward its next measure of water. It rises only while the sun reaches the tray and there is something in it to distil.", 2050);
        }
    }
}
