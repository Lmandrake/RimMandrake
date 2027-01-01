using System;
using System.Collections.Generic;
using System.Reflection;
using System.Text;

namespace RimMandrake.Biomes
{
    // The Rust Cathedral from orbit: rusty land with many small looted structures, none wider than about one tile. This file says what stands where; RM_WorldLookRuins.cs
    // lays the pictures. Page: design/specs/2026-12-29-world-map-look/CATHEDRAL_SMALL_STRUCTURES.md. PURE: no Unity and no RimWorld here, so that
    // src/RimMandrake/BiomesShell/selftest_world_map_looks.py runs this code against the layout that the user accepted (accepted_layout.json).

    /// <summary>What a tile of the city holds, as "deck:name". The map builder of the Rust Cathedral (RM_CityWorld.Dealt) is asked by name, so that a landing agrees with the
    /// picture and this mod loads without that one. Where the class is not there, the same cards are drawn here by the same rules, from the seed of the world and the number of the tile.</summary>
    public static class RM_CityDeal
    {
        public const string Builder = "RimMandrake.RustCathedral.City.RM_CityWorld";

        /// <summary>The way to ask the map builder, or null where no mod on the list has it.</summary>
        public static MethodInfo Ask(Type layer)
        {
            foreach (Assembly a in AppDomain.CurrentDomain.GetAssemblies())
            {
                MethodInfo m = a.GetType(Builder, false)?.GetMethod("Dealt", BindingFlags.Public | BindingFlags.Static, null, new[] { layer, typeof(int) }, null);
                if (m != null && typeof(IEnumerable<string>).IsAssignableFrom(m.ReturnType)) return m;
            }
            return null;
        }

        /// <summary>ask: the way to the map builder, or null.</summary>
        public static HashSet<string> Of(MethodInfo ask, object layer, int tile, int world, string belt)
            => ask != null ? new HashSet<string>((IEnumerable<string>)ask.Invoke(null, new[] { layer, tile })) : Draw(world, tile, belt);

        // The cards, weights and rules of CityDeal.Default of the map builder (mod version 0.3.6), for the four decks that are seen from orbit.
        sealed class Card { public string deck, name; public float weight; public string belts; }
        static Card C(string deck, string name, float weight, string belts = null) => new Card { deck = deck, name = name, weight = weight, belts = belts };
        static readonly string[] Decks = { "sector", "quarter", "piece", "mystery" };
        static readonly float[] Second = { 0f, 0.35f, 0.12f, 0.22f };      // the share of tiles that take a second card of the deck
        static readonly Card[] Cards =
        {
            C("sector", "plain", 74f), C("sector", "dead", 12f, "rim outer inner"), C("sector", "live", 14f, "inner court"),
            C("quarter", "port", 6f), C("quarter", "foundry", 6f), C("quarter", "housing", 6f), C("quarter", "weapons", 6f), C("quarter", "yards", 2.4f), C("quarter", "stacks", 2.4f, "outer inner court"),
            C("quarter", "breakers", 2.4f, "rim outer inner"), C("quarter", "waterworks", 2.4f), C("quarter", "earfield", 1f, "inner court"), C("quarter", "cellbanks", 2.4f, "outer inner court"),
            C("piece", "mount", 6f), C("piece", "spiral", 3f), C("piece", "battery", 3f), C("piece", "sump", 3f), C("piece", "stepwell", 2.4f), C("piece", "muster", 2.4f, "outer inner court"),
            C("mystery", "labyrinth", 6f), C("mystery", "missingGun", 8f), C("mystery", "procession", 4f), C("mystery", "groove", 4f), C("mystery", "floodedNave", 4f),
            C("mystery", "quarriedMount", 4f), C("mystery", "lastWorker", 2.4f),
        };
        static readonly string[,] Never = { { "piece:mount", "piece:spiral" }, { "piece:stepwell", "piece:sump" }, { "piece:muster", "mystery:procession" }, { "sector:dead", "mystery:lastWorker" } };
        static readonly string[,] Together = { { "quarter:weapons", "battery" }, { "quarter:waterworks", "stepwell" } };      // they pull a great piece
        static readonly float[] Pull = { 0.6f, 0.3f };

