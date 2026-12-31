// Living faces: the record of one head (or one machine body). A record is found by the path of the head or body
// picture a pawn wears, or by the def name of its race given in XML: no code names a species.
using System;
using System.Collections.Generic;
using UnityEngine;
using RimWorld;
using Verse;

namespace RM_Faces
{
    public enum RM_PartKind { EyeLeft, EyeRight, Mouth, Brow, MarkBruise, MarkScar, LampGlow, LampDark, Fixed, Jaw, Loss, Maw }      // Maw: a mouth wide open that takes the small mouth's place in a shout, a bite, a scream (Rakatan)
    /// <summary>Skin: the shader and colour of the picture the part lies on (so a patch is never a stain).</summary>
    public enum RM_PartShader { Skin, Cutout, Transparent, Glow }

    /// <summary>How a part of the head joins the act: an ear lies back in anger, a snout and tusks go with the words, a stalk
    /// rises and turns to what it looks at. Whole face does it in full, the other two a little.</summary>
    public enum RM_Limb { None, Ear, Stalk, Snout, Tusk }

    /// <summary>What a face can have lost. R is the person's right: the left of the picture from the front, and the side seen when he faces east.</summary>
    [Flags]
    public enum RM_LossKey { None = 0, EyeR = 1, EyeL = 2, Nose = 4, EarR = 8, EarL = 16, Jaw = 32, Claws = 64, Horn = 128 }

    /// <summary>A rectangle of the head picture that another picture replaces, also where the head ends there: files <path>_<view>. Rects are x, y from the top, width, height in parts of the canvas; no width: not in this view.</summary>
    public class RM_LossCut
    {
        public RM_LossKey key;
        [NoTranslate] public string path;
        public Rect south, east, north;
        public Rect Of(int view) { return view == 0 ? south : (view == 1 ? east : north); }
    }

    public class RM_FacePart
    {
        public RM_PartKind kind;
        [NoTranslate] public string tex;                 // files are <tex>_<frame>_<south|east|north>
        // centre and size in parts of the parent's canvas: x from the left, y from the top. x < 0: not in this view.
        public Vector2 southPos = new Vector2(-1f, -1f), southSize;
        public Vector2 eastPos = new Vector2(-1f, -1f), eastSize;
        public Vector2 northPos = new Vector2(-1f, -1f), northSize;
        public RM_PartShader shader = RM_PartShader.Skin;
        public float layer = -1f;                        // -1: the default of its kind (56 to 59)
        public Color color = Color.white;                // a lamp's own colour
        public int index;                                // which lamp of the machine
        public bool slides;                              // the part itself moves with the gaze (stalk eyes, lamps)
        public float room = 0.02f;                       // how far a lamp slides, canvas parts
        public Vector2 slideAxis = new Vector2(1f, 0f);  // along which line of the canvas a lamp slides (y up)
        public bool grows = true;                        // Big features may enlarge it
        public float whiteMost = 1f;                     // LampGlow: how far a bright lamp may go to white; on a cream head white is no light
        public bool halo;                                // LampGlow: the wide shine round a lamp, seen at normal zoom; only as strong as the lamp
        public bool whole;                               // only on the whole painted head (heads of parts switched off)
        public bool visor;                               // the eye of a stalk race under a mask or full helmet: drawn only then, below the headgear
        public bool own;                                 // an eye that the bare head lacks: always drawn
        public float growMax = 1.35f;                    // the largest size a style may give it
        public bool tinted;                              // takes the colour of its slot (bone, iris), not the skin's
        public bool covers;                              // a LampDark that hides a lamp painted in the picture: always drawn, opaque

