// RIMMANDRAKE_HUNT_CORD_BUILDER_FRESH_DIFFERS_ONE_EDGE_OFFLINE (GSS 0.4.0 visit 1, ArchSmall 2026-12-10): the proof row
// D2_fresh_builder_same read "missing 1, extra 1" on board B12 (F51_T12_S3) in 2 of 3 runs. The two keys of the one edge
// differed only in the live letter of the run that ends inside the wall at (31,18): the fresh build read L, the running cords D.
//
// The battery is charged after the board is built, which dirties nothing; the component learns of the flip only through its
// liveness poll (RM_MapComponent_CordGraph.PollLive), which re-reads each piece's Ends' net cells and its LiveKeys and dirties the
// piece's section when one flipped. A cord's cache key also carries a live letter for every wall terminal, ring seam and device
// stub at its ends (CordBuilder.PlanEdges), but the laid piece listed none of those cells for the poll. A flip there changed the
// key and nothing rebuilt: the running cords kept the old key until some unrelated event rebuilt the map, which is timing.
//
// This models the component offline, region by region: build on a dead net, turn the net live (and the other way), run the poll
// on the pieces as laid, rebuild only if the poll saw a flip (the component's rule), and compare with a fresh build. The rule:
// every cell whose live state a piece's key reads is watched by the poll, so the poll-driven read always equals the fresh build.
// Control: the same model with a poll that watches every cell must read zero differences (else the model itself differs).
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class PollKeyChecks
    {
        internal sealed class Read
        {
            public int Worlds, StaleWorlds, Unwatched, ControlStale;
            public List<string> Bad = new List<string>();
        }

        /// <summary>The cells the component's PollLive re-reads for one piece: its Ends' net cells and its LiveKeys.</summary>
        internal static IEnumerable<Cell> Watched(LaidPiece p) => p.Ends.Select(e => e.NetCell).Concat(p.LiveKeys);

        private static string EdgeOf(LaidPiece p) { int i = p.Key.IndexOf('#'); return i < 0 ? p.Key : p.Key.Substring(0, i); }

        /// <summary>One flip on one world, both models. from/to: the live sets before and after the flip.</summary>
        internal static void One(string id, CordWorld w, BuildOptions opt, HashSet<Cell> from, HashSet<Cell> to, Read r)
        {
            r.Worlds++;
            foreach (bool watchAll in new[] { false, true })
            {
                var b = new CordBuilder();
                var liveEnds = new Dictionary<Cell, bool>();
                // the component's LiveNow: every cell the Build asks about is remembered, so a later poll compares with it
                Func<Cell, bool> Rec(HashSet<Cell> set) => c => { bool v = set.Contains(c); liveEnds[c] = v; return v; };
                List<LaidPiece> before = b.Build(w, opt, Rec(from));
                int flips = 0;
                IEnumerable<Cell> cells = watchAll ? AllCells(w) : null;
                foreach (LaidPiece p in before)
                    foreach (Cell c in watchAll ? cells : Watched(p))
                    {
                        bool now = to.Contains(c);
                        if (liveEnds.TryGetValue(c, out bool was) && was == now) continue;
                        liveEnds[c] = now;
                        flips++;
                    }
                List<LaidPiece> read = flips > 0 ? b.Build(w, opt, Rec(to)) : before;
                List<LaidPiece> fresh = new CordBuilder().Build(w, opt, c => to.Contains(c));
                var cmp = DeterminismChecks.Compare(read, fresh);
                bool stale = cmp.diff + cmp.missing > 0;
                if (watchAll) { if (stale) { r.ControlStale++; r.Bad.Add("control " + id + ": " + string.Join("; ", cmp.diffKeys.Take(2))); } continue; }
                if (stale) { r.StaleWorlds++; r.Bad.Add(id + ": poll saw " + flips + " flip(s); " + string.Join("; ", cmp.diffKeys.Take(2))); }
                // per piece, whatever another piece's flip happened to rebuild: a key that changed while no cell the piece watches changed
                // state (the contract itself; the poll's shared per-cell memory credits a flip to the first piece that watches the cell)
                var freshByEdge = fresh.Where(p => p.EndA != null).GroupBy(EdgeOf).ToDictionary(g => g.Key, g => g.First().Key.Split('~')[0]);
                foreach (LaidPiece p in before.Where(q => q.EndA != null))
                    if (freshByEdge.TryGetValue(EdgeOf(p), out string fk) && fk != p.Key.Split('~')[0] && !Watched(p).Any(c => from.Contains(c) != to.Contains(c))
                        && NoGraphChange(p.Key.Split('~')[0], fk))
                    {
                        r.Unwatched++;
                        if (r.Bad.Count < 40) r.Bad.Add(id + ": key changed, nothing it watches flipped: " + EdgeOf(p));
                    }
            }
        }

        /// <summary>Two keys of one edge that differ only in their live letters (a flip, not a re-plan).</summary>
        private static bool NoGraphChange(string a, string b)
        {
            if (a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++)
                if (a[i] != b[i] && !((a[i] == 'L' || a[i] == 'D') && (b[i] == 'L' || b[i] == 'D'))) return false;
            return true;
        }

        private static IEnumerable<Cell> AllCells(CordWorld w)
        {
            for (int z = 0; z < w.Height; z++) for (int x = 0; x < w.Width; x++) yield return new Cell(x, z);
        }

        /// <summary>The matrix floor scenes (their finished world, the charge either way) and <paramref name="seeds"/> random worlds
        /// at 0, 10 and 30 random actions each. Prints each region's count; returns the read.</summary>
        internal static Read Sweep(string detPath, int seeds, Action<string> say)
        {
            var all = new Read();
            if (File.Exists(detPath))
            {
                using JsonDocument doc = JsonDocument.Parse(File.ReadAllText(detPath));
                var reg = new Dictionary<string, Read>();
                foreach (JsonElement s in doc.RootElement.GetProperty("scenes").EnumerateArray())
                {
                    string id = s.GetProperty("id").GetString(), topo = s.GetProperty("topology").GetString();
                    var stages = s.GetProperty("stages").EnumerateArray().ToList();
                    CordWorld w = DeterminismChecks.StageWorld(s.GetProperty("w").GetInt32(), s.GetProperty("h").GetInt32(), stages[stages.Count - 1], out HashSet<Cell> live);
                    BuildOptions opt = DeterminismChecks.Options(s.GetProperty("settings"));
                    if (!reg.TryGetValue(topo, out Read rr)) reg[topo] = rr = new Read();
                    One(id + " charge", w, opt, new HashSet<Cell>(), live, rr);
                    One(id + " drain", w, opt, live, new HashSet<Cell>(), rr);
                }
                foreach (var kv in reg.OrderBy(k => k.Key))
                {
                    say($"  matrix {kv.Key}: {kv.Value.Worlds} flips, {kv.Value.StaleWorlds} poll-driven reads != fresh, {kv.Value.Unwatched} keys changed unwatched, control {kv.Value.ControlStale}");
                    Merge(all, kv.Value);
                }
            }
            else all.Bad.Add("matrix scenes missing: " + detPath);
            foreach (int acts in new[] { 0, 10, 30 })
                foreach (string look in new[] { "Junctions", "Strips" })
                {
                    var rr = new Read();
                    for (long seed = 1; seed <= seeds; seed++)
                    {
                        CordWorld w = GssFuzz.FuzzWorld(seed, acts, out BuildOptions opt, out HashSet<Cell> live);
                        if ((opt.Pile == PileArt.Strips ? "Strips" : "Junctions") != look) continue;
                        One("fuzz " + seed + "+" + acts + " charge", w, opt, new HashSet<Cell>(), live, rr);
                        One("fuzz " + seed + "+" + acts + " drain", w, opt, live, new HashSet<Cell>(), rr);
                    }
                    say($"  fuzz {acts} actions, {look}: {rr.Worlds} flips, {rr.StaleWorlds} poll-driven reads != fresh, {rr.Unwatched} keys changed unwatched, control {rr.ControlStale}");
                    Merge(all, rr);
                }
            return all;
        }

        private static void Merge(Read into, Read r)
        {
            into.Worlds += r.Worlds; into.StaleWorlds += r.StaleWorlds; into.Unwatched += r.Unwatched; into.ControlStale += r.ControlStale;
            into.Bad.AddRange(r.Bad.Take(Math.Max(0, 40 - into.Bad.Count)));
        }

        public static void Run(Action<bool, string> check, string detPath, int seeds)
        {
            // the board that failed live: B12 holds F51_T12_S3 alone; its run that ends inside the wall must be watched
            Read f51 = new Read(), wall = new Read();
            if (File.Exists(detPath))
            {
                using JsonDocument doc = JsonDocument.Parse(File.ReadAllText(detPath));
                JsonElement s = doc.RootElement.GetProperty("scenes").EnumerateArray().First(x => x.GetProperty("id").GetString() == "F51_T12_S3");
                var stages = s.GetProperty("stages").EnumerateArray().ToList();
                CordWorld w = DeterminismChecks.StageWorld(s.GetProperty("w").GetInt32(), s.GetProperty("h").GetInt32(), stages[stages.Count - 1], out HashSet<Cell> live);
                BuildOptions opt = DeterminismChecks.Options(s.GetProperty("settings"));
                One("F51_T12_S3 charge", w, opt, new HashSet<Cell>(), live, f51);
                // Flip only the wall terminal so a watched loose end on the same net cannot mask an omitted watch.
                var dead = new HashSet<Cell>();
                var builder = new CordBuilder();
                List<LaidPiece> before = builder.Build(w, opt, dead.Contains);
                foreach (Cell wallCell in builder.Graph.Nodes.Values.Where(n => n.WallTerminal).Select(n => n.Cell).Distinct())
                {
                    var isolated = new HashSet<Cell> { wallCell };
                    var changed = DeterminismChecks.Compare(before, new CordBuilder().Build(w, opt, isolated.Contains));
                    if (changed.missing > 0)
                        One("F51_T12_S3 isolated wall terminal " + wallCell, w, opt, dead, isolated, wall);
                }
            }
            check(f51.Worlds == 1 && f51.StaleWorlds == 0 && f51.Unwatched == 0 && f51.ControlStale == 0,
                  $"poll key F51_T12_S3 (live D2 board B12): the battery charged after the build, the poll-driven cords == a fresh build " +
                  $"({f51.Worlds} read, {f51.StaleWorlds} stale, {f51.Unwatched} keys changed unwatched) [{string.Join("; ", f51.Bad.Take(2))}]");
            check(wall.Worlds > 0 && wall.StaleWorlds == 0 && wall.Unwatched == 0 && wall.ControlStale == 0,
                  $"poll key isolated wall terminal: {wall.Worlds} read, {wall.StaleWorlds} stale, {wall.Unwatched} keys changed unwatched " +
                  $"[{string.Join("; ", wall.Bad.Take(2))}]");
            Read r = Sweep(detPath, seeds, Console.WriteLine);
            check(r.Worlds > 0 && r.StaleWorlds == 0 && r.Unwatched == 0,
                  $"poll key: every cell a cord's key reads live/dead from is watched by the poll: {r.Worlds} flips over matrix + {seeds} random seeds x 3, " +
                  $"{r.StaleWorlds} poll-driven reads != fresh, {r.Unwatched} keys changed with nothing watched flipping [{string.Join("; ", r.Bad.Take(3))}]");
            check(r.ControlStale == 0, $"poll key control: a poll that watches every cell reads no difference ({r.ControlStale}) -- the model holds nothing else that differs");
        }
    }
}
