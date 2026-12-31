using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Unity.Collections;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.StarWars.JawaRules
{
    /// <summary>One load and the two who carry it. The lead holds the thing in the game's own haul job; the second keeps at its other end.</summary>
    public class RSW_LoadPair : IExposable
    {
        public Pawn lead, second;
        public Thing thing;
        public int lastWork;
        public bool lifted;
        /// <summary>The second came to a load that was already in one pair of hands, for whatever work: it is not set down when he leaves.</summary>
        public bool joined;
        public bool arrived;
        /// <summary>Both have it in their hands: a second who joins on the way has to catch up first.</summary>
        public bool Together => Carrying && (!joined || arrived);

        public bool Carrying => lead?.carryTracker?.CarriedThing != null && lead.carryTracker.CarriedThing == thing;
        public void ExposeData()
        {
            Scribe_References.Look(ref lead, "lead");
            Scribe_References.Look(ref second, "second");
            Scribe_References.Look(ref thing, "thing");
            Scribe_Values.Look(ref lastWork, "lastWork");
            Scribe_Values.Look(ref lifted, "lifted");
            Scribe_Values.Look(ref joined, "joined");
            Scribe_Values.Look(ref arrived, "arrived");
        }
    }

    /// <summary>A load that is too heavy for one small body. Nobody takes it up by himself for a haul: it becomes a call for a second, and the game's own
    /// haul follows when the second is there. When the player orders it and nobody can come, or other work needs it (a butcher's bill, a crate to set up, a
    /// caravan, a kill far from home), he drags it alone at less than half his speed, and whoever has free hands on the way joins him.</summary>
    public static class RSW_Loads
    {
        public const float PairSpeed = 0.8f, DragSpeed = 0.4f;
        private const int CallRadius = 45, Grace = 90;

        public static List<RSW_LoadPair> pairs = new List<RSW_LoadPair>();
        /// <summary>Loads that found no second: when that was last so, and why. Shown on the load; not saved, the next look finds it again.</summary>
        public static readonly Dictionary<Thing, (int tick, string why)> waiting = new Dictionary<Thing, (int, string)>();
        private static bool plain;      // the game's own answer is wanted

        public static void Reset() { pairs = new List<RSW_LoadPair>(); waiting.Clear(); tried.Clear(); ways.Clear(); refused.Clear(); parted.Clear(); }

        /// <summary>Where a walker is between two squares, from the walk itself: the drawn place stands still while nobody looks at him.</summary>
        public static Vector3 At(Pawn p)
        {
            Vector3 a = p.Position.ToVector3();
            Pawn_PathFollower w = p.pather;
            if (w == null || !w.Moving || !w.nextCell.IsValid || w.nextCell == p.Position || w.nextCellCostTotal <= 0f) return a;
            return Vector3.Lerp(a, w.nextCell.ToVector3(), 1f - w.nextCellCostLeft / w.nextCellCostTotal);
        }
        public static float Apart(Pawn a, Pawn b) => (At(a) - At(b)).magnitude;

        public static float Mass(Thing t) => t.GetStatValue(StatDefOf.Mass);
        public static float Limit(Pawn p) => p.GetStatValue(StatDefOf.CarryingCapacity);
        /// <summary>Flesh only: a small droid lifts with motors, and one that is bolted may not call a person to help it.</summary>
        public static bool TooHeavy(Pawn p, Thing t) => p.RaceProps.IsFlesh && RSW_JawaRulesSettings.tooBigEnabled && t.def.stackLimit == 1 && RSW_TooBig.Small(p) && Mass(t) > Limit(p);

        /// <summary>What he drags alone: the thing in his hands, or a single piece in his pack (a caravan is packed that way). A living person is no load:
        /// nobody is slower for a friend whom he carries out of danger.</summary>
        public static Thing Dragged(Pawn p)
        {
            if (p.Faction != Faction.OfPlayerSilentFail || !p.Spawned || !RSW_TooBig.Small(p)) return null;
            Thing t = p.carryTracker?.CarriedThing;
            if (t != null && !(t is Pawn) && TooHeavy(p, t)) return pairs.Count > 0 && Of(p) is RSW_LoadPair e && e.lead == p && e.Together ? null : t;
            ThingOwner<Thing> pack = p.inventory?.innerContainer;
            if (pack != null) for (int i = 0; i < pack.Count; i++) if (pack[i].def.stackLimit == 1 && !(pack[i] is Pawn) && TooHeavy(p, pack[i])) return pack[i];
            return null;
        }

        private static readonly Dictionary<int, int> tried = new Dictionary<int, int>();     // who found nobody: asked again after a while, for each look can cost a way over the map
        /// <summary>Whoever drags a load alone gets a second on the way, if one with free hands can still be of use.</summary>
        public static void JoinDraggers()
        {
            int now = Find.TickManager.TicksGame;
            foreach (Map map in Find.Maps)
            {
                List<Pawn> all = map.mapPawns.FreeColonistsSpawned;
                for (int i = 0; i < all.Count; i++)
                {
                    Pawn p = all[i];
                    Thing t = p.carryTracker?.CarriedThing;
                    if (t == null || t is Pawn || p.Drafted || !p.pather.Moving || Of(p) != null || !TooHeavy(p, t)) continue;
                    LocalTargetInfo to = p.pather.Destination;
                    float left = to.Cell.DistanceTo(p.Position);
                    if (left < 8f || (tried.TryGetValue(p.thingIDNumber, out int last) && now - last < 250)) continue;
                    Pawn s = FindSecond(p, t, to, p.CurJob?.playerForced == true, out _, Mathf.Min(CallRadius, left * 1.5f));
                    if (s == null) { tried[p.thingIDNumber] = now; continue; }
                    pairs.Add(new RSW_LoadPair { lead = p, second = s, thing = t, lastWork = now, lifted = true, joined = true });
                    s.jobs.StartJob(JobMaker.MakeJob(JawaKitDefOf.RSW_CarryWith, p, t), JobCondition.InterruptForced);
                }
            }
        }

        public static RSW_LoadPair Of(Pawn p)
        {
            for (int i = 0; i < pairs.Count; i++) if (pairs[i].lead == p || pairs[i].second == p) return pairs[i];
            return null;
        }

        /// <summary>Idle, or at work that can wait. At an order of the player only one who was not himself ordered is taken.</summary>
        public static bool FreeHands(Pawn lead, Pawn s, bool ordered)
        {
            RSW_LoadPair e = Of(s);
            bool justDone = DoneWith(lead, s);
            if (s.Drafted || (e != null && !justDone) || JawaKitMemory.Instance.SteadiesSomebody(s) || Dragged(s) != null) return false;
            if (!s.health.capacities.CapableOf(PawnCapacityDefOf.Manipulation)) return false;
            if (s.RaceProps.Humanlike && s.WorkTagIsDisabled(WorkTags.Hauling)) return false;
            // who has Hauling off in the Work tab is left alone, unless the player orders the load carried
            if (!ordered && s.workSettings != null && s.workSettings.EverWork && !s.workSettings.WorkIsActive(WorkTypeDefOf.Hauling)) return false;
            Job j = s.CurJob;
            if (j == null || justDone || j.def == JawaKitDefOf.RSW_CarryWith) return true;       // his last load is down, he lets go at his next tick
            if (j.def == JawaKitDefOf.RSW_CallSecond) return false;                              // he is calling somebody himself: two callers must not take each other
            if (j.playerForced || !j.def.casualInterruptible) return false;
            if (j.def == JobDefOf.Wait_Wander || j.def == JobDefOf.GotoWander) return true;
            if (ordered && j.def.joyKind != null) return true;       // a stroll or a game ends when the player gives an order
            WorkTypeDef w = j.workGiverDef?.workType;
            if (w == WorkTypeDefOf.Doctor || w == WorkTypeDefOf.Firefighter) return false;      // nobody leaves a patient or a fire for a load
            return w != null && (ordered || w == WorkTypeDefOf.Hauling || w == WorkTypeDefOf.Cleaning);
        }

        /// <summary>These two have just set a load down: the same helper is there for the next one.</summary>
        public static bool DoneWith(Pawn lead, Pawn s)
        {
            RSW_LoadPair e = Of(s);
            return e != null && e.lead == lead && e.second == s && !e.Carrying;
        }

        /// <summary>The load or the place it goes to is forbidden to him, or lies outside his allowed area.</summary>
        public static bool Barred(Pawn s, Thing t, LocalTargetInfo store) =>
            t.IsForbidden(s) || (store.IsValid && ClosedTo(s, store));

        private static bool ClosedTo(Pawn s, LocalTargetInfo store) => store.HasThing ? store.Thing.IsForbidden(s) : store.Cell.IsForbidden(s);

        private const int RefusedFor = 7500, PartedFor = 2500;
        /// <summary>A load that these two had to set down before closed ground. They try it again after three hours, or when an area has changed.</summary>
        private static readonly Dictionary<(Thing, int, int), (int tick, int size, bool parted)> refused = new Dictionary<(Thing, int, int), (int, int, bool)>();
        /// <summary>When these two last lost each other on the way with this load. Once is a door that closed; twice in an hour is a way that they cannot walk together.</summary>
        private static readonly Dictionary<(Thing, int, int), int> parted = new Dictionary<(Thing, int, int), int>();
        private static (Thing, int, int) Two(Pawn a, Pawn b, Thing t) => (t, Mathf.Min(a.thingIDNumber, b.thingIDNumber), Mathf.Max(a.thingIDNumber, b.thingIDNumber));
        /// <summary>Told apart by number too: another area may be as large.</summary>
        private static int Ground(Pawn p) { Area a = PathUtility.GetAllowedArea(p); return a == null ? 0 : Gen.HashCombineInt(a.ID, a.TrueCount); }
        /// <summary>Not a xor: two who share one area would always give 0, whatever is done to it.</summary>
        private static int Ground(Pawn a, Pawn b) => a.thingIDNumber < b.thingIDNumber ? Gen.HashCombineInt(Ground(a), Ground(b)) : Gen.HashCombineInt(Ground(b), Ground(a));

        private static void Refuse(RSW_LoadPair e)
        {
            int now = Find.TickManager.TicksGame;
            refused[Two(e.lead, e.second, e.thing)] = (now, Ground(e.lead, e.second), false);
            if (!e.joined) waiting[e.thing] = (now, "RSW_Load_OutsideArea".Translate());
        }

        private static void Parted(RSW_LoadPair e)
        {
            if (!e.Carrying || e.lead == null || e.second == null || e.second.Drafted || e.lead.Drafted) return;
            int now = Find.TickManager.TicksGame;
            var two = Two(e.lead, e.second, e.thing);
            if (parted.TryGetValue(two, out int last) && now - last < PartedFor) refused[two] = (now, Ground(e.lead, e.second), true);
            parted[two] = now;
        }

        private static bool Refused(Pawn lead, Pawn s, Thing t, out bool lost)
        {
            lost = false;
            if (refused.Count == 0 || !refused.TryGetValue(Two(lead, s, t), out var r)) return false;
            lost = r.parted;
            if (Find.TickManager.TicksGame - r.tick < (lost ? PartedFor : RefusedFor) && r.size == Ground(lead, s)) return true;
            refused.Remove(Two(lead, s, t));
            return false;
        }

        private static readonly Dictionary<(Thing, Pawn, Pawn), (int tick, IntVec3 from, LocalTargetInfo to, Area area, Area mine, int size, bool closed)> ways
            = new Dictionary<(Thing, Pawn, Pawn), (int, IntVec3, LocalTargetInfo, Area, Area, int, bool)>();

        /// <summary>The load can only come to its place over ground that is closed to one of the two. Nobody carries over it, so they do not begin.</summary>
        public static bool WayClosed(Pawn lead, Pawn s, Thing t, LocalTargetInfo store)
        {
            Area area = PathUtility.GetAllowedArea(s), mine = PathUtility.GetAllowedArea(lead);
            if ((area == null && mine == null) || !store.IsValid || t.MapHeld != lead.Map) return false;
            int now = Find.TickManager.TicksGame, size = (area?.TrueCount ?? 0) + (mine?.TrueCount ?? 0);
            var key = (t, lead, s);
            if (ways.TryGetValue(key, out var w) && now - w.tick < 250 && w.from == t.PositionHeld && w.to == store && w.area == area && w.mine == mine && w.size == size) return w.closed;
            bool closed = false;
            // the first square is where the load lies: it may be lifted from beside an area
            RSW_SharedWay grid = RSW_SharedWay.For(lead.Map, area, mine, null);
            PawnPath path = lead.Map.pathFinder.FindPathNow(t.PositionHeld, store, TraverseParms.For(lead), null, store.HasThing ? PathEndMode.Touch : PathEndMode.OnCell, grid);
            if (path.Found) foreach (IntVec3 c in path.NodesReversed) if ((area != null && !area[c]) || (mine != null && !mine[c])) { closed = true; break; }
            path.Dispose();
            grid?.Free();       // this way was found at once, no thread reads its grid any more
            if (ways.Count > 200) ways.RemoveAll(o => now - o.Value.tick >= 250);
            ways[key] = (now, t.PositionHeld, store, area, mine, size, closed);
            return closed;
        }

        /// <summary>The nearest one who can come. By themselves they come from no farther than the reach, measured from the one who calls or from the load,
        /// whichever is nearer; when the player orders the haul they come from anywhere.</summary>
        public static Pawn FindSecond(Pawn lead, Thing t, LocalTargetInfo store, bool ordered, out string why, float reach = 0f)
        {
            Pawn best = null;
            bool held = !t.Spawned;
            LocalTargetInfo at = held ? (LocalTargetInfo)lead : t;
            float bestDist = reach > 0f ? reach * reach : ordered ? float.MaxValue : CallRadius * CallRadius, mass = Mass(t), mine = Limit(lead);
            bool weak = false, barred = false;
            foreach (Pawn s in lead.Map.mapPawns.SpawnedPawnsInFaction(lead.Faction))
            {
                float d = Mathf.Min(s.Position.DistanceToSquared(lead.Position), s.Position.DistanceToSquared(t.PositionHeld));
                if (d > bestDist || !RSW_TooBig.CanBeSecond(lead, s) || !FreeHands(lead, s, ordered)) continue;
                if (mine + Limit(s) < mass) { weak = true; continue; }
                if (Barred(s, t, store)) { barred = true; continue; }
                if (!s.CanReach(at, PathEndMode.Touch, Danger.Some)) continue;
                if ((!ordered || held) && Refused(lead, s, t, out bool lost)) { barred |= !lost; continue; }
                if (WayClosed(lead, s, t, store)) { barred = true; continue; }
                best = s; bestDist = d;
            }
            why = best != null ? null : (barred ? "RSW_Load_OutsideArea" : weak ? "RSW_Load_TooHeavyForTwo" : "RSW_Load_NoHands").Translate();
            return best;
        }

        /// <summary>The haul order that the game would give to anybody, with no question of weight.</summary>
        public static Job PlainHaul(Pawn p, Thing t, bool forced)
        {
            plain = true;
            try { return HaulAIUtility.HaulToStorageJob(p, t, forced); }
            finally { plain = false; }
        }

        public static void Judge(Pawn p, Thing t, bool forced, ref Job job)
        {
            if (plain || job == null || p.Faction != Faction.OfPlayerSilentFail || !TooHeavy(p, t)) return;
            LocalTargetInfo store = job.targetB;
            Job alone = job;
            job = null;
            for (int i = 0; i < pairs.Count; i++)
                if (pairs[i].thing == t)
                {
                    if (pairs[i].lead != p && pairs[i].second != p) JobFailReason.Is("RSW_Load_Taken".Translate());
                    return;
                }
            Pawn s = FindSecond(p, t, store, forced, out string why);
            if (s == null)
            {
                // it costs him, but the player's word is enough
                if (forced) { job = alone; return; }
                waiting[t] = (Find.TickManager.TicksGame, why + ". " + "RSW_Load_OrderAlone".Translate());
                JobFailReason.Is(why);
                return;
            }
            job = JobMaker.MakeJob(JawaKitDefOf.RSW_CallSecond, t, s);
        }

        public static void Begin(Pawn lead, Pawn second, Thing t)
        {
            // the old pairs go first and the new one stands before any job changes hands: a job that ends here must not look for work and find these two free
            var left = new List<RSW_LoadPair>();
            foreach (Pawn p in new[] { lead, second }) { RSW_LoadPair old = Of(p); if (old != null) { pairs.Remove(old); if (old.lead != lead && old.lead != second) left.Add(old); } }
            waiting.Remove(t);
            pairs.Add(new RSW_LoadPair { lead = lead, second = second, thing = t, lastWork = Find.TickManager.TicksGame });
            second.jobs.StartJob(JobMaker.MakeJob(JawaKitDefOf.RSW_CarryWith, lead, t), JobCondition.InterruptForced);
            foreach (RSW_LoadPair old in left) SetDown(old);
        }

        /// <summary>The pair is over. The second sees that at his own next tick and looks for work then, never in the middle of the lead's change of jobs.
        /// If he was lost on the way, the lead sets the load down.</summary>
        public static void End(RSW_LoadPair e, bool endLead = true)
        {
            // never from inside the lead's own job: the game would end the job that follows
            if (pairs.Remove(e) && endLead) SetDown(e);
        }

        private static void SetDown(RSW_LoadPair e)
        {
            // the player's order stands though the second is gone: the caller looks for another at his next tick
            if (e.lead?.CurJob is Job call && call.def == JawaKitDefOf.RSW_CallSecond && call.playerForced && call.count != 2 && !e.lead.Drafted) return;
            if (!e.joined && e.lead != null && e.lead.Spawned && !e.lead.Dead && e.thing != null && (e.Carrying || e.lead.CurJob?.targetA.Thing == e.thing)) e.lead.jobs.EndCurrentJob(JobCondition.InterruptForced);
        }

        /// <summary>One of the two is about to step on ground that is closed to him or to the other. Where they stand does not count: a load at the
        /// edge of an area is lifted from beside it.</summary>
        private static bool LeadsOut(RSW_LoadPair e) => StepsOut(e.lead, e) || StepsOut(e.second, e);
        private static bool StepsOut(Pawn p, RSW_LoadPair e)
        {
            IntVec3 c = p.pather.nextCell;
            return p.pather.Moving && c.IsValid && c != p.Position && c.InBounds(p.Map) && ((!e.joined && c.IsForbidden(e.lead)) || c.IsForbidden(e.second));
        }

        public static void Watch()
        {
            int now = Find.TickManager.TicksGame;
            for (int i = pairs.Count - 1; i >= 0; i--)
            {
                if (i >= pairs.Count) continue;
                RSW_LoadPair e = pairs[i];
                if (e.lead == null || e.second == null || e.thing == null || e.thing.Destroyed || !e.lead.Spawned || e.lead.Dead || e.lead.Downed || e.lead.Drafted
                    || !RSW_TooBig.CanBeSecond(e.lead, e.second) || e.second.CurJobDef != JawaKitDefOf.RSW_CarryWith) { if (e.thing != null && !e.thing.Destroyed) Parted(e); End(e); continue; }
                if (e.joined)
                {
                    if (!e.Carrying) { End(e, false); continue; }
                    if (!e.arrived) { e.arrived = Apart(e.lead, e.second) < 2.9f; continue; }
                    if (!e.second.Position.InHorDistOf(e.lead.Position, 6f)) { Parted(e); End(e, false); }
                    else if (LeadsOut(e)) { Refuse(e); End(e, false); }
                    continue;
                }
                Job j = e.lead.CurJob;
                if (e.Carrying) e.lifted = true;
                else if (e.lifted) { End(e, false); continue; }     // it lies where it belongs
                if (j != null && j.targetA.Thing == e.thing) e.lastWork = now;
                if (now - e.lastWork > Grace) { End(e); continue; }
                if (e.Carrying && !e.second.Position.InHorDistOf(e.lead.Position, 6f)) { Parted(e); End(e); continue; }
                // his allowed area may have changed since he was called, or the way turned: the load is set down before he has to step on closed ground
                if (j == null || j.targetA.Thing != e.thing) continue;
                if (e.Carrying ? j.targetB.IsValid && ClosedTo(e.second, j.targetB) || LeadsOut(e) : e.thing.IsForbidden(e.second)) { Refuse(e); End(e); }     // first the refusal: the lead looks for work the moment his job ends
            }
            if (parted.Count > 0 && now % 2500 == 0) parted.RemoveAll(r => r.Key.Item1.Destroyed || now - r.Value > PartedFor);
            if (refused.Count > 0 && now % 2500 == 0) refused.RemoveAll(r => r.Key.Item1.Destroyed || now - r.Value.tick > RefusedFor);
            if (waiting.Count > 0) foreach (Thing t in waiting.Where(w => w.Key.Destroyed || !w.Key.Spawned || now - w.Value.tick > 900).Select(w => w.Key).ToList()) waiting.Remove(t);
        }

        /// <summary>The mark of two hands over each load that waits, and over a lead whose second is still on the way.</summary>
        public static void DrawMarks(Action<Vector3> mark)
        {
            Map map = Find.CurrentMap;
            foreach (Thing t in waiting.Keys) if (t.Spawned && t.Map == map && !t.Position.Fogged(map)) mark(t.DrawPos);
            for (int i = 0; i < pairs.Count; i++)
                if (pairs[i].lead != null && pairs[i].lead.Spawned && pairs[i].lead.Map == map && pairs[i].lead.CurJobDef == JawaKitDefOf.RSW_CallSecond) mark(pairs[i].lead.DrawPos);
        }
    }

    /// <summary>One way for two. Ground that is closed to either is dear to both, and the second keeps near the way that the lead has found: two people who
    /// each look for their own way round a long wall part at its middle.</summary>
    public class RSW_SharedWay : PathRequest.IPathGridCustomizer
    {
        private const ushort Closed = 5000, Aside = 60;
        private const int Beside = 2;
        private NativeArray<ushort> grid;
        public NativeArray<ushort> GetOffsetGrid() => grid;

        // the game reads a grid on other threads for some ticks after the way was asked for, so a grid is used again later and never freed
        private static readonly List<(int tick, NativeArray<ushort> grid)> used = new List<(int, NativeArray<ushort>)>();
        private static ushort[] cells;

        public void Free()
        {
            for (int i = used.Count - 1; i >= 0; i--) if (used[i].grid == grid) { used[i] = (int.MinValue / 2, grid); return; }
        }

        /// <summary>Null when nothing binds them: no area, and no way of the lead to keep to.</summary>
        public static RSW_SharedWay For(Map map, Area a, Area b, PawnPath along)
        {
            if (a == null && b == null && along == null) return null;
            int n = map.cellIndices.NumGridCells, now = Find.TickManager.TicksGame;
            if (cells == null || cells.Length != n) cells = new ushort[n];
            ushort far = along != null ? Aside : (ushort)0;
            for (int i = 0; i < n; i++) cells[i] = far;
            if (along != null)
                foreach (IntVec3 c in along.NodesReversed)
                    foreach (IntVec3 near in CellRect.CenteredOn(c, Beside)) if (near.InBounds(map)) cells[map.cellIndices.CellToIndex(near)] = 0;
            if (a != null || b != null)
                for (int i = 0; i < n; i++) if ((a != null && !a[i]) || (b != null && !b[i])) cells[i] = Closed;
            var way = new RSW_SharedWay();
            for (int i = 0; i < used.Count && !way.grid.IsCreated; i++)
                if (used[i].grid.Length == n && (now - used[i].tick > 2500 || now < used[i].tick)) { way.grid = used[i].grid; used.RemoveAt(i); }
            if (!way.grid.IsCreated) way.grid = new NativeArray<ushort>(n, Allocator.Persistent);
            way.grid.CopyFrom(cells);
            used.Add((now, way.grid));
            return way;
        }
    }

    /// <summary>While two carry, each asks for his way with the ground of both in mind.</summary>
    public static class Patch_PairWay
    {
        public static void Postfix(Pawn ___pawn, PathRequest __result)
        {
            if (RSW_Loads.pairs.Count == 0 || __result == null) return;
            RSW_LoadPair e = RSW_Loads.Of(___pawn);
            if (e == null || !e.Together || e.second == null || __result.customizer != null) return;
            __result.customizer = RSW_SharedWay.For(___pawn.Map, PathUtility.GetAllowedArea(e.lead), PathUtility.GetAllowedArea(e.second), ___pawn == e.second ? e.lead.pather.curPath : null);
        }
    }

    public static class Patch_LoadForTwo
    {
        public static void Postfix(Pawn p, Thing t, bool forced, ref Job __result) => RSW_Loads.Judge(p, t, forced, ref __result);
    }

    /// <summary>The hunter asks the same question of his own kill: what two can lift, two carry. When nobody can come, or the body is beyond any two (the
    /// owner's question 3), he drags it home alone: else it would rot where it fell.</summary>
    public static class Patch_HunterLoad
    {
        public static void Postfix(Toil __result)
        {
            Action collect = __result.initAction;
            __result.initAction = () =>
            {
                Pawn p = __result.actor;
                collect();
                if (p.CurJobDef != JobDefOf.Hunt || p.Faction != Faction.OfPlayerSilentFail || !(p.CurJob.targetA.Thing is Corpse c) || !c.Spawned) return;
                if (!RSW_Loads.TooHeavy(p, c)) return;
                Job call = HaulAIUtility.HaulToStorageJob(p, c, false);
                if (call != null) p.jobs.StartJob(call, JobCondition.InterruptForced);
                else RSW_Loads.waiting.Remove(c);
            };
        }
    }

    /// <summary>On the way to other work the game picks things up without asking the haul order above: a load for two is left lying.</summary>
    public static class Patch_LoadOnTheWay
    {
        public static void Postfix(Pawn ___pawn, Job finalizerJob, ref Job __result)
        {
            if (__result == null || __result == finalizerJob || ___pawn.Faction != Faction.OfPlayerSilentFail) return;
            Thing t = __result.targetA.Thing;
            if (t != null && (__result.def == JobDefOf.HaulToCell || __result.def == JobDefOf.HaulToContainer) && RSW_Loads.TooHeavy(___pawn, t)) __result = null;
        }
    }

    /// <summary>The load hangs between the two, drawn once, by the lead, and behind both: a dead lancer is wider than two Jawas, so on top of them it
    /// would hide one, and that two people carry it is what the player has to see.</summary>
    public static class Patch_LoadBetween
    {
        public static bool Prefix(Pawn pawn, Vector3 drawLoc, Thing carriedThing)
        {
            if (RSW_Loads.pairs.Count == 0) return true;
            RSW_LoadPair e = RSW_Loads.Of(pawn);
            if (e == null || e.lead != pawn || e.thing != carriedThing || !e.second.Spawned || !e.Together) return true;
            Vector3 gap = e.second.DrawPos - pawn.DrawPos;
            gap.y = 0f;
            if (gap.sqrMagnitude > 9f) return true;
            Vector3 at = drawLoc + gap * 0.5f;
            at.z -= 0.18f;      // at the hands, not at the hoods
            // behind both: a body is up to 0.037 thick, and the game lifts or sinks each by up to as much again, by its number
            float own = carriedThing is Corpse c && c.InnerPawn != null ? c.InnerPawn.Drawer.SeededYOffset : 0f;
            at.y = Mathf.Min(pawn.DrawPos.y, e.second.DrawPos.y) - 0.045f - own;
            carriedThing.DrawNowAt(at);
            return false;
        }
    }

    /// <summary>A load that waits says why.</summary>
    public static class Patch_LoadLine
    {
        public static void Postfix(Thing __instance, ref string __result)
        {
            if (RSW_Loads.waiting.Count == 0 || !RSW_Loads.waiting.TryGetValue(__instance, out var w)) return;
            __result = __result.NullOrEmpty() ? w.why : __result.TrimEnd() + "\n" + w.why;
        }
    }

    /// <summary>The lead goes to the load and calls; when the second stands beside him the game's own haul begins.</summary>
    public class JobDriver_RSW_CallSecond : JobDriver
    {
        private const int Patience = 2500, Longest = 12000;
        private Thing Load => job.targetA.Thing;
        private int since;

        public override void ExposeData() { base.ExposeData(); Scribe_Values.Look(ref since, "since"); }
        public override bool TryMakePreToilReservations(bool errorOnFailed) => pawn.Reserve(job.targetA, job, 1, -1, null, errorOnFailed);
        public override string GetReport() => "RSW_Load_Calling".Translate(Load.LabelShort);

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOnDespawnedNullOrForbidden(TargetIndex.A);
            AddFinishAction(how =>
            {
                RSW_LoadPair e = RSW_Loads.Of(pawn);
                if (how != JobCondition.Succeeded && e != null && e.lead == pawn && e.thing == Load) RSW_Loads.End(e, false);
            });
            Toil call = ToilMaker.MakeToil("RSW_Call");
            call.initAction = () =>
            {
                since = Find.TickManager.TicksGame;
                Pawn s = job.targetB.Pawn;
                // the order may have waited: whoever was free then can be with a patient now. One whom the player named himself (count 2) is taken as he is
                LocalTargetInfo store = RSW_Loads.PlainHaul(pawn, Load, job.playerForced)?.targetB ?? LocalTargetInfo.Invalid;
                bool named = job.count == 2;
                if (s == null || !RSW_TooBig.CanBeSecond(pawn, s) || (RSW_Loads.Of(s) != null && !RSW_Loads.DoneWith(pawn, s)) || RSW_Loads.Barred(s, Load, store) || RSW_Loads.WayClosed(pawn, s, Load, store)
                    || (!named && !RSW_Loads.FreeHands(pawn, s, job.playerForced))) s = RSW_Loads.FindSecond(pawn, Load, store, job.playerForced, out _);
                if (s == null)
                {
                    // whoever was free is not any more: at the player's word he drags it alone
                    Job alone = job.playerForced && !named ? RSW_Loads.PlainHaul(pawn, Load, true) : null;
                    if (alone == null) { EndJobWith(JobCondition.Incompletable); return; }
                    alone.playerForced = true;
                    pawn.jobs.StartJob(alone, JobCondition.InterruptForced);
                    return;
                }
                RSW_Loads.Begin(pawn, s, Load);
            };
            call.defaultCompleteMode = ToilCompleteMode.Instant;
            yield return call;
            yield return Toils_Goto.GotoThing(TargetIndex.A, PathEndMode.Touch);
            Toil wait = ToilMaker.MakeToil("RSW_WaitForSecond");
            wait.initAction = () => since = Find.TickManager.TicksGame;     // the walk to a far load is no waiting
            wait.defaultCompleteMode = ToilCompleteMode.Never;
            wait.tickAction = () =>
            {
                RSW_LoadPair e = RSW_Loads.Of(pawn);
                bool late = Find.TickManager.TicksGame - since > Patience;
                if (e == null || late) { GoOn(late); return; }
                pawn.rotationTracker.FaceTarget(Load);
                if (e.second.pather.Moving && Find.TickManager.TicksGame - job.startTick < Longest) since = Find.TickManager.TicksGame;     // he is on his way
                if (e.second.pather.Moving || !e.second.Position.AdjacentTo8WayOrInside(pawn.Position)) return;
                Job haul = RSW_Loads.PlainHaul(pawn, Load, job.playerForced);
                if (haul == null) { EndJobWith(JobCondition.Incompletable); return; }      // no store takes it any more
                haul.playerForced = job.playerForced;
                if (job.targetC.IsValid && haul.def == JobDefOf.HaulToCell && StoreUtility.IsGoodStoreCell(job.targetC.Cell, pawn.Map, Load, pawn, pawn.Faction)) haul.targetB = job.targetC;
                // the store or his area changed on the way
                if (RSW_Loads.Barred(e.second, Load, haul.targetB) || RSW_Loads.WayClosed(pawn, e.second, Load, haul.targetB)) { GoOn(false); return; }
                pawn.jobs.StartJob(haul, JobCondition.Succeeded);
            };
            yield return wait;
        }

        /// <summary>The second is lost before the load was lifted. At the player's word another is called, or he drags it alone; two whom the player named, or
        /// a haul of his own choice, end here.</summary>
        private void GoOn(bool alone)
        {
            RSW_LoadPair e = RSW_Loads.Of(pawn);
            if (e != null) RSW_Loads.End(e, false);
            Job next = !job.playerForced || job.count == 2 ? null : alone ? RSW_Loads.PlainHaul(pawn, Load, true) : HaulAIUtility.HaulToStorageJob(pawn, Load, true);
            if (next == null) { EndJobWith(JobCondition.Incompletable); return; }
            next.playerForced = true;
            pawn.jobs.StartJob(next, JobCondition.InterruptForced);
        }
    }

    /// <summary>The second keeps at the lead's side until the load lies where it belongs.</summary>
    public class JobDriver_RSW_CarryWith : JobDriver
    {
        private Pawn Lead => (Pawn)job.targetA.Thing;
        public override bool TryMakePreToilReservations(bool errorOnFailed) => true;
        public override string GetReport() => "RSW_Load_With".Translate(job.targetB.Thing?.LabelShort ?? "", Lead.LabelShort);

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOnDespawnedOrNull(TargetIndex.A);
            AddFailCondition(() => RSW_Loads.Of(pawn)?.lead != Lead);
            Toil walk = JobDriver_RSW_BeSecond.Beside(pawn, () => Lead);
            Action beside = walk.tickAction;
            walk.tickAction = () =>
            {
                // while the load moves he goes the same way to the same place, two squares from the lead, each at his end of the load (his pace: StatPart_RSW_TooBig). One way for the
                // whole walk: the game holds a walker still until each new way is found, so a new one for every square made him lag and jump
                if (Lead.pather.Moving && RSW_Loads.Of(pawn)?.Carrying == true)
                {
                    LocalTargetInfo to = Lead.pather.Destination;
                    bool apart = !pawn.Position.InHorDistOf(Lead.Position, RSW_Loads.Of(pawn).Together ? 4.3f : 2.5f);     // who joins on the way comes up to him first
                    if (!apart && pawn.Position.InHorDistOf(to.Cell, 1.5f)) { if (pawn.pather.Moving) pawn.pather.StopDead(); return; }
                    if (apart) to = Lead.Position;      // the ways parted: back to him first
                    else if (Lead.pather.curPath == null) return;       // his way is not found yet, and mine keeps to it
                    if (to.Cell.IsForbidden(pawn)) return;
                    if (!pawn.pather.Moving || (pawn.pather.Destination.Cell != to.Cell && (!apart || pawn.IsHashIntervalTick(30)))) pawn.pather.StartPath(to, PathEndMode.Touch);     // the thing itself, not its middle: a shuttle is closed all round that
                    return;
                }
                beside();
            };
            yield return walk;
        }
    }

    /// <summary>With two selected: "Carry together".</summary>
    public class FloatMenuOptionProvider_RSW_CarryTogether : FloatMenuOptionProvider
    {
        protected override bool Drafted => false;
        protected override bool Undrafted => true;
        protected override bool Multiselect => true;
        protected override bool RequiresManipulation => true;

        protected override FloatMenuOption GetSingleOptionFor(Thing t, FloatMenuContext context)
        {
            if (!context.IsMultiselect || !t.def.EverHaulable) return null;
            List<Pawn> two = context.ValidSelectedPawns.ToList();
            if (two.Count != 2) return null;
            Pawn a = two[0], b = two[1];
            if (!RSW_Loads.TooHeavy(a, t)) (a, b) = (b, a);
            if (!RSW_Loads.TooHeavy(a, t) || !RSW_TooBig.CanBeSecond(a, b)) return null;
            string label = "RSW_Load_Together".Translate(t.LabelShort);
            string no = RSW_Loads.Limit(a) + RSW_Loads.Limit(b) < RSW_Loads.Mass(t) ? (string)"RSW_Load_TooHeavyForTwo".Translate()
                : !a.CanReach(t, PathEndMode.Touch, Danger.Deadly) || !b.CanReach(t, PathEndMode.Touch, Danger.Deadly) ? (string)"NoPath".Translate()
                : !a.CanReserve(t) && RSW_Loads.Of(a)?.thing != t ? (string)"RSW_Load_Taken".Translate()
                : !(RSW_Loads.PlainHaul(a, t, true) is Job haul) ? (string)"RSW_Load_NoPlace".Translate()
                : RSW_Loads.Barred(a, t, haul.targetB) || RSW_Loads.Barred(b, t, haul.targetB) || RSW_Loads.WayClosed(a, b, t, haul.targetB) ? (string)"RSW_Load_NotAllowed".Translate() : null;
            if (no != null) return new FloatMenuOption(label + ": " + no, null);
            return new FloatMenuOption(label, () =>
            {
                Job j = JobMaker.MakeJob(JawaKitDefOf.RSW_CallSecond, t, b);
                j.count = 2;
                a.jobs.TryTakeOrderedJob(j, JobTag.Misc);
            });
        }
    }
}
