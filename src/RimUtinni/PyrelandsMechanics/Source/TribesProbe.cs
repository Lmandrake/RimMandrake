using System.Collections.Generic;
using System.Text;
using RimMandrake.Pyrelands;
using RimWorld;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    /// <summary>Test hooks for live checks (jawa/static_call). They change nothing a player could not see happen.</summary>
    public static class RUT_TribesProbe
    {
        /// <summary>Send the rite now towards cell "x,z" of the current map, skipping only the fraction roll.</summary>
        public static string ForceRite(string cell)
        {
            return Force(cell, true);
        }

        /// <summary>Send the visit now towards cell "x,z" (blank: the burn's centre).</summary>
        public static string ForceVisit(string cell)
        {
            return Force(cell, false);
        }

        private static string Force(string cell, bool lights)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "error=no map";
            IntVec3 c = IntVec3.Invalid;
            string[] p = (cell ?? "").Split(',');
            if (p.Length == 2 && int.TryParse(p[0].Trim(), out int x) && int.TryParse(p[1].Trim(), out int z)) c = new IntVec3(x, 0, z);
            else if (!lights) c = MapComponent_BurnLine.For(map)?.BurnCenter ?? IntVec3.Invalid;
            if (!c.IsValid || !c.InBounds(map)) return "error=cell must be x,z in bounds";
            string why = TribesParty.Refusal(map);
            if (why != null) return "sent=False;refusal=" + why;
            bool ok = TribesParty.Send(map, c, lights, out List<Pawn> party);
            return "sent=" + ok + ";count=" + (party?.Count ?? 0) + ";" + State(" ");
        }

        /// <summary>The party, the truce and the factions on the current map, as one line.</summary>
        public static string State(string unused)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "error=no map";
            StringBuilder sb = new StringBuilder();
            Faction tribes = PyrelandsFactions.TribesOrNull();
            Faction truce = Find.FactionManager.FirstFactionOfDef(PyrelandsMechanicsDefOf.RUT_TribesTruceBound);
            GameComponent_RUT_TribesTruce g = GameComponent_RUT_TribesTruce.Instance;
            sb.Append("now=").Append(Find.TickManager.TicksGame).Append(";cast=").Append(TribesCast.Name);
            sb.Append(";sacred=").Append(PyrelandsFactions.IsSacredGround(map));
            sb.Append(";tribes=").Append(tribes == null ? "null" : tribes.Name + "/" + tribes.RelationKindWith(Faction.OfPlayer));
            sb.Append(";truceFaction=").Append(truce == null ? "null" : truce.Name + "/" + truce.RelationKindWith(Faction.OfPlayer) + "/hidden=" + truce.Hidden);
            sb.Append(";grudge=").Append(g != null && g.GrudgeHeld).Append(";grudgeUntil=").Append(g?.GrudgeUntilTick ?? -1).Append(";broken=").Append(g?.TrucesBroken ?? 0);
            sb.Append(";fires=").Append(map.listerThings.ThingsOfDef(ThingDefOf.Fire).Count);
            int queued = 0;
            foreach (QueuedIncident qi in Find.Storyteller.incidentQueue)
            {
                if (qi.FiringIncident?.def == IncidentDefOf.RaidEnemy && qi.FiringIncident.parms?.faction == tribes) queued++;
            }
            sb.Append(";raidsQueued=").Append(queued);
            sb.Append(";driveSoftened=").Append(FruitDriveGuard.softened).Append(";driveWithheld=").Append(FruitDriveGuard.withheld);
            List<Lord> lords = map.lordManager.lords;
            for (int i = 0; i < lords.Count; i++)
            {
                Lord lord = lords[i];
                if (lord.faction != tribes && lord.faction != truce) continue;
                sb.Append("|lord=").Append(lord.LordJob.GetType().Name).Append(";toil=").Append(lord.CurLordToil?.GetType().Name)
                  .Append(";faction=").Append(lord.faction.def.defName).Append(";pawns=").Append(lord.ownedPawns.Count);
                if (lord.LordJob is LordJob_RUT_FireRite rite)
                {
                    sb.Append(";origin=").Append(rite.Origin.x).Append(",").Append(rite.Origin.z).Append(";lights=").Append(rite.LightsFire)
                      .Append(";ignited=").Append(rite.AlreadyIgnited).Append(";start=").Append(rite.StartTick)
                      .Append(";warned=").Append(rite.WarnedCount).Append(";driving=").Append(rite.DrivingCount).Append(";spared=").Append(rite.SparedCount);
                }
                for (int j = 0; j < lord.ownedPawns.Count; j++)
                {
                    Pawn p = lord.ownedPawns[j];
                    ThingDef yield = DefDatabase<ThingDef>.GetNamedSilentFail(JobGiver_RUT_HarvestScorchFruit.YieldDefName);
                    int fruit = yield == null ? 0 : (p.inventory?.innerContainer?.TotalStackCountOfDef(yield) ?? 0);
                    MapComponent_PyrelandsAshField ash = MapComponent_PyrelandsAshField.For(map);
                    sb.Append("|pawn=").Append(p.ThingID).Append(";at=").Append(p.Position.x).Append(",").Append(p.Position.z)
                      .Append(";job=").Append(p.CurJobDef?.defName ?? "none").Append(";fruit=").Append(fruit)
                      .Append(";onFire=").Append(p.IsBurning()).Append(";hp=").Append(p.health.summaryHealth.SummaryHealthPercent.ToString("0.00"))
                      .Append(";burned=").Append(ash != null && ash.BurnTickAt(p.Position) >= 0)
                      .Append(";kind=").Append(p.kindDef?.defName ?? "none").Append(";xeno=").Append(p.genes?.Xenotype?.defName ?? "none")
                      .Append(";weapon=").Append(p.equipment?.Primary?.def.defName ?? "none");
                }
            }
            return sb.ToString();
        }

        /// <summary>Scorch-fruit census around the first rite party: pods, ripe pods, loose fruit, and why a harvester idles.</summary>
        public static string Pods(string unused)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "error=no map";
            ThingDef plantDef = DefDatabase<ThingDef>.GetNamedSilentFail(JobGiver_RUT_HarvestScorchFruit.PlantDefName);
            ThingDef yieldDef = DefDatabase<ThingDef>.GetNamedSilentFail(JobGiver_RUT_HarvestScorchFruit.YieldDefName);
            if (plantDef == null || yieldDef == null) return "error=defs missing";
            StringBuilder sb = new StringBuilder();
            List<Thing> pods = map.listerThings.ThingsOfDef(plantDef);
            List<Thing> loose = map.listerThings.ThingsOfDef(yieldDef);
            MapComponent_PyrelandsAshField ash = MapComponent_PyrelandsAshField.For(map);
            int burnedCells = 0;
            if (ash != null) foreach (IntVec3 c in map.AllCells) if (ash.BurnTickAt(c) >= 0) burnedCells++;
            sb.Append("now=").Append(Find.TickManager.TicksGame).Append(";pods=").Append(pods.Count).Append(";loose=").Append(loose.Count)
              .Append(";burnedCells=").Append(burnedCells).Append(";riteFruitLeft=").Append(MapComponent_BurnLine.For(map)?.RiteFruitLeft ?? -1).Append(";ash=").Append(ash != null);
            List<Lord> lords = map.lordManager.lords;
            for (int i = 0; i < lords.Count; i++)
            {
                if (!(lords[i].LordJob is LordJob_RUT_FireRite rite)) continue;
                IntVec3 o = rite.Origin;
                float r = PyrelandsTuning.FireRiteHarvestRadius;
                Pawn h = lords[i].ownedPawns.Count > 0 ? lords[i].ownedPawns[0] : null;
                int ripe = 0, inRange = 0, onFire = 0, reach = 0, reserve = 0, inScar = 0;
                float nearest = 9999f; string nearestInfo = "none";
                for (int j = 0; j < pods.Count; j++)
                {
                    Plant pl = pods[j] as Plant;
                    if (pl == null) continue;
                    bool rg = RM_BurnKernel.RiteHarvestInRange(pl.Position.x - o.x, pl.Position.z - o.z, r);
                    if (pl.HarvestableNow) ripe++;
                    if (rg) inRange++;
                    if (rite.InScar(pl.Position)) inScar++;
                    if (pl.Position.GetFirstThing(map, ThingDefOf.Fire) != null) onFire++;
                    if (h != null && h.CanReach(pl, Verse.AI.PathEndMode.Touch, Danger.Deadly)) reach++;
                    if (h != null && h.CanReserve(pl)) reserve++;
                    float d = pl.Position.DistanceTo(o);
                    if (d < nearest) { nearest = d; nearestInfo = pl.Position.x + "," + pl.Position.z + "/growth=" + pl.Growth.ToString("0.00") + "/ripe=" + pl.HarvestableNow + "/stage=" + pl.LifeStage; }
                }
                sb.Append("|rite origin=").Append(o.x).Append(",").Append(o.z).Append(";radius=").Append(r).Append(";ripe=").Append(ripe)
                  .Append(";inRange=").Append(inRange).Append(";inScar=").Append(inScar).Append(";podOnFire=").Append(onFire)
                  .Append(";reachable=").Append(reach).Append(";reservable=").Append(reserve)
                  .Append(";nearestToOrigin=").Append(nearest.ToString("0")).Append("@").Append(nearestInfo)
                  .Append(";originBurnTick=").Append(ash?.BurnTickAt(o) ?? -9).Append(";carryPerPawn=").Append(PyrelandsMechanicsSettings.fireRiteCarryPerPawn);
                for (int j = 0; j < lords[i].ownedPawns.Count; j++)
                {
                    Pawn p = lords[i].ownedPawns[j];
                    sb.Append("|pawn=").Append(p.ThingID).Append(";at=").Append(p.Position.x).Append(",").Append(p.Position.z)
                      .Append(";duty=").Append(p.mindState?.duty?.def?.defName ?? "none").Append(";job=").Append(p.CurJob?.ToString() ?? "none")
                      .Append(";burnTick=").Append(ash?.BurnTickAt(p.Position) ?? -9).Append(";fireNear=").Append(TribesParty.FireNear(map, p.Position, 3.5f))
                      .Append(";lastGiver=").Append(p.jobs?.curJob?.jobGiver?.GetType().Name ?? "none");
                    Thing tgt = p.CurJob?.targetA.Thing;
                    if (tgt != null && tgt.Spawned)
                    {
                        sb.Append(";target=").Append(tgt.Position.x).Append(",").Append(tgt.Position.z).Append(";dist=").Append(p.Position.DistanceTo(tgt.Position).ToString("0"))
                          .Append(";targetFireNear=").Append(TribesParty.FireNear(map, tgt.Position, 3.5f)).Append(";toil=").Append(p.jobs?.curDriver?.CurToilIndex ?? -1);
                    }
                }
            }
            return sb.ToString();
        }

        /// <summary>"on"/"off": vanilla's own per-pawn job log (Pawn_JobTracker.debugLog) for every party member.</summary>
        public static string TraceJobs(string onOff)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "error=no map";
            bool on = (onOff ?? "").Trim() == "on";
            int n = 0;
            foreach (Lord lord in map.lordManager.lords)
            {
                if (!(lord.LordJob is LordJob_RUT_FireRite)) continue;
                foreach (Pawn p in lord.ownedPawns) { p.jobs.debugLog = on; n++; }
            }
            return "traced=" + n + ";on=" + on;
        }

        /// <summary>The last 8 entries of the history archive (letters and historical messages), newest last.</summary>
        public static string Archive(string unused)
        {
            List<IArchivable> all = Find.Archive.ArchivablesListForReading;
            StringBuilder sb = new StringBuilder("archive=" + all.Count);
            for (int i = System.Math.Max(0, all.Count - 8); i < all.Count; i++)
            {
                IArchivable a = all[i];
                sb.Append("|t=").Append(a.CreatedTicksGame).Append(";").Append(a.GetType().Name).Append(";").Append(a.ArchivedLabel).Append(" :: ").Append((a.ArchivedTooltip ?? "").Replace("\n", " "));
            }
            return sb.ToString();
        }

        /// <summary>"rotting" or "dessicated": age every Tusken corpse on the map to that stage (a look check).</summary>
        public static string RotCorpses(string stage)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "error=no map";
            bool bones = (stage ?? "").Trim() == "dessicated";
            int n = 0;
            foreach (Thing t in map.listerThings.ThingsInGroup(ThingRequestGroup.Corpse))
            {
                Corpse c = t as Corpse;
                if (c?.InnerPawn?.genes?.Xenotype == null || c.InnerPawn.genes.Xenotype != TribesCast.Xenotype) continue;
                CompRottable rot = c.TryGetComp<CompRottable>();
                if (rot == null) continue;
                rot.RotProgress = (bones ? rot.PropsRot.TicksToDessicated : rot.PropsRot.TicksToRotStart) + 10;
                c.InnerPawn.Drawer?.renderer?.SetAllGraphicsDirty();
                n++;
            }
            return "corpses=" + n + ";stage=" + (bones ? "dessicated" : "rotting");
        }

        /// <summary>One line on the whole current map for a long watch: weather, fire, burned share by age, grass, bare
        /// ground, pods, animals.</summary>
        public static string MapCensus(string unused)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "error=no map";
            int now = Find.TickManager.TicksGame;
            MapComponent_PyrelandsAshField ash = MapComponent_PyrelandsAshField.For(map);
            int bareAshed = 0; int open = 0, bare = 0, grass = 0, grassHalf = 0, burnedDay = 0, burned3 = 0, burnedEver = 0, bareOld = 0;
            foreach (IntVec3 c in map.AllCells)
            {
                TerrainDef t = c.GetTerrain(map);
                if (t == null || t.fertility <= 0f || c.GetEdifice(map) != null || c.Roofed(map)) continue;
                open++;
                Plant pl = c.GetPlant(map);
                if (pl == null) { bare++; if (c.GetSandDepth(map) >= 0.2f) bareAshed++; }
                else if (!pl.def.plant.IsTree) { grass++; if (pl.Growth >= 0.5f) grassHalf++; }
                int bt = ash?.BurnTickAt(c) ?? -1;
                if (bt >= 0)
                {
                    burnedEver++;
                    int age = now - bt;
                    if (age <= GenDate.TicksPerDay) burnedDay++;
                    if (age <= 3 * GenDate.TicksPerDay) burned3++;
                    if (pl == null && age > 5 * GenDate.TicksPerDay) bareOld++;
                }
            }
            Dictionary<string, int> animals = new Dictionary<string, int>();
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                if (!p.RaceProps.Animal) continue;
                animals.TryGetValue(p.def.defName, out int n); animals[p.def.defName] = n + 1;
            }
            StringBuilder sb = new StringBuilder();
            sb.Append("now=").Append(now).Append(";day=").Append((now / 60000f).ToString("0.00")).Append(";weather=").Append(map.weatherManager.curWeather.defName)
              .Append(";fires=").Append(map.listerThings.ThingsOfDef(ThingDefOf.Fire).Count).Append(";open=").Append(open)
              .Append(";bare=").Append(bare).Append(";bareAsh02=").Append(bareAshed).Append(";grass=").Append(grass).Append(";grassHalf=").Append(grassHalf)
              .Append(";burned1d=").Append(burnedDay).Append(";burned3d=").Append(burned3).Append(";burnedEver=").Append(burnedEver).Append(";bareBurnedOver5d=").Append(bareOld);
            ThingDef pod = DefDatabase<ThingDef>.GetNamedSilentFail(JobGiver_RUT_HarvestScorchFruit.PlantDefName);
            sb.Append(";pods=").Append(pod == null ? 0 : map.listerThings.ThingsOfDef(pod).Count).Append(";animals=");
            foreach (KeyValuePair<string, int> kv in animals) sb.Append(kv.Key).Append(":").Append(kv.Value).Append(",");
            return sb.ToString();
        }

        /// <summary>Every burn cairn on the current map: "n=2 | x,z burns=3 size=mid hp=260/260 :: inspect text | ...; next=TICK now=TICK".</summary>
        /// <summary>The harvest camp of every party on the map: chosen cell, hearth, hides, who is full, who rests at it; and the cold camps.</summary>
        public static string Camp(string unused)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "error=no map";
            var sb = new System.Text.StringBuilder("enabled=" + HarvestCamps.Enabled);
            foreach (Verse.AI.Group.Lord lord in map.lordManager.lords)
            {
                if (!(lord.LordJob is LordJob_RUT_FireRite job)) continue;
                Thing h = job.Hearth;
                sb.Append(" | lord=").Append(lord.loadID).Append(" toil=").Append(lord.CurLordToil?.GetType().Name).Append(" cell=").Append(job.CampCell.IsValid ? job.CampCell.x + "," + job.CampCell.z : "none")
                  .Append(" hearth=").Append(h == null ? "none" : h.ThingID + "@" + h.Position.x + "," + h.Position.z).Append(" full=").Append(job.FullCount()).Append('/').Append(lord.ownedPawns.Count);
                int resting = 0;
                foreach (Pawn p in lord.ownedPawns)
                {
                    if (h != null && p.Spawned && p.Position.InHorDistOf(h.Position, HarvestCamps.RestRadius)) resting++;
                    if (HarvestCamps.Bears(p)) sb.Append(" bearer=").Append(p.LabelShort).Append('@').Append(p.Position.x).Append(',').Append(p.Position.z).Append('/').Append(p.CurJobDef?.defName);
                }
                sb.Append(" atHearth=").Append(resting);
                if (h != null) sb.Append(" :: ").Append(h.GetInspectString().Replace("\n", " / "));
            }
            foreach (ThingDef d in new[] { PyrelandsMechanicsDefOf.RUT_HarvestHearth, PyrelandsMechanicsDefOf.RUT_HideWindbreak, PyrelandsMechanicsDefOf.RUT_ColdCamp })
            {
                if (d == null) continue;
                sb.Append(" ; ").Append(d.defName).Append('=');
                foreach (Thing t in map.listerThings.ThingsOfDef(d)) sb.Append(t.Position.x).Append(',').Append(t.Position.z).Append(' ');
            }
            foreach (Thing t in map.listerThings.ThingsOfDef(PyrelandsMechanicsDefOf.RUT_ColdCamp)) sb.Append(" :: ").Append(t.GetInspectString().Replace("\n", " / "));
            return sb.ToString();
        }

        public static string Cairns(string unused)
        {
            Map map = Find.CurrentMap;
            var list = BurnCairns.On(map);
            var sb = new System.Text.StringBuilder("n=" + list.Count);
            foreach (Building_RUT_BurnCairn c in list)
            {
                sb.Append(" | ").Append(c.Position.x).Append(',').Append(c.Position.z).Append(" id=").Append(c.ThingID).Append(" burns=").Append(c.Burns).Append(" size=").Append(c.SizeName)
                  .Append(" hp=").Append(c.HitPoints).Append('/').Append(c.MaxHitPoints).Append(" :: ").Append(c.GetInspectString().Replace("\n", " / "));
            }
            var watch = RimMandrake.Pyrelands.MapComponent_BurnLine.For(map);
            sb.Append("; next=").Append(watch == null ? -1 : watch.NextScheduledBurnTick).Append(" now=").Append(Find.TickManager.TicksGame);
            return sb.ToString();
        }

        /// <summary>Test drive: what a rite does at "x,z" for its cairn (raise one, or add a stone to one within reach). "x,z,n" also sets its burn count.</summary>
        public static string RaiseCairn(string cell)
        {
            string[] p = (cell ?? "").Split(',');
            if (p.Length < 2) return "need x,z";
            Map map = Find.CurrentMap;
            Building_RUT_BurnCairn c = BurnCairns.RaiseOrAddStone(map, new IntVec3(int.Parse(p[0].Trim()), 0, int.Parse(p[1].Trim())), tell: true);
            if (c == null) return "none";
            if (p.Length > 2) c.SetBurnsForTest(int.Parse(p[2].Trim()));
            return "cairn at " + c.Position.x + "," + c.Position.z + " burns=" + c.Burns + " size=" + c.SizeName;
        }

        /// <summary>Test drive: put the sacred fire in the hand of the pawn with this ThingID (any pawn on the current map).</summary>
        public static string GiveBrand(string thingId)
        {
            foreach (Pawn p in Find.CurrentMap.mapPawns.AllPawnsSpawned)
            {
                if (p.ThingID != (thingId ?? "").Trim()) continue;
                p.health.AddHediff(PyrelandsMechanicsDefOf.RUT_DaughterFlame);
                return "given to " + p.ThingID + " at " + p.Position.x + "," + p.Position.z + " fireChanceHere=" + FireUtility.ChanceToStartFireIn(p.Position, p.Map).ToString("0.00");
            }
            return "no such pawn";
        }

        /// <summary>Who bears the sacred fire on the current map: "n=1 | Human123 x,z downed=False lord=LordJob_RUT_FireRite".</summary>
        public static string Bearers(string unused)
        {
            Map map = Find.CurrentMap;
            var sb = new System.Text.StringBuilder();
            int n = 0;
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                if (p.health?.hediffSet == null || !p.health.hediffSet.HasHediff(PyrelandsMechanicsDefOf.RUT_DaughterFlame)) continue;
                n++;
                sb.Append(" | ").Append(p.ThingID).Append(' ').Append(p.Position.x).Append(',').Append(p.Position.z).Append(" downed=").Append(p.Downed)
                  .Append(" faction=").Append(p.Faction?.def.defName ?? "none").Append(" lord=").Append(p.GetLord()?.LordJob.GetType().Name ?? "none");
            }
            return "n=" + n + sb;
        }

        /// <summary>End the grudge now (a test must not wait 15 days to see a second rite).</summary>
        public static string ClearGrudge(string unused)
        {
            GameComponent_RUT_TribesTruce g = GameComponent_RUT_TribesTruce.Instance;
            if (g == null) return "error=no game component";
            Scribe_ForTests.SetGrudge(g, -1);
            return State(" ");
        }
    }

    internal static class Scribe_ForTests
    {
        internal static void SetGrudge(GameComponent_RUT_TribesTruce g, int until)
        {
            typeof(GameComponent_RUT_TribesTruce).GetField("grudgeUntilTick", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance).SetValue(g, until);
        }
    }
}
