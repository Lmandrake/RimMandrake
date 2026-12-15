using System;

namespace RimMandrake.FlowWorks.Pits
{
	/// <summary>
	/// steel_bridge_pawn_planted (FlowWorks 0.2.0):
	/// Separate near and far railing layers on steel bridges (south/near railing draws over crossing pawns with its foot
	/// resting on the deck edge; north/far railing draws beneath crossing pawns), pawn deck-height Z offset so feet stay
	/// planted on the deck across every cell of the span, and per-look steel cable thickness (Scrapper & Industrial thinner,
	/// Futuristic finest and web-like, Modern as before).
	/// Verse-free: compiled into Source/SelfTest (RailingLayerChecks.cs).
	/// </summary>
	public enum RailingLayerKind
	{
		Far = 0,
		Near = 1,
	}

	public static class RM_RailingLayerMath
	{
		/// <summary>Altitude lift above AltitudeLayer.Pawn so the south/near railing draws over a crossing pawn's legs.</summary>
		public const float NearOverPawnOffset = 0.35f;

		/// <summary>Altitude drop below AltitudeLayer.Pawn so the north/far railing stays behind a crossing pawn.</summary>
		public const float FarBelowPawnOffset = 0.15f;

		/// <summary>Standard steel deck visual elevation above ground, in cells (measured from steel deck strips).</summary>
		public const float SteelDeckElevation = 0.33f;

		/// <summary>South edge (Rot4 int 2) is the near railing facing the camera; North (0), East (1), West (3) are far.</summary>
		public static RailingLayerKind LayerForEdge(int edgeRot) =>
			edgeRot == 2 ? RailingLayerKind.Near : RailingLayerKind.Far;

		/// <summary>Draw altitude for one railing edge: Near draws strictly above pawnAlt; Far draws strictly below pawnAlt.</summary>
		public static float AltitudeForEdge(int edgeRot, float buildingAlt, float pawnAlt)
		{
			if (LayerForEdge(edgeRot) == RailingLayerKind.Near)
				return pawnAlt + NearOverPawnOffset;
			return Math.Min(buildingAlt, pawnAlt - FarBelowPawnOffset);
		}

		/// <summary>World Z where the railing foot sits so its base rests ON the bridge deck edge rather than floating off it.</summary>
		public static float RailingFootZ(float deckCenterZ, float deckWidth, int edgeRot)
		{
			float half = Math.Max(0.2f, Math.Min(1.0f, deckWidth)) * 0.5f;
			if (edgeRot == 2) return deckCenterZ - half;   // south edge
			if (edgeRot == 0) return deckCenterZ + half;   // north edge
			return deckCenterZ;
		}

		/// <summary>RIMMANDRAKE_FIX_STEEL_BRIDGE_RAILS_TOWERS_CABLES_AND_JETTY_LOAD: every railing edge picture
		/// (RM_SuspensionRailing_Edge, base and the four looks) draws its rail this far from its 1-cell plane's centre, toward
		/// the edge it is turned to (measured 0.397..0.440 cells; selftest_flowworks_railing_on_deck.py holds the pictures to it).</summary>
		public const float EdgeRailLine = 0.40f;

		/// <summary>The foot of the rail band in every railing edge picture: its lowest opaque row, in cells from the 1-cell
		/// plane's centre toward the edge it is turned to (measured 0.320..0.328; Futuristic's thinner band 0.379).</summary>
		public const float RailFootLine = 0.32f;

		public static float RailFootForLook(string look) => look == "Futuristic" ? 0.379f : RailFootLine;

		/// <summary>The railing pictures' posts: one every PostPitch of the picture's length, each PostWidth wide, the first at
		/// 0 and the last ending at 1 (measured on the four looks: 0.000-0.055, 0.242-0.29, .., 0.945-1.0).</summary>
		public const float PostPitch = 0.2365f;
		public const float PostWidth = 0.055f;

