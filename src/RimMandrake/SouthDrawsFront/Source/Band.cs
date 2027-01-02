using System;
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;
using K = RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel;

namespace RimMandrake.SouthDrawsFront
{
    // The one place that gives a picture its height (the numbers: SouthDrawsFrontKernel.cs). Vanilla, its DLCs and every mod go on
    // drawing at the heights they always used; the height is changed where the picture goes to the card, so a comp, a render node, a
    // held pawn or a part at a fixed altitude cannot escape:
    //   * drawn in real time: DrawMeshPrefix sits on the one method that every Graphics.DrawMesh ends in, and Begin/End around
    //     Thing.DynamicDrawPhase say whose picture it is;
    //   * printed in the map mesh: what a thing prints is moved when its Print is done (PrintDone);
    //   * a picture that no thing owns (a pump's coupler, a building's scratches, a clamp) goes to the row it lies in, on the
    //     building under it if there is one (LayerFinalizePrefix, Loose).
    public static class Band
    {
        /// <summary>The row of the thing at hand and how its heights are pressed into it.</summary>
        public struct Row
        {
            public K.Owner owner;
            public bool plant;          // the real-time part of a plant: just over the row's plants
            public float shift;         // from the thing's own layer to the one its kind has in the band
            public float baseY, step;   // the row
            public float foot;
            public float floor;         // the lowest height of vanilla's that goes into the row: under it lies the ground
            public int x, depth;
            public bool over;           // in the second band (OverPlaces)
            public bool wide;           // a beast of more than K.WideBeast cells
        }

        private enum Whose { Nobody, InBand, KeepsHeight }

        private static Whose whose;
        private static Row row;
        private static bool inMapMesh, orderedLayer;
        private static Thing drawing;
        /// <summary>The live probe's record of where each thing's pictures went; null at any other time.</summary>
        internal static Captured Capture;
        /// <summary>Counted for the live probe: pictures moved since the last reading.</summary>
        public static int MovedOwned, MovedLoose;

        // ---- which things ----

        /// <summary>Does this thing stand on the ground, and as what? False: it keeps vanilla's height. The kinds left out are
        /// named, each with its reason, in README.md ("What is not in the order") and draw_order_census.py (EXCEPT).</summary>
        public static bool KindOf(ThingDef def, out K.Owner owner)
        {
            owner = K.Owner.Thing;
            int layer = (int)def.altitudeLayer;
            if (def.category == ThingCategory.Mote || def.category == ThingCategory.Projectile || def.category == ThingCategory.Gas
                || def.projectile != null || def.skyfaller != null || def.pawnFlyer != null)
                return false;
            if (def.category == ThingCategory.Pawn)
            {
                owner = K.Owner.Pawn;
                return true;
            }
            if (!K.OrdersThing(layer))
                return false;
            if (def.IsCorpse || layer == K.PawnLayer)
                owner = K.Owner.Pawn;
            else if (layer > K.PawnLayer)
                owner = K.Owner.Fire;
            else if (layer == K.ItemLayer || layer == K.CorpseLayer)
                owner = K.Owner.Item;
            return true;
        }

        /// <summary>A mote on a building's own layers (a scanner's glow, a pulse on a cable) floats in the row of the building.</summary>
        private static bool MoteOnThings(ThingDef def)
        {
            return def.category == ThingCategory.Mote && def.altitudeLayer >= AltitudeLayer.DoorMoveable && def.altitudeLayer <= AltitudeLayer.BuildingOnTop;
        }

        /// <summary>What a pawn holds as a mote (cards, a clipboard, a fishing rod) lies just over its own pictures.</summary>
        private static bool RowOfHeldMote(Mote mote, Map map, out Row r)
        {
            r = default;
            if ((int)mote.def.altitudeLayer != K.PawnLayer || !(mote is MoteAttached) || !(mote.link1.Target.Thing is Pawn holder)
                || !holder.Spawned || !RowOf(holder, map, out r))
                return false;
            r.shift = 100f * K.NodeUnit - (holder.GetPosture() == PawnPosture.Standing ? 0f : K.LayerAltitude(K.PawnLayer - K.LyingLayer));
            return true;
        }

