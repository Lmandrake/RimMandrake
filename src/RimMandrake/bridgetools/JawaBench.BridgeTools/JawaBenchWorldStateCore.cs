// JawaBenchWorldStateCore.cs - the Verse-free half of jawa/world_state_get and jawa/world_state_put
// (JawaBenchWorldStateTools.cs): one planet tile as one text line, and the check that a set of lines leaves
// every river and road link with two ends.
//
// Kept free of RimWorld/Unity references ON PURPOSE: bridgetools/WorldStateSelfTest compiles THIS production
// file into a plain net8.0 harness (src/RimMandrake/Utils/selftest_world_state_core.py), so a `using Verse;`
// here breaks that build - the guard rail working.
//
// ONE LINE, 14 fields between '|':
//   tile|biome|elevation|hilliness 0-5|temperature|rainfall|swampiness|pollution|riverDist|
//   rivers "n:Def;n:Def"|roads "n:Def;n:Def"|mutators "Def;Def" in the tile's own order|
//   landmark "Def:Name:0 or 1 (combo)"|feature uniqueID or -1
// Every string is percent-escaped, so a landmark named "A|B; C" cannot break the line.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;

namespace JawaBench.BridgeTools
{
    public sealed class WorldTileState
    {
        public int Tile;
        public string Biome = "";
        public float Elevation, Temperature, Rainfall, Swampiness, Pollution;
        public int Hilliness, RiverDist, Feature = -1;
        public List<KeyValuePair<int, string>> Rivers = new List<KeyValuePair<int, string>>();
        public List<KeyValuePair<int, string>> Roads = new List<KeyValuePair<int, string>>();
        public List<string> Mutators = new List<string>();
        public string LandmarkDef = "";   // "" = no landmark
        public string LandmarkName = "";
        public bool LandmarkCombo;
    }

    public static class JawaBenchWorldStateCore
    {
        public const int Fields = 14;

        /// <summary>The save keeps riverDist as one byte (SurfaceLayer.TilesToRawData), so 256 would load as 0.</summary>
        public const int MaxRiverDist = 255;

        private static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

        private static string Esc(string s) => Uri.EscapeDataString(s ?? "");
        private static string F(float v) => v.ToString("R", Inv);
        private static string Links(List<KeyValuePair<int, string>> l) =>
            string.Join(";", l.Select(k => k.Key.ToString(Inv) + ":" + Esc(k.Value)));

        public static string Format(WorldTileState s)
        {
            return string.Join("|", new[]
            {
                s.Tile.ToString(Inv), Esc(s.Biome), F(s.Elevation), s.Hilliness.ToString(Inv), F(s.Temperature),
                F(s.Rainfall), F(s.Swampiness), F(s.Pollution), s.RiverDist.ToString(Inv), Links(s.Rivers), Links(s.Roads),
                string.Join(";", s.Mutators.Select(Esc)),
                string.IsNullOrEmpty(s.LandmarkDef) ? "" : Esc(s.LandmarkDef) + ":" + Esc(s.LandmarkName) + ":" + (s.LandmarkCombo ? "1" : "0"),
                s.Feature.ToString(Inv),
            });
        }

        /// <summary>One line back to a state, or null with the reason. Nothing is guessed: a missing field, a value
        /// that is not a number, NaN, a hilliness off 0-5 and a riverDist the save cannot hold are each refused.</summary>
        public static WorldTileState Parse(string line, out string err)
        {
            err = null;
            var f = (line ?? "").Trim().Split('|');
            if (f.Length != Fields) { err = "expected " + Fields + " fields, got " + f.Length; return null; }
            var s = new WorldTileState();
            float ele, tmp, rain, swamp, poll;
            if (!int.TryParse(f[0], NumberStyles.None, Inv, out s.Tile)) { err = "bad tile id '" + f[0] + "'"; return null; }
            if (!Num(f[2], out ele) || !Num(f[4], out tmp) || !Num(f[5], out rain) || !Num(f[6], out swamp) || !Num(f[7], out poll))
            { err = "tile " + s.Tile + ": a number field does not read as a finite number"; return null; }
            s.Biome = Uri.UnescapeDataString(f[1]);
            if (s.Biome.Length == 0) { err = "tile " + s.Tile + ": no biome"; return null; }
            s.Elevation = ele; s.Temperature = tmp; s.Rainfall = rain; s.Swampiness = swamp; s.Pollution = poll;
            if (!int.TryParse(f[3], NumberStyles.None, Inv, out s.Hilliness) || s.Hilliness > 5)
            { err = "tile " + s.Tile + ": hilliness '" + f[3] + "' is not 0-5"; return null; }
            if (!int.TryParse(f[8], NumberStyles.None, Inv, out s.RiverDist) || s.RiverDist > MaxRiverDist)
            { err = "tile " + s.Tile + ": riverDist '" + f[8] + "' is not 0-" + MaxRiverDist + " (the save keeps one byte)"; return null; }
            if (!ParseLinks(f[9], s.Rivers, out err) || !ParseLinks(f[10], s.Roads, out err)) { err = "tile " + s.Tile + ": " + err; return null; }
            if (f[11].Length > 0) s.Mutators = f[11].Split(';').Select(Uri.UnescapeDataString).ToList();
            if (s.Mutators.Any(m => m.Length == 0) || s.Mutators.Distinct().Count() != s.Mutators.Count)
            { err = "tile " + s.Tile + ": an empty or repeated mutator"; return null; }
            if (f[12].Length > 0)
            {
                var l = f[12].Split(':');
                if (l.Length != 3 || l[0].Length == 0 || (l[2] != "0" && l[2] != "1"))
                { err = "tile " + s.Tile + ": landmark is not Def:Name:0|1"; return null; }
                s.LandmarkDef = Uri.UnescapeDataString(l[0]); s.LandmarkName = Uri.UnescapeDataString(l[1]); s.LandmarkCombo = l[2] == "1";
            }
            if (!int.TryParse(f[13], NumberStyles.AllowLeadingSign, Inv, out s.Feature) || s.Feature < -1)
            { err = "tile " + s.Tile + ": bad feature id '" + f[13] + "'"; return null; }
            return s;
        }

