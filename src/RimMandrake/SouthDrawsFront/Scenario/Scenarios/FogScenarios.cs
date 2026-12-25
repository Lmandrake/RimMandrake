// A large plant beside unexplored rock (owner, 2026-12-25): the fog leaves out the plant's outline and nothing else, a plant that
// stands in the fog leaves no trace, and the crown over the mountain has the light of the open ground. The meshes are the real
// CrownsOverFog's; what the shaders make of them is computed here by the lines of the shaders.
using System;
using System.Collections.Generic;
using RimMandrake.SouthDrawsFront;
using UnityEngine;
using Verse;
using C = RimMandrake.SouthDrawsFront.CrownsOverFogKernel;
using K = RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel;

public static partial class Scenarios
{
    const float FogY = 34 * Layer;
    static readonly Color32[] Wind = { new Color32(255, 255, 255, 0), new Color32(255, 255, 255, 200), new Color32(255, 255, 255, 200), new Color32(255, 255, 255, 0) };

    class Grove
    {
        public readonly Map map = new Map(100);
        public readonly Material mat = new Material { name = "tree", mainTexture = new Texture(), shader = ShaderDatabase.CutoutPlant };
        readonly RoofDef thick = new RoofDef { isNatural = true, isThickRoof = true };
        readonly ThingDef rock = new ThingDef { defName = "rock", building = new BuildingProperties { isNaturalRock = true }, holdsRoof = true, blockLight = true };

        public Grove()
        {
            Find.CurrentMap = map;
            Find.CameraDriver.CurrentViewRect = new CellRect { minX = 0, maxX = 99, minZ = 0, maxZ = 99 };
        }

        // The mountain: rock under a thick roof; unexplored when asked.
        public Grove Rock(int x0, int x1, int z0, int z1, bool fog)
        {
            for (int x = x0; x <= x1; x++)
                for (int z = z0; z <= z1; z++)
                {
                    int i = z * 100 + x;
                    map.edificeGrid.InnerArray[i] = new Building { def = rock, Map = map, Position = new IntVec3(x, 0, z) };
                    map.roofGrid.roofs[i] = thick;
                    if (fog) map.fogGrid.SetFogged(new IntVec3(x, 0, z));
                }
            return this;
        }

        public Thing Tree(int x, int z, float cells, Material own = null)
        {
            var t = new Thing { Map = map, Position = new IntVec3(x, 0, z) };
            SouthernPlantsOverAnimals.Record(t, new Vector3(x + 0.5f, K.PlantAltitude(15, 1, x, z, 0.5f, 0.5f, false, 100), z + cells / 2f), new Vector2(cells, cells), own ?? mat, false, null, Wind, 0f, false);
            return t;
        }

        public void Frame()
        {
            Graphics.Drawn.Clear();
            Time.frameCount++;
            CrownsOverFog.DrawPostfix(map);
        }

        public void FogRedrawn(int x, int z) =>
            CrownsOverFog.FogPostfix(new Section { map = map, botLeft = new IntVec3(x / 17 * 17, 0, z / 17 * 17) });

        // How many triangles of the masks (or of the light) lie over a point.
        public int Over(string kind, float x, float z)
        {
            int hits = 0;
            foreach (var (mesh, m) in Graphics.Drawn)
                if (m.name.EndsWith(kind))
                    for (int t = 0; t < mesh.Tris.Count; t += 3)
                        if (Inside(mesh, t, x, z, out _, out _, out _)) hits++;
            return hits;
        }

        // A lamp: its glow falls to nothing over seven cells and does not enter the rock.
        public Grove Lamp(int lx, int lz)
        {
            for (int x = lx - 7; x <= lx + 7; x++)
                for (int z = lz - 7; z <= lz + 7; z++)
                    if (map.edificeGrid.InnerArray[z * 100 + x] == null)
                    {
                        byte g = (byte)(190f * Math.Max(0f, 1f - (float)Math.Sqrt((x - lx) * (x - lx) + (z - lz) * (z - lz)) / 7f));
                        map.glowGrid.glow[z * 100 + x] = new Color32(g, g, g, 0);
                    }
            return this;
        }

