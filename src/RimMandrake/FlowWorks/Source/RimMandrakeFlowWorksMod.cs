using UnityEngine;
using Verse;

// The JawaBench bridge companion (bridgetools/JawaBench.BridgeTools) drives this mod's internal cord geometry types
// (_Shared/SlackGeometry is internal in each assembly since the hose port).
[assembly: System.Runtime.CompilerServices.InternalsVisibleTo("JawaBench.BridgeTools")]

namespace RimMandrake.FlowWorks
{
    // ════════════════════════════════════════════════════════════════════
    // MOD_OPTIONS_RETROFIT_1 — Mod Settings for FlowWorks.
    //
    // Precedent: src/RimMandrake/GelatinousSlime/Source/SlimeMod.cs and
    // src/RimMandrake/Greentide/Source/RM_GreentideMod.cs.
    //
    // This screen covers excavation, flow and pits. The water-effects engine
    // came in with the 2026-09-16 merge and keeps its own screen beside this
    // one under the FlowWorks name (Source/ManyWaters/RiverSteamSettings.cs);
    // the old Pits screen retired 2026-10-02 (PIT_LEGACY_CODE_RETIRE_1) and its
    // four surviving settings live here.
    //
    // ⚠️ `canalFlowEnabled`, `flowRateMultiplier` and `floodVolumeMultiplier`
    // are GONE. They existed only to scale CompFluidReservoir's drip and
    // re-flood cadence, and ruling 24 (owner, 2026-09-16) deleted that comp
    // outright — a source is not a building. A slider that moves nothing is
    // worse than an absent one, so they are removed rather than left inert.
    // ════════════════════════════════════════════════════════════════════
    public class RimMandrakeFlowWorksSettings : ModSettings
    {
        // ── the depth engine (rulings 17-19, 21, 26) ──────────────────────
        //   4. depthEngineEnabled — master switch for the depth/fill grid and
        //      its pulse. Off: nothing pours, nothing overflows, and a dug
        //      channel is inert earthworks. Digging and the depth-derived
        //      movement cost are UNAFFECTED, because those are properties of
        //      terrain the player already paid labour for.
        //   5. pulseIntervalTicks — how often the sort-and-overflow runs.
        //      Never per tick; pillar 2 forbids a fluid simulation outright.
        //   6. flowPerPulse — how many fill levels one cell may take in from
        //      its neighbours per pulse. The viscosity dial, effectively.
        //   7. digToDepthEnabled — deepening. Off: one level only, the way
        //      the mod shipped before the four-depth ruling.
        public static bool depthEngineEnabled = true;
        // Applies on the NEXT LOAD only (owner 2026-10-22: "We shouldn't be supporting live changes to the physics."). The
        // checkbox writes depthEngineEnabled; the running game reads DepthEngineActive, the value its game started with.
        // depthEngineLiveForTests is the proof harness's switch (never saved, never shown): on, the live value is read.
        public static bool depthEngineLiveForTests = false;
        private static object engineKey;
        private static bool engineAtLoad = true;
        public static bool DepthEngineActive => EngineSwitch.Resolve(ref engineKey, ref engineAtLoad, Current.Game, depthEngineEnabled, depthEngineLiveForTests);
        public static float pulseIntervalTicks = 250f;
        public static float flowPerPulse = 1f;
        public static bool digToDepthEnabled = true;
        // dig_fill_repair_in_one_place (FlowWorks 0.2.0): one Orders button uniting Dig (any depth), Fill, Restore and Repair
        // with a live cut-and-work preview; off restores the five separate legacy buttons.
        public static bool unifiedDigControlsEnabled = true;
        // The COLONIST dig cap. PIT_DEPTH_WIDEN_TWO_METRES_TO_EIGHT (owner R5, 2026-10-17): a setting from 2 to 20 m.
        // DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL (owner card 2026-10-21, "Colonists 2 m, machines deeper"): shipped 2 m.
        // In notches (0.5 m); shown in metres. Lowering it never shallows a square already dug. The field keeps its name:
        // bridge stagers set it by name.
        public static float maxDigDepth = 4f;   // = RM_DigDepthMath.DefaultMaxDigDepth (a literal: site_spec reads it)
        // DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL: machine labour (mechanoids, droids; RM_DigLabor) digs past the colonist cap,
        // to its own cap (shipped 20 m, the ceiling). Off: machines dig like colonists.
        public static bool machineDigEnabled = true;
        public static float maxMachineDigDepth = 40f;   // = RM_DigDepthMath.DefaultMachineDigDepth
        // DIG_COST_TUNE_DEEP_IS_A_MEGAPROJECT (V1 default, veto-able): each half-metre costs 3,200 x the notch being cut.
        // Off: flat past 2 m (every deeper notch costs the 2 m notch's 12,800).
        public static bool digCostRisesWithDepth = true;

        // ── UNPROVEN MECHANICS, ON BY DEFAULT (owner decision 2026-10-15) ─
        // These two came in with the 2026-09-16 LiquidTypes merge and had
        // never run in a live game (LIQUID_TYPES_SPIKES_1 of the ignition
        // prototype: "has never ticked inside a running game"). They shipped
        // OFF until the owner turned them ON for release (b5c8547e8b); the
        // settings screen still labels them unproven.
        //
        // Gated at the top of each MapComponentTick rather than by dropping
        // the component: a MapComponent is scribed per map, and removing one
        // that a save already carries is a save-compat problem. Off means it
        // ticks and returns; the component still exists, still loads, and
        // flipping the toggle needs no new game.
        //   9. liquidCorrosionEnabled  — LiquidCorrosionMapComponent
        //  10. liquidIgnitionEnabled   — LiquidIgnitionMapComponent
        public static bool liquidCorrosionEnabled = true;
        public static bool liquidIgnitionEnabled = true;
        // FLOWWORKS_BUILD_PROGRAM_1 Phase 6 — fire on the depth/fill engine (RM_LiquidFire). Ruling 7: burning is a RATE.
        // LIQUID_DEPTH_REWIRE_FIVE_IS_DEAD (unified depth spec §5.6, D3 defaulted, veto-able): ONE rate for every burning
        // square, canal or pond, 0.5 m a day; front speed and source reach are PROVISIONAL.
        public static bool canalFireEnabled = true;
        // RIMMANDRAKE_BUILD_FLOWWORKS_TOSS_FLAME_JOBDEF_STILL_UNKNOWN: the "toss a flame" order (RM_TossFlame.cs).
        public static bool tossFlameOrderEnabled = true;
        // LIQUID_HEAT_PUSH_1: hot/icy liquid warms or chills its room through vanilla heat (strength PROVISIONAL).
        public static bool liquidHeatPushEnabled = true;
        // FLOWWORKS_WATERBODY_DIAGNOSE_SOIL_THROW: fixes a vanilla water-body count bug when water changes type.
        public static bool waterBodyTypeFlipFixEnabled = true;
        public static float liquidHeatStrength = 1f;
        public static float burnDaysPerNotch = 1f;
        public static float fireFrontSpeedMultiplier = 1f;
        public static float sourceFireReach = 3f;
        public static bool explosionIgnitesLiquidEnabled = true;
        public static bool foamSmothersLiquidFireEnabled = true;
        public static bool rainDousesLiquidFireEnabled = true;
        // CHEMFUEL_MOAT_WIRE_MISSING_CHANNEL (owner by card, 2026-10-15): chemfuel burns as a moat of gasoline, astrofuel
        // detonates as one chained blast. Both on by default; dials PROVISIONAL (RM_FuelFireMath holds the numbers).
        public static bool chemfuelInfernoEnabled = true;
        public static float chemfuelIntensity = 1f;
        public static float chemfuelSpreadSpeed = 1f;
        public static float chemfuelBurnRate = 1f;
        // RIMMANDRAKE_PROVE_LIT_CHEMFUEL_BLAST_THROWS_WITH_KNOCKBACK (owner 2026-11-25: lit chemfuel is an explosion that
        // knocks back): the first light of a chemfuel or propane body goes off as one vanilla chemfuel flame blast, sized by
        // the fuel in it (RM_FuelFireMath.IgnitionBlastRadius). On by default.
        public static bool chemfuelIgnitionBlastEnabled = true;
        public static bool astrofuelDetonationEnabled = true;
        public static float astrofuelBlastScale = 1f;
        public static int SourceFireReach => Mathf.Clamp(Mathf.RoundToInt(sourceFireReach), 0, 30);

        // ══════════════════════════════════════════════════════════════════
        // PHASE 4 — STOCK, DISPLACEMENT, RECESSION, REFILL, SINKS.
        //
        // ⚠️ DELIBERATELY ITS OWN SECTION, top to bottom: fields, ExposeData
        // lines and the screen block below all sit together and touch nothing
        // above them. A second lane was adding unrelated toggles to this file
        // in the same window; keeping Phase 4 in one contiguous run is what
        // makes both changes land without either rewriting the other's lines.
        //
        // Defaults = the behaviour this phase ships, per the standing rule
        // (owner, 2026-09-12). ALL-OFF degrades exactly to the pre-Phase-4
        // engine: dry digging, the sort-and-overflow pulse, limitless sources,
        // nothing receding, nothing refilling, nothing draining off-map.
        //  11. fillInEnabled              — the fill-in designator exists at all
        //  12. fillInDisplacementEnabled  — displaced liquid is credited back
        //  13. sourceBudgetEnabled        — a pond holds what its floor holds; off = limitless all
        //  14. stickyLimitlessEnabled     — edge + size classification
        //  15. recessionEnabled           — a spent body gives up cells
        //  16. refillEnabled              — seepage, rain and season
        //  17. rainFillsExcavationsEnabled— ruling 25, roof grid consulted
        //  18. edgeSinksEnabled           — map-edge drainage
        public static bool fillInEnabled = true;
        public static bool fillInDisplacementEnabled = true;
        public static bool sourceBudgetEnabled = true;
        public static bool stickyLimitlessEnabled = true;
        // LAKE_GROUNDWATER_REFILL_BUILD_WETNESS_CUT: an inland body is limitless only past its biome's wetness cutoff.
        public static bool wetnessCutoffEnabled = true;
        public static bool recessionEnabled = true;
        // PROVISIONAL (auto-decided 2026-10-09, LIQUID_RECESSION_TOPOLOGY_1): a body with any stock keeps its last cell.
        public static bool recedeKeepsLastCell = true;
        // PROVISIONAL (auto-decided 2026-10-09, POND_RECESSION_STRANDS_CHANNEL_1): cells feeding a dug channel recede last.
        public static bool recedeSparesOutflow = true;
        public static bool refillEnabled = true;
        // POND_RETURN_LEG_BUILD_WATER_GOES_HOME (owner rulings 5/6, 2026-10-12): pumps and outflows refill natural ponds;
        // refill waits for pawns and buildings (items wash ashore); a dug dry bed square leaves its pond, filled back in it returns.
        public static bool pondReturnLegEnabled = true;
        public static bool refillWaitsForOccupants = true;
        public static bool dugBedLeavesPondEnabled = true;
        // POND_BED_BUILD_HOLLOW_KEEPS_ITS_SHAPE step 2 (owner rulings 2-4, look (b) by card 2026-10-13): a drained pond square is a
        // hollow at its bed depth (2 shallow, 4 deep), laid as cracked lakebed; a canal above a bed's floor runs back into the pond.
        public static bool pondBedHollowEnabled = true;
        /// <summary>LIQUID_LITRES_MIGRATE_DRUMS_ARE_DRUMS (owner by card 2026-10-16): the bottom-left cell readout shows the
        /// liquid standing in the square, metres deep and litres (RM_Patch_MouseoverDepth). Off: vanilla's line only.</summary>
        public static bool mouseoverDepthEnabled = true;
        // POND_ELEVATION_BUILD_LAKES_RUN_DEEP (owner by card 2026-10-15, "Build it today"; design §9): a lake's floor is its own
        // (LAKE_FLOORS_BUILD_MOUNTAINS_RUN_DEEP, R11: per lake and the map's roughness, capped at deepBedMaxDepth), it drains
        // off its shallow rim first and refills to its exact shape; an inland lake up to drainableLakeMaxCells squares is
        // drainable (4000 = the old ocean cap). Each applies to lakes the map finds from now on; a tracked pond keeps its bed.
        public static bool deepBedsEnabled = true;
        // POND_DEPTH_BUILD_SHALLOWS_BEFORE_MUD (design/RimMandrake/pond_depth_design_2026-10-16.md §9; owner by card 2026-10-16,
        // "Yes, ponds shallow out"; D2 his words "It should slosh around until it levels, pond or canal or otherwise."): a still
        // water pond keeps one flat surface and shallows all over (deep → chest-deep → shallow → thin → mud → lakebed); a pond
        // feeds a ditch only while its surface stands above the ditch's water, and a canal above a pond's surface runs back in.
        public static bool pondDepthEnabled = true;
        public static float pondMudDays = 2f;
        public static float pondStageWritesPerPulse = 400f;
        // LIQUID_DEPTH_REWIRE_FIVE_IS_DEAD (owner D2 2026-10-17): the deepest natural floor, in NOTCHES (0.5 m), shown in metres,
        // settable up to 250 = 125 m. LAKE_FLOORS_BUILD_MOUNTAINS_RUN_DEEP (R11): default 100 = 50 m, a bound only the mountain
        // and chasm bands reach; each lake's floor is drawn by RM_LakeFloorMath (per lake, per the map's roughness).
        public static float deepBedMaxDepth = 100f;
        // LAKE_FLOORS_BUILD_MOUNTAINS_RUN_DEEP (veto-able defaults): depth scale (x the band's range and cap), floor roughness (x
        // its grain, trenches and holes), the shore shelf (the outer ring's floor, metres; 0 = off, the default since owner 2026-10-18: drained means dry) and the
        // way out (the biggest step on a drained lake's guaranteed route to land, metres; 0 = off, chasms may strand).
        public static float lakeDepthScale = 1f;
        public static float lakeFloorRoughness = 1f;
        public static float lakeShoreShelfMetres = 0f;
        public static float lakeWayOutMetres = 1f;
        public static float drainableLakeMaxCells = 40000f;
        public static bool rainFillsExcavationsEnabled = true;
        public static bool edgeSinksEnabled = true;
        // EXCAVATION_LOAD_SANITY_REPAIR_1: clamp/repair the dig grids and compact the liquid list on map load.
        public static bool excavationLoadRepairEnabled = true;
        // PROVISIONAL (auto-decided 2026-10-09, EXCAVATION_LEGACY_MIGRATION_FLAG_1): unrecorded filled-in cells get neighbour terrain.
        public static bool legacyFillFallbackEnabled = true;
        // FLOOD_DRIVER_OWNERSHIP_CONTRACT_1: a legacy flood release on an excavated cell fills it through the engine.
        public static bool legacyFloodViaEngineEnabled = true;
        // FLOW_ORDER_EXTERNAL_INPUT_1 part 2: a network over the partition cap moves its seams each pulse.
        public static bool networkSeamsMoveEnabled = true;
        // The partition cap. 6000 is the shipped value; raising the default waits on one in-game timing.
        public static float maxNetworkCells = 6000f;
        public static float minLimitlessBodyCells = 50f;
        public static float refillRateMultiplier = 1f;
        // RIMMANDRAKE_SLOW_RAIN_FILL_PIT_BRIMS_IN_ONE_NIGHT: notches a pulse at rain rate 1. 0.01 is 5 cm an hour of steady heavy
        // rain at the 250-tick pulse (real heavy rain 10-50 mm/h, plus run-off from the ground round a pit), so a 4 m pit takes
        // about 80 rain-hours to brim; the old 0.1 brimmed one in a night (live 2026-11-11) and emptied every open pit prison.
        public static float rainFillPerPulse = 0.01f;
        // EXCAVATION_RAIN_TAME_ONE_TICK_DELUGE (owner 2026-10-27: "Sounds like we need a rain approximation of some kind."):
        // on, rain lands pocket by pocket inside the pulse's own walk (RM_FlowKernel.PocketRain: what an open square cannot
        // hold runs to its pocket, one overflow per pocket); off, the per-square rain pass, spread over the ticks before the pulse.
        public static bool rainPocketApproxEnabled = true;

