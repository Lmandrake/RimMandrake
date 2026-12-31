using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimMandrake.CreatureBehaviors;
using RimMandrake.EnvironmentalHazards;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // STILLSAND_PRECIOUS_CAVES_1 — the rare rock, and the precious cave under
    // almost every one. Owner, typed, volley turn 2: "The rare rock should be
    // celebrated and almost always featuring a precious cave."
    // Design: stillsand_turn3_development_2026-09-30.md §2.6; turn-4 rulings in
    // stillsand_bedazzle_cast_2026-09-30.md §0 (sinkholes OUT: every cave is in rock).
    //
    // TWO GenSteps, wired onto RM_Stillsand through BiomeDef.extraGenSteps
    // (Patches/RM_PreciousCaves_BiomeGenSteps.xml) — MapGenerator.GenerateMap
    // concatenates a biome's extraGenSteps into every map of that biome
    // (MEASURED, RimSage, Verse/MapGenerator.cs).
    //   1. RM_GenStep_PreciousCaveCarve, order 245: after RocksFromGrid (200),
    //      Terrain (210) and RemoveTinyIslands (240), before every structure,
    //      ruin, player-start and scatter step. STILLSAND_ONE_ISLAND_1: removes ALL
    //      natural rock and lays ONE yardang island laid along the wind, every map
    //      (New/MapGen/RM_RockIsland.cs), carves one roofed chamber at its deepest
    //      point and the shortest tunnel out of its SHADE face, sealed by a drift
    //      plug (cool, and the tenant stays in).
    //   2. RM_GenStep_PreciousCaveContents, order 965: after Plants (900), before
    //      Animals (1200) — rolls the precious table (RM_PreciousCaveDef, one roll
    //      per cave, weights from Mod Settings) and runs the row's elements.
    //
    // WHY NOT THE VANILLA/ODYSSEY CAVE MUTATORS (spec 1: "evaluate first").
    // MEASURED via RimSage: Caves / Cavern / UndergroundCave are TileMutatorDefs
    // whose workers (TileMutatorWorker_Caves → MapGenCavesUtility.GenerateCaves)
    // carve noise-steered tunnel networks through every elevation>0.7 cell in
    // GeneratePostElevationFertility. They are a property of a world TILE (the
    // planet is painted once, at the end — CLAUDE.md), they cut networks rather
    // than one chamber, nothing about them knows a sun, and Cavern requires
    // Mountainous hilliness, which a Stillsand outcrop is not. So none fits
    // "one chamber off the shade face, sized to the rock"; this step owns it.
    //
    // WHY THE ROWS REUSE RM_SetPieceElement BUT NOT RM_GenStep_PlacedSetPieces.
    // The shipped scatterer (EnvironmentalHazards) picks its own random scatter
    // sites; a cave's site is the carved chamber, decided here. What is reused is
    // its content vocabulary — every row's <elements> are RM_SetPieceElement
    // subclasses, so the shipped RM_SetPieceElement_SpawnMarker /
    // RM_SetPieceElement_AnchoredPawn drop straight into a row, and the cave
    // elements below also work inside a plain RM_GenStep_PlacedSetPieces (they
    // fall back to cells around the scatter site when no cave context is set).
    // The RSW / Utinni rows (krayt den, sarlacc seep, debt cave) arrive as
    // RM_PreciousCaveDefs in their own tiers' mods, by def, never by edit here.
    // ════════════════════════════════════════════════════════════════════

    public enum RM_CavePlace
    {
        back,
        centre,
        mouth,
        any,
    }

    /// <summary>One row of the precious table.</summary>
    public class RM_PreciousCaveDef : Def
    {
        /// <summary>Default table weight; Mod Settings may override per row.</summary>
        public float weight = 1f;

        /// <summary>Which naming tier owns the row (RM / RSW / RUT). Documentation only.</summary>
        public string tier = "RM";

        public List<RM_SetPieceElement> elements = new List<RM_SetPieceElement>();

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors())
            {
                yield return e;
            }
            if (weight < 0f)
            {
                yield return "weight is negative";
            }
            if (elements == null)
            {
                yield return "elements is null";
            }
        }
    }

    /// <summary>The cave being furnished. Set by RM_GenStep_PreciousCaveContents
    /// for the duration of one row's elements; null otherwise.</summary>
    public class RM_PreciousCaveContext
    {
        public static RM_PreciousCaveContext Current;

        public Map map;
        public List<IntVec3> floor = new List<IntVec3>();
        public IntVec3 centre;
        public IntVec3 mouth;
        public ThingDef rock;

        /// <summary>A floor cell for an element. back = farthest third from the
        /// mouth, mouth = nearest third, centre = nearest third to the chamber
        /// centre, any = anywhere. Invalid when no floor cell passes `ok`.</summary>
        public IntVec3 Pick(RM_CavePlace where, Predicate<IntVec3> ok)
        {
            List<IntVec3> cands = floor.Where(c => ok == null || ok(c)).ToList();
            if (cands.Count == 0)
            {
                return IntVec3.Invalid;
            }
            switch (where)
            {
                case RM_CavePlace.back:
                    cands.SortByDescending(c => c.DistanceToSquared(mouth));
                    break;
                case RM_CavePlace.mouth:
                    cands.SortBy(c => c.DistanceToSquared(mouth));
                    break;
                case RM_CavePlace.centre:
                    cands.SortBy(c => c.DistanceToSquared(centre));
                    break;
                default:
                    return cands.RandomElement();
            }
            int take = Math.Max(1, cands.Count / 3);
            return cands[Rand.Range(0, take)];
        }

        /// <summary>Cave context, or a stand-in built from the cells around `loc`
        /// when an element runs outside a cave (e.g. in RM_GenStep_PlacedSetPieces).</summary>
        public static RM_PreciousCaveContext For(IntVec3 loc, Map map)
        {
            if (Current != null && Current.map == map)
            {
                return Current;
            }
            RM_PreciousCaveContext ctx = new RM_PreciousCaveContext { map = map, centre = loc, mouth = loc };
            foreach (IntVec3 c in GenRadial.RadialCellsAround(loc, 3.9f, true))
            {
                if (c.InBounds(map) && c.Standable(map))
                {
                    ctx.floor.Add(c);
                }
            }
            return ctx;
        }

        public static bool FreeForItem(IntVec3 c, Map map)
        {
            return c.InBounds(map) && c.Standable(map) && c.GetEdifice(map) == null
                   && !c.GetThingList(map).Any(t => t.def.category == ThingCategory.Item
                                                    || t.def.category == ThingCategory.Building);
        }
    }

    // ── elements ───────────────────────────────────────────────────────────

    /// <summary>Paints a connected patch of terrain on the cave floor (the brine seep).</summary>
    public class RM_CaveElement_Terrain : RM_SetPieceElement
    {
        public TerrainDef terrain;
        public IntRange cells = new IntRange(4, 8);
        public RM_CavePlace place = RM_CavePlace.back;

        public override void SpawnAt(IntVec3 loc, Map map, GenStepParams parms)
        {
            if (terrain == null)
            {
                Log.Error("[Stillsand] RM_CaveElement_Terrain has no terrain configured.");
                return;
            }
            RM_PreciousCaveContext ctx = RM_PreciousCaveContext.For(loc, map);
            IntVec3 seed = ctx.Pick(place, c => c.GetEdifice(map) == null);
            if (!seed.IsValid)
            {
                return;
            }
            HashSet<IntVec3> floor = new HashSet<IntVec3>(ctx.floor);
            int want = cells.RandomInRange;
            Queue<IntVec3> q = new Queue<IntVec3>();
            HashSet<IntVec3> seen = new HashSet<IntVec3> { seed };
            q.Enqueue(seed);
            int painted = 0;
            while (q.Count > 0 && painted < want)
            {
                IntVec3 c = q.Dequeue();
                map.terrainGrid.SetTerrain(c, terrain);
                painted++;
                foreach (IntVec3 n in GenAdj.CardinalDirections.Select(d => c + d).InRandomOrder())
                {
                    if (floor.Contains(n) && seen.Add(n) && n.GetEdifice(map) == null)
                    {
                        q.Enqueue(n);
                    }
                }
            }
        }
    }

    /// <summary>Spawns things on the cave floor: item stacks, buildings, filth.
    /// `softThingDefs` names defs from mods that may be absent — the first loaded
    /// one is used and none-loaded spawns nothing (no cross-reference error).
    /// `rockChunk` spawns the outcrop's own chunk instead of `thing`.</summary>
    public class RM_CaveElement_Things : RM_SetPieceElement
    {
        public ThingDef thing;
        public List<string> softThingDefs;
        public bool rockChunk;
        public ThingDef stuff;
        public IntRange stackCount = new IntRange(1, 1);
        public IntRange stacks = new IntRange(1, 1);
        public RM_CavePlace place = RM_CavePlace.any;

        public override void SpawnAt(IntVec3 loc, Map map, GenStepParams parms)
        {
            RM_PreciousCaveContext ctx = RM_PreciousCaveContext.For(loc, map);
            ThingDef def = Resolve(ctx);
            if (def == null)
            {
                return;
            }
            int n = stacks.RandomInRange;
            for (int i = 0; i < n; i++)
            {
                if (def.IsFilth)
                {
                    IntVec3 fc = ctx.Pick(place, c => c.InBounds(map) && c.Standable(map));
                    if (fc.IsValid)
                    {
                        FilthMaker.TryMakeFilth(fc, map, def, Math.Max(1, stackCount.RandomInRange));
                    }
                    continue;
                }
                // A multi-cell building needs its whole footprint free, not just its centre.
                IntVec3 cell = def.size.x * def.size.z > 1
                    ? ctx.Pick(place, c => GenAdj.OccupiedRect(c, Rot4.North, def.size).Cells.All(o => RM_PreciousCaveContext.FreeForItem(o, map)))
                    : ctx.Pick(place, c => RM_PreciousCaveContext.FreeForItem(c, map));
                if (!cell.IsValid)
                {
                    return;
                }
                ThingDef useStuff = def.MadeFromStuff ? (stuff ?? GenStuff.DefaultStuffFor(def)) : null;
                Thing t = ThingMaker.MakeThing(def, useStuff);
                if (def.stackLimit > 1)
                {
                    t.stackCount = Mathf.Clamp(stackCount.RandomInRange, 1, def.stackLimit);
                }
                GenSpawn.Spawn(t, cell, map);
            }
        }

        private ThingDef Resolve(RM_PreciousCaveContext ctx)
        {
            if (rockChunk)
            {
                return ctx.rock?.building?.mineableThing;
            }
            if (thing != null)
            {
                return thing;
            }
            if (softThingDefs != null)
            {
                for (int i = 0; i < softThingDefs.Count; i++)
                {
                    ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(softThingDefs[i]);
                    if (d != null)
                    {
                        return d;
                    }
                }
            }
            return null;
        }
    }

    /// <summary>Spawns wild animals (no faction) on the cave floor.</summary>
    public class RM_CaveElement_Pawns : RM_SetPieceElement
    {
        public PawnKindDef kind;
        public IntRange count = new IntRange(1, 1);
        public RM_CavePlace place = RM_CavePlace.back;

        /// <summary>STILLSAND_ONE_ISLAND_1, bar 9 "occupied": the den sleep (RM_CaveDormant) laid on the tenant, so it
        /// stays where it lies, needs no food, and wakes when hurt or when someone comes close.</summary>
        public HediffDef dormant;

        /// <summary>A guard defends the den when woken (manhunter) and keeps the cave from counting as held while it
        /// lives on the cave floor. Harmless small life (a light-eater swarm) is guard="false".</summary>
        public bool guard = true;

        public override void SpawnAt(IntVec3 loc, Map map, GenStepParams parms)
        {
            if (kind == null)
            {
                Log.Error("[Stillsand] RM_CaveElement_Pawns has no kind configured.");
                return;
            }
            RM_PreciousCaveContext ctx = RM_PreciousCaveContext.For(loc, map);
            RM_MapComponent_PreciousCave comp = RM_MapComponent_PreciousCave.For(map);
            int n = count.RandomInRange;
            for (int i = 0; i < n; i++)
            {
                IntVec3 cell = ctx.Pick(place, c => c.InBounds(map) && c.Standable(map) && c.GetFirstPawn(map) == null);
                if (!cell.IsValid)
                {
                    return;
                }
                Pawn pawn = PawnGenerator.GeneratePawn(new PawnGenerationRequest(kind, null,
                    PawnGenerationContext.NonPlayer, forceGenerateNewPawn: true, canGeneratePawnRelations: false));
                GenSpawn.Spawn(pawn, cell, map);
                comp?.denOccupants.Add(pawn); // PRECIOUS_CAVE_DEN_OCCUPANT_1
                if (guard)
                {
                    comp?.denGuards.Add(pawn);
                }
                if (dormant != null)
                {
                    RM_CaveDormancy.MakeDormant(pawn, dormant, guard);
                }
            }
        }
    }

    // ── map component: the outcrop's record and the landing letter ────────

    public class RM_MapComponent_PreciousCave : MapComponent
    {
        // Saved: what the letter needs, so it can fire once the map is home.
        public bool hasOutcrop;
        public bool hasCave;
        public bool isTor;
        public bool letterSent;
        public string outcropLabel;
        public string compassWord;
        public string rowDefName;
        public IntVec3 lookCell = IntVec3.Invalid;

        // STILLSAND_CAVE_AS_PLACE_1: the cave floor, kept (it used to be mapgen-only) so the
        // preservation register can tell a cave cell later; and the things it has frozen.
        public List<IntVec3> caveCells = new List<IntVec3>();

        /// <summary>STILLSAND_EVENT_CREATURES_REMAINDER_1: set once the den quest clears the den.</summary>
        public bool denCleared;

        public List<Thing> frozenThings = new List<Thing>();

        /// <summary>PRECIOUS_CAVE_DEN_OCCUPANT_1: the animals the cave was generated holding, so the den quest
        /// names THIS den's occupant and not the first wild pawn of that kind anywhere on the map.</summary>
        public List<Pawn> denOccupants = new List<Pawn>();

        /// <summary>The den's living occupant of this kind: a saved occupant first; else (a save from before the
        /// list existed) a wild one of the kind standing on the cave floor. Null when none.</summary>
        public Pawn DenOccupant(string kind)
        {
            for (int i = 0; i < denOccupants.Count; i++)
            {
                Pawn p = denOccupants[i];
                if (p != null && p.Spawned && !p.Dead && p.Map == map && p.Faction == null
                    && p.kindDef != null && p.kindDef.defName == kind)
                {
                    return p;
                }
            }
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                if (!p.Dead && p.Faction == null && p.kindDef != null && p.kindDef.defName == kind
                    && caveCells.Contains(p.Position))
                {
                    return p;
                }
            }
            return null;
        }

        /// <summary>Corpse thingIDNumber -> its vanishAfterTimestamp before preservation zeroed it, so release can put it back.</summary>
        public Dictionary<int, int> frozenVanish = new Dictionary<int, int>();

        // STILLSAND_ONE_ISLAND_1: the island and the sealed mouth, saved for the probe and the cooling seed.
        public IntVec3 islandCentre = IntVec3.Invalid;
        public CellRect islandRect;
        public int islandCellCount;
        public IntVec3 chamberCentreSaved = IntVec3.Invalid;
        public IntVec3 mouthCellSaved = IntVec3.Invalid;
        public IntVec3 plugCell = IntVec3.Invalid;
        public ThingDef plugDef;
        public bool caveSealed;
        public float caveStartTemperature = 15f;
        public bool coolSeeded;

        /// <summary>The tenants that make the cave a den (RM_CaveElement_Pawns guard="true"). While one of them is
        /// alive, wild and on the cave floor, the cave is not held: nothing is preserved.</summary>
        public List<Pawn> denGuards = new List<Pawn>();

        // Mapgen-only hand-off from the carve step to the contents step.
        [Unsaved] public List<IntVec3> chamberFloor = new List<IntVec3>();
        [Unsaved] public IntVec3 chamberCentre = IntVec3.Invalid;
        [Unsaved] public IntVec3 mouthCell = IntVec3.Invalid;
        [Unsaved] public ThingDef rockDef;

        public RM_MapComponent_PreciousCave(Map map) : base(map)
        {
        }

        public static RM_MapComponent_PreciousCave For(Map map)
        {
            return map?.GetComponent<RM_MapComponent_PreciousCave>();
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref hasOutcrop, "hasOutcrop");
            Scribe_Values.Look(ref hasCave, "hasCave");
            Scribe_Values.Look(ref isTor, "isTor");
            Scribe_Values.Look(ref letterSent, "letterSent");
            Scribe_Values.Look(ref outcropLabel, "outcropLabel");
            Scribe_Values.Look(ref compassWord, "compassWord");
            Scribe_Values.Look(ref rowDefName, "rowDefName");
            Scribe_Values.Look(ref lookCell, "lookCell", IntVec3.Invalid);
            Scribe_Values.Look(ref denCleared, "denCleared");
            Scribe_Collections.Look(ref caveCells, "caveCells", LookMode.Value);
            Scribe_Collections.Look(ref frozenThings, "frozenThings", LookMode.Reference);
            Scribe_Collections.Look(ref denOccupants, "denOccupants", LookMode.Reference);
            Scribe_Collections.Look(ref frozenVanish, "frozenVanish", LookMode.Value, LookMode.Value);
            Scribe_Values.Look(ref islandCentre, "islandCentre", IntVec3.Invalid);
            Scribe_Values.Look(ref islandRect, "islandRect");
            Scribe_Values.Look(ref islandCellCount, "islandCellCount");
            Scribe_Values.Look(ref chamberCentreSaved, "chamberCentre", IntVec3.Invalid);
            Scribe_Values.Look(ref mouthCellSaved, "mouthCell", IntVec3.Invalid);
            Scribe_Values.Look(ref plugCell, "plugCell", IntVec3.Invalid);
            Scribe_Defs.Look(ref plugDef, "plugDef");
            Scribe_Values.Look(ref caveSealed, "caveSealed");
            Scribe_Values.Look(ref caveStartTemperature, "caveStartTemperature", 15f);
            Scribe_Values.Look(ref coolSeeded, "coolSeeded");
            Scribe_Collections.Look(ref denGuards, "denGuards", LookMode.Reference);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                caveCells = caveCells ?? new List<IntVec3>();
                denGuards = denGuards ?? new List<Pawn>();
                denGuards.RemoveAll(p => p == null);
                denOccupants = denOccupants ?? new List<Pawn>();
                denOccupants.RemoveAll(p => p == null);
                frozenThings = frozenThings ?? new List<Thing>();
                frozenThings.RemoveAll(t => t == null);
                frozenVanish = frozenVanish ?? new Dictionary<int, int>();
            }
        }

        public override void MapComponentTick()
        {
            if (hasCave && !coolSeeded)
            {
                SeedCaveCool();
            }
            if (hasCave && Find.TickManager.TicksGame % CoolInterval == 0 && RM_StillsandScope.CaveCool)
            {
                HoldCaveCool();
            }
            if (hasCave && Find.TickManager.TicksGame % RM_CavePreservation.ScanInterval == 0)
            {
                RM_CavePreservation.Scan(this);
            }
            if (letterSent || !hasOutcrop || Find.TickManager.TicksGame % 120 != 0 || !map.IsPlayerHome || !RM_StillsandScope.ArrivalLetters)
            {
                return;
            }
            letterSent = true;
            Find.LetterStack.ReceiveLetter("Rock island", LetterText(), LetterDefOf.NeutralEvent,
                lookCell.IsValid ? new LookTargets(new TargetInfo(lookCell, map)) : LookTargets.Invalid);
        }

        /// <summary>A giant (body size 3 or more) that no one owns is inside the cave and the den has not
        /// been cleared: the cave is a den, not yet a precious cave, and preserves nothing.</summary>
        /// <summary>STILLSAND_ONE_ISLAND_1, bar 9 "cool": the sealed chamber is an enclosed room under thick roof, so
        /// vanilla's deep equalisation (RoomTempTracker, toward 15 C) holds it cool. A new room starts at the outdoor
        /// temperature, so once, on the first tick of the finished map, the chamber room is set to the cave's start
        /// temperature. Only a room that does not use the outdoor temperature (sealed) is touched.</summary>
        private void SeedCaveCool()
        {
            coolSeeded = true;
            IntVec3 c = chamberCentreSaved.IsValid ? chamberCentreSaved : (caveCells.Count > 0 ? caveCells[0] : IntVec3.Invalid);
            if (!c.IsValid || !c.InBounds(map))
            {
                return;
            }
            Room room = c.GetRoom(map);
            if (room == null || room.UsesOutdoorTemperature)
            {
                return;
            }
            room.Temperature = Mathf.Min(room.Temperature, caveStartTemperature);
        }

        // review_003 SR3-4: the seeding above is given once, and on a hot tile the heat that leaks through the walls beats the base
        // game's weak pull toward 15 C (a shut cave settled at 48 C under 60 C). The rock is deep: for as long as the cave is a
        // closed room its air is drawn back to CaveCoolC. A room the player walls off inside the cave is held as well; a room that
        // is mostly the player's own building beside the rock is not.
        public const float CaveCoolC = 18f;
        private const int CoolInterval = 120;
        private const float CoolShare = 0.35f;   // of what is over CaveCoolC, each interval
        private static readonly HashSet<Room> coolSeen = new HashSet<Room>();
        public int coolRooms;

        private void HoldCaveCool()
        {
            coolSeen.Clear();
            coolRooms = 0;
            for (int i = 0; i < caveCells.Count; i++)
            {
                IntVec3 c = caveCells[i];
                if (!c.InBounds(map)) continue;
                Room room = c.GetRoom(map);
                if (room == null || room.IsDoorway || !coolSeen.Add(room) || room.UsesOutdoorTemperature) continue;
                if (!MostlyUnderRock(room)) continue;
                coolRooms++;
                float over = room.Temperature - CaveCoolC;
                if (over > 0f) room.Temperature -= over * CoolShare;
            }
            coolSeen.Clear();
        }

        private bool MostlyUnderRock(Room room)
        {
            int natural = 0, all = 0;
            foreach (IntVec3 c in room.Cells)
            {
                all++;
                RoofDef r = map.roofGrid.RoofAt(c);
                if (r != null && r.isNatural) natural++;
            }
            return all > 0 && natural * 2 > all;
        }

        public bool DenHeld()
        {
            if (denCleared || !hasCave)
            {
                return false;
            }
            for (int i = 0; i < denGuards.Count; i++)
            {
                Pawn g = denGuards[i];
                if (g != null && g.Spawned && !g.Dead && g.Map == map && g.Faction == null && caveCells.Contains(g.Position))
                {
                    return true;
                }
            }
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                if (!p.Dead && p.Faction == null && p.RaceProps.Animal && p.BodySize >= 3f && caveCells.Contains(p.Position))
                {
                    return true;
                }
            }
            return false;
        }

        public string LetterText()
        {
            StringBuilder sb = new StringBuilder();
            sb.Append(compassWord == "centre" || compassWord.NullOrEmpty()
                ? "A rock island stands in the middle of the plain."
                : "A rock island stands to the " + compassWord + ".");
            sb.Append("\n\nIt is the only stone for a long way in any direction: a long ridge of "
                      + (rockDef?.label ?? (outcropLabel ?? "stone").Replace(" yardang", "")) + " laid along the wind like a hull. Its shaded side is the best shade on the map.");
            if (hasCave)
            {
                sb.Append("\n\nOn the shaded side, blown sand has packed into a cave mouth. Dig it out and the cave behind is cool and dark, a place to rest and store things. Caves out here are never empty: be ready for whatever lives in it.");
            }
            return sb.ToString();
        }
    }

    // ── genstep 1: the rock and the chamber ───────────────────────────────

    public class RM_GenStep_PreciousCaveCarve : GenStep
    {
        // ── STILLSAND_ONE_ISLAND_1: the one rock island (numbers are tuning fields; set in the GenStepDef XML) ──
        /// <summary>Island area as a fraction of the map's cells (bar 1: a landmark, but the map stays an ocean).
        /// 0.025-0.035 on 250x250 is about 1500-2200 cells: roughly 70-85 long by 20-28 wide.</summary>
        public FloatRange islandAreaFraction = new FloatRange(0.025f, 0.035f);
        /// <summary>Clamp on the island's area whatever the map size; the lower bound keeps a cave possible.</summary>
        public int islandMinArea = 420;
        public int islandMaxArea = 3400;
        /// <summary>Length over width of the yardang (semi-axis ratio).</summary>
        public float yardangAspect = 2.9f;
        /// <summary>How much the downwind tail narrows (0 = plain ellipse).</summary>
        public float yardangTaper = 0.45f;
        /// <summary>Sideways wobble along the length, as a fraction of the half-width.</summary>
        public float yardangWobble = 0.18f;
        /// <summary>Cells of open sand between the island and every map edge (scaled down on maps under 250).</summary>
        public int islandEdgeMargin = 25;
        /// <summary>Island centre distance from the map centre, as a fraction of half the map's short side
        /// (the ship lands near the centre). 0.45-0.72 on 250x250 is 56-90 cells.</summary>
        public FloatRange islandCentreDistance = new FloatRange(0.45f, 0.72f);
        public int islandPlacementAttempts = 400;
        /// <summary>Island cells at least this deep inside the rock get overhead-mountain roof.</summary>
        public int roofInteriorDepth = 4;

        // ── the cave ──
        public int minChamberRadius = 2;
        public int maxChamberRadius = 6;
        /// <summary>The mouth opens within this many degrees of the shadow direction (on the shade face); the
        /// shortest tunnel inside that fan wins.</summary>
        public float mouthFanDegrees = 70f;
        /// <summary>The wind-packed sand that has drifted into the mouth and seals the cave: mined open by the
        /// player. Sealed, the chamber is an enclosed room under thick roof, so vanilla's deep-rock equalisation
        /// (RoomTempTracker, toward 15 C) keeps it cool, and the tenant cannot wander out into the sun.</summary>
        public ThingDef mouthPlug;
        /// <summary>Temperature the sealed chamber starts at, once the map is ready (C). Vanilla then holds it
        /// near 15 C under the thick roof.</summary>
        public float caveStartTemperature = 15f;

        public override int SeedPart => 412907713;

        public override void Generate(Map map, GenStepParams parms)
        {
            if (!RM_PreciousCaveSettings.genStepEnabled || !RM_StillsandScope.RockIsland || map == null || map.IsPocketMap
                || (map.generatorDef?.isUnderground ?? false) || map.TileInfo == null || map.TileInfo.WaterCovered)
            {
                return;
            }
            RM_MapComponent_PreciousCave comp = RM_MapComponent_PreciousCave.For(map);
            if (comp == null)
            {
                return;
            }
            bool wasEnabled = map.regionAndRoomUpdater.Enabled;
            map.regionAndRoomUpdater.Enabled = false;
            try
            {
                Carve(map, comp);
            }
            catch (Exception e)
            {
                Log.Error("[Stillsand] rock island / cave carve failed: " + e);
            }
            finally
            {
                map.regionAndRoomUpdater.Enabled = wasEnabled;
            }
        }

        private void Carve(Map map, RM_MapComponent_PreciousCave comp)
        {
            int w = map.Size.x;
            int h = map.Size.z;
            ShadowDirection(map, out double sdx, out double sdz, out string sunSource);

            // 1. The ocean: every natural rock, roof, chunk and stony patch goes.
            RM_RockIsland.ClearReport cleared = RM_RockIsland.ClearAllRock(map);
            ThingDef rock = RM_RockIsland.ChooseRock(map, cleared.dominantRock);

            // 2. The one island, every map, whatever the tile's hilliness.
            int cells = w * h;
            int area = Mathf.Clamp(Mathf.RoundToInt(cells * islandAreaFraction.RandomInRange), islandMinArea, islandMaxArea);
            int shortSide = Math.Min(w, h);
            float sizeScale = Mathf.Clamp01(shortSide / 250f);
            RM_RockIsland.IslandParams ip = new RM_RockIsland.IslandParams
            {
                area = area,
                aspect = yardangAspect,
                taper = yardangTaper,
                wobble = yardangWobble,
                edgeMargin = Math.Max(4, Mathf.RoundToInt(islandEdgeMargin * sizeScale)),
                minCentreDist = islandCentreDistance.min * shortSide / 2f,
                maxCentreDist = islandCentreDistance.max * shortSide / 2f,
                attempts = islandPlacementAttempts,
            };
            List<IntVec3> island = RM_RockIsland.BuildIsland(map, rock, sdx, sdz, ip, out IntVec3 islandCentre);
            if (island.Count == 0)
            {
                // A map too small for the margins: try again with half the distance and margin before giving up.
                ip.minCentreDist *= 0.5;
                ip.edgeMargin = Math.Max(3, ip.edgeMargin / 2);
                ip.area = Math.Max(120, area / 2);
                island = RM_RockIsland.BuildIsland(map, rock, sdx, sdz, ip, out islandCentre);
            }
            Log.Message("[Stillsand] rock ocean: removed " + cleared.rockCells + " rock + " + cleared.oreCells + " ore cells, "
                        + cleared.roofCells + " roof cells, " + cleared.chunks + " chunks/rubble, repainted "
                        + cleared.terrainCells + " stony cells; island " + island.Count + " cells of " + rock.defName
                        + " (target " + area + ") at " + islandCentre + ".");
            if (island.Count == 0)
            {
                Log.Warning("[Stillsand] rock island: no placement fitted on a " + w + "x" + h + " map; the map has no rock.");
                return;
            }
            int roofed = RM_RockIsland.RoofInterior(map, island, roofInteriorDepth);
            int ore = RM_RockIsland.LayLode(map, island, cleared);
            if (ore > 0) Log.Message("[Stillsand] rich lode: " + ore + " cells of ore in the island.");

            List<int> outcrop = island.Select(c => c.z * w + c.x).ToList();
            IntVec3 centroid = Centroid(outcrop, w);
            comp.hasOutcrop = true;
            comp.isTor = false;
            comp.rockDef = rock;
            comp.outcropLabel = (rock?.label ?? "stone") + " yardang";
            comp.compassWord = RM_PreciousCaveGeometry.CompassWord(centroid.x - w / 2.0, centroid.z - h / 2.0);
            comp.lookCell = centroid;
            comp.islandCentre = centroid;
            comp.islandRect = CellRect.FromCellList(island);
            comp.islandCellCount = island.Count;
            MapGenerator.UsedRects.Add(comp.islandRect.ExpandedBy(3).ClipInsideMap(map));

            bool[] rockGrid = RockGrid(map, w, h);
            int[] depth = RM_PreciousCaveGeometry.DepthMap(rockGrid, w, h);
            int centreIdx = RM_PreciousCaveGeometry.DeepestCell(outcrop, depth, w);
            if (centreIdx < 0)
            {
                return;
            }
            int r = RM_PreciousCaveGeometry.ChamberRadius(outcrop.Count, depth[centreIdx], minChamberRadius, maxChamberRadius);
            IntVec3 centre = new IntVec3(centreIdx % w, 0, centreIdx / w);
            if (r <= 0)
            {
                Log.Message("[Stillsand] precious cave: " + comp.outcropLabel + " (" + outcrop.Count + " cells) is too thin for a chamber; no cave.");
                return;
            }

            List<int> tunnel = new List<int>();
            double angle = RM_PreciousCaveGeometry.ShortestShadeMouth(rockGrid, w, h, centre.x, centre.z, sdx, sdz,
                mouthFanDegrees, 10.0, tunnel, out int exitIdx);
            if (double.IsNaN(angle))
            {
                Log.Message("[Stillsand] precious cave: no shade-side way out of " + comp.outcropLabel + "; no cave.");
                return;
            }

            TerrainDef floor = rock?.building?.naturalTerrain;
            HashSet<IntVec3> chamber = new HashSet<IntVec3>();
            foreach (IntVec3 c in GenRadial.RadialCellsAround(centre, r + 0.5f, true))
            {
                if (c.InBounds(map) && (c.DistanceTo(centre) <= r - 0.5f || Rand.Chance(0.55f)))
                {
                    chamber.Add(c);
                }
            }
            // The tunnel, in march order from the chamber out to the mouth.
            List<IntVec3> ordered = tunnel.Select(ti => new IntVec3(ti % w, 0, ti / w)).Where(c => !chamber.Contains(c)).ToList();
            IntVec3 perp = new IntVec3((int)Math.Round(-sdz), 0, (int)Math.Round(sdx));
            List<IntVec3> tunnelCells = new List<IntVec3>(ordered);
            int narrowFrom = Math.Max(0, ordered.Count - 4); // the mouth end stays one cell wide, so one plug seals it
            for (int k = 0; k < narrowFrom; k++)
            {
                if (r >= 3)
                {
                    IntVec3 side = ordered[k] + perp;
                    if (side.InBounds(map) && depth[side.z * w + side.x] >= 2 && side.GetEdifice(map) is Building b && b.def.building.isNaturalRock)
                    {
                        tunnelCells.Add(side);
                    }
                }
            }

            foreach (IntVec3 c in chamber.Concat(tunnelCells))
            {
                Building ed = c.GetEdifice(map);
                if (ed != null && ed.def.building != null && ed.def.building.isNaturalRock)
                {
                    ed.Destroy(DestroyMode.Vanish);
                }
                if (floor != null && !c.GetTerrain(map).IsWater)
                {
                    map.terrainGrid.SetTerrain(c, floor);
                }
                map.roofGrid.SetRoof(c, RoofDefOf.RoofRockThick);
            }

            // The mouth: the outermost tunnel cell is an open notch in the shade face (seen from the sand); the
            // next one in is the drift plug. Short tunnels put the plug in the face itself.
            IntVec3 exit = new IntVec3(exitIdx % w, 0, exitIdx / w);
            IntVec3 plugCell = IntVec3.Invalid;
            if (ordered.Count > 0)
            {
                IntVec3 notch = ordered[ordered.Count - 1];
                plugCell = ordered.Count >= 3 ? ordered[ordered.Count - 2] : notch;
                if (plugCell != notch)
                {
                    map.roofGrid.SetRoof(notch, null);
                }
            }
            bool sealedCave = false;
            if (mouthPlug != null && plugCell.IsValid)
            {
                GenSpawn.Spawn(ThingMaker.MakeThing(mouthPlug), plugCell, map);
                sealedCave = SealHolds(map, centre, new HashSet<IntVec3>(chamber.Concat(tunnelCells)));
                if (!sealedCave)
                {
                    Log.Warning("[Stillsand] precious cave: the drift plug at " + plugCell + " does not seal the cave (open path to the sand); the cave will take outdoor air.");
                }
            }

            comp.hasCave = true;
            comp.chamberCentre = centre;
            comp.chamberCentreSaved = centre;
            comp.mouthCell = exit;
            comp.mouthCellSaved = exit;
            comp.plugCell = plugCell;
            comp.plugDef = mouthPlug;
            comp.caveSealed = sealedCave;
            comp.caveStartTemperature = caveStartTemperature;
            comp.chamberFloor = chamber.Where(c => c.InBounds(map)).ToList();
            comp.lookCell = exit;

            double mdx = exit.x - centre.x;
            double mdz = exit.z - centre.z;
            double dot = (mdx * sdx + mdz * sdz) / Math.Max(1e-6, Math.Sqrt(mdx * mdx + mdz * mdz));
            Log.Message("[Stillsand] precious cave: " + comp.outcropLabel + " to the " + comp.compassWord + " (" + outcrop.Count
                        + " cells, " + roofed + " roofed), chamber r=" + r + " at " + centre + ", tunnel " + ordered.Count
                        + ", mouth " + exit + " plug " + plugCell + " sealed=" + sealedCave + " (" + angle.ToString("0")
                        + " deg off the shadow line, facing-away dot " + dot.ToString("0.00") + ", sun from " + sunSource + ").");
        }

        /// <summary>True when, with the plug in place, no passable path leads from the chamber out of the carved cells.
        /// Rooms are cardinal (regions never join diagonally), so a cardinal flood is the room test.</summary>
        private static bool SealHolds(Map map, IntVec3 start, HashSet<IntVec3> cave)
        {
            HashSet<IntVec3> seen = new HashSet<IntVec3> { start };
            Queue<IntVec3> q = new Queue<IntVec3>();
            q.Enqueue(start);
            while (q.Count > 0)
            {
                IntVec3 c = q.Dequeue();
                if (!cave.Contains(c))
                {
                    return false;
                }
                for (int i = 0; i < 4; i++)
                {
                    IntVec3 n = c + GenAdj.CardinalDirections[i];
                    if (!n.InBounds(map) || seen.Contains(n))
                    {
                        continue;
                    }
                    Building ed = n.GetEdifice(map);
                    if (ed != null && ed.def.passability == Traversability.Impassable)
                    {
                        continue;
                    }
                    seen.Add(n);
                    q.Enqueue(n);
                }
            }
            return true;
        }

        // The tile's sun bearing (§2.7): the pinned-sun geometry when the biome
        // carries RM_PinnedSunExtension (Stillsand does), else the sun-heat
        // extension's substellar point, else a random bearing. Read from the
        // biome's data, not the Mod Settings sky toggle: where the sun stands is
        // a fact of the tile whether or not the sky is pinned. Always returns a unit vector.
        private static void ShadowDirection(Map map, out double dx, out double dz, out string source)
        {
            dx = 0;
            dz = 0;
            source = null;
            RM_MapComponent_PinnedSun pin = RM_MapComponent_PinnedSun.For(map);
            if (pin != null && pin.Extension != null && map.Tile.Valid)
            {
                Vector2 v = pin.ShadowDirection;
                dx = v.x;
                dz = v.y;
                source = "pinned sun";
            }
            else
            {
                RM_SunHeatExtension heat = map.Biome?.GetModExtension<RM_SunHeatExtension>();
                if (heat != null && map.Tile.Valid && Find.WorldGrid != null)
                {
                    Vector2 ll = Find.WorldGrid.LongLatOf(map.Tile);
                    RM_MapComponent_PinnedSun.SunGeometry(ll.y, ll.x, heat.substellarLatitude, heat.substellarLongitude,
                        out float bearing, out float _);
                    float b = bearing * Mathf.Deg2Rad;
                    dx = -Mathf.Sin(b);
                    dz = -Mathf.Cos(b);
                    source = "substellar point";
                }
            }
            double len = Math.Sqrt(dx * dx + dz * dz);
            if (source == null || len < 1e-4)
            {
                float a = Rand.Range(0f, 360f) * Mathf.Deg2Rad;
                dx = Mathf.Sin(a);
                dz = Mathf.Cos(a);
                source = source == null ? "random (biome has no sun data)" : "random (sun at the zenith, no shadow line)";
                return;
            }
            dx /= len;
            dz /= len;
        }

        private static bool[] RockGrid(Map map, int w, int h)
        {
            bool[] grid = new bool[w * h];
            for (int z = 0; z < h; z++)
            {
                for (int x = 0; x < w; x++)
                {
                    grid[z * w + x] = RM_RockIsland.IsNaturalRock(new IntVec3(x, 0, z).GetEdifice(map));
                }
            }
            return grid;
        }

        private static IntVec3 Centroid(List<int> cells, int w)
        {
            double sx = 0, sz = 0;
            foreach (int i in cells)
            {
                sx += i % w;
                sz += i / w;
            }
            return new IntVec3((int)Math.Round(sx / cells.Count), 0, (int)Math.Round(sz / cells.Count));
        }
    }

    // ── genstep 2: the precious table ─────────────────────────────────────

    public class RM_GenStep_PreciousCaveContents : GenStep
    {
        public override int SeedPart => 690331517;

        public override void Generate(Map map, GenStepParams parms)
        {
            RM_MapComponent_PreciousCave comp = RM_MapComponent_PreciousCave.For(map);
            if (comp == null || !comp.hasCave || comp.chamberFloor.NullOrEmpty() || !RM_PreciousCaveSettings.genStepEnabled)
            {
                return;
            }
            comp.caveCells = new List<IntVec3>(comp.chamberFloor);
            List<RM_PreciousCaveDef> rows = DefDatabase<RM_PreciousCaveDef>.AllDefsListForReading
                .Where(RM_PreciousCaveSettings.RowEnabled).ToList();
            List<double> weights = rows.Select(d => (double)Math.Max(0f, RM_PreciousCaveSettings.RowWeight(d))).ToList();
            int pick = RM_PreciousCaveGeometry.WeightedPick(weights, Rand.Value);
            string table = string.Join(", ", rows.Select((d, i) => d.defName + "=" + weights[i].ToString("0.##")));
            if (pick < 0)
            {
                Log.Message("[Stillsand] precious cave roll: no row enabled with weight > 0 [" + table + "]; the cave stays bare.");
                return;
            }
            RM_PreciousCaveDef row = rows[pick];
            comp.rowDefName = row.defName;
            Log.Message("[Stillsand] precious cave roll: " + row.defName + " (" + row.tier + ") in the "
                        + comp.outcropLabel + " at " + comp.chamberCentre + " [" + table + "]");

            RM_PreciousCaveContext.Current = new RM_PreciousCaveContext
            {
                map = map,
                floor = comp.chamberFloor,
                centre = comp.chamberCentre,
                mouth = comp.mouthCell,
                rock = comp.rockDef,
            };
            try
            {
                foreach (RM_SetPieceElement el in row.elements)
                {
                    try
                    {
                        el?.SpawnAt(comp.chamberCentre, map, parms);
                    }
                    catch (Exception e)
                    {
                        Log.Error("[Stillsand] precious cave row " + row.defName + ": element " + el?.GetType().Name + " failed: " + e);
                    }
                }
            }
            finally
            {
                RM_PreciousCaveContext.Current = null;
            }
        }
    }
}
