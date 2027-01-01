using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Wreckage
{
    // SALVAGE_WRECKAGE_EVERYWHERE_1, design §3c. Loot on CAREFUL salvage only.
    //
    // ThingWithComps.Destroy calls base.Destroy(mode) first (which drops the
    // vanilla costList x resourcesFractionWhenDeconstructed, or killedLeavings
    // when smashed) and then every comp's PostDestroy(mode, mapHeld). So this
    // comp adds a roll on top of vanilla's yield, and only for
    // DestroyMode.Deconstruct: smash a wreck and you get slag, strip it and
    // you get the costList plus this roll. (RimSage, ThingWithComps.Destroy and
    // JobDriver_Deconstruct.FinishedRemoving, read 2026-10-06.)
    //
    // The tier names a ThingSetMakerDef by convention, RM_SalvageLoot_<tier>,
    // and its rare twin RM_SalvageLoot_<tier>_Rare. Plain defs, so the RUT_/
    // RSW_ layers add Star Wars parts by patching the def, never this class.
    public class RM_CompProperties_SalvageLoot : CompProperties
    {
        public string lootTier = "Scrap";

        // Base chance of the rare roll at the reference skill. 0 = no rare roll.
        // PROVISIONAL: design §3c's "1 in 20" for a Hull.
        public float rareChance = 0.05f;

        // Set at resolve time by a noLoot weathering (Picked): no roll of any kind.
        public bool noLoot;

        // Set at resolve time from the weathering (RM_WreckWeatheringDef.extraLoot /
        // salvageHediff), or directly on a def that is not a weathered wreck.
        public ThingSetMakerDef extraLoot;
        public HediffDef salvageHediff;
        public float salvageHediffSeverity;

        public RM_CompProperties_SalvageLoot()
        {
            compClass = typeof(RM_CompSalvageLoot);
        }

        public ThingSetMakerDef CommonMaker => DefDatabase<ThingSetMakerDef>.GetNamedSilentFail("RM_SalvageLoot_" + lootTier);

        public ThingSetMakerDef RareMaker => DefDatabase<ThingSetMakerDef>.GetNamedSilentFail("RM_SalvageLoot_" + lootTier + "_Rare");

        public override IEnumerable<string> ConfigErrors(ThingDef parentDef)
        {
            foreach (string e in base.ConfigErrors(parentDef))
            {
                yield return e;
            }
            if (!noLoot && CommonMaker == null)
            {
                yield return "RM_CompProperties_SalvageLoot: no ThingSetMakerDef RM_SalvageLoot_" + lootTier;
            }
            if (rareChance > 0f && RareMaker == null)
            {
                yield return "RM_CompProperties_SalvageLoot: rareChance > 0 but no ThingSetMakerDef RM_SalvageLoot_" + lootTier + "_Rare";
            }
            if (parentDef.building == null || !parentDef.building.alwaysDeconstructible)
            {
                yield return "RM_CompProperties_SalvageLoot on " + parentDef.defName + ": parent is not alwaysDeconstructible, so the loot can never drop";
            }
        }
    }

    // ONE_CLICK_KEYS: RM_Wreckage_Pane_Wreck_*
    // ONE_CLICK_KEYS: RM_Wreckage_Tier_*
    public class RM_CompSalvageLoot : ThingComp
    {
        public RM_CompProperties_SalvageLoot Props => (RM_CompProperties_SalvageLoot)props;

        public override void PostDestroy(DestroyMode mode, Map previousMap)
        {
            base.PostDestroy(mode, previousMap);
            if (mode != DestroyMode.Deconstruct || previousMap == null)
            {
                return;
            }
            Pawn salvager = RM_SalvageContext.Salvager;
            ApplyHazard(salvager);
            PayMetal(previousMap);
            if (Props.noLoot || !RM_WreckageSettings.SalvageLootActive)
            {
                return;
            }
            IntVec3 cell = parent.Position;
            var loot = new List<Thing>();

            ThingSetMakerDef common = Props.CommonMaker;
            if (common != null)
            {
                loot.AddRange(common.root.Generate());
            }
            ThingSetMakerDef rare = Props.RareMaker;
            if (rare != null && Props.rareChance > 0f && Rand.Chance(RareChanceFor(salvager)))
            {
                loot.AddRange(rare.root.Generate());
            }
            if (Props.extraLoot != null)
            {
                loot.AddRange(Props.extraLoot.root.Generate());
            }

            float generosity = RM_WreckageSettings.lootGenerosity * RM_WreckageSettings.salvagePay;
            foreach (Thing t in loot)
            {
                t.stackCount = RM_WreckageKernel.ScaleStack(t.stackCount, t.def.stackLimit, generosity);
                GenPlace.TryPlaceThing(t, cell, previousMap, ThingPlaceMode.Near);
            }
        }

        // Salvage pays by the wreck's own metal too. The game drops the cost list times the fraction and never more, so what the
        // pay adds is laid beside it. A picked wreck has little metal left (its fraction is low), so it adds little.
        private void PayMetal(Map map)
        {
            float pay = RM_WreckageSettings.salvagePay;
            List<ThingDefCountClass> costs = pay > 1f && RM_WreckageSettings.SalvageLootActive ? parent.def.CostListAdjusted(parent.Stuff, false) : null;
            if (costs == null)
            {
                return;
            }
            foreach (ThingDefCountClass c in costs)
            {
                int left = RM_WreckageKernel.ExtraMetal(c.count, parent.def.resourcesFractionWhenDeconstructed, pay);
                while (left > 0)
                {
                    Thing t = ThingMaker.MakeThing(c.thingDef);
                    t.stackCount = Mathf.Min(left, c.thingDef.stackLimit);
                    left -= t.stackCount;
                    GenPlace.TryPlaceThing(t, parent.Position, map, ThingPlaceMode.Near);
                }
            }
        }

        // The salvager's dose (design §4 Wasteland "radiation on deconstruct"). ToxicBuildup is the
        // vanilla dose the Wasteland's own waste casks deal through tox gas, so it is scaled by
        // ToxicResistance exactly as gas exposure is. No pawn known (a debug destroy) = no dose.
        public void ApplyHazard(Pawn salvager)
        {
            if (Props.salvageHediff == null || salvager == null || salvager.Dead || !RM_WreckageSettings.wreckHazards)
            {
                return;
            }
            bool toxic = Props.salvageHediff == HediffDefOf.ToxicBuildup;
            float severity = RM_WreckageKernel.HazardDose(Props.salvageHediffSeverity, toxic, toxic ? salvager.GetStatValue(StatDefOf.ToxicResistance) : 0f);
            if (severity > 0f)
            {
                HealthUtility.AdjustSeverity(salvager, Props.salvageHediff, severity);
            }
        }

        // The rare-part chance scales with skill (owner ruling 2026-10-03, design §3c).
        // PROVISIONAL: reads Construction until RM_Salvaging exists (the scavenge
        // design's §4); 0.25x at level 0 rising to 2x at level 20, 1x near level 8.
        // No pawn known (a debug destroy) = 1x.
        public float RareChanceFor(Pawn salvager)
        {
            int level = 0;
            if (RM_WreckageSettings.skillScalesRare && salvager?.skills != null)
            {
                level = salvager.skills.GetSkill(SkillDefOf.Construction).Level;
            }
            return RM_WreckageKernel.RareChance(Props.rareChance, RM_WreckageSettings.skillScalesRare, salvager?.skills != null, level);
        }

        public override string CompInspectStringExtra()
        {
            if (!RM_WreckageSettings.SalvageLootActive)
            {
                return null;
            }
            if (Props.noLoot)
            {
                return "RM_Wreckage_InspectNothingInside".Translate().Resolve();
            }
            string s = ("RM_Wreckage_Pane_Wreck_" + Props.lootTier).Translate().Resolve();
            return PoisonsSalvager ? s + "\n" + "RM_Wreckage_Pane_Wreck_Poison".Translate().Resolve() : s;
        }

        private bool PoisonsSalvager => Props.salvageHediff != null && RM_WreckageSettings.wreckHazards;

        // The card names what the pane only shows: the tier, the dose and the odds.
        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            if (RM_WreckageSettings.SalvageLootActive)
            {
                string holds = Props.noLoot ? "RM_Wreckage_Card_Holds_Nothing".Translate().Resolve()
                    : ("RM_Wreckage_Tier_" + Props.lootTier).Translate().Resolve();
                yield return RM_PaneText.Row(parent, "RM_Wreckage_Card_Holds_Label".Translate(), holds,
                    "RM_Wreckage_Card_Holds_Report".Translate(), 0);
                if (!Props.noLoot && Props.rareChance > 0f && Props.RareMaker != null)
                {
                    string report = "RM_Wreckage_Card_Rare_Report".Translate().Resolve();
                    if (RM_WreckageSettings.skillScalesRare)
                    {
                        report += " " + "RM_Wreckage_Card_Rare_BySkill".Translate(
                            OneIn(RM_WreckageKernel.RareChance(Props.rareChance, true, true, 0)),
                            OneIn(RM_WreckageKernel.RareChance(Props.rareChance, true, true, SkillRecord.MaxLevel))).Resolve();
                    }
                    yield return RM_PaneText.Row(parent, "RM_Wreckage_Card_Rare_Label".Translate(),
                        "RM_Wreckage_Card_Rare_Value".Translate(OneIn(Props.rareChance)), report, 1);
                }
            }
            if (PoisonsSalvager)
            {
                yield return RM_PaneText.Row(parent, "RM_Wreckage_Card_Poison_Label".Translate(),
                    "RM_Wreckage_Card_Poison_Value".Translate(Props.salvageHediff.label), "RM_Wreckage_Card_Poison_Report".Translate(), 2);
            }
        }

        /// <summary>5% as "20", for "1 in 20".</summary>
        private static string OneIn(float chance)
        {
            return Mathf.Max(1, Mathf.RoundToInt(1f / chance)).ToString();
        }
    }

    // What a live proof reads and stages. Changes no rule.
    public static class RM_SalvageReadout
    {
        private static Dictionary<ThingDef, int> Items(Map map)
        {
            var n = new Dictionary<ThingDef, int>();
            foreach (Thing t in map.listerThings.AllThings)
            {
                if (t.def.category != ThingCategory.Item) continue;
                int had;
                n.TryGetValue(t.def, out had);
                n[t.def] = had + t.stackCount;
            }
            return n;
        }

        /// <summary>Strips so many wrecks of one def with care at this salvage pay, and says what lies there after: "def count;... value=silver".</summary>
        public static string Strip(string defName, string wrecks, string pay)
        {
            ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(defName);
            Map map = Find.CurrentMap;
            if (d == null || map == null) return "no def or no map: " + defName;
            float keep = RM_WreckageSettings.salvagePay;
            Dictionary<ThingDef, int> before = Items(map);
            int stripped = 0;
            try
            {
                RM_WreckageSettings.salvagePay = float.Parse(pay, System.Globalization.CultureInfo.InvariantCulture);
                for (int i = int.Parse(wrecks); i > 0; i--)
                {
                    IntVec3 at;
                    if (!CellFinder.TryFindRandomCell(map, c => GenAdj.OccupiedRect(c, Rot4.North, d.size).ExpandedBy(3).InBounds(map)
                        && GenAdj.OccupiedRect(c, Rot4.North, d.size).Cells.All(x => x.Standable(map) && x.GetEdifice(map) == null), out at)) continue;
                    GenSpawn.Spawn(d, at, map, Rot4.North).Destroy(DestroyMode.Deconstruct);
                    stripped++;
                }
            }
            finally { RM_WreckageSettings.salvagePay = keep; }
            string said = "";
            float value = 0f;
            foreach (KeyValuePair<ThingDef, int> k in Items(map))
            {
                int had;
                before.TryGetValue(k.Key, out had);
                if (k.Value == had) continue;
                said += k.Key.defName + " " + (k.Value - had) + ";";
                value += (k.Value - had) * k.Key.BaseMarketValue;
            }
            return "stripped=" + stripped + " pay=" + pay + " value=" + value.ToString("0") + " " + said;
        }
    }
}
