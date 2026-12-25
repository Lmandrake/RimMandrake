using System;
using System.Collections.Generic;
using System.Text;
using RimMandrake.CreatureBehaviors;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // review_001 ST-5: people go to the shade before the sun takes them, and stay there.
    //
    // On a Stillsand map (pinned sun on) a colonist for whom open sun is hotter than its own comfort max:
    //   idle   (postfix JobGiver_Wander / JobGiver_GetJoy / JobGiver_IdleJoy): instead of wandering or taking a joy job
    //          in the sun, it walks to the coolest shade it can reach, and once in shade it waits and shuffles inside
    //          the shade (Wait_Wander / GotoWander to a cell no hotter) until the outside cools, which under a pinned
    //          sun is never. Work, food, sleep and the player's own orders are untouched: those givers come first.
    //   rescue (postfix JobGiver_SeekSafeTemperature, which finds no "safe" room on the Stillsand): with heatstroke
    //          at 0.15 or more it leaves anything but player orders for the coolest reachable shade; there, if the
    //          shade heals (felt below comfort max) or the stroke is serious (0.35+), it holds until the stroke is
    //          back under 0.04, unless food, rest or thirst runs low.
    // The search: breadth-first over the pawn's reachable regions (the whole map, no radius); per region the cells of
    // lowest sun exposure, cached for 300 ticks. A cell's felt temperature is the region's room temperature plus the
    // engine's own sun offset for this pawn (worn parasol, weather, body size: RM_SunHeatPatches.SunOffsetFor's rule).
    // Tier 0: felt below comfort max (heals: the cool cave, a cooled room); tier 1: at or below safe max (no stroke
    // builds); tier 2: the rest, scored by felt + 0.15 C per cell of distance, roofed cells 3 C better. Within tiers 0
    // and 1 the nearest wins. No race, gene or heat number is changed: this only decides where a person stands.
    // ════════════════════════════════════════════════════════════════════
    public static class RM_StillsandShadeSeek
    {
        public const float RescueSeverity = 0.15f;
        public const float SeriousSeverity = 0.35f;
        public const float HoldClearSeverity = 0.04f;
        private const int RegionCacheTicks = 300;
        private const int PawnCacheTicks = 250;
        private const int CellsPerRegion = 6;
        private const float DistCostPerCell = 0.15f;
        private const float RoofBonusC = 3f;
        private const float MoveGainC = 3f;

        // counters, read by RM_StageProbe.SandWater and RM_ShadeSeekProbe.State
        public static int idleGo, idleStay, joySwap, rescueGo, rescueHold, searches, searchNone, letters;
        public static double searchMsTotal, searchMsMax;

        private struct Cand
        {
            public IntVec3 cell;
            public float exposure;
            public bool roofed;
        }

        private class RegionShade
        {
            public int tick;
            public float temp;
            public readonly List<Cand> cells = new List<Cand>(CellsPerRegion);
        }

        private class MapCache
        {
            public readonly Dictionary<Region, RegionShade> regions = new Dictionary<Region, RegionShade>();
            public int clearedTick;
        }

        public struct Pick
        {
            public int tick;
            public IntVec3 cell;
            public float felt;
            public int tier;
        }

        private static readonly Dictionary<int, MapCache> mapCaches = new Dictionary<int, MapCache>();
        private static readonly Dictionary<int, Pick> pawnPicks = new Dictionary<int, Pick>();
        private static readonly HashSet<int> holding = new HashSet<int>();
        public static readonly Dictionary<int, string> lastDecision = new Dictionary<int, string>();

        /// <summary>Forgets every pick, hold and region of the game that was running: a save loaded back starts at an earlier
        /// tick, and what was found later must not send anybody anywhere.</summary>
        public static void ResetAll()
        {
            mapCaches.Clear();
            pawnPicks.Clear();
            holding.Clear();
            lastDecision.Clear();
        }

        // ── who ──

        public static bool Applies(Pawn pawn, out RM_MapComponent_ShadeGrid grid)
        {
            grid = null;
            if (pawn == null || !pawn.Spawned || pawn.Dead || pawn.Downed || pawn.Drafted || !RM_StillsandScope.PinnedSun) return false;
            if (pawn.RaceProps == null || !pawn.RaceProps.Humanlike) return false;
            if (!RM_StillsandScope.IsStillsand(pawn.Map)) return false;
            grid = RM_SunHeatPatches.ActiveGridFor(pawn);
            return grid != null;
        }

        // ── felt temperatures, the engine's own rule ──

        private static float PawnExposure(Pawn pawn, float cellExposure)
        {
            if (cellExposure <= 0f) return 0f;
            float ex = RM_SunHeatMath.WithCover(cellExposure, RM_ShadeGear.WornCover(pawn, out _));
            if (RM_CreatureBehaviorsSettings.directSunWeatherDims) ex *= RM_WeatherSenseExtension.SunFactor(pawn.Map);
            return ex;
        }

        public static float FeltFor(Pawn pawn, RM_MapComponent_ShadeGrid grid, float temp, float cellExposure)
        {
            float ex = PawnExposure(pawn, cellExposure);
            return ex <= 0f ? temp
                : temp + RM_SunWard.Felt(pawn, RM_DirectSun.FeltOffsetC(ex, grid.EffectiveHeatOffsetC, RM_CreatureBehaviorsSettings.sunHeatStrength, pawn.BodySize));
        }

        public static float FeltAt(Pawn pawn, RM_MapComponent_ShadeGrid grid, IntVec3 c)
        {
            return FeltFor(pawn, grid, GenTemperature.GetTemperatureForCell(c, pawn.Map), grid.ExposureAt(c));
        }

        /// <summary>Open sand under this sun is hotter than this person's comfort.</summary>
        public static bool OutsideTooHot(Pawn pawn, RM_MapComponent_ShadeGrid grid)
        {
            return RM_ShadeHop.OpenSunFeltC(pawn, grid) > pawn.ComfortableTemperatureRange().max;
        }

        // ── the search ──

        private static RegionShade ShadeOf(Map map, RM_MapComponent_ShadeGrid grid, Region r, int now)
        {
            if (!mapCaches.TryGetValue(map.uniqueID, out MapCache mc))
            {
                mc = new MapCache { clearedTick = now };
                mapCaches[map.uniqueID] = mc;
            }
            if (!RM_GuardKernel.Fresh(now, mc.clearedTick, 2501) || mc.regions.Count > 20000)
            {
                mc.regions.Clear(); // drops regions the map has since rebuilt
                mc.clearedTick = now;
            }
            if (mc.regions.TryGetValue(r, out RegionShade rs) && RM_GuardKernel.Fresh(now, rs.tick, RegionCacheTicks)) return rs;
            if (rs == null)
            {
                rs = new RegionShade();
                mc.regions[r] = rs;
            }
            rs.tick = now;
            rs.cells.Clear();
            Room room = r.Room;
            rs.temp = room != null ? room.Temperature : map.mapTemperature.OutdoorTemp;
            foreach (IntVec3 c in r.Cells)
            {
                if (!c.Standable(map) || c.Fogged(map)) continue;
                float ex = grid.ExposureAt(c);
                if (rs.cells.Count == CellsPerRegion && ex >= rs.cells[CellsPerRegion - 1].exposure) continue;
                Cand cand = new Cand { cell = c, exposure = ex, roofed = c.Roofed(map) };
                int at = rs.cells.Count;
                while (at > 0 && rs.cells[at - 1].exposure > ex) at--;
                rs.cells.Insert(at, cand);
                if (rs.cells.Count > CellsPerRegion) rs.cells.RemoveAt(CellsPerRegion);
            }
            return rs;
        }

        /// <summary>The coolest reachable place for this pawn (cached PawnCacheTicks). False when nothing is found.</summary>
        public static bool FindShade(Pawn pawn, RM_MapComponent_ShadeGrid grid, out Pick pick, bool fresh = false)
        {
            int now = Find.TickManager.TicksGame;
            if (!fresh && pawnPicks.TryGetValue(pawn.thingIDNumber, out pick) && RM_GuardKernel.Fresh(now, pick.tick, PawnCacheTicks)
                && pick.cell.IsValid && (pick.cell.GetFirstPawn(pawn.Map) == null || pick.cell == pawn.Position))
            {
                return true;
            }
            pick = default;
            Map map = pawn.Map;
            Region root = pawn.GetRegion(RegionType.Set_Passable);
            if (root == null) return false;
            float comfortMax = pawn.ComfortableTemperatureRange().max;
            float safeMax = pawn.SafeTemperatureRange().max;
            TraverseParms tp = TraverseParms.For(pawn, Danger.Some);
            IntVec3 from = pawn.Position;
            bool found = false;
            int bestTier = 3;
            float bestScore = float.MaxValue, bestFelt = 0f;
            IntVec3 bestCell = IntVec3.Invalid;
            DateTime t0 = DateTime.UtcNow;
            RegionTraverser.BreadthFirstTraverse(root, (Region a, Region b) => b.Allows(tp, false), (Region r) =>
            {
                if (r.IsDoorway) return false;
                RegionShade rs = ShadeOf(map, grid, r, now);
                for (int i = 0; i < rs.cells.Count; i++)
                {
                    Cand c = rs.cells[i];
                    if (c.cell != from)
                    {
                        if (!c.cell.InAllowedArea(pawn)) continue;
                        Pawn other = c.cell.GetFirstPawn(map);
                        if (other != null && other != pawn) continue;
                        if (!map.pawnDestinationReservationManager.CanReserve(c.cell, pawn)) continue;
                    }
                    float felt = FeltFor(pawn, grid, rs.temp, c.exposure);
                    int tier = felt < comfortMax ? 0 : felt <= safeMax ? 1 : 2;
                    float dist = Mathf.Sqrt(from.DistanceToSquared(c.cell));
                    float score = tier < 2 ? dist : felt + DistCostPerCell * dist - (c.roofed ? RoofBonusC : 0f);
                    if (tier < bestTier || (tier == bestTier && score < bestScore))
                    {
                        bestTier = tier;
                        bestScore = score;
                        bestFelt = felt;
                        bestCell = c.cell;
                        found = true;
                    }
                }
                return false;
            }, 100000, RegionType.Set_Passable);
            double ms = (DateTime.UtcNow - t0).TotalMilliseconds;
            searches++;
            searchMsTotal += ms;
            if (ms > searchMsMax) searchMsMax = ms;
            if (!found)
            {
                searchNone++;
                return false;
            }
            pick = new Pick { tick = now, cell = bestCell, felt = bestFelt, tier = bestTier };
            pawnPicks[pawn.thingIDNumber] = pick;
            return true;
        }

        // ── jobs ──

        private static Job GoJob(IntVec3 c)
        {
            Job j = JobMaker.MakeJob(JobDefOf.Goto, c);
            j.locomotionUrgency = LocomotionUrgency.Jog;
            return j;
        }

        /// <summary>Stay in the shade: mostly wait, sometimes step to another cell of the same shade or cooler.</summary>
        private static Job StayJob(Pawn pawn, RM_MapComponent_ShadeGrid grid, float hereFelt)
        {
            Map map = pawn.Map;
            if (Rand.Chance(0.35f))
            {
                for (int k = 0; k < 12; k++)
                {
                    IntVec3 c = pawn.Position + GenRadial.RadialPattern[Rand.Range(1, GenRadial.NumCellsInRadius(4.9f))];
                    if (!c.InBounds(map) || !c.Standable(map) || c.Fogged(map) || c.GetFirstPawn(map) != null || !c.InAllowedArea(pawn)) continue;
                    if (FeltAt(pawn, grid, c) > hereFelt + 0.5f) continue;
                    if (!map.pawnDestinationReservationManager.CanReserve(c, pawn)) continue;
                    if (!pawn.CanReach(c, PathEndMode.OnCell, Danger.Some)) continue;
                    Job w = JobMaker.MakeJob(JobDefOf.GotoWander, c);
                    w.locomotionUrgency = LocomotionUrgency.Walk;
                    return w;
                }
            }
            Job j = JobMaker.MakeJob(JobDefOf.Wait_Wander);
            j.expiryInterval = Rand.Range(400, 750);
            j.checkOverrideOnExpire = true;
            return j;
        }

        private static void Note(Pawn pawn, string what)
        {
            lastDecision[pawn.thingIDNumber] = Find.TickManager.TicksGame + " " + what;
        }

        /// <summary>The idle choice: go to cooler shade, stay in the shade, or null (leave vanilla's job).</summary>
        public static Job IdleShadeJob(Pawn pawn, string why)
        {
            if (!pawn.IsColonist || pawn.InMentalState || pawn.GetLord() != null) return null; // a gathering, caravan or break keeps its own wander
            if (!Applies(pawn, out RM_MapComponent_ShadeGrid grid) || !OutsideTooHot(pawn, grid)) return null;
            float here = pawn.AmbientTemperature;
            float open = RM_ShadeHop.OpenSunFeltC(pawn, grid);
            float comfortMax = pawn.ComfortableTemperatureRange().max;
            if (here > comfortMax && FindShade(pawn, grid, out Pick p) && p.cell != pawn.Position && p.felt < here - MoveGainC
                && pawn.CanReach(p.cell, PathEndMode.OnCell, Danger.Some))
            {
                idleGo++;
                Note(pawn, why + " go " + p.cell.x + "," + p.cell.z + " felt " + here.ToString("0") + "->" + p.felt.ToString("0") + " tier " + p.tier);
                return GoJob(p.cell);
            }
            if (here < open - 5f)
            {
                idleStay++;
                Note(pawn, why + " stay felt " + here.ToString("0") + " (open " + open.ToString("0") + ")");
                return StayJob(pawn, grid, here);
            }
            Note(pawn, why + " none: no cooler place reachable (felt " + here.ToString("0") + ")");
            return null;
        }

        private static bool NeedsAllowHold(Pawn pawn)
        {
            if (pawn.needs == null) return true;
            if (pawn.needs.food != null && pawn.needs.food.CurLevelPercentage < 0.3f) return false;
            if (pawn.needs.rest != null && pawn.needs.rest.CurLevelPercentage < 0.2f) return false;
            List<Need> all = pawn.needs.AllNeeds;
            for (int i = 0; i < all.Count; i++)
            {
                if (all[i]?.def != null && all[i].def.defName.IndexOf("Thirst", StringComparison.OrdinalIgnoreCase) >= 0
                    && all[i].CurLevelPercentage < 0.3f) return false;
            }
            return true;
        }

        /// <summary>The rescue choice for a person with heatstroke building (or holding until it clears).</summary>
        public static Job RescueJob(Pawn pawn)
        {
            if (!Applies(pawn, out RM_MapComponent_ShadeGrid grid)) return null;
            Hediff hs = pawn.health?.hediffSet?.GetFirstHediffOfDef(HediffDefOf.Heatstroke);
            float sev = hs?.Severity ?? 0f;
            int id = pawn.thingIDNumber;
            if (sev < HoldClearSeverity) holding.Remove(id);
            if (sev < RescueSeverity && !holding.Contains(id)) return null;
            float here = pawn.AmbientTemperature;
            if (FindShade(pawn, grid, out Pick p) && p.cell != pawn.Position && p.felt < here - MoveGainC
                && pawn.CanReach(p.cell, PathEndMode.OnCell, Danger.Some))
            {
                rescueGo++;
                Note(pawn, "rescue go " + p.cell.x + "," + p.cell.z + " sev " + sev.ToString("0.00") + " felt " + here.ToString("0") + "->" + p.felt.ToString("0") + " tier " + p.tier);
                return GoJob(p.cell);
            }
            bool heals = here < pawn.ComfortableTemperatureRange().max;
            if ((heals || sev >= SeriousSeverity || holding.Contains(id)) && NeedsAllowHold(pawn))
            {
                holding.Add(id);
                rescueHold++;
                Note(pawn, "rescue hold sev " + sev.ToString("0.00") + " felt " + here.ToString("0") + (heals ? " (heals)" : " (no cooler place)"));
                return JobMaker.MakeJob(JobDefOf.Wait_SafeTemperature, 500, checkOverrideOnExpiry: true);
            }
            holding.Remove(id);
            return null;
        }

        /// <summary>True when the job sends the pawn somewhere hotter than its comfort (the joy-job check).</summary>
        public static bool JobTakesIntoHeat(Pawn pawn, Job job)
        {
            if (job == null || !Applies(pawn, out RM_MapComponent_ShadeGrid grid)) return false;
            float comfortMax = pawn.ComfortableTemperatureRange().max;
            IntVec3 c = job.targetA.IsValid ? job.targetA.Cell : IntVec3.Invalid;
            if (!c.IsValid || !c.InBounds(pawn.Map)) c = pawn.Position;
            return FeltAt(pawn, grid, c) > comfortMax;
        }

        /// <summary>Under half the open sun where it stands (for the failing letter's wording).</summary>
        public static bool InShade(Pawn pawn)
        {
            if (pawn?.Map == null) return false;
            RM_MapComponent_ShadeGrid grid = RM_SunHeatPatches.ActiveGridFor(pawn);
            return grid != null && grid.ExposureAt(pawn.Position) < 0.5f;
        }

        /// <summary>review_003 SR3-5: failing means the heat is still winning where this person is: heatstroke at `at` or more, hotter
        /// here than the person can stand, and not already walking to a place that is cool enough.</summary>
        public static bool Failing(Pawn pawn, float at)
        {
            if (pawn?.Map == null || pawn.Dead) return false;
            Hediff h = pawn.health?.hediffSet?.GetFirstHediffOfDef(HediffDefOf.Heatstroke);
            if (h == null || h.Severity < at) return false;
            float safeMax = pawn.SafeTemperatureRange().max;
            if (pawn.AmbientTemperature <= safeMax) return false;
            RM_MapComponent_ShadeGrid grid = RM_SunHeatPatches.ActiveGridFor(pawn);
            if (grid != null && pawn.pather != null && pawn.pather.Moving && pawn.pather.Destination.IsValid
                && pawn.pather.Destination.Cell.InBounds(pawn.Map) && FeltAt(pawn, grid, pawn.pather.Destination.Cell) <= safeMax) return false;
            return true;
        }

        public static string Counters()
        {
            return "idleGo=" + idleGo + " idleStay=" + idleStay + " joySwap=" + joySwap + " rescueGo=" + rescueGo + " rescueHold=" + rescueHold
                   + " searches=" + searches + " searchNone=" + searchNone + " searchMsAvg=" + (searches > 0 ? (searchMsTotal / searches).ToString("0.00") : "0")
                   + " searchMsMax=" + searchMsMax.ToString("0.00") + " holding=" + holding.Count + " letters=" + letters + " failingLetters=" + RM_GameComponent_StillsandSunWarning.failingLetters + " lastFailing=[" + RM_GameComponent_StillsandSunWarning.lastFailing + "]";
        }
    }

    /// <summary>The sun's two letters (review_002 SR-2: say the truth). First, once per game, when a colonist on a Stillsand
    /// map first has heatstroke: shade only slows it; what cures is a closed cave, a cooled room or water. Second, when
    /// heatstroke passes 0.3 in anybody whom the heat is still beating where they are (review_003 SR3-5: never somebody who is
    /// recovering in the cool): one letter that names all who are failing. A person is not named again for two days, and two
    /// letters are never less than an hour apart, so nobody goes down unannounced.</summary>
    public class RM_GameComponent_StillsandSunWarning : GameComponent
    {
        public const float FailingAt = 0.3f;
        public const int FailingEvery = 2 * GenDate.TicksPerDay;
        public const int LetterGap = GenDate.TicksPerHour;
        private bool sent;
        private int nextFailingTick = -1;
        private Dictionary<int, int> named = new Dictionary<int, int>();   // pawn id -> tick of the last letter that named them
        public static int failingLetters;
        public static string lastFailing = "";

        public RM_GameComponent_StillsandSunWarning(Game game)
        {
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref sent, "sent", false);
            Scribe_Values.Look(ref nextFailingTick, "nextFailingTick", -1);
            Scribe_Collections.Look(ref named, "failingNamed", LookMode.Value, LookMode.Value);
            if (named == null) named = new Dictionary<int, int>();
        }

        public bool Sent => sent;

        public void Reset()
        {
            sent = false;
            nextFailingTick = -1;
            named.Clear();
        }

        private static string Cures => "Only three things bring it down: "
            + (RM_StillsandScope.CaveCool
                ? "a closed cave of the rock island (it stays cool for as long as its mouth is walled or has a door), "
                : "a closed cave of the rock island (cool while its mouth is walled or has a door, but not on the hottest ground), ")
            + "a cooled room, and water (the eggs of the sand's animals are canteens: a drink eases it).";

        public override void GameComponentTick()
        {
            int now = Find.TickManager.TicksGame;
            if (now % 250 != 0 || !RM_StillsandScope.PinnedSun) return;
            if (sent && now < nextFailingTick) return;
            List<Map> maps = Find.Maps;
            for (int m = 0; m < maps.Count; m++)
            {
                Map map = maps[m];
                if (!RM_StillsandScope.IsStillsand(map)) continue;
                List<Pawn> failing = null;
                bool news = false;
                foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)
                {
                    if (!sent)
                    {
                        if (p.health?.hediffSet?.GetFirstHediffOfDef(HediffDefOf.Heatstroke) == null) continue;
                        sent = true;
                        nextFailingTick = now + LetterGap;   // the second letter not before an hour after the first
                        RM_StillsandShadeSeek.letters++;
                        Find.LetterStack.ReceiveLetter("The sun kills here",
                            p.LabelShort + " has heatstroke. On open sand this sun kills an ordinary person in about half a day.\n\n"
                            + "Shade slows it and does not stop it: under a roof, a giant skeleton, a wreck or a crossing giant the "
                            + "air is still too hot, and heatstroke keeps climbing, only slower. Shade buys about a day.\n\n"
                            + Cures + "\n\n"
                            + "Idle people walk to the coolest shade they can reach; people at work stay out until you send them.",
                            LetterDefOf.ThreatSmall, new LookTargets(p));
                        return;
                    }
                    if (!RM_StillsandShadeSeek.Failing(p, FailingAt)) continue;
                    (failing ?? (failing = new List<Pawn>())).Add(p);
                    if (!named.TryGetValue(p.thingIDNumber, out int last) || now - last >= FailingEvery) news = true;
                }
                if (!news) continue;
                nextFailingTick = now + LetterGap;
                failingLetters++;
                StringBuilder who = new StringBuilder();
                List<string> names = new List<string>();
                foreach (Pawn p in failing)
                {
                    named[p.thingIDNumber] = now;
                    names.Add(p.LabelShort);
                    string where = p.Downed ? "has collapsed" : p.Position.Roofed(map) ? "is under a roof that is not cool enough"
                        : RM_StillsandShadeSeek.InShade(p) ? "is in shade that is not cool enough" : "is out in the sun";
                    who.Append("  - ").Append(p.LabelShort).Append(' ').Append(where).Append(" (")
                        .Append(p.AmbientTemperature.ToStringTemperature("F0")).Append(" felt)\n");
                }
                lastFailing = now + " " + string.Join(",", names);
                Find.LetterStack.ReceiveLetter("Failing in the heat: " + names.ToCommaList(true),
                    "Serious heatstroke, and still climbing:\n\n" + who
                    + "\nLeft as it is, collapse comes within hours and death some hours after.\n\n" + Cures,
                    LetterDefOf.ThreatBig, new LookTargets(failing));
                return;
            }
        }
    }
}
