// Range environment pins. Python owns the range and its null comparison.
// design/specs/2026-12-10-quiet-range/boundary.md
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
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
        // Fault guard: a killed driver cannot leave pins forever.
        private static readonly TimeSpan RangeLease = TimeSpan.FromMinutes(10);
        private static Game rangeGame;
        private static readonly Dictionary<MapTemperature,int> rangeTemperatures = new Dictionary<MapTemperature,int>();
        private static int rangeTemperatureExceptMapId = -1;
        private static bool rangeTimeOn, rangePatched;
        private static int rangeAbsolute;
        private static float rangeDegrees;
        private static DateTime rangeUntil;
        private static string rangeFault, rangeDriver;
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
                if (!RangeActive || !rangeTemperatures.TryGetValue(__instance,out int mapId)
                    || !JawaBenchRangeMapCore.Held(mapId,rangeTemperatureExceptMapId)) return true;
                __result = rangeDegrees;
                return false;
            }
            catch (Exception e) { rangeFault = e.ToString(); rangeTemperatures.Clear(); rangeTemperatureExceptMapId=-1; return true; }
        }

        [Tool("jawa/range_environment",
            Description = "Test range only. Pin absolute date/time (simulation ticks still run) and outdoor temperature on the current map. " +
            "action=arm|read|renew|release. Release in finally; pins expire after 10 minutes or a different Game. Re-arm after every load. " +
            "Declaring a time or temperature disturbance takes that pin off. Never use on a campaign.",
            ResultDescription = "success, timePinned, temperaturePinned, absoluteTick, outdoorTemperature, expiresUtc.")]
        public static async Task<object> RangeEnvironment(IRimBridgeContext ctx, CancellationToken cancellationToken,
            [ToolParameter(Description = "arm | read | renew | release", DefaultValue = "read")] string action = "read",
            [ToolParameter(Description = "arm: hold absolute date/time", DefaultValue = true)] bool time = true,
            [ToolParameter(Description = "arm: hold outdoor temperature", DefaultValue = true)] bool temperature = true,
            [ToolParameter(Description = "arm: outdoor temperature Celsius", DefaultValue = 21f)] float degrees = 21f,
            [ToolParameter(Description = "Driver that owns the lease for arm or renew.", DefaultValue = null)] string driver = null,
            [ToolParameter(Description = "Explicit loaded map uniqueIDs to protect; empty = current map only. A temperature disturbance releases only the current map. Absolute date remains one global game clock.", DefaultValue = null)] string mapIds = null)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                lock (RangeGate)
                {
                    if (action == "release")
                    {
                        rangeGame = null;
                        rangeDriver = null;
                        rangeTimeOn = false;
                        rangeTemperatures.Clear();rangeTemperatureExceptMapId=-1;
                    }
                    else if (action == "arm")
                    {
                        if (Current.Game == null || Find.CurrentMap == null) return Fail("No current map.");
                        if (JawaBenchCompanionSafety.PolicyNow().DenyCampaignFamilies) return Fail("Range pins refuse a campaign.");
                        if (float.IsNaN(degrees) || float.IsInfinity(degrees)) return Fail("degrees must be finite.");
                        List<Map> maps;
                        try
                        {
                            maps=string.IsNullOrWhiteSpace(mapIds) ? new List<Map>{Find.CurrentMap} : JawaBenchRangeMapCore.Resolve(
                                Find.Maps,mapIds.Split(new[]{',',';'},StringSplitOptions.RemoveEmptyEntries).Select(id=>id.Trim()),
                                map=>map.uniqueID.ToString(CultureInfo.InvariantCulture),map=>map.uniqueID.ToString(CultureInfo.InvariantCulture));
                            if(maps.Count==0)return Fail("Explicit range map scope is empty.");
                        }
                        catch(Exception error){return Fail("Explicit range map scope: "+error.Message);}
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
                        rangeDriver = driver;
                        rangeTemperatures.Clear();
                        foreach(var map in maps)rangeTemperatures.Add(map.mapTemperature,map.uniqueID);
                        rangeTemperatureExceptMapId=temperature ? -1 : Find.CurrentMap.uniqueID;
                        rangeDegrees = degrees;
                        rangeUntil = DateTime.UtcNow + RangeLease;
                        rangeTimeOn = time;
                    }
                    else if (action == "renew")
                    {
                        if (!RangeActive || rangeFault != null) return Fail("No live range pin lease to renew.");
                        if (string.IsNullOrEmpty(driver) || !string.Equals(driver, rangeDriver, StringComparison.Ordinal))
                            return Fail("Only the driver that armed the range pins can renew them.");
                        // Renewal only extends the deadline. Changing pin values needs an arm, which is locked during a run.
                        rangeUntil = DateTime.UtcNow + RangeLease;
                    }
                    else if (action != "read") return Fail("action must be arm, read, renew or release");
                    return new { success = rangeFault == null, fault = rangeFault, timePinned = RangeActive && rangeTimeOn,
                        temperaturePinned = RangeActive && Find.CurrentMap!=null && rangeTemperatures.ContainsKey(Find.CurrentMap.mapTemperature)
                            && JawaBenchRangeMapCore.Held(Find.CurrentMap.uniqueID,rangeTemperatureExceptMapId),
                        mapIds = rangeTemperatures.Values.ToArray(),
                        temperaturePinnedMapIds = RangeActive ? rangeTemperatures.Values.Where(id=>JawaBenchRangeMapCore.Held(id,rangeTemperatureExceptMapId)).ToArray() : Array.Empty<int>(),
                        timeScope = "global",
                        absoluteTick = rangeAbsolute,
                        outdoorTemperature = rangeDegrees, expiresUtc = rangeUntil.ToString("O") };
                }
            }, cancellationToken);
        }
    }
}
