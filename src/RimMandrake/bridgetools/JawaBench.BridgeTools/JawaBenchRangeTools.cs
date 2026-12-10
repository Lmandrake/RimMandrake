// Range environment pins. Python owns the range and its null comparison.
// design/specs/2026-12-10-quiet-range/boundary.md
using System;
using System.Threading;
using System.Threading.Tasks;
using HarmonyLib;
using RimBridgeServer.Sdk;
using Verse;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        private static readonly object RangeGate = new object();
        private static Game rangeGame;
        private static MapTemperature rangeTemperature;
        private static bool rangeTimeOn, rangeTemperatureOn, rangePatched;
        private static int rangeAbsolute;
        private static float rangeDegrees;
        private static DateTime rangeUntil;
        private static string rangeFault;
        private static bool RangeActive => ReferenceEquals(rangeGame, Current.Game) && DateTime.UtcNow < rangeUntil;

        private static bool RangeAbsolutePrefix(ref int __result)
        {
            try
            {
                if (!RangeActive || !rangeTimeOn) return true;
                __result = rangeAbsolute;
                return false;
            }
            catch (Exception e) { rangeFault = e.ToString(); rangeTimeOn = false; return true; }
        }

        private static bool RangeTemperaturePrefix(MapTemperature __instance, ref float __result)
        {
            try
            {
                if (!RangeActive || !rangeTemperatureOn || !ReferenceEquals(rangeTemperature, __instance)) return true;
                __result = rangeDegrees;
                return false;
            }
            catch (Exception e) { rangeFault = e.ToString(); rangeTemperatureOn = false; return true; }
        }

        [Tool("jawa/range_environment",
            Description = "Test range only. Pin absolute date/time (simulation ticks still run) and outdoor temperature on the current map. " +
            "action=arm|read|release. Release in finally; pins expire after 10 minutes or a different Game. Re-arm after every load. " +
            "Declaring a time or temperature disturbance takes that pin off. Never use on a campaign.",
            ResultDescription = "success, timePinned, temperaturePinned, absoluteTick, outdoorTemperature, expiresUtc.")]
        public static async Task<object> RangeEnvironment(IRimBridgeContext ctx, CancellationToken cancellationToken,
            [ToolParameter(Description = "arm | read | release", DefaultValue = "read")] string action = "read",
            [ToolParameter(Description = "arm: hold absolute date/time", DefaultValue = true)] bool time = true,
            [ToolParameter(Description = "arm: hold outdoor temperature", DefaultValue = true)] bool temperature = true,
            [ToolParameter(Description = "arm: outdoor temperature Celsius", DefaultValue = 21f)] float degrees = 21f)
        {
            return await ctx.MainThread.InvokeAsync<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                lock (RangeGate)
                {
                    if (action == "release")
                    {
                        rangeGame = null;
                        rangeTimeOn = rangeTemperatureOn = false;
                    }
                    else if (action == "arm")
                    {
                        if (Current.Game == null || Find.CurrentMap == null) return Fail("No current map.");
                        if (JawaBenchCompanionSafety.PolicyNow().DenyCampaignFamilies) return Fail("Range pins refuse a campaign.");
                        if (float.IsNaN(degrees) || float.IsInfinity(degrees)) return Fail("degrees must be finite.");
                        if (!rangePatched)
                        {
                            var harmony = new Harmony("JawaBench.quiet-range");
                            var clock = AccessTools.PropertyGetter(typeof(TickManager), "TicksAbs");
                            var ambient = AccessTools.PropertyGetter(typeof(MapTemperature), "OutdoorTemp");
                            if (clock == null || ambient == null) return Fail("Range pin getter not found in this engine.");
                            harmony.Patch(clock, prefix: new HarmonyMethod(typeof(JawaBenchTerrainTools), nameof(RangeAbsolutePrefix)));
                            harmony.Patch(ambient, prefix: new HarmonyMethod(typeof(JawaBenchTerrainTools), nameof(RangeTemperaturePrefix)));
                            rangePatched = true;
                        }
                        var absolute = Find.TickManager.TicksAbs;
                        rangeTimeOn = false;
                        rangeAbsolute = absolute;
                        rangeFault = null;
                        rangeGame = Current.Game;
                        rangeTemperature = Find.CurrentMap.mapTemperature;
                        rangeDegrees = degrees;
                        rangeUntil = DateTime.UtcNow.AddMinutes(10); // fault guard: a killed driver cannot leave pins forever
                        rangeTimeOn = time;
                        rangeTemperatureOn = temperature;
                    }
                    else if (action != "read") return Fail("action must be arm, read or release");
                    return new { success = rangeFault == null, fault = rangeFault, timePinned = RangeActive && rangeTimeOn,
                        temperaturePinned = RangeActive && rangeTemperatureOn, absoluteTick = rangeAbsolute,
                        outdoorTemperature = rangeDegrees, expiresUtc = rangeUntil.ToString("O") };
                }
            });
        }
    }
}
