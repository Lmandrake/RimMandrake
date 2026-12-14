// Blast soot on things and on pawns (Ignition 0.2.0; moved in from Explosive Knockback 0.2.0, RM_KnockbackSoot.cs).
// Bars blast_show_soot_on_things and blast_show_soot_on_pawns. Which built things and floor cells a blast soots and how
// dark (strongest at the centre), the book that keeps the soot on each sooted thing until a colonist removes it (the thing
// takes back the paint it had) or repaints it (the new paint stays), and who among the pawns is sooted, for
// how long, and when it washes off. Verse-free: SelfTest/SootTests.cs compiles it; Game/Soot.cs applies it.
using System;
using System.Collections.Generic;
using System.Globalization;

namespace RimMandrake.Ignition
{
    /// <summary>How dark a sooted thing turns: none, a lighter smudge at the edge of the blast, charred near the centre.</summary>
    public enum SootLevel { None = 0, Smudged = 1, Charred = 2 }

    /// <summary>What the game reads of one sooted thing at a weathering pass: is it still there, what paint it wears now,
    /// is it under a roof.</summary>
    public struct SootLook
    {
        public bool Exists;
        public string Current;
        public bool Roofed;

        public SootLook(bool exists, string current, bool roofed)
        {
            Exists = exists;
            Current = current;
            Roofed = roofed;
        }
    }

    /// <summary>One thing whose soot wore off, and the paint (a ColorDef name, or null for none) it takes back.</summary>
    public struct SootRestore
    {
        public string Key;
        public bool Floor;
        public string Paint;
    }

    public static class RM_SootKernel
    {
        /// <summary>The two soot colours Ignition ships (Defs/ColorDefs/RM_Ignition_Soot.xml), Misc so they stay off the
        /// player's paint list.</summary>
        public const string SmudgedColor = "RM_IgnitionSoot_Smudged";
        public const string CharredColor = "RM_IgnitionSoot_Charred";

        /// <summary>Blast strength at which a thing takes soot: the same edge where the blast's ground soot first shows as ash
        /// (RM_IgnitionMapComponent.SootVisibleDepth 0.1 / RM_BlastAftermathKernel.SootPerStrength 0.6), so the soot on
        /// walls and floors ends where the soot on the ground ends.</summary>
        public const double SootFrom = 0.1 / RM_BlastAftermathKernel.SootPerStrength;
        /// <summary>Blast strength at which the soot is charred black: where the air is at least twice as strong as it needs
        /// to light exposed fuel (RM_BlastAftermathKernel.IgniteStrength 0.3). Inside about 3.8 cells of a radius-6 blast
        /// in the open; the ring outside it to the soot's edge takes the lighter smudge.</summary>
        public const double CharredFrom = 2.0 * RM_BlastAftermathKernel.IgniteStrength;

        public const int TicksPerDay = 60000;
        /// <summary>The span a sooted thing's record carries in the save (Explosive Knockback 0.2.0's ThingSootTicks). Soot on
        /// things no longer wears off by itself (RM_SootBook.Weather), so the span is kept only for the saved row.</summary>
        public const int ThingSootTicks = 5 * TicksPerDay;
        /// <summary>The pass over sooted things runs at the game's rare tick (GenTicks.TickRareInterval, 250): a colonist's
        /// cleaning or repainting is seen within about four seconds of game time.</summary>
        public const int WeatherPassTicks = 250;

        /// <summary>Soot rides the blast aftermath and has its own switch (Soot, default on).</summary>
        public static bool Enabled(RM_IgnitionSettingsData s) => s == null || (s.BlastAftermathEnabled && s.SootEnabled);

        public static SootLevel Level(double strength) =>
            strength >= CharredFrom ? SootLevel.Charred : strength >= SootFrom ? SootLevel.Smudged : SootLevel.None;

        public static string ColorOf(SootLevel level) =>
            level == SootLevel.Charred ? CharredColor : level == SootLevel.Smudged ? SmudgedColor : null;

        /// <summary>A built thing takes soot when it has a paint slot (walls, doors, furniture) and still stands.</summary>
        public static bool ThingTakesSoot(bool paintable, bool destroyed) => paintable && !destroyed;

        /// <summary>A cell takes floor soot when it is a built floor, not a road and not water. Natural ground takes the
        /// blast's ground soot (ash) instead.</summary>
        public static bool FloorTakesSoot(bool isFloor, bool isRoad, bool isWater) => isFloor && !isRoad && !isWater;

