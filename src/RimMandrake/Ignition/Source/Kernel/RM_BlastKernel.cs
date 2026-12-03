// The hot-blast aftermath (contract AirWave, bar blast): which notices are handled (hot ones, once per event identity),
// how far the blast's hot air reaches (along open air: a wall or a shut door shelters, a narrow gap or an open door lets
// less through), how much soot it lays and which exposed fuel it lights, and how much Blast smoke it lofts.
// Verse-free: SelfTest/BlastTests.cs compiles it.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public struct BlastCell
    {
        public int X;
        public int Y;
        /// <summary>0..1: 1 at the centre, falling with distance and with each constriction the air passed.</summary>
        public double Strength;

        public BlastCell(int x, int y, double strength)
        {
            X = x;
            Y = y;
            Strength = strength;
        }
    }

    public enum FlashKind { Undeclared = 0, FlammableLiquid = 1, CombustibleGas = 2 }

    public static class RM_BlastAftermathKernel
    {
        /// <summary>Hot air at or above this strength lights exposed fuel: within about 4.9 cells of a radius-6 blast in
        /// the open, so hay three cells off catches and fuel at the fading edge only takes soot.</summary>
        public const double IgniteStrength = 0.3;
        /// <summary>Soot laid per unit of strength: a full-strength cell takes a dark, visible coat (0.6).</summary>
        public const double SootPerStrength = 0.6;
        /// <summary>Share of the air an open door lets through on top of its opening (a bare gap lets all through).</summary>
        public const double OpenDoorTransmission = 0.5;
        /// <summary>Blast smoke lofted at once per cell of radius: a radius-6 blast lofts 3, a visible column that
        /// shows two cells off (above IgnitionMath.VisibleThreshold) before the first air step moves it.</summary>
        public const double SmokePerRadius = 0.5;
        /// <summary>Further Blast smoke per air step per cell of radius while the scorched ground smoulders.</summary>
        public const double LingerSmokePerRadius = 0.15;
        /// <summary>Air steps the scorched centre keeps smoking (10 game seconds): the smoke is seen to linger and drift.</summary>
        public const int LingerSteps = 10;

        /// <summary>A notice leaves an aftermath when it is hot, switched on, and its identity is new (a replay after reload,
        /// or the same notice sent twice, is ignored). A harmless notice does not use up its identity.</summary>
        public static bool Accept(RM_BlastDeduplicator dedup, string eventId, bool hot, RM_IgnitionSettingsData settings)
        {
            if (!hot || dedup == null || string.IsNullOrWhiteSpace(eventId)) return false;
            return dedup.TryAccept("blast:" + eventId, settings);
        }

        /// <summary>A flash notice (AirWave: a declared flammable liquid group or combustible gas cloud that met a spark) is
        /// handled once per event identity, when switched on and its group has cells. Gas of an undeclared kind has no
        /// inferred flammability (plan.md), so it never flashes. Flash identities never collide with blast identities.</summary>
        public static bool AcceptFlash(RM_BlastDeduplicator dedup, string eventId, FlashKind kind, int cellCount, RM_IgnitionSettingsData settings)
        {
            if (dedup == null || kind == FlashKind.Undeclared || cellCount <= 0 || string.IsNullOrWhiteSpace(eventId)) return false;
            return dedup.TryAccept("flash:" + eventId, settings);
        }

        /// <summary>Protect replays from the old save format, where a flash-prefixed entry could be either kind.</summary>
        public static List<string> UpgradeLegacySeen(IReadOnlyList<string> saved)
        {
            var typed = new List<string>();
            if (saved == null) return typed;
            foreach (string id in saved)
            {
                if (string.IsNullOrWhiteSpace(id)) continue;
                typed.Add("blast:" + id);
                if (id.StartsWith("flash:", StringComparison.Ordinal)) typed.Add(id);
            }
            return typed;
        }

        /// <summary>The strength a flash brings to each cell of its group: the whole group burns at once, so it lights the
        /// fuel it covers (above IgniteStrength) and lays a light soot.</summary>
        public const double FlashStrength = 0.6;

        public static bool Ignites(double strength, bool hasFuel) => hasFuel && strength >= IgniteStrength;

        public static double Soot(double strength) => strength > 0 ? SootPerStrength * strength : 0.0;

        public static double SmokeMass(double radius) => radius > 0 ? SmokePerRadius * radius : 0.0;

        public static double LingerMass(double radius) => radius > 0 ? LingerSmokePerRadius * radius : 0.0;

        /// <summary>The cells the blast's air reaches within `radius` of (cx, cy). The air moves cell to cell through cells
        /// that do not block it; each cell passes on its openness (the share of its eight neighbours that do not block air,
        /// times its own transmission: 1 open ground, OpenDoorTransmission an open door). A cell's strength is the best
        /// product along any path, times (1 - d^2 / r^2) for its straight distance d. The centre is 1.</summary>
        public static List<BlastCell> Reach(int cx, int cy, double radius, int width, int height,
                                            Func<int, int, bool> blocksAir, Func<int, int, double> transmission)
        {
            var result = new List<BlastCell>();
            if (radius <= 0 || cx < 0 || cy < 0 || cx >= width || cy >= height) return result;
            int r = (int)Math.Ceiling(radius);
            double r2 = radius * radius;
            int side = 2 * r + 1;
            var amp = new double[side * side];
            var open = new double[side * side];
            Func<int, int, bool> inDisk = (x, y) =>
                x >= 0 && y >= 0 && x < width && y < height && (x - cx) * (x - cx) + (y - cy) * (y - cy) <= r2;
            for (int y = cy - r; y <= cy + r; y++)
                for (int x = cx - r; x <= cx + r; x++)
                {
                    int k = (y - cy + r) * side + (x - cx + r);
                    if (!inDisk(x, y) || blocksAir(x, y)) { open[k] = -1; continue; }
                    int free = 0;
                    for (int dy = -1; dy <= 1; dy++)
                        for (int dx = -1; dx <= 1; dx++)
                        {
                            if (dx == 0 && dy == 0) continue;
                            int nx = x + dx, ny = y + dy;
                            bool blocked = nx < 0 || ny < 0 || nx >= width || ny >= height ? false : blocksAir(nx, ny);
                            if (!blocked) free++;
                        }
                    open[k] = free / 8.0 * Math.Max(0.0, Math.Min(1.0, transmission(x, y)));
                }
            // best-first spread of the largest product (products only fall, so the first settle is final)
            int c0 = r * side + r;
            amp[c0] = 1.0;
            var settled = new bool[side * side];
            var frontier = new List<int> { c0 };
            while (frontier.Count > 0)
            {
                int best = 0;
                for (int i = 1; i < frontier.Count; i++) if (amp[frontier[i]] > amp[frontier[best]]) best = i;
                int k = frontier[best];
                frontier.RemoveAt(best);
                if (settled[k]) continue;
                settled[k] = true;
                if (open[k] < 0) continue;   // a blocked centre keeps its own blast and passes no air on
                int kx = k % side, ky = k / side;
                for (int dy = -1; dy <= 1; dy++)
                    for (int dx = -1; dx <= 1; dx++)
                    {
                        if (dx == 0 && dy == 0) continue;
                        int nx = kx + dx, ny = ky + dy;
                        if (nx < 0 || ny < 0 || nx >= side || ny >= side) continue;
                        int n = ny * side + nx;
                        if (settled[n] || open[n] < 0 || n == c0) continue;
                        // a diagonal step between two blocking cells is sealed (no air through a wall corner)
                        if (dx != 0 && dy != 0 && open[ky * side + nx] < 0 && open[ny * side + kx] < 0) continue;
                        double a = amp[k] * open[n];
                        if (a > amp[n]) { amp[n] = a; frontier.Add(n); }
                    }
            }
            for (int ky = 0; ky < side; ky++)
                for (int kx = 0; kx < side; kx++)
                {
                    int k = ky * side + kx;
                    if (!settled[k]) continue;
                    int x = cx - r + kx, y = cy - r + ky;
                    double d2 = (x - cx) * (x - cx) + (y - cy) * (y - cy);
                    double s = k == c0 ? 1.0 : amp[k] * (1.0 - d2 / r2);
                    if (s > 0) result.Add(new BlastCell(x, y, s));
                }
            return result;
        }
    }
    /// <summary>One smouldering blast centre: its cell, its radius and the tick its linger ends.</summary>
    public struct BlastLinger
    {
        public int X, Z, Until;
        public double Radius;
    }

    /// <summary>The smouldering blast centres of a map, each with its own centre and radius, so every one comes back
    /// after a save and load and ends at its own tick. Saved as one string per linger.</summary>
    public sealed class RM_BlastLingerBook
    {
        private readonly Dictionary<string, BlastLinger> lingers = new Dictionary<string, BlastLinger>();

        public int Count => lingers.Count;
        public IEnumerable<KeyValuePair<string, BlastLinger>> All => lingers;

        public void Add(string id, int x, int z, double radius, int until) =>
            lingers[id] = new BlastLinger { X = x, Z = z, Radius = radius, Until = until };

        public bool TryGet(string id, out BlastLinger linger) => lingers.TryGetValue(id, out linger);

        /// <summary>Removes and returns the lingers that end at tick t (all of them when the aftermath is off).</summary>
        public List<string> Expire(int t, bool enabled)
        {
            var done = new List<string>();
            foreach (KeyValuePair<string, BlastLinger> kv in lingers)
                if (!enabled || t >= kv.Value.Until) done.Add(kv.Key);
            foreach (string id in done) lingers.Remove(id);
            return done;
        }

        public List<string> SaveState()
        {
            var rows = new List<string>();
            foreach (KeyValuePair<string, BlastLinger> kv in lingers)
                rows.Add(string.Join("|", kv.Key, kv.Value.X.ToString(System.Globalization.CultureInfo.InvariantCulture),
                    kv.Value.Z.ToString(System.Globalization.CultureInfo.InvariantCulture),
                    kv.Value.Radius.ToString("R", System.Globalization.CultureInfo.InvariantCulture),
                    kv.Value.Until.ToString(System.Globalization.CultureInfo.InvariantCulture)));
            return rows;
        }

        /// <summary>Loads saved rows; a row that does not parse is skipped (the id may itself hold no '|').</summary>
        public void LoadState(List<string> rows)
        {
            lingers.Clear();
            if (rows == null) return;
            var inv = System.Globalization.CultureInfo.InvariantCulture;
            foreach (string row in rows)
            {
                string[] f = row?.Split('|');
                if (f == null || f.Length != 5) continue;
                if (int.TryParse(f[1], System.Globalization.NumberStyles.Integer, inv, out int x)
                    && int.TryParse(f[2], System.Globalization.NumberStyles.Integer, inv, out int z)
                    && double.TryParse(f[3], System.Globalization.NumberStyles.Float, inv, out double r)
                    && int.TryParse(f[4], System.Globalization.NumberStyles.Integer, inv, out int until))
                    Add(f[0], x, z, r, until);
            }
        }
    }
}
