using System;
using System.Collections.Generic;
using RimMandrake.FlowWorks.LiquidTypes;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks.Machinery
{
	public class RM_FountainExtension : DefModExtension
	{
		public FountainDesign design = FountainDesign.TieredBowl;
		public long basinCapacityDl = 2000;
	}

	/// <summary>
	/// fountain_runs_and_returns + fountain_liquid_reads_by_motion (FlowWorks 0.2.0):
	/// Pipe-fed showpiece fountain supporting all FlowWorks liquids. Jet height rises with supply up to player-set
	/// maxHeadCells; basin catches fall and spills over its front V-notch into a surrounding ditch (returned by intake
	/// + pump) or ground; motion profiles distinguish water, chemfuel, mucus/slime, and tar; freezing follows each
	/// liquid's freezing point; motion off renders the painted fallback.
	/// </summary>
	public class Building_RM_Fountain : Building
	{
		public LiquidDef chosenLiquid;
		public float maxHeadCells = 1.5f;
		public LiquidDef activeLiquid;
		private LiquidDef basinLiquid;
		public float lastSupplyRatio;
		public RM_FountainLoopMath.FountainState loopState;

		public FountainDesign Design => def.GetModExtension<RM_FountainExtension>()?.design ?? FountainDesign.TieredBowl;
		public long BasinCapacityDl => def.GetModExtension<RM_FountainExtension>()?.basinCapacityDl ?? 2000;

		public override void SpawnSetup(Map map, bool respawningAfterLoad)
		{
			base.SpawnSetup(map, respawningAfterLoad);
			if (loopState.BasinDl > 0 && basinLiquid == null) basinLiquid = activeLiquid;
			loopState.BasinCapacityDl = BasinCapacityDl;
		}

		public override void ExposeData()
		{
			base.ExposeData();
			Scribe_Defs.Look(ref chosenLiquid, "rmChosenLiquid");
			Scribe_Values.Look(ref maxHeadCells, "rmMaxHeadCells", 1.5f);
			Scribe_Defs.Look(ref activeLiquid, "rmActiveLiquid");
			Scribe_Defs.Look(ref basinLiquid, "rmBasinLiquid");
			Scribe_Values.Look(ref lastSupplyRatio, "rmLastSupplyRatio", 0f);
			Scribe_Values.Look(ref loopState.BasinDl, "rmBasinDl", 0L);
			Scribe_Values.Look(ref loopState.SpilledDl, "rmSpilledDl", 0L);
		}

		public override void TickRare()
		{
			base.TickRare();
			if (!Spawned || Map == null || !RM_MachinerySettings.fountainEnabled)
			{
				lastSupplyRatio = 0f;
				loopState.JetHeightCells = 0f;
				return;
			}

			// Measure pump capacity and spendable tanks on this pipe network
			long pumpOfferDl = 0;
			bool rateOn = RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings.pumpRateEnabled;
			var workingPumps = new List<RimMandrake.FlowWorks.RM_PumpLedger>();   // bigger_pump_serves_more: a fountain draws on each pump's rate
			var stockByName = new Dictionary<string, int>();
			var byName = new Dictionary<string, LiquidDef>();
			Building_LiquidTank bestTank = null;
			foreach (RM_NetComponent c in RM_LiquidNet.Components(Map).ComponentsOf(this))
			{
				if (c.Refused) continue;
				foreach (object m in c.Machines)
				{
					if (m is Building_LiquidPump p && p.Spawned && p.Working)
					{
						workingPumps.Add(rateOn ? p.LedgerNow() : p.ledger);
					}
				}
				foreach (object tObj in c.Tanks)
				{
					if (!(tObj is Building_LiquidTank t) || !t.Spawned || t.Empty || !t.GivesToMachines) continue;
					stockByName.TryGetValue(t.storedLiquid.defName, out int cur);
					stockByName[t.storedLiquid.defName] = cur + t.storedUnits;
					byName[t.storedLiquid.defName] = t.storedLiquid;
				}
			}
			pumpOfferDl = RimMandrake.FlowWorks.RM_PumpRate.FountainOfferDl(workingPumps, rateOn);
			// "A fountain is never fed a fuel that the player did not choose": unset or with the picker off, it falls back to the
			// largest stock that is not a fuel (a flammable liquid, or one whose canal fluid burns), or to its own chosen liquid.
			string fallback = RM_LiquidPickerMath.FountainFallback(stockByName, chosenLiquid?.defName,
				n => byName.TryGetValue(n, out LiquidDef ld) && (ld.flammable || (ld.canalFluid != null && ld.canalFluid.fireKind != RM_FluidFireKind.None)));
			string pick = RM_LiquidPickerMath.ResolveOutletLiquid(
				RM_MachinerySettings.liquidPickerEnabled, chosenLiquid?.defName, stockByName, fallback);
			if (pick == null || !byName.TryGetValue(pick, out LiquidDef liq) || pumpOfferDl <= 0)
			{
				lastSupplyRatio = 0f;
				loopState.JetHeightCells = 0f;
				return;
			}
			foreach (Building_LiquidTank t in RM_LiquidNet.TanksFor(this))
			{
				if (!t.Empty && t.GivesToMachines && t.storedLiquid == liq)
				{
					bestTank = t;
					break;
				}
			}
			if (bestTank == null)
			{
				lastSupplyRatio = 0f;
				return;
			}

			var profile = RM_FountainLookMath.ProfileForLiquid(liq.defName);
			float ambientC = Position.GetTemperature(Map);
			bool hasDitch = AdjacentDitchCell(out IntVec3 ditchCell);
			loopState.DitchDl = 0;
			if (loopState.BasinDl > 0 && basinLiquid != liq)
			{
				float freezePoint = RM_FountainLookMath.ProfileForLiquid(basinLiquid?.defName).FreezePointC;
				if (basinLiquid == null || ambientC <= freezePoint || ambientC <= profile.FreezePointC)
				{
					lastSupplyRatio = 0f;
					loopState.JetHeightCells = 0f;
					return;
				}
				RouteNotch(basinLiquid, loopState.BasinDl, hasDitch, ditchCell);
				loopState.BasinDl = 0;
			}
			activeLiquid = liq;

			loopState.BasinCapacityDl = BasinCapacityDl;
			loopState.SourceTankDl = bestTank.storedUnits;
			long ditchBeforeCycle = loopState.DitchDl;
			loopState.ReturnTankDl = 0;
			long prevSource = loopState.SourceTankDl;

			RM_FountainLoopMath.StepCycle(ref loopState, Design, pumpOfferDl, 0, maxHeadCells,
				ambientC, profile.FreezePointC, true);

			int drawn = (int)Math.Max(0L, prevSource - loopState.SourceTankDl);
			RimMandrake.FlowWorks.RM_PumpRate.ChargeFountainDl(workingPumps, rateOn, drawn);   // the draw is spent from the pumps' rate (rate off: nothing)
			// a frozen cycle draws nothing, but the fountain is fed: its look reads the feed and shows ice, not a dry bowl
			lastSupplyRatio = RM_FountainLoopMath.LookSupplyRatio(loopState.Frozen, drawn, Math.Min(pumpOfferDl, prevSource));
			if (drawn > 0)
			{
				using var theftActor = RimMandrake.FlowWorks.Machinery.RM_LiquidTheft.As(this);
				bestTank.TryRemoveLiquid(drawn);
				basinLiquid = liq;
			}
			long notchDl = loopState.DitchDl - ditchBeforeCycle;
			loopState.DitchDl = ditchBeforeCycle;
			RouteNotch(liq, notchDl, hasDitch, ditchCell);
		}

		private void RouteNotch(LiquidDef liquid, long volumeDl, bool hasDitch, IntVec3 ditchCell)
		{
			if (volumeDl <= 0) return;
			if (hasDitch)
			{
				RM_MapComponent_Excavation eng = Map.GetComponent<RM_MapComponent_Excavation>();
				FluidDef fluid = liquid.canalFluid;
				if (eng != null && fluid != null)
				{
					long roomDl = eng.PourRoomDl(ditchCell, fluid, volumeDl);
					if (roomDl > 0 && eng.TryPourDl(ditchCell, fluid, roomDl))
					{
						volumeDl -= roomDl;
						loopState.DitchDl += roomDl;
					}
				}
			}
			IntVec3 ground = Position + IntVec3.South;
			if (!ground.InBounds(Map)) ground = Position;
			while (volumeDl > 0)
			{
				int spill = (int)Math.Min(volumeDl, int.MaxValue);
				RM_LiquidSpill.Spill(Map, ground, liquid, spill);
				loopState.SpilledDl += spill;
				volumeDl -= spill;
			}
		}

		private bool AdjacentDitchCell(out IntVec3 cell)
		{
			cell = IntVec3.Invalid;
			RM_MapComponent_Excavation eng = Map?.GetComponent<RM_MapComponent_Excavation>();
			if (eng == null) return false;
			IntVec3 south = Position + IntVec3.South;
			if (south.InBounds(Map) && eng.IsExcavated(south)) { cell = south; return true; }
			foreach (IntVec3 adj in GenAdj.CardinalDirections)
			{
				IntVec3 c = Position + adj;
				if (c.InBounds(Map) && eng.IsExcavated(c)) { cell = c; return true; }
			}
			return false;
		}

		/// <summary>The motion profile of the liquid this fountain jets now (water's when it jets none).</summary>
		public RM_FountainLookMath.LiquidMotionProfile DrawnProfile => RM_FountainLookMath.ProfileForLiquid(activeLiquid?.defName);

		/// <summary>The mode this fountain draws in now, from its own feed, its liquid's freezing point, the temperature at its square
		/// and the motion switch: what DrawAt draws, read by the live proof of fountain_liquid_reads_by_motion.</summary>
		public FountainRenderMode DrawnMode(out float ambientC)
		{
			ambientC = Map != null ? Position.GetTemperature(Map) : 20f;
			return RM_FountainLookMath.ResolveRenderMode(
				RM_MachinerySettings.fountainEnabled, RM_MachinerySettings.fountainMotionEnabled,
				lastSupplyRatio, ambientC, DrawnProfile.FreezePointC);
		}

		protected override void DrawAt(Vector3 drawLoc, bool flip = false)
		{
			base.DrawAt(drawLoc, flip);
			var profile = DrawnProfile;
			var mode = DrawnMode(out float ambientC);
			if (mode == FountainRenderMode.Dry) return;

			float y = drawLoc.y + Altitudes.AltInc * 2f;
			if (mode == FountainRenderMode.FrozenIce)
			{
				Material iceMat = SolidColorMaterials.SimpleSolidColorMaterial(new Color(0.84f, 0.92f, 0.98f, 0.85f));
				Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(drawLoc.x, y, drawLoc.z + 0.15f), Quaternion.identity, new Vector3(0.45f, 1f, 0.55f)), iceMat, 0);
				return;
			}
			Color col = activeLiquid != null ? activeLiquid.color : new Color(0.25f, 0.65f, 0.95f, 0.85f);
			int tick = Find.TickManager?.TicksGame ?? 0;
			float phase = mode == FountainRenderMode.PaintedFallback
				? RM_FountainLookMath.PaintedFrameIndex(tick) / 3f
				: RM_FountainLookMath.FramePhase(tick) / 60f;
			float jetH = Math.Max(0.12f, loopState.JetHeightCells * (0.90f + 0.10f * Mathf.Sin(phase * Mathf.PI * 2f)));
			float jetW = 0.14f * profile.RibbonWidthScale;
			Material jetMat = SolidColorMaterials.SimpleSolidColorMaterial(new Color(col.r, col.g, col.b, 0.85f));
			Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(drawLoc.x, y, drawLoc.z + 0.25f + jetH * 0.5f), Quaternion.identity, new Vector3(jetW, 1f, jetH)), jetMat, 0);
		}

		public override IEnumerable<Gizmo> GetGizmos()
		{
			foreach (Gizmo g in base.GetGizmos()) yield return g;
			if (Faction != Faction.OfPlayer) yield break;
			if (RM_MachinerySettings.liquidPickerEnabled)
			{
				yield return new Command_Action
				{
					defaultLabel = chosenLiquid == null ? "Set liquid: any" : "Liquid: " + chosenLiquid.LabelCap,
					defaultDesc = "Choose which liquid this fountain jets from the pipe network.",
					icon = ContentFinder<Texture2D>.Get("UI/Commands/SetTargetFuelLevel", false) ?? BaseContent.BadTex,
					action = () => RM_NetworkMonitor.OpenLiquidPickerMenu(chosenLiquid?.defName, true, picked => chosenLiquid = picked),
				};
			}
			yield return new Command_Action
			{
				defaultLabel = $"Max head: {maxHeadCells:0.00} c",
				defaultDesc = "Cap the fountain jet height (0.14 low, 0.50 medium, 1.50 open).",
				icon = ContentFinder<Texture2D>.Get("UI/Commands/TempRaise", false) ?? BaseContent.BadTex,
				action = () => maxHeadCells = maxHeadCells < 0.30f ? 0.50f : (maxHeadCells < 1.0f ? 1.50f : 0.14f),
			};
			if (RM_NetworkMonitor.NetworkHasMonitor(Map, this))
			{
				yield return RM_NetworkMonitor.PanelGizmo(Map, this);
			}
		}

		/// <summary>Read a staged fountain after a rare tick. setCap selects the low head setting for the scene.</summary>
		public static string ProofFountainHead(string arg)
		{
			Map map = Find.CurrentMap;
			string[] parts = arg?.Split(',');
			if (map == null || parts == null || parts.Length != 3
				|| !int.TryParse(parts[0], out int x) || !int.TryParse(parts[1], out int z))
				return "REFUSED: expected x,z,phase";
			IntVec3 cell = new IntVec3(x, 0, z);
			if (!cell.InBounds(map)) return "REFUSED: cell out of bounds";
			foreach (Thing thing in cell.GetThingList(map))
			{
				if (!(thing is Building_RM_Fountain fountain) || !fountain.Spawned) continue;
				if (parts[2] == "setCap") fountain.maxHeadCells = 0.14f;
				return FormattableString.Invariant($"FOUNTAINHEAD supply={fountain.lastSupplyRatio:R} head={fountain.loopState.JetHeightCells:R} cap={fountain.maxHeadCells:R}");
			}
			return "REFUSED: no fountain at cell";
		}

		/// <summary>Live proof readout for scene_fountain_loop.</summary>
		public static string ProofFountainLoop(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null) return "REFUSED: no map";
			float hLow = RM_FountainLoopMath.JetHeightForSupply(FountainDesign.TieredBowl, 0.5f, 1.5f, false);
			float hHigh = RM_FountainLoopMath.JetHeightForSupply(FountainDesign.TieredBowl, 4.5f, 1.5f, false);
			float hCap = RM_FountainLoopMath.JetHeightForSupply(FountainDesign.TieredBowl, 4.5f, 0.14f, false);
			var st = new RM_FountainLoopMath.FountainState { SourceTankDl = 10000, BasinCapacityDl = 1000 };
			for (int i = 0; i < 6; i++)
				RM_FountainLoopMath.StepCycle(ref st, FountainDesign.TieredBowl, 1000, 800, 1.5f, 20f, 0f, true);
			bool rises = hHigh > hLow;
			bool capped = hCap <= 0.1401f;
			bool conserved = st.TotalAccountedDl == 10000 && st.ReturnTankDl > 0;
			int spawned = 0;
			foreach (Thing b in map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial))
			{
				if (b is Building_RM_Fountain && b.Spawned) spawned++;
			}
			return $"FOUNTAINLOOP spawned={spawned} rises={(rises ? 1 : 0)} capped={(capped ? 1 : 0)} conserved={(conserved ? 1 : 0)} returned={st.ReturnTankDl}";
		}

		/// <summary>Live proof readout for scene_fountain_liquids (FlowWorks 0.2.0 fountain_liquid_reads_by_motion): the staged fountain at
		/// "x,z[;choose=LiquidDef]" as it draws now: the liquid it jets, that liquid's motion kind, the mode it draws in, its feed, the
		/// temperature at its square and its freezing point. "choose" sets the fountain's liquid pick first (the gizmo's own field).
		/// -> "FOUNTAINLIQUIDS liquid=.. kind=.. mode=.. supply=.. ambient=.. freezeC=.. ribbon=.. head=.."</summary>
		public static string ProofFountainLiquids(string arg)
		{
			Map map = Find.CurrentMap;
			string[] parts = (arg ?? "").Split(';');
			string[] xz = parts[0].Split(',');
			if (map == null || xz.Length != 2 || !int.TryParse(xz[0], out int x) || !int.TryParse(xz[1], out int z))
				return "REFUSED: expected x,z[;choose=LiquidDef]";
			var cell = new IntVec3(x, 0, z);
			if (!cell.InBounds(map)) return "REFUSED: cell out of bounds";
			foreach (Thing thing in cell.GetThingList(map))
			{
				if (!(thing is Building_RM_Fountain f) || !f.Spawned) continue;
				for (int i = 1; i < parts.Length; i++)
				{
					if (!parts[i].StartsWith("choose=", StringComparison.Ordinal)) continue;
					LiquidDef pick = DefDatabase<LiquidDef>.GetNamedSilentFail(parts[i].Substring(7));
					if (pick == null) return "REFUSED: no liquid " + parts[i].Substring(7);
					f.chosenLiquid = pick;
				}
				var profile = f.DrawnProfile;
				FountainRenderMode mode = f.DrawnMode(out float ambient);
				return FormattableString.Invariant($"FOUNTAINLIQUIDS liquid={f.activeLiquid?.defName ?? "-"} kind={profile.Kind} mode={mode} supply={f.lastSupplyRatio:0.###} ambient={ambient:0.#} freezeC={profile.FreezePointC:0.#} ribbon={profile.RibbonWidthScale:0.###} head={f.loopState.JetHeightCells:0.###}");
			}
			return "REFUSED: no fountain at cell";
		}
	}
}
