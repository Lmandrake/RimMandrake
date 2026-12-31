using System;
using System.Linq;

namespace RimMandrake.PaintedClothes
{
    // Hair under a hat: the one way for every hairstyle and every hat, ours, the game's and those of other mods. The game leaves all hair out under a hat.
    // This takes the picture of the whole hair and the pictures of the hats on it, and gives the hair as a hat leaves it:
    //   * above the rim nothing stands outside the shell;
    //   * below the rim the hair comes out as wide as the shell is there, and hangs close to the neck and the shoulders; its length stays;
    //   * hair that ends at the rim leaves nothing;
    //   * out of a closed helmet comes only long hair, at the nape; where the shell of one ends above the nape, the back of the skull keeps its hair;
    //   * headgear that leaves the crown bare (a band, a mask, a coronet) presses nothing: null, the hair is drawn whole.
    // A head of another shape (`own`: only gear made for it goes on it) has no such skull: its headgear takes all hair in, or, where it leaves the crown bare, the hair keeps to its edge.
    // Into a stiff collar or a cowl (TucksHair) the hair goes at the edge of the cloth and does not come out below it: `Tucked`.
    // It measures on the canvas of the head, 512 wide: every painted and every drawn head has its crown near 156, its widest place, 93 from the middle, near 250 and its
    // chin near 358. Plain arithmetic on arrays, for a worker thread and for the test (selftest_clothes_regressions.py).
    public static class HairPress
    {
        public const int Canvas = 512, Middle = 256;
        private const int Lock = 16;                                 // hair that comes out less far than this is no lock
        private const int BelowTheChin = 372;                        // long hair ends lower than this
        private const int Nape = 336;                                // down to here the hair of the back of the head grows
        private const float Shade = .72f, ShadeDeep = 22f;           // the shadow of the rim on the hair

        // How far a head reaches from the middle, every 10 rows from its crown (row 156): the front and the back view, and the back of the skull from the side.
        private static readonly float[] broad = { 15, 47, 65, 75, 80, 83, 85, 90, 95, 95, 94, 91, 87, 80, 74, 68, 62, 57, 51, 40 }, skull = { 20, 55, 72, 84, 91, 96, 98, 99, 99, 99, 97, 94, 88, 80, 68, 55, 38, 20, 5, 0 };

        // The head with the hair that lies flat on it. A hat covers it or leaves it free, but no hat leaves it bald.
        private static float Head(int y, bool nape)
        {
            float at = (y - 156) / 10f; float[] line = nape ? skull : broad; if (at < 0f || at >= line.Length - 1) return 0f;
            return line[(int)at] + (line[(int)at + 1] - line[(int)at]) * (at - (int)at) + 4f;
        }

        // One hat as it lies on the head: its size beside the canvas of the head and how far it is moved up, in points of the canvas.
        public struct Hat { public Picture Image; public float Scale, Up; public Hat(Picture image, float scale = 1f, float up = 0f) { Image = image; Scale = scale; Up = up; } }

        // All three views. null: the hats press the hair in no view. Where they press it in one view only (a small cap stands before the crown but not behind it), the
        // other views get the whole hair: the game shows another side for a missing one, and the back of the head was bald.
        public static Picture[] Views(Picture[] hair, Hat[][] hats, bool closed, float wide = 1f, float high = 1f, bool own = false)
        {
            var made = new Picture[hair.Length]; bool any = false;
            for (int i = 0; i < hair.Length; i++) { if (hair[i] != null) made[i] = Run(hair[i], hats[i], i, closed, wide, high, own); any |= made[i] != null; }
            if (!any) return null;
            for (int i = 0; i < hair.Length; i++) made[i] ??= hair[i];
            return made;
        }