        // ══════════════════════════════════════════════════════════════════
        // PHASE 5 — CAPTURE, LADDERS, AND THE ONE SHOOTING RULE.
        //
        // ⚠️ ITS OWN CONTIGUOUS SECTION, same discipline as Phase 4 above:
        // fields, ExposeData lines and the screen block are each kept whole and
        // touch nothing around them, so a concurrent lane editing this file
        // does not have to rewrite these lines to land its own.
        //
        // Defaults = what this phase ships. All four OFF degrades to the
        // pre-Phase-5 engine: nothing captures, nothing is stranded, and every
        // verb's line of fire is vanilla's again.
        //  19. superdeepCaptureEnabled     — ruling 26, fall-in (held by relative step height, PIT_RULES_REWIRE_RELATIVE_NOT_ABSOLUTE)
        //  20. superdeepCapturesOwnFaction — whether your own hole takes you too
        //  21. ladderRequiredToExitEnabled — the jailer mechanic
        //  22. superdeepShootingRuleEnabled— ruling 23, across a cliff edge only (P7, V5)
        //
        // 🔴 ONE DISCLOSED DEVIATION from "all-off = exactly as before". Before
        // this phase RM_Channel_Superdeep was <passability>Impassable</passability>,
        // a placeholder whose own def comment says "until fall-in capture and
        // ladders exist". They exist now, so it is passable, and passability is a
        // per-Def field that no runtime toggle can move. With capture off a
        // SUPERDEEP cell is therefore a very costly hole (pathCost 300) rather
        // than a wall. That is the placeholder retiring, not a mechanic hiding.
        public static bool superdeepCaptureEnabled = true;
        public static bool superdeepCapturesOwnFaction = false;
        // PIT_ALERT_BUILD_RED_MEANS_HELP (owner card Q12, 2026-10-18): the red alert for a colonist held in a pit who cannot
        // reach food or a bed.
        public static bool pitStuckAlertEnabled = true;
        public static bool pitRainFillAlertEnabled = true;
        public static bool ladderRequiredToExitEnabled = true;
        // LADDER_PRISON_DOOR_1 (owner Q1 2026-10-02): a ladder is a prison door. Off = any ladder lets anyone out.
        public static bool ladderPrisonDoorEnabled = true;
        // FLOWWORKS_LADDER_RAISE_LOWER_1 (owner 2026-10-06): the player raises and lowers each ladder. Off = no
        // gizmo and every ladder counts as lowered.
        public static bool ladderRaiseLowerEnabled = true;
        public static bool superdeepShootingRuleEnabled = true;
        // PIT_RULES_REWIRE_RELATIVE_NOT_ABSOLUTE (owner R7, V5): the shooting rule holds across a cliff of this many metres or
        // more (more than a person's height): a square between the two ends this much higher than the lower end blocks the shot.
        public static float shootingCliffMetres = 2f;
        // TRENCH_COVER_BUILD_SANDBAGS_MADE_OF_DIRT (owner 2026-10-18, canal_cover_design §9): a pawn standing in a dug hole is
        // covered by the wall facing the shooter, like a sandbag, more the deeper the hole. Strength scales the wall's block
        // (1.0: waist-deep a bit under sandbags, chest-deep a bit over); the cap limits trench plus sandbags together;
        // raiders skip cast squares in a pocket they could not climb out of. All off = no depth effect on cover.
        public static bool trenchCoverEnabled = true;
        public static float trenchCoverStrength = 1f;
        public static float trenchCoverCap = 0.9f;
        public static bool trenchAiAvoidsCages = true;
        // Owner 2026-10-06 (Q5/Q9): a damaging or fire blast breaks any pit cover it reaches.
        public static bool blastsBreakPitCovers = true;
        // SUPERDEEP_PRISON_ROOM_1 (LAW 2 exception [D]): an enclosed superdeep area is its own room;
        // capture down / convert down are done from the lip.
        public static bool superdeepRoomsEnabled = true;
        public static bool captureDownEnabled = true;
        /// <summary>Melee across a pit's edge only where the attacker's body could climb that step (RM_PitReach, 2026-11-23). The key is the
        /// saved one of the blanket rule it replaced.</summary>
        public static bool pitLipMeleeDeniedEnabled = true;
        public static bool wardenFromLipEnabled = true;
        // PIT_ROOM_TUNE_TALL_FOLK_DIG_DEEPER (owner card 2026-10-18): a pit room is a person-band pocket whose floor is at least
        // this deep for a person (3.0 m: reach overhead plus a small jump), scaled by body height per pawn. 0 = any depth.
        public static float pitRoomMinDepthMetres = 3f;
        // SUPERDEEP_HOLDER_RETIRE_1, owner Q4: the pit must be as wide as the creature.
        // Required width W = max(1, round(sqrt(BodySize x this))). 1 = the proposed bands.
        public static float pitWidthBodySizeMultiplier = 1f;
        // PIT_POCKET_GRID_BUILD_SLOPES_NEVER_TRAP (owner 2026-10-12: "it should be relative height ... so that gradual slopes never
        // trap anyone"): a pit holds a creature when no chain of steps it can climb reaches the surface. Off = the old absolute
        // rule (any D=4 cell holds). The multiplier scales creature height for the climb bands (PROVISIONAL, design §8.2).
        public static bool pitRelativeClimbEnabled = true;
        public static float pitClimbAbilityMultiplier = 1f;
        // PIT_CLIFF_MASK_BUILD_ASTAR_LEARNS_WALLS (design §8.2, PROVISIONAL): a step of exactly K >= 2 costs this many normal climbs.
        public static float pitSlowClimbFactor = 2f;
        // PIT_RAMP_BUILD_STAIRS_BEAT_LADDERS (design §8.4, owner 2026-10-12 Q3): a 1-square ramp spans up to 3 levels at walking speed;
        // a ladder spans any depth, this many normal climbs per level (PROVISIONAL).
        public static bool pitRampsEnabled = true;
        public static int pitRampMaxSpan = 3;
        public static float pitLadderSlowness = 2f;
        // PIT_ACCESS_BUILD_LADDERS_CLIMBING_JUMPS (owner 2026-10-18): a carriable ladder set into a pit "if not too deep" (this many
        // levels, PROVISIONAL 6 = 3 m), climbing gear that scales any pit wall (each level this many normal climbs), jumps and
        // skips that land in a pit without a fall, and the rescue rule (owner by card: "if nobody can, a ladder job is queued first").
        public static bool portableLadderEnabled = true;
        public static int portableLadderMaxLevels = 6;
        public static bool climbingGearEnabled = true;
        public static float climbingGearSlowness = 3f;
        public static bool pitJumpLandsSafe = true;
        public static bool pitTeleportLandsSafe = true;
        public static bool pitFreeTravelEnabled = true;   // FLOWWORKS_PIT_TRAVEL_BUILD_FLY_JUMP_FLOAT
        public static bool reachSeesWallsAndCliffs = true;   // REACH_MAP_BUILD_WALLS_AND_DEPTH_AGREE (RM_WallReach)
        public static bool pitRescueLadderEnabled = true;
        public static bool buildInDugWaterEnabled = true;   // DEEP_WATER_BUILD_REFUSED_BY_LIGHT_AFFORDANCE (RM_Patch_FlowDoorOnWetCanal)
        public static bool pitFloorCarriesGroundEnabled = true;   // RIMMANDRAKE_ALLOW_MEDIUM_FURNITURE_ON_PIT_FLOOR (RM_PitFloorGround)
        // PIT_LEGACY_CODE_RETIRE_1: the four survivors of the retired PitsMod screen
        // (same field names and defaults, so nothing that reads them changes meaning).
        // The cover's mass trigger (PIT_COVER_FALL_REWIRE_1) and the fall on any descent
        // into a D=4 cell. Struggle/escape and pit-cell exposure died with their mechanics.
        public static bool trapTriggerEnabled = true;
        public static float trapSensitivityMultiplier = 1f;
        public static bool fallDamageEnabled = true;
        public static float fallDamageMultiplier = 1f;
        // PIT_RULES_REWIRE_RELATIVE_NOT_ABSOLUTE (owner R7, V3): falls by metres fallen; today's damage up to 2 m, then this much
        // more of the 2 m fall per metre, never more than the cap (= RM_RelativeRulesMath.DefaultFall*, literals for the registry).
        public static float fallDamagePerMetrePast2 = 0.5f;
        public static float fallDamageCap = 4f;
        // FALL_DAMAGE_BUILD_DEEP_DROPS_KILL (owner V3 card 2026-10-18, "deep falls CAN kill"; PROVISIONAL numbers): a fall past
        // fallDeathFromMetres may kill outright, certain at fallDeathCertainMetres (= RM_RelativeRulesMath.DefaultFallDeath*).
        public static bool fallDeathEnabled = true;
        public static float fallDeathFromMetres = 6f;
        public static float fallDeathCertainMetres = 25f;
        // PIT_TEMPERATURE_SOFTENING_1 (redesigned 2026-10-11): exposure on/off, comfort narrowing (owner Q1: 8 C), temperature
        // coupling (kept until a live check), resistance loss rate (owner Q2: only while the elements hurt).
        public static bool pitExposureEnabled = true;
        public static float pitExposureNarrowing = 8f;   // = RM_PitExposureMath.DefaultNarrowing (a literal: the northstar settings registry parses it)
        // PIT_FILL_EFFECTS_1 (PROVISIONAL rates): drowning when the water covers the head (any depth of hole, V2 below), poison
        // fluid toxin keyed to fill.
        public static bool pitDrowningEnabled = true;
        public static float pitDrowningRateMultiplier = 1f;
        // PIT_RULES_REWIRE_RELATIVE_NOT_ABSOLUTE (owner R7, V2): drowning when the water covers the head: over this fraction of the
        // creature's height standing, over the lying fraction lying down (= RM_RelativeRulesMath.Default*Fraction).
        public static float pitDrowningHeadFraction = 0.9f;
        public static float pitDrowningLyingFraction = 0.2f;
        public static bool poisonFillEnabled = true;
        // SLIME_CROSSING_BUILD_SLIPPERY_SLOPE (PROVISIONAL): walking in slippery liquid (slime) slips, stuns and, on the climb
        // out, slides back (RM_SlimeSlip / RM_SlimeMath; defaults = RM_SlimeMath.Default*, literals for the settings registry).
        public static bool slimeSlipEnabled = true;
        public static float slimeSlipChanceMultiplier = 1f;
        public static float slimeSlipStunSeconds = 2f;
        public static float slimeClimbOutSlipFactor = 2f;
        // bar inv_liquid_coating (RM_LiquidCoating): leaving oil, tar, blood or slime coats a pawn; water washes it; it fades.
        public static bool liquidCoatEnabled = true;
        public static float liquidCoatFadeDays = 3f;
        public static float pitTemperatureCoupling = 3f;
        public static float pitResistanceLossMultiplier = 1f;
        // CANAL_BOTTOM_SPIKES_1: RM_Spikes at the foot of a sheer drop (spikeMinDropMetres below, any depth) stab whoever drops in (3 Sharp hits, 40 x BodySize total, PROPOSED).
        public static bool spikesEnabled = true;
        public static float spikeDamageMultiplier = 1f;
        // PIT_RULES_REWIRE_RELATIVE_NOT_ABSOLUTE (owner R7, V4): spikes go on any square with a sheer drop of this many metres or
        // more to a neighbour, at any depth.
        public static float spikeMinDropMetres = 2f;
        // FALL_GUARDRAILS_BUILD_REAL_OBJECT (owner 2026-10-18): a guardrail (RM_PitGuardrail) or any fence on a lip stops falls
        // over its edges (RM_FallRails). Off: no cell is a rail, the old behaviour.
        public static bool pitGuardrailEnabled = true;
        // PIT_DEPTH_DRAW_OFFSET_1 (owner 2026-11-13 9:50 PM: 0.05 cells/level, 0.4 square at 4 m, fixed click-walk in pits; was 0.3): pawns drawn lower on dug cells.
        public static bool pitDepthDrawOffsetEnabled = true;
        public static float pitSinkPerLevel = 0.05f;
        // EXCAVATION_WALL_ART_1: wall faces drawn by SectionLayer_RMExcavationWalls (procedural until art lands).
        public static bool excavationWallFacesEnabled = true;
        // FLOWWORKS_VISUAL_PRINCIPLES_1 (owner principles 1-5, 2026-10-05). Each OFF falls back to the flat look.
        public static bool excavationWallMaterialEnabled = true;   // faces in the ground's own dirt/stone, lit like vanilla walls
        public static bool pitLipOcclusionEnabled = true;          // the near lip hides a sunk pawn's lower body
        public static bool pitSinkClampEnabled = true;             // ON (owner by card 2026-10-15; was off 2026-10-07): hold the sink so the drawn centre stays north of the near lip; on a south-row pit cell this caps every pawn at 0.5
        public static float pitLipOcclusion = 0.85f;               // how much it hides (1 = fully)
        public static bool pitLipOccupantCutEnabled = true;        // FLOWWORKS_PIT_OCCUPANT_LIP_CUT_1: a window through the near bank so the occupant stays visible
        public static float pitLipOccupantCutWidth = 1f;           // PROVISIONAL: window width in cells (1 = the occupied cell)
        public static bool liquidSurfaceMotionEnabled = true;      // ripples / gloss / sheen on filled cuts
        public static bool liquidWakesEnabled = true;              // V wakes behind anything wading
        public static bool liquidLooksEnabled = true;              // per-liquid engine surface look (off: plain XML look)
        // FLOWWORKS_REVIEW_LOOKS_ROUND_1 (owner review, 2026-10-06). Each OFF degrades to the previous look/behaviour.
        public static bool liquidBubblesEnabled = true;            // acid, slime and boiling liquid bubble (item 7)
        public static float liquidBubbleDensity = 1f;              // x every liquid's own bubble rate
        public static bool liquidSeeThroughEnabled = true;         // a cut's floor/walls show through clear liquid (item 10)
        public static bool pitSubmergeCutEnabled = true;           // liquid in a cut covers what stands in it (RM_UnderLiquid)
        // RIMMANDRAKE_TUNE_WATER_CLARITY_DARKER_AND_HALF_AS_OPAQUE / RIMMANDRAKE_FIX_BIG_PIT_SCENE_BUILDINGS_STAY_DRY: the law's
        // experience numbers (RM_UnderLiquid reads them through PushUnderLiquid)
        public static float underLiquidDeepOpacity = RM_UnderLiquid.DefaultDeepOpacity;  // most a clear liquid ever hides
        public static float underLiquidShallowOpacity = RM_UnderLiquid.DefaultShallowOpacity; // least it hides once it covers a thing
        public static float underLiquidFullMetres = RM_UnderLiquid.DefaultFullMetres;    // depth fresh water reaches it at
        public static float underLiquidDarken = RM_UnderLiquid.DefaultDarken;            // how dark a clear liquid's body colour is
        public static float pitThingShadowAlpha = RM_UnderLiquid.DefaultThingShadowAlpha; // a thing's floor shadow in a pit
        // RIMMANDRAKE_RESEARCH_FLOWWORKS_WATER_LOOK_FIRM_ALREADY_PICKED (judge-picked BLEND): wet ground and ripple light
        public static bool pitWaterWetGroundEnabled = true;        // ground under water darker, a wet band above the line, a waterline
        // RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND (owner 2026-12-12): only water-based liquids dampen the ground
        // (RM_GroundSoak); off, every liquid does and the inspect line is hidden. A change by any route redraws the maps
        // (RM_GroundSoak.RedrawOnRuleChange)
        public static bool waterBasedDampOnlyEnabled = true;
        public static bool pitWaterRippleLightEnabled = true;      // drifting ripple light on clear water in a cut
        public static float pitWaterRippleLight = RM_UnderLiquid.DefaultRipplePeak; // its strength at the surface
        public static bool pitEdgeStraddleRefusedEnabled = true;   // RIMMANDRAKE_PROVE_UNDER_LIQUID_LAW_LIVE: furniture never hangs over a pit edge (RM_PitEdgePlacement)
        public static bool pitWalkNormalEnabled = true;            // walking along a pit floor is normal; only climbing is slow (item 9)
        // Liquids that may fill a cut (item 4): a FluidDef named here is refused by every fill (pump, drill, debug,
        // review map). Default empty = every liquid on. Labels come from the FluidDefs, so a new liquid appears itself.
        public static System.Collections.Generic.List<string> disabledFluids = new System.Collections.Generic.List<string>();

        public static bool FluidAllowed(FluidDef f)
        {
            return f == null || disabledFluids == null || !disabledFluids.Contains(f.defName);
        }
        /// <summary>Test/script hook (jawa/static_call): switch one liquid on or off exactly as the settings checkbox does.
        /// Returns the new allowed state. Added 2026-10-09 for FLUID_DISABLE_ALL_INPUTS_1's live check: the bridge's settings
        /// tools cannot write a static List.</summary>
        public static bool SetFluidAllowed(string defName, bool on)
        {
            if (disabledFluids == null) disabledFluids = new System.Collections.Generic.List<string>();
            if (on) disabledFluids.Remove(defName); else if (!disabledFluids.Contains(defName)) disabledFluids.Add(defName);
            return !disabledFluids.Contains(defName);
        }
        public static bool pitScorchEnabled = true;                // a cut that burned dry reads scorched
        public static float pitScorchFadeDays = 20f;               // PROVISIONAL; 0 = never fades
        public static bool pitOutlineEnabled = true;               // closed dark outline, strong near (south) lining
        // RIMMANDRAKE_REDRAW_STEPPED_PIT_INNER_CLIFF_STOPS_SHORT_OF_THE_RIM: the stepped-pit rule (relief, depth shading, sun shadows)
        public static bool pitSteppedReliefEnabled = true;
        public static bool pitHidesShadowEnabled = true;           // no ground shadow under a pawn sunk in a cut
        // FLOWWORKS_DOOR_FAMILY_1: the sluice and security grate (two stuffable doors; a shut sluice seals, the grate passes liquid).
        public static bool flowDoorsSealedFromPitEnabled = true;
        // FLOWWORKS_BUILD_PROGRAM_1 Phase 3/7 VISCOSITY (PROVISIONAL stride = ticksPerTile / 60): a viscous fluid's level
        // moves only every Nth pulse (tar 6, slime 8, oil 3), so its fill front lags water's.
        public static bool viscosityEnabled = true;
        // thickCreepEnabled, waterFrontCreepEnabled, levelBySurfaceEnabled, levelSetEnabled and pumpFedSpreadEnabled are gone
        // (RIMMANDRAKE_DECIDE_FIVE_WATER_SWITCHES_THAT_FEED_NOTHING, owner card 2026-11-14 "Remove them now"): they fed only the
        // whole-notch kernel; the exact-level solve always levels by surface to one flat body, fronts and pumps included.
        // levelExactEnabled is gone (RIMMANDRAKE_DELETE_FILL_N_ONE_WATER_NUMBER_SEVEN_FIXES, owner card 2026-11-13 "Delete it"):
        // water is always exact decilitres, one surface per connected body (RM_FlowKernel.ResolveExact, RM_LevelSolve).

        // ══════════════════════════════════════════════════════════════════
        // LIQUID_BOTTLE_LOOP_1 — FILL / USE / DIRTY / WASH.
        //
        // ⚠️ ITS OWN CONTIGUOUS SECTION, same discipline as Phases 4/5 above.
        //
        // Both default ON -- that is the shipped campaign behaviour (design
        // "Dirty-bottle stage is a Mod Settings toggle; default ON in the
        // campaign"). Off degrades gracefully at two different joints:
        //  23. bottleLoopEnabled       — the whole fill/wash WorkGiver pair.
        //      Off: RM_BottleEmpty/RM_BottleDirty just sit there like any
        //      other item; a colonist can still hand-carry and drink a
        //      filled bottle, only the automatic fill/wash labour stops.
        //  24. bottleDirtyStageEnabled — whether "use" leaves a dirty bottle
        //      to wash at all. Off: drinking a filled bottle returns a clean
        //      empty bottle directly and RM_BottleDirty is never minted —
        //      any dirty bottle a save already holds from before the switch
        //      is still washable, since WorkGiver_WashBottle does not gate
        //      on this toggle.
        public static bool bottleLoopEnabled = true;
        public static bool bottleDirtyStageEnabled = true;
        // LIQUID_BOTTLE_LOOP_1 revert timer: bottled boiling/icy water returns to fresh (row data).
        public static bool bottleRevertEnabled = true;

        // ══════════════════════════════════════════════════════════════════
        // LIQUID_BOTTLE_LOOP_1 — THE TANK (fill/empty at Building_LiquidTank).
        //
        // ⚠️ ITS OWN CONTIGUOUS SECTION, same discipline as the blocks above.
        //
        //  25. tankLoopEnabled        — the pour-in/draw-out WorkGiver pair.
        //      Off: a built tank still holds whatever it already has (no
        //      save-compat loss), a colonist can still hand-carry a
        //      container to it and use the gizmo-free interaction is simply
        //      absent -- only the automatic fetch labour stops, same as
        //      bottleLoopEnabled above.
        //  26. tankCapacityMultiplier — scales every tank's footprint size (one square = one deep notch,
        //      RM_Volume.UnitsPerSquare; tall tanks twice). 1x is the shipped size; this is the
        //      "tuning where a number is the experience" dial for it.
        public static bool tankLoopEnabled = true;
        public static float tankCapacityMultiplier = 1f;
        // FLOWWORKS_BUILD_PROGRAM_1 Phase 8: the universal pump (first slice, no hoses).
        public static bool liquidPumpEnabled = true;
        // bigger_pump_serves_more (0.2.0): a pump's rate is shared among its ends, a due sprinkler first, and it lifts only
        // from a pool within its lift (RM_PumpRate). Off: 0.1.0 (each level a notch, any depth, no hold for sprinklers).
        public static bool pumpRateEnabled = true;

        // ══════════════════════════════════════════════════════════════════
        // MANY_WATERS_DRILL_BUILDINGS_1 — THE DRILL/TAP FAMILY.
        //
        // ⚠️ ITS OWN CONTIGUOUS SECTION, same discipline as the blocks above.
        //
        //  27. liquidDrillingEnabled    — master switch for the whole route.
        //      Off: a built drill or tap sits there consuming nothing and
        //      producing nothing (RM_MapComponent_SubsurfaceLiquid still
        //      SURVEYS every map regardless — that fact does not depend on a
        //      slider — only spending the reserve does). Default ON: this is
        //      the shipped fourth acquisition route, not a hidden prototype.
        //  28. drillYieldChanceMultiplier — scales every biome's own
        //      chanceMapHasYield. 1x is what the biome extension authored;
        //      raise it to make "the right maps" common, lower it to make a
        //      drillable map a real find.
        //  29. drillUnitsPerCycle       — fill-units a drill may pull from
        //      the reserve per TickRare (250 ticks) once its outlet has
        //      room. The RM_LiquidDrillExtension.unitsPerCycleMultiplier on
        //      each ThingDef (drill vs. tap) scales this same number rather
        //      than duplicating it.
        public static bool liquidDrillingEnabled = true;
        public static float drillYieldChanceMultiplier = 1f;
        public static float drillUnitsPerCycle = 1f;

        // ══════════════════════════════════════════════════════════════════
        // WORLDMAP_LIQUID_TAGS_1 — TYPED WORLDMAP BODIES.
        //
        // ⚠️ ITS OWN CONTIGUOUS SECTION, same discipline as the blocks above.
        //
        //  30. typedLiquidShoresEnabled — the landing repaint. On (shipped):
        //      a colony landing on a tile belonging to a TYPED body of water
        //      finds that body's own liquid underfoot instead of generic
        //      water. Off: every map generates exactly as vanilla would,
        //      which is ALREADY what an untyped tile does — so this switch
        //      changes nothing at all on an untyped tile and is
        //      "worldgen-affecting" only in the sense that it decides what a
        //      NEWLY generated map looks like. An already-generated map keeps
        //      whatever terrain it has either way; nothing repaints
        //      retroactively and nothing un-repaints.
        public static bool typedLiquidShoresEnabled = true;

        // ══════════════════════════════════════════════════════════════════
        // CRACKEDLANDS_MECHANICS_BUILD_1 §1 — THE SWALE. Own contiguous section.
        //  31. swaleEnabled — a water-fed swale walks the ground around it up
        //      the fertility ladder (Source/Swale/RM_Swale.cs). Off: a built
        //      swale is an inert liner; terrain it already improved stays.
        //  swaleRateMultiplier — PROVISIONAL tuning on the one-rung-per-fed-day pace.
        // FLOWWORKS_QUARRY_DIGGING_1: canal-dig finds (all numbers PROVISIONAL).
        public static bool digFindsEnabled = true;
        public static bool digFindsLocalOnly = true;
        public static float digFindChanceMultiplier = 1f;
        public static float digFindBudgetPercent = 5f;
        public static bool digFindLetterEnabled = true;
        // DIG_ROCK_TUNE_STONE_FIGHTS_BACK (owner 2026-10-16): digging through rock ground. PROVISIONAL numbers.
        public static bool digRockGroundEnabled = true;
        public static float digRockWorkMultiplier = 4f;
        public static bool digRockChunksEnabled = true;
        public static float digRockChunkMultiplier = 1f;
        public static float digSoilChunkPercent = 0.5f;
        // PIT_DEEPSTONE_BUILD_DIGGING_FINALLY_PAYS (owner card 2026-10-19): superdeep cuts break through to a deeper stone.
        public static bool digDeepStoneEnabled = true;
        // DIG_SPOIL_BUILD_GRAVEL_PAYS_ITS_WAY + PIT_DIG_FIX_SAND_SLIDES_BACK_IN (owner 2026-10-25): gravel spoil, fill costs, sand refused.
        public static bool sandMudSlidesBackEnabled = true;
        public static bool digSpoilEnabled = true;
        public static bool fillCostsSpoilEnabled = true;
        public static bool mineGravelEnabled = true;
        public static bool gravelRecipesEnabled = true;
        // ICE_DIG_BUILD_CRUSHED_ICE_MELTS_DOWN + DIG_FILL_TUNE_HOURS_OF_SHOVEL_WORK (owner cards 2026-10-25).
        public static bool iceDigEnabled = true;
        public static float digLabourMultiplier = RM_DigDepthMath.DefaultLabourMultiplier;
        // ICE_MELT_TAME_STACK_FLOOD (owner: "it lowers the temperature of the room substantially"): heat per second one
        // melting crushed ice takes out of its room (a vanilla cooler is 21).
        public static float iceMeltCoolingPerSecond = RM_GroundClassMath.DefaultMeltCoolingPerSecond;
        // SHOVELS_BUILD_NO_DIGGING_BARE_HANDED (owner 2026-10-25: "You can't dig without them. Hands don't work").
        public static bool shovelRequired = true;
        public static bool swaleEnabled = true;
        public static float swaleRateMultiplier = 1f;

        public static float SwaleRateMultiplier => Mathf.Clamp(swaleRateMultiplier, 0.1f, 10f);

        public static float DrillUnitsPerCycle => Mathf.Max(0.05f, drillUnitsPerCycle);

        public static int MinLimitlessBodyCells => Mathf.Max(1, Mathf.RoundToInt(minLimitlessBodyCells));

        /// <summary>POND_DEPTH: ticks an exposed pond square stays mud before it cracks to lakebed.</summary>
        public static int PondMudTicks => Mathf.RoundToInt(Mathf.Clamp(pondMudDays, 0f, 30f) * 60000f);
        /// <summary>POND_DEPTH: terrain restages per pulse (the §8 cost guard), at least one.</summary>
        public static int PondStageWritesPerPulse => Mathf.Clamp(Mathf.RoundToInt(pondStageWritesPerPulse), 1, 5000);
        /// <summary>The colonist dig cap in notches (4..40; default 4 = 2 m; DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL).</summary>
        public static int MaxDigDepth => RM_DigDepthMath.ClampCap(maxDigDepth);
        /// <summary>The machine dig cap in notches as set (4..40; default 40 = 20 m). Its EFFECTIVE value is never below the
        /// colonist cap: <see cref="MachineDigDepth"/>.</summary>
        public static int MaxMachineDigDepth => RM_DigDepthMath.ClampCap(maxMachineDigDepth);
        /// <summary>How deep machine labour digs now (the colonist cap when machine digging is off).</summary>
        public static int MachineDigDepth => RM_DigDepthMath.CapFor(true, MaxDigDepth, machineDigEnabled, MaxMachineDigDepth);
        public static int DeepBedMaxDepth => Mathf.Clamp(Mathf.RoundToInt(deepBedMaxDepth), RM_Volume.LevelsPerSquare, RM_BedMath.MaxBedCeiling);
        public static int LakeShoreShelfNotches => Mathf.Clamp(Mathf.RoundToInt(lakeShoreShelfMetres * 2f), 0, 4);
        public static int LakeWayOutNotches => Mathf.Clamp(Mathf.RoundToInt(lakeWayOutMetres * 2f), 0, 8);
        public static int DrainableLakeMaxCells => Mathf.Clamp(Mathf.RoundToInt(drainableLakeMaxCells / 1000f) * 1000, RM_BedMath.OceanWalkCells, 62500);

        public static int PulseIntervalTicks => Mathf.Max(RM_FireMath.MinFlowPulseTicks, Mathf.RoundToInt(pulseIntervalTicks));

        public static int FlowPerPulse => Mathf.Clamp(Mathf.RoundToInt(flowPerPulse), 1, 4);
        public static int MaxNetworkCells => Mathf.Clamp(Mathf.RoundToInt(maxNetworkCells / 500f) * 500, 1000, 50000);

