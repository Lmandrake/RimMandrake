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

		/// <summary>When pipeFollowsPitEnabled toggles, redraw all maps' pipe layers.</summary>
		public static void RedrawAll()
		{
			if (Current.ProgramState != ProgramState.Playing || Find.Maps == null) return;
			foreach (Map m in Find.Maps)
				m.mapDrawer.WholeMapChanged((ulong)MapMeshFlagDefOf.Things | (ulong)MapMeshFlagDefOf.Buildings);
		}

		/// <summary>"x,z": read pipe height, dug depth and follow state on a square for live scenes.
		/// -> "PIPEPIT present=b dug=N height=H dark=F on=b"</summary>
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
			bool hasSurf = SurfacePipeDef != null && c.GetFirstThing(map, SurfacePipeDef) != null;
			bool hasBur = RM_BuriedPipe.Def != null && c.GetFirstThing(map, RM_BuriedPipe.Def) != null;
			int bury = hasBur && !hasSurf ? RM_BuriedPipeMath.BuryNotches : 0;
			int height = HeightAt(map, c, bury);
			float dark = RM_PipeAtPitMath.DarkenFactor(dug);
			return "PIPEPIT present=" + ((hasSurf || hasBur) ? "True" : "False")
				+ " dug=" + dug + " height=" + height
				+ " dark=" + dark.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture)
				+ " on=" + (RM_MachinerySettings.pipeFollowsPitEnabled ? "True" : "False");
		}
	}
}
