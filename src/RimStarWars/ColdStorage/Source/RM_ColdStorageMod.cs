using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;
using Verse;

namespace RimMandrake.StarWars.ColdStorage
{
    // Mod Settings for Cold Storage (design/RimStarWars/cold_storage_line_2026-10-26.md §6).
    // Defaults are the shipped behaviour. With every switch off, cooling units are plain shelves, stasis units are plain
    // shelves, sealed goods keep without aging, and every station stays buildable: the game degrades to vanilla storage.
    // Per-unit switches (build menu, burn fuel instead of power) and the wall-unit switches (blocks light, airtight)
    // came with the unit ladder (COLD_STORAGE_COOLERS_BUILD_RSW_LADDER).
    public class RM_ColdStorageSettings : ModSettings
    {
        // Engine
        public static bool chillEnabled = true;
        public static bool stasisEnabled = true;
        public static bool stasisFlickerEnabled = true;
        public static bool sealAgingEnabled = true;

        // Rates
        public static float powerDrawMultiplier = 1f;     // 0.25 - 3
        public static float insulationMultiplier = 1f;    // 0.25 - 4; higher = an unpowered unit warms slower
        public static float agingTimeMultiplier = 1f;     // 0.25 - 4
        public static float sealFailureMultiplier = 1f;   // 0 - 3; 0 = sealed goods never ruin

        // Methods: off hides the station and its recipes. Next-version extras default off.
        public static bool methodResin = true;
        public static bool methodSandDry = false;
        public static bool methodBrine = false;
        public static bool methodEvaporativeCrock = false;
        public static bool methodSaltCrust = false;
        public static bool methodFrostAging = false;

        // Seals line stations
        public static float resinTapRateMultiplier = 1f; // 0 - 3; 0 = taps draw nothing
        public static float sandDryMinTemp = 35f;        // 15 - 50 C outdoors before a sand-drying box works

        // Behaviour
        public static bool unitsActAsHoppers = true;
        public static bool showClimateReadout = true;

        // Carbon-freezing press (moved from Cuisine with RSW_CarbonFreezing.xml)
        public const float DefaultCarbonShockChance = 0.05f;
        public static bool carbonPressEnabled = true;
        public static float carbonShockChance = DefaultCarbonShockChance; // 0 - 0.5, per meal thawed

        // Wall units (a unit with wallMounted: true). Applied at once, to built units too (ColdStorageStartup.ApplyWallFlags).
        public static bool wallUnitsBlockLight = false;
        public static bool wallUnitsAirtight = true;

        // Per unit, by defName. Disabled units leave the build menu (built ones keep working). Fuel units burn their
        // fuelAlternative instead of drawing power; that swaps the unit's comps, so it applies after a restart.
        public static List<string> disabledUnits = new List<string> { "RSW_DrinksChiller" };
        public static List<string> fuelUnits = new List<string>();

        public static bool IsNextVersionUnit(ThingDef def)
        {
            return def != null && def.defName == "RSW_DrinksChiller";
        }

        public static bool UnitEnabled(ThingDef def)
        {
            return def == null || disabledUnits == null || !disabledUnits.Contains(def.defName);
        }

        public static bool UnitBurnsFuel(ThingDef def)
        {
            return def != null && fuelUnits != null && fuelUnits.Contains(def.defName);
        }

        private static void Toggle(List<string> set, string defName, bool on)
        {
            if (on && !set.Contains(defName))
            {
                set.Add(defName);
            }
            else if (!on)
            {
                set.Remove(defName);
            }
        }

