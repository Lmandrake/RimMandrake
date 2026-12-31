// The landing census: what the mod's own judge says about every place and every turn of one ship on the current map. Called through the
// bridge by census_landing.py (jawa/static_call). Only Arrive can change the map.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using Verse;

namespace RimMandrake.GravshipLanding
{
    public static class RM_LandingCensus
    {
        private const int SampleRefused = 3000, SampleAccepted = 3000;

        /// <summary>"z:x0-x1;..." with x1 one past the last cell.</summary>
        public static HullShape ParseHull(string text)
        {
            var cells = new List<KeyValuePair<int, int>>();
            foreach (string run in text.Split(new[] { ';' }, StringSplitOptions.RemoveEmptyEntries))
            {
                string[] a = run.Split(':'), b = a[1].Split(',');
                int z = int.Parse(a[0]), x1 = int.Parse(b[1]);
                for (int x = int.Parse(b[0]); x < x1; x++) cells.Add(new KeyValuePair<int, int>(x, z));
            }
            return HullShape.From(cells);
        }

        /// <summary>One line: size, times, and for each turn the places asked, accepted, the cells covered, and how many of a sample the
        /// cell-by-cell judge answers otherwise (green is a promise: that number must be 0).</summary>
        public static string Fit(string hullText)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED: no current map";
            HullShape hull = ParseHull(hullText);
            var clock = Stopwatch.StartNew();
            var reader = new RM_FieldReader(map);
            while (!reader.Step(1000f)) { }
            double read = clock.Elapsed.TotalMilliseconds;
            var sb = new StringBuilder("map=" + map.Size.x + "x" + map.Size.z + " hull=" + hull.cells + " read_ms=" + read.ToString("0"));
            int allowed = RM_CrushKernel.WaterAllowance(hull.cells, GravshipLandingSettings.waterOverhangShare);
            RM_LandingJudge.Forget();
            for (int turn = 0; turn < 4; turn++, hull = hull.Turned())
            {
                clock.Restart();
                FieldAnswer a = RM_FieldKernel.Solve(reader.codes, reader.w, reader.h, hull, allowed);
                double solve = clock.Elapsed.TotalMilliseconds;
                List<IntVec3> cells = hull.Cells().Select(c => new IntVec3(c.Key, 0, c.Value)).ToList();
                int broken = 0, missed = 0;
                foreach (int i in Sample(a.anchors, true, SampleAccepted)) if (!Judged(cells, reader, i, map)) broken++;
                foreach (int i in Sample(a.anchors, false, SampleRefused)) if (Judged(cells, reader, i, map)) missed++;
                sb.Append(" | turn=" + turn + " asked=" + a.asked + " places=" + a.places + " cover=" + a.cover.Count(c => c) + " broken=" + broken + " missed=" + missed + " solve_ms=" + solve.ToString("0"));
            }
            return sb.ToString();
        }

        /// <summary>What an arriving ship would be given on this map: the last step of arrival itself, on the map as it stands. It may open a
        /// hollow, so it is asked last. "root=x,z turns=n natural=True opened=0 accepted=True".</summary>
        public static string Arrive(string hullText)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED: no current map";
            HullShape hull = ParseHull(hullText);
            var clock = Stopwatch.StartNew();
            RM_Arrival.Place p = RM_Arrival.Find(map, hull, IntVec3.Invalid, null);
            double ms = clock.Elapsed.TotalMilliseconds;
            for (int i = 0; i < p.turns; i++) hull = hull.Turned();
            RM_LandingJudge.Forget();
            LandingReport r = p.root.IsValid ? RM_LandingJudge.Report(hull.Cells().Select(c => new IntVec3(c.Key, 0, c.Value)), p.root, map) : null;
            return "root=" + p.root.x + "," + p.root.z + " turns=" + p.turns + " natural=" + p.natural + " opened=" + p.opened + " accepted=" + (r != null && r.Accepted)
                + " ms=" + ms.ToString("0") + (r != null && !r.Accepted ? " why=" + r.Reason.Replace("\n", "; ") : "");
        }

        private static IEnumerable<int> Sample(bool[] anchors, bool want, int most)
        {
            int n = anchors.Count(a => a == want), step = Math.Max(1, n / most), k = 0;
            for (int i = 0; i < anchors.Length; i++) if (anchors[i] == want && k++ % step == 0) yield return i;
        }

        private static bool Judged(List<IntVec3> cells, RM_FieldReader reader, int root, Map map)
        {
            return RM_LandingJudge.Report(cells, new IntVec3(root % reader.w, 0, root / reader.w), map).Accepted;
        }

        /// <summary>The map as the judge reads it, for the program outside: "W|H|" and gzip + base64 of three layers of W*H bytes. Layer 1:
        /// FieldCode. Layer 2: bits, 1 rock, 2 mountain roof, 4 fogged, 8 deep water, 16 any other roof, 32 a building that is no rock.
        /// Layer 3: the size of the largest trunk on the cell, in quarters of a cell. Then "|" and the names of what refuses, counted.</summary>
        public static string Grid(string args)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED: no current map";
            var reader = new RM_FieldReader(map);
            while (!reader.Step(1000f)) { }
            int n = reader.w * reader.h;
            var layers = new byte[n * 3];
            Array.Copy(reader.codes, layers, n);
            var names = new Dictionary<string, int>();
            for (int i = 0; i < n; i++)
            {
                IntVec3 c = map.cellIndices.IndexToCell(i);
                RoofDef roof = map.roofGrid.RoofAt(i);
                Building e = map.edificeGrid[i];
                int bits = (reader.rock[i] ? 1 : 0) | (reader.thick[i] ? 2 : 0) | (map.fogGrid.IsFogged(i) ? 4 : 0) | (reader.codes[i] == (byte)FieldCode.DeepWater ? 8 : 0)
                    | (roof != null && !roof.isThickRoof ? 16 : 0) | (e != null && !reader.rock[i] ? 32 : 0);
                layers[n + i] = (byte)bits;
                float trunk = 0f;
                foreach (Thing t in map.thingGrid.ThingsListAtFast(i))
                {
                    if (t is RimWorld.Plant p && RM_LandingJudge.HasTrunk(p.def)) trunk = Math.Max(trunk, RM_LandingJudge.DrawnSize(p));
                    if (reader.codes[i] >= (byte)FieldCode.Trunk && reader.codes[i] != (byte)FieldCode.Lava && !(t is Pawn))
                    {
                        string k = (FieldCode)reader.codes[i] + "/" + t.def.defName;
                        names[k] = names.TryGetValue(k, out int v) ? v + 1 : 1;
                    }
                }
                if (reader.codes[i] == (byte)FieldCode.Lava || reader.codes[i] == (byte)FieldCode.Unlandable || reader.codes[i] == (byte)FieldCode.DeepWater)
                {
                    string k = (FieldCode)reader.codes[i] + "/" + map.terrainGrid.TerrainAt(c).defName;
                    names[k] = names.TryGetValue(k, out int v) ? v + 1 : 1;
                }
                layers[2 * n + i] = (byte)Math.Min(255, (int)(trunk * 4f));
            }
            var ms = new MemoryStream();
            using (var z = new GZipStream(ms, CompressionMode.Compress, true)) z.Write(layers, 0, layers.Length);
            return reader.w + "|" + reader.h + "|" + Convert.ToBase64String(ms.ToArray()) + "|" + string.Join(";", names.OrderByDescending(k => k.Value).Take(40).Select(k => k.Key + "=" + k.Value).ToArray());
        }
    }
}
