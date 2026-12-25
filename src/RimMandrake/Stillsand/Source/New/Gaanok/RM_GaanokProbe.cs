using System.Text;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>Bridge probe for the follower: one line per gaanok on the current map.</summary>
    public static class RM_GaanokProbe
    {
        public static string State(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null)
            {
                return "no map";
            }
            var sb = new StringBuilder();
            sb.Append("gaanok switch=").Append(RM_ScopeAsk.GaanokFollows).Append('\n');
            int n = 0;
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                RM_CompGaanokFollow c = p.TryGetComp<RM_CompGaanokFollow>();
                if (c == null)
                {
                    continue;
                }
                n++;
                Pawn f = c.followed;
                bool here = f != null && f.Spawned && f.Map == map;
                sb.Append(p.ThingID).Append(" cell=").Append(p.Position)
                  .Append(" job=").Append(p.CurJobDef?.defName ?? "none")
                  .Append(" target=").Append(p.CurJob != null && p.CurJob.targetA.IsValid ? (p.CurJob.targetA.HasThing ? p.CurJob.targetA.Thing.ThingID : p.CurJob.targetA.Cell.ToString()) : "-")
                  .Append(" mode=").Append(c.mode)
                  .Append(" followed=").Append(f?.ThingID ?? "none")
                  .Append(" dist=").Append(here ? f.Position.DistanceTo(p.Position).ToString("F1") : "-")
                  .Append(" partyFaction=").Append(c.partyFaction?.Name ?? "none")
                  .Append(" fallen=").Append(c.fallenTarget?.ThingID ?? "none")
                  .Append(" food=").Append(p.needs?.food?.CurLevelPercentage.ToString("F2") ?? "-")
                  .Append(" lastHarmAgo=").Append(p.mindState.lastHarmTick > 0 ? (Find.TickManager.TicksGame - p.mindState.lastHarmTick).ToString() : "never")
                  .Append(" mental=").Append(p.MentalStateDef?.defName ?? "none")
                  .Append('\n');
            }
            if (n == 0)
            {
                sb.Append("no gaanok on this map\n");
            }
            return sb.ToString();
        }
    }
}
