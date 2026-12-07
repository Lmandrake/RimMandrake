using System.Reflection;
using HarmonyLib;
using RimMandrake.FlowWorks.LiquidTypes;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// jawa/static_call read surface for the 2026-10-05 build pass's extension rows
	/// (northstar/extensions.py). Each method takes ONE string, reads live state through the shipping
	/// code's own predicates, and writes nothing except where its doc says so. Dev surface only:
	/// nothing in the game calls it. Multi-part arguments are ';'-separated: jawa/static_call splits its args on '|'
	/// into PARAMETERS, so a '|' inside one string arrives as a second argument and the call is refused.
	/// </summary>
	public static class RM_NorthstarProofs
	{
		private static bool Cell(string s, out IntVec3 c)
		{
			c = IntVec3.Invalid;
			string[] p = (s ?? "").Split(',');
			if (p.Length != 2 || !int.TryParse(p[0], out int x) || !int.TryParse(p[1], out int z))
			{
				return false;
			}
			c = new IntVec3(x, 0, z);
			return true;
		}

		private static Pawn PawnById(Map map, string id)
		{
			foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
			{
				if (p.ThingID == id || p.thingIDNumber.ToString() == id)
				{
					return p;
				}
			}
			return null;
		}

		/// <summary>TANK_LOOP_REBUILD_BOTTLES_FIND_THE_RIVER. The extension harness has no HoseProbe channel and a new tank is
		/// Store (an unasked bottle pour goes only into a Fill tank), so this stages one tank: arg "x,z;Mode" or
		/// "x,z;Mode;LiquidDef;units" (Mode = Store|Fill|Empty|Dump; contents replaced, units 0 empties it). Writes the tank's
		/// mode and stock only. "TANK mode=M effective=M liquid=D units=n", or "REFUSED: ...".</summary>
		/// <summary>The pump among the cell's things. GetFirstBuilding returned whatever building came first, so a pipe laid
		/// under the pump hid it ("no RM_LiquidPump", FlowWorks 0.2.0 visit 1, sc_pump_station_gain).</summary>
		private static Building_LiquidPump PumpAt(Map map, IntVec3 c)
		{
			foreach (Thing th in c.GetThingList(map))
			{
				if (th is Building_LiquidPump p)
				{
					return p;
				}
			}
			return null;
		}

		public static string ProofTank(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || (a.Length != 2 && a.Length != 4) || !Cell(a[0], out IntVec3 c) || !c.InBounds(map))
			{
				return "REFUSED: arg must be x,z;Mode or x,z;Mode;LiquidDef;units on the current map";
			}
			Building_LiquidTank tank = null;
			foreach (Thing th in c.GetThingList(map))
			{
				tank = th as Building_LiquidTank;
				if (tank != null)
				{
					break;
				}
			}
			if (tank == null)
			{
				return "REFUSED: no RM_LiquidTank at " + c;
			}
			// IsDefined too: Enum.TryParse takes "7" or "Store,Fill" and would set a mode no gizmo can (night review 2026-10-13)
			if (!System.Enum.TryParse(a[1], out Machinery.RM_TankMode mode) || !System.Enum.IsDefined(typeof(Machinery.RM_TankMode), mode))
			{
				return "REFUSED: unknown mode " + a[1];
			}
			if (a.Length == 4)
			{
				LiquidDef liquid = DefDatabase<LiquidDef>.GetNamedSilentFail(a[2]);
				if (!int.TryParse(a[3], out int units) || units < 0 || (units > 0 && liquid == null) || units > tank.Capacity)
				{
					return "REFUSED: bad liquid/units " + a[2] + "/" + a[3] + " (capacity " + tank.Capacity + ")";
				}
				LiquidDef hadLiquid = tank.storedLiquid;
				int had = tank.storedUnits;
				if (had > 0 && !tank.TryRemoveLiquid(had))
				{
					return "REFUSED: tank would not give up its " + had + " units";
				}
				if (units > 0 && !tank.TryAddLiquid(liquid, units))
				{
					// C8b-F3: a refused refill puts the old stock back, never loses it
					if (had > 0 && hadLiquid != null)
					{
						tank.TryAddLiquid(hadLiquid, had);
					}
					return "REFUSED: tank would not take " + units + " " + a[2];
				}
			}
			tank.mode = mode;
			return "TANK mode=" + tank.mode + " effective=" + tank.EffectiveMode + " liquid=" + (tank.storedLiquid?.defName ?? "none")
				+ " units=" + tank.storedUnits;
		}

		/// <summary>RIMMANDRAKE_REBUILD_FLOWWORKS_GARDEN_SCENE_MACHINES_NEVER_PIPED (sc_garden's drill rows). arg "x,z" (a cell of
		/// the drill) reads; "x,z;LiquidDef;units" WRITES the current map's subsurface survey first (what the dev menu's "Give this
		/// map a subsurface yield" does, with a chosen reserve) and then reads. "DRILL yield=D reserve=r pending=p outletUnits=o
		/// outlet=x,z block=B", every amount in fill-units (outletUnits = the outlet's water in levels x the canal fluid's
		/// volumePerTile, the unit the drill charges in), or "REFUSED: ...".</summary>
		public static string ProofDrill(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || (a.Length != 1 && a.Length != 3) || !Cell(a[0], out IntVec3 c) || !c.InBounds(map))
			{
				return "REFUSED: arg must be x,z or x,z;LiquidDef;units on the current map";
			}
			Drilling.Building_LiquidDrill drill = c.GetFirstThing<Drilling.Building_LiquidDrill>(map);
			Drilling.RM_MapComponent_SubsurfaceLiquid survey = map.GetComponent<Drilling.RM_MapComponent_SubsurfaceLiquid>();
			RM_MapComponent_Excavation excavation = map.GetComponent<RM_MapComponent_Excavation>();
			if (drill == null || survey == null || excavation == null)
			{
				return "REFUSED: no RM_LiquidDrill at " + c + (survey == null ? " (no survey component)" : "");
			}
			if (a.Length == 3)
			{
				LiquidDef liquid = DefDatabase<LiquidDef>.GetNamedSilentFail(a[1]);
				if (liquid == null || liquid.canalFluid == null || !float.TryParse(a[2], System.Globalization.NumberStyles.Float,
					System.Globalization.CultureInfo.InvariantCulture, out float units) || units < 0f)
				{
					return "REFUSED: bad liquid/units " + a[1] + "/" + a[2] + " (the liquid needs a canal fluid)";
				}
				survey.DebugSetYield(liquid, units);
			}
			IntVec3 outlet = drill.OutletCell;
			FluidDef fluid = survey.YieldedLiquid?.canalFluid;
			float upl = fluid != null && fluid.volumePerTile > 0f ? fluid.volumePerTile : 1f;
			double outletUnits = outlet.InBounds(map) ? excavation.WaterDlAt(outlet) / (double)RM_LevelSolve.U * upl : 0d;
			System.Globalization.CultureInfo inv = System.Globalization.CultureInfo.InvariantCulture;
			return "DRILL yield=" + (survey.HasYield ? survey.YieldedLiquid.defName : "none") + " reserve=" + survey.ReserveRemaining.ToString("R", inv)
				+ " pending=" + drill.PendingUnits.ToString("R", inv) + " outletUnits=" + outletUnits.ToString("R", inv)
				+ " outlet=" + outlet.x + "," + outlet.z + " block=" + drill.CurrentBlock();
		}

		/// <summary>WRITES. LIQUID_BOTTLE_LOOP_1 A1/A3 (the "use" half): arg "pawnId;x,z". The pawn drinks the filled
		/// container at x,z through vanilla Thing.Ingested, so IngestionOutcomeDoer_BottleResidue runs exactly as a real
		/// drink job reaches it (the outcome doers are called from Ingested). The job's walking and carrying are NOT
		/// proven here; the fill/wash givers are. "DRANK def by pawn at x,z residueAt=x,z", or "REFUSED: ...".</summary>
		public static string ProofBottle(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length != 2 || !Cell(a[1], out IntVec3 c) || !c.InBounds(map))
			{
				return "REFUSED: arg must be pawnId;x,z on the current map";
			}
			Pawn p = PawnById(map, a[0]);
			if (p == null || p.needs == null)
			{
				return "REFUSED: no spawned pawn with needs " + a[0];
			}
			Thing bottle = null;
			foreach (Thing th in c.GetThingList(map))
			{
				RM_BottledLiquidExtension ext = th.def.GetModExtension<RM_BottledLiquidExtension>();
				if (ext != null && ext.liquid != null && th.def.IsIngestible)
				{
					bottle = th;
					break;
				}
			}
			if (bottle == null)
			{
				return "REFUSED: no drinkable filled container at " + a[1];
			}
			if (bottle.stackCount > 1)
			{
				bottle = bottle.SplitOff(1);
			}
			string def = bottle.def.defName;
			bottle.Ingested(p, bottle.GetStatValue(StatDefOf.Nutrition));
			return "DRANK " + def + " by " + p.ThingID + " at " + a[1] + " residueAt=" + p.PositionHeld.x + "," + p.PositionHeld.z;
		}

		/// <summary>BOTTLE_WASH_FIX_LOSES_BOTTLE / TANK_POUR_FIX_FILL_MODE_NEVER_RUNS. A census that counts only spawned
		/// things on the plot calls every bottle in a hauler's hands, in a colonist's pack (JobGiver_RM_PackBottles) or
		/// hauled to a stockpile off the plot "lost" (run7: all three plot bottles left the plot within 125 ticks while the
		/// pond side refilled them). arg "Def1,Def2,...;x,z,w,h". Per def "Def=rect/map/held": spawned inside the rect,
		/// spawned anywhere on the current map, held by a pawn on it (carried or packed, ThingOwnerUtility recursion);
		/// stack counts. Then "holders=" pawnId:job:def per held stack ("-" when none). Reads only.
		/// "BOTTLES Def=a/b/c ... holders=...", or "REFUSED: ...".</summary>
		public static string ProofBottleCount(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			string[] r = a.Length == 2 ? a[1].Split(',') : new string[0];
			if (map == null || r.Length != 4 || !int.TryParse(r[0], out int x) || !int.TryParse(r[1], out int z)
				|| !int.TryParse(r[2], out int w) || !int.TryParse(r[3], out int h))
			{
				return "REFUSED: arg must be Def1,Def2;x,z,w,h on the current map";
			}
			CellRect rect = new CellRect(x, z, w, h);
			var sb = new System.Text.StringBuilder("BOTTLES");
			var holders = new System.Collections.Generic.List<string>();
			foreach (string name in a[0].Split(','))
			{
				ThingDef def = DefDatabase<ThingDef>.GetNamedSilentFail(name.Trim());
				if (def == null)
				{
					return "REFUSED: no ThingDef " + name;
				}
				var found = new System.Collections.Generic.List<Thing>();
				ThingOwnerUtility.GetAllThingsRecursively(map, ThingRequest.ForDef(def), found, true, null, true);
				int inRect = 0, onMap = 0, held = 0;
				foreach (Thing th in found)
				{
					if (th.Spawned)
					{
						onMap += th.stackCount;
						if (rect.Contains(th.Position))
						{
							inRect += th.stackCount;
						}
						continue;
					}
					IThingHolder up = th.ParentHolder;
					while (up != null && !(up is Pawn))
					{
						up = up.ParentHolder;
					}
					if (up is Pawn p)
					{
						held += th.stackCount;
						holders.Add(p.ThingID + ":" + (p.CurJobDef?.defName ?? "none") + ":" + def.defName);
					}
				}
				sb.Append(" ").Append(def.defName).Append("=").Append(inRect).Append("/").Append(onMap).Append("/").Append(held);
			}
			sb.Append(" holders=").Append(holders.Count == 0 ? "-" : string.Join(",", holders));
			return sb.ToString();
		}

		/// <summary>SUPERDEEP_PRISON_ROOM_1. arg "px,pz;lx,lz" (a pit cell, a lip cell):
		/// "ROOM split=b pitRoom=b proper=b edge=b prison=b roomsOn=b pitId=n lipId=n".</summary>
		public static string ProofRoom(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length != 2 || !Cell(a[0], out IntVec3 pc) || !Cell(a[1], out IntVec3 lc)
				|| !pc.InBounds(map) || !lc.InBounds(map))
			{
				return "REFUSED: arg must be px,pz;lx,lz on the current map";
			}
			Room pit = pc.GetRoom(map);
			Room lip = lc.GetRoom(map);
			if (pit == null || lip == null)
			{
				return "REFUSED: no room at " + (pit == null ? pc : lc);
			}
			return "ROOM split=" + (pit != lip) + " pitRoom=" + RM_PitRooms.IsPitRoom(pit) + " proper=" + pit.ProperRoom
				+ " edge=" + pit.TouchesMapEdge + " prison=" + pit.IsPrisonCell + " roomsOn=" + RM_PitRooms.RoomsOn
				+ " pitId=" + pit.ID + " lipId=" + lip.ID;
		}

		/// <summary>PIT_TEMPERATURE_SOFTENING_1 (northstar/pit_exposure_live.py). arg = a spawned pawn's id. Reads only:
		/// "EXPOSURE exposed=b marker=b prisoner=b resistance=R will=W ambient=T safeMin=a safeMax=b hurting=b heatstroke=S
		/// hypothermia=S room=n roomTemp=T outdoorRoom=b openRoof=n cells=n hour=H outdoor=T" (resistance/will -1 when not a guest;
		/// S 0 when absent; H the map's local hour).</summary>
		public static string ProofExposure(string arg)
		{
			Map map = Find.CurrentMap;
			Pawn p = map == null ? null : PawnById(map, (arg ?? "").Trim());
			if (p == null)
			{
				return "REFUSED: no spawned pawn " + arg;
			}
			RM_MapComponent_Excavation eng = RM_SuperdeepShooting.EngineFor(map);
			FloatRange safe = p.SafeTemperatureRange();
			HediffDef marker = RimMandrakeFlowWorks_DefOf.RM_PitExposure;
			Hediff hs = p.health.hediffSet.GetFirstHediffOfDef(HediffDefOf.Heatstroke);
			Hediff hy = p.health.hediffSet.GetFirstHediffOfDef(HediffDefOf.Hypothermia);
			Room room = p.GetRoom();
			return "EXPOSURE exposed=" + (eng != null && RM_PitExposure.IsExposed(map, eng, p))
				+ " marker=" + (marker != null && p.health.hediffSet.HasHediff(marker))
				+ " prisoner=" + p.IsPrisonerOfColony
				+ " resistance=" + (p.guest != null && p.IsPrisonerOfColony ? p.guest.resistance : -1f).ToString("F3")
				+ " will=" + (p.guest != null && p.IsPrisonerOfColony ? p.guest.will : -1f).ToString("F3")
				+ " ambient=" + p.AmbientTemperature.ToString("F2")
				+ " safeMin=" + safe.min.ToString("F1") + " safeMax=" + safe.max.ToString("F1")
				+ " hurting=" + RM_PitExposure.ElementsHurting(p)
				+ " heatstroke=" + (hs != null ? hs.Severity : 0f).ToString("F3")
				+ " hypothermia=" + (hy != null ? hy.Severity : 0f).ToString("F3")
				+ " room=" + (room != null ? room.ID : -1)
				+ " roomTemp=" + (room != null ? room.Temperature : float.NaN).ToString("F2")
				+ " outdoorRoom=" + (room != null && room.UsesOutdoorTemperature)
				+ " openRoof=" + (room != null ? room.OpenRoofCount : -1)
				+ " cells=" + (room != null ? room.CellCount : -1)
				+ " hour=" + GenLocalDate.HourFloat(map).ToString("F2")
				+ " outdoor=" + map.mapTemperature.OutdoorTemp.ToString("F2")
				+ " mood=" + (p.needs?.mood != null ? p.needs.mood.CurInstantLevelPercentage : -1f).ToString("F3")
				+ " mode=" + (p.guest?.ExclusiveInteractionMode?.defName ?? "none")
				+ " chatsToday=" + (p.mindState != null ? p.mindState.interactionsToday : -1);
		}

		/// <summary>PIT_TEMPERATURE_SOFTENING_1 (pit_exposure_live.py --interaction). arg "pawnId;ModeDefName": the player's
		/// Prisoner-tab choice (vanilla Pawn_GuestTracker.SetExclusiveInteraction), so wardens work the prisoner as in a real
		/// game. Returns "MODE pawn=id mode=defName" or REFUSED.</summary>
		public static string ProofSetInteraction(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			Pawn p = map == null || a.Length != 2 ? null : PawnById(map, a[0].Trim());
			if (p == null || p.guest == null || !p.IsPrisonerOfColony)
			{
				return "REFUSED: no spawned prisoner " + arg;
			}
			PrisonerInteractionModeDef mode = DefDatabase<PrisonerInteractionModeDef>.GetNamedSilentFail(a[1].Trim());
			if (mode == null)
			{
				return "REFUSED: no PrisonerInteractionModeDef " + a[1];
			}
			p.guest.SetExclusiveInteraction(mode);
			return "MODE pawn=" + p.ThingID + " mode=" + p.guest.ExclusiveInteractionMode.defName;
		}

		/// <summary>PIT_POCKET_GRID_BUILD_SLOPES_NEVER_TRAP (design §8.6). arg "x,z;K" (a cell and a climb band) →
		/// RM_PocketGrid.ProofPocket; or "pawn:&lt;id&gt;" → "CLIMB k=K held=b trapped=b cell=x,z depth=D " + its pocket line; or
		/// "mask:x,z;K" (the cliff mask) or "cost:fx,fz;tx,tz;&lt;pawnId&gt;" (one step's cost).</summary>
		public static string ProofClimb(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null)
			{
				return "REFUSED: no current map";
			}
			arg = arg ?? "";
			if (arg.StartsWith("cost:"))
			{
				return ProofStepCost(map, arg.Substring(5));
			}
			if (arg.StartsWith("pawn:"))
			{
				Pawn p = PawnById(map, arg.Substring(5));
				if (p == null)
				{
					return "REFUSED: no spawned pawn " + arg.Substring(5);
				}
				int k = RM_PocketGrid.ClimbLimitOf(p);
				return "CLIMB k=" + k + " held=" + RM_SuperdeepTrap.IsHeld(p) + " trapped=" + RM_SuperdeepTrap.IsTrapped(p)
					+ " cell=" + p.Position.x + "," + p.Position.z + " | " + RM_PocketGrid.ProofPocket(map, p.Position, k);
			}
			if (arg.StartsWith("melee:"))
			{
				// RM_PitReach: "melee:<attacker id>;<target id>"
				string[] ids = arg.Substring(6).Split(';');
				Pawn at = ids.Length == 2 ? PawnById(map, ids[0]) : null, tg = ids.Length == 2 ? PawnById(map, ids[1]) : null;
				return at == null || tg == null ? "REFUSED: arg must be melee:<attacker id>;<target id>, both spawned" : RM_PitReach.Proof(at, tg);
			}
			bool mask = arg.StartsWith("mask:");
			string[] a = (mask ? arg.Substring(5) : arg).Split(';');
			if (a.Length != 2 || !Cell(a[0], out IntVec3 c) || !int.TryParse(a[1], out int band))
			{
				return "REFUSED: arg must be x,z;K or mask:x,z;K or pawn:<id> or cost:fx,fz;tx,tz;<pawnId>";
			}
			// PIT_CLIFF_MASK_BUILD_ASTAR_LEARNS_WALLS: the band's connectivity byte at c, beside the pocket read.
			return mask ? RM_CliffMask.ProofMask(map, c, band) + " | " + RM_PocketGrid.ProofPocket(map, c, band)
				: RM_PocketGrid.ProofPocket(map, c, band);
		}

		/// <summary>PIT_CLIFF_MASK_BUILD_ASTAR_LEARNS_WALLS step cost (RM_PitTrapMath.StepCost, §8.2): the walked step from → to
		/// priced for THIS pawn exactly as Pawn_PathFollower.CostToMoveIntoCell asks it (the pawn noted for
		/// RM_Patch_PitStepCost, then PathGrid.CalculatedCostAt(to, perceivedStatic false, from)). Reads only.
		/// "COST from=x,z to=x,z fromD=a toD=b k=K mask=b climb=C factor=F cost=N" (climb = the deeper cell's dry cost).</summary>
		private static string ProofStepCost(Map map, string arg)
		{
			string[] a = arg.Split(';');
			if (a.Length != 3 || !Cell(a[0], out IntVec3 from) || !Cell(a[1], out IntVec3 to) || !from.InBounds(map) || !to.InBounds(map))
			{
				return "REFUSED: arg must be cost:fx,fz;tx,tz;<pawnId>";
			}
			Pawn p = PawnById(map, a[2]);
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
			if (p == null || eng == null)
			{
				return "REFUSED: no spawned pawn " + a[2] + " or no excavation engine";
			}
			int fromD = eng.HollowDepthAt(from), toD = eng.HollowDepthAt(to);
			int climb = RM_ExcavationDepth.DryTerrainFor((byte)System.Math.Max(fromD, toD))?.pathCost ?? 0;
			Pawn was = RM_Patch_PathFollower_StepPawn.current;
			int cost;
			try
			{
				RM_Patch_PathFollower_StepPawn.current = p;
				cost = map.pathing.For(p).pathGrid.CalculatedCostAt(to, false, from);
			}
			finally
			{
				RM_Patch_PathFollower_StepPawn.current = was;
			}
			return "COST from=" + from.x + "," + from.z + " to=" + to.x + "," + to.z + " fromD=" + fromD + " toD=" + toD
				+ " k=" + RM_PocketGrid.ClimbLimitOf(p) + " mask=" + RM_CliffMask.On + " climb=" + climb
				+ " factor=" + RimMandrakeFlowWorksSettings.pitSlowClimbFactor.ToString("0.##") + " cost=" + cost;
		}

		/// <summary>WATER_LEVEL_BUILD_DECILITRES_NOT_NOTCHES, owner R9 (2026-10-17: every square of connected still water stands
		/// at the same surface height, to within 1 cm, read from game state, not the picture): the per-body surface-gap read
		/// northstar/level_surface_bar.py makes. <paramref name="arg"/> = "x,z,w,h" (a rect of the current map) or "-" (the whole
		/// map). Returns "OK n worst G m;" then one "x,z:squares:gap:min:max" per body (metres; surfaces relative to ground,
		/// first square named), largest gap first, ';'-separated. Read only.</summary>
		public static string ProofLevelSurface(string arg)
		{
			Map map = Find.CurrentMap;
			RM_MapComponent_Excavation eng = map == null ? null : RM_SuperdeepTrap.EngineOf(map);
			if (eng == null)
			{
				return "REFUSED no current map or no FlowWorks engine on it";
			}
			CellRect? rect = null;
			string[] p = (arg ?? "-").Split(',');
			if (p.Length == 4 && int.TryParse(p[0], out int x) && int.TryParse(p[1], out int z) && int.TryParse(p[2], out int w)
				&& int.TryParse(p[3], out int h))
			{
				rect = new CellRect(x, z, w, h);
			}
			else if ((arg ?? "-").Trim() != "-")
			{
				return "REFUSED arg must be x,z,w,h or -";
			}
			System.Globalization.CultureInfo inv = System.Globalization.CultureInfo.InvariantCulture;
			System.Collections.Generic.List<RM_SurfaceGap.Body> bodies = eng.SurfaceGaps(rect);
			var sb = new System.Text.StringBuilder();
			sb.Append("OK ").Append(bodies.Count).Append(" worst ")
				.Append((bodies.Count > 0 ? bodies[0].gapM : 0.0).ToString("F4", inv)).Append(" m;");
			for (int i = 0; i < bodies.Count; i++)
			{
				IntVec3 c = map.cellIndices.IndexToCell(bodies[i].firstCell);
				sb.Append(c.x).Append(',').Append(c.z).Append(':').Append(bodies[i].squares).Append(':')
					.Append(bodies[i].gapM.ToString("F4", inv)).Append(':').Append(bodies[i].minM.ToString("F4", inv)).Append(':')
					.Append(bodies[i].maxM.ToString("F4", inv)).Append(';');
			}
			return sb.ToString();
		}

		/// <summary>DEPTH_READOUT_BUILD_TWO_NUMBERS_NOT_ONE: the readout line a player sees over "x,z" (the bridge-readable form of
		/// the mouseover), "OK &lt;line&gt;" or "OK -" when the square has none. Read-only: never forms a body.
		/// READOUT_PROOF_FIX_BYPASSES_MOUSEOVER: the line comes from RM_Patch_MouseoverDepth.DepthSuffix, the very function the
		/// mouseover prints, so the sheet-water and natural-liquid fallbacks are measured too (the player-side settings toggle
		/// and fog gate are not: the proof reads the line, not whether it is shown).</summary>
		public static string ProofReadout(string arg)
		{
			Map map = Find.CurrentMap;
			RM_MapComponent_Excavation eng = map == null ? null : RM_SuperdeepTrap.EngineOf(map);
			if (eng == null)
			{
				return "REFUSED no current map or no FlowWorks engine on it";
			}
			string[] p = (arg ?? "").Split(',');
			if (p.Length != 2 || !int.TryParse(p[0], out int x) || !int.TryParse(p[1], out int z))
			{
				return "REFUSED arg must be x,z";
			}
			IntVec3 c = new IntVec3(x, 0, z);
			if (!c.InBounds(map))
			{
				return "REFUSED out of bounds";
			}
			return "OK " + (RM_Patch_MouseoverDepth.DepthSuffix(map, c) ?? "-");
		}

		/// <summary>LIQUID_DEPTH_REWIRE_FIVE_IS_DEAD: test staging that replaces the deleted pond budget slider. Sets the LIMITED body
		/// at "x;z" to <c>frac</c> of its capacity (0..1), forming it first if the square has none yet: "SET #id frac F stock S
		/// of C" or REFUSED (no body, limitless). Dev surface only (extensions plot D draws a SMALL pond down).</summary>
		public static string ProofSetBodyFraction(string arg)
		{
			Map map = Find.CurrentMap;
			RM_MapComponent_Excavation eng = map == null ? null : RM_SuperdeepTrap.EngineOf(map);
			string[] a = (arg ?? "").Split(';');
			if (eng == null || a.Length != 3 || !int.TryParse(a[0], out int x) || !int.TryParse(a[1], out int z)
				|| !float.TryParse(a[2], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float frac))
			{
				return "REFUSED arg must be x;z;fraction on a map with the FlowWorks engine";
			}
			IntVec3 c = new IntVec3(x, 0, z);
			RM_LiquidBody body = c.InBounds(map) ? eng.Stock.BodyAt(map, c, eng) : null;
			if (body == null)
			{
				return "REFUSED no body at " + x + "," + z;
			}
			if (body.limitless)
			{
				return "REFUSED body #" + body.id + " is limitless";
			}
			if (float.IsNaN(frac))
			{
				return "REFUSED fraction is not a number";
			}
			frac = frac < 0f ? 0f : (frac > 1f ? 1f : frac);
			body.stock = body.capacity * frac;
			body.depthStaged = true;
			System.Globalization.CultureInfo inv = System.Globalization.CultureInfo.InvariantCulture;
			return "SET #" + body.id + " frac " + frac.ToString("F3", inv) + " stock " + body.stock.ToString("F2", inv)
				+ " of " + body.capacity.ToString("F2", inv);
		}

		/// <summary>POND_ELEVATION_BUILD_LAKES_RUN_DEEP (northstar/deep_lake_proof.py). ';'-separated, current map:
		/// "paint;x;z;w;h;rim" paints a rectangular lake (WaterShallow within <c>rim</c> squares of its edge, WaterDeep inside) —
		/// writes terrain only; "form;x,z" forms (or finds) the body at a square; "stock;x,z;fraction" sets that body's stock to
		/// fraction × capacity (a stand-in for pumps: the conservation of real pumping is the offline selftests'), then runs its
		/// recession and restore to rest (RM_LiquidStock.SettleRecession); "shape;x,z" reads. BODY/SHAPE lines are
		/// "key=value" tokens; REFUSED: reason otherwise.</summary>
		public static string ProofDeepLake(string arg)
		{
			Map map = Find.CurrentMap;
			RM_MapComponent_Excavation eng = map == null ? null : RM_SuperdeepTrap.EngineOf(map);
			string[] a = (arg ?? "").Split(';');
			if (eng == null || a.Length < 2)
			{
				return "REFUSED: needs paint;x;z;w;h;rim | form;x,z | stock;x,z;fraction | shape;x,z on a map with the engine";
			}
			if (a[0] == "paint")
			{
				if (a.Length != 6 || !int.TryParse(a[1], out int x0) || !int.TryParse(a[2], out int z0) || !int.TryParse(a[3], out int w)
					|| !int.TryParse(a[4], out int h) || !int.TryParse(a[5], out int rim))
				{
					return "REFUSED: paint;x;z;w;h;rim";
				}
				CellRect r = new CellRect(x0, z0, w, h);
				if (!r.InBounds(map))
				{
					return "REFUSED: the lake rect leaves the map";
				}
				int deep = 0, shallow = 0;
				foreach (IntVec3 c in r)
				{
					bool edge = c.x - x0 < rim || c.z - z0 < rim || x0 + w - 1 - c.x < rim || z0 + h - 1 - c.z < rim;
					map.terrainGrid.SetTerrain(c, edge ? TerrainDefOf.WaterShallow : TerrainDefOf.WaterDeep);
					if (edge) shallow++; else deep++;
				}
				return "PAINTED deep=" + deep + " shallow=" + shallow;
			}
			if (a[0] != "form" && a[0] != "stock" && a[0] != "shape")
			{
				return "REFUSED: unknown mode " + a[0];   // before the body lookup, so a typo never reads as "no body"
			}
			if (!Cell(a[1], out IntVec3 at) || !at.InBounds(map))
			{
				return "REFUSED: bad cell " + a[1];
			}
			RM_LiquidBody body = a[0] == "form" ? eng.Stock.BodyAt(map, at, eng) : eng.Stock.IndexedBodyAt(map, at);
			if (body == null)
			{
				return "REFUSED: no natural body at " + a[1];
			}
			if (a[0] == "form")
			{
				// DEEP_BEDS_FIX_FLOOR_STOPS_AT_FOUR: the floor is a seeded per-lake draw (a silted one stays at the deep notch whatever
				// lakeDepthScale), so the line carries the generator's own draw for this footprint (re-run over the unchanged
				// terrain with the map's params; the record was written from the same inputs) and this body's recorded deepest.
				var footprint = new System.Collections.Generic.List<int>(body.cells.Count);
				int bodyDeepest = 0;
				foreach (IntVec3 c in body.cells)
				{
					footprint.Add(map.cellIndices.CellToIndex(c));
					int bed = eng.BedLevelsAt(c);
					if (bed > bodyDeepest) bodyDeepest = bed;
				}
				RM_LakeFloorMath.Traits draw = RM_LakeFloorMath.Floor(map.Size.x, map.Size.z, footprint, i =>
				{
					TerrainDef t = map.terrainGrid.BaseTerrainAt(map.cellIndices.IndexToCell(i));
					return t != null && t.IsWater
						&& RM_Volume.BedLevels(t.passability == Traversability.Impassable, t.pathCost) >= RM_Volume.LevelsPerSquare;
				}, eng.LakeFloorParams(), new int[footprint.Count]);
				return "BODY id=" + body.id + " cells=" + body.cells.Count + " limitless=" + body.limitless + " truncated=" + body.truncated
					+ " capacity=" + body.capacity.ToString("F1") + " levelUnit=" + body.levelUnit.ToString("F3")
					+ " bedSum=" + RM_LiquidStock.BedSum(body, eng) + " deepest=" + eng.DeepestRecordedBed()
					+ " bodyDeepest=" + bodyDeepest + " drawDeepest=" + draw.deepestNotches + " silted=" + draw.silted
					+ " band=" + (draw.band ?? "none").Replace(' ', '_');
			}
			if (a[0] == "stock")
			{
				if (a.Length != 3 || !float.TryParse(a[2], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float f))
				{
					return "REFUSED: stock;x,z;fraction";
				}
				if (float.IsNaN(f))
				{
					return "REFUSED: fraction is not a number";
				}
				body.stock = UnityEngine.Mathf.Clamp01(f) * body.capacity;
				int rounds = eng.Stock.SettleRecession(map, body, eng);
				return "STOCK stock=" + body.stock.ToString("F1") + " capacity=" + body.capacity.ToString("F1") + " rounds=" + rounds
					+ " receded=" + body.receded.Count;
			}
			if (a[0] != "shape")
			{
				return "REFUSED: unknown mode " + a[0];
			}
			// The footprint read: wet/dry counts, the drawdown order (deepest dry bed vs shallowest wet bed), the steepest
			// N/S/E/W step between two dry squares (HollowDepthAt, what the climb rule reads) inside the deep water and anywhere,
			// the lakebed bands laid, and a terrain hash of the footprint (equal before draining and after refilling = exact).
			var inBody = new System.Collections.Generic.HashSet<IntVec3>(body.cells);
			int wet = 0, dry = 0, deepestDry = 0, maxDryBed = 0, minWetBed = int.MaxValue, stepAll = 0, stepDeep = 0;
			int lbShallow = 0, lbDeep = 0, lbAbyss = 0;
			IntVec3 deepestCell = IntVec3.Invalid, shelfCell = IntVec3.Invalid;
			int shelfDepth = int.MaxValue;
			long hash = 17;
			foreach (IntVec3 c in body.cells)
			{
				TerrainDef t = map.terrainGrid.TerrainAt(c);
				hash = unchecked(hash * 31 + (t?.shortHash ?? 0) * 7 + map.cellIndices.CellToIndex(c));
				int bed = eng.BedLevelsAt(c);
				if (eng.IsSourceCell(c))
				{
					wet++;
					minWetBed = System.Math.Min(minWetBed, bed);
					continue;
				}
				dry++;
				maxDryBed = System.Math.Max(maxDryBed, bed);
				int d = eng.HollowDepthAt(c);
				if (d > deepestDry) { deepestDry = d; deepestCell = c; }
				// the proof's walk-out start: a dry square past the deep notch (>= 5), the shallowest such band, then nearest the
				// lake's west edge. DRAWDOWN_DIAGNOSE_THIRTEEN_BEFORE_TWELVE: it was depth == 5 exactly, and a rough LAKE_FLOORS
				// floor can skip that band entirely (shelfCell=none, both colonist rows UNMEASURED).
				if (d > RM_Volume.LevelsPerSquare && (!shelfCell.IsValid || d < shelfDepth
					|| (d == shelfDepth && (c.x < shelfCell.x || (c.x == shelfCell.x && c.z < shelfCell.z)))))
				{
					shelfCell = c;
					shelfDepth = d;
				}
				if (t == RimMandrakeFlowWorks_DefOf.RM_Lakebed_Shallow) lbShallow++;
				else if (t == RimMandrakeFlowWorks_DefOf.RM_Lakebed_Deep) lbDeep++;
				else if (t == RimMandrakeFlowWorks_DefOf.RM_Lakebed_Abyss) lbAbyss++;
				foreach (IntVec3 n in new[] { c + IntVec3.East, c + IntVec3.North })
				{
					if (!inBody.Contains(n) || eng.IsSourceCell(n))
					{
						continue;
					}
					int s = System.Math.Abs(d - eng.HollowDepthAt(n));
					stepAll = System.Math.Max(stepAll, s);
					if (bed >= RM_Volume.LevelsPerSquare && eng.BedLevelsAt(n) >= RM_Volume.LevelsPerSquare)
					{
						stepDeep = System.Math.Max(stepDeep, s);
					}
				}
			}
			return "SHAPE wet=" + wet + " dry=" + dry + " receded=" + body.receded.Count + " deepestDry=" + deepestDry
				+ " maxDryBed=" + maxDryBed + " minWetBed=" + (wet > 0 ? minWetBed : 0) + " stepDeep=" + stepDeep + " stepAll=" + stepAll
				+ " lakebedShallow=" + lbShallow + " lakebedDeep=" + lbDeep + " lakebedAbyss=" + lbAbyss
				+ " deepestCell=" + (deepestCell.IsValid ? deepestCell.x + "," + deepestCell.z : "none")
				+ " shelfCell=" + (shelfCell.IsValid ? shelfCell.x + "," + shelfCell.z : "none") + " shelfDepth=" + (shelfCell.IsValid ? shelfDepth : 0)
				+ " hollows=" + RimMandrakeFlowWorksSettings.pondBedHollowEnabled + " stock=" + body.stock.ToString("F1")
				+ " capacity=" + body.capacity.ToString("F1") + " hash=" + hash;
		}

		/// <summary>PIT_RAMP_BUILD_STAIRS_BEAT_LADDERS: build or remove a ramp without a job. arg "x,z;rot" (rot 0 N, 1 E, 2 S,
		/// 3 W; the ramp points uphill that way) spawns a wooden ramp for the player, honouring the placement rules; "x,z;off"
		/// destroys the ramp there. Returns "RAMP x,z rot=R joins=b gen=N" or REFUSED: reason.</summary>
		public static string ProofRamp(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length != 2 || !Cell(a[0], out IntVec3 c) || !c.InBounds(map))
			{
				return "REFUSED: arg must be x,z;rot or x,z;off on the current map";
			}
			RM_MapComponent_Excavation eng = map.GetComponent<RM_MapComponent_Excavation>();
			if (a[1] == "off")
			{
				Thing r = RM_PitRamp.RampAt(map, c);
				if (r == null)
				{
					return "REFUSED: no ramp at " + a[0];
				}
				r.Destroy(DestroyMode.Deconstruct);
				return "RAMP " + a[0] + " removed gen=" + (eng?.ClimbGeneration ?? 0);
			}
			if (!int.TryParse(a[1], out int ri) || ri < 0 || ri > 3 || RM_PitRamp.Def == null)
			{
				return "REFUSED: rot must be 0..3 (or no RM_PitRamp def)";
			}
			var rot = new Rot4(ri);
			AcceptanceReport ok = new PlaceWorker_PitRamp().AllowsPlacing(RM_PitRamp.Def, c, rot, map);
			if (!ok.Accepted)
			{
				return "REFUSED: " + ok.Reason;
			}
			Thing ramp = ThingMaker.MakeThing(RM_PitRamp.Def, ThingDefOf.WoodLog);
			ramp.SetFaction(Faction.OfPlayer);
			GenSpawn.Spawn(ramp, c, map, rot);
			IntVec3 up = c + rot.FacingCell;
			bool joins = RM_PitRamp.Joins(map, c, up, RM_SuperdeepTrap.StepDepthAt(map, eng, c), RM_SuperdeepTrap.StepDepthAt(map, eng, up));
			return "RAMP " + a[0] + " rot=" + ri + " joins=" + joins + " gen=" + (eng?.ClimbGeneration ?? 0);
		}

		/// <summary>FLOWWORKS_PITFALL_FIX_HISTORY_NOT_SAVED proof surface. "pawnId;x,z": moves the pawn there with NO arrival
		/// handling (a forced displacement the detector has not judged yet; it judges it on its next pass against lastCell).
		/// Writes the pawn's position only. "SHOVE at=x,z".</summary>
		public static string ProofShove(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			Pawn p = map == null || a.Length != 2 ? null : PawnById(map, a[0]);
			if (p == null || !Cell(a[1], out IntVec3 c) || !c.InBounds(map))
			{
				return "REFUSED: arg must be pawnId;x,z of a spawned pawn and an in-bounds cell";
			}
			p.jobs?.StopAll();
			p.pather?.StopDead();
			p.Position = c;
			p.Notify_Teleported(false, false);
			return "SHOVE at=" + c.x + "," + c.z;
		}

		/// <summary>Trap state read. arg = pawn id: "TRAP descents=N lastCell=x,z|none pos=x,z held=b last=<newest descent>".
		/// Read-only.</summary>
		public static string ProofTrap(string pawnId)
		{
			Map map = Find.CurrentMap;
			Pawn p = map == null ? null : PawnById(map, pawnId);
			RM_SuperdeepTrapState st = RM_SuperdeepTrap.EngineOf(map)?.SuperdeepTrap;
			if (p == null || st == null)
			{
				return "REFUSED: no spawned pawn " + pawnId + " or no trap state";
			}
			string lc = st.LastCellOf(p, out IntVec3 c) ? c.x + "," + c.z : "none";
			string last = st.RecentDescents.Count > 0 ? st.RecentDescents[st.RecentDescents.Count - 1].Replace(' ', '_') : "-";
			return "TRAP descents=" + st.DescentCount + " lastCell=" + lc + " pos=" + p.Position.x + "," + p.Position.z
				+ " held=" + RM_SuperdeepTrap.IsHeld(p) + " last=" + last;
		}

		/// <summary>Capture down. arg = target pawn id: "VERDICT v held=b prisoner=b cell=x,z".</summary>
		public static string ProofCaptureDown(string pawnId)
		{
			Map map = Find.CurrentMap;
			Pawn p = map == null ? null : PawnById(map, pawnId);
			if (p == null)
			{
				return "REFUSED: no spawned pawn " + pawnId;
			}
			return "VERDICT " + RM_PitRooms.CaptureDownVerdict(p) + " held=" + RM_SuperdeepTrap.IsHeld(p)
				+ " prisoner=" + p.IsPrisonerOfColony + " cell=" + p.Position.x + "," + p.Position.z;
		}

		/// <summary>Lip service. arg "workerId;x,z;JobDefName": asks the PathFollower patch's own gate
		/// (ShouldServeFromLipFor) and the lip finder: "LIP serve=b kind=k lip=x,z lipInPit=b dist=d".</summary>
		public static string ProofLip(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length != 3 || !Cell(a[1], out IntVec3 target) || !target.InBounds(map))
			{
				return "REFUSED: arg must be workerId;x,z;JobDefName";
			}
			Pawn w = PawnById(map, a[0]);
			JobDef job = DefDatabase<JobDef>.GetNamedSilentFail(a[2]);
			if (w == null || job == null)
			{
				return "REFUSED: no worker " + a[0] + " or no JobDef " + a[2];
			}
			bool serve = RM_PitRooms.ShouldServeFromLipFor(w, job, target, out RM_PitRoomMath.LipKind kind);
			if (!serve)
			{
				return "LIP serve=False kind=" + kind;
			}
			if (!RM_PitRooms.TryFindLipCell(w, target, kind, out IntVec3 lip))
			{
				return "LIP serve=True kind=" + kind + " lip=none";
			}
			RM_MapComponent_Excavation ex = RM_SuperdeepTrap.EngineOf(map);
			if (ex == null)
			{
				return "REFUSED: no excavation engine on the current map";
			}
			return "LIP serve=True kind=" + kind + " lip=" + lip.x + "," + lip.z + " lipInPit="
				+ RM_PitRooms.IsPitFloor(map, ex, lip) + " dist=" + lip.DistanceTo(target).ToString("0.##");
		}

		/// <summary>Phase 8 pump. arg "x,z" reads; "x,z;pour" / "x,z;draw" flips the mode as the gizmo does.
		/// "PUMP running=b moved=n pour=b tank=def:units".</summary>
		public static string ProofPump(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || !Cell(a[0], out IntVec3 c) || !c.InBounds(map))
			{
				return "REFUSED: arg must be x,z[;pour|draw]";
			}
			Building_LiquidPump pump = PumpAt(map, c);
			if (pump == null)
			{
				return "REFUSED: no RM_LiquidPump at " + c;
			}
			if (a.Length > 1)
			{
				if (a[1] != "pour" && a[1] != "draw")
				{
					return "REFUSED: verb must be pour or draw, got " + a[1];
				}
				pump.pourMode = a[1] == "pour";
			}
			PropertyInfo running = AccessTools.Property(typeof(Building_LiquidPump), "Running");
			Building_LiquidTank tank = null;
			foreach (IntVec3 n in GenAdj.CellsAdjacent8Way(pump))
			{
				if (n.InBounds(map) && n.GetFirstBuilding(map) is Building_LiquidTank t)
				{
					tank = t;
					break;
				}
			}
			return "PUMP running=" + (running?.GetValue(pump) ?? "?") + " moved=" + pump.Moved + " pour=" + pump.pourMode
				+ " tank=" + (tank == null ? "none" : (tank.storedLiquid?.defName ?? "empty") + ":" + tank.storedUnits);
		}

		/// <summary>EXCAVATION_WALL_ART_1 carrier. arg "x,z": regenerates the cell's section layer and reads it.
		/// "WALLS visible=b verts=n" (verts = the layer's built geometry for that whole section).</summary>
		public static string ProofWallFaces(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || !Cell(arg, out IntVec3 c) || !c.InBounds(map))
			{
				return "REFUSED: arg must be x,z";
			}
			Section s = map.mapDrawer.SectionAt(c);
			SectionLayer layer = s?.GetLayer(typeof(SectionLayer_RMExcavationWalls));
			if (layer == null)
			{
				return "REFUSED: no SectionLayer_RMExcavationWalls on the section at " + c;
			}
			layer.Regenerate();
			int verts = 0;
			foreach (LayerSubMesh sm in layer.subMeshes)
			{
				verts += sm.verts.Count;
			}
			return "WALLS visible=" + layer.Visible + " verts=" + verts;
		}

		/// <summary>RIMMANDRAKE_REBUILD_FLOWWORKS_PITS_AS_RELATIVE_TERRAIN carrier. arg "x,z": is the walls mesh now drawn on the cell's
		/// section the one a fresh build makes, or at least marked for re-mesh? Reads the built geometry's fingerprint and whether
		/// the section is dirty for this layer, THEN regenerates and reads again.
		/// "WALLSTALE built=fp fresh=fp stale=b dirty=b verts=n" (stale: built != fresh; a stale mesh not marked dirty is the bug:
		/// a cut past 2 m that never re-meshed).</summary>
		public static string ProofWallFacesStale(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || !Cell(arg, out IntVec3 c) || !c.InBounds(map))
			{
				return "REFUSED: arg must be x,z";
			}
			Section s = map.mapDrawer.SectionAt(c);
			SectionLayer layer = s?.GetLayer(typeof(SectionLayer_RMExcavationWalls));
			if (layer == null)
			{
				return "REFUSED: no SectionLayer_RMExcavationWalls on the section at " + c;
			}
			// 1.6: a section's flag bits are handed to its layers' Dirty each frame (Verse.Section); pending = either
			bool dirty = layer.Dirty || (s.dirtyFlags & layer.relevantChangeTypes) != 0;
			string built = MeshPrint(layer, out int _);
			layer.Regenerate();
			layer.Dirty = false;   // this read rebuilt it: a later read must not see this cut's mark as the next cut's
			string fresh = MeshPrint(layer, out int verts);
			return "WALLSTALE built=" + built + " fresh=" + fresh + " stale=" + (built != fresh) + " dirty=" + dirty + " verts=" + verts;
		}

		/// <summary>A fingerprint of a layer's built geometry: every sub-mesh's vertices (to a thousandth of a cell) and colours.</summary>
		private static string MeshPrint(SectionLayer layer, out int verts)
		{
			ulong h = 1469598103934665603UL;
			verts = 0;
			foreach (LayerSubMesh sm in layer.subMeshes)
			{
				for (int i = 0; i < sm.verts.Count; i++)
				{
					Vector3 v = sm.verts[i];
					h = (h ^ (ulong)(long)Mathf.RoundToInt(v.x * 1000f)) * 1099511628211UL;
					h = (h ^ (ulong)(long)Mathf.RoundToInt(v.z * 1000f)) * 1099511628211UL;
					if (i < sm.colors.Count)
					{
						Color32 k = sm.colors[i];
						h = (h ^ (ulong)(k.r | k.g << 8 | k.b << 16 | k.a << 24)) * 1099511628211UL;
					}
				}
				verts += sm.verts.Count;
			}
			return h.ToString("x16");
		}

		/// <summary>WRITES. arg "x;z;w;h": every excavated cell in the rect is drained (fill 0) and filled back in to the
		/// surface through the engine's own FillIn, so a plot an earlier chain or run dug starts pristine (MEASURED
		/// 2026-10-06: destroy_batch + Soil paint left a previous run's 3x3 pit under pit_fill_effects' 1x1 poison pit,
		/// the pirate stood on a dry cell, "got {}"; wall_faces read 76 -> 76 verts on cells already cut). The rect's dig-find
		/// rolled depths are forgotten too (DIG_RESET_REPAIR_ROLLED_DEPTH_REMEMBERS: they are saved and only grow, so a
		/// re-dug cell found nothing). Every body's claim on the rect is released last (PLOT_D_BODY_PRUNE_STALE_SEA).
		/// "RESET cells=n levels=n rolled=n released=n bodies=n left=n".</summary>
		public static string ProofResetRect(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length != 4 || !int.TryParse(a[0], out int x) || !int.TryParse(a[1], out int z)
				|| !int.TryParse(a[2], out int w) || !int.TryParse(a[3], out int h))
			{
				return "REFUSED: arg must be x;z;w;h on the current map";
			}
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
			if (eng == null)
			{
				return "REFUSED: no excavation engine on the current map";
			}
			CellRect r = new CellRect(x, z, w, h).ClipInsideMap(map);
			int cells = 0, levels = 0, left = 0, dropped = 0;
			// ExcavatedDepthAt, not DepthAt: DepthAt reads a natural liquid cell as SUPERDEEP, and FillIn cannot raise it
			// (the plot's Soil repaint removes it). MEASURED 2026-10-06: plot F "cells=1 levels=8 left=1".
			foreach (IntVec3 c in r)
			{
				if (eng.ExcavatedDepthAt(c) == 0)
				{
					continue;
				}
				cells++;
				eng.TrySetDriverWaterDl(c, 0);
				for (int i = 0; i < RM_ExcavationDepth.MaxDigCeiling && eng.ExcavatedDepthAt(c) > 0; i++)
				{
					eng.FillIn(c);
					levels++;
				}
				if (eng.ExcavatedDepthAt(c) > 0)
				{
					left++;
				}
			}
			int rolled = eng.DigDiscovery?.ResetRolled(map, r) ?? 0;
			// PLOT_D_BODY_PRUNE_STALE_SEA: AFTER the fill-in (FillIn reattaches a dug bed square to its pond), release every
			// body's claim on the rect, so the next chain's pond here forms its own body instead of joining a far one.
			int released = eng.Stock?.ReleaseRect(map, r, eng, out dropped) ?? 0;
			// RIMMANDRAKE_INVALIDATE_SWIMSET_ON_PROOF_RESET: the swim set is re-derived and published now, so a restaged pit
			// never reads the old water's swum squares (and their walls) until the next swim refresh ticks
			int swum = eng.RefreshDugSwim(true);
			return "RESET cells=" + cells + " levels=" + levels + " rolled=" + rolled + " released=" + released
				+ " bodies=" + dropped + " swim=" + swum + " left=" + left;   // left= stays LAST (extensions._prep_plot reads endswith left=0)
		}

		/// <summary>The hose reel whose footprint holds <paramref name="c"/>, or null.</summary>
		private static Hose.CompHoseReel ReelAt(Map map, IntVec3 c)
		{
			Hose.RM_MapComponent_Hoses comp = map.GetComponent<Hose.RM_MapComponent_Hoses>();
			if (comp == null)
			{
				return null;
			}
			foreach (Hose.CompHoseReel r in comp.OrderedReels())
			{
				if (r?.parent != null && r.parent.Spawned && r.parent.OccupiedRect().Contains(c))
				{
					return r;
				}
			}
			return null;
		}

		/// <summary>PIPE_LEVELLING_BUILD_WATER_FINDS_ITS_LEVEL A4/A5. arg "x,z" (a cell of a hose reel's footprint): what the
		/// last levelling cycle did at that hose's open end, as the enum word RM_Levelling.StateOf holds (None = the end was in no
		/// link last cycle), plus the process counters. Read only. "LEVELLINK reel=id state=W role=R laid=b intakes=n outflows=n on=b
		/// cycles=n links=n moves=n movedDl=n", or "REFUSED: ...".</summary>
		public static string ProofLevelLink(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || !Cell(arg, out IntVec3 c) || !c.InBounds(map))
			{
				return "REFUSED: arg must be x,z on the current map";
			}
			Hose.CompHoseReel reel = ReelAt(map, c);
			if (reel == null)
			{
				return "REFUSED: no hose reel at " + c;
			}
			RM_LevelLinkState? s = Machinery.RM_Levelling.StateOf(map, reel);
			// why a rig makes no link (walk_gaps PONDS_* read linked=false three runs, 2026-10-22): the open ends on this reel's
			// networks, and the three switches RM_Levelling.Tick needs
			int intakes = Machinery.RM_LiquidNet.PortsOf(reel.parent, Machinery.RM_FreeEndRole.Intake).Count;
			int outflows = Machinery.RM_LiquidNet.PortsOf(reel.parent, Machinery.RM_FreeEndRole.Outflow).Count;
			bool on = Hose.RM_HoseSettings.gravityLevellingEnabled && Hose.RM_HoseSettings.enabled;
			return "LEVELLINK reel=" + reel.parent.thingIDNumber + " state=" + (s.HasValue ? s.Value.ToString() : "None")
				+ " role=" + reel.freeEndRole + " laid=" + reel.laid + " intakes=" + intakes + " outflows=" + outflows + " on=" + on
				+ " cycles=" + Machinery.RM_Levelling.Cycles + " links=" + Machinery.RM_Levelling.LastLinks
				+ " moves=" + Machinery.RM_Levelling.Moves + " movedDl=" + Machinery.RM_Levelling.MovedDl;
		}

		/// <summary>WRITES (it runs real levelling cycles). PIPE_LEVELLING_BUILD_WATER_FINDS_ITS_LEVEL A3: arg "n" (1..200) calls
		/// RM_Levelling.Tick on the current map n times back to back, timed by Stopwatch, with the managed heap read around each
		/// call (GC.GetTotalMemory(false): a lower bound; a collection inside a call makes that call's delta unreadable, so
		/// those calls are counted apart and left out). This is the cost of one pump cycle (every RM_PumpMath.CycleTicks
		/// ticks), not of a game tick: msPerTick = msAvg / cycleTicks. "LEVELPERF calls=n msAvg=f msMax=f msPerTick=f
		/// allocKBAvg=f allocCalls=n gcs=n links=n moves=n cycleTicks=n", or "REFUSED: ...".</summary>
		public static string ProofLevelPerf(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || !int.TryParse(arg, out int n) || n < 1 || n > 200)
			{
				return "REFUSED: arg must be n (1..200) on the current map";
			}
			var sw = new System.Diagnostics.Stopwatch();
			double total = 0, max = 0, allocKB = 0;
			int allocCalls = 0, gcs = 0, moves0 = Machinery.RM_Levelling.Moves;
			for (int i = 0; i < n; i++)
			{
				int gc0 = System.GC.CollectionCount(0);
				long mem0 = System.GC.GetTotalMemory(false);
				sw.Restart();
				Machinery.RM_Levelling.Tick(map);
				sw.Stop();
				long mem1 = System.GC.GetTotalMemory(false);
				double ms = sw.Elapsed.TotalMilliseconds;
				total += ms;
				max = System.Math.Max(max, ms);
				if (System.GC.CollectionCount(0) != gc0)
				{
					gcs++;
				}
				else
				{
					allocKB += (mem1 - mem0) / 1024.0;
					allocCalls++;
				}
			}
			double avg = total / n;
			System.Globalization.CultureInfo inv = System.Globalization.CultureInfo.InvariantCulture;
			return "LEVELPERF calls=" + n + " msAvg=" + avg.ToString("0.###", inv) + " msMax=" + max.ToString("0.###", inv)
				+ " msPerTick=" + (avg / RM_PumpMath.CycleTicks).ToString("0.#####", inv)
				+ " allocKBAvg=" + (allocCalls == 0 ? "NaN" : (allocKB / allocCalls).ToString("0.#", inv)) + " allocCalls=" + allocCalls
				+ " gcs=" + gcs + " links=" + Machinery.RM_Levelling.LastLinks + " moves=" + (Machinery.RM_Levelling.Moves - moves0)
				+ " cycleTicks=" + RM_PumpMath.CycleTicks;
		}

		/// <summary>PERF_SCENE_REMEASURE_BASINS_OFF_EDGE. Read only; arg ignored. The edge-sink gate the excavation pulse hands its
		/// kernel (RM_MapComponent_Excavation: flowKernel.edgeSinksEnabled = setting || AnyDrainEdge) and the map's running total
		/// of levels sunk off the edge, so a perf timing can show it ran with no off-map drain: gate False and sunk not rising.
		/// "DRAINGATE gate=b setting=b drainEdge=b sunk=f", or "REFUSED: ...".</summary>
		public static string ProofDrainGate(string arg)
		{
			Map map = Find.CurrentMap;
			RM_MapComponent_Excavation ex = map?.GetComponent<RM_MapComponent_Excavation>();
			if (ex == null)
			{
				return "REFUSED: no current map with an excavation component";
			}
			bool setting = RimMandrakeFlowWorksSettings.edgeSinksEnabled, drainEdge = MapControls.RM_MapControls.AnyDrainEdge(map);
			return "DRAINGATE gate=" + (setting || drainEdge) + " setting=" + setting + " drainEdge=" + drainEdge
				+ " sunk=" + ex.SinkTransferredTotal.ToString("0.###", System.Globalization.CultureInfo.InvariantCulture);
		}

		/// <summary>FLOWWORKS_PUMP_PORTS_REBUILD_ONE_PER_SIDE A4. arg "x,z" (the pump): per side N/E/S/W, what sits at that port.
		/// Each entry is reel:id:c|r (a reel's BODY on that side cell), free:id:c|r (a laid hose's free END on that side cell)
		/// or pipe (a rigid pipe there: pipes are no ports and never block one), '+'-joined, or none; c = the shipping
		/// HosePorts.Find/FindAt couples it to this pump, r = refused (the side is taken by a lower id). Hoses touching only a
		/// corner are counted apart (corner=n, cornerCoupled=n must be 0). Read only. "PUMPPORTS N=.. E=.. S=.. W=.. coupled=n
		/// corner=n cornerCoupled=n", or "REFUSED: ...".</summary>
		public static string ProofPumpPorts(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || !Cell(arg, out IntVec3 c) || !c.InBounds(map))
			{
				return "REFUSED: arg must be x,z on the current map";
			}
			Building_LiquidPump pump = PumpAt(map, c);
			if (pump == null)
			{
				return "REFUSED: no RM_LiquidPump at " + c;
			}
			Hose.RM_MapComponent_Hoses comp = map.GetComponent<Hose.RM_MapComponent_Hoses>();
			var sides = new System.Collections.Generic.List<string>[4];
			for (int s = 0; s < 4; s++)
			{
				sides[s] = new System.Collections.Generic.List<string>();
			}
			int coupled = 0, corner = 0, cornerCoupled = 0;
			CellRect pr = pump.OccupiedRect(), around = pr.ExpandedBy(1);
			// HOSE_END_FIX_CELL_SHORT_OF_PORT: each side's port is read off the footprint (RM_PumpPortMath.PortCell), as HosePorts does
			var port = new IntVec3[4];
			for (int s = 0; s < 4; s++)
			{
				Machinery.RM_PumpPortMath.PortCell(pr.minX, pr.minZ, pr.Width, pr.Height, pump.Position.x, pump.Position.z, s, out int px, out int pz);
				port[s] = new IntVec3(px, 0, pz);
			}
			if (comp != null)
			{
				foreach (Hose.CompHoseReel r in comp.OrderedReels())
				{
					if (r?.parent == null || !r.parent.Spawned)
					{
						continue;
					}
					string id = r.parent.thingIDNumber.ToString();
					CellRect body = r.parent.OccupiedRect();
					bool bodyCoupled = Hose.HosePorts.Find(r, out _, out _, out _) == pump;
					int bodySide = -1;
					for (int s = 0; s < 4; s++)
					{
						if (body.Contains(port[s]))
						{
							bodySide = s;
							break;
						}
					}
					if (bodySide >= 0)
					{
						sides[bodySide].Add("reel:" + id + ":" + (bodyCoupled ? "c" : "r"));
					}
					else if (body.Overlaps(around) && !body.Overlaps(pump.OccupiedRect()))
					{
						corner++;
						if (bodyCoupled) cornerCoupled++;
					}
					if (bodyCoupled)
					{
						coupled++;
					}
					if (r.laid && r.far.IsValid && comp.RelayOf(r) == null && around.Contains(r.far))
					{
						bool endCoupled = Hose.HosePorts.FindAt(map, r.far, r.parent, out _, out _) == pump;
						int endSide = Machinery.RM_PumpPortMath.SideOfPort(pr.minX, pr.minZ, pr.Width, pr.Height, pump.Position.x, pump.Position.z, r.far.x, r.far.z);
						if (endSide >= 0)
						{
							sides[endSide].Add("free:" + id + ":" + (endCoupled ? "c" : "r"));
						}
						else if (!pr.Contains(r.far))
						{
							corner++;
							if (endCoupled) cornerCoupled++;
						}
						if (endCoupled)
						{
							coupled++;
						}
					}
				}
			}
			for (int s = 0; s < 4; s++)
			{
				IntVec3 n = port[s];
				if (!n.InBounds(map))
				{
					continue;
				}
				foreach (Thing t in n.GetThingList(map))
				{
					if (Machinery.RM_LiquidNet.IsPipe(t))
					{
						sides[s].Add("pipe");
						break;
					}
				}
			}
			string[] names = { "N", "E", "S", "W" };
			var sb = new System.Text.StringBuilder("PUMPPORTS");
			for (int s = 0; s < 4; s++)
			{
				sb.Append(' ').Append(names[s]).Append('=').Append(sides[s].Count == 0 ? "none" : string.Join("+", sides[s]));
			}
			return sb.Append(" coupled=").Append(coupled).Append(" corner=").Append(corner).Append(" cornerCoupled=").Append(cornerCoupled).ToString();
		}

		/// <summary>WRITES. PIPE_LEVELLING_BUILD_WATER_FINDS_ITS_LEVEL A3 (perf) stager: arg "x;z;w;h;levels;waterM;FluidDef" digs
		/// every cell of the rect to <c>levels</c> notches through the engine's own Deepen (the bridge dig's call) and sets
		/// waterM metres of water in every square through TrySetDriverWaterDl (0 = dry). Two 40,000-square basins are staged in strips (one call per strip
		/// keeps the main-thread call short). "BASIN cells=n dug=n filled=n refused=n maxDepth=n", or "REFUSED: ...".</summary>
		/// <summary>RIMMANDRAKE_REDRAW_STEPPED_PIT_INNER_CLIFF_STOPS_SHORT_OF_THE_RIM: arg "on" | "off" sets the Mod Setting "Pit relief:
		/// shadows and depth shading" as the settings window would (the field, the push into RM_UnderLiquid, a re-mesh of the pit layers),
		/// so one staged map shows the look before the relief and after it. A bridge field write alone pushes nothing (the push runs
		/// only from the settings window). Reads back "PITRELIEF setting=b relief=b".</summary>
		public static string ProofPitRelief(string arg)
		{
			Map map = Find.CurrentMap;
			string a = (arg ?? "").Trim().ToLowerInvariant();
			if (map == null || (a != "on" && a != "off"))
			{
				return "REFUSED: arg must be on|off on a current map";
			}
			RimMandrakeFlowWorksSettings.pitSteppedReliefEnabled = a == "on";
			RimMandrakeFlowWorksSettings.PushUnderLiquid();
			map.mapDrawer.WholeMapChanged((ulong)MapMeshFlagDefOf.Terrain | RM_WaterLookDraw.LookFlag | RM_PitSunDraw.PitSunFlag);
			return "PITRELIEF setting=" + RimMandrakeFlowWorksSettings.pitSteppedReliefEnabled + " relief=" + RM_UnderLiquid.Relief;
		}

		public static string ProofStageBasin(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length != 7 || !int.TryParse(a[0], out int x) || !int.TryParse(a[1], out int z)
				|| !int.TryParse(a[2], out int w) || !int.TryParse(a[3], out int h) || !int.TryParse(a[4], out int levels)
				|| !double.TryParse(a[5], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out double waterM)
				|| w <= 0 || h <= 0 || levels <= 0 || waterM < 0 || waterM > levels * RM_Volume.MetresPerLevel + 1e-9)
			{
				return "REFUSED: arg must be x;z;w;h;levels;waterM;FluidDef with 0<=waterM<=levels*0.5 on the current map";
			}
			if ((long)w * h > 20000)
			{
				return "REFUSED: at most 20000 cells per call (stage in strips)";
			}
			FluidDef fluid = waterM > 0 ? DefDatabase<FluidDef>.GetNamedSilentFail(a[6]) : null;
			if (waterM > 0 && fluid == null)
			{
				return "REFUSED: no FluidDef " + a[6];
			}
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
			if (eng == null)
			{
				return "REFUSED: no excavation engine on the current map";
			}
			CellRect r = new CellRect(x, z, w, h);
			if (!r.FullyContainedWithin(new CellRect(0, 0, map.Size.x, map.Size.z)))
			{
				return "REFUSED: rect " + x + "," + z + " " + w + "x" + h + " leaves the map";
			}
			int cells = 0, dug = 0, filled = 0, refused = 0, maxDepth = 0;
			foreach (IntVec3 c in r)
			{
				cells++;
				int d = eng.ExcavatedDepthAt(c);
				for (int i = 0; i < levels && d < levels; i++)
				{
					int nd = eng.Deepen(c);
					if (nd <= d)
					{
						break;
					}
					d = nd;
				}
				if (d >= levels)
				{
					dug++;
				}
				maxDepth = System.Math.Max(maxDepth, d);
				long fillDl = (long)System.Math.Round(waterM / RM_LevelSolve.MetresPerUnit);
				if (fillDl > 0 || eng.WaterDlAt(c) > 0)
				{
					if (eng.TrySetDriverWaterDl(c, fillDl, fluid))
					{
						filled++;
					}
					else
					{
						refused++;
					}
				}
			}
			return "BASIN cells=" + cells + " dug=" + dug + " filled=" + filled + " refused=" + refused + " maxDepth=" + maxDepth;
		}
	}
}
