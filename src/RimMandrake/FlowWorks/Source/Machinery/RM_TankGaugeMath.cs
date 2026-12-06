using System;

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>
	/// tank_side_shows_fill_and_liquid (FlowWorks 0.2.0):
	/// Tank fill gauge overlay: a vertical sight glass on Scrapper and Industrial tanks, and an inset viewport window
	/// on Modern and Futuristic tanks. The drawn fill height tracks storedUnits / Capacity (empty, partial, full) and
	/// the fill colour tracks the stored LiquidDef's colour.
	/// Verse-free: compiled into Source/SelfTest (TankGaugeChecks.cs).
	/// </summary>
	public enum TankGaugeKind
	{
		SightGlass = 0,
		InsetWindow = 1,
	}

	public static class RM_TankGaugeMath
	{
		public struct GaugeQuad
		{
			public bool Visible;
			public TankGaugeKind Kind;
			public float Fill;
			public float FrameWidth;
			public float FrameHeight;
			public float FillHeight;
			public float OffsetX;
			public float OffsetZ;
			public float R, G, B, A;
		}

		public static TankGaugeKind KindForLook(string look)
		{
			if (string.Equals(look, "Modern", StringComparison.OrdinalIgnoreCase)
				|| string.Equals(look, "Futuristic", StringComparison.OrdinalIgnoreCase))
			{
				return TankGaugeKind.InsetWindow;
			}
			return TankGaugeKind.SightGlass;
		}

		public static float FillFraction(int storedUnits, int capacity)
		{
			if (capacity <= 0 || storedUnits <= 0) return 0f;
			if (storedUnits >= capacity) return 1f;
			return (float)storedUnits / capacity;
		}

		public static GaugeQuad Compute(bool enabled, string look, int storedUnits, int capacity,
			float r, float g, float b, float a)
		{
			if (!enabled)
			{
				return default;
			}
			TankGaugeKind kind = KindForLook(look);
			float fill = FillFraction(storedUnits, capacity);
			float fw = kind == TankGaugeKind.InsetWindow ? 0.42f : 0.14f;
			float fh = kind == TankGaugeKind.InsetWindow ? 0.56f : 0.72f;
			float ox = kind == TankGaugeKind.InsetWindow ? 0.0f : 0.34f;
			float oz = -0.10f;
			return new GaugeQuad
			{
				Visible = true,
				Kind = kind,
				Fill = fill,
				FrameWidth = fw,
				FrameHeight = fh,
				FillHeight = fh * fill,
				OffsetX = ox,
				OffsetZ = oz,
				R = fill > 0f ? r : 0.15f,
				G = fill > 0f ? g : 0.18f,
				B = fill > 0f ? b : 0.20f,
				A = fill > 0f ? Math.Max(0.75f, a) : 0.45f,
			};
		}
	}
}
