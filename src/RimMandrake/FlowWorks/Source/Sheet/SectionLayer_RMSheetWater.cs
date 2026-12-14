using RimWorld;
using UnityEngine;
using Verse;
using static RimMandrake.FlowWorks.RM_SheetMath;

namespace RimMandrake.FlowWorks.Sheet
{
	/// <summary>CANAL_OVERFLOW_BUILD_EVERY_PUDDLE_AUDITED, Stage 1: the overlay picture of spilled water (design §6 item 2:
	/// overlay-first; no temp terrain is written, so no vanilla side effect fires from a picture). Uses feathered 2x2 vertex-alpha
	/// sub-quads over ShaderDatabase.VertexColor so damp bands and poured puddles blend organically into surrounding dry ground
	/// rather than showing hard-edged square boxes, and sits strictly above RM_ExcavationWalls.Collar (TerrainScatter + 0.001f).
	/// Redrawn only on a tier change (the kernel's hysteresis bounds mesh churn) or a spill.</summary>
	[StaticConstructorOnStartup]
	public class SectionLayer_RMSheetWater : SectionLayer
	{
		private static Material vertexMat;

		public SectionLayer_RMSheetWater(Section section) : base(section)
		{
			relevantChangeTypes = MapMeshFlagDefOf.Terrain;
		}

		public override bool Visible => DebugViewSettings.drawTerrain;

		private static Material VertexMat()
		{
			if (vertexMat == null)
			{
				vertexMat = new Material(MaterialPool.MatFrom(new MaterialRequest(BaseContent.WhiteTex, ShaderDatabase.VertexColor)))
				{
					renderQueue = RM_FaceMaterial.SheetQueue,
				};
			}
			return vertexMat;
		}

		private static readonly Color DampColor = new Color(0.14f, 0.11f, 0.08f, 0.36f);
		private static Color Damp() => DampColor;
		private static readonly Color FilmColor = new Color(0.32f, 0.42f, 0.50f, 0.28f);
		private static readonly Color SheetColor = new Color(0.24f, 0.38f, 0.52f, 0.48f);
		private static readonly Color PoolColor = new Color(0.17f, 0.31f, 0.47f, 0.64f);
		private static readonly Color IceColor = new Color(0.82f, 0.90f, 0.96f, 0.55f);

		private static readonly System.Collections.Generic.Dictionary<(FluidDef, Tier), Color> byFluid =
			new System.Collections.Generic.Dictionary<(FluidDef, Tier), Color>();

		private static Color WaterColor(Tier t)
		{
			switch (t)
			{
				case Tier.Film: return FilmColor;
				case Tier.Sheet: return SheetColor;
				case Tier.Pool: return PoolColor;
				case Tier.Ice: return IceColor;
				default: return Color.clear;
			}
		}

		/// <summary>All liquids (owner 2026-10-22): a spill of another liquid takes that liquid's own colour, deeper tiers
		/// more opaque; water keeps the water colours. pour_spreads_inspect_tells (live look 2026-12-11): the colour is the
		/// LiquidDef's own (tar near black), and its cover follows the liquid's clarity (RM_SheetTintMath); the fill
		/// terrain's colour is only the fallback for a fluid no LiquidDef names (it is a texture tint: tar's read pale grey).</summary>
		private static Color ColorFor(FluidDef f, Tier t)
		{
			TerrainDef look = f == null || f == RimMandrakeFlowWorks_DefOf.RM_Fluid_Water ? null : (f.fillTerrainBrim ?? f.floodTerrain);
			if (look == null || t == Tier.None)
			{
				return WaterColor(t);
			}
			if (!byFluid.TryGetValue((f, t), out Color col))
			{
				LiquidTypes.LiquidDef liquid = LiquidOf(f);
				Color own = liquid != null ? liquid.color : look.color;
				float clarity = RM_LiquidLooks.LookOfFluid(f)?.seeThrough ?? 0f;
				RM_SheetTintMath.Tint(own.r, own.g, own.b, clarity, (int)t, out float r, out float g, out float b, out float a);
				col = new Color(r, g, b, a);
				byFluid[(f, t)] = col;
			}
			return col;
		}

		/// <summary>The liquid whose canal fluid this is (the first row naming it; a boiling or icy variant shares it).</summary>
		private static LiquidTypes.LiquidDef LiquidOf(FluidDef f)
		{
			foreach (LiquidTypes.LiquidDef l in DefDatabase<LiquidTypes.LiquidDef>.AllDefsListForReading)
			{
				if (l.canalFluid == f)
				{
					return l;
				}
			}
			return null;
		}

		private static bool IsOpenLiquidAt(Map map, RM_MapComponent_Excavation eng, IntVec3 c)
		{
			if (!c.InBounds(map)) return false;
			if (eng != null && eng.HollowDepthAt(c) > 0 && RM_SubmergeDraw.NoteAt(eng, c) > 0) return true;
			TerrainDef t = c.GetTerrain(map);
			return t != null && t.IsWater;
		}

