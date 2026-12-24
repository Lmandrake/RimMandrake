using System;
using RimMandrake.Utinni.UtinniPatches;

// Offline checks of the geothermal field: the production kernel, compiled straight in.
static class Program
{
	private static int failed;

	private static void Check(string what, bool ok)
	{
		Console.WriteLine((ok ? "ok    " : "FAIL  ") + what);
		if (!ok) failed++;
	}

	private static float D(float arc = 40f, float own = 0.15f, float near = 5f, float falloff = 20f, int water = 500)
	{
		return GeothermalDensityKernel.Density(arc, own, near, falloff, water);
	}

	private static int Main()
	{
		Check("a mountain tile of the day side with a river has the full count", D(own: 1f) == 1f);
		Check("the same tile with no water has none", D(own: 1f, water: 0) == 0f);
		Check("a puddle is no water", D(own: 1f, water: GeothermalDensityKernel.LeastWaterCells - 1) == 0f);
		Check("the least water counts", D(own: 1f, water: GeothermalDensityKernel.LeastWaterCells) == 1f);
		Check("nearer the range is more", D(near: 2f) > D(near: 10f) && D(near: 10f) > D(near: 30f));
		Check("one falloff away is 1/e", Math.Abs(D(own: 0f, near: 20f) - 0.3679f) < 0.001f);
		Check("one falloff away is 1/e for another falloff too", Math.Abs(D(own: 0f, near: 40f, falloff: 40f) - 0.3679f) < 0.001f);
		Check("wider falloff reaches farther", D(own: 0f, near: 20f, falloff: 40f) > D(own: 0f, near: 20f, falloff: 10f));
		Check("a flat tile keeps its own small share far from every range", D(near: 170f) == 0.15f);
		Check("a planet with no range leaves only the tile's own share", D(near: -1f) == 0.15f);
		Check("zero at the terminator", D(arc: 90f, own: 1f) == 0f);
		Check("zero on the night side", D(arc: 150f, own: 1f, near: 0f) == 0f);
		Check("just before the terminator it still counts", D(arc: 89.9f, own: 1f) == 1f);
		Check("a dry tile directly under the sun has none", D(arc: 0f, own: 1f, water: 0) == 0f);
		Check("no planet known: the game's own count, dry or wet", D(arc: -1f, water: 0) == 1f && D(arc: -1f) == 1f);
		bool inside = true;
		for (float a = 0f; a < 180f; a += 7f)
			for (float n = -1f; n < 180f; n += 11f)
				for (float o = 0f; o <= 1f; o += 0.25f)
				{
					float d = D(a, o, n);
					inside &= d >= 0f && d <= 1f && !float.IsNaN(d);
				}
		Check("always between 0 and 1", inside);
		Console.WriteLine(failed == 0 ? "PASS" : "FAILED: " + failed);
		return failed == 0 ? 0 : 1;
	}
}
