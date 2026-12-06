// Blind lane 1, FlowWorks 0.2.0 cycle 1 (judge-1796584913): game-logic tests written from the bars alone (record.json
// inventory rows, tree.json, VERSION.json) against the Verse-free 0.2.0 kernels, with the shipped def numbers handed in by
// run_lane1.py (Lane1Data.cs). One JSON row per line on stdout. Exit 0 = no FAIL row.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimMandrake.FlowWorks;
using RimMandrake.FlowWorks.Machinery;
using RimMandrake.FlowWorks.Sheet;
using RimMandrake.FlowWorks.Pits;

static class BlindLane1
{
    static int fails;
    static string J(string s) { var b = new StringBuilder("\""); foreach (char c in s) { if (c == '"' || c == '\\') b.Append('\\').Append(c); else if (c < 32) b.Append(' '); else b.Append(c); } return b.Append('"').ToString(); }
    static void Row(string id, string[] bars, string kind, bool ok, int cases, string detail, string verdictOverride = null)
    {
        string v = verdictOverride ?? (ok ? "PASS" : "FAIL");
        if (v == "FAIL") fails++;
        Console.WriteLine("{\"id\":" + J(id) + ",\"bars\":[" + string.Join(",", bars.Select(J)) + "],\"kind\":" + J(kind) + ",\"verdict\":" + J(v) + ",\"cases\":" + cases + ",\"detail\":" + J(detail) + "}");
    }
    static string Bad(List<string> bad, string ok) => bad.Count == 0 ? ok : string.Join("; ", bad.Take(6)) + (bad.Count > 6 ? " (+" + (bad.Count - 6) + " more)" : "");

