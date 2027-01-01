// The live proof's hands for the Mandalorian answer to stolen beskar. ../prove_beskar_claim.py calls them by name through the bridge
// (jawa/static_call); nothing in the game does. Each one does the real act of the game and says in one line what it found.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using RimWorld;
using RimWorld.Planet;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Utinni.BeskarArmorer
{
    public static partial class ClaimProbe
    {
        private const string Helmet = "guy762_MandoHelmet_supercom";
        private static RM_BeskarClaim C { get { return RM_BeskarClaim.Get; } }
        private static Map Home { get { return Find.Maps.First(m => m.IsPlayerHome); } }
        private static Pawn One(Map m) { return m.mapPawns.FreeColonistsSpawned.First(p => !p.Downed); }

        private static string Say(params object[] kv)
        {
            List<string> parts = new List<string>();
            for (int i = 0; i < kv.Length; i += 2)
            {
                string v = new string((kv[i + 1]?.ToString() ?? "null").Select(c => c == '"' || c == '\\' ? '\'' : char.IsControl(c) ? ' ' : c).ToArray());
                parts.Add("\"" + kv[i] + "\":\"" + v + "\"");
            }
            return "{" + string.Join(",", parts) + "}";
        }

        public static string Status()
        {
            if (Current.ProgramState != ProgramState.Playing) return "a save is still loading";
            Map m = C.map ?? Home;
            List<Pawn> here = C.group.Where(p => p != null && p.Spawned).ToList();
            return Say("phase", C.phase, "tick", Find.TickManager.TicksGame, "group", C.group.Count, "standing", here.Count(p => !p.Downed), "fallen", string.Join("; ", Find.Maps.SelectMany(x => x.listerThings.ThingsInGroup(ThingRequestGroup.Corpse)).OfType<Corpse>()
                .Where(x => x.InnerPawn.Faction?.def == ClaimDefOf.RUT_BeskarClaimants).Select(x => x.InnerPawn.LabelShort + " " + x.InnerPawn.health.hediffSet.hediffs.Where(d => d.Visible).Select(d => d.Label).FirstOrDefault())), "ready", C.ready.ToString("0.00"),
                "full", RM_BeskarClaim.Full(), "towns", RM_BeskarClaim.Towns(), "daysToReturn", ((C.notBefore - Find.TickManager.TicksGame) / 60000f).ToString("0.00"),
                "ticksLeft", C.TicksLeft, "asked", C.asked, "held", ClaimPieces.Names(C.held), "laid", ClaimPieces.Names(C.laid),
                "withGroup", C.group.Where(p => p?.inventory != null).Sum(p => p.inventory.innerContainer.Where(BeskarUtil.Carries).Where(t => C.Took(t)).Sum(BeskarUtil.Mass)),
                "blackstar", RM_BeskarClaim.Blackstar?.PlayerRelationKind, "claimants", Find.FactionManager.FirstFactionOfDef(ClaimDefOf.RUT_BeskarClaimants)?.PlayerRelationKind,
                "asksWho", C.asksWho, "heard", C.heard, "named", C.named, "whoHas", C.whoHas, "words", ClaimWord.Carried ? WordsOnTheWay() : -1,
                "spotX", C.spot.x, "spotZ", C.spot.z, "atSpot", here.Count(p => p.Position.InHorDistOf(C.spot, 9f)), "mapSize", m.Size.x, "home", m.IsPlayerHome,
                "clanStanding", m.mapPawns.FreeColonistsSpawned.Count(p => !p.Downed), "clanHolds", ClanHolds(), "kinds", string.Join(",", here.Select(p => p.kindDef.defName).Distinct()),
                "nearestClan", here.Count == 0 || m.mapPawns.FreeColonistsSpawnedCount == 0 ? -1 : (int)here.Min(p => m.mapPawns.FreeColonistsSpawned.Min(q => q.Position.DistanceTo(p.Position))),
                "astray", string.Join("; ", here.Where(p => p.GetLord() == null || p.InMentalState || p.Downed || (C.phase == ClaimPhase.Leaving && p.mindState?.duty?.def != DutyDefOf.ExitMapBest)).Select(p => p.LabelShort
                    + (p.GetLord() == null ? " no lord" : " " + p.mindState?.duty?.def?.defName) + " " + p.MentalStateDef?.defName + (p.Downed ? " downed" : "") + " " + string.Join(",", p.health.hediffSet.hediffs.Select(d => d.Label)))),
                "jobs", string.Join(",", here.Select(p => p.CurJobDef?.defName).GroupBy(j => j).Select(g => g.Key + ":" + g.Count())),
                "clanJobs", string.Join(",", m.mapPawns.FreeColonistsSpawned.Select(p => p.CurJobDef?.defName)), "letters", string.Join("|", Find.LetterStack.LettersListForReading.Select(l => l.Label.ToString())));
        }

        /// <summary>One of them loses the group, as one who was down for a while does.</summary>
        public static string Stray()
        {
            Pawn p = C.group.First(x => x.Spawned && !x.Downed);
            p.GetLord().Notify_PawnLost(p, PawnLostCondition.Incapped);
            return Say("who", p.LabelShort);
        }

        private static int ClanHolds()
        {
            List<Thing> l = new List<Thing>();
            foreach (Map m in Find.Maps) foreach (Pawn p in m.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer)) ClaimPieces.InHandsOf(p, l);
            return l.Count;
        }

        /// <summary>No group, no raider, no beskar on the home map, all colonists well, all Mandalorians ready.</summary>
        public static string Clean()
        {
            Find.WindowStack.TryRemove(typeof(Dialog_Trade), false);
            foreach (Map m in Find.Maps.Where(m => !m.IsPlayerHome).ToList()) Current.Game.DeinitAndRemoveMap(m, false);
            foreach (Caravan c in Find.WorldObjects.Caravans.ToList()) c.Destroy();
            Current.Game.CurrentMap = Home;
            foreach (PassingShip ship in Home.passingShipManager.passingShips.ToList()) ship.Depart();
            if (ClaimWord.Carried) ForgetWords();
            Difficulty d = Find.Storyteller.difficulty;     // no threat of the game's own: it downs the clan, stops a trade and reads as a fault of the claim
            d.allowBigThreats = d.allowIntroThreats = d.predatorsHuntHumanlikes = false;
            foreach (Map m in Find.Maps)
            {
                foreach (Pawn p in m.mapPawns.AllPawnsSpawned.Where(p => p.Faction != Faction.OfPlayer && (p.RaceProps.Humanlike || p.HostileTo(Faction.OfPlayer) || p.InAggroMentalState)).ToList()) p.Destroy();
                foreach (Thing t in m.listerThings.AllThings.Where(t => t is Corpse || (t.def.category == ThingCategory.Item && BeskarUtil.Carries(t))).ToList()) if (!t.Destroyed) t.Destroy();
                foreach (Pawn p in m.mapPawns.FreeColonistsSpawned.ToList())
                {
                    List<Thing> l = new List<Thing>();
                    ClaimPieces.InHandsOf(p, l);
                    foreach (Thing t in l) { ClaimPieces.Move(t, p.inventory.innerContainer); t.Destroy(); }
                    p.health.Reset();
                    if (p.drafter != null) p.drafter.Drafted = false;
                    if (p.needs?.food != null) p.needs.food.CurLevelPercentage = 1f;
                    if (p.needs?.rest != null) p.needs.rest.CurLevelPercentage = 1f;
                }
            }
            foreach (Letter l in Find.LetterStack.LettersListForReading.ToList()) Find.LetterStack.RemoveLetter(l);
            C.Forget();
            BeskarArmorerSettings.ResetFields(new[] { "claimEnabled", "claimPerTown", "claimLeast", "claimWaitHours", "claimReturnDays", "claimRefillDays" });
            return Status();
        }

        /// <summary>A Mandalorian of the Company dies next to the clan. Nobody touches him.</summary>
        public static string Fallen()
        {
            Map m = Home;
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(DefDatabase<PawnKindDef>.GetNamed("RUT_Jawa_Blackstar_Heavy"), RM_BeskarClaim.Blackstar, forceGenerateNewPawn: true));
            GenSpawn.Spawn(p, CellFinder.StandableCellNear(One(m).Position, m, 6f), m);
            p.Kill(null);
            return Say("corpse", p.Corpse?.Position, "beskarOnHim", p.apparel.WornApparel.Count(BeskarUtil.Carries), "worn", string.Join(",", p.apparel.WornApparel.Select(a => a.def.defName)));
        }

        private static Corpse Body() { return Home.listerThings.ThingsInGroup(ThingRequestGroup.Corpse).OfType<Corpse>().First(c => c.InnerPawn.kindDef.defName == "RUT_Jawa_Blackstar_Heavy"); }

        public static string Strip()
        {
            Pawn who = One(Home);
            Job j = JobMaker.MakeJob(JobDefOf.Strip, Body());
            j.playerForced = true;
            who.jobs.StartJob(j, JobCondition.InterruptForced);
            return Say("who", who.LabelShort);
        }

        public static string WearHelmet()
        {
            Pawn who = One(Home);
            Thing h = Home.listerThings.ThingsOfDef(DefDatabase<ThingDef>.GetNamed(Helmet)).FirstOrDefault();
            if (h == null) return Say("who", "no helmet lies on the map");
            h.SetForbidden(false, false);
            Job j = JobMaker.MakeJob(JobDefOf.Wear, h);
            j.playerForced = true;
            who.jobs.StartJob(j, JobCondition.InterruptForced);
            return Say("who", who.LabelShort, "helmet", h.Position);
        }

        /// <summary>what: worn, or ingots in a stockpile (n of them).</summary>
        public static string Give(string what)
        {
            Map m = Home;
            Pawn who = One(m);
            if (what == "worn")
            {
                who.apparel.Wear((Apparel)ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed(Helmet)), false);
                return Say("who", who.LabelShort);
            }
            Zone_Stockpile z = m.zoneManager.AllZones.OfType<Zone_Stockpile>().FirstOrDefault();
            if (z == null)
            {
                z = new Zone_Stockpile(StorageSettingsPreset.DefaultStockpile, m.zoneManager);
                m.zoneManager.RegisterZone(z);
                foreach (IntVec3 c in GenRadial.RadialCellsAround(CellFinder.StandableCellNear(who.Position, m, 10f), 2.5f, true))
                    if (c.InBounds(m) && c.Standable(m) && m.zoneManager.ZoneAt(c) == null) z.AddCell(c);
            }
            int left = int.Parse(what);
            foreach (IntVec3 c in z.Cells.ToList())
            {
                if (left <= 0) break;
                if (c.GetFirstItem(m) != null) continue;
                Thing t = ThingMaker.MakeThing(ArmorerDefOf.KOTOR_IngotBeskar);
                t.stackCount = Math.Min(left, t.def.stackLimit);
                left -= t.stackCount;
                GenSpawn.Spawn(t, c, m);
            }
            return Say("store", z.Position, "notPlaced", left);
        }

        /// <summary>The same helmet, made by the one who bears the Armorer's mark, by the game's own recipe code.</summary>
        public static string WearForged()
        {
            Map m = Home;
            Pawn who = One(m);
            Pawn her = PawnGenerator.GeneratePawn(ArmorerDefOf.RUT_TheArmorer, null);
            her.health.AddHediff(ArmorerDefOf.RUT_ArmorerOfTheTribe);
            RecipeDef r = DefDatabase<RecipeDef>.GetNamed("RUT_Reforge_" + Helmet);
            Thing ingots = ThingMaker.MakeThing(ArmorerDefOf.KOTOR_IngotBeskar);
            Building_WorkTable forge = (Building_WorkTable)ThingMaker.MakeThing(ArmorerDefOf.RUT_ArmorerForge);
            GenSpawn.Spawn(her, CellFinder.StandableCellNear(who.Position, m, 6f), m);
            Apparel a = (Apparel)GenRecipe.MakeRecipeProducts(r, her, new List<Thing> { ingots }, ingots, forge).First();
            her.Destroy();
            who.apparel.Wear(a, false);
            return Say("forged", ClaimPieces.Mark(a)?.forged, "says", a.GetInspectString());
        }

        public static string Agree() { C.Agree(); return Status(); }
        public static string Refuse() { C.Refuse(); return Status(); }
        public static string RunOut() { C.deadline = Find.TickManager.TicksGame + 120; return Status(); }

        public static string ShootFirst()
        {
            Pawn who = One(C.map), him = C.group.First(p => p.Spawned);
            him.TakeDamage(new DamageInfo(DamageDefOf.Bullet, 1f, 0f, -1f, who));
            return Say("shooter", who.LabelShort, "marked", C.shotAt);
        }

        /// <summary>The clan wins: every one of them falls.</summary>
        public static string KillGroup()
        {
            int n = 0;
            foreach (Pawn p in C.group.ToList()) if (p.Spawned && !p.Dead) { p.Kill(null); n++; }
            return Say("fell", n);
        }

        /// <summary>The day of their return, without playing the days: the clock of the claim moves, and the fallen are replaced by its own rule.</summary>
        public static string DaysPass(string days)
        {
            int ticks = (int)(float.Parse(days, System.Globalization.CultureInfo.InvariantCulture) * 60000f);
            C.notBefore -= ticks;
            C.ready = BeskarClaimKernel.Refill(C.ready, RM_BeskarClaim.Full(), ticks, BeskarArmorerSettings.claimRefillDays);
            return Status();
        }

        /// <summary>What a save must bring back: the end of the wait, and the letter that the player can still answer.</summary>
        public static string Clock()
        {
            return Say("deadline", C.deadline, "standing", C.group.Count(p => p.Spawned), "letter", Find.LetterStack.LettersListForReading.Any(l => l is ChoiceLetter_BeskarAsked));
        }

        /// <summary>The player looks at the map where they ask: a still shows the map on the screen.</summary>
        public static string LookAtThem()
        {
            Current.Game.CurrentMap = C.map ?? Home;
            return Status();
        }

        /// <summary>The middle value of some looks, in microseconds: what one look costs the game.</summary>
        public static string Cost()
        {
            List<double> us = new List<double>();
            for (int i = 0; i < 41; i++)
            {
                Stopwatch w = Stopwatch.StartNew();
                C.Look();
                us.Add(w.Elapsed.TotalMilliseconds * 1000.0);
            }
            us.Sort();
            return Say("medianMicroseconds", us[20].ToString("0"), "worst", us[40].ToString("0"), "piecesLying", CompBeskarPiece.Lying.Count, "phase", C.phase);
        }
    }
}
