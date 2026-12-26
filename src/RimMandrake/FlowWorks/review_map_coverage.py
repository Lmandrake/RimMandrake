"""review_map_coverage.py -- what FlowWorks does today, read off disk, and where the review map shows each piece.

    (run by review_map.py --plan, which writes northstar/review/map/COVERAGE.md and fails on any uncovered item)

The INVENTORY is derived, never typed: every non-abstract def in Defs/ (and every def a patch adds), every Mod Settings
field a settings class saves (Scribe_Values.Look and Scribe_Collections.Look in Source/, SelfTest excluded), every gizmo label (defaultLabel in
Source/) and the two designators, and every texture under Textures/. The FEATURES table below groups inventory items
into the features a player would name and says where each is shown: a gallery station id, "V" (the pits visuals
block), "F" (the free area), "R:<id>" (map R, the river site), or "matrix: <reason>" when no frozen station can show
it. First matching rule wins. An item no rule matches is UNCOVERED and --plan fails.
"""
import glob
import os
import re
import subprocess
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "northstar", "review", "map", "COVERAGE.md")
REL = "src/RimMandrake/FlowWorks/"

LIVE_CMD = [
    "python.exe src/RimMandrake/FlowWorks/review_map.py --build --fresh-map --save | tr -d '\\r'",
    "python.exe src/RimMandrake/FlowWorks/northstar/river_site.py | tr -d '\\r'",
    "python.exe src/RimMandrake/FlowWorks/review_map.py --rivers --build --save | tr -d '\\r'",
]
RUNTIME = ("about 12 minutes: the main map about 6 (fresh quicktest map ~1.5 min; the last build, 52 stations + 39 "
           "visuals, took 112 s; this one has {n} stations and ~250 more staging calls) plus its save; river_site.py "
           "about 3 to 4 (founding a colony on a river tile and generating its map); map R about 1 (25 terrain reads, "
           "~60 placing calls) plus its save. Budget 20 minutes before calling it stuck.")

