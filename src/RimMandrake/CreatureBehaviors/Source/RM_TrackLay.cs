using System;

namespace RimMandrake.CreatureBehaviors
{
    public enum RM_TrackKind : byte { Human = 0, Animal = 1, Large = 2, Drag = 3, None = 255 }

    /// <summary>One sole on the ground: where, how turned, and which sun-lit tile of its atlas.</summary>
    public struct RM_TrackFoot
    {
        public float dx, dz;            // from the cell's centre, cells
        public float width, length;     // of the drawn quad, cells
        public float angle;             // compass degrees, the print's own forward
        public bool mirror;             // the atlases hold the left foot; a right foot is its mirror picture. A trough piece: laid back to front
        public int sun;                 // 0..15: the light's bearing as the print sees it, 22.5 degrees each (a trough: 11.25)
        public float turn;              // degrees the trough's heading changes from this piece's near end to its far end; 0 for a foot
        public int variant;             // 0..3: four different steps, none a copy of another
    }

    // ════════════════════════════════════════════════════════════════════
    // How one footprint record is laid on the ground. System-only on purpose:
    // the offline selftest (SelfTestTracks) compiles this file, and
    // tools that preview the art use the same arithmetic.
    //
    // A record is still one cell, one heading (8 ways), one tick; nothing new
    // is saved. The feet, the splay and the small differences from print to
    // print come from the cell, the tick and the records beside it (Link), so a rebuilt section draws the
    // same trail again.
    //
    // THE LIGHT. The pictures are lit beforehand, for 16 bearings of the sun
    // measured from the print's own forward. The quad turns with the walker,
    // and the tile is chosen by (light bearing - quad angle), so the shaded
    // wall of the hollow stays on the sun's side whichever way he walked. The
    // light is never off by more than half a step, 11.25 degrees.
    // ════════════════════════════════════════════════════════════════════
    public static class RM_TrackLay
    {
        public const int Suns = 16;
        public const int Variants = 4;
        public const int Columns = 8;
        public const int Rows = Suns * Variants / Columns;
        public const float SunStep = 360f / Suns;
        /// <summary>Side of an atlas tile in print lengths (room for the rim and its crumbs).</summary>
        public const float Span = 1.5f;
        /// <summary>The extension's default printSize; a drag trough is one cell of tile wide at it.</summary>
        private const float BaseSize = 0.6f;

        public const int AgeSteps = 4;
        private const int Hour = 2500;
        /// <summary>Opacity of each age step; steps 2 and 3 also use the slumped "Old" atlas.</summary>
        public static readonly float[] AgeOpacity = { 1f, 0.88f, 0.9f, 0.62f };

        public static int AgeStep(int age)
        {
            if (age < 6 * Hour) return 0;
            if (age < 24 * Hour) return 1;
            return age < 60 * Hour ? 2 : 3;
        }

        /// <summary>Which relief a sprite path stands for. Old saves hold these same paths, so their prints change too.</summary>
        public static RM_TrackKind KindOf(string texPath)
        {
            switch (texPath)
            {
                case "Things/Tracks/RM_TrackPrint_Human": return RM_TrackKind.Human;
                case "Things/Tracks/RM_TrackPrint_Animal": return RM_TrackKind.Animal;
                case "Things/Tracks/RM_TrackPrint_Large": return RM_TrackKind.Large;
                case "Things/Tracks/RM_TrackDrag": return RM_TrackKind.Drag;
                default: return RM_TrackKind.None;      // a biome's own sprite is drawn as it is
            }
        }

        /// <summary>
        /// Longest wait between two prints of one walk. The game caps a cell's move cost at 450 ticks;
        /// a longer pause ends the trail there and the next print starts a new one.
        /// </summary>
        public const int MaxGap = 500;
        private const int MaxRun = 64;

        public static int StepX(int direction) => direction == 0 || direction == 4 ? 0 : direction < 4 ? 1 : -1;
        public static int StepZ(int direction) => direction == 2 || direction == 6 ? 0 : direction > 2 && direction < 6 ? -1 : 1;

