using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.Biomes
{
    // The Scald boils, the Grey Sea is milk over a bed of salt, and panes of stained glass float under the water of the Twilight Sea, on the globe (his words, 2026-12-29: "Research if there's a way to make the Scald look
    // boiling on the worldmap", "make the Grey Sea look more milky pale and even have crystalization showing through the waters").
    // Page: design/specs/2026-12-29-world-sea-looks/boundary.md.
    //
    // RM_WorldLook appends these meshes to the surface terrain layer, as it does its films and swirls, so they are built again whenever
    // the planet redraws and always follow the biome of each tile. The pictures are not textures: they are GLSL shaders of ours
    // (TerminalBiomes/1.7/Shaders), which RimWorld 1.7 compiles from a mod's Shaders folder. RimWorld 1.6 cannot, and draws neither look.
    //
    // The clock is the real one, not the game's: the game's stands still while it is paused, and the globe is mostly looked at paused.
    [StaticConstructorOnStartup]   // it holds Materials
    public static class RM_WorldSeaLooks
    {
        public static string boilBiomes = "RM_TheScald";      // comma separated
        public static string milkBiomes = "RM_GreySea";
        public static string paneBiomes = "RM_TwilightSea";
        // The panes of the Twilight Sea: from the middle of one pane to the next, in tiles; half the width of a lead; share of places that hold a
        // light well and no pane; width of one piece of glass in tiles. Then: how deep the glass lies under the water; how much of the sea it
        // hides; strength of the colours.
        public static string panes = "7.2,0.05,0.12,1.8";
        public static string paneLight = "1.4,0.75,1.22";
        public static float reachTiles = 4f;                  // vColor.r reaches 1 at this distance from the coast
        public static float waterLift = 0.004f;               // over the sea films, which write depth at +0.003; under hills (+0.005)
        public static float steamLift = 0.0045f;
        public static int waterQueue = 3504;                  // over the sea films (3502, 3503)
        public static int steamQueue = 3507;                  // over the border blend (3505), under hills (3510): the peaks stand out of the steam
        public static float clockSpeed = 1f;
        public static float clockHold = -1f;                  // 0 or more: the clock stands at this second (for a picture)
        public const float ClockTurn = 7200f;                        // the clock starts again after two hours: a large number would lose its fine steps

        /// <summary>The clock of everything that moves on the globe, in seconds.</summary>
        public static float Now => clockHold >= 0f ? clockHold : (Time.realtimeSinceStartup * clockSpeed) % ClockTurn;

        static readonly int ClockId = Shader.PropertyToID("_RMTime");
        // One material for each shader and each look of the world map: a painted look brings its own colours. A material lives until Forget,
        // because the old meshes are drawn until the planet has its new ones.
        sealed class Moving { public string shader; public Material mat; }
        static readonly Dictionary<string, Moving> moving = new Dictionary<string, Moving>();

        /// <summary>A shader of ours by its ShaderDef, or null on RimWorld 1.6.</summary>
        public static Shader Ours(string name)
        {
            return VersionControl.CurrentMajor > 1 || VersionControl.CurrentMinor >= 7 ? ShaderDatabase.LoadShader("World/" + name) : null;
        }

        static Material Mat(string shader, int queue, string part, params string[][] fields)
        {
            Shader sh = Ours(shader);
            if (sh == null) return null;
            RM_WorldLookTable.Look look = RM_WorldLooks.Chosen();
            string key = shader + "/" + (look?.key ?? RM_WorldLooks.Today);
            if (!moving.TryGetValue(key, out Moving m)) moving[key] = m = new Moving { shader = shader, mat = new Material(sh) };
            m.mat.renderQueue = queue;
            if (look != null) foreach (string[] f in fields) m.mat.SetVector(f[0], RM_WorldLooks.V(look[part].Colour(f[1]), look[part].Num(f[2])));
            return m.mat;
        }

        public static Material lookSea;                       // the sea of the chosen look (RM_WorldLooks): its surf moves where the sea boils

        public static bool Boils(BiomeDef b) => b != null && Array.IndexOf(boilBiomes.Replace(" ", "").Split(','), b.defName) >= 0;

        /// <summary>Once per drawn frame of the planet, before its layers are drawn.</summary>
        static void DrawPrefix()
        {
            float now = Now;
            if (lookSea != null) lookSea.SetFloat(ClockId, now);
            foreach (Moving m in moving.Values)
            {
                float strength = m.shader == Steam ? RM_BiomesSettings.worldScaldSteam : m.shader == Milk ? RM_BiomesSettings.worldGreyMilkStrength : 1f;
                m.mat.SetFloat(ClockId, now);
                m.mat.color = new Color(1f, 1f, 1f, strength);
            }
        }
        const string Boil = "RM_WorldScaldBoil", Steam = "RM_WorldScaldSteam", Milk = "RM_WorldGreyMilk", Glass = "RM_WorldTwilightPanes";

        public static void Patch(Harmony h)
        {
            h.Patch(AccessTools.Method(typeof(WorldRenderer), nameof(WorldRenderer.DrawWorldLayers)),
                prefix: new HarmonyMethod(typeof(RM_WorldSeaLooks), nameof(DrawPrefix)));
        }

        /// <summary>Forget the materials, so that a changed tunable takes effect (RM_WorldLook.Set).</summary>
        public static void Forget()
        {
            foreach (Moving m in moving.Values) if (m.mat != null) UnityEngine.Object.Destroy(m.mat);
            moving.Clear();
        }

        public static string BuildScald(PlanetLayer pl, List<LayerSubMesh> mine)
        {
            Material water = Mat(Boil, waterQueue, "boil", new[] { "_Trough", "trough", "coastCover" }, new[] { "_Water", "water", "cover" },
                new[] { "_Swell", "swell", "cover" }, new[] { "_Foam", "foam", "foamStrength" });
            Material air = Mat(Steam, RM_WorldLooks.Chosen() != null ? RM_WorldLooks.steamQueue : steamQueue, "boil",    // over the ground of a chosen look
                new[] { "_Lit", "steam", "steamStrength" }, new[] { "_Shade", "steamShade", "steamAtCoast" });
            return water == null || air == null ? "boil: needs RimWorld 1.7" : "boil: " + Build(pl, mine, boilBiomes, water, air);
        }

        public static string BuildGrey(PlanetLayer pl, List<LayerSubMesh> mine)
        {
            Material water = Mat(Milk, waterQueue, null);
            if (water == null) return "milk: needs RimWorld 1.7";
            foreach (string bed in new[] { "SaltMounds", "SaltCrystals" })      // the crust on the bed of the sea
            {
                Texture2D salt = ContentFinder<Texture2D>.Get("World/RM_SeaBeds/" + bed, false);
                if (salt == null) return "milk: no picture World/RM_SeaBeds/" + bed;
                water.SetTexture("_" + bed, salt);
            }
            return "milk: " + Build(pl, mine, milkBiomes, water, null);
        }

        public static string BuildTwilight(PlanetLayer pl, List<LayerSubMesh> mine)
        {
            Material water = Mat(Glass, waterQueue, null);
            if (water == null) return "glass: needs RimWorld 1.7";
            water.SetVector("_Panes", Four(panes));
            water.SetVector("_Glass", Four(paneLight));
            return "glass: " + Build(pl, mine, paneBiomes, water, null);
        }

        static Vector4 Four(string list)
        {
            string[] s = list.Split(',');
            var v = Vector4.zero;
            for (int i = 0; i < s.Length && i < 4; i++) v[i] = float.Parse(s[i], System.Globalization.CultureInfo.InvariantCulture);
            return v;
        }

        static string Build(PlanetLayer pl, List<LayerSubMesh> mine, string biomes, Material water, Material air)
        {
            var sw = System.Diagnostics.Stopwatch.StartNew();
            var names = new HashSet<string>();
            foreach (string n in biomes.Split(',')) names.Add(n.Trim());
            Func<int, bool> wet = i => { BiomeDef b = pl[i].PrimaryBiome; return b != null && b.isWaterBiome; };
            var tiles = new List<int>();
            var here = new HashSet<int>();
            Vector3 mean = Vector3.zero;
            for (int i = 0; i < pl.TilesCount; i++)
            {
                BiomeDef b = pl[i].PrimaryBiome;
                if (b == null || !names.Contains(b.defName)) continue;
                tiles.Add(i);
                here.Add(i);
                mean += pl.GetTileCenter(i);
            }
            if (tiles.Count == 0) return "0 tiles";
            RM_WorldLook.CoastField cf = RM_WorldLook.BuildCoastField(pl, wet, reachTiles);
            // one flat frame for the whole sea, its second axis to the north: the pictures of the bed are lit from the north-west
            Vector3 up = mean.sqrMagnitude > 1e-6f ? mean.normalized : Vector3.up;
            Vector3 east = Vector3.Cross(Mathf.Abs(up.y) < 0.95f ? Vector3.up : Vector3.right, up).normalized;
            Vector3 north = Vector3.Cross(up, east).normalized;
            // TileSpacingOf is the root of a tile's area; the centre-to-centre width of a hex is 1.7320508 / 1.612 of it
            float width = cf.tileSpacing * (1.7320508f / 1.612f);
            Func<Vector3, Vector3> uv = p => new Vector3(Vector3.Dot(p, east) / width, Vector3.Dot(p, north) / width, 0f);
            Func<Vector3, float> off = p => cf.coast.Contains(p) || cf.coast.Count == 0 ? (cf.coast.Count == 0 ? 1f : 0f) : Mathf.Clamp01(cf.distTiles(p) / reachTiles);

            var verts = new List<Vector3>();
            var nbs = new List<PlanetTile>();
            var nbVerts = new List<List<Vector3>>();
            var shore = new HashSet<int>();       // the tiles round the sea: the steam drifts over them and is gone at their far side
            var edge = new Dictionary<Vector3, float>();      // the corners of the sea and its share there
            LayerSubMesh sea = null, sky = null;
            float windSign = 0f;
            foreach (int i in tiles)
            {
                pl.GetTileVertices(i, verts);
                if (verts.Count < 3) continue;
                Vector3 center = pl.GetTileCenter(i);
                if (windSign == 0f) windSign = Mathf.Sign(Vector3.Dot(Vector3.Cross(verts[1] - verts[2], verts[0] - verts[2]), center));
                pl.GetTileNeighbors(i, nbs);
                while (nbVerts.Count < nbs.Count) nbVerts.Add(new List<Vector3>());
                for (int k = 0; k < nbs.Count; k++)
                {
                    pl.GetTileVertices(nbs[k].tileId, nbVerts[k]);
                    if (!here.Contains(nbs[k].tileId)) shore.Add(nbs[k].tileId);
                }
                var dist = new float[verts.Count];
                var share = new float[verts.Count];
                for (int j = 0; j < verts.Count; j++)
                {
                    dist[j] = off(verts[j]);
                    int total = 1, same = 1;      // where two seas meet the look fades across the line; at the land it runs up to the coast
                    for (int k = 0; k < nbs.Count; k++)
                    {
                        if (!wet(nbs[k].tileId) || !nbVerts[k].Contains(verts[j])) continue;
                        total++;
                        if (here.Contains(nbs[k].tileId)) same++;
                    }
                    share[j] = (float)same / total;
                    edge[verts[j]] = share[j];
                }
                Room(ref sea, water, mine);
                Emit(sea, verts, center, dist, share, off(center), 1f, waterLift, uv, windSign, off);
                if (air == null) continue;
                Room(ref sky, air, mine);
                for (int j = 0; j < share.Length; j++) share[j] = 1f;
                Emit(sky, verts, center, dist, share, off(center), 1f, steamLift, uv, windSign, off);
            }
            // The ground of a painted look has a ragged coast, which draws back from the corners of a land tile. The water runs on under the land there,
            // or the bare sea of the look shows as a flat wedge. The ground lies over it (RM_WorldLooks.groundQueue). Today's look has no such coast.
            if (RM_WorldLooks.Chosen() != null) foreach (int i in shore)
            {
                if (wet(i)) continue;
                pl.GetTileVertices(i, verts);
                if (verts.Count < 3) continue;
                var share = new float[verts.Count];
                for (int j = 0; j < verts.Count; j++) edge.TryGetValue(verts[j], out share[j]);
                Room(ref sea, water, mine);
                Emit(sea, verts, pl.GetTileCenter(i), new float[verts.Count], share, 0f, 1f, waterLift, uv, windSign, null);
            }
            if (air != null)
            {
                var touch = new HashSet<Vector3>();
                foreach (int i in tiles) { pl.GetTileVertices(i, verts); foreach (Vector3 v in verts) touch.Add(v); }
                foreach (int i in shore)
                {
                    pl.GetTileVertices(i, verts);
                    if (verts.Count < 3) continue;
                    var dist = new float[verts.Count];
                    var share = new float[verts.Count];
                    float sum = 0f;
                    for (int j = 0; j < verts.Count; j++)
                    {
                        dist[j] = wet(i) ? off(verts[j]) : 0f;
                        share[j] = touch.Contains(verts[j]) ? 1f : 0f;
                        sum += share[j];
                    }
                    Room(ref sky, air, mine);
                    Emit(sky, verts, pl.GetTileCenter(i), dist, share, wet(i) ? off(pl.GetTileCenter(i)) : 0f, sum / verts.Count, steamLift, uv, windSign, null);
                }
            }
            return tiles.Count + " tiles" + (air != null ? " and " + shore.Count + " shore tiles" : "") + ", " + sw.ElapsedMilliseconds + " ms";
        }

        static void Room(ref LayerSubMesh sm, Material mat, List<LayerSubMesh> mine)
        {
            if (sm != null && sm.verts.Count <= 38000) return;
            sm = new LayerSubMesh(new Mesh(), mat);
            mine.Add(sm);
        }

        // centre, a ring half way out, the corners. A tile of the look itself (off given) is as strong half way out as at its centre.
        static void Emit(LayerSubMesh sm, List<Vector3> corners, Vector3 center, float[] dist, float[] share, float centerDist, float centerShare,
                         float lift, Func<Vector3, Vector3> uv, float windSign, Func<Vector3, float> off)
        {
            int b = sm.verts.Count, n = corners.Count;
            Point(sm, center, centerDist, centerShare, lift, uv);
            for (int j = 0; j < n; j++)
            {
                Vector3 p = (center + corners[j]) * 0.5f;
                Point(sm, p, off != null ? off(p) : (centerDist + dist[j]) * 0.5f, off != null ? centerShare : (centerShare + share[j]) * 0.5f, lift, uv);
            }
            for (int j = 0; j < n; j++) Point(sm, corners[j], dist[j], share[j], lift, uv);
            for (int j = 0; j < n; j++)
            {
                int k = (j + 1) % n, m0 = b + 1 + j, m1 = b + 1 + k, o0 = b + 1 + n + j, o1 = b + 1 + n + k;
                RM_WorldLook.Tri(sm, b, m0, m1, center, windSign);
                RM_WorldLook.Tri(sm, m0, o0, o1, center, windSign);
                RM_WorldLook.Tri(sm, m0, o1, m1, center, windSign);
            }
        }

        static void Point(LayerSubMesh sm, Vector3 p, float dist, float share, float lift, Func<Vector3, Vector3> uv)
        {
            sm.verts.Add(p + p.normalized * lift);
            sm.uvs.Add(uv(p));
            sm.colors.Add(new Color32((byte)Mathf.RoundToInt(dist * 255f), 255, 255, (byte)Mathf.RoundToInt(share * 255f)));
        }

        // ---------------------------------------------------------------- bridge helper (jawa/static_call)
        /// <summary>"boil", "milk", "glass" or "faces", "true" or "false": the Mod Settings switch, and the planet redraws. "clock" with a second
        /// holds the clock there; with -1 it runs.</summary>
        public static string Switch(string look, string value)
        {
            if (look == "clock") { clockHold = float.Parse(value, System.Globalization.CultureInfo.InvariantCulture); return "clock " + (clockHold >= 0f ? "held at " + clockHold : "runs"); }
            bool on = bool.Parse(value);
            if (look == "boil") RM_BiomesSettings.worldScaldBoils = on;
            else if (look == "milk") RM_BiomesSettings.worldGreyMilk = on;
            else if (look == "glass") RM_BiomesSettings.worldTwilightGlass = on;
            else if (look == "faces") { RM_BiomesSettings.worldSeaFaces = on; RM_WorldTerrainShader.ApplySeaFaces(); }
            else return "no look " + look + " (boil, milk, glass, faces, clock)";
            RM_BiomesMod.Instance?.WriteSettings();
            return look + " " + (on ? "on" : "off") + "; the planet redraws";
        }
    }
}
