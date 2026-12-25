using System;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using Verse;
using Verse.AI;
using RimMandrake.CreatureBehaviors;
using RimMandrake.EnvironmentalHazards;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // How the Stillsand switches reach the engines that live in sibling mods. Each hook acts on Stillsand's
    // own maps or Stillsand's own creature defs only, and never writes a sibling's saved setting (other biomes
    // share these engines). Where the sibling reads its own global flag inline, the hook lowers that flag for
    // the length of ONE call on one of our pawns and puts it back in a finalizer (so even an exception
    // restores it); the sibling's own "switched off" path then does its own clean-up.
    //
    //   pinned sun ............ postfix RM_MapComponent_PinnedSun.IsActive (false on an RM_Stillsand map)
    //   swimmers / droids ..... prefix+finalizer RM_CompSandSwim.CompTick and Notify_SwimmerKilled (our defs)
    //   drums ................. prefix+finalizer RM_CompDrumLure.CompTick (our defs)
    //   eggs .................. prefix CompProximityHatch.RunScan (our defs; looked up by name, soft)
    //   giants' shade ......... prefix RM_JobGiver_FollowShadowCaster.TryGiveJob, postfix RM_Comp_ShadowCaster.PostSpawnSetup
    //   arrival letter ........ prefix RM_GameComponent_BiomeArrivalLetters.Notify_GravshipLanded
    //   wreck field ........... RM_MechanicGates.Register("Stillsand", ...) — Wreckage's own per-key gate
    //   Master off, new map ... postfix BiomeDef.CommonalityOfAnimal / WildPlantSpawner.GetCommonalityOfPlant
    // ════════════════════════════════════════════════════════════════════
    [StaticConstructorOnStartup]
    public static class RM_StillsandScopePatches
    {
        public static string Armed = "";

        static RM_StillsandScopePatches()
        {
            Harmony h = new Harmony("mandrake.rm.stillsand.scope");
            Try(h, AccessTools.PropertyGetter(typeof(RM_MapComponent_PinnedSun), nameof(RM_MapComponent_PinnedSun.IsActive)),
                null, nameof(PinnedSunPostfix), null, "pinnedSun");
            Try(h, AccessTools.Method(typeof(RM_CompSandSwim), nameof(RM_CompSandSwim.CompTick)),
                nameof(SwimPrefix), null, nameof(RestoreFinalizer), "swim");
            Try(h, AccessTools.Method(typeof(RM_CompSandSwim), nameof(RM_CompSandSwim.Notify_SwimmerKilled)),
                nameof(SwimKilledPrefix), null, nameof(RestoreFinalizer), "swimKill");
            Try(h, AccessTools.Method(typeof(RM_CompDrumLure), nameof(RM_CompDrumLure.CompTick)),
                nameof(DrumPrefix), null, nameof(RestoreFinalizer), "drum");
            Type hatch = AccessTools.TypeByName("RimMandrake.ProximityHatch.CompProximityHatch");
            if (hatch != null)
                Try(h, AccessTools.Method(hatch, "RunScan"), nameof(HatchPrefix), null, null, "hatch");
            if (hatch != null)
                Try(h, AccessTools.Method(typeof(RCellFinder), "CanWanderToCell"), null, nameof(WanderClearPostfix), null, "wanderClear");
            Try(h, AccessTools.Method(typeof(RM_JobGiver_FollowShadowCaster), "TryGiveJob"),
                nameof(FollowPrefix), null, null, "follow");
            Try(h, AccessTools.Method(typeof(RM_Comp_ShadowCaster), nameof(RM_Comp_ShadowCaster.PostSpawnSetup)),
                null, nameof(CasterSpawnPostfix), null, "caster");
            Try(h, AccessTools.Method(typeof(RM_GameComponent_BiomeArrivalLetters), nameof(RM_GameComponent_BiomeArrivalLetters.Notify_GravshipLanded)),
                nameof(ArrivalLetterPrefix), null, null, "letter");
            Try(h, AccessTools.Method(typeof(BiomeDef), nameof(BiomeDef.CommonalityOfAnimal)),
                null, nameof(AnimalPostfix), null, "animals");
            Try(h, AccessTools.Method(typeof(BiomeDef), nameof(BiomeDef.CommonalityOfCoastalAnimal)),
                null, nameof(AnimalPostfix), null, "coastal");
            Try(h, AccessTools.Method(typeof(WildPlantSpawner), "GetCommonalityOfPlant"),
                null, nameof(PlantPostfix), null, "plants");
            RM_MechanicGates.Register("Stillsand", () => RM_StillsandScope.WreckField);
            Try(h, AccessTools.Method(typeof(RM_MapComponent_ShadeGrid), "BuildGlareLayer"),
                null, nameof(GlareLayerPostfix), null, "noSandGlare");
            Try(h, AccessTools.Method(typeof(GenTemperature), nameof(GenTemperature.OffsetFromSunCycle)),
                null, nameof(SunCyclePostfix), null, "flatDay");
            Type swell = AccessTools.TypeByName("RimMandrake.FlowWorks.RM_MapComponent_Swell");
            if (swell != null)
                Try(h, AccessTools.Method(swell, "MapComponentUpdate"), nameof(SwellDrawPrefix), null, null, "noSandSwell");
            Try(h, AccessTools.Method(typeof(JobGiver_SeekSafeTemperature), "TryGiveJob"), null, nameof(SeekShadePostfix), null, "seekShade");
            Try(h, AccessTools.Method(typeof(JobGiver_Wander), "TryGiveJob"), null, nameof(WanderShadePostfix), null, "wanderShade");
            Try(h, AccessTools.Method(typeof(JobGiver_GetJoy), "TryGiveJob"), null, nameof(JoyShadePostfix), null, "joyShade");
            Try(h, AccessTools.Method(typeof(JobGiver_IdleJoy), "TryGiveJob"), null, nameof(JoyShadePostfix), null, "idleJoyShade");
            Type swimWater = AccessTools.TypeByName("RimMandrake.FlowWorks.Swimming.RM_SwimWater");
            if (swimWater != null)
                Try(h, AccessTools.Method(swimWater, "WaterMetresAt"), null, nameof(SandIsNotWaterPostfix), null, "sandNotWater");
            Try(h, AccessTools.Method(typeof(RM_MapComponent_TrackGrid), "StyleFor"), nameof(WakeStylePrefix), null, null, "wakeSize");
            Try(h, AccessTools.Method(typeof(RM_CompSandSwim), "RecordWakeTrough"), nameof(WakeFlankPrefix), null, nameof(WakeFlankFinalizer), "wakeFlanks");
            Armed += " wreckGate";
            RM_StillsandScope.ApplyNow(); // defs are loaded: settle the rumble sound on the swimmer defs
        }

        private static void Try(Harmony h, MethodBase target, string prefix, string postfix, string finalizer, string name)
        {
            if (target == null)
            {
                Log.Warning("[Stillsand] settings hook '" + name + "': target not found; that switch cannot act there.");
                return;
            }
            try
            {
                h.Patch(target,
                    prefix: prefix == null ? null : new HarmonyMethod(typeof(RM_StillsandScopePatches), prefix),
                    postfix: postfix == null ? null : new HarmonyMethod(typeof(RM_StillsandScopePatches), postfix),
                    finalizer: finalizer == null ? null : new HarmonyMethod(typeof(RM_StillsandScopePatches), finalizer));
                Armed += " " + name;
            }
            catch (Exception e)
            {
                Log.Warning("[Stillsand] settings hook '" + name + "' failed: " + e.Message);
            }
        }

        // Bar 2 (a skull is full shade): the engine's sand-glare floor keeps 35 % sun on every natural sand cell even
        // under full shade. Glare is 0.2.0 on the Stillsand, so on a Stillsand map the floor is dropped: shade on
        // sand is as deep as its caster makes it.
        private static readonly FieldInfo glareFloorField = AccessTools.Field(typeof(RM_MapComponent_ShadeGrid), "glareFloor");
        private static readonly FieldInfo shadeGridMap = AccessTools.Field(typeof(MapComponent), "map");

        public static void GlareLayerPostfix(MapComponent __instance)
        {
            Map m = __instance?.map;
            if (m != null && m.Biome != null && m.Biome.defName == "RM_Stillsand" && RM_StillsandScope.Master && glareFloorField != null)
            {
                glareFloorField.SetValue(__instance, null);
            }
        }

        // Bar 2 (the sun never moves): a fixed sun has no morning and no night, so the vanilla +-7 C swing by hour
        // is flattened on a Stillsand tile while its sun is pinned.
        public static void SunCyclePostfix(PlanetTile tile, ref float __result)
        {
            if (__result == 0f || !RM_StillsandScope.PinnedSun) return;
            try
            {
                if (tile.Valid && Find.WorldGrid != null && Find.WorldGrid[tile]?.PrimaryBiome == RM_StillsandScope.Biome) __result = 0f;
            }
            catch { }
        }

        // FlowWorks' deep sand carries the Water tag, so its lake-wave drawing lays blue-white crests and swash over
        // any deep-sand field of 300 cells or more. A sand sea has no waves: nothing of the swell is drawn on a
        // Stillsand map. (FlowWorks itself is not changed.)
        public static bool SwellDrawPrefix(MapComponent __instance)
        {
            return !(RM_StillsandScope.Master && RM_StillsandScope.IsStillsand(__instance?.map));
        }

        // The sun cooks, but nobody stands in it and dies without trying to leave. The game's own "seek safe
        // temperature" finds no safe room on a Stillsand map (the shade is still 42 C), so an overheating person stood
        // in the open until dead. review_001 ST-5: the choice is RM_StillsandShadeSeek's (whole-map search for the
        // coolest reachable shade, idle people go before any heatstroke and stay; this hook is the rescue for a person
        // whose stroke has reached 0.15). seekShadeJobs counts every job these hooks gave.
        public static int seekShadeJobs;
        public static void SeekShadePostfix(Pawn pawn, ref Job __result)
        {
            if (__result != null) return;
            try
            {
                Job j = RM_StillsandShadeSeek.RescueJob(pawn);
                if (j != null) { __result = j; seekShadeJobs++; }
            }
            catch (Exception e) { Log.ErrorOnce("[Stillsand] seek shade: " + e, 0x51A5EE1); }
        }

        // Idle: a wander under a sun that is too hot becomes a walk to the shade, or a wait inside it.
        public static void WanderShadePostfix(Pawn pawn, ref Job __result)
        {
            if (__result == null || !RM_StillsandScope.PinnedSun || pawn == null || !pawn.IsColonist) return;
            try
            {
                Job j = RM_StillsandShadeSeek.IdleShadeJob(pawn, "wander");
                if (j != null) { __result = j; seekShadeJobs++; }
            }
            catch (Exception e) { Log.ErrorOnce("[Stillsand] wander shade: " + e, 0x51A5EE2); }
        }

        // Idle or recreation: a joy job whose place is hotter than the person's comfort gives way to the shade.
        public static void JoyShadePostfix(Pawn pawn, ref Job __result)
        {
            if (__result == null || !RM_StillsandScope.PinnedSun || pawn == null || !pawn.IsColonist) return;
            if (__result.def == JobDefOf.Goto || __result.def == JobDefOf.GotoWander || __result.def == JobDefOf.Wait_Wander) return; // ours already
            try
            {
                if (!RM_StillsandShadeSeek.JobTakesIntoHeat(pawn, __result)) return;
                Job j = RM_StillsandShadeSeek.IdleShadeJob(pawn, "joy:" + __result.def.defName);
                if (j != null) { __result = j; seekShadeJobs++; RM_StillsandShadeSeek.joySwap++; }
            }
            catch (Exception e) { Log.ErrorOnce("[Stillsand] joy shade: " + e, 0x51A5EE3); }
        }

        // Deep sand is slow ground, not water (design: "Deep sand is slow"). FlowWorks reads any Water-tagged terrain as
        // half a metre of water or more, so a pawn lying down on deep sand (asleep, downed), or a short one standing,
        // was swimming and drowning in it (FirstLanding 2026-12-19: nine of ten dead Jawa carried RM_PitDrowning).
        // The depth of deep sand is 0 for every swim and drowning rule, on every map and whatever the switches say:
        // this is a safety rule, not a feature. (FlowWorks itself is not changed; a pit dug there is no longer deep sand.)
        public static int sandNotWaterHits;
        public static void SandIsNotWaterPostfix(Map map, IntVec3 c, ref float __result)
        {
            if (__result <= 0f || map == null || !c.InBounds(map)) return;
            TerrainDef t = map.terrainGrid.TerrainAt(c);
            if (t != null && t.defName == "RM_DeepSand") { __result = 0f; sandNotWaterHits++; }
        }

        // The wake trough: the engine draws each wake print 0.9 cells long, so a swimmer's line reads as dashes,
        // worst on diagonals (1.41 cells apart). The Stillsand's wake sprite is drawn long enough to join up; walkers'
        // footprints keep their size.
        // ST-1 (review 001): three stamps side by side read as three ruled lines. Now the centre print draws ONE shaded
        // trough (RM_SandTrough_a..d, made by tools/art/make_trough.py) about three cells wide, rotated to the heading,
        // and the flank prints draw nothing (they stay in the record for the probes and the erasers).
        // A flank print is one written while flankPrint is set: by RecordWakeTrough (live swimmers) or by the landing
        // track's re-lay for its side cells.
        public static bool flankPrint;
        private static int troughVariant;
        public static void WakeStylePrefix(ref string texPath, ref float drawSize)
        {
            if (!RM_StillsandScope.Master || texPath != "Things/Tracks/RM_SandWake") return;
            if (flankPrint)
            {
                texPath = "Things/Tracks/RM_SandTroughFlank";
                return;
            }
            texPath = "Things/Tracks/RM_SandTrough_" + "abcd"[troughVariant++ & 3];
            // print sizes: small 0.36, medium 0.6, large 0.9, huge 1.32 (printSize 0.6) -> trough width in cells
            drawSize = drawSize < 0.5f ? 2.4f : drawSize < 0.8f ? 3.4f : drawSize < 1.1f ? 3.8f : 5.6f;
        }
        public static void WakeFlankPrefix() { flankPrint = true; }
        public static void WakeFlankFinalizer() { flankPrint = false; }

        // ── pinned sun ──
        public static void PinnedSunPostfix(RM_MapComponent_PinnedSun __instance, ref bool __result)
        {
            if (__result && !RM_StillsandScope.PinnedSun && RM_StillsandScope.IsStillsand(__instance.map)) __result = false;
        }

        // ── one-call lowering of a sibling flag (bit 1 swim, 2 droid immunity, 4 drum lure) ──
        public static void SwimPrefix(ThingComp __instance, ref int __state)
        {
            __state = 0;
            if (!RM_StillsandScope.Ours(__instance.parent?.def)) return;
            if (!RM_StillsandScope.Swimmers && RM_CreatureBehaviorsSettings.sandSwimEnabled)
            {
                RM_CreatureBehaviorsSettings.sandSwimEnabled = false; // CompTick then surfaces it and stops
                __state |= 1;
            }
            if (!RM_StillsandScope.SwimmersIgnoreDroids && RM_CreatureBehaviorsSettings.sandSwimDroidImmunity)
            {
                RM_CreatureBehaviorsSettings.sandSwimDroidImmunity = false;
                __state |= 2;
            }
        }

        public static void SwimKilledPrefix(ThingComp __instance, ref int __state)
        {
            __state = 0;
            if (RM_StillsandScope.Ours(__instance.parent?.def) && !RM_StillsandScope.Swimmers && RM_CreatureBehaviorsSettings.sandSwimEnabled)
            {
                RM_CreatureBehaviorsSettings.sandSwimEnabled = false; // an ordinary kill: no funnel, no take
                __state |= 1;
            }
        }

        public static void DrumPrefix(ThingComp __instance, ref int __state)
        {
            __state = 0;
            if (RM_StillsandScope.Ours(__instance.parent?.def) && !RM_StillsandScope.Drums && RM_CreatureBehaviorsSettings.drumLureEnabled)
            {
                RM_CreatureBehaviorsSettings.drumLureEnabled = false; // CompTick then drops the lure and shows the drummer
                __state |= 4;
            }
        }

        public static void RestoreFinalizer(int __state)
        {
            if ((__state & 1) != 0) RM_CreatureBehaviorsSettings.sandSwimEnabled = true;
            if ((__state & 2) != 0) RM_CreatureBehaviorsSettings.sandSwimDroidImmunity = true;
            if ((__state & 4) != 0) RM_CreatureBehaviorsSettings.drumLureEnabled = true;
        }

        // ── eggs ──
        public static bool HatchPrefix(ThingComp __instance)
        {
            if (!RM_StillsandScope.HatchOnApproach && RM_StillsandScope.Ours(__instance.parent?.def)) return false;
            return RM_TrapClutch.Scan(__instance); // ST-2: on a Stillsand map only a pawn going for the clutch sets it off
        }

        public static void WanderClearPostfix(IntVec3 c, Pawn pawn, ref bool __result)
        {
            RM_TrapClutch.WanderPostfix(c, pawn, ref __result);
        }

        // ── giants' shade ──
        public static bool FollowPrefix(Pawn pawn, ref Job __result)
        {
            if (RM_StillsandScope.GiantShade || !RM_StillsandScope.Ours(pawn?.def)) return true;
            __result = null;
            return false;
        }

        public static void CasterSpawnPostfix(RM_Comp_ShadowCaster __instance)
        {
            if (!RM_StillsandScope.GiantShade && __instance.CastsMovingShade && RM_StillsandScope.Ours(__instance.parent?.def))
            {
                RM_MapComponent_ShadeGrid.For(__instance.parent.Map)?.UnregisterMovingCaster(__instance.parent);
            }
        }

        // ── arrival letter ──
        public static bool ArrivalLetterPrefix(Map map)
        {
            return RM_StillsandScope.ArrivalLetters || !RM_StillsandScope.IsStillsand(map);
        }

        // ── Master off: no Stillsand animals or plants spawn on a Stillsand map ──
        public static void AnimalPostfix(BiomeDef __instance, PawnKindDef animalDef, ref float __result)
        {
            if (__result > 0f && !RM_StillsandScope.Master && __instance == RM_StillsandScope.Biome
                && (RM_StillsandScope.Ours(animalDef) || RM_StillsandScope.Ours(animalDef?.race)))
            {
                __result = 0f;
            }
        }

        private static readonly FieldInfo plantSpawnerMap = AccessTools.Field(typeof(WildPlantSpawner), "map");

        public static void PlantPostfix(WildPlantSpawner __instance, ThingDef plant, ref float __result)
        {
            if (__result <= 0f || RM_StillsandScope.Master || !RM_StillsandScope.Ours(plant)) return;
            if (plantSpawnerMap?.GetValue(__instance) is Map m && RM_StillsandScope.IsStillsand(m)) __result = 0f;
        }
    }
}