        /// <summary>The soot strength of each cell whose things can be sooted: every reached cell at its own strength, and
        /// every air-blocking cell (a wall, a shut door) next to a reached cell at the strongest strength beside it: the
        /// wall takes the soot on the side that faced the blast. The air does not pass a wall, so what stands behind it
        /// stays clean. The soot reads the air that ARRIVES at a reached cell: RM_BlastAftermathKernel.Reach multiplies a
        /// cell's strength by its own openness (the share of its eight neighbours that do not block air), which is what
        /// the cell passes on; the wall beside it is the very thing that air strikes, so its share is given back here.
        /// Without that, the wall facing a blast lost three eighths of the blast to itself and never charred (live look
        /// of 2026-12-11, scene wk_blast: the shut door three cells from a radius-6 blast read only smudged).</summary>
        public static List<BlastCell> ThingCells(List<BlastCell> reach, int width, int height, Func<int, int, bool> blocksAir)
        {
            var best = new Dictionary<(int, int), double>();
            if (reach == null) return new List<BlastCell>();
            foreach (BlastCell r in reach)
            {
                BlastCell c = new BlastCell(r.X, r.Y, Arriving(r, width, height, blocksAir));
                Keep(best, c.X, c.Y, c.Strength);
                for (int dy = -1; dy <= 1; dy++)
                    for (int dx = -1; dx <= 1; dx++)
                    {
                        if (dx == 0 && dy == 0) continue;
                        int nx = c.X + dx, ny = c.Y + dy;
                        if (nx < 0 || ny < 0 || nx >= width || ny >= height || !blocksAir(nx, ny)) continue;
                        Keep(best, nx, ny, c.Strength);
                    }
            }
            var result = new List<BlastCell>(best.Count);
            foreach (var kv in best) result.Add(new BlastCell(kv.Key.Item1, kv.Key.Item2, kv.Value));
            return result;
        }

        /// <summary>The strength of the air arriving at a reached cell: its Reach strength with its own openness share
        /// given back (counted as Reach counts it: a neighbour off the map does not block), never above 1.</summary>
        private static double Arriving(BlastCell c, int width, int height, Func<int, int, bool> blocksAir)
        {
            int free = 0;
            for (int dy = -1; dy <= 1; dy++)
                for (int dx = -1; dx <= 1; dx++)
                {
                    if (dx == 0 && dy == 0) continue;
                    int nx = c.X + dx, ny = c.Y + dy;
                    bool blocked = nx >= 0 && ny >= 0 && nx < width && ny < height && blocksAir(nx, ny);
                    if (!blocked) free++;
                }
            return free == 0 ? c.Strength : Math.Min(1.0, c.Strength * 8.0 / free);
        }

        private static void Keep(Dictionary<(int, int), double> best, int x, int y, double s)
        {
            if (!best.TryGetValue((x, y), out double old) || s > old) best[(x, y)] = s;
        }
    }

    /// <summary>The sooted things of a map: for each, the paint it had before the soot, the soot it wears now and the ticks
    /// left. Keys are the game's (a building's cell and def, or a floor cell); paints are ColorDef names (null: none).</summary>
    public sealed class RM_SootBook
    {
        private sealed class Record
        {
            public bool Floor;
            public string Prev;
            public string Applied;
            public SootLevel Level;
            public int TicksLeft;
        }

        private readonly Dictionary<string, Record> records = new Dictionary<string, Record>();

        public int Count => records.Count;

        /// <summary>The keys of the sooted things (for the game's state reads).</summary>
        public IEnumerable<string> Keys => records.Keys;

        /// <summary>Soot the thing `key`, which wears `current` now. Returns the paint to put on it, or null when it already
        /// wears it. A second blast never lightens soot and never forgets the paint the thing had before the first; if the
        /// colonist cleaned the soot before the weather pass, keep the paint that cleaning would restore. If the colonist
        /// repainted it, remember the new paint.</summary>
        public string Lay(string key, bool floor, string current, SootLevel level, int ticks)
        {
            if (level == SootLevel.None || string.IsNullOrEmpty(key)) return null;
            if (!records.TryGetValue(key, out Record r))
            {
                r = new Record { Floor = floor, Prev = current };
                records[key] = r;
            }
            else if (current != r.Applied)
            {
                if (current != null) r.Prev = current;
                r.Level = SootLevel.None;
                r.TicksLeft = 0;
            }
            if (level > r.Level) r.Level = level;
            r.Applied = RM_SootKernel.ColorOf(r.Level);
            r.TicksLeft = Math.Max(r.TicksLeft, ticks);
            return current == r.Applied ? null : r.Applied;
        }

