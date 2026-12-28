using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using RimWorld.QuestGen;
using Verse;

namespace RimMandrake.Utinni.Doctrine
{
    /// <summary>
    /// Where the crew gate meets the base game. The gate itself is Pawn.SetFaction (and RecruitUtility.Recruit, which
    /// makes a lodger crew without a change of faction). The other patches tell the gate how a person came, or make the
    /// base game's words true: no "recruit" for a prisoner, no letter that says "joins" about a slave.
    /// </summary>
    public static class CrewGatePatches
    {
        /// <summary>The patches that did not find their place in the game. Read by the live proof.</summary>
        public static readonly List<string> Missing = new List<string>();

        public static void Apply(Harmony harmony)
        {
            // how a person comes
            Patch(harmony, "Quest.Notify_SignalReceived", AccessTools.Method(typeof(Quest), nameof(Quest.Notify_SignalReceived)),
                prefix: nameof(QuestSignal_Prefix), finalizer: nameof(QuestSignal_Finalizer));
            Patch(harmony, "Pawn_GuestTracker.SetGuestStatus", AccessTools.Method(typeof(Pawn_GuestTracker), nameof(Pawn_GuestTracker.SetGuestStatus)),
                prefix: nameof(SetGuestStatus_Prefix), finalizer: nameof(SetGuestStatus_Finalizer));
            Patch(harmony, "Pawn.PreTraded", AccessTools.Method(typeof(Pawn), nameof(Pawn.PreTraded)), prefix: nameof(PreTraded_Prefix), finalizer: nameof(RestoreTradeStatus));

            // the gate
            Patch(harmony, "Pawn.SetFaction", AccessTools.Method(typeof(Pawn), nameof(Pawn.SetFaction)),
                prefix: nameof(SetFaction_Prefix), postfix: nameof(SetFaction_Postfix));
            Patch(harmony, "InteractionWorker_RecruitAttempt.DoRecruit", AccessTools.GetDeclaredMethods(typeof(InteractionWorker_RecruitAttempt))
                .FirstOrDefault(m => m.Name == "DoRecruit" && m.GetParameters().Any(p => p.IsOut)), prefix: nameof(DoRecruit_Prefix));
            Patch(harmony, "RecruitUtility.Recruit", AccessTools.Method(typeof(RecruitUtility), nameof(RecruitUtility.Recruit)),
                prefix: nameof(Recruit_Prefix), postfix: nameof(Recruit_Postfix), finalizer: nameof(Recruit_Finalizer));
            Patch(harmony, "PawnGenerator.GeneratePawn", AccessTools.Method(typeof(PawnGenerator), nameof(PawnGenerator.GeneratePawn),
                new[] { typeof(PawnGenerationRequest) }), prefix: nameof(GeneratePawn_Prefix));
            Patch(harmony, "LifeStageWorker_HumanlikeChild.Notify_LifeStageStarted", AccessTools.Method(typeof(LifeStageWorker_HumanlikeChild),
                nameof(LifeStageWorker.Notify_LifeStageStarted)), prefix: nameof(BecameChild_Prefix));

            // a freed slave goes home
            Patch(harmony, "GenGuest.ShouldStayOnMapOnRelease", AccessTools.Method(typeof(GenGuest), "ShouldStayOnMapOnRelease"),
                postfix: nameof(ShouldStay_Postfix));

            // the words
            Patch(harmony, "ITab_Pawn_Visitor.DoPrisonerTab", AccessTools.Method(typeof(ITab_Pawn_Visitor), "DoPrisonerTab"),
                prefix: nameof(DoPrisonerTab_Prefix));
            Patch(harmony, "ITab_Pawn_Visitor.CanUsePrisonerInteractionMode", PrisonerModeFilter(), postfix: nameof(CanUseMode_Postfix));
            Patch(harmony, "LetterStack.ReceiveLetter", AccessTools.Method(typeof(LetterStack), nameof(LetterStack.ReceiveLetter),
                new[] { typeof(Letter), typeof(string), typeof(int), typeof(bool) }), prefix: nameof(ReceiveLetter_Prefix));
            Patch(harmony, "ChoiceLetter_AcceptJoiner.Choices", AccessTools.PropertyGetter(typeof(ChoiceLetter_AcceptJoiner), "Choices"),
                postfix: nameof(JoinerChoices_Postfix));
            Patch(harmony, "ChoiceLetter_AcceptVisitors.Choices", AccessTools.PropertyGetter(typeof(ChoiceLetter_AcceptVisitors), "Choices"),
                postfix: nameof(JoinerChoices_Postfix));
            Patch(harmony, "ChoiceLetter_BabyToChild.Choices", AccessTools.PropertyGetter(typeof(ChoiceLetter_BabyToChild), "Choices"),
                postfix: nameof(ChildChoices_Postfix));
            Patch(harmony, "QuestGen.Generate", AccessTools.Method(typeof(QuestGen), nameof(QuestGen.Generate),
                new[] { typeof(QuestScriptDef), typeof(Slate) }), postfix: nameof(QuestGenerated_Postfix));
            Patch(harmony, "TransferableUIUtility.DrawCaptiveTradeInfo", AccessTools.Method(typeof(TransferableUIUtility), nameof(TransferableUIUtility.DrawCaptiveTradeInfo)),
                prefix: nameof(PreviewTrade_Prefix), finalizer: nameof(RestoreTradeStatus));
            Patch(harmony, "Tradeable.InitPriceDataIfNeeded", AccessTools.Method(typeof(Tradeable), "InitPriceDataIfNeeded"),
                prefix: nameof(PriceTrade_Prefix), finalizer: nameof(RestoreTradeStatus));
        }

