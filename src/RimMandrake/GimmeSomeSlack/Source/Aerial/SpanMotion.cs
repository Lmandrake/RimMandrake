using System;
using System.Collections.Generic;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>
    /// How the wires of one overhead span move in the wind (his walk of 2026-12-27: "in the gale force wind they are barely
    /// bouncing and bounce together, which is weird. Somewhere along the lines we lost the beautiful independent bouncing
    /// power lines... too stiff!"). Pure geometry, no Verse: RM_MapComponent_Aerial's SpanMesh draws from it, and
    /// Source/SelfTest/SpanMotionChecks.cs runs it as the mesh does.
    ///
    /// What each wire does, as the tangent x of its swing about the chord (a hanging wire of sag d stands d sin to the side
    /// and d cos below the chord, tan = x):
    ///   belly   - blown downwind by the wind across the span, shared by the wires (the same wind blows on all of them);
    ///   gust    - pulses that travel over the map, read at each point of the wire by its place on the map, so one gust
    ///             runs along the line and crosses from span to span at the mast without a break;
    ///   own     - this wire's own swing: its own period (its own sag, and a small detuning), phase, depth and slow beat;
    ///   gallop  - the part of the swing too wide for the gap between neighbours, on the span's one period, each wire a
    ///             little behind the next;
    ///   whip    - the second and third standing shapes of the wire, faster, from a storm up; hardest on a wire about to snap.
    /// Every period is fixed for the life of the span and only the amounts follow the wind, so a wind that changes never
    /// makes a wire jump (a period that followed the wind would shift the phase of a clock hours long by whole turns).
    ///
    /// Neighbours are kept apart by a push (<see cref="PushedGap"/>), never by tying them to one swing: d49ad1a582e tied
    /// them (SpanSwingSag, one mean sag) because two Futuristic wires 0.19 cell apart drifted into each other and drew as
    /// one broken line. The push leaves a pair alone while it stands at least its rest gap apart, and slows it as it closes,
    /// so the pair never comes nearer than <see cref="Margin"/> and is never held at one gap.
    /// </summary>
    public sealed class SpanMotion
    {
        // ------------------------------------------------------------------ the numbers
        /// <summary>Own swing at a breeze (vanilla wind 0.9), as the tangent of its angle.</summary>
        public const double SwingAtBreeze = 0.40;
        /// <summary>The swing grows as wind to this power: a storm (2.2) swings about 2x a breeze, a gale (4.5) over 3.5x.</summary>
        public const double SwingPower = 0.8;
        /// <summary>Steady downwind belly at a breeze straight across the span, and the power it grows by.</summary>
        public const double BellyAtBreeze = 0.15, BellyPower = 1.3;
        /// <summary>The most the belly leans (tangent). Danger it guards: a wire hauled flat across its chord reads as a
        /// rigid bar and loses its hang (the taut spans of 2026-12-15).</summary>
        public const double BellyMost = 0.85;
        /// <summary>The wind (vanilla scale) past which nothing grows further: Ignition's gale of 18 is 4.5 here. Danger it
        /// guards: a dial of 30 folding the wire over its own masts.</summary>
        public const double WindMost = 5.0;
        /// <summary>From this wind the wire begins to whip, and at the second it whips in full.</summary>
        public const double WhipFrom = 1.6, WhipFull = 4.2;
        /// <summary>The share of the gap to its neighbour a wire's own swing may take at mid-span; the rest of a wide
        /// swing is the gallop, which the wires share a little out of step.</summary>
        public const double OwnShareOfGap = 0.75;
        /// <summary>Phase between one wire and the next in the shared gallop (rad).</summary>
        public const double GallopLag = 1.3;
        /// <summary>The most a wire's own period differs from its sag's, either way.</summary>
        public const double Detune = 0.10;

        private const double GustHzA = 0.21, GustHzB = 0.357;                     // two gust trains, 4.8 s and 2.8 s apart
        private const double GustAx = 0.0140, GustAz = 0.0105, GustBx = 0.0140, GustBz = -0.0187;   // cycles per cell: about 12 and 15 cells a second

        // ------------------------------------------------------------------ the span, fixed at build
        public readonly int Strands, Nodes;
        /// <summary>This frame's sideways offset (along the span's ground normal) and rise (screen +z) of strand si at node k.</summary>
        public readonly double[][] Off, Rise;
        /// <summary>The steady belly of this frame (tangent, signed by the wind across the span; 0 when still).</summary>
        public double Lean { get; private set; }
        /// <summary>This frame's gust strength at mid-span, 0..1 (state read).</summary>
        public double GustNow { get; private set; }
        /// <summary>This frame's gust strength at node <paramref name="k"/> (state read; node 0 and the last stand at the two masts).</summary>
        public double GustAt(int k) => gust[k];

        private readonly double normalZ, step;
        private readonly double[] sag, omega, phase, depth, beat;
        private readonly double[] env, cosPi, cos2Pi, sin2Pi;                       // per node: sin^2(pi t), cos(pi t), cos(2 pi t), sin(2 pi t)
        private readonly double[] lagCos, lagSin, gaCos, gaSin, gbCos, gbSin;       // per node: the travelling swing and the two gust trains
        private readonly double[] gust;
        private readonly double gustPhaseA, gustPhaseB, omegaSpan, phaseSpan, gapMid;
        private readonly int[][] order;                                             // per node: strands by rest offset across the span
        private readonly double[][] restQ;                                          // [strand][node]: rest offset across the span
        private readonly double margin;

        /// <summary>The nearest two wires of a span come: one wire width and the 1.5 px gap that keeps them two lines at play zoom.</summary>
        public double Margin => margin;
        public double OmegaOf(int si) => omega[si];

        /// <param name="ends">the span's wires (AerialMath.SpanStrands) and <paramref name="curves"/> their rest curves</param>
        /// <param name="sags">each wire's mid-span sag, cells</param>
        /// <param name="width">the look's wire width, cells</param>
        public SpanMotion(IList<AerialMath.SpanStrand> ends, IList<List<P2>> curves, IList<double> sags, P2 baseA, P2 baseB, double width, int seed)
        {
            Strands = curves.Count;
            double len = Math.Max(0.01, P2.Dist(baseA, baseB));
            double dx = (baseB.X - baseA.X) / len, dz = (baseB.Z - baseA.Z) / len, nx = -dz, nz = dx;
            normalZ = nz;
            Nodes = Math.Max(12, Math.Min(48, (int)Math.Ceiling(len / 0.5))) + 1;
            step = 1.0 / (Nodes - 1);
            margin = width + AerialMath.MinStrandGap;

            place = new double[Math.Max(1, Strands)];
            Off = new double[Strands][]; Rise = new double[Strands][]; restQ = new double[Strands][];
            sag = new double[Strands]; omega = new double[Strands]; phase = new double[Strands]; depth = new double[Strands]; beat = new double[Strands];
            double meanSag = 0;
            for (int si = 0; si < Strands; si++)
            {
                Off[si] = new double[Nodes]; Rise[si] = new double[Nodes]; restQ[si] = new double[Nodes];
                sag[si] = Math.Max(0, sags[si]);
                meanSag += sag[si] / Strands;
            }
            // the wires take different places in one spread of periods and of phases (their order shuffled by the seed), so
            // two neighbours never start in step and never share a period
            int turn = Strands > 0 ? (int)(AerialMath.U(seed, 21) * Strands) : 0;
            for (int si = 0; si < Strands; si++)
            {
                // two wires have one seat each, and the shallower takes the faster one: a deeper wire swings slower, so its sag and
                // its seat pull the periods apart and can never cancel
                int seat = Strands == 2 ? (sag[si] < sag[1 - si] || (sag[si] == sag[1 - si] && si == 1) ? 1 : 0) : (si * 2 + turn) % Strands;
                double spread = Strands == 1 ? 0.5 : (seat + 0.25 + 0.5 * AerialMath.U(seed, 30 + si)) / Strands;
                omega[si] = AerialMath.SwayOmega(sag[si]) * (1 - Detune + 2 * Detune * spread);
                phase[si] = 2 * Math.PI * (AerialMath.U(seed, 3) + (si + 0.35 * AerialMath.U(seed, 40 + si)) / Math.Max(1, Strands));
                depth[si] = 0.86 + 0.28 * AerialMath.U(seed, 50 + si);
                beat[si] = 2 * Math.PI * AerialMath.U(seed, 60 + si);
            }
            omegaSpan = 0.93 * AerialMath.SwayOmega(meanSag);
            phaseSpan = 2 * Math.PI * AerialMath.U(seed, 4);

            env = new double[Nodes]; cosPi = new double[Nodes]; cos2Pi = new double[Nodes]; sin2Pi = new double[Nodes];
            lagCos = new double[Nodes]; lagSin = new double[Nodes]; gaCos = new double[Nodes]; gaSin = new double[Nodes]; gbCos = new double[Nodes]; gbSin = new double[Nodes];
            gust = new double[Nodes];
            double mx = (baseA.X + baseB.X) / 2, mz = (baseA.Z + baseB.Z) / 2;
            gustPhaseA = -(GustAx * mx + GustAz * mz); gustPhaseB = -(GustBx * mx + GustBz * mz) + 0.21;
            double alongA = 2 * Math.PI * len * (GustAx * dx + GustAz * dz), alongB = 2 * Math.PI * len * (GustBx * dx + GustBz * dz);
            double lag = alongA >= 0 ? 2.2 : -2.2;     // the wire's own ripple runs the way the main gust train does
            for (int k = 0; k < Nodes; k++)
            {
                double t = k * step, s = k == 0 || k == Nodes - 1 ? 0 : Math.Sin(Math.PI * t);
                env[k] = s * s; cosPi[k] = Math.Cos(Math.PI * t); cos2Pi[k] = Math.Cos(2 * Math.PI * t); sin2Pi[k] = Math.Sin(2 * Math.PI * t);
                lagCos[k] = Math.Cos(lag * t); lagSin[k] = Math.Sin(lag * t);
                gaCos[k] = Math.Cos(alongA * (t - 0.5)); gaSin[k] = Math.Sin(alongA * (t - 0.5));
                gbCos[k] = Math.Cos(alongB * (t - 0.5)); gbSin[k] = Math.Sin(alongB * (t - 0.5));
            }

            for (int si = 0; si < Strands; si++)
            {
                List<P2> c = curves[si];
                int j = 0;
                for (int k = 0; k < Nodes; k++)
                {
                    double t = k * step;
                    while (j < c.Count - 2 && AerialMath.ProjectT(ends[si].A, ends[si].B, c[j + 1]) < t) j++;
                    double t0 = AerialMath.ProjectT(ends[si].A, ends[si].B, c[j]), t1 = AerialMath.ProjectT(ends[si].A, ends[si].B, c[Math.Min(j + 1, c.Count - 1)]);
                    double f = t1 - t0 > 1e-9 ? Math.Max(0, Math.Min(1, (t - t0) / (t1 - t0))) : 0;
                    P2 p = P2.Lerp(c[j], c[Math.Min(j + 1, c.Count - 1)], f);
                    restQ[si][k] = (p.X - mx) * nx + (p.Z - mz) * nz;
                }
            }
            order = new int[Nodes][];
            for (int k = 0; k < Nodes; k++)
            {
                var o = new int[Strands];
                for (int si = 0; si < Strands; si++) o[si] = si;
                int kk = k;
                Array.Sort(o, (p, q) => { int cmp = restQ[p][kk].CompareTo(restQ[q][kk]); return cmp != 0 ? cmp : p.CompareTo(q); });
                order[k] = o;
            }
            gapMid = double.PositiveInfinity;
            int mid = Nodes / 2;
            for (int i = 0; i + 1 < Strands; i++) gapMid = Math.Min(gapMid, restQ[order[mid][i + 1]][mid] - restQ[order[mid][i]][mid]);
        }

        private static double Smooth(double a, double b, double v)
        {
            double u = Math.Max(0, Math.Min(1, (v - a) / (b - a)));
            return u * u * (3 - 2 * u);
        }

        /// <summary>The swing (tangent) a wind and the "sway strength" setting give, before gusts.</summary>
        public static double SwingFor(double wind, double strength) =>
            wind <= 0 || strength <= 0 ? 0 : SwingAtBreeze * Math.Pow(Math.Min(wind, WindMost) / 0.9, SwingPower) * strength;

        /// <summary>The steady belly (tangent) the wind across the span gives, signed as <paramref name="cross"/> is.</summary>
        public static double BellyFor(double cross, double strength)
        {
            double c = Math.Min(Math.Abs(cross), WindMost);
            return c <= 1e-9 || strength <= 0 ? 0 : Math.Sign(cross) * Math.Min(BellyMost, BellyAtBreeze * Math.Pow(c / 0.9, BellyPower) * strength);
        }

        /// <summary>How much of the whip this wind gives, 0..1.</summary>
        public static double WhipFor(double wind) => Smooth(WhipFrom, WhipFull, wind);

        /// <summary>The gap two neighbours stand apart when their own swings would leave <paramref name="free"/> between them
        /// (negative: they would have crossed): the same while at least the rest gap, and pressed toward but never onto
        /// <paramref name="margin"/> as they close, with no corner in the motion at the rest gap.</summary>
        public static double PushedGap(double free, double rest, double margin)
        {
            double room = rest - margin;
            if (free >= rest || room <= 1e-6) return Math.Max(free, rest);
            double v = (rest - free) / room;
            return margin + room / (1 + v + 0.5 * v * v);
        }

        /// <summary>Work out this frame. <paramref name="time"/> is the sway clock (game seconds), <paramref name="wind"/> the
        /// span's wind on vanilla's scale, <paramref name="cross"/> its part across the span, signed along the span's left
        /// normal, <paramref name="strain"/> 0..1 how near the span is to snapping in a gale (GaleRule). False: the wires hang
        /// still (no wind, or strength 0) and every offset is 0.</summary>
        public bool Pose(WireSwayLook look, double time, double wind, double cross, double strength, double strain = 0)
        {
            double swing = SwingFor(wind, strength);
            if (swing <= 0) { Still(); return false; }
            wind = Math.Min(wind, WindMost);
            double belly = BellyFor(cross, strength), whip = WhipFor(wind) * Math.Min(1.5, strength);
            // wind along the line shakes a wire less than wind across it
            double across = Math.Min(1, Math.Abs(cross) / Math.Max(1e-9, wind));
            swing *= 0.65 + 0.35 * across;
            // a wire that will snap swings wider and whips much harder than the rest of the line
            swing *= 1 + 0.25 * strain;
            double whip2 = (0.34 * whip + 0.55 * strain) * (look == WireSwayLook.Pendulum ? 0.4 : 1), whip3 = (0.13 * whip + 0.24 * strain) * (look == WireSwayLook.Pendulum ? 0.4 : 1);
            double stretch = 1 + 0.5 * whip + 0.1 * strain;     // the wind pulls the hang out wider than it falls
            Lean = belly;

            double a = 2 * Math.PI * (GustHzA * time + gustPhaseA), b = 2 * Math.PI * (GustHzB * time + gustPhaseB);
            double sa = Math.Sin(a), ca = Math.Cos(a), sb = Math.Sin(b), cb = Math.Cos(b);
            bool runs = look == WireSwayLook.Gust;
            for (int k = 0; k < Nodes; k++)
            {
                // Pendulum and Rope: the whole span feels one gust at a time; Gust: each point feels it as it passes
                double u = 0.5 + 0.5 * (runs ? sa * gaCos[k] - ca * gaSin[k] : sa), v = 0.5 + 0.5 * (runs ? sb * gbCos[k] - cb * gbSin[k] : sb);
                gust[k] = 0.68 * u * u + 0.32 * v * v;
            }
            GustNow = gust[Nodes / 2];

            for (int si = 0; si < Strands; si++)
            {
                double d = sag[si];
                double[] off = Off[si], rise = Rise[si];
                double full = swing * depth[si] * (1 + 0.22 * Math.Sin(0.29 * omega[si] * time + beat[si]));
                double own = Strands < 2 ? full : Math.Min(full, OwnShareOfGap * gapMid / Math.Max(0.05, d));
                double w = omega[si] * time + phase[si], sw = Math.Sin(w), cw = Math.Cos(w);
                double g = omegaSpan * time + phaseSpan - GallopLag * si, sg = (full - own) * Math.Sin(g), cg = (full - own) * Math.Cos(g);
                double light = Math.Min(1, 0.6 / Math.Max(0.05, d));     // a long, heavy wire whips no farther than a middling one
                double w2 = light * whip2 * Math.Sin(2.57 * w + 1.9 * si), w3 = light * whip3 * Math.Sin(4.31 * w + 2.3 * si + 0.7);
                double rope = look == WireSwayLook.Rope ? 0.6 * full * Math.Sin(2.1 * w + 0.9) : 0;
                double lean = belly * (0.82 + 0.32 * (depth[si] - 0.86) / 0.28);
                for (int k = 1; k < Nodes - 1; k++)
                {
                    double wave = runs ? own * (sw * lagCos[k] - cw * lagSin[k]) + sg * lagCos[k] - cg * lagSin[k] : own * sw + sg;
                    double x = lean * (0.62 + 0.76 * gust[k]) + wave * (0.72 + 0.56 * gust[k]) + (w2 + rope) * cosPi[k] + w3 * cos2Pi[k];
                    double c = 1 / Math.Sqrt(1 + x * x), dk = d * env[k];
                    off[k] = stretch * dk * x * c;
                    rise[k] = dk * (1 - stretch * c);
                }
            }
            if (Strands > 1) KeepApart();
            return true;
        }

        private void KeepApart()
        {
            for (int k = 1; k < Nodes - 1; k++)
            {
                int[] o = order[k];
                // the free places across the screen (a rise is north, so it counts by the normal's own north part)
                double sum = 0, pushedSum = 0, last = 0, lastFree = 0, lastRest = 0;
                bool moved = false;
                for (int i = 0; i < Strands; i++)
                {
                    int si = o[i];
                    double rest = restQ[si][k], q = rest + Off[si][k] + Rise[si][k] * normalZ;
                    sum += q;
                    if (i == 0) place[0] = 0;
                    else
                    {
                        double free = q - lastFree, r = rest - lastRest, p = PushedGap(free, r, Math.Min(r, margin));
                        if (p != free) moved = true;
                        place[i] = last + p;
                    }
                    last = place[i]; lastFree = q; lastRest = rest;
                    pushedSum += place[i];
                }
                if (!moved) continue;
                double shift = (sum - pushedSum) / Strands;      // the push moves neighbours apart, never the bundle
                for (int i = 0; i < Strands; i++)
                {
                    int si = o[i];
                    Off[si][k] = place[i] + shift - restQ[si][k] - Rise[si][k] * normalZ;
                }
            }
        }
        private readonly double[] place;

        private void Still()
        {
            Lean = 0; GustNow = 0;
            for (int si = 0; si < Strands; si++) { Array.Clear(Off[si], 0, Nodes); Array.Clear(Rise[si], 0, Nodes); }
        }

        /// <summary>This frame's offset of strand <paramref name="si"/> at span fraction <paramref name="t"/> (0 at both insulators).</summary>
        public void At(int si, double t, out double off, out double rise)
        {
            off = 0; rise = 0;
            if (t <= 0 || t >= 1) return;
            double f = t * (Nodes - 1);
            int k = Math.Min(Nodes - 2, (int)f);
            f -= k;
            off = Off[si][k] + (Off[si][k + 1] - Off[si][k]) * f;
            rise = Rise[si][k] + (Rise[si][k + 1] - Rise[si][k]) * f;
        }
    }
}
