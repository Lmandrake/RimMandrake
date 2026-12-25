using System.Collections.Generic;
using System.Runtime.CompilerServices;
using RimWorld;
using Verse;
using Verse.AI;

namespace SharedWorkSpots
{
    /// <summary>
    /// Per map: which finished buildings share a worker spot with another building.
    /// Built on first use and kept current from the map's building spawn and despawn events.
    /// Nothing is saved, so the mod can be added to or removed from a save freely.
    /// Blueprints and frames are not in it: nobody works at them from the spot.
    /// </summary>
    public sealed class SpotRegistry
    {
        private static readonly ConditionalWeakTable<Map, SpotRegistry> byMap = new ConditionalWeakTable<Map, SpotRegistry>();

        private readonly Dictionary<IntVec3, List<Building>> usersOfCell = new Dictionary<IntVec3, List<Building>>();
        private readonly Dictionary<Building, List<IntVec3>> cellsOf = new Dictionary<Building, List<IntVec3>>();
        private readonly Dictionary<Building, List<Building>> partnersOf = new Dictionary<Building, List<Building>>();
        private static readonly List<IntVec3> tmpCells = new List<IntVec3>();
        // Tick at which a bill job last took each shared building, and how many times. Not saved.
        private readonly Dictionary<Building, int> lastBillTick = new Dictionary<Building, int>();
        private readonly Dictionary<Building, int> billStarts = new Dictionary<Building, int>();

        // Tick at which a hand-over to an idle colonist was last tried for a building; cleared when it is worked.
        private readonly Dictionary<Building, int> handOverTried = new Dictionary<Building, int>();
        public const int HandOverRetryTicks = 2500;

        // Until which tick a building handed to an idle colonist is kept free for them.
        private readonly Dictionary<Building, int> promisedUntil = new Dictionary<Building, int>();
        public const int PromiseTicks = 60;

        public bool Promised(Building b, int now)
        {
            return promisedUntil.TryGetValue(b, out int t) && now <= t;
        }

        // How long a building is kept free for a colonist who must first finish the job they are on.
        public const int BusyPromiseTicks = 600;

        public void Promise(Building b, int now, int forTicks)
        {
            promisedUntil[b] = now + forTicks;
        }

        public bool MayTryHandOver(Building b, int now)
        {
            return !handOverTried.TryGetValue(b, out int t) || now - t >= HandOverRetryTicks;
        }

        public void NoteHandOverTried(Building b, int now)
        {
            handOverTried[b] = now;
        }

        public int SharedCount => partnersOf.Count;

        public static SpotRegistry For(Map map)
        {
            if (byMap.TryGetValue(map, out var reg)) return reg;
            reg = new SpotRegistry();
            byMap.Add(map, reg);
            List<Thing> all = map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial);
            for (int i = 0; i < all.Count; i++)
            {
                if (all[i] is Building b) reg.Add(b);
            }
            // Bills already running when the table is built (a loaded save) count as a turn taken now.
            List<ReservationManager.Reservation> held = map.reservationManager.ReservationsReadOnly;
            for (int i = 0; i < held.Count; i++)
            {
                ReservationManager.Reservation r = held[i];
                if (r.Job != null && r.Job.def == JobDefOf.DoBill && r.Target.Thing is Building hb && reg.partnersOf.ContainsKey(hb))
                    reg.lastBillTick[hb] = Find.TickManager.TicksGame;
            }
            map.events.BuildingSpawned += reg.Add;
            map.events.BuildingDespawned += reg.Remove;
            map.events.ReservationAdded += reg.Notify_ReservationAdded;
            return reg;
        }

        /// <summary>The other buildings that use one of this building's worker spots, or null.</summary>
        public List<Building> PartnersOf(Building b)
        {
            return partnersOf.TryGetValue(b, out var list) ? list : null;
        }

        /// <summary>Tick at which a bill job last took this building; -1 if never since load.</summary>
        public int LastBillTick(Building b)
        {
            return lastBillTick.TryGetValue(b, out int t) ? t : -1;
        }

        public int BillStarts(Building b)
        {
            return billStarts.TryGetValue(b, out int n) ? n : 0;
        }

        /// <summary>
        /// True when the cell is a worker spot shared by two or more buildings and one of them is
        /// held by a pawn other than the one asking. Idle colonists keep off such a cell.
        /// </summary>
        public bool IsClaimedSharedSpot(IntVec3 c, Map map, Pawn asker)
        {
            if (partnersOf.Count == 0 || !usersOfCell.TryGetValue(c, out var users) || users.Count < 2) return false;
            for (int i = 0; i < users.Count; i++)
            {
                if (map.reservationManager.FirstRespectedReserver(users[i], asker) != null) return true;
            }
            return false;
        }

        private static readonly List<Pawn> tmpPawns = new List<Pawn>();

        /// <summary>
        /// A colonist has just taken a building on a shared spot. Colonists standing on that spot with nothing
        /// to do there (often the one who worked there a moment ago) walk a few cells away.
        /// </summary>
        private void SendStandersAway(Building b, Pawn claimant)
        {
            if (!SharedWorkSpotsMod.Enabled || !cellsOf.TryGetValue(b, out var cells)) return;
            Map map = b.Map;
            if (map == null) return;
            for (int i = 0; i < cells.Count; i++)
            {
                if (!usersOfCell.TryGetValue(cells[i], out var users) || users.Count < 2 || !cells[i].InBounds(map)) continue;
                ClearCellFor(claimant, cells[i], users, map);
            }
        }

