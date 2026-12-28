using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.PaintedClothes
{
    // On a garment for the head that shuts the whole head in: the head under it is not drawn, so no ear, snout or long skull comes through its shell.
    public class ClosedHelmet : DefModExtension { }

    // On a head type whose eyes lie higher than a man's: an open hat sits this much higher (in cells), so that the eyes show. Not a garment that covers the eyes
    // or the whole head, and not one of `madeForIt`, which was painted for this head.
    public class HatsSitHigher : DefModExtension
    {
        public float up;
        public List<ThingDef> madeForIt = new List<ThingDef>();
    }

    // The rules of the figure, for every garment of every mod. They hang on the game's own render tree as sub-workers.
    //   * The painted woman and the painted thin person of the mod Faces are far slimmer than the game's under a head of the same size, and in clothes
    //     they looked like a post. Their body is drawn wider, and with it all that hangs on it: clothes, belts, packs, wounds.
    //   * Under a ClosedHelmet the head and the parts that genes put on it are left out.
    // The drawing asks from worker threads: only plain values are read here.
    public static class Figure
    {
        public const float WomanFront = 1.32f, WomanSide = 1.32f, ThinFront = 1.38f, ThinSide = 1.3f;
        private const string Bodies = "RM_Faces/Bodies/";
        private static readonly ConcurrentDictionary<string, int> shape = new ConcurrentDictionary<string, int>();     // body picture -> 0 stays, 1 woman, 2 thin
        private static readonly ConcurrentDictionary<string, bool> gameWide = new ConcurrentDictionary<string, bool>();  // garment picture -> cut for the game's woman
        private static readonly FieldInfo made = AccessTools.Field(typeof(PawnRenderNodeProperties), "subWorkersInt");
        private static readonly HashSet<ThingDef> closed = new HashSet<ThingDef>();

        private static readonly Dictionary<HeadTypeDef, HatsSitHigher> higher = new Dictionary<HeadTypeDef, HatsSitHigher>();
        private static readonly HashSet<ThingDef> masks = new HashSet<ThingDef>();

        public static void Install()
        {
            foreach (HeadTypeDef head in DefDatabase<HeadTypeDef>.AllDefsListForReading) if (head.GetModExtension<HatsSitHigher>() is HatsSitHigher rule) higher[head] = rule;
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
                if (d.apparel != null && (d.HasModExtension<ClosedHelmet>() || d.apparel.bodyPartGroups.Contains(BodyPartGroupDefOf.FullHead) || d.apparel.bodyPartGroups.Contains(BodyPartGroupDefOf.Eyes))) masks.Add(d);
            MethodInfo garment = AccessTools.Method(typeof(PawnRenderNodeWorker_Apparel_Body), nameof(PawnRenderNodeWorker_Apparel_Body.ScaleFor));
            if (made == null || garment == null) { Log.Error(Wardrobe.LogTag + " the game's drawing of people has changed; people keep their painted width, and heads show through closed helmets."); return; }
            new Harmony(Wardrobe.HarmonyId + ".figure").Patch(garment, postfix: new HarmonyMethod(typeof(Figure), nameof(AfterGarmentScale)));
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading) if (d.apparel != null && d.HasModExtension<ClosedHelmet>()) closed.Add(d);
            foreach (PawnRenderTreeDef tree in DefDatabase<PawnRenderTreeDef>.AllDefsListForReading) if (tree.root != null) Walk(tree.root, false);
            foreach (GeneDef gene in DefDatabase<GeneDef>.AllDefsListForReading)
                if (gene.renderNodeProperties != null)
                    foreach (PawnRenderNodeProperties part in gene.renderNodeProperties) if (OnHead(part)) Add(part, typeof(UnderClosedHelmet));
        }

        private static bool OnHead(PawnRenderNodeProperties part) => part.parentTagDef == PawnRenderNodeTagDefOf.Head;

        private static void Walk(PawnRenderNodeProperties node, bool head)
        {
            bool isHead = node.nodeClass != null && typeof(PawnRenderNode_Head).IsAssignableFrom(node.nodeClass);
            if (node.nodeClass != null && typeof(PawnRenderNode_Body).IsAssignableFrom(node.nodeClass)) Add(node, typeof(WiderBody));
            if (node.tagDef == PawnRenderNodeTagDefOf.ApparelHead) Add(node, typeof(HigherHat));
            if (isHead) Add(node, typeof(NoHeadInClosedHelmet));
            else if (head && node.tagDef != PawnRenderNodeTagDefOf.ApparelHead && !(node is PawnRenderNodeProperties_Overlay)) Add(node, typeof(UnderClosedHelmet));
            if (node.children != null) foreach (PawnRenderNodeProperties child in node.children) Walk(child, head || isHead);
        }

        private static void Add(PawnRenderNodeProperties node, Type worker)
        {
            node.subworkerClasses ??= new List<Type>();
            if (node.subworkerClasses.Contains(worker)) return;
            node.subworkerClasses = new List<Type>(node.subworkerClasses) { worker };
            made.SetValue(node, null);                              // the game keeps the list that it made first
        }

        // 0 = this body keeps its width.
        private static int Shape(PawnRenderNode body)
        {
            string path = body.PrimaryGraphic?.path;
            if (path == null) return 0;
            return shape.GetOrAdd(path, p => !p.StartsWith(Bodies) ? 0 : p.EndsWith("/Female") ? 1 : p.EndsWith("/Thin") ? 2 : 0);
        }

        public static float Width(PawnRenderNode body, Rot4 facing)
        {
            if (!PaintedClothesSettings.fuller) return 1f;
            int s = Shape(body); bool side = facing.IsHorizontal;
            return s == 1 ? (side ? WomanSide : WomanFront) : s == 2 ? (side ? ThinSide : ThinFront) : 1f;
        }

        // A garment cut for the game's own woman is nearly wide enough already: on the wider body it needs this much, or her sides show beside it.
        public const float CutForHerFront = 1.22f, CutForHerSide = 1.12f;

        internal static void AfterGarmentScale(PawnRenderNode n, PawnDrawParms parms, ref Vector3 __result)
        {
            string path = n.PrimaryGraphic?.path;
            if (path == null || !gameWide.GetOrAdd(path, p => p.EndsWith("_Female") && !p.StartsWith(Wardrobe.Slim))) return;
            PawnRenderNode body = n.parent;
            while (body != null && !(body is PawnRenderNode_Body)) body = body.parent;
            float wide = body == null ? 1f : Width(body, parms.facing);
            if (wide > 1f) __result.x *= (parms.facing.IsHorizontal ? CutForHerSide : CutForHerFront) / wide;
        }

        public static float HatUp(PawnDrawParms parms)
        {
            if (higher.Count == 0 || parms.pawn?.story?.headType == null || !higher.TryGetValue(parms.pawn.story.headType, out HatsSitHigher rule)) return 0f;
            List<Apparel> worn = parms.pawn.apparel?.WornApparel;
            if (worn == null) return 0f;
            for (int i = 0; i < worn.Count; i++) if (masks.Contains(worn[i].def) || rule.madeForIt.Contains(worn[i].def)) return 0f;
            // From behind there are no eyes to clear, and a lifted hat shows the bare skull under it.
            return parms.facing == Rot4.North ? 0f : rule.up;
        }

        public static bool HeadShutIn(PawnDrawParms parms)
        {
            if (!PaintedClothesSettings.closedHelmets || closed.Count == 0) return false;
            List<Apparel> worn = parms.pawn?.apparel?.WornApparel;
            if (worn == null) return false;
            for (int i = 0; i < worn.Count; i++) if (closed.Contains(worn[i].def)) return PawnRenderNodeWorker_Apparel_Head.HeadgearVisible(parms);
            return false;
        }
    }

    public class WiderBody : PawnRenderSubWorker
    {
        public override void TransformScale(PawnRenderNode node, PawnDrawParms parms, ref Vector3 scale) => scale.x *= Figure.Width(node, parms.facing);
    }

    public class HigherHat : PawnRenderSubWorker
    {
        public override void TransformOffset(PawnRenderNode node, PawnDrawParms parms, ref Vector3 offset, ref Vector3 pivot) => offset.z += Figure.HatUp(parms);
    }

    // The head node must stay in the drawing, because the helmet hangs on it: it gets the game's empty material.
    public class NoHeadInClosedHelmet : PawnRenderSubWorker
    {
        public override void EditMaterial(PawnRenderNode node, PawnDrawParms parms, ref Material material)
        {
            if (material != null && Figure.HeadShutIn(parms)) material = BaseContent.ClearMat;
        }
    }

    public class UnderClosedHelmet : PawnRenderSubWorker
    {
        public override bool CanDrawNowSub(PawnRenderNode node, PawnDrawParms parms) => !Figure.HeadShutIn(parms);
    }
}