        public List<RM_Style> styles;                    // the solutions this picture belongs to; none given: all three
        public RM_Limb limb = RM_Limb.None;
        public Vector2 southHinge = new Vector2(-1f, -1f), eastHinge = new Vector2(-1f, -1f);   // where it is joined to the head, canvas parts
        public float side = 1f;                          // 1: it is on the screen's right of its hinge in the south view, -1: left
        public float swing = 18f;                        // degrees at the full act
        public float reach;                              // Stalk: how far it is pulled in or stretched, canvas parts
        public float reachOut = -1f;                     // Stalk: how far it may be stretched when that is less than reach: its root must stay in the skull
        public Vector2 Hinge(int view) { return view == 0 ? southHinge : (view == 1 ? eastHinge : new Vector2(-1f, -1f)); }
        public bool geneTint;                            // an iris: drawn only over a gene's eye colour, and in that colour
        /// <summary>Loss: the wound it shows (RM_LossKey). Any other part: hideWith names the wounds that take it away.</summary>
        public RM_LossKey loss = RM_LossKey.None;
        public bool made;                                // Loss: shown when the part is replaced (a bionic ear or jaw), not when it is gone
        public RM_LossKey hideWith = RM_LossKey.None;      // a [Flags] enum is written as <li> lines; a List of it gives the game an XML error for each line
        public int HideBits { get { return (int)hideWith; } }
        public bool withJaw;                             // a mouth that goes down with half the drop of the jaw

        public bool InStyle(RM_Style s) { return styles == null || styles.Count == 0 || styles.Contains(s); }
        public Vector2 Pos(int view) { return view == 0 ? southPos : (view == 1 ? eastPos : northPos); }
        public Vector2 Size(int view) { return view == 0 ? southSize : (view == 1 ? eastSize : northSize); }
    }

