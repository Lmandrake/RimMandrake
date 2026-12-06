using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using RimMandrake.FlowWorks.LiquidTypes;
using RimWorld;
using Verse;

namespace RimMandrake.FlowWorks.Machinery
{
	// pool_intake_feeds_pump (FlowWorks 0.2.0): the map side of RM_PoolIntakeMath.
	// A fixed intake placed in a deep pool or wet dug square touching standable shore, joined 8-way to pipes,
	// providing a fixed RM_FreeEndRole.Intake port on its network (RM_LiquidNet.PortsOf). Draws nothing without a working pump.
	public class Building_RM_PoolIntake : Building
	{
		public override string GetInspectString()
		{
			string baseStr = base.GetInspectString();
			string line = RM_PoolIntake.InspectLineFor(this);
			if (string.IsNullOrEmpty(line)) return baseStr;
			return string.IsNullOrEmpty(baseStr) ? line : baseStr + "\n" + line;
		}
	}

	public class PlaceWorker_PoolIntake : PlaceWorker
	{
		public override bool IsBuildDesignatorVisible(BuildableDef def) => RM_MachinerySettings.poolIntakeEnabled;

		public override AcceptanceReport AllowsPlacing(BuildableDef checkingDef, IntVec3 loc, Rot4 rot, Map map, Thing thingToIgnore = null, Thing thing = null)
		{
			if (map == null || !loc.InBounds(map)) return AcceptanceReport.WasAccepted;
			bool hasLiquid = RM_PoolIntake.HasLiquidAt(map, loc);
			bool hasShore = RM_PoolIntake.HasAdjacentStandable(map, loc);
			string why = RM_PoolIntakeMath.PlacementRefusal(hasLiquid, hasShore, RM_MachinerySettings.poolIntakeEnabled);
			return why == null ? AcceptanceReport.WasAccepted : new AcceptanceReport(why);
		}
	}

	public static class RM_PoolIntake
	{
		private static ThingDef def;
		public static ThingDef Def => def ?? (def = DefDatabase<ThingDef>.GetNamedSilentFail(RM_PoolIntakeMath.DefName));

		public static bool HasLiquidAt(Map map, IntVec3 c)
		{
			if (map == null || !c.InBounds(map)) return false;
			RM_MapComponent_Excavation ex = map.GetComponent<RM_MapComponent_Excavation>();
			if (ex != null)
			{
				if (ex.IsExcavated(c) && ex.WaterDlAt(c) > 0) return true;
				if (ex.IsSourceCell(c)) return true;
			}
			TerrainDef t = map.terrainGrid.TopTerrainAt(c);
			return t != null && t.IsWater;
		}

		public static bool HasAdjacentStandable(Map map, IntVec3 c)
		{
			if (map == null || !c.InBounds(map)) return false;
			foreach (IntVec3 n in GenAdj.CellsAdjacent8Way(new TargetInfo(c, map)))
			{
				if (n.InBounds(map) && n.Standable(map)) return true;
			}
			return false;
		}

		public static bool ReadState(Map map, IntVec3 c, Thing intake, out bool hasWorkingPump, out bool hasLiquid, out float bestLift, out double surfMetres)
		{
			hasWorkingPump = false;
			bestLift = 0f;
			hasLiquid = false;
			surfMetres = double.NaN;
			if (map == null || !c.InBounds(map)) return false;
			RM_MapComponent_Excavation ex = map.GetComponent<RM_MapComponent_Excavation>();
			if (ex != null)
			{
				if (ex.IsExcavated(c) && ex.WaterDlAt(c) > 0)
				{
					hasLiquid = true;
					surfMetres = ex.WaterSurfaceMetresAt(c);
				}
				else if (ex.IsSourceCell(c) && ex.Stock.SupplyDl(map, c, 1, ex) > 0)
				{
					hasLiquid = true;
					RM_LiquidBody body = ex.Stock.BodyAt(map, c, ex);
					surfMetres = body != null ? ex.Stock.SurfaceHeightOf(map, body, ex) * RM_LevelSolve.MetresPerUnit : 0.0;
				}
			}
			if (intake != null && intake.Spawned)
			{
				foreach (RM_NetComponent comp in RM_LiquidNet.Components(map).ComponentsOf(intake))
				{
					if (comp.Refused) continue;
					foreach (object m in comp.Machines)
					{
						if (m is Building_LiquidPump pump && pump.Working)
						{
							hasWorkingPump = true;
							float lift = pump.def.GetModExtension<RM_PumpExtension>()?.liftMetres ?? RM_PumpRate.SmallPumpLiftMetres;
							if (lift > bestLift) bestLift = lift;
						}
					}
				}
			}
			return true;
		}

		public static string InspectLineFor(Building_RM_PoolIntake intake)
		{
			if (intake == null || !intake.Spawned) return "";
			ReadState(intake.Map, intake.Position, intake, out bool pump, out bool liq, out float lift, out double surf);
			return RM_PoolIntakeMath.InspectLine(RM_MachinerySettings.poolIntakeEnabled, pump, liq, lift, surf);
		}

		/// <summary>"x,z": read pool intake status for live scenes (scene_pool_intake_lift).
		/// -> "INTAKE present=b pump=b liquid=b lift=F surf=F drawing=b inspect=..."</summary>
		public static string ProofPoolIntake(string arg)
		{
			Map map = Find.CurrentMap;
			string[] p = (arg ?? "").Split(',');
			if (map == null || p.Length != 2 || !int.TryParse(p[0], out int x) || !int.TryParse(p[1], out int z))
				return "REFUSED: arg must be x,z on the current map";
			IntVec3 c = new IntVec3(x, 0, z);
			if (!c.InBounds(map)) return "REFUSED: cell out of bounds";
			Building_RM_PoolIntake intake = Def != null ? c.GetFirstThing(map, Def) as Building_RM_PoolIntake : null;
			ReadState(map, c, intake, out bool pump, out bool liq, out float lift, out double surf);
			bool on = RM_MachinerySettings.poolIntakeEnabled;
			bool drawing = intake != null && RM_PoolIntakeMath.CanDraw(on, pump, liq, lift, surf);
			string inspect = RM_PoolIntakeMath.InspectLine(on, pump, liq, lift, surf);
			CultureInfo inv = CultureInfo.InvariantCulture;
			return "INTAKE present=" + (intake != null ? "True" : "False")
				+ " pump=" + (pump ? "True" : "False")
				+ " liquid=" + (liq ? "True" : "False")
				+ " lift=" + lift.ToString("0.0", inv)
				+ " surf=" + (double.IsNaN(surf) ? "NaN" : surf.ToString("0.0", inv))
				+ " drawing=" + (drawing ? "True" : "False")
				+ " inspect=" + inspect;
		}
	}
}
