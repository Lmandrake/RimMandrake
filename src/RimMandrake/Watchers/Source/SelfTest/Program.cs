// Watchers offline fuzz entry. Knobs: --fuzz-scale F (multiplies every case count, 0 skips), --fuzz-seed N (replay one seed of every
// family), --fuzz-only NAME (step|scan|gates|config|cues|death|alarm|stalk|eye).
using System;

namespace RimMandrake.Watchers.SelfTest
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
            bool eye = only != null && only != "eye" || WatcherEyeFuzz.Run();
            if (only == "eye") return eye ? 0 : 1;
            return WatcherFuzz.Run(scale, one, only) && eye ? 0 : 1;
        }
    }
}
