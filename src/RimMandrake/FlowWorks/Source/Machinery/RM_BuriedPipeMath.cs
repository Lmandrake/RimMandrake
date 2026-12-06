using System;
using System.Collections.Generic;

namespace RimMandrake.FlowWorks.Machinery
{
	// buried_pipe_shows_and_exposes (FlowWorks 0.2.0; design: design/concepts/FlowWorks/version/next_version/
	// pipes_at_pits_offline_study_2026-11-30.md Part 2, the one height law for surface and buried pipe). Pure: no Verse, no
	// UnityEngine, so the offline SelfTest compiles this file itself (PipeAtPitBuriedChecks.cs). The map side (the building that
	// hides itself, the redraw on a cut, the ground rule and the pipe view) is RM_BuriedPipe.cs.

	/// <summary>The buried pipe's law. A pipe lies at height p = max(d, B) notches below the ground, where d is its square's dug
	/// depth and B the bury depth of its def; it is seen exactly when the cut reaches it (d >= B), and a seen pipe is drawn on the
	/// cut's floor. The route never changes the flow: a buried pipe is a net pipe at every depth, and a dig never breaks it (its
	/// def carries no line tag, so RM_LineDigBreak passes it by).</summary>
	public static class RM_BuriedPipeMath
	{
		/// <summary>The buried pipe's def (Defs/Machinery/RM_LiquidLogistics.xml).</summary>
		public const string DefName = "RM_BuriedPipe";

		/// <summary>B: how deep the buried pipe lies, notches of 0.5 m. The study's choice (Part 2: 2 notches = 1 m, one depth for
		/// every buried pipe; a Conductor's choice, not a bar): a 0.5 m canal over it leaves it hidden, a 1 m cut shows it.</summary>
		public const int BuryNotches = 2;

		/// <summary>The surface pipe's WorkToBuild (RM_UniversalPipe, Defs/Machinery/RM_LiquidLogistics.xml).</summary>
		public const int SurfacePipeWork = 60;

		/// <summary>The trench's width, in squares (the study: a pipe trench is a quarter of a square wide).</summary>
		public const double TrenchWidthSquares = 0.25;

		/// <summary>The buried pipe's WorkToBuild (its def must ship this; the selftest reads both). The study's formula (Part 2):
		/// the surface pipe's work plus a quarter-square trench B notches deep at the dig's base work a notch
		/// (RM_DigDepthMath.WorkPerNotch): 60 + 0.25 x 2 x 3200 = 1660, about 28 times a surface pipe. The study takes the flat base,
		/// not the rising curve of RM_DigDepthMath.WorkToCut (which would give 60 + 0.25 x (3200 + 6400) = 2460); tuning, not a bar.</summary>
		public const int WorkToBuild = SurfacePipeWork + (int)(TrenchWidthSquares * BuryNotches * RM_DigDepthMath.WorkPerNotch + 0.5);

		/// <summary>p = max(d, B): where the pipe lies, notches below the ground. A cut past it lowers it to the cut's floor.</summary>
		public static int Height(int dug, int bury) => Math.Max(dug, bury);

		/// <summary>Drawn: the cut has reached the pipe (its height is the floor's). With the switch off every built buried pipe draws
		/// plainly, so the player can see, find and remove it.</summary>
		public static bool Seen(int dug, int bury, bool on) => !on || Height(dug, bury) == dug;

		/// <summary>A depth change re-meshes the square only when it flips the pipe between hidden and seen.</summary>
		public static bool Redraw(int before, int after, int bury, bool on) => Seen(before, bury, on) != Seen(after, bury, on);

		/// <summary>Where a buried pipe may be laid: where a canal may be dug. Never on a deck, a rope deck, a pit cover or a
		/// drawbridge leaf (the pipe would be laid in the deck, and the crossing table refuses rigid pipe there); a square already
		/// dug is allowed (the trench is the cut); solid ground only when it is not undug water and the dig's own ground rule
		/// (RM_DigSpoil.DigRefusal, as the canal designator reads it) passes it. Null: allowed.</summary>
		public static string PlacementRefusal(LineSurface s, bool undugWater, string groundRefusal)
		{
			switch (s)
			{
				case LineSurface.Excavated:
					return null;
				case LineSurface.SolidGround:
					if (undugWater)
					{
						return "A buried pipe is laid in diggable ground, not in open water.";
					}
					return groundRefusal == null ? null : "A buried pipe needs a trench: " + groundRefusal;
				case LineSurface.Cover:
					return "A buried pipe cannot be laid under a concealed pit.";
				default:
					return "A buried pipe cannot be laid in a bridge deck.";
			}
		}

		/// <summary>The pipe view: of the buried pipes given with their squares' dug depths, the squares where the pipe is hidden
		/// (the exposed ones draw themselves). Switch off: none (every one draws plainly).</summary>
		public static IEnumerable<T> ViewCells<T>(IEnumerable<KeyValuePair<T, int>> cells, int bury, bool on)
		{
			if (!on || cells == null)
			{
				yield break;
			}
			foreach (KeyValuePair<T, int> kv in cells)
			{
				if (!Seen(kv.Value, bury, true))
				{
					yield return kv.Key;
				}
			}
		}
	}
}