M = "matrix: "
S = "staged by northstar/owner_review_stage.py "
# added after this review map froze: its station is on the walk map of the version that added it (walk_stage.py)
AFTER_FREEZE = M + "added after this map froze; the walk map of the version that added it shows it"   # the owner sees these in that script, not on the review map
# (kind, regex on the item's name, feature, where shown). kind: def | set | gizmo | tex.
FEATURES = [
    # ---- digging
    ("def", r"^DesignationDef/RM_DigCanal$|^JobDef/RM_DigCanalJob$|^WorkGiverDef/RM_DigCanalWorkGiver$",
     "Dig-canal order", "dig_canal"),
    ("def", r"^TerrainDef/RM_Channel_", "Four dug depths (channel grounds D1-D4)", "dig_canal"),
    ("def", r"RM_FillInCanal", "Fill-in order", "dig_fill_in"),
    ("gizmo", r"Dig (canal|pit)", "Dig pit designator (once Dig canal)", "dig_canal"),
    ("gizmo", r"Dig to depth", "Dig to depth designator (dig to N m)", "dig_canal"),   # PIT_DEPTH_WIDEN_TWO_METRES_TO_EIGHT
    ("gizmo", r"Fill in (canal|pit)", "Fill in pit designator (once Fill in canal)", "dig_fill_in"),
    ("tex", r"FlowWorks/Tank/", "Tank look art", "tank_styles"),
    ("tex", r"UI/Designators/FlowWorks/RM_DigCanal", "Dig canal icon", "dig_canal"),
    ("tex", r"UI/Designators/FlowWorks/RM_FillInCanal", "Fill in icon", "dig_fill_in"),
    ("set", r"^(digToDepthEnabled|maxDigDepth|machineDigEnabled|maxMachineDigDepth|digCostRisesWithDepth)$", "Dig deeper: colonists to 2 m, machines to 20 m (shipped), each half-metre dearer", "dig_canal"),   # DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL
    ("set", r"^fillIn", "Fill-in and its push-back", "dig_fill_in"),
    ("set", r"^digFind", "Digging turns up minerals", "dig_finds"),
    ("set", r"^(digRock|digSoilChunk|digDeepStone)", "Digging rock takes longer and drops chunks (soil less); a superdeep cut can strike deep stone", "dig_canal"),   # DIG_ROCK_TUNE_STONE_FIGHTS_BACK / PIT_DEEPSTONE_BUILD_DIGGING_FINALLY_PAYS: no rock-dig station, so the canal-dig one
    # ---- flow
    # FLOW_SOURCE_SINK_BUILD_TAPS_FOR_MAPMAKERS: dev-placed flow source / sink (no station yet; review-map station
    # 11-type staging is to move onto them later)
    ("def", r"^ThingDef/RM_Flow(Source|Sink)$", "Map controls: flow source and flow sink", M + "dev-placed map controls, no station yet"),
    ("set", r"^mapControlsEnabled$", "Map controls: flow source and flow sink", M + "dev-placed map controls, no station yet"),
    ("gizmo", r'^"(On|Remove|Rate\.\.\.)"$|^"(Liquid|Takes): " \+ FluidLabel', "Map controls: flow source and flow sink", M + "dev-placed map controls, no station yet"),
    # FLOW_CONTROLS_BUILD_EIGHT_QUIET_PEBBLES: the six further dev-placed map controls (small stones; no station yet)
    ("def", r"^ThingDef/RM_(FlowMeter|LevelHolder|TimerSwitch|MapEdgeSetter|CurrentPainter|LiquidThermostat)$",
     "Map controls: meter, level holder, timer, map-edge setter, current painter, thermostat", M + "dev-placed map controls, no station yet"),
    ("gizmo", r'^"(Read now|Schedule\.\.\.|Invert|Fast)"$|^"(Hold at|Radius:|Flows) " \+|^EdgeNames\[edge\] \+',
     "Map controls: meter, level holder, timer, map-edge setter, current painter, thermostat", M + "dev-placed map controls, no station yet"),
    # our own copy of vanilla ChunkStone art: the 'small stones' look of every dev-placed map control above
    ("tex", r"^StandIn/Things/Item/Chunk/ChunkStone/RockLow[A-D]\.png$", "Map-control stone art (stand-in copy of vanilla ChunkStone)",
     M + "dev-placed map controls, no station yet"),
    ("set", r"^(depthEngineEnabled|pulseIntervalTicks|flowPerPulse)$", "The flow engine and its pulse", "flow_spreads"),
    ("set", r"^viscosityEnabled$", "Viscosity: tar crawls", "flow_identity"),
    ("set", r"^(sourceBudgetEnabled|stickyLimitlessEnabled|wetnessCutoffEnabled|minLimitlessBodyCells)$",
     "Ponds pay out; map-edge lakes never run dry", "flow_ponds"),
    ("set", r"^(recessionEnabled|recedeKeepsLastCell|recedeSparesOutflow)$", "A pond visibly recedes", "flow_shrinks"),
    ("set", r"^(pondDepthEnabled|pondMudDays|pondStageWritesPerPulse)$", "A drying pond shallows all over, then mud", "flow_shrinks"),
    ("def", r"^TerrainDef/RM_(WaterChestDeepStill|WaterThin|WaterVeryShallow)$", "Pond stage waters (still chest-deep, thin)", "flow_shrinks"),
    ("tex", r"^RimMandrake/FlowWorks/Terrain/RM_Water(Thin|VeryShallow)\.png$", "Thin water art (provisional, owner judges in situ)", "flow_shrinks"),
    ("set", r"^(dugBedLeavesPondEnabled|pondBedHollowEnabled|mouseoverDepthEnabled|deepBedsEnabled|deepBedMaxDepth|lakeDepthScale|lakeFloorRoughness|lakeShoreShelfMetres|lakeWayOutMetres|drainableLakeMaxCells)$", "A drained pond leaves a hollow bed", "pond_bed"),
    ("def", r"^TerrainDef/RM_Lakebed_", "Lakebed ground", "pond_bed"),
    ("tex", r"Terrain/FlowWorks/RM_Lakebed_", "Lakebed art", "pond_bed"),
    ("set", r"^(refillEnabled|refillWaitsForOccupants|refillRateMultiplier)$", "Refill, and waiting for occupants",
     "pond_occupied"),
    ("set", r"^pondReturnLegEnabled$", "Filled-in water returns to its pond", "pond_return"),
    ("set", r"^(rainFillsExcavationsEnabled|rainFillPerPulse|rainPocketApproxEnabled)$", "Rain fills open trenches", "flow_rain"),
    ("set", r"^edgeSinksEnabled$", "Map-edge sinks", "flow_drains"),
    ("def", r"^ThingDef/RM_FluidCanalFlood$", "Floods released into canals (canyon flood, belch)", "flow_canyon"),
    ("set", r"^(excavationLoadRepairEnabled|legacyFillFallbackEnabled|legacyFloodViaEngineEnabled)$",
     "Old-save repair and legacy fallbacks", M + "they act only when an OLD save loads; a fresh review map has nothing "
     "to repair"),
    # CANAL_OVERFLOW_BUILD_EVERY_PUDDLE_AUDITED: the sheet-water layer (Source/Sheet/RM_SheetSettings.cs), ships OFF
    ("set", r"^(sheetOverflowEnabled|spillFrom(Pumps|Rain|Floods|FillIn|Gravity)|cropsDrownEnabled|irrigateEnabled|"
     r"pawnEffectsEnabled|putsOutFireEnabled|otherLiquidsSpillEnabled|fuelSpillsBurnEnabled|sheetCapCm|maxWetSquares|"
     r"retentionCm|sweepsPerPulse|doorLeakPercent|cropDrownPulses|soakCmPerDay(Sand|Soil|Gravel)|dryCmPerDayAt20C|"
     r"roofedDryPercent|sheetPathCost)$", "Canal overflow: spilt water spreads as a thin sheet",
     M + "no frozen station stages an overflow; proved by the functional script northstar/sheet_overflow_proof.py"),
    ("set", r"^(networkSeamsMoveEnabled|maxNetworkCells)$", "Flow network bounds",
     M + "performance bounds on very large canal networks; nothing to see at station size"),
    # ---- liquids in canals (the V block holds eleven at every depth)
    ("def", r"^RimMandrake\.FlowWorks\.FluidDef/RM_Fluid_(Water|Tar|Oil|SlimeGreen|SlimeWhite|SlimeRed|Blood|Chemfuel|Astrofuel)$",
     "Canal liquids in the V block", "V"),
    ("def", r"^RimMandrake\.FlowWorks\.FluidDef/RM_Fluid_", "Four more canal liquids", "canal_fluids_more"),
    ("set", r"^disabledFluids$", "Per-liquid on/off list",
     M + "a Mod Settings list; every liquid it can switch off is shown on in the V block and canal_fluids_more"),
    ("def", r"^TerrainDef/RM_Fill_(Water|Tar|Oil|SlimeGreen|SlimeWhite|SlimeRed|Blood|Chemfuel|Astrofuel)_(Brim|Superdeep)$",
     "Canal fill grounds, brim and pit", "V"),
    ("def", r"^TerrainDef/RM_Fill_Water_(Trace|Half)$", "Partial fills (trace, half)", "look_canal"),
    ("def", r"^TerrainDef/RM_Fill_(Poison|SlimeYellow|BoilingWater|IcyWater)_Brim$", "Fill grounds of the four more",
     "canal_fluids_more"),
    ("def", r"^TerrainDef/RM_Fill_", "Trace/half/pit fill grounds of the other liquids",
     M + "the same tier drawing as water's, tinted per liquid; every tier is shown once for water (look_canal) and "
     "every liquid once at brim (V, canal_fluids_more)"),
    # ---- fire
    ("set", r"^(liquidIgnitionEnabled|canalFireEnabled|explosionIgnitesLiquidEnabled|fireFrontSpeedMultiplier)$",
     "Liquid catches fire and the front travels", "fire_lights"),
    ("def", r"^ThingDef/RM_LiquidFlame$", "Burning liquid", "fire_lights"),
    ("set", r"^(burnDaysPerNotch|sourceFireReach)$", "Burns for days, back into the pond",
     "fire_lasts"),
    ("set", r"^(foamSmothersLiquidFireEnabled|rainDousesLiquidFireEnabled)$", "Foam and rain put it out", "fire_out"),
    ("set", r"^liquidCorrosionEnabled$", "Corrosion", "fire_corrosion"),
    ("set", r"^chemfuel(InfernoEnabled|Intensity|SpreadSpeed|BurnRate)$", "Chemfuel burns like gasoline", "fire_chemfuel"),
    ("def", r"^ThingDef/RM_LiquidFlame_Inferno$", "Big chemfuel flame", "fire_chemfuel"),
    ("set", r"^astrofuel(DetonationEnabled|BlastScale)$", "Astrofuel detonates", "fire_astrofuel"),
    ("set", r"^pitScorch", "A burnt-out pit stays scorched", "look_fire"),
    ("tex", r"Terrain/FlowWorks/(RM_Scorch_|Debris/RM_ScorchDebris)", "Scorch art", "look_fire"),
    # ---- pits: catching
    ("set", r"^superdeepCaptureEnabled$", "A pit holds", "pit_holds"),
    ("set", r"^pitWidthBodySizeMultiplier$", "Pit must be as wide as the creature", "pit_width"),
    ("set", r"^(pitRelativeClimbEnabled|pitClimbAbilityMultiplier|pitSlowClimbFactor)$", "Climbing by relative height",
     "pit_climb"),
    ("set", r"^(pitRampsEnabled|pitRampMaxSpan)$", "Ramps", "pit_ramp"),
    ("def", r"^ThingDef/RM_PitRamp$", "Pit ramp", "pit_ramp"),
    ("tex", r"Excavation/RM_PitRamp_", "Pit ramp art", "pit_ramp"),
    ("set", r"^(superdeepCapturesOwnFaction|fallDamageEnabled|fallDamageMultiplier|fallDamagePerMetrePast2|fallDamageCap|fallDeathEnabled|fallDeathFromMetres|fallDeathCertainMetres)$",
     "Own colonists are not captured; falling hurts", "pit_fall"),
    ("gizmo", r"JumpIntoPit", "Jump into pit button", "pit_ways_in"),
    ("gizmo", r"Deep dig waiting for a machine", "Alert: dig orders past the colonist limit wait for a machine (DEEP_DIG_EXPLAIN_WAITING_ON_NO_DROID)", M + "alert; needs a dig order past the colonist cap on a map with no mining mech or droid, no frozen station stages one"),
    ("gizmo", r"Colonist stuck in a pit", "Red alert: a colonist stuck in a pit (PIT_ALERT_BUILD_RED_MEANS_HELP)", "pit_ways_in"),
    ("gizmo", r"Pit filling with rain", "Red alert: rain filling a pit with someone in it (RIMMANDRAKE_WARN_WHEN_RAIN_IS_FILLING_AN_OCCUPIED_PIT_KEEP_THE_FLOOD)",
     M + "an alert, raised only while rain is landing on an occupied open pit; the live scene northstar/live_pit_rain_alert.py"),
    ("set", r"^(superdeepShootingRuleEnabled|shootingCliffMetres)$", "Shooting only from the lip", "pit_shooting"),
    ("set", r"^(blastsBreakPitCovers|trapTriggerEnabled|trapSensitivityMultiplier)$", "Covers give way", "pit_cover_drop"),
    ("def", r"^ThingDef/RM_PitCover_", "Three pit covers", "pit_cover_drop"),
    ("tex", r"Canals/RM_PitCover_", "Pit cover art", "pit_cover_drop"),
    ("set", r"^(spikesEnabled|spikeDamageMultiplier|spikeMinDropMetres)$", "Spikes", "pit_spikes"),
    ("def", r"^ThingDef/RM_Spikes$", "Pit spikes", "pit_spikes"),
    ("set", r"^pitGuardrailEnabled$", "Guardrails and fences stop falls (FALL_GUARDRAILS_BUILD_REAL_OBJECT)", "pit_fall"),
    ("set", r"^pitFreeTravelEnabled$", "Flyers, jumpers and floaters cross pits freely, no fall", M + "no frozen station stages a flyer or jumper over a pit; proved by the functional script"),
    ("set", r"^reachSeesWallsAndCliffs$", "Reach map sees built walls and cliffs, agreeing with the depth engine", M + "no frozen station stages a walled-off reach; proved by the functional script reach_map_proof.py (REACH_MAP_BUILD_WALLS_AND_DEPTH_AGREE)"),
    ("def", r"^ThingDef/RM_PitGuardrail$", "Pit guardrail", "pit_fall"),
    # GUARDRAIL_ART_RESKIN_BORROWED_FENCE: our own linked atlas (was vanilla fence art), blueprint and menu icon
    ("tex", r"^RimMandrake/FlowWorks/Guardrail(Blueprint)?/", "Pit guardrail art", "pit_fall"),
    ("tex", r"RM_Spikes(/RM_Spikes_[a-z])?\.png$", "Spike art (three random variants)", "pit_spikes"),
    ("set", r"^(pitDrowningEnabled|pitDrowningRateMultiplier|pitDrowningHeadFraction|pitDrowningLyingFraction|poisonFillEnabled)$", "Flooding a pit drowns or poisons",
     "pit_flood"),
    ("def", r"^HediffDef/(RM_PitDrowning|RM_SwimExhaustion)$", "Drowning; swim exhaustion (P12)", "pit_flood"),
    ("set", r"^slime(SlipEnabled|SlipChanceMultiplier|SlipStunSeconds|ClimbOutSlipFactor)$",
     "Slime slips: nearly uncrossable, slow to climb out of", "flow_slime"),
    # ---- pits: holding
    ("set", r"^(ladderRequiredToExitEnabled|ladderPrisonDoorEnabled|ladderRaiseLowerEnabled|pitLadderSlowness)$",
     "Ladders", "hold_ladder_raised"),
    ("def", r"^ThingDef/RM_Ladder$", "Ladder", "hold_ladder"),
    ("def", r"^(WorkGiverDef/RM_DoBillsIceMelter|RecipeDef/RM_MeltBlueIceInMelter)$", "Ice melter bills", "ice_melter"),
    ("set", r"^(iceDigEnabled|iceMeltCoolingPerSecond)$", "Digging ice, and ice melting cools its surroundings", "ice_melter"),
    ("def", r"^(ThingDef/RM_Gravel|ThingDef/RM_Shovel|ThingCategoryDef/RM_Tools)$", "Gravel and the shovel (items)",
     M + "inventory items with no frozen station; their rules are proved live (shovel and spoil rows in validation.py)"),
    ("set", r"^(sandMudSlidesBackEnabled|digSpoilEnabled|fillCostsSpoilEnabled|mineGravelEnabled|gravelRecipesEnabled"
            r"|digLabourMultiplier|shovelRequired)$", "Dig spoil, gravel and shovels",
     M + "dig-run state (what a cut drops, what a fill costs, who may dig) read after a dig; no frozen station digs"),
    ("gizmo", r'^"(Restore ground|Digging needs a shovel)"$', "Restore-ground order and the needs-a-shovel notice",
     M + "an order designator and a refusal message; proved live, no frozen station shows them"),
    ("def", r"^ThingStyleDef/RM_(BankStake|SiltTrap)_\w+$", "Bank works looks (stake, silt trap)", "river_works_looks"),
    ("tex", r"RM_SpikeStakes/", "Spike stakes art", "pit_spikes"),
    ("def", r"^FleckDef/RM_Fleck_SprinklerDrop_\d$", "Sprinkler spray drops", M + "as sprinkler heads"),
    ("set", r"^sprinklerSprayEffects$", "Sprinkler heads on pipes", M + "as sprinkler heads"),
    ("set", r"^pipeStraightVariants$", "Straight pipe variants", M + "a look-picking setting; the pipe looks station shows pipes, no frozen station flips it"),
    ("set", r"^towerCostMultiplier$", "Tower cost", M + "a build-cost multiplier, read from the cost bill, not a look"),
    ("def", r"^ThingDef/RM_LadderSteel$", "Steel fire-escape ladder", "hold_ladder_steel"),
    ("def", r"^(ThingDef/RM_(CrushedIce|IceMelter)|RecipeDef/RM_MeltCrushedIce)$", "Ice melter and crushed ice", "ice_melter"),
    ("tex", r"Machinery/RM_IceMelter_", "Ice melter art", "ice_melter"),
    ("def", r"^(DesignationDef/RM_OperateLadder|JobDef/RM_OperateLadderJob|WorkGiverDef/RM_OperateLadderWorkGiver)$", "Operate-ladder order (raise from above or below, lower from above)", "hold_ladder_raised"),
    # REVIEW_MAP_COVERAGE_FILL_ABOUT_NINETY_ROWS: raider/climb behaviour is read from state, not a staged scene
    ("def", r"^JobDef/(RM_RaiderFetchFill|RM_RaiderSetLadder|RM_RaiderFillTrench|RM_RaiderTakeLadder|RM_RaiderChopForLadder)$", "Raiders cross a trench with a ladder, fill it, take a standing ladder down, or fell a tree to make one", M + "raider AI jobs; proved by the functional script (RaiderTrenchChecks), no frozen station stages a raid"),
    ("gizmo", r'^"Dev: (fill|empty)"$', "Tank debug: fill to max / empty (TANK_DEBUG_BUILD_FILL_AT_WILL)", M + "god-mode debug gizmos on universal containers; no frozen station shows dev gizmos"),
    ("gizmo", r'^"Repair breach"', "Orders > Repair breach (dig a raider-filled square back out)", M + "an order designator on squares raiders filled; proved by raid_trench_proof.py and LadderParityChecks, no frozen station stages a breach"),
    ("def", r"^JobDef/RM_RaiderFetchFallen$", "Raiders carry their fallen out of a pit", M + "raider AI job; proved by selftest_stage3_owed.py fetch_fallen and the live scene sc_fetch_fallen, no frozen station stages a raid"),
    ("def", r"^JobDef/RM_TossFlame$", "Toss-a-flame order from the rim", M + "pawn job; proved by selftest_stage3_owed.py toss_flame and the live scene sc_toss_flame, no frozen station stages a fire"),
    ("def", r"^JobDef/RM_ClimbOverWall$", "Climbing over a wall", M + "pawn job; proved by WallClimbChecks, no frozen station stages a wall climb"),
    ("def", r"^ThingDef/RM_LadderPortable$", "Portable ladder (carried, set down by hand)", M + "an inventory item with no frozen station; proved by PitAccessChecks"),
    ("def", r"^ThingDef/RM_ClimbingGear$", "Climbing gear (apparel that speeds a climb)", M + "apparel with no frozen station; proved by PitAccessChecks"),
    # suspension bridges etc.: no review-map station; the owner sees them in owner_review_stage.py (bars_* rows)
    ("def", r"^ThingDef/RM_Suspension(Deck|Anchor)_(Rope|Timber|Steel|Heavy)$|^ThingDef/RM_SuspensionRailing$", "Suspension bridges: four tiers, anchors, railings", M + S + "bars_bridges (rope/timber/steel/heavy, railings on and off)"),
    ("def", r"^ThingDef/RM_Suspension(Deck_SteelGrated|Deck_HeavyGrated|Jetty_Steel|Jetty_Heavy)$", "Grated decks and jetties", M + S + "bars_bridge_kinds (grated steel/heavy, steel/heavy jetty); north/south twins and jetties reaching north and south in bars_bridges_ns"),
    ("def", r"^ThingDef/RM_SuspensionTower$", "Bridge tower", M + S + "bars_bridge_kinds / bars_bridges, drawn where a span needs one; no separate pose"),
    ("def", r"^ThingDef/RM_SuspensionWreck$", "Bridge wreck", M + "appears only when a loaded bridge collapses; state-read by ProofFell, not a staged scene"),
    ("def", r"^DrawStyleCategoryDef/RM_SuspensionBridge$", "Bridge look picker category", M + S + "bars_bridge_kinds (the four looks via ProofLook)"),
    ("def", r"^ThingStyleDef/RM_Suspension", "Bridge parts in four looks (Scrapper, Industrial, Modern, Futuristic)", M + S + "bars_bridge_kinds (steel bridge in each look); pixel-checked by selftest_flowworks_suspension_art"),
    ("tex", r"SuspensionBridge/", "Suspension bridge art", M + S + "bars_bridges / bars_bridge_kinds; pixel-checked by selftest_flowworks_suspension_art"),
    ("gizmo", r"^Label$|CompBridgeLook\.Label", "Choose style on a built bridge (CompBridgeLook)", M + "the live scene northstar/live_bridge_choose_style.py (click, gizmo, menu)"),
    ("gizmo", r'^"Railings: "', "Bridge railings toggle", M + S + "bars_bridges (railings on north lane, off south lane)"),
    ("set", r"^(suspensionBridgesBuildable|suspensionOverWater|suspensionOverSea|vanillaBridgeRefusedOverDug|sunkenBridges|suspensionWalkUnder)$", "Where bridges may be built and walked", M + "build-rule switches, state-read by ProofBuild/ProofUnderPath; no extra scene"),
    ("set", r"^(suspensionWeightCollapse|suspensionLoadMultiplier|suspensionLengthMultiplier|suspensionAnchorLossFalls|suspensionOwnPeopleFall|floodsDamageLightBridges)$", "Bridge load, collapse and flood damage", M + "state-read by ProofSpan/ProofFell/ProofFloodHours; a collapse is not a scene to stage"),
    ("set", r"^(grateFirePasses|grateDrainsSpills)$", "Grated decks pass fire and drain spills", M + S + "bars_bridge_kinds shows the grated decks; fire and drain are state-read by ProofGrate/ProofPour"),
    # DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS (phases 1-6a): no frozen station; the functional script is northstar/drawbridge_proof.py
    ("def", r"^ThingDef/RM_(DrawbridgeWinch_(Timber|Steel)|DrawbridgeGate)$", "Drawbridges: timber/steel winch house and gate leaf", M + "proved by northstar/drawbridge_proof.py (rows owed their first live run); no frozen station stages a drawbridge"),
    ("def", r"^(JobDef/RM_WorkDrawbridge|WorkGiverDef/RM_WorkDrawbridgeGiver)$", "Work-drawbridge order (raise/lower at the winch)", M + "pawn job; proved by drawbridge_proof.py, no frozen station"),
    ("def", r"^(ThingDef/RM_RaidPlank(_Laid)?|JobDef/RM_LayRaidPlank)$", "Raid planks raiders lay across a trench", M + "raider AI; proved by drawbridge_proof.py, no frozen station stages a raid"),
    ("set", r"^(drawbridgesEnabled|raiseSpeed|maxLeafTimber|maxLeafSteel|raidsBringPlanks|raidPlankChance|gatesWithDrag)$", "Drawbridge switches, speed, leaf length, raid planks, gates with the drag", M + "state-read by drawbridge_proof.py (RM_DrawbridgeSettings)"),
    ("gizmo", r'^RM_DrawbridgeMath\.OrderLabel\(', "Drawbridge one order, Raise or Lower (its label from RM_DrawbridgeMath.OrderLabel)", M + "deck, frame and winch gizmos; driven by drawbridge_proof.py (ProofClickOrder)"),
    ("gizmo", r'^"(Hold|Place winch house)"$', "Drawbridge Hold toggle and place-winch button", M + "deck, frame and winch gizmos; driven by drawbridge_proof.py (ProofHold)"),
    # before the hose reel's catch-all "DEV:" rule (first match wins): these are the drawbridge's own god-mode buttons
    ("gizmo", r'^"DEV: make drawbridge"', "Drawbridge god-mode button (make drawbridge)", M + "dev-mode gizmos on a bridge anchor; drawbridge_proof.py drives the same calls through RM_DrawbridgeProofs"),
    ("tex", r"Things/Building/FlowWorks/Drawbridge/", "Drawbridge winch, gate and raised-leaf art (per material and look)", M + "no frozen station stages a drawbridge; judged on the bridge_art_redraw sheets, drawn by drawbridge_proof.py scenes"),
    ("tex", r"UI/Commands/FlowWorks/RM_Drawbridge", "Drawbridge lower/hold-raised button icons", M + "winch gizmo icons; driven by drawbridge_proof.py"),
    ("gizmo", r"^label$", "Drawbridge build buttons (Designator_Drawbridge's label argument)", M + "Architect build buttons for the timber/steel drawbridge; drawbridge_proof.py builds through them"),
    ("set", r"^pipesUnderToCentre$", "Pipes run under to the centre", M + "pipe-routing switch; no frozen station lays pipe under a deck"),
    ("def", r"^ThingDef/RM_PowerCord$", "Flexible power cord (lies on any bridge deck and a drawbridge leaf)", M + "POWER_CORD_BUILD_BENDS_WHERE_CONDUIT_BREAKS; no frozen station has a deck to lay it on; L1 in SelfTest PowerCordChecks, live rows owed (L2: lamp across a timber deck, leaf raise/lower)"),
    ("def", r"^ThingDef/RM_PipePole$", "Pipe pole (overhead pipe across pits on Gimme Some Slack's span machinery)", M + "PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE phase 4; stand-in art until LINE_WIDTH_JUDGE_ARMS_NOT_INCLUDED; L1 in SelfTest PipePoleChecks + GSS AerialSelfTest PipeKind, live rows owed (L2: two poles across a pit, span drawn, dig drops it)"),
    ("def", r"^ThingStyleDef/RM_PipePole_(Scrapper|Industrial|Modern|Futuristic)$", "Pipe pole looks (stand-in: the GSS mast of the same look)", M + "PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE phase 4; no pole art before LINE_WIDTH_JUDGE_ARMS_NOT_INCLUDED"),
    ("set", r"^(pipePolesEnabled|pipePoleMaxSpan|pipePoleSag)$", "Pipe poles: switch, longest span, sag", M + "PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE phase 4; handed to GSS live (RM_PipePoles); L1 span cap and sag extremes in SelfTest PipePoleChecks, live rows owed (L2)"),
    ("set", r"^lineCrossingRulesEnabled$", "Rigid pipe and conduit need solid ground", M + "build-rule switch (PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE); L1 table in SelfTest LineCrossingChecks, live rows owed (L2)"),
    ("set", r"^(trenchCoverEnabled|trenchCoverStrength|trenchCoverCap|trenchAiAvoidsCages)$", "Trench cover", M + S + "bars_trench (waist- and chest-deep colonist with a shooter); numbers read by ProofTrenchCover"),
    ("set", r"^(portableLadderEnabled|portableLadderMaxLevels|climbingGearEnabled|climbingGearSlowness|pitRescueLadderEnabled)$", "Portable ladder and climbing gear", M + S + "bars_access (portable ladder in a pit and on a 4 m wall, gear worn and on the ground)"),
    ("set", r"^buildInDugWaterEnabled$", "Walls and pillars stand in flooded cuts", M + "build-rule switch (DEEP_WATER_BUILD_REFUSED_BY_LIGHT_AFFORDANCE); verdict in SelfTest DeepWaterBuildChecks, live rows owed"),
    ("set", r"^(pitJumpLandsSafe|pitTeleportLandsSafe)$", "Jumping or teleporting into a pit lands safe", M + "state read (live_session g_pit_access); nothing to look at"),
    ("set", r"^(wallClimbEnabled|wallClimbSlowFactor|wallClimbAutoRoute)$", "Climbing over walls", M + "pawn job; no pose call exists (owner_review_stage header), proved by WallClimbChecks"),
    ("set", r"^(raidersMayClimbWalls|raidersCarryClimbingGear|raiderGearChanceScale|breacherSapperGearChance)$", "Raiders climb walls and carry gear", M + "raid-run state read; no frozen station stages a raid"),
    ("tex", r"Item/FlowWorks/RM_ClimbingGear\.png", "Climbing gear art", M + S + "bars_access (gear on the ground and worn)"),
    ("tex", r"Canals/RM_(Sluice|SecurityGrateDoor)_(east|south)\.png", "Sluice and grate side-facing art", "look_parts"),
    ("gizmo", r"RMFlow_Ladder", "Ladder up / down button", "hold_ladder_raised"),
    ("tex", r"Canals/RM_Ladder", "Ladder art, lowered and raised", "hold_ladder_raised"),
    ("set", r"^(superdeepRoomsEnabled|captureDownEnabled|wardenFromLipEnabled|pitRoomMinDepthMetres|pitStuckAlertEnabled|pitRainFillAlertEnabled)$", "A pit prison run from the lip",
     "hold_prison"),
    ("def", r"^JobDef/RM_CaptureDown(Pinned)?$", "Capture down from the lip (and the pinned prisoner's job)", "hold_prison"),
    ("set", r"^(pitExposureEnabled|pitExposureNarrowing|pitTemperatureCoupling|pitResistanceLossMultiplier)$",
     "Exposure in an open pit", "hold_exposure"),
    ("def", r"^(HediffDef/RM_PitExposure|ThoughtDef/RM_ExposedPrisoner)$", "Exposure and its thought", "hold_exposure"),
    ("set", r"^flowDoorsSealedFromPitEnabled$", "Sluice and grate doors",
     "hold_gates"),
    ("def", r"^ThingDef/RM_(Sluice|SecurityGrateDoor)$", "Sluice and security grate", "hold_gates"),
    ("def", r"^(DesignationDef/RM_OperateGate|JobDef/RM_OperateGateJob|WorkGiverDef/RM_OperateGateWorkGiver)$",
     "Operate-sluice order (lift or lower from the bank or the canal beside it)", "hold_gates"),
    ("gizmo", r"RMFlow_Gate", "Sluice lift / lower button and god-mode force open / close", "hold_gates"),
    ("tex", r"Canals/RM_(Sluice|SecurityGrateDoor)_(Frame|Panel)_(east|south)\.png", "Gate frame and lifting panel layers", "hold_gates"),
    ("tex", r"Doors/RM_\w+_Mover", "Door leaves (open/shut)", "look_parts"),
    ("tex", r"Doors/RM_\w+_MenuIcon", "Door menu icons", "F"),
    ("tex", r"Canals/RM_(Sluice|SecurityGrateDoor)\.png", "Sluice and grate art", "look_parts"),
    # ---- looks
    ("set", r"^(pitDepthDrawOffsetEnabled|pitSinkPerLevel|pitSinkClampEnabled)$", "People sink with depth", "look_sink"),
    ("set", r"^(pitSubmergeCutEnabled|underLiquid(DeepOpacity|ShallowOpacity|FullMetres|Darken)|pitThingShadowAlpha)$",
     "A pawn or thing in liquid drawn cut at the surface, dimmed below it; shadows in a pit",
     M + "look switches and tuning; the look is on every wet-pit station, no frozen station flips them; the pawn matrix "
         "(northstar/pawn_in_liquid_matrix.py) reads them"),
    ("set", r"^(pitWaterWetGroundEnabled|pitWaterRippleLightEnabled|pitWaterRippleLight|pitSteppedReliefEnabled|pitFloorCarriesGroundEnabled)$",
     "The pit water look (wet ground, ripple light), the stepped pit relief, a pit floor of its own ground",
     M + "look switches and tuning; the look is on every pit station, no frozen station flips them"),
    ("set", r"^waterBasedDampOnlyEnabled$", "Only water-based liquids dampen the ground",
     M + "a look switch; seen at walk station 98 (northstar/walk_map.py row_damp) and decided by the live scene sc_water_based_damp"),
    ("set", r"^(pitLipMeleeDeniedEnabled|pitEdgeStraddleRefusedEnabled)$",
     "Melee across a pit edge needs reach; a body never straddles a pit edge",
     M + "state reads (RM_PitReach, the under-liquid law); nothing of its own to look at"),
    ("set", r"^chemfuelIgnitionBlastEnabled$", "Lit chemfuel explodes and throws",
     M + "a blast; proved live by northstar/live_chemfuel_blast.py (LCB_LIT_CHEMFUEL_BLAST_THROWS)"),
    ("set", r"^tossFlameOrderEnabled$", "Toss a flame from the rim (the order's switch)", M + "an order; proved by the live scene sc_toss_flame"),
    ("gizmo", r'^"Toss a flame"$', "Toss a flame from the rim (the order's button)", M + "an order; proved by the live scene sc_toss_flame"),
    ("tex", r"^Things/Item/Equipment/RM_Shovel(_m)?\.png$", "The shovel's art",
     M + "an inventory item with no frozen station (the shovel and gravel row above)"),
    ("set", r"^(excavationWallFacesEnabled|excavationWallMaterialEnabled)$", "Wall faces and their material", "look_walls"),
    ("tex", r"Excavation/RM_WallFace_", "Wall face art", "look_walls"),
    ("set", r"^(pitLipOcclusion|pitLipOccupant|pitOutlineEnabled|pitHidesShadowEnabled|pitWalkNormalEnabled)",
     "A pit reads as one dark hole", "look_pit"),
    ("set", r"^(liquidSurfaceMotionEnabled|liquidWakesEnabled|liquidLooksEnabled|liquidBubble|liquidSeeThroughEnabled)",
     "Liquid surfaces: motion, wakes, bubbles", "look_liquids"),
    ("def", r"^FleckDef/RM_Fleck_(LiquidBubble|VentBubble|VentFroth)$", "Liquid bubbles (and a sunk geyser's plume)", "look_liquids"),
    ("set", r"^geyser(SinksEnabled|Plume(Enabled|Density)|Pool(Enabled|Reach|Healing|AfterglowEnabled|MoodEnabled|MoodFactor|HidesClothes)"
            r"|Bath(Tar|Oil|Blood|Slime|Filth)Enabled|BathMoodCostEnabled|BathSlipEnabled|GeneratorOnSunkEnabled)$",
     "A geyser sunk into a pit: the bubbling hot tub and its baths (RM_GeyserPitSettings)",
     M + "no review-map station digs a pit on a geyser; proved by the geyser tub selftests (T_GEYSER_TUB, PY_FLOWWORKS_GEYSER_TUB) and the live scene sc_geyser_tub"),
    ("tex", r"^Things/(Building/RM_SunkVent|Mote/RM_VentFroth)\.png$", "A sunk geyser's vent and its froth art",
     M + "no review-map station digs a pit on a geyser; seen in sc_geyser_tub"),
    ("def", r"^HediffDef/RM_LiquidCoat$", "A pawn coated by a staining liquid (oil, tar, blood) and washed clean",
     M + "a pawn condition; proved by T_LIQUID_COATING_OFFLINE and the live scene sc_coating_wash"),
    ("set", r"^liquidCoat(Enabled|FadeDays)$", "Liquid coating on and its fade time",
     M + "a pawn condition; proved by T_LIQUID_COATING_OFFLINE and the live scene sc_coating_wash"),
    ("def", r"^(JobDef|JoyGiverDef)/RM_SoakInGeyserPool$|^ThoughtDef/RM_BathedIn(Tar|Blood)$",
     "A soak in a geyser pool (the joy job) and the thoughts of a bath in tar or blood",
     M + "a pawn's joy job and its thoughts; proved by the geyser tub selftests and the live scene sc_geyser_tub, no frozen station stages a soaking pawn"),
    ("def", r"^HediffDef/RM_HotPool(Soak|Afterglow)$", "A soak in a geyser pool and its afterglow", M + "pawn conditions; proved by the geyser tub selftests and the live scene sc_geyser_tub, no frozen station stages a soaking pawn"),
    ("tex", r"Mote/RM_VentBubble", "A sunk geyser's plume bubble art", "look_liquids"),
    ("def", r"^TerrainDef/RM_Slime(Green|White|Yellow)Deep$", "Slime pools", "look_liquids"),
    ("def", r"^ThingDef/RM_StationSign$", "Station signboard (the review map's own signs)", M + "the signs themselves: jawa/review_sign places one at every station"),
    ("tex", r"Item/DevProps/RM_StationSign", "Station signboard art", M + "the signs themselves: jawa/review_sign places one at every station"),
    # ---- bottles, tanks, pumps, hoses
    ("set", r"^(bottleLoopEnabled|bottleDirtyStageEnabled|bottleRevertEnabled)$", "The bottle loop", "carry_bottles"),
    ("def", r"^(ThingDef/RM_(Bottle_FreshWater|Bottle_Tar|BottleEmpty|BottleDirty|BucketEmpty|BarrelEmpty)|"
     r"ThingCategoryDef/RM_LiquidBottleItems|JobDef/RM_(FillBottleJob|WashBottleJob)|"
     r"WorkGiverDef/RM_(FillBottleWorkGiver|WashBottleWorkGiver))$", "Bottles, buckets, barrels", "carry_bottles"),
    ("def", r"^ThingDef/RM_(Bottle|Bucket|Barrel)(_|Dirty)", "Every liquid in every container", "containers_all"),
    ("def", r"^ThingStyleDef/RM_(Bottle|Bucket|Barrel)_(Scrapper|Industrial|Modern|Futuristic)$", "Containers in the four looks",
     "containers_styles"),
    ("tex", r"Item/Resource/FlowWorks/(Scrapper|Industrial|Modern|Futuristic)/", "Container art in the four looks", "containers_styles"),
    ("tex", r"Item/Resource/FlowWorks/RM_WaterBottle", "Coloured water bottle art", "many_waters"),
    ("tex", r"Item/Resource/FlowWorks/", "Container art", "carry_bottles"),
    ("def", r"^RecipeDef/RM_Make_", "Container recipes in each material", "carry_containers"),
    ("set", r"^(tankLoopEnabled|tankCapacityMultiplier)$", "Tank capacity", "tank_sizes"),
    ("def", r"^ThingDef/RM_(LiquidTankTall|UniversalCargoTankXTall)$", "Tall and extra-tall tanks", "tank_sizes"),
    ("tex", r"RM_(LiquidTankTall|UniversalCargoTankXTall)\.png$", "Tall tank art (placeholder)", "tank_sizes"),
    ("def", r"^ThingDef/RM_(LiquidTank|UniversalCargoTank|LiquidPump)$", "Tank, cargo tank, pump", "carry_tanks"),
    # ---- pieces added after this map froze (0.2.0 machinery, sheet switches, reel and shore settings)
    ('def', r"^ThingDef/RM_Fountain_", 'Fountains (tiered bowl, spout pillar, cairn spring)', AFTER_FREEZE),
    ('tex', r"^RimMandrake/FlowWorks/Fountain/RM_Fountain_[ABC]_(?:dry|pool|water_f[1-3]|wet)\.png$", 'Fountain art (tiered bowl, spout pillar, cairn spring)', AFTER_FREEZE),
    ('def', r"^ThingDef/RM_(BuriedPipe|PoolIntake|CentralMonitor)$", 'Buried pipe, pool intake, network monitor', AFTER_FREEZE),
    ('set', r"^(buriedPipeEnabled|pipeFollowsPitEnabled|poolIntakeEnabled|tankGaugeEnabled|liquidPickerEnabled|networkMonitorEnabled|fountainEnabled|fountainMotionEnabled|pumpRateEnabled|unifiedDigControlsEnabled)$", '0.2.0 machinery switches', AFTER_FREEZE),
    ('set', r"^(canalFilmEnabled|pourSpreadEnabled|rainCollectionEnabled|cropDrinkCmPerDay)$", '0.2.0 sheet switches (film, pour, rain, crop drink)', AFTER_FREEZE),
    ('set', r"^(reelFeedHidesUnderArt|cleanShores)$", 'Reel feed under art, clean drawbridge shores', AFTER_FREEZE),
    ('gizmo', r'^"Dig / Fill"$', 'Unified dig / fill designator', AFTER_FREEZE),
    ('gizmo', r"Max head:", 'Fountain max head readout', AFTER_FREEZE),
    ('gizmo', r'^"Network panel"$', 'Network panel button', AFTER_FREEZE),
    ("tex", r"RM_(LiquidTank|UniversalCargoTank|LiquidPump)\.png$", "Tank and pump art", "carry_tanks"),
    ("set", r"^liquidPumpEnabled$", "Pumps", "carry_tanks"),
    ("gizmo", r"RMFlow_PumpMode", "Pump Draw / Pour button", "pump_pour"),
    ("def", r"^(JobDef|WorkGiverDef)/RM_(EmptyIntoTank|FillFromTank)", "Tank jobs", "tank_modes"),
    ("gizmo", r"RMFlow_TankMode", "Tank mode button", "tank_modes"),
    ("set", r"^(enabled|tankModesEnabled|tankLitresPerCycle)$", "Hoses on; tank modes", "tank_modes"),
    ("def", r"^ThingStyleDef/RM_(LiquidTank|LiquidTankTall)_", "Tank looks", "tank_styles"),
    ("def", r"^ThingStyleDef/RM_(UniversalCargoTank|UniversalCargoTankXTall)_", "Cargo tank looks", "tank_styles_cargo"),
    ("def", r"^ThingStyleDef/RM_HoseReel_", "Hose reel looks", "hose_styles"),
    ("set", r"^defaultLook$", "Default hose reel look", "hose_styles"),
    ("tex", r"FlowWorks/Hose/Styles/", "Hose reel look art", "hose_styles"),
    ("def", r"^(ThingDef/RM_HoseReel|JobDef/RM_(CarryHoseEnd|RetractHose)|WorkGiverDef/RM_HoseOrders)$",
     "Hose reel and its jobs", "hose_reel"),
    ("tex", r"FlowWorks/Hose/", "Hose, reel and fitting art", "hose_reel"),
    ("gizmo", r"Choose style", "Choose style button", "pipe_styles"),
    ("gizmo", r"(hose|Hose|Fitting|Free end|DEV:)", "Hose reel buttons", "hose_reel"),
    ("set", r"^(freeEndRolesEnabled|dumpLitresPerCycle|minBendRadius|plumpAmount|transitionTicks|releaseTicks|minPlumpDwell|"
     r"maxLength|maxLengthDefaults|couplingSpacing|handlingTime|windCellsPerSecond|autoResumeDroppedHose|slack|"
     r"tintByContents|fillWobble|thickness)$", "Hose behaviour and look", "hose_reel"),
    ("set", r"^(pipeLinksIntoMachines|joinFittings)$", "Pipe-to-machine joins and connector fittings",
     M + "art only (joinFittings ON by owner card 2026-10-22, art installed for the four looks); no frozen station frames a "
     "pipe joining a tank or machine yet"),
    ("tex", r"^RimMandrake/FlowWorks/Joins/", "Pipe join fittings art (flange, coupler, saddle per look)",
     M + "as pipe-to-machine joins"),
    ("tex", r"^RimMandrake/FlowWorks/PipePole/", "Pipe pole span art per look",
     M + "as pipe poles; pixel-checked by selftest_flowworks_pipe_pole_art"),
    ("def", r"^ThingStyleDef/RM_LiquidPump_(Scrapper|Industrial|Modern|Futuristic)$", "Pump looks",
     M + "no frozen station styles a pump (carry_tanks and pump_pour show the default Scrapper pump)"),
    ("def", r"^MapMeshFlagDef/RM_PitSun$", "Pit sun redraw flag (the relief rebakes when the sun moves)",
     M + "internal mesh-redraw flag; nothing of its own to look at"),
    ("def", r"^MapMeshFlagDef/RM_WaterLooks$", "Water looks redraw flag",
     M + "internal mesh-redraw flag; nothing of its own to look at"),
    ("set", r"^waterBodyTypeFlipFixEnabled$", "Water-body count fix",
     M + "fixes vanilla bookkeeping when water changes type; nothing on the map to look at"),
    ("set", r"^(hoseHoldsLiquid|hoseLitresPerCell|litresPerFilth)$", "A hose holds liquid and spills it", "liquid_spill"),
    ("set", r"^(gravityLevellingEnabled|levellingLitresPerCycle)$", "Hoses level two bodies of the same liquid by gravity", M + "PIPE_LEVELLING: live rows owed; no frozen station stages two linked bodies yet"),
    ("def", r"^ThingDef/RM_Filth_", "Spilled liquid and tracked tar", "liquid_spill"),
    ("tex", r"Filth/RM_FilthTar", "Tar filth art", "liquid_spill"),
    ("def", r"^(ThingDef/RM_UniversalPipe|ThingStyleDef/RM_UniversalPipe_|DesignationCategoryDef/VCHE_PipeNetworks)",
     "Rigid pipe, its looks and its menu tab", "pipe_styles"),
    ("tex", r"FlowWorks/Pipe/", "Pipe look art", "pipe_styles"),
    ("set", r"^(universalPipesEnabled|pipeDefaultLook)$", "Pipes and their default look", "pipe_styles"),
    ("def", r"RM_PipeAdapter_", "Pipe-net adapters", "pipe_adapter"),
    ("tex", r"RM_PipeAdapter_", "Adapter art", "pipe_adapter"),
    ("gizmo", r"RMFlow_AdapterMode", "Adapter mode button", "pipe_adapter"),
    ("set", r"^pipeAdaptersEnabled$", "Adapters", "pipe_adapter"),
    ("set", r"^liquidTheft", "Liquid theft",
     M + "needs another faction's tank in sight and goodwill to lose; the matrix stages it (A7 of the liquid ledger)"),
    ("def", r"^HistoryEventDef/RM_LiquidTheftCaught$", "Liquid theft caught", M + "as liquid theft"),
    ("def", r"^ThingDef/RM_(LiquidDrill|LiquidTap|SunPanStill|DripFilter|FueledStill)$", "Drills, bleed wells and stills",
     "carry_drills"),
    ("tex", r"Machinery/RM_(LiquidDrill|LiquidTap|SunPanStill|DripFilter|FueledStill)", "Drill and still art",
     "carry_drills"),
    ("set", r"^(liquidDrillingEnabled|drillYieldChanceMultiplier|drillUnitsPerCycle)$", "Drilling", "carry_drills"),
    ("set", r"^disabledMachines$", "Per-machine on/off list",
     M + "a Mod Settings list; every machine it can switch off is shown on at the carry_* and industry stations"),
    ("def", r"^ThingDef/RM_\w+_Wrecked$", "Four wrecked liquid plants", "carry_industry"),
    ("tex", r"Machinery/RM_\w+_Wrecked", "Wreck art", "carry_industry"),
    ("def", r"^ThingDef/RM_DesalPlant_", "Desal plant stages", "industry_stages"),
    ("tex", r"Machinery/RM_DesalPlant_", "Desal stage art", "industry_stages"),
    ("def", r"^ThingDef/RM_(DetoxWorks|TarRefinery|PumpingStation)_(Kludged|Repaired)$", "The other plants, mended",
     "industry_stages_more"),
    ("tex", r"Machinery/RM_(DetoxWorks|TarRefinery|PumpingStation)_", "Mended plant art", "industry_stages_more"),
    ("set", r"^(liquidWorksRuinsEnabled|liquidWorksRuinStockEnabled|industrialWorksBuildAnywhere|converterRateMultiplier)$",
     "Liquid works ruins and converters", "carry_industry"),
    ("def", r"^GenStepDef/RM_\w+_RuinScatter$", "Ruins scattered on new maps",
     M + "map generation only; no player generates a map (the one fixed world), so the review shows the ruins built"),
    ("def", r"^(ThingDef/RM_ReactionVat|RimMandrake\.FlowWorks\.Machinery\.Kits\.RM_LiquidReactionDef/)", "Reaction vat",
     "carry_kits"),
    ("tex", r"Machinery/RM_ReactionVat", "Vat art", "carry_kits"),
    ("set", r"^(liquidBathRecipesEnabled|liquidReactionsEnabled|reactionRateMultiplier|hotLiquidEnabled|"
     r"hotLiquidBurnMultiplier|fluidResidueEnabled)$", "Liquid kits", "carry_kits"),
    ("set", r"^legacy$", "Legacy machinery migration", M + "acts only on an old save"),
    ("set", r"^hoseSettingsImported$", "Hose settings import flag", M + "internal one-time migration flag, not a mechanic"),
    # ---- land
    ("def", r"^TerrainDef/RM_(WaterBrine|WaterBoiling|Propane|Acid|Tar|SlimeRed)Deep$", "Liquid grounds", "land_liquids"),
    ("def", r"^TerrainDef/RM_(WaterFrigid|WaterBrackish|WaterMineral|WaterPoisoned|Ammonia|Coolant)Deep$",
     "Six more liquid grounds", "land_liquids_2"),
    ("def", r"^TerrainDef/RM_((FuelSap|Ichor|Ooze|ReactionLiquor)Deep|Churnmud|TarGlass)$", "Odd grounds", "land_liquids_3"),
    ("def", r"^TerrainDef/RM_WaterBoilingShallow$", "Boiling shallows", "land_shores"),
    ("def", r"^TerrainDef/RM_Slime(Green|White|Yellow)Shallow$", "Shallow slime edges", "look_liquids"),
    ("def", r"^TerrainDef/RM_(WaterBrine|WaterBoiling|Propane|Acid|Tar|SlimeRed)Shallow$", "Shallow rims", "land_liquids"),
    ("def", r"^TerrainDef/RM_(WaterFrigid|WaterBrackish|WaterMineral|WaterPoisoned|Ammonia|Coolant)Shallow$",
     "Shallow rims", "land_liquids_2"),
    ("def", r"^TerrainDef/RM_(FuelSap|Ichor|Ooze|ReactionLiquor)Shallow$", "Shallow rims", "land_liquids_3"),
    ("def", r"^(RimMandrake\.FlowWorks\.LiquidTypes\.LiquidDef/|RimMandrake\.FlowWorks\.LiquidTypes\.RM_LiquidBodyDef/)",
     "Liquid registry and named world bodies (the Scald, the Grey Sea...)",
     M + "registry data with no thing of its own; its liquids are the grounds at the land stations, its bodies are "
     "world-map tags"),
    ("def", r"^RM_Liquid_", "Liquid registry rows added by a patch (astrofuel)", M + "as the liquid registry"),
    ("def", r"^GenStepDef/RM_LiquidShores$", "Typed liquid shores", M + "map generation only (the shores of a new map)"),
    ("set", r"^typedLiquidShoresEnabled$", "Typed shores", M + "map generation only"),
    ("set", r"^(liquidHeatPushEnabled|liquidHeatStrength)$", "Hot liquid warms the air", "land_shores"),
    ("def", r"^(TerrainDef/RM_(Water|Slime)_|(ThingDef/)?RM_(Bottle|Bucket|Barrel)_(Rust|Verdigris|Amber|Violet|Chalk)Water$)",
     "Coloured waters and slimes", "many_waters"),
    # RIVERCOLORS_MERGE_RAINBOW_JOINS_THE_FLOW (2026-10-16): its settings section had no coverage row
    ("set", r"^(riverColorsEnabled|waterColor|contagionColor|miasmaColor|wastesColor|rustCathedralColor)$", "River colours",
     M + "the planet-map river water colour (tinted in four biomes), read on the world map"),
    # THIRST_BUILD_OWN_BOTTLES_DUBS_FRIENDLY: behaviour with no look of its own (a need bar, a hediff, jobs)
    ("def", r"^(NeedDef/RM_Thirst|HediffDef/RM_Dehydration|ThoughtDef/RM_Thought_(Thirsty|Parched|Dehydrated|DrankDistilled)"
            r"|JobDef/RM_(DrinkFromTerrain|DrinkFromTank|AdministerWater)|WorkGiverDef/RM_AdministerWater(Prisoner)?"
            r"|ThinkTreeDef/RM_Thirst\w+)$",
     "Thirst (need, dehydration, drinking jobs)", M + "behaviour with no look of its own; proven by validation.py's thirst chain"),
    # THIRST_RULES_BUILD_SALT_OFF_THE_MENU: the ruled drink rules (moods, purges, the salt break) are behaviour too
    ("def", r"^(ThoughtDef/RM_Thought_(DrankSlime|SaltRelief|DrankRough)|HediffDef/RM_(SlimePurge|SlimeNausea|SaltPoisoning)"
            r"|MentalBreakDef/RM_Break_DrinkBrine|MentalStateDef/RM_DrinkBrine|JobDef/RM_(DrinkBrineBinge|DrinkFromContainer"
            r"|DouseFireWithBucket|GatherSnow|DrinkWaterItem)|WorkGiverDef/RM_(DouseFireWithBucket|GatherSnow)"
            r"|ThingDef/RM_BucketSnow|RecipeDef/RM_Melt(SnowBucket|BlueIceIntoBucket|StonewaterIceIntoBucket))$",
     "Thirst rules (slime last resort, salt break, rough drinking, buckets, snow)",
     M + "behaviour with no look of its own; proven by validation.py's thirst rows"),
    ("set", r"^(thirstEnabled|thirstRateMultiplier|thirstHeatScaling|animalsGetThirst|drinkFromTerrain|waterQualityEffects"
            r"|lastResortDrinking|saltBreakEnabled|roughDrinkPenalty|drinkingReserveLitres|bucketFirefighting"
            r"|snowGathering|sanguophageBloodQuenches|filledBottlesPerColonist|pipeFaucetsEnabled)$", "Thirst", M + "as thirst"),
    # PIPE_FAUCET_BUILD_TAP_NAME_NOW_FREE: no frozen station yet (a faucet needs a tank-fed pipe net); four looks
    # (FAUCET_REDRAW_BORROWED_BLEED_WELL, judge verdict infrastructure/state/delegated/2026-10-23/pipe_faucet.json)
    ("def", r"^(ThingDef/RM_PipeFaucet|ThingStyleDef/RM_PipeFaucet_\w+|JobDef/RM_(DrinkFromFaucet|FillAtFaucet)|WorkGiverDef/RM_FillAtFaucetWorkGiver)$",
     "Pipe faucet", M + "no station yet; a faucet on a tank-fed pipe (drink + fill rows owed live)"),
    ("tex", r"FlowWorks/Faucet/", "Pipe faucet", M + "art judged on-pipe at true scale (delegated verdict file)"),
    # SPRINKLER_HEADS_BUILD_PUMP_REQUIRED: no frozen station yet (a head needs a pump net and an hour of game time to show
    # anything); proven by validation.py's sprinkler rows (owed live), art on its own review sheet
    ("def", r"^(ThingDef/RM_SprinklerHead|ThingStyleDef/RM_SprinklerHead_\w+|ThingDef/RM_Mote_SprinklerSpray)$",
     "Sprinkler heads on pipes", M + "no station yet; a pump net plus an hour of spray (validation.py sprinkler rows, owed live)"),
    ("set", r"^(sprinklersEnabled|sprinklerLitresPerCellHour|sprinklerNativeRadius|sprinklerNonWaterEffects|vfeSprinklerAdapterEnabled"
            r"|vfeThirstValve)$", "Sprinkler heads on pipes", M + "as sprinkler heads"),
    ("gizmo", r'^"(Daily budget|Reserve floor): " \+', "Sprinkler heads on pipes", M + "VFE sprinkler valve gizmos (needs VFE Farming)"),
    ("tex", r"FlowWorks/Sprinkler/", "Sprinkler heads on pipes", M + "art on its own true-scale review sheet"),
    ("def", r"^FleckDef/RM_Fleck_Steam_", "Coloured river steam", M + "rises only off a RIVER of a coloured water; no "
     "generated map here has one"),
    ("set", r"^(riverSteamEnabled|puffRateMultiplier)$", "River steam", M + "as coloured river steam"),
    ("def", r"^TerrainDef/RM_DeepSand$", "Deep sand", "land_deepsand"),
    ("tex", r"^Terrain/Surfaces/RM_DeepSand\.png$", "Deep sand ground art", "land_deepsand"),
    ("def", r"^TerrainDef/RM_Swale$", "Swale", "land_swale"),
    ("tex", r"Canals/RM_Swale", "Swale art", "land_swale"),
    ("set", r"^swale", "Swale", "land_swale"),
    # ---- rivers: looks on the main map, mechanics on map R
    ("def", r"^(TerrainDef/RM_FordStones|TerrainAffordanceDef/RM_Fordable)$", "Ford stones", "river_ford"),
    ("tex", r"Surfaces/RM_FordStones", "Ford stone art", "river_ford"),
    ("tex", r"Rivers/RM_FerryRope", "Ferry rope art (drawn only between paired posts)", "R:r_ferry"),
    ("tex", r"Rivers/RM_(SluiceBox|PanningSpot)", "Sluice box and panning art", "land_panning"),
    ("tex", r"Rivers/", "Bank works art", "river_works_looks"),
    ("tex", r"UnderLiquid/RM_HiddenBodySign", "Body-under-liquid sign art (installed; no code draws it yet)",
     M + "no code draws a corpse sign yet, so there is nothing to show"),
    ("tex", r"FlowWorks/Weir/", "Weir art: four looks, per heading, joined wall, water overlay", "river_works_looks"),
    ("def", r"^ThingStyleDef/RM_BankWeir_(Scrapper|Industrial|Modern|Futuristic)$", "Weir looks", "river_works_looks"),
    ("def", r"^ThingDef/RM_(BankWeir|BankStake|SiltTrap|FerryPost)$", "Bank works", "river_works_looks"),
    ("def", r"^(ThingDef/RM_(SluiceBox|PanningSpot)|JobDef/RM_PanForPlacerJob|WorkGiverDef/RM_PanForPlacer)$",
     "Sluice box and panning", "land_panning"),
    ("def", r"^RimMandrake\.FlowWorks\.Quarry\.RM_PlacerPoolDef/", "River placer minerals", "R:r_placer"),
    ("set", r"^(sluiceBoxEnabled|panningEnabled|placerFloodRefill|placerStockPercent|sluiceYieldMultiplier|"
     r"panningYieldMultiplier)$", "Placer mining", "R:r_placer"),
    ("def", r"^RimMandrake\.FlowWorks\.Rivers\.RM_RiverDriftDef/", "River drift by biome", "R:r_weir"),
    ("set", r"^(riverWorksEnabled|surfaceCurrentEnabled|currentStrength|centreTicksPerCell|marginTicksPerCell|"
     r"itemDriftFactor|scaleWithRiverSize|carryAnimals|carryStrangers|carryItems|washOffMapEdge|washedAwayM..Days|"
     r"takenByLandTraceEnabled|crossingHazardsEnabled|bruiseChancePerStep|dropChancePerStep)$",
     "The current carries and sweeps away", "R:r_current"),
    ("set", r"^(fordsEnabled|pathfinderAvoidsCurrents)$", "Fords and route-finding round currents", "R:r_ford"),
    ("set", r"^(bankWorksEnabled|wearRateMultiplier|weirPoolLength|weirCapturesFloating|weirHeldCatchCap|"
     r"weirWhiteWater|flotsamEnabled|flotsamPerDay)$", "Weir pool and catch", "R:r_weir"),
    ("set", r"^(breachEnabled|breachHpFraction|breachWashesCatch|breachWashCells|floodSurgeEnabled|countSeasonalFloods|"
     r"countTorrentialRainFloods)$", "Floods and breaches", "R:r_breach"),
    ("set", r"^(stakeSnapTicksPerCell|stakeLineLevee)$", "Stake-line levee", "R:r_stakes"),
    ("set", r"^silt", "Silt trap", "R:r_silt"),
    ("set", r"^ferry", "Ferry rope", "R:r_ferry"),
]


