using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.StarWars.JawaRules
{
    /// <summary>The size of a Jawa, in one place. Every mod reads these numbers.</summary>
    public static class JawaBody
    {
        /// <summary>A middle Jawa's height as a part of a human's (the films: 1.0 m beside 1.8 m). The pictures are painted for this number.</summary>
        public const float HeightOfHuman = 0.56f;
        /// <summary>The drawn size against the painted size: 1 is the film's height.</summary>
        public static float DrawScale = 0.89f;
        /// <summary>In cells, from the middle of the body: the line of the feet, the neck, the middle of the hood's opening.</summary>
        public const float FeetZ = -0.60f, NeckZ = -0.12f, EyesZ = 0.012f;
        /// <summary>How far the painted hem lies below the feet of a tall person standing on the same cell.</summary>
        public const float Lift = 0.05f;
        public const float Canvas = 1.5f;
    }

    public enum KitRole { Robe, Trim, Hood, BareHood, Light, Hat, Mask, Heap }

    public class JawaKitNodeProperties : PawnRenderNodeProperties
    {
        public KitRole role;
        public Color tint = Color.white;
        public Graphic ready;               // a garment's own picture (a hat)
        public Vector2 stretch = Vector2.one;
        public float pivotZ = JawaBody.FeetZ;
        public bool right;                  // which light
        public JawaKitNodeProperties() { workerClass = typeof(JawaKitNodeWorker); nodeClass = typeof(JawaKitNode); }
    }

    public class JawaKitNode : PawnRenderNode
    {
        public readonly JawaKitNodeProperties kit;
        public readonly JawaLook look;
        public JawaKit.Light light;
        public bool asleep, downed;
        public JawaKitNode(Pawn pawn, JawaKitNodeProperties props, PawnRenderTree tree, JawaLook look) : base(pawn, props, tree) { kit = props; this.look = look; }

        /// <summary>The heap is painted with the hood at its left end. In a bed whose pillow is at the right it is drawn the other way round.</summary>
        public override Mesh GetMesh(PawnDrawParms parms)
        {
            Mesh m = base.GetMesh(parms);
            return m != null && K.role == KitRole.Heap && JawaKitNodeWorker.PillowRight(parms) ? MeshPool.GridPlaneFlip(m) : m;
        }

        // Init of the base class runs before `kit` is set: read Props there
        private JawaKitNodeProperties K => (JawaKitNodeProperties)Props;
        public override GraphicMeshSet MeshSetFor(Pawn pawn)
        {
            JawaKitNodeProperties k = K;
            float s = k.role == KitRole.Light ? 1f : JawaBody.Canvas;
            return MeshPool.GetMeshSetForSize(s, s);
        }

        public override Graphic GraphicFor(Pawn pawn)
        {
            asleep = !pawn.Dead && !pawn.Awake();
            downed = pawn.Downed && !pawn.DevelopmentalStage.Baby();
            if (kit.role == KitRole.Light)
            {
                light = JawaKit.LightOf(pawn, kit.right);
                Color c = kit.tint;
                if (light == JawaKit.Light.Dim) { c *= 0.45f; c.a = 1f; }
                return GraphicDatabase.Get<Graphic_Multi>(light == JawaKit.Light.Cracked ? "RSW_JawaKit/Light/Cracked" : "RSW_JawaKit/Light/Whole", ShaderDatabase.MoteGlow, Vector2.one, c);
            }
            if (kit.ready != null) return kit.ready;
            Graphic g = GraphicDatabase.Get<Graphic_Multi>(kit.texPath, ShaderDatabase.Cutout, Vector2.one, kit.tint);
            return kit.role == KitRole.Trim && pawn.Drawer.renderer.StatueColor.HasValue ? StoneGraphic.Of(kit.texPath, g) : g;
        }
    }

    /// <summary>A part of a statue. The game tints a statue with the colour of its metal or stone; leather and wood are painted in their own colours,
    /// so a statue gets a grey copy of them, made once.</summary>
    public class StoneGraphic : Graphic_Multi
    {
        private const float Gain = 1.8f;
        private static readonly Dictionary<string, StoneGraphic> made = new Dictionary<string, StoneGraphic>();
        private readonly Material[] stone = new Material[4];

        public static Graphic Of(string path, Graphic g)
        {
            if (!UnityData.IsInMainThread) return g;
            if (made.TryGetValue(path, out StoneGraphic s)) return s;
            s = new StoneGraphic();
            s.Init(new GraphicRequest(typeof(Graphic_Multi), path, ShaderDatabase.Cutout, Vector2.one, Color.white, Color.white, null, 0, null, null));
            for (int i = 0; i < 4; i++)
            {
                Material m = g.MatAt(new Rot4(i));
                s.stone[i] = new Material(m) { mainTexture = Grey(m.mainTexture) };
            }
            return made[path] = s;
        }

        public override Material MatNorth => stone[0] ?? base.MatNorth;
        public override Material MatEast => stone[1] ?? base.MatEast;
        public override Material MatSouth => stone[2] ?? base.MatSouth;
        public override Material MatWest => stone[3] ?? base.MatWest;

        private static Texture2D Grey(Texture from)
        {
            RenderTexture was = RenderTexture.active, rt = RenderTexture.GetTemporary(from.width, from.height, 0, RenderTextureFormat.ARGB32);
            Graphics.Blit(from, rt);
            RenderTexture.active = rt;
            var t = new Texture2D(from.width, from.height, TextureFormat.RGBA32, true) { name = from.name + "_stone", filterMode = from.filterMode, wrapMode = from.wrapMode };
            t.ReadPixels(new Rect(0, 0, from.width, from.height), 0, 0);
            RenderTexture.active = was;
            RenderTexture.ReleaseTemporary(rt);
            Color32[] px = t.GetPixels32();
            for (int i = 0; i < px.Length; i++)
            {
                byte v = (byte)Mathf.Min(225f, (px[i].r * 0.3f + px[i].g * 0.59f + px[i].b * 0.11f) * Gain);
                px[i] = new Color32(v, v, v, px[i].a);
            }
            t.SetPixels32(px);
            t.Apply(true, true);
            return t;
        }
    }

    public class JawaKitNodeWorker : PawnRenderNodeWorker
    {
        // the camera, read once a frame on the main thread: pawns are prepared on many threads
        public static float FarLights = 1f;

        private static bool HeadOnly(PawnDrawParms p) =>
            !p.Portrait && (p.swimming || p.flags.FlagSet(PawnRenderFlags.NoBody) || p.bed != null && !p.bed.def.building.bed_showSleeperBody);

        private static bool Heaped(JawaKitNode n, PawnDrawParms p) =>
            n.asleep && (!n.downed || p.bed != null) && p.posture != PawnPosture.Standing && !p.dead && !p.Portrait && !p.crawling && !p.swimming;

        public override bool CanDrawNow(PawnRenderNode node, PawnDrawParms parms)
        {
            if (!(node is JawaKitNode n) || !node.DebugEnabled) return false;
            // the heap is sleep and nothing else: who is downed lies there whole, with his lights on, and is seen to need help
            // (in a bed he is cared for already: there every sleeper is a heap, for a hood alone is a small dark ring on a tall person's pillow)
            bool heap = Heaped(n, parms);
            bool cut = parms.flags.FlagSet(PawnRenderFlags.HeadStump);
            switch (n.kit.role)
            {
                case KitRole.Heap: return heap;
                case KitRole.Robe: case KitRole.Trim: return !heap && !HeadOnly(parms);
                case KitRole.Hood: case KitRole.BareHood: case KitRole.Mask: return !heap && !cut;
                case KitRole.Hat: return !heap && !cut && (parms.swimming || PawnRenderNodeWorker_Apparel_Head.HeadgearVisible(parms));
                case KitRole.Light:
                    if (heap || cut || parms.dead || (n.asleep && !(n.downed && parms.bed == null)) || parms.Statue || n.light == JawaKit.Light.Missing || parms.facing == Rot4.North) return false;
                    // from the side one light shows: the one on that side
                    return !parms.facing.IsHorizontal || n.kit.right == (parms.facing == Rot4.East);
            }
            return false;
        }

        public override void PostDraw(PawnRenderNode node, PawnDrawParms parms, Mesh mesh, Matrix4x4 matrix)
        {
            base.PostDraw(node, parms, mesh, matrix);
            KitRole r = ((JawaKitNode)node).kit.role;
            if ((r == KitRole.Hood || r == KitRole.BareHood) && !parms.Portrait && !parms.Cache && !parms.Statue)
                parms.pawn.Drawer.renderer.StatusOverlays.RenderStatusOverlays(new Vector3(0f, 0.03f, -0.1f), Quaternion.identity, HumanlikeMeshPoolUtility.GetHumanlikeHeadSetForPawn(parms.pawn).MeshAt(parms.facing));
        }

        /// <summary>His drawn height against the painted one.</summary>
        public static float Height(Pawn p) => JawaBody.DrawScale * AgeScale(p) * (JawaKit.LookOf(p)[JawaSlot.Stature]?.stretch.y ?? 1f);

        private static float AgeScale(Pawn p)
        {
            float? w = p.ageTracker?.CurLifeStage?.bodyWidth;
            return w.HasValue ? Mathf.Clamp(w.Value / 1.5f, 0.35f, 1f) : 1f;
        }

        /// <summary>How large the root and other mods already draw this pawn. The kit divides by it: one number sets the size.</summary>
        private static Vector2 Given(PawnRenderNode node, PawnDrawParms parms)
        {
            Matrix4x4 a = parms.matrix;
            float mx = Mathf.Sqrt(a.m00 * a.m00 + a.m20 * a.m20), mz = Mathf.Sqrt(a.m02 * a.m02 + a.m22 * a.m22);
            Vector3 r = node.tree.rootNode.Worker.ScaleFor(node.tree.rootNode, parms);
            return new Vector2(Mathf.Max(0.05f, Mathf.Abs(mx * r.x)), Mathf.Max(0.05f, Mathf.Abs(mz * r.z)));
        }

        private static Vector2 Person(JawaKitNode n, PawnDrawParms parms)
        {
            float s = JawaBody.DrawScale * AgeScale(parms.pawn) * (parms.Portrait ? 1.45f : 1f);
            RSW_JawaPartDef st = n.look[JawaSlot.Stature];
            return new Vector2(s * (st?.stretch.x ?? 1f), s * (st?.stretch.y ?? 1f));
        }

        private static Vector2 Own(JawaKitNode n, PawnDrawParms parms)
        {
            Vector2 s = n.kit.stretch;
            if (n.kit.role == KitRole.Light)
            {
                float cut = n.look[JawaSlot.GemCut]?.stretch.x ?? 1f;
                float far = parms.Portrait || !RSW_JawaRulesSettings.kitBigLights ? 1f : parms.Cache ? 2f : FarLights;
                s = Vector2.one * (0.062f * cut * far);
            }
            return s;
        }

        public override Vector3 ScaleFor(PawnRenderNode node, PawnDrawParms parms)
        {
            var n = (JawaKitNode)node;
            Vector2 g = Given(node, parms), p = Person(n, parms), o = Own(n, parms);
            return new Vector3(p.x * o.x / g.x, 1f, p.y * o.y / g.y);
        }

        public override Vector3 OffsetFor(PawnRenderNode node, PawnDrawParms parms, out Vector3 pivot)
        {
            pivot = Vector3.zero;
            var n = (JawaKitNode)node;
            Vector2 g = Given(node, parms), p = Person(n, parms), o = Own(n, parms);
            // where the picture's middle lies inside the painted Jawa
            float x = 0f, z = n.kit.pivotZ * (1f - o.y);
            if (n.kit.role == KitRole.Light)
            {
                Vector2 head = n.kit.stretch;                 // a light carries the head's stretch here
                z = JawaBody.NeckZ + (JawaBody.EyesZ - JawaBody.NeckZ) * head.y;
                x = (parms.facing == Rot4.South ? (n.kit.right ? -0.036f : 0.036f) : 0.098f) * head.x;
                if (parms.facing == Rot4.West) x = -x;
            }
            if (n.kit.role == KitRole.Heap && parms.bed != null)
            {
                // the middle of the heap on the pillow, the hood toward the head of the bed
                float a = (Lies(parms) - Turned(parms)) * Mathf.Deg2Rad, up = -HeapMiddle * p.y;
                // the game lays a sleeper so that his bare head would be on the pillow: a child lies elsewhere than a grown one
                Pawn s = parms.pawn; float pillow = s.Drawer.renderer.BaseHeadOffsetAt(Rot4.South).z + s.story.bodyType.bedOffset - OnPillow;
                Vector3 r = node.tree.rootNode.Worker.OffsetFor(node.tree.rootNode, parms, out _);
                return new Vector3((Mathf.Sin(a) * up - r.x) / g.x, 0f, (pillow + Mathf.Cos(a) * up - r.z) / g.y);
            }
            // the feet stay on the ground line whatever the stature or the age
            z = JawaBody.FeetZ + (z - JawaBody.FeetZ) * p.y;
            x *= p.x;
            if (!parms.Portrait) z += JawaBody.Lift;
            if (parms.Portrait) z += 0.12f;
            else if (parms.bed != null && HeadOnly(parms)) z += 0.30f * p.y;   // his small head lies on the pillow of a tall person's bed
            else if (parms.swimming) z -= 0.12f;
            Vector3 root = node.tree.rootNode.Worker.OffsetFor(node.tree.rootNode, parms, out _);
            if (parms.Portrait || !node.tree.rootNode.TryGetAnimationOffset(parms, out Vector3 moved)) moved = Vector3.zero;
            // the game lowers a child or a baby on its own; his feet are on the line already
            if (parms.posture == PawnPosture.Standing || parms.Portrait) z -= parms.pawn.ageTracker?.CurLifeStage?.bodyDrawOffset.z ?? 0f;
            // other mods lift a small pawn so that his own feet touch the ground; the kit has done that already
            return new Vector3((x - (root.x - moved.x)) / g.x, 0f, (z - (root.z - moved.z)) / g.y);
        }

        /// <summary>In cells: the middle of the painted heap in its picture, and how far it lies from the head square's middle toward the foot of the bed.</summary>
        private const float HeapMiddle = -0.34f, OnPillow = 0.09f;

        /// <summary>How far the game has turned the whole person.</summary>
        private static float Turned(PawnDrawParms parms) =>
            parms.Cache && !parms.Portrait ? parms.pawn.Drawer.renderer.BodyAngle(parms.flags) : Mathf.Atan2(parms.matrix.m02, parms.matrix.m22) * Mathf.Rad2Deg;

        private static float HeadTo(PawnDrawParms parms) => Mathf.Repeat(Turned(parms), 360f);
        public static bool PillowRight(PawnDrawParms parms) => parms.bed != null && Mathf.Abs(HeadTo(parms) - 90f) < 45f;

        /// <summary>How far the picture of the heap itself is turned: not at all on the ground and in a bed that lies across, a quarter in one that stands upright.</summary>
        private static float Lies(PawnDrawParms parms)
        {
            if (parms.bed == null) return 0f;
            float h = HeadTo(parms);
            return h <= 45f || h > 315f ? 90f : h >= 135f && h <= 225f ? -90f : 0f;
        }

        public override Quaternion RotationFor(PawnRenderNode node, PawnDrawParms parms)
        {
            Quaternion q = base.RotationFor(node, parms);
            // the heap lies on the ground as it is painted, whatever way he fell asleep, and along the bed in a bed
            if (((JawaKitNode)node).kit.role == KitRole.Heap) q *= Quaternion.AngleAxis(Lies(parms) - Turned(parms), Vector3.up);
            return q;
        }
    }

    /// <summary>Builds a Jawa from his kit. The tall person's body, head and garments of the game are not drawn at all.</summary>
    public class RSW_JawaKitSetup : DynamicPawnRenderNodeSetup
    {
        public override bool HumanlikeOnly => true;

        private static (PawnRenderNode, PawnRenderNode) Make(Pawn pawn, PawnRenderTree tree, JawaLook look, KitRole role, string tex, Color tint,
            float south, float north, float side, Vector2? stretch = null, float pivot = JawaBody.FeetZ, bool right = false, Graphic ready = null)
        {
            var props = new JawaKitNodeProperties
            {
                debugLabel = "Jawa " + role, role = role, texPath = tex, tint = tint, baseLayer = south, right = right, ready = ready,
                stretch = stretch ?? Vector2.one, pivotZ = pivot, rotDrawMode = RotDrawMode.Fresh | RotDrawMode.Rotting | RotDrawMode.Dessicated,
                drawData = DrawData.NewWithData(new DrawData.RotationalData(Rot4.South, south), new DrawData.RotationalData(Rot4.North, north),
                    new DrawData.RotationalData(Rot4.East, side), new DrawData.RotationalData(Rot4.West, side)),
            };
            return (new JawaKitNode(pawn, props, tree, look), tree.rootNode);
        }

        public static Color GemColour(Pawn p)
        {
            if (p.genes != null)
                foreach (Gene g in p.genes.GenesListForReading)
                    if (g.Active && g.def.renderNodeProperties != null)
                        foreach (PawnRenderNodeProperties r in g.def.renderNodeProperties)
                            if (r is PawnRenderNodeProperties_Eye) return r.color ?? new Color(1f, 0.85f, 0.2f);
            return new Color(1f, 0.85f, 0.2f);
        }

        public override IEnumerable<(PawnRenderNode node, PawnRenderNode parent)> GetDynamicNodes(Pawn pawn, PawnRenderTree tree)
        {
            if (!JawaKit.IsJawa(pawn)) yield break;
            JawaLook l = JawaKit.LookOf(pawn);
            List<Apparel> worn = RSW_JawaRulesSettings.kitGearShown && pawn.apparel != null ? pawn.apparel.WornApparel : new List<Apparel>();
            bool whole = pawn.DevelopmentalStage.Baby() || pawn.Drawer.renderer.StatueColor.HasValue;
            bool robe = whole || JawaKit.Wears(pawn, JawaGear.Robe);
            bool hood = whole || JawaKit.Wears(pawn, JawaGear.Hood);
            Color cloth = l[JawaSlot.Cloth].color, rags = Color.Lerp(cloth, new Color(0.45f, 0.42f, 0.38f), 0.75f);
            Color robeColour = robe ? cloth : rags;

            RSW_JawaPartDef body = l[JawaSlot.Body], head = l[JawaSlot.Head], mantle = l[JawaSlot.Mantle], strap = l[JawaSlot.Strap], thing = l[JawaSlot.Thing];
            Vector2 fat = Vector2.one;
            Color mantleColour = l[JawaSlot.MantleCloth].color; string mantleTex = mantle == null || mantle.none ? null : mantle.texPath;
            foreach (Apparel a in worn)
            {
                JawaGear k = JawaKit.KindOf(a.def);
                if (k == JawaGear.Bulk || k == JawaGear.Armour) fat = new Vector2(1.13f, 1f);
                if (k == JawaGear.Mantle) { mantleTex = "RSW_JawaKit/Mantle/Cape"; mantleColour = a.DrawColor; }
            }
            Vector2 wide = Vector2.Scale(body.stretch, fat);

            yield return Make(pawn, tree, l, KitRole.Heap, "RSW_JawaKit/Robe/Heap", robeColour, 10f, 10f, 10f);
            yield return Make(pawn, tree, l, KitRole.Robe, body.texPath, robeColour, 10f, 10f, 10f, fat);
            if (robe && mantleTex != null)
            {
                // a cape is tied on last: from the front it lies over the straps, and its collar and knot over the edge of the hood
                bool cape = mantleTex == "RSW_JawaKit/Mantle/Cape";
                yield return Make(pawn, tree, l, KitRole.Trim, mantleTex, mantleColour, cape ? 20f : 14f, 14f, 14f, wide);
                if (cape) yield return Make(pawn, tree, l, KitRole.Trim, "RSW_JawaKit/Mantle/CapeKnot", mantleColour, 41f, 41f, 41f, wide);
            }
            if (robe && strap != null && !strap.none)
                yield return Make(pawn, tree, l, KitRole.Trim, strap.texPath, Color.white, strap.layerSouth, strap.layerNorth, strap.layerSide, wide);

            bool rack = false;
            foreach (Apparel a in worn)
            {
                JawaGear k = JawaKit.KindOf(a.def);
                if (k == JawaGear.Armour) yield return Make(pawn, tree, l, KitRole.Trim, "RSW_JawaKit/Gear/" + JawaKit.ArmourGrade(a), Color.Lerp(Color.white, a.DrawColor, 0.6f), 22f, 48f, 22f, body.stretch);
                else if (k == JawaGear.Belt) yield return Make(pawn, tree, l, KitRole.Trim, "RSW_JawaKit/Gear/Pouches", Color.white, 24f, 24f, 24f, wide);
                else if (k == JawaGear.Pack) yield return Make(pawn, tree, l, KitRole.Trim, "RSW_JawaKit/Gear/Pack", Color.Lerp(Color.white, a.DrawColor, 0.6f), 24f, 56f, 24f);
                else if (k == JawaGear.Rack) { rack = true; yield return Make(pawn, tree, l, KitRole.Trim, "RSW_JawaKit/Gear/Rack", Color.white, 2f, 58f, 48f); }
                else if (k == JawaGear.Mask) yield return Make(pawn, tree, l, KitRole.Mask, "RSW_JawaKit/Gear/Snout", Color.white, 46f, -8f, 46f, head.stretch, JawaBody.NeckZ);
                else if (k == JawaGear.Hat && ApparelGraphicRecordGetter.TryGetGraphicApparel(a, pawn.story?.bodyType ?? BodyTypeDefOf.Male, false, out ApparelGraphicRecord rec))
                    // the game's own picture, small, on the crown of the hood
                    yield return Make(pawn, tree, l, KitRole.Hat, null, Color.white, 50f, 50f, 50f, new Vector2(0.62f, 0.62f), 0.12f + (head.stretch.y - 1f) * 0.6f, false, rec.graphic);
            }
            if (robe && !rack && thing != null && !thing.none)
                yield return Make(pawn, tree, l, KitRole.Trim, thing.texPath, Color.white, thing.layerSouth, thing.layerNorth, thing.layerSide);

            // no hood in the world: he has pulled the robe over his head, and no head shows
            yield return hood
                ? Make(pawn, tree, l, KitRole.Hood, l[JawaSlot.Hood].texPath, cloth, 40f, 40f, 40f, head.stretch, JawaBody.NeckZ)
                : Make(pawn, tree, l, KitRole.BareHood, "RSW_JawaKit/Hood/Lost", rags, 40f, 40f, 40f, head.stretch, JawaBody.NeckZ);
            Color gem = GemColour(pawn);
            Apparel eyes = worn.Find(a => JawaKit.KindOf(a.def) == JawaGear.Goggles);
            if (eyes != null)
            {
                if (eyes.def.defName.IndexOf("blindfold", StringComparison.OrdinalIgnoreCase) >= 0) yield break;     // the lights are covered
                gem = new Color(0.55f, 1f, 0.6f);                                                                  // goggles: the same lights, green
            }
            yield return Make(pawn, tree, l, KitRole.Light, null, gem, 52f, 52f, 52f, head.stretch, JawaBody.NeckZ, true);
            yield return Make(pawn, tree, l, KitRole.Light, null, gem, 52f, 52f, 52f, head.stretch, JawaBody.NeckZ, false);
        }
    }

    /// <summary>A Jawa has no tall person's body, head or neck stump to draw: those parts of the tree are passed over, with all that hangs on them.</summary>
    public static class Patch_JawaSkipHumanParts
    {
        public static bool Prefix(PawnRenderNode __instance)
        {
            PawnRenderNodeProperties p = __instance.Props;
            if (p.tagDef != PawnRenderNodeTagDefOf.Body && p.tagDef != PawnRenderNodeTagDefOf.Head && !(__instance is PawnRenderNode_Stump)
                && !(__instance.hediff != null && __instance.parent != null && __instance.parent.parent == null)) return true;
            return !JawaKit.IsJawa(__instance.tree.pawn);
        }
    }

    /// <summary>The game holds a weapon that is aimed at one height for everybody, and on a body of half the height that is the opening of the hood. A Jawa holds
    /// it at his mitts. A long gun that is put away hangs across his back, its muzzle above the hood.</summary>
    public static class Patch_JawaHoldsLow
    {
        private const float LongGun = 2.6f;     // kg; what is lighter goes into the robe

        public static void Prefix(Pawn pawn, ref Vector3 drawPos, Rot4 facing, PawnRenderFlags flags)
        {
            ThingWithComps w = pawn.equipment?.Primary;
            if (w == null || !JawaKit.IsJawa(pawn)) return;
            Vector3 feet = new Vector3(0f, 0f, JawaBody.FeetZ + JawaBody.Lift);
            float tall = JawaKitNodeWorker.Height(pawn);
            var busy = pawn.stances?.curStance as Stance_Busy;
            if ((flags & PawnRenderFlags.NeverAimWeapon) == 0 && busy != null && !busy.neverAimWeapon && busy.focusTarg.IsValid)
            {
                if (!pawn.DevelopmentalStage.Adult()) drawPos.z = pawn.DrawPos.z - (facing == Rot4.South ? 0.15f : 0f);     // the game has already moved a child's weapon down, for a child of a tall people; toward us the stock would cover his lights
                drawPos.z += feet.z + 0.27f * tall;
                // the game holds it at the length of a tall person's arm: to the side a short weapon would hang in the air before him
                if (w.def.GetStatValueAbstract(StatDefOf.Mass, w.Stuff) < LongGun)
                {
                    Vector3 to = (busy.focusTarg.HasThing ? busy.focusTarg.Thing.DrawPos : busy.focusTarg.Cell.ToVector3Shifted()) - pawn.DrawPos;
                    to.y = 0f;
                    drawPos.x -= to.normalized.x * (0.4f + w.def.equippedDistanceOffset) * pawn.ageTracker.CurLifeStage.equipmentDrawDistanceFactor * (1f - 0.55f * tall);
                }
                return;
            }
            if (pawn.CurJobDef == null || pawn.CurJobDef.neverShowWeapon || pawn.carryTracker?.CarriedThing != null) return;     // as the game: no weapon is drawn then
            if (!RSW_JawaRulesSettings.kitGearShown || PawnRenderUtility.CarryWeaponOpenly(pawn) || !w.def.IsRangedWeapon || pawn.GetPosture() != PawnPosture.Standing || pawn.Swimming) return;
            if (w.def.GetStatValueAbstract(StatDefOf.Mass, w.Stuff) < LongGun) return;
            foreach (Apparel a in pawn.apparel?.WornApparel ?? new List<Apparel>()) if (JawaKit.KindOf(a.def) == JawaGear.Rack || JawaKit.KindOf(a.def) == JawaGear.Pack) return;    // no room on that back
            Vector3 at = pawn.DrawPos + feet;
            at.z += 0.47f * tall;
            if (facing == Rot4.East) at.x -= 0.10f; else if (facing == Rot4.West) at.x += 0.10f;
            at.y = pawn.DrawPos.y + PawnRenderUtility.AltitudeForLayer(facing == Rot4.North ? 60f : -5f);
            PawnRenderUtility.DrawEquipmentAiming(w, at, facing == Rot4.North ? 338f : facing == Rot4.East ? 345f : facing == Rot4.West ? 15f : 20f);
        }
    }

    /// <summary>Whoever lies there whole (downed, dead) lies on his back: from the side or from behind a robe on the ground is a rag, and the opening of
    /// the hood with its two lights is what tells a person.</summary>
    public static class Patch_JawaLiesFaceUp
    {
        public static void Postfix(Pawn ___pawn, ref Rot4 __result) { if (JawaKit.IsJawa(___pawn)) __result = Rot4.South; }
    }

    /// <summary>Every Jawa that the game makes is dressed in robe and hood, whoever sends him.</summary>
    public static class Patch_JawaBornDressed
    {
        public static void Postfix(Pawn __result)
        {
            try
            {
                JawaKitMemory.Instance?.Settle(__result);
                if (!RSW_JawaRulesSettings.kitBornDressed) return;
                JawaKit.Dress(__result); StrapOn(__result);
            }
            catch (Exception e) { Log.WarningOnce("[Jawa Rules] a Jawa could not be dressed: " + e, 0x4A57B7); }
        }

        /// <summary>One scavenger in twelve of another tribe comes with a worn tool rack; no fighter does (it slows him).</summary>
        private static void StrapOn(Pawn p)
        {
            if (p?.apparel == null || p.Dead || p.Faction == null || p.Faction.IsPlayer || !p.DevelopmentalStage.Adult() || p.kindDef.isFighter || !JawaKit.IsJawa(p)) return;
            ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail("RSW_ToolRack");
            if (d == null || !Rand.ChanceSeeded(1f / 12f, p.thingIDNumber) || !p.apparel.CanWearWithoutDroppingAnything(d)) return;
            var rack = (Apparel)ThingMaker.MakeThing(d);
            rack.HitPoints = Mathf.RoundToInt(rack.MaxHitPoints * Rand.RangeSeeded(0.35f, 0.75f, p.thingIDNumber));
            p.apparel.Wear(rack, false);
        }
    }

    /// <summary>A baby who starts to walk gets his robe and his hood.</summary>
    public static class Patch_JawaGrownDressed
    {
        public static void Postfix(Pawn pawn)
        {
            if (Current.ProgramState == ProgramState.Playing) JawaKit.Dress(pawn);
        }
    }

    /// <summary>Near, the lights have their true size; at playing zoom and farther they are twice as large.</summary>
    [StaticConstructorOnStartup]
    public class JawaLightsCamera : MonoBehaviour
    {
        static JawaLightsCamera()
        {
            var o = new GameObject("RSW_JawaLightsCamera");
            DontDestroyOnLoad(o);
            o.AddComponent<JawaLightsCamera>();
        }
        public void Update()
        {
            if (Current.ProgramState != ProgramState.Playing || Find.CameraDriver == null) return;
            JawaKitNodeWorker.FarLights = Mathf.Lerp(1f, 2f, Mathf.InverseLerp(12f, 18f, Find.CameraDriver.ZoomRootSize));
        }
    }
}