        // side: 0 front, 1 the right side (the face looks right), 2 behind. wide, high: the size of the picture of the hair beside the canvas of the head (a narrow head has narrow hair).
        public static Picture Run(Picture hair, Hat[] hats, int side, bool closed, float wide = 1f, float high = 1f, bool own = false)
        {
            bool[] shell = Shell(hats); bool bare = !closed && LeavesCrownBare(shell, own ? 30 : 0);
            if (bare && !own) return null;
            int size = Math.Max(256, Math.Max(hair.W, hair.H)); var made = new Picture(size, size, new byte[size * size * 4]);
            if (own && !bare || closed && side == 0) return made;       // locks that came out below a hood on a long neck looked like a fringe sewn to its hem
            float k = Canvas / (float)size;                             // points of the canvas for one point of the picture made
            // Rows of the canvas: how far the hair and the shell reach on each side of the middle.
            Half left = new Half(hair, shell, -1, side, closed, wide, high, own, bare), right = new Half(hair, shell, 1, side, closed, wide, high, own, bare);
            if (side == 2) left.Nothing = right.Nothing = left.Nothing && right.Nothing;      // from behind it is one head of hair
            if (side == 1 && !closed) right.Nothing &= left.Nothing;   // from the side too: the curls before the ear ended at the middle of the head in a line like a ruler
            float[] front = closed && side == 1 ? Front(left, right) : null;
            var top = new int[Canvas]; var under = new int[Canvas];     // the first and the last point of the shell in each column
            for (int x = 0; x < Canvas; x++)
            {
                top[x] = Canvas; under[x] = -999;
                for (int y = 0; y < Canvas; y++) if (shell[y * Canvas + x]) { under[x] = y; if (top[x] == Canvas) top[x] = y; }
            }
            for (int j = 0; j < size; j++)
            {
                float y = (j + .5f) * k; int row = Math.Min(Canvas - 1, (int)y); float flat = own ? 0f : Head(row, false);
                for (int i = 0; i < size; i++)
                {
                    float x = (i + .5f) * k, d = x - Middle; Half h = d < 0 ? left : right; float away = Math.Abs(d); int column = Math.Min(Canvas - 1, (int)x);
                    float back = own ? -1f : side == 0 ? 30f : closed && row < Nape ? Head(row, side == 1) : -1f;      // what stays on the skull where hardly anything hangs
                    if (closed && (row <= h.Rim && away > back || side == 1 && d > -14f) || h.Nothing && row > h.Rim && away > back || away > h.To[row]) continue;
                    if (row < top[column] && row <= h.Rim && away > flat) continue;            // over the top of the hat
                    float t = d;
                    if (front != null && front[row] < h.Ends[row]) { if (d > front[row]) continue; float to = -left.To[row]; if (d > to) t = to + (d - to) * (left.Ends[row] - to) / Math.Max(1f, front[row] - to); }
                    float from = t > 0f && d < 0f ? t : h.Source(row, Math.Abs(t)); if (from < 0f) continue;
                    float sx = Middle + (t < 0 ? -from : from); int o = (j * size + i) * 4;
                    if (!Sample(hair, ((sx - Middle) / wide + Middle) / Canvas, ((y - Middle) / high + Middle) / Canvas, made.Rgba, o)) continue;
                    float below = row - under[column];
                    if (below < 0f || below >= ShadeDeep || shell[row * Canvas + column]) continue;
                    float dark = Shade + (1f - Shade) * below / ShadeDeep;
                    for (int c = 0; c < 3; c++) made.Rgba[o + c] = (byte)(made.Rgba[o + c] * dark);
                }
            }
            return made;
        }

        // From the side, out of a closed helmet: where the front edge of the hair lies in each row. It lay in one upright line behind the neck, as if cut off there; it keeps the curve that it has.
        private static float[] Front(Half left, Half right)
        {
            float most = -999f; var line = new float[Canvas];
            for (int y = 0; y < Canvas; y++) { left.Ends[y] = right.Last[y] > 0f ? right.Last[y] : left.First[y] < Middle ? -left.First[y] : -999f; if (y > Math.Max(left.Rim, 250)) most = Math.Max(most, left.Ends[y]); }
            for (int y = 0; y < Canvas; y++) line[y] = most > -14f ? Math.Min(left.Ends[y], -14f - .5f * Math.Min(48f, Math.Max(0f, most - left.Ends[y]))) : 999f;
            return line;
        }

        // A cloth of the body that the hair goes into. A point of the canvas of the head lies Ahead points before the middle of the cloth and Down points above it; the cloth is drawn so much wider.
        // over: it is drawn over the hair, and the hair goes on behind its edge as far as the cloth covers it. A head turns a little on its neck, and ground showed between the two.
        public struct Cloth { public Picture Image; public float Wide, Ahead, Down; public bool Over; public Cloth(Picture image, float wide, float ahead, float down, bool over) { Image = image; Wide = wide; Ahead = ahead; Down = down; Over = over; } }

