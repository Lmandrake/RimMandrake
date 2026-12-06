using System;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// swale_soaks_and_enriches (FlowWorks 0.2.0):
	/// RM_Swale is a buildable soaking floor (TerrainDef), not a Building ThingDef. A swale cell soaks water strictly
	/// faster than plain soil and, while fed with water, walks eligible neighbours up the fertility ladder
	/// (Sand -> Soil -> SoilRich) over time, never past the top rung and never while dry.
	/// Verse-free: compiled into Source/SelfTest (SwaleFloorChecks.cs).
	/// </summary>
	public static class RM_SwaleFloorMath
	{
		public const string SwaleTerrainDefName = "RM_Swale";
		public const float SwaleSoakMultiplier = 3.0f;
		public const float DefaultRadius = 2.9f;
		public const int DefaultTicksPerStep = 60000;
		public static readonly string[] DefaultLadder = { "Sand", "Soil", "SoilRich" };

		/// <summary>Soak rate in cm/day: a swale floor soaks faster than plain soil.</summary>
		public static float SoakCmPerDay(bool isSwaleFloor, float plainSoilSoakCmPerDay)
		{
			float baseRate = Math.Max(0f, plainSoilSoakCmPerDay);
			if (!isSwaleFloor) return baseRate;
			return Math.Max(baseRate * SwaleSoakMultiplier, baseRate + 2.0f);
		}

		/// <summary>Next rung on the fertility ladder, or -1 if off the ladder or already at the top cap.</summary>
		public static int NextFertilityRung(int currentRung, int ladderLength)
		{
			if (currentRung < 0 || currentRung >= ladderLength - 1) return -1;
			return currentRung + 1;
		}

		/// <summary>Advances swale enrichment progress over elapsedTicks; returns how many enrichment steps are earned.
		/// Never advances while disabled or dry.</summary>
		public static int StepEnrichment(bool swaleEnabled, bool isFed, float rateMultiplier,
			int elapsedTicks, int ticksPerStep, ref float progress)
		{
			if (!swaleEnabled || !isFed || elapsedTicks <= 0 || ticksPerStep <= 0 || rateMultiplier <= 0f)
			{
				return 0;
			}
			progress += elapsedTicks * rateMultiplier;
			int steps = 0;
			while (progress >= ticksPerStep)
			{
				progress -= ticksPerStep;
				steps++;
			}
			return steps;
		}
	}
}
