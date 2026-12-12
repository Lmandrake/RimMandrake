// FlowWorks 0.2.0 bar canal_film_crops_drink, offline decider T_FILM_OFFLINE (prefix Film).
//
// RANGE: what the game can vary for this bar.
//  - The canal: a dug cell (RM_MapComponent_Excavation) holding 0..capacity dL of a liquid; it may be water or another
//    liquid (chemfuel and the like), full, part-filled or empty, drained to nothing over time (drought), frozen when the
//    cell is below the liquid's freezing point. Several canal cells may reach the same ground.
//  - What surrounds it: soaking ground (sand, soil, gravel: three soak rates from the Mod Settings), ground that never
//    soaks (rock, any floor: SoakMilliDl 0), walls and edifices (Blocked), doors and grates, other dug cells, roofs.
//  - What is on the ground: nothing, a living crop or other plant (growth rate 0..1; a resting plant drinks nothing),
//    a tree; standing sheet water already there (a pour or flood of any depth), another liquid spilled there, ice.
//  - Weather and time: rain at any rate (RimWorld RainRate), temperature from far below to above the freezing point,
//    days of pulses, save and load in the middle (older version-2 sheet saves too).
//  - Player settings: the retention slider (0.5-5 cm), the crop drink rate, the film switch (canalFilmEnabled), the
//    flow pulse length (pulses per day), soak and dry rates.
// REGIMES: dry canal (no film); part-filled (one square); full (two squares, owner 2026-11-04); frozen canal (no
//   top-up); film only (damp, drunk and soaked, never runs off); film plus rain (rain pays first); roofed film (no rain);
//   standing water over crops (drunk down, drown timer); another liquid in the canal or on the cell (no film, no drink).
// LEFT OUT, and why: rain dampening open ground with no canal (spec 2026-11-27 Q2 is unanswered: the film is a canal's);
//   natural water and lakes (a limitless Sink, not a canal that pays: no debit is possible); worldgen (standing ruling);
//   the Verse wiring (plant lookup, mesh redraw, the settings window) is pinned by text here and observed live by
//   scene_canal_film_crops.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using static RimMandrake.FlowWorks.RM_SheetMath;
using static RimMandrake.FlowWorks.RM_FilmMath;

namespace RimMandrake.FlowWorks.SelfTest
{
	internal static class FilmChecks
	{
		private static void Assert(bool ok, string msg) { if (!ok) throw new Exception(msg); }
		private static void Say(string what, double worst, double limit, int count) =>
			Console.WriteLine($"    {what}: worst={worst} limit={limit} count={count}");

		private const byte Water = 1, Chemfuel = 2;
		private const int PulseTicks = 250;                      // the shipped flow pulse (RimMandrakeFlowWorksSettings)
		private const float PulsesPerDay = 60000f / PulseTicks;  // RimWorld: 60,000 ticks per day
		private static int SoakFor(float cmPerDay) => (int)Math.Round(cmPerDay * DlPerCm * 1000f / PulsesPerDay); // ClassifyCell's rule
		// the shipped Mod Setting defaults (RM_SheetSettings): sand 4, soil 2, gravel 1 cm/day; dry 0.5 cm/day at 20 °C
		private static readonly int Sand = SoakFor(4f), Soil = SoakFor(2f), Gravel = SoakFor(1f), Evap = SoakFor(0.5f);
		private const float DrinkCm = 0.5f; // RM_SheetSettings.cropDrinkCmPerDay default (FAO-56 reference ET0 ~5 mm/day)

		/// <summary>A fake map and clock: a canal row at z = 4 (x 1..10) in open soaking ground, a fake canal store.</summary>
		private sealed class Field
		{
			public readonly World W; public readonly State S; public readonly Params P = new Params();
			public readonly PulseReport R = new PulseReport();
			public readonly Dictionary<int, long> Store = new Dictionary<int, long>();
			public readonly Dictionary<int, byte> StoreFluid = new Dictionary<int, byte>();
			public long Cap = 10000, Debited;
			public bool[] Roof; public Cause[] Cause;
			public float RainRate;
			public const int Row = 4;

			public Field(int soak, long fillDl, byte fluid = Water, int w = 12, int h = 9)
			{
				W = new World(w, h); S = new State(w, h, 7);
				W.Fluids[Chemfuel].NeverFreezes = true;
				Roof = new bool[w * h]; Cause = new Cause[w * h];
				for (int c = 0; c < w * h; c++) { W.Kinds[c] = Kind.Open; W.SoakMilliDl[c] = soak; W.EvapMilliDl[c] = Evap; }
				for (int x = 1; x <= 10; x++)
				{
					int c = Idx(x, Row);
					W.Kinds[c] = Kind.Receiver; W.RoomDl[c] = 0; W.SoakMilliDl[c] = 0; W.EvapMilliDl[c] = 0;
					Store[c] = fillDl; StoreFluid[c] = fluid;
				}
				W.DrinkFluid = Water;
			}

