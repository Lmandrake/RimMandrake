using System;

namespace RimMandrake.CreatureBehaviors
{
    // ════════════════════════════════════════════════════════════════════
    // Shade in the shape of the thing that throws it (his walk of 2026-12-24: "the shade should show appropriately: right
    // now it's just a disc around the plant"). System only: Source/SelfTest compiles this exact file.
    //
    // The shape is the thing's own drawn picture (RM_SilhouetteMasks reads its alpha). The game looks steeply down, so a
    // picture point v cells above the thing's foot is a point that stands HEIGHT x v cells tall and leans DEPTH x v cells
    // back over the ground. The sun throws a point h tall h x cot(E) cells along the shadow direction. Both are straight
    // lines from the foot, so the shadow is one shear of the picture:
    //     ground = (u, base) + v x (kx, kz),   kx = dirX x s,   kz = +-(DEPTH + |dirZ| x s),   s = HEIGHT x cot(E)
    // anchored where the thing stands. |kz| never falls under DEPTH, so no sun direction folds the shape to a line.
    // Each ground texel maps back to one picture point: no gap, no double darkening. The edge softens with the distance the
    // shadow has flown, as a real penumbra does. Shapes join by max: two shadows that meet are one shadow.
    //
    // One layer of texels holds every such shadow. A cell's shade is the mean darkness of its texels, and the drawer
    // draws the same texels: what cools and what is seen are one thing.
    // ════════════════════════════════════════════════════════════════════

    /// <summary>One picture's shape: alpha 0..1, N x N, row 0 = the picture's bottom, at four softnesses.</summary>
    public sealed class RM_SilMask
    {
        public const int N = 64;
        /// <summary>The blur of each level, as a share of the picture's side.</summary>
        public static readonly float[] LevelBlur = { 0f, 0.025f, 0.06f, 0.13f };
        public readonly float[][] levels = new float[4][];
        /// <summary>The rows (0..1 of the height) and columns that hold the shape.</summary>
        public readonly float v0, v1, u0, u1;
        public readonly bool empty;
        private RM_SilMask body;
        /// <summary>The same shape without its ropes and thin poles (itself when nothing thicker is there).</summary>
        public RM_SilMask Body
        {
            get
            {
                if (body == null)
                {
                    body = new RM_SilMask(levels[2]);
                    if (body.empty) body = this;
                }
                return body;
            }
        }

        /// <summary>alpha: N x N, 0..1, row 0 = bottom.</summary>
        public RM_SilMask(float[] alpha)
        {
            int r0 = N, r1 = -1, c0 = N, c1 = -1;
            float[] a = new float[N * N];
            for (int y = 0; y < N; y++)
            {
                for (int x = 0; x < N; x++)
                {
                    float q = RM_SunHeatMath.Clamp01((alpha[y * N + x] - 0.25f) * 2f);
                    a[y * N + x] = q;
                    if (q > 0.5f)
                    {
                        r0 = Math.Min(r0, y); r1 = Math.Max(r1, y);
                        c0 = Math.Min(c0, x); c1 = Math.Max(c1, x);
                    }
                }
            }
            empty = r1 < 0;
            v0 = empty ? 0f : r0 / (float)N; v1 = empty ? 1f : (r1 + 1) / (float)N;
            u0 = empty ? 0f : c0 / (float)N; u1 = empty ? 1f : (c1 + 1) / (float)N;
            levels[0] = a;
            for (int k = 1; k < 4; k++) levels[k] = Blur(a, LevelBlur[k] * N);
        }

        /// <summary>A filled ellipse: the stand-in where a picture cannot be read (a game with no graphics).</summary>
        public static RM_SilMask Ellipse()
        {
            float[] a = new float[N * N];
            for (int y = 0; y < N; y++)
                for (int x = 0; x < N; x++)
                {
                    float dx = (x + 0.5f) / N * 2f - 1f, dy = (y + 0.5f) / N * 2f - 1f;
                    a[y * N + x] = dx * dx + dy * dy <= 0.8f ? 1f : 0f;
                }
            return new RM_SilMask(a);
        }