        /// <summary>
        /// Reads a record's place in its trail from the records beside it (nothing is saved for this).
        /// <paramref name="next"/>: the direction the walker left by, -1 when unknown.
        /// <paramref name="run"/>: how many diagonal steps came right before this one.
        /// </summary>
        public static void Link(RM_TrackPool pool, RM_TrackRecord rec, int x, int z, out int next, out int run)
        {
            next = NextOf(pool, rec, x, z);
            run = 0;
            if (next < 0 && rec.Drag)
            {
                // a walker has since stepped on the cell the crawler went to: his trough still runs through it
                for (int d = 0; d < 8 && next < 0; d++)
                    if (Crossed(pool, x + StepX(d), z + StepZ(d), out RM_TrackRecord from, out int into, out _) && from.cell == rec.cell && into == d) next = d;
            }
            if ((rec.Direction & 1) == 0) return;
            while (run < MaxRun)
            {
                x -= StepX(rec.Direction);
                z -= StepZ(rec.Direction);
                if (!pool.InBounds(x, z) || !pool.TryGet(pool.CellIndex(x, z), out RM_TrackRecord p)) return;
                int wait = rec.tick - p.tick;
                if ((p.Direction & 1) == 0 || p.style != rec.style || wait <= 0 || wait > MaxGap) return;
                rec = p;
                run++;
            }
        }

        /// <summary>
        /// A cell keeps one record, so a walker who crosses a crawler's trough takes its record away. The trough is still read from
        /// the cells before and after: true when one ran through this cell, into it by <paramref name="direction"/> and out by
        /// <paramref name="next"/>; <paramref name="from"/> is the crawler's record before this cell (its style and age).
        /// </summary>
        public static bool Crossed(RM_TrackPool pool, int x, int z, out RM_TrackRecord from, out int direction, out int next)
        {
            from = default(RM_TrackRecord);
            direction = next = -1;
            if (!pool.InBounds(x, z) || !pool.TryGet(pool.CellIndex(x, z), out RM_TrackRecord here) || here.Drag) return false;
            int best = int.MaxValue;
            for (int d = 0; d < 8; d++)
            {
                int px = x - StepX(d), pz = z - StepZ(d);
                if (!pool.InBounds(px, pz) || !pool.TryGet(pool.CellIndex(px, pz), out RM_TrackRecord p) || !p.Drag || p.tick >= here.tick) continue;
                if (NextOf(pool, p, px, pz) >= 0) continue;      // he went on somewhere else
                for (int e = 0; e < 8; e++)
                {
                    int qx = x + StepX(e), qz = z + StepZ(e);
                    if (((e - d) & 7) == 4 || !pool.InBounds(qx, qz) || !pool.TryGet(pool.CellIndex(qx, qz), out RM_TrackRecord q)) continue;
                    int wait = q.tick - p.tick;
                    if (!q.Drag || q.Direction != e || q.style != p.style || wait <= 0 || wait > 2 * MaxGap || wait >= best) continue;
                    best = wait;
                    from = p;
                    direction = d;
                    next = e;
                }
            }
            return direction >= 0;
        }

        private static int NextOf(RM_TrackPool pool, RM_TrackRecord rec, int x, int z)
        {
            int next = -1, best = int.MaxValue;
            for (int d = 0; d < 8; d++)
            {
                int nx = x + StepX(d), nz = z + StepZ(d);
                if (!pool.InBounds(nx, nz) || !pool.TryGet(pool.CellIndex(nx, nz), out RM_TrackRecord n)) continue;
                int wait = n.tick - rec.tick;
                if (n.Direction != d || n.style != rec.style || wait <= 0 || wait > MaxGap || wait >= best) continue;
                best = wait;
                next = d;
            }
            return next;
        }

        /// <summary>Most feet one record lays (an animal's fore and hind paw at each of a diagonal cell's three steps).</summary>
        public const int MaxFeet = 6;

