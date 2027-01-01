using System;
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.Sound;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// STILLSAND_SAND_SWIM_KIT_1 — the worker behind RM_SandSwimExtension. Never authored in XML:
    /// RM_SandSwimStartup adds it to every race carrying the extension, so a consumer is one
    /// extension and nothing else.
    /// </summary>
    public class RM_CompProperties_SandSwim : CompProperties
    {
        public RM_CompProperties_SandSwim()
        {
            compClass = typeof(RM_CompSandSwim);
        }
    }

    /// <summary>
    /// State machine, evaluated every checkIntervalTicks (cosmetics and the rumble run per tick):
    ///   off swim terrain              -> surface (breach if it was under)
    ///   fighting / just hit / just breached (surfacedUntilTick) -> stay surfaced
    ///   hunting a target within strikeRangeCells -> breach for the strike
    ///   otherwise on swim terrain     -> submerged
    /// While submerged it will not press an attack on a pawn with no water in it (a race whose
    /// flesh is not organic: mechanoids, droids) — §4, droids are invisible to the food web.
    /// Same polling-comp shape as RM_CompAquaticAmbusher / RM_CompDrumLure in this assembly.
    /// </summary>
    [StaticConstructorOnStartup]
    public partial class RM_CompSandSwim : ThingComp
    {
        private int surfacedUntilTick = -1;
        private int lastBreachTick = -99999;
        private IntVec3 lastCell = IntVec3.Invalid;
        private Sustainer rumble;
        private int lastTravelTick = -9999;
        private const int RumbleAfterTravel = 120;      // ticks: one cell of a slow swimmer takes less
        private float rumbleVolumeSetting = -1f;

        private RM_SandSwimExtension extCached;

        public RM_SandSwimExtension Ext => extCached ?? (extCached = parent.def.GetModExtension<RM_SandSwimExtension>());

        /// <summary>True while the pawn carries the submerged hediff (state-read friendly).</summary>
        public bool Submerged
        {
            get
            {
                Pawn pawn = parent as Pawn;
                return pawn?.health != null && Ext?.submergedHediff != null
                    && pawn.health.hediffSet.GetFirstHediffOfDef(Ext.submergedHediff) != null;
            }
        }

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            EnsureMarker(parent as Pawn);
            // Under the sand from the tick it appears, also in a paused game (the owner's walk of 2026-12-24: a
            // drazzik staged while he was paused lay on top until its first poll). After a load the saved hediff
            // already says where it is.
            if (!respawningAfterLoad && parent is Pawn pawn && Ext != null && RM_CreatureBehaviorsSettings.sandSwimEnabled
                && !pawn.Dead && !pawn.Downed && pawn.Map != null
                && RM_SandSwimUtility.IsSwimTerrain(pawn.Position, pawn.Map, Ext))
            {
                Submerge(pawn);
            }
        }

        public override void CompTick()
        {
            base.CompTick();
            if (!(parent is Pawn pawn) || Ext == null)
            {
                return;
            }
            if (!pawn.Spawned || pawn.Dead || pawn.Map == null)
            {
                EndRumble();
                return;
            }

            if (pawn.Downed || !RM_CreatureBehaviorsSettings.sandSwimEnabled)
            {
                ClearAct();
                Surface(pawn, breach: false);
                return;
            }

            // SAND_SWIMMING (0.2.0): an attack act in progress owns the tick
            if ((NewFight || act != RM_SwimAct.None) && TickAct(pawn))
            {
                return;
            }

            if (pawn.IsHashIntervalTick(Math.Max(1, Ext.checkIntervalTicks)))
            {
                Evaluate(pawn);
            }
            else if (Submerged && TargetInStrikeRange(pawn))
            {
                // ST-9: between the polls, a hunter that has closed to strike range breaches on that tick, so the
                // body is up before its first blow (a 30-tick poll let the bite land first).
                Evaluate(pawn);
            }

            if (Ext.confinedToSwimTerrain)
            {
                KeepToSwimTerrain(pawn);
            }

            if (Ext.staysPut)
            {
                StayPut(pawn);
            }

            if (Submerged)
            {
                TickSubmerged(pawn);
                if (Ext.NewSign)
                {
                    TickSign(pawn);
                }
                else if (act == RM_SwimAct.None)
                {
                    stage = RM_SwimStage.Deep;
                }
            }
            else
            {
                EndRumble();
                stage = RM_SwimStage.Out;
            }
        }

        private bool TargetInStrikeRange(Pawn pawn)
        {
            Thing target = CurrentAttackTarget(pawn, Ext.breachForAnyTarget);
            if (target == null || !target.Spawned)
            {
                return false;
            }
            float r = Ext.strikeRangeCells;
            return (target.Position - pawn.Position).LengthHorizontalSquared <= r * r;
        }

        /// <summary>ST-9: true while this swimmer may not land a melee blow (RM_SandSwimMeleeGate). Submerged: it
        /// breaches now and the blow waits; just breached: the blow waits strikeRevealTicks so the body shows first.</summary>
        public bool BlocksMeleeNow()
        {
            if (!(parent is Pawn pawn) || Ext == null || !RM_CreatureBehaviorsSettings.sandSwimEnabled || !pawn.Spawned)
            {
                return false;
            }
            if (NewFight)
            {
                // SAND_SWIMMING: it strikes only as its act allows: the one blow of a leap, or risen in its hole
                if (striking) return false;
                // off its swim ground no act can begin (a cave's keeper on the rock): there it bites like any animal
                if (RM_SandSwimKernel.FightsAsWalker(act != RM_SwimAct.None, Submerged, RM_SandSwimUtility.IsSwimTerrain(pawn.Position, pawn.Map, Ext))) return false;
                if (Ext.fightKind == RM_SwimFight.WaistDeep)
                {
                    return act != RM_SwimAct.Hold || Find.TickManager.TicksGame < holdStart + Ext.riseTicks;
                }
                return true;
            }
            if (Submerged)
            {
                Surface(pawn, breach: true);
                return true;
            }
            return Find.TickManager.TicksGame < lastBreachTick + Ext.strikeRevealTicks;
        }

        private void Evaluate(Pawn pawn)
        {
            SwimEnv env = new SwimEnv { comp = this, pawn = pawn };
            RM_SandSwimKernel.Evaluate(ref env);
        }

        /// <summary>The live facts and effects behind RM_SandSwimKernel.Evaluate.</summary>
        private struct SwimEnv : IRM_SwimEnv
        {
            public RM_CompSandSwim comp;
            public Pawn pawn;

            public int Now => Find.TickManager.TicksGame;
            public int SurfacedUntil => comp.NewFight ? 0 : comp.surfacedUntilTick;
            public bool Submerged => comp.Submerged;
            public bool DroidImmunity => RM_CreatureBehaviorsSettings.sandSwimDroidImmunity;
            public float StrikeRange => comp.Ext.strikeRangeCells;

            public bool OnSwimTerrain()
            {
                return RM_SandSwimUtility.IsSwimTerrain(pawn.Position, pawn.Map, comp.Ext);
            }

            public bool TryGetTarget(out bool isPawn, out bool hasWater, out int distSq)
            {
                Thing target = CurrentAttackTarget(pawn, comp.Ext.breachForAnyTarget);
                isPawn = target is Pawn;
                hasWater = target is Pawn tp && RM_SandSwimUtility.HasWaterInIt(tp);
                distSq = target == null ? 0 : (target.Position - pawn.Position).LengthHorizontalSquared;
                if (comp.NewFight)
                {
                    distSq = int.MaxValue;   // SAND_SWIMMING: its act brings it up, never the old strike range
                }
                return target != null;
            }

            // STILLSAND_DUNE_GALE_1 §6: a storm is all vibration, so the swimmer cannot pick its target out of it.
            public bool StormBlindsStrike()
            {
                RM_WeatherSenseExtension sense = RM_WeatherSenseExtension.On(pawn.Map);
                return sense != null && sense.swimmerSenseChance < 1f && !Rand.Chance(sense.swimmerSenseChance);
            }

            public bool MeleeThreat()
            {
                return !comp.NewFight && pawn.mindState?.meleeThreat != null;
            }

            public void EndJob()
            {
                pawn.jobs?.EndCurrentJob(JobCondition.Incompletable);
            }

            public void Surface(bool breach)
            {
                comp.Surface(pawn, breach);
            }

            public void Submerge()
            {
                comp.Submerge(pawn);
            }
        }

        /// <summary>NIGHTSIDEICE_SHIVVEN_BUILD_1: a confined swimmer about to step from swim terrain onto
        /// anything else stops and drops the job. Off swim terrain already (spawned or knocked there), it
        /// may walk back.</summary>
        /// <summary>An animal that lies in its pit does not stroll: a wander walk becomes a wait where it lies.</summary>
        private void StayPut(Pawn pawn)
        {
            if (pawn.Faction == Faction.OfPlayer || pawn.CurJobDef != JobDefOf.GotoWander || pawn.jobs == null) return;
            if (!RM_SandSwimUtility.IsSwimTerrain(pawn.Position, pawn.Map, Ext)) return;   // off its ground it may go home
            Job wait = JobMaker.MakeJob(JobDefOf.Wait_Wander);
            wait.expiryInterval = 900;
            pawn.pather?.StopDead();
            pawn.jobs.StartJob(wait, JobCondition.InterruptForced);
        }

        private void KeepToSwimTerrain(Pawn pawn)
        {
            Pawn_PathFollower pather = pawn.pather;
            if (pather == null || !pather.Moving || !RM_SandSwimUtility.IsSwimTerrain(pawn.Position, pawn.Map, Ext))
            {
                return;
            }
            IntVec3 next = pather.nextCell;
            if (!next.IsValid || next == pawn.Position || RM_SandSwimUtility.IsSwimTerrain(next, pawn.Map, Ext))
            {
                return;
            }
            pather.StopDead();
            pawn.jobs?.EndCurrentJob(JobCondition.Incompletable);
        }

        private void TickSubmerged(Pawn pawn)
        {
            // Wake puffs: a low dust line where it moves. Drawn for the player only (the pawn
            // itself is invisible); the lasting half of the wake is the trough record below.
            if (pawn.IsHashIntervalTick(Math.Max(1, Ext.wakeIntervalTicks)) && pawn.pather != null && pawn.pather.Moving)
            {
                if (Ext.NewSign)
                {
                    // the V and the swell are the sign: one thin pale puff, and no dark one (they lay over the V as a grey smear)
                    FleckMaker.ThrowDustPuffThick(pawn.DrawPos, pawn.Map, 0.35f + 0.12f * pawn.BodySize, new Color(Ext.wakeColor.r, Ext.wakeColor.g, Ext.wakeColor.b, Ext.wakeColor.a * 0.35f));
                }
                else
                {
                    FleckMaker.ThrowDustPuffThick(pawn.DrawPos, pawn.Map, 0.6f + 0.25f * pawn.BodySize, Ext.wakeColor);
                }
                if (!Ext.NewSign && Ext.wakeDarkColor.a > 0f && pawn.IsHashIntervalTick(Math.Max(1, Ext.wakeIntervalTicks) * 2))
                {
                    // ST-9: a darker puff every second interval, a dust line that reads on pale sand
                    FleckMaker.ThrowDustPuffThick(pawn.DrawPos + new Vector3(Rand.Range(-0.25f, 0.25f), 0f, Rand.Range(-0.25f, 0.25f)),
                        pawn.Map, 0.8f + 0.3f * pawn.BodySize, Ext.wakeDarkColor);
                }
                if (Ext.wakeFleck != null)
                {
                    FleckCreationData tell = FleckMaker.GetDataStatic(pawn.DrawPos, pawn.Map, Ext.wakeFleck, Ext.wakeFleckScale);
                    IntVec3 dir = pawn.pather.nextCell - pawn.Position;
                    tell.rotation = (dir == IntVec3.Zero ? 0f : dir.AngleFlat) + Ext.wakeFleckAngleOffset;
                    pawn.Map.flecks.CreateFleck(tell);
                }
            }

            // A drag: a submerged swimmer hauling a corpse scores the sand cell by cell.
            if (Ext.dragFilth != null && pawn.Position != lastCell
                && pawn.carryTracker?.CarriedThing is Corpse)
            {
                FilthMaker.TryMakeFilth(pawn.Position, pawn.Map, Ext.dragFilth, 1);
            }
            if (pawn.Position != lastCell)
            {
                RecordWakeTrough(pawn, lastCell);
                lastTravelTick = Find.TickManager.TicksGame;
            }
            lastCell = pawn.Position;

            MaintainRumble(pawn);
        }

        private static readonly int[] troughXs = new int[4], troughZs = new int[4];

        /// <summary>
        /// STILLSAND_SAND_SWIM_REMAINDER_1 §1: lay the wake trough onto the shared track grid.
        /// The cell it entered is recorded by the grid's own cell-entry postfix (flagged invisible,
        /// as the swimmer is); this writes the flanking cells RM_SandSwimKernel.WakeTroughOffsets
        /// names, each only where that cell is swim ground with a track surface. No filth Thing.
        /// </summary>
        private void RecordWakeTrough(Pawn pawn, IntVec3 from)
        {
            if (!RM_CreatureBehaviorsSettings.tracksEnabled || !from.IsValid) return;
            IntVec3 step = pawn.Position - from;
            if (Math.Abs(step.x) > 1 || Math.Abs(step.z) > 1) return;   // a teleport or a spawn, not a step
            Map map = pawn.Map;
            RM_MapComponent_TrackGrid grid = RM_MapComponent_TrackGrid.For(map);
            if (grid == null) return;
            int n = RM_SandSwimKernel.WakeTroughOffsets(step.x, step.z, pawn.BodySize, troughXs, troughZs);
            for (int i = 0; i < n; i++)
            {
                IntVec3 c = new IntVec3(pawn.Position.x + troughXs[i], 0, pawn.Position.z + troughZs[i]);
                if (!c.InBounds(map) || !RM_SandSwimUtility.IsSwimTerrain(c, map, Ext)) continue;
                RM_TrackSurfaceExtension surface = RM_TrackGridPatches.SurfaceAt(c, map);
                if (surface != null && grid.RecordPrint(c, pawn, surface))
                {
                    RM_TrackGridDiag.NotedTrough(pawn);
                }
            }
        }

        private static Thing CurrentAttackTarget(Pawn pawn, bool anyThing)
        {
            Job job = pawn.CurJob;
            if (job == null)
            {
                return null;
            }
            if (job.def != JobDefOf.AttackMelee && job.def != JobDefOf.PredatorHunt)
            {
                return null;
            }
            Thing t = job.targetA.Thing;
            return t is Pawn || (anyThing && t != null) ? t : null;
        }

        private void Submerge(Pawn pawn)
        {
            if (Submerged || pawn.health == null || Ext?.submergedHediff == null)
            {
                return; // no submergedHediff configured (ConfigErrors already reports it) — never MakeHediff(null)
            }
            pawn.health.AddHediff(HediffMaker.MakeHediff(Ext.submergedHediff, pawn)); // Invisibility comp's PostAdd hides it
        }

        private void Surface(Pawn pawn, bool breach)
        {
            EndRumble();
            if (pawn.health == null || Ext.submergedHediff == null)
            {
                return;
            }
            Hediff h = pawn.health.hediffSet.GetFirstHediffOfDef(Ext.submergedHediff);
            if (h == null)
            {
                return;
            }
            pawn.GetInvisibilityComp()?.BecomeVisible(instant: true);
            pawn.health.RemoveHediff(h);
            if (breach)
            {
                Breach(pawn);
            }
        }

        /// <summary>LEANINGSCRUBFAUNA_BUILD_STUBBED_BEHAVIOURS: another mod's event drives the swimmer up (LeaningScrub's
        /// runway bloom erupting under the surrik). Submerged: it breaks out (dust, sound, stagger) as when struck.
        /// Already up: it just stays up for surfacedTicks, so it cannot dive straight back under the bloom.
        /// No-op when sandSwimEnabled is off (CompTick has surfaced it already) or the pawn is not spawned.</summary>
        public void ForceSurface()
        {
            if (!(parent is Pawn pawn) || !pawn.Spawned || pawn.Dead || Ext == null || !RM_CreatureBehaviorsSettings.sandSwimEnabled)
            {
                return;
            }
            if (Submerged)
            {
                Surface(pawn, breach: true);
            }
            else
            {
                surfacedUntilTick = RM_SandSwimKernel.BreachUntil(Find.TickManager.TicksGame, Ext.surfacedTicks);
            }
        }

        private void Breach(Pawn pawn)
        {
            surfacedUntilTick = RM_SandSwimKernel.BreachUntil(Find.TickManager.TicksGame, Ext.surfacedTicks);
            if (!pawn.Spawned)
            {
                return;
            }
            lastBreachTick = Find.TickManager.TicksGame;
            Vector3 loc = pawn.DrawPos;
            Color burst = Ext.breachColor.a > 0f ? Ext.breachColor : Ext.wakeColor;
            for (int i = 0; i < 3; i++)
            {
                FleckMaker.ThrowDustPuffThick(loc + new Vector3(Rand.Range(-0.4f, 0.4f), 0f, Rand.Range(-0.4f, 0.4f)),
                    pawn.Map, 1.2f + 0.3f * pawn.BodySize, new Color(burst.r, burst.g, burst.b, 0.9f));
            }
            ThrowBreachRing(pawn, loc, burst);
            Ext.breachSound?.PlayOneShot(new TargetInfo(pawn.Position, pawn.Map));
            if (Ext.breachStaggerTicks > 0)
            {
                pawn.stances?.stagger?.StaggerFor(Ext.breachStaggerTicks);
            }
        }

        /// <summary>ST-9: the ring of spray and the scar (both optional, from the extension).</summary>
        private void ThrowBreachRing(Pawn pawn, Vector3 loc, Color burst)
        {
            Map map = pawn.Map;
            if (Ext.breachScar != null && pawn.Position.ShouldSpawnMotesAt(map))
            {
                MoteMaker.MakeStaticMote(pawn.Position.ToVector3Shifted(), map, Ext.breachScar,
                    Ext.breachScarScale * Mathf.Clamp(0.8f + 0.25f * pawn.BodySize, 0.8f, 2f));
            }
            if (Ext.breachSprayFleck == null || Ext.breachSprayCount <= 0 || !loc.ShouldSpawnMotesAt(map))
            {
                return;
            }
            int n = Ext.breachSprayCount;
            float start = Rand.Range(0f, 360f);
            for (int i = 0; i < n; i++)
            {
                float angle = start + i * 360f / n + Rand.Range(-10f, 10f);
                Vector3 off = Quaternion.AngleAxis(angle, Vector3.up) * Vector3.forward * 0.35f;
                FleckCreationData d = FleckMaker.GetDataStatic(loc + off, map, Ext.breachSprayFleck, Rand.Range(0.7f, 1.1f));
                d.velocityAngle = angle;
                d.velocitySpeed = Rand.Range(2.2f, 3.6f);
                d.rotationRate = Rand.Range(-120f, 120f);
                d.rotation = Rand.Range(0f, 360f);
                d.instanceColor = new Color(burst.r, burst.g, burst.b, 1f);
                map.flecks.CreateFleck(d);
            }
        }

        private static readonly Dictionary<string, Material> humpMats = new Dictionary<string, Material>();

        /// <summary>ST-9: a submerged swimmer on the move shows a raised hump of sand where it is (the pawn itself is
        /// drawn invisible). Drawn only when the pawn is drawn (spawned, in view), only with humpTexPath set.</summary>
        public override void PostDraw()
        {
            base.PostDraw();
            if (Ext != null && (Ext.NewSign || act != RM_SwimAct.None) && RM_CreatureBehaviorsSettings.sandSwimEnabled && parent is Pawn drawn)
            {
                DrawNewSign(drawn);
                return;
            }
            if (Ext?.humpTexPath == null || !RM_CreatureBehaviorsSettings.sandSwimEnabled || !(parent is Pawn pawn)
                || pawn.pather == null || !pawn.pather.Moving || !Submerged)
            {
                return;
            }
            if (!humpMats.TryGetValue(Ext.humpTexPath, out Material mat))
            {
                mat = MaterialPool.MatFrom(Ext.humpTexPath, ShaderDatabase.Transparent);
                humpMats[Ext.humpTexPath] = mat;
            }
            Vector3 at = pawn.DrawPos;
            at.y = AltitudeLayer.Filth.AltitudeFor() + 0.01f;
            float pulse = 1f + 0.06f * Mathf.Sin((Find.TickManager.TicksGame + pawn.thingIDNumber) * 0.25f);
            float size = Ext.humpDrawSize;
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(at, Quaternion.identity, new Vector3(size * pulse, 1f, size / pulse)), mat, 0);
        }

        public override void PostPostApplyDamage(DamageInfo dinfo, float totalDamageDealt)
        {
            base.PostPostApplyDamage(dinfo, totalDamageDealt);
            if (Ext != null && NewFight)
            {
                // SAND_SWIMMING: nothing drives it up; hurt enough while it holds, it lets go
                if (act == RM_SwimAct.Hold) holdDamage += totalDamageDealt;
                return;
            }
            if (parent is Pawn pawn && pawn.Spawned && !pawn.Dead && Ext != null && Submerged)
            {
                Surface(pawn, breach: true); // struck: driven up
            }
        }

        private void MaintainRumble(Pawn pawn)
        {
            if (Ext.rumbleSound == null || RM_CreatureBehaviorsSettings.sandSwimRumbleVolume <= 0f
                || Find.TickManager.TicksGame - lastTravelTick > RumbleAfterTravel      // it is the sound of sand pushed aside: a swimmer at rest makes none
                || (RM_WeatherSenseExtension.On(pawn.Map)?.drownsRumble ?? false))
            {
                EndRumble();
                return;
            }
            if (rumble != null && !rumble.Ended && rumbleVolumeSetting != RM_CreatureBehaviorsSettings.sandSwimRumbleVolume)
            {
                EndRumble(); // volume slider moved: recreate at the new level
            }
            if (rumble == null || rumble.Ended)
            {
                SoundInfo info = SoundInfo.InMap(pawn, MaintenanceType.PerTick);
                rumbleVolumeSetting = RM_CreatureBehaviorsSettings.sandSwimRumbleVolume;
                info.volumeFactor = Mathf.Clamp(pawn.BodySize / 2f, 0.25f, 3f) * rumbleVolumeSetting;
                rumble = Ext.rumbleSound.TrySpawnSustainer(info);
            }
            rumble?.Maintain();
        }

        private void EndRumble()
        {
            if (rumble != null && !rumble.Ended)
            {
                rumble.End();
            }
            rumble = null;
        }

        private void EnsureMarker(Pawn pawn)
        {
            if (pawn?.health == null || Ext?.swimmerMarkerHediff == null)
            {
                return;
            }
            if (pawn.health.hediffSet.GetFirstHediffOfDef(Ext.swimmerMarkerHediff) == null)
            {
                pawn.health.AddHediff(HediffMaker.MakeHediff(Ext.swimmerMarkerHediff, pawn));
            }
        }

        /// <summary>§2 No vanishing. Called by the marker hediff for every pawn this swimmer kills.</summary>
        public void Notify_SwimmerKilled(Pawn victim)
        {
            Pawn pawn = parent as Pawn;
            Map map = victim?.MapHeld ?? pawn?.MapHeld;
            if (pawn == null || victim == null || map == null || Ext == null || !RM_CreatureBehaviorsSettings.sandSwimEnabled)
            {
                return; // option off: swimmers walk, so a kill is an ordinary kill
            }
            IntVec3 at = victim.PositionHeld;
            if (!RM_SandSwimUtility.IsSwimTerrain(at, map, Ext))
            {
                return; // killed on hard ground, in plain view — an ordinary kill, no take
            }

            ThingDef funnel = Ext.takeFilth ?? DefDatabase<ThingDef>.GetNamedSilentFail("Filth_Sand");
            if (funnel != null)
            {
                FilthMaker.TryMakeFilth(at, map, funnel, 1);
            }

            // The corpse is deliberately LEFT where it fell: it is the swimmer's meal (PredatorHunt
            // eats it in place, submerged and unseen), and removing it would break the food chain and
            // send the swimmer out to kill again. So the text says struck down, never "pulled down"
            // (SANDSWIM_TAKE_FUNNEL_NEVER_PLACED_1).
            string medium = Ext.mediumLabel ?? "sand";
            string text = "Something under the " + medium + " came up beneath " + victim.LabelShort
                + " and struck " + (victim.RaceProps != null && victim.RaceProps.Humanlike ? "them" : "it") + " down. A collapsed funnel of " + medium + " marks the place. It was a "
                + pawn.KindLabel + ".";
            bool playerConcern = victim.Faction == Faction.OfPlayer || victim.HostFaction == Faction.OfPlayer;
            if (playerConcern)
            {
                Find.LetterStack.ReceiveLetter("Taken under: " + victim.LabelShort, text,
                    LetterDefOf.NegativeEvent, new LookTargets(new TargetInfo(at, map)));
            }
            else if (map == Find.CurrentMap)
            {
                // Wild losses get a message, not a letter: the funnel is the sign, and a letter per
                // wild kill would bury the stack.
                Messages.Message(text, new LookTargets(new TargetInfo(at, map)), MessageTypeDefOf.NeutralEvent, historical: false);
            }
        }

        public override string CompInspectStringExtra()
        {
            return Submerged ? "RM_Pane_SandSwim_Submerged".Translate(Medium) : null;
        }

        private string Medium => Ext?.mediumLabel ?? "sand";

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            string report = "RM_Card_SandSwim_TravelsReport".Translate();
            if (Ext != null && !Ext.swimTerrains.NullOrEmpty())
            {
                report += "\n\n" + "RM_Card_SandSwim_Terrains".Translate(Ext.swimTerrains.ConvertAll(t => t.label).ToCommaList());
            }
            yield return RM_PaneText.Row(parent, "RM_Card_SandSwim_Travels".Translate(), Medium,
                report, 0);
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref surfacedUntilTick, "rmSandSwimSurfacedUntil", -1);
        }
    }

    /// <summary>The marker hediff's comp: forwards the swimmer's kills to RM_CompSandSwim and
    /// keeps the marker out of the health tab.</summary>
    public class RM_HediffCompProperties_SandSwimmer : HediffCompProperties
    {
        public RM_HediffCompProperties_SandSwimmer()
        {
            compClass = typeof(RM_HediffComp_SandSwimmer);
        }
    }

    public class RM_HediffComp_SandSwimmer : HediffComp
    {
        public override bool CompDisallowVisible()
        {
            return true;
        }

        public override void Notify_KilledPawn(Pawn victim, DamageInfo? dinfo)
        {
            base.Notify_KilledPawn(victim, dinfo);
            Pawn.GetComp<RM_CompSandSwim>()?.Notify_SwimmerKilled(victim);
        }
    }

    public static class RM_SandSwimUtility
    {
        private static readonly HashSet<TerrainDef> DefaultSwimTerrains = new HashSet<TerrainDef>();
        private static bool defaultsBuilt;

        public static bool IsSwimTerrain(IntVec3 c, Map map, RM_SandSwimExtension ext)
        {
            if (map == null || !c.InBounds(map))
            {
                return false;
            }
            TerrainDef t = c.GetTerrain(map);
            if (t == null)
            {
                return false;
            }
            if (ext?.swimTerrains != null && ext.swimTerrains.Count > 0)
            {
                return ext.swimTerrains.Contains(t);
            }
            EnsureDefaults();
            return DefaultSwimTerrains.Contains(t);
        }

        private static void EnsureDefaults()
        {
            if (defaultsBuilt)
            {
                return;
            }
            defaultsBuilt = true;
            foreach (string n in new[] { "Sand", "SoftSand", "RM_DeepSand" })
            {
                TerrainDef t = DefDatabase<TerrainDef>.GetNamedSilentFail(n);
                if (t != null)
                {
                    DefaultSwimTerrains.Add(t);
                }
            }
        }

        /// <summary>§4: "a pawn with no water in it" — by race flag (organic flesh), never a
        /// defName list. Mechanoids and droids are not.</summary>
        public static bool HasWaterInIt(Pawn p)
        {
            return p?.RaceProps != null && p.RaceProps.IsFlesh;
        }

        /// <summary>§8, the piinnok hook (WATCHER_CREATURES_MOD_1): submerged swimmers with body
        /// size at least minBodySize within radius of cell. Returns the count; fills results
        /// when given.</summary>
        public static int SubmergedSwimmersNear(Map map, IntVec3 cell, float radius, float minBodySize, List<Pawn> results = null)
        {
            if (map == null)
            {
                return 0;
            }
            int count = 0;
            float r2 = radius * radius;
            IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (p.BodySize < minBodySize || (p.Position - cell).LengthHorizontalSquared > r2)
                {
                    continue;
                }
                RM_CompSandSwim comp = p.GetComp<RM_CompSandSwim>();
                if (comp != null && comp.Submerged)
                {
                    count++;
                    results?.Add(p);
                }
            }
            return count;
        }
    }

    /// <summary>Gives every race carrying RM_SandSwimExtension its RM_CompSandSwim, so a consumer
    /// writes one extension and nothing else (§3).</summary>
    [StaticConstructorOnStartup]
    public static class RM_SandSwimStartup
    {
        /// <summary>
        /// The comp class that already hides this race under the ground, or null. RM_CompDrumLure
        /// with a submersionHediff (the drazzik) and the Sarlacc mod's CompSarlaccSwimmer (matched by
        /// name: a separate assembly) each own their pawn's visibility.
        /// </summary>
        public static string OtherSubmersionOwner(ThingDef def)
        {
            if (def?.comps == null) return null;
            foreach (CompProperties cp in def.comps)
            {
                if (cp is RM_CompProperties_DrumLure lure && lure.submersionHediff != null) return "RM_CompDrumLure";
                if (cp.GetType().Name == "CompProperties_SarlaccSwimmer") return "CompSarlaccSwimmer";
            }
            return null;
        }

        static RM_SandSwimStartup()
        {
            foreach (ThingDef def in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (def.race == null || !def.HasModExtension<RM_SandSwimExtension>())
                {
                    continue;
                }
                if (def.comps == null)
                {
                    def.comps = new List<CompProperties>();
                }
                string owner = OtherSubmersionOwner(def);
                if (owner != null)
                {
                    // One visibility owner per swimmer (STILLSAND_SAND_SWIM_REMAINDER_1 §3): two comps
                    // toggling invisibility hediffs on one pawn fight, so the race's own comp wins.
                    Log.Warning("[RM CreatureBehaviors] " + def.defName + " carries RM_SandSwimExtension but " + owner
                        + " already owns its submersion; the sand-swim comp is not added.");
                    continue;
                }
                if (!def.comps.Exists(c => c is RM_CompProperties_SandSwim))
                {
                    def.comps.Add(new RM_CompProperties_SandSwim());
                }
            }
        }
    }
}
