using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using UnityEngine;
using Verse;

namespace RimMandrake.GravshipLanding
{
    public class GravshipLandingSettings : ModSettings
    {
        public static bool revealOutdoorsBeforeLanding = true;
        // The landing rule (the owner, 2026-12-25). Each default is his rule.
        public static bool crushOnLanding = true;
        public static float trunkRefusalSize = 12f;
        public static float waterOverhangShare = 0.1f;
        public static int boulderCells = 9;
        public static int rockSpurCells = 5;
        public static bool showLandingGuide = true;
        public static bool thrustersNeverBlocked = true;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref revealOutdoorsBeforeLanding, "revealOutdoorsBeforeLanding", true);
            Scribe_Values.Look(ref crushOnLanding, "crushOnLanding", true);
            Scribe_Values.Look(ref trunkRefusalSize, "trunkRefusalSize", 12f);
            Scribe_Values.Look(ref waterOverhangShare, "waterOverhangShare", 0.1f);
            Scribe_Values.Look(ref boulderCells, "boulderCells", 9);
            Scribe_Values.Look(ref rockSpurCells, "rockSpurCells", 5);
            Scribe_Values.Look(ref showLandingGuide, "showLandingGuide", true);
            Scribe_Values.Look(ref thrustersNeverBlocked, "thrustersNeverBlocked", true);
        }

        public void DoWindowContents(Rect inRect)
        {
            Rect view = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(viewHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scrollPos, view);
            Listing_Standard list = new Listing_Standard { ColumnWidth = view.width, maxOneColumn = true };
            list.Begin(view);
            searchQuery = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);

            if (Group(list, "Landing on rough ground", RimMandrake.Shared.SettingScope.Now, new[] { "crushOnLanding", "showLandingGuide", "trunkRefusalSize", "waterOverhangShare", "boulderCells", "rockSpurCells" }))
            {
                list.CheckboxLabeled("Crush what is in the way", ref crushOnLanding,
                    "The ship destroys what stands under its hull: machines, buildings, ruins, plants, trees, boulders, thin rock, steam geysers. "
                  + "The greatest trees, mountain rock, lava and deep water still stop it. People and animals are moved aside. You see which of your own things would go before you confirm. "
                  + "Off: the base game's rule, which refuses almost any building.");
                if (crushOnLanding)
                {
                    list.CheckboxLabeled("Show where the ship can land", ref showLandingGuide,
                        "While you hold the ship over a map: green ground with an outline is where the whole ship fits, the way it is turned now. "
                      + "Red bars mark what stops it: great trunks, mountain rock, lava, deep water. Turn the ship and the green changes with it. "
                      + "Off: only the ship's own outline shows what stops it.");
                    list.Label((TaggedString)("Trees this wide stop the ship: " + trunkRefusalSize.ToString("0.#") + " cells"), -1f,
                        "Measured as the tree is drawn now, so the sapling of a giant is crushed. At 12 only a titanic tree stops the ship. At 6 the great jungles have no place for a ship as large as the Utinni.");
                    trunkRefusalSize = Mathf.Round(list.Slider(trunkRefusalSize, 2f, 20f) * 2f) / 2f;
                    list.Label((TaggedString)("Hull that may hang over deep water: " + waterOverhangShare.ToStringPercent()), -1f,
                        "The share of the ship's cells that may stand over water too deep to walk in. More than this, and the ship refuses.");
                    waterOverhangShare = Mathf.Round(list.Slider(waterOverhangShare, 0f, 0.5f) * 100f) / 100f;
                    list.Label((TaggedString)("Largest rock that counts as a boulder: " + boulderCells + " cells"), -1f,
                        "A rock of this many joined cells or fewer, with no mountain above it, is pressed into the ground.");
                    boulderCells = Mathf.RoundToInt(list.Slider(boulderCells, 0f, 40f));
                    list.Label((TaggedString)("Thickest rock wall that the ship breaks: " + rockSpurCells + " cells"), -1f,
                        "A ridge or a spur no thicker than this, with no mountain above it, is crushed, however long it is. Anything thicker is mountain. 0 here and for boulders: every rock wall stops the ship.");
                    rockSpurCells = Mathf.RoundToInt(list.Slider(rockSpurCells, 0f, 12f));
                }
                list.GapLine();
            }

            if (Group(list, "Take-off", RimMandrake.Shared.SettingScope.Now, new[] { "thrustersNeverBlocked" }))
            {
                list.CheckboxLabeled("Thrusters are never blocked", ref thrustersNeverBlocked,
                    "The grav engine lifts the ship straight up before the thrusters fire, so a wall, a rock or a roof behind a thruster does not stop a launch. "
                  + "Off: the base game's rule.");
                list.GapLine();
            }

            if (Group(list, "Landing reveal (WORLDGEN-AFFECTING)", RimMandrake.Shared.SettingScope.NewMapsOnly, new[] { "revealOutdoorsBeforeLanding" }))
            {
                list.CheckboxLabeled("Reveal the outdoors before choosing a landing spot", ref revealOutdoorsBeforeLanding,
                    "When a gravship arrives at a tile with no map, unfog every outdoor area of the new map "
                  + "before the landing picker appears. Roofed interiors stay hidden. Off: vanilla behaviour, "
                  + "which reveals only the flood-fill from the reserved landing spot.");
                list.GapLine();
            }

            viewHeight = list.CurHeight + 12f;
            list.End();
            Widgets.EndScrollView();
        }

        private static Vector2 scrollPos;
        private static float viewHeight = 600f;

        // MOD_OPTIONS_RETROFIT_1: shipped value of every public static bool/float/int setting, read from the field
        // initialisers. MUST stay the LAST static field initialiser in this class (C# runs them in textual order).
        private static readonly Dictionary<string, object> shippedDefaults = SnapshotDefaults();

        private static Dictionary<string, object> SnapshotDefaults()
        {
            var d = new Dictionary<string, object>();
            foreach (FieldInfo f in typeof(GravshipLandingSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
                if (f.FieldType == typeof(bool) || f.FieldType == typeof(float) || f.FieldType == typeof(int))
                    d[f.Name] = f.GetValue(null);
            return d;
        }

        public static void ResetFields(string[] names)
        {
            foreach (string n in names)
            {
                FieldInfo f = typeof(GravshipLandingSettings).GetField(n, BindingFlags.Public | BindingFlags.Static);
                if (f != null && shippedDefaults.TryGetValue(n, out object v)) f.SetValue(null, v);
            }
        }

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
                ? " changes take effect the next time the game starts or loads"
                : scope == RimMandrake.Shared.SettingScope.NewMapsOnly ? " changes only affect maps (or planets) generated afterwards"
                : scope == RimMandrake.Shared.SettingScope.NextPulse ? " changes apply the next time it is rolled or offered"
                : " changes apply to what is on the map now"));
            RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => ResetFields(names));
            return true;
        }
    }

    public class GravshipLandingMod : Mod
    {
        public const string HarmonyId = "mandrake.rm.gravshiplanding";
        public static GravshipLandingSettings settings;

        public GravshipLandingMod(ModContentPack content) : base(content)
        {
            settings = GetSettings<GravshipLandingSettings>();
            RimMandrake.Shared.PatchApplier.Apply(new Harmony(HarmonyId), Assembly.GetExecutingAssembly(), "RimMandrake.GravshipLanding");
            GravshipExpandedBridge.Apply(new Harmony(HarmonyId));
            Log.Message("[RimMandrake.GravshipLanding] ready.");
        }

        public override string SettingsCategory()
        {
            return "Gravship Landing";
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            settings.DoWindowContents(inRect);
        }
    }
}