			public int Idx(int x, int z) => z * W.W + x;

			public List<Canal> Canals() =>
				Store.Keys.OrderBy(c => c).Select(c => new Canal { Cell = c, WaterDl = Store[c], CapDl = Cap, Fluid = StoreFluid[c] }).ToList();

			public WetResult Step()
			{
				WetResult r = Wet(S, W, P, Canals(), Water, RainDlPerPulse(RainRate, PulseTicks), c => Roof[c], (canal, want) =>
				{
					long have = Store[canal];
					int take = (int)Math.Min(have, want);
					Store[canal] = have - take; Debited += take;
					return take;
				}, Cause);
				Pulse(S, W, P, R);
				Forget(S, R, Cause); // as the component: what dried this pulse forgets its source
				return r;
			}

			public void Plant(int cell, float growth) => W.DrinkMilliDl[cell] = DrinkMilliDl(growth, DrinkCm, PulsesPerDay);
		}

		private static List<int> WetCells(State s) { var l = new List<int>(); for (int c = 0; c < s.Dl.Length; c++) if (s.Dl[c] > 0) l.Add(c); return l; }
		private static int DistToRow(Field f, int c) { int x = c % f.W.W, z = c / f.W.W; int dz = Math.Abs(z - Field.Row); int dx = x < 1 ? 1 - x : x > 10 ? x - 10 : 0; return dz + dx; }