        /// <summary>The south edge of the cells a building stands on; for one that people walk over (a deck of a bridge, a pad), its
        /// north edge, because it lies flat under them; for a door between a wall's north and south part, the north part's row,
        /// because its leaf slides under both.</summary>
        private static int BuildingFoot(Thing b, Map map)
        {
            CellRect r = b.OccupiedRect();
            if (b is Building_Door)
                return b.Rotation.IsHorizontal ? r.maxZ + 1 : r.minZ;
            if (b.def.building != null && b.def.building.isAttachment)
            {
                Thing wall = GenConstruct.GetWallAttachedTo(b);
                return wall == null ? r.minZ : Mathf.Min(r.minZ, wall.OccupiedRect().minZ);
            }
            return Flat(b.def, r) ? r.maxZ : r.minZ;
        }

        private static bool Wide(Pawn p) => p != null && !p.RaceProps.Humanlike && PawnPictures.Cells(p) > K.WideBeast;

        private static bool Flat(ThingDef def, CellRect r) => r.Height > 1 && def.passability == Traversability.Standable;

        /// <summary>The foot of what lies or stands on this cell: a table, a bed or a shelf lifts it to its own row.</summary>
        private static float OnTop(Map map, int x, int z, float foot)
        {
            var c = new IntVec3(x, 0, z);
            if (!c.InBounds(map))
                return foot;
            Building b = map.edificeGrid[c];
            if (b == null || b is Building_Door || !K.OrdersThing((int)b.def.altitudeLayer))
                return foot;
            CellRect r = b.OccupiedRect();
            return r.minZ < foot && !Flat(b.def, r) ? r.minZ : foot;
        }

        /// <summary>The row a thing is drawn in now; false when it keeps vanilla's height.</summary>
        public static bool RowOf(Thing t, Map map, out Row r)
        {
            r = default;
            ThingDef def = t?.def;
            if (def == null || map == null)
                return false;
            int layer = (int)def.altitudeLayer, H = map.Size.z;
            if (t is Mote mote)
                return RowOfHeldMote(mote, map, out r);
            if (def.category == ThingCategory.Plant)
            {
                if (!K.OrdersPlant(layer, SouthDrawsFrontPatches.MatureCells(def)))
                    return false;
                r.plant = true;
                r.x = t.Position.x;
                r.foot = t.Position.z;
            }
            else if (!KindOf(def, out r.owner))
                return false;
            else if (t is Pawn p)
            {
                if (p.flight != null && p.flight.Flying)
                    return false;
                IntVec3 c = p.Position;
                r.x = c.x;
                r.foot = p.pather != null && p.pather.MovingNow ? K.WalkingFoot(p.Drawer.tweener.TweenedPos.z - 0.5f) : c.z;
                r.foot = OnTop(map, c.x, c.z, r.foot);
                r.over = OverPlaces.Pawns(map, c);
                r.wide = Wide(p);
            }
            else if (t is Building)
            {
                r.x = t.OccupiedRect().minX;
                r.foot = BuildingFoot(t, map);
                if (layer < K.BuildingMinLayer && layer != K.DoorLayer)
                    r.shift = K.LayerAltitude(K.BuildingMinLayer - layer);
            }
            else
            {
                Thing on = t is AttachableThing a && a.parent != null && a.parent.Spawned ? a.parent : t;
                if (on is Pawn carrier && carrier != t)
                {
                    if (!RowOf(carrier, map, out Row of))
                        return false;
                    r.foot = of.foot;
                    r.x = of.x;
                    r.over = of.over;
                    if (r.over)
                        r.owner = K.Owner.Pawn;   // the second band has no place of its own for fire
                }
                else
                {
                    IntVec3 c = on.Position;
                    r.x = c.x;
                    r.foot = OnTop(map, c.x, c.z, c.z);
                    r.depth = c.z - Mathf.RoundToInt(r.foot);
                    if (r.owner == K.Owner.Item || r.owner == K.Owner.Pawn)
                        r.over = t is Corpse ? OverPlaces.Corpses(map, c) : OverPlaces.Items(map, c);
                }
                r.wide = t is Corpse dead && Wide(dead.InnerPawn);
                if (t is Corpse corpse)
                    // Corpse.DynamicDrawPhaseAt adds a random number to the height; it lies as a sleeper does.
                    r.shift = K.LayerAltitude(K.LyingLayer - layer) - (corpse.InnerPawn?.Drawer.SeededYOffset ?? 0f);
                else if (r.owner == K.Owner.Item)
                    r.shift = K.LayerAltitude(K.ItemLayer - layer);
                else if (layer < K.DoorLayer)
                    r.shift = K.LayerAltitude(K.BuildingMinLayer - layer);
            }
            r.step = K.RowStep(H, r.over);
            r.baseY = K.RowBase(r.foot, H, r.over);
            // LowPlant to Shadows lie under the band: what stands there goes in with everything from its own layer up.
            r.floor = layer >= K.PlantMinLayer ? Mathf.Min(K.BandBottom, K.LayerAltitude(layer)) : K.BandBottom;
            return true;
        }