# ------------------------------------------------------------------------------------------------ inventory
def _src_files(ext, root):
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ("bin", "obj", "__pycache__", "SelfTest")]
        for f in fn:
            if f.endswith(ext):
                yield os.path.join(dp, f)


def inventory(mod=HERE):
    """-> [(kind, name, source)] derived from the mod's files."""
    items, seen = [], set()

    def add(kind, name, src):
        if (kind, name) not in seen:
            seen.add((kind, name))
            items.append((kind, name, src))
    for p in sorted(glob.glob(os.path.join(mod, "Defs", "**", "*.xml"), recursive=True)):
        try:
            root = ET.parse(p).getroot()
        except ET.ParseError:
            add("def", "UNPARSEABLE/" + os.path.relpath(p, mod), p)
            continue
        for d in root:
            if isinstance(d.tag, str) and d.get("Abstract", "").lower() != "true" and d.findtext("defName"):
                add("def", "%s/%s" % (d.tag, d.findtext("defName")), os.path.relpath(p, mod))
    defined = {n.split("/", 1)[1] for k, n, _ in items}
    for p in sorted(glob.glob(os.path.join(mod, "Patches", "**", "*.xml"), recursive=True)):
        txt = re.sub(r"<!--.*?-->", " ", open(p, encoding="utf-8", errors="replace").read(), flags=re.S)
        for dn in re.findall(r"<defName>(RM_\w+)</defName>", txt):
            if dn not in defined and "<value>" in txt:
                add("def", "patch-added/%s" % dn, os.path.relpath(p, mod))
    # Scribe_Collections too: the per-liquid and per-machine on/off lists are settings (they were invisible here)
    rx = re.compile(r'Scribe_(?:Values|Collections)\.Look\(ref (\w+),')
    for p in sorted(_src_files(".cs", os.path.join(mod, "Source"))):
        b = os.path.basename(p)
        if "Settings" in b or b == "RimMandrakeFlowWorksMod.cs":
            txt = open(p, encoding="utf-8", errors="replace").read()
            for f in rx.findall(txt):
                add("set", f, os.path.relpath(p, mod))
    grx = re.compile(r'defaultLabel\s*=\s*([^;\n]+)')
    for p in sorted(_src_files(".cs", os.path.join(mod, "Source"))):
        for g in grx.findall(open(p, encoding="utf-8", errors="replace").read()):
            add("gizmo", g.strip().rstrip(",").strip(), os.path.relpath(p, mod))
    tex_root = os.path.join(mod, "Textures")
    for p in sorted(glob.glob(os.path.join(tex_root, "**", "*.png"), recursive=True)):
        add("tex", os.path.relpath(p, tex_root).replace(os.sep, "/"), "Textures")
    # Slim clones exclude *.png via sparse-checkout (skip-worktree 'S' in git ls-files -v); read tracked
    # skip-worktree PNGs from git so coverage checks the real texture set instead of going blind.
    if os.path.isdir(os.path.join(mod, "Defs")):
        try:
            r = subprocess.run(["git", "-C", mod, "-c", "core.quotepath=false", "ls-files", "-v", "--", "Textures"],
                               capture_output=True, text=True, check=False)
            if r.returncode == 0:
                for line in r.stdout.splitlines():
                    if line.startswith("S ") and line.endswith(".png"):
                        rel = line[2:].replace("\\", "/")
                        if rel.startswith("Textures/"):
                            add("tex", rel[len("Textures/"):], "Textures")
        except OSError:
            pass
    return items


