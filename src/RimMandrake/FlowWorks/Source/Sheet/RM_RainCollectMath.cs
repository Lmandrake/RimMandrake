using System;

namespace RimMandrake.FlowWorks.Sheet
{
	/// <summary>
	/// rain_fills_open_moat_and_tank (FlowWorks 0.2.0):
	/// Heavy rain and black rain (same rule, read from weather rate/def — never biome) raise open moats, cuts, and open
	/// water/unset tanks up to the last space before spill. Roofs block collection. Tanks holding or set to a non-water
	/// liquid (e.g. chemfuel) take no rain. Accumulation runs in continuous double over elapsed ticks; integer rounding
	/// happens only at the drawing/ledger boundary.
	/// Verse-free: compiled into Source/SelfTest (RainCollectChecks.cs).
	/// </summary>
	public static class RM_RainCollectMath
	{
		public const float HeavyRainMinRate = 0.75f;
		public const double DefaultLitresPerCellPerDay = 2000.0;
		public const double TicksPerDay = 60000.0;
		public const double DlPerLitre = 10.0;
		public const string FreshWaterLiquidDefName = "RM_Liquid_FreshWater";

		/// <summary>True when weather is heavy rain (rainRate >= 0.75) or black rain (same collection rule as heavy rain).</summary>
		public static bool IsHeavyOrBlackRain(float rainRate, string weatherDefName)
		{
			if (rainRate >= HeavyRainMinRate)
			{
				return true;
			}
			return !string.IsNullOrEmpty(weatherDefName)
				&& weatherDefName.IndexOf("BlackRain", StringComparison.OrdinalIgnoreCase) >= 0;
		}

		/// <summary>Effective rain rate for collection: black rain fills precisely the same as heavy rain (>= 1.0).</summary>
		public static double EffectiveRainRate(float rainRate, string weatherDefName)
		{
			if (!IsHeavyOrBlackRain(rainRate, weatherDefName))
			{
				return 0.0;
			}
			return Math.Max(rainRate, 1.0);
		}

		/// <summary>Exact collected litres over elapsedTicks across footprintCells, with zero intermediate rounding.
		/// Roofs block collection completely.</summary>
		public static double CollectLitresExact(bool enabled, bool roofed, float rainRate, string weatherDefName,
			int elapsedTicks, int footprintCells, double litresPerCellPerDay = DefaultLitresPerCellPerDay)
		{
			if (!enabled || roofed || elapsedTicks <= 0 || footprintCells <= 0 || litresPerCellPerDay <= 0.0)
			{
				return 0.0;
			}
			double eff = EffectiveRainRate(rainRate, weatherDefName);
			if (eff <= 0.0)
			{
				return 0.0;
			}
			return eff * litresPerCellPerDay * footprintCells * (elapsedTicks / TicksPerDay);
		}

		/// <summary>Exact decilitres added to an open moat/cut up to capacityDl (the last space before spill).
		/// Excess beyond capacityDl is returned in spilledDl so nothing disappears or overfills.</summary>
		public static double FillCutExact(double currentDl, double capacityDl, double incomingDl, out double spilledDl)
		{
			spilledDl = 0.0;
			if (incomingDl <= 0.0 || capacityDl <= currentDl)
			{
				spilledDl = Math.Max(0.0, incomingDl);
				return currentDl;
			}
			double room = capacityDl - currentDl;
			if (incomingDl <= room)
			{
				return currentDl + incomingDl;
			}
			spilledDl = incomingDl - room;
			return capacityDl;
		}

		/// <summary>Rounding occurs ONLY at the drawing/ledger boundary.</summary>
		public static long DrawBoundaryDl(double exactDl)
		{
			if (exactDl <= 0.0) return 0L;
			return (long)Math.Floor(exactDl + 1e-9);
		}

		/// <summary>Whether an open tank accepts rainwater: enabled, completely unroofed, and neither holding nor set to a
		/// non-water liquid.</summary>
		public static bool TankAcceptsRain(bool enabled, bool anyCellRoofed, string storedLiquidDefName,
			string chosenLiquidDefName, string rainLiquidDefName = FreshWaterLiquidDefName)
		{
			if (!enabled || anyCellRoofed)
			{
				return false;
			}
			if (!string.IsNullOrEmpty(chosenLiquidDefName) && chosenLiquidDefName != rainLiquidDefName)
			{
				return false;
			}
			if (!string.IsNullOrEmpty(storedLiquidDefName) && storedLiquidDefName != rainLiquidDefName)
			{
				return false;
			}
			return true;
		}

		/// <summary>Accumulates exact rain decilitres over elapsedTicks into remainderDl and returns whole tank units
		/// (decilitres) to add, capped to the last space before spill (capacityUnits - currentUnits).</summary>
		public static int FillTankUnits(bool enabled, bool anyCellRoofed, string storedLiquidDefName,
			string chosenLiquidDefName, int currentUnits, int capacityUnits, ref double remainderDl,
			float rainRate, string weatherDefName, int elapsedTicks, int footprintCells,
			double litresPerCellPerDay = DefaultLitresPerCellPerDay, string rainLiquidDefName = FreshWaterLiquidDefName)
		{
			if (!TankAcceptsRain(enabled, anyCellRoofed, storedLiquidDefName, chosenLiquidDefName, rainLiquidDefName))
			{
				return 0;
			}
			int room = Math.Max(0, capacityUnits - currentUnits);
			if (room <= 0)
			{
				return 0;
			}
			double dl = CollectLitresExact(enabled, anyCellRoofed, rainRate, weatherDefName, elapsedTicks, footprintCells, litresPerCellPerDay) * DlPerLitre;
			if (dl <= 0.0)
			{
				return 0;
			}
			remainderDl += dl;
			long whole = DrawBoundaryDl(remainderDl);
			if (whole <= 0)
			{
				return 0;
			}
			int take = (int)Math.Min(room, whole);
			// The whole decilitres leave the remainder even when the room caps the take: what the tank could not hold spilled
			// (blind cycle 1: banking it poured a storm's overflow into the tank the next time it was emptied).
			remainderDl = Math.Max(0.0, remainderDl - whole);
			return take;
		}
	}
}
