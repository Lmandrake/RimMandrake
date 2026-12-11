using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>
	/// pipe_follows_pit_floor_and_wall, the picture (sealed live refusal LOOK-FlowWorks-live_game-1-9deb51, station 91: the pipe
	/// across a pit was "drawn as one straight, level line at the same brightness as the pipe on the bank ... no riser or elbow
	/// at either wall"). A pipe cell that is dug, or beside a dug pipe cell (RM_PipeAtPitMath.LeavesAtlas), prints its part of
	/// the follow layout instead of its linked atlas tile: each stroke a strip of the pipe look's own straight tile, darkened
	/// by its height (a floor run DarkenFactor, a riser stepped from bank to floor, a span level at 1), and a fitting band at
	/// each elbow, collar, cap and junction. Every other cell prints as before. Section mesh only: nothing per frame.
	/// Runs first among the pipe's Print prefixes; Patch_Pipe_StraightVariants yields to it through __runOriginal.
	/// </summary>
	[RimMandrake.Shared.PatchFeature("Universal pipe: follows dug pits", typeof(RM_MachinerySettings), "pipeFollowsPitEnabled")]
	[HarmonyPatch(typeof(Graphic_Linked), nameof(Graphic_Linked.Print))]
	[HarmonyPriority(Priority.First)]
	internal static class Patch_Pipe_FollowPit
	{
		/// <summary>State reads (live look): pipe cells and strokes printed by the follow picture since load.</summary>
		public static int printedCells, printedStrokes, printedFittings;

		private static readonly Dictionary<(Material, int), Material> shaded = new Dictionary<(Material, int), Material>();
		private static readonly Vector2[] uvs = new Vector2[4];

		/// <summary>The fitting band: its length along the pipe and how much wider than the bore it is drawn.</summary>
		private const float FittingLength = 0.14f, FittingGirth = 1.45f;

		private static bool Prefix(SectionLayer layer, Thing thing, float extraRotation)
		{
			if (!RM_MachinerySettings.pipeFollowsPitEnabled || thing == null || extraRotation != 0f || !thing.Spawned
				|| !RM_PipeAtPit.IsFollowPipe(thing)) return true;
			// a pipe redrawn as a riser into a tank or machine keeps that picture (Patch_Pipe_RiserReplacesTile)
			if (RM_MachinerySettings.pipeLinksIntoMachines && RM_LiquidJoins.RiserReplacesTile(thing)) return true;
			if (!RM_PipeAtPit.CellPicture(thing.Map, thing.Position, out List<PipeStroke> strokes, out List<PipeFitting> fittings))
				return true;
			Material sm = SectionLayer_RM_PipeCentreStubs.StraightMat(thing, true);
			if (sm == null) return true;
			float y = thing.def.Altitude;
			var path = new List<double[]>(1);
			foreach (PipeStroke s in strokes)
			{
				path.Clear();
				path.Add(new double[] { 0, s.Ax, s.Az, s.Bx, s.Bz });
				printedStrokes += SectionLayer_RM_PipeCentreStubs.PrintStrip(layer, Shaded(sm, s.Shade), path, y) > 0 ? 1 : 0;
			}
			float v0 = 0.5f - (float)LiquidJoinRule.BoreHalf, v1 = 0.5f + (float)LiquidJoinRule.BoreHalf;
			uvs[0] = new Vector2(0f, v0); uvs[1] = new Vector2(0f, v1); uvs[2] = new Vector2(FittingLength, v1); uvs[3] = new Vector2(FittingLength, v0);
			Vector2 size = new Vector2(FittingLength, 2f * (float)LiquidJoinRule.BoreHalf * FittingGirth);
			foreach (PipeFitting f in fittings)
			{
				Printer_Plane.PrintPlane(layer, new Vector3(f.X, y + 0.001f, f.Z), size, Shaded(sm, f.Shade), f.EastWest ? 0f : 90f, false, uvs);
				printedFittings++;
			}
			printedCells++;
			return false;
		}

		/// <summary>The straight tile in its own atlas slice, its colour times the shade (64 steps, cached).</summary>
		private static Material Shaded(Material sm, float shade)
		{
			int step = Mathf.Clamp(Mathf.RoundToInt(shade * 64f), 0, 64);
			if (step >= 64) return sm;
			if (!shaded.TryGetValue((sm, step), out Material m) || m == null)
			{
				float k = step / 64f;
				Color c = sm.color;
				m = new Material(sm) { color = new Color(c.r * k, c.g * k, c.b * k, c.a) };
				shaded[(sm, step)] = m;
			}
			return m;
		}
	}
}
