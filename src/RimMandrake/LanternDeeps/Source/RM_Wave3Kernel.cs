using System;
using System.Collections.Generic;

namespace RimMandrake.LanternDeeps
{
    /// <summary>
    /// Verse-free geometry and target-selection helpers for RM_HydrocarbonWave3.cs, compiled into both the mod DLL and
    /// RimMandrakeLanternDeeps.SelfTest so regression tests exercise the exact production selection and footprint-approach logic.
    /// </summary>
    public static class Wave3Kernel
    {
        public struct Rect2
        {
            public int minX, minZ, maxX, maxZ;

            public Rect2(int minX, int minZ, int maxX, int maxZ)
            {
                this.minX = minX;
                this.minZ = minZ;
                this.maxX = maxX;
                this.maxZ = maxZ;
            }

            public bool ContainsExpanded1(int x, int z)
            {
                return x >= minX - 1 && x <= maxX + 1 && z >= minZ - 1 && z <= maxZ + 1;
            }
        }

        /// <summary>
        /// First item whose footprint (expanded by 1 cell in all 8 directions) contains (px, pz) and satisfies <paramref name="usable"/>.
        /// </summary>
        public static T PickBeside<T>(IEnumerable<T> items, int px, int pz, Func<T, Rect2> rectOf, Func<T, bool> usable)
            where T : class
        {
            foreach (T item in items)
            {
                if (rectOf(item).ContainsExpanded1(px, pz) && (usable == null || usable(item)))
                {
                    return item;
                }
            }
            return null;
        }

        /// <summary>
        /// Closest cell 8-way adjacent to <paramref name="rect"/> that satisfies <paramref name="canStand"/>.
        /// For a 1x1 standable target (e.g. a loose fire), returns the target cell itself.
        /// </summary>
        public static bool TryApproach(Rect2 rect, int fromX, int fromZ, Func<int, int, bool> canStand, out int bestX, out int bestZ)
        {
            if (rect.minX == rect.maxX && rect.minZ == rect.maxZ && canStand(rect.minX, rect.minZ))
            {
                bestX = rect.minX;
                bestZ = rect.minZ;
                return true;
            }
            bool found = false;
            int bx = 0, bz = 0;
            long bestD = long.MaxValue;
            for (int x = rect.minX - 1; x <= rect.maxX + 1; x++)
            {
                for (int z = rect.minZ - 1; z <= rect.maxZ + 1; z++)
                {
                    if (x >= rect.minX && x <= rect.maxX && z >= rect.minZ && z <= rect.maxZ) continue;
                    if (!canStand(x, z)) continue;
                    long dx = x - fromX;
                    long dz = z - fromZ;
                    long d = dx * dx + dz * dz;
                    if (d < bestD)
                    {
                        bestD = d;
                        bx = x;
                        bz = z;
                        found = true;
                    }
                }
            }
            bestX = bx;
            bestZ = bz;
            return found;
        }
    }
}
