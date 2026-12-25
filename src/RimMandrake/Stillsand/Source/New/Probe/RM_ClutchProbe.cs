using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>ST-2 and W1 state reads (static, one string arg, string out). Read-only except FirmNow.
    ///   Report x      live trap eggs with their distance to the landing, the trap counters, the firm-ground state
    ///   Would NAME    for the pawn whose short label is NAME: would it set off the nearest trap egg now, and why
    ///   FirmNow x     run the firm-camp check now (as the 2500-tick pass does) and say what it did</summary>
    public static class RM_ClutchProbe
    {
        public static string Report(string _)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED: no current map";
            StringBuilder sb = new StringBuilder();
            RM_MapComponent_FirmCamp camp = RM_MapComponent_FirmCamp.For(map);
            IntVec3 start = camp?.genStart ?? IntVec3.Invalid;
            sb.Append("stillsand=").Append(RM_StillsandScope.IsStillsand(map)).Append(" trapRules=").Append(RM_TrapClutch.Ready)
              .Append(" trapDefs=").Append(string.Join(",", RM_TrapClutch.TrapDefs.Select(d => d.defName))).Append('\n');
            sb.Append("genStart=").Append(start).Append(" deepInStartSquare=").Append(RM_MapComponent_FirmCamp.DeepIn(map, start, 38))
              .Append(" genFirmed(last gen this session)=").Append(RM_GenStep_FirmLanding.lastFirmed).Append('\n');
            foreach (Building b in map.listerBuildings.allBuildingsColonist)
                if (b is Building_GravEngine e)
                    sb.Append("engine@").Append(e.Position).Append(" deepInSquare=").Append(RM_MapComponent_FirmCamp.DeepIn(map, e.Position, 38)).Append('\n');
            sb.Append("anchors=").Append(camp == null ? "?" : string.Join(" ", camp.anchors)).Append(" lastAnchor=").Append(camp?.lastAnchor).Append('\n');
            foreach (ThingDef d in RM_TrapClutch.TrapDefs)
                foreach (Thing t in map.listerThings.ThingsOfDef(d))
                    sb.Append("egg ").Append(d.defName).Append('@').Append(t.Position)
                      .Append(start.IsValid ? " dStart=" + t.Position.DistanceTo(start).ToString("0") : "")
                      .Append(t.Position.Roofed(map) ? " roofed" : "")
                      .Append(" air=").Append(t.AmbientTemperature.ToString("0")).Append(" ruined=").Append(t.TryGetComp<CompTemperatureRuinable>()?.Ruined.ToString() ?? "-")
                      .Append(" panel=[").Append((t.GetInspectString() ?? "").Replace("\n", "; ")).Append("]\n");
            sb.Append("scans=").Append(RM_TrapClutch.scans).Append(" spared=").Append(RM_TrapClutch.passersSpared)
              .Append(" triggers=").Append(RM_TrapClutch.triggers).Append(" letters=").Append(RM_TrapClutch.letters)
              .Append(" wanderRejects=").Append(RM_TrapClutch.wanderRejects).Append('\n');
            sb.Append("lastSpared=").Append(RM_TrapClutch.lastSpared).Append('\n');
            sb.Append("lastTrigger=").Append(RM_TrapClutch.lastTrigger).Append('\n');
            sb.Append("lastLetter=").Append(RM_TrapClutch.lastLetter);
            return sb.ToString();
        }

        public static string Would(string name)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED: no current map";
            Pawn p = map.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.LabelShort == name || x.ThingID == name);
            if (p == null) return "REFUSED: no pawn " + name;
            Thing best = null;
            float bd = float.MaxValue;
            foreach (ThingDef d in RM_TrapClutch.TrapDefs)
                foreach (Thing t in map.listerThings.ThingsOfDef(d))
                {
                    float dd = (t.Position - p.Position).LengthHorizontalSquared;
                    if (dd < bd) { bd = dd; best = t; }
                }
            if (best == null) return "no trap egg on the map";
            string why = RM_TrapClutch.SetsOff(p, best);
            return p.LabelShort + " job=" + (p.CurJobDef?.defName ?? "none") + " egg@" + best.Position + " dist=" + System.Math.Sqrt(bd).ToString("0.0")
                + " setsOff=" + (why ?? "no (not going for the clutch)");
        }

        public static string FirmNow(string _)
        {
            Map map = Find.CurrentMap;
            RM_MapComponent_FirmCamp camp = RM_MapComponent_FirmCamp.For(map);
            if (camp == null) return "REFUSED: no firm-camp component";
            int n = camp.Check();
            return "firmed=" + n + " anchors=" + string.Join(" ", camp.anchors) + " lastAnchor=" + camp.lastAnchor;
        }
    }
}
