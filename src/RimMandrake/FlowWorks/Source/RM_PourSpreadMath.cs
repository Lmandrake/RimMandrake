using System;
using System.Collections.Generic;
using static RimMandrake.FlowWorks.RM_SheetMath;
using static RimMandrake.FlowWorks.RM_FilmMath;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// pour_spreads_inspect_tells (FlowWorks 0.2.0; item RIMMANDRAKE_ANIMATE_POUR_SPILL_SHEET_ARRIVES_ALL_AT_ONCE):
	/// A pour lands as a bulge at its origin cell and spreads outward over pulses at each liquid's own pace
	/// (driven by FluidDef.ticksPerTile: water ~60 spreads quickly, tar ~300 creeps slowly as a taller bulge).
	/// Conserves volume to the exact decilitre and records Cause.Spill so inspect reads wetness, source and plant draw.
	/// Verse-free: compiled into Source/SelfTest (PourSpreadChecks.cs).
	/// </summary>
	public static class RM_PourSpreadMath
	{
		public const int DefaultWaterTicksPerTile = 60;
		public const int DefaultTarTicksPerTile = 300;

		/// <summary>Fraction of excess above retention that leaves a cell per pulse for a liquid with
		/// <paramref name="ticksPerTile"/> viscosity. Monotonically slower for higher ticksPerTile (tar slower than water).</summary>
		public static double SpreadSharePerPulse(int ticksPerTile, int pulseTicks)
		{
			if (pulseTicks <= 0) return 0.0;
			int tpt = Math.Max(15, ticksPerTile <= 0 ? DefaultWaterTicksPerTile : ticksPerTile);
			double raw = (pulseTicks / (double)tpt) * 0.15;
			if (raw < 0.04) return 0.04;
			if (raw > 0.55) return 0.55;
			return raw;
		}

		/// <summary>Deposit a pour as an initial bulge at <paramref name="originCell"/> (never instantaneously flattened).
		/// Returns the decilitres accepted. Sets Cause.Spill when cause array is provided.</summary>
		public static int PourBulge(State s, World w, Params p, int originCell, int amountDl, byte fluid, Cause[] cause)
		{
			if (s == null || w == null || amountDl <= 0 || fluid == 0) return 0;
			if (originCell < 0 || originCell >= s.Dl.Length) return 0;
			if (!World.HoldsSheet(w.Kinds[originCell])) return 0;
			if (s.Fluid[originCell] != 0 && s.Fluid[originCell] != fluid) return 0;
			int cap = Math.Max(p.SheetCapDl, amountDl);
			int room = Math.Max(0, cap - s.Dl[originCell]);
			int add = Math.Min(amountDl, room);
			if (add <= 0) return 0;
			s.Dl[originCell] += add;
			s.Fluid[originCell] = fluid;
			s.Tiers[originCell] = NextTier(s.Tiers[originCell], s.Dl[originCell], p);
			s.In[(int)Source.Pump] += add;
			if (cause != null && originCell < cause.Length) cause[originCell] = Cause.Spill;
			return add;
		}

		/// <summary>Advance one paced spread step for <paramref name="fluid"/> across the grid, moving at most
		/// <see cref="SpreadSharePerPulse"/> of each wet cell's excess above retention into lower 4-neighbours.
		/// Exact integer decilitre conservation: sum(Dl) before == sum(Dl) after. Returns total dL moved.</summary>
		public static long StepPourSpread(State s, World w, Params p, byte fluid, int ticksPerTile, int pulseTicks, Cause[] cause)
		{
			if (s == null || w == null || fluid == 0) return 0;
			double share = SpreadSharePerPulse(ticksPerTile, pulseTicks);
			if (share <= 0.0) return 0;

			int n = s.Dl.Length;
			var delta = new int[n];
			long moved = 0;
			int retention = p.RetentionDl;

			for (int c = 0; c < n; c++)
			{
				if (s.Fluid[c] != fluid || s.Tiers[c] == Tier.Ice) continue;
				int dl = s.Dl[c];
				int excess = dl - retention;
				if (excess <= 0) continue;

				// Collect lower 4-neighbours that can hold this fluid
				int count = 0;
				int n0 = -1, n1 = -1, n2 = -1, n3 = -1;
				long diffSum = 0;
				for (int dir = 0; dir < 4; dir++)
				{
					int j = Neighbour(w.W, w.H, c, dir);
					if (j < 0 || !World.HoldsSheet(w.Kinds[j])) continue;
					if (s.Fluid[j] != 0 && s.Fluid[j] != fluid) continue;
					if (s.Tiers[j] == Tier.Ice) continue;
					int diff = dl - s.Dl[j];
					if (diff <= 1) continue;
					if (count == 0) n0 = j;
					else if (count == 1) n1 = j;
					else if (count == 2) n2 = j;
					else n3 = j;
					count++;
					diffSum += diff;
				}
				if (count == 0 || diffSum <= 0) continue;

				int budget = (int)Math.Floor(excess * share);
				if (budget <= 0) budget = 1;
				int maxSafe = (int)(diffSum / (count + 1));
				if (maxSafe <= 0) maxSafe = 1;
				int send = Math.Min(budget, maxSafe);
				if (send > excess) send = excess;
				if (send <= 0) continue;

				int per = send / count;
				int rem = send % count;
				int[] nbrs = { n0, n1, n2, n3 };
				for (int k = 0; k < count; k++)
				{
					int give = per + (k < rem ? 1 : 0);
					if (give <= 0) continue;
					delta[c] -= give;
					delta[nbrs[k]] += give;
					moved += give;
				}
			}

			for (int c = 0; c < n; c++)
			{
				if (delta[c] == 0) continue;
				s.Dl[c] += delta[c];
				if (s.Dl[c] > 0)
				{
					s.Fluid[c] = fluid;
					s.Tiers[c] = NextTier(s.Tiers[c], s.Dl[c], p);
					if (cause != null && c < cause.Length && cause[c] == Cause.None) cause[c] = Cause.Spill;
				}
				else
				{
					s.Dl[c] = 0;
					s.Fluid[c] = 0;
					s.Tiers[c] = Tier.None;
				}
			}
			return moved;
		}
	}
}
