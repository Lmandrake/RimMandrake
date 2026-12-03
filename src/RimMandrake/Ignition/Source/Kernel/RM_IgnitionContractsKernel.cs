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

    /// <summary>Pure rules for "The black is safe" (plan.md & sc_black): which spent cells qualify (blackSafe), and which
    /// one a pawn fleeing a fire retreats to (Game/Black.cs).</summary>
    public static class RM_BlackSafetyKernel
    {
        /// <summary>Heat (0..1, 1 the moment the flame leaves) at or below which spent ground is cool enough to stand on.</summary>
        public const double SafeHeat = 0.15;
        /// <summary>Ticks after the flame leaves a cell before its black is cool enough (about 22 game minutes): grass and
        /// brush leave thin embers that die quickly, and sc_black needs a burn to requalify well inside an hour.</summary>
        public const int CoolTicks = 900;
        private static readonly double CoolTau = CoolTicks / Math.Log(1.0 / (SafeHeat - 0.001));

        public static bool IsSafeBlackCell(
            FuelKind fuel,
            bool hasActiveFire,
            double remainingHeat,
            double headSmokeDensity,
            bool reachable)
        {
            return fuel == FuelKind.Burned
                && !hasActiveFire
                && remainingHeat <= SafeHeat
                && headSmokeDensity < IgnitionMath.HarmThreshold
                && reachable;
        }

        /// <summary>The heat left in spent ground `ticksSinceBurned` after its flame left: 1 then, falling smoothly below
        /// SafeHeat at CoolTicks. An unknown (negative) age reads fully hot.</summary>
        public static double ResidualHeat(double ticksSinceBurned)
        {
            if (ticksSinceBurned < 0) return 1.0;
            return Math.Exp(-ticksSinceBurned / CoolTau);
        }

        /// <summary>A black cell is connected to open ground when its district also holds ground that is not burned (a
        /// patch walled off on its own is a trap, not a refuge). `burnedFlags`: one flag per cell of the district.</summary>
        public static bool ConnectedToOpenGround(IEnumerable<bool> burnedFlags)
        {
            foreach (bool burned in burnedFlags) if (!burned) return true;
            return false;
        }

        /// <summary>The air on the way is safe: no cell of the straight line from the pawn to the refuge (the start cell
        /// excepted, the destination included) is unsafe (harmful head air or flame).</summary>
        public static bool RouteAirSafe(Cell2 from, Cell2 to, Func<int, int, bool> unsafeAt)
        {
            int dx = to.X - from.X, dy = to.Y - from.Y;
            int n = Math.Max(Math.Abs(dx), Math.Abs(dy));
            for (int k = 1; k <= n; k++)
            {
                int x = from.X + (int)Math.Round(dx * (double)k / n, MidpointRounding.AwayFromZero);
                int y = from.Y + (int)Math.Round(dy * (double)k / n, MidpointRounding.AwayFromZero);
                if (unsafeAt(x, y)) return false;
            }
            return true;
        }

        /// <summary>A fleeing pawn may retreat to a cell that is safe black, that this pawn can reach, whose route air is
        /// safe, and that has no flame beside it.</summary>
        public static bool IsRefuge(bool safeBlack, bool reachable, bool routeSafe, bool flameNear)
        {
            return safeBlack && reachable && routeSafe && !flameNear;
        }

        /// <summary>The first of `count` candidates (nearest first) that `isRefuge` accepts, or -1 (the vanilla flee stands).</summary>
        public static int FirstRefuge(int count, Func<int, bool> isRefuge)
        {
            for (int i = 0; i < count; i++) if (isRefuge(i)) return i;
            return -1;
        }
    }
}
