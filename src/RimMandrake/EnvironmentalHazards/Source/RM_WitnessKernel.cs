using System;
namespace RimMandrake.EnvironmentalHazards
{
    public static class RM_WitnessKernel
    {
        // Taking's physical verb targets an occupied rect; its origin can be
        // farther than one cell. Fire's distant spread instigator is different.
        public static bool ActAtSource(string kind, bool adjacent) => kind == "taking" || adjacent;
        public static bool Direct(bool enabled, bool alive, bool awake, bool local, bool sight, bool actAtSource)
            => enabled && alive && awake && local && sight && actAtSource;
        public static bool Fresh(int then, int now, int horizon) => horizon >= 0 && now >= then && (long)now - then <= horizon;
        public static bool ContactAlive(int then, int now, int loss) => Fresh(then, now, loss);
        public static bool Continuous(int x, int z, int nx, int nz) => Math.Max(Math.Abs((long)x-nx), Math.Abs((long)z-nz)) == 1;
        public static bool SameKind(string expected, string actual) => !string.IsNullOrEmpty(expected) && expected == actual;
        public static bool Follow(bool fresh, bool local, bool sight, bool linked, bool sameEvent)
            => fresh && local && sight && linked && sameEvent;
    }
}
