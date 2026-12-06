// Two families of the WreckedMachines fuzz (WreckedFuzz.Run):
//   autofarmer  row plan_autofarmer_kludged_speed: the factory mod's autofarmer has no processor comp, so its level's ratio is applied to
//               the travel of its harvester head (RM_WreckedMachinesKernel.AutofarmerOffset, called from Patch_AutofarmerSpeed). The fake
//               game below is the donor's own movement, restated from VanillaFurnitureExpandedFactory.Building_Autofarmer.Tick (1.6
//               assembly, ilspycmd, D:\ClaudeWork\rimmandrake\decomp\VFEFactory_live, read 2026-12-05): per tick the head moves 1/n of
//               a row (n = 60, 180, 240 or 420 by the harvest and sow toggles going forward; 60 going back), a row is worked when the head
//               first passes it, the run turns at the zone's far end and ends at 0. Range: zone 3..30 (the gizmo's limits), the four
//               toggle states, the ratios of the sliders (Kludged 0.05..0.6, Refurbished 0.5..0.95) and the hand-edited edges 0, NaN, 1
//               and below 0 (through Normalize), and the Original (ratio 1). Left out: a hand-edited Kludged ratio strictly between 0 and
//               0.05 (below the slider: a cycle there takes over 20 times the Original's and float steps of 1e-6 near a 30-row zone's
//               end lose precision; the head still moves and turns);  power cuts and obstruction (they stop the head; a tick that does not move it is left alone) and the offload phase (no movement).
//               Bars: a run at ratio r takes the ideal travel time / r, within 3 head steps of rounding and 0.5% of float drift;
//               every row is worked once per run; the head never leaves [0, zone + one step]; ratio 1, 0 or NaN changes nothing.
//   lift        row plan_lift_as_data (rule R_lift): who may lift a wreck is data on the def (RM_WreckedMachinesKernel.LiftAllows). As
//               shipped (liftByAnyone) every pawn may; a narrowing names races, xenotypes or pawn kinds and allows exactly the pawns that
//               match one name; a narrowing that names nothing narrows nothing (so no data leaves a wreck that no pawn can lift); adding
//               a name to a rule that names one already never takes a pawn away.
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.WreckedMachines;

namespace RimMandrake.WreckedMachines.SelfTest
{
    internal static class AutofarmerLiftFuzz
    {
        public static long ScaledCycles, OriginalCycles, Narrowed, Excluded;
        public static double WorstDrift, WorstSteps;
        public const double DriftLimit = 0.005;
        private static void Check(bool ok, string msg) { if (!ok) throw new Exception(msg); }

        private enum St { Idle, Fwd, Back }

        /// <summary>One run of the head out and back, with our step applied as Patch_AutofarmerSpeed applies it. -> ticks, rows worked.</summary>
        private static (int ticks, int[] worked, float maxOff, float minOff) Cycle(int zone, float n, float ratio)
        {
            St st = St.Fwd;
            float off = 0f;
            int last = 0, ticks = 0;
            var worked = new int[zone + 1];
            float maxOff = 0f, minOff = 0f;
            while (st != St.Idle)
            {
                Check(++ticks < 10_000_000, $"the head never came home (zone {zone}, n {n}, ratio {ratio})");
                float before = off;
                // the donor's tick (Building_Autofarmer.Tick, moving part)
                float step = 1f / (st == St.Fwd ? n : 60f);
                if (st == St.Fwd)
                {
                    off += step;
                    int row = (int)Math.Floor(off);
                    if (row > last && row <= zone) { worked[row]++; last = row; }
                    if (off >= zone) st = St.Back;
                }
                else
                {
                    off -= step;
                    if (off <= 0f) { off = 0f; last = 0; st = St.Idle; }
                }
                // ours
                off = RM_WreckedMachinesKernel.AutofarmerOffset(before, off, ratio, st != St.Idle);
                maxOff = Math.Max(maxOff, off);
                minOff = Math.Min(minOff, off);
            }
            return (ticks, worked, maxOff, minOff);
        }

