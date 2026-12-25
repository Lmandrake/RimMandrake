using System;
using System.Collections.Generic;
using System.Text;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.Sound;
using RimMandrake.Shared.PowderEdge;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>The attack act in progress (its int is what RM_SandSwimKernel.Stage takes).</summary>
    public enum RM_SwimAct { None = 0, Still = 1, Ring = 2, Dome = 3, Air = 4, Hold = 5, Sink = 6 }

    // ════════════════════════════════════════════════════════════════════
    // SAND_SWIMMING (Stillsand 0.2.0, concept/SAND_SWIMMING.md): how a swimmer with a fightKind attacks, and what
    // every swimmer with a swellLength shows. A swimmer with neither is untouched (RM_CompSandSwim.cs as before).
    //
    //   Leaps / OneArc:  [still] -> [dome] -> air (one strike as it passes over) -> under, rest, again
    //   WaistDeep:       [still] -> [ring of tips round the victim] -> [dome beside it] -> hold -> sink -> under, rest
    //
    // An act is never saved: after a load the swimmer is under the sand and starts again.
    // ════════════════════════════════════════════════════════════════════
    public partial class RM_CompSandSwim
    {
        private RM_SwimAct act;
        private int actStart, actEnd, ringStart = -99999, holdStart;
        private Vector3 actFrom, actTo, actAim;          // ground positions
        private float strikeAtT;
        private Pawn actVictim;
        private int deepUntil;
        private bool struck, striking;
        private float holdDamage;
        private int lastAttackEnd = -99999;
        private float heading;
        private bool headingSet;
        private int nextBankTick, nextColonistCheck;
        private bool colonistNear;
        private int sunSide;
        private RM_SwimStage stage;
        private Mesh bodyMesh, shadowMesh;
        private Mesh edgeFeatherMesh, edgeFootMesh;
        private Mesh edgeShadowMesh;   // 0.3.4: the uneven edge where the sand meets the body (RM_PowderEdge)
        private int edgeGrainTick;

        public RM_SwimAct Act => act;
        public RM_SwimStage Stage => stage;
        public Pawn ActVictim => actVictim;
        private bool NewFight => Ext.fightKind != RM_SwimFight.Surface;

        // counters for the live checks (bridge: RM_SandSwimProbe.State)
        public static int attacksStarted, strikesLanded, strikesMissed, holdsBroken, attacksAborted;

        /// <summary>Pawns whose body this comp draws itself (in the air, waist-deep). Written only in ticks.</summary>
        internal static readonly Dictionary<int, RM_CompSandSwim> ownDraw = new Dictionary<int, RM_CompSandSwim>();
        internal static volatile int ownDrawCount;

        /// <summary>A new game or a loaded one: entries of the game before it would hide a pawn of this one that has
        /// the same id. Called when a map's relief component is made; keeps the entries of maps still in play.</summary>
        internal static void PruneOwnDraw()
        {
            if (ownDraw.Count == 0) return;
            List<Map> maps = Current.Game?.Maps;
            List<int> gone = null;
            foreach (KeyValuePair<int, RM_CompSandSwim> kv in ownDraw)
            {
                Map m = kv.Value?.parent?.MapHeld;
                if (m == null || maps == null || !maps.Contains(m)) (gone ?? (gone = new List<int>())).Add(kv.Key);
            }
            if (gone != null) foreach (int id in gone) ownDraw.Remove(id);
            ownDrawCount = ownDraw.Count;
        }

        private Rot4 actRot = Rot4.East;      // the facing of the act: the stance turns the pawn to its victim, the picture keeps this
        private float airReach = 0.33f;       // read on draw worker threads: set in ticks, plain value

        private void OwnDraw(bool on)
        {
            int id = parent.thingIDNumber;
            if (on) ownDraw[id] = this; else ownDraw.Remove(id);
            ownDrawCount = ownDraw.Count;
        }

        private void ClearAct()
        {
            if (act == RM_SwimAct.None) return;
            act = RM_SwimAct.None;
            actVictim = null;
            striking = false;
            OwnDraw(false);
        }

        private static Vector3 Ground(IntVec3 c) { Vector3 v = c.ToVector3Shifted(); v.y = 0f; return v; }
        private static Vector3 Ground(Vector3 v) { v.y = 0f; return v; }
        private static float Dist(Vector3 a, Vector3 b) { float dx = a.x - b.x, dz = a.z - b.z; return Mathf.Sqrt(dx * dx + dz * dz); }

        private bool CanTake(Pawn pawn, Pawn victim)
        {
            return victim != null && victim.Spawned && !victim.Dead && victim.Map == pawn.Map
                && RM_SandSwimUtility.IsSwimTerrain(victim.Position, pawn.Map, Ext)
                && (!RM_CreatureBehaviorsSettings.sandSwimDroidImmunity || RM_SandSwimUtility.HasWaterInIt(victim));
        }

        private void Busy(Pawn pawn, int ticks)
        {
            // a busy stance holds the body where it is and leaves its job alone (the pather and the melee toil both wait)
            pawn.stances?.SetStance(new Stance_Cooldown(Math.Max(1, ticks), actVictim, null));
        }

        private void Begin(Pawn pawn, RM_SwimAct a, int now, int ticks)
        {
            act = a;
            actStart = now;
            actEnd = now + Math.Max(1, ticks);
            Busy(pawn, ticks + 1);
        }

        /// <summary>Runs the act, or starts one. True: the act owns this tick (the old evaluation is skipped).</summary>
        /// <summary>An attack (still, ring, dome, air, hold or sink) is running: do not give this animal another job.</summary>
        public bool ActRunning => act != RM_SwimAct.None;

        /// <summary>It lies deep after an attack and will not start another before this ends.</summary>
        public bool Resting => Find.TickManager.TicksGame < deepUntil;

        private int funnelStart;

        /// <summary>Probe: ticks on which a storm kept it from starting an attack. Never saved.</summary>
        public int stormDeaf;

        private bool TickAct(Pawn pawn)
        {
            int now = Find.TickManager.TicksGame;
            if (act == RM_SwimAct.None)
            {
                if (!NewFight || now < deepUntil || !Submerged) return false;
                // a storm that is all vibration (the dune gale): it cannot pick a footstep out of it, and starts nothing
                RM_WeatherSenseExtension sense = RM_WeatherSenseExtension.On(pawn.Map);
                if (sense != null && sense.swimmerSenseChance < 0.5f) { stormDeaf++; return false; }
                Pawn victim = CurrentAttackTarget(pawn, false) as Pawn;
                if (victim == null || !CanTake(pawn, victim)) return false;
                float r = Ext.warnRangeCells;
                if ((victim.Position - pawn.Position).LengthHorizontalSquared > r * r) return false;
                actVictim = victim;
                struck = false;
                attacksStarted++;
                bool again = Ext.fightKind == RM_SwimFight.Leaps && now - lastAttackEnd < 600;
                if (Ext.warning == RM_SwimWarning.Still && Ext.warningTicks > 0 && !again)
                {
                    EndRumble();                       // the rumble cuts out: the stop is the warning
                    Begin(pawn, RM_SwimAct.Still, now, Ext.warningTicks);
                }
                else
                {
                    AfterStill(pawn, now);
                }
                stage = RM_SandSwimKernel.Stage((int)act, Submerged, false, true, 0, Ext.commitRangeCells, now, deepUntil);
                return act != RM_SwimAct.None;
            }

            if (act != RM_SwimAct.Air && act != RM_SwimAct.Sink && !CanTakeStill(pawn))
            {
                if (act == RM_SwimAct.Hold) StartSink(pawn, now); else Abort(pawn, now);
                return true;
            }

            switch (act)
            {
                case RM_SwimAct.Still:
                    if (now >= actEnd) AfterStill(pawn, now);
                    break;
                case RM_SwimAct.Ring:
                    HoldVictim(pawn);
                    TickRing(pawn, now);
                    if (now >= actEnd) GoBeside(pawn, now);
                    break;
                case RM_SwimAct.Dome:
                    if (Ext.fightKind == RM_SwimFight.WaistDeep) HoldVictim(pawn);
                    if (now >= actEnd)
                    {
                        if (Ext.fightKind == RM_SwimFight.WaistDeep) StartHold(pawn, now); else StartAir(pawn, now);
                    }
                    break;
                case RM_SwimAct.Air:
                    TickAir(pawn, now);
                    break;
                case RM_SwimAct.Hold:
                    TickHold(pawn, now);
                    break;
                case RM_SwimAct.Sink:
                    if (now >= actEnd) GoUnder(pawn, now, Ground(pawn.Position));
                    break;
            }
            stage = RM_SandSwimKernel.Stage((int)act, Submerged, false, true, 0, Ext.commitRangeCells, now, deepUntil);
            return true;
        }

        private bool CanTakeStill(Pawn pawn)
        {
            Pawn v = actVictim;
            return v != null && v.Spawned && !v.Dead && v.Map == pawn.Map;
        }

        private void Abort(Pawn pawn, int now)
        {
            attacksAborted++;
            ClearAct();
            deepUntil = now + 90;
            pawn.stances?.CancelBusyStanceHard();
            if (!Submerged) Submerge(pawn);
        }

        private void AfterStill(Pawn pawn, int now)
        {
            if (!CanTake(pawn, actVictim))
            {
                Abort(pawn, now);
                return;
            }
            if (Ext.fightKind == RM_SwimFight.WaistDeep)
            {
                actAim = Ground(actVictim.Position);
                if (Ext.ringTips > 0)
                {
                    ringStart = now;
                    Begin(pawn, RM_SwimAct.Ring, now, Ext.ringTicks);
                }
                else
                {
                    GoBeside(pawn, now);
                }
                return;
            }
            if (!PlanLeap(pawn))
            {
                Abort(pawn, now);
                return;
            }
            if (Ext.domeTicks > 0)
            {
                RM_MapComponent_SandRelief.For(pawn.Map)?.Dome(actFrom, Ext.domeCells, Ext.domeTicks + 4);
                Begin(pawn, RM_SwimAct.Dome, now, Ext.domeTicks);
            }
            else
            {
                StartAir(pawn, now);
            }
        }

        // ── the leap (Leaps, OneArc) ──

        /// <summary>From where it lies, over the place its victim will be, to sand on the far side.</summary>
        private bool PlanLeap(Pawn pawn)
        {
            Map map = pawn.Map;
            Pawn v = actVictim;
            actFrom = Ground(pawn.Position);
            Vector3 aim = Ground(v.Position);
            if (v.pather != null && v.pather.Moving && v.pather.nextCell.IsValid)
            {
                // lead a walking victim by the half leap it will walk; one that turns or stops is missed
                Vector3 step = (v.pather.nextCell - v.Position).ToVector3();
                float perTick = 1f / Mathf.Max(1f, v.TicksPerMoveCardinal);
                Vector3 led = aim + step.normalized * Mathf.Min(2.5f, perTick * (Ext.domeTicks + Ext.leapTicks * 0.5f));
                if (RM_SandSwimUtility.IsSwimTerrain(led.ToIntVec3(), map, Ext)) aim = led;
            }
            Vector3 dir = aim - actFrom;
            dir.y = 0f;
            if (dir.sqrMagnitude < 0.3f)
            {
                dir = Quaternion.AngleAxis(Rand.Range(0f, 360f), Vector3.up) * Vector3.forward;
            }
            dir.Normalize();
            actAim = aim;
            float[] turns = { 0f, 25f, -25f, 50f, -50f, 80f, -80f };
            for (float d = Ext.leapBeyondCells; d >= 0.99f; d -= 0.5f)
            {
                for (int i = 0; i < turns.Length; i++)
                {
                    Vector3 end = aim + Quaternion.AngleAxis(turns[i], Vector3.up) * dir * d;
                    IntVec3 c = end.ToIntVec3();
                    if (!c.InBounds(map) || !RM_SandSwimUtility.IsSwimTerrain(c, map, Ext) || !c.Standable(map)) continue;
                    actTo = Ground(c);
                    strikeAtT = RM_SandSwimKernel.StrikeAt(Dist(actFrom, actAim), Dist(actFrom, actAim) + Dist(actAim, actTo));
                    return true;
                }
            }
            return false;
        }

        private void StartAir(Pawn pawn, int now)
        {
            Map map = pawn.Map;
            Surface(pawn, breach: false);
            lastBreachTick = now;
            Vector3 d = actTo - actFrom;
            if (Mathf.Abs(d.x) >= Mathf.Abs(d.z) * 0.6f) pawn.Rotation = d.x >= 0f ? Rot4.East : Rot4.West;
            else pawn.Rotation = d.z >= 0f ? Rot4.North : Rot4.South;
            actRot = pawn.Rotation;
            airReach = 0.33f * (pawn.Drawer?.renderer?.BodyGraphic?.drawSize.y ?? 1f);
            RM_MapComponent_SandRelief relief = RM_MapComponent_SandRelief.For(map);
            if (relief != null)
            {
                relief.Clods(actFrom, Ext.collarRadius, Ext.clodsOut, Mathf.Clamp(0.7f + 0.15f * pawn.BodySize, 0.8f, 2.2f));
                relief.Pit(actFrom, Ext.collarRadius * 1.15f, Ext.pitFillTicks);
            }
            Ext.breachSound?.PlayOneShot(new TargetInfo(pawn.Position, map));
            Begin(pawn, RM_SwimAct.Air, now, Ext.leapTicks);
            OwnDraw(true);
        }

        private void TickAir(Pawn pawn, int now)
        {
            float t = (now - actStart) / (float)Math.Max(1, actEnd - actStart);
            if (!struck && t >= strikeAtT)
            {
                struck = true;
                Strike(pawn, now);
            }
            if (now >= actEnd)
            {
                IntVec3 c = actTo.ToIntVec3();
                if (c.InBounds(pawn.Map) && pawn.Position != c)
                {
                    pawn.Position = c;
                }
                pawn.Notify_Teleported(false, true);
                GoUnder(pawn, now, actTo);
            }
        }

        /// <summary>The one blow of a leap, as the body passes over. A victim that is no longer there is missed.</summary>
        private void Strike(Pawn pawn, int now)
        {
            Pawn v = actVictim;
            if (v == null || !v.Spawned || v.Dead || v.Map != pawn.Map || Dist(Ground(v.DrawPos), actAim) > 1.6f)
            {
                strikesMissed++;
                return;
            }
            IntVec3 over = v.Position;
            if (!RM_SandSwimUtility.IsSwimTerrain(over, pawn.Map, Ext))
            {
                strikesMissed++;                      // it reached firm ground in time: nothing comes up there
                return;
            }
            if (pawn.Position != over)
            {
                pawn.Position = over;                 // the body is over the victim at this moment: the blow is in reach
            }
            pawn.stances?.CancelBusyStanceHard();
            striking = true;
            try
            {
                float before = v.health?.summaryHealth?.SummaryHealthPercent ?? 1f;
                bool tried = pawn.meleeVerbs != null && pawn.meleeVerbs.TryMeleeAttack(v, null, true);
                // One arc, one body (SAND_SWIMMING, the muurrok): its jaws close until the one it marked is dead. Still the
                // game's own blows, so armour counts; eight are the most one arc gives.
                for (int k = 0; tried && k < 7 && Ext.fightKind == RM_SwimFight.OneArc && v.Spawned && !v.Dead; k++)
                {
                    pawn.stances?.CancelBusyStanceHard();
                    pawn.meleeVerbs.TryMeleeAttack(v, null, true);
                }
                bool hurt = v.Dead || v.Destroyed || (v.health?.summaryHealth?.SummaryHealthPercent ?? 1f) < before - 0.0001f;
                if (tried && hurt) strikesLanded++; else strikesMissed++;
            }
            finally
            {
                striking = false;
            }
            if (pawn.Spawned && !pawn.Dead) Busy(pawn, actEnd - now + 1);
        }

        /// <summary>Back under: clods, a pit that fills, and the rest before the next attack.</summary>
        private void GoUnder(Pawn pawn, int now, Vector3 at)
        {
            ClearAct();
            lastAttackEnd = now;
            deepUntil = now + Ext.leapRestTicks;
            if (!pawn.Spawned || pawn.Dead) return;
            pawn.stances?.CancelBusyStanceHard();
            Submerge(pawn);
            if (Ext.staysPut && CurrentAttackTarget(pawn, false) != null)
            {
                pawn.jobs?.EndCurrentJob(JobCondition.Incompletable); // it has lost them: it does not follow
            }
            RM_MapComponent_SandRelief relief = RM_MapComponent_SandRelief.For(pawn.Map);
            if (relief != null)
            {
                relief.Clods(at, Ext.collarRadius, Ext.clodsIn, Mathf.Clamp(0.6f + 0.1f * pawn.BodySize, 0.7f, 1.8f));
                relief.Pit(at, Ext.funnelCells > 0f ? Ext.funnelCells * 0.5f : Ext.collarRadius * 1.15f, Ext.pitFillTicks);
            }
        }

        // ── the hold (WaistDeep) ──

        private void HoldVictim(Pawn pawn)
        {
            Pawn v = actVictim;
            if (!Ext.holdsVictim || v?.stances?.stunner == null || !pawn.IsHashIntervalTick(15)) return;
            v.stances.stunner.StunFor(20, pawn, addBattleLog: false, showMote: false);
        }

        private void TickRing(Pawn pawn, int now)
        {
            // a clod or two where each tip breaks the sand
            int n = Math.Max(1, Ext.ringTips);
            int per = Math.Max(1, Ext.ringTicks / n);
            if ((now - actStart) % per != 0) return;
            int i = (now - actStart) / per;
            if (i >= n) return;
            RM_MapComponent_SandRelief.For(pawn.Map)?.Clods(TipPos(i), 0.15f, 2, 0.5f);
        }

        private Vector3 TipPos(int i)
        {
            int n = Math.Max(1, Ext.ringTips);
            // one after another round the ring, starting behind the victim
            float a = (100f + i * 360f / n) * Mathf.Deg2Rad;
            return actAim + new Vector3(Mathf.Cos(a) * Ext.ringRadius, 0f, Mathf.Sin(a) * Ext.ringRadius * 0.85f);
        }

        /// <summary>Under the sand to a place beside the victim, where the body will dome up.</summary>
        private void GoBeside(Pawn pawn, int now)
        {
            Map map = pawn.Map;
            Pawn v = actVictim;
            IntVec3 best = IntVec3.Invalid;
            int bestD = int.MaxValue;
            for (int i = 0; i < 8; i++)
            {
                IntVec3 c = v.Position + GenAdj.AdjacentCells[i];
                if (!c.InBounds(map) || !RM_SandSwimUtility.IsSwimTerrain(c, map, Ext) || !c.Standable(map)) continue;
                // beside, not in front of or behind: the body and its victim then stand side by side on the screen
                int d = (c - pawn.Position).LengthHorizontalSquared + (c.z != v.Position.z ? 6 : 0);
                if (d < bestD) { bestD = d; best = c; }
            }
            if (!best.IsValid)
            {
                Abort(pawn, now);
                return;
            }
            if (pawn.Position != best)
            {
                pawn.Position = best;
                pawn.Notify_Teleported(false, true);
            }
            actFrom = Ground(best);
            if (Ext.funnelCells > 0f)
            {
                // the sand drops away under the victim's feet; the body comes up in the middle of the funnel
                funnelStart = now;
                RM_MapComponent_SandRelief.For(map)?.Clods(actFrom, Ext.funnelCells * 0.5f, Math.Max(4, Ext.clodsOut / 2), 0.5f);
                Begin(pawn, RM_SwimAct.Dome, now, Math.Max(1, Ext.funnelTicks));
            }
            else if (Ext.domeTicks > 0)
            {
                RM_MapComponent_SandRelief.For(map)?.Dome(actFrom, Ext.domeCells, Ext.domeTicks + 4);
                Begin(pawn, RM_SwimAct.Dome, now, Ext.domeTicks);
            }
            else
            {
                StartHold(pawn, now);
            }
        }

        private void StartHold(Pawn pawn, int now)
        {
            Map map = pawn.Map;
            Surface(pawn, breach: false);
            lastBreachTick = now;
            actFrom = Ground(pawn.Position);
            if (actVictim != null && actVictim.Position.x != pawn.Position.x)
            {
                pawn.Rotation = actVictim.Position.x > pawn.Position.x ? Rot4.East : Rot4.West;
            }
            else if (pawn.Rotation != Rot4.East && pawn.Rotation != Rot4.West)
            {
                pawn.Rotation = Rot4.East;            // it rears side-on: the cut is made for the side picture
            }
            actRot = pawn.Rotation;
            RM_MapComponent_SandRelief relief = RM_MapComponent_SandRelief.For(map);
            relief?.Clods(actFrom, Ext.collarRadius, Ext.clodsOut, Mathf.Clamp(0.7f + 0.15f * pawn.BodySize, 0.8f, 2.2f));
            Ext.breachSound?.PlayOneShot(new TargetInfo(pawn.Position, map));
            act = RM_SwimAct.Hold;
            actStart = holdStart = now;
            actEnd = now + Math.Max(30, Ext.surfacedTicks);
            holdDamage = 0f;
            Busy(pawn, Ext.riseTicks);
            OwnDraw(true);
        }

        private void TickHold(Pawn pawn, int now)
        {
            Pawn v = actVictim;
            bool inReach = v.Position.AdjacentTo8WayOrInside(pawn.Position);
            if ((now >= actEnd && !Ext.staysPut) || !inReach || v.Dead || Ground(pawn.Position) != actFrom
                || (Ext.holdBreakDamage > 0f && holdDamage >= Ext.holdBreakDamage))
            {
                if (holdDamage >= Ext.holdBreakDamage && Ext.holdBreakDamage > 0f) holdsBroken++;
                StartSink(pawn, now);
                return;
            }
            HoldVictim(pawn);
        }

        private void StartSink(Pawn pawn, int now)
        {
            act = RM_SwimAct.Sink;
            actStart = now;
            actEnd = now + Math.Max(1, Ext.sinkTicks);
            Busy(pawn, Ext.sinkTicks + 1);
            OwnDraw(true);
        }

        // ── what a swimmer under the sand shows (every swimmer with a swellLength) ──

        private void TickSign(Pawn pawn)
        {
            int now = Find.TickManager.TicksGame;
            Pawn_PathFollower pather = pawn.pather;
            bool moving = pather != null && pather.Moving && !(pawn.stances?.FullBodyBusy ?? false);
            if (moving && pather.nextCell.IsValid && pather.nextCell != pawn.Position)
            {
                float want = (pather.nextCell - pawn.Position).AngleFlat;
                heading = headingSet ? Mathf.LerpAngle(heading, want, 0.14f) : want;
                headingSet = true;
            }
            Thing target = CurrentAttackTarget(pawn, false);
            int distSq = target == null ? 0 : (target.Position - pawn.Position).LengthHorizontalSquared;
            stage = RM_SandSwimKernel.Stage(0, true, moving, target != null, distSq, Ext.commitRangeCells, now, deepUntil);
            Map map = pawn.Map;
            RM_MapComponent_SandRelief relief = RM_MapComponent_SandRelief.For(map);
            if (relief == null) return;
            Vector3 at = Ground(pawn.DrawPos);

            if (stage == RM_SwimStage.Deep)
            {
                if (Ext.showAlways || Ext.deepRingTicks <= 0) return;
                if (now >= nextColonistCheck)
                {
                    nextColonistCheck = now + 30;
                    colonistNear = false;
                    float r2 = Ext.deepSignRange * Ext.deepSignRange;
                    List<Pawn> crew = map.mapPawns.FreeColonistsSpawned;
                    for (int i = 0; i < crew.Count; i++)
                    {
                        if ((crew[i].Position - pawn.Position).LengthHorizontalSquared <= r2) { colonistNear = true; break; }
                    }
                }
                if (!colonistNear) return;
                int id = pawn.thingIDNumber;
                if ((now + id) % 5 == 0)
                {
                    relief.Grain(at + new Vector3(Rand.Range(-0.8f, 0.8f), 0f, Rand.Range(-0.8f, 0.8f)));
                }
                if ((now + id) % Ext.deepRingTicks == 0)
                {
                    relief.Ring(at, 0.25f, 1.15f, 40, 0.5f);
                }
                return;
            }

            // Cruising, Showing, Committed: the V. Each bank stands where it fell, slides out a little and sinks.
            if (now >= nextBankTick && moving)
            {
                float perTick = 1f / Mathf.Max(1f, pawn.TicksPerMoveCardinal);
                float size = Mathf.Max(0.5f, Ext.swellWidth * 0.85f);
                nextBankTick = now + Mathf.Clamp(Mathf.RoundToInt(0.5f * size / perTick), 2, 14);
                float half = stage == RM_SwimStage.Committed && Ext.wakeHalfAngleCommitted > 0f ? Ext.wakeHalfAngleCommitted : Ext.wakeHalfAngle;
                Vector2 f = RM_SandReliefBaker.Forward(heading);
                Vector3 fwd = new Vector3(f.x, 0f, f.y), right = new Vector3(f.y, 0f, -f.x);
                Vector3 nose = at + fwd * (Ext.swellLength * 0.12f);
                float slide = perTick * Mathf.Tan(half * Mathf.Deg2Rad);
                relief.Bank(nose + right * (Ext.swellWidth * 0.42f), heading + 180f - half, new Vector2(right.x, right.z) * slide, size, Ext.wakeBankTicks);
                relief.Bank(nose - right * (Ext.swellWidth * 0.42f), heading + 180f + half, new Vector2(-right.x, -right.z) * slide, size, Ext.wakeBankTicks);
                if (Ext.swellWidth >= 2f && now % 3 == 0)
                {
                    // a big swimmer pushes the sand ahead of it
                    relief.Ring(at + fwd * (Ext.swellLength * 0.55f), Ext.swellWidth * 0.35f, Ext.swellWidth * 1.0f, 55, 0.45f);
                }
            }

            if (Ext.showFlashes && moving)
            {
                // the mirror sail winks once each time the heading turns through the sun's line
                Vector2 f = RM_SandReliefBaker.Forward(heading), l = RM_SandReliefBaker.Light;
                int side = f.x * l.y - f.y * l.x >= 0f ? 1 : -1;
                if (sunSide != 0 && side != sunSide && at.ShouldSpawnMotesAt(map))
                {
                    FleckMaker.ThrowLightningGlow(at + new Vector3(0f, 0f, Ext.showSize * 0.4f), map, 1.6f);
                }
                sunSide = side;
            }
        }

        /// <summary>A swimmer that dies under the sand comes up whole, in a pit.</summary>
        public override void Notify_Killed(Map prevMap, DamageInfo? dinfo = null)
        {
            base.Notify_Killed(prevMap, dinfo);
            bool was = act != RM_SwimAct.None;
            ClearAct();
            if (prevMap == null || Ext == null || !Ext.NewSign || was) return;
            RM_MapComponent_SandRelief relief = RM_MapComponent_SandRelief.For(prevMap);
            if (relief == null || !RM_SandSwimUtility.IsSwimTerrain(parent.PositionHeld, prevMap, Ext)) return;
            Vector3 at = Ground(parent.PositionHeld);
            relief.Pit(at, Ext.collarRadius * 1.3f, Ext.pitFillTicks);
            relief.Clods(at, Ext.collarRadius, Ext.clodsOut);
        }

        // ════════════════════════════════════════════════════════════════════
        // Drawing
        // ════════════════════════════════════════════════════════════════════

        private static readonly Dictionary<Material, Material> shadowMats = new Dictionary<Material, Material>();
        private static readonly Dictionary<string, Material> pathMats = new Dictionary<string, Material>();
        private static readonly Dictionary<long, Mesh> partMeshes = new Dictionary<long, Mesh>();
        private static readonly List<Vector3> cutV = new List<Vector3>(8), tmpV = new List<Vector3>(8);
        private static readonly List<Vector2> cutU = new List<Vector2>(8), tmpU = new List<Vector2>(8);
        private static readonly List<int> cutT = new List<int>(18);
        private static readonly MaterialPropertyBlock partBlock = new MaterialPropertyBlock();
        private static readonly Color ShadowColor = new Color(0.08f, 0.065f, 0.05f, 0.36f);

        private static Material ShadowOf(Material body)
        {
            if (body == null) return null;
            if (!shadowMats.TryGetValue(body, out Material m))
            {
                Texture2D tex = body.mainTexture as Texture2D;
                m = tex == null ? null : MaterialPool.MatFrom(new MaterialRequest(tex, ShaderDatabase.Transparent, ShadowColor));
                shadowMats[body] = m;
            }
            return m;
        }

        private static Material BodyMat(Pawn pawn, Rot4 rot, out Vector2 size, out bool flip)
        {
            Graphic g = pawn.Drawer?.renderer?.BodyGraphic;
            size = g?.drawSize ?? Vector2.one;
            flip = g != null && ((rot == Rot4.West && g.WestFlipped) || (rot == Rot4.East && g.EastFlipped));
            return g?.MatAt(rot, pawn);
        }

        /// <summary>A picture w by h cells, turned by angle about its middle at centre, with everything below the line
        /// z = clipZ cut away (the sand hides it).</summary>
        private static void DrawCut(ref Mesh mesh, Material mat, Vector3 centre, float w, float h, float angle, bool flipU, float clipZ, float altitude)
        {
            if (mat == null) return;
            float a = angle * Mathf.Deg2Rad, cs = Mathf.Cos(a), sn = Mathf.Sin(a);
            cutV.Clear(); cutU.Clear();
            for (int i = 0; i < 4; i++)
            {
                float lx = (i < 2 ? -0.5f : 0.5f) * w, lz = (i == 1 || i == 2 ? 0.5f : -0.5f) * h;
                cutV.Add(new Vector3(centre.x + lx * cs + lz * sn, altitude, centre.z - lx * sn + lz * cs));
                float u = i < 2 ? 0f : 1f;
                cutU.Add(new Vector2(flipU ? 1f - u : u, i == 1 || i == 2 ? 1f : 0f));
            }
            // Sutherland-Hodgman against z >= clipZ
            tmpV.Clear(); tmpU.Clear();
            for (int i = 0; i < cutV.Count; i++)
            {
                Vector3 p = cutV[i], q = cutV[(i + 1) % cutV.Count];
                Vector2 pu = cutU[i], qu = cutU[(i + 1) % cutV.Count];
                bool pin = p.z >= clipZ, qin = q.z >= clipZ;
                if (pin) { tmpV.Add(p); tmpU.Add(pu); }
                if (pin != qin)
                {
                    float k = (clipZ - p.z) / (q.z - p.z);
                    tmpV.Add(Vector3.Lerp(p, q, k));
                    tmpU.Add(Vector2.Lerp(pu, qu, k));
                }
            }
            if (tmpV.Count < 3) return;
            cutT.Clear();
            for (int i = 1; i < tmpV.Count - 1; i++) { cutT.Add(0); cutT.Add(i); cutT.Add(i + 1); }
            if (mesh == null)
            {
                mesh = new Mesh { name = "RM_SandSwimCut" };
                mesh.MarkDynamic();
            }
            mesh.Clear();
            mesh.SetVertices(tmpV);
            mesh.SetUVs(0, tmpU);
            mesh.SetTriangles(cutT, 0);
            mesh.RecalculateBounds();
            Graphics.DrawMesh(mesh, Matrix4x4.identity, mat, 0);
        }

        /// <summary>A part of a picture as its own mesh: rect of the picture (fractions, y up), the top `shown` 8ths
        /// of it. Standing: its foot is at the origin. Flat: its middle is.</summary>
        private static Mesh PartMesh(Rect r, int shown8, bool flip, bool standing)
        {
            shown8 = Mathf.Clamp(shown8, 1, 8);
            long key = ((long)Mathf.RoundToInt(r.x * 255f) << 40) | ((long)Mathf.RoundToInt(r.y * 255f) << 32) | ((long)Mathf.RoundToInt(r.width * 255f) << 24)
                | ((long)Mathf.RoundToInt(r.height * 255f) << 16) | ((long)shown8 << 4) | (flip ? 2L : 0L) | (standing ? 1L : 0L);
            if (partMeshes.TryGetValue(key, out Mesh m)) return m;
            float f = shown8 / 8f;
            float z0 = standing ? 0f : -0.5f, z1 = standing ? f : -0.5f + f;
            float v0 = r.yMax - r.height * f, v1 = r.yMax;
            float u0 = flip ? r.xMax : r.xMin, u1 = flip ? r.xMin : r.xMax;
            m = new Mesh { name = "RM_SandSwimPart" };
            m.vertices = new[] { new Vector3(-0.5f, 0f, z0), new Vector3(-0.5f, 0f, z1), new Vector3(0.5f, 0f, z1), new Vector3(0.5f, 0f, z0) };
            m.uv = new[] { new Vector2(u0, v0), new Vector2(u0, v1), new Vector2(u1, v1), new Vector2(u1, v0) };
            m.triangles = new[] { 0, 1, 2, 0, 2, 3 };
            m.RecalculateBounds();
            partMeshes[key] = m;
            return m;
        }

        private static void DrawPart(Mesh mesh, Material mat, Vector3 at, float altitude, float w, float h, float angle, Color? tint = null)
        {
            if (mat == null || mesh == null) return;
            at.y = altitude;
            Matrix4x4 trs = Matrix4x4.TRS(at, angle == 0f ? Quaternion.identity : Quaternion.AngleAxis(angle, Vector3.up), new Vector3(w, 1f, h));
            if (tint.HasValue)
            {
                partBlock.SetColor(ShaderPropertyIDs.Color, tint.Value);
                Graphics.DrawMesh(mesh, trs, mat, 0, null, 0, partBlock);
            }
            else
            {
                Graphics.DrawMesh(mesh, trs, mat, 0);
            }
        }

        /// <summary>The shadow of a part that stands at `at`: its foot stays on the part's foot and each point lies as far
        /// along `cast` as it stands high (a picture turned to the sun put half of its foot in front of the part).</summary>
        private static void DrawCast(Mesh mesh, Material mat, Vector3 at, float altitude, float w, Vector2 cast)
        {
            if (mat == null || mesh == null) return;
            // a sun straight from the side would lay the whole shadow on one line
            float least = 0.22f * cast.magnitude;
            if (Mathf.Abs(cast.y) < least) cast.y = cast.y < 0f ? -least : least;
            Matrix4x4 m = Matrix4x4.identity;
            m.m00 = w; m.m02 = cast.x; m.m22 = cast.y;
            m.m03 = at.x; m.m13 = altitude; m.m23 = at.z;
            Graphics.DrawMesh(mesh, m, mat, 0);
        }

        /// <summary>The middle of the leaping body on the screen at tick time now (ground position plus height).</summary>
        private Vector3 AirCentre(Pawn pawn, float now, out Vector3 ground, out float height, out float edge, out float reach)
        {
            float t = Mathf.Clamp01((now - actStart) / Mathf.Max(1f, actEnd - actStart));
            ground = Vector3.Lerp(actFrom, actTo, t);
            reach = airReach;
            edge = Mathf.Clamp01(Mathf.Min(t, 1f - t) / 0.16f);
            height = RM_SandSwimKernel.LeapHeight(t, Ext.leapHeightCells);
            Vector3 c = ground;
            c.z += height + reach * (2f * edge - 1f);
            return c;
        }

        /// <summary>RM_SandSwimDrawPatches: where the game thinks the body is drawn while it is in the air (bullets, the
        /// selection bracket). Read off the main thread: plain arithmetic only.</summary>
        internal void AdjustDrawPos(ref Vector3 pos)
        {
            if (act != RM_SwimAct.Air || !(parent is Pawn pawn)) return;
            Vector3 c = AirCentre(pawn, RM_SandSwimClock.smoothNow, out _, out _, out _, out _);
            pos.x = c.x;
            pos.z = c.z;
        }

        private void DrawNewSign(Pawn pawn)
        {
            RM_SandSwimClock.Refresh();
            RM_SandReliefBaker.UseLightOf(pawn.Map);
            float now = RM_SandSwimClock.smoothNow;
            float pawnAlt = AltitudeLayer.Pawn.AltitudeFor();
            float groundAlt = AltitudeLayer.Filth.AltitudeFor() + 0.02f;
            if (Ext.funnelCells > 0f && funnelStart > 0 && (act == RM_SwimAct.Dome || act == RM_SwimAct.Hold || act == RM_SwimAct.Sink))
            {
                float grow = Mathf.Clamp01((now - funnelStart) / Mathf.Max(1f, Ext.funnelTicks));
                RM_MapComponent_SandRelief.Quad(RM_SandReliefBaker.Pit(pawn.thingIDNumber & 1), actFrom, groundAlt + 0.006f,
                    Ext.funnelCells * 0.5f * (0.35f + 0.65f * grow) * RM_SandReliefBaker.PitSpan, Mathf.Clamp01(0.3f + grow));
            }
            switch (act)
            {
                case RM_SwimAct.Air:
                    DrawAir(pawn, now, pawnAlt, groundAlt);
                    return;
                case RM_SwimAct.Hold:
                case RM_SwimAct.Sink:
                    DrawWaist(pawn, now, pawnAlt);
                    DrawTips(pawn, now, pawnAlt);
                    return;
                case RM_SwimAct.Ring:
                case RM_SwimAct.Dome:
                    if (Ext.fightKind == RM_SwimFight.WaistDeep) DrawTips(pawn, now, pawnAlt);
                    return;
                case RM_SwimAct.Still:
                    return;                             // the sand lies smooth
            }
            if (!Ext.NewSign || !Submerged) return;
            bool show = stage == RM_SwimStage.Showing || stage == RM_SwimStage.Committed;
            if (stage == RM_SwimStage.Deep && !Ext.showAlways) return;
            Vector3 at = Ground(pawn.DrawPos);
            if (stage != RM_SwimStage.Deep || Ext.showAlways)
            {
                int k = RM_SandReliefBaker.HeadingIndex(heading);
                float breathe = 1f + 0.03f * Mathf.Sin((now + pawn.thingIDNumber) * 0.21f);
                RM_MapComponent_SandRelief.Quad(RM_SandReliefBaker.Swell(Ext.swellLength, Ext.swellWidth, k), at, groundAlt + 0.014f,
                    RM_SandReliefBaker.SwellSpan(Ext.swellLength, Ext.swellWidth) * breathe * LifeScale(pawn), 1f);
            }
            if (show || Ext.showAlways) DrawShow(pawn, at, now, pawnAlt, groundAlt);
        }

        // ── the uneven edge where the sand meets what stands in it (0.3.4) ──
        // The owner, 2026-12-24: "The sand covering an object should have an irregular \"cut\" where the sand comes up on a
        // semi buried object, not a razor-flat line like liquid." One shape for every mod (_Shared/PowderEdge): the body is
        // cut along an uneven line that is its own (seeded by the animal), a thin contact shadow lies on the body, and the
        // real ground shows under the cut. A body that works in its hole churns the line and throws a few grains.
        // Cost: each frame one cut for a waist-deep or leaping body (RM_PowderEdgeDraw.MsPerCut, read by Probe).
        // Switch: RM_CreatureBehaviorsSettings.sandEdgeEnabled (off = the level cut and the heap of 0.2.0).

        private static readonly List<Vector3> eBodyV = new List<Vector3>(256), eBodyU = new List<Vector3>(256), eShV = new List<Vector3>(256),
            eShU = new List<Vector3>(256), eFeV = new List<Vector3>(256), eFeU = new List<Vector3>(256), eFoV = new List<Vector3>(256), eFoU = new List<Vector3>(256);
        private static readonly List<Color32> eFoC = new List<Color32>(256);
        private static readonly List<int> eBodyT = new List<int>(512), eShT = new List<int>(512), eFeT = new List<int>(512), eFoT = new List<int>(512);
        private static readonly RM_PowderEdgeDraw.Sink eBody = new RM_PowderEdgeDraw.Sink(), eShadow = new RM_PowderEdgeDraw.Sink(),
            eFeather = new RM_PowderEdgeDraw.Sink(), eFoot = new RM_PowderEdgeDraw.Sink();
        /// <summary>How far above the body its contact shadow is drawn.</summary>
        private const float EdgeLift = 0.012f;

        internal static bool EdgeOn { get { return RM_CreatureBehaviorsSettings.sandEdgeEnabled; } }

        private float edgeChurn, edgeChurnAt;

        private static void SetMesh(ref Mesh mesh, string name, List<Vector3> v, List<Vector3> u, List<int> t, List<Color32> c = null)
        {
            if (mesh == null)
            {
                mesh = new Mesh { name = name };
                mesh.MarkDynamic();
            }
            mesh.Clear();
            mesh.SetVertices(v);
            mesh.SetUVs(0, u);
            if (c != null) mesh.SetColors(c);
            mesh.SetTriangles(t, 0);
            mesh.RecalculateBounds();
        }

        /// <summary>DrawCut with the uneven edge: the body is kept above the edge whose level line is clipZ (the near rim of
        /// a hole bowlHalf wide when bowlHalf > 0). churn: the edge's clock (a body at work churns it).</summary>
        private void DrawCutEdged(Pawn pawn, ref Mesh mesh, Material mat, Vector3 centre, float w, float h, float angle, bool flipU, float clipZ,
            float altitude, float phase, float churn, float bowlCx, float bowlHalf)
        {
            if (!EdgeOn || float.IsNegativeInfinity(clipZ))
            {
                DrawCut(ref mesh, mat, centre, w, h, angle, flipU, clipZ, altitude);
                return;
            }
            if (mat == null) return;
            float a = angle * Mathf.Deg2Rad, cs = Mathf.Cos(a), sn = Mathf.Sin(a);
            RM_PowderEdgeDraw.Picture pic = new RM_PowderEdgeDraw.Picture();
            for (int i = 0; i < 4; i++)
            {
                float lx = (i < 2 ? -0.5f : 0.5f) * w, lz = (i == 1 || i == 2 ? 0.5f : -0.5f) * h;
                Vector3 v = new Vector3(centre.x + lx * cs + lz * sn, altitude, centre.z - lx * sn + lz * cs);
                float u = i < 2 ? 0f : 1f;
                Vector3 uv = new Vector3(flipU ? 1f - u : u, i == 1 || i == 2 ? 1f : 0f, 0f);
                if (i == 0) { pic.v0 = v; pic.uv0 = uv; } else if (i == 1) { pic.v1 = v; pic.uv1 = uv; }
                else if (i == 2) { pic.v2 = v; pic.uv2 = uv; } else { pic.v3 = v; pic.uv3 = uv; }
            }
            RM_PowderEdgeKernel.Request r = new RM_PowderEdgeKernel.Request
            {
                z0 = clipZ, seed = pawn.thingIDNumber, phase = phase, churn = churn, style = RM_PowderEdgeKernel.Sand,
                bowlCx = bowlCx, bowlHalf = bowlHalf, bowlRise = 0.32f * bowlHalf,
            };
            eBodyV.Clear(); eBodyU.Clear(); eBodyT.Clear(); eShV.Clear(); eShU.Clear(); eShT.Clear();
            eFeV.Clear(); eFeU.Clear(); eFeT.Clear(); eFoV.Clear(); eFoU.Clear(); eFoT.Clear();
            eBody.Use(eBodyV, eBodyU, null, eBodyT); eShadow.Use(eShV, eShU, null, eShT);
            eFeather.Use(eFeV, eFeU, null, eFeT); eFoC.Clear(); eFoot.Use(eFoV, eFoU, eFoC, eFoT);
            Material feather = RM_PowderEdgeDraw.FeatherMaterial(mat);
            RM_PowderEdgeDraw.Parts parts = new RM_PowderEdgeDraw.Parts
            {
                body = eBody, shadow = eShadow, feather = feather == null ? null : eFeather, foot = eFoot, lift = EdgeLift,
                footY = AltitudeLayer.Filth.AltitudeFor() + 0.055f,
            };
            if (!RM_PowderEdgeDraw.Cut(ref pic, ref r, mat.mainTexture, ref parts)) return;
            DrawPiece(ref mesh, "RM_SandSwimCut", eBodyV, eBodyU, eBodyT, mat);
            DrawPiece(ref edgeShadowMesh, "RM_SandSwimEdgeShadow", eShV, eShU, eShT, RM_PowderEdgeDraw.ShadowMaterial(mat, RM_PowderEdgeKernel.Sand));
            DrawPiece(ref edgeFeatherMesh, "RM_SandSwimEdgeFeather", eFeV, eFeU, eFeT, feather);
            DrawPiece(ref edgeFootMesh, "RM_SandSwimEdgeFoot", eFoV, eFoU, eFoT, RM_PowderEdgeDraw.FootMaterial, eFoC);
        }

        private static void DrawPiece(ref Mesh mesh, string name, List<Vector3> v, List<Vector3> u, List<int> t, Material mat, List<Color32> c = null)
        {
            if (mat == null || t.Count == 0) return;
            SetMesh(ref mesh, name, v, u, t, c);
            Graphics.DrawMesh(mesh, Matrix4x4.identity, mat, 0);
        }

        /// <summary>The shadow of a body that is part way out of the sand: only what stands out casts one. It starts at the
        /// sand's line (each point lies as far along the sun's line as it stands high) and goes over into the shadow of the
        /// body in the air as the body comes free (edge 0..1).</summary>
        private void DrawBreachShadow(Material mat, Vector3 body, Vector2 size, float tilt, bool flipU, Vector3 air, float groundZ, Vector2 light,
            float edge, float altitude)
        {
            if (mat == null) return;
            float a = tilt * Mathf.Deg2Rad, cs = Mathf.Cos(a), sn = Mathf.Sin(a);
            float b = a * 0.4f, cb = Mathf.Cos(b), sb = Mathf.Sin(b);
            float least = 0.22f * light.magnitude;     // a sun due east or west: the shadow keeps some width (as in DrawCast)
            if (Mathf.Abs(light.y) < least) light.y = light.y < 0f ? -least : least;
            cutV.Clear(); cutU.Clear();
            for (int i = 0; i < 4; i++)
            {
                float nx = i < 2 ? -0.5f : 0.5f, nz = i == 1 || i == 2 ? 0.5f : -0.5f;
                float lx = nx * size.x, lz = nz * size.y;
                float x = body.x + lx * cs + lz * sn, up = body.z - lx * sn + lz * cs - groundZ;
                float fx = lx * 0.96f, fz = lz * 0.80f;
                Vector3 low = new Vector3(x + light.x * 0.8f * up, altitude, groundZ + light.y * 0.8f * up);
                Vector3 free = new Vector3(air.x + fx * cb + fz * sb, altitude, air.z - fx * sb + fz * cb);
                Vector3 v = Vector3.LerpUnclamped(low, free, edge);
                cutV.Add(v);
                float u = i < 2 ? 0f : 1f;
                cutU.Add(new Vector2(flipU ? 1f - u : u, nz + 0.5f));
                breachUp[i] = up;
            }
            tmpV.Clear(); tmpU.Clear();
            for (int i = 0; i < 4; i++)
            {
                int j = (i + 1) & 3;
                float p = breachUp[i], q = breachUp[j];
                if (p >= 0f) { tmpV.Add(cutV[i]); tmpU.Add(cutU[i]); }
                if (p >= 0f != q >= 0f)
                {
                    float k = p / (p - q);
                    tmpV.Add(Vector3.Lerp(cutV[i], cutV[j], k));
                    tmpU.Add(Vector2.Lerp(cutU[i], cutU[j], k));
                }
            }
            if (tmpV.Count < 3) return;
            cutT.Clear();
            float area = 0f;     // a shadow that falls south lies mirrored: turned, or its back would face the camera
            for (int i = 0; i < tmpV.Count; i++) { Vector3 p = tmpV[i], q = tmpV[(i + 1) % tmpV.Count]; area += p.x * q.z - q.x * p.z; }
            int near = area > 0f ? 1 : 0;
            for (int i = 1; i < tmpV.Count - 1; i++) { cutT.Add(0); cutT.Add(i + near); cutT.Add(i + 1 - near); }
            if (shadowMesh == null)
            {
                shadowMesh = new Mesh { name = "RM_SandSwimCut" };
                shadowMesh.MarkDynamic();
            }
            shadowMesh.Clear();
            shadowMesh.SetVertices(tmpV);
            shadowMesh.SetUVs(0, tmpU);
            shadowMesh.SetTriangles(cutT, 0);
            shadowMesh.RecalculateBounds();
            Graphics.DrawMesh(shadowMesh, Matrix4x4.identity, mat, 0);
        }

        private static readonly float[] breachUp = new float[4];

        // A part that stands in the sand (a tentacle tip, the sail) has its own uneven foot. Its shape does not change while
        // it stands, so its meshes are made once for each size, height out of the sand, side and one of eight feet.
        private sealed class StandingPart { public Mesh body, feather, shadow, foot; }
        private static readonly Dictionary<(long, long), StandingPart> standing = new Dictionary<(long, long), StandingPart>();
        /// <summary>The most parts kept (a kind with 8 tips needs 128; the danger guarded is young ones of every size filling memory).</summary>
        private const int MaxStanding = 1024;

        private static void DrawStanding(Material mat, Rect r, int shown8, bool flip, int which, Vector3 at, float altitude, float w, float h, float angle)
        {
            if (mat == null) return;
            if (!EdgeOn) { DrawPart(PartMesh(r, shown8, flip, true), mat, at, altitude, w, h, angle); return; }
            shown8 = Mathf.Clamp(shown8, 1, 8);
            (long, long) key = (((long)mat.GetInstanceID() << 32) ^ ((long)Mathf.RoundToInt(w * 64f) << 20) ^ ((long)Mathf.RoundToInt(r.x * 255f) << 12) ^ (long)(shown8 << 4)
                ^ (long)((which & 7) << 1) ^ (flip ? 1L : 0L), ((long)Mathf.RoundToInt(h * 64f) << 32) | (long)Mathf.RoundToInt(r.y * 255f));
            StandingPart part;
            if (!standing.TryGetValue(key, out part))
            {
                if (standing.Count >= MaxStanding)
                {
                    foreach (StandingPart old in standing.Values)
                    {
                        UnityEngine.Object.Destroy(old.body); UnityEngine.Object.Destroy(old.feather);
                        UnityEngine.Object.Destroy(old.shadow); UnityEngine.Object.Destroy(old.foot);
                    }
                    standing.Clear();
                }
                part = MakeStanding(mat, r, shown8 / 8f, flip, which, w, h);
                standing[key] = part;
            }
            Quaternion turn = angle == 0f ? Quaternion.identity : Quaternion.AngleAxis(angle, Vector3.up);
            at.y = altitude;
            if (part.body != null) Graphics.DrawMesh(part.body, at, turn, mat, 0);
            Material f = RM_PowderEdgeDraw.FeatherMaterial(mat), sh = RM_PowderEdgeDraw.ShadowMaterial(mat, RM_PowderEdgeKernel.Sand);
            if (part.feather != null && f != null) Graphics.DrawMesh(part.feather, at, turn, f, 0);
            if (part.shadow != null && sh != null) Graphics.DrawMesh(part.shadow, at, turn, sh, 0);
            at.y = AltitudeLayer.Filth.AltitudeFor() + 0.055f;
            if (part.foot != null) Graphics.DrawMesh(part.foot, at, Quaternion.identity, RM_PowderEdgeDraw.FootMaterial, 0);
        }

        /// <summary>The meshes of a part w by h cells whose foot is at the origin; the top `f` of its picture shows.</summary>
        private static StandingPart MakeStanding(Material mat, Rect r, float f, bool flip, int which, float w, float h)
        {
            float v0 = r.yMax - r.height * f, v1 = r.yMax, u0 = flip ? r.xMax : r.xMin, u1 = flip ? r.xMin : r.xMax;
            float low = -0.16f * h;          // the picture's own foot is under the sand: the edge is all that is seen of it
            RM_PowderEdgeDraw.Picture pic = new RM_PowderEdgeDraw.Picture
            {
                v0 = new Vector3(-0.5f * w, 0f, low), v1 = new Vector3(-0.5f * w, 0f, h + low), v2 = new Vector3(0.5f * w, 0f, h + low), v3 = new Vector3(0.5f * w, 0f, low),
                uv0 = new Vector3(u0, v0, 0f), uv1 = new Vector3(u0, v1, 0f), uv2 = new Vector3(u1, v1, 0f), uv3 = new Vector3(u1, v0, 0f),
            };
            RM_PowderEdgeKernel.Request q = new RM_PowderEdgeKernel.Request { z0 = 0.02 * h, seed = 911 + (which & 7) * 37, phase = f, style = RM_PowderEdgeKernel.Sand };
            eBodyV.Clear(); eBodyU.Clear(); eBodyT.Clear(); eShV.Clear(); eShU.Clear(); eShT.Clear();
            eFeV.Clear(); eFeU.Clear(); eFeT.Clear(); eFoV.Clear(); eFoU.Clear(); eFoT.Clear();
            eBody.Use(eBodyV, eBodyU, null, eBodyT); eShadow.Use(eShV, eShU, null, eShT);
            eFeather.Use(eFeV, eFeU, null, eFeT); eFoC.Clear(); eFoot.Use(eFoV, eFoU, eFoC, eFoT);
            RM_PowderEdgeDraw.Parts parts = new RM_PowderEdgeDraw.Parts
            {
                body = eBody, shadow = eShadow, feather = RM_PowderEdgeDraw.FeatherMaterial(mat) == null ? null : eFeather, foot = eFoot, lift = EdgeLift * 0.5f,
            };
            StandingPart part = new StandingPart();
            if (!RM_PowderEdgeDraw.Cut(ref pic, ref q, mat.mainTexture, ref parts)) return part;
            if (eBodyT.Count > 0) SetMesh(ref part.body, "RM_SandSwimStanding", eBodyV, eBodyU, eBodyT);
            if (eFeT.Count > 0) SetMesh(ref part.feather, "RM_SandSwimStandingFeather", eFeV, eFeU, eFeT);
            if (eShT.Count > 0) SetMesh(ref part.shadow, "RM_SandSwimStandingShadow", eShV, eShU, eShT);
            if (eFoT.Count > 0) SetMesh(ref part.foot, "RM_SandSwimStandingFoot", eFoV, eFoU, eFoT, eFoC);
            return part;
        }

        /// <summary>A few grains fall from the edge of a body that moves in its hole: one about every `every` ticks.</summary>
        private void EdgeGrains(Pawn pawn, float now, float x, float z, float halfWidth, int every)
        {
            int tick = Mathf.FloorToInt(now);
            if (!EdgeOn || tick == edgeGrainTick || tick % every != 0) return;
            edgeGrainTick = tick;
            RM_MapComponent_SandRelief relief = RM_MapComponent_SandRelief.For(pawn.Map);
            if (relief == null) return;
            Rand.PushState(Gen.HashCombineInt(pawn.thingIDNumber, tick));     // drawing never moves the game's dice
            try { relief.Grain(new Vector3(x + Rand.Range(-halfWidth, halfWidth), 0f, z + Rand.Range(-0.02f, 0.06f))); }
            finally { Rand.PopState(); }
        }

        private static Material PathMat(string path)
        {
            if (path == null) return null;
            if (!pathMats.TryGetValue(path, out Material pm))
            {
                pm = MaterialPool.MatFrom(path, ShaderDatabase.Transparent);
                pathMats[path] = pm;
            }
            return pm;
        }

        /// <summary>Signs are sized for the grown animal: a young one shows smaller.</summary>
        private float LifeScale(Pawn pawn)
        {
            if (lifeScaleTick != 0 && Find.TickManager.TicksGame < lifeScaleTick) return lifeScale;
            lifeScaleTick = Find.TickManager.TicksGame + 2500;
            lifeScale = 1f;
            List<PawnKindLifeStage> stages = pawn.kindDef?.lifeStages;
            float now = pawn.ageTracker?.CurKindLifeStage?.bodyGraphicData?.drawSize.x ?? 0f;
            float grown = stages != null && stages.Count > 0 ? stages[stages.Count - 1].bodyGraphicData?.drawSize.x ?? 0f : 0f;
            if (now > 0f && grown > 0f) lifeScale = Mathf.Clamp(now / grown, 0.3f, 1f);
            return lifeScale;
        }

        private float lifeScale = 1f;
        private int lifeScaleTick;

        private Material ShowMat(Pawn pawn, out Rot4 rot, out bool flip, out Rect rect)
        {
            flip = false;
            rect = Ext.showRect.width > 0f ? Ext.showRect : new Rect(0f, 0f, 1f, 1f);
            rot = Ext.showFromRot == 0 ? Rot4.North : Ext.showFromRot == 2 ? Rot4.South : Rot4.East;
            if (Ext.showTexPath != null)
            {
                float hd = ((heading % 360f) + 360f) % 360f;
                flip = Ext.showShadow > 0f && hd > 180f;
                bool endOn = Ext.showTexPathNorth != null && (hd < 40f || hd > 320f || (hd > 140f && hd < 220f));
                return PathMat(endOn ? Ext.showTexPathNorth : Ext.showTexPath);
            }
            if (Ext.showSwimmingGraphic)
            {
                Graphic sg = pawn.ageTracker?.CurKindLifeStage?.swimmingGraphicData?.Graphic;
                if (sg != null)
                {
                    rot = pawn.Rotation;
                    flip = (rot == Rot4.West && sg.WestFlipped) || (rot == Rot4.East && sg.EastFlipped);
                    return sg.MatAt(rot, pawn);
                }
            }
            if (Ext.showShadow > 0f)
            {
                // a standing part is seen from the side the animal shows the screen
                float h = ((heading % 360f) + 360f) % 360f;
                flip = h > 180f;
            }
            return pawn.Drawer?.renderer?.BodyGraphic?.MatAt(rot, pawn);
        }

        private void DrawShow(Pawn pawn, Vector3 at, float now, float pawnAlt, float groundAlt)
        {
            Material mat = ShowMat(pawn, out Rot4 rot, out bool flip, out Rect rect);
            if (mat == null) return;
            Texture tex = mat.mainTexture;
            float aspect = rect.width * (tex != null ? tex.width : 1f) / Mathf.Max(0.01f, rect.height * (tex != null ? tex.height : 1f));
            float ls = LifeScale(pawn);
            if (Ext.showSwimmingGraphic && Ext.showTexPath == null)
            {
                Vector2 ds = pawn.ageTracker?.CurKindLifeStage?.swimmingGraphicData?.drawSize ?? Vector2.one;
                DrawPart(PartMesh(rect, 8, flip, false), mat, at, groundAlt + 0.03f, ds.x, ds.y, 0f);
                return;
            }
            if (Ext.showShadow > 0f)
            {
                // it stands: the sail. Its shadow lies along the sun's line.
                float w = Ext.showSize * ls * Mathf.Min(1f, aspect), h = Ext.showSize * ls * Mathf.Min(1f, 1f / aspect);
                Vector2 l = RM_SandReliefBaker.Light;
                Material sh = ShadowOf(mat);
                DrawCast(PartMesh(rect, 8, flip, true), sh, at + new Vector3(0f, 0f, -0.1f), groundAlt + 0.035f, w, l.normalized * (Ext.showShadow * ls));
                DrawStanding(mat, rect, 8, flip, pawn.thingIDNumber, at + new Vector3(0f, 0f, -0.1f), pawnAlt, w, h, 0f);
                return;
            }
            // it lies on the sand, turned to the heading
            Vector2 f = RM_SandReliefBaker.Forward(heading);
            Vector3 right = new Vector3(f.y, 0f, -f.x), fwd = new Vector3(f.x, 0f, f.y);
            Vector2 ll = RM_SandReliefBaker.Light;
            Vector3 shade = new Vector3(ll.x, 0f, ll.y) * 0.07f;
            if (Ext.showRollTicks > 0)
            {
                // two halves that rise in turn, as a cat's shoulders do
                float step = Ext.showRollTicks * (stage == RM_SwimStage.Committed ? 0.6f : 1f);
                float roll = Mathf.Sin(now * Mathf.PI / Mathf.Max(1f, step));
                float wHalf = Ext.showSize * ls * 0.5f, len = wHalf / Mathf.Max(0.01f, aspect * 0.5f);
                for (int s = -1; s <= 1; s += 2)
                {
                    Rect half = new Rect(s < 0 ? rect.x : rect.x + rect.width * 0.5f, rect.y, rect.width * 0.5f, rect.height);
                    float up = 1f + 0.22f * roll * s;
                    Vector3 p = at + right * (s * wHalf * 0.5f) + fwd * (0.10f * roll * s);
                    Mesh mesh = PartMesh(half, 8, false, false);
                    DrawPart(mesh, ShadowOf(mat), p + shade * (1f + roll * s), groundAlt + 0.03f, wHalf * up, len * up, heading);
                    DrawPart(mesh, mat, p, groundAlt + 0.04f, wHalf * up, len * up, heading);
                }
                return;
            }
            float lw = Ext.showSize * ls * Mathf.Min(1f, aspect), lh = Ext.showSize * ls * Mathf.Min(1f, 1f / aspect);
            DrawPart(PartMesh(rect, 8, false, false), ShadowOf(mat), at + shade, groundAlt + 0.03f, lw, lh, heading);
            DrawPart(PartMesh(rect, 8, false, false), mat, at, groundAlt + 0.04f, lw, lh, heading);
        }

        private void DrawAir(Pawn pawn, float now, float pawnAlt, float groundAlt)
        {
            Vector3 c = AirCentre(pawn, now, out Vector3 ground, out float height, out float edge, out _);
            Rot4 rot = actRot;
            Material mat = BodyMat(pawn, rot, out Vector2 size, out bool flip);
            if (mat == null) return;
            float t = Mathf.Clamp01((now - actStart) / Mathf.Max(1f, actEnd - actStart));
            float tilt = 0f;
            if (rot == Rot4.East || rot == Rot4.West)
            {
                // nose up as it leaves, level at the top, nose down as it comes back
                float run = Mathf.Max(0.5f, Dist(actFrom, actTo));
                float rise = Mathf.Atan(Ext.leapHeightCells * 4f * (1f - 2f * t) / run) * Mathf.Rad2Deg;
                rise = Mathf.Clamp(rise + (1f - edge) * (t < 0.5f ? 25f : -25f), -62f, 62f);
                tilt = rot == Rot4.East ? -rise : rise;
            }
            float clip = edge < 1f ? ground.z : float.NegativeInfinity;
            if (height > 0.03f || (EdgeOn && edge < 1f))
            {
                Vector2 l = RM_SandReliefBaker.Light;
                Vector3 sh = ground + new Vector3(l.x, 0f, l.y) * (0.15f + height * 1.5f);
                if (EdgeOn && edge < 1f) DrawBreachShadow(ShadowOf(mat), c, size, tilt, flip, sh, ground.z, l, edge, groundAlt + 0.04f);
                else DrawCut(ref shadowMesh, ShadowOf(mat), sh, size.x * 0.96f, size.y * 0.80f, tilt * 0.4f, flip, float.NegativeInfinity, groundAlt + 0.04f);
            }
            // 0.3.4: where the body breaks the sand (leaving and coming back) the line is uneven, churns and sheds grains
            // (0.3.5: as the near rim of the hole it breaks, so a paw off to the side is not left lying there on its own)
            DrawCutEdged(pawn, ref bodyMesh, mat, c, size.x, size.y, tilt, flip, clip, pawnAlt + 0.2f, 0.0f, now * 0.05f, ground.x, size.x * 0.42f);
            if (edge < 1f) EdgeGrains(pawn, now, ground.x, ground.z, size.x * 0.22f, 3);
        }

        /// <summary>Where the hole of a waist-deep body lies: a little behind the body, so that its near rim is where the sand
        /// meets the body (0.3.5).</summary>
        private Vector3 HoleAt() { return EdgeOn ? actFrom + new Vector3(0f, 0f, 0.3f * Ext.collarRadius) : actFrom; }

        private void DrawWaist(Pawn pawn, float now, float pawnAlt)
        {
            Rot4 rot = actRot;
            Material mat = BodyMat(pawn, rot, out Vector2 size, out bool flip);
            if (mat == null) return;
            float gone = act == RM_SwimAct.Sink
                ? RM_SandSwimKernel.SinkFraction(Ext.riseTicks, Ext.riseTicks, Mathf.Max(0, Mathf.CeilToInt(actEnd - now)), Mathf.RoundToInt(Ext.sinkTicks * (Ext.ringTips > 0 ? 0.6f : 1f)))
                : RM_SandSwimKernel.SinkFraction(Mathf.FloorToInt(now - holdStart), Ext.riseTicks, Ext.sinkTicks, Ext.sinkTicks);
            float depth = Ext.waistSink + (1f - Ext.waistSink) * gone;
            float tilt = rot == Rot4.East ? -40f : rot == Rot4.West ? 40f : 0f;
            float a = Mathf.Abs(tilt) * Mathf.Deg2Rad;
            float reach = 0.5f * 0.72f * (size.x * Mathf.Sin(a) + size.y * Mathf.Cos(a));
            float rimZ = actFrom.z - Ext.collarRadius * 0.22f;
            // the churn makes the body work in its hole
            float work = (1f - gone) * 0.03f * Mathf.Sin(now * 0.33f);
            Vector3 c = new Vector3(actFrom.x, 0f, rimZ + reach * (1f - 2f * depth) + work);
            float alpha = 1f - gone * 0.6f;
            RM_MapComponent_SandRelief.DrawCollar(HoleAt(), Ext.collarRadius, Mathf.FloorToInt(now), alpha);
            if (EdgeOn)
            {
                // 0.3.4: the near rim of the hole is the uneven edge (it takes the heap's place): slow while the body holds,
                // quick while it rises or sinks, with a few grains falling then
                bool moving = act == RM_SwimAct.Sink || now - holdStart < Ext.riseTicks;
                float hwEdge = Ext.collarRadius * 1.15f;
                // the edge's clock runs on from where it was when the body starts or stops moving (a clock that was
                // the tick times a rate that changes would throw every tongue to a new place in one frame)
                edgeChurn += Mathf.Clamp(now - edgeChurnAt, 0f, 60f) * (moving ? 0.03f : 0.006f);
                edgeChurnAt = now;
                // 0.3.5: the sand meets the body at the near rim of the hole, not across its middle (the hole's near wall
                // lay in front of the body as a loose dark crescent), and the body stands deeper in it by a little
                // (with its whole underside in sight it sat on the sand)
                float line = rimZ + 0.04f - Ext.collarRadius * 0.35f;
                c.z -= Ext.collarRadius * 0.52f;
                DrawCutEdged(pawn, ref bodyMesh, mat, c, size.x, size.y, tilt, flip, line, pawnAlt + 0.01f, depth * 2f,
                    edgeChurn, actFrom.x, hwEdge);
                if (moving) EdgeGrains(pawn, now, actFrom.x, line, hwEdge * 0.5f, 4);
                return;
            }
            DrawCut(ref bodyMesh, mat, c, size.x, size.y, tilt, flip, rimZ, pawnAlt + 0.01f);
            if (Ext.heapColor.a > 0f)
            {
                float hw = Ext.collarRadius * 1.15f;
                RM_MapComponent_SandRelief.DrawHeap(new Vector3(actFrom.x, 0f, rimZ + 0.32f * hw + 0.04f), hw, pawnAlt + 0.01f, Ext.heapColor, alpha);
            }
        }

        private void DrawTips(Pawn pawn, float now, float pawnAlt)
        {
            int n = Ext.ringTips;
            if (n <= 0 || ringStart < 0 || now - ringStart > 3000f) return;
            Material mat = Ext.tipTexPath != null ? PathMat(Ext.tipTexPath) : pawn.Drawer?.renderer?.BodyGraphic?.MatAt(Rot4.East, pawn);
            if (mat == null) return;
            Rect rect = Ext.tipRect.width > 0f ? Ext.tipRect : new Rect(0f, 0f, 1f, 1f);
            Texture tex = mat.mainTexture;
            float aspect = rect.width * (tex != null ? tex.width : 1f) / Mathf.Max(0.01f, rect.height * (tex != null ? tex.height : 1f));
            float tipSize = Ext.tipSize * LifeScale(pawn);
            float under = 1f;
            if (act == RM_SwimAct.Sink)
            {
                // the body first, the tentacles last
                under = Mathf.Clamp01((actEnd - now) / Mathf.Max(1f, Ext.sinkTicks * 0.4f));
            }
            float per = Ext.ringTicks / (float)n;
            Material shadow = ShadowOf(mat);
            Vector2 l = RM_SandReliefBaker.Light;
            for (int i = 0; i < n; i++)
            {
                float up = Mathf.Clamp01((now - ringStart - i * per) / 12f) * under;
                if (up <= 0.05f) continue;
                int shown = Mathf.Clamp(Mathf.CeilToInt(up * 8f), 1, 8);
                Vector3 p = TipPos(i);
                bool flip = p.x > actAim.x;             // each tip curls in toward the victim
                float sway = 7f * Mathf.Sin(now * 0.11f + i * 1.9f);
                float h = tipSize * shown / 8f, w = tipSize * aspect;
                Mesh mesh = PartMesh(rect, shown, flip, true);
                DrawCast(mesh, shadow, p, AltitudeLayer.Filth.AltitudeFor() + 0.05f, w, l * (h * 0.8f));
                // a tip behind the victim is drawn under it, one in front over it
                DrawStanding(mat, rect, shown, flip, i, p, pawnAlt + (p.z < actAim.z ? 0.02f : -0.02f), w, h, sway);
            }
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            EndRumble();
            ClearAct();
            if (bodyMesh != null) { UnityEngine.Object.Destroy(bodyMesh); bodyMesh = null; }
            if (shadowMesh != null) { UnityEngine.Object.Destroy(shadowMesh); shadowMesh = null; }
            if (edgeFeatherMesh != null) { UnityEngine.Object.Destroy(edgeFeatherMesh); edgeFeatherMesh = null; }
            if (edgeFootMesh != null) { UnityEngine.Object.Destroy(edgeFootMesh); edgeFootMesh = null; }
            if (edgeShadowMesh != null) { UnityEngine.Object.Destroy(edgeShadowMesh); edgeShadowMesh = null; }
        }

        internal string ProbeLine(Pawn pawn)
        {
            return pawn.def.defName + "#" + pawn.thingIDNumber + " kind=" + Ext.fightKind + " act=" + act + " stage=" + stage + " submerged=" + Submerged
                + " pos=" + pawn.Position + " rest=" + Math.Max(0, deepUntil - Find.TickManager.TicksGame)
                + " victim=" + (actVictim?.LabelShort ?? "-") + " job=" + (pawn.CurJobDef?.defName ?? "-") + " heading=" + heading.ToString("F0")
                + " holdDamage=" + holdDamage.ToString("F0") + " stormDeaf=" + stormDeaf + " ownDraw=" + ownDraw.ContainsKey(pawn.thingIDNumber);
        }
    }

    /// <summary>The tick as a fraction, for drawing between ticks. Refreshed on the main thread each frame; read anywhere.</summary>
    public static class RM_SandSwimClock
    {
        public static volatile float smoothNow;
        private static int frame = -1, tick = -1;
        private static float tickReal;

        public static void Refresh()
        {
            if (Time.frameCount == frame || Find.TickManager == null) return;
            frame = Time.frameCount;
            int t = Find.TickManager.TicksGame;
            if (t != tick)
            {
                tick = t;
                tickReal = Time.realtimeSinceStartup;
            }
            float f = Find.TickManager.Paused ? 0f : (Time.realtimeSinceStartup - tickReal) * 60f * Find.TickManager.TickRateMultiplier;
            smoothNow = t + Mathf.Clamp01(f);
        }
    }

    /// <summary>While a swimmer is in the air or waist-deep, its comp draws the body (cut at the sand, tilted, with its
    /// shadow apart): the game's own drawing of that pawn is skipped, and in the air the game is told where the body is.</summary>
    [StaticConstructorOnStartup]
    public static class RM_SandSwimDrawPatches
    {
        public static bool armed;

        static RM_SandSwimDrawPatches()
        {
            try
            {
                Harmony h = new Harmony("mandrake.rm.creaturebehaviors.sandswimdraw");
                var drawPos = AccessTools.PropertyGetter(typeof(Pawn_DrawTracker), nameof(Pawn_DrawTracker.DrawPos));
                var render = AccessTools.Method(typeof(PawnRenderer), nameof(PawnRenderer.RenderPawnAt));
                if (drawPos == null || render == null)
                {
                    Log.Warning("[RM CreatureBehaviors] sand swim drawing: DrawPos or RenderPawnAt not found; leaping swimmers draw on the ground.");
                    return;
                }
                h.Patch(drawPos, postfix: new HarmonyMethod(typeof(RM_SandSwimDrawPatches), nameof(DrawPosPostfix)));
                h.Patch(render, prefix: new HarmonyMethod(typeof(RM_SandSwimDrawPatches), nameof(RenderPrefix)));
                armed = true;
            }
            catch (Exception e)
            {
                Log.Warning("[RM CreatureBehaviors] sand swim drawing not armed: " + e.Message);
            }
        }

        public static void DrawPosPostfix(Pawn ___pawn, ref Vector3 __result)
        {
            if (RM_CompSandSwim.ownDrawCount == 0 || ___pawn == null) return;
            if (RM_CompSandSwim.ownDraw.TryGetValue(___pawn.thingIDNumber, out RM_CompSandSwim comp) && comp.parent == ___pawn) comp.AdjustDrawPos(ref __result);
        }

        public static bool RenderPrefix(Pawn ___pawn)
        {
            if (RM_CompSandSwim.ownDrawCount == 0 || ___pawn == null) return true;
            return !(RM_CompSandSwim.ownDraw.TryGetValue(___pawn.thingIDNumber, out RM_CompSandSwim comp) && comp.parent == ___pawn
                && comp.Act != RM_SwimAct.None);
        }
    }

    /// <summary>Bridge reads for the live checks (jawa/static_call).</summary>
    public static class RM_SandSwimProbe
    {
        public static string State(string _)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            StringBuilder sb = new StringBuilder();
            sb.Append("drawPatches=").Append(RM_SandSwimDrawPatches.armed).Append(" attacks=").Append(RM_CompSandSwim.attacksStarted)
                .Append(" landed=").Append(RM_CompSandSwim.strikesLanded).Append(" missed=").Append(RM_CompSandSwim.strikesMissed)
                .Append(" holdsBroken=").Append(RM_CompSandSwim.holdsBroken).Append(" aborted=").Append(RM_CompSandSwim.attacksAborted)
                .Append(" tick=").Append(Find.TickManager.TicksGame)
                .Append(" edgeOn=").Append(RM_CompSandSwim.EdgeOn).Append(" edge[").Append(RM_PowderEdgeDraw.State()).Append("]");
            IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                RM_CompSandSwim c = pawns[i].GetComp<RM_CompSandSwim>();
                if (c?.Ext != null) sb.Append("\n").Append(c.ProbeLine(pawns[i]));
            }
            return sb.ToString();
        }
    }
}
