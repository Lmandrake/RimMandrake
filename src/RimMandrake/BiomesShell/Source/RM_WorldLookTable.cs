using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Xml;

namespace RimMandrake.Biomes
{
    // The numbers of the looks of the world map, read from WorldLooks/looks.xml and WorldLooks/landforms.xml of the shipped mod. A look is
    // data: a new look is a new <look> block and a new folder of pictures. PURE: no Unity and no RimWorld here, so that
    // src/RimMandrake/BiomesShell/selftest_world_map_looks.py compiles this file alone and reads the real table with it.
    public sealed class RM_WorldLookTable
    {
        public sealed class Node
        {
            readonly string where;
            readonly Dictionary<string, string> at = new Dictionary<string, string>();
            public Node(string where, XmlNode n)
            {
                this.where = where;
                if (n?.Attributes != null) foreach (XmlAttribute a in n.Attributes) at[a.Name] = a.Value;
            }
            public bool Has(string k) => at.ContainsKey(k);
            public string Text(string k, string otherwise = null) => at.TryGetValue(k, out string v) ? v : otherwise;
            /// <summary>A number that must stand in the table.</summary>
            public float Num(string k) => at.TryGetValue(k, out string v) ? float.Parse(v, CultureInfo.InvariantCulture)
                : throw new InvalidDataException("looks.xml: " + where + " has no " + k);
            public float Num(string k, float otherwise) => at.TryGetValue(k, out string v) ? float.Parse(v, CultureInfo.InvariantCulture) : otherwise;
            /// <summary>red,green,blue of 0 to 255, given back as 0 to 1; null when it is not there.</summary>
            public float[] Colour(string k) => at.TryGetValue(k, out string v) ? Numbers(v, 255f) : null;
            public float[] Triple(string k) => at.TryGetValue(k, out string v) ? Numbers(v, 1f) : new[] { 1f, 1f, 1f };
            float[] Numbers(string v, float by)
            {
                string[] p = v.Split(',');
                if (p.Length != 3) throw new InvalidDataException("looks.xml: " + where + ": not three numbers: " + v);
                var o = new float[3];
                for (int i = 0; i < 3; i++) o[i] = float.Parse(p[i], CultureInfo.InvariantCulture) / by;
                return o;
            }
        }

        public sealed class Look
        {
            public string key, label, blurb;
            public readonly Dictionary<string, Node> part = new Dictionary<string, Node>();
            public readonly Dictionary<string, Node> biome = new Dictionary<string, Node>();
            public readonly Dictionary<string, float[]> water = new Dictionary<string, float[]>();
            public readonly Dictionary<string, Node> riverKind = new Dictionary<string, Node>(), roadKind = new Dictionary<string, Node>();
            public readonly Dictionary<string, float[]> riverOver = new Dictionary<string, float[]>();
            public readonly Dictionary<string, Node> nameOver = new Dictionary<string, Node>();
            public Node this[string name] => part.TryGetValue(name, out Node n) ? n : new Node(key + "/" + name, null);
            public bool Has(string name) => part.ContainsKey(name);
        }

        public sealed class Form
        {
            public string sheet;
            public int cell;
            public bool ownColour, coast, land;    // land = it is made of the ground it lies on
        }

        public readonly List<Look> looks = new List<Look>();
        public readonly Dictionary<string, List<Form>> forms = new Dictionary<string, List<Form>>();
        public int grid = 4;

        public Look Find(string key)
        {
            foreach (Look l in looks) if (l.key == key) return l;
            return null;
        }

