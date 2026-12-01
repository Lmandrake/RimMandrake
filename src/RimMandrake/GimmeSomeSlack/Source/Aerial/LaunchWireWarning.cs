// GSS 0.3.0, bars launch_names_wires_that_snap, launch_warning_forgets_unlinked_wire, launch_warning_switch_off
// (T_LAUNCH_WARNING_OFFLINE, scene sc_launch_warns_snapping_wires). The Odyssey launch confirmation names each anchor left
// on the ground whose overhead wire to the ship will snap at take-off, with its map cell. The decision is AerialMath's
// (LaunchWarning -> PlanRemoval -> SnappedAtLaunch), the same one the take-off (CompAerialAnchor.PostDeSpawn) acts on.
using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    [HarmonyPatch(typeof(GravshipUtility), nameof(GravshipUtility.PreLaunchConfirmation))]
    [RimMandrake.Shared.PatchFeature("Warn before wires snap at launch", typeof(AerialSettings), "warnSnapAtLaunch")]
    internal static class Patch_GravshipUtility_PreLaunchConfirmation_NameSnappingWires
    {
        /// <summary>Vanilla returns without a dialog when Odyssey is off: count the message boxes first, so the postfix only
        /// writes into the box this call opened.</summary>
        private static void Prefix(out int __state) => __state = Boxes().Count;

        private static void Postfix(Building_GravEngine engine, int __state)
        {
            try
            {
                if (!AerialSettings.warnSnapAtLaunch || engine?.Map == null) return;
                List<Dialog_MessageBox> boxes = Boxes();
                if (boxes.Count <= __state) return;
                List<string> lines = Lines(engine);
                if (lines.Count == 0) return;
                boxes[boxes.Count - 1].text += "\n\n" + ("GravEngineWarning".Translate() + ": ").Colorize(ColorLibrary.RedReadable)
                    + "Overhead wires from the ship to these anchors on the ground will snap at take-off (unlink them first to keep the wire)"
                    + ":\n" + lines.ToLineList("  - ", capitalizeItems: true);
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[GimmeSomeSlack] launch wire warning failed; the launch dialog is unchanged: " + e, 0x51A7C0DE);
            }
        }

        private static List<Dialog_MessageBox> Boxes() => Find.WindowStack?.Windows.OfType<Dialog_MessageBox>().ToList() ?? new List<Dialog_MessageBox>();

        /// <summary>One line per ground anchor whose wire to the ship snaps: "label at (x, z)".</summary>
        internal static List<string> Lines(Building_GravEngine engine)
        {
            RM_MapComponent_Aerial comp = engine.Map.GetComponent<RM_MapComponent_Aerial>();
            if (comp == null) return new List<string>();
            var byId = new Dictionary<int, CompAerialAnchor>();
            foreach (CompAerialAnchor a in comp.Anchors) byId[a.thingIDNumber] = a;
            var anchors = byId.Values.Select(a => new LaunchAnchor
            {
                Id = a.thingIDNumber, X = a.Position.x, Z = a.Position.z, Aboard = Aboard(engine, a.parent), Spans = a.LaunchSpans(),
            }).ToList();
            List<LaunchSnap> snaps = AerialMath.LaunchWarning(anchors, AerialSettings.keepWiresOnGravship, AerialSettings.warnSnapAtLaunch);
            return snaps.Select(s => AerialMath.LaunchSnapLine(byId.TryGetValue(s.Ground, out CompAerialAnchor g) ? g.parent.LabelShort : "anchor", s.X, s.Z)).ToList();
        }

        /// <summary>What flies (Gravship.AddThing, decompiled 1.6): bringAlongOnGravship and on the engine's substructure (an
        /// attachment by its wall). Read here without building a Gravship, whose constructor changes the map.</summary>
        private static bool Aboard(Building_GravEngine engine, Thing t)
        {
            try { return t.def.bringAlongOnGravship && engine.OnValidSubstructure(t); }
            catch (NullReferenceException) { return false; }    // an attachment whose wall is gone: GetWallAttachedTo returns null
        }
    }
}