        private const int Behind = 44;
        private const int Into = 30;                                 // a cloth under the head: its far rim is so far above the place where the head ends

        // From the side and from behind: in each column the hair ends where the cloth begins; beside the cloth, where its nearest column begins. A cloth under the head (from the
        // side, the cowl) has the skull over it below its upper edge: the hair goes on down over it, or a wedge of skin showed between hair and cloth.
        public static Picture Tucked(Picture hair, Cloth[] cloths, float wide = 1f, float high = 1f)
        {
            var top = new int[Canvas]; for (int x = 0; x < Canvas; x++) top[x] = Canvas;
            foreach (Cloth c in cloths)
            {
                var from = new int[Canvas]; var until = new int[Canvas]; int first = -1, last = -1;
                for (int x = 0; x < Canvas; x++)
                {
                    from[x] = Canvas; int p = (int)(((x + .5f - Middle + c.Ahead) / c.Wide + Middle) / Canvas * c.Image.W); if (p < 0 || p >= c.Image.W) continue;
                    for (int y = 0; y < Canvas; y++)
                    {
                        int q = (int)((y + .5f - c.Down) / Canvas * c.Image.H); bool on = q >= 0 && q < c.Image.H && y >= c.Down && c.Image.Rgba[(q * c.Image.W + p) * 4 + 3] > 127;
                        if (on && from[x] == Canvas) from[x] = y;
                        if (!on && from[x] < Canvas) break;
                        until[x] = y;
                    }
                    if (from[x] < Canvas) { last = x; if (first < 0) first = x; }
                }
                if (first < 0) continue;
                if (c.Over) for (int x = first; x <= last; x++) from[x] += Math.Max(0, Math.Min(Behind, Math.Min(until[Math.Max(first, x - 12)], until[Math.Min(last, x + 12)]) - from[x] - 12));
                else for (int x = first; x <= last; x++) if (from[x] < Canvas) from[x] += Math.Max(0, Math.Min(Into, until[x] - from[x] - 12));
                for (int x = 0; x < Canvas; x++) top[x] = Math.Min(top[x], from[Math.Max(first, Math.Min(last, x))]);
            }
            var made = new Picture(hair.W, hair.H, (byte[])hair.Rgba.Clone());
            for (int j = 0; j < hair.H; j++)
                for (int i = 0; i < hair.W; i++)
                {
                    int x = (int)(((i + .5f) / hair.W * Canvas - Middle) * wide + Middle), o = (j * hair.W + i) * 4; float y = ((j + .5f) / hair.H * Canvas - Middle) * high + Middle, over = top[Math.Max(0, Math.Min(Canvas - 1, x))] + 2f - y;
                    if (over < 2f) made.Rgba[o + 3] = (byte)(made.Rgba[o + 3] * Math.Max(0f, over / 2f));
                    if (over < ShadeDeep) { float dark = Shade + (1f - Shade) * Math.Max(0f, over) / ShadeDeep; for (int c = 0; c < 3; c++) made.Rgba[o + c] = (byte)(made.Rgba[o + c] * dark); }
                }
            return made;
        }

        private static bool[] Shell(Hat[] hats)
        {
            var on = new bool[Canvas * Canvas];
            foreach (Hat hat in hats)
                for (int y = 0; y < Canvas; y++)
                {
                    float v = ((y + .5f + hat.Up - Middle) / hat.Scale + Middle) / Canvas; int q = (int)(v * hat.Image.H); if (v < 0f || q >= hat.Image.H) continue;
                    for (int x = 0; x < Canvas; x++)
                    {
                        float u = ((x + .5f - Middle) / hat.Scale + Middle) / Canvas; int p = (int)(u * hat.Image.W);
                        if (u >= 0f && p < hat.Image.W && hat.Image.Rgba[(q * hat.Image.W + p) * 4 + 3] > 127) on[y * Canvas + x] = true;
                    }
                }
            return on;
        }

        // The crown: 60 to each side of the middle, the first 35 rows of the head. A hood for a long head may be open in front as high as that: there from 30 on.
        private static bool LeavesCrownBare(bool[] shell, int from)
        {
            int n = 0, on = 0;
            for (int y = 160; y < 195; y++) for (int x = Middle - 60; x < Middle + 60; x++) { if (Math.Abs(x - Middle) < from) continue; n++; if (shell[y * Canvas + x]) on++; }
            return on < .5f * n;
        }

