using System.Collections.Generic;
using RimWorld;
using Unity.Collections;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.CreatureBehaviors
{
	/// <summary>
	/// SOLAR_MIRRORS_MOD_DESIGN_1 §2.3 (design/RimMandrake/solar_mirrors_mod_design_2026-10-04.md):
	/// a source of light that un-shades cells (Solar Mirrors' beam layer is the
	/// first). Register with RM_MapComponent_ShadeGrid.RegisterLightSource; the
	/// grid owns the buffer and calls AddLight once per Recompute, on the main
	/// thread, before it composes exposure, path costs and the patch graph — so
	/// all of them, and ShadeAt, see the same light under one GridVersion.
	/// A provider whose light changed calls Recompute (throttle it yourself).
	/// For its own input a provider must read only the mirror-free layers
	/// (RoofShadeAt, CastShadeAt), never ShadeAt/ExposureAt, which carry light.
	/// </summary>
	public interface IRM_LightLayer
	{
		/// <summary>ADD (never assign) this source's light, 0..N per cell
		/// (N &gt; 1 = several beams), into `into` (one float per cell index,
		/// zero where nothing lit it yet). Return true if any cell got light.
		/// Must not allocate: it runs inside every grid rebuild.</summary>
		bool AddLight(float[] into);
	}

	/// <summary>
	/// DESERT_SHADE_GRID_KEYSTONE_1. design/Jawa/worldbuilding/desert_ecology_feasibility.md
	/// §2: neither GlowGrid nor outdoor temperature vary per cell — both are one
	/// map-wide scalar. Nothing casts a shadow and no engine grid can be queried
	/// for "shade" — "shade must be a thing we compute and store ourselves."
	/// This is that grid, the keystone every shade consumer reads (shade-seeking
	/// wander, heat-burst retreat, dung seeding, stagger, false shade, sun heat).
	///
	/// ShadeAt(IntVec3) returns 0f (full sun) .. 1f (full shade): 1f under any
	/// roof, otherwise the CAST shade at that cell. It is built from two layers,
	/// both readable on their own:
	///   RoofShadeAt  — 1 under any roof (constructed or overhead mountain).
	///   CastShadeAt  — shade thrown by vertical casters (buildings, rock,
	///                  big plants) and by tree crowns (TREE_SHADE_BUILD_CROWNS_
	///                  ON_STILTS: a crown disc projected down-sun, CanopyShadeAt).
	///
	/// SOLAR_HEAT_EXPOSURE_1 §3 (design longshade_shade_ideation_2026-09-29.md
	/// §1.3): cast shade is DIRECTIONAL whenever the map has a sun direction —
	/// every caster throws a strip along the sun vector, length = caster height
	/// × cells-per-height, so "a shadow four times its own height", all
	/// parallel. The direction comes from, in order:
	///   1. RM_MapComponent_PinnedSun, when active (the SAME vector every
	///      rendered shadow uses, so the shade the player sees and the shade
	///      animals use are the same cells);
	///   2. the biome's RM_SunHeatExtension substellar geometry (a sun-heat
	///      biome without a pinned sky — mechanically directional, rendered
	///      shadows still swing with the real sun);
	///   3. otherwise the original isotropic radius-2 ring, unchanged, for
	///      every other biome that already reads this grid.
	///
	/// On a sun-heat biome (RM_SunHeatExtension) Recompute also builds the
	/// per-cell exposure (RM_SunHeatMath.Exposure by heat kind) and the sun
	/// path-cost grid handed to vanilla path requests (RM_SunHeatPatches).
	/// Recompute is a full-map scan on a coarse interval, not dirty-event
	/// driven: a few seconds of staleness after a build/dig for zero
	/// event-wiring risk. The public ShadeAt contract is unchanged.
	///
	/// Light sources (IRM_LightLayer, RegisterLightSource) un-shade cells:
	/// folded into ShadeAt and into the cached exposure, so sun path cost
	/// and the patch graph see them too. None registered = no effect.
	/// </summary>
	public class RM_MapComponent_ShadeGrid : MapComponent, IRM_MovingCasterSource<Thing>
	{
		private const int RecomputeIntervalTicks = 2000;

		private const int ShadeSearchRadius = 2;

		private const float ShadeCastingFillPercentThreshold = 0.8f;

		// TREE_SHADE_BUILD_CROWNS_ON_STILTS: a plant drawn RM_TreeCrown.CasterDrawnSize cells or more at full growth is a
		// tree for shade; its trunk strip is crownHeightFactor × its drawn size AT ITS GROWTH (a seedling no longer casts a
		// giant's shadow), and its crown disc goes into canopyShade (RM_SunHeatMath.CastCrown).

		/// <summary>No single shadow runs further than this, however low the
		/// sun: at 2° elevation cot is ~29 and one pebble would shade a
		/// quarter of the map.</summary>
		private const float MaxCastCells = 16f;

		/// <summary>Shade at the far tip of a directional shadow.</summary>
		private const float ShadowTipShade = 0.6f;

		private float[] roofShade;
		private float[] castShade;
		private float[] exposure;

		// TREE_SHADE_BUILD_CROWNS_ON_STILTS: the crown layer (folded into castShade by max, so every consumer reads it),
		// kept apart so the readout can name the canopy and its species. canopyOwner holds an index into canopyDefs
		// (the species whose crown raised the cell), -1 for none. Rebuilt with the grid; nothing is saved.
		private float[] canopyShade;
		private int[] canopyOwner;
		// RIMMANDRAKE_TRY_RENDERED_CROWN_SHADOW_ON_ONE_GIANT_TREE: the crowns whose shadow is drawn (RM_ShadeOverlay.cs),
		// rebuilt with every recompute whatever the drawn-shadow setting (the drawer and the tint read the setting each
		// frame, so a switch takes effect at once), so the drawer reads the same footprints the grid shades.
		private readonly List<RM_RenderedCrown> renderedCrowns = new List<RM_RenderedCrown>();
		private readonly List<RM_RenderedCrown> tintCrowns = new List<RM_RenderedCrown>();
		// canopyOwner indexes this list: the tree whose crown raised the cell most (its species is its def). DirectSun
		// 0.1.0 R_tree_never_shades_itself: a plant's light reads whether the crown over its cell is its own.
		private readonly List<Plant> canopyTrees = new List<Plant>();
		// His walk of 2026-12-24: the shade in the shape of the thing that throws it (RM_SilhouetteShade.cs). One layer of
		// texels, DrawnTexelsPerCell a cell: a cell's shade is the mean of its texels (into canopyShade), and the drawer draws
		// the same texels. Swapped with its working copy when a spread recompute ends. Nothing here is saved.
		private byte[] shapeTexels;
		private byte[] workShapeTexels;
		private int shapesThrown;
		private int workShapesThrown;
		private bool workShaped;		// the setting as the spread under way began: one recompute never mixes shapes and discs
		private byte[] gearTexels;		// the standing pieces' own texels: their mean is gearShade (a tent stays a tent under a mirror's light)
		private int gearShapesThrown;
		private bool masksOwed;		// a recompute off the main thread could read no picture: done again at the next frame
		// DirectSun 0.1.0, the mountain layer (RM_MountainShadeMath.cs, rule R_mountain_layer): the band, built at load
		// and when a mountain roof changes, from the saved roof grid; joined into castShade by max. castNoCrowns: the
		// cast shade before the crowns join, read by a tree's own light. Nothing here is saved.
		private float[] mountainBand;
		private float[] mountainHeights;
		private bool[] mountainMass;
		private float[] castNoCrowns;
		// RIMMANDRAKE_DIRECT_SUN_THE_DRAWN_REAL_SHADE_IS_STAIR_STEPPED: every cast of the last recompute as its caster
		// (the cell, the cast's length and depth), so the drawn layer draws each caster's own swept footprint
		// (RM_SunHeatMath.StampSweptShade) where the grid sampled the same shape at cell centres (CastInto). Solids:
		// walls, rock, buildings, trunk strips; gear: a standing lee's cells, and each tent's footprint.
		private readonly List<RM_DrawnCaster> drawnSolids = new List<RM_DrawnCaster>();
		private readonly List<RM_DrawnCaster> workDrawnSolids = new List<RM_DrawnCaster>();
		private readonly List<RM_DrawnCaster> drawnGearLee = new List<RM_DrawnCaster>();
		private readonly List<RM_DrawnRect> drawnGearRects = new List<RM_DrawnRect>();
		private readonly List<RM_ParasolWearer> parasolWearers = new List<RM_ParasolWearer>();
		private bool mountainRoofChanged = true;
		private int mountainBandCells;
		private string mountainKey;

		// RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL: staging buffers for the periodic spread recompute
		// (RM_ShadeSweepKernel.DefaultSlices ticks, swapped atomically into the live arrays on the final slice).
		private float[] workRoofShade;
		private float[] workCastShade;
		private float[] workCanopyShade;
		private int[] workCanopyOwner;
		private readonly List<Plant> workCanopyTrees = new List<Plant>();
		private readonly List<RM_RenderedCrown> workRenderedCrowns = new List<RM_RenderedCrown>();
		private readonly List<RM_RenderedCrown> workTintCrowns = new List<RM_RenderedCrown>();
		private bool spreadActive;
		private int spreadSlice;
		private int lastSettingsKey;

		// A felled, burned, eaten or crushed tree asks for a recompute (RM_TreeCrownPatches). A forest fire kills trees
		// every few ticks and each recompute is a full-map pass, so such requests run at most once per this many ticks.
		// Danger guarded: a full-map rebuild every tick through a fire. 30 ticks is half a second, so a felled tree's
		// shade is gone before the player can look for it.
		private const int PlantRecomputeMinTicks = 30;
		private bool plantRecomputeRequested;
		private int lastRecomputeTick = -999999;

		private bool directional;
		private Vector2 sunShadowDir;
		private float sunLengthPerHeight;

		// STILLSAND_SUN_FROM_LATITUDE_1: the map's sun elevation (NaN when
		// unknown — no pin, no heat extension, no planet tile), and the sand
		// glare floor per cell (null when no glare applies).
		private float sunElevationDeg = float.NaN;
		// DS7: true when the last recompute found a fixed sun for this map (time of day = location).
		private bool sunFixed;
		// ResolveSun has run at least once (map generation reads the sun before the first Recompute).
		private bool sunResolved;
		private float[] glareFloor;

		private RM_SunPathCustomizer pathCustomizer;
		// STILLSAND_NATIVE_CRASH_1: retired by game tick, never by rebuild count (RM_DeferredDisposal.cs).
		private readonly RM_DeferredDisposal<RM_SunPathCustomizer> retiredCustomizers = new RM_DeferredDisposal<RM_SunPathCustomizer>();
		// The sun's grid summed with another kit's, one for each other customizer object of this rebuild: a path request
		// has one customizer, and EnvironmentalHazards (barriers, the routine route) or FlowWorks (pits, deep water) may
		// fill it first. Retired with the sun's customizer at each rebuild. The cap bounds the native arrays of one
		// rebuild (a kit that hands a new object at each request gets no composition past it: its own grid stands).
		private readonly Dictionary<PathRequest.IPathGridCustomizer, RM_SunPathCustomizer> composedCustomizers =
			new Dictionary<PathRequest.IPathGridCustomizer, RM_SunPathCustomizer>();
		private const int MaxComposedCustomizers = 16;

		// SHADE_GEAR_FAMILY_1 (RM_ShadeGear.cs). gearShade: pitched gear
		// (tent footprints, shield lees), kind-resolved, rebuilt with the rest
		// of the grid. parasolShade: the one cell each parasol's shadow falls
		// on, refreshed every ParasolRefreshTicks because its wearer moves.
		private const int ParasolRefreshTicks = 250;
		// Their shade goes with them: the known wearers' cells are laid again this often, so that it is felt where it is drawn.
		private const int ParasolStampTicks = 15;
		private float[] gearShade;
		// the lee-mode share of gearShade (a long-shade mast's lee), so the readout names it "lee", not "shade tent"
		// (DirectSun visit 1, Steve2 2026-12-11: sc_readouts_name_cause read the mast's lee as 'shade tent')
		private float[] gearLeeShade;
		private float[] parasolShade;
		private readonly List<int> parasolTouched = new List<int>();
		private readonly HashSet<Thing> gearThings = new HashSet<Thing>();
		private bool recomputeRequested;

		// LONGSHADE_GPT_ENRICHMENT_1 §2 (RM_MovingShadeMath.cs): living shade
		// casters (RM_CompProperties_ShadowCaster.castShadeHeight > 0, the
		// gloomcast). Their shade is its own layer, refreshed every
		// MovingShadeRefreshTicks, and only when a caster moved: its OLD
		// rectangle is cleared and its NEW one written — never a full-map pass.
		// Read live by ShadeAt and ExposureAt. NOT folded into the exposure
		// array, so the sun path cost and the shade-patch graph do not see it
		// (both rebuild every 2000 ticks, far slower than the shadow moves):
		// a creature reaches a moving shadow by seeking shade or by following
		// its host, never by a path cached under it.
		// TUNED: 60 ticks — the gloomcast walks ~2 cells a second (MoveSpeed
		// 2.2), so its shadow trails by at most a couple of cells.
		private const int MovingShadeRefreshTicks = 60;
		// The grid and the per-caster dirty rectangles live in RM_MovingShadeLayer (fuzzed offline); this
		// component answers its questions about each caster (IRM_MovingCasterSource below).
		private readonly RM_MovingShadeLayer<Thing> moving = new RM_MovingShadeLayer<Thing>();
		private float[] movingShade => moving.Grid;

		// SOLAR_HEAT_EXPOSURE_1 §5: the shade-patch graph (RM_ShadePatchGraph),
		// built lazily from the exposure layer. It is built only when a hop,
		// escape or ring asks for it, and only after the grid has recomputed
		// since the last build. On a map with no sun heat it is never built.
		private int gridVersion;
		private int patchGraphVersion = -1;

		// SOLAR_MIRRORS_MOD_DESIGN_1 §2.3: registered light sources and the
		// light they add (rebuilt each Recompute). With no source registered
		// anyLight stays false and nothing below reads lightLayer, so every
		// output is byte-for-byte what it was before the hook existed.
		private readonly List<IRM_LightLayer> lightSources = new List<IRM_LightLayer>();
		private float[] lightLayer;
		private bool anyLight;
		private RM_ShadePatchGraph patchGraph;
		private bool[] patchShadeMask;
		private bool[] patchWalkMask;

		public RM_MapComponent_ShadeGrid(Map map)
			: base(map)
		{
			moving.shape = CastMovingShape;
		}

		public static RM_MapComponent_ShadeGrid For(Map map)
		{
			return map?.GetComponent<RM_MapComponent_ShadeGrid>();
		}

		/// <summary>This biome's optional sun data (glare-blind, mirage, shade-hop tuning), else the planet defaults.
		/// Never null, and it decides nothing about Direct Sun's heat, shade or sun
		/// (DIRECT_SUN_UNIFY_GEOMETRY_ALONE_DECIDES).</summary>
		public RM_SunHeatExtension HeatExtension => map?.Biome?.GetModExtension<RM_SunHeatExtension>() ?? RM_SunHeatExtension.Planet;

		/// <summary>True when Direct Sun runs on this map: the grid and Direct Sun are on in settings, the world's
		/// sun is fixed (time of day = location, DS7), and the sun stands above this tile's horizon (E > 0). No
		/// biome opt-in: every sunlit map of a fixed-sun world (owner card 2026-10-19, D5/D6).</summary>
		public bool SunHeatActive
		{
			get
			{
				if (!RM_CreatureBehaviorsSettings.shadeGridEnabled || !RM_CreatureBehaviorsSettings.sunHeatEnabled)
				{
					return false;
				}
				EnsureSun();
				return sunFixed && sunElevationDeg > 0f;
			}
		}

		private void EnsureSun()
		{
			if (!sunResolved)
			{
				ResolveSun();
			}
		}

		/// <summary>True when the last recompute cast shadows along a sun
		/// vector rather than the legacy ring.</summary>
		public bool IsDirectional => directional;

		public Vector2 SunShadowDirection => sunShadowDir;

		/// <summary>Bumped on every Recompute, so a consumer can tell that
		/// what it derived from the grid is stale.</summary>
		public int GridVersion => gridVersion;

		/// <summary>True when shade hopping and the dash ring can run here: a map under Direct Sun.</summary>
		public bool ShadeHopsApply => SunHeatActive && exposure != null;

		/// <summary>The map's sun elevation in degrees from the last
		/// recompute, or NaN when there is none.</summary>
		public float SunElevationDegrees
		{
			get
			{
				EnsureSun();
				return sunElevationDeg;
			}
		}

		/// <summary>°C of Direct Sun at full exposure for a size-1 pawn before weather and the strength dial:
		/// zenith × sin(E), the same on every map (DIRECT_SUN_UNIFY_GEOMETRY_ALONE_DECIDES spec 3). 0 with no sun.</summary>
		public float EffectiveHeatOffsetC => RM_SunHeatMath.DirectSunOffsetC(RM_CreatureBehaviorsSettings.directSunZenithC, SunElevationDegrees);

		/// <summary>STILLSAND_SUN_FROM_LATITUDE_1 §5: the sand glare floor at
		/// this cell (0 where none).</summary>
		public float GlareFloorAt(IntVec3 cell)
		{
			if (glareFloor == null || !cell.InBounds(map))
			{
				return 0f;
			}
			return glareFloor[map.cellIndices.CellToIndex(cell)];
		}

		/// <summary>The shade-patch graph for the current grid, or null where
		/// hopping does not apply. The first call after a recompute rebuilds
		/// it, which is O(cells) at most once per recompute interval.</summary>
		public RM_ShadePatchGraph PatchGraph
		{
			get
			{
				if (!ShadeHopsApply)
				{
					return null;
				}
				if (patchGraph == null || patchGraphVersion != gridVersion)
				{
					BuildPatchGraph();
				}
				return patchGraph;
			}
		}

		private void BuildPatchGraph()
		{
			RM_SunHeatExtension ext = HeatExtension;
			int n = map.cellIndices.NumGridCells;
			if (patchShadeMask == null || patchShadeMask.Length != n)
			{
				patchShadeMask = new bool[n];
				patchWalkMask = new bool[n];
			}
			PathGrid pg = map.pathing.Normal.pathGrid;
			float thr = ext.shadeExposureMax;
			foreach (IntVec3 c in map.AllCells)
			{
				int i = map.cellIndices.CellToIndex(c);
				bool walk = pg.Walkable(c);
				patchWalkMask[i] = walk;
				// An enclosed room is sheltered whatever the kind (ExposureAt's
				// live room test). Only a roofed, walkable, exposed cell can be
				// in one, so only those pay for the room lookup.
				patchShadeMask[i] = walk && (exposure[i] <= thr
					|| (map.roofGrid.Roofed(c) && !c.UsesOutdoorTemperature(map)));
			}
			int capCells = Mathf.CeilToInt(Mathf.Max(ext.maxDashCells, ext.ringMaxCells));
			patchGraph = RM_ShadePatchGraph.Build(map.Size.x, map.Size.z, patchShadeMask, patchWalkMask,
				capCells * RM_ShadePatchGraph.CardinalCost, ext.minPatchCells);
			patchGraphVersion = gridVersion;
		}

		public override void FinalizeInit()
		{
			base.FinalizeInit();
			RM_SunHeatPatches.Register(map, this);
			Recompute();
		}

		public override void MapRemoved()
		{
			base.MapRemoved();
			RM_SunHeatPatches.Unregister(map);
			pathCustomizer?.Dispose();
			pathCustomizer = null;
			foreach (RM_SunPathCustomizer composed in composedCustomizers.Values)
			{
				composed.Dispose();
			}
			composedCustomizers.Clear();
			retiredCustomizers.DisposeAll();
			lightSources.Clear();
			anyLight = false;
		}

		public override void MapComponentTick()
		{
			base.MapComponentTick();
			retiredCustomizers.DisposeDue(Find.TickManager.TicksGame);
			if (!RM_CreatureBehaviorsSettings.shadeGridEnabled)
			{
				spreadActive = false;
				return; // mod option: shade grid disabled — ShadeAt reports full sun everywhere
			}
			int now = Find.TickManager.TicksGame;
			if (now % 30 == 11)
			{
				int sk = SettingsKey();
				if (sk != lastSettingsKey)
				{
					recomputeRequested = true; // a Direct Sun setting moved
				}
			}
			if (plantRecomputeRequested && now - lastRecomputeTick >= PlantRecomputeMinTicks)
			{
				Recompute();
			}
			else if (spreadActive)
			{
				if (workShaped != ShapedShade)
				{
					BeginSpreadRecompute();
				}
				StepSpreadRecompute();
			}
			else if (recomputeRequested || now % RecomputeIntervalTicks == 0)
			{
				BeginSpreadRecompute();
				StepSpreadRecompute();
			}
			else if (now % ParasolRefreshTicks == 0)
			{
				RefreshParasolLayer();
			}
			else if (parasolWearers.Count > 0 && now % ParasolStampTicks == 0)
			{
				StampParasols();
			}
			if (now % MovingShadeRefreshTicks == 30)
			{
				RefreshMovingShade(false);
			}
			// STILLSAND_GLARE_BLIND_GOGGLES_1, offset off the recompute ticks.
			if (now % RM_GlareBlind.CheckIntervalTicks == 125)
			{
				RM_GlareBlind.Tick(map, this);
			}
		}

		/// <summary>RM_CompShadeGear: a tent or shield appeared. Recomputed
		/// on the next tick rather than waiting for the coarse interval.</summary>
		public void RegisterGear(Thing t)
		{
			if (t != null && gearThings.Add(t))
			{
				recomputeRequested = true;
			}
		}

		/// <summary>TREE_SHADE_BUILD_CROWNS_ON_STILTS: a tree that casts shade left the map (felled, burned, eaten,
		/// crushed). Its shade is cleared by a recompute within PlantRecomputeMinTicks.</summary>
		public void RequestPlantRecompute()
		{
			plantRecomputeRequested = true;
		}

		/// <summary>True when this plant casts a trunk strip and a crown: drawn at least RM_TreeCrown.CasterDrawnSize
		/// cells at full growth (owner card 2026-10-19 Q4).</summary>
		public static bool IsShadeTree(ThingDef def)
		{
			PlantProperties p = def?.plant;
			if (p == null)
			{
				return false;
			}
			float drawX = def.graphicData != null ? def.graphicData.drawSize.x : 1f;
			return RM_SunHeatMath.DrawnSize(drawX, p.visualSizeRange.min, p.visualSizeRange.max, 1f) >= RM_TreeCrown.CasterDrawnSize;
		}

		/// <summary>This plant's drawn size now, in cells (growth-aware).</summary>
		public static float DrawnSizeNow(Plant plant)
		{
			PlantProperties p = plant.def.plant;
			float drawX = plant.def.graphicData != null ? plant.def.graphicData.drawSize.x : 1f;
			return RM_SunHeatMath.DrawnSize(drawX, p.visualSizeRange.min, p.visualSizeRange.max, plant.Growth);
		}

		/// <summary>The shade overlay's value at a cell index: under Direct Sun 1 − the cached exposure (the array
		/// ExposureAt reads), else the roof/cast shade the animals read. 0 before the first recompute.</summary>
		public float OverlayShade(int i)
		{
			if (roofShade == null || i < 0 || i >= roofShade.Length)
			{
				return 0f;
			}
			if (exposure != null && SunHeatActive)
			{
				return 1f - exposure[i];
			}
			return Mathf.Max(roofShade[i], castShade[i]);
		}

		/// <summary>The crown shadows to draw, from the last recompute (RIMMANDRAKE_TRY_RENDERED_CROWN_SHADOW_ON_ONE_GIANT_TREE).</summary>
		public List<RM_RenderedCrown> RenderedCrowns => renderedCrowns;

		/// <summary>Smooth crown discs for trees that draw via canopyGroundTint instead of the renderedShadow layer.</summary>
		public List<RM_RenderedCrown> TintCrowns => tintCrowns;

		/// <summary>True when the crown that shades this cell index has its shadow drawn, so the ground tint skips the
		/// cell and the two do not stack.</summary>
		public bool RenderedCrownOwnsIndex(int i)
		{
			if (renderedCrowns.Count == 0 || canopyOwner == null || i < 0 || i >= canopyOwner.Length)
			{
				return false;
			}
			int k = canopyOwner[i];
			return k >= 0 && k < canopyTrees.Count && !ShapedShade && RM_TreeCrownExtension.RenderedShadowOf(canopyTrees[k].def);
		}

		/// <summary>Crown shade 0..1 at a cell index (the ground tint reads it).</summary>
		public float CanopyShadeAtIndex(int i)
		{
			return canopyShade != null && i >= 0 && i < canopyShade.Length ? canopyShade[i] : 0f;
		}

		private RM_ShadeOverlayDrawers drawers;

		/// <summary>The drawer's reading for the live script (RM_ShadeOverlay.CrownShadowReport); "drawers=none" before
		/// the first frame on this map. Resets the drawer's frame sample.</summary>
		public string CrownShadowReport()
		{
			return drawers == null ? "drawers=none" : drawers.Report(true);
		}

		/// <summary>The rendered-shadow layer's band alpha at each requested cell ("x,z;x,z"), read by
		/// live_direct_sun_scenes.py (sc_mountain_band_drawn, sc_band_takes_heat_and_light).</summary>
		public string DrawnShadowCells(string cellsSpec)
		{
			if (drawers == null)
			{
				return "drawers=none";
			}
			if (string.IsNullOrEmpty(cellsSpec))
			{
				return "";
			}
			string[] parts = cellsSpec.Split(';');
			System.Text.StringBuilder sb = new System.Text.StringBuilder();
			for (int k = 0; k < parts.Length; k++)
			{
				string p = parts[k].Trim();
				if (p.Length == 0) continue;
				string[] xy = p.Split(',');
				if (xy.Length != 2 || !int.TryParse(xy[0], out int x) || !int.TryParse(xy[1], out int z)) continue;
				if (sb.Length > 0) sb.Append(';');
				sb.Append(x).Append(',').Append(z).Append('=').Append(
					drawers.DrawnShadowAt(x, z).ToString("0.###", System.Globalization.CultureInfo.InvariantCulture));
			}
			return sb.ToString();
		}

		/// <summary>The mountain band's raw cell array (0..1 per cell, or null when off), read by RM_ShadeOverlayDrawers
		/// to stamp into the shared rendered-shadow layer (R_drawn_band_one_layer).</summary>
		public float[] MountainBand => mountainBand;

		/// <summary>RIMMANDRAKE_DIRECTSUN_THIS_VERSION_DRAW_THE_REAL_SHADE_FOR: true when this map's real shade is drawn and
		/// the game's shadows are pinned to its sun: the row "Draw the real shade" is on, the grid is on, and the grid
		/// casts along a fixed sun (IsDirectional). On a world whose sun turns with the clock the grid does not cast along
		/// a sun, and the game draws its own shadows as before.</summary>
		public bool DrawsRealShade
		{
			get
			{
				if (!RM_CreatureBehaviorsSettings.drawnShadeEnabled || !RM_CreatureBehaviorsSettings.shadeGridEnabled)
				{
					return false;
				}
				EnsureSun();
				return directional;
			}
		}

		/// <summary>Cells of shadow per unit of caster height from the last sun resolve (cot E); 0 with
		/// no sun direction.</summary>
		public float SunLengthPerHeight => directional ? sunLengthPerHeight : 0f;

		/// <summary>The casts of the last recompute as casters, read by the drawn layer only: the solids (walls, rock,
		/// buildings, trunk strips), the standing lees' cells, the tents' footprints; and the roof layer (a roofed
		/// cell draws no shade), null before the first recompute. The drawn layer draws along SunShadowDirection with
		/// the tip CastTipShade.</summary>
		public List<RM_DrawnCaster> DrawnSolids => drawnSolids;
		public List<RM_DrawnCaster> DrawnGearLee => drawnGearLee;
		public List<RM_DrawnRect> DrawnGearRects => drawnGearRects;
		public float[] RoofShadeLayer => roofShade;
		public float CastTipShade => ShadowTipShade;

		/// <summary>The parasol wearers of the last parasol refresh (every ParasolRefreshTicks), with their cover and
		/// the position and adjacent factor used to stamp the neighbouring cell.</summary>
		public List<RM_ParasolWearer> ParasolWearers => parasolWearers;

		/// <summary>Every frame: the shade overlay and the canopy ground tint (RM_ShadeOverlay.cs), current map only.
		/// Each rebuilds its mesh only when GridVersion moved.</summary>
		public override void MapComponentUpdate()
		{
			base.MapComponentUpdate();
			if (masksOwed && RM_SilhouetteMasks.CanRead)
			{
				Recompute();
			}
			// every switch that ThrowsShape reads
			int prints = (PlantShapesDrawn ? 1 : 0) + (GearShapesDrawn ? 2 : 0) + (RM_ShadeGear.ModeEnabled(RM_ShadeGearMode.lee) ? 4 : 0)
				+ (RM_ShadeGear.ModeEnabled(RM_ShadeGearMode.footprint) ? 8 : 0);
			if (prints != printedShapes && Current.ProgramState == ProgramState.Playing)
			{
				printedShapes = prints;		// the game's box shadows come or go: print every section again (17 cells a side)
				for (int z = 0; z < map.Size.z; z += 17)
				{
					for (int x = 0; x < map.Size.x; x += 17)
					{
						map.mapDrawer.MapMeshDirty(new IntVec3(x, 0, z), MapMeshFlagDefOf.Things);
					}
				}
			}
			if (roofShade == null)
			{
				return;
			}
			(drawers ??= new RM_ShadeOverlayDrawers(this, map)).Update();
		}

		/// <summary>Crown shade 0..1 at this cell from the last recompute (0 where no crown falls).</summary>
		public float CanopyShadeAt(IntVec3 cell)
		{
			return Ready(cell) && canopyShade != null ? canopyShade[map.cellIndices.CellToIndex(cell)] : 0f;
		}

		/// <summary>The species whose crown shades this cell, or null.</summary>
		public ThingDef CanopySpeciesAt(IntVec3 cell)
		{
			if (!Ready(cell) || canopyOwner == null)
			{
				return null;
			}
			int k = canopyOwner[map.cellIndices.CellToIndex(cell)];
			return k >= 0 && k < canopyTrees.Count ? canopyTrees[k].def : null;
		}

		/// <summary>What shades this cell most, in a few words for the readout and the sun-load line: "indoors",
		/// "roof", "veluthar canopy", "mountain shade", "lee", "parasol", "shade tent", "moving shade"; null in open
		/// sun.</summary>
		public string ShadeCauseAt(IntVec3 cell)
		{
			if (!Ready(cell))
			{
				return null;
			}
			if (!cell.UsesOutdoorTemperature(map))
			{
				return "indoors";
			}
			int i = map.cellIndices.CellToIndex(cell);
			float roof = roofShade[i];
			float canopy = canopyShade != null ? canopyShade[i] : 0f;
			float cast = castShade[i];
			float gear = gearShade != null ? gearShade[i] : 0f;
			float parasol = parasolShade != null ? parasolShade[i] : 0f;
			float mov = movingShade != null && RM_CreatureBehaviorsSettings.movingShadeEnabled ? movingShade[i] : 0f;
			float band = mountainBand != null ? mountainBand[i] : 0f;
			bool gearIsLee = gear > 0f && gearLeeShade != null && gearLeeShade[i] >= gear;
			string word = RM_SunHeatMath.ShadeCauseWord(roof, canopy, band, cast, gear, gearIsLee, parasol, mov);
			if (word == "canopy")
			{
				ThingDef sp = CanopySpeciesAt(cell);
				return sp != null ? sp.label + " canopy" : "canopy";
			}
			return word;
		}

		/// <summary>LONGSHADE_GPT_ENRICHMENT_1 §2: a living shade caster
		/// spawned (RM_Comp_ShadowCaster with castShadeHeight).</summary>
		public void RegisterMovingCaster(Thing t)
		{
			moving.Register(t);
		}

		public void UnregisterMovingCaster(Thing t)
		{
			moving.Unregister(t, map.Size.x, map.Size.z);
		}

		/// <summary>ST-3 (review_001): the registered living casters, for the drawn moving shade (RM_ShadeOverlayDrawers).
		/// Read only; may hold despawned things until the next refresh drops them.</summary>
		public ICollection<Thing> MovingCasters => moving.Keys;

		/// <summary>The cap on a cast shadow's length in cells (the same cap the moving grid uses).</summary>
		public float MaxCastCellsPublic => MaxCastCells;

		/// <summary>Shade 0..1 from living casters alone at this cell.</summary>
		public float MovingShadeAt(IntVec3 cell)
		{
			if (!Ready(cell) || movingShade == null)
			{
				return 0f;
			}
			return movingShade[map.cellIndices.CellToIndex(cell)];
		}

		/// <summary>Clears the old rectangle of every caster that moved and
		/// recasts every caster whose rectangle touched a cleared one. force:
		/// the sun vector or the arrays changed, so redo all of them.</summary>
		private void RefreshMovingShade(bool force)
		{
			if (moving.Count == 0 && !force)
			{
				return;
			}
			bool on = RM_CreatureBehaviorsSettings.shadeGridEnabled && RM_CreatureBehaviorsSettings.movingShadeEnabled;
			moving.Refresh(this, map.Size.x, map.Size.z, force, on, directional, sunShadowDir.x, sunShadowDir.y,
				sunLengthPerHeight, MaxCastCells, ShadowTipShade);
		}

		bool IRM_MovingCasterSource<Thing>.TryGetCaster(Thing t, out RM_MovingCasterInfo info)
		{
			info = default(RM_MovingCasterInfo);
			if (t == null || !t.Spawned || t.Map != map)
			{
				return false;
			}
			info.alive = true;
			info.x = t.Position.x;
			info.z = t.Position.z;
			RM_CompProperties_ShadowCaster p = t.TryGetComp<RM_Comp_ShadowCaster>()?.Props;
			if (p != null)
			{
				info.hasProps = true;
				info.height = p.castShadeHeight;
				info.radius = p.castShadeRadius;
				info.depth = p.castShadeDepth;
				info.pose = ShapedShade ? t.Rotation.AsInt + 4 * ((t as Pawn)?.ageTracker?.CurLifeStageIndex ?? 0) : 0;
			}
			return true;
		}

		public void UnregisterGear(Thing t)
		{
			if (t != null && gearThings.Remove(t))
			{
				recomputeRequested = true;
			}
		}

		/// <summary>SOLAR_MIRRORS_MOD_DESIGN_1 §2.3: add a light source. Takes
		/// effect at the next Recompute (requested here, so the next tick).</summary>
		public void RegisterLightSource(IRM_LightLayer source)
		{
			if (source != null && !lightSources.Contains(source))
			{
				lightSources.Add(source);
				recomputeRequested = true;
			}
		}

		public void UnregisterLightSource(IRM_LightLayer source)
		{
			if (source != null && lightSources.Remove(source))
			{
				recomputeRequested = true;
			}
		}

		/// <summary>Registered light (0..N) at this cell as of the last
		/// Recompute; 0 with no source, or before the first recompute.</summary>
		public float LightAt(IntVec3 cell)
		{
			if (!anyLight || !Ready(cell))
			{
				return 0f;
			}
			return lightLayer[map.cellIndices.CellToIndex(cell)];
		}

		/// <summary>Shade 0..1 from shade gear alone at this cell (pitched and
		/// parasol), already scaled by the heat kind.</summary>
		public float GearShadeAt(IntVec3 cell)
		{
			if (!Ready(cell) || gearShade == null)
			{
				return 0f;
			}
			int i = map.cellIndices.CellToIndex(cell);
			float p = parasolShade != null ? parasolShade[i] : 0f;
			return Mathf.Max(gearShade[i], p);
		}

		/// <summary>SHADE_GEAR_FAMILY_1: exposure for this pawn where it
		/// stands, including the shade of a parasol it is wearing.</summary>
		public float ExposureFor(Pawn pawn)
		{
			float ex = ExposureAt(pawn.Position);
			if (ex <= 0f)
			{
				return 0f;
			}
			ex = RM_SunHeatMath.WithCover(ex, RM_ShadeGear.WornCover(pawn, out _));
			ex = RM_SunHeatMath.WithGlareFloor(ex, GlareFloorAt(pawn.Position));
			// STILLSAND_DUNE_GALE_1 §3: a dim sky (the dune gale) takes the sun off,
			// glare floor included — the sand does not shine under a brown sky.
			return RM_CreatureBehaviorsSettings.directSunWeatherDims ? ex * RM_WeatherSenseExtension.SunFactor(map) : ex;
		}

		/// <summary>
		/// 0f (full sun) .. 1f (full shade) at the given cell. Returns 0f for an
		/// out-of-bounds cell, before the first recompute has run, or while the
		/// mod option disables the mechanic — every case reads as "no shade
		/// anywhere", which degrades any consumer to plain vanilla behaviour.
		/// </summary>
		public float ShadeAt(IntVec3 cell)
		{
			if (!Ready(cell))
			{
				return 0f;
			}
			int i = map.cellIndices.CellToIndex(cell);
			float s = Mathf.Max(roofShade[i], castShade[i]);
			if (anyLight)
			{
				// Light cuts roof/cast shade only; gear, parasols and living
				// casters below still shade you inside a beam.
				s = RM_SunHeatMath.ShadeWithLight(s, lightLayer[i]);
			}
			if (gearShade != null)
			{
				s = Mathf.Max(s, gearShade[i]);
			}
			if (parasolShade != null)
			{
				s = Mathf.Max(s, parasolShade[i]);
			}
			if (movingShade != null && RM_CreatureBehaviorsSettings.movingShadeEnabled)
			{
				s = Mathf.Max(s, movingShade[i]);
			}
			return s;
		}

		/// <summary>1 under any roof, else 0.</summary>
		public float RoofShadeAt(IntVec3 cell)
		{
			return Ready(cell) ? roofShade[map.cellIndices.CellToIndex(cell)] : 0f;
		}

		/// <summary>Shade thrown by vertical casters only, 0..1.</summary>
		public float CastShadeAt(IntVec3 cell)
		{
			return Ready(cell) ? castShade[map.cellIndices.CellToIndex(cell)] : 0f;
		}

		/// <summary>SOLAR_HEAT_EXPOSURE_1: 0 (sheltered) .. 1 (full sun) for a
		/// pawn standing here, the same rule on every map. 0 on any map without
		/// Direct Sun. The enclosed-room test is live (vanilla room
		/// temperature); the shade part is from the last recompute.</summary>
		public float ExposureAt(IntVec3 cell)
		{
			if (exposure == null || !SunHeatActive || !cell.InBounds(map))
			{
				return 0f;
			}
			if (!cell.UsesOutdoorTemperature(map))
			{
				return 0f;
			}
			int i = map.cellIndices.CellToIndex(cell);
			float ex = exposure[i];
			if (parasolShade != null)
			{
				ex = RM_SunHeatMath.WithCover(ex, parasolShade[i]);
			}
			// LONGSHADE_GPT_ENRICHMENT_1 §2: a living caster's shadow is cast
			// shade, so it covers at every sun elevation.
			if (movingShade != null && RM_CreatureBehaviorsSettings.movingShadeEnabled)
			{
				ex = RM_SunHeatMath.WithCover(ex, movingShade[i]);
			}
			if (glareFloor != null)
			{
				ex = RM_SunHeatMath.WithGlareFloor(ex, glareFloor[i]);
			}
			return ex;
		}

		/// <summary>The shared per-map path-cost customizer, or null when sun
		/// pathing does not apply (no Direct Sun on this map, the setting off,
		/// or the grid not built yet).</summary>
		public RM_SunPathCustomizer PathCustomizer
		{
			get
			{
				if (!SunHeatActive || !RM_CreatureBehaviorsSettings.sunPathingEnabled)
				{
					return null;
				}
				return pathCustomizer;
			}
		}

		/// <summary>The customizer for a request whose slot another kit of ours has filled with `other`: a grid of
		/// RM_SunHeatMath.ComposeCost of the two, built once for each `other` object in a rebuild and read-only after
		/// (path grid jobs read it on worker threads). It holds `other`'s offsets as they stood when it was built: a
		/// cell that the other kit arms later joins at the next shade rebuild, 2000 ticks at most. Null when sun
		/// pathing does not apply, when the grids do not match, or past the cap: the caller then leaves `other`.</summary>
		public PathRequest.IPathGridCustomizer ComposedWith(PathRequest.IPathGridCustomizer other)
		{
			RM_SunPathCustomizer sun = PathCustomizer;
			if (sun == null || other == null)
			{
				return sun;
			}
			if (composedCustomizers.TryGetValue(other, out RM_SunPathCustomizer done))
			{
				return done;
			}
			if (composedCustomizers.Count >= MaxComposedCustomizers)
			{
				return null;
			}
			NativeArray<ushort> theirs = other.GetOffsetGrid();
			NativeArray<ushort> ours = sun.GetOffsetGrid();
			if (!theirs.IsCreated || !ours.IsCreated || theirs.Length != ours.Length)
			{
				return null;
			}
			NativeArray<ushort> both = new NativeArray<ushort>(ours.Length, Allocator.Persistent, NativeArrayOptions.UninitializedMemory);
			for (int i = 0; i < ours.Length; i++)
			{
				both[i] = RM_SunHeatMath.ComposeCost(theirs[i], ours[i]);
			}
			done = new RM_SunPathCustomizer(both);
			composedCustomizers[other] = done;
			return done;
		}

		/// <summary>The mountain band's shade 0..1 at this cell from the last rebuild (0 off the band).</summary>
		public float MountainShadeAt(IntVec3 cell)
		{
			return Ready(cell) && mountainBand != null ? mountainBand[map.cellIndices.CellToIndex(cell)] : 0f;
		}

		/// <summary>The cells of the mountain's band at the last rebuild (the live script's count).</summary>
		public int MountainBandCells => mountainBandCells;

		/// <summary>RoofGrid.SetRoof changed a mountain roof (RM_MountainRoofPatch): the band rebuilds at the next
		/// recompute, asked for now.</summary>
		public void NotifyMountainRoofChanged()
		{
			mountainRoofChanged = true;
			recomputeRequested = true;
		}

		/// <summary>True for a natural overhead mountain roof, thin or thick (R_height_by_depth). A constructed roof and
		/// Anomaly's voidmetal roof are not mountain.</summary>
		public static bool IsMountainRoof(RoofDef roof)
		{
			return roof != null && roof.isNatural && (roof == RoofDefOf.RoofRockThin || roof == RoofDefOf.RoofRockThick);
		}

		/// <summary>DirectSun 0.1.0 (R_light_share, R_tree_never_shades_itself, R_mirror_light): the cast shade that a
		/// sun-fed thing at this cell reads for its light, 0..1: the static cast shade (walls, rock, the mountain band,
		/// crowns, standing casters, tents), a Solar Mirror's light cutting it first, the thing's own crown left out. 0
		/// under a roof (vanilla already gives a roofed cell no sky light), off a directional sun, and before the first
		/// recompute. Moving shade and worn parasols pass in a moment and are left out. `cause`: the cell's cause word.</summary>
		public float LightShadeAt(IntVec3 cell, Thing self, out string cause)
		{
			cause = null;
			if (!Ready(cell) || !directional || !SunHeatActive || castNoCrowns == null)
			{
				return 0f;
			}
			int i = map.cellIndices.CellToIndex(cell);
			if (roofShade[i] > 0f)
			{
				return 0f;
			}
			int k = canopyOwner != null ? canopyOwner[i] : -1;
			bool own = self is Plant p && k >= 0 && k < canopyTrees.Count && canopyTrees[k] == p;
			float s = RM_LightShare.ShadeForSelf(castShade[i], castNoCrowns[i], own);
			if (anyLight)
			{
				s = RM_SunHeatMath.ShadeWithLight(s, lightLayer[i]);
			}
			if (gearShade != null && gearShade[i] > s)
			{
				s = gearShade[i];
			}
			if (s > 0f)
			{
				cause = own ? (mountainBand != null && mountainBand[i] >= s ? "mountain shade" : "lee") : ShadeCauseAt(cell);
			}
			return s;
		}

		/// <summary>The mountain layer (R_mountain_layer): rebuilt only when a mountain roof changed, the sun moved, or
		/// its rows changed; never per tick. Off, or no directional sun: no band.</summary>
		private void RebuildMountainBand(int width, int height)
		{
			int n = width * height;
			if (!RM_CreatureBehaviorsSettings.mountainShadeEnabled || !directional)
			{
				mountainBand = null;
				mountainBandCells = 0;
				mountainKey = null;
				return;
			}
			float steepness = RM_CreatureBehaviorsSettings.mountainShadeSteepness;
			float peak = RM_CreatureBehaviorsSettings.mountainShadePeak;
			string key = sunShadowDir.x.ToString("R") + "|" + sunShadowDir.y.ToString("R") + "|" + sunLengthPerHeight.ToString("R")
				+ "|" + steepness.ToString("R") + "|" + peak.ToString("R") + "|" + n;
			if (!mountainRoofChanged && mountainBand != null && key == mountainKey)
			{
				return;
			}
			if (mountainBand == null || mountainBand.Length != n)
			{
				mountainBand = new float[n];
				mountainHeights = new float[n];
				mountainMass = new bool[n];
			}
			RoofGrid rg = map.roofGrid;
			for (int i = 0; i < n; i++)
			{
				mountainMass[i] = IsMountainRoof(rg.RoofAt(i));
			}
			RM_MountainShade.Heights(mountainMass, width, height, steepness, peak, mountainHeights);
			mountainBandCells = RM_MountainShade.CastBand(mountainHeights, mountainMass, width, height,
				sunShadowDir.x, sunShadowDir.y, sunLengthPerHeight, ShadowTipShade, mountainBand);
			mountainRoofChanged = false;
			mountainKey = key;
		}

		private bool Ready(IntVec3 cell)
		{
			return RM_CreatureBehaviorsSettings.shadeGridEnabled && roofShade != null && cell.InBounds(map);
		}

		private static int SettingsKey()
		{
			unchecked
			{
				int h = 17;
				h = h * 31 + (RM_CreatureBehaviorsSettings.sunHeatEnabled ? 1 : 0);
				h = h * 31 + (RM_CreatureBehaviorsSettings.directionalShadeEnabled ? 1 : 0);
				h = h * 31 + (RM_CreatureBehaviorsSettings.mountainShadeEnabled ? 1 : 0);
				h = h * 31 + (RM_CreatureBehaviorsSettings.shadeTakesLightEnabled ? 1 : 0);
				h = h * 31 + (RM_CreatureBehaviorsSettings.treeCanopyShadeEnabled ? 1 : 0);
				h = h * 31 + (RM_CreatureBehaviorsSettings.shapedShadeEnabled ? 1 : 0);
				h = h * 31 + (RM_CreatureBehaviorsSettings.sandGlareEnabled ? 1 : 0);
				h = h * 31 + (RM_CreatureBehaviorsSettings.sunPathingEnabled ? 1 : 0);
				h = h * 31 + (RM_CreatureBehaviorsSettings.parasolShadeEnabled ? 1 : 0);
				h = h * 31 + (RM_CreatureBehaviorsSettings.shadeTentEnabled ? 1 : 0);
				h = h * 31 + (RM_CreatureBehaviorsSettings.sunShieldEnabled ? 1 : 0);
				h = h * 31 + RM_CreatureBehaviorsSettings.mountainShadeSteepness.GetHashCode();
				h = h * 31 + RM_CreatureBehaviorsSettings.mountainShadePeak.GetHashCode();
				h = h * 31 + RM_CreatureBehaviorsSettings.canopyShadeStrength.GetHashCode();
				h = h * 31 + RM_CreatureBehaviorsSettings.sandGlareStrength.GetHashCode();
				h = h * 31 + RM_CreatureBehaviorsSettings.sunPathCostMultiplier.GetHashCode();
				return h;
			}
		}

		private void BeginSpreadRecompute()
		{
			int n = map.cellIndices.NumGridCells;
			if (workRoofShade == null || workRoofShade.Length != n)
			{
				workRoofShade = new float[n];
				workCastShade = new float[n];
				workCanopyShade = new float[n];
				workCanopyOwner = new int[n];
			}
			recomputeRequested = false;
			lastSettingsKey = SettingsKey();
			System.Array.Clear(workCastShade, 0, n);
			System.Array.Clear(workCanopyShade, 0, n);
			for (int k = 0; k < n; k++)
			{
				workCanopyOwner[k] = -1;
			}
			workCanopyTrees.Clear();
			workRenderedCrowns.Clear();
			workTintCrowns.Clear();
			workDrawnSolids.Clear();
			ResolveSun();
			ClearShapes(ref workShapeTexels, ref workShapesThrown);
			workShaped = ShapedShade;
			spreadSlice = 0;
			spreadActive = true;
		}

		private void StepSpreadRecompute()
		{
			int n = map.cellIndices.NumGridCells;
			int width = map.Size.x;
			int height = map.Size.z;
			RM_ShadeSweepKernel.SliceRange(n, spreadSlice, RM_ShadeSweepKernel.DefaultSlices, out int start, out int end);
			for (int i = start; i < end; i++)
			{
				IntVec3 cell = map.cellIndices.IndexToCell(i);
				RoofDef roof = map.roofGrid.RoofAt(cell);
				workRoofShade[i] = roof != null ? 1f : 0f;
				float h = CasterHeight(cell, out Plant tree, out float solidHeight);
				if (directional)
				{
					if (h > 0f)
					{
						float len = RM_SunHeatMath.ShadowLength(h, sunLengthPerHeight, MaxCastCells);
						RM_SunHeatMath.CastInto(workCastShade, width, height, cell.x, cell.z,
							sunShadowDir.x, sunShadowDir.y, len, ShadowTipShade);
						if (solidHeight > 0f)
						{
							if (solidHeight != h)
							{
								len = RM_SunHeatMath.ShadowLength(solidHeight, sunLengthPerHeight, MaxCastCells);
							}
							workDrawnSolids.Add(new RM_DrawnCaster(cell.x, cell.z, len, 1f));
						}
					}
				}
				else if (roof == null)
				{
					workCastShade[i] = Mathf.Max(workCastShade[i], RingShadeAt(cell));
				}
				if (tree != null)
				{
					if (ShapedShade)
					{
						ThrowPlant(tree, width, height, workShapeTexels, workCanopyOwner, workCanopyTrees, ref workShapesThrown);
					}
					else
					{
						CastCrownInto(tree, width, height, workCanopyShade, workCanopyOwner, workCanopyTrees, workRenderedCrowns);
					}
				}
			}
			spreadSlice++;
			if (spreadSlice < RM_ShadeSweepKernel.DefaultSlices)
			{
				return;
			}
			spreadActive = false;
			if (roofShade == null || roofShade.Length != n)
			{
				roofShade = new float[n];
				castShade = new float[n];
				canopyShade = new float[n];
				canopyOwner = new int[n];
				gearShade = new float[n];
				parasolShade = new float[n];
				parasolTouched.Clear();
			}
			// Swap the completed staging buffers into the live arrays atomically before merging layers.
			float[] tr = roofShade; roofShade = workRoofShade; workRoofShade = tr;
			float[] tc = castShade; castShade = workCastShade; workCastShade = tc;
			float[] tcan = canopyShade; canopyShade = workCanopyShade; workCanopyShade = tcan;
			int[] tow = canopyOwner; canopyOwner = workCanopyOwner; workCanopyOwner = tow;
			byte[] tsh = shapeTexels; shapeTexels = workShapeTexels; workShapeTexels = tsh;
			shapesThrown = workShapesThrown;
			canopyTrees.Clear();
			canopyTrees.AddRange(workCanopyTrees);
			workCanopyTrees.Clear();
			renderedCrowns.Clear();
			renderedCrowns.AddRange(workRenderedCrowns);
			workRenderedCrowns.Clear();
			tintCrowns.Clear();
			tintCrowns.AddRange(workTintCrowns);
			workTintCrowns.Clear();
			drawnSolids.Clear();
			drawnSolids.AddRange(workDrawnSolids);
			workDrawnSolids.Clear();
			// A slice may have scanned a tree before it despawned. Keep the pending request's deadline.
			if (!plantRecomputeRequested)
			{
				lastRecomputeTick = Find.TickManager?.TicksGame ?? 0;
			}
			FinishRecompute(width, height, n);
		}

		public void Recompute()
		{
			spreadActive = false;
			int n = map.cellIndices.NumGridCells;
			if (roofShade == null || roofShade.Length != n)
			{
				roofShade = new float[n];
				castShade = new float[n];
				canopyShade = new float[n];
				canopyOwner = new int[n];
				gearShade = new float[n];
				parasolShade = new float[n];
				parasolTouched.Clear();
			}
			recomputeRequested = false;
			plantRecomputeRequested = false;
			lastSettingsKey = SettingsKey();
			lastRecomputeTick = Find.TickManager?.TicksGame ?? 0;
			System.Array.Clear(castShade, 0, n);
			System.Array.Clear(canopyShade, 0, n);
			for (int k = 0; k < n; k++)
			{
				canopyOwner[k] = -1;
			}
			canopyTrees.Clear();
			renderedCrowns.Clear();
			tintCrowns.Clear();
			drawnSolids.Clear();
			ResolveSun();
			int width = map.Size.x;
			int height = map.Size.z;
			masksOwed = !RM_SilhouetteMasks.CanRead;
			ClearShapes(ref shapeTexels, ref shapesThrown);
			foreach (IntVec3 cell in map.AllCells)
			{
				int i = map.cellIndices.CellToIndex(cell);
				RoofDef roof = map.roofGrid.RoofAt(cell);
				roofShade[i] = roof != null ? 1f : 0f;
				float h = CasterHeight(cell, out Plant tree, out float solidHeight);
				if (directional)
				{
					if (h > 0f)
					{
						float len = RM_SunHeatMath.ShadowLength(h, sunLengthPerHeight, MaxCastCells);
						RM_SunHeatMath.CastInto(castShade, width, height, cell.x, cell.z,
							sunShadowDir.x, sunShadowDir.y, len, ShadowTipShade);
						if (solidHeight > 0f)
						{
							if (solidHeight != h)
							{
								len = RM_SunHeatMath.ShadowLength(solidHeight, sunLengthPerHeight, MaxCastCells);
							}
							drawnSolids.Add(new RM_DrawnCaster(cell.x, cell.z, len, 1f));
						}
					}
				}
				else if (roof == null)
				{
					castShade[i] = Mathf.Max(castShade[i], RingShadeAt(cell));
				}
				if (tree != null)
				{
					if (ShapedShade)
					{
						ThrowPlant(tree, width, height, shapeTexels, canopyOwner, canopyTrees, ref shapesThrown);
					}
					else
					{
						CastCrownOf(tree, width, height);
					}
				}
			}
			FinishRecompute(width, height, n);
		}

		private int printedShapes;

		/// <summary>Plants' shapes are thrown and RM_ShadeOverlay draws them (its shapesOn).</summary>
		private bool PlantShapesDrawn => ShapedShade && RM_CreatureBehaviorsSettings.shadeGridEnabled && RM_CreatureBehaviorsSettings.treeCanopyShadeEnabled
			&& RM_CreatureBehaviorsSettings.canopyShadeStrength > 0f && (RM_CreatureBehaviorsSettings.renderedCrownShadows || DrawsRealShade);

		/// <summary>The same for standing pieces.</summary>
		private bool GearShapesDrawn => ShapedShade && RM_CreatureBehaviorsSettings.shadeGridEnabled && DrawsRealShade;

		/// <summary>This thing's shadow is drawn as its own shape, so the game's box shadow is not printed under it.</summary>
		public static bool ThrowsShape(Thing t)
		{
			bool plant = t is Plant;
			if (t?.Map == null || !(plant ? IsShadeTree(t.def) : t.def.HasComp(typeof(RM_CompShadeGear))))
			{
				return false;
			}
			RM_MapComponent_ShadeGrid g = For(t.Map);
			return g != null && (plant ? g.PlantShapesDrawn
				: g.GearShapesDrawn && RM_ShadeGear.DepthOf(t, t.def.GetCompProperties<RM_CompProperties_ShadeGear>()) > 0f);
		}

		private void FinishRecompute(int width, int height, int n)
		{
			// The mountain's band joins the cast layer by max (R_mountain_layer), before the crowns, so castNoCrowns holds
			// every cast shade but the crowns'.
			RebuildMountainBand(width, height);
			if (castNoCrowns == null || castNoCrowns.Length != n)
			{
				castNoCrowns = new float[n];
			}
			for (int k = 0; k < n; k++)
			{
				if (mountainBand != null && mountainBand[k] > castShade[k])
				{
					castShade[k] = mountainBand[k];
				}
				castNoCrowns[k] = castShade[k];
			}
			if (shapesThrown > 0)
			{
				RM_SilhouetteShade.CellMeans(shapeTexels, width * RM_SunHeatMath.DrawnTexelsPerCell, RM_SunHeatMath.DrawnTexelsPerCell,
					canopyShade, width, height);
			}
			// The crowns join the cast layer by max: every shade consumer, the exposure and the overlay read them.
			for (int k = 0; k < n; k++)
			{
				if (canopyShade[k] > castShade[k])
				{
					castShade[k] = canopyShade[k];
				}
			}
			BuildGearLayer();
			RefreshParasolLayer();
			RefreshMovingShade(true);
			BuildLightLayer();
			RebuildHeatLayers();
			gridVersion++;
			// STILLSAND_MIRAGE_CONDITION_1: hold or end the mirage to match the sun.
			RM_Mirage.Sync(map, this);
		}

		/// <summary>TREE_SHADE_BUILD_CROWNS_ON_STILTS §2: one tree's crown disc into canopyShade, down-sun by
		/// min(MaxCastCells, crown height × cot E) along the same vector as every shadow; with no sun vector the disc
		/// lies under the crown (the ring path's maps, for the shade-seeking animals). Off in settings: none.</summary>
		private void CastCrownOf(Plant tree, int width, int height)
		{
			if (!RM_CreatureBehaviorsSettings.treeCanopyShadeEnabled)
			{
				return;
			}
			float s = DrawnSizeNow(tree);
			float r = RM_TreeCrown.Radius(s, RM_TreeCrownExtension.RadiusFactorOf(tree.def));
			float hc = RM_TreeCrown.Height(s, RM_TreeCrownExtension.HeightFactorOf(tree.def));
			float o = RM_SunHeatMath.CrownOpacity(RM_TreeCrownExtension.OpacityOf(tree.def), tree.LeaflessNow,
				RM_TreeCrown.LeaflessFactor, RM_CreatureBehaviorsSettings.canopyShadeStrength);
			if (o <= 0f)
			{
				return;
			}
			int id = canopyTrees.Count;
			canopyTrees.Add(tree);
			float cot = directional ? sunLengthPerHeight : 0f;
			RM_SunHeatMath.CastCrown(canopyShade, width, height, tree.Position.x, tree.Position.z, r, hc,
				sunShadowDir.x, sunShadowDir.y, cot, MaxCastCells, o, canopyOwner, id);
			RM_SunHeatMath.CrownShadowQuad(tree.Position.x, tree.Position.z, r, hc, sunShadowDir.x, sunShadowDir.y,
				cot, MaxCastCells, out float sx, out float sz, out float half);
			if (RM_SunHeatMath.DrawsCrownShadow(RM_CreatureBehaviorsSettings.treeCanopyShadeEnabled, directional,
				RM_TreeCrownExtension.RenderedShadowOf(tree.def), o))
			{
				renderedCrowns.Add(new RM_RenderedCrown(sx, sz, half, o));
			}
			else
			{
				tintCrowns.Add(new RM_RenderedCrown(sx, sz, half, o));
			}
		}

		private void CastCrownInto(Plant tree, int width, int height, float[] dstCanopy, int[] dstOwner,
			List<Plant> dstTrees, List<RM_RenderedCrown> dstRendered)
		{
			if (!RM_CreatureBehaviorsSettings.treeCanopyShadeEnabled)
			{
				return;
			}
			float s = DrawnSizeNow(tree);
			float r = RM_TreeCrown.Radius(s, RM_TreeCrownExtension.RadiusFactorOf(tree.def));
			float hc = RM_TreeCrown.Height(s, RM_TreeCrownExtension.HeightFactorOf(tree.def));
			float o = RM_SunHeatMath.CrownOpacity(RM_TreeCrownExtension.OpacityOf(tree.def), tree.LeaflessNow,
				RM_TreeCrown.LeaflessFactor, RM_CreatureBehaviorsSettings.canopyShadeStrength);
			if (o <= 0f)
			{
				return;
			}
			int id = dstTrees.Count;
			dstTrees.Add(tree);
			float cot = directional ? sunLengthPerHeight : 0f;
			RM_SunHeatMath.CastCrown(dstCanopy, width, height, tree.Position.x, tree.Position.z, r, hc,
				sunShadowDir.x, sunShadowDir.y, cot, MaxCastCells, o, dstOwner, id);
			RM_SunHeatMath.CrownShadowQuad(tree.Position.x, tree.Position.z, r, hc, sunShadowDir.x, sunShadowDir.y,
				cot, MaxCastCells, out float sx, out float sz, out float half);
			if (RM_SunHeatMath.DrawsCrownShadow(RM_CreatureBehaviorsSettings.treeCanopyShadeEnabled, directional,
				RM_TreeCrownExtension.RenderedShadowOf(tree.def), o))
			{
				dstRendered.Add(new RM_RenderedCrown(sx, sz, half, o));
			}
			else
			{
				workTintCrowns.Add(new RM_RenderedCrown(sx, sz, half, o));
			}
		}

		/// <summary>SOLAR_MIRRORS_MOD_DESIGN_1 §2.3: zero the buffer and let
		/// each source add its light.</summary>
		private void BuildLightLayer()
		{
			int n = map.cellIndices.NumGridCells;
			if (lightSources.Count == 0)
			{
				anyLight = false;
				return;
			}
			if (lightLayer == null || lightLayer.Length != n)
			{
				lightLayer = new float[n];
			}
			else
			{
				// Always: a source that returned false (e.g. its setting toggled
				// off) leaves anyLight false over a buffer it filled earlier.
				System.Array.Clear(lightLayer, 0, n);
			}
			bool lit = false;
			for (int k = 0; k < lightSources.Count; k++)
			{
				lit |= lightSources[k].AddLight(lightLayer);
			}
			anyLight = lit;
		}

		/// <summary>SHADE_GEAR_FAMILY_1: tent footprints and standing lees, at
		/// their depth (the same at every sun elevation).</summary>
		private void BuildGearLayer()
		{
			System.Array.Clear(gearShade, 0, gearShade.Length);
			drawnGearLee.Clear();
			drawnGearRects.Clear();
			if (gearLeeShade == null || gearLeeShade.Length != gearShade.Length)
			{
				gearLeeShade = new float[gearShade.Length];
			}
			else
			{
				System.Array.Clear(gearLeeShade, 0, gearLeeShade.Length);
			}
			gearShapesThrown = 0;
			if (gearThings.Count == 0)
			{
				return;
			}
			int width = map.Size.x;
			int height = map.Size.z;
			bool shaped = ShapedShade;
			if (shaped)
			{
				const int tpc = RM_SunHeatMath.DrawnTexelsPerCell;
				ClearShapes(ref gearTexels, ref gearShapesThrown);
				ThrowGear(width, height, false);
				RM_SilhouetteShade.CellMeans(gearTexels, width * tpc, tpc, gearLeeShade, width, height);
				if (ThrowGear(width, height, true))
				{
					RM_SilhouetteShade.CellMeans(gearTexels, width * tpc, tpc, gearShade, width, height);
				}
			}
			List<Thing> gone = null;
			foreach (Thing t in gearThings)
			{
				if (t == null || !t.Spawned || t.Map != map)
				{
					(gone ??= new List<Thing>()).Add(t);
					continue;
				}
				RM_CompProperties_ShadeGear p = t.def.GetCompProperties<RM_CompProperties_ShadeGear>();
				float depth = RM_ShadeGear.DepthOf(t, p);
				if (depth <= 0f || shaped)
				{
					continue;	// shaped: ThrowGear laid it
				}
				CellRect r = t.OccupiedRect();
				if (p.mode == RM_ShadeGearMode.footprint)
				{
					RM_SunHeatMath.FillRect(gearShade, width, height, r.minX, r.minZ, r.maxX, r.maxZ, depth);
					drawnGearRects.Add(new RM_DrawnRect(r.minX, r.minZ, r.maxX, r.maxZ, depth));
					continue;
				}
				// lee: along the sun when there is one, else away from the
				// panel's face (its rotation is the way the face looks).
				float dx, dz, len;
				if (directional)
				{
					dx = sunShadowDir.x;
					dz = sunShadowDir.y;
					len = RM_SunHeatMath.ShadowLength(p.leeHeight, sunLengthPerHeight, MaxCastCells);
				}
				else
				{
					IntVec3 away = t.Rotation.Opposite.FacingCell;
					dx = away.x;
					dz = away.z;
					len = p.fallbackLeeCells;
				}
				// At least one cell of lee, however high the sun: a panel you
				// stand behind always has a behind.
				len = Mathf.Max(len, 1f);
				foreach (IntVec3 c in r)
				{
					RM_SunHeatMath.CastInto(gearLeeShade, width, height, c.x, c.z, dx, dz, len, ShadowTipShade, depth);
					drawnGearLee.Add(new RM_DrawnCaster(c.x, c.z, len, depth));
				}
			}
			for (int i = 0; i < gearShade.Length; i++)
			{
				if (gearLeeShade[i] > gearShade[i])
				{
					gearShade[i] = gearLeeShade[i];
				}
			}
			if (gone != null)
			{
				foreach (Thing t in gone)
				{
					gearThings.Remove(t);
				}
			}
		}

		/// <summary>SHADE_GEAR_FAMILY_1: each parasol also shades, weakly, the
		/// one cell its shadow falls on (along the sun, else the way its
		/// wearer faces). The wearer's own cover is read live in ExposureFor.</summary>
		private void RefreshParasolLayer()
		{
			if (parasolShade == null)
			{
				return;
			}
			parasolWearers.Clear();
			if (!RM_CreatureBehaviorsSettings.shadeGridEnabled || !RM_CreatureBehaviorsSettings.parasolShadeEnabled)
			{
				StampParasols();
				return;
			}
			IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
			for (int k = 0; k < pawns.Count; k++)
			{
				Pawn pawn = pawns[k];
				if (pawn.apparel == null)
				{
					continue;
				}
				float cover = RM_ShadeGear.WornCover(pawn, out Apparel best);
				if (cover <= 0f || best == null)
				{
					continue;
				}
				parasolWearers.Add(new RM_ParasolWearer(pawn, cover, best.def.GetCompProperties<RM_CompProperties_ShadeGear>().adjacentFactor));
			}
			StampParasols();
		}

		/// <summary>Lays each known wearer's shade on the next cell down-sun of where the wearer stands now.</summary>
		private void StampParasols()
		{
			if (parasolShade == null)
			{
				return;
			}
			for (int k = 0; k < parasolTouched.Count; k++)
			{
				parasolShade[parasolTouched[k]] = 0f;
			}
			parasolTouched.Clear();
			for (int k = 0; k < parasolWearers.Count; k++)
			{
				RM_ParasolWearer w = parasolWearers[k];
				Pawn pawn = w.pawn;
				if (pawn == null || !pawn.Spawned || pawn.Map != map)
				{
					continue;
				}
				if (w.positionAtRefresh != pawn.Position)
				{
					parasolWearers[k] = new RM_ParasolWearer(pawn, w.cover, w.adjacentFactor);
				}
				float adj = w.cover * w.adjacentFactor;
				float dx, dz;
				if (directional)
				{
					dx = sunShadowDir.x;
					dz = sunShadowDir.y;
				}
				else
				{
					IntVec3 f = pawn.Rotation.FacingCell;
					dx = f.x;
					dz = f.z;
				}
				if (!RM_SunHeatMath.AdjacentShadowCell(pawn.Position.x, pawn.Position.z, dx, dz, out int ax, out int az))
				{
					continue;
				}
				IntVec3 cell = new IntVec3(ax, 0, az);
				if (!cell.InBounds(map))
				{
					continue;
				}
				int i = map.cellIndices.CellToIndex(cell);
				if (adj > parasolShade[i])
				{
					if (parasolShade[i] == 0f)
					{
						parasolTouched.Add(i);
					}
					parasolShade[i] = adj;
				}
			}
		}

		/// <summary>Picks this map's sun for this recompute (DIRECT_SUN_UNIFY_GEOMETRY_ALONE_DECIDES spec 1-2, DS7).
		/// The sun is fixed when the planet's PlanetGeometryDef says time of day = location
		/// (RM_PlanetSunGeometry.FixedSun), or when this map pins its sky. A world with a day/night cycle has no
		/// fixed sun, so no Direct Sun. E is the tile's arc to the substellar point under one clamp [0, 90] on every
		/// map; shadows fall away from the sun, height / tan E cells long. With no sun above the horizon, the legacy
		/// ring shade serves the creature shade consumers.</summary>
		private void ResolveSun()
		{
			sunResolved = true;
			directional = false;
			sunFixed = false;
			sunElevationDeg = float.NaN;
			RM_MapComponent_PinnedSun pin = RM_MapComponent_PinnedSun.For(map);
			bool pinned = pin != null && pin.IsActive;
			if (!RM_PlanetSunGeometry.FixedSun && !pinned)
			{
				return;
			}
			// The pinned sky's own substellar point is only the fallback when no PlanetGeometryDef is loaded.
			float fbLat = pinned ? pin.Extension.substellarLatitude : 0f;
			float fbLon = pinned ? pin.Extension.substellarLongitude : 0f;
			if (!RM_PlanetSunGeometry.TrySunAt(map.Tile, fbLat, fbLon, out float rawElev, out float bearingDeg))
			{
				return;
			}
			sunFixed = true;
			sunElevationDeg = RM_SunHeatMath.ClampElevation(rawElev);
			if (!RM_CreatureBehaviorsSettings.directionalShadeEnabled || !(sunElevationDeg > 0f))
			{
				return;
			}
			float b = bearingDeg * Mathf.Deg2Rad;
			sunShadowDir = new Vector2(-Mathf.Sin(b), -Mathf.Cos(b));
			sunLengthPerHeight = RM_SunHeatMath.ShadowLengthPerHeight(sunElevationDeg);
			directional = true;
		}

		private void RebuildHeatLayers()
		{
			if (!SunHeatActive)
			{
				exposure = null;
				glareFloor = null;
				RetireCustomizer();
				return;
			}
			int n = castShade.Length;
			if (exposure == null || exposure.Length != n)
			{
				exposure = new float[n];
			}
			BuildGlareLayer();
			bool wantPath = RM_CreatureBehaviorsSettings.sunPathingEnabled;
			NativeArray<ushort> cost = default;
			if (wantPath)
			{
				cost = new NativeArray<ushort>(n, Allocator.Persistent);
			}
			float pathStrength = RM_CreatureBehaviorsSettings.sunPathCostMultiplier;
			for (int i = 0; i < n; i++)
			{
				// outdoors=true here: the enclosed-room test is live in ExposureAt.
				// Light cuts roof/cast shade only, then gear covers (as in ShadeAt):
				// a tent in a beam still shades. No light: identical to before.
				float ex = RM_SunHeatMath.Exposure(true, roofShade[i], castShade[i]);
				if (anyLight)
				{
					ex = RM_SunHeatMath.WithLight(ex, lightLayer[i]);
				}
				ex = RM_SunHeatMath.WithCover(ex, gearShade[i]);
				if (glareFloor != null)
				{
					ex = RM_SunHeatMath.WithGlareFloor(ex, glareFloor[i]);
				}
				exposure[i] = ex;
				if (wantPath)
				{
					cost[i] = RM_SunHeatMath.PathCost(ex, RM_DirectSun.SunPathCostPerCell, pathStrength);
				}
			}
			RetireCustomizer();
			if (wantPath)
			{
				// A NEW customizer object each rebuild, never the old array
				// rewritten in place: path grid jobs read the array on worker
				// threads, and PathFinder keys its cached cost grids on the
				// customizer's identity, so a fresh object is what makes the
				// new costs take effect at all.
				pathCustomizer = new RM_SunPathCustomizer(cost);
			}
		}

		/// <summary>The sand glare floor on every cell of natural sand (TerrainDef categoryType Sand, not a
		/// constructed floor), on any map under Direct Sun (owner card 2026-10-19, D5: "Any natural sand under the
		/// sun"). Null when the setting is off.</summary>
		private void BuildGlareLayer()
		{
			float floor = RM_DirectSun.SandGlareExposureFloor * RM_CreatureBehaviorsSettings.sandGlareStrength;
			if (!RM_CreatureBehaviorsSettings.sandGlareEnabled || floor <= 0f)
			{
				glareFloor = null;
				return;
			}
			floor = Mathf.Clamp01(floor);
			int n = map.cellIndices.NumGridCells;
			if (glareFloor == null || glareFloor.Length != n)
			{
				glareFloor = new float[n];
			}
			TerrainGrid tg = map.terrainGrid;
			for (int i = 0; i < n; i++)
			{
				TerrainDef t = tg.TerrainAt(i);
				glareFloor[i] = t != null && t.categoryType == TerrainDef.TerrainCategoryType.Sand && !t.IsFloor ? floor : 0f;
			}
		}

		/// <summary>Old customizers are disposed RetireAfterTicks GAME TICKS
		/// later (MapComponentTick), never at once and never "one rebuild
		/// later": a queued path request may still hold one, and its Burst
		/// grid job reads the array on a worker thread until the next tick's
		/// PathFinderTick completes it. Two rebuilds in one tick (a direct
		/// Recompute from Solar Mirrors/LongShade plus our own) used to free
		/// an array mid-job and crash the game natively (STILLSAND_NATIVE_CRASH_1).</summary>
		private void RetireCustomizer()
		{
			int now = Find.TickManager?.TicksGame ?? 0;
			if (pathCustomizer != null)
			{
				retiredCustomizers.Retire(pathCustomizer, now);
				pathCustomizer = null;
			}
			// the grids composed on that customizer go the same way: requests of the last tick may still read them
			foreach (RM_SunPathCustomizer composed in composedCustomizers.Values)
			{
				retiredCustomizers.Retire(composed, now);
			}
			composedCustomizers.Clear();
		}

		/// <summary>Shadow height of whatever stands in this cell, 0 if none
		/// (staticSunShadowHeight scale — a rock or wall is 1.0). `tree`: the shade tree standing here (the tallest), or
		/// null; its strip is its crown height at its growth.</summary>
		private float CasterHeight(IntVec3 cell, out Plant tree, out float solidHeight)
		{
			float best = 0f;
			solidHeight = 0f;
			tree = null;
			float bestTree = 0f;
			List<Thing> thingList = cell.GetThingList(map);
			for (int i = 0; i < thingList.Count; i++)
			{
				Thing thing = thingList[i];
				if (thing is Building)
				{
					if (thing.def.HasComp(typeof(RM_CompShadeGear)))
					{
						continue; // shade gear casts through BuildGearLayer, by heat kind
					}
					float h = thing.def.staticSunShadowHeight;
					if (thing.def.fillPercent >= ShadeCastingFillPercentThreshold)
					{
						h = Mathf.Max(h, thing.def.fillPercent);
					}
					best = Mathf.Max(best, h);
					solidHeight = Mathf.Max(solidHeight, h);
				}
				else if (thing is Plant plant && IsShadeTree(plant.def))
				{
					float h = RM_TreeCrown.Height(DrawnSizeNow(plant), RM_TreeCrownExtension.HeightFactorOf(plant.def));
					if (!ShapedShade)
					{
						best = Mathf.Max(best, h);	// the shape has its own trunk
					}
					if (h > bestTree)
					{
						bestTree = h;
						tree = plant;
					}
				}
			}
			return best;
		}

		/// <summary>His walk of 2026-12-24: shade in the shape of the thing that throws it: the setting is on and this map has
		/// a sun to throw it. Without a sun direction the old disc and ring serve the shade-seeking animals.</summary>
		public bool ShapedShade => directional && RM_CreatureBehaviorsSettings.shapedShadeEnabled;

		/// <summary>The shapes' texels (row 0 = south, DrawnTexelsPerCell a cell), or null when nothing throws one: the drawer
		/// draws exactly these, and a cell's shade is their mean.</summary>
		public byte[] ShapeTexels => shapesThrown > 0 && ShapedShade ? shapeTexels : null;

		public byte[] GearTexels => gearShapesThrown > 0 && ShapedShade ? gearTexels : null;

		public int ShapesThrown => shapesThrown + gearShapesThrown;

		/// <summary>A living giant's shadow: the picture of its body, laid down-sun from its feet. It stands castShadeHeight tall,
		/// and never less than its picture is high.</summary>
		public bool TryMovingShape(Thing t, float castHeight, float castDepth, out RM_SilCast c)
		{
			c = default(RM_SilCast);
			if (!ShapedShade || !RM_SilhouetteMasks.CanRead || !(t is Pawn p) || !RM_SilhouetteMasks.TryPawn(p, out c))
			{
				return false;
			}
			float tall = (c.mask.v1 - c.mask.v0) * c.sizeZ;
			RM_SilhouetteShade.Shear(sunShadowDir.x, sunShadowDir.y, sunLengthPerHeight, tall, Mathf.Max(1f, castHeight / Mathf.Max(0.1f, tall)),
				RM_SilhouetteShade.DepthPerPicture, MaxCastCells, out c.kx, out c.kz, out c.flown);
			c.depth = castDepth;
			c.tip = RM_SilhouetteShade.TipShade;
			return true;
		}

		private byte[] movingTexels;
		private float[] movingCells;

		private bool CastMovingShape(Thing t, RM_MovingCasterInfo info, float[] grid, int w, int h, out int minX, out int minZ, out int maxX, out int maxZ)
		{
			minX = minZ = maxX = maxZ = 0;
			if (!TryMovingShape(t, info.height, info.depth, out RM_SilCast c))
			{
				return false;
			}
			float tall = (c.mask.v1 - c.mask.v0) * c.sizeZ, baseZ = c.quadZ + c.mask.v0 * c.sizeZ;
			minX = Mathf.FloorToInt(c.quadX + Mathf.Min(0f, c.kx * tall)) - 1;
			maxX = Mathf.CeilToInt(c.quadX + c.sizeX + Mathf.Max(0f, c.kx * tall)) + 1;
			minZ = Mathf.FloorToInt(baseZ + Mathf.Min(0f, c.kz * tall)) - 1;
			maxZ = Mathf.CeilToInt(baseZ + Mathf.Max(0f, c.kz * tall)) + 1;
			const int tpc = RM_SunHeatMath.DrawnTexelsPerCell;
			int bw = maxX - minX + 1, bh = maxZ - minZ + 1, n = bw * bh;
			if (movingCells == null || movingCells.Length < n)
			{
				movingCells = new float[n];
				movingTexels = new byte[n * tpc * tpc];
			}
			System.Array.Clear(movingCells, 0, n);
			System.Array.Clear(movingTexels, 0, n * tpc * tpc);
			RM_SilhouetteShade.Stamp(movingTexels, bw * tpc, bh * tpc, tpc, minX, minZ, c, null);
			RM_SilhouetteShade.CellMeans(movingTexels, bw * tpc, tpc, movingCells, bw, bh);
			int ox = minX, oz = minZ;
			minX = Mathf.Max(0, minX); minZ = Mathf.Max(0, minZ); maxX = Mathf.Min(w - 1, maxX); maxZ = Mathf.Min(h - 1, maxZ);
			if (minX > maxX || minZ > maxZ)
			{
				return false;
			}
			for (int z = minZ; z <= maxZ; z++)
			{
				for (int x = minX; x <= maxX; x++)
				{
					float s = movingCells[(z - oz) * bw + x - ox];
					if (s > grid[z * w + x])
					{
						grid[z * w + x] = s;
					}
				}
			}
			return true;
		}

		private void ClearShapes(ref byte[] texels, ref int thrown)
		{
			thrown = 0;
			if (!ShapedShade)
			{
				return;
			}
			int n = map.cellIndices.NumGridCells * RM_SunHeatMath.DrawnTexelsPerCell * RM_SunHeatMath.DrawnTexelsPerCell;
			if (texels == null || texels.Length != n)
			{
				texels = new byte[n];
			}
			else
			{
				System.Array.Clear(texels, 0, n);
			}
		}

		/// <summary>One plant's shadow: its own picture, laid down-sun from its foot.</summary>
		private void ThrowPlant(Plant tree, int width, int height, byte[] texels, int[] owner, List<Plant> owners, ref int thrown)
		{
			if (!RM_CreatureBehaviorsSettings.treeCanopyShadeEnabled || !RM_SilhouetteMasks.CanRead)
			{
				return;
			}
			float o = RM_SunHeatMath.CrownOpacity(RM_TreeCrownExtension.OpacityOf(tree.def), tree.LeaflessNow,
				RM_TreeCrown.LeaflessFactor, RM_CreatureBehaviorsSettings.canopyShadeStrength);
			if (o <= 0f || !RM_SilhouetteMasks.TryPlant(tree, out RM_SilCast c))
			{
				return;
			}
			RM_SilhouetteShade.Shear(sunShadowDir.x, sunShadowDir.y, sunLengthPerHeight, (c.mask.v1 - c.mask.v0) * c.sizeZ,
				RM_TreeCrownExtension.HeightPerPictureOf(tree.def), RM_SilhouetteShade.DepthPerPicture, MaxCastCells,
				out c.kx, out c.kz, out c.flown);
			c.depth = o;
			c.tip = RM_SilhouetteShade.TipShade;
			c.id = owners.Count;
			owners.Add(tree);
			const int tpc = RM_SunHeatMath.DrawnTexelsPerCell;
			int root = RM_SilhouetteShade.CellSum(texels, width * tpc, tpc, tree.Position.x, tree.Position.z);
			if (RM_SilhouetteShade.Stamp(texels, width * tpc, height * tpc, tpc, 0, 0, c, owner) > 0)
			{
				thrown++;
			}
			// A tree never shades itself: its root cell is its own unless a neighbour's shadow lay there first, and darker.
			int now = RM_SilhouetteShade.CellSum(texels, width * tpc, tpc, tree.Position.x, tree.Position.z);
			if (now > 0 && root * 2 < now)
			{
				owner[map.cellIndices.CellToIndex(tree.Position)] = c.id;
			}
		}

		/// <summary>Every standing piece with the shade comp (bones, wrecks, masts, tents, a skull to walk into): its own
		/// picture, laid down-sun. Its picture leans over its own footprint and its top stands leeHeight tall. A piece that
		/// covers its footprint (tent, skull) also shades the ground under its picture.</summary>
		private bool ThrowGear(int width, int height, bool covers)
		{
			if (!RM_SilhouetteMasks.CanRead)
			{
				masksOwed = true;
				return false;
			}
			const int tpc = RM_SunHeatMath.DrawnTexelsPerCell;
			int before = gearShapesThrown;
			foreach (Thing t in gearThings)
			{
				if (t == null || !t.Spawned || t.Map != map)
				{
					continue;
				}
				RM_CompProperties_ShadeGear p = t.def.GetCompProperties<RM_CompProperties_ShadeGear>();
				float depth = RM_ShadeGear.DepthOf(t, p);
				if (p.mode == RM_ShadeGearMode.footprint != covers || depth <= 0f || !RM_SilhouetteMasks.TryBuilding(t, out RM_SilCast c))
				{
					continue;
				}
				// The picture of a thing with ribs holds its own gaps: shapedDepth is the darkness behind the bone itself.
				c.depth = p.shapedDepth > 0f ? p.shapedDepth : depth;
				if (covers)
				{
					// under it, and swept down-sun as far as its height throws it
					CellRect r = t.OccupiedRect();
					RM_SilhouetteShade.FitCover(ref c, sunShadowDir.x, sunShadowDir.y, r.minX, r.minZ, r.Width, r.Height);
					float reach = Mathf.Min(MaxCastCells, p.coverHeight * sunLengthPerHeight);
					int steps = Mathf.Max(3, Mathf.CeilToInt(reach / 0.5f));		// copies never more than half a cell apart
					Vector2 step = sunShadowDir.normalized * (reach / steps);
					for (int k = 0; k <= steps; k++)
					{
						RM_SilhouetteShade.Stamp(gearTexels, width * tpc, height * tpc, tpc, 0, 0, c, null);
						c.quadX += step.x; c.quadZ += step.y;
					}
					gearShapesThrown++;
					continue;
				}
				c.tip = RM_SilhouetteShade.TipShade;
				float tall = (c.mask.v1 - c.mask.v0) * c.sizeZ;
				RM_SilhouetteShade.Shear(sunShadowDir.x, sunShadowDir.y, sunLengthPerHeight, tall, p.leeHeight / Mathf.Max(0.1f, tall),
					Mathf.Clamp(t.OccupiedRect().Height / Mathf.Max(0.1f, tall), 0.3f, 1f), MaxCastCells, out c.kx, out c.kz, out c.flown);
				RM_SilhouetteShade.Stamp(gearTexels, width * tpc, height * tpc, tpc, 0, 0, c, null);
				gearShapesThrown++;
			}
			return gearShapesThrown > before;
		}

		private float RingShadeAt(IntVec3 cell)
		{
			float best = 0f;
			for (int dz = -ShadeSearchRadius; dz <= ShadeSearchRadius; dz++)
			{
				for (int dx = -ShadeSearchRadius; dx <= ShadeSearchRadius; dx++)
				{
					if (dx == 0 && dz == 0)
					{
						continue;
					}
					IntVec3 neighbor = new IntVec3(cell.x + dx, cell.y, cell.z + dz);
					if (!neighbor.InBounds(map) || !CastsShade(neighbor))
					{
						continue;
					}
					float dist = Mathf.Sqrt(dx * dx + dz * dz);
					float score = Mathf.Clamp01(1f - dist / (ShadeSearchRadius + 1));
					if (score > best)
					{
						best = score;
					}
				}
			}
			return best;
		}

		private bool CastsShade(IntVec3 cell)
		{
			List<Thing> thingList = cell.GetThingList(map);
			for (int i = 0; i < thingList.Count; i++)
			{
				Thing thing = thingList[i];
				if (thing is Building && thing.def.fillPercent >= ShadeCastingFillPercentThreshold
					&& !thing.def.HasComp(typeof(RM_CompShadeGear)))
				{
					return true;
				}
				if (thing is Plant plant && IsShadeTree(plant.def))
				{
					return true;
				}
			}
			return false;
		}
	}

	/// <summary>
	/// SOLAR_HEAT_EXPOSURE_1 §4. The per-map sun path-cost grid, in the shape
	/// vanilla's path finder already accepts: PathRequest.IPathGridCustomizer
	/// (decompiled 1.6: PathFinderMapData.ParameterizeGridJob hands
	/// GetOffsetGrid() to the grid job, and PathGridJob adds custom[index] to
	/// each cell's cost; ≥ 10000 would make it impassable, which sun cost never
	/// reaches). Same shape as vanilla's UsedRectPathGridCustomizer.
	/// </summary>
	public class RM_SunPathCustomizer : PathRequest.IPathGridCustomizer, System.IDisposable
	{
		private NativeArray<ushort> grid;

		public RM_SunPathCustomizer(NativeArray<ushort> grid)
		{
			this.grid = grid;
		}

		public NativeArray<ushort> GetOffsetGrid()
		{
			return grid;
		}

		public void Dispose()
		{
			if (grid.IsCreated)
			{
				grid.Dispose();
			}
		}
	}

	/// <summary>One parasol wearer of the last parasol refresh (RIMMANDRAKE_DIRECTSUN_THIS_VERSION_DRAW_THE_REAL_SHADE_FOR).</summary>
	public struct RM_ParasolWearer
	{
		public readonly Pawn pawn;
		public readonly IntVec3 positionAtRefresh;
		public readonly float cover;
		public readonly float adjacentFactor;

		public RM_ParasolWearer(Pawn pawn, float cover, float adjacentFactor)
		{
			this.pawn = pawn;
			positionAtRefresh = pawn.Position;
			this.cover = cover;
			this.adjacentFactor = adjacentFactor;
		}
	}
}
