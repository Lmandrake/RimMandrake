using System.Collections.Generic;
using System.Text;
using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>Bridge probe for bar 7. State("") lists every drum on the current map; Force("thingID=drumming|silent|auto")
    /// pins or releases one drum's phase.</summary>
    public static class RM_DrumProbe
    {
        public static string State(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null)
            {
                return "no map";
            }
            var sb = new StringBuilder();
            sb.Append("drums switch=").Append(RM_ScopeAsk.Drums).Append('\n');
            int n = 0;
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                RM_CompSandDrum d = p.TryGetComp<RM_CompSandDrum>();
                if (d == null)
                {
                    continue;
                }
                n++;
                sb.Append(p.def.defName).Append(' ').Append(p.ThingID).Append(" cell=").Append(p.Position)
                  .Append(" mode=").Append(d.Props.mode)
                  .Append(' ').Append(d.IsDrumming ? "drumming" : "silent")
                  .Append(" phase=").Append(d.PhaseOn ? "on" : "off")
                  .Append(d.Props.mode == RM_DrumMode.Mask ? " frozen=" + d.Frozen + " husk=" + d.IsHusk + " freezes=" + d.freezes + " circled=" + d.circled : "")
                  .Append(d.Forced == 1 ? " pinned=drumming" : d.Forced == 2 ? " pinned=silent" : "")
                  .Append(" ticksLeft=").Append(d.TicksLeftInPhase)
                  .Append(" job=").Append(p.CurJobDef?.defName ?? "none")
                  .Append(" hidden=").Append(d.Props.submersionHediff != null && p.health.hediffSet.GetFirstHediffOfDef(d.Props.submersionHediff) != null)
                  .Append(" called=").Append(d.CalledTotal).Append(" struck=").Append(d.Ambushes).Append(" brokeOff=").Append(d.BrokeOff)
                  .Append(" lured=").Append(d.Lured.Count).Append(" beats=").Append(d.beats).Append(" pits=").Append(d.pits)
                  .Append(" note=").Append(d.LastNote).Append('\n');
                float r2 = d.Props.radius * d.Props.radius;
                foreach (Pawn s in map.mapPawns.AllPawnsSpawned)
                {
                    if (s == p || !RM_CompSandDrum.IsSwimmer(s) || (s.Position - p.Position).LengthHorizontalSquared > r2)
                    {
                        continue;
                    }
                    var job = s.CurJob;
                    string target = job == null ? "-" : job.targetA.HasThing ? job.targetA.Thing.ThingID : job.targetA.IsValid ? job.targetA.Cell.ToString() : "-";
                    bool sub = s.TryGetComp<RimMandrake.CreatureBehaviors.RM_CompSandSwim>()?.Submerged ?? false;
                    sb.Append("   swimmer ").Append(s.ThingID).Append(" dist=").Append(s.Position.DistanceTo(p.Position).ToString("F1"))
                      .Append(" submerged=").Append(sub)
                      .Append(" job=").Append(job?.def.defName ?? "none").Append(" target=").Append(target)
                      .Append(" toThisDrum=").Append(job != null && job.def == JobDefOf.Goto && job.targetA.IsValid && job.targetA.Cell.DistanceTo(p.Position) <= d.Props.arriveRadius + 1)
                      .Append(" huntsThis=").Append(job != null && job.targetA.Thing == p)
                      .Append(" mayHuntThis=").Append(FoodUtility.IsAcceptablePreyFor(s, p))
                      .Append('\n');
                }
            }
            if (n == 0)
            {
                sb.Append("no drums on this map\n");
            }
            return sb.ToString();
        }

        public static string Force(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null || string.IsNullOrEmpty(arg) || !arg.Contains("="))
            {
                return "usage: Force(\"thingID=drumming|silent|auto\")";
            }
            string[] parts = arg.Split('=');
            string id = parts[0].Trim();
            string what = parts[1].Trim().ToLowerInvariant();
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                if (p.ThingID != id)
                {
                    continue;
                }
                RM_CompSandDrum d = p.TryGetComp<RM_CompSandDrum>();
                if (d == null)
                {
                    return id + " has no drum";
                }
                d.SetForced(what == "drumming" ? 1 : what == "silent" ? 2 : 0);
                return id + " pinned " + what;
            }
            return "no pawn " + id + " on the current map";
        }
    }
}
