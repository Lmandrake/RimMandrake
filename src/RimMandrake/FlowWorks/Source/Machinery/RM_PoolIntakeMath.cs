using System;
using System.Globalization;

namespace RimMandrake.FlowWorks.Machinery
{
	// pool_intake_feeds_pump (FlowWorks 0.2.0; design: pipes_at_pits_offline_study_2026-11-30.md Part 3):
	// A fixed intake building placed in a deep pool or wet dug cell (touching a standable shore square so colonists can build it),
	// joined 8-way to pipes, acting as a fixed Intake port for pumps on its network. Draws nothing without a working pump on the
	// network, stops when the pool surface falls past the pump's lift or the intake stands exposed, and reports why on inspect.
	// Verse-free: compiled into Source/SelfTest (PoolIntakeChecks.cs).
	public static class RM_PoolIntakeMath
	{
		public const string DefName = "RM_PoolIntake";

		/// <summary>Where a pool intake may be placed: on any drawable liquid cell (deep/shallow water or wet dug cell)
		/// that touches at least one standable square so a builder can reach it. Null = allowed.</summary>
		public static string PlacementRefusal(bool hasLiquid, bool hasAdjacentStandable, bool poolIntakeOn)
		{
			if (!poolIntakeOn)
				return "Pool intakes are switched off in Mod Settings.";
			if (!hasLiquid)
				return "A pool intake must stand in liquid (a deep pool, pond or wet dug cell).";
			if (!hasAdjacentStandable)
				return "A pool intake must touch a standable shore square so colonists can build it.";
			return null;
		}

		/// <summary>Whether an intake can feed a pump right now: switch on, at least one working pump on its network,
		/// liquid present at the intake, and pool surface within the best working pump's lift depth.</summary>
		public static bool CanDraw(bool poolIntakeOn, bool hasWorkingPump, bool hasLiquid, float bestPumpLiftMetres, double surfaceMetres)
		{
			if (!poolIntakeOn || !hasWorkingPump || !hasLiquid) return false;
			if (bestPumpLiftMetres <= 0f) return false;
			return RM_PumpRate.CanLift(bestPumpLiftMetres, surfaceMetres);
		}

		/// <summary>Why the intake is not drawing, or null when it is actively feeding a pump.</summary>
		public static string StopReason(bool poolIntakeOn, bool hasWorkingPump, bool hasLiquid, float bestPumpLiftMetres, double surfaceMetres)
		{
			if (!poolIntakeOn)
				return "Pool intakes are switched off in Mod Settings.";
			if (!hasWorkingPump)
				return "Idle: no working pump on this network.";
			if (!hasLiquid)
				return "Stopped: intake exposed (no liquid here).";
			if (bestPumpLiftMetres <= 0f || !RM_PumpRate.CanLift(bestPumpLiftMetres, surfaceMetres))
			{
				CultureInfo inv = CultureInfo.InvariantCulture;
				return "Stopped: pool surface (" + surfaceMetres.ToString("0.0", inv) + " m) below pump lift ("
					+ Math.Max(0f, bestPumpLiftMetres).ToString("0.0", inv) + " m).";
			}
			return null;
		}

		/// <summary>Inspect line shown on the pool intake building.</summary>
		public static string InspectLine(bool poolIntakeOn, bool hasWorkingPump, bool hasLiquid, float bestPumpLiftMetres, double surfaceMetres)
		{
			string why = StopReason(poolIntakeOn, hasWorkingPump, hasLiquid, bestPumpLiftMetres, surfaceMetres);
			if (why != null) return why;
			CultureInfo inv = CultureInfo.InvariantCulture;
			return "Active: feeding pump (surface " + surfaceMetres.ToString("0.0", inv)
				+ " m, lift " + bestPumpLiftMetres.ToString("0.0", inv) + " m).";
		}
	}
}
