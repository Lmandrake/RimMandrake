using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.LeaningScrub
{
    // ════════════════════════════════════════════════════════════════════
    // LEANINGSCRUB_GPT_ENRICHMENT_1 part 2 — the runway bloom.
    //
    // "Canopy disturbance propagates across three floors: crustweevils
    // scatter, fuzzrunners bolt through stem tunnels, ribbonwhips sway,
    // dustflutters erupt, fly ~40 cells and land visibly (real 1.6 flight);
    // visslers shed twitching harvestable arms (RM_VisslerArm). No despawns."
    //
    // Driver: a MapComponent. Every SweepInterval ticks it looks for a
    // DISTURBER — a pawn moving on foot through a cell holding a non-tree
    // plant (the canopy) that is humanlike or at least minDisturberBodySize,
    // and is not itself a bloom species. A bloom then fires at that cell
    // unless another bloom went off nearby within the cooldown.
    //
    // Who answers, and how, is DATA: an RM_RunwayBloomExtension on the
    // animal's race ThingDef. Each response is staged by its own delayTicks,
    // so the floors go off in succession rather than all at once. Nothing is
    // ever despawned: scatterers and bolters run (vanilla Flee job),
    // eruptors run AND take off (RM_Flight.TryLaunch, real flight that lands
    // by itself when MaxFlightTime runs out), shedders drop their shed thing
    // beside them and run.
    //
    // LEANINGSCRUB_RUNWAY_BLOOM_VISUALS_1: ribbonwhips SWAY (no flee; held in
    // place and rocked side to side through the vanilla JitterHandler (the
    // same draw offset a hit uses), so no animation def or art is needed;
    // the surrik, the cast's one crust-swimmer, SURFACES: it leaves an exit
    // hole (RM_Filth_SurrikExitHole) where it broke out, then runs.
    // NOT here, a filed follow-up: arms drawing scavengers (which species
    // scavenge, and is an arm food?).
    // ════════════════════════════════════════════════════════════════════

    public enum RM_RunwayBloomResponse
    {
        Scatter,
        Bolt,
        Erupt,
        Shed,
        Sway,
        Surface,
    }

    public class RM_RunwayBloomExtension : DefModExtension
    {
        public RM_RunwayBloomResponse response = RM_RunwayBloomResponse.Scatter;
        // Ticks after the disturbance before this animal answers.
        public int delayTicks;
        // How far it runs (cells). For an eruptor this is the flee target;
        // the flight itself lasts MaxFlightTime.
        public int fleeDistance = 12;
        // Shed response only.
        public ThingDef shedThing;
        public int shedCount = 1;
        public float shedChance = 1f;
        // Sway response only: how long it rocks (ticks).
        public int swayTicks = 180;
        // Surface response only: the mark left where it broke out.
        public ThingDef exitFilth;
    }

    public class RM_MapComponent_RunwayBloom : MapComponent
    {
        // TUNED: once a second is fine-grained enough that a walker cannot
        // cross a bloom radius between sweeps.
        private const int SweepInterval = 60;
        // TUNED: a person, or an animal at least the size of a large dog.
        private const float MinDisturberBodySize = 1.0f;
        // TUNED: a bloom answers within a dozen cells of the disturbance.
        // TUNED: no second bloom within 15 cells for half an in-game hour, so
        // one walker sets off a wave rather than a strobe.

        // Transient: a pending answer lost to a save/load simply never fires,
        // which is indistinguishable from the animal not noticing.
        private readonly RM_CoatKernel.BloomState<Pawn> bloom = new RM_CoatKernel.BloomState<Pawn>();
        private readonly List<Pawn> tmpPawns = new List<Pawn>();
        // Swayers: pawn -> tick the sway ends. Transient, like pending.
        private readonly Dictionary<Pawn, int> swaying = new Dictionary<Pawn, int>();
        // RUNWAYBLOOM_FIX_SWAY_HOLD_OUTLIVES_ROCK: the hold job each swayer was given, so the sway's end ends exactly that
        // hold. Its expiryInterval alone ends it only at the first IsHashIntervalTick(expiryInterval) after
        // startTick + expiryInterval (decomp 1.6 Pawn_JobTracker), up to another swayTicks of standing frozen, unrocked.
        // The expiry stays as the backstop for a hold that outlives this transient table (save/load).
        private readonly Dictionary<Pawn, Job> holds = new Dictionary<Pawn, Job>();
        private readonly List<Pawn> tmpSway = new List<Pawn>();
        // TUNED: half a swing every 12 ticks; 0.2 cells decays to rest (0.018/tick) just before the next push.
        private const int SwayHalfPeriod = 12;
        private const float SwayDistance = 0.2f;

        public RM_MapComponent_RunwayBloom(Map map) : base(map)
        {
        }

        public override void MapComponentTick()
        {
            if (!RM_WindCalendar.On(RM_LeaningScrubSettings.runwayBloomEnabled))
            {
                bloom.Clear();
                if (swaying.Count > 0)
                {
                    tmpSway.Clear();
                    tmpSway.AddRange(swaying.Keys);
                    for (int i = 0; i < tmpSway.Count; i++)
                    {
                        EndSway(tmpSway[i]);
                    }
                    tmpSway.Clear();
                }
                return;
            }
            int now = Find.TickManager.TicksGame;
            RunPending(now);
            TickSway(now);
            if (now % SweepInterval != 0)
            {
                return;
            }
            bloom.DropOldRecent(now);
            tmpPawns.Clear();
            tmpPawns.AddRange(map.mapPawns.AllPawnsSpawned);
            for (int i = 0; i < tmpPawns.Count; i++)
            {
                Pawn p = tmpPawns[i];
                if (IsDisturber(p) && !OnCooldown(p.Position))
                {
                    Bloom(p.Position, now);
                }
            }
            tmpPawns.Clear();
        }

        private bool IsDisturber(Pawn p)
        {
            if (!p.Spawned || p.Dead || p.Downed || p.Flying || p.pather == null || !p.pather.Moving)
            {
                return false;
            }
            if (p.def.HasModExtension<RM_RunwayBloomExtension>())
            {
                return false;
            }
            if (!p.RaceProps.Humanlike && p.BodySize < MinDisturberBodySize)
            {
                return false;
            }
            Plant plant = p.Position.GetPlant(map);
            return plant != null && !plant.def.plant.IsTree;
        }

        private bool OnCooldown(IntVec3 c)
        {
            return bloom.OnCooldown(c.x, c.z);
        }

        private void Bloom(IntVec3 center, int now)
        {
            bloom.Remember(center.x, center.z, now);
            IReadOnlyList<Pawn> all = map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < all.Count; i++)
            {
                Pawn a = all[i];
                RM_RunwayBloomExtension ext = a.def.GetModExtension<RM_RunwayBloomExtension>();
                if (ext == null || a.Faction != null || a.Downed || a.Dead || a.InMentalState
                    || !RM_CoatKernel.InBloomRadius(a.Position.x, a.Position.z, center.x, center.z))
                {
                    continue;
                }
                bloom.Queue(RM_CoatKernel.AnswerTick(now, ext.delayTicks), a, center.x, center.z);
            }
        }

        private void RunPending(int now)
        {
            bloom.RunPending(now, (pawn, fx, fz) => Answer(pawn, new IntVec3(fx, 0, fz)));
        }

        private void Answer(Pawn a, IntVec3 from)
        {
            // A manhunting (mental-state) animal keeps its rage: a forced Flee/posture job would cancel it.
            if (a == null || !a.Spawned || a.Map != map || a.Dead || a.Downed || a.Faction != null || a.InMentalState)
            {
                return;
            }
            RM_RunwayBloomExtension ext = a.def.GetModExtension<RM_RunwayBloomExtension>();
            if (ext == null)
            {
                return;
            }
            if (ext.response == RM_RunwayBloomResponse.Sway)
            {
                StartSway(a, ext);
                return;
            }
            if (ext.response == RM_RunwayBloomResponse.Surface)
            {
                // LEANINGSCRUBFAUNA_BUILD_STUBBED_BEHAVIOURS: a crust-swimmer (CreatureBehaviors sand-swim kit) is
                // driven up out of the crust before it flees, so the bloom shows it. No comp (kit off for the race): no-op.
                // RUNWAYBLOOM_FIX_SWAY_HOLD_OUTLIVES_ROCK (second finding): the exit hole marks where it BROKE OUT, so only
                // a swimmer that was under the crust leaves one; one already up (ForceSurface only keeps it up), or the
                // kit off (sandSwimEnabled: CompTick has surfaced it), leaves none.
                RimMandrake.CreatureBehaviors.RM_CompSandSwim swim = a.TryGetComp<RimMandrake.CreatureBehaviors.RM_CompSandSwim>();
                bool wasUnder = swim != null && RimMandrake.CreatureBehaviors.RM_CreatureBehaviorsSettings.sandSwimEnabled
                    && swim.Submerged;
                swim?.ForceSurface();
                if (wasUnder && ext.exitFilth != null)
                {
                    FilthMaker.TryMakeFilth(a.Position, map, ext.exitFilth, 1);
                }
            }
            if (ext.response == RM_RunwayBloomResponse.Shed && ext.shedThing != null && Rand.Chance(ext.shedChance))
            {
                // The actual finite anatomical comp owns the loss, item, and saved per-part season clock.
                // Missing comp is not permission to manufacture infinite bait.
                a.TryGetComp<RM_CompNativeEcology>()?.ShedOne(a);
            }
            Job flee = FleeFrom(a, from, ext.fleeDistance);
            if (flee == null)
            {
                // Already fleeing (FleeFrom leaves a running Flee be): an eruptor still takes off.
                if (ext.response == RM_RunwayBloomResponse.Erupt && a.CurJob?.def == JobDefOf.Flee)
                {
                    RM_Flight.TryLaunch(a);
                }
                return;
            }
            a.jobs.StartJob(flee, JobCondition.InterruptForced);
            if (ext.response == RM_RunwayBloomResponse.Erupt)
            {
                RM_Flight.TryLaunch(a);
            }
        }

        // Pawn_DrawTracker.jitterer is private (RimSage 2026-10-03); read once by reflection, no Harmony needed.
        private static readonly System.Reflection.FieldInfo JitterField = typeof(Pawn_DrawTracker).GetField("jitterer",
            System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);

        private static JitterHandler Jitterer(Pawn p)
        {
            return p?.Drawer == null || JitterField == null ? null : JitterField.GetValue(p.Drawer) as JitterHandler;
        }

        private void StartSway(Pawn a, RM_RunwayBloomExtension ext)
        {
            int ticks = Mathf.Max(SwayHalfPeriod * 2, ext.swayTicks);
            swaying[a] = Find.TickManager.TicksGame + ticks;
            Job hold = JobMaker.MakeJob(JobDefOf.Wait_MaintainPosture);
            hold.expiryInterval = ticks;
            a.jobs.StartJob(hold, JobCondition.InterruptForced);
            holds[a] = hold;
        }

        // The sway is over (or the pawn is gone): forget it, and end its hold if that hold is still the pawn's job, so it
        // walks off as the rocking stops. A pawn that has moved on to another job (fled, was hunted) is left alone.
        private void EndSway(Pawn p)
        {
            swaying.Remove(p);
            if (p == null || !holds.TryGetValue(p, out Job hold))
            {
                return;
            }
            holds.Remove(p);
            if (p.Spawned && !p.Dead && p.jobs != null && p.CurJob == hold)
            {
                p.jobs.EndCurrentJob(JobCondition.Succeeded);
            }
        }

        private void TickSway(int now)
        {
            if (swaying.Count == 0 || now % SwayHalfPeriod != 0)
            {
                return;
            }
            tmpSway.Clear();
            tmpSway.AddRange(swaying.Keys);
            for (int i = 0; i < tmpSway.Count; i++)
            {
                Pawn p = tmpSway[i];
                if (p == null || !p.Spawned || p.Map != map || p.Dead || now >= swaying[p])
                {
                    EndSway(p);
                    continue;
                }
                // Alternate east and west: the ribbon leans one way, then the other.
                Jitterer(p)?.AddOffset(SwayDistance, (now / SwayHalfPeriod) % 2 == 0 ? 90f : 270f);
            }
            tmpSway.Clear();
        }

        /// <summary>Bridge proof (jawa/static_call "current"): fires a bloom at the first answering animal's cell and
        /// reports what answered after delays run: "SWAYING 1 UNDER 1 HOLES +1 ANSWERED 4" (UNDER: surfacers put under the
        /// crust first, the only ones that leave an exit hole). Needs bloom animals on the map.</summary>
        public static string ProofVisuals(Map map)
        {
            var comp = map?.GetComponent<RM_MapComponent_RunwayBloom>();
            if (comp == null)
            {
                return "REFUSED: no runway bloom component";
            }
            ThingDef hole = DefDatabase<ThingDef>.GetNamedSilentFail("RM_Filth_SurrikExitHole");
            int holesBefore = hole == null ? 0 : map.listerThings.ThingsOfDef(hole).Count;
            // Centre the bloom on a wild swayer that has a wild surfacer within the bloom radius: the first bloom animal in
            // spawn order is usually native fauna across the map, out of reach of the pair the proof spawned (LIVE
            // 2026-10-16: "SWAYING 0 HOLES +0 ANSWERED 9", nine natives answered, the spawned pair never queued).
            Pawn first = null;
            IReadOnlyList<Pawn> all = map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < all.Count && first == null; i++)
            {
                Pawn s = all[i];
                if (!IsWildBloomAnimal(s, RM_RunwayBloomResponse.Sway))
                {
                    continue;
                }
                for (int j = 0; j < all.Count; j++)
                {
                    Pawn u = all[j];
                    if (IsWildBloomAnimal(u, RM_RunwayBloomResponse.Surface)
                        && RM_CoatKernel.InBloomRadius(u.Position.x, u.Position.z, s.Position.x, s.Position.z))
                    {
                        first = s;
                        break;
                    }
                }
            }
            if (first == null)
            {
                return "REFUSED: no wild ribbonwhip with a wild surrik within the bloom radius (spawn the pair together)";
            }
            // Only a surfacer that was under the crust leaves a hole: put every wild surfacer in the bloom's reach under
            // first (the kit's own submerged hediff), so the row measures the break-out. UNDER 0 (kit off, no hediff):
            // the hole count proves nothing.
            int under = 0;
            for (int j = 0; j < all.Count; j++)
            {
                Pawn u = all[j];
                if (!IsWildBloomAnimal(u, RM_RunwayBloomResponse.Surface)
                    || !RM_CoatKernel.InBloomRadius(u.Position.x, u.Position.z, first.Position.x, first.Position.z))
                {
                    continue;
                }
                RimMandrake.CreatureBehaviors.RM_CompSandSwim swim = u.TryGetComp<RimMandrake.CreatureBehaviors.RM_CompSandSwim>();
                if (swim == null || !RimMandrake.CreatureBehaviors.RM_CreatureBehaviorsSettings.sandSwimEnabled
                    || swim.Ext?.submergedHediff == null || u.health == null)
                {
                    continue;
                }
                if (!swim.Submerged)
                {
                    u.health.AddHediff(HediffMaker.MakeHediff(swim.Ext.submergedHediff, u));
                }
                if (swim.Submerged)
                {
                    under++;
                }
            }
            int now = Find.TickManager.TicksGame;
            comp.Bloom(first.Position, now);
            int answered = comp.bloom.PendingTick.Count;
            comp.RunPending(now + 1000);
            int holesAfter = hole == null ? 0 : map.listerThings.ThingsOfDef(hole).Count;
            return "SWAYING " + comp.swaying.Count + " UNDER " + under + " HOLES +" + (holesAfter - holesBefore) + " ANSWERED " + answered;
        }

        /// <summary>SCRUB_BLOOM_FIX_MANHUNTER_GETS_SHY A1 (jawa/static_call "manhunter@x,z", a cleared pad): two wild
        /// RM_Crustweevil (Scatter, a walker: no flight is involved) 2 cells either side of the pad centre, one forced
        /// Manhunter; a bloom fires at the centre and its answers run at once. The calm control must take a Flee job (else
        /// UNMEASURED: no flee cell, the bloom proves nothing); the manhunter must keep its rage and no Flee. Both removed.</summary>
        public static string ProofManhunter(string arg)
        {
            RM_FireStampProof.ParseMode(arg, out IntVec3 at);
            Map map = Find.CurrentMap;
            var comp = map?.GetComponent<RM_MapComponent_RunwayBloom>();
            if (comp == null) return "UNMEASURED: no current map or no runway bloom component";
            if (!at.IsValid || !at.InBounds(map)) return "UNMEASURED: manhunter needs the cleared pad's centre (manhunter@x,z)";
            PawnKindDef kind = DefDatabase<PawnKindDef>.GetNamedSilentFail("RM_Crustweevil");
            if (kind == null) return "UNMEASURED: RM_Crustweevil is not loaded";
            IntVec3 a = at + new IntVec3(-2, 0, 0), b = at + new IntVec3(2, 0, 0);
            if (!a.InBounds(map) || !b.InBounds(map) || !a.Standable(map) || !b.Standable(map)) return "UNMEASURED: the pad cells beside " + at + " are not standable";
            Pawn calm = null, rage = null;
            try
            {
                calm = (Pawn)GenSpawn.Spawn(PawnGenerator.GeneratePawn(kind), a, map);
                rage = (Pawn)GenSpawn.Spawn(PawnGenerator.GeneratePawn(kind), b, map);
                if (!rage.mindState.mentalStateHandler.TryStartMentalState(MentalStateDefOf.Manhunter, "bloom proof", forced: true))
                    return "UNMEASURED: the manhunter state did not start on the test animal";
                int now = Find.TickManager.TicksGame;
                comp.Bloom(at, now);
                comp.RunPending(now + 1000);
                string st = string.Format("calmJob={0} rageState={1} rageJob={2}", calm.CurJobDef?.defName ?? "none",
                    rage.MentalStateDef?.defName ?? "none", rage.CurJobDef?.defName ?? "none");
                if (calm.CurJobDef != JobDefOf.Flee) return "UNMEASURED: the calm control did not flee (no flee cell?), the bloom proves nothing " + st;
                if (rage.MentalStateDef != MentalStateDefOf.Manhunter) return "FAIL: the bloom cancelled the manhunter's rage " + st;
                if (rage.CurJobDef == JobDefOf.Flee) return "FAIL: the manhunter was ordered to flee " + st;
                return "PASS " + st;
            }
            finally
            {
                if (calm != null && !calm.Destroyed) calm.Destroy();
                if (rage != null && !rage.Destroyed) rage.Destroy();
            }
        }

        private static bool IsWildBloomAnimal(Pawn p, RM_RunwayBloomResponse response)
        {
            RM_RunwayBloomExtension ext = p?.def.GetModExtension<RM_RunwayBloomExtension>();
            return ext != null && ext.response == response && p.Faction == null && !p.Dead && !p.Downed;
        }

        private Job FleeFrom(Pawn a, IntVec3 from, int distance)
        {
            if (a.CurJob != null && a.CurJob.def == JobDefOf.Flee)
            {
                return null; // already running; leave it be
            }
            // CellFinderLoose.GetFleeDest wants threat Things; the disturbance
            // is a cell, so pick directly: RCellFinder.TryFindDirectFleeDestination
            // takes the root to flee FROM.
            if (!RCellFinder.TryFindDirectFleeDestination(from, distance, a, out IntVec3 dest) || dest == a.Position)
            {
                return null;
            }
            Job job = JobMaker.MakeJob(JobDefOf.Flee, dest);
            job.locomotionUrgency = LocomotionUrgency.Sprint;
            return job;
        }
    }
}
