using System;

namespace RimMandrake.Utinni.UtinniPatches
{
	// The arithmetic of the geothermal field, with no game type in it (Source/SelfTest compiles this same file).
	// Two rulings: how often, by the distance from the day side's mountain ranges, zero from the terminator on
	// (2026-09-07); and only where that heat meets water (2026-12-24). Truestore page: design/truestore/geysers_and_vents.md.
	public static class GeothermalDensityKernel
	{
		public const float TerminatorArc = 90f;

		// Fewer cells of open water than this on a map is a puddle, not a water that a hot ground could throw up.
		public const int LeastWaterCells = 25;

		// 0..1. arc: degrees from the point under the sun; below 0 = no planet known, so the game's own count stands.
		// ownHeat: 0..1, how mountainous the tile is itself. nearestRangeDeg: degrees to the nearest day-side range,
		// below 0 = there is none. falloffDeg: the distance over which the field drops to 1/e.
		public static float Density(float arc, float ownHeat, float nearestRangeDeg, float falloffDeg, int waterCells)
		{
			if (arc < 0f)
			{
				return 1f;
			}
			if (arc >= TerminatorArc || waterCells < LeastWaterCells)
			{
				return 0f;
			}
			float near = nearestRangeDeg < 0f ? 0f : (float)Math.Exp(-nearestRangeDeg / falloffDeg);
			return Math.Max(0f, Math.Min(1f, Math.Max(ownHeat, near)));
		}
	}
}