        // The correction at a point: what the light gets multiplied by, by RM_PlantRelight.frag; 1 where none lies. of: one plant's.
        public float Relit(float x, float z, float sky, Material of = null)
        {
            foreach (var (mesh, m) in Graphics.Drawn)
                if (m.name.EndsWith("relight") && (of == null || m.name == of.name + " relight"))
                    for (int t = 0; t < mesh.Tris.Count; t += 3)
                        if (Inside(mesh, t, x, z, out float a, out float b, out float c))
                        {
                            int i = mesh.Tris[t], j = mesh.Tris[t + 1], k = mesh.Tris[t + 2];
                            List<Vector4> h = mesh.Uv4[3];
                            C.Light(sky, sky, sky, h[i].x * a + h[j].x * b + h[k].x * c, h[i].y * a + h[j].y * b + h[k].y * c, h[i].z * a + h[j].z * b + h[k].z * c, h[i].w * a + h[j].w * b + h[k].w * c, out float here, out _, out _);
                            C.Light(sky, sky, sky, Mix(mesh, i, j, k, a, b, c, 0), Mix(mesh, i, j, k, a, b, c, 1), Mix(mesh, i, j, k, a, b, c, 2),
                                (mesh.Colors[i].a * a + mesh.Colors[j].a * b + mesh.Colors[k].a * c) / 255f, out float want, out _, out _);
                            return want / here;
                        }
            return 1f;
        }
    }

    static float Mix(Mesh mesh, int i, int j, int k, float a, float b, float c, int channel)
    {
        float Of(Color32 v) => channel == 0 ? v.r : channel == 1 ? v.g : v.b;
        return (Of(mesh.Colors[i]) * a + Of(mesh.Colors[j]) * b + Of(mesh.Colors[k]) * c) / 255f;
    }

    static bool Inside(Mesh mesh, int t, float x, float z, out float a, out float b, out float c)
    {
        Vector3 p = mesh.Verts[mesh.Tris[t]], q = mesh.Verts[mesh.Tris[t + 1]], r = mesh.Verts[mesh.Tris[t + 2]];
        float area = (q.x - p.x) * (r.z - p.z) - (r.x - p.x) * (q.z - p.z);
        b = ((x - p.x) * (r.z - p.z) - (r.x - p.x) * (z - p.z)) / area;
        c = ((q.x - p.x) * (z - p.z) - (x - p.x) * (q.z - p.z)) / area;
        a = 1f - b - c;
        return a > 0f && b > 0f && c > 0f;
    }

    // The fog of the game over a point of an explored cell, 0..1 (SectionLayer_FogOfWar's nine vertices): is there any?
    static bool FogShows(Map map, float x, float z)
    {
        int cx = (int)x, cz = (int)z, sx = x - cx < 0.5f ? -1 : 1, sz = z - cz < 0.5f ? -1 : 1;
        bool F(int a, int b) => map.fogGrid.IsFogged(new IntVec3(a, 0, b));
        return F(cx, cz) || F(cx + sx, cz) || F(cx, cz + sz) || F(cx + sx, cz + sz);
    }

    // Everywhere in the plant's picture where the fog shows, one mask; everywhere else none.
    static bool MaskFits(Grove g, float x0, float x1, float z0, float z1, out string where)
    {
        for (float x = x0 - 1.93f; x < x1 + 2f; x += 0.27f)
            for (float z = z0 - 1.91f; z < z1 + 2f; z += 0.27f)
            {
                bool inside = x > x0 && x < x1 && z > z0 && z < z1;
                int hits = g.Over("fog mask", x, z);
                if (hits != (inside && FogShows(g.map, x, z) ? 1 : 0))
                {
                    where = x + "," + z + " hits " + hits;
                    return false;
                }
            }
        where = "";
        return true;
    }

