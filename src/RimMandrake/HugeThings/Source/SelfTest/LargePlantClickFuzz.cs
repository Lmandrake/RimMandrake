// Huge Things, clicks on large plants that no mod opted in (Kernel/RM_LargePlantClickKernel.cs). The oracles are written from the
// requirement: a click on the plant's picture selects it, whatever its place, size, growth, jitter and mirroring; a click on the
// clear part of the square it is drawn in does not; the search never misses a plant whose picture holds the point.
//   click        random plants with random pictures: Hit against a texel looked up by hand; SearchBox holds every root that hits
//   clickbox     the selection box holds the root and every cell that the picture fills, and no cell that it does not touch
//   clickorder   the front plant comes first; a thing drawn above the plant stays in front of it; nothing is lost or doubled
using System;
using System.Collections.Generic;
using System.Linq;
using K = RimMandrake.HugeThings.RM_LargePlantClickKernel;
using F = RimMandrake.HugeThings.RM_HugeFootprintKernel;

namespace RimMandrake.HugeThings.SelfTest
{
    internal static class LargePlantClickFuzz
    {
        public static long Cases, Checks;
        public static readonly string[] Families = { "click", "clickbox", "clickorder" };

        private static void Check(bool ok, string msg)
        {
            Checks++;
            if (!ok) throw new Exception(msg);
        }

        private static float R(Random r, float a, float b) => a + (float)r.NextDouble() * (b - a);

        /// <summary>A picture: a cap on a stem, with clear corners, as plant art is.</summary>
        private static PictureMask Picture(Random r, out bool[,] art)
        {
            int n = r.Next(8, 65);
            art = new bool[n, n];
            float cx = R(r, 0.35f, 0.65f) * n, cy = R(r, 0.5f, 0.75f) * n, rad = R(r, 0.15f, 0.3f) * n;
            int stem = r.Next(1, Math.Max(2, n / 6));
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                    art[x, y] = (x + 0.5f - cx) * (x + 0.5f - cx) + (y + 0.5f - cy) * (y + 0.5f - cy) <= rad * rad
                                || (y < cy && Math.Abs(x + 0.5f - cx) <= stem / 2f);
            var alpha = new byte[n * n];
            for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) alpha[y * n + x] = art[x, y] ? (byte)255 : (byte)r.Next(0, 60);
            return PictureMask.FromAlpha(alpha, n, n);
        }

