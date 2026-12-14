using System;
using System.Collections.Generic;

namespace RimMandrake.FlowWorks.Pits
{
	/// <summary>What one straight piece at a bridge or jetty end is: a backstay (post head to the ground behind the anchor), a
	/// piece of a bridge's main cable, a hanger (main cable down to the deck edge) or a jetty cable (post head to the deck).</summary>
	public enum EndRunKind
	{
		Backstay = 0,
		Main = 1,
		Hanger = 2,
		JettyCable = 3,
	}

	/// <summary>One straight cable from ground point (px, pz) at height h to (qx, qz) at height g, thickness w, on side s
	/// (0: the side at -Side, 1: +Side), of kind k. For a Main piece t0/t1 are its two ends as a share of the foot-to-foot span.</summary>
	public struct EndRun
	{
		public double px, pz, h, qx, qz, g, w, t0, t1;
		public int s;
		public EndRunKind k;
	}

	/// <summary>The numbers of a picked bridge or jetty art that its ends draw with (RM_DeckArtExtension, cable already cut for
	/// the look by RM_RailingLayerMath.CableThicknessForLook).</summary>
	public sealed class EndSpec
	{
		public double deckWidth = 0.8, postHeight = 1.2, postOut = 0.09, postInset = 0.16, cableThick = 0.06;
		public int fan = 1;
		public bool doubled;
		public double sagLow = 0.22, hangerPitch = 0.5, hangerFactor = 0.45;
		public double backstayOut = 0.9, backstayBack = 0.42, backstayFootH = 0.04;
	}

	/// <summary>The posts and cables one end of a bridge or jetty draws: the two post feet (the posts stand upright on them,
	/// their heads postHeight above), and every cable piece.</summary>
	public sealed class EndShape
	{
		public readonly double[] footX = new double[2], footZ = new double[2];
		public double head;
		public readonly List<EndRun> runs = new List<EndRun>();
	}

	/// <summary>
	/// RIMMANDRAKE_FIX_STEEL_BRIDGE_RAILS_TOWERS_CABLES_AND_JETTY_LOAD: the pure geometry of RM_DeckArt.PrintEnd (no game
	/// state), so the anchor table (every cable starts and ends at its own post head, every hanger ends on the deck edge of
	/// its own side) is solved offline for every look, direction and length (SelfTest DeckEnds_*). PrintEnd draws exactly
	/// these runs. Verse-free: compiled into Source/SelfTest.
	/// </summary>
	public static class RM_DeckEndMath
	{
		/// <summary>Where a cable lands on the deck (cells above it), and a hanger's foot (0.0: directly on the deck edge so
		/// hangers never float above unrailed bridge curbs).</summary>
		public const double LandH = 0.02, HangerFootH = 0.0;

		/// <summary>Main-cable pieces per side, foot to foot.</summary>
		public const int MainPieces = 24;

