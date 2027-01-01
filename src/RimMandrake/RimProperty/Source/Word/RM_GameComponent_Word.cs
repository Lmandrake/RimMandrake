// The word of a thing: who notices, and when the word arrives. The rules are in Kernel/RM_WordKernel.cs.
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.Property
{
    public static partial class RM_WordOfAThing
    {
        /// <summary>How many words of this topic are on their way.</summary>
        public static int OnTheWay(string key) { return Current.Game?.GetComponent<RM_GameComponent_Word>()?.Count(key) ?? 0; }

        /// <summary>For live proofs: the words that are on their way have been so for this many ticks more.</summary>
        public static void Hurry(int ticks) { Current.Game?.GetComponent<RM_GameComponent_Word>()?.Hurry(ticks); }

        /// <summary>For live proofs: as if nobody had noticed anything yet.</summary>
        public static void Forget() { Current.Game?.GetComponent<RM_GameComponent_Word>()?.Forget(); }
    }

    public class RM_Word : IExposable
    {
        public string key, sentence;
        public int seenTick, dueTick;
        public RM_WordEvent how;
        public List<Thing> things = new List<Thing>();

        public void ExposeData()
        {
            if (Scribe.mode == LoadSaveMode.Saving) things.RemoveAll(t => t == null || t.Destroyed);
            Scribe_Values.Look(ref key, "key");
            Scribe_Values.Look(ref sentence, "sentence");
            Scribe_Values.Look(ref seenTick, "seenTick");
            Scribe_Values.Look(ref dueTick, "dueTick");
            Scribe_Values.Look(ref how, "how");
            Scribe_Collections.Look(ref things, "things", LookMode.Reference);
            if (Scribe.mode != LoadSaveMode.PostLoadInit) return;
            if (things == null) things = new List<Thing>();
            things.RemoveAll(t => t == null);
        }
    }

    public class RM_GameComponent_Word : GameComponent
    {
        private const int LookEvery = 250;

        private List<RM_Word> words = new List<RM_Word>();
        private TradeDeal dealSeen;      // the deal whose wearer was looked at: once for each deal

        public RM_GameComponent_Word(Game game) { }

        public int Count(string key) { return words.Count(w => w.key == key); }

        public void Hurry(int ticks) { foreach (RM_Word w in words) w.dueTick -= ticks; }

        public void Forget() { words.Clear(); dealSeen = null; }

        public override void GameComponentTick()
        {
            if (Find.TickManager.TicksGame % LookEvery != 113) return;
            if (!PropertySettings.wordEnabled) { words.Clear(); return; }
            if (RM_WordOfAThing.Topics.Count > 0) LookAtTowns();
            for (int i = words.Count - 1; i >= 0; i--)
            {
                RM_Word w = words[i];
                if (!RM_WordKernel.Arrives(Find.TickManager.TicksGame, w.dueTick)) continue;
                words.RemoveAt(i);
                w.things.RemoveAll(t => t == null || t.Destroyed);
                RM_WordOfAThing.Topics.FirstOrDefault(t => t.key == w.key)?.arrived(w.things, w.seenTick, w.sentence);
            }
        }

        /// <summary>A trade stops the clock of the game, so the trade is looked at by the frame. The game never clears
        /// TradeSession after a trade: only the open window tells that one goes on.</summary>
        public override void GameComponentUpdate()
        {
            if (!PropertySettings.wordEnabled || RM_WordOfAThing.Topics.Count == 0 || !TradeSession.Active || TradeSession.deal == null
                || !Find.WindowStack.IsOpen<Dialog_Trade>()) return;
            LookAtTrade();
        }

        // ---- who shows what -------------------------------------------------------------------------------------------

        private static bool OfTheClan(Pawn p) { return p.Faction == Faction.OfPlayer && !p.Dead && !p.IsQuestLodger(); }

        /// <summary>What a pawn wears or has open in the hand. What is in the pack stays unseen.</summary>
        private static IEnumerable<Thing> ShownBy(Pawn p)
        {
            if (p.apparel != null) foreach (Apparel a in p.apparel.WornApparel) yield return a;
            if (p.equipment != null) foreach (ThingWithComps e in p.equipment.AllEquipmentListForReading) yield return e;
            if (p.carryTracker?.CarriedThing != null) yield return p.carryTracker.CarriedThing;
        }

        private List<Thing> Fresh(RM_WordOfAThing.Topic topic, IEnumerable<Thing> things)
        {
            return things.Where(t => topic.covers(t) && !words.Any(w => w.key == topic.key && w.things.Contains(t))).ToList();
        }

        // ---- the three events -----------------------------------------------------------------------------------------

        private void LookAtTowns()
        {
            foreach (RM_WordOfAThing.Topic topic in RM_WordOfAThing.Topics)
            {
                List<Caravan> caravans = Find.WorldObjects.Caravans;
                for (int i = 0; i < caravans.Count; i++)
                {
                    if (!caravans[i].IsPlayerControlled) continue;
                    List<Thing> shown = Fresh(topic, caravans[i].PawnsListForReading.Where(OfTheClan).SelectMany(ShownBy));
                    if (shown.Count == 0) continue;
                    Settlement town = CaravanVisitUtility.SettlementVisitedNow(caravans[i]);      // none when they are at war with the clan
                    if (RM_WordKernel.InTown(true, town != null, town != null)) Notice(topic, RM_WordEvent.Town, shown, "People in " + town.Label, true, false, town.Label, caravans[i]);
                }
                List<Map> maps = Find.Maps;
                for (int i = 0; i < maps.Count; i++)
                {
                    if (!IsTown(maps[i])) continue;
                    foreach (Pawn p in maps[i].mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer).Where(OfTheClan).ToList())
                    {
                        List<Thing> shown = Fresh(topic, ShownBy(p));
                        if (shown.Count == 0) continue;
                        Pawn by = WhoLooks(p, shown[0]);
                        if (RM_WordKernel.InTown(true, true, by != null)) Notice(topic, RM_WordEvent.Town, shown, by.LabelShortCap, false, false, NameOf(maps[i]), by);
                    }
                }
            }
        }

        /// <summary>A settlement, a town that keeps its own law, or any other place on the ground that belongs to a people at peace with the clan: a town
        /// of another mod is no Settlement, and the game calls a peaceful settlement destroyed as soon as the clan walks in and meets no enemy.</summary>
        private static bool IsTown(Map m)
        {
            if ((m.Parent is Settlement s && s.Faction != Faction.OfPlayer) || PropertyTownBridge.KeepsLaw(m)) return true;
            Map top = m.IsPocketMap ? m.PocketMapParent?.sourceMap ?? m : m;
            Faction of = top.Parent?.Faction;
            return of != null && of != Faction.OfPlayer && !of.HostileTo(Faction.OfPlayer) && top.Tile.Valid && !top.Tile.LayerDef.isSpace;
        }

        private static string NameOf(Map m) { return m.IsPocketMap ? m.PocketMapParent?.sourceMap?.Parent?.Label ?? m.Parent.Label : m.Parent.Label; }

        private static Pawn WhoLooks(Pawn wearer, Thing shown)
        {
            return PerceptionUtility.RollWitnesses(shown, wearer, PropertySettings.witnessRadius)
                .FirstOrDefault(p => p.Faction != Faction.OfPlayer && p.HostFaction != Faction.OfPlayer && !p.HostileTo(Faction.OfPlayer));
        }

        private void LookAtTrade()
        {
            ITrader trader = TradeSession.trader;
            Pawn dealer = TradeSession.playerNegotiator;
            if (dealer == null) return;
            bool overComms = trader is PassingShip || dealer.CurJobDef == JobDefOf.UseCommsConsole;
            bool first = dealSeen != TradeSession.deal;
            dealSeen = TradeSession.deal;
            foreach (RM_WordOfAThing.Topic topic in RM_WordOfAThing.Topics)
            {
                if (first && OfTheClan(dealer))
                {
                    List<Thing> shown = Fresh(topic, ShownBy(dealer));
                    if (RM_WordKernel.WithTrader(shown.Count > 0, overComms))
                        Notice(topic, RM_WordEvent.Trader, shown, "The trader", false, overComms, NameOf(trader), dealer);
                }
                List<Thing> offered = null;
                foreach (Tradeable t in TradeSession.deal.AllTradeables)
                {
                    int left = t.CountToTransferToDestination;
                    if (!RM_WordKernel.Offered(left, TradeSession.giftMode)) continue;
                    for (int i = 0; i < t.thingsColony.Count && left > 0; i++)
                    {
                        Thing it = t.thingsColony[i];
                        left -= it.stackCount;
                        if (offered == null) offered = new List<Thing>();
                        if (it is Pawn sold) offered.AddRange(ShownBy(sold));
                        else offered.Add(it);
                    }
                }
                if (offered == null) continue;
                offered = Fresh(topic, offered);
                if (offered.Count > 0) Notice(topic, RM_WordEvent.Offer, offered, "The trader", false, overComms, NameOf(trader), dealer);
            }
        }

        private static string NameOf(ITrader trader)
        {
            string name = trader is Settlement s ? s.Label : trader.TraderName;
            Faction f = trader is Pawn p ? p.Faction : null;
            return string.IsNullOrEmpty(name) ? "a trader" : f != null && !string.IsNullOrEmpty(f.Name) ? name + " of " + f.Name : name;
        }

        // ---- somebody notices -----------------------------------------------------------------------------------------

        private void Notice(RM_WordOfAThing.Topic topic, RM_WordEvent how, List<Thing> things, string who, bool many, bool overComms, string place, LookTargets at)
        {
            int now = Find.TickManager.TicksGame;
            topic.seen?.Invoke(things, now);
            List<Pawn> bearers = how == RM_WordEvent.Offer ? new List<Pawn>() : things.Select(t => t.ParentHolder?.ParentHolder as Pawn).Distinct().ToList();
            string sentence = RM_WordKernel.Sentence(how, things.Any(t => t.ParentHolder is Pawn_ApparelTracker), place);
            RM_Word same = words.FirstOrDefault(w => w.key == topic.key && w.seenTick == now && w.sentence == sentence);
            if (same != null) { same.things.AddRange(things); return; }      // one more piece in the same trade: it is the same talk
            words.Add(new RM_Word
            {
                key = topic.key, how = how, things = things, sentence = sentence, seenTick = now,
                dueTick = RM_WordKernel.Due(now, PropertySettings.wordDelayDays, GenDate.TicksPerDay),
            });
            string names = string.Join(" and the ", things.Select(t => t.LabelNoParenthesis).Distinct().Take(2));
            Messages.Message(RM_WordKernel.Notice(who, many, overComms, names, bearers.Count == 1 ? bearers[0]?.LabelShort : null), at, MessageTypeDefOf.NeutralEvent);
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Collections.Look(ref words, "words", LookMode.Deep);
            if (Scribe.mode == LoadSaveMode.PostLoadInit && words == null) words = new List<RM_Word>();
        }
    }
}