		/// <summary>How far the railing plane of one edge moves from the square's centre, toward that edge (negative: inward),
		/// so the picture's rail lands on the deck edge (deckWidth / 2), for every edge (0 N, 1 E, 2 S, 3 W). The walk of
		/// 2026-12-12 (station 61, 58) saw the 0.2.0 draw (plane moved out by half the deck's margin past a rail already
		/// at the edge) put the rail ~0.68 cells out, over the open pit, beside the deck's own rail.</summary>
		public static float RailPlaneShift(float deckWidth)
		{
			return Math.Max(0.2f, Math.Min(1.0f, deckWidth)) * 0.5f - EdgeRailLine;
		}

		/// <summary>Where the rail of one edge is drawn, in cells out from the square's centre toward that edge.</summary>
		public static float DrawnRailLine(float deckWidth)
		{
			return RailPlaneShift(deckWidth) + EdgeRailLine;
		}

		/// <summary>One railing edge piece as Building_SuspensionRailing.Print draws it, in cells from its square's centre.</summary>
		public struct RailPiece
		{
			public float cx, cz, length, angle, u1;
		}

		/// <summary>The piece edge <paramref name="edge"/> (0 N, 1 E, 2 S, 3 W) of a railed square draws. hx, hz: the deck's half
		/// extent in the square along x and z (a deck fills its square along its run, deckWidth across it); dN..dW: which edges
		/// of the square draw a piece. His live sitting of 2026-12-15: a north or south piece stands upright, its posts rising
		/// north from a foot on its own edge (station 61: the south piece was the north one turned 180 degrees, so it pointed
		/// outward), and at a corner each piece ends on the other's line instead of running a full square past it (station 59:
		/// a jetty tip's end piece ran a cell across a 0.65 deck and the side pieces ran past it).</summary>
		public static RailPiece Piece(int edge, float hx, float hz, bool dN, bool dE, bool dS, bool dW, float footLine = RailFootLine)
		{
			float inset = EdgeRailLine - footLine;   // the foot stands this far in from the edge (the north piece's foot)
			var p = new RailPiece();
			float lo, hi;
			if (edge == 0 || edge == 2)
			{
				p.angle = 0f;
				p.cz = edge == 0 ? hz - EdgeRailLine : -hz + inset - footLine;
				lo = dW ? -hx : -0.5f;
				hi = dE ? hx : 0.5f;
				p.cx = (lo + hi) * 0.5f;
			}
			else
			{
				p.angle = edge * 90f;
				p.cx = edge == 1 ? hx - EdgeRailLine : EdgeRailLine - hx;
				lo = dS ? -hz + inset : -0.5f;
				hi = dN ? hz - inset : 0.5f;
				p.cz = (lo + hi) * 0.5f;
			}
			p.length = hi - lo;
			p.u1 = PictureSpan(p.length);
			return p;
		}

		/// <summary>How much of the picture (0..1 along it) a piece <paramref name="length"/> cells long shows: whole bays ending
		/// on a post, so a short piece keeps its posts' width instead of squeezing all five posts in.</summary>
		public static float PictureSpan(float length)
		{
			if (length >= 1f - 1e-4f)
			{
				return 1f;
			}
			int bays = Math.Max(1, (int)Math.Round((length - PostWidth) / PostPitch));
			return Math.Min(1f, bays * PostPitch + PostWidth);
		}

		/// <summary>Vertical (Z) draw offset applied to a pawn crossing a steel bridge deck so feet remain planted on the deck surface
		/// and the colonist sits cleanly inside the south railing.</summary>
		public static float PawnDeckOffsetZ(float deckWidth, float deckElevation = SteelDeckElevation)
		{
			float maxSafe = Math.Max(0.05f, deckWidth * 0.5f - 0.10f);
			float off = Math.Max(0f, deckElevation) * 0.55f;
			return off > maxSafe ? maxSafe : off;
		}

		/// <summary>Per-look steel bridge cable thickness: thinner on Scrapper and Industrial, finest and web-like on Futuristic,
		/// Modern unchanged.</summary>
		public static float CableThicknessForLook(string look, float baseCableThick)
		{
			if (baseCableThick <= 0f) return 0f;
			switch (look)
			{
				case "Scrapper": return baseCableThick * 0.60f;
				case "Industrial": return baseCableThick * 0.60f;
				case "Futuristic": return baseCableThick * 0.50f;
				case "Modern": return baseCableThick;
				default: return baseCableThick;
			}
		}
	}
}