        private static void Patch(Harmony harmony, string what, MethodBase target, string prefix = null, string postfix = null, string finalizer = null)
        {
            try
            {
                if (target == null) throw new MissingMethodException(what);
                harmony.Patch(target, Of(prefix), Of(postfix), null, Of(finalizer));
            }
            catch (Exception ex)
            {
                Missing.Add(what);
                Log.Error("[RimMandrake.Utinni.Doctrine] The crew gate could not patch " + what + ": " + ex.Message);
            }
        }

        private static HarmonyMethod Of(string name)
        {
            return name == null ? null : new HarmonyMethod(typeof(CrewGatePatches), name);
        }

        /// <summary>The filter of the prisoner tab's list is a local function; the compiler keeps its name inside the generated one.</summary>
        private static MethodBase PrisonerModeFilter()
        {
            return typeof(ITab_Pawn_Visitor).GetNestedTypes(AccessTools.all).Concat(new[] { typeof(ITab_Pawn_Visitor) })
                .SelectMany(t => t.GetMethods(AccessTools.allDeclared)).FirstOrDefault(m => m.Name.Contains("CanUsePrisonerInteractionMode"));
        }

        // ---- how a person comes ---------------------------------------------------------------------------------

        private static readonly List<Quest> questsActing = new List<Quest>();
        private static int enslaving;

        /// <summary>The person whom RecruitUtility.Recruit is turning into a slave now: its own SetFaction must not decide again.</summary>
        private static Pawn recruitedAsSlave;

        public static void QuestSignal_Prefix(Quest __instance)
        {
            questsActing.Add(__instance);
        }

        public static void QuestSignal_Finalizer()
        {
            questsActing.RemoveAt(questsActing.Count - 1);
        }

        public static void SetGuestStatus_Prefix(Faction newHost, GuestStatus guestStatus, out bool __state)
        {
            __state = guestStatus == GuestStatus.Slave && newHost != null && newHost.IsPlayer;
            if (__state) enslaving++;
        }

        public static void SetGuestStatus_Finalizer(bool __state)
        {
            if (__state) enslaving--;
        }

        private static CrewRoute Route(CrewRoute other)
        {
            if (enslaving > 0) return CrewRoute.Enslaving;
            return questsActing.Count > 0 ? CrewRoute.Quest : other;
        }

        // ---- the gate -------------------------------------------------------------------------------------------

        public class Joined
        {
            public Faction former;
        }

