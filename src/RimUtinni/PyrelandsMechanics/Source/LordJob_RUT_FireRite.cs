using System.Collections.Generic;
using RimMandrake.Pyrelands;
using RimWorld;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    /// <summary>
    /// A truce-bound party on the Pyrelands: walk to the place, light the grass there (the rite) or light nothing (the
    /// visit), work the black for scorch-fruit, walk off the map with it.
    ///
    ///   TRAVEL  vanilla LordJob_Travel's subgraph (it holds a group together and survives being shot at).
    ///   HARVEST LordToil_RUT_RiteHarvest: lights the line once, then the RUT_RiteHarvest duty; it also keeps the fruit
    ///           defence (a colonist picking in this scar is warned, then driven off).
    ///   EXIT    vanilla LordToil_ExitMap; what is in their inventories leaves with them.
    ///
    /// THE TRUCE. The party's faction is the hidden truce-bound one, neutral to the colony. An open attack (a
    /// colonist, mech or turret of the colony harms or tries to arrest a member, unless that member is driving that very
    /// colonist off the fruit) is seen by Trigger_RUT_OpenAttack on every toil; it only notes the fact, and LordJobTick
    /// hands the party to GameComponent_RUT_TribesTruce.Break on the next tick, outside the lord's signal handling.
    /// Fire, weather and animals are nobody's attack.
    /// </summary>
    public class LordJob_RUT_FireRite : LordJob
    {
        public const int WarnGraceTicks = 600;
        public const int ForgiveTicks = 2500;
        public const int DefenceCheckInterval = 30;
        public const int MaxDefenders = 2;
        public const int LetAloneTicks = 150;
        public const string FullMemo = "RUT_RiteAllFull";
        public const int FullCheckInterval = 250;
        public const int MinHarvestTicks = 7500;      // three hours in the black before "nothing left" can send them home
        public const int IdleChecksToLeave = 6;       // 1,500 ticks with no harvester picking

        private IntVec3 riteOrigin;
        private int harvestTicks;
        private bool lightsFire = true;
        private bool ignited;
        private int startTick = -1;
        private int harvestStartTick = -1;
        private int idleChecks;

        // Fruit defence: who was warned and when; who is being driven off; whose blows are still forgiven.
        private Dictionary<int, int> warnedAt = new Dictionary<int, int>();
        private List<int> driving = new List<int>();
        private Dictionary<int, int> forgivenUntil = new Dictionary<int, int>();
        private Dictionary<int, int> quietSince = new Dictionary<int, int>();   // not saved: a reload restarts the count

        private Thing pendingAttacker;
        private bool pendingBreak;
        private bool pendingSacrilege;

        // The harvest camp: the cell chosen for the hearth (the bearer walks there and kindles it), and the hearth.
        public const int CampRestTicks = 2500;
        public const int CampGatherCapTicks = 2500;   // the longest the hour waits for the last laden one to walk in
        public const float CampGatheredRadius = 4.9f;
        public const int CairnWarnInterval = 2500;
        private int ladenSinceTick = -1;              // every harvester carries its fill since this tick
        private int fullSinceTick = -1;               // ... and all of them have come in to the hearth: the hour runs from here
        private int lastCairnWarnTick = -99999;
        private bool campPitched;
        public const float CampNearOrigin = 16f;      // "near where the party lit": the hearth's cell is no farther from the origin
        public const int CampFarAfterTicks = 5000;    // ... unless no such ground has come free in this long: then anywhere in their scar
        private int campSoughtSince = -1;
        private List<int> spared = new List<int>();   // colonists they have beaten as much as they will: left alone from then on
        private List<int> pendingSpare = new List<int>();
        private IntVec3 campCell = IntVec3.Invalid;
        private Thing hearth;

        public LordJob_RUT_FireRite()
        {
        }

        public LordJob_RUT_FireRite(IntVec3 riteOrigin, int harvestTicks, bool lightsFire)
        {
            this.riteOrigin = riteOrigin;
            this.harvestTicks = harvestTicks;
            this.lightsFire = lightsFire;
        }

        public IntVec3 Origin => riteOrigin;
        public bool LightsFire => lightsFire;
        internal bool AlreadyIgnited => ignited;
        internal void MarkIgnited() => ignited = true;
        public int StartTick => startTick;
        public int WarnedCount => warnedAt.Count;
        public int DrivingCount => driving.Count;
        internal bool IsDriving(Pawn colonist) => colonist != null && driving.Contains(colonist.thingIDNumber);
        public int SparedCount => spared.Count;

        /// <summary>For the guard: a blow already swung when the drive ended is softened like the others.</summary>
        internal bool IsDrivingOrJustStopped(Pawn colonist)
        {
            if (colonist == null) return false;
            int id = colonist.thingIDNumber;
            if (driving.Contains(id)) return true;
            return forgivenUntil.TryGetValue(id, out int until) && until - Find.TickManager.TicksGame > ForgiveTicks - 120;
        }

        /// <summary>The guard held a blow back: this colonist has been beaten as much as they will beat anyone. The
        /// drive ends at the next defence check (not here, inside the blow) and they leave it alone from then on
        /// (review 022, F3: they went on swinging without effect for as long as it stayed).</summary>
        internal void NoteBlowWithheld(Pawn colonist)
        {
            if (colonist == null) return;
            int id = colonist.thingIDNumber;
            if (!spared.Contains(id) && !pendingSpare.Contains(id)) pendingSpare.Add(id);
        }
        public int LadenSinceTick => ladenSinceTick;
        public IntVec3 CampCell => campCell;
        public int FullSinceTick => fullSinceTick;
        public Thing Hearth => hearth != null && hearth.Spawned ? hearth : null;

        internal void PitchCamp(Pawn by)
        {
            if (Hearth != null || !campCell.IsValid) return;
            hearth = HarvestCamps.Pitch(lord, campCell, by);
            if (hearth == null) campCell = IntVec3.Invalid;   // the ground went bad: choose again
            else campPitched = true;
        }

        internal void StrikeCamp()
        {
            (Hearth as Building_RUT_HarvestHearth)?.Strike();
            hearth = null;
            campCell = IntVec3.Invalid;
        }

        public override void Cleanup()
        {
            base.Cleanup();
            StrikeCamp();
        }

        /// <summary>One camp a party: a cell is chosen once the fire has left room for it, and chosen again if fire
        /// comes back over it before the hearth is kindled.</summary>
        private void TickCamp()
        {
            if (!HarvestCamps.Enabled || Hearth != null) return;
            if (campPitched) return;                           // it was kindled and is gone: they do not pitch twice
            Pawn bearer = null;
            for (int i = 0; i < lord.ownedPawns.Count && bearer == null; i++)
            {
                if (HarvestCamps.Bears(lord.ownedPawns[i]) && lord.ownedPawns[i].Spawned) bearer = lord.ownedPawns[i];
            }
            if (bearer == null) { campCell = IntVec3.Invalid; return; }   // no sacred fire, no hearth
            if (campCell.IsValid && HarvestCamps.StillGood(Map, campCell) && bearer.CanReach(campCell, PathEndMode.Touch, Danger.Deadly)
                && (bearer.CurJobDef == PyrelandsMechanicsDefOf.RUT_PitchCamp || !HarvestCamps.FireBetween(Map, bearer.Position, campCell))) return;
            // Beside where they lit when the way there is open. When the burn stands between the bearer and that
            // ground, the hearth is kindled in the black near where the bearer stands, inside their own scar, instead of
            // after a walk round half the map (review 020, F9); and when there is no such ground yet, they wait.
            // Review 022, F2: "near the bearer" put a quick party's hearth 32-34 cells from where it lit, while the
            // ground at the origin still burned. They now wait for ground near the origin; only when none has come
            // free in two hours may the hearth stand anywhere in their scar.
            int now = Find.TickManager.TicksGame;
            if (campSoughtSince < 0) campSoughtSince = now;
            if (HarvestCamps.TryFindCampCell(Map, riteOrigin, bearer, out campCell) && !HarvestCamps.FireBetween(Map, bearer.Position, campCell)) return;
            if (HarvestCamps.TryFindCampCell(Map, bearer.Position, bearer, out campCell) && InScar(campCell)
                && (campCell.InHorDistOf(riteOrigin, CampNearOrigin) || now - campSoughtSince >= CampFarAfterTicks)
                && !HarvestCamps.FireBetween(Map, bearer.Position, campCell)) return;
            campCell = IntVec3.Invalid;
        }

        internal static bool IsFull(Pawn p)
        {
            ThingDef yieldDef = DefDatabase<ThingDef>.GetNamedSilentFail(JobGiver_RUT_HarvestScorchFruit.YieldDefName);
            if (yieldDef == null || p == null) return false;
            int carried = p.inventory?.innerContainer?.TotalStackCountOfDef(yieldDef) ?? 0;
            return RM_BurnKernel.RiteHarvestWanted(PyrelandsMechanicsSettings.fireRiteCarryPerPawn, carried) <= 0;
        }

        internal int FullCount()
        {
            int n = 0;
            for (int i = 0; i < lord.ownedPawns.Count; i++) if (IsFull(lord.ownedPawns[i])) n++;
            return n;
        }

        public override bool AddFleeToil => false;

        public override StateGraph CreateGraph()
        {
            StateGraph graph = new StateGraph();

            StateGraph travelGraph = graph.AttachSubgraph(new LordJob_Travel(riteOrigin).CreateGraph());
            LordToil travel = graph.StartingToil = travelGraph.StartingToil;

            LordToil_RUT_RiteHarvest rite = new LordToil_RUT_RiteHarvest(this);
            graph.AddToil(rite);

            LordToil_ExitMap exit = new LordToil_ExitMap(LocomotionUrgency.Walk, canDig: true);
            graph.AddToil(exit);

            Transition arrived = new Transition(travel, rite);
            arrived.AddSources(TravelToilsBut(travelGraph, travel));
            arrived.AddTrigger(new Trigger_Memo("TravelArrived"));
            arrived.AddTrigger(new Trigger_TicksPassed(PyrelandsTuning.FireRiteTravelTimeoutTicks));
            arrived.AddPostAction(new TransitionAction_EndAllJobs());
            graph.AddTransition(arrived);

            Transition finished = new Transition(rite, exit);
            finished.AddTrigger(new Trigger_TicksPassed(harvestTicks));
            finished.AddTrigger(new Trigger_Memo(FullMemo));   // every harvester carries its fill: they go home early
            finished.AddPostAction(new TransitionAction_EndAllJobs());
            graph.AddTransition(finished);

            // The watcher: never transitions (its trigger always answers false), it only notes an open attack.
            Transition watch = new Transition(travel, exit);
            watch.canMoveToSameState = true;   // before AddSource(exit): AddSource logs an error otherwise
            watch.AddSources(TravelToilsBut(travelGraph, travel));
            watch.AddSource(rite);
            watch.AddSource(exit);
            watch.AddTrigger(new Trigger_RUT_OpenAttack(this));
            graph.AddTransition(watch, highPriority: true);

            return graph;
        }

        private static List<LordToil> TravelToilsBut(StateGraph travelGraph, LordToil first)
        {
            List<LordToil> rest = new List<LordToil>();
            for (int i = 0; i < travelGraph.lordToils.Count; i++)
            {
                if (travelGraph.lordToils[i] != first) rest.Add(travelGraph.lordToils[i]);
            }
            return rest;
        }

        public override void Notify_AddedToLord()
        {
            if (startTick < 0) startTick = Find.TickManager.TicksGame;
        }

        public override void ExposeData()
        {
            Scribe_Values.Look(ref riteOrigin, "riteOrigin");
            Scribe_Values.Look(ref harvestTicks, "harvestTicks", 0);
            Scribe_Values.Look(ref lightsFire, "lightsFire", true);
            Scribe_Values.Look(ref ignited, "ignited", false);
            Scribe_Values.Look(ref startTick, "startTick", -1);
            Scribe_Values.Look(ref harvestStartTick, "harvestStartTick", -1);
            Scribe_Values.Look(ref idleChecks, "idleChecks", 0);
            Scribe_Collections.Look(ref warnedAt, "warnedAt", LookMode.Value, LookMode.Value);
            Scribe_Collections.Look(ref driving, "driving", LookMode.Value);
            Scribe_Collections.Look(ref forgivenUntil, "forgivenUntil", LookMode.Value, LookMode.Value);
            Scribe_Values.Look(ref campCell, "campCell", IntVec3.Invalid);
            Scribe_References.Look(ref hearth, "hearth");
            Scribe_Values.Look(ref fullSinceTick, "fullSinceTick", -1);
            Scribe_Values.Look(ref ladenSinceTick, "ladenSinceTick", -1);
            Scribe_Values.Look(ref campPitched, "campPitched", false);
            Scribe_Values.Look(ref campSoughtSince, "campSoughtSince", -1);
            Scribe_Values.Look(ref lastCairnWarnTick, "lastCairnWarnTick", -99999);
            Scribe_Collections.Look(ref spared, "spared", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                if (warnedAt == null) warnedAt = new Dictionary<int, int>();
                if (driving == null) driving = new List<int>();
                if (forgivenUntil == null) forgivenUntil = new Dictionary<int, int>();
                if (spared == null) spared = new List<int>();
            }
        }

        // ------------------------------------------------------------------ the truce

        /// <summary>Called by the watcher trigger for every harm or arrest attempt on a member.</summary>
        internal void NoteHarm(Pawn victim, Thing instigator)
        {
            if (pendingBreak || instigator == null || instigator.Faction != Faction.OfPlayer) return;
            if (instigator is Pawn ip)
            {
                if (ip.RaceProps.Animal) return;                       // never what an animal does
                if (ip.InMentalState) return;                          // a berserk colonist is not the colony's word
                if (IsForgiven(ip)) return;                            // it is defending itself from the fruit defence
            }
            pendingBreak = true;
            pendingAttacker = instigator;
        }

        private bool IsForgiven(Pawn offender)
        {
            int id = offender.thingIDNumber;
            if (driving.Contains(id)) return true;
            return forgivenUntil.TryGetValue(id, out int until) && until > Find.TickManager.TicksGame;
        }

        /// <summary>A deliberate player act (arrest attempt or capturing a member as a prisoner): always breaks the
        /// truce, regardless of whether any other colonist is currently forgiven from the fruit defence or in a mental
        /// state.</summary>
        internal void NotePlayerOffence(Thing attacker)
        {
            if (pendingBreak) return;
            pendingBreak = true;
            pendingAttacker = attacker;
        }

        /// <summary>A burn cairn was thrown down by the colony while this party stood on the map: that is an open attack.</summary>
        internal void NoteSacrilege(Thing attacker)
        {
            if (pendingBreak) return;
            pendingBreak = true;
            pendingSacrilege = true;
            pendingAttacker = attacker;
        }

        public override void LordJobTick()
        {
            if (pendingBreak)
            {
                pendingBreak = false;
                List<Pawn> party = new List<Pawn>(lord.ownedPawns);
                Thing attacker = pendingAttacker;
                pendingAttacker = null;
                bool sacrilege = pendingSacrilege;
                pendingSacrilege = false;
                GameComponent_RUT_TribesTruce.Instance?.Break(Map, party, attacker, sacrilege);
                return;
            }
            if (!(lord.CurLordToil is LordToil_RUT_RiteHarvest)) return;
            int now = Find.TickManager.TicksGame;
            if (now % DefenceCheckInterval == 0)
            {
                TickFruitDefence();
            }
            if (now % FullCheckInterval == 0) TickCamp();
            if (now % FullCheckInterval == 0 && driving.Count == 0)
            {
                if (harvestStartTick < 0) harvestStartTick = now;
                // Nobody picking at several checks running, once the burn has had time to bear: the scar is picked clean.
                idleChecks = AnyPicking() ? 0 : idleChecks + 1;
                bool pickedClean = now - harvestStartTick >= MinHarvestTicks && idleChecks >= IdleChecksToLeave;
                bool allFull = AllFull();
                // Laden, with a hearth burning: they sit at it an hour before they strike the camp and go.
                // Scorch-fruit is food: one who eats from the load is laden no longer, and the hour starts again.
                // The hour runs from when the last laden one has walked in to the hearth (review 021, N3: it ran from
                // "all laden", and "nobody picking" sent them home 1,500 ticks later, with the last ones still walking in).
                if (!allFull) { fullSinceTick = -1; ladenSinceTick = -1; }
                bool atCamp = allFull && Hearth != null && HarvestCamps.Enabled;
                if (atCamp)
                {
                    if (ladenSinceTick < 0) ladenSinceTick = now;
                    if (fullSinceTick < 0 && (AllAtHearth() || now - ladenSinceTick >= CampGatherCapTicks)) fullSinceTick = now;
                    if (fullSinceTick < 0 || now - fullSinceTick < CampRestTicks) allFull = false;
                }
                if (allFull || (pickedClean && !atCamp))
                {
                    lord.ReceiveMemo(FullMemo);
                }
            }
        }

        private bool AllAtHearth()
        {
            Thing h = Hearth;
            if (h == null) return false;
            for (int i = 0; i < lord.ownedPawns.Count; i++)
            {
                Pawn p = lord.ownedPawns[i];
                if (p.Downed || !p.Spawned) continue;
                if (!p.Position.InHorDistOf(h.Position, CampGatheredRadius)) return false;
            }
            return true;
        }

        /// <summary>A colonist is breaking a burn cairn while this party stands on the map: they say so and one of
        /// them walks over to watch. The truce breaks only if the cairn falls (review 021, N4).</summary>
        internal void NoteCairnBeaten(Thing cairn, Thing by)
        {
            int now = Find.TickManager.TicksGame;
            if (cairn == null || !cairn.Spawned || now - lastCairnWarnTick < CairnWarnInterval) return;
            lastCairnWarnTick = now;
            Pawn walker = lord.CurLordToil is LordToil_RUT_RiteHarvest ? NearestFreeHarvester(cairn.Position, null) : null;
            // The words promise a walker only when one comes.
            Messages.Message((walker != null ? "RUT_CairnBeatenWarn" : "RUT_CairnBeatenWarnNoWalker").Translate(lord.faction.Name, by != null ? by.LabelShort : "Someone"),
                new LookTargets(cairn), MessageTypeDefOf.ThreatSmall, historical: true);
            if (walker == null) return;
            Job go = JobMaker.MakeJob(JobDefOf.Goto, CellFinder.RandomClosewalkCellNear(cairn.Position, Map, 3));
            go.locomotionUrgency = LocomotionUrgency.Jog;
            go.expiryInterval = 1200;
            walker.jobs.StartJob(go, JobCondition.InterruptForced);
        }

        private bool AnyPicking()
        {
            for (int i = 0; i < lord.ownedPawns.Count; i++)
            {
                JobDef d = lord.ownedPawns[i].CurJobDef;
                if (d == JobDefOf.Harvest || d == JobDefOf.TakeInventory) return true;
            }
            return false;
        }

        private bool AllFull()
        {
            ThingDef yieldDef = DefDatabase<ThingDef>.GetNamedSilentFail(JobGiver_RUT_HarvestScorchFruit.YieldDefName);
            if (yieldDef == null || lord.ownedPawns.Count == 0) return false;
            for (int i = 0; i < lord.ownedPawns.Count; i++)
            {
                Pawn p = lord.ownedPawns[i];
                if (p.Downed) continue;
                int carried = p.inventory?.innerContainer?.TotalStackCountOfDef(yieldDef) ?? 0;
                if (RM_BurnKernel.RiteHarvestWanted(PyrelandsMechanicsSettings.fireRiteCarryPerPawn, carried) > 0) return false;
            }
            return true;
        }

        // ------------------------------------------------------------------ the fruit defence

        /// <summary>The scar this party is harvesting: ground within the harvest radius of its origin that has burned
        /// no earlier than a day before it came. Another burn is not theirs.</summary>
        internal bool InScar(IntVec3 c)
        {
            Map map = Map;
            if (map == null || !c.InBounds(map)) return false;
            if (!RM_BurnKernel.RiteHarvestInRange(c.x - riteOrigin.x, c.z - riteOrigin.z, PyrelandsTuning.FireRiteHarvestRadius)) return false;
            MapComponent_PyrelandsAshField ash = MapComponent_PyrelandsAshField.For(map);
            if (ash == null) return false;
            int bt = ash.BurnTickAt(c);
            return bt >= 0 && bt >= startTick - GenDate.TicksPerDay;
        }

        /// <summary>Ripe pods standing in this party's scar.</summary>
        internal int CountScarPods()
        {
            Map map = Map;
            ThingDef podDef = DefDatabase<ThingDef>.GetNamedSilentFail(JobGiver_RUT_HarvestScorchFruit.PlantDefName);
            if (map == null || podDef == null) return 0;
            List<Thing> pods = map.listerThings.ThingsOfDef(podDef);
            int n = 0;
            for (int i = 0; i < pods.Count; i++)
            {
                if (pods[i] is Plant p && p.HarvestableNow && InScar(p.Position)) n++;
            }
            return n;
        }

        private void TickFruitDefence()
        {
            Map map = Map;
            if (map == null) return;
            int now = Find.TickManager.TicksGame;

            if (!PyrelandsMechanicsSettings.fruitDefenceEnabled)
            {
                if (driving.Count > 0) { for (int i = driving.Count - 1; i >= 0; i--) StopDriving(driving[i], now); }
                return;
            }

            IReadOnlyList<Pawn> colony = map.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer);
            for (int i = pendingSpare.Count - 1; i >= 0; i--)
            {
                int id = pendingSpare[i];
                pendingSpare.RemoveAt(i);
                if (spared.Contains(id)) continue;
                spared.Add(id);
                if (!driving.Contains(id)) continue;
                StopDriving(id, now);
                Pawn who = FindColonyPawn(colony, id);
                if (who != null)
                {
                    Messages.Message("RUT_FruitDefenceSpared".Translate(who.LabelShort, lord.faction.Name), new LookTargets(who), MessageTypeDefOf.NeutralEvent, historical: true);
                }
            }
            for (int i = 0; i < colony.Count; i++)
            {
                Pawn p = colony[i];
                if (p == null || p.Dead || p.Downed || p.RaceProps.Animal) continue;
                int id = p.thingIDNumber;
                if (driving.Contains(id) || spared.Contains(id) || !IsPickingInScar(p)) continue;

                if (!warnedAt.TryGetValue(id, out int warned))
                {
                    warnedAt[id] = now;
                    Pawn walker = NearestFreeHarvester(p.Position, null);
                    Messages.Message("RUT_FruitDefenceWarn".Translate(p.LabelShort, lord.faction.Name), new LookTargets(p), MessageTypeDefOf.ThreatSmall, historical: true);
                    if (walker != null)
                    {
                        Job go = JobMaker.MakeJob(JobDefOf.Goto, CellFinder.RandomClosewalkCellNear(p.Position, map, 2));
                        go.locomotionUrgency = LocomotionUrgency.Walk;
                        go.expiryInterval = WarnGraceTicks;
                        walker.jobs.StartJob(go, JobCondition.InterruptForced);
                    }
                }
                else if (now - warned >= WarnGraceTicks)
                {
                    driving.Add(id);
                    Messages.Message("RUT_FruitDefenceDrive".Translate(p.LabelShort, lord.faction.Name), new LookTargets(p), MessageTypeDefOf.ThreatBig, historical: true);
                }
            }

            for (int i = driving.Count - 1; i >= 0; i--)
            {
                int id = driving[i];
                Pawn target = FindColonyPawn(colony, id);
                // "Until it leaves": off the scar, or it has let their fruit alone for LetAloneTicks (measured 2026-12-18: a
                // colonist 30 cells inside a 45-cell scar was beaten down long before it could walk out).
                bool picking = target != null && IsPickingInScar(target);
                if (picking) quietSince.Remove(id);
                else if (!quietSince.ContainsKey(id)) quietSince[id] = now;
                bool letAlone = !picking && now - quietSince[id] >= LetAloneTicks;
                if (target == null || target.Dead || target.Downed || !target.Spawned || !NearScar(target.Position) || letAlone)
                {
                    StopDriving(id, now);
                    continue;
                }
                int defenders = 0;
                List<Pawn> pawns = lord.ownedPawns;
                for (int j = 0; j < pawns.Count; j++)
                {
                    Job cur = pawns[j].CurJob;
                    if (cur != null && cur.def == JobDefOf.AttackMelee && cur.targetA.Thing == target) defenders++;
                }
                while (defenders < MaxDefenders)
                {
                    Pawn d = NearestFreeHarvester(target.Position, target);
                    if (d == null) break;
                    Job attack = JobMaker.MakeJob(JobDefOf.AttackMelee, target);
                    attack.expiryInterval = 900;
                    attack.checkOverrideOnExpire = true;
                    attack.killIncappedTarget = false;
                    attack.verbToUse = FruitDriveGuard.BluntVerb(d);   // the club head or the fist, never the spike
                    d.jobs.StartJob(attack, JobCondition.InterruptForced);
                    defenders++;
                }
            }
        }

        private void StopDriving(int id, int now)
        {
            driving.Remove(id);
            quietSince.Remove(id);
            forgivenUntil[id] = now + ForgiveTicks;
            List<Pawn> pawns = lord.ownedPawns;
            for (int j = 0; j < pawns.Count; j++)
            {
                Job cur = pawns[j].CurJob;
                if (cur != null && cur.def == JobDefOf.AttackMelee && cur.targetA.Thing != null && cur.targetA.Thing.thingIDNumber == id)
                {
                    pawns[j].jobs.EndCurrentJob(JobCondition.InterruptForced);
                }
            }
        }

        private static Pawn FindColonyPawn(IReadOnlyList<Pawn> colony, int id)
        {
            for (int i = 0; i < colony.Count; i++) if (colony[i].thingIDNumber == id) return colony[i];
            return null;
        }

        /// <summary>Left the scar = stands on ground that is not theirs and is at least 3 cells from any that is.</summary>
        private bool NearScar(IntVec3 c)
        {
            if (InScar(c)) return true;
            for (int i = 0; i < 29; i++)   // radius 3
            {
                if (InScar(c + GenRadial.RadialPattern[i])) return true;
            }
            return false;
        }

        private bool IsPickingInScar(Pawn p)
        {
            Job job = p.CurJob;
            if (job == null) return false;
            Thing t = job.targetA.Thing;
            if (t == null || !t.Spawned) return false;
            string def = t.def.defName;
            bool fruit = def == JobGiver_RUT_HarvestScorchFruit.PlantDefName || def == JobGiver_RUT_HarvestScorchFruit.YieldDefName;
            return fruit && InScar(t.Position);
        }

        private Pawn NearestFreeHarvester(IntVec3 to, Pawn attackTarget)
        {
            Pawn best = null;
            float bestDist = float.MaxValue;
            List<Pawn> pawns = lord.ownedPawns;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn h = pawns[i];
                if (h == null || !h.Spawned || h.Dead || h.Downed) continue;
                Job cur = h.CurJob;
                if (cur != null && cur.def == JobDefOf.AttackMelee) continue;
                if (attackTarget != null && !h.CanReach(attackTarget, PathEndMode.Touch, Danger.Deadly)) continue;
                float d = (h.Position - to).LengthHorizontalSquared;
                if (d < bestDist) { bestDist = d; best = h; }
            }
            return best;
        }
    }

    /// <summary>Sees an open attack on a party member and tells the lord job; never causes a transition.</summary>
    public class Trigger_RUT_OpenAttack : Trigger
    {
        private readonly LordJob_RUT_FireRite job;

        public Trigger_RUT_OpenAttack(LordJob_RUT_FireRite job)
        {
            this.job = job;
        }

        public override bool ActivateOn(Lord lord, TriggerSignal signal)
        {
            if (signal.type == TriggerSignalType.PawnDamaged)
            {
                if (signal.dinfo.Def != null && signal.dinfo.Def.ExternalViolenceFor(signal.Pawn))
                {
                    job.NoteHarm(signal.Pawn, signal.dinfo.Instigator);
                }
            }
            else if (signal.type == TriggerSignalType.PawnLost && signal.condition == PawnLostCondition.MadePrisoner)
            {
                if (signal.Pawn != null && signal.Pawn.HostFaction == Faction.OfPlayer)
                {
                    job.NotePlayerOffence(signal.dinfo.Instigator ?? Faction.OfPlayer.leader ?? (Thing)PawnsFinder.AllMaps_FreeColonistsSpawned.FirstOrFallback());
                }
            }
            else if (signal.type == TriggerSignalType.PawnLost && signal.dinfo.Instigator != null
                && (signal.condition == PawnLostCondition.Killed || signal.condition == PawnLostCondition.Incapped))
            {
                job.NoteHarm(signal.Pawn, signal.dinfo.Instigator);
            }
            else if (signal.type == TriggerSignalType.PawnArrestAttempted)
            {
                job.NotePlayerOffence(Faction.OfPlayer.leader ?? (Thing)PawnsFinder.AllMaps_FreeColonistsSpawned.FirstOrFallback());
            }
            return false;
        }
    }

    /// <summary>The rite proper: light it (once, and only the rite), then work it.</summary>
    public class LordToil_RUT_RiteHarvest : LordToil
    {
        private readonly LordJob_RUT_FireRite job;

        public LordToil_RUT_RiteHarvest(LordJob_RUT_FireRite job)
        {
            this.job = job;
        }

        public override IntVec3 FlagLoc => job.Origin;

        public override bool AllowSatisfyLongNeeds => false;

        public override void Init()
        {
            base.Init();
            if (job == null || job.AlreadyIgnited) return;
            job.MarkIgnited();
            MapComponent_BurnLine watch = MapComponent_BurnLine.For(Map);
            if (watch == null) return;
            // The burn they work bears their fruit even when another burn's pods hold the map cap: enough for every
            // harvester to fill up (5 a pod), and a few over.
            int podsWanted = lord.ownedPawns.Count * PyrelandsMechanicsSettings.fireRiteCarryPerPawn / 5 + 3;
            if (!job.LightsFire)
            {
                // A visit comes to a burn that may already be cold, its pods withheld by the map cap (review 020, F10: a
                // party stood among another burn's 35 pods and went home with 15 fruit). What this scar lacks opens now,
                // on its own burned ground; the rest is owed to whatever of it still burns.
                podsWanted -= job.CountScarPods();
                if (podsWanted > 0) podsWanted -= watch.BearRiteFruitNow(job.Origin, podsWanted, job.StartTick - GenDate.TicksPerDay);
                if (podsWanted < 3) podsWanted = 3;
            }
            watch.GrantRiteFruit(job.Origin, podsWanted);
            // The sacred fire carried home: rite or visit, one of them takes a brand from the burn.
            HediffComp_RUT_DaughterFlame.GiveTo(lord);
            if (!job.LightsFire) return;

            Pawn lead = LeadHarvester();
            IntVec3 at = lead != null ? lead.Position : job.Origin;
            // The burn cairn goes up (or takes another stone) where the line is lit, before the fire: stone does not burn.
            BurnCairns.RaiseOrAddStone(Map, at, tell: true);
            TribesCast.ShowLighting(lead, job.Origin);
            int lit = watch.IgniteRiteFront(at, lead);
            if (RM_BurnKernel.RiteRetryAtOrigin(lit, at == job.Origin))
            {
                watch.IgniteRiteFront(job.Origin, lead);
            }
        }

        public override void Cleanup()
        {
            base.Cleanup();
            job?.StrikeCamp();
        }

        public override void UpdateAllDuties()
        {
            List<Pawn> pawns = lord.ownedPawns;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn pawn = pawns[i];
                if (pawn?.mindState == null) continue;
                pawn.mindState.duty = new PawnDuty(PyrelandsMechanicsDefOf.RUT_RiteHarvest, job.Origin)
                {
                    focusSecond = job.Origin,
                    radius = PyrelandsTuning.FireRiteHarvestRadius,
                    wanderRadius = PyrelandsTuning.FireRiteWanderRadius,
                };
            }
        }

        private Pawn LeadHarvester()
        {
            List<Pawn> pawns = lord.ownedPawns;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn pawn = pawns[i];
                if (pawn != null && pawn.Spawned && !pawn.Dead && !pawn.Downed) return pawn;
            }
            return null;
        }
    }
}