		private static float CellWeight(Map map, RM_MapComponent_Sheet s, RM_MapComponent_Excavation eng, IntVec3 c, bool isDamp)
		{
			if (!c.InBounds(map)) return 0f;
			if (isDamp && IsOpenLiquidAt(map, eng, c)) return 1f;
			Tier t = s.TierAt(c);
			if (t == Tier.None) return 0f;
			if (!isDamp) return 1f;
			// Damp ground tapers softly outward: 1.0 directly adjacent to liquid, 0.65 one ring farther out.
			for (int k = 0; k < 4; k++)
			{
				if (IsOpenLiquidAt(map, eng, c + GenAdj.CardinalDirections[k])) return 1f;
			}
			return 0.65f;
		}

		private static Color32 ScaleAlpha(Color c, float factor)
		{
			byte a = (byte)Mathf.Clamp(Mathf.RoundToInt(c.a * factor * 255f), 0, 255);
			return new Color32(
				(byte)Mathf.Clamp(Mathf.RoundToInt(c.r * 255f), 0, 255),
				(byte)Mathf.Clamp(Mathf.RoundToInt(c.g * 255f), 0, 255),
				(byte)Mathf.Clamp(Mathf.RoundToInt(c.b * 255f), 0, 255),
				a);
		}

		/// <summary>Emit a 2x2 vertex-feathered sub-quad grid for cell <paramref name="c"/>: edges bordering dry cells taper
		/// smoothly to zero alpha while shared edges with wet/liquid neighbours remain continuous.</summary>
		private static void AddFeatheredCell(LayerSubMesh sm, IntVec3 c, float y, Color col,
			float wC, float wN, float wS, float wW, float wE, float wNW, float wNE, float wSW, float wSE)
		{
			float eN = wN > 0f ? 0.5f * (wC + wN) : 0f;
			float eS = wS > 0f ? 0.5f * (wC + wS) : 0f;
			float eW = wW > 0f ? 0.5f * (wC + wW) : 0f;
			float eE = wE > 0f ? 0.5f * (wC + wE) : 0f;
			float cNW = (wN > 0f && wW > 0f && wNW > 0f) ? 0.25f * (wC + wN + wW + wNW) : 0f;
			float cNE = (wN > 0f && wE > 0f && wNE > 0f) ? 0.25f * (wC + wN + wE + wNE) : 0f;
			float cSW = (wS > 0f && wW > 0f && wSW > 0f) ? 0.25f * (wC + wS + wW + wSW) : 0f;
			float cSE = (wS > 0f && wE > 0f && wSE > 0f) ? 0.25f * (wC + wS + wE + wSE) : 0f;

			float x0 = c.x, xm = c.x + 0.5f, x1 = c.x + 1f;
			float z0 = c.z, zm = c.z + 0.5f, z1 = c.z + 1f;
			int n = sm.verts.Count;
			// 0:SW, 1:S, 2:SE, 3:W, 4:C, 5:E, 6:NW, 7:N, 8:NE
			sm.verts.Add(new Vector3(x0, y, z0)); sm.uvs.Add(new Vector3(0f, 0f, 0f)); sm.colors.Add(ScaleAlpha(col, cSW));
			sm.verts.Add(new Vector3(xm, y, z0)); sm.uvs.Add(new Vector3(0.5f, 0f, 0f)); sm.colors.Add(ScaleAlpha(col, eS));
			sm.verts.Add(new Vector3(x1, y, z0)); sm.uvs.Add(new Vector3(1f, 0f, 0f)); sm.colors.Add(ScaleAlpha(col, cSE));
			sm.verts.Add(new Vector3(x0, y, zm)); sm.uvs.Add(new Vector3(0f, 0.5f, 0f)); sm.colors.Add(ScaleAlpha(col, eW));
			sm.verts.Add(new Vector3(xm, y, zm)); sm.uvs.Add(new Vector3(0.5f, 0.5f, 0f)); sm.colors.Add(ScaleAlpha(col, wC));
			sm.verts.Add(new Vector3(x1, y, zm)); sm.uvs.Add(new Vector3(1f, 0.5f, 0f)); sm.colors.Add(ScaleAlpha(col, eE));
			sm.verts.Add(new Vector3(x0, y, z1)); sm.uvs.Add(new Vector3(0f, 1f, 0f)); sm.colors.Add(ScaleAlpha(col, cNW));
			sm.verts.Add(new Vector3(xm, y, z1)); sm.uvs.Add(new Vector3(0.5f, 1f, 0f)); sm.colors.Add(ScaleAlpha(col, eN));
			sm.verts.Add(new Vector3(x1, y, z1)); sm.uvs.Add(new Vector3(1f, 1f, 0f)); sm.colors.Add(ScaleAlpha(col, cNE));

			void Quad(int a, int b, int d, int e)
			{
				sm.tris.Add(n + a); sm.tris.Add(n + b); sm.tris.Add(n + d);
				sm.tris.Add(n + a); sm.tris.Add(n + d); sm.tris.Add(n + e);
			}
			Quad(0, 3, 4, 1);
			Quad(1, 4, 5, 2);
			Quad(3, 6, 7, 4);
			Quad(4, 7, 8, 5);
		}

