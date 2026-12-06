using System;

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>
	/// fountain_liquid_reads_by_motion (FlowWorks 0.2.0):
	/// Per-liquid fountain motion profiles (water, chemfuel, mucus/slime, tar), freezing point selection for the still
	/// winter ice state, and painted-frame fallback when fountain motion is switched off in Mod Settings.
	/// Stateless and periodic (same inputs + tick mod period => identical frame state).
	/// Verse-free: compiled into Source/SelfTest (FountainLookChecks.cs).
	/// </summary>
	public enum FountainRenderMode
	{
		Dry = 0,
		AnimatedMotion = 1,
		PaintedFallback = 2,
		FrozenIce = 3,
	}

	public enum FountainMotionKind
	{
		WaterArc = 0,
		ChemfuelFineSpray = 1,
		MucusClumpSplatter = 2,
		TarOozeSputter = 3,
	}

	public static class RM_FountainLookMath
	{
		public struct LiquidMotionProfile
		{
			public FountainMotionKind Kind;
			public float Viscosity;
			public float RelativeDensity;
			public float RibbonWidthScale;
			public float BreakHeightScale;
			public float DropSizeScale;
			public float FreezePointC;
		}

		public static readonly LiquidMotionProfile WaterProfile = new LiquidMotionProfile
		{
			Kind = FountainMotionKind.WaterArc,
			Viscosity = 0.05f,
			RelativeDensity = 1.0f,
			RibbonWidthScale = 1.0f,
			BreakHeightScale = 1.0f,
			DropSizeScale = 1.0f,
			FreezePointC = 0f,
		};

		public static readonly LiquidMotionProfile ChemfuelProfile = new LiquidMotionProfile
		{
			Kind = FountainMotionKind.ChemfuelFineSpray,
			Viscosity = 0.012f,
			RelativeDensity = 0.58f,
			RibbonWidthScale = 0.67f,
			BreakHeightScale = 0.65f,
			DropSizeScale = 0.60f,
			FreezePointC = -40f,
		};

		public static readonly LiquidMotionProfile MucusProfile = new LiquidMotionProfile
		{
			Kind = FountainMotionKind.MucusClumpSplatter,
			Viscosity = 0.60f,
			RelativeDensity = 1.15f,
			RibbonWidthScale = 1.25f,
			BreakHeightScale = 0.45f,
			DropSizeScale = 1.80f,
			FreezePointC = -5f,
		};

		public static readonly LiquidMotionProfile TarProfile = new LiquidMotionProfile
		{
			Kind = FountainMotionKind.TarOozeSputter,
			Viscosity = 0.93f,
			RelativeDensity = 1.35f,
			RibbonWidthScale = 1.45f,
			BreakHeightScale = 0.22f,
			DropSizeScale = 2.40f,
			FreezePointC = -15f,
		};

		/// <summary>Selects the liquid-specific motion profile (chemfuel, mucus/slime, tar, or water).</summary>
		public static LiquidMotionProfile ProfileForLiquid(string liquidDefName)
		{
			if (string.IsNullOrEmpty(liquidDefName)) return WaterProfile;
			if (liquidDefName.IndexOf("Chemfuel", StringComparison.OrdinalIgnoreCase) >= 0
				|| liquidDefName.IndexOf("Fuel", StringComparison.OrdinalIgnoreCase) >= 0)
			{
				return ChemfuelProfile;
			}
			if (liquidDefName.IndexOf("Tar", StringComparison.OrdinalIgnoreCase) >= 0)
			{
				return TarProfile;
			}
			if (liquidDefName.IndexOf("Slime", StringComparison.OrdinalIgnoreCase) >= 0
				|| liquidDefName.IndexOf("Mucus", StringComparison.OrdinalIgnoreCase) >= 0
				|| liquidDefName.IndexOf("Ooze", StringComparison.OrdinalIgnoreCase) >= 0)
			{
				return MucusProfile;
			}
			return WaterProfile;
		}

		/// <summary>Decides the fountain's render mode: Dry when disabled/unfed, FrozenIce at or below the liquid's
		/// own freezing point, PaintedFallback when motion is off, otherwise AnimatedMotion.</summary>
		public static FountainRenderMode ResolveRenderMode(bool fountainEnabled, bool motionEnabled,
			float supplyRatio, float ambientC, float freezePointC)
		{
			if (!fountainEnabled || supplyRatio <= 0f) return FountainRenderMode.Dry;
			if (ambientC <= freezePointC) return FountainRenderMode.FrozenIce;
			return motionEnabled ? FountainRenderMode.AnimatedMotion : FountainRenderMode.PaintedFallback;
		}

		/// <summary>Stateless periodic phase in [0, periodTicks) so tick t and t + k*period yield identical visuals.</summary>
		public static int FramePhase(int tick, int periodTicks = 60)
		{
			if (periodTicks <= 0) return 0;
			int r = tick % periodTicks;
			return r < 0 ? r + periodTicks : r;
		}

		/// <summary>Painted fallback frame index (1..3) when motion is off.</summary>
		public static int PaintedFrameIndex(int tick) => 1 + (FramePhase(tick, 60) / 20);
	}
}
