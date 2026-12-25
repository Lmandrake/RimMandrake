using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // ════════════════════════════════════════════════════════════════════
    // FOOTPRINT_TRACK_GRID_1 — the draw.
    //
    // One SectionLayer laying each record's feet (RM_TrackLay) as hollows lit
    // by the map's fixed sun: a tile of a RM_TrackRelief atlas per foot, the
    // tile picked by the light's bearing as that foot sees it. A biome's own
    // sprite (wake, giant's foot) is still one rotated picture per record.
    //
    // It prints per record in its
    // section. Section's constructor instantiates every non-abstract
    // SectionLayer subclass per section per map (MovingDunes'
    // SectionLayer_DuneSand is the shipped precedent), and it rebuilds only
    // when its section carries the RM_TrackPrints mesh flag, which
    // RM_MapComponent_TrackGrid raises per written/cleared cell. Prints sit
    // just above the Filth altitude so they read ON the settled film.
    // ════════════════════════════════════════════════════════════════════
    public class RM_SectionLayer_TrackPrints : SectionLayer
    {
        private static readonly Dictionary<string, Material> matCache = new Dictionary<string, Material>();
        private static float matCacheOpacity = -1f;

        /// <summary>Snow at least this deep on the cell takes the crisp blue print (vanilla draws less than this as a dusting over the ground).</summary>
        private const float SnowPrintDepth = 0.25f;
        private const float FeetOverTrough = 0.01f;      // feet stand in a trough's floor: always drawn after it
        private static readonly RM_TrackFoot[] feet = new RM_TrackFoot[RM_TrackLay.MaxFeet];
        private static readonly Vector2[] uvs = new Vector2[4];

        public RM_SectionLayer_TrackPrints(Section section) : base(section)
        {
            // snow as well: a print's look follows whether snow lies on its cell
            relevantChangeTypes = (ulong)RM_TrackDefOf.RM_TrackPrints | (ulong)MapMeshFlagDefOf.Snow;
        }

        public override bool Visible => RM_CreatureBehaviorsSettings.tracksEnabled;

        public override void Regenerate()
        {
            ClearSubMeshes(MeshParts.All);
            RM_MapComponent_TrackGrid grid = RM_MapComponent_TrackGrid.For(Map);
            RM_TrackPool pool = grid?.Pool;
            if (pool == null || pool.Count == 0) return;

            float y = AltitudeLayer.Filth.AltitudeFor(5f);
            CellRect rect = section.CellRect;
            CellIndices indices = Map.cellIndices;
            Vector2 light = RM_SandReliefBaker.LightOf(Map);
            float lightDegrees = Mathf.Atan2(light.x, light.y) * Mathf.Rad2Deg;
            int now = Find.TickManager.TicksGame;
            for (int z = rect.minZ; z <= rect.maxZ; z++)
            {
                for (int x = rect.minX; x <= rect.maxX; x++)
                {
                    IntVec3 c = new IntVec3(x, 0, z);
                    if (!pool.TryGet(indices.CellToIndex(c), out RM_TrackRecord rec)) continue;
                    if (!grid.TryGetStyle(rec.style, out string texPath, out float size)) continue;
                    Vector3 center = c.ToVector3Shifted();
                    center.y = y;
                    RM_TrackKind kind = RM_TrackLay.KindOf(texPath);
                    if (kind != RM_TrackKind.None)
                    {
                        int step = RM_TrackLay.AgeStep(now - rec.tick);
                        bool snow = Map.snowGrid.GetDepth(c) >= SnowPrintDepth;
                        Material relief = ReliefFor(kind, snow, step), sunk = null;
                        if (relief != null)
                        {
                            if (kind != RM_TrackKind.Drag && RM_TrackLay.Crossed(pool, x, z, out RM_TrackRecord under, out int into, out int onward)
                                && grid.TryGetStyle(under.style, out string underPath, out float underSize) && RM_TrackLay.KindOf(underPath) == RM_TrackKind.Drag)
                            {
                                Material trough = ReliefFor(RM_TrackKind.Drag, snow, RM_TrackLay.AgeStep(now - under.tick));
                                int m = trough == null ? 0 : RM_TrackLay.Feet(RM_TrackKind.Drag, rec.cell, x, z, into, onward, 0, underSize, under.tick, lightDegrees, feet);
                                for (int i = 0; i < m; i++) PrintPiece(center, feet[i], trough);
                            }
                            int near = 0;
                            if (kind != RM_TrackKind.Drag)
                            {
                                center.y += FeetOverTrough;
                                near = TroughsNear(grid, pool, x, z, lightDegrees);
                                if (near > 0) sunk = ReliefFor(kind, snow, step, true) ?? relief;
                            }
                            RM_TrackLay.Link(pool, rec, x, z, out int next, out int run);
                            int n = RM_TrackLay.Feet(kind, rec.cell, x, z, rec.Direction, next, run, size, rec.tick, lightDegrees, feet);
                            for (int i = 0; i < n; i++)
                            {
                                if (kind == RM_TrackKind.Drag) PrintPiece(center, feet[i], relief);
                                else
                                {
                                    bool inside = false;
                                    for (int j = 0; j < near && !inside; j++) inside = RM_TrackLay.InTrough(kind, feet[i], troughs[j]);
                                    PrintFoot(center, feet[i], inside ? sunk : relief);
                                }
                            }
                            continue;
                        }
                    }
                    Material mat = MaterialFor(texPath, texPath, 1f);
                    if (mat == null) continue;
                    Printer_Plane.PrintPlane(this, center, new Vector2(size, size), mat, rec.Angle);
                }
            }
            FinalizeMesh(MeshParts.All);
        }

        private static readonly RM_TrackFoot[] pieces = new RM_TrackFoot[RM_TrackLay.MaxFeet];
        private static readonly RM_TrackFoot[] troughs = new RM_TrackFoot[RM_TrackLay.MaxFeet * 9];

        /// <summary>Every trough piece in this cell and the eight around it, measured from this cell's centre.</summary>
        private static int TroughsNear(RM_MapComponent_TrackGrid grid, RM_TrackPool pool, int x, int z, float lightDegrees)
        {
            int count = 0;
            for (int dz = -1; dz <= 1; dz++)
                for (int dx = -1; dx <= 1; dx++)
                {
                    int cx = x + dx, cz = z + dz, direction, next;
                    if (!pool.InBounds(cx, cz) || !pool.TryGet(pool.CellIndex(cx, cz), out RM_TrackRecord r)) continue;
                    if (r.Drag)
                    {
                        direction = r.Direction;
                        RM_TrackLay.Link(pool, r, cx, cz, out next, out int _);
                    }
                    else if (RM_TrackLay.Crossed(pool, cx, cz, out RM_TrackRecord under, out direction, out next)) r = under;
                    else continue;
                    if (!grid.TryGetStyle(r.style, out string path, out float size) || RM_TrackLay.KindOf(path) != RM_TrackKind.Drag) continue;
                    int n = RM_TrackLay.Feet(RM_TrackKind.Drag, r.cell, cx, cz, direction, next, 0, size, r.tick, lightDegrees, pieces);
                    for (int i = 0; i < n; i++)
                    {
                        pieces[i].dx += dx;
                        pieces[i].dz += dz;
                        troughs[count++] = pieces[i];
                    }
                }
            return count;
        }

        private void PrintFoot(Vector3 center, RM_TrackFoot f, Material mat)
        {
            RM_TrackLay.Tile(f.sun, f.variant, out float u0, out float v0, out float u1, out float v1);
            if (f.mirror) { float t = u0; u0 = u1; u1 = t; }
            // PrintPlane's corner order: near left, far left, far right, near right
            uvs[0] = new Vector2(u0, v0);
            uvs[1] = new Vector2(u0, v1);
            uvs[2] = new Vector2(u1, v1);
            uvs[3] = new Vector2(u1, v0);
            center.x += f.dx;
            center.z += f.dz;
            Printer_Plane.PrintPlane(this, center, new Vector2(f.width, f.length), mat, f.angle, false, uvs);
        }

        private const int Strips = 6;                   // across a trough piece: a bent quad of two triangles would tear the picture
        private const float TroughShare = 2f / 3f;      // the middle of the tile holds the trough and its rims, the rest is empty

        /// <summary>One piece of a trough, bent as a wedge so that its ends lie exactly on its neighbours' ends round a curve.</summary>
        private void PrintPiece(Vector3 center, RM_TrackFoot f, Material mat)
        {
            RM_TrackLay.Tile(f.sun, f.variant, out float u0, out float v0, out float u1, out float v1);
            center.x += f.dx;
            center.z += f.dz;
            float rad = (f.mirror ? f.angle + 180f : f.angle) * Mathf.Deg2Rad, slope = Mathf.Tan((f.mirror ? -f.turn : f.turn) * RM_TrackLay.Span * 0.5f * Mathf.Deg2Rad);
            Vector3 ahead = new Vector3(Mathf.Sin(rad), 0f, Mathf.Cos(rad)), right = new Vector3(ahead.z, 0f, -ahead.x);
            LayerSubMesh sub = GetSubMesh(mat);
            int count = sub.verts.Count;
            for (int i = 0; i <= Strips; i++)
            {
                float across = (i / (float)Strips - 0.5f) * TroughShare, x = across * f.width, half = f.length * 0.5f - x * slope;
                float u = Mathf.Lerp(u0, u1, across + 0.5f);
                sub.verts.Add(center + right * x - ahead * half);
                sub.verts.Add(center + right * x + ahead * half + new Vector3(0f, 0.01f, 0f));      // the same small lift Printer_Plane gives a far edge
                sub.uvs.Add(new Vector3(u, v0, 0f));
                sub.uvs.Add(new Vector3(u, v1, 0f));
                sub.colors.Add(new Color32(255, 255, 255, 255));
                sub.colors.Add(new Color32(255, 255, 255, 255));
                if (i == 0) continue;
                int a = count + 2 * (i - 1);
                sub.tris.Add(a); sub.tris.Add(a + 1); sub.tris.Add(a + 3);
                sub.tris.Add(a); sub.tris.Add(a + 3); sub.tris.Add(a + 2);
            }
        }

        /// <summary>The atlas for this kind, ground and age; null when the picture is missing (the plain sprite is drawn then).</summary>
        private static Material ReliefFor(RM_TrackKind kind, bool snow, int ageStep, bool inTrough = false)
        {
            string path = "Things/Tracks/RM_TrackRelief_" + kind + (snow ? "_Snow" : "_Sand") + (ageStep >= 2 ? "Old" : "") + (inTrough ? "Sunk" : "");
            if (!atlasThere.TryGetValue(path, out bool there))
            {
                there = ContentFinder<Texture2D>.Get(path, false) != null;
                atlasThere[path] = there;
            }
            if (!there) return null;
            if (!inTrough) return MaterialFor(path + "@" + ageStep, path, RM_TrackLay.AgeOpacity[ageStep]);
            RM_TrackLay.SunkTint(snow, ageStep, RM_CreatureBehaviorsSettings.trackPrintOpacity, out float r, out float g, out float b);
            return MaterialFor(path + "@" + ageStep, path, 1f, new Color(r, g, b, 1f));
        }

        private static readonly Dictionary<string, bool> atlasThere = new Dictionary<string, bool>();

        private static Material MaterialFor(string key, string texPath, float strength, Color? sunk = null)
        {
            float opacity = Mathf.Clamp01(RM_CreatureBehaviorsSettings.trackPrintOpacity);
            if (opacity != matCacheOpacity)
            {
                matCache.Clear();
                matCacheOpacity = opacity;
            }
            if (!matCache.TryGetValue(key, out Material mat))
            {
                mat = MaterialPool.MatFrom(texPath, ShaderDatabase.Transparent, sunk ?? new Color(1f, 1f, 1f, opacity * strength));
                matCache[key] = mat;
            }
            return mat;
        }
    }
}
