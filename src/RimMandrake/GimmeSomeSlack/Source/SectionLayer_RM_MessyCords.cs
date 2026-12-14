using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Core;
using UnityEngine;
using Verse;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack
{
    /// <summary>
    /// Prints the cords OWNED by this section into a static section mesh (design §8.1): the engine
    /// instantiates every non-abstract SectionLayer subclass for every 17x17 section
    /// (Section's constructor, decompiled 1.6), so no Harmony is needed. Zero cost per frame; the
    /// mesh is rebuilt only when a relevant change flag dirties the section.
    ///
    /// A cord is owned by the section of its lower endpoint cell, so it is printed exactly once.
    /// GetBoundaryRect returns the real printed extent, so Section.Bounds keeps a long cord drawn
    /// whenever any of it is on screen (not SectionLayer_Dynamic: dynamic layers are excluded from
    /// Section.Bounds).
    /// </summary>
    public class SectionLayer_RM_MessyCords : SectionLayer
    {
        private CellRect bounds;
        /// <summary>Round 5 (owner 2026-10-04, station 4: "need to make the wires thinner"): 0.11 -> 0.08, shadow 0.17 -> 0.13.</summary>
        public const float StrandWidth = 0.08f;
        public const float ShadowWidth = 0.13f;
        /// <summary>The wall faces' pieces against BuildingOnTop: just under it, over every wall, so a wall lamp hangs in front of a plate in its cell.
        /// Over a wall that the Patches mod's South-draws-front lifts, the pieces follow the wall (Core/FaceAltitude.cs, WallFaceLift.cs).</summary>
        public const float FaceLift = FaceAltitude.Lift;
        public static int LastPrintedVerts;
        /// <summary>Hole leads printed into section meshes since the session began (state read: the probe's holes).</summary>
        public static int LeadsPrinted;
        private const int MaxMeshVerts = 65000;
        /// <summary>Ribbons/quads dropped because a sub-mesh hit MaxMeshVerts (cumulative; probe-readable).</summary>
        public static int OverflowDrops;

        public SectionLayer_RM_MessyCords(Section section) : base(section)
        {
            relevantChangeTypes = (ulong)RimWorld.MapMeshFlagDefOf.Buildings | (ulong)RimWorld.MapMeshFlagDefOf.PowerGrid |
                                  (ulong)RimWorld.MapMeshFlagDefOf.Terrain | (ulong)RimWorld.MapMeshFlagDefOf.FogOfWar | (ulong)RimWorld.MapMeshFlagDefOf.Roofs |
                                  (ulong)GimmeSomeSlackDefOf.RM_MessyCords;
            bounds = section.CellRect;
        }

        public override bool Visible => GimmeSomeSlackSettings.enabled;

        /// <summary>Phase 1b B9 (gravship cutscene guard, risk 14): while the cutscene runs the map is not
        /// drawn as a map; the cords stay only in the gravship capture pass, exactly like
        /// SectionLayer_Things (decompiled 1.6: CutsceneInProgress &amp;&amp; !GravshipRenderInProgess hides it).</summary>
        public static bool CutsceneHides => Verse.WorldComponent_GravshipController.CutsceneInProgress &&
                                            !Verse.WorldComponent_GravshipController.GravshipRenderInProgess;

        /// <summary>Phase 1b B8: far zoom shows only the decimated LOD sub-mesh.</summary>
        public static bool FarNow => GimmeSomeSlackSettings.lod && Find.CameraDriver != null &&
                                     Find.CameraDriver.CurrentZoom >= CameraZoomRange.Far;
        public static bool LastDrawFar;
        public static int LastLodSubMeshes, LastFullSubMeshes, CutsceneSkips;
        /// <summary>Lane C state read: pieces printed per strand variant since the last StyleProbe reset.</summary>
        public static readonly Dictionary<int, int> PrintedVariants = new Dictionary<int, int>();
        /// <summary>CORD_STATIC_DYNAMIC_HANDOFF_1 state read: per section (map id + botLeft), the strands ("pieceKey#index")
        /// this layer printed into its static mesh at its LAST regenerate. The probe's
        /// strands: command joins it with the per-frame predicates, so a strand drawn by neither path or by both is visible
        /// without a screenshot.</summary>
        public static readonly Dictionary<string, HashSet<string>> PrintedStatic = new Dictionary<string, HashSet<string>>();
        public static string SectionKey(Map map, IntVec3 botLeft) => map.uniqueID + ":" + botLeft.x + "," + botLeft.z;

        /// <summary>GPT pre-release B16: drop a removed map's sections from <see cref="PrintedStatic"/> (GssSessionReset
        /// clears it whole when a game is started or loaded).</summary>
        public static void ForgetMap(Map map)
        {
            string prefix = map.uniqueID + ":";
            foreach (string k in PrintedStatic.Keys.Where(k => k.StartsWith(prefix, StringComparison.Ordinal)).ToList()) PrintedStatic.Remove(k);
        }

        public override void DrawLayer()
        {
            if (!Visible) return;
            if (CutsceneHides) { CutsceneSkips++; return; }
            bool far = FarNow;
            LastDrawFar = far;
            for (int i = 0; i < subMeshes.Count; i++)
            {
                LayerSubMesh sm = subMeshes[i];
                bool isLod = CordMaterials.IsLod(sm.material);
                sm.disabled = GimmeSomeSlackSettings.lod ? (isLod ? !far : far) : isLod;
            }
            base.DrawLayer();
        }

        public override CellRect GetBoundaryRect() => bounds;

        public override void Regenerate()
        {
            ClearSubMeshes(MeshParts.All);
            bounds = section.CellRect;
            var comp = Map.GetComponent<RM_MapComponent_CordGraph>();
            List<LaidPiece> owned = comp?.PiecesForSection(section.botLeft);
            int verts = 0;
            var printed = new HashSet<string>();
            PrintedStatic[SectionKey(Map, section.botLeft)] = printed;
            if (owned != null && CordMaterials.Strand != null)
            {
                float baseY = AltitudeLayer.Conduits.AltitudeFor();
                // face pieces sit ABOVE the wall/rock sprite: a stub drawn at Building altitude was
                // hidden by the wall (live pass 2). BuildingOnTop is the engine's own layer for things
                // drawn on top of a building (Building_MechCharger, CompRitualFireOverlay); FaceLift sets them just under it.
                float onTop = AltitudeLayer.BuildingOnTop.AltitudeFor();
                float faceY = onTop + FaceLift;
                // a wall-face piece at its step over the face line; over a lifted wall, in that wall's row band (Core/FaceAltitude.cs)
                float FaceAt(V2 at, float step) => FaceAltitude.Of(onTop, step, WallFaceLift.RowTopAt(Map, at), WallFaceLift.Tie);
                int k = 0;
                bool whip = GimmeSomeSlackSettings.whip && GimmeSomeSlackSettings.breakReadout;
                foreach (LaidPiece p in owned)
                {
                    bool lodDone = false;
                    // stage 2: the piece's material by its run's style and colour / kind (a legacy piece: the default
                    // look's per-net pick, the same Material as before); lane C's per-variant tally keeps its legacy meaning
                    int g = comp.MatIndexOf(p);
                    int variant = comp.VariantOf(p);
                    Material strand = CordMaterials.StrandG(g), strandFace = CordMaterials.StrandFaceG(g),
                             strandLod = CordMaterials.StrandLodG(g);
                    if (strand != null) PrintedVariants[variant] = PrintedVariants.TryGetValue(variant, out int pv) ? pv + 1 : 1;
                    int si = -1;
                    foreach (CordStrand s in p.Strands)
                    {
                        si++;
                        float y = s.OverFace ? FaceAltitude.Of(onTop, 0f, WallFaceLift.RowTopAlong(Map, s.Pts), WallFaceLift.Tie) : baseY + 0.0006f * (k % 12);
                        List<V2> pts = s.Pts;
                        if (whip && (s.WhipA > 0 || s.WhipB > 0))
                        {
                            int a = Math.Max(0, s.WhipA - 1), b = Math.Min(s.Pts.Count, s.Pts.Count - s.WhipB + 1);
                            pts = b - a >= 2 ? s.Pts.GetRange(a, b - a) : new List<V2>();
                        }
                        if (!s.OverFace && CordMaterials.Shadow != null)
                        {
                            bool trimA = pts != s.Pts && s.WhipA > 0, trimB = pts != s.Pts && s.WhipB > 0;
                            float[] grow = ShadowGrow(pts, p, trimA, trimB);
                            verts += WetRibbon(CordMaterials.Shadow, pts, ShadowWidth, y - 0.0003f, s.S0, ShadowOffset, grow: grow);
                        }
                        // round 5: a random-mix piece is ONE colour node to node (its material index), like any other piece
                        int rn = WetRibbon(s.OverFace && strandFace != null ? strandFace : strand,
                                           pts, StrandWidth, y, s.S0, Vector2.zero);
                        verts += rn;
                        if (rn > 0) printed.Add(p.Key + "#" + si);
                        if (GimmeSomeSlackSettings.lod && !lodDone && !s.OverFace && strandLod != null && s.Pts.Count >= 2)
                        {
                            // B8: one strand per piece, every 3rd point, a little thinner, no decals
                            var dec = new List<V2>(s.Pts.Count / 3 + 2);
                            for (int i = 0; i < s.Pts.Count; i += 3) dec.Add(s.Pts[i]);
                            if ((s.Pts.Count - 1) % 3 != 0) dec.Add(s.Pts[s.Pts.Count - 1]);
                            // a mix piece's far-zoom strand is its own single colour too (round 5), so far and near agree
                            verts += WetRibbon(strandLod, dec, StrandWidth * 0.9f, baseY, s.S0, Vector2.zero);
                            lodDone = true;
                        }
                        k++;
                    }
                    foreach (CordDecal d in p.Decals)
                    {
                        if (whip && d.OnWhip) continue;          // the live fray rides the whipping tail
                        Material m = CordMaterials.DecalG(CordMaterials.MatKey(d), g);
                        if (m == null) continue;
                        if (d.Plugged && CordMaterials.OutletPlugged != null) m = CordMaterials.OutletPlugged;
                        bool face = CordMaterials.IsFace(d.Kind);
                        // a plug lies over the strip it plugs into: same-altitude sub-meshes draw in whichever order the section met them
                        float y = face ? FaceAt(d.Pos, 0.002f) : d.Kind == DecalKind.PlugTop ? baseY + 0.011f : d.Kind == DecalKind.Plug ? baseY + 0.010f : baseY + 0.009f;
                        // a plug seated on an east/west wall outlet lies over the outlet's receptacle (owner 2026-11-09)
                        if (d.OverFace) { m = CordMaterials.OverFaceOf(m); y = FaceAt(d.Pos, 0.004f); }
                        // a plug, tape or fray on a pit floor is seen through the liquid over it (CordUnderLiquid)
                        m = CordUnderLiquid.Faded(m, CordUnderLiquid.StepAt(Map, d.Pos.X, d.Pos.Z));
                        if (m == null) continue;
                        float aspect = DecalAspect.Of(d.Kind);
                        verts += d.Cropped
                            ? Quad(m, d.Pos, (float)d.Angle, (float)d.ScaleX, (float)d.Scale * aspect, y, (float)d.U0, (float)d.U1, (float)d.V0, (float)d.V1)
                            : Quad(m, d.Pos, (float)d.Angle, (float)d.ScaleX, (float)d.Scale * aspect, y);
                    }
                    // a cord that goes into a plate's or a rock's hole runs on over it into the black (HoleEntry)
                    if (strandFace != null)
                        foreach (HoleEntry.Lead l in HoleEntry.Leads(p))
                        {
                            float leadY = l.Decal >= 0 && l.Decal < p.Decals.Count ? FaceAt(p.Decals[l.Decal].Pos, 0.003f) : faceY + 0.003f;
                            int ln = WetRibbon(CordMaterials.OverFaceOf(strandFace), l.Pts, StrandWidth, leadY,
                                               l.S0 + l.Shift / (4.0 * StrandWidth * CordMaterials.Aspect(strandFace)), Vector2.zero);
                            if (ln > 0) LeadsPrinted++;
                            verts += ln;
                        }
                }
            }
            LastPrintedVerts = verts;
            FinalizeMesh(MeshParts.All);
            int lodN = 0, fullN = 0;
            foreach (LayerSubMesh sm in subMeshes) if (sm.verts.Count > 0) { if (CordMaterials.IsLod(sm.material)) lodN++; else fullN++; }
            LastLodSubMeshes = lodN;
            LastFullSubMeshes = fullN;
        }

        private void Grow(double x, double z)
        {
            var c = new IntVec3((int)Math.Floor(x), 0, (int)Math.Floor(z));
            if (!bounds.Contains(c)) bounds = bounds.Encapsulate(c);
        }

        // Per ribbon scratch (main thread: section regeneration and the component's per-frame meshes), so a cut ribbon allocates nothing.
        [ThreadStatic] private static List<double> uScratch;
        [ThreadStatic] private static List<UvRun.Station> stScratch;
        [ThreadStatic] private static List<Vector3> lScratch, rScratch;
        [ThreadStatic] private static List<byte> aScratch;

        /// <summary>u along the cord at each point: S0 quarter repeats, then one repeat every `tile` cells. The ribbon is cut where u crosses a
        /// whole number (Core/UvRun), so no quad asks the sampler to wrap: 1.7's Map/Transparent clamps `_MainTex`, and a u past 1 drew the
        /// picture's last column along the whole cord (RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN).</summary>
        private static List<UvRun.Station> CutStations(List<V2> pts, double s0, double tile, double distanceBefore = 0)
        {
            List<double> u = uScratch ?? (uScratch = new List<double>());
            List<UvRun.Station> st = stScratch ?? (stScratch = new List<UvRun.Station>());
            u.Clear();
            // High-aspect spliced textures (Strand_ScrapTaped, aspect 32, tile ~2.56 cells) start in dark rubber at u=0..0.25
            // (0.64 cells) so battery/switch/mat ends join consistently in black insulation rather than random tape slivers.
            double cur = (tile > 1.0 ? 0.0 : s0 * 4.0) + distanceBefore / tile;
            for (int i = 0; i < pts.Count; i++)
            {
                if (i > 0) cur += V2.Dist(pts[i - 1], pts[i]) / tile;
                u.Add(cur);
            }
            UvRun.Stations(u, st);
            return st;
        }

        private static Vector3 At(List<Vector3> side, UvRun.Station s) =>
            s.I == 0 ? side[0] : Vector3.LerpUnclamped(side[s.I - 1], side[s.I], (float)s.T);

        /// <summary>The same ribbon as Ribbon, written into plain lists (the component's per-frame meshes use it).</summary>
        internal static void RibbonInto(List<Vector3> verts, List<Vector2> uvs, List<int> tris, List<V2> pts, float width, float y, double s0, double aspect = 4.0)
        {
            if (pts.Count < 2) return;
            int start = verts.Count;
            float hw = width / 2f;
            double tile = width * aspect;   // one texture repeat spans `aspect` widths (CordMaterials.Aspect)
            List<Vector3> ls = lScratch ?? (lScratch = new List<Vector3>()), rs = rScratch ?? (rScratch = new List<Vector3>());
            ls.Clear(); rs.Clear();
            for (int i = 0; i < pts.Count; i++)
            {
                Geo.TanNorm(pts, i, out V2 t, out V2 n);
                V2 l = pts[i] + n * hw, r = pts[i] - n * hw;
                ls.Add(new Vector3((float)l.X, y, (float)l.Z));
                rs.Add(new Vector3((float)r.X, y, (float)r.Z));
            }
            List<UvRun.Station> st = CutStations(pts, s0, tile);
            for (int k = 0; k < st.Count; k++)
            {
                UvRun.Station s = st[k];
                verts.Add(At(ls, s));
                verts.Add(At(rs, s));
                uvs.Add(new Vector2((float)s.U, 1f));
                uvs.Add(new Vector2((float)s.U, 0f));
                if (s.Opens) continue;
                int a = start + 2 * (k - 1);
                tris.Add(a); tris.Add(a + 2); tris.Add(a + 3);
                tris.Add(a); tris.Add(a + 3); tris.Add(a + 1);
            }
        }

        /// <summary>A textured ribbon along a polyline; u runs along the cord (the strip tiles every
        /// 4 widths), v across it. Winding matches Printer_Plane.</summary>
        /// <summary>The cast shadow falls down and to the right of its strand (cells).</summary>
        public static readonly Vector2 ShadowOffset = new Vector2(0.03f, -0.045f);
        /// <summary>Where a strand leaves a fitting its shadow starts under the strand itself (no offset, the strand's own width) and grows to its
        /// full offset and width over <see cref="ShadowGrowLen"/> past <see cref="ShadowHold"/> (cells along the strand from the tip). A shadow cut
        /// square at the tip and shifted by <see cref="ShadowOffset"/> showed as a notch below each strip plug (owner 2026-11-09 "Yes all"); run
        /// back under the fitting instead, its wider offset band showed as a hard-topped dark block beside each plug's boot (Conductor 2026-11-09).</summary>
        public const double ShadowHold = 0.12, ShadowGrowLen = 0.3;
        private const double ShadowFittingReach = 0.35;

        /// <summary>Per point of the strand, how far its shadow has grown (0 = hidden under the strand, 1 = full offset and width); null when
        /// neither end sits in a fitting of the piece (a plug, socket, outlet, box, strip or stub within <see cref="ShadowFittingReach"/>).
        /// A free or whip-trimmed end is left full.</summary>
        internal static float[] ShadowGrow(List<V2> pts, LaidPiece p, bool trimA, bool trimB)
        {
            int n = pts.Count;
            if (n < 2) return null;
            bool inA = !trimA && InFitting(p, pts[0]), inB = !trimB && InFitting(p, pts[n - 1]);
            if (!inA && !inB) return null;
            double[] cum = Geo.CumLen(pts);
            double L = cum[n - 1];
            var k = new float[n];
            for (int i = 0; i < n; i++)
            {
                double g = 1;
                if (inA) g = Math.Min(g, Grow01(cum[i]));
                if (inB) g = Math.Min(g, Grow01(L - cum[i]));
                k[i] = (float)g;
            }
            return k;
        }

        private static double Grow01(double fromTip)
        {
            double t = (fromTip - ShadowHold) / ShadowGrowLen;
            if (t <= 0) return 0;
            if (t >= 1) return 1;
            return t * t * (3 - 2 * t);
        }

        private static bool InFitting(LaidPiece p, V2 tip)
        {
            foreach (CordDecal d in p.Decals)
                if (d.Kind != DecalKind.CableTie && d.Kind != DecalKind.FrayDead && d.Kind != DecalKind.FrayLive
                    && V2.Dist(d.Pos, tip) <= ShadowFittingReach) return true;
            return false;
        }

        /// <summary><see cref="Ribbon"/> seen through a FlowWorks pit's liquid where it lies (CordUnderLiquid): the strand is
        /// printed in runs of equal alpha step (a segment takes the lower step of its two ends), each run with its own texture
        /// offset so the pattern runs on; a hidden run is not printed. Dry everywhere: exactly one Ribbon.</summary>
        private int WetRibbon(Material mat, List<V2> pts, float width, float y, double s0, Vector2 offset,
                              byte[] alpha = null, float uvz = 0f, float[] grow = null)
        {
            int n = pts.Count;
            if (n < 2 || mat == null) return Ribbon(mat, pts, width, y, s0, offset, alpha, uvz, grow);
            var q = new int[n];
            bool wet = false;
            for (int i = 0; i < n; i++)
            {
                q[i] = CordUnderLiquid.StepAt(Map, pts[i].X, pts[i].Z);
                wet |= q[i] < CordUnderLiquid.Steps;
            }
            if (!wet) return Ribbon(mat, pts, width, y, s0, offset, alpha, uvz, grow);
            double[] cum = Geo.CumLen(pts);
            int verts = 0;
            for (int a = 0; a < n - 1;)
            {
                int sq = Math.Min(q[a], q[a + 1]), b = a + 1;
                while (b < n - 1 && Math.Min(q[b], q[b + 1]) == sq) b++;
                Material m = CordUnderLiquid.Faded(mat, sq);
                if (m != null)
                    verts += Ribbon(m, pts.GetRange(a, b - a + 1), width, y, s0, offset,
                                    Part(alpha, a, b), uvz, Part(grow, a, b), distanceBefore: cum[a]);
                a = b;
            }
            return verts;
        }

        private static T[] Part<T>(T[] all, int a, int b)
        {
            if (all == null) return null;
            var res = new T[b - a + 1];
            for (int i = a; i <= b && i < all.Length; i++) res[i - a] = all[i];
            return res;
        }

        private int Ribbon(Material mat, List<V2> pts, float width, float y, double s0, Vector2 offset,
                           byte[] alpha = null, float uvz = 0f, float[] grow = null, double distanceBefore = 0)
        {
            if (pts.Count < 2) return 0;
            LayerSubMesh sm = GetSubMesh(mat);
            int start = sm.verts.Count;
            float hw = width / 2f;
            double tile = width * CordMaterials.Aspect(mat);   // one texture repeat spans the texture's own width over height, in strand widths
            List<UvRun.Station> st = CutStations(pts, s0, tile, distanceBefore);
            if (start + 2 * st.Count > MaxMeshVerts) { OverflowDrops++; return 0; }   // 16-bit index mesh: drop, never corrupt (counted: GPT review #15)
            List<Vector3> ls = lScratch ?? (lScratch = new List<Vector3>()), rs = rScratch ?? (rScratch = new List<Vector3>());
            List<byte> al = aScratch ?? (aScratch = new List<byte>());
            ls.Clear(); rs.Clear(); al.Clear();
            for (int i = 0; i < pts.Count; i++)
            {
                Geo.TanNorm(pts, i, out V2 t, out V2 n);
                // a shadow grows out from under its strand where the strand leaves a fitting (ShadowGrow)
                float g = grow != null && i < grow.Length ? grow[i] : 1f;
                double hwi = grow == null ? hw : (StrandWidth + (width - StrandWidth) * g) / 2f;
                float ox = offset.x * g, oz = offset.y * g;
                V2 l = pts[i] + n * hwi, r = pts[i] - n * hwi;
                ls.Add(new Vector3((float)l.X + ox, y, (float)l.Z + oz));
                rs.Add(new Vector3((float)r.X + ox, y, (float)r.Z + oz));
                al.Add(alpha != null && i < alpha.Length ? alpha[i] : (byte)255);
                Grow(pts[i].X, pts[i].Z);
            }
            for (int k = 0; k < st.Count; k++)
            {
                UvRun.Station s = st[k];
                sm.verts.Add(At(ls, s));
                sm.verts.Add(At(rs, s));
                sm.uvs.Add(new Vector3((float)s.U, 1f, uvz));
                sm.uvs.Add(new Vector3((float)s.U, 0f, uvz));
                byte a8 = s.I == 0 ? al[0] : (byte)Math.Round(al[s.I - 1] + (al[s.I] - al[s.I - 1]) * s.T);
                sm.colors.Add(new Color32(255, 255, 255, a8));
                sm.colors.Add(new Color32(255, 255, 255, a8));
                if (s.Opens) continue;
                int a = start + 2 * (k - 1);
                // previous-left, current-left, current-right, previous-right
                sm.tris.Add(a); sm.tris.Add(a + 2); sm.tris.Add(a + 3);
                sm.tris.Add(a); sm.tris.Add(a + 3); sm.tris.Add(a + 1);
            }
            return 2 * st.Count;
        }

        /// <summary>A decal quad centred on p, its +X (the art's long axis) turned to angle (radians, CCW).</summary>
        private int Quad(Material mat, V2 p, float angle, float sx, float sz, float y, float u0 = 0f, float u1 = 1f, float v0 = 0f, float v1 = 1f)
        {
            LayerSubMesh sm = GetSubMesh(mat);
            int start = sm.verts.Count;
            if (start + 4 > MaxMeshVerts) { OverflowDrops++; return 0; }
            float ca = Mathf.Cos(angle), sa = Mathf.Sin(angle);
            Vector2[] corners = { new Vector2(-sx, -sz), new Vector2(-sx, sz), new Vector2(sx, sz), new Vector2(sx, -sz) };
            Vector2[] uv = { new Vector2(u0, v0), new Vector2(u0, v1), new Vector2(u1, v1), new Vector2(u1, v0) };
            for (int i = 0; i < 4; i++)
            {
                float x = corners[i].x / 2f, z = corners[i].y / 2f;
                float wx = (float)p.X + x * ca - z * sa, wz = (float)p.Z + x * sa + z * ca;
                sm.verts.Add(new Vector3(wx, y, wz));
                sm.uvs.Add(new Vector3(uv[i].x, uv[i].y, 0f));
                sm.colors.Add(new Color32(255, 255, 255, 255));
                Grow(wx, wz);
            }
            sm.tris.Add(start); sm.tris.Add(start + 1); sm.tris.Add(start + 2);
            sm.tris.Add(start); sm.tris.Add(start + 2); sm.tris.Add(start + 3);
            return 4;
        }
    }
}