        /// <summary>
        /// Fills <paramref name="into"/> (room for MaxFeet) with the feet of one record and returns how many.
        /// <paramref name="lightDegrees"/> is the compass bearing the light travels TO (shadows fall that way).
        ///
        /// The walker's line through the cell is a curve from the middle of the side (or the corner) he came in by
        /// to the one he left by, so a trail bends through a turn. The steps are even along that line, however it bends, and
        /// each foot stands across it and turns with it.
        ///
        /// FOUR LEGS. A step lays the fore and the hind foot of one side, the hind foot well behind the fore, so the hind foot of
        /// one side comes down between the two fore feet: four separate prints in a walk. Variants 0 and 1 are fore feet, 2 and 3 hind.
        ///
        /// LEFT AND RIGHT. A straight cell holds two steps, left then right. A diagonal cell is 1.41 cells long and
        /// holds three, so the stride stays the same (0.47 cells against 0.5); three steps change feet from cell to cell, so
        /// the side comes from the place in the diagonal run, and an odd run ends on two steps to hand over in turn.
        /// </summary>
        public static int Feet(RM_TrackKind kind, int cellIndex, int x, int z, int direction, int next, int run, float drawSize, int tick,
            float lightDegrees, RM_TrackFoot[] into)
        {
            // lengths and offsets in drawn sizes, angles in degrees
            float length, lateral, splay, wobble, apart = 0f;       // apart: half the way from a hind foot to its fore foot
            switch (kind)
            {
                case RM_TrackKind.Human: length = 0.6f; lateral = 0.11f; splay = 6f; wobble = 7f; break;
                case RM_TrackKind.Animal: length = 0.38f; lateral = 0.14f; splay = 3f; wobble = 9f; apart = 0.25f; break;
                case RM_TrackKind.Large: length = 0.47f; lateral = 0.16f; splay = 4f; wobble = 9f; apart = 0.26f; break;
                case RM_TrackKind.Drag: length = 0f; lateral = 0f; splay = 0f; wobble = 0f; break;
                default: return 0;
            }
            if (next < 0 || ((next - direction) & 7) == 4) next = direction;     // turned on his heel: the line ends here
            apart = Math.Min(apart * drawSize, kind == RM_TrackKind.Large ? 0.35f : 0.15f);      // a big sprite's feet still stand in their own cell
            float inX = StepX(direction), inZ = StepZ(direction), outX = StepX(next), outZ = StepZ(next);
            uint h = Seed(cellIndex, tick);
            if (kind == RM_TrackKind.Drag)
            {
                // a trough follows the crawler's curve in short pieces, each about a quarter cell; each one fades into the next
                float way = 0f;
                for (int c = 0; c < Chords; c++) way += Chord(inX, inZ, outX, outZ, c);
                int pieces = Math.Max(3, Math.Min(MaxFeet, (int)Math.Ceiling(way / DragPiece - 0.05f)));
                if (next != direction) pieces = MaxFeet;       // a bend takes the shortest pieces, so no joint turns far
                for (int i = 0; i < pieces; i++)
                {
                    Along(inX, inZ, outX, outZ, i / (float)pieces, 0f, out _, out _, out float nearX, out float nearZ);
                    Along(inX, inZ, outX, outZ, (i + 1f) / pieces, 0f, out _, out _, out float farX, out float farZ);
                    Along(inX, inZ, outX, outZ, (i + 0.5f) / pieces, 0f, out float px, out float pz, out float tx, out float tz);
                    var t = new RM_TrackFoot
                    {
                        dx = px,
                        dz = pz,
                        angle = Compass(tx, tz),
                        width = drawSize / BaseSize * Span,
                        length = way / pieces * Span,
                        turn = (float)(Math.Atan2(farX * nearZ - farZ * nearX, farX * nearX + farZ * nearZ) * 180.0 / Math.PI),
                        variant = Pick(ref h)
                    };
                    // back to front a trough looks the same, so its 16 suns share half the compass, 11.25 degrees each: no joint shows a jump in the light
                    int half = (int)Math.Floor((lightDegrees - t.angle) / (SunStep * 0.5f) + 0.5f) & (2 * Suns - 1);
                    t.sun = half & (Suns - 1);
                    t.mirror = half >= Suns;
                    into[i] = t;
                }
                return pieces;
            }

            bool diagonal = (direction & 1) != 0;
            bool handOver = diagonal && (run & 1) == 0 && (next & 1) == 0;       // the last step of an odd run
            bool big = kind == RM_TrackKind.Large;                              // one side a cell, fore and hind foot apart
            int steps = big ? (handOver ? 2 : 1) : diagonal && !handOver ? 3 : 2;
            int first = big ? x + z + (diagonal ? 1 + run : 0) : diagonal ? run : 0;
            float stray = big && diagonal ? 0f : 0.05f * Math.Min(drawSize, 0.9f);      // a big animal's diagonal step is a whole 1.41 cells already
            int n = 0;
            for (int i = 0; i < steps; i++)
            {
                bool right = ((first + i) & 1) == 1;
                int side = right ? 1 : -1;
                for (int hind = 0; hind < (apart > 0f ? 2 : 1); hind++)
                {
                    float j1 = Next(ref h), j2 = Next(ref h), j3 = Next(ref h), j4 = Next(ref h);
                    float size = drawSize * length * (1f + 0.07f * j4) * (hind == 1 ? 0.9f : 1f);
                    Along(inX, inZ, outX, outZ, (i + 0.5f) / steps, (hind == 1 ? -apart : apart) + stray * j1,
                        out float px, out float pz, out float tx, out float tz);
                    float across = side * lateral * drawSize * (hind == 1 ? 0.75f : 1f) + 0.03f * drawSize * j2;
                    var f = new RM_TrackFoot
                    {
                        dx = px + tz * across,
                        dz = pz - tx * across,
                        width = size * Span,
                        length = size * Span,
                        angle = Compass(tx, tz) + side * splay + wobble * j3,
                        mirror = right,
                        variant = apart > 0f ? hind * 2 + (Pick(ref h) & 1) : Pick(ref h)
                    };
                    f.sun = SunSeen(lightDegrees, f.angle, right);
                    into[n++] = f;
                }
            }
            return n;
        }

