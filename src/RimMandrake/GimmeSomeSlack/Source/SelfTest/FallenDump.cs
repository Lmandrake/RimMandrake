// The shipped fallen wire as JSON, for a picture (GimmeSomeSlack/tools/fallen_hang_sweep.py): `--fallen-dump OUT.json` lays every wire
// of the sweep with AerialMath.LayFallenStrands (the code the game runs) and writes its points, its touchdown and its case. The owner's
// walk of 2026-12-15 called the shape these points drew "ridiculous"; this is how a fallen wire is looked at before the game is.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using RimMandrake.GimmeSomeSlack.Aerial;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class FallenDump
    {
        private static string F(double d) => d.ToString("0.#######", CultureInfo.InvariantCulture);

        /// <summary>The sweep: 8 compass directions, short and long breaks, a lamp mast's and a pole's insulator height, 3 strands, on open
        /// ground and with a wall across the fall half way out.</summary>
        internal static int Run(string path)
        {
            // The offline build omits Unity materials. The Python check verifies these inputs against WidthOf.
            var sb = new StringBuilder("{\"widths\":[");
            foreach (float span in new[] { 0.095f, 0.0665f })
            {
                sb.Append('[').Append(F(span)).Append(',').Append(F(AerialMath.FallenWidth(span))).Append("],");
            }
            sb.Length--;
            sb.Append("],\"cases\":[");
            bool first = true;
            double[] lengths = { 2.5, 4.0, 8.0, 14.0 };
            double[] heights = { 1.9, 3.22 };
            for (int dir = 0; dir < 8; dir++)
                foreach (double len in lengths)
                    foreach (double ht in heights)
                        foreach (bool wall in new[] { false, true })
                        {
                            if (wall && len < 3) continue;
                            double a = dir * Math.PI / 4, cx = Math.Cos(a), cz = Math.Sin(a);
                            var basePt = new P2(40.5, 40.5);
                            var tips = new List<P2> { new P2(40.5 - 0.3, 40.5 + ht), new P2(40.5, 40.5 + ht), new P2(40.5 + 0.3, 40.5 + ht) };
                            var brk = new P2(40.5 + len * cx, 40.5 + len * cz);
                            int wx = (int)Math.Floor(40.5 + 0.5 * len * cx), wz = (int)Math.Floor(40.5 + 0.5 * len * cz);
                            bool alongX = Math.Abs(cx) >= Math.Abs(cz);
                            Func<int, int, bool> walk = !wall ? (x, z) => true : (Func<int, int, bool>)((x, z) =>
                                (alongX ? x != wx || Math.Abs(z - wz) > 2 : z != wz || Math.Abs(x - wx) > 2));
                            List<FallenLay> lays = AerialMath.LayFallenStrands(tips, basePt, brk, len * 1.05, 131 + dir, 3, walk);
                            if (!first) sb.Append(',');
                            first = false;
                            sb.Append("{\"dir\":").Append(dir).Append(",\"len\":").Append(F(len)).Append(",\"ht\":").Append(F(ht))
                              .Append(",\"wall\":").Append(wall ? "true" : "false").Append(",\"base\":[").Append(F(basePt.X)).Append(',').Append(F(basePt.Z))
                              .Append("],\"brk\":[").Append(F(brk.X)).Append(',').Append(F(brk.Z)).Append("],\"blocked\":[");
                            var bl = new List<string>();
                            if (wall)
                                for (int x = 30; x < 56; x++)
                                    for (int z = 30; z < 56; z++)
                                        if (!walk(x, z)) bl.Add("[" + x + "," + z + "]");
                            sb.Append(string.Join(",", bl)).Append("],\"tips\":[");
                            sb.Append(string.Join(",", tips.ConvertAll(t => "[" + F(t.X) + "," + F(t.Z) + "]"))).Append("],\"lays\":[");
                            for (int i = 0; i < lays.Count; i++)
                            {
                                if (i > 0) sb.Append(',');
                                FallenLay l = lays[i];
                                sb.Append("{\"groundFrom\":").Append(l.GroundFrom).Append(",\"blockedLay\":").Append(l.Blocked ? "true" : "false").Append(",\"pts\":[");
                                for (int j = 0; j < l.Pts.Count; j++)
                                {
                                    if (j > 0) sb.Append(',');
                                    sb.Append('[').Append(F(l.Pts[j].X)).Append(',').Append(F(l.Pts[j].Z)).Append(']');
                                }
                                sb.Append("]}");
                            }
                            sb.Append("]}");
                        }
            // the walk's Station 8: a Scrapper pole's seated insulators, a short break east and west (WalkFaultChecks, short cut wires)
            foreach (bool goEast in new[] { true, false })
                for (int seed = 1; seed <= 20; seed++)
                {
                    var basePt = goEast ? new P2(158.5, 119.5) : new P2(165.5, 119.5);
                    var brk = new P2(162.0, 119.5);
                    var tips = new List<P2>
                    {
                        AerialMath.SeatOnInsulator(new P2(basePt.X - 0.535, basePt.Z + 3.297), "Scrapper", 0),
                        AerialMath.SeatOnInsulator(new P2(basePt.X + 0.158, basePt.Z + 3.172), "Scrapper", 1),
                        AerialMath.SeatOnInsulator(new P2(basePt.X + 0.613, basePt.Z + 3.148), "Scrapper", 2),
                    };
                    List<FallenLay> lays = AerialMath.LayFallenStrands(tips, basePt, brk, 3.68, seed * 61, 3, (x, z) => true);
                    sb.Append(",{\"dir\":").Append(goEast ? 0 : 4).Append(",\"len\":3.5,\"ht\":3.2,\"wall\":false,\"station\":8,\"seed\":").Append(seed)
                      .Append(",\"base\":[").Append(F(basePt.X)).Append(',').Append(F(basePt.Z)).Append("],\"brk\":[").Append(F(brk.X)).Append(',').Append(F(brk.Z))
                      .Append("],\"blocked\":[],\"tips\":[").Append(string.Join(",", tips.ConvertAll(t => "[" + F(t.X) + "," + F(t.Z) + "]"))).Append("],\"lays\":[");
                    for (int i = 0; i < lays.Count; i++)
                    {
                        if (i > 0) sb.Append(',');
                        sb.Append("{\"groundFrom\":").Append(lays[i].GroundFrom).Append(",\"blockedLay\":false,\"pts\":[");
                        sb.Append(string.Join(",", lays[i].Pts.ConvertAll(q => "[" + F(q.X) + "," + F(q.Z) + "]"))).Append("]}");
                    }
                    sb.Append("]}");
                }
            sb.Append("]}");
            File.WriteAllText(path, sb.ToString());
            Console.WriteLine("fallen dump written to " + path);
            return 0;
        }
    }
}
