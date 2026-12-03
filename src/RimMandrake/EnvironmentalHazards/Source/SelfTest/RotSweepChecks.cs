// RIMMANDRAKE_ISOLATE_GAME_FREEZES_SMALLEST_LIST_BEYOND_ONE_MOD: properties of ../RM_RotSweepKernel.cs (the production
// schedule of the accelerated-rot sweep). Family "rotsweep". Over one period, the tick phases cover each thing exactly
// once (the rot rate per thing is unchanged), no one tick handles more than its share, ceil(count / interval), and a run
// of costly things in the list is spread too: no tick handles more than its share of the run.
// The share is the freeze guard: live 2026-12-03, one tick that handled all 41,460 things of an RM_TheRot map took
// 185-475 ms. Counts: the edges (0, 1, interval-1, interval, interval+1), the measured map, and a map twice that size.
using System;
using System.Collections.Generic;

namespace RimMandrake.EnvironmentalHazards.SelfTest
{
    internal static class RotSweepChecks
    {
        public static int Cases;

        public static bool Run(string only)
        {
            if (only != null && only != "rotsweep") return true;
            bool ok = true;
            int[] intervals = { 1, 2, 250 };
            int[] counts = { 0, 1, 2, 249, 250, 251, 499, 500, 3573, 41460, 82920 };
            foreach (int interval in intervals)
            {
                foreach (int count in counts)
                {
                    Cases++;
                    int share = (count + interval - 1) / interval;
                    int[] seen = new int[Math.Max(1, count)];
                    int biggest = 0;
                    for (int phase = 0; phase < interval; phase++)
                    {
                        int handled = 0;
                        for (int i = RM_RotSweepKernel.First(count, phase, interval); i < count; i += interval)
                        {
                            if (i < 0)
                            {
                                Console.WriteLine("FAIL rotsweep count=" + count + " interval=" + interval + " phase=" + phase + ": index " + i + " out of range");
                                ok = false;
                                break;
                            }
                            seen[i]++;
                            handled++;
                        }
                        biggest = Math.Max(biggest, handled);
                    }
                    for (int i = 0; i < count; i++)
                    {
                        if (seen[i] != 1)
                        {
                            Console.WriteLine("FAIL rotsweep count=" + count + " interval=" + interval + ": thing " + i + " handled " + seen[i] + " times a period, want 1");
                            ok = false;
                            break;
                        }
                    }
                    if (biggest > share)
                    {
                        Console.WriteLine("FAIL rotsweep count=" + count + " interval=" + interval + ": one tick handles " + biggest + " things, more than its share " + share);
                        ok = false;
                    }
                }
            }
            foreach (int phase in new[] { -1, 250, 251 })
            {
                Cases++;
                if (RM_RotSweepKernel.First(41460, phase, 250) < 41460)
                {
                    Console.WriteLine("FAIL rotsweep: phase " + phase + " is outside the period and must handle nothing");
                    ok = false;
                }
            }
            // A run of costly things (map-gen filth lies in spawn order, so it comes in long runs) is spread over the
            // period: no tick handles more than its share of the run. Live 2026-12-03, contiguous slices of the same
            // period still made a 32.9 ms tick on a fresh RM_TheRot map (1,248 filth), at 0.5 ms a thinned filth. The
            // check must catch that schedule: it runs on a planted contiguous schedule too, and must fail there.
            Func<int, int, List<int>> kernel = (count, phase) =>
            {
                var l = new List<int>();
                for (int i = RM_RotSweepKernel.First(count, phase, 250); i < count; i += 250) l.Add(i);
                return l;
            };
            Func<int, int, List<int>> contiguous = (count, phase) =>
            {
                var l = new List<int>();
                for (int i = (int)((long)count * phase / 250); i < (int)((long)count * (phase + 1) / 250); i++) l.Add(i);
                return l;
            };
            string planted = RunSpread(contiguous);
            Cases++;
            if (planted == null)
            {
                Console.WriteLine("FAIL rotsweep: the run-spread check passed a contiguous schedule; it cannot see a clustered run");
                ok = false;
            }
            string real = RunSpread(kernel);
            Cases++;
            if (real != null)
            {
                Console.WriteLine("FAIL rotsweep: " + real);
                ok = false;
            }
            Console.WriteLine("  rotsweep: " + Cases + " cases " + (ok ? "ok" : "FAIL"));
            return ok;
        }

        // null when no tick phase of `schedule` handles more than its share of any run; else the first breach.
        private static string RunSpread(Func<int, int, List<int>> schedule)
        {
            foreach (int count in new[] { 41460, 82920 })
            {
                foreach (int run in new[] { 250, 1248, 3573 })
                {
                    foreach (int at in new[] { 0, 7, count / 2, count - run })
                    {
                        int share = (run + 250 - 1) / 250;
                        for (int phase = 0; phase < 250; phase++)
                        {
                            int inRun = 0;
                            foreach (int i in schedule(count, phase))
                            {
                                if (i >= at && i < at + run) inRun++;
                            }
                            if (inRun > share)
                            {
                                return "count=" + count + ": a run of " + run + " costly things at " + at + " puts " + inRun
                                    + " in tick phase " + phase + ", more than its share " + share;
                            }
                        }
                    }
                }
            }
            return null;
        }
    }
}
