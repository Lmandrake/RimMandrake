using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using Verse;
using Verse.AI;
using Verse.Sound;
using RimMandrake.CreatureBehaviors;

namespace RimMandrake.Stillsand
{
    /// <summary>Test probe for the sand swimmers (CreatureBehaviors' RM_CompSandSwim as Stillsand uses it). Static,
    /// one string in, one string out, for the bridge's static call. State/Target/Marks are read-only; Order starts a job.
    /// The comp keeps no breach/strike/take counters and no "last reason": State reports the next decision instead,
    /// by running the comp's own kernel (RM_SandSwimKernel.Evaluate) on a recording, side-effect-free environment.</summary>
    public static class RM_SwimProbe
    {
        private static readonly FieldInfo fRumble = AccessTools.Field(typeof(RM_CompSandSwim), "rumble");
        private static readonly FieldInfo fSurfacedUntil = AccessTools.Field(typeof(RM_CompSandSwim), "surfacedUntilTick");
        private static readonly FieldInfo fLastCell = AccessTools.Field(typeof(RM_CompSandSwim), "lastCell");

        // ── State ────────────────────────────────────────────────────────

        /// <summary>filter: substring of ThingID or kind defName; "" or "x" = every swimmer on the current map.</summary>
        public static string State(string filter)
        {
            try
            {
                Map map = Find.CurrentMap;
                if (map == null) return "REFUSED: no current map";
                filter = (filter ?? "").Trim();
                bool all = filter.Length == 0 || filter == "x";
                int now = Find.TickManager.TicksGame;
                StringBuilder sb = new StringBuilder();
                sb.Append("SWIM now=").Append(now)
                  .Append(" cbSwim=").Append(RM_CreatureBehaviorsSettings.sandSwimEnabled)
                  .Append(" cbDroidImmunity=").Append(RM_CreatureBehaviorsSettings.sandSwimDroidImmunity)
                  .Append(" cbRumbleVol=").Append(RM_CreatureBehaviorsSettings.sandSwimRumbleVolume.ToString("0.00"))
                  .Append(" scopeSwimmers=").Append(RM_StillsandScope.Swimmers)
                  .Append(" scopeIgnoreDroids=").Append(RM_StillsandScope.SwimmersIgnoreDroids)
                  .Append(" scopeRumble=").Append(RM_StillsandScope.Rumble)
                  .Append(" tracks=").Append(RM_CreatureBehaviorsSettings.tracksEnabled);
                RM_WeatherSenseExtension sense = RM_WeatherSenseExtension.On(map);
                sb.Append(" weather=").Append(map.weatherManager?.curWeather?.defName)
                  .Append(" senseChance=").Append(sense == null ? "1" : sense.swimmerSenseChance.ToString("0.00"))
                  .Append(" drownsRumble=").Append(sense != null && sense.drownsRumble).Append('\n');
                int n = 0;
                foreach (Pawn p in map.mapPawns.AllPawnsSpawned.ToList())
                {
                    RM_CompSandSwim comp = p.GetComp<RM_CompSandSwim>();
                    if (comp == null) continue;
                    if (!all && p.ThingID.IndexOf(filter, StringComparison.OrdinalIgnoreCase) < 0
                        && (p.kindDef?.defName ?? "").IndexOf(filter, StringComparison.OrdinalIgnoreCase) < 0) continue;
                    n++;
                    AppendSwimmer(sb, p, comp, map, now);
                }
                sb.Append("swimmers=").Append(n);
                return sb.ToString();
            }
            catch (Exception e)
            {
                return "ERROR: " + e;
            }
        }

