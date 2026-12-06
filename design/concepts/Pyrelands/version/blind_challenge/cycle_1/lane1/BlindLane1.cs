// Blind lane 1, Pyrelands 0.3.0 cycle 1: game-logic tests of the Verse-free kernels, written from the bars alone.
// Kernels: RM_FireEcoKernel (ash field, weather, smoke, black rain), RM_BurnKernel (fire clock, standing burn, opening front),
// RM_FireHawkRewardsKernel (letter once, crestfeather). Settings ranges from RM_PyrelandsMod.cs as shipped. One JSON row per line.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using RimMandrake.Pyrelands;

public static class BlindLane1
{
    const int Day = 60000;
    static int fails;

    static string J(string s) => "\"" + s.Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"";

    static void Row(string id, string[] bars, string kind, bool pass, int cases, string detail, string verdictOverride = null)
    {
        string v = verdictOverride ?? (pass ? "PASS" : "FAIL");
        if (v == "FAIL") fails++;
        var sb = new StringBuilder();
        sb.Append("{\"id\": ").Append(J(id)).Append(", \"bars\": [");
        for (int i = 0; i < bars.Length; i++) sb.Append(i > 0 ? ", " : "").Append(J(bars[i]));
        sb.Append("], \"kind\": ").Append(J(kind)).Append(", \"verdict\": ").Append(J(v)).Append(", \"cases\": ").Append(cases)
          .Append(", \"detail\": ").Append(J(detail)).Append("}");
        Console.WriteLine(sb.ToString());
    }

    static string F(double x) => x.ToString("0.####", CultureInfo.InvariantCulture);