		/// <summary>The end of a bridge or jetty at deck index i: (dirX, dirZ) the run from the near end to the far end,
		/// (sideX, sideZ) the record's Side, (cx, cz) the centre of this end's lane-0 square, width lanes, n deck squares.
		/// near: the root (index 0); else the far anchor of a bridge. cables: the whole deck is down (cables are strung).
		/// cableHeight(t, head, low) and hangerTs / jettyTargets are RM_DeckArtMath's.</summary>
		public static EndShape Shape(int dirX, int dirZ, int sideX, int sideZ, double cx, double cz, int width, int n, bool near,
			bool jetty, bool cables, EndSpec x, Func<double, double, double, double> cableHeight, IList<double> hangerTs,
			IList<double> jettyTargets)
		{
			var e = new EndShape();
			double ax = dirX, az = dirZ;
			double fx = near ? ax : -ax, fz = near ? az : -az;        // from this end toward the deck
			double across = (width - 1) * 0.5;
			double ccx = cx + sideX * across, ccz = cz + sideZ * across; // this end's centre line
			double sw = across + x.deckWidth * 0.5;
			double off = sw + x.postOut;
			double footCx = ccx + fx * (0.5 - x.postInset), footCz = ccz + fz * (0.5 - x.postInset);
			double H = x.postHeight;
			e.head = H;
			for (int s = 0; s < 2; s++)
			{
				double sg = s == 0 ? -1.0 : 1.0;
				e.footX[s] = footCx + sideX * off * sg;
				e.footZ[s] = footCz + sideZ * off * sg;
			}
			double backX = ccx - fx * x.backstayBack, backZ = ccz - fz * x.backstayBack;
			for (int s = 0; s < 2; s++)
			{
				double sg = s == 0 ? -1.0 : 1.0;
				e.runs.Add(new EndRun
				{
					px = e.footX[s], pz = e.footZ[s], h = H,
					qx = backX + sideX * off * x.backstayOut * sg, qz = backZ + sideZ * off * x.backstayOut * sg, g = x.backstayFootH,
					w = x.cableThick * 0.8, s = s, k = EndRunKind.Backstay,
				});
			}
			if (!cables)
			{
				return e;
			}
			if (jetty)
			{
				double rootX = ccx + fx * 0.5, rootZ = ccz + fz * 0.5;
				foreach (double L in jettyTargets)
				{
					for (int s = 0; s < 2; s++)
					{
						double sg = s == 0 ? -1.0 : 1.0;
						double qx = rootX + ax * L + sideX * sw * 0.92 * sg, qz = rootZ + az * L + sideZ * sw * 0.92 * sg;
						if (x.doubled)
						{
							foreach (double o in new[] { -0.35, 0.35 })
							{
								double dx = ax * o * x.cableThick, dz = az * o * x.cableThick;
								e.runs.Add(new EndRun
								{
									px = e.footX[s] - dx, pz = e.footZ[s] - dz, h = H, qx = qx - dx, qz = qz - dz, g = LandH,
									w = x.cableThick * 0.75, s = s, k = EndRunKind.JettyCable,
								});
							}
						}
						else
						{
							e.runs.Add(new EndRun
							{
								px = e.footX[s], pz = e.footZ[s], h = H, qx = qx, qz = qz, g = LandH, w = x.cableThick, s = s,
								k = EndRunKind.JettyCable,
							});
						}
					}
				}
				return e;
			}
			double span = n + 2 * x.postInset;
			// the near end's foot centre, whichever end prints
			double nearFx = near ? footCx : footCx - ax * span, nearFz = near ? footCz : footCz - az * span;
			for (int s = 0; s < 2; s++)
			{
				double sg = s == 0 ? -1.0 : 1.0;
				double pax = nearFx + sideX * off * sg, paz = nearFz + sideZ * off * sg;
				for (int k = 0; k < MainPieces; k++)
				{
					double t0 = (double)k / MainPieces, t1 = (double)(k + 1) / MainPieces;
					if ((t1 <= 0.5) != near)
					{
						continue;   // each end prints its own half
					}
					e.runs.Add(new EndRun
					{
						px = pax + ax * span * t0, pz = paz + az * span * t0, h = cableHeight(t0, H, x.sagLow),
						qx = pax + ax * span * t1, qz = paz + az * span * t1, g = cableHeight(t1, H, x.sagLow),
						w = x.cableThick, s = s, k = EndRunKind.Main, t0 = t0, t1 = t1,
					});
				}
				foreach (double t in hangerTs)
				{
					if ((t < 0.5) != near)
					{
						continue;
					}
					double px = pax + ax * span * t, pz = paz + az * span * t;
					e.runs.Add(new EndRun
					{
						px = px, pz = pz, h = cableHeight(t, H, x.sagLow),
						qx = px - sideX * x.postOut * sg, qz = pz - sideZ * x.postOut * sg, g = HangerFootH,
						w = x.cableThick * x.hangerFactor, s = s, k = EndRunKind.Hanger, t0 = t, t1 = t,
					});
				}
			}
			return e;
		}
	}
}