		public static void Run(Action<string, Action> Case)
		{
			Case("Film_dry_canal_wets_nothing", () =>
			{
				// twin fields: a dry canal and a filled one, a day of pulses each
				var dry = new Field(Soil, 0); var full = new Field(Soil, 10000);
				for (int t = 0; t < 240; t++) { dry.Step(); full.Step(); }
				int dryWet = WetCells(dry.S).Count, fullWet = WetCells(full.S).Count;
				Say("wet cells beside the dry canal", dryWet, 0, dry.S.Dl.Length);
				Say("wet cells beside the full canal (must be > 0)", fullWet, 1, full.S.Dl.Length);
				Assert(dryWet == 0 && dry.Debited == 0, "a dry canal wets nothing and pays nothing");
				Assert(fullWet > 0 && full.Debited > 0, "a filled canal wets the ground it reaches");
			});

			Case("Film_reach_full_two_partial_one", () =>
			{
				int worst = 0, n = 0;
				foreach (long fill in new long[] { 10000, 5000, 4999, 1500, 0 })
				{
					var f = new Field(Soil, fill); f.Step();
					int want = ReachFor(fill, f.Cap, false);
					int expect = fill >= 5000 ? FullReachSquares : fill > 0 ? 1 : 0;
					for (int c = 0; c < f.S.Dl.Length; c++)
					{
						if (f.W.Kinds[c] != Kind.Open) continue;
						bool should = DistToRow(f, c) <= expect && DistToRow(f, c) >= 1;
						if ((f.S.Dl[c] > 0) != should) worst++;
						n++;
					}
					Assert(want == expect, $"reach at fill {fill}: {want} != {expect}");
				}
				Say("cells wet where they should not be or dry where they should be wet", worst, 0, n);
				Assert(FullReachSquares == 2 && worst == 0, "a full canal wets two squares, a part-filled one its bank");
			});

			Case("Film_water_far_below_the_brim_wets_nothing", () =>
			{
				// The owner, walk of 2026-12-12: the ground round the walk's pits read as overflowed. Water standing more than one
				// notch (0.5 m) below the ground cannot reach the surface, however much of it the cut holds.
				int bad = 0, n = 0;
				// (cut capacity dL, water dL, squares wetted): 4 m pit, 1 m canal, 0.5 m canal
				foreach (var (cap, fill, want) in new (long, long, int)[] {
					(80000, 80000, 2), (80000, 70000, 2), (80000, 69999, 0), (80000, 60000, 0), (80000, 20000, 0),
					(20000, 20000, 2), (20000, 10000, 2), (20000, 9999, 0),
					(10000, 10000, 2), (10000, 4999, 1), (10000, 1, 1) })
				{
					n++;
					if (ReachFor(fill, cap, false) != want) { bad++; Console.WriteLine($"      cap {cap} water {fill}: reach {ReachFor(fill, cap, false)}, want {want}"); }
				}
				var deep = new Field(Soil, 20000); deep.Cap = 80000;
				for (int t = 0; t < 8; t++) deep.Step();
				Say("fills whose reach is wrong", bad, 0, n);
				Say("wet cells beside a 4 m pit holding 1 m of water", WetCells(deep.S).Count, 0, deep.S.Dl.Length);
				Assert(bad == 0 && WetCells(deep.S).Count == 0 && deep.Debited == 0, "a cut whose water stands far below the ground wets nothing and pays nothing");
			});

			Case("Film_loaded_game_paints_damp_before_its_first_pulse", () =>
			{
				// The same walk: a loaded, paused game has no kernel world yet, so a soak read from it painted every film square
				// with the WATER film tint (walk picture 8: band (93,83,74) on ground (99,77,58)). The picture reads the ground itself.
				string comp = RiverSwitchFlipChecks.Src(Path.Combine("Sheet", "RM_MapComponent_Sheet.cs"));
				RiverSwitchFlipChecks.Has(comp, @"bool SoaksAt\(IntVec3 c\) => c\.InBounds\(map\) && SoakCmAt\(c\) > 0f;", "the drawer's soak comes from the terrain, not from the pulse's world");
				RiverSwitchFlipChecks.Has(comp, @"int RetentionDl => RetentionFromSettings\(\);", "the drawer's held moisture is the setting, not the pulse's parameters");
				RiverSwitchFlipChecks.Has(comp, @"prm\.RetentionDl = RetentionFromSettings\(\);", "the kernel holds the same moisture");
				RiverSwitchFlipChecks.Has(comp, @"float soakCm = SoakCmAt\(c\);", "the kernel soaks by the same ground read");
				string draw = RiverSwitchFlipChecks.Src(Path.Combine("Sheet", "SectionLayer_RMSheetWater.cs"));
				RiverSwitchFlipChecks.Has(draw,
					@"RM_FilmMath\.PaintOf\(tier, s\.DlAt\(c\), s\.RetentionDl, s\.SoaksAt\(c\)\)",
					"the drawer uses the terrain and settings even before the first pulse");
				Say("wiring pins held", 0, 0, 5);
			});

			Case("Film_inspect_works_before_the_first_pulse", () =>
			{
				string comp = RiverSwitchFlipChecks.Src(Path.Combine("Sheet", "RM_MapComponent_Sheet.cs"));
				RiverSwitchFlipChecks.Has(comp,
					@"RM_FilmMath\.Read\(s\.state, idx, s\.filmCause, s\.TierAt\(c\), s\.RetentionDl, s\.SoaksAt\(c\), s\.world\?\.DrinkFluid \?\? 0, s\.world\?\.DrinkMilliDl\[idx\] \?\? 0\)",
					"paused inspect uses the drawer's inputs and tolerates an uninitialized pulse world");
			});

			Case("Film_tank_rain_runs_without_a_film", () =>
			{
				string comp = RiverSwitchFlipChecks.Src(Path.Combine("Sheet", "RM_MapComponent_Sheet.cs"));
				RiverSwitchFlipChecks.Has(comp,
					@"void EnginePulse\(\) \{ FilmPass\(\);(?: //[^;{}]*)? StepRainCollection\(RimMandrakeFlowWorksSettings\.PulseIntervalTicks\); if \(state == null\)",
					"each engine pulse collects tank rain even with the film disabled or no sheet state");
			});

			Case("Film_save_forgets_a_drained_and_reflooded_cells_source", () =>
			{
				var f = new Field(Soil, 10000);
				int cell = f.Idx(5, Field.Row + 1);
				f.Step();
				Assert(Read(f.S, f.W, f.P, cell, f.Cause).Cause == Cause.Canal, "the canal wetted the bank");
				PurgeConnected(f.S, cell, f.S.Dl[cell]);
				Assert(f.S.Dl[cell] == 0, "the bank dried");
				ResolveSpills(f.S, f.W, f.P, new[] { new SpillOffer { LipNearestFirst = new[] { cell }, AmountDl = 300, Fluid = Water, From = Source.Flood } });
				Assert(Read(f.S, f.W, f.P, cell, f.Cause).Cause == Cause.Spill, "the new water reads as spilled");
				State loaded = Load(Save(f.S));
				Cause[] causes = CauseLoad(CauseSave(f.S, f.Cause), loaded);
				Assert(Read(loaded, f.W, f.P, cell, causes).Cause == Cause.Spill, "reloading the new spill cannot revive the canal source");
			});

			Case("Film_canal_pays_what_ground_takes", () =>
			{
				long worst = 0; int n = 0; long paid = 0;
				foreach (int soak in new[] { Sand, Soil, Gravel })
					foreach (bool crops in new[] { false, true })
					{
						var f = new Field(soak, 10000);
						if (crops) for (int c = 0; c < f.S.Dl.Length; c++) if (f.W.Kinds[c] == Kind.Open) f.Plant(c, 1f);
						for (int t = 0; t < 480; t++) f.Step();
						long taken = f.S.Soaked + f.S.Evaporated + f.S.Drunk + f.S.Standing; // what the ground holds or took
						worst = Math.Max(worst, Math.Abs(f.Debited - f.S.In[(int)Source.Canal]));
						worst = Math.Max(worst, Math.Abs(f.S.In[(int)Source.Canal] - taken));
						Assert(f.S.LedgerCloses, "ledger closes");
						paid += f.Debited; n++;
					}
				Say("|canal debit - film credit| and |credit - ground's take|, dL", worst, 0, n);
				Assert(worst == 0 && paid > 0, "the canal pays exactly what the ground takes");
			});

			Case("Film_soak_by_ground", () =>
			{
				var paid = new List<long>();
				foreach (int soak in new[] { Sand, Soil, Gravel, 0 })
				{
					var f = new Field(soak, 100000); f.Cap = 100000;
					for (int t = 0; t < 240; t++) f.Step();
					paid.Add(f.Debited);
				}
				Say("canal debit per day sand/soil/gravel/rock, dL", paid[3], 0, paid.Count);
				Console.WriteLine("      " + string.Join(" > ", paid));
				Assert(paid[0] > paid[1] && paid[1] > paid[2] && paid[2] > 0, "faster-soaking ground takes more from its canal");
				Assert(paid[3] == 0, "rock and floors (no soak) hold no film");
			});

			Case("Film_crop_draw", () =>
			{
				var bare = new Field(Soil, 100000); var crop = new Field(Soil, 100000); bare.Cap = crop.Cap = 100000;
				int cell = crop.Idx(5, Field.Row + 1);
				crop.Plant(cell, 1f);
				for (int t = 0; t < 240; t++) { bare.Step(); crop.Step(); }
				long extra = crop.Debited - bare.Debited;
				Say("|extra canal debit for one crop - what it drank|, dL/day", Math.Abs(extra - crop.S.Drunk), 1, 240);
				Say("drunk per day, dL (0.5 cm/day = 100)", crop.S.Drunk, 100, 1);
				Assert(crop.S.Drunk >= 99 && crop.S.Drunk <= 101, "a growing crop drinks the set rate");
				Assert(Math.Abs(extra - crop.S.Drunk) <= 1, "the canal pays for what the crop drank");
				Assert(DrinkMilliDl(0f, DrinkCm, PulsesPerDay) == 0, "a resting plant drinks nothing");
			});

			Case("Film_flood_drunk_down_and_drowns", () =>
			{
				var f = new Field(0, 0); // no soak, no canal water: only the plants take the flood
				for (int c = 0; c < f.S.Dl.Length; c++) f.W.EvapMilliDl[c] = 0;
				int cell = f.Idx(5, 7);
				for (int d = 0; d < 4; d++) { int j = Neighbour(f.W.W, f.W.H, cell, d); if (j >= 0) f.W.Kinds[j] = Kind.Blocked; }
				f.Plant(cell, 1f);
				ResolveSpills(f.S, f.W, f.P, new[] { new SpillOffer { LipNearestFirst = new[] { cell }, AmountDl = 5 * DlPerCm, Fluid = Water, From = Source.Flood } });
				int start = f.S.Dl[cell];
				for (int t = 0; t < 240; t++) f.Step();
				Say("standing water drunk in a day, dL", start - f.S.Dl[cell], 100, 1);
				Assert(start - f.S.Dl[cell] >= 99 && f.S.Drunk == start - f.S.Dl[cell], "plants drink standing water down");
				Assert(LookOf(f.S.Tiers[cell], f.S.Dl[cell], f.P.RetentionDl) == Look.Standing, "4 cm still stands");
				// a deeper flood (10 cm) still stands after a week of drinking: the kernel's timer reports the cell and a crop
				// older than the delay drowns (the engine kills a non-tree plant there: RM_MapComponent_Sheet.Effects)
				ResolveSpills(f.S, f.W, f.P, new[] { new SpillOffer { LipNearestFirst = new[] { cell }, AmountDl = 10 * DlPerCm - f.S.Dl[cell], Fluid = Water, From = Source.Flood } });
				int stand = -1;
				for (int t = 0; t < f.P.CropKillPulses + 1; t++) { f.Step(); foreach (var (c, st) in f.R.CropDrowning) if (c == cell) stand = st; }
				Say("pulses under standing water when the timer fired (delay)", stand, f.P.CropKillPulses, f.P.CropKillPulses + 1);
				Assert(stand >= f.P.CropKillPulses && CropDrowns(stand, 2 * TicksPerWeek, PulseTicks, f.P), "a flood-intolerant plant drowns after the delay under standing water");
				Assert(f.S.LedgerCloses, "ledger closes");
			});

			Case("Film_never_runs_off_never_stands", () =>
			{
				int worst = 0, n = 0; long returned = 0, filmCellPulses = 0;
				foreach (float retCm in new[] { 0.5f, 1f, 2f, 3f, 5f }) // the retention slider's range
					foreach (int soak in new[] { Sand, Gravel })
					{
						var f = new Field(soak, 10000); f.P.RetentionDl = (int)(retCm * DlPerCm); f.P.MinReceiveDl = f.P.RetentionDl / 2;
						for (int t = 0; t < 1680; t++)
						{
							f.Step();
							foreach (int c in WetCells(f.S))
							{
								filmCellPulses++;
								if (DistToRow(f, c) > FullReachSquares) worst++;          // ran off beyond the reach
								if (f.S.Tiers[c] != Tier.Film) worst++;                   // stood
								if (f.S.Stand[c] != 0) worst++;                           // a film never counts toward the crop timer
							}
						}
						returned += f.S.Returned; n++;
					}
				Say("film cells that ran off, stood or drove the crop timer (a week each)", worst + returned, 0, n);
				Say("film cell-pulses read", filmCellPulses, 1, n);
				Assert(filmCellPulses > 0, "the film exists (not a vacuous pass)");
				Assert(worst == 0 && returned == 0, "the film stays where the canal put it, below the flood tiers");
			});

			Case("Film_drought_dries", () =>
			{
				var f = new Field(Soil, 30); // a nearly empty canal
				int maxWet = 0, t;
				for (t = 0; t < 2000 && (t < 5 || WetCells(f.S).Count > 0); t++) { f.Step(); maxWet = Math.Max(maxWet, WetCells(f.S).Count); }
				long left = f.Store.Values.Sum();
				Say("pulses until the film dried after the canal ran dry", t, 2000, 1);
				Assert(maxWet > 0 && left == 0 && WetCells(f.S).Count == 0, "a canal that runs dry stops wetting; the film dries");
				Assert(f.Debited == 30 * 10, "the canal paid no more than it held");
			});

			Case("Film_rain_pays_first_roof_blocks", () =>
			{
				var dry = new Field(Soil, 100000); var wet = new Field(Soil, 100000); var roofed = new Field(Soil, 100000);
				dry.Cap = wet.Cap = roofed.Cap = 100000;
				wet.RainRate = 1f; roofed.RainRate = 1f;
				for (int c = 0; c < roofed.Roof.Length; c++) roofed.Roof[c] = true;
				for (int t = 0; t < 240; t++) { dry.Step(); wet.Step(); roofed.Step(); }
				Say("rain credited under a roof, dL", roofed.S.In[(int)Source.Rain], 0, 240);
				Say("canal debit with rain vs without, dL", wet.Debited, dry.Debited, 240);
				Assert(RainDlPerPulse(1f, PulseTicks) == 8, "moderate rain 4 mm/h = 8 dL per 250-tick pulse");
				Assert(wet.S.In[(int)Source.Rain] > 0 && wet.Debited < dry.Debited, "rain wets the film and the canal pays less");
				Assert(roofed.S.In[(int)Source.Rain] == 0 && roofed.Debited == dry.Debited, "a roof keeps the rain off");
				Assert(wet.S.LedgerCloses && roofed.S.LedgerCloses, "ledger closes");
			});

			Case("Film_freeze_and_thaw", () =>
			{
				var f = new Field(Soil, 100000); f.Cap = 100000;
				f.Plant(f.Idx(5, Field.Row + 1), 1f);
				for (int t = 0; t < 10; t++) f.Step();
				for (int c = 0; c < f.W.TempDeciC.Length; c++) f.W.TempDeciC[c] = -50;
				f.Step();
				long debit0 = f.Debited, drunk0 = f.S.Drunk;
				for (int t = 0; t < 240; t++) f.Step();
				long frozenDebit = f.Debited - debit0, frozenDrunk = f.S.Drunk - drunk0;
				Say("canal debit and plant draw while frozen, dL", frozenDebit + frozenDrunk, 0, 240);
				Assert(frozenDebit == 0 && frozenDrunk == 0, "a frozen canal wets nothing; frozen ground is not drunk");
				Assert(WetCells(f.S).All(c => f.S.Tiers[c] == Tier.Ice), "the film froze in place");
				for (int c = 0; c < f.W.TempDeciC.Length; c++) f.W.TempDeciC[c] = 100;
				for (int t = 0; t < 10; t++) f.Step();
				Assert(f.Debited > debit0 && f.S.Drunk > drunk0, "thawed, the canal wets again and the crop drinks");
				Assert(f.S.LedgerCloses, "ledger closes");
			});

			Case("Film_pour_per_liquid", () =>
			{
				var fuel = new Field(Soil, 10000, Chemfuel);
				for (int t = 0; t < 10; t++) fuel.Step();
				Say("film cells beside a chemfuel canal", WetCells(fuel.S).Count, 0, 10);
				var twin = new Field(Soil, 10000, Water);
				for (int t = 0; t < 10; t++) twin.Step();
				Assert(WetCells(twin.S).Count > 0, "the water twin wets (not a vacuous pass)");
				Assert(WetCells(fuel.S).Count == 0 && fuel.Debited == 0, "only water wets ground into a film");
				// chemfuel spilled on film ground: the canal does not top it up and plants do not drink it
				var f = new Field(0, 10000);
				for (int c = 0; c < f.S.Dl.Length; c++) if (f.W.Kinds[c] == Kind.Open) f.W.SoakMilliDl[c] = Soil;
				for (int c = 0; c < f.S.Dl.Length; c++) f.W.EvapMilliDl[c] = 0;
				int cell = f.Idx(5, Field.Row + 2);
				f.Plant(cell, 1f);
				ResolveSpills(f.S, f.W, f.P, new[] { new SpillOffer { LipNearestFirst = new[] { cell }, AmountDl = 100, Fluid = Chemfuel, From = Source.Pump } });
				for (int t = 0; t < 10; t++) f.Step();
				Assert(f.S.Fluid[cell] == Chemfuel && f.S.Drunk == 0, "fuel is not drunk and not mixed with the film");
				Assert(f.Debited > 0, "the water film around the fuel is still topped up (not a vacuous pass)");
				Assert(f.S.LedgerCloses, "ledger closes");
			});

			Case("Film_look_follows_depth", () =>
			{
				var p = new Params();
				int worst = 0, n = 0;
				for (int dl = 0; dl <= p.PoolUpDl + DlPerCm; dl += 10)
				{
					// the kernel's own tier for this depth on a single walled cell (no flow, no loss)
					var w = new World(3, 3); var s = new State(3, 3, 1);
					for (int c = 0; c < 9; c++) w.Kinds[c] = Kind.Blocked;
					w.Kinds[4] = Kind.Open;
					if (dl > 0) ResolveSpills(s, w, p, new[] { new SpillOffer { LipNearestFirst = new[] { 4 }, AmountDl = dl, Fluid = Water, From = Source.Pump } });
					Pulse(s, w, p, null);
					Look look = Read(s, w, p, 4, null).Look;
					Look expect = dl == 0 ? Look.Dry : dl >= p.SheetUpDl ? Look.Standing : dl <= p.RetentionDl ? Look.Damp : Look.Wet;
					if (look != expect) worst++;
					n++;
				}
				Say("depths whose look is not dry/damp/wetter/standing by depth", worst, 0, n);
				Assert(worst == 0, "damp, then wetter, then standing water only from the flood depth");
				Assert(LookOf(Tier.Film, TargetDl(p), p.RetentionDl) == Look.Damp, "the canal's film reads damp");
			});

			Case("Film_paint_damp_only_on_soaking_ground", () =>
			{
				var p = new Params();
				int worst = 0, n = 0;
				foreach (bool soaks in new[] { true, false })
					foreach (Tier tier in new[] { Tier.None, Tier.Film, Tier.Sheet, Tier.Pool, Tier.Ice })
						foreach (int dl in new[] { 0, TargetDl(p), p.RetentionDl + 1, p.SheetUpDl, p.PoolUpDl })
						{
							Paint got = PaintOf(tier, dl, p.RetentionDl, soaks);
							Look look = LookOf(tier, dl, p.RetentionDl);
							Paint expect = look == Look.Ice ? Paint.Ice : look == Look.Standing ? (tier == Tier.Pool ? Paint.Pool : Paint.Sheet)
								: look == Look.Wet ? Paint.Wet : look == Look.Damp && soaks ? Paint.Damp : Paint.None;
							if (got != expect) worst++;
							n++;
						}
				Say("paint mismatches", worst, 0, n);
				Assert(worst == 0 && PaintOf(Tier.Film, TargetDl(p), p.RetentionDl, true) == Paint.Damp, "damp paints on soaking ground only");
			});

			Case("Film_one_read_gives_look_draw_and_inspect", () =>
			{
				var f = new Field(Soil, 10000);
				int cell = f.Idx(5, Field.Row + 1);
				f.Plant(cell, 1f);
				f.Step();
				CellRead r = Read(f.S, f.W, f.P, cell, f.Cause);
				string text = Inspect(r, "water", PulsesPerDay) ?? "";
				Console.WriteLine("      inspect: " + text);
				int missing = (text.Contains("Damp") ? 0 : 1) + (text.Contains("canal") ? 0 : 1) + (text.Contains("drink") ? 0 : 1);
				Say("inspect words missing of wetness/source/draw", missing, 0, 3);
				Assert(r.Look == Look.Damp && r.Paint == Paint.Damp && r.Cause == Cause.Canal && r.DrinkMilliDl == f.W.DrinkMilliDl[cell] && r.DrinkMilliDl > 0,
					"one read gives the damp look, the canal source and the plant draw");
				Assert(missing == 0, "the inspect text names wetness, source and plant draw");
				Assert(Inspect(Read(f.S, f.W, f.P, f.Idx(0, 0), f.Cause), "water", PulsesPerDay) == null, "dry ground has no line");
			});

			Case("Film_save_v2_loads_v3_round_trips", () =>
			{
				var f = new Field(Soil, 10000); f.Plant(f.Idx(5, Field.Row + 1), 1f);
				for (int t = 0; t < 30; t++) f.Step();
				State b = Load(Save(f.S));
				Assert(Hash(b) == Hash(f.S) && b.Drunk == f.S.Drunk && b.In[(int)Source.Canal] == f.S.In[(int)Source.Canal], "v3 round-trips");
				// a version-2 save (five sources, no Drunk, no per-cell drink remainder) still loads
				byte[] v2;
				using (var ms = new MemoryStream()) using (var bw = new BinaryWriter(ms))
				{
					bw.Write(2); bw.Write(3); bw.Write(1); bw.Write(9u); bw.Write(5L);
					for (int i = 0; i < 5; i++) bw.Write((long)(i == 0 ? 300 : 0));
					bw.Write(0L); bw.Write(0L); bw.Write(100L); bw.Write(0L); bw.Write(0L); bw.Write(0L);
					bw.Write(1); bw.Write(1); bw.Write(200); bw.Write(Water); bw.Write(0); bw.Write(0); bw.Write((byte)Tier.Film); bw.Write(0); bw.Write((byte)0);
					bw.Flush(); v2 = ms.ToArray();
				}
				State old = Load(v2);
				Say("v2 ledger gap after load, dL", Math.Abs(old.TotalIn - old.Standing - old.TotalOut), 0, 2);
				Assert(old.LedgerCloses && old.Dl[1] == 200 && old.In[(int)Source.Canal] == 0 && old.Drunk == 0, "a version-2 save loads whole");
			});

			Case("Film_source_forgotten_when_dry", () =>
			{
				// regimes: the three soaking grounds (ground that does not soak takes no film, Holds); the cell dries by soak
				// and evaporation inside a pulse, or by a dev drain between pulses; then a flood spills onto it
				int read = 0, stale = 0;
				foreach (int soak in new[] { Sand, Soil, Gravel })
				{
					foreach (bool taken in new[] { false, true })
					{
						var f = new Field(soak, 100000);
						int cell = f.Idx(5, Field.Row + 1);
						for (int t = 0; t < 5; t++) f.Step();
						Assert(Read(f.S, f.W, f.P, cell, f.Cause).Cause == Cause.Canal, "the canal wetted it");
						foreach (int c in f.Store.Keys.ToList()) f.Store[c] = 0; // the canal is drained
						if (taken) PurgeConnected(f.S, cell, f.S.Dl[cell]); // a dev drain between pulses
						for (int t = 0; t < 4 * (int)PulsesPerDay && f.S.Dl[cell] > 0; t++) f.Step();
						Assert(f.S.Dl[cell] == 0, "it dried");
						ResolveSpills(f.S, f.W, f.P, new[] { new SpillOffer { LipNearestFirst = new[] { cell }, AmountDl = 300, Fluid = Water, From = Source.Flood } });
						read++;
						if (Read(f.S, f.W, f.P, cell, f.Cause).Cause != Cause.Spill) stale++;
					}
				}
				Say("flooded cells still read as canal-wetted after drying", stale, 0, read);
				Assert(stale == 0, "a cell that dried forgets that a canal wetted it");
			});

			Case("Film_source_survives_reload", () =>
			{
				// a save and load of a wetted field: every wet cell keeps its source (canal, rain, spill)
				var f = new Field(Soil, 100000);
				f.RainRate = 1f;
				for (int x = 0; x < 12; x++) f.Roof[f.Idx(x, Field.Row + 1)] = true; // canal-only next to the canal on one side
				for (int t = 0; t < 10; t++) f.Step();
				ResolveSpills(f.S, f.W, f.P, new[] { new SpillOffer { LipNearestFirst = new[] { f.Idx(11, 0) }, AmountDl = 300, Fluid = Water, From = Source.Flood } });
				State b = Load(Save(f.S));
				Cause[] back = CauseLoad(CauseSave(f.S, f.Cause), b);
				int read = 0, lost = 0; var kinds = new HashSet<Cause>();
				foreach (int c in WetCells(f.S))
				{
					Cause was = Read(f.S, f.W, f.P, c, f.Cause).Cause; kinds.Add(was);
					read++;
					if (Read(b, f.W, f.P, c, back).Cause != was) lost++;
				}
				Say("wet cells whose source changed over a reload", lost, 0, read);
				Assert(kinds.Contains(Cause.Canal) && kinds.Contains(Cause.Rain) && kinds.Contains(Cause.Spill), "can-fail: all three sources are on the field");
				Assert(lost == 0, "the source survives a reload");
				Assert(CauseLoad(null, b).All(k => k == Cause.None) && CauseLoad(new byte[] { 1, 2, 3 }, b).All(k => k == Cause.None),
					"an old save (no record) or a damaged record loads as no source, never a throw");
			});

			Case("Film_redraw_follows_paint", () =>
			{
				// the screen keeps each cell's last drawn paint; a cell is redrawn only when the component dirties it (tier
				// changes, spill lips, and Repaint). Regimes: three soak rates and no soak, floods from damp to just under the
				// sheet tier, a day of pulses as the flood soaks back to damp and dries
				int read = 0, missed = 0, worstPulses = 0;
				foreach (int soak in new[] { Sand, Soil, Gravel, 0 })
				{
					foreach (int flood in new[] { 50, 150, 250, 350, 390 })
					{
						var f = new Field(soak, 100000);
						int n = f.S.Dl.Length;
						var drawn = new Paint[n]; var painted = new byte[n]; var shown = new List<int>(); var dirty = new List<int>();
						var stale = new int[n];
						void Frame(IEnumerable<int> extra)
						{
							var set = new HashSet<int>(dirty);
							foreach (var (c, _, _) in f.R.TierChanged) set.Add(c);
							if (extra != null) foreach (int c in extra) set.Add(c);
							foreach (int c in set) drawn[c] = PaintOf(f.S.Tiers[c], f.S.Dl[c], f.P.RetentionDl, f.W.SoakMilliDl[c] > 0);
							for (int c = 0; c < n; c++)
							{
								read++;
								Paint truth = PaintOf(f.S.Tiers[c], f.S.Dl[c], f.P.RetentionDl, f.W.SoakMilliDl[c] > 0);
								if (truth != drawn[c]) { missed++; stale[c]++; worstPulses = Math.Max(worstPulses, stale[c]); } else stale[c] = 0;
							}
						}
						for (int t = 0; t < 6; t++) { f.Step(); Repaint(f.S, f.W, f.P, painted, shown, dirty); Frame(null); }
						int cell = f.Idx(5, Field.Row + 1);
						ResolveSpills(f.S, f.W, f.P, new[] { new SpillOffer { LipNearestFirst = new[] { cell }, AmountDl = flood, Fluid = Water, From = Source.Flood } });
						foreach (int c in f.Store.Keys.ToList()) f.Store[c] = 0;
						f.Step(); Repaint(f.S, f.W, f.P, painted, shown, dirty); Frame(new[] { cell }); // the spill dirties its lip
						for (int t = 0; t < 2 * (int)PulsesPerDay; t++) { f.Step(); Repaint(f.S, f.W, f.P, painted, shown, dirty); Frame(null); }
					}
				}
				Say("cell-frames showing a paint the state no longer has", missed, 0, read);
				Console.WriteLine("      longest stale run, pulses: " + worstPulses);
				Assert(missed == 0, "every paint change inside a tier is redrawn the pulse it happens");
			});

			Case("Film_wired_and_switchable", () =>
			{
				string set = RiverSwitchFlipChecks.Src(Path.Combine("Sheet", "RM_SheetSettings.cs"));
				string comp = RiverSwitchFlipChecks.Src(Path.Combine("Sheet", "RM_MapComponent_Sheet.cs"));
				string draw = RiverSwitchFlipChecks.Src(Path.Combine("Sheet", "SectionLayer_RMSheetWater.cs"));
				int pins = 0;
				void Pin(string src, string re, string why) { RiverSwitchFlipChecks.Has(src, re, why); pins++; }
				Pin(set, @"public static bool canalFilmEnabled = true;", "the film is a plain Mod Setting, default on");
				Pin(set, @"Scribe_Values\.Look\(ref canalFilmEnabled", "the switch is saved");
				Pin(set, @"CheckboxLabeled\([^;]*ref canalFilmEnabled", "the switch is in the settings window");
				Pin(set, @"public static float cropDrinkCmPerDay = 0\.5f;", "the drink rate is a setting with its sourced default");
				Pin(comp, @"void EnginePulse\(\) \{ FilmPass\(\);", "the film pass runs every pulse, before the dry-map return");
				Pin(comp, @"void FilmPass\(\) \{ if \(!RM_SheetSettings\.canalFilmEnabled", "the switch off stops the film pass");
				Pin(comp, @"RM_FilmMath\.Wet\(", "the shipped wetting decision");
				Pin(comp, @"TryTakeDl\(", "the canal is debited");
				Pin(comp, @"RM_FilmMath\.DrinkMilliDl\(", "plants drink at the shipped rate");
				Pin(comp, @"rep\.Drunk", "drunk water irrigates");
				Pin(comp, @"RM_FilmMath\.Inspect\(", "the inspect text is the shipped one");
				Pin(comp, @"RM_FilmMath\.Forget\(", "a cell that dries forgets its source");
				Pin(comp, @"RM_FilmMath\.CauseSave\(state, filmCause\)", "the source is saved");
				Pin(comp, @"RM_FilmMath\.CauseLoad\(", "and loaded");
				Pin(comp, @"RM_FilmMath\.Repaint\([^;]*\); foreach \(int \w+ in filmDirty\) \{ map\.mapDrawer\.MapMeshDirty\(", "a paint change inside a tier redraws its cell");
				Pin(draw, @"RM_FilmMath\.PaintOf\(|RM_FilmMath\.Read\(", "the picture comes from the same read");
				// the shipping project lists its files (EnableDefaultCompileItems is false): a pure file it leaves out builds only here
				Pin(RiverSwitchFlipChecks.Src("RimMandrake_FlowWorks.csproj"), @"<Compile Include=""RM_FilmMath\.cs"" />", "the mod ships the film decision");
				Say("wiring pins held", 0, 0, pins);
			});
		}
	}
}