    public static int Main()
    {
        string[] ash = { "inv_ash_field" };
        string[] clock = { "inv_burn_line_fire_clock" };
        string[] weather = { "inv_weather" };
        string[] smoke = { "pyre_smoke_weather_chokes" };
        string[] hawk = { "inv_firehawk_hunt_rewards" };
        string[] gate = { "inv_settings_gate", "mechanics_switch_plain_no_biome" };

        // ---------------- inv_ash_field: watered >= dry over the shipped slider ranges (with the screen's clamp), switch off, cap
        {
            int n = 0; string bad = null;
            for (int di = 0; di <= 100; di += 5)
                for (int wi = 40; wi <= 200; wi += 5)
                    for (int bi = 0; bi <= 150; bi += 25)
                    {
                        float dry = di / 100f, wat = Math.Max(wi / 100f, dry), bonus = bi / 100f;
                        float fDry = RM_FireEcoKernel.AshFertility(dry, wat, false, true, bonus, 2f);
                        float fWet = RM_FireEcoKernel.AshFertility(dry, wat, true, true, bonus, 2f);
                        float fOff = RM_FireEcoKernel.AshFertility(dry, wat, true, false, bonus, 2f);
                        n++;
                        if (bad == null && (fWet < fDry - 1e-6f || fWet > 2f + 1e-6f || fDry < 0f || Math.Abs(fOff - fDry) > 1e-6f
                            || Math.Abs(fWet - Math.Min(2f, wat + bonus)) > 1e-5f))
                            bad = "dry " + F(dry) + " watered " + F(wat) + " bonus " + F(bonus) + ": dryCell " + F(fDry) + " wetCell " + F(fWet) + " off " + F(fOff);
                    }
            Row("K_ASH_WATERED_SWEEP", ash, "sweep", bad == null, n,
                "AshFertility over dry 0..1 x watered 0.4..2 (clamped >= dry, as the screen does) x bonus 0..1.5, cap 2: a watered cell is never "
                + "below a dry one, the switch off gives the dry value, the total is capped at 200%" + (bad != null ? "; first violation: " + bad : ""));
            float shippedDry = RM_FireEcoKernel.AshFertility(0.70f, 1.40f, false, true, 0f, 2f), shippedWet = RM_FireEcoKernel.AshFertility(0.70f, 1.40f, true, true, 0f, 2f);
            Row("K_ASH_SHIPPED", ash, "fixed", Math.Abs(shippedDry - 0.70f) < 1e-6 && Math.Abs(shippedWet - 1.40f) < 1e-6, 2,
                "shipped tuning: dry deep ash " + F(shippedDry) + ", watered " + F(shippedWet) + " (his 70% and 140%)");
            float inv = RM_FireEcoKernel.AshFertility(0.9f, 0.5f, true, true, 0f, 2f);
            Row("K_ASH_UNCLAMPED_PAIR", ash, "info", true, 1,
                "the kernel does not clamp: with watered 0.5 < dry 0.9 (only reachable from a settings file the screen never redrew) watering gives "
                + F(inv) + ", below dry. The screen clamps; the load path and the reader are lane 2.", "INFO");
        }

        // ---------------- inv_ash_field: the fresh-burn bonus is on its own clock (rain never wipes it), fades to 0, restarts on a re-burn
        {
            var rng = new Random(20261206); int n = 0; string bad = null;
            for (int t = 0; t < 4000; t++)
            {
                float bonus = (float)rng.NextDouble() * 1.5f;
                int dur = (int)((1f + (float)rng.NextDouble() * 19f) * Day);   // freshBurnDays 1..20
                int burn = rng.Next(0, 10 * Day);
                float prev = float.MaxValue; double area = 0; int step = Math.Max(1, dur / 400);
                for (int now = burn; now <= burn + dur + 3 * step; now += step)
                {
                    float b = RM_FireEcoKernel.BurnBonus(burn, now, bonus, dur);
                    n++;
                    if (bad == null && (b < 0f || b > bonus + 1e-6f || b > prev + 1e-6f))
                        bad = "seed 20261206 trial " + t + ": bonus " + F(bonus) + " dur " + dur + " at +" + (now - burn) + " gives " + F(b) + " (prev " + F(prev) + ")";
                    if (now - burn >= dur && b != 0f && bad == null) bad = "trial " + t + ": bonus " + F(b) + " after its clock ran out";
                    if (now < burn + dur) area += b * step;
                    prev = b;
                }
                if (Math.Abs(RM_FireEcoKernel.BurnBonus(burn, burn, bonus, dur) - bonus) > 1e-5 && bad == null && bonus > 0) bad = "trial " + t + ": full bonus not given at the burn";
                double want = bonus * (double)dur / 2.0;
                if (bonus > 0.05f && Math.Abs(area - want) / want > 0.02 && bad == null) bad = "trial " + t + ": bonus-time " + F(area) + " vs bonus x days / 2 = " + F(want);
                int reburn = burn + dur / 2;
                if (bonus > 0 && Math.Abs(RM_FireEcoKernel.BurnBonus(reburn, reburn, bonus, dur) - bonus) > 1e-5 && bad == null) bad = "trial " + t + ": a re-burn does not restart the bonus";
            }
            Row("K_BURN_BONUS_CLOCK", ash, "random", bad == null, n,
                "seed 20261206, 4000 random (bonus 0..1.5, days 1..20, burn tick): full at the burn, never rises, 0 once its days run out, "
                + "bonus-time = bonus x days / 2 (conservation, 2%), a re-burn restarts it; the bonus reads no rain at all, so black rain cannot wipe it"
                + (bad != null ? "; " + bad : ""));
            bool edge = RM_FireEcoKernel.BurnBonus(-1, 100, 0.5f, Day) == 0f && RM_FireEcoKernel.BurnBonus(500, 100, 0.5f, Day) == 0f
                && RM_FireEcoKernel.BurnBonus(0, 100, 0.5f, 0) == 0f;
            Row("K_BURN_BONUS_EDGES", ash, "fixed", edge, 3, "never burned, a stamp from the future, and zero days give no bonus");
            // black rain watered lift stacks on the bonus
            float wetFresh = RM_FireEcoKernel.AshFertility(0.7f, 1.4f, true, true, RM_FireEcoKernel.BurnBonus(0, Day, 0.5f, 6 * Day), 2f);
            float dryFresh = RM_FireEcoKernel.AshFertility(0.7f, 1.4f, false, true, RM_FireEcoKernel.BurnBonus(0, Day, 0.5f, 6 * Day), 2f);
            float wetOld = RM_FireEcoKernel.AshFertility(0.7f, 1.4f, true, true, RM_FireEcoKernel.BurnBonus(0, 7 * Day, 0.5f, 6 * Day), 2f);
            Row("K_WET_FRESH_COMPOUNDS", ash, "fixed", wetFresh > dryFresh && wetFresh > wetOld, 3,
                "day-old scar under black rain " + F(wetFresh) + " > dry day-old scar " + F(dryFresh) + " and > wet week-old ash " + F(wetOld));
            bool br = RM_FireEcoKernel.BlackRainWaters(2 * Day, Day, 24f, false) && !RM_FireEcoKernel.BlackRainWaters(2 * Day, Day, 0f, false)
                && !RM_FireEcoKernel.BlackRainWaters(2 * Day, Day, 24f, true) && !RM_FireEcoKernel.BlackRainWaters(Day, 2 * Day, 24f, false);
            Row("K_BLACK_RAIN_WATERS", ash, "fixed", br, 4, "black rain waters an open cell until its stamp; 0 hours, a roof or an expired stamp do not");
        }

        // ---------------- inv_burn_line_fire_clock: fronts every 2-4 days, off means none and no overdue front on re-enable; never out for long
        {
            const float minD = 2f, maxD = 4f; int n = 0; string bad = null;
            for (int i = 0; i <= 1000; i++)
            {
                float r = i / 1000f; int t = RM_BurnKernel.ScheduleTicks(minD, maxD, r, Day); n++;
                if (t < 2 * Day || t > 4 * Day) { bad = "roll " + F(r) + " gives " + t; break; }
            }
            Row("K_FIRE_CLOCK_SCHEDULE", clock, "sweep", bad == null, n, "ScheduleTicks(2, 4 days) over roll 0..1 stays in [2, 4] days" + (bad != null ? "; " + bad : ""));

            var rng = new Random(424242); bad = null; int fires = 0;
            int next = -1; int lastFire = -1; bool enabled = true; int offAt = -1; int maxGap = 0, minGap = int.MaxValue;
            for (int now = 0; now < 200 * Day; now += 250)
            {
                if (now == 60 * Day) { enabled = false; offAt = now; }
                if (now == 90 * Day) enabled = true;
                var act = RM_BurnKernel.FrontTick(ref next, now, enabled, () => RM_BurnKernel.ScheduleTicks(minD, maxD, (float)rng.NextDouble(), Day));
                n++;
                if (act == RM_FrontAction.Fire)
                {
                    fires++;
                    if (!enabled && bad == null) bad = "fired while off at " + now;
                    if (now >= 90 * Day && now < 92 * Day && bad == null) bad = "an overdue front fired " + (now - 90 * Day) + " ticks after switching on";
                    if (lastFire >= 0 && !(lastFire < 60 * Day && now >= 90 * Day)) { int g = now - lastFire; maxGap = Math.Max(maxGap, g); minGap = Math.Min(minGap, g); }
                    lastFire = now;
                }
            }
            if (bad == null && (maxGap > 4 * Day + 250 || minGap < 2 * Day)) bad = "gap between fronts " + minGap + ".." + maxGap + " ticks";
            Row("K_FIRE_CLOCK_RUN", clock, "random", bad == null && fires > 30, n,
                "seed 424242, 200 days at 250-tick steps, clock off days 60-90: " + fires + " fronts, gaps " + F(minGap / (double)Day) + ".." + F(maxGap / (double)Day)
                + " days, none while off, none overdue on switching on" + (bad != null ? "; " + bad : ""));

            // standing burn: with no fire at all, how long until the keep-alive tries to relight (the bar: never out for long)
            int since = 0, firstReseed = -1, attempts = 0, last = -100000;
            for (int now = 0; now < 5 * Day; now += 60)
            {
                var d = RM_BurnKernel.KeepAlive(0, ref since, 60, 120000, now, last, 2500);
                if (d == RM_ReseedDecision.Reseed) { if (firstReseed < 0) firstReseed = now; attempts++; last = now; }
            }
            int s2 = 5000; var fp = RM_BurnKernel.KeepAlive(3, ref s2, 60, 120000, 0, 0, 2500);
            Row("K_STANDING_BURN_KEEPALIVE", clock, "fixed", firstReseed > 0 && firstReseed <= 2 * Day + 60 && attempts > 10 && fp == RM_ReseedDecision.FiresPresent && s2 == 0, attempts,
                "a map with no fire tries to relight after " + F(firstReseed / (double)Day) + " days (quiet 120000 ticks) and retries every 2500 ticks ("
                + attempts + " tries in 5 days); any fire resets the quiet clock");

            bool op = RM_BurnKernel.OpeningFront(false, true, 0, 2500) == RM_OpeningAction.Light
                && RM_BurnKernel.OpeningFront(false, false, 0, 2500) == RM_OpeningAction.Skip
                && RM_BurnKernel.OpeningFront(false, true, 2501, 2500) == RM_OpeningAction.Skip
                && RM_BurnKernel.OpeningFront(true, true, 0, 2500) == RM_OpeningAction.Done;
            Row("K_OPENING_FRONT", clock, "fixed", op, 4, "a fresh map lights its opening front inside its window; clock off or an old map skips it for good; done stays done");

            // the front line is a contiguous line of exactly width distinct cells at any bearing
            string lb = null; int lc = 0;
            for (int deg = 0; deg < 360; deg += 1)
                for (int w = 1; w <= 30; w += 1)
                {
                    RM_BurnKernel.FrontLine(deg, w, out int[] dx, out int[] dz); lc++;
                    var set = new HashSet<long>();
                    for (int k = 0; k < w; k++) set.Add(dx[k] * 100000L + dz[k]);
                    bool adj = true;
                    for (int k = 1; k < w; k++) if (Math.Abs(dx[k] - dx[k - 1]) > 1 || Math.Abs(dz[k] - dz[k - 1]) > 1) adj = false;
                    if ((set.Count != w || !adj) && lb == null) lb = "deg " + deg + " width " + w;
                }
            Row("K_FRONT_LINE_SHAPE", clock, "sweep", lb == null, lc, "FrontLine at every whole degree and width 1..30: width distinct, 8-adjacent cells" + (lb != null ? "; first bad: " + lb : ""));

            // a front that came in from an edge blows inward (the wind the player looks into is the edge it came from)
            string wb = null;
            for (int e = 0; e < 4; e++)
            {
                double rad = RM_BurnKernel.WindFromScarEdge(e) * Math.PI / 180.0; double wx = Math.Sin(rad), wz = Math.Cos(rad);
                int[] inx = { 0, -1, 0, 1 }, inz = { -1, 0, 1, 0 };   // inward from north, east, south, west edge (+z north, +x east)
                if (wx * inx[e] + wz * inz[e] < 0.99 && wb == null) wb = "edge " + e + " wind (" + F(wx) + "," + F(wz) + ")";
                if (!RM_BurnKernel.Downwind(inx[e] * 20, inz[e] * 20, (float)wx, (float)wz) && wb == null) wb = "edge " + e + ": map centre not downwind";
            }
            Row("K_SCAR_EDGE_WIND", new[] { "inv_burn_line_fire_clock", "burn_comes_from_upwind" }, "fixed", wb == null, 4,
                "Pyrelands' own scar-edge wind blows inward from the edge the old fire came from (+z north, bearing clockwise from north), so the map lies downwind of it"
                + (wb != null ? "; " + wb : "") + ". NOTE the biome's Ignition declaration reads 0 deg = +x (east); this kernel reads 0 deg = +z (north): lane 2 checks no caller mixes them");
        }

        // ---------------- inv_weather: ordinary rain becomes black rain wherever the biome's rain falls black; nothing else changes
        {
            string[] names = { "Rain", "FoggyRain", "RainyThunderstorm", "TorrentialRain", "DryThunderstorm", "Clear", "RM_FE_BlackRain", "RM_FE_Weather_AshFall", "BloodRain", null };
            int n = 0; string bad = null;
            foreach (string w in names)
                foreach (bool black in new[] { true, false })
                    foreach (bool on in new[] { true, false })
                    {
                        bool got = RM_FireEcoKernel.RainBecomesBlackRain(w, black, on); n++;
                        bool ordinary = w == "Rain" || w == "FoggyRain" || w == "RainyThunderstorm" || w == "TorrentialRain";
                        if (got != (ordinary && black && on) && bad == null) bad = (w ?? "null") + " black " + black + " on " + on + " -> " + got;
                    }
            Row("K_NO_ORDINARY_RAIN", weather, "fixed", bad == null, n,
                "every ordinary rain (Rain, FoggyRain, RainyThunderstorm, TorrentialRain) turns black where the biome's rain falls black and the mod is on; no other weather changes"
                + (bad != null ? "; " + bad : ""));
            // black rain puts out an ember-grass fire; vanilla rain alone cannot; clear sky never does
            int beatsBlack = Beats(1.6f, 1f, RM_FireEcoKernel.BlackRainDouseAmount(true, true, 40f, 1f, true));
            int beatsRain = Beats(1.6f, 1f, 0f), beatsClear = Beats(1.6f, 0f, 0f), beatsSmoke = Beats(1.6f, 0f, 0f);
            Row("K_BLACK_RAIN_DOUSES", new[] { "inv_weather", "pyre_smoke_weather_chokes" }, "fixed", beatsBlack > 0 && beatsBlack < 200 && beatsRain < 0 && beatsClear < 0 && beatsSmoke < 0, 4,
                "ember-grass fire (flammability 1.6, size 1): black rain at the shipped 40 puts it out in " + beatsBlack + " beats; vanilla rain alone "
                + (beatsRain < 0 ? "never" : beatsRain + " beats") + "; clear sky and the smoke (no rain) never");
            int nn = 0; string sb = null;
            for (int d = 0; d <= 100; d += 5)
            {
                int b = Beats(1.6f, 1f, RM_FireEcoKernel.BlackRainDouseAmount(true, true, d, 1f, true)); nn++;
                if (d >= 5 && b < 0 && sb == null) sb = "dousing " + d + " never puts the fire out";
                if (RM_FireEcoKernel.BlackRainDouseAmount(true, false, d, 1f, true) != 0f || RM_FireEcoKernel.BlackRainDouseAmount(false, true, d, 1f, true) != 0f
                    || RM_FireEcoKernel.BlackRainDouseAmount(true, true, d, 1f, false) != 0f) sb = sb ?? "dousing " + d + " acts while off or sheltered";
            }
            Row("K_BLACK_RAIN_DOUSING_SWEEP", new[] { "inv_weather", "inv_settings_gate" }, "sweep", sb == null, nn,
                "blackRainDousing 0..100: from 5 up black rain puts an ember-grass fire out; the switch off, the master off or a roof add nothing"
                + (sb != null ? "; " + sb : "") + "; at 0 only vanilla rain acts (" + (Beats(1.6f, 1f, 0f) < 0 ? "cannot" : "can") + " put it out), as its tooltip says");
        }

        // ---------------- pyre_smoke_weather_chokes: the smoke weather's weight under its switch and frequency (settings sweep)
        {
            int n = 0; string bad = null;
            for (int f = 25; f <= 300; f += 5)
            {
                float fr = f / 100f; n++;
                float w = RM_FireEcoKernel.SmokeTableWeight(3f, true, true, fr);
                if (Math.Abs(w - 3f * fr) > 1e-5 || RM_FireEcoKernel.SmokeTableWeight(3f, false, true, fr) != 0f || RM_FireEcoKernel.SmokeTableWeight(3f, true, false, fr) != 0f)
                    bad = bad ?? "frequency " + F(fr) + " weight " + F(w);
            }
            Row("K_SMOKE_WEIGHT_SWEEP", new[] { "pyre_smoke_weather_chokes", "inv_settings_gate" }, "sweep", bad == null, n,
                "smoke table weight = 3 x frequency over 0.25..3; 0 with the smoke switch or the master off" + (bad != null ? "; " + bad : ""));
            Row("K_SMOKE_HARM_IS_IGNITIONS", new[] { "pyre_smoke_weather_chokes", "one_ash_one_smoke_harm" }, "info", true, 1,
                "RM_FireEcoKernel still carries SmokeSeverityGain/SmokeGainPerCheck (a Pyrelands smoke dose); the bars say the lung harm is Ignition's one condition. "
                + "Whether any shipped caller still doses a Pyrelands condition is game-side (lane 2: callers)", "INFO");
        }

        // ---------------- inv_firehawk_hunt_rewards: one letter a game, only on a real sighting; the crestfeather's flat chance
        {
            var rng = new Random(7713); int n = 0; string bad = null; int games = 0;
            for (int g = 0; g < 3000; g++)
            {
                bool announced = false; int sent = 0; games++;
                bool letterOn = rng.Next(4) != 0, gateOn = rng.Next(4) != 0;
                for (int look = 0; look < 200; look++)
                {
                    bool carry = rng.Next(3) == 0, home = rng.Next(4) != 0, fog = rng.Next(5) == 0;
                    bool got = RM_FireHawkRewardsKernel.TryClaimSighting(ref announced, letterOn, gateOn, carry, home, fog); n++;
                    if (got) { sent++; if (!(letterOn && gateOn && carry && home && !fog) && bad == null) bad = "game " + g + " look " + look + ": a letter without a visible carrying hawk at home"; }
                }
                if (sent > 1 && bad == null) bad = "game " + g + ": " + sent + " letters";
                if ((!letterOn || !gateOn) && sent > 0 && bad == null) bad = "game " + g + ": a letter with the switch off";
            }
            Row("K_HAWK_LETTER_ONCE", hawk, "random", bad == null, n,
                "seed 7713, 3000 games x 200 looks: at most one letter a game, only for a visible ember-carrying hawk on a home map, never with the letter switch or the master off"
                + (bad != null ? "; " + bad : ""));
            string cb = null; int cn = 0;
            string[] word = { "N", "NE", "E", "SE", "S", "SW", "W", "NW" };
            for (int dx = -25; dx <= 25; dx++)
                for (int dz = -25; dz <= 25; dz++)
                {
                    int c = RM_FireHawkRewardsKernel.Compass8(dx, dz); cn++;
                    if (dx == 0 && dz == 0) { if (c != -1) cb = cb ?? "origin " + c; continue; }
                    double deg = (Math.Atan2(dx, dz) * 180 / Math.PI + 360) % 360;
                    double centre = c * 45.0; double off = Math.Abs(((deg - centre) + 540) % 360 - 180);
                    if (c < 0 || c > 7 || off > 22.5 + 1e-9) cb = cb ?? "(" + dx + "," + dz + ") at " + F(deg) + " deg reads " + c;
                }
            Row("K_HAWK_COMPASS", hawk, "sweep", cb == null, cn, "the letter's compass word is the nearest of 8 to the true bearing (+z north, +x east) on a 51x51 grid" + (cb != null ? "; " + cb : ""));
            int drops = 0, trials = 200000; var r2 = new Random(99);
            for (int i = 0; i < trials; i++) if (RM_FireHawkRewardsKernel.TrophyDrops((float)r2.NextDouble(), 0.35f)) drops++;
            bool z = true; for (int i = 0; i < 1000; i++) if (RM_FireHawkRewardsKernel.TrophyDrops((float)r2.NextDouble(), 0f)) z = false;
            double share = drops / (double)trials;
            Row("K_HAWK_TROPHY_CHANCE", hawk, "random", Math.Abs(share - 0.35) < 0.005 && z && RM_FireHawkRewardsKernel.TrophyDrops(0.999f, 1f), trials,
                "seed 99: at chance 0.35 the crestfeather drops " + F(share) + " of the time ('sometimes'); chance 0 never; chance 1 always. That only a hawk can drop it is game-side");
        }

        Console.Out.Flush();
        return fails > 0 ? 1 : 0;
    }

    /// <summary>Beats of 150 ticks until an ember-grass fire of size 1 goes out, or -1 when it still burns after 2000.</summary>
    static int Beats(float flam, float rainShare, float extra)
    {
        float s = 1f;
        for (int i = 1; i <= 2000; i++)
        {
            s = RM_FireEcoKernel.FireSizeAfterRainBeat(s, flam, rainShare, extra);
            if (s <= 0f) return i;
        }
        return -1;
    }
}
