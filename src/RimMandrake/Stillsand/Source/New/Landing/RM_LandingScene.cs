using System.Collections.Generic;
using System.Text;
using RimMandrake.CreatureBehaviors;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    // The first minutes (design): "a sound you feel in your teeth before you hear it: a long, low rumble, moving. A line
    // of sand lifts and falls, far out, travelling." The landing is the loudest thing that has happened here in years
    // and what lives under the sand felt it. Once per map, a little after the first player pawns stand on it, one
    // swimmer travels past them under the sand: near enough that its rumble is heard and its wake is seen, too far to
    // be a threat yet. It is fed first, so it passes; it is an ordinary wild swimmer afterwards.
    public class RM_MapComponent_LandingScene : MapComponent
    {
        // TUNED (first values, session 1). The rumble's sound falls to nothing at 45 cells from the camera.
        public const float PassRadius = 42f;      // the pass starts and ends this far from the party
        public const float HalfArcDegrees = 45f;  // so its nearest point is PassRadius*cos(45) = about 30 cells
        public const int DelayTicks = 420;        // after the first player pawn is seen on the map

        public const int MaxTries = 12;
        public const int RetryTicks = 600;

        private bool done;
        private int tries;
        private int firstSeenTick = -1;
        private Pawn passer;

        public RM_MapComponent_LandingScene(Map map) : base(map)
        {
        }

        /// <summary>review_004 SR4-1 (walk staging only, RM_WalkProbe.Hold "landing"): the map's own pass is not played; the walk
        /// scene starts the pass itself (RM_LandingProbe.ForcePass) when the camera reaches the landing's sign.</summary>
        public void MarkDone()
        {
            done = true;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref done, "landingSceneDone", false);
            Scribe_Values.Look(ref tries, "landingTries", 0);
            Scribe_Values.Look(ref firstSeenTick, "landingFirstSeenTick", -1);
            Scribe_References.Look(ref passer, "landingPasser");
        }

        public override void MapComponentTick()
        {
            if (done || Find.TickManager.TicksGame % 60 != 0 || !RM_MapComponent_GiantCrossing.IsStillsand(map))
            {
                return;
            }
            if (!RM_StillsandScope.LandingScene || !RM_StillsandScope.Swimmers)
            {
                // The scene belongs to the landing: switched off then, it is not played late after a switch-on.
                done = true;
                return;
            }
            if (!TryPartyCentre(out IntVec3 centre))
            {
                return;
            }
            int now = Find.TickManager.TicksGame;
            if (firstSeenTick < 0)
            {
                firstSeenTick = now;
                return;
            }
            if (now - firstSeenTick < DelayTicks)
            {
                return;
            }
            // review_003 L5: one failed try used to end the scene for good. It is tried again as the crew moves about.
            done = TryStartPass(centre, out string _) || ++tries >= MaxTries;
            if (!done) firstSeenTick = now - DelayTicks + RetryTicks;
        }

        private bool TryPartyCentre(out IntVec3 centre)
        {
            centre = IntVec3.Invalid;
            List<Pawn> list = map.mapPawns.FreeColonistsSpawned;
            if (list == null || list.Count == 0)
            {
                return false;
            }
            int x = 0, z = 0;
            for (int i = 0; i < list.Count; i++)
            {
                x += list[i].Position.x;
                z += list[i].Position.z;
            }
            centre = new IntVec3(x / list.Count, 0, z / list.Count);
            return true;
        }

        public bool TryStartPass(IntVec3 centre, out string why)
        {
            why = null;
            PawnKindDef kind = DefDatabase<PawnKindDef>.GetNamedSilentFail("RM_Vekka");
            RM_SandSwimExtension ext = kind?.race?.GetModExtension<RM_SandSwimExtension>();
            if (kind == null || ext == null)
            {
                why = "no RM_Vekka swimmer kind";
                return false;
            }
            float baseAngle = Rand.Range(0f, 360f);
            for (int i = 0; i < 72; i++)
            {
                float mid = baseAngle + i * 15f;
                float pass = PassRadius + (i / 24) * 6f;   // no room all the way round: the same pass a little further out
                IntVec3 from = Offset(centre, mid - HalfArcDegrees, pass);
                IntVec3 to = Offset(centre, mid + HalfArcDegrees, pass);
                if (!Good(from, ext) || !Good(to, ext) || !Good(Offset(centre, mid, pass * Mathf.Cos(HalfArcDegrees * Mathf.Deg2Rad)), ext))
                {
                    continue;
                }
                if (!map.reachability.CanReach(from, to, PathEndMode.OnCell, TraverseParms.For(TraverseMode.NoPassClosedDoors)))
                {
                    continue;
                }
                StartPasser(kind, from, to);
                return true;
            }
            // 0.2.0, firm sand is safe: swim ground is the deep sand only, and it seldom lies on that ring. The same pass
            // through whatever pool lies in hearing: two cells of one pool, far apart, the straight line between them all
            // swim ground and nowhere near the party.
            var pool = new List<IntVec3>();
            int reach = Mathf.RoundToInt(FarRadius);
            for (int dx = -reach; dx <= reach; dx += 2)
            {
                for (int dz = -reach; dz <= reach; dz += 2)
                {
                    IntVec3 c = new IntVec3(centre.x + dx, 0, centre.z + dz);
                    float d2 = dx * dx + dz * dz;
                    if (d2 >= NearRadius * NearRadius && d2 <= FarRadius * FarRadius && Good(c, ext)) pool.Add(c);
                }
            }
            for (int i = 0; i < 400 && pool.Count > 1; i++)
            {
                IntVec3 from = pool.RandomElement(), to = pool.RandomElement();
                if ((from - to).LengthHorizontalSquared < MinPassCells * MinPassCells
                    || !RM_MapComponent_SwimGroundPaths.SamePool(map, ext, from, to) || !ClearLine(from, to, centre, ext))
                {
                    continue;
                }
                StartPasser(kind, from, to);
                return true;
            }
            why = "no clear pass on swim ground around " + centre;
            return false;
        }

        public const float NearRadius = 22f, FarRadius = 56f, MinPassCells = 22f;

        private bool ClearLine(IntVec3 from, IntVec3 to, IntVec3 centre, RM_SandSwimExtension ext)
        {
            int n = Mathf.Max(Mathf.Abs(to.x - from.x), Mathf.Abs(to.z - from.z));
            for (int k = 0; k <= n; k++)
            {
                IntVec3 c = new IntVec3(from.x + Mathf.RoundToInt((to.x - from.x) * (float)k / n), 0, from.z + Mathf.RoundToInt((to.z - from.z) * (float)k / n));
                if (!Good(c, ext) || (c - centre).LengthHorizontalSquared < NearRadius * NearRadius) return false;
            }
            return true;
        }

        public string StartPassBetween(IntVec3 from, IntVec3 to)
        {
            PawnKindDef kind = DefDatabase<PawnKindDef>.GetNamedSilentFail("RM_Vekka");
            RM_SandSwimExtension ext = kind?.race?.GetModExtension<RM_SandSwimExtension>();
            if (kind == null || ext == null) return "no RM_Vekka swimmer kind";
            if (!Good(from, ext) || !Good(to, ext)) return "an end of the pass is not open swim ground";
            if (!RM_MapComponent_SwimGroundPaths.SamePool(map, ext, from, to)) return "the ends lie in two pools";
            StartPasser(kind, from, to);
            return null;
        }

        private void StartPasser(PawnKindDef kind, IntVec3 from, IntVec3 to)
        {
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(kind, null, PawnGenerationContext.NonPlayer, map.Tile));
            GenSpawn.Spawn(p, from, map, Rot4.Random);
            if (p.needs?.food != null)
            {
                p.needs.food.CurLevelPercentage = 1f;   // it passes; it does not come for them yet
            }
            Job job = JobMaker.MakeJob(JobDefOf.Goto, to);
            job.locomotionUrgency = LocomotionUrgency.Walk;
            job.expiryInterval = 6000;
            p.jobs.StartJob(job, JobCondition.InterruptForced);
            passer = p;
        }

        private IntVec3 Offset(IntVec3 c, float angleDeg, float radius)
        {
            float a = angleDeg * Mathf.Deg2Rad;
            return new IntVec3(c.x + Mathf.RoundToInt(Mathf.Sin(a) * radius), 0, c.z + Mathf.RoundToInt(Mathf.Cos(a) * radius));
        }

        private bool Good(IntVec3 c, RM_SandSwimExtension ext)
        {
            return c.InBounds(map) && c.Standable(map) && !c.Roofed(map) && RM_SandSwimUtility.IsSwimTerrain(c, map, ext);
        }

        public string Describe()
        {
            var sb = new StringBuilder();
            sb.Append("done=").Append(done).Append(" tries=").Append(tries).Append(" firstSeen=").Append(firstSeenTick);
            if (passer != null && passer.Spawned)
            {
                bool under = passer.GetComp<RM_CompSandSwim>()?.Submerged ?? false;
                sb.Append("; passer ").Append(passer.ThingID).Append(" at ").Append(passer.Position).Append(" submerged=").Append(under)
                    .Append(" job=").Append(passer.CurJobDef?.defName ?? "none").Append(" moving=").Append(passer.pather != null && passer.pather.Moving);
                if (TryPartyCentre(out IntVec3 c))
                {
                    sb.Append(" distToParty=").Append(passer.Position.DistanceTo(c).ToString("0"));
                }
            }
            return sb.ToString();
        }
    }

    public static class RM_LandingProbe
    {
        public static string State(string _)
        {
            var comp = Find.CurrentMap?.GetComponent<RM_MapComponent_LandingScene>();
            return comp == null ? "no component" : comp.Describe();
        }

        // "x,z" = the party's centre; blank = the colonists' own centre
        public static string ForcePass(string arg)
        {
            Map map = Find.CurrentMap;
            var comp = map?.GetComponent<RM_MapComponent_LandingScene>();
            if (comp == null) return "no component";
            IntVec3 c = map.Center;
            string[] parts = (arg ?? "").Split(',');
            if ((parts.Length == 2 || parts.Length == 6) && int.TryParse(parts[0].Trim(), out int x) && int.TryParse(parts[1].Trim(), out int z))
            {
                c = new IntVec3(x, 0, z);
            }
            else if (map.mapPawns.FreeColonistsSpawnedCount > 0)
            {
                c = map.mapPawns.FreeColonistsSpawned[0].Position;
            }
            if (parts.Length == 6 && int.TryParse(parts[2].Trim(), out int fx) && int.TryParse(parts[3].Trim(), out int fz)
                && int.TryParse(parts[4].Trim(), out int tx) && int.TryParse(parts[5].Trim(), out int tz)
                && int.TryParse(parts[0].Trim(), out int _) && int.TryParse(parts[1].Trim(), out int _))
            {
                // "x,z,fromX,fromZ,toX,toZ": the walk's pass, along its own lane of deep sand
                string no = comp.StartPassBetween(new IntVec3(fx, 0, fz), new IntVec3(tx, 0, tz));
                return (no == null ? "started; " : "FAILED: " + no + "; ") + comp.Describe();
            }
            bool ok = comp.TryStartPass(c, out string why);
            return (ok ? "started; " : "FAILED: " + why + "; ") + comp.Describe();
        }
    }
}
