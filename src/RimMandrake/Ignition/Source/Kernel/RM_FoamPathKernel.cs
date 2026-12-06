// Pure C# decision of the firefoam sprayer carrier (Game/FoamPath.cs, bar foam_path_through_fire, Ignition 0.2.0).
// Moved from Pyrelands with its three fixes:
//   1. Switching automatic foam off cancels an in-flight automatic shot in aim (manual/drafted aim stays intact).
//   2. A sleeping carrier never auto-fires.
//   3. The sprayer description notes that a shield belt blocks it.
// Zero Verse/UnityEngine dependencies.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public enum RM_FoamGate
    {
        Foam,
        Disabled,
        NoSprayer,
        NotOurs,
        Drafted,
        Sleeping,
        Incapable,
        Busy,
        NotReady,
    }

    public static class RM_FoamPathKernel
    {
        /// <summary>Path cells read ahead (matches vanilla Pawn_PathFollower.PatherTick PeekNextCells(20)).</summary>
        public const int LookAheadCells = 20;

        /// <summary>Shipped sprayer range in cells (Defs/ThingDefs/RM_Ignition_Sprayer.xml).</summary>
        public const double ShippedRange = 9.9;

        private static readonly int[] NX = { 0, 1, 0, -1, 1, 1, -1, -1 };
        private static readonly int[] NZ = { 1, 0, -1, 0, 1, -1, -1, 1 };

        /// <summary>Whether this pawn may automatically foam now. Order of reasons is the check order:
        /// enabled (Firefoam path switch), carriesSprayer, ours (player humanlike), drafted (manual aim),
        /// sleeping (fix 2: never auto-fire while asleep), incapable (downed/mental/burning), busy (non-mobile stance),
        /// ready (verb available and not bursting).</summary>
        public static RM_FoamGate Gate(
            bool enabled,
            bool carriesSprayer,
            bool ours,
            bool drafted,
            bool sleeping,
            bool incapable,
            bool busy,
            bool ready)
        {
            if (!enabled) return RM_FoamGate.Disabled;
            if (!carriesSprayer) return RM_FoamGate.NoSprayer;
            if (!ours) return RM_FoamGate.NotOurs;
            if (drafted) return RM_FoamGate.Drafted;
            if (sleeping) return RM_FoamGate.Sleeping;
            if (incapable) return RM_FoamGate.Incapable;
            if (busy) return RM_FoamGate.Busy;
            if (!ready) return RM_FoamGate.NotReady;
            return RM_FoamGate.Foam;
        }

        /// <summary>Fix 1: when automatic foam switches off while an automatic warmup is in progress, cancel the shot;
        /// a manual/player-aimed shot (autoStartedWarmup == false, or drafted) keeps aiming uninterrupted.</summary>
        public static bool ShouldCancelAutoWarmup(bool enabled, bool autoStartedWarmup, bool drafted, bool warmingUp)
        {
            return warmingUp && autoStartedWarmup && !enabled && !drafted;
        }

        /// <summary>The first burning cell "in the way" (carrier's cell, path ahead within LookAheadCells, or an 8-neighbour
        /// of either) that the sprayer can hit. Fires away from the path are ignored.</summary>
        public static bool PickTarget(
            int px,
            int pz,
            IList<int> pathX,
            IList<int> pathZ,
            Func<int, int, bool> burning,
            Func<int, int, bool> canHit,
            out int tx,
            out int tz)
        {
            int n = pathX == null || pathZ == null ? 0 : Math.Min(Math.Min(pathX.Count, pathZ.Count), LookAheadCells);
            for (int i = -1; i < n; i++)
            {
                int cx = i < 0 ? px : pathX[i];
                int cz = i < 0 ? pz : pathZ[i];
                if (burning(cx, cz) && canHit(cx, cz))
                {
                    tx = cx;
                    tz = cz;
                    return true;
                }
                for (int k = 0; k < 8; k++)
                {
                    int ax = cx + NX[k], az = cz + NZ[k];
                    if (burning(ax, az) && canHit(ax, az))
                    {
                        tx = ax;
                        tz = az;
                        return true;
                    }
                }
            }
            tx = tz = 0;
            return false;
        }

        /// <summary>True when (x, z) is the carrier's cell, a path cell within LookAheadCells, or an 8-neighbour of either.</summary>
        public static bool InTheWay(int x, int z, int px, int pz, IList<int> pathX, IList<int> pathZ)
        {
            int n = pathX == null || pathZ == null ? 0 : Math.Min(Math.Min(pathX.Count, pathZ.Count), LookAheadCells);
            for (int i = -1; i < n; i++)
            {
                int cx = i < 0 ? px : pathX[i];
                int cz = i < 0 ? pz : pathZ[i];
                if (Math.Abs(x - cx) <= 1 && Math.Abs(z - cz) <= 1) return true;
            }
            return false;
        }

        /// <summary>Fix 3: the sprayer description tells the player that a shield belt blocks it.</summary>
        public static bool DescriptionMentionsShieldBelt(string description)
        {
            if (string.IsNullOrWhiteSpace(description)) return false;
            string low = description.ToLowerInvariant();
            return low.Contains("shield belt") && (low.Contains("block") || low.Contains("prevent") || low.Contains("cannot"));
        }
    }
}
