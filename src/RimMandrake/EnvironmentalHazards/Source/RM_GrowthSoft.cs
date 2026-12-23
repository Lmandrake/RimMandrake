using System;
using System.Reflection;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    // The two writes into the Explosive Growth engine's suppression grid (grazing, the dry-air blower) go through this
    // bridge, so this kit loads without that engine. With the engine loaded the same methods are called by reflection.
    public static class RM_GrowthSoft
    {
        private static bool resolved;
        private static PropertyInfo onProp;
        private static FieldInfo suppressionField;
        private static MethodInfo suppress;

        private static void Resolve()
        {
            if (resolved) return;
            resolved = true;
            try
            {
                Type settings = GenTypes.GetTypeInAnyAssembly("RimMandrake.ExplosiveGrowth.ExplosiveGrowthSettings");
                Type api = GenTypes.GetTypeInAnyAssembly("RimMandrake.ExplosiveGrowth.ExplosiveGrowthAPI");
                if (settings == null || api == null) return;
                onProp = settings.GetProperty("On", BindingFlags.Public | BindingFlags.Static);
                suppressionField = settings.GetField("suppressionEnabled", BindingFlags.Public | BindingFlags.Static);
                suppress = api.GetMethod("Suppress", new[] { typeof(Map), typeof(IntVec3), typeof(int), typeof(int) });
            }
            catch (Exception)
            {
                suppress = null;
            }
        }

        public static bool On
        {
            get
            {
                Resolve();
                return suppress != null && onProp != null && (bool)onProp.GetValue(null, null);
            }
        }

        public static bool SuppressionEnabled
        {
            get
            {
                Resolve();
                return suppressionField == null || (bool)suppressionField.GetValue(null);
            }
        }

        public static void Suppress(Map map, IntVec3 cell, int radius, int ticks)
        {
            Resolve();
            if (suppress != null) suppress.Invoke(null, new object[] { map, cell, radius, ticks });
        }
    }
}