        /// <summary>Vanilla's height -> the height in the row; false when it stays.</summary>
        public static bool Height(in Row r, float y, out float to, out float slope)
        {
            to = y;
            slope = 1f;
            if (r.plant)
            {
                if (y < r.floor || y >= K.LayerAltitude(K.BlueprintLayer))
                    return false;
                slope = 0f;
                to = r.baseY + r.step * (K.PlantsTo + 0.0007f * Mathf.Clamp01((y - r.floor) / 4f));
                return true;
            }
            if (!K.Place(r.owner, y + r.shift, r.x, r.depth, r.over, out float place, out slope, r.wide))
                return false;
            to = r.baseY + r.step * place;
            slope *= r.step;
            return true;
        }

        // ---- drawn in real time ----

        public struct State
        {
            public bool set;
            public int whose;
            public Row row;
            public Thing drawing;
        }

        public static void ThingDrawPrefix(Thing __instance, DrawPhase phase, out State __state)
        {
            __state = default;
            if (phase != DrawPhase.Draw || !SouthDrawsFrontSettings.southDrawsFront)
                return;   // the parallel phases run on other threads: they never touch the statics
            __state.set = true;
            __state.whose = (int)whose;
            __state.row = row;
            __state.drawing = drawing;
            drawing = __instance;
            whose = RowOf(__instance, __instance.Map, out row) ? Whose.InBand : MoteOnThings(__instance.def) ? Whose.Nobody : Whose.KeepsHeight;
        }

        public static void ThingDrawFinalizer(State __state)
        {
            if (!__state.set)
                return;
            whose = (Whose)__state.whose;
            row = __state.row;
            drawing = __state.drawing;
        }

        private static State[] subStack = new State[4];
        private static int subDepth;

        /// <summary>A pawn drawn inside another pawn's draw (a rider on a mount): stays in the outer pawn's row and column,
        /// with a narrow pawn's full node range even when the outer beast is wide. Returns 0 outside a band, 1 when the outer
        /// thing was narrow, 2 when it was wide. Pair every non-zero return with PopSubPawn in a finalizer.</summary>
        public static int PushSubPawn(Pawn sub)
        {
            if (whose != Whose.InBand || !SouthDrawsFrontSettings.southDrawsFront || sub == null)
                return 0;
            if (subDepth >= subStack.Length)
                Array.Resize(ref subStack, subStack.Length * 2);
            ref State saved = ref subStack[subDepth++];
            saved.set = true;
            saved.whose = (int)whose;
            saved.row = row;
            saved.drawing = drawing;
            bool wasWide = row.wide;
            row.owner = K.Owner.Pawn;
            row.plant = false;
            row.shift = 0f;
            row.wide = false;
            drawing = sub;
            return wasWide ? 2 : 1;
        }

        public static void PopSubPawn()
        {
            if (subDepth > 0)
                ThingDrawFinalizer(subStack[--subDepth]);
        }

        /// <summary>RimWorld 1.7 draws see-through pictures in one queue with the solid ones, whole map sections by their lowest
        /// picture. In one band that is no longer the thing's own height, so a solid picture from farther north could be painted
        /// over a printed see-through one. Printed see-through pictures of things go one queue later.</summary>
        public static void DrawMeshQueuePrefix(Mesh mesh, ref Matrix4x4 matrix, Material material, int layer, ref int renderQueue)
        {
            if (inMapMesh)
            {
                if (orderedLayer && renderQueue == 0 && layer == 0 && material != null && PlantParts.IsSeeThrough(material)
                    && material.renderQueue == ShaderDatabase.Cutout.renderQueue)
                    renderQueue = material.renderQueue + 1;
                return;
            }
            DrawMeshPrefix(mesh, ref matrix, layer);
        }

