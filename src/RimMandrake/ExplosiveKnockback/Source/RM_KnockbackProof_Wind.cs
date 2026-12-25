#if RM_PROOFS
// Proof build only (RM_PROOFS): live hook for the directed throw (0.4.6, Windswept's haboob). Binds ThrowDirected by
// reflection exactly as Windswept's WindThrower does, so the check covers the binding too.
using System;
using System.Globalization;
using System.Reflection;
using Verse;

namespace RimMandrake.ExplosiveKnockback
{
    public static partial class RM_KnockbackProof
    {
        /// <summary>WindThrow("thingId,dirX,dirZ,cells[,off]"): thingId is the ThingID or its number on the current map; off
        /// = the mod switch off for this one call. Returns "WIND bound=.. result=.. from=.. at=.. spawned=..".</summary>
        public static string WindThrow(string arg)
        {
            Map map = Find.CurrentMap;
            string[] a = (arg ?? "").Split(',');
            if (map == null || a.Length < 4)
            {
                return "REFUSED: thingId,dirX,dirZ,cells on a current map";
            }
            CultureInfo inv = CultureInfo.InvariantCulture;
            string want = a[0].Trim();
            Thing t = null;
            foreach (Thing x in map.listerThings.AllThings)
            {
                if (x.ThingID == want || x.thingIDNumber.ToString(inv) == want)
                {
                    t = x;
                    break;
                }
            }
            if (t == null)
            {
                return "REFUSED: no thing " + want;
            }
            Type ty = GenTypes.GetTypeInAnyAssembly("RimMandrake.ExplosiveKnockback.RM_MapComponent_Knockback");
            MethodInfo m = ty?.GetMethod("ThrowDirected", BindingFlags.Public | BindingFlags.Static, null,
                new[] { typeof(Thing), typeof(float), typeof(float), typeof(float), typeof(string) }, null);
            if (m == null || m.ReturnType != typeof(bool))
            {
                return "WIND bound=False";
            }
            var f = (Func<Thing, float, float, float, string, bool>)Delegate.CreateDelegate(typeof(Func<Thing, float, float, float, string, bool>), m);
            IntVec3 from = t.Position;
            bool was = RimMandrakeExplosiveKnockbackSettings.enabled;
            bool r;
            try
            {
                if (a.Length > 4 && a[4].Trim() == "off")
                {
                    RimMandrakeExplosiveKnockbackSettings.enabled = false;
                }
                r = f(t, float.Parse(a[1], inv), float.Parse(a[2], inv), float.Parse(a[3], inv), "proof wind");
            }
            finally
            {
                RimMandrakeExplosiveKnockbackSettings.enabled = was;
            }
            return "WIND bound=True result=" + r + " from=" + from + " at=" + (t.Spawned ? t.Position.ToString() : "in flight") + " spawned=" + t.Spawned;
        }
    }
}
#endif
