using System;
using System.Collections.Generic;

namespace RimMandrake.UtilityCreatures.SelfTest
{
	/// <summary>
	/// T_SETTINGS_SWITCHES: verifies Mod Settings defaults == shipped behaviour, each switch off alone silences ONLY
	/// its own feature (commands off: no gizmo, natures still run; digger nature off: no own digger acts, commands and
	/// feller nature still run; feller nature off: no own feller acts, commands and digger nature still run), all off
	/// silences everything cleanly, and frequency/speed clamping handles NaN, Infinity, negative, and extreme bounds.
	/// </summary>
	internal static class SettingsKernelChecks
	{
		public static void Run()
		{
			int casesRead = 0;
			int violations = 0;

			Console.WriteLine("RANGE[settings]: all 8 boolean combinations of (commandsEnabled, diggerNatureEnabled, fellerNatureEnabled) "
				+ "x both species x frequency/workSpeed extreme & NaN sweeps + C_SPEED ratio check at default work speed. "
				+ "Leaves out: RimWorld Mod Settings GUI rendering and live all-off load log (covered by LIVE_SETTINGS_PAGE).");

			RM_UtilitySettingsSnapshot def = RM_UtilitySettingsSnapshot.Defaults();
			Program.Assert(def.CommandsEnabled && def.DiggerNatureEnabled && def.FellerNatureEnabled
				&& def.DiggerNatureFrequency == 1f && def.FellerNatureFrequency == 1f
				&& def.CommandWorkSpeedMultiplier == 1f, "shipped defaults must match shipped behaviour");
			casesRead++;

			var diggerPawn = new RM_OrderPawnState
			{
				Role = RM_UtilitySpeciesRole.Digger,
				IsPlayerFaction = true,
				IsSpawned = true,
				HasLearnedSpeciesTrainable = true,
			};
			var fellerPawn = new RM_OrderPawnState
			{
				Role = RM_UtilitySpeciesRole.Feller,
				IsPlayerFaction = true,
				IsSpawned = true,
				HasLearnedSpeciesTrainable = true,
			};
			var digCells = new List<RM_OrderCellInfo>
			{
				new RM_OrderCellInfo { Pos = new RM_CellPos(2, 2), InBounds = true, CanDigGround = true, ColonistCap = 4, ReachableByAnimal = true },
			};
			var treeCells = new List<RM_OrderCellInfo>
			{
				new RM_OrderCellInfo { Pos = new RM_CellPos(3, 3), InBounds = true, HasTree = true, ReachableByAnimal = true },
			};
			var digNatureCells = new List<RM_NatureDiggerCell>
			{
				new RM_NatureDiggerCell { Pos = new RM_CellPos(4, 4), WithinPenReach = true, InHomeArea = false, CanDigSoil = true, CurrentDepth = 0 },
			};
			var fellNatureCells = new List<RM_NatureFellerCell>
			{
				new RM_NatureFellerCell { Pos = new RM_CellPos(5, 5), WithinPenReach = true, HasTree = true, TreeDefName = "Plant_TreeOak" },
			};

			// Exhaustive 2^3 = 8 switch combinations.
			for (int mask = 0; mask < 8; mask++)
			{
				var s = RM_UtilitySettingsSnapshot.Defaults();
				s.CommandsEnabled = (mask & 1) != 0;
				s.DiggerNatureEnabled = (mask & 2) != 0;
				s.FellerNatureEnabled = (mask & 4) != 0;

				RM_GizmoDecision digGizmo = RM_GizmoRuleKernel.Evaluate(new RM_GizmoInput
				{
					Role = RM_UtilitySpeciesRole.Digger,
					IsPlayerFaction = true,
					HasLearnedSpeciesTrainable = true,
					CommandsEnabled = s.CommandsEnabled,
				});
				RM_GizmoDecision fellGizmo = RM_GizmoRuleKernel.Evaluate(new RM_GizmoInput
				{
					Role = RM_UtilitySpeciesRole.Feller,
					IsPlayerFaction = true,
					HasLearnedSpeciesTrainable = true,
					CommandsEnabled = s.CommandsEnabled,
				});
				RM_OrderValidationResult digOrder = RM_OrderValidator.ValidateDrag(diggerPawn, s, digCells);
				RM_OrderValidationResult fellOrder = RM_OrderValidator.ValidateDrag(fellerPawn, s, treeCells);
				RM_NatureDecision digAct = RM_NatureKernel.PickDiggerAct(s, false, 4, digNatureCells, 0.5, 0);
				RM_NatureDecision fellAct = RM_NatureKernel.PickFellerAct(s, false, Array.Empty<string>(), fellNatureCells, 0.5, 0);
				double digChance = RM_NatureKernel.RareTickChance(s.DiggerNatureEnabled, s.DiggerNatureFrequency);
				double fellChance = RM_NatureKernel.RareTickChance(s.FellerNatureEnabled, s.FellerNatureFrequency);
				casesRead += 8;

				bool ok = digGizmo.ShowCommandGizmo == s.CommandsEnabled
					&& fellGizmo.ShowCommandGizmo == s.CommandsEnabled
					&& digOrder.Accepted == s.CommandsEnabled
					&& fellOrder.Accepted == s.CommandsEnabled
					&& (digAct.Act != RM_NatureActKind.None) == s.DiggerNatureEnabled
					&& (fellAct.Act != RM_NatureActKind.None) == s.FellerNatureEnabled
					&& (digChance > 0.0) == s.DiggerNatureEnabled
					&& (fellChance > 0.0) == s.FellerNatureEnabled;
				if (!ok)
				{
					violations++;
					Program.Assert(false, "switch isolation failed for mask=" + mask);
				}
			}

			// Frequency & speed slider clamping across extremes + NaN + Infinity.
			float[] probes = { float.NaN, float.NegativeInfinity, float.PositiveInfinity, -10f, 0f, 0.05f, 0.1f, 0.5f, 1f, 2f, 5f, 100f };
			foreach (float v in probes)
			{
				float f = RM_UtilitySettingsSnapshot.ClampFrequency(v);
				float w = RM_UtilitySettingsSnapshot.ClampWorkSpeed(v);
				casesRead += 2;
				Program.Assert(f >= RM_UtilitySettingsSnapshot.MinFrequency && f <= RM_UtilitySettingsSnapshot.MaxFrequency,
					"ClampFrequency out of range for " + v + " -> " + f);
				Program.Assert(w >= RM_UtilitySettingsSnapshot.MinWorkSpeed && w <= RM_UtilitySettingsSnapshot.MaxWorkSpeed,
					"ClampWorkSpeed out of range for " + v + " -> " + w);
			}

			// Frequency monotonicity: higher frequency -> strictly higher rare-tick chance.
			double cLow = RM_NatureKernel.RareTickChance(true, RM_UtilitySettingsSnapshot.MinFrequency);
			double cDef = RM_NatureKernel.RareTickChance(true, 1f);
			double cHigh = RM_NatureKernel.RareTickChance(true, RM_UtilitySettingsSnapshot.MaxFrequency);
			casesRead++;
			Program.Assert(cLow < cDef && cDef < cHigh, "frequency slider must monotonically increase rare-tick chance");

			// C_SPEED offline check: at default multiplier 1.0, animal takes <= 0.5x of skill-20 colonist work ticks.
			double digRatio = RM_WorkSpeedKernel.ColonistSkill20MiningSpeed / (RM_WorkSpeedKernel.EffectiveDigWorkPerTick(RM_WorkSpeedKernel.BaseSpeciesWorkSpeed, 1f) / RM_WorkSpeedKernel.DigWorkPerTickAtSpeedOne);
			double fellRatio = RM_WorkSpeedKernel.ColonistSkill20PlantSpeed / RM_WorkSpeedKernel.EffectiveFellWorkPerTick(RM_WorkSpeedKernel.BaseSpeciesWorkSpeed, 1f);
			double worstSpeedRatio = Math.Max(digRatio, fellRatio);
			casesRead += 2;
			Program.Assert(worstSpeedRatio <= 0.5, "C_SPEED work time ratio exceeds 0.5: " + worstSpeedRatio);

			Console.WriteLine("METRICS[settings]: cases_read=" + casesRead + " worst_speed_ratio=" + worstSpeedRatio.ToString("0.000")
				+ " limit=0.500 violations=" + violations);
		}
	}
}
