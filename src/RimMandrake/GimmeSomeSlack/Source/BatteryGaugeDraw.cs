using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using RimMandrake.GimmeSomeSlack.Core;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.GimmeSomeSlack
{
    /// <summary>A battery look's charge-bar window, in the look's ThingStyleDef (Defs/Aerial/RM_ConduitStyles.xml): the window
    /// in the north picture and in the east picture, centre and size in cells from the draw centre (Core/BatteryGauge.cs).</summary>
    public class BatteryGaugeExtension : DefModExtension
    {
        public Vector2 northCentre, northSize, eastCentre, eastSize;

        internal GaugeRect North => new GaugeRect(northCentre.x, northCentre.y, northSize.x, northSize.y);
        internal GaugeRect East => new GaugeRect(eastCentre.x, eastCentre.y, eastSize.x, eastSize.y);
    }

    /// <summary>Building_Battery.DrawAt draws vanilla's 1.3 x 0.4 bar at the centre, upright on a north battery; over this
    /// mod's battery looks it covered most of the art (his sitting of 2026-12-14, 11:18 PM PST: "Battery pack shows battern
    /// indicator not lined up with graphic."). This hands the bar request to <see cref="Draw"/>, which lays it in the gauge
    /// window of the picture the battery draws now. A battery drawing any other picture (vanilla's, another mod's) keeps
    /// vanilla's bar: the window is found by the drawn picture's path, so the bar follows the art and nothing else.</summary>
    [RimMandrake.Shared.PatchFeature("Battery looks: the charge bar sits in the look's gauge window")]
    [HarmonyPatch(typeof(Building_Battery), "DrawAt")]
    public static class BatteryGaugeDraw
    {
        private static Dictionary<string, BatteryGaugeExtension> byPath;

        private static readonly MethodInfo Vanilla = AccessTools.Method(typeof(GenDraw), nameof(GenDraw.DrawFillableBar));
        private static readonly MethodInfo Ours = AccessTools.Method(typeof(BatteryGaugeDraw), nameof(Draw));

        private static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> code)
        {
            int n = 0;
            foreach (CodeInstruction ci in code)
            {
                if (ci.Calls(Vanilla))
                {
                    n++;
                    yield return new CodeInstruction(OpCodes.Ldarg_0).MoveLabelsFrom(ci);
                    yield return new CodeInstruction(OpCodes.Call, Ours);
                    continue;
                }
                yield return ci;
            }
            if (n != 1) throw new System.Exception("Building_Battery.DrawAt: expected one GenDraw.DrawFillableBar call, found " + n);
        }

        /// <summary>The window of the picture a battery draws now, or null (vanilla's bar).</summary>
        public static BatteryGaugeExtension WindowOf(Thing battery)
        {
            if (byPath == null)
            {
                byPath = new Dictionary<string, BatteryGaugeExtension>();
                foreach (ThingStyleDef s in DefDatabase<ThingStyleDef>.AllDefsListForReading)
                {
                    BatteryGaugeExtension x = s.GetModExtension<BatteryGaugeExtension>();
                    if (x != null && s.graphicData?.texPath != null) byPath[s.graphicData.texPath] = x;
                }
            }
            string path = battery?.Graphic?.path;
            return path != null && byPath.TryGetValue(path, out BatteryGaugeExtension e) ? e : null;
        }

        public static void Draw(GenDraw.FillableBarRequest r, Building_Battery battery)
        {
            // the mod's master switch off draws vanilla's bar (selftest_gss_settings_sweep.py: every feature patch has a switch)
            BatteryGaugeExtension x = GimmeSomeSlackSettings.enabled ? WindowOf(battery) : null;
            if (x != null)
            {
                GaugeBar b = BatteryGauge.BarFor(battery.Rotation.AsInt, x.North, x.East);
                r.center += new Vector3((float)b.Dx, 0f, (float)b.Dz);   // vanilla's centre is the draw location the art is drawn at
                r.size = new Vector2((float)b.Length, (float)b.Thickness);
                r.margin = (float)b.Margin;
                r.rotation = b.Vertical ? Rot4.East : Rot4.North;
                r.preRotationOffset = Vector2.zero;
            }
            GenDraw.DrawFillableBar(r);
        }

        /// <summary>State read (bridge static_call): the bar a battery draws now, "look-path rot vertical cx cz length thickness
        /// margin" in cells, or "vanilla" when its picture names no window.</summary>
        public static string Read(Thing battery)
        {
            BatteryGaugeExtension x = WindowOf(battery);
            if (x == null) return "vanilla " + battery?.Graphic?.path;
            GaugeBar b = BatteryGauge.BarFor(battery.Rotation.AsInt, x.North, x.East);
            return battery.Graphic.path + " rot=" + battery.Rotation.AsInt + " vertical=" + b.Vertical + " outer=" + b.Outer;
        }
    }
}
