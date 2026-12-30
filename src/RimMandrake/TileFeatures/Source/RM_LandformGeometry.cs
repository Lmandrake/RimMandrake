using System;
using System.Collections.Generic;

namespace RimMandrake.TileFeatures
{
    // VEE_LANDFORMS_BUILD_CRATERS_AND_COMPANY: the pure geometry shared by the landform workers (craters, ridges, canyons,
    // spires, sinkholes, tides). No Verse or Unity type appears here, so SelfTest/ compiles this file alone and checks it
    // with plain numbers; the workers in RM_LandformWorkers.cs only turn these answers into elevation and terrain.
    public enum RM_CraterZone { Outside, Rim, Basin, Pool, Dome }

    public struct RM_Disc
    {
        public int x, z, r;
        public RM_Disc(int x, int z, int r) { this.x = x; this.z = z; this.r = r; }
    }

    public struct RM_Box
    {
        public int x, z, w, h;
        public RM_Box(int x, int z, int w, int h) { this.x = x; this.z = z; this.w = w; this.h = h; }
        public int CenterX => x + w / 2;
        public int CenterZ => z + h / 2;
        public bool Contains(int px, int pz) => px >= x && pz >= z && px < x + w && pz < z + h;
        /// <summary>Cells from P to the box: 0 inside.</summary>
        public float Distance(float px, float pz)
        {
            float dx = Math.Max(0f, Math.Max(x - px, px - (x + w - 1))), dz = Math.Max(0f, Math.Max(z - pz, pz - (z + h - 1)));
            return (float)Math.Sqrt(dx * dx + dz * dz);
        }
    }

    /// <summary>What the land of a lone island holds: ground for the ship, and beside it ground for the marked place of the tile.
    /// The anchor lies in the water beyond the marked place: a harbor looks for its house and its dock from there.</summary>
    public struct RM_IslandPlan
    {
        public int sizeX, sizeZ, anchorX, anchorZ;
        public RM_Box landing, place;
    }

    public static class RM_LandformGeometry
    {
        public const float TwoPi = (float)(Math.PI * 2.0);

        /// <summary>Radius of a wobbly circle at <paramref name="angle"/>: baseR * (1 + sum amp[k] sin((k+2) angle + phase[k])).
        /// Harmonics start at 2 so the shape never drifts off its centre. Bounded by baseR * (1 +/- sum |amp|).</summary>
        public static float WobbledRadius(float baseR, float angle, float[] amps, float[] phases)
        {
            float f = 1f;
            if (amps != null)
                for (int k = 0; k < amps.Length; k++)
                    f += amps[k] * (float)Math.Sin((k + 2) * angle + (phases != null && k < phases.Length ? phases[k] : 0f));
            return baseR * f;
        }

        /// <summary>Smallest absolute difference between two angles, in radians, in [0, pi].</summary>
        public static float AngleGap(float a, float b)
        {
            float d = (float)Math.IEEERemainder(a - b, TwoPi);
            return Math.Abs(d);
        }

        /// <summary>Crater profile by normalised distance t = dist / radius. Outside beyond 1; the outer rimWidth band is
        /// the rim wall, except inside a breach (a gap in the wall so the basin can be walked into); inside the rim the
        /// dome (t &lt; domeFrac) comes first, then the pool (t &lt; poolFrac), then the basin.</summary>
        public static RM_CraterZone CraterZone(float dist, float radius, float rimWidth, float poolFrac, float domeFrac,
            float angle = 0f, float[] breachAngles = null, float breachHalfWidth = 0f)
        {
            if (radius <= 0f || dist > radius) return RM_CraterZone.Outside;
            float t = dist / radius;
            if (t > 1f - rimWidth)
            {
                if (breachAngles != null)
                    foreach (float b in breachAngles)
                        if (AngleGap(angle, b) <= breachHalfWidth) return RM_CraterZone.Basin;
                return RM_CraterZone.Rim;
            }
            if (domeFrac > 0f && t < domeFrac) return RM_CraterZone.Dome;
            if (poolFrac > 0f && t < poolFrac) return RM_CraterZone.Pool;
            return RM_CraterZone.Basin;
        }

