// Units for JawaBenchFixedSunCore.cs and JawaBenchFixedSunPlaces.cs (selftest_fixed_sun.py builds and reads this).
// Each prints "U <name> ok|FAIL why"; the last line is "U-count n".
using System;
using System.Collections.Generic;
using System.Linq;
using C = JawaBench.BridgeTools.JawaBenchFixedSunCore;
using P = JawaBench.BridgeTools.JawaBenchFixedSunPlaces;
using Campaign = RimMandrake.CreatureBehaviors.RM_TidalSunGlowMath;

internal static class Program
{
    private static int _n;

    private static void U(string name, Func<string> test)
    {
        string why;
        try { why = test(); } catch (Exception e) { why = e.GetType().Name + ": " + e.Message; }
        _n++;
        Console.WriteLine("U " + name + (why == null ? " ok" : " FAIL " + why));
    }

    private static string At(string biome, string mode = "planet", bool planetMod = false, bool surface = true)
    {
        var p = C.PlaceOf(mode, planetMod, surface, biome, P.Table);
        return p == null ? "none" : C.Light(C.Height(p.Value.Lat, p.Value.Lon));
    }

    private static string Want(params (string got, string want, string what)[] rows)
    {
        var bad = rows.Where(r => r.got != r.want).Select(r => r.what + " reads " + r.got + ", want " + r.want).ToList();
        return bad.Count == 0 ? null : string.Join("; ", bad);
    }

    private static int Main()
    {
        U("a_day_side_biome_has_day_and_a_night_side_biome_has_night", () => Want(
            (At("RM_Miasma"), "day", "the Miasma"), (At("RM_Pyrelands"), "day", "the Pyrelands"), (At("RM_LongShade"), "day", "the Long Shade"),
            (At("RM_TheRot"), "night", "the Rot"), (At("RM_TheChill"), "night", "the Chill"), (At("RM_LanternDeeps"), "night", "the Lantern Deeps"),
            (At("RM_Cauldron"), "dusk", "the Cauldron"), (At("RM_TheSump"), "dusk", "the Sump")));
        U("the_planet_mod_keeps_the_sun", () => Want(
            (At("RM_Miasma", planetMod: true), "none", "the Miasma beside the planet mod"),
            (At("Desert", "all", planetMod: true), "none", "a vanilla map beside the planet mod")));
        U("a_map_of_another_biome_keeps_its_own_sun_unless_the_mode_is_all", () => Want(
            (At("TemperateForest"), "none", "a forest"), (At("TemperateForest", "all"), "day", "a forest in mode all"),
            (At(null, "all"), "day", "a tile with no biome in mode all")));
        U("off_and_space_have_the_games_own_sun", () => Want(
            (At("RM_Miasma", "off"), "none", "the Miasma in mode off"), (At("RM_Miasma", "all", surface: false), "none", "a tile in space")));
        U("the_light_is_the_campaigns_curve", () =>
        {
            for (double h = -90; h <= 90; h += 0.25)
                if (Math.Abs(C.Glow(h) - Campaign.GlowFromElevation(h, Campaign.DefaultTwilightBandDegrees)) > 1e-5)
                    return "at " + h + " degrees: " + C.Glow(h) + ", the campaign " + Campaign.GlowFromElevation(h, Campaign.DefaultTwilightBandDegrees);
            foreach (var kv in P.Table)
                if (Math.Abs(C.Glow(C.Height(kv.Value.Lat, kv.Value.Lon)) - Campaign.GlowAt(kv.Value.Lat, kv.Value.Lon, Campaign.DefaultTwilightBandDegrees)) > 1e-4)
                    return kv.Key + " differs from the campaign";
            return null;
        });
        U("the_long_shade_sun_throws_shadows_four_times_as_long", () =>
        {
            var p = P.Table["RM_LongShade"];
            double cot = 1 / Math.Tan(C.Height(p.Lat, p.Lon) * Math.PI / 180);
            return cot > 3.8 && cot < 4.2 ? null : "a shadow is " + cot.ToString("0.0") + " times the height";
        });
        U("a_shadow_direction_is_vanillas_at_noon_and_midnight", () =>
        {
            C.LightVector(0.5f, true, out float x, out float y);
            C.LightVector(0f, false, out float mx, out float my);
            C.LightVector(1f, false, out float ex, out float ey);
            return Math.Abs(x) < 1e-4 && Math.Abs(y + 1.5f) < 1e-4 && Math.Abs(mx) < 1e-4 && Math.Abs(my + 0.9f) < 1e-4 && Math.Abs(ex) < 1e-4
                ? null : "noon " + x + "," + y + " midnight " + mx + "," + my + " and " + ex;
        });
        U("a_turning_sun_reads_as_moving_and_a_fixed_one_does_not", () =>
            C.Moves(new List<float> { 0f, 0.4f, 1f, 0.4f }) && !C.Moves(new List<float> { 0.7f, 0.7f, 0.7f }) && !C.Moves(new List<float>())
                ? null : "wrong");
        Console.WriteLine("U-count " + _n);
        return 0;
    }
}