        private static void AppendSwimmer(StringBuilder sb, Pawn p, RM_CompSandSwim comp, Map map, int now)
        {
            RM_SandSwimExtension ext = comp.Ext;
            IntVec3 c = p.Position;
            bool onSwim = RM_SandSwimUtility.IsSwimTerrain(c, map, ext);
            sb.Append(p.ThingID).Append(" kind=").Append(p.kindDef?.defName)
              .Append(" faction=").Append(p.Faction?.Name ?? "none")
              .Append(" ours=").Append(RM_StillsandScope.Ours(p.def))
              .Append(" cell=").Append(c.x).Append(',').Append(c.z)
              .Append(" terrain=").Append(c.GetTerrain(map)?.defName)
              .Append(" swimTerrain=").Append(onSwim)
              .Append(" drift=").Append(RM_DriftSwim.IsDriftSwimCell(c, map))
              .Append(" state=").Append(comp.Submerged ? "SUBMERGED" : "SURFACED")
              .Append(" invisible=").Append(p.IsPsychologicallyInvisible())
              .Append(" bodySize=").Append(p.BodySize.ToString("0.00"))
              .Append(" downed=").Append(p.Downed)
              .Append(" moving=").Append(p.pather != null && p.pather.Moving)
              .Append(" mental=").Append(p.MentalStateDef?.defName ?? "none")
              .Append(" hunger=").Append(p.needs?.food == null ? "-" : p.needs.food.CurLevelPercentage.ToString("0.00"));
            int surfacedUntil = fSurfacedUntil == null ? -1 : (int)fSurfacedUntil.GetValue(comp);
            sb.Append(" surfacedUntil=").Append(surfacedUntil).Append(surfacedUntil > now ? "(+" + (surfacedUntil - now) + ")" : "");
            if (fLastCell != null && fLastCell.GetValue(comp) is IntVec3 lc && lc.IsValid) sb.Append(" lastCell=").Append(lc.x).Append(',').Append(lc.z);

            Job job = p.CurJob;
            sb.Append(" job=").Append(job?.def?.defName ?? "none");
            Thing t = job?.targetA.Thing;
            if (t != null)
            {
                sb.Append(" target=").Append(t.ThingID).Append(" dist=").Append(p.Position.DistanceTo(t.Position).ToString("0.0"))
                  .Append(" targetTerrain=").Append(t.Position.GetTerrain(map)?.defName)
                  .Append(" targetOnSwim=").Append(RM_SandSwimUtility.IsSwimTerrain(t.Position, map, ext));
            }
            else if (job != null && job.targetA.IsValid)
            {
                sb.Append(" targetCell=").Append(job.targetA.Cell.x).Append(',').Append(job.targetA.Cell.z);
            }
            bool hunting = job != null && (job.def == JobDefOf.PredatorHunt || job.def == JobDefOf.AttackMelee);
            sb.Append(" hunting=").Append(hunting)
              .Append(" meleeThreat=").Append(p.mindState?.meleeThreat?.ThingID ?? "none");

            Sustainer rumble = fRumble?.GetValue(comp) as Sustainer;
            if (rumble != null && !rumble.Ended)
            {
                SubSoundDef sub = rumble.def?.subSounds?.FirstOrDefault();
                sb.Append(" rumble=alive def=").Append(rumble.def?.defName)
                  .Append(" volFactor=").Append(rumble.info.volumeFactor.ToString("0.00"))
                  .Append(" formula=clamp(bs/2,.25,3)*slider=")
                  .Append((UnityEngine.Mathf.Clamp(p.BodySize / 2f, 0.25f, 3f) * RM_CreatureBehaviorsSettings.sandSwimRumbleVolume).ToString("0.00"));
                if (sub != null)
                {
                    sb.Append(" subVol=").Append(sub.volumeRange.min.ToString("0")).Append('~').Append(sub.volumeRange.max.ToString("0"))
                      .Append(" distRange=").Append(sub.distRange.min.ToString("0")).Append('~').Append(sub.distRange.max.ToString("0"));
                }
                sb.Append(" camDist=").Append(Math.Sqrt(rumble.CameraDistanceSquared).ToString("0"));
            }
            else
            {
                sb.Append(" rumble=none(sound=").Append(ext?.rumbleSound?.defName ?? "null").Append(')');
            }
            sb.Append(" wakeTrough=").Append(RM_TrackGridDiag.WakeTroughReport(p.ThingID))
              .Append(" printsBy=").Append(RM_TrackGridDiag.PrintsBy(p.ThingID))
              .Append(" counters=none-kept");
            if (ext != null)
            {
                sb.Append(" ext[strike=").Append(ext.strikeRangeCells.ToString("0.0"))
                  .Append(" surfacedTicks=").Append(ext.surfacedTicks)
                  .Append(" confined=").Append(ext.confinedToSwimTerrain)
                  .Append(" take=").Append(ext.takeFilth?.defName ?? "null")
                  .Append(" drag=").Append(ext.dragFilth?.defName ?? "null").Append(']');
            }
            sb.Append(" next=").Append(Predict(p, comp, null, out _)).Append('\n');
        }

