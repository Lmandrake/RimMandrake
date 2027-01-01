using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Xml;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Biomes
{
    // ════════════════════════════════════════════════════════════════════
    // BAROQUE_BIOMES_COMPOSE_1 — the settings shell of "RimMandrake: Baroque
    // Biomes" (spec: design/RimMandrake/biome_mod_unification_spec.md §5).
    //
    // The roster is NOT hardcoded here. deploy_custom_mods.py --compose biomes
    // writes Biomes.roster.xml at the unified mod's root from
    // src/RimMandrake/Biomes.compose.json (key, label, blurb, group, and the
    // concrete BiomeDef defNames each entry ships), and this reads it.
    //
    // WHAT A TOGGLE GATES TODAY (Wave 0):
    //   worldgen only — every BiomeDef of a toggled-off entry gets
    //   generatesNaturally = false, which is the one gate
    //   WorldGenStep_Terrain.BiomeFrom reads (decompiled 1.6: `implemented &&
    //   generatesNaturally && Worker.CanPlaceOnLayer`). No Harmony, no def is
    //   unloaded, nothing is saved in the game file; the original value is
    //   restored when the toggle comes back on.
    // MECHANICS (spec §5 arm 2): each biome's own assembly reads
    //   RM_BiomesSettings.Enabled(key) by reflection (it still ships standalone,
    //   where this DLL is absent) and adds its key to mechanicsGated. Wired
    //   biome by biome; today only Pyrelands (PyrelandsMechanicsGate.cs).
    // ════════════════════════════════════════════════════════════════════
    public class RosterEntry
    {
        public string key;
        public string label;
        public string group;
        public string blurb;
        public List<string> biomeDefs = new List<string>();
    }

    public class RM_BiomesSettings : ModSettings
    {
        // Absent key = enabled. Defaults = shipped behaviour = ALL ON.
        public Dictionary<string, bool> enabled = new Dictionary<string, bool>();

        // PACK_ANIMALS_RESTORE_EMPTY_SADDLES (decision taken by question card 2026-10-11, "add them to vanilla
        // factions"): every faction trader group carries our own pack beasts (RM_Tirbak, RM_Vellak, RM_Vaalok), so a
        // caravan can reach the biomes whose pack list names only them. Read by RM_PatchOperationBiomesSettingGate at
        // patch time, so a change takes effect on the NEXT game start.
        public static bool ownedCaravanCarriers = true;

        // CANOPY_LAYER_BUILD_ROOF_OF_THE_WORLD (owner 2026-10-18): trees whose def carries RM_CanopyExtension (the Titanic
        // tier) draw their trunk always and their canopy only when zoomed out below canopyThresholdPx screen pixels per
        // cell, fading in over canopyFadePx (RM_Canopy.cs). Off = the vanilla whole-tree picture. Applies at once.
        public static bool canopyEnabled = true;
        public static float canopyThresholdPx = CanopyMath.DefaultThresholdPx;
        public static float canopyFadePx = CanopyMath.DefaultFadePx;

        // THE LOOK OF THE WORLD MAP (RM_WorldLooks.cs; his words of 2026-12-29: "make these settings in the game rather than having to
        // decide now"). "Today" or the key of a look in WorldLooks/looks.xml. The switches below draw today's look. Looks only. At once.
        public const string DefaultMapLook = "Orbit";     // since a judge that did not make it called its live pictures close to the painting (2026-12-29)
        public static string worldMapLook = DefaultMapLook;

        // WORLDMAP_BORDER_BLEND (2026-10-20): soft gradients between neighbouring land biomes on the planet, and seas that
        // deepen away from the coast (RM_WorldLook.cs). Looks only; the world is untouched. Applies at once.
        public static bool worldBorderBlend = true;
        public static bool worldSeaDepth = true;
        // SEABED_LAYER_DESIGN_ITS_OWN_SEA_FLOOR (2026-11-26): the sea-floor layer drawn on its own: basins darken away from
        // the coast above, the floor under dry land is dimmed as "the continent above", soft borders between floor faces
        // (RM_WorldLook.BuildSeabed). Looks only. Applies at once.
        public static bool worldSeabedShading = true;

        // BIOME SWIRLS (owner by card 2026-10-20, WORLD_FACES_REDRAW_ABYSS_ROT_RUST): a continuous swirl layer drawn over the
        // whole of the Abyss and The Rot on the planet (RM_WorldLook.BuildSwirls). Looks only. Applies at once.
        public static bool worldBiomeSwirls = true;

        // PER-SEA FILMS (SEA_FILMS_TUNE_PER_SEA_CHILL_UNLIT): The Chill draws no sea films, so it reads darker than every
        // other sea (RM_WorldLook.seaFilmOverrides). Off: it takes the shared films again. Looks only. Applies at once.
        public static bool worldChillUnlit = true;

        // SEA GLASS (TWILIGHT_GLASS_WIRE_INTO_SWIRL_LAYER): stained-glass panes of life over the whole Twilight Sea
        // (RM_WorldLook.glassBiomes). Its own switch, apart from the land swirls. Looks only. Applies at once.
        public static bool worldTwilightGlass = true;

        // THE SCALD BOILS, THE GREY SEA IS MILK (RM_WorldSeaLooks.cs, his words of 2026-12-29). Each off until he has seen it.
        // The strengths need no redraw. Looks only. Applies at once. RimWorld 1.7 only.
        public static bool worldScaldBoils = true;
        public static float worldScaldSteam = 1f;
        public static bool worldGreyMilk = true;
        public static float worldGreyMilkStrength = 1f;

        // THIN SNOW on the cold land of a chosen look (RM_WorldLooks.cs, his words of 2026-12-30: "I did like the white snow dusting over the
        // landscape before, it was just too thick and obscured the biome. Putting some back would be welcome."). 0 = none, 1 = thin, 2 = the
        // most. At once, with no redraw. RimWorld 1.7 only.
        public static float worldThinSnow = 1f;

        // LIVING EFFECTS (RM_WorldEffects.cs, his words of 2026-12-30: "Try them all please."). A switch for each RM_WorldEffectDef by its
        // defName (absent = the default of the def) and one strength for all. Looks only. At once, with no redraw. RimWorld 1.7 only.
        public static Dictionary<string, bool> worldEffects = new Dictionary<string, bool>();
        public static float worldEffectStrength = 1f;

        // SETTLEMENTS (RM_WorldSettlements.cs, his words of 2026-12-30: "I completely accept your proposal for the "blended solution""): a town close
        // by, a worn metal seal from afar, a hologram with sign and name under the mouse. Off: the icons of the game. Looks only. At once.
        public static bool worldSettlements = true;

        // ZOOM (RM_WorldZoom.cs, his words of 2026-12-31: "There's histerisys in the zoom on the planet."): the wheel comes back from the view from orbit at the
        // height where it went there. Off: the game's own way, back only close to the ground. At once.
        public static bool worldZoomJoined = true;

        // ASTEROIDS (RM_WorldAsteroids.cs, his words of 2026-12-30: "Yes the asteroids should be made to look gorgeous and realistic, and they should have a
        // day and night side for sure."): solid rocks in the light of the sun. Off: the icons of the game. Looks only. At once.
        public static bool worldAsteroids = true;

        // THE BELT (RM_WorldBelt.cs, the user, 2026-12-31: "There need to be WAY more asteroids as well in their own rough ring orbiting the terminator"): rubble
        // round the asteroids that one can fly to. Scenery. Off: no rubble. Density: how much of it, 1 = as shipped. At once. RimWorld 1.7 only.
        public static bool asteroidBelt = true;
        public static float asteroidBeltDensity = 1f;

        // NAMES OF LANDS AND SEAS (RM_WorldNames.cs, his words of 2026-12-31: "They are faint white ghosts that seem far too large and rather in the
        // way, while adding little."): our own map lettering, sized to each land. Off: the names of the game. Looks only. At once.
        public static bool worldNames = true;
        public static float worldNamesSize = 1f;

        // SEA FACES (RM_WorldTerrainShader): each sea shows the face he picked on 2026-10-24. RimWorld 1.7's own ocean shader mixes
        // every sea of -320 m and deeper to one flat navy, and all four lie at -350 m. Looks only. Applies at once.
        public static bool worldSeaFaces = true;

        // BIOME DECALS (WORLD_DECALS_BUILD_ATLAS_PIPELINE_ONCE): 2-3 small glyphs per flat land tile from the biome's own atlas
        // (World/Decals/<defName>), fading out as the camera rises past mid zoom (RM_WorldDecals.cs). Looks only. Applies at once.
        public static bool worldBiomeDecals = true;

        // SOFT HILLS (2026-10-20): our own hill decal art on the planet's shared hill materials (RM_WorldLook.ApplyHills).
        // Looks only; hilliness is untouched. Applies at once.
        public static bool worldSoftHills = true;

        // SUN-LIT PEAKS (owner by card 2026-10-20, WORLD_MOUNTAINS_REDRAW_PEAKS_NOT_FIELDS): hills and mountains drawn as
        // peak clusters turned to face the substellar point (RM_WorldPeaks.cs). Looks only. Applies at once (redraw).
        public static bool worldSunPeaks = true;

        // WORLD_PATHS_READABLE (2026-10-20): road colours/widths and river colour/width/material on the planet
        // (RM_WorldPaths.cs). Looks only; links are untouched. Applies at once.
        public static bool worldReadablePaths = true;

        // RIVERS_ROADS_REDESIGN_WORTH_LOOKING_AT (2026-11-02): rivers drawn as rivers (thin at the head, widening, fanning at
        // the mouth, thinning to a dry trace where they die inland, a pale bank and a faint highlight) and roads worn by
        // kind (dirt in worn dashes, stone lighter, the ancient highway broken in pieces). Both ride on readable paths
        // (they need its river material); looks only, links untouched. Applies at once (the planet redraws).
        public static bool worldDrawnRivers = true;
        public static bool worldWornRoads = true;

        // SOFT LANDMARK ICONS (owner by card 2026-10-20, LANDMARK_ICONS_DECIDE_THE_REAL_SPECKLE): Odyssey landmark icons
        // draw smaller and fainter on the planet, back to full near the ground (RM_WorldLandmarks.cs). Looks only; which
        // tiles carry landmarks is untouched. Applies at once.
        public static bool worldSoftLandmarks = true;
        public static float worldLandmarkSize = 0.6f;
        public static float worldLandmarkOpacity = 0.55f;
        public static bool worldLandmarksFullClose = true;

        // THE LINE OF ASTEROIDS (RM_AsteroidLine.cs, his words of 2026-12-30: "They should orbit around the terminator"). New asteroids only.
        public static bool asteroidLine = true;

        // A ship may land on a tile of impassable mountains (RM_LandOnPeaks.cs). Off: the game's own refusal. Applies at once.
        public static bool landOnPeaks = true;

        // MARKED PLACES (RM_KnownPlaces.cs, his card of 2026-12-30: "Famous ones shown, the rest found by flying over them or landing near them both").
        // The distances are in tiles; why 5 and 3: design/specs/2026-12-30-marked-places/boundary.md. At once.
        public const float DefaultFlightReach = 5f, DefaultStandReach = 3f;
        public static bool placesShowAll = false;
        public static bool placesSigns = true;
        public static float placesFlightReach = DefaultFlightReach;
        public static float placesStandReach = DefaultStandReach;
        public const float DefaultThin = 1f;                     // how much the signs thin out from afar; 0: each sign at every height
        public static float placesThin = DefaultThin;

        /// <summary>The planet-look block back to its shipped values (the defaults in the field initialisers above).</summary>
        public static void ResetWorldLook()
        {
            worldMapLook = DefaultMapLook;
            worldBorderBlend = true;
            worldSeaDepth = true;
            worldSeabedShading = true;
            worldBiomeSwirls = true;
            worldChillUnlit = true;
            worldTwilightGlass = true;
            worldScaldBoils = true;
            worldScaldSteam = 1f;
            worldGreyMilk = true;
            worldGreyMilkStrength = 1f;
            RM_WorldLooks.Snow("1");
            worldEffects.Clear();
            worldEffectStrength = 1f;
            worldSettlements = true;
            worldZoomJoined = true;
            worldAsteroids = true;
            asteroidBelt = true;
            asteroidBeltDensity = 1f;
            worldNames = true;
            worldNamesSize = 1f;
            worldSeaFaces = true;
            worldBiomeDecals = true;
            worldSoftHills = true;
            worldSunPeaks = true;
            worldReadablePaths = true;
            worldDrawnRivers = true;
            worldWornRoads = true;
            worldSoftLandmarks = true;
            worldLandmarkSize = 0.6f;
            worldLandmarkOpacity = 0.55f;
            worldLandmarksFullClose = true;
        }

        public static RM_BiomesSettings Instance;

        // Roster keys whose own mod gates its mechanics on Enabled(key), added by that mod at startup by reflection
        // (Pyrelands: PyrelandsMechanicsGate). Drives the tooltip only; nothing here enforces it.
        public static readonly HashSet<string> mechanicsGated = new HashSet<string>();

        public static bool Enabled(string key)
        {
            if (Instance == null || key == null) return true;
            return !Instance.enabled.TryGetValue(key, out bool on) || on;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Collections.Look(ref enabled, "enabled", LookMode.Value, LookMode.Value);
            Scribe_Values.Look(ref ownedCaravanCarriers, "ownedCaravanCarriers", true);
            Scribe_Values.Look(ref asteroidLine, "asteroidLine", true);
            Scribe_Values.Look(ref landOnPeaks, "landOnPeaks", true);
            Scribe_Values.Look(ref placesShowAll, "placesShowAll", false);
            Scribe_Values.Look(ref placesSigns, "placesSigns", true);
            Scribe_Values.Look(ref placesFlightReach, "placesFlightReach", DefaultFlightReach);
            Scribe_Values.Look(ref placesStandReach, "placesStandReach", DefaultStandReach);
            Scribe_Values.Look(ref placesThin, "placesThin", DefaultThin);
            Scribe_Values.Look(ref canopyEnabled, "canopyEnabled", true);
            Scribe_Values.Look(ref canopyThresholdPx, "canopyThresholdPx", CanopyMath.DefaultThresholdPx);
            Scribe_Values.Look(ref canopyFadePx, "canopyFadePx", CanopyMath.DefaultFadePx);
            Scribe_Values.Look(ref worldMapLook, "worldMapLook", DefaultMapLook);
            if (worldMapLook.NullOrEmpty()) worldMapLook = DefaultMapLook;
            Scribe_Values.Look(ref worldBorderBlend, "worldBorderBlend", true);
            Scribe_Values.Look(ref worldSeaDepth, "worldSeaDepth", true);
            Scribe_Values.Look(ref worldSeabedShading, "worldSeabedShading", true);
            Scribe_Values.Look(ref worldBiomeSwirls, "worldBiomeSwirls", true);
            Scribe_Values.Look(ref worldChillUnlit, "worldChillUnlit", true);
            Scribe_Values.Look(ref worldTwilightGlass, "worldTwilightGlass", true);
            Scribe_Values.Look(ref worldScaldBoils, "worldScaldBoils", true);
            Scribe_Values.Look(ref worldScaldSteam, "worldScaldSteam", 1f);
            Scribe_Values.Look(ref worldGreyMilk, "worldGreyMilk", true);
            Scribe_Values.Look(ref worldGreyMilkStrength, "worldGreyMilkStrength", 1f);
            Scribe_Values.Look(ref worldThinSnow, "worldThinSnow", 1f);
            Scribe_Collections.Look(ref worldEffects, "worldEffects", LookMode.Value, LookMode.Value);
            if (worldEffects == null) worldEffects = new Dictionary<string, bool>();
            Scribe_Values.Look(ref worldEffectStrength, "worldEffectStrength", 1f);
            Scribe_Values.Look(ref worldSettlements, "worldSettlements", true);
            Scribe_Values.Look(ref worldZoomJoined, "worldZoomJoined", true);
            Scribe_Values.Look(ref worldAsteroids, "worldAsteroids", true);
            Scribe_Values.Look(ref asteroidBelt, "asteroidBelt", true);
            Scribe_Values.Look(ref asteroidBeltDensity, "asteroidBeltDensity", 1f);
            Scribe_Values.Look(ref worldNames, "worldNames", true);
            Scribe_Values.Look(ref worldNamesSize, "worldNamesSize", 1f);
            Scribe_Values.Look(ref worldSeaFaces, "worldSeaFaces", true);
            Scribe_Values.Look(ref worldBiomeDecals, "worldBiomeDecals", true);
            Scribe_Values.Look(ref worldSoftHills, "worldSoftHills", true);
            Scribe_Values.Look(ref worldSunPeaks, "worldSunPeaks", true);
            Scribe_Values.Look(ref worldReadablePaths, "worldReadablePaths", true);
            Scribe_Values.Look(ref worldDrawnRivers, "worldDrawnRivers", true);
            Scribe_Values.Look(ref worldWornRoads, "worldWornRoads", true);
            Scribe_Values.Look(ref worldSoftLandmarks, "worldSoftLandmarks", true);
            Scribe_Values.Look(ref worldLandmarkSize, "worldLandmarkSize", 0.6f);
            Scribe_Values.Look(ref worldLandmarkOpacity, "worldLandmarkOpacity", 0.55f);
            Scribe_Values.Look(ref worldLandmarksFullClose, "worldLandmarksFullClose", true);
            if (enabled == null) enabled = new Dictionary<string, bool>();
        }
    }

    public class RM_BiomesMod : Mod
    {
        public const string LogPrefix = "[Baroque Biomes] ";
        public static RM_BiomesMod Instance;
        public static RM_BiomesSettings settings;
        public static List<RosterEntry> roster = new List<RosterEntry>();

        private Vector2 scroll;

        public RM_BiomesMod(ModContentPack content) : base(content)
        {
            Instance = this;
            settings = GetSettings<RM_BiomesSettings>();
            // What the planet was last drawn with = the SAVED settings, so the first change after a load redraws it
            // (an all-on seed missed the redraw when a saved-off toggle was turned on).
            worldLookShown = WorldLookKey();
            peaksShown = RM_BiomesSettings.worldSunPeaks;
            placesShown = PlacesKey();
            canopyShown = RM_BiomesSettings.canopyEnabled;
            RM_BiomesSettings.Instance = settings;
            roster = ReadRoster(Path.Combine(content.RootDir, "Biomes.roster.xml"));
        }

        private static List<RosterEntry> ReadRoster(string path)
        {
            var list = new List<RosterEntry>();
            if (!File.Exists(path))
            {
                Log.Error(LogPrefix + "no Biomes.roster.xml at " + path
                          + " — this folder was not built by deploy_custom_mods.py --compose biomes. "
                          + "No biome toggles are available.");
                return list;
            }
            var doc = new XmlDocument();
            doc.Load(path);
            foreach (XmlNode n in doc.DocumentElement.SelectNodes("entry"))
            {
                var e = new RosterEntry
                {
                    key = n.Attributes["key"]?.Value,
                    label = n.Attributes["label"]?.Value,
                    group = n.Attributes["group"]?.Value ?? "biome",
                    blurb = n.SelectSingleNode("blurb")?.InnerText ?? "",
                };
                foreach (XmlNode b in n.SelectNodes("biomeDef"))
                    e.biomeDefs.Add(b.InnerText.Trim());
                list.Add(e);
            }
            return list;
        }

        public override string SettingsCategory() => "RimMandrake: Baroque Biomes";

        public override void WriteSettings()
        {
            base.WriteSettings();
            RM_BiomesGate.Apply("settings changed");
            if (canopyShown != RM_BiomesSettings.canopyEnabled)
            {
                canopyShown = RM_BiomesSettings.canopyEnabled;
                RM_Canopy.Reprint();
            }
            if (placesShown != PlacesKey())
            {
                placesShown = PlacesKey();
                RM_KnownPlaces.Redraw();
            }
            if (worldLookShown != WorldLookKey())
            {
                worldLookShown = WorldLookKey();
                RM_WorldTerrainShader.ApplySeaFaces();
                if (Current.ProgramState == ProgramState.Playing) Find.World?.renderer?.SetAllLayersDirty();
            }
            if (RM_WorldLook.hillsApplied != RM_BiomesSettings.worldSoftHills) RM_WorldLook.ApplyHills("settings changed");
            if (peaksShown != RM_BiomesSettings.worldSunPeaks)
            {
                peaksShown = RM_BiomesSettings.worldSunPeaks;
                if (Current.ProgramState == ProgramState.Playing) Find.World?.renderer?.SetAllLayersDirty();
            }
            if (RM_WorldPaths.applied != RM_BiomesSettings.worldReadablePaths
                || RM_WorldPaths.drawnRivers != RM_BiomesSettings.worldDrawnRivers
                || RM_WorldPaths.wornRoads != RM_BiomesSettings.worldWornRoads)
            {
                RM_WorldPaths.Apply("settings changed");
                if (Current.ProgramState == ProgramState.Playing) Find.World?.renderer?.SetAllLayersDirty();
            }
        }

        string worldLookShown;
        static string WorldLookKey() => RM_BiomesSettings.worldMapLook + "/" + RM_BiomesSettings.worldBorderBlend + "/" + RM_BiomesSettings.worldSeaDepth + "/"
            + RM_BiomesSettings.worldSeabedShading + "/"
            + RM_BiomesSettings.worldBiomeSwirls + "/" + RM_BiomesSettings.worldBiomeDecals + "/"
            + RM_BiomesSettings.worldChillUnlit + "/" + RM_BiomesSettings.worldTwilightGlass + "/"
            + RM_BiomesSettings.worldScaldBoils + "/" + RM_BiomesSettings.worldGreyMilk + "/" + RM_BiomesSettings.worldSeaFaces;
        bool peaksShown = true;
        int placesShown;
        static int PlacesKey() => (RM_BiomesSettings.placesShowAll ? 1 : 0) + (RM_BiomesSettings.placesSigns ? 2 : 0);      // both change which landforms the planet draws

        // MOD_OPTIONS_RETROFIT_1: per-entry toggles live in the Scribed RM_BiomesSettings.enabled dictionary (absent key = on).
        // Scope AUDITED against the read site (2026-10-10): RM_BiomesGate.Apply writes BiomeDef.generatesNaturally, which only
        // WorldGenStep_Terrain.BiomeFrom reads -> NewMapsOnly for an entry that ships BiomeDefs. Its other readers are the member mods
        // listed in RM_BiomesSettings.mechanicsGated (live: those mechanics stop on existing maps). An entry with no BiomeDefs and no
        // mechanics reader (every engine/mechanic entry today) gates nothing yet: DEAD.
        private float viewHeight = 1200f;
        private static bool canopyShown = true;
        private string searchQuery = "";
        private static readonly HashSet<string> collapsedSections = new HashSet<string>();

        private static bool Group(Listing_Standard list, string title, string note, string searchQuery, List<RosterEntry> members)
        {
            bool searching = !string.IsNullOrWhiteSpace(searchQuery);
            if (searching)
            {
                bool hit = RimMandrake.Shared.SettingsKitCore.Matches(title, searchQuery);
                foreach (var e in members)
                    if (!hit && (RimMandrake.Shared.SettingsKitCore.Matches(e.label ?? "", searchQuery)
                                 || RimMandrake.Shared.SettingsKitCore.Matches(e.key ?? "", searchQuery))) hit = true;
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
            list.Label(note);
            RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () =>
            {
                foreach (var e in members) settings.enabled.Remove(e.key);   // absent key = on = the shipped default
            });
            return true;
        }

        // One choice of five. It applies when it is clicked, with the settings page still open over the globe.
        void WorldMapLookChoice(Listing_Standard list)
        {
            Text.Font = GameFont.Medium;
            list.Label("World map look [now]");
            Text.Font = GameFont.Small;
            string was = RM_BiomesSettings.worldMapLook;
            if (list.RadioButton("Today's look: the drawn map, with soft borders, small marks and sun-lit peaks. The planet switches below belong to it.",
                    was == RM_WorldLooks.Today || !RM_WorldLooks.CanDraw))
                RM_BiomesSettings.worldMapLook = RM_WorldLooks.Today;
            foreach (RM_WorldLookTable.Look l in RM_WorldLooks.Table.looks)
            {
                bool ready = RM_WorldLooks.Ready(l.key);
                GUI.color = ready ? Color.white : Color.gray;
                if (list.RadioButton(l.label + ": " + l.blurb + (ready ? "" : RM_WorldLooks.CanDraw ? " (Not here yet: its pictures are not in this version.)" : " (Needs RimWorld 1.7.)"), was == l.key && ready, 0f,
                        ready ? "Looks only: tiles, borders, roads, rivers and landmarks stay as they are. The planet redraws at once."
                              : RM_WorldLooks.CanDraw ? "The pictures of this look are not in this version of the mod." : "Needs RimWorld 1.7.") && ready)
                    RM_BiomesSettings.worldMapLook = l.key;
            }
            GUI.color = Color.white;
            if (!RM_WorldLooks.CanDraw) list.Label("The other looks need RimWorld 1.7.");
            else if (RM_BiomesSettings.worldMapLook != RM_WorldLooks.Today)
                list.Label("This look draws its own borders, high ground, seas, rivers, roads and landmarks. Of the switches below only those for the boiling "
                           + "Scald, the milk of the Grey Sea and the sea floor still show.");
            if (RM_WorldLooks.Chosen() != null)
            {
                float snow = list.SliderLabeled("Thin snow on the dark side: " + (RM_BiomesSettings.worldThinSnow <= 0f ? "none" : RM_BiomesSettings.worldThinSnow.ToStringPercent())
                    + " (default 100%)", RM_BiomesSettings.worldThinSnow, 0f, 2f, 0.5f,
                    "Dry snow blown over the cold land beyond the edge of night: behind the ridges, on the heights and in the hollows, more where it is "
                    + "colder. At 100% each biome stays easy to tell from the next; at 200% it hides much of the land. 0% is none.\n\nLooks only. Takes effect at once.");
                snow = Mathf.Round(snow * 20f) / 20f;
                if (snow != RM_BiomesSettings.worldThinSnow) RM_WorldLooks.Snow(snow.ToString(System.Globalization.CultureInfo.InvariantCulture));
            }
            if (RM_BiomesSettings.worldMapLook != was) WriteSettings();
            list.Gap(6f);
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            Rect view = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(viewHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scroll, view);
            var list = new Listing_Standard { ColumnWidth = view.width, maxOneColumn = true };
            list.Begin(view);
            searchQuery = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);

            list.Label("One toggle per roster entry. An entry that ships biomes stops those biomes being placed on new worlds "
                     + "(WORLDGEN-AFFECTING; takes effect on the next new world). Existing maps keep their terrain and creatures; "
                     + "no content is unloaded.");
            list.GapLine();

            if (string.IsNullOrWhiteSpace(searchQuery)
                || RimMandrake.Shared.SettingsKitCore.Matches("caravan pack animals traders", searchQuery))
            {
                list.CheckboxLabeled("Traders bring our pack animals [next game start]", ref RM_BiomesSettings.ownedCaravanCarriers,
                    "Every faction's trade caravans may lead tirbak, vellak and vaalok as pack animals. Without them no land "
                    + "trade caravan can reach the Weeping Stones or the Stillsand, whose only pack animals they are.\n\n"
                    + "Default: on. Takes effect on the next game start (it edits faction defs while the game loads).");
                RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => RM_BiomesSettings.ownedCaravanCarriers = true);
                list.GapLine();
            }

            if (string.IsNullOrWhiteSpace(searchQuery)
                || RimMandrake.Shared.SettingsKitCore.Matches("gravship land landing impassable mountains peaks contagion", searchQuery))
            {
                list.CheckboxLabeled("A gravship can land on impassable mountains [now]", ref RM_BiomesSettings.landOnPeaks,
                    "The highest peaks, such as those of the Contagion, take a ship like any other mountain. People on foot still cannot cross them: whoever "
                    + "walks off such a map comes out on the nearest open ground and cannot walk back to the ship.\n\n"
                    + "Off: the game refuses such a tile, as it does without this mod.\n\nDefault: on. Takes effect at once. A ship that already stands there stays.");
                RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => RM_BiomesSettings.landOnPeaks = true);
                list.GapLine();
            }

            if (string.IsNullOrWhiteSpace(searchQuery)
                || RimMandrake.Shared.SettingsKitCore.Matches("asteroids orbit line ring terminator space", searchQuery))
            {
                list.CheckboxLabeled("Asteroids stand in a line round the edge of day [new asteroids]", ref RM_BiomesSettings.asteroidLine,
                    "On a planet whose sun stands still, asteroids stand evenly in one ring over the line between day and night, so each of them has one side "
                    + "that is always lit and one that is always dark. A few have left the line. An asteroid of a quest joins the line when the line "
                    + "passes near your colony, and otherwise stays near you.\n\nOff: the game scatters them, as it does without this mod.\n\n"
                    + "Default: on. Asteroids that are already there stay where they are.");
                RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => RM_BiomesSettings.asteroidLine = true);
                list.GapLine();
            }

            if (string.IsNullOrWhiteSpace(searchQuery)
                || RimMandrake.Shared.SettingsKitCore.Matches("marked places world map signs landmarks vaults ruins oasis vents found known spent explore fly windows caravan", searchQuery))
            {
                Text.Font = GameFont.Medium;
                list.Label("Marked places [now]");
                Text.Font = GameFont.Small;
                list.CheckboxLabeled("Show every place from the start", ref RM_BiomesSettings.placesShowAll,
                    "Off: the clan knows the famous places and those along the roads of the day side. It finds the others when the ship flies past them or "
                    + "when the ship or a caravan stands near them.\n\nOn: every place shows on the world map. What the clan has found itself stays saved, so you can "
                    + "switch this off again.\n\nDefault: off. Takes effect at once.");
                list.CheckboxLabeled("Signs on the world map", ref RM_BiomesSettings.placesSigns,
                    "A small painted thing in the land on each place that the clan knows: a launch gantry, a sealed vault, an oasis, a vent that smokes, giant bones and eleven more. "
                    + "A place that the clan has stripped keeps it as a grey ruin.\n\nOff: no signs. The plain painted ground and the text of the tile stay.\n\nDefault: on. Takes effect at once.");
                RM_BiomesSettings.placesThin = Mathf.Round(list.SliderLabeled("    Fewer signs from afar: "
                    + RM_BiomesSettings.placesThin.ToStringPercent() + " (default " + RM_BiomesSettings.DefaultThin.ToStringPercent() + ")",
                    RM_BiomesSettings.placesThin, 0f, 2f, 0.5f,
                    "From far above, one sign stands for its neighbours of the same kind and gives way to the seal of a town. As the camera comes down each sign parts from "
                    + "the others, and close by every known place has its own.\n\n0%: every sign at every height.\n\nTakes effect at once.") * 20f) / 20f;
                RM_BiomesSettings.placesFlightReach = Mathf.Round(list.SliderLabeled("    Seen from the ship in flight: "
                    + RM_BiomesSettings.placesFlightReach.ToString("0") + " tiles (default " + RM_BiomesSettings.DefaultFlightReach.ToString("0") + ")",
                    RM_BiomesSettings.placesFlightReach, 0f, 15f, 0.5f,
                    "How far to each side of its path the clan sees places from the windows. At 5 a flight of 20 tiles finds two or three new places."));
                RM_BiomesSettings.placesStandReach = Mathf.Round(list.SliderLabeled("    Seen from the ground: "
                    + RM_BiomesSettings.placesStandReach.ToString("0") + " tiles (default " + RM_BiomesSettings.DefaultStandReach.ToString("0") + ")",
                    RM_BiomesSettings.placesStandReach, 0f, 10f, 0.5f,
                    "How far from its tile a landed ship, a colony or a caravan finds places. 0: only the place that it stands on."));
                RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () =>
                {
                    RM_BiomesSettings.placesShowAll = false;
                    RM_BiomesSettings.placesSigns = true;
                    RM_BiomesSettings.placesFlightReach = RM_BiomesSettings.DefaultFlightReach;
                    RM_BiomesSettings.placesStandReach = RM_BiomesSettings.DefaultStandReach;
                    RM_BiomesSettings.placesThin = RM_BiomesSettings.DefaultThin;
                });
                list.GapLine();
            }

            if (string.IsNullOrWhiteSpace(searchQuery)
                || RimMandrake.Shared.SettingsKitCore.Matches("canopy trees titanic trunk zoom forest crown", searchQuery))
            {
                list.CheckboxLabeled("Titanic trees: trunk close up, canopy zoomed out [now]", ref RM_BiomesSettings.canopyEnabled,
                    "The largest trees (the sweetline tree) draw only their trunk when you are zoomed in, so the colony under "
                    + "them stays visible. Zoom out and their canopy fades in over the trunk, so a forested map reads as a forest. "
                    + "Pawns always draw on top of the canopy.\n\nOff: these trees draw their whole picture at every zoom, as "
                    + "vanilla does.\n\nDefault: on. Takes effect at once on running maps.");
                if (RM_BiomesSettings.canopyEnabled)
                {
                    RM_BiomesSettings.canopyThresholdPx = list.SliderLabeled("    Canopy appears below: "
                        + RM_BiomesSettings.canopyThresholdPx.ToString("0") + " px per cell (default "
                        + CanopyMath.DefaultThresholdPx.ToString("0") + ")",
                        RM_BiomesSettings.canopyThresholdPx, CanopyMath.MinThresholdPx, CanopyMath.MaxThresholdPx, 0.5f,
                        "How far out you must zoom before the canopy shows, as screen pixels per map cell. Higher shows it sooner. "
                        + "Vanilla's furthest zoom is about 9 px per cell on a 1080p screen.");
                    RM_BiomesSettings.canopyFadePx = list.SliderLabeled("    Canopy fade width: "
                        + RM_BiomesSettings.canopyFadePx.ToString("0.0") + " px (default " + CanopyMath.DefaultFadePx.ToString("0") + ")",
                        RM_BiomesSettings.canopyFadePx, 0f, CanopyMath.MaxFadePx, 0.5f,
                        "Over how many px per cell the canopy fades from invisible to solid. 0 is a hard switch.");
                }
                RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () =>
                {
                    RM_BiomesSettings.canopyEnabled = true;
                    RM_BiomesSettings.canopyThresholdPx = CanopyMath.DefaultThresholdPx;
                    RM_BiomesSettings.canopyFadePx = CanopyMath.DefaultFadePx;
                });
                list.GapLine();
            }

            if (string.IsNullOrWhiteSpace(searchQuery)
                || RimMandrake.Shared.SettingsKitCore.Matches("world map look orbit satellite low sun sunset painted relief explorer chart ink paper style planet borders blend sea depth water coast roads rivers highway hills mountains swirls abyss rot decals glyphs marks chill films unlit twilight glass scald boil boiling steam bubbles grey milk milky salt crystals faces living effects lava forge aurora umbra glow moss night lights towns windows settlements seals icons hologram ash fire pyrelands smoke lightning storm sand shimmer glint rust cathedral snow frost ice cold dust asteroids belt rubble gravel rocks zoom wheel", searchQuery))
            {
                WorldMapLookChoice(list);
                list.CheckboxLabeled("Planet: soft borders between biomes [now]", ref RM_BiomesSettings.worldBorderBlend,
                    "On the world map, the edge between two land biomes fades over half a tile on each side instead of "
                    + "a hard hex line.\n\nLooks only. Default: on. Takes effect at once (the planet redraws).");
                list.CheckboxLabeled("Planet: seas deepen away from the coast [now]", ref RM_BiomesSettings.worldSeaDepth,
                    "On the world map, water is lighter near the shore and darker far from it.\n\nLooks only; tile "
                    + "elevations are not changed. Default: on. Takes effect at once (the planet redraws).");
                list.CheckboxLabeled("Planet: sea-floor shading [now]", ref RM_BiomesSettings.worldSeabedShading,
                    "On the sea-floor view, the floor darkens toward the deep basins, far from any coast above, and the floor "
                    + "under dry land is dimmed so the continents above read as shapes. Borders between floor faces are soft "
                    + "when soft borders are on.\n\nLooks only. Default: on. Takes effect at once (the floor redraws).");
                list.CheckboxLabeled("Planet: swirls over the Abyss and The Rot [now]", ref RM_BiomesSettings.worldBiomeSwirls,
                    "On the world map, a continuous layer of swirls is drawn across the whole of each of these biomes: pale, "
                    + "eerie currents over the near-black Abyss and wild-coloured swirls over The Rot. It fades out across the "
                    + "biome's border.\n\nLooks only. Default: on. Takes effect at once (the planet redraws).");
                list.CheckboxLabeled("Planet: The Chill stays unlit (no sea films) [now]", ref RM_BiomesSettings.worldChillUnlit,
                    "On the world map, The Chill gets none of the pale shore film or the dark deep film that the other seas "
                    + "get, so its black face reads darker than every other body of water and its islands have no ring.\n\n"
                    + "Looks only. Default: on. Takes effect at once (the planet redraws).");
                list.CheckboxLabeled("Planet: Twilight Sea glass [now]", ref RM_BiomesSettings.worldTwilightGlass,
                    "On the world map, huge panes of living stained glass float on the Twilight Sea. Some glow and some are "
                    + "dark, and where two overlap their colours mix. They drift and turn, so slowly that it takes minutes to see. "
                    + "(RimWorld 1.6: still patches of coloured light.)\n\nLooks only. Default: on. Takes "
                    + "effect at once (the planet redraws).");
                list.CheckboxLabeled("Planet: each sea shows its own face [now]", ref RM_BiomesSettings.worldSeaFaces,
                    "On the world map, each of our four seas shows its own painted water: teal for the Scald, pale slate for the Grey "
                    + "Sea, rich blue for the Twilight Sea, near black for The Chill. Off: RimWorld 1.7's own depth colour, one flat "
                    + "navy on all four.\n\nLooks only. Default: on. Takes effect at once (the planet redraws).");
                list.CheckboxLabeled("Planet: the Scald boils [now]", ref RM_BiomesSettings.worldScaldBoils,
                    "On the world map, the Scald boils: water wells up, bubbles swell and burst, foam gathers, and white steam drifts "
                    + "over the sea and its shore. Calm at the margin, wild over the deep. It moves while the game is paused "
                    + "too.\n\nLooks only. Default: on. Takes effect at once (the planet redraws). Needs RimWorld 1.7.");
                if (RM_BiomesSettings.worldScaldBoils)
                    RM_BiomesSettings.worldScaldSteam = list.SliderLabeled("    Steam over the Scald: "
                        + RM_BiomesSettings.worldScaldSteam.ToStringPercent() + " (default 100%)", RM_BiomesSettings.worldScaldSteam, 0f, 1f, 0.5f,
                        "How thick the steam is. 0% leaves the boiling water bare. Takes effect at once.");
                list.CheckboxLabeled("Planet: the Grey Sea is milky, over a bed of salt [now]", ref RM_BiomesSettings.worldGreyMilk,
                    "On the world map, the Grey Sea is pale with salt: white banks hang in the water. Where it clears, the bed "
                    + "shows: one crust of salt crystals, pale at the cracked white shore and dark in the deep. It is nearly still.\n\nLooks only. Default: on. "
                    + "Takes effect at once (the planet redraws). Needs RimWorld 1.7.");
                if (RM_BiomesSettings.worldGreyMilk)
                    RM_BiomesSettings.worldGreyMilkStrength = list.SliderLabeled("    Milk in the Grey Sea: "
                        + RM_BiomesSettings.worldGreyMilkStrength.ToStringPercent() + " (default 100%)", RM_BiomesSettings.worldGreyMilkStrength, 0.2f, 1f, 0.5f,
                        "How strongly the salt covers the plain water of the sea. Takes effect at once.");
                list.CheckboxLabeled("Planet: settlements as towns, seals and holograms [now]", ref RM_BiomesSettings.worldSettlements,
                    "On the world map, a settlement is the town of its people when you are close, with lit windows in the dark and thin smoke. Farther out "
                    + "a worn metal seal with the sign of its faction takes the place of the town. From afar the seals shrink with the planet and one stands for its "
                    + "neighbours of the same people; before the view from orbit they are gone. Under the mouse a hologram shows the sign and the name. Your own "
                    + "settlement has a ring of green light and is seen at every height.\n\nLooks only: you choose, visit and trade as before. Off: the icons of the game. Default: on. Takes "
                    + "effect at once. Needs RimWorld 1.7.");
                list.CheckboxLabeled("Planet: zoom in and out of orbit at one height [now]", ref RM_BiomesSettings.worldZoomJoined,
                    "When you zoom far out from the planet, the game changes to the view from orbit. With this on, zooming in brings the ground back at the same "
                    + "height, so a step out and a step in cancel. Asteroids and other things in orbit stay and grow on the "
                    + "way in, can be chosen all the while, and go only when you are about to pass them. One under the mouse keeps its place on the screen. While one is "
                    + "chosen from orbit, or you pick a target there, the view from orbit stays longer. The buttons that choose the ground or the orbit work as "
                    + "before.\n\nOff: the game's own way, where the ground comes back only when the planet fills the screen. Default: on. Takes effect at once.");
                list.CheckboxLabeled("Planet: asteroids as real rocks in the sunlight [now]", ref RM_BiomesSettings.worldAsteroids,
                    "On the world map, each asteroid is a solid rock with craters, broken faces and dust. The sun lights one side and leaves the other dark, from "
                    + "wherever you look, and the shadow of the planet falls on those behind it. The stone and the ore in it show what can be mined there. One that "
                    + "belongs to a quest carries a small blinking lamp.\n\nLooks only: you choose and visit them as before. Off: the icons of the game. Default: on. "
                    + "Takes effect at once. Needs RimWorld 1.7.");
                list.CheckboxLabeled("Planet: a belt of rubble round the edge of day [now]", ref RM_BiomesSettings.asteroidBelt,
                    "On the world map, thousands of broken rocks, gravel and dust drift in a rough ring over the line between day and night, with knots and gaps. The "
                    + "large rocks among them, which stand still, are the asteroids that you can choose and fly to.\n\nLooks only: the rubble cannot be chosen, mined or "
                    + "struck. While you look at the ground it is faint. A planet whose sun moves has no belt. Default: on. Takes effect at once. Needs RimWorld 1.7.");
                if (RM_BiomesSettings.asteroidBelt)
                    RM_BiomesSettings.asteroidBeltDensity = Mathf.Round(list.SliderLabeled("    Rubble in the belt: "
                        + RM_BiomesSettings.asteroidBeltDensity.ToStringPercent() + " (default 100%)", RM_BiomesSettings.asteroidBeltDensity, 0.2f, 2f, 0.5f,
                        "How many rocks, how much gravel and how much dust the belt has. 100% is about 8,000 rocks and 14,000 pieces of gravel. Takes effect at once.") * 10f) / 10f;
                list.CheckboxLabeled("Planet: names of lands and seas in map lettering [now]", ref RM_BiomesSettings.worldNames,
                    "On the world map, each land and sea carries its name the way an old map sets it: small spaced capitals along the land, italic "
                    + "for a sea, dark ink on bright ground and pale ink on dark ground. A name is sized to its land and is never tall on the screen. "
                    + "Only the great names show from far out; smaller ones come in as you go down. A name moves aside for a settlement, and all "
                    + "names are gone from orbit. The button of the game that hides the names of regions hides these too.\n\nLooks only: the regions "
                    + "and their names are the same. Off: the large pale names of the game. Default: on. Takes effect at once. Needs RimWorld 1.7.");
                if (RM_BiomesSettings.worldNames)
                    RM_BiomesSettings.worldNamesSize = list.SliderLabeled("    Size of the names: "
                        + RM_BiomesSettings.worldNamesSize.ToStringPercent() + " (default 100%)", RM_BiomesSettings.worldNamesSize, 0.6f, 1.6f, 0.5f,
                        "How tall the letters of the names are. 100% is the size that the map was drawn for. Takes effect at once.");
                RM_WorldEffects.SettingsRows(list);
                list.CheckboxLabeled("Planet: biome decals [now]", ref RM_BiomesSettings.worldBiomeDecals,
                    "On the world map, flat land carries two or three small drawn marks per tile (dunes, shrubs, stones... "
                    + "taken from each biome's own look), so a region reads at a glance when you zoom in. They fade out as "
                    + "you zoom out past mid height, so the far view stays clean. A biome without its own marks shows none.\n\n"
                    + "Looks only. Default: on. Takes effect at once (the planet redraws).");
                list.CheckboxLabeled("Planet: soft hill shading [now]", ref RM_BiomesSettings.worldSoftHills,
                    "On the world map, hills and mountains draw as soft dark relief that takes the colour of the land "
                    + "under them, instead of the vanilla brown outlined blots.\n\nLooks only; which tiles are hilly is "
                    + "not changed. Default: on. Takes effect at once.");
                list.CheckboxLabeled("Planet: sun-lit mountain peaks [now]", ref RM_BiomesSettings.worldSunPeaks,
                    "On the world map, hills and mountains draw as clusters of peaks with a lit side and a shaded side, "
                    + "every one turned to face the sun (the substellar point), with long shadows near the terminator and snow "
                    + "where the land is cold. Tiles with a road or river show no peak, so routes stay readable. Off restores the "
                    + "previous hill drawing (see soft hill shading).\n\nLooks only; which tiles are hilly is not changed. "
                    + "Default: on. Takes effect at once (the planet redraws).");
                list.CheckboxLabeled("Planet: readable roads and rivers [now]", ref RM_BiomesSettings.worldReadablePaths,
                    "On the world map, roads get a dark casing and a colour per kind (umber dirt, grey-brown stone, "
                    + "old dark asphalt on the ancient highway) and rivers get a bank and a hard edge, a little wider (their colour "
                    + "stays FlowWorks' River Colours where that is on, else blue-grey). Off restores the vanilla road and river "
                    + "look, and turns off the two settings below.\n\nLooks only; which tiles have roads or rivers is "
                    + "not changed. Default: on. Takes effect at once (the planet redraws).");
                list.CheckboxLabeled("Planet: drawn rivers [now]", ref RM_BiomesSettings.worldDrawnRivers,
                    "Needs readable roads and rivers. On the world map, a river starts thin at its head and widens "
                    + "downstream, fans out where it meets the sea or a lake, and thins to a pale dry trace where it dies "
                    + "inland. Its bank is a pale line instead of a dark one, with a faint highlight down the middle of the "
                    + "water. Off: rivers keep one width per kind and a dark bank.\n\nLooks only; which tiles have rivers "
                    + "is not changed. Default: on. Takes effect at once (the planet redraws).");
                list.CheckboxLabeled("Planet: worn roads [now]", ref RM_BiomesSettings.worldWornRoads,
                    "Needs readable roads and rivers. On the world map, dirt roads show as a worn track (thinner in "
                    + "stretches), stone roads are lighter and solid, and the ancient highway is broken into pieces with "
                    + "gaps, old asphalt from long ago. Off: every road is drawn whole.\n\nLooks only; which tiles have "
                    + "roads, and travel along them, are not changed. Default: on. Takes effect at once (the planet redraws).");
                list.CheckboxLabeled("Planet: soft landmark icons [now]", ref RM_BiomesSettings.worldSoftLandmarks,
                    "On the world map, landmark icons (ruins, vents, caves, cliffs...) draw smaller and fainter, so a region "
                    + "full of them no longer reads as speckle over its land, rivers and roads.\n\nLooks only; every "
                    + "landmark stays on its tile and keeps its name and inspect text. Default: on. Takes effect at once.");
                if (RM_BiomesSettings.worldSoftLandmarks)
                {
                    RM_BiomesSettings.worldLandmarkSize = list.SliderLabeled("    Landmark icon size: "
                        + (RM_BiomesSettings.worldLandmarkSize * 100f).ToString("0") + "% (default 60%)",
                        RM_BiomesSettings.worldLandmarkSize, 0.2f, 1f, 0.5f, "Size of a landmark icon against the vanilla size.");
                    RM_BiomesSettings.worldLandmarkOpacity = list.SliderLabeled("    Landmark icon opacity: "
                        + (RM_BiomesSettings.worldLandmarkOpacity * 100f).ToString("0") + "% (default 55%)",
                        RM_BiomesSettings.worldLandmarkOpacity, 0.1f, 1f, 0.5f, "Opacity of a landmark icon; 100% is vanilla.");
                    list.CheckboxLabeled("    Full-size icons when zoomed in close", ref RM_BiomesSettings.worldLandmarksFullClose,
                        "Zooming in towards the ground brings landmark icons back to their vanilla size and opacity, so one "
                        + "is easy to find and read where you look at single tiles.\n\nDefault: on.");
                }
                RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, RM_BiomesSettings.ResetWorldLook);
                list.GapLine();
            }

            foreach (var g in new[] { "biome", "engine", "kit" })
            {
                var members = roster.Where(e => e.group == g).ToList();
                if (members.Count == 0) continue;
                string title = g == "biome" ? "Biomes (WORLDGEN-AFFECTING)" : g == "engine" ? "Engines" : "Mechanics";
                string tag = RimMandrake.Shared.SettingsKitCore.ScopeTag(RimMandrake.Shared.SettingScope.NewMapsOnly);
                // A group mixes entries that ship biomes (worldgen), entries whose own mod reads the toggle at once
                // (mechanicsGated, e.g. the Explosive Growth engine) and entries nothing reads yet; say each that applies.
                var notes = new List<string>();
                if (members.Any(e => e.biomeDefs.Count > 0))
                    notes.Add(tag + " changes only affect worlds generated afterwards");
                if (members.Any(e => e.biomeDefs.Count == 0 && RM_BiomesSettings.mechanicsGated.Contains(e.key)))
                    notes.Add(RimMandrake.Shared.SettingsKitCore.ScopeTag(RimMandrake.Shared.SettingScope.Now)
                              + " " + string.Join(", ", members.Where(e => e.biomeDefs.Count == 0 && RM_BiomesSettings.mechanicsGated.Contains(e.key)).Select(e => e.label))
                              + ": switches that mechanic on or off on running maps at once");
                if (members.Any(e => e.biomeDefs.Count == 0 && !RM_BiomesSettings.mechanicsGated.Contains(e.key)))
                    notes.Add("[no effect yet] " + string.Join(", ", members.Where(e => e.biomeDefs.Count == 0 && !RM_BiomesSettings.mechanicsGated.Contains(e.key)).Select(e => e.label))
                              + ": recorded, but nothing reads these yet; each is wired per mod later");
                string note = string.Join("\n", notes);
                if (!Group(list, title, note, searchQuery, members)) continue;
                foreach (var e in members)
                {
                    if (!string.IsNullOrWhiteSpace(searchQuery)
                        && !RimMandrake.Shared.SettingsKitCore.Matches(title, searchQuery)
                        && !RimMandrake.Shared.SettingsKitCore.Matches(e.label ?? "", searchQuery)
                        && !RimMandrake.Shared.SettingsKitCore.Matches(e.key ?? "", searchQuery)) continue;
                    bool on = RM_BiomesSettings.Enabled(e.key);
                    bool was = on;
                    string tip = e.blurb
                        + (e.biomeDefs.Count > 0
                            ? "\n\nAffects world generation — takes effect on the next new world. "
                              + "Existing maps keep their terrain and creatures; this stops new placement.\n"
                              + (RM_BiomesSettings.mechanicsGated.Contains(e.key)
                                  ? "Also switches this biome's mechanics off at once, on maps already running.\n" : "")
                              + "Biome defs: " + string.Join(", ", e.biomeDefs)
                            : RM_BiomesSettings.mechanicsGated.Contains(e.key)
                                ? "\n\nThis entry ships no biome of its own. Its toggle switches this mechanic on or off at once, "
                                  + "on maps already running; its own settings page has a further switch, and both must be on."
                                : "\n\nThis entry ships no biome of its own; its toggle is recorded for "
                                  + "the mechanics gate, which is wired per mod. Nothing reads it yet.");
                    list.CheckboxLabeled(e.label, ref on, tip);
                    if (on != was) settings.enabled[e.key] = on;
                    Text.Font = GameFont.Tiny;
                    GUI.color = Color.gray;
                    list.Label("    " + e.blurb);
                    GUI.color = Color.white;
                    Text.Font = GameFont.Small;
                }
                list.GapLine();
            }
            viewHeight = list.CurHeight + 20f;
            list.End();
            Widgets.EndScrollView();
        }
    }

    [StaticConstructorOnStartup]
    public static class RM_BiomesGate
    {
        // Original generatesNaturally per BiomeDef, captured once before any gating.
        private static readonly Dictionary<BiomeDef, bool> original = new Dictionary<BiomeDef, bool>();

        static RM_BiomesGate()
        {
            int mapped = 0;
            var missing = new List<string>();
            foreach (var e in RM_BiomesMod.roster)
                foreach (var dn in e.biomeDefs)
                {
                    var def = DefDatabase<BiomeDef>.GetNamedSilentFail(dn);
                    if (def == null) { missing.Add(e.key + "/" + dn); continue; }
                    if (!original.ContainsKey(def)) original[def] = def.generatesNaturally;
                    mapped++;
                }
            Log.Message(RM_BiomesMod.LogPrefix + "roster " + RM_BiomesMod.roster.Count + " entries ("
                        + string.Join(", ", RM_BiomesMod.roster.Select(e => e.key + ":" + e.biomeDefs.Count))
                        + "); " + mapped + " BiomeDef(s) mapped"
                        + (missing.Count > 0 ? "; NOT LOADED: " + string.Join(", ", missing) : ""));
            if (missing.Count > 0)
                Log.Warning(RM_BiomesMod.LogPrefix + missing.Count
                            + " roster BiomeDef(s) did not load — their toggle gates nothing: "
                            + string.Join(", ", missing));
            Apply("startup");
        }

        public static void Apply(string why)
        {
            var off = new List<string>();
            foreach (var e in RM_BiomesMod.roster)
            {
                bool on = RM_BiomesSettings.Enabled(e.key);
                foreach (var dn in e.biomeDefs)
                {
                    var def = DefDatabase<BiomeDef>.GetNamedSilentFail(dn);
                    if (def == null || !original.TryGetValue(def, out bool orig)) continue;
                    def.generatesNaturally = on && orig;
                    if (!on) off.Add(dn);
                }
            }
            Log.Message(RM_BiomesMod.LogPrefix + "worldgen gate applied (" + why + "): "
                        + (off.Count == 0 ? "all biomes on" : "OFF -> " + string.Join(", ", off)));
        }
    }

    // A PatchOperation that respects a Baroque Biomes Mod Settings toggle. Same shape and reasoning as
    // src/RimUtinni/UtinniPatches/Source/PatchOperationSettingGate.cs: LoadedModManager constructs RM_BiomesMod
    // (GetSettings, so the statics hold the player's saved choices) BEFORE it applies patches, so a change takes
    // effect on the NEXT game start. Named switch, not reflection: a typo in the XML is loud, never a silent "on".
    public class RM_PatchOperationBiomesSettingGate : PatchOperation
    {
        public string setting;
        public PatchOperation match;
        public PatchOperation nomatch;

        protected override bool ApplyWorker(XmlDocument xml)
        {
            bool on;
            switch (setting)
            {
                case "ownedCaravanCarriers":
                    on = RM_BiomesSettings.ownedCaravanCarriers;
                    break;
                default:
                    Log.Error(RM_BiomesMod.LogPrefix + "RM_PatchOperationBiomesSettingGate: unknown setting '" + setting + "'.");
                    return false;
            }
            PatchOperation branch = on ? match : nomatch;
            return branch == null || branch.Apply(xml);
        }
    }
}