    static void CrownsBesideFog()
    {
        SouthDrawsFrontSettings.southDrawsFront = SouthDrawsFrontSettings.crownsOverFog = true;

        // The dark corner patches of the mountain's rim (seen live on Steve1, 2026-12-25: a black band half a cell wide across the crowns).
        foreach (int depth in new[] { 200, 250, 325, 1000 })
        {
            float lowPlant = float.MaxValue, lowOverRock = float.MaxValue, highPatch = 0f, lowPatch = float.MaxValue, highNorth = 0f;
            for (int x = 0; x < 48; x++)
            {
                float rock = K.BuildingAltitude(15, 53, depth) + K.BuildingColumn(15, x, depth), patch = rock + K.CornerPatchLift(K.AltInc, true);
                lowPlant = Math.Min(lowPlant, K.PlantAltitude(15, 1, x, 52, 0.5f, 0.5f, false, depth));
                lowOverRock = Math.Min(lowOverRock, patch - rock);
                highPatch = Math.Max(highPatch, patch);
                lowPatch = Math.Min(lowPatch, patch);
                highNorth = Math.Max(highNorth, K.BuildingAltitude(15, 54, depth) + K.BuildingColumn(15, x, depth));
            }
            Check("map " + depth + ": a tree a row south of a mountain is drawn over the dark patches on the rock's corners", lowPlant - highPatch >= SafeSteps * K.DepthStep, "");
            Check("... which without the change lay over a tree " + (depth < 1000 ? 20 : 100) + " rows south",
                K.PlantAltitude(15, 1, 0, depth < 1000 ? 33 : -47, 0.5f, 0.5f, false, depth) < K.BuildingAltitude(15, 53, depth) + K.AltInc, "");
            Check("... and the patches still cover their own rock and the row north of it, under the row's other layers",
                lowOverRock >= SafeSteps * K.DepthStep && lowPatch - highNorth >= SafeSteps * K.DepthStep && highPatch <= K.BuildingAltitude(16, 53, depth) - SafeSteps * K.DepthStep, "");
        }
        Check("another part of a building keeps its height over it", K.CornerPatchLift(0.02f, true) == 0.02f && K.CornerPatchLift(0f, true) == 0f, "");

        foreach (var (side, x0, x1, z0, z1) in new[] { ("north of the tree", 40, 60, 53, 60), ("south of it", 40, 60, 40, 49), ("west of it", 40, 48, 40, 60), ("east of it", 52, 60, 40, 60) })
        {
            var g = new Grove().Rock(x0, x1, z0, z1, true);
            g.Tree(50, 50, 8f);
            g.Frame();
            bool fits = MaskFits(g, 46.5f, 54.5f, 50f, 58f, out string where);
            Check("unexplored rock " + side + ": the fog leaves out the tree's picture wherever it lay over it, and nothing else", fits, where);
        }

        {
            var g = new Grove().Rock(40, 60, 53, 60, true);
            g.Rock(47, 49, 50, 50, true);           // the cell of the hidden tree and its neighbours
            g.Tree(48, 50, 8f);
            g.Frame();
            Check("a tree that stands in the fog leaves no trace over open ground or fog", Graphics.Drawn.Count == 0, Graphics.Drawn.Count.ToString());
            g.Tree(56, 50, 8f);
            g.Frame();
            Check("... and does not hinder the explored tree beside it", g.Over("fog mask", 56.5f, 55.5f) == 1 && g.Over("fog mask", 49f, 55.5f) == 0, "");
        }

        {   // The fog lifts while he looks.
            var g = new Grove().Rock(40, 60, 53, 60, true);
            g.Tree(50, 50, 8f);
            g.Frame();
            int before = g.Over("fog mask", 50.3f, 55.6f);
            for (int x = 40; x <= 60; x++) g.map.fogGrid.Clear(new IntVec3(x, 0, 53));
            for (int x = 40; x <= 60; x++) g.map.fogGrid.Clear(new IntVec3(x, 0, 54));
            g.FogRedrawn(50, 53);
            g.Frame();
            Check("two rows of fog lift: in the same frame the mask covers what is left and no more", before == 1 && MaskFits(g, 46.5f, 54.5f, 50f, 58f, out _), "");
            for (int x = 40; x <= 60; x++) for (int z = 53; z <= 60; z++) g.map.fogGrid.Clear(new IntVec3(x, 0, z));
            g.FogRedrawn(50, 55);
            g.Frame();
            Check("... all of it lifts: no mask is left", g.Over("fog mask", 50.3f, 56.6f) == 0, "");
        }

        {   // Off, and out of view.
            var g = new Grove().Rock(40, 60, 53, 60, true);
            g.Tree(50, 50, 8f);
            SouthDrawsFrontSettings.crownsOverFog = false;
            g.Frame();
            Check("switched off: nothing is drawn", Graphics.Drawn.Count == 0, "");
            SouthDrawsFrontSettings.crownsOverFog = true;
            Find.CameraDriver.CurrentViewRect = new CellRect { minX = 0, maxX = 20, minZ = 0, maxZ = 20 };
            g.Frame();
            Check("a grove out of view costs no draw", Graphics.Drawn.Count == 0, "");
            Find.CameraDriver.CurrentViewRect = new CellRect { minX = 0, maxX = 99, minZ = 0, maxZ = 99 };
            var open = new Grove();
            open.Tree(50, 50, 8f);
            open.Frame();
            Check("a grove with no mountain near draws nothing more", Graphics.Drawn.Count == 0, "");
        }

        {   // Depth and order: over the fog, under the next layer, and drawn before the fog but after every layer under it.
            var g = new Grove().Rock(40, 60, 53, 60, true);
            g.Tree(50, 50, 8f);
            g.Frame();
            bool depth = true, order = true, queue = true;
            foreach (var (mesh, m) in Graphics.Drawn)
                if (m.name.EndsWith("fog mask"))
                    for (int i = 0; i < mesh.Verts.Count; i++)
                    {
                        float lifted = mesh.Verts[i].y + mesh.Uv4[0][i].z;
                        depth &= lifted > FogY + 0.01f && lifted < FogY + Layer - 0.01f;
                        order &= mesh.Verts[i].y < FogY - 0.001f && mesh.Verts[i].y > FogY - Layer * 0.5f;
                        queue &= m.renderQueue == 3175;
                    }
            Check("the mask hides the fog, not the layer over the fog", depth, "");
            Check("... and is drawn after another mod's dark layer and before the fog (one queue, far to near)", order && queue, "");
        }

        {   // The wind: every vertex of a part moves as that point of the whole printed quad does.
            var g = new Grove().Rock(40, 60, 53, 60, true);
            g.Tree(50, 50, 8f);
            g.Frame();
            float worst = SwayOff(46.5f, 54.5f, 50f, 58f, out int n);
            Check("in the wind each part stays on its plant (within a thousandth of a cell)", n > 0 && worst < 0.001f, n + " vertices, off by " + worst);
        }

        {   // The light over the mountain.
            var g = new Grove().Rock(40, 60, 53, 60, false);
            for (int x = 40; x <= 60; x++) for (int z = 54; z <= 60; z++) g.map.fogGrid.SetFogged(new IntVec3(x, 0, z));
            g.Tree(50, 50, 8f);
            g.Frame();
            float worst = 0f;
            string where = "";
            for (float x = 46.6f; x < 54.5f; x += 0.31f)
                for (float z = 50.1f; z < 58f; z += 0.17f)
                {
                    float lit = GameLight(g.map, x, z) * g.Relit(x, z, 1f);
                    if (Math.Abs(lit - 1f) > worst) { worst = Math.Abs(lit - 1f); where = x + "," + z + " light " + lit; }
                }
            Check("the crown has one light from the open ground over the rock's rim into the fog", worst < 0.02f, where);
            Check("... which without the correction falls by a third over the rim", GameLight(g.map, 50.3f, 55.3f) < 0.65f, GameLight(g.map, 50.3f, 55.3f).ToString());
            bool nowhere = true;
            for (float z = 50.1f; z < 52f; z += 0.17f) nowhere &= g.Over("relight", 50.3f, z) == 0;
            Check("... and is not touched over open ground", nowhere, "");
        }

        // The bright patch on the walk of the Greentide (rock_on.png, 2026-12-25): a glowing plant stood four cells from some of the
        // trees, and each tree carried the glow of its own root over the whole mountain.
        foreach (var (hour, sky) in new[] { ("day", 0.8f), ("night", 0.05f) })
        {
            var g = new Grove().Rock(30, 70, 53, 66, true).Lamp(46, 48);
            var near = new Material { name = "near the lamp", mainTexture = new Texture(), shader = ShaderDatabase.CutoutPlant };
            var far = new Material { name = "far from it", mainTexture = new Texture(), shader = ShaderDatabase.CutoutPlant };
            g.Tree(48, 49, 9f, near);
            g.Tree(52, 51, 9f, far);        // in the next map section, its crown over the same rock
            g.Frame();
            float edge = 0f, over = 0f, apart = 0f, rim = 0f;
            string w1 = "", w2 = "", w3 = "";
            for (float cx = 43.613f; cx < 57f; cx += 0.5f) rim = Math.Max(rim, GameLight(g.map, cx, 52.471f, sky) * g.Relit(cx, 52.471f, sky));
            for (float x = 48.6019f; x < 52.4f; x += 0.2137f)    // no sample on a line between two triangles
            {
                float was = GameLight(g.map, x, 51.6371f, sky) * g.Relit(x, 51.6371f, sky, near);
                for (float z = 51.6871f; z < 57.9f; z += 0.0503f)
                {
                    float lit = GameLight(g.map, x, z, sky) * g.Relit(x, z, sky, near), other = GameLight(g.map, x, z, sky) * g.Relit(x, z, sky, far);
                    if (Math.Abs(lit - was) > edge) { edge = Math.Abs(lit - was); w1 = x + "," + z + " from " + was + " to " + lit; }
                    if (z > 53f && lit - rim > over) { over = lit - rim; w2 = x + "," + z + " light " + lit + ", the ground before the rock " + rim; }
                    if (Math.Abs(lit - other) > apart) { apart = Math.Abs(lit - other); w3 = x + "," + z + " " + lit + " and " + other; }
                    was = lit;
                }
            }
            Check(hour + ", a lamp before the rock: the crown's light has no edge at the rock", edge < 0.03f, w1);
            Check("... and no part over the rock is brighter than the ground before it", over < 0.01f, w2);
            Check("... two crowns over one place have one light there, whatever stands at their roots", apart < 0.001f, w3);
            float left = (GameLight(g.map, 46.6019f, 57.471f, sky) * g.Relit(46.6019f, 57.471f, sky, near) - sky) / (rim - sky);
            Check("... and five cells into the rock, straight behind the lamp, its light has faded and is not gone", left > 0.2f && left < 0.6f, left + " of it is left");
        }

        {   // The tree stands under the edge of a built roof, the rock behind both.
            var g = new Grove().Rock(30, 70, 53, 66, true);
            for (int x = 40; x <= 50; x++) for (int z = 47; z <= 52; z++) g.map.roofGrid.roofs[z * 100 + x] = new RoofDef();
            g.Tree(50, 51, 9f);
            g.Frame();
            float open = GameLight(g.map, 54.3f, 53.9f) * g.Relit(54.3f, 53.9f, 1f), shade = GameLight(g.map, 46.6f, 53.9f) * g.Relit(46.6f, 53.9f, 1f);
            Check("a tree at the edge of a built roof: over the rock its crown is lit where the ground before the rock is, and shaded where that is",
                open > 0.97f && Math.Abs(shade - (1f - 100f / 255f)) < 0.03f, open + " and " + shade);
        }

        {   // Another mod's dark over the plants (a queue under the light's, or the fog's own): the correction multiplies what is there.
            var g = new Grove().Rock(40, 60, 53, 60, false);
            g.Tree(50, 50, 8f);
            g.Frame();
            bool after = false, all = true;
            foreach (var (_, m) in Graphics.Drawn)
                if (m.name.EndsWith("relight")) { after = true; all &= m.renderQueue == 3101; }
            Check("the light's correction is laid straight after the light, so another mod's dark under it or over it is as deep over the rock", after && all, "");
        }

        {   // The rock is mined and its roof falls in with no change of the fog: only the light is drawn anew.
            var g = new Grove().Rock(40, 60, 53, 60, false);
            g.Tree(50, 50, 8f);
            g.Frame();
            int before = g.Over("relight", 50.3f, 55.3f);
            for (int x = 40; x <= 60; x++)
                for (int z = 53; z <= 60; z++)
                {
                    g.map.edificeGrid.InnerArray[z * 100 + x] = null;
                    g.map.roofGrid.roofs[z * 100 + x] = null;
                }
            CrownsOverFog.LightPostfix(new Section { map = g.map, botLeft = new IntVec3(34, 0, 51) });
            g.Frame();
            int after = g.Over("relight", 50.3f, 55.3f);
            Check("the rock beside the tree is mined away: in the same frame its light correction is gone", before == 1 && after == 0, before + " before, " + after + " after");
        }

        {   // Light changes in a neighbouring section outside the tree's picture (by more than one cell) but within its light reach.
            var g = new Grove().Rock(40, 49, 50, 62, false);
            g.Tree(50, 52, 9f);
            g.Frame();
            float before = GameLight(g.map, 46.31f, 52.17f) * g.Relit(46.31f, 52.17f, 1f);
            for (int x = 40; x <= 49; x++)
                for (int z = 45; z <= 49; z++)
                    g.map.roofGrid.roofs[z * 100 + x] = new RoofDef();
            CrownsOverFog.LightPostfix(new Section { map = g.map, botLeft = new IntVec3(34, 0, 34) });
            g.Frame();
            float after = GameLight(g.map, 46.31f, 52.17f) * g.Relit(46.31f, 52.17f, 1f);
            Check("a roof built in a neighbouring section within reach shades the crown in the same frame",
                before > 0.97f && Math.Abs(after - (1f - 100f / 255f)) < 0.03f, before + " before, " + after + " after");
        }

        {   // A roof the player built is no mountain, and a tree under the mountain's own roof keeps its shade.
            var g = new Grove();
            for (int x = 45; x <= 55; x++) for (int z = 53; z <= 57; z++) g.map.roofGrid.roofs[z * 100 + x] = new RoofDef();
            g.Tree(50, 50, 8f);
            g.Frame();
            Check("a crown over a built roof keeps the shade of the roof", Graphics.Drawn.Count == 0, "");
            var h = new Grove().Rock(40, 60, 53, 60, false);
            h.map.roofGrid.roofs[50 * 100 + 50] = new RoofDef { isNatural = true };
            h.Tree(50, 50, 8f);
            h.Frame();
            Check("a tree under the mountain's own roof keeps the light it stands in", h.Over("relight", 50.3f, 55.3f) == 0, "");
        }
        Graphics.Drawn.Clear();
        Find.CurrentMap = null;
    }

