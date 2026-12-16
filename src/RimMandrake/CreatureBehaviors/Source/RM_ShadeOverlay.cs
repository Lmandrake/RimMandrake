using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// TREE_SHADE_BUILD_CROWNS_ON_STILTS (design/RimMandrake/tree_shade_model_2026-10-19.md §4.5; owner card 2026-10-19
    /// Q3: "(2) + an experiment with (3)"), the readable sign of shade, two layers:
    /// - The shade overlay: a toggle in the bottom-right play-settings row, like vanilla's roof and fertility overlays
    ///   (a CellBoolDrawer). Under Direct Sun it shades exactly the cells ExposureAt reads, from the same exposure array,
    ///   deeper blue for deeper shade, so what the player sees is what the pawn feels. Without Direct Sun it shows the
    ///   shade grid the shade-seeking animals read.
    /// - The ground tint under canopy: a subtle, always-on darkening of the ground where a crown's shadow falls, drawn at
    ///   filth altitude (under plants and pawns, which write depth). No new art. Its own setting.
    /// Both rebuild their mesh only when the grid recomputes (GridVersion), never per frame.
    /// </summary>
    [StaticConstructorOnStartup]
    public static class RM_ShadeOverlay
    {
        /// <summary>The overlay toggle; not saved, like a fresh game's vanilla overlays.</summary>
        public static bool showShadeOverlay;

        /// <summary>The live script's reading (live_crown_shadow_experiment.py, live_direct_sun_scenes.py, by
        /// jawa/static_call): what the drawer of this map did, one line of key=value pairs. Read only.</summary>
        public static string CrownShadowReport(Map map)
        {
            RM_MapComponent_ShadeGrid g = map?.GetComponent<RM_MapComponent_ShadeGrid>();
            if (g == null)
            {
                return "grid=none";
            }
            return g.CrownShadowReport();
        }

        /// <summary>DirectSun 0.1.0 (sc_mountain_band_drawn, sc_band_takes_heat_and_light): the rendered shadow layer's
        /// alpha (0..1) at the centre of each requested cell ("x,z;x,z"), or 0 when rendered shadows are off. Format:
        /// "x,z=0.000;..." so one jawa/static_call compares the drawn band with shadegrid_read.</summary>
        public static string DrawnShadowCells(Map map, string cellsSpec)
        {
            RM_MapComponent_ShadeGrid g = map?.GetComponent<RM_MapComponent_ShadeGrid>();
            if (g == null)
            {
                return "grid=none";
            }
            return g.DrawnShadowCells(cellsSpec);
        }

        /// <summary>RIMMANDRAKE_DIRECTSUN_THIS_VERSION_DRAW_THE_REAL_SHADE_FOR: what the game's shadows are drawn along on
        /// this map, read by the live scene (live_direct_sun_scenes.py drawn_* components, by jawa/static_call). Keys:
        /// castVect (the shader's _CastVect x,z,w, the vector every game shadow is drawn along; meaningful for the
        /// current map), clockVect (the base game's own vector by the clock, GenCelestial.GetLightSourceInfo),
        /// gridDir (the shade grid's shadow direction), lph (its cot E), offDeg (degrees between castVect and gridDir),
        /// realShade (DrawsRealShade: the real shade drawn and the base game's building shadows hidden), pinsShadow.</summary>
        public static string ShadowVectorReport(Map map)
        {
            RM_MapComponent_ShadeGrid g = map?.GetComponent<RM_MapComponent_ShadeGrid>();
            if (g == null)
            {
                return "grid=none";
            }
            Vector4 cast = Shader.GetGlobalVector(ShaderPropertyIDs.MapSunLightDirection);
            Vector2 clock = GenCelestial.GetLightSourceInfo(map, GenCelestial.LightType.Shadow).vector;
            Vector2 dir = g.SunShadowDirection;
            RM_MapComponent_PinnedSun pin = RM_MapComponent_PinnedSun.For(map);
            float off = float.NaN;
            Vector2 c2 = new Vector2(cast.x, cast.z);
            if (c2.sqrMagnitude > 1e-8f && dir.sqrMagnitude > 1e-8f)
            {
                off = Vector2.Angle(c2, dir);
            }
            return string.Format(System.Globalization.CultureInfo.InvariantCulture,
                "castVect={0:0.####},{1:0.####},{2:0.###} clockVect={3:0.###},{4:0.###} gridDir={5:0.####},{6:0.####} lph={7:0.####} offDeg={8:0.###} realShade={9} pinsShadow={10} current={11}",
                cast.x, cast.z, cast.w, clock.x, clock.y, dir.x, dir.y, g.SunLengthPerHeight, off, g.DrawsRealShade,
                pin != null && pin.PinsShadow, map == Find.CurrentMap);
        }

        /// <summary>A procedural icon (a sun with a dark half): no texture file.</summary>
        public static readonly Texture2D Icon = MakeIcon();

        private static Texture2D MakeIcon()
        {
            const int N = 32;
            Texture2D t = new Texture2D(N, N, TextureFormat.RGBA32, false);
            Color sun = new Color(1f, 0.82f, 0.35f, 1f);
            Color shade = new Color(0.22f, 0.3f, 0.55f, 1f);
            for (int y = 0; y < N; y++)
            {
                for (int x = 0; x < N; x++)
                {
                    float dx = x - N / 2f + 0.5f;
                    float dy = y - N / 2f + 0.5f;
                    float d = Mathf.Sqrt(dx * dx + dy * dy);
                    Color c = d <= N * 0.42f ? (dx + dy < 0f ? shade : sun) : Color.clear;
                    t.SetPixel(x, y, c);
                }
            }
            t.Apply();
            t.name = "RM_ShadeOverlayIcon";
            return t;
        }

        public static void Postfix_PlaySettings(WidgetRow row, bool worldView)
        {
            if (worldView || row == null || !RM_CreatureBehaviorsSettings.shadeGridEnabled
                || !RM_CreatureBehaviorsSettings.shadeOverlayButton)
            {
                return;
            }
            row.ToggleableIcon(ref showShadeOverlay, Icon,
                "Show shade: where Direct Sun is blocked, and how much (deeper blue is deeper shade). "
              + "It shows exactly the shade your creatures feel: roofs, trees, rock, walls, tents.",
                SoundDefOf.Mouseover_ButtonToggle);
        }
    }

    /// <summary>One drawn crown shadow (RIMMANDRAKE_TRY_RENDERED_CROWN_SHADOW_ON_ONE_GIANT_TREE): its square's centre
    /// and half side in world units, and the crown's opacity.</summary>
    public struct RM_RenderedCrown
    {
        public readonly float x;
        public readonly float z;
        public readonly float half;
        public readonly float opacity;

        public RM_RenderedCrown(float x, float z, float half, float opacity)
        {
            this.x = x;
            this.z = z;
            this.half = half;
            this.opacity = opacity;
        }
    }

    /// <summary>The overlay and tint drawers of one map's shade grid (RM_MapComponent_ShadeGrid.MapComponentUpdate).</summary>
    public class RM_ShadeOverlayDrawers
    {
        private const float OverlayMinShade = 0.05f;
        private const float TintAlpha = 0.24f;

        private readonly RM_MapComponent_ShadeGrid grid;
        private readonly Map map;
        private CellBoolDrawer overlay;
        private int overlayVersion = -1;

        private Texture2D tintLayer;
        private float[] tintAlpha;
        private Color32[] tintPixels;
        private Mesh tintQuad;
        private int tintBuilt;
        private int tintVersion = -1;
        private Material tintMat;   // per drawer, made on the main thread at first draw (a static Material warns at startup)

        // RIMMANDRAKE_TRY_RENDERED_CROWN_SHADOW_ON_ONE_GIANT_TREE: the drawn crown shadows, one map-sized soft alpha layer
        // (RM_SunHeatMath.StampCrownShadow keeps the max, so overlapping crowns cast one shadow, not a darker one) drawn
        // as one quad, rebuilt on GridVersion like the tint. The first try drew one alpha-blended quad per crown; in a
        // forest the overlaps stacked to near black (2026-11-27, ArchSmall, 138 greatboles).
        private const float CrownShadowAlpha = 0.42f;
        // Five texels a cell (RM_SunHeatMath.DrawnTexelsPerCell): the drawn real shade's slanted edges stay straight.
        private const int TexelsPerCell = RM_SunHeatMath.DrawnTexelsPerCell;
        private Texture2D shadowLayer;
        private float[] shadowAlpha;
        private Color32[] shadowPixels;
        private Mesh shadowQuad;
        private Material shadowMat;
        private int shadowVersion = -1;
        private int shadowsBuilt;
        private int shadowsDrawnLastFrame;
        private int bandCellsBuilt;
        private int bandCellsDrawnLastFrame;
        // RIMMANDRAKE_DIRECTSUN_THIS_VERSION_DRAW_THE_REAL_SHADE_FOR: the solids' lee and the gear cover join the same
        // layer by max (one kind of shadow), and each parasol wearer's shade is drawn at the wearer every frame.
        // RIMMANDRAKE_DIRECT_SUN_THE_DRAWN_REAL_SHADE_IS_STAIR_STEPPED: drawn from each caster's swept footprint into
        // leeLayer (texels), never from the grid's cells; leeLengths is the per-cell scratch of StampDrawnShade.
        private float[] leeLayer;
        private float[] leeLengths;
        private int leeCellsBuilt;
        private int leeCellsDrawnLastFrame;
        private int parasolsDrawnLastFrame;
        private Texture2D parasolDisc;
        private readonly Dictionary<int, Material> parasolMats = new Dictionary<int, Material>();
        private int shadowMeshCount;
        private double shadowRebuildMs;
        private readonly System.Diagnostics.Stopwatch drawWatch = new System.Diagnostics.Stopwatch();
        private double drawUsSum;
        private int drawFrames;
        private float frameSecSum;
        private int frameCount;

        public RM_ShadeOverlayDrawers(RM_MapComponent_ShadeGrid grid, Map map)
        {
            this.grid = grid;
            this.map = map;
        }

        /// <summary>The rendered shadow layer's alpha (0..1) at the centre texel of (x, z), or 0 when rendered shadows
        /// are off or no layer is built. DirectSun 0.1.0: lets live_direct_sun_scenes.py read the drawn band.</summary>
        public float DrawnShadowAt(int x, int z)
        {
            if (!RM_CreatureBehaviorsSettings.shadeGridEnabled || shadowAlpha == null || shadowMeshCount == 0
                || x < 0 || z < 0 || x >= map.Size.x || z >= map.Size.z)
            {
                return 0f;
            }
            if (!CrownLayerOn() && !RealShadeOn())
            {
                return 0f;
            }
            int tw = map.Size.x * TexelsPerCell;
            int tx = x * TexelsPerCell + TexelsPerCell / 2;
            int tz = z * TexelsPerCell + TexelsPerCell / 2;
            int idx = tz * tw + tx;
            return idx >= 0 && idx < shadowAlpha.Length ? shadowAlpha[idx] : 0f;
        }

        /// <summary>The live script's one-line reading (RM_ShadeOverlay.CrownShadowReport): shadows built and drawn last
        /// frame, meshes, last rebuild ms, mean drawer µs per frame and mean frame ms since the last reset, plus mountain
        /// band cells built and drawn. reset=true starts a new sample.</summary>
        public string Report(bool reset)
        {
            string r = string.Format(System.Globalization.CultureInfo.InvariantCulture,
                "enabled={0} built={1} drawn={2} meshes={3} rebuildMs={4:0.###} drawUsMean={5:0.###} frameMsMean={6:0.###} frames={7} bandBuilt={8} bandDrawn={9} realShade={10} leeBuilt={11} leeDrawn={12} parasolsDrawn={13}",
                RM_CreatureBehaviorsSettings.renderedCrownShadows, shadowsBuilt, shadowsDrawnLastFrame, shadowMeshCount,
                shadowRebuildMs, drawFrames > 0 ? drawUsSum / drawFrames : 0.0,
                frameCount > 0 ? frameSecSum * 1000f / frameCount : 0f, frameCount,
                bandCellsBuilt, bandCellsDrawnLastFrame, RealShadeOn(), leeCellsBuilt, leeCellsDrawnLastFrame,
                parasolsDrawnLastFrame);
            if (reset)
            {
                drawUsSum = 0;
                drawFrames = 0;
                frameSecSum = 0f;
                frameCount = 0;
            }
            return r;
        }

        public void Update()
        {
            if (map != Find.CurrentMap || RimWorld.Planet.WorldRendererUtility.WorldRendered || !RM_CreatureBehaviorsSettings.shadeGridEnabled)
            {
                return;
            }
            frameSecSum += Time.unscaledDeltaTime;
            frameCount++;
            if (RM_ShadeOverlay.showShadeOverlay && RM_CreatureBehaviorsSettings.shadeOverlayButton)
            {
                if (overlay == null)
                {
                    overlay = new CellBoolDrawer(i => grid.OverlayShade(i) >= OverlayMinShade, () => Color.white,
                        i => Color.Lerp(new Color(0.55f, 0.75f, 1f), new Color(0.05f, 0.1f, 0.6f), grid.OverlayShade(i)),
                        map.Size.x, map.Size.z, 0.45f);
                }
                if (overlayVersion != grid.GridVersion)
                {
                    overlay.SetDirty();
                    overlayVersion = grid.GridVersion;
                }
                overlay.MarkForDraw();
                overlay.CellBoolDrawerUpdate();
            }
            if (RM_CreatureBehaviorsSettings.treeCanopyShadeEnabled && RM_CreatureBehaviorsSettings.canopyGroundTint)
            {
                // The tint skips the drawn shadows' cells, so a switch of the drawn shadow rebuilds it too.
                int tintKey = grid.GridVersion * 2 + (RM_CreatureBehaviorsSettings.renderedCrownShadows ? 1 : 0);
                if (tintVersion != tintKey)
                {
                    RebuildTint();
                    tintVersion = tintKey;
                }
                if (tintBuilt > 0)
                {
                    if (tintMat == null)
                    {
                        tintMat = MaterialPool.MatFrom(tintLayer, ShaderDatabase.Transparent,
                            new Color(0f, 0.03f, 0.02f, TintAlpha));
                    }
                    Graphics.DrawMesh(tintQuad, Vector3.zero, Quaternion.identity, tintMat, 0);
                }
            }
            DrawCrownShadows();
        }

        /// <summary>The crown and band sources of the layer are on (the greatbole experiment's row and its sources).</summary>
        private static bool CrownLayerOn()
        {
            return RM_CreatureBehaviorsSettings.renderedCrownShadows
                && (RM_CreatureBehaviorsSettings.treeCanopyShadeEnabled || RM_CreatureBehaviorsSettings.mountainShadeEnabled);
        }

        /// <summary>The real shade is drawn on this map (RM_MapComponent_ShadeGrid.DrawsRealShade).</summary>
        private bool RealShadeOn()
        {
            return grid.DrawsRealShade;
        }

        private void DrawCrownShadows()
        {
            shadowsDrawnLastFrame = 0;
            bandCellsDrawnLastFrame = 0;
            leeCellsDrawnLastFrame = 0;
            parasolsDrawnLastFrame = 0;
            bool layerOn = CrownLayerOn();
            bool realOn = RealShadeOn();
            if (!layerOn && !realOn)
            {
                return;
            }
            drawWatch.Restart();
            // Rebuild when the grid changes or any source switches on/off (R_drawn_band_one_layer).
            bool crownsOn = layerOn && RM_CreatureBehaviorsSettings.treeCanopyShadeEnabled;
            bool mountainOn = layerOn && RM_CreatureBehaviorsSettings.mountainShadeEnabled;
            int key = grid.GridVersion * 8 + (crownsOn ? 4 : 0) + (mountainOn ? 2 : 0) + (realOn ? 1 : 0);
            if (shadowVersion != key)
            {
                RebuildShadows(crownsOn, mountainOn, realOn);
                shadowVersion = key;
            }
            if (realOn && RM_CreatureBehaviorsSettings.parasolShadeEnabled)
            {
                DrawParasolShade();
            }
            if (shadowsBuilt > 0 || bandCellsBuilt > 0 || leeCellsBuilt > 0)
            {
                if (shadowMat == null)
                {
                    shadowMat = MaterialPool.MatFrom(shadowLayer, ShaderDatabase.Transparent,
                        new Color(0f, 0.02f, 0.03f, CrownShadowAlpha));
                }
                Graphics.DrawMesh(shadowQuad, Vector3.zero, Quaternion.identity, shadowMat, 0);
                shadowsDrawnLastFrame = shadowsBuilt;
                bandCellsDrawnLastFrame = bandCellsBuilt;
                leeCellsDrawnLastFrame = leeCellsBuilt;
            }
            drawWatch.Stop();
            drawUsSum += drawWatch.Elapsed.TotalMilliseconds * 1000.0;
            drawFrames++;
        }

        private void RebuildShadows(bool crownsOn, bool mountainOn, bool realOn)
        {
            System.Diagnostics.Stopwatch w = System.Diagnostics.Stopwatch.StartNew();
            int tw = map.Size.x * TexelsPerCell;
            int th = map.Size.z * TexelsPerCell;
            if (shadowLayer == null)
            {
                shadowLayer = new Texture2D(tw, th, TextureFormat.RGBA32, false)
                {
                    name = "RM_CrownShadowLayer",
                    wrapMode = TextureWrapMode.Clamp,
                    filterMode = FilterMode.Bilinear
                };
                shadowAlpha = new float[tw * th];
                shadowPixels = new Color32[tw * th];
                // Just under the tint (filth altitude, under plants and pawns, which write depth).
                float y = AltitudeLayer.Filth.AltitudeFor() - 0.012f;
                shadowQuad = new Mesh { name = "RM_CrownShadowQuad" };
                shadowQuad.SetVertices(new List<Vector3>
                {
                    new Vector3(0f, y, 0f), new Vector3(0f, y, map.Size.z),
                    new Vector3(map.Size.x, y, map.Size.z), new Vector3(map.Size.x, y, 0f)
                });
                shadowQuad.SetUVs(0, new List<Vector2>
                {
                    new Vector2(0f, 0f), new Vector2(0f, 1f), new Vector2(1f, 1f), new Vector2(1f, 0f)
                });
                shadowQuad.SetTriangles(new[] { 0, 1, 2, 0, 2, 3 }, 0);
                shadowQuad.RecalculateBounds();
            }
            System.Array.Clear(shadowAlpha, 0, shadowAlpha.Length);
            int built = 0;
            if (crownsOn)
            {
                List<RM_RenderedCrown> crowns = grid.RenderedCrowns;
                for (int c = 0; c < crowns.Count; c++)
                {
                    RM_RenderedCrown rc = crowns[c];
                    if (RM_SunHeatMath.StampCrownShadow(shadowAlpha, tw, th, TexelsPerCell, rc.x, rc.z, rc.half,
                        RM_SunHeatMath.CrownShadowCore, rc.opacity) > 0)
                    {
                        built++;
                    }
                }
            }
            // DirectSun 0.1.0 (R_drawn_band_one_layer, R_drawn_reads_grid_sun): the mountain band joins the same layer
            // by max, directly from the shade grid's band array (never a pinned sky's clamped height).
            int bandCells = 0;
            if (mountainOn && grid.MountainBand != null)
            {
                bandCells = RM_MountainShade.StampBandShadow(shadowAlpha, tw, th, TexelsPerCell,
                    grid.MountainBand, map.Size.x, map.Size.z);
            }
            // RIMMANDRAKE_DIRECTSUN_THIS_VERSION_DRAW_THE_REAL_SHADE_FOR: the lee of every solid and standing lee and the
            // cover of every tent. RIMMANDRAKE_DIRECT_SUN_THE_DRAWN_REAL_SHADE_IS_STAIR_STEPPED: each caster's own
            // footprint swept along the sun (RM_SunHeatMath.StampDrawnShade), the shape the grid samples at cell centres
            // (CastInto); stamping the grid's cells drew a staircase of whole cells (his look of 2026-12-15).
            int leeCellCount = 0;
            if (realOn)
            {
                int n = map.Size.x * map.Size.z;
                if (leeLayer == null || leeLayer.Length != shadowAlpha.Length)
                {
                    leeLayer = new float[shadowAlpha.Length];
                }
                if (leeLengths == null || leeLengths.Length != n)
                {
                    leeLengths = new float[n];
                }
                Vector2 dir = grid.SunShadowDirection;
                leeCellCount = RM_SunHeatMath.StampDrawnShade(leeLayer, tw, th, TexelsPerCell, map.Size.x, map.Size.z,
                    grid.DrawnSolids.ToArray(), grid.DrawnGearLee.ToArray(), grid.DrawnGearRects.ToArray(), dir.x, dir.y, grid.CastTipShade,
                    grid.RoofShadeLayer, leeLengths, out int lx0, out int lz0, out int lx1, out int lz1);
                for (int tz = lz0; tz <= lz1; tz++)
                {
                    int row = tz * tw;
                    for (int tx = lx0; tx <= lx1; tx++)
                    {
                        float v = leeLayer[row + tx];
                        if (v > shadowAlpha[row + tx])
                        {
                            shadowAlpha[row + tx] = v;
                        }
                    }
                }
            }
            // An empty layer is uploaded too, so a forest or mountain band that is gone leaves no stale shadow.
            for (int i = 0; i < shadowAlpha.Length; i++)
            {
                shadowPixels[i] = new Color32(255, 255, 255, (byte)(shadowAlpha[i] * 255f + 0.5f));
            }
            shadowLayer.SetPixels32(shadowPixels);
            shadowLayer.Apply(false);
            shadowsBuilt = built;
            bandCellsBuilt = bandCells;
            leeCellsBuilt = leeCellCount;
            shadowMeshCount = (built > 0 || bandCells > 0 || leeCellCount > 0) ? 1 : 0;
            shadowRebuildMs = w.Elapsed.TotalMilliseconds;
        }

        /// <summary>ExposureFor follows the wearer's current cell. The adjacent cover stays where
        /// RefreshParasolLayer stamped it until the next refresh, even if the wearer moves.</summary>
        private void DrawParasolShade()
        {
            List<RM_ParasolWearer> wearers = grid.ParasolWearers;
            if (wearers.Count == 0)
            {
                return;
            }
            Vector2 dir = grid.SunShadowDirection;
            float y = AltitudeLayer.Filth.AltitudeFor() - 0.011f;
            for (int k = 0; k < wearers.Count; k++)
            {
                RM_ParasolWearer w = wearers[k];
                if (w.pawn == null || !w.pawn.Spawned || w.pawn.Map != map)
                {
                    continue;
                }
                if (!RM_SunHeatMath.ParasolDiscs(dir.x, dir.y, w.cover, w.adjacentFactor, out int sx, out int sz,
                    out float wearerAlpha, out float adjacentAlpha))
                {
                    continue;
                }
                DrawDisc(w.pawn.Position.ToVector3ShiftedWithAltitude(y), ParasolDiscSize, wearerAlpha);
                IntVec3 adjacent = w.positionAtRefresh + new IntVec3(sx, 0, sz);
                if (adjacent.InBounds(map))
                {
                    DrawDisc(adjacent.ToVector3ShiftedWithAltitude(y), ParasolDiscSize, adjacentAlpha);
                }
                parasolsDrawnLastFrame++;
            }
        }

        /// <summary>A parasol's drawn disc is a little over one cell, so its soft rim covers the cell's edge.</summary>
        private const float ParasolDiscSize = 1.3f;

        private void DrawDisc(Vector3 centre, float size, float alpha)
        {
            if (alpha <= 0f)
            {
                return;
            }
            if (parasolDisc == null)
            {
                const int N = 32;
                parasolDisc = new Texture2D(N, N, TextureFormat.RGBA32, false)
                {
                    name = "RM_ParasolShadeDisc",
                    wrapMode = TextureWrapMode.Clamp,
                    filterMode = FilterMode.Bilinear
                };
                for (int py = 0; py < N; py++)
                {
                    for (int px = 0; px < N; px++)
                    {
                        float dx = (px + 0.5f) / N * 2f - 1f;
                        float dz = (py + 0.5f) / N * 2f - 1f;
                        float a = RM_SunHeatMath.CrownShadowAlpha(Mathf.Sqrt(dx * dx + dz * dz), 0.55f);
                        parasolDisc.SetPixel(px, py, new Color(1f, 1f, 1f, a));
                    }
                }
                parasolDisc.Apply(false);
            }
            // One material per twentieth of alpha: a handful of materials, never one per frame.
            int q = Mathf.Clamp(Mathf.RoundToInt(alpha * 20f), 1, 20);
            if (!parasolMats.TryGetValue(q, out Material mat))
            {
                mat = MaterialPool.MatFrom(parasolDisc, ShaderDatabase.Transparent,
                    new Color(0f, 0.02f, 0.03f, CrownShadowAlpha * q / 20f));
                parasolMats[q] = mat;
            }
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(centre, Quaternion.identity, new Vector3(size, 1f, size)), mat, 0);
        }

        private void RebuildTint()
        {
            int w = map.Size.x;
            int h = map.Size.z;
            int tw = w * TexelsPerCell;
            int th = h * TexelsPerCell;
            if (tintLayer == null)
            {
                tintLayer = new Texture2D(tw, th, TextureFormat.RGBA32, false)
                {
                    name = "RM_CanopyTintLayer",
                    wrapMode = TextureWrapMode.Clamp,
                    filterMode = FilterMode.Bilinear
                };
                tintAlpha = new float[tw * th];
                tintPixels = new Color32[tw * th];
                float y = AltitudeLayer.Filth.AltitudeFor() - 0.01f;
                tintQuad = new Mesh { name = "RM_CanopyTintQuad" };
                tintQuad.SetVertices(new List<Vector3>
                {
                    new Vector3(0f, y, 0f), new Vector3(0f, y, h),
                    new Vector3(w, y, h), new Vector3(w, y, 0f)
                });
                tintQuad.SetUVs(0, new List<Vector2>
                {
                    new Vector2(0f, 0f), new Vector2(0f, 1f), new Vector2(1f, 1f), new Vector2(1f, 0f)
                });
                tintQuad.SetTriangles(new[] { 0, 1, 2, 0, 2, 3 }, 0);
                tintQuad.RecalculateBounds();
            }
            System.Array.Clear(tintAlpha, 0, tintAlpha.Length);
            int built = 0;
            List<RM_RenderedCrown> crowns = grid.TintCrowns;
            for (int c = 0; c < crowns.Count; c++)
            {
                RM_RenderedCrown rc = crowns[c];
                if (RM_SunHeatMath.StampCrownShadow(tintAlpha, tw, th, TexelsPerCell, rc.x, rc.z, rc.half,
                    RM_SunHeatMath.CrownShadowCore, rc.opacity) > 0)
                {
                    built++;
                }
            }
            if (built > 0 && RM_CreatureBehaviorsSettings.renderedCrownShadows)
            {
                for (int z = 0; z < h; z++)
                {
                    for (int x = 0; x < w; x++)
                    {
                        int ci = z * w + x;
                        if (RM_CreatureBehaviorsSettings.renderedCrownShadows && grid.RenderedCrownOwnsIndex(ci))
                        {
                            for (int dz = 0; dz < TexelsPerCell; dz++)
                            {
                                int row = (z * TexelsPerCell + dz) * tw + x * TexelsPerCell;
                                for (int dx = 0; dx < TexelsPerCell; dx++)
                                {
                                    tintAlpha[row + dx] = 0f;
                                }
                            }
                        }
                    }
                }
            }
            for (int i = 0; i < tintAlpha.Length; i++)
            {
                tintPixels[i] = new Color32(255, 255, 255, (byte)(tintAlpha[i] * 255f + 0.5f));
            }
            tintLayer.SetPixels32(tintPixels);
            tintLayer.Apply(false);
            tintBuilt = built;
        }
    }
}
