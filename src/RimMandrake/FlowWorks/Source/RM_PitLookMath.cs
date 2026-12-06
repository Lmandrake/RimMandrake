using System;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// pit_depth_reads_beside_pawn (FlowWorks 0.2.0):
	/// Deeper pits show taller walls, deeper floor shade, and less visible floor while liquid and trapped pawns stay
	/// readable; equal drops produce equal wall heights inside nested cuts ("pit within a pit") and outside; and the
	/// rim edge line is a single thin black line of even width on all four sides (no doubled joins or pale fringes).
	/// Verse-free: compiled into Source/SelfTest (PitLookChecks.cs).
	/// </summary>
	public static class RM_PitLookMath
	{
		public const float MaxWallHeight = 0.72f;
		public const float MaxSideWidth = 0.34f;
		public const float MaxFloorShade = 0.85f;
		public const float UniformEdgeLineWidth = 0.035f;

		/// <summary>North wall height (cells) purely as a function of exposed drop (notches): strictly increasing with
		/// drop and invariant to absolute depth, so equal drops inside nested cuts and from ground draw identically.</summary>
		public static float WallHeightForDrop(float exposedDropNotches)
		{
			if (exposedDropNotches <= 0f) return 0f;
			// Smooth saturating curve: 1 notch -> ~0.16, 4 notches (2m) -> ~0.41, 8 notches (4m) -> ~0.55, ceiling 0.72
			double h = MaxWallHeight * (1.0 - Math.Exp(-0.21 * exposedDropNotches));
			return (float)Math.Min(MaxWallHeight, h);
		}

		/// <summary>Side wall width (cells) purely as a function of exposed drop (notches): strictly increasing with drop
		/// and identical for equal drops in nested cuts and from ground.</summary>
		public static float SideWidthForDrop(float exposedDropNotches)
		{
			if (exposedDropNotches <= 0f) return 0f;
			double w = MaxSideWidth * (1.0 - Math.Exp(-0.21 * exposedDropNotches));
			return (float)Math.Min(MaxSideWidth, w);
		}

		/// <summary>Floor shade alpha (0..MaxFloorShade): strictly deeper with depth while keeping floor and trapped
		/// pawns readable (always <= 0.85).</summary>
		public static float FloorShadeForDepth(int depthNotches)
		{
			if (depthNotches <= 0) return 0f;
			double a = MaxFloorShade * (1.0 - Math.Exp(-0.14 * depthNotches));
			return (float)Math.Min(MaxFloorShade, a);
		}

		/// <summary>Visible floor area fraction (0..1) inside a cell surrounded by north/west/east neighbour depths:
		/// shrinks strictly as drop deepens, stays > 0.08 so liquid and trapped pawns remain legible.</summary>
		public static float VisibleFloorFraction(int myDepth, int nDepth, int wDepth, int eDepth, float liquidNotches = 0f)
		{
			float eff = Math.Max(0f, myDepth - Math.Max(0f, liquidNotches));
			float h = WallHeightForDrop(Math.Max(0f, eff - nDepth));
			float wl = SideWidthForDrop(Math.Max(0f, eff - wDepth));
			float wr = SideWidthForDrop(Math.Max(0f, eff - eDepth));
			float visW = Math.Max(0f, 1f - wl - wr);
			float visH = Math.Max(0f, 1f - h);
			return visW * visH;
		}

		/// <summary>Single thin black edge line of uniform width, owned exclusively by the deeper cell (0 on the shallower
		/// side so joins never double and no pale fringe appears).</summary>
		public static float EdgeLineWidth(int myDepth, int neighbourDepth)
		{
			return myDepth > neighbourDepth ? UniformEdgeLineWidth : 0f;
		}

		/// <summary>Applies the 0.2.0 equal-drop nested-cut wall law and uniform edge line width onto a StepPlan.</summary>
		public static void NormalizeNestedWalls(ref RM_PitReliefMath.StepPlan sp, int d, int n, int s, int w, int e, float lv)
		{
			if (d <= 0) return;
			float eff = Math.Max(0f, d - Math.Max(0f, lv));
			sp.T = n < eff ? WallHeightForDrop(eff - n) : 0f;
			sp.L = w < eff ? SideWidthForDrop(eff - w) : 0f;
			sp.R = e < eff ? SideWidthForDrop(eff - e) : 0f;
			sp.Sl = EdgeLineWidth(d, s);
		}
	}
}