        /// <summary>A meandering line through (cx, cz) at <paramref name="angle"/>, 2*halfLength long, sampled at
        /// segments+1 points, each pushed sideways by amplitude * sin(2 pi waves t + phase).</summary>
        public static void Meander(float cx, float cz, float angle, float halfLength, int segments, float amplitude, float waves,
            float phase, out float[] xs, out float[] zs)
        {
            if (segments < 1) segments = 1;
            xs = new float[segments + 1];
            zs = new float[segments + 1];
            float dx = (float)Math.Cos(angle), dz = (float)Math.Sin(angle);
            float nx = -dz, nz = dx;
            for (int i = 0; i <= segments; i++)
            {
                float t = (float)i / segments;
                float along = (t * 2f - 1f) * halfLength;
                float side = amplitude * (float)Math.Sin(TwoPi * waves * t + phase);
                xs[i] = cx + dx * along + nx * side;
                zs[i] = cz + dz * along + nz * side;
            }
        }

        /// <summary>Distance from P to segment AB, and where along AB (0..1) the closest point lies.</summary>
        public static float DistToSegment(float px, float pz, float ax, float az, float bx, float bz, out float t)
        {
            float vx = bx - ax, vz = bz - az;
            float len2 = vx * vx + vz * vz;
            t = len2 <= 0f ? 0f : ((px - ax) * vx + (pz - az) * vz) / len2;
            if (t < 0f) t = 0f; else if (t > 1f) t = 1f;
            float qx = ax + vx * t - px, qz = az + vz * t - pz;
            return (float)Math.Sqrt(qx * qx + qz * qz);
        }

        /// <summary>Distance from P to a polyline, and the arc length (in cells, from the first point) of the closest point.</summary>
        public static float DistToPolyline(float px, float pz, float[] xs, float[] zs, out float arcAt)
        {
            float best = float.MaxValue, walked = 0f;
            arcAt = 0f;
            for (int i = 0; i + 1 < xs.Length; i++)
            {
                float segLen = (float)Math.Sqrt((xs[i + 1] - xs[i]) * (xs[i + 1] - xs[i]) + (zs[i + 1] - zs[i]) * (zs[i + 1] - zs[i]));
                float d = DistToSegment(px, pz, xs[i], zs[i], xs[i + 1], zs[i + 1], out float t);
                if (d < best)
                {
                    best = d;
                    arcAt = walked + t * segLen;
                }
                walked += segLen;
            }
            return best;
        }

        /// <summary>Is P inside a band of halfWidth around the polyline, outside the open gap [gapStart, gapEnd] measured as
        /// arc length along it (gapStart &lt; 0: no gap)? The gap is a pass through a ridge, or a bridge of rock over a canyon.</summary>
        public static bool OnBand(float px, float pz, float[] xs, float[] zs, float halfWidth, float gapStart, float gapEnd)
        {
            float d = DistToPolyline(px, pz, xs, zs, out float arc);
            if (d > halfWidth) return false;
            return !(gapStart >= 0f && arc >= gapStart && arc <= gapEnd);
        }

        public static float PolylineLength(float[] xs, float[] zs)
        {
            float walked = 0f;
            for (int i = 0; i + 1 < xs.Length; i++)
                walked += (float)Math.Sqrt((xs[i + 1] - xs[i]) * (xs[i + 1] - xs[i]) + (zs[i + 1] - zs[i]) * (zs[i + 1] - zs[i]));
            return walked;
        }

        /// <summary>Non-overlapping discs inside a sizeX x sizeZ map: every disc keeps <paramref name="margin"/> cells from the
        /// edge and <paramref name="spacing"/> cells of clear ground from every other disc. Stops early when the map is full;
        /// <paramref name="allowed"/> may veto a centre (rock, water).</summary>
        public static List<RM_Disc> PlaceDiscs(int sizeX, int sizeZ, int count, int rMin, int rMax, int margin, int spacing,
            Random rng, Func<int, int, int, bool> allowed = null, int triesPerDisc = 30)
        {
            List<RM_Disc> placed = new List<RM_Disc>();
            if (rMax < rMin) rMax = rMin;
            for (int n = 0; n < count; n++)
            {
                for (int attempt = 0; attempt < triesPerDisc; attempt++)
                {
                    int r = rng.Next(rMin, rMax + 1);
                    int lo = margin + r;
                    int hiX = sizeX - 1 - margin - r, hiZ = sizeZ - 1 - margin - r;
                    if (hiX < lo || hiZ < lo) break;
                    int x = rng.Next(lo, hiX + 1), z = rng.Next(lo, hiZ + 1);
                    bool clear = true;
                    foreach (RM_Disc d in placed)
                    {
                        int need = d.r + r + spacing;
                        if ((d.x - x) * (d.x - x) + (d.z - z) * (d.z - z) < need * need) { clear = false; break; }
                    }
                    if (!clear || (allowed != null && !allowed(x, z, r))) continue;
                    placed.Add(new RM_Disc(x, z, r));
                    break;
                }
            }
            return placed;
        }

