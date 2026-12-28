using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using RimWorld;
using RimWorld.QuestGen;
using Verse;
using Verse.AI.Group;

namespace RimMandrake.Utinni.Doctrine
{
    /// <summary>
    /// The live proof of the crew gate, one way of joining per method, called over the bridge (live_crew_gate.py).
    /// Each method uses the base game's own road (its recruiting, its quest, its trade), and answers "PASS name | what
    /// was read" or "FAIL name | what was read". Nothing in the game calls this class.
    /// </summary>
    public static class CrewGateProof
    {
        private static readonly List<string> bad = new List<string>();
        private static readonly List<string> read = new List<string>();

        private static Faction Clan => Faction.OfPlayer;
        private static CrewGate Gate => CrewGate.Instance;
        private static XenotypeDef Jawa => DefDatabase<XenotypeDef>.GetNamed(CrewGate.ClanPeople);
        private static XenotypeDef Stranger => DefDatabase<XenotypeDef>.GetNamedSilentFail("RSW_RimMandrakeWookiee") ?? XenotypeDefOf.Baseliner;

        private static string Do(string name, Action scene)
        {
            bad.Clear();
            read.Clear();
            try { scene(); }
            catch (Exception ex) { bad.Add("threw " + ex); }
            return (bad.Count == 0 ? "PASS " : "FAIL ") + name + " | " + string.Join("; ", bad.Concat(read));
        }

        private static void Want(bool ok, string what)
        {
            (ok ? read : bad).Add((ok ? "" : "NOT: ") + what);
        }

        private static bool IsCrew(Pawn p) { return p.Faction == Clan && !p.IsSlave && !p.IsPrisoner; }
        private static bool IsClanSlave(Pawn p) { return p.IsSlaveOfColony; }

        private static Pawn Make(XenotypeDef people, Faction faction = null, PawnKindDef kind = null, bool spawn = true)
        {
            Pawn p = PawnGenerator.GeneratePawn(Request(people, faction, kind));
            if (spawn) Put(p);
            return p;
        }

        private static PawnGenerationRequest Request(XenotypeDef people, Faction faction = null, PawnKindDef kind = null)
        {
            return new PawnGenerationRequest(kind ?? PawnKindDefOf.Villager, faction, PawnGenerationContext.NonPlayer, forceGenerateNewPawn: true,
                canGeneratePawnRelations: false, allowFood: false, forcedXenotype: people);
        }

        private static void Put(Pawn p)
        {
            Map map = Find.CurrentMap;
            IntVec3 cell = CellFinder.RandomClosewalkCellNear(map.Center, map, 12);
            GenSpawn.Spawn(p, cell, map);
        }

        private static Pawn Warden()
        {
            return Find.CurrentMap.mapPawns.FreeColonistsSpawned.First(p => !p.Downed);
        }

        private static List<Letter> LettersAbout(Pawn p)
        {
            return Find.LetterStack.LettersListForReading.Where(l => l.lookTargets?.targets != null && l.lookTargets.targets.Any(t => t.Thing == p)).ToList();
        }

        private static string Text(DiaOption option)
        {
            return (string)AccessTools.Field(typeof(DiaOption), "text").GetValue(option);
        }

        private static void Pick(ChoiceLetter letter, int option)
        {
            DiaOption o = letter.Choices.ElementAt(option);
            read.Add("picked \"" + Text(o) + "\"");
            o.action();
        }

        private static ChoiceLetter_CrewAsk AskAbout(Pawn p)
        {
            Gate.GameComponentTick(); // the letter comes one tick after the gate's answer
            return Find.LetterStack.LettersListForReading.OfType<ChoiceLetter_CrewAsk>().FirstOrDefault(l => l.Asker == p);
        }

        private static void WantAsk(Pawn p, string who)
        {
            Want(p.Faction != Clan && !p.IsPrisoner, who + " is not in the clan");
            Want(!LettersAbout(p).Any(l => !(l is ChoiceLetter_CrewAsk)), "no letter says that " + who + " joins");
            ChoiceLetter_CrewAsk ask = AskAbout(p);
            Want(ask != null, "a letter asks the player");
            if (ask != null) read.Add("letter \"" + ask.Label + "\": " + ask.Text.Resolve().Replace("\n", " "));
        }

