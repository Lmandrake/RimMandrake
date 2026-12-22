// The wind readout and the dev-mode wind dial (the owner, 2026-12-20: "it should be on the right as importantly as any
// weather condition or temperature. And add those debug abilities to 'dial in' whatever wind we need").
// Readout: one line in the bottom-right global controls, under the temperature and above the game conditions:
// "Wind: strong, from NW" with an arrow that points where the wind blows. It reads the one weather wind every Ignition
// reader shares (RM_IgnitionMapComponent.WeatherWind). Off with "Wind enhancements and readers" or the readout switch.
// The line is drawn by widening the game-condition block by one row while GlobalControls draws: no transpiler, and a
// game update that renames either method leaves the vanilla readout untouched.
// Dial: Debug actions > Ignition > "Wind: dial in..." (direction, then strength; held until "Wind: clear dial"; saved).
using System;
using System.Collections.Generic;
using HarmonyLib;
using LudeonTK;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    /// <summary>The words of the readout (pure; no game reads).</summary>
    public static class RM_WindReadout
    {
        public const float RowHeight = 26f;
        private static readonly string[] Points = { "E", "NE", "N", "NW", "W", "SW", "S", "SE" };
        private static readonly string[] PointsLong =
            { "east", "northeast", "north", "northwest", "west", "southwest", "south", "southeast" };

        /// <summary>Strength word on Ignition's unit (RM_WindLevels: ordinary 3, grass fire runs from about 4, gust 7, gale 18).</summary>
        public static string Word(double strength, bool calm)
        {
            if (calm || strength <= 0.0) return "calm";
            if (strength < 2.0) return "light";
            if (strength < 4.0) return "moderate";
            if (strength < 7.0) return "strong";
            if (strength < 12.0) return "very strong";
            return "gale";
        }

        private static int PointIndex(double mathDegrees) =>
            (int)Math.Floor((WindSample.WrapDegrees(mathDegrees) + 22.5) / 45.0) % 8;

        /// <summary>The compass point the wind comes FROM; towardBearing is where it blows (degrees anticlockwise from east).</summary>
        public static string FromPoint(double towardBearing) => Points[PointIndex(towardBearing + 180.0)];
        public static string FromPointLong(double towardBearing) => PointsLong[PointIndex(towardBearing + 180.0)];
        public static string TowardPointLong(double towardBearing) => PointsLong[PointIndex(towardBearing)];

        public static string Line(double strength, double towardBearing, bool calm)
        {
            string word = Word(strength, calm);
            return word == "calm" ? "Wind: calm" : "Wind: " + word + ", from " + FromPoint(towardBearing);
        }

        public static string Tip(double strength, double towardBearing, bool calm, bool dialled)
        {
            string s = Word(strength, calm) == "calm"
                ? "The air is still. Fire spreads evenly; smoke and embers rise and hang."
                : "The wind blows from the " + FromPointLong(towardBearing) + " toward the " + TowardPointLong(towardBearing)
                  + " (strength " + strength.ToString("0.0") + "). Fire, embers and smoke travel downwind; the arrow points that way."
                  + "\n\nFrom 'strong' up a grass fire runs before the wind faster than a crew can beat it out.";
            if (dialled) s += "\n\nDialled in dev mode (Debug actions > Ignition > Wind: clear dial).";
            return s;
        }
    }

    /// <summary>A plain white arrow pointing east, drawn once in code (no art file to lose).</summary>
    [StaticConstructorOnStartup]
    public static class RM_WindArrowTex
    {
        public static readonly Texture2D East = Make();

        private static Texture2D Make()
        {
            const int N = 32;
            var tex = new Texture2D(N, N, TextureFormat.RGBA32, false) { name = "RM_WindArrowEast", filterMode = FilterMode.Bilinear };
            var px = new Color32[N * N];
            for (int y = 0; y < N; y++)
                for (int x = 0; x < N; x++)
                {
                    float dy = Mathf.Abs(y - 15.5f);
                    bool shaft = x >= 2 && x <= 19 && dy <= 2.2f;
                    bool head = x >= 15 && x <= 30 && dy <= (30 - x) * 0.72f;
                    px[y * N + x] = shaft || head ? new Color32(255, 255, 255, 255) : new Color32(255, 255, 255, 0);
                }
            tex.SetPixels32(px);
            tex.Apply(false, true);
            return tex;
        }
    }

    public static class RM_WindReadoutGUI
    {
        /// <summary>True only while GlobalControls.GlobalControlsOnGUI runs and the wind row is still to be drawn.</summary>
        internal static bool inGlobalControls;
        internal static bool rowPending;

        internal static RM_IgnitionMapComponent CompToShow(GameConditionManager mgr)
        {
            if (!inGlobalControls || mgr == null || mgr.ownerMap == null) return null;
            if (!RM_IgnitionSettings.windEnabled || !RM_IgnitionSettings.windReadoutEnabled) return null;
            Map map = Find.CurrentMap;
            if (map == null || mgr.ownerMap != map || map.IsPocketMap) return null;
            return RM_IgnitionMapComponent.OfFast(map);
        }

        internal static void DrawRow(RM_IgnitionMapComponent comp, float top)
        {
            WindSample w = comp.WeatherWind;
            bool calm = w.IsCalm || comp.windCalm;
            float right = UI.screenWidth;
            Rect row = new Rect(right - 230f, top, 230f, RM_WindReadout.RowHeight);
            Rect arrow = new Rect(right - 6f - 16f, top + 5f, 16f, 16f);
            Rect label = new Rect(row.x, row.y, row.width - (calm ? 6f : 26f), row.height);
            Text.Font = GameFont.Small;
            Text.Anchor = TextAnchor.MiddleRight;
            Widgets.DrawHighlightIfMouseover(row);
            string line = RM_WindReadout.Line(w.Strength, w.BearingDegrees, calm);
            if (comp.WindDialled) line += " (dial)";
            Widgets.Label(label, line);
            Text.Anchor = TextAnchor.UpperLeft;
            // the arrow texture points east; GUI angles turn clockwise, bearings anticlockwise
            if (!calm) Widgets.DrawTextureRotated(arrow, RM_WindArrowTex.East, -(float)w.BearingDegrees);
            if (Mouse.IsOver(row))
                TooltipHandler.TipRegion(row, new TipSignal(RM_WindReadout.Tip(w.Strength, w.BearingDegrees, calm, comp.WindDialled), 0x52D1A7));
        }
    }

    [HarmonyPatch(typeof(GlobalControls), nameof(GlobalControls.GlobalControlsOnGUI))]
    public static class Patch_GlobalControls_WindRow
    {
        public static void Prefix()
        {
            RM_WindReadoutGUI.inGlobalControls = true;
            RM_WindReadoutGUI.rowPending = true;
        }

        public static void Finalizer()
        {
            RM_WindReadoutGUI.inGlobalControls = false;
            RM_WindReadoutGUI.rowPending = false;
        }
    }

    /// <summary>The condition block is one row taller while the global controls measure it...</summary>
    [HarmonyPatch(typeof(GameConditionManager), nameof(GameConditionManager.TotalHeightAt))]
    public static class Patch_GameConditionManager_WindRowHeight
    {
        public static void Postfix(GameConditionManager __instance, ref float __result)
        {
            try { if (RM_WindReadoutGUI.CompToShow(__instance) != null) __result += RM_WindReadout.RowHeight; }
            catch (Exception) { }
        }
    }

    /// <summary>...and the wind row is drawn in its last row; the conditions keep the rows above it, as vanilla draws them.</summary>
    [HarmonyPatch(typeof(GameConditionManager), nameof(GameConditionManager.DoConditionsUI))]
    public static class Patch_GameConditionManager_WindRowDraw
    {
        public static void Prefix(GameConditionManager __instance, ref Rect rect)
        {
            try
            {
                if (!RM_WindReadoutGUI.rowPending) return;
                RM_IgnitionMapComponent comp = RM_WindReadoutGUI.CompToShow(__instance);
                if (comp == null) return;
                RM_WindReadoutGUI.rowPending = false;
                // the last row of the block: right under the temperature, the conditions stacked above it
                RM_WindReadoutGUI.DrawRow(comp, rect.yMax - RM_WindReadout.RowHeight);
                rect.yMax -= RM_WindReadout.RowHeight;
            }
            catch (Exception) { Text.Anchor = TextAnchor.UpperLeft; }   // a readout row never breaks the GUI
        }
    }

    public static class RM_WindDebugActions
    {
        private static readonly string[] FromNames = { "N", "NE", "E", "SE", "S", "SW", "W", "NW" };
        private static readonly (string, double)[] Strengths =
        {
            ("calm (0)", 0.0), ("light (1.5)", 1.5), ("moderate (3)", 3.0), ("strong (5.5)", 5.5),
            ("very strong (9)", 9.0), ("gale (18)", 18.0),
        };

        private static RM_IgnitionMapComponent Comp()
        {
            Map map = Find.CurrentMap;
            RM_IgnitionMapComponent comp = map == null ? null : RM_IgnitionMapComponent.OfFast(map);
            if (comp == null) Messages.Message("Ignition: no map to dial the wind on.", MessageTypeDefOf.RejectInput, false);
            else if (!RM_IgnitionSettings.windEnabled)
            {
                Messages.Message("Ignition: 'Wind enhancements and readers' is off in the mod settings; the dial does nothing.", MessageTypeDefOf.RejectInput, false);
                return null;
            }
            return comp;
        }

        private static void Apply(double strength, double fromCompass)
        {
            RM_IgnitionMapComponent comp = Comp();
            if (comp == null) return;
            comp.DialWind(strength, fromCompass);
            Messages.Message("Ignition wind dialled: " + RM_WindReadout.Line(strength, 270.0 - fromCompass, strength <= 0.0)
                             + " (strength " + strength.ToString("0.0") + ", from " + fromCompass.ToString("0") + " deg). Held until cleared.",
                MessageTypeDefOf.NeutralEvent, false);
        }

        private static void PickStrength(double fromCompass)
        {
            var options = new List<DebugMenuOption>();
            foreach ((string label, double strength) in Strengths)
            {
                double s = strength;
                options.Add(new DebugMenuOption(label, DebugMenuOptionMode.Action, () => Apply(s, fromCompass)));
            }
            options.Add(new DebugMenuOption("any strength...", DebugMenuOptionMode.Action, () =>
                Find.WindowStack.Add(new Dialog_Slider(v => "Wind strength " + v + " (3 ordinary, 7 gust, 18 gale)", 0, 30,
                    v => Apply(v, fromCompass), 6))));
            Find.WindowStack.Add(new Dialog_DebugOptionListLister(options));
        }

        [DebugAction("Ignition", "Wind: dial in...", actionType = DebugActionType.Action, allowedGameStates = AllowedGameStates.PlayingOnMap)]
        public static void DialIn()
        {
            if (Comp() == null) return;
            var options = new List<DebugMenuOption>();
            for (int i = 0; i < FromNames.Length; i++)
            {
                double from = i * 45.0;
                options.Add(new DebugMenuOption("from " + FromNames[i], DebugMenuOptionMode.Action, () => PickStrength(from)));
            }
            options.Add(new DebugMenuOption("from any angle...", DebugMenuOptionMode.Action, () =>
                Find.WindowStack.Add(new Dialog_Slider(v => "Wind from " + v + " deg (0 north, 90 east, 180 south, 270 west)", 0, 359,
                    v => PickStrength(v), 270))));
            Find.WindowStack.Add(new Dialog_DebugOptionListLister(options));
        }

        [DebugAction("Ignition", "Wind: clear dial", actionType = DebugActionType.Action, allowedGameStates = AllowedGameStates.PlayingOnMap)]
        public static void ClearDial()
        {
            RM_IgnitionMapComponent comp = Comp();
            if (comp == null) return;
            comp.ClearWindDial();
            Messages.Message("Ignition wind dial cleared: the weather's own wind is back.", MessageTypeDefOf.NeutralEvent, false);
        }

        // ---- the same three, callable without the menu (tests, the bridge's static_call)
        /// <summary>"strength fromCompassDegrees", e.g. "9 270" (a strong wind from the west).</summary>
        public static string DialNow(string strengthAndFrom)
        {
            RM_IgnitionMapComponent comp = Comp();
            if (comp == null) return "no map or wind off";
            string[] p = (strengthAndFrom ?? "").Split(new[] { ' ', ',' }, StringSplitOptions.RemoveEmptyEntries);
            if (p.Length != 2) return "want: strength fromCompassDegrees";
            comp.DialWind(double.Parse(p[0], System.Globalization.CultureInfo.InvariantCulture),
                          double.Parse(p[1], System.Globalization.CultureInfo.InvariantCulture));
            return WindNow();
        }

        public static string ClearNow()
        {
            RM_IgnitionMapComponent comp = Comp();
            if (comp == null) return "no map or wind off";
            comp.ClearWindDial();
            return WindNow();
        }

        public static string WindNow()
        {
            RM_IgnitionMapComponent comp = Comp();
            if (comp == null) return "no map or wind off";
            WindSample w = comp.WeatherWind;
            return RM_WindReadout.Line(w.Strength, w.BearingDegrees, w.IsCalm || comp.windCalm) + " | strength " + w.Strength.ToString("0.00")
                   + " toward " + w.BearingDegrees.ToString("0") + " dialled=" + comp.WindDialled + " forced=" + comp.WindForcedNow
                   + " vanilla=" + comp.map.windManager.WindSpeed.ToString("0.00") + " weather=" + comp.map.weatherManager.curWeather?.defName;
        }

        /// <summary>How often this map's own (vanilla noise) wind is strong enough to move fire, over the next days, hour by
        /// hour, in clear weather (a weather's own wind factor comes on top). Strength = vanilla speed x 4 x the scale setting.</summary>
        public static string WindForecast(string daysText)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            int days = Math.Max(1, int.Parse(daysText));
            var baseAt = AccessTools.Method(typeof(WindManager), "BaseWindSpeedAt");
            if (baseAt == null) return "WindManager.BaseWindSpeedAt not found";
            double scale = RM_WindLevels.VanillaFactor * Math.Max(0.0, RM_IgnitionSettings.windStrengthScale);
            // The kernel shapes wandering weather by a gust wave and a lull wave (RM_WindKernel.SampleAt: envelope =
            // (0.75 + 0.70 gust^2) x lull^1.5, both waves 0..1); their phases run free, so each hour is weighed over them.
            const int K = 12;
            double[] env = new double[K * K];
            for (int g = 0; g < K; g++)
                for (int l = 0; l < K; l++)
                {
                    double gw = 0.5 + 0.5 * Math.Sin(2.0 * Math.PI * (g + 0.5) / K), lw = 0.5 + 0.5 * Math.Cos(2.0 * Math.PI * (l + 0.5) / K);
                    env[g * K + l] = (0.75 + 0.70 * gw * gw) * Math.Pow(lw, 1.5);
                }
            int n = days * 24, hoursWithStrong = 0, gap = 0, longestGap = 0;
            double sum = 0.0, max = 0.0, f2 = 0.0, f4 = 0.0, f7 = 0.0, f12 = 0.0;
            object[] arg = new object[1];
            for (int h = 0; h < n; h++)
            {
                arg[0] = Find.TickManager.TicksAbs + h * 2500;
                double input = (float)baseAt.Invoke(map.windManager, arg) * scale;
                double peak = input * 1.45;
                if (peak > max) max = peak;
                for (int k = 0; k < env.Length; k++)
                {
                    double s = input * env[k];
                    sum += s;
                    if (s >= 2.0) f2++;
                    if (s >= 4.0) f4++;
                    if (s >= 7.0) f7++;
                    if (s >= 12.0) f12++;
                }
                // an hour "can gust strong" when its gust peak reaches 4 (gusts come every few minutes of game time)
                if (peak >= 4.0) { hoursWithStrong++; gap = 0; }
                else { gap++; if (gap > longestGap) longestGap = gap; }
            }
            double all = (double)n * env.Length;
            return "next " + days + " days, clear-weather wind on this map as Ignition reads it: mean strength " + (sum / all).ToString("0.00")
                   + ", gust peak " + max.ToString("0.0") + " | share of time: moderate or more (>=2) " + (100.0 * f2 / all).ToString("0.0")
                   + "%, strong or more (>=4, grass fire runs) " + (100.0 * f4 / all).ToString("0.0") + "%, very strong (>=7) "
                   + (100.0 * f7 / all).ToString("0.0") + "%, gale (>=12) " + (100.0 * f12 / all).ToString("0.0")
                   + "% | hours whose gusts reach strong: " + (100.0 * hoursWithStrong / n).ToString("0") + "%, longest wait between them "
                   + (longestGap / 24.0).ToString("0.0") + " days";
        }

        [DebugAction("Ignition", "Wind: log 60-day forecast", actionType = DebugActionType.Action, allowedGameStates = AllowedGameStates.PlayingOnMap)]
        public static void LogForecast() => Log.Message("[Ignition] " + WindForecast("60"));

        [DebugAction("Ignition", "Wind: log wind now", actionType = DebugActionType.Action, allowedGameStates = AllowedGameStates.PlayingOnMap)]
        public static void LogWind()
        {
            RM_IgnitionMapComponent comp = Comp();
            if (comp == null) return;
            WindSample w = comp.WeatherWind;
            Log.Message("[Ignition] wind: " + RM_WindReadout.Line(w.Strength, w.BearingDegrees, w.IsCalm) + " strength " + w.Strength.ToString("0.00")
                        + " toward " + w.BearingDegrees.ToString("0") + " deg (anticlockwise from east) dialled=" + comp.WindDialled
                        + " forced=" + comp.WindForcedNow + " vanillaWindSpeed=" + comp.map.windManager.WindSpeed.ToString("0.00"));
        }
    }
}