        private static float[] Blur(float[] src, float sigma)
        {
            int r = Math.Max(1, (int)Math.Ceiling(sigma * 2.5f));
            float[] k = new float[2 * r + 1];
            float sum = 0f;
            for (int i = -r; i <= r; i++) { k[i + r] = (float)Math.Exp(-i * i / (2f * sigma * sigma)); sum += k[i + r]; }
            float[] t = new float[N * N], o = new float[N * N];
            for (int pass = 0; pass < 2; pass++)
            {
                float[] from = pass == 0 ? src : t, to = pass == 0 ? t : o;
                for (int y = 0; y < N; y++)
                    for (int x = 0; x < N; x++)
                    {
                        float s = 0f;
                        for (int i = -r; i <= r; i++)
                        {
                            int p = (pass == 0 ? x : y) + i;
                            if (p >= 0 && p < N) s += k[i + r] * (pass == 0 ? from[y * N + p] : from[p * N + x]);
                        }
                        to[y * N + x] = s / sum;
                    }
            }
            return o;
        }

        /// <summary>The shape at (u, v) (0..1 of the picture), blurred by `soft` (a share of the picture's side). 0 outside.</summary>
        public float Sample(float u, float v, float soft)
        {
            int k = 0;
            while (k < 2 && soft > LevelBlur[k + 1]) k++;
            float t = RM_SunHeatMath.Clamp01((soft - LevelBlur[k]) / (LevelBlur[k + 1] - LevelBlur[k]));
            float a = Bilinear(levels[k], u, v);
            return t <= 0f ? a : a + (Bilinear(levels[k + 1], u, v) - a) * t;
        }

        private static float Bilinear(float[] m, float u, float v)
        {
            float x = u * N - 0.5f, y = v * N - 0.5f;
            int x0 = (int)Math.Floor(x), y0 = (int)Math.Floor(y);
            float fx = x - x0, fy = y - y0;
            float a = At(m, x0, y0), b = At(m, x0 + 1, y0), c = At(m, x0, y0 + 1), d = At(m, x0 + 1, y0 + 1);
            float lo = a + (b - a) * fx, hi = c + (d - c) * fx;
            return lo + (hi - lo) * fy;
        }

        private static float At(float[] m, int x, int y) => x < 0 || y < 0 || x >= N || y >= N ? 0f : m[y * N + x];
    }

    /// <summary>One shadow to lay down: the drawn picture's square, and its shear on the ground.</summary>
    public struct RM_SilCast
    {
        public RM_SilMask mask;
        public float quadX, quadZ, sizeX, sizeZ;   // the drawn picture: lower left corner and sides, world units
        public bool flip;
        public float kx, kz;                       // ground moved per cell of picture height above the foot
        public float flown;                        // cells the shadow has flown per cell of picture height
        public float depth;                        // darkness at the foot, 0..1
        public float tip;                          // share of that darkness at the top's shadow
        public int id;                             // who throws it (the owner array)
    }

    public static class RM_SilhouetteShade
    {
        /// <summary>A plant's true height over the height of its picture: the game looks down at about 63 degrees, and a
        /// standing thing is drawn cot(63) = 0.5 of its height.</summary>
        public const float HeightPerPicture = 2.0f;
        /// <summary>How far back over the ground a plant's picture leans, per cell of picture height.</summary>
        public const float DepthPerPicture = 0.3f;
        /// <summary>The edge's softness: at the foot, and gained per cell flown (cells).</summary>
        public const float SoftAtFoot = 0.09f, SoftPerCell = 0.045f;
        public const float TipShade = 0.65f;

