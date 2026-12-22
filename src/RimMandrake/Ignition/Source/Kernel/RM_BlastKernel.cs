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

    /// <summary>One smoke puff of a blast's show: where it starts beside the centre, how big, which way and how fast it
    /// moves (VelocityAngleDeg: 0 is up the screen, 90 east), its grey and opacity, how long it shows, and its spin.</summary>
    public struct BlastSmokePuff
    {
        public double OffsetX, OffsetZ, Scale, VelocityAngleDeg, Speed, Grey, Alpha, Seconds, RotationDeg, RotationRateDeg;
    }

    /// <summary>The blast smoke's look (bar blast_show_smoke; moved in from Explosive Knockback 0.2.0's DrawSmoke, whose look
    /// its owner's walk passed): a column of puffs that rises from the root, the first darkest (the boiling base) and the
    /// later ones paler, leaning downwind outdoors, gone in a while, and never spinning. Drawn as vanilla's Smoke fleck at
    /// MoteOverhead, beneath the Skyfaller layer that thrown pawns and goods fly at.</summary>
    public static class RM_BlastSmokeShow
    {
        /// <summary>The fewest puffs of a column (Explosive Knockback 0.2.0's floor of 3).</summary>
        public const int MinPuffs = 3;
        /// <summary>The most puffs of one column (Explosive Knockback 0.2.0's cap of 30).</summary>
        public const int MaxPuffs = 12;   // 0.1.5 light smoke (the owner 2026-12-21: "only lightly"); was 30
        /// <summary>Grey of the root puff and of the palest (Explosive Knockback 0.2.0: Lerp(0.08, 0.42)).</summary>
        public const double RootGrey = 0.28, TopGrey = 0.56;   // 0.08/0.42 was invisible on soil for one shell (seen live 2026-12-20); 0.1.5 a light grey haze
        /// <summary>Each puff's own scatter of grey and of heading (Explosive Knockback 0.2.0: +-0.03, +-12 degrees).</summary>
        public const double GreyJitter = 0.03, JitterDeg = 12.0;
        /// <summary>How long the column of an ordinary blast shows (Explosive Knockback 0.2.0: 12 s at power 1; here a
        /// radius-4 blast), growing with the square root of the radius, never past MaxSeconds.</summary>
        public const double BaseSeconds = 9.0, BaseRadius = 4.0, MinSeconds = 5.0, MaxSeconds = 30.0;   // 0.1.5: was 12/6/40
        /// <summary>The upward roll and the most the wind leans it (screen units per second): a full wind adds as much
        /// sideways drift as the column's own rise, and its north-south part half as much, so it always rolls upward.</summary>
        public const double Rise = 0.5, Lean = 0.5;
        /// <summary>The game's WindSpeed at which the lean is full (it runs about 0 to 2).</summary>
        public const double FullWind = 2.0;
        /// <summary>AltitudeLayer ordinals (RimWorld 1.6/1.7 enum): MoteOverhead (vanilla Smoke fleck) and Skyfaller (pawn and
        /// thing flyers).</summary>
        public const int PuffLayerOrdinal = 28, FlightLayerOrdinal = 30;
        /// <summary>The most opaque the painted blast smoke may get: half its contrast still shows a thing flying through it.
        /// RM_SmokePaint.MaxAlphaOf(Blast) holds it.</summary>
        public const double FlightSightAlpha = 0.5;

        /// <summary>Light smoke (0.1.5, the owner at the Explosive Knockback 0.4.4 walk: "some smoke after a blast for sure,
        /// though only lightly"): 3 x root of the radius (a shell's 2.9: 5 puffs; 0.1.4 drew 10, an opaque cloud).</summary>
        public static int PuffCount(double radius) =>
            radius <= 0 ? 0 : Math.Max(MinPuffs, Math.Min(MaxPuffs, (int)Math.Round(3.0 * Math.Sqrt(radius))));

        public static double Seconds(double radius) =>
            radius <= 0 ? 0 : Math.Max(MinSeconds, Math.Min(MaxSeconds, BaseSeconds * Math.Sqrt(radius / BaseRadius)));

        /// <summary>The puffs of a blast of `radius` in a wind of (windVx, windVz) (the game's wind vector, the way the air
        /// moves), roofed or open, from `seed` (the same blast plans the same column).</summary>
        public static List<BlastSmokePuff> Plan(double radius, double windVx, double windVz, bool roofed, int seed)
        {
            var puffs = new List<BlastSmokePuff>();
            int n = PuffCount(radius);
            if (n == 0) return puffs;
            var rng = new Random(seed);
            double Range(double a, double b) => a + (b - a) * rng.NextDouble();
            double speed = Math.Sqrt(windVx * windVx + windVz * windVz);
            double w01 = roofed ? 0.0 : Math.Min(1.0, speed / FullWind);
            double ux = speed > 1e-9 ? windVx / speed : 0.0, uz = speed > 1e-9 ? windVz / speed : 0.0;
            double vx = Lean * w01 * ux, vz = Rise + 0.5 * Lean * w01 * uz;
            double heading = Math.Atan2(vx, vz) * 180.0 / Math.PI;
            double seconds = Seconds(radius);
            double spread = Math.Max(0.6, radius * 0.45);
            double size = Math.Sqrt(Math.Max(1.0, seconds / BaseSeconds));
            for (int i = 0; i < n; i++)
            {
                double t = n > 1 ? i / (double)(n - 1) : 0.0;
                double a = Range(0, 2 * Math.PI), d = spread * Math.Sqrt(rng.NextDouble());
                puffs.Add(new BlastSmokePuff
                {
                    OffsetX = d * Math.Cos(a),
                    OffsetZ = d * Math.Sin(a),
                    Scale = Range(1.6, 2.4) * size,      // 0.1.5 light: was 2.0-3.2
                    VelocityAngleDeg = heading + Range(-JitterDeg, JitterDeg),
                    Speed = Range(0.25, 0.55) + 0.5 * w01,
                    Grey = Math.Max(0.0, Math.Min(1.0, RootGrey + (TopGrey - RootGrey) * t + Range(-GreyJitter, GreyJitter))),
                    Alpha = Range(0.40, 0.55),           // 0.1.5 see-through haze: was 0.90-1.0, an opaque cloud
                    Seconds = seconds * Range(0.75, 1.0),
                    RotationDeg = Range(0, 360),
                    RotationRateDeg = 0.0,          // it never spins (his words, Explosive Knockback 0.2.0)
                });
            }
            return puffs;
        }
    }
}