    // The square that followed the sulleth (owner, 2026-12-25): the copy of a plant over an animal, and the veil on it, move in the
    // wind as the plant under them does.
    static void CopiesInTheWind()
    {
        var map = new Map(250);
        var tree = new Thing { Map = map, Position = new IntVec3(50, 0, 50) };
        var mat = new Material { name = "wind tree", mainTexture = new Texture(), shader = ShaderDatabase.CutoutPlant };
        SouthernPlantsOverAnimals.Record(tree, new Vector3(50.5f, K.PlantAltitude(15, 1, 50, 50, 0.5f, 0.5f, false, 250), 54f), new Vector2(8f, 8f), mat, false, null, Wind, 0f, false);
        var beast = Beast("sulleth", map, 51.2f, 53.7f, 0f, 3f);
        beast.Drawer.renderer.SilhouettePos = new Vector3(51.2f, beast.Drawer.DrawPosY, 53.7f);
        var was = SouthernPlantsOverAnimals.VeilAt;
        SouthernPlantsOverAnimals.VeilAt = (m, x, z) => new Color(0f, 0f, 0f, 0.5f);
        Time.frameCount++;
        Graphics.Drawn.Clear();
        SouthernPlantsOverAnimals.PawnDrawPostfix(beast, DrawPhase.Draw);
        SouthernPlantsOverAnimals.Flush();
        SouthernPlantsOverAnimals.VeilAt = was;
        float worst = SwayOff(46.5f, 54.5f, 50f, 58f, out int n);
        bool veil = false, copy = false;
        foreach (var (mesh, m) in Graphics.Drawn) { veil |= m.name.EndsWith(" veil"); copy |= m.name == "wind tree copy"; }
        Check("in the wind the copy of a plant over an animal, and its veil, stay on the plant", veil && copy && n > 0 && worst < 0.001f, n + " vertices, off by " + worst);
        Graphics.Drawn.Clear();
    }

