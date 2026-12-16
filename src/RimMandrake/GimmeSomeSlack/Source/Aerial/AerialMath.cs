// Gimme Some Slack L5 -- aerial power lines, the Verse-free half (design:
// design/RimMandrake/messy_conduit_phase2_design_2026-10-02.md section 2).
// No Verse / Unity reference on purpose: Source/SelfTest compiles this PRODUCTION file directly
// (AerialSelfTest.cs). The game side (CompAerialAnchor, RM_MapComponent_Aerial, CompPowerTap)
// translates Things into these plain records and acts on the answers.
using System;
using System.Collections.Generic;
using System.Linq;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>The pole-wire sway look (owner 2026-11-16 review matrix): Pendulum, Rope or Gust (AerialMath.SwayPose).</summary>
    public enum WireSwayLook { Pendulum, Rope, Gust }

    /// <summary>A ground-plane point: X east, Z north (RimWorld's x / z).</summary>
    public struct P2
    {
        public double X, Z;
        public P2(double x, double z) { X = x; Z = z; }
        public static double Dist(P2 a, P2 b) => Math.Sqrt((a.X - b.X) * (a.X - b.X) + (a.Z - b.Z) * (a.Z - b.Z));
        public static P2 Lerp(P2 a, P2 b, double t) => new P2(a.X + (b.X - a.X) * t, a.Z + (b.Z - a.Z) * t);
        public override string ToString() => "(" + X.ToString("0.00") + "," + Z.ToString("0.00") + ")";
    }

    /// <summary>Up = strung and carrying power; Cut = parted (explosion / roof): both halves lie at their anchors;
    /// Planned = 0.4.0 ordered link waiting for a colonist job (draws faintly, carries no power);
    /// Unlinking = 0.4.0 strung wire ordered down, waiting for a colonist job (stays up and carries power until removed).</summary>
    public enum SpanState { Up, Cut, Planned, Unlinking }

    /// <summary>GSS 0.4.0 (bars link_is_colonist_job, unlink_is_colonist_job): what pending colonist order a span holds.</summary>
    public enum WireOrderKind { None = 0, Link = 1, Unlink = 2 }

    public enum LinkVerdict { Ok, Self, AlreadyLinked, OutOfRange, FullA, FullB, Foreign, NotAnchor, Roofed, Gone, WrongKind }
    /// <summary>What a "Link wire" click does: nothing, a new span, or the cut span between the two anchors put back up.</summary>
    public enum LinkAct { Refuse, String, Restore }

    /// <summary>PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE phase 4: what an overhead span carries. Power (masts, lamp masts, wall
    /// brackets: joins power nets) or Pipe (FlowWorks pipe poles: no power, a thicker, stiffer span). Set per anchor def on
    /// AerialAnchorExtension.lineKind; a span only ever joins two anchors of one kind.</summary>
    public enum AerialLineKind { Power = 0, Pipe = 1 }

    /// <summary>Per-kind span numbers (pure). The power numbers are AerialSettings'; the pipe numbers are FlowWorks' Mod
    /// Settings, handed over through AerialLineProfiles.RegisterPipeProfile. The defaults here apply only until (or unless)
    /// FlowWorks registers, and must equal FlowWorks' RM_PipePoleMath defaults (its SelfTest compiles both and checks).</summary>
    public static class AerialKinds
    {
        public const float PowerSpanMin = 4f, PowerSpanMax = 40f;
        /// <summary>Owner, pipes-across-pits ruling (proposal max span 12).</summary>
        public const float PipeMaxSpanDefault = 12f;
        /// <summary>Owner by card 2026-10-20 (line widths spec): "about a third of GSS wire sag, about 2% of span".</summary>
        public const float PipeSagDefault = 0.02f;
        /// <summary>Sanity bounds on whatever is registered (the slider bounds are FlowWorks').</summary>
        public const float PipeSpanMin = 2f, PipeSpanMax = 30f, PipeSagMax = 0.15f;

        public static float Clamp(float v, float lo, float hi) => float.IsNaN(v) ? lo : (v < lo ? lo : (v > hi ? hi : v));

        /// <summary>Longest span of this kind, cells.</summary>
        public static float RangeFor(AerialLineKind k, float powerMaxSpan, float pipeMaxSpan) =>
            k == AerialLineKind.Pipe ? Clamp(pipeMaxSpan, PipeSpanMin, PipeSpanMax) : Clamp(powerMaxSpan, PowerSpanMin, PowerSpanMax);

        /// <summary>Sag factor of this kind (fraction of the span length).</summary>
        public static float SagFor(AerialLineKind k, float powerSag, float pipeSag) =>
            k == AerialLineKind.Pipe ? Clamp(pipeSag, 0f, PipeSagMax) : (float.IsNaN(powerSag) || powerSag < 0f ? 0f : powerSag);

        /// <summary>The deepest point of a span below its chord, cells: SpanCurve's sag at t = 0.5.</summary>
        public static double SagDepth(double spanLength, double sagFactor) => Math.Max(0, sagFactor) * Math.Max(0, spanLength);

        /// <summary>A pipe is one rigid run: one strand, no drip loop, no wind sway (it is not a wire).</summary>
        public static int StrandCap(AerialLineKind k, int maxStrands) => k == AerialLineKind.Pipe ? 1 : maxStrands;
        public static bool Drips(AerialLineKind k, bool dripSetting) => k == AerialLineKind.Power && dripSetting;
        public static bool Sways(AerialLineKind k) => k == AerialLineKind.Power;
        /// <summary>Only a power anchor joins a power net or draws drop wires to the devices beside it.</summary>
        public static bool CarriesPower(AerialLineKind k) => k == AerialLineKind.Power;

        /// <summary>PIPE_POLE_SWITCH_DECIDE_HOSTAGE_TO_WIRES (owner by card 2026-10-21: "Their own switch."): which switch governs
        /// an anchor of this kind. A power anchor obeys GSS's power-lines master switch; a pipe pole obeys FlowWorks' pipe-pole
        /// switch (registered through AerialLineProfiles.RegisterPipeSwitch) and never the power one.</summary>
        public static bool KindOn(AerialLineKind k, bool powerOn, bool pipeOn) => CarriesPower(k) ? powerOn : pipeOn;

        /// <summary>A behaviour whose GSS setting sits under the power master (auto-link, the wire-down alert, the owner-change
        /// cut): a power anchor needs the master AND that setting; a pipe pole needs only its own switch, because those GSS
        /// settings are power-line settings, greyed out with the power master off.</summary>
        public static bool KindBehaviour(AerialLineKind k, bool powerOn, bool pipeOn, bool powerSetting) =>
            CarriesPower(k) ? powerOn && powerSetting : pipeOn;
    }

    /// <summary>What the link rules need to know about one anchor (or a candidate target).</summary>
    public class AnchorInfo
    {
        public int Id, X, Z, Faction, MaxLinks;
        public bool Roofed;
        /// <summary>What the anchor's spans carry; a span joins one kind only (phase 4).</summary>
        public AerialLineKind Kind = AerialLineKind.Power;
        /// <summary>False for anything that is not one of our anchors (their conduit, a battery): never a link target.</summary>
        public bool IsAnchor = true;
        public List<int> Linked = new List<int>();
    }

    /// <summary>One fallen cord lying at an anchor, as the unlink rules see it (CompAerialAnchor.FallenCord): Partner = the
    /// anchor whose cut span it belongs to, -1 = that anchor is dead; Aim = where the wire's end lies (the cut point);
    /// Toward = the cell of its dead pole (or of the cut, while the partner lives).</summary>
    public struct CordInfo { public int Partner; public float AimX, AimZ; public int TowardX, TowardZ; }

    /// <summary>One span that falls to the floor when its other anchor dies: it lies from Survivor's base
    /// toward the dead anchor's cell (TowardDead).</summary>
    public struct FallenSpec { public int Survivor; public bool TowardDead; }

    /// <summary>GSS 0.3.0 launch warning: one anchor on the map at the launch confirm dialog. Aboard = it would fly
    /// (Gravship.AddThing's rule, read by the dialog patch). Spans = the take-off's own span list (CompAerialAnchor.LaunchSpans).</summary>
    public class LaunchAnchor
    {
        public int Id, X, Z;
        public bool Aboard;
        public List<(int, SpanState)> Spans = new List<(int, SpanState)>();
    }

    /// <summary>One ground anchor whose wire to the ship snaps at take-off: its id and cell (-1 when the dialog has no entry
    /// for it), and the first ship anchor (lowest id) it hangs from.</summary>
    public struct LaunchSnap { public int Ground, Aboard, X, Z; }

    public class RemovalPlan
    {
        /// <summary>Every anchor whose net must be rebuilt (the despawn gap, design 2.2).</summary>
        public List<int> Reseed = new List<int>();
        public List<FallenSpec> Fallen = new List<FallenSpec>();
        /// <summary>GS-1: partners flying with this anchor on the same gravship; their span is kept, not taken down.</summary>
        public List<int> Kept = new List<int>();
        /// <summary>GS-1: partners left on the ground while this anchor flies off; their span snapped at launch (an UP span's half is in Fallen).</summary>
        public List<int> Grounded = new List<int>();
    }

    /// <summary>A watchdog read: the net id at each end of a span (-1 = no net).</summary>
    public struct SpanNetRead { public int Span, NetA, NetB; public SpanState State; }

    public class FallenLay
    {
        public List<P2> Pts = new List<P2>();
        public P2 Tip;
        /// <summary>Where the end is on screen now, and which way it points: the writhing end moves, its spark and glow go with it. Tip while it is still.</summary>
        public P2 TipNow, OutNow;
        /// <summary>True when an unwalkable cell stopped the cord before its length ran out ("the rest is over the wall").</summary>
        public bool Blocked;
        /// <summary>Index into <see cref="Pts"/> of the first point that lies ON THE GROUND (the touchdown); points before it
        /// hang from the insulator and carry its height as extra screen +Z, so they are not ground cells (GPT pre-release
        /// C3). -1 when nothing of the cable reached the ground.</summary>
        public int GroundFrom = -1;
        public bool TipGrounded => GroundFrom >= 0;
    }

    /// <summary>
    /// A mast's body under its crossarm as the screen shows it (MastBodyTable, measured from each look's art): rows of (z above
    /// the base point, left x, right x) in cells, from the foot up to <see cref="Top"/>, where the crossarm starts and wires tie on.
    /// A fallen wire is never drawn over it: the look of 2026-12-15 saw the middle wire "run straight down the middle of the mast's
    /// face like a painted stripe" and ground runs "cross sideways over the front of the pole shaft just above the base collar".
    /// </summary>
    public sealed class MastBody
    {
        public readonly double Top;
        public readonly double[] Rows;
        public MastBody(double top, double[] rows) { Top = top; Rows = rows ?? new double[0]; }

        /// <summary>The body's extent (left, right; cells from the base point) at height <paramref name="z"/>; (0, 0) off the rows.</summary>
        public void Extent(double z, out double left, out double right)
        {
            left = right = 0;
            double best = double.MaxValue;
            for (int i = 0; i + 2 < Rows.Length; i += 3)
            {
                double d = Math.Abs(Rows[i] - z);
                if (d < best) { best = d; left = Rows[i + 1]; right = Rows[i + 2]; }
            }
            if (best > 0.05) left = right = 0;
        }

        /// <summary>Is a wire of half width <paramref name="hw"/> centred <paramref name="dx"/>, <paramref name="dz"/> from the base
        /// point drawn over the body (under the crossarm, on a row with art)?</summary>
        public bool Covers(double dx, double dz, double hw)
        {
            if (dz >= Top) return false;
            Extent(dz, out double l, out double r);
            if (l == 0 && r == 0) return false;
            return dx > l - hw && dx < r + hw;
        }

        /// <summary>How far from the base point (cells, toward <paramref name="side"/> +1 east / -1 west) a wire of half width
        /// <paramref name="hw"/> hangs clear of the body between heights <paramref name="z0"/> and <paramref name="z1"/>.</summary>
        public double Clear(int side, double z0, double z1, double hw)
        {
            double m = 0;
            for (int i = 0; i + 2 < Rows.Length; i += 3)
                if (Rows[i] >= z0 && Rows[i] <= z1) m = Math.Max(m, side > 0 ? Rows[i + 2] : -Rows[i + 1]);
            return m + hw + DrapeGap;
        }

        /// <summary>The clear gap (cells) a draped wire keeps from the body's edge: about a pixel at the close look.</summary>
        public const double DrapeGap = 0.03;
    }

    public static class AerialMath
    {
        // ------------------------------------------------------------------ hashing (deterministic, platform-stable)
        public static uint Hash(int a, int b = 0, int c = 0)
        {
            unchecked
            {
                uint h = 2166136261u;
                h = (h ^ (uint)a) * 16777619u;
                h = (h ^ (uint)b) * 16777619u;
                h = (h ^ (uint)c) * 16777619u;
                h ^= h >> 13; h *= 0x5bd1e995u; h ^= h >> 15;
                return h;
            }
        }

        /// <summary>A deterministic value in [0,1) from (seed, salt).</summary>
        public static double U(int seed, int salt) => (Hash(seed, salt, 0x51A7) & 0xFFFFFF) / (double)0x1000000;

        // ------------------------------------------------------------------ the span curve (design 2.5)
        /// <summary>
        /// P(t) = lerp(A, B, t) + (0, -sag * Droop(t)), sag = sagFactor * |AB|, sampled about every
        /// <paramref name="step"/> cells plus <see cref="SpanEndSamples"/> by each insulator. Top-down RimWorld fakes height as +z on
        /// screen, so a screen-down droop reads as a hanging wire from any direction. Ends are exactly A and B.
        /// </summary>
        public static List<P2> SpanCurve(P2 a, P2 b, double sagFactor, double step = 0.5)
        {
            double len = P2.Dist(a, b);
            double sag = Math.Max(0, sagFactor) * len;
            List<double> ts = SpanTs(len, step);
            var pts = new List<P2>(ts.Count);
            foreach (double t in ts)
            {
                P2 p = P2.Lerp(a, b, t);
                p.Z -= sag * Droop(t);
                pts.Add(p);
            }
            pts[0] = a;
            pts[pts.Count - 1] = b;
            return pts;
        }

        /// <summary>Multi-strand span curve: on a horizontal span (|dx| &gt; |dz| with inner span &gt; 1 cell between the
        /// innermost insulators of the two crossarms), every strand evaluates <see cref="Droop"/> over the shared inner
        /// domain [innerA, innerB] so vertically ordered insulators keep strict non-crossing vertical separation across
        /// the entire span and never dip behind either crossarm. Vertical/diagonal/single spans match <see cref="SpanCurve"/>.</summary>
        public static List<P2> SpanStrandCurve(P2 a, P2 b, double sagFactor, double innerA, double innerB, double step = 0.5)
        {
            double dx = b.X - a.X, dz = b.Z - a.Z;
            double len = P2.Dist(a, b);
            double sag = Math.Max(0, sagFactor) * len;
            bool useInner = Math.Abs(dx) > Math.Abs(dz) && innerB > innerA + 1.0 && len > 1e-6;
            if (!useInner) return SpanCurve(a, b, sagFactor, step);
            List<double> ts = SpanTs(len, step);
            var pts = new List<P2>(ts.Count);
            double invSpan = 1.0 / (innerB - innerA);
            foreach (double t in ts)
            {
                P2 p = P2.Lerp(a, b, t);
                double u = Math.Max(0.0, Math.Min(1.0, (p.X - innerA) * invSpan));
                p.Z -= sag * Droop(u);
                pts.Add(p);
            }
            pts[0] = a;
            pts[pts.Count - 1] = b;
            return pts;
        }

        /// <summary>Soft cast ground shadow under the hanging portion (0..GroundFrom) of a fallen wire: starts at the
        /// pole base and sweeps gently to the touchdown point, offset slightly south-east like <see cref="SpanShadow"/>,
        /// so the fallen drop reads clearly as curving down from the crossarm onto the ground.</summary>
        public static List<P2> FallenDropShadow(FallenLay lay, P2 basePt)
        {
            var r = new List<P2>();
            if (lay == null || lay.GroundFrom < 1 || lay.Pts.Count <= lay.GroundFrom) return r;
            P2 td = lay.Pts[lay.GroundFrom];
            if (P2.Dist(basePt, td) < 0.25) return r;
            const int n = 8;
            for (int i = 0; i <= n; i++)
            {
                double t = i / (double)n;
                double k = 1.0 - t;
                double x = basePt.X + (td.X - basePt.X) * t + 0.14 * k * k;
                double z = basePt.Z + (td.Z - basePt.Z) * t - 0.12 * k * k;
                r.Add(new P2(x, z));
            }
            return r;
        }

        /// <summary>The span's droop as a fraction of its mid-span sag: sin^2(pi t), 0 with zero slope at both insulators, 1 at t = 0.5.
        /// The owner's pole photo (sitting 2026-11-08, "The top of power poles shows needless kinks in the wires where they connect"):
        /// a line comes in straight, rests on the insulator and goes out straight; it sags only mid-span. The old parabola 4t(1-t)
        /// left every insulator 13.5 deg off the chord (atan(4 x 0.06)), so two spans met in a 25 deg V on top of a straight pole
        /// (offline sweep gss_sitting/tools/pole_top_sweep.py: parabola 25.4 deg, sin^2 with the end samples 0.7 deg).</summary>
        public static double Droop(double t)
        {
            if (t <= 0 || t >= 1) return 0;
            double s = Math.Sin(Math.PI * t);
            return s * s;
        }

        /// <summary>Extra samples this many cells from each insulator, so the drawn first segment follows the flat end of
        /// <see cref="Droop"/> (with only the 0.5-cell steps a straight pole still showed a 4-12 deg V).</summary>
        public static readonly double[] SpanEndSamples = { 0.08, 0.16, 0.3 };

        /// <summary>The span fractions SpanCurve samples: uniform about every step cells, plus SpanEndSamples (those inside a quarter span) at each end.</summary>
        public static List<double> SpanTs(double len, double step)
        {
            int n = Math.Max(4, (int)Math.Ceiling(len / Math.Max(0.05, step)));
            var ts = new List<double>(n + 1 + 2 * SpanEndSamples.Length);
            for (int i = 0; i <= n; i++) ts.Add(i / (double)n);
            if (len > 1e-6)
                foreach (double d in SpanEndSamples)
                    if (d < len / 4) { ts.Add(d / len); ts.Add(1 - d / len); }
            ts.Sort();
            for (int i = ts.Count - 1; i > 0; i--) if (ts[i] - ts[i - 1] < 1e-9) ts.RemoveAt(i);
            return ts;
        }

        /// <summary>
        /// CPU sway (design 2.5 option 2): perpendicular ground-plane offset of the sample at span fraction t,
        /// amp x min(wind, 1.5) / 1.5 x Droop(t) x (sin(w time + phi) + 0.3 sin(2.3 w time + phi2)), w 1.1-1.6 rad/s seeded.
        /// Zero, and flat, at both insulators (Droop, not sin(pi t), since 2026-11-08: a swaying wire still leaves the insulator straight) and with no wind; |offset| never exceeds 1.3 x amp x min(wind, 1.5) / 1.5 (below amp x min(wind, 1.5)).
        /// </summary>
        public static double Sway(double t, double timeSec, double wind, double amp, int seed)
        {
            if (t <= 0 || t >= 1 || wind <= 0 || amp <= 0) return 0;
            double w = 1.1 + 0.5 * U(seed, 2);
            double phi = 2 * Math.PI * U(seed, 3), phi2 = 2 * Math.PI * U(seed, 4);
            double wave = (Math.Sin(w * timeSec + phi) + 0.3 * Math.Sin(2.3 * w * timeSec + phi2)) / 1.3;
            return amp * Math.Min(wind, 1.5) / 1.5 * Droop(t) * wave * 1.3;
        }

        // ------------------------------------------------------------------ hanging-wire sway (owner 2026-11-16: "They're too stiff.")
        // Sweep and rationale: tools/pole_sway_sweep.py. Today's Sway moves one fixed shape by one scalar (0.12 cells whatever the
        // span), at one frequency, each strand on its own random clock. A hanging wire instead swings its sag about the chord like
        // a pendulum: at angle th the belly is d sin(th) to the side and d cos(th) below the chord (d = sag x Droop(t)), so it
        // also RISES toward the chord as it swings out; longer, slacker spans swing wider (d) and slower (w ~ 1/sqrt(sag)).

        /// <summary>Swing amplitude at a breezy wind (0.9), degrees; storm (2.2) is ~1.7x, calm (0.15) ~0.34x.</summary>
        public const double SwayDegBreezy = 22;
        /// <summary>Swing period of a 10-cell span at default sag (0.6 cells), game seconds.</summary>
        public const double SwayPeriodMid = 2.6;
        /// <summary>Phase lag of each strand behind the last (rad): neighbours move nearly, not exactly, in step.</summary>
        public const double SwayStrandLag = 0.15;

        /// <summary>The sag every wire of one span swings on (their mean): the wires swing as one, so the gap SpanStrands left between
        /// them at rest holds while they sway. Swinging on its own sag, each wire took its own period and amplitude and drifted out
        /// of step: two Futuristic wires 0.19 cell apart mid-span closed to 0.12, under one wire width and the 1.5 px gap, and drew
        /// as one broken line (look of 2026-12-15, "doubled at bottom of sag"; selftest_gss_span_raster.py).</summary>
        public static double SpanSwingSag(IList<double> sags)
        {
            if (sags == null || sags.Count == 0) return 0;
            double sum = 0;
            foreach (double v in sags) sum += v;
            return sum / sags.Count;
        }

        /// <summary>Swing amplitude (rad) for a wind speed (clamped 0..2.5) and the swayStrength setting.</summary>
        public static double SwayAngle(double wind, double strength)
        {
            double w = Math.Min(Math.Max(wind, 0), 2.5);
            if (w <= 0 || strength <= 0) return 0;
            return SwayDegBreezy * Math.PI / 180 * Math.Pow(w / 0.9, 0.6) * strength;
        }

        /// <summary>Pendulum angular frequency (rad / game second) for a strand of this mid-span sag (cells).</summary>
        public static double SwayOmega(double sag) => 2 * Math.PI / (SwayPeriodMid * Math.Sqrt(Math.Max(sag, 0.05) / 0.6));

        /// <summary>Map-wide gust envelope 0.6..1.0: a slow front drifting across the map (mx, mz = span midpoint).</summary>
        public static double Gust(double timeSec, double mx, double mz)
        {
            double u = 0.21 * timeSec - 0.015 * mx - 0.011 * mz;
            return 0.8 + 0.12 * Math.Sin(2 * Math.PI * u) + 0.08 * Math.Sin(2 * Math.PI * 1.7 * u + 1.3);
        }

        /// <summary>One strand's sway state for one frame (computed once per strand, then read per sample by SwayPose).</summary>
        public struct SwayStrandFrame
        {
            public WireSwayLook Look;
            public double Sag, SinTh, CosTh, RopeAmp, Amp, Lean, WaveArg;
            public bool Still;
            /// <summary>True when driven by Ignition's directional wind vector (bar wires_lean_with_ignition_wind).</summary>
            public bool Directional;
        }

        /// <summary>GSS 0.4.0 (bar wires_lean_with_ignition_wind): project a world wind vector (windVx, windVz) onto
        /// a span's ground normal n = (-dirZ, dirX). Positive leans toward +n, negative toward -n, zero in calm or
        /// along-span wind; rotating bearing 180 degrees negates the result exactly.</summary>
        public static double CrossSpanWind(double dirX, double dirZ, double windVx, double windVz)
        {
            double len = Math.Sqrt(dirX * dirX + dirZ * dirZ);
            if (len < 1e-9) return 0;
            double nx = -dirZ / len, nz = dirX / len;
            return nx * windVx + nz * windVz;
        }

        /// <summary>GSS 0.4.0 (bar wires_lean_with_ignition_wind): sway frame driven by Ignition's directional wind
        /// vector at the span (on vanilla's scale: AerialMath.FollowIgnitionWind). Wires swing as the native Gust at the
        /// wind's speed, lean in the cross-span component of the wind, reverse their lean when the bearing rotates 180
        /// degrees, and hang still in calm (isCalm or zero vector). Falls back to <see cref="SwayFrame"/> when
        /// Ignition is absent.</summary>
        public static SwayStrandFrame SwayFrameWithWindVector(
            WireSwayLook look, double timeSec,
            double dirX, double dirZ, double windVx, double windVz, bool isCalm,
            double strength, double sag, int seed, int si, double mx, double mz)
        {
            var f = new SwayStrandFrame { Look = look, Sag = sag, Directional = true };
            double speed = Math.Sqrt(windVx * windVx + windVz * windVz);
            if (isCalm || speed <= 1e-6 || strength <= 0 || sag <= 0) { f.Still = true; return f; }
            // the swing is the native Gust's at this wind speed (the look he picked, 2026-11-23); the wind across the span
            // sets the way and size of its lean, as the native Gust's lean on the same speed (regression of 2026-12-15:
            // the 0.4.0 form swung on the cross-span part alone and capped the swing at under half the lean, so a span
            // in Ignition's wind barely moved)
            double cross = CrossSpanWind(dirX, dirZ, windVx, windVz);
            double a0 = SwayAngle(speed, strength);
            if (a0 <= 0) { f.Still = true; return f; }
            double a = a0 * Gust(timeSec, mx, mz), w = SwayOmega(sag), ph = 2 * Math.PI * U(seed, 3) + si * SwayStrandLag;
            f.Lean = Math.Sign(cross) * 1.1 * a0 * Math.Min(Math.Abs(cross), 2.5) / 2.5;
            f.Amp = 0.7 * a;
            f.WaveArg = w * timeSec + ph;
            return f;
        }

        /// <summary>GSS 0.4.0 (T_IGNITION_SPARK_ROUTE_OFFLINE, supports live_wire_lights_fuel): route live-wire fuel
        /// ignition through Ignition's IgnitionLaw with cause "live wire" when Ignition is present, falling back to
        /// the 0.3.0 vanilla/FlowWorks route when Ignition is absent.</summary>
        public static bool RouteLiveWireIgnition(bool ignitionPresent, Func<string, bool> submitIgnitionLaw, Func<bool> fallbackRoute)
        {
            if (ignitionPresent) return submitIgnitionLaw != null && submitIgnitionLaw("live wire");
            return fallbackRoute != null && fallbackRoute();
        }

        public static SwayStrandFrame SwayFrame(WireSwayLook look, double timeSec, double wind, double strength, double sag, int seed, int si, double mx, double mz)
        {
            var f = new SwayStrandFrame { Look = look, Sag = sag };
            double a0 = SwayAngle(wind, strength);
            if (a0 <= 0 || sag <= 0) { f.Still = true; return f; }
            double a = a0 * Gust(timeSec, mx, mz), w = SwayOmega(sag), ph = 2 * Math.PI * U(seed, 3) + si * SwayStrandLag;
            double th = a * Math.Sin(w * timeSec + ph);
            f.SinTh = Math.Sin(th); f.CosTh = Math.Cos(th);
            if (look == WireSwayLook.Rope) f.RopeAmp = 0.325 * a * sag * Math.Sin(2.1 * w * timeSec + 1.7 * ph + 0.9);
            if (look == WireSwayLook.Gust) { f.Lean = 1.1 * a0 * Math.Min(Math.Max(wind, 0), 2.5) / 2.5; f.Amp = 0.7 * a; f.WaveArg = w * timeSec + ph; }
            return f;
        }

        /// <summary>
        /// The sample at span fraction t: <paramref name="lat"/> along the span's ground normal and <paramref name="rise"/> toward
        /// the chord (screen +z), both exactly 0 at t = 0 and t = 1 (the insulators) and with no wind. Pendulum: the sag swings as
        /// one hanging shape. Rope: plus an S-shaped second mode at twice the frequency, so the belly wanders. Gust: the swing
        /// travels along the span and the wire leans downwind with the wind, shivering about the lean. Directional Ignition wind
        /// always applies the signed cross-span lean.
        /// </summary>
        public static void SwayPose(in SwayStrandFrame f, double t, out double lat, out double rise)
        {
            lat = 0; rise = 0;
            if (f.Still || t <= 0 || t >= 1) return;
            double sp = Math.Sin(Math.PI * t), d = f.Sag * sp * sp;
            if (f.Look == WireSwayLook.Gust || f.Directional)
            {
                double th = f.Lean + f.Amp * Math.Sin(f.WaveArg - 2.2 * t);
                lat = d * Math.Sin(th); rise = d * (1 - Math.Cos(th));
                return;
            }
            lat = d * f.SinTh; rise = d * (1 - f.CosTh);
            if (f.Look == WireSwayLook.Rope) lat += f.RopeAmp * Math.Sin(2 * Math.PI * t) * sp;
        }

        // ------------------------------------------------------------------ the sway clock and a span's Ignition wind
        // RIMMANDRAKE_GIMME_SOME_SLACK_REGRESSION_HE_SAW_2026_12_15 (his walk, 2026-12-15: "The beautiful power line swaying
        // you used to have is stuttery too!"; the spans read thick and taut). Measured offline (SpanSwayFrameChecks): with
        // Ignition loaded the span took Ignition's raw sample, which Ignition renews every 15 ticks on its own scale (4x
        // vanilla's) through a gust and lull envelope of about 1 and 3 seconds, so the span jumped up to 0.66 cells between
        // two frames, snapped to rest on each lull's calm sample, and leaned so far in each gust that the lean cancelled the
        // sag (strands pulled straight and run together: taut and thick). The span now follows Ignition's wind on vanilla's
        // scale through a low-pass of SwayWindFollowSec, and the sway clock moves every drawn frame.

        /// <summary>Ignition's wind strength for vanilla wind 1 (Ignition's RM_WindLevels.VanillaFactor; IgnitionBridge
        /// reads Ignition's own value and falls back to this one).</summary>
        public const double IgnitionWindPerVanilla = 4.0;
        /// <summary>The time (game seconds) a span takes to follow 63% of a change in Ignition's wind. Danger it guards: a
        /// span that jumps when Ignition renews its sample (every 15 ticks, 0.25 s at speed 1). Evidence: at 1 s a step of
        /// Ignition's wind moves the span at most a few hundredths of a cell per frame at 60 fps (SpanSwayFrameChecks), and a
        /// forced calm still settles the span within its first second or two (bar wires_lean_with_ignition_wind reads it
        /// 400 ticks into the calm).</summary>
        public const double SwayWindFollowSec = 1.0;
        /// <summary>Below this followed wind (vanilla scale) the span hangs still: Ignition's own CalmThreshold (0.08) on
        /// vanilla's scale.</summary>
        public const double SwayCalmWind = 0.08 / IgnitionWindPerVanilla;
        /// <summary>The most the sway clock may stand from the game's tick clock before it is set to it (game seconds).
        /// Danger it guards: a clock that drifts or never returns after a load, a time jump or a long pause.</summary>
        public const double SwayClockMaxLagSec = 1.0;
        /// <summary>The share of the gap to the tick clock the sway clock closes each frame (keeps it on game time).</summary>
        public const double SwayClockPull = 0.05;

        /// <summary>One span's wind as its sway reads it from Ignition (bar wires_lean_with_ignition_wind): Ignition's
        /// wind on vanilla's scale, followed through <see cref="SwayWindFollowSec"/>.</summary>
        public struct SpanWind { public double Vx, Vz; public bool Calm, Seeded; }

        /// <summary>The sway clock (game seconds) for this drawn frame: it runs at the game's speed every frame
        /// (<paramref name="frameSec"/> real seconds times <paramref name="tickRate"/>, 0 while paused, so a paused game
        /// holds the pose), never backwards, and is pulled onto the tick clock (<paramref name="tickClockSec"/>, TicksGame /
        /// 60) so it keeps game time; more than <see cref="SwayClockMaxLagSec"/> away, or unset (NaN), it is set to it.</summary>
        public static double AdvanceSwayClock(double clock, double frameSec, double tickRate, double tickClockSec)
        {
            if (double.IsNaN(clock) || Math.Abs(clock - tickClockSec) > SwayClockMaxLagSec) return tickClockSec;
            double run = clock + Math.Max(0, frameSec) * Math.Max(0, tickRate);
            return Math.Max(clock, run + (tickClockSec - run) * SwayClockPull);
        }

        /// <summary>Follow Ignition's newest wind sample at the span: on vanilla's scale (divided by
        /// <paramref name="perVanilla"/>), a calm sample as no wind, closing the gap by 1 - exp(-dt / SwayWindFollowSec)
        /// over <paramref name="dtSec"/> game seconds (0 while paused). The first sample is taken whole. Calm when the
        /// followed wind is below <see cref="SwayCalmWind"/>.</summary>
        public static void FollowIgnitionWind(ref SpanWind w, double rawVx, double rawVz, bool rawCalm, double dtSec, double perVanilla = IgnitionWindPerVanilla)
        {
            double k = perVanilla > 0 ? perVanilla : IgnitionWindPerVanilla;
            double tx = rawCalm ? 0 : rawVx / k, tz = rawCalm ? 0 : rawVz / k;
            if (!w.Seeded) { w.Vx = tx; w.Vz = tz; w.Seeded = true; }
            else if (dtSec > 0)
            {
                double a = 1 - Math.Exp(-dtSec / SwayWindFollowSec);
                w.Vx += (tx - w.Vx) * a; w.Vz += (tz - w.Vz) * a;
            }
            w.Calm = Math.Sqrt(w.Vx * w.Vx + w.Vz * w.Vz) < SwayCalmWind;
        }

        /// <summary>One strand's sway frame from the span's Ignition wind.</summary>
        public static SwayStrandFrame IgnitionSpanFrame(in SpanWind w, WireSwayLook look, double timeSec, double dirX, double dirZ,
                                                        double strength, double sag, int seed, int si, double mx, double mz) =>
            SwayFrameWithWindVector(look, timeSec, dirX, dirZ, w.Vx, w.Vz, w.Calm, strength, sag, seed, si, mx, mz);

        // ------------------------------------------------------------------ link rules (design 2.2.5, 2.4)
        public static bool InRange(int ax, int az, int bx, int bz, double range)
        {
            long dx = ax - bx, dz = az - bz;
            return dx * dx + dz * dz <= range * range + 1e-9;
        }

        public static LinkVerdict CanLink(AnchorInfo a, AnchorInfo b, double range)
        {
            if (a.Id == b.Id) return LinkVerdict.Self;
            if (!b.IsAnchor || !a.IsAnchor) return LinkVerdict.NotAnchor;
            if (a.Kind != b.Kind) return LinkVerdict.WrongKind;
            if (a.Faction != b.Faction) return LinkVerdict.Foreign;
            if (a.Linked.Contains(b.Id) || b.Linked.Contains(a.Id)) return LinkVerdict.AlreadyLinked;
            if (a.Roofed || b.Roofed) return LinkVerdict.Roofed;
            if (!InRange(a.X, a.Z, b.X, b.Z, range)) return LinkVerdict.OutOfRange;
            if (a.Linked.Count >= a.MaxLinks) return LinkVerdict.FullA;
            if (b.Linked.Count >= b.MaxLinks) return LinkVerdict.FullB;
            return LinkVerdict.Ok;
        }

        /// <summary>What a "Link wire" click from <paramref name="a"/> onto <paramref name="b"/> does (owner, walk of 0.3.0
        /// station 48, 2026-12-01: "you can press Link Wire and click on the old severed pole and the line is restored. Period.").
        /// A new span where CanLink allows one (String). Where the two already hold a span and it is Cut
        /// (<paramref name="cutBetween"/>): that span goes back up (Restore). Its insulator is held already and its length was
        /// accepted when it was strung, so a full anchor and a shorter range setting do not refuse it; a roof over either anchor
        /// does (the re-string job's own rule). Anything else is refused with CanLink's verdict.</summary>
        public static LinkAct LinkClick(AnchorInfo a, AnchorInfo b, double range, bool cutBetween, out LinkVerdict verdict)
        {
            verdict = CanLink(a, b, range);
            if (verdict == LinkVerdict.Ok) return LinkAct.String;
            if (verdict != LinkVerdict.AlreadyLinked || !cutBetween) return LinkAct.Refuse;
            if (a.Roofed || b.Roofed) { verdict = LinkVerdict.Roofed; return LinkAct.Refuse; }
            verdict = LinkVerdict.Ok;
            return LinkAct.Restore;
        }

        /// <summary>An "Unlink wire" click from <paramref name="a"/> onto <paramref name="b"/> takes a span down exactly when the
        /// two hold one, up or cut (owner, station 48, 2026-12-01: "Unlink Wire then needs to be improved so that you can click
        /// on the old severed pole and the dangerous wires vanish"). Every other span of either anchor stays.</summary>
        public static bool UnlinkClick(AnchorInfo a, AnchorInfo b) =>
            a != null && b != null && a.Id != b.Id && a.IsAnchor && b.IsAnchor && (a.Linked.Contains(b.Id) || b.Linked.Contains(a.Id));

        // ------------------------------------------------------------------ broken wires of a dead partner (T_LONE_POLE_BROKEN_WIRES_OFFLINE)
        /// <summary>A fallen cord no span of <paramref name="a"/> can reach: its partner is dead (cutPartner -1, the way
        /// CompAerialAnchor.PostDeSpawn re-tags it), or it names a partner this anchor no longer holds a span to.</summary>
        public static bool IsOrphanCord(AnchorInfo a, CordInfo c) => c.Partner == -1 || !a.Linked.Contains(c.Partner);

        /// <summary>The indices of <paramref name="a"/>'s orphan cords (<see cref="IsOrphanCord"/>), in list order.</summary>
        public static List<int> OrphanCords(AnchorInfo a, IList<CordInfo> cords)
        {
            var r = new List<int>();
            for (int i = 0; i < cords.Count; i++) if (IsOrphanCord(a, cords[i])) r.Add(i);
            return r;
        }

        /// <summary>The Unlink buttons show on an anchor that holds a span, or that has a broken wire lying at it (owner, walk
        /// of 0.3.0 station 48, 2026-12-01: "Unlink button should remain even on a lone pole if it has broken wires hanging, so it
        /// can be used to undo them").</summary>
        public static bool ShowUnlink(AnchorInfo a, IList<CordInfo> cords) => a.Linked.Count > 0 || OrphanCords(a, cords).Count > 0;

        /// <summary>How near the straight line from the anchor to a broken wire's end a click must land to take that wire.
        /// [guess, not measured] the laid cord's slack loops wander about a cell off that line, plus half a cell from the
        /// clicked cell's centre. The exact targets stay the anchor itself and the cell where the wire's pole stood.</summary>
        public const float CordClickReach = 1.5f;

        /// <summary>An "Unlink wire" click from <paramref name="a"/> on cell (<paramref name="cx"/>, <paramref name="cz"/>) that
        /// is no anchor it holds a span to: the orphan cords it takes. On the anchor itself: every one. Elsewhere: each whose
        /// dead pole stood within one cell of the click, or whose lying wire (anchor to its end) passes within
        /// <see cref="CordClickReach"/> of it.</summary>
        public static List<int> UnlinkCordClick(AnchorInfo a, IList<CordInfo> cords, int cx, int cz)
        {
            List<int> orphans = OrphanCords(a, cords);
            if (cx == a.X && cz == a.Z) return orphans;
            float px = cx + 0.5f, pz = cz + 0.5f;
            return orphans.Where(i =>
            {
                CordInfo c = cords[i];
                if (Math.Max(Math.Abs(cx - c.TowardX), Math.Abs(cz - c.TowardZ)) <= 1) return true;
                return SegmentDistance(a.X + 0.5f, a.Z + 0.5f, c.AimX, c.AimZ, px, pz) <= CordClickReach;
            }).ToList();
        }

        /// <summary>The orphan cords at one end of a new or restored span that the link coils up. A link made by hand
        /// (the Link wire button) takes every broken wire of a dead partner at both ends: the crew stringing the new wire
        /// coils the dead line (the Conductor's reading of the owner's station 48 note, 2026-12-01; his own words on the
        /// rejoin rule: "Linking should have repaired the old lines."). An auto-link keeps its one-for-one rule
        /// (CompAerialAnchor.TryLink's exact-cell pickup, then RM_MapComponent_Aerial.TryAutoLink's closest orphan), so the
        /// Wire down alert still lists the losses a replacement did not take back.</summary>
        public static List<int> CordsTakenByLink(bool byHand, AnchorInfo end, IList<CordInfo> cords) =>
            byHand ? OrphanCords(end, cords) : new List<int>();

        private static float SegmentDistance(float ax, float az, float bx, float bz, float px, float pz)
        {
            float dx = bx - ax, dz = bz - az, len2 = dx * dx + dz * dz;
            float t = len2 <= 1e-6f ? 0f : Math.Max(0f, Math.Min(1f, ((px - ax) * dx + (pz - az) * dz) / len2));
            float ex = ax + t * dx - px, ez = az + t * dz - pz;
            return (float)Math.Sqrt(ex * ex + ez * ez);
        }

        /// <summary>Auto-link on build: the nearest anchor this one may link to, or -1. Ties break on the lower id.
        /// An anchor that is already wired to a neighbour at least as near as that pick links nothing more: anchors built
        /// together in a row each get linked BY their neighbour first, and the last one's nearest is then "already linked",
        /// so the pick used to fall through to the far anchor and draw a span through the middle pole (walk station 32).</summary>
        public static int AutoLinkPick(AnchorInfo self, IList<AnchorInfo> others, double range)
        {
            int best = -1;
            long bestD = long.MaxValue, linkedD = long.MaxValue;
            foreach (AnchorInfo o in others)
            {
                long dx = o.X - self.X, dz = o.Z - self.Z, d = dx * dx + dz * dz;
                if (o.Id != self.Id && (self.Linked.Contains(o.Id) || o.Linked.Contains(self.Id))) { if (d < linkedD) linkedD = d; continue; }
                if (CanLink(self, o, range) != LinkVerdict.Ok) continue;
                if (d < bestD || (d == bestD && o.Id < best)) { bestD = d; best = o.Id; }
            }
            return linkedD <= bestD ? -1 : best;
        }

        /// <summary>An exact orphan, or the uniquely closest orphan within one cell (diagonals included).</summary>
        internal static T ClosestOrphan<T>(IEnumerable<T> fallen, Func<T, int> distanceSquared) where T : class
        {
            T best = null;
            const int maxDistanceSquared = 2;
            int bestDistance = maxDistanceSquared + 1;
            foreach (T cord in fallen)
            {
                int distance = distanceSquared(cord);
                if (distance == 0) return cord;
                if (distance < bestDistance) { best = cord; bestDistance = distance; }
                else if (distance == bestDistance) best = null;
            }
            return best;
        }

        /// <summary>"Auto-link selected": Kruskal minimum spanning forest over the selection, edges within range,
        /// respecting maxLinks; anchors already linked count as joined (their links are kept, not re-added).</summary>
        public static List<(int, int)> MinimumSpanningLinks(IList<AnchorInfo> sel, double range)
        {
            var parent = new Dictionary<int, int>();
            var deg = new Dictionary<int, int>();
            foreach (AnchorInfo a in sel) { parent[a.Id] = a.Id; deg[a.Id] = a.Linked.Count; }
            int Find(int x) { while (parent[x] != x) { parent[x] = parent[parent[x]]; x = parent[x]; } return x; }
            foreach (AnchorInfo a in sel)
                foreach (int l in a.Linked)
                    if (parent.ContainsKey(l)) { int ra = Find(a.Id), rb = Find(l); if (ra != rb) parent[ra] = rb; }
            var edges = new List<(long d, AnchorInfo a, AnchorInfo b)>();
            for (int i = 0; i < sel.Count; i++)
                for (int j = i + 1; j < sel.Count; j++)
                {
                    AnchorInfo a = sel[i], b = sel[j];
                    if (a.Linked.Contains(b.Id) || b.Linked.Contains(a.Id)) continue;
                    if (a.Faction != b.Faction || a.Kind != b.Kind || a.Roofed || b.Roofed || !a.IsAnchor || !b.IsAnchor) continue;
                    if (!InRange(a.X, a.Z, b.X, b.Z, range)) continue;
                    long dx = a.X - b.X, dz = a.Z - b.Z;
                    edges.Add((dx * dx + dz * dz, a.Id < b.Id ? a : b, a.Id < b.Id ? b : a));
                }
            var result = new List<(int, int)>();
            foreach (var e in edges.OrderBy(e => e.d).ThenBy(e => e.a.Id).ThenBy(e => e.b.Id))
            {
                if (deg[e.a.Id] >= e.a.MaxLinks || deg[e.b.Id] >= e.b.MaxLinks) continue;
                int ra = Find(e.a.Id), rb = Find(e.b.Id);
                if (ra == rb) continue;
                parent[ra] = rb;
                deg[e.a.Id]++; deg[e.b.Id]++;
                result.Add((e.a.Id, e.b.Id));
            }
            return result;
        }

        /// <summary>A span is drawn, damaged and owned by the end with the lower thingIDNumber.</summary>
        public static bool Owns(int self, int other) => self < other;

        /// <summary>The drip-loop setting's default (AerialSettings.dripLoops): off since the owner's sitting of 2026-11-08 12:20 PM, "The top
        /// of power poles shows needless kinks in the wires where they connect too" (the drip loop at every insulator).</summary>
        public const bool DripLoopsDefault = false;

        /// <summary>Design 2.5 "each strand gets a short drip loop below the insulator" (unbuilt until the 2026-10-10 build-out;
        /// setting dripLoops, default ON 2026-10-15, OFF since 2026-11-08). The span curve as
        /// <see cref="SpanCurve"/>, plus within <paramref name="reach"/> cells of each end a dip of up to
        /// <paramref name="depth"/> cells (screen-down = hanging) shaped (1 - cos(2 pi d / reach)) / 2, so the wire leaves the insulator
        /// level, sags into a small loop and rises back to the span: a sine left a sharp peak on every insulator, and two spans meeting there drew a zigzag along the crossarm
        /// (blind judge, pass 1: "small wiggles on top of the crossarm"). Ends stay exactly A and B; the ends are sampled densely (12 per
        /// loop); beyond the loops the points are the plain curve's. depth or reach 0 returns SpanCurve unchanged.</summary>
        public static List<P2> SpanCurveDrip(P2 a, P2 b, double sagFactor, double depth, double reach, double step = 0.5)
        {
            double len = P2.Dist(a, b);
            if (!(depth > 0) || !(reach > 0) || len < 1e-6) return SpanCurve(a, b, sagFactor, step);
            reach = Math.Min(reach, len / 4);
            double sag = Math.Max(0, sagFactor) * len, tr = reach / len;
            var ts = new List<double>();
            const int loopN = 12;
            for (int k = 0; k < loopN; k++) ts.Add(tr * k / loopN);
            int n = Math.Max(2, (int)Math.Ceiling((1 - 2 * tr) * len / Math.Max(0.05, step)));
            for (int k = 0; k <= n; k++) ts.Add(tr + (1 - 2 * tr) * k / n);
            for (int k = loopN - 1; k >= 0; k--) ts.Add(1 - tr * k / loopN);
            var pts = new List<P2>(ts.Count);
            foreach (double t in ts)
            {
                P2 p = P2.Lerp(a, b, t);
                p.Z -= sag * Droop(t);
                double d = Math.Min(t, 1 - t) * len;
                if (d < reach) p.Z -= depth * 0.5 * (1 - Math.Cos(2 * Math.PI * d / reach));
                pts.Add(p);
            }
            pts[0] = a;
            pts[pts.Count - 1] = b;
            return pts;
        }

        /// <summary>Fraction along A->B of p's projection, clamped to [0, 1] (sway pinning for non-uniform samples).</summary>
        public static double ProjectT(P2 a, P2 b, P2 p)
        {
            double dx = b.X - a.X, dz = b.Z - a.Z, l2 = dx * dx + dz * dz;
            if (l2 < 1e-12) return 0;
            return Math.Max(0, Math.Min(1, ((p.X - a.X) * dx + (p.Z - a.Z) * dz) / l2));
        }

        // ------------------------------------------------------------------ the cast shadow of a span (owner review B24)
        /// <summary>
        /// The ground shadow of a sagging span (owner review 2026-10-04 B24: the old straight base-to-base line read as a
        /// faint wire on the ground). The wire stands at height h(t) = lerp(hA, hB, t) - sag x |AB| x Droop(t) above the
        /// straight ground line between the pole feet (Droop: sin^2(pi t) since 2026-11-08); its shadow falls offset by h(t) x (kx, kz) (a high afternoon sun,
        /// down and to the right like vanilla building shadows), so it is furthest from the line at the poles and swings in
        /// under the low middle of the sag. Ends: baseA + hA(kx,kz) and baseB + hB(kx,kz).
        /// </summary>
        public static List<P2> SpanShadow(P2 baseA, P2 baseB, double hA, double hB, double sagFactor, double kx = 0.10, double kz = -0.16, double step = 0.5)
        {
            double len = P2.Dist(baseA, baseB);
            int n = Math.Max(4, (int)Math.Ceiling(len / Math.Max(0.05, step)));
            var pts = new List<P2>(n + 1);
            for (int i = 0; i <= n; i++)
            {
                double t = i / (double)n;
                double h = Math.Max(0, hA + (hB - hA) * t - Math.Max(0, sagFactor) * len * Droop(t));
                P2 g = P2.Lerp(baseA, baseB, t);
                pts.Add(new P2(g.X + kx * h, g.Z + kz * h));
            }
            return pts;
        }

        // ------------------------------------------------------------------ a link that rejoins a cut span (GSS 0.3.0 fast add)
        /// <summary>RIMMANDRAKE_CLEAR_CUT_SPAN_WHEN_NEW_LINKS_REJOIN_ITS_ENDS (owner, walk of 0.3.0, 2026-12-01: "Linking should
        /// have repaired the old lines."). After a link, the Cut spans to take down: each Cut span whose two ends a path of Up
        /// spans now joins, inside the group of anchors the linked anchor reaches by Up spans. A Cut span with an end outside
        /// that group stays. <paramref name="spans"/>: each span as one or both of its ends store it (anchor, partner, state).
        /// -> the pairs (lower id first), each once, in id order. Switch off: none.</summary>
        public static List<(int A, int B)> CutSpansRejoined(IEnumerable<(int A, int B, SpanState State)> spans, int linked, bool on)
        {
            var gone = new List<(int A, int B)>();
            if (!on || spans == null) return gone;
            var all = spans.ToList();
            var upNext = new Dictionary<int, List<int>>();
            foreach ((int a, int b, SpanState st) in all)
            {
                if (!SpanCarriesPower(st)) continue;
                if (!upNext.TryGetValue(a, out List<int> la)) upNext[a] = la = new List<int>();
                if (!upNext.TryGetValue(b, out List<int> lb)) upNext[b] = lb = new List<int>();
                la.Add(b);
                lb.Add(a);
            }
            var reached = new HashSet<int> { linked };
            var queue = new Queue<int>();
            queue.Enqueue(linked);
            while (queue.Count > 0)
                if (upNext.TryGetValue(queue.Dequeue(), out List<int> next))
                    foreach (int n in next)
                        if (reached.Add(n)) queue.Enqueue(n);
            foreach ((int a, int b, SpanState st) in all)
            {
                if (st != SpanState.Cut || a == b || !reached.Contains(a) || !reached.Contains(b)) continue;
                var pair = (Math.Min(a, b), Math.Max(a, b));
                if (!gone.Contains(pair)) gone.Add(pair);
            }
            return gone.OrderBy(p => p.Item1).ThenBy(p => p.Item2).ToList();
        }

        // ------------------------------------------------------------------ the despawn gap (design 2.2)
        /// <summary>
        /// An anchor leaves the map. Vanilla rebuilds nets only around the leaving anchor's natural ring, so every
        /// former partner must be re-seeded or its side sits net-less. Killed (not dismantled): each UP span falls
        /// onto its survivor as a floor cord; a CUT span already lies at the survivor, so nothing new falls.
        /// Dismantled: the cable is coiled, nothing falls.
        /// </summary>
        public static RemovalPlan PlanRemoval(int id, bool killed, IList<(int, SpanState)> spans) => PlanRemoval(id, killed, spans, null);

        /// <summary>aboard: non-null while this anchor is being lifted onto a gravship (DeSpawn WillReplace inside
        /// GravshipUtility.GenerateGravship); it holds the anchors flying with it. A span to one of them is kept when
        /// <paramref name="keepAboard"/> (both ends land together, the comp objects survive the flight), else taken down and
        /// coiled. A span to a partner left on the ground SNAPS (owner 2026-11-24: "Yes, the wire should snap ship-to-ground. Of
        /// course it would."): an UP span's half falls at the ground anchor, as when a pole dies; a span already cut drops nothing new.</summary>
        public static RemovalPlan PlanRemoval(int id, bool killed, IList<(int, SpanState)> spans, ICollection<int> aboard, bool keepAboard = true)
        {
            var plan = new RemovalPlan();
            foreach ((int partner, SpanState st) in spans)
            {
                if (partner == id) continue;
                bool snapped = false;
                if (aboard != null && !killed)
                {
                    if (aboard.Contains(partner))
                    {
                        if (keepAboard) { if (!plan.Kept.Contains(partner)) plan.Kept.Add(partner); continue; }
                    }
                    else
                    {
                        if (!plan.Grounded.Contains(partner)) plan.Grounded.Add(partner);
                        snapped = SpanIsPhysicallyUp(st);
                    }
                }
                if (!plan.Reseed.Contains(partner)) plan.Reseed.Add(partner);
                if ((killed || snapped) && SpanIsPhysicallyUp(st)) plan.Fallen.Add(new FallenSpec { Survivor = partner, TowardDead = true });
            }
            return plan;
        }

        /// <summary>The take-off's reading of a removal plan: the ground anchors whose UP span to the leaving anchor snaps
        /// because the ship takes off. Empty outside a launch (aboard null) and for a kill during the launch (those spans fall
        /// as any kill). The take-off (CompAerialAnchor.PostDeSpawn: stumps and message) and the dialog (LaunchWarning) both read
        /// this, so the warning names exactly what the take-off snaps.</summary>
        public static List<int> SnappedAtLaunch(RemovalPlan plan, ICollection<int> aboard, bool killed) =>
            aboard == null || killed ? new List<int>() : plan.Fallen.Select(f => f.Survivor).Distinct().ToList();

        /// <summary>GSS 0.3.0 (bars launch_names_wires_that_snap, launch_warning_forgets_unlinked_wire, launch_warning_switch_off):
        /// what the launch confirm dialog names. Each aboard anchor is planned exactly as the take-off plans it (PlanRemoval with
        /// the anchors aboard, not killed); every ground anchor that SnappedAtLaunch reads is named once, by id order, with its cell.
        /// A cut span, a span with both ends aboard and a span with both ends on the ground are never named. warn off: nothing is
        /// named (the take-off is unchanged: it never reads warn).</summary>
        public static List<LaunchSnap> LaunchWarning(IList<LaunchAnchor> anchors, bool keepAboard, bool warn)
        {
            var named = new List<LaunchSnap>();
            if (!warn || anchors == null) return named;
            var aboard = new HashSet<int>(anchors.Where(a => a.Aboard).Select(a => a.Id));
            var byId = new Dictionary<int, LaunchAnchor>();
            foreach (LaunchAnchor a in anchors) if (!byId.ContainsKey(a.Id)) byId[a.Id] = a;
            foreach (LaunchAnchor ship in anchors.Where(a => a.Aboard).OrderBy(a => a.Id))
            {
                RemovalPlan plan = PlanRemoval(ship.Id, false, ship.Spans, aboard, keepAboard);
                foreach (int g in SnappedAtLaunch(plan, aboard, false))
                {
                    if (named.Any(n => n.Ground == g)) continue;
                    bool known = byId.TryGetValue(g, out LaunchAnchor ga);
                    named.Add(new LaunchSnap { Ground = g, Aboard = ship.Id, X = known ? ga.X : -1, Z = known ? ga.Z : -1 });
                }
            }
            return named.OrderBy(n => n.Ground).ToList();
        }

        /// <summary>One line of the dialog's list: the anchor's label and its map cell.</summary>
        public static string LaunchSnapLine(string label, int x, int z) => $"{label} at ({x}, {z})";

        /// <summary>Link, unlink, cut, re-string: both ends are re-seeded.</summary>
        public static List<int> ReseedOnLinkChange(int a, int b) => a == b ? new List<int> { a } : new List<int> { a, b };

        /// <summary>The 250-tick watchdog: an UP or Unlinking span whose ends are not on one shared non-null net is repaired
        /// (re-seed both). A cut or planned span is SUPPOSED to split its nets.</summary>
        public static List<int> WatchdogRepairs(IList<SpanNetRead> reads)
        {
            var r = new List<int>();
            foreach (SpanNetRead s in reads)
                if (SpanCarriesPower(s.State) && (s.NetA < 0 || s.NetB < 0 || s.NetA != s.NetB)) r.Add(s.Span);
            return r;
        }

        // ------------------------------------------------------------------ 0.4.0 wire-work colonist jobs (pure state machine)
        /// <summary>True when a span is physically strung and bridges its two anchors' power nets (Up or pending Unlink;
        /// never Planned or Cut).</summary>
        public static bool SpanCarriesPower(SpanState state) => state == SpanState.Up || state == SpanState.Unlinking;

        /// <summary>True when the wire hangs in the air between its two poles.</summary>
        public static bool SpanIsPhysicallyUp(SpanState state) => state == SpanState.Up || state == SpanState.Unlinking;

        /// <summary>True when the span has a pending colonist wire order (Planned link or pending Unlink).</summary>
        public static bool SpanHasPendingOrder(SpanState state) => state == SpanState.Planned || state == SpanState.Unlinking;

        public static WireOrderKind PendingOrderOf(SpanState state) =>
            state == SpanState.Planned ? WireOrderKind.Link : state == SpanState.Unlinking ? WireOrderKind.Unlink : WireOrderKind.None;

        /// <summary>Resulting span state when the player (or build auto-link) links two anchors. Null = no state transition
        /// (already Up/Planned, or Cut routed to re-string job when wireWorkIsJob is on).</summary>
        public static SpanState? OrderLink(bool hasExisting, SpanState existing, bool wireWorkIsJob, bool isAutoLinkBuild)
        {
            if (!hasExisting) return (wireWorkIsJob && !isAutoLinkBuild) ? SpanState.Planned : SpanState.Up;
            if (existing == SpanState.Unlinking) return SpanState.Up;   // re-linking cancels a pending unlink
            if (existing == SpanState.Cut) return (wireWorkIsJob && !isAutoLinkBuild) ? (SpanState?)null : SpanState.Up;
            return null;
        }

        /// <summary>Completing a planned link job brings a Planned span Up.</summary>
        public static SpanState? CompleteLink(SpanState current) => current == SpanState.Planned ? SpanState.Up : (SpanState?)null;

        /// <summary>Cancelling a planned link removes it cleanly; other states stay unchanged.</summary>
        public static (bool remove, SpanState? next) CancelLink(SpanState current) =>
            current == SpanState.Planned ? (true, (SpanState?)null) : (false, current);

        /// <summary>Ordering a span down immediately cancels a planned wire or clears a cut wire. With wire jobs off,
        /// removal is immediate. Otherwise an intact wire stays up and carries power until the job finishes.</summary>
        public static (bool remove, SpanState? next) OrderUnlink(SpanState current, bool wireWorkIsJob)
        {
            if (!wireWorkIsJob || !SpanIsPhysicallyUp(current)) return (true, null);
            return (false, SpanState.Unlinking);
        }

        /// <summary>Completing an unlink job removes only an Unlinking span.</summary>
        public static bool CompleteUnlink(SpanState current) => current == SpanState.Unlinking;

        /// <summary>Cancelling a pending unlink restores normal Up state without ever dropping power.</summary>
        public static SpanState? CancelUnlink(SpanState current) => current == SpanState.Unlinking ? SpanState.Up : (SpanState?)null;

        /// <summary>Ticks for a constructor to string or take down a wire of length <paramref name="spanCells"/>: about as long
        /// as laying conduit along the same span (35 ticks/cell at speed 1.0), scaled by construction speed, floor 30 ticks.</summary>
        public static int WireWorkTicks(double spanCells, double constructionSpeed)
        {
            double len = Math.Max(1.0, spanCells);
            double spd = Math.Max(0.1, constructionSpeed);
            return Math.Max(30, (int)Math.Round(len * 35.0 / spd));
        }

        /// <summary>How far below the measured insulator tip (cells) a pole wire seats onto the ceramic tie groove/neck
        /// so horizontal, diagonal, and vertical ribbons never float or poke above the insulator cap.</summary>
        public const double InsulatorSeatDrop = 0.12;

        /// <summary>Ribbon width fraction right at an insulator tie point, ramping to full width over <see cref="SpanEndTaperCells"/>.</summary>
        public const double SpanEndWidthFrac = 0.35;
        public const double SpanEndTaperCells = 0.10;

        /// <summary>Seats a measured pole insulator tip down onto the insulator's ceramic tie groove.</summary>
        public static P2 SeatOnInsulator(P2 tip) => new P2(tip.X, tip.Z - InsulatorSeatDrop);

        /// <summary>Per-look insulator tie-groove seating: Scrapper's taller green glass insulator (index 0) carries its
        /// wire-tie wrap ~0.20 cells below the glass cap tip rather than 0.12.</summary>
        public static P2 SeatOnInsulator(P2 tip, string look, int index)
        {
            double extra = (look == "Scrapper" && index == 0) ? 0.08 : 0.0;
            return new P2(tip.X, tip.Z - InsulatorSeatDrop - extra);
        }

        /// <summary>Ribbon half-width at distance <paramref name="distFromEnd"/> cells from a pole insulator:
        /// tapers neatly onto the insulator cap so no flat square corner sticks out past the ceramic.</summary>
        public static double SpanHalfWidth(double width, double distFromEnd)
        {
            double half = width * 0.5;
            if (distFromEnd >= SpanEndTaperCells) return half;
            double t = Math.Max(0.0, distFromEnd / SpanEndTaperCells);
            return half * (SpanEndWidthFrac + (1.0 - SpanEndWidthFrac) * t);
        }

        /// <summary>One strand of a span: its two end points (seated on the insulators) and its own sag multiplier.</summary>
        public struct SpanStrand { public P2 A, B; public int InsA, InsB; public double SagMul; }

        // ------------------------------------------------------------------ the overhead cable's texture (look of 2026-12-15)
        /// <summary>How far (cells) each edge of an overhead cable is softened either side of where it stood: the edge's alpha ramps over
        /// twice this, two pixels at the close look (34.2 px per cell). A ribbon a few pixels wide drawn with a hard edge steps in pixel
        /// staircases along a sagging span (look of 2026-12-15: "the wire's top and bottom edges step in coarse pixel staircases"). A
        /// one-pixel ramp (0.015) still read as stair-steps where the span runs flattest into its insulator and down each fallen
        /// wire's hang (live look of the fix, Steve3 2026-12-15, 3 of 3 passes; the wire's ink per column measured even, 3-4 px).
        /// The dashes reading of selftest_gss_span_raster.py guards the thin wire at play zoom.</summary>
        public const double CableFeatherCells = 0.03;

        /// <summary>The softened rows either side, as a share of the strand art's height, for a cable of drawn core <paramref name="width"/>.</summary>
        public static double CableFeatherShare(double width) =>
            width > 1e-6 ? Math.Max(0, Math.Min(CableFeatherCells, (width - CableSolidCore) / 2)) / width : 0;

        /// <summary>The middle of a cable (cells) that no softening reaches, so a thin wire keeps its strength at play zoom: the
        /// 0.0665-cell Futuristic wire with a 0.02 or 0.03 ramp peaked under half alpha there and broke into dashes, with 0.015 it
        /// held; the 0.095 wires held with 0.03 (selftest_gss_span_raster.py, 2026-12-15).</summary>
        public const double CableSolidCore = 0.036;

        /// <summary>How much wider than the cable's core width its ribbon is drawn to hold the softened rows (the core keeps its width):
        /// the remade texture's height over the source's.</summary>
        public static double CableDrawScaleFor(int h, int h2) => h > 0 ? h2 / (double)h : 1;

        /// <summary>The Futuristic cable's pale steel at full light (RGB 0..1), from the Futuristic mast art's highlights (its mean is a
        /// neutral 118,119,120, its 80th percentile 173): the cable read "a saturated teal, another colour from the pale steel masts".</summary>
        public static readonly double[] PaleSteel = { 0.75, 0.765, 0.79 };

        /// <summary>The share of <see cref="PaleSteel"/> the cable's darkest texel keeps: no dark outline (the old cable's black edge rows
        /// made it read "a pale line with dark edges", as wide as the others).</summary>
        public const double PaleSteelFloor = 0.72;

        /// <summary>
        /// The overhead cable's texels from its source strand texture (RGBA rows, <paramref name="w"/> x <paramref name="h"/>, the cable's
        /// width across the rows): <paramref name="featherShare"/> x h transparent rows (<see cref="CableFeatherShare"/>) are added either
        /// side, and each column's alpha is box-filtered over 2 x that many rows, so each edge ramps linearly across where it stood (the 50% line stays on the old edge,
        /// the cable keeps its width). Colour is the nearest opaque source row's. <paramref name="steel"/> recolours by the source's
        /// luminance into <see cref="PaleSteel"/>, never under <see cref="PaleSteelFloor"/> of it.
        /// </summary>
        public static byte[] CableTexels(byte[] rgba, int w, int h, bool steel, double featherShare, out int h2)
        {
            int r = Math.Max(1, (int)Math.Round(featherShare * h));
            h2 = h + 2 * r;
            var o = new byte[w * h2 * 4];
            double lmax = 1;
            if (steel)
                for (int i = 0; i + 3 < rgba.Length; i += 4)
                    if (rgba[i + 3] > 128) lmax = Math.Max(lmax, 0.299 * rgba[i] + 0.587 * rgba[i + 1] + 0.114 * rgba[i + 2]);
            for (int x = 0; x < w; x++)
            {
                int first = -1, last = -1;
                for (int y = 0; y < h; y++)
                    if (rgba[(y * w + x) * 4 + 3] > 0) { if (first < 0) first = y; last = y; }
                for (int y2 = 0; y2 < h2; y2++)
                {
                    int yo = y2 - r;
                    double sum = 0;
                    for (int k = yo - r; k <= yo + r; k++)
                        if (k >= 0 && k < h) sum += rgba[(k * w + x) * 4 + 3];
                    double a = sum / (2 * r + 1);
                    int src = first < 0 ? Math.Max(0, Math.Min(h - 1, yo)) : Math.Max(first, Math.Min(last, yo));
                    int si = (src * w + x) * 4, di = (y2 * w + x) * 4;
                    if (steel)
                    {
                        double l = (0.299 * rgba[si] + 0.587 * rgba[si + 1] + 0.114 * rgba[si + 2]) / lmax;
                        double k = PaleSteelFloor + (1 - PaleSteelFloor) * Math.Min(1, l);
                        for (int c = 0; c < 3; c++) o[di + c] = (byte)Math.Round(255 * PaleSteel[c] * k);
                    }
                    else
                        for (int c = 0; c < 3; c++) o[di + c] = rgba[si + c];
                    o[di + 3] = (byte)Math.Round(a);
                }
            }
            return o;
        }

        /// <summary>The strand art a look's overhead cable is made from when the look has no SpanWire of its own (path under the mod's
        /// Textures/RimMandrake/GimmeSomeSlack/): black rubber for the Industrial and Modern lines.</summary>
        public static string SpanCableRel(string look)
        {
            switch (look)
            {
                case "Futuristic": return "Styles/Cybertek/Strand";
                case "Scrapper": return "Strand_Jawa";
                default: return "Styles/StarWars/Strand_BlackRubber";
            }
        }

        /// <summary>The look whose overhead cable is recoloured to <see cref="PaleSteel"/>.</summary>
        public static bool CableIsSteel(string look) => look == "Futuristic";

        // ------------------------------------------------------------------ the cut end's tip (look of 2026-12-15)
        /// <summary>The live cut end's frayed-tip decal an overhead cable of <paramref name="look"/> ends in (path under the mod's
        /// Textures/RimMandrake/GimmeSomeSlack/): the look's own cable family, never the floor cords' (Modern's black line drew the orange
        /// extension cord's end).</summary>
        public static string FrayTexFor(string look) => FrayTexFor(look, true);

        /// <summary>The cut end's frayed-tip decal of <paramref name="look"/>'s cable family, the live end's (copper strands lit) or the dead
        /// end's (dark strands): a dead end drawn with the floor cord's decal at the floor cord's size read as "cut wire ends tipped with
        /// orange blobs" (fresh judge of the fix, 2026-12-15, look 4, 3 of 3).</summary>
        public static string FrayTexFor(string look, bool live)
        {
            string end = live ? "EndFrayed_Live" : "EndFrayed_Dead";
            switch (look)
            {
                case "Futuristic": return "Styles/Cybertek/" + end;
                case "Industrial":
                case "Modern": return "Styles/StarWars/" + end;
                default: return end;
            }
        }

        /// <summary>The share of the decal's height its opaque band takes inside the drawn crop (u from CordBuilder.FrayU0; every row a
        /// column of the crop holds, alpha over 128), measured from each <see cref="FrayTexFor"/> PNG (selftest_gss_span_raster.py re-reads it).</summary>
        public static double FrayBandFrac(string look) => FrayBandFrac(look, true);

        /// <summary>The band share of <see cref="FrayTexFor(string, bool)"/>'s PNG, live or dead (selftest_gss_span_raster.py re-reads each).</summary>
        public static double FrayBandFrac(string look, bool live)
        {
            switch (look)
            {
                case "Futuristic": return 0.266;
                case "Industrial":
                case "Modern": return 0.3125;
                default: return live ? 0.453 : 0.344;
            }
        }

        /// <summary>The cut end's decal height (cells, across the wire) so its band is no wider than the fallen wire of
        /// <paramref name="fallenWidth"/>: the floor cord's size (0.39) drew it "about twice as wide as the thin black wire ... a pasted-on tip".</summary>
        public static double FrayTipHeight(double fallenWidth, string look) => fallenWidth / FrayBandFrac(look);

        /// <summary>The live or dead cut end's decal height (cells) so its band is no wider than the fallen wire.</summary>
        public static double FrayTipHeight(double fallenWidth, string look, bool live) => fallenWidth / FrayBandFrac(look, live);

        /// <summary>The drawn width (cells) of a span wire when the caller names none (AerialMaterials.WireWidth).</summary>
        public const double DefaultWireWidth = 0.095;

        /// <summary>The play zoom's pixels per cell (camera root size 24 shows 48 cells on a 920-pixel-high window).</summary>
        public const double PlayZoomPxPerCell = 920 / 48.0;

        /// <summary>The clear gap (cells) kept between two wires of one span, beside their own widths: 1.5 pixels at the play
        /// zoom. Two wires under about a pixel apart rasterise into one line whose gap opens and shuts from column to column,
        /// read as pale dashes that blink between sway frames (look of 2026-12-15, 3 of 3 judges on Scrapper, Industrial and
        /// Futuristic spans; selftest_gss_span_raster.py reads it). 1.5 pixels leaves at least one clear pixel row
        /// everywhere.</summary>
        public const double MinStrandGap = 1.5 / PlayZoomPxPerCell;

        /// <summary>An insulator's body as the strand layout avoids it, about its seated tie point (cells): half its width,
        /// how far its body runs under the seat and how far its cap stands over it: the seat is 0.12 under the measured tip,
        /// and a wire passing above keeps <see cref="MinStrandGap"/> clear of the tip. With 0.02 clear, the Futuristic wire from
        /// the tall centre insulator lay 0.3 px over the side insulator's cap at play zoom and read as drawn on it (live look of
        /// the fix, Steve3 2026-12-15; selftest_gss_span_raster.py clearance).</summary>
        public const double InsulatorHalfWidth = 0.09, InsulatorBodyBelow = 0.18, InsulatorCapAbove = 0.12 + MinStrandGap;

        /// <summary>Does a wire of <paramref name="width"/> leaving seated insulator <paramref name="i"/> along the unit
        /// screen direction (<paramref name="dx"/>, <paramref name="dz"/>) pass over another insulator of the same crossarm?
        /// It is read along the straight line for 2 cells from the edge of its own insulator: a span's ends are flat
        /// (<see cref="Droop"/> has zero slope there). A crossarm drawn along the span's line puts the other insulators in a
        /// far insulator's path (look of 2026-12-15: "a flat bar laid along the crossarm over the other insulators").</summary>
        public static bool CrossesFitting(IList<P2> ins, int i, double dx, double dz, double width)
        {
            double hw = width * 0.5;
            P2 o = ins[i];
            for (double t = InsulatorHalfWidth + hw; t <= 2.0; t += 0.01)
            {
                double x = o.X + dx * t, z = o.Z + dz * t;
                for (int j = 0; j < ins.Count; j++)
                {
                    if (j == i) continue;
                    P2 q = ins[j];
                    if (Math.Abs(x - q.X) < InsulatorHalfWidth + hw && z > q.Z - InsulatorBodyBelow - hw && z < q.Z + InsulatorCapAbove + hw)
                        return true;
                }
            }
            return false;
        }

        /// <summary>The insulators of one crossarm (seated offsets, left to right) that a span leaving along (<paramref name="dx"/>,
        /// <paramref name="dz"/>) may tie to: those whose wire passes over no other insulator (<see cref="CrossesFitting"/>), in
        /// order of their offset across the span (the left normal of the A-to-B direction <paramref name="nx"/>, <paramref name="nz"/>,
        /// highest first), so the two ends of a span pair their wires without crossing. A one-insulator anchor always has its own.</summary>
        public static List<int> ReachableInsulators(IList<P2> ins, double dx, double dz, double nx, double nz, double width)
        {
            var r = new List<int>();
            for (int i = 0; i < ins.Count; i++)
                if (ins.Count == 1 || !CrossesFitting(ins, i, dx, dz, width)) r.Add(i);
            if (r.Count == 0 && ins.Count > 0) r.Add(InsulatorIndex(0, 1, ins.Count));
            r.Sort((a, b) =>
            {
                int c = (ins[b].X * nx + ins[b].Z * nz).CompareTo(ins[a].X * nx + ins[a].Z * nz);
                return c != 0 ? c : a.CompareTo(b);
            });
            return r;
        }

        /// <summary>
        /// The strands of a span (owner review 2026-10-04 B23): one wire per insulator, each ending EXACTLY at an insulator
        /// tip on each pole (<paramref name="baseA"/> + insA[i], seated tips measured from the art: x across the crossarm,
        /// z = height), capped by <paramref name="maxStrands"/> (the "wires per span" setting). Since the look of 2026-12-15 a
        /// wire ties only to an insulator it can leave without passing over another (<see cref="ReachableInsulators"/>), and
        /// two wires closer than <see cref="MinStrandGap"/> beside their <paramref name="width"/> at either end are one: on a
        /// span along its crossarm (east-west across the art) the far insulators' wires ran over the near fittings and the
        /// level ones fused mid-span into a thick band with dashes (31 defects, 3 judges). A span across its crossarm keeps one
        /// wire per insulator. Fewer insulators at one end (a wall bracket has one) take <see cref="InsulatorIndex"/>'s spread.
        /// Seeded sag only.
        /// </summary>
        public static List<SpanStrand> SpanStrands(P2 baseA, IList<P2> insA, P2 baseB, IList<P2> insB, int seed, int maxStrands, double width = DefaultWireWidth)
        {
            double len = P2.Dist(baseA, baseB);
            double dx = len > 1e-9 ? (baseB.X - baseA.X) / len : 1, dz = len > 1e-9 ? (baseB.Z - baseA.Z) / len : 0;
            double nx = -dz, nz = dx;
            List<int> ra = insA.Count > 0 ? ReachableInsulators(insA, dx, dz, nx, nz, width) : new List<int> { 0 };
            List<int> rb = insB.Count > 0 ? ReachableInsulators(insB, -dx, -dz, nx, nz, width) : new List<int> { 0 };
            int count = StrandCount(ra.Count, rb.Count, maxStrands);
            Func<IList<P2>, int, P2> at = (ins, k) => ins.Count > 0 ? ins[k] : new P2(0, 0);
            double need = width + MinStrandGap;
            var picks = new List<(int a, int b)>();
            for (int i = 0; i < count; i++)
            {
                int ia = ra[InsulatorIndex(i, count, ra.Count)], ib = rb[InsulatorIndex(i, count, rb.Count)];
                bool clear = true;
                foreach (var (pa, pb) in picks)
                {
                    double sepA = Math.Abs((at(insA, ia).X - at(insA, pa).X) * nx + (at(insA, ia).Z - at(insA, pa).Z) * nz);
                    double sepB = Math.Abs((at(insB, ib).X - at(insB, pb).X) * nx + (at(insB, ib).Z - at(insB, pb).Z) * nz);
                    if (sepA < need || sepB < need) { clear = false; break; }
                }
                if (clear) picks.Add((ia, ib));
            }
            count = picks.Count;
            var list = new List<SpanStrand>(count);
            var avgZ = new double[count];
            for (int i = 0; i < count; i++)
            {
                int ia = picks[i].a, ib = picks[i].b;
                P2 oa = at(insA, ia), ob = at(insB, ib);
                avgZ[i] = 0.5 * (oa.Z + ob.Z);
                list.Add(new SpanStrand
                {
                    A = new P2(baseA.X + oa.X, baseA.Z + oa.Z), B = new P2(baseB.X + ob.X, baseB.Z + ob.Z),
                    InsA = ia, InsB = ib, SagMul = 0.9 + 0.25 * U(seed, 10 + i)
                });
            }
            if (count > 1)
            {
                // Stratify SagMul inside [0.90, 1.15] ordered from highest insulator (smallest sag) to lowest (largest sag)
                // so multi-wire horizontal spans stay cleanly separated instead of crossing or fusing into two-becoming-three.
                var order = new int[count];
                for (int i = 0; i < count; i++) order[i] = i;
                Array.Sort(order, (a, b) =>
                {
                    int cmp = avgZ[b].CompareTo(avgZ[a]);
                    return cmp != 0 ? cmp : a.CompareTo(b);
                });
                double band = 0.25 / count;
                for (int rank = 0; rank < count; rank++)
                {
                    int idx = order[rank];
                    SpanStrand s = list[idx];
                    s.SagMul = 0.90 + rank * band + 0.75 * band * U(seed, 10 + idx);
                    list[idx] = s;
                }
            }
            return list;
        }

        /// <summary>The drawn centre lines of a span's strands (the curves SpanMesh ribbons): each strand's droop, a
        /// horizontal multi-wire span sharing the inner domain between the innermost insulators (<see cref="SpanStrandCurve"/>),
        /// or the drip-loop curve when <paramref name="drips"/>.</summary>
        public static List<List<P2>> SpanStrandCurves(List<SpanStrand> ends, P2 baseA, P2 baseB, double sagK, bool drips, double dripDepth, double dripReach)
        {
            double innerA = double.NegativeInfinity, innerB = double.PositiveInfinity;
            if (ends.Count > 1)
            {
                bool leftToRight = baseB.X >= baseA.X;
                foreach (SpanStrand s in ends)
                {
                    double lo = leftToRight ? s.A.X : s.B.X;
                    double hi = leftToRight ? s.B.X : s.A.X;
                    if (lo > innerA) innerA = lo;
                    if (hi < innerB) innerB = hi;
                }
            }
            var r = new List<List<P2>>(ends.Count);
            foreach (SpanStrand s in ends)
                r.Add(drips
                    ? SpanCurveDrip(s.A, s.B, sagK * s.SagMul, dripDepth, dripReach)
                    : (ends.Count > 1 ? SpanStrandCurve(s.A, s.B, sagK * s.SagMul, innerA, innerB) : SpanCurve(s.A, s.B, sagK * s.SagMul)));
            return r;
        }

        /// <summary>How many wires a span between anchors with <paramref name="insA"/> and <paramref name="insB"/> insulators
        /// carries: one per insulator, capped by the fewer end and the "wires per span" setting; never less than one.</summary>
        public static int StrandCount(int insA, int insB, int maxStrands) =>
            Math.Max(1, Math.Min(Math.Min(Math.Max(1, insA), Math.Max(1, insB)), Math.Max(1, maxStrands)));

        /// <summary>Which of <paramref name="insulators"/> (left to right on the crossarm) strand <paramref name="strand"/> of
        /// <paramref name="count"/> leaves from: one strand takes the middle, two take the outer pair, three take one
        /// each; never out of range, and distinct strands take distinct insulators when there are enough.</summary>
        public static int InsulatorIndex(int strand, int count, int insulators)
        {
            if (insulators <= 1 || count <= 0) return 0;
            if (count == 1) return insulators / 2;
            int i = (int)Math.Round(strand * (insulators - 1) / (double)(count - 1));
            return Math.Max(0, Math.Min(insulators - 1, i));
        }

        // ------------------------------------------------------------------ the wall bracket (owner round 2, 2026-10-04)
        /// <summary>How far the bracket art's wall-side extreme reaches past the wall's outer face INTO the wall (cells), per face
        /// (round 4, owner 2026-10-04: plates "should look mounted ON the wall"; "do they extend OUT of the wall? If so, it's not
        /// right"; the north-face bracket "really should be barely visible at all", like the vanilla wall torch). The wall face
        /// model is Core.WallMount (measured from his station-9 shot):
        ///   rot North: on the wall's visible SOUTH face: the whole plate inside the face band (at least its own depth, min 0.12)
        ///   rot East/West: on a side face seen edge-on: the whole plate inside the wall's edge bevel (same rule, max 0.18)
        ///   rot South: on the hidden NORTH face: the art is cut under its insulator; the cut line sits just under the wall's top
        ///              edge, so only the insulator shows over the wall, the way a wall torch's flame does.</summary>
        public static double BracketInset(int rot, double plateDepth)
        {
            switch (rot & 3)
            {
                case 2: return NorthFaceCutInset;
                case 0: return Math.Min(Math.Max(0.12, plateDepth + 0.02), RimMandrake.GimmeSomeSlack.Core.WallMount.SouthBand - 0.02);
                default: return Math.Min(Math.Max(0.12, plateDepth + 0.01), RimMandrake.GimmeSomeSlack.Core.WallMount.SideBevel);
            }
        }

        /// <summary>rot South: how far under the wall's top edge the cut line of the insulator-only art sits (cells).</summary>
        public const double NorthFaceCutInset = 0.03;

        /// <summary>Unit normal from the bracket's cell toward its wall. rot = RimWorld Rot4.AsInt (0 N, 1 E, 2 S, 3 W): a
        /// wall-attached bracket's rotation points AT its wall (vanilla Placeworker_AttachedToWall).</summary>
        public static P2 WallNormal(int rot)
        {
            switch (rot & 3)
            {
                case 0: return new P2(0, 1);
                case 1: return new P2(1, 0);
                case 2: return new P2(0, -1);
                default: return new P2(-1, 0);
            }
        }

        public static double Dot(P2 a, P2 b) => a.X * b.X + a.Z * b.Z;

        /// <summary>The bracket graphic's draw offset from its cell centre: along the wall normal only, so the plate's
        /// wall-side extreme (<paramref name="plateEdge"/>, cells from the graphic centre toward the wall, measured from the
        /// art) lands <see cref="BracketInset"/> past the wall's outer face (which is 0.5 from the cell centre). The arm
        /// and insulator then stand over the bracket's own cell, out from the wall.</summary>
        public static P2 BracketDrawOffset(int rot, double plateEdge, double plateDepth)
        {
            P2 n = WallNormal(rot);
            double d = 0.5 + BracketInset(rot, plateDepth) - plateEdge;
            return new P2(n.X * d, n.Z * d);
        }

        /// <summary>Does the art lean OUT from the wall: its insulator (offset from the graphic centre) lies on the side away
        /// from the wall? (Scrapper/Futuristic "south" renders came back plate-up: insulator toward the wall.)</summary>
        public static bool BracketLeansOut(int rot, P2 insulator) => Dot(insulator, WallNormal(rot)) < -0.02;

        // ------------------------------------------------------------------ a fallen / cut wire (design 2.6, owner review B11/B21)
        /// <summary>
        /// A cut or orphaned wire as ONE continuous cable (owner review 2026-10-04 B21: never a hanging drop joined to a
        /// separate floor cord): it leaves the insulator at <paramref name="top"/> (screen z fakes height), hangs nearly straight
        /// down the pole with a little slack belly, bends round onto the ground at the pole's foot (a quarter circle of
        /// <see cref="FallenBendRadius"/>, owner's walk 2026-12-15: "They should hang nearly straight down and then curve onto the
        /// ground, where they then meander towards the lost connection") and lies on the ground the rest of the way, setting off
        /// leaned to its own side so the bend shows from every direction, so the polyline's LAST point (Tip)
        /// is the end, near <paramref name="toward"/> but not on its line. On the ground it is a loose cut cord (blind judge,
        /// pass 1: "a downed wire must read as a loose cut cord lying there"): uneven seeded bends at uneven places, a small
        /// wander so no stretch runs straight, a hook at the end, and on anything over 3 cells an uneven coil or two. Slack that
        /// would cross an unwalkable cell is halved and halved again before giving up; then the first unwalkable cell on the
        /// bare line stops it (Blocked; the rest "is over the wall"). The ground path starts under the insulator (its sideways
        /// place on the crossarm fades out over <see cref="FallenIxFade"/>). <paramref name="length"/>
        /// (cable length, span x 1.05) caps the reach only when it is under 0.8 x the distance. The first 0.75 cell is never
        /// checked: a wall bracket's base sits on its wall face. <paramref name="side"/> picks the side it falls to (0 = by
        /// seed, and it falls closer in: the middle wire between two outer ones).
        /// </summary>
        public static FallenLay LayFallen(P2 top, P2 basePt, P2 toward, double length, int seed, Func<int, int, bool> walkable, int side = 0,
                                          MastBody body = null, double width = DefaultWireWidth)
        {
            var lay = new FallenLay();
            lay.Pts.Add(top);
            lay.Tip = lay.TipNow = top;
            double dist = P2.Dist(basePt, toward);
            double h = top.Z - basePt.Z, ix = top.X - basePt.X;
            if (dist < 1e-6 || length <= 0) return lay;
            double ax = (toward.X - basePt.X) / dist, az = (toward.Z - basePt.Z) / dist;
            double ux = ax, uz = az, nx = -uz, nz = ux;
            double? hangX = DrapeX(top, basePt, ax, body, width);   // a hang that would run down the mast's face drapes beside it
            double cable = length >= 0.8 * dist ? dist : length;   // the cable reaches the break unless it is far too short
            int sgn = side != 0 ? Math.Sign(side) : U(seed, 9) < 0.5 ? -1 : 1;
            // the plan of the ground path over `want` cells of its line (the cable's length, or less where something stops it)
            double want = 0, fit = 0, s0 = 0, fanIn = 0, fan = 0, wanderA = 0, wanderL = 0, wanderP = 0, hookL = 0, hookA = 0, lean = 0, leanA = 0;
            // the side (of n, the break's line turned left) the wire sets off to from its foot: the screen side the break lies on, else the
            // insulator's own side of the crossarm, else its own side; n.x = -az, so a break up the screen turns it over
            double wantX = Math.Abs(ax) > 0.35 ? Math.Sign(ax) : Math.Abs(ix) > 0.05 ? Math.Sign(ix) : 0;
            int leanSgn = wantX != 0 && Math.Abs(az) > 0.2 ? (int)Math.Sign(-az * wantX) : sgn;
            int bends = 0;
            var bendAt = new double[4]; var bendW = new double[4]; var bendA = new double[4];
            Action<double> plan = w =>
            {
                want = w;
                fit = Math.Min(1, want / 3);
                // the bends: organic and asymmetric, without repeated opposite-sign sine-wave braiding across sibling strands
                bends = want < 2 ? 1 : Math.Min(4, 2 + (int)(want / 5));
                int sign = sgn;
                bool outerLong = side != 0 && want >= 6.0;
                for (int b = 0; b < bends; b++)
                {
                    bendAt[b] = want * (b == bends - 1 ? 0.62 + 0.26 * U(seed, 40 + b) : 0.14 + 0.5 * (b + U(seed, 40 + b)) / bends);
                    if (outerLong)
                    {
                        bendW[b] = Math.Max(1.1, Math.Min(2.8, want * (0.16 + 0.12 * U(seed, 50 + b))));
                        bendA[b] = sign * Math.Min(0.75, 0.16 + 0.16 * want) * (0.45 + 0.55 * U(seed, 60 + b));
                        sign = (b == 0 || U(seed, 70 + b) >= 0.30) ? sgn : -sgn;
                    }
                    else
                    {
                        // no narrower than 1.1 cells: on a short wire a narrower bend lay as a corner once the drop no longer lifted it (walk 2026-12-15)
                        bendW[b] = Math.Max(1.1, Math.Min(2.6, want * (0.13 + 0.1 * U(seed, 50 + b))));
                        bendA[b] = sign * Math.Min(1.8, 0.25 + 0.32 * want) * (0.5 + 0.5 * U(seed, 60 + b));
                        sign = U(seed, 70 + b) < 0.8 ? -sign : sign;
                    }
                }
                // the wander: two waves of unrelated length, so no stretch of a long wire runs straight (walk 2026-12-15: "too stiff")
                wanderA = (0.13 + 0.08 * U(seed, 10)) * fit;
                wanderL = 0.45 + 0.25 * U(seed, 11);
                wanderP = 6.283 * U(seed, 12);
                hookL = Math.Min(1.7, 0.35 * want);
                hookA = (U(seed, 13) < 0.5 ? -1 : 1) * Math.Min(outerLong ? 0.72 : 0.95, (outerLong ? 0.16 : 0.24) * want) * (0.6 + 0.4 * U(seed, 14));
                // the fan, scaled to the wire: a short wire's fan once hid inside its drop; on the ground at full width it dove aside in an S
                fan = sgn * (outerLong ? 1.25 + 0.35 * U(seed, 15) : (side != 0 ? 0.75 + 0.45 * U(seed, 15) : 0.3 + 0.25 * U(seed, 15))) * Math.Min(1, want / 6);
                // it sets off aside (lean, the slope) and stays leanA aside: on the screen side its break lies, else its insulator's side, so the
                // bend at the foot opens into a hook away from its own hang; a wire falling away up the screen sets off further aside
                lean = leanSgn * Math.Tan((20 + 15 * U(seed, 21) + 40 * Math.Max(0, az)) * Math.PI / 180);
                leanA = (0.3 + 0.25 * U(seed, 22)) * (1 + 0.6 * Math.Max(0, az)) * fit;   // wider up the screen: a round U, not a kink, at the foot
            };
            // which way it lies: the break's own line turned by t (radians). s0 is the touchdown's bend radius: the drop hangs straight
            // down the pole and lies down at its foot, whichever way the ground path runs (walk 2026-12-15)
            Action<double> aim = t =>
            {
                double c = Math.Cos(t), sn = Math.Sin(t);
                ux = ax * c - az * sn; uz = ax * sn + az * c; nx = -uz; nz = ux;
                s0 = Math.Min(want * 0.5, FallenBendRadius(h));
                // the ground path's bends and fan come in over fanIn, as they did when the drop itself spread over that ground (0.3.0): a wire
                // falling away up the screen lies straighter for longer, so it does not fold back over its own drop
                fanIn = Math.Max(Math.Min(2.0, want * 0.6), Math.Min(want * 0.6, Math.Max(0.7, Math.Abs(h) * (0.45 + 0.5 * Math.Max(0, uz)))) * (1.3 + 0.7 * Math.Max(0, uz)));
            };
            Func<double, double, P2> ground = (s, k) =>
            {
                double off = 0;
                double on = Smooth01(s / Math.Max(0.5, fanIn));
                for (int b = 0; b < bends; b++)
                {
                    double q = (s - bendAt[b]) / bendW[b];
                    off += bendA[b] * Math.Exp(-q * q);
                }
                off = on * off + fan * Smooth01(s / Math.Max(0.5, fanIn)) * (1 - Smooth01((s - fanIn) / Math.Max(0.5, want - fanIn)));
                if (s > want - hookL)
                {
                    double q = (s - (want - hookL)) / Math.Max(1e-6, hookL);
                    double hookScale = want < 5.0 ? want / 5.0 : 1.0;
                    off += hookA * hookScale * (q * q * (3.0 - 2.0 * q));
                }
                off = Geo2Clamp(k * off, Math.Min(2.6, 0.4 * want + 0.3));
                // the small wander and the set-off aside ride outside the clamp: inside it, a wire whose bends and fan reach the clamp's flat lay
                // as a straight rod for cells on end (walk 2026-12-15, "too stiff"); the wander keeps every stretch of it limp
                off += k * Smooth01(s / 1.2) * wanderA * (Math.Sin(s / wanderL + wanderP) + 0.7 * Math.Sin(s / (2.3 * wanderL) + 1.7 * wanderP));
                // it sets off aside at slope lean and stays leanA aside
                if (leanA > 1e-9) off += Math.Abs(k) * Math.Sign(lean) * leanA * (1 - Math.Exp(-s * Math.Abs(lean) / leanA));
                // it starts where the bend from the hang ends (under its insulator, at the foot) and comes back to the pole's line further on
                FallenBend bend = Bend(top, basePt.X, basePt.Z, s0, ux + nx * Math.Abs(k) * lean, uz + nz * Math.Abs(k) * lean, hangX);
                double fade = 1 - Smooth01(s / FallenIxFade);
                return new P2(basePt.X + ux * s + nx * off + (bend.End.X - basePt.X) * fade, basePt.Z + uz * s + nz * off + (bend.End.Z - basePt.Z) * fade);
            };
            double wallMargin = FallenWallMargin;
            Func<P2, bool> open = g => PointClearOfWalls(g, walkable, wallMargin);
            // how far along its line the ground path at slack k stays on open ground (want when all of it does)
            Func<double, double> clearTo = k =>
            {
                double last = 0;
                for (double s = 0.1; s <= want + 1e-9; s += 0.1)
                {
                    if (s > 0.75 && !open(ground(s, k))) return Math.Max(0, s - 0.1);
                    last = s;
                }
                // the tip itself, when want is not on the 0.1 grid (Codex review 2026-11-09: a tip landed in a blocked cell)
                if (want > last + 1e-9 && want > 0.75 && !open(ground(want, k))) return last;
                return want;
            };
            // the widest slack this ground takes, on the break's own line first, then turned to its own side and the other, up to 50
            // degrees; the same bends mirrored before any less of them. A wire beside a rock bends away from it, and one whose line
            // crosses a shed built under the span falls beside the shed, a loose cord, instead of halving into a rod that stops at
            // its wall (a mortar on a lamp mast over a shed, pass 12)
            plan(cable);
            double slack = 0, turn = 0, reach = -1;
            foreach (double[] ks in SlackLevels)
            {
                foreach (double t in AimTurns)
                {
                    aim(t * sgn);
                    foreach (double k in ks)
                        if (clearTo(k) >= want) { slack = k; turn = t * sgn; reach = want; break; }
                    if (reach >= 0) break;
                }
                if (reach >= 0) break;
            }
            // nothing lies its whole length (a wall across every way it could fall): it lies as far as the ground lets it, along the
            // way that goes furthest, its bends drawn in to that stretch, and the cable it has left piles up against what stopped it
            if (reach < 0)
            {
                lay.Blocked = true;
                for (int pass = 0; pass < 3 && reach < 0; pass++)
                {
                    double best = 0, bestK = 0, bestT = 0;
                    foreach (double[] ks in SlackLevels)
                        foreach (double t in AimTurns)
                        {
                            aim(t * sgn);
                            foreach (double k in ks)
                            {
                                double r = clearTo(k);
                                if (r > best + 0.05) { best = r; bestK = k; bestT = t * sgn; }
                            }
                        }
                    if (best < 0.05) break;
                    plan(best);   // the bends drawn in to the stretch it has; it may lie whole now, or stop sooner and try again
                    aim(bestT);
                    if (clearTo(bestK) >= want) { slack = bestK; turn = bestT; reach = want; }
                }
                if (reach < 0)
                {
                    plan(cable);   // nothing at all clears with margin: retry bare walkable cell check for 1-cell doorways
                    aim(0);
                    slack = 0; turn = 0; reach = clearTo(0);
                    if (reach < 0.05 && wallMargin > 0)
                    {
                        wallMargin = 0;
                        reach = clearTo(0);
                    }
                    if (reach >= 0.05) plan(reach);
                }
                if (reach < 0.05) return lay;
            }
            aim(turn);
            s0 = Math.Min(reach * 0.6, s0);
            // where the coils go: never on the hanging part, never on the end that writhes; a cord that stopped short piles the cable
            // it has left in more of them, in front of what stopped it
            double spare = Math.Max(0, cable - reach * 1.15);
            var coilsAt = new List<double>();
            double lo = Math.Max(s0 + 0.2, 0.3 * reach), hi = reach - 1.85;
            if (lay.Blocked && hi > lo)
            {
                int more = Math.Min(3, (int)Math.Round(spare / 2.2));
                for (int c = 0; c < more; c++) coilsAt.Add(lo + (hi - lo) * (c + U(seed, 90 + c)) / more);
                coilsAt.Sort();
            }
            bool piling = lay.Blocked && spare > 1;
            int coilIdx = 0;
            // the one cable, insulator -> hang -> bend -> ground -> end. The hang: straight down from the insulator to the bend's height, the
            // ground under it fixed but for a slack belly (sin^2: it leaves the insulator and enters the bend vertically) bowed the way the
            // ground path sets off. The bend: a quarter circle of radius s0 from vertical to lying along the ground path's own heading.
            AddHang(lay.Pts, top, Bend(top, basePt.X, basePt.Z, s0, ux + nx * Math.Abs(slack) * lean, uz + nz * Math.Abs(slack) * lean, hangX), 0.08 + 0.08 * U(seed, 23),
                    hangX.HasValue && body != null ? (top.Z - (basePt.Z + body.Top)) : -1);
            lay.GroundFrom = lay.Pts.Count - 1;
            double sPos = 0;
            while (sPos < reach - 1e-9)
            {
                sPos = Math.Min(reach, sPos + 0.1);
                P2 g = ground(sPos, slack);
                lay.Pts.Add(g);
                // a coil lies clear of the touchdown (CoilClear cells on): one at the foot of the drop reads as a knot there
                while (coilIdx < coilsAt.Count && sPos >= Math.Max(coilsAt[coilIdx], s0 + CoilClear))
                {
                    if (sPos <= reach - 1.8 && (slack != 0 || piling))
                    {
                        double drift = 0.1 + 0.25 * U(seed, 80 + coilIdx);
                        if (AddCoil(lay.Pts, ground(sPos + 0.05, slack), seed + 1009 * coilIdx, Math.Max(piling ? 0.8 : 0, Math.Abs(slack)), drift, piling, open))
                            sPos = Math.Min(reach - 1.5, sPos + drift);
                    }
                    coilIdx++;
                }
            }
            FallenPolish?.Invoke(lay, walkable);
            lay.Tip = lay.Pts[lay.Pts.Count - 1];
            lay.TipNow = lay.Tip;
            return lay;
        }

        /// <summary>Ribbon clearance (cells) kept between grounded fallen wires and blocked wall faces/corners so a 0.14-wide
        /// cable ribbon never overlaps a wall's black border.</summary>
        public const double FallenWallMargin = 0.14;

        /// <summary>The radius (cells, as drawn) of a fallen wire's bend from hanging to lying, by its insulator's height: a lamp mast's 1.9
        /// bends at 0.4, a pole's 3.22 at 0.5. The bar fallen_wire_curves_onto_ground reads a turn of 45 degrees in a quarter cell (a radius
        /// of 0.32) as a curve (the offline sweep tools/fallen_hang_sweep.py, walk 2026-12-15).</summary>
        public static double FallenBendRadius(double h) => Math.Min(0.5, Math.Max(0.4, 0.155 * Math.Abs(h)));

        /// <summary>Over how many cells of its ground path a fallen wire comes from the end of its bend back to the pole's line (a shorter fade bent the ground path sharply just past the bend).</summary>
        public const double FallenIxFade = 2.0;

        /// <summary>The drawn width of a fallen wire as a share of its span's: the walk of 2026-12-15 found the fallen wires "too stiff and
        /// thick, period" at the span's width.</summary>
        public const double FallenWidthFrac = 0.6;

        /// <summary>The thinnest a fallen wire draws (cells): 1.09 screen px at the normal play zoom (19.2 px per cell), the thinnest
        /// width an offline raster of span strands drew with no empty screen column; the share of the Futuristic span (0.0399 cells,
        /// 0.76 px) left 22.7% of columns empty, a broken dashed line (selftest_gss_fallen_hangs_down.py case 5).</summary>
        public const double FallenMinWidth = 0.057;

        /// <summary>A fallen wire's drawn width (cells) for its span's <paramref name="spanWidth"/>.</summary>
        public static float FallenWidth(float spanWidth) => (float)Math.Max(spanWidth * FallenWidthFrac, FallenMinWidth);

        /// <summary>The bend of a fallen wire from hanging to lying, as drawn: the hang comes straight down the screen from its insulator to
        /// <see cref="Start"/> (height is drawn as screen +z), turns by <see cref="Turn"/> radians (counter-clockwise positive) round a circle
        /// of radius <see cref="Radius"/> and leaves at <see cref="End"/> along the ground path's own heading. The circle's lowest point
        /// is the pole's foot line; a turn under a right angle ends there.</summary>
        public struct FallenBend { public P2 Start, End; public double Turn, Radius; }

        /// <summary>How far (cells) from the pole's line a fallen wire's hang may come down: inside the pole's own cell by 0.08.</summary>
        public const double HangInX = 0.42;

        /// <summary>The bend of a wire hanging from <paramref name="top"/> into a ground path heading (<paramref name="gx"/>, <paramref name="gz"/>),
        /// the foot at screen z <paramref name="footZ"/>: a drawn circle of radius <paramref name="r"/> (never more than the insulator's height),
        /// so the turn reads round from every direction, a wire falling away up the screen included (its turn is held under 170 degrees). The hang
        /// comes down within <see cref="HangInX"/> of the pole's line <paramref name="footX"/>: a crossarm's end insulator past its own cell
        /// lets its wire drift that little way in as it falls, so it lands on the pole's foot and not on the neighbour cell's machine.</summary>
        public static FallenBend Bend(P2 top, double footX, double footZ, double r, double gx, double gz, double? hangX = null)
        {
            double h = top.Z - footZ;
            r = Math.Max(0.02, Math.Min(r, Math.Max(0.02, h)));
            double turn = Math.Atan2(gx, -gz);   // from straight down the screen (0, -1) to the heading, counter-clockwise positive
            const double most = 170 * Math.PI / 180;
            if (Math.Abs(turn) > most) turn = Math.Sign(turn) * most;
            double a = Math.Abs(turn), sg = turn >= 0 ? 1 : -1;
            double zs = Math.Min(top.Z, footZ + (a >= Math.PI / 2 ? r : r * Math.Sin(a)));
            var start = new P2(hangX ?? Math.Max(footX - HangInX, Math.Min(footX + HangInX, top.X)), zs);
            return new FallenBend { Start = start, Turn = turn, Radius = r, End = new P2(start.X + sg * r * (1 - Math.Cos(a)), zs - r * Math.Sin(a)) };
        }

        /// <summary>The hang and the bend of a fallen wire, appended after <paramref name="top"/> (already in <paramref name="pts"/>): straight down
        /// the screen from the insulator to the bend's start, bowed by a sin^2 slack belly of <paramref name="belly"/> cells to the side the bend
        /// turns to (it leaves the insulator and enters the bend vertically), then the bend's circle to its end, where the ground path starts.</summary>
        internal static void AddHang(List<P2> pts, P2 top, FallenBend b, double belly, double drapeDrop = -1)
        {
            double drop = top.Z - b.Start.Z, sg = b.Turn >= 0 ? 1 : -1;
            if (drop > 0.02)
            {
                int n = Math.Max(6, (int)Math.Ceiling(drop / 0.08));
                // a draped hang (DrapeX) reaches its place beside the mast by the crossarm's underside, drapeDrop under the insulator, and
                // hangs straight from there; any other hang drifts in evenly over its whole drop
                double tDrape = drapeDrop > 0 ? Math.Max(0.04, Math.Min(1, drapeDrop / drop)) : 1;
                for (int i = 1; i <= n; i++)
                {
                    double t = i / (double)n, sn = Math.Sin(Math.PI * t);
                    double e = drapeDrop > 0 ? Smooth01(t / tDrape) : t;
                    pts.Add(new P2(top.X + (b.Start.X - top.X) * e + (drapeDrop > 0 ? 0 : sg * belly * sn * sn), top.Z - drop * t));
                }
            }
            double a = Math.Abs(b.Turn);
            int m = Math.Max(2, (int)Math.Ceiling(a * b.Radius / 0.05));
            for (int j = 1; j <= m; j++)
            {
                double phi = a * j / m;
                pts.Add(new P2(b.Start.X + sg * b.Radius * (1 - Math.Cos(phi)), b.Start.Z - b.Radius * Math.Sin(phi)));
            }
            pts[pts.Count - 1] = b.End;
        }

        /// <summary>True when point <paramref name="g"/> and a square of half-size <paramref name="margin"/> around it all
        /// stand on walkable cells.</summary>
        public static bool PointClearOfWalls(P2 g, Func<int, int, bool> walkable, double margin)
        {
            if (!walkable((int)Math.Floor(g.X), (int)Math.Floor(g.Z))) return false;
            if (margin <= 0) return true;
            return walkable((int)Math.Floor(g.X - margin), (int)Math.Floor(g.Z - margin))
                && walkable((int)Math.Floor(g.X + margin), (int)Math.Floor(g.Z - margin))
                && walkable((int)Math.Floor(g.X - margin), (int)Math.Floor(g.Z + margin))
                && walkable((int)Math.Floor(g.X + margin), (int)Math.Floor(g.Z + margin));
        }

        /// <summary>Maximum signed turn (degrees) summed over an arc window of length <paramref name="arc"/> along <paramref name="pts"/>.</summary>
        public static double MaxCurveTurn(List<P2> pts, double arc) => WorstTurn(pts, arc);

        /// <summary>How far past the touchdown (cells of the ground path) a coil may start: one at the foot of the drop reads as a knot there.</summary>
        private const double CoilClear = 1.6;
        /// <summary>The window (cells) of the touchdown turn LayFallenStrands reads to refuse a retry that bends sharply where it lies down.</summary>
        private const double TouchTurnArc = 0.25;

        /// <summary>The largest turn of a line in degrees, summed with its sign over <paramref name="arc"/> of it, the line resampled every 0.02 cell.</summary>
        private static double WorstTurn(List<P2> pts, double arc)
        {
            const double step = 0.02;
            var cum = new double[pts.Count];
            for (int i = 1; i < pts.Count; i++) cum[i] = cum[i - 1] + P2.Dist(pts[i - 1], pts[i]);
            double tot = cum[pts.Count - 1];
            if (tot < 1e-9) return 0;
            int n = Math.Max(2, (int)Math.Ceiling(tot / step) + 1), k = Math.Max(2, (int)Math.Round(arc / step));
            var q = new P2[n];
            for (int i = 0, j = 1; i < n; i++)
            {
                double s = tot * i / (n - 1);
                while (j < pts.Count - 1 && cum[j] < s) j++;
                double seg = cum[j] - cum[j - 1], t = seg < 1e-12 ? 0 : Math.Max(0, Math.Min(1, (s - cum[j - 1]) / seg));
                q[i] = new P2(pts[j - 1].X + (pts[j].X - pts[j - 1].X) * t, pts[j - 1].Z + (pts[j].Z - pts[j - 1].Z) * t);
            }
            var tr = new double[n];
            for (int i = 1; i < n - 1; i++)
            {
                double ux = q[i].X - q[i - 1].X, uz = q[i].Z - q[i - 1].Z, vx = q[i + 1].X - q[i].X, vz = q[i + 1].Z - q[i].Z;
                tr[i] = Math.Atan2(ux * vz - uz * vx, ux * vx + uz * vz);
            }
            double worst = 0, sum = 0;
            for (int i = 1; i < n - 1; i++)
            {
                sum += tr[i];
                if (i - (k - 1) >= 1) sum -= tr[i - (k - 1)];
                worst = Math.Max(worst, Math.Abs(sum));
            }
            return worst * 180 / Math.PI;
        }

        /// <summary>Bar fallen_wire_curves_onto_ground (0.3.0): the last step of a fallen wire, FallenUnkink.Polish (Aerial/FallenUnkink.cs), found in this
        /// class's own assembly. It uses the Verse-free Core (CordShape.Unkink), which a test that compiles this file alone does not carry (the explode
        /// parse check, the blind lanes): there the hook is null and the wire is laid as before. The mod and SelfTest compile FallenUnkink.cs, and
        /// SelfTest checks <see cref="FallenPolishHooked"/>; the live probe's fallenpts reads it in the game.</summary>
        private static readonly Action<FallenLay, Func<int, int, bool>> FallenPolish = FindFallenPolish();
        public static bool FallenPolishHooked => FallenPolish != null;

        private static Action<FallenLay, Func<int, int, bool>> FindFallenPolish()
        {
            var m = typeof(AerialMath).Assembly.GetType("RimMandrake.GimmeSomeSlack.Aerial.FallenUnkink")?.GetMethod("Polish");
            return m == null ? null : (Action<FallenLay, Func<int, int, bool>>)Delegate.CreateDelegate(typeof(Action<FallenLay, Func<int, int, bool>>), m);
        }

        private static long Key(int x, int z) => ((long)x << 32) ^ (uint)z;

        /// <summary>The cells under the drawn ground wire, from its touchdown to its tip: every cell a segment between two ground points crosses, not
        /// only the cells its points stand on (a 0.1-cell segment can cut a cell's corner; bar fallen_wire_curves_onto_ground: the shock cells are the
        /// cells under the drawn shape).</summary>
        public static IEnumerable<(int x, int z)> GroundCells(FallenLay l)
        {
            if (l.GroundFrom < 0) yield break;
            var seen = new HashSet<long>();
            for (int i = l.GroundFrom; i < l.Pts.Count; i++)
            {
                P2 a = l.Pts[i], b = i + 1 < l.Pts.Count ? l.Pts[i + 1] : l.Pts[i];
                int x0 = (int)Math.Floor(Math.Min(a.X, b.X)), x1 = (int)Math.Floor(Math.Max(a.X, b.X));
                int z0 = (int)Math.Floor(Math.Min(a.Z, b.Z)), z1 = (int)Math.Floor(Math.Max(a.Z, b.Z));
                for (int x = x0; x <= x1; x++)
                    for (int z = z0; z <= z1; z++)
                        if ((x == (int)Math.Floor(a.X) && z == (int)Math.Floor(a.Z)) || ClipsCell(a, b, x, z))
                            if (seen.Add(Key(x, z))) yield return (x, z);
            }
        }

        /// <summary>Does segment a-b run through the inside of cell (x, z) (Liang-Barsky clip, a length over 1e-9: a segment that only touches
        /// a corner or an edge does not lie on the cell)?</summary>
        private static bool ClipsCell(P2 a, P2 b, int x, int z)
        {
            double t0 = 0, t1 = 1, dx = b.X - a.X, dz = b.Z - a.Z;
            double[] p = { -dx, dx, -dz, dz }, q = { a.X - x, x + 1 - a.X, a.Z - z, z + 1 - a.Z };
            for (int k = 0; k < 4; k++)
            {
                if (Math.Abs(p[k]) < 1e-12) { if (q[k] < 0) return false; continue; }
                double r = q[k] / p[k];
                if (p[k] < 0) { if (r > t1) return false; if (r > t0) t0 = r; }
                else { if (r < t0) return false; if (r < t1) t1 = r; }
            }
            return (t1 - t0) * Math.Sqrt(dx * dx + dz * dz) > 1e-9;
        }

        /// <summary>The slack a fallen wire tries, widest first; each level the bends one way and then mirrored.</summary>
        private static readonly double[][] SlackLevels = { new[] { 1.0, -1.0 }, new[] { 0.5, -0.5 }, new[] { 0.25, -0.25 } };
        /// <summary>The turns off the break's own line a fallen wire tries, its own side first (radians: 0, 12, 24, 36, 50 degrees).</summary>
        private static readonly double[] AimTurns = { 0, 0.21, -0.21, 0.42, -0.42, 0.63, -0.63, 0.87, -0.87 };

        /// <summary>The sideways bend of a fallen wire held within <paramref name="lim"/>, SOFTLY: a hard min/max cut the summed bends
        /// off flat, so the wire ran straight along the limit between two corners and read as a bent rod (walk brief 2026-11-24).</summary>
        internal static double Geo2Clamp(double v, double lim) => lim <= 1e-9 ? 0 : lim * Math.Tanh(v / lim);

        private static double Smooth01(double x) { x = Math.Max(0, Math.Min(1, x)); return x * x * (3 - 2 * x); }

        /// <summary>A turn of slack on the end of <paramref name="pts"/>, leaving and coming back the way the cable was heading: never a stamped circle (it stretches, bulges
        /// to one side, and a double turn comes in tighter on its second round). Comes out <paramref name="drift"/> further on. False, and left out, if it would cross an unwalkable cell.</summary>
        private static bool AddCoil(List<P2> pts, P2 next, int seed, double slack, double drift, bool mayDouble, Func<P2, bool> open)
        {
            P2 p = pts[pts.Count - 1];
            double tx = next.X - p.X, tz = next.Z - p.Z, tl = Math.Sqrt(tx * tx + tz * tz);
            double r = (0.26 + 0.28 * U(seed, 20)) * Math.Max(0.5, slack);
            if (tl < 1e-9 || r < 0.1) return false;
            tx /= tl; tz /= tl;
            int side = U(seed, 21) < 0.5 ? -1 : 1;
            double nx = -tz * side, nz = tx * side;
            int wraps = mayDouble && U(seed, 22) < 0.35 ? 2 : 1;
            double stretch = 0.8 + 0.65 * U(seed, 23), bulge = 0.1 + 0.25 * U(seed, 24), bulgeAt = 6.283 * U(seed, 25), tighten = wraps == 2 ? 0.22 + 0.2 * U(seed, 26) : 0;
            int n = 24 * wraps;
            var turn = new List<P2>(n);
            for (int i = 1; i <= n; i++)
            {
                double th = 2 * Math.PI * wraps * i / n, end = Math.Sin(th / 2 / wraps);
                double rr = r * (1 + bulge * Math.Sin(th + bulgeAt) * end * end - tighten * end * end);
                double along = rr * stretch * Math.Sin(th) + drift * i / n, across = rr * (1 - Math.Cos(th));
                var q = new P2(p.X + tx * along + nx * across, p.Z + tz * along + nz * across);
                if (!open(q)) return false;
                turn.Add(q);
            }
            pts.AddRange(turn);
            return true;
        }

        /// <summary>
        /// Round 3 (owner 2026-10-04: "If we're going to have three wires connecting between poles, then three wires should be
        /// laying on the ground when broken by explosion"): a broken span drops EVERY one of its <paramref name="count"/>
        /// wires. Wire i leaves the insulator the span's strand i used on this anchor (<see cref="InsulatorIndex"/>, the same
        /// fan as <see cref="SpanStrands"/>) and is its own cut cord, with its own seed: it bends out to its own side and ends
        /// on its own spot, <see cref="FallenSpread"/> from its neighbour's and short of the break by its own amount, so the wires
        /// never pinch to one point (blind judge, pass 1). Each lay is <see cref="LayFallen"/>'s one continuous cable.
        /// </summary>
        public static List<FallenLay> LayFallenStrands(IList<P2> tips, P2 basePt, P2 toward, double length, int seed, int count, Func<int, int, bool> walkable,
                                                       double width = DefaultWireWidth, MastBody body = null)
        {
            var r = new List<FallenLay>();
            int n = Math.Max(1, count);
            double dist = P2.Dist(basePt, toward);
            double ux = dist > 1e-6 ? (toward.X - basePt.X) / dist : 1, uz = dist > 1e-6 ? (toward.Z - basePt.Z) / dist : 0;
            double spread = FallenSpread * Math.Min(1, dist / 4);
            // wire i lies to its side +n (n = the break's line turned left); it hangs from the insulator on that side of the crossarm, so
            // the wires do not cross at the pole's foot (a break up the screen turns n against the crossarm's left-to-right order)
            double spX = tips.Count > 1 ? tips[tips.Count - 1].X - tips[0].X : 0, spZ = tips.Count > 1 ? tips[tips.Count - 1].Z - tips[0].Z : 0;
            bool flip = (-uz) * spX + ux * spZ < -0.25 * Math.Sqrt(spX * spX + spZ * spZ);   // clearly reversed, not a crossarm's slight tilt
            // the insulators the span's wires were tied to on this anchor (SpanStrands: those a wire leaves without passing over another),
            // left to right on the crossarm; a wire count from before that rule (more wires than such insulators) keeps the old spread
            List<int> tied = FallenInsulators(tips, basePt, ux, uz, n, width);
            for (int i = 0; i < n; i++)
            {
                int wseed = unchecked(seed + 7919 * i);
                P2 top = tips.Count == 0 ? basePt : tied != null ? tips[tied[flip ? n - 1 - i : i]] : tips[InsulatorIndex(flip ? n - 1 - i : i, n, tips.Count)];
                double lat = n == 1 ? 0 : (i - (n - 1) / 2.0) * spread;
                // one wire alone reaches the break; of several, each stops short by its own amount
                double shortBy = n == 1 ? 0 : dist * (0.06 + 0.2 * U(wseed, 17));
                FallenLay best = null;
                double bestScore = double.NegativeInfinity;
                int maxAttempts = dist < 2.0 ? 1 : (i == 0 ? 6 : 12);
                for (int attempt = 0; attempt < maxAttempts; attempt++)
                {
                    double aShort = shortBy + (attempt == 0 ? 0 : ((attempt % 2 == 1 ? 1 : -1) * 0.35 * ((attempt + 1) / 2)));
                    double aLat = lat + (attempt == 0 ? 0 : ((attempt % 2 == 0 ? 1 : -1) * 0.28 * ((attempt + 1) / 2)));
                    aShort = Math.Max(0, Math.Min(dist * 0.40, aShort));
                    var to = new P2(toward.X - ux * aShort - uz * aLat, toward.Z - uz * aShort + ux * aLat);
                    FallenLay cand = LayFallen(top, basePt, to, length, unchecked(wseed + 131 * attempt), walkable, Math.Sign(lat), body, FallenWidth((float)width));
                    double turn = MaxCurveTurn(cand.Pts, 0.25);
                    if (attempt > 0 && TouchdownTurn(cand) >= 45.0) continue;
                    double clear = MinTipClearance(cand, r);
                    int xing = GroundCrossingsWith(cand, r);
                    bool smooth = turn <= 36.0;
                    double score = (smooth ? 100.0 : -turn) + Math.Min(0.5, clear) - 0.6 * xing;
                    if (best == null || score > bestScore) { bestScore = score; best = cand; }
                    if (smooth && clear >= 0.32 && xing <= 1) break;
                }
                r.Add(best);
            }
            return r;
        }

        /// <summary>The insulators (indices into <paramref name="tips"/>, left to right) that <paramref name="n"/> wires of a span leaving
        /// along (<paramref name="ux"/>, <paramref name="uz"/>) were tied to (<see cref="SpanStrands"/>'s choice on this end), or null when
        /// fewer than <paramref name="n"/> insulators can be tied to that way (a wire count recorded before the rule).</summary>
        public static List<int> FallenInsulators(IList<P2> tips, P2 basePt, double ux, double uz, int n, double width)
        {
            if (tips.Count == 0) return null;
            var off = new List<P2>(tips.Count);
            foreach (P2 t in tips) off.Add(new P2(t.X - basePt.X, t.Z - basePt.Z));
            List<int> ra = ReachableInsulators(off, ux, uz, -uz, ux, width);
            if (ra.Count < n) return null;
            var r = new List<int>(n);
            for (int i = 0; i < n; i++) r.Add(ra[InsulatorIndex(i, n, ra.Count)]);
            r.Sort((a, b) => tips[a].X.CompareTo(tips[b].X));
            return r;
        }

        private static int GroundCrossingsWith(FallenLay cand, List<FallenLay> others)
        {
            if (cand == null || cand.GroundFrom < 0 || others.Count == 0) return 0;
            int total = 0;
            for (int oi = 0; oi < others.Count; oi++)
            {
                FallenLay o = others[oi];
                if (o == null || o.GroundFrom < 0) continue;
                for (int i = cand.GroundFrom; i + 1 < cand.Pts.Count; i++)
                {
                    P2 a0 = cand.Pts[i], a1 = cand.Pts[i + 1];
                    for (int j = o.GroundFrom; j + 1 < o.Pts.Count; j++)
                    {
                        P2 b0 = o.Pts[j], b1 = o.Pts[j + 1];
                        double d1 = (a1.X - a0.X) * (b0.Z - a0.Z) - (a1.Z - a0.Z) * (b0.X - a0.X);
                        double d2 = (a1.X - a0.X) * (b1.Z - a0.Z) - (a1.Z - a0.Z) * (b1.X - a0.X);
                        if ((d1 > 0 && d2 > 0) || (d1 < 0 && d2 < 0) || d1 == 0 || d2 == 0) continue;
                        double d3 = (b1.X - b0.X) * (a0.Z - b0.Z) - (b1.Z - b0.Z) * (a0.X - b0.X);
                        double d4 = (b1.X - b0.X) * (a1.Z - b0.Z) - (b1.Z - b0.Z) * (a1.X - b0.X);
                        if ((d3 > 0 && d4 < 0) || (d3 < 0 && d4 > 0)) total++;
                    }
                }
            }
            return total;
        }

        private static double TouchdownTurn(FallenLay lay)
        {
            if (lay == null || lay.Pts.Count < 4 || lay.GroundFrom < 1) return 0;
            int lo = Math.Max(0, lay.GroundFrom - 12);
            int hi = Math.Min(lay.Pts.Count - 1, lay.GroundFrom + 12);
            return WorstTurn(lay.Pts.GetRange(lo, hi - lo + 1), TouchTurnArc);
        }

        private static double MinTipClearance(FallenLay cand, List<FallenLay> others)
        {
            if (others.Count == 0) return double.MaxValue;
            double best = double.MaxValue;
            int candStart = Math.Max(0, cand.GroundFrom);
            foreach (FallenLay o in others)
            {
                int start = Math.Max(0, o.GroundFrom);
                for (int k = start; k < o.Pts.Count; k++)
                {
                    double d = P2.Dist(cand.Tip, o.Pts[k]);
                    if (d < best) best = d;
                }
                for (int k = candStart; k < cand.Pts.Count; k++)
                {
                    double d = P2.Dist(o.Tip, cand.Pts[k]);
                    if (d < best) best = d;
                }
            }
            return best;
        }

        /// <summary>How many points of a fallen wire's end writhe, or 0 if it has too little lying on the ground.</summary>
        public static int WireTailCount(FallenLay l, double len)
        {
            if (l.GroundFrom < 0) return 0;
            double acc = 0;
            int c = 1;
            for (int i = l.Pts.Count - 1; i > l.GroundFrom; i--)
            {
                acc += P2.Dist(l.Pts[i], l.Pts[i - 1]);
                if (acc > len) break;
                c++;
            }
            return c >= 3 ? c : 0;
        }

        /// <summary>
        /// A pole's or mast's local lead to a device: a too-long extension cord lying on the ground the whole way, from under the anchor's foot
        /// <paramref name="basePt"/> to <paramref name="device"/> (owner, sitting 2026-11-08 12:20 PM: "Items should connect to the bottom of a
        /// power pole (beneath its base), not run a line up to the top of the power pole"; it used to hang from the crossarm insulator and then
        /// lie down, shots 121837/121857). The run is a <see cref="LooseRun"/> kept no further up the screen than the higher of its two ends plus
        /// <see cref="DropRise"/> (ground up-screen of those is behind the pole: a run wandering there read as a cord strung from the crossarm),
        /// else any open run, else one under a wall (vanilla wires a lamp indoors to a pole outside: the cord goes in under the wall, as floor cords
        /// do), else a shallow bow. Never null; <see cref="FallenLay.GroundFrom"/> is 0 (all of it on the ground) and it ends exactly on the device.
        /// </summary>
        public static FallenLay LayFootDrop(P2 basePt, P2 device, int seed, Func<int, int, bool> walkable, P2? exitDir = null)
        {
            var lay = new FallenLay();
            double dist = P2.Dist(basePt, device);
            if (exitDir.HasValue && dist > 1e-6)
            {
                // Adjacent PowerSwitch: leave straight out of the switch's facing stub port into the pole footplate
                // instead of bowing diagonally out of the switch box's corner.
                int n = Math.Max(8, (int)Math.Ceiling(dist / 0.06));
                for (int i = 0; i <= n; i++)
                {
                    double t = i / (double)n;
                    lay.Pts.Add(new P2(basePt.X + (device.X - basePt.X) * t, basePt.Z + (device.Z - basePt.Z) * t));
                }
                lay.GroundFrom = 0;
                lay.Tip = lay.TipNow = device;
                return lay;
            }
            Func<P2, bool> open = g => walkable((int)Math.Floor(g.X), (int)Math.Floor(g.Z));
            // Directly adjacent non-switch device beside a pole (e.g. Battery at X-1,Z beside mast at X,Z):
            // arc smoothly south across open soil in front of the gap and tuck cleanly under the front-bottom
            // of the pole collar so the cord is always visible on the ground and never climbs behind the shaft.
            if (dist >= 0.3 && dist <= 1.25)
            {
                double minZ = Math.Min(basePt.Z, device.Z);
                double dip = 0.88 + 0.10 * U(seed, 31);
                var p1 = new P2(basePt.X, minZ - dip);
                var p2 = new P2(device.X, minZ - dip);
                int nArc = 24;
                var arc = new List<P2>(nArc + 1);
                bool arcOpen = true;
                for (int i = 0; i <= nArc; i++)
                {
                    double t = i / (double)nArc, u = 1.0 - t;
                    var q = new P2(
                        u * u * u * basePt.X + 3 * u * u * t * p1.X + 3 * u * t * t * p2.X + t * t * t * device.X,
                        u * u * u * basePt.Z + 3 * u * u * t * p1.Z + 3 * u * t * t * p2.Z + t * t * t * device.Z);
                    if (!open(q)) { arcOpen = false; break; }
                    arc.Add(q);
                }
                if (arcOpen)
                {
                    arc[0] = basePt;
                    arc[arc.Count - 1] = device;
                    lay.Pts.AddRange(arc);
                    lay.GroundFrom = 0;
                    lay.Tip = lay.TipNow = device;
                    return lay;
                }
            }
            double cap = Math.Max(basePt.Z, device.Z) + DropRise;
            List<P2> run = dist < 0.3 ? null
                : LooseRun(basePt, device, seed, g => g.Z <= cap && open(g)) ?? LooseRun(basePt, device, seed, open) ?? LooseRun(basePt, device, seed, _ => true);
            if (run == null || run.Count < 2)
            {
                // a device right at the foot (or nothing lies): a shallow bow, to one side
                run = new List<P2>();
                double nx = dist < 1e-6 ? 0 : -(device.Z - basePt.Z) / dist, nz = dist < 1e-6 ? 0 : (device.X - basePt.X) / dist;
                double bow = (U(seed, 33) < 0.5 ? -1 : 1) * Math.Min(0.25, 0.2 * dist + 0.05);
                int n = Math.Max(4, (int)Math.Ceiling(dist / 0.06));
                for (int i = 0; i <= n; i++)
                {
                    double t = i / (double)n, k = 4 * t * (1 - t) * bow;
                    run.Add(new P2(basePt.X + (device.X - basePt.X) * t + nx * k, basePt.Z + (device.Z - basePt.Z) * t + nz * k));
                }
            }
            run[0] = basePt;
            run[run.Count - 1] = device;
            lay.Pts.AddRange(run);
            lay.GroundFrom = 0;
            lay.Tip = lay.TipNow = device;
            return lay;
        }

        /// <summary>The least a loose run lies, as a share of the ground it covers: under it a draw reads as a rod laid there.</summary>
        private const double LooseMin = 1.32;

        /// <summary>How far up the screen past the higher of its touchdown and its device a drop's ground run may wander, cells.</summary>
        public const double DropRise = 0.35;

        /// <summary>
        /// A loose cord lying on the ground from <paramref name="from"/> to <paramref name="to"/>, 1.5-1.9x as long as the distance plus a little:
        /// its heading bends by a curvature made of two slow waves of uneven length, so it swings in wide arcs of uneven size, drawn gently toward
        /// the far end; the whole lay is then turned and scaled about its start so it ends exactly there, which keeps every bend (steering it in
        /// hard flattened the last stretch into a straight). Owner, 2026-11-07 7:07 PM: "cords take slowly curving paths rather than straight
        /// lines often: what they avoid are sharp curves unless they must", so the bends are wide (radius mostly over a cell) and a long gentle
        /// sweep is kept; only a dead-straight stretch over 2.2 cells gets a wide, shallow bow. Up to twelve draws: none whose cord crosses an
        /// unwalkable cell, none that loops round its own end or coils on it (the doorway lesson: a coil at an end reads as more cables), the
        /// first with no dead-straight stretch, else the least straight. Null when no draw lies on open ground.
        /// </summary>
        public static List<P2> LooseRun(P2 from, P2 to, int seed, Func<P2, bool> open, double ds = 0.05)
        {
            double dist = P2.Dist(from, to);
            if (dist < 1e-6) return null;
            double baseA = Math.Atan2(to.Z - from.Z, to.X - from.X);
            int salt = 200;
            Func<double> rnd = () => U(seed, salt++);
            List<P2> best = null;
            double bestStraight = double.MaxValue, nearEnd = Math.Min(0.75, 0.4 * dist);
            var pts = new List<P2>();
            var hs = new List<double>();
            for (int attempt = 0; attempt < 24 && (attempt < 12 || best == null); attempt++)
            {
                int sgn = rnd() < 0.5 ? -1 : 1;
                // the later draws, only when none of the first twelve lay clear: a shorter, gentler cord for a tight spot
                double tight = attempt < 12 ? 1 : 0.7;
                double A = (0.75 + 0.35 * rnd()) * tight, l1 = 3.2 + 1.4 * rnd(), l2 = 5.5 + 2.5 * rnd(), p1 = 6.283 * rnd(), p2 = 6.283 * rnd();
                double want = attempt < 12 ? dist * (1.55 + 0.35 * rnd()) + 0.8 : dist * (1.4 + 0.2 * rnd()) + 0.4;
                double h = baseA + sgn * (0.5 + 0.5 * rnd()), x = from.X, z = from.Z, L = 0;
                pts.Clear(); hs.Clear();
                pts.Add(from); hs.Add(h);
                while (L < want)
                {
                    double err = WrapPi(Math.Atan2(to.Z - z, to.X - x) - h);
                    h += (A * (0.65 * Math.Sin(6.283 * L / l1 + p1) + 0.35 * Math.Sin(6.283 * L / l2 + p2)) + 0.45 * err) * ds;
                    x += ds * Math.Cos(h); z += ds * Math.Sin(h); L += ds;
                    pts.Add(new P2(x, z)); hs.Add(h);
                }
                double ex = x - from.X, ez = z - from.Z, el = Math.Sqrt(ex * ex + ez * ez);
                if (el < 1e-6) continue;
                double sc = dist / el;
                if (sc < 0.75 || sc > (attempt < 12 ? 1.35 : 1.8) || L * sc < LooseMin * dist) continue;
                double rot = baseA - Math.Atan2(ez, ex), c = Math.Cos(rot), sn = Math.Sin(rot);
                var o = new List<P2>(pts.Count);
                bool ok = true;
                int n = pts.Count, tail = (int)(1.0 / ds);
                for (int i = 0; i < n && ok; i++)
                {
                    double px = pts[i].X - from.X, pz = pts[i].Z - from.Z;
                    var q = i == n - 1 ? to : new P2(from.X + sc * (px * c - pz * sn), from.Z + sc * (px * sn + pz * c));
                    if (i < n - tail && P2.Dist(q, to) < nearEnd) ok = false;   // it comes back round its own end
                    else if (!open(q)) ok = false;
                    o.Add(q);
                }
                if (!ok) continue;
                if (Math.Abs(hs[n - 1] - hs[Math.Max(0, n - 1 - (int)(1.6 / ds))]) > 4.2) continue;   // a coil on its own end
                for (int b = 0; b < 5; b++)
                {
                    if (StraightAt(o, DeadStraight, out int i0, out int i1) <= 2.2) break;
                    o = Bowed(o, i0, i1, rnd, open) ?? o;
                }
                double st = LongestStraight(o, DeadStraight);
                if (st < bestStraight) { bestStraight = st; best = new List<P2>(o); }
                if (st <= 2.2) break;
            }
            if (best != null) return best;
            // a short run that no draw lays clear of its own end: one wide, lazy arc to whichever side is open
            double ux = (to.X - from.X) / dist, uz = (to.Z - from.Z) / dist, b0 = Math.Max(0.35, 0.45 * dist) * (rnd() < 0.5 ? -1 : 1);
            for (int side = 0; side < 2; side++, b0 = -b0)
            {
                var arc = new List<P2>();
                int m = Math.Max(8, (int)(dist / ds));
                bool ok = true;
                for (int i = 0; i <= m && ok; i++)
                {
                    double t = i / (double)m, off = b0 * Math.Sin(Math.PI * t);
                    var q = i == m ? to : new P2(from.X + ux * dist * t - uz * off, from.Z + uz * dist * t + ux * off);
                    ok = open(q);
                    arc.Add(q);
                }
                if (ok) return arc;
            }
            return null;
        }

        /// <summary>The longest stretch of a dense polyline (points a twentieth of a cell apart) within <paramref name="tol"/> of its chord, and its ends.</summary>
        private static double StraightAt(List<P2> p, double tol, out int i0, out int i1)
        {
            double best = 0; i0 = i1 = 0;
            for (int i = 0; i < p.Count; i += 2)
                for (int j = i + 12; j < p.Count; j += 2)
                {
                    double L = P2.Dist(p[i], p[j]);
                    if (L < 0.01) break;
                    bool ok = true;
                    for (int m = i + 1; m < j && ok; m += 2)
                        ok = Math.Abs((p[m].X - p[i].X) * (p[j].Z - p[i].Z) - (p[m].Z - p[i].Z) * (p[j].X - p[i].X)) / L <= tol;
                    if (!ok) break;
                    if (L > best) { best = L; i0 = i; i1 = j; }
                }
            return best;
        }

        /// <summary>A soft bow across the stretch <paramref name="i0"/>..<paramref name="i1"/> (sin squared, so it joins the cord on either side
        /// without a corner), to whichever side lies on open ground; null when neither does.</summary>
        private static List<P2> Bowed(List<P2> p, int i0, int i1, Func<double> rnd, Func<P2, bool> open)
        {
            double L = P2.Dist(p[i0], p[i1]);
            if (L < 1e-6 || i1 <= i0) return null;
            double nx = -(p[i1].Z - p[i0].Z) / L, nz = (p[i1].X - p[i0].X) / L;
            double amp = (0.22 + 0.13 * rnd()) * Math.Min(1, L / 3) * (rnd() < 0.5 ? -1 : 1);
            for (int side = 0; side < 2; side++, amp = -amp)
            {
                var o = new List<P2>(p);
                bool ok = true;
                for (int m = i0; m <= i1 && ok; m++)
                {
                    double t = (m - i0) / (double)(i1 - i0), w = Math.Sin(Math.PI * t);
                    o[m] = new P2(p[m].X + nx * amp * w * w, p[m].Z + nz * amp * w * w);
                    ok = open(o[m]);
                }
                if (ok) return o;
            }
            return null;
        }

        /// <summary>Within this of its chord a stretch is dead straight, a rod (a gentle sweep bends further than this over 2 cells).</summary>
        public const double DeadStraight = 0.06;

        private static double WrapPi(double a)
        {
            while (a > Math.PI) a -= 2 * Math.PI;
            while (a < -Math.PI) a += 2 * Math.PI;
            return a;
        }

        /// <summary>The longest stretch of <paramref name="pts"/> whose points all lie within <paramref name="tol"/> cell of its own chord
        /// (ralph/live/lab_straight.py's measure of a rod).</summary>
        public static double LongestStraight(List<P2> pts, double tol)
        {
            var q = new List<P2>();
            for (int i = 1; i < pts.Count; i++)
            {
                int n = Math.Max(1, (int)(P2.Dist(pts[i - 1], pts[i]) / 0.1));
                for (int j = 0; j < n; j++) q.Add(P2.Lerp(pts[i - 1], pts[i], j / (double)n));
            }
            if (pts.Count > 0) q.Add(pts[pts.Count - 1]);
            double best = 0;
            for (int i = 0; i < q.Count; i += 3)
                for (int j = i + 10; j < q.Count; j += 3)
                {
                    double L = P2.Dist(q[i], q[j]);
                    if (L < 0.01) break;
                    bool ok = true;
                    for (int m = i + 1; m < j && ok; m += 2)
                        ok = Math.Abs((q[m].X - q[i].X) * (q[j].Z - q[i].Z) - (q[m].Z - q[i].Z) * (q[j].X - q[i].X)) / L <= tol;
                    if (!ok) break;
                    best = Math.Max(best, L);
                }
            return best;
        }

        /// <summary>The points of <paramref name="l"/> that lie on the ground: the only ones a pawn can touch (GPT pre-release
        /// C3: the hanging part's points are screen positions lifted by the insulator height, i.e. thin air north of the mast).</summary>
        public static IEnumerable<P2> GroundPts(FallenLay l)
        {
            if (l.GroundFrom < 0) yield break;
            for (int i = l.GroundFrom; i < l.Pts.Count; i++) yield return l.Pts[i];
        }

        /// <summary>Is point <paramref name="i"/> of the fallen cable lying on the ground (drawn under pawns) rather than
        /// hanging from the insulator (drawn at the span altitude)? GPT pre-release C4.</summary>
        public static bool FallenPointOnGround(FallenLay l, int i) => l.GroundFrom >= 0 && i >= l.GroundFrom;

        /// <summary>Is <paramref name="p"/> on the pole's foot (its footplate and flanges, the widest look's: 0.64 cells either side, 0.42 below
        /// and 0.46 above the base point)?</summary>
        public static bool OnPoleFoot(P2 p, P2 basePt) => Math.Abs(p.X - basePt.X) < 0.64 && p.Z >= basePt.Z - 0.42 && p.Z <= basePt.Z + 0.46;

        /// <summary>Where a fallen wire's drawn points <paramref name="pts"/> (its lay's, maybe cut short for a writhing end) go from the hanging mesh
        /// to the ground mesh: the first point at or past the touchdown that is off the pole's foot, so the hang, its bend and the stretch lying on
        /// the foot draw over the pole. The last point when it never leaves the foot or never touches down. With the mast's
        /// <paramref name="body"/> known, sooner: at the first point under the crossarm that is over the body, so the rest (a ground run behind
        /// the shaft or its foot) draws under the mast, which hides it (look of 2026-12-15: the wires "cut through the pole").</summary>
        public static int FallenHangSplit(FallenLay l, List<P2> pts, P2 basePt, MastBody body = null, double width = 0)
        {
            int split = pts.Count - 1;
            if (l.GroundFrom >= 0)
                for (int i = Math.Max(1, l.GroundFrom); i < pts.Count; i++)
                    if (!OnPoleFoot(pts[i], basePt)) { split = i; break; }
            if (body != null)
                for (int i = 1; i < split; i++)
                    if (body.Covers(pts[i].X - basePt.X, pts[i].Z - basePt.Z, width * 0.5)) return i;
            return split;
        }

        /// <summary>Where a fallen wire hangs beside the mast when its insulator's straight hang would run down the mast's face (the top
        /// insulator over the pole): to the side of the break when the break lies clearly east or west, else the side that is nearer,
        /// <see cref="MastBody.Clear"/> from the base point between the bend and the crossarm. Null when the straight hang is clear of the
        /// body (an outer insulator) or no body is known.</summary>
        public static double? DrapeX(P2 top, P2 basePt, double towardX, MastBody body, double width)
        {
            if (body == null) return null;
            double hw = width * 0.5, ix = top.X - basePt.X;
            double footX = Math.Max(-HangInX, Math.Min(HangInX, ix));
            bool over = false;
            for (double z = 0.4; z < Math.Min(body.Top, top.Z - basePt.Z) && !over; z += 0.05)
            {
                double t = (top.Z - basePt.Z - z) / Math.Max(1e-6, top.Z - basePt.Z);
                over = body.Covers(ix + (footX - ix) * t, z, hw);
            }
            if (!over) return null;
            double east = body.Clear(1, 0.3, body.Top, hw), west = body.Clear(-1, 0.3, body.Top, hw);
            int side = Math.Abs(towardX) > 0.35 ? Math.Sign(towardX) : (east <= west ? 1 : -1);
            return basePt.X + side * (side > 0 ? east : west);
        }

        /// <summary>FALLEN_WIRE_SHOCK_1 knockback direction (GPT pre-release C6). The preferred direction is straight away from the
        /// live end (<paramref name="awayX"/>, <paramref name="awayZ"/>, any length; zero = none); on a pawn mid-strand that runs
        /// ALONG the wire into the next contact cell, so the eight neighbours are tried in order of turn from it (0, +-45, +-90,
        /// +-135, 180 degrees) and the first whose first step <paramref name="free"/> accepts (standable, not itself on a live
        /// wire) wins: in practice the pawn is thrown off the wire sideways. Null when no neighbour is free.</summary>
        public static (int dx, int dz)? KnockbackDir(int awayX, int awayZ, int fallbackIndex, Func<int, int, bool> free)
        {
            int sx = Math.Sign(awayX), sz = Math.Sign(awayZ);
            int start = 0;
            if (sx == 0 && sz == 0) start = ((fallbackIndex % 8) + 8) % 8;
            else for (int i = 0; i < 8; i++) if (Ring8[i].dx == sx && Ring8[i].dz == sz) { start = i; break; }
            for (int t = 0; t < 8; t++)
            {
                int turn = t == 0 ? 0 : (t % 2 == 1 ? (t + 1) / 2 : -(t / 2));     // 0, +1, -1, +2, -2, +3, -3, +4
                var d = Ring8[((start + turn) % 8 + 8) % 8];
                if (free(d.dx, d.dz)) return d;
            }
            return null;
        }

        /// <summary>The eight neighbour steps in ring order (each 45 degrees from the last).</summary>
        public static readonly (int dx, int dz)[] Ring8 = { (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1) };

        /// <summary>Sideways gap between neighbouring fallen wires at the break (cells). PROVISIONAL.</summary>
        public const double FallenSpread = 1.15;

        // ------------------------------------------------------------------ explosion hit test (design 2.6)
        public static double ClosestT(P2 a, P2 b, P2 c)
        {
            double dx = b.X - a.X, dz = b.Z - a.Z, l2 = dx * dx + dz * dz;
            if (l2 < 1e-12) return 0;
            double t = ((c.X - a.X) * dx + (c.Z - a.Z) * dz) / l2;
            return Math.Max(0, Math.Min(1, t));
        }

        /// <summary>Does a blast of <paramref name="radius"/> at c reach the span's straight ground projection?</summary>
        public static bool SpanHit(P2 a, P2 b, P2 c, double radius) => P2.Dist(P2.Lerp(a, b, ClosestT(a, b, c)), c) <= radius;

        // ------------------------------------------------------------------ kinetic blasts sway, never cut (owner Q3, 2026-10-06)
        /// <summary>What a blast does to the spans it reaches: nothing, cut (wound them), or sway (a push wave, no wound).</summary>
        public enum BlastKind { None, Cut, Sway }

        /// <summary>
        /// The blast verdict. A kinetic blast (Kinetic Arms' RM_KineticBlastExtension marker) NEVER cuts: it sways when
        /// <paramref name="kineticSway"/> is on, otherwise does nothing. Every other harmful blast keeps the design 2.6
        /// rule: cut when the setting is on and the damage is positive.
        /// </summary>
        public static bool ExplodeWantsKinetic(string[] parts) => parts.Length > 4 && parts[4] == "kinetic";

        /// <summary>The probe's optional damage selector. Registered names are resolved by AerialProbe, never guessed.</summary>
        public static string ExplodeDamageName(string[] parts)
        {
            if (parts == null || (parts.Length != 4 && parts.Length != 5))
                throw new ArgumentException("explode expects x,z,r,dmg[,damageDefName|kinetic]");
            if (parts.Length == 4) return "Bomb";
            string name = parts[4];
            if (string.IsNullOrEmpty(name) || !((name[0] >= 'A' && name[0] <= 'Z') ||
                (name[0] >= 'a' && name[0] <= 'z') || name[0] == '_'))
                throw new ArgumentException("malformed damage defName");
            foreach (char ch in name)
                if (!((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') ||
                      (ch >= '0' && ch <= '9') || ch == '_'))
                    throw new ArgumentException("malformed damage defName");
            return name;
        }

        public static BlastKind BlastKindFor(bool harmsHealth, bool kinetic, double damage, bool explosionsCut, bool kineticSway)
        {
            if (!harmsHealth) return BlastKind.None;
            if (kinetic) return kineticSway ? BlastKind.Sway : BlastKind.None;
            return explosionsCut && damage > 0 ? BlastKind.Cut : BlastKind.None;
        }

        /// <summary>One span's answer to one blast: its hp after, whether it parted, and the sway kick (0..1) and side.</summary>
        public struct SpanBlast
        {
            public bool Hit, Cut;
            public double Hp, Kick;
            /// <summary>+1 / -1: which side of the span (along its left normal) the wave pushes it to; away from the blast.</summary>
            public int Side;
        }

        /// <summary>Weakest kick a span inside the radius gets (its far edge); the centre of the blast gives 1.</summary>
        public const double BlastKickFloor = 0.35;

        public static SpanBlast BlastSpan(P2 a, P2 b, P2 c, double radius, double hp, double damage, BlastKind kind)
        {
            var r = new SpanBlast { Hp = hp };
            if (kind == BlastKind.None || !SpanHit(a, b, c, radius)) return r;
            r.Hit = true;
            if (kind == BlastKind.Cut)
            {
                // design 2.6 "hp -= damage x falloff" (GSS_RESTRING_DECIDE_FREE_INSTANT_SPLICE, C13): vanilla's own explosion
                // falloff (Explosion.GetDamageAmountAt), full damage at the centre down to 20% at the edge of the radius
                r.Hp = hp - damage * BlastCutFalloff(P2.Dist(P2.Lerp(a, b, ClosestT(a, b, c)), c), radius);
                r.Cut = r.Hp <= 0;
                return r;
            }
            double d = P2.Dist(P2.Lerp(a, b, ClosestT(a, b, c)), c);
            r.Kick = radius > 1e-9 ? Math.Max(BlastKickFloor, Math.Min(1.0, 1.0 - d / radius)) : 1.0;
            double cross = (b.X - a.X) * (c.Z - a.Z) - (b.Z - a.Z) * (c.X - a.X);
            r.Side = cross > 0 ? -1 : 1; // blast on the left normal's side pushes the wire to the right, and back
            return r;
        }

        /// <summary>The share of a cutting blast's damage a span takes at distance <paramref name="d"/> from the centre:
        /// vanilla Explosion.GetDamageAmountAt's Lerp(1, 0.2, d / radius).</summary>
        public static double BlastCutFalloff(double d, double radius)
        {
            if (radius <= 1e-9) return 1.0;
            double t = Math.Max(0, Math.Min(1, d / radius));
            return 1.0 + (0.2 - 1.0) * t;
        }

        /// <summary>Design 2.6: re-stringing a cut span is a 300-tick pawn job, scaled by the worker's ConstructionSpeed.</summary>
        public const int RestringBaseTicks = 300;
        public static int RestringTicks(double constructionSpeed) => (int)Math.Ceiling(RestringBaseTicks / Math.Max(0.1, constructionSpeed));

        /// <summary>Does a pawn standing on a live fallen wire take the shock? Flesh, alive, not already knocked out, and NOT the
        /// colonist on the re-string job: design 2.6 sends him to the cut, where the live half lies, to handle that wire
        /// (GSS_RESTRING_DIAGNOSE_FIXER_GETS_ZAPPED, L1 2026-10-15: the fixer was knocked out 2/2).
        /// <paramref name="restringing"/> is true only for the worker on THAT job standing on a wire of the cut his job splices
        /// (<see cref="LayTouches"/> over that cut's fallen halves); any other live wire shocks him like anyone else.</summary>
        public static bool ShockTakes(bool flesh, bool dead, bool alreadyOut, bool restringing) => flesh && !dead && !alreadyOut && !restringing;

        /// <summary>Does cell (<paramref name="x"/>, <paramref name="z"/>) lie under the GROUNDED part of fallen cable
        /// <paramref name="l"/> (the same cells <see cref="GroundCells"/> gives the shock contacts)?</summary>
        public static bool LayTouches(FallenLay l, int x, int z)
        {
            foreach ((int x, int z) c in GroundCells(l))
                if (c.x == x && c.z == z) return true;
            return false;
        }

        /// <summary>How long a blast-swayed span keeps moving (game ticks, 3 s).</summary>
        public const int BlastSwayTicks = 180;
        /// <summary>Peak blast displacement as a multiple of the wind-sway amplitude (a push wave beats a breeze).</summary>
        public const double BlastSwayGain = 2.5;

        /// <summary>
        /// Perpendicular offset of a point at fraction t along a span <paramref name="ageTicks"/> after a kinetic blast:
        /// thrown to <paramref name="side"/> at once, then a decaying swing back and forth that is exactly 0 at both
        /// insulators and from <see cref="BlastSwayTicks"/> on. Deterministic in its arguments (game-tick clock).
        /// </summary>
        public static double BlastSway(double t, int ageTicks, double kick, int side, double amp, int seed)
        {
            if (t <= 0 || t >= 1 || ageTicks < 0 || ageTicks >= BlastSwayTicks || kick <= 0 || amp <= 0) return 0;
            double f = ageTicks / (double)BlastSwayTicks;
            double period = 40 + 10 * U(seed, 5); // ticks per swing, per span
            double decay = Math.Exp(-3 * f) * (1 - f);
            return side * amp * BlastSwayGain * kick * Math.Sin(Math.PI * t) * decay * Math.Cos(2 * Math.PI * ageTicks / period);
        }

        // ------------------------------------------------------------------ the one-way power tap (design 2.7)
        /// <summary>
        /// Energy (watt-days) the clamp takes from the victim net this tick: at most rate x k, at most what the victim
        /// has to give (its own raw gain this tick + stored battery energy), never negative; 0 when taps are off or the
        /// "victim" is our own net. rawGainPerTick and stored are the VICTIM's, read without the tap's own debit;
        /// k = CompPower.WattsToWattDaysPerTick.
        /// </summary>
        public static double TapStolenPerTick(double rateW, double rawGainPerTick, double stored, double k, bool sameNet, bool enabled)
        {
            // GPT review #21: !(x > 0) also rejects NaN; a non-finite rate or gain never reaches the power net
            if (!enabled || sameNet || !(rateW > 0) || double.IsInfinity(rateW) || double.IsNaN(rawGainPerTick) || double.IsNaN(stored)) return 0;
            double avail = rawGainPerTick + Math.Max(0, stored);
            if (avail <= 0) return 0;
            return Math.Min(rateW * k, avail);
        }

        /// <summary>GPT source read 2026-10-06 A1/A2: as above, but (A1) what other taps already took from this victim THIS
        /// tick is no longer on offer, so several taps share one surplus instead of each claiming all of it; and (A2) a
        /// clamp switched off or broken down (<paramref name="working"/> false) takes nothing at all.</summary>
        public static double TapStolenPerTick(double rateW, double rawGainPerTick, double stored, double k, bool sameNet, bool enabled,
                                              double takenThisTickByOthers, bool working)
        {
            if (!working) return 0;
            return TapStolenPerTick(rateW, rawGainPerTick - Math.Max(0, takenThisTickByOthers), stored, k, sameNet, enabled);
        }

        // ------------------------------------------------------------------ caught power theft (POWER_THEFT_BUILD_SLOW_GOODWILL_LEAK)
        /// <summary>Owner 2026-10-10: "If caught, steady goodwill drain (like living too close to a settlement)". Does this
        /// witness catch the clamp? Awake, not downed, not held by us, within sightRange cells (Euclidean), with line of sight.</summary>
        public static bool TheftSpotted(double dist, double sightRange, bool lineOfSight, bool awakeAndUp, bool heldByThief)
        {
            if (!(sightRange > 0) || double.IsNaN(dist) || heldByThief || !awakeAndUp || !lineOfSight) return false;
            return dist <= sightRange;
        }

        /// <summary>The steady leak: a caught clamp accrues the ticks it spent DRAINING (idle clamps accrue nothing) and is
        /// charged perDay goodwill for each whole day of draining, the remainder carried. Returns the goodwill change
        /// (zero or negative). perDay 0 or below charges nothing but still keeps time.</summary>
        public static int TheftGoodwillAccrue(ref int drainTicks, int ticks, bool draining, int perDay, int ticksPerDay)
        {
            if (!draining || ticks <= 0 || ticksPerDay <= 0) return 0;
            drainTicks += ticks;
            int days = drainTicks / ticksPerDay;
            if (days <= 0) return 0;
            drainTicks -= days * ticksPerDay;
            return perDay > 0 ? -days * perDay : 0;
        }

        /// <summary>Wire sway mode vs the game's plant-sway preference (WireSwayMode: 0 Auto, 1 CPU = Always, 2 Off): Auto
        /// sways only when the preference is on, Always regardless, Off never.</summary>
        public static bool WireSwayPrefAllows(int mode, bool plantSwayPref) => mode == 1 || (mode == 0 && plantSwayPref);

        // ------------------------------------------------------------------ the power-tap clamp's pose (v3 art, 2026-10-11)
        /// <summary>How far from the tap cell's centre, toward the bitten neighbour, the jaws close. Their cord's last
        /// <c>CordBuilder.CentroidApproach</c> (0.2) cell runs dead straight along the cardinal axis into the centre, so a
        /// bite inside that stretch lands on THEIR wire itself, never on the node where our cord meets it.</summary>
        public const double TapBiteInset = 0.12;

        /// <summary>
        /// Where and how the v3 clamp art (owner 2026-10-11: "it needs to look like it's clamped vertically DOWN onto the wire
        /// itself") is drawn. The art's bite is its canvas centre, the wire it grips runs along art +x, and the upright handles
        /// rise toward art +y (up-screen). So the jaws go on the bitten cord <see cref="TapBiteInset"/> in from the tap's centre,
        /// and the art turns only to lay its jaw axis along that cord: an east-west cord draws the art upright (angle 0,
        /// handles up-screen whichever side our cord comes from: the camera's own perspective of an upright clamp); a
        /// north-south cord turns it a quarter, its handles toward the side our cord is NOT on (east when ours is straight
        /// through). <paramref name="angleDeg"/> is a rotation about +y in Unity's AngleAxis sense, which takes art +x to
        /// (cos, -sin) and art +y to (sin, cos) in (x, z). <paramref name="jawAxis"/> / <paramref name="handles"/> are those two
        /// images, for checks.
        /// </summary>
        public static void TapClampPose(P2 home, P2 toVictim, P2 toOurs, out P2 bite, out double angleDeg, out P2 jawAxis, out P2 handles)
        {
            double dx = toVictim.X, dz = toVictim.Z;
            if (dx * dx + dz * dz < 1e-8) { dx = -toOurs.X; dz = -toOurs.Z; }
            if (dx * dx + dz * dz < 1e-8) dx = 1;
            P2 d = Math.Abs(dx) >= Math.Abs(dz) ? new P2(Math.Sign(dx), 0) : new P2(0, Math.Sign(dz));
            bite = new P2(home.X + d.X * TapBiteInset, home.Z + d.Z * TapBiteInset);
            if (d.Z == 0) angleDeg = 0;
            else angleDeg = toOurs.X > 1e-6 ? -90 : 90;
            double r = angleDeg * Math.PI / 180.0;
            jawAxis = new P2(Math.Round(Math.Cos(r), 9), Math.Round(-Math.Sin(r), 9));
            handles = new P2(Math.Round(Math.Sin(r), 9), Math.Round(Math.Cos(r), 9));
        }

        // ------------------------------------------------------------------ 0.4.0: safely retract broken wires (bar retract_broken_wires_job)
        /// <summary>Plan of what "Safely retract wires" clears on one pole: every fallen cord index and every Cut link
        /// partner ID, leaving Up, Planned, and Unlinking spans untouched.</summary>
        public sealed class RetractPlan
        {
            public List<int> CordIndices = new List<int>();
            public List<int> CutPartnerIds = new List<int>();
            public bool Any => CordIndices.Count > 0 || CutPartnerIds.Count > 0;
        }

        /// <summary>Show the "Safely retract wires" gizmo whenever the pole has any broken wire (any fallen cord lying
        /// on the ground or any Cut span), regardless of whether the far pole is in range, out of range, destroyed, or
        /// flown away.</summary>
        public static bool ShowRetractBrokenWires(IReadOnlyList<CordInfo> cords, IReadOnlyList<(int otherId, SpanState state)> links)
        {
            if (cords != null && cords.Count > 0) return true;
            if (links != null)
                for (int i = 0; i < links.Count; i++)
                    if (links[i].state == SpanState.Cut) return true;
            return false;
        }

        /// <summary>Select EVERY broken wire of this pole (all fallen cords + all Cut spans, whatever the far pole's
        /// range, existence, or map), while leaving Up, Planned, and Unlinking spans untouched.</summary>
        public static RetractPlan PlanRetract(IReadOnlyList<CordInfo> cords, IReadOnlyList<(int otherId, SpanState state)> links)
        {
            var plan = new RetractPlan();
            if (cords != null)
                for (int i = 0; i < cords.Count; i++) plan.CordIndices.Add(i);
            if (links != null)
                for (int i = 0; i < links.Count; i++)
                    if (links[i].state == SpanState.Cut) plan.CutPartnerIds.Add(links[i].otherId);
            return plan;
        }

        /// <summary>Scoped retract shock exemption: exempt ONLY the colonist whose current job is retracting THIS pole,
        /// and ONLY from wires belonging to THIS pole. Any live wire owned by another pole still shocks him.</summary>
        public static bool RetractExempt(bool isRetractingJob, int jobTargetAnchorId, int wireOwnerAnchorId) =>
            isRetractingJob && jobTargetAnchorId > 0 && jobTargetAnchorId == wireOwnerAnchorId;

        /// <summary>Construction ticks to safely retract <paramref name="brokenWireCount"/> broken wires at
        /// <paramref name="constructionSpeed"/> (minimum 30 ticks, ~120 ticks per wire at 1.0 speed).</summary>
        public static int RetractWorkTicks(int brokenWireCount, double constructionSpeed)
        {
            int n = Math.Max(1, brokenWireCount);
            double spd = Math.Max(0.1, constructionSpeed);
            return Math.Max(30, (int)Math.Round(120.0 * n / spd));
        }

        /// <summary>Polish (2026-11-24): rotate a snapped gravship wire's map offset (dx, dz) by quarter-turn steps
        /// clockwise (Rot4 delta = (landRot - launchRot + 4) % 4) so the stump points the right way when a gravship
        /// lands turned.</summary>
        public static (int dx, int dz) RotateOffset(int dx, int dz, int rotStepsCw)
        {
            int r = ((rotStepsCw % 4) + 4) % 4;
            switch (r)
            {
                case 1: return (dz, -dx);
                case 2: return (-dx, -dz);
                case 3: return (-dz, dx);
                default: return (dx, dz);
            }
        }
    }
}
