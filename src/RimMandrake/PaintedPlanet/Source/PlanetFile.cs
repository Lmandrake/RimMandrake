using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using JawaBench.BridgeTools;

namespace RimMandrake.PaintedPlanet
{
    /// <summary>The planet as painted_planet.py writes it: Planet/planet.txt. No game in this file.
    /// One line is one thing; the first field says what. Each text is percent-escaped.
    ///   key|the hash of the planet          name|the name of the world
    ///   tile|(the 14 fields of JawaBenchWorldStateCore)
    ///   region|id|FeatureDef|name|x|y|z|angle|size      people|FactionDef|name|place in its colours
    ///   town|tile|FactionDef|name                       rock|orbit tile|WorldObjectDef|name|ThingDef of its ore</summary>
    public sealed class PlanetFile
    {
        public sealed class Region { public int id; public string def, name; public float x, y, z, angle, size; }
        public sealed class People { public string def, name; public float colour; }
        public sealed class Town { public int tile; public string faction, name; }
        public sealed class Rock { public int tile; public string def, name, ore; }

        public string key = "", world = "";
        public readonly List<WorldTileState> tiles = new List<WorldTileState>();
        public readonly List<Region> regions = new List<Region>();
        public readonly List<People> peoples = new List<People>();
        public readonly List<Town> towns = new List<Town>();
        public readonly List<Rock> rocks = new List<Rock>();

        static string Text(string s) => Uri.UnescapeDataString(s);
        static float Num(string s) => float.Parse(s, NumberStyles.Float, CultureInfo.InvariantCulture);
        static int Int(string s) => int.Parse(s, CultureInfo.InvariantCulture);

        public static PlanetFile Read(IEnumerable<string> lines)
        {
            var p = new PlanetFile();
            int n = 0;
            foreach (string line in lines)
            {
                n++;
                if (line.Length == 0) continue;
                int cut = line.IndexOf('|');
                string kind = cut < 0 ? line : line.Substring(0, cut), rest = line.Substring(cut + 1);
                string[] f = rest.Split('|');
                switch (kind)
                {
                    case "key": p.key = Text(f[0]); break;
                    case "name": p.world = Text(f[0]); break;
                    case "tile":
                        WorldTileState s = JawaBenchWorldStateCore.Parse(rest, out string err);
                        if (s == null) throw new InvalidDataException("line " + n + ": " + err);
                        if (s.Tile != p.tiles.Count) throw new InvalidDataException("line " + n + ": tile " + s.Tile + " stands where tile " + p.tiles.Count + " must");
                        p.tiles.Add(s);
                        break;
                    case "region": p.regions.Add(new Region { id = Int(f[0]), def = Text(f[1]), name = Text(f[2]), x = Num(f[3]), y = Num(f[4]), z = Num(f[5]), angle = Num(f[6]), size = Num(f[7]) }); break;
                    case "people": p.peoples.Add(new People { def = Text(f[0]), name = Text(f[1]), colour = Num(f[2]) }); break;
                    case "town": p.towns.Add(new Town { tile = Int(f[0]), faction = Text(f[1]), name = Text(f[2]) }); break;
                    case "rock": p.rocks.Add(new Rock { tile = Int(f[0]), def = Text(f[1]), name = Text(f[2]), ore = Text(f[3]) }); break;
                    default: throw new InvalidDataException("line " + n + ": no kind '" + kind + "'");
                }
            }
            if (p.key.Length == 0 || p.tiles.Count == 0) throw new InvalidDataException("the file holds no planet");
            return p;
        }
    }
}