        public static HashSet<string> Draw(int world, int tile, string belt)
        {
            int seed = Combine(world, tile);
            var have = new HashSet<string>();
            for (int k = 0; k < Decks.Length; k++)
            {
                string deck = Decks[k];
                var rng = new Rng(seed * 49979687L + 1013L * k + 17);
                int want = rng.Value >= 1f - Second[k] ? 2 : 1, got = 0;
                if (deck == "piece")
                    for (int r = 0; r < Pull.Length; r++)
                    {
                        bool pulled = rng.Value < Pull[r];
                        if (pulled && got < want && have.Contains(Together[r, 0]) && Fits(Array.Find(Cards, c => c.deck == deck && c.name == Together[r, 1]), belt, have) && have.Add(deck + ":" + Together[r, 1])) got++;
                    }
                while (got < want)
                {
                    var open = new List<Card>(); float sum = 0f;
                    foreach (Card c in Cards) if (c.deck == deck && Fits(c, belt, have)) { open.Add(c); sum += c.weight; }
                    if (open.Count == 0) break;
                    float w = rng.Value * sum; int i = 0;
                    while (i < open.Count - 1 && (w -= open[i].weight) > 0f) i++;
                    have.Add(deck + ":" + open[i].name); got++;
                }
            }
            return have;
        }

        static bool Fits(Card c, string belt, HashSet<string> have)
        {
            string key = c.deck + ":" + c.name;
            if (have.Contains(key) || c.belts != null && Array.IndexOf(c.belts.Split(' '), belt) < 0) return false;
            for (int r = 0; r < Never.GetLength(0); r++) if (Never[r, 0] == key && have.Contains(Never[r, 1]) || Never[r, 1] == key && have.Contains(Never[r, 0])) return false;
            return key != "mystery:missingGun" || have.Contains("piece:battery");
        }

        /// <summary>Gen.HashCombineInt of the game.</summary>
        static int Combine(int seed, int value) { unchecked { return (int)(seed ^ (value + 2654435769u + (seed << 6) + (seed >> 2))); } }

        sealed class Rng
        {
            ulong s;
            public Rng(long seed)
            {
                unchecked
                {
                    ulong z = (ulong)seed + 0x9E3779B97F4A7C15UL;
                    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9UL;
                    z = (z ^ (z >> 27)) * 0x94D049BB133111EBUL;
                    s = z ^ (z >> 31);
                    if (s == 0) s = 0x1234567UL;
                }
            }
            ulong Next() { unchecked { s ^= s >> 12; s ^= s << 25; s ^= s >> 27; return s * 2685821657736338717UL; } }
            public float Value => (Next() >> 40) / 16777216f;
        }
    }

    /// <summary>Where each small structure lies, how wide, whole or ruined. Every length is in tile widths. Nothing here knows the camera.</summary>
    public static class RM_CityRuins
    {
        public const int Avenue = -1;

        public struct Stamp
        {
            public int tile, cell;                   // cell of the sheet of 4 x 4, or Avenue
            public bool ruined;
            public double x, y, z, wide, high, turn; // its place on a planet of radius 1; turn: degrees against the clock
            public double alpha, r, g, b;
        }

        public sealed class Tile
        {
            public int id;
            public double x, y, z, hub;              // its place on a planet of radius 1; tiles to the hub
            public string belt;
            public HashSet<string> holds;
        }

        /// <summary>Beside the hub lies its court, a tile with open country beside it is the rim, and the inner belt reaches 3.5 tiles out (RM_CityWorld.BeltOf).</summary>
        public static string Belt(double hub, bool edge) => hub < 1.5 ? "court" : edge ? "rim" : hub <= 3.5 ? "inner" : "outer";

        static readonly string[] Pieces = { "mount", "spiral", "battery", "stepwell", "sump", "muster" };          // the cells 0 to 5; the order of the map builder is another:
        static readonly string[] PieceOrder = { "mount", "spiral", "battery", "sump", "stepwell", "muster" };
        static readonly string[] Quarters = { "port", "foundry", "housing", "weapons", "yards", "stacks", "breakers", "waterworks", "earfield", "cellbanks" };
        static readonly int[] QuarterCell = { 6, 9, 15, 8, 7, 13, 12, 11, 7, 10 };
        static readonly int[] Crumbs = { 15, 12, 8, 9, 10 };
        const int Maze = 14, Rays = 14;
        // seven long waves over the land: where the ruins stand thick and where the rust is open, so that no grid of tiles shows
        static readonly double[,] Waves =
        {
            { 0.018681, 0.742907, 0.669134, 0.180167 }, { -0.358322, -0.634203, 0.685122, 0.814980 }, { 0.294668, -0.728824, 0.618050, 3.211529 }, { 0.860425, -0.172705, -0.479418, 4.948889 },
            { 0.955779, -0.234773, -0.177110, 3.448193 }, { -0.486014, -0.845660, 0.220565, 3.037163 }, { -0.898392, -0.380838, -0.218756, 5.037833 },
        };

