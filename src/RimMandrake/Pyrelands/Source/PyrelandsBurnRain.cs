using System;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.Pyrelands
{
    /// <summary>
    /// The Burn's own rain (bar burn_line_walks: "a natural grass fire that moves ... never most of the map"). On 0.3.0's
    /// Ignition pace a Burn crosses the open ground in about a day, and vanilla answers a large fire only through the weather
    /// decider: WeatherDeciderTick ends the current weather at a quarter of its duration and the next roll weights rain x15.
    /// On the Pyrelands that roll finds black rain about one time in three (never in the first 8 days after settling: it is
    /// VeryBad), and a black rain that does come is quartered too. Pyrelands 0.3.0 visit 1, 2026-12-10, ArchBig: burn_line_f1
    /// rolled cinderfall at the hand-back and the Burn burned 0.80 of the open ground by day 3; burn_line_c3 rolled black rain at
    /// once and still burned 0.19 -> 0.47 in a day.
    ///
    /// Two parts, both on a map whose biome's fire makes its own rain (RM_PyrelandsBiomeTraits.burnMakesRain, biome data), with
    /// "Mod enabled", the switch burnRainEnabled and the three skies on:
    ///  1. MapComponent_PyrelandsBurnRain counts the ticks a large fire (vanilla FireWatcher.LargeFireDangerPresent) burns under
    ///     a dry sky that no game condition forces (RM_FireEcoKernel.BurnDryTicks); at burnRainHours it starts black rain for the
    ///     rain's own duration (RM_FireEcoKernel.BurnDrawsRain).
    ///  2. Patch_RainOutlastsBurn: while rain falls on such a map, WeatherDeciderTick does not cut it to a quarter; it runs its
    ///     own duration (RM_FireEcoKernel.RainOutlastsBurn). A forced weather and a dry sky stay vanilla's.
    /// </summary>
    public class MapComponent_PyrelandsBurnRain : MapComponent
    {
        public const int BeatTicks = 250;

        private int dryTicks;
        private int lastDrawTick = -1;
        private int draws;

        private static WeatherDef blackRain;
        private static readonly AccessTools.FieldRef<WeatherDecider, int> DurationRef =
            AccessTools.FieldRefAccess<WeatherDecider, int>("curWeatherDuration");

        public MapComponent_PyrelandsBurnRain(Map map) : base(map) { }

        public override void ExposeData()
        {
            Scribe_Values.Look(ref dryTicks, "burnRainDryTicks", 0);
            Scribe_Values.Look(ref lastDrawTick, "burnRainLastDrawTick", -1);
            Scribe_Values.Look(ref draws, "burnRainDraws", 0);
        }

        internal static bool Enabled => RM_PyrelandsSettings.burnRainEnabled && RM_PyrelandsSettings.threeSkiesEnabled;

        internal static WeatherDef BlackRain
        {
            get
            {
                if (blackRain == null) blackRain = DefDatabase<WeatherDef>.GetNamedSilentFail(RM_FireEcoKernel.BlackRainDefName);
                return blackRain;
            }
        }

        public override void MapComponentTick()
        {
            if (Find.TickManager.TicksGame % BeatTicks != 0) return;
            try
            {
                bool trait = RM_PyrelandsBiomeTraits.BurnMakesRain(map.Biome);
                if (!trait && dryTicks == 0) return;
                bool large = map.fireWatcher.LargeFireDangerPresent;
                WeatherDef cur = map.weatherManager.curWeather;
                bool wet = cur != null && cur.rainRate > 0.1f;
                bool forced = large && !wet && map.weatherDecider.ForcedWeather != null;
                dryTicks = RM_FireEcoKernel.BurnDryTicks(PyrelandsMechanicsGate.On, Enabled, trait, large, wet, forced, dryTicks, BeatTicks);
                if (!RM_FireEcoKernel.BurnDrawsRain(dryTicks, RM_PyrelandsSettings.burnRainHours)) return;
                WeatherDef rain = BlackRain;
                if (rain == null) return;
                map.weatherManager.TransitionTo(rain);
                DurationRef(map.weatherDecider) = rain.durationRange.RandomInRange;
                dryTicks = 0;
                lastDrawTick = Find.TickManager.TicksGame;
                draws++;
            }
            catch (Exception e)
            {
                Log.WarningOnce("[RimMandrake.Pyrelands] the Burn's rain: " + e.Message, 0x46E31);
            }
        }

        /// <summary>Bridge probe (jawa/static_call): the count, the last draw and the conditions as this map reads them now.</summary>
        public static string Probe()
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            var c = map.GetComponent<MapComponent_PyrelandsBurnRain>();
            if (c == null) return "no component";
            WeatherDef cur = map.weatherManager.curWeather;
            return "dryTicks=" + c.dryTicks + ";lastDrawTick=" + c.lastDrawTick + ";draws=" + c.draws
                 + ";trait=" + RM_PyrelandsBiomeTraits.BurnMakesRain(map.Biome) + ";enabled=" + Enabled + ";gate=" + PyrelandsMechanicsGate.On
                 + ";hours=" + RM_PyrelandsSettings.burnRainHours + ";large=" + map.fireWatcher.LargeFireDangerPresent
                 + ";fireDanger=" + map.fireWatcher.FireDanger + ";weather=" + (cur?.defName ?? "null")
                 + ";age=" + map.weatherManager.curWeatherAge + ";duration=" + DurationRef(map.weatherDecider)
                 + ";forced=" + (map.weatherDecider.ForcedWeather?.defName ?? "none") + ";now=" + Find.TickManager.TicksGame;
        }
    }

    /// <summary>Part 2 of the Burn's rain (see MapComponent_PyrelandsBurnRain): rain on a burnMakesRain map runs its own duration
    /// while a large fire burns, instead of vanilla's quarter.</summary>
    [StaticConstructorOnStartup]
    public static class Patch_RainOutlastsBurn
    {
        static Patch_RainOutlastsBurn()
        {
            try
            {
                new Harmony("mandrake.rm.pyrelands.burnrain").Patch(AccessTools.Method(typeof(WeatherDecider), "WeatherDeciderTick"),
                    prefix: new HarmonyMethod(typeof(Patch_RainOutlastsBurn), nameof(Prefix)));
            }
            catch (Exception e)
            {
                Log.Error("[RimMandrake.Pyrelands] the Burn's rain: patch FAILED, a large fire cuts black rain to a quarter as vanilla - " + e.Message);
            }
        }

        public static bool Prefix(WeatherDecider __instance, Map ___map, int ___curWeatherDuration)
        {
            try
            {
                if (!PyrelandsMechanicsGate.On || ___map == null) return true;
                WeatherDef cur = ___map.weatherManager.curWeather;
                if (cur == null || !(cur.rainRate > 0.1f)) return true;
                if (!RM_PyrelandsBiomeTraits.BurnMakesRain(___map.Biome) || !___map.fireWatcher.LargeFireDangerPresent) return true;
                WeatherDef forced = __instance.ForcedWeather;
                bool forcedOther = forced != null && forced != cur;
                return !RM_FireEcoKernel.RainOutlastsBurn(true, MapComponent_PyrelandsBurnRain.Enabled, true, true, true, forcedOther,
                    ___map.weatherManager.curWeatherAge, ___curWeatherDuration);
            }
            catch (Exception e)
            {
                Log.WarningOnce("[RimMandrake.Pyrelands] the Burn's rain (decider): " + e.Message, 0x46E32);
                return true;
            }
        }
    }
}
