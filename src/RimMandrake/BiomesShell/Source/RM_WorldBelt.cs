using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using UnityEngine.Rendering;
using Verse;

namespace RimMandrake.Biomes
{
    /// <summary>The numbers of the belt of rubble round the terminator (RM_AsteroidLine.xml). Lengths in units of the world: the planet has a radius of 100.</summary>
    public class RM_AsteroidBelt
    {
        public int seed, clumps, gaps, rocks, gravel, dust, turnsInTwoHours;
        public float middle, wide, high, rockLeast, rockMost, rockPower = 1.4f, gravelLeast, gravelMost, dustLeast, dustMost, dustThick;
        public Color stone = Color.grey;
        public List<int> shapes = new List<int>();

        public IEnumerable<string> ConfigErrors()
        {
            if (rocks < 1 || gravel < 1 || dust < 1) yield return "the belt has no rocks, no gravel or no dust";
            if (middle <= 100f || wide <= 0f || high <= 0f) yield return "the belt lies nowhere";
            if (rockLeast <= 0f || rockMost <= rockLeast || gravelLeast <= 0f || gravelMost <= gravelLeast || dustLeast <= 0f || dustMost <= dustLeast) yield return "the belt: least must be more than 0 and under most";
            if (shapes.Count == 0 || shapes.Any(s => s < 0 || s >= RM_WorldAsteroids.Rocks)) yield return "the belt: shapes must name rocks from 0 to " + (RM_WorldAsteroids.Rocks - 1);
        }
    }

    // The belt of rubble round the terminator (the user, 2026-12-31: "There need to be WAY more asteroids as well in their own rough ring orbiting the
    // terminator"). Page: design/specs/2026-12-30-asteroid-line/belt.md. RM_AsteroidBeltKernel.cs says where each piece lies.
    //
    // Scenery only: no piece is a thing of the game, nothing is saved, and no click finds one. The meshes are built once and never change. The shader turns each
    // square to the camera, and the matrix of the draw carries the whole belt slowly along its ring.
    [StaticConstructorOnStartup]   // it holds Materials
    public static class RM_WorldBelt
    {
        public static float stoneLight = 0.30f, stoneWarm = 0.10f;    // how far the stones differ from each other
        public static float orderFrom = 420f;                         // the rocks are put in order as seen from this far off
        public static int queue = 3701;                               // dust, gravel and rocks: over the clouds of the game (3700), under the asteroids that one can fly to (3705)
        public static float groundFar = 0.5f, groundGlobe = 0f;     // while a layer other than the orbit is chosen: how much of the belt shows, and of what stands before the globe: faint rocks over a sea looked like stains

        static readonly int ClockId = Shader.PropertyToID("_RMTime"), RingsId = Shader.PropertyToID("_Rings"), VeilId = Shader.PropertyToID("_Veil");

        // The rocks hide each other, so they are drawn far ones first. The order is made once for each of these 26 ways to look at the belt, and the mesh gets
        // the one that is wanted when the camera has gone round that far. (26 submeshes of one mesh would need no such change, but RimWorld 1.7 drew none of them.)
        static readonly Vector3[] ways = (from x in new[] { -1, 0, 1 } from y in new[] { -1, 0, 1 } from z in new[] { -1, 0, 1 } where x != 0 || y != 0 || z != 0
                                          select new Vector3(x, y, z).normalized).ToArray();

        sealed class Part { public Mesh mesh; public Material mat; public int pieces; public int[][] corners; public int way = -1; }
        static Part dust, gravel, rocks;
        static float builtDensity = -1f;
        static bool failed;
        static float share, globe = 1f, shareSpeed, globeSpeed, frameMs;
        static string state = "never drawn", only = "";

        public static void Patch(Harmony h)
        {
            if (!RM_WorldLooks.CanDraw) return;                       // RimWorld 1.6 has no shader of ours
            h.Patch(AccessTools.Method(typeof(WorldRenderer), nameof(WorldRenderer.DrawWorldLayers)), postfix: new HarmonyMethod(typeof(RM_WorldBelt), nameof(DrawPostfix)));
        }

        static void DrawPostfix()
        {
            if (failed || !RM_BiomesSettings.asteroidBelt || WorldRendererUtility.WorldBackgroundNow) return;
            long start = System.Diagnostics.Stopwatch.GetTimestamp();
            try { Draw(); }
            catch (Exception e)
            {
                failed = true;
                state = "failed: " + e;
                Log.ErrorOnce(RM_BiomesMod.LogPrefix + "the belt of rubble round the planet cannot be drawn and stays off; the asteroids are as before: " + e, 0x52574254);
            }
            frameMs = Mathf.Lerp(frameMs, (System.Diagnostics.Stopwatch.GetTimestamp() - start) * 1000f / System.Diagnostics.Stopwatch.Frequency, 0.05f);
        }