        public static bool SetFaction_Prefix(Pawn __instance, Faction newFaction, out Joined __state)
        {
            __state = null;
            if (newFaction == null || !newFaction.IsPlayer || newFaction == __instance.Faction || !CrewGate.IsPerson(__instance)) return true;
            CrewAnswer answer;
            if (__instance == recruitedAsSlave)
            {
                answer = CrewAnswer.Slave;
            }
            else
            {
                if (enslaving == 0 && questsActing.Count > 0 && CrewGate.Holds
                    && questsActing[questsActing.Count - 1].root?.GetModExtension<QuestOfVisitors>() != null)
                    CrewGate.Instance.MarkVisitor(__instance, questsActing[questsActing.Count - 1]);
                answer = CrewGate.Decide(__instance, Route(CrewRoute.Other), forGood: false);
            }
            if (answer == CrewAnswer.Slave)
            {
                __state = new Joined { former = __instance.Faction };
                return true;
            }
            if (answer != CrewAnswer.Ask) return true;
            CrewGate.Instance.Ask(__instance);
            return false;
        }

        public static void SetFaction_Postfix(Pawn __instance, Joined __state)
        {
            if (__state != null && __instance.Faction != null && __instance.Faction.IsPlayer) CrewGate.Instance.Enslave(__instance, __state.former);
        }

        /// <summary>The base game's recruiting. False when the person does not join: the gate gave the player the reason.</summary>
        private static bool MayRecruit(Pawn pawn, Faction faction, out CrewAnswer answer)
        {
            answer = CrewAnswer.Allow;
            if (faction == null || !faction.IsPlayer || !CrewGate.IsPerson(pawn)) return true;
            // a rescue that a quest asked for hands the person over, like any other quest
            bool rescuedForQuest = !pawn.IsPrisoner && !pawn.IsWildMan() && !pawn.questTags.NullOrEmpty();
            answer = CrewGate.Decide(pawn, Route(rescuedForQuest ? CrewRoute.Quest : CrewRoute.Recruit), forGood: true);
            if (answer == CrewAnswer.Ask) CrewGate.Instance.Ask(pawn);
            if (answer == CrewAnswer.Refuse) CrewGate.Instance.RefusePrisoner(pawn);
            return answer == CrewAnswer.Allow || answer == CrewAnswer.Slave;
        }

        public static bool DoRecruit_Prefix(Pawn recruiter, Pawn recruitee)
        {
            return MayRecruit(recruitee, recruiter?.Faction ?? Faction.OfPlayer, out _);
        }

        public static bool Recruit_Prefix(Pawn pawn, Faction faction, out Joined __state)
        {
            __state = null;
            if (!MayRecruit(pawn, faction, out CrewAnswer answer)) return false;
            if (answer != CrewAnswer.Slave) return true;
            __state = new Joined { former = pawn.Faction };
            recruitedAsSlave = pawn;
            return true;
        }

        /// <summary>A lodger stands in the player's faction already, so Recruit changes no faction and SetFaction's gate saw nothing.</summary>
        public static void Recruit_Postfix(Pawn pawn, Joined __state)
        {
            if (__state != null && !pawn.IsSlave) CrewGate.Instance.Enslave(pawn, __state.former);
        }

        public static void Recruit_Finalizer()
        {
            recruitedAsSlave = null;
        }

        /// <summary>
        /// The man in black, the new wanderers after a lost colony and anybody else whom the game makes straight into the
        /// player's faction: nobody joins there, so they are made Jawas. A maker that names a people is obeyed.
        /// </summary>
        public static void GeneratePawn_Prefix(ref PawnGenerationRequest request)
        {
            if (request.Faction == null || !request.Faction.IsPlayer || request.KindDef == null || !CrewGate.Holds) return;
            if (!CrewRule.MakeAsJawa(true, request.KindDef.race == ThingDefOf.Human, request.AllowedDevelopmentalStages.Newborn(),
                    request.ForcedXenotype != null || request.ForcedCustomXenotype != null || request.ForcedMutant != null)) return;
            PawnKindDef clanKind = DefDatabase<PawnKindDef>.GetNamedSilentFail(CrewGate.ClanKind);
            if (clanKind != null && request.KindDef == request.Faction.def.basicMemberKind) request.KindDef = clanKind;
            request.ForcedXenotype = DefDatabase<XenotypeDef>.GetNamed(CrewGate.ClanPeople);
            request.ForceGenerateNewPawn = true;
        }

