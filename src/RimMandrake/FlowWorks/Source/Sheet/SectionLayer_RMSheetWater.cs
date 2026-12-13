using RimWorld;
using UnityEngine;
using Verse;
using static RimMandrake.FlowWorks.RM_SheetMath;

namespace RimMandrake.FlowWorks.Sheet
{
	/// <summary>CANAL_OVERFLOW_BUILD_EVERY_PUDDLE_AUDITED, Stage 1: the overlay picture of spilled water (design §6 item 2:
	/// overlay-first; no temp terrain is written, so no vanilla side effect fires from a picture). One translucent quad per
	/// wet square, its strength by tier (film, sheet, pool) and a pale ice tint for a frozen sheet (D10). PROVISIONAL look:
	/// plain tints, no art yet (a cosmetic pass needs the owner's permission and comes after Stage 4).
	/// Redrawn only on a tier change (the kernel's hysteresis bounds mesh churn) or a spill.</summary>
	[StaticConstructorOnStartup]
	public class SectionLayer_RMSheetWater : SectionLayer
	{
		private static Material film, sheet, pool, ice;

		public SectionLayer_RMSheetWater(Section section) : base(section)
		{
			relevantChangeTypes = MapMeshFlagDefOf.Terrain;
		}

		public override bool Visible => DebugViewSettings.drawTerrain;

		private static Material damp;

		/// <summary>Damp ground: darkened earth, faint (our own look, PROVISIONAL like the tints above).</summary>
		private static Material Damp()
		{
			if (damp == null)
			{
				damp = MaterialPool.MatFrom(BaseContent.WhiteTex, ShaderDatabase.Transparent, new Color(0.20f, 0.16f, 0.12f, 0.25f));
			}
			return damp;
		}

		private static Material Mat(Tier t)
		{
			if (film == null)
			{
				film = MaterialPool.MatFrom(BaseContent.WhiteTex, ShaderDatabase.Transparent, new Color(0.32f, 0.42f, 0.50f, 0.22f));
				sheet = MaterialPool.MatFrom(BaseContent.WhiteTex, ShaderDatabase.Transparent, new Color(0.24f, 0.38f, 0.52f, 0.45f));
				pool = MaterialPool.MatFrom(BaseContent.WhiteTex, ShaderDatabase.Transparent, new Color(0.17f, 0.31f, 0.47f, 0.62f));
				ice = MaterialPool.MatFrom(BaseContent.WhiteTex, ShaderDatabase.Transparent, new Color(0.82f, 0.90f, 0.96f, 0.55f));
			}
			switch (t)
			{
				case Tier.Film: return film;
				case Tier.Sheet: return sheet;
				case Tier.Pool: return pool;
				case Tier.Ice: return ice;
				default: return null;
			}
		}

		private static readonly System.Collections.Generic.Dictionary<(FluidDef, Tier), Material> byFluid =
			new System.Collections.Generic.Dictionary<(FluidDef, Tier), Material>();

		/// <summary>All liquids (owner 2026-10-22): a spill of another liquid takes that liquid's own colour, deeper tiers
		/// more opaque; water keeps the water materials. pour_spreads_inspect_tells (live look 2026-12-11): the colour is the
		/// LiquidDef's own (tar near black), and its cover follows the liquid's clarity (RM_SheetTintMath); the fill
		/// terrain's colour is only the fallback for a fluid no LiquidDef names (it is a texture tint: tar's read pale grey).</summary>
		private static Material MatFor(FluidDef f, Tier t)
		{
			TerrainDef look = f == null || f == RimMandrakeFlowWorks_DefOf.RM_Fluid_Water ? null : (f.fillTerrainBrim ?? f.floodTerrain);
			if (look == null || t == Tier.None)
			{
				return Mat(t);
			}
			if (!byFluid.TryGetValue((f, t), out Material m))
			{
				LiquidTypes.LiquidDef liquid = LiquidOf(f);
				Color own = liquid != null ? liquid.color : look.color;
				float clarity = RM_LiquidLooks.LookOfFluid(f)?.seeThrough ?? 0f;
				RM_SheetTintMath.Tint(own.r, own.g, own.b, clarity, (int)t, out float r, out float g, out float b, out float a);
				m = MaterialPool.MatFrom(BaseContent.WhiteTex, ShaderDatabase.Transparent, new Color(r, g, b, a));
				byFluid[(f, t)] = m;
			}
			return m;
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

		public override void Regenerate()
		{
			ClearSubMeshes(MeshParts.All);
			RM_MapComponent_Sheet s = RM_MapComponent_Sheet.Of(Map);
			if (s == null || s.WetCells == 0)
			{
				FinalizeMesh(MeshParts.All);
				return;
			}
			float y = AltitudeLayer.TerrainScatter.AltitudeFor() + 0.002f;
			foreach (IntVec3 c in section.CellRect)
			{
				Tier tier = s.TierAt(c);
				// canal_film_crops_drink: water held in soaking ground (a canal's film) reads as damp earth, not a sheet;
				// RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND: so does any water-based liquid (a slime), never a fuel or oil
				RM_FilmMath.Paint paint = RM_FilmMath.PaintOf(tier, s.DlAt(c), s.RetentionDl, s.SoaksAt(c));
				Material m = tier == Tier.Ice ? Mat(tier)
					: paint == RM_FilmMath.Paint.Damp && RM_GroundSoak.Dampens(s.FluidAt(c)) ? Damp()
					: MatFor(s.FluidAt(c), tier);
				if (m == null)
				{
					continue;
				}
				LayerSubMesh sm = GetSubMesh(m);
				int n = sm.verts.Count;
				sm.verts.Add(new Vector3(c.x, y, c.z));
				sm.verts.Add(new Vector3(c.x, y, c.z + 1));
				sm.verts.Add(new Vector3(c.x + 1, y, c.z + 1));
				sm.verts.Add(new Vector3(c.x + 1, y, c.z));
				sm.uvs.Add(new Vector3(0f, 0f, 0f));
				sm.uvs.Add(new Vector3(0f, 1f, 0f));
				sm.uvs.Add(new Vector3(1f, 1f, 0f));
				sm.uvs.Add(new Vector3(1f, 0f, 0f));
				for (int k = 0; k < 4; k++)
				{
					sm.colors.Add(new Color32(255, 255, 255, 255));
				}
				sm.tris.Add(n);
				sm.tris.Add(n + 1);
				sm.tris.Add(n + 2);
				sm.tris.Add(n);
				sm.tris.Add(n + 2);
				sm.tris.Add(n + 3);
			}
			FinalizeMesh(MeshParts.All);
		}
	}
}