        // ---- the scenes -----------------------------------------------------------------------------------------

        /// <summary>A debug quick start is not the campaign: gives the running game the campaign's scenario.</summary>
        public static string Setup()
        {
            return Do("setup", () =>
            {
                CrewRuleState before = CrewGate.State;
                for (int i = 0; i < 2; i++) Make(Stranger, Clan); // the quick start can be without colonists: two who are crew from before the rule
                Current.Game.Scenario = DefDatabase<ScenarioDef>.GetNamed(CrewGate.ScenarioDefName).scenario;
                Want(before != CrewRuleState.Holds, "before the campaign's scenario the rule reads " + before);
                Want(CrewGate.Holds, "in the campaign the rule holds");
                Want(CrewGatePatches.Missing.Count == 0, "every patch found its place" + string.Concat(CrewGatePatches.Missing.Select(m => " MISSING " + m)));
                List<Pawn> founders = Find.CurrentMap.mapPawns.FreeColonistsSpawned.ToList();
                Gate.Sweep();
                Want(founders.Count > 0 && founders.All(IsCrew), founders.Count + " people who were crew before stay crew");
            });
        }

        public static string Prisoner()
        {
            return Do("prisoner", () =>
            {
                Pawn p = Make(Stranger);
                p.guest.CapturedBy(Clan);
                p.guest.SetExclusiveInteraction(PrisonerInteractionModeDefOf.AttemptRecruit);
                InteractionWorker_RecruitAttempt.DoRecruit(Warden(), p);
                Want(p.IsPrisonerOfColony && p.Faction != Clan, "a recruited prisoner stays a prisoner");
                Want(p.guest.ExclusiveInteractionMode == PrisonerInteractionModeDefOf.MaintainOnly, "the wardens stop recruiting");
                read.Add("shows: " + LastMessage());
                MethodInfo filter = PrisonerTabFilter();
                Want(FilterHasCrewGate(filter), "the prisoner tab's actual filter has the gate patch");
                var tab = new ITab_Pawn_Prisoner();
                object filterOwner = filter.DeclaringType == typeof(ITab_Pawn_Visitor)
                    ? (object)tab : Activator.CreateInstance(filter.DeclaringType, nonPublic: true);
                AccessTools.Field(filter.DeclaringType, "<>4__this")?.SetValue(filterOwner, tab);
                AccessTools.Field(typeof(Pawn_GuestTracker), "recruitable").SetValue(p.guest, true);
                List<string> allowed = DefDatabase<PrisonerInteractionModeDef>.AllDefs
                    .Where(mode => (bool)filter.Invoke(filterOwner, new object[] { p, mode }))
                    .Select(mode => mode.defName).ToList();
                Want(!allowed.Contains("AttemptRecruit") && !allowed.Contains("ReduceResistance") && allowed.Contains("Release") && allowed.Contains("Enslave"),
                    "the prisoner tab offers " + string.Join(",", allowed));
                Want(GenGuest.TryEnslavePrisoner(Warden(), p) && IsClanSlave(p), "the prisoner can be enslaved");
                Pawn jawa = Make(Jawa);
                jawa.guest.CapturedBy(Clan);
                InteractionWorker_RecruitAttempt.DoRecruit(Warden(), jawa);
                Want(IsCrew(jawa), "a Jawa prisoner is recruited");
            });
        }

        // Follow the delegates DoPrisonerTab actually passes to its mode queries.
        private static MethodInfo PrisonerTabFilter()
        {
            MethodInfo tab = AccessTools.Method(typeof(ITab_Pawn_Visitor), "DoPrisonerTab");
            return PatchProcessor.GetOriginalInstructions(tab)
                .Where(i => i.opcode == OpCodes.Ldftn)
                .Select(i => i.operand).OfType<MethodInfo>()
                .Where(m => m.ReturnType == typeof(bool))
                .SelectMany(m => PatchProcessor.GetOriginalInstructions(m))
                .Select(i => i.operand).OfType<MethodInfo>()
                .Where(m => m.Name.Contains("CanUsePrisonerInteractionMode"))
                .Distinct().Single();
        }

        private static bool FilterHasCrewGate(MethodInfo filter)
        {
            MethodInfo postfix = AccessTools.Method(typeof(CrewGatePatches), nameof(CrewGatePatches.CanUseMode_Postfix));
            return Harmony.GetPatchInfo(filter)?.Postfixes.Any(p => p.PatchMethod == postfix) == true;
        }

