using System;
using System.Reflection;
using Verse;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>
    /// GSS 0.4.0 (bar wires_lean_with_ignition_wind; work_no_bar Ignition spark conversion): soft reflection adapter
    /// to Ignition's public Wind and IgnitionLaw contracts (RimMandrake.Ignition.RM_IgnitionMapComponent). Needs no
    /// compile-time reference to Ignition; when Ignition is absent, every method reports available=false and Gimme
    /// Some Slack keeps its 0.3.0 behaviour.
    /// </summary>
    public static class IgnitionBridge
    {
        private static bool resolved;
        private static Type ignitionCompType;
        private static MethodInfo windAtMethod;
        private static FieldInfo windVxField, windVyField, windIsCalmField;
        private static MethodInfo submitFireAttemptMethod;

        private static void Resolve()
        {
            if (resolved) return;
            resolved = true;
            try
            {
                ignitionCompType = GenTypes.GetTypeInAnyAssembly("RimMandrake.Ignition.RM_IgnitionMapComponent");
                if (ignitionCompType == null) return;

                windAtMethod = ignitionCompType.GetMethod("WindAt", BindingFlags.Public | BindingFlags.Instance, null, new[] { typeof(IntVec3) }, null);
                if (windAtMethod != null)
                {
                    Type sampleType = windAtMethod.ReturnType;
                    windVxField = sampleType.GetField("Vx", BindingFlags.Public | BindingFlags.Instance);
                    windVyField = sampleType.GetField("Vy", BindingFlags.Public | BindingFlags.Instance);
                    windIsCalmField = sampleType.GetField("IsCalm", BindingFlags.Public | BindingFlags.Instance);
                    if (windVxField == null || windVyField == null || windIsCalmField == null)
                        windAtMethod = null;
                }
                // Ignition's wind scale (RM_WindLevels.VanillaFactor): a span reads Ignition's wind on vanilla's scale
                Type levels = GenTypes.GetTypeInAnyAssembly("RimMandrake.Ignition.RM_WindLevels");
                FieldInfo factor = levels?.GetField("VanillaFactor", BindingFlags.Public | BindingFlags.Static);
                object fv = factor == null ? null : (factor.IsLiteral ? factor.GetRawConstantValue() : factor.GetValue(null));
                if (fv != null && Convert.ToDouble(fv) > 0) windPerVanilla = Convert.ToDouble(fv);

                submitFireAttemptMethod = ignitionCompType.GetMethod(
                    "SubmitFireAttempt",
                    BindingFlags.Public | BindingFlags.Instance,
                    null,
                    new[] { typeof(IntVec3), typeof(float), typeof(string), typeof(Thing) },
                    null);
            }
            catch (Exception e)
            {
                ignitionCompType = null;
                windAtMethod = null;
                submitFireAttemptMethod = null;
                Log.Warning("[GimmeSomeSlack] Ignition soft-reflection lookup failed; falling back to native sway/ignition: " + e.Message);
            }
        }

        private static double windPerVanilla = AerialMath.IgnitionWindPerVanilla;
        /// <summary>Ignition's wind strength for vanilla wind 1 (its RM_WindLevels.VanillaFactor; AerialMath.IgnitionWindPerVanilla
        /// when Ignition does not say).</summary>
        public static double WindPerVanilla { get { Resolve(); return windPerVanilla; } }

        public static bool WindAvailable { get { Resolve(); return ignitionCompType != null && windAtMethod != null; } }
        public static bool IgnitionLawAvailable { get { Resolve(); return ignitionCompType != null && submitFireAttemptMethod != null; } }

        /// <summary>Read Ignition's wind vector (vx, vz) and calm flag at <paramref name="c"/> on <paramref name="map"/>.
        /// Note: Ignition's WindSample stores world X in Vx and world Z in Vy (Wind.cs). Returns false when Ignition is
        /// not loaded on this map.</summary>
        public static bool TryGetWindAt(Map map, IntVec3 c, out double vx, out double vz, out bool isCalm)
        {
            vx = 0; vz = 0; isCalm = false;
            if (map == null) return false;
            Resolve();
            if (ignitionCompType == null || windAtMethod == null) return false;
            try
            {
                MapComponent comp = map.GetComponent(ignitionCompType);
                if (comp == null) return false;
                object sample = windAtMethod.Invoke(comp, new object[] { c });
                if (sample == null) return false;
                vx = Convert.ToDouble(windVxField.GetValue(sample));
                vz = Convert.ToDouble(windVyField.GetValue(sample));
                isCalm = Convert.ToBoolean(windIsCalmField.GetValue(sample));
                return true;
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[GimmeSomeSlack] Ignition WindAt call threw; falling back to native sway: " + e, 0x6A5E9);
                windAtMethod = null;
                return false;
            }
        }

        /// <summary>Submit a live-wire fire attempt through Ignition's IgnitionLaw contract with cause "live wire".
        /// Sets <paramref name="ignitionPresent"/> true when Ignition is active on <paramref name="map"/>.</summary>
        public static bool TrySubmitFireAttempt(Map map, IntVec3 c, float heat, string cause, Thing source, out bool ignitionPresent)
        {
            ignitionPresent = false;
            if (map == null) return false;
            Resolve();
            if (ignitionCompType == null || submitFireAttemptMethod == null) return false;
            try
            {
                MapComponent comp = map.GetComponent(ignitionCompType);
                if (comp == null) return false;
                ignitionPresent = true;
                object r = submitFireAttemptMethod.Invoke(comp, new object[] { c, heat, cause ?? "live wire", source });
                return r is bool b && b;
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[GimmeSomeSlack] Ignition SubmitFireAttempt threw; falling back to native ignition: " + e, 0x6A5EA);
                submitFireAttemptMethod = null;
                ignitionPresent = false;
                return false;
            }
        }
    }
}