        // ---- a number from 0 to 1 for a tile and a purpose, the one that the accepted stills were drawn with: CRC-32 of "(tile, 'purpose')" or "(tile, 'purpose', i)"
        static double H(int tile, string what, int i = -1)
        {
            uint c = 0xFFFFFFFFu;
            foreach (byte b in Encoding.ASCII.GetBytes("(" + tile + ", '" + what + "'" + (i < 0 ? "" : ", " + i) + ")"))
            {
                c ^= b;
                for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? c >> 1 ^ 0xEDB88320u : c >> 1;
            }
            return (c ^ 0xFFFFFFFFu) % 100003 / 100003.0;
        }

        static void Frame(double x, double y, double z, out double ex, out double ez, out double nx, out double ny, out double nz)
        {
            // east = up x (0, 1, 0) has no y; north = east x up
            double l = Math.Max(1e-9, Math.Sqrt(x * x + z * z));
            ex = -z / l; ez = x / l;
            nx = -ez * y; ny = ez * x - ex * z; nz = ex * y;
        }

        static double Clip(double v, double lo, double hi) => Math.Max(lo, Math.Min(hi, v));
        static double Mod(double a, double b) => a - b * Math.Floor(a / b);

        /// <summary>How light and how red the rust ground of a tile is: dark at the hub, orange at the border.</summary>
        public static void Tone(Tile t, out double r, out double g, out double b)
        {
            double k = 0.93 + 0.14 * H(t.id, "g");
            if (t.hub < 2.6) { r = 0.80; g = 0.80; b = 0.84; }
            else if (t.belt == "rim") { r = 1.08; g = 0.99; b = 0.92; }
            else if (t.hub < 5) { r = 0.92; g = 0.90; b = 0.90; }
            else { r = 1.0; g = 0.96; b = 0.93; }
            r *= k; g *= k; b *= k;
        }

