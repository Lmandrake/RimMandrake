// Blast soot on things and on pawns (Ignition 0.2.0; bars blast_show_soot_on_things and blast_show_soot_on_pawns; moved in
// from Explosive Knockback 0.2.0's RM_KnockbackSoot.cs). Each hot blast that SubmitBlast handles soots the paintable
// buildings and built floors its air reaches (and the walls and shut doors beside them, on the side that faced it) through
// the vanilla paint slot (Building.ChangePaint) and the terrain colour grid (TerrainGrid.SetTerrainColor), at the darkness
// RM_SootKernel.Level gives; the soot stays until a colonist removes the paint (RM_SootBook gives back the paint the thing
// had) or repaints it (the new paint stays). Living flesh pawns it reaches take the look-only hediff RM_IgnitionSoot,
// drawn as vanilla firefoam is, tinted soot-black; it wears off and washes off. Off (Soot or Blast aftermath): no new
// soot; soot already laid stays until a colonist acts.
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        private RM_SootBook sootBook = new RM_SootBook();

        /// <summary>Things and floor cells that wear blast soot now (the sc_blast reads).</summary>
        public int SootedCount => sootBook.Count;

        private static ColorDef SootColor(string name) => name == null ? null : DefDatabase<ColorDef>.GetNamedSilentFail(name);

        private static string ThingKey(Building b) => "thing:" + b.Position.x + "," + b.Position.z + ":" + b.def.defName;
        private static string FloorKey(IntVec3 c) => "floor:" + c.x + "," + c.z;

        /// <summary>Soot the things, floors and pawns of a handled blast's reach.</summary>
        private void LaySoot(List<BlastCell> reach)
        {
            if (!RM_SootKernel.Enabled(S) || reach == null || reach.Count == 0) return;
            HediffDef pawnSoot = DefDatabase<HediffDef>.GetNamedSilentFail(RM_PawnSootKernel.HediffDefName);
            if (pawnSoot != null)
            {
                foreach (BlastCell bc in reach)
                {
                    var c = new IntVec3(bc.X, 0, bc.Y);
                    if (!c.InBounds(map)) continue;
                    List<Thing> things = c.GetThingList(map);
                    for (int i = things.Count - 1; i >= 0; i--)
                    {
                        if (things[i] is Pawn p
                            && RM_PawnSootKernel.Takes(bc.Strength, p.RaceProps != null && p.RaceProps.IsFlesh, p.Dead))
                            SootPawn(p, pawnSoot, bc.Strength);
                    }
                }
            }
            foreach (BlastCell bc in RM_SootKernel.ThingCells(reach, Width, Height, (x, z) => gameMap.BlocksAir(new Cell2(x, z))))
            {
                var c = new IntVec3(bc.X, 0, bc.Y);
                if (!c.InBounds(map)) continue;
                SootLevel level = RM_SootKernel.Level(bc.Strength);
                List<Thing> things = c.GetThingList(map);
                for (int i = things.Count - 1; i >= 0; i--)
                {
                    Thing t = things[i];
                    if (t is Building b
                        && RM_SootKernel.ThingTakesSoot(b.def.building != null && b.def.building.paintable, b.Destroyed))
                    {
                        string paint = sootBook.Lay(ThingKey(b), false, b.PaintColorDef?.defName, level, RM_SootKernel.ThingSootTicks);
                        ColorDef cd = SootColor(paint);
                        if (cd != null) b.ChangePaint(cd);
                    }
                }
                TerrainDef floor = map.terrainGrid.TerrainAt(c);
                if (floor != null && RM_SootKernel.FloorTakesSoot(floor.IsFloor, floor.IsRoad, floor.IsWater))
                {
                    string paint = sootBook.Lay(FloorKey(c), true, map.terrainGrid.ColorAt(c)?.defName, level, RM_SootKernel.ThingSootTicks);
                    ColorDef cd = SootColor(paint);
                    if (cd != null) map.terrainGrid.SetTerrainColor(c, cd);
                }
            }
            RefreshSootReads();
        }

        private static void SootPawn(Pawn pawn, HediffDef def, double strength)
        {
            Hediff h = pawn.health?.hediffSet?.GetFirstHediffOfDef(def);
            bool fresh = h == null;
            if (fresh) h = pawn.health?.AddHediff(def);
            HediffComp_Disappears wear = (h as HediffWithComps)?.TryGetComp<HediffComp_Disappears>();
            if (wear != null)
            {
                // a new blast renews the soot to the span of this blast's strength, never shorter than what is left
                int span = RM_PawnSootKernel.Span(strength);
                if (span > wear.ticksToDisappear)
                {
                    wear.disappearsAfterTicks = span;
                    wear.ticksToDisappear = span;
                }
            }
            if (fresh) RM_PawnSoot.DrawerFor(pawn).ClearCache();
        }

        /// <summary>The state reads of soot (surface fields sootLevel and pawnSoot): rebuilt from the book and the pawns after
        /// each blast and at each weathering pass.</summary>
        private void RefreshSootReads()
        {
            if (sootLevel == null || pawnSoot == null) return;
            System.Array.Clear(sootLevel, 0, sootLevel.Length);
            System.Array.Clear(pawnSoot, 0, pawnSoot.Length);
            foreach (string key in sootBook.Keys)
            {
                SootLook l = LookSooted(key);
                int level = l.Current == RM_SootKernel.CharredColor ? 2 : l.Current == RM_SootKernel.SmudgedColor ? 1 : 0;
                if (level == 0) continue;
                IntVec3 c = key.StartsWith("thing:") ? (SootedBuilding(key)?.Position ?? IntVec3.Invalid) : FloorCell(key);
                if (c.IsValid && c.InBounds(map)) sootLevel[Idx(c)] = System.Math.Max(sootLevel[Idx(c)], level);
            }
            HediffDef def = DefDatabase<HediffDef>.GetNamedSilentFail(RM_PawnSootKernel.HediffDefName);
            if (def == null) return;
            IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                HediffComp_Disappears wear = (p.health?.hediffSet?.GetFirstHediffOfDef(def) as HediffWithComps)?.TryGetComp<HediffComp_Disappears>();
                if (wear != null && p.Position.InBounds(map)) pawnSoot[Idx(p.Position)] = System.Math.Max(1, wear.ticksToDisappear);
            }
        }

        private static IntVec3 FloorCell(string key)
        {
            string[] xz = key.Substring(6).Split(',');
            return xz.Length == 2 && int.TryParse(xz[0], out int x) && int.TryParse(xz[1], out int z) ? new IntVec3(x, 0, z) : IntVec3.Invalid;
        }

        /// <summary>The thing behind a book key, or null when it is gone.</summary>
        private Building SootedBuilding(string key)
        {
            // "thing:x,z:defName"
            string[] f = key.Substring(6).Split(':');
            if (f.Length != 2) return null;
            string[] xz = f[0].Split(',');
            if (xz.Length != 2 || !int.TryParse(xz[0], out int x) || !int.TryParse(xz[1], out int z)) return null;
            var c = new IntVec3(x, 0, z);
            ThingDef def = DefDatabase<ThingDef>.GetNamedSilentFail(f[1]);
            if (def == null || !c.InBounds(map)) return null;
            return c.GetFirstThing(map, def) as Building;
        }

        private SootLook LookSooted(string key)
        {
            if (key.StartsWith("thing:"))
            {
                Building b = SootedBuilding(key);
                return b == null || b.Destroyed || !b.Spawned ? new SootLook(false, null, false)
                    : new SootLook(true, b.PaintColorDef?.defName, b.Position.Roofed(map));
            }
            string[] xz = key.Substring(6).Split(',');
            if (xz.Length != 2 || !int.TryParse(xz[0], out int x) || !int.TryParse(xz[1], out int z)) return new SootLook(false, null, false);
            var c = new IntVec3(x, 0, z);
            return c.InBounds(map) ? new SootLook(true, map.terrainGrid.ColorAt(c)?.defName, c.Roofed(map)) : new SootLook(false, null, false);
        }

        private void TickSoot(int t)
        {
            if (t % RM_SootKernel.WeatherPassTicks != 0) return;
            foreach (SootRestore r in sootBook.Weather(LookSooted, RM_SootKernel.WeatherPassTicks, map.weatherManager.RainRate))
            {
                ColorDef prev = SootColor(r.Paint);
                if (!r.Floor)
                {
                    Building b = SootedBuilding(r.Key);
                    if (b != null && !b.Destroyed) b.ChangePaint(prev);
                }
                else
                {
                    string[] xz = r.Key.Substring(6).Split(',');
                    if (xz.Length == 2 && int.TryParse(xz[0], out int x) && int.TryParse(xz[1], out int z))
                    {
                        var c = new IntVec3(x, 0, z);
                        if (c.InBounds(map)) map.terrainGrid.SetTerrainColor(c, prev);
                    }
                }
            }
            RefreshSootReads();
        }

        private void ExposeSoot()
        {
            List<string> rows = Scribe.mode == LoadSaveMode.Saving ? sootBook.SaveState() : null;
            Scribe_Collections.Look(ref rows, "sootBook", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                sootBook = new RM_SootBook();
                sootBook.LoadState(rows);
            }
        }
    }

    public static class RM_PawnSoot
    {
        private static readonly ConditionalWeakTable<Pawn, RM_PawnSootDrawer> drawers = new ConditionalWeakTable<Pawn, RM_PawnSootDrawer>();

        public static RM_PawnSootDrawer DrawerFor(Pawn pawn) => drawers.GetValue(pawn, p => new RM_PawnSootDrawer(p));
    }

    public class RM_HediffCompProperties_IgnitionSootWashes : HediffCompProperties
    {
        public RM_HediffCompProperties_IgnitionSootWashes()
        {
            compClass = typeof(RM_HediffComp_IgnitionSootWashes);
        }
    }

    /// <summary>Soot on a pawn washes off in rain (unroofed) or in water (RM_PawnSootKernel.Washes), checked at the game's
    /// rare tick: the soot lasts a day, so a check every 250 ticks is far finer than a player sees it change.</summary>
    public class RM_HediffComp_IgnitionSootWashes : HediffComp
    {
        private bool washed;

        public override bool CompShouldRemove => washed || base.CompShouldRemove;

        public override void CompPostTick(ref float severityAdjustment)
        {
            Pawn p = Pawn;
            if (washed || p == null || !p.Spawned || !p.IsHashIntervalTick(GenTicks.TickRareInterval)) return;
            Map map = p.Map;
            TerrainDef t = p.Position.GetTerrain(map);
            if (RM_PawnSootKernel.Washes(t != null && t.IsWater, map.weatherManager.RainRate, p.Position.Roofed(map))) washed = true;
        }

        public override void CompExposeData()
        {
            base.CompExposeData();
            Scribe_Values.Look(ref washed, "washed");
        }

        public override void CompPostPostRemoved()
        {
            base.CompPostPostRemoved();
            if (Pawn != null) RM_PawnSoot.DrawerFor(Pawn).ClearCache();
        }
    }

    /// <summary>Draws a pawn's soot as vanilla PawnFirefoamDrawer draws foam: a tiled texture masked by the body or head
    /// texture, so the soot lies on the pawn's own shape. The texture is RM_PawnSootKernel's code-made smudge (a dusting
    /// with darker streaks) in its neutral near-black tint; vanilla's firefoam bubbles read as round brown mud spots (the
    /// Ignition 0.2.0 walk, 2026-12-11).</summary>
    [StaticConstructorOnStartup]
    public class RM_PawnSootDrawer : PawnOverlayDrawer
    {
        // Tiled 2.4x so multiple diagonal soot streaks sweep across a pawn torso or muffalo body instead of reading as
        // one uniform dark wash (walk_look_arrival_1, Station 6 Blast).
        private const float TextureScaleFactor = 2.8f;
        private const float TextureTiles = 2.4f;
        private static readonly Color SootTint = new Color((float)RM_PawnSootKernel.Tint[0], (float)RM_PawnSootKernel.Tint[1],
                                                           (float)RM_PawnSootKernel.Tint[2], (float)RM_PawnSootKernel.TintAlpha);
        private static readonly Color HeadTint = new Color((float)RM_PawnSootKernel.HeadTint[0], (float)RM_PawnSootKernel.HeadTint[1],
                                                           (float)RM_PawnSootKernel.HeadTint[2], (float)RM_PawnSootKernel.HeadTintAlpha);
        private static readonly Color AnimalTint = new Color((float)RM_PawnSootKernel.AnimalTint[0], (float)RM_PawnSootKernel.AnimalTint[1],
                                                             (float)RM_PawnSootKernel.AnimalTint[2], (float)RM_PawnSootKernel.AnimalTintAlpha);
        private static Texture2D smudgeTex;
        private static Texture2D animalSmudgeTex;
        private static readonly Dictionary<string, Texture2D> unionMaskCache = new Dictionary<string, Texture2D>();
        private const int MaxUnionMaskCache = 256;
        private string lastApparelSig;

        private static bool IsBodyApparel(Apparel ap)
        {
            ApparelProperties props = ap?.def?.apparel;
            if (props?.layers == null || props.layers.Count == 0) return false;
            ApparelLayerDef last = props.LastLayer;
            if (last == ApparelLayerDefOf.Overhead || last == ApparelLayerDefOf.EyeCover || last == ApparelLayerDefOf.Belt) return false;
            for (int i = 0; i < props.layers.Count; i++)
            {
                ApparelLayerDef l = props.layers[i];
                if (l == ApparelLayerDefOf.Shell || l == ApparelLayerDefOf.Middle || l == ApparelLayerDefOf.OnSkin) return true;
            }
            return false;
        }

        private string ComputeApparelSig()
        {
            List<Apparel> worn = pawn?.apparel?.WornApparel;
            if (worn == null || worn.Count == 0) return "";
            var sb = new System.Text.StringBuilder();
            for (int i = 0; i < worn.Count; i++)
            {
                if (!IsBodyApparel(worn[i])) continue;
                if (sb.Length > 0) sb.Append(',');
                sb.Append(worn[i].def.defName);
            }
            return sb.ToString();
        }

        /// <summary>Clears cached overlay calls if worn body apparel changed (e.g. equipping or dropping a parka)
        /// so the composite silhouette mask always matches the pawn's current clothes.</summary>
        internal void SyncApparelMask()
        {
            string sig = ComputeApparelSig();
            if (lastApparelSig != null && sig != lastApparelSig) ClearCache();
            lastApparelSig = sig;
        }

        /// <summary>Builds a single union alpha mask of the pawn's body and any worn torso apparel (Parka, Duster,
        /// Jacket, etc.) so soot covers the full outer silhouette instead of stopping short at the narrower naked body
        /// and leaving clean side strips (walk_look_arrival_1 Run 12, Station 6 Blast).</summary>
        private Texture2D ResolveMaskTex(Graphic graphic, Rot4 rot, bool isHead, bool isAnimal)
        {
            Texture2D baseTex = graphic.MatAt(rot)?.mainTexture as Texture2D;
            if (baseTex == null || isHead || isAnimal) return baseTex;
            List<Apparel> worn = pawn?.apparel?.WornApparel;
            BodyTypeDef bodyType = pawn?.story?.bodyType;
            if (worn == null || worn.Count == 0 || bodyType == null) return baseTex;
            List<Texture2D> extras = null;
            for (int i = 0; i < worn.Count; i++)
            {
                Apparel ap = worn[i];
                if (!IsBodyApparel(ap)) continue;
                if (!ApparelGraphicRecordGetter.TryGetGraphicApparel(ap, bodyType, false, out ApparelGraphicRecord rec)) continue;
                Texture2D appTex = rec.graphic?.MatAt(rot)?.mainTexture as Texture2D;
                if (appTex == null || appTex == baseTex) continue;
                if (extras == null) extras = new List<Texture2D>(4);
                if (!extras.Contains(appTex)) extras.Add(appTex);
            }
            if (extras == null || extras.Count == 0) return baseTex;

            var keySb = new System.Text.StringBuilder(32);
            keySb.Append(baseTex.GetInstanceID());
            for (int i = 0; i < extras.Count; i++) { keySb.Append(':'); keySb.Append(extras[i].GetInstanceID()); }
            string cacheKey = keySb.ToString();
            if (unionMaskCache.TryGetValue(cacheKey, out Texture2D cached) && cached != null) return cached;

            int w = baseTex.width, h = baseTex.height;
            for (int i = 0; i < extras.Count; i++)
            {
                if (extras[i].width > w) w = extras[i].width;
                if (extras[i].height > h) h = extras[i].height;
            }
            w = System.Math.Max(1, System.Math.Min(256, w));
            h = System.Math.Max(1, System.Math.Min(256, h));

            RenderTexture prev = RenderTexture.active;
            RenderTexture rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear);
            Texture2D scratch = null;
            try
            {
                scratch = new Texture2D(w, h, TextureFormat.RGBA32, false);
                var merged = new Color32[w * h];
                AccumulateMaskAlpha(baseTex, rt, scratch, w, h, merged);
                for (int i = 0; i < extras.Count; i++) AccumulateMaskAlpha(extras[i], rt, scratch, w, h, merged);
                var unionTex = new Texture2D(w, h, TextureFormat.RGBA32, false)
                {
                    wrapMode = TextureWrapMode.Clamp,
                    filterMode = FilterMode.Bilinear,
                    name = "RM_IgnitionSootBodyMask",
                };
                unionTex.SetPixels32(merged);
                unionTex.Apply(false, true);
                if (unionMaskCache.Count < MaxUnionMaskCache) unionMaskCache[cacheKey] = unionTex;
                return unionTex;
            }
            catch (System.Exception)
            {
                return baseTex;
            }
            finally
            {
                RenderTexture.active = prev;
                RenderTexture.ReleaseTemporary(rt);
                if (scratch != null) UnityEngine.Object.Destroy(scratch);
            }
        }

        private static void AccumulateMaskAlpha(Texture2D src, RenderTexture rt, Texture2D scratch, int w, int h, Color32[] dst)
        {
            Graphics.Blit(src, rt);
            RenderTexture.active = rt;
            scratch.ReadPixels(new Rect(0, 0, w, h), 0, 0, false);
            scratch.Apply(false);
            Color32[] px = scratch.GetPixels32();
            if (px == null) return;
            int n = System.Math.Min(dst.Length, px.Length);
            for (int i = 0; i < n; i++)
            {
                if (px[i].a > dst[i].a) dst[i] = px[i];
            }
        }

        /// <summary>The smudge texture, made once from RM_PawnSootKernel.SmudgeAlpha: alpha matches SmudgeAlpha bit-for-bit,
        /// while RGB modulates from lighter dusting (255) down to dark charcoal streaks (45) so streaks read visibly over
        /// the dusting instead of a flat single-colour wash, wrapping seamlessly.</summary>
        private static Texture2D SmudgeTex
        {
            get
            {
                if (smudgeTex != null) return smudgeTex;
                int n = RM_PawnSootKernel.SmudgeTexSize;
                double[] alpha = RM_PawnSootKernel.SmudgeAlpha();
                double lo = 1.0;
                for (int i = 0; i < alpha.Length; i++) if (alpha[i] < lo) lo = alpha[i];
                double span = System.Math.Max(0.01, 1.0 - lo);
                var tex = new Texture2D(n, n, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Bilinear, name = "RM_IgnitionPawnSoot" };
                var px = new Color32[n * n];
                for (int i = 0; i < px.Length; i++)
                {
                    double s = System.Math.Max(0.0, System.Math.Min(1.0, (alpha[i] - lo) / span));
                    byte shade = (byte)System.Math.Round(255.0 - 210.0 * s);
                    px[i] = new Color32(shade, shade, shade, (byte)System.Math.Round(255 * alpha[i]));
                }
                tex.SetPixels32(px);
                tex.Apply(true, true);
                return smudgeTex = tex;
            }
        }

        /// <summary>Animal smudge texture (e.g. muffalo): remaps the dusting floor to a translucent soot veil (0.18) while
        /// keeping darker diagonal charcoal streaks (up to 0.95) so wool colour and facial features remain clear beneath
        /// the soot dusting.</summary>
        private static Texture2D AnimalSmudgeTex
        {
            get
            {
                if (animalSmudgeTex != null) return animalSmudgeTex;
                int n = RM_PawnSootKernel.SmudgeTexSize;
                double[] alpha = RM_PawnSootKernel.SmudgeAlpha();
                double lo = 1.0;
                for (int i = 0; i < alpha.Length; i++) if (alpha[i] < lo) lo = alpha[i];
                double span = System.Math.Max(0.01, 1.0 - lo);
                var tex = new Texture2D(n, n, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Bilinear, name = "RM_IgnitionAnimalSoot" };
                var px = new Color32[n * n];
                for (int i = 0; i < px.Length; i++)
                {
                    double s = System.Math.Max(0.0, System.Math.Min(1.0, (alpha[i] - lo) / span));
                    byte shade = (byte)System.Math.Round(240.0 - 195.0 * s);
                    byte a = (byte)System.Math.Round(255.0 * (0.18 + 0.77 * s));
                    px[i] = new Color32(shade, shade, shade, a);
                }
                tex.SetPixels32(px);
                tex.Apply(true, true);
                return animalSmudgeTex = tex;
            }
        }

        public RM_PawnSootDrawer(Pawn pawn) : base(pawn)
        {
        }

        protected override void WriteCache(CacheKey key, PawnDrawParms parms, List<DrawCall> writeTarget)
        {
            Graphic graphic = key.layer == OverlayLayer.Body ? pawn.Drawer.renderer.BodyGraphic : pawn.Drawer.renderer.HeadGraphic;
            if (graphic == null || key.bodyMesh == null) return;
            Rot4 rot = key.pawnRot;
            Rand.PushState(pawn.thingIDNumber * ((int)key.layer + 7));
            try
            {
                bool flip = (graphic.EastFlipped && rot == Rot4.East) || (graphic.WestFlipped && rot == Rot4.West);
                Mesh mesh = flip ? MeshPool.GridPlaneFlip(Vector2.one * 0.25f) : MeshPool.GridPlane(Vector2.one * 0.25f);
                Vector3 size = key.bodyMesh.bounds.size;
                float scale = size.magnitude * TextureScaleFactor;
                bool isHead = key.layer != OverlayLayer.Body;
                bool isAnimal = pawn.Drawer.renderer.HeadGraphic == null;
                Color tint = isHead ? HeadTint : isAnimal ? AnimalTint : SootTint;
                Texture2D maskTex = ResolveMaskTex(graphic, rot, isHead, isAnimal);
                Material mat = MaterialPool.MatFrom(new MaterialRequest
                {
                    maskTex = maskTex,
                    mainTex = isAnimal ? AnimalSmudgeTex : SmudgeTex,
                    color = tint,
                    shader = ShaderDatabase.FirefoamOverlay,
                });
                Vector3 offset = Rand.InsideUnitCircleVec3 * 2f;
                Vector3 meshSize = mesh.bounds.size * scale;
                writeTarget.Add(new DrawCall
                {
                    overlayMat = mat,
                    matrix = Matrix4x4.Scale(Vector3.one * scale),
                    overlayMesh = mesh,
                    displayOverApparel = true,
                    maskTexScale = new Vector4(meshSize.x / size.x, meshSize.z / size.z),
                    mainTexScale = new Vector4(TextureTiles, TextureTiles, 1f, 1f),
                    mainTexOffset = new Vector4(offset.x, offset.z),
                });
            }
            finally
            {
                Rand.PopState();
            }
        }
    }

    /// <summary>The render node worker of the soot overlay (on the nodes HediffDef RM_IgnitionSoot carries).</summary>
    public class RM_PawnRenderNodeWorker_OverlaySoot : PawnRenderNodeWorker_Overlay
    {
        private static HediffDef def;

        protected override PawnOverlayDrawer OverlayDrawer(Pawn pawn) => RM_PawnSoot.DrawerFor(pawn);

        public override bool CanDrawNow(PawnRenderNode node, PawnDrawParms parms)
        {
            if (def == null) def = DefDatabase<HediffDef>.GetNamedSilentFail(RM_PawnSootKernel.HediffDefName);
            bool ok = base.CanDrawNow(node, parms) && parms.rotDrawMode == RotDrawMode.Fresh && def != null
                && parms.pawn.health?.hediffSet?.HasHediff(def) == true;
            if (ok) RM_PawnSoot.DrawerFor(parms.pawn).SyncApparelMask();
            return ok;
        }
    }
}