def classify(items, rules=FEATURES):
    """-> ({rule index: [item]}, [uncovered item])."""
    got, unc = {}, []
    for it in items:
        k, name = it[0], it[1]
        if name.startswith("patch-added/"):
            name = name.split("/", 1)[1]
        if name.startswith("UNPARSEABLE/"):     # a broken Defs file is never covered (its path could match a loose rule)
            unc.append(it)
            continue
        for i, (kind, rx, _, _) in enumerate(rules):
            if kind == k and re.search(rx, name):
                got.setdefault(i, []).append(it)
                break
        else:
            unc.append(it)
    return got, unc


def where(target, num, river_ids):
    """A rule's target -> its place on the map, as the owner reads it."""
    if target.startswith("matrix: "):
        return "no station", target[len("matrix: "):]
    if target == "V":
        return "V", "the pits visuals block"
    if target == "F":
        return "F", "the Architect menu, in the free area"
    if target.startswith("R:"):
        i = target[2:]
        return ("R%d" % (river_ids.index(i) + 1)) if i in river_ids else "R?", "map R"
    return ("%d" % num[target]) if target in num else "?", ""


def check_targets(S, river_ids, rules=FEATURES):
    """Every rule names a station that exists (a renamed station must not leave a row pointing nowhere)."""
    ids = {s["id"] for s in S}
    bad = []
    for kind, rx, feat, t in rules:
        if t.startswith("matrix: ") or t in ("V", "F"):
            continue
        if t.startswith("R:"):
            if t[2:] not in river_ids:
                bad.append("%s -> %s" % (feat, t))
        elif t not in ids:
            bad.append("%s -> %s" % (feat, t))
    return bad


