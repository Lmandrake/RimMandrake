// The live proof's hands for the word of beskar: towns, traders, offers. ../prove_beskar_claim.py calls them by name.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.CompilerServices;
using RimMandrake.Property;
using RimWorld;
using RimWorld.Planet;
using Verse;
using Verse.AI;

namespace RimMandrake.Utinni.BeskarArmorer
{
    public static partial class ClaimProbe
    {
        [MethodImpl(MethodImplOptions.NoInlining)]
        private static int WordsOnTheWay() { return RM_WordOfAThing.OnTheWay(ClaimWord.Key); }

        [MethodImpl(MethodImplOptions.NoInlining)]
        private static void ForgetWords() { RM_WordOfAThing.Forget(); }

        /// <summary>The days of the talk, without playing them.</summary>
        public static string Hurry(string days)
        {
            RM_WordOfAThing.Hurry((int)(float.Parse(days, System.Globalization.CultureInfo.InvariantCulture) * 60000f));
            return Words();
        }

        /// <summary>The words on their way, and what the player read at the moment when somebody noticed.</summary>
        public static string Words()
        {
            return Say("onTheWay", ClaimWord.Carried ? WordsOnTheWay() : -1, "tick", Find.TickManager.TicksGame, "phase", C.phase,
                "told", string.Join("|", Find.Archive.ArchivablesListForReading.OfType<Message>().Where(m => m.text.Contains("a long time at") || m.text.Contains("asks twice")).Select(m => m.text)));
        }

        private static ThingDef HelmetDef { get { return DefDatabase<ThingDef>.GetNamed(Helmet); } }

        /// <summary>One more of the clan, in no map. how: worn, pack (the helmet is in the pack), bare.</summary>
        private static Pawn Recruit(string how)
        {
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(PawnKindDefOf.Colonist, Faction.OfPlayer, forceGenerateNewPawn: true, mustBeCapableOfViolence: true));
            if (how == "worn") p.apparel.Wear((Apparel)ThingMaker.MakeThing(HelmetDef), false);
            if (how == "pack") p.inventory.innerContainer.TryAdd(ThingMaker.MakeThing(HelmetDef));
            return p;
        }

