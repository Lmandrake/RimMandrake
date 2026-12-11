using System;

namespace RimMandrake.FlowWorks.Sheet
{
	/// <summary>
	/// pour_spreads_inspect_tells (FlowWorks 0.2.0): the tint of a spilled sheet of a liquid other than water.
	/// The sheet is a flat quad over the ground (SectionLayer_RMSheetWater), so its colour must be the LIQUID's own colour
	/// (LiquidDef.color: tar near black), not its fill terrain's <c>color</c>: that is a tint multiplied into a dark water
	/// texture (tar's brim terrain is mid-grey 86,82,88), and laid flat it read as a pale grey film (live look 2026-12-11,
	/// station "two pours"). How much of the ground shows through follows the liquid's clarity (its surface look's
	/// seeThrough: 0 = opaque, tar, oil, slime): an opaque liquid covers the ground almost wholly from the sheet tier up,
	/// a clear one keeps the translucent tints. Deeper tiers are more opaque. Verse-free (SelfTest SheetTintChecks.cs).
	/// </summary>
	public static class RM_SheetTintMath
	{
		/// <summary>Alpha of a clear liquid per tier (Film, Sheet, Pool): the tints the sheet shipped with.</summary>
		public static readonly float[] ClearAlpha = { 0.30f, 0.55f, 0.72f };

		/// <summary>Alpha of an opaque liquid per tier (Film, Sheet, Pool): a film still shows a little ground.</summary>
		public static readonly float[] OpaqueAlpha = { 0.62f, 0.86f, 0.95f };

		/// <summary>The sheet colour for a liquid of colour (r,g,b) and clarity 0..1 at tier 1 (film), 2 (sheet) or 3
		/// (pool). A tier outside 1..3 gives alpha 0 (nothing drawn).</summary>
		public static void Tint(float r, float g, float b, float clarity, int tier, out float outR, out float outG, out float outB, out float outA)
		{
			outR = Clamp01(r);
			outG = Clamp01(g);
			outB = Clamp01(b);
			if (tier < 1 || tier > 3)
			{
				outA = 0f;
				return;
			}
			float c = float.IsNaN(clarity) ? 0f : Clamp01(clarity);
			int i = tier - 1;
			outA = OpaqueAlpha[i] + (ClearAlpha[i] - OpaqueAlpha[i]) * c;
		}

		/// <summary>The colour the player sees: the sheet laid over ground of colour (gr,gg,gb). For the checks.</summary>
		public static void Over(float r, float g, float b, float a, float gr, float gg, float gb, out float sr, out float sg, out float sb)
		{
			sr = r * a + gr * (1f - a);
			sg = g * a + gg * (1f - a);
			sb = b * a + gb * (1f - a);
		}

		public static float Luma(float r, float g, float b) => 0.2126f * r + 0.7152f * g + 0.0722f * b;

		private static float Clamp01(float v) => v < 0f ? 0f : v > 1f ? 1f : v;
	}
}