        public static string FreedSlave()
        {
            return Do("freed_slave", () =>
            {
                Pawn p = Make(Stranger);
                p.guest.SetGuestStatus(Clan, GuestStatus.Slave);
                Want(IsClanSlave(p), "a slave of the clan");
                GenGuest.EmancipateSlave(Warden(), p);
                Want(p.CurJob != null && p.CurJob.exitMapOnArrival, "a freed slave walks off the map");
                Gate.Sweep();
                Want(!IsCrew(p), "a freed slave is not crew on the way out");
                freed = p;
                Pawn jawa = Make(Jawa);
                jawa.guest.SetGuestStatus(Clan, GuestStatus.Slave);
                GenGuest.EmancipateSlave(Warden(), jawa);
                Want(IsCrew(jawa), "a freed Jawa stays as crew");
            });
        }

        private static Pawn freed;

        /// <summary>After some game time: the freed slave has left the map and belongs to nobody of the clan.</summary>
        public static string FreedSlaveLeft()
        {
            return Do("freed_slave_left", () => Want(freed != null && !freed.Spawned && freed.Faction != Clan,
                "the freed slave left the map; faction now " + (freed?.Faction?.Name ?? "none") + (freed != null && freed.Spawned ? " at " + freed.Position + " doing " + freed.CurJob : "")));
        }

        private static ChoiceLetter_AcceptJoiner Wanderer(XenotypeDef people, out Quest quest, out Pawn pawn)
        {
            var slate = new Slate();
            slate.Set("map", Find.CurrentMap);
            slate.Set("overridePawnGenParams", Request(people));
            quest = QuestUtility.GenerateQuestAndMakeAvailable(DefDatabase<QuestScriptDef>.GetNamed("WandererJoins"), slate);
            Quest q = quest;
            pawn = CrewGatePatches.Joiners(quest).Single();
            return Find.LetterStack.LettersListForReading.OfType<ChoiceLetter_AcceptJoiner>().Last(l => l.quest == q);
        }

        public static string WandererAccepted()
        {
            return Do("wanderer", () =>
            {
                ChoiceLetter_AcceptJoiner letter = Wanderer(Stranger, out Quest quest, out Pawn p);
                Want(letter.Text.Resolve().Contains("only Jawas are crew"), "the letter gives the reason");
                Want(quest.description.Resolve().Contains("as a slave"), "the quest's text says \"" + quest.description.Resolve().Split('\n').Last() + "\"");
                read.Add("answers: " + string.Join(" / ", letter.Choices.Take(2).Select(Text)));
                Pick(letter, 0);
                Want(IsClanSlave(p) && p.Spawned, "the accepted wanderer arrives as a slave");
                Want(quest.State == QuestState.EndedSuccess, "the quest ended: " + quest.State);
                foreach (ChoiceLetter l in LettersAbout(p).OfType<ChoiceLetter>())
                    Want(l.Text.Resolve().Contains("as a slave"), "letter \"" + l.Label + "\" says that they come as a slave");
                ChoiceLetter_AcceptJoiner second = Wanderer(Stranger, out Quest quest2, out Pawn p2);
                Pick(second, 1);
                Want(!p2.Spawned && p2.Faction != Clan && quest2.State == QuestState.EndedFailed, "the wanderer who was sent on never came: " + quest2.State);
                ChoiceLetter_AcceptJoiner third = Wanderer(Jawa, out Quest quest3, out Pawn p3);
                Want(!third.Text.Resolve().Contains("only Jawas are crew"), "a Jawa's letter is the base game's: " + string.Join(" / ", third.Choices.Take(2).Select(Text)));
                Pick(third, 0);
                Want(IsCrew(p3) && p3.Spawned, "a Jawa wanderer joins as crew");
            });
        }

        /// <summary>The base game lets about half of the rescued strangers ask to stay, by their number: finds one who would.</summary>
        private static Pawn Rescued(XenotypeDef people)
        {
            for (int i = 0; i < 60; i++)
            {
                Pawn p = Make(people, spawn: false);
                if (Rand.ValueSeeded(p.thingIDNumber ^ 0x88F8E4) >= 0.5f) continue;
                Put(p);
                p.guest.SetGuestStatus(Clan);
                AccessTools.Method(typeof(Pawn_GuestTracker), "Notify_PawnUndowned").Invoke(p.guest, null);
                return p;
            }
            throw new Exception("no stranger of 60 would stay");
        }

