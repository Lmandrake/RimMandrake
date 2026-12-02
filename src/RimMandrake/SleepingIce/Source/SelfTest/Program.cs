// SleepingIce offline fuzz entry. Knobs (forwarded by selftest_sleepingice_fuzz.py): --fuzz-scale F (multiplies every case
// count, 0 skips), --fuzz-seed N (replay one seed of every family), --fuzz-only NAME (dial|source|breach|crack|edge|icepath).
using System;

namespace RimMandrake.SleepingIce.SelfTest
{
    internal static class Program
    {
        private static int Main(string[] args)
        {
            double scale = 1;
            int i = Array.IndexOf(args, "--fuzz-scale");
            if (i >= 0) scale = double.Parse(args[i + 1], System.Globalization.CultureInfo.InvariantCulture);
            int? one = null;
            i = Array.IndexOf(args, "--fuzz-seed");
            if (i >= 0) one = int.Parse(args[i + 1]);
            string only = null;
            i = Array.IndexOf(args, "--fuzz-only");
            if (i >= 0) only = args[i + 1];
            bool butcheryPassed = TelluroxButcheryTest.Run();
            return SleepingIceFuzz.Run(scale, one, only) && butcheryPassed ? 0 : 1;
        }
    }
}
