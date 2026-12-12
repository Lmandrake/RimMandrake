using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    // ════════════════════════════════════════════════════════════════════
    // MOD_OPTIONS_RETROFIT_1 — Mod Settings for the Environmental Hazards
    // kit (ALPHA_MECHANICS_KIT_1).
    //
    // Precedent: src/RimMandrake/GelatinousSlime/Source/SlimeMod.cs and
    // src/RimMandrake/Greentide/Source/RM_GreentideMod.cs.
    //
    // This whole assembly is a MECHANICS KIT: every mechanism here is inert
    // until some ThingDef/HediffDef/GameConditionDef/AbilityDef somewhere
    // opts in via a CompProperties or DefModExtension — this assembly names
    // no content of its own. There is therefore nothing to expose per-def
    // (that is authoring, not a player option); what belongs here is a
    // master switch per mechanism so a player who finds one hazard mod's
    // use of this kit too much (or too little) can turn just that piece
    // down, plus one global intensity dial that scales every damage number
    // the kit deals together, since a modder normally tunes them as one set.
    //
    //   1. gasEmittersEnabled — CompActiveGasEmitter. Off: emitters never
    //      burst, so no new gas clouds spawn from this comp (gas already
    //      spawned by something else is unaffected by this toggle).
    //   2. gasEffectsEnabled — Gas_Damaging / Gas_Transmuting. Off: a gas
    //      cloud (however it got there) sits and expires without damaging,
    //      afflicting or transmuting anything.
    //      screenStopsSporesEnabled (SCREEN_STOPS_SPORES_1) — inside an aerosol
    //      screen's dome (Scarlands) Gas_Damaging does nothing either.
    //   3. areaAttacksEnabled — HediffComp_PeriodicAreaAttack. Off: a
    //      carrier with the hediff stops pulsing damage; the hediff itself
    //      is untouched.
    //   4. latentHazardArmingEnabled — GameCondition_ArmLatentHazard. Off:
    //      the condition runs (weather/temperature/etc. it also drives, if
    //      any, still apply) but never arms a fresh hediff onto anyone.
    //   5. environmentalDamageEnabled — the pawn-damaging half of
    //      GameCondition_EnvironmentalWeather (GameConditionTick's sweep and
    //      DoCellSteadyEffects' item-rot/plant-kill). The condition's
    //      weather/temperature/density overrides are structural to whatever
    //      scripted the condition and are left alone — the safe coarse gate
    //      is the damage, not the whole condition.
    //   6. scaledExplosionsEnabled — DeathActionWorker_ScaledExplosion. Off:
    //      a creature with this death action just dies, no explosion.
    //   7. targetedHediffAbilityEnabled — CompAbilityEffect_
    //      TargetedHediffAffliction. Off: casting the ability does nothing.
    //   8. biomeGlowMultiplierEnabled — BiomeGlowPatches. Off: a biome that
    //      opts into darkening keeps vanilla's ordinary sun glow.
    //   9. hazardDamageMultiplier — global scalar on every damage/severity
    //      amount the mechanisms above deal (never on cadence, radius or
    //      chance — those stay whatever the def author tuned).
    //  10. weatherPulseEnabled — RM_GameCondition_WeatherPulse /
    //      RM_Plant_FlashFlora (FORGE_MECHANICS_1 F1). Off: the condition
    //      stops rolling for a new burst and stays on its calm base
    //      weather permanently (a burst already in progress finishes
    //      rather than snapping off under a pawn's feet); flash-growth
    //      plants stop reading the burst window and grow at their normal
    //      (unmultiplied) rate instead of being stuck at the "outside
    //      window" penalty forever.
    //  11. localGrowthAuraEnabled — RM_HediffComp_LocalGrowthAura
    //      (MIASMA_MECHANICS_1 M5, "Loam-lunged"). Off: a carrier stops
    //      nudging nearby plant growth; the hediff itself is untouched.
    //  12. periodicInspirationEnabled — RM_HediffComp_PeriodicInspiration
    //      (MIASMA_MECHANICS_1 M5, "Mother-dreamed"). Off: a carrier stops
    //      rolling for a random vanilla Inspiration.
    //  13. wardenCrecheScattererEnabled — RM_ScattererValidator_
    //      BrineShallowWater (MIASMA_MECHANICS_1 M6). WORLDGEN-AFFECTING:
    //      off means RM_GenStep_CrecheScatterer finds no valid site on any
    //      map generated while it is off, so no crèche marker or anchored
    //      pawn is ever placed on that map — already-generated maps and
    //      their existing markers/pawns are unaffected either way.
    //  14. crecheDespoilMemoryEnabled — RM_CompCrecheMarker /
    //      RM_MapComponent_CrecheMemory (MIASMA_MECHANICS_1 M6, §8). Off:
    //      a despoiled marker still flips its own despoiled flag (flavor,
    //      inspect string), but the map-wide manhunter-chance factor is
    //      never registered or applied.
    //  15. bubbleSailorScattererEnabled — RM_ScattererValidator_NearThingDef
    //      (SCALD_MECHANICS_1 S5). WORLDGEN-AFFECTING: off means
    //      RM_GenStep_ScaldSailScatterer finds no valid site on any map
    //      generated while it is off, so no sail-cluster pawn is ever
    //      placed near a vent on that map — already-generated maps and
    //      their existing placements are unaffected either way.
    //  16. strandingPoolsEnabled — RM_MapComponent_StrandingPools /
    //      RM_JobGiver_ReturnToWater (MIASMA_MECHANICS_1 M3). Off: no new
    //      pool is ever detected after a recede, no stranded creature is
    //      ever spawned, and every already-tracked pool freezes in place
    //      (no further decay, no despawn fallback, no return-to-water jobs)
    //      until this is turned back on — never a silent despawn just from
    //      toggling the option off.
    //  17. livingBolesEnabled — RM_GenStep_LivingBoles (GREENTIDE_MECHANICS_2
    //      M12). WORLDGEN-AFFECTING: off means no Greatbole is placed on any
    //      map generated while it is off. Maps already generated keep
    //      whatever bole they already have.
    //  18. livingRegrowthEnabled — RM_MapComponent_LivingRegrowth
    //      (GREENTIDE_MECHANICS_2 M12). Off: every already-registered bole
    //      freezes exactly where it is — no new regrow timer is scheduled,
    //      no creak warning fires, no crush/eject pulse lands — until this
    //      is back on. Mining, sealing and the bole's own presence are
    //      unaffected either way.
    //  18a. livingRegrowthRateMultiplier — same mechanism. Scales the
    //      per-cell regrow-days roll before it's applied to the tick clock;
    //      1x is the def's own authored days, higher is slower healing.
    //      GREATBOLE_BARK_EDGE_ART_1's "a number is the experience" tunable.
    //  19. rootCausewaysEnabled — RM_GenStep_RootCauseways
    //      (GREENTIDE_MECHANICS_2 M9). WORLDGEN-AFFECTING: off means no
    //      causeway network is painted on any map generated while it is
    //      off. Maps already generated keep whatever network they already
    //      have.
    //  21. dryAirBlowerEnabled — RM_CompDryFieldEmitter
    //      (GREENTIDE_MECHANICS_2 M2). Off: a built dry-air blower stops
    //      holding back plant growth and repelling wild animals in its
    //      doorway arc; it still draws power/fuel and cools the room behind it.
    //  21a. dryAirBlowerCoolingEnabled / dryAirBlowerCoolingStrength /
    //      dryAirBlowerPowerWatts — RM_CompBlowerRoomCooler
    //      (BLOWER_ROOM_COOLER_1). The blower cools the enclosed room behind it
    //      toward its target temperature and never heats any room. Strength in
    //      heat units per second (vanilla cooler: 21), power in watts while
    //      cooling; PROVISIONAL 14 and 250. Off: no cooling, low power draw.
    //  22. treeFallEnabled — RM_TreeFallUtility.FellTree (GREENTIDE_MECHANICS_2
    //      M6). Single choke point for all three fellers: off means a
    //      cracking giant tree stops rolling/warning, the Shatterer's own
    //      area aura stops felling trees it damages, and a Gnawer stops
    //      seeking a trunk to chew — an already-falling/mid-chew tree at the
    //      moment this is toggled off simply never completes; nothing is
    //      forced upright again.
    //  23. breaklightEnabled — RM_IncidentWorker_Breaklight
    //      (GREENTIDE_MECHANICS_2 M5). Off: the Breaklight clearing event
    //      never fires (CanFireNowSub refuses outright); an occurrence
    //      already in progress runs to its own scheduled end rather than
    //      snapping off under a pawn's feet, same posture every other timed
    //      condition in this kit takes.
    //  24. steamDevilEnabled — RM_WanderingVortex / RUT_IncidentWorker_
    //      SteamDevil (GREENTIDE_MECHANICS_2 M3 remainder). Off: the
    //      incident never fires (CanFireNowSub refuses outright) and any
    //      steam devil already wandering the map goes inert in place —
    //      stops moving, damaging and felling trees — rather than vanishing
    //      out from under a pawn; it simply never dissipates or resumes
    //      until this is back on.
    //  25. sporeCloudEnabled — RM_IncidentWorker_SporeCloud
    //      (ROT_SPORECLOUD_PORT_1, RimUtinni RotSporeKit). Off: the incident
    //      never fires (CanFireNowSub refuses outright); a spore cloud
    //      already settled over a map runs to its own scheduled end rather
    //      than snapping off under a pawn's feet, same posture as
    //      breaklightEnabled.
    //  26. acceleratedRotEnabled — RM_MapComponent_AcceleratedRot
    //      (ROT_DECAY_HARVEST_1). Off: a biome carrying
    //      RM_AcceleratedRotExtension stops accelerating rot and thinning
    //      outdoor filth entirely; everything rots at vanilla's own rate.
    //  27. acceleratedRotItemMultiplier / acceleratedRotCorpseMultiplier —
    //      the SAME mechanism's rate dials, separated because a corpse and a
    //      dropped item read very differently at the same multiplier. Both
    //      only ever ADD to vanilla's own rot tick, never replace it.
    //  28. livingProduceHeatEnabled — RM_MapComponent_LivingProduce
    //      (ROT_DECAY_HARVEST_1). Off: a def carrying
    //      RM_LivingProduceExtension stops pushing any heat into its room;
    //      it still rots, ferments, or does whatever else it already did.
    //  29. warmGroundEnabled — RM_MapComponent_WarmGround
    //      (ROT_WARM_MAT_1). Off: a biome carrying RM_WarmGroundExtension
    //      stops heating its mat-floored rooms entirely; those rooms need
    //      heaters like anywhere else. Nothing else about the mat terrain
    //      (growing, beauty, walking on it) changes either way.
    //  30. warmGroundOffsetCelsius — the SAME mechanism's warmth dial, in °C
    //      above the outdoor temperature. It scales both the temperature the
    //      mat aims a room at AND how much heat the mat can actually deliver
    //      per sweep, so the dial moves the whole mechanism coherently
    //      instead of moving a ceiling a cold room never reaches. The
    //      absolute cap (21 °C) is authoring, not a player option — the mat
    //      is never a comfortable room on its own in real cold.
    //  31. sheenExposureEnabled — RM_HediffComp_SheenExposure
    //      (ROT_SHEEN_WEATHER_1, RimUtinni RotSporeKit "the Sheen"). Off: the
    //      RUT_SheenCoating hediff (and the RUT_SporeFlesh it can seed) stops
    //      accruing from Sheen-fall weather entirely, everywhere. The three
    //      reskinned Sheen weathers themselves (the ban-3 fix) are pure
    //      cosmetic WeatherDefs and keep occurring either way.
    //  32. livePrepStrictViability — the Rot's live preparations
    //      (ROT_LIVE_PREPARATIONS_1, "viability: strict/lenient"). The
    //      kit's own settings law says ban 4 is never fully off, so this is
    //      a two-position dial, not an off switch. Strict (shipped): a
    //      live-prep item carrying RM_LivePrepExtension is ruined by cold
    //      exactly as its vanilla CompTemperatureRuinable says — a fridge
    //      kills it. Lenient: temperature stops ruining those items at all,
    //      and they still expire on their CompLifespan clock. Nothing else
    //      that uses CompTemperatureRuinable (eggs, fermenting) is touched
    //      in either position.
    //  33. treasureConscienceEnabled — RM_TreasureConscienceDef /
    //      RM_Patch_TreasureSaleConscience (ROT_LIVE_PREPARATIONS_1, owner
    //      card 6). Off: selling items marked as some conscience's treasure
    //      no longer gives its memory thought to carriers of that
    //      conscience's hediffs. Thoughts already held run out on their own
    //      normal duration rather than being stripped.
    //  34. sunlightScaldEnabled — RM_HediffComp_SunlightScald
    //      (ROT_LIVE_PREPARATIONS_1, the Sheenblood symbiont's cost). Off: a
    //      carrier's scald severity freezes exactly where it is — never
    //      reset to zero, so turning this back on resumes rather than
    //      forgiving. The hediff's own stages are untouched.
    //  35. mirrorPoolsEnabled — RM_GenStep_ScatterPools (FEVER_WOOD_MECHANICS_1
    //      F1). WORLDGEN-AFFECTING: off means no mirror pools are painted on
    //      any map generated while it is off. Maps already generated keep
    //      whatever pools they already have.
    //  36. leachmossEnabled — RM_LeachmossWildSpawnGatePatch
    //      (DESERT_LEACHMOSS_BUILD_1). Off: RM_Leachmoss stops being offered
    //      by the wild-plant spawner on any map, for both initial seeding
    //      and later regrowth — checked live, so it takes effect the moment
    //      this is toggled, not only on the next map generated. Any moss
    //      already growing is left standing; it simply never re-takes an
    //      emptied cell and never appears on fresh ground until this is
    //      back on.
    //  37. contactVenomEnabled — CompContactVenom /
    //      MapComponent_ContactVenom (VENOMVINE_CONTACT_VENOM_BUILD_1). Off:
    //      a plant built to scratch whoever stands in it stays exactly where
    //      it is and goes inert — it still grows, still costs path, still
    //      blocks, still gets cut, it simply never scratches. Every per-pawn
    //      contact clock already running FREEZES rather than clearing, so
    //      turning this back on resumes instead of forgiving; venom a pawn
    //      already carries decays on its own hediff clock either way.
    //  38. contactVenomScratchMultiplier — the SAME mechanism's damage dial,
    //      applied on top of hazardDamageMultiplier (the two multiply).
    //      Separate from the kit-global because the venom dose is
    //      proportional to damage actually dealt, so this one dial moves both
    //      the injury and how fast the poison builds, and a player who wants
    //      only THIS hazard softened should not have to soften every hazard
    //      in the kit. At 0 the scratch is skipped outright, so no venom is
    //      delivered at all.
    //  39. contactVenomLethal — whether contact venom can finish a pawn.
    //      lethalSeverity is a HediffDef field the engine reads directly, so
    //      this cannot be an XML toggle: on (shipped), the venom reaches its
    //      own lethal threshold and kills, which is what lying down in a
    //      stand for a day costs. Off: severity is held just below that
    //      threshold after every scratch, so the venom still hurts, still
    //      disables and still has to be waited out — it just never finishes
    //      anyone. Turning it off never heals a carrier already past the
    //      threshold; it only stops pushing.
    //  40. bodySizeBarrierEnabled — RM_CompBodySizeBarrier /
    //      RM_MapComponent_BodySizeBarrier / RM_BodySizeBarrierPatches
    //      (VENOMVINE_FORTRESS_PASSABILITY_1). Off: a plant built as a
    //      size-gated barrier stops gating — it still grows, still scratches
    //      if it also carries contact venom, still costs its own pathCost,
    //      but every pawn routes and moves through it on the same terms.
    //      Both hooks read this flag on their first line, so turning it off
    //      also removes the cost of consulting them. Takes effect at once,
    //      on every map: nothing is baked at map generation.
    //  41. bodySizeBarrierThreadCostMultiplier — how heavily a
    //      middle-band pawn (big enough to be slowed, small enough to get
    //      through) is charged per cell inside a barrier. The BLOCK is not
    //      on this dial and cannot be tuned away here, because "larger ones
    //      simply cannot" is the mechanic rather than its difficulty; this
    //      only moves what threading one costs the creatures that can. At 0
    //      a barrier is free to walk through for anything not outright
    //      blocked.
    //  42. glasswalkSlipEnabled — RM_MapComponent_GlasswalkSlip
    //      (SUMP_WALKWAYS_1). Off: a floor tagged RM_SlipperyWalkway (the
    //      Sump's RM_Glasswalk) never stuns a hurrying/hauling pawn; the
    //      terrain's own permanent speed cap (its pathCost) is untouched
    //      either way — that half needs no toggle since it is a plain
    //      TerrainDef field, not a mechanism this kit runs.
    //  43. glasswalkSlipChancePerSweep — the SAME mechanism's chance dial,
    //      rolled once per eligible pawn every 60-tick sweep. At 0, behaves
    //      identically to the toggle above being off.
    //  44. tarCoatingEnabled — RM_Comp_TarCoatingSource (SUMP_TAR_NASTINESS_1
    //      §1). Off: a Thing built to splash a tar filth coating around
    //      itself (belch events, a surfacing beast) stops splashing; tar
    //      already tracked onto the ground by ordinary foot traffic
    //      (SUMP_WALKWAYS_1's own generatedFilth wiring) is a separate
    //      vanilla mechanism and keeps working either way.
    //  45. tarredHediffEnabled — RM_MapComponent_CarriedFilthHediffLink /
    //      RM_HediffComp_CarriedFilthExposure (SUMP_TAR_NASTINESS_1 §2).
    //      Off: nobody newly carrying tar filth is given the tarred hediff,
    //      and a carrier already afflicted stops accruing OR healing
    //      severity — frozen exactly where it is, not cleared, until this
    //      is back on.
    //  46. warblingGlowEnabled — RM_Comp_WarblingGlow (SUMP_GASLIGHT_1 §2).
    //      Off: a lamp or statue built with this comp stops animating and
    //      simply glows at its sibling CompGlower's own static base color
    //      and radius — same as any plain glower — rather than the warbling
    //      pulse. Scrubbing tar and crafting Sumpgas (the reaction itself)
    //      are untouched either way.
    //  47. warblingGlowSpeedMultiplier — the SAME mechanism's tempo dial.
    //      Never changes hue range, radius range or brightness range — only
    //      how fast the two sine waves cycle. At a very small value the
    //      light reads as nearly static without being a hard off.
    //  48. waterTruceRetributionEnabled — RM_MapComponent_WaterTruce
    //      (WATER_TRUCE_RETRIBUTION_1). Off: a guilty hit landing in a
    //      water-truce biome's radius never rouses wildlife against the
    //      aggressor faction; RM_WaterTruceExtension's own radius field is
    //      still built (cheap, terrain-only) but every retaliation check
    //      bails on this flag first. A retribution already under way on an
    //      affected animal is untouched — this only gates NEW triggers.
    //  49. groundRefusalEnabled — RM_GenStep_GroundRefusal
    //      (FEVER_WOOD_MECHANICS_1 F5). WORLDGEN-AFFECTING: off means a
    //      biome built to refuse Heavy structures at ground level (the
    //      Fever Wood's own hard ban 4) stops converting its remaining
    //      buildable ground terrain to the refusal terrain on any map
    //      generated while it is off — that ground stays ordinary
    //      Heavy-capable soil instead. Maps already generated keep
    //      whatever terrain they already have.
    //  50. (retired 2026-11-02: pollinationGateEnabled, cut with the Miasma
    //      mangals' pollination gate, FLUFF_ASKS_DECIDE_EIGHT_UNDER_VETO)
    //  51. waterAgitationEnabled — RM_MapComponent_WaterAgitation (owner
    //      ruling, SCALD_REVIEW live walk 2026-09-25: margin calm, shallow a
    //      bit agitated, deep constantly agitated). Off: terrain tagged
    //      RM_WaterAgitationLight/Heavy stops spawning the ambient ripple
    //      ambience entirely; the map's own pools are still tracked (cheap,
    //      terrain-only) so turning this back on resumes immediately with no
    //      rescan delay. Purely cosmetic either way — no gameplay effect.
    //  51a. waterAgitationDensity — the SAME mechanism's density dial
    //      (owner walk verdict 2026-09-26: "the boiling should have WAY
    //      MORE ripples"). Multiplies how many ripples a screenful of
    //      agitated water carries at once. 1.00x is the shipped read; the
    //      slider exists because the owner gave a direction, not a figure.
    //      At 0 nothing spawns, same as the toggle above.
    //  52. tarBelchEnabled — RM_IncidentWorker_TarPitBelch
    //      (SUMP_TAR_BELCH_EVENT_1). Off: the occasional "a tar pit belches"
    //      incident never fires (CanFireNowSub refuses outright); this is
    //      the scenario-scoped terrain-coating version of the belch, not the
    //      full FlowWorks flood-pulse/glass-front system SUMP_TAR_HYDROLOGY_1
    //      owns separately.
    //  52a. tarBelchRadius — the SAME incident's coating radius in cells
    //      around the tar pit it picks. Never changes how often it fires or
    //      how thick the coat is, only how far it reaches.
    //  53. biomeArrivalLettersEnabled — RM_GameComponent_BiomeArrivalLetters
    //      (BIOME_ARRIVAL_NARRATION_1). Off: the first gravship landing in a
    //      biome carrying RM_BiomeArrivalLetterExtension never fires its
    //      survival-reads letter, and nothing is marked "seen" while off, so
    //      turning it back on still introduces every biome the player has
    //      not yet landed in. A letter already delivered is never recalled.
    //  54. sentinelGraveWardsEnabled — RM_GenStep_ScatterSentinelGraveWards
    //      (SCARLANDS_MECHANICS_2 §4). WORLDGEN-AFFECTING: off means no
    //      Sentinel grave-ward is placed on any Scarlands map generated
    //      while it is off. Maps already generated keep whatever grave-ward
    //      (and its already-spawned Sentinels) they already have.
    //  55. gradientSurgeEnabled — RM_MapComponent_GradientAxis.TickSurgeRoll
    //      (MIASMA_MECHANICS_1 M2). Off: the MTB clock stops rolling for a
    //      new breath-tide surge on any map carrying RM_GradientSurgeExtension;
    //      a surge already in progress (its shove and its later recede) runs
    //      to completion rather than snapping off mid-shift, the same
    //      posture every other timed condition in this kit takes (see
    //      breaklightEnabled above). M1's own always-on gradient axis
    //      (salinity storage/repaint) is unaffected either way — this only
    //      gates whether the axis ever gets SHOVED again.
    //  56. grazingSuppressionHookEnabled — RM_GrazingSuppressionHookPatch
    //      (GREENTIDE_MECHANICS_2 M10). Off: a plant-eating pawn's bite is
    //      never recorded as suppression at all. On (default) is currently
    //      STILL a no-op in play — the hook is armed and proven, but the
    //      grid it writes into (EXPLOSIVE_PLANT_GROWTH_1) doesn't exist yet,
    //      so this toggle has nothing visible to gate today; it ships now so
    //      no later pass has to retrofit MOD_OPTIONS_RETROFIT_1 onto it.
    //  57. hazardApparelAIAwarenessEnabled — RM_Patch_HazardApparelScoring
    //      (HAZARD_PROTECTION_STATS_UNSEEN_BY_AI_1). Off: JobGiver_
    //      OptimizeApparel scores heat-armor/heat-insulation/Sheen garments exactly
    //      as vanilla would (i.e. blind to those three stats again) — no
    //      pawn will pick one up unprompted. On (default): the AI's own
    //      apparel score gains each stat's value, the same weight class as
    //      ArmorRating, so it starts choosing hazard gear on its own. Never
    //      changes what the gear actually does once worn — only whether the
    //      AI notices it is worth wearing.
    //  59. shadeLessonsEnabled — RM_ShadeLessons.cs (SHADE_LESSONS_BUILD_WATCH_
    //      THE_HERD_CROSS), gate EnvironmentalHazards.ShadeLessons. Off: shade
    //      sources are not studiable, herd crossings add nothing, and the three
    //      RM_ShadeIdea_* projects show as ordinary research (their 75% credit
    //      to a gear project still works). The gear projects never change.
    //  58. launchHeldColonistWarningEnabled — RM_Patch_LaunchHeldColonistWarning
    //      (LAUNCH_HELD_COLONIST_WARNING_1). On: the gravship launch
    //      confirmation names every colonist or colony prisoner held inside
    //      something not ours (brine jacket, Hwelgrue, Titanoslime). Off: the
    //      vanilla dialog, unchanged. Never blocks a launch either way.
    // ════════════════════════════════════════════════════════════════════
    public class RM_EnvironmentalHazardsSettings : ModSettings
    {
        public static bool gasEmittersEnabled = true;
        public static bool gasEffectsEnabled = true;
        // SCREEN_STOPS_SPORES_1: a Scarlands aerosol screen also stops damaging gas (spore clouds) inside its dome.
        public static bool screenStopsSporesEnabled = true;
        public static bool areaAttacksEnabled = true;
        public static bool latentHazardArmingEnabled = true;
        public static bool environmentalDamageEnabled = true;
        public static bool scaledExplosionsEnabled = true;
        public static bool deathFlashstormEnabled = true;
        public static bool targetedHediffAbilityEnabled = true;
        public static bool biomeGlowMultiplierEnabled = true;
        public static float hazardDamageMultiplier = 1f;
        public static bool weatherPulseEnabled = true;
        public static bool localGrowthAuraEnabled = true;
        public static bool periodicInspirationEnabled = true;
        public static bool wardenCrecheScattererEnabled = true;
        public static bool crecheDespoilMemoryEnabled = true;
        public static bool bubbleSailorScattererEnabled = true;
        public static bool strandingPoolsEnabled = true;
        public static bool livingBolesEnabled = true;
        public static bool livingRegrowthEnabled = true;
        // GREATBOLE_BARK_EDGE_ART_1 — "a number is the experience" case for
        // this mechanism: scales the per-cell regrow-days roll
        // (regrowDaysMin..regrowDaysMax) before it's applied. 1x = the def's
        // own authored days. 2x makes wounds heal twice as slowly; 0.5x
        // twice as fast. Content-blind, same as hazardDamageMultiplier two
        // lines up — it never names a bole or a biome.
        public static float livingRegrowthRateMultiplier = 1f;
        public static bool rootCausewaysEnabled = true;
        public static bool dryAirBlowerEnabled = true;
        public static bool dryAirBlowerCoolingEnabled = true;
        public static float dryAirBlowerCoolingStrength = 14f;
        public static float dryAirBlowerPowerWatts = 250f;
        public static bool launchHeldColonistWarningEnabled = true;
        public static bool treeFallEnabled = true;
        public static bool breaklightEnabled = true;
        public static bool steamDevilEnabled = true;
        public static bool sporeCloudEnabled = true;
        public static bool acceleratedRotEnabled = true;
        public static float acceleratedRotItemMultiplier = 12f;
        public static float acceleratedRotCorpseMultiplier = 20f;
        public static bool livingProduceHeatEnabled = true;
        public static bool warmGroundEnabled = true;
        public static float warmGroundOffsetCelsius = 18f;
        public static bool sheenExposureEnabled = true;
        public static bool livePrepStrictViability = true;
        public static bool treasureConscienceEnabled = true;
        public static bool sunlightScaldEnabled = true;
        public static bool mirrorPoolsEnabled = true;
        // GEOSTONE_BUILD_SIX_LABELS_AWAIT_STAMP: one switch per hand-placed geological landmark (RM_GeoStones.cs); off = the
        // tile keeps its biome's stones on maps generated afterwards.
        public static bool geoBlackStairEnabled = true;
        public static bool geoSaltKnollsEnabled = true;
        public static bool geoStarfallRimEnabled = true;
        public static bool geoHullbedEnabled = true;
        public static bool geoChalkStepEnabled = true;
        public static bool geoColdstoneShieldEnabled = true;
        public static bool leachmossEnabled = true;
        public static bool contactVenomEnabled = true;
        public static bool hazardClockReadoutsEnabled = true;
        public static float contactVenomScratchMultiplier = 1f;
        // SUMP_TAR_BEAST_BUILD_1 - RM_CompTarBeast / RM_JobGiver_TarBeastEat / RM_CompBulgePumpWake.
        public static bool tarBeastEnabled = true;
        public static float tarBeastPace = 1f;
        public static float tarBeastMaxBuildings = 8f;
        public static float tarBeastPumpWakeFactor = 1f;
        // SUMP_SOLVENT_WAKE_BUILD_1
        public static bool tarSolventPourEnabled = true;
        public static bool tarSolventManhunter = true;
        public static bool tarSolventStrongRequired = false;
        public static float tarSolventMinCount = 5f;
        public static float tarSolventGodDeltaShkaar = 8f;
        public static float tarSolventGodDeltaZizzik = 8f;
        public static bool contactVenomLethal = true;
        public static bool bodySizeBarrierEnabled = true;
        public static float bodySizeBarrierThreadCostMultiplier = 1f;
        public static bool glasswalkSlipEnabled = true;
        public static float glasswalkSlipChancePerSweep = 0.02f;
        public static bool tarCoatingEnabled = true;
        public static bool tarredHediffEnabled = true;
        public static bool warblingGlowEnabled = true;
        public static float warblingGlowSpeedMultiplier = 1f;
        public static bool waterTruceRetributionEnabled = true;
        // WEEPINGSTONES_TRUCE_HUNT_SUPPRESSION_1: predators never hunt at truce water. Off = vanilla hunting.
        public static bool waterTruceSuppressionEnabled = true;
        // WEEPINGSTONES_SETTINGS_SLIDERS_1 item 2: water-truce radius override in cells.
        // WaterTruceRadiusDefault (10) means "use the biome's own XML radius" so shipped
        // behavior is unchanged; any other value replaces the XML radius for every truce reader.
        public const float WaterTruceRadiusDefault = 10f;
        public static float waterTruceRadius = WaterTruceRadiusDefault;
        public static bool groundRefusalEnabled = true;
        public static bool waterAgitationEnabled = true;
        public static float waterAgitationDensity = 1f;
        public static bool tarBelchEnabled = true;
        public static float tarBelchRadius = 9f;
        public static bool biomeArrivalLettersEnabled = true;
        public static bool sentinelGraveWardsEnabled = true;
        public static bool gradientSurgeEnabled = true;
        public static bool grazingSuppressionHookEnabled = true;
        public static bool hazardApparelAIAwarenessEnabled = true;
        // SHADE_LESSONS_BUILD_WATCH_THE_HERD_CROSS (RM_ShadeLessons.cs): gate EnvironmentalHazards.ShadeLessons.
        public static bool shadeLessonsEnabled = true;
        // SUMP_TAR_LIVING_SYSTEMS_1 part 1: living-map responders after a tar rewrite. Pace is PROVISIONAL (1.0 = the
        // first-guess delays in RM_MapComponent_SumpLivingMap; owner ruling 2026-10-03, tuned live later).
        public static bool sumpLivingMapEnabled = true;
        public static float sumpLivingMapPace = 1f;
        // WARDEN_MOTHER_LAND_RECOVERY_1 PROVISIONAL (auto-decided 2026-10-09): a water-locked pawn on land is sent back to water instead of being frozen there.
        public static bool waterLockedRecoveryWalk = true;
        // ENV_WEATHER_GATE_SCOPE_1 PROVISIONAL (auto-decided 2026-10-09): a gated-off condition returns neutral values for every override.
        public static bool weatherGateCoversWholeCondition = true;
        // THORNBUG_FEAR_SCOPE_1 PROVISIONAL (auto-decided 2026-10-09): owner card 3's local radius wins over the map-wide danger gate.
        public static bool thornbugFearLocalOnly = true;
        // RETIRED_MUTATORS_PORT (owner 2026-10-19): our own world-tile mutators replacing the retired Alpha Biomes ones
        // (RM_WorldMutatorPorts.cs). Structures/animals are placed when a map is generated; the rest run on the map.
        public static bool worldMutatorStructuresEnabled = true;
        public static bool worldMutatorAnimalsEnabled = true;
        public static bool worldMutatorBuildingGatesEnabled = true;
        public static bool ambientRadiationMutationsEnabled = true;
        public static bool moldyEnvironmentMoodEnabled = true;
        public static bool magmaVentEruptionsEnabled = true;

        // EH-3 (ENVHAZARDS_SETTINGS_SCREEN_1): shipped value of every public static bool/float/int setting, read from the field
        // initialisers. MUST stay the LAST static field initialiser in this class (C# runs them in textual order). The
        // per-section "Reset" writes these back.
        private static readonly Dictionary<string, object> shippedDefaults = SnapshotDefaults();

        private static Dictionary<string, object> SnapshotDefaults()
        {
            var d = new Dictionary<string, object>();
            foreach (FieldInfo f in typeof(RM_EnvironmentalHazardsSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
                if (f.FieldType == typeof(bool) || f.FieldType == typeof(float) || f.FieldType == typeof(int))
                    d[f.Name] = f.GetValue(null);
            return d;
        }

        public static void ResetFields(string[] names)
        {
            foreach (string n in names)
            {
                FieldInfo f = typeof(RM_EnvironmentalHazardsSettings).GetField(n, BindingFlags.Public | BindingFlags.Static);
                if (f != null && shippedDefaults.TryGetValue(n, out object v)) f.SetValue(null, v);
            }
        }

        // ---- the screen: search, collapsible sections, per-section reset, scope tag (SETTINGS_SCREEN_KIT_1 widgets) ----
        private static string searchQuery = "";
        private static readonly HashSet<string> collapsedSections = new HashSet<string>();

        /// <summary>Section header (click to collapse), a scope tag line, and a per-section reset. Returns whether the controls
        /// should draw. A search matches the section title or any of its setting names. Scope AUDITED per section against the
        /// source (2026-10-10): every section reads its settings on a tick, job or hook so [now] holds, except "Weather, light and
        /// water", whose incident gates (breaklight, steam devil, spore cloud) are consulted only when the storyteller next rolls
        /// the incident ([next pulse]), and the map-generation section ([new maps only]).</summary>
        private static bool Group(Listing_Standard list, string title, RimMandrake.Shared.SettingScope scope, string[] names)
        {
            bool searching = !string.IsNullOrWhiteSpace(searchQuery);
            if (searching)
            {
                bool hit = RimMandrake.Shared.SettingsKitCore.Matches(title, searchQuery);
                foreach (string n in names) if (!hit && RimMandrake.Shared.SettingsKitCore.Matches(n, searchQuery)) hit = true;
                if (!hit) return false;
            }
            bool open = searching || !collapsedSections.Contains(title);
            Text.Font = GameFont.Medium;
            if (list.ButtonText((open ? "- " : "+ ") + title))
            {
                if (!collapsedSections.Remove(title)) collapsedSections.Add(title);
            }
            Text.Font = GameFont.Small;
            if (!open) return false;
            list.Label(RimMandrake.Shared.SettingsKitCore.ScopeTag(scope) + (scope == RimMandrake.Shared.SettingScope.NewMapsOnly
                ? " changes only affect maps generated afterwards"
                : scope == RimMandrake.Shared.SettingScope.NextPulse ? " changes apply the next time the storyteller or a timer rolls it" : " changes apply to what is on the map now"));
            RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => ResetFields(names));
            return true;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            RM_WitnessSettings.ExposeData();
            RM_RouteSettings.ExposeData();
            Scribe_Values.Look(ref gasEmittersEnabled, "gasEmittersEnabled", true);
            Scribe_Values.Look(ref gasEffectsEnabled, "gasEffectsEnabled", true);
            Scribe_Values.Look(ref screenStopsSporesEnabled, "screenStopsSporesEnabled", true);
            Scribe_Values.Look(ref areaAttacksEnabled, "areaAttacksEnabled", true);
            Scribe_Values.Look(ref latentHazardArmingEnabled, "latentHazardArmingEnabled", true);
            Scribe_Values.Look(ref environmentalDamageEnabled, "environmentalDamageEnabled", true);
            Scribe_Values.Look(ref scaledExplosionsEnabled, "scaledExplosionsEnabled", true);
            Scribe_Values.Look(ref deathFlashstormEnabled, "deathFlashstormEnabled", true);
            Scribe_Values.Look(ref targetedHediffAbilityEnabled, "targetedHediffAbilityEnabled", true);
            Scribe_Values.Look(ref biomeGlowMultiplierEnabled, "biomeGlowMultiplierEnabled", true);
            Scribe_Values.Look(ref hazardDamageMultiplier, "hazardDamageMultiplier", 1f);
            Scribe_Values.Look(ref weatherPulseEnabled, "weatherPulseEnabled", true);
            Scribe_Values.Look(ref localGrowthAuraEnabled, "localGrowthAuraEnabled", true);
            Scribe_Values.Look(ref periodicInspirationEnabled, "periodicInspirationEnabled", true);
            Scribe_Values.Look(ref wardenCrecheScattererEnabled, "wardenCrecheScattererEnabled", true);
            Scribe_Values.Look(ref crecheDespoilMemoryEnabled, "crecheDespoilMemoryEnabled", true);
            Scribe_Values.Look(ref bubbleSailorScattererEnabled, "bubbleSailorScattererEnabled", true);
            Scribe_Values.Look(ref strandingPoolsEnabled, "strandingPoolsEnabled", true);
            Scribe_Values.Look(ref livingBolesEnabled, "livingBolesEnabled", true);
            Scribe_Values.Look(ref livingRegrowthEnabled, "livingRegrowthEnabled", true);
            Scribe_Values.Look(ref livingRegrowthRateMultiplier, "livingRegrowthRateMultiplier", 1f);
            Scribe_Values.Look(ref rootCausewaysEnabled, "rootCausewaysEnabled", true);
            Scribe_Values.Look(ref dryAirBlowerEnabled, "dryAirBlowerEnabled", true);
            Scribe_Values.Look(ref dryAirBlowerCoolingEnabled, "dryAirBlowerCoolingEnabled", true);
            Scribe_Values.Look(ref dryAirBlowerCoolingStrength, "dryAirBlowerCoolingStrength", 14f);
            Scribe_Values.Look(ref dryAirBlowerPowerWatts, "dryAirBlowerPowerWatts", 250f);
            Scribe_Values.Look(ref launchHeldColonistWarningEnabled, "launchHeldColonistWarningEnabled", true);
            Scribe_Values.Look(ref treeFallEnabled, "treeFallEnabled", true);
            Scribe_Values.Look(ref breaklightEnabled, "breaklightEnabled", true);
            Scribe_Values.Look(ref steamDevilEnabled, "steamDevilEnabled", true);
            Scribe_Values.Look(ref sporeCloudEnabled, "sporeCloudEnabled", true);
            Scribe_Values.Look(ref acceleratedRotEnabled, "acceleratedRotEnabled", true);
            Scribe_Values.Look(ref acceleratedRotItemMultiplier, "acceleratedRotItemMultiplier", 12f);
            Scribe_Values.Look(ref acceleratedRotCorpseMultiplier, "acceleratedRotCorpseMultiplier", 20f);
            Scribe_Values.Look(ref livingProduceHeatEnabled, "livingProduceHeatEnabled", true);
            Scribe_Values.Look(ref warmGroundEnabled, "warmGroundEnabled", true);
            Scribe_Values.Look(ref warmGroundOffsetCelsius, "warmGroundOffsetCelsius", 18f);
            Scribe_Values.Look(ref sheenExposureEnabled, "sheenExposureEnabled", true);
            Scribe_Values.Look(ref livePrepStrictViability, "livePrepStrictViability", true);
            Scribe_Values.Look(ref treasureConscienceEnabled, "treasureConscienceEnabled", true);
            Scribe_Values.Look(ref sunlightScaldEnabled, "sunlightScaldEnabled", true);
            Scribe_Values.Look(ref mirrorPoolsEnabled, "mirrorPoolsEnabled", true);
            Scribe_Values.Look(ref geoBlackStairEnabled, "geoBlackStairEnabled", true);
            Scribe_Values.Look(ref geoSaltKnollsEnabled, "geoSaltKnollsEnabled", true);
            Scribe_Values.Look(ref geoStarfallRimEnabled, "geoStarfallRimEnabled", true);
            Scribe_Values.Look(ref geoHullbedEnabled, "geoHullbedEnabled", true);
            Scribe_Values.Look(ref geoChalkStepEnabled, "geoChalkStepEnabled", true);
            Scribe_Values.Look(ref geoColdstoneShieldEnabled, "geoColdstoneShieldEnabled", true);
            Scribe_Values.Look(ref leachmossEnabled, "leachmossEnabled", true);
            Scribe_Values.Look(ref contactVenomEnabled, "contactVenomEnabled", true);
            Scribe_Values.Look(ref hazardClockReadoutsEnabled, "hazardClockReadoutsEnabled", true);
            Scribe_Values.Look(ref contactVenomScratchMultiplier, "contactVenomScratchMultiplier", 1f);
            Scribe_Values.Look(ref tarBeastEnabled, "tarBeastEnabled", true);
            Scribe_Values.Look(ref tarBeastPace, "tarBeastPace", 1f);
            Scribe_Values.Look(ref tarBeastMaxBuildings, "tarBeastMaxBuildings", 8f);
            Scribe_Values.Look(ref tarBeastPumpWakeFactor, "tarBeastPumpWakeFactor", 1f);
            Scribe_Values.Look(ref tarSolventPourEnabled, "tarSolventPourEnabled", true);
            Scribe_Values.Look(ref tarSolventManhunter, "tarSolventManhunter", true);
            Scribe_Values.Look(ref tarSolventStrongRequired, "tarSolventStrongRequired", false);
            Scribe_Values.Look(ref tarSolventMinCount, "tarSolventMinCount", 5f);
            Scribe_Values.Look(ref tarSolventGodDeltaShkaar, "tarSolventGodDeltaShkaar", 8f);
            Scribe_Values.Look(ref tarSolventGodDeltaZizzik, "tarSolventGodDeltaZizzik", 8f);
            Scribe_Values.Look(ref contactVenomLethal, "contactVenomLethal", true);
            Scribe_Values.Look(ref bodySizeBarrierEnabled, "bodySizeBarrierEnabled", true);
            Scribe_Values.Look(ref bodySizeBarrierThreadCostMultiplier, "bodySizeBarrierThreadCostMultiplier", 1f);
            Scribe_Values.Look(ref glasswalkSlipEnabled, "glasswalkSlipEnabled", true);
            Scribe_Values.Look(ref glasswalkSlipChancePerSweep, "glasswalkSlipChancePerSweep", 0.02f);
            Scribe_Values.Look(ref tarCoatingEnabled, "tarCoatingEnabled", true);
            Scribe_Values.Look(ref tarredHediffEnabled, "tarredHediffEnabled", true);
            Scribe_Values.Look(ref warblingGlowEnabled, "warblingGlowEnabled", true);
            Scribe_Values.Look(ref warblingGlowSpeedMultiplier, "warblingGlowSpeedMultiplier", 1f);
            Scribe_Values.Look(ref waterTruceRetributionEnabled, "waterTruceRetributionEnabled", true);
            Scribe_Values.Look(ref waterTruceSuppressionEnabled, "waterTruceSuppressionEnabled", true);
            Scribe_Values.Look(ref waterTruceRadius, "waterTruceRadius", WaterTruceRadiusDefault);
            Scribe_Values.Look(ref groundRefusalEnabled, "groundRefusalEnabled", true);
            Scribe_Values.Look(ref waterAgitationEnabled, "waterAgitationEnabled", true);
            Scribe_Values.Look(ref waterAgitationDensity, "waterAgitationDensity", 1f);
            Scribe_Values.Look(ref tarBelchEnabled, "tarBelchEnabled", true);
            Scribe_Values.Look(ref tarBelchRadius, "tarBelchRadius", 9f);
            Scribe_Values.Look(ref biomeArrivalLettersEnabled, "biomeArrivalLettersEnabled", true);
            Scribe_Values.Look(ref sentinelGraveWardsEnabled, "sentinelGraveWardsEnabled", true);
            Scribe_Values.Look(ref gradientSurgeEnabled, "gradientSurgeEnabled", true);
            Scribe_Values.Look(ref grazingSuppressionHookEnabled, "grazingSuppressionHookEnabled", true);
            Scribe_Values.Look(ref hazardApparelAIAwarenessEnabled, "hazardApparelAIAwarenessEnabled", true);
            Scribe_Values.Look(ref shadeLessonsEnabled, "shadeLessonsEnabled", true);
            Scribe_Values.Look(ref sumpLivingMapEnabled, "sumpLivingMapEnabled", true);
            Scribe_Values.Look(ref sumpLivingMapPace, "sumpLivingMapPace", 1f);
            Scribe_Values.Look(ref waterLockedRecoveryWalk, "waterLockedRecoveryWalk", true);
            Scribe_Values.Look(ref weatherGateCoversWholeCondition, "weatherGateCoversWholeCondition", true);
            Scribe_Values.Look(ref thornbugFearLocalOnly, "thornbugFearLocalOnly", true);
            Scribe_Values.Look(ref worldMutatorStructuresEnabled, "worldMutatorStructuresEnabled", true);
            Scribe_Values.Look(ref worldMutatorAnimalsEnabled, "worldMutatorAnimalsEnabled", true);
            Scribe_Values.Look(ref worldMutatorBuildingGatesEnabled, "worldMutatorBuildingGatesEnabled", true);
            Scribe_Values.Look(ref ambientRadiationMutationsEnabled, "ambientRadiationMutationsEnabled", true);
            Scribe_Values.Look(ref moldyEnvironmentMoodEnabled, "moldyEnvironmentMoodEnabled", true);
            Scribe_Values.Look(ref magmaVentEruptionsEnabled, "magmaVentEruptionsEnabled", true);
        }

        private static Vector2 scrollPosition = Vector2.zero;
        private static float lastContentHeight = 5350f;

        public void DoWindowContents(Rect inRect)
        {
            // EH-3: the view height follows the drawn content (collapsed sections shrink it), so nobody has to bump a number
            // when a toggle is added; lastContentHeight is the previous frame's measured height.
            Rect view = new Rect(0f, 0f, inRect.width - 24f, Mathf.Max(lastContentHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scrollPosition, view);
            Listing_Standard list = new Listing_Standard { ColumnWidth = view.width, maxOneColumn = true };
            list.Begin(view);
            searchQuery = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);
            list.Label("This is a toolkit other content uses to build hazards — turning a "
                     + "piece off only matters if some installed content actually uses it.");
            list.GapLine();
            if (Group(list, "Gas, damage and explosions", RimMandrake.Shared.SettingScope.Now, new[] { "gasEmittersEnabled", "gasEffectsEnabled", "screenStopsSporesEnabled", "areaAttacksEnabled", "latentHazardArmingEnabled", "environmentalDamageEnabled", "scaledExplosionsEnabled", "deathFlashstormEnabled", "targetedHediffAbilityEnabled", "hazardDamageMultiplier" }))
            {
                list.CheckboxLabeled("Gas emitters", ref gasEmittersEnabled,
                    "Vents/plants/creatures built to periodically release gas stop releasing it.");
                list.CheckboxLabeled("Gas damage and transmuting", ref gasEffectsEnabled,
                    "A gas cloud no longer hurts, afflicts, or transforms plants it drifts over.");
                list.CheckboxLabeled("Aerosol screens stop spore clouds", ref screenStopsSporesEnabled,
                    "On: inside the dome of a Scarlands aerosol screen, damaging gas (spore clouds included) does nothing to pawns or "
                  + "plants, as toxic fallout does not. Needs that mod and its screen switched on. Off: gas ignores screens.");
                list.CheckboxLabeled("Periodic area attacks", ref areaAttacksEnabled,
                    "A hediff built to pulse area damage around its carrier stops pulsing.");
                list.CheckboxLabeled("Latent hazard arming", ref latentHazardArmingEnabled,
                    "A map condition built to plant a latent hediff on the population stops planting it.");
                list.CheckboxLabeled("Environmental weather damage", ref environmentalDamageEnabled,
                    "A hazardous weather condition stops directly damaging pawns, rotting items or "
                  + "killing plants. Its temperature and weather-forcing are unaffected.");
                list.CheckboxLabeled("Scaled death explosions", ref scaledExplosionsEnabled,
                    "A creature built to explode on death just dies instead.");
                list.CheckboxLabeled("Death flashstorm", ref deathFlashstormEnabled,
                    "A creature built to summon a lightning storm on death just dies instead.");
                list.CheckboxLabeled("Targeted affliction ability effect", ref targetedHediffAbilityEnabled,
                    "An ability built on this effect does nothing when cast.");
                list.Label("Hazard damage: " + hazardDamageMultiplier.ToString("0.00") + "x");
                list.Label("Scales every damage/severity number the mechanisms above deal. Never "
                         + "changes how often, how far, or how likely a hazard fires.");
                hazardDamageMultiplier = list.Slider(hazardDamageMultiplier, 0.25f, 3f);

                list.GapLine();
            }
            if (Group(list, "Weather, light and water", RimMandrake.Shared.SettingScope.NextPulse, new[] { "biomeGlowMultiplierEnabled", "weatherPulseEnabled", "breaklightEnabled", "steamDevilEnabled", "sporeCloudEnabled", "gradientSurgeEnabled", "weatherGateCoversWholeCondition", "warblingGlowEnabled", "warblingGlowSpeedMultiplier", "waterAgitationEnabled", "waterAgitationDensity" }))
            {
                list.CheckboxLabeled("Biome darkness multiplier", ref biomeGlowMultiplierEnabled,
                    "A biome built to run darker than usual (WORLDGEN-AFFECTING for anything that reads "
                  + "sunlight over time, but applies to existing maps too since it reads live sun glow) "
                  + "reads normal daylight instead.");
                list.CheckboxLabeled("Weather-pulse bursts and flash growth", ref weatherPulseEnabled,
                    "A biome built to pulse between calm weather and a violent scalding burst stops "
                  + "bursting and stays calm; flash-growth plants stop surging in the burst window and "
                  + "grow at their normal rate instead.");
                list.CheckboxLabeled("Breaklight clearing event", ref breaklightEnabled,
                    "A biome built with a rare weather-clearing event stops rolling for one. An occurrence "
                  + "already in progress finishes on its own instead of snapping off immediately.");
                list.CheckboxLabeled("Steam devils", ref steamDevilEnabled,
                    "The wandering scald-damage vortex event stops occurring; one already wandering the "
                  + "map freezes in place (stops moving, damaging and felling trees) instead of vanishing.");
                list.CheckboxLabeled("Spore cloud event", ref sporeCloudEnabled,
                    "The fungal spore cloud event stops occurring. One already settled over a map runs "
                  + "to its own scheduled end instead of snapping off immediately.");
                list.CheckboxLabeled("Breath-tide surge", ref gradientSurgeEnabled,
                    "A biome built with a fresh-to-brine salinity axis stops rolling for a new storm-driven "
                  + "surge. A surge already under way (its shove and its later recede) finishes on its own "
                  + "schedule rather than stopping mid-shift; the salt line itself keeps whatever position "
                  + "it last reached.");
                list.CheckboxLabeled("A biome's weather toggle turns off its whole weather", ref weatherGateCoversWholeCondition,
                    "On: when a biome mod's own setting switches off one of its hazardous weather conditions, the forced weather, temperature swing, animal/plant density change, outdoor-recreation block and power cut all stop too, not just the damage. Off: only the damage and cell effects stop; the sky and temperature keep being forced.");
                list.CheckboxLabeled("Warbling gaslight animation", ref warblingGlowEnabled,
                    "A lamp or statue built with the warbling glow comp stops dancing/pulsing and just "
                  + "glows steadily at its base color and radius, like any plain light. Scrubbing tar "
                  + "and crafting Sumpgas are unaffected either way.");
                list.Label("Warbling gaslight tempo: " + warblingGlowSpeedMultiplier.ToString("0.00") + "x");
                list.Label("How fast a warbling lamp or statue's color and radius dance. Never changes "
                         + "how far they wander, only how quickly.");
                warblingGlowSpeedMultiplier = list.Slider(warblingGlowSpeedMultiplier, 0.1f, 3f);

                list.CheckboxLabeled("Ambient water agitation ripples", ref waterAgitationEnabled,
                    "Water tagged as agitated (a biome's boiling or roiling surface) stops showing the "
                  + "ambient ripple disturbance across it. Purely cosmetic — no gameplay effect either way.");
                list.Label("Water agitation density: " + waterAgitationDensity.ToString("0.00") + "x");
                list.Label("How hard a screenful of boiling water churns — higher means more ripples "
                         + "breaking at once. Never changes where the effect appears, only how busy it "
                         + "reads. Purely cosmetic.");
                waterAgitationDensity = list.Slider(waterAgitationDensity, 0f, 4f);
                list.GapLine();
            }
            if (Group(list, "Placed on new maps (WORLDGEN-AFFECTING)", RimMandrake.Shared.SettingScope.NewMapsOnly, new[] { "wardenCrecheScattererEnabled", "bubbleSailorScattererEnabled", "livingBolesEnabled", "rootCausewaysEnabled", "mirrorPoolsEnabled", "groundRefusalEnabled", "sentinelGraveWardsEnabled" }))
            {
                list.CheckboxLabeled("Warden/crèche placement (WORLDGEN-AFFECTING)", ref wardenCrecheScattererEnabled,
                    "A biome built to place guarded crèche sites stops placing new ones on any map generated "
                  + "while this is off. Maps already generated keep whatever they already have.");
                list.CheckboxLabeled("Bubble-sailor placement (WORLDGEN-AFFECTING)", ref bubbleSailorScattererEnabled,
                    "A biome built to place sail clusters near its vents stops placing new ones on any map "
                  + "generated while this is off. Maps already generated keep whatever they already have.");
                list.CheckboxLabeled("Living-tower bole placement (WORLDGEN-AFFECTING)", ref livingBolesEnabled,
                    "A biome built to place a mineable living-tower bole stops placing new ones on any map "
                  + "generated while this is off. Maps already generated keep whatever bole they already have.");
                list.CheckboxLabeled("Root causeway network (WORLDGEN-AFFECTING)", ref rootCausewaysEnabled,
                    "A biome built to paint a causeway network stops painting one on any map generated while "
                  + "this is off. Maps already generated keep whatever network they already have.");
                list.CheckboxLabeled("Mirror pool placement (WORLDGEN-AFFECTING)", ref mirrorPoolsEnabled,
                    "A biome built to scatter small still-water pools stops placing new ones on any map "
                  + "generated while this is off. Maps already generated keep whatever pools they already have.");
                list.CheckboxLabeled("Ground building-refusal (WORLDGEN-AFFECTING)", ref groundRefusalEnabled,
                    "A biome built to refuse heavy structures at ground level stops converting its "
                  + "remaining buildable ground to the refusal terrain on any map generated while this "
                  + "is off — that ground stays ordinary Heavy-capable soil instead. Maps already "
                  + "generated keep whatever terrain they already have.");
                list.CheckboxLabeled("Sentinel grave-ward placement (WORLDGEN-AFFECTING)", ref sentinelGraveWardsEnabled,
                    "A biome built with a Forgotten Sentinel grave-ward stops placing new ones on any map "
                  + "generated while this is off. Maps already generated keep whatever grave-ward (and "
                  + "whatever Sentinels it already spawned) they already have.");
                list.GapLine();
            }
            if (Group(list, "Geological landmarks (WORLDGEN-AFFECTING)", RimMandrake.Shared.SettingScope.NewMapsOnly, new[] { "geoBlackStairEnabled", "geoSaltKnollsEnabled", "geoStarfallRimEnabled", "geoHullbedEnabled", "geoChalkStepEnabled", "geoColdstoneShieldEnabled" }))
            {
                list.CheckboxLabeled("The Black Stair: its own stone (WORLDGEN-AFFECTING)", ref geoBlackStairEnabled,
                    "A map generated on a tile of The Black Stair while this is on has walls of slate and granite, whatever land it lies in. "
                  + "Off: the tile keeps its biome's own stones on maps generated afterwards. Maps already generated keep their walls.");
                list.CheckboxLabeled("The Salt Knolls: its own stone (WORLDGEN-AFFECTING)", ref geoSaltKnollsEnabled,
                    "A map generated on a tile of The Salt Knolls while this is on has walls of limestone, whatever land it lies in. "
                  + "Off: the tile keeps its biome's own stones on maps generated afterwards. Maps already generated keep their walls.");
                list.CheckboxLabeled("Starfall Rim: its own stone (WORLDGEN-AFFECTING)", ref geoStarfallRimEnabled,
                    "A map generated on a tile of Starfall Rim while this is on has walls of granite and marble, whatever land it lies in. "
                  + "Off: the tile keeps its biome's own stones on maps generated afterwards. Maps already generated keep their walls.");
                list.CheckboxLabeled("The Hullbed: its own stone (WORLDGEN-AFFECTING)", ref geoHullbedEnabled,
                    "A map generated on a tile of The Hullbed while this is on has walls of deck plate and sandstone, whatever land it lies in. "
                  + "Off: the tile keeps its biome's own stones on maps generated afterwards. Maps already generated keep their walls.");
                list.CheckboxLabeled("The Chalk Step: its own stone (WORLDGEN-AFFECTING)", ref geoChalkStepEnabled,
                    "A map generated on a tile of The Chalk Step while this is on has walls of limestone alone, whatever land it lies in. "
                  + "Off: the tile keeps its biome's own stones on maps generated afterwards. Maps already generated keep their walls.");
                list.CheckboxLabeled("The Coldstone Shield: its own stone (WORLDGEN-AFFECTING)", ref geoColdstoneShieldEnabled,
                    "A map generated on a tile of The Coldstone Shield while this is on has walls of granite and solid ice, whatever land it lies in. "
                  + "Off: the tile keeps its biome's own stones on maps generated afterwards. Maps already generated keep their walls.");
                list.GapLine();
            }
            if (Group(list, "Living towers, crèches and stranded creatures", RimMandrake.Shared.SettingScope.Now, new[] { "livingRegrowthEnabled", "livingRegrowthRateMultiplier", "crecheDespoilMemoryEnabled", "strandingPoolsEnabled", "waterLockedRecoveryWalk" }))
            {
                list.CheckboxLabeled("Living-tower regrowth", ref livingRegrowthEnabled,
                    "A placed bole stops scheduling new regrowth, stops warning, and stops crushing/ejecting "
                  + "whatever is in the way — every chamber freezes exactly as it is until this is back on. "
                  + "Mining and sealing chambers is unaffected either way.");
                list.Label("Living-tower regrowth speed: " + livingRegrowthRateMultiplier.ToString("0.00") + "x days");
                livingRegrowthRateMultiplier = list.Slider(livingRegrowthRateMultiplier, 0.25f, 4f);
                list.CheckboxLabeled("Crèche despoil memory", ref crecheDespoilMemoryEnabled,
                    "Killing a placed crèche's warden stops raising manhunter-pack odds on that map afterward. "
                  + "The marker itself still remembers it was despoiled either way.");
                list.CheckboxLabeled("Stranding pools and the stranded", ref strandingPoolsEnabled,
                    "A biome built to leave cut-off water pools behind a receding surge stops detecting new "
                  + "ones, stops spawning anything stranded in them, and freezes every pool already tracked "
                  + "(no further shrinking, no return-to-water jobs, no despawn) until this is back on.");
                list.CheckboxLabeled("Water-bound creatures walk back to water", ref waterLockedRecoveryWalk,
                    "On: a water-bound creature (the warden mother) found on dry ground walks to the nearest reachable water, and a walk that is headed for water anyway is left alone. Off: she is simply stopped dead on the spot, as before.");
                list.GapLine();
            }
            if (Group(list, "Dry-air blower", RimMandrake.Shared.SettingScope.Now, new[] { "dryAirBlowerEnabled", "dryAirBlowerCoolingEnabled", "dryAirBlowerCoolingStrength", "dryAirBlowerPowerWatts" }))
            {
                list.CheckboxLabeled("Dry-air blower plant and animal repel", ref dryAirBlowerEnabled,
                    "A built dry-air blower stops holding back plant growth and repelling wild animals in its "
                  + "doorway arc; it still draws power/fuel and cools the room behind it.");
                list.CheckboxLabeled("Dry-air blower cools the room behind it", ref dryAirBlowerCoolingEnabled,
                    "The blower is a room cooler that never heats any room: it cools the enclosed room behind it "
                  + "toward its target temperature, with no hot exhaust. Off: no cooling, and it draws low power.");
                list.Label("Dry-air blower cooling strength: " + dryAirBlowerCoolingStrength.ToString("0") + " heat/s (vanilla cooler 21)");
                dryAirBlowerCoolingStrength = Mathf.Round(list.Slider(dryAirBlowerCoolingStrength, 0f, 42f));
                list.Label("Dry-air blower power draw while cooling: " + dryAirBlowerPowerWatts.ToString("0") + " W");
                dryAirBlowerPowerWatts = Mathf.Round(list.Slider(dryAirBlowerPowerWatts, 0f, 600f) / 10f) * 10f;
                list.GapLine();
            }
            if (Group(list, "Tar and the Sump", RimMandrake.Shared.SettingScope.Now, new[] { "tarBeastEnabled", "tarSolventPourEnabled", "tarSolventManhunter", "tarSolventStrongRequired", "tarBeastPace", "tarBeastMaxBuildings", "tarBeastPumpWakeFactor", "tarSolventMinCount", "tarSolventGodDeltaShkaar", "tarSolventGodDeltaZizzik", "tarCoatingEnabled", "tarredHediffEnabled", "tarBelchEnabled", "tarBelchRadius", "sumpLivingMapEnabled", "sumpLivingMapPace", "glasswalkSlipEnabled", "glasswalkSlipChancePerSweep" }))
            {
                list.CheckboxLabeled("Tar beast eats the colony's buildings", ref tarBeastEnabled,
                    "A woken tar beast crawls to the densest cluster of your buildings, swallows them, lays tar "
                  + "and finally sinks back into the deep tar. Off: a woken beast just stands inert where it "
                  + "emerged and never eats, coats or sinks.");
                list.CheckboxLabeled("Pour solvent into a tar bulge", ref tarSolventPourEnabled,
                    "A right-click order on a sleeping tar bulge: carry tar solvent to the tar's edge and pour it in. "
                  + "The beast wakes at once. Off: the order is never offered (digging, pumping, fire and building "
                  + "near the bulge still wake it).");
                list.CheckboxLabeled("A solvent-woken tar beast hunts everyone", ref tarSolventManhunter,
                    "On: the beast woken by solvent goes manhunter for good and hunts every pawn on the map. "
                  + "Off: it wakes into its ordinary building-eating behaviour.");
                list.CheckboxLabeled("Pouring needs strong tar solvent", ref tarSolventStrongRequired,
                    "On: only the strong solvent works; the weak one is not accepted.");
                list.Label("Tar beast speed: " + tarBeastPace.ToString("0.0") + "x (three presets: under 0.75 slow, over 1.5 fast, "
                         + "else normal; reaches beasts already awake within a few seconds)");
                tarBeastPace = list.Slider(tarBeastPace, 0.5f, 2f);
                list.Label("Tar beast sinks after swallowing: " + tarBeastMaxBuildings.ToString("0") + " buildings");
                tarBeastMaxBuildings = list.Slider(tarBeastMaxBuildings, 1f, 30f);
                list.Label("Tar bulge wake range for pumping and deep drills: " + tarBeastPumpWakeFactor.ToString("0.0") + "x (0 = never)");
                tarBeastPumpWakeFactor = list.Slider(tarBeastPumpWakeFactor, 0f, 3f);
                list.Label("Solvent poured to wake a tar bulge: " + tarSolventMinCount.ToString("0"));
                tarSolventMinCount = Mathf.Round(list.Slider(tarSolventMinCount, 1f, 20f));
                list.Label("Sh'kaar's share of a solvent-woken tar: " + tarSolventGodDeltaShkaar.ToString("0.0"));
                tarSolventGodDeltaShkaar = list.Slider(tarSolventGodDeltaShkaar, 0f, 30f);
                list.Label("Zizzik's share of a solvent-woken tar: " + tarSolventGodDeltaZizzik.ToString("0.0"));
                tarSolventGodDeltaZizzik = list.Slider(tarSolventGodDeltaZizzik, 0f, 30f);
                list.CheckboxLabeled("Tar-coating sources", ref tarCoatingEnabled,
                    "A Thing built to splash a tar filth coating around itself (a belch event, a "
                  + "surfacing beast) stops splashing. Tar tracked onto the ground by ordinary foot "
                  + "traffic is a separate mechanism and keeps working either way.");
                list.CheckboxLabeled("Tarred-pawn hediff", ref tarredHediffEnabled,
                    "Nobody newly tracking tar is given the tarred hediff, and a carrier already "
                  + "afflicted stops accruing or healing severity — frozen exactly where it is until "
                  + "this is back on.");
                list.CheckboxLabeled("Tar pit belch event", ref tarBelchEnabled,
                    "The Sump's occasional \"a tar pit belches\" event stops occurring — an existing tar "
                  + "pit stops erupting and coating the ground around it in tar.");
                list.Label("Tar pit belch radius: " + tarBelchRadius.ToString("0") + " cells");
                list.Label("How far a belching tar pit's coating reaches. Never changes how often it "
                         + "fires or how thick the coat lands, only how wide.");
                tarBelchRadius = list.Slider(tarBelchRadius, 3f, 20f);

                list.CheckboxLabeled("Sump living map", ref sumpLivingMapEnabled,
                    "After tar or tar-glass rewrites the ground (a belch, a tar canal release), the Sump slowly "
                  + "answers: soffeth rings grow around the new seep, mice learn to detour around the fresh crust, "
                  + "and mirrelin creeps onto the new glass. Off: nothing new is noticed or grown; plants already "
                  + "grown stay.");
                list.Label("Sump living map pace: " + sumpLivingMapPace.ToString("0.00") + "x (PROVISIONAL)");
                list.Label("PROVISIONAL first-guess pacing, tuned live later: at 1.0x the first soffeth stalk comes a "
                         + "day after a seep, mice re-route in 6 hours, mirrelin reaches new glass after 2 days and fresh "
                         + "crust sets in 6. Higher is faster.");
                sumpLivingMapPace = list.Slider(sumpLivingMapPace, 0.25f, 4f);
                list.CheckboxLabeled("Glasswalk slip-and-fall", ref glasswalkSlipEnabled,
                    "A floor built slick (the Sump's glasswalk) stops rarely staggering a pawn who is "
                  + "hurrying or hauling across it. No damage either way — the floor's own permanent "
                  + "speed cap is untouched by this toggle.");
                list.Label("Glasswalk slip chance: " + (glasswalkSlipChancePerSweep * 100f).ToString("0.0") + "% per second while hurrying/hauling on it");
                list.Label("How often a fast-moving or hauling pawn briefly staggers on a slick floor. "
                         + "At 0, nobody ever slips.");
                glasswalkSlipChancePerSweep = list.Slider(glasswalkSlipChancePerSweep, 0f, 0.2f);

                list.GapLine();
            }
            RM_WitnessSettings.Draw(list);
            RM_RouteSettings.Draw(list);
            if (Group(list, "Thorns and thickets", RimMandrake.Shared.SettingScope.Now, new[] { "contactVenomEnabled", "hazardClockReadoutsEnabled", "contactVenomLethal", "contactVenomScratchMultiplier", "bodySizeBarrierEnabled", "bodySizeBarrierThreadCostMultiplier", "thornbugFearLocalOnly" }))
            {
                list.CheckboxLabeled("Contact venom (thorn plants)", ref contactVenomEnabled,
                    "A plant built to scratch whoever stands in it goes inert — it still grows, still "
                  + "slows movement and can still be cut, it just never scratches. Clocks already "
                  + "running freeze rather than reset, so turning this back on resumes.");
                list.CheckboxLabeled("Show contact-venom clocks", ref hazardClockReadoutsEnabled,
                    "A thorn stand's inspect text says who stands in it and when the next scratch lands, and a small alert "
                  + "shows the same while a colonist is in contact. Text only: it changes nothing else. Applies now.");
                list.CheckboxLabeled("Contact venom can kill", ref contactVenomLethal,
                    "On: staying in a thorn stand long enough is fatal. Off: the venom still hurts and "
                  + "disables, but is always held just short of killing. Turning this off does not heal "
                  + "anyone already past that point.");
                list.Label("Contact venom scratch: " + contactVenomScratchMultiplier.ToString("0.00") + "x");
                list.Label("How hard a thorn plant scratches, on top of the overall hazard damage dial. "
                         + "The venom dose follows the damage, so this moves the poison too. At 0 the "
                         + "plant scratches nobody.");
                contactVenomScratchMultiplier = list.Slider(contactVenomScratchMultiplier, 0f, 3f);

                list.CheckboxLabeled("Thickets block large creatures", ref bodySizeBarrierEnabled,
                    "On: a plant built as a fortress thicket is impassable to anything big — herds, "
                  + "pack animals and the largest wildlife route around a stand instead of through it, "
                  + "while small creatures cross freely and people force a slow way through. Off: "
                  + "everything moves through it on the same terms.");
                list.Label("Forcing a thicket: " + bodySizeBarrierThreadCostMultiplier.ToString("0.00") + "x");
                list.Label("How slowly someone big enough to be slowed — but not big enough to be "
                         + "stopped — crosses a fortress thicket. Does not change WHO is stopped; at 0 "
                         + "a thicket costs nothing extra to anyone who can enter it at all.");
                bodySizeBarrierThreadCostMultiplier = list.Slider(bodySizeBarrierThreadCostMultiplier, 0f, 1.5f);

                list.CheckboxLabeled("Thornbugs fear only nearby hostiles", ref thornbugFearLocalOnly,
                    "On: a calm-gated herd animal (the thornbug) is scared only by hostiles within its fear radius, so a sheltered herd on the far side of a raid stays calm. Off: any high-danger raid anywhere on the map scares every herd.");
                list.GapLine();
            }
            if (Group(list, "World-tile features (ports of retired donor mutators)", RimMandrake.Shared.SettingScope.Now, new[] { "worldMutatorStructuresEnabled", "worldMutatorAnimalsEnabled", "worldMutatorBuildingGatesEnabled", "ambientRadiationMutationsEnabled", "moldyEnvironmentMoodEnabled", "magmaVentEruptionsEnabled" }))
            {
                list.CheckboxLabeled("Ancient vents on vent tiles (WORLDGEN-AFFECTING, new maps only)", ref worldMutatorStructuresEnabled,
                    "Freezing, gray-pall, blood-rain and death-pall vent tiles place their vents when a new map is generated. Off: no vents are placed; existing vents keep working.");
                list.CheckboxLabeled("Infesting animals (feralisk nests, locust plagues)", ref worldMutatorAnimalsEnabled,
                    "An infested tile places a wild group on a new map and sends more in from the edge over time. Off: neither happens.");
                list.CheckboxLabeled("Tile-locked buildings need their tile feature", ref worldMutatorBuildingGatesEnabled,
                    "The magma-thermal generator needs geothermal hotspots and the mycotic collector needs edible airborne micro-fungi on the map's tile. Off: buildable anywhere.");
                list.CheckboxLabeled("Ambient radiation mutates colonists", ref ambientRadiationMutationsEnabled,
                    "On an ambient-radiation tile a random colonist gains a random gene about every 15 days. Off: the condition shows but does nothing.");
                list.CheckboxLabeled("Moldy environment mood penalty outdoors", ref moldyEnvironmentMoodEnabled,
                    "On a moldy-environment tile colonists under open sky take a -10 mood. Off: no penalty.");
                list.CheckboxLabeled("Magma vents erupt", ref magmaVentEruptionsEnabled,
                    "Magma vents burst into fire around themselves every couple of days. Off: they stay quiet.");
            }
            if (Group(list, "Water truce", RimMandrake.Shared.SettingScope.Now, new[] { "waterTruceRetributionEnabled", "waterTruceSuppressionEnabled", "waterTruceRadius" }))
            {
                list.CheckboxLabeled("Water-truce retribution", ref waterTruceRetributionEnabled,
                    "A biome built with a sacred water truce stops turning wildlife against whoever "
                  + "lands the first guilty hit near the water. Defending yourself never counts as "
                  + "guilty either way — this only gates the retaliation, never who started it.");
                list.CheckboxLabeled("Water-truce hunt suppression", ref waterTruceSuppressionEnabled,
                    "In a biome built with a sacred water truce, predators (wild or tamed) never start a hunt "
                  + "at the water, and drop a chase that crosses into it. Hunting you order yourself is "
                  + "untouched. Off: predators hunt there like anywhere else.");
                list.Label("Water-truce radius: " + waterTruceRadius.ToString("0") + " cells");
                list.Label("How far from standing water the truce reaches in a biome built with one: "
                         + "inside it wildlife will not be hunted and the first guilty hit rouses them. "
                         + "Applies to every part of the truce at once and to maps already loaded. "
                         + "10 keeps the biome's own authored radius.");
                waterTruceRadius = Mathf.Round(list.Slider(waterTruceRadius, 3f, 25f));
                list.GapLine();
            }
            if (Group(list, "Rot, heat, growth and plants", RimMandrake.Shared.SettingScope.Now, new[] { "localGrowthAuraEnabled", "periodicInspirationEnabled", "acceleratedRotEnabled", "acceleratedRotItemMultiplier", "acceleratedRotCorpseMultiplier", "livingProduceHeatEnabled", "warmGroundEnabled", "warmGroundOffsetCelsius", "sheenExposureEnabled", "sunlightScaldEnabled", "leachmossEnabled", "treeFallEnabled" }))
            {
                list.CheckboxLabeled("Local growth aura", ref localGrowthAuraEnabled,
                    "A hediff built to slightly speed up plant growth around its carrier stops doing so.");
                list.CheckboxLabeled("Periodic inspiration dreams", ref periodicInspirationEnabled,
                    "A hediff built to rarely grant its carrier a random Inspiration stops rolling for one.");
                list.CheckboxLabeled("Accelerated rot and outdoor filth thinning", ref acceleratedRotEnabled,
                    "A biome built to rot exposed things faster and slowly thin outdoor filth stops doing "
                  + "either; everything rots at vanilla's own rate again.");
                list.Label("Accelerated rot, dropped items: " + acceleratedRotItemMultiplier.ToString("0.0") + "x vanilla's rate");
                acceleratedRotItemMultiplier = list.Slider(acceleratedRotItemMultiplier, 1f, 40f);
                list.Label("Accelerated rot, corpses: " + acceleratedRotCorpseMultiplier.ToString("0.0") + "x vanilla's rate");
                acceleratedRotCorpseMultiplier = list.Slider(acceleratedRotCorpseMultiplier, 1f, 40f);

                list.CheckboxLabeled("Living produce room heat", ref livingProduceHeatEnabled,
                    "A stockpiled crop or food built to radiate warmth stops pushing any heat into its "
                  + "room; it still rots, ferments, or does whatever else it already did.");
                list.CheckboxLabeled("Warm ground (living mat heating)", ref warmGroundEnabled,
                    "A biome built with warm living ground stops heating rooms floored on it; those "
                  + "rooms need heaters like anywhere else.");
                list.Label("Warm ground: up to " + warmGroundOffsetCelsius.ToString("0") + " C above the outdoor temperature");
                list.Label("How much warmth living ground gives a room floored on it, and how fast it "
                         + "delivers it. Never past 21 C, so it helps a lot in the cold without ever "
                         + "replacing a heater.");
                warmGroundOffsetCelsius = list.Slider(warmGroundOffsetCelsius, 0f, 30f);

                list.CheckboxLabeled("Sheen exposure (the Rot)", ref sheenExposureEnabled,
                    "Unroofed pawns stop accumulating Sheen coating during Sheen-fall weather, and it "
                  + "can no longer seed spore flesh. The Sheen-fall/storm/mist weathers themselves "
                  + "keep occurring either way.");
                list.CheckboxLabeled("Sunlight scald", ref sunlightScaldEnabled,
                    "A hediff built to burn its carrier in direct sunlight stops building up; whatever "
                  + "severity a carrier already has is frozen, not cleared.");
                list.CheckboxLabeled("Leachmoss wild spawning", ref leachmossEnabled,
                    "A fast-spreading moss built to race everything else for fertile open ground stops being "
                  + "offered by the wild-plant spawner, on every map immediately. Moss already growing is left "
                  + "standing; it just never re-takes an emptied cell or appears on fresh ground until this is "
                  + "back on.");
                list.CheckboxLabeled("Tree fall (crack, shatter, gnaw)", ref treeFallEnabled,
                    "A cracking giant tree stops rolling and warning, a hazard aura built to shatter trees "
                  + "stops felling them, and a creature built to gnaw one down stops seeking a trunk to chew.");
                list.GapLine();
            }
            if (Group(list, "Gear, letters and notices", RimMandrake.Shared.SettingScope.Now, new[] { "launchHeldColonistWarningEnabled", "livePrepStrictViability", "treasureConscienceEnabled", "hazardApparelAIAwarenessEnabled", "biomeArrivalLettersEnabled", "grazingSuppressionHookEnabled", "shadeLessonsEnabled" }))
            {
                list.CheckboxLabeled("Warn at gravship launch about held colonists", ref launchHeldColonistWarningEnabled,
                    "The launch confirmation names any colonist or prisoner held inside something (a brine jacket, "
                  + "a creature that swallowed them) so you can free them first. Never blocks the launch.");
                list.CheckboxLabeled("Live preparations: strict viability", ref livePrepStrictViability,
                    "Strict: a living brew or symbiont is ruined by cold, so a fridge destroys it and it "
                  + "must be drunk where it was made. Lenient: cold no longer ruins it — but it still "
                  + "dies of old age within a couple of days either way.");
                list.CheckboxLabeled("Treasure-sale conscience", ref treasureConscienceEnabled,
                    "A colonist carrying a symbiont stops feeling anything when the colony sells the "
                  + "treasures that symbiont came from.");
                list.CheckboxLabeled("Hazard apparel AI awareness", ref hazardApparelAIAwarenessEnabled,
                    "Colonists stop factoring heat armor, heat insulation and Sheen protection into their own apparel "
                  + "choice, so nobody picks up a boil-suit unprompted — you're back to a manual outfit "
                  + "policy for hazard gear. The gear's actual protection is unaffected either way.");
                list.CheckboxLabeled("Biome arrival letters", ref biomeArrivalLettersEnabled,
                    "The first gravship landing in a biome carrying a survival-reads letter stops "
                  + "announcing it. A letter already delivered this save is never recalled, and nothing "
                  + "is marked as seen while this is off, so turning it back on still introduces every "
                  + "biome not yet landed in.");
                list.CheckboxLabeled("Grazing suppression hook", ref grazingSuppressionHookEnabled,
                    "A plant-eating pawn's bite stops being recorded as encroachment suppression. Has no "
                  + "visible effect yet on any install — the hook is armed but the suppression system it "
                  + "feeds hasn't shipped.");
                list.CheckboxLabeled("Shade gear is learned by study", ref shadeLessonsEnabled,
                    "On: a biome's own plants and hides can be studied for shade ideas, and a colonist who watches "
                  + "an animal dash between shades learns portable shade. The idea projects stay hidden until "
                  + "studied, and two ideas take a parasol or shade tent project to 75%. Off: nothing is studiable "
                  + "for them, crossings teach nothing, and the idea projects are ordinary research from the start, "
                  + "still with their discount. The parasol and tent projects are the same either way.");
                list.GapLine();
            }
            list.End();
            lastContentHeight = list.CurHeight + 12f;
            Widgets.EndScrollView();
        }
    }

    public class RM_EnvironmentalHazardsMod : Mod
    {
        public static RM_EnvironmentalHazardsSettings settings;

        public RM_EnvironmentalHazardsMod(ModContentPack content) : base(content)
        {
            settings = GetSettings<RM_EnvironmentalHazardsSettings>();
            RM_MechanicGates.Register(RM_ShadeLessons.GateKey, () => RM_EnvironmentalHazardsSettings.shadeLessonsEnabled);
        }

        public override string SettingsCategory()
        {
            return "Environmental Hazards Kit";
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            settings.DoWindowContents(inRect);
        }
    }
}
