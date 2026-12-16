using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>
    /// Aerial art, per cable style (owner review 2026-10-04 B5/B6/B12/B16; owner spec MESSYCONDUIT_STYLED_POLES_1: each look
    /// owns its ground cables, its poles and its hanging cables; B19 split Jawa and Star Wars into two looks):
    ///   * Scrapper (StarWarsJawa): the crude hacked-together scrap mast, a thick dark scrap cable overhead;
    ///   * Industrial (StarWars): thick BLACK rubber cable overhead, tough industrial steel poles;
    ///   * Modern (ExtensionCord): BLACK hanging power lines (the ground cords stay multi-coloured), modern poles;
    ///   * Futuristic (Cybertek): sleek steel cable overhead, sleek angular steel poles.
    /// Per-build style (design messyconduit_style_per_build_design.md, stage 1): each anchor carries its own look in the
    /// engine's style field (StylePicker); its pole art is that style def's graphic, and its geometry, top overlay, lamp
    /// head and cable are looked up by ITS look here. A span draws in its poles' look (when they differ, the larger run's, a tie
    /// to the older: ConduitStyles.SpanLook); a span reads the look's own SpanWire (Aerial/Styles/&lt;Look&gt;/SpanWire) and falls back
    /// to the cable named in <see cref="SpanFallback"/>. Fallen cords and the hanging drop of a cut wire use the
    /// anchor's span cable, never the floor cord (B11). The globals Look/Span/SpanWidth are the DEFAULT look's (the
    /// `style` Mod Setting): legacy unstyled anchors and the switch hookup cable. Rebuilt on a settings change.
    /// </summary>
    [StaticConstructorOnStartup]
    public static class AerialMaterials
    {
        public const string Dir = "RimMandrake/GimmeSomeSlack/";
        public const string AerialDir = "RimMandrake/GimmeSomeSlack/Aerial/";
        public const string AerialStyleDir = AerialDir + "Styles/";
        public static Material Span;
        public static Material PlannedSpan;
        public static Material Shadow;
        public static Material Fallen;
        public static Material Glow;
        public static Material FrayLive;
        public static Material FrayDead;
        public static string SpanPath, BuiltKey = "", Look = "Scrapper";
        /// <summary>The default look's span width (cells), set by Build from <see cref="WidthOf"/>.</summary>
        public static float SpanWidth = WireWidth;
        /// <summary>The default look's ribbon draw scale (LookMats.DrawScale), set by Build.</summary>
        public static float SpanDrawScale = 1f;

        static AerialMaterials() { Build(); }

        public static bool EnsureCurrent()
        {
            string key = CordMaterials.BuiltKey;
            if (key == BuiltKey) return false;
            Build();
            return true;
        }

        public static string LookOf(CordStyle s)
        {
            switch (s)
            {
                case CordStyle.ExtensionCord: return "Modern";
                case CordStyle.Cybertek: return "Futuristic";
                case CordStyle.StarWars: return "Industrial";
                default: return "Scrapper";
            }
        }

        public static string SpanFallback(string look) => Dir + AerialMath.SpanCableRel(look);

        /// <summary>The look's span width (cells). Owner 2026-12-15: the lines read "chonky"; "The current width of the futuristic
        /// lines should be applied to the other styles, and the futuristic should be reduced yet further." Scrapper 0.14,
        /// Industrial 0.10 and Modern 0.095 became Futuristic's 0.095; Futuristic took 0.7 of it (the Conductor's factor).</summary>
        public const float WireWidth = 0.095f;
        public const float FuturisticWidthFactor = 0.7f;

        public static float WidthOf(string look) => look == "Futuristic" ? WireWidth * FuturisticWidthFactor : WireWidth;

        public static void Build()
        {
            CordMaterials.EnsureCurrent();
            byLook.Clear();
            pipeMats.Clear();
            topMats.Clear();
            // the DEFAULT look's set stays in the old globals: hookup cables to switches (ConduitVisuals, stage 2 styles them)
            // and the probes' "look"/"spanPath" fields read it
            LookMats def = For(LookOf(GimmeSomeSlackSettings.style));
            Look = def.Look;
            SpanWidth = def.Width;
            SpanDrawScale = def.DrawScale;
            SpanPath = def.SpanPath;
            Span = def.Span;
            Fallen = Span;
            PlannedSpan = (def.DrawScale > 1f ? Cable(def.SpanPath, def.Look, def.Width, true, new Color(0.55f, 0.85f, 1f, 0.42f)) : Tiled(def.SpanPath, new Color(0.55f, 0.85f, 1f, 0.42f), overhead: true)) ?? Span;
            Shadow = Tiled(AerialDir + "SpanShadow", new Color(0f, 0f, 0f, 0.24f)) ?? Tiled(Dir + "StrandShadow", new Color(0f, 0f, 0f, 0.32f));
            Texture2D glow = RimMandrake.GimmeSomeSlack.SafeTex.Get(Dir + "SparkGlow", false);
            Glow = glow != null ? MaterialPool.MatFrom(new MaterialRequest(glow, ShaderDatabase.MoteGlow)) : null;
            FrayLive = CordMaterials.Decal(RimMandrake.GimmeSomeSlack.Core.DecalKind.FrayLive) ?? Plain(Dir + "EndFrayed_Live", Color.white);
            FrayDead = CordMaterials.Decal(RimMandrake.GimmeSomeSlack.Core.DecalKind.FrayDead) ?? Plain(Dir + "EndFrayed_Dead", Color.white);
            RecordPoleTex();
            BuiltKey = CordMaterials.BuiltKey;
            if (Current.ProgramState == ProgramState.Playing && Find.Maps != null)
                foreach (Map map in Find.Maps)
                {
                    // a default-look change redraws every UNSTYLED (legacy) anchor in the new default: its Thing.Graphic is
                    // cached per thing (styleGraphicInt), so drop that cache; styled anchors keep their own look
                    foreach (Thing t in map.listerThings.AllThings)
                        if (StyleIndex.Is(t.def) && StylePicker.RawStyle(t) == null) styleGraphic(t) = null;
                    // B24: machine hookups to masts / brackets / switches print in the look's cable (ConduitVisuals.PrintCable)
                    map.mapDrawer.WholeMapChanged((ulong)MapMeshFlagDefOf.Things);
                }
        }

        private static readonly AccessTools.FieldRef<Thing, Graphic> styleGraphic = AccessTools.FieldRefAccess<Thing, Graphic>("styleGraphicInt");

        /// <summary>One look's overhead cable: its own SpanWire (Aerial/Styles/&lt;Look&gt;/SpanWire) else the fallback cable,
        /// at the look's width. Built once per look per settings key (cleared by Build).</summary>
        public sealed class LookMats
        {
            public string Look, SpanPath;
            public Material Span;
            /// <summary>Same cable texture at ground StrandQueue (3000) so grounded fallen wires and local drops draw under pole footplates and buildings.</summary>
            public Material GroundSpan;
            /// <summary>The live cut end's frayed tip in this look's cable family (AerialMath.FrayTexFor), drawn the fallen wire's width.</summary>
            public Material Fray;
            /// <summary>The dead cut end's frayed tip in this look's cable family (AerialMath.FrayTexFor(look, false)), drawn the fallen wire's width.</summary>
            public Material FrayDead;
            /// <summary>The cable's core width (cells); its ribbon is drawn the cable draw scale (AerialMath.CableDrawScaleFor) times wider to hold the
            /// softened edges of its texture.</summary>
            public float Width;
            /// <summary>How much wider than <see cref="Width"/> the ribbon is drawn: the cable draw scale (AerialMath.CableDrawScaleFor) for a softened
            /// cable texture, 1 for plain art.</summary>
            public float DrawScale = 1f;
        }

        private static readonly Dictionary<string, Texture2D> cableTex = new Dictionary<string, Texture2D>();
        private static readonly Dictionary<string, float> cableScale = new Dictionary<string, float>();

        private static string CableKey(string path, string look, float width) =>
            path + (AerialMath.CableIsSteel(look) ? "|steel" : "") + "|" + width.ToString("0.0000");

        /// <summary>The draw scale of the cable <see cref="CableTex"/> made (AerialMath.CableDrawScaleFor), 1 when none was made.</summary>
        private static float CableScale(string path, string look, float width) =>
            cableScale.TryGetValue(CableKey(path, look, width), out float f) ? f : 1f;
        private static int cableFailures;

        /// <summary>The overhead cable texture of <paramref name="path"/> for <paramref name="look"/>: the strand art read back through a
        /// render texture and remade by <see cref="AerialMath.CableTexels"/> (transparent edge rows ramped over about a pixel; the
        /// Futuristic look in pale steel). Null when the art is missing; the plain strand when it cannot be read back.</summary>
        private static Texture2D CableTex(string path, string look, float width)
        {
            bool steel = AerialMath.CableIsSteel(look);
            string key = CableKey(path, look, width);
            if (cableTex.TryGetValue(key, out Texture2D have) && have != null) return have;
            Texture2D src = RimMandrake.GimmeSomeSlack.SafeTex.Get(path, false);
            if (src == null || src == BaseContent.BadTex) return null;
            int w = src.width, h = src.height;
            Color32[] px;
            RenderTexture prev = RenderTexture.active;
            RenderTexture rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear);
            Texture2D read = null;
            try
            {
                Graphics.Blit(src, rt);
                RenderTexture.active = rt;
                read = new Texture2D(w, h, TextureFormat.ARGB32, false);
                read.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                read.Apply();
                px = read.GetPixels32();
            }
            catch (System.Exception e)
            {
                if (cableFailures++ == 0) Log.Warning("[GimmeSomeSlack] could not read the overhead cable art " + path + ": " + e.Message + "; it draws unsoftened");
                return null;
            }
            finally
            {
                RenderTexture.active = prev;
                RenderTexture.ReleaseTemporary(rt);
                if (read != null) UnityEngine.Object.Destroy(read);
            }
            var rgba = new byte[w * h * 4];
            for (int i = 0; i < px.Length; i++) { rgba[i * 4] = px[i].r; rgba[i * 4 + 1] = px[i].g; rgba[i * 4 + 2] = px[i].b; rgba[i * 4 + 3] = px[i].a; }
            byte[] o = AerialMath.CableTexels(rgba, w, h, steel, AerialMath.CableFeatherShare(width), out int h2);
            var outPx = new Color32[w * h2];
            for (int i = 0; i < outPx.Length; i++) outPx[i] = new Color32(o[i * 4], o[i * 4 + 1], o[i * 4 + 2], o[i * 4 + 3]);
            var tex = new Texture2D(w, h2, TextureFormat.RGBA32, true) { name = src.name + (steel ? "_CableSteel" : "_Cable"), filterMode = FilterMode.Trilinear };
            tex.wrapModeU = TextureWrapMode.Repeat;
            tex.wrapModeV = TextureWrapMode.Clamp;
            tex.SetPixels32(outPx);
            tex.Apply(true, true);
            cableTex[key] = tex;
            cableScale[key] = (float)AerialMath.CableDrawScaleFor(h, h2);
            return tex;
        }

        /// <summary>The look's overhead cable material (<see cref="CableTex"/>), at the overhead or the ground queue; the plain strand when
        /// its art cannot be read back.</summary>
        private static Material Cable(string path, string look, float width, bool overhead, Color? c = null)
        {
            Texture2D tex = CableTex(path, look, width);
            if (tex == null) return null;
            var req = new MaterialRequest(tex, ShaderDatabase.Transparent, c ?? Color.white);
            req.renderQueue = overhead ? OverheadQueue : CordMaterials.StrandQueue;
            return MaterialPool.MatFrom(req);
        }

        private static readonly Dictionary<string, LookMats> byLook = new Dictionary<string, LookMats>();

        public static LookMats For(string look)
        {
            if (!AerialStyles.IsLook(look)) look = "Scrapper";
            if (byLook.TryGetValue(look, out LookMats m)) return m;
            m = new LookMats { Look = look, Width = WidthOf(look) };
            string own = AerialStyleDir + look + "/SpanWire";
            m.SpanPath = Exists(own) ? own : SpanFallback(look);
            // the look's cable with softened edges (and the Futuristic pale steel): AerialMath.CableTexels, drawn CableDrawScaleFor wide
            string cablePath = CableTex(m.SpanPath, look, m.Width) != null ? m.SpanPath : Dir + "Strand_Jawa";
            m.Span = Cable(cablePath, look, m.Width, true);
            m.GroundSpan = Cable(cablePath, look, m.Width, false);
            if (m.Span != null && m.GroundSpan != null) m.DrawScale = CableScale(cablePath, look, m.Width);
            else
            {
                // the art could not be read back: the plain strand, drawn at its own width
                m.Span = Tiled(m.SpanPath, null, true) ?? Tiled(Dir + "Strand_Jawa", null, true);
                m.GroundSpan = Tiled(m.SpanPath, null, false) ?? Tiled(Dir + "Strand_Jawa", null, false);
            }
            m.Fray = Plain(Dir + AerialMath.FrayTexFor(look), Color.white);
            m.FrayDead = Plain(Dir + AerialMath.FrayTexFor(look, false), Color.white);
            byLook[look] = m;
            return m;
        }

        /// <summary>The look an anchor is drawn in (its own style; an unstyled legacy anchor draws the default look).</summary>
        public static string LookOf(CompAerialAnchor a) => a?.parent == null ? Look : AerialLineProfiles.LookOfThing(a.parent);

        /// <summary>The look a span between two anchors draws in. The run rule keeps a run in one look, so both ends nearly
        /// always agree; when they do not (the moment between a new link and its run check) the larger run wins, a tie goes
        /// to the older (ConduitStyles.SpanLook, owner 2026-10-04). Each side is measured without this span.</summary>
        public static string SpanLookOf(CompAerialAnchor a, CompAerialAnchor b)
        {
            string la = LookOf(a), lb = LookOf(b);
            if (la == lb) return la;
            RM_MapComponent_ConduitRuns runs = a.Map?.GetComponent<RM_MapComponent_ConduitRuns>();
            if (runs == null) return ConduitStyles.SpanLook(la, 0, a.thingIDNumber, lb, 0, b.thingIDNumber, StylePicker.DefaultLook);
            ConduitStyles.Run ra = RM_MapComponent_ConduitRuns.Info(runs.RunOf(a.parent, null, a.parent, b.parent));
            ConduitStyles.Run rb = RM_MapComponent_ConduitRuns.Info(runs.RunOf(b.parent, null, a.parent, b.parent));
            return ConduitStyles.SpanLook(la, ra.Area, ra.Oldest, lb, rb.Area, rb.Oldest, StylePicker.DefaultLook);
        }

        public static LookMats SpanMats(CompAerialAnchor a, CompAerialAnchor b) =>
            a != null && a.Kind == AerialLineKind.Pipe ? PipeMats(a.Ext, LookOf(a)) : For(SpanLookOf(a, b));

        /// <summary>The cable an anchor's own fallen halves draw in: its span material (a pipe pole's pipe span).</summary>
        public static LookMats AnchorMats(CompAerialAnchor a) =>
            a != null && a.Kind == AerialLineKind.Pipe ? PipeMats(a.Ext, LookOf(a)) : For(LookOf(a));

        private static readonly Dictionary<string, LookMats> pipeMats = new Dictionary<string, LookMats>();

        /// <summary>PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE phase 4: a pipe span. Its texture is the def's art-contract path
        /// (spanTexPath, "{look}" filled in), looked up silently; until that art is installed (no pole art before
        /// LINE_WIDTH_JUDGE_ARMS_NOT_INCLUDED) it draws the look's wire as a stand-in. Width: the def's spanWidth (the pipe's
        /// 30 cm, owner's line widths card 2026-10-20), never the wire's.</summary>
        public static LookMats PipeMats(AerialAnchorExtension ext, string look)
        {
            if (!AerialStyles.IsLook(look)) look = "Scrapper";
            string contract = ext?.spanTexPath.NullOrEmpty() == false ? ext.spanTexPath.Replace("{look}", look) : null;
            float width = ext != null && ext.spanWidth > 0f ? ext.spanWidth : WidthOf(look);
            string key = look + "|" + contract + "|" + width.ToString("0.000");
            if (pipeMats.TryGetValue(key, out LookMats m)) return m;
            LookMats wire = For(look);
            m = new LookMats { Look = look, Width = width };
            if (contract != null && Exists(contract))
            {
                m.SpanPath = contract;
                m.Span = Tiled(contract, null, true);
                m.GroundSpan = Tiled(contract, null, false);
            }
            if (m.Span == null)
            {
                m.SpanPath = wire.SpanPath;   // stand-in: the look's wire, drawn at the pipe's width
                m.Span = wire.Span;
                m.GroundSpan = wire.GroundSpan;
                m.DrawScale = wire.DrawScale;
            }
            pipeMats[key] = m;
            return m;
        }

        // ------------------------------------------------------------------ poles: geometry by (look, building)
        // Stage 1 of the per-build style design: no shared ThingDef is edited any more. Each anchor draws its own style's
        // graphic (the engine's Thing.Graphic), and every number below is looked up by the ANCHOR's look.

        /// <summary>State read: the texture each anchor def draws in the DEFAULT look (unstyled/legacy anchors), from the
        /// style defs. Per-anchor textures: AerialProbe "styles".</summary>
        public static readonly Dictionary<string, string> PoleTex = new Dictionary<string, string>();
        /// <summary>Kept for the probes: every look has its own pole art now, so no tinted stand-ins (always empty).</summary>
        public static readonly List<string> PoleStandIns = new List<string>();

        private static void RecordPoleTex()
        {
            PoleTex.Clear();
            foreach (string dn in AerialStyles.StyledDefs)
            {
                ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(dn);
                ThingStyleDef st = StylePicker.StyleFor(d, Look);
                PoleTex[dn] = st?.graphicData?.texPath ?? d?.graphicData?.texPath;
            }
        }


        /// <summary>Per-look pole geometry, measured from each look's own art (PoleGeometryTable, generated): insulator height
        /// (attachZ) and the centre of the cropped top overlay (topOffsetZ), cells above the cell centre. Key "Look/defName".</summary>
        public static readonly Dictionary<string, Vector2> PoleGeometry = PoleGeometryTable.Build();

        /// <summary>Insulator TIPS on each look's crossarm, measured from the look's own art (PoleGeometryTable, generated):
        /// (x across the arm, z height) in cells from the cell centre. Spans end exactly on these (B23).</summary>
        public static readonly Dictionary<string, Vector2[]> InsulatorTable = PoleGeometryTable.Insulators();

        /// <summary>Each look's mast body under its crossarm, measured from its art (MastBodyTable, generated by tools/mast_body_table.py).
        /// Key "Look/defName".</summary>
        public static readonly Dictionary<string, MastBody> MastBodies = MastBodyTable.Build();

        /// <summary>The anchor's mast body in its look, or null (a wall bracket, a pipe pole, an unmeasured def).</summary>
        public static MastBody MastBodyFor(CompAerialAnchor a) =>
            a?.parent?.def != null && AerialStyles.TryLookup(MastBodies, LookOf(a), a.def.defName, out MastBody b) ? b : null;

        /// <summary>The anchor's insulator height in its look (the def's attachZ when the look has no measured row).</summary>
        public static float AttachZ(CompAerialAnchor a) =>
            AerialStyles.TryLookup(PoleGeometry, LookOf(a), a.def.defName, out Vector2 g) ? g.x : a.Ext.attachZ;

        /// <summary>The centre of the anchor's top overlay in its look.</summary>
        public static float TopOffsetZ(CompAerialAnchor a) =>
            AerialStyles.TryLookup(PoleGeometry, LookOf(a), a.def.defName, out Vector2 g) ? g.y : a.Ext.topOffsetZ;

        /// <summary>The mast head drawn above pawns, in the anchor's look (Aerial/Styles/&lt;Look&gt;/&lt;top base name&gt;), else
        /// the def's shared top.</summary>
        public static string TopPathFor(CompAerialAnchor a)
        {
            string ot = a?.Ext?.topTexPath;
            if (ot.NullOrEmpty()) return null;
            string own = AerialStyleDir + LookOf(a) + "/" + ot.Substring(ot.LastIndexOf('/') + 1);
            return Exists(own) ? own : ot;
        }

        /// <summary>The anchor's insulator tips now, as offsets from its BasePoint: a wall bracket's measured insulator; the
        /// look's measured crossarm; else the def's attachZ with its insulatorSpread (-s/2, 0, +s/2), or one insulator.</summary>
        public static List<P2> InsulatorsFor(CompAerialAnchor a)
        {
            var r = new List<P2>();
            ThingDef d = a?.parent?.def;
            if (d == null) return r;
            if (BracketInsulator(a) is Vector2 bi) { r.Add(new P2(bi.x, bi.y)); return r; }
            string look = LookOf(a);
            if (AerialStyles.TryLookup(InsulatorTable, look, d.defName, out Vector2[] xs) && xs.Length > 0)
            {
                for (int i = 0; i < xs.Length; i++) r.Add(AerialMath.SeatOnInsulator(new P2(xs[i].x, xs[i].y), look, i));
                return r;
            }
            float s = a.Ext?.insulatorSpread ?? 0f, z = AttachZ(a);
            if (s > 0.001f) { r.Add(new P2(-s / 2, z)); r.Add(new P2(0, z)); r.Add(new P2(s / 2, z)); }
            else r.Add(new P2(0, z));
            return r;
        }

        private static readonly string[] RotNames = { "North", "East", "South", "West" };
        public static readonly Dictionary<string, P2> BracketTable = BracketGeometryTable.Build();
        public static readonly Dictionary<string, double> BracketPlateEdge = BracketGeometryTable.PlateEdge();
        public static readonly Dictionary<string, double> BracketPlateDepth = BracketGeometryTable.PlateDepth();

        /// <summary>Round 2 (owner 2026-10-04): the look's per-facing bracket draw offset, plate on the wall's outer edge
        /// (AerialMath.BracketDrawOffset); null = no measured art. Written into the bracket style defs at startup
        /// (StylePicker.InjectBracketOffsets).</summary>
        public static Vector3? BracketDrawOffset(string look, int rot)
        {
            if (!BracketPlateEdge.TryGetValue(look + "/" + RotNames[rot & 3], out double e)) return null;
            BracketPlateDepth.TryGetValue(look + "/" + RotNames[rot & 3], out double dp);
            P2 o = AerialMath.BracketDrawOffset(rot, e, dp);
            return new Vector3((float)o.X, 0f, (float)o.Z);
        }

        /// <summary>A wall bracket: where its insulator is in its look, as an offset from the graphic centre
        /// (BracketGeometryTable, measured per Look/rotation). Null = not a bracket, or no measured row (def attachZ).</summary>
        public static Vector2? BracketInsulator(CompAerialAnchor a)
        {
            ThingDef d = a?.parent?.def;
            if (d == null || d != AerialDefOf.RM_AerialWallBracket) return null;
            return AerialStyles.TryLookup(BracketTable, LookOf(a), RotNames[a.parent.Rotation.AsInt & 3], out P2 v) ? new Vector2((float)v.X, (float)v.Z) : (Vector2?)null;
        }

        private static bool Exists(string path)
        {
            Texture2D t = RimMandrake.GimmeSomeSlack.SafeTex.Get(path, false);
            return t != null && t != BaseContent.BadTex;
        }

        /// <summary>Round 6: the render queue of everything drawn OVERHEAD (span cable, mast heads) -- above hoses, cords and
        /// the tap clamp, so a hose lying under a wire is never painted over it (RimMandrake.Shared.Slack.DrawOrder).</summary>
        public static int OverheadQueue => RimMandrake.Shared.Slack.DrawOrder.OverheadQueue(CordMaterials.StrandQueue);

        private static Material Tiled(string path, Color? c = null, bool overhead = false)
        {
            Texture2D tex = RimMandrake.GimmeSomeSlack.SafeTex.Get(path, false);
            if (tex == null) return null;
            tex.wrapMode = TextureWrapMode.Repeat;
            var req = new MaterialRequest(tex, ShaderDatabase.Transparent, c ?? Color.white);
            req.renderQueue = overhead ? OverheadQueue : CordMaterials.StrandQueue;
            return MaterialPool.MatFrom(req);
        }

        private static Material Plain(string path, Color c)
        {
            Texture2D tex = RimMandrake.GimmeSomeSlack.SafeTex.Get(path, true);
            return tex == null ? null : MaterialPool.MatFrom(new MaterialRequest(tex, ShaderDatabase.Transparent, c));
        }

        private static readonly Dictionary<string, Material> topMats = new Dictionary<string, Material>();

        /// <summary>The mast head drawn above pawns (TopPathFor picks the anchor's look).</summary>
        public static Material Top(string texPath)
        {
            if (texPath.NullOrEmpty()) return null;
            Color c = Color.white;
            string key = texPath;
            if (topMats.TryGetValue(key, out Material m)) return m;
            Texture2D tex = RimMandrake.GimmeSomeSlack.SafeTex.Get(texPath, true);
            m = tex == null ? null : MaterialPool.MatFrom(new MaterialRequest(tex, ShaderDatabase.Transparent, c) { renderQueue = OverheadQueue });
            topMats[key] = m;
            return m;
        }
    }
}