        /// <summary>One pass over the sooted things (bar blast_show_soot_on_things: "The soot stays until a colonist removes
        /// it or repaints, and the thing takes back the paint it had"). A thing that still wears its soot keeps it: neither
        /// time nor rain takes it off (passTicks and rainRate wear nothing). A thing that a colonist cleaned (the vanilla
        /// remove-paint order: it wears no paint now) takes back the paint it had before the soot. A thing that a colonist
        /// repainted keeps the new paint. Either way, and for a thing that is gone, the record is dropped.</summary>
        public List<SootRestore> Weather(Func<string, SootLook> look, int passTicks, double rainRate)
        {
            var back = new List<SootRestore>();
            var drop = new List<string>();
            foreach (KeyValuePair<string, Record> kv in records)
            {
                SootLook l = look(kv.Key);
                Record r = kv.Value;
                if (l.Exists && l.Current == r.Applied) continue;
                if (l.Exists && l.Current == null)
                    back.Add(new SootRestore { Key = kv.Key, Floor = r.Floor, Paint = r.Prev });
                drop.Add(kv.Key);
            }
            foreach (string k in drop) records.Remove(k);
            return back;
        }

        public List<string> SaveState()
        {
            var rows = new List<string>();
            var inv = CultureInfo.InvariantCulture;
            foreach (KeyValuePair<string, Record> kv in records)
                rows.Add(string.Join("|", kv.Key, kv.Value.Floor ? "1" : "0", kv.Value.Prev ?? "", kv.Value.Applied ?? "",
                    ((int)kv.Value.Level).ToString(inv), kv.Value.TicksLeft.ToString(inv)));
            return rows;
        }

        /// <summary>Loads saved rows; a row that does not parse is skipped.</summary>
        public void LoadState(List<string> rows)
        {
            records.Clear();
            if (rows == null) return;
            var inv = CultureInfo.InvariantCulture;
            foreach (string row in rows)
            {
                string[] f = row?.Split('|');
                if (f == null || f.Length != 6 || string.IsNullOrEmpty(f[0])) continue;
                if (!int.TryParse(f[4], NumberStyles.Integer, inv, out int level)
                    || !int.TryParse(f[5], NumberStyles.Integer, inv, out int ticks)) continue;
                records[f[0]] = new Record
                {
                    Floor = f[1] == "1", Prev = f[2].Length == 0 ? null : f[2], Applied = f[3].Length == 0 ? null : f[3],
                    Level = (SootLevel)Math.Max(0, Math.Min(2, level)), TicksLeft = ticks,
                };
            }
        }
    }

    /// <summary>Soot on people and animals: a look only (HediffDef RM_IgnitionSoot carries no stage, stat or thought).</summary>
    public static class RM_PawnSootKernel
    {
        public const string HediffDefName = "RM_IgnitionSoot";
        /// <summary>A pawn's soot lasts a day to a day and a half (Explosive Knockback 0.2.0's RM_KnockbackSoot,
        /// disappearsAfterTicks 60000~90000): longest on the one caught nearest the blast.</summary>
        public const int MinSpanTicks = 60000, MaxSpanTicks = 90000;
        /// <summary>Rain at or above this rate washes an unroofed pawn's soot off (Explosive Knockback 0.2.0's rule): a trace
        /// of drizzle does not.</summary>
        public const double WashingRain = 0.1;

        /// <summary>A living flesh pawn standing where the blast reaches with soot strength is sooted.</summary>
        public static bool Takes(double strength, bool flesh, bool dead) => flesh && !dead && strength >= RM_SootKernel.SootFrom;

        public static int Span(double strength)
        {
            double s = Math.Max(0.0, Math.Min(1.0, strength));
            return MinSpanTicks + (int)Math.Round((MaxSpanTicks - MinSpanTicks) * s);
        }

        /// <summary>Standing in water, or out in rain under no roof, washes the soot off.</summary>
        public static bool Washes(bool inWater, double rainRate, bool roofed) => inWater || (!roofed && rainRate > WashingRain);
        // ---- the look (his words at the Ignition 0.2.0 walk, 2026-12-11: "The sooted effect on the muffalo and Grief person
        // is horrible. Brown spots, looks like mud not soot"): vanilla's firefoam bubbles tinted 58/52/49 read as round brown
        // spots. Soot is a neutral near-black (Tint) laid by a code-made smudge texture (SmudgeAlpha): a light dusting over
        // the whole pawn with darker streaks that run one way, soft at their edges. No new art: the texture is a noise, as
        // the smoke's flow sheets are (RM_SmokePaint.FlowNoise).

