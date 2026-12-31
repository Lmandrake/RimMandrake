// Living faces: what one pawn's face is doing now. Nothing here is saved: the table forgets a pawn when the game does.
// The brain runs on the main thread, once per frame per drawn pawn, from the Draw phase; the drawing threads only read
// the pose it left for the next frame.
using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using System.Linq;
using System.Text;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RM_Faces
{
    public class RM_FaceState
    {
        public RM_FaceDef def;
        public int frame = -1, nextSlow, nextRare, stampSeen = int.MinValue;
        public bool broken;                 // the brain threw: rest for good
        // read slowly
        public RM_FaceIn inp;
        public int targetKey;
        public bool geneEyes;               // a gene draws coloured eyes on this head, and they stay
        public bool hideGeneEyes, ownBody, ownBeard, ownChin, lying, droopLying, bruise, scar, brokenLamp, madeLeft, madeRight; public int loss, made;   // loss: RM_LossKey bits. made: a bionic or other eye with a picture of the game
        public int lastHarmTick = -99999;
        public int lastingKey = -1;
        public int epoch;
        public Pawn seen; public float tSeen = -1000f, nextLook;      // the raider in view, and when he was first seen
        public Thing idleAt; public float nextIdle; public int idleSlot;      // what he looks at when nothing calls
        public Thing turnTo; public bool turnFront; public float nextTurn;      // idle, he turns his body to what he looks at (TurnAll does it, after the tick)
        public Thing whyThing; public IntVec3 whyCell;
        public string why = "";             // the gaze reason in words, for the record of a check
        // machines
        public RM_LampState lampState = RM_LampState.Calm;
        public float tLampState;
        public bool lampTarget; public float lampAimX;
        public int lampCount;
        // results, read by the drawing threads
        public RM_FacePose pose, rest;
        public RM_LampPose[] lamps = new RM_LampPose[4];
        public RM_LampPose[] lampsRest = new RM_LampPose[4];
        public RM_Style style;
        public int showStyle = -1, showSeed;     // a check tool only (Twin): this pawn in one solution, in step with its twins; never saved
        public float stalkUp, stalkOut;
        public float perk, tPerk;                // where the ears are now
        public string act;                       // a check tool only (Act): a staged mood
        public float canvasH = 1.5f;     // the height of the acting node's canvas on the map, cells (measured by a part)
    }

    public static class RM_FaceStates
    {
        private static readonly ConditionalWeakTable<Pawn, RM_FaceState> table = new ConditionalWeakTable<Pawn, RM_FaceState>();

        /// <summary>Every pawn that has a state, weakly held: for a change of a switch, which must reach the unspawned too.</summary>
        public static readonly List<System.WeakReference<Pawn>> known = new List<System.WeakReference<Pawn>>();

        /// <summary>While another save is read there are pawns already but no world and no player's faction to ask for.</summary>
        public static bool Ready { get { return Current.Game?.World?.factionManager != null && Faction.OfPlayerSilentFail != null; } }
        private static readonly System.WeakReference<Game> game = new System.WeakReference<Game>(null);
        /// <summary>The list belongs to one game: the people of a game left behind have no faction relations to ask for.</summary>
        public static void ForThisGame()
        {
            Game now = Current.Game;
            if (game.TryGetTarget(out Game was) && was == now) return;
            known.Clear(); if (now != null) game.SetTarget(now);
        }

        public static bool TryGet(Pawn pawn, out RM_FaceState st)
        {
            if (pawn == null) { st = null; return false; }
            return table.TryGetValue(pawn, out st);
        }

        /// <summary>Main thread (tree setup). A null def forgets the pawn.</summary>
        public static readonly object gate = new object();   // tree setup may run on a drawing thread (TryGetMatrix's fallback)
        public static RM_FaceState Set(Pawn pawn, RM_FaceDef def) { lock (gate) return SetLocked(pawn, def); }
        private static RM_FaceState SetLocked(Pawn pawn, RM_FaceDef def)
        {
            RM_FaceState st;
            string bp = def == null ? null : RM_Beards.Like(pawn, def); bool beard = bp != null, chin = RM_Beards.Chin(bp);
            if (def == null) { if (table.TryGetValue(pawn, out st)) table.Remove(pawn); return null; }
            if (table.TryGetValue(pawn, out st))
            {
                if (st.def == def) { st.ownBody = RM_PawnRenderNode_Body.Own(pawn, def) != null; st.ownBeard = beard; st.ownChin = chin; RM_FaceBrain.Lasting(pawn, st, false); return st; }   // a death sets the tree up again: the rest pose must be the dead one
                table.Remove(pawn);
            }
            st = new RM_FaceState { def = def, hideGeneEyes = def.HidesGeneEyes(), ownBody = RM_PawnRenderNode_Body.Own(pawn, def) != null, ownBeard = beard, ownChin = chin };
            int n = 0;
            if (def.parts != null) foreach (RM_FacePart p in def.parts) if (p.kind == RM_PartKind.LampGlow && p.index + 1 > n) n = p.index + 1;
            st.lampCount = Mathf.Clamp(n, 1, 4);
            st.rest.eyeScale = 1f; st.rest.mouthScale = 1f; st.pose = st.rest;
            for (int i = 0; i < 4; i++) { st.lamps[i].bright = 1f; st.lamps[i].size = 1f; st.lampsRest[i] = st.lamps[i]; }
            if (def.parts.NullOrEmpty())      // no part measures the canvas: take the head's (or body's) own width for the neck pivot
                try { if (pawn.RaceProps.Humanlike) st.canvasH = def.onBody ? HumanlikeMeshPoolUtility.HumanlikeBodyWidthForPawn(pawn) : HumanlikeMeshPoolUtility.HumanlikeHeadWidthForPawn(pawn); }
                catch (Exception) { st.canvasH = 1.5f; }
            table.Add(pawn, st);
            ForThisGame();
            if (known.Count > 400) known.RemoveAll(w => !w.TryGetTarget(out Pawn q) || q.Discarded);
            known.Add(new System.WeakReference<Pawn>(pawn));
            RM_FaceBrain.Lasting(pawn, st, false);      // before the first picture of it is made
            return st;
        }
    }

    /// <summary>Our own clock: seconds of game time, at most three times real time, stopped in a pause.</summary>
    public static class RM_Clock
    {
        public static float now = 100f;
        public static int epoch;
        private static int frame = -1;
        public static void Step(int f)
        {
            if (f == frame) return;
            frame = f;
            TickManager tm = Find.TickManager;
            if (tm == null || tm.Paused) return;
            float dt = RealTime.deltaTime; if (dt > 0.1f) dt = 0.1f;
            now += dt * Mathf.Min(tm.TickRateMultiplier, 3f);
            if (now > 80000f) { now = 100f; epoch++; }     // keep the float exact enough; a jump once a day of play
        }
    }

    /// <summary>Who spoke to whom in the last seconds, from the play log (it names the speaker first).</summary>
    public static class RM_Talk
    {
        private static readonly Dictionary<int, KeyValuePair<int, Pawn>> roles = new Dictionary<int, KeyValuePair<int, Pawn>>();
        private static int nextFrame;
        public const int SpeakTicks = 240;

        public static int Role(Pawn p, out Pawn other)
        {
            int f = RealTime.frameCount;
            if (f >= nextFrame || f < nextFrame - 100) { nextFrame = f + 8; Scan(); }
            if (roles.TryGetValue(p.thingIDNumber, out KeyValuePair<int, Pawn> r)) { other = r.Value; return r.Key; }
            other = null; return 0;
        }

        private static void Scan()
        {
            roles.Clear();
            List<LogEntry> all = Find.PlayLog?.AllEntries;
            if (all == null) return;
            for (int i = 0; i < all.Count && i < 40; i++)
            {
                LogEntry e = all[i];
                if (e.Age > SpeakTicks) break;
                if (!(e is PlayLogEntry_Interaction)) continue;
                Pawn a = null, b = null; int k = 0;
                foreach (Thing t in e.GetConcerns()) { if (k == 0) a = t as Pawn; else if (k == 1) b = t as Pawn; k++; }
                if (a == null || b == null) continue;
                // newest first: a pawn already given a role keeps it, so one mouth moves at a time
                if (roles.ContainsKey(a.thingIDNumber) || roles.ContainsKey(b.thingIDNumber)) continue;
                roles[a.thingIDNumber] = new KeyValuePair<int, Pawn>(1, b);
                roles[b.thingIDNumber] = new KeyValuePair<int, Pawn>(2, a);
            }
        }
    }

    public static class RM_FaceBrain
    {
        private static readonly RM_LampState[] show = { RM_LampState.Calm, RM_LampState.Working, RM_LampState.Searching, RM_LampState.Aiming, RM_LampState.Off };

        public static void Touch(Pawn pawn, RM_FaceState st)
        {
            int f = RealTime.frameCount;
            if (st.frame == f || st.broken) return;
            st.frame = f;
            try { Step(pawn, st, f); }
            catch (Exception e)
            {
                st.broken = true; st.pose = st.rest;
                Log.ErrorOnce("[Living faces] the face of " + pawn + " rests after an error: " + e, 77120000 ^ pawn.thingIDNumber);
            }
        }

        private static void Step(Pawn pawn, RM_FaceState st, int f)
        {
            RM_Clock.Step(f);
            float t = RM_Clock.now;
            RM_FacesSettings s = RM_FacesMod.S;
            RM_FaceDef def = st.def;
            Rebase(st);
            if (f >= st.nextSlow) { st.nextSlow = f + 8 + (pawn.thingIDNumber & 3); Slow(pawn, st, t); }
            st.inp.facing = pawn.Rotation.AsInt;
            st.inp.headActing = s.headActing && def.headActs;
            st.inp.trueGaze = s.trueGaze && !st.lying;      // lying, the drawn facing is not the pawn's: no gaze to a place
            bool droopLying = st.lying && st.inp.asleep && !def.lids;      // a lidless sleeper in bed: the head still droops
            st.inp.noTilt = st.lying && !droopLying;
            st.style = def.OneManner ? RM_Style.Realism : st.showStyle >= 0 ? (RM_Style)st.showStyle : RM_FacesMod.StyleAt(pawn.Position.x);
            RM_FacePose p = RM_FaceMath.Pose(ref st.inp, t, st.style);
            p.headAngle *= def.tilt;
            float body = def.tilt < 1f ? def.tilt : 1f; p.headDx *= body;      // a hood or a heavy head slides less too: it hung beside the neck (review 002)
            float dt = Mathf.Clamp(t - st.tPerk, 0f, 0.2f); st.tPerk = t;      // an ear needs a moment; no lid or mouth does
            st.perk = p.perk = Mathf.MoveTowards(st.perk, p.perk, dt * 7f);
            st.stalkUp = p.stalkUp = Mathf.MoveTowards(st.stalkUp, p.stalkUp, dt * 5f); st.stalkOut = p.stalkOut = Mathf.MoveTowards(st.stalkOut, p.stalkOut, dt * 5f);
            if (droopLying) { p.headDx = 0f; p.headDz = 0f; }
            st.droopLying = droopLying;
            if (!s.markTired && p.brow == 3) p.brow = 0;
            st.pose = p;
            if (def.machine) Lamps(pawn, st, t, s);
        }

        /// <summary>The clock began again: every stored time is long ago.</summary>
        private static void Rebase(RM_FaceState st)
        {
            if (st.epoch == RM_Clock.epoch) return;
            st.epoch = RM_Clock.epoch;
            st.inp.tHurt = -1000f; st.inp.tTarget = -1000f; st.tLampState = -1000f; st.nextLook = 0f; st.tSeen = -1000f; st.nextIdle = 0f; st.nextTurn = 0f;
        }

        /// <summary>What lasts (shut eyes, marks, a dark lamp): the pose of portraits and of the saved far picture.
        /// Main thread, never from inside a draw: a picture marked dirty while it is being made is marked clean after it.</summary>
        public static void Lasting(Pawn pawn, RM_FaceState st, bool mark)
        {
            if (st.broken || !RM_FaceStates.Ready) return;
            try
            {
                RM_Clock.Step(RealTime.frameCount);
                float t = RM_Clock.now;
                RM_FaceDef def = st.def;
                Rebase(st);
                Rare(pawn, st);
                Slow(pawn, st, t);
                RM_FacePose r = default(RM_FacePose);
                r.eyeScale = 1f; r.mouthScale = 1f;
                bool shut = (st.inp.dead || st.inp.asleep || st.inp.unconscious) && def.lids;
                r.shutL = shut || st.inp.lostLeft; r.shutR = shut || st.inp.lostRight;
                RM_Style sty = def.OneManner ? RM_Style.Realism : st.showStyle >= 0 ? (RM_Style)st.showStyle : RM_FacesMod.S.style;
                if (sty == RM_Style.BigFeatures) { r.drawOpenEye = true; r.eyeScale = RM_FaceMath.Numbers(sty).eyeScale; }      // the portrait has the eyes of the map
                st.rest = r;
                if (def.machine) Lamps(pawn, st, t, RM_FacesMod.S);
                bool off = st.lampState == RM_LampState.Off || st.lampState == RM_LampState.Dormant;
                int key = (r.shutL ? 1 : 0) | (r.shutR ? 2 : 0) | (st.bruise ? 4 : 0) | (st.scar ? 8 : 0) | (off ? 16 : 0);
                if (key != st.lastingKey || st.stampSeen != RM_FacesMod.stamp)
                {
                    st.lastingKey = key; st.stampSeen = RM_FacesMod.stamp;
                    if (mark)
                    {
                        if (pawn.RaceProps.Humanlike) GlobalTextureAtlasManager.TryMarkPawnFrameSetDirty(pawn);
                        PortraitsCache.SetDirty(pawn);
                    }
                }
            }
            catch (Exception e)
            {
                st.broken = true; st.pose = st.rest;
                Log.ErrorOnce("[Living faces] the face of " + pawn + " rests after an error: " + e, 77130000 ^ pawn.thingIDNumber);
            }
        }

        private static bool HasGeneEyes(Pawn pawn)
        {
            if (pawn.genes == null) return false;
            List<Gene> gs = pawn.genes.GenesListForReading;
            for (int i = 0; i < gs.Count; i++)
            {
                List<PawnRenderNodeProperties> rn = gs[i].def.renderNodeProperties;
                if (rn == null || !gs[i].Active) continue;
                for (int k = 0; k < rn.Count; k++) if (rn[k] is PawnRenderNodeProperties_Eye) return true;
            }
            return false;
        }

        internal static bool OnHead(BodyPartRecord part) => part?.groups != null && part.depth != BodyPartDepth.Inside
            && (part.groups.Contains(BodyPartGroupDefOf.FullHead) || part.groups.Contains(BodyPartGroupDefOf.UpperHead) || part.groups.Contains(BodyPartGroupDefOf.Eyes));

        private static void Rare(Pawn pawn, RM_FaceState st)
        {
            RM_FacesSettings s = RM_FacesMod.S;
            bool l = false, r = false, bruise = false, scar = false, ml = false, mr = false;
            HediffSet hs = pawn.health?.hediffSet;
            if (hs != null)
            {
                List<Hediff> hd = hs.hediffs;
                for (int i = 0; i < hd.Count; i++)
                {
                    Hediff h = hd[i];
                    BodyPartRecord part = h.Part;
                    if (part == null) continue;
                    if (part.depth == BodyPartDepth.Inside) { if (h.Visible && RM_Losses.Blow(h)) bruise = true; continue; }      // a cracked skull shows; a hurt brain is no bruise on the cheek
                    if (h is Hediff_AddedPart && h.def.HasDefinedGraphicProperties)
                    {
                        if (part.woundAnchorTag == "LeftEye") ml = true; else if (part.woundAnchorTag == "RightEye") mr = true;
                        continue;
                    }
                    if (h is Hediff_MissingPart)
                    {
                        if (part.woundAnchorTag == "LeftEye") l = true; else if (part.woundAnchorTag == "RightEye") r = true;
                        continue;
                    }
                    if (!(h is Hediff_Injury)) continue;
                    if (!OnHead(part)) continue;
                    if (h.IsPermanent()) scar = true; else if (h.Visible) bruise = true;
                }
            }
            st.inp.lostLeft = l; st.inp.lostRight = r; st.madeLeft = ml; st.madeRight = mr;
            st.made = RM_Losses.Made(pawn, st.def);
            int loss = RM_Losses.Of(pawn, st.def); if (loss != st.loss) { st.loss = loss; if (st.def.cuts != null) RM_Losses.Dirty(pawn); }
            RM_FacePicks fp = pawn.TryGetComp<RM_FacePicks>(); if (fp != null) { st.showStyle = fp.style; st.showSeed = fp.seed; }
            st.geneEyes = st.def.keepGeneEyes && HasGeneEyes(pawn);
            st.bruise = bruise && s.markBruise; st.scar = scar && s.markScar;
        }

        private static void Slow(Pawn pawn, RM_FaceState st, float t)
        {
            RM_FaceDef def = st.def;
            st.inp.seed = pawn.thingIDNumber;
            st.inp.lids = def.lids; st.inp.gaze = def.gaze; st.inp.mouth = def.mouth; st.inp.eyesApart = def.eyesApart; st.inp.hasMaw = def.HasMaw;
            bool dead = pawn.Dead;
            bool awake = !dead && pawn.Awake();
            st.inp.dead = dead || pawn.IsShambler;      // a risen corpse shows no life: eyes shut, no acting
            st.inp.asleep = !dead && !awake && !pawn.Downed;
            st.inp.unconscious = !dead && !awake && pawn.Downed;
            st.lying = dead || pawn.GetPosture() != PawnPosture.Standing || pawn.IsShambler;
            st.inp.pain = dead ? 0f : Mathf.Clamp01(pawn.health.hediffSet.PainTotal);
            Need_Rest rest = pawn.needs?.rest;
            st.inp.tired = rest == null ? 0f : Mathf.Clamp01((0.28f - rest.CurLevel) / 0.18f);
            int harm = pawn.mindState?.lastHarmTick ?? -99999;
            if (harm != st.lastHarmTick) { if (st.lastHarmTick != -99999 || harm > Find.TickManager.TicksGame - 60) st.inp.tHurt = t; st.lastHarmTick = harm; }
            if (st.inp.tHurt == 0f) st.inp.tHurt = -1000f;
            JobDef jd = awake ? pawn.CurJobDef : null;
            st.inp.angry = awake && (pawn.InAggroMentalState || jd == JobDefOf.AttackMelee || jd == JobDefOf.SocialFight);
            st.inp.afraid = awake && (jd == JobDefOf.Flee || jd == JobDefOf.FleeAndCower || pawn.MentalStateDef == MentalStateDefOf.PanicFlee);
            Pawn other = null;
            int role = awake ? RM_Talk.Role(pawn, out other) : 0;
            if (role == 0) other = null;
            st.inp.speaking = role == 1; st.inp.listening = role == 2;

            // the gaze: only a true thing may hold it
            RM_Reason reason = RM_Reason.None; Thing thing = null; IntVec3 cell = IntVec3.Invalid; string why = "";
            if (awake && pawn.Spawned)
            {
                Stance_Busy busy = pawn.stances?.curStance as Stance_Busy;
                Thing enemy = pawn.mindState?.enemyTarget; bool sees = Sees(pawn, st);
                if (TrueAim(busy, pawn))
                {
                    thing = busy.focusTarg.Thing; cell = busy.focusTarg.Cell;
                    reason = RM_Reason.Foe; why = "aims at";      // a verb aimed is an aim, at a deer or a prisoner too
                }
                else if (Real(enemy, pawn, sees ? 45f : 3f) && !Unseen(enemy) && (pawn.Drafted || pawn.HostileTo(enemy)))
                { reason = RM_Reason.Foe; thing = enemy; why = "foe"; }
                else if (sees && Raider(pawn, st, t, true)) { reason = RM_Reason.Foe; thing = st.seen; why = "notices"; }
                else if (other != null && Real(other, pawn, 12f))
                {
                    reason = RM_Reason.Friend; thing = other; why = role == 1 ? "speaks to" : "listens to";
                    if (!st.lying && MayTurn(pawn, st.inp.headActing && st.inp.trueGaze) && Side(pawn, other) != pawn.Rotation && st.turnTo == null) { st.turnTo = other; turning.Enqueue(pawn); }
                }
                else
                {
                    Job job = pawn.CurJob;
                    if (job != null && job.targetA.IsValid && !IdleJob(job.def))
                    {
                        LocalTargetInfo a = job.targetA;
                        // a thing in his own hands has no place: look where it goes (a hauler), or down before him (an eater)
                        if (a.HasThing && !a.Thing.Spawned && pawn.carryTracker?.CarriedThing == a.Thing)
                            a = job.targetB.IsValid && job.targetB != a ? job.targetB : new LocalTargetInfo(pawn.Position + pawn.Rotation.FacingCell);
                        if (a.HasThing ? Real(a.Thing, pawn, 30f) : a.Cell.InHorDistOf(pawn.Position, 30f))
                        {
                            if (!a.HasThing || a.Thing != pawn)
                            {
                                bool food = job.def == JobDefOf.Ingest;
                                bool friend = !food && a.Thing is Pawn && !pawn.HostileTo(a.Thing);
                                reason = food ? RM_Reason.Food : (friend ? RM_Reason.Friend : RM_Reason.Work);
                                thing = a.Thing; cell = a.Cell; why = job.def.defName;
                            }
                        }
                    }
                    if (reason == RM_Reason.None && sees && Raider(pawn, st, t, false)) { reason = RM_Reason.Foe; thing = st.seen; why = "watches"; }
                    if (reason == RM_Reason.None && sees && !st.lying && Idle(pawn, st, t)) { reason = RM_Reason.Idle; thing = st.idleAt; why = "looks at"; }
                }
            }
            float dx = 0f, dz = 0f;
            if (reason != RM_Reason.None)
            {
                Vector3 me = pawn.DrawPos;
                Vector3 to = thing != null ? thing.DrawPos : cell.ToVector3Shifted();
                dx = to.x - me.x; dz = to.z - me.z;
                float len = Mathf.Sqrt(dx * dx + dz * dz);
                if (len < 0.3f) { reason = RM_Reason.None; why = ""; } else { dx /= len; dz /= len; }
            }
            int key = reason == RM_Reason.None ? 0 : (thing != null ? thing.thingIDNumber : cell.GetHashCode() ^ 0x5bd1e995) * 8 + (int)reason;
            if (st.act == null)
            {
                if (key != st.targetKey) { RM_FaceMath.Retarget(ref st.inp, t, reason, dx, dz); st.targetKey = key; }
                st.inp.reason = reason; st.inp.dirX = dx; st.inp.dirZ = dz;
            }
            if (st.showSeed != 0) st.inp.seed = st.showSeed;
            if (st.act != null) RM_FaceDebug.Staged(st, t);
            st.why = reason == RM_Reason.None ? "" : why; st.whyThing = thing; st.whyCell = cell;      // the words are joined only when asked (Describe)
            if (def.machine) LampState(pawn, st, t, dead, awake, jd, reason, dx);
        }

        /// <summary>Nothing calls: every few seconds he looks at a real thing near by (a neighbour, the fire, a meal, for a Jawa scrap),
        /// then lets it go. The choice comes from his number and the count of his looks, never from the game's own dice.</summary>
        private static bool Idle(Pawn pawn, RM_FaceState st, float t)
        {
            if (t >= st.nextIdle || t < st.nextIdle - 9f)
            {
                int k = ++st.idleSlot, seed = pawn.thingIDNumber;
                bool due = t >= st.nextTurn && pawn.Rotation != Rot4.South, rest = st.idleAt != null && RM_FaceMath.Hash01(seed, k * 5 + 101) < (due ? 0.55f : 0.4f);      // between two looks the head comes back
                if (rest && (t >= st.nextTurn || t < st.nextTurn - 15f) && pawn.Rotation != Rot4.South && !st.turnFront && MayTurn(pawn, st.inp.headActing && st.inp.trueGaze))
                {   // at rest he faces the front again, as every idle person of the game does; from there each side is a turn that is seen (review 015, FA13-2)
                    if (st.turnTo == null) turning.Enqueue(pawn);
                    st.turnTo = null; st.turnFront = true; st.nextTurn = t + 1.5f + 2f * RM_FaceMath.Hash01(seed, k * 5 + 106);
                }
                st.idleAt = rest ? null : Near(pawn, st, seed, k, t >= st.nextTurn && MayTurn(pawn, st.inp.headActing && st.inp.trueGaze));
                st.nextIdle = t + (rest ? 0.8f + 1.4f * RM_FaceMath.Hash01(seed, k * 5 + 102) : 2.4f + 3.2f * RM_FaceMath.Hash01(seed, k * 5 + 103));
            }
            if (st.idleAt == null || Unseen(st.idleAt) || !Real(st.idleAt, pawn, 9f)) return false;
            if ((t >= st.nextTurn || t < st.nextTurn - 15f) && MayTurn(pawn, st.inp.headActing && st.inp.trueGaze) && Side(pawn, st.idleAt) != pawn.Rotation)
            {
                if (st.turnTo == null && !st.turnFront) turning.Enqueue(pawn);
                st.turnFront = false; st.turnTo = st.idleAt; st.nextTurn = t + 3f + 3.5f * RM_FaceMath.Hash01(pawn.thingIDNumber, st.idleSlot * 5 + 105);
            }
            return Ahead(pawn, st.idleAt.Position);
        }

        /// <summary>Truly idle, on his feet or a stool: nothing else decides where he faces. From afar a turned eye is not seen, a turned person is (review 014, FA13-2).</summary>
        private static bool MayTurn(Pawn p, bool on)
        {
            JobDef d = p.CurJobDef; JobDriver jd = p.jobs?.curDriver;      // between two jobs there is no driver
            return on && jd != null && !jd.HandlingFacing && !(p.stances?.stunner?.Stunned ?? false) && !p.IsShambler && !p.Drafted && !p.Downed && (d == JobDefOf.Wait || d == JobDefOf.Wait_Wander || d == JobDefOf.Wait_MaintainPosture || d == JobDefOf.Wait_Combat)      // with a foe about, the gaze goes to him and nobody idles
                && !(p.pather?.Moving ?? false) && !(p.stances?.curStance is Stance_Busy) && !p.CurJob.GetTarget(jd.rotateToFace).IsValid;
        }
        /// <summary>The way he faces to see it. Never away from the player: for a thing behind him he stays as he is.</summary>
        private static Rot4 Side(Pawn p, Thing x)
        {
            Rot4 r = Pawn_RotationTracker.RotFromAngleBiased((x.Position - p.Position).ToVector3().AngleFlat()); return r == Rot4.North || x.Position == p.Position ? p.Rotation : r;
        }
        /// <summary>To see this he would have to show the player his back: an idle look never goes there, or a whole turn is lost (review 015, FA13-2).</summary>
        private static bool Behind(Pawn p, IntVec3 c) { return !Ahead(p, c) && Pawn_RotationTracker.RotFromAngleBiased((c - p.Position).ToVector3().AngleFlat()) == Rot4.North; }
        private static readonly System.Collections.Concurrent.ConcurrentQueue<Pawn> turning = new System.Collections.Concurrent.ConcurrentQueue<Pawn>();      // the pictures are drawn on several threads
        /// <summary>After a tick of the game, never while a picture is drawn: only those who asked for it are touched.</summary>
        public static void TurnAll()
        {
            while (turning.TryDequeue(out Pawn p))
            {
                if (p.Spawned && !p.Dead) TurnTo(p, p.TryGetComp<RM_FacePicks>()?.sits ?? false);
                else if (RM_FaceStates.TryGet(p, out RM_FaceState st)) { st.turnTo = null; st.turnFront = false; }
            }
        }
        /// <summary>A pawn whose facing a staging locked stays, unless he is seated.</summary>
        private static void TurnTo(Pawn p, bool seated)
        {
            if (!RM_FaceStates.TryGet(p, out RM_FaceState st) || st.turnTo == null && !st.turnFront) return;
            Thing x = st.turnTo; st.turnTo = null; st.turnFront = false; bool locked = p.debugRotLocked;      // no thing: to the front
            if (locked && !seated || x != null && (!x.Spawned || x.Map != p.Map) || !p.Awake() || p.GetPosture() != PawnPosture.Standing || !MayTurn(p, RM_FacesMod.S.enabled && RM_FacesMod.S.headActing && RM_FacesMod.S.trueGaze)) return;
            p.debugRotLocked = false; p.Rotation = x == null ? Rot4.South : Side(p, x); p.debugRotLocked = locked;
        }

        /// <summary>Somebody whom nobody can see (Horaxian invisibility, a hidden sightstealer): no head may turn to him (review 003, FA3-3).</summary>
        private static bool Unseen(Thing x) { return x is Pawn p && (p.IsPsychologicallyInvisible() || p.IsHiddenFromPlayer()); }

        /// <summary>He has eyes that see: neither lost nor bound. A machine has lamps, and they are another matter.</summary>
        private static bool Sees(Pawn pawn, RM_FaceState st)
        {
            return st.def.machine || !(st.inp.lostLeft && st.inp.lostRight) && !PawnUtility.IsBiologicallyBlind(pawn) && !PawnUtility.IsArtificiallyBlind(pawn);
        }

        /// <summary>Not behind his back: a head does not turn that far.</summary>
        private static bool Ahead(Pawn pawn, IntVec3 c)
        {
            IntVec3 d = c - pawn.Position, f = pawn.Rotation.FacingCell;
            return (d.x != 0 || d.z != 0) && d.x * f.x + d.z * f.z >= 0;
        }

        private static readonly List<KeyValuePair<Thing, float>> about = new List<KeyValuePair<Thing, float>>();
        private static Thing Near(Pawn pawn, RM_FaceState st, int seed, int k, bool turns)
        {
            lock (about)
            {
                about.Clear(); float sum = 0f; Map map = pawn.Map; Thing was = st.idleAt;
                int n = GenRadial.NumCellsInRadius(7f);
                for (int i = 0; i < n; i++)
                {
                    IntVec3 c = pawn.Position + GenRadial.RadialPattern[i];
                    if (!c.InBounds(map) || c.Fogged(map) || !turns && !Ahead(pawn, c) || turns && c.z > pawn.Position.z && Behind(pawn, c)) continue;
                    List<Thing> ts = map.thingGrid.ThingsListAtFast(c);
                    for (int j = 0; j < ts.Count; j++)
                    {
                        float w = ts[j] == pawn || ts[j] == was ? 0f : Draw(ts[j], st.def);
                        if (w <= 0f) continue;
                        w /= 1f + 0.12f * (c - pawn.Position).LengthHorizontal;
                        if (turns && Side(pawn, ts[j]) == pawn.Rotation) w *= 0.25f;      // a turn is due: rather to something on another side, or he sits for half a minute like a picture (review 015, FA13-2)
                        about.Add(new KeyValuePair<Thing, float>(ts[j], w)); sum += w;
                    }
                }
                Thing got = null;
                for (int turn = 0; turn < 3 && got == null && sum > 0f; turn++)
                {
                    float at = RM_FaceMath.Hash01(seed, k * 5 + 104 + turn * 977) * sum;
                    foreach (KeyValuePair<Thing, float> a in about)
                        if ((at -= a.Value) < 0f) { if (GenSight.LineOfSight(pawn.Position, a.Key.Position, map, true)) got = a.Key; break; }
                }
                about.Clear(); return got;
            }
        }

        /// <summary>How much a thing draws an idle eye. 0: nobody looks at it.</summary>
        private static float Draw(Thing x, RM_FaceDef def)
        {
            if (def.likes != null) for (int i = 0; i < def.likes.Count; i++) if (x.def.defName.StartsWith(def.likes[i], StringComparison.Ordinal)) return 6f;
            if (x is Pawn p) return Unseen(p) ? 0f : p.RaceProps.Humanlike || p.RaceProps.IsMechanoid ? 3f : 1.5f;
            if (x is Fire) return 5f;
            if (x is Corpse) return 2f;
            if (x.def.category == ThingCategory.Item) return x.def.IsNutritionGivingIngestible ? 1.5f : (x.def.IsWeapon ? 0.8f : 0.25f);
            if (x.def.building != null && x.TryGetComp<CompFireOverlay>() != null) return x.TryGetComp<CompGlower>()?.Glows == true ? 2.5f : 0.4f;
            return 0f;
        }

        /// <summary>The nearest enemy he can truly see, looked for about every second. `fresh`: only in the first seconds
        /// after he came into view, when a head snaps round from anything it does; later work and talk go before it.</summary>
        private static bool Raider(Pawn pawn, RM_FaceState st, float t, bool fresh)
        {
            if (t >= st.nextLook || t < st.nextLook - 5f)
            {
                st.nextLook = t + 0.8f + (pawn.thingIDNumber & 7) * 0.05f;
                Pawn best = null; float near = 40f * 40f;
                if (pawn.Faction != null && !pawn.IsPrisoner)
                    foreach (IAttackTarget x in pawn.Map.attackTargetsCache.TargetsHostileToFaction(pawn.Faction))
                    {
                        if (!(x.Thing is Pawn p) || !Real(p, pawn, 40f) || p.Downed || p.IsPrisoner || p.ThreatDisabled(pawn)) continue;
                        float d = (p.Position - pawn.Position).LengthHorizontalSquared;
                        if (d < near && GenSight.LineOfSight(pawn.Position, p.Position, pawn.Map, true)) { near = d; best = p; }
                    }
                if (best != null && (st.seen == null || t - st.tSeen > 60f && best != st.seen)) st.tSeen = t;
                st.seen = best;
            }
            return st.seen != null && !Unseen(st.seen) && Real(st.seen, pawn, 45f) && !st.seen.Downed && (!fresh || t - st.tSeen < 4f);
        }

        /// <summary>A stance with a verb is an aim only while its target is truly there: a cooldown keeps the target of a
        /// shot after that target has died or gone.</summary>
        private static bool TrueAim(Stance_Busy busy, Pawn pawn)
        {
            if (busy == null || busy.verb == null || !busy.focusTarg.IsValid) return false;
            Thing th = busy.focusTarg.Thing;
            if (th == pawn) return false;
            if (th != null) return Real(th, pawn, 80f);
            return busy is Stance_Warmup;      // a place: only while he still aims at it
        }

        private static bool Real(Thing x, Pawn pawn, float range)
        {
            if (x == null || x == pawn || x.Destroyed || !x.Spawned || x.Map != pawn.Map) return false;
            if (x is Pawn p && p.Dead) return false;
            return x.Position.InHorDistOf(pawn.Position, range);
        }

        private static bool IdleJob(JobDef d)
        {
            return d == JobDefOf.Wait || d == JobDefOf.Wait_Wander || d == JobDefOf.GotoWander || d == JobDefOf.Wait_MaintainPosture
                || d == JobDefOf.Wait_Combat || d == JobDefOf.LayDown || d == JobDefOf.Goto || d == JobDefOf.Wait_Downed;
        }

        private static void LampState(Pawn pawn, RM_FaceState st, float t, bool dead, bool awake, JobDef jd, RM_Reason reason, float dx)
        {
            RM_FacesSettings s = RM_FacesMod.S;
            RM_LampState ls; bool target = false;
            st.brokenLamp = false;
            RM_LampState ruled = RM_LampState.Calm; bool hasRule = false;
            List<RM_LampRuleDef> rules = RM_FaceLookup.rules;
            if (!dead && rules != null)
                for (int i = 0; i < rules.Count; i++)
                {
                    RM_LampRuleDef r = rules[i];
                    bool hit = false;
                    if (r.hediffDef != null) hit = pawn.health.hediffSet.HasHediff(r.hediffDef);
                    else if (r.needDef != null) { Need n = pawn.needs?.TryGetNeed(r.needDef); hit = n != null && n.CurLevelPercentage < r.below; }
                    if (!hit) continue;
                    if (r.state == RM_LampState.BrokenLamp) { st.brokenLamp = s.markBrokenLamp; continue; }
                    if (!hasRule) { ruled = r.state; hasRule = true; }
                }
            Stance_Busy busy = pawn.stances?.curStance as Stance_Busy;
            bool aiming = awake && reason == RM_Reason.Foe && TrueAim(busy, pawn);
            if (dead) ls = RM_LampState.Off;
            else if (hasRule && (ruled == RM_LampState.Off || ruled == RM_LampState.Wiped)) ls = ruled;
            else if (!awake)
            {
                CompCanBeDormant dorm = pawn.GetComp<CompCanBeDormant>();
                ls = (dorm != null && !dorm.Awake) ? RM_LampState.Dormant : (pawn.Downed ? RM_LampState.Off : RM_LampState.Standby);
            }
            else if (t - st.inp.tHurt < 1.2f) ls = RM_LampState.Hurt;
            else if (aiming) { ls = RM_LampState.Aiming; target = true; }
            else if (st.inp.angry) { ls = RM_LampState.Angry; target = reason == RM_Reason.Foe; }
            else if (st.inp.afraid) ls = RM_LampState.Afraid;
            else if (reason == RM_Reason.Foe) { ls = RM_LampState.Attentive; target = true; }
            else if (hasRule) ls = ruled;
            else if (st.inp.speaking) ls = RM_LampState.Talking;
            else if (jd == JobDefOf.Wait_Combat || (jd == JobDefOf.Goto || jd == JobDefOf.GotoWander || jd == JobDefOf.Wait_Wander) && pawn.Faction != null && pawn.Faction.HostileTo(Faction.OfPlayer))
                ls = RM_LampState.Searching;
            else if (reason == RM_Reason.Work || reason == RM_Reason.Food) ls = RM_LampState.Working;
            else if (st.inp.listening || reason == RM_Reason.Friend) ls = RM_LampState.Attentive;
            else ls = RM_LampState.Calm;
            float aim = 0f;
            if (reason != RM_Reason.None) { aim = dx; if (pawn.Rotation == Rot4.North) aim = -aim; }
            if (s.lampShow)
            {
                int k = (int)(t / 4f) % show.Length;
                ls = show[k]; target = ls == RM_LampState.Aiming;
                if (target)
                {
                    Vector3 m = UI.MouseMapPosition(); Vector3 me = pawn.DrawPos;
                    aim = Mathf.Clamp((m.x - me.x) / 6f, -1f, 1f);
                }
            }
            if (ls != st.lampState) { st.lampState = ls; st.tLampState = t; }
            st.lampTarget = target; st.lampAimX = aim;
        }

        private static void Lamps(Pawn pawn, RM_FaceState st, float t, RM_FacesSettings s)
        {
            RM_LampIn li = default(RM_LampIn);
            li.seed = pawn.thingIDNumber; li.state = st.lampState; li.tState = st.tLampState;
            li.hasTarget = st.lampTarget; li.aimX = st.lampAimX; li.lampCount = st.lampCount;
            li.family = st.def.family; li.language = RM_FacesMod.LanguageAt(st.def.family, pawn.Position.x);
            for (int i = 0; i < st.lampCount; i++)
            {
                li.lampIndex = i; li.brokenThis = st.brokenLamp && i == 0;
                st.lamps[i] = RM_LampMath.Pose(ref li, t);
                // the saved picture: lit as painted, or dark when the machine is off
                RM_LampPose r = default(RM_LampPose);
                bool off = st.lampState == RM_LampState.Off || st.lampState == RM_LampState.Dormant;
                r.bright = off ? 0f : 1f; r.size = 1f; r.dark = off;
                st.lampsRest[i] = r;
            }
        }
    }

    /// <summary>For checks through the bridge: what a face does and why, in one line.</summary>
    /// <summary>Looks at each pawn of the map in view about twice a second, outside all drawing, so a sleeper far
    /// off or zoomed out still gets its eyes shut in the saved picture. A Unity object: nothing of it is in a save.</summary>
    [StaticConstructorOnStartup]
    public class RM_FaceWatch : MonoBehaviour
    {
        static RM_FaceWatch()
        {
            GameObject go = new GameObject("RM_FaceWatch");
            UnityEngine.Object.DontDestroyOnLoad(go);
            go.AddComponent<RM_FaceWatch>();
            go.AddComponent<RM_PerfFirst>(); go.AddComponent<RM_PerfLast>();
            try { TwoLights(); } catch (Exception e) { Log.WarningOnce("[Living faces] the Jawa's lights keep the game's blur: " + e.Message, 77120777); }
        }

        /// <summary>The Jawa's two lights are three pixels apart at normal zoom, and the blur of the small copies of their picture ran them into one (review 007, FA7-3): a sharper copy is taken.</summary>
        private static void TwoLights()
        {
            foreach (GeneDef g in DefDatabase<GeneDef>.AllDefsListForReading)
            {
                if (g.renderNodeProperties == null) continue;
                foreach (PawnRenderNodeProperties p in g.renderNodeProperties)
                {
                    if (p?.texPath == null || !p.texPath.Contains("jawaeyes")) continue;
                    foreach (string end in new[] { "", "_south", "_east" }) { Texture2D t = ContentFinder<Texture2D>.Get(p.texPath + end, false); if (t != null) t.mipMapBias = -2f; }
                }
            }
        }

        private int at, far;

        private void Update()
        {
            if (RM_FaceDebug.perfUncapped && QualitySettings.vSyncCount != 0) { QualitySettings.vSyncCount = 0; RM_FaceDebug.perfVsResets++; }
            if (LongEventHandler.AnyEventNowOrWaiting) return;
            RM_Losses.Flush(Current.ProgramState == ProgramState.Playing);
            if (Current.ProgramState != ProgramState.Playing || !RM_FacesMod.S.enabled || !RM_FaceStates.Ready) return;
            // one a frame of all we know, wherever they are: a caravan's sleeper in the bar of colonists shuts his eyes too
            List<System.WeakReference<Pawn>> all = RM_FaceStates.known;
            RM_FaceStates.ForThisGame();
            if (all.Count > 0)
            {
                if (far >= all.Count) far = 0;
                if (all[far++].TryGetTarget(out Pawn q) && !q.Discarded && (!q.Spawned || q.Map != Find.CurrentMap) && RM_FaceStates.TryGet(q, out RM_FaceState fs)) RM_FaceBrain.Lasting(q, fs, true);
            }
            Map map = Find.CurrentMap;
            if (map == null) return;
            IReadOnlyList<Pawn> ps = map.mapPawns.AllPawnsSpawned;
            int n = ps.Count;
            if (n == 0) return;
            int todo = Mathf.Max(1, n / 30);
            for (int k = 0; k < todo; k++)
            {
                if (at >= n) at = 0;
                Pawn p = ps[at++];
                if (RM_FaceStates.TryGet(p, out RM_FaceState st)) RM_FaceBrain.Lasting(p, st, true);
            }
        }
    }

    public static class RM_FaceDebug
    {
        public static string Describe(Pawn pawn)
        {
            if (pawn == null) return "no pawn";
            if (!RM_FaceStates.TryGet(pawn, out RM_FaceState st)) return pawn.LabelShort + ": no face record (drawn as painted)";
            RM_FacePose p = st.pose;
            StringBuilder sb = new StringBuilder();
            sb.Append(pawn.LabelShort).Append(": record=").Append(st.def.defName).Append(" style=").Append(st.style)
              .Append(" frame=").Append(st.frame).Append('/').Append(RealTime.frameCount).Append(" t=").Append(RM_Clock.now.ToString("F2"))
              .Append(st.broken ? " BROKEN" : "")
              .Append(" geneEyesHidden=").Append(st.hideGeneEyes ? 1 : 0).Append('/').Append(RM_GeneEyes.nodes).Append(" reason=").Append(st.inp.reason).Append(" why='").Append(st.why).Append(st.why == "" ? "" : " " + (st.whyThing != null ? st.whyThing.LabelShort : st.whyCell.ToString())).Append('\'')
              .Append(" dir=(").Append(st.inp.dirX.ToString("F2")).Append(',').Append(st.inp.dirZ.ToString("F2")).Append(')')
              .Append(" speaking=").Append(st.inp.speaking).Append(" listening=").Append(st.inp.listening)
              .Append(" asleep=").Append(st.inp.asleep).Append(" dead=").Append(st.inp.dead).Append(" unconscious=").Append(st.inp.unconscious)
              .Append(" angry=").Append(st.inp.angry).Append(" afraid=").Append(st.inp.afraid)
              .Append(" pain=").Append(st.inp.pain.ToString("F2")).Append(" tired=").Append(st.inp.tired.ToString("F2"))
              .Append(" lost=").Append(st.inp.lostLeft ? "L" : "").Append(st.inp.lostRight ? "R" : "").Append(" loss=").Append(((RM_LossKey)st.loss).ToString().Replace(", ", "+"))
              .Append(" bruise=").Append(st.bruise).Append(" scar=").Append(st.scar).Append(" lying=").Append(st.lying)
              .Append(" | head=").Append(p.headAngle.ToString("F1")).Append(" d=(").Append(p.headDx.ToString("F3")).Append(',').Append(p.headDz.ToString("F3")).Append(')')
              .Append(" shut=").Append(p.shutL ? "L" : "").Append(p.shutR ? "R" : "")
              .Append(" look=(").Append(p.lookLx.ToString("F2")).Append(',').Append(p.lookLz.ToString("F2")).Append(")/(").Append(p.lookRx.ToString("F2")).Append(',').Append(p.lookRz.ToString("F2")).Append(')')
              .Append(" mouth=").Append(p.mouthOpen.ToString("F2")).Append(" maw=").Append(p.maw).Append(" brow=").Append(p.brow);
            // What paints the eyes and the hat, and in which colour (a wrong colour is then traced to its owner).
            if (pawn.genes != null)
                foreach (Gene g in pawn.genes.GenesListForReading)
                    if (g.Active && g.def.renderNodeProperties != null)
                        foreach (PawnRenderNodeProperties rp in g.def.renderNodeProperties)
                            if (rp is PawnRenderNodeProperties_Eye)
                            { sb.Append(" eyeGene=").Append(g.def.defName).Append(':').Append(rp.color.HasValue ? ColorUtility.ToHtmlStringRGB(rp.color.Value) : "none"); break; }
            if (pawn.apparel != null)
                foreach (Apparel a in pawn.apparel.WornApparel)
                    if (a.def.apparel.LastLayer == ApparelLayerDefOf.Overhead || a.def.apparel.LastLayer == ApparelLayerDefOf.EyeCover)
                        sb.Append(" hat=").Append(a.def.defName).Append(':').Append(ColorUtility.ToHtmlStringRGB(a.DrawColor));
            if (st.def.machine)
            {
                sb.Append(" | lamp=").Append(st.lampState).Append(" target=").Append(st.lampTarget).Append(" aim=").Append(st.lampAimX.ToString("F2"));
                for (int i = 0; i < st.lampCount; i++)
                    sb.Append(" [").Append(i).Append(": bright=").Append(st.lamps[i].bright.ToString("F2")).Append(" size=").Append(st.lamps[i].size.ToString("F2"))
                      .Append(" slide=").Append(st.lamps[i].slide.ToString("F2")).Append(st.lamps[i].dark ? " dark" : "").Append(']');
            }
            return sb.ToString();
        }

        /// <summary>Place a part while the game runs (to fit a lamp on a picture we cannot open offline). Values are
        /// canvas parts; a negative value keeps the old one. Returns the XML lines to copy into the record.</summary>
        public static string Nudge(string defName, int partIndex, int view, float x, float y, float w, float h)
        {
            RM_FaceDef d = DefDatabase<RM_FaceDef>.GetNamedSilentFail(defName);
            if (d == null || d.parts == null || partIndex < 0 || partIndex >= d.parts.Count) return "no such record or part";
            RM_FacePart p = d.parts[partIndex];
            Vector2 pos = p.Pos(view), size = p.Size(view);
            if (x >= 0f) pos.x = x; if (y >= 0f) pos.y = y; if (w >= 0f) size.x = w; if (h >= 0f) size.y = h;
            if (view == 0) { p.southPos = pos; p.southSize = size; } else if (view == 1) { p.eastPos = pos; p.eastSize = size; } else { p.northPos = pos; p.northSize = size; }
            string v = RM_FaceAssets.Views[view];
            return "<" + v + "Pos>(" + pos.x.ToString("F4") + ", " + pos.y.ToString("F4") + ")</" + v + "Pos><" + v + "Size>(" + size.x.ToString("F4") + ", " + size.y.ToString("F4") + ")</" + v + "Size>";
        }

        private static Pawn ByName(string who)
        {
            if (who.NullOrEmpty() || Current.Game == null) return null;
            if (who == "start") return Find.GameInitData?.startingAndOptionalPawns?.FirstOrDefault();      // the page where the first people are chosen
            // The map in view first, then every other: a letter or a naming window can change the map in view (sitting 2c).
            Map cur = Find.CurrentMap; List<Map> maps = Find.Maps;
            for (int m = -1; m < maps.Count; m++)
            {
                Map map = m < 0 ? cur : maps[m];
                if (map == null || (m >= 0 && map == cur)) continue;
                IReadOnlyList<Pawn> ps = map.mapPawns.AllPawnsSpawned;
                for (int i = 0; i < ps.Count; i++)
                    if (ps[i].ThingID == who || ps[i].LabelShort == who || ps[i].thingIDNumber.ToString() == who) return ps[i];
            }
            return null;
        }

        /// <summary>Staging: a clear, roofless, floored strip from (x-2, z-2), w by 5 cells; the pawns named in who (comma
        /// list) stand on it two cells apart from x, at z. keepHats: comma list of those that keep what they wear on the head.</summary>
        private static readonly HashSet<int> staged = new HashSet<int>();
        private static readonly Dictionary<int, IntVec3> stagedCell = new Dictionary<int, IntVec3>();
        private static Map stageMap;
        private static readonly HashSet<int> undraftedOnPurpose = new HashSet<int>();
        public static string Stage(string who, int x, int z, string keepHats)
        {
            Map map = Find.CurrentMap; if (map == null) return "no map";
            string[] names = who.Split(',');
            // The game asks for a name of the faction and of the colony after some days, in a window that forces the pause and
            // shows the home map (sitting 2b: the stage was lost at day 5). Named now, it never asks.
            try
            {
                if (!Faction.OfPlayer.HasName) Faction.OfPlayer.Name = "Sitters";
                foreach (RimWorld.Planet.Settlement st in Find.WorldObjects.Settlements) if (st.Faction == Faction.OfPlayer) { if (!st.HasName) st.Name = "Stage " + st.ID; st.namedByPlayer = true; }
            }
            catch (Exception e) { Log.Warning("[Living faces] stage: naming failed: " + e.Message); }
            HashSet<string> keep = new HashSet<string>((keepHats ?? "").Split(','));
            TerrainDef floor = DefDatabase<TerrainDef>.GetNamedSilentFail(floorDef);
            CellRect r = CellRect.FromLimits(x - 2, z - 2, x + 2 * names.Length, z + 2).ClipInsideMap(map);
            foreach (IntVec3 c in r)
            {
                List<Thing> ts = c.GetThingList(map);
                for (int i = ts.Count - 1; i >= 0; i--) if (!(ts[i] is Pawn) && ts[i].def.destroyable) ts[i].Destroy(DestroyMode.Vanish);
                map.roofGrid.SetRoof(c, null);
                if (floor != null) map.terrainGrid.SetTerrain(c, floor);
                if (c.Fogged(map)) map.fogGrid.Unfog(c);
            }
            StringBuilder sb = new StringBuilder();
            for (int k = 0; k < names.Length; k++)
            {
                Pawn p = ByName(names[k]); if (p == null) { sb.Append(names[k]).Append(": none; "); continue; }
                int off = 0;
                if (!keep.Contains(names[k]) && p.apparel != null)
                {
                    List<Apparel> worn = p.apparel.WornApparel;
                    for (int i = worn.Count - 1; i >= 0; i--)
                    {
                        List<BodyPartGroupDef> g = worn[i].def.apparel.bodyPartGroups;
                        if (g.Contains(BodyPartGroupDefOf.FullHead) || g.Contains(BodyPartGroupDefOf.UpperHead) || g.Contains(BodyPartGroupDefOf.Eyes))
                        { Apparel a = worn[i]; p.apparel.Remove(a); a.Destroy(DestroyMode.Vanish); off++; }
                    }
                }
                IntVec3 to = new IntVec3(x + 2 * k, 0, z);
                p.pather?.StopDead(); p.Position = to; p.Notify_Teleported(true, false);
                staged.Add(p.thingIDNumber); stagedCell[p.thingIDNumber] = to; stageMap = map;
                // A droid race that inherits Human is born with hair and a beard that cover its lamp: off, for the stage.
                if (p.story != null && RM_FaceStates.TryGet(p, out RM_FaceState fs) && fs.def.machine)
                { p.story.hairDef = HairDefOf.Bald; if (p.style != null) p.style.beardDef = BeardDefOf.NoBeard; sb.Append("(hair off) "); }
                if (p.jobs != null && (p.drafter == null || p.RaceProps.IsMechanoid)) p.jobs.StartJob(JobMaker.MakeJob(JobDefOf.Wait, 60000), JobCondition.InterruptForced);
                p.Drawer.renderer.SetAllGraphicsDirty();
                sb.Append(p.LabelShort).Append(" at ").Append(to.x).Append(',').Append(to.z).Append(" hats off ").Append(off).Append("; ");
            }
            // The colonists the game began with came along to the stage map: they walk through the row and stand over a
            // head (sitting 2c: one covered the droid in every film). Off the map with them.
            int gone = 0;
            foreach (Pawn o in map.mapPawns.AllPawnsSpawned.ToList())
                if (o.Faction == Faction.OfPlayer && o.RaceProps.Humanlike && !staged.Contains(o.thingIDNumber)) { o.Destroy(DestroyMode.Vanish); gone++; }
            sb.Append("bystanders removed ").Append(gone);
            return sb.ToString();
        }

        /// <summary>Staging: noon on the current map, all needs of the map's pawns full, the camera on a cell.</summary>
        /// <summary>The view back on the stage map, nothing else changed (before a picture).</summary>
        public static string Back(string unused)
        {
            if (stageMap == null || !Find.Maps.Contains(stageMap)) return "no stage map";
            if (Find.CurrentMap == stageMap) return "in view";
            Current.Game.CurrentMap = stageMap; return "PUT BACK: another map was in view";
        }
        public static string Noon(int x, int z, float size)
        {
            if (stageMap != null && Find.Maps.Contains(stageMap) && Find.CurrentMap != stageMap) Current.Game.CurrentMap = stageMap;
            Map map = Find.CurrentMap; if (map == null) return "no map";
            int h = GenLocalDate.HourOfDay(map);
            int back = 0;
            // Full daylight is good enough: every jump to 12 from 13 cost a day, and the days bring the naming window,
            // letters and hunger (sitting 2c reached day 8 in an hour).
            int d = h >= 9 && h <= 15 ? 0 : ((12 - h + 24) % 24) * 2500;
            if (d > 0) Find.TickManager.DebugSetTicksGame(Find.TickManager.TicksGame + d);
            // A jump of the clock makes the game's AutoUndrafter (10000 idle ticks) release every drafted pawn, and the
            // stage walks away (sittings 1 and 2). Draft them anew: that restarts its count. Who cannot be drafted waits.
            int woke = 0;
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned.ToList())
            {
                // who fell asleep on the stage while the clock ran (sitting 2d: at 1x an hour is 42 s, the row slept through
                // every talk film): wake, rested, before the put-back and the draft below
                if (staged.Contains(p.thingIDNumber) && !p.Dead && !p.Downed && !p.Awake() && !undraftedOnPurpose.Contains(p.thingIDNumber))
                {
                    if (p.needs?.rest != null) p.needs.rest.CurLevelPercentage = 1f;
                    p.jobs?.EndCurrentJob(JobCondition.InterruptForced);
                    if (p.drafter != null && p.drafter.ShowDraftGizmo) p.drafter.Drafted = true;
                    woke++;
                }
                // who walked off the stage while the clock ran (undrafted by the game, sitting 2b: the Gungan's close film showed bare floor)
                if (stagedCell.TryGetValue(p.thingIDNumber, out IntVec3 home) && p.Position != home && !p.Downed && p.Awake() && !p.InBed() && !(p.stances?.curStance is Stance_Busy))
                {
                    p.pather?.StopDead(); p.Position = home; p.Notify_Teleported(true, false); back++;
                    if (p.drafter != null && p.drafter.ShowDraftGizmo && !p.drafter.Drafted && !undraftedOnPurpose.Contains(p.thingIDNumber)) p.drafter.Drafted = true;
                }
                if (p.drafter != null && p.drafter.Drafted) { p.drafter.Drafted = false; p.drafter.Drafted = true; }
                else if (staged.Contains(p.thingIDNumber) && p.jobs != null && !p.Downed && p.Awake() && (p.drafter == null || !p.drafter.ShowDraftGizmo || p.RaceProps.IsMechanoid))
                    p.jobs.StartJob(JobMaker.MakeJob(JobDefOf.Wait, 60000), JobCondition.InterruptForced);
            }
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
                if (p.needs != null) foreach (Need n in p.needs.AllNeeds) { try { if (!(n is Need_Rest) || p.Awake()) n.CurLevelPercentage = 1f; } catch (Exception) { } }
            Find.CameraDriver.SetRootPosAndSize(new Vector3(x + 0.5f, 0f, z + 0.5f), size);
            return "hour " + GenLocalDate.HourOfDay(map) + " (was " + h + "), put back " + back + ", woke " + woke + ", sky glow " + map.skyManager.CurSkyGlow.ToString("0.00");
        }

        /// <summary>Staging: give a pawn one of the head types by def name and draw it anew.</summary>
        /// <summary>Staging for the walk: body = Thin | Fat | Hulk | Male | Female (a BodyTypeDef name).</summary>
        public static string SetBody(string who, string bodyType)
        {
            Pawn p = ByName(who);
            BodyTypeDef b = DefDatabase<BodyTypeDef>.GetNamedSilentFail(bodyType);
            if (p == null || p.story == null || b == null) return "no such pawn, story or body type";
            p.story.bodyType = b;
            p.Drawer.renderer.SetAllGraphicsDirty();
            return p.LabelShort + " body " + b.defName;
        }

        /// <summary>Staging: the first tattoo of the game that has a picture, on face and body (question 11: none shows on a painted person).</summary>
        /// <summary>For a check: gives a pawn a build ("-": only reads), and says which one it shows and which it may have.</summary>
        public static string Build(string who, string build)
        {
            Pawn p = ByName(who); if (p?.story?.bodyType == null) return "no such pawn";
            string set = build == "-" ? "" : RM_Looks.SetBuild(p, build) ? "set " : "refused ", own = RM_Looks.Plain(p);
            return who + " " + set + p.story.bodyType.defName + " shows " + (own == null ? "none" : RM_Looks.BuildOf(p, own) ?? "plain") + " may " + string.Join("+", RM_Looks.Builds(p)) + " draws " + (RM_PawnRenderNode_Body.Own(p, RM_FaceLookup.ByGene(p) ?? RM_FaceLookup.ByHead(p)) ?? "none") + " hair " + RM_Looks.HairOf(p) + " drawn " + HairDrawn(p);
        }

        /// <summary>The body hair that hangs in the pawn's render tree now, not what it should be.</summary>
        private static string HairDrawn(Pawn p)
        {
            PawnRenderTree tree = p.Drawer?.renderer?.renderTree; if (tree == null || !tree.Resolved || !tree.TryGetNodeByTag(PawnRenderNodeTagDefOf.Body, out PawnRenderNode body) || body == null) return "unknown";
            if (body.children != null) foreach (PawnRenderNode n in body.children) if (n is RM_PawnRenderNode_BodyHair) return n.PrimaryGraphic?.path ?? "null";
            return "none";
        }

        /// <summary>For a check of the young: reads the body a pawn is drawn with ("-"), or first lays it to sleep on the ground, in a bed, kills it, puts it in a growth vat, or sets its age ("age:17.9999": the birthday then comes by itself).</summary>
        private static readonly Dictionary<string, Pawn> kids = new Dictionary<string, Pawn>();      // the dead and those in a vat are not among the map's pawns
        public static string Kid(string who, string what)
        {
            Pawn p = ByName(who); if (p == null && !kids.TryGetValue(who, out p)) return "no such pawn"; kids[who] = p; Map map = p.MapHeld; IntVec3 at = p.PositionHeld; string did = "";
            if (what.StartsWith("age:")) p.ageTracker.DebugSetAge((long)(double.Parse(what.Substring(4), System.Globalization.CultureInfo.InvariantCulture) * 3600000.0));
            else if (what == "sleep" || what == "bed")
            {
                LocalTargetInfo t = at; staged.Remove(p.thingIDNumber); stagedCell.Remove(p.thingIDNumber); if (p.drafter != null) p.drafter.Drafted = false; p.debugRotLocked = false; if (p.needs?.rest != null) p.needs.rest.CurLevel = 0.05f;
                if (what == "bed") { Thing b = ThingMaker.MakeThing(ThingDefOf.Bed, ThingDefOf.WoodLog); b.SetFaction(Faction.OfPlayer); GenSpawn.Spawn(b, at, map, Rot4.South); t = b; if (p.Downed) { ((Building_Bed)b).Medical = true; p.jobs.Notify_TuckedIntoBed((Building_Bed)b); } }
                if (!p.Downed || what != "bed") {
                Job j = JobMaker.MakeJob(JobDefOf.LayDown, t); j.forceSleep = true; p.jobs.StartJob(j, JobCondition.InterruptForced); }
            }
            else if (what == "kill") { p.debugRotLocked = false; p.Kill(null); }
            else if (what == "shambler") MutantUtility.SetPawnAsMutantInstantly(p, MutantDefOf.Shambler);
            else if (what == "random") { new RM_Dialog_FaceParts(p).Randomize(); did = "hair=" + (p.TryGetComp<RM_FacePicks>()?.picks != null && p.TryGetComp<RM_FacePicks>().picks.TryGetValue(RM_Looks.HairKey, out RM_Pick hp) ? hp.option : "-") + " "; }
            else if (what == "vat")
            {
                p.debugRotLocked = false; if (p.drafter != null) p.drafter.Drafted = false;
                Building_GrowthVat v = (Building_GrowthVat)ThingMaker.MakeThing(ThingDefOf.GrowthVat); v.SetFaction(Faction.OfPlayer); GenSpawn.Spawn(v, at, map, Rot4.South);
                v.GetComp<CompPowerTrader>().PowerOn = true; HarmonyLib.AccessTools.Field(typeof(Building_Enterable), "selectedPawn").SetValue(v, p);
                did = "accept=" + v.CanAcceptPawn(p).Accepted + " "; v.TryAcceptPawn(p); did += "in=" + v.innerContainer.Contains(p) + " ";
            }
            PawnRenderTree tree = p.Drawer.renderer.renderTree; string path = "none";
            if (tree != null && tree.Resolved && tree.TryGetNodeByTag(PawnRenderNodeTagDefOf.Body, out PawnRenderNode n) && n != null) path = n.PrimaryGraphic?.path ?? "null";
            return who + " " + did + "age=" + p.ageTracker.AgeBiologicalYearsFloat.ToString("F4", System.Globalization.CultureInfo.InvariantCulture) + " stage=" + p.DevelopmentalStage + " shape=" + p.story?.bodyType?.defName + " young=" + RM_Looks.Young(p) + " builds=" + RM_Looks.Builds(p).Count + " window=" + RM_Dialog_FaceParts.Can(p) + " dead=" + p.Dead + " job=" + p.CurJobDef?.defName + " drawn=" + path;
        }

        public static string SetTattoo(string who)
        {
            Pawn p = ByName(who);
            if (p?.style == null) return "no such pawn or style";
            TattooDef f = DefDatabase<TattooDef>.AllDefsListForReading.Find(t => t.tattooType == TattooType.Face && !t.noGraphic), b = DefDatabase<TattooDef>.AllDefsListForReading.Find(t => t.tattooType == TattooType.Body && !t.noGraphic);
            if (f != null) p.style.FaceTattoo = f;
            if (b != null) p.style.BodyTattoo = b;
            p.Drawer.renderer.SetAllGraphicsDirty();
            return p.LabelShort + " tattoos " + f + " " + b;
        }

        /// <summary>Staging for the walk: a HairDef by name, and a beard if one is named ("-" keeps it).</summary>
        /// <summary>For a check: which hairs of the game were lifted off a painted eye.</summary>
        /// <summary>For a check: which wounds of his the game would draw over him, after every patch.</summary>
        public static string Wounds(string who)
        {
            Pawn p = ByName(who); if (p?.health == null) return "no such pawn"; var sb = new StringBuilder(p.LabelShort + ": ");
            foreach (Hediff h in p.health.hediffSet.hediffs) if (h is Hediff_Injury || h is Hediff_MissingPart) sb.Append(h.def.defName).Append('@').Append(h.Part?.def.defName).Append('=').Append(p.RaceProps.FleshType.ChooseWoundOverlay(h) == null ? "none" : "drawn").Append(' ');
            return sb.ToString();
        }
        public static string Fringe(string unused) { return RM_FringeSubWorker.Told(); }
        public static string SetHair(string who, string hair, string beard)
        {
            Pawn p = ByName(who);
            string[] hc = hair.Split(';');      // name;r;g;b
            HairDef h = DefDatabase<HairDef>.GetNamedSilentFail(hc[0]);
            if (p == null || p.story == null || h == null) return "no such pawn, story or hair";
            if (hc.Length == 4) p.story.HairColor = new Color(float.Parse(hc[1]), float.Parse(hc[2]), float.Parse(hc[3]));
            p.story.hairDef = h;
            BeardDef bd = beard == "-" || p.style == null ? null : DefDatabase<BeardDef>.GetNamedSilentFail(beard);
            if (bd != null) p.style.beardDef = bd;
            p.Drawer.renderer.SetAllGraphicsDirty();
            return p.LabelShort + " hair " + h.defName + (bd != null ? " beard " + bd.defName : "");
        }

        /// <summary>Write the settings to disk as the options window does on closing (a walk save needs its show switches kept).</summary>
        public static string SaveSettings(string unused)
        {
            LoadedModManager.GetMod<RM_FacesMod>().WriteSettings();
            return "settings written";
        }

        /// <summary>Staging for a film: each pawn of `whom` becomes the double of `who` (head, hair, beard, body, colours, no
        /// clothes of his own) and wears the solution 0, 1, 2 by its place in the list, in step with the others.</summary>
        public static string Twin(string who, string whom)
        {
            Pawn a = ByName(who); if (a == null || a.story == null) return "no such pawn";
            if (!a.story.skinColorOverride.HasValue) a.story.skinColorOverride = a.story.SkinColor;   // the alien frame keeps the colour a pawn was born with; an override it respects
            string[] ids = whom.Split(','); int n = 0;
            for (int k = 0; k < ids.Length; k++)
            {
                Pawn b = ByName(ids[k]); if (b == null || b.story == null) continue;
                if (b != a)
                {
                    b.gender = a.gender; b.story.headType = a.story.headType; b.story.bodyType = a.story.bodyType; b.story.hairDef = a.story.hairDef;
                    b.story.HairColor = a.story.HairColor; b.story.skinColorOverride = a.story.skinColorOverride; b.story.SkinColorBase = a.story.SkinColorBase;
                    if (a.style != null && b.style != null) { b.style.beardDef = a.style.beardDef; b.style.FaceTattoo = a.style.FaceTattoo; b.style.BodyTattoo = a.style.BodyTattoo; }
                }
                RM_FacePicks fp = b.TryGetComp<RM_FacePicks>(); if (fp != null) { fp.seed = a.thingIDNumber; fp.style = k % 3; }
                b.Drawer.renderer.SetAllGraphicsDirty();
                b.Drawer.renderer.EnsureGraphicsInitialized();
                if (!RM_FaceStates.TryGet(b, out RM_FaceState st)) continue;
                st.showStyle = k % 3; st.showSeed = a.thingIDNumber; n++;
            }
            return "twins " + n + " of " + ids.Length;
        }

        /// <summary>Staging for a walk: each pawn of `whom` gets the skin, fur, hair colour, choices of face and shirt colour of `who`, for good: a hurt one stands under his unhurt self and nothing else differs (review 012, FA7-4).</summary>
        public static string Same(string who, string whom)
        {
            Pawn a = ByName(who); if (a?.story == null) return "no such pawn";
            if (!a.story.skinColorOverride.HasValue) a.story.skinColorOverride = a.story.SkinColor;
            RM_FacePicks own = a.TryGetComp<RM_FacePicks>(); if (own != null) own.seed = a.thingIDNumber;
            Color cloth = new Color(0.62f, 0.72f, 0.80f); int n = 0; var all = new List<Pawn> { a }; foreach (string i in whom.Split(',')) { Pawn b = ByName(i); if (b?.story != null) all.Add(b); }
            foreach (Pawn b in all)
            {
                b.story.skinColorOverride = a.story.skinColorOverride; b.story.SkinColorBase = a.story.SkinColorBase; b.story.HairColor = a.story.HairColor;
                RM_FacePicks fp = b.TryGetComp<RM_FacePicks>(); if (fp != null) fp.seed = a.thingIDNumber;
                if (b.apparel != null) foreach (Apparel w in b.apparel.WornApparel) w.SetColor(cloth, false);
                b.Drawer.renderer.SetAllGraphicsDirty(); n++;
            }
            return "same " + n;
        }

        /// <summary>Staging for a film, all in one call: one person of `kind`, three times facing south from x,z on (2 cells apart) and three
        /// times facing east behind them: Realism, Big features, Whole face. "-" keeps what the game made. Tells the ids.</summary>
        public static string Cast(string kind, string sex, string head, string hair, string body, int x, int z)
        {
            Map map = Find.CurrentMap; PawnKindDef k = DefDatabase<PawnKindDef>.GetNamedSilentFail(kind);
            if (map == null || k == null) return "no map or kind";
            TerrainDef floor = DefDatabase<TerrainDef>.GetNamedSilentFail(floorDef);
            foreach (IntVec3 c in CellRect.FromLimits(x - 2, z - 2, x + 6, z + 4).ClipInsideMap(map))
            {
                List<Thing> ts = c.GetThingList(map);
                for (int i = ts.Count - 1; i >= 0; i--) if (ts[i].def.destroyable && !(ts[i] is Pawn q && staged.Contains(q.thingIDNumber))) ts[i].Destroy(DestroyMode.Vanish);
                map.roofGrid.SetRoof(c, null); if (floor != null) map.terrainGrid.SetTerrain(c, floor);
            }
            var ids = new List<string>(); Pawn first = null;
            for (int n = 0; n < 6; n++)
            {
                var rq = new PawnGenerationRequest(k, Faction.OfPlayer, forceGenerateNewPawn: true, canGeneratePawnRelations: false, fixedGender: sex == "Male" ? Gender.Male : (sex == "Female" ? Gender.Female : (Gender?)first?.gender), forceNoGear: true, developmentalStages: DevelopmentalStage.Adult, fixedBiologicalAge: 30f, fixedChronologicalAge: 30f);
                Pawn p = PawnGenerator.GeneratePawn(rq);
                IntVec3 to = new IntVec3(x + 2 * (n % 3), 0, n < 3 ? z : z + 2);
                GenSpawn.Spawn(p, to, map); staged.Add(p.thingIDNumber); stagedCell[p.thingIDNumber] = to; stageMap = map;
                p.apparel?.DestroyAll(); p.equipment?.DestroyAllEquipment();
                for (int i = p.health.hediffSet.hediffs.Count - 1; i >= 0; i--) if (!(p.health.hediffSet.hediffs[i] is Hediff_AddedPart)) p.health.RemoveHediff(p.health.hediffSet.hediffs[i]);
                if (p.story?.traits != null) foreach (Trait tr in p.story.traits.allTraits.ToList()) if (tr.sourceGene == null) p.story.traits.RemoveTrait(tr);   // other mods' size traits
                if (first == null)
                {
                    first = p;
                    HeadTypeDef hd = DefDatabase<HeadTypeDef>.GetNamedSilentFail(head); if (hd != null) p.story.headType = hd;
                    HairDef hr = DefDatabase<HairDef>.GetNamedSilentFail(hair); if (hr != null) { p.story.hairDef = hr; if (p.style != null) p.style.beardDef = BeardDefOf.NoBeard; }
                    BodyTypeDef bt = DefDatabase<BodyTypeDef>.GetNamedSilentFail(body); if (bt != null) p.story.bodyType = bt;
                }
                RM_FacePicks fp = p.TryGetComp<RM_FacePicks>(); if (fp != null) { fp.seed = first.thingIDNumber; fp.style = n % 3; }
                if (p != first && p.genes != null && first.genes != null)
                {   // the same blood: eye colour, skin and size come from genes
                    foreach (Gene g in p.genes.GenesListForReading.ToList()) p.genes.RemoveGene(g);
                    foreach (Gene g in first.genes.Endogenes) p.genes.AddGene(g.def, false);
                    foreach (Gene g in first.genes.Xenogenes) p.genes.AddGene(g.def, true);
                }
                p.Rotation = n < 3 ? Rot4.South : Rot4.East; p.debugRotLocked = true;
                if (p.drafter != null) p.drafter.Drafted = true;
                ids.Add(p.ThingID);
            }
            string t = Twin(first.ThingID, string.Join(",", ids));
            return "ids=" + string.Join(",", ids) + " " + t + " " + first.story.headType.defName + " " + first.gender + " | " + RM_Looks.Describe(first);
        }

        /// <summary>Staging for a film: one person in Realism, three times (south, east, north; 2 cells apart). "-" keeps what the game made;
        /// skin "r;g;b" 0..1; wear: thing defs split by ";".</summary>
        public static string Three(string kind, string sex, string head, string hair, string beard, string body, string skin, string wear, int x, int z)
        {
            if (!Faction.OfPlayer.HasName) Faction.OfPlayer.Name = "Film stage";       // on day 4 the game asks for a name with a window over the film
            foreach (RimWorld.Planet.Settlement b in Find.WorldObjects.Settlements) if (b.Faction == Faction.OfPlayer) b.namedByPlayer = true;
            string s = Cast(kind, sex, head, hair.Split(';')[0], body, x, z); if (!s.StartsWith("ids=")) return s;
            string[] ids = s.Substring(4).Split(' ')[0].Split(','); var keep = new List<string>(); var sb = new StringBuilder();
            for (int n = 0; n < ids.Length; n++)
            {
                Pawn p = ByName(ids[n]); if (p == null) continue;
                if (n >= 3) { staged.Remove(p.thingIDNumber); stagedCell.Remove(p.thingIDNumber); p.Destroy(DestroyMode.Vanish); continue; }
                RM_FacePicks fp = p.TryGetComp<RM_FacePicks>(); if (fp != null) fp.style = 0;
                if (hair != "-") SetHair(ids[n], hair, beard);
                if (p.style != null) { p.style.FaceTattoo = TattooDefOf.NoTattoo_Face; p.style.BodyTattoo = TattooDefOf.NoTattoo_Body; }      // a random tattoo spoilt two films
                if (skin != "-") { string[] c = skin.Split(';'); Skin(ids[n], float.Parse(c[0]), float.Parse(c[1]), float.Parse(c[2])); }
                if (wear != "-") foreach (string w in wear.Split(';')) { string r = Wear(ids[n], w); if (n == 0) sb.Append(r).Append("; "); }
                if (n == 0 && p.apparel != null && p.kindDef.apparelColor != Color.white) foreach (Apparel a in p.apparel.WornApparel) if (a.TryGetComp<CompColorable>() != null) a.SetColor(p.kindDef.apparelColor, false);      // the dye its kind wears in play
                if (n > 0 && p.apparel != null) foreach (Apparel a in p.apparel.WornApparel)
                {   // the same dye on all three
                    Apparel f = ByName(ids[0]).apparel.WornApparel.Find(q => q.def == a.def); if (f != null && a.TryGetComp<CompColorable>() != null) a.SetColor(f.DrawColor, false);
                }
                if (p.interactions != null) HarmonyLib.Traverse.Create(p.interactions).Field("lastInteractionTime").SetValue(Find.TickManager.TicksGame + 600000);      // no small talk: its bubble stood in a film
                Pawn lead = ByName(ids[0]); BodyTypeDef want = lead?.story?.bodyType;
                if (want != null && p.genes != null)
                {   // a people with two body genes (Ewok, Wookiee) rolls again at every change of a gene: front and side stood there in two builds. Only the gene of the first one's build stays.
                    foreach (Gene g in p.genes.GenesListForReading.ToList()) if (g.def.bodyType.HasValue && g.def.bodyType.Value.ToBodyType(p) != want) p.genes.RemoveGene(g);
                    p.story.bodyType = want; lead.story.bodyType = want;
                }
                RM_Looks.Refresh(p); Turn(ids[n], n == 0 ? 2 : n == 1 ? 1 : 0); keep.Add(ids[n]);
            }
            return "ids=" + string.Join(",", keep) + " " + sb + s.Substring(s.IndexOf(' '));
        }

        /// <summary>The skin that a pawn shows under a head of ours.</summary>
        private static Color Shown(Pawn p) { RM_FaceDef d = RM_FaceLookup.ByGene(p) ?? RM_FaceLookup.ByHead(p); return d == null ? p.story.SkinColor : RM_Looks.Skin(p.story.SkinColor, p, d); }

        /// <summary>Staging: `n` persons of one kind in a row, bare, facing south, each himself.</summary>
        public static string Row(string kind, int n, int x, int z, string clothes)
        {
            Map map = Find.CurrentMap; PawnKindDef k = DefDatabase<PawnKindDef>.GetNamedSilentFail(kind);
            if (map == null || k == null) return "no map or kind";
            TerrainDef floor = DefDatabase<TerrainDef>.GetNamedSilentFail(floorDef); var sb = new StringBuilder();
            var row = new List<Pawn>();
            for (int i = 0; i < n; i++)
            {
                IntVec3 to = new IntVec3(x + 2 * i, 0, z);      // a cell between two: the names ran into one line (review 012, FA12-6)
                foreach (IntVec3 c in CellRect.CenteredOn(to, 1).ClipInsideMap(map))
                {
                    List<Thing> ts = c.GetThingList(map); for (int j = ts.Count - 1; j >= 0; j--) if (ts[j].def.destroyable && !(ts[j] is Pawn)) ts[j].Destroy(DestroyMode.Vanish);
                    map.roofGrid.SetRoof(c, null); if (floor != null) map.terrainGrid.SetTerrain(c, floor);
                }
                // `apart`: of nine strangers the one least like those who stand there already, and a dye of his own for his shirt: a row to count persons in (review 015, FA9-1)
                Pawn p = null; float far = -1f;
                for (int r = 0; r < (clothes == "apart" ? 9 : 1); r++)
                {
                    Pawn q = PawnGenerator.GeneratePawn(new PawnGenerationRequest(k, Faction.OfPlayer, forceGenerateNewPawn: true, canGeneratePawnRelations: false, forceNoGear: clothes == "bare", developmentalStages: DevelopmentalStage.Adult));
                    float d = 9f; Color c = Shown(q); if (clothes == "apart" && RM_Looks.Young(q)) d = 0f;
                    foreach (Pawn o in row) { Color e = Shown(o); d = Mathf.Min(d, new Vector3(c.r - e.r, c.g - e.g, c.b - e.b).magnitude + (o.story.bodyType != q.story.bodyType ? 0.08f : 0f)); }
                    if (d <= far) { Find.WorldPawns.PassToWorld(q, RimWorld.Planet.PawnDiscardDecideMode.Discard); continue; }
                    if (p != null) Find.WorldPawns.PassToWorld(p, RimWorld.Planet.PawnDiscardDecideMode.Discard);
                    p = q; far = d;
                }
                row.Add(p);
                if (clothes == "apart" && p.apparel != null) foreach (Apparel w in p.apparel.WornApparel) if (w.def.apparel.bodyPartGroups.Contains(BodyPartGroupDefOf.Torso)) w.SetColor(Color.HSVToRGB(i * 0.3f % 1f, i % 3 == 2 ? 0.15f : 0.45f, i % 2 == 0 ? 0.8f : 0.5f), false);
                GenSpawn.Spawn(p, to, map); staged.Add(p.thingIDNumber); stagedCell[p.thingIDNumber] = to; stageMap = map;
                if (clothes == "bare") p.apparel?.DestroyAll();
                else if (p.apparel != null) foreach (Apparel w in p.apparel.WornApparel.ToList()) if (w.def.apparel.bodyPartGroups.Any(g => g == BodyPartGroupDefOf.FullHead || g == BodyPartGroupDefOf.UpperHead || g == BodyPartGroupDefOf.Eyes || g.defName == "Teeth")) w.Destroy(DestroyMode.Vanish);   // the row is about faces
                p.Rotation = Rot4.South; p.debugRotLocked = true; if (p.drafter != null) p.drafter.Drafted = true;
                sb.Append(p.ThingID).Append(' ').Append(p.gender).Append(" beard=").Append(p.style?.beardDef?.defName ?? "none").Append(' ').Append(RM_Looks.Describe(p)).Append('\n');
            }
            return sb.ToString();
        }

        /// <summary>Which pictures of ours are damaged on the graphics card: each is drawn at its own size, a half and a quarter, the alpha of 8 x 8 fields compared. `like`: only paths with this text, and then every one is told with its fields (rows from the bottom).</summary>
        public static string Pictures(string like, int from, int count)
        {
            var all = LoadedModManager.GetMod<RM_FacesMod>().Content.GetContentHolder<Texture2D>().contentList.Where(e => e.Key.StartsWith("RM_Faces/") && !e.Key.Contains("/cut_") && (like == "-" ? e.Value.width % 4 != 0 || e.Value.height % 4 != 0 : e.Key.Contains(like))).OrderBy(e => e.Key, StringComparer.Ordinal).ToList();
            StringBuilder b = new StringBuilder(); int bad = 0, seen = 0; Dictionary<string, int> kinds = new Dictionary<string, int>(); RenderTexture was = RenderTexture.active;
            foreach (var e in all.Skip(from).Take(count))
            {
                Texture2D t = e.Value; seen++; string kind = t.format + (t.mipmapCount > 1 ? " mips" : " one level"); kinds.TryGetValue(kind, out int c); kinds[kind] = c + 1;
                float[][] g = new float[3][]; float worst = 0f;
                for (int q = 0; q < 3; q++)
                {
                    int w = Mathf.Max(8, t.width >> q), h = Mathf.Max(8, t.height >> q); g[q] = new float[64]; int[] n = new int[64];
                    RenderTexture r = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear); Texture2D o = new Texture2D(w, h, TextureFormat.RGBA32, false, true);
                    try
                    {
                        Graphics.Blit(t, r); RenderTexture.active = r; o.ReadPixels(new Rect(0, 0, w, h), 0, 0, false); Color32[] px = o.GetPixels32();
                        for (int i = 0; i < px.Length; i++) { int f = (i % w) * 8 / w + (i / w) * 8 / h * 8; g[q][f] += px[i].a / 255f; n[f]++; }
                        for (int f = 0; f < 64; f++) { g[q][f] /= Mathf.Max(1, n[f]); if (q > 0) worst = Mathf.Max(worst, Mathf.Abs(g[q][f] - g[0][f])); }
                    }
                    finally { RenderTexture.active = was; RenderTexture.ReleaseTemporary(r); UnityEngine.Object.Destroy(o); }
                }
                bool hurt = worst > 0.3f; if (hurt) bad++;
                if (hurt || like != "-") { b.Append(e.Key).Append(' ').Append(t.width).Append('x').Append(t.height).Append(' ').Append(kind).Append(" worst ").Append(worst.ToString("0.00")); if (like != "-") for (int q = 0; q < 3; q++) { b.Append(q == 0 ? " full " : q == 1 ? " half " : " quarter "); foreach (float v in g[q]) b.Append("0123456789"[Mathf.Clamp((int)(v * 9.99f), 0, 9)]); } b.Append('\n'); }
            }
            return "of " + all.Count + " seen " + seen + " damaged " + bad + " | " + string.Join(", ", kinds.Select(k => k.Key + " " + k.Value)) + "\n" + b;
        }

        /// <summary>Staging for a walk: one person as he comes in play, drafted, facing `face` (0 north, 1 east, 2 south). "-" keeps what the game made; wear "*": his own clothes without headgear, "-": none, or thing defs split by ";".</summary>
        public static string One(string kind, string sex, string head, string hair, string beard, string body, string skin, string wear, int x, int z, int face)
        {
            Map map = Find.CurrentMap; PawnKindDef k = DefDatabase<PawnKindDef>.GetNamedSilentFail(kind); if (map == null || k == null) return "no map or kind";
            Gender? g = sex == "Male" ? Gender.Male : sex == "Female" ? Gender.Female : (Gender?)null; IntVec3 to = new IntVec3(x, 0, z);
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(k, Faction.OfPlayer, forceGenerateNewPawn: true, canGeneratePawnRelations: false, fixedGender: g, forceNoGear: wear != "*", developmentalStages: body == "Baby" ? DevelopmentalStage.Baby : body == "Child" ? DevelopmentalStage.Child : DevelopmentalStage.Adult, fixedBiologicalAge: body == "Baby" ? 1f : body == "Child" ? 9f : body == "Youth" ? 14f : 30f));
            TerrainDef floor = DefDatabase<TerrainDef>.GetNamedSilentFail(floorDef);
            foreach (IntVec3 c in CellRect.CenteredOn(to, 1).ClipInsideMap(map))
            {
                List<Thing> ts = c.GetThingList(map); for (int j = ts.Count - 1; j >= 0; j--) if (ts[j].def.destroyable && !(ts[j] is Pawn)) ts[j].Destroy(DestroyMode.Vanish);
                map.roofGrid.SetRoof(c, null); if (floor != null) map.terrainGrid.SetTerrain(c, floor);
            }
            GenSpawn.Spawn(p, to, map); staged.Add(p.thingIDNumber); stagedCell[p.thingIDNumber] = to; stageMap = map; string id = p.ThingID;
            for (int i = p.health.hediffSet.hediffs.Count - 1; i >= 0; i--) if (!(p.health.hediffSet.hediffs[i] is Hediff_AddedPart)) p.health.RemoveHediff(p.health.hediffSet.hediffs[i]);
            if (p.story?.traits != null) foreach (Trait tr in p.story.traits.allTraits.ToList()) if (tr.sourceGene == null) p.story.traits.RemoveTrait(tr);
            p.equipment?.DestroyAllEquipment();
            if (wear != "*") p.apparel?.DestroyAll();
            else if (p.apparel != null) foreach (Apparel w in p.apparel.WornApparel.ToList()) if (w.def.apparel.bodyPartGroups.Any(q => q == BodyPartGroupDefOf.FullHead || q == BodyPartGroupDefOf.UpperHead || q == BodyPartGroupDefOf.Eyes || q.defName == "Teeth") && !kind.Contains("Jawa")) w.Destroy(DestroyMode.Vanish);
            if (head != "-") SetHead(id, head);
            if (body != "-" && body != "Child" && body != "Baby" && body != "Youth") SetBody(id, body);
            if (hair != "-") SetHair(id, hair, beard);
            if (skin != "-") { string[] c = skin.Split(';'); Skin(id, float.Parse(c[0]), float.Parse(c[1]), float.Parse(c[2])); }
            if (wear != "-" && wear != "*") foreach (string w in wear.Split(';')) Wear(id, w);
            RM_Looks.Refresh(p); p.Rotation = new Rot4(face); p.debugRotLocked = true; if (p.drafter != null && !p.DevelopmentalStage.Juvenile()) p.drafter.Drafted = true;
            return "ids=" + id + " " + p.gender + " " + p.story?.headType?.defName + " | " + RM_Looks.Describe(p);
        }

        private static string floorDef = "Concrete";
        /// <summary>Staging: the floor that later stages lay.</summary>
        /// <summary>Staging: the natural rock of a rectangle goes, plants and all else stay; the ground is lit.</summary>
        public static string NoRock(int x, int z, int w, int h)
        {
            Map map = Find.CurrentMap; if (map == null) return "no map"; int n = 0;
            foreach (IntVec3 c in new CellRect(x, z, w, h).ClipInsideMap(map))
            {
                Building b = c.GetEdifice(map); if (b != null && b.def.building != null && b.def.building.isNaturalRock) { b.Destroy(DestroyMode.Vanish); n++; }
                Thing g = c.GetFirstThing(map, ThingDefOf.SteamGeyser);
                if (g != null) { bool was = Thing.allowDestroyNonDestroyable; Thing.allowDestroyNonDestroyable = true; try { g.Destroy(DestroyMode.Vanish); n++; } finally { Thing.allowDestroyNonDestroyable = was; } }
                map.roofGrid.SetRoof(c, null); if (c.Fogged(map)) map.fogGrid.Unfog(c);
            }
            return "rocks gone: " + n;
        }
        /// <summary>Staging: dead machines and beasts of no side, which map making scatters, go from a rectangle.</summary>
        public static string NoWrecks(int x, int z, int w, int h)
        {
            Map map = Find.CurrentMap; if (map == null) return "no map"; int n = 0; CellRect r = new CellRect(x, z, w, h);
            foreach (Pawn a in map.mapPawns.AllPawnsSpawned.ToList()) if (a.Faction == null && !staged.Contains(a.thingIDNumber) && r.Contains(a.Position) && (a.RaceProps.IsMechanoid || !a.RaceProps.Humanlike || a.Downed)) { a.Destroy(DestroyMode.Vanish); n++; }
            return "wrecks gone: " + n;
        }
        /// <summary>Staging: every plant goes from a rectangle; the ground stays as it is (review 004: a bush behind a brown head).</summary>
        public static string NoPlants(int x, int z, int w, int h)
        {
            Map map = Find.CurrentMap; if (map == null) return "no map"; int n = 0;
            foreach (IntVec3 c in new CellRect(x, z, w, h).ClipInsideMap(map)) { Plant q = c.GetPlant(map); if (q != null) { q.Destroy(DestroyMode.Vanish); n++; } }
            return "plants gone: " + n;
        }
        /// <summary>Staging: a skin colour by hand, 0..1 each; the game keeps it in the save.</summary>
        public static string Skin(string who, float r, float g, float b)
        {
            Pawn p = ByName(who); if (p?.story == null) return "no such person";
            p.story.skinColorOverride = new Color(r, g, b); p.Drawer.renderer.SetAllGraphicsDirty(); return p.LabelShort + " skin " + p.story.SkinColor;
        }
        public static string Floor(string def) { if (DefDatabase<TerrainDef>.GetNamedSilentFail(def) != null) floorDef = def; return "floor " + floorDef; }

        /// <summary>Staging for a walk: these pawns (ids) stay in the rectangle, by an allowed area that is saved with the map.</summary>
        public static string Keep(int x, int z, int w, int h, string whom)
        {
            Map map = Find.CurrentMap; if (map == null) return "no map";
            if (!map.areaManager.TryMakeNewAllowed(out Area_Allowed area)) return "no more areas";
            foreach (IntVec3 c in new CellRect(x, z, w, h).ClipInsideMap(map)) area[c] = true;
            int n = 0;
            foreach (string id in whom.Split(',')) { Pawn p = ByName(id); if (p?.playerSettings == null) continue; p.playerSettings.AreaRestrictionInPawnCurrentMap = area; n++; }
            return "kept " + n;
        }

        /// <summary>Staging: a mechanitor at x,z takes the mechs (ids) under control, or the game pulses them red (review 001).</summary>
        public static string Overseer(int x, int z, string mechs)
        {
            Map map = Find.CurrentMap; if (map == null) return "no map";
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(PawnKindDefOf.Colonist, Faction.OfPlayer, forceGenerateNewPawn: true, canGeneratePawnRelations: false));
            GenSpawn.Spawn(p, new IntVec3(x, 0, z), map); staged.Add(p.thingIDNumber);
            p.health.AddHediff(HediffDefOf.MechlinkImplant, p.health.hediffSet.GetBrain());
            int n = 0;
            foreach (string id in mechs.Split(',')) { Pawn m = ByName(id); if (m == null) continue; if (m.Faction != Faction.OfPlayer) m.SetFaction(Faction.OfPlayer); p.relations.AddDirectRelation(PawnRelationDefOf.Overseer, m); n++; }
            return p.ThingID + " controls " + n + " bandwidth " + p.mechanitor?.UsedBandwidth + "/" + p.mechanitor?.TotalBandwidth;
        }

        /// <summary>Staging: a steel statue of the pawn at x,z, made as the game's own sculptor makes it.</summary>
        public static string Statue(string who, int x, int z)
        {
            Pawn p = ByName(who); if (p == null) return "no such pawn";
            Thing t = CompStatue.GenerateSpecificStatue(p, p); if (t.def.CanHaveFaction) t.SetFaction(Faction.OfPlayer);
            GenSpawn.Spawn(t, new IntVec3(x, 0, z), Find.CurrentMap, Rot4.South); return t.ThingID + " of " + p.LabelShort;
        }

        /// <summary>Staging: the game's own duplicate of the pawn (the obelisk's), at x,z.</summary>
        public static string Double(string who, int x, int z)
        {
            Pawn p = ByName(who); if (p == null || Find.PawnDuplicator == null) return "no such pawn, or no duplicator";
            Pawn d = Find.PawnDuplicator.Duplicate(p); GenSpawn.Spawn(d, new IntVec3(x, 0, z), Find.CurrentMap); staged.Add(d.thingIDNumber);
            return d.ThingID + " is a double of " + p.ThingID;
        }

        /// <summary>Staging: the pawn leaves the map as a caravan, so only the colonist bar shows it.</summary>
        public static string Away(string who)
        {
            Pawn p = ByName(who); if (p == null || !p.Spawned) return "no such pawn on the map";
            RimWorld.Planet.PlanetTile tile = p.Map.Tile; p.DeSpawn();
            return RimWorld.Planet.CaravanMaker.MakeCaravan(new List<Pawn> { p }, Faction.OfPlayer, tile, true).ID + " caravan of " + p.LabelShort;
        }

        /// <summary>Staging for a film: the interface away ("on") and back ("off"), and no wild animal in the picture.</summary>
        public static string Clean(string what)
        {
            Find.UIRoot.screenshotMode.Active = what != "off"; int n = 0;
            if (what == "stage" && Find.CurrentMap != null)
            {   // a second scene in the same game: the people of the first one stood in its films (Dec 26 2026)
                foreach (Pawn a in Find.CurrentMap.mapPawns.AllPawnsSpawned.ToList()) if (staged.Remove(a.thingIDNumber)) { stagedCell.Remove(a.thingIDNumber); a.Destroy(DestroyMode.Vanish); n++; }
                Find.UIRoot.screenshotMode.Active = false; return "clean stage removed " + n;
            }
            if (what == "on" && Find.CurrentMap != null) foreach (Pawn a in Find.CurrentMap.mapPawns.AllPawnsSpawned.ToList()) if (a.Faction == null && a.IsAnimal) { a.Destroy(DestroyMode.Vanish); n++; }
            if (what == "film" && Find.CurrentMap != null) foreach (Pawn a in Find.CurrentMap.mapPawns.AllPawnsSpawned.ToList()) if (!staged.Contains(a.thingIDNumber)) { a.Destroy(DestroyMode.Vanish); n++; }
            if (what.StartsWith("keep") && Find.CurrentMap != null)
            {   // before each film of a long sitting: strays go, the staged are fed, rested and glad, no blood lies about; "keepwounds" leaves their hurts (Dec 27 2026: an animal came in after an hour)
                foreach (Pawn a in Find.CurrentMap.mapPawns.AllPawnsSpawned.ToList())
                {
                    if (!staged.Contains(a.thingIDNumber)) { a.Destroy(DestroyMode.Vanish); n++; continue; }
                    if (a.needs != null) foreach (Need q in a.needs.AllNeeds) q.CurLevelPercentage = 1f;
                    if (what == "keep") foreach (Hediff h in a.health.hediffSet.hediffs.ToList()) if (h is Hediff_Injury || h.def == HediffDefOf.BloodLoss) a.health.RemoveHediff(h);
                }
                foreach (Thing f in Find.CurrentMap.listerThings.ThingsInGroup(ThingRequestGroup.Filth).ToList()) f.Destroy(DestroyMode.Vanish);
            }
            return "clean " + what + " removed " + n;
        }

        /// <summary>Staging of a walk: every pawn and every body that is neither named (ids with commas) nor staged goes, and all filth with them: Droidworks sent a broken droid into the camp (review 015, FA15-2).</summary>
        public static string Only(string ids)
        {
            Map map = Find.CurrentMap; if (map == null) return "no map"; var keep = new HashSet<string>(ids.Split(',')); if (keep.Count < 5) return "too few named"; var gone = new List<string>();
            foreach (Pawn a in map.mapPawns.AllPawnsSpawned.ToList()) if (!staged.Contains(a.thingIDNumber) && !keep.Contains(a.ThingID)) { gone.Add(a.LabelShort + "=" + a.ThingID); a.Destroy(DestroyMode.Vanish); }
            foreach (Thing c in map.listerThings.ThingsInGroup(ThingRequestGroup.Corpse).ToList()) { Pawn a = (c as Corpse)?.InnerPawn; if (a != null && !staged.Contains(a.thingIDNumber) && !keep.Contains(a.ThingID)) { gone.Add("body " + a.ThingID); c.Destroy(DestroyMode.Vanish); } }
            int filth = 0; foreach (Thing f in map.listerThings.ThingsInGroup(ThingRequestGroup.Filth).ToList()) { f.Destroy(DestroyMode.Vanish); filth++; }
            return "gone " + gone.Count + " [" + string.Join(" ", gone.Take(30)) + "] filth " + filth;
        }
        /// <summary>Staging: one pawn goes, whoever placed him.</summary>
        public static string Gone(string who) { Pawn p = ByName(who); if (p == null) return "no such pawn"; staged.Remove(p.thingIDNumber); stagedCell.Remove(p.thingIDNumber); p.Destroy(DestroyMode.Vanish); return "gone " + who; }

        /// <summary>Staging of a walk: everyone who is drafted now is held at his place, in the save too (RM_FacePicks.held).</summary>
        public static string HoldAll(string unused)
        {
            Map map = Find.CurrentMap; if (map == null) return "no map"; int n = 0, no = 0, free = 0;
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                if (p.Dead || p.Awake() && p.Faction == Faction.OfPlayer && (p.drafter == null || !p.drafter.Drafted)) { free++; continue; }
                RM_FacePicks c = p.TryGetComp<RM_FacePicks>(); if (c == null) { no++; continue; }
                if (c.sits) { n++; continue; }
                c.held = true; c.heldAt = p.Position; n++;
                if (p.Faction != Faction.OfPlayer && !p.Downed) p.jobs?.StartJob(JobMaker.MakeJob(JobDefOf.Wait, 60000), JobCondition.InterruptForced);
            }
            return "held " + n + ", drafted without a record " + no + ", not drafted " + free;
        }

        /// <summary>Staging of a walk: he stays at x,z looking to `rot` (0 north, 1 east, 2 south, 3 west), not drafted, until he gets an order or a draft.</summary>
        public static string Seat(string who, int x, int z, int rot)
        {
            Pawn p = ByName(who); RM_FacePicks c = p?.TryGetComp<RM_FacePicks>(); if (c == null) return "no such pawn, or no place for it";
            if (p.drafter != null && p.drafter.Drafted) p.drafter.Drafted = false;
            c.held = c.sits = true; c.heldAt = new IntVec3(x, 0, z); p.pather?.StopDead(); p.Position = c.heldAt; p.Notify_Teleported(true, false);
            p.debugRotLocked = false; p.Rotation = new Rot4(rot); p.debugRotLocked = true;
            p.jobs?.StartJob(JobMaker.MakeJob(JobDefOf.Wait, 60000), JobCondition.InterruptForced);
            return p.LabelShort + " sits at " + c.heldAt;
        }

        /// <summary>Test: from the main menu to the game's own page of starting colonists.</summary>
        public static string StartPage(string kind)
        {
            if (Current.ProgramState != ProgramState.Entry) return "not at the main menu";
            LongEventHandler.QueueLongEvent(delegate { Root_Play.SetupForQuickTestPlay(); PawnKindDef k = DefDatabase<PawnKindDef>.GetNamedSilentFail(kind); if (k != null) { Pawn g = PawnGenerator.GeneratePawn(new PawnGenerationRequest(k, Faction.OfPlayer, PawnGenerationContext.PlayerStarter, forceGenerateNewPawn: true)); Find.GameInitData.startingAndOptionalPawns[0] = g; Find.GameInitData.startingPossessions[g] = new List<ThingDefCount>(); } Find.WindowStack.Add(new Page_ConfigureStartingPawns()); }, "GeneratingWorld", false, null);
            return "queued";
        }

        /// <summary>Staging for a film: Act("id,id", "speak|listen|angry|afraid|tired|sleep|hurt|look:x:z|-"); "-" gives the pawn back to itself.</summary>
        public static string Act(string whom, string what)
        {
            int n = 0;
            foreach (string id in whom.Split(','))
            {
                Pawn b = ByName(id); if (b == null || !RM_FaceStates.TryGet(b, out RM_FaceState st)) continue;
                st.act = what == "-" ? null : what; st.nextSlow = 0; n++;
                if (what == "hurt") st.inp.tHurt = RM_Clock.now;
            }
            return what + " " + n;
        }

        internal static void Staged(RM_FaceState st, float t)
        {
            string a = st.act;
            st.inp.speaking = a == "speak"; st.inp.listening = a == "listen"; st.inp.angry = a == "angry"; st.inp.afraid = a == "afraid";
            st.inp.tired = a == "tired" ? 1f : 0f; st.inp.asleep = a == "sleep"; st.inp.pain = a == "hurt" ? 0.6f : 0f;
            float dx = 0f, dz = 0f;
            if (a.StartsWith("look:")) { string[] f = a.Split(':'); float.TryParse(f[1], out dx); if (f.Length > 2) float.TryParse(f[2], out dz); }
            RM_Reason r = dx != 0f || dz != 0f ? RM_Reason.Friend : RM_Reason.None;
            if (st.inp.dirX != dx || st.inp.dirZ != dz || st.inp.reason != r) RM_FaceMath.Retarget(ref st.inp, t, r, dx, dz);
        }

        /// <summary>The parts of one pawn: "open" the window, "styling" the game's styling window (its button), "close" both, "born" the look it
        /// came with, or slot=option as the player would choose.</summary>
        public static string Parts(string who, string what)
        {
            Pawn p = ByName(who); if (p == null) return "no such pawn";
            RM_FacePicks c = p.TryGetComp<RM_FacePicks>(); if (c == null) return "no place for picks";
            if (what == "open") { if (!RM_Dialog_FaceParts.Can(p)) return "this head has no parts to choose"; Find.WindowStack.Add(new RM_Dialog_FaceParts(p)); }
            else if (what == "styling") Find.WindowStack.Add(new Dialog_StylingStation(p, null));
            else if (what == "close") { Find.WindowStack.TryRemove(typeof(RM_Dialog_FaceParts)); Find.WindowStack.TryRemove(typeof(Dialog_StylingStation)); Find.WindowStack.TryRemove(typeof(Dialog_ViewGenes)); }
            else if (what.StartsWith("genes"))      // "genes:DEF;DEF" the pawn carries these instead of his own, "genes" his own; the game's gene window opens
            {
                if (what.Length > 6)
                {
                    foreach (Gene g in p.genes.GenesListForReading.ToList()) p.genes.RemoveGene(g);
                    foreach (string d in what.Substring(6).Split(';')) { GeneDef g = DefDatabase<GeneDef>.GetNamedSilentFail(d); if (g == null) return "no gene " + d; p.genes.AddGene(g, false); }
                }
                Find.WindowStack.TryRemove(typeof(Dialog_ViewGenes)); Find.WindowStack.Add(new Dialog_ViewGenes(p));
                return p.genes.XenotypeLabel + " icon=" + p.genes.XenotypeIcon.name + " " + p.genes.XenotypeIcon.width + " | " + string.Join(" ", p.genes.GenesListForReading.Select(g => g.def.defName + "=" + g.def.Icon.name + ":" + g.def.Icon.width));
            }
            else if (what == "born") { c.picks = null; RM_Looks.Refresh(p); }
            else
            {
                string[] kv = what.Split('='); if (kv.Length != 2) return "slot=option?";
                if (c.picks == null) c.picks = new Dictionary<string, RM_Pick>();
                c.picks[kv[0]] = new RM_Pick { option = kv[1], scale = 1f }; RM_Looks.Refresh(p);
            }
            return what + " doors=" + RM_PartsDoors.doors + " | " + RM_Looks.Describe(p);
        }

        public static string SetHead(string who, string headType)
        {
            Pawn p = ByName(who);
            HeadTypeDef h = DefDatabase<HeadTypeDef>.GetNamedSilentFail(headType);
            if (p == null || p.story == null || h == null) return "no such pawn, story or head type";
            if (h.gender != Gender.None && p.gender != h.gender) p.gender = h.gender;      // the game rejects a head of the other sex on load and draws any (review 007, FA7-2)
            p.story.headType = h;
            p.Drawer.renderer.SetAllGraphicsDirty();
            return p.LabelShort + " wears " + h.defName + " (" + h.graphicPath + ")";
        }

        /// <summary>Staging: turn a pawn (0 north, 1 east, 2 south, 3 west) and tell its face record.</summary>
        public static string Turn(string who, int rot)
        {
            Pawn p = ByName(who);
            if (p == null) return "no such pawn";
            p.debugRotLocked = false; p.Rotation = new Rot4(rot); p.debugRotLocked = true;   // a locked pawn ignores a new rotation (Thing.Rotation)
            return Describe(p);
        }

        /// <summary>Staging: every spawned pawn of the map: id;kind;x,z;faction;has a record.</summary>
        /// <summary>The bridge may pass one blank argument for a call with none.</summary>
        /// <summary>For a check: which way each of these stands (ids with commas; 0 north, 1 east, 2 south, 3 west), and what he looks at.</summary>
        public static string Facing(string ids)
        {
            return string.Join(" ", ids.Split(',').Select(i => { Pawn p = ByName(i); return p == null ? i + ":?" : p.LabelShort + ":" + p.Rotation.AsInt + ":" + (RM_FaceStates.TryGet(p, out RM_FaceState st) ? st.why + " " + st.whyThing?.LabelShort : "-") + ":" + p.CurJobDef?.defName; }));
        }
        /// <summary>One pawn's state line by id or name (a script keys its samples by id).</summary>
        public static string DescribeOne(string who) { return Describe(ByName(who)); }
        /// <summary>Several pawns in one call (ids with commas): one line each, "id: line" (a bridge call costs seconds).</summary>
        public static string DescribeMany(string ids)
        {
            StringBuilder sb = new StringBuilder();
            foreach (string id in ids.Split(',')) { Pawn p = ByName(id.Trim()); sb.Append(id.Trim()).Append("=> ").AppendLine(p == null ? "no pawn" : Describe(p) + " map=" + (p.Map == Find.CurrentMap ? "inView" : "OTHER")); }
            return sb.ToString();
        }
        /// <summary>For the walk save: id=head of every person, to compare before the save and after the load.</summary>
        public static string Heads(string unused)
        {
            StringBuilder sb = new StringBuilder(); if (Find.CurrentMap == null) return "no map";
            foreach (Pawn p in Find.CurrentMap.mapPawns.AllPawnsSpawned) if (p.story != null) sb.Append(p.ThingID).Append('=').Append(p.story.headType?.defName ?? "NONE").Append('\n');
            return sb.ToString();
        }
        public static string Pawns(string unused) { return Pawns(); }
        public static string DescribeAll(string unused) { return DescribeAll(); }
        public static string Pawns()
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            StringBuilder sb = new StringBuilder();
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
                sb.Append(p.ThingID).Append(';').Append(p.kindDef.defName).Append(';').Append(p.Position.x).Append(',').Append(p.Position.z)
                  .Append(';').Append(p.Faction == null ? "none" : p.Faction.def.defName).Append(';').Append(RM_FaceStates.TryGet(p, out RM_FaceState _) ? "face" : "-").Append('\n');
            return sb.ToString();
        }

        /// <summary>Staging: one pawn says a word to another, as the game does it.</summary>
        public static string Chat(string who, string to)
        {
            Pawn a = ByName(who), b = ByName(to);
            if (a == null || b == null || a.interactions == null) return "no such pawns";
            bool ok = a.interactions.TryInteractWith(b, InteractionDefOf.Chitchat);
            if (ok) return a.LabelShort + " to " + b.LabelShort + ": True";
            return a.LabelShort + " to " + b.LabelShort + ": False (awake " + a.Awake() + "/" + b.Awake() + ", too recent " + a.interactions.InteractedTooRecentlyToInteract()
                + ", place " + SocialInteractionUtility.IsGoodPositionForInteraction(a, b) + ", may start " + SocialInteractionUtility.CanInitiateInteraction(a, InteractionDefOf.Chitchat)
                + ", may hear " + SocialInteractionUtility.CanReceiveInteraction(b, InteractionDefOf.Chitchat) + ")";
        }

        /// <summary>Staging, bar 9: what = eyeL | eyeR (the eye is lost), bruise (a fresh blunt wound on the head),
        /// scar (the same, made permanent), heal (all injuries gone), kill, sleep (anaesthetic), hediff:<defName> (any condition, whole body).</summary>
        public static string Hurt(string who, string what)
        {
            Pawn p = ByName(who); if (p == null) return "no such pawn";
            HediffSet hs = p.health.hediffSet;
            BodyPartRecord head = null, eye = null;
            foreach (BodyPartRecord b in hs.GetNotMissingParts())
            {
                if (b.def == BodyPartDefOf.Head) head = b;
                if (b.woundAnchorTag == (what == "eyeL" ? "LeftEye" : "RightEye")) eye = b;
            }
            switch (what)
            {
                case "eyeL": case "eyeR":
                    if (eye == null) return p.LabelShort + ": no such eye (none has woundAnchorTag " + (what == "eyeL" ? "LeftEye" : "RightEye") + ")";
                    p.health.AddHediff(HediffDefOf.MissingBodyPart, eye); break;
                case "earL": case "earR": case "nose": case "jaw":
                    RM_LossKey want = what == "earL" ? RM_LossKey.EarL : what == "earR" ? RM_LossKey.EarR : what == "nose" ? RM_LossKey.Nose : RM_LossKey.Jaw;
                    BodyPartRecord part = RM_Losses.Part(p, want); if (part == null) return p.LabelShort + ": no such part";
                    p.health.AddHediff(HediffDefOf.MissingBodyPart, part); break;
                case "claws": case "horn":
                    RM_FacePicks fk = p.TryGetComp<RM_FacePicks>(); if (fk == null) return "no picks";
                    fk.old = (fk.old < 0 ? 0 : fk.old) | (int)(what == "claws" ? RM_LossKey.Claws : RM_LossKey.Horn); break;
                case "bruise": case "scar":
                    if (head == null) return p.LabelShort + ": no head part";
                    Hediff_Injury inj = (Hediff_Injury)HediffMaker.MakeHediff(DefDatabase<HediffDef>.GetNamed(what == "scar" ? "Cut" : "Bruise"), p, head);
                    inj.Severity = 3f;
                    p.health.AddHediff(inj, head);
                    if (what == "scar") { HediffComp_GetsPermanent pc = inj.TryGetComp<HediffComp_GetsPermanent>(); if (pc == null) return p.LabelShort + ": a bruise cannot be permanent here"; pc.IsPermanent = true; }
                    break;
                case "heal":
                    List<Hediff> all = hs.hediffs;
                    for (int i = all.Count - 1; i >= 0; i--) if (all[i] is Hediff_Injury) p.health.RemoveHediff(all[i]);
                    break;
                case "tend": foreach (Hediff q in p.health.hediffSet.hediffs.ToList()) if (q is Hediff_Injury && q.TendableNow()) q.Tended(1f, 1f); p.Drawer.renderer.SetAllGraphicsDirty(); break;
                case "kill": p.Kill(null); return p.LabelShort + " dead=" + p.Dead + " corpse=" + (p.Corpse != null ? p.Corpse.Position.ToString() : "none");
                case "sleep": p.health.AddHediff(HediffDefOf.Anesthetic); break;
                case "soot": HediffDef sd = DefDatabase<HediffDef>.GetNamedSilentFail("RM_IgnitionSoot"); if (sd == null) return "no soot: the mod Ignition is not here"; p.health.AddHediff(sd); break;
                default:
                    if (what.StartsWith("hediff:"))
                    {
                        HediffDef hd = DefDatabase<HediffDef>.GetNamedSilentFail(what.Substring(7));
                        if (hd == null) return "no HediffDef " + what.Substring(7) + " is loaded";
                        p.health.AddHediff(hd); break;
                    }
                    return "what? eyeL eyeR earL earR nose jaw claws horn bruise scar heal kill sleep hediff:<defName>";
            }
            p.Drawer.renderer.SetAllGraphicsDirty();
            StringBuilder sb = new StringBuilder(p.LabelShort).Append(" now:");
            foreach (Hediff h in hs.hediffs) sb.Append(' ').Append(h.def.defName).Append('@').Append(h.Part != null ? h.Part.def.defName : "whole").Append(h.IsPermanent() ? "(permanent)" : "");
            return sb.ToString();
        }

        /// <summary>Staging, bar 10: the pawn puts on a new piece of apparel by def name (what is in its way drops off).</summary>
        public static string Wear(string who, string thingDef)
        {
            Pawn p = ByName(who); ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(thingDef);
            if (p != null && d != null && d.IsWeapon && p.equipment != null)
            {
                if (p.equipment.Primary != null) p.equipment.DestroyEquipment(p.equipment.Primary);
                p.equipment.AddEquipment((ThingWithComps)ThingMaker.MakeThing(d, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null));
                return p.LabelShort + " holds " + d.defName;
            }
            if (p == null || p.apparel == null || d == null || !d.IsApparel) return "no such pawn or apparel";
            Apparel a = (Apparel)ThingMaker.MakeThing(d, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null);
            if (!ApparelUtility.HasPartsToWear(p, d)) return p.LabelShort + " has not the parts to wear " + d.defName;
            p.apparel.Wear(a, false);
            p.Drawer.renderer.SetAllGraphicsDirty();
            return p.LabelShort + " wears " + d.defName + " (full head " + d.apparel.bodyPartGroups.Contains(BodyPartGroupDefOf.FullHead) + ", render skip flags " + (d.apparel.renderSkipFlags == null ? "none" : string.Join(",", d.apparel.renderSkipFlags)) + ")";
        }

        /// <summary>Staging for the walk's gaze station: a drafted pawn holds its fire (kept in a save) until the player
        /// lets it shoot; "disarm" as the second word takes the pawn's weapon instead (a held foe that cannot shoot back).</summary>
        /// <summary>Staging: give back every missing part (a random ideoligion with blindness spawns blind pawns: sitting 2e).</summary>
        public static string Whole(string who)
        {
            Pawn p = ByName(who); if (p == null) return "no such pawn";
            int n = 0;
            foreach (Hediff_MissingPart m in p.health.hediffSet.hediffs.OfType<Hediff_MissingPart>().ToList())
                if (m.Part != null && p.health.hediffSet.hediffs.Contains(m)) { p.health.RestorePart(m.Part); n++; }
            p.Drawer.renderer.SetAllGraphicsDirty();
            return p.LabelShort + " parts given back " + n;
        }
        /// <summary>Staging for a walk save: the head bare (a random ideoligion dresses its people in a burka or a veil that
        /// hides the whole head: walk sitting 1) and every part given back. "*" is every living pawn on the map.</summary>
        public static string Bare(string who)
        {
            Map map = Find.CurrentMap; if (map == null) return "no map";
            List<Pawn> ps = who == "*" ? map.mapPawns.AllPawnsSpawned.ToList() : new List<Pawn> { ByName(who) };
            int off = 0, parts = 0, n = 0;
            foreach (Pawn p in ps)
            {
                if (p == null || p.Dead) continue;
                n++;
                if (p.apparel != null)
                {
                    List<Apparel> worn = p.apparel.WornApparel;
                    for (int i = worn.Count - 1; i >= 0; i--)
                    {
                        List<BodyPartGroupDef> g = worn[i].def.apparel.bodyPartGroups;
                        if (g.Contains(BodyPartGroupDefOf.FullHead) || g.Contains(BodyPartGroupDefOf.UpperHead) || g.Contains(BodyPartGroupDefOf.Eyes))
                        { Apparel a = worn[i]; p.apparel.Remove(a); a.Destroy(DestroyMode.Vanish); off++; }
                    }
                }
                foreach (Hediff_MissingPart m in p.health.hediffSet.hediffs.OfType<Hediff_MissingPart>().ToList())
                    if (m.Part != null && p.health.hediffSet.hediffs.Contains(m)) { p.health.RestorePart(m.Part); parts++; }
                p.Drawer.renderer.SetAllGraphicsDirty();
            }
            return (n == 1 ? ps.Find(x => x != null)?.LabelShort : n + " pawns") + ": head apparel off " + off + ", parts given back " + parts;
        }
        /// <summary>Every hediff of a pawn with its part: why a face reads an eye as lost.</summary>
        public static string Hediffs(string who)
        {
            Pawn p = ByName(who); if (p == null) return "no such pawn";
            StringBuilder sb = new StringBuilder(p.LabelShort + " " + p.def.defName + ":");
            foreach (Hediff h in p.health.hediffSet.hediffs)
                sb.Append(' ').Append(h.def.defName).Append('@').Append(h.Part == null ? "-" : h.Part.def.defName + "/" + h.Part.woundAnchorTag).Append('(').Append(h.GetType().Name).Append(')');
            return sb.ToString();
        }
        public static string HoldFire(string who, string what)
        {
            Pawn p = ByName(who); if (p == null) return "no such pawn";
            if (what == "disarm") { p.equipment?.DestroyAllEquipment(); return p.LabelShort + " disarmed"; }
            if (p.drafter == null) return p.LabelShort + " has no drafter";
            p.drafter.Drafted = true; p.drafter.FireAtWill = what == "free";
            return p.LabelShort + " drafted, fire at will " + p.drafter.FireAtWill;
        }

        /// <summary>Staging, bar 12: n new colonists of a kind (default Colonist) in rows of 10 from (x, z), one cell apart, drafted.</summary>
        /// <summary>Bare concrete, no roof, no fog on a rect (things destroyed, pawns kept): ground for a staged scene.</summary>
        public static string Clear(int x, int z, int w, int h)
        {
            Map map = Find.CurrentMap; if (map == null) return "no map";
            TerrainDef floor = DefDatabase<TerrainDef>.GetNamedSilentFail(floorDef);
            CellRect r = new CellRect(x, z, w, h).ClipInsideMap(map); int n = 0;
            foreach (IntVec3 c in r)
            {
                List<Thing> ts = c.GetThingList(map);
                for (int i = ts.Count - 1; i >= 0; i--) if (!(ts[i] is Pawn) && ts[i].def.destroyable) { ts[i].Destroy(DestroyMode.Vanish); n++; }
                map.roofGrid.SetRoof(c, null);
                if (floor != null) map.terrainGrid.SetTerrain(c, floor);
                if (c.Fogged(map)) map.fogGrid.Unfog(c);
            }
            return "cleared " + r.Width + "x" + r.Height + " at " + r.minX + "," + r.minZ + ", " + n + " things gone";
        }

        public static string Crowd(int n, int x, int z, string kind) { return Crowd(n, x, z, kind, "-"); }
        /// <summary>heads = "-" (as born) or head type names with commas, given in turn (painted heads: the common head has
        /// no eye or mouth of ours and costs less). More than 60: rows of 30.</summary>
        public static string Crowd(int n, int x, int z, string kind, string heads)
        {
            int cols = n > 60 ? 30 : 10;
            List<HeadTypeDef> hs = new List<HeadTypeDef>();
            if (!heads.NullOrEmpty() && heads != "-") foreach (string h in heads.Split(',')) { HeadTypeDef d = DefDatabase<HeadTypeDef>.GetNamedSilentFail(h.Trim()); if (d != null) hs.Add(d); }
            Map map = Find.CurrentMap; if (map == null) return "no map";
            PawnKindDef k = DefDatabase<PawnKindDef>.GetNamedSilentFail(kind ?? "") ?? PawnKindDefOf.Colonist;
            int made = 0;
            for (int i = 0; i < n; i++)
            {
                IntVec3 c = new IntVec3(x + (i % cols), 0, z + (i / cols));
                if (!c.InBounds(map) || !c.Standable(map)) continue;
                Pawn p = PawnGenerator.GeneratePawn(k, Faction.OfPlayer);
                if (hs.Count > 0 && p.story != null) p.story.headType = hs[i % hs.Count];
                GenSpawn.Spawn(p, c, map);
                if (p.drafter != null) p.drafter.Drafted = true;
                made++;
            }
            return made + " of " + n + " " + k.defName + " from " + x + "," + z + " rows of " + cols + " heads " + hs.Count;
        }

        private static float perfT0; private static int perfF0;
        public static bool perfUncapped; public static int perfVsResets; public static double perfBusy; public static long perfMark;
        /// <summary>Bar 12: Perf("start") marks now; Perf("read") tells the mean frame time since the mark.</summary>
        /// <summary>Staging, bar 7: a pawn stands where it is for some seconds (a lone foe with no lord walks off the map).</summary>
        public static string Hold(string who, int seconds)
        {
            Pawn p = ByName(who); if (p == null || p.jobs == null) return "no such pawn";
            Job j = JobMaker.MakeJob(JobDefOf.Wait_Combat); j.expiryInterval = seconds * 60; j.playerForced = true;
            p.jobs.StartJob(j, JobCondition.InterruptForced);
            return p.LabelShort + " holds at " + p.Position + " job " + p.CurJobDef;
        }

        private static int perfVs = -1, perfCap;
        public static string Perf(string what)
        {
            // "uncap": no vsync, no frame cap, or every reading is the cap (16.7 ms on and off, sitting 3). "cap" puts them back.
            if (what == "uncap") { if (perfVs < 0) { perfVs = QualitySettings.vSyncCount; perfCap = Application.targetFrameRate; } QualitySettings.vSyncCount = 0; Application.targetFrameRate = 1000; perfUncapped = true; perfVsResets = 0; return "uncapped (was vsync=" + perfVs + " cap=" + perfCap + ")"; }
            if (what == "cap") { if (perfVs >= 0) { perfUncapped = false; QualitySettings.vSyncCount = perfVs; Application.targetFrameRate = perfCap; perfVs = -1; } return "vsync=" + QualitySettings.vSyncCount + " cap=" + Application.targetFrameRate; }
            if (what == "start") { perfT0 = Time.realtimeSinceStartup; perfF0 = Time.frameCount; perfBusy = 0; return "marked"; }
            int f = Time.frameCount - perfF0; float t = Time.realtimeSinceStartup - perfT0;
            if (f <= 0) return "no frame since the mark";
            return "frames=" + f + " seconds=" + t.ToString("F2") + " msPerFrame=" + (1000f * t / f).ToString("F3") + " busyMsPerFrame=" + (perfBusy / f).ToString("F3") + " vsResets=" + perfVsResets + " enabled=" + RM_FacesMod.S.enabled
                + " rootSize=" + Find.CameraDriver.RootSize.ToString("F1") + " speed=" + Find.TickManager.CurTimeSpeed + " vsync=" + QualitySettings.vSyncCount + " cap=" + Application.targetFrameRate;
        }

        /// <summary>Staging: the game runs again at speed 1; tells if it was paused and which letters lie on the stack
        /// (a letter of a major threat pauses the game by the player's setting, and a paused game stops our clock).</summary>
        public static string Go(string unused)
        {
            TickManager tm = Find.TickManager; bool was = tm.Paused;
            // a window that forces the pause (the naming of the colony after some days, a quest choice) stops the game
            // whatever the speed: name it and close it (sittings 2 and 2b stood still at one tick with no letter)
            StringBuilder wins = new StringBuilder();
            List<Window> ws = new List<Window>(Find.WindowStack.Windows);
            foreach (Window w in ws)
                if (w.forcePause) { wins.Append(" [closed ").Append(w.GetType().Name).Append(']'); w.Close(false); }
            bool back = stageMap != null && Find.Maps.Contains(stageMap) && Find.CurrentMap != stageMap;
            if (back) { Current.Game.CurrentMap = stageMap; wins.Append(" [view put back on the stage map]"); }
            tm.CurTimeSpeed = TimeSpeed.Normal;
            StringBuilder sb = new StringBuilder("wasPaused=").Append(was).Append(" tick=").Append(tm.TicksGame).Append(" clock=").Append(RM_Clock.now.ToString("F1")).Append(" forcePaused=").Append(tm.ForcePaused).Append(" windows:").Append(wins).Append(" letters:");
            foreach (Letter l in Find.LetterStack.LettersListForReading) sb.Append(" [").Append(l.def.defName).Append(": ").Append(l.Label).Append(']');
            return sb.ToString();
        }

        /// <summary>Every spawned pawn of the current map with a record, one line each.</summary>
        public static string DescribeAll()
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            StringBuilder sb = new StringBuilder();
            IReadOnlyList<Pawn> ps = map.mapPawns.AllPawnsSpawned;
            int with = 0;
            for (int i = 0; i < ps.Count; i++)
                if (RM_FaceStates.TryGet(ps[i], out RM_FaceState _)) { sb.AppendLine(Describe(ps[i])); with++; }
            foreach (Thing t in map.listerThings.ThingsInGroup(ThingRequestGroup.Corpse))
                if (t is Corpse c && c.InnerPawn != null)
                    sb.Append("CORPSE ").AppendLine(RM_FaceStates.TryGet(c.InnerPawn, out RM_FaceState _) ? Describe(c.InnerPawn) : c.InnerPawn.LabelShort + ": no face state yet");
            sb.Append(with).Append(" of ").Append(ps.Count).Append(" spawned pawns have a face record");
            return sb.ToString();
        }
    }

    /// <summary>Bar 12 under a frame cap: the main thread's work of one frame, from the first Update to the last LateUpdate
    /// (ticks and all drawing calls of Root lie between; the wait for the screen does not).</summary>
    [DefaultExecutionOrder(-32000)]
    public class RM_PerfFirst : MonoBehaviour
    {
        private void Update() { RM_FaceDebug.perfMark = System.Diagnostics.Stopwatch.GetTimestamp(); }
    }
    [DefaultExecutionOrder(32000)]
    public class RM_PerfLast : MonoBehaviour
    {
        // something puts vsync back on in every frame (11744 resets in 3 minutes, sitting 2b): be the last to write before the picture
        private void OnEnable() { Camera.onPreCull += Pre; }
        private void OnDisable() { Camera.onPreCull -= Pre; }
        private static void Pre(Camera c) { if (RM_FaceDebug.perfUncapped && QualitySettings.vSyncCount != 0) QualitySettings.vSyncCount = 0; }
        private void LateUpdate()
        {
            if (RM_FaceDebug.perfUncapped && QualitySettings.vSyncCount != 0) QualitySettings.vSyncCount = 0;
            if (RM_FaceDebug.perfMark != 0)
                RM_FaceDebug.perfBusy += (System.Diagnostics.Stopwatch.GetTimestamp() - RM_FaceDebug.perfMark) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
        }
    }
}
