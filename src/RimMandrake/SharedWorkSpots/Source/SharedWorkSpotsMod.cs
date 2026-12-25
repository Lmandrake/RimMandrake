using HarmonyLib;
using UnityEngine;
using Verse;

namespace SharedWorkSpots
{
    public class SharedWorkSpotsSettings : ModSettings
    {
        public bool enabled = true;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref enabled, "enabled", true);
        }
    }

    public class SharedWorkSpotsMod : Mod
    {
        /// <summary>The mod's version as stamped into this DLL from About.xml at build time.</summary>
        public static readonly string Version = VersionOf(typeof(SharedWorkSpotsMod).Assembly);

        private static string VersionOf(System.Reflection.Assembly a)
        {
            var v = a.GetName().Version;
            return v == null ? "?" : v.Major + "." + v.Minor + "." + v.Build;
        }

        public static SharedWorkSpotsSettings Settings;

        /// <summary>The one switch. Every patch reads this first and does nothing when it is false.</summary>
        public static bool Enabled => Settings == null || Settings.enabled;

        public SharedWorkSpotsMod(ModContentPack content) : base(content)
        {
            Settings = GetSettings<SharedWorkSpotsSettings>();
            var harmony = new Harmony("mandrake.rm.sharedworkspots");
            harmony.PatchAll(typeof(SharedWorkSpotsMod).Assembly);
            int n = 0;
            foreach (var _ in harmony.GetPatchedMethods()) n++;
            Log.Message("[SharedWorkSpots] " + Version + " loaded, " + n + " methods patched, enabled=" + Enabled);
        }

        public override string SettingsCategory() => "SWS_SettingsCategory".Translate();

        public override void DoSettingsWindowContents(Rect inRect)
        {
            var listing = new Listing_Standard();
            listing.Begin(inRect);
            listing.CheckboxLabeled("SWS_Enabled".Translate(), ref Settings.enabled, "SWS_EnabledTip".Translate());
            listing.End();
        }
    }
}