        // LANDFORMS_PROBE_REPLACE_OR_KEEP_EXPERIMENT: the lone mountain, the first Geological Landforms shape rebuilt as our
        // own mutator. Vanilla lays rock where elevation exceeds RockElevation; the mountain's elevation falls linearly from
        // LonePeak at its centre by LoneSlope per radius, and noise in [-1, 1] moves it by at most LoneNoise. So, whatever
        // the noise: rock inside t = (LonePeak - RockElevation - LoneNoise) / LoneSlope = 0.75, never rock beyond
        // (LonePeak - RockElevation + LoneNoise) / LoneSlope = 1.25, and the plain beyond falls to 0 (no other rock).
        public const float RockElevation = 0.7f;
        public const float LonePeak = 1.3f;
        public const float LoneSlope = 0.6f;
        public const float LoneNoise = 0.15f;

        /// <summary>Lone mountain elevation at <paramref name="dist"/> from the centre of a mountain of (wobbled) radius
        /// <paramref name="radius"/>, with <paramref name="noise"/> clamped to [-1, 1]; result in [0, 1].</summary>
        public static float LoneMountainElevation(float dist, float radius, float noise)
        {
            if (radius <= 0f) return 0f;
            float n = Math.Max(-1f, Math.Min(1f, noise));
            float e = LonePeak - LoneSlope * (dist / radius) + LoneNoise * n;
            return Math.Max(0f, Math.Min(1f, e));
        }

        /// <summary>The farthest any rock of a lone mountain can reach from its centre: the outer bound of the wobble
        /// (baseR * (1 + sum|amp|)) times the no-rock threshold 1.25.</summary>
        public static float LoneMountainReach(float baseR, float[] amps)
        {
            float s = 0f;
            if (amps != null) foreach (float a in amps) s += Math.Abs(a);
            return baseR * (1f + s) * (LonePeak - RockElevation + LoneNoise) / LoneSlope;
        }

        /// <summary>The lone mountain's base radius after fitting: unchanged if its reach stays within <paramref name="room"/>
        /// cells (the centre's distance to the nearest edge, less the margin), else shrunk so the reach equals room.</summary>
        public static float LoneMountainFit(float baseR, float[] amps, int room)
        {
            float reach = LoneMountainReach(baseR, amps);
            if (reach <= room || reach <= 0f) return baseR;
            return baseR * Math.Max(0, room) / reach;
        }

        // The lone island. Vanilla's coast shapes read one number per cell: deep water under 0.4, shallow water under 0.5, a beach
        // under 0.6, land above. The value of an island is a ragged disc, raised to land wherever the plan needs land and then lowered
        // to water along every edge of the map, so the noise moves the shore and never the two promises.
        public const float IslandDeep = 0.4f, IslandShallow = 0.5f, IslandBeach = 0.6f;
        public const int IslandShip = 98;         // the ship is 92 by 86 cells: 3 cells of room, whichever way it stands
        public const int IslandEdge = 7;          // cells of deep water along each edge, whatever the noise
        private const int IslandShoreRoom = 30;   // cells from the edge of the map to the planned land

        /// <summary>The plan for a map; <paramref name="side"/> (any number) picks which side of the ship the marked place takes. The place
        /// is as deep as a quarter of the map, 62 to 84 cells (an old garrison is 60), and gives way on a map with no room for it.</summary>
        public static RM_IslandPlan PlanIsland(int sizeX, int sizeZ, int side)
        {
            side = ((side % 4) + 4) % 4;
            bool alongX = side == 1 || side == 3, first = side >= 2;
            int length = alongX ? sizeX : sizeZ, across = alongX ? sizeZ : sizeX;
            int ship = Math.Max(1, Math.Min(IslandShip, Math.Min(length, across) - 2 * IslandShoreRoom));
            int depth = Math.Max(1, Math.Min(Math.Max(62, Math.Min(84, length / 4)), length - 2 * IslandShoreRoom - ship));
            // the land is not quite in the middle: the side of the marked place has the wider water, room for the docks of a harbor
            int room = (length - ship - depth) / 2, shift = Math.Max(0, Math.Min(12, room - IslandShoreRoom - 1));
            int start = room + (first ? shift : -shift), low = (across - ship) / 2;
            int placeAt = first ? start : start + ship, landingAt = first ? start + depth : start;
            int anchor = first ? 3 : length - 4;
            RM_IslandPlan p = new RM_IslandPlan { sizeX = sizeX, sizeZ = sizeZ };
            p.landing = alongX ? new RM_Box(landingAt, low, ship, ship) : new RM_Box(low, landingAt, ship, ship);
            p.place = alongX ? new RM_Box(placeAt, low, depth, ship) : new RM_Box(low, placeAt, ship, depth);
            p.anchorX = alongX ? anchor : across / 2;
            p.anchorZ = alongX ? across / 2 : anchor;
            return p;
        }

