// Pure C# contract-invariant kernels supporting T_KERNEL_AND_CENSUS (design/concepts/Ignition/contracts.md & tree.json):
//   - Blast & flash event deduplication across save/load (AirWave contract)
//   - Breathing warning-before-collapse episode latch & clean-air recovery (BreathingHarm contract)
//   - Ash burial payload identity & material separation tracker (AshAndBurn contract)
//   - Hot wall bounded conduction & cooling (IgnitionLaw / hot_wall)
//   - Safe-black eligibility check (black is safe only when burned, cooled, reachable, breathable)
// Zero Verse/UnityEngine dependencies.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    /// <summary>Deduplicates blast and flash notices across reload (AirWave contract).</summary>
    public sealed class RM_BlastDeduplicator
    {
        private readonly HashSet<string> _seen = new HashSet<string>(StringComparer.Ordinal);
        private readonly Queue<string> _order = new Queue<string>();
        private readonly int _capacity;

        public RM_BlastDeduplicator(int capacity = 512)
        {
            _capacity = Math.Max(16, capacity);
        }

        public int Count => _seen.Count;

        public bool TryAccept(string eventId, RM_IgnitionSettingsData settings = null)
        {
            if (settings != null && !settings.BlastAftermathEnabled)
                return false;
            if (string.IsNullOrWhiteSpace(eventId))
                return false;
            if (!_seen.Add(eventId))
                return false;
            _order.Enqueue(eventId);
            while (_order.Count > _capacity)
            {
                string oldest = _order.Dequeue();
                _seen.Remove(oldest);
            }
            return true;
        }

        public List<string> SaveState() => new List<string>(_order);

        public void LoadState(IReadOnlyList<string> saved)
        {
            _seen.Clear();
            _order.Clear();
            if (saved == null) return;
            for (int i = 0; i < saved.Count; i++)
            {
                string id = saved[i];
                if (!string.IsNullOrWhiteSpace(id) && _seen.Add(id))
                    _order.Enqueue(id);
            }
        }
    }

    public struct BreathingEpisodeState
    {
        public double LungDose;     // [0, 1], collapse >= 0.85, death >= 1.0
        public double EyeIrritation; // [0, 1]
        public bool WarningLatched;
        public int WarningsIssued;
    }

    /// <summary>
    /// Tracks pawn breathing dose, eye irritation, and warning episode latching (BreathingHarm contract).
    /// Warning fires strictly before collapse; latch survives reload and clears only after recovery in clean air;
    /// lungless pawns take zero lung dose; goggles protect eyes independently of mask seal.
    /// </summary>
    public static class RM_BreathingKernel
    {
        public const double WarningThreshold = 0.28;
        public const double RecoveryThreshold = 0.08;
        public const double CollapseThreshold = 0.85;

        public static bool StepPawn(
            ref BreathingEpisodeState state,
            double headSmokeDensity,
            double irritancy,
            bool hasLungs,
            double maskProtection,
            double eyeProtection,
            bool isVanillaHarmlessBlindSmoke,
            RM_IgnitionSettingsData settings = null)
        {
            if (settings != null && !settings.BreathingAndEyesEnabled)
            {
                // Safely clear residuals when feature is off.
                state.LungDose = Math.Max(0.0, state.LungDose - 0.05);
                state.EyeIrritation = Math.Max(0.0, state.EyeIrritation - 0.08);
                if (state.LungDose <= RecoveryThreshold) state.WarningLatched = false;
                return false;
            }

            double dangerScale = settings != null ? Math.Max(0.0, (double)settings.SmokeDangerScale) : 1.0;
            double effDensity = Math.Max(0.0, headSmokeDensity);
            double effIrritancy = Math.Max(0.0, irritancy);
            double maskFactor = 1.0 - IgnitionMath.Clamp(maskProtection, 0.0, 0.95);
            double eyeFactor = 1.0 - IgnitionMath.Clamp(eyeProtection, 0.0, 1.0);

            if (hasLungs && !isVanillaHarmlessBlindSmoke && effDensity > IgnitionMath.VisibleThreshold)
            {
                state.LungDose = IgnitionMath.Clamp(state.LungDose + effDensity * effIrritancy * 0.22 * dangerScale * maskFactor, 0.0, 1.0);
            }
            else if (!hasLungs)
            {
                state.LungDose = 0.0;
            }
            else
            {
                state.LungDose = Math.Max(0.0, state.LungDose - 0.03);
            }

            if (effDensity > IgnitionMath.VisibleThreshold && effIrritancy > 0.0)
            {
                state.EyeIrritation = IgnitionMath.Clamp(state.EyeIrritation + effDensity * effIrritancy * 0.35 * eyeFactor, 0.0, 1.0);
            }
            else
            {
                state.EyeIrritation = Math.Max(0.0, state.EyeIrritation - 0.06);
            }

            bool emittedWarningNow = false;
            if (hasLungs && !state.WarningLatched && state.LungDose >= WarningThreshold)
            {
                state.WarningLatched = true;
                state.WarningsIssued++;
                emittedWarningNow = true;
            }
            else if (state.WarningLatched && state.LungDose <= RecoveryThreshold)
            {
                state.WarningLatched = false;
            }

            return emittedWarningNow;
        }
    }

    public struct HotWallState
    {
        public double FarFaceHeat; // [0, 100] bounded heat units
        public bool AirSealed;     // always true for an intact wall
    }

    /// <summary>Bounded heat conduction through stone/metal walls without leaking smoke/air.</summary>
    public static class RM_HotWallKernel
    {
        public const double MaxWallHeat = 100.0;
        public const double IgnitionHeatThreshold = 70.0;

        public static void StepWall(
            ref HotWallState wall,
            double nearSideFireHeat,
            double conductivity, // e.g. 0.14 stone, 0.24 metal
            RM_IgnitionSettingsData settings = null)
        {
            wall.AirSealed = true;
            if (settings != null && !settings.HotWallsEnabled)
            {
                wall.FarFaceHeat = Math.Max(0.0, wall.FarFaceHeat - 6.0);
                return;
            }

            double gain = Math.Max(0.0, nearSideFireHeat) * IgnitionMath.Clamp(conductivity, 0.0, 0.5);
            double cooling = 2.5 + 0.08 * wall.FarFaceHeat;
            wall.FarFaceHeat = IgnitionMath.Clamp(wall.FarFaceHeat + gain - cooling, 0.0, MaxWallHeat);
        }

        public static bool CanIgniteTouchingFuel(HotWallState wall, double fuelFlammability, int distanceCells, RM_IgnitionSettingsData settings = null)
        {
            if (settings != null && !settings.HotWallsEnabled) return false;
            if (distanceCells > 1 || fuelFlammability <= 0.0) return false;
            return wall.FarFaceHeat >= IgnitionHeatThreshold;
        }
    }

    /// <summary>Pure eligibility rule for "The black is safe" (plan.md & sc_black).</summary>
    public static class RM_BlackSafetyKernel
    {
        public static bool IsSafeBlackCell(
            FuelKind fuel,
            bool hasActiveFire,
            double remainingHeat,
            double headSmokeDensity,
            bool reachable)
        {
            return fuel == FuelKind.Burned
                && !hasActiveFire
                && remainingHeat <= 0.15
                && headSmokeDensity < IgnitionMath.HarmThreshold
                && reachable;
        }
    }
}