        public override void ExposeData()
        {
            // HARMONY_PATCH_RESILIENCE_1: a feature switched off by a failed patch is saved with the player's own value.
            RimMandrake.Shared.PatchApplier.BeforeExpose();
            base.ExposeData();
            Scribe_Values.Look(ref depthEngineEnabled, "depthEngineEnabled", true);
            Scribe_Values.Look(ref pulseIntervalTicks, "pulseIntervalTicks", 250f);
            Scribe_Values.Look(ref flowPerPulse, "flowPerPulse", 1f);
            Scribe_Values.Look(ref digToDepthEnabled, "digToDepthEnabled", true);
            Scribe_Values.Look(ref unifiedDigControlsEnabled, "unifiedDigControlsEnabled", true);
            Scribe_Values.Look(ref maxDigDepth, "maxDigDepth", 4f);
            Scribe_Values.Look(ref machineDigEnabled, "machineDigEnabled", true);
            Scribe_Values.Look(ref maxMachineDigDepth, "maxMachineDigDepth", 40f);
            Scribe_Values.Look(ref digCostRisesWithDepth, "digCostRisesWithDepth", true);
            Scribe_Values.Look(ref liquidCorrosionEnabled, "liquidCorrosionEnabled", true);
            Scribe_Values.Look(ref liquidIgnitionEnabled, "liquidIgnitionEnabled", true);
            Scribe_Values.Look(ref canalFireEnabled, "canalFireEnabled", true);
            Scribe_Values.Look(ref tossFlameOrderEnabled, "tossFlameOrderEnabled", true);
            Scribe_Values.Look(ref liquidHeatPushEnabled, "liquidHeatPushEnabled", true);
            Scribe_Values.Look(ref waterBodyTypeFlipFixEnabled, "waterBodyTypeFlipFixEnabled", true);
            Scribe_Values.Look(ref liquidHeatStrength, "liquidHeatStrength", 1f);
            // LIQUID_DEPTH_REWIRE_FIVE_IS_DEAD: one burn rate. A settings file from before it has no "burnDaysPerNotch": the old
            // canal rate (the owner's ruling-7 day) is read once under its old name; the 5-day pond rate is dropped (D3).
            // settings-audit: sentinel burnDaysPerNotch (-1 = key absent in an old file; the loader below migrates it)
            Scribe_Values.Look(ref burnDaysPerNotch, "burnDaysPerNotch", -1f);
            if (Scribe.mode == LoadSaveMode.LoadingVars && burnDaysPerNotch < 0f)
            {
                burnDaysPerNotch = Scribe.loader.curXmlParent?["canalBurnDaysPerLevel"] is System.Xml.XmlNode oldCanal
                    && float.TryParse(oldCanal.InnerText, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float days)
                    ? days : 1f;
            }
            Scribe_Values.Look(ref fireFrontSpeedMultiplier, "fireFrontSpeedMultiplier", 1f);
            Scribe_Values.Look(ref sourceFireReach, "sourceFireReach", 3f);
            Scribe_Values.Look(ref explosionIgnitesLiquidEnabled, "explosionIgnitesLiquidEnabled", true);
            Scribe_Values.Look(ref foamSmothersLiquidFireEnabled, "foamSmothersLiquidFireEnabled", true);
            Scribe_Values.Look(ref rainDousesLiquidFireEnabled, "rainDousesLiquidFireEnabled", true);
            Scribe_Values.Look(ref chemfuelInfernoEnabled, "chemfuelInfernoEnabled", true);
            Scribe_Values.Look(ref chemfuelIgnitionBlastEnabled, "chemfuelIgnitionBlastEnabled", true);
            Scribe_Values.Look(ref chemfuelIntensity, "chemfuelIntensity", 1f);
            Scribe_Values.Look(ref chemfuelSpreadSpeed, "chemfuelSpreadSpeed", 1f);
            Scribe_Values.Look(ref chemfuelBurnRate, "chemfuelBurnRate", 1f);
            Scribe_Values.Look(ref astrofuelDetonationEnabled, "astrofuelDetonationEnabled", true);
            Scribe_Values.Look(ref astrofuelBlastScale, "astrofuelBlastScale", 1f);
            // ── Phase 4 (see the block above; kept contiguous on purpose) ──
            Scribe_Values.Look(ref fillInEnabled, "fillInEnabled", true);
            Scribe_Values.Look(ref fillInDisplacementEnabled, "fillInDisplacementEnabled", true);
            Scribe_Values.Look(ref sourceBudgetEnabled, "sourceBudgetEnabled", true);
            Scribe_Values.Look(ref stickyLimitlessEnabled, "stickyLimitlessEnabled", true);
            Scribe_Values.Look(ref wetnessCutoffEnabled, "wetnessCutoffEnabled", true);
            Scribe_Values.Look(ref recessionEnabled, "recessionEnabled", true);
            Scribe_Values.Look(ref recedeKeepsLastCell, "recedeKeepsLastCell", true);
            Scribe_Values.Look(ref recedeSparesOutflow, "recedeSparesOutflow", true);
            Scribe_Values.Look(ref refillEnabled, "refillEnabled", true);
            Scribe_Values.Look(ref pondReturnLegEnabled, "pondReturnLegEnabled", true);
            Scribe_Values.Look(ref refillWaitsForOccupants, "refillWaitsForOccupants", true);
            Scribe_Values.Look(ref dugBedLeavesPondEnabled, "dugBedLeavesPondEnabled", true);
            Scribe_Values.Look(ref pondBedHollowEnabled, "pondBedHollowEnabled", true);
            Scribe_Values.Look(ref mouseoverDepthEnabled, "mouseoverDepthEnabled", true);
            Scribe_Values.Look(ref deepBedsEnabled, "deepBedsEnabled", true);
            Scribe_Values.Look(ref pondDepthEnabled, "pondDepthEnabled", true);
            Scribe_Values.Look(ref pondMudDays, "pondMudDays", 2f);
            Scribe_Values.Look(ref pondStageWritesPerPulse, "pondStageWritesPerPulse", 400f);
            Scribe_Values.Look(ref deepBedMaxDepth, "deepBedMaxDepth", 100f);
            Scribe_Values.Look(ref lakeDepthScale, "lakeDepthScale", 1f);
            Scribe_Values.Look(ref lakeFloorRoughness, "lakeFloorRoughness", 1f);
            Scribe_Values.Look(ref lakeShoreShelfMetres, "lakeShoreShelfMetres", 0f);
            Scribe_Values.Look(ref lakeWayOutMetres, "lakeWayOutMetres", 1f);
            Scribe_Values.Look(ref drainableLakeMaxCells, "drainableLakeMaxCells", 40000f);
            Scribe_Values.Look(ref rainFillsExcavationsEnabled, "rainFillsExcavationsEnabled", true);
            Scribe_Values.Look(ref edgeSinksEnabled, "edgeSinksEnabled", true);
            Scribe_Values.Look(ref excavationLoadRepairEnabled, "excavationLoadRepairEnabled", true);
            Scribe_Values.Look(ref legacyFillFallbackEnabled, "legacyFillFallbackEnabled", true);
            Scribe_Values.Look(ref legacyFloodViaEngineEnabled, "legacyFloodViaEngineEnabled", true);
            Scribe_Values.Look(ref networkSeamsMoveEnabled, "networkSeamsMoveEnabled", true);
            Scribe_Values.Look(ref maxNetworkCells, "maxNetworkCells", 6000f);
            Scribe_Values.Look(ref minLimitlessBodyCells, "minLimitlessBodyCells", 50f);
            Scribe_Values.Look(ref refillRateMultiplier, "refillRateMultiplier", 1f);
            Scribe_Values.Look(ref rainFillPerPulse, "rainFillPerPulse", 0.01f);
            Scribe_Values.Look(ref rainPocketApproxEnabled, "rainPocketApproxEnabled", true);
            // ── Phase 5 (see the block above; kept contiguous on purpose) ──
            Scribe_Values.Look(ref superdeepCaptureEnabled, "superdeepCaptureEnabled", true);
            Scribe_Values.Look(ref blastsBreakPitCovers, "blastsBreakPitCovers", true);
            Scribe_Values.Look(ref superdeepCapturesOwnFaction, "superdeepCapturesOwnFaction", false);
            Scribe_Values.Look(ref pitStuckAlertEnabled, "pitStuckAlertEnabled", true);
            Scribe_Values.Look(ref pitRainFillAlertEnabled, "pitRainFillAlertEnabled", true);
            Scribe_Values.Look(ref ladderRequiredToExitEnabled, "ladderRequiredToExitEnabled", true);
            Scribe_Values.Look(ref ladderPrisonDoorEnabled, "ladderPrisonDoorEnabled", true);
            Scribe_Values.Look(ref ladderRaiseLowerEnabled, "ladderRaiseLowerEnabled", true);
            Scribe_Values.Look(ref superdeepShootingRuleEnabled, "superdeepShootingRuleEnabled", true);
            Scribe_Values.Look(ref shootingCliffMetres, "shootingCliffMetres", 2f);
            Scribe_Values.Look(ref trenchCoverEnabled, "trenchCoverEnabled", true);
            Scribe_Values.Look(ref trenchCoverStrength, "trenchCoverStrength", 1f);
            Scribe_Values.Look(ref trenchCoverCap, "trenchCoverCap", 0.9f);
            Scribe_Values.Look(ref trenchAiAvoidsCages, "trenchAiAvoidsCages", true);
            Scribe_Values.Look(ref superdeepRoomsEnabled, "superdeepRoomsEnabled", true);
            Scribe_Values.Look(ref pitRoomMinDepthMetres, "pitRoomMinDepthMetres", 3f);
            Scribe_Values.Look(ref captureDownEnabled, "captureDownEnabled", true);
            Scribe_Values.Look(ref pitLipMeleeDeniedEnabled, "pitLipMeleeDeniedEnabled", true);
            Scribe_Values.Look(ref wardenFromLipEnabled, "wardenFromLipEnabled", true);
            Scribe_Values.Look(ref pitWidthBodySizeMultiplier, "pitWidthBodySizeMultiplier", 1f);
            Scribe_Values.Look(ref pitRelativeClimbEnabled, "pitRelativeClimbEnabled", true);
            Scribe_Values.Look(ref pitClimbAbilityMultiplier, "pitClimbAbilityMultiplier", 1f);
            Scribe_Values.Look(ref pitSlowClimbFactor, "pitSlowClimbFactor", 2f);
            Scribe_Values.Look(ref pitRampsEnabled, "pitRampsEnabled", true);
            Scribe_Values.Look(ref pitRampMaxSpan, "pitRampMaxSpan", 3);
            Scribe_Values.Look(ref pitLadderSlowness, "pitLadderSlowness", 2f);
            Scribe_Values.Look(ref portableLadderEnabled, "portableLadderEnabled", true);
            Scribe_Values.Look(ref portableLadderMaxLevels, "portableLadderMaxLevels", 6);
            Scribe_Values.Look(ref climbingGearEnabled, "climbingGearEnabled", true);
            Scribe_Values.Look(ref climbingGearSlowness, "climbingGearSlowness", 3f);
            Scribe_Values.Look(ref pitJumpLandsSafe, "pitJumpLandsSafe", true);
            Scribe_Values.Look(ref pitTeleportLandsSafe, "pitTeleportLandsSafe", true);
            Scribe_Values.Look(ref pitFreeTravelEnabled, "pitFreeTravelEnabled", true);
            Scribe_Values.Look(ref reachSeesWallsAndCliffs, "reachSeesWallsAndCliffs", true);
            Scribe_Values.Look(ref pitRescueLadderEnabled, "pitRescueLadderEnabled", true);
            Scribe_Values.Look(ref buildInDugWaterEnabled, "buildInDugWaterEnabled", true);
            Scribe_Values.Look(ref pitFloorCarriesGroundEnabled, "pitFloorCarriesGroundEnabled", true);
            Scribe_Values.Look(ref trapTriggerEnabled, "trapTriggerEnabled", true);
            Scribe_Values.Look(ref trapSensitivityMultiplier, "trapSensitivityMultiplier", 1f);
            Scribe_Values.Look(ref fallDamageEnabled, "fallDamageEnabled", true);
            Scribe_Values.Look(ref fallDamageMultiplier, "fallDamageMultiplier", 1f);
            Scribe_Values.Look(ref fallDamagePerMetrePast2, "fallDamagePerMetrePast2", 0.5f);
            Scribe_Values.Look(ref fallDamageCap, "fallDamageCap", 4f);
            Scribe_Values.Look(ref fallDeathEnabled, "fallDeathEnabled", true);
            Scribe_Values.Look(ref fallDeathFromMetres, "fallDeathFromMetres", 6f);
            Scribe_Values.Look(ref fallDeathCertainMetres, "fallDeathCertainMetres", 25f);
            Scribe_Values.Look(ref pitExposureEnabled, "pitExposureEnabled", true);
            Scribe_Values.Look(ref pitExposureNarrowing, "pitExposureNarrowing", RM_PitExposureMath.DefaultNarrowing);
            Scribe_Values.Look(ref pitDrowningEnabled, "pitDrowningEnabled", true);
            Scribe_Values.Look(ref pitDrowningRateMultiplier, "pitDrowningRateMultiplier", 1f);
            Scribe_Values.Look(ref pitDrowningHeadFraction, "pitDrowningHeadFraction", 0.9f);
            Scribe_Values.Look(ref pitDrowningLyingFraction, "pitDrowningLyingFraction", 0.2f);
            Scribe_Values.Look(ref poisonFillEnabled, "poisonFillEnabled", true);
            Scribe_Values.Look(ref slimeSlipEnabled, "slimeSlipEnabled", true);
            Scribe_Values.Look(ref slimeSlipChanceMultiplier, "slimeSlipChanceMultiplier", 1f);
            Scribe_Values.Look(ref slimeSlipStunSeconds, "slimeSlipStunSeconds", 2f);
            Scribe_Values.Look(ref slimeClimbOutSlipFactor, "slimeClimbOutSlipFactor", 2f);
            Scribe_Values.Look(ref liquidCoatEnabled, "liquidCoatEnabled", true);
            Scribe_Values.Look(ref liquidCoatFadeDays, "liquidCoatFadeDays", 3f);
            Scribe_Values.Look(ref pitTemperatureCoupling, "pitTemperatureCoupling", 3f);
            Scribe_Values.Look(ref pitResistanceLossMultiplier, "pitResistanceLossMultiplier", 1f);
            Scribe_Values.Look(ref spikesEnabled, "spikesEnabled", true);
            Scribe_Values.Look(ref pitGuardrailEnabled, "pitGuardrailEnabled", true);
            Scribe_Values.Look(ref spikeDamageMultiplier, "spikeDamageMultiplier", 1f);
            Scribe_Values.Look(ref spikeMinDropMetres, "spikeMinDropMetres", 2f);
            Scribe_Values.Look(ref pitDepthDrawOffsetEnabled, "pitDepthDrawOffsetEnabled", true);
            Scribe_Values.Look(ref pitSinkPerLevel, "pitSinkPerLevel", 0.05f);
            Scribe_Values.Look(ref excavationWallFacesEnabled, "excavationWallFacesEnabled", true);
            Scribe_Values.Look(ref excavationWallMaterialEnabled, "excavationWallMaterialEnabled", true);
            Scribe_Values.Look(ref pitLipOcclusionEnabled, "pitLipOcclusionEnabled", true);
            Scribe_Values.Look(ref pitSinkClampEnabled, "pitSinkClampEnabled", true);
            Scribe_Values.Look(ref pitLipOcclusion, "pitLipOcclusion", 0.85f);
            Scribe_Values.Look(ref pitLipOccupantCutEnabled, "pitLipOccupantCutEnabled", true);
            Scribe_Values.Look(ref pitLipOccupantCutWidth, "pitLipOccupantCutWidth", 1f);
            Scribe_Values.Look(ref liquidSurfaceMotionEnabled, "liquidSurfaceMotionEnabled", true);
            Scribe_Values.Look(ref liquidWakesEnabled, "liquidWakesEnabled", true);
            Scribe_Values.Look(ref liquidLooksEnabled, "liquidLooksEnabled", true);
            Scribe_Values.Look(ref liquidBubblesEnabled, "liquidBubblesEnabled", true);
            Scribe_Values.Look(ref liquidBubbleDensity, "liquidBubbleDensity", 1f);
            Scribe_Values.Look(ref liquidSeeThroughEnabled, "liquidSeeThroughEnabled", true);
            Scribe_Values.Look(ref pitSubmergeCutEnabled, "pitSubmergeCutEnabled", true);
            Scribe_Values.Look(ref underLiquidDeepOpacity, "underLiquidDeepOpacity", RM_UnderLiquid.DefaultDeepOpacity);
            Scribe_Values.Look(ref underLiquidShallowOpacity, "underLiquidShallowOpacity", RM_UnderLiquid.DefaultShallowOpacity);
            Scribe_Values.Look(ref underLiquidFullMetres, "underLiquidFullMetres", RM_UnderLiquid.DefaultFullMetres);
            Scribe_Values.Look(ref underLiquidDarken, "underLiquidDarken", RM_UnderLiquid.DefaultDarken);
            Scribe_Values.Look(ref pitWaterWetGroundEnabled, "pitWaterWetGroundEnabled", true);
            Scribe_Values.Look(ref waterBasedDampOnlyEnabled, "waterBasedDampOnlyEnabled", true);
            Scribe_Values.Look(ref pitWaterRippleLightEnabled, "pitWaterRippleLightEnabled", true);
            Scribe_Values.Look(ref pitWaterRippleLight, "pitWaterRippleLight", RM_UnderLiquid.DefaultRipplePeak);
            Scribe_Values.Look(ref pitThingShadowAlpha, "pitThingShadowAlpha", RM_UnderLiquid.DefaultThingShadowAlpha);
            PushUnderLiquid();
            Scribe_Values.Look(ref pitWalkNormalEnabled, "pitWalkNormalEnabled", true);
            Scribe_Values.Look(ref pitEdgeStraddleRefusedEnabled, "pitEdgeStraddleRefusedEnabled", true);
            Scribe_Collections.Look(ref disabledFluids, "disabledFluids", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.PostLoadInit && disabledFluids == null)
            {
                disabledFluids = new System.Collections.Generic.List<string>();
            }
            Scribe_Values.Look(ref pitOutlineEnabled, "pitOutlineEnabled", true);
            Scribe_Values.Look(ref pitSteppedReliefEnabled, "pitSteppedReliefEnabled", true);
            Scribe_Values.Look(ref pitHidesShadowEnabled, "pitHidesShadowEnabled", true);
            Scribe_Values.Look(ref pitScorchEnabled, "pitScorchEnabled", true);
            Scribe_Values.Look(ref pitScorchFadeDays, "pitScorchFadeDays", 20f);
            Scribe_Values.Look(ref flowDoorsSealedFromPitEnabled, "flowDoorsSealedFromPitEnabled", true);
            Scribe_Values.Look(ref viscosityEnabled, "viscosityEnabled", true);
            // ── LIQUID_BOTTLE_LOOP_1 (see the block above; kept contiguous) ─
            Scribe_Values.Look(ref bottleLoopEnabled, "bottleLoopEnabled", true);
            Scribe_Values.Look(ref bottleDirtyStageEnabled, "bottleDirtyStageEnabled", true);
            Scribe_Values.Look(ref bottleRevertEnabled, "bottleRevertEnabled", true);
            // ── LIQUID_BOTTLE_LOOP_1 tank (see the block above; contiguous) ─
            Scribe_Values.Look(ref tankLoopEnabled, "tankLoopEnabled", true);
            Scribe_Values.Look(ref tankCapacityMultiplier, "tankCapacityMultiplier", 1f);
            Scribe_Values.Look(ref liquidPumpEnabled, "liquidPumpEnabled", true);
            Scribe_Values.Look(ref pumpRateEnabled, "pumpRateEnabled", true);
            // ── MANY_WATERS_DRILL_BUILDINGS_1 (see the block above; contiguous) ─
            Scribe_Values.Look(ref liquidDrillingEnabled, "liquidDrillingEnabled", true);
            Scribe_Values.Look(ref drillYieldChanceMultiplier, "drillYieldChanceMultiplier", 1f);
            Scribe_Values.Look(ref drillUnitsPerCycle, "drillUnitsPerCycle", 1f);
            // ── WORLDMAP_LIQUID_TAGS_1 (see the block above; contiguous) ───
            Scribe_Values.Look(ref typedLiquidShoresEnabled, "typedLiquidShoresEnabled", true);
            // ── CRACKEDLANDS_MECHANICS_BUILD_1 §1 swale (contiguous) ───────
            Scribe_Values.Look(ref digFindsEnabled, "digFindsEnabled", true);
            Scribe_Values.Look(ref digFindsLocalOnly, "digFindsLocalOnly", true);
            Scribe_Values.Look(ref digFindChanceMultiplier, "digFindChanceMultiplier", 1f);
            Scribe_Values.Look(ref digFindBudgetPercent, "digFindBudgetPercent", 5f);
            Scribe_Values.Look(ref digFindLetterEnabled, "digFindLetterEnabled", true);
            Scribe_Values.Look(ref digRockGroundEnabled, "digRockGroundEnabled", true);
            Scribe_Values.Look(ref digRockWorkMultiplier, "digRockWorkMultiplier", 4f);
            Scribe_Values.Look(ref digRockChunksEnabled, "digRockChunksEnabled", true);
            Scribe_Values.Look(ref digRockChunkMultiplier, "digRockChunkMultiplier", 1f);
            Scribe_Values.Look(ref digSoilChunkPercent, "digSoilChunkPercent", 0.5f);
            Scribe_Values.Look(ref digDeepStoneEnabled, "digDeepStoneEnabled", true);
            Scribe_Values.Look(ref sandMudSlidesBackEnabled, "sandMudSlidesBackEnabled", true);
            Scribe_Values.Look(ref digSpoilEnabled, "digSpoilEnabled", true);
            Scribe_Values.Look(ref fillCostsSpoilEnabled, "fillCostsSpoilEnabled", true);
            Scribe_Values.Look(ref mineGravelEnabled, "mineGravelEnabled", true);
            Scribe_Values.Look(ref gravelRecipesEnabled, "gravelRecipesEnabled", true);
            Scribe_Values.Look(ref iceDigEnabled, "iceDigEnabled", true);
            Scribe_Values.Look(ref digLabourMultiplier, "digLabourMultiplier", RM_DigDepthMath.DefaultLabourMultiplier);
            Scribe_Values.Look(ref iceMeltCoolingPerSecond, "iceMeltCoolingPerSecond", RM_GroundClassMath.DefaultMeltCoolingPerSecond);
            Scribe_Values.Look(ref shovelRequired, "shovelRequired", true);
            Scribe_Values.Look(ref swaleEnabled, "swaleEnabled", true);
            Scribe_Values.Look(ref swaleRateMultiplier, "swaleRateMultiplier", 1f);
            // ── Rivers (River Works, merged 2026-10-05): one settings file, unique keys ──
            Rivers.RM_RiversSettings.ExposeData();
            RiverColors.RM_RiverColorsSettings.ExposeData();   // River Colors merged 2026-10-16 (was mandrake.rut.rivercolors)
            Machinery.RM_MachinerySettings.ExposeData();
            // Builder Y sections (2026-10-05): sluice gates, quarry. One line each. (The empty tanker and bottled-blood stubs were
            // deleted 2026-10-11: neither feature is built; its settings arrive with it.)
            MapControls.RM_MapControlSettings.ExposeData();   // FLOW_SOURCE_SINK_BUILD_TAPS_FOR_MAPMAKERS
            Machinery.Kits.RM_KitSettings.ExposeData();
            Quarry.RM_QuarrySettings.ExposeData();
            Hose.RM_HoseSettings.ExposeData();
            Thirst.RM_ThirstSettings.ExposeData();   // THIRST_BUILD_OWN_BOTTLES_DUBS_FRIENDLY (design §6)
            Sprinklers.RM_SprinklerSettings.ExposeData();   // SPRINKLER_HEADS_BUILD_PUMP_REQUIRED (design §5)
            Sheet.RM_SheetSettings.ExposeData();            // CANAL_OVERFLOW_BUILD_EVERY_PUDDLE_AUDITED (stage 1; default off)
            Pits.RM_SuspensionSettings.ExposeData();        // SUSPENSION_BRIDGE_BUILD_POSTS_AT_BOTH_ENDS (bridges design §9)
            RM_WallClimbSettings.ExposeData();              // WALL_SCALING_BUILD_ROPE_OVER_RAMPARTS
            RM_GeyserPitSettings.ExposeData();              // RIMMANDRAKE_SINK_GEYSER_INTO_PIT_BUBBLING_HOT_TUB
            RM_RaiderTrenchSettings.ExposeData();           // RAIDERS_TRENCH_BUILD_BREACH_AND_JUMP
            RM_LadderParitySettings.ExposeData();           // LADDER_PARITY_BUILD_NO_KEYS_REQUIRED
            Pits.RM_DrawbridgeSettings.ExposeData();        // DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS (design R11)
            Swimming.RM_SwimSettings.ExposeData();   // DEEP_WATER_BUILD_SWIM_OR_SINK (owner R12)
            RM_WaterMendSettings.ExposeData();       // FISH_ROLL_MEND_PONDS_BORN_BARREN (engine doc §2.3; Q5a/Q6a defaults)
            RimMandrake.Shared.PatchApplier.AfterExpose();
        }