        static void Draw()
        {
            RM_AsteroidLineDef def = DefDatabase<RM_AsteroidLineDef>.AllDefsListForReading.FirstOrDefault(d => d.belt != null);
            PlanetLayer orbit = def == null ? null : Find.WorldGrid.FirstLayerOfDef(def.layer);
            if (orbit == null || !RM_AsteroidLine.SunStandsStill) { state = "no belt: " + (def == null ? "no numbers" : orbit == null ? "no orbit" : "the sun of this planet moves"); return; }

            // from the ground the belt is only a faint band, and it is gone when the camera comes down to the land that lies under it; it grows to whole
            // just before the wheel changes to the orbit, so nothing jumps there
            Vector3 eye = Find.WorldCamera.transform.position - orbit.Origin;
            float orbital = PlanetLayer.Selected == orbit ? 1f : RM_WorldZoom.Orbit(RM_WorldZoom.Height);
            share = Mathf.SmoothDamp(share, Mathf.Lerp(groundFar * Mathf.InverseLerp(275f, 400f, eye.magnitude), 1f, orbital), ref shareSpeed, 0.15f);
            globe = Mathf.SmoothDamp(globe, Mathf.Lerp(groundGlobe, 1f, orbital), ref globeSpeed, 0.15f);
            if (share < 0.004f) return;

            if (builtDensity != RM_BiomesSettings.asteroidBeltDensity) Build(def.belt, RM_BiomesSettings.asteroidBeltDensity);
            RM_AsteroidLine.SunPoint(out float latitude, out float longitude);
            double[] s = RM_AsteroidLineKernel.Direction(latitude, longitude);
            float turn = RM_WorldSeaLooks.Now / RM_WorldSeaLooks.ClockTurn * 360f * def.belt.turnsInTwoHours;          // whole turns: no jump when the clock starts again
            var sun = new Vector3((float)s[0], (float)s[1], (float)s[2]);
            Quaternion lie = Quaternion.LookRotation(sun, Mathf.Abs(sun.y) < 0.9f ? Vector3.up : Vector3.right) * Quaternion.AngleAxis(turn, Vector3.forward);
            Matrix4x4 at = Matrix4x4.TRS(orbit.Origin, lie, Vector3.one);

            Vector3 from = Quaternion.Inverse(lie) * eye.normalized;
            int way = 0;
            for (int i = 1; i < ways.Length; i++) if (Vector3.Dot(ways[i], from) > Vector3.Dot(ways[way], from)) way = i;
            if (only == "" || only == "dust") Show(dust, at, 0);
            if (only == "" || only == "gravel") Show(gravel, at, 0);
            if (only == "" || only == "rocks") Show(rocks, at, way);
        }

        static void Show(Part p, Matrix4x4 at, int order)
        {
            if (p.way != order) { p.mesh.SetTriangles(p.corners[order], 0, false); p.way = order; }
            p.mat.SetFloat(ClockId, RM_WorldSeaLooks.Now);
            p.mat.SetVector(RingsId, RM_WorldEffects.RingsNow());
            p.mat.SetVector(VeilId, new Vector4(share, globe, 0f, 0f));
            Graphics.DrawMesh(p.mesh, at, p.mat, WorldCameraManager.WorldLayer, null, 0, (MaterialPropertyBlock)null);
        }

        // ---------------------------------------------------------------- the meshes: built when they are first drawn, and again when the slider moves
        static void Build(RM_AsteroidBelt b, float density)
        {
            var sw = System.Diagnostics.Stopwatch.StartNew();
            var kernel = new RM_AsteroidBeltKernel(b.seed, b.middle, b.wide, b.high, b.clumps, b.gaps);
            RM_AsteroidBeltKernel.Piece[] Of(RM_AsteroidBeltKernel.Kind kind, int count, float least, float most, float power) =>
                kernel.Pieces(kind, Mathf.Max(1, Mathf.RoundToInt(count * density)), least, most, power, b.shapes.Count);
            Fill(ref dust, "RM_WorldAsteroidDust", 0, Of(RM_AsteroidBeltKernel.Kind.Dust, b.dust, b.dustLeast, b.dustMost, 1f), b, isDust: true, inOrder: false);
            Fill(ref gravel, "RM_WorldAsteroidBelt", 1, Of(RM_AsteroidBeltKernel.Kind.Gravel, b.gravel, b.gravelLeast, b.gravelMost, 2.2f), b, isDust: false, inOrder: false);
            Fill(ref rocks, "RM_WorldAsteroidBelt", 2, Of(RM_AsteroidBeltKernel.Kind.Rock, b.rocks, b.rockLeast, b.rockMost, b.rockPower), b, isDust: false, inOrder: true);
            builtDensity = density;
            state = "built in " + sw.ElapsedMilliseconds + " ms";
        }

