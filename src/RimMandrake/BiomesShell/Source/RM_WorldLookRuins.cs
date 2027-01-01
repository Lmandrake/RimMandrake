using System;
using System.Collections.Generic;
using System.Reflection;
using Verse;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;

namespace RimMandrake.Biomes
{
    // The Rust Cathedral from orbit: rusty land with many small looted structures. RM_CityRuins.cs says what stands where; this file lays the flat pictures on the globe, as the
    // landforms lie there. Page: design/specs/2026-12-29-world-map-look/CATHEDRAL_SMALL_STRUCTURES.md. The user, 2026-12-31: "The place must look like it is thoroughly looted
    // already with pointless sentries defending nothing at all. [...] And it must remain looking like that." So no picture here may shine.
    public static partial class RM_WorldLooks
    {
        public static int rustQueue = 3509;          // on the ground (3508)
        public static int avenueQueue = 3510;
        public static int ruinQueue = 3511;
        public static int mountQueue = 3512;         // with the landforms, which keep off the city; under the rivers and the roads
        const int RuinGrid = 4;                      // Ruins.dds: 4 x 4 whole structures on its left half, the same 16 in ruins on its right half

        static bool[] ruinsOn;                       // the tiles of the city in the look that is drawn: no crater and no dune lies there
        static string builderFailed;

        /// <summary>A flat picture of this look on the ground. It keeps its own colours: the drawings were made in the light of this look.</summary>
        static Material RuinMaterial(RM_WorldLookTable.Look look, RM_WorldLookTable.Node f, Texture2D tex, int queue)
        {
            Material m = NewMaterial("RM_WorldLookLandform", queue);
            m.SetTexture("_MainTex", tex);
            m.SetVector("_Cut", new Vector4(0f, 1f, f.Num("gain"), 0f));       // w = 0: seen from any height
            Grade(m, look, f);
            return m;
        }

        static void LayFlat(Sheet sh, Globe g, Vector3 up, float wide, float high, float turn, Rect on, Color tone, float alpha, float torn)
        {
            if (sh.Full) sh.Close();
            g.Frame(up, out Vector3 east, out Vector3 north);
            float c = Mathf.Cos(turn * Mathf.Deg2Rad), s = Mathf.Sin(turn * Mathf.Deg2Rad), w = 0.5f * wide * g.tile, h = 0.5f * high * g.tile;
            Vector3 along = (east * c + north * s) * w, down = (east * s - north * c) * h;
            int at = sh.v.Count;
            for (int k = 0; k < 4; k++)
            {
                float u = k == 0 || k == 3 ? 0f : 1f, v = k < 2 ? 0f : 1f;     // the top row of a picture stands at v = 0
                sh.v.Add((up + along * (2f * u - 1f) + down * (2f * v - 1f)) * (g.radius + formLift));
                sh.c.Add(tone);
                sh.a.Add(new Vector4(Mathf.Lerp(on.xMin, on.xMax, u), Mathf.Lerp(on.yMin, on.yMax, v), 0.5f, alpha));
                sh.b.Add(new Vector4(0f, 0f, 1f, torn));
            }
            sh.t.Add(at); sh.t.Add(at + 1); sh.t.Add(at + 2); sh.t.Add(at); sh.t.Add(at + 2); sh.t.Add(at + 3);
        }

        static string BuildRuins(Globe g, RM_WorldLookTable.Look look, Dictionary<BiomeDef, Ground> grounds, List<Triangle> tris, List<LayerSubMesh> mine)
        {
            ruinsOn = null;
            if (!look.Has("ruins")) return "";
            RM_WorldLookTable.Node f = look["ruins"];
            string def = f.Text("biome");
            var city = new bool[g.n];
            for (int i = 0; i < g.n; i++) city[i] = g.biome[i]?.defName == def;
            int hub = RM_WheelHub.Find(g.near, city, out int[] depth);
            if (hub < 0) return "no city, ";
            Picture sheet = Get(look.key, "Ruins", 2), mount = Get(look.key, "RuinsMount", 2), avenue = Get(look.key, "RuinsAvenue", 2);      // 2: no edge of them repeats on the other side
            if (sheet == null || mount == null || avenue == null) return "a city without its pictures, ";
            ruinsOn = city;

            MethodInfo ask = RM_CityDeal.Ask(typeof(PlanetLayer));
            var tiles = new List<RM_CityRuins.Tile>();
            int world = Find.World.info.Seed;
            for (int i = 0; i < g.n; i++)
            {
                if (!city[i] || i == hub) continue;
                bool edge = false;
                foreach (int o in g.near[i]) edge |= !city[o];
                float far = Mathf.Max(1f, g.layer.ApproxDistanceInTiles(i, hub));
                var t = new RM_CityRuins.Tile { id = i, x = g.at[i].x, y = g.at[i].y, z = g.at[i].z, hub = far, belt = RM_CityRuins.Belt(far, edge) };
                try { t.holds = RM_CityDeal.Of(ask, g.layer, i, world, t.belt); }
                catch (Exception e)                  // the map builder threw: the city is drawn from the same rules, and the message names the cause once
                {
                    ask = null;
                    t.holds = RM_CityDeal.Draw(world, i, t.belt);
                    string why = (e.InnerException ?? e).Message;
                    if (builderFailed != why) Log.Warning("[RimMandrake.Biomes] " + RM_CityDeal.Builder + ".Dealt does not answer, the world map draws the Rust Cathedral by its own deal: " + why);
                    builderFailed = why;
                }
                tiles.Add(t);
            }
            Vector3 h = g.at[hub];
            List<RM_CityRuins.Stamp> stamps = RM_CityRuins.Lay(tiles, h.x, h.y, h.z, g.tile);
            float wide = f.Num("mount"), strength = f.Num("strength");

            BuildRust(g, look, f, grounds[g.biome[hub]], tiles, stamps, hub, city, tris, mine);
            var ways = new Sheet(RuinMaterial(look, f, avenue.tex, avenueQueue), mine);
            var ruins = new Sheet(RuinMaterial(look, f, sheet.tex, ruinQueue), mine);
            const float inset = 0.01f;
            foreach (RM_CityRuins.Stamp s in stamps)
            {
                var up = new Vector3((float)s.x, (float)s.y, (float)s.z);
                var tone = new Color((float)s.r, (float)s.g, (float)s.b);
                bool way = s.cell == RM_CityRuins.Avenue;
                Rect on = way ? new Rect(0f, 0f, 1f, 1f)
                    : new Rect((s.cell % RuinGrid + inset + (s.ruined ? RuinGrid : 0)) / (2f * RuinGrid), (s.cell / RuinGrid + inset) / RuinGrid, (1f - 2f * inset) / (2f * RuinGrid), (1f - 2f * inset) / RuinGrid);
                LayFlat(way ? ways : ruins, g, up, (float)s.wide, (float)s.high, (float)s.turn, on, tone, (float)s.alpha * strength, way ? 2f : s.ruined ? 1f : 0f);
            }
            ways.Close(); ruins.Close();
            var great = new Sheet(RuinMaterial(look, f, mount.tex, mountQueue), mine);
            LayFlat(great, g, h, wide, wide, 0f, new Rect(0f, 0f, 1f, 1f), Color.white, strength, 0f);
            great.Close();
            return "a looted city round tile " + hub + " of " + stamps.Count + " small pictures (" + (ask != null ? "the map builder says what each tile holds" : "our own deal") + "), ";
        }