        private static Vector2 scrollPosition = Vector2.zero;

        // SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST: which switch is the master of which control on this screen. Each pair was
        // checked at its read site (2026-10-14): a dependent is declared only where the code that reads it is unreachable with the
        // master off. Left Independent on purpose: pulseIntervalTicks (the depth engine's own off-burn timer still uses it),
        // digToDepthEnabled (digging works with the engine off), drillYieldChanceMultiplier (the survey runs whatever the drill
        // switch says), wardenFromLipEnabled, pitDrowningHeadFraction (review day 3: swimming reads it, for who is swimming and
        // where footing is, with drowning off). The controls stay visible and greyed with their values kept; they replace the old
        // "hide when off" blocks.
        internal static readonly RimMandrake.Shared.SettingDependencies Masters = new RimMandrake.Shared.SettingDependencies()
            .Declare("depthEngineEnabled", "flowPerPulse", "maxNetworkCells", "networkSeamsMoveEnabled")
            .Declare("refillEnabled", "refillRateMultiplier")
            .Declare("deepBedsEnabled", "deepBedMaxDepth", "lakeDepthScale", "lakeFloorRoughness", "lakeShoreShelfMetres", "lakeWayOutMetres")
            .Declare("pondDepthEnabled", "pondMudDays", "pondStageWritesPerPulse")
            .Declare("rainFillsExcavationsEnabled", "rainFillPerPulse", "rainPocketApproxEnabled")
            .Declare("liquidHeatPushEnabled", "liquidHeatStrength")
            .Declare("canalFireEnabled", "tossFlameOrderEnabled", "burnDaysPerNotch", "fireFrontSpeedMultiplier", "sourceFireReach",
                     "explosionIgnitesLiquidEnabled", "foamSmothersLiquidFireEnabled", "rainDousesLiquidFireEnabled",
                     "chemfuelInfernoEnabled", "astrofuelDetonationEnabled")
            .Declare("chemfuelInfernoEnabled", "chemfuelIntensity", "chemfuelSpreadSpeed", "chemfuelBurnRate", "chemfuelIgnitionBlastEnabled")
            .Declare("astrofuelDetonationEnabled", "astrofuelBlastScale")
            .Declare("pitDrowningEnabled", "pitDrowningRateMultiplier", "pitDrowningLyingFraction")
            .Declare("slimeSlipEnabled", "slimeSlipChanceMultiplier", "slimeSlipStunSeconds", "slimeClimbOutSlipFactor")
            .Declare("liquidCoatEnabled", "liquidCoatFadeDays")
            .Declare("pitExposureEnabled", "pitExposureNarrowing", "pitTemperatureCoupling", "pitResistanceLossMultiplier")
            .Declare("fallDamageEnabled", "fallDamageMultiplier", "fallDamagePerMetrePast2", "fallDamageCap", "fallDeathEnabled")
            .Declare("fallDeathEnabled", "fallDeathFromMetres", "fallDeathCertainMetres")
            .Declare("spikesEnabled", "spikeDamageMultiplier", "spikeMinDropMetres")
            .Declare("pitDepthDrawOffsetEnabled", "pitSinkPerLevel", "pitLipOcclusionEnabled", "pitSinkClampEnabled", "pitHidesShadowEnabled")
            .Declare("pitLipOcclusionEnabled", "pitLipOcclusion", "pitLipOccupantCutEnabled")
            .Declare("pitLipOccupantCutEnabled", "pitLipOccupantCutWidth")
            .Declare("excavationWallFacesEnabled", "excavationWallMaterialEnabled", "pitOutlineEnabled", "pitSteppedReliefEnabled")
            .Declare("pitScorchEnabled", "pitScorchFadeDays")
            .Declare("liquidBubblesEnabled", "liquidBubbleDensity")
            .Declare("pitSubmergeCutEnabled", "underLiquidDeepOpacity", "underLiquidShallowOpacity", "underLiquidFullMetres", "underLiquidDarken", "pitThingShadowAlpha")
            .Declare("pitWaterRippleLightEnabled", "pitWaterRippleLight")
            .Declare("trapTriggerEnabled", "trapSensitivityMultiplier")
            .Declare("superdeepRoomsEnabled", "captureDownEnabled", "pitRoomMinDepthMetres", "pitLipMeleeDeniedEnabled")
            .Declare("superdeepShootingRuleEnabled", "shootingCliffMetres")
            .Declare("trenchCoverEnabled", "trenchCoverStrength", "trenchCoverCap", "trenchAiAvoidsCages")
            .Declare("digFindsEnabled", "digFindsLocalOnly", "digFindChanceMultiplier", "digFindBudgetPercent", "digFindLetterEnabled")
            .Declare("digRockGroundEnabled", "digRockWorkMultiplier")
            .Declare("digToDepthEnabled", "maxDigDepth", "digCostRisesWithDepth", "machineDigEnabled")
            .Declare("machineDigEnabled", "maxMachineDigDepth")
            .Declare("digRockChunksEnabled", "digRockChunkMultiplier", "digSoilChunkPercent", "digDeepStoneEnabled")
            .Independent("sandMudSlidesBackEnabled", "digSpoilEnabled", "fillCostsSpoilEnabled", "mineGravelEnabled", "gravelRecipesEnabled", "iceDigEnabled", "digLabourMultiplier", "shovelRequired", "unifiedDigControlsEnabled")
            .Declare("iceDigEnabled", "iceMeltCoolingPerSecond")
            .Declare("liquidDrillingEnabled", "drillUnitsPerCycle")
            .Declare("swaleEnabled", "swaleRateMultiplier")
            .Independent("pulseIntervalTicks", "digToDepthEnabled", "drillYieldChanceMultiplier", "wardenFromLipEnabled", "waterBodyTypeFlipFixEnabled",
                         "pitDrowningHeadFraction")
            .Name("depthEngineEnabled", "Depth engine").Name("digToDepthEnabled", "Dig deeper").Name("unifiedDigControlsEnabled", "Unified dig, fill and repair control").Name("machineDigEnabled", "Machines dig deeper")
            .Name("pondDepthEnabled", "Ponds shallow out before they turn to mud")
                        .Name("refillEnabled", "Bodies refill").Name("rainFillsExcavationsEnabled", "Rain fills open excavations")
            .Name("viscosityEnabled", "Thick liquids flow slower than water")
            .Name("liquidHeatPushEnabled", "Boiling and icy liquid warm or chill the room they are in")
            .Name("waterBodyTypeFlipFixEnabled", "Water changing type keeps the game's water-body counts right")
            .Name("canalFireEnabled", "Flammable liquid in channels and ponds can be lit")
            .Name("tossFlameOrderEnabled", "Colonists can toss a flame onto a square")
            .Name("chemfuelInfernoEnabled", "Chemfuel and propane burn like gasoline").Name("chemfuelIgnitionBlastEnabled", "Lit chemfuel and propane explode").Name("astrofuelDetonationEnabled", "Astrofuel detonates")
            .Name("pitDrowningEnabled", "Water over the head drowns whoever cannot swim")
            .Name("slimeSlipEnabled", "Slime is so slippery it is nearly impossible to cross")
            .Name("liquidCoatEnabled", "Oil, tar, blood and slime coat whoever wades out of them")
            .Name("pitExposureEnabled", "An open pit leaves whoever is in it exposed to the elements")
            .Name("fallDamageEnabled", "Falling into a pit deals damage").Name("fallDeathEnabled", "A deep fall can kill").Name("spikesEnabled", "Spikes on a pit floor stab whoever drops in").Name("pitGuardrailEnabled", "Guardrails and fences stop falls off a lip")
            .Name("pitDepthDrawOffsetEnabled", "Pawns sink into dug channels and rise out of them")
            .Name("pitLipOcclusionEnabled", "The near edge of a cut hides whoever stands deep in it")
            .Name("pitLipOccupantCutEnabled", "Keep whoever is in the cut visible")
            .Name("excavationWallFacesEnabled", "Dug cells show their walls").Name("pitScorchEnabled", "A cut that burned dry looks scorched")
            .Name("liquidBubblesEnabled", "Acid, slime and boiling liquid bubble")
            .Name("trapTriggerEnabled", "Concealed pits give way under enough weight")
            .Name("superdeepRoomsEnabled", "An enclosed pit is its own room")
            .Name("digFindsEnabled", "Digging a pit can turn up minerals")
            .Name("digRockGroundEnabled", "Pits can be dug through rock ground").Name("digRockChunksEnabled", "Digging can turn up rock chunks").Name("digDeepStoneEnabled", "Pits 2 m deep reach a deeper stone").Name("sandMudSlidesBackEnabled", "Sand and mud slide back in").Name("digSpoilEnabled", "Digging leaves gravel").Name("fillCostsSpoilEnabled", "Filling in costs gravel or chunks").Name("mineGravelEnabled", "Mining a rock wall leaves gravel when no chunk drops").Name("gravelRecipesEnabled", "Gravel can stand in for stone chunks in recipes").Name("iceDigEnabled", "Ice and packed snow dig to crushed ice").Name("iceMeltCoolingPerSecond", "Melting ice cools its room").Name("digLabourMultiplier", "Digging and filling labour").Name("shovelRequired", "Digging and filling need a shovel").Name("liquidDrillingEnabled", "Drilling and bleed wells")
            .Name("swaleEnabled", "A watered swale enriches the ground around it");

        private static object GetField(string n)
        {
            object v = typeof(RimMandrakeFlowWorksSettings).GetField(n, System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static)?.GetValue(null);
            return v is System.Collections.Generic.List<string> l ? new System.Collections.Generic.List<string>(l) : v;
        }
        private static void SetField(string n, object v) =>
            typeof(RimMandrakeFlowWorksSettings).GetField(n, System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static)?.SetValue(null, v);

        private static System.IDisposable Dependent(Listing_Standard list, params string[] keys) =>
            RimMandrake.Shared.SettingsKitMastersDrawer.Dependent(list, Masters, GetField, SetField, keys);

        /// <summary>The Reset-all button (after the confirmation): every setting on this window's excavation, flow, pit and look
        /// sections back to its shipped value. The hose section has its own Reset-all (RM_HoseSettings); every other sub-screen
        /// (rivers, machinery, kits, quarry, thirst, swimming...) has its own Reset button and is not touched here.</summary>
        public static void ResetAllFields()
        {
            var names = new System.Collections.Generic.List<string>(shippedDefaults.Keys) { nameof(disabledFluids) };
            ResetFields(names.ToArray());
        }

        // FLOWWORKS_SETTINGS_SCOPE_RESET_1 (FL-5): defaults are snapshotted when the type initialises, which is
        // before any save is read, so "reset" restores the shipped value even after ExposeData has overwritten it.
        private static readonly System.Collections.Generic.Dictionary<string, object> shippedDefaults = CaptureDefaults();

        private static System.Collections.Generic.Dictionary<string, object> CaptureDefaults()
        {
            var d = new System.Collections.Generic.Dictionary<string, object>();
            foreach (System.Reflection.FieldInfo f in typeof(RimMandrakeFlowWorksSettings).GetFields(
                System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static))
            {
                // int too: pitRampMaxSpan is one, and a section reset that skips it leaves the ramp span where the player set it.
                if (f.FieldType == typeof(bool) || f.FieldType == typeof(float) || f.FieldType == typeof(int))
                {
                    d[f.Name] = f.GetValue(null);
                }
            }
            return d;
        }

        /// <summary>Resets the named fields to their shipped values. "disabledFluids" (a list, not snapshotted) resets
        /// to its shipped value, empty: every liquid may fill a cut.</summary>
        public static void ResetFields(string[] names)
        {
            foreach (string n in names)
            {
                if (n == nameof(disabledFluids))
                {
                    disabledFluids?.Clear();
                    continue;
                }
                object v;
                System.Reflection.FieldInfo f = typeof(RimMandrakeFlowWorksSettings).GetField(n);
                if (f != null && shippedDefaults.TryGetValue(n, out v))
                {
                    f.SetValue(null, v);
                }
            }
        }

        private static void DrawSectionReset(Listing_Standard list, string[] names)
        {
            RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => ResetFields(names));
        }

        // SETTINGS_SCREEN_KIT_1: search + collapsible sections, via the shared kit. State is per game session.
        private static string searchQuery = "";
        private static readonly System.Collections.Generic.HashSet<string> collapsedSections = new System.Collections.Generic.HashSet<string>();
        private static float lastListHeight;

        /// <summary>
        /// Draws a section header (click to collapse), its reset button, and returns whether the body should draw.
        /// A search hits when the query matches the section title or any of its setting names (case-insensitive);
        /// non-matching sections vanish, and a search opens every matching section.
        /// </summary>
        private static bool Section(Listing_Standard list, string title, string[] names)
        {
            RM_SettingsSearchIndex.End();
            bool searching = !string.IsNullOrWhiteSpace(searchQuery);
            if (searching)
            {
                // SETTINGS_SEARCH_FIX_LABELS_NOT_FOUND: the words a row SHOWS hit too (its drawn labels, recorded below), not
                // only the title and field names.
                if (!RM_SettingsSearchIndex.SectionHits(title, names, searchQuery)) return false;
                searchHits++;
            }
            // The separator belongs to the section (BLEED_WELL_STRINGS_RENAME_TAP_RETIRED, live 2026-10-22): drawn outside it,
            // every section a search hid left its GapLine behind, and "bleed" drew ~15 blank separator rows above the hit.
            if (sectionsDrawn++ > 0) list.GapLine();   // none above the first one shown
            bool open = searching || !collapsedSections.Contains(title);
            Text.Font = GameFont.Medium;
            if (list.ButtonText((open ? "- " : "+ ") + title))
            {
                if (!collapsedSections.Remove(title)) collapsedSections.Add(title);
            }
            Text.Font = GameFont.Small;
            if (open) DrawSectionReset(list, names);
            if (open) RM_SettingsSearchIndex.Begin(list, title);   // the body the caller draws next is this section's index
            return open;
        }

        /// <summary>A block another settings class draws whole (its own GapLine and header). It has no Section of its own, so
        /// a search keeps it only when the query is in its header: unfiltered, every search ended in screens of unrelated
        /// settings and the hit was below them (BLEED_WELL_STRINGS_RENAME_TAP_RETIRED). The header text is the block's first
        /// Label, restated here; selftest_settings_search.py fails when the two drift.</summary>
        private static void Block(Listing_Standard list, string header, System.Action<Listing_Standard> draw)
        {
            RM_SettingsSearchIndex.End();
            if (!string.IsNullOrWhiteSpace(searchQuery))
            {
                if (!RM_SettingsSearchIndex.SectionHits(header, null, searchQuery)) return;
                searchHits++;
            }
            RM_SettingsSearchIndex.Begin(list, header);
            try
            {
                draw(list);
            }
            finally
            {
                RM_SettingsSearchIndex.End();
            }
        }

        private static int searchHits;
        private static int sectionsDrawn;