        /// <summary>
        /// Does this foot come down in this piece of trough or on its rims (both measured from one cell's centre)?
        /// Such a foot is drawn without a rim of its own and never darker than a print on open ground.
        /// The capsule (in soles: half breadth, and half its straight part in two steps) is the tightest that holds every mark on the kind's four sheets, measured.
        /// </summary>
        public static bool InTrough(RM_TrackKind kind, RM_TrackFoot foot, RM_TrackFoot piece)
        {
            float a = foot.angle * (float)Math.PI / 180f, b = piece.angle * (float)Math.PI / 180f;
            float fx = (float)Math.Sin(a), fz = (float)Math.Cos(a), px = (float)Math.Sin(b), pz = (float)Math.Cos(b);
            float sole = foot.length / Span, broad = kind == RM_TrackKind.Animal ? 0.64f : kind == RM_TrackKind.Large ? 0.505f : 0.34f,
                step = kind == RM_TrackKind.Animal ? 0f : kind == RM_TrackKind.Large ? 0.05f : 0.15f, wide = piece.width / Span * TroughHalf + sole * broad, half = piece.length / Span * 0.5f;
            for (int i = -2; i <= 2; i++)
            {
                float x = foot.dx + fx * sole * step * i - piece.dx, z = foot.dz + fz * sole * step * i - piece.dz;
                float along = Math.Max(-half, Math.Min(half, x * px + z * pz));
                x -= px * along;
                z -= pz * along;
                if (x * x + z * z < wide * wide) return true;
            }
            return false;
        }

        /// <summary>
        /// The tint of a foot in a trough. Its sheet (relief_prints.py, sunk) holds the bare ground's colour and covers fully where the print is deepest;
        /// the tint takes that to the darkest tone the same print has on open ground at this age and opacity. So shade never adds to shade.
        /// </summary>
        public static void SunkTint(bool snow, int ageStep, float opacity, out float r, out float g, out float b)
        {
            float deep = (ageStep < 2 ? 0.96f : snow ? 0.81f : 0.62f) * Math.Max(0f, Math.Min(1f, opacity * AgeOpacity[ageStep]));
            r = 1f - deep * (1f - (snow ? 68f / 235f : 44f / 196f));
            g = 1f - deep * (1f - (snow ? 86f / 240f : 36f / 170f));
            b = 1f - deep * (1f - (snow ? 118f / 248f : 34f / 125f));
        }

