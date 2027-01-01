// The Mandalorian answer to stolen beskar, part 3: the group on the map, the two jobs, the message, the timer on the screen.
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimMandrake.Shared;
using RimWorld;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Utinni.BeskarArmorer
{
    [StaticConstructorOnStartup]
    public static class ClaimStartup
    {
        public static int Marked;

        /// <summary>Every item that is beskar, costs beskar or can be made of it gets the mark. Here and not in XML, because the list is
        /// whatever gear this mod list holds.</summary>
        static ClaimStartup()
        {
            ThingDef ingot = ArmorerDefOf.KOTOR_IngotBeskar;
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.category != ThingCategory.Item || d.thingClass == null || !typeof(ThingWithComps).IsAssignableFrom(d.thingClass)) continue;
                bool stuffed = (d.IsApparel || d.IsWeapon) && d.MadeFromStuff && ingot.stuffProps != null && ingot.stuffProps.CanMake(d);
                if (!stuffed && !BeskarUtil.DefCarries(d)) continue;
                if (d.comps == null) d.comps = new List<CompProperties>();
                if (d.comps.Any(c => c is CompProperties_BeskarPiece)) continue;
                d.comps.Add(new CompProperties_BeskarPiece());
                Marked++;
            }
            Log.Message("[BeskarArmorer] " + Marked + " item defs remember who holds their beskar");
        }
    }

    public class LordJob_BeskarClaim : LordJob
    {
        public const string MemoAttack = "RUT_BeskarAttack", MemoGo = "RUT_BeskarGo";
        private IntVec3 spot;

        public LordJob_BeskarClaim() { }
        public LordJob_BeskarClaim(IntVec3 spot) { this.spot = spot; }

        public override bool AddFleeToil { get { return false; } }

        public override StateGraph CreateGraph()
        {
            StateGraph g = new StateGraph();
            LordToil wait = new LordToil_BeskarDuty(spot, false), attack = new LordToil_BeskarDuty(spot, true);
            LordToil go = new LordToil_ExitMap(LocomotionUrgency.Jog, canDig: true, interruptCurrentJob: true);
            g.AddToil(wait);
            g.AddToil(attack);
            g.AddToil(go);
            Transition toAttack = new Transition(wait, attack);
            toAttack.AddTrigger(new Trigger_Memo(MemoAttack));
            g.AddTransition(toAttack);
            Transition toGo = new Transition(wait, go);
            toGo.AddSource(attack);
            toGo.AddTrigger(new Trigger_Memo(MemoGo));
            g.AddTransition(toGo);
            return g;
        }

        public override void Notify_PawnLost(Pawn p, PawnLostCondition condition)
        {
            RM_BeskarClaim claim = RM_BeskarClaim.Get;
            if (claim == null) return;
            if (condition == PawnLostCondition.ExitedMap) claim.Notify_WentHome(p);
            else if (condition == PawnLostCondition.MadePrisoner) claim.shotAt = true;
        }

        public override void ExposeData() { Scribe_Values.Look(ref spot, "spot"); }
    }

    public class LordToil_BeskarDuty : LordToil
    {
        private readonly IntVec3 spot;
        private readonly bool attack;

        public LordToil_BeskarDuty(IntVec3 spot, bool attack) { this.spot = spot; this.attack = attack; }

        public override IntVec3 FlagLoc { get { return spot; } }
        public override bool AllowSatisfyLongNeeds { get { return false; } }
        public override bool ForceHighStoryDanger { get { return attack; } }

        public override void UpdateAllDuties()
        {
            foreach (Pawn p in lord.ownedPawns.ToList())
            {
                if (p.mindState == null) continue;
                DutyDef want = attack ? ClaimDefOf.RUT_BeskarAssault : ClaimDefOf.RUT_BeskarStandOff;
                if (p.mindState.duty?.def == want) continue;
                p.mindState.duty = new PawnDuty(want, spot) { focusSecond = spot, radius = 20f, wanderRadius = 5f };
                if (attack) p.jobs.EndCurrentJob(JobCondition.InterruptForced);
            }
        }

        public override void Notify_PawnDamaged(Pawn victim, DamageInfo dinfo)
        {
            if (!attack && dinfo.Instigator?.Faction == Faction.OfPlayer && RM_BeskarClaim.Get != null) RM_BeskarClaim.Get.shotAt = true;
        }
    }

    public class JobGiver_TakeBeskarBack : ThinkNode_JobGiver
    {
        protected override Job TryGiveJob(Pawn pawn)
        {
            RM_BeskarClaim claim = RM_BeskarClaim.Get;
            if (claim == null) return null;
            Thing piece = claim.NextPieceFor(pawn, out Thing root);
            if (piece == null) return null;
            Job job = JobMaker.MakeJob(ClaimDefOf.RUT_TakeBeskarBack, piece, IntVec3.Invalid, root);
            job.count = piece.stackCount;
            return job;
        }
    }

    /// <summary>A is the piece, C is what the pawn walks to: the piece, or its wearer, chest or body.</summary>
    public abstract class JobDriver_MoveBeskar : JobDriver
    {
        protected Thing Piece { get { return job.targetA.Thing; } }
        protected Thing Root { get { return job.targetC.Thing; } }

        public override bool TryMakePreToilReservations(bool errorOnFailed) { return Root == pawn || pawn.Reserve(job.targetC, job, 1, -1, null, errorOnFailed); }

        private bool StillThere()
        {
            if (Piece == null || Piece.Destroyed || Root == null || Root.Destroyed) return false;
            if (Root == pawn) return Piece.ParentHolder is IThingHolder h && (h == pawn || h.ParentHolder == pawn);
            return Root.Spawned && ThingOwnerUtility.GetFirstSpawnedParentThing(Piece) == Root;
        }

        protected IEnumerable<Toil> Fetch()
        {
            if (Root != pawn) yield return Toils_Goto.GotoThing(TargetIndex.C, PathEndMode.Touch).FailOn(() => !StillThere());
            Toil wait = Toils_General.Wait(Piece is Apparel a && a.Wearer != null ? 120 : 30);
            if (Root != pawn) wait.WithProgressBarToilDelay(TargetIndex.C);
            yield return wait.FailOn(() => !StillThere());
        }
    }

    /// <summary>The deed of the hand-over: a Jawa carries the piece out and sets it down before them.</summary>
    public class JobDriver_HandOverBeskar : JobDriver_MoveBeskar
    {
        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOn(() => RM_BeskarClaim.Get == null || RM_BeskarClaim.Get.phase != ClaimPhase.Asking);
            foreach (Toil t in Fetch()) yield return t;
            yield return Toils_General.Do(() =>
            {
                if (pawn.carryTracker.CarriedThing != null && pawn.carryTracker.CarriedThing != Piece)
                    pawn.carryTracker.TryDropCarriedThing(pawn.Position, ThingPlaceMode.Near, out _);
                if (pawn.carryTracker.CarriedThing == Piece) return;
                int n = System.Math.Min(Piece.stackCount, pawn.carryTracker.MaxStackSpaceEver(Piece.def));
                Thing load = n < Piece.stackCount ? Piece.SplitOff(System.Math.Max(1, n)) : Piece;      // a great stack goes in several walks
                if (!ClaimPieces.Move(load, pawn.carryTracker.innerContainer))
                {
                    if (!load.Destroyed && !load.Spawned) GenPlace.TryPlaceThing(load, pawn.Position, pawn.Map, ThingPlaceMode.Near);
                    EndJobWith(JobCondition.Incompletable);
                    return;
                }
                job.targetA = load;
            });
            yield return Toils_Goto.GotoCell(TargetIndex.B, PathEndMode.Touch);
            yield return Toils_General.Wait(30);
            yield return Toils_General.Do(() =>
            {
                if (pawn.carryTracker.CarriedThing != null && pawn.carryTracker.TryDropCarriedThing(job.targetB.Cell, ThingPlaceMode.Near, out Thing down))
                    down.SetForbidden(true, false);      // or the next hauler carries it home again
            });
        }
    }

    public class JobDriver_TakeBeskarBack : JobDriver_MoveBeskar
    {
        protected override IEnumerable<Toil> MakeNewToils()
        {
            foreach (Toil t in Fetch()) yield return t;
            yield return Toils_General.Do(() =>
            {
                Thing piece = Piece;
                if (!ClaimPieces.Move(piece, pawn.inventory.innerContainer) && !piece.Destroyed && !piece.Spawned)
                    GenPlace.TryPlaceThing(piece, pawn.Position, pawn.Map, ThingPlaceMode.Near);
            });
        }
    }

    public class ChoiceLetter_BeskarAsked : ChoiceLetter
    {
        private static bool Open { get { return RM_BeskarClaim.Get?.phase == ClaimPhase.Asking; } }

        public override bool CanShowInLetterStack { get { return base.CanShowInLetterStack && Open; } }

        public override IEnumerable<DiaOption> Choices
        {
            get
            {
                if (ArchivedOnly || !Open)
                {
                    yield return Option_Close;
                    yield break;
                }
                RM_BeskarClaim claim = RM_BeskarClaim.Get;
                if (claim.asksWho) yield return new DiaOption("Tell them: \"" + claim.whoHas + "\"") { resolveTree = true, action = () => { RM_BeskarClaim.Get?.Answer(); Find.LetterStack.RemoveLetter(this); } };
                else yield return new DiaOption("Hand it over") { resolveTree = true, action = () => { RM_BeskarClaim.Get?.Agree(); Find.LetterStack.RemoveLetter(this); } };
                yield return new DiaOption(claim.asksWho ? "Refuse to say" : "Refuse") { resolveTree = true, action = () => { RM_BeskarClaim.Get?.Refuse(); Find.LetterStack.RemoveLetter(this); } };
                if (lookTargets.IsValid()) yield return Option_JumpToLocationAndPostpone;
                yield return Option_Postpone;
            }
        }
    }

    public class Alert_BeskarAsked : Alert_Critical
    {
        protected override bool DoMessage { get { return false; } }

        public override AlertReport GetReport()
        {
            RM_BeskarClaim c = RM_BeskarClaim.Get;
            return c == null || c.phase != ClaimPhase.Asking ? AlertReport.Inactive : AlertReport.CulpritsAre(c.group.Where(p => p != null && p.Spawned).ToList());
        }

        public override string GetLabel()
        {
            int left = RM_BeskarClaim.Get?.TicksLeft ?? 0;
            return left > 0 ? "Mandalorians wait: " + (left / (float)GenDate.TicksPerHour).ToString("0.0") + " hours" : "Mandalorians wait no longer";
        }

        public override TaggedString GetExplanation()
        {
            RM_BeskarClaim c = RM_BeskarClaim.Get;
            if (c == null) return "";
            if (c.asksWho)
                return "They want to know who has the beskar now: " + c.named + ".\n\nTell them in their letter, or select a Jawa and right-click one of them. When the time is over, all of them attack.";
            return "They want the beskar that they know of: " + ClaimPieces.Names(c.held) + ".\n\n"
                + "Set it down in front of them and it is even. Select a Jawa and right-click one of them, or open their letter. When the time is over, all of them attack.";
        }
    }

    public class FloatMenuOptionProvider_BeskarHandOver : FloatMenuOptionProvider
    {
        protected override bool Drafted { get { return true; } }
        protected override bool Undrafted { get { return true; } }
        protected override bool Multiselect { get { return true; } }

        protected override FloatMenuOption GetSingleOptionFor(Pawn clickedPawn, FloatMenuContext context)
        {
            RM_BeskarClaim c = RM_BeskarClaim.Get;
            if (c == null || c.phase != ClaimPhase.Asking || !c.group.Contains(clickedPawn)) return null;
            return c.asksWho ? new FloatMenuOption("Tell them who has the beskar: \"" + c.whoHas + "\"", c.Answer) : new FloatMenuOption("Hand over the beskar", c.Agree);
        }
    }

    /// <summary>What a fallen or downed stranger drops lies untouched, also inside a store of the clan.</summary>
    [HarmonyPatch(typeof(Pawn), nameof(Pawn.DropAndForbidEverything))]
    [PatchFeature("A fallen owner's beskar lies untouched", typeof(BeskarArmorerSettings), nameof(BeskarArmorerSettings.claimEnabled))]
    internal static class Patch_Pawn_DropAndForbidEverything
    {
        private static readonly List<Thing> tmp = new List<Thing>();

        internal static void Prefix(Pawn __instance)
        {
            if (__instance.Faction == Faction.OfPlayer) return;
            tmp.Clear();
            ClaimPieces.InHandsOf(__instance, tmp);
            foreach (Thing t in tmp)
            {
                CompBeskarPiece c = ClaimPieces.Mark(t);
                if (c != null && !c.taken) c.fell = true;
            }
        }
    }
}