        public void DoWindowContents(Rect inRect)
        {
            // Raised from 900 when the unproven-mechanics section landed, and
            // from 1400 when Phase 4's stock section did, and from 3000 when
            // Phase 5's capture/ladder/shooting section did: this is a FIXED view
            // height, so content taller than it is clipped rather than scrolled
            // to. Anyone adding a block here raises this number in the same
            // edit or their block is invisible. (+2000 for the Rivers section; +2400 for the
            // tanker / sluice-gate / blood / quarry sections, 2026-10-05; +500 for liquid looks / pit outline /
            // pit shadow; +150 for hot and icy liquid, 2026-10-08; +400 for per-section reset buttons; +100 recedeSparesOutflow.)
            // Collapsing/searching shrinks the content, so after the first frame the height is what the listing measured.
            // Before drawing: a confirmed Reset-all (its dialog runs after this window's frame) is picked up here.
            ApplyChangedSettings();
            Rect view = new Rect(0f, 0f, inRect.width - 24f, lastListHeight > 0f ? lastListHeight + 40f : 11600f);
            Widgets.BeginScrollView(inRect, ref scrollPosition, view);
            // maxOneColumn is load-bearing (FLOWWORKS_SETTINGS_MEND_EMPTY_BELOW_RESET): without it, content taller than view
            // wraps into a second column at x = view.width + 17, outside the scroll view, and CurHeight then reports only that
            // last column, so lastListHeight shrinks every frame until nothing below "Reset all" is left in column one.
            Listing_Standard list = new Listing_Standard { ColumnWidth = view.width, maxOneColumn = true };
            list.Begin(view);
            System.Exception drawFailure = null;
            try
            {
            RimMandrake.Shared.PatchApplier.DrawNotice(list);
            string query = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);
            if (query != searchQuery) scrollPosition = Vector2.zero;   // a new search starts at its first hit, not mid-list
            searchQuery = query;
            searchHits = 0;
            sectionsDrawn = 0;
            RimMandrake.Shared.SettingsKitMastersDrawer.ResetAllButton(list, "Flow Works excavation, flow and pit", ResetAllFields);

            if (Section(list, "Digging", new[] { "mouseoverDepthEnabled", "unifiedDigControlsEnabled", "digToDepthEnabled", "maxDigDepth", "machineDigEnabled", "maxMachineDigDepth", "digCostRisesWithDepth" }))
            {

            list.CheckboxLabeled("Show liquid depth and litres under the mouse", ref mouseoverDepthEnabled,
                "The readout in the bottom-left corner adds the liquid standing in the square: how deep it is in metres "
              + "(a level is half a metre) and how many litres it holds (a level is 1,000 litres, a deep square 4,000). Dug "
              + "channels and pits show their depth and the water in them; ponds and lakes show their floor and the water standing "
              + "over it; seas and rivers at the map edge say they never run dry. Off: "
              + "vanilla's line only.");

            list.CheckboxLabeled("Unified dig, fill and repair control", ref unifiedDigControlsEnabled,
                "On: Dig, Fill, Restore ground and Repair breach live in one Orders control with a depth picker and live work preview. "
              + "Off: the five separate legacy Orders buttons appear instead.");

            list.CheckboxLabeled("Dig deeper", ref digToDepthEnabled,
                "Digging a channel that is already dug cuts it another half-metre further down, to the deepest dig set "
              + "below; \"Dig to depth\" does it in one order. From 2 m a cut is a pit. Each half-metre costs more labour "
              + "than the last. Off: channels are half a metre only.");
            using (Dependent(list, "maxDigDepth", "digCostRisesWithDepth", "machineDigEnabled"))
            {
                list.Label("Deepest colonist dig: " + RM_Volume.FormatFloorMetres(MaxDigDepth) + " (2 m to 20 m; shipped 2 m)",
                    tooltip: "How far down colonists may dig a channel or pit, in half-metre steps. Machine labour (mechanoids "
                           + "such as a tunneler, and droids) may dig deeper: see below. A deeper order waits for a machine. "
                           + "Natural lake floors are not affected (they have their own setting). Lowering this never fills in a "
                           + "square already dug deeper: it stays as deep as it is, and only further digging stops.");
                maxDigDepth = list.Slider(maxDigDepth, RM_DigDepthMath.MinMaxDigDepth, RM_DigDepthMath.MaxDigCeiling);
                maxDigDepth = MaxDigDepth;   // snap to the half-metre
                list.CheckboxLabeled("Machines dig deeper", ref machineDigEnabled,
                    "On (shipped): mechanoids and droids digging a channel or pit may go past the colonist limit, to the "
                  + "machine limit below. Off: machines stop where colonists stop, and an order deeper than that is cancelled.");
                using (Dependent(list, "maxMachineDigDepth"))
                {
                    list.Label("Deepest machine dig: " + RM_Volume.FormatFloorMetres(MachineDigDepth) + " (2 m to 20 m; shipped 20 m)",
                        tooltip: "How far down machine labour may dig, in half-metre steps. Never shallower than the colonist "
                               + "limit: set below it, machines dig as deep as colonists. Each half-metre still costs more labour "
                               + "than the last; a machine's mining speed sets how fast.");
                    maxMachineDigDepth = list.Slider(maxMachineDigDepth, RM_DigDepthMath.MinMaxDigDepth, RM_DigDepthMath.MaxDigCeiling);
                    maxMachineDigDepth = MaxMachineDigDepth;   // snap to the half-metre
                }
                list.CheckboxLabeled("Each half-metre deeper costs more", ref digCostRisesWithDepth,
                    "On (shipped): cutting the n-th half-metre takes 3,200 x n work, so the first half-metre is 3,200 and "
                  + "the half-metre from 7.5 m to 8 m is 51,200; a square dug to 8 m is about "
                  + RM_DigDepthMath.DiggerDays(RM_DigDepthMath.WorkToDig(0, 16, true)).ToString("0.#") + " digger-days of soil "
                  + "for one digger at mining speed 100%. Off: every half-metre below 2 m costs the same as the one at 2 m "
                  + "(12,800), so the same square is about "
                  + RM_DigDepthMath.DiggerDays(RM_DigDepthMath.WorkToDig(0, 16, false)).ToString("0.#") + " digger-days. "
                  + "Rock ground multiplies either.");
            }
            }

            // ── FLOWWORKS_QUARRY_DIGGING_1 — what a canal cut turns up ────
            if (Section(list, "Finds while digging", new[] { "digFindsEnabled", "digFindsLocalOnly", "digFindChanceMultiplier", "digFindBudgetPercent", "digFindLetterEnabled", "digRockGroundEnabled", "digRockWorkMultiplier", "digRockChunksEnabled", "digRockChunkMultiplier", "digSoilChunkPercent", "digDeepStoneEnabled", "sandMudSlidesBackEnabled", "digSpoilEnabled", "fillCostsSpoilEnabled", "mineGravelEnabled", "gravelRecipesEnabled", "iceDigEnabled", "iceMeltCoolingPerSecond", "digLabourMultiplier", "shovelRequired" }))
            {
            list.CheckboxLabeled("Digging a pit can turn up minerals", ref digFindsEnabled,
                "Each time a square is cut a level deeper there is a small chance of a lump of something the land holds, "
              + "thrown up onto the bank. Cuts 2 m deep or more can reach what a deep drill would find under that square. "
              + "Where the land holds nothing, you get chunks of the local rock. Filling a square in and digging it again "
              + "pays nothing twice. Off: digging only digs.");
            using (Dependent(list, "digFindsLocalOnly", "digFindChanceMultiplier", "digFindBudgetPercent", "digFindLetterEnabled"))
            {
                list.CheckboxLabeled("Finds come only from this map's own rock", ref digFindsLocalOnly,
                    "On: a find is one of the ores actually in this map's rock (or under the square, for a deep cut). "
                  + "Off: any ore the game knows can turn up. Components and plasteel never come out of a hole either way.");
                list.Label("Find chance: x" + digFindChanceMultiplier.ToString("F2") + "  (1x = 1.5% per cut)");
                digFindChanceMultiplier = list.Slider(digFindChanceMultiplier, 0f, 10f);
                list.Label("Loose-find ceiling: " + digFindBudgetPercent.ToString("F1") + "% of the ore in this map's rock");
                digFindBudgetPercent = list.Slider(digFindBudgetPercent, 0f, 50f);
                list.Label("Once a map's share is dug out, cuts only turn up rock. Set when the map first finds something.");
                list.CheckboxLabeled("A letter on the first find of each material", ref digFindLetterEnabled,
                    "The first time a material turns up on a map you get a letter saying the land holds it; later finds "
                  + "are a short message. Off: messages only.");
            }

            list.CheckboxLabeled("Pits can be dug through rock ground", ref digRockGroundEnabled,
                "On: bare stone floor (rough, rough-hewn or smoothed natural rock) can be marked to dig, and is much slower work "
              + "than soft ground. Off: only soil can be dug.");
            using (Dependent(list, "digRockWorkMultiplier"))
            {
                list.Label("Rock digging takes x" + digRockWorkMultiplier.ToString("F1") + " the work of soft ground  (for scale: mining a standing rock wall is about a fifth of the work of one soil cut)");
                digRockWorkMultiplier = list.Slider(digRockWorkMultiplier, 1f, 10f);
            }
            list.CheckboxLabeled("Digging can turn up rock chunks", ref digRockChunksEnabled,
                "Each cut a level deeper through rock ground has the same chance of a chunk of that rock as mining a standing rock wall "
              + "(25% in the base game). Through anything else (soil, sand, gravel) a chunk is very rare. Shares the guard of mineral finds: "
              + "filling in and re-digging pays nothing twice.");
            using (Dependent(list, "digRockChunkMultiplier", "digSoilChunkPercent", "digDeepStoneEnabled"))
            {
                list.Label("Rock chunk chance in rock: x" + digRockChunkMultiplier.ToString("F2") + " of the wall-mining rate");
                digRockChunkMultiplier = list.Slider(digRockChunkMultiplier, 0f, 4f);
                list.Label("Rock chunk chance in non-rock ground: " + digSoilChunkPercent.ToString("F1") + "% per cut");
                digSoilChunkPercent = list.Slider(digSoilChunkPercent, 0f, 5f);
                list.CheckboxLabeled("Pits 2 m deep reach a deeper stone", ref digDeepStoneEnabled,
                    "Every cut that reaches 2 m or deeper is through bedrock: its chunk roll is a stone this map does not show on "
                  + "its surface (the biome's own deep stone where it names one), at the rock-ground rate above. The first one a "
                  + "map turns up comes with a letter. Same guard: filling in and re-digging pays nothing twice. "
                  + "Off: deep cuts turn up the same stone as shallow ones.");
            }
            list.CheckboxLabeled("Sand and mud slide back in", ref sandMudSlidesBackEnabled,
                "On: sand, soft sand, dry lake bed, marsh, mud and slime cannot be marked to dig: what is cut slides back in. "
              + "Salt crust and asphalt dig as rubble. Off: they dig as soft ground did before.");
            list.CheckboxLabeled("Digging leaves gravel", ref digSpoilEnabled,
                "On: each cut a level deeper through rock ground leaves a chunk (at the chance above) or else a gravel; rubble ground "
              + "(salt crust, asphalt, gravel, cooled lava) digs at rock speed and leaves gravel, never a chunk; soil "
              + "leaves nothing. Off: cuts give chunks only, as before.");
            list.CheckboxLabeled("Filling in costs gravel or chunks", ref fillCostsSpoilEnabled,
                "On: each level filled back in takes 1 gravel, 1 crushed ice or 2 stone chunks, carried to the pit by the filler. "
              + "Everyone pays: raiders shovelling a way across a trench carry it too, and with none to hand they do not fill. "
              + "Off: filling in is free work.");
            list.CheckboxLabeled("Ice and packed snow dig to crushed ice", ref iceDigEnabled,
                "On: ice and packed snow can be marked to dig, at rock speed, and every cut leaves 1 crushed ice. Crushed ice fills "
              + "a pit like gravel; left above 0 C each one melts into " + (RM_GroundClassMath.CrushedIceUnits / RM_Volume.UnitsPerLitre).ToString("N0")
              + " L of water (the 0.5 m its cut removed), a stack one at a time, and an ice melter turns it into water in the tanks it is "
              + "piped to. Off: ice cannot be dug.");
            using (Dependent(list, "iceMeltCoolingPerSecond"))
            {
                float cool = RM_GroundClassMath.ClampMeltCooling(iceMeltCoolingPerSecond);
                list.Label("Melting ice cools its room: " + cool.ToString("F0") + " heat/s per melting pile  (a vanilla cooler is 21; "
                    + "a room of ice is held near 0 C, where the thaw stops; outdoors nothing is cooled; 0 = off)");
                iceMeltCoolingPerSecond = list.Slider(iceMeltCoolingPerSecond, RM_GroundClassMath.MinMeltCoolingPerSecond, RM_GroundClassMath.MaxMeltCoolingPerSecond);
            }
            using (Dependent(list, "digLabourMultiplier"))
            {
                float labour = RM_DigDepthMath.ClampLabour(digLabourMultiplier);
                int dig = RM_DigDepthMath.LabourWork(RM_DigDepthMath.WorkToCut(1), labour);
                list.Label("Digging and filling labour: x" + labour.ToString("F2") + "  (first 0.5 m of soil: "
                    + RM_DigDepthMath.HoursOfWork(dig).ToString("F1") + " h to dig, " + RM_DigDepthMath.HoursOfWork(System.Math.Max(1, dig / 2)).ToString("F1")
                    + " h to fill, for a digger at 100% mining speed; rock takes the rock multiplier on top. Applies to raiders' fill too)");
                digLabourMultiplier = list.Slider(digLabourMultiplier, RM_DigDepthMath.MinLabourMultiplier, RM_DigDepthMath.MaxLabourMultiplier);
            }
            // SHOVELS_BUILD_NO_DIGGING_BARE_HANDED (design/RimMandrake/shovels_v1_2026-10-25.md §5)
            list.CheckboxLabeled("Digging and filling need a shovel", ref shovelRequired,
                "On: nobody digs a pit, or fills one back in, with bare hands. A digger without a shovel in their pack "
              + "fetches the nearest free one first and keeps it; with none free the order waits (an alert says so). Shovels are "
              + "made at a crafting spot or smithy from wood or metal. Machines (mechanoids, droids) dig without. Raiders shovel a "
              + "causeway only with a shovel, and some bring their own. Off: anyone digs bare-handed, raiders too.");
            list.CheckboxLabeled("Mining a rock wall leaves gravel when no chunk drops", ref mineGravelEnabled,
                "On: a colonist mining a natural rock wall that drops no chunk leaves 1 gravel instead. Explosions leave nothing extra.");
            list.CheckboxLabeled("Gravel can stand in for stone chunks in recipes", ref gravelRecipesEnabled,
                "On: concrete and duracrete recipes that take stone chunks accept gravel as well (new bills; tick gravel in an "
              + "existing bill's ingredients). Needs a restart.");

            }

            if (Section(list, "Water engine: flow and levelling", new[] { "depthEngineEnabled", "pulseIntervalTicks", "flowPerPulse", "maxNetworkCells", "networkSeamsMoveEnabled", "viscosityEnabled", "disabledFluids" }))
            {
            list.CheckboxLabeled("Depth engine", ref depthEngineEnabled,
                "The depth/fill engine: liquid pours into the deepest excavated squares first "
              + "and overflows from a full square into any neighbour with room. Off: nothing "
              + "pours and a dug channel is inert earthworks. Digging still works, and a "
              + "channel still costs what it costs to cross. Applies after reload: the game "
              + "you are playing keeps the setting it started with. Loaded with the engine off, "
              + "any standing spilled water is dried once.");

            list.Gap();
            list.Label("Flow pulse: every " + (PulseIntervalTicks / 60f).ToString("0.#") + " s of game time");
            pulseIntervalTicks = list.Slider(pulseIntervalTicks, 60f, 2500f);
            list.Label("How often liquid levels itself out. There is no per-tick fluid "
                     + "simulation here and there will not be one — flow happens on this "
                     + "pulse and nowhere else. A shorter pulse means livelier water and "
                     + "more work per second.");

            list.Gap();
            using (Dependent(list, "flowPerPulse", "maxNetworkCells", "networkSeamsMoveEnabled"))
            {
                list.Label("Flow per pulse: " + RM_Volume.FormatMetres(FlowPerPulse) + " of water per square");
                flowPerPulse = list.Slider(flowPerPulse, 1f, 4f);
                list.Label("How much depth of water one square can take in from its neighbours each "
                         + "pulse. Low reads as thick and slow; high reads as water.");

                list.Gap();
                list.Label("Largest network worked as one piece: " + MaxNetworkCells + " squares");
                maxNetworkCells = list.Slider(maxNetworkCells, 1000f, 50000f);
                list.Label("A connected pit network bigger than this is worked in pieces of this size each "
                         + "pulse. Higher costs more work in one pulse on a very large network; it changes "
                         + "nothing for a network smaller than it. Takes effect on the next pulse.");

                list.CheckboxLabeled("Liquid crosses between the pieces of a huge network", ref networkSeamsMoveEnabled,
                    "Where a network is too big to work as one piece, the borders between its pieces move each "
                  + "pulse, so liquid reaches every part of it. Off: the borders stay put and liquid never "
                  + "crosses them, so the far parts of a huge network stay dry. Takes effect on the next pulse.");
            }

            list.GapLine();
            list.Label("A dug square holds water up to its brim, half a metre (1,000 litres) for every half-metre "
                     + "it was dug, and shows the look of how deep the water in it really is. Burning takes the "
                     + "same water away at its own rate, so a deeper channel burns longer.");
            list.GapLine();
            list.Label("Sources are terrain, not buildings: a natural liquid body is itself "
                     + "the source — a deep square that is already full, which is why it "
                     + "spills into any shallower channel dug at its edge. There is nothing "
                     + "to place and nothing to tune.");


            list.Gap(6f);
            list.Label("Liquids that can fill a cut (off: nothing pours that liquid into a cut — pump, drill or any "
                     + "other source; what already stands in one stays):");
            foreach (FluidDef fd in DefDatabase<FluidDef>.AllDefsListForReading)
            {
                bool on = FluidAllowed(fd);
                bool was = on;
                list.CheckboxLabeled("  " + fd.LabelCap, ref on, "Lets " + fd.label + " stand in a dug cut.");
                if (on != was)
                {
                    if (on) disabledFluids.Remove(fd.defName); else if (!disabledFluids.Contains(fd.defName)) disabledFluids.Add(fd.defName);
                }
            }

            list.CheckboxLabeled("Thick liquids flow slower than water", ref viscosityEnabled,
                "Tar, slime, oil and blood creep along a channel: each level waits several pulses before it moves "
              + "on (blood 2, oil 3, tar 6, slime 8 pulses to water's 1), so a tar channel fills far behind a water "
              + "one dug beside it. Off: every liquid flows at water's pace.");

            }

            if (Section(list, "Corrosive and flammable liquids (lightly tested)", new[] { "liquidCorrosionEnabled", "liquidIgnitionEnabled" }))
            {
            list.Label("These two have had little play in a live game. They are on by default; turn one off if it "
                     + "misbehaves, and expect it to be rough.");

            list.CheckboxLabeled("Liquid corrosion", ref liquidCorrosionEnabled,
                "Standing in an acidic or caustic liquid damages a pawn and eats the apparel "
              + "it is wearing, as strongly as that liquid is acidic or caustic. Lightly tested: "
              + "it can destroy worn gear, and it acts on colonists exactly as it acts on "
              + "raiders. Off: the rule is inert and liquids are just terrain.");

            list.CheckboxLabeled("Liquid ignition", ref liquidIgnitionEnabled,
                "A flammable liquid catches fire when something hot or electrical touches it — "
              + "never spontaneously. Lightly tested, and simpler than the rules under Burning liquid. "
              + "Off: flammable liquids sit there.");

            }

            if (Section(list, "Ponds, lakes, rain and drainage", new[] { "fillInEnabled", "fillInDisplacementEnabled", "sourceBudgetEnabled", "stickyLimitlessEnabled", "wetnessCutoffEnabled", "minLimitlessBodyCells", "recessionEnabled", "recedeKeepsLastCell", "recedeSparesOutflow", "refillEnabled", "pondReturnLegEnabled", "refillWaitsForOccupants", "dugBedLeavesPondEnabled", "pondBedHollowEnabled", "deepBedsEnabled", "deepBedMaxDepth", "lakeDepthScale", "lakeFloorRoughness", "lakeShoreShelfMetres", "lakeWayOutMetres", "drainableLakeMaxCells", "pondDepthEnabled", "pondMudDays", "pondStageWritesPerPulse", "refillRateMultiplier", "rainFillsExcavationsEnabled", "rainFillPerPulse", "rainPocketApproxEnabled", "excavationLoadRepairEnabled", "legacyFillFallbackEnabled", "legacyFloodViaEngineEnabled", "edgeSinksEnabled" }))
            {
            list.Label("How much liquid a natural body actually has, what happens when a pit "
                     + "drinks it dry, and where liquid goes when you fill a channel back in. "
                     + "Everything here is on by default; turn it all off and sources are "
                     + "bottomless, nothing recedes and nothing drains.");

            list.CheckboxLabeled("Fill in channels", ref fillInEnabled,
                "Adds the 'fill in pit' order — the opposite of digging. Each application "
              + "raises a square half a metre; taking it all the way back to the surface restores "
              + "the terrain that was there before you dug. Off: the order refuses and the "
              + "tool is inert.");

            list.CheckboxLabeled("Filling in displaces liquid", ref fillInDisplacementEnabled,
                "Liquid pushed out of a square you are filling flows into the rest of the "
              + "channel and back into the body it came from, so the rest of the pit gets "
              + "deeper. Only what finds no room anywhere is lost, and you are told when that "
              + "happens. Off: displaced liquid is simply lost — still reported, never silent.");

            list.CheckboxLabeled("Sources have a stock", ref sourceBudgetEnabled,
                "A natural pond or lake holds the water its floor holds and no more: a square 2 m deep holds "
              + RM_Volume.FormatLitres(RM_Volume.LevelsPerSquare * RM_Volume.LitresPerNotch) + ", a 1 m shore square half that, "
              + "however big the pond looks. Run it down and the pit stops filling. Seas and rivers at the map's edge "
              + "never run dry. Off: every source is bottomless.");

            list.CheckboxLabeled("Big bodies are limitless", ref stickyLimitlessEnabled,
                "A body that touches the map edge and is large enough is treated as fed from "
              + "off-map: it never runs down and never recedes. This is decided ONCE, the first "
              + "time you draw from it, and never revisited — so a lake cannot flicker between "
              + "limitless and limited. Off: every body is limited, including the ocean.");

            list.CheckboxLabeled("Large lakes in high rainfall stay bottomless", ref wetnessCutoffEnabled,
                "Rivers and bodies running off the map never run dry. Any other lake is bottomless only when it is big "
              + "enough for the map's rainfall and water table: about 600 squares in heavy rainfall, 5,000 in temperate "
              + "rainfall, and never in arid ground. Smaller lakes can be drained, and seep back from the ground. Off: the older rule "
              + "below (touch the map edge and be big enough).");

            list.Gap();
            list.Label("Smallest limitless body: " + MinLimitlessBodyCells + " squares");
            minLimitlessBodyCells = list.Slider(minLimitlessBodyCells, 1f, 400f);
            list.Label("A body must touch the map edge AND be at least this big to count as "
                     + "limitless. Raise it to make even edge-clipping ponds exhaustible.");

            list.CheckboxLabeled("Bodies recede when drawn down", ref recessionEnabled,
                "A limited body that has been spent gives up squares from its outer edge inward, "
              + "so you can see it shrinking. The original terrain of every square it gives up is "
              + "recorded and handed back when the water returns — a receding pond never "
              + "permanently changes your map. Off: the stock runs down invisibly.");

            list.CheckboxLabeled("A body keeps its last square", ref recedeKeepsLastCell,
                "While a receding body still holds any liquid at all, its last square stays wet, so "
              + "the final dregs can still be drawn instead of sitting invisible until it refills. "
              + "Off: a body gives up a square whenever it cannot pay for it in full, down to nothing.");

            list.CheckboxLabeled("A body keeps the squares that feed a channel", ref recedeSparesOutflow,
                "A receding body gives up the squares touching a dug channel, pump cut or pit last, so a "
              + "pit dug off a pond keeps draining it instead of being cut off with most of the "
              + "water stranded behind the dried inlet. Off: the inlet recedes like any other edge square.");

            list.CheckboxLabeled("Bodies refill", ref refillEnabled,
                "Seepage, rain and the season slowly put liquid back into a limited body, and "
              + "its squares come back in the order it gave them up. A very small seep takes "
              + "multiple seasons. Off: what you spend is gone for good.");

            list.CheckboxLabeled("Pumps and outflows can refill natural ponds", ref pondReturnLegEnabled,
                "A pump pouring, or a hose outflow end, next to a pond or its dried bed puts the water back into that "
              + "pond, half a metre at a time and never past what it held at the start. Off: only dug squares take "
              + "poured water; an outflow over a dried bed spills.");
            list.CheckboxLabeled("Returning water waits for people and buildings", ref refillWaitsForOccupants,
                "A dried pond square does not refill while a pawn stands on it or something is built on it; items "
              + "lying there wash to the nearest dry shore. Off: water comes back regardless.");
            list.CheckboxLabeled("Digging a dried bed takes the square out of its pond", ref dugBedLeavesPondEnabled,
                "A dried pond square you dig becomes yours, and the pond shrinks by what it held. Filling it back in to "
              + "ground level returns it to the pond as dry bed. Off: the old behaviour (a filled-in square came back "
              + "as unpaid pond water and flickered).");
            list.CheckboxLabeled("A drained pond leaves a hollow", ref pondBedHollowEnabled,
                "A pond square that dries out becomes cracked lakebed sunk to the depth the water had: 1 m where it "
              + "was shallow, 2 m where it was deep. A pond with a shallow rim is walked out of; a sheer deep drop holds what "
              + "falls in. A pit whose water stands above the bed's floor runs back into the pond. Refilling re-wets the "
              + "squares in the reverse order they dried, to the exact old shape. Off: a dried square is flat ground. "
              + "Climbing changes at once; squares already dry can keep their current look until they refill.");

            list.CheckboxLabeled("Lakes have their own floors (affects map generation)", ref deepBedsEnabled,
                "Each natural lake gets its own floor when the map is made, by the land around it: on plains most lakes are "
              + "shallow and silted, in hills deeper, in mountains deep and chasm-like, with shelves, trenches and holes down "
              + "there, never a plain crater. A full lake looks the same as ever; the floor shows as it is drawn down, and it "
              + "holds that much water. Applies to lakes the map finds from now on; a lake already found keeps its floor. Off: "
              + "shallow water is 1 m, deep water 2 m.");
            using (Dependent(list, "deepBedMaxDepth", "lakeDepthScale", "lakeFloorRoughness", "lakeShoreShelfMetres", "lakeWayOutMetres"))
            {
                list.Label("Deepest lake floor anywhere: " + RM_Volume.FormatMetres(DeepBedMaxDepth) + " (2 m to "
                    + RM_Volume.FormatMetres(RM_BedMath.MaxBedCeiling) + "; mountain lakes reach 50 m by default, plains about 8 m)");
                deepBedMaxDepth = list.Slider(deepBedMaxDepth, RM_Volume.LevelsPerSquare, RM_BedMath.MaxBedCeiling);
                list.Label("Lake depth: x" + lakeDepthScale.ToString("F2") + " (every lake's depth range and its biome's cap)");
                lakeDepthScale = list.Slider(lakeDepthScale, 0.25f, 3f);
                list.Label("Lake floor roughness: x" + lakeFloorRoughness.ToString("F2") + " (shelves, trenches and holes; 0 = smooth bowls)");
                lakeFloorRoughness = list.Slider(lakeFloorRoughness, 0f, 2f);
                list.Label("Shore shelf: " + (LakeShoreShelfNotches == 0 ? "off, the default (a drained lake is dry to its edge; the shore is 1 m, or 2 m beside deep water)"
                    : RM_Volume.FormatMetres(LakeShoreShelfNotches) + " deep along every lake's edge, so a drained lake leaves a step small animals can take"));
                lakeShoreShelfMetres = list.Slider(lakeShoreShelfMetres, 0f, 2f);
                list.Label("Way out of a drained lake: " + (LakeWayOutNotches == 0 ? "off (a chasm-like lake can strand what falls in)"
                    : "every floor square has a route to land with no step over " + RM_Volume.FormatMetres(LakeWayOutNotches)
                    + " (1 m: people walk out; 0.5 m: small animals too, lakes come out shallower)"));
                lakeWayOutMetres = list.Slider(lakeWayOutMetres, 0f, 4f);
            }
            list.CheckboxLabeled("Ponds shallow out before they turn to mud", ref pondDepthEnabled,
                "A drawn-down pond keeps one flat surface and gets shallower all over: deep water, then chest-deep, then "
              + "shallow, then a thin sheet with the bed showing, then mud by the water's edge, and only after the mud time "
              + "cracked lakebed. Refilling raises the surface everywhere at once. Off: each pond square is full or dry, and "
              + "a pond shrinks from its edges. Takes effect next pulse (ponds already touched are re-laid once).");
            using (Dependent(list, "pondMudDays", "pondStageWritesPerPulse"))
            {
                list.Label("Mud time: " + pondMudDays.ToString("F1") + " day(s) before an exposed pond square cracks");
                pondMudDays = list.Slider(pondMudDays, 0f, 10f);
                list.Label("Pond restages per pulse: " + PondStageWritesPerPulse);
                pondStageWritesPerPulse = list.Slider(pondStageWritesPerPulse, 50f, 2000f);
                list.Label("A cost guard: how many pond squares may change their look in one pulse. A big lake crossing a level "
                         + "catches up over a few pulses; the water itself never lags.");
            }

            list.Label("Largest drainable lake (affects map generation): " + DrainableLakeMaxCells + " squares");
            drainableLakeMaxCells = list.Slider(drainableLakeMaxCells, RM_BedMath.OceanWalkCells, 62500f);
            list.Label("A lake that does not touch the map edge and is no bigger than this has a real stock and can be "
                     + "pumped dry. Bigger, or touching the edge past the size above, it is limitless. "
                     + RM_BedMath.OceanWalkCells + " is the old limit. Applies to lakes the map finds from now on.");

            list.Gap();
            using (Dependent(list, "refillRateMultiplier"))
            {
                list.Label("Refill speed: " + refillRateMultiplier.ToString("F2") + "x");
                refillRateMultiplier = list.Slider(refillRateMultiplier, 0.1f, 5f);
                list.Label("Slow and certain is the intent, not random. At 1x a one-square seep needs "
                         + "the better part of a year to refill what it can support.");
            }

            list.CheckboxLabeled("Rain fills open excavations", ref rainFillsExcavationsEnabled,
                "Rain falls into any excavated square that is NOT roofed. Roof a pit and it stays "
              + "dry in a downpour — that is the point, and it makes roofing a real decision. "
              + "Off: weather never touches a channel.");

            list.Gap();
            using (Dependent(list, "rainFillPerPulse"))
            {
                float perHour = rainFillPerPulse * RM_Volume.MetresPerLevel * RimWorld.GenDate.TicksPerHour / PulseIntervalTicks;
                list.Label("Rain fill speed: " + (perHour * 100f).ToString("0.##") + " cm an hour of steady heavy rain");
                rainFillPerPulse = list.Slider(rainFillPerPulse, 0.001f, 1f);
                list.Label("How fast heavy rain fills an open trench or pit. At the default a 4 m pit takes "
                         + "days of storm to fill to its brim.");
            }
            using (Dependent(list, "rainPocketApproxEnabled"))
            {
                list.CheckboxLabeled("Rain fills each pit as a whole (fast)", ref rainPocketApproxEnabled,
                    "On: rain lands pit by pit while the water levels, and what an open square cannot hold runs into the "
                  + "rest of its pit before any spills over the lip. Cheap on a huge dig. Off: rain lands square by square "
                  + "in the ticks before each pulse, and an open square's surplus spills even when its pit has room.");
            }

            list.CheckboxLabeled("Repair dig data on load", ref excavationLoadRepairEnabled,
                "When a map loads, depth is held to 0-20 m, liquid never exceeds depth, and liquids "
              + "no square uses are dropped from the map's list (one log line says what changed). "
              + "Takes effect the next time a map loads. Off: saves load exactly as stored.");

            list.CheckboxLabeled("Old channels fill back to nearby ground", ref legacyFillFallbackEnabled,
                "A channel dug before FlowWorks recorded what was under it has nothing to restore when "
              + "you fill it in. It gets the commonest ground around it (soil if there is none) instead "
              + "of staying an empty trench. Off: such a square keeps the trench terrain.");

            list.CheckboxLabeled("Spilled liquid fills channels properly", ref legacyFloodViaEngineEnabled,
                "A spill or release that runs into a dug channel fills it the same way a pump does, so the "
              + "channel owns that liquid and it flows on with the rest. Off: a spill never enters a dug "
              + "channel. Spills only ever spread through dug channels (and, rarely, across thin ice over a "
              + "pond), so with this off a spill places almost nothing at all.");

            list.CheckboxLabeled("Map-edge sinks drain", ref edgeSinksEnabled,
                "A channel dug into the strip along the map edge is a drain: liquid reaching it "
              + "leaves the map. It is not destroyed — it goes where an edge-touching lake's "
              + "water comes from. This also lets you dig in that strip at all, which the game "
              + "normally refuses. Off: the edge strip is undiggable again and nothing drains.");

            }

            // ── LIQUID_HEAT_PUSH_1: hot and icy liquid ──────────────────────
            if (Section(list, "Hot and icy liquid", new[] { "liquidHeatPushEnabled", "liquidHeatStrength", "waterBodyTypeFlipFixEnabled" }))
            {
            list.CheckboxLabeled("Boiling and icy liquid warm or chill the room they are in", ref liquidHeatPushEnabled,
                "Boiling water (and any hot liquid) warms the room it stands in, the same way a heater does; icy water "
              + "chills it. A roofed hut over a boiling pool is warm, and a closed pit flooded with a hot liquid becomes "
              + "a heat trap. Outdoors nothing changes: like a heater, the open air takes no heat. A room levels off at "
              + "50 C (hot) or 0 C (icy). Takes effect within a few seconds. Off: liquid never changes the air.");
            using (Dependent(list, "liquidHeatStrength"))
            {
                list.Label("Heat strength: x" + liquidHeatStrength.ToString("F2") + " (applies now)");
                liquidHeatStrength = list.Slider(liquidHeatStrength, 0.25f, 3f);
            }
            list.CheckboxLabeled("Water changing type keeps the game's water-body counts right", ref waterBodyTypeFlipFixEnabled,
                "A fix for a base-game bug. When a water square turns into a different kind of water (fresh to salt, or "
              + "water to one of our liquids), the game keeps counting it in its old pond. Filling in the rest of that "
              + "pond later throws an error and the ground is not changed. On: the square leaves its old pond first. "
              + "Off: the base game's behaviour. Takes effect at once.");

            }

            // ── PHASE 6: fire ───────────────────────────────────────────────
            if (Section(list, "Burning liquid", new[] { "canalFireEnabled", "tossFlameOrderEnabled", "burnDaysPerNotch", "fireFrontSpeedMultiplier", "sourceFireReach", "explosionIgnitesLiquidEnabled", "foamSmothersLiquidFireEnabled", "rainDousesLiquidFireEnabled", "chemfuelInfernoEnabled", "chemfuelIntensity", "chemfuelSpreadSpeed", "chemfuelBurnRate", "chemfuelIgnitionBlastEnabled", "astrofuelDetonationEnabled", "astrofuelBlastScale" }))
            {
            list.CheckboxLabeled("Flammable liquid in channels and ponds can be lit", ref canalFireEnabled,
                "Any fire touching tar (or another burnable liquid) lights it. The fire creeps along the liquid, "
              + "back into the pond or lake that feeds it, and burns for days. Anyone standing in it catches "
              + "fire; anyone trapped down a burning pit always does. Off: liquid never burns.");
            using (Dependent(list, "tossFlameOrderEnabled", "burnDaysPerNotch", "fireFrontSpeedMultiplier", "sourceFireReach", "explosionIgnitesLiquidEnabled", "foamSmothersLiquidFireEnabled", "rainDousesLiquidFireEnabled", "chemfuelInfernoEnabled", "astrofuelDetonationEnabled"))
            {
                list.CheckboxLabeled("Colonists can toss a flame onto a square", ref tossFlameOrderEnabled,
                    "Right-click a channel, pond or spill of something that burns with a colonist selected: they walk to "
                  + "dry ground at its edge, within about five squares, and toss a flame onto it. Off: no such order; "
                  + "liquid lights only from a fire or blast that reaches it.");
                list.Label("Burning liquid goes down " + RM_Volume.FormatMetres(1) + " every " + burnDaysPerNotch.ToString("F1")
                    + " day(s), in a pit or a pond alike");
                burnDaysPerNotch = list.Slider(burnDaysPerNotch, 0.1f, 5f);
                list.Label("A rate, not a timer: 1.5 m of burning liquid lasts about three times this, and a thin sheet "
                  + "burns away in a fraction of it. A pond still outlasts a pit, because the squares that are not "
                  + "burning keep sharing their water with the ones that are; a moat fed from a bigger unburning source "
                  + "can burn indefinitely, and a limitless source burns forever.");
                list.Label("Fire front speed: x" + fireFrontSpeedMultiplier.ToString("F2"));
                fireFrontSpeedMultiplier = list.Slider(fireFrontSpeedMultiplier, 0.25f, 4f);
                list.Label("How far fire walks into a pond from where it enters: " + SourceFireReach + " square(s)");
                sourceFireReach = list.Slider(sourceFireReach, 0f, 30f);
                list.CheckboxLabeled("Explosions light burnable liquid", ref explosionIgnitesLiquidEnabled,
                    "A flame or bomb blast lights tar, oil and the like in every square it reaches, even where no fire "
                  + "is left burning. Off: only an actual fire lights liquid.");
                list.CheckboxLabeled("Firefoam smothers burning liquid", ref foamSmothersLiquidFireEnabled,
                    "Firefoam on a burning square puts it out, and the square cannot relight while the foam lies there. "
                  + "Off: foam does nothing to burning liquid.");
                list.CheckboxLabeled("Rain slowly douses burning liquid", ref rainDousesLiquidFireEnabled,
                    "Rain on an open burning square has a small chance to put it out every second; a downpour clears an "
                  + "open channel in about half an hour, though a square still burning beside it can relight it. "
                  + "Roofed squares are untouched. Off: rain does nothing to burning liquid.");
                list.CheckboxLabeled("Chemfuel and propane burn like gasoline", ref chemfuelInfernoEnabled,
                    "Lit chemfuel or liquid propane in a channel goes up like a moat of gasoline: the fire races along it in seconds, the "
                  + "flames stand tall, the heat is fierce, anything that can burn within a few squares of it catches, and "
                  + "the fuel burns away within a minute. The sliders below set both. Off: both creep and smoulder for days like oil.");
                using (Dependent(list, "chemfuelIntensity", "chemfuelSpreadSpeed", "chemfuelBurnRate", "chemfuelIgnitionBlastEnabled"))
                {
                    list.Label("Chemfuel and propane fire intensity (heat, reach, size of the fires it starts): x" + chemfuelIntensity.ToString("F2"));
                    chemfuelIntensity = list.Slider(chemfuelIntensity, 0.25f, 3f);
                    list.Label("Chemfuel and propane fire spread speed: x" + chemfuelSpreadSpeed.ToString("F2"));
                    chemfuelSpreadSpeed = list.Slider(chemfuelSpreadSpeed, 0.25f, 4f);
                    list.Label("Chemfuel and propane burn-down: half a metre every " + (RM_FuelFireMath.InfernoTicksPerLevelAt(chemfuelBurnRate) / 60f).ToString("F1") + " s");
                    chemfuelBurnRate = list.Slider(chemfuelBurnRate, 0.25f, 4f);
                    list.CheckboxLabeled("Lit chemfuel and propane explode", ref chemfuelIgnitionBlastEnabled,
                        "The moment a pool or channel of chemfuel or liquid propane catches, it goes off once like a stack of chemfuel "
                      + "hit by fire: a flame blast from the lit square that reaches about one square for a splash and up to "
                      + RM_IgnitionBlasts.FullStackRadius.ToString("F1") + " squares for a full stack's worth or more. "
                      + "Fuel joined to a fire already burning does not go off again. Off: it only catches and burns.");
                }
                list.CheckboxLabeled("Astrofuel detonates", ref astrofuelDetonationEnabled,
                    "Lighting astrofuel anywhere sets off the whole connected body at once: a rippling chain of explosions "
                  + "runs through every square in a second or two, throwing back and staggering whoever is near, with a "
                  + "wave of heat, and every drop of it is gone. Off: astrofuel burns like chemfuel instead.");
                using (Dependent(list, "astrofuelBlastScale"))
                {
                    list.Label("Astrofuel blast damage and radius: x" + astrofuelBlastScale.ToString("F2"));
                    astrofuelBlastScale = list.Slider(astrofuelBlastScale, 0.25f, 3f);
                }
            }

            }

            if (Section(list, "Pits and climbing", new[] { "superdeepCaptureEnabled", "superdeepCapturesOwnFaction", "pitStuckAlertEnabled", "pitRainFillAlertEnabled", "ladderRequiredToExitEnabled", "ladderPrisonDoorEnabled", "ladderRaiseLowerEnabled", "pitWidthBodySizeMultiplier", "pitRelativeClimbEnabled", "pitClimbAbilityMultiplier", "pitSlowClimbFactor", "pitRampsEnabled", "pitRampMaxSpan", "pitLadderSlowness", "portableLadderEnabled", "portableLadderMaxLevels", "climbingGearEnabled", "climbingGearSlowness", "pitJumpLandsSafe", "pitTeleportLandsSafe", "pitFreeTravelEnabled", "reachSeesWallsAndCliffs", "pitRescueLadderEnabled", "buildInDugWaterEnabled", "pitFloorCarriesGroundEnabled", "pitEdgeStraddleRefusedEnabled", "pitWalkNormalEnabled" }))
            {
            list.Label("A pit is any dug pocket nothing can climb out of, nothing more: there is no pit building. "
                     + "What holds a creature is the height of the step it must climb against its own size, never the "
                     + "depth alone: a slope it can climb a step at a time never traps it, however deep it goes.");

            list.CheckboxLabeled("Pits can trap whoever falls in", ref superdeepCaptureEnabled,
                "The master switch for pits holding people. Anyone who walks, is pushed or jumps into a pit "
              + "they cannot climb out of takes the fall and stays down there, on the map, standing on the pit floor. "
              + "Which pits hold whom is decided by relative height (the next switch). Off: no pit ever traps anyone; "
              + "a deep hole is only a very slow way across.");

            list.CheckboxLabeled("Your own pit takes your own people", ref superdeepCapturesOwnFaction,
                "Off (the default), a pit never holds your own colonists unless they jump in, so they can "
              + "climb down to work and back out. On, a pit holds anyone, whatever side they are on.");

            list.CheckboxLabeled("Red alert: a colonist stuck in a pit", ref pitStuckAlertEnabled,
                "On (the default), a red alert names any of your colonists held down a pit who cannot reach food or a bed. "
              + "Off: no alert; they may starve quietly.");

            list.CheckboxLabeled("Red alert: rain is filling a pit with someone in it", ref pitRainFillAlertEnabled,
                "On (the default), a red alert names any of your colonists, prisoners, slaves or animals down an open pit "
              + "they will not leave by themselves while rain is filling it. Rain still fills the pit either way. Off: no alert.");

            list.CheckboxLabeled("A ladder is needed to get out", ref ladderRequiredToExitEnabled,
                "On, nobody climbs out of a pit deeper than they can climb without a way out: a lowered ladder "
              + "on its wall, a ramp, a portable ladder, climbing gear or a jump. Raise the ladder and they are "
              + "stranded. Off: a pit still costs the fall, but anyone can walk back out.");

            list.CheckboxLabeled("A ladder works like a prison door", ref ladderPrisonDoorEnabled,
                "On, wild animals never climb a lowered ladder, and prisoners only during a prison break. Hostile people "
              + "climb it too while \"Ladders have no keys\" is on (the default); with that off, trapped enemies stay down. "
              + "Off: any lowered ladder lets anyone climb out.");

            list.CheckboxLabeled("Ladders can be raised and lowered", ref ladderRaiseLowerEnabled,
                "On, each ladder has a Ladder up / Ladder down button. Lowered, people can climb down into the pit "
              + "and back up it, and haulers fetch what lies on the pit floor. Raised, nobody climbs it either way. "
              + "Colonists never move a ladder themselves. Off: every ladder stays lowered and has no button.");

            list.Label("How wide a pit must be to hold a creature (body size multiplier): "
                     + pitWidthBodySizeMultiplier.ToString("F2"), tooltip:
                "A creature is held only if a patch of pit as wide as it is contains its "
              + "square. Width = round(square root of body size x this). At 1.00 a one-square pit holds "
              + "anything under body size 2.25 (a human), a 2x2 pit anything under 6.25, a 3x3 pit "
              + "anything under 12.25. A creature too big for its pit walks out.");
            pitWidthBodySizeMultiplier = list.Slider(pitWidthBodySizeMultiplier, 0.25f, 4f);

            list.CheckboxLabeled("Pits trap by relative height", ref pitRelativeClimbEnabled,
                "On, what traps a creature is the height of the step it must climb, compared with each square's north, "
              + "south, east and west neighbours: a slope it can climb a step at a time never traps it, however deep it "
              + "goes, so a drained pond is walked out of. How tall a step a creature climbs depends on its size: "
              + RM_PocketGrid.BandText() + " Off: any square 2 m or deeper holds whoever falls in, whatever the slope.");
            list.Label("Climb ability (scales creature height): " + pitClimbAbilityMultiplier.ToString("F2"), tooltip:
                "1.00 = the table above. Higher, every creature climbs as if it were taller; lower, shorter.");
            pitClimbAbilityMultiplier = list.Slider(pitClimbAbilityMultiplier, 0.5f, 2f);
            list.Label("Slow climb factor: " + pitSlowClimbFactor.ToString("F1"), tooltip:
                "A creature climbs a step as tall as the most it can manage (1 m for a person) this many times slower "
              + "than a smaller step. 1 = no slower. Walking along one depth, or on a ramp, is never slowed.");
            pitSlowClimbFactor = list.Slider(pitSlowClimbFactor, 1f, 4f);
            list.CheckboxLabeled("Ramps", ref pitRampsEnabled,
                "On, a ramp can be built on a dug square, pointing uphill at a neighbour up to the span below shallower. "
              + "Everyone walks it both ways at normal walking speed, enemies and animals too: a ramp makes a pit escapable. "
              + "Off: ramps are inert and a pit is only left by climbing or a ladder.");
            list.Label("Metres a ramp spans: " + RM_Volume.FormatMetres(pitRampMaxSpan), tooltip:
                "How much shallower the square a ramp faces may be (0.5 to 1.5 m). A deeper drop takes a second ramp, or a ramp then "
              + "a step the creature can climb.");
            pitRampMaxSpan = Mathf.RoundToInt(list.Slider(pitRampMaxSpan, 1f, 3f));
            list.Label("Ladder slowness: " + pitLadderSlowness.ToString("F1"), tooltip:
                "A ladder joins its square to the wall it hangs on (a shallower neighbour), however deep, but each level climbed on it costs this "
              + "many normal climbs, so a ramp is always faster.");
            pitLadderSlowness = list.Slider(pitLadderSlowness, 1f, 4f);
            list.CheckboxLabeled("Portable ladders", ref portableLadderEnabled,
                "On, a light ladder can be built, carried and set against a pit wall that is not too deep (below). It is always down: "
              + "it works like a prison door, as a fixed ladder does, but has no up/down button. Uninstall it to carry it elsewhere. "
              + "Off: a portable ladder reaches nothing (it lies flat), and rescues queue the fixed ladder.");
            list.Label("Portable ladder reach: " + RM_Volume.FormatMetres(portableLadderMaxLevels), tooltip:
                "The deepest drop a portable ladder spans (0.5 m a level). A deeper wall needs the fixed wall ladder.");
            portableLadderMaxLevels = Mathf.RoundToInt(list.Slider(portableLadderMaxLevels, 2f, 12f));
            list.CheckboxLabeled("Climbing gear", ref climbingGearEnabled,
                "On, a pawn wearing climbing gear (ropes, little grappling hooks, climbing claws: a belt/backpack item) climbs up or "
              + "down any pit wall, however deep, slowly, and over unroofed built walls (see Climbing over walls). Off: the gear "
              + "does nothing.");
            list.Label("Climbing gear slowness: " + climbingGearSlowness.ToString("F1"), tooltip:
                "Each level climbed on the gear costs this many normal climbs (a ladder costs the ladder slowness above). Steps the "
              + "pawn could climb without the gear cost what they always did.");
            climbingGearSlowness = list.Slider(climbingGearSlowness, 1f, 6f);
            list.CheckboxLabeled("Jumps land safely in pits", ref pitJumpLandsSafe,
                "On, a deliberate jump (jump packs, longjump, leaping abilities) into a pit lands without a fall, and a jump is "
              + "always a way out. Being thrown (blast knockback) still falls. Off: a jump down a drop taller than the jumper "
              + "climbs falls, as any forced arrival does.");
            list.CheckboxLabeled("Teleports land safely in pits", ref pitTeleportLandsSafe,
                "On, a skip (teleport) into a pit lands without a fall. Off: it falls like any forced arrival.");
            list.CheckboxLabeled("Jumping and floating creatures cross pits", ref pitFreeTravelEnabled,
                "On, creatures that jump or float (marked on their race) go in and out of any pit as flyers do, and none of "
              + "them, flyers included, is hurt by arriving on a pit floor. Off: only a creature airborne at that moment is "
              + "spared a fall; flyers are still never trapped.");
            list.CheckboxLabeled("Reachability sees walls and cliffs together", ref reachSeesWallsAndCliffs,
                "On (default), the game's \"can I get there?\" check judges walls, doors, fences, deep water and pit cliffs on ONE "
              + "map, kept for each kind of walker (opens your doors or not, kept out by fences or not, swims or not), so a pawn is "
              + "never offered a job it can only reach by a route that a wall closes at one end and a cliff at the other (the "
              + "pawn would retry it forever). It rebuilds at most once a second when walls or digging change. Off: walls and "
              + "cliffs judged separately; a wall and a trench that together cut the way can leave pawns retrying a job forever.");
            list.CheckboxLabeled("Rescues queue a ladder", ref pitRescueLadderEnabled,
                "On, when one of your colonists is down in a pit (downed, or stuck) and nobody can climb down to them and back out, "
              + "a ladder job is queued at the nearest pit wall: a spare portable ladder is carried there, else a portable one is "
              + "built, else (too deep) the fixed ladder. Anyone who can climb back out (climbing gear, a big creature) simply "
              + "goes. Off: you place the ladder yourself.");
            list.CheckboxLabeled("Walls and pillars stand in flooded cuts", ref buildInDugWaterEnabled,
                "On, walls, fences and columns can be placed and built on "
              + "a dug square that is already under water, at any depth. Beds, furniture and machines still cannot: the water "
              + "squares are vanilla water, which carries nothing. Natural lakes, rivers and the sea are not dug, so they stay as "
              + "vanilla has them. Suspension bridge towers follow their own rule (Sunken bridges). Off: only sluices, grates, "
              + "ladders and ramps stand in a flooded cut.");
            list.CheckboxLabeled("A dry pit floor carries what its ground carried", ref pitFloorCarriesGroundEnabled,
                "On, a dry dug floor bears what the ground it was dug from bore: dug in soil, sand or packed dirt, it takes "
              + "benches, batteries, coolers, shelves and heavy machines like the ground above; dug in soft sand or marsh, "
              + "only light things, as before the dig. Off: a dug floor bears only light things (walls, beds, tables, lamps).");

            list.CheckboxLabeled("Furniture never hangs over a pit edge", ref pitEdgeStraddleRefusedEnabled,
                "On, a bench, table, shelf or machine of more than one square must stand wholly on the ground or wholly on one "
              + "pit floor: placing or installing it across a pit's edge, or across two floors of different depth, is refused "
              + "with the reason. Ladders, ramps, bridges, covers and sluices are made to meet an edge and are not held to it. "
              + "Off: anything may hang over a pit, as before.");

            list.CheckboxLabeled("Walking along a pit floor is normal speed", ref pitWalkNormalEnabled,
                "Only climbing into or out of a cut is slow (the deeper, the slower; a ladder too); walking around "
              + "inside one, at one depth, is ordinary walking, and dropping into a deep pit is instant. "
              + "Off: every step on dug ground costs its depth.");
            }

            if (Section(list, "Falls, spikes and guardrails", new[] { "fallDamageEnabled", "fallDamageMultiplier", "fallDamagePerMetrePast2", "fallDamageCap", "fallDeathEnabled", "fallDeathFromMetres", "fallDeathCertainMetres", "spikesEnabled", "spikeDamageMultiplier", "spikeMinDropMetres", "pitGuardrailEnabled" }))
            {
            list.CheckboxLabeled("Falling into a pit deals damage", ref fallDamageEnabled,
                "Anyone pushed, thrown or jumping down a drop taller than they can climb takes blunt damage scaled by their "
              + "mass and by the metres fallen: a 2 m fall is the full fall, less for shorter drops, more past 2 m (up to the "
              + "cap below); armour helps. A deep fall can also kill outright (below). Off: the fall is harmless.");
            using (Dependent(list, "fallDamageMultiplier", "fallDamagePerMetrePast2", "fallDamageCap"))
            {
                list.Label("Fall damage multiplier: " + fallDamageMultiplier.ToString("F2"));
                fallDamageMultiplier = list.Slider(fallDamageMultiplier, 0f, 3f);
                list.Label("Each metre past 2 m adds " + fallDamagePerMetrePast2.ToStringPercent() + " of the 2 m fall (7 m: x"
                    + RM_RelativeRulesMath.FallScale(7f, fallDamagePerMetrePast2, fallDamageCap).ToString("0.##") + ")", tooltip:
                    "How much worse a fall gets for every metre past 2 m. Default: 50%. 0 = every fall from 2 m down hurts alike.");
                fallDamagePerMetrePast2 = Mathf.Round(list.Slider(fallDamagePerMetrePast2, 0f, 1.5f) * 20f) / 20f;
                list.Label("Worst fall: x" + fallDamageCap.ToString("0.#") + " the 2 m fall", tooltip:
                    "No fall hurts more than this many 2 m falls, however deep. Default: 4 (reached at 8 m).");
                fallDamageCap = Mathf.Round(list.Slider(fallDamageCap, 1f, 10f) * 2f) / 2f;
                list.CheckboxLabeled("A deep fall can kill", ref fallDeathEnabled,
                    "On (shipped), a fall deeper than the first figure below may kill outright, more likely the deeper it is, "
                  + "and certain at the second. Off: falls only wound.");
                using (Dependent(list, "fallDeathFromMetres", "fallDeathCertainMetres"))
                {
                    list.Label("Falls can kill from " + fallDeathFromMetres.ToString("0.#") + " m; certain at "
                        + fallDeathCertainMetres.ToString("0.#") + " m (12 m: "
                        + RM_RelativeRulesMath.FallDeathChance(12f, fallDeathFromMetres, fallDeathCertainMetres).ToStringPercent() + ")");
                    fallDeathFromMetres = Mathf.Round(list.Slider(fallDeathFromMetres, 2f, 20f) * 2f) / 2f;
                    fallDeathCertainMetres = Mathf.Round(list.Slider(fallDeathCertainMetres, 4f, 60f) * 2f) / 2f;
                }
            }

            list.CheckboxLabeled("Spikes on a pit floor stab whoever drops in", ref spikesEnabled,
                "Spikes can be built on any dug square at the foot of a sheer drop (see below) and stab anyone who falls, "
              + "is pushed or jumps into that square: three Sharp hits through armour, bigger for bigger creatures. Never on "
              + "walking up to the edge or moving along the floor. Off: spikes are harmless.");
            using (Dependent(list, "spikeDamageMultiplier", "spikeMinDropMetres"))
            {
                list.Label("Spike damage multiplier: " + spikeDamageMultiplier.ToString("F2"));
                spikeDamageMultiplier = list.Slider(spikeDamageMultiplier, 0f, 3f);
                list.Label("Spikes need a sheer drop of " + spikeMinDropMetres.ToString("0.0") + " m to a neighbour", tooltip:
                    "Spikes may stand only where some neighbouring square is at least this much higher, at any depth: the "
                  + "floor of a 2 m pit, or a 7 m core under a 4 m ledge. Never on a gentle slope. Default: 2 m.");
                spikeMinDropMetres = Mathf.Round(list.Slider(spikeMinDropMetres, 0.5f, 5f) * 2f) / 2f;
            }

            list.CheckboxLabeled("Guardrails and fences stop falls off a lip", ref pitGuardrailEnabled,
                "A guardrail (Structure tab, built on the lip of a sheer drop) or any fence standing on a lip stops falls over "
              + "its edges: nobody walks off it, and a blast throwing someone over it stops them at the rail. People still walk "
              + "along the lip and climb up past it; jumping in on purpose still works; a concealed pit giving way is not stopped. "
              + "Off: rails and fences stop nothing (the guardrail still stands).");

            }

            if (Section(list, "Pit prisoners, sluice gates and grates", new[] { "superdeepRoomsEnabled", "pitRoomMinDepthMetres", "captureDownEnabled", "pitLipMeleeDeniedEnabled", "wardenFromLipEnabled", "flowDoorsSealedFromPitEnabled" }))
            {
            list.CheckboxLabeled("An enclosed pit is its own room", ref superdeepRoomsEnabled,
                "A dug pocket a person cannot climb out of counts as a room of its own, separate "
              + "from the ground above, so it has its own temperature and can hold prisoners. The hole itself is a prison cell; no prisoner bed is needed. A gentle slope a person can walk "
              + "out of never makes a room. Off: a pit is part of whatever room surrounds it (rooms are rebuilt at once).");
            using (Dependent(list, "pitRoomMinDepthMetres"))
            {
                list.Label(pitRoomMinDepthMetres < 0.25f ? "A pit room may be any depth" : "A pit room's floor is at least "
                    + pitRoomMinDepthMetres.ToString("0.0") + " m down for a person ("
                    + RM_PitRoomMath.RoomDepthMetresFor(pitRoomMinDepthMetres, RM_RelativeRulesMath.HeightMetres(3)).ToString("0.0")
                    + " m for a large creature)", tooltip:
                    "3 m (shipped): deep enough that an athletic person cannot reach up, jump, grab the edge and scramble out. "
                  + "Scaled by body height: a creature twice a person's height needs a pit twice as deep before capture-down holds it. "
                  + "0: any sheer pocket is a pit room. Capture-down and wardens working from the lip follow the same rule.");
                pitRoomMinDepthMetres = Mathf.Round(list.Slider(pitRoomMinDepthMetres, 0f, 8f) * 2f) / 2f;
            }
            using (Dependent(list, "captureDownEnabled"))
            {
                list.CheckboxLabeled("Capture down from the lip", ref captureDownEnabled,
                    "Right-click a trapped person in an enclosed pit: a colonist walks to the edge "
                  + "and takes them prisoner from above, without climbing in. Only someone the pit actually holds "
                  + "(a creature too wide for it is not trapped). Off: no capture-down order.");
            }
            list.CheckboxLabeled("Melee across a pit's edge needs reach", ref pitLipMeleeDeniedEnabled,
                "A creature strikes up or down across a pit's edge only where its own body could climb that step: a person 1 m, "
              + "a muffalo 1.5 m, a thrumbo 2 m. So a large creature can reach down to a small one that cannot reach back. A "
              + "ladder or climbing gear gives no extra reach. Shooting follows its own rule. Off: anyone touching may strike.");
            list.CheckboxLabeled("Wardens and doctors work from the lip", ref wardenFromLipEnabled,
                "Recruiting, converting, enslaving, wearing down, interrogating, tending and bringing food to "
              + "someone in a pit is done from the edge: food is dropped down onto its spot, talk happens "
              + "within speaking distance, tending from a square touching them. Only if no edge square will do "
              + "does the colonist climb down as usual. Off: they always climb down.");

            list.CheckboxLabeled("Grates cannot be opened from inside a pit", ref flowDoorsSealedFromPitEnabled,
                "A pawn held down in a pit cannot open a security grate, even one it could open from outside. "
              + "Off: it opens like an ordinary door for anyone allowed through. (A sluice gate never opens for anyone "
              + "walking at it: a colonist lifts and lowers it from beside it.)");
            }

            if (Section(list, "Drowning, poison, slime and exposure", new[] { "pitDrowningEnabled", "pitDrowningRateMultiplier", "pitDrowningHeadFraction", "pitDrowningLyingFraction", "poisonFillEnabled", "slimeSlipEnabled", "slimeSlipChanceMultiplier", "slimeSlipStunSeconds", "slimeClimbOutSlipFactor", "liquidCoatEnabled", "liquidCoatFadeDays", "pitExposureEnabled", "pitExposureNarrowing", "pitTemperatureCoupling", "pitResistanceLossMultiplier" }))
            {
            list.CheckboxLabeled("Water over the head drowns whoever cannot swim", ref pitDrowningEnabled,
                "Water over a creature's head drowns it (about an hour), in a pit or a lake alike: a puddle in a deep pit drowns "
              + "nobody, and a sheer 1.5 m pocket brimming with water drowns a person who cannot swim. A creature's height goes "
              + "by its size (a rat about 0.5 m, a person 1.75 m, a thrumbo 3.5 m). Lying down, much less water covers the head. "
              + "Nobody drowns standing beside a step it can climb into shallower water. Swimmers keep their heads up until "
              + "exhausted (see Swimming in deep water); nobody swims in oil, slime, tar, propane, boiling water or brine. "
              + "Off: liquid over the head is harmless.");
            using (Dependent(list, "pitDrowningRateMultiplier"))
            {
                list.Label("Drowning speed: x" + pitDrowningRateMultiplier.ToString("F2"));
                pitDrowningRateMultiplier = list.Slider(pitDrowningRateMultiplier, 0.1f, 5f);
            }
            // review day 3: not greyed with drowning off: swimming reads it too (who is swimming and tiring, and where a tired
            // swimmer finds footing).
            list.Label("Head goes under, standing: water over " + pitDrowningHeadFraction.ToStringPercent() + " of the creature's height ("
                + (RM_RelativeRulesMath.HeightMetres(2) * pitDrowningHeadFraction).ToString("0.00") + " m for a person)", tooltip:
                "How deep water must be, as a share of a creature's height, before a standing creature is under: it drowns, or "
              + "swims and tires, and a tired swimmer heads for a square shallower than this. Default: 90%.");
            pitDrowningHeadFraction = Mathf.Round(list.Slider(pitDrowningHeadFraction, 0.5f, 1.5f) * 20f) / 20f;
            using (Dependent(list, "pitDrowningLyingFraction"))
            {
                list.Label("Head goes under, lying down: water over " + pitDrowningLyingFraction.ToStringPercent() + " of its height ("
                    + (RM_RelativeRulesMath.HeightMetres(2) * pitDrowningLyingFraction).ToString("0.00") + " m for a person)", tooltip:
                    "The same for a creature lying down (downed, asleep or in bed). Default: 20%.");
                pitDrowningLyingFraction = Mathf.Round(list.Slider(pitDrowningLyingFraction, 0.05f, 0.6f) * 20f) / 20f;
            }
            list.CheckboxLabeled("Poisonous liquid poisons whoever stands in it", ref poisonFillEnabled,
                "A poison liquid builds up toxins in anyone standing in it, more the fuller the square. "
              + "Toxic resistance helps. Off: poison is just another liquid.");
            list.CheckboxLabeled("Slime is so slippery it is nearly impossible to cross", ref slimeSlipEnabled,
                "Anyone walking through slime in a pit keeps slipping: each slip stops them for a moment and "
              + "says so over their head, and a slip while climbing out slides them back to the start of the climb, so "
              + "getting out takes a long time. Colonists plan routes around slime. Off: slime is just a thick liquid.");
            using (Dependent(list, "slimeSlipChanceMultiplier", "slimeSlipStunSeconds", "slimeClimbOutSlipFactor"))
            {
                list.Label("How often people slip: x" + slimeSlipChanceMultiplier.ToString("F2"));
                slimeSlipChanceMultiplier = list.Slider(slimeSlipChanceMultiplier, 0.1f, 2.5f);
                list.Label("How long a slip stops them: " + slimeSlipStunSeconds.ToString("F1") + " s");
                slimeSlipStunSeconds = list.Slider(slimeSlipStunSeconds, 0.5f, 6f);
                list.Label("Slipping while climbing out: x" + slimeClimbOutSlipFactor.ToString("F1") + " as often");
                slimeClimbOutSlipFactor = list.Slider(slimeClimbOutSlipFactor, 1f, 4f);
            }
            list.CheckboxLabeled("Oil, tar, blood and slime coat whoever wades out of them", ref liquidCoatEnabled,
                "Anyone who comes out of oil, tar, blood or slime carries it as a condition, \"coated in oil\", shown in their "
              + "health and said over their head. Walking into water washes it off, and it wears off by itself after a few "
              + "days. It changes nothing else about them. Off: nobody is coated.");
            using (Dependent(list, "liquidCoatFadeDays"))
            {
                list.Label("A coat wears off by itself after " + liquidCoatFadeDays.ToString("F1") + " days");
                liquidCoatFadeDays = Mathf.Round(list.Slider(liquidCoatFadeDays, 0.5f, 15f) * 2f) / 2f;
            }
            list.CheckboxLabeled("An open pit leaves whoever is in it exposed to the elements", ref pitExposureEnabled,
                "Nobody in an open pit (no roof, no cover) can find shade, shelter or a windbreak: their comfortable "
              + "temperature range narrows, so the game's own heatstroke and hypothermia start sooner. Mild weather does "
              + "nothing. A prisoner loses recruitment resistance only while the heat or cold is actually hurting them, and "
              + "an unroofed pit room tracks outdoor temperature faster. Off: a pit is like open ground.");
            using (Dependent(list, "pitExposureNarrowing", "pitTemperatureCoupling", "pitResistanceLossMultiplier"))
            {
                list.Label("Exposure narrows the comfortable range by " + pitExposureNarrowing.ToString("F0") + " °C each way (default 8)");
                pitExposureNarrowing = Mathf.Round(list.Slider(pitExposureNarrowing, 0f, 15f));
                list.Label("Pit temperature coupling: x" + pitTemperatureCoupling.ToString("F1"));
                pitTemperatureCoupling = list.Slider(pitTemperatureCoupling, 1f, 6f);
                list.Label("Resistance loss rate: x" + pitResistanceLossMultiplier.ToString("F2"));
                pitResistanceLossMultiplier = list.Slider(pitResistanceLossMultiplier, 0f, 4f);
            }

            }

            if (Section(list, "Concealed pits", new[] { "blastsBreakPitCovers", "trapTriggerEnabled", "trapSensitivityMultiplier" }))
            {
            list.CheckboxLabeled("Blasts break concealed pits", ref blastsBreakPitCovers,
                "A bomb, grenade, mortar or fire blast that reaches a concealed pit breaks its whole lid, and anyone on it "
              + "falls in. EMP, smoke and stun blasts do not. Off: only weight springs a concealed pit.");

            list.CheckboxLabeled("Concealed pits give way under enough weight", ref trapTriggerEnabled,
                "A concealed pit drops whoever stands on it once their combined mass passes "
              + "its lid's rating. Off: concealed pits never give way on their own.");
            using (Dependent(list, "trapSensitivityMultiplier"))
            {
                list.Label("Cover sensitivity multiplier: " + trapSensitivityMultiplier.ToString("F2"));
                trapSensitivityMultiplier = list.Slider(trapSensitivityMultiplier, 0.25f, 3f);
            }

            }

            if (Section(list, "Shooting at pits and trench cover", new[] { "superdeepShootingRuleEnabled", "shootingCliffMetres", "trenchCoverEnabled", "trenchCoverStrength", "trenchCoverCap", "trenchAiAvoidsCages" }))
            {
            list.CheckboxLabeled("A cliff edge limits who can shoot whom", ref superdeepShootingRuleEnabled,
                "No shot crosses a cliff edge: across a sheer rise of the height below or more, whoever is down "
              + "can only shoot whoever stands right at the edge above, and whoever is up can only shoot down from the "
              + "edge. Two people on the floor of one big pit, or on the ground on either side of a pit, fight normally. "
              + "It is a restriction only: it never changes accuracy or sight (trench cover is its own setting below). "
              + "Off: no shot is blocked by a cliff edge.");
            using (Dependent(list, "shootingCliffMetres"))
            {
                list.Label("A cliff is a rise of " + shootingCliffMetres.ToString("0.0") + " m or more", tooltip:
                    "How much higher the ground between two shooters must stand than the lower of them before it blocks the "
                  + "shot. Default: 2 m, more than a person's height.");
                shootingCliffMetres = Mathf.Round(list.Slider(shootingCliffMetres, 0.5f, 5f) * 2f) / 2f;
            }

            list.CheckboxLabeled("Dug ground gives cover", ref trenchCoverEnabled,
                "A pawn standing in a dug pit, wet or dry, is covered by the wall facing the shooter, like a "
              + "sandbag, more the deeper the trench. A shot along the trench gets no cover; a shooter on the lip sees "
              + "past it. No cover from explosions. Off: depth never affects shooting except the cliff rule above.");
            using (Dependent(list, "trenchCoverStrength"))
            {
                list.Label("Trench cover strength: " + trenchCoverStrength.ToString("F2"), tooltip:
                    "At 1.0 a waist-deep trench blocks a bit less than sandbags; chest-deep a bit more.");
                trenchCoverStrength = Mathf.Round(list.Slider(trenchCoverStrength, 0.25f, 1.5f) * 20f) / 20f;
            }
            using (Dependent(list, "trenchCoverCap"))
            {
                list.Label("Most cover from a trench plus sandbags: " + trenchCoverCap.ToStringPercent(), tooltip:
                    "Caps the combined block chance when a trench wall and vanilla cover stack. Never lowers vanilla cover.");
                trenchCoverCap = Mathf.Round(list.Slider(trenchCoverCap, 0.5f, 1f) * 20f) / 20f;
            }
            using (Dependent(list, "trenchAiAvoidsCages"))
            {
                list.CheckboxLabeled("Raiders won't pick a foxhole they can't climb out of", ref trenchAiAvoidsCages,
                    "A raider choosing where to fire from skips a square in a pit it could not climb back out of. "
                  + "Off: raiders may jump into a sheer trench for its cover and be held there.");
            }

            }

            if (Section(list, "How cuts and liquids look", new[] { "pitDepthDrawOffsetEnabled", "pitSinkPerLevel", "excavationWallFacesEnabled", "excavationWallMaterialEnabled", "pitOutlineEnabled", "pitSteppedReliefEnabled", "pitScorchEnabled", "pitScorchFadeDays", "pitLipOcclusionEnabled", "pitSinkClampEnabled", "pitHidesShadowEnabled", "pitLipOcclusion", "pitLipOccupantCutEnabled", "pitLipOccupantCutWidth", "liquidSurfaceMotionEnabled", "liquidWakesEnabled", "liquidLooksEnabled", "liquidBubblesEnabled", "liquidBubbleDensity", "liquidSeeThroughEnabled", "pitSubmergeCutEnabled", "underLiquidDeepOpacity", "underLiquidShallowOpacity", "underLiquidFullMetres", "underLiquidDarken", "pitThingShadowAlpha", "pitWaterWetGroundEnabled", "waterBasedDampOnlyEnabled", "pitWaterRippleLightEnabled", "pitWaterRippleLight" }))
            {
            list.CheckboxLabeled("Pawns sink into dug channels and rise out of them", ref pitDepthDrawOffsetEnabled,
                "A pawn standing in a dug square is drawn lower the deeper the square, and rises smoothly as it "
              + "walks out, so every depth reads at a glance. Drawing only: it changes nothing about "
              + "movement, sight or shooting. Off: pawns are drawn at ground level everywhere.");
            using (Dependent(list, "pitSinkPerLevel"))
            {
                list.Label("Sink per metre of depth (squares): " + (pitSinkPerLevel * 2f).ToString("F2")
                  + "  (at 4 m: " + (pitSinkPerLevel * 8f).ToString("F2") + ")");
                pitSinkPerLevel = list.Slider(pitSinkPerLevel, 0.05f, 0.5f);
            }

            list.CheckboxLabeled("Dug squares show their walls", ref excavationWallFacesEnabled,
                "Every cut draws the faces of its banks the way you would see them from above and to the south: the far "
              + "(north) bank's face is a band that grows taller and darker the deeper the cut, and the side banks show "
              + "as narrow faces. Liquid standing in a cut covers the foot of its walls. Drawing only. Off: a dug square "
              + "shows only its ground.");
            using (Dependent(list, "excavationWallMaterialEnabled"))
            {
                list.CheckboxLabeled("  Walls look like the ground they are cut through", ref excavationWallMaterialEnabled,
                    "A cut's walls are drawn the way the game draws its own walls from above: a lit face with a dark rim, "
                  + "made of the ground beside it, earth beside soil and that rock's stone beside rock. A cut deep enough "
                  + "to hold a person shows a wall-height face, the deepest cut a taller one. Drawing only. Off: the plain "
                  + "earth-coloured band.");
            }
            using (Dependent(list, "pitOutlineEnabled"))
            {
                list.CheckboxLabeled("  Cuts are outlined, darkest along the near edge", ref pitOutlineEnabled,
                    "Every cut gets a closed dark outline so you can see where it is: a thin line on the far and side "
                  + "banks and a heavy dark lining on the near (south) edge that grows with depth. Shows even when "
                  + "liquid fills the cut. Drawing only.");
            }
            using (Dependent(list, "pitSteppedReliefEnabled"))
            {
                list.CheckboxLabeled("  Pit relief: shadows and depth shading", ref pitSteppedReliefEnabled,
                    "Each floor of a pit is darker the deeper it is, the walls take the light of a sun from the north-west and "
                  + "cast shadows onto the floor below, and where a pit steps down inside itself the inner cliff stops part "
                  + "way down the side walls, at the upper floor's depth. Drawing only. Off: every face is lit alike and "
                  + "stops growing at 2.5 m.");
            }
            list.CheckboxLabeled("A cut that burned dry looks scorched", ref pitScorchEnabled,
                "After a liquid fire burns a cut dry, it stays an empty pit with charred walls, an ash floor and a scorch "
              + "ring round the rim, until it is refilled or filled in, or the scorch fades. Drawing only. Off: a burned "
              + "cut looks like any other.");
            using (Dependent(list, "pitScorchFadeDays"))
            {
                list.Label("Scorch fades after (days, 0 = never): " + pitScorchFadeDays.ToString("F0") + "  (rain on it: three times as fast)");
                pitScorchFadeDays = Mathf.Round(list.Slider(pitScorchFadeDays, 0f, 60f));
            }
            using (Dependent(list, "pitLipOcclusionEnabled", "pitSinkClampEnabled", "pitHidesShadowEnabled"))
            {
                list.CheckboxLabeled("The near edge of a cut hides whoever stands deep in it", ref pitLipOcclusionEnabled,
                    "Seen from above and to the south, the near bank is in front of a pawn standing deep in a cut, so the "
                  + "part of them below its edge is hidden behind it. Drawing only.");
                list.CheckboxLabeled("Hold a deep pawn inside the cut's near edge", ref pitSinkClampEnabled,
                    "Stops a big sprite from drawing outside the cut on the south side, but also caps how far everyone sinks on that row. On by default. Drawing only.");
                list.CheckboxLabeled("No ground shadow under someone down in a cut", ref pitHidesShadowEnabled,
                    "A person or animal standing in a cut has no shadow drawn on the ground under them, so it cannot "
                  + "show through the near bank. Drawing only. Off: the game's usual shadow.");
                using (Dependent(list, "pitLipOcclusion", "pitLipOccupantCutEnabled"))
                {
                    list.Label("How much it hides: " + pitLipOcclusion.ToStringPercent() + "  (100% = completely; less leaves a faint outline)");
                    pitLipOcclusion = list.Slider(pitLipOcclusion, 0.5f, 1f);
                    list.CheckboxLabeled("Keep whoever is in the cut visible", ref pitLipOccupantCutEnabled,
                        "Cuts a window through the near edge's cover where someone stands, at every depth, so they can always be found. "
                      + "The cover still hides their sides. Drawing only. Off: the cover hides them as above.");
                    using (Dependent(list, "pitLipOccupantCutWidth"))
                    {
                        list.Label("Window width: " + pitLipOccupantCutWidth.ToString("0.0") + " squares");
                        pitLipOccupantCutWidth = list.Slider(pitLipOccupantCutWidth, 0.5f, 2.5f);
                    }
                }
            }
            list.CheckboxLabeled("Extra sheen on liquids that have one", ref liquidSurfaceMotionEnabled,
                "A drifting film drawn over the few liquids whose look asks for one (oil's rainbow sheen). "
              + "Drawing only. Off: no film.");
            list.CheckboxLabeled("Wakes behind anything wading", ref liquidWakesEnabled,
                "A V of ripples behind anything walking through a liquid in a cut, as strong as the liquid is thin: "
              + "water ripples clearly, slime and blood less, tar and oil barely stir. Drawing only.");
            list.CheckboxLabeled("Each liquid has its own surface", ref liquidLooksEnabled,
                "Water looks and moves like the game's own shallow water (tinted for brine, toxic or acid water, "
              + "steaming when boiling); tar, oil and slime are thick dark liquids that slowly creep and shine. "
              + "Each liquid's look is part of its definition. Drawing only. Off: every liquid is a flat tinted water.");
            list.CheckboxLabeled("Acid, slime and boiling liquid bubble", ref liquidBubblesEnabled,
                "Bubbles rise and pop on the liquids that have them: lightly on slime, steadily on acid, hard on "
              + "boiling water. Drawing only. Off: no bubbles.");
            using (Dependent(list, "liquidBubbleDensity"))
            {
                list.Label("How many bubbles: x" + liquidBubbleDensity.ToString("F1"));
                liquidBubbleDensity = Mathf.Round(list.Slider(liquidBubbleDensity, 0.2f, 3f) * 10f) / 10f;
            }
            list.CheckboxLabeled("See the floor and walls of a cut through clear liquid", ref liquidSeeThroughEnabled,
                "Water and other clear liquids standing in a cut let its floor and drowned walls show through, "
              + "fainter the deeper it is. Tar, oil, slime and blood stay opaque. Drawing only. Off: the liquid "
              + "surface hides the cut below it.");
            list.CheckboxLabeled("Liquid in a cut covers what stands in it", ref pitSubmergeCutEnabled,
                "Ladders, the pit ramp, gates, spike stakes, items, packed furniture and the swale in a cut that holds "
              + "liquid are drawn as they are above its surface and seen through it below, fainter the deeper "
              + "(clear liquids) or hidden (tar, oil, blood). A hung ladder meets the liquid where its wall does. "
              + "Drawing only. Off: they draw whole over the liquid.");
            using (Dependent(list, "underLiquidDeepOpacity", "underLiquidShallowOpacity", "underLiquidFullMetres", "underLiquidDarken", "pitThingShadowAlpha"))
            {
                list.Label("Tint strength: most a clear liquid hides, at its full depth: " + underLiquidDeepOpacity.ToStringPercent()
                    + " (shipped " + RM_UnderLiquid.DefaultDeepOpacity.ToStringPercent() + ")");
                underLiquidDeepOpacity = Mathf.Round(list.Slider(underLiquidDeepOpacity, 0.1f, 1f) * 20f) / 20f;
                list.Label("Tint strength of shallow liquid: least a clear liquid hides once it covers a thing: "
                    + underLiquidShallowOpacity.ToStringPercent() + " (shipped " + RM_UnderLiquid.DefaultShallowOpacity.ToStringPercent()
                    + "; never more than the strength above)");
                underLiquidShallowOpacity = Mathf.Round(list.Slider(underLiquidShallowOpacity, 0f, 0.8f) * 20f) / 20f;
                list.Label("Depth at which fresh water's tint is full: " + underLiquidFullMetres.ToString("0.0") + " m (shipped "
                    + RM_UnderLiquid.DefaultFullMetres.ToString("0.0") + " m; murkier liquids sooner)");
                underLiquidFullMetres = Mathf.Round(list.Slider(underLiquidFullMetres, 1f, 10f) * 2f) / 2f;
                list.Label("How dark a clear liquid's colour is: " + underLiquidDarken.ToStringPercent()
                    + " (shipped " + RM_UnderLiquid.DefaultDarken.ToStringPercent() + ")");
                underLiquidDarken = Mathf.Round(list.Slider(underLiquidDarken, 0f, 0.8f) * 20f) / 20f;
                list.Label("Shadow of a thing standing in a pit, on its floor: " + pitThingShadowAlpha.ToStringPercent()
                    + " (shipped " + RM_UnderLiquid.DefaultThingShadowAlpha.ToStringPercent() + ")");
                pitThingShadowAlpha = Mathf.Round(list.Slider(pitThingShadowAlpha, 0f, 0.8f) * 20f) / 20f;
            }
            list.CheckboxLabeled("Wet ground under and beside water in a cut", ref pitWaterWetGroundEnabled,
                "The floor and walls under the water are darker than dry ground, a dark wet band runs along the ground "
              + "just above the water, and a thin pale line marks where the water meets a wall. Drawing only. Off: the "
              + "ground under the water keeps its dry colour, with no band and no line.");
            list.CheckboxLabeled("Only water-based liquids dampen the ground", ref waterBasedDampOnlyEnabled,
                "Water, the coloured, salt, acid, icy and boiling waters, the slimes and blood leave a darker damp band "
              + "round a cut that holds them and damp ground where they spill. Oil, tar, chemfuel, astrofuel and propane "
              + "leave the ground dry. The readout of a pit, a wet square and a tank says \"Dampens the ground\" or "
              + "\"Does not soak into the ground\". Drawing and text only. Off: every liquid dampens the ground alike, "
              + "and the line is not shown.");
            list.CheckboxLabeled("Ripple light on clear water in a cut", ref pitWaterRippleLightEnabled,
                "A net of thin light lines drifts over clear water in a cut, strong in the shallows and gone by about 2 m, "
              + "so even ankle-deep water reads as water. It lights the water, never what stands in it. Drawing only. "
              + "Off: the water's surface is still.");
            using (Dependent(list, "pitWaterRippleLight"))
            {
                list.Label("Ripple light strength: " + pitWaterRippleLight.ToStringPercent() + " (shipped "
                    + RM_UnderLiquid.DefaultRipplePeak.ToStringPercent() + ")");
                pitWaterRippleLight = Mathf.Round(list.Slider(pitWaterRippleLight, 0.02f, 0.4f) * 50f) / 50f;
            }
            }

            if (Section(list, "Bottles, buckets, barrels: fill, use, wash", new[] { "bottleLoopEnabled", "bottleDirtyStageEnabled", "bottleRevertEnabled" }))
            {
            list.Label("An empty container filled at a matching liquid's shore becomes a filled one; "
                     + "drinking or otherwise using one leaves a container behind to deal with. Buckets "
                     + "hold " + RM_Volume.FormatLitres(15) + " (ten bottles), barrels " + RM_Volume.FormatLitres(208) + " — same chain, same labour. "
                     + "Containers are loot, not free.");

            list.CheckboxLabeled("Container fill/wash labour", ref bottleLoopEnabled,
                "Colonists automatically carry an empty bottle, bucket or barrel to a matching liquid's "
              + "edge to fill it, and a dirty one to fresh water to wash it — no order needed, the same "
              + "way an empty fuel tank is a standing invitation to refuel. Off: containers still fill "
              + "and empty by hand if you carry and drink them yourself, but nothing does the fetching "
              + "for you.");

            list.CheckboxLabeled("Using a container leaves it dirty", ref bottleDirtyStageEnabled,
                "Drinking a filled bottle or bucket leaves a dirty one that needs washing before it can "
              + "be filled again. Off: drinking returns a clean empty "
              + "container directly and no dirty ones are minted; any a save already holds are still "
              + "washable. Barrels are the bulk trade good and are never drunk from directly.");

            list.CheckboxLabeled("Bottled boiling or icy water returns to normal", ref bottleRevertEnabled,
                "A bottle, bucket or barrel filled with boiling water cools to fresh water, and one filled with "
              + "icy water warms to it, after a while (each liquid's own timer — about an hour for boiling, two for "
              + "icy). Off: bottled liquid keeps the state it was filled in.");

            }

            if (Section(list, "Tanks, pumps, pipes and hoses", new[] { "tankLoopEnabled", "tankCapacityMultiplier", "liquidPumpEnabled", "pumpRateEnabled" }))
            {
            list.Label("A patched-together scavenger tank: a big fixed store of ONE liquid at a "
                     + "time, filled by pouring a container in and drained by filling a container "
                     + "from it. The same fetch-labour pattern as the fill/wash loop above.");

            list.CheckboxLabeled("Tank pour/draw labour", ref tankLoopEnabled,
                "Colonists automatically carry a filled container to a tank set to Fill, and an empty "
              + "container to a Store, Empty or Dump tank holding enough to fill it — no order needed. "
              + "To pour bottles into an ordinary Store tank, order it (right-click a bottle). A bottle is "
              + "never filled from a Fill tank, so nothing is poured in and drawn straight back out. Off: a tank already built keeps whatever it holds and can still be worked "
              + "by hand-carrying, but nothing fetches for you.");

            list.Gap();
            list.Label("Tank capacity: x" + tankCapacityMultiplier.ToString("F2") + "  (one tank square "
                     + RM_Volume.FormatUnits(RM_Volume.TankCapacity(1, false, tankCapacityMultiplier)) + ", a tall square twice that, an extra-tall four times)");
            tankCapacityMultiplier = list.Slider(tankCapacityMultiplier, 0.2f, 5f);
            list.Label("Scales every tank's capacity (at 1x a tank square holds one deep pit square, "
                     + RM_Volume.FormatUnits(RM_Volume.UnitsPerSquare) + ": the 2x2 liquid tank 16,000 litres, the tall tank and cargo tank 32,000, the extra-tall cargo tank 64,000). Any value but 1x "
                     + "breaks one tank square = one pit square. Raise it for a colony that wants to stockpile.");

            list.CheckboxLabeled("Liquid pumps run", ref liquidPumpEnabled,
                "A powered pump either draws liquid from the pond, lake or dug channel it reaches into a tank on its "
              + "line (touching it or on a hose run to it), or pours that tank into a dug channel it reaches — one channel level (1,000 litres, "
              + "a cubic metre) every few seconds. A pond it draws from runs down like any other use. Off: pumps sit idle "
              + "and draw no power.");

            list.CheckboxLabeled("Pump rate and lift", ref pumpRateEnabled,
                "A pump moves a set amount each cycle, shared among the outlets it feeds: the small pump one channel level, "
              + "a Kludged pumping station 8, a Refurbished one 16. A sprinkler due to spray is served first; the outlets share "
              + "the rest. A pump lifts only from water within its reach below ground: the small pump 8 m, a pumping station "
              + "20 m (the deepest dig). Off: every pump draws from any depth and sprinklers need only a working pump.");

            }

            Block(list, "Pipes, stills and found works (universal pipes, adapters, ruined works)", Machinery.RM_MachinerySettings.DoSettingsSection);
            Block(list, "Hoses (and the tank Job button)", Hose.RM_HoseSettings.DoSettingsSection);
            Block(list, "Liquid kits (what biome kits borrow: baths, reactions, hot floods, residue)", Machinery.Kits.RM_KitSettings.DoSettingsSection);

            if (Section(list, "Drilling and bleed wells", new[] { "liquidDrillingEnabled", "drillYieldChanceMultiplier", "drillUnitsPerCycle" }))
            {
            list.Label("Some maps sit on a liquid you never see "
                     + "the surface of. A drill (powered) or a bleed well (hand-worked, smaller) pours "
                     + "whatever a subsurface survey found into a dug channel at its outlet, "
                     + "drawing down a fixed reserve that never refills. Every map is surveyed "
                     + "once, quietly, whether or not you ever build one.");

            list.CheckboxLabeled("Drilling and bleed wells", ref liquidDrillingEnabled,
                "Master switch for the whole route. Off: a built drill or bleed well sits there inert, "
              + "consuming no power and producing nothing — the underlying survey still runs so "
              + "flipping this back on does not need a new game.");

            list.Gap();
            list.Label("How often a map has anything down there: " + drillYieldChanceMultiplier.ToString("F2") + "x");
            drillYieldChanceMultiplier = list.Slider(drillYieldChanceMultiplier, 0.1f, 3f);
            list.Label("Scales every biome's own odds of yielding a drillable liquid at all. "
                     + "1x is what the biome was authored with; raise it to make 'the right "
                     + "maps' common, lower it to make a real find rare. Rolled once when a map is "
                     + "first surveyed (new maps only); a map you already have keeps its answer.");

            list.Gap();
            using (Dependent(list, "drillUnitsPerCycle"))
            {
                list.Label("Extraction rate: " + RM_Volume.FormatLitres(Mathf.RoundToInt(DrillUnitsPerCycle * RM_Volume.LitresPerNotch)) + " per cycle");
                drillUnitsPerCycle = list.Slider(drillUnitsPerCycle, 0.1f, 6f);
                list.Label("How much a drill (or a slower bleed well, scaled down per building) can pull "
                         + "from the ground every few seconds (250 ticks) once its outlet has room to take it. "
                         + "The reserve it draws from is finite and never comes back.");
            }

            }

            if (Section(list, "Typed bodies of water", new[] { "typedLiquidShoresEnabled" }))
            {
            list.Label("Some named seas and lakes on the planet are made of something other "
                     + "than plain water — brine, boiling water, liquid propane. Landing on "
                     + "one finds that liquid underfoot instead of generic blue water. Water "
                     + "that has not been given a type is untouched, and always was.");

            list.CheckboxLabeled("Landing repaints typed water  (affects newly generated maps)",
                ref typedLiquidShoresEnabled,
                "On: a map generated on a tile belonging to a typed body has its lake and sea "
              + "water repainted to that body's own liquid. Rivers are never repainted — a "
              + "river feeding a brine sea is still fresh — and neither is shore sand. Off: "
              + "every map generates exactly as it would without this mod. Either way, a map "
              + "you have already generated keeps the terrain it was generated with.");

            }

            // ── CRACKEDLANDS_MECHANICS_BUILD_1 §1 — the swale ─────────────
            if (Section(list, "Swales", new[] { "swaleEnabled", "swaleRateMultiplier" }))
            {
            list.CheckboxLabeled("A watered swale enriches the ground around it", ref swaleEnabled,
                "On: a swale laid in a dug channel, while its own square carries water (a fill, a flood "
              + "or a natural source), slowly turns the ground within two squares one step richer — "
              + "sand to soil to rich soil, never past rich soil, never while dry. Off: a built "
              + "swale does nothing; ground it already improved stays improved.");
            using (Dependent(list, "swaleRateMultiplier"))
            {
                list.Label("Swale pace: " + SwaleRateMultiplier.ToString("F2") + "x  (1x = one step per fed day)");
                swaleRateMultiplier = list.Slider(swaleRateMultiplier, 0.1f, 10f);
            }

            }

            // ── Rivers (River Works, merged 2026-10-05) ───────────────────
            Block(list, "Rivers", Rivers.RM_RiversSettingsWindow.DoSettingsSection);
            Block(list, "River colours (planet map)", RiverColors.RM_RiverColorsSettings.DoSettingsSection);
            Block(list, "Rivers carry minerals (sluice box, panning)", Quarry.RM_QuarrySettings.DoSettingsSection);
            Block(list, "Map controls (flow source, sink, meter, level holder, timer, map-edge setter, current painter, thermostat)", MapControls.RM_MapControlSettings.DoSettingsSection);
            Block(list, "Thirst", Thirst.RM_ThirstSettings.DoSettingsSection);
            Block(list, "Sprinklers", Sprinklers.RM_SprinklerSettings.DoSettingsSection);
            Block(list, "Canal overflow", Sheet.RM_SheetSettings.DoSettingsSection);
            Block(list, "Suspension bridges", Pits.RM_SuspensionSettings.DoSettingsSection);
            Block(list, "Climbing over walls", RM_WallClimbSettings.DoSettingsSection);
            Block(list, "Geysers in pits", RM_GeyserPitSettings.DoSettingsSection);
            Block(list, "Raiders against trenches", RM_RaiderTrenchSettings.DoSettingsSection);
            Block(list, "Ladders: no keys", RM_LadderParitySettings.DoSettingsSection);
            Block(list, "Drawbridges", Pits.RM_DrawbridgeSettings.DoSettingsSection);
            Block(list, "Swimming in deep water", Swimming.RM_SwimSettings.DoSettingsSection);
            Block(list, "Fish, fishing zones and water plants in ponds that rise and fall", RM_WaterMendSettings.DoSettingsSection);
            }
            catch (System.Exception ex)
            {
                // FLOWWORKS_SETTINGS_MEND_EMPTY_BELOW_RESET: a throw part-way through this one long draw left the screen blank below
                // "Reset all" with no readable cause (the log message cap hides it). Say what threw, inside the window.
                drawFailure = ex;
                Verse.Log.ErrorOnce("FlowWorks settings screen failed to draw: " + ex, 1594425345);
            }
            finally
            {
                RM_SettingsSearchIndex.End();
                GUI.color = Color.white;
                Text.Font = GameFont.Small;
                Text.Anchor = TextAnchor.UpperLeft;
            }
            if (drawFailure == null && !string.IsNullOrWhiteSpace(searchQuery) && searchHits == 0)
                list.Label("No setting matches \"" + searchQuery.Trim() + "\".");
            if (drawFailure != null)
            {
                list.Gap();
                list.Label("This settings screen failed to draw below this line: " + drawFailure.GetType().Name + ": " + drawFailure.Message
                    + (drawFailure.StackTrace == null ? "" : "  at " + drawFailure.StackTrace.Split('\n')[0].Trim()));
            }
            else
            {
                lastListHeight = list.CurHeight;
            }
            list.End();
            Widgets.EndScrollView();
            // After drawing: a checkbox, slider or section reset changed in this frame.
            ApplyChangedSettings();
        }

        // Settings whose change must rebuild or redraw something, as last applied. Compared against the live fields at the
        // start and end of every frame of this window, so EVERY route that changes one is caught: its own control, a section
        // reset, the confirmed Reset-all (whose dialog callback runs outside this window's frame, which per-frame snapshots
        // taken around Section() missed: review 2026-10-14), PatchApplier.ReforceOff, or a bridge settings write. Session-wide
        // on purpose: these mirror the session-wide settings themselves, not any game's state.
        private static bool appliedKnown;
        private static float appliedRoomMin = -1f;
        private static bool appliedHollow, appliedClimb, appliedRamps, appliedRooms, appliedWalls, appliedMat, appliedOutline,
            appliedScorch, appliedLooks, appliedSee, appliedPortable, appliedSubmerge, appliedWetGround = true, appliedRelief = true;
        private static float appliedClimbMul, appliedDeepOpacity, appliedShallowOpacity, appliedFullMetres, appliedDarken, appliedThingShadow;

        /// <summary>RM_UnderLiquid is Verse-free (the SelfTest compiles it): the law's setting numbers are pushed into it.</summary>
        public static void PushUnderLiquid()
        {
            RM_UnderLiquid.DeepOpacity = underLiquidDeepOpacity;
            RM_UnderLiquid.ShallowOpacity = underLiquidShallowOpacity;
            RM_UnderLiquid.FullMetres = underLiquidFullMetres;
            RM_UnderLiquid.Darken = underLiquidDarken;
            RM_UnderLiquid.ThingShadowAlpha = pitThingShadowAlpha;
            RM_UnderLiquid.WetGround = pitWaterWetGroundEnabled;
            RM_UnderLiquid.Relief = excavationWallFacesEnabled && pitSteppedReliefEnabled;
            RM_UnderLiquid.RipplePeak = pitWaterRippleLightEnabled ? pitWaterRippleLight : 0f;
        }
        private static int appliedRampSpan, appliedPortableReach;

        private static void ApplyChangedSettings()
        {
            if (appliedKnown)
            {
                bool hollow = appliedHollow != pondBedHollowEnabled;
                if (hollow || appliedClimb != pitRelativeClimbEnabled || appliedClimbMul != pitClimbAbilityMultiplier
                    || appliedRamps != pitRampsEnabled || appliedRampSpan != pitRampMaxSpan
                    || appliedPortable != portableLadderEnabled || appliedPortableReach != portableLadderMaxLevels)
                {
                    RM_PocketGrid.SettingsChanged();
                }
                if (hollow && Current.Game != null)
                {
                    // the climb depth changed under every dry bed: redraw the wall faces and sinks too
                    foreach (Map m in Find.Maps)
                    {
                        m.mapDrawer.WholeMapChanged(RimWorld.MapMeshFlagDefOf.Terrain);
                    }
                }
                if (appliedRooms != superdeepRoomsEnabled || appliedRoomMin != pitRoomMinDepthMetres)
                {
                    RM_PitRooms.RebuildAllMaps();
                }
                if (appliedWalls != excavationWallFacesEnabled || appliedMat != excavationWallMaterialEnabled
                    || appliedScorch != pitScorchEnabled || appliedOutline != pitOutlineEnabled || appliedSee != liquidSeeThroughEnabled)
                {
                    SectionLayer_RMExcavationWalls.RedrawAll();
                }
                PushUnderLiquid();
                bool lawMoved = appliedDeepOpacity != underLiquidDeepOpacity || appliedShallowOpacity != underLiquidShallowOpacity
                    || appliedFullMetres != underLiquidFullMetres
                    || appliedDarken != underLiquidDarken
                    || appliedThingShadow != pitThingShadowAlpha
                    || appliedWetGround != pitWaterWetGroundEnabled
                    || appliedRelief != pitSteppedReliefEnabled;
                if (lawMoved)
                {
                    SectionLayer_RMExcavationWalls.RedrawAll();
                }
                if ((appliedSubmerge != pitSubmergeCutEnabled || lawMoved) && Current.Game != null)
                {
                    foreach (Map m in Find.Maps)
                    {
                        m.mapDrawer.WholeMapChanged(RimWorld.MapMeshFlagDefOf.Buildings);
                        m.mapDrawer.WholeMapChanged(RimWorld.MapMeshFlagDefOf.Things);
                    }
                }
                if (appliedLooks != liquidLooksEnabled)
                {
                    if (liquidLooksEnabled) RM_LiquidLooks.ApplyAll(); else RM_LiquidLooks.RevertAll();
                }
            }
            appliedKnown = true;
            appliedHollow = pondBedHollowEnabled;
            appliedClimb = pitRelativeClimbEnabled;
            appliedClimbMul = pitClimbAbilityMultiplier;
            appliedRamps = pitRampsEnabled;
            appliedRampSpan = pitRampMaxSpan;
            appliedPortable = portableLadderEnabled;
            appliedPortableReach = portableLadderMaxLevels;
            appliedRooms = superdeepRoomsEnabled;
            appliedRoomMin = pitRoomMinDepthMetres;
            appliedWalls = excavationWallFacesEnabled;
            appliedMat = excavationWallMaterialEnabled;
            appliedOutline = pitOutlineEnabled;
            appliedScorch = pitScorchEnabled;
            appliedLooks = liquidLooksEnabled;
            appliedSee = liquidSeeThroughEnabled;
            appliedSubmerge = pitSubmergeCutEnabled;
            appliedDeepOpacity = underLiquidDeepOpacity;
            appliedShallowOpacity = underLiquidShallowOpacity;
            appliedFullMetres = underLiquidFullMetres;
            appliedDarken = underLiquidDarken;
            appliedThingShadow = pitThingShadowAlpha;
            appliedWetGround = pitWaterWetGroundEnabled;
            appliedRelief = pitSteppedReliefEnabled;
        }
    }

    public class RimMandrakeFlowWorksMod : Mod
    {
        public static RimMandrakeFlowWorksSettings settings;

        public RimMandrakeFlowWorksMod(ModContentPack content) : base(content)
        {
            settings = GetSettings<RimMandrakeFlowWorksSettings>();
            // hose port step 2: the hose's essential patches (save-skip, type alias) outside PatchApplier, the one-time
            // import of Gimme Some Slack's hose settings and look, and the mixed-version warning
            Hose.RM_HoseEssentials.Apply();
            if (Hose.RM_HoseLegacy.ImportOnce()) settings.Write();
            Hose.RM_HoseLegacy.DetectOldGss();
        }

        public override string SettingsCategory()
        {
            // mod_named_earth_and_water (FlowWorks 0.2.0, owner 2026-11-30): player-facing title matches About.xml.
            return "FlowWorks: Earth & Water";
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            settings.DoWindowContents(inRect);
            RimMandrake.Shared.PatchApplier.ReforceOff();
        }

        public override void WriteSettings()
        {
            base.WriteSettings();
            // C6-F3: the river avoidance cost lives on the TerrainDefs; a mid-game switch re-applies it, no restart
            Rivers.RM_RiverPathCost.Reapply();
            // THIRST_BUILD_OWN_BOTTLES_DUBS_FRIENDLY: thirst on/off or animals on/off adds or removes RM_Thirst on live pawns
            Thirst.RM_ThirstProvider.Reapply();
            // DEEP_WATER_BUILD_SWIM_OR_SINK: swimming on/off (or the open-water switch) opens or closes the deep band on live maps
            Swimming.RM_SwimWater.Reapply();
            // WADING_SETTINGS_FIX_STALE_PATH_COSTS: pawn effects on/off or the wading cost re-reads standing water's path costs
            Sheet.RM_MapComponent_Sheet.ReapplyPathCosts();
        }
    }
}
