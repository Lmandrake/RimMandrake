using System.Reflection;
using System.Collections.Generic;
using UnityEngine;
using Verse;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    /// <summary>
    /// Mod Settings for the Deep Desert Tribes: one plain switch per feature (the rite, the visit, the fruit defence,
    /// their hostility off the sacred ground), default on, and the numbers that shape a party.
    /// </summary>
    public class PyrelandsMechanicsSettings : ModSettings
    {
        public static bool fireRiteEnabled = true;
        public static bool flameHarvestEnabled = true;
        public static bool fruitDefenceEnabled = true;
        public static bool tribesHostileEnabled = true;
        public static bool burnCairnEnabled = true;
        public static bool sacredFireEnabled = true;
        public static bool harvestCampEnabled = true;

        public static int flameHarvestMinFires = RimMandrake.Pyrelands.PyrelandsTuning.FlameHarvestMinFires;
        public static float fireRiteFraction = RimMandrake.Pyrelands.PyrelandsTuning.FireRiteFraction;
        public static int fireRiteGroupMin = RimMandrake.Pyrelands.PyrelandsTuning.FireRiteGroupMin;
        public static int fireRiteGroupMax = RimMandrake.Pyrelands.PyrelandsTuning.FireRiteGroupMax;
        public static float fireRiteHarvestHours = RimMandrake.Pyrelands.PyrelandsTuning.FireRiteHarvestHours;
        public static int fireRiteCarryPerPawn = RimMandrake.Pyrelands.PyrelandsTuning.FireRiteCarryPerPawn;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref fireRiteEnabled, "fireRiteEnabled", true);
            Scribe_Values.Look(ref flameHarvestEnabled, "flameHarvestEnabled", true);
            Scribe_Values.Look(ref fruitDefenceEnabled, "fruitDefenceEnabled", true);
            Scribe_Values.Look(ref tribesHostileEnabled, "tribesHostileEnabled", true);
            Scribe_Values.Look(ref burnCairnEnabled, "burnCairnEnabled", true);
            Scribe_Values.Look(ref sacredFireEnabled, "sacredFireEnabled", true);
            Scribe_Values.Look(ref harvestCampEnabled, "harvestCampEnabled", true);
            Scribe_Values.Look(ref flameHarvestMinFires, "flameHarvestMinFires", RimMandrake.Pyrelands.PyrelandsTuning.FlameHarvestMinFires);
            Scribe_Values.Look(ref fireRiteFraction, "fireRiteFraction", RimMandrake.Pyrelands.PyrelandsTuning.FireRiteFraction);
            Scribe_Values.Look(ref fireRiteGroupMin, "fireRiteGroupMin", RimMandrake.Pyrelands.PyrelandsTuning.FireRiteGroupMin);
            Scribe_Values.Look(ref fireRiteGroupMax, "fireRiteGroupMax", RimMandrake.Pyrelands.PyrelandsTuning.FireRiteGroupMax);
            Scribe_Values.Look(ref fireRiteHarvestHours, "fireRiteHarvestHours", RimMandrake.Pyrelands.PyrelandsTuning.FireRiteHarvestHours);
            Scribe_Values.Look(ref fireRiteCarryPerPawn, "fireRiteCarryPerPawn", RimMandrake.Pyrelands.PyrelandsTuning.FireRiteCarryPerPawn);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                flameHarvestMinFires = Mathf.Clamp(flameHarvestMinFires, 1, 50);
                // A hand-edited NaN passes Mathf.Clamp untouched: it takes the shipped value instead.
                fireRiteFraction = float.IsNaN(fireRiteFraction) ? RimMandrake.Pyrelands.PyrelandsTuning.FireRiteFraction : Mathf.Clamp01(fireRiteFraction);
                fireRiteGroupMin = Mathf.Clamp(fireRiteGroupMin, 1, 12);
                fireRiteGroupMax = Mathf.Clamp(fireRiteGroupMax, fireRiteGroupMin, 12);
                fireRiteHarvestHours = float.IsNaN(fireRiteHarvestHours) ? RimMandrake.Pyrelands.PyrelandsTuning.FireRiteHarvestHours : Mathf.Clamp(fireRiteHarvestHours, 1f, 24f);
                fireRiteCarryPerPawn = Mathf.Clamp(fireRiteCarryPerPawn, 0, 100);
            }
        }

        // MOD_OPTIONS_RETROFIT_1: shipped value of every public static bool/float/int setting, read from the field initialisers.
        // MUST stay the LAST public static field initialiser in this class (C# runs them in textual order).
        private static readonly Dictionary<string, object> shippedDefaults = SnapshotDefaults();

        private static Dictionary<string, object> SnapshotDefaults()
        {
            var d = new Dictionary<string, object>();
            foreach (FieldInfo f in typeof(PyrelandsMechanicsSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
                if (f.FieldType == typeof(bool) || f.FieldType == typeof(float) || f.FieldType == typeof(int))
                    d[f.Name] = f.GetValue(null);
            return d;
        }

        public static void ResetFields(string[] names)
        {
            foreach (string n in names)
            {
                FieldInfo f = typeof(PyrelandsMechanicsSettings).GetField(n, BindingFlags.Public | BindingFlags.Static);
                if (f != null && shippedDefaults.TryGetValue(n, out object v)) f.SetValue(null, v);
            }
        }

        private static Vector2 scrollPos;
        private static float viewHeight = 1200f;
        private static string searchQuery = "";
        private static readonly HashSet<string> collapsedSections = new HashSet<string>();

        /// <summary>Section header (click to collapse), a scope tag line, and a per-section reset. Returns whether the controls
        /// should draw. Scope AUDITED per setting against its read site (2026-10-10).</summary>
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
                ? " changes take effect the next time the game starts"
                : scope == RimMandrake.Shared.SettingScope.NewMapsOnly ? " changes only affect maps or worlds generated afterwards"
                : scope == RimMandrake.Shared.SettingScope.NextPulse ? " changes apply the next time it is rolled or opened"
                : " changes apply to what is on the map now"));
            RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => ResetFields(names));
            return true;
        }

        public void DoWindowContents(Rect inRect)
        {
            // Scrolls; maxOneColumn is load-bearing: without it overflow wraps into a hidden second column.
            Rect settingsView = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(viewHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scrollPos, settingsView);
            Listing_Standard list = new Listing_Standard { ColumnWidth = settingsView.width, maxOneColumn = true };
            list.Begin(settingsView);
            searchQuery = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);

            if (Group(list, "The fire rite", RimMandrake.Shared.SettingScope.NextPulse, new[] { "fireRiteEnabled", "fireRiteFraction", "fireRiteGroupMin", "fireRiteGroupMax", "fireRiteHarvestHours" }))
            {
                list.CheckboxLabeled("The fire rite", ref fireRiteEnabled,
                    "On: some scheduled burns arrive as a rite. A small party of the Tribes walks in, lights the grass where it stands, harvests scorch-fruit behind the front and leaves with it. Off: every scheduled burn lights by itself and no rite party comes.");
                list.Label((TaggedString)("Share of scheduled burns that come as a rite: " + fireRiteFraction.ToStringPercent("0")), -1f, "Read when a burn is scheduled.");
                fireRiteFraction = list.Slider(fireRiteFraction, 0f, 1f);
                list.Label((TaggedString)("Party size, smallest: " + fireRiteGroupMin.ToString()), -1f, "Read when a party is formed. Also used for the visit.");
                fireRiteGroupMin = Mathf.RoundToInt(list.Slider(fireRiteGroupMin, 1f, 12f));
                if (fireRiteGroupMax < fireRiteGroupMin) fireRiteGroupMax = fireRiteGroupMin;
                list.Label((TaggedString)("Party size, largest: " + fireRiteGroupMax.ToString()), -1f, "Read when a party is formed. Also used for the visit.");
                fireRiteGroupMax = Mathf.RoundToInt(list.Slider(fireRiteGroupMax, fireRiteGroupMin, 12f));
                list.Label((TaggedString)("Hours a party harvests before it leaves: " + fireRiteHarvestHours.ToString("0.0")), -1f, "Read when a party arrives. Also used for the visit.");
                fireRiteHarvestHours = list.Slider(fireRiteHarvestHours, 1f, 24f);
                list.GapLine();
            }

            if (Group(list, "The visit to a big fire", RimMandrake.Shared.SettingScope.NextPulse, new[] { "flameHarvestEnabled", "flameHarvestMinFires" }))
            {
                list.CheckboxLabeled("The visit to a big fire", ref flameHarvestEnabled,
                    "On: when a lot of fire is already standing, a party of the Tribes may walk in, pick scorch-fruit in the burned ground and carry it off. Off: no such party comes.");
                list.Label((TaggedString)("Standing fires needed to draw a visit: " + flameHarvestMinFires.ToString()), -1f, "Read when the visit is rolled.");
                flameHarvestMinFires = Mathf.RoundToInt(list.Slider(flameHarvestMinFires, 1f, 50f));
                list.GapLine();
            }

            if (Group(list, "The fruit defence", RimMandrake.Shared.SettingScope.Now, new[] { "fruitDefenceEnabled", "fireRiteCarryPerPawn" }))
            {
                list.CheckboxLabeled("The fruit defence", ref fruitDefenceEnabled,
                    "On: a colonist who picks scorch-fruit in the burn a party is harvesting is warned, then attacked until it leaves. Off: a party lets anyone pick beside it.");
                list.Label((TaggedString)("Scorch-fruit each harvester carries off: " + fireRiteCarryPerPawn.ToString()), -1f, "0: they come, light the fire and take nothing.");
                fireRiteCarryPerPawn = Mathf.RoundToInt(list.Slider(fireRiteCarryPerPawn, 0f, 100f));
                list.GapLine();
            }

            if (Group(list, "What the Tribes leave and carry", RimMandrake.Shared.SettingScope.NextPulse, new[] { "burnCairnEnabled", "sacredFireEnabled", "harvestCampEnabled" }))
            {
                list.CheckboxLabeled("Burn cairns", ref burnCairnEnabled,
                    "On: a rite party raises a cairn of stones where it lights the grass, and adds a stone when it lights there again. Select a cairn to read how many burns it counts and when the next burn is owed. Throwing a cairn down angers the Tribes. Off: no cairn is raised, and cairns already standing are plain stones.");
                list.CheckboxLabeled("The sacred fire carried home", ref sacredFireEnabled,
                    "On: one of each party carries a burning brand lit from the burn, and takes it home. If the bearer is killed or struck down, the brand falls and lights the ground. Off: nobody carries fire.");
                list.CheckboxLabeled("Harvest camps", ref harvestCampEnabled,
                    "On: once the fire has moved off, the bearer of the sacred fire kindles a hearth in the black and the party pitches two hide windbreaks beside it; harvesters who can carry no more wait there. When they go they strike the camp and leave a cold hearth that lasts a few days. Needs the sacred fire. Off: no camp; a camp standing is struck at once.");
                list.GapLine();
            }

            if (Group(list, "The Tribes off the sacred ground", RimMandrake.Shared.SettingScope.Now, new[] { "tribesHostileEnabled" }))
            {
                list.CheckboxLabeled("The Tribes are hostile", ref tribesHostileEnabled,
                    "On: the Deep Desert Tribes are your enemy everywhere; only a party under the sacred truce walks in peace. Off: this mod leaves your relations with them alone.");
                list.GapLine();
            }

            viewHeight = list.CurHeight + 20f;
            list.End();
            Widgets.EndScrollView();
        }
    }

    public class PyrelandsMechanicsMod : Mod
    {
        public static PyrelandsMechanicsSettings settings;

        public PyrelandsMechanicsMod(ModContentPack content) : base(content)
        {
            settings = GetSettings<PyrelandsMechanicsSettings>();

            // PYRELANDS_RM_MOD_BUILD_1 §6 — fill in RM_Pyrelands' fire-rite hook
            // so its franchise-free fire clock can offer this mod's Deep Tribes
            // rite a chance to intercept a scheduled front. Left null (never
            // set) on a franchise-free world where this mod is not loaded at
            // all — that is the "all-off degrades to the plain front" case.
            RimMandrake.Pyrelands.PyrelandsFireRiteHook.TrySend = TribesParty.TrySendRite;
        }

        public override string SettingsCategory()
        {
            return "The Deep Desert Tribes";
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            settings.DoWindowContents(inRect);
        }
    }
}