        // One half of a view: the hair from the middle to the left or to the right.
        private sealed class Half
        {
            public readonly int Rim; public bool Nothing; public readonly float[] To = new float[Canvas], Ends = new float[Canvas]; public float[] First, Last;       // First, Last: the nearest and the farthest hair as it is; Ends: its front edge from the side
            private readonly float[] inner, outer, start = new float[Canvas];

            public Half(Picture hair, bool[] shell, int sign, int side, bool closed, float wide, float high, bool own, bool bare)
            {
                bool face = side == 1 && sign > 0, nape = side == 1 && sign < 0;
                bool On(int y, int d) { int x = Middle + sign * d; return x >= 0 && x < Canvas && shell[y * Canvas + x]; }
                float Skull(int y) => face || own ? 0f : Head(y, nape);
                // The rim: the last row, from the top without a gap, where the shell covers the side of the head.
                int near = face ? 48 : 68, far = face ? 78 : 98; Rim = -1; int pass = 0;
                for (; !own && pass < 2 && Rim < 0; pass++, near = 0, far = 40)
                    for (int y = 60, gap = 0; y < Canvas; y++)
                    {
                        int n = 0; for (int d = near; d < far; d++) if (On(y, d)) n++;
                        if (2 * n >= far - near) { Rim = y; gap = 0; }
                        else if (Rim >= 0 && ++gap > 6) break;
                    }
                var edges = new int[Canvas]; float half = 0f, most = face ? 84f : 104f, close = face ? 80f : nape ? 76f : 84f;
                for (int y = 0; y < Canvas; y++)
                {
                    int d = 0, edge = 0; while (d < Middle && !On(y, d)) d++;
                    if (y < 200 && d > 30) d = Middle;                          // over the shell, beside a feather or a horn
                    int over = y > 250 && y <= Rim ? 60 : 5;                    // down there a knot hangs beside the cloth under the chin
                    for (int gap = 0; d < Middle && gap < over; d++) if (On(y, d)) { edge = d; gap = 0; } else gap++;
                    edges[y] = edge; To[y] = Math.Max(edge - 3, Skull(y));
                }
                if (own)                                                         // the last row, from the top without a gap, where the shell is wider than a point
                    for (int y = 0, gap = 0; y < Canvas && gap <= 6; y++) { bool on = bare ? On(y, 8) : edges[y] > 40; if (on) { Rim = y; gap = 0; } else if (Rim >= 0) gap++; }
                for (int y = Math.Max(0, Rim - 13); y <= Rim; y++) half = Math.Max(half, edges[y]);
                half = (pass > 1 ? most : Math.Min(closed || face ? half : Math.Max(half, 88f), most)) - 5f; close = Math.Min(close, half + 6f);
                if (own) { half = edges.Skip(Math.Max(0, Rim - 13)).Take(Math.Min(14, Rim + 1)).DefaultIfEmpty(0).Max() - 5f; close = bare ? Middle : half; }
                for (int y = Rim + 1; y < Canvas; y++) { float t = Math.Min(1f, (y - Rim) / 70f); To[y] = Math.Max(half + (close - half) * t * t * (3f - 2f * t), Skull(y)); }
                // Under a brim that curves up beside the head, and under a cloth that is knotted aside, the hair begins right below the cloth: it stood there in a corner, with ground between the two.
                if (!own && !closed)
                    for (int y = 0, reach = 0; y <= Rim; y++) { if (y >= 200) To[y] = Math.Max(To[y], Math.Min(reach, half)); for (int d = reach; d < half; d++) if (On(y, d)) reach = d + 1; }
                // The hair as it is.
                inner = new float[Canvas]; outer = new float[Canvas]; int last = -1;
                for (int y = 0; y < Canvas; y++)
                {
                    int q = (int)(((y + .5f - Middle) / high + Middle) / Canvas * hair.H); inner[y] = Middle; if (q < 0 || q >= hair.H) continue;
                    for (int d = 0; d < Middle; d++)
                    {
                        int p = (int)(((sign * (d + .5f)) / wide + Middle) / Canvas * hair.W);
                        if (p < 0 || p >= hair.W || hair.Rgba[(q * hair.W + p) * 4 + 3] <= 60) continue;
                        if (inner[y] == Middle) inner[y] = d;
                        outer[y] = d + 1;
                    }
                    if (outer[y] > 30f) last = y;
                }
                int low = Rim; if (closed) for (int y = Math.Max(0, Rim); y < Canvas; y++) for (int d = 10; d < 60; d++) if (On(y, d)) low = y;
                Nothing = last - low < (closed ? 2 * Lock : Lock) || closed && last < BelowTheChin;
                Soft(outer, true); Soft(inner, false); First = (float[])inner.Clone(); Last = (float[])outer.Clone();
                for (int y = 0; y < Canvas; y++)
                {
                    if (outer[y] <= 0f) continue;
                    if (bare) { start[y] = inner[y]; outer[y] = To[y]; continue; }  // nothing is moved
                    if (!bare && y > Rim && outer[y] > .7f * To[y])                  // the hair keeps its own outline there, rounded in to the width of the hat and never cut off at it
                        To[y] = Math.Max(To[y] * (1f - .3f * (float)Math.Exp(-(outer[y] - .7f * To[y]) / (.3f * To[y]))), Math.Min(outer[y], Skull(y)));
                    if (outer[y] <= To[y]) { To[y] = y > Rim ? To[y] : outer[y]; start[y] = inner[y]; outer[y] = Math.Max(outer[y], To[y]); if (y > Rim) outer[y] = To[y]; continue; }
                    // A lock is moved in whole as far as it can be, and pressed for the rest. In front of a face it does not go over the eyes.
                    float least = side == 0 && y < 345 ? .74f : .3f;
                    start[y] = Math.Max(0f, Math.Min(inner[y], Math.Max(Math.Min(inner[y], least * To[y]), To[y] - .8f * (outer[y] - inner[y]))));
                }
            }

