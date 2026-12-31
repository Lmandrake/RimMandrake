using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.Biomes
{
    /// <summary>One living effect of the world map: the tiles it lies on, its shader, its strength and its switch.</summary>
    public class RM_WorldEffectDef : Def
    {
        public enum Shape { Ground, Stream, Towns, Sky, Rings }
        public class Tint { public string biome; public Color colour = Color.white; public float kind; }

        public int order;
        public Shape shape;
        public List<string> biomes = new List<string>();     // Ground: where it lies. Stream: where it rises. Sky and Rings: a planet with none of them has neither.
        public List<string> goals = new List<string>();      // Stream: where it ends
        public List<string> mirrors = new List<string>();    // Ground: tiles that hold the effect once more, upside down
        public List<Tint> tints = new List<Tint>();
        public bool fromSun;                                 // the wind: away from the point under the sun, or toward it
        public int reach;                                    // Ground: tiles past the border that the mesh covers
        public int longest;                                  // Stream: tiles from source to goal
        public bool clouds;                                  // Sky: it stands for the game's own clouds, and shows and fades as they do
        public string picture;                               // a texture, given to the shader as _Clouds
        public RM_WorldEffectDef with;                       // it has no switch of its own: it is on when this one is
        public string shader;                                // a ShaderDef
        public int queue = 3516;
        public float strength = 1f;
        public bool onByDefault = true;

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            if (shader.NullOrEmpty()) yield return "no shader";
            if (shape != Shape.Towns && biomes.Count == 0) yield return "no biomes";
            if (with?.with != null) yield return "it goes with an effect that has no switch";
            if (shape == Shape.Stream && (goals.Count == 0 || longest <= 0)) yield return "a stream needs goals and longest";
        }
    }

    // The living effects of the world map: lava, aurora, lights, fire, steam (his words, 2026-12-30: "What other animated or illuminated
    // effects can we create?", "Try them all please."). Page: design/specs/2026-12-30-world-map-effects/boundary.md.
    //
    // An effect is a row of data (RM_WorldEffectDef, TerminalBiomes/1.7/Defs/WorldEffects) and a shader (TerminalBiomes/1.7/Shaders).
    // This file only builds the meshes and draws them. RM_WorldLook calls Build whenever the surface is built again, so the effects
    // follow the biome of each tile. A switch or the strength needs no redraw of the planet. They change no tile.
    [StaticConstructorOnStartup]   // it holds Materials
    public static class RM_WorldEffects
    {
        public static float lift = 0.06f;                    // over landforms (0.03); a flat triangle between tile centres dips 0.012
        public static float skyLift = 0.9f;                  // clouds, and the shadow of the rings
        public const float ringInner = 1.46f, ringOuter = 2.36f;      // in radii of the planet; the same numbers as in RM_WorldFxRings.glsl. The orbit of stations lies at 1.3.
        public static float ringTilt = 26f, ringTurn = 35f;  // the way that stands upright on the rings: degrees from north, toward a point this far beside the sun
        public const int townRings = 3;                      // the lights of a town reach 2.5 tiles; three rings of tiles hold them
        public static string only;                           // a bridge session looks at this one effect (defName), whatever the switches say

        sealed class Drawn { public Material mat; public readonly List<Mesh> meshes = new List<Mesh>(); public int triangles; }

        static readonly int ClockId = Shader.PropertyToID("_RMTime"), StrengthId = Shader.PropertyToID("_Strength");
        static readonly Dictionary<RM_WorldEffectDef, Drawn> drawn = new Dictionary<RM_WorldEffectDef, Drawn>();
        static System.WeakReference<WorldDrawLayer_Terrain> ground = new System.WeakReference<WorldDrawLayer_Terrain>(null);
        static float tileWidth;                              // on a planet of radius 1
        static long townsDrawn;
        static bool townsOurs;                               // RM_WorldSettlements draws towns now, with their own windows
        static float townsNext;
        static Vector3 ringUp;                               // the way that stands upright on the rings that are drawn
        static string lastBuild = "never built";
        static readonly AccessTools.FieldRef<WorldDrawLayer_Clouds, float> gameCloudShare = AccessTools.FieldRefAccess<WorldDrawLayer_Clouds, float>("opacity");
        static float cloudShare = 1f, cloudSpeed;            // how much of our clouds shows now

        public static List<RM_WorldEffectDef> All => DefDatabase<RM_WorldEffectDef>.AllDefsListForReading.OrderBy(d => d.order).ToList();

        public static bool On(RM_WorldEffectDef d) => d.with != null ? On(d.with) : RM_BiomesSettings.worldEffects.TryGetValue(d.defName, out bool on) ? on : d.onByDefault;

        public static void Patch(Harmony h)
        {
            h.Patch(AccessTools.Method(typeof(WorldRenderer), nameof(WorldRenderer.DrawWorldLayers)),
                postfix: new HarmonyMethod(typeof(RM_WorldEffects), nameof(DrawPostfix)));
            h.Patch(AccessTools.Method(typeof(WorldDrawLayer_Clouds), nameof(WorldDrawLayer_Clouds.Render)),
                prefix: new HarmonyMethod(typeof(RM_WorldEffects), nameof(CloudsPrefix)));
        }

        static bool Shown(RM_WorldEffectDef d) => RM_BiomesSettings.worldEffectStrength > 0f && (only != null ? d.defName == only || d.with?.defName == only : On(d));

        /// <summary>The strength of the lights of towns: the windows of RM_WorldSettlements obey the same switch.</summary>
        public static float TownLight()
        {
            float s = 0f;
            foreach (KeyValuePair<RM_WorldEffectDef, Drawn> e in drawn) if (e.Key.shape == RM_WorldEffectDef.Shape.Towns && Shown(e.Key)) s = Mathf.Max(s, e.Key.strength * RM_BiomesSettings.worldEffectStrength);
            return s;
        }

        /// <summary>The way that stands upright on the rings, and in w their strength; 0 when they are not drawn. The asteroids lie behind their dust.</summary>
        public static Vector4 RingsNow()
        {
            float s = 0f;
            foreach (KeyValuePair<RM_WorldEffectDef, Drawn> e in drawn)
                if (e.Key.shape == RM_WorldEffectDef.Shape.Rings && e.Value.meshes.Count > 0 && Shown(e.Key)) s = Mathf.Clamp01(e.Key.strength * RM_BiomesSettings.worldEffectStrength);
            return new Vector4(ringUp.x, ringUp.y, ringUp.z, s);
        }

        // Our clouds stand for the game's own, so only one of the two is drawn.
        static bool CloudsPrefix(WorldDrawLayer_Clouds __instance)
        {
            if (!ground.TryGetTarget(out WorldDrawLayer_Terrain layer) || layer.planetLayer != __instance.planetLayer) return true;
            foreach (KeyValuePair<RM_WorldEffectDef, Drawn> e in drawn) if (e.Key.clouds && e.Value.meshes.Count > 0 && Shown(e.Key))
                {
                    gameCloudShare(__instance) = cloudShare;   // so they come back as thick as ours were, and do not flash over the ground
                    return false;
                }
            return true;
        }

        // ---------------------------------------------------------------- each drawn frame of the planet
        static void DrawPostfix()
        {
            if (drawn.Count == 0 || RM_BiomesSettings.worldEffectStrength <= 0f) return;
            if (!ground.TryGetTarget(out WorldDrawLayer_Terrain layer) || layer.Dirty || !layer.planetLayer.Visible || !layer.Visible) return;
            if (!Find.WorldGrid.PlanetLayers.Values.Contains(layer.planetLayer)) return;                     // the ground of a world that was left
            float now = RM_WorldSeaLooks.Now;
            Vector3 at = layer.Position;
            // as WorldDrawLayer_Clouds does: they show from orbit and behind other views, and thin away when the camera comes down to the ground
            bool down = PlanetLayer.Selected == layer.planetLayer && !WorldRendererUtility.WorldBackgroundNow;
            // and they gather on the last stretch below the height where the orbit begins, so that the change of layer shows nothing new (RM_WorldZoom)
            float orbit = down ? RM_WorldZoom.Orbit(RM_WorldZoom.Height) : 1f, lights = !down || !RM_WorldSettlements.Drawing || RM_WorldSettlements.LightsOurs ? 1f : orbit;
            cloudShare = Mathf.SmoothDamp(cloudShare, orbit, ref cloudSpeed, 0.15f);
            foreach (KeyValuePair<RM_WorldEffectDef, Drawn> e in drawn)
            {
                if (!Shown(e.Key)) continue;
                float share = e.Key.clouds ? cloudShare : e.Key.shape == RM_WorldEffectDef.Shape.Towns ? lights : 1f;
                if (share < 0.004f) continue;
                if (e.Key.shape == RM_WorldEffectDef.Shape.Towns) FollowTowns(layer.planetLayer, e.Value);
                e.Value.mat.SetFloat(ClockId, now);
                e.Value.mat.SetFloat(StrengthId, e.Key.strength * RM_BiomesSettings.worldEffectStrength * share);
                foreach (Mesh m in e.Value.meshes) Graphics.DrawMesh(m, at, Quaternion.identity, e.Value.mat, WorldCameraManager.WorldLayer);
            }
        }

        // ---------------------------------------------------------------- the meshes
        /// <summary>Once for each drawing of the surface.</summary>
        public static void Build(WorldDrawLayer_Terrain layer)
        {
            var sw = System.Diagnostics.Stopwatch.StartNew();
            var sb = new StringBuilder();
            foreach (Drawn d in drawn.Values) Free(d);
            ground.SetTarget(layer);
            Tiles g = null;
            foreach (RM_WorldEffectDef def in All)
            {
                try
                {
                    if (!drawn.TryGetValue(def, out Drawn d))
                    {
                        Shader sh = RM_WorldSeaLooks.Ours(def.shader);
                        if (sh == null) { sb.Append(def.defName + " has no shader; "); continue; }
                        drawn[def] = d = new Drawn { mat = new Material(sh) { renderQueue = def.queue, color = Color.white } };
                    }
                    if (def.picture != null)
                    {
                        Texture2D tex = ContentFinder<Texture2D>.Get(def.picture, false);
                        if (tex == null) { Free(d); sb.Append(def.defName + " has no picture " + def.picture + "; "); continue; }
                        d.mat.SetTexture("_Clouds", tex);
                    }
                    if (g == null) { g = new Tiles(layer.planetLayer); tileWidth = g.tile; }
                    if (def.shape == RM_WorldEffectDef.Shape.Towns) { townsDrawn = 0; townsNext = 0f; }       // the next frame draws them
                    else if (def.shape == RM_WorldEffectDef.Shape.Stream) Stream(g, def, d);
                    else if (def.shape == RM_WorldEffectDef.Shape.Sky) Sky(g, def, d);
                    else if (def.shape == RM_WorldEffectDef.Shape.Rings) Rings(g, def, d);
                    else Ground(g, def, d);
                    sb.Append(def.defName + " " + d.triangles + "; ");
                }
                catch (Exception e)
                {
                    if (drawn.TryGetValue(def, out Drawn d)) Free(d);
                    sb.Append(def.defName + " failed; ");
                    Log.ErrorOnce("[RimMandrake.Biomes] the world map effect " + def.defName + " is not drawn: " + e, def.shortHash ^ 0x52574658);
                }
            }
            lastBuild = sb + "built in " + sw.ElapsedMilliseconds + " ms";
        }

        static void Free(Drawn d)
        {
            foreach (Mesh m in d.meshes) UnityEngine.Object.Destroy(m);
            d.meshes.Clear();
            d.triangles = 0;
        }

        /// <summary>The planet, read once for one drawing.</summary>
        sealed class Tiles
        {
            public readonly int n;
            public readonly float radius, tile;              // tile = centre to centre, on a planet of radius 1
            public readonly Vector3[] at, away;              // centre, and the way on the ground from the point under the sun; length 1
            public readonly int[][] near;
            public readonly string[] biome;

            public Tiles(PlanetLayer pl)
            {
                n = pl.TilesCount;
                at = new Vector3[n]; away = new Vector3[n]; near = new int[n][]; biome = new string[n];
                Vector3 sun = RM_WorldPeaks.SubstellarDir().normalized;
                var nbs = new List<PlanetTile>();
                double sum = 0; int links = 0;
                for (int i = 0; i < n; i++)
                {
                    Vector3 c = pl.GetTileCenter(i);
                    radius = Mathf.Max(radius, c.magnitude);
                    at[i] = c.normalized;
                    away[i] = (Vector3.Dot(at[i], sun) * at[i] - sun).normalized;
                    pl.GetTileNeighbors(i, nbs);
                    near[i] = nbs.Select(t => t.tileId).ToArray();
                    biome[i] = pl[i].PrimaryBiome?.defName ?? "";
                }
                for (int i = 0; i < n; i++) foreach (int b in near[i]) { sum += (at[i] - at[b]).magnitude; links++; }
                tile = links > 0 ? (float)(sum / links) : 0.026f;
            }

            public bool[] In(List<string> names)
            {
                var set = new HashSet<string>(names);
                return biome.Select(set.Contains).ToArray();
            }

            /// <summary>Tiles from each tile to the nearest marked one, at most cap.</summary>
            public float[] Steps(Func<int, bool> marked, int cap)
            {
                var d = new float[n];
                var q = new Queue<int>();
                for (int i = 0; i < n; i++) { bool m = marked(i); d[i] = m ? 0f : cap; if (m) q.Enqueue(i); }
                while (q.Count > 0)
                {
                    int i = q.Dequeue();
                    foreach (int b in near[i]) if (d[b] > d[i] + 1f) { d[b] = d[i] + 1f; q.Enqueue(b); }
                }
                return d;
            }

            public float[] Soften(float[] a, int times)
            {
                for (; times > 0; times--)
                {
                    var o = new float[n];
                    for (int i = 0; i < n; i++)
                    {
                        float s = 2f * a[i];
                        foreach (int b in near[i]) s += a[b];
                        o[i] = s / (2 + near[i].Length);
                    }
                    a = o;
                }
                return a;
            }
        }

        /// <summary>What the shader reads at each tile; the channels stand in RM_WorldFx.vert.glsl.</summary>
        sealed class Field
        {
            public bool[] keep;
            public float[] share, inward, along, mirror;
            public Color[] tint;
        }

        static void Ground(Tiles g, RM_WorldEffectDef def, Drawn d)
        {
            bool[] here = g.In(def.biomes), mirror = g.In(def.mirrors);
            float[] outside = g.Steps(i => here[i], def.reach + 3), inside = g.Steps(i => !here[i], 9);
            var f = new Field { keep = new bool[g.n], share = new float[g.n], inward = new float[g.n], along = new float[g.n], mirror = new float[g.n], tint = Tints(g, def, here) };
            for (int i = 0; i < g.n; i++)
            {
                f.keep[i] = outside[i] <= def.reach + 1;
                f.share[i] = here[i] ? 1f : 0f;
                f.inward[i] = here[i] ? inside[i] - 0.5f : 0.5f - outside[i];
                f.mirror[i] = mirror[i] ? 1f : 0f;
            }
            f.inward = g.Soften(f.inward, 2);
            Emit(g, f, def, d);
        }

        // the colour of the biome of a tile; a tile outside takes the mean of its neighbours that have one
        static Color[] Tints(Tiles g, RM_WorldEffectDef def, bool[] here)
        {
            var tint = Enumerable.Repeat(Color.white, g.n).ToArray();
            if (def.tints.Count == 0) return tint;
            var known = (bool[])here.Clone();
            for (int i = 0; i < g.n; i++)
                if (here[i]) { RM_WorldEffectDef.Tint t = def.tints.Find(x => x.biome == g.biome[i]); if (t != null) tint[i] = new Color(t.colour.r, t.colour.g, t.colour.b, t.kind); }
            for (int round = 0; round < def.reach + 1; round++)
            {
                var next = (bool[])known.Clone();
                for (int i = 0; i < g.n; i++)
                {
                    if (known[i]) continue;
                    Color sum = Color.clear; int m = 0;
                    foreach (int b in g.near[i]) if (known[b]) { sum += tint[b]; m++; }
                    if (m > 0) { tint[i] = sum / m; next[i] = true; }
                }
                known = next;
            }
            return tint;
        }

        // A stream lies on each tile that the wind reaches from its source and that the wind carries on to its goal.
        static void Stream(Tiles g, RM_WorldEffectDef def, Drawn d)
        {
            bool[] source = g.In(def.biomes), goal = g.In(def.goals);
            int[] down = Next(g, def.fromSun ? 1f : -1f), up = Next(g, def.fromSun ? -1f : 1f);
            var f = new Field { keep = new bool[g.n], share = new float[g.n], along = new float[g.n], mirror = new float[g.n], tint = Enumerable.Repeat(Color.white, g.n).ToArray() };
            for (int i = 0; i < g.n; i++)
            {
                int a = Walk(i, up, source, def.longest), b = Walk(i, down, goal, def.longest);
                if (a < 0 || b < 0 || a + b > def.longest) continue;
                f.share[i] = 1f;
                f.along[i] = a / (float)Mathf.Max(1, a + b);
            }
            f.share = g.Soften(f.share, 3);
            f.along = g.Soften(f.along, 3);                  // 0 outside, so the softened share is its weight
            float[] to = g.Steps(i => source[i], 60), from = g.Steps(i => !source[i], 60);
            for (int i = 0; i < g.n; i++)
            {
                f.along[i] /= Mathf.Max(f.share[i], 1e-4f);
                f.keep[i] = f.share[i] > 0.01f;
                to[i] -= from[i];
            }
            f.inward = g.Soften(to, 2);
            Emit(g, f, def, d);
        }

        // the neighbour that lies furthest down the wind, or -1
        static int[] Next(Tiles g, float sign)
        {
            var o = new int[g.n];
            for (int i = 0; i < g.n; i++)
            {
                float best = 1e-6f;
                o[i] = -1;
                foreach (int b in g.near[i])
                {
                    float w = Vector3.Dot(g.at[b] - g.at[i], g.away[i]) * sign;
                    if (w > best) { best = w; o[i] = b; }
                }
            }
            return o;
        }

        static int Walk(int i, int[] step, bool[] goal, int longest)
        {
            for (int k = 0; k <= longest && i >= 0; k++, i = step[i]) if (goal[i]) return k;
            return -1;
        }

        // One mesh for each patch of tiles that touch. A patch lies flat in its own frame round its middle: the way and the distance from
        // there are true. Its corners are the tile centres, and three tiles that touch give a triangle.
        static void Emit(Tiles g, Field f, RM_WorldEffectDef def, Drawn d)
        {
            var corner = new int[g.n];
            for (int i = 0; i < g.n; i++) corner[i] = -1;
            for (int start = 0; start < g.n; start++)
            {
                if (!f.keep[start] || corner[start] >= 0) continue;
                var patch = new List<int> { start };
                corner[start] = 0;
                Vector3 mean = Vector3.zero;
                for (int k = 0; k < patch.Count; k++)
                {
                    mean += g.at[patch[k]];
                    foreach (int b in g.near[patch[k]]) if (f.keep[b] && corner[b] < 0) { corner[b] = patch.Count; patch.Add(b); }
                }
                Vector3 mid = mean.sqrMagnitude > 1e-6f ? mean.normalized : g.at[start];
                Vector3 east = Vector3.Cross(Mathf.Abs(mid.y) < 0.95f ? Vector3.up : Vector3.right, mid).normalized, north = Vector3.Cross(mid, east);
                var v = new List<Vector3>(); var c = new List<Color>(); var place = new List<Vector4>(); var wind = new List<Vector4>(); var t = new List<int>();
                foreach (int i in patch)
                {
                    float cos = Mathf.Clamp(Vector3.Dot(g.at[i], mid), -1f, 1f), r = Mathf.Acos(cos) / g.tile;
                    Vector3 way = (g.at[i] - cos * mid).normalized;
                    Vector2 w = new Vector2(Vector3.Dot(g.away[i], east), Vector3.Dot(g.away[i], north)).normalized * (def.fromSun ? 1f : -1f);
                    if (w == Vector2.zero) w = Vector2.right;
                    v.Add(g.at[i] * (g.radius + lift));
                    place.Add(new Vector4(r * Vector3.Dot(way, east), r * Vector3.Dot(way, north), f.share[i], f.inward[i]));
                    wind.Add(new Vector4(w.x, w.y, f.along[i], f.mirror[i]));
                    c.Add(f.tint[i]);
                    foreach (int a in g.near[i])
                    {
                        if (a < i || corner[a] < 0) continue;
                        foreach (int b in g.near[i]) if (b > a && corner[b] >= 0 && Array.IndexOf(g.near[a], b) >= 0) { t.Add(corner[i]); t.Add(corner[a]); t.Add(corner[b]); }
                    }
                }
                Close(d, v, c, place, wind, t);
            }
        }

        // A ball over the whole planet. Its shader works from the place on the planet; it learns the turn about the sun line where the biomes
        // of the row lie (the Scald, where the clouds rise) and the way that stands upright on the rings.
        static void Sky(Tiles g, RM_WorldEffectDef def, Drawn d)
        {
            bool[] here = g.In(def.biomes);
            Vector3 mean = Vector3.zero, sun = RM_WorldPeaks.SubstellarDir().normalized, up = RingUp(sun);
            for (int i = 0; i < g.n; i++) if (here[i]) mean += g.at[i];
            if (!here.Contains(true)) return;
            Vector3 e = Vector3.Cross(Mathf.Abs(sun.y) < 0.9f ? Vector3.up : Vector3.right, sun).normalized, o = Vector3.Cross(sun, e);      // as fxWind has them
            float turn = Mathf.Atan2(Vector3.Dot(mean, o), Vector3.Dot(mean, e));
            SphereGenerator.Generate(5, g.radius + skyLift, Vector3.forward, 180f, out List<Vector3> v, out List<int> t);
            Close(d, v, v.Select(_ => Color.white).ToList(), v.Select(_ => new Vector4(turn, 0f, 1f, 0f)).ToList(), v.Select(_ => (Vector4)up).ToList(), t);
        }

        static Vector3 RingUp(Vector3 sun)
        {
            Vector3 toward = Vector3.ProjectOnPlane(sun, Vector3.up).normalized;
            if (toward == Vector3.zero) toward = Vector3.back;
            toward = Quaternion.AngleAxis(-ringTurn, Vector3.up) * toward;
            return Vector3.up * Mathf.Cos(ringTilt * Mathf.Deg2Rad) + toward * Mathf.Sin(ringTilt * Mathf.Deg2Rad);
        }

        // One flat disc with a hole. Its shader reads the place on the disc in radii of the planet.
        static void Rings(Tiles g, RM_WorldEffectDef def, Drawn d)
        {
            if (!g.In(def.biomes).Contains(true)) return;
            const int parts = 192;
            Vector3 up = RingUp(RM_WorldPeaks.SubstellarDir().normalized), e = Vector3.Cross(Vector3.right, up).normalized, o = Vector3.Cross(up, e);
            ringUp = up;
            var v = new List<Vector3>(); var place = new List<Vector4>(); var t = new List<int>();
            for (int i = 0; i <= parts; i++)
            {
                float a = 2f * Mathf.PI * i / parts;
                foreach (float r in new[] { ringInner, ringOuter / Mathf.Cos(Mathf.PI / parts) })             // the straight outer sides lie outside the round edge
                {
                    v.Add((e * Mathf.Cos(a) + o * Mathf.Sin(a)) * (r * g.radius));
                    place.Add(new Vector4(r * Mathf.Cos(a), r * Mathf.Sin(a), 1f, 0f));
                }
                if (i < parts) t.AddRange(new[] { 2 * i, 2 * i + 1, 2 * i + 3, 2 * i, 2 * i + 3, 2 * i + 2 });
            }
            Close(d, v, v.Select(_ => Color.white).ToList(), place, v.Select(_ => (Vector4)up).ToList(), t);
        }

        static void Close(Drawn d, List<Vector3> v, List<Color> c, List<Vector4> place, List<Vector4> wind, List<int> t)
        {
            if (t.Count == 0) return;
            var m = new Mesh();
            if (v.Count > 65000) m.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            m.SetVertices(v);
            m.SetColors(c);
            m.SetUVs(0, place);
            m.SetUVs(1, wind);
            m.SetTriangles(t, 0);
            m.RecalculateBounds();
            d.meshes.Add(m);
            d.triangles += t.Count / 3;
        }

        // ---------------------------------------------------------------- towns: they come, go and change hands while the planet stands
        static void FollowTowns(PlanetLayer pl, Drawn d)
        {
            bool ours = RM_WorldSettlements.LightsOurs;
            if (Time.realtimeSinceStartup < townsNext && ours == townsOurs) return;
            townsOurs = ours;
            townsNext = Time.realtimeSinceStartup + 1f;
            var towns = new List<Settlement>();
            var nbs = new List<PlanetTile>();
            long now = 17;
            foreach (Settlement s in Find.WorldObjects.Settlements)
            {
                if (s.Tile.Layer != pl || s.Faction == null || ours && RM_WorldSettlements.LitByUs(s)) continue;     // no town is lit twice
                towns.Add(s);
                unchecked { now = (now * 31 + s.Tile.tileId) * 31 + s.Faction.Color.GetHashCode(); }
            }
            if (now == townsDrawn) return;
            townsDrawn = now;
            Free(d);
            var v = new List<Vector3>(); var c = new List<Color>(); var place = new List<Vector4>(); var wind = new List<Vector4>(); var t = new List<int>();
            var near = new Dictionary<int, int[]>();
            int[] Near(int i)
            {
                if (near.TryGetValue(i, out int[] o)) return o;
                pl.GetTileNeighbors(i, nbs);
                return near[i] = nbs.Select(x => x.tileId).ToArray();
            }
            foreach (Settlement s in towns)
            {
                Vector3 up = pl.GetTileCenter(s.Tile).normalized;
                Vector3 east = Vector3.Cross(Mathf.Abs(up.y) < 0.95f ? Vector3.up : Vector3.right, up).normalized, north = Vector3.Cross(up, east);
                // the way to the land, where the houses stand; with no water near, beneath the mark
                Vector3 dry = Vector3.zero;
                bool coast = false;
                foreach (int b in Near(s.Tile.tileId))
                {
                    bool wet = pl[b].WaterCovered;
                    coast |= wet;
                    if (!wet) dry += (pl.GetTileCenter(b).normalized - up).normalized;
                }
                Vector2 land = coast ? new Vector2(Vector3.Dot(dry, east), Vector3.Dot(dry, north)).normalized : Vector2.down;
                // the tiles round the town, each with its land or water: no window is lit over water
                var round = new List<int> { s.Tile.tileId };
                var corner = new Dictionary<int, int> { { s.Tile.tileId, v.Count } };
                for (int ring = 0, from = 0; ring < townRings; ring++)
                    for (int end = round.Count; from < end; from++)
                        foreach (int b in Near(round[from])) if (!corner.ContainsKey(b)) { corner[b] = v.Count + round.Count; round.Add(b); }
                foreach (int i in round)
                {
                    Vector3 p = pl.GetTileCenter(i), n = p.normalized;
                    float cos = Mathf.Clamp(Vector3.Dot(n, up), -1f, 1f), r = Mathf.Acos(cos) / tileWidth;
                    Vector3 way = (n - cos * up).normalized;
                    v.Add(p + n * lift);
                    place.Add(new Vector4(r * Vector3.Dot(way, east), r * Vector3.Dot(way, north), pl[i].WaterCovered ? 0f : 1f, s.Tile.tileId * 7919L % 9973 / 9973f));
                    wind.Add(new Vector4(land.x, land.y, 0f, 0f));
                    c.Add(s.Faction.Color);
                    foreach (int a in Near(i))
                    {
                        if (a < i || !corner.ContainsKey(a)) continue;
                        foreach (int b in Near(i)) if (b > a && corner.ContainsKey(b) && Array.IndexOf(Near(a), b) >= 0) { t.Add(corner[i]); t.Add(corner[a]); t.Add(corner[b]); }
                    }
                }
            }
            Close(d, v, c, place, wind, t);
        }

        // ---------------------------------------------------------------- Mod Settings
        public static void SettingsRows(Listing_Standard list)
        {
            List<RM_WorldEffectDef> all = All;
            if (all.Count == 0) { list.Label("Planet: living effects (lava, aurora, lights of towns...) need RimWorld 1.7."); return; }
            RM_BiomesSettings.worldEffectStrength = list.SliderLabeled("Planet: strength of all living effects: "
                + RM_BiomesSettings.worldEffectStrength.ToStringPercent() + " (default 100%)", RM_BiomesSettings.worldEffectStrength, 0f, 1.5f, 0.5f,
                "One strength for the effects below. 0% draws none of them. Takes effect at once.");
            foreach (RM_WorldEffectDef d in all)
            {
                if (d.with != null) continue;
                bool was = On(d), on = was;
                list.CheckboxLabeled("    " + d.LabelCap + " [now]", ref on, d.description + "\n\nIt moves while the game is paused too. Looks only. Default: "
                    + (d.onByDefault ? "on" : "off") + ". Takes effect at once.");
                if (on != was) RM_BiomesSettings.worldEffects[d.defName] = on;
            }
        }

        // ---------------------------------------------------------------- bridge helpers (jawa/static_call)
        /// <summary>A defName with "true" or "false": the switch in Mod Settings. "strength" with a number: the master strength. "only" with
        /// a defName: that effect alone is drawn, or "none", or "" for the switches again. "look" with "longitude,latitude,distance": the camera
        /// stands there, distance in units from the middle of the planet (the ground ends at 1100, the orbit begins at 425). Not saved until the settings are written.</summary>
        public static string Switch(string what, string value)
        {
            if (what == "only") only = value.NullOrEmpty() ? null : value;
            else if (what == "strength") RM_BiomesSettings.worldEffectStrength = float.Parse(value, System.Globalization.CultureInfo.InvariantCulture);
            else if (what == "look")
            {
                float[] x = value.Split(',').Select(p => float.Parse(p, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
                float lo = x[0] * Mathf.Deg2Rad, la = x[1] * Mathf.Deg2Rad;
                PlanetLayer to = Find.WorldGrid.PlanetLayers.Values.FirstOrDefault(l => l.Def == PlanetLayerDefOf.Orbit);
                bool orbit = to != null && x[2] >= 425f;
                PlanetLayer.Selected = orbit ? to : Find.WorldGrid.Surface;
                WorldCameraDriver cam = Find.WorldCameraDriver;
                cam.JumpTo(new Vector3(Mathf.Cos(la) * Mathf.Sin(lo), Mathf.Sin(la), -Mathf.Cos(la) * Mathf.Cos(lo)));
                cam.RotateSoNorthIsUp(false);
                cam.altitude = orbit ? x[2] - to.ExtraCameraAltitude : x[2];
                AccessTools.Field(typeof(WorldCameraDriver), "desiredAltitude").SetValue(cam, cam.altitude);
            }
            else if (DefDatabase<RM_WorldEffectDef>.GetNamedSilentFail(what) == null) return "no such effect: " + what + ". " + Info();
            else RM_BiomesSettings.worldEffects[what] = bool.Parse(value);
            return Info();
        }

        public static string Info() => "strength=" + RM_BiomesSettings.worldEffectStrength + " only=" + (only ?? "-") + " on="
            + string.Join(",", All.Where(On).Select(d => d.defName)) + " | " + lastBuild + " | drawn "
            + string.Join(", ", drawn.Select(e => e.Key.defName + ":" + e.Value.meshes.Count + "/" + e.Value.triangles));
    }
}
