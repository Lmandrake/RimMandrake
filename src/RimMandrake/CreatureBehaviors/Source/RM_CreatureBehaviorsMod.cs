using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // ════════════════════════════════════════════════════════════════════
    // MOD_OPTIONS_RETROFIT_1 — Mod Settings for Creature Behaviors.
    //
    // Precedent: src/RimMandrake/GelatinousSlime/Source/SlimeMod.cs and
    // src/RimMandrake/Greentide/Source/RM_GreentideMod.cs.
    //
    // Like EnvironmentalHazards, this assembly is a generic BEHAVIOR KIT:
    // every JobGiver/comp/hediff here reads a DefModExtension off the
    // pawn's race and no-ops instantly for any race that doesn't carry one
    // — this assembly names no race of its own. A master switch per
    // mechanism plus the two rate dials below cover the whole surface.
    //
    //   1. verminBreedingEnabled / breedRateMultiplier — RM_CompVerminBreeder.
    //      Off: a breeder-carrying pawn never spawns offspring. The rate
    //      dial scales how OFTEN it fires (never the population caps, which
    //      stay whatever the race's own extension says).
    //   2. gnawBehaviorEnabled — RM_JobGiver_GnawTargets /
    //      RM_JobDriver_Gnaw. Off: a race built to gnaw buildings/floors
    //      never seeks or starts that job.
    //   3. eatCleanableBehaviorEnabled — RM_ThinkNode_EatCleanable /
    //      RM_JobDriver_EatCleanable. Off: a race built to forage named
    //      items/filth never seeks or starts that job.
    //   4. seekShadeBehaviorEnabled — RM_JobGiver_SeekShade. Off: a race
    //      built to duck under roof in the heat never does.
    //   5. seekMarkedTerrainBehaviorEnabled — RM_JobGiver_SeekMarkedTerrain.
    //      Off: a race built to walk toward tagged terrain never does.
    //   6. silenceCueEnabled — RM_MapComponent_SilenceCue. Off: a predator
    //      hunt never hushes the map's ambient sound (a hush already in
    //      progress still ends normally rather than getting stuck on).
    //   7. sunScaldEnabled / sunScaldSeverityMultiplier — RM_Hediff_SunScald.
    //      Off: the hediff stops climbing or decaying at all (frozen in
    //      place, never removed — a content mod's own stages decide what a
    //      frozen severity means). The dial scales both the climb and the
    //      decay rate together.
    //   8. senseWebEnabled — RM_MapComponent_SenseWeb. Off: registered web
    //      nodes still track (cheap bookkeeping), but the map stops scanning
    //      for and marking intruding pawns.
    //   9. proximitySoundscapeEnabled — RM_MapComponent_ProximitySoundscape.
    //      Off: a tagged def stops contributing hum layers as the camera
    //      moves near it, and any playing layers end.
    //  10. chewAnchorsBehaviorEnabled — RM_JobGiver_ChewAnchors. Off: a
    //      beetle-like race built to chew anchors never seeks one out.
    //  12. aquaticAmbushEnabled — RM_CompAquaticAmbusher / RM_JobDriver_
    //      LungeAttack (GREENTIDE_MECHANICS_2 M7). Off: a tagged pawn never
    //      goes invisible while submerged and never lunges — a hediff it
    //      already carries when this is toggled off is removed on the next
    //      check, so nothing stays invisible forever; the pawn hunts
    //      exactly like a normal vanilla predator from then on.
    //  13. woundLinkEnabled / woundLinkShareMultiplier — RM_CompWoundLink
    //      (ROT_HEALTH_SHARING_1). Off: a fresh wound on a tagged pawn never
    //      mirrors onto same-tag kin, and the victim keeps 100% of it — the
    //      dial scales only the SHARED fraction (never the severity gate or
    //      radius, which stay whatever the race's own extension says).
    //  14. kinMendingEnabled / kinMendingBoostMultiplier —
    //      RM_HediffComp_KinMending (ROT_HEALTH_SHARING_1). Off: kin nearby
    //      never speeds up a tagged pawn's own natural healing. The dial
    //      scales only the extra heal amount (never the kin-count threshold
    //      or radius, which stay whatever the race's own extension says).
    //  15. guardianAlarmEnabled — RM_CompPlantAlarm / RM_Plant_FalseFruit
    //      (ROT_GUARDIAN_GROVES_1, RimUtinni RotSporeKit). Off: a guardian
    //      plant's network alarm never wakes nearby tagged fauna and
    //      harvesting the false-fruit lure never grips the harvester's
    //      ankle — the Rot's tea sources become plain, undefended
    //      harvestables. Card 6 RULED 2026-09-17: this is deliberately
    //      framed as a CONFESSION in its own label, not a neutral
    //      accessibility switch — turning the grove's guardians off is the
    //      player's own conscience talking, not just an easier game. The
    //      spore-gas guardian pattern (RUT_AgelessCap) is a separate,
    //      pre-existing switch — RM_EnvironmentalHazardsSettings'
    //      "Gas emitters"/"Gas damage and transmuting" toggles, which
    //      already cover it kit-wide.
    //  16. grapplerHoldEnabled / grapplerCrushMultiplier — RM_Hediff_Grappled
    //      + RM_CompGrappler (DEEPS_FAUNA_MECHANICS_1, Grabber). Off: any
    //      active hold releases immediately, a fresh pincer hit never starts
    //      a new one, no crush damage is dealt and hurting the grabber no
    //      longer rolls to break a hold (there is none). The dial scales the
    //      per-round crush damage and the hold's tightening rate together
    //      (never the escape chance, rescue chance, round interval or
    //      release radius, which stay whatever the defs say).
    //  17. drinkerFluidSacsEnabled / drinkerPoisonMultiplier —
    //      RM_CompFluidSacs (DEEPS_FAUNA_MECHANICS_1, Drinker). Off: a bite
    //      never restores the drinker's hunger and never poisons it either
    //      — a bite is just a bite. The dial scales only the poison
    //      severity applied on a bad bite (0 = a bad bite is simply never
    //      fed, same as any other unwanted meal, never the hunger restored
    //      from a good one).
    //  18. soulchimePsychicStunEnabled — RM_CompProximityPsychicStun
    //      (DEEPS_FAUNA_MECHANICS_1, Soulchime). Off: nobody gets
    //      psychically stunned for standing too close, wild or tamed.
    //  19. soulchimeShardArmorEnabled / soulchimeShardArmorRateMultiplier —
    //      RM_CompShardArmor (DEEPS_FAUNA_MECHANICS_1, Soulchime). Off: its
    //      shard armor stops growing (never shrinks what's already grown).
    //  20. soulchimeTameSootheEnabled — RM_CompTameSootheAura
    //      (DEEPS_FAUNA_MECHANICS_1, Soulchime). Off: a tamed carrier stops
    //      handing out its soothing memory to nearby colonists.
    //  21. shadeGridEnabled — RM_MapComponent_ShadeGrid (DESERT_SHADE_GRID_
    //      KEYSTONE_1). Off: ShadeAt reports full sun everywhere and the map
    //      stops recomputing the grid at all — every consumer below degrades
    //      to its "no shade found" behaviour, never a stale or wrong read.
    //  22. shadeSeekingWanderEnabled — RM_JobGiver_WanderInShadeGrid. Off: a
    //      shade-wander-tagged animal's idle wandering stops steering toward
    //      shaded cells and falls through to ordinary vanilla wander.
    //  23. heatDrivenBurstEnabled / heatDrivenBurstDecayMultiplier —
    //      RM_HediffComp_ShadeDrivenSeverity (RM_HeatDrivenBurst). Off: the
    //      hediff's severity freezes wherever it currently sits (never
    //      climbs or decays) — a content mod's own trigger and stages decide
    //      what a frozen severity means. The dial scales the decay rate in
    //      both sun and shade together (never the stage thresholds or the
    //      stat offsets, which stay whatever the def says).
    //  24. drumLureEnabled / drumLureChanceMultiplier — RM_CompDrumLure
    //      (DRUM_LURE_PREDATOR_BUILD_1). Off: a lure predator drops any
    //      in-progress compulsion immediately (the victim keeps walking
    //      wherever it was already headed, it just stops being steered) and
    //      never starts a new one; any lingering submersion clears and the
    //      pawn hunts like a normal vanilla predator from then on. The dial
    //      scales only the per-scan appraisal chance (never the radius or
    //      ambush range, which stay whatever the race's own comp says).
    //  25. shadeStaggerEnabled / shadeStaggerGerminationMultiplier —
    //      RM_HediffComp_ShadeStagger (DESERT_STAGGERSEED_BUILD_1). Off: a
    //      creature carrying a corpse-dispersal brood still sickens and still
    //      dies on exactly the same schedule — this switch never touches the
    //      hediff's severity — it simply stops being steered toward shade on
    //      the way down, and nothing germinates at its corpse. The dial scales
    //      only the germination CHANCE (never the stagger, the search radius,
    //      the seedling count or the lethality, which stay whatever the def
    //      says); at 0 the dying still walk for the shadows and the plant
    //      simply never spreads that way.
    //  26. filterFeedingEnabled / filterFeedNutritionMultiplier —
    //      RM_JobGiver_FilterFeedTerrain + RM_JobDriver_FilterFeedTerrain
    //      (DESERT_SHADE_WHALE_FILTERFEED_1). Off: a terrain filter-feeder
    //      never strains the ground for a meal and falls straight through to
    //      ordinary vanilla eating, which its declared foodType still governs
    //      — so it gets hungrier and has to find real food, it never starves
    //      for want of a mechanic. The dial scales only how much one completed
    //      bout restores (never the bout duration, search radius or hunger
    //      threshold, which stay whatever the race's own extension says).
    //  27. dungSeedingEnabled / dungSeedingMultiplier — RM_CompDungSeeder
    //      (DESERT_SHADE_WHALE_FILTERFEED_1). Off: a carrier still drops no
    //      dung from this comp and fertilises nothing (its ordinary vanilla
    //      FilthRate is untouched and still dirties the ground). The dial
    //      scales the growth boost, the seedling count and the wildlife chance
    //      together; at 0 the dung still falls and simply seeds nothing. Never
    //      the shade gate or the radius, which stay whatever the def says.
    //  28. parentalEnrageEnabled — RM_CompParentalEnrage +
    //      RM_MentalState_ParentalEnrage (SHRUBLAND_GIANT_ENRAGE_1). Off: the
    //      young of a "giant with young" race stop being guarded — walking up
    //      to a calf rouses nothing, and the herd is exactly as dangerous as
    //      its stats say and no more. Never touches the adults' own stats,
    //      tools or manhunterOnDamageChance, which still answer for hurting
    //      one. A rage already running ends on its own timer; this switch
    //      only stops new ones starting.
    //  30. seedPassageEnabled / seedPassageGerminationMultiplier —
    //      RM_HediffComp_SeedPassage (GREENTIDE_YEARNING_FRUIT_FILTH_1). Off:
    //      a digestive-accelerant hediff still digests fast and still ends on
    //      exactly the same schedule — this switch never touches the
    //      hediff's severity — it simply leaves no filth and germinates
    //      nothing when it ends. The dial scales only the germination CHANCE
    //      (never the filth drop, the search radius or the seedling count,
    //      which stay whatever the def says); at 0 the filth still falls and
    //      the plant simply never spreads that way.
    //  31. brineBatteryDischargeEnabled / brineBatteryDischargeMultiplier —
    //      RM_CompDefensiveDischarge (WASTELAND_BRINE_BATTERY_DISCHARGE_1,
    //      RUT_BrineBattery). Off: hurting a tagged pawn at close range never
    //      shocks the attacker back. The dial scales only the discharge
    //      strength (never the range or cooldown, which stay whatever the
    //      def says); at 0 a hit is simply never returned.
    //  32. ambientHeatPusherEnabled — RM_CompHeatPusherGated
    //      (WASTELAND_RADIOTHERMAL_SOLITARY_1). Off: a tagged pawn stops
    //      pushing ambient heat into whatever cell/room it currently
    //      occupies — a plain animal from then on, wild or tamed.
    //  33. speciesSpacingEnabled / speciesSpacingCookDamageMultiplier —
    //      RM_JobGiver_AvoidOwnKind + RM_CompHeatCook
    //      (WASTELAND_RADIOTHERMAL_SOLITARY_1). Off: a tagged pawn stops
    //      steering away from other members of its own kind and stops taking
    //      cook-damage for standing too close to one — exactly as sociable
    //      (or not) as any other animal. The dial scales only the cook-tick
    //      damage amount (never the avoid/cook radii or the check interval,
    //      which stay whatever the race's own extension says).
    //  34. reactionSourceSpawnEnabled / reactionSourceBudgetMultiplier —
    //      RM_CompReactionSource + RM_ReactionResponseRule_SpawnPawns
    //      (REACTION_MECHANISM_GENERALISE_1 step 1, GREENTIDE_WASP_SWARM_1)
    //      and, since step 2 (HOSTILE_MOBILE_PLANTS_1),
    //      RM_ReactionPropagationRule_SameKindWithinRadius +
    //      RM_ReactionResponseRule_ActivateSelf (a gallowroot). Off: a
    //      disturbed reaction source (a skerrel gall, a gallowroot, and any
    //      future consumer wired the same way) never builds a reaction event
    //      at all — nothing spawns and nothing wakes its own kind nearby,
    //      same as guardianAlarmEnabled for the shipped alarm. The dial
    //      scales the SHARED event budget only — the one total every
    //      propagation hop and every response spends from — never a
    //      response's own per-map population ceiling or a propagation rule's
    //      own radius/per-neighbour cost, which stay whatever that rule's own
    //      config says. 0 disables the whole family (spawning AND
    //      propagation) without touching the toggle, the same "a number is
    //      the experience" shape as breedRateMultiplier. No new setting is
    //      owed for the plant swarm specifically: it shares this exact dial
    //      because it shares the exact mechanism.
    //  34c. reactionSuppressionEnabled / reactionSuppressionDurationMultiplier
    //      — RM_ReactionSuppression (step 5). Off: no zone is laid and every
    //      IsSuppressed reads false. The dial scales how long a zone lasts
    //      (never its radius, which the caller sets).
    //  34d. homeTetherEnabled — RM_CompHomeTether. Off: a tethered calm
    //      pawn wanders like any wild animal.
    //  35. adhesiveSlickEnabled / adhesiveSlickSeverityMultiplier —
    //      RM_CompAdhesiveSlick (WEBWORK_WEB_STRUCTURES_1, kit §3's deferred
    //      "commandable adhesive slick/locked" mechanism — v1). Off: a
    //      tagged structure's adhesive stops refreshing its slick hediff on
    //      anyone standing on/near it — a carried hediff still decays and
    //      still tends normally, it just never gets topped up again, same
    //      "degrades cleanly" posture as every other toggle here. The dial
    //      scales only the severity added per scan (never the hediff's own
    //      stage thresholds, decay rate or tend rate, which stay whatever
    //      RM_Webwork_Slick says); a structure also carrying CompFlickable
    //      is the player's own on/off command regardless of this setting.
    //  36. shadowFollowEnabled — RM_JobGiver_FollowShadowCaster
    //      (DESERT_GLITTER_BIRDS_COMMENSALS_1). Off: a shadow-follower-
    //      tagged commensal stops tracking the nearest shadow-caster host
    //      and falls through to ordinary vanilla wander — it never seeks
    //      the host out, but nothing stops it standing near one by chance.
    //      movingShadeEnabled — LONGSHADE_GPT_ENRICHMENT_1 §2: a host whose
    //      RM_CompProperties_ShadowCaster sets castShadeHeight (the gloomcast)
    //      casts real moving shade into the grid. Off: the layer is cleared and
    //      the host is a follow-only host again.
    //      heatSoundscapeEnabled / heatSoundscapeVolume — LONGSHADE_GPT_
    //      ENRICHMENT_1 §3 (RM_HeatSoundscape.cs): on a biome carrying
    //      RM_HeatSoundscapeExtension, a lit bed or a shade bed by the
    //      exposure at the CAMERA's cell. Off (or volume 0): no bed.
    //      creatureHeatSoundsEnabled — a herd animal's call at the rim before
    //      a dash, and a giant's far-carrying footfalls (RM_CompFootfalls).
    //      Off: both silent.
    //  37. pinnedSunEnabled / pinnedSunSkyStrength — RM_MapComponent_PinnedSun
    //      + RM_PinnedSunPatches (LONGSHADE_BEDAZZLE_MECHANICS_1 part 1, the
    //      golden hour). Only a biome carrying RM_PinnedSunExtension is
    //      affected. Off: the sky turns day-to-night like anywhere else and
    //      shadows swing with the real sun again (the live event expires on
    //      the next check). The dial scales how strongly the pinned sky paints
    //      over the weather's own; at 0 the colours are vanilla but the
    //      shadow vector stays pinned.
    //  38. falseShadeAmbushEnabled — RM_CompFalseShadeAmbusher +
    //      RM_MapComponent_FalseShade (LONGSHADE_BEDAZZLE_MECHANICS_1 part 2,
    //      the mirrak). Off: a false-shade ambusher never strikes and no
    //      longer reads as shade to shade-seekers — it is a slow, flat
    //      carrion-eater from then on.
    //  39. Direct Sun (SOLAR_HEAT_EXPOSURE_1, DIRECT_SUN_UNIFY_GEOMETRY_ALONE_DECIDES)
    //      — every sunlit map of a fixed-sun world, no biome opt-in.
    //      sunHeatEnabled (master, labelled "Direct Sun") / sunHeatStrength —
    //      standing in the sun adds directSunZenithC × sin(sun elevation)
    //      degrees to what a pawn feels, feeding vanilla comfort and
    //      Heatstroke. Off: no Direct Sun, no sun pathing, no bar anywhere.
    //      directSunZenithC — the planet's one number (default 55).
    //      directSunWeatherDims — a weather's sun factor dims Direct Sun.
    //      On a world with a day/night cycle Direct Sun is off (unsupported).
    //      directionalShadeEnabled — shadows are cast along the sun vector,
    //      height / tan E long. Off: the grid falls back to the old radius-2
    //      ring round every caster.
    //      treeCanopyShadeEnabled / canopyShadeStrength — TREE_SHADE_BUILD_
    //      CROWNS_ON_STILTS: a plant drawn 1.5 cells or more casts its crown
    //      disc down-sun (growth-aware; RM_TreeCrownExtension on a species).
    //      Off: trees cast only the trunk strip. canopyGroundTint — the ground
    //      under crown shade is drawn darker. renderedCrownShadows — the
    //      greatbole's crown shadow drawn as a soft disc down-sun, the
    //      owner's experiment (card 2026-10-19 Q3). shadeOverlayButton — the shade
    //      overlay toggle in the play-settings row, and the readout line.
    //      drawnShadeEnabled — under a fixed sun the game's shadow vector is
    //      pinned to the shade grid's (RM_MapComponent_PinnedSun shadow-only
    //      mode), the solids' lee, tent and parasol shade are drawn
    //      (RM_ShadeOverlayDrawers) and the base game's building shadows
    //      (SectionLayer_SunShadows) are hidden. Off: vanilla clock shadows.
    //      sunPathingEnabled / sunPathCostMultiplier — undrafted pawns
    //      route shade-to-shade. sunLoadBarEnabled — the inspect bar.
    //      mountainShadeEnabled — DirectSun 0.1.0: a mountain casts its band
    //      down-sun (acts at the grid's next rebuild). shadeTakesLightEnabled —
    //      a shaded plant or panel gets less light. Both plain on/off, default on.
    //  40. Shade gear (SHADE_GEAR_FAMILY_1, RM_ShadeGear.cs) — one toggle
    //      per piece: parasolShadeEnabled / shadeTentEnabled /
    //      sunShieldEnabled (the standing lee casters: the Long Shade mast, a
    //      giant's skeleton). Off: that piece casts no shade into the grid
    //      and is ordinary gear (still craftable, still wearable/buildable).
    //      decoyShadeEnabled — RM_DecoyShadeTarp (DECOY_SHADE_TARP_1,
    //      RM_CompDecoyShade): reads as shade to seekers, cools no one. Off
    //      as shipped (next version); off, the tarp is out of the build menu.
    //  41. Shade hopping (SOLAR_HEAT_EXPOSURE_1 §5/§6, RM_ShadeHop.cs) —
    //      maps under Direct Sun only. shadeHopEnabled — wild animals rest in shade, pause at
    //      its edge and sprint to the next patch instead of ambling in the
    //      sun. Off: they wander as vanilla does (sun pathing still applies).
    //      shadeHopRangeMultiplier — how far they will dash (the strictness
    //      dial). dashRingEnabled — the drafted-pawn "back to shade" ring.
    //  42. Sand swimming (STILLSAND_SAND_SWIM_KIT_1, RM_CompSandSwim.cs) — only a
    //      race carrying RM_SandSwimExtension. sandSwimEnabled — off: swimmers walk
    //      the surface like any animal (no submerge, no wake, no rumble).  sandSwim-
    //      DroidImmunity — off: a submerged swimmer will press an attack on a
    //      mechanoid or droid too. sandSwimRumbleVolume — the rumble slider.
    //  43. Sand glare (STILLSAND_SUN_FROM_LATITUDE_1 §5; owner card 2026-10-19
    //      D5: any natural sand under the sun). sandGlareEnabled /
    //      sandGlareStrength — open natural sand keeps a floor of exposure even
    //      in shade; paved floors do not glare. Off: shade on sand works as
    //      anywhere else. (The cover-follows-the-sun toggle was deleted with
    //      the heat kinds: there is no regime switch.)
    //  44. Glare-blind (STILLSAND_GLARE_BLIND_GOGGLES_1, RM_GlareBlind.cs) — only
    //      a biome whose RM_SunHeatExtension names a glareBlindHediff.
    //      glareBlindEnabled — off: nobody gains it; one already carried still
    //      decays away. glareBlindRateMultiplier — how fast full glare blinds.
    //      Immunity (a gene, or eye protection) is never a setting.
    //  45. The mirage (STILLSAND_MIRAGE_CONDITION_1, RM_Mirage.cs) — only a biome
    //      whose RM_SunHeatExtension names a mirageCondition, under a high sun.
    //      mirageEnabled — off: the condition ends on the next recompute, no
    //      shimmer band, no accuracy cut, no new "chasing the water" breaks (one
    //      already running ends on its own). mirageBreakChanceMultiplier — how
    //      often a heat-struck pawn breaks (0 = never; band and shimmer stay).
    //  46. Footprints (FOOTPRINT_TRACK_GRID_1, RM_MapComponent_TrackGrid) — only
    //      where a terrain or filth carries RM_TrackSurfaceExtension (the Warscar's
    //      settled film, the Stillsand's sand). tracksEnabled — THE performance
    //      switch: off, no step is recorded and the layer draws nothing (records
    //      already laid stay saved and reappear when it is turned back on).
    //      trackPoolCap — records kept per map (eviction: small animals first,
    //      then oldest; recent humanlike and large prints kept). trackPrintOpacity.
    //      rollTracksEnabled — RM_Gait.cs, RM_RollPool.cs. Off: a droid or mechanoid on
    //      wheels, treads or metal feet leaves the ordinary footprints again.
    //  47. sandBuriedGraphicEnabled — RM_SandBuriedGraphic.cs
    //      (LONGSHADE_SHEET_STRUCTURAL_RULINGS_1). Off: a race carrying
    //      RM_SandBuriedGraphicExtension draws its ordinary body on sand like any
    //      vanilla animal; purely visual, no behaviour depends on it.
    //  48. floatEnabled / floatStrength — RM_Floating.cs. Off: a race carrying
    //      RM_FloatExtension is drawn on its cell with the game's own shadow. The
    //      dial scales the bob, the drift and the tilt, never the height. Purely visual.
    //      largeShadowEnabled — RM_LargeShadowPatch.cs. Off: a large animal (RM_LargeShadowMath.Takes) has the
    //      game's own shadow, a box of one square at the middle of its picture. Purely visual.
    //      coatFlightEnabled — RM_CoatFlight.cs. Off: a flier in a second coat flies in the first coat's pictures, as in
    //      the game without this mod. Purely visual.
    //  48. perceivedBeautyEnabled / perceivedBeautyMultiplier — RM_PerceivedBeautyPatches.cs
    //      (OLLOPOM_OUTDOOR_BEAUTY). A race carrying RM_PerceivedBeautyExtension adds its beautyOutdoors
    //      (× the multiplier) to its own cell's beauty while that cell is psychologically outdoors. Off: no
    //      creature counts toward perceived beauty, as in vanilla.
    //  49. metalEatingEnabled — RM_CompMetalEater / RM_JobGiver_EatMetal /
    //      RM_MetalEaterPatches (KHORRAK_STEEL_DIET_TIER_1, moved from
    //      SWBestiary). Off: a metal eater neither seeks metal nor digs slag,
    //      and the block on ordinary food lifts, so it grazes like any animal.
    //  50. worldStarsPinned / worldStarsYearlyDrift — RM_WorldStarsPatch
    //      (WORLD_STARS_REPAIR_STILL_SPINNING_FOR_NOBODY). On: the planet
    //      view's stars stop wheeling round the world every day and drift
    //      once a year (6° a day); drift off freezes them. Off: vanilla, the
    //      stars turn daily with the sun. Rendering only.
    //  51. tidalSunGlowByGeometry / tidalTwilightBandDegrees — RM_TidalSunGlowPatch
    //      (SUN_GLOW_DECIDE_WEST_TERMINATOR_SUNBATHING, owner by card 2026-10-20).
    //      On (and only while the planet is tidally locked): daylight is a pure
    //      function of the sun's angle, symmetric west/east, with a dusk band of
    //      the given width below the horizon. Off: the Alien Worlds mod's light.
    //  52. tidalLockNoSeasons — RM_TidalNoSeasonsPatch (LOCKED_SEASONS_DEPLOY_CALENDAR_GOES_FLAT,
    //      owner by card 2026-10-20 "Remove the swing"). On (and only while the
    //      planet is tidally locked): seasonal amplitude 0 on every tile, after
    //      Worldbuilder's and BiomesCore's patches. Off: their seasons.
    //  53. sunFlareHiddenBehindPlanet — RM_SunFlareOcclusionPatch (owner 2026-10-20:
    //      "the sun shining THROUGH the planet"). On: Planet Atmosphere's lens
    //      flare (drawn ZTest Always, additive) is blanked while the line from the
    //      camera to the sun passes through the planet. Off: the flare as that mod
    //      draws it. Rendering only; does nothing without Planet Atmosphere.
    //  54. worldSunPinned — RM_WorldSunPatch (WORLD_STARS_REPAIR_STILL_SPINNING_FOR_NOBODY,
    //      part 2). On: in the planet view the sun disc and the planet's lit side
    //      stay pointed at the substellar point instead of turning once a day.
    //      Off: vanilla (or the Alien Worlds tidal-lock sun when that is active).
    //      Rendering only.
    //  55. tidalLockPresetGuard — RM_TidalLockPresetGuard (TIDAL_LOCK_FIX_PRESET_NAME_WAS_MISSING).
    //      On: a save whose planet type reads TidallyLocked but carries no Worldbuilder
    //      preset name (made without Worldbuilder) loads tidally locked with Worldbuilder
    //      loaded too. Off: that save loads as an ordinary planet with a moving sun.
    // ════════════════════════════════════════════════════════════════════
    public class RM_CreatureBehaviorsSettings : ModSettings
    {
        public static bool verminBreedingEnabled = true;
        public static float breedRateMultiplier = 1f;
        public static bool gnawBehaviorEnabled = true;
        public static bool eatCleanableBehaviorEnabled = true;
        public static bool seekShadeBehaviorEnabled = true;
        public static bool seekMarkedTerrainBehaviorEnabled = true;
        public static bool silenceCueEnabled = true;
        public static bool sunScaldEnabled = true;
        public static float sunScaldSeverityMultiplier = 1f;
        public static bool sunScaldReadsShade = true;
        public static float sunScaldShadeThreshold = 0.5f;
        public static bool senseWebEnabled = true;
        public static bool proximitySoundscapeEnabled = true;
        public static bool chewAnchorsBehaviorEnabled = true;
        public static bool aquaticAmbushEnabled = true;
        public static bool woundLinkEnabled = true;
        public static float woundLinkShareMultiplier = 1f;
        public static bool kinMendingEnabled = true;
        public static float kinMendingBoostMultiplier = 1f;
        public static bool guardianAlarmEnabled = true;
        public static bool grapplerHoldEnabled = true;
        public static float grapplerCrushMultiplier = 1f;
        public static bool drinkerFluidSacsEnabled = true;
        public static float drinkerPoisonMultiplier = 1f;
        public static bool soulchimePsychicStunEnabled = true;
        public static bool soulchimeShardArmorEnabled = true;
        public static float soulchimeShardArmorRateMultiplier = 1f;
        public static bool soulchimeTameSootheEnabled = true;
        public static bool shadeGridEnabled = true;
        public static bool shadeSeekingWanderEnabled = true;
        public static bool heatDrivenBurstEnabled = true;
        public static float heatDrivenBurstDecayMultiplier = 1f;
        public static bool drumLureEnabled = true;
        // CREATURE_BEHAVIOR_LAST_OUTCOME_1 (CB-7): ambushers, lures and alarms keep and show their last decision.
        public static bool lastOutcomeInspectEnabled = true;
        public static float drumLureChanceMultiplier = 1f;
        public static bool shadeStaggerEnabled = true;
        public static float shadeStaggerGerminationMultiplier = 1f;
        public static bool filterFeedingEnabled = true;
        // KHORRAK_STEEL_DIET_TIER_1 — the metal eater (RM_CompMetalEater; moved from SWBestiary). Off: the khorrak grazes like any other animal.
        public static bool metalEatingEnabled = true;
        public static float filterFeedNutritionMultiplier = 1f;
        public static bool dungSeedingEnabled = true;
        public static bool dungHatchRespectsWildlifeCap = true;
        public static float dungSeedingMultiplier = 1f;
        public static bool parentalEnrageEnabled = true;
        public static bool seedPassageEnabled = true;
        public static float seedPassageGerminationMultiplier = 1f;
        public static bool brineBatteryDischargeEnabled = true;
        public static float brineBatteryDischargeMultiplier = 1f;
        public static bool ambientHeatPusherEnabled = true;
        public static bool speciesSpacingEnabled = true;
        public static float speciesSpacingCookDamageMultiplier = 1f;
        public static bool reactionSourceSpawnEnabled = true;
        public static bool alarmOriginRespondsFirst = true;
        public static float reactionSourceBudgetMultiplier = 1f;
        public static bool reactionSuppressionEnabled = true;
        public static float reactionSuppressionDurationMultiplier = 1f;
        public static bool homeTetherEnabled = true;
        public static bool adhesiveSlickEnabled = true;
        public static float adhesiveSlickSeverityMultiplier = 1f;
        // GREENTIDE_PLANT_SIGHT_BLOCK_ENGINE_1 (RM_SightBlockPatches). Defaults =
        // shipped behaviour: a grown blocker plant hides what is behind it from
        // sight AND from ranged fire, one plant deep.
        public static bool sightBlockEnabled = true;
        public static bool sightBlockRangedFire = true;
        public static int sightBlockCellsNeeded = 1;
        public static bool shadowFollowEnabled = true;
        public static bool movingShadeEnabled = true;
        public static bool heatSoundscapeEnabled = true;
        public static float heatSoundscapeVolume = 1f;
        public static bool creatureHeatSoundsEnabled = true;
        // the sound of a biome (Source/Sound): the sources, each with its volume, and what the place does to them
        public static bool biomeCreaturesEnabled = true, biomeWindEnabled = true, biomeLiquidsEnabled = true, stillAirEnabled = true;
        public static float biomeCreaturesVolume = 1f, biomeWindVolume = 1f, biomeLiquidsVolume = 1f;
        public static bool biomeAcousticsEnabled = true, biomeAcousticsAllSounds = true;
        public static float biomeAcousticsStrength = 1f;
        public static bool pinnedSunEnabled = true;
        public static float pinnedSunSkyStrength = 1f;
        public static bool worldStarsPinned = true;
        public static bool worldStarsYearlyDrift = true;
        public static bool sunFlareHiddenBehindPlanet = true;
        public static bool worldSunPinned = true;
        public static bool tidalSunGlowByGeometry = true;
        public static float tidalTwilightBandDegrees = RM_TidalSunGlowMath.DefaultTwilightBandDegrees;
        public static bool tidalLockNoSeasons = true;
        public static bool tidalLockPresetGuard = true;
        public static bool falseShadeAmbushEnabled = true;
        // CREATURE_JOB_INTERRUPTION_POLICY_1 (RM_AmbushJobPolicy): wild ambush predators also take wild animal prey.
        public static bool ambushWildPreyEnabled = true;
        public static bool sunHeatEnabled = true;
        public static float sunHeatStrength = 1f;
        // DIRECT_SUN_SETTINGS_WIRE_FEWER_KNOBS: the planet's one Direct Sun number, and the weather dimmer.
        public static float directSunZenithC = RM_DirectSun.ZenithDefaultC;
        public static bool directSunWeatherDims = true;
        public static bool directionalShadeEnabled = true;
        // DirectSun 0.1.0 rule R_new_rows: two plain on/off rows, default on, no biome in them. The mountain layer
        // (bundle_0_1_0.md step 4) reads mountainShadeEnabled at its next rebuild; the light share (step 5) reads
        // shadeTakesLightEnabled.
        public static bool mountainShadeEnabled = true;
        public static bool shadeTakesLightEnabled = true;
        // R_new_rows' three tuning rows: the mountain's steepness and peak (RM_MountainShade) and the diffuse floor of
        // the light share (RM_LightShare). Each default is the kernel's own constant and says where it comes from there.
        // The steepness row is saved under its own key: the earlier "mountainShadeSlope" held a one-slope flank's value
        // (3 wall heights per cell), which on the convex flank would make a massif cast like a lone ridge.
        public static float mountainShadeSteepness = RM_MountainShade.DefaultSteepness;
        public static float mountainShadePeak = RM_MountainShade.DefaultPeak;
        public static float lightShareDiffuseFloor = RM_LightShare.DefaultDiffuseFloor;
        // TREE_SHADE_BUILD_CROWNS_ON_STILTS: tree crowns cast shade by the sun's geometry, and the shade is shown.
        public static bool treeCanopyShadeEnabled = true;
        public static float canopyShadeStrength = 1f;
        public static bool shadeOverlayButton = true;
        public static bool canopyGroundTint = true;
        /// <summary>His walk of 2026-12-24: shade in the shape of the thing that throws it (RM_SilhouetteShade.cs).</summary>
        public static bool shapedShadeEnabled = true;
        /// <summary>His walk of 2026-12-24: a big plant is clicked by any painted part of its picture (RM_PictureClick.cs).</summary>
        public static bool pictureClickEnabled = true;
        // RIMMANDRAKE_TRY_RENDERED_CROWN_SHADOW_ON_ONE_GIANT_TREE: the greatbole's crown shadow drawn as a soft disc.
        public static bool renderedCrownShadows = true;
        // RIMMANDRAKE_DIRECTSUN_THIS_VERSION_DRAW_THE_REAL_SHADE_FOR (his card, 2026-12-15): where the shade grid casts
        // along a fixed sun, every shadow the game draws obeys that sun, the lee of every solid and the shade of every
        // tent and parasol is drawn, and the base game's building shadows by the clock are not drawn.
        public static bool drawnShadeEnabled = true;
        public static bool sunPathingEnabled = true;
        public static float sunPathCostMultiplier = 1f;
        public static bool sunLoadBarEnabled = true;
        public static bool parasolShadeEnabled = true;
        /// <summary>Owner card 2026-12-23 (question 6): worn apparel with RM_SunWardExtension (a robe, a hood) eases Direct Sun.</summary>
        public static bool sunWardEnabled = true;
        public static bool shadeTentEnabled = true;
        // DirectSun 0.1.0 (RIMMANDRAKE_SWITCH_OFF_DECOY_TARP_UNTIL_NEXT_VERSION): next version, off as shipped; off, the
        // tarp is out of the build menu (RM_DecoyTarpBuildMenu) and no shade-seeker reads a decoy.
        public static bool decoyShadeEnabled = false;
        // SHIP_TOW_LINE_1: the salvage winch (RM_CompSalvageWinch). PROVISIONAL numbers.
        // VERMIN_EAT_BREEDING_FOOD_1: a food-gated breeder eats the pile it breeds on, and food it cannot walk to does not count. PROVISIONAL.
        public static bool verminBreedingEatsFood = true;
        public static int verminLitterFoodUnits = 3;
        public static bool salvageWinchEnabled = true;
        public static float salvageWinchRange = 15f;
        public static float salvageWinchMaxMass = 400f;
        public static float salvageWinchReelSpeed = 1f;
        public static bool sunShieldEnabled = true;
        public static bool shadeHopEnabled = true;
        public static float shadeHopRangeMultiplier = 1f;
        public static bool dashRingEnabled = true;
        public static bool sandSwimEnabled = true;
        public static bool sandSwimDroidImmunity = true;
        public static float sandSwimRumbleVolume = 1f;
        public static bool sandGlareEnabled = true;
        public static float sandGlareStrength = 1f;
        public static bool glareBlindEnabled = true;
        public static float glareBlindRateMultiplier = 1f;
        public static bool mirageEnabled = true;
        public static float mirageBreakChanceMultiplier = 1f;
        public static bool tracksEnabled = true;
        public static bool rollTracksEnabled = true;
        public static bool sandBuriedGraphicEnabled = true;
        public static bool floatEnabled = true;
        public static float floatStrength = 1f;
        public static bool largeShadowEnabled = true;
        public static bool coatFlightEnabled = true;
        // RM_CompSandSwimActs.cs (0.3.4). Off: a body in the sand ends in a level line with the heap in front, as before.
        public static bool sandEdgeEnabled = true;
        // OLLOPOM_OUTDOOR_BEAUTY — RM_PerceivedBeautyPatches.cs. Off: creatures add nothing to perceived beauty (vanilla).
        public static bool perceivedBeautyEnabled = true;
        public static float perceivedBeautyMultiplier = 1f;
        // CHILL_CREATURES_VANISH_1 — RM_WildLeaveNotice.cs. Off: wild animals leave a too-warm/too-cold
        // map (or leave starving) silently, as vanilla does.
        public static bool wildLeaveNoticeEnabled = true;
        public static int trackPoolCap = RM_TrackPool.DefaultCapacity;
        public static float trackPrintOpacity = 0.7f;
        // WEBWORK_TRACTION_LANCE_BUILD_1 — the traction lance (RM_Building_TractionLance + RM_CompTetherPull).
        // Defaults PROVISIONAL (FOUNDRY's first values; tuned in live play).
        public static bool lanceEnabled = true;
        public static float lanceRange = 12f;
        public static float lanceReelSpeed = 1f;
        public static float lanceCooldownSeconds = 15f;
        public static bool lanceFriendlyPull = true;
        public static float lanceSnapChance = 0.06f;
        public static float lanceClothMultiplier = 1f;
        public static float lanceDevilstrandMultiplier = 1f;
        public static float lanceThrixweaveMultiplier = 1f;

        // CREATURE_BEHAVIORS_SETTINGS_SCREEN_1: the shipped value of every public static setting above, read from the field
        // initialisers. MUST stay the LAST static field initialiser in this class (C# runs them in textual order), or it
        // would capture a later field's default as null/0. Per-group "Reset" writes these back.
        private static readonly Dictionary<string, object> shippedDefaults = SnapshotDefaults();

        private static Dictionary<string, object> SnapshotDefaults()
        {
            var d = new Dictionary<string, object>();
            foreach (FieldInfo f in typeof(RM_CreatureBehaviorsSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
                if (f.FieldType == typeof(bool) || f.FieldType == typeof(float) || f.FieldType == typeof(int))
                    d[f.Name] = f.GetValue(null);
            return d;
        }

        public static void ResetFields(string[] names)
        {
            foreach (string n in names)
            {
                FieldInfo f = typeof(RM_CreatureBehaviorsSettings).GetField(n, BindingFlags.Public | BindingFlags.Static);
                if (f != null && shippedDefaults.TryGetValue(n, out object v)) f.SetValue(null, v);
            }
        }

        // ---- the screen: search, collapsible groups, per-group reset, "used by" (SETTINGS_SCREEN_KIT_1 widgets) ----
        private static string searchQuery = "";
        private static readonly HashSet<string> collapsedGroups = new HashSet<string>();
        private static Dictionary<string, List<string>> usedByCache;

        /// <summary>Loaded defs (things and hediffs) whose comps or modExtensions are one of keywords' types. Read from the
        /// loaded defs each time the screen is first opened in a session, never hand-kept.</summary>
        private static List<string> UsedBy(string[] keywords)
        {
            if (usedByCache == null) usedByCache = new Dictionary<string, List<string>>();
            string key = string.Join("|", keywords);
            if (usedByCache.TryGetValue(key, out List<string> hit)) return hit;
            var found = new List<string>();
            if (keywords.Length > 0)
            {
                foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
                {
                    bool use = false;
                    if (d.comps != null) foreach (CompProperties c in d.comps) { if (Names(c, keywords)) { use = true; break; } }
                    if (!use && d.modExtensions != null) foreach (DefModExtension e in d.modExtensions) { if (Names(e, keywords)) { use = true; break; } }
                    if (use) found.Add(d.label.NullOrEmpty() ? d.defName : d.label);
                }
                foreach (HediffDef h in DefDatabase<HediffDef>.AllDefsListForReading)
                {
                    if (h.comps == null) continue;
                    foreach (HediffCompProperties c in h.comps) { if (Names(c, keywords)) { found.Add((h.label.NullOrEmpty() ? h.defName : h.label) + " (hediff)"); break; } }
                }
                found.Sort();
            }
            usedByCache[key] = found;
            return found;
        }

        private static bool Names(object o, string[] keywords)
        {
            string tn = o.GetType().Name;
            foreach (string k in keywords) if (tn.IndexOf(k, System.StringComparison.OrdinalIgnoreCase) >= 0) return true;
            return false;
        }

        /// <summary>Group header (click to collapse), then the "Used by" line and effect scope, then a reset button. Returns
        /// whether the controls should draw. A search matches the group title or any of its setting names.</summary>
        private static bool Group(Listing_Standard list, string title, string[] names, string[] keywords, RimMandrake.Shared.SettingScope scope = RimMandrake.Shared.SettingScope.Now,
            string noDefs = "Used by: a map-wide message, no creature def")
        {
            bool searching = !string.IsNullOrWhiteSpace(searchQuery);
            if (searching)
            {
                bool hit = RimMandrake.Shared.SettingsKitCore.Matches(title, searchQuery);
                foreach (string n in names) if (!hit && RimMandrake.Shared.SettingsKitCore.Matches(n, searchQuery)) hit = true;
                if (!hit) return false;
            }
            bool open = searching || !collapsedGroups.Contains(title);
            Text.Font = GameFont.Medium;
            if (list.ButtonText((open ? "- " : "+ ") + title))
            {
                if (!collapsedGroups.Remove(title)) collapsedGroups.Add(title);
            }
            Text.Font = GameFont.Small;
            if (!open) return false;
            List<string> users = UsedBy(keywords);
            string who = keywords.Length == 0 ? noDefs
                       : users.Count == 0 ? "Used by: no loaded def uses this right now"
                       : "Used by " + users.Count + " loaded def" + (users.Count == 1 ? "" : "s") + " (hover to list)";
            // Scope AUDITED per group against the source (2026-10-10): every setting is read where it acts, on a tick, a job or an
            // event, so [now] is true for all groups but Sun heat. Sun heat's grid-derived settings (exposure, glare, path cost,
            // heat kind) are baked by RM_MapComponent_ShadeGrid.Recompute every 2000 ticks (~33 s), hence [next pulse].
            list.Label((string)(who + "   " + RimMandrake.Shared.SettingsKitCore.ScopeTag(scope)),
                -1f, users.Count == 0 ? (TipSignal?)null : new TipSignal(string.Join(", ", users.Take(40)) + (users.Count > 40 ? ", ..." : "")));
            RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => ResetFields(names));
            return true;
        }

        private static Vector2 scrollPosition;
        private static float lastContentHeight = 2400f;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref verminBreedingEnabled, "verminBreedingEnabled", true);
            Scribe_Values.Look(ref breedRateMultiplier, "breedRateMultiplier", 1f);
            Scribe_Values.Look(ref gnawBehaviorEnabled, "gnawBehaviorEnabled", true);
            Scribe_Values.Look(ref eatCleanableBehaviorEnabled, "eatCleanableBehaviorEnabled", true);
            Scribe_Values.Look(ref seekShadeBehaviorEnabled, "seekShadeBehaviorEnabled", true);
            Scribe_Values.Look(ref seekMarkedTerrainBehaviorEnabled, "seekMarkedTerrainBehaviorEnabled", true);
            Scribe_Values.Look(ref silenceCueEnabled, "silenceCueEnabled", true);
            Scribe_Values.Look(ref sunScaldEnabled, "sunScaldEnabled", true);
            Scribe_Values.Look(ref sunScaldSeverityMultiplier, "sunScaldSeverityMultiplier", 1f);
            Scribe_Values.Look(ref sunScaldReadsShade, "sunScaldReadsShade", true);
            Scribe_Values.Look(ref sunScaldShadeThreshold, "sunScaldShadeThreshold", 0.5f);
            Scribe_Values.Look(ref senseWebEnabled, "senseWebEnabled", true);
            Scribe_Values.Look(ref proximitySoundscapeEnabled, "proximitySoundscapeEnabled", true);
            Scribe_Values.Look(ref chewAnchorsBehaviorEnabled, "chewAnchorsBehaviorEnabled", true);
            Scribe_Values.Look(ref aquaticAmbushEnabled, "aquaticAmbushEnabled", true);
            Scribe_Values.Look(ref woundLinkEnabled, "woundLinkEnabled", true);
            Scribe_Values.Look(ref woundLinkShareMultiplier, "woundLinkShareMultiplier", 1f);
            Scribe_Values.Look(ref kinMendingEnabled, "kinMendingEnabled", true);
            Scribe_Values.Look(ref kinMendingBoostMultiplier, "kinMendingBoostMultiplier", 1f);
            Scribe_Values.Look(ref guardianAlarmEnabled, "guardianAlarmEnabled", true);
            Scribe_Values.Look(ref grapplerHoldEnabled, "grapplerHoldEnabled", true);
            Scribe_Values.Look(ref grapplerCrushMultiplier, "grapplerCrushMultiplier", 1f);
            Scribe_Values.Look(ref drinkerFluidSacsEnabled, "drinkerFluidSacsEnabled", true);
            Scribe_Values.Look(ref drinkerPoisonMultiplier, "drinkerPoisonMultiplier", 1f);
            Scribe_Values.Look(ref soulchimePsychicStunEnabled, "soulchimePsychicStunEnabled", true);
            Scribe_Values.Look(ref soulchimeShardArmorEnabled, "soulchimeShardArmorEnabled", true);
            Scribe_Values.Look(ref soulchimeShardArmorRateMultiplier, "soulchimeShardArmorRateMultiplier", 1f);
            Scribe_Values.Look(ref soulchimeTameSootheEnabled, "soulchimeTameSootheEnabled", true);
            Scribe_Values.Look(ref shadeGridEnabled, "shadeGridEnabled", true);
            Scribe_Values.Look(ref shadeSeekingWanderEnabled, "shadeSeekingWanderEnabled", true);
            Scribe_Values.Look(ref heatDrivenBurstEnabled, "heatDrivenBurstEnabled", true);
            Scribe_Values.Look(ref heatDrivenBurstDecayMultiplier, "heatDrivenBurstDecayMultiplier", 1f);
            Scribe_Values.Look(ref drumLureEnabled, "drumLureEnabled", true);
            Scribe_Values.Look(ref lastOutcomeInspectEnabled, "lastOutcomeInspectEnabled", true);
            Scribe_Values.Look(ref drumLureChanceMultiplier, "drumLureChanceMultiplier", 1f);
            Scribe_Values.Look(ref shadeStaggerEnabled, "shadeStaggerEnabled", true);
            Scribe_Values.Look(ref shadeStaggerGerminationMultiplier, "shadeStaggerGerminationMultiplier", 1f);
            Scribe_Values.Look(ref filterFeedingEnabled, "filterFeedingEnabled", true);
            Scribe_Values.Look(ref filterFeedNutritionMultiplier, "filterFeedNutritionMultiplier", 1f);
            Scribe_Values.Look(ref metalEatingEnabled, "metalEatingEnabled", true);
            Scribe_Values.Look(ref dungSeedingEnabled, "dungSeedingEnabled", true);
            Scribe_Values.Look(ref dungHatchRespectsWildlifeCap, "dungHatchRespectsWildlifeCap", true);
            Scribe_Values.Look(ref dungSeedingMultiplier, "dungSeedingMultiplier", 1f);
            Scribe_Values.Look(ref parentalEnrageEnabled, "parentalEnrageEnabled", true);
            Scribe_Values.Look(ref seedPassageEnabled, "seedPassageEnabled", true);
            Scribe_Values.Look(ref seedPassageGerminationMultiplier, "seedPassageGerminationMultiplier", 1f);
            Scribe_Values.Look(ref brineBatteryDischargeEnabled, "brineBatteryDischargeEnabled", true);
            Scribe_Values.Look(ref brineBatteryDischargeMultiplier, "brineBatteryDischargeMultiplier", 1f);
            Scribe_Values.Look(ref ambientHeatPusherEnabled, "ambientHeatPusherEnabled", true);
            Scribe_Values.Look(ref speciesSpacingEnabled, "speciesSpacingEnabled", true);
            Scribe_Values.Look(ref speciesSpacingCookDamageMultiplier, "speciesSpacingCookDamageMultiplier", 1f);
            Scribe_Values.Look(ref reactionSourceSpawnEnabled, "reactionSourceSpawnEnabled", true);
            Scribe_Values.Look(ref alarmOriginRespondsFirst, "alarmOriginRespondsFirst", true);
            Scribe_Values.Look(ref reactionSourceBudgetMultiplier, "reactionSourceBudgetMultiplier", 1f);
            Scribe_Values.Look(ref reactionSuppressionEnabled, "reactionSuppressionEnabled", true);
            Scribe_Values.Look(ref reactionSuppressionDurationMultiplier, "reactionSuppressionDurationMultiplier", 1f);
            Scribe_Values.Look(ref homeTetherEnabled, "homeTetherEnabled", true);
            Scribe_Values.Look(ref adhesiveSlickEnabled, "adhesiveSlickEnabled", true);
            Scribe_Values.Look(ref adhesiveSlickSeverityMultiplier, "adhesiveSlickSeverityMultiplier", 1f);
            Scribe_Values.Look(ref sightBlockEnabled, "sightBlockEnabled", true);
            Scribe_Values.Look(ref sightBlockRangedFire, "sightBlockRangedFire", true);
            Scribe_Values.Look(ref sightBlockCellsNeeded, "sightBlockCellsNeeded", 1);
            Scribe_Values.Look(ref shadowFollowEnabled, "shadowFollowEnabled", true);
            Scribe_Values.Look(ref movingShadeEnabled, "movingShadeEnabled", true);
            Scribe_Values.Look(ref heatSoundscapeEnabled, "heatSoundscapeEnabled", true);
            Scribe_Values.Look(ref heatSoundscapeVolume, "heatSoundscapeVolume", 1f);
            Scribe_Values.Look(ref creatureHeatSoundsEnabled, "creatureHeatSoundsEnabled", true);
            Scribe_Values.Look(ref biomeCreaturesEnabled, "biomeCreaturesEnabled", true);
            Scribe_Values.Look(ref biomeCreaturesVolume, "biomeCreaturesVolume", 1f);
            Scribe_Values.Look(ref biomeWindEnabled, "biomeWindEnabled", true);
            Scribe_Values.Look(ref biomeWindVolume, "biomeWindVolume", 1f);
            Scribe_Values.Look(ref biomeLiquidsEnabled, "biomeLiquidsEnabled", true);
            Scribe_Values.Look(ref biomeLiquidsVolume, "biomeLiquidsVolume", 1f);
            Scribe_Values.Look(ref stillAirEnabled, "stillAirEnabled", true);
            Scribe_Values.Look(ref biomeAcousticsEnabled, "biomeAcousticsEnabled", true);
            Scribe_Values.Look(ref biomeAcousticsStrength, "biomeAcousticsStrength", 1f);
            Scribe_Values.Look(ref biomeAcousticsAllSounds, "biomeAcousticsAllSounds", true);
            Scribe_Values.Look(ref pinnedSunEnabled, "pinnedSunEnabled", true);
            Scribe_Values.Look(ref pinnedSunSkyStrength, "pinnedSunSkyStrength", 1f);
            Scribe_Values.Look(ref worldStarsPinned, "worldStarsPinned", true);
            Scribe_Values.Look(ref worldStarsYearlyDrift, "worldStarsYearlyDrift", true);
            Scribe_Values.Look(ref sunFlareHiddenBehindPlanet, "sunFlareHiddenBehindPlanet", true);
            Scribe_Values.Look(ref worldSunPinned, "worldSunPinned", true);
            Scribe_Values.Look(ref tidalSunGlowByGeometry, "tidalSunGlowByGeometry", true);
            Scribe_Values.Look(ref tidalTwilightBandDegrees, "tidalTwilightBandDegrees", RM_TidalSunGlowMath.DefaultTwilightBandDegrees);
            Scribe_Values.Look(ref tidalLockNoSeasons, "tidalLockNoSeasons", true);
            Scribe_Values.Look(ref tidalLockPresetGuard, "tidalLockPresetGuard", true);
            Scribe_Values.Look(ref falseShadeAmbushEnabled, "falseShadeAmbushEnabled", true);
            Scribe_Values.Look(ref ambushWildPreyEnabled, "ambushWildPreyEnabled", true);
            Scribe_Values.Look(ref sunHeatEnabled, "sunHeatEnabled", true);
            Scribe_Values.Look(ref sunHeatStrength, "sunHeatStrength", 1f);
            Scribe_Values.Look(ref directSunZenithC, "directSunZenithC", RM_DirectSun.ZenithDefaultC);
            Scribe_Values.Look(ref directSunWeatherDims, "directSunWeatherDims", true);
            Scribe_Values.Look(ref directionalShadeEnabled, "directionalShadeEnabled", true);
            Scribe_Values.Look(ref mountainShadeEnabled, "mountainShadeEnabled", true);
            Scribe_Values.Look(ref shadeTakesLightEnabled, "shadeTakesLightEnabled", true);
            Scribe_Values.Look(ref mountainShadeSteepness, "mountainShadeSteepness", RM_MountainShade.DefaultSteepness);
            Scribe_Values.Look(ref mountainShadePeak, "mountainShadePeak", RM_MountainShade.DefaultPeak);
            Scribe_Values.Look(ref lightShareDiffuseFloor, "lightShareDiffuseFloor", RM_LightShare.DefaultDiffuseFloor);
            Scribe_Values.Look(ref treeCanopyShadeEnabled, "treeCanopyShadeEnabled", true);
            Scribe_Values.Look(ref canopyShadeStrength, "canopyShadeStrength", 1f);
            Scribe_Values.Look(ref shadeOverlayButton, "shadeOverlayButton", true);
            Scribe_Values.Look(ref canopyGroundTint, "canopyGroundTint", true);
            Scribe_Values.Look(ref shapedShadeEnabled, "shapedShadeEnabled", true);
            Scribe_Values.Look(ref pictureClickEnabled, "pictureClickEnabled", true);
            Scribe_Values.Look(ref renderedCrownShadows, "renderedCrownShadows", true);
            Scribe_Values.Look(ref drawnShadeEnabled, "drawnShadeEnabled", true);
            Scribe_Values.Look(ref sunPathingEnabled, "sunPathingEnabled", true);
            Scribe_Values.Look(ref sunPathCostMultiplier, "sunPathCostMultiplier", 1f);
            Scribe_Values.Look(ref sunLoadBarEnabled, "sunLoadBarEnabled", true);
            Scribe_Values.Look(ref parasolShadeEnabled, "parasolShadeEnabled", true);
            Scribe_Values.Look(ref sunWardEnabled, "sunWardEnabled", true);
            Scribe_Values.Look(ref shadeTentEnabled, "shadeTentEnabled", true);
            Scribe_Values.Look(ref decoyShadeEnabled, "decoyShadeEnabled", false);
            Scribe_Values.Look(ref verminBreedingEatsFood, "verminBreedingEatsFood", true);
            Scribe_Values.Look(ref verminLitterFoodUnits, "verminLitterFoodUnits", 3);
            Scribe_Values.Look(ref salvageWinchEnabled, "salvageWinchEnabled", true);
            Scribe_Values.Look(ref salvageWinchRange, "salvageWinchRange", 15f);
            Scribe_Values.Look(ref salvageWinchMaxMass, "salvageWinchMaxMass", 400f);
            Scribe_Values.Look(ref salvageWinchReelSpeed, "salvageWinchReelSpeed", 1f);
            Scribe_Values.Look(ref sunShieldEnabled, "sunShieldEnabled", true);
            Scribe_Values.Look(ref shadeHopEnabled, "shadeHopEnabled", true);
            Scribe_Values.Look(ref shadeHopRangeMultiplier, "shadeHopRangeMultiplier", 1f);
            Scribe_Values.Look(ref dashRingEnabled, "dashRingEnabled", true);
            Scribe_Values.Look(ref sandSwimEnabled, "sandSwimEnabled", true);
            Scribe_Values.Look(ref sandSwimDroidImmunity, "sandSwimDroidImmunity", true);
            Scribe_Values.Look(ref sandSwimRumbleVolume, "sandSwimRumbleVolume", 1f);
            Scribe_Values.Look(ref sandGlareEnabled, "sandGlareEnabled", true);
            Scribe_Values.Look(ref sandGlareStrength, "sandGlareStrength", 1f);
            Scribe_Values.Look(ref glareBlindEnabled, "glareBlindEnabled", true);
            Scribe_Values.Look(ref glareBlindRateMultiplier, "glareBlindRateMultiplier", 1f);
            Scribe_Values.Look(ref mirageEnabled, "mirageEnabled", true);
            Scribe_Values.Look(ref mirageBreakChanceMultiplier, "mirageBreakChanceMultiplier", 1f);
            Scribe_Values.Look(ref tracksEnabled, "tracksEnabled", true);
            Scribe_Values.Look(ref rollTracksEnabled, "rollTracksEnabled", true);
            Scribe_Values.Look(ref sandBuriedGraphicEnabled, "sandBuriedGraphicEnabled", true);
            Scribe_Values.Look(ref floatEnabled, "floatEnabled", true);
            Scribe_Values.Look(ref largeShadowEnabled, "largeShadowEnabled", true);
            Scribe_Values.Look(ref coatFlightEnabled, "coatFlightEnabled", true);
            Scribe_Values.Look(ref floatStrength, "floatStrength", 1f);
            Scribe_Values.Look(ref sandEdgeEnabled, "sandEdgeEnabled", true);
            Scribe_Values.Look(ref perceivedBeautyEnabled, "perceivedBeautyEnabled", true);
            Scribe_Values.Look(ref perceivedBeautyMultiplier, "perceivedBeautyMultiplier", 1f);
            Scribe_Values.Look(ref wildLeaveNoticeEnabled, "wildLeaveNoticeEnabled", true);
            Scribe_Values.Look(ref trackPoolCap, "trackPoolCap", RM_TrackPool.DefaultCapacity);
            Scribe_Values.Look(ref trackPrintOpacity, "trackPrintOpacity", 0.7f);
            Scribe_Values.Look(ref lanceEnabled, "lanceEnabled", true);
            Scribe_Values.Look(ref lanceRange, "lanceRange", 12f);
            Scribe_Values.Look(ref lanceReelSpeed, "lanceReelSpeed", 1f);
            Scribe_Values.Look(ref lanceCooldownSeconds, "lanceCooldownSeconds", 15f);
            Scribe_Values.Look(ref lanceFriendlyPull, "lanceFriendlyPull", true);
            Scribe_Values.Look(ref lanceSnapChance, "lanceSnapChance", 0.06f);
            Scribe_Values.Look(ref lanceClothMultiplier, "lanceClothMultiplier", 1f);
            Scribe_Values.Look(ref lanceDevilstrandMultiplier, "lanceDevilstrandMultiplier", 1f);
            Scribe_Values.Look(ref lanceThrixweaveMultiplier, "lanceThrixweaveMultiplier", 1f);
        }

        public void DoWindowContents(Rect inRect)
        {
            // Scrolls: the screen outgrew one window height (38 mechanisms).
            Rect viewRect = new Rect(0f, 0f, inRect.width - 20f, Mathf.Max(lastContentHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scrollPosition, viewRect);
            // maxOneColumn is load-bearing: without it overflow wraps into a hidden second column and CurHeight measures only
            // that column, so lastContentHeight collapses to the window height and the rest of the screen is unreachable.
            Listing_Standard list = new Listing_Standard { ColumnWidth = viewRect.width, maxOneColumn = true };
            list.Begin(viewRect);
            searchQuery = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);

            list.Label("This is a toolkit other creatures use for behavior. Turning a piece "
                     + "off only matters for a race that actually uses it.");
            list.GapLine();
            if (Group(list, "Vermin breeding", new[] { "verminBreedingEnabled", "breedRateMultiplier" }, new[] { "VerminBreeder", "VerminPressure" }))
            {
                list.CheckboxLabeled("Vermin breeding", ref verminBreedingEnabled,
                    "A breeder-tagged animal stops spawning offspring near itself.");
                list.Label("Breeding rate: " + breedRateMultiplier.ToString("0.00") + "x");
                breedRateMultiplier = list.Slider(breedRateMultiplier, 0.25f, 3f);
                list.GapLine();
            }
            if (Group(list, "Animal behaviours (gnaw, eat, shade, silence)", new[] { "gnawBehaviorEnabled", "eatCleanableBehaviorEnabled", "seekShadeBehaviorEnabled", "seekMarkedTerrainBehaviorEnabled", "silenceCueEnabled", "proximitySoundscapeEnabled" }, new[] { "GnawTarget", "EatCleanable", "SeekShade", "SeekTarget", "SilenceAura", "ProximitySoundscape" }))
            {
                list.CheckboxLabeled("Gnawing behavior", ref gnawBehaviorEnabled,
                    "A gnaw-tagged animal stops seeking out buildings or floors to chew.");
                list.CheckboxLabeled("Foraging/eating cleanable items", ref eatCleanableBehaviorEnabled,
                    "A tagged animal stops seeking out named items or filth to eat.");
                list.CheckboxLabeled("Seeking shade", ref seekShadeBehaviorEnabled,
                    "A shade-seeking animal stops ducking under roof once it gets hot.");
                list.CheckboxLabeled("Seeking marked terrain", ref seekMarkedTerrainBehaviorEnabled,
                    "A tagged animal stops walking toward terrain it's built to seek out.");
                list.CheckboxLabeled("Predator-hunt silence cue", ref silenceCueEnabled,
                    "A tagged predator's hunt near a colonist stops hushing the map's ambient sound.");
                list.CheckboxLabeled("Proximity soundscapes", ref proximitySoundscapeEnabled,
                    "A tagged plant or building stops adding its hum layer as the view moves near it "
                  + "(the grove falls silent; nothing else changes).");
                list.GapLine();
            }
            if (Group(list, "Sun-scald", new[] { "sunScaldEnabled", "sunScaldSeverityMultiplier", "sunScaldReadsShade", "sunScaldShadeThreshold" }, new[] { "SunHeat" }))
            {
                list.CheckboxLabeled("Sun-scald buildup", ref sunScaldEnabled,
                    "A sun-sensitive pawn's exposure severity stops rising in sun or falling in shade "
                  + "(frozen wherever it currently sits).");
                list.Label("Sun-scald rate: " + sunScaldSeverityMultiplier.ToString("0.00") + "x");
                sunScaldSeverityMultiplier = list.Slider(sunScaldSeverityMultiplier, 0.25f, 3f);
                list.CheckboxLabeled("Sun-scald reads tree shade", ref sunScaldReadsShade,
                    "Under Direct Sun, trees, parasols and cast shade protect from sun-scald as well as roofs "
                  + "(off: only a roof does, as in vanilla's own light-sensitivity).");
                list.Label("Sun-scald shade threshold: " + sunScaldShadeThreshold.ToString("0.00"));
                sunScaldShadeThreshold = list.Slider(sunScaldShadeThreshold, 0.1f, 1f);
                list.GapLine();
            }
            if (Group(list, "Web-sense", new[] { "senseWebEnabled", "chewAnchorsBehaviorEnabled" }, new[] { "SenseWebNode", "ChewAnchors", "Chewable" }))
            {
                list.CheckboxLabeled("Web-sense network", ref senseWebEnabled,
                    "A registered web/anchor network stops sensing and marking intruders "
                  + "(nodes still track, but nothing gets felt).");
                list.CheckboxLabeled("Anchor-chewing behavior", ref chewAnchorsBehaviorEnabled,
                    "A beetle-like animal stops seeking out web anchors to chew through.");
                list.GapLine();
            }
            if (Group(list, "Aquatic ambush", new[] { "aquaticAmbushEnabled" }, new[] { "AquaticAmbusher" }))
            {
                list.CheckboxLabeled("Aquatic ambush (submerge + lunge)", ref aquaticAmbushEnabled,
                    "A tagged animal stops going invisible while submerged in deep water and stops "
                  + "lunging at targets that come into range; any lingering invisibility clears "
                  + "immediately, and the animal hunts like a normal predator from then on.");
                list.GapLine();
            }
            if (Group(list, "Wound sharing and kin mending", new[] { "woundLinkEnabled", "woundLinkShareMultiplier", "kinMendingEnabled", "kinMendingBoostMultiplier" }, new[] { "WoundLink", "KinMending" }))
            {
                list.CheckboxLabeled("Wound sharing", ref woundLinkEnabled,
                    "A serious fresh wound on a tagged animal stops partly mirroring onto same-tag "
                  + "kin nearby; the original victim keeps the full wound instead.");
                list.Label("Wound-sharing amount: " + woundLinkShareMultiplier.ToString("0.00") + "x");
                woundLinkShareMultiplier = list.Slider(woundLinkShareMultiplier, 0f, 2f);
                list.CheckboxLabeled("Kin mending", ref kinMendingEnabled,
                    "A tagged animal stops healing its own wounds faster just because same-tag kin "
                  + "are nearby.");
                list.Label("Kin-mending boost: " + kinMendingBoostMultiplier.ToString("0.00") + "x");
                kinMendingBoostMultiplier = list.Slider(kinMendingBoostMultiplier, 0f, 2f);
                list.GapLine();
            }
            if (Group(list, "Guardian defenses", new[] { "guardianAlarmEnabled" }, new[] { "PlantAlarm", "AlarmResponder" }))
            {
                list.CheckboxLabeled("Guardian defenses (unchecking this is you deciding the grove's "
                  + "own law doesn't apply to you)",
                    ref guardianAlarmEnabled,
                    "Unchecked: you have chosen to strip the Rot's tea sources of what protects them, "
                  + "for your own convenience. The network alarm stops waking nearby guardians and a "
                  + "false-fruit lure stops gripping the hand that picks it — the grove simply lets "
                  + "you take what it would otherwise defend. Not a neutral accessibility setting: "
                  + "it is your own conscience being asked, every time you open this menu.");
                list.GapLine();
            }
            if (Group(list, "Grabber hold-and-crush", new[] { "grapplerHoldEnabled", "grapplerCrushMultiplier" }, new[] { "Grappler" }))
            {
                list.CheckboxLabeled("Grabber hold-and-crush", ref grapplerHoldEnabled,
                    "On: a pawn caught in a grabber's pincer cannot move and takes crush damage every "
                  + "few seconds; break the hold by hurting the grabber (each hit from someone else has "
                  + "a chance to free them). Off: any hold releases immediately and a pincer hit is just a hit.");
                list.Label("Hold crush rate: " + grapplerCrushMultiplier.ToString("0.00") + "x");
                grapplerCrushMultiplier = list.Slider(grapplerCrushMultiplier, 0f, 3f);
                list.GapLine();
            }
            if (Group(list, "Drinker fluid sacs", new[] { "drinkerFluidSacsEnabled", "drinkerPoisonMultiplier" }, new[] { "FluidSacs" }))
            {
                list.CheckboxLabeled("Drinker fluid sacs", ref drinkerFluidSacsEnabled,
                    "On: a drinker's bite feeds it and fills its fluid sacs (more drained fluids from the carcass), "
                  + "but warm iron blood poisons it and it dies within a day. Off: a bite is just a bite, and its "
                  + "sacs never yield anything.");
                list.Label("Bad-blood poison severity: " + drinkerPoisonMultiplier.ToString("0.00") + "x");
                drinkerPoisonMultiplier = list.Slider(drinkerPoisonMultiplier, 0f, 3f);
                list.GapLine();
            }
            if (Group(list, "Soulchime", new[] { "soulchimePsychicStunEnabled", "soulchimeShardArmorEnabled", "soulchimeShardArmorRateMultiplier", "soulchimeTameSootheEnabled" }, new[] { "ProximityPsychicStun", "ShardArmor", "TameSootheAura" }))
            {
                list.CheckboxLabeled("Soulchime psychic stun", ref soulchimePsychicStunEnabled,
                    "On: a Soulchime psychically stuns anyone not of its own faction who gets too close in its "
                  + "line of sight, or who hurts it; psychically deaf pawns are immune. Off: nobody is ever stunned.");
                list.CheckboxLabeled("Soulchime shard armor", ref soulchimeShardArmorEnabled,
                    "A Soulchime's shard armor stops growing (whatever it's already grown stays).");
                list.Label("Shard armor growth rate: " + soulchimeShardArmorRateMultiplier.ToString("0.00") + "x");
                soulchimeShardArmorRateMultiplier = list.Slider(soulchimeShardArmorRateMultiplier, 0f, 3f);
                list.CheckboxLabeled("Soulchime tamed soothing", ref soulchimeTameSootheEnabled,
                    "A tamed Soulchime stops handing out its soothing calm to nearby colonists.");
                list.GapLine();
            }
            if (Group(list, "Shade grid and weather effects", new[] { "shadeGridEnabled", "shadeSeekingWanderEnabled", "heatDrivenBurstEnabled", "heatDrivenBurstDecayMultiplier" }, new[] { "ShadeSeekingWander", "ShadeDrivenSeverity" }))
            {
                list.CheckboxLabeled("Shade grid", ref shadeGridEnabled,
                    "The per-cell shade grid stops computing entirely; every shade-reading behavior "
                  + "below acts as if the whole map were in full sun.");
                list.CheckboxLabeled("Shade-seeking wander", ref shadeSeekingWanderEnabled,
                    "A shade-wander-tagged animal stops steering its idle wandering toward shaded cells.");
                list.CheckboxLabeled("Heat-driven burst/retreat hediff", ref heatDrivenBurstEnabled,
                    "A heat-driven-burst hediff's severity stops climbing or decaying at all (frozen "
                  + "wherever it currently sits).");
                list.Label("Heat-driven burst decay rate: " + heatDrivenBurstDecayMultiplier.ToString("0.00") + "x");
                heatDrivenBurstDecayMultiplier = list.Slider(heatDrivenBurstDecayMultiplier, 0.25f, 3f);
                list.GapLine();
            }
            if (Group(list, "Drum-lure and heat-burst ambush", new[] { "lastOutcomeInspectEnabled", "drumLureEnabled", "drumLureChanceMultiplier" }, new[] { "DrumLure", "HeatBurstPredator", "AggroSeverity" }))
            {
                list.CheckboxLabeled("Record each creature's last decision (developer mode)", ref lastOutcomeInspectEnabled,
                    "Drum-lurers, aquatic ambushers, heat-burst hunters and alarm sources note what they last decided and why "
                  + "(declined, lunge, cooldown...) . The inspect text shows it only while developer mode is on. Text only; takes effect now. Off: nothing is recorded.");
                list.CheckboxLabeled("Drum-lure ambush", ref drumLureEnabled,
                    "A lure predator stops calling victims closer with a false vibration signal; any "
                  + "victim already mid-compulsion is released immediately (they just keep walking "
                  + "wherever they were headed) and the predator hunts like a normal vanilla predator "
                  + "from then on.");
                list.Label("Drum-lure appraisal chance: " + drumLureChanceMultiplier.ToString("0.00") + "x");
                drumLureChanceMultiplier = list.Slider(drumLureChanceMultiplier, 0f, 3f);
                list.GapLine();
            }
            if (Group(list, "Corpse-dispersal seeding", new[] { "shadeStaggerEnabled", "shadeStaggerGerminationMultiplier" }, new[] { "ShadeStagger" }))
            {
                list.CheckboxLabeled("Corpse-dispersal seeding (stagger for shade)", ref shadeStaggerEnabled,
                    "On: a creature dying of a seed-brood walks for the nearest shadow while it still "
                  + "can, and the plant grows from wherever the body falls. Off: it dies exactly as fast "
                  + "and exactly as surely, it just dies where it happens to be standing and leaves "
                  + "nothing growing behind it. This never changes how deadly the fruit is.");
                list.Label("Corpse germination chance: " + shadeStaggerGerminationMultiplier.ToString("0.00") + "x");
                shadeStaggerGerminationMultiplier = list.Slider(shadeStaggerGerminationMultiplier, 0f, 3f);
                list.GapLine();
            }
            if (Group(list, "Filter-feeding", new[] { "filterFeedingEnabled", "filterFeedNutritionMultiplier" }, new[] { "FilterFeed" }))
            {
                list.CheckboxLabeled("Filter-feeding from the ground", ref filterFeedingEnabled,
                    "On: an animal built to strain its food out of the ground (sand, silt) stops on "
                  + "terrain it can feed from and eats there, with no plant or food item involved. "
                  + "Off: it never does, and simply eats like any other animal of its diet — hungrier, "
                  + "but never stuck.");
                list.Label("Filter-feed meal size: " + filterFeedNutritionMultiplier.ToString("0.00") + "x");
                filterFeedNutritionMultiplier = list.Slider(filterFeedNutritionMultiplier, 0.25f, 3f);
                list.GapLine();
            }
            if (Group(list, "Metal-eating creatures", new[] { "metalEatingEnabled" }, new[] { "MetalEater" }))
            {
                list.CheckboxLabeled("Metal-eating creatures", ref metalEatingEnabled,
                    "The khorrak feeds on steel and steel slag instead of grazing, and digs slag up when a map has none. "
                  + "Off: it grazes like any other animal.");
                list.GapLine();
            }
            if (Group(list, "Dung seeding", new[] { "dungSeedingEnabled", "dungSeedingMultiplier", "dungHatchRespectsWildlifeCap" }, new[] { "DungSeeder" }))
            {
                list.CheckboxLabeled("Dung seeding at shade patches", ref dungSeedingEnabled,
                    "On: a big grazer resting in shade leaves dung that fertilises the plants around "
                  + "it, sprouts young ones, and now and then brings a small creature with it — the "
                  + "way seeds and passengers travel between patches that are otherwise cut off from "
                  + "each other. Dung dropped out in the open fertilises nothing. Off: it leaves "
                  + "nothing behind and nothing grows from it.");
                list.Label("Dung seeding strength: " + dungSeedingMultiplier.ToString("0.00") + "x");
                dungSeedingMultiplier = list.Slider(dungSeedingMultiplier, 0f, 3f);
                list.CheckboxLabeled("Dung-hatched young obey the wildlife limit", ref dungHatchRespectsWildlifeCap,
                    "On: a small creature only hatches from dung while the map is below its normal wildlife "
                  + "limit, the same as ordinary wild spawning (CB-4), so a dung trail cannot fill the map. "
                  + "Off: the old behaviour, a chance roll alone.");
                list.GapLine();
            }
            if (Group(list, "Parental enrage", new[] { "parentalEnrageEnabled" }, new[] { "ParentalEnrage" }))
            {
                list.CheckboxLabeled("Giants defend their young", ref parentalEnrageEnabled,
                    "On: getting close to the calf of a giant-with-young animal makes the nearest "
                  + "adult charge you, with no warning at all. It goes after whoever came close and "
                  + "nobody else, and it calms down again once you back off. Off: their young are "
                  + "not guarded, and you can walk right up to one.");
                list.GapLine();
            }
            if (Group(list, "Seed passage", new[] { "seedPassageEnabled", "seedPassageGerminationMultiplier" }, new[] { "SeedPassage" }))
            {
                list.CheckboxLabeled("Seed passage (filth + germination)", ref seedPassageEnabled,
                    "On: when a digestive-accelerant hediff runs its course, the carrier leaves filth "
                  + "behind and may germinate a seedling nearby — free calories with a tax, and the tax "
                  + "is the ground sprouting. Off: the hediff still digests just as fast and ends on the "
                  + "same schedule, it just leaves nothing behind.");
                list.Label("Seed passage germination chance: " + seedPassageGerminationMultiplier.ToString("0.00") + "x");
                seedPassageGerminationMultiplier = list.Slider(seedPassageGerminationMultiplier, 0f, 3f);
                list.GapLine();
            }
            if (Group(list, "Brine battery discharge", new[] { "brineBatteryDischargeEnabled", "brineBatteryDischargeMultiplier" }, new[] { "DefensiveDischarge" }))
            {
                list.CheckboxLabeled("Brine battery defensive discharge", ref brineBatteryDischargeEnabled,
                    "On: hurting a brine battery at close range shocks the attacker back (a stun, not a "
                  + "wound). Off: a hit is simply never returned.");
                list.Label("Discharge strength: " + brineBatteryDischargeMultiplier.ToString("0.00") + "x");
                brineBatteryDischargeMultiplier = list.Slider(brineBatteryDischargeMultiplier, 0f, 3f);
                list.GapLine();
            }
            if (Group(list, "Heat pushing and species spacing", new[] { "ambientHeatPusherEnabled", "speciesSpacingEnabled", "speciesSpacingCookDamageMultiplier" }, new[] { "SpeciesSpacing", "HeatPusher" }))
            {
                list.CheckboxLabeled("Ambient heat pushing", ref ambientHeatPusherEnabled,
                    "A tagged animal stops pushing ambient heat into whatever cell or room it currently "
                  + "occupies, wild or tamed.");
                list.CheckboxLabeled("Species-spacing law", ref speciesSpacingEnabled,
                    "On: a tagged animal steers away from other members of its own kind, and takes heat "
                  + "damage every so often if it fails to keep even that much distance. Off: it neither "
                  + "avoids nor cooks its own kind, same as any other animal.");
                list.Label("Cook-damage rate: " + speciesSpacingCookDamageMultiplier.ToString("0.00") + "x");
                speciesSpacingCookDamageMultiplier = list.Slider(speciesSpacingCookDamageMultiplier, 0f, 3f);
                list.GapLine();
            }
            if (Group(list, "Reaction sources", new[] { "reactionSourceSpawnEnabled", "reactionSourceBudgetMultiplier", "alarmOriginRespondsFirst", "reactionSuppressionEnabled", "reactionSuppressionDurationMultiplier", "homeTetherEnabled" }, new[] { "ReactionSource", "HomeTether" }))
            {
                list.CheckboxLabeled("Reaction sources (gall spawn, plant swarm)", ref reactionSourceSpawnEnabled,
                    "On: disturbing a reaction source (a skerrel gall, a gallowroot, and any future consumer "
                  + "wired the same way) spawns a bounded batch of hostile creatures nearby and/or wakes its "
                  + "own kind within range. Off: disturbing it does nothing at all — no spawn, no swarm, no "
                  + "budget spent.");
                list.Label("Reaction spawn budget: " + reactionSourceBudgetMultiplier.ToString("0.00") + "x");
                reactionSourceBudgetMultiplier = list.Slider(reactionSourceBudgetMultiplier, 0f, 3f);
                list.CheckboxLabeled("Disturbed creature answers its own alarm first", ref alarmOriginRespondsFirst,
                    "On: the creature that was actually disturbed takes its share of the alarm budget before "
                  + "the neighbours it wakes, so a big colony cannot use it all up (CB-1). Off: the old order.");
                list.CheckboxLabeled("Reaction suppression (stench smoke)", ref reactionSuppressionEnabled,
                    "On: a suppressing counter-tool (the stench grenade) marks an area where no reaction "
                  + "source rings, no alarm spreads, no responder answers, and swarming creatures "
                  + "give up. Off: the smoke still does whatever else it does, but reactions ignore it.");
                list.Label("Suppression duration: " + reactionSuppressionDurationMultiplier.ToString("0.00") + "x");
                reactionSuppressionDurationMultiplier = list.Slider(reactionSuppressionDurationMultiplier, 0f, 3f);
                list.CheckboxLabeled("Creatures with a home stay near it", ref homeTetherEnabled,
                    "On: a calm creature tethered to a home (a den, a grove tree) drifts back when it "
                  + "wanders too far. Off: it wanders the map like any wild animal.");
                list.GapLine();
            }
            if (Group(list, "Sound of a biome", new[] { "biomeCreaturesEnabled", "biomeCreaturesVolume", "biomeWindEnabled", "biomeWindVolume", "biomeLiquidsEnabled", "biomeLiquidsVolume", "stillAirEnabled", "biomeAcousticsEnabled", "biomeAcousticsStrength", "biomeAcousticsAllSounds" }, new[] { "RM_VoiceExtension" }))
            {
                list.CheckboxLabeled("Creatures", ref biomeCreaturesEnabled,
                    "On: in a biome with its own sound, each animal calls from where it stands, in its own hours, answers its own "
                  + "kind and cries when it is hurt or flees. You hear the far ones too. Off: the base game's own calls, near the picture only.");
                if (biomeCreaturesEnabled)
                {
                    list.Label("  Volume of the creatures: " + biomeCreaturesVolume.ToStringPercent());
                    biomeCreaturesVolume = list.Slider(biomeCreaturesVolume, 0f, 2f);
                }
                list.CheckboxLabeled("Wind", ref biomeWindEnabled,
                    "On: the biome has its own wind, as loud as the real wind of the map, and it sounds like what it meets near the "
                  + "camera: trees, sand, bare rock, buildings. Off: the base game's wind.");
                if (biomeWindEnabled)
                {
                    list.Label("  Volume of the wind: " + biomeWindVolume.ToStringPercent());
                    biomeWindVolume = list.Slider(biomeWindVolume, 0f, 2f);
                }
                list.CheckboxLabeled("Liquids", ref biomeLiquidsEnabled,
                    "On: water, tar and the other liquids of a biome are heard near the camera, each with its own voice. Off: they are silent.");
                if (biomeLiquidsEnabled)
                {
                    list.Label("  Volume of the liquids: " + biomeLiquidsVolume.ToStringPercent());
                    biomeLiquidsVolume = list.Slider(biomeLiquidsVolume, 0f, 2f);
                }
                list.CheckboxLabeled("Distance changes a sound", ref biomeAcousticsEnabled,
                    "On: a sound from outside the picture is dull and rings on, in the way of the biome. Off: a far sound is only softer.");
                if (biomeAcousticsEnabled)
                {
                    list.Label("  How much: " + biomeAcousticsStrength.ToStringPercent());
                    biomeAcousticsStrength = list.Slider(biomeAcousticsStrength, 0f, 1.5f);
                    list.CheckboxLabeled("  Also shots, blasts and machines", ref biomeAcousticsAllSounds,
                        "On: every sound of the map goes through the same air as the calls. Off: only the biome's own sounds do.");
                }
                list.CheckboxLabeled("Still air", ref stillAirEnabled,
                    "On: in a biome where no wind blows (the Fever Wood), the wind speed is 0: plants stand still and a wind turbine "
                  + "makes nothing. Off: the wind of the base game blows there too.");
                list.GapLine();
            }
            if (Group(list, "Adhesive slick", new[] { "adhesiveSlickEnabled", "adhesiveSlickSeverityMultiplier" }, new[] { "AdhesiveSlick" }))
            {
                list.CheckboxLabeled("Adhesive slick surfaces", ref adhesiveSlickEnabled,
                    "On: a tagged structure's adhesive keeps refreshing its slick hediff on anyone "
                  + "standing on or near it, so lingering climbs from a slow-down toward a near-full "
                  + "stick; a doctor's tend still frees them faster than waiting it out. Off: a hediff "
                  + "already caught still decays and still tends normally, it just never tops back up.");
                list.Label("Adhesive slick strength: " + adhesiveSlickSeverityMultiplier.ToString("0.00") + "x");
                adhesiveSlickSeverityMultiplier = list.Slider(adhesiveSlickSeverityMultiplier, 0f, 3f);
                list.GapLine();
            }
            if (Group(list, "Sight-blocking plants", new[] { "sightBlockEnabled", "sightBlockRangedFire", "sightBlockCellsNeeded" }, new[] { "SightBlocker" }))
            {
                list.CheckboxLabeled("Sight-blocking plants", ref sightBlockEnabled,
                    "On: a plant tagged as a sight blocker (the Greentide's brakkel, tumbel and the rest of "
                  + "its understory), once grown, stops pawns seeing past it — they cannot target, witness "
                  + "or notice what is on the other side. Pathing, fire, explosions and YOUR view of the map "
                  + "are never affected. Off: those plants are ordinary cover again.");
                if (sightBlockEnabled)
                {
                    list.CheckboxLabeled("  Also blocks ranged fire", ref sightBlockRangedFire,
                        "On: nobody can shoot at what the thicket hides (fights in dense jungle become close-"
                      + "quarters). Off: guns and turrets see through it; it still hides things from "
                      + "witnessing and from animals noticing you.");
                    list.Label("  Thicket depth needed to hide something: " + sightBlockCellsNeeded
                        + (sightBlockCellsNeeded == 1 ? " plant" : " plants")
                        + " (higher = more of the jungle stays readable)");
                    sightBlockCellsNeeded = Mathf.RoundToInt(list.Slider(sightBlockCellsNeeded, 1f, 4f));
                    if (sightBlockCellsNeeded < 1) { sightBlockCellsNeeded = 1; }
                }
                list.GapLine();
            }
            if (Group(list, "Shadow followers and moving shade", new[] { "shadowFollowEnabled", "movingShadeEnabled" }, new[] { "ShadowFollower", "ShadowCaster" }))
            {
                list.CheckboxLabeled("Shadow-following commensals", ref shadowFollowEnabled,
                    "On: a tagged small commensal actively tracks and follows the nearest large "
                  + "shadow-casting host creature, staying in its moving shadow. Off: it stops seeking "
                  + "one out and just wanders normally — nothing stops it standing near a host by chance.");
                list.CheckboxLabeled("Giants cast moving shade", ref movingShadeEnabled,
                    "On: a giant built to cast shade (the Long Shade's gloomcast) throws a real shadow that "
                  + "moves with it. Anything looking for shade can shelter in it, and it cools whoever stands "
                  + "in it like the shadow of a rock. Off: its shadow is only something its riders follow.");
                list.GapLine();
            }
            if (Group(list, "Pinned sun and false shade", new[] { "pinnedSunEnabled", "pinnedSunSkyStrength", "worldSunPinned", "worldStarsPinned", "worldStarsYearlyDrift", "sunFlareHiddenBehindPlanet", "tidalSunGlowByGeometry", "tidalTwilightBandDegrees", "tidalLockNoSeasons", "tidalLockPresetGuard", "falseShadeAmbushEnabled", "ambushWildPreyEnabled" }, new[] { "PinnedSun", "FalseShade", "WorldStars", "WorldSun", "TidalSunGlow", "TidalNoSeasons", "Seasons", "TidalLockPreset" }))
            {
                list.CheckboxLabeled("Pinned sun (golden hour)", ref pinnedSunEnabled,
                    "On: a biome built with a pinned sun (the Long Shade) keeps one fixed sunset sky "
                  + "forever — no night — and every shadow on the map points the same way and never "
                  + "moves. Off: the sky turns from day to night like anywhere else and shadows swing "
                  + "with the real sun again.");
                list.Label("Golden-hour sky strength: " + pinnedSunSkyStrength.ToStringPercent());
                pinnedSunSkyStrength = list.Slider(pinnedSunSkyStrength, 0f, 1f);
                list.CheckboxLabeled("Planet view: the sun holds still", ref worldSunPinned,
                    "On: in the planet view the sun and the lit half of the world stay fixed over the point straight "
                  + "below the sun, as on a tidally locked world. Off: the sun goes round the planet once a day as in the "
                  + "base game (or as the Alien Worlds tidal-lock mod sets it, when that is active).");
                list.CheckboxLabeled("Planet view: stars hold still", ref worldStarsPinned,
                    "On: in the planet view the stars no longer wheel round the world every day as if it were "
                  + "spinning; they hold still around the fixed sun. Off: the stars turn once a day as in the base game.");
                if (worldStarsPinned)
                {
                    list.CheckboxLabeled("    Stars drift once a year", ref worldStarsYearlyDrift,
                        "On: the stars drift slowly, one full turn per year (6 degrees a day). Off: they never move.");
                }
                list.CheckboxLabeled("Planet view: no sun flare through the planet", ref sunFlareHiddenBehindPlanet,
                    "On: when the sun is behind the planet, its lens flare (the streak and halo from the Planet Atmosphere "
                  + "mod) is not drawn across the dark side. Off: the flare is drawn whenever the sun is on screen, even "
                  + "through the planet. Does nothing without Planet Atmosphere.");
                list.CheckboxLabeled("Tidally locked world: light follows the sun", ref tidalSunGlowByGeometry,
                    "On: on a tidally locked planet, how bright the day is depends only on how high the sun stands over "
                  + "the place: full light from 30 degrees up, dimmer toward the edge of the day side, a dusk band "
                  + "past it, then night. East and west edges match. Only acts while the planet is tidally locked. "
                  + "Off: the light the Alien Worlds tidal-lock mod computes, where the east edge of the day side reads "
                  + "dark and the west edge of the night side reads lit.");
                if (tidalSunGlowByGeometry)
                {
                    list.Label("    Dusk band past the edge of day: " + tidalTwilightBandDegrees.ToString("0") + " degrees");
                    tidalTwilightBandDegrees = list.Slider(tidalTwilightBandDegrees, 0f, 18f);
                }
                list.CheckboxLabeled("Tidally locked world: no seasons", ref tidalLockNoSeasons,
                    "On: on a tidally locked planet every place keeps the same temperature all year: no summer, no "
                  + "winter. Only acts while the planet is tidally locked. Off: the seasonal swing other mods set "
                  + "(with Worldbuilder loaded, its axial-tilt seasons: a few degrees at the equator, more toward the poles).");
                list.CheckboxLabeled("Keep a tidally locked save locked on load", ref tidalLockPresetGuard,
                    "On: a save of a tidally locked planet made without the Worldbuilder mod still loads tidally locked "
                  + "when Worldbuilder is loaded (it restores the save's missing world preset name). Off: such a save "
                  + "loads as an ordinary planet whose sun rises and sets, and saving it again loses the lock.");
                list.CheckboxLabeled("False-shade ambush (the mirrak)", ref falseShadeAmbushEnabled,
                    "On: a flat ambusher lying in the open looks like shade to animals looking for "
                  + "shade, and seizes whatever lies down in it. Off: it never strikes and nothing "
                  + "mistakes it for shade — it just scavenges the dead.");
                list.CheckboxLabeled("Ambush predators also hunt wild animals", ref ambushWildPreyEnabled,
                    "On (PROVISIONAL default): a wild lunger, drum-lure, heat-burst or similar ambusher also targets wild "
                  + "animals it could hunt by the game's own prey rules, not only creatures hostile to it. None of these "
                  + "ambushes ever takes over a drafted, berserk or player-ordered creature. Off: they target only "
                  + "creatures hostile to them, so wild prey is ignored.");
                list.GapLine();
            }
            if (Group(list, "Direct Sun", new[] { "sunHeatEnabled", "sunHeatStrength", "directSunZenithC", "directSunWeatherDims", "directionalShadeEnabled", "mountainShadeEnabled", "mountainShadeSteepness", "mountainShadePeak", "shadeTakesLightEnabled", "lightShareDiffuseFloor", "treeCanopyShadeEnabled", "canopyShadeStrength", "shadeOverlayButton", "canopyGroundTint", "shapedShadeEnabled", "pictureClickEnabled", "renderedCrownShadows", "drawnShadeEnabled", "sunPathingEnabled", "sunPathCostMultiplier", "sunLoadBarEnabled", "shadeHopEnabled", "shadeHopRangeMultiplier", "dashRingEnabled", "heatSoundscapeEnabled", "heatSoundscapeVolume", "creatureHeatSoundsEnabled", "sandGlareEnabled", "sandGlareStrength", "glareBlindEnabled", "glareBlindRateMultiplier", "mirageEnabled", "mirageBreakChanceMultiplier" }, new[] { "SunHeat", "DirectSun", "SunDash", "HeatSoundscape", "GlareProtection", "Footfalls" }, RimMandrake.Shared.SettingScope.NextPulse))
            {
                list.Label("Direct Sun — the same on every sunlit map: the higher the sun stands, the hotter it is, "
                         + "and the shorter the shadows. A roof or a parasol always protects.");
                list.CheckboxLabeled("Direct Sun", ref sunHeatEnabled,
                    "On: standing in the open sun adds to the temperature a creature feels, so it gets hot, "
                  + "then heatstroke, exactly as it would in a heat wave. Clothing, comfort range and "
                  + "heatstroke work as normal. Smaller creatures heat faster. Off: none of the Direct Sun "
                  + "features below run. The air temperature itself never changes.");
                // Tree crowns also feed the shade-seeking animals on maps with no Direct Sun, so these rows stand
                // outside the master.
                list.CheckboxLabeled("Trees cast shade from their crowns", ref treeCanopyShadeEnabled,
                    "On: every plant drawn 1.5 cells or bigger holds its crown up like a parasol, and the sun throws "
                  + "the crown's shadow on the ground beside it, further the lower the sun. A forest is mostly shade, "
                  + "a clearing is sunlit. A small tree casts a small shadow, a leafless one a thin shadow. "
                  + "Off: a tree throws only a thin trunk shadow, like a post.");
                if (treeCanopyShadeEnabled)
                {
                    list.Label("  Canopy shade strength: " + canopyShadeStrength.ToStringPercent());
                    canopyShadeStrength = list.Slider(canopyShadeStrength, 0f, 1f);
                    list.CheckboxLabeled("  Darken the ground under tree shade", ref canopyGroundTint,
                        "On: the ground in a tree's shadow is drawn a little darker, so you can see a forest's shade "
                      + "at a glance. Off: the ground looks normal (the shade still counts).");
                    list.CheckboxLabeled("  Draw the greatbole's crown shadow (experiment)", ref renderedCrownShadows,
                        "On: under a fixed sun, a greatbole's crown shadow is drawn on the ground as a soft dark disc, "
                      + "where the sun throws it, instead of the flat darkening. Off: the greatbole's shade is shown "
                      + "like every other tree's (the shade still counts either way).");
                }
                list.CheckboxLabeled("Shade takes the shape of the thing", ref shapedShadeEnabled,
                    "On: under a fixed sun, a tree, a skeleton, a wreck or a tent throws the shadow of its own shape, away "
                  + "from the sun and longer the lower the sun, and a colonist is cooler exactly where that shadow lies. "
                  + "Off: a tree throws a round patch of shade, and the other things throw straight strips.");
                list.CheckboxLabeled("Click a big plant by any part of it", ref pictureClickEnabled,
                    "On: a click on any part of a big plant's picture, or of a skeleton or wreck drawn past its own squares, "
                  + "selects it. Off: only a click on the one square it grows from does.");
                list.CheckboxLabeled("Draw the real shade", ref drawnShadeEnabled,
                    "On: under a fixed sun, every shadow the game draws falls away from that sun, and the shade of "
                  + "every wall, rock, building, tent and parasol is drawn on the ground exactly where a colonist is "
                  + "cooler. The base game's own building shadows, which turn with the clock, are not drawn. "
                  + "Off: the game draws its own shadows by the clock again, which can point another way than the "
                  + "shade that counts (the shade still counts either way). Acts at once.");
                list.CheckboxLabeled("Shade overlay button", ref shadeOverlayButton,
                    "On: a button in the bottom-right row shows where the sun is blocked, and how much: roofs, "
                  + "trees, rock, walls and tents. Pointing at a square also names what shades it and what "
                  + "Direct Sun adds there. Off: no button and no readout line.");
                if (sunHeatEnabled)
                {
                    list.Label("  Direct Sun strength: " + sunHeatStrength.ToStringPercent());
                    sunHeatStrength = list.Slider(sunHeatStrength, 0f, 3f);
                    list.Label("  Direct Sun with the sun straight overhead: +" + directSunZenithC.ToString("0") + " °C"
                             + " (lower suns give less: this times the sine of the sun's height)");
                    directSunZenithC = Mathf.Round(list.Slider(directSunZenithC, 0f, 90f));
                    list.CheckboxLabeled("  Weather dims Direct Sun", ref directSunWeatherDims,
                        "On: overcast, rain, fog, snow and storms take some of the sun off (a dust gale most of it). "
                      + "Off: the sun is as strong under any sky.");
                    list.Label("  Direct Sun on worlds with a day and night: off. Unsupported: the shipped world "
                             + "has a fixed sun, so time of day is where you are.");
                    list.CheckboxLabeled("  Shadows fall one way", ref directionalShadeEnabled,
                        "On: every rock, wall and big tree throws its shadow along the sun, longer the lower "
                      + "the sun is — the shade you see is the shade that counts. Off: shade is a small ring "
                      + "around each object instead.");
                    list.CheckboxLabeled("  Mountains cast long shadows", ref mountainShadeEnabled,
                        "On: a mountain throws its shadow down-sun as tall as it is deep, so a great massif shades far "
                      + "across the open ground beside it. On a loaded map this acts at the shade's next rebuild "
                      + "(within about half a minute of play). Off: a mountain shades only under its own roof; the walls' "
                      + "and trees' shadows are as before.");
                    if (mountainShadeEnabled)
                    {
                        list.Label("    How steeply a mountain's flank rises inward: " + mountainShadeSteepness.ToString("0.00")
                                 + " (a square d deep stands 1 + this x (d - 1)\u00b2 wall heights; acts at the shade's next rebuild)");
                        mountainShadeSteepness = list.Slider(mountainShadeSteepness, 0.2f, 2f);
                        list.Label("    How tall a great massif stands: " + mountainShadePeak.ToString("0")
                                 + " wall heights (acts at the shade's next rebuild)");
                        mountainShadePeak = Mathf.Round(list.Slider(mountainShadePeak, 1f, 40f));
                    }
                    list.CheckboxLabeled("  Shade takes light from plants and solar panels", ref shadeTakesLightEnabled,
                        "On: a plant or a solar panel in shade gets less of the sun's light, by the same shade that cools "
                      + "a colonist, so crops in a wall's lee grow slower. Off: shade takes no light; it still cools.");
                    if (shadeTakesLightEnabled)
                    {
                        list.Label("    Sky light kept in full shade: " + lightShareDiffuseFloor.ToStringPercent()
                                 + " of the sun's (a shaded crop always keeps growing)");
                        lightShareDiffuseFloor = list.Slider(lightShareDiffuseFloor, 0.05f, 1f);
                    }
                    list.CheckboxLabeled("  Walk shade to shade", ref sunPathingEnabled,
                        "On: creatures and colonists (unless drafted) prefer routes through shade, even if longer.");
                    list.Label("  How much they avoid the sun: " + sunPathCostMultiplier.ToStringPercent());
                    sunPathCostMultiplier = list.Slider(sunPathCostMultiplier, 0f, 3f);
                    list.CheckboxLabeled("  Sun load bar", ref sunLoadBarEnabled,
                        "Shows a bar when you select one creature under Direct Sun: how close it is to "
                      + "heatstroke, and how much the sun is adding where it stands.");
                    list.CheckboxLabeled("  Animals hop shade to shade", ref shadeHopEnabled,
                        "On: wild animals do not stroll in the open sun. They rest in shade, stop at its edge, "
                      + "then sprint to the next patch of shade they can reach before the heat gets to them. "
                      + "Big animals dash further than small ones. Off: they wander as normal.");
                    if (shadeHopEnabled)
                    {
                        list.Label("    How far they will dash: " + shadeHopRangeMultiplier.ToStringPercent()
                                 + " (lower is stricter)");
                        shadeHopRangeMultiplier = list.Slider(shadeHopRangeMultiplier, 0.25f, 2f);
                    }
                    list.CheckboxLabeled("  Back-to-shade ring", ref dashRingEnabled,
                        "Draws a line on the ground around a selected drafted colonist, showing how far they "
                      + "can go and still get back into shade before heatstroke sets in.");
                    list.CheckboxLabeled("  Heat you can hear", ref heatSoundscapeEnabled,
                        "On a land built with it (the Long Shade): sunlit ground and shade sound different, "
                      + "keyed to where the camera is looking, not to your people. Off: no heat sound bed.");
                    if (heatSoundscapeEnabled)
                    {
                        list.Label("    Heat sound volume: " + heatSoundscapeVolume.ToStringPercent());
                        heatSoundscapeVolume = list.Slider(heatSoundscapeVolume, 0f, 2f);
                    }
                    list.CheckboxLabeled("  Herd calls and giant footfalls", ref creatureHeatSoundsEnabled,
                        "On a land built with it: a herd animal may call out at the edge of shade before it "
                      + "sprints, and a giant's footfalls (the gloomcast's) carry further than you can see. "
                      + "Off: both are silent.");
                    list.CheckboxLabeled("  Sand glare", ref sandGlareEnabled,
                        "On: open sand throws the sun back up, so standing on it in shade still heats you a "
                      + "little. Paved floors do not glare, so a paved patch of shade is fully cool. "
                      + "Off: shade on sand works as anywhere else.");
                    if (sandGlareEnabled)
                    {
                        list.Label("    Sand glare strength: " + sandGlareStrength.ToStringPercent());
                        sandGlareStrength = list.Slider(sandGlareStrength, 0f, 2f);
                    }
                    list.CheckboxLabeled("  Glare-blind", ref glareBlindEnabled,
                        "On a land built with it (the Stillsand): people standing in full glare slowly lose "
                      + "sight, and get it back in shade or indoors. Sun goggles (or any goggles that keep "
                      + "out glare) stop it, and some peoples are born with eyes that never need them. "
                      + "Animals are not affected. Off: nobody is glare-blinded.");
                    if (glareBlindEnabled)
                    {
                        list.Label("    How fast glare blinds: " + glareBlindRateMultiplier.ToStringPercent());
                        glareBlindRateMultiplier = list.Slider(glareBlindRateMultiplier, 0f, 3f);
                    }
                    list.CheckboxLabeled("  The mirage", ref mirageEnabled,
                        "On a land built with it (the Stillsand), under a high sun: the far edge of the map "
                      + "shimmers with water that is not there, the shimmer spoils long shots taken from full "
                      + "sun, and someone suffering heatstroke may set off walking for the water. They stay on "
                      + "the map: they come to, collapse, or stop when a drafted friend reaches them, and you "
                      + "get a letter either way. Off: none of it.");
                    if (mirageEnabled)
                    {
                        list.Label("    How often the heat-struck chase the water: " + mirageBreakChanceMultiplier.ToStringPercent());
                        mirageBreakChanceMultiplier = list.Slider(mirageBreakChanceMultiplier, 0f, 3f);
                    }
                }
                list.GapLine();
            }
            if (Group(list, "Shade gear, vermin food and salvage winch", new[] { "parasolShadeEnabled", "sunWardEnabled", "shadeTentEnabled", "decoyShadeEnabled", "verminBreedingEatsFood", "verminLitterFoodUnits", "salvageWinchEnabled", "salvageWinchRange", "salvageWinchMaxMass", "salvageWinchReelSpeed", "sunShieldEnabled" }, new[] { "ShadeGear", "ShadeCloth", "SalvageWinch" }))
            {
                list.Label("Shade gear — each piece shades the same under any sun. Hot air (steam, volcanic heat) is "
                         + "the air temperature itself: no shade cools it.");
                list.CheckboxLabeled("Parasols cast shade", ref parasolShadeEnabled,
                    "On: a parasol shades the colonist carrying it, and a little of the cell beside them, at any "
                    + "height of the sun. Off: it is just something to carry.");
                list.CheckboxLabeled("Robes ward off the sun", ref sunWardEnabled,
                    "On: clothing made against the sun (a desert robe and its hood) takes most of the direct sun off whoever wears it, "
                    + "on every map. Hot air, fire and steam still hurt. Off: a robe is clothing like any other.");
                list.CheckboxLabeled("Shade tents cast shade", ref shadeTentEnabled,
                    "On: a pitched shade tent is a quick roof: the ground under it is shaded at any height of the "
                    + "sun. Off: it casts no shade.");
                list.CheckboxLabeled("Decoy shade tarps fool shade-seekers (next version)", ref decoyShadeEnabled,
                    "Off as shipped: the decoy tarp belongs to the next version. On: the tarp is in the build menu and "
                    + "reads as shade to animals looking for shade (mirrak hide is the most convincing) though it cools "
                    + "no one. Off: it is not in the build menu, and a tarp already built fools nothing.");
                list.CheckboxLabeled("Breeding vermin eat what they breed on", ref verminBreedingEatsFood,
                    "On: a breeder that needs a food pile (the greatbole grubs and their fruit) uses some of it up with every litter, and "
                  + "food it cannot walk to (behind a wall or a shut-off door) does not count. Clear the food and the infestation starves. "
                  + "Off: the pile is never used up and any pile in range counts.");
                if (verminBreedingEatsFood)
                {
                    list.Label("Food eaten per litter: " + verminLitterFoodUnits);
                    verminLitterFoodUnits = Mathf.RoundToInt(list.Slider(verminLitterFoodUnits, 1f, 20f));
                }
                list.CheckboxLabeled("Salvage winch hooks heavy objects", ref salvageWinchEnabled,
                    "On: a salvage winch can be ordered to hook a wreck chunk, a carcass or a downed beast within reach "
                  + "and drag it home beside the winch, cell by cell. Off: winches do nothing and drop what they hold.");
                if (salvageWinchEnabled)
                {
                    list.Label("Winch reach: " + salvageWinchRange.ToString("0") + " cells");
                    salvageWinchRange = Mathf.Round(list.Slider(salvageWinchRange, 5f, 40f));
                    list.Label("Heaviest load: " + salvageWinchMaxMass.ToString("0") + " kg");
                    salvageWinchMaxMass = Mathf.Round(list.Slider(salvageWinchMaxMass, 50f, 2000f) / 10f) * 10f;
                    list.Label("Reel speed: " + salvageWinchReelSpeed.ToString("0.0") + "x");
                    salvageWinchReelSpeed = list.Slider(salvageWinchReelSpeed, 0.3f, 3f);
                }
                list.CheckboxLabeled("Standing masts and skeletons cast shade", ref sunShieldEnabled,
                    "On: a tall standing thing (a Long Shade shade mast, a giant's skeleton) throws shade on its far "
                    + "side from the sun, longer the lower the sun is. Off: it casts no shade.");
                list.GapLine();
            }
            if (Group(list, "Sand swimmers", new[] { "sandSwimEnabled", "sandSwimDroidImmunity", "sandSwimRumbleVolume" }, new[] { "SandSwim" }))
            {
                list.CheckboxLabeled("Sand swimmers go under the sand", ref sandSwimEnabled,
                    "On: creatures built to swim through loose sand (the vekka, the sand stalker, the krayt) "
                  + "sink out of sight on sand, leaving a dust wake and a rumble, and burst up when they "
                  + "strike, reach rock or are hit. Hard ground stops them. Off: they walk the surface "
                  + "like any animal.");
                if (sandSwimEnabled)
                {
                    list.CheckboxLabeled("  Droids are invisible to swimmers", ref sandSwimDroidImmunity,
                        "On: nothing under the sand goes after a pawn with no water in it, so droids and "
                      + "mechanoids can cross, fish and haul where nothing alive can. Off: swimmers attack them too.");
                    list.Label("  Rumble volume: " + sandSwimRumbleVolume.ToStringPercent());
                    sandSwimRumbleVolume = list.Slider(sandSwimRumbleVolume, 0f, 2f);
                }
                list.GapLine();
            }
            if (Group(list, "Half-buried graphics", new[] { "sandBuriedGraphicEnabled", "sandEdgeEnabled" }, new[] { "SandBuriedGraphic" }))
            {
                list.CheckboxLabeled("Sand meets a body along an uneven edge", ref sandEdgeEnabled,
                    "Where a sand swimmer stands waist-deep, leaps out or goes back under, the sand meets its body along an "
                  + "uneven edge with a soft shadow, and only what stands out of the sand casts a shade; the edge churns and sheds a few grains "
                  + "while the body moves. Off: the body ends in a level line behind a smooth heap. Purely visual.");
                list.CheckboxLabeled("Half-buried-in-sand graphics", ref sandBuriedGraphicEnabled,
                    "Sand burrowers (thraia, drazzik) draw their half-buried art while resting on loose sand. "
                  + "Off: they draw their ordinary body there. Purely visual.");
                list.GapLine();
            }
            if (Group(list, "Floating creatures", new[] { "floatEnabled", "floatStrength" }, new[] { "FloatExtension" }))
            {
                list.CheckboxLabeled("Floating creatures drift and bob", ref floatEnabled,
                    "Creatures held up by gas, by water or by open space hang above the ground, bob and drift slowly, each in its "
                  + "own time, over a soft shadow. One that is downed or killed sinks to the ground. Off: they are drawn standing on "
                  + "the ground like any animal. Purely visual.");
                if (floatEnabled)
                {
                    list.Label("  How far they move: " + floatStrength.ToStringPercent() + " (0%: they hang still)");
                    floatStrength = Mathf.Round(list.Slider(floatStrength, 0f, 2f) * 20f) / 20f;
                }
                list.GapLine();
            }
            if (Group(list, "Shadows of large beasts", new[] { "largeShadowEnabled" }, new string[0], noDefs: "Used by: any mod's animal drawn 2.4 squares or more, and the game's own from 4.9"))
            {
                list.CheckboxLabeled("A large beast's shadow lies at its feet", ref largeShadowEnabled,
                    "A modded animal of 2.4 squares or more, or any larger than a thrumbo, casts a soft shadow as wide as its feet stand, and a flier casts one under its "
                  + "whole body. Off: each has the game's own shadow, which is one square or less. Purely visual.");
                list.GapLine();
            }
            if (Group(list, "Coats of fliers", new[] { "coatFlightEnabled" }, new string[0], noDefs: "Used by: any mod's flier with a second coat that has flight pictures of its own"))
            {
                list.CheckboxLabeled("A flier keeps its own coat in the air", ref coatFlightEnabled,
                    "Some fliers come in more than one coat, such as the shyrack and the urusai. Each coat has wing pictures of its own, so a dark "
                  + "bird stays dark when it takes off. Off: every coat flies in the colours of the common one, as the game does it. Purely visual.");
                list.GapLine();
            }
            if (Group(list, "Pretty creatures outdoors", new[] { "perceivedBeautyEnabled", "perceivedBeautyMultiplier" }, new[] { "PerceivedBeauty" }))
            {
                list.CheckboxLabeled("Pretty creatures add outdoor beauty", ref perceivedBeautyEnabled,
                    "A creature built to be lovely to look at (the ollopom) adds beauty to the spot it stands on "
                  + "while it is outdoors, so colonists nearby feel it in their Beauty need, like a flower bed. "
                  + "Indoors it adds nothing. Off: animals never count toward beauty, as in vanilla.");
                if (perceivedBeautyEnabled)
                {
                    list.Label("  Creature beauty strength: " + perceivedBeautyMultiplier.ToStringPercent());
                    perceivedBeautyMultiplier = list.Slider(perceivedBeautyMultiplier, 0f, 3f);
                }
                list.GapLine();
            }
            if (Group(list, "Wild-leave notice", new[] { "wildLeaveNoticeEnabled" }, new string[0]))
            {
                list.CheckboxLabeled("Say why wild animals leave", ref wildLeaveNoticeEnabled,
                    "When a wild animal walks off a map you are on because it is too warm, too cold or starving "
                  + "there, a message says so (one per species per hour). Off: they leave silently, as in vanilla.");
                list.GapLine();
            }
            if (Group(list, "Footprints", new[] { "tracksEnabled", "rollTracksEnabled", "trackPoolCap", "trackPrintOpacity" }, new[] { "TrackSurface" }))
            {
                list.CheckboxLabeled("Footprints (performance switch)", ref tracksEnabled,
                    "On ground built to take prints (the Warscar's settled film, the Stillsand's sand), "
                  + "everything that walks leaves prints pointing the way it went, invisible things "
                  + "included. They stay until that land's own wind or dunes wipe them. Off: no prints "
                  + "are recorded or drawn. This is the switch to flip if a big map runs slow.");
                if (tracksEnabled)
                {
                    list.CheckboxLabeled("  Wheel tracks and treads", ref rollTracksEnabled,
                        "Droids and mechanoids leave the mark of what touches the ground: wheel grooves, tread bands, "
                      + "a rolling ball's furrow, a dragged trough, small pits under pointed legs. Whatever hovers leaves "
                      + "nothing. Off: they leave ordinary footprints.");
                    list.Label("  Prints kept per map: " + trackPoolCap
                             + " (when full, small animals' prints go first, then the oldest; wheel tracks have as many again)");
                    trackPoolCap = Mathf.RoundToInt(list.Slider(trackPoolCap, 1000f, 20000f) / 500f) * 500;
                    if (trackPoolCap < 1000) { trackPoolCap = 1000; }
                    list.Label("  Print opacity: " + trackPrintOpacity.ToStringPercent());
                    trackPrintOpacity = list.Slider(trackPrintOpacity, 0.1f, 1f);
                }
                list.GapLine();
            }
            if (Group(list, "Traction lance", new[] { "lanceEnabled", "lanceRange", "lanceReelSpeed", "lanceCooldownSeconds", "lanceFriendlyPull", "lanceSnapChance", "lanceClothMultiplier", "lanceDevilstrandMultiplier", "lanceThrixweaveMultiplier" }, new[] { "TetherPull", "TetherStuff" }))
            {
                list.CheckboxLabeled("Traction lance fires and reels", ref lanceEnabled,
                    "Shipped default: ON. A manned traction lance throws a fabric tether at a visible target in range and reels "
                  + "it in. Off: the lance stands idle even when crewed.");
                list.Label("Lance range: " + lanceRange.ToString("0") + " cells (before the tether's fabric)");
                lanceRange = Mathf.Round(list.Slider(lanceRange, 4f, 30f));
                list.Label("Lance reel speed: " + lanceReelSpeed.ToStringPercent());
                lanceReelSpeed = list.Slider(lanceReelSpeed, 0.25f, 4f);
                list.Label("Lance cooldown between throws: " + lanceCooldownSeconds.ToString("0") + " s");
                lanceCooldownSeconds = Mathf.Round(list.Slider(lanceCooldownSeconds, 2f, 120f));
                list.CheckboxLabeled("Lance pulls downed colonists to safety", ref lanceFriendlyPull,
                    "Shipped default: ON. With no enemy in range, the crewed lance ropes a downed colonist and reels them in.");
                list.Label("Chance per cell that a struggling target snaps the tether: " + lanceSnapChance.ToStringPercent());
                lanceSnapChance = list.Slider(lanceSnapChance, 0f, 0.5f);
                list.Label("Tether strength by fabric (scales reach and strength, divides snap chance):");
                list.Label("  Cloth: " + lanceClothMultiplier.ToString("0.00") + "x");
                lanceClothMultiplier = list.Slider(lanceClothMultiplier, 0.25f, 3f);
                list.Label("  Devilstrand: " + lanceDevilstrandMultiplier.ToString("0.00") + "x");
                lanceDevilstrandMultiplier = list.Slider(lanceDevilstrandMultiplier, 0.25f, 3f);
                list.Label("  Thrixweave: " + lanceThrixweaveMultiplier.ToString("0.00") + "x");
                lanceThrixweaveMultiplier = list.Slider(lanceThrixweaveMultiplier, 0.25f, 3f);
                list.GapLine();
            }
            list.End();
            lastContentHeight = list.CurHeight + 12f;
            Widgets.EndScrollView();
        }
    }

    public class RM_CreatureBehaviorsMod : Mod
    {
        public static RM_CreatureBehaviorsSettings settings;

        public RM_CreatureBehaviorsMod(ModContentPack content) : base(content)
        {
            settings = GetSettings<RM_CreatureBehaviorsSettings>();
        }

        public override void WriteSettings()
        {
            base.WriteSettings();
            // Footprints: apply a new cap and redraw with the new opacity / on-off now.
            if (Current.ProgramState != ProgramState.Playing || Find.Maps == null) return;
            foreach (Map map in Find.Maps)
            {
                RM_MapComponent_TrackGrid grid = RM_MapComponent_TrackGrid.For(map);
                grid?.ApplyCapacitySetting();
                map.mapDrawer.WholeMapChanged(RM_TrackDefOf.RM_TrackPrints);
            }
        }

        public override string SettingsCategory()
        {
            return "Creature Behaviors";
        }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            settings.DoWindowContents(inRect);
        }
    }
}