    // How far the drawn parts' vertices leave the printed quad in the wind, by the vertex shader's lines.
    static float SwayOff(float x0, float x1, float z0, float z1, out int n)
    {
        float worst = 0f;
        n = 0;
        foreach (float head in new[] { 0f, 7f, 23f })
            foreach (var (mesh, m) in Graphics.Drawn)
                for (int i = 0; i < mesh.Verts.Count; i++)
                {
                    n++;
                    if (!mesh.Uv4.ContainsKey(1)) return 9f;     // a mesh of the game's own shader
                    Vector3 at = mesh.Verts[i];
                    PrintedSway(x0, x1, z0, z1, 200 / 255f, head, at.x, at.z, out float dx, out float dz);
                    Vector4 q = mesh.Uv4[1][i], w = mesh.Uv4[2][i];
                    float S(float p) => (float)Math.Sin(head * 0.15f + p * 4f);
                    float mx = 0.1f * (S(q.x) * (w.x + w.y) + S(q.y) * (w.z + w.w)), mz = 0.1f * (S(q.z) * (w.x + w.w) + S(q.w) * (w.y + w.z));
                    worst = Math.Max(worst, Math.Max(Math.Abs(mx - dx), Math.Abs(mz - dz)));
                }
        return worst;
    }

    // PlantWindSway.vert moves the printed quad's corners; the rasterizer spreads it over the triangles BL TL TR and BL TR BR.
    static void PrintedSway(float x0, float x1, float z0, float z1, float wind, float head, float x, float z, out float dx, out float dz)
    {
        float S(float p) => 0.1f * wind * (float)Math.Sin(head * 0.15f + p * 4f);
        float u = (x - x0) / (x1 - x0), v = (z - z0) / (z1 - z0);
        if (v >= u) { dx = (v - u) * S(x0) + u * S(x1); dz = v * S(z1); }
        else { dx = v * S(x1); dz = v * S(z1); }
    }

