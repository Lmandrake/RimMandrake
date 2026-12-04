// T_SWITCH_EXIT_STRAIGHT_OFFLINE (RIMMANDRAKE_STRAIGHTEN_SLACK_SWITCH_CORD_EXIT_HIS_STATION_THREE; the owner on ArchBig 1.7, 2026-12-04, walk station 3,
// ground cords, Modern): "defect station 3: cord angle emerges misaligned with a cord stump in the art."
// The bar: a cord leaves a power switch's stub straight out of it, as it leaves a wall plug (WallPlugChecks). Read where the cord passes the stub's
// tip, over the next SlopeChord (0.08 cell, about one cord's width): within MaxDeg of the stub's axis. MaxDeg 3, the wall plug's figure and its
// derivation: over the chord the cord's middle then strays 0.004 cell, half a screen pixel at 110 px a cell (his zoom). The rule at every stub
// (StubJoins, 12 degrees) is the looser one; his station-3 cord passed it at about 6-7 degrees.
//
// The scenes, and the range of situations they cover:
//   stations 1-4   the owner's review map as the live probe dumped it (owner_look_20261116.json): each look's in-line switch, its two cords;
//   region         KinkChecks.StationWorld: the same build made in code over seeds, pile size, battery lead, lamp place, wall on or off and pile look
//                  (strips or boxes): the in-line switch's west cord (from the pile's run) and east cord (to the cut run past it), and the lamp's lead.
// Left out: a switch whose cord dives (its end is in the wall or the water, read by the hole rules), a switch with no cord (bare stubs are not drawn).
// Red on the parent (2026-12-04): station 3 5.9 deg at the east stub (lay nub), the region 152 of 768 over 3 deg (worst 100.5, the nub read at the wrong stub);
// red again on the planted fault that drops OnSwitchAxis (version/evidence/red_seen.json).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text.Json;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class SwitchExitChecks
    {
        public const double MaxDeg = WallPlugChecks.MaxDeg;

        internal sealed class Read
        {
            public int Scenes, Cords, JoinedStubs, Slant;
            public double WorstDeg;
            public readonly List<double> Degs = new List<double>();
            public readonly List<string> Bad = new List<string>();
        }

        private static string F(double d) => d.ToString("0.0", CultureInfo.InvariantCulture);

        /// <summary>Every cord end at a power switch's stub in a built scene (optionally inside a rect).</summary>
        internal static void Take(Read r, CordWorld w, List<LaidPiece> ps, BuildOptions opt, string name,
                                  double x0 = double.MinValue, double z0 = double.MinValue, double x1 = double.MaxValue, double z1 = double.MaxValue)
        {
            r.Scenes++;
            List<StubArt.Stub> stubs = StubArt.Of(w, ps, opt).Where(s => s.Kind == "switch" && s.T.X >= x0 && s.T.X <= x1 && s.T.Z >= z0 && s.T.Z <= z1).ToList();
            if (stubs.Count == 0) return;
            var joined = new HashSet<StubArt.Stub>();
            foreach (LaidPiece p in ps)
                foreach (CordStrand s in p.Strands)
                {
                    if (s.OverFace || s.Lifted || s.Pts == null || s.Pts.Count < 2) continue;
                    foreach (bool atStart in new[] { true, false })
                    {
                        if (atStart ? s.DiveA : s.DiveB) continue;
                        StubArt.Stub st = StubJoins.StubFor(stubs, s.Pts, atStart, out V2 q, out V2 h);
                        if (st == null) continue;
                        double deg = Math.Acos(Math.Max(-1, Math.Min(1, h.X * st.U.X + h.Z * st.U.Z))) * 180 / Math.PI;
                        if (joined.Add(st)) r.JoinedStubs++;
                        r.Cords++; r.Degs.Add(deg);
                        r.WorstDeg = Math.Max(r.WorstDeg, deg);
                        if (deg > MaxDeg)
                        {
                            r.Slant++;
                            r.Bad.Add($"{name} {st.Piece} stub ({st.U.X:0},{st.U.Z:0}) cord {p.EndA}|{p.EndB}: leaves {F(deg)} deg off the stub's axis (lay {s.Lay}, {Geo.Length(s.Pts):0.00} cells)");
                        }
                    }
                }
        }

        private static readonly (string name, int x0, int z0, int x1, int z1)[] Stations =
        {
            ("station 1 (Scrapper)", 141, 41, 159, 50), ("station 2 (Industrial)", 165, 41, 183, 50),
            ("station 3 (Modern, his walk 2026-12-04)", 189, 41, 207, 50), ("station 4 (Futuristic)", 213, 41, 231, 50),
        };

        internal static Read Measure(int seeds, out int worlds, Action<string, Read> each = null)
        {
            var all = new Read();
            using (JsonDocument doc = JsonDocument.Parse(System.IO.File.ReadAllText(System.IO.Path.Combine(AppContext.BaseDirectory, "owner_look_20261116.json"))))
            {
                CordWorld w = LabWorld.Read(doc.RootElement, out BuildOptions opt, out HashSet<Cell> live);
                var builder = new CordBuilder();
                List<LaidPiece> ps = builder.Build(w, opt, c => live.Contains(c));
                CheckSwitchNubs(builder.Graph, opt);
                foreach (var st in Stations)
                {
                    var r = new Read();
                    Take(r, w, ps, opt, st.name, st.x0, st.z0, st.x1, st.z1);
                    Program.Check(r.JoinedStubs == 2,
                        $"switch exit: {st.name}: found cord joins at {r.JoinedStubs} of 2 expected switch stubs");
                    each?.Invoke(st.name, r);
                    Merge(all, r);
                }
            }
            var region = new Read();
            worlds = 0;
            foreach (int seed in Enumerable.Range(1, seeds))
                foreach (var (tw, th) in new[] { (3, 3), (4, 3), (3, 4), (4, 4) })
                    foreach (int blead in new[] { 1, 3 })
                        foreach (var (ldz, ldx) in new[] { (3, 0), (2, 2) })
                            foreach (bool wall in new[] { true, false })
                                foreach (bool strips in new[] { true, false })
                                {
                                    string json = KinkChecks.StationWorld(seed, tw, th, blead, ldz, ldx, wall, strips);
                                    if (json == null) continue;
                                    using JsonDocument doc = JsonDocument.Parse(json);
                                    CordWorld w = LabWorld.Read(doc.RootElement, out BuildOptions opt, out HashSet<Cell> live);
                                    List<LaidPiece> ps = new CordBuilder().Build(w, opt, c => live.Contains(c));
                                    Take(region, w, ps, opt, "s" + seed + "_t" + tw + "x" + th + "_b" + blead + "_l" + ldz + ldx + "_w" + (wall ? 1 : 0) + (strips ? "_strips" : "_boxes"));
                                    worlds++;
                                }
            each?.Invoke("region round station 3 (" + worlds + " worlds)", region);
            Merge(all, region);
            return all;
        }

        private static void CheckSwitchNubs(CordGraph graph, BuildOptions opt)
        {
            int read = 0, bent = 0;
            foreach (CordEdge edge in graph.CordEdges())
            {
                MachineInfo sw = graph.Nodes[edge.A].Machine ?? graph.Nodes[edge.B].Machine;
                if (sw == null || !sw.SidePorts) continue;
                var points = CordBuilder.StripNub(graph, edge, opt);
                if (points == null) continue;
                V2 chord = (points[points.Count - 1] - points[0]).Norm();
                read++;
                if (points.Zip(points.Skip(1), (a, b) => (b - a).Norm())
                    .Any(dir => dir.X * chord.X + dir.Z * chord.Z < Math.Cos(MaxDeg * Math.PI / 180)))
                    bent++;
            }
            Program.Check(read > 0 && bent == 0,
                $"switch exit: short captive leads approach on their switch axis ({bent} bent of {read})");
        }

        private static void Merge(Read into, Read r)
        {
            into.Scenes += r.Scenes; into.Cords += r.Cords; into.Slant += r.Slant; into.WorstDeg = Math.Max(into.WorstDeg, r.WorstDeg);
            into.Degs.AddRange(r.Degs); into.Bad.AddRange(r.Bad);
        }

        private static string Spread(Read r)
        {
            if (r.Degs.Count == 0) return "no cords";
            var d = r.Degs.OrderBy(x => x).ToList();
            return $"median {F(d[d.Count / 2])}, p90 {F(d[(int)Math.Ceiling(0.9 * (d.Count - 1))])}, worst {F(d[d.Count - 1])} deg";
        }

        /// <summary>T_CORE entry: every cord at a switch stub leaves it straight (2 seeds in T_CORE, <paramref name="seeds"/> with --switchexit-only).</summary>
        internal static void Run(int seeds = 2)
        {
            Read all = Measure(seeds, out int worlds, (name, r) =>
            {
                Console.WriteLine($"switch exit: {name}: {r.Cords} cords at switch stubs, {r.Slant} over {MaxDeg} deg ({Spread(r)})");
                foreach (string b in r.Bad.Take(4)) Console.WriteLine("  " + b);
                Program.Check(r.Slant == 0, $"switch exit: {name}: {r.Slant} of {r.Cords} cords leave a switch stub more than {MaxDeg} deg off its axis"
                                            + (r.Bad.Count > 0 ? ": " + r.Bad[0] : ""));
            });
            Program.Check(worlds >= 64 * seeds - 8 * seeds, "switch exit: the region built its worlds (" + worlds + ")");
            Program.Check(all.Cords >= 2 * worlds, "switch exit: the scenes have cords at switch stubs to read (" + all.Cords + " over " + worlds + " worlds and 4 stations): the check can see them");
        }
    }
}
