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

    // The Harmony half (the math: SouthDrawsFrontKernel.cs; what draws where: Band.cs).
    //   * Printed: SectionLayer_ThingsGeneral.TakePrintFrom names the thing being printed. Each quad of a plant gets its place from
    //     PrintPlanePrefix; every other thing is moved into its row when its Print is done, whatever way it printed.
    //   * Real time: Thing.DynamicDrawPhase names the thing being drawn, and the last method of every Graphics.DrawMesh moves what
    //     it draws. A pawn's own offset (a random number in vanilla) is taken out; one in the air keeps a height by its row.
    //   * Map layers of other mods and pictures that no thing owns: Band.LayerFinalizePrefix, Band.Loose.
    //   * Under another mod's dark a pawn lies in the second band, with the southern things drawn again over it (OverPlaces.cs,
    //     SouthernPlantsOverAnimals.cs).
    // What is not in the order, and why: README.md.
    public static partial class SouthDrawsFrontPatches
    {
        public const string HarmonyId = "mandrake.rm.southdrawsfront";
        public const string LogTag = "[RimMandrake South Draws Front]";

        private static bool installed;
        private static bool pawnRouted, printRouted, realtimeRouted, picturesRouted, layersRouted, overRouted, fogRouted;
        // The Harmony id under which RimMandrake Patches carried this rule until 2026-12-22. An older RimMandrakePatches.dll still
        // installed beside this mod would lift every building twice.
        private const string FormerHarmonyId = "mandrake.rm.patches.southdrawsfront";

        // The plant SectionLayer_ThingsGeneral is printing (Band holds every other thing). ThreadStatic: a print on another thread
        // never reads this one's thing.
        [ThreadStatic] private static Thing printing;
        [ThreadStatic] private static bool printingPlant;
        [ThreadStatic] private static bool printingPatched;   // rock or a wall: it lays dark patches on its inner corners
        [ThreadStatic] private static bool printingKept;      // its pictures are kept for the copies over pawns (OverPlaces)
        [ThreadStatic] private static Band.Row printingRow;
        [ThreadStatic] private static int printingMapZ;
        [ThreadStatic] private static int printingLayer;

        public static string Status
        {
            get
            {
                string fog = " Large plants over unexplored rock: " + (!SouthDrawsFrontSettings.crownsOverFog ? "off." : !CrownsOverFog.Available
                    ? "needs RimWorld 1.7." : fogRouted ? "whole." : "NOT patched.");
                if (!SouthDrawsFrontSettings.southDrawsFront)
                    return "Off: vanilla draw order (first by layer: pawns over items over buildings and plants)." + fog;
                return "Everything drawn in real time " + (realtimeRouted && pawnRouted && picturesRouted ? "ordered" : "NOT patched")
                    + "; everything printed in the map mesh " + (printRouted ? "ordered" : "NOT patched")
                    + "; other mods' map layers " + (layersRouted ? "ordered" : "NOT patched")
                    + "; southern things over a pawn under a forest's dark " + (overRouted ? "drawn" : "NOT patched") + "." + fog;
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
                Log.Error(LogTag + " could not patch Pawn_DrawTracker.DrawPos: " + e.Message + ". Pawns of one row keep a random order.");
            }
            try
            {
                harmony.Patch(AccessTools.Method(typeof(SectionLayer_ThingsGeneral), "TakePrintFrom"),
                    prefix: new HarmonyMethod(typeof(SouthDrawsFrontPatches), nameof(SouthDrawsFrontPatches.TakePrintFromPrefix)),
                    postfix: new HarmonyMethod(typeof(SouthDrawsFrontPatches), nameof(SouthDrawsFrontPatches.TakePrintFromPostfix)));
                harmony.Patch(AccessTools.Method(typeof(Printer_Plane), nameof(Printer_Plane.PrintPlane)),
                    prefix: new HarmonyMethod(typeof(SouthDrawsFrontPatches), nameof(SouthDrawsFrontPatches.PrintPlanePrefix)));
                harmony.Patch(AccessTools.Method(typeof(MapDrawLayer), nameof(MapDrawLayer.GetSubMesh)),
                    postfix: new HarmonyMethod(typeof(Band), nameof(Band.GetSubMeshPostfix)));
                printRouted = true;
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch the thing printer: " + e.Message + ". Printed things keep vanilla order.");
            }
            try
            {
                MethodInfo last = LastDrawMesh(out bool queue);
                harmony.Patch(last, prefix: new HarmonyMethod(typeof(Band), queue ? nameof(Band.DrawMeshQueuePrefix) : nameof(Band.DrawMeshPrefix)));
                harmony.Patch(AccessTools.Method(typeof(Thing), nameof(Thing.DynamicDrawPhase)),
                    prefix: new HarmonyMethod(typeof(Band), nameof(Band.ThingDrawPrefix)),
                    finalizer: new HarmonyMethod(typeof(Band), nameof(Band.ThingDrawFinalizer)));
                harmony.Patch(AccessTools.Method(typeof(MapDrawer), nameof(MapDrawer.DrawMapMesh)),
                    prefix: new HarmonyMethod(typeof(Band), nameof(Band.MapMeshPrefix)),
                    finalizer: new HarmonyMethod(typeof(Band), nameof(Band.MapMeshFinalizer)));
                harmony.Patch(AccessTools.Method(typeof(MapDrawLayer), nameof(MapDrawLayer.DrawLayer)),
                    prefix: new HarmonyMethod(typeof(Band), nameof(Band.DrawLayerPrefix)));
                harmony.Patch(AccessTools.Method(typeof(GenDraw), nameof(GenDraw.DrawLineBetween),   // the one the others end in
                        new[] { typeof(Vector3), typeof(Vector3), typeof(Material), typeof(float) }),
                    prefix: new HarmonyMethod(typeof(Band), nameof(Band.LinePrefix)),
                    finalizer: new HarmonyMethod(typeof(Band), nameof(Band.LineFinalizer)));
                realtimeRouted = true;
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch Graphics.DrawMesh / Thing.DynamicDrawPhase: " + e.Message + ". What is drawn in real time keeps vanilla order.");
            }
            try
            {
                harmony.Patch(AccessTools.Method(typeof(PawnRenderTree), nameof(PawnRenderTree.ParallelPreDraw)),
                    postfix: new HarmonyMethod(typeof(PawnPictures), nameof(PawnPictures.ParallelPreDrawPostfix)));
                picturesRouted = true;
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch PawnRenderTree.ParallelPreDraw: " + e.Message + ". The pictures of one pawn may show stripes.");
            }
            try
            {
                harmony.Patch(AccessTools.Method(typeof(SectionLayer_Things), nameof(SectionLayer_Things.Regenerate)),
                    prefix: new HarmonyMethod(typeof(Band), nameof(Band.ThingsLayerPrefix)),
                    finalizer: new HarmonyMethod(typeof(Band), nameof(Band.ThingsLayerFinalizer)));
                harmony.Patch(AccessTools.Method(typeof(MapDrawLayer), "ClearSubMeshes"),
                    prefix: new HarmonyMethod(typeof(Band), nameof(Band.ClearSubMeshesPrefix)));
                harmony.Patch(AccessTools.Method(typeof(LayerSubMesh), nameof(LayerSubMesh.FinalizeMesh)),
                    prefix: new HarmonyMethod(typeof(Band), nameof(Band.LayerFinalizePrefix)));
                harmony.Patch(AccessTools.Method(typeof(DynamicDrawManager), nameof(DynamicDrawManager.DrawDynamicThings)),
                    postfix: new HarmonyMethod(typeof(OverPlaces), nameof(OverPlaces.FrameDone)));
                layersRouted = true;
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch the map layers: " + e.Message + ". Other mods' pictures on buildings keep vanilla order.");
            }
            try
            {
                harmony.Patch(AccessTools.Method(typeof(SectionLayer_Things), nameof(SectionLayer_Things.Regenerate)),
                    prefix: new HarmonyMethod(typeof(SouthernPlantsOverAnimals), nameof(SouthernPlantsOverAnimals.RegeneratePrefix)));
                harmony.Patch(AccessTools.Method(typeof(Pawn), nameof(Pawn.DynamicDrawPhaseAt)),
                    postfix: new HarmonyMethod(typeof(SouthernPlantsOverAnimals), nameof(SouthernPlantsOverAnimals.PawnDrawPostfix)));
                harmony.Patch(AccessTools.Method(typeof(DynamicDrawManager), nameof(DynamicDrawManager.DrawDynamicThings)),
                    postfix: new HarmonyMethod(typeof(SouthernPlantsOverAnimals), nameof(SouthernPlantsOverAnimals.Flush)));
                MethodInfo stands = AccessTools.Method(typeof(SouthernPlantsOverAnimals), "Stands");
                bool? patched = null;       // asked when the first map is up: every mod has made its patches then
                OverPlaces.SaysWhatIsPainted = () => patched ?? (patched = Harmony.GetPatchInfo(stands)?.Postfixes.Count > 0).Value;
                overRouted = true;
            }
            catch (Exception e)
            {
                Log.Error(LogTag + " could not patch the copies: " + e.Message + ". Under a forest's dark a pawn draws over what stands south of it.");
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

        /// <summary>The one method that every Graphics.DrawMesh with a game material ends in. RimWorld 1.7 has a private one of seven
        /// parameters, with the render queue; in 1.6 it is the public one of twelve.</summary>
        private static MethodInfo LastDrawMesh(out bool queue)
        {
            MethodInfo core = AccessTools.Method(typeof(Graphics), "DrawMeshCore");
            queue = core != null;
            if (core != null)
                return core;
            foreach (MethodInfo m in AccessTools.GetDeclaredMethods(typeof(Graphics)))
            {
                ParameterInfo[] p = m.GetParameters();
                if (m.Name == nameof(Graphics.DrawMesh) && p.Length == 12 && p[1].Name == "matrix" && p[1].ParameterType == typeof(Matrix4x4))
                    return m;
            }
            throw new MissingMethodException("UnityEngine.Graphics has no DrawMesh that all others end in");
        }

        public static void TakePrintFromPrefix(Thing t)
        {
            printing = null;
            if (t?.def == null)
                return;
            bool order = SouthDrawsFrontSettings.southDrawsFront, plant = t is Plant;
            printingPatched = t.def.graphicData != null && t.def.graphicData.linkType == LinkDrawerType.CornerFiller;
            if (!order && !(SouthDrawsFrontSettings.crownsOverFog && (printingPatched || plant)))
                return;
            Map map = t.Map;
            if (map == null)
                return;
            printingLayer = (int)t.def.altitudeLayer;
            if (plant)
            {
                if (!SouthDrawsFrontKernel.OrdersPlant(printingLayer, MatureCells(t.def)))
                    return;
            }
            else if (order && !Band.PrintBegins(t, map, out printingRow))
                return;
            printingPlant = plant;
            printingKept = order && !plant && !printingRow.over && OverPlaces.Any(map);
            printingMapZ = map.Size.z;
            printing = t;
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
            Band.PrintDone();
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
                    center.y = t.def.Altitude + SouthDrawsFrontKernel.CornerPatchLift(center.y - t.def.Altitude);
                else if (large)
                    SouthernPlantsOverAnimals.Record(t, center, size, mat, flipUv, uvs, colors, uvzPayload, center.y > t.def.Altitude, topVerticesAltitudeBias);
                return;
            }
            topVerticesAltitudeBias = 0f;   // flat: two tilted pictures of different sizes cross
            if (!printingPlant)
            {
                // Its height follows when the thing's Print is done (Band.PrintDone).
                if (printingKept && !PlantParts.IsSeeThrough(mat) && Band.Height(printingRow, center.y, out float y, out _))
                    SouthernPlantsOverAnimals.Record(t, new Vector3(center.x, y, center.z), size, mat, flipUv, uvs, colors, uvzPayload, false, 0f, printingRow.foot, rot);
                return;
            }
            // Each picture of a plant prints flat in its cell's row, in a slot of its own there, whatever its donor layer and size.
            float carried = center.y - t.def.Altitude;
            bool snow = carried > 0f && carried <= SnowLift;
            IntVec3 cell = t.Position;
            center.y = SouthDrawsFrontKernel.PlantAltitude(printingLayer, t.def.plant.maxMeshCount, cell.x, cell.z,
                center.x - cell.x, center.z - cell.z, snow, printingMapZ);
            if (large)
                SouthernPlantsOverAnimals.Record(t, center, size, mat, flipUv, uvs, colors, uvzPayload, snow);
            Band.Capture?.Quad(t, center, size);
        }

        private const float SnowLift = 0.01f;   // a plant's snow prints 0.000366 over it; more is another mod's

        /// <summary>Settings changed: make every map's layers again so the switch shows at once (pawns follow by themselves).</summary>
        public static void Reprint()
        {
            if (Current.Game?.Maps == null) return;
            foreach (Map map in Current.Game.Maps)
                if (map?.mapDrawer != null)
                {
                    OverPlaces.Reset(map);
                    map.mapDrawer.RegenerateEverythingNow();   // every layer: some of them hold pictures of this order
                }
        }
    }
}