        /// <summary>The shear of a standing thing's shadow. heightPerPicture x picture height is its true height; the throw
        /// of its top is capped at maxCells. cotE 0 (the sun overhead): the shape lies at the foot, leaning by depth alone.</summary>
        public static void Shear(float dirX, float dirZ, float cotE, float pictureHeight, float heightPerPicture,
            float depthPerPicture, float maxCells, out float kx, out float kz, out float flown)
        {
            float norm = (float)Math.Sqrt(dirX * dirX + dirZ * dirZ);
            kx = 0f; kz = depthPerPicture; flown = 0f;
            if (norm < 1e-4f || cotE <= 0f || heightPerPicture <= 0f || pictureHeight <= 0f) return;
            float s = heightPerPicture * cotE;
            if (s * pictureHeight > maxCells) s = maxCells / pictureHeight;
            flown = s;
            kx = dirX / norm * s;
            float z = dirZ / norm * s;
            kz = z >= 0f ? depthPerPicture + z : -(depthPerPicture - z);
        }

        /// <summary>The shade right under a cover (a tent's cloth, a skull's dome), laid flat: its body, without ropes and thin poles,
        /// from its feet to its top as drawn, and on the side away from the sun out to the edge of the ground it stands on. Never
        /// further toward the sun than the cover itself. The caller then moves it down-sun by quadX/Z.</summary>
        public static void FitCover(ref RM_SilCast c, float dirX, float dirZ, float minX, float minZ, float width, float height)
        {
            float feet = c.quadZ + c.mask.v0 * c.sizeZ;
            RM_SilMask m = c.mask.Body;
            float u0 = c.flip ? 1f - m.u1 : m.u0, u = Math.Max(0.1f, m.u1 - m.u0), v = Math.Max(0.1f, m.v1 - m.v0);
            float x0 = c.quadX + u0 * c.sizeX, x1 = x0 + u * c.sizeX, z0 = feet, z1 = c.quadZ + m.v1 * c.sizeZ;
            float norm = (float)Math.Sqrt(dirX * dirX + dirZ * dirZ);
            if (norm > 1e-4f)
            {
                x1 += Math.Max(0f, dirX / norm) * Math.Max(0f, minX + width - x1);
                x0 -= Math.Max(0f, -dirX / norm) * Math.Max(0f, x0 - minX);
                z1 += Math.Max(0f, dirZ / norm) * Math.Max(0f, minZ + height - z1);
                z0 -= Math.Max(0f, -dirZ / norm) * Math.Max(0f, z0 - minZ);
            }
            c.mask = m;
            c.sizeX = (x1 - x0) / u; c.sizeZ = (z1 - z0) / v;
            c.quadX = x0 - u0 * c.sizeX; c.quadZ = z0 - m.v0 * c.sizeZ;
            c.kx = 0f; c.kz = 1f; c.flown = 0f; c.tip = 1f;
        }

        /// <summary>Lays one shadow into the texel layer (row 0 = south, tpc texels a cell) by max; a cell whose centre texel
        /// it raised records c.id in owner. originX/Z: the world cell of texel (0, 0). Returns the texels raised.</summary>
        public static int Stamp(byte[] layer, int texW, int texH, int tpc, int originX, int originZ, RM_SilCast c, int[] owner)
        {
            if (c.mask == null || c.mask.empty || c.depth <= 0f || c.sizeX <= 0f || c.sizeZ <= 0f || Math.Abs(c.kz) < 1e-3f) return 0;
            float baseZ = c.quadZ + c.mask.v0 * c.sizeZ, V = (c.mask.v1 - c.mask.v0) * c.sizeZ;
            float pad = 0.15f + SoftPerCell * c.flown * V * 2f;
            float x0 = c.quadX + Math.Min(0f, c.kx * V) - pad, x1 = c.quadX + c.sizeX + Math.Max(0f, c.kx * V) + pad;
            float z0 = baseZ + Math.Min(0f, c.kz * V) - pad, z1 = baseZ + Math.Max(0f, c.kz * V) + pad;
            int tx0 = Math.Max(0, (int)Math.Floor((x0 - originX) * tpc)), tx1 = Math.Min(texW - 1, (int)Math.Ceiling((x1 - originX) * tpc));
            int tz0 = Math.Max(0, (int)Math.Floor((z0 - originZ) * tpc)), tz1 = Math.Min(texH - 1, (int)Math.Ceiling((z1 - originZ) * tpc));
            int raised = 0, half = tpc / 2, cellsW = texW / tpc;
            float inv = 1f / tpc, side = Math.Max(c.sizeX, c.sizeZ);
            for (int tz = tz0; tz <= tz1; tz++)
            {
                float h = (originZ + (tz + 0.5f) * inv - baseZ) / c.kz;      // picture height above the foot, cells
                if (h < -pad || h > V + pad) continue;
                float hc = h < 0f ? 0f : (h > V ? V : h), f = hc / V;
                float soft = (SoftAtFoot + SoftPerCell * hc * c.flown) / side;
                float dark = c.depth * (1f - (1f - c.tip) * f * (float)Math.Sqrt(f)) * 255f;
                float v = c.mask.v0 + h / c.sizeZ, left = c.quadX + c.kx * h;
                int row = tz * texW;
                for (int tx = tx0; tx <= tx1; tx++)
                {
                    float u = (originX + (tx + 0.5f) * inv - left) / c.sizeX;
                    if (u < -0.2f || u > 1.2f) continue;
                    byte b = (byte)(c.mask.Sample(c.flip ? 1f - u : u, v, soft) * dark + 0.5f);
                    if (b <= layer[row + tx]) continue;
                    layer[row + tx] = b;
                    raised++;
                    if (owner != null && tx % tpc == half && tz % tpc == half) owner[tz / tpc * cellsW + tx / tpc] = c.id;
                }
            }
            return raised;
        }

