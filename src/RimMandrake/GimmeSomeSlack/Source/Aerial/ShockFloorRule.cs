// Verse-free (compiled by both RimMandrake_GimmeSomeSlack and SelfTest): shock-floor power, liveness,
// energy drain, builder exemption and four-look rules for Gimme Some Slack 0.4.0
// (bars shock_floor_laid_like_floor, shock_floor_zaps_crossers).
using System;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>
    /// GSS 0.4.0 (bars shock_floor_laid_like_floor, shock_floor_zaps_crossers): pure rules for the crude shock floor
    /// of broken cable ends laid cell by cell like a floor. Carries power like a conduit, wears its run's look across
    /// all four looks, sparks and zaps only while its grid has power, drains battery power on each zap, and exempts
    /// the constructor building or repairing that cell and already-downed pawns.
    /// </summary>
    public static class ShockFloorRule
    {
        public const string DefName = "RM_ShockFloor";

        /// <summary>Energy drained from the power grid's batteries on each zap (watt-days). 40 Wd is ~6.7% of a
        /// 600 Wd vanilla battery, so repeated zaps visibly drain batteries until the floor goes dead.</summary>
        public const double ZapEnergyDrawWd = 40.0;

        /// <summary>ThingStyleDef defName for a shock floor in <paramref name="look"/>.</summary>
        public static string StyleDefName(string look) => DefName + "_" + (AerialStyles.IsLook(look) ? look : "Scrapper");

        /// <summary>Texture path for each of the four looks' crude broken-cable-ends mat. Dead state uses this
        /// texture without flecks; live state adds spark flecks on top.</summary>
        public static string LookTexturePath(string look)
        {
            switch (look)
            {
                case "Industrial": return "RimMandrake/GimmeSomeSlack/ShockFloor/ShockFloor_Industrial";
                case "Modern": return "RimMandrake/GimmeSomeSlack/ShockFloor/ShockFloor_Modern";
                case "Futuristic": return "RimMandrake/GimmeSomeSlack/ShockFloor/ShockFloor_Futuristic";
                default: return "RimMandrake/GimmeSomeSlack/ShockFloor/ShockFloor_Scrapper";
            }
        }

        /// <summary>Does a power grid currently supply power to a shock floor? True when an active generator feeds the
        /// net or batteries still hold charge above zero; false when a switch is open, batteries are empty, and no
        /// generator is connected.</summary>
        public static bool GridHasPower(double storedEnergyWd, double netSurplusW, bool hasActivePowerSource) =>
            hasActivePowerSource || storedEnergyWd > 0 || netSurplusW > 0.01;

        /// <summary>True when a shock floor cell is live (emits contacts and sparks): requires Live wires can shock,
        /// Shock floors enabled, and a powered grid.</summary>
        public static bool IsLive(bool shockOn, bool shockFloorsEnabled, bool gridPowered) =>
            ShockRule.ShockFloorLive(shockOn, shockFloorsEnabled, gridPowered);

        /// <summary>True when a shock floor cell draws live spark flecks. A dead or switched-off floor draws no sparks.</summary>
        public static bool SparksNow(bool shockOn, bool shockFloorsEnabled, bool gridPowered) =>
            IsLive(shockOn, shockFloorsEnabled, gridPowered);

        /// <summary>True when a pawn stepping onto a shock floor cell is zapped.</summary>
        public static bool CanZap(bool shockOn, bool shockFloorsEnabled, bool gridPowered, bool isDead, bool alreadyOut, bool builderOrRepairerOfThisCell) =>
            IsLive(shockOn, shockFloorsEnabled, gridPowered) && !isDead && !alreadyOut && !builderOrRepairerOfThisCell;

        /// <summary>Scoped exemption for the constructor building or repairing THIS shock floor cell. A constructor
        /// working on a different cell is not exempt.</summary>
        public static bool BuilderExempt(int floorX, int floorZ, int jobTargetX, int jobTargetZ, bool isBuildOrRepairJob) =>
            isBuildOrRepairJob && floorX == jobTargetX && floorZ == jobTargetZ;

        /// <summary>Dark dimming alpha drawn over unpowered shock floor cells so live sparking strips read
        /// unmistakably distinct from safe dark strips even while the game is paused.</summary>
        public const float DeadOverlayAlpha = 0.50f;

        /// <summary>Deterministic seeded glint offsets inside one cell (dx, dz in [-0.30, +0.30]) for per-frame
        /// live shock-floor spark glints.</summary>
        public static (float dx, float dz)[] LiveGlintOffsets(int cellX, int cellZ)
        {
            var res = new (float dx, float dz)[3];
            for (int i = 0; i < 3; i++)
            {
                double ux = AerialMath.U(cellX * 73856093 ^ cellZ * 19349663, 200 + i * 2);
                double uz = AerialMath.U(cellX * 73856093 ^ cellZ * 19349663, 201 + i * 2);
                res[i] = ((float)((ux - 0.5) * 0.60), (float)((uz - 0.5) * 0.60));
            }
            return res;
        }

        /// <summary>Drain power from the grid on a shock-floor zap. Drains stored battery energy first (up to
        /// <paramref name="drawWd"/>); if batteries are empty, succeeds only while a live generator produces surplus
        /// power. Returns false when the grid is dead.</summary>
        public static bool DrainOnZap(ref double storedEnergyWd, double netSurplusW, double drawWd = ZapEnergyDrawWd)
        {
            if (drawWd < 0) drawWd = 0;
            if (storedEnergyWd > 0)
            {
                double taken = Math.Min(storedEnergyWd, drawWd);
                storedEnergyWd = Math.Max(0.0, storedEnergyWd - taken);
                return true;
            }
            return netSurplusW > 0.01;
        }
    }
}
