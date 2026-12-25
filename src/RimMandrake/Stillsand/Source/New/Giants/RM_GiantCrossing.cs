using System.Collections.Generic;
using System.Text;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Stillsand
{
    // "An ocean of nothing under a sun that never sets, crossed by giants." (the owner's line for this biome)
    // The wild-animal roster cannot carry that: at a true-size body of 36 a giant is either never rolled or it fills
    // the map's whole animal budget and stands about. So the roster weight of the oommok is 0 and this component sends
    // one across instead: it comes in at one edge, walks the map at its own slow pace with its shade under it, and
    // leaves at the far edge. Its shade is real (RM_CompProperties_ShadowCaster.castShadeHeight on the def), so a pawn
    // walking beside it is out of the sun and the ground it left is not.
    public class RM_MapComponent_GiantCrossing : MapComponent
    {
        // TUNED (first values, session 1): days between crossings, and the wait before the first one on a new map.
        public static readonly FloatRange DaysBetween = new FloatRange(2.5f, 5f);
        public static readonly FloatRange FirstAfterDays = new FloatRange(0.35f, 1.2f);
        public const float YoungChance = 0.25f;
        public static readonly IntRange ShadeMites = new IntRange(3, 6);
        private const int CheckInterval = 250;

        private int nextCrossingTick = -1;
        private int crossings;
        private Pawn current;
        private Pawn young;
        private IntVec3 youngExit = IntVec3.Invalid;
        private int youngSide = 1;
        // the mites that came in with the giant: they leave the way it left, or every crossing adds its handful for good
        private List<Pawn> mites = new List<Pawn>();
        private IntVec3 giantExit = IntVec3.Invalid;

        public RM_MapComponent_GiantCrossing(Map map) : base(map)
        {
        }

        public static bool IsStillsand(Map map)
        {
            return map?.Biome != null && map.Biome.defName == "RM_Stillsand";
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref nextCrossingTick, "nextCrossingTick", -1);
            Scribe_Values.Look(ref crossings, "crossings", 0);
            Scribe_References.Look(ref current, "current");
            Scribe_References.Look(ref young, "young");
            Scribe_Values.Look(ref youngExit, "youngExit", IntVec3.Invalid);
            Scribe_Values.Look(ref youngSide, "youngSide", 1);
            Scribe_Collections.Look(ref mites, "mites", LookMode.Reference);
            Scribe_Values.Look(ref giantExit, "giantExit", IntVec3.Invalid);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                mites = mites ?? new List<Pawn>();
                mites.RemoveAll(m => m == null);
            }
        }

        public override void MapComponentTick()
        {
            if (young != null && Find.TickManager.TicksGame % 120 == 7)
            {
                SteerYoung();
            }
            if (mites.Count > 0 && Find.TickManager.TicksGame % CheckInterval == 7)
            {
                SendMitesAfter();
            }
            if (Find.TickManager.TicksGame % CheckInterval != 0 || !IsStillsand(map) || !RM_StillsandScope.GiantsCross)
            {
                return;
            }
            int now = Find.TickManager.TicksGame;
            if (nextCrossingTick < 0)
            {
                nextCrossingTick = now + Mathf.RoundToInt(FirstAfterDays.RandomInRange * GenDate.TicksPerDay);
                return;
            }
            if (now < nextCrossingTick)
            {
                return;
            }
            if (current != null && current.Spawned && current.Map == map && !current.Dead)
            {
                // one giant at a time: the next is counted from when this one has gone
                nextCrossingTick = now + GenDate.TicksPerHour * 6;
                return;
            }
            string why;
            TryStartCrossing(out why);
            nextCrossingTick = now + Mathf.RoundToInt(DaysBetween.RandomInRange * GenDate.TicksPerDay);
        }

        public bool TryStartCrossing(out string why)
        {
            why = null;
            PawnKindDef kind = DefDatabase<PawnKindDef>.GetNamedSilentFail("RM_Oommok");
            if (kind == null)
            {
                why = "no RM_Oommok kind";
                return false;
            }
            if (!TryFindStartAndEnd(out IntVec3 start, out IntVec3 end))
            {
                why = "no edge-to-edge path";
                return false;
            }
            var walkers = new List<Pawn>();
            Rot4 rot = Rot4.FromAngleFlat((end - start).AngleFlat);
            Pawn giant = PawnGenerator.GeneratePawn(new PawnGenerationRequest(kind, null, PawnGenerationContext.NonPlayer, map.Tile));
            GenSpawn.Spawn(giant, start, map, rot);
            walkers.Add(giant);
            LordMaker.MakeNewLord(null, new LordJob_ExitMapNear(end, LocomotionUrgency.Walk), map, walkers);
            young = null;
            if (forceYoung || Rand.Chance(YoungChance))
            {
                // ST-12 (review_001): the young walks its own parallel lane, LaneCells to one side of the giant's line
                // (start and exit point both offset), never inside the giant's drawn outline. It had shared the giant's
                // lord, spawned within 6 cells, and walked the same path under the giant's body.
                Pawn y = PawnGenerator.GeneratePawn(new PawnGenerationRequest(kind, null, PawnGenerationContext.NonPlayer, map.Tile,
                    forceGenerateNewPawn: true, allowDead: false, allowDowned: false, fixedBiologicalAge: 2f, fixedChronologicalAge: 2f));
                if (TryFindLane(giant, y, start, end, out IntVec3 ys, out IntVec3 ye))
                {
                    GenSpawn.Spawn(y, ys, map, rot);
                    // no lord: pathing to its own exit, the young drifted back into the giant's corridor (live, fix pass 1:
                    // 4 cells apart). SteerYoung walks it level with the giant, a lane to one side, then out.
                    young = y;
                    youngExit = ye;
                    Vector3 al = (end - start).ToVector3(); Vector3 pp = new Vector3(-al.z, 0f, al.x);
                    youngSide = Vector3.Dot((ys - start).ToVector3(), pp) >= 0f ? 1 : -1;
                    SteerYoung();
                }
                else
                {
                    Find.WorldPawns.PassToWorld(y, RimWorld.Planet.PawnDiscardDecideMode.Discard);
                }
            }
            forceYoung = false;
            // the small things that live in its shade come with it; they follow by their own def (shadow follower)
            PawnKindDef mite = DefDatabase<PawnKindDef>.GetNamedSilentFail("RM_ShadeMite");
            if (mite != null)
            {
                int n = ShadeMites.RandomInRange;
                for (int i = 0; i < n; i++)
                {
                    Pawn m = PawnGenerator.GeneratePawn(new PawnGenerationRequest(mite, null, PawnGenerationContext.NonPlayer, map.Tile));
                    GenSpawn.Spawn(m, CellFinder.RandomClosewalkCellNear(start, map, 4), map, rot);
                    mites.Add(m);
                }
            }
            current = giant;
            giantExit = end;
            crossings++;
            if (RM_StillsandScope.ArrivalLetters)
            {
                Find.LetterStack.ReceiveLetter("A giant on the sand",
                    "An oommok is crossing the sand, slowly, carrying its own shade under it. It takes no notice of anything smaller than a dune. Whatever walks beside it walks out of the sun.",
                    LetterDefOf.NeutralEvent, new LookTargets(giant));
            }
            return true;
        }

        /// <summary>The giant has left: the mites that came with it follow it off the map. One that somebody tamed stays.</summary>
        private void SendMitesAfter()
        {
            if (current != null && current.Spawned && current.Map == map && !current.Dead)
            {
                return; // its shade is still here
            }
            for (int i = mites.Count - 1; i >= 0; i--)
            {
                Pawn m = mites[i];
                if (m == null || !m.Spawned || m.Map != map || m.Dead || m.Faction != null || !giantExit.IsValid)
                {
                    mites.RemoveAt(i);
                    continue;
                }
                Job cur = m.CurJob;
                if (m.Downed || m.InMentalState || (cur != null && cur.exitMapOnArrival))
                {
                    continue;
                }
                Job j = JobMaker.MakeJob(JobDefOf.Goto, giantExit);
                j.exitMapOnArrival = true;
                j.locomotionUrgency = LocomotionUrgency.Walk;
                m.jobs.StartJob(j, JobCondition.InterruptForced);
            }
        }

        /// <summary>Probe switch: the next ForceCrossing brings a young (ST-12 check).</summary>
        public bool forceYoung;

        /// <summary>The lateral gap (cells, centre to centre) between the giant's line and the young's: the giant's
        /// drawn half-width, plus half the young's drawn half-width, plus 2.</summary>
        private void SteerYoung()
        {
            if (young == null || !young.Spawned || young.Map != map || young.Dead || young.Downed)
            {
                young = null;
                return;
            }
            Job cur = young.CurJob;
            bool giantHere = current != null && current.Spawned && current.Map == map && !current.Dead;
            if (!giantHere)
            {
                if (youngExit.IsValid && (cur == null || cur.def != JobDefOf.Goto || cur.targetA.Cell != youngExit))
                {
                    Job j = JobMaker.MakeJob(JobDefOf.Goto, youngExit);
                    j.exitMapOnArrival = true;
                    j.locomotionUrgency = LocomotionUrgency.Walk;
                    young.jobs.StartJob(j, JobCondition.InterruptForced);
                }
                return;
            }
            int lane = LaneCells(current, young);
            Vector3 heading = current.pather?.Moving == true && current.pather.Destination.IsValid
                ? (current.pather.Destination.Cell - current.Position).ToVector3() : (youngExit - current.Position).ToVector3();
            heading.y = 0f;
            if (heading.sqrMagnitude < 1f) return;
            heading.Normalize();
            Vector3 perp = new Vector3(-heading.z, 0f, heading.x) * youngSide;
            // level with the giant and a few cells ahead, so it keeps walking rather than stopping each time it arrives
            IntVec3 want = (current.Position.ToVector3Shifted() + perp * lane + heading * 6f).ToIntVec3().ClampInsideMap(map);
            if (!CellFinder.TryFindRandomCellNear(want, map, 3, c => c.Standable(map) && c.DistanceTo(current.Position) >= lane - 2, out IntVec3 cell))
            {
                return;
            }
            if (cur != null && cur.def == JobDefOf.Goto && cur.targetA.Cell.DistanceTo(cell) < 3f) return;
            Job g = JobMaker.MakeJob(JobDefOf.Goto, cell);
            // a young is slower than the adult: it jogs to catch up when it has fallen well behind (live: 28 cells)
            g.locomotionUrgency = young.Position.DistanceTo(current.Position) > lane + 8 ? LocomotionUrgency.Jog : LocomotionUrgency.Walk;
            g.expiryInterval = 600;
            young.jobs.StartJob(g, JobCondition.InterruptForced);
        }

        public static int LaneCells(Pawn giant, Pawn y)
        {
            float g = giant?.ageTracker?.CurKindLifeStage?.bodyGraphicData?.drawSize.x ?? 15f;
            float k = y?.ageTracker?.CurKindLifeStage?.bodyGraphicData?.drawSize.x ?? 10f;
            return Mathf.CeilToInt(g / 2f + k / 4f + 2f);
        }

        private bool TryFindLane(Pawn giant, Pawn y, IntVec3 start, IntVec3 end, out IntVec3 ys, out IntVec3 ye)
        {
            ys = ye = IntVec3.Invalid;
            int lane = LaneCells(giant, y);
            Vector3 along = (end - start).ToVector3();
            along.y = 0f;
            if (along.sqrMagnitude < 1f)
            {
                return false;
            }
            along.Normalize();
            Vector3 perp = new Vector3(-along.z, 0f, along.x);
            TraverseParms tp = TraverseParms.For(TraverseMode.NoPassClosedDoors).WithFenceblocked(true);
            foreach (float side in Rand.Bool ? new[] { 1f, -1f } : new[] { -1f, 1f })
            {
                IntVec3 s0 = (start.ToVector3Shifted() + perp * side * lane).ToIntVec3().ClampInsideMap(map);
                IntVec3 e0 = (end.ToVector3Shifted() + perp * side * lane).ToIntVec3().ClampInsideMap(map);
                if (!CellFinder.TryFindRandomCellNear(s0, map, 2, c => c.Standable(map) && !c.Fogged(map)
                        && c.DistanceTo(start) >= lane - 1, out IntVec3 s1))
                {
                    continue;
                }
                if (!CellFinder.TryFindRandomCellNear(e0, map, 3, c => c.Standable(map), out IntVec3 e1))
                {
                    continue;
                }
                if (!map.reachability.CanReach(s1, e1, PathEndMode.OnCell, tp))
                {
                    continue;
                }
                ys = s1;
                ye = e1;
                return true;
            }
            return false;
        }

        // Start on one edge, end on the far one, with a line that passes the middle third of the map so the crossing
        // is seen from a camp near the centre, and both ends reachable on foot from each other.
        private bool TryFindStartAndEnd(out IntVec3 start, out IntVec3 end)
        {
            start = IntVec3.Invalid;
            end = IntVec3.Invalid;
            TraverseParms tp = TraverseParms.For(TraverseMode.NoPassClosedDoors).WithFenceblocked(true);
            for (int attempt = 0; attempt < 12; attempt++)
            {
                if (!CellFinder.TryFindRandomEdgeCellWith(c => c.Standable(map) && !c.Fogged(map) && !c.Roofed(map), map,
                    CellFinder.EdgeRoadChance_Ignore, out IntVec3 s))
                {
                    continue;
                }
                IntVec3 best = IntVec3.Invalid;
                float bestScore = -1f;
                for (int i = 0; i < 10; i++)
                {
                    if (!CellFinder.TryFindRandomEdgeCellWith(c => c.Standable(map) && !c.Roofed(map), map,
                        CellFinder.EdgeRoadChance_Ignore, out IntVec3 e))
                    {
                        continue;
                    }
                    float dist = e.DistanceTo(s);
                    if (dist < map.Size.x * 0.75f)
                    {
                        continue;
                    }
                    // distance from the map centre to the straight line s->e, as a share of the map
                    Vector3 a = s.ToVector3(), b = e.ToVector3(), c0 = map.Center.ToVector3();
                    float off = Vector3.Cross(b - a, c0 - a).magnitude / Mathf.Max(1f, (b - a).magnitude);
                    float score = dist - off * 2f;
                    if (off <= map.Size.x * 0.3f && score > bestScore && map.reachability.CanReach(s, e, PathEndMode.OnCell, tp))
                    {
                        best = e;
                        bestScore = score;
                    }
                }
                if (best.IsValid)
                {
                    start = s;
                    end = best;
                    return true;
                }
            }
            return false;
        }

        public string Describe()
        {
            int now = Find.TickManager.TicksGame;
            var sb = new StringBuilder();
            sb.Append("mites=").Append(mites.Count).Append(" crossings=").Append(crossings).Append(" next in ").Append(nextCrossingTick < 0 ? -1 : nextCrossingTick - now).Append(" ticks");
            if (current != null && current.Spawned)
            {
                sb.Append("; giant ").Append(current.ThingID).Append(" at ").Append(current.Position).Append(" job=")
                    .Append(current.CurJobDef?.defName ?? "none").Append(" moving=").Append(current.pather != null && current.pather.Moving)
                    .Append(" dest=").Append(current.pather?.Destination.Cell.ToString() ?? "-");
                if (young != null && young.Spawned && young.Map == map)
                {
                    sb.Append("; young ").Append(young.ThingID).Append(" at ").Append(young.Position).Append(" dist=")
                        .Append(young.Position.DistanceTo(current.Position).ToString("0.0")).Append(" lane=").Append(LaneCells(current, young));
                }
            }
            else
            {
                sb.Append("; no giant on the map");
            }
            return sb.ToString();
        }
    }

    // Called through the bridge (jawa/static_call): string in, string out.
    public static class RM_GiantProbe
    {
        public static string State(string _)
        {
            Map map = Find.CurrentMap;
            var comp = map?.GetComponent<RM_MapComponent_GiantCrossing>();
            return comp == null ? "no component" : comp.Describe();
        }

        public static string ForceCrossing(string _)
        {
            Map map = Find.CurrentMap;
            var comp = map?.GetComponent<RM_MapComponent_GiantCrossing>();
            if (comp == null) return "no component";
            bool ok = comp.TryStartCrossing(out string why);
            return (ok ? "started; " : "FAILED: " + why + "; ") + comp.Describe();
        }

        /// <summary>ST-12 check: a crossing that always brings a young on its own lane.</summary>
        public static string ForceCrossingWithYoung(string _)
        {
            Map map = Find.CurrentMap;
            var comp = map?.GetComponent<RM_MapComponent_GiantCrossing>();
            if (comp == null) return "no component";
            comp.forceYoung = true;
            bool ok = comp.TryStartCrossing(out string why);
            comp.forceYoung = false;
            return (ok ? "started; " : "FAILED: " + why + "; ") + comp.Describe();
        }
    }
}