    // The game's light at a point (SectionLayer_LightingOverlay): its corners and middles, spread and lit by the kernel's own lines.
    static float GameLight(Map map, float x, float z, float sky = 1f)
    {
        int cx = (int)x, cz = (int)z;
        (float glow, float cover) Corner(int i, int j)
        {
            int glow = 0, k = 0;
            bool roof = false;
            for (int n = 0; n < 4; n++)
            {
                int at = (j - (n >> 1)) * 100 + i - (n & 1);
                roof |= map.roofGrid.roofs[at] != null;
                if (map.edificeGrid.InnerArray[at] != null) continue;
                glow += map.glowGrid.glow[at].r;
                k++;
            }
            return (k > 0 ? glow / k / 255f : 0f, roof ? 100f / 255f : 0f);
        }
        var sw = Corner(cx, cz); var nw = Corner(cx, cz + 1); var ne = Corner(cx + 1, cz + 1); var se = Corner(cx + 1, cz);
        float cover = (sw.cover + nw.cover + ne.cover + se.cover) / 4f;
        if (map.roofGrid.roofs[cz * 100 + cx] != null && map.edificeGrid.InnerArray[cz * 100 + cx] == null) cover = Math.Max(cover, 100f / 255f);
        C.LightWeights(x - cx, z - cz, out float a, out float b, out float c, out float d, out float m);
        float g = sw.glow * a + nw.glow * b + ne.glow * c + se.glow * d + (sw.glow + nw.glow + ne.glow + se.glow) / 4f * m;
        C.Light(sky, sky, sky, g, g, g, sw.cover * a + nw.cover * b + ne.cover * c + se.cover * d + cover * m, out float lit, out _, out _);
        return lit;
    }
}