        public static RM_WorldLookTable Read(string folder)
        {
            var t = new RM_WorldLookTable();
            var doc = new XmlDocument();
            doc.Load(Path.Combine(folder, "looks.xml"));
            foreach (XmlNode ln in doc.DocumentElement.SelectNodes("look"))
            {
                var l = new Look { key = ln.Attributes["key"].Value, label = ln.Attributes["label"].Value, blurb = ln.Attributes["blurb"].Value };
                foreach (XmlNode n in ln.ChildNodes)
                {
                    if (n.NodeType != XmlNodeType.Element) continue;
                    string def = n.Attributes["def"]?.Value;
                    if (n.Name == "biome") l.biome[def] = new Node(l.key + "/" + def, n);
                    else if (n.Name == "water") l.water[def] = new Node(l.key + "/" + def, n).Colour("colour");
                    else l.part[n.Name] = new Node(l.key + "/" + n.Name, n);
                    if (n.Name != "rivers" && n.Name != "roads" && n.Name != "names") continue;
                    foreach (XmlNode k in n.ChildNodes)
                    {
                        if (k.NodeType != XmlNodeType.Element) continue;
                        var kn = new Node(l.key + "/" + n.Name + "/" + k.Name, k);
                        if (n.Name == "names") l.nameOver[kn.Text("biome")] = kn;
                        else if (k.Name == "kind") (n.Name == "rivers" ? l.riverKind : l.roadKind)[kn.Text("def")] = kn;
                        else if (k.Name == "over") l.riverOver[kn.Text("biome")] = kn.Colour("colour");
                    }
                }
                t.looks.Add(l);
            }
            doc = new XmlDocument();
            doc.Load(Path.Combine(folder, "landforms.xml"));
            t.grid = int.Parse(doc.DocumentElement.Attributes["grid"].Value, CultureInfo.InvariantCulture);
            foreach (XmlNode n in doc.DocumentElement.SelectNodes("form"))
            {
                string def = n.Attributes["landmark"].Value;
                if (!t.forms.TryGetValue(def, out List<Form> list)) t.forms[def] = list = new List<Form>();
                list.Add(new Form { sheet = n.Attributes["sheet"].Value, cell = int.Parse(n.Attributes["cell"].Value, CultureInfo.InvariantCulture),
                    ownColour = n.Attributes["own"].Value == "true", coast = n.Attributes["coast"].Value == "true",
                    land = n.Attributes["land"].Value == "true" });
            }
            return t;
        }
    }

    /// <summary>The hub of a city that covers many tiles: in its largest patch of touching tiles, the tile that lies deepest inside, counted from the edge of the
    /// patch; of equals the lowest number. The map of the Rust Cathedral itself finds its hub by the same rule (RM_CityWorld.FindHub), so the wheel that is
    /// painted on the planet turns round the tile on which the great mount stands. PURE.</summary>
    public static class RM_WheelHub
    {
        /// <summary>depth: 0 outside the largest patch, 1 at its edge, more inside. Gives back the hub, or -1 when no tile is of the city.</summary>
        public static int Find(int[][] near, bool[] city, out int[] depth)
        {
            int n = city.Length, best = 0, most = 0, patches = 0, hub = -1;
            var patch = new int[n];
            var row = new List<int>();
            depth = new int[n];
            for (int t = 0; t < n; t++)
            {
                if (!city[t] || patch[t] != 0) continue;
                patches++;
                row.Clear(); row.Add(t); patch[t] = patches;
                for (int q = 0; q < row.Count; q++)
                    foreach (int o in near[row[q]]) if (city[o] && patch[o] == 0) { patch[o] = patches; row.Add(o); }
                if (row.Count > most) { most = row.Count; best = patches; }
            }
            if (best == 0) return -1;
            row.Clear();
            for (int t = 0; t < n; t++)
            {
                if (patch[t] != best) continue;
                if (hub < 0) hub = t;                // a planet that is all city has no edge
                bool edge = false;
                foreach (int o in near[t]) edge |= patch[o] != best;
                if (edge) { depth[t] = 1; row.Add(t); }
            }
            for (int q = 0; q < row.Count; q++)
            {
                int t = row[q];
                if (depth[t] > depth[hub] || depth[t] == depth[hub] && t < hub) hub = t;
                foreach (int o in near[t]) if (patch[o] == best && depth[o] == 0) { depth[o] = depth[t] + 1; row.Add(o); }
            }
            return hub;
        }
    }

    /// <summary>What the drawing must know of a picture before it can recolour it: its mean colour, how far its light varies, and the mean
    /// light of each cell of a sheet. Read from the small copies inside a .dds file (BC1 or BC3, rows from the bottom up). PURE.</summary>
    public static class RM_DdsStats
    {
        public sealed class Result
        {
            public float[] mean = { 0.5f, 0.5f, 0.5f };
            public float spread = 0.1f;
            public float[] cellLight;    // row by row from the top, as the picture is seen
        }