# sanity floor per kind (measured 2026-10-22: 492 defs, 328 settings, 45 gizmos, 488 textures): an inventory that cannot see
# the mod (moved Defs/, renamed Source/) would otherwise read "0 uncovered" -- a blind pass
INVENTORY_FLOOR = {"def": 250, "set": 150, "gizmo": 20, "tex": 250}


def write(S, path=OUT, items=None):
    import review_map_rivers as RV
    river_ids = [s["id"] for s in RV.STATIONS]
    items = inventory() if items is None else items
    got, unc = classify(items)
    bad = check_targets(S, river_ids)
    num = {s["id"]: s["n"] for s in S}
    kinds = ("def", "set", "gizmo", "tex")
    count = {k: sum(1 for it in items if it[0] == k) for k in kinds}
    blind = ["inventory saw only %d %s items (floor %d): the instrument is blind, not the mod covered" % (count[k], k, f)
             for k, f in sorted(INVENTORY_FLOOR.items()) if count[k] < f]
    shown = set(num) & {r[3] for r in FEATURES}
    no_station = [s for s in S if s["id"] not in shown]
    md = ["# FlowWorks review map - feature coverage", "",
          "Generated by `review_map.py --plan` from `review_map_coverage.py` (inventory read off disk; feature rules "
          "there). Do not hand-edit: change the rules or the stations and re-plan.", "",
          "## Live build (one driver, the 22-mod `ratchet_pilot` tier, bridge held, game Playing)", "", "```"]
    md += LIVE_CMD + ["```", "", "Expected runtime: " + RUNTIME.format(n=len(S)), "",
                      "Then `review_map.py --goto N` (or `--rivers --goto R3` on the river save) frames a station; "
                      "`--labels` / `--rivers --labels` re-pin labels after a load.", "",
                      "## Which file is the live review map", "",
                      "`review_map.py` is the live map builder (`--plan/--build/--goto/--labels/--clear/--save`, and "
                      "`--rivers` for map R in `review_map_rivers.py`). `human_review.py` is NOT a second map: it is the "
                      "feature sheet (browser) and the status data layer `review_map.py` reads, so no consolidation was "
                      "needed; the method doc's per-mod `human_review.py` builder role is `review_map.py` here.", "",
                      "## Rivers: a separate map", "",
                      "Every river mechanic reads the river current, which is copied from the map's river flow map, which "
                      "only map generation writes. Painted river ground (the main map) has no current: a weir never pools, "
                      "nothing is carried, a ferry rope never matters, a flood breaches nothing. So the main map keeps the "
                      "bank works as LOOKS (stations `river_ford`, `river_works_looks`, `land_panning`, labelled so), and "
                      "the mechanics are map R: `northstar/river_site.py` founds a colony on a river tile, then "
                      "`review_map.py --rivers --build` anchors eight stations on that river's real crossings "
                      "(`review_map_rivers.river_anchors`) and saves a second keeper. river_site.py vanishes the main "
                      "map's colonists, so the main save is written first.", "",
                      "## Counts", "",
                      "Inventory: %d defs, %d Mod Settings fields, %d gizmo labels, %d textures = %d items, grouped into "
                      "%d features. Stations: %d on the main map + %d on map R + the V block (39 plots). Uncovered items: "
                      "**%d**. Rule targets that name no station: **%d**." % (
                          count["def"], count["set"], count["gizmo"], count["tex"], len(items), len(got),
                          len(S), len(river_ids), len(unc), len(bad)), ""]
    if blind:
        md += ["## INVENTORY BLIND (fails the plan)", ""] + ["- " + b_ for b_ in blind] + [""]
    if unc:
        md += ["## UNCOVERED (add a rule or a station)", ""] + ["- %s `%s` (%s)" % it for it in unc] + [""]
    if bad:
        md += ["## Rules pointing at no station", ""] + ["- " + b for b in bad] + [""]
    md += ["## Feature inventory -> station", "",
           "| # | feature | kind | station | items | source |", "|---|---|---|---|---|---|"]
    matrix = []
    for i, (kind, rx, feat, t) in enumerate(FEATURES):
        its = got.get(i, [])
        if not its:
            continue
        st, note = where(t, num, river_ids)
        names = ", ".join(sorted(it[1].split("/")[-1] for it in its))
        if len(names) > 300:
            names = names[:300] + " ... (%d in all)" % len(its)
        srcs = ", ".join(sorted({it[2] for it in its}))[:120]
        md.append("| %d | %s | %s | %s | %s | %s |" % (i + 1, feat, kind, st if st != "no station" else "-",
                                                        names.replace("|", "/"), srcs.replace("|", "/")))
        if st == "no station":
            matrix.append((feat, len(its), note))
    md += ["", "## Features with no station (and why)", ""]
    md += ["- **%s** (%d items): %s" % m_ for m_ in matrix] + [""]
    md += ["## Stations whose feature is shown by setup alone", "",
           "These stations exist for a feature-sheet FEATURE or a staged mechanism the rules above do not name by an "
           "inventory item (a mechanism made of code paths, not defs): " +
           ", ".join("%d %s" % (s["n"], s["id"]) for s in no_station) + ".", ""]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    return dict(path=path, items=len(items), features=len(got), uncovered=len(unc) + len(bad) + len(blind),
                matrix=len(matrix))