        public static List<string> Autofarmer(int cases, int seed0)
        {
            var fails = new List<string>();
            float[] ns = { 60f, 180f, 240f, 420f };
            for (int c = 0; c < cases; c++)
            {
                int seed = seed0 + c; var r = new Random(seed); WreckedFuzz.Cases++;
                try
                {
                    int zone = r.Next(3, 31);
                    float n = ns[r.Next(ns.Length)];
                    // a ratio the ladder holds from the slider (kludged 0.05..0.6), and now and then a hand-edited edge (0, NaN, 1, a
                    // negative, the top), all through Normalize
                    float raw = r.Next(8) == 0 ? (new[] { 0f, float.NaN, 1f, -0.5f, 0.6f, 0.05f })[r.Next(6)] : 0.05f + (float)r.NextDouble() * 0.55f;
                    var lad = RM_WreckedMachinesKernel.Normalize((float)r.NextDouble() * 0.05f, raw, 0.5f + (float)r.NextDouble() * 0.45f);
                    float ratio = r.Next(3) == 0 ? lad.refurbished : r.Next(10) == 0 ? (float)(new[] { 1f, 0f, float.NaN })[r.Next(3)] : lad.kludged;

                    var orig = Cycle(zone, n, 1f);
                    var ours = Cycle(zone, n, ratio);
                    WreckedFuzz.Steps += orig.ticks + ours.ticks;
                    bool scales = ratio > 0f && ratio < 1f;
                    if (scales)
                    {
                        ScaledCycles++;
                        // the speed read: ticks of our run against the ideal travel time at ratio r, (zone x n out + zone x 60 back) / r.
                        // Limits: 3 head steps of whole-tick rounding (one at each end of the run and one at the turn, each worth up to
                        // 1 / r ticks: the donor's own 3-row run takes 363 ticks for an ideal 360), plus float32 drift of the head's
                        // position over a long run, at most DriftLimit of the run (worst values printed).
                        double ideal = (zone * n + zone * 60.0) / ratio, origIdeal = zone * n + zone * 60.0;
                        double drift = Math.Max(0, Math.Abs(ours.ticks - ideal) - 3.0 / ratio) / ideal;
                        if (drift > WorstDrift) WorstDrift = drift;
                        double whole = Math.Abs(ours.ticks - ideal) * ratio;
                        if (whole > WorstSteps) WorstSteps = whole;
                        Check(drift <= DriftLimit,
                            $"zone {zone} n {n} ratio {ratio}: a run took {ours.ticks} ticks, the ideal at the ratio is {ideal:F1} (the Original's {orig.ticks} for {origIdeal}): off by {drift:P3} beyond 3 steps (limit {DriftLimit:P1})");
                    }
                    else
                    {
                        OriginalCycles++;
                        Check(ours.ticks == orig.ticks, $"ratio {ratio} is not scaled, yet the cycle took {ours.ticks} ticks against {orig.ticks}");
                    }
                    for (int row = 1; row <= zone; row++)
                        Check(ours.worked[row] == 1, $"zone {zone} n {n} ratio {ratio}: row {row} worked {ours.worked[row]} times in one run");
                    Check(ours.minOff >= 0f, $"the head went behind the machine ({ours.minOff})");
                    Check(ours.maxOff <= zone + 1f / 60f + 1e-4f, $"the head went past the zone's end ({ours.maxOff} of {zone})");

                    // the step function alone: no movement, a state change, and an unscaled ratio leave the donor's value
                    float b = (float)r.NextDouble() * zone, a = b + (float)(r.NextDouble() - 0.5) / 30f;
                    Check(RM_WreckedMachinesKernel.AutofarmerOffset(b, a, ratio, false) == a, "the step that ended the run was scaled");
                    Check(RM_WreckedMachinesKernel.AutofarmerOffset(b, b, ratio, true) == b, "a head that did not move was moved");
                    if (!scales) Check(RM_WreckedMachinesKernel.AutofarmerOffset(b, a, ratio, true) == a, $"ratio {ratio} scaled a step");
                    else
                    {
                        float got = RM_WreckedMachinesKernel.AutofarmerOffset(b, a, ratio, true);
                        Check(Math.Abs((got - b) - (a - b) * ratio) <= 1e-5f, $"a step of {a - b} at ratio {ratio} became {got - b}");
                    }
                }
                catch (Exception e) { fails.Add($"autofarmer seed {seed}: {e.Message}"); }
            }
            return fails;
        }

        private static readonly string[] Races = { "Human", "Jawa", "Mech_Lifter", "Muffalo", "Alien_X" };
        private static readonly string[] Xenos = { "Baseliner", "Neanderthal", "Hussar", "Jawa_Xeno", null };
        private static readonly string[] Kinds = { "Colonist", "Jawa_Scavenger", "Mech_Hauler", "Villager", null };

        private static List<string> Pick(Random r, string[] from)
        {
            var l = new List<string>();
            int k = r.Next(0, 3);
            for (int i = 0; i < k; i++) { string s = from[r.Next(from.Length)]; if (s != null && !l.Contains(s)) l.Add(s); }
            return r.Next(10) == 0 ? null : l;
        }

        public static List<string> Lift(int cases, int seed0)
        {
            var fails = new List<string>();
            for (int c = 0; c < cases; c++)
            {
                int seed = seed0 + c; var r = new Random(seed); WreckedFuzz.Cases++;
                try
                {
                    bool anyone = r.Next(3) == 0;
                    List<string> races = Pick(r, Races), xenos = Pick(r, Xenos), kinds = Pick(r, Kinds);
                    bool names = (races?.Count ?? 0) + (xenos?.Count ?? 0) + (kinds?.Count ?? 0) > 0;
                    int allowedPawns = 0, pawns = 0;
                    foreach (string race in Races.Concat(new string[] { null }))
                        foreach (string xeno in Xenos)
                            foreach (string kind in Kinds)
                            {
                                WreckedFuzz.Steps++; pawns++;
                                bool got = RM_WreckedMachinesKernel.LiftAllows(anyone, races, xenos, kinds, race, xeno, kind);
                                bool want = anyone || !names
                                    || (race != null && races != null && races.Contains(race))
                                    || (xeno != null && xenos != null && xenos.Contains(xeno))
                                    || (kind != null && kinds != null && kinds.Contains(kind));
                                Check(got == want, $"anyone {anyone}, races [{J(races)}], xenotypes [{J(xenos)}], kinds [{J(kinds)}]: pawn ({race}, {xeno}, {kind}) allowed {got}, want {want}");
                                if (got) allowedPawns++;
                                else Excluded++;
                                // adding a name never takes a pawn away
                                // (a rule that names nobody narrows nothing, so the first name does narrow: read only once one is named)
                                if (got && races != null && (names || anyone))
                                {
                                    var more = new List<string>(races) { "Added_" + seed };
                                    Check(RM_WreckedMachinesKernel.LiftAllows(anyone, more, xenos, kinds, race, xeno, kind), "adding a race name took a pawn away");
                                }
                            }
                    if (!anyone && names) Narrowed++;
                    Check(allowedPawns > 0 || (names && !anyone), "a rule that names nobody allowed nobody");
                    if (!names || anyone) Check(allowedPawns == pawns, "the shipped rule (any pawn) refused a pawn");
                }
                catch (Exception e) { fails.Add($"lift seed {seed}: {e.Message}"); }
            }
            return fails;
        }

        private static string J(List<string> l) => l == null ? "null" : string.Join(",", l);
    }
}
