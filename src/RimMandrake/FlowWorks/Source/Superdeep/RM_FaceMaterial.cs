using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// FLOWWORKS_VISUAL_PRINCIPLES_1, principle 2 (owner, 2026-10-05): <i>"the walls should look like either dirt or
	/// stone, depending on the terrain beside them."</i>
	///
	/// DATA-DRIVEN, no per-biome table: a terrain is STONE when any natural-rock ThingDef names it (its
	/// <c>building.naturalTerrain</c>, that terrain's <c>smoothedTerrain</c>, or its <c>leaveTerrain</c>) — so every
	/// modded rock type that follows vanilla's shape is recognised automatically. A natural rock building standing
	/// beside the cut is stone too, drawn in that rock's own rough-floor terrain. Everything else (soil, sand, gravel,
	/// mud, ice …) is DIRT. The face is drawn with the ground's OWN terrain material, so it is that ground's exact
	/// texture and colour; this class only decides which terrain and which detail (strata vs block joints) to add.
	///
	/// Also owns the procedural strata/joint textures (generated, not art: nothing to install, nothing to queue)
	/// and the render-queue clones of terrain materials the faces and the near-lip occluder draw with.
	/// </summary>
	[StaticConstructorOnStartup]
	public static class RM_FaceMaterial
	{
		private static HashSet<TerrainDef> stoneTerrains;
		private static readonly Dictionary<Material, Material> faceClones = new Dictionary<Material, Material>();
		private static readonly Dictionary<Material, Material> occluderClones = new Dictionary<Material, Material>();

		/// <summary>Faces draw after every terrain (terrain queues are 2000 + renderPrecedence) and before
		/// cutout things (2450).</summary>
		public const int FaceQueue = 2440;
		public const int ShadeQueue = 2441;
		public const int DetailQueue = 2442;
		/// <summary>The black outline draws after the lit face and its strata/joints: at ShadeQueue the north face's cream light
		/// (alpha ~0.33) was blended OVER the black rim line and turned it grey (SLUICE_OUTLINE_FIX_GREY_NORTH_LIP).</summary>
		public const int OutlineQueue = 2443;
		/// <summary>Scorch layers go over everything the pit draws (faces, light, joints): ash, then soot, then tint.</summary>
		public const int AshQueue = 2444;
		public const int SootQueue = 2445;
		public const int TintQueue = 2446;

		/// <summary>Under a clear liquid (RIMMANDRAKE_TINT_PIT_WATER_READS_AS_WATER_NOT_MUD): a thing's floor shadow, then the
		/// liquid's one even sheet over the floor, the walls and that shadow; both before cutout things (2450), so what stands
		/// in the pit draws over the sheet by its own cut (RM_SubmergeDraw). A shadow after the sheet was an untinted dark
		/// square under every drowned thing.</summary>
		public const int UnderSheetQueue = 2448;
		public const int SheetQueue = 2449;

		private static Material sheetMat;

		/// <summary>The liquid's sheet: plain vertex colour (the body colour, alpha = 1 - Seen at the point's depth).</summary>
		public static Material SheetMat => sheetMat ?? (sheetMat = new Material(MaterialPool.MatFrom(new MaterialRequest(BaseContent.WhiteTex,
			ShaderDatabase.VertexColor))) { renderQueue = SheetQueue });

		/// <summary>The occluder must draw AFTER pawns so it can cover the part of one hanging below the lip.</summary>
		public const int OccluderQueue = 3050;

		private static Texture2D strataTex, jointTex;
		private static Material strataMat, jointMat, shadeMat;

		public static bool IsStone(TerrainDef t)
		{
			if (t == null)
			{
				return false;
			}
			if (stoneTerrains == null)
			{
				stoneTerrains = new HashSet<TerrainDef>();
				foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
				{
					BuildingProperties b = d.building;
					if (b == null || !b.isNaturalRock)
					{
						continue;
					}
					if (b.naturalTerrain != null)
					{
						stoneTerrains.Add(b.naturalTerrain);
						if (b.naturalTerrain.smoothedTerrain != null)
						{
							stoneTerrains.Add(b.naturalTerrain.smoothedTerrain);
						}
					}
					if (b.leaveTerrain != null)
					{
						stoneTerrains.Add(b.leaveTerrain);
					}
				}
			}
			return stoneTerrains.Contains(t);
		}

		/// <summary>The ground a face beside cell <paramref name="self"/> is cut through, read from neighbour
		/// <paramref name="n"/>: a natural rock wall there (stone), the neighbour's own ground, or — when the
		/// neighbour is itself dug, built over, liquid or off the map — what the cell itself was dug through.</summary>
		public static TerrainDef GroundBeside(Map map, RM_MapComponent_Excavation eng, IntVec3 self, IntVec3 n, out bool stone)
		{
			TerrainDef t = null;
			if (n.InBounds(map))
			{
				Building ed = n.GetEdifice(map);
				if (ed != null && ed.def.building != null && ed.def.building.isNaturalRock && ed.def.building.naturalTerrain != null)
				{
					stone = true;
					return ed.def.building.naturalTerrain;
				}
				t = eng.ExcavatedDepthAt(n) > 0 ? eng.OriginalTerrainAt(n) : map.terrainGrid.BaseTerrainAt(n);
				if (t != null && (!t.natural || t.IsWater))
				{
					t = map.terrainGrid.UnderTerrainAt(n);
				}
			}
			if (t == null || !t.natural || t.IsWater)
			{
				t = eng.OriginalTerrainAt(self);
			}
			if (t == null || t.IsWater || t.DrawMatSingle == null)
			{
				t = TerrainDefOf.Soil;
			}
			stone = IsStone(t);
			return t;
		}

		/// <summary>The terrain's own material, cloned into the face queue so it draws over the cut's floor.</summary>
		public static Material FaceMat(TerrainDef t) => Clone(t, faceClones, FaceQueue);

		/// <summary>A terrain material (a variant such as its polluted look), cloned into the face queue.</summary>
		public static Material FaceMat(Material terrainMat) => CloneMat(terrainMat, faceClones, FaceQueue);

		/// <summary>The terrain's own material, cloned into the occluder queue (after pawns).</summary>
		public static Material OccluderMat(TerrainDef t) => Clone(t, occluderClones, OccluderQueue);

		/// <summary>PLANK_COVER_REDRAW_READS_AS_EMPTY_PIT: a lid's own art (its graphic's material), cloned into the occluder
		/// queue, for a lid square drawn over a pit occupant beside a lid that shows its planks.</summary>
		public static Material OccluderMat(Material art) => CloneMat(art, occluderClones, OccluderQueue);

		private static Material Clone(TerrainDef t, Dictionary<Material, Material> cache, int queue)
		{
			return CloneMat(t?.DrawMatSingle, cache, queue);
		}

		private static Material CloneMat(Material src, Dictionary<Material, Material> cache, int queue)
		{
			if (src == null)
			{
				return null;
			}
			if (!cache.TryGetValue(src, out Material m) || m == null)
			{
				m = new Material(src) { renderQueue = queue };
				cache[src] = m;
			}
			return m;
		}

		/// <summary>Alpha-blended vertex-colour material for the light/shadow gradients.</summary>
		public static Material ShadeMat
		{
			get
			{
				if (shadeMat == null)
				{
					shadeMat = new Material(MaterialPool.MatFrom(new MaterialRequest(BaseContent.WhiteTex, ShaderDatabase.VertexColor)))
					{
						renderQueue = ShadeQueue
					};
				}
				return shadeMat;
			}
		}

		public static Material OutlineMat => outlineMat ?? (outlineMat = new Material(MaterialPool.MatFrom(new MaterialRequest(BaseContent.WhiteTex, ShaderDatabase.VertexColor))) { renderQueue = OutlineQueue });

		private static Material outlineMat;
		private static Material ashMat, dirtAshMat, sootMat, tintMat;
		private static Material[] debrisChar, debrisAsh;

		/// <summary>Debris sprites (round 4): 12 char lumps and 12 ash flakes, real alpha, drawn after the scorch tint.</summary>
		public const int DebrisVariants = 12;
		public const int DebrisQueue = 2447;

		public static Material DebrisMat(bool isChar, int v)
		{
			ref Material[] set = ref isChar ? ref debrisChar : ref debrisAsh;
			if (set == null)
			{
				set = new Material[DebrisVariants];
				for (int i = 0; i < DebrisVariants; i++)
				{
					Texture2D tex = ContentFinder<Texture2D>.Get("Terrain/FlowWorks/Debris/RM_ScorchDebris_" + (isChar ? "Char" : "Ash") + i, false);
					if (tex != null)
					{
						set[i] = new Material(MaterialPool.MatFrom(new MaterialRequest(tex, ShaderDatabase.Transparent))) { renderQueue = DebrisQueue };
						set[i].mainTexture = tex;
					}
				}
			}
			return set[v];
		}


		/// <summary>Vertex-colour material drawn over the scorch textures (the heat tint).</summary>
		public static Material TintMat => tintMat ?? (tintMat = new Material(MaterialPool.MatFrom(new MaterialRequest(BaseContent.WhiteTex, ShaderDatabase.VertexColor))) { renderQueue = TintQueue });

		private static Material wetBandMat;

		/// <summary>The wet band above a waterline (RIMMANDRAKE_RESEARCH_FLOWWORKS_WATER_LOOK_FIRM_ALREADY_PICKED): black under
		/// the game's rough terrain-fade shader, so the vertex alpha is the band's darkness and RoughAlphaAdd makes its far edge
		/// ragged, as wet sand ends; drawn in the tint queue (over the ground and the walls' light, under the liquid's sheet).</summary>
		public static Material WetBandMat => wetBandMat ?? (wetBandMat = ScorchMatFrom(BaseContent.BlackTex, TintQueue));

		/// <summary>Scorch textures (art_source/scorch_2026-10-06, made from GPT concept art): drawn with the game's own
		/// rough terrain-fade shader, so the vertex alpha is the COVERAGE and RoughAlphaAdd breaks every edge up the
		/// way soil fades into grass — no hard-edged quads, no stamps. World-space UVs, so it never repeats per cell.</summary>
		public static Material AshMat => ashMat ?? (ashMat = ScorchMat("Terrain/FlowWorks/RM_Scorch_Ash", AshQueue));
		public static Material DirtAshMat => dirtAshMat ?? (dirtAshMat = ScorchMat("Terrain/FlowWorks/RM_Scorch_DirtAsh", AshQueue));
		public static Material SootMat => sootMat ?? (sootMat = ScorchMat("Terrain/FlowWorks/RM_Scorch_Soot", SootQueue));

		private static Material ScorchMat(string path, int queue) =>
			ScorchMatFrom(ContentFinder<Texture2D>.Get(path, false) ?? BaseContent.GreyTex, queue);

		private static Material ScorchMatFrom(Texture2D tex, int queue)
		{
			Material m = new Material(MaterialPool.MatFrom(new MaterialRequest(tex, ShaderDatabase.TerrainFadeRough)))
			{
				renderQueue = queue
			};
			m.mainTexture = tex;
			m.SetTexture(ShaderPropertyIDs.AlphaAddTex, TexGame.AlphaAddTex);
			return m;
		}

		public static Material StrataMat => strataMat ?? (strataMat = DetailMat(strataTex = MakeStrata()));
		public static Material JointMat => jointMat ?? (jointMat = DetailMat(jointTex = MakeJoints()));

		private static Material DetailMat(Texture2D tex)
		{
			Material m = new Material(MaterialPool.MatFrom(new MaterialRequest(tex, ShaderDatabase.Transparent)))
			{
				renderQueue = DetailQueue
			};
			m.mainTexture = tex;
			return m;
		}

		// ── procedural textures (deterministic seeds; dark marks on a transparent ground) ──

		private static Texture2D NewTex(int w, int h)
		{
			return new Texture2D(w, h, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Bilinear };
		}

		/// <summary>Earth strata: soft horizontal bands and pick marks, tiling.</summary>
		private static Texture2D MakeStrata()
		{
			Texture2D t = NewTex(64, 64);
			for (int y = 0; y < 64; y++)
			{
				float band = Mathf.Pow(Mathf.Sin(y / 64f * Mathf.PI * 6f), 2f);
				for (int x = 0; x < 64; x++)
				{
					float grain = Mathf.PerlinNoise(x * 0.31f + 3.1f, y * 0.9f + 7.7f);
					float a = 0.10f + 0.20f * band * grain;
					t.SetPixel(x, y, new Color(0.18f, 0.12f, 0.07f, a));
				}
			}
			t.Apply(false, true);
			return t;
		}

		/// <summary>Stone: block joints (horizontal courses, staggered vertical breaks) plus faint fracture grain.</summary>
		private static Texture2D MakeJoints()
		{
			Texture2D t = NewTex(64, 64);
			for (int y = 0; y < 64; y++)
			{
				int course = y / 16;
				for (int x = 0; x < 64; x++)
				{
					bool joint = (y % 16) < 2 || ((x + course * 21) % 40) < 2;
					float grain = Mathf.PerlinNoise(x * 0.2f + 1.3f, y * 0.2f + 5.1f);
					float a = joint ? 0.55f : 0.06f + 0.10f * grain;
					t.SetPixel(x, y, new Color(0.05f, 0.05f, 0.06f, a));
				}
			}
			t.Apply(false, true);
			return t;
		}
	}
}