        // ── the kernel, run dry ─────────────────────────────────────────

        /// <summary>What RM_SandSwimKernel.Evaluate would do now (the storm roll is not rolled: it reports the chance).
        /// overrideTarget: evaluate as if the swimmer were already on a hunt job against it.</summary>
        private static string Predict(Pawn p, RM_CompSandSwim comp, Thing overrideTarget, out bool wouldStrike)
        {
            wouldStrike = false;
            if (!RM_CreatureBehaviorsSettings.sandSwimEnabled || (RM_StillsandScope.Ours(p.def) && !RM_StillsandScope.Swimmers))
                return "SURFACE(swim switched off)";
            if (p.Downed) return "SURFACE(downed)";
            DryEnv env = new DryEnv
            {
                pawn = p,
                comp = comp,
                target = overrideTarget,
                useOverride = overrideTarget != null,
                now = Find.TickManager.TicksGame,
                surfacedUntil = fSurfacedUntil == null ? -1 : (int)fSurfacedUntil.GetValue(comp),
                droidImmunity = RM_CreatureBehaviorsSettings.sandSwimDroidImmunity
                    && (!RM_StillsandScope.Ours(p.def) || RM_StillsandScope.SwimmersIgnoreDroids),
            };
            RM_SandSwimKernel.Evaluate(ref env);
            string act = env.log.Length == 0 ? "none" : env.log.TrimEnd(' ');
            string why;
            if (!env.onSwim) why = "off swim terrain";
            else if (env.droppedForDroid) why = "target has no water in it: job dropped";
            else if (env.surfaced && env.hadTarget && env.inRange) { why = "target in strike range"; wouldStrike = true; }
            else if (env.surfaced && env.meleeThreat) why = "melee threat";
            else if (env.submerged) why = env.hadTarget ? "hunting, target out of range" : "on swim terrain, nothing to do";
            else if (env.now < env.surfacedUntil) why = "staying up after breach";
            else why = "?";
            RM_WeatherSenseExtension sense = RM_WeatherSenseExtension.On(p.Map);
            string storm = env.stormAsked && sense != null && sense.swimmerSenseChance < 1f
                ? " stormRoll(senseChance=" + sense.swimmerSenseChance.ToString("0.00") + ", miss=drop job)" : "";
            return act + "(" + why + ")" + storm;
        }

        private struct DryEnv : IRM_SwimEnv
        {
            public Pawn pawn;
            public RM_CompSandSwim comp;
            public Thing target;
            public bool useOverride;
            public int now, surfacedUntil;
            public bool droidImmunity;
            public string log;
            public bool onSwim, hadTarget, inRange, droppedForDroid, meleeThreat, surfaced, submerged, stormAsked;

            public int Now => now;
            public int SurfacedUntil => surfacedUntil;
            public bool Submerged => comp.Submerged;
            public bool DroidImmunity => droidImmunity;
            public float StrikeRange => comp.Ext.strikeRangeCells;