        public static Result Read(byte[] file, int grid)
        {
            if (file.Length < 128 || file[0] != 'D' || file[1] != 'D' || file[2] != 'S') throw new InvalidDataException("not a .dds file");
            int h = BitConverter.ToInt32(file, 12), w = BitConverter.ToInt32(file, 16), mips = Math.Max(1, BitConverter.ToInt32(file, 28));
            string code = System.Text.Encoding.ASCII.GetString(file, 84, 4);
            int size = code == "DXT1" ? 8 : code == "DXT5" ? 16 : throw new InvalidDataException("a .dds file of kind " + code + "; DXT1 or DXT5 is needed");
            int at = 128, mip = 0;
            while (mip + 1 < mips && w > 512) { at += ((w + 3) / 4) * ((h + 3) / 4) * size; w = Math.Max(1, w / 2); h = Math.Max(1, h / 2); mip++; }
            int bw = (w + 3) / 4, bh = (h + 3) / 4;
            if (file.Length < at + bw * bh * size) throw new InvalidDataException("a .dds file that ends too early");
            var res = new Result();
            double r = 0, g = 0, b = 0, y2 = 0;
            var cy = new double[grid * grid]; var ca = new double[grid * grid];
            var c = new float[4, 3]; var alpha = new float[8];
            for (int by = 0; by < bh; by++)
                for (int bx = 0; bx < bw; bx++, at += size)
                {
                    int o = at + size - 8, c0 = file[o] | file[o + 1] << 8, c1 = file[o + 2] | file[o + 3] << 8;
                    Unpack(c0, c, 0); Unpack(c1, c, 1);
                    bool four = size == 16 || c0 > c1;
                    for (int k = 0; k < 3; k++)
                    {
                        c[2, k] = four ? (2 * c[0, k] + c[1, k]) / 3f : (c[0, k] + c[1, k]) / 2f;
                        c[3, k] = four ? (c[0, k] + 2 * c[1, k]) / 3f : 0f;
                    }
                    ulong abits = 0;
                    if (size == 16)
                    {
                        float a0 = file[at] / 255f, a1 = file[at + 1] / 255f;
                        alpha[0] = a0; alpha[1] = a1;
                        for (int k = 2; k < 8; k++) alpha[k] = a0 > a1 ? ((8 - k) * a0 + (k - 1) * a1) / 7f : k < 6 ? ((6 - k) * a0 + (k - 1) * a1) / 5f : k == 6 ? 0f : 1f;
                        for (int k = 0; k < 6; k++) abits |= (ulong)file[at + 2 + k] << (8 * k);
                    }
                    for (int p = 0; p < 16; p++)
                    {
                        int q = file[o + 4 + p / 4] >> (2 * (p % 4)) & 3;
                        float y = (c[q, 0] + c[q, 1] + c[q, 2]) / 3f;
                        r += c[q, 0]; g += c[q, 1]; b += c[q, 2]; y2 += y * y;
                        if (grid <= 1) continue;
                        float a = size == 16 ? alpha[(int)(abits >> (3 * p) & 7)] : 1f;
                        int px = Math.Min(w - 1, bx * 4 + p % 4), py = h - 1 - Math.Min(h - 1, by * 4 + p / 4);
                        int cell = py * grid / h * grid + px * grid / w;
                        cy[cell] += a * y; ca[cell] += a;
                    }
                }
            double n = bw * bh * 16.0;
            res.mean = new[] { (float)(r / n), (float)(g / n), (float)(b / n) };
            double my = (r + g + b) / (3 * n);
            res.spread = (float)Math.Sqrt(Math.Max(0, y2 / n - my * my));
            res.cellLight = new float[grid * grid];
            for (int i = 0; i < res.cellLight.Length; i++) res.cellLight[i] = ca[i] > 1 ? (float)(cy[i] / ca[i]) : 0.5f;
            return res;
        }

        static void Unpack(int v, float[,] c, int i)
        {
            c[i, 0] = (v >> 11 & 31) / 31f; c[i, 1] = (v >> 5 & 63) / 63f; c[i, 2] = (v & 31) / 31f;
        }
    }

