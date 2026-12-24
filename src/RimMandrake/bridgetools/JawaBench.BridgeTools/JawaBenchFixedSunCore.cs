// JawaBenchFixedSunCore.cs - Ash'karr's fixed sun, the rules without the game (compiled into FixedSunSelfTest too).
//
// Owner, 2026-12-24, of a test map where a sea rose "at night": "Rises in the dark? It's a tidally locked world!" The campaign
// list locks the sun with a planet mod; the small lists of tests and walks leave that mod out, so their maps had a day and a
// night that the game never has. The Verse half is JawaBenchFixedSun.cs.
//
// The light is a function of the sun's height alone, by the same curve as the campaign's (CreatureBehaviors'
// RM_TidalSunGlowMath, owner by card 2026-10-20 "Light follows the sun"; selftest_fixed_sun.py compares the two):
//   height > 0          0.6 + 0.4 * clamp01(sin(h) / sin 30)     day at every hour, full from 30 degrees
//   -12 < height <= 0   0.6 * smoothstep((h + 12) / 12)          dusk at every hour
//   height <= -12       0                                        night at every hour
using System;
using System.Collections.Generic;

namespace JawaBench.BridgeTools
{
    /// <summary>A tile of Ash'karr: its number on the painted planet, its latitude and longitude.</summary>
    internal struct FixedSunPlace
    {
        public readonly int Tile;
        public readonly float Lat, Lon;
        public FixedSunPlace(int tile, float lat, float lon) { Tile = tile; Lat = lat; Lon = lon; }
    }

    internal static class JawaBenchFixedSunCore
    {
        internal const float DayNight = 0.6f, FullDayHeight = 30f, DuskBand = 12f;
        /// <summary>planet: maps of Ash'karr's biomes. all: every other surface map too, at the yard. off: the game's own sun.</summary>
        internal static readonly string[] Modes = { "planet", "all", "off" };
        internal const string DefaultMode = "planet";

        /// <summary>The place whose light a map of this biome gets, or null: the game's own sun stays. planetMod: a planet mod
        /// is loaded and locks the sun itself, so nothing here acts. surface: the tile is on the planet's ground.</summary>
        internal static FixedSunPlace? PlaceOf(string mode, bool planetMod, bool surface, string biome, Dictionary<string, FixedSunPlace> table)
        {
            if (planetMod || !surface || mode == "off") return null;
            if (!string.IsNullOrEmpty(biome) && table.TryGetValue(biome, out FixedSunPlace p)) return p;
            return mode == "all" ? table[""] : (FixedSunPlace?)null;
        }

        /// <summary>Degrees from the point under the sun (latitude 0, longitude 0).</summary>
        internal static double Arc(double lat, double lon)
        {
            double c = Math.Cos(lat * Math.PI / 180.0) * Math.Cos(lon * Math.PI / 180.0);
            return Math.Acos(Math.Max(-1.0, Math.Min(1.0, c))) * 180.0 / Math.PI;
        }

        internal static double Height(double lat, double lon) { return 90.0 - Arc(lat, lon); }

        internal static float Glow(double height)
        {
            if (height > 0.0)
            {
                double f = Math.Sin(height * Math.PI / 180.0) / Math.Sin(FullDayHeight * Math.PI / 180.0);
                return (float)(DayNight + (1.0 - DayNight) * Math.Min(1.0, f));
            }
            if (height <= -DuskBand) return 0f;
            double t = (height + DuskBand) / DuskBand;
            return (float)(DayNight * t * t * (3.0 - 2.0 * t));
        }

        internal static string Light(double height) { return height > 0.0 ? "day" : height > -DuskBand ? "dusk" : "night"; }

        /// <summary>The hour that the light's direction stands at for ever: the planet mod's own formula (Alien Worlds -
        /// Tidally Locked, LightSourceInfoPatch), so a shadow falls on a test map as it does in the campaign.</summary>
        internal static float DayPercent(double lat, double lon)
        {
            double arc = Arc(lat, lon);
            return (float)Math.Max(0.0, Math.Min(1.0, 0.55 + (lon < 0.0 ? -arc : arc) / 180.0));
        }

        /// <summary>GenCelestial.GetLightSourceInfo's vector (RimWorld 1.7) at a fixed hour. day: the sun throws it, else the moon.</summary>
        internal static void LightVector(float dayPercent, bool day, out float x, out float y)
        {
            float t = day ? dayPercent
                : dayPercent > 0.5f ? (dayPercent - 0.5f) / 0.5f * 0.5f : 0.5f + dayPercent / 0.5f * 0.5f;
            x = -15f + 30f * t;
            y = (day ? -1.5f : -0.9f) - 2.5f * (x * x / 100f);
        }

        /// <summary>Do these readings of one map's light, taken over a day, move?</summary>
        internal static bool Moves(IList<float> glows)
        {
            float lo = float.MaxValue, hi = float.MinValue;
            foreach (float g in glows) { lo = Math.Min(lo, g); hi = Math.Max(hi, g); }
            return glows.Count > 0 && hi - lo > 0.001f;
        }
    }
}