        /// <summary>The coast value of a cell. <paramref name="dist"/> is its distance from the middle of the map after the noise has moved it;
        /// <paramref name="ragged"/>, 0 to 1, moves the planned shore and the edge water by a few cells.</summary>
        public static float IslandValue(int x, int z, RM_IslandPlan plan, float dist, float ragged)
        {
            float w = Math.Max(0f, Math.Min(1f, ragged));
            float size = Math.Min(plan.sizeX, plan.sizeZ), span = 0.65f * size;
            float value = 0.5f + (0.4f * size - dist) / span;
            float fromPlan = Math.Min(plan.landing.Distance(x, z), plan.place.Distance(x, z));
            value = Math.Max(value, 0.61f + (2f + 6f * w - fromPlan) / 40f);
            int edge = Math.Min(Math.Min(x, plan.sizeX - 1 - x), Math.Min(z, plan.sizeZ - 1 - z));
            value = Math.Min(value, 0.39f + (edge - IslandEdge - 6f * w) / 60f);
            return Math.Max(0f, Math.Min(1f, value));
        }

        /// <summary>The highest coast value before the marked place of an island with a harbor: the water comes to within 6 to 14 cells of the
        /// place on a front of 60 cells, so the docks have the width of the sea before them.</summary>
        public static float IslandHarborCap(int x, int z, RM_IslandPlan plan, float ragged)
        {
            RM_Box p = plan.place;
            bool alongX = p.CenterZ == plan.landing.CenterZ;
            float across = alongX ? Math.Abs(z - p.CenterZ) : Math.Abs(x - p.CenterX);
            float beyond = alongX ? (p.x > plan.landing.x ? x - (p.x + p.w - 1) : p.x - x) : (p.z > plan.landing.z ? z - (p.z + p.h - 1) : p.z - z);
            if (beyond <= 0f) return 1f;
            float w = Math.Max(0f, Math.Min(1f, ragged));
            return 0.6f - (beyond - 2f - 6f * w) / 40f + Math.Max(0f, across - 30f) / 30f;
        }

        /// <summary>The highest elevation that a cell of the island may have: bare ground on the ship's ground, and on the place's ground when
        /// <paramref name="clearPlace"/>; the height of the hills comes back over 6 to 18 cells around them.</summary>
        public static float IslandHeightCap(int x, int z, RM_IslandPlan plan, bool clearPlace, float ragged)
        {
            float d = plan.landing.Distance(x, z);
            if (clearPlace) d = Math.Min(d, plan.place.Distance(x, z));
            float w = Math.Max(0f, Math.Min(1f, ragged));
            return 0.5f + Math.Max(0f, d - 12f * w) / 6f * 0.5f;
        }

        /// <summary>The highest value that the pool of an oasis may have on a cell: soil at most on the ship's ground (0.45 is rich soil, 0.57
        /// water), and water from 3 cells off it.</summary>
        public static float IslandPoolCap(int x, int z, RM_IslandPlan plan)
        {
            return 0.44f + 0.05f * plan.landing.Distance(x, z);
        }

        /// <summary>Tide height 0..1 over one period: 0 at low tide (tick 0), 1 at high tide (half a period).</summary>
        public static float TideLevel(long ticks, int periodTicks)
        {
            if (periodTicks <= 0) return 0f;
            double phase = (double)(ticks % periodTicks) / periodTicks;
            return (float)(0.5 - 0.5 * Math.Cos(phase * Math.PI * 2.0));
        }

        /// <summary>A land cell <paramref name="distToSea"/> steps from the sea is under water when the tide reaches it: the
        /// water climbs reach * level cells inland. The sea itself (0) and unreached cells (negative) are never flooded.</summary>
        public static bool TideFloods(int distToSea, int reach, float level)
        {
            if (distToSea <= 0 || reach <= 0) return false;
            return distToSea <= (int)Math.Round(level * reach);
        }
    }
}
