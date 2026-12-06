using System;

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>
	/// fountain_runs_and_returns (FlowWorks 0.2.0):
	/// Pure closed-loop fountain hydraulics: jet height rises with pump supply and is strictly capped by the player-set
	/// maximum head; the basin catches fall and spills over its V-notch into an adjacent ditch (or ground spill);
	/// an intake + pump returns ditch liquid to the tank; freezing halts flow; total volume is conserved exactly.
	/// Verse-free: compiled into Source/SelfTest (FountainLoopChecks.cs).
	/// </summary>
	public enum FountainDesign
	{
		TieredBowl = 0,    // Design A
		SpoutPillar = 1,   // Design B
		CairnSpring = 2,   // Design C
	}

	public static class RM_FountainLoopMath
	{
		public struct FountainState
		{
			public long SourceTankDl;
			public long BasinDl;
			public long DitchDl;
			public long ReturnTankDl;
			public long SpilledDl;
			public long BasinCapacityDl;
			public float JetHeightCells;
			public bool Frozen;

			public long TotalAccountedDl => SourceTankDl + BasinDl + DitchDl + ReturnTankDl + SpilledDl;
		}

		/// <summary>Jet height (cells above spout) as a strictly increasing function of supplyRatio (0..4.5x+),
		/// strictly capped by maxHeadCells. Returns 0 when frozen or dry.</summary>
		public static float JetHeightForSupply(FountainDesign design, float supplyRatio, float maxHeadCells, bool frozen)
		{
			if (frozen || supplyRatio <= 0f || maxHeadCells <= 0f)
			{
				return 0f;
			}
			// Base throw calibrated to fountain_round2_2026-11-30.md:
			// unbounded 4.5x -> ~1.03 cells on A, ~0.58 on B, ~0.46 on C (C adds relief jet above 1.0x).
			float scale = design == FountainDesign.TieredBowl ? 0.34f
				: design == FountainDesign.SpoutPillar ? 0.20f : 0.14f;
			float raw = scale * (float)Math.Pow(supplyRatio, 0.74);
			if (design == FountainDesign.CairnSpring && supplyRatio > 1.0f)
			{
				raw += 0.08f * (supplyRatio - 1.0f) / 3.5f; // relief jet above 1x
			}
			return raw > maxHeadCells ? maxHeadCells : raw;
		}

		/// <summary>fountain_liquid_reads_by_motion: the supply ratio the fountain's look reads after a cycle. A frozen cycle draws
		/// nothing, yet the fountain is still fed (a working pump and its liquid on hand), so its look reads what it is fed
		/// (<paramref name="fedDl"/>: the pump's offer, capped by the stock) and shows ice; a thawed cycle reads its draw. Nothing
		/// fed: 0 (dry).</summary>
		public static float LookSupplyRatio(bool frozen, long drawnDl, long fedDl, float nominalCycleDl = 1000f)
		{
			if (nominalCycleDl <= 0f)
			{
				return 0f;
			}
			long dl = frozen ? Math.Max(0L, fedDl) : Math.Max(0L, drawnDl);
			return dl / nominalCycleDl;
		}

		/// <summary>Steps one cycle of the fountain loop with exact volume conservation:
		/// source tank -> fountain jet -> basin (up to BasinCapacityDl) -> V-notch spill -> ditch (if present) ->
		/// return tank (up to intakeReturnCapDl), or ground spill if no ditch return.</summary>
		public static void StepCycle(
			ref FountainState st,
			FountainDesign design,
			long pumpOfferDl,
			long intakeReturnCapDl,
			float maxHeadCells,
			float ambientC,
			float freezePointC,
			bool hasDitchReturn,
			float nominalCycleDl = 1000f)
		{
			st.Frozen = ambientC <= freezePointC;
			if (st.Frozen)
			{
				st.JetHeightCells = 0f;
				return;
			}

			long offer = Math.Max(0L, pumpOfferDl);
			long drawn = Math.Min(offer, Math.Max(0L, st.SourceTankDl));
			st.SourceTankDl -= drawn;

			float supplyRatio = nominalCycleDl > 0f ? drawn / nominalCycleDl : 0f;
			st.JetHeightCells = JetHeightForSupply(design, supplyRatio, maxHeadCells, false);

			// Basin catches drawn liquid; overflow exits through V-notch
			long cap = Math.Max(0L, st.BasinCapacityDl);
			long basinTotal = st.BasinDl + drawn;
			long notchOut = basinTotal > cap ? basinTotal - cap : 0L;
			st.BasinDl = basinTotal - notchOut;

			if (hasDitchReturn)
			{
				st.DitchDl += notchOut;
				long ret = Math.Min(st.DitchDl, Math.Max(0L, intakeReturnCapDl));
				st.DitchDl -= ret;
				st.ReturnTankDl += ret;
			}
			else
			{
				st.SpilledDl += notchOut;
			}
		}
	}
}
