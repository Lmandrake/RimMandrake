using System;
using System.Collections.Generic;
using System.Reflection;
using Verse;

namespace RimMandrake.Stillsand
{
    // Reads one switch of RM_StillsandScope by name, once, by reflection, and keeps a cached getter. A missing class,
    // property or field answers true (the feature is on), so these features build and run before the scope file exists.
    internal static class RM_ScopeAsk
    {
        private const string ScopeType = "RimMandrake.Stillsand.RM_StillsandScope";
        private static readonly Dictionary<string, Func<bool>> getters = new Dictionary<string, Func<bool>>();

        public static bool Drums => Ask("Drums");
        public static bool GaanokFollows => Ask("GaanokFollows");
        public static bool SoorrakNest => Ask("SoorrakNest");
        public static bool Master => Ask("Master");

        internal static bool Ask(string name)
        {
            if (!getters.TryGetValue(name, out Func<bool> get))
            {
                get = Make(name);
                getters[name] = get;
            }
            try
            {
                return get();
            }
            catch
            {
                return true;
            }
        }

        private static Func<bool> Make(string name)
        {
            try
            {
                Type t = typeof(RM_ScopeAsk).Assembly.GetType(ScopeType) ?? GenTypes.GetTypeInAnyAssembly(ScopeType);
                if (t == null)
                {
                    return () => true;
                }
                const BindingFlags flags = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static;
                PropertyInfo p = t.GetProperty(name, flags);
                if (p != null && p.PropertyType == typeof(bool) && p.GetGetMethod(true) != null)
                {
                    return (Func<bool>)Delegate.CreateDelegate(typeof(Func<bool>), p.GetGetMethod(true));
                }
                FieldInfo f = t.GetField(name, flags);
                if (f != null && f.FieldType == typeof(bool))
                {
                    return () => (bool)f.GetValue(null);
                }
            }
            catch (Exception e)
            {
                Log.Warning("[RM Stillsand] scope switch " + name + " could not be read (" + e.Message + "); treating it as on.");
            }
            return () => true;
        }
    }
}