        public static void DrawMeshPrefix(Mesh mesh, ref Matrix4x4 matrix, int layer)
        {
            if (whose == Whose.KeepsHeight || inMapMesh || layer != 0 || !SouthDrawsFrontSettings.southDrawsFront)
                return;
            float y = matrix.m13;
            // A mesh whose own points carry the height, drawn where it is.
            float inside = y < 1f && y > -1f && mesh != null ? mesh.bounds.center.y : 0f;
            y += matrix.m11 * inside;
            if (y < (whose == Whose.InBand ? row.floor : K.BandBottom) || y > K.LayerAltitude(K.BlueprintLayer))
                return;
            if (whose == Whose.Nobody)
            {
                Loose(mesh, ref matrix, y);
                return;
            }
            if (!Height(row, y, out float to, out float slope))
                return;
            matrix.m10 *= slope;
            matrix.m11 *= slope;
            matrix.m12 *= slope;
            matrix.m13 = to - matrix.m11 * inside;
            MovedOwned++;
            Capture?.Drawn(drawing, mesh, matrix, to);
        }

        private const float LooseCells = 3f;
        private static readonly float LooseTop = K.LayerAltitude(K.ItemLayer) - 0.005f;
        /// <summary>What is drawn now keeps its height: a line between two points (a mark for the player), or a mesh of this mod,
        /// which is made at its place.</summary>
        internal static bool asIs;

        private static void Loose(Mesh mesh, ref Matrix4x4 m, float y)
        {
            Map map = Find.CurrentMap;
            if (asIs || mesh == null || map == null || y >= K.OverBottom || RimWorld.Planet.WorldRendererUtility.WorldRendered)
                return;
            Bounds b = mesh.bounds;
            float halfX = Mathf.Abs(m.m00) * b.extents.x + Mathf.Abs(m.m02) * b.extents.z, halfZ = Mathf.Abs(m.m20) * b.extents.x + Mathf.Abs(m.m22) * b.extents.z;
            float x = m.m03 + m.m00 * b.center.x + m.m02 * b.center.z, z = m.m23 + m.m20 * b.center.x + m.m22 * b.center.z;
            if (halfX * 2f > LooseCells || halfZ * 2f > LooseCells)
            {
                if (y > K.BandTop)
                    OverPlaces.Seen(map, x - halfX, x + halfX, z - halfZ, z + halfZ, y);
                return;
            }
            if (y >= LooseTop || !LooseRow(map, x, z - halfZ, z, out Row r) || !Height(r, y, out float to, out _))
                return;
            m.m13 += to - y;
            MovedLoose++;
        }

        private static bool LooseRow(Map map, float x, float south, float z, out Row r)
        {
            r = default;
            int cx = Mathf.FloorToInt(x), cz = Mathf.FloorToInt(south + 0.02f), mid = Mathf.FloorToInt(z);
            if (!new IntVec3(cx, 0, mid).InBounds(map))
                return false;
            r.foot = OnTop(map, cx, cz, OnTop(map, cx, mid, cz));
            r.step = K.RowStep(map.Size.z);
            r.baseY = K.RowBase(r.foot, map.Size.z);
            return true;
        }

        // ---- printed in the map mesh ----

        private struct Mark
        {
            public LayerSubMesh mesh;
            public int from;
        }

        [ThreadStatic] private static List<Mark> marks;
        [ThreadStatic] private static bool printing;
        [ThreadStatic] private static Row printRow;
        [ThreadStatic] private static Thing printed;
        [ThreadStatic] private static MapDrawLayer lastLayer;
        [ThreadStatic] private static int askedBefore;
        [ThreadStatic] private static bool things;   // a layer of things is being made: its pictures have an owner

        /// <summary>From here to PrintDone, whatever goes into the map mesh is this thing's.</summary>
        internal static bool PrintBegins(Thing t, Map map, out Row r)
        {
            if (!RowOf(t, map, out r) || r.plant)
                return false;
            (marks ?? (marks = new List<Mark>())).Clear();
            printRow = r;
            printed = t;
            return printing = true;
        }

        public static void GetSubMeshPostfix(MapDrawLayer __instance, LayerSubMesh __result)
        {
            lastLayer = __instance;
            if (!printing || __result == null)
                return;
            for (int i = 0; i < marks.Count; i++)
                if (marks[i].mesh == __result)
                    return;
            marks.Add(new Mark { mesh = __result, from = __result.verts.Count });
        }

        internal static void PrintDone()
        {
            if (!printing)
                return;
            printing = false;
            foreach (Mark m in marks)
            {
                List<Vector3> verts = m.mesh.verts;
                float was = float.NaN, to = 0f;
                for (int i = m.from; i < verts.Count; i++)
                {
                    Vector3 v = verts[i];
                    if (v.y != was)
                        Height(printRow, was = v.y, out to, out _);
                    if (to != v.y)
                        Capture?.Point(printed, v.x, v.z, to);
                    v.y = to;
                    verts[i] = v;
                }
            }
            marks.Clear();
        }

