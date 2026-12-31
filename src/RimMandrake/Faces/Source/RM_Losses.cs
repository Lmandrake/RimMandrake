// Living faces: what a wound took. An eye, an ear, the nose or the jaw that is gone in the health tab is gone on the face; claw scars and broken horns are old wounds of the face alone.
using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RM_Faces
{
    public static class RM_Losses
    {
        public static readonly RM_LossKey[] All = { RM_LossKey.EyeR, RM_LossKey.EyeL, RM_LossKey.EarR, RM_LossKey.EarL, RM_LossKey.Nose, RM_LossKey.Jaw, RM_LossKey.Claws, RM_LossKey.Horn };
        private const int Side = (int)(RM_LossKey.EyeR | RM_LossKey.EyeL | RM_LossKey.EarR | RM_LossKey.EarL);
        public static bool Real(RM_LossKey k) { return k != RM_LossKey.Claws && k != RM_LossKey.Horn; }

        /// <summary>Which place of the face a body part is.</summary>
        public static RM_LossKey KeyOf(BodyPartRecord part)
        {
            if (part == null) return RM_LossKey.None;
            if (part.woundAnchorTag == "LeftEye") return RM_LossKey.EyeL;
            if (part.woundAnchorTag == "RightEye") return RM_LossKey.EyeR;
            switch (part.def.defName)
            {
                case "Nose": return RM_LossKey.Nose;
                case "Jaw": return RM_LossKey.Jaw;
                case "Ear": return (part.untranslatedCustomLabel ?? "").StartsWith("left", StringComparison.OrdinalIgnoreCase) ? RM_LossKey.EarL : RM_LossKey.EarR;
                default: return RM_LossKey.None;
            }
        }

        public static BodyPartRecord Part(Pawn p, RM_LossKey k)
        {
            List<BodyPartRecord> all = p.RaceProps?.body?.AllParts;
            if (all != null) for (int i = 0; i < all.Count; i++) if (KeyOf(all[i]) == k) return all[i];
            return null;
        }
        public static bool HasPart(Pawn p, RM_LossKey k) { return Part(p, k) != null; }
        public static bool Missing(Pawn p, RM_LossKey k) { BodyPartRecord b = Part(p, k); return b != null && p.health.hediffSet.PartIsMissing(b); }

        /// <summary>Everything this pawn's face has lost and this head can show, as RM_LossKey bits.</summary>
        public static int Of(Pawn pawn, RM_FaceDef def)
        {
            int can = def?.LossBits ?? 0; if (can == 0 || !RM_Looks.PartsOn(def)) return 0;
            int b = 0; List<Hediff> hd = pawn.health?.hediffSet?.hediffs;
            if (hd != null) for (int i = 0; i < hd.Count; i++) if (hd[i] is Hediff_MissingPart m) b |= (int)KeyOf(m.Part);
            return (b | Old(pawn, def)) & can;
        }

        /// <summary>Old wounds of the face alone: the player's choice, else a few grown people carry one from before the story.</summary>
        private static int Old(Pawn pawn, RM_FaceDef def)
        {
            RM_FacePicks fp = pawn.TryGetComp<RM_FacePicks>(); if (fp != null && fp.old >= 0) return fp.old;
            if (pawn.ageTracker == null || !pawn.ageTracker.Adult) return 0;
            int s = RM_Looks.Seed(pawn) ^ 0x4c6f73, b = 0;
            if (RM_FaceMath.Hash01(s, 1) < 0.04f) b |= (int)RM_LossKey.Claws;
            if (RM_FaceMath.Hash01(s, 2) < 0.05f) b |= (int)RM_LossKey.Horn;
            return b;
        }

        public static void Set(Pawn pawn, RM_FaceDef def, RM_LossKey k, bool on)
        {
            if (!Real(k))
            {
                RM_FacePicks fp = pawn.TryGetComp<RM_FacePicks>(); if (fp == null) return;
                int now = Old(pawn, def); fp.old = on ? now | (int)k : now & ~(int)k; return;
            }
            BodyPartRecord part = Part(pawn, k); if (part == null || pawn.health.hediffSet.PartIsMissing(part) == on) return;
            if (!on) { pawn.health.RestorePart(part); return; }
            pawn.health.AddHediff(HediffDefOf.MissingBodyPart, part);
        }

        /// <summary>Which ears and jaw are replaced by a made part (RM_LossKey bits). A made eye has the game's own picture; a denture and a shaped nose are made to pass for the real thing.</summary>
        public static int Made(Pawn pawn, RM_FaceDef def)
        {
            if (def?.cuts == null || !RM_Looks.PartsOn(def)) return 0;
            int b = 0; List<Hediff> hd = pawn.health?.hediffSet?.hediffs;
            if (hd != null) for (int i = 0; i < hd.Count; i++)
                if (hd[i] is Hediff_AddedPart a && !a.def.organicAddedBodypart && a.def.defName != "Denture") b |= (int)KeyOf(a.Part);
            return b & (int)(RM_LossKey.EarR | RM_LossKey.EarL | RM_LossKey.Jaw);
        }

        private static readonly HashSet<Pawn> waiting = new HashSet<Pawn>();

        /// <summary>The state is read on a tick, while drawing, or while the game builds the pawn's pictures. LongEventHandler.ExecuteWhenFinished runs at once when nothing
        /// loads, and cleared a half-built tree (review 007, FA7-7): so the pawn is noted here and Flush, between two frames, lays its pictures anew.</summary>
        public static void Dirty(Pawn pawn) { lock (waiting) waiting.Add(pawn); }

        /// <summary>Main thread, from the driver's Update: no picture is being built or drawn.</summary>
        public static void Flush(bool playing)
        {
            Pawn[] now; lock (waiting) { if (waiting.Count == 0) return; now = new Pawn[waiting.Count]; waiting.CopyTo(now); waiting.Clear(); }
            if (!playing) return;      // before the game runs every picture is built from the wounds of that moment
            foreach (Pawn p in now) if (!p.Destroyed || p.Corpse != null) { RM_Looks.Refresh(p); PortraitsCache.SetDirty(p); }
        }

        private static readonly Dictionary<string, Texture2D> made = new Dictionary<string, Texture2D>();

        /// <summary>The head with its lost parts taken out, or null when nothing of its outline changes.</summary>
        public static Graphic Head(RM_FaceDef d, int loss, string path, Shader shader, Vector2 size, Color color)
        {
            int cutBits = 0; for (int i = 0; i < d.cuts.Count; i++) cutBits |= (int)d.cuts[i].key;
            loss &= cutBits; if (loss == 0 || !UnityData.IsInMainThread) return null;
            Texture2D n = View(d, loss, path, 2, false), e = View(d, loss, path, 1, false), s = View(d, loss, path, 0, false), w = View(d, loss, path, 1, true);
            return n == null || e == null || s == null || w == null ? null : new RM_GraphicHurt(path, shader, size, color, n, e, s, w);
        }

        private static int Swap(int b)
        {
            int o = b & ~Side;
            if ((b & 1) != 0) o |= 2; if ((b & 2) != 0) o |= 1; if ((b & 8) != 0) o |= 16; if ((b & 16) != 0) o |= 8;
            return o;
        }

        private static Texture2D View(RM_FaceDef d, int loss, string path, int view, bool west)
        {
            string v = RM_FaceAssets.Views[view]; Texture2D whole = ContentFinder<Texture2D>.Get(path + "_" + v, false); if (whole == null) return null;
            if (west) loss = Swap(loss);      // west is the east picture mirrored: it shows his left side with the pictures of the right
            if (view == 1) loss &= ~(int)RM_LossKey.EyeL;      // the far ear counts where a head has a picture of it: tall ears stand over the skull
            var use = new List<RM_LossCut>(); int bits = 0;
            foreach (RM_LossCut c in d.cuts) if ((loss & (int)c.key) != 0 && c.Of(view).width > 0f) { use.Add(c); bits |= (int)c.key; }
            if (use.Count == 0) return whole;
            string key = path + "_" + v + "#" + bits; if (made.TryGetValue(key, out Texture2D t) && t != null) return t;
            int W = whole.width, H = whole.height; RenderTexture was = RenderTexture.active, big = RenderTexture.GetTemporary(W, H, 0, RenderTextureFormat.Default, RenderTextureReadWrite.Linear);
            try
            {
                Graphics.Blit(whole, big); var each = new List<byte[]>();
                foreach (RM_LossCut c in use)
                {
                    Texture2D p = ContentFinder<Texture2D>.Get(c.path + "_" + v, false); if (p == null) continue;
                    Rect r = c.Of(view); int x = Mathf.RoundToInt(r.x * W), y = Mathf.RoundToInt((1f - r.y - r.height) * H), w = Mathf.Min(Mathf.RoundToInt(r.width * W), W - x), h = Mathf.Min(Mathf.RoundToInt(r.height * H), H - y);
                    Graphics.Blit(whole, big);
                    RenderTexture small = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.Default, RenderTextureReadWrite.Linear);
                    Graphics.Blit(p, small); Graphics.CopyTexture(small, 0, 0, 0, 0, w, h, big, 0, 0, x, y); RenderTexture.ReleaseTemporary(small);
                    if (use.Count > 1) each.Add(Bytes(big, W, H));
                }
                if (each.Count > 1)
                {
                    t = new Texture2D(W, H, TextureFormat.RGBA32, true) { name = key, filterMode = whole.filterMode, anisoLevel = whole.anisoLevel, mipMapBias = whole.mipMapBias, wrapMode = whole.wrapMode };
                    t.SetPixelData(RM_LossMask.Together(Bytes(whole, W, H), each, W, H), 0); t.Apply(true); if (W % 4 == 0 && H % 4 == 0) t.Compress(true); t.Apply(false, true);
                    made[key] = t; return t;
                }
                RenderTexture.active = big;
                t = new Texture2D(W, H, TextureFormat.RGBA32, true) { name = key, filterMode = whole.filterMode, anisoLevel = whole.anisoLevel, mipMapBias = whole.mipMapBias, wrapMode = whole.wrapMode };
                t.ReadPixels(new Rect(0, 0, W, H), 0, 0); t.Apply(true); if (W % 4 == 0 && H % 4 == 0) t.Compress(true); t.Apply(false, true);
                made[key] = t; return t;
            }
            finally { RenderTexture.active = was; RenderTexture.ReleaseTemporary(big); }
        }

        // ---- the brow and the mouth over a hurt head
        private const int Outline = (int)(RM_LossKey.EarR | RM_LossKey.EarL | RM_LossKey.Horn | RM_LossKey.Nose);
        private static readonly Dictionary<string, float[]> masks = new Dictionary<string, float[]>();
        private static readonly HashSet<string> untouched = new HashSet<string>();

        /// <summary>Can this layer carry a piece of an ear, a horn or a nose that the head has lost? Only skin that lies flat on the head.</summary>
        public static bool Carries(RM_FaceDef d, RM_FacePart part, int loss)
        {
            return (loss & Outline) != 0 && d?.cuts != null && d.basePath != null && part.shader == RM_PartShader.Skin && part.limb == RM_Limb.None && (part.kind == RM_PartKind.Brow || part.kind == RM_PartKind.Mouth || part.kind == RM_PartKind.Fixed);
        }

        /// <summary>A mood's picture without what the wound took from the head under it, or null when it holds nothing of that.</summary>
        public static Texture2D Trim(RM_FaceDef d, int loss, RM_FacePart part, string path, int view, bool west)
        {
            if (!UnityData.IsInMainThread) return null;
            Texture2D whole = ContentFinder<Texture2D>.Get(d.basePath + "_" + RM_FaceAssets.Views[view], false), hurt = View(d, loss & Outline, d.basePath, view, west);
            if (whole == null || hurt == null || hurt == whole) return null;
            string key = path + "|" + hurt.name; if (untouched.Contains(key)) return null;
            if (made.TryGetValue(key, out Texture2D t) && t != null) return t;
            if (!masks.TryGetValue(hurt.name, out float[] mask)) masks[hurt.name] = mask = RM_LossMask.Of(Bytes(whole, whole.width, whole.height), Bytes(hurt, whole.width, whole.height), whole.width, whole.height);
            Texture2D pic = ContentFinder<Texture2D>.Get(path, false); Vector2 c = part.Pos(view), s = part.Size(view); if (pic == null) return null;
            byte[] b = mask == null ? null : Bytes(pic, pic.width, pic.height);
            if (b == null || !RM_LossMask.Take(b, pic.width, pic.height, c.x - s.x / 2f, 1f - c.y - s.y / 2f, s.x, s.y, mask)) { untouched.Add(key); return null; }
            t = new Texture2D(pic.width, pic.height, TextureFormat.RGBA32, true) { name = key, filterMode = pic.filterMode, anisoLevel = pic.anisoLevel, mipMapBias = pic.mipMapBias, wrapMode = TextureWrapMode.Clamp };
            t.SetPixelData(b, 0); t.Apply(true); if (pic.width % 4 == 0 && pic.height % 4 == 0) t.Compress(true); t.Apply(false, true);
            made[key] = t; return t;
        }

        /// <summary>The picture's pixels, RGBA, first row at the bottom: the game's own textures cannot be read from memory.</summary>
        internal static byte[] Bytes(Texture from, int w, int h)
        {
            RenderTexture was = RenderTexture.active, r = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.Default, RenderTextureReadWrite.Linear); Texture2D t = null;
            try
            {
                Graphics.Blit(from, r); RenderTexture.active = r; t = new Texture2D(w, h, TextureFormat.RGBA32, false); t.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                Color32[] c = t.GetPixels32(); byte[] b = new byte[4 * c.Length];
                for (int i = 0; i < c.Length; i++) { b[4 * i] = c[i].r; b[4 * i + 1] = c[i].g; b[4 * i + 2] = c[i].b; b[4 * i + 3] = c[i].a; }
                return b;
            }
            finally { RenderTexture.active = was; RenderTexture.ReleaseTemporary(r); if (t != null) UnityEngine.Object.Destroy(t); }
        }

        public static void Patch(Harmony h)
        {
            var m = AccessTools.Method(typeof(FleshTypeDef), "ChooseWoundOverlay", new[] { typeof(Hediff) });
            if (m == null) { Log.Warning("[Living faces] the game's wound chooser was not found: a healed loss shows the game's stump over ours"); return; }
            h.Patch(m, prefix: new HarmonyMethod(typeof(RM_Losses), nameof(Healed)),
                postfix: new HarmonyMethod(typeof(RM_Losses), nameof(StillHealed)) { priority = Priority.Last });
        }

        /// <summary>A blow that breaks no skin: a bruise, or a crack in skull, jaw or nose, also one in the solid bone inside.</summary>
        internal static bool Blow(Hediff h) => h is Hediff_Injury && !h.IsPermanent() && h.Part?.groups != null && (h.def.defName == "Bruise" || h.def.defName == "Crack")
            && (RM_FaceBrain.OnHead(h.Part) || h.Part.depth == BodyPartDepth.Inside && h.Part.def.IsSolid(h.Part, h.pawn.health.hediffSet.hediffs) && (h.Part.groups.Contains(BodyPartGroupDefOf.FullHead) || h.Part.groups.Contains(BodyPartGroupDefOf.UpperHead)));

        /// <summary>The face paints a blow on the cheek; the game's red spot between the eyes hid it (review 011, FA11-7), and with a crack both stood there (review 013, FA13-3). A tended one shows the game's bandage, as every wound does.</summary>
        private static bool Struck(Hediff h) => h?.pawn != null && RM_FacesMod.S.enabled && RM_FacesMod.S.markBruise && Blow(h) && !h.IsTended()
            && RM_FaceStates.TryGet(h.pawn, out RM_FaceState st) && st.def?.parts != null && st.def.parts.Exists(q => q.kind == RM_PartKind.MarkBruise);

        /// <summary>Vanilla Expanded Framework chooses a wound again after us for every gene with blood of its own: eight peoples had a bright splat between the eyes (review 013, FA13-1). Ours is the last word.</summary>
        private static void StillHealed(Hediff hediff, ref FleshTypeDef.ResolvedWound __result)
        {
            if (__result != null && !Healed(hediff, ref __result)) __result = null;
        }

        /// <summary>A healed loss that the face paints itself needs no stump of the game over it; a fresh one bleeds as it always did. Nor does a bruise that the face paints.</summary>
        private static bool Healed(Hediff hediff, ref FleshTypeDef.ResolvedWound __result)
        {
            if (Struck(hediff)) { __result = null; return false; }
            if (!(hediff is Hediff_MissingPart m) || m.IsFresh || m.pawn == null || !RM_FaceStates.TryGet(m.pawn, out RM_FaceState st)) return true;
            RM_LossKey k = KeyOf(m.Part);
            // the young have no picture of a loss: their shut lid stands for a lost eye, and the game's stump, cut for a grown head, lay over half the face (seen Dec 27 2026)
            bool lid = (k == RM_LossKey.EyeL || k == RM_LossKey.EyeR) && st.def != null && st.def.paintedEyes && !st.def.youngOf.NullOrEmpty();
            if (!lid && (st.loss & (int)k) == 0) return true;
            __result = null; return false;
        }
    }

    /// <summary>A head in four pictures of our making; the west one lies mirrored, as the game does with a head that has none.</summary>
    public class RM_GraphicHurt : Graphic
    {
        private readonly Material[] mats = new Material[4]; private readonly Texture2D[] tex;
        public RM_GraphicHurt(string path, Shader shader, Vector2 size, Color color, params Texture2D[] tex)
        {
            this.path = path; this.color = color; colorTwo = Color.white; drawSize = size; this.tex = tex;
            for (int i = 0; i < 4; i++) mats[i] = MaterialPool.MatFrom(new MaterialRequest(tex[i], shader, color));
        }
        public override Material MatSingle => mats[2];
        public override Material MatNorth => mats[0];
        public override Material MatEast => mats[1];
        public override Material MatSouth => mats[2];
        public override Material MatWest => mats[3];
        public override bool WestFlipped => true;
        public override Graphic GetColoredVersion(Shader newShader, Color newColor, Color newColorTwo) { return new RM_GraphicHurt(path, newShader, drawSize, newColor, tex); }
    }
}
