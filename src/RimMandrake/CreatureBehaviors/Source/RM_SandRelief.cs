using System;
using System.Collections.Generic;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // ════════════════════════════════════════════════════════════════════
    // SAND_SWIMMING (Stillsand 0.2.0, concept/SAND_SWIMMING.md): "sand is relief, and the sun is fixed".
    //
    // Every sign of a swimmer is a HEIGHT (a swell, a bank of the V, a ring, a dome, a pit, a collar) that is lit
    // on its sun side and shaded on the far side, as the dunes are. A height shape is baked once into a small
    // RGBA picture with the map's sun direction (RM_MapComponent_ShadeGrid.SunShadowDirection); a shape that turns
    // with the animal is baked for 16 headings, so the lit side never turns with it. Drawing is one quad a sign:
    // no Thing, no mote, nothing saved.
    //
    //  RM_SandReliefBaker      the pictures (lazy, cached per sun direction)
    //  RM_MapComponent_SandRelief  the signs that outlive the moment that made them (banks, rings, domes, pits,
    //                          clods, grains): a plain list, drawn in MapComponentUpdate, dropped when old
    // ════════════════════════════════════════════════════════════════════
    public static class RM_SandReliefBaker
    {
        public const int Headings = 16;
        private const float PxPerCell = 28f;
        private const float LitGain = 2.2f, LitAlpha = 0.62f, ShadeAlpha = 0.36f, MarkAlpha = 0.24f;
        private static readonly Color Cream = new Color(0.945f, 0.905f, 0.800f);
        private static readonly Color ShadeTint = new Color(0.10f, 0.085f, 0.06f);

        /// <summary>The direction light travels on the ground (world x, z): the way shadows fall.</summary>
        public static Vector2 Light = new Vector2(-0.76f, 0.65f).normalized;
        private static int lightKey = int.MinValue;
        private static readonly Dictionary<string, Material> mats = new Dictionary<string, Material>();
        private static readonly List<Texture2D> owned = new List<Texture2D>();

        public static int BakedCount => mats.Count;

        /// <summary>The way the light travels over this map's ground (x east, y north), unit length: the way Direct
        /// Sun's shadows fall. A map with no fixed sun gets one usual line. Changes nothing.</summary>
        public static Vector2 LightOf(Map map)
        {
            RM_MapComponent_ShadeGrid grid = RM_MapComponent_ShadeGrid.For(map);
            Vector2 d = Vector2.zero;
            if (grid != null)
            {
                float asked = grid.SunElevationDegrees;     // the elevation getter resolves the sun; the direction alone does not
                d = grid.SunShadowDirection;
            }
            if (d.sqrMagnitude < 1e-4f) d = new Vector2(-0.76f, 0.65f);
            return d.normalized;
        }

        /// <summary>Takes the map's sun line. A new line (5 degree steps) drops every baked picture.</summary>
        public static void UseLightOf(Map map)
        {
            Vector2 d = LightOf(map);
            int key = Mathf.RoundToInt(Mathf.Atan2(d.x, d.y) * Mathf.Rad2Deg / 5f);
            if (key == lightKey) return;
            lightKey = key;
            float a = key * 5f * Mathf.Deg2Rad;
            Light = new Vector2(Mathf.Sin(a), Mathf.Cos(a));
            // Destroy is deferred to the end of the frame: quads already queued this frame still draw
            foreach (Texture2D t in owned) if (t != null) UnityEngine.Object.Destroy(t);
            foreach (Material m in mats.Values) if (m != null) UnityEngine.Object.Destroy(m);
            owned.Clear();
            mats.Clear();
        }

        public static Vector2 Forward(float headingDeg)
        {
            float a = headingDeg * Mathf.Deg2Rad;
            return new Vector2(Mathf.Sin(a), Mathf.Cos(a));
        }

        public static int HeadingIndex(float headingDeg, int steps = Headings, float period = 360f)
        {
            float a = ((headingDeg % period) + period) % period;
            return Mathf.RoundToInt(a / (period / steps)) % steps;
        }

        // ── height shapes (cells) ──
        private static float Bump(float x, float z, Vector2 f, float a, float aBack, float b, float h, float power)
        {
            float u = x * f.x + z * f.y, v = -x * f.y + z * f.x;
            float aa = u > 0f ? a : aBack;
            float q = u * u / (aa * aa) + v * v / (b * b);
            if (power != 1f) q = Mathf.Pow(q, power);
            return q > 12f ? 0f : h * Mathf.Exp(-q);
        }

        private static readonly int[] LumpK = { 2, 3, 5, 8, 13 };
        private static readonly float[] LumpW = { .30f, .28f, .22f, .12f, .08f };
        private static readonly float[] LumpS = { 0.6f, -1.0f, 1.7f, -2.3f, 3.1f };
        private static readonly Dictionary<int, float[]> lumpPhases = new Dictionary<int, float[]>();

        private static float Lumps(float theta, int seed, float phase, bool second)
        {
            // an uneven ring: never a cog wheel
            float n = 0f;
            if (!lumpPhases.TryGetValue(seed, out float[] ph))
            {
                System.Random rr = new System.Random(seed);
                ph = new float[LumpK.Length * 2];
                for (int i = 0; i < ph.Length; i++) ph[i] = (float)(rr.NextDouble() * 6.283);
                lumpPhases[seed] = ph;
            }
            for (int i = 0; i < LumpK.Length; i++)
            {
                float p1 = ph[2 * i], p2 = ph[2 * i + 1];
                n += LumpW[i] * Mathf.Cos(LumpK[i] * theta + (second ? p2 - phase * LumpS[i] * 0.5f : p1 + phase * LumpS[i]));
            }
            return n;
        }

        private static float Ring(float x, float z, float R, float w, float h, int lumps = 0, float phase = 0f, float lumpAmp = 0.5f,
            float arcAt = 0f, float arcHalf = 0f)
        {
            float r = Mathf.Sqrt(x * x + z * z);
            float g;
            if (lumps > 0)
            {
                float th = Mathf.Atan2(z, x);
                float n1 = Lumps(th, lumps, phase, false), n2 = Lumps(th, lumps, phase, true);
                float d = (r - R * (1f + 0.16f * n2)) / w;
                g = h * Mathf.Exp(-d * d) * Mathf.Clamp(1f + lumpAmp * 1.6f * n1, 0.05f, 2.2f);
            }
            else
            {
                float d = (r - R) / w;
                g = d * d > 12f ? 0f : h * Mathf.Exp(-d * d);
            }
            if (arcHalf > 0f && g != 0f)
            {
                float da = Mathf.DeltaAngle(arcAt * Mathf.Rad2Deg, Mathf.Atan2(z, x) * Mathf.Rad2Deg) * Mathf.Deg2Rad / arcHalf;
                g *= Mathf.Exp(-da * da);
            }
            return g;
        }

        /// <summary>Bakes a height shape (cells, over a square of span cells) into its lit and shaded picture.
        /// mark: fresh, darker sand (0..1). castShadow: a tall shape throws a short shadow.</summary>
        private static Material Bake(string key, float span, Func<float, float, float> height, Func<float, float, float> mark = null,
            bool castShadow = false, Func<float, float, float> dark = null)
        {
            int n = Mathf.Clamp(Mathf.NextPowerOfTwo(Mathf.CeilToInt(span * PxPerCell)), 32, 256);
            float cell = span / n;                                   // cells to a pixel
            float[,] H = new float[n + 2, n + 2];
            for (int j = 0; j < n + 2; j++)
            {
                for (int i = 0; i < n + 2; i++)
                {
                    H[i, j] = height((i - 0.5f) * cell - span * 0.5f, (j - 0.5f) * cell - span * 0.5f);
                }
            }
            Color32[] px = new Color32[n * n];
            Vector2 L = Light;
            float castStep = 0.29f;                                  // cells: how far a cast shadow is looked for
            for (int j = 0; j < n; j++)
            {
                for (int i = 0; i < n; i++)
                {
                    float gx = (H[i + 2, j + 1] - H[i, j + 1]) / (2f * cell);
                    float gz = (H[i + 1, j + 2] - H[i + 1, j]) / (2f * cell);
                    float d = gx * L.x + gz * L.y;
                    float lit = Mathf.Clamp01(d * LitGain);
                    float shade = Mathf.Clamp01(-d * LitGain);
                    float x = (i + 0.5f) * cell - span * 0.5f, z = (j + 0.5f) * cell - span * 0.5f;
                    if (castShadow)
                    {
                        float up = height(x - L.x * castStep, z - L.y * castStep);
                        shade = Mathf.Clamp01(shade + Mathf.Clamp((up - H[i + 1, j + 1] - 0.09f) * 5.3f, 0f, 0.8f));
                    }
                    float m = mark == null ? 0f : Mathf.Clamp01(mark(x, z));
                    float k = dark == null ? 0f : Mathf.Clamp01(dark(x, z));
                    // over ground G:  G * (1 - shade') * (1 - lit') + Cream * lit'
                    float keepG = (1f - ShadeAlpha * shade) * (1f - MarkAlpha * m) * (1f - k) * (1f - LitAlpha * lit);
                    float a = 1f - keepG;
                    // soft edge of the square: nothing may end in a visible line
                    float ex = Mathf.Min(i, n - 1 - i), ez = Mathf.Min(j, n - 1 - j);
                    float edge = Mathf.Clamp01(Mathf.Min(ex, ez) / 3f);
                    Color c = a > 0.002f ? (Cream * (LitAlpha * lit) + ShadeTint * (a - LitAlpha * lit)) / a : Cream;
                    c.a = a * edge;
                    px[j * n + i] = c;
                }
            }
            Texture2D tex = new Texture2D(n, n, TextureFormat.RGBA32, true);
            tex.name = "RM_SandRelief_" + key;
            tex.wrapMode = TextureWrapMode.Clamp;
            tex.filterMode = FilterMode.Bilinear;
            tex.SetPixels32(px);
            tex.Apply(true, true);
            owned.Add(tex);
            Material mat = new Material(ShaderDatabase.Transparent) { name = "RM_SandRelief_" + key, mainTexture = tex, color = Color.white };
            mats[key] = mat;
            return mat;
        }

        // ── the pictures ──

        /// <summary>The swell over a back L long and W wide, heading index k. Drawn over a square of SwellSpan cells.</summary>
        public static float SwellSpan(float L, float W) { return Mathf.Max(1.9f * L, 2.4f * W) + 0.4f; }

        public static Material Swell(float L, float W, int k)
        {
            string key = "swell" + L.ToString("F2") + "x" + W.ToString("F2") + "_" + k;
            if (mats.TryGetValue(key, out Material m)) return m;
            Vector2 f = Forward(k * 360f / Headings);
            float h = 0.15f * W, span = SwellSpan(L, W);
            float R = W * 0.80f, bx = f.x * (L * 0.33f - R), bz = f.y * (L * 0.33f - R);
            float fa = Mathf.Atan2(f.y, f.x);
            return Bake(key, span, (x, z) =>
                Bump(x - f.x * L * 0.05f, z - f.y * L * 0.05f, f, L * 0.30f, L * 0.55f, W * 0.50f, h, 1.35f)
                + Ring(x - bx, z - bz, R, Mathf.Max(0.09f, W * 0.10f), h * 0.5f, 0, 0f, 0.5f, fa, 0.8f));
        }

        /// <summary>One bank of the V: a low ridge 0.9 long, drawn over BankSpan cells at size 1. k: 16 steps of 180 degrees.</summary>
        public const float BankSpan = 2.4f;

        public static Material Bank(int k)
        {
            string key = "bank" + k;
            if (mats.TryGetValue(key, out Material m)) return m;
            Vector2 f = Forward(k * 180f / Headings);
            return Bake(key, BankSpan, (x, z) => Bump(x, z, f, 0.46f, 0.46f, 0.14f, 0.10f, 1f));
        }

        /// <summary>A ring of radius 1; thin 0, middle 1, thick 2 (the ring's width against its radius). Span RingSpan.</summary>
        public const float RingSpan = 3.2f;
        private static readonly float[] RingW = { 0.045f, 0.10f, 0.22f };

        public static Material RingMat(int thick)
        {
            thick = Mathf.Clamp(thick, 0, 2);
            string key = "ring" + thick;
            if (mats.TryGetValue(key, out Material m)) return m;
            float w = RingW[thick];
            return Bake(key, RingSpan, (x, z) => Ring(x, z, 1f, w, w * 0.42f));
        }

        public static int RingThickFor(float radiusCells)
        {
            // a ring's bank stays about a tenth of a cell wide while the ring grows
            float ratio = 0.12f / Mathf.Max(0.2f, radiusCells);
            return ratio > 0.15f ? 2 : ratio > 0.065f ? 1 : 0;
        }

        /// <summary>The dome before a breach, radius 1 (span DomeSpan); cracked: dark splits across it.</summary>
        public const float DomeSpan = 3.4f;

        public static Material Dome(bool cracked)
        {
            string key = cracked ? "domeC" : "dome";
            if (mats.TryGetValue(key, out Material m)) return m;
            Func<float, float, float> cracks = null;
            if (cracked)
            {
                System.Random rr = new System.Random(11);
                List<Vector3> segs = new List<Vector3>();
                for (int i = 0; i < 7; i++)
                {
                    float a = i * 6.283f / 7f + (float)(rr.NextDouble() - 0.5) * 0.6f;
                    float px = 0f, pz = 0f;
                    for (int s = 0; s < 22; s++)
                    {
                        a += (float)(rr.NextDouble() - 0.5) * 0.5f;
                        px += Mathf.Cos(a) * 0.045f;
                        pz += Mathf.Sin(a) * 0.045f;
                        segs.Add(new Vector3(px, pz, 0f));
                    }
                }
                cracks = (x, z) =>
                {
                    float best = 1f;
                    for (int i = 0; i < segs.Count; i++)
                    {
                        float dx = x - segs[i].x, dz = z - segs[i].y;
                        float d2 = dx * dx + dz * dz;
                        if (d2 < best) best = d2;
                    }
                    return best < 0.0016f ? 0.5f : best < 0.0036f ? 0.22f : 0f;
                };
            }
            Vector2 f = new Vector2(0f, 1f);
            return Bake(key, DomeSpan, (x, z) => Bump(x, z, f, 1f, 1f, 1f, 0.5f, 2.2f), null, true, cracks);
        }

        /// <summary>The hole a body left, radius 1 (span PitSpan): a dune turned inside out with a slumped rim.</summary>
        public const float PitSpan = 3.4f;

        public static Material Pit(int variant)
        {
            variant &= 1;
            string key = "pit" + variant;
            if (mats.TryGetValue(key, out Material m)) return m;
            Vector2 f = Forward(variant == 0 ? 30f : 110f);
            int seed = 5 + variant * 3;
            return Bake(key, PitSpan,
                (x, z) => Bump(x, z, f, 1.1f, 1.1f, 0.9f, -0.30f, 1.3f) + Ring(x, z, 1.1f, 0.30f, 0.05f, seed, 1f + variant, 0.9f),
                (x, z) => Bump(x, z, f, 1.0f, 1.0f, 0.9f, 0.8f, 1f));
        }

        /// <summary>The churning collar round a standing body, radius 1 (span CollarSpan), frame 0..CollarFrames-1.</summary>
        public const float CollarSpan = 3.2f;
        public const int CollarFrames = 6;

        public static Material Collar(int frame)
        {
            frame = ((frame % CollarFrames) + CollarFrames) % CollarFrames;
            string key = "collar" + frame;
            if (mats.TryGetValue(key, out Material m)) return m;
            float phase = frame * 6.283f / CollarFrames;
            Vector2 f = new Vector2(0f, 1f);
            return Bake(key, CollarSpan,
                (x, z) => Ring(x, z, 1f, 0.24f, 0.17f, 7, phase, 0.55f) + Ring(x, z, 0.72f, 0.19f, -0.077f, 5, -phase * 1.3f, 0.5f),
                (x, z) => Bump(x, z, f, 1.05f, 1.05f, 1.05f, 0.62f, 1.6f));
        }

        // ── flat pictures (not relief) ──

        /// <summary>The heap of sand against the near side of a standing body: it hides what is under the sand.
        /// The picture spans 2 by 2; the hole's near rim is the arc z = -0.32 * sqrt(1 - x²): all below it is sand.</summary>
        public static Material Heap()
        {
            const string key = "heap";
            if (mats.TryGetValue(key, out Material m)) return m;
            int n = 128;
            Color32[] px = new Color32[n * n];
            System.Random rr = new System.Random(3);
            float[] lump = new float[n];
            float v = 0f;
            for (int i = 0; i < n; i++) { v = v * 0.86f + (float)(rr.NextDouble() - 0.5) * 0.035f; lump[i] = v; }
            for (int j = 0; j < n; j++)
            {
                for (int i = 0; i < n; i++)
                {
                    float x = (i + 0.5f) / n * 2f - 1f, z = (j + 0.5f) / n * 2f - 1f;
                    float ax = Mathf.Abs(x);
                    float rim = -0.32f * Mathf.Sqrt(Mathf.Max(0f, 1f - x * x)) + lump[i];
                    float below = (rim - z) / 0.035f;                         // > 0 under the rim line
                    float a = Mathf.Clamp01(below);
                    a *= Mathf.Clamp01((1f - ax) / 0.22f);                      // the sides fade into the ground
                    a *= Mathf.Clamp01((z + 1f) / 0.30f);                       // so does the foot
                    float top = Mathf.Clamp01(1f - below / 5f);                  // the lit lip of the heap
                    float grain = (float)(rr.NextDouble() - 0.5) * 0.05f;
                    float c = 0.93f + 0.09f * top + grain;
                    px[j * n + i] = new Color(c, c, c, a);
                }
            }
            Texture2D tex = new Texture2D(n, n, TextureFormat.RGBA32, true);
            tex.name = "RM_SandRelief_heap";
            tex.wrapMode = TextureWrapMode.Clamp;
            tex.SetPixels32(px);
            tex.Apply(true, true);
            owned.Add(tex);
            Material mat = new Material(ShaderDatabase.Transparent) { name = "RM_SandRelief_" + key, mainTexture = tex, color = Color.white };
            mats[key] = mat;
            return mat;
        }

        /// <summary>A soft speck: a clod, a grain, or the shadow of one (tinted when drawn).</summary>
        public static Material Speck()
        {
            const string key = "speck";
            if (mats.TryGetValue(key, out Material m)) return m;
            int n = 16;
            Color32[] px = new Color32[n * n];
            for (int j = 0; j < n; j++)
            {
                for (int i = 0; i < n; i++)
                {
                    float x = (i + 0.5f) / n * 2f - 1f, z = (j + 0.5f) / n * 2f - 1f;
                    float d = Mathf.Max(Mathf.Abs(x), Mathf.Abs(z)) * 0.55f + Mathf.Sqrt(x * x + z * z) * 0.45f;
                    px[j * n + i] = new Color(1f, 1f, 1f, Mathf.Clamp01((0.82f - d) / 0.25f));
                }
            }
            Texture2D tex = new Texture2D(n, n, TextureFormat.RGBA32, false);
            tex.name = "RM_SandRelief_speck";
            tex.SetPixels32(px);
            tex.Apply(false, true);
            owned.Add(tex);
            Material mat = new Material(ShaderDatabase.Transparent) { name = "RM_SandRelief_" + key, mainTexture = tex, color = Color.white };
            mats[key] = mat;
            return mat;
        }
    }

    public enum RM_ReliefKind : byte { Bank, Ring, Dome, Pit, Clod, Grain }

    public struct RM_ReliefStamp
    {
        public RM_ReliefKind kind;
        public Vector3 pos;      // ground position
        public Vector2 vel;      // cells a tick
        public int born, life;
        public float size, size2;
        public float alpha;
        public int tex;
        public float hop;
    }

    /// <summary>The signs on the sand that outlive the moment that made them. Nothing here is saved: the longest lives
    /// about three seconds.</summary>
    [StaticConstructorOnStartup]
    public class RM_MapComponent_SandRelief : MapComponent
    {
        public const int MaxStamps = 500;
        private readonly List<RM_ReliefStamp> stamps = new List<RM_ReliefStamp>(128);
        private static readonly MaterialPropertyBlock block = new MaterialPropertyBlock();
        public static int drawnLastFrame;
        public static int addedTotal;

        public RM_MapComponent_SandRelief(Map map) : base(map) { RM_CompSandSwim.PruneOwnDraw(); }

        public static RM_MapComponent_SandRelief For(Map map) { return map?.GetComponent<RM_MapComponent_SandRelief>(); }

        public int Count => stamps.Count;

        private static readonly Color ClodColor = new Color(0.62f, 0.55f, 0.43f, 1f);
        private static readonly Color GrainColor = new Color(0.93f, 0.89f, 0.78f, 0.95f);
        private static readonly Color SpeckShadow = new Color(0.10f, 0.08f, 0.06f, 0.40f);

        private void Add(RM_ReliefStamp s)
        {
            if (stamps.Count >= MaxStamps) stamps.RemoveAt(0);
            s.born = Find.TickManager.TicksGame;
            stamps.Add(s);
            addedTotal++;
        }

        /// <summary>One bank of the V, shed beside the body: it stands where it fell, slides out a little and sinks.</summary>
        public void Bank(Vector3 at, float ridgeHeadingDeg, Vector2 outward, float size, int life, float alpha = 1f)
        {
            Add(new RM_ReliefStamp { kind = RM_ReliefKind.Bank, pos = at, vel = outward, life = life, size = size, alpha = alpha,
                tex = RM_SandReliefBaker.HeadingIndex(ridgeHeadingDeg, RM_SandReliefBaker.Headings, 180f) });
        }

        /// <summary>A ring that runs out from r0 to r1 cells and fades.</summary>
        public void Ring(Vector3 at, float r0, float r1, int life, float alpha = 1f)
        {
            Add(new RM_ReliefStamp { kind = RM_ReliefKind.Ring, pos = at, life = life, size = r0, size2 = r1, alpha = alpha });
        }

        /// <summary>The sand domes over life ticks, to radius cells, and cracks.</summary>
        public void Dome(Vector3 at, float radius, int life)
        {
            Add(new RM_ReliefStamp { kind = RM_ReliefKind.Dome, pos = at, life = Mathf.Max(2, life), size = radius, alpha = 1f });
        }

        /// <summary>The hole a body left: it fills from its rim over life ticks.</summary>
        public void Pit(Vector3 at, float radius, int life)
        {
            Add(new RM_ReliefStamp { kind = RM_ReliefKind.Pit, pos = at, life = Mathf.Max(2, life), size = radius, alpha = 1f,
                tex = Rand.Bool ? 1 : 0 });
        }

        /// <summary>Clods thrown out in a ring: they lift and fall straight back. Sand does not splash.</summary>
        public void Clods(Vector3 at, float radius, int count, float power = 1f)
        {
            float a0 = Rand.Range(0f, 360f);
            for (int i = 0; i < count; i++)
            {
                float a = (a0 + i * 360f / Mathf.Max(1, count) + Rand.Range(-12f, 12f)) * Mathf.Deg2Rad;
                float sp = Rand.Range(0.038f, 0.071f) * power;
                Vector2 dir = new Vector2(Mathf.Cos(a), Mathf.Sin(a));
                Add(new RM_ReliefStamp { kind = RM_ReliefKind.Clod, pos = at + new Vector3(dir.x, 0f, dir.y) * radius * 0.5f,
                    vel = dir * sp, life = Rand.RangeInclusive(26, 40), size = Rand.Range(0.085f, 0.14f),
                    hop = Rand.Range(0.38f, 0.83f) * power, alpha = 1f });
            }
        }

        /// <summary>One grain that jumps: all a deep swimmer gives away.</summary>
        public void Grain(Vector3 at)
        {
            Add(new RM_ReliefStamp { kind = RM_ReliefKind.Grain, pos = at, vel = new Vector2(Rand.Range(-0.006f, 0.006f), Rand.Range(-0.006f, 0.006f)),
                life = Rand.RangeInclusive(9, 14), size = 0.075f, hop = Rand.Range(0.085f, 0.19f), alpha = 1f });
        }

        public override void MapComponentTick()
        {
            if (stamps.Count == 0 || Find.TickManager.TicksGame % 20 != 0) return;
            int now = Find.TickManager.TicksGame;
            stamps.RemoveAll(s => now - s.born >= s.life);
        }

        public override void MapComponentUpdate()
        {
            if (map == Find.CurrentMap) RM_SandSwimClock.Refresh();
            if (stamps.Count == 0 || map != Find.CurrentMap) return;
            RM_SandReliefBaker.UseLightOf(map);
            CellRect view = Find.CameraDriver.CurrentViewRect.ExpandedBy(4);
            int now = Find.TickManager.TicksGame;
            float ground = AltitudeLayer.Filth.AltitudeFor() + 0.02f;
            float air = AltitudeLayer.Projectile.AltitudeFor();
            Vector2 L = RM_SandReliefBaker.Light;
            int drawn = 0;
            for (int i = 0; i < stamps.Count; i++)
            {
                RM_ReliefStamp s = stamps[i];
                int age = now - s.born;
                if (age >= s.life || age < 0) continue;
                if (s.pos.x < view.minX || s.pos.x > view.maxX || s.pos.z < view.minZ || s.pos.z > view.maxZ) continue;
                float f = age / (float)s.life;
                Vector3 p = s.pos;
                switch (s.kind)
                {
                    case RM_ReliefKind.Bank:
                    {
                        float slide = (1f - Mathf.Pow(0.982f, age)) / 0.018f;
                        p.x += s.vel.x * slide; p.z += s.vel.y * slide;
                        float k = Mathf.Pow(1f - f, 1.3f) * Mathf.Min(1f, age / 4f);
                        Quad(RM_SandReliefBaker.Bank(s.tex), p, ground + 0.004f, s.size * (1f + 0.8f * f) * RM_SandReliefBaker.BankSpan, k * s.alpha);
                        break;
                    }
                    case RM_ReliefKind.Ring:
                    {
                        float R = s.size + (s.size2 - s.size) * f;
                        float k = Mathf.Pow(1f - f, 1.2f) * Mathf.Min(1f, age / 3f);
                        Quad(RM_SandReliefBaker.RingMat(RM_SandReliefBaker.RingThickFor(R)), p, ground + 0.002f, R * RM_SandReliefBaker.RingSpan, k * s.alpha);
                        break;
                    }
                    case RM_ReliefKind.Dome:
                    {
                        float size = s.size * (0.55f + 0.45f * f) * RM_SandReliefBaker.DomeSpan;
                        Quad(RM_SandReliefBaker.Dome(false), p, ground + 0.008f, size, Mathf.Min(1f, f * 1.6f + 0.15f));
                        if (f > 0.4f) Quad(RM_SandReliefBaker.Dome(true), p, ground + 0.009f, size, (f - 0.4f) / 0.6f);
                        break;
                    }
                    case RM_ReliefKind.Pit:
                    {
                        float k = 1f - f;
                        Quad(RM_SandReliefBaker.Pit(s.tex), p, ground + 0.006f, s.size * (0.45f + 0.55f * k) * RM_SandReliefBaker.PitSpan, Mathf.Pow(k, 0.8f));
                        break;
                    }
                    case RM_ReliefKind.Clod:
                    case RM_ReliefKind.Grain:
                    {
                        p.x += s.vel.x * age; p.z += s.vel.y * age;
                        float z = s.hop * 4f * f * (1f - f);
                        Material speck = RM_SandReliefBaker.Speck();
                        Quad(speck, new Vector3(p.x + L.x * z * 1.3f, 0f, p.z + L.y * z * 1.3f), ground + 0.012f, s.size, 1f, SpeckShadow);
                        Quad(speck, new Vector3(p.x, 0f, p.z + z), air, s.size, 1f, s.kind == RM_ReliefKind.Clod ? ClodColor : GrainColor);
                        break;
                    }
                }
                drawn++;
            }
            drawnLastFrame = drawn;
        }

        /// <summary>One quad on the ground, size cells square, centred at p.</summary>
        public static void Quad(Material mat, Vector3 p, float altitude, float size, float alpha, Color? tint = null, float angle = 0f, float sizeZ = -1f)
        {
            if (mat == null || alpha <= 0.004f || size <= 0f) return;
            Color c = tint ?? Color.white;
            c.a *= Mathf.Clamp01(alpha);
            block.SetColor(ShaderPropertyIDs.Color, c);
            p.y = altitude;
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(p, angle == 0f ? Quaternion.identity : Quaternion.AngleAxis(angle, Vector3.up),
                new Vector3(size, 1f, sizeZ < 0f ? size : sizeZ)), mat, 0, null, 0, block);
        }

        /// <summary>The collar of churned sand round a body that stands in the sand (drawn each frame by its owner).</summary>
        public static void DrawCollar(Vector3 at, float radius, int tick, float alpha)
        {
            float ground = AltitudeLayer.Filth.AltitudeFor() + 0.02f;
            int frame = tick / 5;
            float blend = (tick % 5) / 5f;
            Quad(RM_SandReliefBaker.Collar(frame), at, ground + 0.010f, radius * RM_SandReliefBaker.CollarSpan, alpha * (1f - blend * 0.6f));
            Quad(RM_SandReliefBaker.Collar(frame + 1), at, ground + 0.011f, radius * RM_SandReliefBaker.CollarSpan, alpha * blend * 0.6f);
        }

        /// <summary>The heap against the near side of a standing body, drawn over the body: it hides the part under the sand.
        /// at: the centre of the hole; halfWidth: half the hole's width in cells.</summary>
        public static void DrawHeap(Vector3 at, float halfWidth, float bodyAltitude, Color sand, float alpha)
        {
            Quad(RM_SandReliefBaker.Heap(), at, bodyAltitude + 0.03f, halfWidth * 2f, alpha, sand);
        }
    }

    /// <summary>Bridge reads for the live checks.</summary>
    public static class RM_SandReliefProbe
    {
        public static string State(string _)
        {
            Map map = Find.CurrentMap;
            RM_MapComponent_SandRelief r = RM_MapComponent_SandRelief.For(map);
            return "stamps=" + (r?.Count ?? -1) + " drawnLastFrame=" + RM_MapComponent_SandRelief.drawnLastFrame + " addedTotal="
                + RM_MapComponent_SandRelief.addedTotal + " baked=" + RM_SandReliefBaker.BakedCount + " light=" + RM_SandReliefBaker.Light.ToString("F2");
        }
    }
}