        public static void ThingsLayerPrefix() => things = true;

        public static void ThingsLayerFinalizer() => things = false;

        /// <summary>A map layer is made again. Its old pictures are forgotten here: a mesh that gets no points this time is never
        /// finalized (MapDrawLayer.FinalizeMesh).</summary>
        public static void ClearSubMeshesPrefix(MapDrawLayer __instance, MeshParts parts)
        {
            askedBefore = K.Asked;
            if ((parts & MeshParts.Verts) != 0)
                foreach (LayerSubMesh mesh in __instance.subMeshes)
                    OverPlaces.Forget(mesh);
        }

        /// <summary>A map layer that prints pictures of its own, at fixed heights: the ones at a building's height go to their row,
        /// and the ones between the band and the pawns are remembered (OverPlaces).</summary>
        public static void LayerFinalizePrefix(LayerSubMesh __instance, MeshParts parts)
        {
            MapDrawLayer layer = lastLayer;
            if (things || (parts & MeshParts.Verts) == 0 || layer == null || !layer.subMeshes.Contains(__instance))
                return;
            Map map = OverPlaces.MapOf(layer);
            if (map == null)
                return;
            OverPlaces.Forget(__instance);
            if (!SouthDrawsFrontSettings.southDrawsFront)
                return;
            List<Vector3> verts = __instance.verts;
            bool placed = K.Asked != askedBefore, quads = verts.Count % 4 == 0;
            int each = quads ? 4 : 1;
            for (int i = 0; i < verts.Count; i += each)
            {
                float y = verts[i].y;
                if (y < K.BandBottom || y >= K.OverBottom)
                    continue;
                float x0 = verts[i].x, x1 = x0, z0 = verts[i].z, z1 = z0;
                bool flat = true;
                for (int k = 1; k < each; k++)
                {
                    Vector3 v = verts[i + k];
                    x0 = Mathf.Min(x0, v.x); x1 = Mathf.Max(x1, v.x); z0 = Mathf.Min(z0, v.z); z1 = Mathf.Max(z1, v.z);
                    flat &= v.y - y < 0.05f && y - v.y < 0.05f;
                }
                if (y > K.BandTop)
                {
                    if (__instance.colors.Count <= i || __instance.colors[i].a > 2 || quads && (__instance.colors[i + 1].a > 2
                        || __instance.colors[i + 2].a > 2 || __instance.colors[i + 3].a > 2))
                        OverPlaces.Remember(map, __instance, x0, x1, z0, z1, y);
                    continue;
                }
                if (placed || !flat || !LooseRow(map, (x0 + x1) * 0.5f, z0, (z0 + z1) * 0.5f, out Row r))
                    continue;
                for (int k = 0; k < each; k++)
                {
                    Vector3 v = verts[i + k];
                    if (Height(r, v.y, out float to, out _))
                    {
                        v.y = to;
                        verts[i + k] = v;
                    }
                }
            }
        }

        // ---- the map mesh as it is drawn ----

        public static void MapMeshPrefix() => inMapMesh = true;

        public static void MapMeshFinalizer() => inMapMesh = orderedLayer = false;

        public static void DrawLayerPrefix(MapDrawLayer __instance)
        {
            orderedLayer = SouthDrawsFrontSettings.southDrawsFront && (__instance is SectionLayer_ThingsGeneral || __instance is SectionLayer_BuildingsDamage)
                && !OverPlaces.Any(OverPlaces.MapOf(__instance));
        }

        /// <summary>A line keeps its height: it is a mark for the player. But a rope between two pawns (drawn under them in vanilla)
        /// lies in the row of its northern end, under who stands there.</summary>
        public static void LinePrefix(ref Vector3 A, ref Vector3 B)
        {
            asIs = true;
            Map map = SouthDrawsFrontSettings.southDrawsFront && whose == Whose.Nobody ? Find.CurrentMap : null;
            if (map == null || B.y < K.LayerAltitude(K.LyingLayer) || B.y >= K.LayerAltitude(K.PawnLayer) - 0.1f)
                return;
            IntVec3 a = A.ToIntVec3(), b = B.ToIntVec3(), north = a.z > b.z ? a : b;
            if (!north.InBounds(map) || OverPlaces.Pawns(map, a) || OverPlaces.Pawns(map, b))
                return;
            int H = map.Size.z;
            A.y = B.y = K.RowBase(north.z, H) + K.RowStep(H) * (K.LyingFrom - 0.002f);
        }

        public static void LineFinalizer() => asIs = false;
    }
}
