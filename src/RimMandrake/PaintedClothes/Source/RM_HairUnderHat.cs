using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.PaintedClothes
{
    // Hair under a hat, for every person, every hairstyle and every hat or helmet of any mod. The game leaves the hair out when the headgear covers the skull; this
    // node draws it then, pressed under the shell by RM_HairPress.cs. The pictures are made in memory, once for a hairstyle and what lies on it, on a worker thread;
    // until they are ready the person is drawn as the game does it. The mod Faces had a node of its own for its painted people, which cut the hair off in one straight
    // line and left it as wide as it was: it draws nothing while this one works.
    public static class HairUnderHats
    {
        private const string Made = "RM_HairUnderHat";
        private const int Most = 600;                                // pictures kept: one of 512 x 512 holds about a third of a megabyte
        private const int StartsInOneFrame = 2;                      // each reads six pictures back from the graphics card, some milliseconds

        private sealed class Look
        {
            public string Key, Path; public bool Ready, Whole; public List<Pawn> Wearers = new List<Pawn>();
            public Texture2D[] Hair; public Texture2D[][] Hats; public bool Closed, Own; public float Wide, High, Up;
            public Picture[] Done; public Exception Fault;
        }

        private static readonly Dictionary<string, Look> looks = new Dictionary<string, Look>();
        private static readonly Queue<Look> asked = new Queue<Look>();
        private static readonly ConcurrentQueue<Look> ready = new ConcurrentQueue<Look>();
        private static readonly List<Texture2D> pictures = new List<Texture2D>();
        private static readonly Rot4[] sides = { Rot4.South, Rot4.East, Rot4.North };
        private static readonly string[] names = { "_south", "_east", "_north" };
        private static readonly HashSet<ThingDef> hides = new HashSet<ThingDef>(), shuts = new HashSet<ThingDef>();
        private static int count, working;

        public static void Install()
        {
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.apparel == null) continue;
                List<RenderSkipFlagDef> flags = d.apparel.renderSkipFlags; bool full = d.apparel.bodyPartGroups.Contains(BodyPartGroupDefOf.FullHead);      // as PawnRenderTree.AdjustParms asks
                if (flags != null ? flags.Contains(RenderSkipFlagDefOf.Hair) : full || d.apparel.bodyPartGroups.Contains(BodyPartGroupDefOf.UpperHead)) hides.Add(d);
                if (d.HasModExtension<ClosedHelmet>() || (flags != null ? flags.Contains(RenderSkipFlagDefOf.Eyes) : full)) shuts.Add(d);
            }
            var harmony = new Harmony(Wardrobe.HarmonyId + ".hair");
            harmony.Patch(AccessTools.Method(typeof(Root), nameof(Root.Update)), postfix: new HarmonyMethod(typeof(HairUnderHats), nameof(AfterUpdate)));
            Type other = AccessTools.TypeByName("RM_Faces.RM_PawnRenderNode_HatHair"); MethodInfo has = other == null ? null : AccessTools.Method(other, "Has");
            if (has != null && has.ReturnType == typeof(bool)) harmony.Patch(has, prefix: new HarmonyMethod(typeof(HairUnderHats), nameof(BeforeFacesHas)));
        }

        private static bool BeforeFacesHas(ref bool __result)
        {
            if (!PaintedClothesSettings.hairUnderHats) return true;
            __result = false;
            return false;
        }

        public static bool Has(Pawn pawn)
        {
            if (!PaintedClothesSettings.hairUnderHats || pawn.story?.hairDef == null || pawn.story.hairDef.noGraphic || pawn.apparel == null) return false;
            List<Apparel> worn = pawn.apparel.WornApparel;
            for (int i = 0; i < worn.Count; i++) if (hides.Contains(worn[i].def)) return true;
            return false;
        }

        // The hair of this person as the hats on it leave it. null: not made yet, or nothing is left. whole: the hair without a hat.
        public static Graphic Pressed(Pawn pawn, Graphic whole)
        {
            if (whole?.path == null || !(whole is Graphic_Multi)) return null;
            if (whole.Shader == ShaderDatabase.Transparent) return whole;                       // stubble lies flat on the skin
            var on = new List<Graphic>(); bool closed = false, own = false; bool statue = pawn.Drawer.renderer.StatueColor.HasValue;
            foreach (Apparel a in pawn.apparel.WornApparel)
            {
                if (!hides.Contains(a.def)) continue;
                own |= a.def.HasModExtension<MadeForHeads>(); closed |= shuts.Contains(a.def) || Heads.ShutsInSnout(pawn, a);
                if (ApparelGraphicRecordGetter.TryGetGraphicApparel(a, pawn.story.bodyType, statue, out ApparelGraphicRecord rec) && rec.graphic is Graphic_Multi) on.Add(rec.graphic);
            }
            if (on.Count == 0) return null;                                                      // a hat that draws itself in another way
            Vector2 size = pawn.story.headType?.hairMeshSize ?? new Vector2(1.5f, 1.5f); float up = Heads.HatUp(new PawnDrawParms { pawn = pawn, facing = Rot4.South });
            string key = whole.path + "|" + string.Join("|", on.Select(g => g.path)) + "|" + closed + own + size.x + "x" + size.y + "^" + up;
            if (!looks.TryGetValue(key, out Look look))
            {
                look = looks[key] = new Look { Key = key, Path = Made + ++count + "/" + whole.path, Closed = closed, Own = own, Wide = size.x / 1.5f, High = size.y / 1.5f, Up = up / 1.5f * HairPress.Canvas,
                    Hair = sides.Select(s => Face(whole, s)).ToArray(), Hats = sides.Select(s => on.Select(g => Face(g, s)).Where(t => t != null).ToArray()).ToArray() };
                asked.Enqueue(look);
            }
            if (!look.Ready) { if (!look.Wearers.Contains(pawn)) look.Wearers.Add(pawn); return null; }
            return look.Fault != null ? null : look.Whole ? whole : GraphicDatabase.Get<Graphic_Multi>(look.Path, whole.Shader, whole.drawSize, whole.Color, whole.ColorTwo);
        }

        private static Texture2D Face(Graphic g, Rot4 side) => g.MatAt(side)?.mainTexture as Texture2D;

        private static void AfterUpdate()
        {
            for (int n = 0; n < StartsInOneFrame && asked.Count > 0; n++)
            {
                Look look = asked.Dequeue();
                try
                {
                    Picture[] hair = look.Hair.Select(t => t == null ? null : Wardrobe.Read(t)).ToArray();
                    HairPress.Hat[][] hats = look.Hats.Select((row, i) => row.Select(t => new HairPress.Hat(Wardrobe.Read(t), 1f, i == 2 ? 0f : look.Up)).ToArray()).ToArray();
                    look.Hair = null; look.Hats = null; working++;
                    ThreadPool.QueueUserWorkItem(_ => { Work(look, hair, hats); ready.Enqueue(look); });
                }
                catch (Exception e) { look.Fault = e; Finish(look); }
            }
            while (working > 0 && ready.TryDequeue(out Look done)) { working--; Finish(done); }
        }

        private static void Work(Look look, Picture[] hair, HairPress.Hat[][] hats)
        {
            try { look.Done = HairPress.Views(hair, hats, look.Closed, look.Wide, look.High, look.Own); }
            catch (Exception e) { look.Fault = e; }
        }

        private static void Finish(Look look)
        {
            look.Ready = true;
            if (look.Fault != null) Log.ErrorOnce(Wardrobe.LogTag + " the hair under a hat stays hidden, as the game does it (" + look.Key + "): " + look.Fault, look.Key.GetHashCode() ^ 0x4A1);
            else if (!looks.TryGetValue(look.Key, out Look now) || now != look) return;          // a setting changed meanwhile
            else if (look.Done == null) look.Whole = true;                           // a band or a coronet
            else
            {
                if (pictures.Count + 3 > Most) Forget(look);
                for (int i = 0; i < 3; i++)
                {
                    if (look.Done[i] == null) continue;
                    Texture2D t = Wardrobe.Write(look.Done[i], look.Path + names[i]); Wardrobe.Mine[look.Path + names[i]] = t; pictures.Add(t);
                }
            }
            look.Done = null;
            foreach (Pawn p in look.Wearers) if (!p.Discarded) p.Drawer?.renderer?.SetAllGraphicsDirty();
            look.Wearers.Clear();
        }

        // Every picture goes, and who wears a hat is drawn anew. `keep`: this one is being made now.
        private static void Forget(Look keep)
        {
            foreach (Look old in looks.Values) for (int i = 0; i < 3; i++) Wardrobe.Mine.Remove(old.Path + names[i]);
            foreach (Texture2D t in pictures) UnityEngine.Object.Destroy(t);
            pictures.Clear(); looks.Clear(); asked.Clear();
            if (keep == null) return;
            looks[keep.Key] = keep; Wardrobe.RedrawAll();
        }

        public static void Changed() => Forget(null);

        // For the live test.
        public static string Report() => looks.Count + " looks, " + looks.Values.Count(l => l.Ready) + " ready, " + looks.Values.Count(l => l.Whole) + " whole, " + looks.Values.Count(l => l.Fault != null) + " failed, " + pictures.Count + " pictures";
    }

    public class HairUnderHatNode : PawnRenderNode_Hair
    {
        public HairUnderHatNode(Pawn pawn, PawnRenderNodeProperties props, PawnRenderTree tree) : base(pawn, props, tree) { }
        public override Graphic GraphicFor(Pawn pawn) => HairUnderHats.Pressed(pawn, base.GraphicFor(pawn));
    }

    public class HairUnderHatWorker : PawnRenderNodeWorker_FlipWhenCrawling
    {
        public override bool CanDrawNow(PawnRenderNode node, PawnDrawParms parms) => (parms.skipFlags & (ulong)RenderSkipFlagDefOf.Hair) != 0 && base.CanDrawNow(node, parms);
    }

    public class HairUnderHatSetup : DynamicPawnRenderNodeSetup
    {
        private static readonly PawnRenderNodeProperties props = new PawnRenderNodeProperties
        {
            debugLabel = "RM hair pressed under a hat", nodeClass = typeof(HairUnderHatNode), workerClass = typeof(HairUnderHatWorker), parentTagDef = PawnRenderNodeTagDefOf.Head,
            colorType = PawnRenderNodeProperties.AttachmentColorType.Hair, rotDrawMode = RotDrawMode.Fresh | RotDrawMode.Rotting, baseLayer = 62f, useGraphic = true       // as the hair of the game
        };
        public override bool HumanlikeOnly => true;
        public override IEnumerable<(PawnRenderNode node, PawnRenderNode parent)> GetDynamicNodes(Pawn pawn, PawnRenderTree tree)
        {
            if (HairUnderHats.Has(pawn) && tree.ShouldAddNodeToTree(props)) yield return (new HairUnderHatNode(pawn, props, tree), null);
        }
    }
}
