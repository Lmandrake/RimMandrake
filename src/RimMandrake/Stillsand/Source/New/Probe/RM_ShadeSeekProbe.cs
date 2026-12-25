using System.Text;
using RimMandrake.CreatureBehaviors;
using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>review_001 ST-5: live reads of the walk-to-shade rule (RM_StillsandShadeSeek). Static, one string in.</summary>
    public static class RM_ShadeSeekProbe
    {
        /// <summary>Counters, then one line per free colonist on the current map (filter: part of a name, or empty for all):
        /// position, felt here, felt in open sun, comfort and safe max, heatstroke, the search's pick (fresh, read-only
        /// apart from the caches) and the last decision the hooks made for that pawn.</summary>
        public static string State(string filter)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED: no current map";
            StringBuilder sb = new StringBuilder();
            sb.Append("stillsand=").Append(RM_StillsandScope.IsStillsand(map)).Append(" pinned=").Append(RM_StillsandScope.PinnedSun)
              .Append(" warningSent=").Append(Current.Game?.GetComponent<RM_GameComponent_StillsandSunWarning>()?.Sent)
              .Append(' ').Append(RM_StillsandShadeSeek.Counters()).Append('\n');
            foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)
            {
                if (!string.IsNullOrEmpty(filter) && p.LabelShort.IndexOf(filter, System.StringComparison.OrdinalIgnoreCase) < 0) continue;
                sb.Append(p.LabelShort).Append(" id=").Append(p.thingIDNumber).Append(" at=").Append(p.Position.x).Append(',').Append(p.Position.z)
                  .Append(" job=").Append(p.CurJobDef?.defName ?? "none")
                  .Append(" felt=").Append(p.AmbientTemperature.ToString("0.0"));
                RM_MapComponent_ShadeGrid grid;
                if (RM_StillsandShadeSeek.Applies(p, out grid))
                {
                    sb.Append(" open=").Append(RM_ShadeHop.OpenSunFeltC(p, grid).ToString("0.0"))
                      .Append(" exposure=").Append(grid.ExposureAt(p.Position).ToString("0.00"));
                }
                sb.Append(" comfortMax=").Append(p.ComfortableTemperatureRange().max.ToString("0.0"))
                  .Append(" safeMax=").Append(p.SafeTemperatureRange().max.ToString("0.0"))
                  .Append(" heatstroke=").Append((p.health?.hediffSet?.GetFirstHediffOfDef(HediffDefOf.Heatstroke)?.Severity ?? 0f).ToString("0.000"));
                if (grid != null && RM_StillsandShadeSeek.FindShade(p, grid, out RM_StillsandShadeSeek.Pick pick, fresh: true))
                {
                    sb.Append(" pick=").Append(pick.cell.x).Append(',').Append(pick.cell.z).Append(" pickFelt=").Append(pick.felt.ToString("0.0"))
                      .Append(" tier=").Append(pick.tier).Append(" pickDist=").Append(p.Position.DistanceTo(pick.cell).ToString("0"));
                }
                else
                {
                    sb.Append(" pick=none");
                }
                RM_StillsandShadeSeek.lastDecision.TryGetValue(p.thingIDNumber, out string last);
                sb.Append(" last=[").Append(last ?? "none").Append("]\n");
            }
            return sb.ToString();
        }

        /// <summary>Re-arm the one-time heatstroke letter (for a staged scene). Arg ignored.</summary>
        public static string ResetLetter(string _)
        {
            RM_GameComponent_StillsandSunWarning c = Current.Game?.GetComponent<RM_GameComponent_StillsandSunWarning>();
            if (c == null) return "REFUSED: no game component";
            c.Reset();
            return "ok: letter re-armed";
        }
    }
}