        /// <summary>A carried parasol's shadow: one ribbed oval that begins at the bearer's feet and runs down-sun over the next cell.
        /// Its length, its width, and how far its middle lies down-sun of the feet (cells).</summary>
        public const float ParasolLong = 2.3f, ParasolWide = 1.35f, ParasolLead = 0.6f;

        /// <summary>Its darkness (1 = the bearer's own cover) at `along` cells down-sun of the feet and `across` cells beside that line;
        /// tip = the share of the cover that reaches the next cell.</summary>
        public static float ParasolShadeAt(float along, float across, float tip)
        {
            float x = across / (ParasolWide * 0.5f), y = (along - ParasolLead) / (ParasolLong * 0.5f);
            float rib = 0.88f + 0.12f * (float)Math.Abs(Math.Cos(4.0 * Math.Atan2(y, x)));
            float edge = RM_SunHeatMath.CrownShadowAlpha((float)Math.Sqrt(x * x + y * y) / rib, 0.72f);
            float far = RM_SunHeatMath.Clamp01((along - 0.35f) / 0.65f);
            return edge * (1f - (1f - tip) * far);
        }

        /// <summary>True when world point (x, z) lies on a painted part of the picture (a slim margin of a tenth of a cell).</summary>
        public static bool PictureHit(RM_SilCast c, float x, float z)
        {
            if (c.mask == null || c.sizeX <= 0f || c.sizeZ <= 0f) return false;
            float u = (x - c.quadX) / c.sizeX, v = (z - c.quadZ) / c.sizeZ;
            if (u < -0.05f || u > 1.05f || v < -0.05f || v > 1.05f) return false;
            return c.mask.Sample(c.flip ? 1f - u : u, v, 0.1f / Math.Max(c.sizeX, c.sizeZ)) > 0.3f;
        }

        /// <summary>The summed darkness of one cell's texels.</summary>
        public static int CellSum(byte[] layer, int texW, int tpc, int x, int z)
        {
            int sum = 0;
            for (int dz = 0; dz < tpc; dz++)
                for (int dx = 0; dx < tpc; dx++) sum += layer[(z * tpc + dz) * texW + x * tpc + dx];
            return sum;
        }

        /// <summary>Each cell's shade: the mean darkness (0..1) of its texels, over what cells holds by max.</summary>
        public static void CellMeans(byte[] layer, int texW, int tpc, float[] cells, int width, int height)
        {
            float k = 1f / (255f * tpc * tpc);
            for (int z = 0; z < height; z++)
                for (int x = 0; x < width; x++)
                {
                    float s = CellSum(layer, texW, tpc, x, z) * k;
                    if (s > 0.02f && s > cells[z * width + x]) cells[z * width + x] = s;
                }
        }
    }
}
