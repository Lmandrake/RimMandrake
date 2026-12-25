using System.Linq;
using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>Bridge probes for the dune gale (jawa/static_call, one string each).</summary>
    public static class RM_GaleProbe
    {
        private static RM_GameCondition_DuneGale Gale(Map map)
        {
            return map?.gameConditionManager?.ActiveConditions.OfType<RM_GameCondition_DuneGale>().FirstOrDefault();
        }

        /// <summary>"ticks" or "ticks,gale": start a gale of that length; ",gale" skips the herald.</summary>
        public static string Start(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            if (!RM_StillsandScope.DuneGale) return "refused: the gale is switched off";
            if (Gale(map) != null) return "already blowing: " + State("");
            string[] a = (arg ?? "").Split(',');
            int ticks = a.Length > 0 && int.TryParse(a[0].Trim(), out int t) ? t : 60000;
            GameConditionDef def = DefDatabase<GameConditionDef>.GetNamedSilentFail("RM_DuneGale");
            if (def == null) return "no def";
            RM_GameCondition_DuneGale gc = (RM_GameCondition_DuneGale)GameConditionMaker.MakeCondition(def, ticks);
            map.gameConditionManager.RegisterCondition(gc);
            if (a.Length > 1 && a[1].Trim() == "gale") gc.startTick = Find.TickManager.TicksGame - gc.HeraldTicks;
            return State("");
        }

        public static string State(string unused)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            RM_GameCondition_DuneGale gc = Gale(map);
            int crests = 0;
            float crest = gc?.Ext?.crestDepth ?? 0.45f, max = 0f;
            if (map.sandGrid != null)
            {
                foreach (IntVec3 c in map.AllCells)
                {
                    float d = map.sandGrid.GetDepth(c);
                    if (d >= crest) crests++;
                    if (d > max) max = d;
                }
            }
            string s = "switch=" + RM_StillsandScope.DuneGale + " weather=" + map.weatherManager.curWeather?.defName
                       + " crestCells=" + crests + " maxSand=" + max.ToString("0.00");
            if (gc == null) return "gale=none " + s + " lastEmergence=" + (RM_GameCondition_DuneGale.LastEmergenceKey ?? "none");
            IntVec3 w = gc.Downwind(map);
            return "gale=" + (gc.InGalePhase ? "blowing" : "herald") + " passed=" + gc.TicksPassed + " left=" + gc.TicksLeft
                   + " herald=" + gc.HeraldTicks + " downwind=" + RM_GameCondition_DuneGale.BearingName(w) + " carried=" + gc.Carried + " " + s;
        }

        /// <summary>End the gale now, with its aftermath.</summary>
        public static string End(string unused)
        {
            Map map = Find.CurrentMap;
            RM_GameCondition_DuneGale gc = Gale(map);
            if (gc == null) return "no gale";
            gc.End();
            string placed = string.Join(";", RM_GameCondition_DuneGale.LastEmergencePlaced.Where(t => t != null)
                .Select(t => t.def.defName + "@" + t.Position.x + "," + t.Position.z + (RM_GameCondition_DuneGale.Firm(t.Position, map) ? "" : "(DEEP)")));
            return "ended emergence=" + (RM_GameCondition_DuneGale.LastEmergenceKey ?? "none") + " placed=" + placed
                   + " hourbloom=" + map.listerThings.AllThings.Count(t => t.def.defName == "RM_Hourbloom")
                   + " glasscrust=" + map.listerThings.AllThings.Count(t => t.def.defName == "RM_Glasscrust");
        }
    }
}
