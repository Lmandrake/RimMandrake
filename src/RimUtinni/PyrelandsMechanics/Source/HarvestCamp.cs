using System.Collections.Generic;
using System.Text;
using RimMandrake.Pyrelands;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    /// <summary>
    /// The harvest camp. Once the fire has moved off, the bearer of the sacred fire kindles a hearth in the black near
    /// where the party lit (or, on a visit, near where it began to pick) and two hide windbreaks go up beside it.
    /// Harvesters who can carry no more wait at the hearth for the others. When the party goes it strikes the camp:
    /// the hides leave with it and the hearth is left cold, a ring of stones and ash that lasts a few days. The next
    /// burn's camp stands where that burn is, so the camps move with the fire.
    ///
    /// The hearth owns its own end: it looks at its party every 250 ticks and goes cold when the party is no longer
    /// harvesting (left, killed, turned to fight, or the switch went off). Nothing else has to remember to strike it.
    /// </summary>
    public class Building_RUT_HarvestHearth : Building
    {
        public const int CheckInterval = 250;

        private Lord lord;
        private int kindledTick = -1;
        private List<Thing> hides = new List<Thing>();

        public Lord Lord => lord;

        internal void Bind(Lord owner, List<Thing> windbreaks)
        {
            lord = owner;
            kindledTick = Find.TickManager.TicksGame;
            hides = windbreaks ?? new List<Thing>();
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_References.Look(ref lord, "lord");
            Scribe_Values.Look(ref kindledTick, "kindledTick", -1);
            Scribe_Collections.Look(ref hides, "hides", LookMode.Reference);
            if (Scribe.mode == LoadSaveMode.PostLoadInit && hides == null) hides = new List<Thing>();
        }

        protected override void Tick()
        {
            base.Tick();
            if (!Spawned || !this.IsHashIntervalTick(CheckInterval)) return;
            if (!PartyStillHarvesting()) { Strike(); return; }
            // A hide that could not go up when the hearth was kindled (something lay on its ground) goes up when it can.
            if (hides.Count < HarvestCamps.HideOffsets.Length) HarvestCamps.RaiseHides(Map, Position, hides);
        }

        internal bool PartyStillHarvesting()
        {
            if (!PyrelandsMechanicsSettings.harvestCampEnabled || !PyrelandsMechanicsGate.On) return false;
            if (lord == null || Map == null || !Map.lordManager.lords.Contains(lord)) return false;
            return lord.CurLordToil is LordToil_RUT_RiteHarvest && lord.ownedPawns.Count > 0;
        }

        /// <summary>The party goes: hides come down, the hearth is left cold.</summary>
        internal void Strike()
        {
            if (!Spawned) return;
            Map map = Map;
            IntVec3 at = Position;
            for (int i = 0; i < hides.Count; i++)
            {
                Thing h = hides[i];
                if (h != null && h.Spawned) h.Destroy(DestroyMode.Vanish);
            }
            hides.Clear();
            Destroy(DestroyMode.Vanish);
            ThingDef cold = PyrelandsMechanicsDefOf.RUT_ColdCamp;
            if (cold != null)
            {
                GenSpawn.Spawn(ThingMaker.MakeThing(cold), at, map, WipeMode.Vanish);
                FleckMaker.ThrowSmoke(at.ToVector3Shifted(), map, 1.2f);
            }
        }

        public override void Destroy(DestroyMode mode = DestroyMode.Vanish)
        {
            for (int i = 0; i < hides.Count; i++)
            {
                Thing h = hides[i];
                if (h != null && h.Spawned) h.Destroy(DestroyMode.Vanish);
            }
            hides.Clear();
            base.Destroy(mode);
        }

        public override string GetInspectString()
        {
            StringBuilder sb = new StringBuilder();
            string baseText = base.GetInspectString();
            if (!baseText.NullOrEmpty()) sb.AppendLine(baseText);
            Faction tribes = PyrelandsFactions.TribesOrNull();
            string ago = Mathf.Max(0, Find.TickManager.TicksGame - kindledTick).ToStringTicksToPeriod(allowSeconds: false);
            sb.AppendLine("RUT_HearthKindled".Translate(tribes != null ? tribes.Name : "the Tribes", ago));
            if (lord != null && lord.LordJob is LordJob_RUT_FireRite job)
            {
                if (job.FullSinceTick >= 0) sb.AppendLine("RUT_HearthAllLaden".Translate());
                else sb.AppendLine("RUT_HearthWaiting".Translate(job.FullCount(), lord.ownedPawns.Count));
            }
            return sb.ToString().TrimEndNewlines();
        }
    }

    /// <summary>What a struck camp leaves: cold stones and ash. It tells how long ago they went, and is gone in a few days.</summary>
    public class Building_RUT_ColdCamp : Building
    {
        private int struckTick = -1;

        public override void SpawnSetup(Map map, bool respawningAfterLoad)
        {
            base.SpawnSetup(map, respawningAfterLoad);
            if (!respawningAfterLoad && struckTick < 0) struckTick = Find.TickManager.TicksGame;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref struckTick, "struckTick", -1);
        }

        public override string GetInspectString()
        {
            StringBuilder sb = new StringBuilder();
            string baseText = base.GetInspectString();
            if (!baseText.NullOrEmpty()) sb.AppendLine(baseText);
            Faction tribes = PyrelandsFactions.TribesOrNull();
            string ago = Mathf.Max(0, Find.TickManager.TicksGame - struckTick).ToStringTicksToPeriod(allowSeconds: false);
            sb.AppendLine("RUT_ColdCampAge".Translate(tribes != null ? tribes.Name : "the Tribes", ago));
            return sb.ToString().TrimEndNewlines();
        }
    }

    internal static class HarvestCamps
    {
        public const float FireClearance = 4.9f;      // no flame this near the hearth's cell when it is chosen or kindled
        public const float MinFromOrigin = 2.5f;
        public const float MaxFromOrigin = 14.9f;
        public const float RestRadius = 2.9f;
        public const int KindleTicks = 300;
        public static readonly IntVec3[] HideOffsets = { new IntVec3(-1, 0, 1), new IntVec3(1, 0, 1) };

        internal static bool Enabled => PyrelandsMechanicsSettings.harvestCampEnabled && PyrelandsMechanicsGate.On
            && PyrelandsMechanicsDefOf.RUT_HarvestHearth != null && PyrelandsMechanicsDefOf.RUT_PitchCamp != null;

        /// <summary>A cell for the hearth: burned, bare, standable, with room for the two hides, no flame near, and
        /// as near the origin as such a cell is found.</summary>
        internal static bool TryFindCampCell(Map map, IntVec3 origin, Pawn bearer, out IntVec3 cell)
        {
            cell = IntVec3.Invalid;
            MapComponent_PyrelandsAshField ash = MapComponent_PyrelandsAshField.For(map);
            if (ash == null) return false;
            int n = GenRadial.NumCellsInRadius(MaxFromOrigin);
            for (int i = 0; i < n; i++)
            {
                IntVec3 d = GenRadial.RadialPattern[i];
                if (d.LengthHorizontalSquared < MinFromOrigin * MinFromOrigin) continue;
                IntVec3 c = origin + d;
                if (!GoodGround(map, ash, c)) continue;
                bool room = true;
                for (int k = 0; k < HideOffsets.Length && room; k++) room = GoodGround(map, ash, c + HideOffsets[k]);
                if (!room || !GoodGround(map, ash, c + IntVec3.South)) continue;
                if (TribesParty.FireNear(map, c, FireClearance)) continue;
                if (bearer != null && !bearer.CanReach(c, PathEndMode.Touch, Danger.Deadly)) continue;
                cell = c;
                return true;
            }
            return false;
        }

        private static bool GoodGround(Map map, MapComponent_PyrelandsAshField ash, IntVec3 c)
        {
            if (!c.InBounds(map) || c.DistanceToEdge(map) < 6 || !c.Standable(map) || c.Fogged(map)) return false;
            if (ash.BurnTickAt(c) < 0) return false;
            if (c.GetEdifice(map) != null || c.GetFirstItem(map) != null || c.GetPlant(map) != null) return false;
            if (c.GetFirstThing(map, ThingDefOf.Fire) != null) return false;
            if (PyrelandsMechanicsDefOf.RUT_ColdCamp != null && c.GetFirstThing(map, PyrelandsMechanicsDefOf.RUT_ColdCamp) != null) return false;   // not on an old camp
            TerrainDef t = c.GetTerrain(map);
            return t != null && !t.IsWater && t.passability != Traversability.Impassable;
        }

        /// <summary>Flame stands on the straight way from a to b: the walk there would go the long way round the burn.</summary>
        internal static bool FireBetween(Map map, IntVec3 a, IntVec3 b)
        {
            if (map == null || !a.InBounds(map) || !b.InBounds(map)) return false;
            foreach (IntVec3 c in GenSight.PointsOnLineOfSight(a, b))
            {
                if (!c.InBounds(map)) continue;
                if (c.GetFirstThing(map, ThingDefOf.Fire) != null) return true;
                for (int k = 0; k < 4; k++)
                {
                    IntVec3 n = c + GenAdj.CardinalDirections[k];
                    if (n.InBounds(map) && n.GetFirstThing(map, ThingDefOf.Fire) != null) return true;
                }
            }
            return false;
        }

        internal static bool StillGood(Map map, IntVec3 c)
        {
            MapComponent_PyrelandsAshField ash = MapComponent_PyrelandsAshField.For(map);
            return ash != null && GoodGround(map, ash, c) && !TribesParty.FireNear(map, c, FireClearance * 0.7f);
        }

        internal static Building_RUT_HarvestHearth Pitch(Lord lord, IntVec3 cell, Pawn by)
        {
            Map map = lord?.Map;
            if (map == null || !Enabled || !StillGood(map, cell)) return null;
            Building_RUT_HarvestHearth hearth = (Building_RUT_HarvestHearth)GenSpawn.Spawn(
                ThingMaker.MakeThing(PyrelandsMechanicsDefOf.RUT_HarvestHearth), cell, map, WipeMode.Vanish);
            List<Thing> hides = new List<Thing>();
            RaiseHides(map, cell, hides);
            hearth.Bind(lord, hides);
            FleckMaker.ThrowMicroSparks(cell.ToVector3Shifted(), map);
            FleckMaker.ThrowFireGlow(cell.ToVector3Shifted(), map, 1.2f);
            Faction tribes = PyrelandsFactions.TribesOrNull();
            Messages.Message("RUT_CampPitched".Translate(tribes != null ? tribes.Name : "The Tribes"), new LookTargets(hearth), MessageTypeDefOf.NeutralEvent, historical: false);
            Log.Message("[Deep Desert Tribes] harvest camp pitched at " + cell + " by " + (by != null ? by.LabelShort : "nobody") + " (hides " + hides.Count + ")");
            return hearth;
        }

        /// <summary>Raise each hide that does not stand yet. A pawn on the cell is no hindrance (review 022, F1: the
        /// bearer kindles from a cell beside the hearth, often a hide's own, and that hide never went up): a hide is
        /// walked through, and whoever stands there steps out on its next job.</summary>
        internal static void RaiseHides(Map map, IntVec3 hearthCell, List<Thing> hides)
        {
            ThingDef hideDef = PyrelandsMechanicsDefOf.RUT_HideWindbreak;
            if (map == null || hideDef == null || hides == null) return;
            hides.RemoveAll(h => h == null || !h.Spawned);
            for (int k = 0; k < HideOffsets.Length; k++)
            {
                IntVec3 c = hearthCell + HideOffsets[k];
                bool stands = false;
                for (int i = 0; i < hides.Count && !stands; i++) stands = hides[i].Position == c;
                if (stands || !c.InBounds(map) || !c.Standable(map) || c.GetEdifice(map) != null) continue;
                if (c.GetFirstThing(map, ThingDefOf.Fire) != null) continue;
                hides.Add(GenSpawn.Spawn(ThingMaker.MakeThing(hideDef), c, map, WipeMode.Vanish));
            }
        }

        internal static bool Bears(Pawn p)
        {
            return p?.health?.hediffSet != null && PyrelandsMechanicsDefOf.RUT_DaughterFlame != null
                && p.health.hediffSet.HasHediff(PyrelandsMechanicsDefOf.RUT_DaughterFlame);
        }

        internal static LordJob_RUT_FireRite JobOf(Pawn p)
        {
            return p?.GetLord()?.LordJob as LordJob_RUT_FireRite;
        }
    }

    /// <summary>The bearer of the sacred fire walks to the chosen cell and kindles the hearth from the brand.</summary>
    public class JobGiver_RUT_PitchCamp : ThinkNode_JobGiver
    {
        protected override Job TryGiveJob(Pawn pawn)
        {
            if (!HarvestCamps.Enabled || !HarvestCamps.Bears(pawn)) return null;
            LordJob_RUT_FireRite job = HarvestCamps.JobOf(pawn);
            if (job == null || job.Hearth != null || !job.CampCell.IsValid) return null;
            IntVec3 cell = job.CampCell;
            if (!HarvestCamps.StillGood(pawn.Map, cell) || !pawn.CanReach(cell, PathEndMode.Touch, Danger.Deadly)) return null;
            Job j = JobMaker.MakeJob(PyrelandsMechanicsDefOf.RUT_PitchCamp, cell);
            j.locomotionUrgency = LocomotionUrgency.Walk;
            return j;
        }
    }

    public class JobDriver_RUT_PitchCamp : JobDriver
    {
        public override bool TryMakePreToilReservations(bool errorOnFailed) => true;

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOn(() => !HarvestCamps.Enabled || HarvestCamps.JobOf(pawn) == null || HarvestCamps.JobOf(pawn).Hearth != null
                || !HarvestCamps.StillGood(Map, TargetLocA) || HarvestCamps.JobOf(pawn).CampCell != TargetLocA);
            yield return Toils_Goto.GotoCell(TargetIndex.A, PathEndMode.Touch);
            Toil kindle = Toils_General.Wait(HarvestCamps.KindleTicks, TargetIndex.A);
            kindle.WithProgressBarToilDelay(TargetIndex.A);
            kindle.tickAction = () =>
            {
                if (pawn.IsHashIntervalTick(40)) FleckMaker.ThrowMicroSparks(TargetLocA.ToVector3Shifted(), Map);
            };
            yield return kindle;
            yield return Toils_General.Do(() => HarvestCamps.JobOf(pawn)?.PitchCamp(pawn));
        }
    }

    /// <summary>A harvester that can carry no more waits at the hearth for the others.</summary>
    public class JobGiver_RUT_RestAtCamp : ThinkNode_JobGiver
    {
        protected override Job TryGiveJob(Pawn pawn)
        {
            Map map = pawn?.Map;
            if (map == null || !HarvestCamps.Enabled) return null;
            LordJob_RUT_FireRite job = HarvestCamps.JobOf(pawn);
            Thing hearth = job?.Hearth;
            if (hearth == null || !hearth.Spawned || !LordJob_RUT_FireRite.IsFull(pawn)) return null;
            if (TribesParty.FireNear(map, hearth.Position, HarvestCamps.RestRadius + 1f)) return null;   // flame came back: stay in the black instead
            IntVec3 h = hearth.Position;
            if (pawn.Position != h && pawn.Position.InHorDistOf(h, HarvestCamps.RestRadius)
                && pawn.Position.GetEdifice(map) == null && !TribesParty.FireNear(map, pawn.Position, 1.9f))
            {
                Job wait = JobMaker.MakeJob(JobDefOf.Wait);
                wait.expiryInterval = 500;
                wait.overrideFacing = Rot4.FromAngleFlat((h - pawn.Position).AngleFlat);
                return wait;
            }
            System.Predicate<IntVec3> seat = c => c != h && c.InBounds(map) && c.Standable(map) && c.InHorDistOf(h, HarvestCamps.RestRadius - 0.5f)
                && c.GetEdifice(map) == null && c.GetFirstPawn(map) == null && !TribesParty.FireNear(map, c, 1.9f);
            if (!CellFinder.TryFindRandomReachableNearbyCell(h, map, HarvestCamps.RestRadius, TraverseParms.For(pawn), seat, null, out IntVec3 cell)) return null;
            Job go = JobMaker.MakeJob(JobDefOf.Goto, cell);
            go.locomotionUrgency = LocomotionUrgency.Walk;
            go.expiryInterval = 1500;
            return go;
        }
    }
}