            public bool OnSwimTerrain()
            {
                onSwim = RM_SandSwimUtility.IsSwimTerrain(pawn.Position, pawn.Map, comp.Ext);
                return onSwim;
            }

            public bool TryGetTarget(out bool isPawn, out bool hasWater, out int distSq)
            {
                Thing t = useOverride ? target : CurrentAttackTarget(pawn, comp.Ext.breachForAnyTarget);
                isPawn = t is Pawn;
                hasWater = t is Pawn tp && RM_SandSwimUtility.HasWaterInIt(tp);
                distSq = t == null ? 0 : (t.Position - pawn.Position).LengthHorizontalSquared;
                hadTarget = t != null;
                float r = comp.Ext.strikeRangeCells;
                inRange = t != null && distSq <= r * r;
                return t != null;
            }

            public bool StormBlindsStrike()
            {
                stormAsked = true;
                return false;
            }

            public bool MeleeThreat()
            {
                meleeThreat = pawn.mindState?.meleeThreat != null;
                return meleeThreat;
            }

            public void EndJob()
            {
                droppedForDroid = true;
                log += "ENDJOB ";
            }

            public void Surface(bool breach)
            {
                surfaced = true;
                log += breach ? "BREACH " : "STAY_SURFACED ";
            }

            public void Submerge()
            {
                submerged = true;
                log += comp.Submerged ? "STAY_SUBMERGED " : "SUBMERGE ";
            }
        }

        // Mirror of RM_CompSandSwim.CurrentAttackTarget (private there).
        private static Thing CurrentAttackTarget(Pawn pawn, bool anyThing)
        {
            Job job = pawn.CurJob;
            if (job == null || (job.def != JobDefOf.AttackMelee && job.def != JobDefOf.PredatorHunt)) return null;
            Thing t = job.targetA.Thing;
            return t is Pawn || (anyThing && t != null) ? t : null;
        }

        // ── Target ───────────────────────────────────────────────────────

