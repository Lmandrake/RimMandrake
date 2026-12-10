using UnityEngine;
using Verse;

namespace RimMandrake.StarWars.Cuisine
{
    // Star Wars Cuisine Mod Settings (design/RimStarWars/cold_storage_line_2026-10-26.md §6, Cuisine).
    // The carbon-freezing press and its settings moved into RimStarWars: Cold Storage (mandrake.rsw.coldstorage).
    public class RSW_CuisineSettings : ModSettings
    {
        // COLD_STORAGE_CUISINE_BUILD_PRESERVE_DISHES (§6): canon dishes need their preserved ingredient (blast-chilled
        // cream for the carbonite pie). Off: a fresh-ingredient variant of each such bill appears too (Cold Storage
        // reads this by name with settingInverted, so it applies at once).
        public static bool preservationRequired = true;

        // §5/§6: Vanilla Cooking Expanded's canning machine and cans read as a ration sealer and sealed ration tins.
        // Labels are patched at load (PatchOperation_CuisineSetting), so a change applies after a restart.
        public static bool vceReskinEnabled = true;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref preservationRequired, "preservationRequired", true);
            Scribe_Values.Look(ref vceReskinEnabled, "vceReskinEnabled", true);
        }

        public static void ResetToDefaults()
        {
            preservationRequired = true;
            vceReskinEnabled = true;
        }

        public static void Draw(Rect inRect)
        {
            Listing_Standard list = new Listing_Standard { maxOneColumn = true };
            list.Begin(inRect);
            Text.Font = GameFont.Medium;
            list.Label("RSW_Cuisine_SettingsPreserved".Translate());
            Text.Font = GameFont.Small;
            list.Label("RSW_Cuisine_SettingsNeedsColdStorage".Translate());
            list.CheckboxLabeled("RSW_Cuisine_SettingPreservationRequired".Translate(), ref preservationRequired, "RSW_Cuisine_SettingPreservationRequiredDesc".Translate());
            list.CheckboxLabeled("RSW_Cuisine_SettingVceReskin".Translate(), ref vceReskinEnabled, "RSW_Cuisine_SettingVceReskinDesc".Translate());
            list.Gap();
            if (list.ButtonText("RSW_Cuisine_SettingsReset".Translate()))
            {
                ResetToDefaults();
            }
            list.End();
        }
    }

    public class RSW_CuisineMod : Mod
    {
        public RSW_CuisineMod(ModContentPack content) : base(content)
        {
            GetSettings<RSW_CuisineSettings>();
        }

        public override string SettingsCategory()
        {
            return "RSW_Cuisine_SettingsCategory".Translate();
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            RSW_CuisineSettings.Draw(inRect);
        }
    }
}