        /// <summary>Why nobody in the town sees the wearer, if nobody does.</summary>
        public static string TownSight()
        {
            Map m = Find.Maps.First(x => !x.IsPlayerHome);
            Pawn p = m.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer).FirstOrDefault();
            if (p == null) return Say("wearer", "gone");
            List<Pawn> folk = m.mapPawns.AllPawnsSpawned.Where(x => x.Faction != Faction.OfPlayer && x.RaceProps.Humanlike).ToList();
            return Say("wearer", p.LabelShort, "place", m.Parent?.GetType().Name + " of " + m.Parent?.Faction, "wears", string.Join(",", p.apparel.WornApparel.Select(a => a.def.defName)), "job", p.CurJobDef?.defName, "downed", p.Downed, "hour", GenLocalDate.HourOfDay(m), "tick", Find.TickManager.TicksGame,
                "folk", folk.Count, "awake", folk.Count(x => x.Awake() && !x.Downed), "hostile", folk.Count(x => x.HostileTo(Faction.OfPlayer)), "near", folk.Count(x => x.Position.InHorDistOf(p.Position, RimMandrake.Property.PropertySettings.witnessRadius)),
                "inSight", folk.Count(x => GenSight.LineOfSight(x.Position, p.Position, m)), "nearest", folk.Count == 0 ? -1 : (int)folk.Min(x => x.Position.DistanceTo(p.Position)));
        }

        private static Settlement TownOf(bool war)
        {
            bool Fits(Settlement s) { return s.Faction != null && s.Faction != Faction.OfPlayer && !s.HasMap && s.Faction.HostileTo(Faction.OfPlayer) == war && (war || s.Visitable); }
            Settlement t = Find.WorldObjects.Settlements.FirstOrDefault(Fits);
            if (t != null) return t;
            t = Find.WorldObjects.Settlements.First(s => s.Faction != null && s.Faction != Faction.OfPlayer && !s.HasMap && (war || !s.Faction.def.permanentEnemy));
            t.Faction.SetRelationDirect(Faction.OfPlayer, war ? FactionRelationKind.Hostile : FactionRelationKind.Neutral, false);
            return t;
        }

        /// <summary>A caravan of two stands at a town that is open to it.</summary>
        public static string CaravanInTown(string how)
        {
            Settlement t = TownOf(false);
            Caravan c = CaravanMaker.MakeCaravan(new List<Pawn> { Recruit(how), Recruit("bare") }, Faction.OfPlayer, t.Tile, true);
            return Say("town", t.Label, "visits", CaravanVisitUtility.SettlementVisitedNow(c)?.Label);
        }

        /// <summary>The caravan goes on, to an empty place.</summary>
        public static string CaravanGoesOn()
        {
            Caravan c = Find.WorldObjects.Caravans.First(x => x.IsPlayerControlled);
            TileFinder.TryFindPassableTileWithTraversalDistance(c.Tile, 2, 8, out PlanetTile tile, t => !Find.WorldObjects.AnyWorldObjectAt(t));
            c.Tile = tile;
            return Say("tile", tile, "visits", CaravanVisitUtility.SettlementVisitedNow(c)?.Label);
        }

        /// <summary>One of the clan stands on the map of a town, beside one who lives there. how: peace or war.</summary>
        public static string OnTownMap(string how)
        {
            Settlement t = TownOf(how == "war");
            Map m = GetOrGenerateMapUtility.GetOrGenerateMap(t.Tile, null);
            Pawn p = Recruit("worn");
            Pawn by = m.mapPawns.AllPawnsSpawned.First(x => x.Faction == t.Faction && x.RaceProps.Humanlike && !x.Downed);
            GenSpawn.Spawn(p, CellFinder.RandomClosewalkCellNear(by.Position, m, 3), m);
            return Say("town", t.Label, "beside", by.LabelShort, "hostile", by.HostileTo(Faction.OfPlayer), "awake", by.Awake(), "sees", GenSight.LineOfSight(by.Position, p.Position, m));
        }

        private static Pawn Merchant { get { return Home.mapPawns.AllPawnsSpawned.First(p => p.trader != null && p.trader.traderKind != null && p.Faction != Faction.OfPlayer); } }

        /// <summary>A merchant who buys what the clan offers stands before the clan at home.</summary>
        public static string MerchantComes()
        {
            Map m = Home;
            TraderKindDef kind = DefDatabase<TraderKindDef>.AllDefsListForReading.Where(k => !k.orbital && k.tradeCurrency == TradeCurrency.Silver).OrderByDescending(k => (k.WillTrade(HelmetDef) ? 1 : 0) + (k.WillTrade(ArmorerDefOf.KOTOR_IngotBeskar) ? 2 : 0)).First();
            Faction f = TownOf(false).Faction;
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(f.def.basicMemberKind ?? PawnKindDefOf.Villager, f, forceGenerateNewPawn: true));
            GenSpawn.Spawn(p, CellFinder.StandableCellNear(One(m).Position, m, 6f), m);
            p.mindState.wantsToTradeWithColony = true;
            PawnComponentsUtility.AddAndRemoveDynamicComponents(p, true);
            p.trader.traderKind = kind;
            Thing silver = ThingMaker.MakeThing(ThingDefOf.Silver);
            silver.stackCount = 500;
            p.inventory.innerContainer.TryAdd(silver);
            return Say("merchant", p.LabelShort, "kind", kind.defName, "buysHelmet", kind.WillTrade(HelmetDef), "buysMetal", kind.WillTrade(ArmorerDefOf.KOTOR_IngotBeskar), "canTrade", p.CanTradeNow);
        }

        /// <summary>The first of the clan opens the trade with the merchant, as the job of the game does.</summary>
        public static string Deal()
        {
            Find.WindowStack.Add(new Dialog_Trade(One(Home), Merchant));
            return Words();
        }

        /// <summary>The same over the comms, with a ship that passes.</summary>
        public static string DealOverComms()
        {
            TradeShip ship = new TradeShip(DefDatabase<TraderKindDef>.AllDefsListForReading.First(k => k.orbital && k.tradeCurrency == TradeCurrency.Silver));
            Home.passingShipManager.AddShip(ship);
            ship.GenerateThings();
            Find.WindowStack.Add(new Dialog_Trade(One(Home), ship));
            return Words();
        }

        /// <summary>So much beskar is put up for sale in the open trade: the count of its row changes as by the arrow.</summary>
        public static string Offer(string count)
        {
            Tradeable row = TradeSession.deal.AllTradeables.FirstOrDefault(t => t.thingsColony.Any(BeskarUtil.Carries));
            if (row == null) return Say("row", "the trader's list holds no beskar of the clan", "reasons", string.Join("; ", TradeSession.deal.cannotSellReasons));
            row.AdjustTo(row.PositiveCountDirection == TransferablePositiveCountDirection.Source ? -int.Parse(count) : int.Parse(count));
            return Say("row", row.Label, "act", row.ActionToDo, "count", row.CountToTransferToDestination, "buys", row.TraderWillTrade);
        }

        /// <summary>how: cancel, or accept as by the button.</summary>
        public static string EndDeal(string how)
        {
            bool traded = false;
            if (how == "accept")
            {
                TradeSession.deal.UpdateCurrencyCount();
                TradeSession.deal.TryExecute(out traded);
            }
            Find.WindowStack.TryRemove(typeof(Dialog_Trade), false);
            return Say("traded", traded, "open", Find.WindowStack.IsOpen<Dialog_Trade>(), "metalAtHome", Home.listerThings.ThingsOfDef(ArmorerDefOf.KOTOR_IngotBeskar).Sum(t => t.stackCount));
        }

        /// <summary>The merchant goes his way, with what he has.</summary>
        public static string MerchantGoes()
        {
            Pawn p = Merchant;
            p.DeSpawn();
            Find.WorldPawns.PassToWorld(p, PawnDiscardDecideMode.KeepForever);
            return Words();
        }

        /// <summary>The wearer takes the helmet off and it goes into the store, or it is destroyed. how: store or destroyed.</summary>
        public static string HelmetGoes(string how)
        {
            Map m = Home;
            Pawn who = m.mapPawns.FreeColonistsSpawned.First(p => p.apparel.WornApparel.Any(a => a.def == HelmetDef));
            Apparel h = who.apparel.WornApparel.First(a => a.def == HelmetDef);
            who.apparel.Remove(h);
            if (how == "destroyed") { h.Destroy(); return Words(); }
            Give("0");
            Zone_Stockpile z = m.zoneManager.AllZones.OfType<Zone_Stockpile>().First();
            GenSpawn.Spawn(h, z.Cells.First(c => c.GetFirstItem(m) == null), m);
            return Words();
        }

        /// <summary>One of the clan with a helmet on the head (worn) or in the pack (pack) stands before the group.</summary>
        public static string StandBeforeThem(string how)
        {
            Pawn p = Recruit(how), him = C.group.First(x => x.Spawned);
            GenSpawn.Spawn(p, CellFinder.RandomClosewalkCellNear(him.Position, C.map, 4), C.map);
            return Say("who", p.LabelShort);
        }

        public static string Answer() { C.Answer(); return Status(); }

        public static string LetterText()
        {
            return Say("text", (Find.LetterStack.LettersListForReading.LastOrDefault(l => l is ChoiceLetter_BeskarAsked) as ChoiceLetter)?.Text);
        }
    }
}