        /// <summary>Half a trough to the crest of its rims, in cells at the default size (relief_prints.py: hollow .17, rim .022 wide).</summary>
        public const float TroughHalf = 0.19f;
        private const int Chords = 16;
        /// <summary>Length of one piece of a trough in cells; the trough's relief is drawn for it (relief_prints.py, PIECE).</summary>
        private const float DragPiece = 0.25f;

        /// <summary>
        /// The point that lies <paramref name="share"/> of the walker's line plus <paramref name="more"/> cells from where he came in,
        /// from the cell's centre, and his heading there (length 1). Before and beyond the cell the line runs straight on.
        /// </summary>
        private static void Along(float inX, float inZ, float outX, float outZ, float share, float more,
            out float px, out float pz, out float tx, out float tz)
        {
            float total = 0f;
            for (int c = 0; c < Chords; c++) total += Chord(inX, inZ, outX, outZ, c);
            float left = share * total + more, at = 0f, over = 0f;
            if (left <= 0f) over = left;
            else if (left >= total) { at = 1f; over = left - total; }
            else
                for (int c = 0; c < Chords; c++)
                {
                    float l = Chord(inX, inZ, outX, outZ, c);
                    if (left <= l) { at = (c + left / l) / Chords; break; }
                    left -= l;
                    at = 1f;
                }
            tx = (1f - at) * inX + at * outX;
            tz = (1f - at) * inZ + at * outZ;
            float norm = (float)Math.Sqrt(tx * tx + tz * tz);
            tx /= norm;
            tz /= norm;
            px = at * at * 0.5f * outX - (1f - at) * (1f - at) * 0.5f * inX + tx * over;
            pz = at * at * 0.5f * outZ - (1f - at) * (1f - at) * 0.5f * inZ + tz * over;
        }

        private static float Chord(float inX, float inZ, float outX, float outZ, int c)
        {
            float a = c / (float)Chords, b = (c + 1) / (float)Chords;
            float o = (b * b - a * a) * 0.5f, i = ((1f - a) * (1f - a) - (1f - b) * (1f - b)) * 0.5f;
            float x = o * outX + i * inX, z = o * outZ + i * inZ;
            return (float)Math.Sqrt(x * x + z * z);
        }

        private static float Compass(float x, float z) => (float)(Math.Atan2(x, z) * 180.0 / Math.PI);

        private static int SunSeen(float light, float angle, bool mirror)
        {
            float seen = light - angle;
            if (mirror) seen = -seen;
            return (int)Math.Floor(seen / SunStep + 0.5f) & (Suns - 1);
        }

        private static int Pick(ref uint h) => Math.Min(Variants - 1, (int)((Next(ref h) + 1f) * 0.5f * Variants));

        /// <summary>The tile's rectangle in texture space (v up): columns run left to right, rows from the top.</summary>
        public static void Tile(int sun, int variant, out float u0, out float v0, out float u1, out float v1)
        {
            int col = sun % Columns, row = variant * (Suns / Columns) + sun / Columns;
            u0 = col / (float)Columns;
            u1 = (col + 1) / (float)Columns;
            v1 = 1f - row / (float)Rows;
            v0 = 1f - (row + 1) / (float)Rows;
        }

        private static uint Seed(int cell, int tick)
        {
            unchecked
            {
                uint h = (uint)cell * 73856093u ^ (uint)tick * 19349663u;
                h ^= h >> 13; h *= 1274126177u; h ^= h >> 16;
                return h;
            }
        }

        /// <summary>-1..1</summary>
        private static float Next(ref uint h)
        {
            unchecked { h = h * 1664525u + 1013904223u; }
            return ((h >> 16) & 0xFFF) / 2047.5f - 1f;
        }
    }
}
