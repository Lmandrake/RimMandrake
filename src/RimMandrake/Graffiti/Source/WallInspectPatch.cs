using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.Graffiti
{
    // A mark isn't selectable (it's filth, on the floor cell its painter stood on), but it's drawn on the wall. So click the wall: its
    // pane names the newest mark on it, and its information card holds a row for each mark with the whole story.
    [StaticConstructorOnStartup]
    public static class WallInspectPatch
    {
        static WallInspectPatch()
        {
            var harmony = new Harmony("mandrake.rm.graffiti.wallinspect");
            harmony.Patch(
                AccessTools.Method(typeof(ThingWithComps), nameof(ThingWithComps.GetInspectString)),
                postfix: new HarmonyMethod(typeof(WallInspectPatch), nameof(Postfix)));
            harmony.Patch(
                AccessTools.Method(typeof(ThingWithComps), nameof(ThingWithComps.SpecialDisplayStats)),
                postfix: new HarmonyMethod(typeof(WallInspectPatch), nameof(CardPostfix)));
        }

        /// <summary>The marks on this wall, the newest first; null when it is no wall that takes paint.</summary>
        internal static List<Filth_Mark> MarksOn(ThingWithComps thing)
        {
            if (!(thing is Building wall) || !wall.Spawned || !GraffitiJobUtility.IsPaintableWall(wall.def)) return null;
            var seen = new List<Filth_Mark>();
            foreach (int side in new[] { 0, 1, 3 })
            {
                foreach (Filth_Mark m in Filth_Mark.MarksOverlapping(wall.Position, side, 0.5f, wall.Map, null))
                {
                    if (!seen.Contains(m)) seen.Add(m);
                }
            }
            seen.Sort((a, b) => b.placedTick.CompareTo(a.placedTick));
            return seen;
        }

        public static void Postfix(ThingWithComps __instance, ref string __result)
        {
            List<Filth_Mark> marks = MarksOn(__instance);
            if (marks == null || marks.Count == 0) return;
            string line = marks[0].LureShown ? "RM_Graffiti_Pane_Wall_Blood".Translate()
                : (marks.Count > 1 ? "RM_Graffiti_Pane_Wall_Several" : "RM_Graffiti_Pane_Wall_One").Translate(marks[0].NameAndMaker());
            __result = __result.NullOrEmpty() ? line : __result + "\n" + line;
        }

        public static void CardPostfix(ThingWithComps __instance, ref IEnumerable<StatDrawEntry> __result)
        {
            List<Filth_Mark> marks = MarksOn(__instance);
            if (marks == null || marks.Count == 0) return;
            __result = WithMarks(__result, marks);
        }

        private static IEnumerable<StatDrawEntry> WithMarks(IEnumerable<StatDrawEntry> rows, List<Filth_Mark> marks)
        {
            if (rows != null)
            {
                foreach (StatDrawEntry e in rows) yield return e;
            }
            yield return new StatDrawEntry(StatCategoryDefOf.BasicsImportant, "RM_Graffiti_Card_WallCount_Label".Translate(), marks.Count.ToString(),
                "RM_Graffiti_Card_WallCount_Desc".Translate(), 4100);
            for (int i = 0; i < marks.Count; i++)
            {
                yield return new StatDrawEntry(StatCategoryDefOf.BasicsImportant, "RM_Graffiti_Card_WallMark_Label".Translate(), marks[i].NameAndMaker(),
                    CardStory(marks[i]), 4099 - i);
            }
        }

        /// <summary>One mark's whole story and its beauty, for its row on the wall's card.</summary>
        internal static string CardStory(Filth_Mark m)
        {
            float beauty = m.NetBeauty;
            // 0.3.4 (N3): one full stop, also after a lure's story that ends a sentence
            return RM_GraffitiKernel.WallPaneLine(m.StoryLines(), "Beauty " + beauty.ToString("+0;-0;0") + ": " + m.BeautyWordNow(beauty));
        }
    }
}
