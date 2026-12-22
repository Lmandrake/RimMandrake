using System.Collections.Generic;
using System.Reflection;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FeverWood
{
    // ════════════════════════════════════════════════════════════════════
    // MOD_OPTIONS_RETROFIT_1 — Mod Settings for Fever Wood.
    //
    // Precedent: src/RimMandrake/Greentide/Source/RM_GreentideMod.cs.
    //
    // Deliberately thin, and that is a finding, not a shortcut: this build
    // (FEVERWOOD_RM_MOD_BUILD_1 steps 1-4) ships only the BiomeDef itself
    // plus its own workerClass. The F1/F2/F3/F5/F6/F7 hazard mechanics
    // (mirror pools, boughway network, the trunk, the mirror-list item, the
    // mirror-break incident) still live in mandrake.rm.environmentalhazards/
    // UtinniPatches, not in this mod — packaging them here is an explicitly
    // unmade call in the item file. A per-mechanic toggle for content this
    // mod does not ship would be a settings screen that lies (a checkbox
    // wired to nothing), so it is not built until that content actually
    // lands here. Only the one thing this mod controls gets a toggle.
    // ════════════════════════════════════════════════════════════════════
    public class RM_FeverWoodSettings : ModSettings
    {
        // PROVISIONAL (auto-decided 2026-10-09, FEVERWOOD_NATURAL_TOGGLE_1): the
        // naturalPlacementEnabled toggle was REMOVED. RM_FeverWood sets
        // generatesNaturally=false, so the toggle could never place the biome, and
        // natural worldgen is out permanently (owner, 2026-08-15).

        /// <summary>FEVERWOOD_TENTACLE_BESTIARY_1 master toggle. Off: no
        /// ambient tentacle limbs spawn at registered pools at all (the
        /// mirror pools, mirror-break and mirror-list mechanics from
        /// mandrake.rm.environmentalhazards are unaffected — this only
        /// gates the six Sekkulaath limb-types and the drive-off ladder).
        /// Default ON — matches shipped behavior.</summary>
        public static bool tentacleBestiaryEnabled = true;

        /// <summary>Mean ticks-to-event unit (hours) for an ordinary "1-2
        /// limbs emerge" ambient sighting, while no pool is on cooldown.
        /// INVENTED default: 6 — the design sheet rules the ladder's shape
        /// but names no ambient frequency; exposed here rather than
        /// hardcoded so a play-test can retune it without a rebuild.</summary>
        public static float tentacleAmbientMtbHours = 6f;

        /// <summary>FEVERWOOD_TENTACLE_SETPIECE_TUNING_1 master toggle for
        /// the distinct "Great Emergence" set-piece (§2b row 3 — a large
        /// pool, many limbs, and the eye together, replacing the eye's
        /// prior placeholder involvement in the ordinary roll). Off: Bloom
        /// never spawns at all on this map — no lone-eye fallback, since
        /// the ordinary roll no longer carries it either. Default ON.</summary>
        public static bool tentacleGreatEmergenceEnabled = true;

        /// <summary>"Large pool" half of the detection threshold: minimum
        /// registered pool-cell count on the map. INVENTED default: 24 —
        /// no number is given in the design sheet; exposed for retuning
        /// against the map's real pool sizes without a rebuild.</summary>
        public static int tentacleGreatEmergencePoolSizeThreshold = 24;

        /// <summary>"Many limbs" half of the detection threshold: ordinary
        /// ambient encounters that must accumulate on this map (§6d:
        /// "every ordinary encounter... is a deposit toward its big one")
        /// before the Great Emergence becomes eligible at all. Resets to 0
        /// once a Great Emergence fires. INVENTED default: 6.</summary>
        public static int tentacleGreatEmergencePressureThreshold = 6;

        /// <summary>Chance, once eligible, that a successful ordinary roll
        /// escalates into the Great Emergence instead. Owner ruling
        /// 2026-09-29: "roughly the current odds, ~1/50" — default 0.02,
        /// matching the retired placeholder's ~1.9% (2-of-105) Bloom
        /// weight in magnitude.</summary>
        public static float tentacleGreatEmergenceChance = 0.02f;

        /// <summary>How many ordinary limbs spawn together with the eye
        /// when the Great Emergence fires ("many tentacles," owner
        /// verbatim). INVENTED default: 3-5.</summary>
        public static int tentacleGreatEmergenceMinLimbs = 3;
        public static int tentacleGreatEmergenceMaxLimbs = 5;

        /// <summary>DESIGN_PASS FV-1: the pool breathes. On: a limb that is not driven off sinks back on its
        /// own after tentacleLimbLingerHours (porters keep their own deposit exit). Off: limbs stand until
        /// driven off, the pre-FV-1 behaviour. PROVISIONAL default: on, 12 in-game hours.</summary>
        public static bool tentacleLimbLingerEnabled = true;
        public static float tentacleLimbLingerHours = 12f;

        /// <summary>DESIGN_PASS FV-1: most limbs (any kind) that may be up on one map before an ordinary
        /// emergence is held back; 0 = no cap. The Great Emergence ignores it. PROVISIONAL default: 6.</summary>
        public static int tentacleLiveLimbCap = 6;

        /// <summary>FEVERWOOD_TENTACLE_SETPIECE_TUNING_1 §6f master toggle
        /// for the free-tier Uranium suppression route (RM_RadioactiveSuppressant,
        /// crafted from vanilla Uranium). Off: the item and its recipe still
        /// exist, but using one at a registered pool does nothing — the
        /// same "inert, not a working feature" posture as this mod's other
        /// toggles. Default ON.</summary>
        public static bool tentacleUraniumSuppressionEnabled = true;
        /// <summary>FOUL_POOL_SUPPRESSION_SCOPE_1. PROVISIONAL (auto-decided 2026-10-09): fouling a pool
        /// withdraws every limb already up and also holds back fire-forced (oil-boil) emergences while it lasts.
        /// Off: fouling only stops new ambient spawns, as before.</summary>
        public static bool foulingWithdrawsLimbs = true;
        /// <summary>FEVERWOOD_WATER_TOPOLOGY_SERVICE_1: the Great Emergence's pool-size threshold is read against one
        /// connected pool, and it rises there. Off: the map-wide registered-cell count, any cell.</summary>
        public static bool tentaclePoolsAreClusters = true;

        /// <summary>How many RM_RadioactiveSuppressant charges one "foul
        /// the pool" job consumes. INVENTED default: 5.</summary>
        public static int tentacleUraniumSuppressantAmountPerUse = 5;

        /// <summary>Suppression duration once a pool is fouled — "several
        /// days" per §6f, unset exactly. INVENTED default: 5 days. Also
        /// dampens the treasure trickle (RM_Corvath via the Porter), since
        /// both ride the same blockedUntilTick gate — see
        /// RM_MapComponent_TentacleWatch.SuppressPoolWithRadioactiveMaterial's
        /// own header for why that is the chosen (not incidental) shape.</summary>
        public static float tentacleUraniumSuppressionDurationDays = 5f;

        /// <summary>FEVERWOOD_DIANOGA_PRISON_1 master toggle. Off: the
        /// prison tank still exists as a plain inert building (buildable,
        /// deconstructible) but its RM_CompCapturedSpecimen never produces,
        /// never teaches, and never escapes — the safest "all-off degrades
        /// gracefully" reading, since silently disabling the BUILDING would
        /// strand a colony's already-placed tank. Default ON.</summary>
        public static bool sekkulaathTankEnabled = true;

        /// <summary>Global multiplier on both escape triggers (neglect MTB
        /// and damage-threshold per-hit chance) — lower is MORE escape-prone.
        /// Exposed because every one of those numbers is this build's own
        /// INVENTED placeholder (see FEVERWOOD_DIANOGA_TANK_TUNING_1), and a
        /// play-test should be able to retune risk without a rebuild.
        /// Default 1.0 — matches shipped behavior.</summary>
        public static float sekkulaathEscapeRiskMultiplier = 1f;

        /// <summary>FEVERWOOD_OIL_BOIL_WEATHER_1: hot still days boil the seep oil into a flammable haze.</summary>
        public static bool oilBoilEnabled = true;
        public static float oilBoilMinTempC = 35f;
        public static float oilBoilCommonalityMultiplier = 1f;
        public static float oilBoilYieldMultiplier = 2f;
        public static float oilBoilFlashRadius = 8f;
        public static bool oilBoilWakesDeep = true;

        /// <summary>FEVERWOOD_SAP_SUCKER_MISHANDLE_HOOK_1 toggle. On: a
        /// failed taming attempt on a vaulm, drommath or ollareth triggers
        /// its refusal (seal / swell / scream) exactly as taking damage does.
        /// Off: only damage triggers it. Default ON — matches shipped
        /// behavior.</summary>
        public static bool sapSuckerMishandleRefusalEnabled = true;

        /// <summary>FEVERWOOD_RM_CAST_COMPLETION_1: the silloch's bark wait-ambush
        /// (RM_CompSillochAmbush). Off: it is an ordinary wandering animal that
        /// never strikes unprovoked. Default ON.</summary>
        public static bool sillochAmbushEnabled = true;

        /// <summary>FEVERWOOD_RM_CAST_COMPLETION_1: the brathek eats living trees
        /// (its wood-pulp diet; RM_BrathekBoring). It never damages walls,
        /// buildings or boughways in this build. Off: it grazes like any other
        /// animal. Default ON.</summary>
        public static bool brathekBoresWood = true;

        /// <summary>FEVERWOOD_BROOD_RANSOM_1 master toggle. Off: the tank has no
        /// "Return to the deep" gizmo, a young-cask cannot be opened, no gift is
        /// ever set down and traders neither stock nor buy young-casks. Default ON.</summary>
        public static bool broodRansomEnabled = true;

        /// <summary>Chance an exotic trader carries one young-cask. INVENTED
        /// default 0.1 ("rarely").</summary>
        public static float broodCaskTraderStockChance = 0.1f;
        // FEVERWOOD_BROOD_RANSOM_1 §5: goodwill a town loses when its display tank's young is freed. INVENTED.
        public static int broodDisplayTankGoodwillLoss = 50;

        /// <summary>Per-gift weight multipliers over RM_DeepGiftLoot, keyed by
        /// the gift's defName (absent = 1, 0 = never).</summary>
        public static Dictionary<string, float> broodGiftWeightMultipliers = new Dictionary<string, float>();

        public override void ExposeData()
        {
            RimMandrake.Shared.PatchApplier.BeforeExpose();
            base.ExposeData();
            Scribe_Values.Look(ref tentacleBestiaryEnabled, "tentacleBestiaryEnabled", true);
            Scribe_Values.Look(ref foulingWithdrawsLimbs, "foulingWithdrawsLimbs", true);
            Scribe_Values.Look(ref tentaclePoolsAreClusters, "tentaclePoolsAreClusters", true);
            Scribe_Values.Look(ref tentacleAmbientMtbHours, "tentacleAmbientMtbHours", 6f);
            Scribe_Values.Look(ref tentacleGreatEmergenceEnabled, "tentacleGreatEmergenceEnabled", true);
            Scribe_Values.Look(ref tentacleGreatEmergencePoolSizeThreshold, "tentacleGreatEmergencePoolSizeThreshold", 24);
            Scribe_Values.Look(ref tentacleGreatEmergencePressureThreshold, "tentacleGreatEmergencePressureThreshold", 6);
            Scribe_Values.Look(ref tentacleGreatEmergenceChance, "tentacleGreatEmergenceChance", 0.02f);
            Scribe_Values.Look(ref tentacleGreatEmergenceMinLimbs, "tentacleGreatEmergenceMinLimbs", 3);
            Scribe_Values.Look(ref tentacleGreatEmergenceMaxLimbs, "tentacleGreatEmergenceMaxLimbs", 5);
            Scribe_Values.Look(ref tentacleLimbLingerEnabled, "tentacleLimbLingerEnabled", true);
            Scribe_Values.Look(ref tentacleLimbLingerHours, "tentacleLimbLingerHours", 12f);
            Scribe_Values.Look(ref tentacleLiveLimbCap, "tentacleLiveLimbCap", 6);
            Scribe_Values.Look(ref tentacleUraniumSuppressionEnabled, "tentacleUraniumSuppressionEnabled", true);
            Scribe_Values.Look(ref tentacleUraniumSuppressantAmountPerUse, "tentacleUraniumSuppressantAmountPerUse", 5);
            Scribe_Values.Look(ref tentacleUraniumSuppressionDurationDays, "tentacleUraniumSuppressionDurationDays", 5f);
            Scribe_Values.Look(ref sekkulaathTankEnabled, "sekkulaathTankEnabled", true);
            Scribe_Values.Look(ref sekkulaathEscapeRiskMultiplier, "sekkulaathEscapeRiskMultiplier", 1f);
            Scribe_Values.Look(ref sapSuckerMishandleRefusalEnabled, "sapSuckerMishandleRefusalEnabled", true);
            Scribe_Values.Look(ref sillochAmbushEnabled, "sillochAmbushEnabled", true);
            Scribe_Values.Look(ref brathekBoresWood, "brathekBoresWood", true);
            Scribe_Values.Look(ref oilBoilEnabled, "oilBoilEnabled", true);
            Scribe_Values.Look(ref oilBoilMinTempC, "oilBoilMinTempC", 35f);
            Scribe_Values.Look(ref oilBoilCommonalityMultiplier, "oilBoilCommonalityMultiplier", 1f);
            Scribe_Values.Look(ref oilBoilYieldMultiplier, "oilBoilYieldMultiplier", 2f);
            Scribe_Values.Look(ref oilBoilFlashRadius, "oilBoilFlashRadius", 8f);
            Scribe_Values.Look(ref oilBoilWakesDeep, "oilBoilWakesDeep", true);
            Scribe_Values.Look(ref broodRansomEnabled, "broodRansomEnabled", true);
            Scribe_Values.Look(ref broodCaskTraderStockChance, "broodCaskTraderStockChance", 0.1f);
            Scribe_Values.Look(ref broodDisplayTankGoodwillLoss, "broodDisplayTankGoodwillLoss", 50);
            Scribe_Collections.Look(ref broodGiftWeightMultipliers, "broodGiftWeightMultipliers", LookMode.Value, LookMode.Value);
            if (broodGiftWeightMultipliers == null)
            {
                broodGiftWeightMultipliers = new Dictionary<string, float>();
            }
            RimMandrake.Shared.PatchApplier.AfterExpose();
        }

        private static Vector2 scroll;
        private static float viewHeight = 2000f;

        public void DoWindowContents(Rect inRect)
        {
            Rect view = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(viewHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scroll, view);
            Listing_Standard list = new Listing_Standard { ColumnWidth = view.width, maxOneColumn = true };
            list.Begin(view);
            RimMandrake.Shared.PatchApplier.DrawNotice(list);
            searchQuery = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);

            if (Group(list, "Tentacle bestiary and sinking", RimMandrake.Shared.SettingScope.Now, new[] { "tentacleBestiaryEnabled", "tentacleAmbientMtbHours", "tentacleLimbLingerEnabled", "tentacleLimbLingerHours", "tentacleLiveLimbCap" }))
            {
                list.CheckboxLabeled("Sekkulaath tentacle bestiary", ref tentacleBestiaryEnabled,
                    "Six pseudo-species tentacle limbs (feeler, snare, lash, porter, sentinel, bloom) "
                  + "emerge ambiently at registered mirror pools and can be driven off, severed for a "
                  + "harvestable body, or — rarely — permanently cleared from a map. Off: no limbs ever "
                  + "spawn; a map already carrying spawned limbs is unaffected until they next retreat.");
                list.Label("Ambient sighting frequency (mean hours, lower = more often): "
                    + tentacleAmbientMtbHours.ToString("0.0"));
                tentacleAmbientMtbHours = list.Slider(tentacleAmbientMtbHours, 1f, 24f);
                list.CheckboxLabeled("Limbs sink back on their own", ref tentacleLimbLingerEnabled,
                    "On: a limb nobody drives off slides back under the water after its linger time, so the "
                  + "pools breathe: limbs rise, wait and sink. A sentinel sinking lets the crown chorus resume. "
                  + "Porters keep their own exit. Off: limbs stand until driven off or severed.");
                list.Label("Linger time before an undisturbed limb sinks (hours): " + tentacleLimbLingerHours.ToString("0"));
                tentacleLimbLingerHours = list.Slider(tentacleLimbLingerHours, 1f, 72f);
                list.Label("Most limbs up on one map at once (0 = no cap; the Great Emergence ignores it): " + tentacleLiveLimbCap);
                tentacleLiveLimbCap = (int)list.Slider(tentacleLiveLimbCap, 0f, 20f);
                list.GapLine();
            }

            if (Group(list, "The Great Emergence (rare set-piece)", RimMandrake.Shared.SettingScope.NextPulse, new[] { "tentacleGreatEmergenceEnabled", "tentacleGreatEmergencePoolSizeThreshold", "tentaclePoolsAreClusters", "tentacleGreatEmergencePressureThreshold", "tentacleGreatEmergenceChance", "tentacleGreatEmergenceMinLimbs", "tentacleGreatEmergenceMaxLimbs" }))
            {
                list.CheckboxLabeled("The Great Emergence (rare set-piece)", ref tentacleGreatEmergenceEnabled,
                    "A large pool under real pressure can, rarely, erupt into a distinct and much bigger "
                  + "attack: several limbs rising together with the eye itself. Driving off or killing the "
                  + "eye ends the whole attack. There is no protection against this beyond seeing it coming "
                  + "— no maturity gate, no wealth floor. Off: the eye never spawns on this map at all.");
                list.Label("Pool must register at least this many connected water cells: " + tentacleGreatEmergencePoolSizeThreshold);
                tentacleGreatEmergencePoolSizeThreshold = (int)list.Slider(tentacleGreatEmergencePoolSizeThreshold, 4f, 80f);
                list.CheckboxLabeled("Pool size means one connected pool", ref tentaclePoolsAreClusters,
                    "On: the threshold above must be met by a single connected pool, and the Great Emergence rises there. "
                  + "Off: all registered water on the map is counted together, so many small ponds can qualify.");
                list.Label("Ordinary encounters that must accumulate at a qualifying pool first: " + tentacleGreatEmergencePressureThreshold);
                tentacleGreatEmergencePressureThreshold = (int)list.Slider(tentacleGreatEmergencePressureThreshold, 0f, 30f);
                list.Label("Chance per roll, once eligible, that it fires (roughly 1/50 by default): "
                    + tentacleGreatEmergenceChance.ToString("0.000"));
                tentacleGreatEmergenceChance = list.Slider(tentacleGreatEmergenceChance, 0f, 0.25f);
                list.Label("Limbs that rise alongside the eye: " + tentacleGreatEmergenceMinLimbs + " - " + tentacleGreatEmergenceMaxLimbs);
                tentacleGreatEmergenceMinLimbs = (int)list.Slider(tentacleGreatEmergenceMinLimbs, 1f, 10f);
                tentacleGreatEmergenceMaxLimbs = (int)list.Slider(tentacleGreatEmergenceMaxLimbs, 1f, 10f);
                list.GapLine();
            }

            if (Group(list, "Uranium suppression", RimMandrake.Shared.SettingScope.Now, new[] { "tentacleUraniumSuppressionEnabled", "tentacleUraniumSuppressantAmountPerUse", "tentacleUraniumSuppressionDurationDays", "foulingWithdrawsLimbs" }))
            {
                list.CheckboxLabeled("Uranium suppression (free-tier route)", ref tentacleUraniumSuppressionEnabled,
                    "A colonist can craft a radioactive suppressant charge from vanilla Uranium and use it to "
                  + "foul a registered pool, driving whatever lives beneath it down for several days — no "
                  + "hostile encounters and no treasure trickle from that pool while it lasts. Off: the item "
                  + "and recipe still exist, but using one does nothing.");
                list.Label("Charges consumed per use: " + tentacleUraniumSuppressantAmountPerUse);
                tentacleUraniumSuppressantAmountPerUse = (int)list.Slider(tentacleUraniumSuppressantAmountPerUse, 1f, 20f);
                list.Label("Suppression duration (days): " + tentacleUraniumSuppressionDurationDays.ToString("0.0"));
                tentacleUraniumSuppressionDurationDays = list.Slider(tentacleUraniumSuppressionDurationDays, 0.5f, 30f);
                list.CheckboxLabeled("Fouling withdraws limbs already up", ref foulingWithdrawsLimbs,
                    "On: fouling a pool drives every tentacle already up back under the water, and even a burning "
                  + "pool edge cannot raise one while the fouling lasts. Off: fouling only stops new limbs rising "
                  + "on their own; limbs already up stay, and fire can still force one up.");
                list.GapLine();
            }

            if (Group(list, "Sekkulaath prison tank", RimMandrake.Shared.SettingScope.Now, new[] { "sekkulaathTankEnabled", "sekkulaathEscapeRiskMultiplier" }))
            {
                list.CheckboxLabeled("Sekkulaath prison tank", ref sekkulaathTankEnabled,
                    "A buildable containment cell that teaches, produces, and can get out. Off: the "
                  + "tank can still be built, but it never produces, never teaches, and its occupant "
                  + "never escapes — an inert box, not a working feature.");
                list.Label("Escape risk multiplier (lower = more escape-prone): "
                    + sekkulaathEscapeRiskMultiplier.ToString("0.00"));
                sekkulaathEscapeRiskMultiplier = list.Slider(sekkulaathEscapeRiskMultiplier, 0.25f, 4f);
                list.GapLine();
            }

            if (Group(list, "Sap-suckers, silloch and brathek", RimMandrake.Shared.SettingScope.Now, new[] { "sapSuckerMishandleRefusalEnabled", "sillochAmbushEnabled", "brathekBoresWood" }))
            {
                list.CheckboxLabeled("Sap-suckers refuse a failed taming attempt", ref sapSuckerMishandleRefusalEnabled,
                    "On: a failed attempt to tame a vaulm, drommath or ollareth sets off its refusal — the vaulm "
                  + "seals itself, the drommath swells, the ollareth screams — just as being hurt does. Off: only "
                  + "being hurt sets it off.");
                list.CheckboxLabeled("Silloch ambush from the bark", ref sillochAmbushEnabled,
                    "On: a silloch presses itself against a tree trunk and waits, and strikes any small creature (or "
                  + "person) that steps right beside it. It never chases: once the victim gets a few steps clear, it lets "
                  + "go. Off: it wanders like an ordinary animal and never strikes unprovoked.");
                list.CheckboxLabeled("Brathek bores into living wood", ref brathekBoresWood,
                    "On: a brathek eats living trees as well as ground cover, so a grove with brathek in it slowly thins. "
                  + "It never digs through walls, buildings or boughways. Off: it grazes like any other animal.");
                list.GapLine();
            }

            if (Group(list, "Oil boil weather", RimMandrake.Shared.SettingScope.NextPulse, new[] { "oilBoilEnabled", "oilBoilMinTempC", "oilBoilCommonalityMultiplier" }))
            {
                list.CheckboxLabeled("Oil boil weather", ref oilBoilEnabled,
                    "On hot, still days the seep oil boils off the ground into a low haze. While it lasts seepril yield "
                  + "more seep oil, and the haze is fuel: a shot fired from or landing in it, a fire or a burning creature in "
                  + "it, or a dry-lightning strike flashes fire along the haze, which then burns off. The crown (boughway, "
                  + "bough-soil, stilt platforms) and roofed ground stay clear. Melee never sparks it. Off: the weather never comes.");
                list.Label("Only at or above this outdoor temperature: " + oilBoilMinTempC.ToString("0") + " C");
                oilBoilMinTempC = list.Slider(oilBoilMinTempC, 20f, 60f);
                list.Label("How often, against the biome's other weather: " + oilBoilCommonalityMultiplier.ToString("0.0") + "x");
                oilBoilCommonalityMultiplier = list.Slider(oilBoilCommonalityMultiplier, 0f, 5f);
                list.GapLine();
            }

            if (Group(list, "Oil boil: yield and flash", RimMandrake.Shared.SettingScope.Now, new[] { "oilBoilYieldMultiplier", "oilBoilFlashRadius", "oilBoilWakesDeep" }))
            {
                list.Label("Seepril yield while boiling: " + oilBoilYieldMultiplier.ToString("0.0") + "x");
                oilBoilYieldMultiplier = list.Slider(oilBoilYieldMultiplier, 1f, 4f);
                list.Label("How far a flash runs along the haze: " + oilBoilFlashRadius.ToString("0") + " cells");
                oilBoilFlashRadius = list.Slider(oilBoilFlashRadius, 2f, 20f);
                list.CheckboxLabeled("A flash at a pool's edge wakes the deep", ref oilBoilWakesDeep,
                    "On: if the fire reaches a cell beside a pool, tentacles rise there (an ordinary emergence, never the "
                  + "Great Emergence). Off: the fire burns and the deep sleeps on.");
                list.GapLine();
            }

            if (Group(list, "Brood ransom", RimMandrake.Shared.SettingScope.Now, new[] { "broodRansomEnabled" }))
            {
                list.CheckboxLabeled("The ransom of its young", ref broodRansomEnabled,
                    "The small tentacled things kept in prison tanks are the deep's own young. Return one to a Fever Wood "
                  + "pool (the tank's 'Return to the deep', or open a young-cask at the water's edge) and within the hour "
                  + "the deep sets down one great gift from the very bottom. Any other water: it settles in and nothing "
                  + "answers. Off: none of this happens.");
                list.GapLine();
            }

            if (Group(list, "Brood ransom: casks, goodwill and gifts", RimMandrake.Shared.SettingScope.NextPulse, new[] { "broodCaskTraderStockChance", "broodDisplayTankGoodwillLoss", "broodGiftWeightMultipliers" }))
            {
                list.Label("Chance an exotic trader carries a young-cask: " + broodCaskTraderStockChance.ToString("0.00"));
                broodCaskTraderStockChance = list.Slider(broodCaskTraderStockChance, 0f, 1f);
                list.Label("Goodwill a town loses when you free the young from its display tank: " + broodDisplayTankGoodwillLoss);
                broodDisplayTankGoodwillLoss = Mathf.RoundToInt(list.Slider(broodDisplayTankGoodwillLoss, 0f, 100f));
                RM_DeepGiftTableDef gifts = DefDatabase<RM_DeepGiftTableDef>.GetNamedSilentFail(RM_DeepGift.TableDefName);
                if (gifts != null)
                {
                    list.Label("Gift weights (x base weight; 0 = never):");
                    foreach (RM_DeepGiftEntry e in gifts.entries)
                    {
                        if (e.thing == null)
                        {
                            continue;
                        }
                        float m = broodGiftWeightMultipliers.TryGetValue(e.thing.defName, out float v) ? v : 1f;
                        list.Label("  " + e.thing.LabelCap + ": x" + m.ToString("0.0"));
                        broodGiftWeightMultipliers[e.thing.defName] = list.Slider(m, 0f, 5f);
                    }
                }
                list.GapLine();
            }

            viewHeight = list.CurHeight + 20f;
            list.End();
            Widgets.EndScrollView();
        }

        // MOD_OPTIONS_RETROFIT_1: shipped value of every public static bool/float/int setting, read from the field
        // initialisers. MUST stay the LAST static field initialiser in this class (C# runs them in textual order).
        private static readonly Dictionary<string, object> shippedDefaults = SnapshotDefaults();

        private static Dictionary<string, object> SnapshotDefaults()
        {
            var d = new Dictionary<string, object>();
            foreach (FieldInfo f in typeof(RM_FeverWoodSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
                if (f.FieldType == typeof(bool) || f.FieldType == typeof(float) || f.FieldType == typeof(int))
                    d[f.Name] = f.GetValue(null);
            return d;
        }

        public static void ResetFields(string[] names)
        {
            foreach (string n in names)
            {
                if (n == "broodGiftWeightMultipliers") { broodGiftWeightMultipliers = new Dictionary<string, float>(); continue; }
                FieldInfo f = typeof(RM_FeverWoodSettings).GetField(n, BindingFlags.Public | BindingFlags.Static);
                if (f != null && shippedDefaults.TryGetValue(n, out object v)) f.SetValue(null, v);
            }
        }

        private static string searchQuery = "";
        private static readonly HashSet<string> collapsedSections = new HashSet<string>();

        /// <summary>Section header (click to collapse), a scope tag line, and a per-section reset. Returns whether the controls
        /// should draw. Scope AUDITED per setting against its read site (2026-10-10): ambient limb rolls, tank, sap-sucker
        /// and silloch comps and the yield/flash hooks are read by a tick, comp, job or patch, so [now]; the Great Emergence
        /// and the brood gifts and trader stock are read when the roll, raid or quest fires, so [next pulse];
        /// the oil boil weather table is rebuilt when the window closes and bites at the next weather change, so [next pulse].</summary>
        private static bool Group(Listing_Standard list, string title, RimMandrake.Shared.SettingScope scope, string[] names, string tagOverride = null)
        {
            bool searching = !string.IsNullOrWhiteSpace(searchQuery);
            if (searching)
            {
                bool hit = RimMandrake.Shared.SettingsKitCore.Matches(title, searchQuery);
                foreach (string n in names) if (!hit && RimMandrake.Shared.SettingsKitCore.Matches(n, searchQuery)) hit = true;
                if (!hit) return false;
            }
            bool open = searching || !collapsedSections.Contains(title);
            Text.Font = GameFont.Medium;
            if (list.ButtonText((open ? "- " : "+ ") + title))
            {
                if (!collapsedSections.Remove(title)) collapsedSections.Add(title);
            }
            Text.Font = GameFont.Small;
            if (!open) return false;
            list.Label((tagOverride ?? RimMandrake.Shared.SettingsKitCore.ScopeTag(scope)) + (tagOverride != null
                ? " changes take effect the next time the game starts or loads"
                : scope == RimMandrake.Shared.SettingScope.NewMapsOnly ? " changes only affect maps (or planets) generated afterwards"
                : scope == RimMandrake.Shared.SettingScope.NextPulse ? " changes apply the next time it is rolled or offered"
                : " changes apply to what is on the map now"));
            RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => ResetFields(names));
            return true;
        }
    }

    public class RM_FeverWoodMod : Mod
    {
        public static RM_FeverWoodSettings settings;

        public RM_FeverWoodMod(ModContentPack content) : base(content)
        {
            settings = GetSettings<RM_FeverWoodSettings>();
            // FEVERWOOD_SAP_SUCKER_MISHANDLE_HOOK_1 — this mod's only Harmony
            // patch so far (RM_Patch_SapSuckerMishandle).
            RimMandrake.Shared.PatchApplier.Apply(new HarmonyLib.Harmony("mandrake.rm.feverwood"), typeof(RM_FeverWoodMod).Assembly, "RimMandrake.FeverWood");
        }

        public override void WriteSettings()
        {
            base.WriteSettings();
            RM_OilBoil.ApplySettings();
            RM_BrathekBoring.ApplySettings();
        }

        public override string SettingsCategory()
        {
            return "Fever Wood";
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            settings.DoWindowContents(inRect);
        }
    }
}
