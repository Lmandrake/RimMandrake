using UnityEngine;
using Verse;

namespace RimMandrake.Riding
{
    public class RidingSettings : ModSettings
    {
        public static bool enabled = true;
        public static bool noCombatMounts = true, noWorkFromSaddle = true, fasterTripsOnly = true;
        public static bool fixRiderLayers = true, enforceTrueWeight = true, enforceFitness = true;
        public static int enemyDismountRange = 18, minTripDistance = 35, dismountIdleSeconds = 4;
        public static float mountOverheadSeconds = 3.5f, minMountMovingPct = 0.75f;

        public static void ResetDefaults()
        {
            enabled = noCombatMounts = noWorkFromSaddle = fasterTripsOnly = fixRiderLayers = enforceTrueWeight = enforceFitness = true;
            enemyDismountRange = 18; minTripDistance = 35; dismountIdleSeconds = 4;
            mountOverheadSeconds = 3.5f; minMountMovingPct = 0.75f;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref enabled, "enabled", true);
            Scribe_Values.Look(ref noCombatMounts, "noCombatMounts", true); Scribe_Values.Look(ref noWorkFromSaddle, "noWorkFromSaddle", true);
            Scribe_Values.Look(ref fasterTripsOnly, "fasterTripsOnly", true); Scribe_Values.Look(ref fixRiderLayers, "fixRiderLayers", true);
            Scribe_Values.Look(ref enforceTrueWeight, "enforceTrueWeight", true); Scribe_Values.Look(ref enforceFitness, "enforceFitness", true);
            Scribe_Values.Look(ref enemyDismountRange, "enemyDismountRange", 18); Scribe_Values.Look(ref minTripDistance, "minTripDistance", 35);
            Scribe_Values.Look(ref dismountIdleSeconds, "dismountIdleSeconds", 4); Scribe_Values.Look(ref mountOverheadSeconds, "mountOverheadSeconds", 3.5f);
            Scribe_Values.Look(ref minMountMovingPct, "minMountMovingPct", 0.75f);
        }
    }

    public class RidingMod : Mod
    {
        public RidingMod(ModContentPack content) : base(content) => GetSettings<RidingSettings>();
        public override string SettingsCategory() => "RimMandrake Riding";
        public override void WriteSettings() { base.WriteSettings(); RidingPatches.ApplyToGiddyUp(); }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            bool wasEnabled = RidingSettings.enabled;
            var l = new Listing_Standard { maxOneColumn = true };
            l.Begin(inRect);
            l.CheckboxLabeled("Enable RimMandrake Riding rules (off = plain Giddy-Up)", ref RidingSettings.enabled,
                "Master switch. Turning this off restores Giddy-Up's own settings and job rules at once so nothing of this mod remains.");
            l.GapLine();
            if (RidingSettings.enabled)
            {
                l.CheckboxLabeled("No fighting from the saddle", ref RidingSettings.noCombatMounts, "Turns off Battle Mounts and enemy/mech mounts, blocks mount attacks, and dismounts riders when drafted, hit, or facing an enemy.");
                if (RidingSettings.noCombatMounts) RidingSettings.enemyDismountRange = Mathf.RoundToInt(l.SliderLabeled($"Enemy dismount range: {RidingSettings.enemyDismountRange} cells", RidingSettings.enemyDismountRange, 6f, 40f));
                l.CheckboxLabeled("No work or hauling from the saddle", ref RidingSettings.noWorkFromSaddle, "Riders may travel to distant jobs, then get down before working or carrying anything.");
                l.CheckboxLabeled("Mount only when faster, and get down at the end", ref RidingSettings.fasterTripsOnly, "Accounts for mounting time before choosing a mount, and dismounts idle riders once their trip ends (convoys stay mounted).");
                if (RidingSettings.fasterTripsOnly)
                {
                    RidingSettings.minTripDistance = Mathf.RoundToInt(l.SliderLabeled($"Minimum auto-mount trip distance: {RidingSettings.minTripDistance} cells", RidingSettings.minTripDistance, 15f, 120f));
                    RidingSettings.mountOverheadSeconds = Mathf.Round(l.SliderLabeled($"Mounting time overhead: {RidingSettings.mountOverheadSeconds:0.0} s", RidingSettings.mountOverheadSeconds, 0f, 10f) * 2f) / 2f;
                    RidingSettings.dismountIdleSeconds = Mathf.RoundToInt(l.SliderLabeled($"Idle time before dismounting: {RidingSettings.dismountIdleSeconds} s", RidingSettings.dismountIdleSeconds, 1f, 20f));
                }
                l.CheckboxLabeled("Fix rider layering and saddle height on wide animals", ref RidingSettings.fixRiderLayers, "Keeps faces, robes, eyes and hair properly layered on wide beasts and skips quadruped belly gaps when computing saddle height.");
                l.CheckboxLabeled("Use True Weight strength limits for riders", ref RidingSettings.enforceTrueWeight, "Refuses mounts whose remaining pack capacity cannot support the rider and their gear.");
                l.CheckboxLabeled("Refuse injured, crippled or unfit mounts", ref RidingSettings.enforceFitness, "Blocks dead, downed, mental-state, bleeding, wounded or slow animals from carrying riders.");
                if (RidingSettings.enforceFitness) RidingSettings.minMountMovingPct = Mathf.Round(l.SliderLabeled($"Minimum mount Moving capacity: {Mathf.RoundToInt(RidingSettings.minMountMovingPct * 100f)}%", RidingSettings.minMountMovingPct, 0.40f, 0.95f) * 20f) / 20f;
            }
            l.Gap();
            if (l.ButtonText("Reset to defaults")) { RidingSettings.ResetDefaults(); RidingPatches.ApplyToGiddyUp(); }
            l.End();
            if (RidingSettings.enabled != wasEnabled) RidingPatches.ApplyToGiddyUp();
        }
    }
}