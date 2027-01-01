using System.Collections.Concurrent;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.StarWars.Races
{
    /// <summary>A people whose whole body is ONE picture, from the crown to the tip of the tail (the Hutt). It stands on the head type: the game's Head node draws that picture, and the Body node keeps its
    /// place in the tree but draws nothing. So there is no seam, and whatever hangs on a face hangs on this picture. Sizes and places are squares of the map, x to the right of the picture, z up.</summary>
    public class RSW_OneBody : DefModExtension
    {
        public float canvas = 3f;                       // how wide the square picture is drawn
        /// <summary>Where the middle of the picture lies from the middle of his square. East is mirrored for west.</summary>
        public Vector3 south, east, north;
        /// <summary>The middle of the face on the picture, from its middle: wounds of the head lie there.</summary>
        public Vector3 faceSouth, faceEast, faceNorth;
        /// <summary>Where the picture holds him, from his own square: a click there is a click on him.</summary>
        public List<Rect> holdSouth = new List<Rect>(), holdEast = new List<Rect>(), holdNorth = new List<Rect>();
        [NoTranslate] public string asleep, dead, dried, eyes;
        public float portraitScale = 0.72f;
        public Vector3 portrait;
        public List<ApparelLayerDef> wears = new List<ApparelLayerDef>();      // the only layers this body has a place for

        private static Dictionary<HeadTypeDef, RSW_OneBody> all;
        private static Dictionary<HeadTypeDef, RSW_OneBody> All
        {
            get
            {
                if (all == null)
                {
                    var d = new Dictionary<HeadTypeDef, RSW_OneBody>();
                    foreach (HeadTypeDef h in DefDatabase<HeadTypeDef>.AllDefsListForReading) { RSW_OneBody b = h.GetModExtension<RSW_OneBody>(); if (b != null) d[h] = b; }
                    all = d;
                }
                return all;
            }
        }

        /// <summary>His one body, or null for everybody else. Only reads: the drawing threads ask it too.</summary>
        public static RSW_OneBody Of(Pawn pawn)
        {
            HeadTypeDef h = pawn?.story?.headType;
            return h != null && All.TryGetValue(h, out RSW_OneBody b) ? b : null;
        }

        /// <summary>A child is the same slug, smaller; the eye needs the square root, as the game's own heads have it.</summary>
        public static float Grown(Pawn pawn) { return Mathf.Sqrt(Mathf.Clamp(pawn.ageTracker?.CurLifeStage?.bodySizeFactor ?? 1f, 0.15f, 1f)); }

        public Vector3 At(Rot4 r) { return r == Rot4.South ? south : r == Rot4.North ? north : r == Rot4.East ? east : new Vector3(-east.x, east.y, east.z); }
        public Vector3 Face(Rot4 r) { return r == Rot4.South ? faceSouth : r == Rot4.North ? faceNorth : r == Rot4.East ? faceEast : new Vector3(-faceEast.x, faceEast.y, faceEast.z); }

        /// <summary>The place of a click, from his own square, falls on his picture.</summary>
        public bool Holds(Rot4 r, float x, float z, float grown)
        {
            if (r == Rot4.West) x = -x;
            foreach (Rect q in r == Rot4.South ? holdSouth : r == Rot4.North ? holdNorth : holdEast) if (q.Contains(new Vector2(x / grown, z / grown))) return true;
            return false;
        }

        /// <summary>The box round all of him, for the brackets of the selection.</summary>
        public Rect Box(Rot4 r, float grown)
        {
            List<Rect> l = r == Rot4.South ? holdSouth : r == Rot4.North ? holdNorth : holdEast; if (l.Count == 0) return new Rect(-0.5f, -0.5f, 1f, 1f);
            float x0 = float.MaxValue, x1 = float.MinValue, y0 = float.MaxValue, y1 = float.MinValue;
            foreach (Rect q in l) { x0 = Mathf.Min(x0, q.xMin); x1 = Mathf.Max(x1, q.xMax); y0 = Mathf.Min(y0, q.yMin); y1 = Mathf.Max(y1, q.yMax); }
            if (r == Rot4.West) { float t = x0; x0 = -x1; x1 = -t; }
            return new Rect(x0 * grown, y0 * grown, (x1 - x0) * grown, (y1 - y0) * grown);
        }

        public bool Wears(ThingDef apparel)
        {
            if (!RSW_StarWarsRacesSettings.huttsWearOnlyBelts || apparel?.apparel?.layers == null) return true;
            foreach (ApparelLayerDef l in apparel.apparel.layers) if (!wears.Contains(l)) return false;
            return true;
        }

        public override IEnumerable<string> ConfigErrors()
        {
            if (asleep.NullOrEmpty() || dead.NullOrEmpty() || dried.NullOrEmpty()) yield return "RSW_OneBody: a picture for asleep, dead or dried is missing";
            if (holdSouth.Count == 0 || holdEast.Count == 0 || holdNorth.Count == 0) yield return "RSW_OneBody: no click area for one of the sides";
        }

        // ---- the other pictures of a pawn, made with its graphics on the main thread and only read by the drawing threads
        internal struct Lying { public Graphic asleep, dead; }
        private static readonly ConcurrentDictionary<int, Lying> lying = new ConcurrentDictionary<int, Lying>();
        internal static void Make(Pawn pawn, RSW_OneBody b, Graphic g)
        {
            lying[pawn.thingIDNumber] = new Lying
            {
                asleep = GraphicDatabase.Get<Graphic_Multi>(b.asleep, g.Shader, g.drawSize, g.Color, g.ColorTwo),
                dead = GraphicDatabase.Get<Graphic_Multi>(b.dead, g.Shader, g.drawSize, g.Color, g.ColorTwo)
            };
        }
        internal static bool TryLying(Pawn pawn, bool isDead, out Graphic g) { bool ok = lying.TryGetValue(pawn.thingIDNumber, out Lying l); g = isDead ? l.dead : l.asleep; return ok && g != null; }
        internal static void Forget() { lying.Clear(); }

        /// <summary>Who sleeps, is downed or dead lies with his eyes shut; who only rests (a patient awake) keeps his own face.</summary>
        internal static bool Lies(PawnDrawParms parms) { return !parms.Statue && (parms.dead || parms.posture != PawnPosture.Standing && !parms.pawn.Awake() || parms.pawn.Downed); }
    }

    [StaticConstructorOnStartup]
    internal static class RSW_OneBodyBlank
    {
        public static readonly Material Mat = MaterialPool.MatFrom(new MaterialRequest(BaseContent.ClearTex, ShaderDatabase.Transparent));
        public static readonly Material Bracket = MaterialPool.MatFrom("UI/Overlays/SelectionBracket", ShaderDatabase.MetaOverlay);
    }

    /// <summary>The root of the tree: whatever angle the game lays a human at (a bed, a corpse, a carried man, a crawl), a slug lies on its belly.</summary>
    public class RSW_OneBodyRoot : PawnRenderSubWorker
    {
        public override void TransformRotation(PawnRenderNode node, PawnDrawParms parms, ref Quaternion rotation)
        {
            if (RSW_OneBody.Of(parms.pawn) == null) return;
            // the matrix is a turn about the upright axis and a place, nothing else: its first column tells the angle
            float a = Mathf.Atan2(-parms.matrix.m20, parms.matrix.m00) * Mathf.Rad2Deg;
            rotation = a > -0.01f && a < 0.01f ? Quaternion.identity : Quaternion.AngleAxis(-a, Vector3.up);
        }
        public override void TransformScale(PawnRenderNode node, PawnDrawParms parms, ref Vector3 scale) { if (RSW_OneBody.Of(parms.pawn) != null) scale = Vector3.one; }
        public override void TransformOffset(PawnRenderNode node, PawnDrawParms parms, ref Vector3 offset, ref Vector3 pivot) { if (RSW_OneBody.Of(parms.pawn) != null) { offset = Vector3.zero; pivot = Vector3.zero; } }
    }

    /// <summary>The Body node draws nothing of its own; its wounds are laid on the picture above it.</summary>
    public class RSW_OneBodyBody : PawnRenderSubWorker
    {
        public override void TransformRotation(PawnRenderNode node, PawnDrawParms parms, ref Quaternion rotation) { if (RSW_OneBody.Of(parms.pawn) != null) rotation = Quaternion.identity; }
        public override void TransformOffset(PawnRenderNode node, PawnDrawParms parms, ref Vector3 offset, ref Vector3 pivot) { if (RSW_OneBody.Of(parms.pawn) != null) { offset = Vector3.zero; pivot = Vector3.zero; } }
        public override void TransformScale(PawnRenderNode node, PawnDrawParms parms, ref Vector3 scale)
        {
            if (RSW_OneBody.Of(parms.pawn) != null) scale = Vector3.one * (parms.Portrait ? RSW_OneBody.Of(parms.pawn).portraitScale : 1f);
        }
        public override void EditMaterial(PawnRenderNode node, PawnDrawParms parms, ref Material material) { if (material != null && RSW_OneBody.Of(parms.pawn) != null) material = RSW_OneBodyBlank.Mat; }
    }

    /// <summary>On the wounds of the body: they lie over the picture, which hangs on the head, 42 layers higher.</summary>
    public class RSW_OneBodyWounds : PawnRenderSubWorker
    {
        public override void TransformLayer(PawnRenderNode node, PawnDrawParms parms, ref float layer) { if (RSW_OneBody.Of(parms.pawn) != null) layer += 45f; }
    }

    /// <summary>On the wounds of the head: the middle of the picture is his belly, so they go up to the face.</summary>
    public class RSW_OneBodyHeadWounds : PawnRenderSubWorker
    {
        public override void TransformOffset(PawnRenderNode node, PawnDrawParms parms, ref Vector3 offset, ref Vector3 pivot)
        {
            RSW_OneBody b = RSW_OneBody.Of(parms.pawn); if (b != null) offset += b.Face(parms.facing) * RSW_OneBody.Grown(parms.pawn);
        }
    }

    /// <summary>The Head node draws the whole body: its own place and size in squares, whatever the body type, the size genes or other mods make of a human's head.</summary>
    public class RSW_OneBodyHead : PawnRenderSubWorker
    {
        public override void TransformOffset(PawnRenderNode node, PawnDrawParms parms, ref Vector3 offset, ref Vector3 pivot)
        {
            RSW_OneBody b = RSW_OneBody.Of(parms.pawn); if (b == null) return;
            pivot = Vector3.zero; offset = parms.Portrait ? b.portrait : b.At(parms.facing) * RSW_OneBody.Grown(parms.pawn);
        }
        public override void TransformRotation(PawnRenderNode node, PawnDrawParms parms, ref Quaternion rotation) { if (RSW_OneBody.Of(parms.pawn) != null) rotation = Quaternion.identity; }
        public override void TransformScale(PawnRenderNode node, PawnDrawParms parms, ref Vector3 scale)
        {
            RSW_OneBody b = RSW_OneBody.Of(parms.pawn); if (b == null) return;
            scale = Vector3.one * (parms.Portrait ? b.portraitScale / Mathf.Max(0.5f, RSW_OneBody.Grown(parms.pawn)) : 1f);
            if (parms.Portrait || parms.Cache || parms.Statue || parms.dead) return;
            // the mass breathes; on its way it gathers and stretches, as a slug goes
            float t = (GenTicks.TicksGame + parms.pawn.thingIDNumber * 37 % 997) * 0.0174533f;
            if (parms.posture == PawnPosture.Standing && parms.pawn.pather != null && parms.pawn.pather.MovingNow) { float s = 0.022f * Mathf.Sin(t * 5f); scale.x *= 1f + s; scale.z *= 1f - s; }
            else scale.z *= 1f + (RSW_OneBody.Lies(parms) ? 0.012f : 0.006f) * Mathf.Sin(t * 1.5f);
        }
        public override void EditMaterial(PawnRenderNode node, PawnDrawParms parms, ref Material material)
        {
            if (material == null || RSW_OneBody.Of(parms.pawn) == null || parms.rotDrawMode == RotDrawMode.Dessicated || !RSW_OneBody.Lies(parms)) return;
            if (!RSW_OneBody.TryLying(parms.pawn, parms.dead, out Graphic g)) return;
            Material m = g.MatAt(parms.facing); if (m == null) return;
            material = !parms.Portrait && parms.flags.FlagSet(PawnRenderFlags.Invisible) ? InvisibilityMatPool.GetInvisibleMat(m) : m;
        }
    }

    /// <summary>His eyes in their own colour: the picture takes the colour of his skin, and a skin-coloured eye is a dead one.</summary>
    public class RSW_OneBodyEyesNode : PawnRenderNode
    {
        public RSW_OneBodyEyesNode(Pawn pawn, PawnRenderNodeProperties props, PawnRenderTree tree) : base(pawn, props, tree) { }
        public override GraphicMeshSet MeshSetFor(Pawn pawn) { float s = (RSW_OneBody.Of(pawn)?.canvas ?? 1f) * RSW_OneBody.Grown(pawn); return MeshPool.GetMeshSetForSize(s, s); }
        public override Graphic GraphicFor(Pawn pawn)
        {
            RSW_OneBody b = RSW_OneBody.Of(pawn);
            return b == null || b.eyes.NullOrEmpty() || pawn.Drawer.renderer.StatueColor.HasValue ? null : GraphicDatabase.Get<Graphic_Multi>(b.eyes, ShaderDatabase.Cutout, Vector2.one, Color.white);
        }
    }
    public class RSW_OneBodyEyesWorker : PawnRenderNodeWorker
    {
        public override bool CanDrawNow(PawnRenderNode node, PawnDrawParms parms)
        {
            if (parms.facing == Rot4.North || RSW_OneBody.Of(parms.pawn) == null || RSW_OneBody.Lies(parms) || !base.CanDrawNow(node, parms)) return false;
            foreach (Hediff h in parms.pawn.health.hediffSet.hediffs) if (h is Hediff_MissingPart && h.Part?.def == BodyPartDefOf.Eye) return false;
            return true;
        }
    }

    [HarmonyPatch(typeof(PawnRenderNode_Head), nameof(PawnRenderNode_Head.MeshSetFor))]
    internal static class RSW_OneBodyMesh
    {
        private static void Postfix(Pawn pawn, ref GraphicMeshSet __result)
        {
            RSW_OneBody b = RSW_OneBody.Of(pawn); if (b == null) return;
            float s = b.canvas * RSW_OneBody.Grown(pawn); __result = MeshPool.GetMeshSetForSize(s, s);
        }
    }

    [HarmonyPatch(typeof(PawnRenderNode_Head), nameof(PawnRenderNode_Head.GraphicFor))]
    internal static class RSW_OneBodyGraphic
    {
        private static void Postfix(PawnRenderNode_Head __instance, Pawn pawn, ref Graphic __result)
        {
            RSW_OneBody b = RSW_OneBody.Of(pawn); if (b == null) return;
            if (pawn.Drawer.renderer.CurRotDrawMode == RotDrawMode.Dessicated) { __result = GraphicDatabase.Get<Graphic_Multi>(b.dried, ShaderDatabase.Cutout, Vector2.one, Color.white); return; }      // never a man's skull
            if (__result == null) __result = pawn.story.headType.GetGraphic(pawn, __instance.ColorFor(pawn));      // his head is no piece that could fall off: without it nothing of him would be drawn
            if (__result != null) RSW_OneBody.Make(pawn, b, __result);
        }
    }

    /// <summary>Nothing made for a man's shoulders, legs, scalp or tail is drawn on him.</summary>
    [HarmonyPatch(typeof(PawnRenderNode), nameof(PawnRenderNode.AppendRequests))]
    internal static class RSW_OneBodyNothingFloats
    {
        private static bool Prefix(PawnRenderNode __instance, PawnDrawParms parms)
        {
            if (RSW_OneBody.Of(parms.pawn) == null) return true;
            return !Floats(__instance);
        }
        internal static bool Floats(PawnRenderNode n)
        {
            if (n.apparel != null || n.gene != null || n is PawnRenderNode_Hair || n is PawnRenderNode_Beard || n is PawnRenderNode_Tattoo || n is PawnRenderNode_Stump || n is PawnRenderNode_Swaddle || n is PawnRenderNode_Fur) return true;
            return n.hediff != null && n.Props.parentTagDef != PawnRenderNodeTagDefOf.Head;      // an eye of metal lies in his face; an arm or a leg of it was drawn for a man
        }
    }

    [HarmonyPatch(typeof(PawnRenderTree), "AdjustParms")]
    internal static class RSW_OneBodyParms
    {
        private static void Prefix(Pawn ___pawn, ref PawnDrawParms parms)
        {
            if (RSW_OneBody.Of(___pawn) == null) return;
            parms.crawling = false;                                                       // he always goes on his belly: no turned head
            parms.flags &= ~(PawnRenderFlags.HeadStump | PawnRenderFlags.NoBody | PawnRenderFlags.Clothes | PawnRenderFlags.Headgear);
        }
        private static void Postfix(Pawn ___pawn, ref PawnDrawParms parms)
        {
            if (RSW_OneBody.Of(___pawn) == null) return;
            if (parms.rotDrawMode == RotDrawMode.Dessicated || RSW_OneBody.Lies(parms)) parms.skipFlags |= RenderSkipFlagDefOf.Eyes;      // the lying picture has its own shut eyes: a living face on it would sit beside them
        }
    }

    /// <summary>Far out the game draws people from a shared sheet with a frame two squares wide: it would cut the tail off. So he is always drawn himself. And no mod lifts him for his size: his place is set by his own record.</summary>
    [HarmonyPatch(typeof(PawnRenderer), "ParallelGetPreRenderResults")]
    internal static class RSW_OneBodyNoSheet
    {
        [System.ThreadStatic] private static Vector3 place;
        [HarmonyPrefix, HarmonyPriority(Priority.First + 100)]
        private static void First(Vector3 drawLoc) { place = drawLoc; }
        [HarmonyPrefix, HarmonyPriority(Priority.Last - 100)]
        private static void Last(Pawn ___pawn, ref Vector3 drawLoc, ref bool disableCache) { if (RSW_OneBody.Of(___pawn) != null) { disableCache = true; drawLoc = place; } }
    }

    /// <summary>In a bed a human is moved up until his head is on the pillow. He lies in the middle of it, whole.</summary>
    [HarmonyPatch(typeof(PawnRenderer), "GetBodyPos")]
    internal static class RSW_OneBodyInBed
    {
        private static void Postfix(Pawn ___pawn, PawnPosture posture, ref Vector3 __result, ref bool showBody)
        {
            if (posture == PawnPosture.Standing || RSW_OneBody.Of(___pawn) == null) return;
            Building_Bed bed = ___pawn.CurrentBed(); if (bed == null) return;
            Vector3 c = bed.TrueCenter(), slot = ___pawn.Position.ToVector3Shifted();
            if (bed.Rotation.IsHorizontal) { __result.x = c.x; __result.z = slot.z; } else { __result.x = slot.x; __result.z = c.z; }
            showBody = true;
        }
    }

    /// <summary>The click area goes with the drawn size: a click anywhere on him finds him.</summary>
    [HarmonyPatch(typeof(GenUI), nameof(GenUI.ThingsUnderMouse))]
    public static class RSW_OneBodyClick
    {
        private static void Postfix(Vector3 clickPos, TargetingParameters clickParams, ITargetingSource source, List<Thing> __result)
        {
            IReadOnlyList<Pawn> pawns = Find.CurrentMap.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i]; RSW_OneBody b = RSW_OneBody.Of(p); if (b == null) continue;
                Vector3 at = p.DrawPos; if (!b.Holds(Facing(p), clickPos.x - at.x, clickPos.z - at.z, RSW_OneBody.Grown(p))) continue;
                if (!clickParams.CanTarget(p, source) || p.IsHiddenFromPlayer()) continue;
                // who stands right under the pointer comes first, then he, then what lies on the ground
                __result.Remove(p);
                int k = 0; while (k < __result.Count && __result[k] is Pawn q && (q.DrawPos - clickPos).MagnitudeHorizontal() < 0.4f && (q.DrawPos - clickPos).MagnitudeHorizontal() < (at - clickPos).MagnitudeHorizontal()) k++;
                __result.Insert(k, p);
            }
        }
        /// <summary>For a live test: what a click at this place of the map would find, the first first.</summary>
        public static string Under(float x, float z)
        {
            List<Thing> l = GenUI.ThingsUnderMouse(new Vector3(x, 0f, z), 1f, TargetingParameters.ForPawns());
            return l.Count == 0 ? "nothing" : string.Join(",", l.ConvertAll(t => t.ThingID));
        }
        internal static Rot4 Facing(Pawn p) { return p.GetPosture() == PawnPosture.Standing || p.Crawling ? p.Rotation : p.Drawer.renderer.LayingFacing(); }
    }

    /// <summary>The brackets of the selection stand round all of him.</summary>
    [HarmonyPatch(typeof(SelectionDrawer), nameof(SelectionDrawer.DrawSelectionBracketFor))]
    internal static class RSW_OneBodyBrackets
    {
        private static readonly Vector3[] at = new Vector3[4];
        private static bool Prefix(object obj, Material overrideMat)
        {
            if (!(obj is Pawn p) || !p.Spawned) return true;
            RSW_OneBody b = RSW_OneBody.Of(p); if (b == null) return true;
            Rect r = b.Box(RSW_OneBodyClick.Facing(p), RSW_OneBody.Grown(p)); Vector3 c = p.DrawPos; c.x += r.center.x; c.z += r.center.y;
            SelectionDrawerUtility.CalculateSelectionBracketPositionsWorld(at, (object)p, c, r.size, SelectionDrawer.SelectTimes, Vector2.one, 1f, p.def.deselectedSelectionBracketFactor);
            for (int i = 0; i < 4; i++) Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(at[i], Quaternion.AngleAxis(-90f * i, Vector3.up), Vector3.one), overrideMat ?? RSW_OneBodyBlank.Bracket, 0);
            return false;
        }
    }

    /// <summary>What he can put on: belts and packs. Clothes, armour and hats are cut for shoulders, legs and a skull with a neck under it.</summary>
    [HarmonyPatch(typeof(ApparelUtility), nameof(ApparelUtility.HasPartsToWear))]
    internal static class RSW_OneBodyWears
    {
        private static void Postfix(Pawn p, ThingDef apparel, ref bool __result) { if (__result) { RSW_OneBody b = RSW_OneBody.Of(p); if (b != null && !b.Wears(apparel)) __result = false; } }
    }

    /// <summary>A people that wears no clothes is not ashamed of it.</summary>
    [HarmonyPatch(typeof(Pawn_ApparelTracker), nameof(Pawn_ApparelTracker.PsychologicallyNude), MethodType.Getter)]
    internal static class RSW_OneBodyNotNaked
    {
        private static void Postfix(Pawn_ApparelTracker __instance, ref bool __result) { if (__result && RSW_StarWarsRacesSettings.huttsWearOnlyBelts && RSW_OneBody.Of(__instance.pawn) != null) __result = false; }
    }
}