        /// <summary>
        /// A pawn has stopped on a cell. If the cell is a shared spot: a colonist who came to use it has it alone
        /// (loiterers leave), and a colonist who came to loiter where someone is working moves on.
        /// </summary>
        public void Notify_Arrived(Pawn x)
        {
            if (partnersOf.Count == 0) return;
            IntVec3 c = x.Position;
            if (!usersOfCell.TryGetValue(c, out var users) || users.Count < 2) return;
            Map map = x.Map;
            if (Uses(x, users))
            {
                ClearCellFor(x, c, users, map);
                return;
            }
            if (!MayBeSentAway(x)) return;
            List<Thing> here = map.thingGrid.ThingsListAtFast(c);
            for (int j = 0; j < here.Count; j++)
            {
                if (here[j] is Pawn p && p != x && !p.pather.Moving && Uses(p, users))
                {
                    SendAway(x, c, p);
                    return;
                }
            }
        }

        private void ClearCellFor(Pawn user, IntVec3 c, List<Building> users, Map map)
        {
            tmpPawns.Clear();
            List<Thing> here = map.thingGrid.ThingsListAtFast(c);
            for (int j = 0; j < here.Count; j++)
            {
                if (here[j] is Pawn p && p != user && MayBeSentAway(p) && !Uses(p, users)) tmpPawns.Add(p);
            }
            for (int j = 0; j < tmpPawns.Count; j++) SendAway(tmpPawns[j], c, user);
            tmpPawns.Clear();
        }

        private static void SendAway(Pawn p, IntVec3 from, Pawn forWhom)
        {
            IntVec3 dest = RCellFinder.RandomWanderDestFor(p, p.Position, 4f, null, Danger.None);
            if (!dest.IsValid || dest == p.Position) return;
            Job go = JobMaker.MakeJob(JobDefOf.GotoWander, dest);
            go.locomotionUrgency = LocomotionUrgency.Walk;
            go.checkOverrideOnExpire = true;
            p.jobs.StartJob(go, JobCondition.InterruptForced, null, false, true, null, JobTag.Idle);
        }

        private static bool Uses(Pawn p, List<Building> users)
        {
            Job j = p.CurJob;
            return j != null && (IsOneOf(j.targetA, users) || IsOneOf(j.targetB, users) || IsOneOf(j.targetC, users));
        }

        private static bool IsOneOf(LocalTargetInfo t, List<Building> list)
        {
            return t.HasThing && t.Thing is Building b && list.Contains(b);
        }

        /// <summary>A colonist standing still who is only idling or relaxing, by their own choice.</summary>
        private static bool MayBeSentAway(Pawn p)
        {
            if (!p.Spawned || p.Downed || p.Drafted || p.jobs == null || p.CurJob == null || p.pather.Moving) return false;
            if (!p.RaceProps.Humanlike || p.Faction != Faction.OfPlayer || p.InMentalState || p.CurJob.playerForced) return false;
            JobDef d = p.CurJobDef;
            // Wait_MaintainPosture is the few ticks of standing that follow any finished job, before the next one is chosen.
            return d == JobDefOf.Wait_Wander || d == JobDefOf.GotoWander || d == JobDefOf.Wait_MaintainPosture || d.joyKind != null;
        }

        private void Notify_ReservationAdded(ReservationManager.Reservation r)
        {
            if (partnersOf.Count == 0 || r == null || !(r.Target.Thing is Building b) || !partnersOf.ContainsKey(b)) return;
            if (r.Claimant != null && r.Claimant.Spawned) SendStandersAway(b, r.Claimant);
            if (r.Job == null || r.Job.def != JobDefOf.DoBill) return;
            lastBillTick[b] = Find.TickManager.TicksGame;
            handOverTried.Remove(b);
            promisedUntil.Remove(b);
            billStarts.TryGetValue(b, out int n);
            billStarts[b] = n + 1;
        }

        private void Add(Building b)
        {
            if (b == null || !b.def.HasSingleOrMultipleInteractionCells || cellsOf.ContainsKey(b)) return;
            ThingUtility.InteractionCellsWhenAt(tmpCells, b.def, b.Position, b.Rotation, b.Map);
            var cells = new List<IntVec3>(tmpCells);
            cellsOf[b] = cells;
            for (int i = 0; i < cells.Count; i++)
            {
                if (!usersOfCell.TryGetValue(cells[i], out var users))
                {
                    users = new List<Building>(2);
                    usersOfCell[cells[i]] = users;
                }
                for (int j = 0; j < users.Count; j++) Link(users[j], b);
                users.Add(b);
            }
        }

        private void Remove(Building b)
        {
            if (b == null || !cellsOf.TryGetValue(b, out var cells)) return;
            cellsOf.Remove(b);
            lastBillTick.Remove(b);
            billStarts.Remove(b);
            handOverTried.Remove(b);
            promisedUntil.Remove(b);
            for (int i = 0; i < cells.Count; i++)
            {
                if (!usersOfCell.TryGetValue(cells[i], out var users)) continue;
                users.Remove(b);
                if (users.Count == 0) usersOfCell.Remove(cells[i]);
            }
            if (partnersOf.TryGetValue(b, out var partners))
            {
                partnersOf.Remove(b);
                for (int i = 0; i < partners.Count; i++)
                {
                    if (partnersOf.TryGetValue(partners[i], out var theirs))
                    {
                        theirs.Remove(b);
                        if (theirs.Count == 0) partnersOf.Remove(partners[i]);
                    }
                }
            }
        }

        private void Link(Building a, Building b)
        {
            if (a == b) return;
            LinkOneWay(a, b);
            LinkOneWay(b, a);
        }

        private void LinkOneWay(Building from, Building to)
        {
            if (!partnersOf.TryGetValue(from, out var list))
            {
                list = new List<Building>(1);
                partnersOf[from] = list;
            }
            if (!list.Contains(to)) list.Add(to);
        }
    }
}