        /// <summary>A baby of another people is nobody's crew and nobody's slave; when it becomes a child, the rule holds for it.</summary>
        public static void BecameChild_Prefix(Pawn pawn, LifeStageDef previousLifeStage)
        {
            if (Current.ProgramState != ProgramState.Playing || previousLifeStage == null || !previousLifeStage.developmentalStage.Baby()) return;
            if (pawn.Faction == null || !pawn.Faction.IsPlayer || !CrewGate.IsPerson(pawn) || pawn.IsSlave || pawn.IsPrisoner) return;
            if (!CrewGate.MayBeCrew(pawn, forGood: true)) CrewGate.Instance.Enslave(pawn, null, "RUT_Doctrine_Crew_GrownAsSlave");
        }

        // ---- a freed slave goes home ----------------------------------------------------------------------------

        public static void ShouldStay_Postfix(Pawn pawn, ref bool __result)
        {
            if (!CrewGate.IsPerson(pawn) || pawn.IsWildMan() || !pawn.IsSlaveOfColony || CrewGate.MayBeCrew(pawn, forGood: true)) return;
            __result = false;
            Messages.Message("RUT_Doctrine_Crew_FreedGoesHome".Translate(pawn.Named("PAWN")), pawn, MessageTypeDefOf.NeutralEvent);
        }

        // ---- trade ----------------------------------------------------------------------------------------------

        public static void PreviewTrade_Prefix(Transferable trad, out (Pawn_GuestTracker guest, JoinStatus original) __state)
        {
            __state = OverrideTradeStatus((trad as Tradeable)?.FirstThingTrader as Pawn);
        }

        public static void PriceTrade_Prefix(Tradeable __instance, out (Pawn_GuestTracker guest, JoinStatus original) __state)
        {
            __state = OverrideTradeStatus(__instance.FirstThingTrader as Pawn);
        }

        public static void PreTraded_Prefix(Pawn __instance, TradeAction action, out (Pawn_GuestTracker guest, JoinStatus original) __state)
        {
            __state = action == TradeAction.PlayerBuys ? OverrideTradeStatus(__instance) : default;
        }

        private static (Pawn_GuestTracker guest, JoinStatus original) OverrideTradeStatus(Pawn pawn)
        {
            if (!CrewGate.Holds || !CrewGate.IsPerson(pawn) || CrewGate.MayBeCrew(pawn, forGood: true)
                || pawn.guest.joinStatus == JoinStatus.JoinAsSlave) return default;
            JoinStatus original = pawn.guest.joinStatus;
            pawn.guest.joinStatus = JoinStatus.JoinAsSlave;
            return (pawn.guest, original);
        }

        public static void RestoreTradeStatus((Pawn_GuestTracker guest, JoinStatus original) __state)
        {
            if (__state.guest != null) __state.guest.joinStatus = __state.original;
        }

        // ---- the words ------------------------------------------------------------------------------------------

        public static void DoPrisonerTab_Prefix(Listing_Standard listing)
        {
            if (!(Find.Selector.SingleSelectedThing is Pawn pawn) || CrewGate.MayBeCrew(pawn)) return;
            CrewGate.StopRecruiting(pawn);
            listing.Label("RUT_Doctrine_Crew_PrisonerLine".Translate());
            listing.Gap(6f);
        }

        public static void CanUseMode_Postfix(Pawn pawn, PrisonerInteractionModeDef mode, ref bool __result)
        {
            if (__result && mode.hideIfNotRecruitable && !CrewGate.MayBeCrew(pawn)) __result = false;
        }

        public static bool ReceiveLetter_Prefix(Letter let)
        {
            if (!(let is ChoiceLetter letter) || let is ChoiceLetter_CrewAsk || !CrewGate.Holds) return true;
            List<Pawn> offered = Offered(letter);
            if (offered != null)
            {
                foreach (Pawn pawn in offered) Append(letter, "RUT_Doctrine_Crew_OfferReason", pawn);
                return true;
            }
            if (letter.def != LetterDefOf.PositiveEvent || letter.lookTargets?.targets == null) return true;
            foreach (Pawn pawn in letter.lookTargets.targets.Select(t => t.Thing).OfType<Pawn>())
            {
                CrewAnswer answer = CrewGate.Instance.AnsweredNow(pawn);
                if (answer == CrewAnswer.Ask) return false; // the base game says "joins"; the gate's own letter asks
                if (answer == CrewAnswer.Slave) Append(letter, "RUT_Doctrine_Crew_CameAsSlave", pawn);
            }
            return true;
        }

