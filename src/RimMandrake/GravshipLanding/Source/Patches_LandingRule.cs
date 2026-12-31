// Where the landing rule meets the game. Every patch does nothing when "Crush what is in the way" is off.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.GravshipLanding
{
    // The one landing gate of the base game. This prefix answers for it, first, so no other mod's answer replaces the rule.
    [HarmonyPatch(typeof(Designator_MoveGravship), "IsValidCell")]
    [Shared.PatchFeature("Crush what is in the way", typeof(GravshipLandingSettings), "crushOnLanding")]
    public static class Patch_MoveGravship_IsValidCell
    {
        [HarmonyPrefix]
        [HarmonyPriority(Priority.First)]
        public static bool Prefix(IntVec3 cell, Map map, ref AcceptanceReport __result)
        {
            if (!RM_LandingJudge.Active) return true;
            CellVerdict v = RM_LandingJudge.Judge(cell, map);
            Patch_MoveGravship_ValidGravshipLocation.current?.Add(cell, v);
            if (v.refusal != null) __result = v.refusal;
            // Asked about one cell alone, deep water refuses; inside the question about the whole hull, the overhang decides.
            else if (v.ground == GroundVerdict.DeepWater && Patch_MoveGravship_ValidGravshipLocation.current == null)
                __result = "GravshipBlockedByTerrain".Translate(cell.GetTerrain(map));
            else __result = true;
            return false;
        }
    }

    [HarmonyPatch(typeof(Designator_MoveGravship), "ValidGravshipLocation")]
    [Shared.PatchFeature("Crush what is in the way", typeof(GravshipLandingSettings), "crushOnLanding")]
    public static class Patch_MoveGravship_ValidGravshipLocation
    {
        internal static LandingReport current;
        /// <summary>The last whole-hull answer, for the text at the mouse and the marks on the ghost.</summary>
        internal static LandingReport last;

        [HarmonyPrefix]
        [HarmonyPriority(Priority.First)]
        public static void Prefix() { current = RM_LandingJudge.Active ? new LandingReport() : null; last = null; }

        [HarmonyPostfix]
        public static void Postfix(Designator_MoveGravship __instance, List<IntVec3> validCells, List<IntVec3> invalidCells, ref AcceptanceReport __result)
        {
            LandingReport report = current;
            if (report == null) return;
            last = report;
            if (!__result.Accepted && report.reasons.Count == 0) return;      // the base game's own "must stand on land"
            // Asked without lists, the base game stops at the first refused cell, so the water count is not complete.
            if (!__result.Accepted && validCells == null && invalidCells == null) { __result = report.Reason; return; }
            if (!report.CloseWater() && validCells != null)
            {
                var wet = new HashSet<IntVec3>(report.waterCells);
                validCells.RemoveAll(wet.Contains);
                invalidCells?.AddRange(report.waterCells);
            }
            if (!report.Accepted)
            {
                string hint = validCells == null ? null : RM_LandingGuide.Hint(__instance.marker, UI.MouseCell());
                __result = hint == null ? report.Reason : report.Reason + "\n" + hint;
            }
        }

        [HarmonyFinalizer]
        public static void Finalizer() { current = null; }
    }

    // The ghost already shows refused cells in red. These two add what the landing takes from the player: outlined, and named at the mouse.
    [HarmonyPatch(typeof(Designator_MoveGravship), nameof(Designator_MoveGravship.SelectedUpdate))]
    public static class Patch_MoveGravship_SelectedUpdate
    {
        [HarmonyPostfix]
        public static void Postfix(Designator_MoveGravship __instance)
        {
            if (!RM_LandingJudge.Active) return;
            LossText.Outline(Patch_MoveGravship_ValidGravshipLocation.last);
            RM_LandingGuide.Step(__instance.marker, Find.CurrentMap);
            RM_LandingGuide.Draw(__instance.marker.GravshipRotation.AsInt);
        }
    }

    [HarmonyPatch(typeof(Designator_MoveGravship), nameof(Designator_MoveGravship.DrawMouseAttachments))]
    public static class Patch_MoveGravship_DrawMouseAttachments
    {
        [HarmonyPostfix]
        public static void Postfix()
        {
            LandingReport r = Patch_MoveGravship_ValidGravshipLocation.last;
            if (!RM_LandingJudge.Active || r == null || !r.Accepted || r.losses.Count == 0) return;
            GenUI.DrawMouseAttachment(null, LossText.For(r), 0f, default(Vector2), null, ColorLibrary.Yellow, true, new Color(0f, 0f, 0f, 0.5f));
        }
    }

    // The panel over the "Confirm landing" button: what will be destroyed that is the player's own, or why the ship cannot land here.
    [HarmonyPatch(typeof(WorldComponent_GravshipController), nameof(WorldComponent_GravshipController.WorldComponentOnGUI))]
    public static class Patch_GravshipController_OnGUI
    {
        private static readonly FieldInfo Marker = AccessTools.Field(typeof(WorldComponent_GravshipController), "landingMarker");
        internal static GravshipLandingMarker refusedAtConfirm;
        private static LandingReport shown;
        private static float shownAt;
        private static IntVec3 shownPlace;
        private static Rot4 shownRotation;

        internal static LandingReport ReportFor(GravshipLandingMarker m)
        {
            float now = Time.realtimeSinceStartup;
            if (shown == null || now - shownAt > 0.5f || now < shownAt || shownPlace != m.Position || shownRotation != m.GravshipRotation)
            {
                shown = RM_LandingJudge.Report(m.GravshipCells, m.Position, m.Map);
                shownAt = now; shownPlace = m.Position; shownRotation = m.GravshipRotation;
            }
            return shown;
        }

        /// <summary>The base game forgets the marker after its confirm button, also when the landing was refused there. This gives it back.</summary>
        internal static void GiveBack(WorldComponent_GravshipController controller)
        {
            if (refusedAtConfirm == null) return;
            if (refusedAtConfirm.Spawned) controller.Notify_LandingAreaConfirmationStarted(refusedAtConfirm);
            refusedAtConfirm = null;
        }

        [HarmonyPostfix]
        public static void Postfix(WorldComponent_GravshipController __instance)
        {
            GiveBack(__instance);
            if (!RM_LandingJudge.Active || !__instance.LandingAreaConfirmationInProgress || Find.ScreenshotModeHandler.Active || !WorldRendererUtility.DrawingMap) return;
            var m = Marker?.GetValue(__instance) as GravshipLandingMarker;
            if (m == null || !m.Spawned || m.Map != Find.CurrentMap || Find.DesignatorManager.SelectedDesignator is Designator_MoveGravship) return;
            LandingReport r = ReportFor(m);
            string text = !r.Accepted ? r.Reason : r.losses.Count > 0 ? LossText.For(r) : null;
            if (text == null) return;
            const float width = 640f;
            Text.Font = GameFont.Small;
            float h = Text.CalcHeight(text, width - 24f) + 20f;
            var rect = new Rect(UI.screenWidth / 2f - width / 2f, UI.screenHeight - 150f - 70f - h - 6f, width, h);
            Widgets.DrawWindowBackground(rect);
            GUI.color = r.Accepted ? ColorLibrary.Yellow : ColorLibrary.RedReadable;
            Widgets.Label(rect.ContractedBy(12f, 10f), text);
            GUI.color = Color.white;
        }
    }

    [HarmonyPatch(typeof(GravshipLandingMarker), "DrawAt")]
    public static class Patch_LandingMarker_DrawAt
    {
        [HarmonyPostfix]
        public static void Postfix(GravshipLandingMarker __instance)
        {
            if (!RM_LandingJudge.Active || !__instance.Spawned || __instance.gravship == null) return;
            RM_LandingGuide.Step(__instance, __instance.Map);      // made ready while the ship stands, so that it is there when the player takes the ship up
            if (Find.DesignatorManager.SelectedDesignator is Designator_MoveGravship) return;
            LandingReport r = Patch_GravshipController_OnGUI.ReportFor(__instance);
            if (r.refusedCells.Count > 0) GenDraw.DrawFieldEdges(r.refusedCells, ColorLibrary.Red);
            LossText.Outline(r);
        }
    }

    // The confirm. The map can change after the ship was placed, so the rule is asked once more.
    [HarmonyPatch(typeof(GravshipLandingMarker), nameof(GravshipLandingMarker.BeginLanding))]
    public static class Patch_LandingMarker_BeginLanding
    {
        [HarmonyPrefix]
        [HarmonyPriority(Priority.First)]
        public static bool Prefix(GravshipLandingMarker __instance)
        {
            if (!RM_LandingJudge.Active || !__instance.Spawned) return true;
            RM_LandingJudge.Forget();
            RM_LandingGuide.Forget();
            LandingReport r = RM_LandingJudge.Report(__instance.GravshipCells, __instance.Position, __instance.Map);
            if (r.Accepted) return true;
            Messages.Message(r.Reason, MessageTypeDefOf.RejectInput, false);
            Patch_GravshipController_OnGUI.refusedAtConfirm = __instance;
            return false;
        }
    }

    // Touchdown. The base game destroys what stands under each foundation cell, but it never had a wall, a roof or fog there.
    [HarmonyPatch(typeof(GravshipPlacementUtility), nameof(GravshipPlacementUtility.PlaceGravshipInMap))]
    [Shared.PatchFeature("Crush what is in the way", typeof(GravshipLandingSettings), "crushOnLanding")]
    public static class Patch_PlaceGravshipInMap
    {
        [HarmonyPrefix]
        [HarmonyPriority(Priority.First)]
        public static void Prefix(Gravship gravship, IntVec3 root, Map map)
        {
            if (RM_LandingJudge.Active) RM_Crusher.Crush(HullCells(gravship, root, map), map);
        }

        [HarmonyPostfix]
        public static void Postfix(Gravship gravship, IntVec3 root, Map map)
        {
            if (!RM_LandingJudge.Active) return;
            List<IntVec3> hull = HullCells(gravship, root, map);
            var set = new HashSet<IntVec3>(hull);
            // A crushed wall marked the roof it held. Over the hull that roof is the ship's own now, and must not fall on the crew.
            map.roofCollapseBuffer.CellsMarkedToCollapse.RemoveAll(set.Contains);
            foreach (IntVec3 c in hull) if (map.fogGrid.IsFogged(c)) map.fogGrid.Unfog(c);
            RM_LandingJudge.Forget();
        }

        private static List<IntVec3> HullCells(Gravship gravship, IntVec3 root, Map map)
        {
            return gravship.Foundations.Keys.Select(c => c + root).Where(c => c.InBounds(map)).ToList();
        }
    }

    // The base game clears every tree within two cells of the hull, a sixteen-cell giant too. A great trunk beside the hull stays: the
    // ship stands under its crown.
    [HarmonyPatch(typeof(WorldComponent_GravshipController), nameof(WorldComponent_GravshipController.DestroyTreesAroundSubstructure))]
    public static class Patch_DestroyTreesAroundSubstructure
    {
        [HarmonyPrefix]
        [HarmonyPriority(Priority.First)]
        public static bool Prefix(Map map, HashSet<IntVec3> substructure, int radius, HashSet<IntVec3> borderCells)
        {
            if (!RM_LandingJudge.Active || borderCells != null) return true;
            RM_Crusher.ClearPlantsAround(map, substructure, Mathf.Max(1, radius));
            return false;
        }
    }

    // Arrival on a new map. The base game cuts a clearing in the shape of the ship; the Utinni needs none. The ship is given a place that the
    // ground already has, and only a map with no such place opens a hollow (RM_Arrival). A spot from a site or a quest stays as it was set.
    [HarmonyPatch(typeof(GenStep_ReserveGravshipArea), nameof(GenStep_ReserveGravshipArea.Generate))]
    public static class Patch_ReserveGravshipArea
    {
        // First: Harmony skips a later prefix that takes the map when another mod's prefix has turned the original off.
        [HarmonyPrefix]
        [HarmonyPriority(Priority.First)]
        public static bool Prefix(Map map, GenStepParams parms)
        {
            MapGenerator.SetVar(RM_Arrival.FreeVar, false);
            if (!RM_LandingJudge.Active || parms.gravship == null || MapGenerator.PlayerStartSpotValid) return true;
            if (MapGenerator.TryGetVar<bool>("GravshipSpawnSet", out bool set) && set) return true;
            MapGenerator.SetVar(RM_Arrival.FreeVar, true);
            RM_Arrival.Reserve(map, parms.gravship);
            return false;
        }
    }

    // Plants, ruins and people came after the place was chosen. The ship goes to the nearest place that is good now.
    [HarmonyPatch(typeof(GenStep_GravshipMarker), nameof(GenStep_GravshipMarker.Generate))]
    public static class Patch_GravshipMarker_Settle
    {
        [HarmonyPrefix]
        [HarmonyPriority(Priority.First)]
        public static void Prefix(Map map, GenStepParams parms, out bool __state)
        {
            __state = false;
            if (!RM_LandingJudge.Active || parms.gravship == null || !MapGenerator.PlayerStartSpotValid) return;
            if (!MapGenerator.TryGetVar<bool>(RM_Arrival.FreeVar, out bool free) || !free) return;
            RM_Arrival.Settle(map, parms.gravship);
            if (MapGenerator.TryGetVar<bool>(RM_Arrival.NoClearingVar, out bool already) && already) return;
            MapGenerator.SetVar(RM_Arrival.NoClearingVar, __state = true);       // the base game's step then puts the marker down and clears nothing
        }

        [HarmonyFinalizer]
        public static void Finalizer(bool __state) { if (__state) MapGenerator.SetVar(RM_Arrival.NoClearingVar, false); }
    }

    // "Let it take off even if the thrusters are blocked. The grav engine just goes straight up" (the owner, 2026-09-05).
    [HarmonyPatch(typeof(CompGravshipThruster), nameof(CompGravshipThruster.IsBlocked))]
    [Shared.PatchFeature("Thrusters are never blocked", typeof(GravshipLandingSettings), "thrustersNeverBlocked")]
    public static class Patch_Thruster_IsBlocked
    {
        [HarmonyPostfix]
        public static void Postfix(ref bool __result, ref Thing blockedBy, ref bool blockedBySubstructure)
        {
            if (!GravshipLandingSettings.thrustersNeverBlocked) return;
            __result = false; blockedBy = null; blockedBySubstructure = false;
        }
    }

    [HarmonyPatch(typeof(CompGravshipThruster), nameof(CompGravshipThruster.IsOutdoors))]
    [Shared.PatchFeature("Thrusters are never blocked", typeof(GravshipLandingSettings), "thrustersNeverBlocked")]
    public static class Patch_Thruster_IsOutdoors
    {
        [HarmonyPostfix]
        public static void Postfix(ref bool __result) { if (GravshipLandingSettings.thrustersNeverBlocked) __result = true; }
    }

    /// <summary>Vanilla Gravship Expanded damages the ship for each thing it lands on and asks for a "crash landing". What our rule lets
    /// under the hull is crushed without harm, so those two questions of that mod answer "nothing there". Reached by name; absent-safe.</summary>
    internal static class GravshipExpandedBridge
    {
        public static void Apply(Harmony harmony)
        {
            Hook(harmony, "VanillaGravshipExpanded.GravshipMapGenUtility", "GetBlockingThingsInCell", nameof(NoBlockingThings));
            Hook(harmony, "VanillaGravshipExpanded.Designator_MoveGravship_IsValidCell_Patch", "HasIndestructibleBuilding", nameof(NoIndestructible));
        }

        private static void Hook(Harmony harmony, string type, string method, string postfix)
        {
            Type t = AccessTools.TypeByName(type);
            if (t == null) return;
            try { harmony.Patch(AccessTools.Method(t, method), postfix: new HarmonyMethod(typeof(GravshipExpandedBridge), postfix)); }
            catch (Exception e) { Log.Warning("[RimMandrake.GravshipLanding] Vanilla Gravship Expanded changed " + type + "." + method + "; its crash landings still apply: " + e.Message); }
        }

        public static void NoBlockingThings(ref IEnumerable<Thing> __result) { if (RM_LandingJudge.Active) __result = Enumerable.Empty<Thing>(); }
        public static void NoIndestructible(ref bool __result) { if (RM_LandingJudge.Active) __result = false; }
    }

    internal static class LossText
    {
        private const int Named = 6;

        public static string For(LandingReport r)
        {
            var groups = r.losses.Where(t => t != null && !t.Destroyed).GroupBy(t => t.def.label).Select(g => new { g.Key, n = g.Sum(t => t.stackCount), quest = g.Any(t => t.questTags != null && t.questTags.Count > 0) })
                .OrderByDescending(g => g.quest).ThenByDescending(g => g.n).ToList();
            var names = groups.Take(Named).Select(g => g.n + " " + g.Key + (g.quest ? " " + "RM_GravshipLanding_QuestMark".Translate() : "")).ToList();
            if (groups.Count > Named) names.Add("RM_GravshipLanding_AndMore".Translate(groups.Count - Named));
            return "RM_GravshipLanding_WillDestroy".Translate(string.Join(", ", names.ToArray()));
        }

        public static void Outline(LandingReport r)
        {
            if (r == null || r.losses.Count == 0) return;
            var cells = new HashSet<IntVec3>();
            foreach (Thing t in r.losses) if (t != null && t.Spawned) foreach (IntVec3 c in t.OccupiedRect()) cells.Add(c);
            if (cells.Count > 0) GenDraw.DrawFieldEdges(cells.ToList(), ColorLibrary.Yellow);
        }
    }
}