        // The game draws less of the overlay than its alpha says: at Tint 0.10, TintAlpha 0.85 and a 0.45 dusting (mean alpha
        // 0.59, so 0.85 x 0.59 = 0.50 planned) the sooted colonist's tunic at play zoom read 0.68 of the clean colonist's, a
        // darkening of 0.32, and the live judge saw no soot (look LOOK-Ignition-live_game-1-ae9fbb, 2026-12-12;
        // northstar/live_pawn_soot_darkening.py). So the overlay is laid near-opaque: the outline drawn by the body texture
        // and the lighter dusting between the streaks keep the pawn's shape.

        /// <summary>The soot's colour on a humanlike body: dark charcoal grey (luminance 0.14), never warm and never a
        /// pitch-black silhouette.</summary>
        public static readonly double[] Tint = { 0.14, 0.14, 0.14 };
        /// <summary>The overlay's opacity at a texel of alpha 1 on a humanlike body (the game shows about two thirds of it).</summary>
        public const double TintAlpha = 1.0;
        /// <summary>Gentler soot over a colonist's head so eyes and facial features remain readable beneath dusty soot
        /// instead of reading as a dark mask bar (walk_look_arrival_1, Station 6 Blast).</summary>
        public static readonly double[] HeadTint = { 0.14, 0.14, 0.14 };
        public const double HeadTintAlpha = 0.45;
        /// <summary>Charcoal-grey soot dusting on animals (e.g. muffalo) paired with AnimalSmudgeTex so wool and eyes read
        /// beneath grey soot and darker diagonal streaks rather than turning into a flat dark wash (walk_look_arrival_1,
        /// Station 6 Blast).</summary>
        public static readonly double[] AnimalTint = { 0.12, 0.12, 0.12 };
        public const double AnimalTintAlpha = 0.50;
        /// <summary>The smudge texture's side in texels (it tiles 2.4 times across a body so multiple streaks show).</summary>
        public const int SmudgeTexSize = 128;
        /// <summary>The dusting every texel keeps, and the share the fine grain takes off it. A 0.18 dusting read as faint at
        /// play zoom (look LOOK-Ignition-live_game-1-6a20dc), and a 0.45 dusting as no soot (look LOOK-Ignition-live_game-1-ae9fbb);
        /// 0.65 with 0.07 grain keeps the lightest texel >= 0.60 while widening the range for crisp darker streaks.</summary>
        public const double SmudgeDust = 0.65, SmudgeGrain = 0.07;
        private static double[] smudge;

        /// <summary>The smudge texture: SmudgeTexSize^2 alphas (index v * size + u) that wrap both ways. Two octaves of value
        /// noise on a lattice elongated vertically and sheared diagonally (8 x 2 cells, then 16 x 4) so soot streaks slant
        /// down the body instead of cutting a horizontal mask bar across faces; thresholded softly over the dusting, then a
        /// fine grain (24 x 24).</summary>
        public static double[] SmudgeAlpha()
        {
            if (smudge != null) return smudge;
            int n = SmudgeTexSize;
            var a = new double[n * n];
            for (int v = 0; v < n; v++)
                for (int u = 0; u < n; u++)
                {
                    double streak = (Lattice(u, v + u, 8, 2, 91) + 0.5 * Lattice(u, v + u, 16, 4, 92)) / 1.5;
                    double t = Math.Max(0.0, Math.Min(1.0, (streak - 0.36) / 0.38));
                    double dark = SmudgeDust + (1.0 - SmudgeDust) * Smooth(t);
                    a[v * n + u] = Math.Max(0.0, Math.Min(1.0, dark * (1.0 - SmudgeGrain + SmudgeGrain * Lattice(u, v, 24, 24, 77))));
                }
            return smudge = a;
        }

        private static double Smooth(double t) => t * t * (3 - 2 * t);

        /// <summary>Value noise at texel (u, v) (both axes wrap at SmudgeTexSize) on a cu x cv lattice that wraps with the tile.</summary>
        private static double Lattice(int u, int v, int cu, int cv, int seed)
        {
            int n = SmudgeTexSize;
            u = ((u % n) + n) % n;
            v = ((v % n) + n) % n;
            double fu = (double)u * cu / n, fv = (double)v * cv / n;
            int iu = (int)Math.Floor(fu), iv = (int)Math.Floor(fv);
            double tu = Smooth(fu - iu), tv = Smooth(fv - iv);
            double p = RM_SmokePaint.Hash01(iu % cu, iv % cv, seed), q = RM_SmokePaint.Hash01((iu + 1) % cu, iv % cv, seed);
            double r = RM_SmokePaint.Hash01(iu % cu, (iv + 1) % cv, seed), s = RM_SmokePaint.Hash01((iu + 1) % cu, (iv + 1) % cv, seed);
            return (p * (1 - tu) + q * tu) * (1 - tv) + (r * (1 - tu) + s * tu) * tv;
        }
    }
}