            // Where the point so far from the middle comes from; -1: from nowhere.
            public float Source(int y, float d)
            {
                float a = start[y], b = To[y], from = inner[y], to = outer[y];
                if (to <= 0f || b <= 0f) return -1f;
                if (d < a) return a <= 0f ? 0f : d * from / a;
                return b - a < 1f ? to : from + (d - a) * (to - from) / (b - a);
            }

            // An even line round the edge of the hair: the farthest (or the nearest) of the rows around, then their mean.
            private static void Soft(float[] line, bool farthest)
            {
                const int R = 14; var a = (float[])line.Clone();
                for (int y = 0; y < Canvas; y++)
                {
                    if (farthest ? line[y] <= 0f : line[y] >= Middle) continue;
                    float v = line[y]; for (int q = Math.Max(0, y - R); q <= Math.Min(Canvas - 1, y + R); q++) v = farthest ? Math.Max(v, line[q]) : Math.Min(v, line[q]);
                    a[y] = v;
                }
                for (int y = 0; y < Canvas; y++)
                {
                    float s = 0f; int n = 0;
                    for (int q = Math.Max(0, y - R); q <= Math.Min(Canvas - 1, y + R); q++) if (farthest ? a[q] > 0f : a[q] < Middle) { s += a[q]; n++; }
                    line[y] = n == 0 || (farthest ? a[y] <= 0f : a[y] >= Middle) ? a[y] : farthest ? Math.Max(s / n, line[y]) : Math.Min(s / n, line[y]);
                }
            }
        }

        // The hair at a place (0 to 1 from the top left), mixed from four points by their alpha.
        private static bool Sample(Picture p, float u, float v, byte[] into, int o)
        {
            float x = u * p.W - .5f, y = v * p.H - .5f; int x0 = (int)Math.Floor(x), y0 = (int)Math.Floor(y); float r = 0f, g = 0f, b = 0f, a = 0f;
            for (int j = 0; j < 2; j++)
                for (int i = 0; i < 2; i++)
                {
                    int px = x0 + i, py = y0 + j; if (px < 0 || py < 0 || px >= p.W || py >= p.H) continue;
                    int q = (py * p.W + px) * 4; float w = (i == 0 ? 1f - (x - x0) : x - x0) * (j == 0 ? 1f - (y - y0) : y - y0) * p.Rgba[q + 3];
                    r += w * p.Rgba[q]; g += w * p.Rgba[q + 1]; b += w * p.Rgba[q + 2]; a += w;
                }
            if (a < 1f) return false;
            into[o] = (byte)(r / a); into[o + 1] = (byte)(g / a); into[o + 2] = (byte)(b / a); into[o + 3] = (byte)a;
            return true;
        }
    }
}
