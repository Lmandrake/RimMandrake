// Living faces: the nodes. One setup class adds, for a pawn whose head or body has a record, one small node per part
// (eye, mouth, brow, mark, lamp) as a child of the game's own Head or Body node. The head's picture is never replaced
// or hidden; a part is a small picture laid on it, chosen each frame from the pose the brain left.
// Threads: GraphicsFor and the property block run on the main thread; everything else in the worker may run on a
// drawing thread, so it only reads.
using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RM_Faces
{
    [StaticConstructorOnStartup]
    public static class RM_FaceAssets
    {
        public static readonly Graphic BlankGraphic;
        public static readonly Material Blank;
        public static readonly string[] Frames = { "shut", "half", "open", "l", "r", "u", "d", "gone", "wide", "angry", "afraid", "tired", "on", "rest", "wl", "wr", "smile", "raised", "pained", "sl", "sr", "dim" };
        public static readonly string[] Views = { "south", "east", "north" };
        public const int Shut = 0, Half = 1, Open = 2, L = 3, R = 4, U = 5, D = 6, Gone = 7, Wide = 8, Angry = 9, Afraid = 10, Tired = 11, On = 12, Rest = 13, WideL = 14, WideR = 15, Smile = 16, Raised = 17, Pained = 18, SmileL = 19, SmileR = 20, Dim = 21;

        static RM_FaceAssets()
        {
            BlankGraphic = GraphicDatabase.Get<Graphic_Single>("RM_Faces/blank", ShaderDatabase.Cutout);
            Blank = BlankGraphic.MatSingle;
        }
    }

    public class RM_FacePartProps : PawnRenderNodeProperties
    {
        public RM_FacePart part;
        public RM_FaceDef face;
    }

    public class RM_FaceNodeSetup : DynamicPawnRenderNodeSetup
    {
        private static readonly Dictionary<RM_FacePart, RM_FacePartProps> props = new Dictionary<RM_FacePart, RM_FacePartProps>();

        public override bool HumanlikeOnly => false;

        public static float DefaultLayer(RM_PartKind k)
        {
            switch (k)
            {
                case RM_PartKind.Mouth: return 60.5f;   // over a beard (layer 60), under hair (62): speech was invisible on a bearded man (judge 2e)
                case RM_PartKind.MarkBruise: case RM_PartKind.MarkScar: return 56.5f;
                case RM_PartKind.EyeLeft: case RM_PartKind.EyeRight: return 57f;
                case RM_PartKind.Brow: return 56.8f;
                case RM_PartKind.LampDark: return 58.5f;
                case RM_PartKind.Fixed: return 57.4f;
                case RM_PartKind.Loss: return 59f;      // three layers over the jaw (55.6): nearer ones tie in patches
                case RM_PartKind.Jaw: return 55.5f;
                case RM_PartKind.Maw: return 60.5f;
                default: return 59f;
            }
        }

        private static RM_FacePartProps PropsFor(RM_FaceDef def, RM_FacePart part)
        {
            if (props.TryGetValue(part, out RM_FacePartProps p)) return p;
            p = new RM_FacePartProps
            {
                part = part, face = def,
                nodeClass = typeof(RM_PawnRenderNode_FacePart),
                workerClass = typeof(RM_FacePartWorker),
                parentTagDef = def.onBody ? PawnRenderNodeTagDefOf.Body : PawnRenderNodeTagDefOf.Head,
                pawnType = PawnRenderNodeProperties.RenderNodePawnType.Any,
                rotDrawMode = RotDrawMode.Fresh | RotDrawMode.Rotting,
                baseLayer = part.layer >= 0f ? part.layer : DefaultLayer(part.kind),
                debugLabel = "RM_Face " + part.kind + (part.kind == RM_PartKind.LampGlow || part.kind == RM_PartKind.LampDark ? " " + part.index : ""),
                useGraphic = true
            };
            // a full helmet hides a face as it hides the game's own eyes; a machine's lamp is on its body
            if (!def.onBody) p.skipFlag = RenderSkipFlagDefOf.Eyes;
            props[part] = p;
            return p;
        }

        public override IEnumerable<(PawnRenderNode node, PawnRenderNode parent)> GetDynamicNodes(Pawn pawn, PawnRenderTree tree)
        {
            RM_FaceDef def = null;
            RM_FaceState st = null;
            try { lock (RM_FaceStates.gate) { def = RM_FaceLookup.Find(pawn, tree); st = RM_FaceStates.Set(pawn, def); } }
            catch (Exception e) { st = null; Log.ErrorOnce("[Living faces] finding the record of " + pawn + " failed: " + e, 77120100); }
            if (st == null || def.parts == null && def.slots == null) yield break;
            PawnRenderNodeTagDef tag = def.onBody ? PawnRenderNodeTagDefOf.Body : PawnRenderNodeTagDefOf.Head;
            if (!tree.TryGetNodeByTag(tag, out PawnRenderNode host) || host == null) yield break;
            // the game's depth is coarse: layers two or three apart can tie, and then the later one shows (a mouth cut the tusks), so give them lowest first
            var nodes = new List<RM_PawnRenderNode_FacePart>();
            if (def.slots != null && RM_Looks.PartsOn(def))
                foreach (RM_SlotLook look in RM_Looks.All(pawn, def))
                {
                    if (look.option?.parts == null) continue;
                    foreach (RM_FacePart part in look.option.parts)
                    {
                        RM_FacePartProps sp; lock (RM_FaceStates.gate) sp = PropsFor(def, part);
                        if (tree.ShouldAddNodeToTree(sp)) nodes.Add(new RM_PawnRenderNode_FacePart(pawn, sp, tree) { state = st, part = part, look = look });
                    }
                }
            for (int i = 0; def.parts != null && i < def.parts.Count; i++)
            {
                RM_FacePartProps p; lock (RM_FaceStates.gate) p = PropsFor(def, def.parts[i]);
                if (!tree.ShouldAddNodeToTree(p)) continue;
                RM_PawnRenderNode_FacePart n = new RM_PawnRenderNode_FacePart(pawn, p, tree);
                n.state = st; n.part = def.parts[i];
                nodes.Add(n);
            }
            foreach (RM_PawnRenderNode_FacePart n in nodes.OrderBy(q => q.Props.baseLayer)) yield return (n, null);
        }
    }

    public class RM_PawnRenderNode_FacePart : PawnRenderNode
    {
        public RM_FaceState state;
        public RM_FacePart part;
        public RM_SlotLook look;                // null: a part every head of this record has
        public Material[][] mats = new Material[4][];      // by view; the fourth is the west side, only where a wound makes it differ from the mirrored east
        public float pw = 1.5f, ph = 1.5f;      // the size of the parent's canvas on the map, cells

        public RM_PawnRenderNode_FacePart(Pawn pawn, PawnRenderNodeProperties props, PawnRenderTree tree) : base(pawn, props, tree) { }

        public override GraphicMeshSet MeshSetFor(Pawn pawn) { return MeshPool.GetMeshSetForSize(1f, 1f); }

        public override Graphic GraphicFor(Pawn pawn) { return RM_FaceAssets.BlankGraphic; }

        /// <summary>The planes of the game are not flat: a head rises five layers from its lower left corner to its top. A small part with such a plane of its own sank at its lower left under wider parts of lower layers
        /// (a lekku's tip, the Gand's globes, half a row of tattoos; Dec 27 2026). So each part has the slope the head has at its place: all lie parallel and the layers alone decide.</summary>
        private readonly Mesh[] planes = new Mesh[6];      // view, and three more for the west side
        private static readonly Dictionary<(RM_FacePart, int), Mesh> made = new Dictionary<(RM_FacePart, int), Mesh>();
        public override Mesh GetMesh(PawnDrawParms parms)
        {
            Mesh m = planes[RM_FacePartWorker.View(RM_FacePartWorker.Side(parms)) + (parms.facing == Rot4.West ? 3 : 0)];
            return m != null ? m : base.GetMesh(parms);
        }
        /// <summary>Main thread, with the pictures.</summary>
        private void Plane(int v)
        {
            for (int w = 0; w < 6; w += 3)
            {
                if (!made.TryGetValue((part, v + w), out Mesh m) || m == null)
                {
                    m = MeshMakerPlanes.NewPlaneMesh(Vector2.one, w > 0, true, false); Vector3[] at = m.vertices; Vector2 c = part.Pos(v), s = part.Size(v); if (w > 0) c.x = 1f - c.x;
                    for (int i = 0; i < at.Length; i++) at[i].y = Rise(c.x + at[i].x * s.x, 1f - c.y + at[i].z * s.y);
                    m.vertices = at; m.RecalculateBounds(); made[(part, v + w)] = m;
                }
                planes[v + w] = m;
            }
        }
        /// <summary>How high the plane of the game (MeshMakerPlanes, back lift) stands at a place of it: 0 lower left, 1 upper right.</summary>
        public static float Rise(float x, float z) { return z >= x ? z * 0.0018292684f : x * 0.0007317074f + z * 0.001097561f; }

        protected override IEnumerable<Graphic> GraphicsFor(Pawn pawn)
        {
            List<Graphic> list = new List<Graphic> { RM_FaceAssets.BlankGraphic };
            if (part == null) part = (props as RM_FacePartProps)?.part;
            if (part == null) return list;
            try { Build(pawn, list); }
            catch (Exception e) { Log.ErrorOnce("[Living faces] pictures of " + props.debugLabel + " for " + pawn + " failed: " + e, 77120200 ^ pawn.thingIDNumber); }
            return list;
        }

        private void Build(Pawn pawn, List<Graphic> list)
        {
            Graphic pg = parent != null ? (parent.PrimaryGraphic ?? parent.GraphicFor(pawn)) : null;
            Measure(pawn, pg);
            RM_FaceDef face = (props as RM_FacePartProps)?.face;
            Shader shader; Color color = Color.white, two = Color.white; bool pale = false;
            switch (part.shader)
            {
                case RM_PartShader.Cutout:
                    shader = ShaderDatabase.Cutout;
                    // the white of a painted human eye lies in the shade of its face: on dark skin a plain white glared (judge, Dec 26)
                    if (part.own && face?.bodySkin == "Human" && (part.kind == RM_PartKind.EyeLeft || part.kind == RM_PartKind.EyeRight) && pawn.story != null) color = Color.Lerp(Color.white, pawn.story.SkinColor, 0.32f);
                    break;
                case RM_PartShader.Transparent: shader = ShaderDatabase.Transparent; break;
                case RM_PartShader.Glow: shader = ShaderDatabase.MoteGlow; color = part.color; break;
                default:
                    if (pg != null) { shader = pg.Shader; color = pg.Color; two = pg.ColorTwo; }
                    else { shader = ShaderDatabase.Cutout; if (pawn.story != null) color = pawn.story.SkinColor; }
                    break;
            }
            bool stone = pawn.Drawer.renderer.StatueColor.HasValue && pg != null;
            if (look != null && part.tinted) color = look.Tint;
            if (part.geneTint) color = RM_GeneEyes.Colour(pawn);
            if (stone) { shader = pg.Shader; color = pg.Color; two = pg.ColorTwo; }      // a statue is of one stuff, its eyes too
            // an old scar is paler than dark skin and darker than pale skin; the picture is a dark stroke, so on dark skin it is drawn light
            if (part.kind == RM_PartKind.MarkScar && pawn.story != null && !stone)
            {
                Color k = pawn.story.SkinColor;
                if (k.grayscale < 0.5f) { shader = ShaderDatabase.Transparent; color = Color.Lerp(k, new Color(1f, 0.86f, 0.80f), 0.62f); pale = true; }
            }
            int loss = stone || look != null || face == null || face.cuts == null ? 0 : RM_Losses.Of(pawn, face); bool trim = RM_Losses.Carries(face, part, loss); mats[3] = null;
            for (int v = 0; v < 3; v++)
            {
                mats[v] = null;
                if (part.Pos(v).x < 0f) continue;
                Plane(v);
                Material[] row = null, west = null;
                for (int k = 0; k < RM_FaceAssets.Frames.Length; k++)
                {
                    string path = part.tex + (pale ? "Pale" : "") + "_" + RM_FaceAssets.Frames[k] + "_" + RM_FaceAssets.Views[v];
                    Texture2D pic = ContentFinder<Texture2D>.Get(path, false);
                    if (pic == null) continue;
                    if (path.StartsWith("RM_Faces/")) pic.wrapMode = TextureWrapMode.Clamp;      // a picture that touches its border must not show a hairline of its other side
                    Graphic g = GraphicDatabase.Get<Graphic_Single>(path, shader, Vector2.one, color, two);
                    if (g == null || g.MatSingle == null) continue;
                    if (row == null) row = new Material[RM_FaceAssets.Frames.Length];
                    row[k] = stone ? RM_Stone.Mat(path, color) : g.MatSingle;
                    if (trim)
                    {
                        if (v == 1) { if (west == null) west = new Material[RM_FaceAssets.Frames.Length]; west[k] = Cut(face, loss, path, v, true, shader, color, two) ?? g.MatSingle; }
                        row[k] = Cut(face, loss, path, v, false, shader, color, two) ?? g.MatSingle;
                    }
                    list.Add(g);
                }
                mats[v] = row; if (west != null) mats[3] = west;
            }
        }

        /// <summary>This layer's picture over a head that lost an ear or a horn, or null when the wound does not reach it.</summary>
        private Material Cut(RM_FaceDef face, int loss, string path, int v, bool west, Shader shader, Color color, Color two)
        {
            Texture2D t = RM_Losses.Trim(face, loss, part, path, v, west);
            return t == null ? null : MaterialPool.MatFrom(new MaterialRequest(t, shader, color) { colorTwo = two });
        }

        private void Measure(Pawn pawn, Graphic pg)
        {
            float w = 0f, h = 0f;
            try
            {
                Mesh m = parent?.MeshSetFor(pawn)?.MeshAt(Rot4.South);
                Vector3[] vs = m != null ? m.vertices : null;
                if (vs != null && vs.Length >= 3)
                {
                    float x0 = float.MaxValue, x1 = float.MinValue, z0 = float.MaxValue, z1 = float.MinValue;
                    for (int i = 0; i < vs.Length; i++)
                    {
                        if (vs[i].x < x0) x0 = vs[i].x; if (vs[i].x > x1) x1 = vs[i].x;
                        if (vs[i].z < z0) z0 = vs[i].z; if (vs[i].z > z1) z1 = vs[i].z;
                    }
                    w = x1 - x0; h = z1 - z0;
                }
            }
            catch (Exception) { w = 0f; }
            if (w < 0.05f || h < 0.05f)
            {
                if (pawn.RaceProps.Humanlike)
                    w = h = state != null && state.def.onBody ? HumanlikeMeshPoolUtility.HumanlikeBodyWidthForPawn(pawn) : HumanlikeMeshPoolUtility.HumanlikeHeadWidthForPawn(pawn);
                else if (pg != null) { w = pg.drawSize.x; h = pg.drawSize.y; }
                else w = h = 1.5f;
            }
            pw = w; ph = h;
            if (state != null) state.canvasH = h;
        }
    }

    public class RM_FacePartWorker : PawnRenderNodeWorker
    {
        /// <summary>A beard of ours has its own opening for the mouth: the mouth lies under it (over it, its painted skin cut a bare patch in the beard).</summary>
        public override float LayerFor(PawnRenderNode node, PawnDrawParms parms)
        {
            float f = base.LayerFor(node, parms);
            return f > 60f && node is RM_PawnRenderNode_FacePart n && n.part.kind == RM_PartKind.Mouth && n.state != null && n.state.ownBeard ? 55f : f;
        }

        /// <summary>The side of the head that is seen. Who crawls south is drawn as a turned north view with the south face on it.</summary>
        public static Rot4 Side(PawnDrawParms parms) { return parms.flipHead ? parms.facing.Opposite : parms.facing; }
        public static int View(Rot4 f) { return f == Rot4.South ? 0 : (f == Rot4.North ? 2 : 1); }

        public override bool CanDrawNow(PawnRenderNode node, PawnDrawParms parms)
        {
            if (!base.CanDrawNow(node, parms)) return false;
            RM_PawnRenderNode_FacePart n = node as RM_PawnRenderNode_FacePart;
            if (n == null || n.state == null || n.part == null) return false;
            if (parms.Statue && (n.part.kind == RM_PartKind.LampGlow || n.part.kind == RM_PartKind.LampDark)) return false;      // stone has no light
            if (n.part.whole && RM_Looks.PartsOn(n.state.def)) return false;
            if (n.part.visor) { if (!RM_Looks.PartsOn(n.state.def) || EyesUnder(parms) != 2) return false; }
            else if (n.part.limb == RM_Limb.Stalk && EyesUnder(parms) != 0) return false;
            if (!n.state.def.onBody && parms.flags.FlagSet(PawnRenderFlags.HeadStump)) return false;
            return n.part.Pos(View(Side(parms))).x >= 0f;
        }

        /// <summary>What headgear does to eye stalks. 0: they stand over it (a hat, a hood). 1: the eyes are bound (a blindfold), nothing is drawn.
        /// 2: a mask or a full helmet: the stalks are folded in, and the visor eyes lie on the face BELOW the headgear's layer, so an open visor
        /// shows them and a closed mask hides them (reviews 003 FA3-2 and 004 FA4-2). Reads only.</summary>
        public static int EyesUnder(PawnDrawParms parms)
        {
            List<Apparel> worn = parms.pawn?.apparel?.WornApparel;
            if (worn == null || worn.Count == 0 || !PawnRenderNodeWorker_Apparel_Head.HeadgearVisible(parms)) return 0;
            int r = 0;
            for (int i = 0; i < worn.Count; i++)
            {
                List<BodyPartGroupDef> g = worn[i].def.apparel?.bodyPartGroups;
                if (g == null) continue;
                if (g.Contains(BodyPartGroupDefOf.Eyes)) return 1;
                if (g.Contains(BodyPartGroupDefOf.FullHead)) r = 2;
            }
            return r;
        }

        public override void AppendDrawRequests(PawnRenderNode node, PawnDrawParms parms, List<PawnGraphicDrawRequest> requests)
        {
            // never a null material here: a node with none makes no request and could not show later
            Material m = GetFinalizedMaterial(node, parms) ?? RM_FaceAssets.Blank;
            Mesh mesh = node.GetMesh(parms);
            if (mesh != null) requests.Add(new PawnGraphicDrawRequest(node, mesh, m));
        }

        private static bool Poses(RM_PawnRenderNode_FacePart n, PawnDrawParms parms, out RM_FacePose p, out RM_LampPose lp)
        {
            RM_FaceState st = n.state;
            bool rest = parms.Portrait || parms.Cache || parms.Statue;
            p = rest ? st.rest : st.pose;
            int i = n.part.index; if (i < 0 || i > 3) i = 0;
            lp = rest ? st.lampsRest[i] : st.lamps[i];
            if (n.look != null && st.broken) p = st.rest;      // a head of parts keeps its face whatever fails
            return (n.look != null || !st.broken) && RM_FacesMod.S.enabled;
        }

        /// <summary>Which picture now; -1 for none. Reads only.</summary>
        /// <summary>The picture of the mood; a face without a picture of pain shows it as fear.</summary>
        private static int Mood(Material[] row, ref RM_FacePose p)
        {
            switch (p.brow)
            {
                case 1: return RM_FaceAssets.Angry;
                case 2: return RM_FaceAssets.Afraid;
                case 3: return RM_FaceAssets.Tired;
                case 5: return row[RM_FaceAssets.Pained] != null ? RM_FaceAssets.Pained : RM_FaceAssets.Afraid;
                default: return p.smile ? RM_FaceAssets.Smile : RM_FaceAssets.Rest;
            }
        }

        public static int Frame(RM_PawnRenderNode_FacePart n, PawnDrawParms parms, Material[] row, ref RM_FacePose p, ref RM_LampPose lp)
        {
            RM_FaceState st = n.state;
            bool west = Side(parms) == Rot4.West;
            if (n.part.kind == RM_PartKind.Loss)
            {
                RM_LossKey key = n.part.loss;
                if ((n.part.HideBits & st.loss) != 0) return -1;      // a Weequay's lost jaw keeps the lower braid, unless the braid is gone too
                if (key == RM_LossKey.EyeR && west) key = RM_LossKey.EyeL;      // the west view is the east picture mirrored: it shows his other side
                if (key == RM_LossKey.EarR && west && n.part.made) key = RM_LossKey.EarL;
                return ((n.part.made ? st.made : st.loss) & (int)key) != 0 ? RM_FaceAssets.Gone : -1;
            }
            if ((n.part.HideBits & st.loss) != 0) return -1;
            if (!n.part.InStyle(st.style)) return -1;     // each solution has pictures of its own
            switch (n.part.kind)
            {
                case RM_PartKind.EyeLeft:
                case RM_PartKind.EyeRight:
                {
                    // the west view is the east picture mirrored: the eye it shows is the pawn's other eye
                    bool left = (n.part.kind == RM_PartKind.EyeLeft) != west;
                    // a made eye (bionic) is the game's own picture on this place: nothing of ours covers it (review 006 FA6-2). A stalk stays: it carries the eye
                    if (n.part.limb != RM_Limb.Stalk && (left ? st.madeLeft : st.madeRight)) return -1;
                    // an eye layer of its own has no shut picture: under a shut lid (or when the eye is lost) it is not drawn; the two lie too close and flecks of it came through
                    if ((st.loss & (int)(left ? RM_LossKey.EyeL : RM_LossKey.EyeR)) != 0) return -1;      // the healed socket has a picture of its own
                    if (n.part.own && st.def.paintedEyes && row[RM_FaceAssets.Shut] == null && (left ? p.shutL || st.inp.lostLeft : p.shutR || st.inp.lostRight)) return -1;
                    if (left ? st.inp.lostLeft : st.inp.lostRight) return row[RM_FaceAssets.Gone] != null ? RM_FaceAssets.Gone : RM_FaceAssets.Shut;
                    if (!st.def.lids && (st.inp.asleep || st.inp.unconscious || st.inp.dead) && row[RM_FaceAssets.Dim] != null) return RM_FaceAssets.Dim;      // no lid ever closes over a Rodian's eye: asleep it grows dull
                    if (p.brow == 5 && row[RM_FaceAssets.Pained] != null) return RM_FaceAssets.Pained;      // squeezed shut by the painter, brow and all: no blink over it
                    if (left ? p.shutL : p.shutR) return RM_FaceAssets.Shut;
                    if (n.part.geneTint && !st.geneEyes) return -1;
                    if (st.geneEyes && st.style != RM_Style.BigFeatures) return -1;     // the eye of a gene keeps its colour and glances itself: we only shut the lid over it
                    if (p.brow == 1 && row[RM_FaceAssets.Angry] != null) return RM_FaceAssets.Angry;      // a race's eye has a hard look of its own
                    if (p.brow == 3 && row[RM_FaceAssets.Half] != null) return RM_FaceAssets.Half;
                    float lx = left ? p.lookLx : p.lookRx, lz = left ? p.lookLz : p.lookRz;
                    if (west) lx = -lx;
                    float ax = lx < 0f ? -lx : lx, az = lz < 0f ? -lz : lz;
                    int k = -1;
                    if (ax >= 0.35f || az >= 0.35f) k = ax >= az ? (lx > 0f ? RM_FaceAssets.R : RM_FaceAssets.L) : (lz > 0f ? RM_FaceAssets.U : RM_FaceAssets.D);
                    if (p.smile && p.brow != 2 && p.brow != 5 && row[RM_FaceAssets.Smile] != null)
                        return k == RM_FaceAssets.L && row[RM_FaceAssets.SmileL] != null ? RM_FaceAssets.SmileL : (k == RM_FaceAssets.R && row[RM_FaceAssets.SmileR] != null ? RM_FaceAssets.SmileR : RM_FaceAssets.Smile);
                    if ((p.brow == 2 || p.brow == 5) && row[RM_FaceAssets.Wide] != null)            // fear or pain: the lid flies up
                        return k == RM_FaceAssets.L && row[RM_FaceAssets.WideL] != null ? RM_FaceAssets.WideL : (k == RM_FaceAssets.R && row[RM_FaceAssets.WideR] != null ? RM_FaceAssets.WideR : RM_FaceAssets.Wide);
                    if (k >= 0 && row[k] != null) return k;
                    return p.drawOpenEye || n.part.own ? RM_FaceAssets.Open : -1;
                }
                case RM_PartKind.Mouth:
                    if (p.maw > 0) return -1;
                    if (st.ownChin && n.part.layer >= 0f && n.part.layer < 60f) return -1;      // the dropped chin would show below a beard that does not drop
                    if (p.mouthOpen <= 0.35f)
                    {
                        int m = Mood(row, ref p);
                        return row[m] != null ? m : (row[RM_FaceAssets.Rest] != null ? RM_FaceAssets.Rest : -1);
                    }
                    return p.mouthOpen > 0.75f && row[RM_FaceAssets.Wide] != null ? RM_FaceAssets.Wide : RM_FaceAssets.Open;
                case RM_PartKind.Maw: return p.maw == 0 || (st.loss & (int)RM_LossKey.Jaw) != 0 ? -1 : p.maw == 2 && row[RM_FaceAssets.Wide] != null ? RM_FaceAssets.Wide : RM_FaceAssets.Open;
                case RM_PartKind.Jaw: return p.jawDrop > 0.001f ? RM_FaceAssets.On : -1;   // at rest the head's own chin shows
                case RM_PartKind.Brow:
                {
                    if (p.brow == 4 && row[RM_FaceAssets.Raised] != null) return RM_FaceAssets.Raised;
                    if (!st.def.lids && (st.inp.asleep || st.inp.unconscious || st.inp.dead) && (row[RM_FaceAssets.Dim] != null || row[RM_FaceAssets.Tired] != null)) return row[RM_FaceAssets.Dim] != null ? RM_FaceAssets.Dim : RM_FaceAssets.Tired;     // no lid shuts: the brow sags over the dull eye
                    int m = Mood(row, ref p);
                    return row[m] != null || m != RM_FaceAssets.Smile && m != RM_FaceAssets.Rest ? m : (row[RM_FaceAssets.Rest] != null ? RM_FaceAssets.Rest : -1);
                }
                case RM_PartKind.Fixed: return st.ownChin && (n.part.HideBits & (int)RM_LossKey.Jaw) != 0 ? -1 : RM_FaceAssets.On;      // tattoos of the chin under a painted beard
                case RM_PartKind.MarkBruise: return st.bruise ? RM_FaceAssets.On : -1;
                case RM_PartKind.MarkScar: return st.scar ? RM_FaceAssets.On : -1;
                case RM_PartKind.LampGlow:
                    return RM_FacesMod.S.machineLamps && lp.bright > 0.03f && !lp.dark ? RM_FaceAssets.On : -1;
                case RM_PartKind.LampDark:
                    return RM_FacesMod.S.machineLamps && (n.part.covers || lp.dark || lp.bright < 0.95f) ? RM_FaceAssets.On : -1;
            }
            return -1;
        }

        protected override Material GetMaterial(PawnRenderNode node, PawnDrawParms parms)
        {
            RM_PawnRenderNode_FacePart n = node as RM_PawnRenderNode_FacePart;
            if (n == null || n.state == null || n.part == null) return RM_FaceAssets.Blank;
            if (!Poses(n, parms, out RM_FacePose p, out RM_LampPose lp)) return RM_FaceAssets.Blank;
            Material[] row = Side(parms) == Rot4.West && n.mats[3] != null ? n.mats[3] : n.mats[View(Side(parms))];
            if (row == null) return RM_FaceAssets.Blank;
            int k = Frame(n, parms, row, ref p, ref lp);
            Material m = k >= 0 ? row[k] : null;
            if (m == null && n.look != null && k >= 0) m = row[RM_FaceAssets.Rest] ?? row[RM_FaceAssets.Open];
            if (m == null) return RM_FaceAssets.Blank;
            if (!parms.Portrait && parms.flags.FlagSet(PawnRenderFlags.Invisible)) m = InvisibilityMatPool.GetInvisibleMat(m);
            return m;
        }

        public override Vector3 OffsetFor(PawnRenderNode node, PawnDrawParms parms, out Vector3 pivot)
        {
            Vector3 o = base.OffsetFor(node, parms, out pivot);
            RM_PawnRenderNode_FacePart n = node as RM_PawnRenderNode_FacePart;
            if (n == null || n.state == null || n.part == null) return o;
            int v = View(Side(parms));
            Vector2 pos = n.part.Pos(v);
            if (pos.x < 0f) return o;
            bool west = Side(parms) == Rot4.West;
            float x = (pos.x - 0.5f) * n.pw, z = (0.5f - pos.y) * n.ph;
            if (n.look != null) { x += n.look.dx * n.pw; z -= n.look.dy * n.ph; }
            if (west) x = -x;
            if (Poses(n, parms, out RM_FacePose p, out RM_LampPose lp))
            {
                if (n.part.limb != RM_Limb.None)
                {
                    float a = Swing(n, v, west, ref p);
                    Vector2 h = n.part.Hinge(v);
                    if (n.part.limb == RM_Limb.Stalk && h.x >= 0f)
                    {   // the stalk is pulled into the head, or stretched out of it, along its own line
                        StalkNow(n.part, v, west, ref p, out float _, out float reach);
                        x += reach * (reach > 0f && n.part.reachOut >= 0f ? n.part.reachOut : n.part.reach) * (v == 1 ? (west ? -1f : 1f) : n.part.side) * n.pw;
                    }
                    if (a != 0f && h.x >= 0f)
                    {   // turn about the joint, not about the middle of the picture
                        float hx = (h.x - 0.5f) * n.pw, hz = (0.5f - h.y) * n.ph; if (west) hx = -hx;
                        if (n.look != null) { hx += (west ? -1f : 1f) * n.look.dx * n.pw; hz -= n.look.dy * n.ph; }
                        float rx = x - hx, rz = z - hz, c = Mathf.Cos(a * Mathf.Deg2Rad), s = Mathf.Sin(a * Mathf.Deg2Rad);
                        x = hx + rx * c + rz * s; z = hz - rx * s + rz * c;
                    }
                    if (n.part.limb == RM_Limb.Tusk) z -= p.jawDrop * 0.6f * n.ph;
                    else if (n.part.limb == RM_Limb.Snout) z += (p.mouthOpen * 0.016f + (p.perk > 0f ? p.perk * 0.006f : 0f)) * p.limb * n.ph;
                }
                switch (n.part.kind)
                {
                    case RM_PartKind.EyeLeft:
                    case RM_PartKind.EyeRight:
                        if (n.part.slides)
                        {
                            bool left = (n.part.kind == RM_PartKind.EyeLeft) != west;
                            x += (left ? p.eyeLx : p.eyeRx) * n.pw; z += (left ? p.eyeLz : p.eyeRz) * n.ph;
                        }
                        break;
                    // a mouth cut from the painting holds its own dropped jaw and lies flush with the head: moved or enlarged it shows as a square (walk sitting 1)
                    case RM_PartKind.Mouth: if (n.part.grows) z -= p.jawDrop * n.ph; else if (n.part.withJaw) z -= p.jawDrop * 0.5f * n.ph; break;
                    case RM_PartKind.Jaw: z -= p.jawDrop * 0.5f * n.ph; break;   // stretched down from its upper edge (see ScaleFor): no step at the sides
                    case RM_PartKind.LampGlow:
                    case RM_PartKind.LampDark:
                        if (n.part.slides) { x += lp.slide * n.part.room * n.part.slideAxis.x * n.pw; z += lp.slide * n.part.room * n.part.slideAxis.y * n.ph; }
                        break;
                }
            }
            o.x += x; o.z += z;
            return o;
        }

        private static void StalkNow(RM_FacePart q, int v, bool west, ref RM_FacePose p, out float up, out float reach)
        {
            bool left = (q.kind == RM_PartKind.EyeLeft) != west;
            RM_FaceMath.Stalk(ref p, left, v == 1 ? (west ? -1f : 1f) : q.side, out up, out reach);
        }

        /// <summary>Degrees, clockwise on the screen, of a part that has a joint.</summary>
        private static float Swing(RM_PawnRenderNode_FacePart n, int v, bool west, ref RM_FacePose p)
        {
            RM_FacePart q = n.part;
            if (q.limb != RM_Limb.Ear && q.limb != RM_Limb.Stalk) return 0f;
            if (q.limb == RM_Limb.Stalk)
            {
                StalkNow(q, v, west, ref p, out float up, out float _);
                float b = -up * q.swing * (v == 1 ? 1f : q.side);
                return west ? -b : b;
            }
            float a = -p.perk * q.swing * p.limb * (v == 1 ? 1f : q.side);     // up is anticlockwise for a part on the right; in profile the tip lies behind
            return west ? -a : a;
        }

        public override Quaternion RotationFor(PawnRenderNode node, PawnDrawParms parms)
        {
            Quaternion r = base.RotationFor(node, parms);
            RM_PawnRenderNode_FacePart n = node as RM_PawnRenderNode_FacePart;
            if (n == null || n.state == null || n.part == null || n.part.limb == RM_Limb.None || !Poses(n, parms, out RM_FacePose p, out RM_LampPose _)) return r;
            float a = Swing(n, View(Side(parms)), Side(parms) == Rot4.West, ref p);
            return a == 0f ? r : r * Quaternion.AngleAxis(a, Vector3.up);
        }

        public override Vector3 ScaleFor(PawnRenderNode node, PawnDrawParms parms)
        {
            Vector3 s = base.ScaleFor(node, parms);
            RM_PawnRenderNode_FacePart n = node as RM_PawnRenderNode_FacePart;
            if (n == null || n.state == null || n.part == null) return s;
            Vector2 size = n.part.Size(View(Side(parms)));
            float f = 1f;
            if (n.part.grows && Poses(n, parms, out RM_FacePose p, out RM_LampPose lp))
            {
                switch (n.part.kind)
                {
                    case RM_PartKind.EyeLeft: case RM_PartKind.EyeRight: if (p.eyeScale > 0f) f = p.eyeScale; break;
                    case RM_PartKind.Mouth: if (p.mouthScale > 0f) f = p.mouthScale; break;
                    case RM_PartKind.LampGlow: if (lp.size > 0f) f = lp.size; break;
                }
            }
            if (n.part.kind == RM_PartKind.Jaw && size.y > 0f && Poses(n, parms, out RM_FacePose jp, out RM_LampPose _)) size.y += jp.jawDrop;
            if (f > n.part.growMax) f = n.part.growMax;
            if (n.look != null) f *= n.look.scale;
            s.x *= size.x * n.pw * f; s.z *= size.y * n.ph * f;
            return s;
        }

        public override void PreDraw(PawnRenderNode node, Material mat, PawnDrawParms parms)
        {
            RM_PawnRenderNode_FacePart n = node as RM_PawnRenderNode_FacePart;
            if (n != null && n.state != null && parms.pawn != null) RM_FaceBrain.Touch(parms.pawn, n.state);
            base.PreDraw(node, mat, parms);
        }

        public override MaterialPropertyBlock GetMaterialPropertyBlock(PawnRenderNode node, Material material, PawnDrawParms parms)
        {
            MaterialPropertyBlock block = base.GetMaterialPropertyBlock(node, material, parms) ?? node.MatPropBlock;
            RM_PawnRenderNode_FacePart n = node as RM_PawnRenderNode_FacePart;
            if (n == null || n.state == null || n.part == null || parms.Statue) return block;
            RM_PartKind kind = n.part.kind;
            if (kind != RM_PartKind.LampGlow && kind != RM_PartKind.LampDark)
            {
                if (n.part.shader == RM_PartShader.Skin && !n.part.tinted && !n.part.geneTint) RM_HeadActSubWorker.Flush(parms, n.state, block);      // a lid keeps the colour of its head
                return block;
            }
            Poses(n, parms, out RM_FacePose p, out RM_LampPose lp);
            if (kind == RM_PartKind.LampGlow)
            {
                Color c = n.part.color;
                c = Color.Lerp(c, Color.white, Mathf.Clamp01(lp.white) * n.part.whiteMost);
                c = Color.Lerp(c, new Color(1f, 0.12f, 0.08f), Mathf.Clamp01(lp.red));
                float b = Mathf.Clamp(lp.bright, 0f, 1.6f);
                if (n.part.halo)
                {   // a coloured mist, not added light: on a cream head added light is only paler cream. It is gone in the dark half of a pulse
                    c.a = Mathf.Clamp01((b - 0.25f) * 0.75f) * parms.tint.a;
                    block.SetColor(ShaderPropertyIDs.Color, c);
                    return block;
                }
                c.r *= b; c.g *= b; c.b *= b; c.a = Mathf.Clamp01(b);
                block.SetColor(ShaderPropertyIDs.Color, parms.tint * c);
            }
            else
            {
                float a = lp.dark || n.part.covers ? 1f : Mathf.Clamp01(1f - lp.bright);
                Color c = parms.tint; c.a *= a;
                block.SetColor(ShaderPropertyIDs.Color, c);
            }
            return block;
        }
    }

    /// <summary>Tilts, leans and nods the game's own Head node; hair, hats, hoods and our parts are its children and
    /// follow. Added to the Humanlike tree by an XML patch. One instance serves every pawn: no fields.</summary>
    public class RM_HeadActSubWorker : PawnRenderSubWorker
    {
        protected virtual bool ForBody => false;

        protected bool Acts(PawnDrawParms parms, out RM_FaceState st)
        {
            st = null;
            if (parms.Portrait || parms.Cache || parms.Statue || parms.crawling) return false;
            RM_FacesSettings s = RM_FacesMod.S;
            if (!s.enabled || !s.headActing) return false;
            if (!RM_FaceStates.TryGet(parms.pawn, out st)) return false;
            // lying, only the lidless sleeper's droop shows (a turn of the head, no slide)
            if ((parms.flipHead || parms.posture != PawnPosture.Standing) && !st.droopLying) return false;
            return !st.broken && st.def.headActs && st.def.onBody == ForBody;
        }

        public override void TransformRotation(PawnRenderNode node, PawnDrawParms parms, ref Quaternion rotation)
        {
            if (!Acts(parms, out RM_FaceState st)) return;
            float a = st.pose.headAngle;
            if (a != 0f) rotation *= Quaternion.AngleAxis(a, Vector3.up);
        }

        /// <summary>On a woman's painted torso the head is a little smaller, about its chin: at the game's size it looked large and threatening (the owner, Dec 26). Portraits and the lying too.</summary>
        private float Small(PawnDrawParms parms, out RM_FaceState st)
        {
            st = null;
            if (ForBody || parms.pawn?.story?.bodyType != BodyTypeDefOf.Female || !RM_FaceStates.TryGet(parms.pawn, out st) || !st.ownBody || st.def.bodySkin == null) return 1f;      // no painted woman's torso at 18: then a girl's head is not small either, or it would grow on her birthday
            return RM_FacesMod.S.enabled && RM_FacesMod.S.paintedBodies ? st.def.womanHead : 1f;
        }

        public override void TransformScale(PawnRenderNode node, PawnDrawParms parms, ref Vector3 scale)
        {
            float k = Small(parms, out RM_FaceState _); if (k != 1f) { scale.x *= k; scale.z *= k; }
            if (!Acts(parms, out RM_FaceState st) || parms.posture != PawnPosture.Standing) return;
            scale.z *= 1f + st.pose.squash + st.pose.loom; scale.x *= 1f - st.pose.squash * 0.6f + st.pose.loom;
        }

        public override void TransformOffset(PawnRenderNode node, PawnDrawParms parms, ref Vector3 offset, ref Vector3 pivot)
        {
            float k = Small(parms, out RM_FaceState w); if (k != 1f)
            {
                offset.z -= (1f - k) * 0.184f * w.canvasH;      // the chin stays where it is
                if (parms.facing.IsHorizontal) offset.x += (parms.facing == Rot4.East ? -1f : 1f) * (0.027f + w.def.womanShift) * w.canvasH;       // in profile it sat too far before the neck (judges, Dec 26)
            }
            if (!ForBody && parms.facing.IsHorizontal && parms.pawn != null && RM_FaceStates.TryGet(parms.pawn, out RM_FaceState o) && o.ownBody && o.def.profileShift != Vector2.zero && RM_FacesMod.S.enabled && RM_FacesMod.S.paintedBodies)
            {
                offset.x += (parms.facing == Rot4.East ? -1f : 1f) * o.def.profileShift.x * o.canvasH; offset.z -= o.def.profileShift.y * o.canvasH;
            }
            if (!Acts(parms, out RM_FaceState st)) return;
            if (parms.posture != PawnPosture.Standing) return;
            RM_FacePose p = st.pose;
            // turn about the neck, not about the middle of the canvas
            float d = st.def.neck * st.canvasH, rad = p.headAngle * 0.0174532924f;
            offset.x += p.headDx + d * Mathf.Sin(rad);
            offset.z += p.headDz - d + d * Mathf.Cos(rad);
        }

        public override void EditMaterialPropertyBlock(PawnRenderNode node, Material material, PawnDrawParms parms, ref MaterialPropertyBlock block)
        {
            // main thread, once per drawn frame: the place where the brain steps
            if (parms.pawn != null && RM_FaceStates.TryGet(parms.pawn, out RM_FaceState st) && st.def.onBody == ForBody)
            {
                RM_FaceBrain.Touch(parms.pawn, st);
                if (!ForBody) Flush(parms, st, block);
            }
        }

        /// <summary>The blood rises to an angry head: the sign that is seen from afar (review 003, FA3-8). Head and lids alike.</summary>
        internal static void Flush(PawnDrawParms parms, RM_FaceState st, MaterialPropertyBlock block)
        {
            float k = st.pose.flush;
            if (k <= 0f || block == null || st.broken || st.def.machine || parms.Portrait || parms.Cache || parms.Statue || !RM_FacesMod.S.enabled || !RM_FacesMod.S.headActing) return;
            if (st.def.paintedEyes) k *= st.def.bodySkin == null ? 0.28f : (st.def.bodySkin == "Human" ? 0.2f : 0f);      // a painted face has its own frown: a tomato red head on a pale body was a comic's sign; red on a green skin gave an olive head on a green body
            Color c = block.GetColor(ShaderPropertyIDs.Color);
            block.SetColor(ShaderPropertyIDs.Color, new Color(Mathf.Lerp(c.r, Mathf.Max(c.r, 0.80f), k), Mathf.Lerp(c.g, c.g * 0.45f, k), Mathf.Lerp(c.b, c.b * 0.40f, k), c.a));
        }
    }

    /// <summary>The Jawa of JawaRules hangs his hood, his two lights, his hat and his mask on the root and draws no head node, so the acting that sits on that node never reached him: he was a still
    /// picture (review 012, FA12-1). This one goes on each of those nodes and turns them all about the one neck, so both lights stay in the hood. No reference to that mod: it is found by name.</summary>
    public class RM_HoodActSubWorker : RM_HeadActSubWorker
    {
        private const string Mark = "Jawa ";
        private static readonly HashSet<string> moved = new HashSet<string> { Mark + "Hood", Mark + "BareHood", Mark + "Light", Mark + "Hat", Mark + "Mask" };
        private static float neckZ = -0.12f;      // JawaBody.NeckZ, read at start
        private const float Gain = 2.2f, Most = 16f, Slide = 1.4f, Nod = 0.7f;      // his hood is small and near its neck: a man's six degrees moved his lights by less than a pixel (seen Dec 29 2026)

        public static void Patch(Harmony h)
        {
            Type node = AccessTools.TypeByName("RimMandrake.StarWars.JawaRules.JawaKitNode");
            if (node == null) return;             // no Jawa Rules, or an old one that draws him on the game's own head
            System.Reflection.ConstructorInfo make = node.GetConstructors().FirstOrDefault(c => c.GetParameters().Length > 1 && typeof(PawnRenderNodeProperties).IsAssignableFrom(c.GetParameters()[1].ParameterType));
            if (make == null) { Log.Warning("[Living faces] the Jawa's hood was not found: it stays still"); return; }
            try { if (AccessTools.Field(AccessTools.TypeByName("RimMandrake.StarWars.JawaRules.JawaBody"), "NeckZ")?.GetRawConstantValue() is float f) neckZ = f; } catch (Exception) { }
            h.Patch(make, prefix: new HarmonyMethod(typeof(RM_HoodActSubWorker), nameof(Made)));
        }
        /// <summary>Before the node is built, because its list of workers is made then.</summary>
        private static void Made(PawnRenderNodeProperties __1)
        {
            if (__1?.debugLabel == null || !moved.Contains(__1.debugLabel)) return;
            if (__1.subworkerClasses == null) __1.subworkerClasses = new List<Type>();
            if (!__1.subworkerClasses.Contains(typeof(RM_HoodActSubWorker))) __1.subworkerClasses.Add(typeof(RM_HoodActSubWorker));
        }

        private static PawnRenderNode Hood(PawnRenderNode node)
        {
            PawnRenderNode[] all = node.parent?.children;
            if (all != null) foreach (PawnRenderNode n in all) if (n.Props.debugLabel == Mark + "Hood" || n.Props.debugLabel == Mark + "BareHood") return n;
            return null;
        }

        public override void TransformOffset(PawnRenderNode node, PawnDrawParms parms, ref Vector3 offset, ref Vector3 pivot)
        {
            if (!Acts(parms, out RM_FaceState st)) return;
            PawnRenderNode hood = Hood(node); if (hood == null) return;
            // where the neck lies in the root's own space: the hood's picture is a whole Jawa, so its middle and its scale say it
            Vector3 neck = hood.Worker.OffsetFor(hood, parms, out Vector3 _); neck.z += neckZ * hood.Worker.ScaleFor(hood, parms).z;
            float rad = Angle(st) * Mathf.Deg2Rad, sin = Mathf.Sin(rad), cos = Mathf.Cos(rad), x = offset.x - neck.x, z = offset.z - neck.z;
            offset.x = neck.x + x * cos + z * sin; offset.z = neck.z - x * sin + z * cos;
            if (parms.posture != PawnPosture.Standing) return;
            offset.x += st.pose.headDx * Slide; offset.z += st.pose.headDz * Nod;
        }

        private static float Angle(RM_FaceState st) => Mathf.Clamp(st.pose.headAngle * Gain, -Most, Most);
        public override void TransformRotation(PawnRenderNode node, PawnDrawParms parms, ref Quaternion rotation)
        {
            if (Acts(parms, out RM_FaceState st) && Hood(node) != null) rotation *= Quaternion.AngleAxis(Angle(st), Vector3.up);
        }

        /// <summary>Cloth neither swells nor shrinks, and the lights must stay in it.</summary>
        public override void TransformScale(PawnRenderNode node, PawnDrawParms parms, ref Vector3 scale) { }

        public override void EditMaterialPropertyBlock(PawnRenderNode node, Material material, PawnDrawParms parms, ref MaterialPropertyBlock block)
        {
            if (parms.pawn != null && RM_FaceStates.TryGet(parms.pawn, out RM_FaceState st) && !st.def.onBody) RM_FaceBrain.Touch(parms.pawn, st);      // the brain steps; no blood rises into cloth
        }
    }

    /// <summary>With "Painted bodies and hair" off, the game's own hair stands on a painted head, whose eyes sit higher than those of the game's flat head: a deep fringe covered both (review 011 and 012, FA11-9;
    /// about twenty of the game's hairs do it, seen Dec 29 2026). There such a hair is lifted, no further than until one eye is clear. A hair that hides both eyes even then is a curtain by its cut and stays.</summary>
    public class RM_FringeSubWorker : PawnRenderSubWorker
    {
        private const float Most = 0.11f, Back = 0.08f, Step = 0.01f, Clear = 0.85f;
        /// <summary>By hair and head (the young have their own): up from the front; back and up from the side, in parts of the head's canvas. Read by the drawing threads: replaced whole, never changed.</summary>
        private static volatile Dictionary<string, Vector3> lift = new Dictionary<string, Vector3>();
        private static string Key(HairDef h, RM_FaceDef d) => h.defName + "|" + d.defName;

        /// <summary>Main thread, when the hair's picture is chosen.</summary>
        public static void Measure(Pawn pawn, Graphic hair)
        {
            if (RM_FacesMod.S.paintedBodies || !UnityData.IsInMainThread || pawn.story?.hairDef == null) return;
            RM_FaceDef d = RM_FaceLookup.ByHead(pawn); if (d == null || !d.paintedEyes || d.parts == null) return;
            string key = Key(pawn.story.hairDef, d); if (lift.ContainsKey(key)) return;
            Vector3 v = Vector3.zero;
            try { v.x = Least(d, hair.MatSouth?.mainTexture, 0, 0f).y; Vector2 e = Least(d, hair.MatEast?.mainTexture, 1, Back); v.y = e.x; v.z = e.y; }
            catch (Exception e) { Log.WarningOnce("[Living faces] the fringe of " + pawn.story.hairDef + " was not measured: " + e.Message, 77120781); }
            lift = new Dictionary<string, Vector3>(lift) { [key] = v };
        }
        /// <summary>The smallest move (back, up) of the hair that leaves one eye clear in this view; none when no move does.</summary>
        private static Vector2 Least(RM_FaceDef d, Texture t, int view, float back)
        {
            var eyes = new List<RM_FacePart>();
            foreach (RM_FacePart p in d.parts) if ((p.kind == RM_PartKind.EyeLeft || p.kind == RM_PartKind.EyeRight) && p.Pos(view).x >= 0f && p.Size(view).x > 0f) eyes.Add(p);
            if (t == null || eyes.Count == 0) return Vector2.zero;
            const int n = 128; byte[] b = RM_Losses.Bytes(t, n, n); Vector2 best = Vector2.zero; float cost = float.MaxValue;
            for (float x = 0f; x <= back + 0.001f; x += Step) for (float u = 0f; u <= Most + 0.001f; u += Step)
            {
                if (x + u >= cost) break;
                float free = 0f; foreach (RM_FacePart p in eyes) free = Mathf.Max(free, Free(b, n, p.Pos(view) + new Vector2(x, 0f), p.Size(view), u));
                if (free >= Clear) { cost = x + u; best = new Vector2(x, u); break; }
            }
            return best;
        }
        /// <summary>The part of an eye that the hair, lifted by u, leaves free. Places count from the top, the picture's rows from the bottom.</summary>
        private static float Free(byte[] b, int n, Vector2 c, Vector2 s, float u)
        {
            int free = 0, all = 0;
            for (int i = 0; i < 8; i++) for (int k = 0; k < 8; k++)
            {
                int x = (int)((c.x + s.x * ((i + 0.5f) / 8f - 0.5f)) * n), y = (int)((1f - c.y - u + s.y * ((k + 0.5f) / 8f - 0.5f)) * n);
                all++; if (x < 0 || y < 0 || x >= n || y >= n || b[4 * (y * n + x) + 3] < 100) free++;
            }
            return free / (float)all;
        }

        public override void TransformOffset(PawnRenderNode node, PawnDrawParms parms, ref Vector3 offset, ref Vector3 pivot)
        {
            RM_FacesSettings s = RM_FacesMod.S; HairDef h = parms.pawn?.story?.hairDef;
            if (!s.enabled || s.paintedBodies || h == null || !RM_FaceStates.TryGet(parms.pawn, out RM_FaceState st) || !st.def.paintedEyes) return;
            if (!lift.TryGetValue(Key(h, st.def), out Vector3 v)) return;
            Rot4 f = RM_FacePartWorker.Side(parms);
            if (f == Rot4.South) offset.z += v.x * st.canvasH;
            else if (f.IsHorizontal) { offset.x += (f == Rot4.East ? -v.y : v.y) * st.canvasH; offset.z += v.z * st.canvasH; }      // from behind no eye is hidden and nothing moves
        }
        /// <summary>For a check: what was measured.</summary>
        public static string Told() { var sb = new System.Text.StringBuilder(); foreach (KeyValuePair<string, Vector3> p in lift) if (p.Value != Vector3.zero) sb.Append(p.Key).Append('=').Append(p.Value.ToString("F2")).Append(' '); return lift.Count + " measured, lifted: " + sb; }
    }

    /// <summary>On the game's node that carries all headgear: a head whose eyes sit higher or further out than a man's wears its hat there.</summary>
    public class RM_HatSubWorker : PawnRenderSubWorker
    {
        /// <summary>2: a full helmet (also one that names the eyes too), 1: only a cloth over the eyes, 0: a hat or a hood. Reads only.</summary>
        private static int Kind(Pawn pawn)
        {
            List<Apparel> worn = pawn.apparel?.WornApparel; int r = 0;
            if (worn != null) for (int i = 0; i < worn.Count; i++)
            {
                List<BodyPartGroupDef> g = worn[i].def.apparel?.bodyPartGroups; if (g == null) continue;
                if (g.Contains(BodyPartGroupDefOf.FullHead)) return 2;
                if (g.Contains(BodyPartGroupDefOf.UpperHead)) r = -1;      // a hat worn over a cloth: the hat keeps its place
                else if (r == 0 && g.Contains(BodyPartGroupDefOf.Eyes)) r = 1;
            }
            return r < 0 ? 0 : r;
        }
        /// <summary>A cloth over the eyes, on a head whose record says where (bindSouth, bindEast: measured with the cloth at the place of a man's eyes). It stands apart from Fit, which Painted Clothes
        /// silences when everything on the head is painted for it: one picture of the cloth serves all heads there, and it lies PaintedUp higher.</summary>
        private const float PaintedUp = 0.066f;
        private static bool Cloth(PawnRenderNode node, PawnDrawParms parms, out RM_FaceState st, out Vector3 fit)
        {
            fit = Vector3.zero; st = null;
            if (!RM_FacesMod.S.enabled || parms.pawn == null || !RM_FaceStates.TryGet(parms.pawn, out st)) return false;
            RM_FaceDef d = st.def;
            if (d.bindSouth == Vector3.zero && d.bindEast == Vector3.zero || Kind(parms.pawn) != 1) return false;
            Rot4 f = RM_FacePartWorker.Side(parms);
            fit = f.IsHorizontal ? d.bindEast : d.bindSouth;
            if (fit == Vector3.zero) return false;
            if (node.children != null) foreach (PawnRenderNode c in node.children)
                if (c.PrimaryGraphic?.path?.StartsWith("RM_PaintedClothes/On", StringComparison.Ordinal) == true) { fit.y -= PaintedUp; break; }
            if (f == Rot4.West) fit.x = -fit.x;
            return true;
        }
        /// <summary>A hat that Painted Clothes painted for painted heads: Fit is silenced for it, and on a head with low or wide brows it may still hide the eyes (review 013, FA8-2). A helmet with an open visor is silenced too: overHelm takes a man's nose and chin in from the side (FA13-5).</summary>
        private static bool Over(PawnRenderNode node, PawnDrawParms parms, out RM_FaceState st, out Vector3 fit)
        {
            fit = Vector3.zero; st = null;
            if (!RM_FacesMod.S.enabled || parms.pawn == null || !RM_FaceStates.TryGet(parms.pawn, out st)) return false;
            RM_FaceDef d = st.def; if (d.overSouth == Vector3.zero && d.overEast == Vector3.zero && d.overHelm == Vector3.zero || node.children == null) return false;
            int kind = Kind(parms.pawn); if (kind == 1) return false;
            bool ours = false; foreach (PawnRenderNode c in node.children) if (c.PrimaryGraphic?.path?.StartsWith("RM_PaintedClothes/", StringComparison.Ordinal) == true) { ours = true; break; }
            if (!ours) return false;
            Rot4 f = RM_FacePartWorker.Side(parms); fit = kind == 2 ? (f.IsHorizontal ? d.overHelm : Vector3.zero) : f.IsHorizontal ? d.overEast : d.overSouth; if (f == Rot4.West) fit.x = -fit.x;
            return fit != Vector3.zero;
        }
        private static bool Fit(PawnDrawParms parms, out RM_FaceState st, out Vector3 fit)
        {
            fit = Vector3.zero; st = null;
            if (!RM_FacesMod.S.enabled || parms.pawn == null || !RM_FaceStates.TryGet(parms.pawn, out st)) return false;
            Rot4 f = RM_FacePartWorker.Side(parms);
            RM_FaceDef d = st.def; bool h = f.IsHorizontal;
            fit = h ? d.hatEast : d.hatSouth;
            if (d.bindSouth != Vector3.zero || d.bindEast != Vector3.zero || d.helmSouth != Vector3.zero || d.helmEast != Vector3.zero)
            {
                int kind = Kind(parms.pawn);
                Vector3 own = kind == 2 ? (h ? d.helmEast : d.helmSouth) : (kind == 1 ? (h ? d.bindEast : d.bindSouth) : Vector3.zero);
                if (own != Vector3.zero) fit = own;
            }
            if (f == Rot4.West) fit.x = -fit.x;
            return fit != Vector3.zero;
        }
        public override void TransformOffset(PawnRenderNode node, PawnDrawParms parms, ref Vector3 offset, ref Vector3 pivot)
        {
            if (Cloth(node, parms, out RM_FaceState st, out Vector3 fit) || Fit(parms, out st, out fit) || Over(node, parms, out st, out fit)) { offset.x += fit.x * st.canvasH; offset.z += fit.y * st.canvasH; }
        }
        public override void TransformScale(PawnRenderNode node, PawnDrawParms parms, ref Vector3 scale)
        {
            if ((Cloth(node, parms, out RM_FaceState _, out Vector3 fit) || Fit(parms, out _, out fit) || Over(node, parms, out _, out fit)) && fit.z > 0f) { scale.x *= fit.z; scale.z *= fit.z; }
        }
    }

    public class RM_BodyActSubWorker : RM_HeadActSubWorker
    {
        protected override bool ForBody => true;
    }
    /// <summary>On every gene's eye node: it is not drawn on a head whose record has eyes of its own (painted in, or
    /// parts of ours). No Harmony: the class is added to the node's own list of subworkers at start, after all patches,
    /// so a node that another mod's patch puts back is reached too.</summary>
    public class RM_GeneEyeSubWorker : PawnRenderSubWorker
    {
        public override bool CanDrawNowSub(PawnRenderNode node, PawnDrawParms parms)
        {
            if (!RM_FacesMod.S.enabled || parms.pawn == null) return true;
            return !(RM_FaceStates.TryGet(parms.pawn, out RM_FaceState st) && (st.hideGeneEyes || st.geneEyes && st.style == RM_Style.BigFeatures && !st.broken));
        }

        /// <summary>The coloured eye of a gene looks where the pawn looks.</summary>
        public override void TransformOffset(PawnRenderNode node, PawnDrawParms parms, ref Vector3 offset, ref Vector3 pivot)
        {
            if (parms.Portrait || parms.Cache || parms.Statue || parms.facing == Rot4.North || !RM_FacesMod.S.enabled || parms.pawn == null) return;
            if (!RM_FaceStates.TryGet(parms.pawn, out RM_FaceState st) || !st.geneEyes || st.broken) return;
            offset.x += st.pose.lookRx * 0.022f; offset.z += st.pose.lookRz * 0.016f;
        }
    }

    /// <summary>On every gene's fur node (scale skin is one): the game's flat fur body is not laid over a body of ours.</summary>
    public class RM_GeneFurSubWorker : PawnRenderSubWorker
    {
        public override bool CanDrawNowSub(PawnRenderNode node, PawnDrawParms parms)
        {
            return parms.pawn == null || !(RM_FaceStates.TryGet(parms.pawn, out RM_FaceState st) && st.ownBody);
        }
    }

    /// <summary>Hair of ours under a hat: the game drops all hair under any hat, which leaves a bald skull. This node draws what hangs out
    /// below the brim (RM_Faces/HatHair/...), only while the game hides the hair and the face is free.</summary>
    public class RM_PawnRenderNode_HatHair : PawnRenderNode_Hair
    {
        public const string From = "RM_Faces/Hair/", To = "RM_Faces/HatHair/";
        public RM_PawnRenderNode_HatHair(Pawn pawn, PawnRenderNodeProperties props, PawnRenderTree tree) : base(pawn, props, tree) { }
        public static bool Has(Pawn pawn) => pawn.story?.hairDef?.texPath != null && !pawn.story.hairDef.noGraphic && (pawn.story.hairDef.texPath.StartsWith(From) || RM_Hairs.Like(pawn, RM_FaceLookup.ByHead(pawn)) != null);
        public override Graphic GraphicFor(Pawn pawn)
        {
            Graphic g = Has(pawn) ? base.GraphicFor(pawn) : null;
            return g == null ? null : GraphicDatabase.Get<Graphic_Multi>((Open(pawn) ? From : To) + (RM_Hairs.Like(pawn, RM_FaceLookup.ByHead(pawn)) ?? pawn.story.hairDef.texPath).Substring(From.Length), g.Shader, g.drawSize, g.Color);
        }
        public override Color ColorFor(Pawn pawn) => pawn.story.HairColor;

        /// <summary>Headgear that leaves the skull open (a coronet, a gunlink, a slicecap): the hair is drawn whole below it, not cut at a brim that is
        /// not there. By the name of the worn picture. A change of clothes builds the tree anew, so this is asked again then.</summary>
        private static readonly string[] open = { "coronet", "circlet", "tiara", "diadem", "headband", "gunlink", "skullcap", "slicecap", "torturecrown", "veil" };
        public static bool Open(Pawn pawn)
        {
            if (pawn.apparel == null) return false;
            bool any = false;
            foreach (Apparel a in pawn.apparel.WornApparel)
            {
                ApparelProperties ap = a.def.apparel;
                bool hides = ap.renderSkipFlags != null ? ap.renderSkipFlags.Contains(RenderSkipFlagDefOf.Hair)
                    : ap.bodyPartGroups.Contains(BodyPartGroupDefOf.UpperHead) || ap.bodyPartGroups.Contains(BodyPartGroupDefOf.FullHead);
                if (!hides) continue;
                string path = (a.WornGraphicPath ?? "").ToLowerInvariant();
                if (!open.Any(o => path.Contains(o))) return false;
                any = true;
            }
            return any;
        }
    }

    public class RM_HatHairWorker : PawnRenderNodeWorker
    {
        public override bool CanDrawNow(PawnRenderNode node, PawnDrawParms parms)
        {
            ulong f = parms.skipFlags;
            return (f & (ulong)RenderSkipFlagDefOf.Hair) != 0 && (f & ((ulong)RenderSkipFlagDefOf.Beard | (ulong)RenderSkipFlagDefOf.Eyes)) == 0 && base.CanDrawNow(node, parms);
        }
    }

    /// <summary>Body hair: one pale layer over the painted body, under every garment, in the colour of the person's own hair.</summary>
    public class RM_PawnRenderNode_BodyHair : PawnRenderNode
    {
        public RM_PawnRenderNode_BodyHair(Pawn pawn, PawnRenderNodeProperties props, PawnRenderTree tree) : base(pawn, props, tree) { }
        public override Graphic GraphicFor(Pawn pawn)
        {
            string path = pawn.Drawer.renderer.StatueColor.HasValue || pawn.IsMutant ? null : RM_Looks.HairPath(pawn);
            return path == null || ContentFinder<Texture2D>.Get(path + "_south", false) == null ? null : GraphicDatabase.Get<Graphic_Multi>(path, ShaderDatabase.Transparent, Vector2.one, ColorFor(pawn));
        }
        public override GraphicMeshSet MeshSetFor(Pawn pawn) => HumanlikeMeshPoolUtility.GetHumanlikeBodySetForPawn(pawn);
        public override Color ColorFor(Pawn pawn) => pawn.story.HairColor;
    }

    public class RM_BodyHairSetup : DynamicPawnRenderNodeSetup
    {
        private static readonly PawnRenderNodeProperties props = new PawnRenderNodeProperties
        {
            debugLabel = "RM body hair", nodeClass = typeof(RM_PawnRenderNode_BodyHair), workerClass = typeof(PawnRenderNodeWorker), parentTagDef = PawnRenderNodeTagDefOf.Body,
            rotDrawMode = RotDrawMode.Fresh, baseLayer = 1.5f, useGraphic = true
        };
        public override bool HumanlikeOnly => true;
        public override IEnumerable<(PawnRenderNode node, PawnRenderNode parent)> GetDynamicNodes(Pawn pawn, PawnRenderTree tree)
        {
            if (RM_Looks.HairPath(pawn) != null && tree.ShouldAddNodeToTree(props)) yield return (new RM_PawnRenderNode_BodyHair(pawn, props, tree), null);
        }
    }

    public class RM_HatHairSetup : DynamicPawnRenderNodeSetup
    {
        private static readonly PawnRenderNodeProperties props = new PawnRenderNodeProperties
        {
            debugLabel = "RM hair under a hat", nodeClass = typeof(RM_PawnRenderNode_HatHair), workerClass = typeof(RM_HatHairWorker), parentTagDef = PawnRenderNodeTagDefOf.Head,
            rotDrawMode = RotDrawMode.Fresh | RotDrawMode.Rotting, baseLayer = 62f, useGraphic = true
        };
        public override bool HumanlikeOnly => true;
        public override IEnumerable<(PawnRenderNode node, PawnRenderNode parent)> GetDynamicNodes(Pawn pawn, PawnRenderTree tree)
        {
            if (RM_PawnRenderNode_HatHair.Has(pawn) && tree.ShouldAddNodeToTree(props)) yield return (new RM_PawnRenderNode_HatHair(pawn, props, tree), null);
        }
    }

    [StaticConstructorOnStartup]
    public static class RM_GeneEyes
    {
        public static int nodes;
        private static readonly Dictionary<string, Color> seen = new Dictionary<string, Color>();

        /// <summary>The colour of the eyes a gene gives: the mean of the coloured dots of its picture, times the node's own colour. Main thread.</summary>
        public static Color Colour(Pawn pawn)
        {
            Color none = new Color(0.36f, 0.24f, 0.15f);
            if (pawn.genes == null) return none;
            foreach (Gene g in pawn.genes.GenesListForReading)
            {
                if (!g.Active || g.def.renderNodeProperties == null) continue;
                foreach (PawnRenderNodeProperties p in g.def.renderNodeProperties)
                {
                    if (!(p is PawnRenderNodeProperties_Eye)) continue;
                    string path = pawn.gender == Gender.Female && !p.texPathFemale.NullOrEmpty() ? p.texPathFemale : p.texPath;
                    if (path.NullOrEmpty() && !p.texPaths.NullOrEmpty()) path = p.texPaths[0];
                    if (path.NullOrEmpty()) continue;
                    if (!seen.TryGetValue(path, out Color c)) seen[path] = c = Read(path);
                    return p.color.HasValue ? c * p.color.Value : c;
                }
            }
            return none;
        }

        private static Color Read(string path)
        {
            Texture2D t = ContentFinder<Texture2D>.Get(path + "_south", false) ?? ContentFinder<Texture2D>.Get(path, false);
            if (t == null) return new Color(0.36f, 0.24f, 0.15f);
            RenderTexture rt = RenderTexture.GetTemporary(64, 64, 0, RenderTextureFormat.ARGB32), was = RenderTexture.active;
            var r = new Texture2D(64, 64, TextureFormat.RGBA32, false);
            try { Graphics.Blit(t, rt); RenderTexture.active = rt; r.ReadPixels(new Rect(0f, 0f, 64f, 64f), 0, 0); r.Apply(); }
            finally { RenderTexture.active = was; RenderTexture.ReleaseTemporary(rt); }
            float sr = 0f, sg = 0f, sb = 0f, sw = 0f;
            foreach (Color c in r.GetPixels())
            {   // the dots that have a colour count most: neither the white nor the black line
                Color.RGBToHSV(c, out _, out float s, out float v); float w = c.a < 0.5f ? 0f : s * s * v + 0.0005f;
                sr += c.r * w; sg += c.g * w; sb += c.b * w; sw += w;
            }
            UnityEngine.Object.Destroy(r);
            return sw <= 0f ? Color.gray : new Color(sr / sw, sg / sw, sb / sw);
        }

        static RM_GeneEyes()
        {
            try
            {
                System.Reflection.FieldInfo made = typeof(PawnRenderNodeProperties).GetField("subWorkersInt", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);
                foreach (GeneDef g in DefDatabase<GeneDef>.AllDefsListForReading)
                {
                    if (g.renderNodeProperties == null) continue;
                    foreach (PawnRenderNodeProperties p in g.renderNodeProperties)
                    {
                        if (p == null) continue;
                        bool fur = typeof(PawnRenderNode_Fur).IsAssignableFrom(p.nodeClass) || typeof(PawnRenderNodeWorker_Fur).IsAssignableFrom(p.workerClass);      // scale skin has a node class of another mod, the worker is the game's
                        if (!fur && !(p is PawnRenderNodeProperties_Eye || typeof(PawnRenderNodeWorker_Eye).IsAssignableFrom(p.workerClass))) continue;
                        Type add = fur ? typeof(RM_GeneFurSubWorker) : typeof(RM_GeneEyeSubWorker);
                        if (p.subworkerClasses == null) p.subworkerClasses = new List<Type>();
                        if (p.subworkerClasses.Contains(add)) continue;
                        p.subworkerClasses.Add(add);
                        if (made != null) made.SetValue(p, null);      // the list of workers is made again from the classes
                        if (!fur) nodes++;
                    }
                }
            }
            catch (Exception e) { Log.Error("[Living faces] gene eye nodes were not reached: " + e); }
        }
    }
}

