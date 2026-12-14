using System;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// hidden_body_shows_still_sign (FlowWorks 0.2.0):
	/// A body hidden under tar or another opaque liquid shows a still sign over it (person and animal alike),
	/// while a living pawn under an opaque liquid shows its own different (bubble/froth) sign, and clear liquid shows none.
	/// Verse-free: compiled into Source/SelfTest (UnderLiquidSignChecks.cs).
	/// </summary>
	public enum UnderLiquidSignKind
	{
		None = 0,
		LivingBubbles = 1,
		StillBody = 2,
	}

	public static class RM_UnderLiquidSignMath
	{
		/// <summary>Installed still-sign texture (owner pick A, short rounded; verified in Textures/).</summary>
		public const string StillSignTexPath = "RimMandrake/FlowWorks/UnderLiquid/RM_HiddenBodySign";

		/// <summary>Living-pawn under-opaque-liquid sign textures (froth ring + rising bubbles, distinct from StillBody).</summary>
		public const string LivingFrothTexPath = "Things/Mote/RM_VentFroth";
		public const string LivingBubbleTexPath = "Things/Mote/RM_VentBubble";

		/// <summary>Choose which under-liquid sign to show:
		/// - Clear liquid (clarity > 0) or not hidden -> None.
		/// - Hidden under opaque liquid (clarity <= 0): Corpse (human or animal) -> StillBody; Living pawn -> LivingBubbles.</summary>
		public static UnderLiquidSignKind Choose(bool hidden, bool isCorpse, bool isHumanlike, float clarity)
		{
			if (!hidden || clarity > 0f) return UnderLiquidSignKind.None;
			return isCorpse ? UnderLiquidSignKind.StillBody : UnderLiquidSignKind.LivingBubbles;
		}

		/// <summary>Still sign draw scale by body size (clamped for small animals through large creatures).</summary>
		public static float StillSignScale(float bodySize)
		{
			float s = 0.65f + 0.35f * Math.Max(0.1f, bodySize);
			if (s < 0.65f) return 0.65f;
			if (s > 1.45f) return 1.45f;
			return s;
		}
	}
}