        public override void ExposeData()
        {
            RimMandrake.Shared.PatchApplier.BeforeExpose();
            base.ExposeData();
            Scribe_Values.Look(ref chillEnabled, "chillEnabled", true);
            Scribe_Values.Look(ref stasisEnabled, "stasisEnabled", true);
            Scribe_Values.Look(ref stasisFlickerEnabled, "stasisFlickerEnabled", true);
            Scribe_Values.Look(ref sealAgingEnabled, "sealAgingEnabled", true);
            Scribe_Values.Look(ref powerDrawMultiplier, "powerDrawMultiplier", 1f);
            Scribe_Values.Look(ref insulationMultiplier, "insulationMultiplier", 1f);
            Scribe_Values.Look(ref agingTimeMultiplier, "agingTimeMultiplier", 1f);
            Scribe_Values.Look(ref sealFailureMultiplier, "sealFailureMultiplier", 1f);
            Scribe_Values.Look(ref methodResin, "methodResin", true);
            Scribe_Values.Look(ref methodSandDry, "methodSandDry", false);
            Scribe_Values.Look(ref methodBrine, "methodBrine", false);
            Scribe_Values.Look(ref methodEvaporativeCrock, "methodEvaporativeCrock", false);
            Scribe_Values.Look(ref methodSaltCrust, "methodSaltCrust", false);
            Scribe_Values.Look(ref methodFrostAging, "methodFrostAging", false);
            Scribe_Values.Look(ref resinTapRateMultiplier, "resinTapRateMultiplier", 1f);
            Scribe_Values.Look(ref sandDryMinTemp, "sandDryMinTemp", 35f);
            Scribe_Values.Look(ref unitsActAsHoppers, "unitsActAsHoppers", true);
            Scribe_Values.Look(ref showClimateReadout, "showClimateReadout", true);
            Scribe_Values.Look(ref carbonPressEnabled, "carbonPressEnabled", true);
            Scribe_Values.Look(ref carbonShockChance, "carbonShockChance", DefaultCarbonShockChance);
            carbonShockChance = Mathf.Clamp(carbonShockChance, 0f, 0.5f);
            Scribe_Values.Look(ref wallUnitsBlockLight, "wallUnitsBlockLight", false);
            Scribe_Values.Look(ref wallUnitsAirtight, "wallUnitsAirtight", true);
            Scribe_Collections.Look(ref disabledUnits, "disabledUnits", LookMode.Value);
            Scribe_Collections.Look(ref fuelUnits, "fuelUnits", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars || Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                disabledUnits = disabledUnits ?? new List<string> { "RSW_DrinksChiller" };
                fuelUnits = fuelUnits ?? new List<string>();
            }
            RimMandrake.Shared.PatchApplier.AfterExpose();
        }

        public static void ResetToDefaults()
        {
            chillEnabled = true;
            stasisEnabled = true;
            stasisFlickerEnabled = true;
            sealAgingEnabled = true;
            powerDrawMultiplier = 1f;
            insulationMultiplier = 1f;
            agingTimeMultiplier = 1f;
            sealFailureMultiplier = 1f;
            methodResin = true;
            methodSandDry = false;
            methodBrine = false;
            methodEvaporativeCrock = false;
            methodSaltCrust = false;
            methodFrostAging = false;
            resinTapRateMultiplier = 1f;
            sandDryMinTemp = 35f;
            unitsActAsHoppers = true;
            showClimateReadout = true;
            carbonPressEnabled = true;
            carbonShockChance = DefaultCarbonShockChance;
            wallUnitsBlockLight = false;
            wallUnitsAirtight = true;
            disabledUnits = new List<string> { "RSW_DrinksChiller" };
            fuelUnits = new List<string>();
        }

        /// <summary>Whether a gated station or recipe is available under the current settings.</summary>
        public static bool GateOpen(ColdStorageGate gate)
        {
            switch (gate)
            {
                case ColdStorageGate.Resin: return methodResin;
                case ColdStorageGate.SandDry: return methodSandDry;
                case ColdStorageGate.Brine: return methodBrine;
                case ColdStorageGate.EvaporativeCrock: return methodEvaporativeCrock;
                case ColdStorageGate.SaltCrust: return methodSaltCrust;
                case ColdStorageGate.FrostAging: return methodFrostAging;
                default: return true;
            }
        }