        public static string FallenStranger()
        {
            return Do("fallen_stranger", () =>
            {
                Pawn p = Rescued(Stranger);
                WantAsk(p, "the healed stranger");
                Want(p.GetLord() != null, "the stranger waits near the place");
                Pick(AskAbout(p), 0);
                Want(IsClanSlave(p), "taken as a slave");
                Pawn q = Rescued(Stranger);
                Want(AskAbout(q) != null, "a second stranger asks");
                Pick(AskAbout(q), 1);
                Want(q.GetLord()?.LordJob is LordJob_ExitMapBest && q.Faction != Clan, "sent on: walks off the map; shows: " + LastMessage());
                Pawn jawa = Rescued(Jawa);
                Want(IsCrew(jawa), "a healed Jawa joins");
            });
        }

        public static string WildMan()
        {
            return Do("wild_man", () =>
            {
                Pawn p = Make(Stranger, kind: PawnKindDefOf.WildMan);
                InteractionWorker_RecruitAttempt.DoRecruit(Warden(), p);
                WantAsk(p, "the wild man");
                Pick(AskAbout(p), 0);
                Want(IsClanSlave(p) && !p.IsWildMan(), "taken as a slave, wild no more");
                Pawn q = Make(Stranger, kind: PawnKindDefOf.WildMan);
                InteractionWorker_RecruitAttempt.DoRecruit(Warden(), q);
                Pick(AskAbout(q), 1);
                Want(q.IsWildMan() && q.Spawned && q.Faction != Clan, "left to the wild");
            });
        }

        private static Quest RawQuest(string rootDef, params QuestPart[] parts)
        {
            Quest quest = Quest.MakeRaw();
            quest.root = DefDatabase<QuestScriptDef>.GetNamed(rootDef);
            quest.name = "crew gate proof";
            foreach (QuestPart part in parts) quest.AddPart(part);
            Find.QuestManager.Add(quest);
            quest.SetInitiallyAccepted();
            quest.Initiate();
            return quest;
        }

        private static void Go(Quest quest)
        {
            Find.SignalManager.SendSignal(new Signal("Quest" + quest.id + ".go"));
        }

        /// <summary>The people of quest rewards: by foot, by drop pod, and a lodger who asks to stay for good.</summary>
        public static string QuestPeople()
        {
            return Do("quest_people", () =>
            {
                Pawn foot = Make(Stranger, spawn: false), pod = Make(Stranger, spawn: false), jawa = Make(Jawa, spawn: false);
                var walk = new QuestPart_PawnsArrive { joinPlayer = true, pawns = new List<Pawn> { foot, jawa }, mapParent = Find.CurrentMap.Parent };
                var drop = new QuestPart_DropPods { joinPlayer = true, mapParent = Find.CurrentMap.Parent, Things = new List<Thing> { pod } };
                Quest quest = RawQuest("WandererJoins", walk, drop);
                walk.inSignal = drop.inSignal = "Quest" + quest.id + ".go";
                Go(quest);
                Want(IsClanSlave(foot) && foot.Spawned, "a reward who walks in is a slave");
                Want(IsClanSlave(pod), "a reward who drops in is a slave");
                Want(IsCrew(jawa), "a Jawa reward is crew");
                quest.End(QuestEndOutcome.Success, sendLetter: false);

                Pawn lodger = Make(Stranger, spawn: false);
                Faction home = Find.FactionManager.AllFactionsVisible.First(f => !f.IsPlayer && f.def.humanlikeFaction && !f.HostileTo(Clan));
                lodger.SetFactionDirect(home);
                var extra = new QuestPart_ExtraFaction { extraFaction = new ExtraFaction(home, ExtraFactionType.HomeFaction), affectedPawns = new List<Pawn> { lodger } };
                var arrive = new QuestPart_PawnsArrive { joinPlayer = true, pawns = new List<Pawn> { lodger }, mapParent = Find.CurrentMap.Parent };
                var stay = new QuestPart_JoinPlayer { joinPlayer = true, pawns = new List<Pawn> { lodger }, mapParent = Find.CurrentMap.Parent };
                Quest lodging = RawQuest("WandererJoins", extra, arrive, stay);
                arrive.inSignal = "Quest" + lodging.id + ".go";
                Go(lodging);
                Gate.Sweep();
                Want(IsCrew(lodger) && lodger.IsQuestLodger(), "a quest's lodger lives aboard as a guest");
                arrive.inSignal = null;
                stay.inSignal = "Quest" + lodging.id + ".go";
                Go(lodging);
                Want(IsClanSlave(lodger), "a lodger who stays for good is a slave; shows: " + LastMessage());
                lodging.End(QuestEndOutcome.Success, sendLetter: false);
            });
        }