    static int Main()
    {
        const string W = "RM_Liquid_FreshWater", F = "RM_Liquid_Chemfuel", T = "RM_Liquid_Tar";

        // ------------------------------------------------------------ pool_intake_feeds_pump
        {
            string[] B = { "pool_intake_feeds_pump" };
            var bad = new List<string>(); int n = 0;
            void E(string what, bool got, bool want) { n++; if (got != want) bad.Add(what + ": " + got + " want " + want); }
            E("no pump draws nothing", RM_PoolIntakeMath.CanDraw(true, false, true, 8f, 0), false);
            E("pump, brim pool draws", RM_PoolIntakeMath.CanDraw(true, true, true, 8f, 0), true);
            E("exposed intake stops", RM_PoolIntakeMath.CanDraw(true, true, false, 8f, 0), false);
            E("pool below lift stops", RM_PoolIntakeMath.CanDraw(true, true, true, 8f, -8.5), false);
            E("pool at lift draws", RM_PoolIntakeMath.CanDraw(true, true, true, 8f, -8.0), true);
            E("dry (NaN) stops", RM_PoolIntakeMath.CanDraw(true, true, true, 8f, double.NaN), false);
            E("switch off draws nothing", RM_PoolIntakeMath.CanDraw(false, true, true, 8f, 0), false);
            string r1 = RM_PoolIntakeMath.StopReason(true, false, true, 8f, 0) ?? "";
            string r2 = RM_PoolIntakeMath.StopReason(true, true, false, 8f, 0) ?? "";
            string r3 = RM_PoolIntakeMath.StopReason(true, true, true, 8f, -9) ?? "";
            E("no-pump reason names the pump", r1.ToLowerInvariant().Contains("pump"), true);
            E("exposed reason names exposure", r2.ToLowerInvariant().Contains("exposed"), true);
            E("lift reason names the lift", r3.ToLowerInvariant().Contains("lift"), true);
            E("three reasons differ", r1 != r2 && r2 != r3 && r1 != r3, true);
            E("placement out of liquid refused", RM_PoolIntakeMath.PlacementRefusal(false, true, true) != null, true);
            E("placement in pool by shore allowed", RM_PoolIntakeMath.PlacementRefusal(true, true, true) == null, true);
            Row("L1_INTAKE_FIXED", B, "fixed", bad.Count == 0, n, Bad(bad, "no pump: no draw; exposed, below lift, dry, switch off: stop, each with its own reason naming why; in a pool by the shore: placeable"));
        }
        {
            string[] B = { "pool_intake_feeds_pump" };
            var rng = new Random(20261206); var bad = new List<string>(); int n = 0;
            for (int i = 0; i < 20000; i++)
            {
                bool on = rng.Next(5) > 0, pump = rng.Next(4) > 0, liq = rng.Next(5) > 0;
                float lift = rng.Next(3) == 0 ? 0f : (float)(rng.NextDouble() * 22);
                double surf = rng.Next(20) == 0 ? double.NaN : -rng.NextDouble() * 25;
                n++;
                bool can = RM_PoolIntakeMath.CanDraw(on, pump, liq, lift, surf);
                bool want = on && pump && liq && lift > 0 && !double.IsNaN(surf) && -surf <= lift + 1e-6;
                string why = RM_PoolIntakeMath.StopReason(on, pump, liq, lift, surf);
                string line = RM_PoolIntakeMath.InspectLine(on, pump, liq, lift, surf);
                if (can != want) bad.Add("seed 20261206 case " + i + ": on=" + on + " pump=" + pump + " liq=" + liq + " lift=" + lift + " surf=" + surf + " draws " + can + " want " + want);
                if ((why == null) != can) bad.Add("case " + i + ": reason " + (why ?? "null") + " while draws=" + can);
                if (string.IsNullOrEmpty(line) || line.StartsWith("Active") != can) bad.Add("case " + i + ": inspect '" + line + "' while draws=" + can);
            }
            Row("L1_INTAKE_RANDOM", B, "random", bad.Count == 0, n, Bad(bad, "seed 20261206, 20000 cases: draws exactly when on, pumped, wet and within lift; a stop always has a reason; the inspect line says Active only when drawing"));
        }

        // ------------------------------------------------------------ bigger_pump_serves_more
        {
            string[] B = { "bigger_pump_serves_more", "pool_intake_feeds_pump" };
            var bad = new List<string>(); int n = 0;
            int small = RM_PumpRate.RateDl(Lane1Data.SmallPumpLevels), station = RM_PumpRate.RateDl(Lane1Data.StationRefurbLevels);
            n++; if (!(station > small)) bad.Add("refurbished station rate " + station + " dL/cycle not above small pump " + small);
            n++; if (!(Lane1Data.StationRefurbLift > RM_PumpRate.SmallPumpLiftMetres)) bad.Add("station lift " + Lane1Data.StationRefurbLift + " not above small " + RM_PumpRate.SmallPumpLiftMetres);
            double deep = -(RM_PumpRate.SmallPumpLiftMetres + Lane1Data.StationRefurbLift) / 2.0;
            n++; if (RM_PumpRate.CanLift(RM_PumpRate.SmallPumpLiftMetres, deep)) bad.Add("small pump lifts from " + deep + " m");
            n++; if (!RM_PumpRate.CanLift(Lane1Data.StationRefurbLift, deep)) bad.Add("station cannot lift from " + deep + " m");
            // outlets kept running: each end takes one notch volume a cycle
            int each = RM_PumpMath.TankUnitsPerLevel;
            int smallEnds = small / each, stationEnds = station / each;
            n++; if (!(stationEnds > smallEnds)) bad.Add("station feeds " + stationEnds + " ends a cycle, small " + smallEnds);
            Row("L1_PUMP_STATION_GAIN", B, "fixed", bad.Count == 0, n, Bad(bad, "shipped defs: refurbished station " + station + " dL/cycle, lift " + Lane1Data.StationRefurbLift + " m vs small pump " + small + " dL/cycle, lift " + RM_PumpRate.SmallPumpLiftMetres + " m; a pool at " + deep + " m: station lifts, small does not; ends served a cycle " + stationEnds + " vs " + smallEnds));
        }
        {
            string[] B = { "bigger_pump_serves_more" };
            var rng = new Random(612); var bad = new List<string>(); int n = 0;
            for (int i = 0; i < 5000; i++)
            {
                var l = new RM_PumpLedger(); int rate = (1 + rng.Next(16)) * 1000; l.Open(1, rate);
                int need = 1 + rng.Next(rate);             // a pulse the pump could pay (need <= rate)
                l.Reserve(need);                            // the due head holds it
                // other ends take all they can
                int guard = 0;
                while (l.FlowRoom > 0 && guard++ < 50) l.TakeFlow(Math.Min(l.FlowRoom, 1 + rng.Next(3000)));
                int before = l.Spent;
                bool paid = RM_PumpRate.PayPulse(new List<RM_PumpLedger> { l }, need);
                n++;
                if (!paid) bad.Add("seed 612 case " + i + ": rate " + rate + " reserved " + need + " for a due head, ends took the rest, then the pulse was refused");
                else if (l.Spent - before != need) bad.Add("case " + i + ": pulse of " + need + " charged " + (l.Spent - before));
                if (l.Spent > rate) bad.Add("case " + i + ": spent " + l.Spent + " over rate " + rate);
            }
            Row("L1_PUMP_DUE_HEAD_FIRST", B, "random", bad.Count == 0, n, Bad(bad, "seed 612, 5000 cases: a due sprinkler's reserved pulse is still paid in full after every other end took all it could; the charge equals the pulse; the rate is never overspent"));
        }

        // ------------------------------------------------------------ set_liquid_per_tank_and_outlet
        {
            string[] B = { "set_liquid_per_tank_and_outlet" };
            var bad = new List<string>(); int n = 0;
            void E(string what, object got, object want) { n++; if (!Equals(got, want)) bad.Add(what + ": " + (got ?? "null") + " want " + (want ?? "null")); }
            E("water tank refuses fuel", RM_LiquidPickerMath.TankAccepts(W, null, 0, F), false);
            E("water tank takes water", RM_LiquidPickerMath.TankAccepts(W, null, 0, W), true);
            E("unset empty adopts first fill", RM_LiquidPickerMath.TankAccepts(null, null, 0, T), true);
            E("unset tank holding tar refuses water", RM_LiquidPickerMath.TankAccepts(null, T, 50, W), false);
            E("empty tank may be set or cleared", RM_LiquidPickerMath.CanChangeTankChoice(0), true);
            E("stocked tank keeps its choice", RM_LiquidPickerMath.CanChangeTankChoice(10), false);
            var stock = new Dictionary<string, int> { { W, 500 }, { F, 0 } };
            E("fuel outlet with no fuel waits (never water)", RM_LiquidPickerMath.ResolveOutletLiquid(true, F, stock, W), null);
            E("water outlet gives water", RM_LiquidPickerMath.ResolveOutletLiquid(true, W, stock, W), W);
            var stock2 = new Dictionary<string, int> { { W, 100 }, { F, 900 } };
            E("water outlet beside more fuel gives water", RM_LiquidPickerMath.ResolveOutletLiquid(true, W, stock2, F), W);
            Row("L1_PICKER_FIXED", B, "fixed", bad.Count == 0, n, Bad(bad, "set tanks keep water and fuel apart; unset empty tank adopts the first fill; only an empty tank changes its choice; a set outlet gives its liquid or waits, never another"));
        }
        {
            string[] B = { "set_liquid_per_tank_and_outlet" };
            var rng = new Random(33); var bad = new List<string>(); int n = 0;
            string[] L = { W, F, T, "RM_Liquid_Brine" };
            for (int i = 0; i < 20000; i++)
            {
                var stock = new Dictionary<string, int>();
                foreach (var x in L) if (rng.Next(3) > 0) stock[x] = rng.Next(3) == 0 ? 0 : rng.Next(2000);
                string chosen = L[rng.Next(L.Length)];
                string largest = stock.Count == 0 ? null : stock.OrderByDescending(kv => kv.Value).First().Key;
                int reserve = rng.Next(600); bool allowRes = rng.Next(2) == 0;
                string got = RM_LiquidPickerMath.ResolveOutletLiquid(true, chosen, stock, largest, allowRes, reserve);
                n++;
                if (got != null && got != chosen) bad.Add("seed 33 case " + i + ": chose " + chosen + " got " + got);
                int have = stock.TryGetValue(chosen, out int h) ? h : 0;
                int spend = have - ((!allowRes && chosen == W) ? reserve : 0);
                if ((got != null) != (spend > 0)) bad.Add("case " + i + ": chose " + chosen + " spendable " + spend + " got " + (got ?? "null"));
            }
            Row("L1_PICKER_RANDOM", B, "random", bad.Count == 0, n, Bad(bad, "seed 33, 20000 cases: a set outlet returns its chosen liquid exactly when spendable stock (after the drinking reserve) is positive, else waits; never another liquid"));
        }
        {
            // A fountain is never fed a fuel that the player did not choose: what does the shared outlet rule give an end whose
            // choice is unset, on a network whose largest stock is fuel? The kernel's answer is the largest stock.
            string[] B = { "set_liquid_per_tank_and_outlet", "fountain_runs_and_returns" };
            var stock = new Dictionary<string, int> { { W, 100 }, { F, 900 } };
            // lane 2 (after the fixes): settled by reading Building_RM_Fountain: it takes its fallback from FountainFallback.
            // The caller's composite, as it calls it: unset or picker off, a fountain never gets an unchosen fuel.
            Func<string, bool> fuel = x => x == F || x == T;
            var bad = new List<string>(); int n = 0;
            foreach (bool pickerOn in new[] { true, false })
                foreach (string chosen in new[] { null, W, F })
                {
                    string got = RM_LiquidPickerMath.ResolveOutletLiquid(pickerOn, chosen, stock, RM_LiquidPickerMath.FountainFallback(stock, chosen, fuel));
                    n++; if (got != null && fuel(got) && got != chosen) bad.Add("picker " + pickerOn + ", chose " + (chosen ?? "nothing") + ": fed " + got);
                }
            n++; if (!Lane1Data.FountainUsesFountainFallback) bad.Add("Building_RM_Fountain does not take its fallback from FountainFallback");
            Row("L1_PICKER_UNSET_FOUNTAIN", B, "fixed", bad.Count == 0, n, Bad(bad, "unset or picker off, a fountain on a fuel-heavy network gets water or waits, never an unchosen fuel; a fountain set to fuel gets fuel; the caller takes its fallback from FountainFallback"));
        }

        // ------------------------------------------------------------ monitor_opens_network_panel
        {
            string[] B = { "monitor_opens_network_panel" };
            var bad = new List<string>(); int n = 0;
            var eps = new List<RM_LiquidPickerMath.PanelEndpoint> {
                new RM_LiquidPickerMath.PanelEndpoint { Id = 1, Kind = "Tank", ChosenLiquid = W, StoredLiquid = W, StoredUnits = 300, Capacity = 1000, InFlowPerDay = 50 },
                new RM_LiquidPickerMath.PanelEndpoint { Id = 2, Kind = "Tank", ChosenLiquid = F, StoredLiquid = F, StoredUnits = 700, Capacity = 1000 },
                new RM_LiquidPickerMath.PanelEndpoint { Id = 3, Kind = "Tank", StoredLiquid = W, StoredUnits = 200, Capacity = 1000 },
                new RM_LiquidPickerMath.PanelEndpoint { Id = 4, Kind = "Sprinkler", ChosenLiquid = W, OutFlowPerDay = 40 },
                new RM_LiquidPickerMath.PanelEndpoint { Id = 5, Kind = "Fountain", ChosenLiquid = F, OutFlowPerDay = 30 },
            };
            n++; if (RM_LiquidPickerMath.BuildPanelModel(true, false, eps) != null) bad.Add("panel opens with no monitor");
            n++; if (RM_LiquidPickerMath.BuildPanelModel(false, true, eps) != null) bad.Add("panel opens with the monitor switch off");
            var m = RM_LiquidPickerMath.BuildPanelModel(true, true, eps);
            n++; if (m == null) bad.Add("panel does not open with a monitor");
            else
            {
                n++; if (!(m.StockByLiquid.TryGetValue(W, out int sw) && sw == 500)) bad.Add("water stock " + sw + " want 500");
                n++; if (!(m.StockByLiquid.TryGetValue(F, out int sf) && sf == 700)) bad.Add("fuel stock " + sf + " want 700");
                n++; if (m.Endpoints.Count != 5) bad.Add("ends listed " + m.Endpoints.Count);
                n++; if (!(m.OutFlowByLiquid.TryGetValue(F, out int of) && of == 30)) bad.Add("fuel out " + of);
                n++; if (!(m.InFlowByLiquid.TryGetValue(W, out int iw) && iw == 50)) bad.Add("water in " + iw);
                n++; if (!RM_LiquidPickerMath.TrySetEndpointChoice(m.Endpoints, 4, F) || m.Endpoints.First(e => e.Id == 4).ChosenLiquid != F) bad.Add("sprinkler choice not changed from the panel");
                n++; if (RM_LiquidPickerMath.TrySetEndpointChoice(m.Endpoints, 2, W)) bad.Add("stocked tank's choice changed from the panel");
            }
            Row("L1_PANEL_FIXED", B, "fixed", bad.Count == 0, n, Bad(bad, "no monitor or switch off: no panel; with a monitor: stock per liquid sums the tanks (water 500, fuel 700), flows by liquid, every end listed, an end's choice changes there, a stocked tank's does not"));
        }

        // ------------------------------------------------------------ tank_side_shows_fill_and_liquid
        {
            string[] B = { "tank_side_shows_fill_and_liquid" };
            var bad = new List<string>(); int n = 0;
            foreach (var look in new[] { "Scrapper", "Industrial" }) { n++; if (RM_TankGaugeMath.KindForLook(look) != TankGaugeKind.SightGlass) bad.Add(look + " not a sight glass"); }
            foreach (var look in new[] { "Modern", "Futuristic" }) { n++; if (RM_TankGaugeMath.KindForLook(look) != TankGaugeKind.InsetWindow) bad.Add(look + " not an inset window"); }
            var rng = new Random(77);
            foreach (var look in new[] { "Scrapper", "Industrial", "Modern", "Futuristic" })
            {
                int cap = 1000 + rng.Next(50000); float prev = -1f;
                float r = (float)rng.NextDouble(), g = (float)rng.NextDouble(), b = (float)rng.NextDouble();
                for (int u = 0; u <= cap; u += Math.Max(1, cap / 97))
                {
                    var q = RM_TankGaugeMath.Compute(true, look, u, cap, r, g, b, 1f); n++;
                    if (!q.Visible) bad.Add(look + " hidden at " + u);
                    if (q.FillHeight < prev - 1e-6) bad.Add(look + " fill fell from " + prev + " to " + q.FillHeight + " at " + u + "/" + cap);
                    if (q.FillHeight > q.FrameHeight + 1e-6) bad.Add(look + " fill above frame at " + u);
                    if (u > 0 && (q.R != r || q.G != g || q.B != b)) bad.Add(look + " colour not the liquid's at " + u);
                    prev = q.FillHeight;
                }
                var e = RM_TankGaugeMath.Compute(true, look, 0, cap, r, g, b, 1f); var f = RM_TankGaugeMath.Compute(true, look, cap, cap, r, g, b, 1f);
                n += 2; if (e.FillHeight != 0f) bad.Add(look + " empty shows " + e.FillHeight); if (Math.Abs(f.FillHeight - f.FrameHeight) > 1e-6) bad.Add(look + " full shows " + f.FillHeight + " of " + f.FrameHeight);
                var half = RM_TankGaugeMath.Compute(true, look, cap / 2, cap, r, g, b, 1f);
                n++; if (!(half.FillHeight > 0 && half.FillHeight < f.FillHeight)) bad.Add(look + " half not between empty and full");
            }
            Row("L1_TANK_GAUGE_SWEEP", B, "sweep", bad.Count == 0, n, Bad(bad, "seed 77: Scrapper and Industrial sight glass, Modern and Futuristic inset window; drawn fill rises with stock from 0 (empty) to the frame (full), half between; colour is the liquid's"));
        }

        // ------------------------------------------------------------ fountain_runs_and_returns
        {
            string[] B = { "fountain_runs_and_returns" };
            var bad = new List<string>(); int n = 0;
            foreach (FountainDesign d in Enum.GetValues(typeof(FountainDesign)))
                for (float mh = 0.1f; mh <= 3.0f; mh += 0.1f)
                {
                    float prev = 0f; bool capped = false;
                    for (float s = 0.01f; s <= 6f; s += 0.01f)
                    {
                        float h = RM_FountainLoopMath.JetHeightForSupply(d, s, mh, false); n++;
                        if (h > mh + 1e-6) bad.Add(d + " head " + mh + " supply " + s + ": jet " + h + " above the set head");
                        if (h < prev - 1e-6) bad.Add(d + " head " + mh + " supply " + s + ": jet fell " + prev + " -> " + h);
                        if (!capped && h <= prev && h < mh - 1e-6) bad.Add(d + " head " + mh + " supply " + s + ": jet did not rise below the cap");
                        if (h >= mh - 1e-6) capped = true;
                        prev = h;
                    }
                    n++; if (RM_FountainLoopMath.JetHeightForSupply(d, 2f, mh, true) != 0f) bad.Add(d + " frozen jet not 0");
                }
            Row("L1_FOUNTAIN_JET_SWEEP", B, "sweep", bad.Count == 0, n, Bad(bad, "3 designs x set head 0.1..3.0 cells x supply 0.01..6: the jet rises strictly with supply until it reaches the set head and never passes it; frozen: no jet"));
        }
        {
            string[] B = { "fountain_runs_and_returns" };
            var rng = new Random(4242); var bad = new List<string>(); int n = 0;
            for (int i = 0; i < 3000; i++)
            {
                var st = new RM_FountainLoopMath.FountainState { SourceTankDl = rng.Next(200000), BasinCapacityDl = rng.Next(1, 20000), BasinDl = 0 };
                long total0 = st.TotalAccountedDl; bool ditch = rng.Next(2) == 0;
                for (int c = 0; c < 60; c++)
                {
                    RM_FountainLoopMath.StepCycle(ref st, (FountainDesign)rng.Next(3), rng.Next(3000), rng.Next(3000), 0.2f + (float)rng.NextDouble() * 2, (float)(rng.NextDouble() * 40 - 10), 0f, ditch);
                    n++;
                    if (st.TotalAccountedDl != total0) { bad.Add("seed 4242 case " + i + " cycle " + c + ": total " + st.TotalAccountedDl + " != " + total0); break; }
                    if (st.BasinDl > st.BasinCapacityDl) { bad.Add("case " + i + ": basin over capacity"); break; }
                    if (ditch && st.SpilledDl != 0) { bad.Add("case " + i + ": lost " + st.SpilledDl + " with a ditch return"); break; }
                    if (st.SourceTankDl < 0 || st.DitchDl < 0) { bad.Add("case " + i + ": negative stock"); break; }
                }
            }
            Row("L1_FOUNTAIN_CONSERVE", B, "random", bad.Count == 0, n, Bad(bad, "seed 4242, 3000 fountains x 60 cycles (random offer, return cap, head, temperature): no liquid made; with a ditch and intake nothing is lost; without one only the notch spill leaves; the basin never overfills"));
        }

        // ------------------------------------------------------------ fountain_liquid_reads_by_motion
        {
            string[] B = { "fountain_liquid_reads_by_motion" };
            var bad = new List<string>(); int n = 0;
            var w = RM_FountainLookMath.ProfileForLiquid(W); var f = RM_FountainLookMath.ProfileForLiquid(F); var t = RM_FountainLookMath.ProfileForLiquid(T);
            var mu = RM_FountainLookMath.ProfileForLiquid("RM_Liquid_SlimeGreen");
            n++; if (w.Kind != FountainMotionKind.WaterArc) bad.Add("water not an arc");
            n++; if (!(f.RibbonWidthScale < w.RibbonWidthScale && f.RelativeDensity < w.RelativeDensity)) bad.Add("chemfuel not thinner and lighter than water");
            n++; if (!(mu.Kind == FountainMotionKind.MucusClumpSplatter && mu.DropSizeScale > w.DropSizeScale)) bad.Add("slime/mucus not in clumps");
            n++; if (!(t.Kind == FountainMotionKind.TarOozeSputter && t.Viscosity > mu.Viscosity && t.Viscosity > w.Viscosity)) bad.Add("tar not the oozing one");
            var kinds = new HashSet<FountainMotionKind> { w.Kind, f.Kind, mu.Kind, t.Kind }; n++; if (kinds.Count != 4) bad.Add("four liquids share a motion");
            var map = new List<string>();
            foreach (var d in Lane1Data.LiquidDefs) { var p = RM_FountainLookMath.ProfileForLiquid(d); map.Add(d.Replace("RM_Liquid_", "") + "=" + p.Kind); n++;
                bool tarName = d.EndsWith("_Tar"); if (tarName != (p.Kind == FountainMotionKind.TarOozeSputter)) bad.Add(d + " reads as " + p.Kind); }
            n++; if (RM_FountainLookMath.ResolveRenderMode(true, true, 1f, -5f, 0f) != FountainRenderMode.FrozenIce) bad.Add("fed water at -5 C not frozen");
            n++; if (RM_FountainLookMath.ResolveRenderMode(true, false, 1f, 20f, 0f) != FountainRenderMode.PaintedFallback) bad.Add("motion off not painted");
            n++; if (RM_FountainLookMath.ResolveRenderMode(true, true, 1f, 20f, 0f) != FountainRenderMode.AnimatedMotion) bad.Add("motion on not animated");
            n++; if (RM_FountainLookMath.ResolveRenderMode(true, true, 1f, -20f, f.FreezePointC) != FountainRenderMode.AnimatedMotion) bad.Add("chemfuel at -20 frozen");
            for (int k = -500; k < 500; k += 7) { n++; if (RM_FountainLookMath.FramePhase(k) != RM_FountainLookMath.FramePhase(k + 600)) bad.Add("phase not periodic at " + k); }
            Row("L1_FOUNTAIN_LOOK_FIXED", B, "fixed", bad.Count == 0, n, Bad(bad, "water arcs; chemfuel thinner and lighter; slime in clumps; tar oozes; four motions distinct; frozen at its freezing point; motion off paints; phase periodic. Every shipped liquid: " + string.Join(" ", map)));
        }
        {
            // composite: does the frozen look survive the loop? A frozen StepCycle draws nothing; if the caller feeds the look the
            // cycle's supply, the look reads Dry, not FrozenIce.
            string[] B = { "fountain_liquid_reads_by_motion" };
            var st = new RM_FountainLoopMath.FountainState { SourceTankDl = 50000, BasinCapacityDl = 5000 };
            long before = st.SourceTankDl;
            RM_FountainLoopMath.StepCycle(ref st, FountainDesign.TieredBowl, 1000, 1000, 1f, -10f, 0f, true);
            float supplyAfterFrozenCycle = (before - st.SourceTankDl) / 1000f;
            // lane 2 (after the fixes): settled by reading Building_RM_Fountain: the look reads LookSupplyRatio of the cycle.
            float lookRatio = RM_FountainLoopMath.LookSupplyRatio(st.Frozen, before - st.SourceTankDl, Math.Min(1000L, before));
            var mode = RM_FountainLookMath.ResolveRenderMode(true, true, lookRatio, -10f, 0f);
            bool ok = mode == FountainRenderMode.FrozenIce && Lane1Data.FountainLookUsesLookSupplyRatio;
            Row("L1_FOUNTAIN_FROZEN_COMPOSITE", B, "fixed", ok, 2,
                "a frozen cycle draws " + (before - st.SourceTankDl) + " dL; the look as the caller feeds it reads " + mode + "; caller uses LookSupplyRatio: " + Lane1Data.FountainLookUsesLookSupplyRatio
                + (ok ? "" : ". Would pass: a fed fountain at freezing reads FrozenIce"));
        }

        // ------------------------------------------------------------ rain_fills_open_moat_and_tank
        {
            string[] B = { "rain_fills_open_moat_and_tank" };
            var bad = new List<string>(); int n = 0;
            void E(string what, bool ok) { n++; if (!ok) bad.Add(what); }
            E("heavy rain fills a moat", RM_RainCollectMath.CollectLitresExact(true, false, 1f, "RainyThunderstorm", 2500, 10) > 0);
            E("ordinary rain adds nothing", RM_RainCollectMath.CollectLitresExact(true, false, 0.5f, "Rain", 2500, 10) == 0);
            E("black rain fills at its own low rate", RM_RainCollectMath.CollectLitresExact(true, false, 0.3f, "BlackRain", 2500, 10) > 0);
            E("roof keeps rain out", RM_RainCollectMath.CollectLitresExact(true, true, 1f, "Rain", 2500, 10) == 0);
            E("switch off: nothing", RM_RainCollectMath.CollectLitresExact(false, false, 1f, "Rain", 2500, 10) == 0);
            E("water tank takes rain", RM_RainCollectMath.TankAcceptsRain(true, false, null, W));
            E("unset empty tank takes rain", RM_RainCollectMath.TankAcceptsRain(true, false, null, null));
            E("fuel-set tank takes no rain", !RM_RainCollectMath.TankAcceptsRain(true, false, null, F));
            E("tank holding fuel takes no rain", !RM_RainCollectMath.TankAcceptsRain(true, false, F, null));
            E("roofed tank takes no rain", !RM_RainCollectMath.TankAcceptsRain(true, true, null, W));
            double rem = 0; E("fuel tank FillTankUnits 0", RM_RainCollectMath.FillTankUnits(true, false, null, F, 0, 1000, ref rem, 1f, "Rain", 60000, 4) == 0);
            Row("L1_RAIN_FIXED", B, "fixed", bad.Count == 0, n, Bad(bad, "heavy and black rain fill; ordinary rain, a roof or the switch off add nothing; water or unset tanks take rain, fuel-set or fuel-holding tanks do not"));
        }
        {
            string[] B = { "rain_fills_open_moat_and_tank" };
            var rng = new Random(9001); var bad = new List<string>(); int n = 0;
            for (int i = 0; i < 20000; i++)
            {
                double cap = rng.Next(1, 100000), cur = rng.NextDouble() * cap * 1.1, inc = rng.NextDouble() * 50000 - 1000;
                double got = RM_RainCollectMath.FillCutExact(cur, cap, inc, out double sp); n++;
                if (got > Math.Max(cap, cur) + 1e-9) bad.Add("seed 9001 case " + i + ": cut over the brim");
                if (inc > 0 && Math.Abs(got + sp - (cur + inc)) > 1e-6) bad.Add("case " + i + ": in " + (cur + inc) + " out " + (got + sp));
            }
            Row("L1_RAIN_CUT_CONSERVE", B, "random", bad.Count == 0, n, Bad(bad, "seed 9001, 20000 cases: a cut fills to the last space before it spills, never past it; what arrives = what stays + what spills"));
        }
        {
            // A tank fills "up to the last space before it spills": rain that falls on a full tank spills. It must not be banked and
            // poured into the tank later. Case: a 1-cell tank, 1 dL of room, a day of heavy rain, then the tank is emptied and one
            // tick of the same rain falls (1 tick of rain on 1 cell = 2000 L/day / 60000 = 0.33 dL).
            string[] B = { "rain_fills_open_moat_and_tank" };
            double rem = 0; int cap = 100;
            int day = RM_RainCollectMath.FillTankUnits(true, false, null, W, cap - 1, cap, ref rem, 1f, "Rain", 60000, 1);
            double banked = rem;
            int oneTick = RM_RainCollectMath.FillTankUnits(true, false, null, W, 0, cap, ref rem, 1f, "Rain", 1, 1);
            double oneTickRain = RM_RainCollectMath.CollectLitresExact(true, false, 1f, "Rain", 1, 1) * RM_RainCollectMath.DlPerLitre;
            bool ok = oneTick <= Math.Ceiling(oneTickRain) && banked < 1.0;
            Row("L1_RAIN_TANK_NO_BANK", B, "fixed", ok, 2,
                ok ? "the rain a full tank could not hold spilled; one tick of rain into the emptied tank added " + oneTick + " dL"
                   : "tank (cap " + cap + " dL, 1 dL of room) under a day of heavy rain took " + day + " dL and kept " + banked.ToString("0") + " dL of spilled rain in its remainder; emptied, one tick of rain (" + oneTickRain.ToString("0.00") + " dL) then added " + oneTick + " dL. Shrunk form: FillTankUnits(cur 99, cap 100, rem 0, rate 1, 60000 ticks, 1 cell) then FillTankUnits(cur 0, cap 100, rem carried, 1 tick). Would pass: after a capped take the remainder keeps only its fraction below 1 dL (the excess spills), so one tick adds at most ceil(" + oneTickRain.ToString("0.00") + ") dL.");
        }

        // ------------------------------------------------------------ buried_pipe_shows_and_exposes
        {
            string[] B = { "buried_pipe_shows_and_exposes" };
            var bad = new List<string>(); int n = 0; int Bn = RM_BuriedPipeMath.BuryNotches;
            n++; if (!(Lane1Data.BuriedPipeWork > Lane1Data.SurfacePipeWork)) bad.Add("buried pipe work " + Lane1Data.BuriedPipeWork + " not above a surface pipe's " + Lane1Data.SurfacePipeWork);
            n++; if (Lane1Data.BuriedPipeWork != RM_BuriedPipeMath.WorkToBuild) bad.Add("def work " + Lane1Data.BuriedPipeWork + " != kernel " + RM_BuriedPipeMath.WorkToBuild);
            for (int d = 0; d <= 40; d++)
            {
                n++;
                bool seen = RM_BuriedPipeMath.Seen(d, Bn, true);
                if (seen != (d >= Bn)) bad.Add("dug " + d + " seen " + seen);
                if (RM_BuriedPipeMath.Height(d, Bn) < d) bad.Add("pipe above the cut floor at " + d);
                if (d >= Bn && RM_BuriedPipeMath.Height(d, Bn) != d) bad.Add("seen pipe not on the floor at " + d);
                if (!RM_BuriedPipeMath.Seen(d, Bn, false)) bad.Add("switch off hides a pipe at " + d);
                for (int e = 0; e <= 40; e += 3) { n++; if (RM_BuriedPipeMath.Redraw(d, e, Bn, true) != (RM_BuriedPipeMath.Seen(d, Bn, true) != RM_BuriedPipeMath.Seen(e, Bn, true))) bad.Add("redraw " + d + "->" + e); }
            }
            var cells = Enumerable.Range(0, 10).Select(i => new KeyValuePair<int, int>(i, i)).ToList();
            var hid = RM_BuriedPipeMath.ViewCells(cells, Bn, true).ToList();
            n++; if (!hid.SequenceEqual(cells.Where(c => c.Value < Bn).Select(c => c.Key))) bad.Add("pipe view hidden list " + string.Join(",", hid));
            n++; if (RM_BuriedPipeMath.ViewCells(cells, Bn, false).Any()) bad.Add("switch off: view lists hidden pipes");
            n++; if (RM_BuriedPipeMath.PlacementRefusal(LineSurface.Deck, false, null) == null) bad.Add("buried pipe in a deck allowed");
            n++; if (RM_BuriedPipeMath.PlacementRefusal(LineSurface.Cover, false, null) == null) bad.Add("buried pipe under a cover allowed");
            n++; if (RM_BuriedPipeMath.PlacementRefusal(LineSurface.SolidGround, false, null) != null) bad.Add("buried pipe in soil refused");
            n++; if (RM_BuriedPipeMath.PlacementRefusal(LineSurface.SolidGround, true, null) == null) bad.Add("buried pipe in open water allowed");
            Row("L1_BURIED_PIPE_FIXED", B, "fixed", bad.Count == 0, n, Bad(bad, "def work " + Lane1Data.BuriedPipeWork + " > surface " + Lane1Data.SurfacePipeWork + "; at every dug depth 0..40 the pipe is hidden above its bury depth, seen on the cut floor at or below it, never above the floor; redraw only on the flip; the pipe view lists exactly the hidden ones; switch off shows all; deck, cover and open water refused"));
        }

        // ------------------------------------------------------------ swale_soaks_and_enriches
        {
            string[] B = { "swale_soaks_and_enriches" };
            var rng = new Random(515); var bad = new List<string>(); int n = 0;
            for (int i = 0; i < 2000; i++) { float p = (float)(rng.NextDouble() * 50); n++; if (!(RM_SwaleFloorMath.SoakCmPerDay(true, p) > RM_SwaleFloorMath.SoakCmPerDay(false, p))) bad.Add("seed 515: swale not faster at plain " + p); }
            float prog = 0; n++; if (RM_SwaleFloorMath.StepEnrichment(true, false, 1f, 600000, 60000, ref prog) != 0) bad.Add("dry swale enriched");
            prog = 0; n++; if (RM_SwaleFloorMath.StepEnrichment(false, true, 1f, 600000, 60000, ref prog) != 0) bad.Add("switched-off swale enriched");
            prog = 0; int steps = 0; for (int k = 0; k < 100; k++) steps += RM_SwaleFloorMath.StepEnrichment(true, true, 1f, 6000, 60000, ref prog);
            n++; if (steps != 10) bad.Add("fed 600000 ticks in 100 parts gave " + steps + " steps, want 10");
            int rung = 0, guard = 0; while (guard++ < 10) { int nx = RM_SwaleFloorMath.NextFertilityRung(rung, RM_SwaleFloorMath.DefaultLadder.Length); if (nx < 0) break; n++; if (nx != rung + 1) bad.Add("rung skip"); rung = nx; }
            n++; if (rung != RM_SwaleFloorMath.DefaultLadder.Length - 1) bad.Add("ladder stopped at " + rung);
            n++; if (!Lane1Data.SwaleIsTerrain) bad.Add("RM_Swale is not a TerrainDef in the shipped defs");
            n++; if (Lane1Data.SwaleIsThing) bad.Add("RM_Swale is still a ThingDef building in the shipped defs");
            Row("L1_SWALE", B, "random", bad.Count == 0, n, Bad(bad, "seed 515: a swale soaks faster than the ground beside it at every rate; enriches only while fed and on; progress kept across calls; the ladder Sand->Soil->SoilRich climbs one rung at a time and stops at the top; RM_Swale ships as a TerrainDef, not a building"));
        }

        // ------------------------------------------------------------ water_reaches_shut_sluice_face
        {
            string[] B = { "water_reaches_shut_sluice_face" };
            var bad = new List<string>(); int n = 0;
            for (int rot = 0; rot < 4; rot++)
                foreach (var (lo, hi) in new[] { (3, 0), (0, 3), (5, 0), (0, 1) })
                    foreach (int self in new[] { 0, 2 })
                    {
                        n++;
                        bool draws = RM_SluiceFaceMath.SluiceWetReach(rot, self, lo, hi, out int note, out bool half, out float x0, out float x1, out float z0, out float z1);
                        if (!draws || note <= 0) { bad.Add("rot " + rot + " lo " + lo + " hi " + hi + " self " + self + ": no water drawn"); continue; }
                        bool side = rot == 1 || rot == 3; bool loWet = lo > 0;
                        float a0 = side ? x0 : z0, a1 = side ? x1 : z1;
                        // wet side reaches the panel at 0.5 and its own outer edge
                        if (loWet && !(Math.Abs(a0) < 1e-6 && Math.Abs(a1 - 0.5f) < 1e-6)) bad.Add("rot " + rot + " lo wet: window " + a0 + ".." + a1);
                        if (!loWet && !(Math.Abs(a0 - 0.5f) < 1e-6 && Math.Abs(a1 - 1f) < 1e-6)) bad.Add("rot " + rot + " hi wet: window " + a0 + ".." + a1);
                        float o0 = side ? z0 : x0, o1 = side ? z1 : x1;
                        if (!(o0 == 0f && o1 == 1f)) bad.Add("rot " + rot + ": window does not span the panel's length");
                    }
            n++; if (RM_SluiceFaceMath.SluiceWetReach(0, 0, 0, 0, out _, out _, out _, out _, out _, out _)) bad.Add("dry both sides draws water");
            Row("L1_SLUICE_FACE", B, "fixed", bad.Count == 0, n, Bad(bad, "4 gate turns x wet side x sealed or wet gate cell: the water's window runs from its own edge to the panel at 0.5 across the panel's whole length; dry both sides: nothing"));
        }

        // ------------------------------------------------------------ hidden_body_shows_still_sign
        {
            string[] B = { "hidden_body_shows_still_sign" };
            var bad = new List<string>(); int n = 0;
            foreach (bool human in new[] { true, false })
            {
                n++; if (RM_UnderLiquidSignMath.Choose(true, true, human, 0f) != UnderLiquidSignKind.StillBody) bad.Add((human ? "person" : "animal") + " body under tar: no still sign");
                n++; if (RM_UnderLiquidSignMath.Choose(true, false, human, 0f) != UnderLiquidSignKind.LivingBubbles) bad.Add((human ? "person" : "animal") + " alive under tar: no living sign");
                n++; if (RM_UnderLiquidSignMath.Choose(true, true, human, 0.8f) != UnderLiquidSignKind.None) bad.Add("clear water shows a sign");
            }
            n++; if (UnderLiquidSignKind.StillBody == UnderLiquidSignKind.LivingBubbles) bad.Add("signs equal");
            for (float bs = 0.05f; bs < 6f; bs += 0.05f) { n++; float s = RM_UnderLiquidSignMath.StillSignScale(bs); if (!(s >= 0.65f && s <= 1.45f)) bad.Add("scale " + s + " at body " + bs); }
            n++; if (!Lane1Data.StillSignTextureExists) bad.Add("still-sign texture " + RM_UnderLiquidSignMath.StillSignTexPath + " not shipped");
            Row("L1_UNDER_LIQUID_SIGN", B, "fixed", bad.Count == 0, n, Bad(bad, "person and animal bodies under opaque liquid: the still sign; living pawns: their own different sign; clear liquid: none; scale bounded for every body size; the still-sign texture ships"));
        }

        // ------------------------------------------------------------ steel_bridge_pawn_planted
        {
            string[] B = { "steel_bridge_pawn_planted" };
            var bad = new List<string>(); int n = 0;
            float pawn = 10f;
            n++; if (!(RM_RailingLayerMath.AltitudeForEdge(2, 5f, pawn) > pawn)) bad.Add("near (south) railing not over the pawn");
            foreach (int e in new[] { 0, 1, 3 }) { n++; if (!(RM_RailingLayerMath.AltitudeForEdge(e, 12f, pawn) < pawn)) bad.Add("far railing edge " + e + " over the pawn"); }
            for (float dw = 0.2f; dw <= 3f; dw += 0.1f)
            {
                n++; float off = RM_RailingLayerMath.PawnDeckOffsetZ(dw); if (!(off >= 0 && off <= dw / 2)) bad.Add("pawn offset " + off + " leaves a deck " + dw + " wide");
                n++; float fz = RM_RailingLayerMath.RailingFootZ(0f, dw, 2); float half = Math.Max(0.2f, Math.Min(1.0f, dw)) * 0.5f;
                if (Math.Abs(fz + Math.Min(half, dw / 2)) > 1e-4 && dw <= 1f) bad.Add("south railing foot " + fz + " not on the deck edge of a deck " + dw + " wide");
            }
            float bc = 0.1f;
            float sc = RM_RailingLayerMath.CableThicknessForLook("Scrapper", bc), ind = RM_RailingLayerMath.CableThicknessForLook("Industrial", bc),
                  fu = RM_RailingLayerMath.CableThicknessForLook("Futuristic", bc), mo = RM_RailingLayerMath.CableThicknessForLook("Modern", bc);
            n++; if (!(sc < mo && ind < mo)) bad.Add("Scrapper/Industrial not thinner than Modern");
            n++; if (!(fu < sc && fu < ind)) bad.Add("Futuristic not the finest");
            n++; if (mo != bc) bad.Add("Modern changed");
            Row("L1_RAILING_LAYER", B, "fixed", bad.Count == 0, n, Bad(bad, "near (south) railing over the pawn, the others under; the pawn's deck offset stays on every deck 0.2..3 wide; the south railing foot sits on the deck edge; cables: Scrapper, Industrial thinner than Modern, Futuristic finest, Modern unchanged"));
        }

        // ------------------------------------------------------------ works_on_approved_footprints
        {
            string[] B = { "works_on_approved_footprints" };
            var bad = new List<string>(); int n = 0;
            foreach (var spec in RM_WorksFootprintMath.ApprovedSpecs)
                for (int rot = 0; rot < 4; rot++)
                {
                    n++;
                    bool fits = RM_WorksFootprintMath.CanRestoreOver(10, 10, rot, 10, 10, rot, spec.Rotatable);
                    if (!fits) bad.Add(spec.BaseName + " rot " + rot + ": rebuild on its own cells refused");
                    RM_WorksFootprintMath.OccupiedMin(10, 10, spec.Width, spec.Height, rot, out int mx, out int mz, out int w, out int h);
                    if (w * h != spec.Width * spec.Height) bad.Add(spec.BaseName + " rot " + rot + ": area changed");
                    n++; if (RM_WorksFootprintMath.CanRestoreOver(10, 10, rot, 11, 10, rot, spec.Rotatable)) bad.Add(spec.BaseName + ": rebuild one cell off allowed");
                }
            Row("L1_WORKS_REBUILD", B, "fixed", bad.Count == 0, n, Bad(bad, "each of the four works rebuilds on its own cells at every facing, never one cell off; turning keeps its area"));
        }

        Console.Out.Flush();
        return fails == 0 ? 0 : 1;
    }
}
