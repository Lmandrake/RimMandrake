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
		/// <summary>The empty glass (the frame drawn behind the fill). Live look LOOK-FlowWorks-live_game-1-805b2d (2026-12-11):
		/// the glass was near black (0.08, 0.09, 0.10), so a tank half full of tar (0.16, 0.15, 0.14) read as empty. A mid grey
		/// lies far from every stored liquid's colour, dark (tar) and light (water) alike (<see cref="FillContrast"/>), so the
		/// filled part reads apart from the empty part for each of them; the empty tank shows a plain grey glass.</summary>
		public const float GlassR = 0.50f, GlassG = 0.53f, GlassB = 0.55f, GlassA = 0.95f;

		/// <summary>The least fill contrast a stored liquid must keep against the empty glass (RGB distance, 0..1.73): about 75
		/// of 255, read apart at play zoom on a glass a few pixels wide.</summary>
		public const float MinFillContrast = 0.30f;

		/// <summary>RGB distance between the fill as drawn over the glass (its alpha blended over <see cref="GlassR"/>..) and the
		/// empty glass: how far the filled part of the glass reads from its empty part.</summary>
		public static float FillContrast(float r, float g, float b, float a)
		{
			float fa = Math.Max(0.75f, a);
			if (fa > 1f) fa = 1f;
			float dr = (r - GlassR) * fa, dg = (g - GlassG) * fa, db = (b - GlassB) * fa;
			return (float)Math.Sqrt(dr * dr + dg * dg + db * db);
		}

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

		/// <summary>The fill colour as the glass shows it: the liquid's own colour, unless that reads within
		/// <see cref="MinFillContrast"/> of the empty glass (a mid-tone liquid beside the mid-grey glass); then it is moved in
		/// steps toward white (a liquid lighter than the glass) or black (darker) until it reads apart. Water, tar, chemfuel
		/// and slime keep their own colours.</summary>
		public static void FillShown(ref float r, ref float g, ref float b, float a)
		{
			float glassLum = 0.2126f * GlassR + 0.7152f * GlassG + 0.0722f * GlassB;
			for (int i = 0; i < 16 && FillContrast(r, g, b, a) < MinFillContrast; i++)
			{
				float to = 0.2126f * r + 0.7152f * g + 0.0722f * b >= glassLum ? 1f : 0f;
				r += (to - r) * 0.2f;
				g += (to - g) * 0.2f;
				b += (to - b) * 0.2f;
			}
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
			FillShown(ref r, ref g, ref b, a);
			float fw = kind == TankGaugeKind.InsetWindow ? 0.40f : 0.12f;
			float fh = kind == TankGaugeKind.InsetWindow ? 0.46f : 0.50f;
			float ox = kind == TankGaugeKind.InsetWindow ? 0.0f : 0.59f;
			float oz = kind == TankGaugeKind.InsetWindow ? 0.04f : 0.06f;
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