        static void Fill(ref Part part, string shader, int over, RM_AsteroidBeltKernel.Piece[] all, RM_AsteroidBelt b, bool isDust, bool inOrder)
        {
            if (part == null)
            {
                var m = new Material(RM_WorldSeaLooks.Ours(shader) ?? throw new InvalidOperationException("no shader " + shader)) { renderQueue = queue + over, color = Color.white };
                if (!isDust) RM_WorldAsteroids.Dress(m);
                part = new Part { mat = m, mesh = new Mesh { indexFormat = IndexFormat.UInt32 } };
            }
            int n = all.Length;
            var v = new List<Vector3>(n * 4);
            List<Vector4> a = new List<Vector4>(n * 4), t = new List<Vector4>(n * 4), s = new List<Vector4>(n * 4), o = new List<Vector4>(n * 4);
            foreach (RM_AsteroidBeltKernel.Piece p in all)
            {
                float light = isDust ? 1f : 1f + stoneLight * p.light, warm = isDust ? 0f : stoneWarm * p.warm;
                float red = Mathf.Clamp01(b.stone.r * light * (1f + warm)), green = Mathf.Clamp01(b.stone.g * light), blue = Mathf.Clamp01(b.stone.b * light * (1f - 1.2f * warm));
                for (int k = 0; k < 4; k++)
                {
                    v.Add(new Vector3(p.x, p.y, p.z));                                               // all four corners at the middle: the shader spreads them
                    a.Add(new Vector4(k == 0 || k == 3 ? -1f : 1f, k < 2 ? -1f : 1f, p.size, isDust ? b.dustThick * p.light : 1f));
                    t.Add(new Vector4(p.turnX, p.turnY, p.turnZ, 0f));
                    s.Add(new Vector4(red, green, blue, b.shapes[p.shape]));                        // the channels of RM_WorldAsteroid.frag.glsl: plain stone, no shine, no lamp
                    o.Add(new Vector4(red, green, blue, 0.2f));
                }
            }
            part.pieces = n;
            part.mesh.Clear();
            part.mesh.SetVertices(v); part.mesh.SetUVs(0, a); part.mesh.SetUVs(1, t); part.mesh.SetUVs(2, s); part.mesh.SetUVs(3, o);
            part.mesh.bounds = new Bounds(Vector3.zero, Vector3.one * 400f);      // round the whole belt: the mesh is never left out, and a new order measures nothing
            part.way = -1;
            part.corners = new int[inOrder ? ways.Length : 1][];
            for (int w = 0; w < part.corners.Length; w++)
            {
                int[] corners = part.corners[w] = new int[n * 6];
                int[] order = inOrder ? RM_AsteroidBeltKernel.FarFirst(all, ways[w].x, ways[w].y, ways[w].z, orderFrom) : null;
                for (int i = 0; i < n; i++)
                {
                    int at = (order == null ? i : order[i]) * 4, c = i * 6;
                    corners[c] = at; corners[c + 1] = at + 1; corners[c + 2] = at + 2; corners[c + 3] = at; corners[c + 4] = at + 2; corners[c + 5] = at + 3;
                }
            }
        }

        // ---------------------------------------------------------------- bridge helpers (jawa/static_call)
        /// <summary>"on" with "true" or "false", "density" with a number: the two settings. Not saved until the settings are written. "only" with dust, gravel, rocks or nothing: a proof looks at one kind.</summary>
        public static string Switch(string what, string value)
        {
            if (what == "on") RM_BiomesSettings.asteroidBelt = bool.Parse(value);
            else if (what == "density") RM_BiomesSettings.asteroidBeltDensity = float.Parse(value, CultureInfo.InvariantCulture);
            else if (what == "only") only = value;
            else return "no such switch: " + what + ". " + Info();
            return Info();
        }

        public static string Info() => string.Format(CultureInfo.InvariantCulture, "on={0} density={1:0.00} rocks={2} gravel={3} dust={4} shown={5:0.00} globe={6:0.00} processor={7:0.000} ms | {8}",
            RM_BiomesSettings.asteroidBelt, RM_BiomesSettings.asteroidBeltDensity, rocks?.pieces ?? 0, gravel?.pieces ?? 0, dust?.pieces ?? 0, share, globe, frameMs, state);
    }
}