        /// <summary>The Imperial prison break: its detainee fights beside the clan until the quest ends.</summary>
        public static string QuestVisitor()
        {
            return Do("quest_visitor", () =>
            {
                Pawn p = Make(Stranger);
                var set = new QuestPart_SetFaction { faction = Clan, things = new List<Thing> { p } };
                Quest quest = RawQuest("RUT_Quest_ImperialPrisonBreak", set);
                set.inSignal = "Quest" + quest.id + ".go";
                Go(quest);
                Gate.Sweep();
                Want(IsCrew(p), "the detainee fights free beside the clan");
                quest.End(QuestEndOutcome.Success, sendLetter: false);
                Gate.Sweep();
                Want(!IsCrew(p) && AskAbout(p) != null, "one who stays behind after the quest is asked about");
                Pick(AskAbout(p), 1);
            });
        }

        public static string Droid()
        {
            return Do("droid", () =>
            {
                PawnKindDef kind = DefDatabase<PawnKindDef>.AllDefs.FirstOrDefault(k => k.race?.race != null && k.race.race.Humanlike && !k.race.race.IsFlesh);
                Want(kind != null, "a droid kind is loaded: " + kind);
                if (kind == null) return;
                Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(kind, null, forceGenerateNewPawn: true, canGeneratePawnRelations: false));
                Put(p);
                p.SetFaction(Clan);
                Gate.Sweep();
                Want(IsCrew(p), "a droid joins, nobody asks");
            });
        }

        public static string Trade()
        {
            return Do("trade", () =>
            {
                Pawn p = Make(Stranger), jawa = Make(Jawa);
                p.guest.joinStatus = jawa.guest.joinStatus = JoinStatus.JoinAsColonist;
                p.PreTraded(TradeAction.PlayerBuys, Warden(), null);
                jawa.PreTraded(TradeAction.PlayerBuys, Warden(), null);
                Want(IsClanSlave(p), "a bought person is a slave");
                Want(IsCrew(jawa), "a bought Jawa is crew");
            });
        }

