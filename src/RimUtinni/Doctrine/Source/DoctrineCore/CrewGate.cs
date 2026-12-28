using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Utinni.Doctrine
{
    /// <summary>
    /// On a QuestScriptDef: the people whom this quest puts into the player's faction are visitors while the quest
    /// runs (they fight beside the clan for a day and leave), so the crew gate lets them stand free until it ends.
    /// </summary>
    public class QuestOfVisitors : DefModExtension
    {
    }

    /// <summary>
    /// The crew gate of the campaign: only Jawas are crew; any other person aboard is a slave. The decision is
    /// Kernel/CrewRule.cs; CrewGatePatches.cs asks it at the place where somebody becomes a member of the player's
    /// faction; this component carries it out, and keeps what a savegame must remember: who is crew, who waits for the
    /// player's answer, and who is the visitor of a quest.
    /// </summary>
    public class CrewGate : GameComponent
    {
        public const string ScenarioDefName = "RUT_Jawa_UtinniStart";
        public const string ClanPeople = "RSW_MandrakeJawa";
        public const string ClanKind = "RUT_Jawa_Colonist";
        public const string AskLetter = "RUT_CrewAsk";

        /// <summary>One day, the time that the base game's wanderer waits for an answer.</summary>
        public const int AskTicks = 60000;
        private const int SweepTicks = 250;

        private static readonly AccessTools.FieldRef<Pawn_GuestTracker, Faction> SlaveFaction =
            AccessTools.FieldRefAccess<Pawn_GuestTracker, Faction>("slaveFactionInt");

        private HashSet<int> crew = new HashSet<int>();
        private bool crewIsCounted;
        private List<Waiting> waiting = new List<Waiting>();
        private List<Visitor> visitors = new List<Visitor>();

        /// <summary>Whom the gate answered for in this tick: the base game's "X joins" letter follows in the same tick.</summary>
        private readonly Dictionary<int, CrewAnswer> answered = new Dictionary<int, CrewAnswer>();
        private int answeredTick = -1;

        public class Waiting : IExposable
        {
            public Pawn pawn;
            public int until;
            public bool asked;

            public void ExposeData()
            {
                Scribe_References.Look(ref pawn, "pawn");
                Scribe_Values.Look(ref until, "until");
                Scribe_Values.Look(ref asked, "asked");
            }
        }

        public class Visitor : IExposable
        {
            public Pawn pawn;
            public Quest quest;

            public void ExposeData()
            {
                Scribe_References.Look(ref pawn, "pawn");
                Scribe_References.Look(ref quest, "quest");
            }
        }

        public CrewGate(Game game)
        {
        }

        public static CrewGate Instance => Current.Game?.GetComponent<CrewGate>();

        // ---- the rule -------------------------------------------------------------------------------------------

        public static CrewRuleState State => CrewRule.State(DoctrineMod.Settings == null || DoctrineMod.Settings.onlyJawasAreCrew,
            Current.ProgramState == ProgramState.Playing && Current.Game != null, IsCampaign(Find.Scenario), JawaDef != null);

        public static bool Holds => State == CrewRuleState.Holds;

        public static void SetEnabled(bool enabled)
        {
            DoctrineMod.Settings.onlyJawasAreCrew = enabled;
            CrewGate gate = Instance;
            if (gate == null) return;
            gate.crewIsCounted = false;
            if (Holds) gate.CountCrew();
        }

        private static XenotypeDef JawaDef => DefDatabase<XenotypeDef>.GetNamedSilentFail(ClanPeople);

        private static bool IsCampaign(Scenario active)
        {
            Scenario ours = DefDatabase<ScenarioDef>.GetNamedSilentFail(ScenarioDefName)?.scenario;
            return active != null && ours != null && (active == ours || active.name == ours.name);
        }

        public static bool IsJawa(Pawn pawn)
        {
            string people = pawn?.genes?.Xenotype?.defName;
            return people == ClanPeople || people == "RSW_RimMandrakeJawa";
        }

        public static bool IsPerson(Pawn pawn)
        {
            return pawn?.RaceProps != null && pawn.RaceProps.Humanlike && pawn.RaceProps.IsFlesh && !pawn.IsSubhuman && pawn.guest != null;
        }

        private CrewPerson Describe(Pawn pawn)
        {
            var p = new CrewPerson { isPerson = IsPerson(pawn) };
            if (!p.isPerson) return p;
            p.isJawa = IsJawa(pawn);
            p.isCrew = crew.Contains(pawn.thingIDNumber);
            p.isBaby = pawn.DevelopmentalStage.Baby();
            p.isVisitor = pawn.IsQuestLodger() || IsVisitor(pawn);
            p.isClanChild = IsClan(pawn.GetMother()) || IsClan(pawn.GetFather());
            return p;
        }

        private bool IsClan(Pawn parent)
        {
            return parent != null && (IsJawa(parent) || crew.Contains(parent.thingIDNumber));
        }

        private bool IsVisitor(Pawn pawn)
        {
            return visitors.Any(v => v.pawn == pawn && v.quest != null && v.quest.State == QuestState.Ongoing);
        }

        /// <summary>May this one live aboard as neither slave nor prisoner? True when the rule does not hold.</summary>
        public static bool MayBeCrew(Pawn pawn, bool forGood = false)
        {
            CrewGate gate = Instance;
            if (gate == null || !Holds) return true;
            CrewPerson p = gate.Describe(pawn);
            if (forGood) p.isVisitor = p.isBaby = false;
            return CrewRule.MayBeCrew(true, p);
        }

        public static CrewAnswer Decide(Pawn pawn, CrewRoute route, bool forGood)
        {
            CrewGate gate = Instance;
            if (gate == null || !Holds) return CrewAnswer.Allow;
            gate.CountCrew(); // before the first tick of a game, nobody is counted yet
            CrewPerson p = gate.Describe(pawn);
            bool prisoner = p.isPerson && pawn.IsPrisonerOfColony;
            return forGood
                ? CrewRule.JoinForGood(true, p, route, prisoner, pawn.Spawned)
                : CrewRule.Join(true, p, route, prisoner, pawn.Spawned);
        }

        // ---- carrying it out ------------------------------------------------------------------------------------

        /// <summary>Makes a slave of a person who is in the player's faction or on the way in. The former faction is the one that a freed slave goes home to.</summary>
        public void Enslave(Pawn pawn, Faction former, string messageKey = "RUT_Doctrine_Crew_CameAsSlave")
        {
            Drop(pawn);
            if (!pawn.IsSlave) pawn.guest.SetGuestStatus(Faction.OfPlayer, GuestStatus.Slave);
            // The base game writes the player as the home of somebody who already stood in the player's faction, and would
            // let that one stay as free crew when set free.
            if (SlaveFaction(pawn.guest) == Faction.OfPlayer)
                SlaveFaction(pawn.guest) = former == Faction.OfPlayer ? null : former;
            Remember(pawn, CrewAnswer.Slave);
            Messages.Message(messageKey.Translate(pawn.Named("PAWN")), pawn, MessageTypeDefOf.NeutralEvent);
        }

        /// <summary>The person stays where they are, free and not of the clan, until the player answers the letter.</summary>
        public void Ask(Pawn pawn)
        {
            Remember(pawn, CrewAnswer.Ask);
            if (waiting.Any(w => w.pawn == pawn)) return;
            if (pawn.guest.HostFaction != null || pawn.IsSlave) pawn.guest.SetGuestStatus(null);
            if (pawn.Faction != null && (pawn.Faction.IsPlayer || pawn.Faction.HostileTo(Faction.OfPlayer))) pawn.SetFaction(null);
            pawn.MapHeld?.designationManager.TryRemoveDesignationOn(pawn, DesignationDefOf.Tame);
            if (pawn.Spawned && !pawn.IsWildMan()) // a wild man goes on living on the map
            {
                pawn.GetLord()?.RemovePawn(pawn);
                LordMaker.MakeNewLord(pawn.Faction, new LordJob_DefendPoint(pawn.Position, 8f, 8f, isCaravanSendable: false, addFleeToil: false),
                    pawn.Map, new[] { pawn });
            }
            waiting.Add(new Waiting { pawn = pawn, until = Find.TickManager.TicksGame + AskTicks });
        }

        public void RefusePrisoner(Pawn pawn)
        {
            Remember(pawn, CrewAnswer.Refuse);
            StopRecruiting(pawn);
            Messages.Message("RUT_Doctrine_Crew_PrisonerRefused".Translate(pawn.Named("PAWN")), pawn, MessageTypeDefOf.NeutralEvent);
        }

        public void TakeAsSlave(Pawn pawn)
        {
            if (!IsWaiting(pawn)) return;
            Enslave(pawn, pawn.Faction);
        }

        public void SendOn(Pawn pawn)
        {
            if (!IsWaiting(pawn)) return;
            Drop(pawn);
            if (!pawn.IsWildMan())
            {
                pawn.GetLord()?.RemovePawn(pawn);
                LordMaker.MakeNewLord(pawn.Faction, new LordJob_ExitMapBest(LocomotionUrgency.Walk, canDig: false, canDefendSelf: true),
                    pawn.Map, new[] { pawn });
            }
            Messages.Message((pawn.IsWildMan() ? "RUT_Doctrine_Crew_WildManStays" : "RUT_Doctrine_Crew_SentOn").Translate(pawn.Named("PAWN")),
                pawn, MessageTypeDefOf.NeutralEvent);
        }

        /// <summary>Does this person still wait for the player's answer? No when they died, left, or were taken in another way.</summary>
        public bool IsWaiting(Pawn pawn)
        {
            return pawn != null && waiting.Any(w => w.pawn == pawn) && !pawn.Dead && pawn.Spawned
                && !pawn.IsPrisoner && !pawn.IsSlave && (pawn.Faction == null || !pawn.Faction.IsPlayer);
        }

        public void MarkVisitor(Pawn pawn, Quest quest)
        {
            if (!IsVisitor(pawn)) visitors.Add(new Visitor { pawn = pawn, quest = quest });
        }

        public static void StopRecruiting(Pawn pawn)
        {
            if (pawn.guest.ExclusiveInteractionMode != null && pawn.guest.ExclusiveInteractionMode.hideIfNotRecruitable)
                pawn.guest.SetExclusiveInteraction(PrisonerInteractionModeDefOf.MaintainOnly);
        }

        /// <summary>The answer that the gate gave for this pawn in this tick, or Allow.</summary>
        public CrewAnswer AnsweredNow(Pawn pawn)
        {
            return answeredTick == Find.TickManager.TicksGame && answered.TryGetValue(pawn.thingIDNumber, out CrewAnswer a) ? a : CrewAnswer.Allow;
        }

        private void Remember(Pawn pawn, CrewAnswer answer)
        {
            if (answeredTick != Find.TickManager.TicksGame) answered.Clear();
            answeredTick = Find.TickManager.TicksGame;
            answered[pawn.thingIDNumber] = answer;
        }

        private void Drop(Pawn pawn)
        {
            waiting.RemoveAll(w => w.pawn == pawn);
        }

        // ---- the game's clock -----------------------------------------------------------------------------------

        public override void StartedNewGame()
        {
            if (Holds) CountCrew();
        }

        public override void LoadedGame()
        {
            if (Holds) CountCrew();
        }

        /// <summary>
        /// Everybody who is free crew when the rule starts to hold stays crew: the founders, and in a savegame from
        /// before the rule each one who joined then.
        /// </summary>
        private void CountCrew()
        {
            if (crewIsCounted) return;
            crewIsCounted = true;
            foreach (Pawn pawn in FreePeople())
                if (!pawn.IsQuestLodger()) crew.Add(pawn.thingIDNumber);
        }

        private static List<Pawn> FreePeople()
        {
            return PawnsFinder.AllMapsCaravansAndTravellingTransporters_Alive_OfPlayerFaction
                .Where(p => IsPerson(p) && !p.IsSlave && !p.IsPrisoner).ToList();
        }

        public override void GameComponentTick()
        {
            if (waiting.Count > 0) TickWaiting();
            if (Find.TickManager.TicksGame % SweepTicks == 0) Sweep();
        }

        private void TickWaiting()
        {
            bool holds = Holds;
            foreach (Waiting w in waiting.ToList())
            {
                if (!IsWaiting(w.pawn))
                {
                    waiting.Remove(w);
                }
                else if (!w.asked)
                {
                    // One tick after the gate's answer: what the game did in the meantime (a slave put back into place) needs no letter.
                    w.asked = true;
                    ChoiceLetter_CrewAsk.Send(w.pawn, AskTicks);
                }
                else if (Find.TickManager.TicksGame >= w.until || !holds)
                {
                    SendOn(w.pawn);
                }
            }
        }

        /// <summary>
        /// The net behind the gate: a free person in the player's faction who may not be crew came by a road that no
        /// patch sees (another mod wrote the faction directly, or a lodger whose quest ended stayed behind).
        /// </summary>
        public void Sweep()
        {
            if (!Holds)
            {
                crewIsCounted = false; // whoever joins while the rule is off is crew when it is on again
                return;
            }
            CountCrew();
            visitors.RemoveAll(v => v.pawn == null || v.quest == null || v.quest.State != QuestState.Ongoing);
            foreach (Pawn pawn in FreePeople())
            {
                CrewPerson p = Describe(pawn);
                switch (CrewRule.Join(true, p, CrewRoute.Other, false, pawn.Spawned))
                {
                    case CrewAnswer.Allow:
                        if (!p.isBaby && !p.isVisitor) crew.Add(pawn.thingIDNumber);
                        break;
                    case CrewAnswer.Ask:
                        Ask(pawn);
                        break;
                    default:
                        Enslave(pawn, null);
                        break;
                }
            }
            foreach (Map map in Find.Maps)
                foreach (Pawn prisoner in map.mapPawns.PrisonersOfColony)
                    if (!MayBeCrew(prisoner)) StopRecruiting(prisoner);
        }

        public override void ExposeData()
        {
            Scribe_Collections.Look(ref crew, "crew", LookMode.Value);
            Scribe_Values.Look(ref crewIsCounted, "crewIsCounted");
            Scribe_Collections.Look(ref waiting, "waiting", LookMode.Deep);
            Scribe_Collections.Look(ref visitors, "visitors", LookMode.Deep);
            if (Scribe.mode != LoadSaveMode.PostLoadInit) return;
            crew = crew ?? new HashSet<int>();
            waiting = waiting ?? new List<Waiting>();
            visitors = visitors ?? new List<Visitor>();
            waiting.RemoveAll(w => w?.pawn == null);
            visitors.RemoveAll(v => v?.pawn == null || v.quest == null);
        }
    }

    /// <summary>A person of another people asks to join: take them as a slave, or send them on.</summary>
    public class ChoiceLetter_CrewAsk : ChoiceLetter
    {
        private Pawn pawn;

        public static void Send(Pawn pawn, int ticks)
        {
            LetterDef def = DefDatabase<LetterDef>.GetNamed(CrewGate.AskLetter);
            var letter = (ChoiceLetter_CrewAsk)LetterMaker.MakeLetter("RUT_Doctrine_Crew_AskLabel".Translate(pawn.Named("PAWN")),
                (pawn.IsWildMan() ? "RUT_Doctrine_Crew_AskTextWildMan" : "RUT_Doctrine_Crew_AskText").Translate(pawn.Named("PAWN")), def, pawn);
            letter.pawn = pawn;
            letter.StartTimeout(ticks);
            Find.LetterStack.ReceiveLetter(letter);
        }

        public Pawn Asker => pawn;

        public override bool CanDismissWithRightClick => false;

        public override bool CanShowInLetterStack => base.CanShowInLetterStack && CrewGate.Instance != null && CrewGate.Instance.IsWaiting(pawn);

        public override IEnumerable<DiaOption> Choices
        {
            get
            {
                if (ArchivedOnly)
                {
                    yield return Option_Close;
                    yield break;
                }
                yield return new DiaOption("RUT_Doctrine_Crew_TakeAsSlave".Translate(pawn.Named("PAWN")))
                {
                    action = () => { CrewGate.Instance.TakeAsSlave(pawn); Find.LetterStack.RemoveLetter(this); },
                    resolveTree = true
                };
                yield return new DiaOption((pawn.IsWildMan() ? "RUT_Doctrine_Crew_LeaveWildMan" : "RUT_Doctrine_Crew_SendOn").Translate(pawn.Named("PAWN")))
                {
                    action = () => { CrewGate.Instance.SendOn(pawn); Find.LetterStack.RemoveLetter(this); },
                    resolveTree = true
                };
                if (lookTargets.IsValid()) yield return Option_JumpToLocationAndPostpone;
                yield return Option_Postpone;
            }
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_References.Look(ref pawn, "pawn");
        }
    }
}
