using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.Pyrelands
{
    /// <summary>
    /// PYRELANDS_MECHANICS_1, mechanisms 1 and 2 — "the burn-line as a persistent
    /// migrating map presence + where-is-the-burn intelligence"
    /// (design/Jawa/worldbuilding/biomes/the_pyrelands.md, "Owed").
    ///
    /// WHAT IT IS. RimWorld instantiates one of every non-abstract MapComponent
    /// for every map (Map.FillComponents), so this needs no def and no Harmony
    /// patch; it costs one cheap biome check per map per interval on every other
    /// map in the game.
    ///
    /// TWO JOBS:
    ///
    /// 1. MEASURE. Every BurnWatchIntervalTicks it recounts the map's free-standing
    ///    fires (Fire.parent == null: a pawn burning is not a burn-line) and keeps
    ///    the count and the centroid. Everything else in this kit asks this
    ///    component rather than sweeping the thing list again — the fire-hawk's
    ///    job-giver, the flame-harvest incident.
    ///
    /// 2. KEEP THE BURN ALIVE. Sheet §5, ruled: "The burn exists somewhere on the
    ///    biome, always; only its address changes." If a map whose biome keeps a
    ///    standing burn (RM_PyrelandsBiomeTraits.standingBurn, biome data) goes
    ///    StandingBurnQuietTicks with no fire at all, this lights ONE smoulder in
    ///    open grass, far from anything the player built. It is the biome, not an
    ///    attack: see TryReseedStandingBurn for the four gates it has to pass.
    /// </summary>
    public class MapComponent_BurnLine : MapComponent
    {
        private int ticksSinceAnyFire;
        private int lastReseedAttemptTick = -99999;

        // Unsaved: re-measured on the next interval after a load.
        private int fireCount;
        private IntVec3 burnCenter = IntVec3.Invalid;

        // PYRELANDS_ULLAI_GIANT_BUILD_1: where the burn WAS. One burn-centre sample per hour while anything burns,
        // ten days kept. Nearly all ground is deep ash, so terrain cannot say which black is fresh; this record
        // (and, per cell, MapComponent_PyrelandsAshField's burn-tick grid) can. The ullai graze where it burned
        // about two days ago.
        private List<int> burnHistTicks = new List<int>();
        private List<IntVec3> burnHistCells = new List<IntVec3>();
        public const int BurnHistoryIntervalTicks = 2500;
        public const int BurnHistoryKeepTicks = 600000;

        /// <summary>PYRELANDS_FIRE_CADENCE_1 — the biome's fire clock. Owned here
        /// rather than being its own MapComponent so the biome check, the tick
        /// gate and the save block are paid for once. See PyrelandsFireFront for
        /// why a clock and a reseed are two different mechanisms.</summary>
        private readonly PyrelandsFireFront fireFront;

        public MapComponent_BurnLine(Map map) : base(map)
        {
            fireFront = new PyrelandsFireFront(map);
        }

        /// <summary>The fire clock, for GenStep_PyrelandsYesterdayFire (components are built before the gen steps run).</summary>
        internal PyrelandsFireFront FireFront => fireFront;

        /// <summary>The kit's single entry point. Null-safe for callers that may
        /// run against a map that has not finished construction.</summary>
        public static MapComponent_BurnLine For(Map map)
        {
            return map?.GetComponent<MapComponent_BurnLine>();
        }

        /// <summary>Free-standing fires counted at the last measurement.</summary>
        public int FireCount => fireCount;

        /// <summary>Centroid of the burn, or IntVec3.Invalid when nothing is
        /// burning. Where a harvest party walks to.</summary>
        public IntVec3 BurnCenter => burnCenter;

        public bool AnyBurn => RM_BurnKernel.AnyBurn(fireCount, burnCenter.IsValid);

        /// <summary>Game tick the fire clock's next scheduled burn is due, or -1 when the clock is off or not armed.</summary>
        public int NextScheduledBurnTick =>
            PyrelandsMechanicsGate.On && RM_PyrelandsSettings.fireClockEnabled && RM_PyrelandsBiomeTraits.StandingBurn(map.Biome) ? fireFront.NextFrontTick : -1;

        private void RecordHistory()
        {
            if (!burnCenter.IsValid)
            {
                return;
            }
            RM_BurnKernel.RecordHistory(burnHistTicks, burnHistCells, Find.TickManager.TicksGame, burnCenter,
                BurnHistoryIntervalTicks, BurnHistoryKeepTicks);
        }

        /// <summary>Where the burn was about <paramref name="ticksAgo"/> ago: the newest sample at least that
        /// old, else Invalid (a burn younger than that is never the answer: HERD_ANCHOR_FIX_FALLS_BACK_TO_FRESH_ASH). Samples past
        /// BurnHistoryKeepTicks are pruned first (BURN_HISTORY_FIX_ANCHOR_NEVER_AGES), so a long-fireless map answers Invalid.</summary>
        public IntVec3 BurnCenterAgo(int ticksAgo)
        {
            int at = RM_BurnKernel.IndexAgoPruned(burnHistTicks, burnHistCells, Find.TickManager.TicksGame, BurnHistoryKeepTicks, ticksAgo);
            return at >= 0 ? burnHistCells[at] : IntVec3.Invalid;
        }

        /// <summary>Test probe (jawa/static_call; PYRE_HERD_DRIVE_BUILD_TWO_DAYS_LATER): the current map's burn history and what
        /// BurnCenterAgo(ticksAgo) answers. -> "now=;samples=;oldestTick=;newestTick=;newest=x,z;ago=x,z|invalid;burning=;center=x,z|invalid"</summary>
        public static string ProbeBurnHistory(int ticksAgo)
        {
            MapComponent_BurnLine c = For(Find.CurrentMap);
            if (c == null)
            {
                return "error=no burn-line component on the current map";
            }
            // One kernel read, pruned first: a count read before BurnCenterAgo's prune went stale and threw past two game weeks
            // (RIMMANDRAKE_FIX_PYRE_BURN_HISTORY_PROBE_COUNTS_BEFORE_IT_PRUNES). IndexAgoPruned inside is BurnCenterAgo's own read.
            int now = Find.TickManager.TicksGame;
            int samples, oldestTick, newestTick, newestAt;
            int agoAt = RM_BurnKernel.ProbeHistory(c.burnHistTicks, c.burnHistCells, now, BurnHistoryKeepTicks, ticksAgo,
                out samples, out oldestTick, out newestTick, out newestAt);
            return string.Format(System.Globalization.CultureInfo.InvariantCulture,
                "now={0};samples={1};oldestTick={2};newestTick={3};newest={4};ago={5};burning={6};center={7}",
                now, samples, oldestTick, newestTick,
                newestAt >= 0 ? c.burnHistCells[newestAt].x + "," + c.burnHistCells[newestAt].z : "none",
                agoAt >= 0 ? c.burnHistCells[agoAt].x + "," + c.burnHistCells[agoAt].z : "invalid", c.fireCount,
                c.burnCenter.IsValid ? c.burnCenter.x + "," + c.burnCenter.z : "invalid");
        }

        /// <summary>Test probe (jawa/static_call; PYRE_OPENING_FRONT): the current map's opening front.
        /// -> "done=;lit=;litTick=;origin=x,z|invalid;mapAge=;now=" (lit/litTick/origin are this session's only), then yesterday's
        /// fire: ";scarLaid=;scarCentre=;scarSide=;scarRadius=;scarCells=;bare=;sprouts=;pods=;ash=;arcCandidates=;arcLit=".</summary>
        public static string ProbeOpeningFront()
        {
            MapComponent_BurnLine c = For(Find.CurrentMap);
            return c == null ? "error=no burn-line component on the current map" : c.fireFront.ProbeOpening();
        }

        /// <summary>Test drive only (jawa/static_call; PYRE_OPENING_FRONT): treat the current map as fresh for the opening
        /// front, its window starting now, with a new yesterday's fire burned in for it to light, so a long-lived fixture can
        /// prove the arrival path. Returns 1, -1 with no component.</summary>
        /// <summary>Test drive only (jawa/static_call; scene rite_hook_alone): the current map's next scheduled front is due
        /// now, so the next watch interval runs one fire-clock beat (TryRunRite, then the plain front). 1, -1 with no component.</summary>
        public static int ForceFrontDue()
        {
            MapComponent_BurnLine c = For(Find.CurrentMap);
            if (c == null)
            {
                return -1;
            }
            c.fireFront.ForceDueForTest();
            return 1;
        }

        /// <summary>Test drive only (jawa/static_call): the current map has been without fire for the backstop's whole
        /// quiet time, so the next watch interval with no fire standing lights the backstop front. 1, -1 with no component.</summary>
        public static int ForceBackstopDue()
        {
            MapComponent_BurnLine c = For(Find.CurrentMap);
            if (c == null) return -1;
            c.ticksSinceAnyFire = PyrelandsTuning.StandingBurnQuietTicks;
            c.lastReseedAttemptTick = -99999;
            return 1;
        }

        public static int RearmOpeningFront()
        {
            MapComponent_BurnLine c = For(Find.CurrentMap);
            if (c == null)
            {
                return -1;
            }
            c.fireFront.RearmOpening();
            return 1;
        }

        /// <summary>Test drive only (jawa/static_call): make every burn-history sample on the current map `byTicks` older, so a burn
        /// recorded a minute ago reads as two days old without stepping two days (the compressed lag of
        /// PYRE_HERD_DRIVE_BUILD_TWO_DAYS_LATER). Returns the samples shifted, -1 with no component.</summary>
        public static int BackdateBurnHistory(int byTicks)
        {
            MapComponent_BurnLine c = For(Find.CurrentMap);
            return c == null ? -1 : RM_BurnKernel.BackdateHistory(c.burnHistTicks, byTicks);
        }

        /// <summary>DEEP_TRIBES_FIRE_RITE_1 — light the fire clock's line where a
        /// harvest party is standing, attributed to them. The fire front is
        /// private to this component so "where the biome may light" stays stated
        /// once; this is the one door through it.</summary>
        public int IgniteRiteFront(IntVec3 origin, Thing instigator)
        {
            return fireFront.IgniteAt(origin, instigator);
        }

        // A harvest party's own fruit. The map cap on pods (scorchFruitMapCap) is one count for the whole map, and another
        // burn's pods can hold all of it (measured 2026-12-18: the scar laid at map generation held 40 of 40, 75 cells from a
        // rite that then grew nothing to pick). So the burn a party works may bear a few pods past the cap, near its origin,
        // for a day. Saved with the map.
        private IntVec3 riteFruitOrigin = IntVec3.Invalid;
        private int riteFruitLeft;
        private int riteFruitUntilTick = -1;

        /// <summary>Let fire within the rite's harvest radius of `origin` bear up to `pods` pods past the map cap, for a day.</summary>
        public void GrantRiteFruit(IntVec3 origin, int pods)
        {
            riteFruitOrigin = origin;
            riteFruitLeft = pods < 0 ? 0 : pods;
            riteFruitUntilTick = Find.TickManager.TicksGame + GenDate.TicksPerDay;
        }

        public int RiteFruitLeft => riteFruitLeft;

        /// <summary>A harvest party has come to a burn that is already cold: up to `pods` pods open now, past the map
        /// cap, on bare ground within the harvest radius of `origin` that burned no earlier than `sinceTick`. Returns
        /// how many opened.</summary>
        public int BearRiteFruitNow(IntVec3 origin, int pods, int sinceTick)
        {
            ThingDef fruitDef = DefDatabase<ThingDef>.GetNamedSilentFail("RM_FE_Plant_ScorchFruit");
            MapComponent_PyrelandsAshField ash = MapComponent_PyrelandsAshField.For(map);
            if (fruitDef == null || ash == null || pods <= 0 || !origin.InBounds(map)) return 0;
            // Scorch-fruit spawns by itself only where the biome is its home, as the fire's own pods do.
            if (!RM_FireEcoKernel.NativePlantSpawn(true, RM_PyrelandsBiomeTraits.NativeFirePlants(map.Biome))) return 0;
            float radius = Mathf.Min(PyrelandsTuning.FireRiteHarvestRadius - 3f, 55f);
            int cells = GenRadial.NumCellsInRadius(radius);
            int born = 0;
            for (int tries = pods * 80; tries > 0 && born < pods; tries--)
            {
                IntVec3 c = origin + GenRadial.RadialPattern[Rand.Range(0, cells)];
                if (!c.InBounds(map) || !c.Standable(map) || c.GetPlant(map) != null || c.GetEdifice(map) != null) continue;
                if (ash.BurnTickAt(c) < 0 || ash.BurnTickAt(c) < sinceTick) continue;
                if (!FireEcologyHookMod.IsScorchableGround(c.GetTerrain(map))) continue;
                if (c.GetFirstThing(map, ThingDefOf.Fire) != null || c.GetFirstItem(map) != null) continue;
                Thing fruit = ThingMaker.MakeThing(fruitDef);
                if (fruit is Plant pod) pod.Growth = 1f;
                GenSpawn.Spawn(fruit, c, map);
                born++;
            }
            return born;
        }

        /// <summary>True, spending one, when a pod at `spot` may be born past the map cap as a harvest party's fruit.</summary>
        public bool TakeRiteFruit(IntVec3 spot)
        {
            if (riteFruitLeft <= 0 || !riteFruitOrigin.IsValid || Find.TickManager.TicksGame > riteFruitUntilTick) return false;
            if (!RM_BurnKernel.RiteHarvestInRange(spot.x - riteFruitOrigin.x, spot.z - riteFruitOrigin.z, PyrelandsTuning.FireRiteHarvestRadius)) return false;
            riteFruitLeft--;
            return true;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref lastApproachWarnTick, "lastApproachWarnTick", -999999);
            Scribe_Values.Look(ref approachLetterSent, "approachLetterSent", false);
            Scribe_Values.Look(ref dryChecked, "dryChecked", false);
            Scribe_Values.Look(ref ticksSinceAnyFire, "ticksSinceAnyFire", 0);
            Scribe_Values.Look(ref lastReseedAttemptTick, "lastReseedAttemptTick", -99999);
            Scribe_Values.Look(ref riteFruitOrigin, "riteFruitOrigin", IntVec3.Invalid);
            Scribe_Values.Look(ref riteFruitLeft, "riteFruitLeft", 0);
            Scribe_Values.Look(ref riteFruitUntilTick, "riteFruitUntilTick", -1);
            Scribe_Collections.Look(ref burnHistTicks, "burnHistTicks", LookMode.Value);
            Scribe_Collections.Look(ref burnHistCells, "burnHistCells", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.PostLoadInit && (burnHistTicks == null || burnHistCells == null
                || burnHistTicks.Count != burnHistCells.Count))
            {
                burnHistTicks = new List<int>();
                burnHistCells = new List<IntVec3>();
            }
            fireFront.ExposeData();
        }

        public override void MapComponentTick()
        {
            base.MapComponentTick();

            // Every map, whatever its biome (bar mechanics_switch_plain_no_biome): each part below asks its own condition. Spread
            // across maps by uniqueID so two maps do not measure on the same tick. Map is not a Thing, so Thing.IsHashIntervalTick
            // is not available here; this is the same idea written out. Off the interval this costs one modulo.
            if (!RM_BurnKernel.MeasureDue(Find.TickManager.TicksGame, map.uniqueID, PyrelandsTuning.BurnWatchIntervalTicks))
            {
                return;
            }

            // The standing burn and its fire clock are biome DATA (RM_PyrelandsBiomeTraits.standingBurn): the biome keeps a burn
            // walking; another biome's map never has a front sent at it or a smoulder lit for it. Cached per BiomeDef.
            bool standingBurn = RM_PyrelandsBiomeTraits.StandingBurn(map.Biome);

            if (!PyrelandsMechanicsGate.On)
            {
                // Master switch off: nothing runs, but the fire clock must still be told it is off, or it keeps a stale
                // deadline and fires a front the instant the switch is turned back on (PyrelandsFireFront.Tick re-arms
                // to -1 when disabled).
                if (standingBurn) fireFront.Tick();
                return;
            }

            // MOD_OPTIONS_RETROFIT_1: burnLineEnabled and fireClockEnabled are
            // independent switches (§6a) — off on one leaves the other running.
            // fireFront.Tick() self-gates on fireClockEnabled (and re-arms its
            // own clock when the toggle flips), so it is always called on a standing-burn map.
            // GPT deep review 2026-10-22 #3: Measure() is the only writer of AnyBurn/burnCenter, which burrowing and the
            // furnace thermal cycle read under their OWN switches; it used to run only with the burn line on
            Measure();
            WarnIfDry();
            if (RM_PyrelandsSettings.burnLineEnabled)
            {
                // The approach watch and the dive nudge each need a fire; a map with none (most maps, most
                // of the time) stops here. The standing burn is the one part that acts on a quiet map.
                if (fireCount > 0)
                {
                    WatchApproach();
                    NudgeBurrowers();
                }
                if (standingBurn)
                {
                    KeepTheBurnAlive();
                }
            }
            if (standingBurn)
            {
                fireFront.Tick();
            }
        }

        // PYRE_BURROWERS_DIAGNOSE_FLEE_BEFORE_DIVE: the burrow giver is only asked at a job boundary, so a burrower mid-wander
        // when the first burn of a map lights dived 120-380 ticks late (live, 25 trials, Transient/night_20261013/pyre_live.md).
        // Each watch interval while anything burns, re-ask the think tree of every burrower that would dive now. Unsaved, and
        // per COMPONENT, never static: a static table outlived a reload, the reloaded save re-issued the same thingIDNumber at
        // the same tick, and the 250-tick gap then blocked the first nudge (cold dives at 320-350 ticks in 5 of 16 live trials,
        // Transient/bench_live_20261014/burrow/). A reload builds a new component, so it starts empty.
        private readonly Dictionary<int, int> lastBurrowNudge = new Dictionary<int, int>();

        // Tick of each pawn's last TIMED-OUT burrow on this map. Without it a stuck fire, the case the cap exists for,
        // re-issues the burrow on the next think pass. Unsaved and per component (a reload starts empty; it costs at most one
        // extra burrow), never static: see RM_JobGiver_BurrowOnFire.NoteTimeout.
        private readonly Dictionary<int, int> lastBurrowTimeout = new Dictionary<int, int>();

        internal void NoteBurrowTimeout(Pawn pawn)
        {
            if (pawn == null)
            {
                return;
            }
            if (lastBurrowTimeout.Count > 4096) lastBurrowTimeout.Clear();   // unsaved and never pruned per pawn: bound it
            lastBurrowTimeout[pawn.thingIDNumber] = Find.TickManager.TicksGame;
        }

        /// <summary>Tick of the pawn's last timed-out burrow on this map, or -1 for never.</summary>
        internal int LastBurrowTimeout(Pawn pawn)
        {
            return pawn != null && lastBurrowTimeout.TryGetValue(pawn.thingIDNumber, out int t) ? t : -1;
        }

        private void NudgeBurrowers()
        {
            if (!AnyBurn || !RM_PyrelandsSettings.burrowOnFireEnabled)
            {
                return;
            }
            IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
            int now = Find.TickManager.TicksGame;
            for (int i = pawns.Count - 1; i >= 0; i--)
            {
                Pawn pawn = pawns[i];
                if (pawn?.jobs == null || !pawn.def.HasModExtension<RM_BurrowOnFireExtension>())
                {
                    continue;
                }
                Job cur = pawn.CurJob;
                bool diving = cur != null && cur.def == PyrelandsMechanicsDefOf.RM_Burrow;
                bool idle = cur == null || IsIdleJob(cur.def);
                // Grazing, asleep, drinking or mid shade dash, the pawn finishes a move or a meal before its tree is asked, so the
                // dive is started outright. At the 6-cell dive radius (RM_Ashwallow, 2026-11-07; was 15) a grazer left to finish
                // its meal is caught, and a dash or a walk to water carries it out of range (visit 2: RM_ShadeDash, no dive).
                bool yields = !idle && cur != null && !pawn.Downed && YieldsToFire(cur.def);
                // Cheap gates first: WouldDive scans the map's fires, so it runs only for an idling or yielding, non-diving burrower.
                if (diving || !(idle || yields))
                {
                    continue;
                }
                bool wouldDive = RM_JobGiver_BurrowOnFire.WouldDive(pawn);
                int last = lastBurrowNudge.TryGetValue(pawn.thingIDNumber, out int t) ? t : -1;
                if (RM_FireEcoKernel.BurrowNudgeDue(true, wouldDive, diving, true, now, last, PyrelandsTuning.BurrowNudgeMinGapTicks))
                {
                    if (lastBurrowNudge.Count > 4096) lastBurrowNudge.Clear();   // unsaved and never pruned per pawn: bound it
                    lastBurrowNudge[pawn.thingIDNumber] = now;
                    if (idle)
                    {
                        pawn.jobs.CheckForJobOverride();
                    }
                    else
                    {
                        pawn.jobs.StartJob(JobMaker.MakeJob(PyrelandsMechanicsDefOf.RM_Burrow), JobCondition.InterruptForced);
                    }
                }
            }
        }

        /// <summary>The jobs a burrower drops outright for a fire within its dive radius (RM_FireEcoKernel.BurrowerDivesOver).</summary>
        private static bool YieldsToFire(JobDef def)
        {
            return RM_FireEcoKernel.BurrowerNudgeKind(def.defName) == RM_FireEcoKernel.NudgeDiveOutright;
        }

        /// <summary>The jobs a grazer idles in between think passes: its tree is re-asked (RM_FireEcoKernel.BurrowerReasksOver).</summary>
        private static bool IsIdleJob(JobDef def)
        {
            return RM_FireEcoKernel.BurrowerNudgeKind(def.defName) == RM_FireEcoKernel.NudgeReask;
        }

        // Owner 2026-11-07: a waterless Pyrelands map is allowed ("you would walk away to another map as your first option"), but
        // nothing told the player: on map v (55 C, no water) all three colonists were down with thirst 0.68 days after landing,
        // with no word before the first one fell. One letter, the first watch interval on a player home with no open water,
        // only when a thirst need exists (FlowWorks). Saved, so a reload does not repeat it.
        private bool dryChecked;

        private void WarnIfDry()
        {
            if (dryChecked)
            {
                return;
            }
            dryChecked = true;
            if (!map.IsPlayerHome || DefDatabase<NeedDef>.GetNamedSilentFail("RM_Thirst") == null)
            {
                return;
            }
            TerrainGrid g = map.terrainGrid;
            for (int i = 0; i < map.cellIndices.NumGridCells; i++)
            {
                TerrainDef t = g.TerrainAt(i);
                if (t != null && t.IsWater)
                {
                    return;
                }
            }
            Find.LetterStack.ReceiveLetter("RM_DryLandLabel".Translate(), "RM_DryLandLetter".Translate(), LetterDefOf.ThreatSmall);
        }

        // The burn nearing home. Saved, so a reload does not repeat the first letter or the last warning.
        private int lastApproachWarnTick = -999999;
        private bool approachLetterSent;
        // Unsaved: rebuilt within BurnApproachHomeResampleTicks of a load.
        private int lastApproachCheckTick = -999999;
        private int homeSampleTick = -999999;
        private readonly List<IntVec3> homeSample = new List<IntVec3>();
        private IntVec3 homeCentre = IntVec3.Invalid;

        /// <summary>A front gave no sign to a player watching their base until flames stood on the home area. Say so about
        /// half a day out: the first time as a letter that says what a burn takes and what stops it, then as a message.</summary>
        private void WatchApproach()
        {
            int now = Find.TickManager.TicksGame;
            if (!AnyBurn || now - lastApproachCheckTick < PyrelandsTuning.BurnApproachCheckTicks
                || now - lastApproachWarnTick < PyrelandsTuning.BurnApproachCooldownTicks)
            {
                return;
            }
            lastApproachCheckTick = now;
            if (now - homeSampleTick >= PyrelandsTuning.BurnApproachHomeResampleTicks)
            {
                homeSampleTick = now;
                homeSample.Clear();
                foreach (IntVec3 c in map.areaManager.Home.ActiveCells)
                {
                    if (c.x % 4 == 0 && c.z % 4 == 0) homeSample.Add(c);
                }
                int sx = 0, sz = 0;
                foreach (IntVec3 h in homeSample) { sx += h.x; sz += h.z; }
                homeCentre = homeSample.Count > 0 ? new IntVec3(sx / homeSample.Count, 0, sz / homeSample.Count) : IntVec3.Invalid;
            }
            if (homeSample.Count == 0)
            {
                return;
            }
            List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
            RimMandrake.Ignition.WindSample w = PyrelandsIgnitionBridge.WeatherWind(map);
            bool windOn = !w.IsCalm && w.Strength > 0.0;
            float windX = (float)w.Vx, windZ = (float)w.Vy;
            int nearest = int.MaxValue;
            IntVec3 nearestFire = IntVec3.Invalid;
            IntVec3 nearestHome = IntVec3.Invalid;
            for (int i = 0; i < fires.Count; i += 3)    // a front is continuous; every third flame finds it
            {
                if (!(fires[i] is Fire { parent: null } fire) || !fire.Spawned) continue;
                IntVec3 f = fire.Position;
                for (int j = 0; j < homeSample.Count; j++)
                {
                    IntVec3 h = homeSample[j];
                    int d = Mathf.Max(Mathf.Abs(f.x - h.x), Mathf.Abs(f.z - h.z));
                    // Where the wind carries fire, a line only comes to what lies downwind of it: "walking this way" must be true.
                    if (windOn && !RM_BurnKernel.Downwind(h.x - f.x, h.z - f.z, windX, windZ)) continue;
                    if (d < nearest)
                    {
                        nearest = d;
                        nearestFire = f;
                        nearestHome = h;
                    }
                }
            }
            if (!nearestFire.IsValid || !RM_BurnKernel.ApproachWarnDue(nearest, PyrelandsTuning.BurnApproachWarnCells, now, lastApproachWarnTick,
                    PyrelandsTuning.BurnApproachCooldownTicks))
            {
                return;
            }
            lastApproachWarnTick = now;
            // The side of home the fire is on, read from home's middle: read from the nearest home cell, a front already
            // lapping the west edge came out "east" (map p, 2026-11-07: "1 cells from your home, out to the east").
            IntVec3 from0 = homeCentre.IsValid ? homeCentre : nearestHome;
            string from = ("RM_Compass" + RM_BurnKernel.CompassIndex(nearestFire.x - from0.x, nearestFire.z - from0.z)).Translate();
            bool atEdge = nearest <= PyrelandsTuning.BurnApproachAtEdgeCells;
            if (!approachLetterSent)
            {
                approachLetterSent = true;
                string lead = atEdge ? "RM_BurnApproachLeadEdge".Translate(from) : "RM_BurnApproachLead".Translate(nearest, from);
                Find.LetterStack.ReceiveLetter("RM_BurnApproachLabel".Translate(), "RM_BurnApproachLetter".Translate(lead),
                    LetterDefOf.ThreatSmall, new TargetInfo(nearestFire, map));
            }
            else
            {
                Messages.Message(atEdge ? "RM_BurnApproachMessageEdge".Translate(from) : "RM_BurnApproachMessage".Translate(nearest, from),
                    new TargetInfo(nearestFire, map), MessageTypeDefOf.ThreatSmall);
            }
        }

        private readonly List<int> measureXs = new List<int>();
        private readonly List<int> measureZs = new List<int>();

        private void Measure()
        {
            List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
            int count = 0;
            int sumX = 0;
            int sumZ = 0;
            measureXs.Clear();
            measureZs.Clear();
            for (int i = 0; i < fires.Count; i++)
            {
                // A fire attached to a burning pawn or a burning wall is not part
                // of the burn-line; only free-standing ground fire is.
                if (fires[i] is Fire { parent: null } fire && fire.Spawned)
                {
                    count++;
                    sumX += fire.Position.x;
                    sumZ += fire.Position.z;
                    measureXs.Add(fire.Position.x);
                    measureZs.Add(fire.Position.z);
                }
            }

            fireCount = count;
            // The fire nearest the centroid: with two lines walking, the plain centroid is unburned grass between them.
            if (RM_BurnKernel.Centroid(sumX, sumZ, count, out int cx, out int cz))
            {
                int at = RM_BurnKernel.NearestToCentroid(measureXs, measureZs, cx, cz);
                burnCenter = at >= 0 ? new IntVec3(measureXs[at], 0, measureZs[at]) : new IntVec3(cx, 0, cz);
            }
            else
            {
                burnCenter = IntVec3.Invalid;
            }
            RecordHistory();
        }

        private void KeepTheBurnAlive()
        {
            // Gated by the caller (burnLineEnabled) — no inner check here.
            if (RM_BurnKernel.KeepAlive(fireCount, ref ticksSinceAnyFire, PyrelandsTuning.BurnWatchIntervalTicks,
                    PyrelandsTuning.StandingBurnQuietTicks, Find.TickManager.TicksGame, lastReseedAttemptTick,
                    PyrelandsTuning.StandingBurnRetryTicks) != RM_ReseedDecision.Reseed)
            {
                return;
            }

            lastReseedAttemptTick = Find.TickManager.TicksGame;
            if (TryReseedStandingBurn())
            {
                ticksSinceAnyFire = 0;
            }
        }

        /// <summary>
        /// The backstop lights at the upwind edge with the front's own letter (the owner's ruling on review 021's N1:
        /// "Edge fire with letter"). When no upwind edge has fuel it lights nothing and is asked again after
        /// StandingBurnRetryTicks. Before 1.0.2 it lit a silent smoulder on a random lawful cell, mid-map.
        /// </summary>
        private bool TryReseedStandingBurn()
        {
            return fireFront.TryStartBackstopFront();
        }

        /// <summary>Where the BIOME may light — as opposed to where a raider or a
        /// colonist may. Shared with PyrelandsFireFront so "the burn starts out in
        /// the grass, away from what you built" is stated once.</summary>
        internal bool IsLawfulBurnCell(IntVec3 c)
        {
            bool inBounds = c.InBounds(map);
            bool fogged = inBounds && c.Fogged(map);
            bool roofed = inBounds && !fogged && c.Roofed(map);
            float chance = inBounds && !fogged && !roofed ? FireUtility.ChanceToStartFireIn(c, map) : 0f;
            bool home = chance > 0f && map.areaManager.Home[c];
            bool far = chance > 0f && !home && FarFromAnythingTheColonyBuilt(c);
            return RM_BurnKernel.LawfulBurnCell(inBounds, fogged, roofed, chance, home, far);
        }

        private bool FarFromAnythingTheColonyBuilt(IntVec3 c)
        {
            List<Building> buildings = map.listerBuildings.allBuildingsColonist;
            for (int i = 0; i < buildings.Count; i++)
            {
                if (RM_BurnKernel.TooCloseToColony((buildings[i].Position - c).LengthHorizontalSquared, PyrelandsTuning.StandingBurnMinDistFromColony))
                {
                    return false;
                }
            }
            return true;
        }
    }
}