# ------------------------------------------------------------------------------------------------ the walk map
# RIMMANDRAKE_REBUILD_FLOWWORKS_WALK_MAP_OLD_CODED_AND_STRANGE: the walk map (northstar/walk_map.py) against the list of what
# it must show (northstar/walk_principles.py, page design/concepts/FlowWorks/version/walk_brief/station_principles.md).
PRINCIPLES_MD = os.path.join(HERE, "..", "..", "..", "design", "concepts", "FlowWorks", "version", "walk_brief", "station_principles.md")
LOCKED = os.path.join(HERE, "..", "..", "..", "design", "concepts", "FlowWorks", "version", "locked_bars.json")
VERSION_DIR = os.path.dirname(LOCKED)
WALK_FROM_STAGES = ("pre_human", "his_walk", "passed")  # from pre_human on, the walk map is built for the current version


def walk_locked_bars(walk_version=None, cur_version=None, stage=None, cur_ids=None, prev_ids=None):
    """-> (bar ids the walk must place, note, problems). The walk map serves the locked bars of the version it was built
    for (walk_principles.WALK_VERSION). A later version that is locked but not yet at its walk build (stage before
    pre_human) owes no station: the walk is checked on its own version's bars (version/previous/<v>/locked_bars.json).
    From pre_human on, a walk of an older version is a problem, checked on the current bars. Pure when every argument
    is given; else it reads the files."""
    import json
    if walk_version is None:
        import walk_principles as WP
        walk_version = WP.WALK_VERSION
    if cur_version is None or stage is None:
        with open(os.path.join(VERSION_DIR, "VERSION.json"), encoding="utf-8") as f:
            cur_version = cur_version or json.load(f)["version"]
        if stage is None:
            with open(os.path.join(VERSION_DIR, "stage_record.json"), encoding="utf-8") as f:
                rec = json.load(f)
            stage = rec["stage"] if rec.get("version") == cur_version else "UNREADABLE"
    if cur_ids is None:
        with open(LOCKED, encoding="utf-8") as f:
            cur_ids = json.load(f)["ids"]
    if walk_version == cur_version:
        return list(cur_ids), "the walk serves the current version %s" % cur_version, []
    if stage in WALK_FROM_STAGES or stage not in ("intake", "designer", "preflight", "offline_build", "blind_challenge",
                                                  "in_game"):
        return list(cur_ids), "", ["the walk map serves version %s, but version %s stands at stage %s, where its walk is "
                                   "built: give every new bar a principle and a station, then set WALK_VERSION"
                                   % (walk_version, cur_version, stage)]
    if prev_ids is None:
        pf = os.path.join(VERSION_DIR, "previous", walk_version, "locked_bars.json")
        prev_ids = {}
        if os.path.exists(pf):
            with open(pf, encoding="utf-8") as f:
                prev_ids[walk_version] = json.load(f)["ids"]
    if walk_version not in prev_ids:
        return list(cur_ids), "", ["the walk map serves version %s, and no locked bars of %s are on record"
                                   % (walk_version, walk_version)]
    owed = [b for b in cur_ids if b not in set(prev_ids[walk_version])]
    return list(prev_ids[walk_version]), ("the walk serves version %s; version %s stands at %s, before its walk build, and "
                                          "owes a station for %d new bar(s)" % (walk_version, cur_version, stage,
                                                                                len(owed))), []


