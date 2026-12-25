using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.AI.Group;
using Verse.Sound;
using RimMandrake.CreatureBehaviors;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // Bar 7, "the ground lies". A drum under the sand that is either drumming or silent, in stretches
    // (drumTicks on, restTicks off). Only a drumming drum does anything; a silent one is an ordinary animal.
    //
    //  Lure (the drazzik): it drums "fat and wounded". Sand swimmers (RM_CompSandSwim: vekka, qorrax) under the
    //    sand within radius are drawn to it: each gets a plain Goto to a cell beside the drum, so it swims there
    //    submerged (wake and rumble come from its own comp). The drazzik is the bigger ambusher (body 2.2, two
    //    stunning surprise claws), so the drum is its hunting call: a swimmer that arrives within ambushRange is
    //    breached out of the sand and the drazzik surfaces and hunts it (vanilla PredatorHunt). The drazzik also
    //    lies hidden while it waits (submersionHediff, visible to the player only), and surfaces to hunt or eat.
    //  Mask (the duumma): it drums dry and hollow. While drumming, no swimmer takes it as prey (the postfix in
    //    RM_DrumPatches) and a swimmer within radius already hunting it breaks off. Silent, it is ordinary prey.
    //
    // Switch: RM_ScopeAsk.Drums. Off (or silent, downed, asleep): every swimmer still on its way to this drum has
    // its Goto ended, and nothing more sounds (each beat is a one-shot, so no sound is left playing).
    // ════════════════════════════════════════════════════════════════════
    public enum RM_DrumMode { Lure, Mask }

    public class RM_CompProperties_SandDrum : CompProperties
    {
        public RM_DrumMode mode = RM_DrumMode.Lure;
        public float radius = 30f;
        public IntRange drumTicks = new IntRange(1500, 3000);
        public IntRange restTicks = new IntRange(3000, 7000);
        public int pulseIntervalTicks = 120;
        public int beatIntervalTicks = 80;
        public SoundDef beatSound;
        public FleckDef beatFleck;
        public float beatFleckScale = 3f;
        public int maxCallsPerPulse = 3;
        public int arriveRadius = 2;
        public float ambushRange = 2.9f;
        /// <summary>0.2.0, the limp: two beats limpGapTicks apart and then a rest, limpPeriodTicks in all, each beat a
        /// ring of raised sand. 0 = the old even beat (beatIntervalTicks) with its fleck.</summary>
        public int limpPeriodTicks = 0;
        public int limpGapTicks = 24;
        public float ringCells = 2.2f;
        /// <summary>0.2.0, the pit: anything with water in it that steps within this many cells of the waiting drum is
        /// attacked from below (the swim component makes the funnel and the fight). 0 = only lured swimmers are struck.</summary>
        public float pitRange = 0f;
        public HediffDef submersionHediff;
        // ── Mask (the duumma), 0.2.1: it does not drum to hide. It walks with a soft, full, sloshing step; when a
        //    hunter or a heavy foot comes near it stands stock-still, the slosh stops, and only a faint dry tick is
        //    left: an empty husk. "The sand that went quiet." drumTicks/restTicks/beat* are not used by a Mask. ──
        /// <summary>A moving body of at least this size within heavyFootRadius freezes it (a Jawa is lighter).</summary>
        public float heavyFootBodySize = 0.9f;
        public float heavyFootRadius = 7f;
        /// <summary>Stillness this long before the husk is believed. A hunt begun closer than that is too late.</summary>
        public int settleTicks = 60;
        /// <summary>It stays still this long after the last threat was near.</summary>
        public int lingerTicks = 300;
        /// <summary>It cannot hold for ever: after this long it must walk again for breatherTicks.</summary>
        public int maxFreezeTicks = 3000;
        public int breatherTicks = 500;
        public SoundDef stepSound;
        public int stepIntervalTicks = 50;
        public SoundDef tickSound;
        public int tickIntervalTicks = 140;
        [MustTranslate] public string drummingText = "Drumming.";
        [MustTranslate] public string silentText = "";

        public RM_CompProperties_SandDrum() { compClass = typeof(RM_CompSandDrum); }
    }

    public class RM_CompSandDrum : ThingComp
    {
        private bool phaseOn;
        private int phaseEndTick = -1;
        private int forced;            // 0 auto, 1 pinned drumming, 2 pinned silent (probe)
        private bool wasActive;
        private List<Pawn> lured = new List<Pawn>();
        private int calledTotal;
        private int ambushes;
        private int brokeOff;
        private string lastNote = "";
        // Mask
        private int frozenSince = -1;
        private int lastThreatTick = -1;
        private int noFreezeUntil = -1;
        public int freezes, circled;
        public bool Frozen => frozenSince >= 0;

        public RM_CompProperties_SandDrum Props => (RM_CompProperties_SandDrum)props;
        public bool PhaseOn => forced == 1 || (forced == 0 && phaseOn);
        public int Forced => forced;
        public int TicksLeftInPhase => forced != 0 ? -1 : Mathf.Max(0, phaseEndTick - Find.TickManager.TicksGame);
        public IReadOnlyList<Pawn> Lured => lured;
        public int CalledTotal => calledTotal;
        public int Ambushes => ambushes;
        public int BrokeOff => brokeOff;
        public string LastNote => lastNote;

        /// <summary>True only while the drum is sounding: switch on, phase on, and the animal able to drum.</summary>
        public bool IsDrumming => Props.mode == RM_DrumMode.Mask ? IsHusk : RM_ScopeAsk.Drums && PhaseOn && CanDrumNow(parent as Pawn);

        /// <summary>Mask: true while the animal is believed to be an empty husk (still for settleTicks, or pinned).</summary>
        public bool IsHusk
        {
            get
            {
                Pawn p = parent as Pawn;
                if (!RM_ScopeAsk.Drums || p == null || !p.Spawned || p.Dead || p.Downed || p.InMentalState || p.Faction == Faction.OfPlayer)
                {
                    return false;
                }
                if (forced != 0)
                {
                    return forced == 1;
                }
                return frozenSince >= 0 && Find.TickManager.TicksGame - frozenSince >= Props.settleTicks;
            }
        }

        /// <summary>For other systems: is this pawn a drum that is sounding now?</summary>
        public static bool IsDrummingPawn(Pawn p)
        {
            RM_CompSandDrum d = p?.TryGetComp<RM_CompSandDrum>();
            return d != null && d.IsDrumming;
        }

        public void SetForced(int mode)
        {
            forced = mode;
            if (mode == 0 && phaseEndTick < Find.TickManager.TicksGame)
            {
                phaseEndTick = Find.TickManager.TicksGame + Props.restTicks.RandomInRange;
                phaseOn = false;
            }
        }

        private bool CanDrumNow(Pawn p)
        {
            if (p == null || !p.Spawned || p.Dead || p.Downed || p.InMentalState || !p.Awake())
            {
                return false;
            }
            if (p.Faction == Faction.OfPlayer)
            {
                return false; // a tamed animal no longer plays the wild game
            }
            if (Props.mode == RM_DrumMode.Lure && Busy(p))
            {
                return false; // hunting, fighting or eating: it is not lying in wait
            }
            RM_CompSandSwim swim = p.TryGetComp<RM_CompSandSwim>();
            if (swim != null && (swim.ActRunning || swim.Resting))
            {
                return false; // in its pit, or lying deep after it: the drum is silent
            }
            if (swim != null && Props.mode == RM_DrumMode.Lure && !swim.Submerged)
            {
                return false; // a lure drums from under the sand only: a body that shows tells no lie
            }
            return true;
        }

        private static bool Busy(Pawn p)
        {
            JobDef j = p.CurJobDef;
            return j == JobDefOf.PredatorHunt || j == JobDefOf.AttackMelee || j == JobDefOf.AttackStatic || j == JobDefOf.Ingest;
        }

        public override void CompTick()
        {
            base.CompTick();
            if (!(parent is Pawn pawn) || !pawn.Spawned)
            {
                return;
            }
            int now = Find.TickManager.TicksGame;
            if (Props.mode == RM_DrumMode.Mask)
            {
                TickMask(pawn, now);
                return;
            }
            if (Props.submersionHediff != null && pawn.IsHashIntervalTick(30))
            {
                UpdateHidden(pawn);
            }
            if (pawn.IsHashIntervalTick(30))
            {
                if (phaseEndTick < 0)
                {
                    phaseOn = false;
                    phaseEndTick = now + Props.restTicks.RandomInRange; // a fresh drum starts silent, staggered
                }
                if (forced == 0 && now >= phaseEndTick)
                {
                    phaseOn = !phaseOn;
                    phaseEndTick = now + (phaseOn ? Props.drumTicks.RandomInRange : Props.restTicks.RandomInRange);
                }
                bool active = IsDrumming;
                if (!active && (wasActive || lured.Count > 0))
                {
                    Release(RM_ScopeAsk.Drums ? "fell silent" : "switched off");
                }
                wasActive = active;
            }
            if (Props.pitRange > 0f && pawn.IsHashIntervalTick(15))
            {
                TryPit(pawn);
            }
            if (!wasActive)
            {
                return;
            }
            if (Props.limpPeriodTicks > 0)
            {
                if (RM_SandSwimKernel.DrumBeat(now + pawn.thingIDNumber * 7, Props.limpPeriodTicks, Props.limpGapTicks))
                {
                    Beat(pawn);
                }
            }
            else if (pawn.IsHashIntervalTick(Mathf.Max(30, Props.beatIntervalTicks)))
            {
                Beat(pawn);
            }
            if (pawn.IsHashIntervalTick(Mathf.Max(30, Props.pulseIntervalTicks)))
            {
                if (Props.mode == RM_DrumMode.Lure)
                {
                    Prune();
                    if (!TryAmbush(pawn))
                    {
                        CallSwimmers(pawn);
                    }
                }
                else
                {
                    BreakOffHunters(pawn);
                }
            }
        }

        private void Beat(Pawn pawn)
        {
            Props.beatSound?.PlayOneShot(new TargetInfo(pawn.Position, pawn.Map));
            beats++;
            RM_MapComponent_SandRelief relief = Props.limpPeriodTicks > 0 ? RM_MapComponent_SandRelief.For(pawn.Map) : null;
            if (relief != null)
            {
                // a ring of raised sand that runs out from the still spot and sinks: relief, not a glow
                Vector3 at = pawn.Position.ToVector3Shifted();
                at.y = 0f;
                relief.Ring(at, 0.25f, Props.ringCells * 0.5f + 0.9f, 46, 1f);
                for (int i = 0; i < 3; i++)
                {
                    relief.Grain(at + new Vector3(Rand.Range(-0.5f, 0.5f), 0f, Rand.Range(-0.5f, 0.5f)));
                }
                return;
            }
            FleckDef ring = Props.beatFleck ?? DefDatabase<FleckDef>.GetNamedSilentFail("PsycastAreaEffect");
            if (ring != null)
            {
                FleckMaker.Static(pawn.Position.ToVector3Shifted(), pawn.Map, ring, Props.beatFleckScale);
            }
            FleckMaker.ThrowDustPuffThick(pawn.DrawPos, pawn.Map, 1.0f, new Color(0.78f, 0.66f, 0.45f, 0.7f));
        }

        public int beats, pits;

        /// <summary>The pit: someone with water in them has stepped within reach of the waiting animal. It is given
        /// the attack; its swim component drops the funnel under them and brings it up in the middle.</summary>
        private void TryPit(Pawn drum)
        {
            // lying in wait, awake or asleep: the step over it wakes it
            if (!RM_ScopeAsk.Drums || drum.Dead || drum.Downed || drum.InMentalState || drum.Faction == Faction.OfPlayer || Busy(drum)
                || !RM_AmbushJobPolicy.MayForceJobOn(drum))
            {
                return;
            }
            RM_CompSandSwim swim = drum.TryGetComp<RM_CompSandSwim>();
            if (swim?.Ext == null || !swim.Submerged || swim.ActRunning || swim.Resting)
            {
                return;
            }
            float r2 = Props.pitRange * Props.pitRange;
            Map map = drum.Map;
            Pawn prey = null;
            foreach (IntVec3 c in GenRadial.RadialCellsAround(drum.Position, Props.pitRange, true))
            {
                if (!c.InBounds(map) || !RM_SandSwimUtility.IsSwimTerrain(c, map, swim.Ext))
                {
                    continue;
                }
                List<Thing> things = c.GetThingList(map);
                for (int i = 0; i < things.Count; i++)
                {
                    if (things[i] is Pawn p && p != drum && !p.Dead && p.def != drum.def && RM_SandSwimUtility.HasWaterInIt(p)
                        && p.BodySize <= drum.BodySize * 1.6f && !(p.TryGetComp<RM_CompSandSwim>()?.Submerged ?? false))
                    {
                        prey = p;
                        break;
                    }
                }
                if (prey != null)
                {
                    break;
                }
            }
            if (prey == null)
            {
                return;
            }
            Job strike = JobMaker.MakeJob(JobDefOf.AttackMelee, prey);
            strike.killIncappedTarget = true;
            strike.expiryInterval = 3000;
            drum.jobs.StartJob(strike, JobCondition.InterruptForced, null, false, true);
            pits++;
            lastNote = "pit under " + prey.LabelShort;
            phaseOn = false;
            phaseEndTick = Find.TickManager.TicksGame + Props.restTicks.RandomInRange / 4;
            Release("pit");
        }

        // ---------------- Lure ----------------

        public static bool IsSwimmer(Pawn p)
        {
            return p != null && p.TryGetComp<RM_CompSandSwim>() != null;
        }

        private bool MayCall(Pawn p)
        {
            if (p == null || p == parent || !p.Spawned || p.Dead || p.Downed || p.InMentalState || p.Drafted || !p.Awake())
            {
                return false;
            }
            if (p.Faction == Faction.OfPlayer || p.GetLord() != null || p.jobs == null || p.pather == null)
            {
                return false;
            }
            RM_CompSandSwim swim = p.TryGetComp<RM_CompSandSwim>();
            if (swim == null || !swim.Submerged || p.TryGetComp<RM_CompSandDrum>() != null)
            {
                return false; // not a swimmer under the sand, or another drum (a drum is not fooled by a drum)
            }
            Job cur = p.CurJob;
            if (cur != null && (cur.playerForced || cur.def == JobDefOf.PredatorHunt || cur.def == JobDefOf.AttackMelee || cur.def == JobDefOf.Ingest))
            {
                return false;
            }
            return true;
        }

        private bool HeadingHere(Pawn p)
        {
            Job cur = p.CurJob;
            return cur != null && cur.def == JobDefOf.Goto && cur.targetA.IsValid
                && (cur.targetA.Cell - parent.Position).LengthHorizontalSquared <= (Props.arriveRadius + 1) * (Props.arriveRadius + 1);
        }

        private void Prune()
        {
            lured.RemoveAll(p => p == null || !p.Spawned || p.Dead || p.Map != parent.Map || !HeadingHere(p));
        }

        private void CallSwimmers(Pawn drum)
        {
            Map map = drum.Map;
            float r2 = Props.radius * Props.radius;
            var cands = new List<Pawn>();
            IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                int d2 = (p.Position - drum.Position).LengthHorizontalSquared;
                if (d2 > r2 || d2 <= Props.arriveRadius * Props.arriveRadius || !IsSwimmer(p) || !MayCall(p) || HeadingHere(p))
                {
                    continue;
                }
                cands.Add(p);
            }
            cands.Sort((a, b) => (a.Position - drum.Position).LengthHorizontalSquared.CompareTo((b.Position - drum.Position).LengthHorizontalSquared));
            int called = 0;
            for (int i = 0; i < cands.Count && called < Props.maxCallsPerPulse; i++)
            {
                Pawn p = cands[i];
                IntVec3 dest = CellBeside(drum, p);
                if (!dest.IsValid)
                {
                    continue;
                }
                Job go = JobMaker.MakeJob(JobDefOf.Goto, dest);
                go.locomotionUrgency = LocomotionUrgency.Walk; // it thinks it found an easy meal
                go.expiryInterval = 2500;
                p.jobs.StartJob(go, JobCondition.InterruptForced, null, false, true);
                if (!lured.Contains(p))
                {
                    lured.Add(p);
                }
                called++;
                calledTotal++;
            }
            if (called > 0)
            {
                lastNote = "called " + called;
            }
        }

        private IntVec3 CellBeside(Pawn drum, Pawn swimmer)
        {
            IntVec3 best = IntVec3.Invalid;
            float bestD = float.MaxValue;
            foreach (IntVec3 c in GenRadial.RadialCellsAround(drum.Position, Props.arriveRadius, false))
            {
                if (!c.InBounds(drum.Map) || !c.Standable(drum.Map))
                {
                    continue;
                }
                float d = (c - swimmer.Position).LengthHorizontalSquared;
                if (d >= bestD || !swimmer.CanReach(c, PathEndMode.OnCell, Danger.Deadly))
                {
                    continue;
                }
                bestD = d;
                best = c;
            }
            return best;
        }

        private bool TryAmbush(Pawn drum)
        {
            if (!RM_AmbushJobPolicy.MayForceJobOn(drum))
            {
                return false;
            }
            float r2 = Props.ambushRange * Props.ambushRange;
            Pawn prey = null;
            IReadOnlyList<Pawn> pawns = drum.Map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (p == drum || p.Dead || p.Downed || p.Faction == Faction.OfPlayer || !IsSwimmer(p) || p.def == drum.def
                    || (p.Position - drum.Position).LengthHorizontalSquared > r2)
                {
                    continue;
                }
                prey = p;
                break;
            }
            if (prey == null)
            {
                return false;
            }
            prey.TryGetComp<RM_CompSandSwim>()?.ForceSurface(); // breached out of the sand by the strike
            SetHidden(drum, false);
            lured.Remove(prey);
            Job hunt = JobMaker.MakeJob(JobDefOf.PredatorHunt, prey);
            hunt.killIncappedTarget = true;
            drum.jobs.StartJob(hunt, JobCondition.InterruptForced, null, false, true);
            ambushes++;
            lastNote = "struck " + prey.LabelShort;
            // The lie is told; it stops drumming while it feeds.
            phaseOn = false;
            phaseEndTick = Find.TickManager.TicksGame + Props.restTicks.RandomInRange;
            Release("struck");
            return true;
        }

        private void Release(string why)
        {
            for (int i = 0; i < lured.Count; i++)
            {
                Pawn p = lured[i];
                if (p != null && p.Spawned && !p.Dead && p.jobs != null && HeadingHere(p) && !(p.CurJob?.playerForced ?? false))
                {
                    p.jobs.EndCurrentJob(JobCondition.InterruptForced);
                }
            }
            lured.Clear();
            lastNote = why;
        }

        // ---------------- Mask ----------------

        private void TickMask(Pawn pawn, int now)
        {
            if (pawn.IsHashIntervalTick(30))
            {
                bool may = RM_ScopeAsk.Drums && !pawn.Dead && !pawn.Downed && !pawn.InMentalState && pawn.Faction != Faction.OfPlayer
                    && forced != 2 && now >= noFreezeUntil && pawn.mindState?.meleeThreat == null
                    && (pawn.mindState == null || now - pawn.mindState.lastHarmTick > 600);
                string who = null;
                if (may && (forced == 1 || ThreatNear(pawn, out who)))
                {
                    lastThreatTick = now;
                }
                bool want = may && lastThreatTick >= 0 && now - lastThreatTick <= Props.lingerTicks;
                if (want && frozenSince >= 0 && forced == 0 && now - frozenSince > Props.maxFreezeTicks)
                {
                    want = false;                       // it cannot hold any longer
                    noFreezeUntil = now + Props.breatherTicks;
                    lastNote = "could not hold";
                }
                if (want && frozenSince < 0)
                {
                    frozenSince = now;
                    freezes++;
                    lastNote = "froze" + (who != null ? " at " + who : "");
                }
                else if (!want && frozenSince >= 0)
                {
                    frozenSince = -1;
                    if (pawn.CurJobDef == JobDefOf.Wait && pawn.jobs != null && !(pawn.CurJob?.playerForced ?? false))
                    {
                        pawn.jobs.EndCurrentJob(JobCondition.InterruptForced);
                    }
                }
                if (frozenSince >= 0 && pawn.Awake() && pawn.CurJobDef != JobDefOf.Wait && pawn.jobs != null)
                {
                    Job hold = JobMaker.MakeJob(JobDefOf.Wait);
                    hold.expiryInterval = Mathf.Max(120, Props.lingerTicks);
                    pawn.pather?.StopDead();
                    pawn.jobs.StartJob(hold, JobCondition.InterruptForced);
                }
                wasActive = IsHusk;
            }
            if (!RM_ScopeAsk.Drums)
            {
                return;
            }
            if (frozenSince >= 0)
            {
                if (Props.tickSound != null && pawn.IsHashIntervalTick(Mathf.Max(30, Props.tickIntervalTicks)))
                {
                    Props.tickSound.PlayOneShot(new TargetInfo(pawn.Position, pawn.Map));
                    beats++;
                }
                if (wasActive && pawn.IsHashIntervalTick(Mathf.Max(30, Props.pulseIntervalTicks)))
                {
                    BreakOffHunters(pawn);
                }
            }
            else if (Props.stepSound != null && pawn.pather != null && pawn.pather.Moving && pawn.IsHashIntervalTick(Mathf.Max(20, Props.stepIntervalTicks)))
            {
                Props.stepSound.PlayOneShot(new TargetInfo(pawn.Position, pawn.Map));
            }
        }

        /// <summary>A hunter under the sand within radius, or a heavy foot walking within heavyFootRadius.</summary>
        private bool ThreatNear(Pawn drum, out string who)
        {
            who = null;
            float hunter2 = Props.radius * Props.radius;
            float foot2 = Props.heavyFootRadius * Props.heavyFootRadius;
            IReadOnlyList<Pawn> pawns = drum.Map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (p == drum || p.def == drum.def || p.Dead || p.Downed)
                {
                    continue;
                }
                int d2 = (p.Position - drum.Position).LengthHorizontalSquared;
                if (d2 > hunter2)
                {
                    continue;
                }
                RM_CompSandSwim swim = p.TryGetComp<RM_CompSandSwim>();
                if (swim != null)
                {
                    // a hunter that swims; the one that lies in its pit and waits (the drazzik) is no footfall at all
                    if (p.Faction != Faction.OfPlayer && swim.Ext != null && !swim.Ext.staysPut)
                    {
                        who = p.LabelShort;
                        return true;
                    }
                    continue;
                }
                if (d2 <= foot2 && p.BodySize >= Props.heavyFootBodySize && p.pather != null && p.pather.Moving)
                {
                    who = p.LabelShort;
                    return true;
                }
            }
            return false;
        }

        /// <summary>The hunter's wake slows, circles the husk once and turns away.</summary>
        private bool CircleAndLeave(Pawn hunter, Pawn drum)
        {
            Map map = drum.Map;
            RM_CompSandSwim swim = hunter.TryGetComp<RM_CompSandSwim>();
            if (swim?.Ext == null || hunter.jobs == null)
            {
                return false;
            }
            Vector3 from = (hunter.Position - drum.Position).ToVector3();
            float a0 = from.sqrMagnitude < 0.01f ? 0f : from.AngleFlat();
            var cells = new List<IntVec3>();
            for (int k = 1; k <= 4; k++)
            {
                // three points of the ring round it, then one well away on the side it came from
                float ang = (a0 + (k < 4 ? k * 100f : 0f)) * Mathf.Deg2Rad;
                float r = k < 4 ? 3.5f : 13f;
                IntVec3 c = drum.Position + new IntVec3(Mathf.RoundToInt(Mathf.Sin(ang) * r), 0, Mathf.RoundToInt(Mathf.Cos(ang) * r));
                if (c.InBounds(map) && c.Standable(map) && RM_SandSwimUtility.IsSwimTerrain(c, map, swim.Ext)
                    && hunter.CanReach(c, PathEndMode.OnCell, Danger.Deadly))
                {
                    cells.Add(c);
                }
            }
            if (cells.Count == 0)
            {
                return false;
            }
            for (int k = 0; k < cells.Count; k++)
            {
                Job go = JobMaker.MakeJob(JobDefOf.Goto, cells[k]);
                go.locomotionUrgency = LocomotionUrgency.Amble;
                go.expiryInterval = 1200;
                if (k == 0)
                {
                    hunter.jobs.StartJob(go, JobCondition.InterruptForced, null, false, true);
                }
                else
                {
                    hunter.jobs.jobQueue.EnqueueLast(go);
                }
            }
            circled++;
            return true;
        }

        private void BreakOffHunters(Pawn drum)
        {
            float r2 = Props.radius * Props.radius;
            IReadOnlyList<Pawn> pawns = drum.Map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (p == drum || !p.Spawned || p.Dead || p.jobs == null || (p.Position - drum.Position).LengthHorizontalSquared > r2)
                {
                    continue;
                }
                Job cur = p.CurJob;
                if (cur == null || cur.def != JobDefOf.PredatorHunt || cur.targetA.Thing != drum || cur.playerForced || !IsSwimmer(p))
                {
                    continue;
                }
                if (p.TryGetComp<RM_CompSandSwim>()?.ActRunning ?? false)
                {
                    continue; // it has committed: this one did not freeze in time
                }
                if (!CircleAndLeave(p, drum))
                {
                    p.jobs.EndCurrentJob(JobCondition.InterruptForced);
                }
                brokeOff++;
                lastNote = p.LabelShort + " passed it by";
            }
        }

        // ---------------- hiding (drazzik) ----------------

        private void UpdateHidden(Pawn pawn)
        {
            // Hidden while it lies in wait. Off with the Drums switch (the scope switch also strips this hediff).
            if (pawn.TryGetComp<RM_CompSandSwim>() != null)
            {
                SetHidden(pawn, false); // 0.2.0: the swim component hides it under the sand; the older veil goes
                return;
            }
            bool want = RM_ScopeAsk.Drums && !pawn.Dead && !pawn.Downed && !pawn.InMentalState && !Busy(pawn) && pawn.Faction != Faction.OfPlayer;
            SetHidden(pawn, want);
        }

        private void SetHidden(Pawn pawn, bool hidden)
        {
            if (Props.submersionHediff == null || pawn.health == null)
            {
                return;
            }
            Hediff h = pawn.health.hediffSet.GetFirstHediffOfDef(Props.submersionHediff);
            if (hidden && h == null)
            {
                pawn.health.AddHediff(HediffMaker.MakeHediff(Props.submersionHediff, pawn));
            }
            else if (!hidden && h != null)
            {
                pawn.GetInvisibilityComp()?.BecomeVisible(instant: true);
                pawn.health.RemoveHediff(h);
            }
        }

        // ---------------- lifecycle ----------------

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            Release("gone");
        }

        public override void Notify_Killed(Map prevMap, DamageInfo? dinfo = null)
        {
            base.Notify_Killed(prevMap, dinfo);
            Release("dead");
        }

        public override string CompInspectStringExtra()
        {
            if (!RM_ScopeAsk.Drums)
            {
                return null;
            }
            if (Props.mode == RM_DrumMode.Mask)
            {
                return Frozen ? Props.drummingText : Props.silentText.NullOrEmpty() ? null : Props.silentText;
            }
            // a silent lure shows nothing: there is nothing for a person there to feel (field guide "The text of one click")
            return IsDrumming ? Props.drummingText : Props.silentText.NullOrEmpty() ? null : Props.silentText;
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref phaseOn, "rmDrumOn", false);
            Scribe_Values.Look(ref phaseEndTick, "rmDrumPhaseEnd", -1);
            Scribe_Values.Look(ref forced, "rmDrumForced", 0);
            Scribe_Values.Look(ref wasActive, "rmDrumWasActive", false);
            Scribe_Values.Look(ref calledTotal, "rmDrumCalled", 0);
            Scribe_Values.Look(ref ambushes, "rmDrumAmbushes", 0);
            Scribe_Values.Look(ref brokeOff, "rmDrumBrokeOff", 0);
            Scribe_Values.Look(ref frozenSince, "rmDrumFrozenSince", -1);
            Scribe_Values.Look(ref lastThreatTick, "rmDrumLastThreat", -1);
            Scribe_Values.Look(ref noFreezeUntil, "rmDrumNoFreezeUntil", -1);
            Scribe_Collections.Look(ref lured, "rmDrumLured", LookMode.Reference);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                if (lured == null)
                {
                    lured = new List<Pawn>();
                }
                lured.RemoveAll(p => p == null);
            }
        }
    }
}