    public class RM_FaceDef : Def
    {
        [NoTranslate] public List<string> headPaths;     // head pictures this record is for
        [NoTranslate] public List<string> headPathPrefixes;
        [NoTranslate] public List<string> bodyPaths;     // body pictures (droids, mechanoids)
        [NoTranslate] public List<string> races;         // race def names, when no picture path tells
        [NoTranslate] public List<string> genes;         // gene def names: a kind that wears common heads (first of all keys)
        public bool onBody;                              // parts and acting hang on the Body node
        public bool machine;                             // speaks by lamp
        public RM_LampFamily family = RM_LampFamily.Labour;
        public bool lids = true, gaze = true, mouth = true, eyesApart;
        public bool headActs = true;
        public bool keepGeneEyes;                        // an ordinary flat head: a gene's coloured eyes stay, our lid shuts over them
        public bool paintedEyes;                         // the head picture has its eyes painted in: a gene's eye node is not drawn on it
        /// <summary>A people painted in one manner acts in that manner, whichever style the settings hold: the owner judged them so (Dec 26 2026).
        /// Only a record with pictures of its own for a style has three.</summary>
        public bool OneManner
        {
            get
            {
                if (oneManner == 0)
                {
                    bool one = paintedEyes && !machine;
                    if (one && parts != null) foreach (RM_FacePart p in parts) if (!p.styles.NullOrEmpty()) one = false;
                    oneManner = one ? 1 : 2;
                }
                return oneManner == 1;
            }
        }
        private int oneManner;
        private int maw;
        /// <summary>This head has a picture of a mouth wide open (RM_PartKind.Maw).</summary>
        public bool HasMaw { get { if (maw == 0) maw = parts != null && parts.Exists(p => p.kind == RM_PartKind.Maw) ? 1 : 2; return maw == 1; } }
        /// <summary>One pair of eyes for each head: ours or the painted ones, never a gene's pair as well.</summary>
        public bool HidesGeneEyes()
        {
            if (keepGeneEyes) return false;
            if (paintedEyes || machine) return true;     // a machine has lamps: an eye colour gene (a droid race is a Human child) must not paint eyes on it
            if (parts != null) for (int i = 0; i < parts.Count; i++) if (parts[i].kind == RM_PartKind.EyeLeft || parts[i].kind == RM_PartKind.EyeRight) return true;
            return !slots.NullOrEmpty();
        }
        public float tilt = 1f;                          // factor on the style's tilt
        public Vector3 bindSouth, bindEast, helmSouth, helmEast;   // the same for a cloth over the eyes and for a full helmet; not given: as a hat
        public Vector3 overSouth, overEast, overHelm;              // the same for a hat that Painted Clothes painted for painted heads (hatSouth and hatEast do not reach it)
        public Vector3 hatSouth, hatEast;                // headgear on this head: moved (x, up; canvas parts) and its size (0: as it is)
        public List<string> likes;                       // def names (or how they begin) of what this kind looks at first when nothing calls
        public float neck = 0.25f;                       // pivot below the node's centre, parts of its canvas
        public List<RM_FacePart> parts;
        // a head made of parts
        [NoTranslate] public string basePath;            // the bare head
        [NoTranslate] public string youngOf;             // the grown record whose people under 18 wear this face
        public RM_YoungAge youngAge;                     // which of them
        [Unsaved] public RM_FaceDef[] young;             // on the grown record: Kid, Youth
        [NoTranslate] public string bodySkin;            // RM_Faces/Bodies/<bodySkin>/<body type>
        public float womanHead = 0.86f;                  // the size of the head on the painted torso of a woman
        public float womanShift;                         // the same on a woman's narrow torso only (more x): the neck stood out behind the head as a square stump (Sith woman, people17); tools/neck_check.py women --fix measures it
        public Vector2 profileShift;                    // side view on our own body: the head further back over the neck (x) and lower (y), canvas parts; a thin neck stood out behind the jaw (Muun)
        public bool ownMane;                            // the head is painted with its mane: no hair of the game on top of it (Bothan, the Cathar man: it lay there like a wig)
        public bool noBodyHair;                          // wears a human's body, but is of a people with a bare hide (Yoda's)
        public float skinVary;                           // 0..1: how much the skin differs from pawn to pawn
        public float skinFloor;                          // a skin darker than this (0..1) is lifted towards it, so that eyes and brow stay to be seen; 0: never
        public List<RM_FaceSlot> slots;
        public List<RM_LossCut> cuts;                    // what a lost part changes in the outline of the head
        private int lossBits = -1;
        /// <summary>Every loss this head has a picture for.</summary>
        public int LossBits { get { if (lossBits < 0) { int b = 0; if (cuts != null) foreach (RM_LossCut c in cuts) b |= (int)c.key; if (parts != null) foreach (RM_FacePart p in parts) b |= (int)p.loss; lossBits = b; } return lossBits; } }

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            if (headPaths.NullOrEmpty() && bodyPaths.NullOrEmpty() && races.NullOrEmpty() && headPathPrefixes.NullOrEmpty() && genes.NullOrEmpty() && youngOf.NullOrEmpty())
                yield return "no headPaths, bodyPaths, headPathPrefixes or races: the record can never be found";
            if (parts != null)
                foreach (RM_FacePart p in parts)
                    if (p.tex.NullOrEmpty()) yield return "a part of kind " + p.kind + " has no tex";
        }
    }

    /// <summary>Kid: baby and child, to 12. Youth: 13 to 17.</summary>
    public enum RM_YoungAge : byte { Kid, Youth }

    /// <summary>A state of a machine told by a hediff or a need, by def name, so no other mod is referenced.</summary>
    public class RM_LampRuleDef : Def
    {
        [NoTranslate] public string hediff;
        [NoTranslate] public string need;
        public float below = 0.15f;
        public RM_LampState state = RM_LampState.Off;
        public int priority;
        [Unsaved] public HediffDef hediffDef;
        [Unsaved] public NeedDef needDef;
    }

    public static class RM_FaceLookup
    {
        private static Dictionary<string, RM_FaceDef> byHead, byBody, byRace, byGene;
        private static List<KeyValuePair<string, RM_FaceDef>> prefixes;
        public static List<RM_LampRuleDef> rules;

        private static void Build()
        {
            var h = new Dictionary<string, RM_FaceDef>();
            var b = new Dictionary<string, RM_FaceDef>();
            var r = new Dictionary<string, RM_FaceDef>();
            var g = new Dictionary<string, RM_FaceDef>();
            var p = new List<KeyValuePair<string, RM_FaceDef>>();
            foreach (RM_FaceDef d in DefDatabase<RM_FaceDef>.AllDefsListForReading)
            {
                if (!d.youngOf.NullOrEmpty())
                {
                    RM_FaceDef grown = DefDatabase<RM_FaceDef>.GetNamedSilentFail(d.youngOf);
                    if (grown != null) { if (grown.young == null) grown.young = new RM_FaceDef[2]; grown.young[(int)d.youngAge] = d; }
                }
                if (d.headPaths != null) foreach (string s in d.headPaths) h[s] = d;
                if (d.bodyPaths != null) foreach (string s in d.bodyPaths) b[s] = d;
                if (d.races != null) foreach (string s in d.races) r[s] = d;
                if (d.genes != null) foreach (string s in d.genes) g[s] = d;
                if (d.headPathPrefixes != null) foreach (string s in d.headPathPrefixes) p.Add(new KeyValuePair<string, RM_FaceDef>(s, d));
            }
            p.Sort((x, y) => y.Key.Length.CompareTo(x.Key.Length));
            var rl = new List<RM_LampRuleDef>();
            foreach (RM_LampRuleDef d in DefDatabase<RM_LampRuleDef>.AllDefsListForReading)
            {
                if (!d.hediff.NullOrEmpty()) d.hediffDef = DefDatabase<HediffDef>.GetNamedSilentFail(d.hediff);
                if (!d.need.NullOrEmpty()) d.needDef = DefDatabase<NeedDef>.GetNamedSilentFail(d.need);
                if (d.hediffDef != null || d.needDef != null) rl.Add(d);
            }
            rl.Sort((x, y) => y.priority.CompareTo(x.priority));
            rules = rl; byBody = b; byRace = r; byGene = g; prefixes = p; byHead = h;
        }

        /// <summary>After a def was changed in play (a check tool): find all records again.</summary>
        public static void Reset() { byHead = null; }

        /// <summary>The face for this pawn's age: a grown record hands over to its young one under 18, when there is one.</summary>
        private static RM_FaceDef Aged(Pawn pawn, RM_FaceDef d)
        {
            if (d?.young == null || !RM_FacesMod.S.enabled || !RM_Looks.Young(pawn)) return d;
            return d.young[pawn.DevelopmentalStage.Baby() || pawn.DevelopmentalStage.Child() ? 0 : 1] ?? d;
        }

        /// <summary>The record of a head picture, or null.</summary>
        public static RM_FaceDef ByHead(Pawn pawn)
        {
            string head = pawn?.story?.headType?.graphicPath;
            if (head == null) return null;
            if (byHead == null) lock (RM_FaceStates.gate) { if (byHead == null) Build(); }
            return byHead.TryGetValue(head, out RM_FaceDef d) ? Aged(pawn, d) : null;
        }

        /// <summary>The record of a kind that wears common heads (the hooded one).</summary>
        public static RM_FaceDef ByGene(Pawn pawn)
        {
            if (pawn?.genes == null) return null;
            if (byHead == null) lock (RM_FaceStates.gate) { if (byHead == null) Build(); }
            if (byGene.Count == 0) return null;
            foreach (Gene g in pawn.genes.GenesListForReading) if (g.Active && byGene.TryGetValue(g.def.defName, out RM_FaceDef d)) return d;
            return null;
        }

        /// <summary>Main thread only (tree setup).</summary>
        public static RM_FaceDef Find(Pawn pawn, PawnRenderTree tree)
        {
            if (byHead == null) Build();
            RM_FaceDef d;
            if (byGene.Count > 0 && pawn.genes != null)
            {
                List<Gene> gs = pawn.genes.GenesListForReading;
                for (int i = 0; i < gs.Count; i++)
                    if (gs[i].Active && byGene.TryGetValue(gs[i].def.defName, out d)) return d;
            }
            string head = pawn.story?.headType?.graphicPath;
            if (head != null && byHead.TryGetValue(head, out d)) return Aged(pawn, d);
            if (byRace.Count > 0 && byRace.TryGetValue(pawn.def.defName, out d)) return d;
            if (byBody.Count > 0)
            {
                string body = null;
                try
                {
                    if (tree.TryGetNodeByTag(PawnRenderNodeTagDefOf.Body, out PawnRenderNode n) && n != null)
                        body = (n.PrimaryGraphic ?? n.GraphicFor(pawn))?.path;
                }
                catch (Exception) { body = null; }
                if (body != null && byBody.TryGetValue(body, out d)) return d;
            }
            if (head != null)
                for (int i = 0; i < prefixes.Count; i++)
                    if (head.StartsWith(prefixes[i].Key, StringComparison.Ordinal)) return prefixes[i].Value;
            return null;
        }
    }
}
