using System;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.SouthDrawsFront
{
    [StaticConstructorOnStartup]
    public static class SouthDrawsFrontStartup
    {
        static SouthDrawsFrontStartup() => SouthDrawsFrontPatches.Install();
    }

    // The Harmony half of RIMMASTER_FIX_SOUTH_DRAWS_FRONT_SAID_MANY_TIMES (math and measurements: SouthDrawsFrontKernel.cs).
    //   * Pawns: Pawn_DrawTracker.DrawPos's read of SeededYOffset is routed to SouthDrawsFrontPawn.OrderedYOffset.
    //   * Buildings and plants: SectionLayer_ThingsGeneral.TakePrintFrom names the thing being printed; every
    //     Printer_Plane.PrintPlane call it makes is lifted by how far south the thing stands, flat (no tilt).
    //     Map-mesh rebuilds only. Moved here from BiomesShell's RM_PlantDrawOrder (which applied to
    //     plants in our biomes only); this is the one home of the rule.
    //   * Real-time parts: while Thing.DynamicDrawPhase draws a non-plant thing the print path orders, that thing's
    //     DrawPos (so the drawLoc its DrawAt gets, and the parent.DrawPos its comps read) carries the same lift as its
    //     printed quads, so a turret's gun, a battery's bar or a solar panel's fill stay over their lifted body.
    //     The one vanilla building part drawn at an explicit def.altitudeLayer.AltitudeFor() (decompiled 1.6,
    //     CompBandNode.cs:176, the band node's tuning bar) reads PartAltitudeFor instead, which adds the same lift.
    //   * Large animals lying down or dead (LargeAnimals.cs): vanilla draws every sleeping or downed animal at one flat
    //     altitude and every corpse at a random one, so two of them had no order; they take the pawn order instead.
    //   * A large animal behind a large plant (SouthernPlantsOverAnimals.cs): the animal's part of the plant is drawn again
    //     just above that animal, because pawns sit on a layer above every plant.
    // NOT covered: a person or a small animal against a tree, and any pawn against a tall building. Vanilla keeps them in front so
    // the player can see them.
    public static partial class SouthDrawsFrontPatches
    {
        public const string HarmonyId = "mandrake.rm.southdrawsfront";
        public const string LogTag = "[RimMandrake South Draws Front]";

        private static bool installed;
        private static bool pawnRouted, printRouted, realtimeRouted, partsRouted, animalsRouted, plantsOverRouted, fogRouted;
        // The Harmony id under which RimMandrake Patches carried this rule until 2026-12-22. An older RimMandrakePatches.dll still
        // installed beside this mod would lift every building twice.
        private const string FormerHarmonyId = "mandrake.rm.patches.southdrawsfront";

        // The thing SectionLayer_ThingsGeneral is printing, and what its quads get. ThreadStatic: a print on another
        // thread never reads this one's thing.
        [ThreadStatic] private static Thing printing;
        [ThreadStatic] private static bool printingPlant;
        [ThreadStatic] private static bool printingPatched;   // rock or a wall: it lays dark patches on its inner corners
        [ThreadStatic] private static float printingLift;
        [ThreadStatic] private static int printingMapZ;
        [ThreadStatic] private static int printingLayer;

        // The thing DynamicDrawManager is drawing now (main thread, DrawPhase.Draw only) and its lift. drawingThing is a
        // plain static so Thing.DrawPos's postfix costs one reference compare; drawingHere (ThreadStatic) keeps another
        // thread reading the same thing's DrawPos at that moment on vanilla's value.
        private static Thing drawingThing;
        private static float drawingLift;
        [ThreadStatic] private static bool drawingHere;

        public static string Status
        {
            get
            {
                string fog = " Large plants over unexplored rock: " + (!SouthDrawsFrontSettings.crownsOverFog ? "off." : !CrownsOverFog.Available
                    ? "needs RimWorld 1.7." : fogRouted ? "whole." : "NOT patched.");
                if (!SouthDrawsFrontSettings.southDrawsFront)
                    return "Off: vanilla draw order (pawns by a random seed, printed things by their size)." + fog;
                return "Pawns " + (pawnRouted ? "ordered" : "NOT patched") + "; buildings and plants "
                    + (printRouted ? "ordered" : "NOT patched") + "; real-time parts "
                    + (realtimeRouted ? "lifted with their body" : "NOT patched") + "; band node bar "
                    + (partsRouted ? "lifted" : "NOT patched") + "; large animals lying or dead "
                    + (animalsRouted ? "ordered" : "NOT patched") + "; large plants over large animals "
                    + (plantsOverRouted ? "drawn" : "NOT patched") + "." + fog;
            }
        }

        public static void Install()
        {
            if (installed)
                return;
            installed = true;
            RemoveFormerCopy();
            var harmony = new Harmony(HarmonyId);
            try
            {
                MethodInfo drawPos = AccessTools.PropertyGetter(typeof(Pawn_DrawTracker), nameof(Pawn_DrawTracker.DrawPos));
                harmony.Patch(drawPos, transpiler: new HarmonyMethod(typeof(SouthDrawsFrontPatches), nameof(DrawPosTranspiler)));
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch Pawn_DrawTracker.DrawPos: " + e.Message + ". Pawns keep vanilla order.");
            }
            try
            {
                harmony.Patch(AccessTools.Method(typeof(SectionLayer_ThingsGeneral), "TakePrintFrom"),
                    prefix: new HarmonyMethod(typeof(SouthDrawsFrontPatches), nameof(TakePrintFromPrefix)),
                    postfix: new HarmonyMethod(typeof(SouthDrawsFrontPatches), nameof(TakePrintFromPostfix)));
                harmony.Patch(AccessTools.Method(typeof(Printer_Plane), nameof(Printer_Plane.PrintPlane)),
                    prefix: new HarmonyMethod(typeof(SouthDrawsFrontPatches), nameof(PrintPlanePrefix)));
                printRouted = true;
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch the thing printer: " + e.Message + ". Buildings and plants keep vanilla order.");
            }
            try
            {
                harmony.Patch(AccessTools.Method(typeof(Thing), nameof(Thing.DynamicDrawPhase)),
                    prefix: new HarmonyMethod(typeof(SouthDrawsFrontPatches), nameof(DynamicDrawPhasePrefix)),
                    finalizer: new HarmonyMethod(typeof(SouthDrawsFrontPatches), nameof(DynamicDrawPhaseFinalizer)));
                harmony.Patch(AccessTools.PropertyGetter(typeof(Thing), nameof(Thing.DrawPos)),
                    postfix: new HarmonyMethod(typeof(SouthDrawsFrontPatches), nameof(ThingDrawPosPostfix)));
                realtimeRouted = true;
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch Thing.DynamicDrawPhase / Thing.DrawPos: " + e.Message
                    + ". Real-time parts of lifted buildings draw at vanilla altitude.");
            }
            try
            {
                harmony.Patch(AccessTools.Method(typeof(CompBandNode), nameof(CompBandNode.PostDraw)),
                    transpiler: new HarmonyMethod(typeof(SouthDrawsFrontPatches), nameof(PartAltitudeTranspiler)));
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch CompBandNode.PostDraw: " + e.Message + ". Its tuning bar draws at vanilla altitude.");
            }
            try
            {
                harmony.Patch(AccessTools.Method(typeof(PawnRenderer), "GetBodyPos"),
                    postfix: new HarmonyMethod(typeof(LargeAnimals), nameof(LargeAnimals.GetBodyPosPostfix)));
                harmony.Patch(AccessTools.Method(typeof(Corpse), nameof(Corpse.DynamicDrawPhaseAt)),
                    prefix: new HarmonyMethod(typeof(LargeAnimals), nameof(LargeAnimals.CorpseDrawPrefix)));
                harmony.Patch(AccessTools.Method(typeof(PawnRenderTree), nameof(PawnRenderTree.ParallelPreDraw)),
                    postfix: new HarmonyMethod(typeof(LargeAnimals), nameof(LargeAnimals.ParallelPreDrawPostfix)));
                animalsRouted = true;
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch the pawn renderer: " + e.Message + ". Large animals lying down or dead keep vanilla order.");
            }
            try
            {
                harmony.Patch(AccessTools.Method(typeof(SectionLayer_Things), nameof(SectionLayer_Things.Regenerate)),
                    prefix: new HarmonyMethod(typeof(SouthernPlantsOverAnimals), nameof(SouthernPlantsOverAnimals.RegeneratePrefix)));
                harmony.Patch(AccessTools.Method(typeof(Pawn), nameof(Pawn.DynamicDrawPhaseAt)),
                    postfix: new HarmonyMethod(typeof(SouthernPlantsOverAnimals), nameof(SouthernPlantsOverAnimals.PawnDrawPostfix)));
                harmony.Patch(AccessTools.Method(typeof(DynamicDrawManager), nameof(DynamicDrawManager.DrawDynamicThings)),
                    postfix: new HarmonyMethod(typeof(SouthernPlantsOverAnimals), nameof(SouthernPlantsOverAnimals.Flush)));
                plantsOverRouted = true;
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch the plant redraw: " + e.Message + ". A large animal draws over a large plant south of it.");
            }
            try
            {
                harmony.Patch(AccessTools.Method(typeof(SectionLayer_FogOfWar), nameof(SectionLayer_FogOfWar.Regenerate)),
                    postfix: new HarmonyMethod(typeof(CrownsOverFog), nameof(CrownsOverFog.FogPostfix)));
                harmony.Patch(AccessTools.Method(typeof(SectionLayer_LightingOverlay), nameof(SectionLayer_LightingOverlay.Regenerate)),
                    postfix: new HarmonyMethod(typeof(CrownsOverFog), nameof(CrownsOverFog.LightPostfix)));
                harmony.Patch(AccessTools.Method(typeof(DynamicDrawManager), nameof(DynamicDrawManager.DrawDynamicThings)),
                    postfix: new HarmonyMethod(typeof(CrownsOverFog), nameof(CrownsOverFog.DrawPostfix)));
                harmony.Patch(AccessTools.Method(typeof(MapDrawer), nameof(MapDrawer.Dispose)),
                    postfix: new HarmonyMethod(typeof(CrownsOverFog), nameof(CrownsOverFog.MapDrawerDisposePostfix)));
                fogRouted = true;
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch the fog's drawing: " + e.Message + ". Unexplored rock cuts the crown of a large plant beside it.");
            }
            LongEventHandler.ExecuteWhenFinished(RemoveFormerCopy);
            Log.Message(LogTag + " " + Status);
        }

        /// <summary>Before this mod patches, and again after every mod's startup (the older DLL may start later): take the
        /// former copy's patches out, and say so.</summary>
        private static void RemoveFormerCopy()
        {
            if (!Harmony.HasAnyPatches(FormerHarmonyId))
                return;
            new Harmony(HarmonyId).UnpatchAll(FormerHarmonyId);
            Log.Warning(LogTag + " an older RimMandrake Patches also carried this rule; its copy was removed for this run. "
                + "Update RimMandrake Patches.");
        }

        public static IEnumerable<CodeInstruction> DrawPosTranspiler(IEnumerable<CodeInstruction> instructions)
        {
            MethodInfo seeded = AccessTools.PropertyGetter(typeof(Pawn_DrawTracker), nameof(Pawn_DrawTracker.SeededYOffset));
            FieldInfo pawnField = AccessTools.Field(typeof(Pawn_DrawTracker), "pawn");
            MethodInfo ours = AccessTools.Method(typeof(SouthDrawsFrontPawn), nameof(SouthDrawsFrontPawn.OrderedYOffset));
            int replaced = 0;
            foreach (CodeInstruction ins in instructions)
            {
                if (pawnField != null && ins.Calls(seeded))
                {
                    // Stack holds the tracker; add its pawn and call ours (tracker, pawn) -> float, as the getter did.
                    yield return new CodeInstruction(OpCodes.Ldarg_0) { labels = ins.labels, blocks = ins.blocks };
                    yield return new CodeInstruction(OpCodes.Ldfld, pawnField);
                    yield return new CodeInstruction(OpCodes.Call, ours);
                    replaced++;
                    continue;
                }
                yield return ins;
            }
            pawnRouted = replaced == 1;
            if (replaced != 1)
                Log.Error(LogTag + " expected one SeededYOffset read in Pawn_DrawTracker.DrawPos, found " + replaced
                    + (pawnField == null ? " (no pawn field)" : "") + ". Pawns keep vanilla order.");
        }

        public static void TakePrintFromPrefix(Thing t)
        {
            printing = null;
            if (t?.def == null)
                return;
            bool order = SouthDrawsFrontSettings.southDrawsFront;
            printingPatched = t.def.graphicData != null && t.def.graphicData.linkType == LinkDrawerType.CornerFiller;
            if (!order && !(SouthDrawsFrontSettings.crownsOverFog && (printingPatched || t is Plant)))
                return;
            Map map = t.Map;
            if (map == null)
                return;
            int layer = (int)t.def.altitudeLayer;
            bool plant = t is Plant;
            if (plant ? !SouthDrawsFrontKernel.OrdersPlant(layer, MatureCells(t.def)) : !SouthDrawsFrontKernel.Orders(plant, layer))
                return;
            printingPlant = plant;
            printingLayer = layer;
            if (!plant)
                // Every quad of one building gets one lift, so its own parts keep their order.
                printingLift = Lift(t, layer, map.Size.z);
            printingMapZ = map.Size.z;
            printing = t;
        }

        private static float Lift(Thing t, int layer, int mapSizeZ)
        {
            CellRect foot = t.OccupiedRect();
            return SouthDrawsFrontKernel.BuildingLift(layer, foot.minZ, mapSizeZ) + SouthDrawsFrontKernel.BuildingColumn(layer, foot.minX, mapSizeZ);
        }

        /// <summary>How many cells a full-grown plant of this def is drawn across (its larger side).</summary>
        public static float MatureCells(ThingDef def)
        {
            Vector2 d = def.graphicData?.drawSize ?? Vector2.one;
            FloatRange r = def.plant?.visualSizeRange ?? new FloatRange(1f, 1f);
            return Mathf.Max(d.x, d.y) * Mathf.Max(r.min, r.max);
        }

        public static void TakePrintFromPostfix()
        {
            printing = null;
        }

        public static void PrintPlanePrefix(ref Vector3 center, Vector2 size, Material mat, float rot, bool flipUv, Vector2[] uvs,
            Color32[] colors, float uvzPayload, ref float topVerticesAltitudeBias)
        {
            Thing t = printing;
            if (t == null)
                return;
            bool large = rot == 0f && (size.x > SouthDrawsFrontKernel.LargeSize || size.y > SouthDrawsFrontKernel.LargeSize);
            if (!SouthDrawsFrontSettings.southDrawsFront)
            {
                // Vanilla order: the quad prints as it is, and is only put on record for CrownsOverFog.
                if (!printingPlant)
                    center.y = t.def.Altitude + SouthDrawsFrontKernel.CornerPatchLift(center.y - t.def.Altitude, ordered: false);
                else if (large)
                    SouthernPlantsOverAnimals.Record(t, center, size, mat, flipUv, uvs, colors, uvzPayload, center.y > t.def.Altitude, topVerticesAltitudeBias);
                return;
            }
            if (printingPlant)
            {
                // Each picture of a plant prints flat on the common layer, in its cell's row and in a slot of its own there,
                // whatever its donor layer and size (the 2026-10-16 plant rule, now game-wide).
                float carried = center.y - t.def.Altitude;
                if (carried > SouthDrawsFrontKernel.MaxCarriedOffset || carried < -SouthDrawsFrontKernel.MaxCarriedOffset)
                    carried = 0f;   // above it: the plant's snow
                IntVec3 cell = t.Position;
                center.y = SouthDrawsFrontKernel.PlantAltitude(printingLayer, t.def.plant.maxMeshCount, cell.x, cell.z,
                    center.x - cell.x, center.z - cell.z, carried > 0f, printingMapZ);
                if (large)
                    SouthernPlantsOverAnimals.Record(t, center, size, mat, flipUv, uvs, colors, uvzPayload, carried > 0f);
            }
            else
            {
                if (printingPatched)
                    center.y = t.def.Altitude + SouthDrawsFrontKernel.CornerPatchLift(center.y - t.def.Altitude, ordered: true);
                center.y += printingLift;
            }
            topVerticesAltitudeBias = 0f;
        }

        public static void DynamicDrawPhasePrefix(Thing __instance, DrawPhase phase)
        {
            if (phase != DrawPhase.Draw)
                return;   // the parallel phases run on other threads: they never touch the statics
            drawingThing = null;
            drawingHere = false;
            if (!SouthDrawsFrontSettings.southDrawsFront || __instance?.def == null || __instance is Plant)
                return;
            int layer = (int)__instance.def.altitudeLayer;
            if (!SouthDrawsFrontKernel.Orders(false, layer))
                return;
            Map map = __instance.Map;
            if (map == null)
                return;
            drawingLift = Lift(__instance, layer, map.Size.z);
            drawingThing = __instance;
            drawingHere = true;
        }

        public static void DynamicDrawPhaseFinalizer()
        {
            if (drawingHere)
            {
                drawingThing = null;
                drawingHere = false;
            }
        }

        public static void ThingDrawPosPostfix(Thing __instance, ref Vector3 __result)
        {
            if (__instance == drawingThing && drawingHere)
                __result.y += drawingLift;
        }

        /// <summary>A part's explicit layer altitude, lifted with the thing being drawn (zero lift on any other thread,
        /// phase or thing, so vanilla's value).</summary>
        public static float PartAltitudeFor(AltitudeLayer alt)
        {
            float y = alt.AltitudeFor();
            return drawingHere ? y + drawingLift : y;
        }

        public static IEnumerable<CodeInstruction> PartAltitudeTranspiler(IEnumerable<CodeInstruction> instructions)
        {
            MethodInfo vanilla = AccessTools.Method(typeof(Altitudes), nameof(Altitudes.AltitudeFor), new[] { typeof(AltitudeLayer) });
            MethodInfo ours = AccessTools.Method(typeof(SouthDrawsFrontPatches), nameof(PartAltitudeFor));
            int replaced = 0;
            foreach (CodeInstruction ins in instructions)
            {
                if (vanilla != null && ins.Calls(vanilla))
                {
                    yield return new CodeInstruction(OpCodes.Call, ours) { labels = ins.labels, blocks = ins.blocks };
                    replaced++;
                    continue;
                }
                yield return ins;
            }
            partsRouted = replaced == 1;
            if (replaced != 1)
                Log.Error(LogTag + " expected one AltitudeFor call in CompBandNode.PostDraw, found " + replaced
                    + ". Its tuning bar draws at vanilla altitude.");
        }

        /// <summary>Settings changed: reprint every map's things so the switch shows at once (pawns follow by themselves).</summary>
        public static void Reprint()
        {
            if (Current.Game?.Maps == null) return;
            foreach (Map map in Current.Game.Maps)
                map?.mapDrawer?.WholeMapChanged(MapMeshFlagDefOf.Things);
        }
    }
}