        /// <summary>"swimmerId,targetId": would this swimmer hunt/strike this target, and each input of why.</summary>
        public static string Target(string arg)
        {
            try
            {
                Map map = Find.CurrentMap;
                if (map == null) return "REFUSED: no current map";
                if (!TwoIds(arg, map, out Pawn sw, out Thing tgt, out string err)) return err;
                RM_CompSandSwim comp = sw.GetComp<RM_CompSandSwim>();
                if (comp == null) return "REFUSED: " + sw.ThingID + " has no RM_CompSandSwim";
                RM_SandSwimExtension ext = comp.Ext;
                StringBuilder sb = new StringBuilder();
                sb.Append("TARGET swimmer=").Append(sw.ThingID).Append(" target=").Append(tgt.ThingID)
                  .Append(" dist=").Append(sw.Position.DistanceTo(tgt.Position).ToString("0.0"))
                  .Append(" strikeRange=").Append(ext.strikeRangeCells.ToString("0.0"))
                  .Append(" swimmerOnSwim=").Append(RM_SandSwimUtility.IsSwimTerrain(sw.Position, map, ext))
                  .Append(" swimmerState=").Append(comp.Submerged ? "SUBMERGED" : "SURFACED")
                  .Append(" targetTerrain=").Append(tgt.Position.GetTerrain(map)?.defName)
                  .Append(" targetOnSwim=").Append(RM_SandSwimUtility.IsSwimTerrain(tgt.Position, map, ext)).Append('\n');

                Pawn tp = tgt as Pawn;
                bool hasWater = tp != null && RM_SandSwimUtility.HasWaterInIt(tp);
                bool droidImm = RM_CreatureBehaviorsSettings.sandSwimDroidImmunity
                    && (!RM_StillsandScope.Ours(sw.def) || RM_StillsandScope.SwimmersIgnoreDroids);
                if (tp != null)
                {
                    RaceProperties rp = tp.RaceProps;
                    sb.Append("water rule: HasWaterInIt = RaceProps.IsFlesh = FleshType.isOrganic -> ").Append(hasWater)
                      .Append(" | fleshType=").Append(rp.FleshType?.defName).Append(" isOrganic=").Append(rp.FleshType?.isOrganic)
                      .Append(" IsMechanoid=").Append(rp.IsMechanoid).Append(" IsAnomalyEntity=").Append(rp.IsAnomalyEntity)
                      .Append(" humanlike=").Append(rp.Humanlike).Append(" animal=").Append(rp.Animal)
                      .Append(" intelligence=").Append(rp.intelligence)
                      .Append(" bloodDef=").Append(rp.BloodDef?.defName ?? "none")
                      .Append(" canBePredatorPrey=").Append(rp.canBePredatorPrey)
                      .Append(" race=").Append(tp.def.defName).Append(" kind=").Append(tp.kindDef?.defName)
                      .Append(" needs=[").Append(tp.needs?.AllNeeds == null ? "" : string.Join(",", tp.needs.AllNeeds.Select(nd => nd.def.defName))).Append(']')
                      .Append(" (needs/blood are NOT inputs of the rule; only fleshType.isOrganic is)").Append('\n');
                    sb.Append("droid immunity effective=").Append(droidImm)
                      .Append(" (cb=").Append(RM_CreatureBehaviorsSettings.sandSwimDroidImmunity)
                      .Append(" scope=").Append(RM_StillsandScope.SwimmersIgnoreDroids).Append(")")
                      .Append(" -> spared while swimmer submerged=").Append(droidImm && !hasWater).Append('\n');

                    bool prey = FoodUtility.IsAcceptablePreyFor(sw, tp);
                    sb.Append("vanilla IsAcceptablePreyFor=").Append(prey)
                      .Append(" | isFlesh=").Append(rp.IsFlesh)
                      .Append(" humanlike&&!predatorsHuntHumanlikes=").Append(rp.Humanlike && !Find.Storyteller.difficulty.predatorsHuntHumanlikes)
                      .Append(" preyBS=").Append(tp.BodySize.ToString("0.00")).Append(" maxPreyBS=").Append(sw.RaceProps.maxPreyBodySize.ToString("0.00"))
                      .Append(" preyCP=").Append(tp.kindDef?.combatPower.ToString("0")).Append(" predCP=").Append(sw.kindDef?.combatPower.ToString("0"))
                      .Append(" preyDowned=").Append(tp.Downed)
                      .Append(" hostile=").Append(sw.HostileTo(tp))
                      .Append(" preyInvisible=").Append(tp.IsPsychologicallyInvisible())
                      .Append(" predatorFlag=").Append(sw.RaceProps.predator)
                      .Append(" hunger=").Append(sw.needs?.food == null ? "-" : sw.needs.food.CurCategory.ToString()).Append('\n');
                }
                else
                {
                    sb.Append("target is not a pawn: breaches for it only with breachForAnyTarget=").Append(ext.breachForAnyTarget).Append('\n');
                }

                bool reach = sw.CanReach(tgt, PathEndMode.Touch, Danger.Deadly);
                PawnPath path = null;
                int pathLen = -1, swimCells = 0, hardCells = 0;
                try
                {
                    path = map.pathFinder.FindPathNow(sw.Position, tgt, TraverseParms.For(sw, Danger.Deadly), null, PathEndMode.Touch);
                    if (path != null && path.Found)
                    {
                        pathLen = path.NodesLeftCount;
                        foreach (IntVec3 c in path.NodesReversed)
                        {
                            if (RM_SandSwimUtility.IsSwimTerrain(c, map, ext)) swimCells++; else hardCells++;
                        }
                    }
                }
                finally
                {
                    path?.ReleaseToPool();
                }
                sb.Append("reach=").Append(reach).Append(" pathLen=").Append(pathLen)
                  .Append(" pathSwimCells=").Append(swimCells).Append(" pathHardCells=").Append(hardCells)
                  .Append(" confined=").Append(ext.confinedToSwimTerrain).Append('\n');

                string next = Predict(sw, comp, tgt, out bool strike);
                sb.Append("kernel as if hunting it: ").Append(next).Append('\n');
                string verdict;
                if (tp != null && droidImm && !hasWater)
                    verdict = "SPARED: no water in it (submerged swimmer drops the job; vanilla predator AI never picks it either)";
                else if (!reach) verdict = "NO: cannot reach";
                else if (tp != null && !FoodUtility.IsAcceptablePreyFor(sw, tp))
                    verdict = "NOT PREY: will not hunt it on its own (could still fight it via AttackMelee: manhunter, revenge, Order)";
                else if (ext.confinedToSwimTerrain && !RM_SandSwimUtility.IsSwimTerrain(tgt.Position, map, ext) && hardCells > 0)
                    verdict = "EDGE: confined swimmer stops at the edge of swim terrain";
                else verdict = "YES: would hunt; breaches within " + ext.strikeRangeCells.ToString("0.0") + " cells"
                    + (RM_SandSwimUtility.IsSwimTerrain(tgt.Position, map, ext) ? "; a kill here is a TAKE (funnel+letter)" : "; target off sand: kill there is an ordinary kill, no take");
                sb.Append("verdict=").Append(verdict);
                return sb.ToString();
            }
            catch (Exception e)
            {
                return "ERROR: " + e;
            }
        }

