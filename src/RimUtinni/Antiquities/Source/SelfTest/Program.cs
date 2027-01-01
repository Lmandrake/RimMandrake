using System;
using System.Globalization;
using RimMandrake.Utinni.Antiquities;

// Arguments: speed cap fullPointsPerDay pulseTicks baseShare... ; prints, for each base share, the points of one day that is
// made of pulses. selftest_ship_research.py gives the numbers that the mod ships and judges the answer.
internal static class Program
{
    private static int Main(string[] args)
    {
        var inv = CultureInfo.InvariantCulture;
        float speed = float.Parse(args[0], inv), cap = float.Parse(args[1], inv), full = float.Parse(args[2], inv);
        int pulse = int.Parse(args[3], inv);
        for (int i = 4; i < args.Length; i++)
        {
            float share = ShipResearchKernel.Share(float.Parse(args[i], inv), speed, cap), day = 0f;
            for (int t = 0; t < ShipResearchKernel.TicksPerDay; t += pulse) day += ShipResearchKernel.Points(share, full, pulse);
            Console.WriteLine(day.ToString("F3", inv));
        }
        return 0;
    }
}
