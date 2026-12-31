using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Verse;

namespace RimMandrake.StarWars.JawaRules
{
    // ════════════════════════════════════════════════════════════════════
    // MOD_OPTIONS_RETROFIT_1 — Mod Settings for Jawa Rules.
    //
    // Precedent: src/RimMandrake/GelatinousSlime/Source/SlimeMod.cs and
    // src/RimMandrake/Greentide/Source/RM_GreentideMod.cs (static fields
    // read from everywhere, Scribe_Values in ExposeData, DoWindowContents
    // called from the Mod subclass).
    //
    // Named RSW_JawaRulesSettings/RSW_JawaRulesMod rather than
    // JawaRulesSettings/JawaRulesMod because JawaRulesMod is ALREADY the
    // name of this assembly's static Harmony-bootstrap class — colliding
    // with it is not an option — and this tier's naming grammar (owner,
    // 2026-08-30) prefixes new types RSW_ anyway.
    //
    // Five knobs, one per runtime mechanic this assembly's static
    // constructor arms:
    //   1. sowBanEnabled       — Patch_GrowerSow_ExtraRequirements
    //   2. droidRelationsEnabled — Patch_CreateInitialComponents
    //   3. petNamesEnabled     — Patch_GenerateNecessaryName
    //   4/5. worldLabel* — the two transpilers. A transpiler rewrites IL
    //      once, at patch-apply time, so there is no per-frame hook left to
    //      gate — instead each rewritten call site now CALLS
    //      CurrentWorldLabelAlpha()/CurrentWorldLabelLift() instead of
    //      pushing a baked-in literal, so the settings value (or the
    //      vanilla fallback, if the boost is switched off) is read live,
    //      every time WorldFeatures.UpdateAlpha / WrapAroundPlanetSurface
    //      runs — no restart needed to feel a slider move.
    // ════════════════════════════════════════════════════════════════════
    public class RSW_JawaRulesSettings : ModSettings
    {
        public static bool sowBanEnabled = true;
        public static bool droidRelationsEnabled = true;
        public static bool petNamesEnabled = true;

        // KCSG_PAWNKIND_COLONIST_FALLBACK_1: PawnGenerator's world-pawn redress path
        // (GenerateOrRedressPawnInternal -> RedressPawn) is SUPPOSED to force the
        // redressed pawn onto the requested kind via pawn.ChangeKind(request.KindDef)
        // (Verse/Pawn.cs:6094), but AlienRace.HarmonyPatches.ChangeKindPrefix
        // (HumanoidAlienRaces) can skip that original call, leaving a recycled world
        // pawn (usually vanilla Colonist, xenotype Baseliner) standing in for one of
        // our useFactionXenotypes kinds. Reaches every caller of
        // PawnGenerator.GeneratePawn(kind, faction) with forceGenerateNewPawn left
        // false — raids, quests, faction rosters and KCSG dungeon layouts alike.
        public static bool pawnKindRedressFixEnabled = true;

        // How Jawas look (Source/Kit). Each one off still leaves a Jawa in robe and hood.
        public static bool kitGearShown = true;
        public static bool kitBigLights = true;
        public static bool kitClanApart = true;
        public static bool kitBornDressed = true;
        public static bool tooBigEnabled = true;