        // ── Order ────────────────────────────────────────────────────────

        /// <summary>"swimmerId,targetId": test aid. Starts the job the engine would use on its own (PredatorHunt on a
        /// pawn, killIncappedTarget like JobGiver_GetFood; AttackMelee on a non-pawn). Changes state.</summary>
        public static string Order(string arg)
        {
            try
            {
                Map map = Find.CurrentMap;
                if (map == null) return "REFUSED: no current map";
                if (!TwoIds(arg, map, out Pawn sw, out Thing tgt, out string err)) return err;
                if (sw.jobs == null) return "REFUSED: " + sw.ThingID + " has no job tracker";
                Job job = tgt is Pawn ? JobMaker.MakeJob(JobDefOf.PredatorHunt, tgt) : JobMaker.MakeJob(JobDefOf.AttackMelee, tgt);
                job.killIncappedTarget = true;
                string before = sw.CurJob?.def?.defName ?? "none";
                sw.jobs.StartJob(job, JobCondition.InterruptForced, null, false, true);
                Job cur = sw.CurJob;
                return "ORDER swimmer=" + sw.ThingID + " before=" + before + " gave=" + job.def.defName
                    + " now=" + (cur?.def?.defName ?? "none") + " nowTarget=" + (cur?.targetA.Thing?.ThingID ?? "none")
                    + " ok=" + (cur == job)
                    + (tgt is Pawn tp ? " vanillaPrey=" + FoodUtility.IsAcceptablePreyFor(sw, tp) : "");
            }
            catch (Exception e)
            {
                return "ERROR: " + e;
            }
        }