    /// <summary>The flat charts that carry the pictures. The camera of the planet keeps north up, so a picture stands upright and lit from the
    /// left only when its own up runs north. A chart is a map of Mercator about its own middle: north is straight up at each of its points, so
    /// two charts that melt into each other show no turn; only the size of the picture varies a little from north to south. Near a pole
    /// north turns quickly and the size would run away: there the map is rolled into a cone, half of it at first, and at the pole itself
    /// it is a flat patch. PURE.</summary>
    public static class RM_NorthUp
    {
        public const int Charts = 72;
        const double Cone = 0.92, Patch = 0.97;          // the sine of the latitude of the middle: two charts at each pole are half a cone, one is a patch

        public static void Middle(int i, out double x, out double y, out double z)
        {
            double t = i + 0.5, ph = Math.Acos(1 - 2 * t / Charts), th = Math.PI * (1 + Math.Sqrt(5)) * t;
            x = Math.Cos(th) * Math.Sin(ph); y = Math.Cos(ph); z = Math.Sin(th) * Math.Sin(ph);
        }

        /// <summary>The place of a point of the unit planet on a chart, as long as on the ground at the middle: u runs east, v runs south,
        /// because the game puts the top row of a picture at v = 0.</summary>
        public static void Place(int chart, double x, double y, double z, out double u, out double v)
        {
            Middle(chart, out double mx, out double my, out double mz);
            double c = Math.Sqrt(mx * mx + mz * mz);                                 // the cosine of the latitude of the middle
            double east = Math.Atan2(z * mx - x * mz, x * mx + z * mz), up = High(y) - High(my);
            double k = Math.Abs(my) < Cone ? 0 : Math.Sign(my) * (Math.Abs(my) < Patch ? 0.5 : 1.0);
            if (k == 0) { u = east * c; v = -up * c; return; }
            double far = c / k, r = far * Math.Exp(-k * up);                         // the way to the tip of the cone, from the middle and from here
            u = r * Math.Sin(k * east);
            v = r * Math.Cos(k * east) - far;
        }

        static double High(double y)
        {
            y = Math.Max(-0.9999999, Math.Min(0.9999999, y));
            return 0.5 * Math.Log((1 + y) / (1 - y));
        }
    }

    /// <summary>The thin snow on the cold land of the planet. PURE.</summary>
    public static class RM_ThinSnow
    {
        /// <summary>0 where the mean temperature of a tile is at `from` or warmer, 1 where it is at `full` or colder, with a soft rise between them.</summary>
        public static float Cold(float mean, float from, float full)
        {
            float x = Math.Max(0f, Math.Min(1f, (from - mean) / Math.Max(0.1f, from - full)));
            return x * x * (3f - 2f * x);
        }
    }

    /// <summary>Smooth noise of a place, the same on every machine: the bends of rivers and roads. PURE.</summary>
    public static class RM_PlaceNoise
    {
        static float Hash(int x, int y, int z, int seed)
        {
            unchecked
            {
                uint h = (uint)x * 374761393u + (uint)y * 668265263u + (uint)z * 2147483647u + (uint)seed * 144665u;
                h = (h ^ h >> 13) * 1274126177u;
                h = (h ^ h >> 16) * 2246822519u;
                return ((h ^ h >> 13) & 0xFFFFFF) / 8388607.5f - 1f;
            }
        }

        /// <summary>A number of its own for each name, the same in every game: two biomes never share the noise of their borders.</summary>
        public static float Seed(string name)
        {
            int s = 0;
            for (int i = 0; i < name.Length; i++) s += name[i] * (i + 1);
            return s % 97 * 0.37f;
        }

        /// <summary>-1 to 1.</summary>
        public static float At(float x, float y, float z, int seed)
        {
            int ix = (int)Math.Floor(x), iy = (int)Math.Floor(y), iz = (int)Math.Floor(z);
            float fx = x - ix, fy = y - iy, fz = z - iz;
            fx = fx * fx * (3f - 2f * fx); fy = fy * fy * (3f - 2f * fy); fz = fz * fz * (3f - 2f * fz);
            float r = 0f;
            for (int a = 0; a < 2; a++)
                for (int b = 0; b < 2; b++)
                    for (int c = 0; c < 2; c++)
                        r += Hash(ix + a, iy + b, iz + c, seed) * (a == 1 ? fx : 1f - fx) * (b == 1 ? fy : 1f - fy) * (c == 1 ? fz : 1f - fz);
            return r;
        }
    }
}
