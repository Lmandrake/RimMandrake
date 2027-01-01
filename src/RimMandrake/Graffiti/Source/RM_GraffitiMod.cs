using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Verse;

namespace RimMandrake.Graffiti
{
    // ════════════════════════════════════════════════════════════════════
    // MOD_OPTIONS_RETROFIT_1 — Mod Settings for Graffiti.
    //
    // Precedent: src/RimMandrake/GelatinousSlime/Source/SlimeMod.cs and
    // src/RimMandrake/Greentide/Source/RM_GreentideMod.cs (static fields
    // read from everywhere, Scribe_Values in ExposeData).
    //
    // Four things this exposes:
    //   1. Painting enabled — master switch for the graffiti-painting joy
    //      activity AND the mental-break painting spree (both funnel
    //      through JoyGiver_PaintGraffiti / JobGiver_GraffitiPaintingSpree,
    //      which simply hand back no job when off — the ThinkTree falls
    //      through to whatever else a pawn would otherwise do, same as any
    //      vanilla JobGiver returning null).
    //   2. Painting pace — scales how long each mark takes to paint
    //      (RM_GraffitiKernel.PaintTicks; 250 is the base rate).
    //   3. Viewer reaction — the mood/thought effect from noticing a mark
    //      nearby (ThoughtWorker_ViewedGraffitiMark).
    //   4. Breach-bias — raiders funneling their breach target toward a
    //      "Come And Take It" taunt mark (BreachBiasHookMod's Harmony
    //      postfix on BreachingGrid.FindBuildingToBreach).
    //
    // RIMMANDRAKE_BUILD_GRAFFITI_RAIDER_PRESSURE_BLIND_FOUND_ZERO_HITS adds raider pressure (RaiderPressure.cs): its switch, Larger or
    //   Sooner mode, and the push size.
    //
    // GRAFFITI_PUNK_IDEOLIGION_SCOPE_1 adds two more:
    //   5. Raid-exit tagging — a departing hostile pawn leaves its gang's
    //      own mark nearby (RaidExitTaggerMod's Harmony prefix/postfix on
    //      Lord.GotoToil, when a hostile lord turns onto a leaving toil).
    //   6. Scrub protection — own-faction/Devotional marks skip the
    //      ambient home-area auto-clean scan (AutoCleanProtectionMod's
    //      Harmony prefix on WorkGiver_CleanFilth.HasJobOnThing); a
    //      player's explicit right-click "Clean now" always still works.
    // ════════════════════════════════════════════════════════════════════
    public class RM_GraffitiSettings : ModSettings
    {
        public static bool paintingEnabled = true;
        public static int paintIntervalTicks = 250;
        public static bool viewerReactionEnabled = true;
        public static bool breachBiasEnabled = true;
        public static bool raidExitTaggingEnabled = true;
        public static bool autoCleanProtectionEnabled = true;
        public static bool socialEnabled = true;
        public static bool socialMessagesEnabled = true;
        public static bool raiderPressureEnabled = true;
        public static int raiderPressureMode = 0;                                   // 0 larger, 1 sooner (RM_PressureMode)
        public static float raiderPressurePush = RM_GraffitiKernel.PushDefault;
        // The dream (run 2): each new thing has its own switch, and off is 0.1.0's behaviour.
        public static bool factionMemoryEnabled = true;
        public static bool raiderLuresEnabled = true;
        public static bool luminousEnabled = true;
        public static bool secondLooksEnabled = true;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref paintingEnabled, "paintingEnabled", true);
            Scribe_Values.Look(ref paintIntervalTicks, "paintIntervalTicks", 250);
            Scribe_Values.Look(ref viewerReactionEnabled, "viewerReactionEnabled", true);
            Scribe_Values.Look(ref breachBiasEnabled, "breachBiasEnabled", true);
            Scribe_Values.Look(ref raidExitTaggingEnabled, "raidExitTaggingEnabled", true);
            Scribe_Values.Look(ref autoCleanProtectionEnabled, "autoCleanProtectionEnabled", true);
            Scribe_Values.Look(ref socialEnabled, "socialEnabled", true);
            Scribe_Values.Look(ref socialMessagesEnabled, "socialMessagesEnabled", true);
            Scribe_Values.Look(ref raiderPressureEnabled, "raiderPressureEnabled", true);
            Scribe_Values.Look(ref raiderPressureMode, "raiderPressureMode", 0);
            Scribe_Values.Look(ref raiderPressurePush, "raiderPressurePush", RM_GraffitiKernel.PushDefault);
            Scribe_Values.Look(ref factionMemoryEnabled, "factionMemoryEnabled", true);
            Scribe_Values.Look(ref raiderLuresEnabled, "raiderLuresEnabled", true);
            Scribe_Values.Look(ref luminousEnabled, "luminousEnabled", true);
            Scribe_Values.Look(ref secondLooksEnabled, "secondLooksEnabled", true);
            Sanitize();
        }

        /// <summary>0.2.0: a hand-edited config can hold anything ("NaN" parses as a float). Every number is brought back into its
        /// slider's range on load and before each save, so no raid's size or timing is ever computed from a bad one.</summary>
        public static void Sanitize()
        {
            raiderPressurePush = RM_GraffitiKernel.SanePush(raiderPressurePush);
            paintIntervalTicks = RM_GraffitiKernel.SanePaintInterval(paintIntervalTicks);
            if (raiderPressureMode != 0 && raiderPressureMode != 1) raiderPressureMode = 0;
        }

        public void DoWindowContents(Rect inRect)
        {
            Rect view = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(viewHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scrollPos, view);
            Listing_Standard list = new Listing_Standard { ColumnWidth = view.width, maxOneColumn = true };
            list.Begin(view);
            searchQuery = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);

            if (Group(list, "Painting", RimMandrake.Shared.SettingScope.Now, new[] { "paintingEnabled", "paintIntervalTicks" }))
            {
                list.CheckboxLabeled("Graffiti painting", ref paintingEnabled,
                    "Pawns paint marks on walls: for fun, when idle, on your orders, in a painting spree, in reply to a mark about them, and "
                  + "raiders tag on their way out. Off: nobody paints anything, replies included. Marks already on the walls stay, and "
                  + "people still read them unless the switch for what marks mean between people is off too.");
                list.Label((TaggedString)("Painting pace: " + paintIntervalTicks), -1f,
                    "How long a mark takes to paint. At the shipped 250 a tag takes about 8 seconds at normal speed and "
                  + "a wall piece about 47; 60 is four times faster, 1000 four times slower. Lower: more marks per session.");
                paintIntervalTicks = (int)list.Slider(paintIntervalTicks, 60f, 1000f);
                list.GapLine();
            }

            if (Group(list, "Viewer reactions", RimMandrake.Shared.SettingScope.Now, new[] { "socialEnabled", "socialMessagesEnabled", "viewerReactionEnabled" }))
            {
                list.CheckboxLabeled("Marks matter between people", ref socialEnabled,
                    "Colonists read the walls: a mockery humiliates its subject and turns friends against its painter, a tribute or memorial moves people, "
                  + "a fine piece pleases and a clumsy one grates, and they scrub, cross out, paint back or go and confront whoever did it. Each takes it "
                  + "like themselves: a psychopath doesn't care, a nervous soul feels it more, a very neurotic one may break and scrub the walls. "
                  + "Off: none of that, and what it already made anyone feel is forgotten at once.");
                list.CheckboxLabeled("Say so when it happens", ref socialMessagesEnabled,
                    "Lines over a pawn's head when they read a mark, and a message when something starts between people. The thoughts and social log still happen with this off.");
                list.CheckboxLabeled("Feelings while near a mark", ref viewerReactionEnabled,
                    "While a pawn stands near certain marks they feel it: a hostile faction's mark unsettles colonists, another ideoligion's sign bothers colonists of a different creed, and the RimUtinni: Sacred Marks mod adds its own sacred-mark thoughts to the same switch. Off: none of those. This doesn't touch what marks mean between people, which is the first switch in this section.");
                list.GapLine();
            }

            if (Group(list, "Raiders", RimMandrake.Shared.SettingScope.Now, new[] { "breachBiasEnabled", "raidExitTaggingEnabled", "raiderLuresEnabled", "raiderPressureEnabled", "raiderPressureMode", "raiderPressurePush" }))
            {
                list.CheckboxLabeled(RM_GraffitiKernel.BreachSwitchLabel, ref breachBiasEnabled,
                    "A warning glyph (or another mod's taunt mark) draws breaching raiders toward the wall it stands on. Off: breaching raids ignore taunt marks and pick a target the ordinary nearest way, unless drawn by their own blood lure.");
                list.CheckboxLabeled("Raiders tag on their way out", ref raidExitTaggingEnabled,
                    "A departing hostile pawn leaves its own gang's mark on a nearby wall. "
                  + "Off: raiders leave no marks when they exit the map.");
                list.CheckboxLabeled("Raiders leave blood lures", ref raiderLuresEnabled,
                    "A leaving raid may smear a blood lure on an outer wall. While the blood lasts (it weathers over days, faster in rain), that faction is likelier to return and its raids are drawn toward that wall, with breaching raids breaking in there; the pull fades as the blood fades. Cleaners leave a blood lure alone: ordering it scrubbed troubles the cleaner (kind, nervous and wimpish pawns most), painting over it avoids that but may earn a grudge from the band, and crossing it out fools nobody. Needs \"Raiders tag on their way out\" and \"Graffiti painting\" on too. Off: no new lures, and any lure already on a wall acts as a plain raider mark that draws nobody.");
                list.CheckboxLabeled("Raider marks bring them back", ref raiderPressureEnabled,
                    "While a hostile faction's mark stands on your walls in the Home area, that faction comes back harder (or sooner, with the switch below): a letter names it and points at its marks. Scrub or cross out its painted marks, or let them weather away, and the threat lifts; a blood lure still counts even if crossed out, so it must be scrubbed, painted over, or left to weather away. Off: standing marks no longer add raid points or force a sooner return raid (taunt marks and blood lures still follow their own switches).");
                bool sooner = raiderPressureMode == 1;
                list.CheckboxLabeled("Sooner instead of larger", ref sooner,
                    "Off (shipped): a marked faction's raids come with more raid points. On: their raids are their usual size, but they "
                  + "come back within " + RM_GraffitiKernel.SoonerBaseDays + " days divided by the push, once per standing claim.");
                raiderPressureMode = sooner ? 1 : 0;
                list.Label((TaggedString)("Push: x" + raiderPressurePush.ToString("0.0")), -1f,
                    "How hard a standing mark pushes. Larger: raid points times this. Sooner: they return within "
                  + RM_GraffitiKernel.SoonerBaseDays + " days divided by this. Shipped " + RM_GraffitiKernel.PushDefault.ToString("0.0")
                  + "; more marks never push past one mark's push.");
                raiderPressurePush = Mathf.Round(list.Slider(raiderPressurePush, RM_GraffitiKernel.PushMin, RM_GraffitiKernel.PushMax) * 10f) / 10f;
                list.GapLine();
            }

            if (Group(list, "Factions, pigment and variety", RimMandrake.Shared.SettingScope.Now, new[] { "factionMemoryEnabled", "luminousEnabled", "secondLooksEnabled" }))
            {
                list.CheckboxLabeled("Factions remember insults", ref factionMemoryEnabled,
                    "Once a faction's visitors have read an insult to them on your walls, the faction remembers it: while it stands, their goodwill "
                  + "is held " + RM_GraffitiKernel.MemoryColdDrop + " lower (the Factions tab says why; less for a faction already near hostility: an insult alone never turns one hostile). "
                  + "Goodwill they gain meanwhile still shows, held the same amount lower. "
                  + "Scrub it, cross it out or let it weather away, and it comes back over "
                  + RM_GraffitiKernel.MemoryEaseDays + " days. Off: a visit costs goodwill once and nothing is remembered; a remembered insult still on your walls when you switch this off costs what it was holding, once.");
                list.CheckboxLabeled("Luminous marks", ref luminousEnabled,
                    "The \"Paint luminous graffiti\" order: a colonist with Artistic " + RM_GraffitiKernel.LuminousMinArtistic + " or more fetches "
                  + RM_GraffitiKernel.LuminousPigmentPerMark + " luminous pigment and paints a mark that glows and shimmers, is much more beautiful, and never weathers. "
                  + "Off: the order is gone (orders already given wait, unpainted, until it is on again), and luminous marks already on the walls look and count as plain paint and weather like plain paint from then on.");
                list.CheckboxLabeled("A second look for single-picture marks", ref secondLooksEnabled,
                    "Marks that otherwise have one drawing (the creed glyphs, the crown, gear, fist and fight-night stencils, and the ideoligion sigils) get a second look, so a wall of them isn't a row of copies. Off: those marks show only their first look.");
                list.GapLine();
            }

            if (Group(list, "Cleaning", RimMandrake.Shared.SettingScope.Now, new[] { "autoCleanProtectionEnabled" }))
            {
                list.CheckboxLabeled("Protect own/devotional marks from auto-clean", ref autoCleanProtectionEnabled,
                    "Cleaning rounds and Clean Room skip your colony's own marks, devotional marks, and tributes. Off: ordinary cleaning takes them too, though cleaners still leave raiders' blood lures alone while \"Raiders leave blood lures\" is on. The \"Scrub graffiti\" order and right-click cleaning still work either way, except that a colonist who hates a mockery's subject still refuses to clean it.");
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
            foreach (FieldInfo f in typeof(RM_GraffitiSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
                if (f.FieldType == typeof(bool) || f.FieldType == typeof(float) || f.FieldType == typeof(int))
                    d[f.Name] = f.GetValue(null);
            return d;
        }

        public static void ResetFields(string[] names)
        {
            foreach (string n in names)
            {
                FieldInfo f = typeof(RM_GraffitiSettings).GetField(n, BindingFlags.Public | BindingFlags.Static);
                if (f != null && shippedDefaults.TryGetValue(n, out object v)) f.SetValue(null, v);
            }
        }

        private static string searchQuery = "";
        private static readonly HashSet<string> collapsedSections = new HashSet<string>();

        /// <summary>Section header (click to collapse), a scope tag line, and a per-section reset. Returns whether the controls
        /// should draw. Scope AUDITED per setting against its read site (2026-10-10): every Graffiti setting is read by a job
        /// giver, work giver, job driver tick, thought worker or a Harmony prefix at the moment it fires, none at map generation, so all are [now].</summary>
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

    public class RM_GraffitiMod : Mod
    {
        public static RM_GraffitiSettings settings;

        public RM_GraffitiMod(ModContentPack content) : base(content)
        {
            settings = GetSettings<RM_GraffitiSettings>();
        }

        public override string SettingsCategory()
        {
            return "Graffiti";
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            settings.DoWindowContents(inRect);
        }

        /// <summary>The looks switches change what is already drawn: every map's marks are reprinted when the window closes.</summary>
        public override void WriteSettings()
        {
            base.WriteSettings();
            RM_GraffitiSettings.Sanitize();
            if (Current.ProgramState != ProgramState.Playing) return;
            RM_GraffitiDream.RedrawAllMarks();
            // 0.3.9 (code lead 4 of review 038): "Factions remember insults" switched off is settled here, not up to 250 ticks later (or
            // never while paused): until then the Factions tab showed the unheld base, then dropped back by the charge
            GameComponent_GraffitiMemory.Get?.Refresh();
            Find.GoodwillSituationManager?.RecalculateAll(canSendHostilityChangedLetter: false);
        }
    }
}
