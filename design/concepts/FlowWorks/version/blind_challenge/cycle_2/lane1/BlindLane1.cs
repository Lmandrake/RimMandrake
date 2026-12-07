// FlowWorks 0.2.0 blind challenge, cycle 2, lane 1 (judge-1796608921). Written from the bars alone (record.json
// inventory text), the shipped settings and the defs, against the Verse-free kernels:
//   RM_FountainLoopMath, RM_FountainLookMath, RM_LiquidPickerMath, RM_RainCollectMath, RM_PoolIntakeMath,
//   RM_PumpRate (+ RM_PumpMath, RM_Volume, which it reads).
// One JSON row per line on stdout. Seeds are fixed and printed in each row.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using RimMandrake.FlowWorks;
using RimMandrake.FlowWorks.Machinery;
using RimMandrake.FlowWorks.Sheet;

public static class BlindLane1
{
	static string J(string s) => "\"" + (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", " ") + "\"";

	static void Row(string id, string[] bars, string kind, bool? pass, int cases, string detail)
	{
		string verdict = pass == null ? "INFO" : (pass.Value ? "PASS" : "FAIL");
		Console.WriteLine("{\"id\": " + J(id) + ", \"bars\": [" + string.Join(", ", bars.Select(J)) + "], \"kind\": " + J(kind)
			+ ", \"verdict\": " + J(verdict) + ", \"cases\": " + cases + ", \"detail\": " + J(detail) + "}");
	}

	static readonly string[] FOUNTAIN = { "fountain_runs_and_returns" };
	static readonly string[] LOOK = { "fountain_liquid_reads_by_motion" };
	static readonly string[] PICK = { "set_liquid_per_tank_and_outlet" };
	static readonly string[] PANEL = { "monitor_opens_network_panel" };
	static readonly string[] RAIN = { "rain_fills_open_moat_and_tank" };
	static readonly string[] INTAKE = { "pool_intake_feeds_pump" };
	static readonly string[] PUMP = { "bigger_pump_serves_more" };

	static readonly FountainDesign[] Designs = { FountainDesign.TieredBowl, FountainDesign.SpoutPillar, FountainDesign.CairnSpring };

	public static int Main(string[] args)
	{
		CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture;
		Fountain();
		Look();
		Picker();
		Panel();
		Rain();
		Intake();
		Pump();
		return 0;
	}

	// ── fountain_runs_and_returns ──────────────────────────────────────────────────────────
	static void Fountain()
	{
		// F_JET_RISES_CAPPED: jet rises with supply, never above the player's maximum head (swept 0..6 cells).
		int cases = 0; string bad = null;
		foreach (var d in Designs)
			for (float head = 0f; head <= 6.001f && bad == null; head += 0.25f)
			{
				float prev = -1f;
				for (int i = 0; i <= 400 && bad == null; i++)
				{
					float s = i * 0.025f; cases++;
					float h = RM_FountainLoopMath.JetHeightForSupply(d, s, head, false);
					if (h > head + 1e-6f) bad = $"{d} supply {s} head {head}: jet {h} above head";
					else if (h < -1e-6f) bad = $"{d} supply {s}: negative jet {h}";
					else if (h + 1e-6f < prev) bad = $"{d} supply {s} head {head}: jet fell {prev} -> {h}";
					else if (s > 0 && head > 0 && prev >= 0 && prev < head - 1e-4f && h <= prev && s > 0.025f) bad = $"{d} supply {s} head {head}: jet did not rise ({prev} -> {h}) while under the head";
					prev = h;
				}
			}
		Row("F_JET_RISES_CAPPED", FOUNTAIN, "sweep", bad == null, cases, bad ?? "3 designs x head 0..6 step 0.25 x supply 0..10 step 0.025: strictly rising under the head, never above it, never negative");

		// F_JET_ZERO_DRY_OR_FROZEN
		bool ok = true; cases = 0;
		foreach (var d in Designs)
		{
			cases += 3;
			ok &= RM_FountainLoopMath.JetHeightForSupply(d, 0f, 3f, false) == 0f;
			ok &= RM_FountainLoopMath.JetHeightForSupply(d, 2f, 3f, true) == 0f;
			ok &= RM_FountainLoopMath.JetHeightForSupply(d, -1f, 3f, false) == 0f;
		}
		Row("F_JET_ZERO_DRY_OR_FROZEN", FOUNTAIN, "fixed", ok, cases, "no supply, negative supply or frozen: no jet");

		// F_CONSERVE_RANDOM: the fountain makes no liquid and loses only what it spills (seeded random loops).
		const int seed = 1796608921;
		var rng = new Random(seed);
		cases = 0; bad = null; string shrunk = null;
		for (int trial = 0; trial < 4000 && bad == null; trial++)
		{
			var st = new RM_FountainLoopMath.FountainState
			{
				SourceTankDl = rng.Next(0, 20000),
				BasinDl = rng.Next(0, 3000),
				DitchDl = rng.Next(0, 2000),
				ReturnTankDl = rng.Next(0, 5000),
				SpilledDl = 0,
				BasinCapacityDl = rng.Next(0, 4000),
			};
			var d = Designs[rng.Next(3)];
			bool ditch = rng.Next(2) == 0;
			long total0 = st.TotalAccountedDl;
			for (int c = 0; c < 60; c++)
			{
				cases++;
				long offer = rng.Next(-200, 3000);
				long retCap = rng.Next(-100, 3000);
				float head = (float)(rng.NextDouble() * 4);
				float amb = (float)(rng.NextDouble() * 30 - 10);
				long spillBefore = st.SpilledDl, srcBefore = st.SourceTankDl;
				var before = st;
				RM_FountainLoopMath.StepCycle(ref st, d, offer, retCap, head, amb, 0f, ditch);
				string where = $"seed {seed} trial {trial} cycle {c} design {d} ditch {ditch} offer {offer} retCap {retCap} amb {amb:0.00} before src {before.SourceTankDl} basin {before.BasinDl}/{before.BasinCapacityDl} ditch {before.DitchDl} ret {before.ReturnTankDl}";
				if (st.TotalAccountedDl != total0) { bad = "volume not conserved: " + where + $" total {total0} -> {st.TotalAccountedDl}"; break; }
				if (st.SourceTankDl < 0 || st.BasinDl < 0 || st.DitchDl < 0 || st.ReturnTankDl < 0 || st.SpilledDl < 0) { bad = "negative store: " + where; break; }
				if (ditch && st.SpilledDl != spillBefore) { bad = "spilled to ground with a ditch return: " + where; break; }
				if (st.JetHeightCells > head + 1e-6f) { bad = "jet above head: " + where; break; }
				if (amb <= 0f && (st.SourceTankDl != before.SourceTankDl || st.BasinDl != before.BasinDl || st.DitchDl != before.DitchDl || st.ReturnTankDl != before.ReturnTankDl)) { bad = "frozen cycle moved liquid: " + where; break; }
				if (st.BasinDl > Math.Max(before.BasinDl, Math.Max(0, st.BasinCapacityDl))) { bad = "basin filled past its capacity: " + where; break; }
				if (srcBefore - st.SourceTankDl > Math.Max(0, offer)) { bad = "drew more than the pump offered: " + where; break; }
			}
		}
		if (bad != null) shrunk = bad;
		Row("F_CONSERVE_RANDOM", FOUNTAIN, "random", bad == null, cases, bad ?? $"seed {seed}: 4000 loops x 60 cycles, total conserved exactly, no negative store, ground spill only without a ditch, frozen moves nothing, basin within capacity, draw within the pump's offer");

		// F_LOOP_RETURNS: with a ditch and an intake that can take it all, the loop returns every drop the basin spills.
		var s2 = new RM_FountainLoopMath.FountainState { SourceTankDl = 10000, BasinCapacityDl = 500 };
		for (int c = 0; c < 50; c++) RM_FountainLoopMath.StepCycle(ref s2, FountainDesign.TieredBowl, 400, 10000, 2f, 20f, 0f, true);
		bool ret = s2.SpilledDl == 0 && s2.DitchDl == 0 && s2.BasinDl == 500 && s2.ReturnTankDl == 10000 - 500 && s2.SourceTankDl == 0;
		Row("F_LOOP_RETURNS", FOUNTAIN, "fixed", ret, 50, $"10000 dL, basin 500, pump 400/cycle, intake 10000: source {s2.SourceTankDl} basin {s2.BasinDl} ditch {s2.DitchDl} returned {s2.ReturnTankDl} spilled {s2.SpilledDl}");

		// F_NO_DITCH_SPILLS: without a ditch the spill is the only loss, and equals what the full basin overflows.
		var s3 = new RM_FountainLoopMath.FountainState { SourceTankDl = 3000, BasinCapacityDl = 1000 };
		for (int c = 0; c < 10; c++) RM_FountainLoopMath.StepCycle(ref s3, FountainDesign.SpoutPillar, 300, 0, 2f, 20f, 0f, false);
		Row("F_NO_DITCH_SPILLS", FOUNTAIN, "fixed", s3.SourceTankDl == 0 && s3.BasinDl == 1000 && s3.SpilledDl == 2000, 10,
			$"3000 dL, basin 1000, 10 cycles of 300: source {s3.SourceTankDl} basin {s3.BasinDl} spilled {s3.SpilledDl}");

		// F_HEAD_SWEEP_DEFAULT: the shipped default maximum head (1.5 cells, Building_RM_Fountain field) caps the strongest supply.
		float maxJet = Designs.Select(d => RM_FountainLoopMath.JetHeightForSupply(d, 20f, 1.5f, false)).Max();
		Row("F_HEAD_SWEEP_DEFAULT", FOUNTAIN, "sweep", maxJet <= 1.5f, 3, $"supply 20x at the default head 1.5: highest jet {maxJet:0.000}");
	}

	// ── fountain_liquid_reads_by_motion ─────────────────────────────────────────────────────
	static void Look()
	{
		var w = RM_FountainLookMath.ProfileForLiquid("RM_Liquid_FreshWater");
		var c = RM_FountainLookMath.ProfileForLiquid("RM_Liquid_Chemfuel");
		var t = RM_FountainLookMath.ProfileForLiquid("RM_Liquid_Tar");
		string[] slimes = { "RM_Liquid_LivingSlime", "RM_Liquid_SlimeGreen", "RM_Liquid_SlimeRed", "RM_Liquid_SlimeWhite", "RM_Liquid_SlimeYellow" };
		bool kinds = w.Kind == FountainMotionKind.WaterArc && c.Kind == FountainMotionKind.ChemfuelFineSpray && t.Kind == FountainMotionKind.TarOozeSputter
			&& slimes.All(s => RM_FountainLookMath.ProfileForLiquid(s).Kind == FountainMotionKind.MucusClumpSplatter);
		Row("L_KIND_PER_LIQUID", LOOK, "fixed", kinds, 3 + slimes.Length, $"water {w.Kind}, chemfuel {c.Kind}, tar {t.Kind}, slimes {string.Join("/", slimes.Select(s => RM_FountainLookMath.ProfileForLiquid(s).Kind))}");

		bool thinLight = c.RibbonWidthScale < w.RibbonWidthScale && c.RelativeDensity < w.RelativeDensity && c.Viscosity < w.Viscosity;
		Row("L_CHEMFUEL_THINNER_LIGHTER", LOOK, "fixed", thinLight, 1, $"chemfuel ribbon {c.RibbonWidthScale} density {c.RelativeDensity} visc {c.Viscosity} vs water {w.RibbonWidthScale}/{w.RelativeDensity}/{w.Viscosity}");

		var m = RM_FountainLookMath.MucusProfile;
		bool clumpsRopes = m.DropSizeScale > w.DropSizeScale && t.DropSizeScale > w.DropSizeScale && t.Viscosity > m.Viscosity && m.Viscosity > w.Viscosity && t.BreakHeightScale < w.BreakHeightScale;
		Row("L_MUCUS_CLUMPS_TAR_ROPES", LOOK, "fixed", clumpsRopes, 1, $"mucus drop {m.DropSizeScale} visc {m.Viscosity}; tar drop {t.DropSizeScale} visc {t.Viscosity} break {t.BreakHeightScale}; water drop {w.DropSizeScale}");

		// L_MODES_SWEEP: switches x supply x temperature for each profile.
		int cases = 0; string bad = null;
		foreach (var p in new[] { w, c, m, t })
			foreach (bool fon in new[] { true, false })
				foreach (bool mot in new[] { true, false })
					foreach (float sup in new[] { 0f, 0.01f, 1f, 4.5f })
						for (float amb = -50f; amb <= 40f; amb += 2.5f)
						{
							cases++;
							var r = RM_FountainLookMath.ResolveRenderMode(fon, mot, sup, amb, p.FreezePointC);
							FountainRenderMode want = !fon || sup <= 0 ? FountainRenderMode.Dry
								: amb <= p.FreezePointC ? FountainRenderMode.FrozenIce
								: mot ? FountainRenderMode.AnimatedMotion : FountainRenderMode.PaintedFallback;
							if (r != want && bad == null) bad = $"{p.Kind} fountain {fon} motion {mot} supply {sup} amb {amb}: {r}, want {want}";
						}
		Row("L_MODES_SWEEP", LOOK, "sweep", bad == null, cases, bad ?? "every profile x fountain on/off x motion on/off x supply x -50..40 C: Dry unfed, ice at its freeze point, painted when motion is off, moving otherwise");

		// L_FROZEN_FED_READS_ICE: a fed fountain whose liquid froze shows ice, not Dry, through the loop's look ratio.
		var st = new RM_FountainLoopMath.FountainState { SourceTankDl = 5000, BasinCapacityDl = 500 };
		RM_FountainLoopMath.StepCycle(ref st, FountainDesign.TieredBowl, 300, 0, 1.5f, -10f, 0f, true);
		float ratio = RM_FountainLoopMath.LookSupplyRatio(st.Frozen, 0, Math.Min(300, st.SourceTankDl));
		var mode = RM_FountainLookMath.ResolveRenderMode(true, true, ratio, -10f, 0f);
		float dryRatio = RM_FountainLoopMath.LookSupplyRatio(true, 0, 0);
		var dryMode = RM_FountainLookMath.ResolveRenderMode(true, true, dryRatio, -10f, 0f);
		Row("L_FROZEN_FED_READS_ICE", LOOK, "fixed", mode == FountainRenderMode.FrozenIce && dryMode == FountainRenderMode.Dry, 2, $"fed frozen: ratio {ratio} -> {mode}; unfed frozen -> {dryMode}");

		// L_FRAME_PERIODIC: same tick mod period, same frame; painted frames 1..3 over any tick, negatives included.
		bool per = true; cases = 0;
		var rng = new Random(7);
		for (int i = 0; i < 20000; i++)
		{
			int tick = rng.Next(int.MinValue / 2, int.MaxValue / 2); cases++;
			int ph = RM_FountainLookMath.FramePhase(tick);
			per &= ph >= 0 && ph < 60 && ph == RM_FountainLookMath.FramePhase(tick + 60 * rng.Next(-1000, 1000));
			int fi = RM_FountainLookMath.PaintedFrameIndex(tick);
			per &= fi >= 1 && fi <= 3;
		}
		Row("L_FRAME_PERIODIC", LOOK, "random", per, cases, "seed 7: 20000 ticks, phase in [0,60) and periodic, painted frame in 1..3");
	}

	// ── set_liquid_per_tank_and_outlet ──────────────────────────────────────────────────────
	const string W = "RM_Liquid_FreshWater", F = "RM_Liquid_Chemfuel", T = "RM_Liquid_Tar", P = "RM_Liquid_Propane";
	static bool IsFuel(string s) => s == F || s == P;

	class Tank { public string Chosen, Stored; public int Units, Cap; }

	static void Picker()
	{
		// P_TANKS_STAY_APART: random fills on one network into set and unset tanks; no tank ever holds two liquids,
		// a set tank holds only its choice, an unset tank takes the kind of its first fill. Liquid conserved.
		const int seed = 1796608921;
		var rng = new Random(seed);
		string[] liq = { W, F, T, P };
		int cases = 0; string bad = null;
		for (int trial = 0; trial < 2000 && bad == null; trial++)
		{
			int n = rng.Next(1, 6);
			var tanks = Enumerable.Range(0, n).Select(_ => new Tank { Chosen = rng.Next(3) == 0 ? null : liq[rng.Next(liq.Length)], Cap = rng.Next(100, 2000) }).ToList();
			long poured = 0, spilled = 0;
			for (int step = 0; step < 40 && bad == null; step++)
			{
				cases++;
				string inc = liq[rng.Next(liq.Length)];
				int amt = rng.Next(1, 600);
				int left = amt;
				foreach (var tk in tanks)
				{
					if (left == 0) break;
					if (!RM_LiquidPickerMath.TankAccepts(tk.Chosen, tk.Stored, tk.Units, inc)) continue;
					int take = Math.Min(left, tk.Cap - tk.Units);
					if (take <= 0) continue;
					if (tk.Units == 0) tk.Stored = inc;
					tk.Units += take; left -= take;
				}
				poured += amt; spilled += left;
				foreach (var tk in tanks)
				{
					if (tk.Units > 0 && tk.Chosen != null && tk.Stored != tk.Chosen) { bad = $"seed {seed} trial {trial} step {step}: tank set to {tk.Chosen} holds {tk.Stored}"; break; }
				}
				// drain a random tank sometimes (to empty)
				if (rng.Next(5) == 0) { var tk = tanks[rng.Next(n)]; poured -= tk.Units; tk.Units = 0; tk.Stored = null; }
				// a stocked tank refuses another liquid
				foreach (var tk in tanks)
					if (tk.Units > 0)
						foreach (var o in liq)
							if (o != tk.Stored && RM_LiquidPickerMath.TankAccepts(tk.Chosen, tk.Stored, tk.Units, o)) { bad = $"seed {seed} trial {trial}: stocked {tk.Stored} tank accepts {o}"; break; }
				long held = tanks.Sum(x => (long)x.Units);
				if (bad == null && held + spilled != poured) bad = $"seed {seed} trial {trial}: liquid not conserved held {held} + spilled {spilled} != poured {poured}";
			}
		}
		Row("P_TANKS_STAY_APART", PICK, "random", bad == null, cases, bad ?? $"seed {seed}: 2000 networks x 40 fills of water/chemfuel/tar/propane into 1-5 set or unset tanks: never mixed, set tanks hold their choice, conserved");

		// P_UNSET_TAKES_FIRST_FILL / P_EMPTY_SET_OR_CLEAR
		bool unset = RM_LiquidPickerMath.TankAccepts(null, null, 0, F) && RM_LiquidPickerMath.TankAccepts(null, F, 10, F) && !RM_LiquidPickerMath.TankAccepts(null, F, 10, W);
		Row("P_UNSET_TAKES_FIRST_FILL", PICK, "fixed", unset, 3, "unset empty accepts chemfuel; after it holds chemfuel it refuses water");
		bool change = RM_LiquidPickerMath.CanChangeTankChoice(0) && !RM_LiquidPickerMath.CanChangeTankChoice(1);
		Row("P_EMPTY_SET_OR_CLEAR", PICK, "fixed", change, 2, "an empty tank may be set or cleared; a stocked one may not");

		// P_OUTLET_WAITS: a set outlet gives only its choice, and waits when it is not on hand (random stocks).
		var r2 = new Random(seed + 1);
		cases = 0; bad = null;
		for (int i = 0; i < 20000 && bad == null; i++)
		{
			cases++;
			var stock = new Dictionary<string, int>();
			foreach (var l in liq) if (r2.Next(2) == 0) stock[l] = r2.Next(-5, 500);
			string chosen = liq[r2.Next(liq.Length)];
			string fallback = stock.Count > 0 ? stock.OrderByDescending(k => k.Value).First().Key : null;
			int reserve = r2.Next(0, 300);
			bool allow = r2.Next(2) == 0;
			string got = RM_LiquidPickerMath.ResolveOutletLiquid(true, chosen, stock, fallback, allow, reserve);
			int avail = stock.TryGetValue(chosen, out int a) ? a : 0;
			if (chosen == W && !allow) avail -= reserve;
			string want = avail > 0 ? chosen : null;
			if (got != want) bad = $"seed {seed + 1} case {i}: chosen {chosen} stock [{string.Join(",", stock.Select(k => k.Key + "=" + k.Value))}] reserve {reserve} allow {allow}: got {got ?? "wait"}, want {want ?? "wait"}";
		}
		Row("P_OUTLET_WAITS", PICK, "random", bad == null, cases, bad ?? $"seed {seed + 1}: 20000 random stocks; a set outlet gives its choice or waits, never another liquid; the drinking reserve holds back water");

		// P_FOUNTAIN_NEVER_UNCHOSEN_FUEL
		var r3 = new Random(seed + 2);
		cases = 0; bad = null;
		for (int i = 0; i < 20000 && bad == null; i++)
		{
			cases++;
			var stock = new Dictionary<string, int>();
			foreach (var l in liq) if (r3.Next(2) == 0) stock[l] = r3.Next(-5, 500);
			string chosen = r3.Next(3) == 0 ? null : liq[r3.Next(liq.Length)];
			string got = RM_LiquidPickerMath.FountainFallback(stock, chosen, IsFuel);
			if (got != null && IsFuel(got) && got != chosen) bad = $"seed {seed + 2} case {i}: fountain choice {chosen ?? "unset"} fed fuel {got}";
			else if (got != null && (!stock.ContainsKey(got) || stock[got] <= 0)) bad = $"case {i}: fed {got} with no stock";
			// best non-fuel present must be taken when there is one
			var allowed = stock.Where(k => k.Value > 0 && (!IsFuel(k.Key) || k.Key == chosen)).ToList();
			if (bad == null && allowed.Count > 0 && (got == null || stock[got] < allowed.Max(k => k.Value))) bad = $"seed {seed + 2} case {i}: fountain fallback {got ?? "null"} is not the largest allowed stock";
			if (bad == null && allowed.Count == 0 && got != null) bad = $"case {i}: fed {got} with nothing allowed";
		}
		Row("P_FOUNTAIN_NEVER_UNCHOSEN_FUEL", PICK, "random", bad == null, cases, bad ?? $"seed {seed + 2}: 20000 random stocks; an unset or picker-off fountain never takes a fuel it was not set to, and takes the largest allowed stock");

		// P_PICKER_OFF_SWEEP: picker switched off returns the legacy fallback (0.1.0 behaviour) for any choice.
		bool off = true;
		foreach (var ch in liq.Concat(new string[] { null }))
			off &= RM_LiquidPickerMath.ResolveOutletLiquid(false, ch, new Dictionary<string, int> { { W, 5 } }, "X") == "X";
		Row("P_PICKER_OFF_SWEEP", PICK, "sweep", off, 5, "liquidPickerEnabled off: every outlet keeps the 0.1.0 fallback");
	}

	// ── monitor_opens_network_panel ─────────────────────────────────────────────────────────
	static void Panel()
	{
		var eps = new List<RM_LiquidPickerMath.PanelEndpoint>
		{
			new RM_LiquidPickerMath.PanelEndpoint { Id = 1, Kind = "Tank", ChosenLiquid = W, StoredLiquid = W, StoredUnits = 300, Capacity = 1000, InFlowPerDay = 50 },
			new RM_LiquidPickerMath.PanelEndpoint { Id = 2, Kind = "Tank", ChosenLiquid = null, StoredLiquid = F, StoredUnits = 200, Capacity = 1000 },
			new RM_LiquidPickerMath.PanelEndpoint { Id = 3, Kind = "Tank", ChosenLiquid = F, StoredLiquid = null, StoredUnits = 0, Capacity = 1000 },
			new RM_LiquidPickerMath.PanelEndpoint { Id = 4, Kind = "Sprinkler", ChosenLiquid = W, OutFlowPerDay = 40 },
			new RM_LiquidPickerMath.PanelEndpoint { Id = 5, Kind = "Fountain", ChosenLiquid = F, OutFlowPerDay = 10 },
			new RM_LiquidPickerMath.PanelEndpoint { Id = 6, Kind = "Monitor" },
		};
		bool none = RM_LiquidPickerMath.BuildPanelModel(true, false, eps) == null && RM_LiquidPickerMath.BuildPanelModel(false, true, eps) == null;
		Row("M_NO_MONITOR_NO_PANEL", PANEL, "sweep", none, 2, "no monitor on the network, or the monitor switch off: no panel");
		var m = RM_LiquidPickerMath.BuildPanelModel(true, true, eps);
		bool reads = m != null && m.StockByLiquid.GetValueOrDefault(W) == 300 && m.StockByLiquid.GetValueOrDefault(F) == 200 && m.StockByLiquid.Count == 2
			&& m.InFlowByLiquid.GetValueOrDefault(W) == 50 && m.OutFlowByLiquid.GetValueOrDefault(W) == 40 && m.OutFlowByLiquid.GetValueOrDefault(F) == 10
			&& m.Endpoints.Count == 6;
		Row("M_PANEL_READS_STOCK_FLOWS_ENDS", PANEL, "fixed", reads, 1, m == null ? "no panel" : $"stock [{string.Join(",", m.StockByLiquid.Select(k => k.Key + "=" + k.Value))}] in [{string.Join(",", m.InFlowByLiquid.Select(k => k.Key + "=" + k.Value))}] out [{string.Join(",", m.OutFlowByLiquid.Select(k => k.Key + "=" + k.Value))}] ends {m.Endpoints.Count}");
		var list = new List<RM_LiquidPickerMath.PanelEndpoint>(eps);
		bool edit = RM_LiquidPickerMath.TrySetEndpointChoice(list, 4, F) && list[3].ChosenLiquid == F
			&& RM_LiquidPickerMath.TrySetEndpointChoice(list, 3, W) && list[2].ChosenLiquid == W
			&& !RM_LiquidPickerMath.TrySetEndpointChoice(list, 1, F) && list[0].ChosenLiquid == W
			&& !RM_LiquidPickerMath.TrySetEndpointChoice(list, 99, W);
		Row("M_PANEL_EDITS_CHOICE", PANEL, "fixed", edit, 4, "sprinkler and empty tank change from the panel; a stocked tank and an absent end refuse");

		// M_PANEL_STOCK_CONSERVED random
		var rng = new Random(1796608921 + 3);
		string bad = null; int cases = 0;
		string[] liq = { W, F, T, P };
		for (int i = 0; i < 5000 && bad == null; i++)
		{
			cases++;
			var e = new List<RM_LiquidPickerMath.PanelEndpoint>();
			int n = rng.Next(0, 12);
			for (int k = 0; k < n; k++)
			{
				string sl = liq[rng.Next(4)];
				e.Add(new RM_LiquidPickerMath.PanelEndpoint { Id = k, Kind = "Tank", StoredLiquid = sl, StoredUnits = rng.Next(0, 1000), ChosenLiquid = rng.Next(2) == 0 ? null : sl });
			}
			var mm = RM_LiquidPickerMath.BuildPanelModel(true, true, e);
			foreach (var l in liq)
			{
				int want = e.Where(x => x.StoredLiquid == l).Sum(x => x.StoredUnits);
				if (mm.StockByLiquid.GetValueOrDefault(l) != want) { bad = $"seed {1796608921 + 3} case {i}: {l} panel {mm.StockByLiquid.GetValueOrDefault(l)} vs tanks {want}"; break; }
			}
		}
		Row("M_PANEL_STOCK_CONSERVED", PANEL, "random", bad == null, cases, bad ?? $"seed {1796608921 + 3}: 5000 random networks; the panel's stock per liquid equals the sum of its tanks");
	}

	// ── rain_fills_open_moat_and_tank ───────────────────────────────────────────────────────
	static void Rain()
	{
		// R_HEAVY_AND_BLACK: vanilla Rain (rainRate 1), RainyThunderstorm (1) and Pyrelands' RM_FE_BlackRain (1.1) collect;
		// FoggyRain (0.5) and Clear (0) do not. Roof and switch off: nothing.
		double rain = RM_RainCollectMath.CollectLitresExact(true, false, 1f, "Rain", 60000, 1);
		double black = RM_RainCollectMath.CollectLitresExact(true, false, 1.1f, "RM_FE_BlackRain", 60000, 1);
		double blackLow = RM_RainCollectMath.CollectLitresExact(true, false, 0.3f, "RM_FE_BlackRain", 60000, 1);
		double fog = RM_RainCollectMath.CollectLitresExact(true, false, 0.5f, "FoggyRain", 60000, 1);
		double roof = RM_RainCollectMath.CollectLitresExact(true, true, 1f, "Rain", 60000, 1);
		double off = RM_RainCollectMath.CollectLitresExact(false, false, 1f, "Rain", 60000, 1);
		bool ok = rain > 0 && black > 0 && blackLow > 0 && fog == 0 && roof == 0 && off == 0;
		Row("R_HEAVY_AND_BLACK", RAIN, "sweep", ok, 6, $"litres/cell/day: rain {rain} black {black} black@0.3 {blackLow} foggy {fog} roofed {roof} off {off}");

		// R_CUT_FILLS_TO_BRIM: random rain into an open cut never passes the last space; added + spilled == incoming.
		var rng = new Random(1796608921 + 4);
		string bad = null; int cases = 0;
		for (int i = 0; i < 50000 && bad == null; i++)
		{
			cases++;
			double cap = rng.NextDouble() * 5000, cur = rng.NextDouble() * 6000, inc = rng.NextDouble() * 3000 - 100;
			double next = RM_RainCollectMath.FillCutExact(cur, cap, inc, out double sp);
			double added = next - cur;
			if (next > Math.Max(cap, cur) + 1e-9) bad = $"case {i}: cut {cur:0.###}/{cap:0.###} +{inc:0.###} -> {next:0.###} past the brim";
			else if (inc > 0 && Math.Abs(added + sp - inc) > 1e-6) bad = $"case {i}: cut {cur:0.###}/{cap:0.###} +{inc:0.###}: added {added} + spilled {sp} != incoming";
			else if (sp < 0 || added < -1e-9) bad = $"case {i}: negative spill or loss";
			else if (inc > 0 && cur < cap && next < Math.Min(cap, cur + inc) - 1e-9) bad = $"case {i}: room left but not filled";
		}
		Row("R_CUT_FILLS_TO_BRIM", RAIN, "random", bad == null, cases, bad ?? $"seed {1796608921 + 4}: 50000 cuts; fills to the last space before spill, never past it, added + spilled = incoming");

		// R_TANK_RULES: open water or unset tank takes rain; set or holding another liquid takes none; roof none; switch off none.
		bool tr = RM_RainCollectMath.TankAcceptsRain(true, false, null, null)
			&& RM_RainCollectMath.TankAcceptsRain(true, false, W, W)
			&& !RM_RainCollectMath.TankAcceptsRain(true, false, null, F)
			&& !RM_RainCollectMath.TankAcceptsRain(true, false, F, null)
			&& !RM_RainCollectMath.TankAcceptsRain(true, true, null, null)
			&& !RM_RainCollectMath.TankAcceptsRain(false, false, null, null);
		Row("R_TANK_RULES", RAIN, "fixed", tr, 6, "unset/water open tank collects; set to or holding chemfuel, roofed, or switched off: none");

		// R_TANK_FILLS_TO_LAST_SPACE: long heavy rain fills a tank exactly to capacity, never past; tick-split invariance.
		bad = null; cases = 0;
		var r2 = new Random(1796608921 + 5);
		for (int i = 0; i < 3000 && bad == null; i++)
		{
			cases++;
			int cap = r2.Next(1, 20000), cur = r2.Next(0, cap + 1), cells = r2.Next(1, 10);
			float rate = (float)(0.75 + r2.NextDouble());
			double rem = 0; int u = cur;
			int steps = r2.Next(1, 400);
			int dt = r2.Next(1, 2500);
			for (int s = 0; s < steps; s++)
			{
				u += RM_RainCollectMath.FillTankUnits(true, false, null, null, u, cap, ref rem, rate, "Rain", dt, cells);
				if (u > cap) { bad = $"case {i}: tank {u}/{cap} overfilled"; break; }
			}
			if (bad != null) break;
			// one long step equals many small ones (within one unit), until full
			double exact = RM_RainCollectMath.CollectLitresExact(true, false, rate, "Rain", dt * steps, cells) * 10.0;
			int want = (int)Math.Min(cap, cur + Math.Floor(exact + 1e-9));
			if (Math.Abs(u - want) > 1) bad = $"seed {1796608921 + 5} case {i}: cap {cap} start {cur} cells {cells} rate {rate:0.###} {steps}x{dt} ticks: got {u}, exact {want}";
		}
		Row("R_TANK_FILLS_TO_LAST_SPACE", RAIN, "random", bad == null, cases, bad ?? $"seed {1796608921 + 5}: 3000 tanks; split steps collect what one step does (within 1 dL), never past capacity, up to it");
	}

	// ── pool_intake_feeds_pump ──────────────────────────────────────────────────────────────
	static void Intake()
	{
		var rng = new Random(1796608921 + 6);
		string bad = null; int cases = 0;
		for (int i = 0; i < 20000 && bad == null; i++)
		{
			cases++;
			bool on = rng.Next(4) != 0, pump = rng.Next(3) != 0, liq = rng.Next(4) != 0;
			float lift = (float)(rng.NextDouble() * 25 - 2);
			double surf = rng.Next(10) == 0 ? double.NaN : -rng.NextDouble() * 25;
			bool can = RM_PoolIntakeMath.CanDraw(on, pump, liq, lift, surf);
			string why = RM_PoolIntakeMath.StopReason(on, pump, liq, lift, surf);
			bool want = on && pump && liq && lift > 0 && !double.IsNaN(surf) && -surf <= lift + 1e-6;
			if (can != want) bad = $"case {i}: on {on} pump {pump} liquid {liq} lift {lift:0.##} surface {surf:0.##}: draws {can}, want {want}";
			else if (can != (why == null)) bad = $"case {i}: draws {can} but reason '{why}'";
			else if (!pump && on && !can && (why == null || !why.Contains("pump"))) bad = $"case {i}: no pump, reason '{why}'";
		}
		Row("I_DRAWS_ONLY_WITH_PUMP_LIFT_LIQUID", INTAKE, "random", bad == null, cases, bad ?? $"seed {1796608921 + 6}: 20000 cases; draws only with the switch on, a working pump, liquid at the intake and the surface within lift, and says why otherwise");
		bool reasons = RM_PoolIntakeMath.StopReason(true, false, true, 8, -1).Contains("no working pump")
			&& RM_PoolIntakeMath.StopReason(true, true, false, 8, -1).Contains("exposed")
			&& RM_PoolIntakeMath.StopReason(true, true, true, 8, -9).Contains("below pump lift");
		Row("I_SAYS_WHY", INTAKE, "fixed", reasons, 3, "no pump / exposed / below lift each name their cause");
	}

	// ── bigger_pump_serves_more ─────────────────────────────────────────────────────────────
	static void Pump()
	{
		// Def values (checked by BlindLane1.py): small pump 1 level/cycle lift 8 m; kludged station 8/20; refurbished 16/20.
		int small = RM_PumpRate.RateDl(1), kludged = RM_PumpRate.RateDl(8), refurb = RM_PumpRate.RateDl(16);
		bool more = refurb > kludged && kludged > small && small > 0;
		Row("B_RATE_ORDER", PUMP, "fixed", more, 3, $"rate dL/cycle: small {small}, kludged {kludged}, refurbished {refurb}");
		bool deeper = RM_PumpRate.CanLift(20f, -12) && !RM_PumpRate.CanLift(RM_PumpRate.SmallPumpLiftMetres, -12) && RM_PumpRate.CanLift(8f, -8) && !RM_PumpRate.CanLift(8f, double.NaN);
		Row("B_LIFT_DEEPER", PUMP, "fixed", deeper, 4, "a pool 12 m down: station (20 m) lifts, small pump (8 m) does not; 8 m at 8 m lifts; dry never");

		// B_SERVES_MORE_OUTLETS: n outlets each needing one small-pump rate a cycle; the refurbished station keeps more fed.
		int need = small;
		int servedSmall = small / need, servedRefurb = refurb / need;
		Row("B_SERVES_MORE_OUTLETS", PUMP, "fixed", servedRefurb > servedSmall, 1, $"outlets of {need} dL/cycle kept fed: small {servedSmall}, refurbished {servedRefurb}");

		// B_PULSE_LEDGER_RANDOM: due sprinkler pulses are served whole before ends; spending never exceeds the rate.
		var rng = new Random(1796608921 + 7);
		string bad = null; int cases = 0;
		for (int i = 0; i < 5000 && bad == null; i++)
		{
			cases++;
			var ledgers = Enumerable.Range(0, rng.Next(1, 4)).Select(_ => { var l = new RM_PumpLedger(); l.Open(1, RM_PumpRate.RateDl(rng.Next(1, 17))); return l; }).ToList();
			int pulse = rng.Next(1, 400);
			long rates = ledgers.Sum(l => (long)l.Rate);
			int res = RM_PumpRate.Reservable(pulse, rates);
			ledgers[0].Reserve(Math.Min(res, ledgers[0].Rate));
			// ends take what flow room is left
			foreach (var l in ledgers) l.TakeFlow(l.FlowRoom);
			bool paid = RM_PumpRate.PayPulse(ledgers, pulse);
			bool shouldPay = pulse <= ledgers[0].Rate; // reserved on its home pump whole
			foreach (var l in ledgers) if (l.Spent > l.Rate) { bad = $"case {i}: pump spent {l.Spent} > rate {l.Rate}"; break; }
			if (bad == null && shouldPay && !paid) bad = $"seed {1796608921 + 7} case {i}: due pulse {pulse} on home rate {ledgers[0].Rate} reserved {res}, ends took the rest, pulse not paid";
		}
		Row("B_DUE_SPRINKLER_FIRST", PUMP, "random", bad == null, cases, bad ?? $"seed {1796608921 + 7}: 5000 cycles; a due pulse reserved on its home pump is paid whole after the ends took the rest; no pump spends past its rate");
	}
}
