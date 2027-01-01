using System.Collections.Generic;
using System.Reflection;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Utinni.Antiquities
{
    // MOD_OPTIONS_RETROFIT_1 — Mod Settings for Antiquities.
    //
    // Gates the two real runtime mechanics found in this mod's Source:
    //   1. WorkGiver_ExamineAntiquity offering the reading job at all
    //      (master on/off, degrades gracefully — pawns simply never pick
    //      the job up; nothing is destroyed, nothing NREs).
    //   2. JobDriver_ExamineAntiquity's read duration and "key text" bonus
    //      chance (design doc section 4.2's yield curve) — both were flat
    //      hardcoded numbers, now sliders with the shipped values as
    //      defaults.
    public class AntiquitiesSettings : ModSettings
    {
        public static bool readingEnabled = true;
        public static float durationMultiplier = 1f;
        public static bool keyTextBonusEnabled = true;
        public static float keyTextChanceScale = 1f;
        // The ship's own research (ShipResearch.cs). Shipped: the fast curve of the user's ruling of 2027-01-01.
        public static bool shipResearchEnabled = true;
        public static float shipResearchSpeed = 2f;
        public static float shipResearchCap = 1.5f;
        public static float shipResearchPointsPerDay = 280f;
        // Where the pieces come from (PieceSupply.cs, AntiquityPlacer.cs, AntiquityTrade.cs).
        public static bool ruinsHoldPieces = true;
        public static bool vaultsHoldPieces = true;
        public static int worldPieces = 86;
        public static bool tradersHoldPieces = true;
        public static float traderChance = 0.05f;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref readingEnabled, "readingEnabled", true);
            Scribe_Values.Look(ref durationMultiplier, "durationMultiplier", 1f);
            Scribe_Values.Look(ref keyTextBonusEnabled, "keyTextBonusEnabled", true);
            Scribe_Values.Look(ref keyTextChanceScale, "keyTextChanceScale", 1f);
            Scribe_Values.Look(ref shipResearchEnabled, "shipResearchEnabled", true);
            Scribe_Values.Look(ref shipResearchSpeed, "shipResearchSpeed", 2f);
            Scribe_Values.Look(ref shipResearchCap, "shipResearchCap", 1.5f);
            Scribe_Values.Look(ref shipResearchPointsPerDay, "shipResearchPointsPerDay", 280f);
            Scribe_Values.Look(ref ruinsHoldPieces, "ruinsHoldPieces", true);
            Scribe_Values.Look(ref vaultsHoldPieces, "vaultsHoldPieces", true);
            Scribe_Values.Look(ref worldPieces, "worldPieces", 86);
            Scribe_Values.Look(ref tradersHoldPieces, "tradersHoldPieces", true);
            Scribe_Values.Look(ref traderChance, "traderChance", 0.05f);
        }

        // MOD_OPTIONS_RETROFIT_1: shipped value of every public static bool/float/int setting, read from the field initialisers.
        // MUST stay the LAST public static field initialiser in this class (C# runs them in textual order).
        private static readonly Dictionary<string, object> shippedDefaults = SnapshotDefaults();

        private static Dictionary<string, object> SnapshotDefaults()
        {
            var d = new Dictionary<string, object>();
            foreach (FieldInfo f in typeof(AntiquitiesSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
                if (f.FieldType == typeof(bool) || f.FieldType == typeof(float) || f.FieldType == typeof(int))
                    d[f.Name] = f.GetValue(null);
            return d;
        }

        public static void ResetFields(string[] names)
        {
            foreach (string n in names)
            {
                FieldInfo f = typeof(AntiquitiesSettings).GetField(n, BindingFlags.Public | BindingFlags.Static);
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
                ? " changes take effect the next time the game starts or a save loads"
                : scope == RimMandrake.Shared.SettingScope.NewMapsOnly ? " Changes count for maps that are made after this."
                : scope == RimMandrake.Shared.SettingScope.NextPulse ? " Changes count for traders that come after this."
                : " changes apply to what is on the map now"));
            RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => ResetFields(names));
            return true;
        }

        /// <summary>What the three numbers give after each of the five stages, before the difficulty setting.</summary>
        public static string ShipCurve()
        {
            var parts = new List<string>();
            foreach (ResearchProjectDef stage in AntiquityUtility.Stages)
            {
                if (stage == null) continue;
                float share = ShipResearchKernel.Share(stage.GetModExtension<AntiquityStageExtension>()?.shipShare ?? 0f,
                    shipResearchSpeed, shipResearchCap);
                parts.Add(stage.label + " " + ShipResearchKernel.Points(share, shipResearchPointsPerDay, ShipResearchKernel.TicksPerDay).ToString("F0"));
            }
            return string.Join(", ", parts.ToArray());
        }

        private static Vector2 scrollPos;
        private static float viewHeight = 400f;

        public void DoWindowContents(Rect inRect)
        {
            Rect view = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(viewHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scrollPos, view);
            Listing_Standard list = new Listing_Standard { ColumnWidth = view.width, maxOneColumn = true };
            list.Begin(view);
            searchQuery = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);

            if (Group(list, "Reading the antiquities", RimMandrake.Shared.SettingScope.Now, new[] { "readingEnabled", "durationMultiplier" }))
            {
                list.CheckboxLabeled("Antiquity reading enabled", ref readingEnabled,
                    "Off: pawns never take the antiquity-reading job. Already-catalogued antiquities "
                  + "and research progress already made are unaffected.");
                list.Label("Reading time: " + durationMultiplier.ToString("0.00") + "x");
                list.Label("Scales how long a pawn spends reading an antiquity at the station "
                         + "(the pawn's own Intellectual/Artistic skill still matters on top of this).");
                durationMultiplier = list.Slider(durationMultiplier, 0.5f, 2f);
                list.GapLine();
            }

            if (Group(list, "Key text bonus", RimMandrake.Shared.SettingScope.Now, new[] { "keyTextBonusEnabled", "keyTextChanceScale" }))
            {
                list.CheckboxLabeled("\"Key text\" bonus reads", ref keyTextBonusEnabled,
                    "Once the LANGUAGE stage is finished, a read has a chance to double its research "
                  + "progress and print a special letter.");
                list.Label("Key text chance: " + keyTextChanceScale.ToString("0.00") + "x the base rate");
                keyTextChanceScale = list.Slider(keyTextChanceScale, 0f, 2f);
                list.GapLine();
            }

            if (Group(list, "The ship's own research", RimMandrake.Shared.SettingScope.Now,
                new[] { "shipResearchEnabled", "shipResearchSpeed", "shipResearchCap", "shipResearchPointsPerDay" }))
            {
                list.CheckboxLabeled("The ship researches beside the clan", ref shipResearchEnabled,
                    "On: each stage of the antiquities that is read lets the ship add more research points each day to the "
                  + "project that the clan has chosen. Off: only the clan researches. The ship needs its engine on the map, and "
                  + "the project needs its bench.");
                list.Label("How fast the ship learns: " + shipResearchSpeed.ToString("0.00") + "x");
                shipResearchSpeed = list.Slider(shipResearchSpeed, 0f, 4f);
                list.Label("The most that the ship can do: " + shipResearchCap.ToString("0.00") + "x a full day's work");
                shipResearchCap = list.Slider(shipResearchCap, 0f, 3f);
                list.Label("A full day's work: " + shipResearchPointsPerDay.ToString("F0") + " research points (two Jawa make about 280)");
                shipResearchPointsPerDay = list.Slider(shipResearchPointsPerDay, 20f, 1000f);
                list.Label("Points a day after each stage: " + ShipCurve());
                list.GapLine();
            }

            if (Group(list, "Pieces in ruins and vaults", RimMandrake.Shared.SettingScope.NewMapsOnly,
                new[] { "ruinsHoldPieces", "vaultsHoldPieces", "worldPieces" }))
            {
                list.CheckboxLabeled("Ancient ruins hold pieces", ref ruinsHoldPieces,
                    "On: an ancient ruin holds one to three urns, steles or grave-goods the first time that you go there. Off: new "
                  + "ruins hold none.");
                list.CheckboxLabeled("Vaults hold pieces", ref vaultsHoldPieces,
                    "On: a vault holds eight to fifteen pieces. Off: the game adds none to a vault.");
                list.Label("Pieces in the whole world: " + worldPieces + " (your ship learns from each one that is read, and 48 teach it everything)");
                worldPieces = Mathf.RoundToInt(list.Slider(worldPieces, 50f, 200f));
                list.Label("Pieces are ancient urns, steles and grave-goods. Each place gives its pieces once. What you leave behind is still there when you return.");
                string soFar = Current.Game == null ? "" : AntiquityLedger.Line();
                if (soFar != "") list.Label(soFar);
                list.GapLine();
            }

            if (Group(list, "Pieces at traders", RimMandrake.Shared.SettingScope.NextPulse, new[] { "tradersHoldPieces", "traderChance" }))
            {
                list.CheckboxLabeled("Traders buy and sell ancient pieces", ref tradersHoldPieces,
                    "On: each trader buys the pieces, and now and then a town, a caravan or a trade ship has one to sell that somebody else "
                  + "dug up. Off: no trader has one, and only a trader that asks for them buys them.");
                list.Label("Chance that a caravan or a trade ship has a piece to sell: " + traderChance.ToStringPercent() + " (a town: twice that)");
                traderChance = list.Slider(traderChance, 0f, 0.5f);
                list.GapLine();
            }

            viewHeight = list.CurHeight + 20f;
            list.End();
            Widgets.EndScrollView();
        }
    }

    public class AntiquitiesMod : Mod
    {
        public static AntiquitiesSettings settings;

        public AntiquitiesMod(ModContentPack content) : base(content)
        {
            settings = GetSettings<AntiquitiesSettings>();
        }

        public override string SettingsCategory() => "Antiquities";

        public override void DoSettingsWindowContents(Rect inRect)
        {
            settings.DoWindowContents(inRect);
        }
    }
}
