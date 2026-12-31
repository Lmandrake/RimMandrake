// Living faces: a race's head as a bare base plus parts (eyes, brow, snout, mouth, tusks, ears, horns, marks). Which part
// a pawn wears comes from its id number, so nothing is saved until the player changes one; then the choice is kept on the
// pawn (RM_FacePicks). The head and body nodes are subclasses named in the render tree by an XML patch.
using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RM_Faces
{
    /// <summary>One thing a slot can hold: one snout, one pair of ears. All its pictures are cut on the same bare head.</summary>
    public class RM_FaceOption
    {
        [NoTranslate] public string key;
        [MustTranslate] public string label;
        public float weight = 1f;
        public List<RM_FacePart> parts;
    }

    public class RM_FaceSlot
    {
        [NoTranslate] public string key;
        [MustTranslate] public string label;
        public bool mayBeNone;
        public float noneChance;
        public float vary;                    // size differs by up to this part from pawn to pawn
        public Vector2 shift;                 // place differs by up to this, canvas parts
        public List<Color> tints;             // colours of its own (bone, iris); none: the colour of the skin
        public List<RM_FaceOption> options;

        public RM_FaceOption Option(string k)
        {
            if (options != null && k != null) for (int i = 0; i < options.Count; i++) if (options[i].key == k) return options[i];
            return null;
        }
    }

    /// <summary>How one pawn wears one slot. Read by the drawing threads, never changed after the tree is set up.</summary>
    public class RM_SlotLook
    {
        public RM_FaceSlot slot;
        public RM_FaceOption option;
        public float scale = 1f, dx, dy;
        public int tint;
        public Color Tint => slot.tints.NullOrEmpty() ? Color.white : slot.tints[Mathf.Clamp(tint, 0, slot.tints.Count - 1)];
    }

    public class RM_Pick : IExposable
    {
        public const string None = "-";
        public string option;
        public float scale = 1f, dx, dy;
        public int tint;
        public void ExposeData()
        {
            Scribe_Values.Look(ref option, "option");
            Scribe_Values.Look(ref scale, "scale", 1f);
            Scribe_Values.Look(ref dx, "dx", 0f);
            Scribe_Values.Look(ref dy, "dy", 0f);
            Scribe_Values.Look(ref tint, "tint", 0);
        }
    }

    /// <summary>The player's own choices for one pawn, by slot. Empty, and not written to the save, until he makes one.</summary>
    public class RM_FacePicks : ThingComp
    {
        public Dictionary<string, RM_Pick> picks;
        public int old = -1;                  // healed wounds that are no part of the health tab (claw scars, broken horns): RM_LossKey bits; -1: as he was born
        public int style = -1, seed;          // set only by the staging tools: a person shown in one solution, the double of another
        /// <summary>Set by the staging of a walk only: the game lets an idle drafted pawn go after 10000 ticks and it leaves its station
        /// (walk trial, Dec 26). A held one is drafted anew and fed; undraft it by hand and it is free.</summary>
        public bool held, sits; public IntVec3 heldAt = IntVec3.Invalid;      // sits: held without a draft, on a stool by the fire
        public override void CompTickInterval(int delta)
        {
            if (!held || !(parent is Pawn p) || !p.Spawned) return;
            if (p.debugRotLocked && p.pather != null && p.pather.Moving) p.debugRotLocked = false;      // ordered to walk, he turns as anybody does (review 002, FA2-1)
            if (sits)
            {
                if (p.Drafted || p.CurJob != null && p.CurJob.playerForced && p.CurJobDef != JobDefOf.Wait) { held = sits = false; p.debugRotLocked = false; return; }
                if (!p.IsHashIntervalTick(120, delta)) return;
                if (p.needs != null) foreach (Need n in p.needs.AllNeeds) n.CurLevelPercentage = 1f;
                if (p.Downed || p.CurJobDef == JobDefOf.Wait && p.Position == heldAt) return;
                if (p.Position != heldAt) { p.pather?.StopDead(); p.Position = heldAt; p.Notify_Teleported(true, false); }
                p.jobs?.StartJob(JobMaker.MakeJob(JobDefOf.Wait, 60000), JobCondition.InterruptForced);
                return;
            }
            if (!p.IsHashIntervalTick(2500, delta)) return;
            bool ours = p.Faction == Faction.OfPlayer, sleeper = ours && !p.Awake();
            if (ours && !sleeper && (p.drafter == null || !p.drafter.Drafted)) { held = false; return; }
            if (p.needs != null) foreach (Need n in p.needs.AllNeeds) n.CurLevelPercentage = sleeper && n is Need_Rest ? 0.02f : 1f;
            if (sleeper || p.Downed) return;
            if (!ours && heldAt.IsValid && p.Position != heldAt) { p.pather?.StopDead(); p.Position = heldAt; p.Notify_Teleported(true, false); }
            if (!ours) { p.jobs?.StartJob(JobMaker.MakeJob(JobDefOf.Wait, 60000), JobCondition.InterruptForced); return; }
            if (p.pather != null && p.pather.Moving || p.stances?.curStance is Stance_Busy) return;
            bool fire = p.drafter.FireAtWill; p.drafter.Drafted = false; p.drafter.Drafted = true; p.drafter.FireAtWill = fire;     // a new draft sets fire at will: the rifleman shot the raider he only watches
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            if (held || Scribe.mode != LoadSaveMode.Saving) { Scribe_Values.Look(ref held, "RM_faceHeld", false); Scribe_Values.Look(ref sits, "RM_faceSits", false); Scribe_Values.Look(ref heldAt, "RM_faceHeldAt", IntVec3.Invalid); }
            if (style >= 0 || seed != 0 || Scribe.mode != LoadSaveMode.Saving) { Scribe_Values.Look(ref style, "RM_faceStyle", -1); Scribe_Values.Look(ref seed, "RM_faceSeed", 0); }
            if (old >= 0 || Scribe.mode != LoadSaveMode.Saving) Scribe_Values.Look(ref old, "RM_faceOld", -1);
            if (Scribe.mode == LoadSaveMode.Saving && picks.NullOrEmpty()) return;
            Scribe_Collections.Look(ref picks, "RM_facePicks", LookMode.Value, LookMode.Deep);
        }
    }

    public static class RM_Looks
    {
        /// <summary>The record of the head a pawn wears, when that head is made of parts.</summary>
        public static RM_FaceDef PartsDef(Pawn pawn)
        {
            RM_FaceDef d = RM_FaceLookup.ByHead(pawn);
            return d != null && (d.basePath != null || !d.slots.NullOrEmpty()) ? d : null;
        }

        public static bool On => RM_FacesMod.S.enabled && RM_FacesMod.S.raceParts;
        /// <summary>The same for one head. A child's or youth's head has no older picture to go back to: without its parts it was the wrinkled grown face, or a face with no eyes (review 011, FA11-4). It keeps them.</summary>
        public static bool PartsOn(RM_FaceDef d) => RM_FacesMod.S.enabled && (RM_FacesMod.S.raceParts || d != null && !d.youngOf.NullOrEmpty());

        /// <summary>Whose face it is: his own, or for a double (the game's Anomaly duplicates) that of the one he was copied from.</summary>
        internal static int Seed(Pawn p)
        {
            int d = p.TryGetComp<RM_FacePicks>()?.seed ?? 0; if (d != 0) return d;
            int o = p.duplicate?.duplicateOf ?? int.MinValue; return o != int.MinValue ? o : p.thingIDNumber;
        }
        private static float H(Pawn p, int slot, int k) { return RM_FaceMath.Hash01(Seed(p) ^ (slot * 7919 + 13), k); }

        public static RM_SlotLook Look(Pawn pawn, RM_FaceDef def, int index)
        {
            RM_FaceSlot s = def.slots[index];
            if (!def.youngOf.NullOrEmpty())
            {   // the draw goes by the slot's number: a youth draws with the number that the slot has on the grown head, so he keeps his marks at 18
                int g = DefDatabase<RM_FaceDef>.GetNamedSilentFail(def.youngOf)?.slots?.FindIndex(q => q.key == s.key) ?? -1; if (g >= 0) index = g;
            }
            var look = new RM_SlotLook { slot = s };
            RM_Pick pick = null;
            pawn.TryGetComp<RM_FacePicks>()?.picks?.TryGetValue(s.key, out pick);
            RM_FaceOption o = pick != null ? s.Option(pick.option) : null;
            if (pick != null && (o != null || pick.option == RM_Pick.None))
            {
                look.option = o; look.scale = Mathf.Clamp(pick.scale, 0.5f, 1.6f); look.dx = pick.dx; look.dy = pick.dy; look.tint = pick.tint;
                return look;
            }
            look.option = Default(pawn, s, index);
            look.scale = 1f + (H(pawn, index, 2) * 2f - 1f) * s.vary;
            look.dx = (H(pawn, index, 3) * 2f - 1f) * s.shift.x;
            look.dy = (H(pawn, index, 4) * 2f - 1f) * s.shift.y;
            look.tint = s.tints.NullOrEmpty() ? 0 : Mathf.Min((int)(H(pawn, index, 5) * s.tints.Count), s.tints.Count - 1);
            return look;
        }

        private static RM_FaceOption Default(Pawn pawn, RM_FaceSlot s, int index)
        {
            if (s.options.NullOrEmpty() || s.mayBeNone && H(pawn, index, 1) < s.noneChance) return null;
            float sum = 0f; foreach (RM_FaceOption o in s.options) sum += Mathf.Max(0f, o.weight);
            float at = H(pawn, index, 6) * sum;
            foreach (RM_FaceOption o in s.options) { at -= Mathf.Max(0f, o.weight); if (at < 0f) return o; }
            return s.options[s.options.Count - 1];
        }

        public static List<RM_SlotLook> All(Pawn pawn, RM_FaceDef def)
        {
            var list = new List<RM_SlotLook>();
            if (def.slots != null) for (int i = 0; i < def.slots.Count; i++) list.Add(Look(pawn, def, i));
            return list;
        }

        /// <summary>Two of one race never have quite the same skin. Head and body take the same change.</summary>
        public static Color Skin(Color c, Pawn pawn, RM_FaceDef def)
        {
            if (pawn?.Drawer?.renderer?.StatueColor.HasValue ?? false) return c;      // stone is stone: the head stood lighter than the body (review 015, FA15-6)
            float vary = def.skinVary;      // the young have the skin they grow up with: it jumped at 18 (review 012, FA12-3)
            if (!def.youngOf.NullOrEmpty() && !On) return c;      // with the race parts off a grown head keeps the gene's plain colour; so does a young one, or it jumps at 18 all the same (review 013, lead 6)
            if (vary <= 0f && !def.youngOf.NullOrEmpty()) vary = DefDatabase<RM_FaceDef>.GetNamedSilentFail(def.youngOf)?.skinVary ?? 0f;
            float floor = def.skinFloor; if (floor <= 0f && !def.youngOf.NullOrEmpty()) floor = DefDatabase<RM_FaceDef>.GetNamedSilentFail(def.youngOf)?.skinFloor ?? 0f;
            if (vary <= 0f && floor <= 0f) return c;
            Color.RGBToHSV(c, out float h, out float s, out float v);
            h = Mathf.Repeat(h + (H(pawn, 91, 1) * 2f - 1f) * 0.035f * vary, 1f);
            s = Mathf.Clamp01(s * (1f + (H(pawn, 91, 2) * 2f - 1f) * 0.22f * vary));
            v = Mathf.Clamp01(v * (1f + (H(pawn, 91, 3) * 2f - 1f) * 0.16f * vary));
            if (v < floor) { s *= 1f - 0.25f * (floor - v) / floor; v = floor - (floor - v) * 0.35f; }      // near black no eye and no brow was seen (review 014, FA14-5); the darker of two stays the darker
            Color r = Color.HSVToRGB(h, s, v); r.a = c.a;
            return r;
        }

        /// <summary>Under 18, whatever the game's stage calls it (its teenager has a grown body): such a pawn has a dressed body, no build, and nothing of a grown figure.</summary>
        public static bool Young(Pawn pawn) { return pawn?.ageTracker != null && pawn.RaceProps.Humanlike && (!pawn.DevelopmentalStage.Adult() || pawn.ageTracker.AgeBiologicalYears < 18); }
        /// <summary>The tunic whose collar is set low (tools/youth_neck.py).</summary>
        public const string OpenCollar = "RM_Faces/Bodies/Kid/Youth_Hulk";
        /// <summary>The body of the young is cloth all over, a tunic or a wrap (tools/kids_make.py): nothing that the game takes off shows a bare child. One set for every people.</summary>
        public static string YoungBody(Pawn pawn)
        {
            if (pawn.DevelopmentalStage.Baby()) return "RM_Faces/Bodies/Kid/Baby";
            if (pawn.DevelopmentalStage.Child()) return "RM_Faces/Bodies/Kid/Child";
            BodyTypeDef b = pawn.story?.bodyType;      // the tunic drawn in under the shirts of that body (tools/youth_tunic.py): a strip of it stood out behind a girl's back
            return "RM_Faces/Bodies/Kid/Youth" + (b == BodyTypeDefOf.Female ? "_Female" : b == BodyTypeDefOf.Thin ? "_Thin" : b == BodyTypeDefOf.Male ? "_Male" : b == BodyTypeDefOf.Hulk || b == BodyTypeDefOf.Fat ? "_Hulk" : "");      // the wide shirts of a Hulk and a Fat one lie open: their tunic has its collar lower, below a bare neck (tools/youth_neck.py)
        }
        private static readonly Color[] dyes = { new Color(.55f, .62f, .67f), new Color(.71f, .60f, .42f), new Color(.64f, .47f, .37f), new Color(.58f, .60f, .47f), new Color(.55f, .46f, .54f), new Color(.72f, .68f, .59f) };
        public static Color Dye(Pawn pawn) { return dyes[Mathf.Min((int)(H(pawn, 92, 1) * dyes.Length), dyes.Length - 1)]; }

        /// <summary>The key of the build among the picks: it is saved, copied, taken back and forgotten with the choices of the face.</summary>
        public const string BuildKey = "RM_build";
        public static bool HasBuild(string own, string build) { return ContentFinder<Texture2D>.Get(own + "_" + build + "_south", false) != null; }
        /// <summary>The build painted on this body (own: the path of its plain painting), or null when the people or the shape has none.</summary>
        public static string BuildOf(Pawn pawn, string own)
        {
            if (Young(pawn)) return null;
            RM_Pick p = null; pawn.TryGetComp<RM_FacePicks>()?.picks?.TryGetValue(BuildKey, out p);
            string b = RM_FaceMath.BuildOf(pawn.story.bodyType.defName, p?.option, RM_FaceMath.Hash01(Seed(pawn), 90121));
            return b != null && HasBuild(own, b) ? b : null;
        }
        /// <summary>The builds that a player may choose for this pawn: those of its shape that are painted for its people.</summary>
        public static List<string> Builds(Pawn pawn)
        {
            var list = new List<string>(); if (Young(pawn)) return list; string own = Plain(pawn); if (own == null) return list;
            float[] w = RM_FaceMath.BuildWeights(pawn.story.bodyType.defName); if (w == null) return list;
            for (int i = 0; i < w.Length; i++) if (w[i] > 0f && HasBuild(own, RM_FaceMath.AllBuilds[i])) list.Add(RM_FaceMath.AllBuilds[i]);
            return list;
        }
        /// <summary>The path of the plain painting of this pawn's body, or null when it shows none of ours.</summary>
        public static string Plain(Pawn pawn)
        {
            RM_FaceDef d = RM_FaceLookup.ByGene(pawn) ?? RM_FaceLookup.ByHead(pawn);
            return d?.bodySkin == null || pawn.story?.bodyType == null || !RM_FacesMod.S.enabled || !RM_FacesMod.S.paintedBodies ? null : "RM_Faces/Bodies/" + d.bodySkin + "/" + pawn.story.bodyType.defName;
        }
        /// <summary>For the window and for a check through the bridge: gives a pawn a build; false when its shape or its people has none such.</summary>
        public static bool SetBuild(Pawn pawn, string build)
        {
            RM_FacePicks c = pawn?.TryGetComp<RM_FacePicks>(); if (c == null || !Builds(pawn).Contains(build)) return false;
            if (c.picks == null) c.picks = new Dictionary<string, RM_Pick>();
            c.picks[BuildKey] = new RM_Pick { option = build }; Refresh(pawn); PortraitsCache.SetDirty(pawn); return true;
        }

        public const string HairKey = "RM_bodyhair";
        /// <summary>The bodies that grow hair as a human's does. All others have fur, scales, a shell or a bare hide of their own (outbox/body_hair.md).</summary>
        private static readonly HashSet<string> hairy = new HashSet<string> { "Human", "PantoranM", "DathomirianM", "DathomirianF", "ZabrakM", "ZabrakF", "Ugnaught" };
        private static readonly HashSet<string> hairShapes = new HashSet<string> { "Male", "Female", "Thin", "Hulk", "Fat" };
        /// <summary>Whether this pawn can have body hair of ours: grown, on a painted body of a people that has it.</summary>
        public static bool CanHair(Pawn pawn)
        {
            if (pawn?.story?.bodyType == null || Young(pawn) || Plain(pawn) == null || !hairShapes.Contains(pawn.story.bodyType.defName)) return false;
            RM_FaceDef d = RM_FaceLookup.ByGene(pawn) ?? RM_FaceLookup.ByHead(pawn);
            return d != null && !d.noBodyHair && hairy.Contains(d.bodySkin);
        }
        /// <summary>0 none to 3 heavy: the player's pick for this person, else by the person's own number and the slider of the settings.</summary>
        public static int HairOf(Pawn pawn)
        {
            if (!CanHair(pawn)) return 0;
            RM_Pick p = null; pawn.TryGetComp<RM_FacePicks>()?.picks?.TryGetValue(HairKey, out p);
            int at = p?.option == null ? -1 : Array.IndexOf(RM_FaceMath.AllHair, p.option); if (at >= 0) return at;
            return RM_FaceMath.HairOf(pawn.gender == Gender.Female, BuildOf(pawn, Plain(pawn)), pawn.ageTracker.AgeBiologicalYearsFloat, RM_FaceMath.Hash01(Seed(pawn), 90533), RM_FacesMod.S.bodyHair);
        }
        /// <summary>The picture of the hair, one layer for every build of a shape, or null.</summary>
        public static string HairPath(Pawn pawn)
        {
            int n = HairOf(pawn); if (n == 0) return null;
            string shape = pawn.story.bodyType.defName; if (shape == "Fat" && pawn.gender == Gender.Female) shape = "FatF";
            return "RM_Faces/BodyHair/" + shape + "_" + RM_FaceMath.AllHair[n];
        }
        public static bool SetHair(Pawn pawn, string level)
        {
            RM_FacePicks c = pawn?.TryGetComp<RM_FacePicks>(); if (c == null || !CanHair(pawn) || Array.IndexOf(RM_FaceMath.AllHair, level) < 0) return false;
            if (c.picks == null) c.picks = new Dictionary<string, RM_Pick>();
            c.picks[HairKey] = new RM_Pick { option = level }; Refresh(pawn); PortraitsCache.SetDirty(pawn); return true;
        }

        public static void Refresh(Pawn pawn) { pawn?.Drawer?.renderer?.SetAllGraphicsDirty(); }

        /// <summary>For a check through the bridge: which part each slot of a pawn holds.</summary>
        public static string Describe(Pawn pawn)
        {
            RM_FaceDef d = PartsDef(pawn);
            if (d == null) return pawn.LabelShort + ": no parts";
            var sb = new System.Text.StringBuilder(pawn.LabelShort + ": " + d.defName);
            foreach (RM_SlotLook l in All(pawn, d)) sb.Append(' ').Append(l.slot.key).Append('=').Append(l.option?.key ?? RM_Pick.None).Append('*').Append(l.scale.ToString("F2")).Append('#').Append(l.tint);
            return sb.ToString();
        }
    }

    /// <summary>The game's head node; on a head made of parts it draws the bare base.</summary>
    public class RM_PawnRenderNode_Head : PawnRenderNode_Head
    {
        public RM_PawnRenderNode_Head(Pawn pawn, PawnRenderNodeProperties props, PawnRenderTree tree) : base(pawn, props, tree) { }

        public override Graphic GraphicFor(Pawn pawn)
        {
            Graphic g = base.GraphicFor(pawn);
            if (g == null || pawn.Drawer.renderer.CurRotDrawMode == RotDrawMode.Dessicated) return g;
            RM_FaceDef d = RM_Looks.PartsDef(pawn);
            if (!RM_Looks.PartsOn(d)) return g;
            if (d == null) { d = RM_FaceLookup.ByGene(pawn); if (d?.basePath == null) d = null; }      // the Jawa wears one of the game's common heads; the black inside of his hood hangs on his gene
            if (d == null || g.path != pawn.story.headType.graphicPath) return g;
            int loss = d.cuts == null ? 0 : RM_Losses.Of(pawn, d);
            // Mimbanese and Ortolan have a full-colour head that the game draws untinted (CutoutComplex and a black mask): our grey one stood white on a red body (Dec 26 2026)
            Shader sh = d.basePath != null && g.Shader == ShaderDatabase.CutoutComplex ? ShaderUtility.GetSkinShader(pawn) : g.Shader;
            if (loss != 0) { Graphic hurt = RM_Losses.Head(d, loss, d.basePath ?? g.path, sh, g.drawSize, d.basePath != null ? RM_Looks.Skin(g.Color, pawn, d) : g.Color); if (hurt != null) return hurt; }
            if (d.basePath == null) return g;
            return GraphicDatabase.Get<Graphic_Multi>(d.basePath, sh, g.drawSize, RM_Looks.Skin(g.Color, pawn, d), g.ColorTwo) ?? g;
        }
    }

    /// <summary>The game's body node; under a head of ours it draws a body painted by the same hand.</summary>
    public class RM_PawnRenderNode_Body : PawnRenderNode_Body
    {
        public RM_PawnRenderNode_Body(Pawn pawn, PawnRenderNodeProperties props, PawnRenderTree tree) : base(pawn, props, tree) { }

        /// <summary>A mutant with a body of his own, the ghoul: never ours. The shambler keeps the body he had in life, so he is drawn as we draw the living (review 011: his tunic was skin, or his body was missing).</summary>
        private static bool Changed(Pawn pawn) => pawn.IsMutant && !pawn.mutant.Def.bodyTypeGraphicPaths.NullOrEmpty();

        /// <summary>Something is worn over the tunic: seen in the opening of a shirt a dyed one reads as a coloured chest, so there it is linen; alone it has its dye (review 015, FA15-4; every youth and child, not the broad one only: a slim Rakatan in a shirt had a purple chest, Dec 31 2026).</summary>
        private static bool Covered(Pawn pawn)
        {
            if (pawn.apparel != null) foreach (Apparel w in pawn.apparel.WornApparel) if (w.def.apparel?.bodyPartGroups?.Contains(BodyPartGroupDefOf.Torso) ?? false) return true;
            return false;
        }

        /// <summary>The painted body of ours that this pawn shows, or null.</summary>
        public static string Own(Pawn pawn, RM_FaceDef d)
        {
            if (pawn.story?.bodyType == null || !RM_FacesMod.S.enabled || !RM_FacesMod.S.paintedBodies || Changed(pawn)) return null;
            if (RM_Looks.Young(pawn)) return RM_Looks.YoungBody(pawn);
            if (d?.bodySkin == null) return null;
            string own = "RM_Faces/Bodies/" + d.bodySkin + "/" + pawn.story.bodyType.defName;
            string build = RM_Looks.BuildOf(pawn, own);
            if (build != null) return own + "_" + build;
            return ContentFinder<Texture2D>.Get(own + "_south", false) != null ? own : null;
        }

        /// <summary>The empty picture that the Vanilla Expanded Framework gives a body which a gene's skin takes the place of (furHidesBody).</summary>
        private const string HiddenBody = "UI/EmptyImage";

        public override Graphic GraphicFor(Pawn pawn)
        {
            Graphic g = base.GraphicFor(pawn);
            if (RM_Looks.Young(pawn) && !Changed(pawn) && pawn.story?.bodyType != null && RM_FacesMod.S.enabled && RM_FacesMod.S.paintedBodies && pawn.Drawer.renderer.CurRotDrawMode != RotDrawMode.Dessicated
                && (g == null || g.path == HiddenBody || g.path == pawn.story.bodyType.bodyNakedGraphicPath))
            {   // cloth takes its dye, never the skin's colour; a statue keeps its stone, a rotten body's cloth is dark
                bool stone = pawn.Drawer.renderer.StatueColor.HasValue && g != null; Color dye = Covered(pawn) ? new Color(.93f, .90f, .82f) : RM_Looks.Dye(pawn);
                if (pawn.IsMutant || pawn.Drawer.renderer.CurRotDrawMode == RotDrawMode.Rotting) dye = new Color(dye.r * .55f, dye.g * .55f, dye.b * .5f);
                Color neck = Color.white;      // the green of the mask: the neck above the collar has the skin of the head (review 014, FA14-2)
                if (!stone) { RM_FaceDef yd = RM_FaceLookup.ByGene(pawn) ?? RM_FaceLookup.ByHead(pawn); neck = ColorFor(pawn); if (yd != null) neck = RM_Looks.Skin(neck, pawn, yd); neck.a = 1f; }
                if (stone) return GraphicDatabase.Get<RM_StoneMulti>(RM_Looks.YoungBody(pawn), ShaderDatabase.Cutout, g.drawSize, g.Color);
                return GraphicDatabase.Get<Graphic_Multi>(RM_Looks.YoungBody(pawn), ShaderDatabase.CutoutComplex, g?.drawSize ?? Vector2.one, dye, neck);
            }
            bool hidden = g == null ? pawn.story?.furDef != null : g.path == HiddenBody;
            if (hidden && !Changed(pawn) && pawn.Drawer.renderer.CurRotDrawMode != RotDrawMode.Dessicated)
            {   // a gene whose skin takes the body's place (insect body: Geonosian, Aqualish, Kubaz): its flat skin is not laid over a body of ours, so ours must be drawn here, or there is none at all
                string own = Own(pawn, RM_FaceLookup.ByGene(pawn) ?? RM_FaceLookup.ByHead(pawn)); Shader sh = own == null ? null : ShaderFor(pawn);
                if (sh == null) return g;
                Color skin = ColorFor(pawn);
                return GraphicDatabase.Get<Graphic_Multi>(own, sh, Vector2.one, RM_FacesMod.S.raceParts ? RM_Looks.Skin(skin, pawn, RM_FaceLookup.ByGene(pawn) ?? RM_FaceLookup.ByHead(pawn)) : skin);
            }
            if (g == null || pawn.story?.bodyType == null || g.path != pawn.story.bodyType.bodyNakedGraphicPath) return g;   // a skeleton, a mutant or another mod's body stays
            RM_FaceDef d = RM_FaceLookup.ByGene(pawn) ?? RM_FaceLookup.ByHead(pawn);   // as Find: the Jawa wears a common head, which has a record of its own
            if (d == null || !RM_FacesMod.S.enabled) return g;
            string path = Own(pawn, d) ?? g.path;
            Color c = RM_FacesMod.S.raceParts ? RM_Looks.Skin(g.Color, pawn, d) : g.Color;
            if (path == g.path && c == g.Color) return g;
            return GraphicDatabase.Get<Graphic_Multi>(path, g.Shader, g.drawSize, c, g.ColorTwo) ?? g;
        }
    }

    /// <summary>The player changes each part of one head.</summary>
    public class RM_Dialog_FaceParts : Window
    {
        private readonly Pawn pawn;
        private readonly RM_FaceDef def;
        private readonly RM_FacePicks comp;
        private readonly Dictionary<string, RM_Pick> before = new Dictionary<string, RM_Pick>();
        private Rot4 rot = Rot4.South;
        private bool clothes;
        private Vector2 scroll;

        public override Vector2 InitialSize => new Vector2(820f, 640f);

        public RM_Dialog_FaceParts(Pawn pawn)
        {
            this.pawn = pawn; def = RM_Looks.PartsDef(pawn); comp = pawn.TryGetComp<RM_FacePicks>();
            oldBefore = comp?.old ?? -1; real = Current.ProgramState != ProgramState.Playing;
            foreach (RM_LossKey k in RM_Losses.All) if (Offered(k)) { shown.Add(k); if (RM_Losses.Real(k) && RM_Losses.Missing(pawn, k)) missingBefore.Add(k); }
            if (comp?.picks != null) foreach (var kv in comp.picks) before[kv.Key] = Copy(kv.Value);
            forcePause = true; absorbInputAroundWindow = true; closeOnClickedOutside = false; doCloseX = true;
        }

        private static RM_Pick Copy(RM_Pick p) { return new RM_Pick { option = p.option, scale = p.scale, dx = p.dx, dy = p.dy, tint = p.tint }; }

        public static bool Can(Pawn p) { return p != null && !p.Dead && RM_Looks.On && (RM_Looks.PartsDef(p) is RM_FaceDef d) && (!d.slots.NullOrEmpty() || d.LossBits != 0 || RM_Looks.Builds(p).Count > 1 || RM_Looks.CanHair(p)) && p.TryGetComp<RM_FacePicks>() != null; }

        private void Set(RM_SlotLook l, string option)
        {
            if (comp.picks == null) comp.picks = new Dictionary<string, RM_Pick>();
            comp.picks[l.slot.key] = new RM_Pick { option = option, scale = l.scale, dx = l.dx, dy = l.dy, tint = l.tint };
            // a tusk or horn picked for a head with old broken ones would not show, and the wound's row is out of sight below: the pick mends it
            int hidden = 0; var o = l.slot.options?.Find(x => x.key == option);
            if (o?.parts != null) foreach (RM_FacePart fp in o.parts) hidden |= fp.HideBits;
            foreach (RM_LossKey k in shown) if (!RM_Losses.Real(k) && (hidden & RM_Losses.Of(pawn, def) & (int)k) != 0) { RM_Losses.Set(pawn, def, k, false); PortraitsCache.SetDirty(pawn); }
            RM_Looks.Refresh(pawn);
        }

        public override void DoWindowContents(Rect inRect)
        {
            if (def == null || comp == null) { Close(); return; }
            Text.Font = GameFont.Medium;
            Widgets.Label(new Rect(inRect.x, inRect.y, inRect.width - 30f, 34f), "RM_Faces_PartsTitle".Translate(pawn.LabelShortCap));
            Text.Font = GameFont.Small;
            Rect left = new Rect(inRect.x, inRect.y + 42f, 270f, 330f);
            Widgets.DrawMenuSection(left);
            Rect pic = left.ContractedBy(6f);
            GUI.DrawTexture(pic, PortraitsCache.Get(pawn, pic.size, rot, new Vector3(0f, 0f, 0.18f), 1.7f, renderHeadgear: false, renderClothes: clothes));
            float y = left.yMax + 6f;
            if (Widgets.ButtonText(new Rect(left.x, y, 130f, 30f), "RM_Faces_PartsTurn".Translate())) rot = rot.Rotated(RotationDirection.Clockwise);
            Widgets.CheckboxLabeled(new Rect(left.x + 140f, y + 3f, 130f, 24f), "RM_Faces_PartsClothes".Translate(), ref clothes);
            y += 38f;
            if (Widgets.ButtonText(new Rect(left.x, y, 270f, 30f), "RM_Faces_PartsRandom".Translate())) Randomize();
            y += 34f;
            if (Widgets.ButtonText(new Rect(left.x, y, 270f, 30f), "RM_Faces_PartsBorn".Translate())) { comp.picks = null; RM_Looks.Refresh(pawn); }

            Rect right = new Rect(left.xMax + 14f, left.y, inRect.xMax - left.xMax - 14f, inRect.height - 42f - 44f);
            Rect view = new Rect(0f, 0f, right.width - 18f, (def.slots?.Count ?? 0) * 96f + LossHeight + BuildHeight + HairHeight);
            Widgets.BeginScrollView(right, ref scroll, view);
            int rows = def.slots?.Count ?? 0;
            BuildRow(new Rect(0f, 0f, view.width, BuildHeight)); HairRow(new Rect(0f, BuildHeight, view.width, HairHeight));
            for (int i = 0; i < rows; i++) Row(new Rect(0f, BuildHeight + HairHeight + i * 96f, view.width, 90f), RM_Looks.Look(pawn, def, i));
            Wounds(new Rect(0f, BuildHeight + HairHeight + rows * 96f, view.width, LossHeight));
            Widgets.EndScrollView();

            Rect foot = new Rect(inRect.x, inRect.yMax - 36f, inRect.width, 36f);
            if (Widgets.ButtonText(new Rect(foot.x, foot.y, 140f, 34f), "CancelButton".Translate())) { Restore(); Close(); }
            if (Widgets.ButtonText(new Rect(foot.xMax - 140f, foot.y, 140f, 34f), "AcceptButton".Translate())) Close();
        }

        private List<string> builds; private BodyTypeDef buildsOf;      // asked again only when the shape changes
        private List<string> Builds { get { if (builds == null || buildsOf != pawn.story?.bodyType) { builds = RM_Looks.Builds(pawn); buildsOf = pawn.story?.bodyType; } return builds; } }
        private float BuildHeight => Builds.Count < 2 ? 0f : 44f;

        /// <summary>The build of the body: the shape stays, the muscle and fat painted on it change. The picture turns bare so that it can be seen.</summary>
        private void BuildRow(Rect r)
        {
            if (Builds.Count < 2) return;
            Widgets.DrawLightHighlight(new Rect(r.x, r.y, r.width, 38f));
            Rect a = new Rect(r.x + 8f, r.y + 5f, r.width - 16f, 28f), mid = new Rect(a.x + 150f, a.y, a.width - 190f, 28f);
            Widgets.Label(new Rect(a.x, a.y + 3f, 110f, 24f), "RM_Faces_Build".Translate());
            string now = RM_Looks.BuildOf(pawn, RM_Looks.Plain(pawn)); int at = Builds.IndexOf(now), n = Builds.Count;
            if (Widgets.ButtonText(new Rect(a.x + 114f, a.y, 32f, 28f), "<")) SetBuild(Builds[((at < 0 ? 0 : at) - 1 + n) % n]);
            if (Widgets.ButtonText(new Rect(mid.xMax + 4f, a.y, 32f, 28f), ">")) SetBuild(Builds[(at + 1) % n]);
            if (Widgets.ButtonText(mid, now == null ? "" : (string)("RM_Faces_Build_" + now).Translate()))
            {
                var menu = new List<FloatMenuOption>();
                foreach (string b in Builds) { string bb = b; menu.Add(new FloatMenuOption(("RM_Faces_Build_" + b).Translate(), () => SetBuild(bb))); }
                Find.WindowStack.Add(new FloatMenu(menu));
            }
            TooltipHandler.TipRegion(r, "RM_Faces_Build_Tip".Translate());
        }
        private float HairHeight => RM_Looks.CanHair(pawn) ? 44f : 0f;
        /// <summary>Body hair, none to heavy: the picture turns bare so that it can be seen.</summary>
        private void HairRow(Rect r)
        {
            if (r.height <= 0f) return;
            Widgets.DrawLightHighlight(new Rect(r.x, r.y, r.width, 38f));
            Rect a = new Rect(r.x + 8f, r.y + 5f, r.width - 16f, 28f), mid = new Rect(a.x + 150f, a.y, a.width - 190f, 28f);
            Widgets.Label(new Rect(a.x, a.y + 3f, 110f, 24f), "RM_Faces_Hair".Translate());
            string[] all = RM_FaceMath.AllHair; int at = RM_Looks.HairOf(pawn), n = all.Length;
            if (Widgets.ButtonText(new Rect(a.x + 114f, a.y, 32f, 28f), "<")) SetHair(all[(at - 1 + n) % n]);
            if (Widgets.ButtonText(new Rect(mid.xMax + 4f, a.y, 32f, 28f), ">")) SetHair(all[(at + 1) % n]);
            if (Widgets.ButtonText(mid, ("RM_Faces_Hair_" + all[at]).Translate()))
            {
                var menu = new List<FloatMenuOption>();
                foreach (string b in all) { string bb = b; menu.Add(new FloatMenuOption(("RM_Faces_Hair_" + b).Translate(), () => SetHair(bb))); }
                Find.WindowStack.Add(new FloatMenu(menu));
            }
            TooltipHandler.TipRegion(r, "RM_Faces_Hair_Tip".Translate());
        }
        private void SetHair(string b) { if (RM_Looks.SetHair(pawn, b)) clothes = false; }
        private void SetBuild(string b) { if (RM_Looks.SetBuild(pawn, b)) clothes = false; }

        private readonly List<RM_LossKey> shown = new List<RM_LossKey>(), missingBefore = new List<RM_LossKey>();
        private readonly int oldBefore; private readonly bool real;      // real: before the game begins a lost ear is chosen too, and it is lost in the health tab
        private float LossHeight => shown.Count == 0 ? 0f : 34f + 28f * ((shown.Count + 1) / 2) + 6f;
        private bool Offered(RM_LossKey k) { return (def.LossBits & (int)k) != 0 && (!RM_Losses.Real(k) || real && RM_Losses.HasPart(pawn, k)); }

        /// <summary>The old wounds: what this head has a picture for.</summary>
        private void Wounds(Rect r)
        {
            if (shown.Count == 0) return;
            Widgets.Label(new Rect(r.x + 8f, r.y + 6f, r.width - 16f, 26f), "RM_Faces_OldWounds".Translate());
            int now = RM_Losses.Of(pawn, def);
            for (int i = 0; i < shown.Count; i++)
            {
                RM_LossKey k = shown[i]; bool on = (now & (int)k) != 0, was = on;
                Rect c = new Rect(r.x + 8f + i % 2 * (r.width / 2f), r.y + 34f + i / 2 * 28f, r.width / 2f - 24f, 26f);
                Widgets.CheckboxLabeled(c, ("RM_Faces_Lost_" + k).Translate(), ref on);
                if (RM_Losses.Real(k)) TooltipHandler.TipRegion(c, "RM_Faces_LostReal".Translate());
                if (on == was) continue;
                RM_Losses.Set(pawn, def, k, on); RM_Looks.Refresh(pawn); PortraitsCache.SetDirty(pawn);
            }
        }

        private void Restore()
        {
            comp.old = oldBefore;
            foreach (RM_LossKey k in shown) if (RM_Losses.Real(k)) RM_Losses.Set(pawn, def, k, missingBefore.Contains(k));
            comp.picks = before.Count == 0 ? null : new Dictionary<string, RM_Pick>(before);
            RM_Looks.Refresh(pawn);
        }

        public override void OnCancelKeyPressed() { Restore(); base.OnCancelKeyPressed(); }

        private void Row(Rect r, RM_SlotLook l)
        {
            RM_FaceSlot s = l.slot;
            Widgets.DrawLightHighlight(r);
            Rect a = new Rect(r.x + 8f, r.y + 5f, r.width - 16f, 28f);
            Widgets.Label(new Rect(a.x, a.y + 3f, 110f, 24f), s.label.CapitalizeFirst());
            int n = s.options.Count + (s.mayBeNone ? 1 : 0);
            int at = l.option == null ? s.options.Count : s.options.IndexOf(l.option);
            string name = l.option == null ? (string)"RM_Faces_PartsNone".Translate() : l.option.label.CapitalizeFirst();
            Rect mid = new Rect(a.x + 150f, a.y, a.width - 190f, 28f);
            if (Widgets.ButtonText(new Rect(a.x + 114f, a.y, 32f, 28f), "<")) Step(l, at - 1, n);
            if (Widgets.ButtonText(new Rect(mid.xMax + 4f, a.y, 32f, 28f), ">")) Step(l, at + 1, n);
            if (Widgets.ButtonText(mid, name))
            {
                var menu = new List<FloatMenuOption>();
                foreach (RM_FaceOption o in s.options) { RM_FaceOption oo = o; menu.Add(new FloatMenuOption(o.label.CapitalizeFirst(), () => Set(l, oo.key))); }
                if (s.mayBeNone) menu.Add(new FloatMenuOption("RM_Faces_PartsNone".Translate(), () => Set(l, RM_Pick.None)));
                Find.WindowStack.Add(new FloatMenu(menu));
            }
            if (l.option == null) return;
            string key = l.option.key;
            float size = Widgets.HorizontalSlider(new Rect(a.x, r.y + 42f, a.width * 0.48f, 34f), l.scale, 0.75f, 1.25f, true, "RM_Faces_PartsSize".Translate(l.scale.ToStringPercent()));
            float high = Widgets.HorizontalSlider(new Rect(a.x + a.width * 0.52f, r.y + 42f, a.width * 0.48f, 34f), -l.dy, -0.02f, 0.02f, true, "RM_Faces_PartsHeight".Translate());
            if (Mathf.Abs(size - l.scale) > 0.004f || Mathf.Abs(high + l.dy) > 0.0004f) { l.scale = size; l.dy = -high; Set(l, key); }
            if (s.tints.NullOrEmpty()) return;
            for (int i = 0; i < s.tints.Count; i++)
            {
                Rect c = new Rect(a.x + i * 24f, r.yMax - 14f, 20f, 12f);
                Widgets.DrawBoxSolid(c, s.tints[i]);
                if (i == l.tint) Widgets.DrawBox(c.ExpandedBy(2f));
                if (Widgets.ButtonInvisible(c)) { l.tint = i; Set(l, key); }
            }
        }

        private void Step(RM_SlotLook l, int to, int n)
        {
            if (n < 1) return;
            to = (to % n + n) % n;
            Set(l, to >= l.slot.options.Count ? RM_Pick.None : l.slot.options[to].key);
        }

        internal void Randomize()
        {
            if (RM_Looks.CanHair(pawn)) RM_Looks.SetHair(pawn, RM_FaceMath.AllHair[RM_FaceMath.HairOf(pawn.gender == Gender.Female, null, pawn.ageTracker.AgeBiologicalYearsFloat, Rand.Value, RM_FacesMod.S.bodyHair)]);
            if (Builds.Count > 1) RM_Looks.SetBuild(pawn, RM_FaceMath.BuildOf(pawn.story.bodyType.defName, null, Rand.Value));
            if (def.slots == null) return;
            for (int i = 0; i < def.slots.Count; i++)
            {
                RM_FaceSlot s = def.slots[i];
                var l = new RM_SlotLook { slot = s, scale = 1f + Rand.Range(-s.vary, s.vary), dx = Rand.Range(-s.shift.x, s.shift.x), dy = Rand.Range(-s.shift.y, s.shift.y), tint = s.tints.NullOrEmpty() ? 0 : Rand.Range(0, s.tints.Count) };
                bool none = s.options.NullOrEmpty() || s.mayBeNone && Rand.Chance(s.noneChance);
                Set(l, none ? RM_Pick.None : s.options.RandomElementByWeight(o => o.weight).key);
            }
        }
    }

    /// <summary>The doors to the window: the page of the starting colonists, the styling station, and Character Editor when it is loaded.</summary>
    /// <summary>What a statue remembers of its model: the number his parts come from and the player's own choices. Kept in the game's own
    /// store for mods (CompStatue), so the stone has the same face after every load (review 003, FA3-4).</summary>
    public class RM_StatueFace : IExposable
    {
        public int seed, style = -1; public Dictionary<string, RM_Pick> picks;
        public void ExposeData()
        {
            Scribe_Values.Look(ref seed, "seed", 0); Scribe_Values.Look(ref style, "style", -1);
            if (Scribe.mode != LoadSaveMode.Saving || !picks.NullOrEmpty()) Scribe_Collections.Look(ref picks, "picks", LookMode.Value, LookMode.Deep);
        }
    }

    [StaticConstructorOnStartup]
    public static class RM_PartsDoors
    {
        public static int doors;
        private static System.Reflection.MethodInfo editorApi, editorPawn;

        static RM_PartsDoors()
        {
            var h = new Harmony("mandrake.rm.faces");
            Try(h, AccessTools.Method(typeof(StartingPawnUtility), "DrawPortraitArea"), nameof(Starting));
            Try(h, AccessTools.Method(typeof(PawnRenderNode_Hair), nameof(PawnRenderNode_Hair.GraphicFor)), nameof(Stubble));
            Try(h, AccessTools.Method(typeof(PawnRenderNode_Beard), nameof(PawnRenderNode_Beard.GraphicFor)), nameof(Beard));
            Try(h, AccessTools.Method(typeof(PawnStyleItemChooser), nameof(PawnStyleItemChooser.RandomBeardFor)), nameof(OnlyWhiskers));
            Try(h, AccessTools.DeclaredMethod(typeof(PawnRenderNode_Tattoo_Head), "GraphicFor"), nameof(Tattoo));
            Try(h, AccessTools.DeclaredMethod(typeof(PawnRenderNode), "GraphicFor"), nameof(ChestFur));
            Try(h, AccessTools.DeclaredMethod(typeof(PawnRenderNode_Tattoo_Body), "GraphicFor"), nameof(Tattoo));
            Try(h, AccessTools.DeclaredMethod(typeof(PawnRenderNodeWorker_Swaddle), "CanDrawNow"), nameof(Swaddle));
            Try(h, AccessTools.Method(typeof(Dialog_StylingStation), "DrawPawn"), nameof(Styling));
            Try(h, AccessTools.Method(typeof(PawnDrawUtility), nameof(PawnDrawUtility.CalcAnchorData)), nameof(EyeAnchor));
            Try(h, AccessTools.DeclaredMethod(typeof(Pawn_AgeTracker), "BirthdayBiological"), nameof(Eighteen));
            if (!ModsConfig.IsActive("mandrake.rsw.jawarules")) Try(h, AccessTools.Method(typeof(ApparelGraphicRecordGetter), nameof(ApparelGraphicRecordGetter.TryGetGraphicApparel)), nameof(JawaWear));
            RM_Losses.Patch(h);
            RM_HoodActSubWorker.Patch(h);
            h.Patch(AccessTools.Method(typeof(TickManager), nameof(TickManager.DoSingleTick)), postfix: new HarmonyMethod(typeof(RM_FaceBrain), nameof(RM_FaceBrain.TurnAll)));
            Around(h, AccessTools.Method(typeof(PawnRenderNodeWorker_HediffEye), "OffsetFor"));
            Around(h, AccessTools.Method(typeof(PawnWoundDrawer), "WriteCache"));
            if (ModsConfig.AnomalyActive) Try(h, AccessTools.Method(typeof(GameComponent_PawnDuplicator), "Duplicate"), nameof(Double));
            Try(h, AccessTools.Method(typeof(CompStatue), "CreateSnapshotOfPawn_HookForMods"), nameof(Model));
            Try(h, AccessTools.Method(typeof(CompStatue), "InitFakePawn_HookForMods"), nameof(Stone));
            Type ce = AccessTools.TypeByName("CharacterEditor.CEditor");
            if (ce == null) return;
            editorApi = AccessTools.PropertyGetter(ce, "API"); editorPawn = AccessTools.PropertyGetter(ce, "Pawn");
            Type ui = AccessTools.Inner(ce, "EditorUI");
            if (ui != null && editorApi != null && editorPawn != null) Try(h, AccessTools.DeclaredMethod(ui, "DoWindowContents"), nameof(Editor));
        }

        /// <summary>A gene that allows one kind of beard only (the Ugnaught's sideburns) leaves its man clean-shaven, because no culture gives that kind a chance: he gets our whiskers.</summary>
        public static void OnlyWhiskers(Pawn pawn, ref BeardDef __result)
        {
            if (__result != null && __result != BeardDefOf.NoBeard || pawn?.genes == null || pawn.style == null || !pawn.style.CanWantBeard) return;
            BeardDef sides = DefDatabase<BeardDef>.GetNamedSilentFail("RM_Beard_Sides"); if (sides == null) return;
            bool asked = false;
            foreach (Gene g in pawn.genes.GenesListForReading) if (g.Active && g.def.beardTagFilter != null && g.def.beardTagFilter.whitelist) { asked = true; break; }
            if (asked && pawn.genes.StyleItemAllowed(sides)) __result = sides;
        }

        /// <summary>The Armoury's Jawa robe and hood are cut for a man. On a Jawa ours take their place, cut for his small body and the black inside his hood; everybody else keeps the Armoury's
        /// (ours once lay at the Armoury's own path and dressed all people; letter of Dec 30 2026). With JawaRules this is not asked for: it draws a Jawa's clothes itself.</summary>
        public static void JawaWear(Apparel apparel, ref ApparelGraphicRecord rec, bool __result)
        {
            const string from = "SWApparel/Robes/jawa/", to = "RM_Faces/People/Jawa/Worn/";
            Graphic g = __result ? rec.graphic : null; if (g?.path == null || !g.path.StartsWith(from) || !RM_FacesMod.S.enabled || RM_FaceLookup.ByGene(apparel.Wearer) == null) return;
            string own = to + g.path.Substring(from.Length);
            if (ContentFinder<Texture2D>.Get(own + "_south", false) != null) rec = new ApparelGraphicRecord(GraphicDatabase.Get<Graphic_Multi>(own, g.Shader, g.drawSize, g.Color), apparel);
        }

        /// <summary>The game wraps a baby in its own black-lined cloth; our baby's body is a wrap already, so the game's is left out where ours is drawn (seen Dec 27 2026).</summary>
        public static void Swaddle(PawnDrawParms parms, ref bool __result)
        {
            Pawn p = parms.pawn; if (__result && p != null && !p.IsMutant && RM_Looks.Young(p) && RM_PawnRenderNode_Body.Own(p, null) != null) __result = false;
        }

        /// <summary>At 18 our dressed body gives way to the grown one. The game draws a person anew only when his stage of life changes, and somebody who grew fast has had that change already: the Ewok and the Chadra-Fan stayed in the tunic (review 011, FA11-6).</summary>
        public static void Eighteen(Pawn ___pawn, int birthdayAge)
        {
            if (birthdayAge == 18 && ___pawn?.story != null && ___pawn.RaceProps.Humanlike) ___pawn.Drawer?.renderer?.SetAllGraphicsDirty();
        }

        private static void Try(Harmony h, System.Reflection.MethodInfo m, string post)
        {
            if (m == null) { Log.Warning("[Living faces] no place for the face parts button (" + post + ")."); return; }
            try { h.Patch(m, postfix: new HarmonyMethod(typeof(RM_PartsDoors), post)); doors++; }
            catch (Exception e) { Log.Warning("[Living faces] the face parts button (" + post + ") could not be added: " + e.Message); }
        }

        /// <summary>The game's shaved hair is drawn for its own skull and sits on a painted head like a cap: there our stubble shows, one picture for each head. The skin shines through its colour: plain white stubble on a dark skull was a swimming cap.</summary>
        public static void Stubble(Pawn pawn, ref Graphic __result)
        {
            if (__result == null || pawn.story?.hairDef == null || !RM_FacesMod.S.enabled) return;
            RM_FringeSubWorker.Measure(pawn, __result);
            RM_FaceDef d = RM_FaceLookup.ByHead(pawn);
            if (d == null || !d.paintedEyes) return;
            if (d.ownMane) { __result = null; return; }
            if (pawn.story.hairDef.defName != "Shaved")
            {
                string like = RM_Hairs.Like(pawn, d);
                if (like != null) __result = GraphicDatabase.Get<Graphic_Multi>(like, __result.Shader, __result.drawSize, __result.Color) ?? __result;
                return;
            }
            // the painted head's own folder names the stubble; a race's head path has no /People/ in it, and came back here as the whole head in the colour of the hair (Dec 26 2026)
            string[] q = (d.basePath ?? pawn.story.headType.graphicPath).Split('/'); int i = Array.IndexOf(q, "People");
            string own = i >= 0 && i + 1 < q.Length ? "RM_Faces/Stubble/" + q[i + 1] : null;
            __result = own == null || ContentFinder<Texture2D>.Get(own + "_south", false) == null ? null : GraphicDatabase.Get<Graphic_Multi>(own, ShaderDatabase.Transparent, __result.drawSize, Color.Lerp(__result.Color, pawn.story.SkinColor * 0.6f, 0.4f)) ?? __result;
        }

        /// <summary>The game's beards have a thick black line: on a painted face the nearest of our painted beards.</summary>
        public static void Beard(Pawn pawn, ref Graphic __result)
        {
            if (__result == null || !RM_FacesMod.S.enabled) return;
            RM_FaceDef d = RM_FaceLookup.ByHead(pawn);
            if (RM_Beards.TooYoung(pawn, d)) { __result = null; return; }
            string like = RM_Beards.Like(pawn, d);
            if (like != null) __result = GraphicDatabase.Get<Graphic_Multi>(like, __result.Shader, __result.drawSize, __result.Color) ?? __result;
        }

        private static readonly System.Collections.Concurrent.ConcurrentDictionary<string, string> swaps = new System.Collections.Concurrent.ConcurrentDictionary<string, string>();

        /// <summary>What a gene hangs on a painted body (a tail, wings, side whiskers) and has a picture of ours in RM_Faces/Swap: ours, without the black line.</summary>
        private static void Swap(Pawn pawn, ref Graphic g)
        {
            if (g?.path == null || pawn?.story == null || !RM_FacesMod.S.enabled) return;
            string own = swaps.GetOrAdd(g.path, x => { string o = "RM_Faces/Swap/" + x.Replace('/', '_'); return ContentFinder<Texture2D>.Get(o + "_east", false) != null ? o : ""; });
            if (own.Length == 0) return;
            RM_FaceDef d = RM_FaceLookup.ByGene(pawn) ?? RM_FaceLookup.ByHead(pawn);
            if (d == null || RM_PawnRenderNode_Body.Own(pawn, d) == null) return;
            g = GraphicDatabase.Get<Graphic_Multi>(own, ShaderDatabase.Cutout, g.drawSize, g.Color);      // not Transparent: the shadows of the ground lay over it
        }

        /// <summary>The chest fur of a gene (Outland) is an outlined tuft in the hair's colour: on a painted chest it was a white or black splat. A man of ours shows soft hair there, a woman none.</summary>
        public static void ChestFur(PawnRenderNode __instance, Pawn pawn, ref Graphic __result)
        {
            Swap(pawn, ref __result);
            if (__result != null && __instance.gene?.def.defName == "RSW_BodyAttachment_falleen" && pawn?.story != null && RM_FacesMod.S.enabled)
            {   // a chain of plates cut for the game's broad back: behind our narrower one it hung in the air (people18). The painted head has the ridge.
                RM_FaceDef f = RM_FaceLookup.ByGene(pawn) ?? RM_FaceLookup.ByHead(pawn);
                if (f != null && RM_PawnRenderNode_Body.Own(pawn, f) != null) { __result = null; return; }
            }
            if (__result == null || __instance.gene?.def.defName != "Outland_Chest_Fur" || pawn?.story == null || !RM_FacesMod.S.enabled) return;
            RM_FaceDef d = RM_FaceLookup.ByGene(pawn) ?? RM_FaceLookup.ByHead(pawn);
            if (d == null || RM_PawnRenderNode_Body.Own(pawn, d) == null) return;
            __result = pawn.gender == Gender.Female ? null : GraphicDatabase.Get<Graphic_Multi>("RM_Faces/Marks/chestfur", ShaderDatabase.Transparent, __result.drawSize, Color.Lerp(__result.Color, pawn.story.SkinColor * 0.45f, 0.65f));      // mostly the skin in shadow: a gene's magenta hair was a wine stain on an orange chest
        }

        /// <summary>The game's tattoos are drawn for its own flat heads and bodies: on a painted one they are black smears, so none shows (question 11).</summary>
        public static void Tattoo(PawnRenderNode __instance, Pawn pawn, ref Graphic __result)
        {
            if (__result == null || pawn?.story == null || !RM_FacesMod.S.enabled) return;
            RM_FaceDef d = RM_FaceLookup.ByGene(pawn) ?? RM_FaceLookup.ByHead(pawn);
            if (d != null && (__instance is PawnRenderNode_Tattoo_Head ? d.paintedEyes : RM_PawnRenderNode_Body.Own(pawn, d) != null)) __result = null;
        }

        private static Dictionary<string, RM_Pick> Copy(Dictionary<string, RM_Pick> from)
        {
            if (from.NullOrEmpty()) return null;
            var to = new Dictionary<string, RM_Pick>();
            foreach (KeyValuePair<string, RM_Pick> kv in from) to[kv.Key] = new RM_Pick { option = kv.Value.option, scale = kv.Value.scale, dx = kv.Value.dx, dy = kv.Value.dy, tint = kv.Value.tint };
            return to;
        }

        private const string Key = "RM_Faces";
        private static void Model(Pawn p, Dictionary<string, object> dictToStoreDataIn)
        {
            if (p == null || dictToStoreDataIn == null || !p.RaceProps.Humanlike) return;
            RM_FacePicks a = p.TryGetComp<RM_FacePicks>();
            dictToStoreDataIn[Key] = new RM_StatueFace { seed = RM_Looks.Seed(p), style = a?.style ?? -1, picks = Copy(a?.picks) };
        }
        /// <summary>The game makes a new stand-in at each load. A statue older than this version has no model kept: it takes its own number, and changes no more.</summary>
        private static void Stone(CompStatue __instance, Pawn fakePawn, Dictionary<string, object> additionalSavedPawnDataForMods)
        {
            RM_FacePicks b = fakePawn?.TryGetComp<RM_FacePicks>(); if (b == null) return;
            object o = null; additionalSavedPawnDataForMods?.TryGetValue(Key, out o);
            if (o is RM_StatueFace f) { b.seed = f.seed; b.style = f.style; b.picks = Copy(f.picks); }
            else b.seed = __instance.parent.thingIDNumber;
        }

        /// <summary>A double keeps what the player chose for the first one.</summary>
        private static void Double(Pawn pawn, Pawn __result)
        {
            RM_FacePicks a = pawn?.TryGetComp<RM_FacePicks>(), b = __result?.TryGetComp<RM_FacePicks>();
            if (a?.picks == null || b == null) return;
            b.picks = Copy(a.picks);
            RM_Looks.Refresh(__result);
        }

        /// <summary>What the headgear of the drawing that runs now does to eye stalks (RM_FacePartWorker.EyesUnder). Drawing runs on several threads.</summary>
        [System.ThreadStatic] private static int under;
        private static void Around(Harmony h, System.Reflection.MethodInfo m)
        {
            if (m == null) { Log.Warning("[Faces] an eye drawer of the game was not found: a lost eye may lie beside a helmet"); return; }
            h.Patch(m, prefix: new HarmonyMethod(typeof(RM_PartsDoors), nameof(UnderSet)), finalizer: new HarmonyMethod(typeof(RM_PartsDoors), nameof(UnderClear)));
        }
        private static void UnderSet(PawnDrawParms parms) { under = RM_FacePartWorker.EyesUnder(parms); }
        private static void UnderClear() { under = 0; }

        /// <summary>A wound, a patch or a bionic at an eye lies on the eye this head has, not at the place of the flat head's.</summary>
        private static void EyeAnchor(Pawn pawn, BodyTypeDef.WoundAnchor anchor, Rot4 pawnRot, ref Vector3 anchorOffset)
        {
            bool right = anchor.tag == "RightEye";
            if (!right && anchor.tag != "LeftEye" || !RM_FacesMod.S.enabled || pawnRot == Rot4.North || pawn.DevelopmentalStage.Baby()) return;
            // a child's head is smaller: the eye lies nearer to its middle (it lay on the cheek, review 007's lead). 0.25 and the Jawa's own numbers undo the offsets that the eye nodes bring along
            float k = pawn.DevelopmentalStage.Adult() ? 1f : HumanlikeMeshPoolUtility.HumanlikeHeadWidthForPawn(pawn) / 1.5f;
            RM_FaceDef g = RM_FaceLookup.ByGene(pawn);
            if (g?.basePath != null)
            {   // the Jawa: its common head is hidden, and a narrow one put the light 0.05 further back, under the hood's cloth. The hood was measured with the wide head's place
                float e = 0.037f * k + 0.058f, q = 0.126f * k + 0.024f;
                anchorOffset = pawnRot == Rot4.South ? new Vector3(right ? -e : e, anchorOffset.y, 0.038f * k + 0.142f) : new Vector3(pawnRot == Rot4.West ? -q : q, anchorOffset.y, 0.004f * k + 0.156f);
                return;
            }
            RM_FaceDef d = RM_FaceLookup.ByHead(pawn);
            if (d == null || d.keepGeneEyes) return;
            List<RM_FacePart> parts = d.parts;
            if (RM_Looks.PartsOn(d) && d.slots != null)
                for (int i = 0; i < d.slots.Count; i++)
                    if (d.slots[i].key == "eyes") { RM_FaceOption o = RM_Looks.Look(pawn, d, i).option; if (o != null) parts = o.parts; break; }
            if (parts == null) return;
            bool side = pawnRot != Rot4.South, folded = false;
            if (under != 0) foreach (RM_FacePart p in parts) if (p.limb == RM_Limb.Stalk && (p.kind == RM_PartKind.EyeLeft || p.kind == RM_PartKind.EyeRight)) { folded = true; break; }
            if (folded && under == 1) { anchorOffset = new Vector3(0f, -0.3f, 0f); return; }      // bound eyes: behind the head. The ring is taller than the cloth: moved, it peeked out below it (0.1.11) or above it (0.1.12)
            foreach (RM_FacePart p in parts)
            {
                if (p.visor != folded) continue;   // stalks folded in under a mask or helmet: the visor eye's place (review 006 FA6-1)
                if (p.kind != RM_PartKind.EyeLeft && p.kind != RM_PartKind.EyeRight || !side && (p.kind == RM_PartKind.EyeRight) != right) continue;
                Vector2 at = p.Pos(side ? 1 : 0); if (at.x < 0f) continue;
                float x = ((at.x - 0.5f) * 1.662f - (side ? 0.058f : 0f)) * k, z = 0.25f + (0.5f - at.y) * 1.662f * k;   // measured with gene eyes by the art run
                anchorOffset = new Vector3(pawnRot == Rot4.West ? -x : x, anchorOffset.y, z);
                return;
            }
        }

        private static void Button(Rect r, Pawn p)
        {
            if (!RM_Dialog_FaceParts.Can(p)) return;
            Text.Font = GameFont.Small;
            if (Widgets.ButtonText(r, "RM_Faces_PartsButton".Translate())) Find.WindowStack.Add(new RM_Dialog_FaceParts(p));
        }

        private static void Starting(Rect rect, int pawnIndex)
        {
            List<Pawn> all = Find.GameInitData?.startingAndOptionalPawns;
            if (all == null || pawnIndex < 0 || pawnIndex >= all.Count) return;
            Rect r = rect.ContractedBy(17f);
            Button(new Rect(r.center.x + 50f, r.yMin + 8f, 120f, 26f), all[pawnIndex]);     // beside the portrait: below it lie the skills
        }

        private static void Styling(Rect rect, Pawn ___pawn) { Button(new Rect(rect.x, rect.yMin, 120f, 26f), ___pawn); }

        private static void Editor(Rect inRect)
        {
            try
            {
                object api = editorApi.Invoke(null, null);
                if (api != null) Button(new Rect(inRect.x + 4f, inRect.yMax - 28f, 120f, 26f), editorPawn.Invoke(api, null) as Pawn);
            }
            catch (Exception e) { Log.ErrorOnce("[Living faces] the button in Character Editor failed: " + e, 77120777); }
        }
    }

    /// <summary>The game's and other mods' hair has a thick black outline, which stood like a helmet on a painted head (Dec 26 2026). On such a head the nearest of our own styles is drawn; the hair the pawn has stays as it is.</summary>
    public static class RM_Hairs
    {
        private static readonly Dictionary<string, string> seen = new Dictionary<string, string>();
        private static readonly string[][] words =
        {
            new[] { "Mohawk", "mohawk", "spike", "punk" }, new[] { "Braid", "braid", "plait" }, new[] { "Bun", "bun", "updo" }, new[] { "Topknot", "topknot", "knot", "samurai" }, new[] { "Tail", "tail", "pony" },
            new[] { "Rows", "row" }, new[] { "Twists", "dread", "lock", "twist" }, new[] { "Cloud", "afro", "cloud", "puff" }, new[] { "Curls", "curl", "wav" }, new[] { "Long", "long", "flow", "princess", "elder" },
            new[] { "Crop", "short", "crop", "crew", "buzz", "flat", "mop" }, new[] { "Shag", "shag", "mess", "wild" }
        };
        private static readonly string[] man = { "Crop", "Tousled", "Curls", "Shag", "Tousled", "Tail" }, woman = { "Long", "Tail", "Tousled", "Braid", "Curls", "Bun", "Cloud" };

        /// <summary>The picture of ours for this pawn's hair, or null when his hair is ours already or his head is not painted.</summary>
        public static string Like(Pawn pawn, RM_FaceDef d)
        {
            HairDef h = pawn.story?.hairDef;
            if (d == null || !d.paintedEyes || !RM_FacesMod.S.enabled || !RM_FacesMod.S.paintedBodies || h == null || h.noGraphic || h.texPath.NullOrEmpty() || h.texPath.StartsWith(RM_PawnRenderNode_HatHair.From)) return null;
            bool f = pawn.gender == Gender.Female; string key = (f ? "f" : "m") + h.defName;
            lock (seen)
            {
                if (seen.TryGetValue(key, out string v)) return v;
                string n = (h.defName + " " + h.label).ToLowerInvariant(), pick = null;
                foreach (string[] w in words) { for (int i = 1; i < w.Length && pick == null; i++) if (n.Contains(w[i])) pick = w[0]; if (pick != null) break; }
                if (pick == null) { string[] l = f ? woman : man; pick = l[(GenText.StableStringHash(h.defName) & 0x7fffffff) % l.Length]; }
                v = RM_PawnRenderNode_HatHair.From + pick; if (ContentFinder<Texture2D>.Get(v + "_south", false) == null) v = null;
                return seen[key] = v;
            }
        }
    }

    /// <summary>A beard of the game or another mod on a painted head: which of ours stands for it. RM_Faces/Beards/STYLE, or .../HEAD/STYLE where a head has its own fit (tools/beard_styles.py).</summary>
    public static class RM_Beards
    {
        public const string From = "RM_Faces/Beards/";
        private static readonly Dictionary<string, string> seen = new Dictionary<string, string>();
        private static readonly string[][] words =
        {
            new[] { "Sides", "chops", "whisker", "sideburn", "mutton" }, new[] { "Goatee", "goatee", "anchor", "circle", "french", "imperial", "classy", "dyke" }, new[] { "Curtain", "curtain", "lincoln", "dutch", "chinstrap" },
            new[] { "Moustache", "moustache", "mustache", "stache", "machete", "walrus" }, new[] { "Boxed", "boxed", "short", "stubble", "trim" }
        };

        /// <summary>The style behind a path of ours: whether it covers the chin (then the jaw does not drop under it).</summary>
        public static bool Chin(string path) { return path != null && !path.EndsWith("Sides") && !path.EndsWith("Moustache"); }

        /// <summary>The game gives beards from 13; on our painted youth a full beard made an old man of a boy of 14 (seen Dec 27 2026). Only the drawing is left out: his beardDef stays as the game set it.</summary>
        public static bool TooYoung(Pawn pawn, RM_FaceDef d) { return d != null && d.paintedEyes && RM_Looks.Young(pawn); }

        /// <summary>The picture for this pawn's beard, or null: no beard, a head that is not painted, or painted fur in its place.</summary>
        public static string Like(Pawn pawn, RM_FaceDef d)
        {
            BeardDef b = pawn.style?.beardDef;
            if (d == null || !d.paintedEyes || !RM_FacesMod.S.enabled || !RM_FacesMod.S.paintedBodies || b == null || b.noGraphic || b.texPath.NullOrEmpty() || TooYoung(pawn, d)) return null;
            string[] q = (d.basePath ?? pawn.story?.headType?.graphicPath ?? "").Split('/'); int i = Array.IndexOf(q, "People"); string head = i >= 0 && i + 1 < q.Length ? q[i + 1] : "";
            string key = head + "|" + b.defName;
            lock (seen)
            {
                if (seen.TryGetValue(key, out string v)) return v;
                string pick = null;
                if (b.texPath.StartsWith(From)) pick = b.texPath.Substring(From.Length);
                string n = (b.defName + " " + b.label).ToLowerInvariant();
                foreach (string[] w in words) { for (int k = 1; k < w.Length && pick == null; k++) if (n.Contains(w[k])) pick = w[0]; if (pick != null) break; }
                if (pick == null) pick = "Full";
                v = Has(head + "/" + pick) ?? Has(head + "/Sides") ?? Has(pick);
                return seen[key] = v;
            }
        }
        private static string Has(string p) { return ContentFinder<Texture2D>.Get(From + p + "_south", false) != null ? From + p : null; }
    }
}
