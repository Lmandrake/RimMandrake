// Living faces: the player's switches. Every switch works in play with no rebuild: the drawing code reads it each frame.
using System;
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RM_Faces
{
    public class RM_FacesSettings : ModSettings
    {
        public bool enabled = true, headActing = true, trueGaze = true, machineLamps = true;
        public float bodyHair = 0.5f;      // how hairy grown people are by chance: 0 nobody, 0.5 as in life, 1 very
        public bool raceParts = true, paintedBodies = true;
        public bool markBruise = true, markScar = true, markTired = true, markBrokenLamp = true;
        public RM_Style style = RM_Style.WholeFace;
        public List<int> lampLanguage = new List<int>();
        // shows for picking; written with the other switches (a walk save needs them kept)
        public bool showStyles, showLanguages, lampShow;

        public const int Families = 9, Languages = 5;

        public override void ExposeData()
        {
            Scribe_Values.Look(ref enabled, "enabled", true);
            Scribe_Values.Look(ref headActing, "headActing", true);
            Scribe_Values.Look(ref trueGaze, "trueGaze", true);
            Scribe_Values.Look(ref machineLamps, "machineLamps", true);
            Scribe_Values.Look(ref raceParts, "raceParts", true);
            Scribe_Values.Look(ref paintedBodies, "paintedBodies", true);
            Scribe_Values.Look(ref bodyHair, "bodyHair", 0.5f);
            Scribe_Values.Look(ref markBruise, "markBruise", true);
            Scribe_Values.Look(ref markScar, "markScar", true);
            Scribe_Values.Look(ref markTired, "markTired", true);
            Scribe_Values.Look(ref markBrokenLamp, "markBrokenLamp", true);
            Scribe_Values.Look(ref style, "style", RM_Style.WholeFace);
            Scribe_Collections.Look(ref lampLanguage, "lampLanguage", LookMode.Value);
            Scribe_Values.Look(ref showStyles, "showStyles", false);
            Scribe_Values.Look(ref showLanguages, "showLanguages", false);
            Scribe_Values.Look(ref lampShow, "lampShow", false);
            Fix();
        }

        public void Fix()
        {
            if (lampLanguage == null) lampLanguage = new List<int>();
            while (lampLanguage.Count < Families) lampLanguage.Add(0);
            for (int i = 0; i < lampLanguage.Count; i++)
                if (lampLanguage[i] < 0 || lampLanguage[i] >= Languages) lampLanguage[i] = 0;
            bodyHair = float.IsNaN(bodyHair) ? 0.5f : Mathf.Clamp01(bodyHair);
            if ((int)style < 0 || (int)style > 2) style = RM_Style.WholeFace;
        }

        public int Stamp()
        {
            int h = (enabled ? 1 : 0) | (headActing ? 2 : 0) | (trueGaze ? 4 : 0) | (machineLamps ? 8 : 0) | (markBruise ? 16 : 0)
                | (markScar ? 32 : 0) | (markTired ? 64 : 0) | (markBrokenLamp ? 128 : 0) | (showStyles ? 256 : 0)
                | (showLanguages ? 512 : 0) | (lampShow ? 1024 : 0) | ((int)style << 12) | (raceParts ? 1 << 14 : 0) | (paintedBodies ? 1 << 15 : 0);
            h = h * 31 + Mathf.RoundToInt(bodyHair * 100f);
            for (int i = 0; i < lampLanguage.Count; i++) h = h * 31 + lampLanguage[i];
            return h;
        }
    }

    public class RM_FacesMod : Mod
    {
        public static RM_FacesSettings S = new RM_FacesSettings();
        /// <summary>Raised at each change of a switch; the brain compares it to refresh a pawn's saved picture.</summary>
        public static int stamp;
        public const int ShowBand = 6;   // cells of map width for each style or language in a show

        public RM_FacesMod(ModContentPack content) : base(content)
        {
            S = GetSettings<RM_FacesSettings>() ?? new RM_FacesSettings();
            S.Fix();
            stamp = S.Stamp(); built = Build(S);
        }

        public override string SettingsCategory() { return "RM_Faces_Title".Translate(); }

        public static RM_Style StyleAt(int cellX)
        {
            RM_FacesSettings s = S;
            if (!s.showStyles) return s.style;
            int k = (cellX / ShowBand) % 3; if (k < 0) k += 3;
            return (RM_Style)k;
        }

        public static RM_LampLanguage LanguageAt(RM_LampFamily f, int cellX)
        {
            RM_FacesSettings s = S;
            if (s.showLanguages) { int k = (cellX / ShowBand) % RM_FacesSettings.Languages; if (k < 0) k += RM_FacesSettings.Languages; return (RM_LampLanguage)k; }
            int i = (int)f;
            List<int> l = s.lampLanguage;
            return (i >= 0 && i < l.Count) ? (RM_LampLanguage)l[i] : RM_LampLanguage.Rhythm;
        }

        /// <summary>The switches that change which picture a head or body is: these need the pawn's pictures made again.</summary>
        private static int Build(RM_FacesSettings s) { return (s.enabled ? 1 : 0) | (s.raceParts ? 2 : 0) | (s.paintedBodies ? 4 : 0) | (s.markBruise ? 8 : 0) | (Mathf.RoundToInt(s.bodyHair * 100f) << 4); }      // the bruise: the game keeps the wounds it chose, and its own red spot came back only with the next wound (review 012, FA12-4)
        private static int built = -1;

        /// <summary>Call after any change of a switch (the settings window does; a test may).</summary>
        public static void Changed()
        {
            S.Fix();
            int look = Build(S); bool rebuild = look != built; built = look;
            stamp = S.Stamp();
            try
            {
                if (Current.ProgramState != ProgramState.Playing || Find.Maps == null) return;
                // every saved picture, also of the dead, the carried and the travelling: none may keep a face of ours
                RM_FaceStates.ForThisGame();
                List<System.WeakReference<Pawn>> known = RM_FaceStates.known;
                for (int i = known.Count - 1; i >= 0; i--)
                {
                    if (!known[i].TryGetTarget(out Pawn p) || p.Discarded) { known.RemoveAt(i); continue; }
                    if (RM_FaceStates.TryGet(p, out RM_FaceState st)) RM_FaceBrain.Lasting(p, st, false);
                    // a still pawn appends its draw requests only on a recache: without it the gene eyes keep their old state
                    if (rebuild) RM_Looks.Refresh(p);
                    if (p.Spawned) { PawnRenderNode root = p.Drawer?.renderer?.renderTree?.rootNode; if (root != null) root.requestRecache = true; }
                }
                PortraitsCache.Clear();
                GlobalTextureAtlasManager.rebakeAtlas = true;
            }
            catch (Exception e) { Log.ErrorOnce("[Living faces] refresh after a settings change failed: " + e, 77120431); }
        }

        /// <summary>For tests through the bridge: set one switch by name. Returns the new state as text.</summary>
        public static string Set(string name, string value)
        {
            RM_FacesSettings s = S;
            bool b = value == "1" || string.Equals(value, "true", StringComparison.OrdinalIgnoreCase);
            int n; int.TryParse(value, out n);
            switch (name)
            {
                case "enabled": s.enabled = b; break;
                case "headActing": s.headActing = b; break;
                case "trueGaze": s.trueGaze = b; break;
                case "machineLamps": s.machineLamps = b; break;
                case "raceParts": s.raceParts = b; break;
                case "paintedBodies": s.paintedBodies = b; break;
                case "bodyHair": float.TryParse(value, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out s.bodyHair); break;
                case "markBruise": s.markBruise = b; break;
                case "markScar": s.markScar = b; break;
                case "markTired": s.markTired = b; break;
                case "markBrokenLamp": s.markBrokenLamp = b; break;
                case "showStyles": s.showStyles = b; break;
                case "showLanguages": s.showLanguages = b; break;
                case "lampShow": s.lampShow = b; break;
                case "style": s.style = (RM_Style)n; break;
                default:
                    if (name.StartsWith("language") && int.TryParse(name.Substring(8), out int fam) && fam >= 0 && fam < RM_FacesSettings.Families)
                    { s.Fix(); s.lampLanguage[fam] = n; break; }
                    return "unknown switch " + name;
            }
            Changed();
            return name + "=" + value + " stamp=" + stamp;
        }

        private Vector2 scroll;

        public override void DoSettingsWindowContents(Rect inRect)
        {
            RM_FacesSettings s = S;
            int before = s.Stamp();
            Rect view = new Rect(0f, 0f, inRect.width - 20f, 940f);
            Widgets.BeginScrollView(inRect, ref scroll, view);
            Listing_Standard l = new Listing_Standard { maxOneColumn = true };
            l.Begin(view);
            l.CheckboxLabeled("RM_Faces_Enabled".Translate(), ref s.enabled, "RM_Faces_Enabled_Tip".Translate());
            l.GapLine();
            l.Label("RM_Faces_Style".Translate());
            for (int i = 0; i < 3; i++)
                if (l.RadioButton(("RM_Faces_Style" + i).Translate(), (int)s.style == i, 12f, ("RM_Faces_Style" + i + "_Tip").Translate()))
                    s.style = (RM_Style)i;
            l.CheckboxLabeled("RM_Faces_ShowStyles".Translate(), ref s.showStyles, "RM_Faces_ShowStyles_Tip".Translate());
            l.GapLine();
            l.CheckboxLabeled("RM_Faces_HeadActing".Translate(), ref s.headActing, "RM_Faces_HeadActing_Tip".Translate());
            l.CheckboxLabeled("RM_Faces_TrueGaze".Translate(), ref s.trueGaze, "RM_Faces_TrueGaze_Tip".Translate());
            l.CheckboxLabeled("RM_Faces_RaceParts".Translate(), ref s.raceParts, "RM_Faces_RaceParts_Tip".Translate());
            l.CheckboxLabeled("RM_Faces_PaintedBodies".Translate(), ref s.paintedBodies, "RM_Faces_PaintedBodies_Tip".Translate());
            l.Label("RM_Faces_BodyHair".Translate(("RM_Faces_BodyHair_" + (s.bodyHair <= 0f ? 0 : s.bodyHair < 0.4f ? 1 : s.bodyHair <= 0.6f ? 2 : s.bodyHair < 0.9f ? 3 : 4)).Translate()), -1f, "RM_Faces_BodyHair_Tip".Translate());
            s.bodyHair = Mathf.Round(l.Slider(s.bodyHair, 0f, 1f) * 20f) / 20f;
            l.GapLine();
            l.Label("RM_Faces_Marks".Translate());
            l.CheckboxLabeled("RM_Faces_MarkBruise".Translate(), ref s.markBruise);
            l.CheckboxLabeled("RM_Faces_MarkScar".Translate(), ref s.markScar);
            l.CheckboxLabeled("RM_Faces_MarkTired".Translate(), ref s.markTired);
            l.CheckboxLabeled("RM_Faces_MarkBrokenLamp".Translate(), ref s.markBrokenLamp);
            l.GapLine();
            l.CheckboxLabeled("RM_Faces_MachineLamps".Translate(), ref s.machineLamps, "RM_Faces_MachineLamps_Tip".Translate());
            l.CheckboxLabeled("RM_Faces_ShowLanguages".Translate(), ref s.showLanguages, "RM_Faces_ShowLanguages_Tip".Translate());
            l.CheckboxLabeled("RM_Faces_LampShow".Translate(), ref s.lampShow, "RM_Faces_LampShow_Tip".Translate());
            s.Fix();
            for (int f = 0; f < RM_FacesSettings.Families; f++)
            {
                Rect row = l.GetRect(28f);
                Widgets.Label(new Rect(row.x, row.y + 3f, 170f, 24f), ("RM_Faces_Family" + f).Translate());
                float w = (row.width - 175f) / RM_FacesSettings.Languages;
                for (int g = 0; g < RM_FacesSettings.Languages; g++)
                {
                    Rect cell = new Rect(row.x + 175f + g * w, row.y, w - 4f, 26f);
                    // the circle stands before its own word: at the far end of the cell it touched the next one (review 003, FA3-5)
                    bool hit = Widgets.RadioButton(cell.x, cell.y + 1f, s.lampLanguage[f] == g);
                    Rect word = new Rect(cell.x + 30f, cell.y + 3f, cell.width - 34f, 24f);
                    Widgets.Label(word, ("RM_Faces_Language" + g).Translate());
                    if (hit || Widgets.ButtonInvisible(word)) s.lampLanguage[f] = g;
                }
            }
            l.End();
            Widgets.EndScrollView();
            if (s.Stamp() != before) Changed();
        }
    }
}
