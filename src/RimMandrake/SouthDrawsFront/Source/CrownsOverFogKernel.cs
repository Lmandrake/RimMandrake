using System;
using System.Collections.Generic;

namespace RimMandrake.SouthDrawsFront
{
    // The pure half of CrownsOverFog.cs: no game types, so the scenario test compiles and runs it as it ships.
    public static class CrownsOverFogKernel
    {
        // The mask lies a hair under AltitudeLayer.FogOfWar and its shader lifts it a hair above. The engine draws one render
        // queue from far to near by where a mesh LIES (TransparentDepthOrder), and hides by where its vertices END UP: so the
        // mask is drawn after every dark layer of another mod (the Abyss's murk is a copy of the fog's own material, in the
        // fog's own queue) and before the fog, and still hides the fog. Both steps are a fraction of the 0.366 between layers.
        public const float MaskUnderFog = 0.02f;
        public const float MaskLift = 0.06f;
        // How far over its plant the light correction lies: the least that keeps it clear of the plant's own picture. The next
        // plant of the row may lie as close; where it covers this one, both ask for the same correction (CrownsOverFog.Spread), and it is laid once.
        public const float RelightLift = SouthDrawsFrontKernel.MinGap;
        // A roofed cell keeps this much of the sky off (SectionLayer_LightingOverlay.RoofedAreaMinSkyCover).
        public const byte RoofSkyCover = 100;

        // What is left of a lamp's light one cell further on. The game's own falls by a sixth to a third a cell at the middle of its
        // reach (ComputeGlowGridsJob).
        public const float LampFade = 0.8f;

        /// <summary>One channel of a lamp's light a cell further on than n places whose sum is given.</summary>
        public static byte LampOn(int sum, int n) => (byte)(sum * LampFade / n + 0.5f);

        public struct Pt
        {
            public float x, z;
            public Pt(float x, float z) { this.x = x; this.z = z; }
        }

        /// <summary>Does the fog's picture reach this quarter of a cell? hx, hz count half cells. The game's fog fills a fogged cell
        /// and fades out from its border to the middle of each neighbour (SectionLayer_FogOfWar: nine vertices a cell).</summary>
        public static bool FogReaches(Func<int, int, bool> fogged, int hx, int hz)
        {
            int cx = hx >> 1, cz = hz >> 1, sx = (hx & 1) == 0 ? -1 : 1, sz = (hz & 1) == 0 ? -1 : 1;
            return fogged(cx, cz) || fogged(cx + sx, cz) || fogged(cx, cz + sz) || fogged(cx + sx, cz + sz);
        }

        /// <summary>Keep the part of a convex polygon where a*x + b*z + c >= 0.</summary>
        public static void Clip(List<Pt> poly, float a, float b, float c, List<Pt> into)
        {
            into.Clear();
            for (int i = 0; i < poly.Count; i++)
            {
                Pt p = poly[i], q = poly[(i + 1) % poly.Count];
                float dp = a * p.x + b * p.z + c, dq = a * q.x + b * q.z + c;
                if (dp >= 0f)
                    into.Add(p);
                if ((dp > 0f && dq < 0f) || (dp < 0f && dq > 0f))
                {
                    float t = dp / (dp - dq);
                    into.Add(new Pt(p.x + (q.x - p.x) * t, p.z + (q.z - p.z) * t));
                }
            }
        }

        // The wind's sway in 1.7/Shaders/RM_PlantSway.glsl, which has the same three numbers (the selftest compares them). SwayAmp is
        // the furthest, in cells, that the wind moves a corner.
        public const float SwayFreq = 0.15f, SwayAmp = 0.1f, SwayWave = 4f;

        /// <summary>One axis of a picture part the wind moves: where a point (x, z) of the quad's triangle ends up is
        /// a*x + b*z + c. The arguments are what each corner is moved by on that axis, its wind included; along: 0 for x, 1 for z.</summary>
        public static void Moved(float x0, float x1, float z0, float z1, bool overDiagonal, float bl, float tl, float tr, float br, int along,
            out float a, out float b, out float c)
        {
            float At(float u, float v)
            {
                CornerWeights(u, v, overDiagonal, out float wbl, out float wtl, out float wtr, out float wbr);
                return wbl * bl + wtl * tl + wtr * tr + wbr * br;
            }
            float still = At(0f, 0f);
            a = (At(1f, 0f) - still) / (x1 - x0);
            b = (At(0f, 1f) - still) / (z1 - z0);
            c = still - a * x0 - b * z0;
            if (along == 0) a += 1f; else b += 1f;
        }

        /// <summary>How much each corner of a printed quad weighs at (u, v) of it, in the triangle that the printer made there:
        /// bottom left, top left, top right over the diagonal; bottom left, top right, bottom right under it. The wind moves the
        /// quad's corners and the graphics card spreads that over these two triangles, so a part of the quad stays on its plant
        /// only when it is moved by the same weights.</summary>
        public static void CornerWeights(float u, float v, bool overDiagonal, out float bl, out float tl, out float tr, out float br)
        {
            if (overDiagonal) { bl = 1f - v; tl = v - u; tr = u; br = 0f; }
            else { bl = 1f - u; tl = 0f; tr = v; br = u - v; }
        }

        /// <summary>The light at a point of a cell as the game's light mesh spreads it: four triangles round the cell's middle.
        /// fx, fz are 0..1 in the cell. Weights of the corners (south-west, north-west, north-east, south-east) and the middle.</summary>
        public static void LightWeights(float fx, float fz, out float sw, out float nw, out float ne, out float se, out float mid)
        {
            float dx = fx - 0.5f, dz = fz - 0.5f, ax = Math.Abs(dx), az = Math.Abs(dz), far = 2f * Math.Max(ax, az);
            sw = nw = ne = se = 0f;
            mid = 1f - far;
            if (far <= 0f) return;
            float along = ax >= az ? dz : dx;          // position along the side the point looks at, -far/2 .. far/2
            float second = far * 0.5f + along;         // weight of that side's north or east corner
            float first = far - second;
            if (ax >= az)
            {
                if (dx < 0f) { sw = first; nw = second; } else { se = first; ne = second; }
            }
            else
            {
                if (dz < 0f) { sw = first; se = second; } else { nw = first; ne = second; }
            }
        }

        /// <summary>LightOverlay.frag.glsl: what a light vertex multiplies the picture by, one channel at a time is not enough
        /// because the shader clamps by the largest. Mirrors the shader of RM_PlantRelight; the scenario test reads both.</summary>
        public static void Light(float skyR, float skyG, float skyB, float r, float g, float b, float a, out float lr, out float lg, out float lb)
        {
            float k = 1f - a, sr = skyR * k, sb = skyB * k;
            lr = sr + r; lg = skyG * k + g; lb = sb + b;
            float max = 1.5f - 0.5f * Math.Min(sr, sb);
            if (lr > max) { float f = max / lr; lr *= f; lg *= f; lb *= f; }
            if (lg > max) { float f = max / lg; lr *= f; lg *= f; lb *= f; }
            if (lb > max) { float f = max / lb; lr *= f; lg *= f; lb *= f; }
        }
    }
}
