// Pure C# Mod Settings data model for RimMandrake.Ignition (zero Verse/Unity dependencies).
// Mirrors every on/off switch and tuning control in design/concepts/Ignition/plan.md §Settings, save and load.
// Defaults equal the shipped behaviour (all major feature toggles ON).
// With all toggles OFF, every kernel still runs cleanly as a deterministic safe baseline / no-op.
using System;

namespace RimMandrake.Ignition
{
    public sealed class RM_IgnitionSettingsData
    {
        // Plain on/off switches (all default ON per plan.md §Settings, save and load).
        // Embers ride movingFireEnabled ("Embers ride the moving fire switch. When fire is on, every fire has them.") and
        // have their own switch (EmbersEnabled, default on).
        public bool WindEnabled = true;
        public bool MovingFireEnabled = true;
        public bool FireWeatherEnabled = true;
        public bool FireOrdersEnabled = true;
        public bool HotWallsEnabled = true;
        public bool SmokeAndVentilationEnabled = true;
        public bool BreathingAndEyesEnabled = true;
        public bool SmokeCoverEnabled = true;
        public bool GasDriftAndFansEnabled = true;
        public bool BlastAftermathEnabled = true;
        public bool AshEnabled = true;
        public bool RedSunEnabled = true;
        public bool ShimmerEnabled = true;
        // Ignition 0.2.0 (VERSION.json mod_settings): soot, ash storm, foam path, fire sense, meal before fire duty, incoming fires, fire-start mark.
        public bool SootEnabled = true;
        public bool AshStormEnabled = true;
        public bool FoamPathEnabled = true;
        public bool FireSenseEnabled = true;
        public bool MealBeforeFireDutyEnabled = true;
        public bool IncomingFiresEnabled = true;
        public bool FireStartMarkEnabled = true;
        // Embers (his look of 2026-12-15): sparks from open fires that rise and wink out, and in wind touch down on cells at
        // risk. They need the moving fire (EmbersOn); off, no new ember launches and none aloft lights anything.
        public bool EmbersEnabled = true;

        /// <summary>Embers fly: the moving fire is on and the Embers switch is on.</summary>
        public bool EmbersOn { get { return MovingFireEnabled && EmbersEnabled; } }

        // Tuning controls (defaults equal the shipped behaviour).
        public float WindStrengthScale = 1.0f;
        public bool PrevailingBearingOverrideEnabled = false;
        public float PrevailingBearingDegrees = 0.0f;
        public float PrevailingBearingBias = 0.35f;
        public float FirePace = 1.0f;
        public float SmokeDangerScale = 1.0f;
        public float VentilationScale = 1.0f;
        public float ShimmerStrength = 1.0f;

        public static RM_IgnitionSettingsData ShippedDefaults()
        {
            return new RM_IgnitionSettingsData();
        }

        public static RM_IgnitionSettingsData AllOff()
        {
            return new RM_IgnitionSettingsData
            {
                WindEnabled = false,
                MovingFireEnabled = false,
                FireWeatherEnabled = false,
                FireOrdersEnabled = false,
                HotWallsEnabled = false,
                SmokeAndVentilationEnabled = false,
                BreathingAndEyesEnabled = false,
                SmokeCoverEnabled = false,
                GasDriftAndFansEnabled = false,
                BlastAftermathEnabled = false,
                AshEnabled = false,
                RedSunEnabled = false,
                ShimmerEnabled = false,
                SootEnabled = false,
                AshStormEnabled = false,
                FoamPathEnabled = false,
                FireSenseEnabled = false,
                MealBeforeFireDutyEnabled = false,
                IncomingFiresEnabled = false,
                FireStartMarkEnabled = false,
                EmbersEnabled = false,
                WindStrengthScale = 1.0f,
                PrevailingBearingOverrideEnabled = false,
                PrevailingBearingDegrees = 0.0f,
                PrevailingBearingBias = 0.35f,
                FirePace = 1.0f,
                SmokeDangerScale = 1.0f,
                VentilationScale = 1.0f,
                ShimmerStrength = 0.0f,
            };
        }

        public RM_IgnitionSettingsData Clone()
        {
            return (RM_IgnitionSettingsData)MemberwiseClone();
        }

        public bool AnyFeatureEnabled()
        {
            return WindEnabled
                || MovingFireEnabled
                || FireWeatherEnabled
                || FireOrdersEnabled
                || HotWallsEnabled
                || SmokeAndVentilationEnabled
                || BreathingAndEyesEnabled
                || SmokeCoverEnabled
                || GasDriftAndFansEnabled
                || BlastAftermathEnabled
                || AshEnabled
                || RedSunEnabled
                || ShimmerEnabled
                || SootEnabled
                || AshStormEnabled
                || FoamPathEnabled
                || FireSenseEnabled
                || MealBeforeFireDutyEnabled
                || IncomingFiresEnabled
                || FireStartMarkEnabled
                || EmbersEnabled;
        }
    }
}
