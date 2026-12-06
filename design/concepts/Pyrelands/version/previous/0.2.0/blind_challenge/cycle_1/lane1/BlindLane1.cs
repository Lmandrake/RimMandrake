// Blind lane 1, Pyrelands 0.2.0, cycle 1. Written from the bars alone (tree.json, sheet.md, plan.md, VERSION.json, bars.md,
// record.json inventory rows, scenes.json coverage rows by bar id), the shipped settings (RM_PyrelandsMod.cs, PyrelandsTuning.cs)
// and the defs; compiled against the shipped kernels (Source/Kernel/*.cs, Source/FurnaceWarmthMath.cs). One JSON row per line on
// stdout. Exit 0 = no FAIL row, 1 = a FAIL row. Settings defaults and slider ends reach the test as PY_* environment variables that
// run_lane1.py reads from RM_PyrelandsMod.cs by regex (never hand-copied).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using RimMandrake.Pyrelands;

public static class BlindLane1
{
    static readonly List<string> rows = new List<string>();
    static bool anyFail;
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    static string J(string s) => "\"" + (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", "\\n").Replace("\r", "") + "\"";

    static void Row(string id, string[] bars, string kind, string verdict, int cases, string detail)
    {
        if (verdict == "FAIL") anyFail = true;
        rows.Add("{\"id\":" + J(id) + ",\"bars\":[" + string.Join(",", bars.Select(J)) + "],\"kind\":" + J(kind) + ",\"verdict\":" + J(verdict)
            + ",\"cases\":" + cases + ",\"detail\":" + J(detail) + "}");
    }

    static readonly List<string> unread = new List<string>();
    static float F(string n, float fallback)
    {
        string v = Environment.GetEnvironmentVariable("PY_" + n);
        if (v == null) { unread.Add(n); return fallback; }
        return float.Parse(v.TrimEnd('f'), Inv);
    }

    static string Fs(float v) => v.ToString("0.####", Inv);

    // ───────────────────────────── ash_fertility_probe / ash_fertile_when_watered / fresh_burn_compounds_with_black_rain ─────
    const int Day = 60000;
    const float Cap = 2f; // MapComponent_PyrelandsAshField.FertilityCap (run_lane1 checks the literal)

    static void AshRows()
    {
        float dry = F("ashDryFertility", 0.7f), wet = F("ashWateredFertility", 1.4f), bonus = F("freshBurnBonus", 0.5f), days = F("freshBurnDays", 6f);
        float cap = F("FertilityCap", Cap);
        int dur = (int)(days * Day);
        // fixed: the four cells the bars name, at the shipped settings
        float dryOld = RM_FireEcoKernel.AshFertility(dry, wet, false, true, RM_FireEcoKernel.BurnBonus(-1, 10 * Day, bonus, dur), cap);
        float wetOld = RM_FireEcoKernel.AshFertility(dry, wet, true, true, RM_FireEcoKernel.BurnBonus(-1, 10 * Day, bonus, dur), cap);
        float dryFresh = RM_FireEcoKernel.AshFertility(dry, wet, false, true, RM_FireEcoKernel.BurnBonus(10 * Day, 10 * Day + 2500, bonus, dur), cap);
        float wetFresh = RM_FireEcoKernel.AshFertility(dry, wet, true, true, RM_FireEcoKernel.BurnBonus(10 * Day, 10 * Day + 2500, bonus, dur), cap);
        var bad = new List<string>();
        if (!(dryOld > 0f)) bad.Add("dry deep ash has no fertility (" + Fs(dryOld) + "): not sowable dry");
        if (!(wetOld > dryOld)) bad.Add("watered old ash " + Fs(wetOld) + " not above dry old ash " + Fs(dryOld));
        if (!(dryFresh > dryOld)) bad.Add("dry fresh scar " + Fs(dryFresh) + " not above dry old ash " + Fs(dryOld));
        if (!(wetFresh > dryFresh)) bad.Add("wet fresh scar " + Fs(wetFresh) + " not above dry fresh scar " + Fs(dryFresh));
        if (!(wetFresh > wetOld)) bad.Add("wet fresh scar " + Fs(wetFresh) + " not above wet old ash " + Fs(wetOld));
        if (Math.Abs(wetFresh - (wet + bonus * (1f - 2500f / dur))) > 1e-4) bad.Add("wet fresh is not watered + bonus (rain wipes or caps it): " + Fs(wetFresh));
        Row("L1_FIXED_ASH_FOUR_CELLS", new[] { "ash_fertility_probe", "ash_fertile_when_watered", "fresh_burn_compounds_with_black_rain" }, "fixed",
            bad.Count == 0 ? "PASS" : "FAIL", 6, bad.Count == 0
                ? string.Format(Inv, "shipped settings: dry old {0:0.###} < watered old {1:0.###} < wet fresh {2:0.###}; dry old < dry fresh {3:0.###} < wet fresh; wet fresh = watered + bonus (the rain adds, it does not wipe)", dryOld, wetOld, wetFresh, dryFresh)
                : string.Join("; ", bad));

        // fixed: the bonus clock
        bad.Clear();
        int b0 = 5 * Day;
        void Eq(string what, float got, float want) { if (Math.Abs(got - want) > 1e-5) bad.Add(what + " = " + Fs(got) + ", want " + Fs(want)); }
        Eq("bonus at age 0", RM_FireEcoKernel.BurnBonus(b0, b0, bonus, dur), bonus);
        Eq("bonus at half life", RM_FireEcoKernel.BurnBonus(b0, b0 + dur / 2, bonus, dur), bonus * 0.5f);
        Eq("bonus at the end", RM_FireEcoKernel.BurnBonus(b0, b0 + dur, bonus, dur), 0f);
        Eq("bonus after the end", RM_FireEcoKernel.BurnBonus(b0, b0 + dur + 1, bonus, dur), 0f);
        Eq("never burned", RM_FireEcoKernel.BurnBonus(-1, b0, bonus, dur), 0f);
        Eq("stamp from the future", RM_FireEcoKernel.BurnBonus(b0 + 10, b0, bonus, dur), 0f);
        Eq("days left at age 0", RM_FireEcoKernel.BonusDaysLeft(b0, b0, dur), days);
        Eq("days left at the end", RM_FireEcoKernel.BonusDaysLeft(b0, b0 + dur, dur), 0f);
        Eq("days left never burned", RM_FireEcoKernel.BonusDaysLeft(-1, b0, dur), 0f);
        bool withinWeek = days <= 7f;
        if (!withinWeek) bad.Add("shipped freshBurnDays " + Fs(days) + " > 7: the bonus outlives the week");
        Row("L1_FIXED_BURN_BONUS_CLOCK", new[] { "ash_fertility_probe", "fresh_burn_compounds_with_black_rain" }, "fixed", bad.Count == 0 ? "PASS" : "FAIL", 10,
            bad.Count == 0 ? "the bonus is full at the burn, half at half its " + Fs(days) + "-day clock, 0 at and after the end and for a never-burned or future stamp; days left agree; the clock ends within the week" : string.Join("; ", bad));

        // random: monotone in age, bounded, days left > 0 exactly while the bonus is > 0
        int seed = 20261128;
        var rnd = new Random(seed);
        string firstBad = null; int n = 0;
        for (int i = 0; i < 20000 && firstBad == null; i++)
        {
            float bb = (float)(rnd.NextDouble() * 1.5); int d = rnd.Next(1, 20 * Day); int burn = rnd.Next(-1, 100 * Day); int now = burn < 0 ? rnd.Next(0, 100 * Day) : burn + rnd.Next(-Day, 25 * Day);
            int later = now + rnd.Next(1, 5 * Day);
            float v1 = RM_FireEcoKernel.BurnBonus(burn, now, bb, d), v2 = RM_FireEcoKernel.BurnBonus(burn, later, bb, d);
            float left = RM_FireEcoKernel.BonusDaysLeft(burn, now, d);
            n++;
            if (v1 < 0f || v1 > bb + 1e-6f) firstBad = string.Format(Inv, "bonus {0} outside [0,{1}] at burn {2} now {3} dur {4}", v1, bb, burn, now, d);
            else if (now >= burn && v2 > v1 + 1e-6f) firstBad = string.Format(Inv, "bonus rose with age: {0} -> {1} (burn {2}, now {3} -> {4}, dur {5})", v1, v2, burn, now, later, d);
            else if (bb > 0f && (v1 > 0f) != (left > 0f)) firstBad = string.Format(Inv, "bonus {0} but days left {1} (burn {2} now {3} dur {4})", v1, left, burn, now, d);
        }
        Row("L1_RANDOM_BURN_BONUS_MONOTONE", new[] { "ash_fertility_probe", "fresh_burn_compounds_with_black_rain" }, "random", firstBad == null ? "PASS" : "FAIL", n,
            "seed " + seed + (firstBad == null ? ": the bonus stays in [0, bonus], never rises with age once the cell has burned (a stamp from the future reads 0), and shows days left exactly while it is above 0" : ": " + firstBad));

        // fixed: the probe reads a burned wet cell and a dry old cell differently, part by part; refuses when the field is off
        bad.Clear();
        int now0 = 20 * Day, burnT = now0 - Day;
        float bWet = RM_FireEcoKernel.BurnBonus(burnT, now0, bonus, dur);
        float expWet = RM_FireEcoKernel.AshFertility(dry, wet, true, true, bWet, cap);
        string pWet = RM_FireEcoKernel.ProbeLine(expWet, "RM_FE_Ash_Deep", true, true, dry, wet, bWet, burnT, now0, dur, true, false, now0 + Day, true, true, true, cap);
        string pDry = RM_FireEcoKernel.ProbeLine(dry, "RM_FE_Ash_Deep", true, false, dry, wet, 0f, -1, now0, dur, false, false, -1, true, true, true, cap);
        var w = Parse(pWet); var dd = Parse(pDry);
        foreach (string k in new[] { "fertility", "base", "lift", "bonus", "bonusAgeDays", "bonusDaysLeft", "rainOnCell", "watered", "expected", "consistent" })
            if (!w.ContainsKey(k) || !dd.ContainsKey(k)) bad.Add("part " + k + " missing");
        if (bad.Count == 0)
        {
            foreach (string k in new[] { "lift", "bonus", "bonusAgeDays", "rainOnCell", "watered", "fertility" })
                if (w[k] == dd[k]) bad.Add("part " + k + " reads the same (" + w[k] + ") on the wet fresh and the dry old cell");
            if (w["consistent"] != "True" || dd["consistent"] != "True") bad.Add("consistent wet " + w["consistent"] + " dry " + dd["consistent"]);
            if (w.ContainsKey("refused") || dd.ContainsKey("refused")) bad.Add("refused with the field on");
            float lift = float.Parse(w["lift"], Inv); if (Math.Abs(lift - (wet - dry)) > 0.002f) bad.Add("lift " + w["lift"] + ", want " + Fs(wet - dry));
            if (Math.Abs(float.Parse(w["bonusAgeDays"], Inv) - 1f) > 0.006f) bad.Add("bonus age " + w["bonusAgeDays"] + " for a cell burned a day ago");
        }
        // a probe whose grid hands back the base on the wet fresh cell must say so
        var lie = Parse(RM_FireEcoKernel.ProbeLine(dry, "RM_FE_Ash_Deep", true, true, dry, wet, bWet, burnT, now0, dur, true, false, now0 + Day, true, true, true, cap));
        if (!lie.TryGetValue("consistent", out string lc) || lc != "False") bad.Add("a grid that reads the base on a wet fresh cell is not flagged (consistent=" + lc + ")");
        var offGate = Parse(RM_FireEcoKernel.ProbeLine(dry, "RM_FE_Ash_Deep", true, false, dry, wet, 0f, burnT, now0, dur, false, false, -1, true, true, false, cap));
        var offWater = Parse(RM_FireEcoKernel.ProbeLine(dry, "RM_FE_Ash_Deep", true, false, dry, wet, bWet, burnT, now0, dur, false, false, -1, true, false, true, cap));
        if (!offGate.ContainsKey("refused")) bad.Add("no refusal with the mechanics gate off");
        if (!offWater.ContainsKey("refused")) bad.Add("no refusal with ashWaterFertilityEnabled off");
        if (!offWater.ContainsKey("bonus") || !offGate.ContainsKey("base")) bad.Add("a refusal drops the parts");
        string refusalText = offGate.TryGetValue("refused", out string rt) ? rt : "";
        Row("L1_FIXED_PROBE_PARTS_AND_REFUSALS", new[] { "ash_fertility_probe" }, "fixed", bad.Count == 0 ? "PASS" : "FAIL", 6,
            bad.Count == 0 ? "a wet cell burned a day ago and a dry old cell differ in lift, bonus, bonus age, rain, watered and fertility; both read consistent; a grid that hands back the base on the wet fresh cell reads consistent=False; the probe refuses, with its parts, when the gate or the ash field is off" : string.Join("; ", bad));
        if (refusalText.Contains("Baroque"))
            Row("L1_INFO_PROBE_REFUSAL_NAMES_ROSTER_TOGGLE", new[] { "ash_fertility_probe", "mechanics_switch_plain_no_biome" }, "info", "INFO", 1,
                "the gate-off refusal reads '" + refusalText + "': PyrelandsMechanicsGate.On reads only pyrelandsEnabled now (its own summary: the Baroque Biomes per-biome toggle no longer gates any mechanic), so the refusal names a cause that cannot happen. Text only.");

        // fixed: black rain waters; the setting at 0 dries at once; a roof keeps it off; a stamp is never shortened
        bad.Clear();
        if (!RM_FireEcoKernel.BlackRainWaters(now0 + 10, now0, 24f, false)) bad.Add("an open cell under a live stamp is dry");
        if (RM_FireEcoKernel.BlackRainWaters(now0 + 10, now0, 0f, false)) bad.Add("blackRainWaterHours 0 still waters");
        if (RM_FireEcoKernel.BlackRainWaters(now0 + 10, now0, 24f, true)) bad.Add("a roofed cell is watered by rain");
        if (RM_FireEcoKernel.BlackRainWaters(now0, now0, 24f, false)) bad.Add("an expired stamp still waters");
        if (RM_FireEcoKernel.ExtendWatered(now0 + 5 * Day, now0, Day) != now0 + 5 * Day) bad.Add("a later stamp was shortened");
        if (RM_FireEcoKernel.ExtendWatered(-1, now0, Day) != now0 + Day) bad.Add("a first stamp is not now + ticks");
        Row("L1_FIXED_BLACK_RAIN_WATERS", new[] { "ash_fertility_probe", "fresh_burn_compounds_with_black_rain" }, "fixed", bad.Count == 0 ? "PASS" : "FAIL", 6,
            bad.Count == 0 ? "black rain waters an open cell while its stamp lasts, never a roofed one; the hours setting at 0 dries the field at once; ExtendWatered never shortens a stamp" : string.Join("; ", bad));

        // sweep: every ash slider through its range, the water switch off included
        float[] Range(string lo, string hi, float l, float h, int steps) { float a = F(lo, l), b = F(hi, h); var r = new float[steps + 1]; for (int i = 0; i <= steps; i++) r[i] = a + (b - a) * i / steps; return r; }
        var drys = Range("ashDryFertility_min", "ashDryFertility_max", 0f, 1f, 10);
        var wets = Range("ashWateredFertility_min", "ashWateredFertility_max", 0.4f, 2f, 8);
        var bons = Range("freshBurnBonus_min", "freshBurnBonus_max", 0f, 1.5f, 6);
        var dayz = Range("freshBurnDays_min", "freshBurnDays_max", 1f, 20f, 4);
        int cases = 0; string sweepBad = null; int capEats = 0, wetBelowDry = 0; string capCase = null, belowCase = null;
        foreach (float a in drys) foreach (float b in wets) foreach (float c in bons) foreach (float dy in dayz) foreach (bool waterOn in new[] { true, false })
        {
            cases++;
            int du = (int)(dy * Day);
            float bn = RM_FireEcoKernel.BurnBonus(0, 1, c, du);
            float dO = RM_FireEcoKernel.AshFertility(a, b, false, waterOn, 0f, cap), wO = RM_FireEcoKernel.AshFertility(a, b, true, waterOn, 0f, cap);
            float dF = RM_FireEcoKernel.AshFertility(a, b, false, waterOn, bn, cap), wF = RM_FireEcoKernel.AshFertility(a, b, true, waterOn, bn, cap);
            foreach (float v in new[] { dO, wO, dF, wF }) if (v < 0f || v > cap || float.IsNaN(v)) sweepBad = sweepBad ?? string.Format(Inv, "fertility {0} outside [0,{1}] at dry {2} wet {3} bonus {4}", v, cap, a, b, c);
            if (dF < dO - 1e-6f || wF < wO - 1e-6f) sweepBad = sweepBad ?? string.Format(Inv, "a fresh burn lowers fertility at dry {0} wet {1} bonus {2}", a, b, c);
            if (!waterOn && Math.Abs(wO - dO) > 1e-6f) sweepBad = sweepBad ?? string.Format(Inv, "water counts with the ash field off at dry {0} wet {1}", a, b);
            if (waterOn && c > 0.01f && !(wF > wO)) { capEats++; capCase = capCase ?? string.Format(Inv, "dry {0:0.##} watered {1:0.##} bonus {2:0.##}: wet fresh {3:0.##} = wet old {4:0.##}", a, b, c, wF, wO); }
            if (waterOn && b < a) { wetBelowDry++; belowCase = belowCase ?? string.Format(Inv, "dry {0:0.##} watered {1:0.##}", a, b); }
        }
        Row("L1_SWEEP_ASH_SETTINGS", new[] { "ash_fertility_probe", "ash_fertile_when_watered", "fresh_burn_compounds_with_black_rain", "inv_settings_gate" }, "sweep",
            sweepBad == null ? "PASS" : "FAIL", cases,
            sweepBad ?? "dry 0..1, watered 0.4..2, bonus 0..1.5, days 1..20, the water switch on and off: fertility stays in [0, cap], a fresh burn never lowers it, and water counts for nothing with the ash field off");
        if (capEats > 0 || wetBelowDry > 0)
            Row("L1_INFO_ASH_SLIDER_EDGES", new[] { "fresh_burn_compounds_with_black_rain", "ash_fertile_when_watered" }, "info", "INFO", capEats + wetBelowDry,
                "at slider edges the bar's comparisons lose their sense, by the player's own setting, never at the shipped values: " + capEats + " sweep cases where the cap (" + Fs(cap) + ") eats the whole bonus on watered ash (" + capCase + "); "
                + wetBelowDry + " where watered is set below dry (" + belowCase + "). Not a defect of shipped behaviour.");
    }

    static Dictionary<string, string> Parse(string line)
    {
        var d = new Dictionary<string, string>();
        foreach (string part in (line ?? "").Split(';'))
        {
            int i = part.IndexOf('=');
            if (i > 0) d[part.Substring(0, i)] = part.Substring(i + 1);
        }
        return d;
    }

    // ───────────────────────────── fire_catches_and_runs / fire_walks_with_wind / burn_line_walks (RM_BurnKernel) ─────
    static void BurnRows()
    {
        var bad = new List<string>();
        int def = (int)F("firePacePercent", 200), lo = (int)F("firePacePercent_min", 100), hi = (int)F("firePacePercent_max", 250);
        if (def != RM_BurnKernel.FirePacePercentDefault) bad.Add("settings default " + def + " != kernel default " + RM_BurnKernel.FirePacePercentDefault);
        if (lo != RM_BurnKernel.FirePacePercentMin || hi != RM_BurnKernel.FirePacePercentMax) bad.Add("slider " + lo + ".." + hi + " != kernel " + RM_BurnKernel.FirePacePercentMin + ".." + RM_BurnKernel.FirePacePercentMax);
        if (RM_BurnKernel.CarryTicks(100) != RM_BurnKernel.WindCarryTicks || RM_BurnKernel.CarryExtraTicks(100) != RM_BurnKernel.WindCarryExtraTicks) bad.Add("100% is not 0.1.0's carry clock");
        if (!(RM_BurnKernel.CarryTicks(def) < RM_BurnKernel.CarryTicks(100))) bad.Add("the shipped pace " + def + "% is not faster than 0.1.0 (" + RM_BurnKernel.CarryTicks(def) + " vs " + RM_BurnKernel.CarryTicks(100) + " ticks)");
        for (int p = 100; p < 250; p++)
            if (RM_BurnKernel.CarryTicks(p + 1) > RM_BurnKernel.CarryTicks(p) || RM_BurnKernel.CarryExtraTicks(p + 1) > RM_BurnKernel.CarryExtraTicks(p)) { bad.Add("carry slower at " + (p + 1) + "% than at " + p + "%"); break; }
        foreach (int p in new[] { -50, 0, 1, 99 }) if (RM_BurnKernel.CarryTicks(p) != RM_BurnKernel.CarryTicks(100)) bad.Add("pace " + p + "% not held to 100%");
        foreach (int p in new[] { 251, 1000, int.MaxValue }) if (RM_BurnKernel.CarryTicks(p) != RM_BurnKernel.CarryTicks(250)) bad.Add("pace " + p + "% not held to 250%");
        if (RM_BurnKernel.CarryTicks(250) <= 0) bad.Add("carry at the top pace is not positive");
        Row("L1_SWEEP_FIRE_PACE", new[] { "fire_catches_and_runs" }, "sweep", bad.Count == 0 ? "PASS" : "FAIL", 160,
            bad.Count == 0 ? "Fire pace " + lo + ".." + hi + "%: 100% is 0.1.0's clock (" + RM_BurnKernel.CarryTicks(100) + "+0.." + RM_BurnKernel.CarryExtraTicks(100) + " ticks a cell), the shipped " + def + "% carries every " + RM_BurnKernel.CarryTicks(def) + "+0.." + RM_BurnKernel.CarryExtraTicks(def) + " (faster), the clock never slows as the pace rises, and a hand-edited value is held to the slider's ends" : string.Join("; ", bad));

        // random: a carry never goes sideways or back; its mean heading is the wind
        int seed = 777001; var rnd = new Random(seed); string firstBad = null; int n = 0; double worstMean = 0; float worstBearing = 0;
        for (int t = 0; t < 400 && firstBad == null; t++)
        {
            float bearing = (float)(rnd.NextDouble() * 720 - 180);
            double wx = Math.Sin(bearing * Math.PI / 180), wz = Math.Cos(bearing * Math.PI / 180);
            double sx = 0, sz = 0;
            for (int k = 0; k < 400; k++)
            {
                int[] dx = new int[6], dz = new int[6];
                RM_BurnKernel.WindProbes(bearing, (float)rnd.NextDouble(), (float)rnd.NextDouble(), 2, dx, dz);
                n++;
                for (int i = 0; i < 6; i++)
                {
                    double dot = dx[i] * wx + dz[i] * wz;
                    if (!(dot > 1e-9) && firstBad == null) firstBad = string.Format(Inv, "bearing {0:0.###}: probe {1} ({2},{3}) is sideways or back (dot {4:0.###})", bearing, i, dx[i], dz[i], dot);
                    if (i < 3 && Math.Max(Math.Abs(dx[i]), Math.Abs(dz[i])) != 1 && firstBad == null) firstBad = "first ring probe not one cell out";
                }
                double len = Math.Sqrt(dx[0] * dx[0] + dz[0] * dz[0]); sx += dx[0] / len; sz += dz[0] / len;
            }
            double mean = Math.Atan2(sx, sz) * 180 / Math.PI, b = ((bearing % 360) + 360) % 360, diff = Math.Abs(((mean - b) % 360 + 540) % 360 - 180);
            if (diff > worstMean) { worstMean = diff; worstBearing = bearing; }
        }
        if (firstBad == null && worstMean > 8) firstBad = string.Format(Inv, "the mean first carry leaves the wind by {0:0.#} degrees at bearing {1:0.#}", worstMean, worstBearing);
        Row("L1_RANDOM_WIND_PROBES_DOWNWIND", new[] { "fire_walks_with_wind", "burn_line_walks" }, "random", firstBad == null ? "PASS" : "FAIL", n,
            "seed " + seed + (firstBad == null ? string.Format(Inv, ": every probe of 160,000 carries at 400 bearings lies downwind (positive along the wind), the first three one cell out; the mean first carry is within {0:0.#} degrees of the wind", worstMean) : ": " + firstBad));

        // random: CarryPlan lights at most two cells, only fuel, the first a probe; a burning probe ahead merges (nothing lit)
        seed = 777002; rnd = new Random(seed); firstBad = null; n = 0; int merges = 0, heals = 0;
        for (int t = 0; t < 20000 && firstBad == null; t++)
        {
            float bearing = (float)(rnd.NextDouble() * 360);
            var grid = new Dictionary<long, RM_BurnKernel.RM_CarryCell>(); var anch = new HashSet<long>();
            double pFuel = rnd.NextDouble(), pBurn = rnd.NextDouble() * 0.3, pAnch = rnd.NextDouble() * 0.3;
            for (int x = -8; x <= 8; x++) for (int z = -8; z <= 8; z++)
            {
                double r = rnd.NextDouble();
                grid[x * 1000L + z] = (x == 0 && z == 0) ? RM_BurnKernel.RM_CarryCell.Burning : r < pBurn ? RM_BurnKernel.RM_CarryCell.Burning : r < pBurn + pFuel * (1 - pBurn) ? RM_BurnKernel.RM_CarryCell.Fuel : RM_BurnKernel.RM_CarryCell.Bare;
                if (rnd.NextDouble() < pAnch) anch.Add(x * 1000L + z);
            }
            RM_BurnKernel.RM_CarryCell Cell(int x, int z) => grid.TryGetValue(x * 1000L + z, out var c) ? c : RM_BurnKernel.RM_CarryCell.Bare;
            float r1 = (float)rnd.NextDouble(), r2 = (float)rnd.NextDouble(), r3 = (float)rnd.NextDouble();
            int[] ox = new int[2], oz = new int[2];
            int lit = RM_BurnKernel.CarryPlan(bearing, r1, r2, r3, 2, RM_BurnKernel.HealReach, Cell, (x, z) => anch.Contains(x * 1000L + z) || Cell(x, z) == RM_BurnKernel.RM_CarryCell.Burning, ox, oz, out bool healed);
            n++;
            int[] px = new int[6], pz = new int[6]; RM_BurnKernel.WindProbes(bearing, r1, r2, 2, px, pz);
            int firstNonBare = -1; for (int i = 0; i < 6; i++) if (Cell(px[i], pz[i]) != RM_BurnKernel.RM_CarryCell.Bare) { firstNonBare = i; break; }
            string ctx = string.Format(Inv, "bearing {0:0.###} rolls {1:0.###},{2:0.###},{3:0.###}", bearing, r1, r2, r3);
            if (lit < 0 || lit > 2) firstBad = ctx + ": lit " + lit;
            else if (lit >= 1 && Cell(ox[0], oz[0]) != RM_BurnKernel.RM_CarryCell.Fuel) firstBad = ctx + ": lit a cell that is not fuel";
            else if (lit >= 1 && !Enumerable.Range(0, 6).Any(i => px[i] == ox[0] && pz[i] == oz[0])) firstBad = ctx + ": the carry is not one of its probes";
            else if (lit == 2 && (Cell(ox[1], oz[1]) != RM_BurnKernel.RM_CarryCell.Fuel || !healed)) firstBad = ctx + ": second cell not a healed fuel cell";
            else if (firstNonBare >= 0 && Cell(px[firstNonBare], pz[firstNonBare]) == RM_BurnKernel.RM_CarryCell.Burning && lit != 0) firstBad = ctx + ": a fire ahead did not merge";
            else if (firstNonBare >= 0 && Cell(px[firstNonBare], pz[firstNonBare]) == RM_BurnKernel.RM_CarryCell.Fuel && lit == 0) firstBad = ctx + ": fuel ahead was not carried to";
            if (lit == 0 && firstNonBare >= 0) merges++; if (healed) heals++;
        }
        Row("L1_RANDOM_CARRY_PLAN_CONSERVES", new[] { "fire_walks_with_wind", "burn_line_walks", "fire_catches_and_runs" }, "random", firstBad == null ? "PASS" : "FAIL", n,
            "seed " + seed + (firstBad == null ? ": a carried fire lights at most two cells, only fuel, the first its first non-bare probe; a fire ahead ends the carry with nothing lit (" + merges + " merges), a heal lights only fuel beside it (" + heals + " heals)" : ": " + firstBad));
    }

    // ───────────────────────────── firefoam_sprayer_reaches_the_fruit (RM_FoamPathKernel) ─────
    static void FoamRows()
    {
        int seed = 4242; var rnd = new Random(seed); string firstBad = null; int n = 0, found = 0;
        for (int t = 0; t < 20000 && firstBad == null; t++)
        {
            int len = rnd.Next(0, 30); var pxL = new List<int>(); var pzL = new List<int>(); int x = 0, z = 0;
            for (int i = 0; i < len; i++) { x += rnd.Next(-1, 2); z += rnd.Next(-1, 2); pxL.Add(x); pzL.Add(z); }
            var burn = new HashSet<long>(); var hit = new HashSet<long>(); double pb = rnd.NextDouble() * 0.2, ph = rnd.NextDouble();
            for (int a = -35; a <= 35; a++) for (int b = -35; b <= 35; b++) { if (rnd.NextDouble() < pb) burn.Add(a * 1000L + b); if (rnd.NextDouble() < ph) hit.Add(a * 1000L + b); }
            bool ok = RM_FoamPathKernel.PickTarget(0, 0, pxL, pzL, (a, b) => burn.Contains(a * 1000L + b), (a, b) => hit.Contains(a * 1000L + b), out int tx, out int tz);
            n++;
            bool exists = false;
            foreach (long k in burn) { int a = (int)Math.Round(k / 1000.0), b = (int)(k - a * 1000L); if (hit.Contains(k) && RM_FoamPathKernel.InTheWay(a, b, 0, 0, pxL, pzL)) { exists = true; break; } }
            if (ok)
            {
                found++;
                if (!burn.Contains(tx * 1000L + tz)) firstBad = "aimed at a cell that does not burn";
                else if (!hit.Contains(tx * 1000L + tz)) firstBad = "aimed at a cell it cannot hit";
                else if (!RM_FoamPathKernel.InTheWay(tx, tz, 0, 0, pxL, pzL)) firstBad = string.Format("aimed at ({0},{1}), a fire away from its path", tx, tz);
            }
            else if (exists) firstBad = "a hittable fire in its way was not foamed (path length " + len + ")";
        }
        // gate: every reason not to foam is a reason
        var bad = new List<string>();
        if (RM_FoamPathKernel.Gate(true, true, true, false, false, false, true) != RM_FoamGate.Foam) bad.Add("a ready carrier of ours does not foam");
        if (RM_FoamPathKernel.Gate(false, true, true, false, false, false, true) == RM_FoamGate.Foam) bad.Add("switch off still foams");
        if (RM_FoamPathKernel.Gate(true, false, true, false, false, false, true) == RM_FoamGate.Foam) bad.Add("no sprayer still foams");
        if (RM_FoamPathKernel.Gate(true, true, false, false, false, false, true) == RM_FoamGate.Foam) bad.Add("not ours still foams");
        if (RM_FoamPathKernel.Gate(true, true, true, true, false, false, true) == RM_FoamGate.Foam) bad.Add("drafted still foams");
        if (RM_FoamPathKernel.Gate(true, true, true, false, true, false, true) == RM_FoamGate.Foam) bad.Add("downed or burning still foams");
        if (firstBad == null && bad.Count > 0) firstBad = string.Join("; ", bad);
        Row("L1_RANDOM_FOAM_PATH_TARGET", new[] { "firefoam_sprayer_reaches_the_fruit" }, "random", firstBad == null ? "PASS" : "FAIL", n + 6,
            "seed " + seed + (firstBad == null ? ": over " + n + " random paths and fire fields the carrier aims only at a burning, hittable cell in its way, and always finds one when one exists (" + found + " aims); the gate refuses with the switch off, no sprayer, not ours, drafted or incapable" : ": " + firstBad));
    }

    // ───────────────────────────── furnacebeast_warms (FurnaceWarmthMath, RM_FurnaceKernel) ─────
    static void FurnaceRows()
    {
        var bad = new List<string>();
        float maxC = F("FurnaceWarmthMaxC", 14f), radius = F("FurnaceAuraRadius", 4.9f), strength = F("furnaceWarmthStrength", 1f);
        if (Math.Abs(FurnaceWarmthMath.Offset(0, radius, maxC, strength) - maxC * strength) > 1e-4) bad.Add("offset at the beast is not maxC x strength");
        if (FurnaceWarmthMath.Offset(radius * radius, radius, maxC, strength) != 0f) bad.Add("offset at the radius is not 0");
        if (FurnaceWarmthMath.Offset(0, radius, maxC, 0f) != 0f) bad.Add("strength 0 still warms");
        float prev = float.MaxValue; for (int i = 0; i <= 100; i++) { float d = radius * 1.2f * i / 100; float o = FurnaceWarmthMath.Offset(d * d, radius, maxC, strength); if (o > prev + 1e-6f) { bad.Add("warmth rises with distance at " + Fs(d)); break; } prev = o; }
        if (!FurnaceWarmthMath.ShowsSign(FurnaceWarmthMath.Offset(1f, radius, maxC, strength))) bad.Add("a pawn one cell from the beast shows no warmth sign");
        if (FurnaceWarmthMath.ShowsSign(FurnaceWarmthMath.Offset(radius * radius * 1.01f, radius, maxC, strength))) bad.Add("a pawn past the radius shows a sign");
        if (FurnaceWarmthMath.AuraReaches(false, false) || FurnaceWarmthMath.AuraReaches(true, true) || !FurnaceWarmthMath.AuraReaches(false, true)) bad.Add("the aura's wall/room rule is wrong");
        if (FurnaceWarmthMath.Combine(3, 5) != 5) bad.Add("two beasts are not 'the warmest counts'");
        for (float s = F("furnaceWarmthStrength_min", 0f); s <= F("furnaceWarmthStrength_max", 2f) + 1e-6f; s += 0.25f)
            for (float d = 0; d <= radius + 1; d += 0.5f) { float o = FurnaceWarmthMath.Offset(d * d, radius, maxC, s); if (o < 0f || o > maxC * s + 1e-4f || float.IsNaN(o)) { bad.Add("offset " + Fs(o) + " at strength " + Fs(s) + " distance " + Fs(d)); break; } }
        float floor = F("FurnaceRoomFloorC", 24f), above = F("FurnaceRoomAboveOutdoorC", 25f);
        foreach (float outdoor in new[] { -40f, 0f, 24f, 50f }) { float c = FurnaceWarmthMath.RoomHeatCeiling(floor, outdoor, above); if (c < floor || c <= outdoor) bad.Add("room ceiling " + Fs(c) + " at outdoor " + Fs(outdoor)); }
        Row("L1_FIXED_FURNACE_WARMTH", new[] { "furnacebeast_warms" }, "fixed", bad.Count == 0 ? "PASS" : "FAIL", 40,
            bad.Count == 0 ? string.Format(Inv, "a pawn at the beast feels +{0:0.#} C, falling evenly to 0 at {1:0.#} cells; the sign shows one cell out and not past the radius; walls and closed rooms take the aura out; the warmest beast counts; strength 0..2 swept; a room heats past the outdoor air, never under its floor", maxC * strength, radius) : string.Join("; ", bad));

        bad.Clear();
        float cA = F("FurnaceChargeAmbientC", 35f), cS = F("FurnaceChargeAmbientSpanC", 45f), cP = F("FurnaceChargePerCheckAtFullHeat", 0.004f);
        float bA = F("FurnaceBleedAmbientC", 5f), bS = F("FurnaceBleedAmbientSpanC", 35f), bP = F("FurnaceBleedPerCheckAtFullCold", 0.0015f), nf = F("FurnaceChargePerCheckNearFire", 0.05f);
        int seed = 9091; var rnd = new Random(seed); float charge = 0.5f;
        for (int i = 0; i < 50000; i++)
        {
            float amb = (float)(rnd.NextDouble() * 160 - 60); bool near = rnd.NextDouble() < 0.2;
            float st = RM_FurnaceKernel.ChargeStep(amb, near, cA, cS, cP, bA, bS, bP, nf);
            float baseSt = st - (near ? nf : 0f);
            if (amb > cA && !(baseSt > 0f)) { bad.Add("no charge at " + Fs(amb) + " C"); break; }
            if (amb < bA && !(baseSt < 0f)) { bad.Add("no bleed at " + Fs(amb) + " C"); break; }
            if (amb > bA && amb < cA && baseSt != 0f) { bad.Add("charge moves between the thresholds at " + Fs(amb)); break; }
            if (Math.Abs(baseSt) > Math.Max(cP, bP) + 1e-6f) { bad.Add("step " + Fs(baseSt) + " beyond its cap at " + Fs(amb)); break; }
            charge = RM_FurnaceKernel.ClampCharge(charge + st);
            if (charge < 0f || charge > 1f) { bad.Add("charge left 0..1"); break; }
        }
        Row("L1_RANDOM_FURNACE_CHARGE", new[] { "furnacebeast_warms" }, "random", bad.Count == 0 ? "PASS" : "FAIL", 50000,
            "seed " + seed + (bad.Count == 0 ? ": over 50,000 checks at -60..100 C the beast charges above " + Fs(cA) + " C, bleeds below " + Fs(bA) + " C, holds between, never steps past its cap, and its charge stays in 0..1" : ": " + string.Join("; ", bad)));
    }

    // ───────────────────────────── roofed_grass_declines_visibly / grass_carpets_and_regreens (RM_RoofWitherKernel) ─────
    static void RoofRows()
    {
        int wither = 60000; // CompWithersUnderRoof's default and the plants' defs (run_lane1 checks it is the shipped value)
        wither = (int)F("witherTicks", wither);
        int seed = 31337; var rnd = new Random(seed); string firstBad = null; var deathTicks = new List<int>(); int n = 0;
        for (int p = 0; p < 400 && firstBad == null; p++)
        {
            int id = rnd.Next(1, 2000000), x = rnd.Next(0, 250), z = rnd.Next(0, 250), maxHp = rnd.Next(5, 200);
            int roofed = 0, dealt = 0, hp = maxHp, stage = RM_RoofWitherKernel.StageFresh, total = 0, t = 0;
            bool dead = false;
            while (!dead && t < 10 * wither)
            {
                var s = RM_RoofWitherKernel.Advance(ref roofed, ref dealt, id, x, z, maxHp, hp, wither, true, true);
                t += RM_RoofWitherKernel.LongTickTicks; n++;
                if (s.Stage < stage) { firstBad = "the look stepped back under the roof (id " + id + ")"; break; }
                stage = s.Stage;
                if (s.Damage < 0 || s.Damage > hp) { firstBad = "damage " + s.Damage + " with " + hp + " hp left"; break; }
                total += s.Damage; hp -= s.Damage;
                if (s.Lethal) { dead = true; if (hp != 0) firstBad = "lethal step left " + hp + " hp"; }
                else if (hp <= 0) { firstBad = "the plant hit 0 hp with no lethal step (id " + id + ")"; }
            }
            if (firstBad != null) break;
            if (!dead) { firstBad = "a roofed plant never died (id " + id + ")"; break; }
            if (total != maxHp) { firstBad = "damage dealt " + total + " != max hp " + maxHp + " (id " + id + ")"; break; }
            deathTicks.Add(t);
            if (t < 0.6 * wither - RM_RoofWitherKernel.LongTickTicks || t > 1.4 * wither + RM_RoofWitherKernel.LongTickTicks) { firstBad = "death at " + t + " ticks, outside 0.6..1.4 of " + wither; break; }
        }
        int distinct = deathTicks.Distinct().Count();
        if (firstBad == null && distinct < 10) firstBad = "a patch of 400 plants roofed at once dies on only " + distinct + " long ticks";
        Row("L1_RANDOM_ROOF_WITHER_CONSERVES", new[] { "roofed_grass_declines_visibly", "grass_carpets_and_regreens" }, "random", firstBad == null ? "PASS" : "FAIL", n,
            "seed " + seed + (firstBad == null ? string.Format(Inv, ": 400 plants roofed at once lose exactly their hit points, none before the lethal step, the look only goes fresh -> wilting -> withered -> dead, and they die over {0} different long ticks between {1:0.00} and {2:0.00} days (within about a day, not all at once)", distinct, deathTicks.Min() / 60000.0, deathTicks.Max() / 60000.0) : ": " + firstBad));

        var bad = new List<string>();
        int r = 0, dl = 0; var g = RM_RoofWitherKernel.Advance(ref r, ref dl, 7, 1, 1, 100, 100, wither, false, true);
        if (g.Damage != 0 || g.Lethal || r != 0) bad.Add("gate off still damages");
        r = 0; dl = 0; g = RM_RoofWitherKernel.Advance(ref r, ref dl, 7, 1, 1, 100, 100, wither, true, false);
        if (g.Damage != 0 || g.Lethal) bad.Add("an unroofed plant is damaged");
        r = 4 * RM_RoofWitherKernel.LongTickTicks; dl = 10; g = RM_RoofWitherKernel.Advance(ref r, ref dl, 7, 1, 1, 100, 90, wither, true, false);
        if (r != 3 * RM_RoofWitherKernel.LongTickTicks || g.Damage != 0) bad.Add("a roof taken off does not let the look recover");
        int age = 0, cd = 0, chp = 40, ctot = 0; bool gone = false; int ct = 0;
        while (!gone && ct < 50) { var s = RM_RoofWitherKernel.Crumble(ref age, ref cd, 11, 2, 3, 40, chp, wither); ctot += s.Damage; chp -= s.Damage; gone = s.Lethal; ct++; }
        if (!gone || ctot != 40) bad.Add("dead grass does not crumble to nothing exactly (" + ctot + " of 40 in " + ct + " long ticks)");
        Row("L1_FIXED_ROOF_WITHER_SWITCH_AND_SKY", new[] { "roofed_grass_declines_visibly" }, "fixed", bad.Count == 0 ? "PASS" : "FAIL", 4,
            bad.Count == 0 ? "the switch off and an open sky do no harm; a roof taken off lets the look step back while lost hit points stay lost; dead grass crumbles away exactly" : string.Join("; ", bad));
    }

    // ───────────────────────────── inv_firehawk_hunt_rewards / firehawk_lights_ahead (RM_FireHawkRewardsKernel, RM_FireHawkKernel) ─────
    static void HawkRows()
    {
        var bad = new List<string>();
        bool ann = false;
        if (!RM_FireHawkRewardsKernel.TryClaimSighting(ref ann, true, true, true, true, false)) bad.Add("the first sighting sends no letter");
        if (RM_FireHawkRewardsKernel.TryClaimSighting(ref ann, true, true, true, true, false)) bad.Add("a second sighting sends a letter");
        ann = false; if (RM_FireHawkRewardsKernel.TryClaimSighting(ref ann, false, true, true, true, false) || ann) bad.Add("the letter switch off still sends");
        ann = false; if (RM_FireHawkRewardsKernel.TryClaimSighting(ref ann, true, false, true, true, false)) bad.Add("mod off still sends");
        ann = false; if (RM_FireHawkRewardsKernel.TryClaimSighting(ref ann, true, true, false, true, false)) bad.Add("no ember carried, still sends");
        ann = false; if (RM_FireHawkRewardsKernel.TryClaimSighting(ref ann, true, true, true, false, false)) bad.Add("off the home map, still sends");
        ann = false; if (RM_FireHawkRewardsKernel.TryClaimSighting(ref ann, true, true, true, true, true)) bad.Add("fogged, still sends");
        if (RM_FireHawkRewardsKernel.Compass8(0, 5) != 0 || RM_FireHawkRewardsKernel.Compass8(5, 0) != 2 || RM_FireHawkRewardsKernel.Compass8(0, -5) != 4 || RM_FireHawkRewardsKernel.Compass8(-5, 0) != 6 || RM_FireHawkRewardsKernel.Compass8(3, 3) != 1 || RM_FireHawkRewardsKernel.Compass8(0, 0) != -1) bad.Add("compass words wrong");
        float chance = F("TrophyChance", 0.35f);
        int seed = 5150; var rnd = new Random(seed); int drops = 0, N = 100000;
        for (int i = 0; i < N; i++) if (RM_FireHawkRewardsKernel.TrophyDrops((float)rnd.NextDouble(), chance)) drops++;
        for (int i = 0; i < 1000; i++) if (RM_FireHawkRewardsKernel.TrophyDrops((float)rnd.NextDouble(), 0f)) { bad.Add("chance 0 drops"); break; }
        double share = (double)drops / N;
        if (Math.Abs(share - chance) > 0.01) bad.Add("drop share " + share.ToString("0.000", Inv) + " for chance " + Fs(chance));
        if (!(drops > 0 && drops < N)) bad.Add("'sometimes' does not hold: " + drops + " of " + N);
        Row("L1_FIXED_HAWK_LETTER_AND_TROPHY", new[] { "inv_firehawk_hunt_rewards", "crestfeather_has_its_own_look" }, "fixed", bad.Count == 0 ? "PASS" : "FAIL", N + 12,
            "seed " + seed + (bad.Count == 0 ? ": one letter a game, none with the switch or the mod off, no ember, off home or fogged; compass words right; a butchered hawk gives the crestfeather " + (share * 100).ToString("0.0", Inv) + "% of " + N + " rolls at the shipped chance " + Fs(chance) + " (sometimes, never always), never at chance 0" : ": " + string.Join("; ", bad)));

        bad.Clear();
        float scan = F("FireHawkScanRadius", 54f);
        if (!RM_FireHawkKernel.FireInScan(0, (int)scan - 1, scan) || RM_FireHawkKernel.FireInScan((int)scan + 2, 0, scan)) bad.Add("scan radius edge wrong");
        if (RM_FireHawkKernel.FuelledDrop(true, true, 0.9f, 0.1f, true)) bad.Add("drops beside a fire (not ahead of it)");
        if (RM_FireHawkKernel.FuelledDrop(true, true, -1f, 0.1f, false)) bad.Add("drops where no plant stands");
        if (RM_FireHawkKernel.FuelledDrop(false, true, 0.9f, 0.1f, false)) bad.Add("drops off the map");
        if (!RM_FireHawkKernel.FuelledDrop(true, true, 0.9f, 0.1f, false)) bad.Add("refuses a lawful grass drop");
        if (RM_FireHawkKernel.MapFuelCell(true, 0.9f, 0.1f, false, false, true) || RM_FireHawkKernel.MapFuelCell(true, 0.9f, 0.1f, true, false, false)) bad.Add("roofed or burning cell counts as fuel");
        Row("L1_FIXED_HAWK_DROP_RULES", new[] { "firehawk_lights_ahead" }, "fixed", bad.Count == 0 ? "PASS" : "FAIL", 7,
            bad.Count == 0 ? "the hawk drops its ember only on standing grass on the map with no fire on or beside it (ahead of the blaze), and steals fire only inside its scan radius" : string.Join("; ", bad));
    }

    public static int Main()
    {
        foreach (var a in new Action[] { AshRows, BurnRows, FoamRows, FurnaceRows, RoofRows, HawkRows })
        {
            try { a(); }
            catch (Exception e) { Row("L1_CRASH_" + a.Method.Name.ToUpperInvariant(), new string[0], "fixed", "FAIL", 0, "the test threw: " + e.GetType().Name + ": " + e.Message); }
        }
        if (unread.Count > 0)
            Row("L1_INFO_SETTINGS_NOT_PASSED", new string[0], "info", "INFO", unread.Count, "these values fell back to the test's own copy (no PY_ variable): " + string.Join(",", unread.Distinct()));
        foreach (string r in rows) Console.WriteLine(r);
        return anyFail ? 1 : 0;
    }
}