        /// <summary>All but the great mount, in the order in which they are drawn: the avenues, then the structures from north to south. hub: its place; wide: the width of a tile on a planet of radius 1.</summary>
        public static List<Stamp> Lay(List<Tile> tiles, double hx, double hy, double hz, double wide)
        {
            var o = new List<Stamp>(); var s = new List<KeyValuePair<double, Stamp>>();
            Frame(hx, hy, hz, out double ex, out double ez, out double nx, out double ny, out double nz);
            var rows = new List<Tile>(tiles);
            rows.Sort((a, b) => a.y != b.y ? b.y.CompareTo(a.y) : a.id.CompareTo(b.id));
            foreach (Tile t in rows)
            {
                // a short broken piece of an avenue that points to the hub: the wheel is only a hint
                double wx = t.x - hx, wy = t.y - hy, wz = t.z - hz, bear = Math.Atan2(wx * nx + wy * ny + wz * nz, wx * ex + wz * ez);
                double ray = (Math.Round((bear * 180 / Math.PI - 9) * Rays / 360) * 360 / Rays + 9) * Math.PI / 180;
                if (Math.Abs(t.hub * Math.Sin(bear - ray)) > 0.5 || H(t.id, "av") > (t.hub < 4 ? 0.85 : 0.62)) continue;
                double far = (t.hub + 0.3 * (H(t.id, "r") - 0.5)) * wide, c = Math.Cos(far), q = Math.Sin(far), cr = Math.Cos(ray), sr = Math.Sin(ray);
                o.Add(new Stamp { tile = t.id, cell = Avenue, x = hx * c + (ex * cr + nx * sr) * q, y = hy * c + ny * sr * q, z = hz * c + (ez * cr + nz * sr) * q,
                    wide = 0.75 + 0.35 * H(t.id, "l"), high = 0.17, turn = ray * 180 / Math.PI, alpha = t.hub < 4 ? 0.72 : 0.5, r = 0.86, g = 0.82, b = 0.78 });
            }
            foreach (Tile t in tiles)
            {
                Frame(t.x, t.y, t.z, out ex, out ez, out nx, out ny, out nz);
                void Put(int cell, double size, double east, double north, double turn, double alpha, bool bad)
                {
                    double x = t.x + (ex * east + nx * north) * wide, y = t.y + ny * north * wide, z = t.z + (ez * east + nz * north) * wide, l = Math.Sqrt(x * x + y * y + z * z);
                    bool close = t.belt == "court" || t.belt == "inner";
                    s.Add(new KeyValuePair<double, Stamp>(t.y + north * wide, new Stamp { tile = t.id, cell = cell, ruined = bad, x = x / l, y = y / l, z = z / l, wide = size, high = size, turn = turn, alpha = alpha,
                        r = bad ? 1.0 : close ? 0.86 : 0.96, g = bad ? 0.99 : close ? 0.86 : 0.96, b = bad ? 0.97 : close ? 0.90 : 0.97 }));
                }
                bool dead = t.holds.Contains("sector:dead"), near = t.belt == "court" || t.belt == "inner", rim = t.belt == "rim", away = t.hub > 4.2;
                double ruin = (t.belt == "court" ? 0 : t.belt == "inner" ? 0.10 : rim ? 0.95 : 0.15 + 0.075 * Math.Min(t.hub, 9)) + (dead ? 0.35 : t.holds.Contains("sector:live") ? -0.4 : 0);
                bool ruined = H(t.id, "ruin") < ruin;
                var pictures = new List<int>();
                string great = Array.Find(PieceOrder, p => t.holds.Contains("piece:" + p));
                if (great != null) pictures.Add(Array.IndexOf(Pieces, great));
                int second = pictures.Count;
                for (int i = 0; i < Quarters.Length; i++) if (t.holds.Contains("quarter:" + Quarters[i])) pictures.Add(QuarterCell[i]);
                if (pictures.Count == 0) continue;
                if (second == 1 && pictures.Count > 1 && H(t.id, "o") >= 0.5) { int p = pictures[0]; pictures[0] = pictures[1]; pictures[1] = p; }
                if (pictures.Count > 1 && t.holds.Contains("mystery:labyrinth") && H(t.id, "lab") < 0.5) pictures[1] = Maze;

                double thick = 0;                    // -1 = open rust ... 1 = thick ruins
                for (int i = 0; i < Waves.GetLength(0); i++) thick += Math.Sin((t.x * Waves[i, 0] + t.y * Waves[i, 1] + t.z * Waves[i, 2]) / wide * (0.55 + 0.18 * i) + Waves[i, 3]) / 3.2;
                thick += 0.9 * (H(t.id, "s") - 0.5) + (near ? 0.5 : 0) - (rim ? 0.35 : 0) - (dead ? 0.5 : 0);
                double size = Clip(0.80 + (away ? 0.40 : 0.22) * thick + (away ? 0.06 : 0), 0.42, 1.04), seen = Clip(0.92 + 0.25 * thick, 0.55, 1);
                double tx = hx - t.x, ty = hy - t.y, tz = hz - t.z, toHub = Math.Atan2(tx * nx + ty * ny + tz * nz, tx * ex + tz * ez) * 180 / Math.PI;
                double turned = (Mod(toHub + 45, 90) - 45) * 0.55;       // a wall leans toward the hub, but not by its full angle: the light comes from the left
                double a = H(t.id, "a") * 2 * Math.PI, off = 0.10 + 0.20 * H(t.id, "j"), cx = Math.Cos(a) * off, cy = Math.Sin(a) * off;
                Put(pictures[0], size, cx, cy, turned, seen, ruined);
                for (int i = 0; i + 1 < pictures.Count; i++)
                {
                    if (thick < (away ? -0.05 : -0.55)) continue;         // far out a tile with a small main structure shows nothing else, or the ruins turn into gravel
                    double a2 = a + Math.PI + (H(t.id, "b", i) - 0.5) * 1.6 + i * 1.5, far = (0.30 + 0.16 * H(t.id, "k", i)) * 1.25;
                    Put(pictures[i + 1], size * (0.42 + 0.16 * H(t.id, "w", i)), cx + Math.Cos(a2) * far, cy + Math.Sin(a2) * far, turned, seen * 0.95, ruined);
                }
                for (int i = 0; i < (thick > -0.2 ? away ? 1 : 3 : away ? 0 : 1); i++)      // walls and stalls that the rust has nearly taken
                {
                    double a3 = H(t.id, "c", i) * 6.283, far = 0.42 + 0.16 * H(t.id, "d", i);
                    Put(Crumbs[(int)(H(t.id, "e", i) * 5)], 0.24 + 0.14 * H(t.id, "f", i), Math.Cos(a3) * far, Math.Sin(a3) * far, turned, 0.55 * seen, ruined);
                }
            }
            // the more southern one lies in front; of equals the later one, as it was laid
            var order = new int[s.Count];
            for (int i = 0; i < order.Length; i++) order[i] = i;
            Array.Sort(order, (a, b) => s[a].Key != s[b].Key ? s[b].Key.CompareTo(s[a].Key) : a.CompareTo(b));
            foreach (int i in order) o.Add(s[i].Value);
            return o;
        }
    }
}
