using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks.Machinery
{
	// pipe_follows_pit_floor_and_wall (FlowWorks 0.2.0): the map side of RM_PipeAtPitMath.
	// When pipeFollowsPitEnabled is on:
	//   - Rigid pipes (RM_UniversalPipe) may be placed on dug squares (still refused on covers/decks/leaves);
	//   - Digging deeper or filling in under a pipe keeps it standing and connected in the liquid network;
	//   - Both runtime writers of the depth grid (DeepenWithin and FillIn) call OnDepthChanged to re-mesh
	//     pipes within RM_PipeAtPitMath.RedrawRadius (SpanMax + 1 = 3 cells).
	public static class RM_PipeAtPit
	{
		private static ThingDef surfacePipeDef;
		public static ThingDef SurfacePipeDef => surfacePipeDef ?? (surfacePipeDef = DefDatabase<ThingDef>.GetNamedSilentFail("RM_UniversalPipe"));

		/// <summary>Height in notches below ground of a pipe at (map, c), using RM_PipeAtPitMath.Height(dug, bury).</summary>
		public static int HeightAt(Map map, IntVec3 c, int buryNotches = 0)
		{
			RM_MapComponent_Excavation eng = map?.GetComponent<RM_MapComponent_Excavation>();
			int dug = eng != null ? eng.ExcavatedDepthAt(c) : 0;
			return RM_MachinerySettings.pipeFollowsPitEnabled ? RM_PipeAtPitMath.Height(dug, buryNotches) : buryNotches;
		}

		/// <summary>Called by both runtime writers of the depth grid (DeepenWithin and FillIn) after the write:
		/// re-meshes nearby pipe cells within RM_PipeAtPitMath.RedrawRadius so risers, spans and floor runs update.</summary>
		public static void OnDepthChanged(Map map, IntVec3 c, int before, int after)
		{
			if (map == null || !RM_PipeAtPitMath.ShouldRedraw(before, after, RM_MachinerySettings.pipeFollowsPitEnabled))
				return;
			ThingDef surf = SurfacePipeDef;
			ThingDef bur = RM_BuriedPipe.Def;
			int r = RM_PipeAtPitMath.RedrawRadius;
			for (int dx = -r; dx <= r; dx++)
			{
				for (int dz = -r; dz <= r; dz++)
				{
					IntVec3 cell = new IntVec3(c.x + dx, 0, c.z + dz);
					if (!cell.InBounds(map)) continue;
					bool hasPipe = (surf != null && cell.GetFirstThing(map, surf) != null)
						|| (bur != null && cell.GetFirstThing(map, bur) != null);
					if (hasPipe)
						map.mapDrawer.MapMeshDirty(cell, (ulong)MapMeshFlagDefOf.Things | (ulong)MapMeshFlagDefOf.Buildings);
				}
			}
		}

		/// <summary>A pipe whose picture follows the pit: the rigid pipe or the buried pipe.</summary>
		public static bool IsFollowPipe(Thing t) =>
			t != null && (t.def == SurfacePipeDef || (RM_BuriedPipe.Def != null && t.def == RM_BuriedPipe.Def));

		/// <summary>Window half-width (cells) of the layout read round a pipe cell: a span reaches SpanMax + 1 cells to its far bank.</summary>
		public const int LayoutRadius = RM_PipeAtPitMath.SpanMax + 2;

		/// <summary>What the pipe cell c prints at a pit (Patch_Pipe_FollowPit): false when it keeps its linked atlas tile (the
		/// switch off, no dug pipe cell at or beside it). Otherwise its strokes and fittings, in map coordinates, from the follow
		/// layout of the pipe cells within LayoutRadius.</summary>
		public static bool CellPicture(Map map, IntVec3 c, out List<PipeStroke> strokes, out List<PipeFitting> fittings)
		{
			strokes = null;
			fittings = null;
			if (map == null || !RM_MachinerySettings.pipeFollowsPitEnabled) return false;
			RM_MapComponent_Excavation eng = map.GetComponent<RM_MapComponent_Excavation>();
			if (eng == null) return false;
			bool near = eng.ExcavatedDepthAt(c) > 0;
			for (int i = 0; i < 4 && !near; i++)
			{
				IntVec3 n = c + GenAdj.CardinalDirections[i];
				near = n.InBounds(map) && eng.ExcavatedDepthAt(n) > 0 && FollowPipeAt(map, n, out _);
			}
			if (!near) return false;
			int r = LayoutRadius, w = 2 * r + 1;
			var depth = new int[w, w];
			var cells = new List<PipeCellInput>();
			var fitted = new HashSet<(int x, int z)>();
			for (int dx = -r; dx <= r; dx++)
			{
				for (int dz = -r; dz <= r; dz++)
				{
					IntVec3 q = new IntVec3(c.x + dx, 0, c.z + dz);
					if (!q.InBounds(map)) continue;
					depth[dx + r, dz + r] = eng.ExcavatedDepthAt(q);
					if (!FollowPipeAt(map, q, out int bury)) continue;
					cells.Add(new PipeCellInput(dx + r, dz + r, bury));
					if (RM_LiquidJoins.PartnerAt(q, map) != null) fitted.Add((dx + r, dz + r));   // a machine joined in a gap: no span
				}
			}
			PipePitLayout lay = RM_PipeAtPitMath.BuildLayout(w, w, depth, cells, true, RM_MachinerySettings.buriedPipeEnabled, null, fitted);
			if (!RM_PipeAtPitMath.LeavesAtlas(w, w, depth, lay, r, r, true)) return false;
			float ox = c.x - r, oz = c.z - r;
			strokes = new List<PipeStroke>();
			foreach (PipeStroke s in RM_PipeAtPitMath.CellStrokes(lay, r, r))
				strokes.Add(new PipeStroke(s.Kind, s.Ax + ox, s.Az + oz, s.Bx + ox, s.Bz + oz, s.Shade));
			fittings = new List<PipeFitting>();
			foreach (PipeFitting f in RM_PipeAtPitMath.CellFittings(lay, r, r))
				fittings.Add(new PipeFitting(f.Kind, f.X + ox, f.Z + oz, f.EastWest, f.Shade));
			return true;
		}

		/// <summary>Is a following pipe on q: the rigid pipe (bury 0), else the buried pipe (bury BuryNotches).</summary>
		private static bool FollowPipeAt(Map map, IntVec3 q, out int bury)
		{
			bury = 0;
			if (SurfacePipeDef != null && q.GetFirstThing(map, SurfacePipeDef) != null) return true;
			if (RM_BuriedPipe.Def != null && q.GetFirstThing(map, RM_BuriedPipe.Def) != null) { bury = RM_BuriedPipeMath.BuryNotches; return true; }
			return false;
		}

		/// <summary>When pipeFollowsPitEnabled toggles, redraw all maps' pipe layers.</summary>
		public static void RedrawAll()
		{
			if (Current.ProgramState != ProgramState.Playing || Find.Maps == null) return;
			foreach (Map m in Find.Maps)
				m.mapDrawer.WholeMapChanged((ulong)MapMeshFlagDefOf.Things | (ulong)MapMeshFlagDefOf.Buildings);
		}

		/// <summary>"x,z": read pipe height, dug depth and follow state on a square for live scenes.
		/// -> "PIPEPIT present=b dug=N height=H dark=F on=b drawn=b strokes=N risers=N elbows=N runShade=F"
		/// (drawn: the cell prints the follow picture, not its atlas tile; runShade: the darkest run stroke's shade, 1 on the bank)</summary>
		public static string ProofPipeAtPit(string arg)
		{
			Map map = Find.CurrentMap;
			string[] p = (arg ?? "").Split(',');
			if (map == null || p.Length != 2 || !int.TryParse(p[0], out int x) || !int.TryParse(p[1], out int z))
				return "REFUSED: arg must be x,z on the current map";
			IntVec3 c = new IntVec3(x, 0, z);
			if (!c.InBounds(map)) return "REFUSED: cell out of bounds";
			RM_MapComponent_Excavation eng = map.GetComponent<RM_MapComponent_Excavation>();
			int dug = eng != null ? eng.ExcavatedDepthAt(c) : 0;
			Thing surface = SurfacePipeDef != null ? c.GetFirstThing(map, SurfacePipeDef) : null;
			Thing buried = RM_BuriedPipe.Def != null ? c.GetFirstThing(map, RM_BuriedPipe.Def) : null;
			Thing pipe = surface ?? buried;
			int bury = buried != null && surface == null ? RM_BuriedPipeMath.BuryNotches : 0;
			int height = HeightAt(map, c, bury);
			float dark = RM_PipeAtPitMath.DarkenFactor(dug);
			return "PIPEPIT present=" + (pipe != null ? "True" : "False")
				+ " dug=" + dug + " height=" + height
				+ " dark=" + dark.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture)
				+ " on=" + (RM_MachinerySettings.pipeFollowsPitEnabled ? "True" : "False")
				+ DrawnRead(map, c, pipe);
		}

		private static string DrawnRead(Map map, IntVec3 c, Thing pipe)
		{
			int strokes = 0, risers = 0, elbows = 0;
			float runShade = 1f;
			List<PipeStroke> st = null;
			List<PipeFitting> fi = null;
			bool drawn = pipe != null && !RM_LiquidJoins.RiserReplacesTile(pipe) && CellPicture(map, c, out st, out fi);
			if (drawn)
			{
				foreach (PipeStroke s in st)
				{
					strokes++;
					if (s.Kind == PipePieceKind.Riser) risers++;
					if (s.Kind == PipePieceKind.Run && s.Shade < runShade) runShade = s.Shade;
				}
				foreach (PipeFitting f in fi) if (f.Kind == PipeMarkKind.Elbow) elbows++;
			}
			var inv = System.Globalization.CultureInfo.InvariantCulture;
			return " drawn=" + (drawn ? "True" : "False") + " strokes=" + strokes + " risers=" + risers + " elbows=" + elbows
				+ " runShade=" + runShade.ToString("0.00", inv);
		}
	}
}