        private static void Append(ChoiceLetter letter, string key, Pawn pawn)
        {
            TaggedString reason = key.Translate(pawn.Named("PAWN"));
            if (!letter.Text.Resolve().Contains(reason.Resolve())) letter.Text += "\n\n" + reason;
        }

        /// <summary>The people of another people whom the player can accept in this letter; null when the letter offers nobody.</summary>
        private static List<Pawn> Offered(ChoiceLetter letter)
        {
            List<Pawn> offered = null;
            if (letter is ChoiceLetter_AcceptVisitors visitors) offered = visitors.pawns;
            else if (letter is ChoiceLetter_AcceptJoiner && letter.quest != null) offered = Joiners(letter.quest);
            return offered?.Where(p => CrewGate.IsPerson(p) && !CrewGate.MayBeCrew(p, forGood: true)).Distinct().ToList();
        }

        public static IEnumerable<DiaOption> JoinerChoices_Postfix(IEnumerable<DiaOption> __result, ChoiceLetter __instance)
        {
            List<DiaOption> options = __result.ToList();
            List<Pawn> offered = Offered(__instance);
            if (!__instance.ArchivedOnly && !offered.NullOrEmpty() && options.Count > 1)
            {
                options[0].SetText("RUT_Doctrine_Crew_TakeAsSlave".Translate(offered[0].Named("PAWN")));
                options[1].SetText("RUT_Doctrine_Crew_SendOn".Translate(offered[0].Named("PAWN")));
            }
            return options;
        }

        /// <summary>The letter "X became a child" offers to free a child that was born a slave: a child of another people cannot be crew.</summary>
        public static IEnumerable<DiaOption> ChildChoices_Postfix(IEnumerable<DiaOption> __result, ChoiceLetter __instance)
        {
            List<DiaOption> options = __result.ToList();
            if (!__instance.ArchivedOnly && options.Count > 1 && __instance.lookTargets.TryGetPrimaryTarget().Thing is Pawn child
                && child.IsSlaveOfColony && !CrewGate.MayBeCrew(child, forGood: true))
                options[0].Disable("RUT_Doctrine_Crew_ChildReason".Translate(child.Named("PAWN")));
            return options;
        }

        public static void QuestGenerated_Postfix(Quest __result)
        {
            if (__result == null || !CrewGate.Holds) return;
            List<Pawn> people = Joiners(__result).Where(p => CrewGate.IsPerson(p) && !CrewGate.MayBeCrew(p)).ToList();
            foreach (Pawn pawn in people)
                __result.description += "\n\n" + "RUT_Doctrine_Crew_QuestReason".Translate(pawn.Named("PAWN"));
        }

        /// <summary>Everybody whom a quest hands to the player for good: rewards, wanderers, and the ones to be rescued from its site.</summary>
        public static List<Pawn> Joiners(Quest quest)
        {
            var found = new List<Pawn>();
            if (quest.root?.GetModExtension<QuestOfVisitors>() != null) return found;
            var lodgers = new HashSet<Pawn>();
            foreach (QuestPart part in quest.PartsListForReading)
            {
                switch (part)
                {
                    case QuestPart_ExtraFaction extra: lodgers.UnionWith(extra.affectedPawns); break;
                    case QuestPart_PawnsArrive arrive when arrive.joinPlayer: found.AddRange(arrive.pawns); break;
                    case QuestPart_DropPods drop when drop.joinPlayer: found.AddRange(drop.Things.OfType<Pawn>()); break;
                    case QuestPart_GiveNearPawn near when near.joinPlayer: found.AddRange(near.Things.OfType<Pawn>()); break;
                    case QuestPart_GiveToCaravan caravan: found.AddRange(caravan.Things.OfType<Pawn>()); break;
                    case QuestPart_JoinPlayer join when join.joinPlayer: found.AddRange(join.pawns); break;
                    case QuestPart_SetFaction set when set.faction != null && set.faction.IsPlayer: found.AddRange(set.things.OfType<Pawn>()); break;
                    case QuestPart_SpawnWorldObject spawn when spawn.worldObject is Site site:
                        found.AddRange(site.parts.Where(p => p.things != null).SelectMany(p => p.things).OfType<Pawn>());
                        break;
                }
            }
            return found.Where(p => p != null && !lodgers.Contains(p)).Distinct().ToList();
        }
    }
}