        private static bool Num(string t, out float v) =>
            float.TryParse(t, NumberStyles.Float, Inv, out v) && !float.IsNaN(v) && !float.IsInfinity(v);

        private static bool ParseLinks(string t, List<KeyValuePair<int, string>> into, out string err)
        {
            err = null;
            if (t.Length == 0) return true;
            foreach (var part in t.Split(';'))
            {
                var b = part.Split(':'); int n;
                if (b.Length != 2 || b[1].Length == 0 || !int.TryParse(b[0], NumberStyles.None, Inv, out n))
                { err = "bad link '" + part + "'"; return false; }
                if (into.Any(k => k.Key == n)) { err = "two links to tile " + n; return false; }
                into.Add(new KeyValuePair<int, string>(n, Uri.UnescapeDataString(b[1])));
            }
            return true;
        }

        /// <summary>Every link of the target set must have its other end: in the set with the same def, or, when the
        /// other tile is not in the set, already on that live tile. A link that the set drops must be dropped at its
        /// other end too. <paramref name="live"/> reads a tile that the set does not hold, or null off the grid;
        /// <paramref name="neighbors"/> gives the surface tiles sharing an edge with a tile. Returns one line per fault.</summary>
        public static List<string> LinkFaults(IEnumerable<WorldTileState> set, Func<int, WorldTileState> live, Func<int, IEnumerable<int>> neighbors)
        {
            var faults = new List<string>();
            var by = new Dictionary<int, WorldTileState>();
            foreach (var s in set)
            {
                if (by.ContainsKey(s.Tile)) faults.Add("tile " + s.Tile + " is listed twice");
                by[s.Tile] = s;
            }
            var outside = new Dictionary<int, WorldTileState>();
            foreach (var s in by.Values)
            {
                if (live(s.Tile) == null) { faults.Add("tile " + s.Tile + " is not on the planet"); continue; }
                var adjacent = new HashSet<int>(neighbors(s.Tile));
                foreach (var road in new[] { false, true })
                {
                    string kind = road ? "road" : "river";
                    var mine = road ? s.Roads : s.Rivers;
                    foreach (var l in mine)
                    {
                        if (!adjacent.Contains(l.Key)) { faults.Add(kind + " " + s.Tile + "-" + l.Key + ": the tiles do not touch"); continue; }
                        WorldTileState other;
                        if (!by.TryGetValue(l.Key, out other)) other = Outside(l.Key);
                        var back = other == null ? null : (road ? other.Roads : other.Rivers).Where(k => k.Key == s.Tile).Select(k => k.Value).FirstOrDefault();
                        if (back != l.Value)
                            faults.Add(kind + " " + s.Tile + "-" + l.Key + " " + l.Value + ": the other end has " + (back ?? "no link"));
                    }
                    foreach (var id in adjacent)
                    {
                        if (by.ContainsKey(id) || mine.Any(k => k.Key == id)) continue;
                        var other = Outside(id);
                        if (other != null && (road ? other.Roads : other.Rivers).Any(k => k.Key == s.Tile))
                            faults.Add(kind + " " + s.Tile + "-" + id + ": the other tile still has a link to this tile");
                    }
                }
            }

            WorldTileState Outside(int id)
            {
                WorldTileState state;
                if (!outside.TryGetValue(id, out state)) outside[id] = state = live(id);
                return state;
            }

            return faults;
        }
    }
}