        public static bool worldLabelAlphaBoostEnabled = true;
        public static float worldLabelAlpha = 0.6f;
        public static bool worldLabelLiftEnabled = true;
        public static float worldLabelLift = 1.5f;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref sowBanEnabled, "sowBanEnabled", true);
            Scribe_Values.Look(ref droidRelationsEnabled, "droidRelationsEnabled", true);
            Scribe_Values.Look(ref petNamesEnabled, "petNamesEnabled", true);
            Scribe_Values.Look(ref pawnKindRedressFixEnabled, "pawnKindRedressFixEnabled", true);
            Scribe_Values.Look(ref kitGearShown, "kitGearShown", true);
            Scribe_Values.Look(ref kitBigLights, "kitBigLights", true);
            Scribe_Values.Look(ref kitClanApart, "kitClanApart", true);
            Scribe_Values.Look(ref kitBornDressed, "kitBornDressed", true);
            Scribe_Values.Look(ref tooBigEnabled, "tooBigEnabled", true);
            Scribe_Values.Look(ref worldLabelAlphaBoostEnabled, "worldLabelAlphaBoostEnabled", true);
            Scribe_Values.Look(ref worldLabelAlpha, "worldLabelAlpha", 0.6f);
            Scribe_Values.Look(ref worldLabelLiftEnabled, "worldLabelLiftEnabled", true);
            Scribe_Values.Look(ref worldLabelLift, "worldLabelLift", 1.5f);
        }

        /// <summary>Called by the transpiled WorldFeatures.UpdateAlpha in place of its old 0.3 literal.</summary>
        public static float CurrentWorldLabelAlpha()
        {
            return RSW_RulesKernel.Current(worldLabelAlphaBoostEnabled, worldLabelAlpha, Patch_WorldFeatures_UpdateAlpha.VanillaAlpha);
        }

        /// <summary>Called by the transpiled WrapAroundPlanetSurface in place of its old 0.4 literal.</summary>
        public static float CurrentWorldLabelLift()
        {
            return RSW_RulesKernel.Current(worldLabelLiftEnabled, worldLabelLift, Patch_WorldFeatureText_Lift.VanillaLift);
        }

        // MOD_OPTIONS_RETROFIT_1: shipped value of every public static bool/float/int setting, read from the field initialisers.
        // MUST stay the LAST public static field initialiser in this class (C# runs them in textual order).
        private static readonly Dictionary<string, object> shippedDefaults = SnapshotDefaults();

        private static Dictionary<string, object> SnapshotDefaults()
        {
            var d = new Dictionary<string, object>();
            foreach (FieldInfo f in typeof(RSW_JawaRulesSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
                if (f.FieldType == typeof(bool) || f.FieldType == typeof(float) || f.FieldType == typeof(int))
                    d[f.Name] = f.GetValue(null);
            return d;
        }

        public static void ResetFields(string[] names)
        {
            foreach (string n in names)
            {
                FieldInfo f = typeof(RSW_JawaRulesSettings).GetField(n, BindingFlags.Public | BindingFlags.Static);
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
                : scope == RimMandrake.Shared.SettingScope.NewMapsOnly ? " changes only affect maps or worlds generated afterwards"
                : scope == RimMandrake.Shared.SettingScope.NextPulse ? " changes apply to people, droids and animals that are created, tamed, born or brought back into play afterwards"
                : " changes count in the game you are playing, with no restart. A rule about new arrivals counts only for those who arrive afterwards"));
            RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => ResetFields(names));
            return true;
        }

        private static Vector2 scrollPos;
        private static float viewHeight = 400f;

        private static int drawnWith = -1;

        /// <summary>The game keeps pictures of its people. When a switch that changes how a Jawa is drawn differs from the last look here, by a click, by a
        /// reset or by the test floor, they are all drawn anew.</summary>
        public static void RedrawIfChanged()
        {
            int now = (kitGearShown ? 1 : 0) + (kitBigLights ? 2 : 0);
            if (drawnWith >= 0 && drawnWith != now && Current.ProgramState == ProgramState.Playing) JawaKit.RedrawAll();
            drawnWith = now;
        }

        public void DoWindowContents(Rect inRect)
        {
            RedrawIfChanged();
            Rect view = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(viewHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scrollPos, view);
            Listing_Standard list = new Listing_Standard { ColumnWidth = view.width, maxOneColumn = true };
            list.Begin(view);
            searchQuery = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);

            if (Group(list, "Colony rules", RimMandrake.Shared.SettingScope.Now, new[] { "sowBanEnabled" }))
            {
                list.CheckboxLabeled("Jawa may not sow", ref sowBanEnabled,
                    "Jawa colonists skip planting in grow zones and hydroponics basins (they still "
                  + "harvest, cut plants and chop trees). Off: they sow like anyone else.");
                list.GapLine();
            }

            if (Group(list, "Small bodies", RimMandrake.Shared.SettingScope.Now, new[] { "tooBigEnabled" }))
            {
                list.CheckboxLabeled("Guns and armour can be too big", ref tooBigEnabled,
                    "On: a small person alone with a gun that is too big aims slowly, and a long gun also throws the shooter back a step. A second pair of hands beside the shooter cures both. Heavy armour slows a small wearer. A load too heavy for one small person waits until a second can help carry it. Off: size costs nothing.");
                list.GapLine();
            }

            if (Group(list, "How Jawas look", RimMandrake.Shared.SettingScope.Now, new[] { "kitGearShown", "kitBigLights", "kitClanApart", "kitBornDressed" }))
            {
                list.CheckboxLabeled("Show what a Jawa wears", ref kitGearShown,
                    "On: hats and helmets sit on the hood, armour is strapped on outside, and packs and belts show. Off: a Jawa shows only his robe, his hood and his own things.");
                list.CheckboxLabeled("Larger lights from afar", ref kitBigLights,
                    "On: the two lights under the hood grow to twice their size as you zoom out, so you can still see them. Off: they always keep their true size.");
                list.CheckboxLabeled("No two clan mates look the same", ref kitClanApart,
                    "On: no two Jawas of your colony have the same cloth and hood while a free pair is left. Off: newcomers keep what they came with.");
                list.CheckboxLabeled("Jawas arrive in robe and hood", ref kitBornDressed,
                    "On: every new Jawa arrives with a real robe and hood. Off: some arrive without, and are drawn in rags until they get them.");
                list.GapLine();
            }

            if (Group(list, "Fixes for droids, animals and arrivals", RimMandrake.Shared.SettingScope.NextPulse, new[] { "droidRelationsEnabled", "petNamesEnabled", "pawnKindRedressFixEnabled" }))
            {
                list.CheckboxLabeled("Humanlike droids can have social relations", ref droidRelationsEnabled,
                    "The base game keeps a record of social relations only for creatures of flesh, so humanlike droids are created without one, and anything that looks for it can cause an error. On: each new humanlike droid gets that record. Off: new droids are created without it, and the errors can return.");
                list.CheckboxLabeled("Tamed and newborn animals get real names", ref petNamesEnabled,
                    "On: an animal that is tamed or born in your colony gets a proper name, if its kind has a list of names. A name that you gave is never changed. Off: it gets its kind and a number, such as \"Dromedary 1\".");
                list.CheckboxLabeled("Correct people who arrive as the wrong kind", ref pawnKindRedressFixEnabled,
                    "To fill a raid, a quest, a faction or a dungeon, the game sometimes reuses a person who already exists in the world. That person can arrive as the wrong kind, usually an ordinary colonist in place of the fighter that was asked for. On: they are changed to the right kind and, with Biotech, to the xenotype their faction calls for. Off: the wrong person can still turn up.");
                list.GapLine();
            }

            if (Group(list, "World map labels", RimMandrake.Shared.SettingScope.Now, new[] { "worldLabelAlphaBoostEnabled", "worldLabelAlpha", "worldLabelLiftEnabled", "worldLabelLift" }))
            {
                list.CheckboxLabeled("Make place names on the world map bolder", ref worldLabelAlphaBoostEnabled,
                    "The names of regions, seas and mountain ranges printed across the planet map are faint in the unmodded game. On: they are drawn as strongly as the slider below says, where 1.00 is solid. Off: they keep the game's normal opacity of 0.30.");
                list.Label("  Label opacity: " + worldLabelAlpha.ToString("0.00"));
                worldLabelAlpha = list.Slider(worldLabelAlpha, 0.3f, 1f);
                list.CheckboxLabeled("Lift world feature labels off the surface", ref worldLabelLiftEnabled,
                    "On: the names on the planet map float higher above the ground, at the height set by the slider below, so that the terrain is less likely to cut into the letters. Off: they sit at the game's normal height of 0.40, close to the ground, where parts of a name can sink into it.");
                list.Label("  Label height: " + worldLabelLift.ToString("0.00"));
                worldLabelLift = list.Slider(worldLabelLift, 0.4f, 3f);
                list.GapLine();
            }

            RedrawIfChanged();
            viewHeight = list.CurHeight + 20f;
            list.End();
            Widgets.EndScrollView();
        }
    }

    public class RSW_JawaRulesMod : Mod
    {
        public static RSW_JawaRulesSettings settings;

        public RSW_JawaRulesMod(ModContentPack content) : base(content)
        {
            settings = GetSettings<RSW_JawaRulesSettings>();

            // FULL_LOAD_ALPHAGENES_NRE_1 — MUST fire from this constructor, not from
            // JawaRulesMod's [StaticConstructorOnStartup] static ctor: Mod subclass
            // constructors run during LoadedModManager.CreateModClasses(), before
            // RimWorld.DefGenerator.GenerateImpliedDefs_PreResolve() — the earliest
            // point a Harmony patch can be armed and still be in place for it. See
            // JawaRulesMod.ArmEarlyGuards() and Patch_PawnKindDef_RaceProps_NullGuard
            // in JawaRules.cs for the full root-cause account.
            JawaRulesMod.ArmEarlyGuards();
        }

        public override string SettingsCategory()
        {
            return "Jawa Rules";
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            settings.DoWindowContents(inRect);
        }
    }
}