def walk_coverage(stations=None, principles=None, not_on_walk=None, locked=None, md_text=None):
    """-> (lines, problems). Each principle names a station; each station shows one listed principle; each locked bar is
    served by a principle or listed as not on the walk with why; no sign carries a code name; the page lists every
    principle id. Pure when every argument is given; else it reads the files."""
    import json
    import sys as _sys
    ns = os.path.join(HERE, "northstar")
    if ns not in _sys.path:
        _sys.path.insert(0, ns)
    import walk_principles as WP
    import walk_map as WM
    stations = WM.plan().stations if stations is None else stations
    principles = WP.PRINCIPLES if principles is None else principles
    not_on_walk = WP.NOT_ON_THE_WALK if not_on_walk is None else not_on_walk
    probs = []
    note = ""
    if locked is None:
        locked, note, probs = walk_locked_bars()
    if md_text is None:
        md_text = open(PRINCIPLES_MD, encoding="utf-8").read() if os.path.exists(PRINCIPLES_MD) else ""
    ids = [p["id"] for p in principles]
    by = {}
    for st in stations:
        if st.get("shows") not in ids:
            probs.append("station %s %r shows no listed principle (%r)" % (st["n"], st.get("short"), st.get("shows")))
        else:
            by.setdefault(st["shows"], []).append(st["n"])
    lines = [note] if note else []
    for p in principles:
        got = by.get(p["id"], [])
        lines.append("%-18s %-60s stations %s" % (p["id"], p["title"][:60], ", ".join(map(str, got)) or "NONE"))
        if not got:
            probs.append("principle %s (%s) has no station" % (p["id"], p["title"]))
        if "`%s`" % p["id"] not in md_text:
            probs.append("principle %s is not on the page %s" % (p["id"], os.path.basename(PRINCIPLES_MD)))
    served = {b for p in principles for b in p["bars"]}
    for b in locked:
        if b not in served and b not in not_on_walk:
            probs.append("locked bar %s: no principle serves it and it is not listed as not on the walk" % b)
        if b in served and b in not_on_walk:
            probs.append("locked bar %s is both served and listed as not on the walk" % b)
    for b in list(served) + list(not_on_walk):
        if b not in locked:
            probs.append("bar %s is not a locked bar of this version" % b)
    probs += WM.sign_problems(stations)
    return lines, probs


if __name__ == "__main__":
    import sys as _sys
    if _sys.argv[1:2] == ["walk"]:
        _lines, _probs = walk_coverage()
        print("\n".join(_lines))
        for _p in _probs:
            print("PROBLEM:", _p)
        print("WALK COVERAGE: %d lines, %d problems" % (len(_lines), len(_probs)))
        _sys.exit(1 if _probs else 0)
    print("usage: review_map_coverage.py walk   (the inventory coverage runs from review_map.py --plan)")
    _sys.exit(2)