        internal static string CaseClick(int seed)
        {
            var r = new Random(seed);
            PictureMask m = Picture(r, out bool[,] art);
            int n = art.GetLength(0), rx = r.Next(-60, 300), rz = r.Next(-60, 300);
            float drawX = r.Next(3) == 0 ? R(r, 0.6f, 3f) : 1f, visual = R(r, 0.4f, 21f);
            bool flip = r.Next(2) == 0;
            HugeQuad q = F.Quad(rx, rz, drawX, visual, R(r, -0.05f, 0.05f), R(r, -0.05f, 0.05f));
            int hits = 0;
            for (int i = 0; i < 40; i++)
            {
                float px = R(r, q.MinX - 1f, q.MinX + q.Size + 1f), pz = R(r, q.MinZ - 1f, q.MinZ + q.Size + 1f);
                float u = (px - q.MinX) / q.Size, v = (pz - q.MinZ) / q.Size;
                bool want = u > 0f && u < 1f && v > 0f && v < 1f && art[Math.Min(n - 1, (int)((flip ? 1f - u : u) * n)), Math.Min(n - 1, (int)(v * n))];
                bool got = K.Hit(q, m, flip, px, pz);
                Check(got == want, "Hit " + got + " at u " + u + " v " + v + " flip " + flip + ", the picture says " + want);
                bool near = K.Hit(q, m, flip, px, pz, K.Slack);
                Check(near || !got, "a hit is lost with slack");
                if (!near) continue;
                hits++;
                CellBox b = K.SearchBox(px, pz, Math.Max(q.Size, drawX * visual), visual);
                Check(b.Contains(rx, rz), "the search box " + b.MinX + "," + b.MinZ + ".." + b.MaxX + "," + b.MaxZ + " misses the root " + rx + "," + rz + " of a plant that is hit at " + px + "," + pz);
            }
            // the slack is a distance on the ground, the same for a small and a large plant
            int leftSx = n, leftY = 0;
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    if (!art[x, y]) continue;
                    int sx = flip ? n - 1 - x : x;
                    if (sx < leftSx) { leftSx = sx; leftY = y; }
                }
            if (leftSx < n)
            {
                float nearX = q.MinX + leftSx * q.Size / n - 0.5f * K.Slack;
                float nearZ = q.MinZ + (leftY + 0.5f) * q.Size / n;
                Check(!K.Hit(q, m, flip, nearX, nearZ), "a point outside the leftmost visible texel hit without slack");
                Check(K.Hit(q, m, flip, nearX, nearZ, K.Slack), "a point within Slack of a visible texel missed with slack");
            }
            float left = q.MinX - K.Slack - q.Size / n - 0.01f;
            Check(!K.Hit(q, m, flip, left, q.MinZ + q.Size / 2f, K.Slack), "a click farther than the slack from the square hits");
            Check(!K.Hit(q, PictureMask.FromAlpha(new byte[n * n], n, n), flip, q.CentreX, q.MinZ + q.Size / 2f, K.Slack), "a clear picture is hit");
            return hits.ToString();
        }

        internal static string CaseBox(int seed)
        {
            var r = new Random(seed);
            PictureMask m = Picture(r, out bool[,] art);
            int n = art.GetLength(0), rx = r.Next(-60, 300), rz = r.Next(-60, 300);
            float drawX = r.Next(3) == 0 ? R(r, 0.6f, 3f) : 1f, visual = R(r, 0.2f, 21f);
            bool flip = r.Next(2) == 0;
            HugeQuad q = F.Quad(rx, rz, drawX, visual, R(r, -0.05f, 0.05f), R(r, -0.05f, 0.05f));
            CellBox emptyBox = K.SelectBox(rx, rz, q, PictureMask.FromAlpha(new byte[n * n], n, n), flip);
            Check(emptyBox.MinX == rx && emptyBox.MaxX == rx && emptyBox.MinZ == rz && emptyBox.MaxZ == rz,
                "empty mask widened selection box to " + emptyBox.MinX + "," + emptyBox.MinZ + ".." + emptyBox.MaxX + "," + emptyBox.MaxZ);
            var straddle = new PictureMask { W = 1, H = 1, On = new[] { true }, U0 = 0.18f, U1 = 0.22f, V0 = 0.18f, V1 = 0.22f };
            var inside = new PictureMask { W = 1, H = 1, On = new[] { true }, U0 = 0.12f, U1 = 0.16f, V0 = 0.12f, V1 = 0.16f };
            var narrowQuad = new HugeQuad { MinX = 8f, MinZ = 8f, Size = 5f };
            foreach (PictureMask nm in new[] { straddle, inside })
            {
                CellBox nb = K.SelectBox(10, 10, narrowQuad, nm, flip);
                Check(nb.MinX == 10 && nb.MaxX == 10 && nb.MinZ == 10 && nb.MaxZ == 10,
                    "narrow off-center mask widened selection box to " + nb.MinX + "," + nb.MinZ + ".." + nb.MaxX + "," + nb.MaxZ);
            }
            CellBox b = K.SelectBox(rx, rz, q, m, flip);
            Check(b.Contains(rx, rz), "the box misses the root");
            float x0 = 1e9f, z0 = 1e9f, x1 = -1e9f, z1 = -1e9f;
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    if (!art[x, y]) continue;
                    int sx = flip ? n - 1 - x : x;
                    x0 = Math.Min(x0, q.MinX + sx * q.Size / n); x1 = Math.Max(x1, q.MinX + (sx + 1) * q.Size / n);
                    z0 = Math.Min(z0, q.MinZ + y * q.Size / n); z1 = Math.Max(z1, q.MinZ + (y + 1) * q.Size / n);
                }
            const float e = 1e-3f;
            int maxSpan = (int)Math.Ceiling(Math.Max(q.Size, visual)) + 5;
            int wantMinX = rx, wantMaxX = rx, allowMinX = rx, allowMaxX = rx;
            for (int c = rx - maxSpan; c <= rx + maxSpan; c++)
            {
                float part = Math.Min(x1, c + 1) - Math.Max(x0, c);
                if (part > K.Slack + e) { wantMinX = Math.Min(wantMinX, c); wantMaxX = Math.Max(wantMaxX, c); }
                if (part > K.Slack - e) { allowMinX = Math.Min(allowMinX, c); allowMaxX = Math.Max(allowMaxX, c); }
            }
            Check(b.MinX <= wantMinX && b.MaxX >= wantMaxX, "columns " + wantMinX + ".." + wantMaxX + " hold > Slack of the picture and are outside " + b.MinX + ".." + b.MaxX);
            Check(b.MinX >= allowMinX && b.MaxX <= allowMaxX, "columns outside " + allowMinX + ".." + allowMaxX + " hold <= Slack and are inside " + b.MinX + ".." + b.MaxX);
            int wantMinZ = rz, wantMaxZ = rz, allowMinZ = rz, allowMaxZ = rz;
            for (int c = rz - maxSpan; c <= rz + maxSpan; c++)
            {
                float part = Math.Min(z1, c + 1) - Math.Max(z0, c);
                if (part > K.Slack + e) { wantMinZ = Math.Min(wantMinZ, c); wantMaxZ = Math.Max(wantMaxZ, c); }
                if (part > K.Slack - e) { allowMinZ = Math.Min(allowMinZ, c); allowMaxZ = Math.Max(allowMaxZ, c); }
            }
            Check(b.MinZ <= wantMinZ && b.MaxZ >= wantMaxZ, "rows " + wantMinZ + ".." + wantMaxZ + " hold > Slack of the picture and are outside " + b.MinZ + ".." + b.MaxZ);
            Check(b.MinZ >= allowMinZ && b.MaxZ <= allowMaxZ, "rows outside " + allowMinZ + ".." + allowMaxZ + " hold <= Slack and are inside " + b.MinZ + ".." + b.MaxZ);
            return b.MinX + "," + b.MinZ + "," + b.MaxX + "," + b.MaxZ;
        }

        internal static string CaseOrder(int seed)
        {
            var r = new Random(seed);
            int inList = r.Next(0, 6), pawns = r.Next(0, 3), hitN = r.Next(0, 5);
            var list = new List<ClickThing>();
            for (int i = 0; i < pawns; i++) list.Add(new ClickThing { Id = i, Pawn = true, Altitude = r.Next(2) == 0 ? 23f : 9f });      // standing, or lying under a plant
            var rest = new List<ClickThing>();
            for (int i = 0; i < inList; i++) rest.Add(new ClickThing { Id = 100 + i, Altitude = r.Next(8, 20), RootZ = r.Next(0, 9) });
            list.AddRange(rest.OrderByDescending(t => t.Altitude));
            var hits = new List<ClickThing>();
            for (int i = 0; i < hitN; i++)
            {
                // a plant whose own cell is clicked is in the game's list already
                bool own = i < inList && r.Next(2) == 0;
                hits.Add(own ? rest[i] : new ClickThing { Id = 200 + i, Altitude = r.Next(11, 16), RootZ = r.Next(0, 9) });
            }
            foreach (ClickThing h in hits) h.OnPicture = r.Next(3) > 0;
            List<int> got = K.Order(list, hits);
            var all = list.Concat(hits).Select(t => t.Id).Distinct().ToList();
            Check(got.Count == all.Count && !got.Except(all).Any() && got.Distinct().Count() == got.Count, "a thing is lost or doubled");
            Check(got.Take(pawns).SequenceEqual(Enumerable.Range(0, pawns)), "a pawn under the pointer lost its place");
            var byId = new Dictionary<int, ClickThing>();
            foreach (ClickThing t in list.Concat(hits)) byId[t.Id] = t;
            List<ClickThing> outp = got.Skip(pawns).Select(i => byId[i]).ToList();
            var on = outp.Where(t => hits.Contains(t) && t.OnPicture).ToList();
            for (int i = 1; i < on.Count; i++)
                Check(on[i - 1].Altitude > on[i].Altitude || (on[i - 1].Altitude == on[i].Altitude && on[i - 1].RootZ <= on[i].RootZ), "a plant behind comes before the plant in front of it");
            foreach (ClickThing h in on)
                foreach (ClickThing t in outp.Where(t => !hits.Contains(t)))
                    Check((outp.IndexOf(t) < outp.IndexOf(h)) == (t.Altitude > h.Altitude), "a thing at altitude " + t.Altitude + " is on the wrong side of a plant at " + h.Altitude);
            List<int> others = got.Where(i => !hits.Any(h => h.Id == i)).ToList();
            Check(others.SequenceEqual(list.Where(t => !hits.Contains(t)).Select(t => t.Id)), "the game's own order of the other things changed");
            foreach (ClickThing h in hits.Where(h => !h.OnPicture && !list.Contains(h)))
                Check(outp.IndexOf(h) > outp.FindLastIndex(t => list.Contains(t)), "a plant that is only near the click comes before a thing in the clicked cell");
            return string.Join(",", got);
        }

        public static bool Run(double scale, int? one, string only)
        {
            bool ok = true;
            foreach (var f in new (string name, int n, Func<int, string> run)[] { ("click", 6000, CaseClick), ("clickbox", 4000, CaseBox), ("clickorder", 6000, CaseOrder) })
            {
                if (only != null && only != f.name) continue;
                int fails = 0, n = one.HasValue ? 1 : Math.Max(1, (int)(f.n * scale));
                for (int i = 0; i < n; i++)
                {
                    int seed = one ?? i + 1;
                    Cases++;
                    try { if (f.run(seed) != f.run(seed)) throw new Exception("the same seed gave two answers"); }
                    catch (Exception e)
                    {
                        if (fails++ < 3) Console.WriteLine("FAIL " + f.name + " seed " + seed + ": " + e.Message);
                        ok = false;
                    }
                }
                Console.WriteLine((fails == 0 ? "ok   " : "FAIL ") + f.name + ": " + n + " cases, " + fails + " failed");
            }
            return ok;
        }
    }
}