        // The rust itself: darker round the hub, more orange at the border, its streets calmer, with patches of bare iron and of blown dust, and a soft shade where ruins stand thick.
        static void BuildRust(Globe g, RM_WorldLookTable.Look look, RM_WorldLookTable.Node f, Ground ground, List<RM_CityRuins.Tile> tiles, List<RM_CityRuins.Stamp> stamps, int hub, bool[] city, List<Triangle> tris, List<LayerSubMesh> mine)
        {
            Material m = NewMaterial("RM_WorldLookRust", rustQueue);
            m.SetVector("_Land", new Vector4(ground.shown.r, ground.shown.g, ground.shown.b, g.tile * g.radius));
            m.SetVector("_Dust", V(f.Colour("dust"), f.Num("drift")));
            m.SetVector("_Iron", new Vector4(f.Num("iron"), f.Num("calm"), 0f, 0f));
            Grade(m, look);

            var cover = new float[g.n];              // how much of a tile lies under pictures
            foreach (RM_CityRuins.Stamp s in stamps) if (s.cell != RM_CityRuins.Avenue) cover[s.tile] += 0.69f * (float)(s.wide * s.wide * s.alpha);      // a picture fills 0.6 of its square, a tile is 0.87 of one
            cover[hub] = 1f;
            var tone = new Vector3[g.n];
            foreach (RM_CityRuins.Tile t in tiles) { RM_CityRuins.Tone(t, out double r, out double gr, out double b); tone[t.id] = new Vector3((float)r, (float)gr, (float)b); }
            tone[hub] = new Vector3(0.80f, 0.80f, 0.84f);
            var at = new Vector4[g.n];
            for (int i = 0; i < g.n; i++)
            {
                if (!city[i]) continue;
                float sum = 0f;
                foreach (int o in g.near[i]) sum += Mathf.Min(1f, cover[o]);
                float thick = 0.5f * Mathf.Min(1f, cover[i]) + 0.5f * sum / Mathf.Max(1, g.near[i].Length);
                Vector3 c = tone[i] * (1f - f.Num("shade") * Mathf.Clamp01(1.5f * thick - 0.25f));
                at[i] = new Vector4(c.x, c.y, c.z, 1f);
            }
            for (int i = 0; i < g.n; i++)            // beyond the border: the tone of the land beside it, with no share
            {
                if (city[i]) continue;
                Vector4 sum = Vector4.zero; int k = 0;
                foreach (int o in g.near[i]) if (city[o]) { sum += at[o]; k++; }
                if (k > 0) at[i] = new Vector4(sum.x / k, sum.y / k, sum.z / k, 0f);
            }
            var sh = new Sheet(m, mine);
            foreach (Triangle t in tris)
            {
                if (!city[t.a] && !city[t.b] && !city[t.c]) continue;
                if (sh.Full) sh.Close();
                for (int i = 0; i < 3; i++)
                {
                    Corner q = i == 0 ? t.x : i == 1 ? t.y : t.z;
                    sh.t.Add(sh.v.Count);
                    sh.v.Add(q.p * (g.radius + formLift));
                    sh.c.Add(Color.white);
                    sh.a.Add(at[t.a] * q.s0 + at[t.b] * q.s1 + at[t.c] * q.s2);
                    sh.b.Add(Vector4.zero);
                }
            }
            sh.Close();
        }
    }
}