        private static Vector2 scroll;
        private static float viewHeight = 900f;

        private static void Slider(Listing_Standard list, string key, ref float value, float min, float max)
        {
            list.Label(key.Translate(value.ToString("0.00")));
            value = Mathf.Round(list.Slider(value, min, max) * 20f) / 20f;
        }

        public static void Draw(Rect inRect)
        {
            Rect view = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(viewHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scroll, view);
            // maxOneColumn is load-bearing: without it the overflow wraps into a hidden second column.
            Listing_Standard list = new Listing_Standard { ColumnWidth = view.width, maxOneColumn = true };
            list.Begin(view);
            RimMandrake.Shared.PatchApplier.DrawNotice(list);

            Text.Font = GameFont.Medium;
            list.Label("RM_ColdStorage_SettingsEngine".Translate());
            Text.Font = GameFont.Small;
            list.Label("RM_ColdStorage_SettingsAppliesNow".Translate());
            list.CheckboxLabeled("RM_ColdStorage_SettingChill".Translate(), ref chillEnabled, "RM_ColdStorage_SettingChillDesc".Translate());
            list.CheckboxLabeled("RM_ColdStorage_SettingStasis".Translate(), ref stasisEnabled, "RM_ColdStorage_SettingStasisDesc".Translate());
            list.CheckboxLabeled("RM_ColdStorage_SettingFlicker".Translate(), ref stasisFlickerEnabled, "RM_ColdStorage_SettingFlickerDesc".Translate());
            list.CheckboxLabeled("RM_ColdStorage_SettingAging".Translate(), ref sealAgingEnabled, "RM_ColdStorage_SettingAgingDesc".Translate());
            list.GapLine();

            Text.Font = GameFont.Medium;
            list.Label("RM_ColdStorage_SettingsRates".Translate());
            Text.Font = GameFont.Small;
            Slider(list, "RM_ColdStorage_SettingPower", ref powerDrawMultiplier, 0.25f, 3f);
            Slider(list, "RM_ColdStorage_SettingInsulation", ref insulationMultiplier, 0.25f, 4f);
            Slider(list, "RM_ColdStorage_SettingAgingTime", ref agingTimeMultiplier, 0.25f, 4f);
            Slider(list, "RM_ColdStorage_SettingFailure", ref sealFailureMultiplier, 0f, 3f);
            list.GapLine();

            Text.Font = GameFont.Medium;
            list.Label("RM_ColdStorage_SettingsMethods".Translate());
            Text.Font = GameFont.Small;
            list.Label("RM_ColdStorage_SettingsMethodsNote".Translate());
            list.CheckboxLabeled("RM_ColdStorage_SettingResin".Translate(), ref methodResin);
            list.CheckboxLabeled("RM_ColdStorage_SettingSandDry".Translate(), ref methodSandDry);
            list.CheckboxLabeled("RM_ColdStorage_SettingBrine".Translate(), ref methodBrine);
            list.CheckboxLabeled("RM_ColdStorage_SettingCrock".Translate(), ref methodEvaporativeCrock);
            list.CheckboxLabeled("RM_ColdStorage_SettingSaltCrust".Translate(), ref methodSaltCrust);
            list.CheckboxLabeled("RM_ColdStorage_SettingFrostAging".Translate(), ref methodFrostAging, "RM_ColdStorage_SettingFrostAgingDesc".Translate());
            Slider(list, "RM_ColdStorage_SettingResinRate", ref resinTapRateMultiplier, 0f, 3f);
            list.Label("RM_ColdStorage_SettingSandTemp".Translate(sandDryMinTemp.ToStringTemperature("F0")));
            sandDryMinTemp = Mathf.Round(list.Slider(sandDryMinTemp, 15f, 50f));
            list.GapLine();

            Text.Font = GameFont.Medium;
            list.Label("RM_ColdStorage_SettingsBehaviour".Translate());
            Text.Font = GameFont.Small;
            list.CheckboxLabeled("RM_ColdStorage_SettingHopper".Translate(), ref unitsActAsHoppers, "RM_ColdStorage_SettingHopperDesc".Translate());
            list.CheckboxLabeled("RM_ColdStorage_SettingReadout".Translate(), ref showClimateReadout);
            list.CheckboxLabeled("RM_ColdStorage_SettingWallLight".Translate(), ref wallUnitsBlockLight, "RM_ColdStorage_SettingWallLightDesc".Translate());
            list.CheckboxLabeled("RM_ColdStorage_SettingWallAirtight".Translate(), ref wallUnitsAirtight, "RM_ColdStorage_SettingWallAirtightDesc".Translate());
            list.GapLine();

            Text.Font = GameFont.Medium;
            list.Label("RM_ColdStorage_SettingsCarbon".Translate());
            Text.Font = GameFont.Small;
            list.CheckboxLabeled("RM_ColdStorage_SettingCarbonPress".Translate(), ref carbonPressEnabled, "RM_ColdStorage_SettingCarbonPressDesc".Translate());
            list.Label("RM_ColdStorage_SettingCarbonShock".Translate(carbonShockChance.ToStringPercent()), -1f, "RM_ColdStorage_SettingCarbonShockDesc".Translate());
            carbonShockChance = Mathf.Round(list.Slider(carbonShockChance, 0f, 0.5f) * 100f) / 100f;
            list.GapLine();

            Text.Font = GameFont.Medium;
            list.Label("RM_ColdStorage_SettingsUnits".Translate());
            Text.Font = GameFont.Small;
            list.Label("RM_ColdStorage_SettingsUnitsNote".Translate());
            foreach (ThingDef d in ColdStorageStartup.ClimateDefs)
            {
                if (d.designationCategory == null)
                {
                    // Loot-only or hidden (an Original-grade chamber): nothing to build, so no switch.
                    continue;
                }
                bool on = UnitEnabled(d);
                string buildableKey = IsNextVersionUnit(d)
                    ? "RM_ColdStorage_SettingUnitBuildableNextVersion"
                    : "RM_ColdStorage_SettingUnitBuildable";
                list.CheckboxLabeled(buildableKey.Translate(d.LabelCap), ref on);
                Toggle(disabledUnits, d.defName, !on);
                CompProperties_StorageClimate p = d.GetCompProperties<CompProperties_StorageClimate>();
                if (p != null && p.fuelAlternative != null)
                {
                    bool fuel = UnitBurnsFuel(d);
                    list.CheckboxLabeled("RM_ColdStorage_SettingUnitFuel".Translate(d.LabelCap, p.fuelAlternative.label), ref fuel,
                        "RM_ColdStorage_SettingUnitFuelDesc".Translate());
                    Toggle(fuelUnits, d.defName, fuel);
                }
            }
            list.GapLine();

            if (list.ButtonText("RM_ColdStorage_SettingsReset".Translate()))
            {
                ResetToDefaults();
            }
            viewHeight = list.CurHeight + 20f;
            list.End();
            Widgets.EndScrollView();
        }
    }

    public class RM_ColdStorageMod : Mod
    {
        public static RM_ColdStorageSettings settings;

        public RM_ColdStorageMod(ModContentPack content) : base(content)
        {
            settings = GetSettings<RM_ColdStorageSettings>();
            RimMandrake.Shared.PatchApplier.Apply(new Harmony("mandrake.rsw.coldstorage"), typeof(RM_ColdStorageMod).Assembly, "RimMandrake.StarWars.ColdStorage");
        }

        public override string SettingsCategory()
        {
            return "RM_ColdStorage_SettingsCategory".Translate();
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            RM_ColdStorageSettings.Draw(inRect);
        }

        public override void WriteSettings()
        {
            base.WriteSettings();
            ColdStorageStartup.ApplyHopperFlags();
            ColdStorageStartup.ApplyWallFlags();
        }
    }
}
