using System;

namespace RimMandrake.LanternDeeps
{
	// The arithmetic behind the Deep's ground, free of Verse so the offline selftest compiles this file
	// alone (Source/SelfTest).
	public static class RM_DeepGroundKernel
	{
		// The value that the best `share` of `values` reach: Round(share * n) of them are >= the answer (more only when
		// equal values straddle the cut). A map is far smaller than one lobe of the game's rock noise, so a fixed cut
		// gives one cave all crystal and the next none; a cut taken from the cave's own values gives every cave its share.
		public static float ShareThreshold(float[] values, float share)
		{
			if (values == null || values.Length == 0 || share <= 0f)
			{
				return float.MaxValue;
			}
			float[] sorted = (float[])values.Clone();
			Array.Sort(sorted);
			int take = (int)Math.Round(Math.Min(1f, share) * sorted.Length);
			return take <= 0 ? float.MaxValue : sorted[sorted.Length - take];
		}
	}
}
