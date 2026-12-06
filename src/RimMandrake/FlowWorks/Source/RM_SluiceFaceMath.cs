using System;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// water_reaches_shut_sluice_face (FlowWorks 0.2.0):
	/// Against a shut sluice the water reaches the gate's panel on the wet side with no bare dirt gap,
	/// for every gate turn (rot 0/2 = E-W panel parting South lo / North hi; rot 1/3 = N-S panel parting West lo / East hi),
	/// even when the shut sluice's own cell holds note == 0 because flow sealed at the panel.
	/// Verse-free: compiled into Source/SelfTest (SluiceFaceChecks.cs).
	/// </summary>
	public static class RM_SluiceFaceMath
	{
		/// <summary>True when rot is side-view (rot 1 East or 3 West: panel runs N-S, parting West=lo and East=hi).
		/// False when rot is face-on (rot 0 North or 2 South: panel runs E-W, parting South=lo and North=hi).</summary>
		public static bool IsSideView(int rot) => rot == 1 || rot == 3;

		/// <summary>Compute the effective water note and drawn wet window [wx0, wx1] x [wz0, wz1] on a shut sluice cell.
		/// Returns true when water should be drawn on the sluice cell (reaching right up to the panel at 0.5 on the wet side).</summary>
		public static bool SluiceWetReach(int rot, int selfNote, int loNote, int hiNote,
			out int drawNote, out bool drawsWetHalf, out float wx0, out float wx1, out float wz0, out float wz1)
		{
			wx0 = wz0 = 0f;
			wx1 = wz1 = 1f;
			bool loWet = loNote > 0;
			bool hiWet = hiNote > 0;

			if (selfNote > 0)
			{
				drawNote = selfNote;
				if (loWet != hiWet)
				{
					RM_PitReliefMath.SluiceHalf(rot, loWet, hiWet, out wx0, out wx1, out wz0, out wz1);
					drawsWetHalf = true;
				}
				else
				{
					drawsWetHalf = false;
				}
				return true;
			}

			// selfNote == 0: flow sealed at the panel, so the sluice cell itself has 0 water.
			// If at least one adjacent side across the panel holds water, draw water up to the panel on the wet side(s)!
			if (!loWet && !hiWet)
			{
				drawNote = 0;
				drawsWetHalf = false;
				return false;
			}

			drawNote = Math.Max(loNote, hiNote);
			if (loWet != hiWet)
			{
				RM_PitReliefMath.SluiceHalf(rot, loWet, hiWet, out wx0, out wx1, out wz0, out wz1);
				drawsWetHalf = true;
			}
			else
			{
				drawsWetHalf = false;
			}
			return true;
		}
	}
}
