using System;
using System.Collections.Generic;
using RimMandrake.FlowWorks;

namespace RimMandrake.UtilityCreatures.SelfTest
{
	/// <summary>
	/// T_NATURE_KERNEL / C_NATURE_KERNEL: sweeps digger and feller nature target pickers over home area, pen bounds,
	/// spoil-in-reach vs spoil-less pits, FlowWorks colonist dig depth caps, remembered vs unremembered tree kinds,
	/// growable soil vs sand, switches on/off, and C_RATE expected time-share bound (&lt; 0.10).
	/// </summary>
	internal static class NatureKernelChecks
	{
		public static void Run()
		{
			int casesRead = 0;
			int violations = 0;
			var settings = RM_UtilitySettingsSnapshot.Defaults();
			var rng = new Random(20261206);

			Console.WriteLine("RANGE[nature]: 400 randomized fake maps for digger (soil in/out home area, built floor, natural rock, "
				+ "built walls, pits at depths 0..cap with/without spoil in reach, pen reach masks, caps 4..12) + "
				+ "400 randomized fake maps for feller (trees in/out home area, 4 tree kinds, growable soil vs sand, pen reach masks) + "
				+ "penned-stillness challenge cases + switch-off cases + C_RATE time-share sweep. "
				+ "Leaves out: real RimWorld pathing and plant growth season checks (covered by sc_left_to_nature).");

			// 1. Digger nature randomized map sweep (400 maps x 6 rolls = 2,400 decisions).
			int diggerPitCount = 0, diggerRockCount = 0, diggerRefillCount = 0;
			int[] caps = { RM_DigDepthMath.DefaultMaxDigDepth, 6, 8, 12 };
			for (int trial = 0; trial < 400; trial++)
			{
				int cap = caps[trial % caps.Length];
				var cells = new List<RM_NatureDiggerCell>(24);
				for (int i = 0; i < 24; i++)
				{
					bool inPen = rng.Next(2) == 0;
					bool inHome = rng.Next(2) == 0;
					int kind = rng.Next(6); // 0=soil, 1=built floor, 2=natural rock, 3=pit+spoil, 4=pit-no-spoil, 5=deep-at-cap
					cells.Add(new RM_NatureDiggerCell
					{
						Pos = new RM_CellPos(i % 6, i / 6),
						WithinPenReach = inPen,
						InHomeArea = inHome,
						CanDigSoil = (kind == 0 || kind == 3 || kind == 4 || kind == 5),
						CurrentDepth = kind == 3 ? 2 : (kind == 4 ? 2 : (kind == 5 ? cap : 0)),
						HasNaturalRock = (kind == 2),
						CanRefillPit = (kind == 3 || kind == 4 || kind == 5),
						HasSpoilInReach = (kind == 3),
						SpoilPos = kind == 3 ? new RM_CellPos((i % 6) + 1, i / 6) : default,
					});
				}
				for (int r = 0; r < 6; r++)
				{
					double rk = r / 6.0;
					RM_NatureDecision d = RM_NatureKernel.PickDiggerAct(settings, false, cap, cells, rk, trial * 7 + r);
					casesRead++;
					if (d.Act == RM_NatureActKind.None) continue;

					RM_NatureDiggerCell chosen = cells.Find(c => c.Pos == d.TargetCell);
					// Every act MUST be within pen reach.
					if (!chosen.WithinPenReach)
					{
						violations++;
						Program.Assert(false, "digger picked cell outside pen reach: " + d.Act);
					}
					if (d.Act == RM_NatureActKind.DiggerPit)
					{
						diggerPitCount++;
						if (chosen.InHomeArea || !chosen.CanDigSoil || chosen.CurrentDepth >= cap)
						{
							violations++;
							Program.Assert(false, "digger pit violated home/soil/cap rule: home=" + chosen.InHomeArea + " depth=" + chosen.CurrentDepth + " cap=" + cap);
						}
					}
					else if (d.Act == RM_NatureActKind.DiggerMineRock)
					{
						diggerRockCount++;
						if (!chosen.HasNaturalRock)
						{
							violations++;
							Program.Assert(false, "digger mine picked non-rock cell");
						}
					}
					else if (d.Act == RM_NatureActKind.DiggerRefillPit)
					{
						diggerRefillCount++;
						if (!chosen.CanRefillPit || !chosen.HasSpoilInReach || chosen.CurrentDepth <= 0)
						{
							violations++;
							Program.Assert(false, "digger refill picked pit without spoil or depth");
						}
					}
				}
			}
			Program.Assert(diggerPitCount > 0 && diggerRockCount > 0 && diggerRefillCount > 0,
				"digger sweep did not exercise all three acts: pit=" + diggerPitCount + " rock=" + diggerRockCount + " refill=" + diggerRefillCount);

			// Challenge case: digger penned on stone tiles with built walls, workable soil & rock JUST OUTSIDE pen -> MUST act NONE.
			var tiledPen = new List<RM_NatureDiggerCell>
			{
				new RM_NatureDiggerCell { Pos = new RM_CellPos(1, 1), WithinPenReach = true, CanDigSoil = false, HasNaturalRock = false },
				new RM_NatureDiggerCell { Pos = new RM_CellPos(2, 1), WithinPenReach = true, CanDigSoil = false, HasNaturalRock = false },
				new RM_NatureDiggerCell { Pos = new RM_CellPos(5, 1), WithinPenReach = false, InHomeArea = false, CanDigSoil = true, CurrentDepth = 0 },
				new RM_NatureDiggerCell { Pos = new RM_CellPos(6, 1), WithinPenReach = false, HasNaturalRock = true },
				new RM_NatureDiggerCell { Pos = new RM_CellPos(7, 1), WithinPenReach = false, CurrentDepth = 2, CanRefillPit = true, HasSpoilInReach = true, SpoilPos = new RM_CellPos(8, 1) },
			};
			for (int r = 0; r < 10; r++)
			{
				RM_NatureDecision d = RM_NatureKernel.PickDiggerAct(settings, false, 4, tiledPen, r / 10.0, r);
				casesRead++;
				Program.Assert(d.Act == RM_NatureActKind.None, "penned digger on stone tiles must never act (got " + d.Act + ")");
			}

			// Challenge case: digger loose with rock & pit-with-spoil INSIDE home area -> rock & refill ARE allowed; own pit is NOT.
			var homeOnly = new List<RM_NatureDiggerCell>
			{
				new RM_NatureDiggerCell { Pos = new RM_CellPos(1, 1), WithinPenReach = true, InHomeArea = true, CanDigSoil = true, CurrentDepth = 0 },
				new RM_NatureDiggerCell { Pos = new RM_CellPos(2, 1), WithinPenReach = true, InHomeArea = true, HasNaturalRock = true },
				new RM_NatureDiggerCell { Pos = new RM_CellPos(3, 1), WithinPenReach = true, InHomeArea = true, CurrentDepth = 3, CanRefillPit = true, HasSpoilInReach = true, SpoilPos = new RM_CellPos(4, 1) },
			};
			bool sawHomeRock = false, sawHomeRefill = false;
			for (int r = 0; r < 20; r++)
			{
				RM_NatureDecision d = RM_NatureKernel.PickDiggerAct(settings, false, 4, homeOnly, r / 20.0, r);
				casesRead++;
				Program.Assert(d.Act != RM_NatureActKind.DiggerPit, "digger must NEVER dig own pit inside home area");
				if (d.Act == RM_NatureActKind.DiggerMineRock) sawHomeRock = true;
				if (d.Act == RM_NatureActKind.DiggerRefillPit) sawHomeRefill = true;
			}
			Program.Assert(sawHomeRock && sawHomeRefill, "digger rock mining and pit refill must still act inside home area");

			// Challenge case: pit with NO spoil in reach is NEVER refilled.
			var noSpoilPit = new List<RM_NatureDiggerCell>
			{
				new RM_NatureDiggerCell { Pos = new RM_CellPos(1, 1), WithinPenReach = true, InHomeArea = true, CurrentDepth = 3, CanRefillPit = true, HasSpoilInReach = false },
			};
			RM_NatureDecision noSpoilRes = RM_NatureKernel.PickDiggerAct(settings, false, 4, noSpoilPit, 0.5, 0);
			casesRead++;
			Program.Assert(noSpoilRes.Act == RM_NatureActKind.None, "pit with no spoil in reach must never be refilled");

			// 2. Feller nature randomized map sweep (400 maps x 4 rolls = 1,600 decisions).
			string[] allKinds = { "Plant_TreeOak", "Plant_TreeBirch", "Plant_TreePine", "Plant_TreePoplar" };
			int fellerCutCount = 0, fellerPlantCount = 0;
			for (int trial = 0; trial < 400; trial++)
			{
				var mem = new RM_FelledTreeMemory();
				int memCount = trial % 3; // 0, 1, or 2 remembered kinds (never Plant_TreePoplar, the walled 4th kind!)
				if (memCount >= 1) mem.RecordFelled("Plant_TreeOak");
				if (memCount >= 2) mem.RecordFelled("Plant_TreeBirch");

				var cells = new List<RM_NatureFellerCell>(20);
				for (int i = 0; i < 20; i++)
				{
					bool inPen = rng.Next(2) == 0;
					bool inHome = rng.Next(2) == 0;
					int kind = rng.Next(4); // 0=tree, 1=fertile soil (oak+birch+poplar), 2=sand (no tree grows), 3=pine-only soil
					string[] growable = kind == 1
						? new[] { "Plant_TreeOak", "Plant_TreeBirch", "Plant_TreePoplar" }
						: (kind == 3 ? new[] { "Plant_TreePine" } : Array.Empty<string>());
					cells.Add(new RM_NatureFellerCell
					{
						Pos = new RM_CellPos(i % 5, i / 5),
						WithinPenReach = inPen,
						InHomeArea = inHome,
						HasTree = kind == 0,
						TreeDefName = kind == 0 ? allKinds[rng.Next(3)] : null,
						GrowableTreeDefsHere = growable,
					});
				}
				for (int r = 0; r < 4; r++)
				{
					RM_NatureDecision d = RM_NatureKernel.PickFellerAct(settings, false, mem.RecentDefs, cells, r / 4.0, trial * 5 + r);
					casesRead++;
					if (d.Act == RM_NatureActKind.None) continue;

					RM_NatureFellerCell chosen = cells.Find(c => c.Pos == d.TargetCell);
					if (!chosen.WithinPenReach)
					{
						violations++;
						Program.Assert(false, "feller picked cell outside pen reach: " + d.Act);
					}
					if (d.Act == RM_NatureActKind.FellerCutTree)
					{
						fellerCutCount++;
						if (!chosen.HasTree)
						{
							violations++;
							Program.Assert(false, "feller cut picked cell without tree");
						}
					}
					else if (d.Act == RM_NatureActKind.FellerPlantSapling)
					{
						fellerPlantCount++;
						bool inMem = mem.Contains(d.SaplingTreeDefName);
						bool growableHere = false;
						if (chosen.GrowableTreeDefsHere != null)
						{
							for (int g = 0; g < chosen.GrowableTreeDefsHere.Count; g++)
							{
								if (chosen.GrowableTreeDefsHere[g] == d.SaplingTreeDefName) growableHere = true;
							}
						}
						if (!inMem || !growableHere || d.SaplingTreeDefName == "Plant_TreePoplar")
						{
							violations++;
							Program.Assert(false, "feller planted invalid sapling " + d.SaplingTreeDefName + " inMem=" + inMem + " growable=" + growableHere);
						}
					}
				}
			}
			Program.Assert(fellerCutCount > 0 && fellerPlantCount > 0,
				"feller sweep did not exercise both acts: cut=" + fellerCutCount + " plant=" + fellerPlantCount);

			// Challenge case: feller penned with no trees and sand only, trees just outside fence -> MUST act NONE.
			var treelessPen = new List<RM_NatureFellerCell>
			{
				new RM_NatureFellerCell { Pos = new RM_CellPos(1, 1), WithinPenReach = true, HasTree = false, GrowableTreeDefsHere = Array.Empty<string>() },
				new RM_NatureFellerCell { Pos = new RM_CellPos(5, 1), WithinPenReach = false, HasTree = true, TreeDefName = "Plant_TreeOak" },
				new RM_NatureFellerCell { Pos = new RM_CellPos(6, 1), WithinPenReach = false, HasTree = false, GrowableTreeDefsHere = new[] { "Plant_TreeOak" } },
			};
			RM_NatureDecision penFeller = RM_NatureKernel.PickFellerAct(settings, false, new[] { "Plant_TreeOak" }, treelessPen, 0.5, 0);
			casesRead++;
			Program.Assert(penFeller.Act == RM_NatureActKind.None, "penned feller on treeless sand must never act");

			// Challenge case: feller with tree inside home area -> MUST still fell it (feller ignores home area).
			var homeTree = new List<RM_NatureFellerCell>
			{
				new RM_NatureFellerCell { Pos = new RM_CellPos(1, 1), WithinPenReach = true, InHomeArea = true, HasTree = true, TreeDefName = "Plant_TreeOak" },
			};
			RM_NatureDecision homeCut = RM_NatureKernel.PickFellerAct(settings, false, Array.Empty<string>(), homeTree, 0.5, 0);
			casesRead++;
			Program.Assert(homeCut.Act == RM_NatureActKind.FellerCutTree, "feller must fell trees inside home area too");

			// 3. Switches off silence each nature completely.
			RM_UtilitySettingsSnapshot digOff = settings;
			digOff.DiggerNatureEnabled = false;
			Program.Assert(RM_NatureKernel.PickDiggerAct(digOff, false, 4, homeOnly, 0.5, 0).Act == RM_NatureActKind.None,
				"digger nature off must return None");
			RM_UtilitySettingsSnapshot fellOff = settings;
			fellOff.FellerNatureEnabled = false;
			Program.Assert(RM_NatureKernel.PickFellerAct(fellOff, false, new[] { "Plant_TreeOak" }, homeTree, 0.5, 0).Act == RM_NatureActKind.None,
				"feller nature off must return None");

			// 3b. R_REFILL_A_LEVEL (blind cycle 1, RIMMANDRAKE_FIX_UTILITYCREATURES_REFILL_CHUNK_HALF_LEVEL_FREE): the digger's refill
			// raises a level only when the pit holds a notch of credit, as a colonist's fill: one gravel or crushed ice (credit 2)
			// pays a level, one stone chunk (credit 1) pays half and the level waits for a second chunk. With FlowWorks' fill cost
			// switched off the fill is free, as a colonist's is.
			const int notch = 2;
			casesRead += 6;
			Program.Assert(RM_NatureKernel.RefillRaisesLevel(2, notch, true), "one gravel (credit 2) must raise a level");
			Program.Assert(!RM_NatureKernel.RefillRaisesLevel(1, notch, true), "one chunk (credit 1) must not raise a level: a colonist needs two");
			Program.Assert(RM_NatureKernel.RefillRaisesLevel(1 + 1, notch, true), "a second chunk on the same pit pays the level");
			Program.Assert(!RM_NatureKernel.RefillRaisesLevel(0, notch, true), "no credit raises nothing while the fill costs spoil");
			Program.Assert(RM_NatureKernel.RefillRaisesLevel(0, notch, false) && RM_NatureKernel.RefillRaisesLevel(1, notch, false),
				"with the fill cost off a fill is free, as a colonist's");
			Program.Assert(RM_NatureKernel.RefillRaisesLevel(5, notch, true), "spare credit still pays a level");

			// 4. C_RATE check at shipped default frequency: expected time share < 0.10, and >= 1 act per 2 days with > 99% chance.
			double share = RM_NatureKernel.ExpectedTimeShare(true, RM_UtilitySettingsSnapshot.DefaultDiggerNatureFrequency, 500.0);
			double pRare = RM_NatureKernel.RareTickChance(true, RM_UtilitySettingsSnapshot.DefaultDiggerNatureFrequency);
			double pAtLeastOneIn2Days = 1.0 - Math.Pow(1.0 - pRare, 2 * RM_NatureKernel.RareTicksPerDay);
			casesRead += 2;
			Program.Assert(share > 0.0 && share < 0.10, "C_RATE time share out of range: " + share);
			Program.Assert(pAtLeastOneIn2Days > 0.99, "C_RATE 2-day activity chance too low: " + pAtLeastOneIn2Days);

			Console.WriteLine("METRICS[nature]: cases_read=" + casesRead + " worst_time_share=" + share.ToString("0.0000")
				+ " limit=0.1000 violations=" + violations);
		}
	}
}
