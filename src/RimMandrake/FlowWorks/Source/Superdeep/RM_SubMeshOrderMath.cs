using System.Collections.Generic;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// one_still_surface / fill_level_legible / inv_looks (live look LOOK-FlowWorks-live_game-1-805b2d, 2026-12-11): the judge
	/// saw one still body of water drawn in two tones split along the 17 x 17 map-section lines (station 31's moat dark navy
	/// north of z 68, light blue south of it). The game state was the same on both sides (one terrain, one depth, one level).
	/// The pit walls layer (SectionLayer_RMExcavationWalls) makes one sub-mesh per material, in the order its cells first ask
	/// for each, and RimWorld 1.7 (Waylith) draws a layer's sub-meshes in that list order: moving the floor shade's material
	/// to a later render queue live changed nothing. So a section whose first dug square was wet made the water sheet before
	/// the floor shade and drew the shade over the sheet (dark navy); a section with a dry square first drew the sheet last
	/// (light blue). The layer now puts its sub-meshes in render-queue order before it finalizes them, the order the queues
	/// were chosen for (RM_FaceMaterial: faces 2440 .. tint 2446 .. sheet 2449), whatever square came first.
	/// Verse-free: compiled into Source/SelfTest (WalkRefusals1211Checks.cs).
	/// </summary>
	public static class RM_SubMeshOrderMath
	{
		/// <summary>The indices of <paramref name="queues"/> in ascending queue order; equal queues keep their order (stable).</summary>
		public static int[] ByQueue(IList<int> queues)
		{
			int n = queues.Count;
			int[] order = new int[n];
			for (int i = 0; i < n; i++)
			{
				order[i] = i;
			}
			for (int i = 1; i < n; i++)
			{
				int k = order[i];
				int j = i - 1;
				while (j >= 0 && queues[order[j]] > queues[k])
				{
					order[j + 1] = order[j];
					j--;
				}
				order[j + 1] = k;
			}
			return order;
		}

		/// <summary>True when <paramref name="queues"/> is already in draw order (non-decreasing).</summary>
		public static bool InQueueOrder(IList<int> queues)
		{
			for (int i = 1; i < queues.Count; i++)
			{
				if (queues[i] < queues[i - 1])
				{
					return false;
				}
			}
			return true;
		}
	}
}
