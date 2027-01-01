// JawaBenchStationPostsCore.cs - the pure half of the next-station posts on a walk map (JawaBenchStationPosts.cs draws and
// clicks): which signs are stations and in which order, where a click goes, how far the camera stands, and where the two
// small things stand beside a sign. No RimWorld and no Unity here, so StationPostsSelfTest proves it offline.
//
// The user, 2026-12-31: "Is it possible to make a little item that I can click next to every station (say S4) and it takes
// the camera automatically to the next station (S5)? That would eliminate me searching the map trying to read all the signs."
//
// It reads the titles of the signs that stand on the map and nothing else, so every walk of every mod has the posts, a save
// made before the posts existed included.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchStationPostsCore
    {
        /// <summary>A rectangle: screen units (y grows downwards) or cells (y is z, which grows upwards).</summary>
        internal struct Box
        {
            public float x, y, w, h;
            public Box(float x, float y, float w, float h) { this.x = x; this.y = y; this.w = w; this.h = h; }
            public float xMax => x + w;
            public float yMax => y + h;
            public bool Overlaps(Box o) => x < o.xMax && o.x < xMax && y < o.yMax && o.y < yMax;
            public bool Holds(float px, float py) => px >= x && px < xMax && py >= y && py < yMax;
            public Box Grown(float by) => new Box(x - by, y - by, w + 2f * by, h + 2f * by);
            public Box With(Box o)
            {
                float nx = Math.Min(x, o.x), ny = Math.Min(y, o.y);
                return new Box(nx, ny, Math.Max(xMax, o.xMax) - nx, Math.Max(yMax, o.yMax) - ny);
            }
        }

        internal sealed class Sign { public string Title, Tag; public int X, Z; }

        /// <summary>One place the camera goes to: the board (Number 0) or a station. Index: its sign in the list given.</summary>
        internal sealed class Stop
        {
            public int Number, X, Z, Index;
            public string Name;
            public bool IsBoard => Number == 0;
            public string Short => IsBoard ? "the board" : "S" + Number;
        }

        // ------------------------------------------------------------------------------------------ which signs are stops

        internal const int NameMax = 48;      // walk.py LIMITS "name"; an older sign can carry a longer one
        private static readonly Regex StationTitle = new Regex(
            @"^\s*(?:>>\s*)?(?:S|STATION\s+)(\d{1,3})(?=$|[\s:,.(\-])(.*)$", RegexOptions.CultureInvariant);
        // what stands between the number and the name in the signs of walk.py: "LOOK:", "PASS:", "(question 1):", ", if you like:"
        private static readonly Regex Kind = new Regex(@"^\s*(?:(?:LOOK|PASS)\s*:|\([^)]*\)\s*:|,[^:]*:|[:,.\-])?\s*",
            RegexOptions.CultureInvariant);

        /// <summary>A sign's title -> is it a station, its number and its name in plain words.</summary>
        internal static bool ParseStation(string title, out int number, out string name)
        {
            number = 0;
            name = null;
            Match m = StationTitle.Match(title ?? "");
            if (!m.Success || !int.TryParse(m.Groups[1].Value, out number) || number < 1) { number = 0; return false; }
            string rest = m.Groups[2].Value;
            rest = Regex.Replace(rest.Substring(Kind.Match(rest).Length), @"\s+", " ").Trim();
            name = rest.Length <= NameMax ? rest : rest.Substring(0, NameMax - 3).TrimEnd() + "...";
            return true;
        }

        /// <summary>The stops of a map in walking order: the board first (when there is one), then the stations by number.
        /// Two sets of station signs on one map: the walk's own tag wins, else the larger set. Two signs of one number (a
        /// START and an AFTER): the first.</summary>
        internal static List<Stop> Stops(IList<Sign> signs)
        {
            var found = new List<(Stop stop, string tag)>();
            for (int i = 0; i < signs.Count; i++)
                if (ParseStation(signs[i].Title, out int n, out string name))
                    found.Add((new Stop { Number = n, Name = name, X = signs[i].X, Z = signs[i].Z, Index = i }, signs[i].Tag ?? ""));
            var stops = new List<Stop>();
            if (found.Count == 0) return stops;
            string tag = found.Any(f => f.tag == WalkTag) ? WalkTag
                : found.GroupBy(f => f.tag).OrderByDescending(g => g.Count()).First().Key;
            foreach (var f in found.Where(f => f.tag == tag).OrderBy(f => f.stop.Number).ThenBy(f => f.stop.Index))
                if (stops.Count == 0 || stops[stops.Count - 1].Number != f.stop.Number) stops.Add(f.stop);
            int board = Board(signs, tag);
            if (board >= 0)
                stops.Insert(0, new Stop { Number = 0, Name = "the board", X = signs[board].X, Z = signs[board].Z, Index = board });
            return stops;
        }

        internal const string WalkTag = "solowalk";

        private static int Board(IList<Sign> signs, string tag)
        {
            int first = -1;
            for (int i = 0; i < signs.Count; i++)
            {
                if ((signs[i].Tag ?? "") != tag) continue;
                string t = signs[i].Title ?? "";
                if (t.Contains("THIS WALK")) return i;
                if (first < 0 && tag == WalkTag && !ParseStation(t, out _, out _) && !t.StartsWith("REGION") && !t.StartsWith("MAP PART"))
                    first = i;      // a board older than the words THIS WALK: walk.py always placed the board first
            }
            return first;
        }

        // ------------------------------------------------------------------------------------------------ where a click goes

        /// <summary>The stop after i; the last one leads back to the first (the board). -1 when there is no other stop.</summary>
        internal static int Next(int count, int i) => count < 2 ? -1 : (i + 1) % count;

        /// <summary>The stop before i; the first one has none.</summary>
        internal static int Back(int count, int i) => count < 2 || i <= 0 ? -1 : i - 1;

        internal static string NextText(Stop to) =>
            to.IsBoard || string.IsNullOrEmpty(to.Name) ? "Next: " + to.Short : "Next: " + to.Short + "  " + to.Name;

        internal static string BackText(Stop to) => "Back: " + to.Short;

        // ------------------------------------------------------------------------------------------------ a tour of several maps

        /// <summary>A walk map among the maps of one game: its id, its stops, and the mod that its board names.</summary>
        internal sealed class Leg { public int MapId; public List<Stop> Stops; public string Mod; }

        /// <summary>Where a click goes: a stop, and the map it is on.</summary>
        internal sealed class Way { public Leg Leg; public Stop Stop; public string Text; }

        private static readonly Regex BoardMod = new Regex(@"^\s*(.+?)(?:\s+v?\d[\w.\-]*)?\s*:\s*THIS WALK", RegexOptions.CultureInvariant);

        internal static string ModOf(string boardTitle)
        {
            Match m = BoardMod.Match(boardTitle ?? "");
            return m.Success ? m.Groups[1].Value : null;
        }

        /// <summary>The walk maps of a game in the order of a tour: by the lowest station number, which runs on from mod to mod (two walks
        /// that both start at 1: the older map first). A map with no station is no part of it.</summary>
        internal static List<Leg> Tour(IEnumerable<Leg> maps) =>
            maps.Where(m => m.Stops.Any(s => !s.IsBoard)).OrderBy(m => m.Stops.First(s => !s.IsBoard).Number).ThenBy(m => m.MapId).ToList();

        private static Way To(Leg leg, Stop stop, string text) => new Way { Leg = leg, Stop = stop, Text = text };

        private static string Board(Leg leg, string what) => what + ": " + (leg.Mod ?? leg.Stops[0].Short);

        /// <summary>Where "Next" goes from stop i of map at: the next stop; from the last stop of a map the first stop of the next map; from
        /// the last map round to the first. Null when there is nowhere else.</summary>
        internal static Way NextWay(IList<Leg> tour, int at, int i)
        {
            Leg here = tour[at];
            if (tour.Count < 2 || i + 1 < here.Stops.Count)
            {
                int n = Next(here.Stops.Count, i);
                return n < 0 ? null : To(here, here.Stops[n], NextText(here.Stops[n]));
            }
            Leg to = tour[(at + 1) % tour.Count];
            return To(to, to.Stops[0], Board(to, at + 1 < tour.Count ? "Next mod" : "To the first mod"));
        }

        /// <summary>Where "Back" goes: the stop before; from the first stop of a map the last stop of the map before. Null at the start.</summary>
        internal static Way BackWay(IList<Leg> tour, int at, int i)
        {
            Leg here = tour[at];
            if (i > 0) return To(here, here.Stops[i - 1], BackText(here.Stops[i - 1]));
            if (at == 0) return null;
            Leg to = tour[at - 1];
            Stop last = to.Stops[to.Stops.Count - 1];
            return To(to, last, BackText(last));
        }

        /// <summary>Where "pass this mod" goes from the board of a tour's map: to the next map. Null at every other stop, and on the last map.</summary>
        internal static Way PassWay(IList<Leg> tour, int at, int i) =>
            i != 0 || at + 1 >= tour.Count ? null : To(tour[at + 1], tour[at + 1].Stops[0], Board(tour[at + 1], "Pass this mod, go to"));

        // ------------------------------------------------------------------------------------------ the signs of a save, on paper

        private const string MapHead = "# map ";

        /// <summary>The lines of a save's sign file: a head for each map, then its signs.</summary>
        internal static List<string> SignFile(IEnumerable<KeyValuePair<int, List<string>>> maps)
        {
            var lines = new List<string>();
            foreach (var m in maps)
            {
                if (m.Value.Count == 0) continue;
                lines.Add(MapHead + m.Key.ToString(System.Globalization.CultureInfo.InvariantCulture));
                lines.AddRange(m.Value);
            }
            return lines;
        }

        /// <summary>A sign file, read: map id (null: a file with no head, for the map in view) and its signs.</summary>
        internal static List<KeyValuePair<int?, List<string>>> ReadSignFile(IEnumerable<string> lines)
        {
            var maps = new List<KeyValuePair<int?, List<string>>>();
            foreach (string raw in lines)
            {
                string line = raw.Trim('\r', ' ');
                if (line.StartsWith(MapHead, StringComparison.Ordinal) && int.TryParse(line.Substring(MapHead.Length).Trim(),
                        System.Globalization.NumberStyles.Integer, System.Globalization.CultureInfo.InvariantCulture, out int id))
                    maps.Add(new KeyValuePair<int?, List<string>>(id, new List<string>()));
                if (line.Length == 0 || line.StartsWith("#")) continue;
                if (maps.Count == 0) maps.Add(new KeyValuePair<int?, List<string>>(null, new List<string>()));
                maps[maps.Count - 1].Value.Add(line);
            }
            return maps;
        }

        /// <summary>The stop whose sign is the nearest. notBoard: for the things of the scenes, which are never the board's.</summary>
        internal static int Nearest(IList<Stop> stops, float x, float z, bool notBoard = false)
        {
            int best = -1;
            float bd = float.MaxValue;
            for (int i = 0; i < stops.Count; i++)
            {
                if (notBoard && stops[i].IsBoard) continue;
                float dx = stops[i].X + 0.5f - x, dz = stops[i].Z + 0.5f - z, d = dx * dx + dz * dz;
                if (d < bd) { bd = d; best = i; }
            }
            return best;
        }

        /// <summary>The stop he is at, for the two keys. After a jump it is the stop he jumped to, until he moves the camera so
        /// far that another sign is the nearest: the camera of a jump stands over the scene, and the nearest sign there can be a
        /// neighbour's. Then the jump is forgotten (nearestAtJump = -1): back at that neighbour's sign he is at the neighbour.</summary>
        internal static int At(IList<Stop> stops, float camX, float camZ, int jumped, ref int nearestAtJump)
        {
            int near = Nearest(stops, camX, camZ);
            if (near != nearestAtJump) nearestAtJump = -1;
            return jumped >= 0 && jumped < stops.Count && near == nearestAtJump ? jumped : near;
        }

        /// <summary>The first pair of which neither key is taken, or -1.</summary>
        internal static int FreePair(IList<string[]> pairs, Func<string, bool> taken)
        {
            for (int i = 0; i < pairs.Count; i++)
                if (!pairs[i].Any(taken)) return i;
            return -1;
        }

        // ------------------------------------------------------------------------------------------ how far the camera stands

        internal const float SceneGap = 4.5f;                     // things four cells apart still belong to one scene
        internal const float SceneMaxW = 84f, SceneMaxH = 48f;    // a whole colony is no scene: the view stays near the sign
        internal const float MinHalfW = 9f, MinHalfH = 6f;        // a scene of ground or plants alone: this much around the sign

        /// <summary>A scene that the walk plan names: "x1,z1,x2,z2", its lower left and upper right cell. Null when it is no such text.</summary>
        internal static Box? NamedScene(string text)
        {
            string[] p = (text ?? "").Split(',');
            var n = new int[4];
            if (p.Length != 4) return null;
            for (int i = 0; i < 4; i++) if (!int.TryParse(p[i].Trim(), System.Globalization.NumberStyles.Integer, System.Globalization.CultureInfo.InvariantCulture, out n[i])) return null;
            if (n[2] < n[0] || n[3] < n[1]) return null;
            return new Box(n[0], n[1], n[2] - n[0] + 1, n[3] - n[1] + 1);
        }

        /// <summary>The cells of a sign's scene: the things that stand near it and near each other, grown from the sign.</summary>
        internal static Box Scene(float signX, float signZ, IEnumerable<Box> things)
        {
            var left = things.OrderBy(t => Math.Max(Math.Abs(t.x + t.w / 2f - signX), Math.Abs(t.y + t.h / 2f - signZ))).ToList();
            var r = new Box(signX - MinHalfW, signZ - MinHalfH, 2f * MinHalfW, 2f * MinHalfH);
            bool grew = true;
            while (grew)
            {
                grew = false;
                for (int i = 0; i < left.Count; i++)
                {
                    if (!r.Grown(SceneGap).Overlaps(left[i])) continue;
                    Box u = r.With(left[i]);
                    left.RemoveAt(i--);
                    if (u.w > SceneMaxW || u.h > SceneMaxH) continue;
                    if (u.w > r.w || u.h > r.h) grew = true;
                    r = u;
                }
            }
            return r;
        }

        /// <summary>The things of one stop's scene. Each thing is the nearest sign's, and things that touch each other are one
        /// scene: the stop that has most of them has them all, and so has a stop with a third of them or more. Things that
        /// touch in a chain longer than a scene (a cable over the map) stay with the nearest sign one by one.</summary>
        internal static List<Box> Owned(IList<Stop> stops, int stop, IList<Box> things)
        {
            var near = new int[things.Count];
            var part = new int[things.Count];           // the chain of a thing, by union: part[i] leads to its first thing
            Func<int, int> root = null;
            root = i => { while (part[i] != i) i = part[i] = part[part[i]]; return i; };
            var at = new Dictionary<long, int>();       // cell -> a thing on it
            for (int i = 0; i < things.Count; i++)
            {
                Box t = things[i];
                near[i] = Nearest(stops, t.x + t.w / 2f, t.y + t.h / 2f, true);
                part[i] = i;
                for (int x = (int)t.x; x < t.xMax; x++)
                    for (int z = (int)t.y; z < t.yMax; z++)
                    {
                        for (int dx = -1; dx <= 1; dx++)
                            for (int dz = -1; dz <= 1; dz++)
                                if (at.TryGetValue((long)(x + dx + 1) << 32 | (uint)(z + dz + 1), out int o)) part[root(i)] = root(o);
                        at[(long)(x + 1) << 32 | (uint)(z + 1)] = i;
                    }
            }
            var mineOf = new List<Box>();
            foreach (var chain in Enumerable.Range(0, things.Count).GroupBy(root))
            {
                Box box = things[chain.First()];
                foreach (int i in chain) box = box.With(things[i]);
                if (box.w > SceneMaxW || box.h > SceneMaxH)
                {
                    mineOf.AddRange(chain.Where(i => near[i] == stop).Select(i => things[i]));
                    continue;
                }
                float all = chain.Sum(i => things[i].w * things[i].h), mine = chain.Where(i => near[i] == stop).Sum(i => things[i].w * things[i].h);
                int most = chain.GroupBy(i => near[i]).OrderByDescending(g => g.Sum(i => things[i].w * things[i].h)).First().Key;
                if (most == stop || mine * 3 >= all) mineOf.AddRange(chain.Select(i => things[i]));
            }
            return mineOf;
        }

        internal const int PatchMax = 600;      // cells: a moat of 154 and a floor of 297 are staged, a lake or a river is the landscape

        /// <summary>The rows of cells of each patch of staged ground (pits, pools, floors) in a part of the map. kind: 0 for the
        /// ground that the map was made with, else a number for each sort. A patch of more than maxCells is the landscape.</summary>
        internal static List<Box> Patches(int x0, int z0, int w, int h, Func<int, int, int> kind, int maxCells)
        {
            var sort = new int[w, h];
            var patch = new int[w, h];
            var size = new List<int> { 0 };
            for (int x = 0; x < w; x++) for (int z = 0; z < h; z++) sort[x, z] = kind(x0 + x, z0 + z);
            var todo = new Stack<KeyValuePair<int, int>>();
            for (int x = 0; x < w; x++)
                for (int z = 0; z < h; z++)
                {
                    if (sort[x, z] == 0 || patch[x, z] != 0) continue;
                    int id = size.Count, k = sort[x, z];
                    size.Add(0);
                    patch[x, z] = id;
                    todo.Push(new KeyValuePair<int, int>(x, z));
                    while (todo.Count > 0)
                    {
                        var c = todo.Pop();
                        size[id]++;
                        for (int d = 0; d < 4; d++)
                        {
                            int nx = c.Key + (d == 0 ? 1 : d == 1 ? -1 : 0), nz = c.Value + (d == 2 ? 1 : d == 3 ? -1 : 0);
                            if (nx < 0 || nz < 0 || nx >= w || nz >= h || patch[nx, nz] != 0 || sort[nx, nz] != k) continue;
                            patch[nx, nz] = id;
                            todo.Push(new KeyValuePair<int, int>(nx, nz));
                        }
                    }
                }
            var rows = new List<Box>();
            for (int z = 0; z < h; z++)
                for (int x = 0, x1; x < w; x = x1)
                {
                    int id = patch[x, z];
                    x1 = x + 1;
                    if (id == 0 || size[id] > maxCells) continue;
                    while (x1 < w && patch[x1, z] == id) x1++;
                    rows.Add(new Box(x0 + x, z0 + z, x1 - x, 1));
                }
            return rows;
        }

        internal const float NearPx = 38f, FarPx = 14f;           // the closest and the farthest view, as the width of a cell

        internal struct View { public float CellPx, X, Z; public bool Whole; }

        /// <summary>The camera that shows the sign and its scene together, as close as they fit. sign: its box around the sign's
        /// cell (x, y from the cell's centre, y downwards), the posts included. left/right/top/bottom: the edges of the screen
        /// that the game's own bars take. Whole = false when even the farthest view cuts the scene: the sign is then whole.</summary>
        internal static View Fit(Box scene, float signX, float signZ, Box sign, float screenW, float screenH,
            float left, float right, float top, float bottom, float minPx, float maxPx)
        {
            float w = screenW - left - right, h = screenH - top - bottom;
            float lo = Math.Max(FarPx, minPx), hi = Math.Max(lo, Math.Min(NearPx, maxPx)), px = hi;
            Box u = Union(scene, signX, signZ, sign, px);
            while (px > lo && (u.w > w || u.h > h))
            {
                px = Math.Max(lo, px - 0.5f);
                u = Union(scene, signX, signZ, sign, px);
            }
            bool whole = u.w <= w && u.h <= h;
            float cx = u.x + u.w / 2f, cz = u.y + u.h / 2f;
            if (!whole)
            {
                cx = Keep(cx, signX * px + sign.x, signX * px + sign.xMax, w);
                cz = Keep(cz, signZ * px - sign.yMax, signZ * px - sign.y, h);
            }
            return new View { CellPx = px, Whole = whole, X = (cx + (right - left) / 2f) / px, Z = (cz + (top - bottom) / 2f) / px };
        }

        private static Box Union(Box scene, float signX, float signZ, Box sign, float px) =>
            new Box(scene.x * px, scene.y * px, scene.w * px, scene.h * px)
                .With(new Box(signX * px + sign.x, signZ * px - sign.yMax, sign.w, sign.h));

        /// <summary>Move the centre of a span so that lo..hi stands inside it.</summary>
        private static float Keep(float centre, float lo, float hi, float span) =>
            hi - lo >= span ? (lo + hi) / 2f : Math.Min(lo + span / 2f, Math.Max(hi - span / 2f, centre));

        // ------------------------------------------------------------------------------------------ where the posts stand

        internal const float Never = 1000f;      // the cost of covering a sign, a creature or the edge of the screen
        internal const int Sides = 10, Steps = 11;
        internal const float Gap = 4f, StepPx = 24f;

        internal struct Place { public Box Box; public int Side, Step; public float Cost; public bool Clear => Cost < Never; }

        /// <summary>The box of a strip of w x h beside a sign: below, above, right or left of it, step by step farther out.</summary>
        internal static Box Beside(Box sign, float w, float h, int side, int step)
        {
            float d = Gap + step * StepPx;
            if (side < 6)
            {
                float x = side % 3 == 0 ? sign.x : side % 3 == 1 ? sign.x + (sign.w - w) / 2f : sign.xMax - w;
                return new Box(x, side < 3 ? sign.yMax + d : sign.y - d - h, w, h);
            }
            return new Box(side < 8 ? sign.xMax + d : sign.x - d - w, side % 2 == 0 ? sign.y : sign.yMax - h, w, h);
        }

        /// <summary>The best place beside the sign: the cheapest by cost, the nearer one when two cost the same. The place that it
        /// had stays while it is clear and little dearer than the best, so that a post does not jump about.</summary>
        internal static Place Put(Box sign, float w, float h, Func<Box, float> cost, int hadSide = -1, int hadStep = 0)
        {
            var best = new Place { Cost = float.MaxValue };
            float bestAll = float.MaxValue;
            for (int step = 0; step < Steps; step++)
                for (int side = 0; side < Sides; side++)
                {
                    float extra = 0.2f * step + 0.01f * side;
                    if (extra >= bestAll) continue;
                    Box b = Beside(sign, w, h, side, step);
                    float c = cost(b);
                    if (c + extra < bestAll) { bestAll = c + extra; best = new Place { Box = b, Side = side, Step = step, Cost = c }; }
                }
            if (hadSide < 0) return best;
            Box had = Beside(sign, w, h, hadSide, hadStep);
            float hc = cost(had);
            return hc < Never && hc + 0.2f * hadStep <= bestAll + 1.5f ? new Place { Box = had, Side = hadSide, Step = hadStep, Cost = hc } : best;
        }
    }
}
