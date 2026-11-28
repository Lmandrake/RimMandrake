using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.FlowWorks.Rivers
{
	/// <summary>
	/// State reads and self-contained probes for River Works' scripts
	/// (src/RimMandrake/FlowWorks/northstar/extensions_rivers.py and river_site.py), reached through jawa/static_call. Every
	/// method takes one string and returns one line; a line starting "UNMEASURED" means the
	/// question could not be asked (e.g. no river on the current map), never a pass.
	/// </summary>
	public static class RM_RiverWorksProof
	{
		private static RM_MapComponent_RiverCurrent Comp(out Map map)
		{
			map = Find.CurrentMap;
			return map?.GetComponent<RM_MapComponent_RiverCurrent>();
		}

		/// <summary>"GRID current=N fast=F edge=E size=S flood=B" on the current map.</summary>
		public static string ProofGrid(string arg)
		{
			RM_MapComponent_RiverCurrent comp = Comp(out Map map);
			if (comp == null)
			{
				return "UNMEASURED no map or no RM_MapComponent_RiverCurrent";
			}
			int n = 0, fast = 0, edge = 0;
			foreach (IntVec3 c in map.AllCells)
			{
				if (comp.FlowDirAt(c) < 0)
				{
					continue;
				}
				n++;
				int lane = comp.LaneAt(c);
				if (lane == RM_RiverMath.LaneCentre) fast++;
				else if (lane == RM_RiverMath.LaneMargin) edge++;
			}
			return "GRID current=" + n + " fast=" + fast + " edge=" + edge
			  + " size=" + comp.SizeFactor.ToString("F2") + " flood=" + RM_RiverWorks.FloodActive(map);
		}

		/// <summary>arg = "fast" | "edge" | "ford" [ "|steps" ]. Finds a cell of that lane with
		/// river downstream, spawns a throwaway colonist there (on a fresh ford for "ford"), applies
		/// the shove `steps` times (default 3), reports, and cleans up.
		/// "MOVED k from x,z to x,z lane=L" — k is cells actually moved.</summary>
		public static string ProofShove(string arg)
		{
			RM_MapComponent_RiverCurrent comp = Comp(out Map map);
			if (comp == null || !comp.AnyCurrent)
			{
				return "UNMEASURED no river current on the current map";
			}
			// ';' (jawa/static_call splits its args on '|' into PARAMETERS, so "fast|3" arrived as two and was refused)
			string[] parts = (arg ?? "fast").Split(';', '|');
			string mode = parts[0].Trim().ToLowerInvariant();
			int steps = parts.Length > 1 && int.TryParse(parts[1], out int s) ? s : 3;
			int wantLane = mode == "edge" ? RM_RiverMath.LaneMargin : (mode == "ford" ? RM_RiverMath.LaneMargin : RM_RiverMath.LaneCentre);
			IntVec3 cell = FindRun(comp, map, wantLane, steps + 1);
			if (!cell.IsValid)
			{
				return "UNMEASURED no " + mode + "-lane run of " + (steps + 1) + " cells on this map";
			}
			TerrainDef ford = DefDatabase<TerrainDef>.GetNamedSilentFail("RM_FordStones");
			bool laidFord = false;
			if (mode == "ford")
			{
				if (ford == null)
				{
					return "UNMEASURED RM_FordStones def missing";
				}
				map.terrainGrid.SetTerrain(cell, ford);
				laidFord = true;
			}
			Pawn p = PawnGenerator.GeneratePawn(PawnKindDefOf.Colonist, Faction.OfPlayer);
			GenSpawn.Spawn(p, cell, map);
			IntVec3 start = p.Position;
			try
			{
				for (int i = 0; i < steps && p.Spawned; i++)
				{
					if (!comp.IsCarried(p))
					{
						break;
					}
					comp.StepOne(p);
				}
				IntVec3 end = p.Spawned ? p.Position : IntVec3.Invalid;
				int moved = end.IsValid ? (int)System.Math.Round(start.DistanceTo(end)) : -1;
				return "MOVED " + moved + " from " + start.x + "," + start.z + " to "
				  + (end.IsValid ? end.x + "," + end.z : "offmap") + " lane=" + wantLane;
			}
			finally
			{
				if (p.Spawned)
				{
					p.Destroy();
				}
				if (laidFord)
				{
					map.terrainGrid.RemoveTopLayer(cell, false);
				}
			}
		}

		private static Pawn sweptWalker;

		/// <summary>RIMMANDRAKE_RESUME_SWEPT_PAWN_STUCK_MID_RIVER (live northstar/live_swept_pawn_repaths.py). arg "stage":
		/// spawns a drafted throwaway colonist on an edge-lane cell with river downstream, orders it (an ordered Goto, the
		/// player's route) to the nearest dry standable cell 4-12 cells away that it can reach, applies ONE shove of the current
		/// while it walks, and reads its walk before and after. arg "read": the walker's square, job and walk now. arg "clean":
		/// destroys the walker. "SWEPTWALK id=N start=x,z target=x,z shoved=x,z movingBefore=B movingAfter=B destAfter=x,z
		/// job=J". The scene's mod decision is the repath in RM_MapComponent_RiverCurrent.Move; the shove is forced once so the
		/// opportunity is certain.</summary>
		public static string ProofSweptWalker(string arg)
		{
			RM_MapComponent_RiverCurrent comp = Comp(out Map map);
			string mode = (arg ?? "").Trim().ToLowerInvariant();
			if (mode == "clean")
			{
				string was = sweptWalker == null ? "none" : sweptWalker.ThingID;
				// statics outlive a game load: touch only a walker still spawned on THIS map
				if (sweptWalker != null && !sweptWalker.Destroyed && sweptWalker.Spawned && sweptWalker.Map == map)
				{
					sweptWalker.Destroy();
				}
				sweptWalker = null;
				return "SWEPTWALK cleaned=" + was;
			}
			if (mode == "read")
			{
				Pawn w = sweptWalker;
				if (w == null || w.Destroyed || !w.Spawned || w.Map != map)
				{
					return "UNMEASURED no swept walker on the map";
				}
				return "SWEPTWALK id=" + w.thingIDNumber + " at=" + w.Position.x + "," + w.Position.z
					+ " moving=" + w.pather.Moving + " dest=" + Cell(w.pather.Destination)
					+ " job=" + (w.CurJobDef?.defName ?? "none") + " carried=" + (comp != null && comp.IsCarried(w))
					+ " lane=" + (comp != null ? comp.LaneAt(w.Position) : -1) + " drafted=" + w.Drafted;
			}
			if (comp == null || !comp.AnyCurrent)
			{
				return "UNMEASURED no river current on the current map";
			}
			if (sweptWalker != null && !sweptWalker.Destroyed && sweptWalker.Spawned && sweptWalker.Map == map)
			{
				return "UNMEASURED a swept walker is already staged (clean it first)";
			}
			IntVec3 cell = FindRun(comp, map, RM_RiverMath.LaneMargin, 2);
			if (!cell.IsValid)
			{
				return "UNMEASURED no edge-lane run of 2 cells on this map";
			}
			IntVec3 target = IntVec3.Invalid;
			foreach (IntVec3 c in GenRadial.RadialCellsAround(cell, 12f, false))
			{
				if (c.DistanceTo(cell) < 4f || !c.InBounds(map) || !c.Standable(map) || comp.HasCurrent(c)
					|| c.GetFirstPawn(map) != null || c.GetTerrain(map).IsWater
					|| !map.reachability.CanReach(cell, c, Verse.AI.PathEndMode.OnCell, TraverseParms.For(TraverseMode.PassDoors)))
				{
					continue;
				}
				target = c;
				break;
			}
			if (!target.IsValid)
			{
				return "UNMEASURED no dry standable cell 4-12 cells from the edge lane at " + cell;
			}
			Pawn p = PawnGenerator.GeneratePawn(PawnKindDefOf.Colonist, Faction.OfPlayer);
			GenSpawn.Spawn(p, cell, map);
			sweptWalker = p;
			p.drafter.Drafted = true;
			Verse.AI.Job job = JobMaker.MakeJob(JobDefOf.Goto, target);
			bool took = p.jobs.TryTakeOrderedJob(job, Verse.AI.JobTag.DraftedOrder);
			bool movingBefore = p.pather.Moving;
			bool carried = comp.IsCarried(p);
			if (carried)
			{
				comp.StepOne(p);
			}
			return "SWEPTWALK id=" + p.thingIDNumber + " start=" + cell.x + "," + cell.z + " target=" + target.x + "," + target.z
				+ " took=" + took + " carried=" + carried + " shoved=" + p.Position.x + "," + p.Position.z
				+ " movingBefore=" + movingBefore + " movingAfter=" + p.pather.Moving + " destAfter=" + Cell(p.pather.Destination)
				+ " job=" + (p.CurJobDef?.defName ?? "none");
		}

		private static string Cell(LocalTargetInfo t)
		{
			return t.IsValid ? t.Cell.x + "," + t.Cell.z : "none";
		}

		/// <summary>"EXEMPT building=B" — a wall is never carried.</summary>
		public static string ProofExemptions(string arg)
		{
			RM_MapComponent_RiverCurrent comp = Comp(out Map _);
			if (comp == null)
			{
				return "UNMEASURED no map";
			}
			Thing wall = ThingMaker.MakeThing(ThingDefOf.Wall, ThingDefOf.WoodLog);
			return "EXEMPT building=" + !comp.IsCarried(wall);
		}

		/// <summary>"SWEPT pending=N" and, with arg "return", walks them all home now.</summary>
		public static string ProofSwept(string arg)
		{
			RM_WorldComponent_SweptAway w = Find.World?.GetComponent<RM_WorldComponent_SweptAway>();
			if (w == null)
			{
				return "UNMEASURED no world component";
			}
			if (arg == "return")
			{
				w.ReturnAllNow();
			}
			return "SWEPT pending=" + w.PendingCount;
		}

		/// <summary>TAKEN_BY_LAND_SERVICE_1: "TAKEN river=B gale=B traceSetting=B traces=N pending=N" (a state read, no side effect).</summary>
		public static string ProofTaken(string arg)
		{
			RimMandrake.FlowWorks.TakenByLand.RM_WorldComponent_TakenByLand w = Find.World?.GetComponent<RimMandrake.FlowWorks.TakenByLand.RM_WorldComponent_TakenByLand>();
			if (w == null)
			{
				return "UNMEASURED no taken-by-land component";
			}
			return "TAKEN river=" + (RimMandrake.FlowWorks.TakenByLand.RM_TakenByLand.PolicyFor("river") != null)
				+ " gale=" + (RimMandrake.FlowWorks.TakenByLand.RM_TakenByLand.PolicyFor("gale") != null)
				+ " traceSetting=" + RM_RiversSettings.takenByLandTraceEnabled
				+ " traces=" + RimMandrake.FlowWorks.TakenByLand.RM_TakenByLand.TracesLeft
				+ " pending=" + w.PendingCount;
		}

		private static IntVec3 FindRun(RM_MapComponent_RiverCurrent comp, Map map, int lane, int length)
		{
			List<IntVec3> cells = new List<IntVec3>(map.AllCells);
			foreach (IntVec3 c in cells)
			{
				if (comp.LaneAt(c) != lane || c.GetFirstPawn(map) != null || comp.NearFord(c))
				{
					continue;
				}
				IntVec3 cur = c;
				bool ok = true;
				for (int i = 0; i < length; i++)
				{
					int d = comp.FlowDirAt(cur);
					if (d < 0 || comp.LaneAt(cur) == RM_RiverMath.LaneNone)
					{
						ok = false;
						break;
					}
					IntVec3 nx = new IntVec3(cur.x + RM_RiverMath.StepX[d], 0, cur.z + RM_RiverMath.StepZ[d]);
					if (!nx.InBounds(map) || !nx.Standable(map) || comp.NearFord(nx))
					{
						ok = false;
						break;
					}
					cur = nx;
				}
				if (ok)
				{
					return c;
				}
			}
			return IntVec3.Invalid;
		}
	}
}
