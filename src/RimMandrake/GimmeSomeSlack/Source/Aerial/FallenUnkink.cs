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
            if (lay.Pts.Count < 3 || lay.GroundFrom < 1) return;
            var air = new HashSet<long>();
            for (int i = 0; i <= lay.GroundFrom; i++) air.Add(K((int)Math.Floor(lay.Pts[i].X), (int)Math.Floor(lay.Pts[i].Z)));
            const double wallMargin = 0.13;
            Func<P2, bool> okGround = p => AerialMath.PointClearOfWalls(p, walkable, wallMargin);
            Func<V2, bool> ok = v =>
            {
                int x = (int)Math.Floor(v.X), z = (int)Math.Floor(v.Z);
                return okGround(new P2(v.X, v.Z)) || air.Contains(K(x, z));
            };
            var pts = lay.Pts.Select(p => new V2(p.X, p.Z)).ToList();
            if (pts.Count < 6)
            {
                // Subdivide the original segments so the sparse lay keeps its bends and its touchdown sample.
                double step = Math.Min(CordShapeAudit.KinkStep, Geo.Length(pts) / 5);
                if (step <= 1e-9) return;
                var dense = new List<V2> { pts[0] };
                int touchdown = lay.GroundFrom;
                for (int i = 1; i < pts.Count; i++)
                {
                    V2 segment = pts[i] - pts[i - 1];
                    int steps = (int)Math.Ceiling(segment.Len / step);
                    for (int j = 1; j < steps; j++)
                        dense.Add(pts[i - 1] + segment * ((double)j / steps));
                    dense.Add(pts[i]);
                    if (i == touchdown) lay.GroundFrom = dense.Count - 1;
                }
                pts = dense;
                lay.Pts = pts.Select(v => new P2(v.X, v.Z)).ToList();
            }
            if (CordShapeAudit.Kinks(pts, null).Count > 0)
            {
                double[] cum0 = Geo.CumLen(pts);
                double tdArc = cum0[lay.GroundFrom], L0 = cum0[cum0.Length - 1];
                List<V2> q = CordShape.Unkink(pts, ok, null, 0.05, 0.05);
                if (!ReferenceEquals(q, pts) && q.Count >= 2)
                {
                    double[] cum = Geo.CumLen(q);
                    double at = tdArc * cum[cum.Length - 1] / Math.Max(1e-9, L0);
                    int g = 1;
                    while (g < q.Count - 1 && cum[g] < at) g++;
                    lay.Pts = q.Select(v => new P2(v.X, v.Z)).ToList();
                    lay.GroundFrom = g;
                }
            }
            // Gently relax any remaining >34 deg angular corner over a 0.25-cell window (short fallen wires / hooks),
            // strictly accepting each step only when it lowers MaxCurveTurn (never shrinking a coil into a pinch).
            double curTurn = AerialMath.MaxCurveTurn(lay.Pts, 0.25);
            for (int iter = 0; iter < 60 && curTurn > 34.0; iter++)
            {
                int n = lay.Pts.Count;
                var next = new List<P2>(lay.Pts);
                bool moved = false;
                for (int i = 1; i < n - 1; i++)
                {
                    P2 a = lay.Pts[i - 1], b = lay.Pts[i], c = lay.Pts[i + 1];
                    double ux = b.X - a.X, uz = b.Z - a.Z, vx = c.X - b.X, vz = c.Z - b.Z;
                    if (ux * ux + uz * uz < 1e-9 || vx * vx + vz * vz < 1e-9) continue;
                    double deg = Math.Abs(Math.Atan2(ux * vz - uz * vx, ux * vx + uz * vz)) * 180.0 / Math.PI;
                    if (deg < 0.8) continue;
                    var sm = new P2(0.25 * a.X + 0.5 * b.X + 0.25 * c.X, 0.25 * a.Z + 0.5 * b.Z + 0.25 * c.Z);
                    bool allowed = i < lay.GroundFrom
                        ? (walkable((int)Math.Floor(sm.X), (int)Math.Floor(sm.Z)) || air.Contains(K((int)Math.Floor(sm.X), (int)Math.Floor(sm.Z))))
                        : okGround(sm);
                    if (allowed) { next[i] = sm; moved = true; }
                }
                if (!moved) break;
                double nextTurn = AerialMath.MaxCurveTurn(next, 0.25);
                if (nextTurn >= curTurn - 0.05) break;
                lay.Pts = next;
                curTurn = nextTurn;
            }
        }

        private static long K(int x, int z) => ((long)x << 32) ^ (uint)z;
    }
}
