using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>The fallen wire's unkink, kept out of AerialMath so AerialMath stays compilable alone (AerialMath.FallenPolish finds it).</summary>
    public static class FallenUnkink
    {
        /// <summary>Bar fallen_wire_curves_onto_ground (0.3.0): the finished wire, hanging part and ground alike, has no kink a ground cord could not
        /// have (CordShapeAudit.Kinks: 50 degrees within 0.12 cell). The one rounding the ground cords use, CordShape.Unkink, lays each kink again
        /// as a blend no tighter than its radius, its ends fixed (the insulator and the tip). A blend point on the ground may not stand on a blocked
        /// cell; the hanging part is in the air, so its points may stand over any cell the drop already crossed. A kink no blend clears stays:
        /// only a wall leaves no room. The touchdown index follows the arc it had.</summary>
        public static void Polish(FallenLay lay, Func<int, int, bool> walkable)
        {
            if (lay.Pts.Count < 6 || lay.GroundFrom < 1) return;
            var pts = lay.Pts.Select(p => new V2(p.X, p.Z)).ToList();
            if (CordShapeAudit.Kinks(pts, null).Count == 0) return;
            var air = new HashSet<long>();
            double[] cum0 = Geo.CumLen(pts);
            double tdArc = cum0[lay.GroundFrom], L0 = cum0[cum0.Length - 1];
            for (int i = 0; i <= lay.GroundFrom; i++) air.Add(K((int)Math.Floor(pts[i].X), (int)Math.Floor(pts[i].Z)));
            Func<V2, bool> ok = v =>
            {
                int x = (int)Math.Floor(v.X), z = (int)Math.Floor(v.Z);
                return walkable(x, z) || air.Contains(K(x, z));
            };
            List<V2> q = CordShape.Unkink(pts, ok, null, 0.05, 0.05);
            if (ReferenceEquals(q, pts) || q.Count < 2) return;
            double[] cum = Geo.CumLen(q);
            double at = tdArc * cum[cum.Length - 1] / Math.Max(1e-9, L0);
            int g = 1;
            while (g < q.Count - 1 && cum[g] < at) g++;
            lay.Pts = q.Select(v => new P2(v.X, v.Z)).ToList();
            lay.GroundFrom = g;
        }

        private static long K(int x, int z) => ((long)x << 32) ^ (uint)z;
    }
}
