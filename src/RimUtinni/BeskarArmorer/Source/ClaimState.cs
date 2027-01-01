// The Mandalorian answer to stolen beskar, part 2: who holds beskar, what the word said, when the group comes, and what ends it. The rules themselves
// are in Kernel/BeskarClaimKernel.cs. They come by word only (ClaimWord.cs), and they ask for the pieces that the word named or that they see.
// When the clan no longer holds a named piece (sold, lost, destroyed), they still come, and ask who has it: one click tells them where it went, or
// that it is gone, and they go in peace. Refusal, a shot or the end of their wait brings the attack, as with a piece that the clan keeps. They do
// not go after the new holder: no mod plays that, so the letter does not promise it. The group has a hidden faction of its own, so the Blackstar Company never turns into an enemy by it.
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using RimWorld.Planet;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Utinni.BeskarArmorer
{
    [DefOf]
    public static class ClaimDefOf
    {
        public static FactionDef RUT_BeskarClaimants;
        public static JobDef RUT_HandOverBeskar;
        public static JobDef RUT_TakeBeskarBack;
        public static DutyDef RUT_BeskarStandOff;
        public static DutyDef RUT_BeskarAssault;
        public static LetterDef RUT_BeskarAsked;
        static ClaimDefOf() { DefOfHelper.EnsureInitializedInCtor(typeof(ClaimDefOf)); }
    }

    public class RM_BeskarClaim : GameComponent
    {
        private const int LookEvery = 60;
        private const int FledTicks = GenDate.TicksPerDay / 2;      // the clan left the map with it: they need this long to find it again
        public const float SpotRadius = 4.9f;

        public ClaimPhase phase;
        public float ready = -1f;          // how many the Blackstar can send now; below zero: not counted yet
        public int notBefore;
        public Map map;
        public IntVec3 spot = IntVec3.Invalid;
        public int deadline;
        public int asked;
        public bool agreed, refused, shotAt;
        public bool asksWho, answered;     // the clan had none of it when they came
        public bool unanswered;            // a word has arrived, and they have not been here about it
        public int heardTick = -1;
        public string heard = "", named = "", whoHas = "";      // how they heard, what the word named, and who has it if not the clan
        public List<Pawn> group = new List<Pawn>();

        // read again at every look
        public readonly List<Thing> held = new List<Thing>();      // what they know of, on the map of the group, in the hands or the store of the clan
        public readonly List<Thing> laid = new List<Thing>();      // set down before the group
        private HashSet<Thing> pieces = new HashSet<Thing>();      // every piece that the clan took, wherever it is now
        private readonly List<Thing> tmp = new List<Thing>();
        private bool caravanMapQueued;
        private int back;
        private bool onTheWay;             // a piece that they know of is between two places
        private const float SightRadius = 24f;

        public RM_BeskarClaim(Game game) { CompBeskarPiece.Lying.Clear(); }

        public static RM_BeskarClaim Get { get { return Current.Game?.GetComponent<RM_BeskarClaim>(); } }
        public static bool On { get { return BeskarArmorerSettings.modEnabled && BeskarArmorerSettings.claimEnabled; } }
        public int TicksLeft { get { return deadline - Find.TickManager.TicksGame; } }

        public static Faction Blackstar { get { return Find.FactionManager.FirstFactionOfDef(FactionDefOf.Pirate); } }

        public static int Towns()
        {
            Faction f = Blackstar;
            return f == null ? 0 : Find.WorldObjects.Settlements.Count(s => s.Faction == f);
        }

        public static int Full() { return BeskarClaimKernel.Full(Towns(), BeskarArmorerSettings.claimPerTown, BeskarArmorerSettings.claimLeast); }

        public override void GameComponentTick()
        {
            if (Find.TickManager.TicksGame % LookEvery == 17) Look();
        }

        public override void LoadedGame() { FindPieces(); }     // a game that loads paused shows the pieces before the first look

        /// <summary>One look: who holds what, and what the group does about it.</summary>
        public void Look()
        {
            if (phase == ClaimPhase.Quiet && !On) return;
            int full = Full();
            ready = ready < 0f ? full : BeskarClaimKernel.Refill(ready, System.Math.Max(0, full - group.Count), LookEvery, BeskarArmorerSettings.claimRefillDays);
            FindPieces();
            if (phase == ClaimPhase.Quiet) TryCome();
            else Step();
        }

        // ---- who holds what -------------------------------------------------------------------------------------------

        private void Take(Thing t)
        {
            CompBeskarPiece c = ClaimPieces.Mark(t);
            if (c == null || !BeskarClaimKernel.Held(c.forged, c.taken, true, false)) return;
            c.taken = true;
            c.fell = false;
            pieces.Add(t);
        }

        private void FindPieces()
        {
            tmp.Clear();
            foreach (Map m in Find.Maps)
                foreach (Pawn p in m.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer))
                    if (!ClaimPieces.Exempt(p)) ClaimPieces.InHandsOf(p, tmp);
            foreach (Caravan c in Find.WorldObjects.Caravans)
            {
                if (!c.IsPlayerControlled) continue;
                foreach (Pawn p in c.PawnsListForReading) if (!ClaimPieces.Exempt(p)) ClaimPieces.InHandsOf(p, tmp);
            }
            foreach (Thing t in tmp) Take(t);
            tmp.Clear();
            foreach (CompBeskarPiece c in CompBeskarPiece.Lying)
                if (BeskarClaimKernel.Held(c.forged, c.taken, ClaimPieces.InClanStore(c.parent), c.fell)) tmp.Add(c.parent);
            foreach (Thing t in tmp) Take(t);

            held.Clear();
            laid.Clear();
            back = 0;
            onTheWay = false;
            byMap.Clear();
            byCaravan.Clear();
            pieces.RemoveWhere(t =>
            {
                PieceAt at = ClaimPieces.Find_(t, group, out Map on, out Caravan with, out Thing root);
                if (at == PieceAt.Gone) return true;
                int mass = BeskarUtil.Mass(t);
                CompBeskarPiece mark = ClaimPieces.Mark(t);
                on = ClaimPieces.Above(on);
                if (at == PieceAt.WithOthers || (at == PieceAt.OnMap && !IsPlaceOfClan(on)))
                {
                    mark?.LeftTheClan();      // sold, stolen or left behind: the clan does not hold it
                    return true;
                }
                if (at == PieceAt.WithGroup) { back += mass; return false; }
                if (mark == null) return false;
                if (!mark.known) mark.known = BeskarClaimKernel.Known(false, ClaimPieces.Open(t), at == PieceAt.OnMap && on == map && InSight(root));
                if (!mark.known) return false;      // no word of it: it stays the secret of the clan
                if (at == PieceAt.OnTheWay) onTheWay = true;
                else if (at == PieceAt.WithCaravan) Add(byCaravan, with, mass);
                else if (at == PieceAt.OnMap)
                {
                    Add(byMap, on, mass);
                    if (phase == ClaimPhase.Quiet || on == map) (IsLaid(t) ? laid : held).Add(t);
                }
                return false;
            });
        }

        /// <summary>Does one of the group see it, while they are here for beskar?</summary>
        private bool InSight(Thing root)
        {
            if ((phase != ClaimPhase.Asking && phase != ClaimPhase.Attacking) || root == null || !root.Spawned || root.Map != map) return false;
            foreach (Pawn p in group)
                if (Stands(p) && p.Position.InHorDistOf(root.Position, SightRadius) && GenSight.LineOfSight(p.Position, root.Position, map)) return true;
            return false;
        }

        // ---- the word (ClaimWord.cs) ----------------------------------------------------------------------------------

        /// <summary>The word has arrived: they know the named pieces, wherever the clan keeps them now.</summary>
        public void Hear(List<Thing> things, int seenTick, string sentence)
        {
            if (!On) return;
            FindPieces();
            foreach (Thing t in pieces)
            {
                CompBeskarPiece c = ClaimPieces.Mark(t);
                if (c != null && ((c.seenTick >= 0 && c.seenTick <= seenTick) || things.Contains(t))) c.known = true;
            }
            int now = Find.TickManager.TicksGame;
            heard = heardTick == now && heard != sentence ? heard + " " + sentence : sentence;
            heardTick = now;
            named = things.Count > 0 ? ClaimPieces.Names(things) : "beskar";
            whoHas = ClaimPieces.WhoHas(things.FirstOrDefault(t => !pieces.Contains(t)));
            unanswered = true;
            FindPieces();
        }

        private readonly Dictionary<Map, int> byMap = new Dictionary<Map, int>();
        private readonly Dictionary<Caravan, int> byCaravan = new Dictionary<Caravan, int>();

        private static void Add<T>(Dictionary<T, int> d, T k, int n) { d.TryGetValue(k, out int v); d[k] = v + n; }

        private static bool IsPlaceOfClan(Map m) { return m != null && (m.IsPlayerHome || m.mapPawns.AnyColonistSpawned); }

        private bool IsLaid(Thing t) { return phase == ClaimPhase.Asking && t.Spawned && t.Map == map && t.Position.InHorDistOf(spot, SpotRadius); }

        // ---- they come ------------------------------------------------------------------------------------------------

        private void TryCome()
        {
            if (caravanMapQueued || !BeskarClaimKernel.MayCome(On, byMap.Count + byCaravan.Count > 0, unanswered, onTheWay, Find.TickManager.TicksGame, notBefore, ready) || Blackstar == null) return;
            foreach (KeyValuePair<Map, int> kv in byMap.OrderByDescending(k => k.Value).ToList()) if (TryComeTo(kv.Key)) return;
            foreach (KeyValuePair<Caravan, int> kv in byCaravan.OrderByDescending(k => k.Value).ToList()) if (TryComeTo(kv.Key)) return;
            if (byMap.Count + byCaravan.Count > 0) return;
            foreach (Map m in Find.Maps.Where(m => m.IsPlayerHome).ToList()) if (TryComeTo(m)) return;
            foreach (Caravan c in Find.WorldObjects.Caravans.Where(c => c.IsPlayerControlled).ToList()) if (TryComeTo(c)) return;
        }

        /// <summary>Nobody walks in from space, and nobody draws a weapon where the Armorer works.</summary>
        private static bool CanWalkTo(Map m) { return !(m.Parent is RM_ArmorerCovert) && m.Tile.Valid && !m.Tile.LayerDef.isSpace && !m.IsPocketMap; }

        private bool TryComeTo(Map m)
        {
            if (!CanWalkTo(m)) return false;
            if (!RCellFinder.TryFindRandomPawnEntryCell(out IntVec3 entry, m, CellFinder.EdgeRoadChance_Hostile, false, c => m.reachability.CanReachColony(c))
                && !RCellFinder.TryFindRandomPawnEntryCell(out entry, m, CellFinder.EdgeRoadChance_Hostile)) return false;
            List<Pawn> them = Make(m.Tile);
            if (them.Count == 0) return false;
            foreach (Pawn p in them) GenSpawn.Spawn(p, CellFinder.RandomClosewalkCellNear(entry, m, 8), m);
            Begin(m, them, StandOffSpot(m, entry));
            return true;
        }

        private bool TryComeTo(Caravan c)
        {
            if (!c.Tile.Valid || c.Tile.LayerDef.isSpace || !CaravanIncidentUtility.CanFireIncidentWhichWantsToGenerateMapAt(c.Tile)) return false;
            caravanMapQueued = true;
            LongEventHandler.QueueLongEvent(() =>
            {
                caravanMapQueued = false;
                if (phase != ClaimPhase.Quiet || c.Destroyed) return;
                List<Pawn> them = Make(c.Tile);
                if (them.Count == 0) return;
                Map m = CaravanIncidentUtility.SetupCaravanAttackMap(c, them, sendLetterIfRelatedPawns: false);
                Begin(m, them, them[0].Position);
                Find.TickManager.Notify_GeneratedPotentiallyHostileMap();
            }, "GeneratingMapForNewEncounter", false, null);
            return true;
        }

        private List<Pawn> Make(PlanetTile tile)
        {
            List<Pawn> them = new List<Pawn>();
            PawnKindDef kind = DefDatabase<PawnKindDef>.GetNamedSilentFail("RUT_Jawa_Blackstar_Heavy");
            if (kind == null) { Log.ErrorOnce("[BeskarArmorer] no pawn kind RUT_Jawa_Blackstar_Heavy: nobody can come for the beskar", 771204914); return them; }
            Faction blackstar = Blackstar, own = Claimants();
            int n = (int)ready;
            for (int i = 0; i < n; i++)
            {
                // made as men of the Company, for its peoples and its faith, then put under the flag of this one errand
                Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(kind, blackstar, PawnGenerationContext.NonPlayer, tile,
                    forceGenerateNewPawn: true, canGeneratePawnRelations: false, mustBeCapableOfViolence: true));
                p.SetFaction(own);
                them.Add(p);
            }
            ready -= n;
            return them;
        }

        private static Faction Claimants()
        {
            Faction f = Find.FactionManager.FirstFactionOfDef(ClaimDefOf.RUT_BeskarClaimants);
            if (f == null)
            {
                f = FactionGenerator.NewGeneratedFaction(new FactionGeneratorParms(ClaimDefOf.RUT_BeskarClaimants));
                Find.FactionManager.Add(f);
                if (Blackstar != null) f.SetRelationDirect(Blackstar, FactionRelationKind.Neutral, false);
            }
            f.SetRelationDirect(Faction.OfPlayer, FactionRelationKind.Neutral, false);
            return f;
        }

        /// <summary>On the way from the edge to the beskar, short of the clan's walls: near enough to walk to, far enough for no quarrel.</summary>
        private IntVec3 StandOffSpot(Map m, IntVec3 entry)
        {
            Thing goal = held.FirstOrDefault(t => t.MapHeld == m);
            IntVec3 to = goal != null ? goal.PositionHeld : m.Center;
            using (PawnPath path = m.pathFinder.FindPathNow(entry, to, TraverseParms.For(TraverseMode.PassDoors)))
            {
                if (path == null || !path.Found) return entry;
                List<Pawn> clan = m.mapPawns.FreeColonistsSpawned;
                List<Building> walls = m.listerBuildings.allBuildingsColonist;
                foreach (IntVec3 c in path.NodesReversed)      // from the beskar outward
                    if (c.Standable(m) && !c.InHorDistOf(to, 22f) && !c.CloseToEdge(m, 8)
                        && !walls.Any(b => b.Position.InHorDistOf(c, 16f)) && !clan.Any(p => p.Position.InHorDistOf(c, 12f))) return c;
            }
            return entry;
        }

        private void Begin(Map m, List<Pawn> them, IntVec3 at)
        {
            phase = ClaimPhase.Asking;
            map = m;
            spot = at;
            group = them;
            agreed = refused = shotAt = answered = unanswered = false;
            LordMaker.MakeNewLord(them[0].Faction, new LordJob_BeskarClaim(at), m, them);
            FindPieces();
            asksWho = held.Count + laid.Count == 0;
            Ask();
        }

        private void Ask()
        {
            deadline = Find.TickManager.TicksGame + (int)(BeskarArmorerSettings.claimWaitHours * GenDate.TicksPerHour);
            asked = held.Sum(BeskarUtil.Mass) + laid.Sum(BeskarUtil.Mass);
            int n = group.Count(Stands);
            string wait = "They wait " + BeskarArmorerSettings.claimWaitHours.ToString("0.#") + " hours. ";
            string text = asksWho
                ? n + " Mandalorians have come about beskar: " + named + ". The clan has it no longer.\n\n\"" + heard + " Who has it now?\"\n\n" + wait
                    + "Tell them, and they go. Refuse to say, shoot, or let the time run out, and all of them attack."
                : n + " Mandalorians have come for the beskar in the clan's hands: " + ClaimPieces.Names(held.Concat(laid).ToList()) + ".\n\n\"" + heard
                    + " That is ours. Set it down in front of us and we are even.\"\n\n" + wait + "Refuse, shoot, or let the time run out, and all of them attack.";
            Find.LetterStack.ReceiveLetter((ChoiceLetter_BeskarAsked)LetterMaker.MakeLetter(asksWho ? "Who has the beskar?" : "Give back the beskar", text,
                ClaimDefOf.RUT_BeskarAsked, new LookTargets(group), group[0].Faction));
        }

        // ---- what ends it ---------------------------------------------------------------------------------------------

        private bool Stands(Pawn p) { return p != null && p.Spawned && p.Map == map && !p.Dead && !p.Downed && !p.IsPrisoner && p.Faction?.def == ClaimDefOf.RUT_BeskarClaimants; }

        private void Step()
        {
            if (map == null || !Find.Maps.Contains(map)) { MapIsGone(); return; }
            if (asksWho && phase == ClaimPhase.Asking && held.Count + laid.Count > 0)
            {
                asksWho = false;      // they came to ask who has it, and now they see another piece on the clan
                heard = "We see it on you.";
                Ask();
            }
            Rejoin();
            int holdsNow = held.Sum(BeskarUtil.Mass), laidNow = laid.Sum(BeskarUtil.Mass);
            if (phase == ClaimPhase.Asking) asked = System.Math.Max(asked, holdsNow + laidNow + back);
            ClaimReading now = new ClaimReading
            {
                on = On, refused = refused, shotAt = shotAt, standing = group.Count(Stands), held = holdsNow, laid = laidNow, back = back,
                asked = asked, ticksLeft = TicksLeft, carrying = map.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer).Any(IsHandingOver),
                asksWho = asksWho, answered = answered, clanStanding = map.mapPawns.FreeColonistsSpawned.Count(p => !p.Downed),
            };
            ClaimStep step = BeskarClaimKernel.Decide(phase, now);
            if (step == ClaimStep.Attack) Attack(BeskarClaimKernel.Cause(now));
            else if (step == ClaimStep.Even) GoHome();
            else if (step == ClaimStep.Lost) Finish();
            else if (phase == ClaimPhase.Asking && agreed) SendCarriers(false);
        }

        /// <summary>Two of the game's own ways leave a man behind. One who was down and stands again has lost his group, and wanders off uncounted.
        /// And when the group is told to go, the one who stands at the edge leaves at once, which shifts the list that the game is walking: the next
        /// man never gets the order and waits on the map for good. Both take their place again, at every look.</summary>
        private void Rejoin()
        {
            Lord lord = map.lordManager.lords.FirstOrDefault(l => l.LordJob is LordJob_BeskarClaim);
            List<Pawn> strays = group.Where(p => Stands(p) && !p.InMentalState && p.GetLord() == null).ToList();
            if (strays.Count > 0 && lord != null) foreach (Pawn p in strays) lord.AddPawn(p);
            else if (strays.Count > 0)
            {
                lord = LordMaker.MakeNewLord(strays[0].Faction, new LordJob_BeskarClaim(spot), map, strays);
                if (phase == ClaimPhase.Attacking) lord.ReceiveMemo(LordJob_BeskarClaim.MemoAttack);
                else if (phase == ClaimPhase.Leaving) lord.ReceiveMemo(LordJob_BeskarClaim.MemoGo);
            }
            foreach (Pawn p in strays) p.jobs?.EndCurrentJob(JobCondition.InterruptForced);      // on his own he was on his way off the map
            if (phase == ClaimPhase.Leaving && lord != null && lord.ownedPawns.Any(p => p.mindState.duty?.def != DutyDefOf.ExitMapBest)) lord.CurLordToil.UpdateAllDuties();
        }

        private void Attack(ClaimCause cause)
        {
            phase = ClaimPhase.Attacking;
            group[0].Faction.SetRelationDirect(Faction.OfPlayer, FactionRelationKind.Hostile, false);
            map.lordManager.lords.FirstOrDefault(l => l.LordJob is LordJob_BeskarClaim)?.ReceiveMemo(LordJob_BeskarClaim.MemoAttack);
            Find.LetterStack.ReceiveLetter("The Mandalorians attack",
                (cause == ClaimCause.ClanShot ? "The clan shot first. " : cause == ClaimCause.ClanRefused ? "The clan refused. "
                    : cause == ClaimCause.AllGone ? "The beskar is gone. " : cause == ClaimCause.SomeGone ? "Some of the beskar is gone. " : "The time is over. ")
                + (asksWho ? "All of them attack, and they go when nobody of the clan stands."
                    : "All of them attack. They take the beskar that they reach, and they go when they have all of it."),
                LetterDefOf.ThreatBig, new LookTargets(group.Where(Stands)), group[0].Faction);
        }

        private void GoHome()
        {
            bool gotIt = back > 0;
            foreach (Thing t in pieces)
            {
                // theirs again: if one of them falls on the way out, his load lies untouched like the armour of any fallen man
                if (ClaimPieces.Find_(t, group, out _, out _, out _) != PieceAt.WithGroup) continue;
                CompBeskarPiece c = ClaimPieces.Mark(t);
                if (c != null) { c.LeftTheClan(); c.fell = true; }
            }
            pieces.RemoveWhere(t => !(ClaimPieces.Mark(t)?.taken ?? false));
            phase = ClaimPhase.Leaving;
            notBefore = 0;
            Claimants();
            map.lordManager.lords.FirstOrDefault(l => l.LordJob is LordJob_BeskarClaim)?.ReceiveMemo(LordJob_BeskarClaim.MemoGo);
            if (asksWho) Messages.Message("The Mandalorians have heard what they wanted to know. They leave.", new LookTargets(group.Where(Stands)), MessageTypeDefOf.NeutralEvent);
            else if (gotIt) Messages.Message("The Mandalorians have their beskar. They leave, and it is even.", new LookTargets(group.Where(Stands)), MessageTypeDefOf.PositiveEvent);
        }

        private void Finish()
        {
            bool beaten = phase != ClaimPhase.Leaving;
            Claimants();
            if (beaten)
            {
                notBefore = Find.TickManager.TicksGame + (int)(BeskarArmorerSettings.claimReturnDays * GenDate.TicksPerDay);
                if (held.Count + laid.Count > 0)
                    Find.LetterStack.ReceiveLetter("The Mandalorians are beaten",
                        "None of them still stands. The clan still holds beskar, so more of them will come, all that there are by then.", LetterDefOf.NeutralEvent);
            }
            Clear();
        }

        private void MapIsGone()
        {
            ready += group.Count(p => p != null && !p.Dead && !p.Destroyed && p.Faction?.def == ClaimDefOf.RUT_BeskarClaimants);
            if (phase != ClaimPhase.Leaving) notBefore = Find.TickManager.TicksGame + FledTicks;
            Claimants();
            Clear();
        }

        private void Clear()
        {
            phase = ClaimPhase.Quiet;
            map = null;
            spot = IntVec3.Invalid;
            asked = 0;
            agreed = refused = shotAt = asksWho = answered = false;
            group = new List<Pawn>();
        }

        public bool Took(Thing t) { return pieces.Contains(t); }

        /// <summary>For the live proof: as on the first day.</summary>
        public void Forget()
        {
            Clear();
            pieces.Clear();
            ready = -1f;
            notBefore = 0;
            unanswered = false;
            heardTick = -1;
            heard = named = whoHas = "";
        }

        /// <summary>One of them walked off the map: the Blackstar can send him again.</summary>
        public void Notify_WentHome(Pawn p) { if (group.Remove(p)) ready += 1f; }

        // ---- the hand-over --------------------------------------------------------------------------------------------

        public void Refuse() { if (phase == ClaimPhase.Asking) refused = true; }

        /// <summary>The clan says who has it.</summary>
        public void Answer() { if (phase == ClaimPhase.Asking && asksWho) answered = true; }

        public void Agree()
        {
            if (phase != ClaimPhase.Asking || asksWho) return;
            agreed = true;
            FindPieces();
            SendCarriers(true);
        }

        private static bool IsHandingOver(Pawn p) { return p.CurJobDef == ClaimDefOf.RUT_HandOverBeskar; }

        private bool CanCarry(Pawn p, Thing root)
        {
            return p.Spawned && !p.Downed && !p.InMentalState && p.RaceProps.Humanlike && !p.IsPrisoner && p.health.capacities.CapableOf(PawnCapacityDefOf.Manipulation)
                && !IsHandingOver(p) && BeskarClaimKernel.MayBeSent(ClaimPieces.Exempt(p)) && (root == p || p.CanReach(root, PathEndMode.Touch, Danger.Deadly)) && p.Map.reachability.CanReach(p.Position, spot, PathEndMode.Touch, TraverseParms.For(p));
        }

        /// <summary>He who wears a piece brings it himself; the nearest free Jawa brings the rest. Only the word of the player takes a
        /// drafted pawn from his post: afterwards a drafted pawn is left alone.</summary>
        private void SendCarriers(bool evenDrafted)
        {
            HashSet<Thing> spoken = new HashSet<Thing>(map.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer).Where(IsHandingOver).Select(p => p.CurJob.targetA.Thing));
            foreach (Thing t in held.ToList())
            {
                if (spoken.Contains(t)) continue;
                ClaimPieces.Find_(t, group, out Map on, out _, out Thing root);
                if (on != map || root == null) continue;
                Pawn carrier = root is Pawn w && CanCarry(w, w) && (evenDrafted || !w.Drafted) ? w : null;
                if (carrier == null && root is Pawn busy && !busy.Downed && busy.RaceProps.Humanlike) continue;      // he brings it when he is free
                if (carrier == null)
                    carrier = map.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer).Where(p => p.IsColonist && (evenDrafted || !p.Drafted) && CanCarry(p, root)
                        && p.CanReserve(root)).OrderBy(p => p.Drafted).ThenBy(p => p.Position.DistanceToSquared(root.Position)).FirstOrDefault();
                if (carrier == null) continue;
                if (carrier.Drafted) carrier.drafter.Drafted = false;
                Job job = JobMaker.MakeJob(ClaimDefOf.RUT_HandOverBeskar, t, spot, root);
                job.count = t.stackCount;
                job.playerForced = true;
                carrier.jobs.StartJob(job, JobCondition.InterruptForced);
            }
        }

        // ---- what one of them takes back ------------------------------------------------------------------------------

        /// <summary>While they wait: what was set down before them. In the fight: what lies, or is held by nobody who can stand.</summary>
        public Thing NextPieceFor(Pawn p, out Thing root)
        {
            Thing best = null;
            root = null;
            float near = float.MaxValue;
            if (phase != ClaimPhase.Attacking && phase != ClaimPhase.Asking) return null;
            foreach (Thing t in phase == ClaimPhase.Attacking ? held : laid)
            {
                if (ClaimPieces.Find_(t, group, out Map on, out _, out Thing r) != PieceAt.OnMap || on != p.Map || r == null) continue;
                if (r is Pawn w && !w.Downed && w.RaceProps.Humanlike) continue;
                float d = p.Position.DistanceToSquared(r.Position);
                if (d >= near || !p.CanReserve(r) || !p.CanReach(r, PathEndMode.Touch, Danger.Deadly)) continue;
                best = t;
                root = r;
                near = d;
            }
            return best;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref phase, "phase");
            Scribe_Values.Look(ref ready, "ready", -1f);
            Scribe_Values.Look(ref notBefore, "notBefore");
            Scribe_References.Look(ref map, "map");
            Scribe_Values.Look(ref spot, "spot", IntVec3.Invalid);
            Scribe_Values.Look(ref deadline, "deadline");
            Scribe_Values.Look(ref asked, "asked");
            Scribe_Values.Look(ref agreed, "agreed");
            Scribe_Values.Look(ref refused, "refused");
            Scribe_Values.Look(ref shotAt, "shotAt");
            Scribe_Values.Look(ref asksWho, "asksWho");
            Scribe_Values.Look(ref answered, "answered");
            Scribe_Values.Look(ref unanswered, "unanswered");
            Scribe_Values.Look(ref heardTick, "heardTick", -1);
            Scribe_Values.Look(ref heard, "heard", "");
            Scribe_Values.Look(ref named, "named", "");
            Scribe_Values.Look(ref whoHas, "whoHas", "");
            Scribe_Collections.Look(ref group, "group", LookMode.Reference);
            Scribe_Collections.Look(ref pieces, "pieces", LookMode.Reference);      // one in a chest is in nobody's hand and on no ground
            if (Scribe.mode != LoadSaveMode.PostLoadInit) return;
            if (pieces == null) pieces = new HashSet<Thing>();
            pieces.Remove(null);
            if (group == null) group = new List<Pawn>();
            group.RemoveAll(p => p == null);
        }
    }
}