        /// <summary>"swimmerId,targetId": the swimmer swims up to two cells short of the target and only there takes the hunt, so a
        /// person sees the wake come all the way and break off (a hunt ordered at a distance is dropped before it has moved).</summary>
        public static string Approach(string arg)
        {
            try
            {
                Map map = Find.CurrentMap;
                if (map == null) return "REFUSED: no current map";
                if (!TwoIds(arg, map, out Pawn sw, out Thing tgt, out string err)) return err;
                if (sw.jobs == null) return "REFUSED: " + sw.ThingID + " has no job tracker";
                IntVec3 best = IntVec3.Invalid;
                foreach (IntVec3 c in GenRadial.RadialCellsAround(tgt.Position, 1.9f, 3.9f))
                {
                    if (!c.InBounds(map) || !sw.CanReach(c, Verse.AI.PathEndMode.OnCell, Danger.Deadly)) continue;
                    if (!best.IsValid || c.DistanceToSquared(sw.Position) < best.DistanceToSquared(sw.Position)) best = c;
                }
                if (!best.IsValid) return "REFUSED: no cell beside " + tgt.ThingID;
                Job go = JobMaker.MakeJob(JobDefOf.Goto, best);
                go.expiryInterval = 60000; go.checkOverrideOnExpire = false;
                Job hunt = tgt is Pawn ? JobMaker.MakeJob(JobDefOf.PredatorHunt, tgt) : JobMaker.MakeJob(JobDefOf.AttackMelee, tgt);
                hunt.killIncappedTarget = true;
                sw.jobs.StartJob(go, JobCondition.InterruptForced, null, false, true);
                sw.jobs.jobQueue.EnqueueFirst(hunt);
                return "APPROACH swimmer=" + sw.ThingID + " to " + best + " now=" + (sw.CurJob?.def?.defName ?? "none") + " queued=" + sw.jobs.jobQueue.Count;
            }
            catch (Exception e)
            {
                return "ERROR: " + e;
            }
        }

        // ── Marks ────────────────────────────────────────────────────────

        /// <summary>"x,z,r": track prints by kind, filth by def, and the "Taken under" letters (live and archived)
        /// within r of the cell. The engine keeps no other take record.</summary>
        public static string Marks(string arg)
        {
            try
            {
                Map map = Find.CurrentMap;
                if (map == null) return "REFUSED: no current map";
                string[] a = (arg ?? "").Split(',');
                if (a.Length < 3) return "REFUSED: want x,z,r";
                IntVec3 center = new IntVec3(int.Parse(a[0].Trim()), 0, int.Parse(a[1].Trim()));
                float r = float.Parse(a[2].Trim(), System.Globalization.CultureInfo.InvariantCulture);
                if (!center.InBounds(map)) return "REFUSED: cell out of bounds";
                int now = Find.TickManager.TicksGame;

                RM_MapComponent_TrackGrid grid = RM_MapComponent_TrackGrid.For(map);
                var byTex = new Dictionary<string, int>();
                var bySource = new Dictionary<string, int>();
                var filth = new Dictionary<string, List<IntVec3>>();
                int prints = 0, invisible = 0, drag = 0, newest = int.MinValue, oldest = int.MaxValue;
                foreach (IntVec3 c in GenRadial.RadialCellsAround(center, r, true))
                {
                    if (!c.InBounds(map)) continue;
                    if (grid != null && grid.TryGetPrint(c, out RM_TrackRecord rec))
                    {
                        prints++;
                        if (rec.Invisible) invisible++;
                        if (rec.Drag) drag++;
                        newest = Math.Max(newest, rec.tick);
                        oldest = Math.Min(oldest, rec.tick);
                        string tex = grid.TryGetStyle(rec.style, out string tp, out _) ? tp : "?";
                        tex = tex.Substring(tex.LastIndexOf('/') + 1);
                        byTex[tex] = (byTex.TryGetValue(tex, out int k) ? k : 0) + 1;
                        string src = rec.Source + "/" + rec.Size;
                        bySource[src] = (bySource.TryGetValue(src, out int m) ? m : 0) + 1;
                    }
                    List<Thing> things = c.GetThingList(map);
                    for (int i = 0; i < things.Count; i++)
                    {
                        if (!(things[i] is Filth)) continue;
                        string d = things[i].def.defName;
                        if (!filth.TryGetValue(d, out List<IntVec3> cells)) filth[d] = cells = new List<IntVec3>();
                        cells.Add(c);
                    }
                }
                StringBuilder sb = new StringBuilder();
                sb.Append("MARKS at=").Append(center.x).Append(',').Append(center.z).Append(" r=").Append(r.ToString("0.#"))
                  .Append(" terrain=").Append(center.GetTerrain(map)?.defName).Append('\n');
                sb.Append("prints=").Append(prints).Append(" invisible(wake)=").Append(invisible).Append(" drag(crawl)=").Append(drag)
                  .Append(" gridTotal=").Append(grid?.Count ?? 0);
                if (prints > 0) sb.Append(" ageTicks=").Append(now - newest).Append('~').Append(now - oldest);
                sb.Append(" byTex=[").Append(string.Join(",", byTex.Select(kv => kv.Key + ":" + kv.Value))).Append(']')
                  .Append(" bySource=[").Append(string.Join(",", bySource.Select(kv => kv.Key + ":" + kv.Value))).Append(']')
                  .Append(" (a swimmer's path cell and its trough flanks are both invisible RM_SandWake prints; the record keeps no walker)")
                  .Append(" troughTotalSession=").Append(RM_TrackGridDiag.wakeTroughPrints).Append('\n');
                sb.Append("filth=[").Append(string.Join(" ", filth.Select(kv => kv.Key + ":" + kv.Value.Count
                    + "{" + string.Join(";", kv.Value.Take(12).Select(c => c.x + "," + c.z)) + (kv.Value.Count > 12 ? ";..." : "") + "}"))).Append("]\n");

                // "Taken under: <name>" letters from RM_CompSandSwim.Notify_SwimmerKilled (player victims). Wild victims
                // get a non-historical message only, which leaves nothing to read.
                int taken = 0;
                var seen = new HashSet<object>();
                foreach (Letter l in Find.LetterStack.LettersListForReading)
                {
                    seen.Add(l);
                    taken += AppendTaken(sb, "live", l.Label.ToString(), l.lookTargets, l.arrivalTick, center, r, map);
                }
                foreach (IArchivable arch in Find.Archive.ArchivablesListForReading)
                {
                    if (seen.Contains(arch)) continue;
                    taken += AppendTaken(sb, "archived", arch.ArchivedLabel, arch.LookTargets, arch.CreatedTicksGame, center, r, map);
                }
                sb.Append("takenUnderLetters=").Append(taken);
                return sb.ToString();
            }
            catch (Exception e)
            {
                return "ERROR: " + e;
            }
        }