        public static string MadeIntoTheClan()
        {
            return Do("man_in_black", () =>
            {
                foreach (PawnKindDef kind in new[] { DefDatabase<PawnKindDef>.GetNamed("StrangerInBlack"), Clan.def.basicMemberKind })
                {
                    Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(kind, Clan, PawnGenerationContext.NonPlayer, forceGenerateNewPawn: true));
                    Put(p);
                    Gate.Sweep();
                    Want(CrewGate.IsJawa(p) && IsCrew(p), "a " + kind.defName + " made into the clan is a Jawa of kind " + p.kindDef.defName);
                }
            });
        }

        public static string BabyGrows()
        {
            return Do("baby", () =>
            {
                Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(PawnKindDefOf.Villager, Clan, PawnGenerationContext.NonPlayer, forceGenerateNewPawn: true,
                    canGeneratePawnRelations: false, forcedXenotype: Stranger, developmentalStages: DevelopmentalStage.Newborn));
                Put(p);
                Gate.Sweep();
                Want(!CrewGate.IsJawa(p) && p.Faction == Clan && !p.IsSlave, "a baby of another people stays in the crib");
                p.ageTracker.AgeBiologicalTicks = 4L * 3600000L;
                Want(p.DevelopmentalStage.Child() && IsClanSlave(p), "grown to a child, a slave (" + p.DevelopmentalStage + "); shows: " + LastMessage());
                ChoiceLetter_BabyToChild letter = LettersAbout(p).OfType<ChoiceLetter_BabyToChild>().FirstOrDefault();
                Want(letter != null, "the letter of the base game came");
                if (letter == null) return;
                DiaOption free = letter.Choices.First();
                Want(free.disabled && free.disabledReason.Contains("no Jawa"), "\"" + Text(free) + "\" is closed: " + free.disabledReason);
            });
        }

        /// <summary>Another mod writes the faction straight, past the gate: the sweep finds the person.</summary>
        public static string BackDoor()
        {
            return Do("back_door", () =>
            {
                Pawn p = Make(Stranger);
                p.SetFactionDirect(Clan);
                Gate.Sweep();
                WantAsk(p, "the one who came by the back door");
                Pick(AskAbout(p), 1);
            });
        }

        public static string SwitchOff()
        {
            return Do("switch_off", () =>
            {
                CrewGate.SetEnabled(false);
                try
                {
                    Pawn p = Make(Stranger);
                    p.guest.CapturedBy(Clan);
                    InteractionWorker_RecruitAttempt.DoRecruit(Warden(), p);
                    Want(IsCrew(p), "switch off: a prisoner is recruited as in the base game");
                    Pawn q = Rescued(Stranger);
                    Want(IsCrew(q) && LettersAbout(q).Count == 1, "switch off: a healed stranger joins, with the base game's letter");
                    CrewGate.SetEnabled(true);
                    Gate.Sweep();
                    Want(IsCrew(p) && IsCrew(q), "switch on again: who joined meanwhile stays crew");
                }
                finally { if (!DoctrineMod.Settings.onlyJawasAreCrew) CrewGate.SetEnabled(true); }
            });
        }

        /// <summary>Somebody who waits for the answer when the game is saved. ReadSaved reads the same after the load.</summary>
        public static string BeforeSave()
        {
            return Do("before_save", () =>
            {
                Pawn p = Rescued(Stranger);
                Want(AskAbout(p) != null, "one waits for the answer: " + p.LabelShort);
            });
        }

        public static string ReadSaved()
        {
            return Do("after_load", () =>
            {
                Want(CrewGate.Holds, "the rule holds in the loaded game");
                ChoiceLetter_CrewAsk ask = Find.LetterStack.LettersListForReading.OfType<ChoiceLetter_CrewAsk>().LastOrDefault();
                Want(ask?.Asker != null && Gate.IsWaiting(ask.Asker), "the letter and the one who waits came back: " + ask?.Asker?.LabelShort);
                int crew = Find.CurrentMap.mapPawns.FreeColonistsSpawned.Count(p => CrewGate.IsPerson(p) && !p.IsSlave);
                Gate.Sweep();
                Want(crew == Find.CurrentMap.mapPawns.FreeColonistsSpawned.Count(p => CrewGate.IsPerson(p) && !p.IsSlave), crew + " free crew stay crew");
                if (ask == null) return;
                Pawn waited = ask.Asker;
                Pick(ask, 0);
                Want(IsClanSlave(waited), "the answer still works");
            });
        }

        /// <summary>For a look at the words on the screen: a held prisoner of another people, selected, with the prisoner tab open.</summary>
        public static string ShowPrisonerTab()
        {
            return Do("show_prisoner_tab", () =>
            {
                Pawn p = Make(Stranger);
                p.guest.CapturedBy(Clan);
                CameraJumper.TryJumpAndSelect(p);
                InspectPaneUtility.OpenTab(typeof(ITab_Pawn_Prisoner));
            });
        }

        /// <summary>For a look: opens the newest letter of the gate, or of a wanderer when none waits.</summary>
        public static string ShowLetter(bool wanderer)
        {
            return Do("show_letter", () =>
            {
                ChoiceLetter letter = wanderer ? Wanderer(Stranger, out _, out _) : (ChoiceLetter)AskAbout(Rescued(Stranger));
                letter.OpenLetter();
            });
        }

        /// <summary>For a look: the Mod Settings screen of this mod.</summary>
        public static string ShowSettings()
        {
            return Do("show_settings", () => Find.WindowStack.Add(new Dialog_ModSettings(LoadedModManager.GetMod<DoctrineMod>())));
        }

        private static string LastMessage()
        {
            var live = (List<Message>)AccessTools.Field(typeof(Messages), "liveMessages").GetValue(null);
            return live.Count == 0 ? "no message" : "\"" + live[live.Count - 1].text + "\"";
        }
    }
}