namespace RM_Faces
{
    /// <summary>The pictures of a statue: a coloured iris times the colour of stone is still a coloured iris, so the colour is taken out first. Main thread.</summary>
    public static class RM_Stone
    {
        private static readonly Dictionary<string, Texture2D> grey = new Dictionary<string, Texture2D>();
        private static readonly HashSet<string> soft = new HashSet<string>();      // skin marks are half clear all over: the Cutout shader of stone would drop them
        public static Material Mat(string path, Color stone)
        {
            if (!grey.TryGetValue(path, out Texture2D g) || g == null) { grey[path] = g = Grey(ContentFinder<Texture2D>.Get(path), out bool thin); if (thin) soft.Add(path); }
            return MaterialPool.MatFrom(new MaterialRequest(g, soft.Contains(path) ? ShaderDatabase.Transparent : ShaderDatabase.Cutout, stone));
        }

        private static Texture2D Grey(Texture2D t, out bool thin)
        {
            RenderTexture rt = RenderTexture.GetTemporary(t.width, t.height, 0, RenderTextureFormat.ARGB32), was = RenderTexture.active;
            var r = new Texture2D(t.width, t.height, TextureFormat.RGBA32, true) { name = t.name + "_stone", filterMode = t.filterMode, anisoLevel = t.anisoLevel, wrapMode = t.wrapMode };
            try { Graphics.Blit(t, rt); RenderTexture.active = rt; r.ReadPixels(new Rect(0f, 0f, t.width, t.height), 0, 0); }
            finally { RenderTexture.active = was; RenderTexture.ReleaseTemporary(rt); }
            Color32[] px = r.GetPixels32(); int full = 0;
            for (int i = 0; i < px.Length; i++) { if (px[i].a >= 220) full++; byte v = (byte)((px[i].r * 77 + px[i].g * 150 + px[i].b * 29) >> 8); px[i].r = px[i].g = px[i].b = v; }
            thin = full == 0; r.SetPixels32(px); r.Apply(true, true);
            return r;
        }
    }

    /// <summary>A body whose cloth has colours of its own (linen, a belt), cut from the stone of its statue: one stuff from head to foot (review 015, FA15-6).</summary>
    public class RM_StoneMulti : Graphic_Multi
    {
        private static readonly AccessTools.FieldRef<Graphic_Multi, Material[]> mats = AccessTools.FieldRefAccess<Graphic_Multi, Material[]>("mats");
        public override void Init(GraphicRequest req)
        {
            base.Init(req); Material[] m = mats(this);
            string[] v = { NorthSuffix, EastSuffix, SouthSuffix, EastSuffix };      // the west is the east turned round
            for (int i = 0; i < v.Length; i++) if (ContentFinder<Texture2D>.Get(req.path + v[i], false) != null) m[i] = RM_Stone.Mat(req.path + v[i], req.color);
        }
    }
}
