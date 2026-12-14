using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// EXCAVATION_WALL_ART_1 + FLOWWORKS_VISUAL_PRINCIPLES_1 — a map section layer that draws the inner faces of
	/// every dug cut the way vanilla draws its own walls seen from above (ruling 33: "walls with depth, not a flat
	/// tile with a lip shadow"; owner principles 1, 2 and 5, 2026-10-05).
	///
	///   • NORTH face (the one the camera sees): a band hanging from the far rim, height by exposed drop from
	///     <see cref="RM_WallFaceMath.NorthByDrop"/> — D3 a wall's height, D4 taller. Drawn in the ground's OWN
	///     terrain material (<see cref="RM_FaceMaterial"/>: dirt or stone per the ground beside it), lit at the top
	///     like vanilla's camera-facing faces, ambient-occluded at the foot, a dark rim line along the top edge, a
	///     contact shadow at the foot, and earth strata or stone block joints over it.
	///   • EAST / WEST faces: narrow strips of the same ground, west in shadow, east lit.
	///   • Liquid standing in the cut covers the foot of the faces at its TRUE level (RM_UnderLiquid.Exposed); the drowned
	///     part is seen through by the one law (SeeThrough).
	///   • SCORCH (<see cref="RM_PitScorch"/>): a cut that burned dry gets an ash/char floor, soot climbing its
	///     faces and a scorch ring on the ground round its rim, fading by the scorch rule.
	///
	/// Form chosen 2026-10-05: a SectionLayer over the depth grid rather than per-depth terrain variants or a Thing
	/// overlay — faces depend on the NEIGHBOUR's depth and ground, which terrain cannot express.
	/// Mod Settings: excavationWallFacesEnabled (off: dug cells show only their terrain), excavationWallMaterialEnabled
	/// (off: the old flat earth-colour band — the fallback look), pitScorchEnabled.
	/// </summary>
	public class SectionLayer_RMExcavationWalls : SectionLayer
	{
		private static readonly Color32 Rim = new Color32(196, 164, 118, 235);
		private static readonly Color32 Earth = new Color32(122, 92, 62, 240);

		public SectionLayer_RMExcavationWalls(Section section) : base(section)
		{
			// RIMMANDRAKE_SUBMERGE_PIT_FITTINGS_BY_LEVEL: the faces follow the TRUE level, which moves between terrain rungs;
			// RM_SubmergeDraw.FillPictured dirties LookFlag on a cell whose drawn level note went stale.
			relevantChangeTypes = (ulong)MapMeshFlagDefOf.Terrain | RM_WaterLookDraw.LookFlag;
			// RIMMANDRAKE_REDRAW_STEPPED_PIT_INNER_CLIFF_STOPS_SHORT_OF_THE_RIM: the relief is lit by the game's own sun (RM_PitSunDraw
			// raises PitSunFlag when the snapped sun or sky moves), and a lamp or a roof changes what reaches a square.
			relevantChangeTypes |= RM_PitSunDraw.PitSunFlag | (ulong)MapMeshFlagDefOf.GroundGlow | (ulong)MapMeshFlagDefOf.Roofs;
			// RIMMANDRAKE_DARKEN_PIT_FLOOR_BELOW_GROUND_SLATE_DRAWS_BRIGHTER: a floor printed in its own ground shows that ground's polluted look
			if (MapMeshFlagDefOf.Pollution != null)
			{
				relevantChangeTypes |= (ulong)MapMeshFlagDefOf.Pollution;
			}
		}

		/// <summary>The sun as it reaches the square being drawn (set by ReliefCell; read by its faces and cast shadow).</summary>
		private RM_PitReliefMath.PitSun sunHere = RM_PitReliefMath.FixedSun;

		public override bool Visible => DebugViewSettings.drawTerrain && RimMandrakeFlowWorksSettings.excavationWallFacesEnabled;

		private static Color32 Dark(int depth)
		{
			float k = 1f - RM_WallFaceMath.FootDarkness(depth);
			return new Color32((byte)(Earth.r * k), (byte)(Earth.g * k), (byte)(Earth.b * k), 245);
		}

		public override void Regenerate()
		{
			ClearSubMeshes(MeshParts.All);
			Map map = Map;
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
			if (eng == null || !RimMandrakeFlowWorksSettings.excavationWallFacesEnabled)
			{
				FinalizeMesh(MeshParts.All);
				return;
			}
			RM_PitScorch scorch = RimMandrakeFlowWorksSettings.pitScorchEnabled ? map.GetComponent<RM_PitScorch>() : null;
			bool material = RimMandrakeFlowWorksSettings.excavationWallMaterialEnabled;
			float y = AltitudeLayer.TerrainScatter.AltitudeFor() + 0.003f;
			foreach (IntVec3 c in section.CellRect)
			{
				int d = eng.HollowDepthAt(c);
				float sc = scorch != null ? scorch.StrengthAt(c) : 0f;
				if (d == 0)
				{
					if (material && BordersOpenCut(map, eng, c))
					{
						// Stay strictly below SectionLayer_RMSheetWater (TerrainScatter + 0.0025f) so damp ground never Z-fights with Collar.
						Collar(map, c, y - 0.002f);
					}
					if (scorch != null)
					{
						ScorchHalo(map, scorch, c, y);
					}
					continue;
				}
				// RIMMANDRAKE_HIDE_FLOWWORKS_PIT_WALLS_UNDER_CONCEALED_COVER: a lid printing the ground hides its square; the faces draw
				// at render queues after that print, so a concealed square draws no pit art at all
				if (!DrawsPitArt(map, eng, c, d))
				{
					continue;
				}
				// the TRUE level (quarter-notch note, RM_UnderLiquid.LevelNote), noted so a stale one re-meshes the cell
				int note = RM_SubmergeDraw.NoteAt(eng, c);
				eng.submergeDrawn[map.cellIndices.CellToIndex(c)] = note;
				int drawNote = note;
				IntVec3 lookCell = c;
				if (note == 0 && SluiceWetFaceNote(map, eng, c, note, out int sluiceNote, out IntVec3 wetSideCell))
				{
					drawNote = sluiceNote;
					lookCell = wetSideCell;
				}
				float lvTrue = RM_UnderLiquid.NoteLevel(drawNote);
				// RIMMANDRAKE_DRILL_FLOWWORKS_WATER_LAYERS_HE_SAW_STACKED_BLUE: under a clear liquid every face is the DRY pit's (level 0)
				// and WaterSurface lays one sheet over it; an opaque liquid keeps the faces above its line (its terrain is the surface)
				RM_LiquidSurfaceLook look = drawNote > 0 && material && RimMandrakeFlowWorksSettings.liquidSeeThroughEnabled
					? RM_SubmergeDraw.LookAt(map, eng, lookCell) : null;
				bool sheet = look != null && look.seeThrough > 0f;
				cellSheet = sheet;
				float lv = sheet ? 0f : lvTrue;
				// RIMMANDRAKE_DARKEN_PIT_FLOOR_BELOW_GROUND_SLATE_DRAWS_BRIGHTER: the dry floor (and the dry pit seen under a clear sheet)
				// is the ground it was dug in, so its depth tone darkens THAT ground (a slate pit has a slate floor)
				Material ground = (note == 0 || sheet) ? FloorGroundMat(map, eng, c, material) : null;
				if (note == 0 && ground != null)
				{
					Quad(ground, c.x, c.z, 1f, 1f, y - 0.0008f, Opaque, Opaque, UvWorld);
				}
				else if (note == 0 && material && RM_PitReliefMath.ReprintsFloor(true, false, BesideLiquidTerrain(map, c)))
				{
					FloorReprint(map, c, y - 0.0008f);
				}
				int north = NeighbourLevel(map, eng, c + IntVec3.North, d);
				int west = NeighbourLevel(map, eng, c + IntVec3.West, d);
				int east = NeighbourLevel(map, eng, c + IntVec3.East, d);
				int south = NeighbourLevel(map, eng, c + IntVec3.South, d);
				// RIMMANDRAKE_REBUILD_FLOWWORKS_PITS_AS_RELATIVE_TERRAIN: the diagonals, for the corners of a shallower block inside a
				// deeper area (RM_PitReliefMath.ClosesCorner / CornerPiece)
				int nw = NeighbourLevel(map, eng, c + IntVec3.North + IntVec3.West, d);
				int ne = NeighbourLevel(map, eng, c + IntVec3.North + IntVec3.East, d);
				int sw = NeighbourLevel(map, eng, c + IntVec3.South + IntVec3.West, d);
				int se = NeighbourLevel(map, eng, c + IntVec3.South + IntVec3.East, d);
				// RIMMANDRAKE_REDRAW_STEPPED_PIT_INNER_CLIFF_STOPS_SHORT_OF_THE_RIM: the stepped rule (RM_PitReliefMath.PlanStep): a wall
				// shows only the part between the two floors, so a riser's top meets the side walls part way down
				bool relief = RM_UnderLiquid.Relief && material;
				RM_PitReliefMath.StepPlan sp = RM_PitReliefMath.PlanStep(d, north, south, west, east, nw, ne, lv);
				// the outline is spanned at the liquid's TRUE line: a face below it lies under the liquid (under a clear sheet too), so a
				// line runs on over it to the dry face (FloorEdgeSpan)
				float water = d - lvTrue;
				// the outline marks the rim, which stands above any liquid: under a sheet it is drawn after the sheet, in the sheet's
				// own sub-mesh, so the sheet never tints it (a brim-full pit lost its outline under the one surface, live 2026-11-25)
				void DrawOutline()
				{
					if (relief)
					{
						OutlineStep(c, d, north, south, west, east, nw, ne, sw, se, water, y + 0.0009f);
					}
					else
					{
						Outline(c, d, north, south, west, east, y + 0.0009f);
						CornerLines(c, d, north, south, west, east, nw, ne, sw, se, y + 0.0009f);
					}
				}
				if (RimMandrakeFlowWorksSettings.pitOutlineEnabled && !sheet)
				{
					outlineFilter = 0;
					DrawOutline();
				}
				float nd = RM_UnderLiquid.Exposed(d, north, lv);
				float wd = RM_UnderLiquid.Exposed(d, west, lv);
				float ed = RM_UnderLiquid.Exposed(d, east, lv);
				float h = relief ? sp.T : RM_UnderLiquid.NorthFace(nd);
				RM_PitReliefMath.CornerPiece(d, north, west, nw, lv, out float wnw, out float hnw);
				RM_PitReliefMath.CornerPiece(d, north, east, ne, lv, out float wne, out float hne);
				if (sc > 0f && note == 0)
				{
					// principle 5: the SAME empty pit, burned — grey ash over the floor, char at the walls and in patches
					bool dirt = !RM_FaceMaterial.IsStone(eng.OriginalTerrainAt(c));
					ScorchFloor(c, d, north, south, west, east, 1f - h, sc, y - 0.0005f, dirt);
				}
				// RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND: the damp band round the liquid only where it dampens the
				// ground (RM_GroundSoak, the one decider); a dug square with no liquid recorded holds the map's water
				bool damp = drawNote > 0 && material
					&& RM_GroundSoak.Dampens(eng.FluidAt(lookCell) ?? RimMandrakeFlowWorks_DefOf.RM_Fluid_Water);
				eng.NoteDamp(map.cellIndices.CellToIndex(c), drawNote == 0 ? (byte)0 : damp && RM_UnderLiquid.WetAlpha > 0f ? (byte)1 : (byte)2);
				if (!sheet && damp)
				{
					// above the faces (y + 0.001) and the floor shade (y + 0.0012): the band lies on the dry wall over the line
					OpaqueWetEdges(map, eng, c, d, lvTrue, north, south, west, east, nw, ne, relief, y + 0.0012f);
				}
				if (sheet)
				{
					if (RimMandrakeFlowWorksSettings.pitOutlineEnabled)
					{
						outlineFilter = 1;
						outlineMat = null;
						DrawOutline();
					}
					WaterSurface(map, eng, c, d, lvTrue, look, north, south, west, east, nw, ne, damp, relief, y - 0.0008f, ground);
					if (RimMandrakeFlowWorksSettings.pitOutlineEnabled)
					{
						outlineFilter = 2;
						outlineMat = sheetMatDrawn;
						DrawOutline();
						outlineMat = null;
						outlineFilter = 0;
					}
				}
				if (!material)
				{
					if (nd > 0f)
					{
						QuadV(c.x, c.z + 1f - h, 1f, h, y, Dark(d), Rim);
					}
					if (wd > 0f)
					{
						Color32 shade = Dark(d + 1);
						QuadV(c.x, c.z, RM_UnderLiquid.SideFace(wd), 1f, y + 0.001f, shade, shade);
					}
					if (ed > 0f)
					{
						float w = RM_UnderLiquid.SideFace(ed);
						QuadV(c.x + 1f - w, c.z, w, 1f, y + 0.001f, Earth, Earth);
					}
					continue;
				}
				float ww = RM_UnderLiquid.SideFace(wd);
				float ew = RM_UnderLiquid.SideFace(ed);
				if (relief)
				{
					lipDry = note == 0;
					drownedLip = sheet && water > 0.01f && d > water + 1e-3f;
					ReliefCell(map, eng, c, d, sp, south, sw, se, note == 0 || sheet, sc, y, ground != null);
					continue;
				}
				if (nd > 0f)
				{
					NorthFace(map, eng, c, d, h, ww, ew, y, sc, RM_PitReliefMath.FaceFootShade(nd));
				}
				if (wd > 0f)
				{
					SideFace(map, eng, c, c + IntVec3.West, d, ww, h, false, y + 0.001f, sc);
				}
				if (ed > 0f)
				{
					SideFace(map, eng, c, c + IntVec3.East, d, ew, h, true, y + 0.001f, sc);
				}
				if (wnw > 0f)
				{
					CornerFace(map, eng, c, c + IntVec3.North + IntVec3.West, false, wnw, hnw, y + 0.001f);
				}
				if (wne > 0f)
				{
					CornerFace(map, eng, c, c + IntVec3.North + IntVec3.East, true, wne, hne, y + 0.001f);
				}
				if (note == 0 || sheet)
				{
					// every floor shaded by its own depth, the dry pit's under a clear liquid's sheet too
					FloorShade(c, RM_PitReliefMath.FloorShade(d, ground != null), ww, ew, h, wnw, hnw, wne, hne, y + 0.0012f);
				}
			}
			OrderSubMeshesByQueue();
			FinalizeMesh(MeshParts.All);
		}

		private readonly System.Collections.Generic.List<int> subQueues = new System.Collections.Generic.List<int>();
		private readonly System.Collections.Generic.List<LayerSubMesh> subScratch = new System.Collections.Generic.List<LayerSubMesh>();

		/// <summary>The layer's sub-meshes in render-queue order (RM_SubMeshOrderMath): 1.7 draws them in list order, and the list
		/// order was the order the section's first squares asked for each material, so the water sheet and the floor shade
		/// swapped from one section to the next (one still body drawn in two tones split on the section lines).</summary>
		private void OrderSubMeshesByQueue()
		{
			subQueues.Clear();
			for (int i = 0; i < subMeshes.Count; i++)
			{
				subQueues.Add(subMeshes[i].material != null ? subMeshes[i].material.renderQueue : 0);
			}
			if (RM_SubMeshOrderMath.InQueueOrder(subQueues))
			{
				return;
			}
			int[] order = RM_SubMeshOrderMath.ByQueue(subQueues);
			subScratch.Clear();
			for (int i = 0; i < order.Length; i++)
			{
				subScratch.Add(subMeshes[order[i]]);
			}
			subMeshes.Clear();
			subMeshes.AddRange(subScratch);
			subScratch.Clear();
		}

		/// <summary>RIMMANDRAKE_REBUILD_FLOWWORKS_PITS_AS_RELATIVE_TERRAIN: a square's height (or the deck on it) changed; it and its 8
		/// neighbours re-mesh at once (their faces read its height; whether a lid conceals reads its neighbours). The layer re-meshed
		/// only on a floor TERRAIN change, and every floor past 2 m is one terrain, so a pit cut deeper past 2 m kept its old
		/// faces until something else re-meshed the section.</summary>
		public static void RedrawStep(Map map, IntVec3 c)
		{
			if (map?.mapDrawer == null || !c.InBounds(map))
			{
				return;
			}
			ulong flag = RM_WaterLookDraw.LookFlag;
			// the 4-argument form: the 2-argument MapMeshDirty dirties the 8 neighbours' sections only for FogOfWar, Buildings or
			// Roofs (Verse.MapDrawer, 1.6, read in RimSage 2026-11-21), so a neighbour across a section edge kept its old faces.
			// RIMMANDRAKE_REDRAW_STEPPED_PIT_INNER_CLIFF_STOPS_SHORT_OF_THE_RIM: a square's cast shadow reads the plans of the squares
			// toward the sun, up to 2 away under a low sun, which read their own neighbours: the 7x7 re-meshes (each of the 5x5 with
			// its adjacent cells).
			for (int dz = -2; dz <= 2; dz++)
			{
				for (int dx = -2; dx <= 2; dx++)
				{
					IntVec3 q = c + new IntVec3(dx, 0, dz);
					if (q.InBounds(map))
					{
						map.mapDrawer.MapMeshDirty(q, flag != 0 ? flag : (ulong)MapMeshFlagDefOf.Terrain, regenAdjacentCells: true, regenAdjacentSections: false);
					}
				}
			}
		}

		/// <summary>Does this dug square draw pit art? Not under a cover that prints the ground (RM_PitReliefMath.DrawsPitArt).</summary>
		internal static bool DrawsPitArt(Map map, RM_MapComponent_Excavation eng, IntVec3 c, int hollow)
		{
			if (hollow <= 0)
			{
				return false;
			}
			bool covered = Pits.RM_PitCoverUtility.CoverAt(map, c) != null;
			return RM_PitReliefMath.DrawsPitArt(hollow, covered, covered && Pits.RM_PitCoverUtility.LidShowsArt(map, c));
		}

		private readonly float[] floorRects = new float[8];
		/// <summary>The floor under each corner piece's mitred foot (RM_PitReliefMath.FloorUnderMitres), which FloorRects leaves out.</summary>
		private readonly System.Collections.Generic.List<float[]> mitreFloor = new System.Collections.Generic.List<float[]>(2);
		private readonly System.Collections.Generic.List<float[]> mitreCell = new System.Collections.Generic.List<float[]>(1);
		private readonly float[] cornerXz = new float[8];
		private static readonly Color32 ShadeBlack = new Color32(10, 8, 7, 0);

		/// <summary>The floor depth shade's colour (RM_PitReliefMath.FloorTint: pure black, so the floor draws at FloorBrightness).</summary>
		private static readonly Color32 FloorTintColour = new Color32(RM_PitReliefMath.FloorTint, RM_PitReliefMath.FloorTint, RM_PitReliefMath.FloorTint, 0);

		/// <summary>The floor's depth shade: black at RM_PitReliefMath.FloorShade(d) over the floor between the faces
		/// (RM_PitReliefMath.FloorRects, never over a face), so every depth draws apart, past 2 m too.</summary>
		private void FloorShade(IntVec3 c, int d, float ww, float ew, float h, float wnw, float hnw, float wne, float hne, float y)
		{
			FloorShade(c, RM_PitReliefMath.FloorShade(d), ww, ew, h, wnw, hnw, wne, hne, y);
		}

		private void FloorShade(IntVec3 c, float a, float ww, float ew, float h, float wnw, float hnw, float wne, float hne, float y)
		{
			if (!(a > 0f))
			{
				return;
			}
			Color32 k = FloorTintColour;
			k.a = Alpha(a);
			int n = RM_PitReliefMath.FloorRects(ww, ew, h, wnw, hnw, wne, hne, floorRects);
			for (int i = 0; i < n; i++)
			{
				float x0 = floorRects[4 * i], z0 = floorRects[4 * i + 1], x1 = floorRects[4 * i + 2], z1 = floorRects[4 * i + 3];
				QuadVMat(RM_FaceMaterial.TintMat, c.x + x0, c.z + z0, x1 - x0, z1 - z0, y, k, k);
			}
			RM_PitReliefMath.FloorUnderMitres(ww, ew, h, wnw, hnw, wne, hne, mitreFloor);
			foreach (float[] p in mitreFloor)
			{
				Fan(RM_FaceMaterial.TintMat, Verts(c, p, y), Uniform(p.Length / 2, k), false, c.z);
			}
		}

		// ── the stepped rule's draw (RIMMANDRAKE_REDRAW_STEPPED_PIT_INNER_CLIFF_STOPS_SHORT_OF_THE_RIM; RM_PitReliefMath.PlanStep) ──
		// Every face is the bank's own ground, darkened to StepK of its TOP's depth and lit by its facing (a black tint, a white
		// lift only where the sun brightens it past the ground), fading by FaceFade toward its foot; floors darken by StepK; the
		// upper floor at a lip gets a pale band; a fixed north-west sun casts each face's shadow onto the floor past its foot.

		private readonly int[] win = new int[49];
		private bool lipDry;
		private bool drownedLip;
		private bool cellSheet;
		private int outlineFilter;

		private void ReliefCell(Map map, RM_MapComponent_Excavation eng, IntVec3 c, int d, RM_PitReliefMath.StepPlan sp, int south, int sw, int se,
			bool dry, float sc, float y, bool onGround)
		{
			sunHere = RM_PitSunDraw.SunAt(map, eng, c);
			if (sp.T > 0f)
			{
				NorthFaceStep(map, eng, c, sp, y, sc);
			}
			if (sp.L > 0f)
			{
				SideFaceStep(map, eng, c, sp, false, y + 0.001f, sc);
			}
			if (sp.R > 0f)
			{
				SideFaceStep(map, eng, c, sp, true, y + 0.001f, sc);
			}
			if (sp.CnwW > 0f)
			{
				CornerFaceStep(map, eng, c, c + IntVec3.North + IntVec3.West, false, sp.CnwW, sp.CnwH, sp.Znw, y + 0.001f);
			}
			if (sp.CneW > 0f)
			{
				CornerFaceStep(map, eng, c, c + IntVec3.North + IntVec3.East, true, sp.CneW, sp.CneH, sp.Zne, y + 0.001f);
			}
			for (int k = 0; k < RM_PitReliefMath.Wedges; k++)
			{
				if (RM_PitReliefMath.WedgePoly(sp, k, wedgeXz))
				{
					WedgeFaceStep(map, eng, c, sp, k, y + 0.001f);
				}
			}
			if (!dry)
			{
				return;
			}
			if (lipDry)
			{
				LipBands(c, d, sp, south, sw, se, y + 0.0005f, onGround, 1f);
			}
			else if (drownedLip)
			{
				LipBands(c, d, sp, south, sw, se, y + 0.0005f, onGround, 0.55f);
			}
			FloorShadeStep(c, RM_PitReliefMath.StepFloorShade(d, onGround), sp, y + 0.0012f);
			CastShadow(map, eng, c, d, sp, y + 0.0013f);
		}

		/// <summary>A point of the square in its plan's coordinates (x east, y DOWN from the north edge) on the map.</summary>
		private static Vector3 At(IntVec3 c, float x, float yDown, float y) => new Vector3(c.x + x, y, c.z + 1f - yDown);

		private void NorthFaceStep(Map map, RM_MapComponent_Excavation eng, IntVec3 c, RM_PitReliefMath.StepPlan sp, float y, float scorch)
		{
			float t = sp.T, foot = c.z + 1f - t;
			// the face's ends: straight down by hv beside a side wall that runs on above it, then the mitre to the floor strip
			Vector3[] q =
			{
				At(c, sp.Lt, 0f, y), At(c, 1f - sp.Rt, 0f, y), At(c, 1f - sp.Rt, sp.HvR, y), At(c, 1f - sp.R, t, y),
				At(c, sp.L, t, y), At(c, sp.Lt, sp.HvL, y),
			};
			float[] frac = { 0f, 0f, sp.HvR / t, 1f, 1f, sp.HvL / t };
			TerrainDef ground = RM_FaceMaterial.GroundBeside(map, eng, c, c + IntVec3.North, out bool stone);
			Fan(RM_FaceMaterial.FaceMat(ground), q, null, true, foot);
			FaceShadeStep(q, frac, RM_PitReliefMath.StepK(sp.Zn), RM_PitReliefMath.FaceLight(0, sunHere), foot);
			Fan(stone ? RM_FaceMaterial.JointMat : RM_FaceMaterial.StrataMat, Lift(q, 0.0004f), null, true, foot);
			DrainMouthCheeks(map, eng, c, sp, y + 0.0005f);
			MitreCrease(c, sp, y + 0.0006f);
			FootCrease(c, sp.L, 1f - sp.R, 1f - sp.T, 1f - sp.T, true, y + 0.0006f);
			if (scorch > 0f)
			{
				SootFace(c, c.x + sp.L, c.x + 1f - sp.R, foot, c.z + 1f, scorch, y + 0.0007f);
			}
		}

		/// <summary>When a narrow channel opens into a deeper pit (n &lt; d, side &gt;= n, north-diagonal &lt; n), continue the
		/// channel's side-bank cheeks across the recessed mouth so the mouth matches the channel width instead of jumping to a
		/// full-cell dark rectangle (St 31 drain mouth).</summary>
		private void DrainMouthCheeks(Map map, RM_MapComponent_Excavation eng, IntVec3 c, RM_PitReliefMath.StepPlan sp, float y)
		{
			if (sp.Zn >= sp.D || sp.T <= 1e-4f)
			{
				return;
			}
			float lightN = RM_PitReliefMath.FaceLight(0, sunHere);
			if (sp.Zw >= sp.Zn && sp.Znw < sp.Zn)
			{
				float cw = Mathf.Min(0.45f, RM_PitLookMath.SideWidthForDrop(sp.Zn - sp.Znw));
				if (cw > sp.Lt + 0.02f)
				{
					TerrainDef bankGround = RM_FaceMaterial.GroundBeside(map, eng, c, c + IntVec3.North + IntVec3.West, out bool _);
					Vector3[] cq = { At(c, 0f, 0f, y), At(c, cw, 0f, y), At(c, cw, sp.T, y), At(c, 0f, sp.T, y) };
					float[] cf = { 0f, 0f, 1f, 1f };
					Fan(RM_FaceMaterial.FaceMat(bankGround), cq, null, false, c.z + 1f - sp.T);
					FaceShadeStep(cq, cf, RM_PitReliefMath.StepK(sp.Znw), lightN, c.z + 1f - sp.T);
					FootCrease(c, cw, cw, 1f - sp.T, 1f, false, y + 0.0002f);
				}
			}
			if (sp.Ze >= sp.Zn && sp.Zne < sp.Zn)
			{
				float cw = Mathf.Min(0.45f, RM_PitLookMath.SideWidthForDrop(sp.Zn - sp.Zne));
				if (cw > sp.Rt + 0.02f)
				{
					TerrainDef bankGround = RM_FaceMaterial.GroundBeside(map, eng, c, c + IntVec3.North + IntVec3.East, out bool _);
					Vector3[] cq = { At(c, 1f - cw, 0f, y), At(c, 1f, 0f, y), At(c, 1f, sp.T, y), At(c, 1f - cw, sp.T, y) };
					float[] cf = { 0f, 0f, 1f, 1f };
					Fan(RM_FaceMaterial.FaceMat(bankGround), cq, null, false, c.z + 1f - sp.T);
					FaceShadeStep(cq, cf, RM_PitReliefMath.StepK(sp.Zne), lightN, c.z + 1f - sp.T);
					FootCrease(c, 1f - cw, 1f - cw, 1f - sp.T, 1f, false, y + 0.0002f);
				}
			}
		}

		/// <summary>Subtle crisp diagonal crease along NW and NE wall mitres so shaded corners (where north and east walls share
		/// ambient light) keep a clear geometric seam.</summary>
		private void MitreCrease(IntVec3 c, RM_PitReliefMath.StepPlan sp, float y)
		{
			if (sp.T <= 1e-4f)
			{
				return;
			}
			Color32 k = new Color32(10, 8, 7, Alpha(0.32f));
			float hw = RM_PitReliefMath.EdgeLine * 0.42f;
			if (sp.L > sp.Lt + 1e-4f)
			{
				CreaseSegment(At(c, sp.Lt, sp.HvL, y), At(c, sp.L, sp.T, y), hw, k);
			}
			if (sp.R > sp.Rt + 1e-4f)
			{
				CreaseSegment(At(c, 1f - sp.Rt, sp.HvR, y), At(c, 1f - sp.R, sp.T, y), hw, k);
			}
		}

		/// <summary>Subtle crisp seam along a wall foot so shaded east/north walls never dissolve into cast floor shadows.</summary>
		private void FootCrease(IntVec3 c, float x0, float x1, float z0, float z1, bool horizontal, float y)
		{
			if (horizontal ? (x1 - x0 <= 1e-4f) : (z1 - z0 <= 1e-4f))
			{
				return;
			}
			Color32 k = new Color32(10, 8, 7, Alpha(0.30f));
			float hw = RM_PitReliefMath.EdgeLine * 0.36f;
			CreaseSegment(new Vector3(c.x + x0, y, c.z + z0), new Vector3(c.x + x1, y, c.z + z1), hw, k);
		}

		private void CreaseSegment(Vector3 a, Vector3 b, float halfW, Color32 k)
		{
			float dx = b.x - a.x, dz = b.z - a.z;
			float len = Mathf.Sqrt(dx * dx + dz * dz);
			if (len < 1e-4f)
			{
				return;
			}
			float nx = -dz / len * halfW, nz = dx / len * halfW;
			Vector3[] q =
			{
				new Vector3(a.x - nx, a.y, a.z - nz),
				new Vector3(a.x + nx, a.y, a.z + nz),
				new Vector3(b.x + nx, b.y, b.z + nz),
				new Vector3(b.x - nx, b.y, b.z - nz),
			};
			Fan(RM_FaceMaterial.TintMat, q, Uniform(4, k), false, a.z);
		}

		private void SideFaceQuad(TerrainDef ground, IntVec3 c, Vector3[] q, float[] off, float full, bool east, int zTop, float scorch)
		{
			float[] frac = new float[q.Length];
			for (int i = 0; i < q.Length; i++)
			{
				frac[i] = full > 0f ? off[i] / full : 0f;
				if (east)
				{
					q[i].x = c.x + 1f - (q[i].x - c.x);
				}
			}
			if (east)
			{
				System.Array.Reverse(q);
				System.Array.Reverse(frac);
			}
			Fan(RM_FaceMaterial.FaceMat(ground), q, null, false, c.z);
			float light = RM_PitReliefMath.FaceLight(east ? 2 : 1, sunHere);
			float shadedK = light <= (float)RM_PitReliefMath.FixedAmbientRatio + 0.005f ? 0.84f : 1f;
			FaceShadeStep(q, frac, RM_PitReliefMath.StepK(zTop) * shadedK, light, c.z);
			if (scorch > 0f)
			{
				byte st = (byte)(255f * RM_WallFaceMath.FaceSoot(scorch, 0.3f, 0.5f));
				Fan(RM_FaceMaterial.SootMat, Lift(q, 0.0007f), Uniform(q.Length, new Color32(255, 255, 255, st)), false, c.z);
			}
		}

		private void SideFaceStep(Map map, RM_MapComponent_Excavation eng, IntVec3 c, RM_PitReliefMath.StepPlan sp, bool east, float y, float scorch)
		{
			float full = east ? sp.R : sp.L, top = east ? sp.Rt : sp.Lt, hv = east ? sp.HvR : sp.HvL, t = sp.T;
			float cw = east ? sp.CneW : sp.CnwW, ch = east ? sp.CneH : sp.CnwH;
			TerrainDef ground = RM_FaceMaterial.GroundBeside(map, eng, c, east ? c + IntVec3.East : c + IntVec3.West, out bool _);
			int zTop = east ? sp.Ze : sp.Zw;
			if (t <= 0f && cw > 0f)
			{
				// below a corner piece (a channel's mouth, RM_PitReliefMath.PlanStep): the strip starts along the piece's mitred foot
				float innerZTop = 1f - (ch - Mathf.Min(cw, ch) * full / cw);
				SideFaceQuad(ground, c,
					new[] { At(c, 0f, 1f, y), At(c, 0f, ch, y), At(c, full, ch - Mathf.Min(cw, ch) * full / cw, y), At(c, full, 1f, y) },
					new[] { 0f, 0f, full, full }, full, east, zTop, scorch);
				float fx = east ? 1f - full : full;
				FootCrease(c, fx, fx, 0f, innerZTop, false, y + 0.0006f);
				return;
			}
			if (t <= 0f)
			{
				SideFaceQuad(ground, c,
					new[] { At(c, 0f, 1f, y), At(c, 0f, 0f, y), At(c, full, 0f, y), At(c, full, 1f, y) },
					new[] { 0f, 0f, full, full }, full, east, zTop, scorch);
				float fx = east ? 1f - full : full;
				FootCrease(c, fx, fx, 0f, 1f, false, y + 0.0006f);
				return;
			}
			// Partition the stepped side face into convex quads so east-mirroring never produces a non-convex fan that culls or overdraws NorthFaceStep.
			if (top > 1e-5f && hv > 1e-5f)
			{
				SideFaceQuad(ground, c,
					new[] { At(c, 0f, hv, y), At(c, 0f, 0f, y), At(c, top, 0f, y), At(c, top, hv, y) },
					new[] { 0f, 0f, top, top }, full, east, zTop, scorch);
			}
			if (t > hv + 1e-5f)
			{
				SideFaceQuad(ground, c,
					new[] { At(c, 0f, t, y), At(c, 0f, hv, y), At(c, top, hv, y), At(c, full, t, y) },
					new[] { 0f, 0f, top, full }, full, east, zTop, scorch);
			}
			if (t < 1f - 1e-5f)
			{
				SideFaceQuad(ground, c,
					new[] { At(c, 0f, 1f, y), At(c, 0f, t, y), At(c, full, t, y), At(c, full, 1f, y) },
					new[] { 0f, 0f, full, full }, full, east, zTop, scorch);
				float fx = east ? 1f - full : full;
				FootCrease(c, fx, fx, 0f, 1f - t, false, y + 0.0006f);
			}
		}

		private readonly float[] wedgeXz = new float[6];

		/// <summary>A foot wedge (RM_PitReliefMath.WedgePoly): the foot of a neighbour's taller north band carried into this square
		/// where three floors meet, drawn as that band is (its top's ground, tone and facing; the shade's fraction down that band).</summary>
		private void WedgeFaceStep(Map map, RM_MapComponent_Excavation eng, IntVec3 c, RM_PitReliefMath.StepPlan sp, int which, float y)
		{
			bool west = which == RM_PitReliefMath.WedgeW;
			IntVec3 diag = c + IntVec3.North + (west ? IntVec3.West : IntVec3.East);
			int zTop = west ? sp.Znw : sp.Zne;
			Vector3[] q = new Vector3[3];
			float[] frac = new float[3];
			float reach = west ? sp.WgWh : sp.WgEh;
			for (int i = 0; i < 3; i++)
			{
				float x = wedgeXz[2 * i], z = wedgeXz[2 * i + 1];
				q[i] = new Vector3(c.x + x, y, c.z + z);
				frac[i] = (1f - z) / reach;
			}
			TerrainDef ground = RM_FaceMaterial.GroundBeside(map, eng, c, diag, out bool stone);
			float foot = c.z + 1f - reach;
			Fan(RM_FaceMaterial.FaceMat(ground), q, null, true, foot);
			FaceShadeStep(q, frac, RM_PitReliefMath.StepK(zTop), RM_PitReliefMath.FaceLight(0, sunHere), foot);
			Fan(stone ? RM_FaceMaterial.JointMat : RM_FaceMaterial.StrataMat, Lift(q, 0.0004f), null, true, foot);
		}

		private readonly System.Collections.Generic.List<float[]> floorPieces = new System.Collections.Generic.List<float[]>();

		/// <summary>The dry floor's depth shade under the stepped rule: over RM_PitReliefMath.FloorPieces (the floor less the faces and
		/// the foot wedges).</summary>
		private void FloorShadeStep(IntVec3 c, float a, RM_PitReliefMath.StepPlan sp, float y)
		{
			if (!(a > 0f))
			{
				return;
			}
			Color32 k = FloorTintColour;
			k.a = Alpha(a);
			RM_PitReliefMath.FloorPieces(sp, floorPieces);
			foreach (float[] p in floorPieces)
			{
				Fan(RM_FaceMaterial.TintMat, Verts(c, p, y), Uniform(p.Length / 2, k), false, c.z);
			}
		}

		private void CornerFaceStep(Map map, RM_MapComponent_Excavation eng, IntVec3 c, IntVec3 diag, bool east, float w, float h, int zTop, float y)
		{
			RM_PitReliefMath.CornerPoly(east, w, h, cornerXz);
			Vector3[] q = new Vector3[4];
			float[] frac = new float[4];
			for (int i = 0; i < 4; i++)
			{
				float x = cornerXz[2 * i];
				q[i] = new Vector3(c.x + x, y, c.z + cornerXz[2 * i + 1]);
				frac[i] = east ? (1f - x) / w : x / w;
			}
			TerrainDef ground = RM_FaceMaterial.GroundBeside(map, eng, c, diag, out bool _);
			Fan(RM_FaceMaterial.FaceMat(ground), q, null, false, c.z);
			float light = RM_PitReliefMath.FaceLight(east ? 2 : 1, sunHere);
			if (cellSheet)
			{
				light = Mathf.Min(light, (float)RM_PitReliefMath.FixedAmbientRatio);
			}
			FaceShadeStep(q, frac, RM_PitReliefMath.StepK(zTop), light, c.z);
		}

		/// <summary>A face's tone: StepK of its top x its light x (1 - FaceFade x frac), frac 0 at the top line, 1 at the foot. Under 1
		/// a black tint; over 1 (a sunlit face beside the ground) a white lift.</summary>
		private void FaceShadeStep(Vector3[] q, float[] frac, float kTop, float light, float zFoot)
		{
			Color32[] dark = new Color32[q.Length], lift = new Color32[q.Length];
			bool anyDark = false, anyLift = false;
			for (int i = 0; i < q.Length; i++)
			{
				float m = kTop * light * (1f - RM_PitReliefMath.FaceFade * RM_UnderLiquid.Clamp01(frac[i]));
				dark[i] = ShadeBlack;
				dark[i].a = Alpha(m < 1f ? 1f - m : 0f);
				lift[i] = new Color32(255, 248, 232, Alpha(m > 1f ? LightAlpha(m) : 0f));
				anyDark |= dark[i].a > 0;
				anyLift |= lift[i].a > 0;
			}
			if (anyDark)
			{
				Fan(RM_FaceMaterial.TintMat, Lift(q, 0.0002f), dark, false, zFoot);
			}
			if (anyLift)
			{
				Fan(RM_FaceMaterial.ShadeMat, Lift(q, 0.0003f), lift, false, zFoot);
			}
		}

		private readonly float[] joinLines = new float[32];
		private readonly System.Collections.Generic.List<float[]> lipPolys = new System.Collections.Generic.List<float[]>();

		/// <summary>The outline under the stepped rule (RM_PitReliefMath.JoinLines): one width for every piece, centered on the
		/// grid boundary so 4-floor crosses meet without pinwheel jogs; north-edge drop gaps beside higher diagonals are bridged;
		/// under a clear water sheet, drowned step outlines draw beneath the sheet while rim outlines draw above it.</summary>
		private void OutlineStep(IntVec3 c, int d, int north, int south, int west, int east, int nw, int ne, int sw, int se, float water, float y)
		{
			Material m = outlineMat ?? RM_FaceMaterial.OutlineMat;
			Color32 col = new Color32(0, 0, 0, 255);
			float k = RM_PitReliefMath.EdgeLine;
			float hk = 0.5f * k;
			bool PassMatches(int shallowDepth)
			{
				if (outlineFilter == 0) return true;
				bool drowned = shallowDepth > water + 1e-3f;
				return outlineFilter == 1 ? drowned : !drowned;
			}
			void Emit(float x0, float z0, float x1, float z1)
			{
				if (x1 > x0 && z1 > z0)
				{
					QuadVMat(m, c.x + x0, c.z + z0, x1 - x0, z1 - z0, y, col, col);
				}
			}
			float a0, a1;
			if (north < d && PassMatches(north))
			{
				RM_PitReliefMath.FloorEdgeSpan(RM_PitReliefMath.SideN, north, south, west, east, nw, ne, sw, se, out a0, out a1, water);
				if (west >= north && nw < north && a0 > 0f) a0 = 0f;
				if (east >= north && ne < north && a1 < 1f) a1 = 1f;
				Emit(a0, 1f - hk, a1, 1f + hk);
			}
			if (south < d && PassMatches(south))
			{
				RM_PitReliefMath.FloorEdgeSpan(RM_PitReliefMath.SideS, north, south, west, east, nw, ne, sw, se, out a0, out a1, water);
				Emit(a0, -hk, a1, hk);
			}
			if (west < d && PassMatches(west))
			{
				RM_PitReliefMath.FloorEdgeSpan(RM_PitReliefMath.SideW, north, south, west, east, nw, ne, sw, se, out a0, out a1, water);
				Emit(-hk, 1f - a1, hk, 1f - a0);
			}
			if (east < d && PassMatches(east))
			{
				RM_PitReliefMath.FloorEdgeSpan(RM_PitReliefMath.SideE, north, south, west, east, nw, ne, sw, se, out a0, out a1, water);
				Emit(1f - hk, 1f - a1, 1f + hk, 1f - a0);
			}
			if (RM_PitReliefMath.ClosesJoin(d, north, west, nw) && PassMatches(nw)) Emit(-hk, 1f - hk, hk, 1f + hk);
			if (RM_PitReliefMath.ClosesJoin(d, north, east, ne) && PassMatches(ne)) Emit(1f - hk, 1f - hk, 1f + hk, 1f + hk);
			if (RM_PitReliefMath.ClosesJoin(d, south, west, sw) && PassMatches(sw)) Emit(-hk, -hk, hk, hk);
			if (RM_PitReliefMath.ClosesJoin(d, south, east, se) && PassMatches(se)) Emit(1f - hk, -hk, 1f + hk, hk);
		}

		/// <summary>The pale band of this floor along an edge where its neighbour is deeper (his "differently colored edge"), each
		/// part laid once (RM_PitReliefMath.JoinLips).</summary>
		private void LipBands(IntVec3 c, int d, RM_PitReliefMath.StepPlan sp, int south, int sw, int se, float y, bool onGround, float alphaScale = 1f)
		{
			Color32 w = new Color32(255, 248, 232, Alpha(RM_PitReliefMath.StepLipAlpha(d, onGround) * alphaScale));
			RM_PitReliefMath.JoinLips(d, sp.Zn, south, sp.Zw, sp.Ze, sp.Znw, sp.Zne, sw, se, sp, lipPolys);
			foreach (float[] p in lipPolys)
			{
				Fan(RM_FaceMaterial.ShadeMat, Verts(c, p, y), Uniform(p.Length / 2, w), false, c.z);
			}
		}

		/// <summary>The cast shadow over the dry floor: a vertex grid (8 a cell) whose black alpha is ShadowDarkFor(sun) x (1 - Lit), read
		/// from the 5x5 depths round the square (RM_PitReliefMath.Lit) under the game's sun as it reaches the square. Skipped when the sun
		/// gives no shadow there or nothing in reach is shallower.</summary>
		private void CastShadow(Map map, RM_MapComponent_Excavation eng, IntVec3 c, int d, RM_PitReliefMath.StepPlan sp, float y)
		{
			// 7x7: a low sun's shadow reaches 2 squares (slope 2), and the plan of a square it reaches reads that square's neighbours
			for (int r = -3; r <= 3; r++)
			{
				for (int k = -3; k <= 3; k++)
				{
					win[(r + 3) * 7 + (k + 3)] = r == 0 && k == 0 ? d : NeighbourLevel(map, eng, c + new IntVec3(k, 0, -r), d);
				}
			}
			if (!RM_PitReliefMath.MayBeShaded(win, sunHere))
			{
				return;
			}
			float dark = RM_PitReliefMath.ShadowDarkFor(sunHere);
			bool wedged = RM_PitReliefMath.HasWedge(sp);
			int n = RM_PitReliefMath.FloorRects(sp.L, sp.R, sp.T, sp.CnwW, sp.CnwH, sp.CneW, sp.CneH, floorRects);
			for (int i = 0; i < n; i++)
			{
				float x0 = floorRects[4 * i], z0 = floorRects[4 * i + 1], x1 = floorRects[4 * i + 2], z1 = floorRects[4 * i + 3];
				int nx = Mathf.Max(1, Mathf.CeilToInt((x1 - x0) * 8f)), nz = Mathf.Max(1, Mathf.CeilToInt((z1 - z0) * 8f));
				if (wedged)
				{
					// a foot wedge is face, not floor: the shadow goes cell by cell, each cell cut away from the wedge
					for (int a = 0; a < nx; a++)
					{
						for (int b = 0; b < nz; b++)
						{
							float cx0 = x0 + (x1 - x0) * a / nx, cx1 = x0 + (x1 - x0) * (a + 1) / nx;
							float cz0 = z0 + (z1 - z0) * b / nz, cz1 = z0 + (z1 - z0) * (b + 1) / nz;
							float[] q = RM_PitReliefMath.ClipWedges(sp, new[] { cx0, cz0, cx0, cz1, cx1, cz1, cx1, cz0 });
							if (q.Length < 6)
							{
								continue;
							}
							Color32[] cc = new Color32[q.Length / 2];
							bool anyCell = false;
							for (int v = 0; v < cc.Length; v++)
							{
								Color32 k = ShadeBlack;
								k.a = Alpha(dark * (1f - RM_PitReliefMath.Lit(win, q[2 * v], 1f - q[2 * v + 1], sunHere)));
								anyCell |= k.a > 0;
								cc[v] = k;
							}
							if (anyCell)
							{
								Fan(RM_FaceMaterial.TintMat, Verts(c, q, y), cc, false, c.z);
							}
						}
					}
					continue;
				}
				Color32[,] col = new Color32[nx + 1, nz + 1];
				bool any = false;
				for (int a = 0; a <= nx; a++)
				{
					for (int b = 0; b <= nz; b++)
					{
						float fx = x0 + (x1 - x0) * a / nx, fz = z0 + (z1 - z0) * b / nz;
						Color32 k = ShadeBlack;
						k.a = Alpha(dark * (1f - RM_PitReliefMath.Lit(win, fx, 1f - fz, sunHere)));
						any |= k.a > 0;
						col[a, b] = k;
					}
				}
				if (any)
				{
					Grid(RM_FaceMaterial.TintMat, c.x + x0, c.z + z0, x1 - x0, z1 - z0, nx, col, y, nz);
				}
			}
			// the floor under each corner piece's mitred foot, cut on the upper floor rect's own sample lines so the shade meets it
			if (RM_PitReliefMath.FloorUnderMitres(sp.L, sp.R, sp.T, sp.CnwW, sp.CnwH, sp.CneW, sp.CneH, mitreFloor) == 0)
			{
				return;
			}
			float gx0 = sp.L, gx1 = 1f - sp.R, gTop = 1f - sp.T, gzc = Mathf.Min(gTop, 1f - Mathf.Max(sp.CnwH, sp.CneH));
			int gx = Mathf.Max(1, Mathf.CeilToInt((gx1 - gx0) * 8f)), gz = Mathf.Max(1, Mathf.CeilToInt((gTop - gzc) * 8f));
			foreach (float[] p in mitreFloor)
			{
				for (int a = 0; a < gx; a++)
				{
					for (int b = 0; b < gz; b++)
					{
						float cx0 = gx0 + (gx1 - gx0) * a / gx, cx1 = gx0 + (gx1 - gx0) * (a + 1) / gx;
						float cz0 = gzc + (gTop - gzc) * b / gz, cz1 = gzc + (gTop - gzc) * (b + 1) / gz;
						mitreCell.Clear();
						RM_PitReliefMath.AddUnderLine(p, -1, 0f, cx0, cx1, cz0, cz1, mitreCell);
						if (mitreCell.Count == 0)
						{
							continue;
						}
						float[] q = mitreCell[0];
						mitreCell.Clear();
						Color32[] col = new Color32[q.Length / 2];
						bool any = false;
						for (int v = 0; v < col.Length; v++)
						{
							Color32 k = ShadeBlack;
							k.a = Alpha(dark * (1f - RM_PitReliefMath.Lit(win, q[2 * v], 1f - q[2 * v + 1], sunHere)));
							any |= k.a > 0;
							col[v] = k;
						}
						if (any)
						{
							Fan(RM_FaceMaterial.TintMat, Verts(c, q, y), col, false, c.z);
						}
					}
				}
			}
		}

		private static Color32[] Uniform(int n, Color32 c)
		{
			Color32[] r = new Color32[n];
			for (int i = 0; i < n; i++)
			{
				r[i] = c;
			}
			return r;
		}

		/// <summary>A convex (or star-shaped from v[0]) polygon as a fan from v[0]; colours per vertex (null: white); faceUv: u
		/// along x, v from <paramref name="zFoot"/> (as Poly), else world uv.</summary>
		private void Fan(Material mat, Vector3[] v, Color32[] col, bool faceUv, float zFoot)
		{
			if (mat == null || v.Length < 3)
			{
				return;
			}
			LayerSubMesh sm = GetSubMesh(mat);
			int b = sm.verts.Count;
			for (int i = 0; i < v.Length; i++)
			{
				sm.verts.Add(v[i]);
				sm.uvs.Add(faceUv ? new Vector3(v[i].x, (v[i].z - zFoot) * 2f, 0f) : new Vector3(v[i].x, v[i].z, 0f));
				sm.colors.Add(col != null ? col[i] : White);
			}
			for (int i = 1; i + 1 < v.Length; i++)
			{
				sm.tris.Add(b);
				sm.tris.Add(b + i);
				sm.tris.Add(b + i + 1);
			}
		}

		/// <summary>The side face of a shallower block continued down beside it into a north corner of this square (the convex
		/// corner the camera sees), in the block's ground, lit as a side bevel, its foot mitred (RM_PitReliefMath.CornerPoly).</summary>
		private void CornerFace(Map map, RM_MapComponent_Excavation eng, IntVec3 c, IntVec3 diag, bool east, float w, float h, float y)
		{
			RM_PitReliefMath.CornerPoly(east, w, h, cornerXz);
			Vector3[] q = new Vector3[4];
			for (int i = 0; i < 4; i++)
			{
				q[i] = new Vector3(c.x + cornerXz[2 * i], y, c.z + cornerXz[2 * i + 1]);
			}
			TerrainDef ground = RM_FaceMaterial.GroundBeside(map, eng, c, diag, out bool _);
			Material face = RM_FaceMaterial.FaceMat(ground);
			if (face != null)
			{
				Poly(face, q, White, White, false, h);
			}
			byte a = (byte)(255f * LightAlpha(RM_WallFaceMath.WallSideLight));
			Poly(RM_FaceMaterial.ShadeMat, Lift(q, 0.0002f), new Color32(255, 248, 232, a), new Color32(255, 248, 232, a), false, h);
		}

		/// <summary>The outline's corner quadrants: where a diagonal neighbour is shallower and neither square beside it is, no line
		/// of this square's reaches that corner, so the block's outline would break there (RM_PitReliefMath.ClosesCorner).</summary>
		private void CornerLines(IntVec3 c, int d, int north, int south, int west, int east, int nw, int ne, int sw, int se, float y)
		{
			Material m = outlineMat ?? RM_FaceMaterial.OutlineMat;
			Color32 k = new Color32(0, 0, 0, 255);
			float sl = RM_WallFaceMath.SideLine, r = RM_WallFaceMath.RimLine;
			if (RM_PitReliefMath.ClosesCorner(d, north, west, nw))
			{
				QuadVMat(m, c.x, c.z + 1f - r, sl, r, y, k, k);
			}
			if (RM_PitReliefMath.ClosesCorner(d, north, east, ne))
			{
				QuadVMat(m, c.x + 1f - sl, c.z + 1f - r, sl, r, y, k, k);
			}
			if (RM_PitReliefMath.ClosesCorner(d, south, west, sw))
			{
				QuadVMat(m, c.x, c.z, sl, RM_WallFaceMath.SouthLining(d - sw), y, k, k);
			}
			if (RM_PitReliefMath.ClosesCorner(d, south, east, se))
			{
				QuadVMat(m, c.x + 1f - sl, c.z, sl, RM_WallFaceMath.SouthLining(d - se), y, k, k);
			}
		}

		/// <summary>The far (north) bank's face, drawn as vanilla draws a wall's south bevel (MEASURED from the owner's
		/// steel-wall shot): a flat band the ground's own material, lit x1.85 against the ground, hanging directly from
		/// the rim, with 45-degree mitred lower corners where a side bevel meets it.</summary>
		private void NorthFace(Map map, RM_MapComponent_Excavation eng, IntVec3 c, int d, float h, float ww, float ew, float y, float scorch,
			float foot)
		{
			float top = c.z + 1f;
			float bot = top - h;
			float xl = c.x, xr = c.x + 1f;
			float il = RM_WallFaceMath.MitreInset(ww, h), ir = RM_WallFaceMath.MitreInset(ew, h);
			TerrainDef ground = RM_FaceMaterial.GroundBeside(map, eng, c, c + IntVec3.North, out bool stone);
			Material face = RM_FaceMaterial.FaceMat(ground);
			// trapezoid: bottom-left, top-left, top-right, bottom-right
			Vector3[] q = { new Vector3(xl + il, y, bot), new Vector3(xl, y, top), new Vector3(xr, y, top), new Vector3(xr - ir, y, bot) };
			if (face != null)
			{
				Poly(face, q, White, White, false, h);
			}
			// lit like the wall bevel; only a touch darker at the foot the deeper the cut (depth still reads)
			byte aTop = (byte)(255f * LightAlpha(RM_WallFaceMath.WallFaceLight));
			byte aFoot = (byte)(Mathf.Max(0f, aTop - 12f * d));
			Poly(RM_FaceMaterial.ShadeMat, Lift(q, 0.0002f), new Color32(255, 248, 232, aFoot), new Color32(255, 248, 232, aTop), false, h);
			Poly(stone ? RM_FaceMaterial.JointMat : RM_FaceMaterial.StrataMat, Lift(q, 0.0004f), White, White, true, h);
			// RIMMANDRAKE_REBUILD_FLOWWORKS_PITS_AS_RELATIVE_TERRAIN: past the tallest face (2.5 m) a dark foot keeps telling drops apart
			if (foot > 0f)
			{
				Color32 kf = ShadeBlack, kt = ShadeBlack;
				kf.a = Alpha(foot);
				Poly(RM_FaceMaterial.TintMat, Lift(q, 0.0006f), kf, kt, false, h);
			}
			if (scorch > 0f)
			{
				SootFace(c, xl + il, xr - ir, bot, top, scorch, y + 0.0007f);
			}
		}

		/// <summary>A side bank as vanilla's side bevel: a strip lit x1.29, its top end mitred where the north face meets
		/// it, running down to the near edge.</summary>
		private void SideFace(Map map, RM_MapComponent_Excavation eng, IntVec3 c, IntVec3 n, int d, float w, float northH, bool east, float y, float scorch)
		{
			float top = c.z + 1f;
			float x0 = east ? c.x + 1f - w : c.x;
			float x1 = x0 + w;
			// mitre: the edge touching the bank is full height; the inner edge stops where the north face's foot is
			float innerTop = northH > 0f ? top - northH : top;
			Vector3[] q = east
				? new[] { new Vector3(x0, y, c.z), new Vector3(x0, y, innerTop), new Vector3(x1, y, top), new Vector3(x1, y, c.z) }
				: new[] { new Vector3(x0, y, c.z), new Vector3(x0, y, top), new Vector3(x1, y, innerTop), new Vector3(x1, y, c.z) };
			TerrainDef ground = RM_FaceMaterial.GroundBeside(map, eng, c, n, out bool _);
			Material face = RM_FaceMaterial.FaceMat(ground);
			if (face != null)
			{
				Poly(face, q, White, White, false, 1f);
			}
			byte a = (byte)(255f * LightAlpha(RM_WallFaceMath.WallSideLight));
			Poly(RM_FaceMaterial.ShadeMat, Lift(q, 0.0002f), new Color32(255, 248, 232, a), new Color32(255, 248, 232, a), false, 1f);
			if (scorch > 0f)
			{
				byte sf = (byte)(255f * RM_WallFaceMath.FaceSoot(scorch, 0f, 0.5f));
				byte st = (byte)(255f * RM_WallFaceMath.FaceSoot(scorch, 0.6f, 0.5f));
				Poly(RM_FaceMaterial.SootMat, Lift(q, 0.0007f), new Color32(255, 255, 255, sf), new Color32(255, 255, 255, st), false, 1f);
			}
		}

		/// <summary>White-blend alpha that brightens a mid-dark ground by <paramref name="mult"/> (alpha blend toward
		/// white: g' = g(1-a) + a; solved at a typical ground value of 0.30).</summary>
		private static float LightAlpha(float mult)
		{
			const float g = 0.30f;
			return Mathf.Clamp01((g * mult - g) / (1f - g));
		}

		private static Vector3[] Lift(Vector3[] q, float dy)
		{
			Vector3[] r = new Vector3[q.Length];
			for (int i = 0; i < q.Length; i++)
			{
				r[i] = new Vector3(q[i].x, q[i].y + dy, q[i].z);
			}
			return r;
		}

		/// <summary>The pit's footprint as a closed BLACK outline — vanilla outlines every wall edge — drawn whether or
		/// not liquid stands in it (it marks the edge, not the face). The near (south) edge is heavier and grows with
		/// the drop: the owner's "black-lining on the southern edge".</summary>
		private void Outline(IntVec3 c, int d, int north, int south, int west, int east, float y)
		{
			Material m = outlineMat ?? RM_FaceMaterial.OutlineMat;
			Color32 k = new Color32(0, 0, 0, 255);
			int sd = d - south;
			if (sd > 0)
			{
				QuadVMat(m, c.x, c.z, 1f, RM_WallFaceMath.SouthLining(sd), y, k, k);
			}
			if (d - north > 0)
			{
				float r = RM_WallFaceMath.RimLine;
				QuadVMat(m, c.x, c.z + 1f - r, 1f, r, y, k, k);
			}
			float sl = RM_WallFaceMath.SideLine;
			if (d - west > 0)
			{
				QuadHMat(m, c.x, c.z, sl, 1f, y, k, k);
			}
			if (d - east > 0)
			{
				QuadHMat(m, c.x + 1f - sl, c.z, sl, 1f, y, k, k);
			}
		}

		/// <summary>True when an undug cell touches (8-way) a dug cell that draws as a hole (not one under a concealing lid).</summary>
		private static bool BordersOpenCut(Map map, RM_MapComponent_Excavation eng, IntVec3 c)
		{
			for (int i = 0; i < 8; i++)
			{
				IntVec3 n = c + GenAdj.AdjacentCells[i];
				if (n.InBounds(map) && DrawsPitArt(map, eng, n, eng.HollowDepthAt(n)))
				{
					return true;
				}
			}
			return false;
		}

		/// <summary>The bank's own ground redrawn over a cell bordering a cut, so the cut's terrain (gravel, water)
		/// no longer smears soft-edged over the bank: the edge stays crisp under the black outline, and the near-lip
		/// occluder (same material) matches it with no seam.</summary>
		private void Collar(Map map, IntVec3 c, float y)
		{
			TerrainDef t = map.terrainGrid.TerrainAt(c);
			if (t == null || t.IsWater)
			{
				return;
			}
			Material m = RM_FaceMaterial.FaceMat(t);
			if (m != null)
			{
				Quad(m, c.x, c.z, 1f, 1f, y, White, White, UvWorld);
			}
		}

		// ── scorch (principle 5), round 3: textured ash and soot from GPT concept art (Transient/scorch_concept_2026-10-06)
		//    — owner, 2026-10-06, of the starburst round: "those look ridiculous". Coverage per vertex, grain from the
		//    textures, edges broken by the terrain-fade shader's rough alpha: no stamps, no repeating shapes. ──

		private const float ScorchUv = 1f / 3f;   // one texture repeat per three cells
		private static readonly Color32 Tint = new Color32(150, 72, 30, 0);

		private static float Blotch(float x, float z)
		{
			// two octaves of world-space Perlin: patches a couple of cells across, never a repeat inside a pit
			return Mathf.Clamp01(0.65f * Mathf.PerlinNoise(x * 0.55f + 31.7f, z * 0.55f + 11.3f)
				+ 0.35f * Mathf.PerlinNoise(x * 1.7f + 5.1f, z * 1.7f + 77.9f));
		}

		/// <summary>Low-frequency, domain-warped noise for the halo's reach: big lumpy lobes, different on each side.</summary>
		private static float Lobes(float x, float z)
		{
			float wx = x + 1.6f * (Mathf.PerlinNoise(x * 0.31f + 3.3f, z * 0.31f + 9.1f) - 0.5f);
			float wz = z + 1.6f * (Mathf.PerlinNoise(x * 0.31f + 41.2f, z * 0.31f + 2.7f) - 0.5f);
			return Mathf.Clamp01(0.7f * Mathf.PerlinNoise(wx * 0.62f + 17.1f, wz * 0.62f + 5.9f)
				+ 0.3f * Mathf.PerlinNoise(wx * 2.1f + 8.8f, wz * 2.1f + 61.3f));
		}

		/// <summary>The burned floor: the ash texture over (nearly) all of it, the soot texture at the walls and in soft
		/// patches, and a faint rust heat tint in a band just off the walls. 6x6 vertex grid per cell.</summary>
		private void ScorchFloor(IntVec3 c, int d, int north, int south, int west, int east, float hTop, float s, float y, bool dirt)
		{
			const int N = 6;
			bool wn = north < d, ws = south < d, ww = west < d, we = east < d;
			Color32[,] ash = new Color32[N + 1, N + 1];
			Color32[,] soot = new Color32[N + 1, N + 1];
			Color32[,] tint = new Color32[N + 1, N + 1];
			for (int i = 0; i <= N; i++)
			{
				for (int j = 0; j <= N; j++)
				{
					float lx = i / (float)N, lz = j / (float)N * hTop;
					float x = c.x + lx, z = c.z + lz;
					float dist = 9f;
					if (wn) dist = Mathf.Min(dist, hTop - lz);
					if (ws) dist = Mathf.Min(dist, lz);
					if (ww) dist = Mathf.Min(dist, lx);
					if (we) dist = Mathf.Min(dist, 1f - lx);
					float n = Blotch(x, z);
					ash[i, j] = new Color32(255, 255, 255, (byte)(255f * RM_WallFaceMath.AshCover(s, n, dirt)));
					soot[i, j] = new Color32(255, 255, 255, (byte)(255f * RM_WallFaceMath.CharCover(s, Blotch(x + 13.7f, z + 4.1f), dist, dirt)));
					Color32 t = Tint;
					t.a = (byte)(255f * RM_WallFaceMath.HeatTint(s, Blotch(x + 7.3f, z + 21.9f), dist, dirt));
					tint[i, j] = t;
				}
			}
			Grid(dirt ? RM_FaceMaterial.DirtAshMat : RM_FaceMaterial.AshMat, c.x, c.z, 1f, hTop, N, ash, y, -1, ScorchUv);
			Grid(RM_FaceMaterial.SootMat, c.x, c.z, 1f, hTop, N, soot, y + 0.0001f, -1, ScorchUv);
			Grid(RM_FaceMaterial.TintMat, c.x, c.z, 1f, hTop, N, tint, y + 0.0002f);
			// the ash is lighter than the bare floor it covers, so the depth must be put back: a flat shade by depth
			Color32 deep = new Color32(10, 8, 7, (byte)(255f * RM_WallFaceMath.AshDepthShade(d) * Mathf.Min(1f, s * 2f)));
			QuadVMat(RM_FaceMaterial.TintMat, c.x, c.z, 1f, hTop, y + 0.0003f, deep, deep);
			// debris (round 4): char lumps and ash flakes, seeded per cell — stable across save/load, no grid
			int pieces = RM_WallFaceMath.DebrisCount(s, c.x, c.z);
			for (int k = 0; k < pieces; k++)
			{
				RM_WallFaceMath.DebrisPiece(c.x, c.z, k, hTop, RM_FaceMaterial.DebrisVariants, out float lx, out float lz,
					out float size, out float rot, out bool isChar, out int v);
				Material m = RM_FaceMaterial.DebrisMat(isChar, v);
				if (m != null)
				{
					Sprite(m, c.x + lx, c.z + lz, size, rot, y + 0.0004f);
				}
			}
		}

		/// <summary>A square sprite centred on (cx,cz), <paramref name="size"/> cells across, rotated by
		/// <paramref name="rotDeg"/>.</summary>
		private void Sprite(Material mat, float cx, float cz, float size, float rotDeg, float y)
		{
			LayerSubMesh sm = GetSubMesh(mat);
			int n = sm.verts.Count;
			float a = rotDeg * Mathf.Deg2Rad, h = size * 0.5f;
			float ca = Mathf.Cos(a) * h, sa = Mathf.Sin(a) * h;
			// corners: bottom-left, top-left, top-right, bottom-right (same winding as Quad)
			sm.verts.Add(new Vector3(cx - ca + sa, y, cz - sa - ca));
			sm.verts.Add(new Vector3(cx - ca - sa, y, cz - sa + ca));
			sm.verts.Add(new Vector3(cx + ca - sa, y, cz + sa + ca));
			sm.verts.Add(new Vector3(cx + ca + sa, y, cz + sa - ca));
			sm.uvs.Add(new Vector3(0f, 0f, 0f));
			sm.uvs.Add(new Vector3(0f, 1f, 0f));
			sm.uvs.Add(new Vector3(1f, 1f, 0f));
			sm.uvs.Add(new Vector3(1f, 0f, 0f));
			for (int i = 0; i < 4; i++)
			{
				sm.colors.Add(White);
			}
			Tris(sm, n);
		}

		/// <summary>Soot on a north face: the soot texture, heaviest at the foot, a band under the rim, and vertical
		/// plumes (noise stretched up the face) so it reads as smoke-stained, not painted.</summary>
		private void SootFace(IntVec3 c, float xl, float xr, float bot, float top, float s, float y)
		{
			const int NX = 8, R = 5;
			float h = top - bot;
			Color32[,] g = new Color32[NX + 1, R + 1];
			for (int i = 0; i <= NX; i++)
			{
				float x = xl + (xr - xl) * i / NX;
				for (int j = 0; j <= R; j++)
				{
					float v = j / (float)R;
					float p = Mathf.PerlinNoise(x * 4.3f + 12.9f, v * 0.8f + c.z * 0.37f);
					g[i, j] = new Color32(255, 255, 255, (byte)(255f * RM_WallFaceMath.FaceSoot(s, v, p)));
				}
			}
			Grid(RM_FaceMaterial.SootMat, xl, bot, xr - xl, h, NX, g, y, R, ScorchUv);
			// drip streaks (round 4, as concept_dirt_v3): narrow dark runs hanging from the rim, tapering as they go down
			int drips = RM_WallFaceMath.DripCount(c.x, c.z);
			for (int k = 0; k < drips; k++)
			{
				RM_WallFaceMath.Drip(c.x, c.z, k, out float u, out float w, out float len);
				float x = xl + (xr - xl) * u;
				float zb = top - h * len;
				float ds = RM_WallFaceMath.DripStrength(c.x, c.z, k);
				Color32 head = new Color32(14, 10, 8, (byte)(255f * ds * s));
				Color32 tail = new Color32(14, 10, 8, 0);
				// a soft, wider stain behind each run so it reads as soot washed down, not a painted tooth
				Vector3[] halo = { new Vector3(x - w * 0.6f, y + 0.00025f, zb), new Vector3(x - w * 1.4f, y + 0.00025f, top),
					new Vector3(x + w * 1.4f, y + 0.00025f, top), new Vector3(x + w * 0.6f, y + 0.00025f, zb) };
				Poly(RM_FaceMaterial.TintMat, halo, tail, new Color32(14, 10, 8, (byte)(90f * ds * s)), false, h);
				Vector3[] q = { new Vector3(x - w * 0.15f, y + 0.0003f, zb), new Vector3(x - w * 0.5f, y + 0.0003f, top),
					new Vector3(x + w * 0.5f, y + 0.0003f, top), new Vector3(x + w * 0.15f, y + 0.0003f, zb) };
				Poly(RM_FaceMaterial.TintMat, q, tail, head, false, h);
			}
		}

		/// <summary>The smoke halo on undug ground round a burned cut: per vertex, the distance to the nearest burned
		/// cell within two cells, turned into soot coverage whose reach the lobe noise sets — lumpy, uneven, darkest
		/// at the lip.</summary>
		// scratch for ScorchHalo, reused for every cell of this section's regeneration (every entry is rewritten before use)
		private readonly IntVec3[] haloCells = new IntVec3[25];
		private readonly float[] haloStr = new float[25];
		private readonly Color32[,] haloGrid = new Color32[7, 7];

		private void ScorchHalo(Map map, RM_PitScorch scorch, IntVec3 c, float y)
		{
			// burned cells within reach, with their strength
			float best = 0f;
			int nb = 0;
			IntVec3[] cells = haloCells;
			float[] str = haloStr;
			for (int dx = -2; dx <= 2; dx++)
			{
				for (int dz = -2; dz <= 2; dz++)
				{
					IntVec3 n = new IntVec3(c.x + dx, 0, c.z + dz);
					float sn = scorch.StrengthAt(n);
					if (sn > 0f)
					{
						cells[nb] = n;
						str[nb] = sn;
						nb++;
						if (sn > best) best = sn;
					}
				}
			}
			if (nb == 0)
			{
				return;
			}
			const int N = 6;
			Color32[,] g = haloGrid;
			for (int i = 0; i <= N; i++)
			{
				for (int j = 0; j <= N; j++)
				{
					float x = c.x + i / (float)N, z = c.z + j / (float)N;
					float a = 0f;
					float lobe = Lobes(x, z);
					for (int k = 0; k < nb; k++)
					{
						float ddx = Mathf.Max(0f, Mathf.Max(cells[k].x - x, x - (cells[k].x + 1f)));
						float ddz = Mathf.Max(0f, Mathf.Max(cells[k].z - z, z - (cells[k].z + 1f)));
						a = Mathf.Max(a, RM_WallFaceMath.HaloCover(str[k], Mathf.Sqrt(ddx * ddx + ddz * ddz), lobe));
					}
					g[i, j] = new Color32(255, 255, 255, (byte)(255f * a));
				}
			}
			Grid(RM_FaceMaterial.SootMat, c.x, c.z, 1f, 1f, N, g, y, -1, ScorchUv);
		}

		// ── one water surface (RIMMANDRAKE_DRILL_FLOWWORKS_WATER_LAYERS_HE_SAW_STACKED_BLUE; RM_PitReliefMath.SheetPieces; twin
		//    model/water_surface.py) ──
		// Owner, walk 2026-11-25: "Station 6 still shows odd pit walls under water ... Look at the corners", and of station 22: "I
		// suspect you're applying multiple layers over each other instead of calculating a single one". The census
		// (jawa/cell_draw_census) counted nine sheet pieces at alpha 0..229 on one square, and the drowned walls drawn as plain
		// rectangles in a paler light than the dry pit's. Now a square under a clear liquid is drawn as the DRY pit (Regenerate passes
		// level 0 to every face), and over it lies ONE sheet: one colour and one alpha (its level's Seen with the wet-ground darkening
		// composed in), over the dry pit cut by the waterline on each face. A shut sluice with one dry side carries it on its wet
		// half. Opaque liquids (clarity 0: tar, oil, blood) draw nothing here: their own terrain is the surface.

		private readonly System.Collections.Generic.List<float[]> sheetPieces = new System.Collections.Generic.List<float[]>();
		private readonly System.Collections.Generic.List<float[]> facePolys = new System.Collections.Generic.List<float[]>();
		private readonly System.Collections.Generic.List<int> faceKinds = new System.Collections.Generic.List<int>();
		private readonly System.Collections.Generic.List<float> faceCuts = new System.Collections.Generic.List<float>();
		private readonly System.Collections.Generic.List<int> faceTops = new System.Collections.Generic.List<int>();

		/// <summary>The liquid's one surface over a dug square holding <paramref name="lv"/> notches of a clear liquid: the dry floor
		/// printed opaque (the liquid's terrain has replaced it), then ONE sheet, then the damp band on the dry wall just above the
		/// line.</summary>
		private void WaterSurface(Map map, RM_MapComponent_Excavation eng, IntVec3 c, int d, float lv, RM_LiquidSurfaceLook look,
			int north, int south, int west, int east, int nw, int ne, bool damp, bool relief, float y, Material groundFloor)
		{
			Window(map, eng, c, out float wx0, out float wx1, out float wz0, out float wz1);
			DryFaces(d, lv, north, south, west, east, nw, ne, relief, out RM_PitReliefMath.StepPlan full, out float ww, out float ew,
				out float h, out float wnw, out float hnw, out float wne, out float hne);
			// the floor between the faces, opaque in the dry pit's own ground (the liquid's terrain replaced it)
			TerrainDef floor = RM_ExcavationDepth.DryTerrainFor((byte)Mathf.Clamp(d, RM_ExcavationDepth.Shallow, 255)) ?? TerrainDefOf.Soil;
			Material floorMat = groundFloor ?? RM_FaceMaterial.FaceMat(floor);
			sheetPieces.Clear();
			if (relief)
			{
				// the floor less the faces and the foot wedges (RM_PitReliefMath.FloorPieces, as SheetPieces)
				RM_PitReliefMath.FloorPieces(full, floorPieces);
				foreach (float[] p in floorPieces)
				{
					Fan(floorMat, Verts(c, p, y), Uniform(p.Length / 2, Opaque), false, c.z);
					RM_PitReliefMath.AddUnderLine(p, -1, 0f, wx0, wx1, wz0, wz1, sheetPieces);
				}
			}
			else
			{
				int nr = RM_PitReliefMath.FloorRects(ww, ew, h, wnw, hnw, wne, hne, floorRects);
				for (int i = 0; i < nr; i++)
				{
					float x0 = floorRects[4 * i], z0 = floorRects[4 * i + 1], x1 = floorRects[4 * i + 2], z1 = floorRects[4 * i + 3];
					Quad(floorMat, c.x + x0, c.z + z0, x1 - x0, z1 - z0, y, Opaque, Opaque, UvWorld);
					RM_PitReliefMath.AddUnderLine(new[] { x0, z0, x0, z1, x1, z1, x1, z0 }, -1, 0f, wx0, wx1, wz0, wz1, sheetPieces);
				}
				RM_PitReliefMath.FloorUnderMitres(ww, ew, h, wnw, hnw, wne, hne, mitreFloor);
				foreach (float[] p in mitreFloor)
				{
					Fan(floorMat, Verts(c, p, y), Uniform(p.Length / 2, Opaque), false, c.z);
					RM_PitReliefMath.AddUnderLine(p, -1, 0f, wx0, wx1, wz0, wz1, sheetPieces);
				}
			}
			int floorCount = sheetPieces.Count;
			for (int i = 0; i < facePolys.Count; i++)
			{
				RM_PitReliefMath.AddUnderLine(facePolys[i], faceKinds[i], faceCuts[i], wx0, wx1, wz0, wz1, sheetPieces);
			}
			if (relief)
			{
				RM_PitReliefMath.AddCornerFeet(full, d - lv, wx0, wx1, wz0, wz1, sheetPieces);
				AddCornerWaterBevels(full, d - lv, wx0, wx1, wz0, wz1, sheetPieces);
			}
			// ONE sheet: floor pieces at full levelM; drowned wall pieces taper alpha by local depth so paler walls show through clear water.
			float levelM = lv * RM_UnderLiquid.Notch;
			float seen = RM_UnderLiquid.Seen(look.seeThrough, levelM);
			float wa = RM_UnderLiquid.WetAlpha;
			float share = RM_PitReliefMath.SheetBodyShare(seen, wa);
			Color body = RM_SubmergeDraw.BodyColour(look);
			if (levelM > 3f)
			{
				float dk = Mathf.Lerp(1f, 0.54f, Mathf.Clamp01((levelM - 3f) / 3f));
				body = new Color(body.r * dk, body.g * dk, body.b * dk, 1f);
			}
			Color32 sheet = new Color32((byte)(255f * body.r * share + 0.5f), (byte)(255f * body.g * share + 0.5f),
				(byte)(255f * body.b * share + 0.5f), Alpha(RM_PitReliefMath.SheetAlpha(seen, wa)));
			sheetMatDrawn = RM_FaceMaterial.SheetMat;
			for (int i = 0; i < sheetPieces.Count; i++)
			{
				Color32[] cols = i < floorCount || !relief
					? Uniform(sheetPieces[i].Length / 2, sheet)
					: WallSheetColors(sheetPieces[i], full, d, lv, look, body, wa);
				Fan(sheetMatDrawn, Verts(c, sheetPieces[i], y + 0.0005f), cols, false, c.z);
			}
			// RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND: only a water-based liquid darkens the ground above its line
			if (damp)
			{
				WetEdges(map, eng, c, d, lv, north, south, west, east, wx0, wx1, wz0, wz1, y);
			}
		}

		/// <summary>Covers the boxy right-angle outer triangle left when a submerged corner pillar's CornerPoly is cut
		/// axis-aligned at (cw, 1 - ch), restoring a crisp 45-degree mitre above the waterline (St 1 t34, t43).</summary>
		private static void AddCornerWaterBevels(RM_PitReliefMath.StepPlan full, float deWet, float wx0, float wx1, float wz0, float wz1,
			System.Collections.Generic.List<float[]> into)
		{
			for (int side = 0; side < 2; side++)
			{
				bool east = side == 1;
				float w = east ? full.CneW : full.CnwW;
				if (!(w > 0f)) continue;
				int zDiag = east ? full.Zne : full.Znw;
				float drop = deWet - zDiag;
				if (drop <= 1e-4f || drop >= full.D - zDiag - 1e-4f) continue;
				float cw = RM_PitLookMath.SideWidthForDrop(drop), ch = RM_PitLookMath.WallHeightForDrop(drop);
				float m = Mathf.Min(cw, ch);
				if (m <= 1e-4f) continue;
				float[] tri = east
					? new[] { 1f - cw, 1f - ch, 1f - cw, 1f - ch + m, 1f, 1f - ch }
					: new[] { 0f, 1f - ch, cw, 1f - ch + m, cw, 1f - ch };
				RM_PitReliefMath.AddUnderLine(tri, -1, 0f, wx0, wx1, wz0, wz1, into);
			}
		}

		/// <summary>Per-vertex clear-water sheet colours on drowned wall faces: shallower near the rim/waterline so drowned walls
		/// read visibly paler than the deeper floor under 1 m clear water (St 26, 28).</summary>
		private static Color32[] WallSheetColors(float[] poly, RM_PitReliefMath.StepPlan full, int d, float lv,
			RM_LiquidSurfaceLook look, Color body, float wa)
		{
			int nv = poly.Length / 2;
			Color32[] cols = new Color32[nv];
			float levelM = lv * RM_UnderLiquid.Notch;
			float deWet = d - lv;
			float cutN = full.T > 1e-4f ? RM_PitReliefMath.CutAt(RM_PitReliefMath.CutNorth, full.Zn, deWet) : 0f;
			float cutW = full.L > 1e-4f ? RM_PitReliefMath.CutAt(RM_PitReliefMath.CutWest, full.Zw, deWet) : 0f;
			float cutE = full.R > 1e-4f ? RM_PitReliefMath.CutAt(RM_PitReliefMath.CutEast, full.Ze, deWet) : 0f;
			for (int i = 0; i < nv; i++)
			{
				float x = poly[2 * i], z = poly[2 * i + 1];
				float vDepth = levelM;
				if (full.T > cutN + 1e-4f && z > 1f - full.T - 1e-4f)
				{
					float frac = Mathf.Clamp01((1f - z - cutN) / (full.T - cutN));
					vDepth = Mathf.Min(vDepth, Mathf.Lerp(0.08f, levelM, frac));
				}
				if (full.L > cutW + 1e-4f && x < full.L + 1e-4f)
				{
					float frac = Mathf.Clamp01((x - cutW) / (full.L - cutW));
					vDepth = Mathf.Min(vDepth, Mathf.Lerp(0.08f, levelM, frac));
				}
				if (full.R > cutE + 1e-4f && x > 1f - full.R - 1e-4f)
				{
					float frac = Mathf.Clamp01(((1f - x) - cutE) / (full.R - cutE));
					vDepth = Mathf.Min(vDepth, Mathf.Lerp(0.08f, levelM, frac));
				}
				float seen = RM_UnderLiquid.Seen(look.seeThrough, vDepth);
				float share = RM_PitReliefMath.SheetBodyShare(seen, wa);
				cols[i] = new Color32(
					(byte)(255f * body.r * share + 0.5f),
					(byte)(255f * body.g * share + 0.5f),
					(byte)(255f * body.b * share + 0.5f),
					Alpha(RM_PitReliefMath.SheetAlpha(seen, wa)));
			}
			return cols;
		}

		/// <summary>The dry pit's faces at level 0, each with its waterline at <paramref name="lv"/> (the dry part's reach from
		/// its edge), into facePolys / faceKinds / faceCuts: the faces the clear sheet lies over and the damp band runs along.</summary>
		private void DryFaces(int d, float lv, int north, int south, int west, int east, int nw, int ne, bool relief,
			out RM_PitReliefMath.StepPlan full, out float ww, out float ew, out float h, out float wnw, out float hnw, out float wne,
			out float hne)
		{
			// the dry pit's faces at level 0 with each face's waterline (the dry part's reach from its edge at the true level)
			facePolys.Clear();
			faceKinds.Clear();
			faceCuts.Clear();
			full = default;
			if (relief)
			{
				full = RM_PitReliefMath.PlanStep(d, north, south, west, east, nw, ne, 0f);
				faceTops.Clear();
				RM_PitReliefMath.ReliefFaces(full, facePolys, faceKinds, faceTops);
				for (int i = 0; i < facePolys.Count; i++)
				{
					faceCuts.Add(RM_PitReliefMath.CutAt(faceKinds[i], faceTops[i], d - lv));
				}
				ww = full.L; ew = full.R; h = full.T; wnw = full.CnwW; hnw = full.CnwH; wne = full.CneW; hne = full.CneH;
			}
			else
			{
				h = RM_UnderLiquid.NorthFace(RM_UnderLiquid.Exposed(d, north, 0f));
				ww = RM_UnderLiquid.SideFace(RM_UnderLiquid.Exposed(d, west, 0f));
				ew = RM_UnderLiquid.SideFace(RM_UnderLiquid.Exposed(d, east, 0f));
				RM_PitReliefMath.CornerPiece(d, north, west, nw, 0f, out wnw, out hnw);
				RM_PitReliefMath.CornerPiece(d, north, east, ne, 0f, out wne, out hne);
				RM_PitReliefMath.CornerPiece(d, north, west, nw, lv, out float wnwDry, out float _);
				RM_PitReliefMath.CornerPiece(d, north, east, ne, lv, out float wneDry, out float _);
				if (h > 0f)
				{
					float il = RM_WallFaceMath.MitreInset(ww, h), ir = RM_WallFaceMath.MitreInset(ew, h);
					AddFace(new[] { il, 1f - h, 0f, 1f, 1f, 1f, 1f - ir, 1f - h }, RM_PitReliefMath.CutNorth,
						RM_UnderLiquid.NorthFace(RM_UnderLiquid.Exposed(d, north, lv)));
				}
				float innerTop = h > 0f ? 1f - h : 1f;
				if (ww > 0f)
				{
					AddFace(new[] { 0f, 0f, 0f, 1f, ww, innerTop, ww, 0f }, RM_PitReliefMath.CutWest,
						RM_UnderLiquid.SideFace(RM_UnderLiquid.Exposed(d, west, lv)));
				}
				if (ew > 0f)
				{
					AddFace(new[] { 1f - ew, 0f, 1f - ew, innerTop, 1f, 1f, 1f, 0f }, RM_PitReliefMath.CutEast,
						RM_UnderLiquid.SideFace(RM_UnderLiquid.Exposed(d, east, lv)));
				}
				float[] xz = new float[8];
				if (wnw > 0f)
				{
					RM_PitReliefMath.CornerPoly(false, wnw, hnw, xz);
					AddFace((float[])xz.Clone(), RM_PitReliefMath.CutWest, wnwDry);
				}
				if (wne > 0f)
				{
					RM_PitReliefMath.CornerPoly(true, wne, hne, xz);
					AddFace((float[])xz.Clone(), RM_PitReliefMath.CutEast, wneDry);
				}
			}
		}

		/// <summary>RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND: an opaque liquid that dampens the ground (the slimes,
		/// blood) draws no sheet, so its damp band is laid here: the same band WetEdges lays round a clear liquid, on the dry wall
		/// just above its line, or on the bank round a brim-full pit.</summary>
		private void OpaqueWetEdges(Map map, RM_MapComponent_Excavation eng, IntVec3 c, int d, float lv, int north, int south, int west,
			int east, int nw, int ne, bool relief, float y)
		{
			Window(map, eng, c, out float wx0, out float wx1, out float wz0, out float wz1);
			DryFaces(d, lv, north, south, west, east, nw, ne, relief, out _, out _, out _, out _, out _, out _, out _, out _);
			WetEdges(map, eng, c, d, lv, north, south, west, east, wx0, wx1, wz0, wz1, y);
		}

		/// <summary>The outline's material while it is drawn over a sheet (the sheet's own, so it lands after it); null: its own.</summary>
		private Material outlineMat;
		private Material sheetMatDrawn;

		private void AddFace(float[] xz, int kind, float cut)
		{
			facePolys.Add(xz);
			faceKinds.Add(kind);
			faceCuts.Add(cut);
		}

		private static Vector3[] Verts(IntVec3 c, float[] xz, float y)
		{
			Vector3[] v = new Vector3[xz.Length / 2];
			for (int i = 0; i < v.Length; i++)
			{
				v[i] = new Vector3(c.x + xz[2 * i], y, c.z + xz[2 * i + 1]);
			}
			return v;
		}

		/// <summary>water_reaches_shut_sluice_face (0.2.0): when a shut sluice's own cell holds note == 0 because flow sealed
		/// at its panel, read the wet side's note across the panel so WaterSurface draws water right up to the panel.</summary>
		private static bool SluiceWetFaceNote(Map map, RM_MapComponent_Excavation eng, IntVec3 c, int selfNote,
			out int drawNote, out IntVec3 lookCell)
		{
			drawNote = selfNote;
			lookCell = c;
			if (!(c.GetEdifice(map) is Building_RM_FlowDoor door) || !RM_FlowDoorRules.SealsLiquid(door))
				return selfNote > 0;
			int rot = RM_FlowDoorRules.SealPanel(door);
			bool sideView = RM_SluiceFaceMath.IsSideView(rot);
			IntVec3 lo = c + (sideView ? IntVec3.West : IntVec3.South);
			IntVec3 hi = c + (sideView ? IntVec3.East : IntVec3.North);
			int loNote = lo.InBounds(map) ? RM_SubmergeDraw.NoteAt(eng, lo) : 0;
			int hiNote = hi.InBounds(map) ? RM_SubmergeDraw.NoteAt(eng, hi) : 0;
			bool draws = RM_SluiceFaceMath.SluiceWetReach(rot, selfNote, loNote, hiNote,
				out drawNote, out _, out _, out _, out _, out _);
			if (draws && selfNote == 0)
				lookCell = loNote >= hiNote && loNote > 0 ? lo : hi;
			return draws;
		}

		/// <summary>"x,z": read shut-sluice wet-face reach for live scenes (scene_wet_sluice_face).</summary>
		public static string ProofSluiceWetFace(string arg)
		{
			Map map = Find.CurrentMap;
			string[] p = (arg ?? "").Split(',');
			if (map == null || p.Length != 2 || !int.TryParse(p[0], out int x) || !int.TryParse(p[1], out int z))
				return "REFUSED: arg must be x,z on the current map";
			IntVec3 c = new IntVec3(x, 0, z);
			if (!c.InBounds(map)) return "REFUSED: cell out of bounds";
			RM_MapComponent_Excavation eng = map.GetComponent<RM_MapComponent_Excavation>();
			if (eng == null) return "REFUSED: no excavation engine";
			if (!(c.GetEdifice(map) is Building_RM_FlowDoor door) || !RM_FlowDoorRules.SealsLiquid(door))
				return "REFUSED: no shut sluice at " + x + "," + z;
			int rot = RM_FlowDoorRules.SealPanel(door);
			bool sideView = RM_SluiceFaceMath.IsSideView(rot);
			IntVec3 lo = c + (sideView ? IntVec3.West : IntVec3.South);
			IntVec3 hi = c + (sideView ? IntVec3.East : IntVec3.North);
			int selfN = RM_SubmergeDraw.NoteAt(eng, c);
			int loN = lo.InBounds(map) ? RM_SubmergeDraw.NoteAt(eng, lo) : 0;
			int hiN = hi.InBounds(map) ? RM_SubmergeDraw.NoteAt(eng, hi) : 0;
			bool draws = RM_SluiceFaceMath.SluiceWetReach(rot, selfN, loN, hiN,
				out int drawNote, out bool wetHalf, out float wx0, out float wx1, out float wz0, out float wz1);
			System.Globalization.CultureInfo inv = System.Globalization.CultureInfo.InvariantCulture;
			return "SLUICEFACE rot=" + rot + " self=" + selfN + " lo=" + loN + " hi=" + hiN
				+ " draws=" + (draws ? "True" : "False") + " drawNote=" + drawNote
				+ " wetHalf=" + (wetHalf ? "True" : "False")
				+ " window=" + wx0.ToString("0.0", inv) + "," + wx1.ToString("0.0", inv) + "," + wz0.ToString("0.0", inv) + "," + wz1.ToString("0.0", inv);
		}

		/// <summary>Live proof readout for scene_pit_depth_look (FlowWorks 0.2.0 pit_depth_reads_beside_pawn): for each dug square named in
		/// <paramref name="arg"/> ("x,z;x,z;...") the depth, the four neighbour levels and the liquid level the MAP holds there, and the wall
		/// height, side widths, edge line, floor shade and visible floor the wall layer draws from them (the same PlanStep call as
		/// Build, on the same NeighbourLevel reads); and for each spawned pawn the depth of its own square and
		/// the deepest square beside it. Readings only: the verdicts are the scene's, in Python.
		/// -> "PITLOOK cells=N pawns=M|PITCELL x=.. z=.. d=.. n=.. s=.. w=.. e=.. lv=.. wall=.. left=.. right=.. edge=.. shade=.. floor=..|PITPAWN x=.. z=.. own=.. beside=.."</summary>
		public static string ProofPitDepthLook(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null) return "REFUSED: no map";
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
			if (eng == null) return "REFUSED: no excavation engine";
			System.Globalization.CultureInfo inv = System.Globalization.CultureInfo.InvariantCulture;
			var lines = new System.Collections.Generic.List<string>();
			int cells = 0, pawns = 0;
			foreach (string part in (arg ?? "").Split(new[] { ';' }, System.StringSplitOptions.RemoveEmptyEntries))
			{
				string[] xz = part.Split(',');
				if (xz.Length != 2 || !int.TryParse(xz[0], out int x) || !int.TryParse(xz[1], out int z)) return "REFUSED: cell must be x,z: " + part;
				var c = new IntVec3(x, 0, z);
				if (!c.InBounds(map)) return "REFUSED: cell out of bounds: " + part;
				int d = eng.HollowDepthAt(c);
				int north = NeighbourLevel(map, eng, c + IntVec3.North, d);
				int south = NeighbourLevel(map, eng, c + IntVec3.South, d);
				int west = NeighbourLevel(map, eng, c + IntVec3.West, d);
				int east = NeighbourLevel(map, eng, c + IntVec3.East, d);
				float lv = RM_UnderLiquid.NoteLevel(RM_SubmergeDraw.NoteAt(eng, c));
				var sp = RM_PitReliefMath.PlanStep(d, north, south, west, east,
					NeighbourLevel(map, eng, c + IntVec3.North + IntVec3.West, d), NeighbourLevel(map, eng, c + IntVec3.North + IntVec3.East, d), lv);
				lines.Add("PITCELL x=" + x + " z=" + z + " d=" + d + " n=" + north + " s=" + south + " w=" + west + " e=" + east
					+ " lv=" + lv.ToString("0.###", inv) + " wall=" + sp.T.ToString("0.0000", inv) + " left=" + sp.L.ToString("0.0000", inv)
					+ " right=" + sp.R.ToString("0.0000", inv) + " edge=" + sp.Sl.ToString("0.0000", inv)
					+ " shade=" + RM_PitLookMath.FloorShadeForDepth(d).ToString("0.0000", inv)
					+ " floor=" + RM_PitLookMath.VisibleFloorFraction(d, north, west, east, lv).ToString("0.0000", inv));
				cells++;
			}
			foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
			{
				int own = eng.HollowDepthAt(p.Position), beside = 0;
				for (int i = 0; i < 8; i++)
				{
					IntVec3 n = p.Position + GenAdj.AdjacentCells[i];
					if (n.InBounds(map)) beside = System.Math.Max(beside, eng.HollowDepthAt(n));
				}
				lines.Add("PITPAWN x=" + p.Position.x + " z=" + p.Position.z + " own=" + own + " beside=" + beside);
				pawns++;
			}
			return "PITLOOK cells=" + cells + " pawns=" + pawns + (lines.Count > 0 ? "|" + string.Join("|", lines) : "");
		}

		/// <summary>The part of the square the sheet may cover: the whole square, or a shut sluice's wet half when the square across
		/// its other side is a dug square holding no liquid (RM_PitReliefMath.SluiceHalf).</summary>
		private static void Window(Map map, RM_MapComponent_Excavation eng, IntVec3 c, out float wx0, out float wx1, out float wz0, out float wz1)
		{
			wx0 = wz0 = 0f;
			wx1 = wz1 = 1f;
			if (!(c.GetEdifice(map) is Building_RM_FlowDoor door) || !RM_FlowDoorRules.SealsLiquid(door))
			{
				return;
			}
			// the turn the door is drawn with (SealPanel: DoorUtility.DoorRotationAt): this layer can rebuild before a new or
			// unseen sluice is drawn, while its stored Rotation still holds its spawn turn
			int rot = RM_FlowDoorRules.SealPanel(door);
			bool sideView = RM_SluiceFaceMath.IsSideView(rot);
			IntVec3 lo = c + (sideView ? IntVec3.West : IntVec3.South), hi = c + (sideView ? IntVec3.East : IntVec3.North);
			int selfN = RM_SubmergeDraw.NoteAt(eng, c);
			int loN = !DrainedDug(map, eng, lo) && lo.InBounds(map) ? System.Math.Max(1, RM_SubmergeDraw.NoteAt(eng, lo)) : 0;
			int hiN = !DrainedDug(map, eng, hi) && hi.InBounds(map) ? System.Math.Max(1, RM_SubmergeDraw.NoteAt(eng, hi)) : 0;
			if (selfN == 0)
			{
				loN = lo.InBounds(map) ? RM_SubmergeDraw.NoteAt(eng, lo) : 0;
				hiN = hi.InBounds(map) ? RM_SubmergeDraw.NoteAt(eng, hi) : 0;
			}
			RM_SluiceFaceMath.SluiceWetReach(rot, selfN, loN, hiN, out _, out _, out wx0, out wx1, out wz0, out wz1);
		}

		/// <summary>A dug square holding no liquid (a drained side; the bank or a natural liquid is not one).</summary>
		internal static bool DrainedDug(Map map, RM_MapComponent_Excavation eng, IntVec3 n)
		{
			return n.InBounds(map) && eng.IsExcavated(n) && !eng.IsSourceCell(n) && RM_SubmergeDraw.NoteAt(eng, n) == 0;
		}

		/// <summary>Does any square round <paramref name="c"/> (8-way) carry a liquid terrain, whose vanilla edge fade would lie over
		/// this dry dug square?</summary>
		private static bool BesideLiquidTerrain(Map map, IntVec3 c)
		{
			for (int i = 0; i < 8; i++)
			{
				IntVec3 n = c + GenAdj.AdjacentCells[i];
				if (!n.InBounds(map))
				{
					continue;
				}
				TerrainDef t = map.terrainGrid.TerrainAt(n);
				if (t != null && (t.IsWater || RM_FluidIdentity.FluidOfTerrain(t) != null))
				{
					return true;
				}
			}
			return false;
		}

		/// <summary>RIMMANDRAKE_DARKEN_PIT_FLOOR_BELOW_GROUND_SLATE_DRAWS_BRIGHTER: the material a dug square's floor prints, the ground
		/// recorded before its first cut (RM_MapComponent_Excavation.OriginalTerrainAt) as vanilla would draw it there (its polluted
		/// look on a polluted square), in the face queue; null when RM_PitReliefMath.FloorPrintsGround says the floor keeps its dug
		/// terrain (the ground-material look off, a floor laid on the square, no printable ground recorded).</summary>
		private static Material FloorGroundMat(Map map, RM_MapComponent_Excavation eng, IntVec3 c, bool materialLook)
		{
			TerrainDef top = map.terrainGrid.TerrainAt(c);
			TerrainDef g = eng.OriginalTerrainAt(c);
			bool printable = g != null && g.natural && !g.IsWater && RM_FluidIdentity.FluidOfTerrain(g) == null && g.DrawMatSingle != null;
			if (!RM_PitReliefMath.FloorPrintsGround(materialLook, top != null && top.layerable, printable))
			{
				return null;
			}
			bool polluted = c.IsPolluted(map) && g.graphicPolluted != null && g.graphicPolluted != BaseContent.BadGraphic;
			return RM_FaceMaterial.FaceMat(map.terrainGrid.GetMaterial(g, polluted, null) ?? g.DrawMatSingle);
		}

		/// <summary>A dry dug square's own floor printed whole over vanilla's edge fade of a liquid beside it (RM_PitReliefMath
		/// .ReprintsFloor): the drained side of a shut sluice drew the gate square's water fading over it.</summary>
		private void FloorReprint(Map map, IntVec3 c, float y)
		{
			TerrainDef t = map.terrainGrid.TerrainAt(c);
			if (t == null || t.IsWater)
			{
				return;
			}
			Material m = RM_FaceMaterial.FaceMat(t);
			if (m != null)
			{
				Quad(m, c.x, c.z, 1f, 1f, y, Opaque, Opaque, UvWorld);
			}
		}

		/// <summary>RIMMANDRAKE_RESEARCH_FLOWWORKS_WATER_LOOK_FIRM_ALREADY_PICKED (owner card 2026-11-20 evening: "Maybe dry and
		/// wet have different colors too"; a naive judge picked BLEND): a dark damp band on the dry wall just above the line, inside
		/// each dry face (the face's own polygon, clipped to the band), so two bands never lie over each other at a corner; round a
		/// brim-full pit it lies on the bank beyond the edge. Nothing when the setting is off. No pale waterline
		/// (RIMMANDRAKE_REMOVE_WHITE_FRAMES_AT_EVERY_WATER_EDGE_HE_SAW_THEM_EVERYWHERE).</summary>
		private void WetEdges(Map map, RM_MapComponent_Excavation eng, IntVec3 c, int d, float lv, int north, int south, int west, int east,
			float wx0, float wx1, float wz0, float wz1, float y)
		{
			float wetA = RM_UnderLiquid.WetBandDarken;
			if (!(RM_UnderLiquid.WetAlpha > 0f) || !(wetA > 0f))
			{
				return;
			}
			float band = RM_UnderLiquid.WetBandCells;
			Material bandMat = RM_FaceMaterial.WetBandMat;
			float yb = y + 0.0003f;
			Color32 none = new Color32(0, 0, 0, 0);
			for (int i = 0; i < facePolys.Count; i++)
			{
				float cut = faceCuts[i];
				int kind = faceKinds[i];
				if (!(cut > 0f))
				{
					continue;   // drowned whole: its band is on the bank (below)
				}
				// the strip of this face between its line and band above it (away from the water)
				float[] q = facePolys[i];
				band0.Clear();
				if (kind == RM_PitReliefMath.CutNorth)
				{
					RM_PitReliefMath.AddUnderLine(q, RM_PitReliefMath.CutWest, 0f, wx0, wx1, 1f - cut, Mathf.Min(1f, 1f - cut + band), band0);
				}
				else if (kind == RM_PitReliefMath.CutWest)
				{
					RM_PitReliefMath.AddUnderLine(q, RM_PitReliefMath.CutWest, 0f, Mathf.Max(wx0, cut - band), Mathf.Min(wx1, cut), wz0, wz1, band0);
				}
				else
				{
					RM_PitReliefMath.AddUnderLine(q, RM_PitReliefMath.CutWest, 0f, Mathf.Max(wx0, 1f - cut), Mathf.Min(wx1, 1f - cut + band), wz0, wz1, band0);
				}
				foreach (float[] s in band0)
				{
					Color32[] col = new Color32[s.Length / 2];
					for (int k = 0; k < col.Length; k++)
					{
						float x = s[2 * k], z = s[2 * k + 1];
						float dist = kind == RM_PitReliefMath.CutNorth ? z - (1f - cut) : kind == RM_PitReliefMath.CutWest ? cut - x : x - (1f - cut);
						col[k] = new Color32(0, 0, 0, Alpha(wetA * (1f - Mathf.Clamp01(dist / band))));
					}
					Fan(bandMat, Verts(c, s, yb), col, false, c.z);
				}
			}
			// a brim-full pit (or a step whose floor is the liquid's line): the band lies on the dry floor beyond each drowned edge,
			// never on a wall face of that square nor on a square under the liquid (RM_PitReliefMath.LaysBankBand / BankBand)
			if (wz1 >= 1f) BankBeyond(map, eng, c, d, lv, IntVec3.North, north, RM_PitReliefMath.SideS, wx0, wx1, 0f, 1f, wetA, band, bandMat, yb);
			if (wz0 <= 0f) BankBeyond(map, eng, c, d, lv, IntVec3.South, south, RM_PitReliefMath.SideN, wx0, wx1, 0f, 1f, wetA, band, bandMat, yb);
			if (wx0 <= 0f) BankBeyond(map, eng, c, d, lv, IntVec3.West, west, RM_PitReliefMath.SideE, 0f, 1f, wz0, wz1, wetA, band, bandMat, yb);
			if (wx1 >= 1f) BankBeyond(map, eng, c, d, lv, IntVec3.East, east, RM_PitReliefMath.SideW, 0f, 1f, wz0, wz1, wetA, band, bandMat, yb);
		}

		private readonly System.Collections.Generic.List<float[]> bankPieces = new System.Collections.Generic.List<float[]>(4);
		private readonly System.Collections.Generic.List<float[]> bankClipped = new System.Collections.Generic.List<float[]>(4);

		/// <summary>The damp band on the square beyond one drowned edge (<paramref name="dir"/> from <paramref name="c"/>; its edge
		/// <paramref name="side"/> in its own frame), within this square's wet window along the edge, darkest at the edge.</summary>
		private void BankBeyond(Map map, RM_MapComponent_Excavation eng, IntVec3 c, int d, float lv, IntVec3 dir, int nb, int side,
			float x0, float x1, float z0, float z1, float wetA, float band, Material bandMat, float yb)
		{
			IntVec3 q = c + dir;
			if (!q.InBounds(map) || !RM_PitReliefMath.LaysBankBand(d, nb, lv))
			{
				return;
			}
			int dq = eng.HollowDepthAt(q);
			// Do not darken a dug step's pale lip band with WetBandMat (St 1 dry 3 m strip east edge lip band).
			if (dq > 0)
			{
				return;
			}
			RM_PitReliefMath.StepPlan qp = RM_PitReliefMath.PlanStep(dq, NeighbourLevel(map, eng, q + IntVec3.North, dq),
				NeighbourLevel(map, eng, q + IntVec3.South, dq), NeighbourLevel(map, eng, q + IntVec3.West, dq),
				NeighbourLevel(map, eng, q + IntVec3.East, dq), NeighbourLevel(map, eng, q + IntVec3.North + IntVec3.West, dq),
				NeighbourLevel(map, eng, q + IntVec3.North + IntVec3.East, dq), 0f);
			RM_PitReliefMath.BankBand(side, qp, band, bankPieces);
			foreach (float[] p in bankPieces)
			{
				bankClipped.Clear();
				RM_PitReliefMath.AddUnderLine(p, -1, 0f, x0, x1, z0, z1, bankClipped);
				foreach (float[] s in bankClipped)
				{
					Color32[] col = new Color32[s.Length / 2];
					for (int k = 0; k < col.Length; k++)
					{
						float x = s[2 * k], z = s[2 * k + 1];
						float dist = side == RM_PitReliefMath.SideS ? z : side == RM_PitReliefMath.SideN ? 1f - z
							: side == RM_PitReliefMath.SideW ? x : 1f - x;
						col[k] = new Color32(0, 0, 0, Alpha(wetA * (1f - Mathf.Clamp01(dist / band))));
					}
					Fan(bandMat, Verts(q, s, yb), col, false, q.z);
				}
			}
		}

		private readonly System.Collections.Generic.List<float[]> band0 = new System.Collections.Generic.List<float[]>();

		private static readonly Color32 Opaque = new Color32(255, 255, 255, 255);

		private static byte Alpha(float a) => (byte)(255f * RM_UnderLiquid.Clamp01(a) + 0.5f);

		/// <summary>An (nx x nz)-cell vertex grid over (x0,z0,w,h) with a colour per vertex; nz defaults to nx.</summary>
		private void Grid(Material mat, float x0, float z0, float w, float h, int nx, Color32[,] col, float y, int nz = -1, float uvScale = 0f)
		{
			if (nz < 0) nz = nx;
			if (w <= 0f || h <= 0f)
			{
				return;
			}
			LayerSubMesh sm = GetSubMesh(mat);
			int b = sm.verts.Count;
			for (int i = 0; i <= nx; i++)
			{
				for (int j = 0; j <= nz; j++)
				{
					float vx = x0 + w * i / nx, vz = z0 + h * j / nz;
					sm.verts.Add(new Vector3(vx, y, vz));
					sm.uvs.Add(uvScale > 0f ? new Vector3(vx * uvScale, vz * uvScale, 0f) : Vector3.zero);
					sm.colors.Add(col[i, j]);
				}
			}
			for (int i = 0; i < nx; i++)
			{
				for (int j = 0; j < nz; j++)
				{
					int v00 = b + i * (nz + 1) + j, v01 = v00 + 1, v10 = v00 + nz + 1, v11 = v10 + 1;
					sm.tris.Add(v00); sm.tris.Add(v01); sm.tris.Add(v11);
					sm.tris.Add(v00); sm.tris.Add(v11); sm.tris.Add(v10);
				}
			}
		}

		/// <summary>A neighbour's floor level: hollow depth (dug, or a dry pond bed's); off-map or a natural liquid cell counts as level with
		/// this cell (no wall into a lake or the map edge).</summary>
		internal static int NeighbourLevel(Map map, RM_MapComponent_Excavation eng, IntVec3 n, int myDepth)
		{
			if (!n.InBounds(map) || eng.IsSourceCell(n))
			{
				return myDepth;
			}
			return eng.HollowDepthAt(n);
		}

		// ── mesh helpers ─────────────────────────────────────────────────────

		private static readonly Color32 White = new Color32(255, 255, 255, 255);

		private const int UvWorld = 0;
		private const int UvFace = 1;

		private void Quad(Material mat, float x0, float z0, float w, float h, float y, Color32 bottom, Color32 top, int uvMode)
		{
			if (mat == null || w <= 0f || h <= 0f)
			{
				return;
			}
			LayerSubMesh sm = GetSubMesh(mat);
			int n = sm.verts.Count;
			sm.verts.Add(new Vector3(x0, y, z0));
			sm.verts.Add(new Vector3(x0, y, z0 + h));
			sm.verts.Add(new Vector3(x0 + w, y, z0 + h));
			sm.verts.Add(new Vector3(x0 + w, y, z0));
			if (uvMode == UvWorld)
			{
				sm.uvs.Add(new Vector3(x0, z0, 0f));
				sm.uvs.Add(new Vector3(x0, z0 + h, 0f));
				sm.uvs.Add(new Vector3(x0 + w, z0 + h, 0f));
				sm.uvs.Add(new Vector3(x0 + w, z0, 0f));
			}
			else
			{
				// u along the face in cells; v = 0 at the foot, scaled so a full-cell face shows two pattern repeats
				float v = h * 2f;
				sm.uvs.Add(new Vector3(x0, 0f, 0f));
				sm.uvs.Add(new Vector3(x0, v, 0f));
				sm.uvs.Add(new Vector3(x0 + w, v, 0f));
				sm.uvs.Add(new Vector3(x0 + w, 0f, 0f));
			}
			sm.colors.Add(bottom);
			sm.colors.Add(top);
			sm.colors.Add(top);
			sm.colors.Add(bottom);
			Tris(sm, n);
		}

		/// <summary>An arbitrary convex quad q[0..3] = bottom-left, top-left, top-right, bottom-right; bottom/top colours;
		/// faceUv: u along x, v from the foot (scaled by height), else world uv.</summary>
		private void Poly(Material mat, Vector3[] q, Color32 bottom, Color32 top, bool faceUv, float h)
		{
			if (mat == null)
			{
				return;
			}
			LayerSubMesh sm = GetSubMesh(mat);
			int n = sm.verts.Count;
			float zb = Mathf.Min(q[0].z, q[3].z);
			for (int i = 0; i < 4; i++)
			{
				sm.verts.Add(q[i]);
				sm.uvs.Add(faceUv ? new Vector3(q[i].x, (q[i].z - zb) * 2f, 0f) : new Vector3(q[i].x, q[i].z, 0f));
				sm.colors.Add(i == 0 || i == 3 ? bottom : top);
			}
			Tris(sm, n);
		}

		/// <summary>Vertical gradient (bottom→top) in the plain vertex-colour material — the fallback look.</summary>
		private void QuadV(float x0, float z0, float w, float h, float y, Color32 bottom, Color32 top)
		{
			QuadVMat(MaterialPool.MatFrom(new MaterialRequest(BaseContent.WhiteTex, ShaderDatabase.VertexColor)), x0, z0, w, h, y, bottom, top);
		}

		private void QuadVMat(Material mat, float x0, float z0, float w, float h, float y, Color32 bottom, Color32 top)
		{
			Quad(mat, x0, z0, w, h, y, bottom, top, UvFace);
		}

		/// <summary>Horizontal gradient (left→right).</summary>
		private void QuadHMat(Material mat, float x0, float z0, float w, float h, float y, Color32 left, Color32 right)
		{
			if (w <= 0f || h <= 0f)
			{
				return;
			}
			LayerSubMesh sm = GetSubMesh(mat);
			int n = sm.verts.Count;
			sm.verts.Add(new Vector3(x0, y, z0));
			sm.verts.Add(new Vector3(x0, y, z0 + h));
			sm.verts.Add(new Vector3(x0 + w, y, z0 + h));
			sm.verts.Add(new Vector3(x0 + w, y, z0));
			for (int i = 0; i < 4; i++)
			{
				sm.uvs.Add(Vector3.zero);
			}
			sm.colors.Add(left);
			sm.colors.Add(left);
			sm.colors.Add(right);
			sm.colors.Add(right);
			Tris(sm, n);
		}

		/// <summary>Horizontal gradient (left→right) with world uvs (a rough-fade material breaks its edge up by them).</summary>
		private void QuadHWorld(Material mat, float x0, float z0, float w, float h, float y, Color32 left, Color32 right)
		{
			if (mat == null || w <= 0f || h <= 0f)
			{
				return;
			}
			LayerSubMesh sm = GetSubMesh(mat);
			int n = sm.verts.Count;
			sm.verts.Add(new Vector3(x0, y, z0));
			sm.verts.Add(new Vector3(x0, y, z0 + h));
			sm.verts.Add(new Vector3(x0 + w, y, z0 + h));
			sm.verts.Add(new Vector3(x0 + w, y, z0));
			sm.uvs.Add(new Vector3(x0, z0, 0f));
			sm.uvs.Add(new Vector3(x0, z0 + h, 0f));
			sm.uvs.Add(new Vector3(x0 + w, z0 + h, 0f));
			sm.uvs.Add(new Vector3(x0 + w, z0, 0f));
			sm.colors.Add(left);
			sm.colors.Add(left);
			sm.colors.Add(right);
			sm.colors.Add(right);
			Tris(sm, n);
		}

		private static void Tris(LayerSubMesh sm, int n)
		{
			sm.tris.Add(n);
			sm.tris.Add(n + 1);
			sm.tris.Add(n + 2);
			sm.tris.Add(n);
			sm.tris.Add(n + 2);
			sm.tris.Add(n + 3);
		}

		/// <summary>The setting was flipped: redraw every map.</summary>
		public static void RedrawAll()
		{
			if (Current.ProgramState != ProgramState.Playing || Find.Maps == null)
			{
				return;
			}
			foreach (Map m in Find.Maps)
			{
				m.mapDrawer?.RegenerateEverythingNow();
			}
		}
	}
}
