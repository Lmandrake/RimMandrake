using RimMandrake.CreatureBehaviors;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    /// <summary>review_003 SR3-6: the base game's fertilised egg is ruined above 50 C, so on a hot tile a live clutch read "Ruined by
    /// temperature" (which means dead, safe to take) and then hatched. These eggs are laid in the desert's sand: they are safe up
    /// to the hottest it gets. The base def's range is inherited with other comps, so it is widened here for our eggs alone.</summary>
    [StaticConstructorOnStartup]
    public static class RM_DesertEggs
    {
        public const float SafeUpToC = 110f;
        public static int widened;

        static RM_DesertEggs()
        {
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.comps == null || !RM_StillsandScope.Ours(d) || d.GetCompProperties<CompProperties_Hatcher>() == null) continue;
                CompProperties_TemperatureRuinable r = d.GetCompProperties<CompProperties_TemperatureRuinable>();
                if (r == null || r.maxSafeTemperature >= SafeUpToC) continue;
                r.maxSafeTemperature = SafeUpToC;
                widened++;
            }
        }
    }

    /// <summary>Own find, 0.1.2: a swimmer that ended up on rock or gravel (a cave-in, a dropped load, a dune that moved on) stood there
    /// for good, because it never walks off swim ground. Now and then an idle wild one that is out of the sand makes for the nearest.</summary>
    public class RM_MapComponent_StrandedSwimmers : MapComponent
    {
        private const int Every = 500;
        public static int sentHome;

        public RM_MapComponent_StrandedSwimmers(Map map) : base(map) { }

        public override void MapComponentTick()
        {
            if (Find.TickManager.TicksGame % Every != 91 || !RM_StillsandScope.Swimmers || !RM_StillsandScope.IsStillsand(map)) return;
            var pawns = map.mapPawns.AllPawnsSpawned;
            for (int i = pawns.Count - 1; i >= 0; i--)
            {
                Pawn p = pawns[i];
                if (p.Faction != null || p.Downed || p.Dead || p.jobs == null || !RM_StillsandScope.Ours(p.def)) continue;
                if (p.Position.Roofed(map) || p.Position.Fogged(map)) continue;   // a den's keeper is at home
                RM_CompSandSwim swim = p.GetComp<RM_CompSandSwim>();
                if (swim?.Ext == null || RM_SandSwimUtility.IsSwimTerrain(p.Position, map, swim.Ext)) continue;
                JobDef cur = p.CurJobDef;
                if (cur != null && cur != JobDefOf.Wait && cur != JobDefOf.Wait_Wander && cur != JobDefOf.GotoWander && cur != JobDefOf.LayDown && cur != JobDefOf.Wait_MaintainPosture) continue;
                if (p.InMentalState || !CellFinder.TryFindClosestCell(p, swim.Ext, out IntVec3 cell)) continue;
                Job j = JobMaker.MakeJob(JobDefOf.Goto, cell);
                j.locomotionUrgency = LocomotionUrgency.Jog;
                p.jobs.StartJob(j, JobCondition.InterruptForced);
                sentHome++;
            }
        }

        private static class CellFinder
        {
            public static bool TryFindClosestCell(Pawn p, RM_SandSwimExtension ext, out IntVec3 cell)
            {
                foreach (IntVec3 c in GenRadial.RadialCellsAround(p.Position, 50f, false))
                {
                    if (!c.InBounds(p.Map) || !RM_SandSwimUtility.IsSwimTerrain(c, p.Map, ext) || !c.Standable(p.Map)) continue;
                    if (!p.CanReach(c, PathEndMode.OnCell, Danger.Deadly)) continue;
                    cell = c;
                    return true;
                }
                cell = IntVec3.Invalid;
                return false;
            }
        }
    }
}
