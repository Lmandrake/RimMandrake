using System.Collections.Generic;
using RimMandrake.FlowWorks.LiquidTypes;
using RimWorld;
using Verse;

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>LIQUID_INDUSTRY_SETPIECES_1: a kludged or repaired works may only be raised over its own ruin
	/// (or an earlier tier of itself) — industrial scale is FOUND, never built from nothing. Mod Setting
	/// industrialWorksBuildAnywhere lifts it (the public wave's switch).</summary>
	public class RM_RestoreOverExtension : DefModExtension
	{
		public List<ThingDef> over = new List<ThingDef>();
	}

	public class PlaceWorker_RM_OverRuin : PlaceWorker
	{
		public override AcceptanceReport AllowsPlacing(BuildableDef checkingDef, IntVec3 loc, Rot4 rot, Map map,
			Thing thingToIgnore = null, Thing thing = null)
		{
			if (RM_MachinerySettings.industrialWorksBuildAnywhere)
			{
				return true;
			}
			RM_RestoreOverExtension ext = (checkingDef as ThingDef)?.GetModExtension<RM_RestoreOverExtension>();
			if (ext == null || ext.over.NullOrEmpty())
			{
				return true;
			}
			bool rotatable = checkingDef is ThingDef td && td.rotatable;
			foreach (Thing t in loc.GetThingList(map))
			{
				if (ext.over.Contains(t.def) && RM_WorksFootprintMath.CanRestoreOver(
					t.Position.x, t.Position.z, t.Rotation.AsInt, loc.x, loc.z, rot.AsInt, rotatable))
				{
					return true;
				}
			}
			return new AcceptanceReport("RMFlow_MustRestoreOverRuin".Translate(ext.over[0].label));
		}
	}

	/// <summary>Dressing for a found ruin (design §4: "set-pieces stock stealable pumps and tanks feeding the
	/// tanker pillar"): on first spawn it sets a damaged pump and a part-filled tank beside itself, holding
	/// the liquid that lies nearest. Runs once per ruin (scribed), never on load.</summary>
	public class CompProperties_LiquidWorksRuin : CompProperties
	{
		public ThingDef pumpDef;
		public ThingDef tankDef;
		public List<LiquidDef> stockLiquids = new List<LiquidDef>();
		public FloatRange stockFraction = new FloatRange(0.15f, 0.5f);
		public FloatRange hitPointFraction = new FloatRange(0.25f, 0.6f);

		public CompProperties_LiquidWorksRuin()
		{
			compClass = typeof(CompLiquidWorksRuin);
		}
	}

	public class CompLiquidWorksRuin : ThingComp
	{
		private bool dressed;

		public CompProperties_LiquidWorksRuin Props => (CompProperties_LiquidWorksRuin)props;

		public override void PostExposeData()
		{
			base.PostExposeData();
			Scribe_Values.Look(ref dressed, "RM_ruinDressed", false);
		}

		public override void PostSpawnSetup(bool respawningAfterLoad)
		{
			base.PostSpawnSetup(respawningAfterLoad);
			if (respawningAfterLoad || dressed)
			{
				return;
			}
			dressed = true;
			if (!RM_MachinerySettings.liquidWorksRuinStockEnabled || parent.Faction == Faction.OfPlayer)
			{
				return;
			}
			Map map = parent.Map;
			LiquidDef liquid = NearestLiquid(map);
			if (Props.tankDef != null)
			{
				Thing tank = SpawnBeside(Props.tankDef, map);
				if (tank is Building_LiquidTank t && liquid != null)
				{
					t.TryAddLiquid(liquid, System.Math.Max(RM_Volume.UnitsPerLevel, (int)(t.Capacity * Props.stockFraction.RandomInRange)));   // at least one level
				}
			}
			if (Props.pumpDef != null)
			{
				SpawnBeside(Props.pumpDef, map);
			}
		}

		private LiquidDef NearestLiquid(Map map)
		{
			foreach (IntVec3 c in GenRadial.RadialCellsAround(parent.Position, 14f, true))
			{
				if (!c.InBounds(map))
				{
					continue;
				}
				TerrainDef terr = c.GetTerrain(map);
				foreach (LiquidDef l in Props.stockLiquids)
				{
					LiquidTerrainSuite s = l?.terrainSuite;
					if (s != null && (s.shallow == terr || s.deep == terr || s.chestDeep == terr))
					{
						return l;
					}
				}
			}
			return Props.stockLiquids.NullOrEmpty() ? null : Props.stockLiquids[0];
		}

		private Thing SpawnBeside(ThingDef def, Map map)
		{
			ThingDef stuff = def.MadeFromStuff ? GenStuff.DefaultStuffFor(def) : null;
			foreach (IntVec3 c in GenAdj.CellsAdjacent8Way(parent).InRandomOrder())
			{
				CellRect rect = GenAdj.OccupiedRect(c, Rot4.North, def.size);
				bool ok = true;
				foreach (IntVec3 r in rect)
				{
					if (!r.InBounds(map) || !r.Standable(map) || r.GetEdifice(map) != null || r.GetTerrain(map).IsWater
						|| parent.OccupiedRect().Contains(r))
					{
						ok = false;
						break;
					}
				}
				if (!ok)
				{
					continue;
				}
				Thing t = ThingMaker.MakeThing(def, stuff);
				t.HitPoints = System.Math.Max(1, (int)(t.MaxHitPoints * Props.hitPointFraction.RandomInRange));
				return GenSpawn.Spawn(t, c, map);
			}
			return null;
		}
	}

	/// <summary>Site validator for the shared set-piece scatterer (RM_GenStep_PlacedSetPieces, Environmental
	/// Hazards kit): a dry, buildable footprint of <see cref="size"/> with one of <see cref="liquids"/>' terrain
	/// within <see cref="radius"/>. Mod Setting liquidWorksRuinsEnabled off: no site is ever valid.</summary>
	public class RM_ScattererValidator_NearLiquid : ScattererValidator
	{
		public List<LiquidDef> liquids = new List<LiquidDef>();
		public bool anyLiquid;
		/// <summary>Never a site beside these, even under <see cref="anyLiquid"/> (the pumping station excludes
		/// lava: nothing pumps magma, flowworks_liquid_matrix.md).</summary>
		public List<LiquidDef> excludeLiquids = new List<LiquidDef>();
		public float radius = 10f;
		public IntVec2 size = new IntVec2(3, 3);

		public override bool Allows(IntVec3 c, Map map)
		{
			if (!RM_MachinerySettings.liquidWorksRuinsEnabled)
			{
				return false;
			}
			CellRect rect = GenAdj.OccupiedRect(c, Rot4.North, size).ExpandedBy(1);
			foreach (IntVec3 r in rect)
			{
				if (!r.InBounds(map) || !r.Standable(map) || r.GetEdifice(map) != null || r.GetTerrain(map).IsWater
					|| r.Roofed(map))
				{
					return false;
				}
			}
			foreach (IntVec3 n in GenRadial.RadialCellsAround(c, radius, true))
			{
				if (n.InBounds(map) && Matches(n.GetTerrain(map)))
				{
					return true;
				}
			}
			return false;
		}

		private bool Matches(TerrainDef terr)
		{
			if (terr == null)
			{
				return false;
			}
			foreach (LiquidDef l in anyLiquid ? DefDatabase<LiquidDef>.AllDefsListForReading : liquids)
			{
				if (l == null || excludeLiquids.Contains(l))
				{
					continue;
				}
				LiquidTerrainSuite s = l.terrainSuite;
				if (s != null && (s.shallow == terr || s.deep == terr || s.chestDeep == terr))
				{
					return true;
				}
			}
			return false;
		}
	}

	/// <summary>INDUSTRIAL_RUINS_FIX_HIDDEN_EH_DEPENDENCY + works_on_approved_footprints (FlowWorks 0.2.0):
	/// FlowWorks-native map-gen scatterer for wrecked liquid works (no Environmental Hazards dependency).</summary>
	public class GenStep_RM_LiquidWorksScatter : GenStep
	{
		public int count = 1;
		public float minSpacing = 40f;
		public float minEdgeDistPct = 0.05f;
		public ThingDef markerDef;
		public List<ScattererValidator> validators = new List<ScattererValidator>();

		public override int SeedPart => 76012041;

		public override void Generate(Map map, GenStepParams parms)
		{
			if (!RM_MachinerySettings.liquidWorksRuinsEnabled || map == null || markerDef == null || count <= 0)
			{
				return;
			}
			int edgeX = System.Math.Max(6, (int)(map.Size.x * minEdgeDistPct));
			int edgeZ = System.Math.Max(6, (int)(map.Size.z * minEdgeDistPct));
			float minSpacingSq = minSpacing * minSpacing;
			var used = new List<IntVec3>();
			for (int i = 0; i < count; i++)
			{
				if (!CellFinderLoose.TryFindRandomNotEdgeCellWith(System.Math.Max(edgeX, edgeZ), c =>
				{
					for (int u = 0; u < used.Count; u++)
					{
						if ((used[u] - c).LengthHorizontalSquared < minSpacingSq) return false;
					}
					for (int v = 0; v < validators.Count; v++)
					{
						if (validators[v] != null && !validators[v].Allows(c, map)) return false;
					}
					return true;
				}, map, out IntVec3 spot))
				{
					break;
				}
				used.Add(spot);
				GenSpawn.Spawn(ThingMaker.MakeThing(markerDef), spot, map, Rot4.North);
			}
		}

		/// <summary>Live proof readout for scene_works_rebuild_turn (FlowWorks 0.2.0 works_on_approved_footprints): every work the MAP holds
		/// (a Thing of one of the four approved works, Wrecked, Kludged or Repaired): its spawn square and turn, the footprint it occupies
		/// (its own OccupiedRect), the approved footprint for that work, its inspect name and description, and its four port squares read off
		/// that footprint (RM_PumpPortMath, as the hose reads them) with the side each port square resolves back to. Readings only: the
		/// verdicts are the scene's, in Python.
		/// -> "WORKS things=N|WORKT base=.. grade=.. x=.. z=.. rot=.. minX=.. minZ=.. w=.. h=.. specW=.. specH=.. rotatable=.. ports=px,pz,side;.. label=.. desc=.."</summary>
		public static string ProofWorksFootprint(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null) return "REFUSED: no map";
			var lines = new List<string>();
			foreach (var spec in RM_WorksFootprintMath.ApprovedSpecs)
			{
				foreach (Thing t in map.listerThings.AllThings)
				{
					if (!(t is Building) || !t.Spawned || t.def == null || !t.def.defName.StartsWith(spec.BaseName + "_", System.StringComparison.Ordinal)) continue;
					string grade = t.def.defName.Substring(spec.BaseName.Length + 1);
					if (grade != "Wrecked" && grade != "Kludged" && grade != "Repaired") continue;
					CellRect rc = t.OccupiedRect();
					var ports = new List<string>();
					for (int side = 0; side < 4; side++)
					{
						RM_PumpPortMath.PortCell(rc.minX, rc.minZ, rc.Width, rc.Height, t.Position.x, t.Position.z, side, out int px, out int pz);
						ports.Add(px + "," + pz + "," + RM_PumpPortMath.SideOfPort(rc.minX, rc.minZ, rc.Width, rc.Height, t.Position.x, t.Position.z, px, pz));
					}
					lines.Add("WORKT base=" + spec.BaseName + " grade=" + grade + " x=" + t.Position.x + " z=" + t.Position.z + " rot=" + t.Rotation.AsInt
						+ " minX=" + rc.minX + " minZ=" + rc.minZ + " w=" + rc.Width + " h=" + rc.Height
						+ " specW=" + spec.Width + " specH=" + spec.Height + " rotatable=" + (spec.Rotatable ? 1 : 0)
						+ " ports=" + string.Join(";", ports)
						+ " label=" + (t.LabelNoCount ?? "").Replace('|', '/') + " desc=" + (t.def.description ?? "").Replace('|', '/').Replace('\n', ' '));
				}
			}
			return "WORKS things=" + lines.Count + (lines.Count > 0 ? "|" + string.Join("|", lines) : "");
		}
	}
}
