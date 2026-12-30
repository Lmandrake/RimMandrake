using System;
using System.Collections.Generic;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.Biomes
{
    // The rivers and roads of the chosen look (RM_WorldLooks). A path runs from the middle of one side of a tile to the middle of another
    // in a curve, and the whole curve is moved a little by the noise of the place: it bends, and it still meets its neighbour, because both
    // tiles move the shared point by the same amount. The strip carries the place across the path; RM_WorldLookPath.frag.glsl draws the
    // soft edge, the bank and the water. Every mesh is drawn twice, first as the bank, then as the path, so no bank lies on a crossing.
    // Links are read and never written.
    public static class RM_WorldLookPaths
    {
        public static float lift = 0.03f;
        public static int riverQueue = 3520, roadQueue = 3540;       // the queues of the game's own rivers and roads
        const int Steps = 18, HalfSteps = 12;

        struct Link { public int to; public float wide; public float[] colour; }

        public static string Build(RM_WorldLooks.Globe g, List<LayerSubMesh> mine)
        {
            var rivers = new Dictionary<int, List<Link>>();
            var roads = new Dictionary<int, List<Link>>();
            RM_WorldLookTable.Node rn = g.look["rivers"], dn = g.look["roads"];
            for (int i = 0; i < g.n; i++)
            {
                if (!(g.layer[i] is SurfaceTile t)) continue;
                if (t.potentialRivers != null) foreach (SurfaceTile.RiverLink r in t.potentialRivers) Add(rivers, i, r.neighbor.tileId, r.river?.defName, g.look.riverKind, r.river?.widthOnWorld ?? 0f);
                if (t.potentialRoads != null) foreach (SurfaceTile.RoadLink r in t.potentialRoads) Add(roads, i, r.neighbor.tileId, r.road?.defName, g.look.roadKind, 0f);
            }
            Draw(g, mine, rivers, rn, true, riverQueue);
            Draw(g, mine, roads, dn, false, roadQueue);
            return rivers.Count + " river tiles, " + roads.Count + " road tiles";
        }

        static void Add(Dictionary<int, List<Link>> all, int a, int b, string kind, Dictionary<string, RM_WorldLookTable.Node> kinds, float worldWidth)
        {
            RM_WorldLookTable.Node k = kind != null && kinds.TryGetValue(kind, out RM_WorldLookTable.Node n) ? n : null;
            // a river or road of another mod: a middling width
            float wide = k != null ? k.Num("width") : worldWidth > 0f ? Mathf.Clamp(worldWidth * 0.12f, 0.04f, 0.25f) : 0.05f;
            One(all, a, new Link { to = b, wide = wide, colour = k?.Colour("colour") });
            One(all, b, new Link { to = a, wide = wide, colour = k?.Colour("colour") });
        }

        static void One(Dictionary<int, List<Link>> all, int at, Link l)
        {
            if (!all.TryGetValue(at, out List<Link> list)) all[at] = list = new List<Link>();
            foreach (Link x in list) if (x.to == l.to) return;       // the game keeps a link on both of its tiles
            list.Add(l);
        }

        static void Draw(RM_WorldLooks.Globe g, List<LayerSubMesh> mine, Dictionary<int, List<Link>> all, RM_WorldLookTable.Node node, bool river, int queue)
        {
            if (all.Count == 0) return;
            var bank = new RM_WorldLooks.Sheet(PathMaterial(g, node, true, queue), mine);
            var body = new RM_WorldLooks.Sheet(PathMaterial(g, node, false, queue + 1), mine);
            float bend = node.Num("bend"), reach = node.Num("bankWidth");
            float[] plain = node.Colour("colour");
            int seed = river ? 1 : 11;
            var pts = new List<Vector3>();
            var turn = new Vector3[2];               // the way the curve runs at its first and at its last point
            foreach (KeyValuePair<int, List<Link>> kv in all)
            {
                int t = kv.Key;
                List<Link> ls = kv.Value;
                ls.Sort((x, y) => x.wide != y.wide ? y.wide.CompareTo(x.wide) : x.to.CompareTo(y.to));
                Vector3 c = g.at[t];
                Func<int, Link, float[]> colour = (tile, l) => l.colour ?? (river && g.biome[tile] != null && g.look.riverOver.TryGetValue(g.biome[tile].defName, out float[] o) ? o : plain);
                Func<Link, Vector3> side = l => (c + g.at[l.to]) * 0.5f;
                if (ls.Count == 1)
                {
                    Vector3 m = side(ls[0]);
                    Curve(pts, turn, m, (m + c) * 0.5f, c, HalfSteps);
                    Strip(g, bank, body, pts, turn, bend, seed, reach, ls[0].wide, ls[0].wide, Mix(colour(t, ls[0]), colour(ls[0].to, ls[0])), colour(t, ls[0]), colour(t, ls[0]), true, river, g.sea[t]);
                    continue;
                }
                Vector3 a = side(ls[0]), b = side(ls[1]);
                Curve(pts, turn, a, c, b, Steps);
                Vector3 joint = (a + 2f * c + b) * 0.25f;
                Strip(g, bank, body, pts, turn, bend, seed, reach, ls[0].wide, ls[1].wide, Mix(colour(t, ls[0]), colour(ls[0].to, ls[0])), colour(t, ls[0]), Mix(colour(t, ls[1]), colour(ls[1].to, ls[1])), false, river, g.sea[t]);
                for (int i = 2; i < ls.Count; i++)
                {
                    Vector3 m = side(ls[i]);
                    Curve(pts, turn, m, (m + c) * 0.5f, joint, HalfSteps);
                    Strip(g, bank, body, pts, turn, bend, seed, reach, ls[i].wide, ls[i].wide, Mix(colour(t, ls[i]), colour(ls[i].to, ls[i])), colour(t, ls[i]), colour(t, ls[0]), false, river, g.sea[t]);
                }
            }
            bank.Close();
            body.Close();
        }

        static Material PathMaterial(RM_WorldLooks.Globe g, RM_WorldLookTable.Node n, bool bank, int queue)
        {
            Material m = RM_WorldLooks.NewMaterial("RM_WorldLookPath", queue);
            m.SetVector("_Tile", new Vector4(g.tile * g.radius, bank ? 1f : 0f, n.Num("least"), n.Num("faint")));
            m.SetVector("_Bank", RM_WorldLooks.V(n.Colour("bank"), n.Num("bankStrength")));
            m.SetVector("_Body", new Vector4(n.Num("strength"), n.Num("wander"), n.Num("vary"), n.Num("middle")));
            m.SetVector("_Wear", new Vector4(n.Num("worn", 0f), n.Num("soft"), n.Num("bankWidth"), 0f));
            RM_WorldLooks.Grade(m, g.look, n);
            return m;
        }

        static float[] Mix(float[] a, float[] b) => new[] { (a[0] + b[0]) * 0.5f, (a[1] + b[1]) * 0.5f, (a[2] + b[2]) * 0.5f };

        static void Curve(List<Vector3> pts, Vector3[] turn, Vector3 a, Vector3 b, Vector3 c, int steps)
        {
            turn[0] = b - a; turn[1] = c - b;
            pts.Clear();
            for (int i = 0; i < steps; i++)
            {
                float s = i / (steps - 1f), r = 1f - s;
                pts.Add(r * r * a + 2f * s * r * b + s * s * c);
            }
        }

        static Vector3 Moved(RM_WorldLooks.Globe g, Vector3 p, float bend, int seed)
        {
            Vector3 up = p.normalized, away, across;
            g.Frame(up, out away, out across);
            Vector3 q = p / (g.tile * 0.55f), r = p / (g.tile * 0.2f);
            float x = RM_PlaceNoise.At(q.x, q.y, q.z, seed) + 0.35f * RM_PlaceNoise.At(r.x, r.y, r.z, seed + 2);
            float y = RM_PlaceNoise.At(q.x, q.y, q.z, seed + 1) + 0.35f * RM_PlaceNoise.At(r.x, r.y, r.z, seed + 3);
            return p + (away * x + across * y) * (bend * g.tile);
        }

        static void Strip(RM_WorldLooks.Globe g, RM_WorldLooks.Sheet bank, RM_WorldLooks.Sheet body, List<Vector3> pts, Vector3[] turn, float bend, int seed, float reach, float w0, float w1,
                          float[] c0, float[] cm, float[] c1, bool end, bool river, bool sea)
        {
            if (bank.Full) { bank.Close(); body.Close(); }
            int n = pts.Count, at = bank.v.Count;
            var p = new Vector3[n];
            for (int i = 0; i < n; i++) p[i] = Moved(g, pts[i], bend, seed);
            for (int i = 0; i < n; i++)
            {
                float s = i / (n - 1f), half = Mathf.Lerp(w0, w1, s) * 0.5f, strong = 1f;
                if (river && sea) { half *= 1f + 0.9f * s; strong = end ? 1f - Mathf.Clamp01(s * 1.3f) : 0f; }      // the mouth opens and is gone in the sea
                else if (river && end) half *= 1f - 0.88f * s;                                                       // the head starts thin
                else if (end) strong = 1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.35f, 1f, s));                // a road that ends is lost in the ground, not cut
                float[] a = s < 0.5f ? c0 : cm, b = s < 0.5f ? cm : c1;
                float k = s < 0.5f ? s * 2f : s * 2f - 1f;
                Color32 col = new Color(Mathf.Lerp(a[0], b[0], k), Mathf.Lerp(a[1], b[1], k), Mathf.Lerp(a[2], b[2], k), 1f);
                // At an end the way comes from the link, not from the last step: two tiles then cut their strips along one line, and no
                // wedge of ground shows where they meet.
                Vector3 step = i == 0 ? turn[0] * 0.02f : turn[1] * 0.02f;
                Vector3 along = i > 0 && i < n - 1 ? p[i + 1] - p[i - 1] : Moved(g, pts[i] + step, bend, seed) - Moved(g, pts[i] - step, bend, seed), up = p[i].normalized, side = Vector3.Cross(up, along).normalized;
                float outTo = half * 1.5f + reach + 0.10f;
                for (int k2 = -1; k2 <= 1; k2 += 2)
                {
                    Vector3 v = (p[i] + side * (outTo * k2 * g.tile)) * (g.radius + lift);
                    var place = new Vector4(outTo * k2, half, strong, 0f);
                    bank.v.Add(v); bank.c.Add(col); bank.a.Add(place); bank.b.Add(Vector4.zero);
                    body.v.Add(v); body.c.Add(col); body.a.Add(place); body.b.Add(Vector4.zero);
                }
                if (i == n - 1) break;
                int q = at + i * 2;
                foreach (RM_WorldLooks.Sheet sh in new[] { bank, body })
                {
                    sh.t.Add(q); sh.t.Add(q + 1); sh.t.Add(q + 3);
                    sh.t.Add(q); sh.t.Add(q + 3); sh.t.Add(q + 2);
                }
            }
        }
    }
}