        private static int AppendTaken(StringBuilder sb, string where, string label, LookTargets look, int tick, IntVec3 center, float r, Map map)
        {
            if (label == null || !label.StartsWith("Taken under")) return 0;
            GlobalTargetInfo pt = look?.PrimaryTarget ?? GlobalTargetInfo.Invalid;
            bool here = pt.IsValid && pt.Map == map && pt.Cell.InHorDistOf(center, r);
            sb.Append("  ").Append(where).Append(" '").Append(label).Append("' tick=").Append(tick)
              .Append(" at=").Append(pt.IsValid ? pt.Cell.x + "," + pt.Cell.z : "?").Append(" inRadius=").Append(here).Append('\n');
            return here ? 1 : 0;
        }

        // ── helpers ─────────────────────────────────────────────────────

        private static bool TwoIds(string arg, Map map, out Pawn swimmer, out Thing target, out string err)
        {
            swimmer = null;
            target = null;
            err = null;
            string[] a = (arg ?? "").Split(',');
            if (a.Length < 2) { err = "REFUSED: want swimmerId,targetId"; return false; }
            swimmer = FindThing(map, a[0].Trim()) as Pawn;
            target = FindThing(map, a[1].Trim());
            if (swimmer == null) { err = "REFUSED: no spawned pawn " + a[0].Trim(); return false; }
            if (target == null) { err = "REFUSED: no spawned thing " + a[1].Trim(); return false; }
            return true;
        }

        private static Thing FindThing(Map map, string id)
        {
            if (id.Length == 0) return null;
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                if (string.Equals(p.ThingID, id, StringComparison.OrdinalIgnoreCase)) return p;
            }
            foreach (Thing t in map.listerThings.AllThings)
            {
                if (string.Equals(t.ThingID, id, StringComparison.OrdinalIgnoreCase)) return t;
            }
            return null;
        }
    }
}
