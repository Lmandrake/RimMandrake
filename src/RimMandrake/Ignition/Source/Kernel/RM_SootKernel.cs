// Blast soot on things and on pawns (Ignition 0.2.0; moved in from Explosive Knockback 0.2.0, RM_KnockbackSoot.cs).
// Bars blast_show_soot_on_things and blast_show_soot_on_pawns. Which built things and floor cells a blast soots and how
// dark (strongest at the centre), the book that remembers the paint each sooted thing had and gives it back when the
// soot wears off (a colonist who removes the paint or repaints has cleared it), and who among the pawns is sooted, for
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
        /// <summary>How long soot on things lasts, dry: five days (Explosive Knockback 0.2.0's ThingSootTicks, the middle of a
        /// scar's 3 to 6 days, which its owner's walk passed).</summary>
        public const int ThingSootTicks = 5 * TicksPerDay;
        /// <summary>The weathering pass runs at the game's rare tick (GenTicks.TickRareInterval, 250): soot lasts days, so a
        /// pass every 250 ticks reads it far finer than a player sees it change.</summary>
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
        /// stays clean.</summary>
        public static List<BlastCell> ThingCells(List<BlastCell> reach, int width, int height, Func<int, int, bool> blocksAir)
        {
            var best = new Dictionary<(int, int), double>();
            if (reach == null) return new List<BlastCell>();
            foreach (BlastCell c in reach)
            {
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

        private static void Keep(Dictionary<(int, int), double> best, int x, int y, double s)
        {
            if (!best.TryGetValue((x, y), out double old) || s > old) best[(x, y)] = s;
        }

        /// <summary>The soot a weathering pass wears off: the pass's own ticks, and outdoors in rain up to the same again (a
        /// full rain doubles the wear; Explosive Knockback 0.2.0's rule).</summary>
        public static int Wear(int passTicks, double rainRate, bool roofed) =>
            passTicks + (roofed || !(rainRate > 0) ? 0 : (int)(passTicks * Math.Min(1.0, rainRate)));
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
        /// paint changed since the soot went on (a colonist cleaned or repainted it), the new paint is the one remembered.</summary>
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
                r.Prev = current;
                r.Level = SootLevel.None;
                r.TicksLeft = 0;
            }
            if (level > r.Level) r.Level = level;
            r.Applied = RM_SootKernel.ColorOf(r.Level);
            r.TicksLeft = Math.Max(r.TicksLeft, ticks);
            return current == r.Applied ? null : r.Applied;
        }

        /// <summary>One weathering pass. A thing that is gone, or that a colonist cleaned or repainted (it no longer wears
        /// the soot), drops its record and is left as it is. The rest lose Wear ticks; one that reaches zero takes back the
        /// paint it had.</summary>
        public List<SootRestore> Weather(Func<string, SootLook> look, int passTicks, double rainRate)
        {
            var back = new List<SootRestore>();
            var drop = new List<string>();
            foreach (KeyValuePair<string, Record> kv in records)
            {
                SootLook l = look(kv.Key);
                Record r = kv.Value;
                if (!l.Exists || l.Current != r.Applied)
                {
                    drop.Add(kv.Key);
                    continue;
                }
                r.TicksLeft -= RM_SootKernel.Wear(passTicks, rainRate, l.Roofed);
                if (r.TicksLeft > 0) continue;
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
    }
}
