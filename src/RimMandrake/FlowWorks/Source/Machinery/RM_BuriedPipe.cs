using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks.Machinery
{
	// buried_pipe_shows_and_exposes (FlowWorks 0.2.0): the map side of RM_BuriedPipeMath. The buried pipe (RM_BuriedPipe, a net
	// pipe with no line tag, so the dig break passes it by) draws only once a cut reaches it; the two runtime writers of the depth
	// grid (RM_MapComponent_Excavation.DeepenWithin and FillIn) call OnDepthChanged so the square re-meshes when the pipe flips
	// between hidden and seen; the pipe view outlines the hidden ones while a pipe is selected or placed. The grid is loaded and
	// repaired before the first mesh, so a save and load draws the same picture.

	/// <summary>The buried pipe: drawn (with every pipe-look prefix on Graphic_Linked.Print) only where the cut has reached it.</summary>
	public class Building_RM_BuriedPipe : Building
	{
		public override void Print(SectionLayer layer)
		{
			if (RM_BuriedPipe.SeenAt(Map, Position)) base.Print(layer);
		}
	}

	public static class RM_BuriedPipe
	{
		private static ThingDef def;

		/// <summary>The buried pipe's def, or null when it is not loaded.</summary>
		public static ThingDef Def => def ?? (def = DefDatabase<ThingDef>.GetNamedSilentFail(RM_BuriedPipeMath.DefName));

		/// <summary>Is the buried pipe on this square drawn: its square's dug depth against the bury depth, with the switch.</summary>
		public static bool SeenAt(Map map, IntVec3 c)
		{
			RM_MapComponent_Excavation eng = map?.GetComponent<RM_MapComponent_Excavation>();
			int dug = eng != null ? eng.ExcavatedDepthAt(c) : 0;
			return RM_BuriedPipeMath.Seen(dug, RM_BuriedPipeMath.BuryNotches, RM_MachinerySettings.buriedPipeEnabled);
		}

		/// <summary>Called by both runtime writers of the depth grid after the write: a cut or fill that flips a buried pipe between
		/// hidden and seen re-meshes its square. The pipe is never broken or moved: the net does not read the depth.</summary>
		public static void OnDepthChanged(Map map, IntVec3 c, int before, int after)
		{
			if (map == null || Def == null) return;
			if (!RM_BuriedPipeMath.Redraw(before, after, RM_BuriedPipeMath.BuryNotches, RM_MachinerySettings.buriedPipeEnabled)) return;
			if (c.GetFirstThing(map, Def) == null) return;
			map.mapDrawer.MapMeshDirty(c, (ulong)MapMeshFlagDefOf.Things | (ulong)MapMeshFlagDefOf.Buildings);
		}

		/// <summary>The switch moved: every buried pipe redraws by the new rule.</summary>
		public static void RedrawAll()
		{
			if (Current.ProgramState != ProgramState.Playing || Find.Maps == null) return;
			foreach (Map m in Find.Maps) m.mapDrawer.WholeMapChanged((ulong)MapMeshFlagDefOf.Things | (ulong)MapMeshFlagDefOf.Buildings);
		}

		/// <summary>"x,z": read buried pipe presence, dug depth and visibility on a square for live scenes (scene_pipe_down_pit_wall).
		/// -> "BURIED present=b dug=N bury=B seen=b on=b"</summary>
		public static string ProofBuried(string arg)
		{
			Map map = Find.CurrentMap;
			string[] p = (arg ?? "").Split(',');
			if (map == null || p.Length != 2 || !int.TryParse(p[0], out int x) || !int.TryParse(p[1], out int z))
				return "REFUSED: arg must be x,z on the current map";
			IntVec3 c = new IntVec3(x, 0, z);
			if (!c.InBounds(map)) return "REFUSED: cell out of bounds";
			RM_MapComponent_Excavation eng = map.GetComponent<RM_MapComponent_Excavation>();
			int dug = eng != null ? eng.ExcavatedDepthAt(c) : 0;
			bool present = Def != null && c.GetFirstThing(map, Def) != null;
			bool on = RM_MachinerySettings.buriedPipeEnabled;
			bool seen = RM_BuriedPipeMath.Seen(dug, RM_BuriedPipeMath.BuryNotches, on);
			return "BURIED present=" + (present ? "True" : "False") + " dug=" + dug + " bury=" + RM_BuriedPipeMath.BuryNotches
				+ " seen=" + (seen ? "True" : "False") + " on=" + (on ? "True" : "False");
		}
	}

	/// <summary>On the buried pipe: out of the build menu while the switch is off; laid only where a canal may be dug (the canal
	/// designator's own ground rule: RM_DigSpoil.DigRefusal and undug water), or in a square already dug; never in a deck or cover.</summary>
	public class PlaceWorker_BuriedPipeGround : PlaceWorker
	{
		public override bool IsBuildDesignatorVisible(BuildableDef def) => RM_MachinerySettings.buriedPipeEnabled;

		public override AcceptanceReport AllowsPlacing(BuildableDef checkingDef, IntVec3 loc, Rot4 rot, Map map, Thing thingToIgnore = null, Thing thing = null)
		{
			if (map == null || !loc.InBounds(map))
			{
				return AcceptanceReport.WasAccepted;
			}
			LineSurface surface = RM_LineCrossing.SurfaceAt(map, loc);
			// as Designator_DigCanal reads the square: NOT BaseTerrainAt (the soil under a player floor)
			TerrainDef terrain = map.terrainGrid.FoundationAt(loc) ?? map.terrainGrid.TopTerrainAt(loc);
			RM_MapComponent_Excavation eng = map.GetComponent<RM_MapComponent_Excavation>();
			bool undugWater = terrain != null && terrain.IsWater && !(eng != null && eng.IsExcavated(loc));
			string ground = surface == LineSurface.SolidGround && terrain != null && !undugWater ? RM_DigSpoil.DigRefusal(map, loc, terrain, true) : null;
			string why = RM_BuriedPipeMath.PlacementRefusal(surface, undugWater, ground);
			return why == null ? AcceptanceReport.WasAccepted : new AcceptanceReport(why);
		}
	}

	/// <summary>The pipe view, on both pipe defs: while a pipe is selected or being placed, every buried pipe still in the earth
	/// is outlined on the map (the exposed ones draw themselves). Drawn once a frame, however many pipes are selected.</summary>
	public class PlaceWorker_BuriedPipeView : PlaceWorker
	{
		/// <summary>The outline's colour: art, not a bar (a pale steel blue, apart from the zone and blueprint colours).</summary>
		private static readonly Color ViewColour = new Color(0.55f, 0.8f, 1f);
		private static readonly List<IntVec3> hidden = new List<IntVec3>();
		private static readonly List<KeyValuePair<IntVec3, int>> run = new List<KeyValuePair<IntVec3, int>>();
		private static int drawnFrame = -1;

		public override void DrawGhost(ThingDef def, IntVec3 center, Rot4 rot, Color ghostCol, Thing thing = null)
		{
			Map map = Find.CurrentMap;
			if (map == null || RM_BuriedPipe.Def == null || drawnFrame == Time.frameCount) return;
			drawnFrame = Time.frameCount;
			RM_MapComponent_Excavation eng = map.GetComponent<RM_MapComponent_Excavation>();
			run.Clear();
			foreach (Thing t in map.listerThings.ThingsOfDef(RM_BuriedPipe.Def))
			{
				run.Add(new KeyValuePair<IntVec3, int>(t.Position, eng != null ? eng.ExcavatedDepthAt(t.Position) : 0));
			}
			hidden.Clear();
			hidden.AddRange(RM_BuriedPipeMath.ViewCells(run, RM_BuriedPipeMath.BuryNotches, RM_MachinerySettings.buriedPipeEnabled));
			if (hidden.Count > 0) GenDraw.DrawFieldEdges(hidden, ViewColour);
		}
	}
}
