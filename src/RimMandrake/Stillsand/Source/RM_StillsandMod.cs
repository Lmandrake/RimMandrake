using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // Stillsand's ONE Mod Settings page (bar 15): the master switch on top, then one switch per 0.1.0 feature,
    // grouped, each with a line saying what the player loses when it is off, and the one number a player cares
    // about (most skeletons on a new map). The switches live in RM_StillsandScope; closing the page writes the
    // file and applies the switches to the running game at once (RM_StillsandScope.ApplyNow, bar 14).
    //
    // This is the only Mod subclass in the assembly. The four that showed pages of their own before 0.1.0
    // (event creatures, glass and lenses, skeletons and horizon, dune gale) are gone: their settings are now
    // static holders that read RM_StillsandScope, and their old settings files are simply no longer read.
    // ════════════════════════════════════════════════════════════════════
    public class RM_StillsandSettings : ModSettings
    {
        // 0.2.0 (the zuurrik): compiled off by the 0.1.0 scope, whatever an old settings file says.
        public static bool zuurrikEnabled => RM_StillsandScope.Zuurrik;
        public static int zuurrikBloodThreshold = 8;
        public static bool zuurrikGrowByFeeding = true;

        public override void ExposeData()
        {
            base.ExposeData();
            RM_StillsandScope.Expose();
        }

        private static Vector2 scrollPos;
        private static float viewHeight = 900f;

        public void DoWindowContents(Rect inRect)
        {
            Rect viewRect = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(viewHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scrollPos, viewRect);
            Listing_Standard list = new Listing_Standard { ColumnWidth = viewRect.width, maxOneColumn = true };
            list.Begin(viewRect);

            string group = null;
            foreach (RM_StillsandScope.Row r in RM_StillsandScope.Rows)
            {
                if (r.group == null)
                {
                    // the master switch
                    Text.Font = GameFont.Medium;
                    bool m = r.raw();
                    list.CheckboxLabeled(r.label, ref m, r.tip);
                    r.set(m);
                    Text.Font = GameFont.Small;
                    if (!m)
                    {
                        GUI.color = Color.gray;
                        list.Label("Stillsand is off: this is an ordinary extreme desert. The switches below keep their places for when it is back on.");
                        GUI.color = Color.white;
                    }
                    list.Gap(6f);
                    continue;
                }
                if (r.group != group)
                {
                    group = r.group;
                    list.Gap(8f);
                    Text.Font = GameFont.Medium;
                    list.Label(group);
                    Text.Font = GameFont.Small;
                    list.GapLine(4f);
                }
                bool v = r.raw();
                if (!RM_StillsandScope.Master) GUI.color = Color.gray;
                list.CheckboxLabeled("    " + r.label, ref v, r.tip);
                GUI.color = Color.white;
                r.set(v);
                if (r.key == "Skeletons" && v)
                {
                    list.Label("        Most skeletons on a new map: " + RM_SkeletonSettings.maxSkeletonsPerMap,
                        tooltip: "A new Stillsand map gets up to this many giant skeletons. 0: none. Maps already made keep theirs.");
                    Rect sr = list.GetRect(22f);
                    sr.xMin += 40f;
                    RM_SkeletonSettings.maxSkeletonsPerMap = Mathf.RoundToInt(Widgets.HorizontalSlider(sr, RM_SkeletonSettings.maxSkeletonsPerMap, 1f, 3f, roundTo: 1f));
                }
            }

            list.Gap(12f);
            GUI.color = Color.gray;
            list.Label("Switches act at once on the game in progress, except the rock island, skeletons, wrecks, egg clutches and landing scene, which shape new maps only. Nothing already on a map is removed.");
            GUI.color = Color.white;
            if (list.ButtonText("Reset to defaults (everything on)"))
            {
                RM_StillsandScope.ResetAll();
            }

            viewHeight = list.CurHeight + 20f;
            list.End();
            Widgets.EndScrollView();
        }
    }

    public class RM_StillsandMod : Mod
    {
        public static RM_StillsandSettings settings;

        public RM_StillsandMod(ModContentPack content) : base(content)
        {
            RM_StillsandScope.Content = content;
            settings = GetSettings<RM_StillsandSettings>();
        }

        public override string SettingsCategory()
        {
            return "Stillsand";
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            settings.DoWindowContents(inRect);
        }

        public override void WriteSettings()
        {
            base.WriteSettings();
            RM_StillsandScope.ApplyNow();
        }
    }
}
