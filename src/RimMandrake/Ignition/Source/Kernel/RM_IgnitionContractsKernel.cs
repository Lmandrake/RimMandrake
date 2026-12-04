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
    /// <summary>Small contract rules (contracts.md Wind and GasSource) that the game layer applies.</summary>
    public static class RM_ContractRules
    {
        /// <summary>The weather strength under every registered gust bound: the lowest bound wins; no bound leaves it.</summary>
        public static double BoundGust(double strength, IEnumerable<double> bounds)
        {
            double s = strength;
            foreach (double b in bounds) s = Math.Min(s, Math.Max(0.0, b));
            return s;
        }

        /// <summary>Gas units a declared source puts on one reachable cell (index `cell` of `reachableCells`) in air step
        /// `step`: the rate split evenly, its remainder rotating over the cells from step to step, so every step's total is
        /// exactly the declared rate. An omitted or bad rate, or no reachable cell, emits none.</summary>
        public static int GasAt(int ratePerStep, int reachableCells, int cell, int step)
        {
            if (ratePerStep <= 0 || reachableCells <= 0 || cell < 0 || cell >= reachableCells) return 0;
            int each = ratePerStep / reachableCells, rem = ratePerStep % reachableCells;
            int slot = ((cell - step) % reachableCells + reachableCells) % reachableCells;
            return each + (slot < rem ? 1 : 0);
        }
    }

    /// <summary>The pure half of the burn read (contract AshAndBurn): what "recent" means and how an actor is named.</summary>
    public static class RM_BurnRead
    {
        /// <summary>A cell burned recently when its fuel was spent at most `within` ticks ago (never a pristine cell, never
        /// a spent tick from the future).</summary>
        public static bool Recent(int spentTick, int now, int within) =>
            spentTick >= 0 && spentTick <= now && now - spentTick <= within;

        /// <summary>An actor's name in the read: the id, or "unknown" for an anonymous ignition.</summary>
        public static string Name(string actorId) => string.IsNullOrEmpty(actorId) ? "unknown" : actorId;
    }

    public static class RM_BlackSafetyKernel
    {
        /// <summary>The route a pawn would walk is breathable: no cell after its start is unsafe (harmful air or flame). No
        /// route is not a safe route.</summary>
        public static bool RouteCellsAirSafe(IList<Cell2> route, Func<int, int, bool> unsafeAt)
        {
            if (route == null || route.Count == 0) return false;
            for (int k = 1; k < route.Count; k++) if (unsafeAt(route[k].X, route[k].Y)) return false;
            return true;
        }

        /// <summary>Reassess a running flee (plan.md: "Reassess if a plume, hot wall or new fire makes the black unsafe"):
        /// a pawn still on its way to a black refuge that no longer qualifies thinks again; one that already stands there is
        /// left to the breathing retreat, and one no longer heading there is not touched.</summary>
        public static bool Reassess(bool stillHeadingThere, bool refugeStillSafe, bool arrived) =>
            stillHeadingThere && !refugeStillSafe && !arrived;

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

        /// <summary>Whether a cell of a black's district is open ground: ground that never burned. A burned cell where a
        /// plant grew back is still inside the burn (inside a walled ring it opens nothing): `regrown` decides nothing here
        /// (live pass 1 of Ignition 0.1.0, sc_black unsafe_disconnected).</summary>
        public static bool OpenGroundCell(int burnedTick, bool regrown) => burnedTick < 0;

        /// <summary>A black cell is connected to open ground when its district also holds ground that never burned (a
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

        /// <summary>The nearest black refuge among `count` cells in radial order (nearest first), or -1: a cell of a black that
        /// qualifies (blackSafe), its air at most `maxAir`, no flame beside it, reachable, and its walked route breathable
        /// (IsRefuge). Reaching it and its route (path finds) are asked only of a cell that passes the cheap reads. The fire
        /// flee asks with no air limit (blackSafe already holds the harm line); the smoke retreat asks for clean air.</summary>
        public static int RefugePick(int count, Func<int, RefugeCell> cell, double maxAir, Func<int, bool> reach,
            Func<int, bool> routeSafe)
        {
            return FirstRefuge(count, i =>
            {
                RefugeCell c = cell(i);
                if (!c.InBounds || !c.BlackSafe || c.Air > maxAir) return false;
                bool reachable = !c.FlameNear && reach(i);
                return IsRefuge(true, reachable, reachable && routeSafe(i), c.FlameNear);
            });
        }

        /// <summary>The smoke retreat's destination (Breathing.CleanAirNear) among `count` cells in radial order (nearest
        /// first), or -1: with the black refuge on (blacksOn, the moving fire's switch), the nearest black refuge in clean air
        /// (RefugePick); else, or when there is none, the nearest RetreatGround cell. With blacks on, burned ground is a
        /// destination only through the refuge test (bar black: "when the route and air there are safe"), so the retreat
        /// never ends on a hot, walled-off or smoky black, nor on one whose walked route is smoky (offline
        /// black/smoke_retreat_never_ends_on_unsafe_black: the ground fallback took the still-hot black before this).</summary>
        public static int SmokeRetreat(int count, Func<int, RefugeCell> cell, double cleanAir, bool blacksOn, Func<int, bool> reach,
            Func<int, bool> routeSafe)
        {
            int refuge = blacksOn ? RefugePick(count, cell, cleanAir, reach, routeSafe) : -1;
            return refuge >= 0 ? refuge : RetreatGround(count, cell, cleanAir, reach, blacksOn);
        }

        /// <summary>The smoke retreat's ground when no black refuge in clean air is near: the nearest of `count` cells in
        /// radial order that is in bounds, standable, in clean air, never burned when `skipBurned`, and reachable, or -1.</summary>
        public static int RetreatGround(int count, Func<int, RefugeCell> cell, double cleanAir, Func<int, bool> reach, bool skipBurned)
        {
            return FirstRefuge(count, i =>
            {
                RefugeCell c = cell(i);
                return c.InBounds && c.Standable && !(skipBurned && c.Burned) && c.Air <= cleanAir && reach(i);
            });
        }
    }

    /// <summary>What the game reads of one cell near a pawn that flees a fire or retreats from smoke (the cheap reads; reaching
    /// it and its walked route are asked lazily). Burned: the cell ever burned (not open ground, OpenGroundCell).</summary>
    public struct RefugeCell
    {
        public bool InBounds, Standable, Burned, BlackSafe, FlameNear;
        public double Air;
    }
}