		/// <summary>Emit a whole-square quad for stepped damp ground (walk_stage: "drawn whole square by whole square,
		/// so its edge is stepped").</summary>
		private static void AddSteppedCell(LayerSubMesh sm, IntVec3 c, float y, Color col, float weight)
		{
			Color32 k = ScaleAlpha(col, weight);
			int n = sm.verts.Count;
			sm.verts.Add(new Vector3(c.x, y, c.z)); sm.uvs.Add(new Vector3(0f, 0f, 0f)); sm.colors.Add(k);
			sm.verts.Add(new Vector3(c.x, y, c.z + 1f)); sm.uvs.Add(new Vector3(0f, 1f, 0f)); sm.colors.Add(k);
			sm.verts.Add(new Vector3(c.x + 1f, y, c.z + 1f)); sm.uvs.Add(new Vector3(1f, 1f, 0f)); sm.colors.Add(k);
			sm.verts.Add(new Vector3(c.x + 1f, y, c.z)); sm.uvs.Add(new Vector3(1f, 0f, 0f)); sm.colors.Add(k);
			sm.tris.Add(n); sm.tris.Add(n + 1); sm.tris.Add(n + 2);
			sm.tris.Add(n); sm.tris.Add(n + 2); sm.tris.Add(n + 3);
		}

		public override void Regenerate()
		{
			ClearSubMeshes(MeshParts.All);
			RM_MapComponent_Sheet s = RM_MapComponent_Sheet.Of(Map);
			if (s == null || s.WetCells == 0)
			{
				FinalizeMesh(MeshParts.All);
				return;
			}
			RM_MapComponent_Excavation eng = Map.GetComponent<RM_MapComponent_Excavation>();
			// Strictly above RM_ExcavationWalls.Collar (TerrainScatter + 0.001f) and below pit faces (TerrainScatter + 0.003f).
			float y = AltitudeLayer.TerrainScatter.AltitudeFor() + 0.0025f;
			LayerSubMesh sm = GetSubMesh(VertexMat());
			foreach (IntVec3 c in section.CellRect)
			{
				Tier tier = s.TierAt(c);
				if (tier == Tier.None) continue;
				// canal_film_crops_drink: water held in soaking ground (a canal's film) reads as damp earth, not a sheet;
				// RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND: so does any water-based liquid (a slime), never a fuel or oil;
				// active pours (Cause.Spill) keep their liquid's own tint so spreading water arms stay blue rather than grey.
				RM_FilmMath.Paint paint = RM_FilmMath.PaintOf(tier, s.DlAt(c), s.RetentionDl, s.SoaksAt(c));
				bool isSpill = s.CauseAt(c) == RM_FilmMath.Cause.Spill;
				bool isDamp = tier != Tier.Ice && !isSpill && paint == RM_FilmMath.Paint.Damp && RM_GroundSoak.Dampens(s.FluidAt(c));
				Color col = tier == Tier.Ice ? WaterColor(tier)
					: !isSpill && paint == RM_FilmMath.Paint.Damp && RM_GroundSoak.Dampens(s.FluidAt(c)) ? Damp()
					: ColorFor(s.FluidAt(c), tier);
				if (col.a <= 0f) continue;

				float wC = CellWeight(Map, s, eng, c, isDamp);
				if (isDamp)
				{
					AddSteppedCell(sm, c, y, col, wC);
					continue;
				}
				float wN = CellWeight(Map, s, eng, c + IntVec3.North, isDamp);
				float wS = CellWeight(Map, s, eng, c + IntVec3.South, isDamp);
				float wW = CellWeight(Map, s, eng, c + IntVec3.West, isDamp);
				float wE = CellWeight(Map, s, eng, c + IntVec3.East, isDamp);
				float wNW = CellWeight(Map, s, eng, c + IntVec3.NorthWest, isDamp);
				float wNE = CellWeight(Map, s, eng, c + IntVec3.NorthEast, isDamp);
				float wSW = CellWeight(Map, s, eng, c + IntVec3.SouthWest, isDamp);
				float wSE = CellWeight(Map, s, eng, c + IntVec3.SouthEast, isDamp);
				AddFeatheredCell(sm, c, y, col, wC, wN, wS, wW, wE, wNW, wNE, wSW, wSE);
			}
			FinalizeMesh(MeshParts.All);
		}
	}
}
