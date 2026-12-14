using System;
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;
using RimMandrake.FlowWorks.Machinery;
using static RimMandrake.FlowWorks.RM_SheetMath;

namespace RimMandrake.FlowWorks.Sheet
{
	/// <summary>CANAL_OVERFLOW_BUILD_EVERY_PUDDLE_AUDITED, Stage 1: the engine layer of canal overflow
	/// (design/RimMandrake/canal_overflow_flooding_2026-10-21.md §3 Option C as amended by §6; owner answers §5).
	///
	/// The sheet of water standing ABOVE ground on undug squares, in whole decilitres, run by the Verse-free kernel
	/// <see cref="RM_SheetMath"/> on the depth engine's own pulse (RM_MapComponent_Excavation.DoPulse calls
	/// <see cref="EnginePulse"/>). This class only maps the map onto the kernel and the kernel's transfers back onto the
	/// engine:
	/// - <b>Topology</b> is read from authoritative state each pulse (§6 item 7: dug grid, the stock's bodies, base and
	///   foundation layers, the edifice), never from a picture, over the wet cells dilated by sweeps + 1.
	/// - <b>Spills</b> (D1/D2: pump, rain, fill-in) enter at the lips nearest the inflow (§6 item 8) through
	///   <see cref="Offer"/> / <see cref="Probe"/>: offer → accepted dL, the caller debits exactly that (§6 item 1).
	///   Refused water is refused back to the inflow (back-pressure), never destroyed.
	/// - <b>Return</b> into a dug channel or a limited pond is the engine's own atomic pour / return leg
	///   (<see cref="RM_SheetMath.World.Credit"/>); a limitless body is the disclosed "joined the lake" (D6).
	/// - <b>Losses</b> (D6, disclosed): soak by the base ground's class, evaporation by temperature and roof. Mod Settings
	///   rates (RM_SheetSettings), the placeholders kept as defaults (owner card 2026-10-22), tuned on the walk.
	/// - <b>Picture</b>: overlay only (§6 item 2): <see cref="SectionLayer_RMSheetWater"/>. No temp terrain is written, so no vanilla
	///   side effect fires from a picture; the effects (crops, wading, fire) read the sheet grid itself (<see cref="Effects"/>).
	///
	/// Every FlowWorks liquid spills (owner 2026-10-22: <i>"Build for all flowworks liquids."</i>), each by its own FluidDef
	/// (RM_SheetFluidMath.RuleFor); different liquids never mix (a square or body holding another refuses); burnable spills
	/// spread and burn (D5, RM_SheetFire.cs). Saved: the kernel's whole continuation state (§6 item 4) plus this map's sheet
	/// fluid palette (its own, never the engine's compacting palette).</summary>
	public partial class RM_MapComponent_Sheet : MapComponent
	{
		// Loss rates (cm a day) per ground class / weather, never per biome (§3 step 4): Mod Settings (RM_SheetSettings), the
		// placeholder values kept as the defaults by owner card 2026-10-22, to be tuned on the walk.
		public const float EvapMaxFactor = 3f;
		private const int MaxLips = 16, LipWalkCap = 4096;

		private State state;
		private World world;
		private readonly Params prm = new Params();
		private List<FluidDef> fluids = new List<FluidDef>();
		private int[] stamp;
		private int stampId;
		private KindMemory kinds;     // what each cell was last classified as (saved: a load continues the wakes exactly)
		private byte[] loadedKinds;   // read by ExposeData, applied when Ensure builds the world
		private readonly PulseReport rep = new PulseReport();
		private RM_MapComponent_Excavation ex;

		public RM_MapComponent_Sheet(Map map) : base(map)
		{
		}

		public int WetCells => state?.WetCount ?? 0;

		/// <summary>RAIN_REVIEW_FIX_SLUICES_AND_OVERFILL (LOW9): every decilitre standing on the sheet, for the L0 ledger.</summary>
		public long StandingDl => state?.Standing ?? 0;

		private RM_MapComponent_Excavation Engine => ex ?? (ex = map.GetComponent<RM_MapComponent_Excavation>());

		private static FluidDef Water => RimMandrakeFlowWorks_DefOf.RM_Fluid_Water;

		private static readonly int[] DX = { 0, 1, 0, -1 }, DZ = { 1, 0, -1, 0 }; // the kernel's N, E, S, W

		// ── state ──

		private void Ensure()
		{
			int w = map.Size.x, h = map.Size.z;
			if (state == null || state.W != w || state.H != h)
			{
				if (state != null && state.WetCount > 0)
				{
					Log.Error("[RimMandrake.FlowWorks] sheet water state does not match this map's size; purging it (disclosed): "
						+ RM_Volume.FormatLitres(PurgeAll(state) / (double)RM_Volume.UnitsPerLitre));
				}
				uint salt = (uint)Gen.HashCombineInt(Find.World?.info?.Seed ?? 0, map.uniqueID);
				state = new State(w, h, salt);
			}
			if (world == null || world.W != w || world.H != h)
			{
				world = new World(w, h);
				for (int c = 0; c < w * h; c++)
				{
					world.Kinds[c] = Kind.Blocked; // a cell is Blocked until classified this pulse (fail closed)
				}
				world.Credit = Credit;
				stamp = new int[w * h];
				stampId = 0;
				kinds = new KindMemory(w * h);
				if (loadedKinds != null)
				{
					try
					{
						kinds = KindMemory.Load(loadedKinds, w * h);
					}
					catch (Exception e)
					{
						// not water: only which cells wake first after this load (each cell's next look is a first look)
						Log.Warning("[RimMandrake.FlowWorks] spilled-water wake record in this save could not be read (" + e.Message
							+ "); the first pulse after this load may differ from an uninterrupted game. No water is lost.");
					}
					loadedKinds = null;
				}
			}
			SyncParams();
		}

		private void SyncParams()
		{
			// Stage 3: the kernel's numbers are the Mod Settings (defaults = shipped). A lowered cap or wet-square limit only
			// refuses NEW water (the kernel never cuts a cell down to a cap: D10, §6 item 5).
			prm.CropKillPulses = RM_SheetMath.CropKillPulsesFor(RM_SheetSettings.cropDrownPulses, RimMandrakeFlowWorksSettings.PulseIntervalTicks);
			prm.SheetCapDl = Math.Max(DlPerCm, RM_SheetSettings.sheetCapCm * DlPerCm);
			prm.MaxWetCells = Math.Max(1, RM_SheetSettings.maxWetSquares);
			prm.RetentionDl = RetentionFromSettings();
			prm.MinReceiveDl = Math.Max(1, prm.RetentionDl / 2);
			prm.SweepsPerPulse = Mathf.Clamp(RM_SheetSettings.sweepsPerPulse, 1, 12);
			prm.DoorLeakPermille = Mathf.Clamp(RM_SheetSettings.doorLeakPercent, 0, 100) * 10;
			float pulsesPerDay = GenDate.TicksPerDay / (float)RimMandrakeFlowWorksSettings.PulseIntervalTicks;
			for (int k = 0; k < fluids.Count; k++)
			{
				FluidDef f = fluids[k];
				// all liquids (owner 2026-10-22): each follows its own FluidDef; a liquid gone from the mod set keeps draining
				world.Fluids[k + 1] = f == null
					? new FluidRule { InfiltrationPermille = 1000, EvaporationPermille = 1000, NeverFreezes = true }
					: RM_SheetFluidMath.RuleFor(Burnable(f), f.hot, f.slipperiness > 0f, f.ticksPerTile, f.sheetSoakPercent,
						f.sheetEvaporationPercent);
				if (f != null && f.sheetBoilCmPerHour > 0f)
				{
					FluidRule r = world.Fluids[k + 1];
					r.BoilMilliDl = RM_SheetFluidMath.BoilMilliDlPerPulse(f.sheetBoilCmPerHour, DlPerCm, pulsesPerDay);
					r.BoilAboveDeciC = Mathf.RoundToInt(f.sheetBoilPointC * 10f);
					world.Fluids[k + 1] = r;
				}
			}
		}

		private byte Key(FluidDef f)
		{
			int i = fluids.IndexOf(f);
			if (i < 0)
			{
				if (fluids.Count >= 255)
				{
					return 0;
				}
				fluids.Add(f);
				i = fluids.Count - 1;
				if (world != null)
				{
					SyncParams();
				}
			}
			return (byte)(i + 1);
		}

		private FluidDef FluidOf(byte key) => key == 0 || key > fluids.Count ? null : fluids[key - 1];

		// ── topology (§6 item 7: authoritative layers, never the picture) ──

		/// <summary>GPT deep review 2026-10-22 #7: a cell whose kind changes (a wall removed, a door built) wakes itself and its
		/// neighbours, else a settled, lossless puddle slept on beside newly open ground. FLOWWORKS_SHEETS_DIAGNOSE_LOAD_DIVERGES:
		/// "changed" is read from the saved KindMemory, never from world.Kinds (rebuilt all-Blocked by a load, so every load
		/// used to wake every wet ring and split the trajectory from an uninterrupted game).</summary>
		private void Classify(int idx)
		{
			ClassifyCell(idx);
			if (kinds.Changed(idx, world.Kinds[idx]) && state != null)
			{
				RM_SheetMath.WakeAround(state, world, idx);
			}
		}

		private void ClassifyCell(int idx)
		{
			IntVec3 c = map.cellIndices.IndexToCell(idx);
			RM_MapComponent_Excavation e = Engine;
			world.RoomDl[idx] = 0;
			world.BodyFluid[idx] = 0;
			world.SoakMilliDl[idx] = 0;
			world.EvapMilliDl[idx] = 0;
			int cellQ = KernelTempAt(c);   // sixteenths of a °C: the only temperature the kernel sees (RM_SheetTemp)
			world.TempDeciC[idx] = RM_SheetTemp.DeciC(cellQ);
			Building edifice = map.edificeGrid[idx];
			if (e != null && e.IsExcavated(c))
			{
				FluidDef held = e.FluidAt(c);
				// a shut sluice's square receives too: its panel seals one edge (RIMMANDRAKE_SEAL_SLUICE_AT_ITS_PANEL_NOT_ITS_SQUARE),
				// and the engine's pour walk honours that edge
				world.Kinds[idx] = Kind.Receiver;
				world.RoomDl[idx] = int.MaxValue / 4; // the engine's pour decides (World.Credit)
				world.BodyFluid[idx] = held == null ? (byte)0 : Key(held); // another liquid refuses (the kernel's Compatible)
				return;
			}
			// RAIN_REVIEW_FIX_SLUICES_AND_OVERFILL (MED7): a shut sluice on a pond or natural-water square holds the sheet off it
			// (displacement and RunIntoBeds already respect it), so the return leg never pours through it.
			bool shutHere = RM_FlowDoorRules.SealsLiquid(edifice);
			RM_LiquidBody body = e?.Stock?.IndexedBodyAt(map, c);
			if (body != null)
			{
				if (shutHere)
				{
					world.Kinds[idx] = Kind.Blocked;
					return;
				}
				FluidDef bf = body.fluid ?? e.ActiveFluid;
				world.Kinds[idx] = body.limitless ? Kind.Sink : Kind.Receiver;
				world.RoomDl[idx] = int.MaxValue / 4; // the return leg decides (World.Credit)
				world.BodyFluid[idx] = bf == null ? (byte)0 : Key(bf); // a pond of another liquid refuses (fluids never mix)
				return;
			}
			TerrainDef baseT = map.terrainGrid.BaseTerrainAt(c);
			if (baseT != null && baseT.IsWater)
			{
				if (shutHere)
				{
					world.Kinds[idx] = Kind.Blocked;
					return;
				}
				// natural water the stock does not track: it absorbs the sheet like a limitless body (disclosed)
				world.Kinds[idx] = Kind.Sink;
				world.BodyFluid[idx] = Key(Water);
				return;
			}
			if (edifice != null)
			{
				if (RM_FlowDoorRules.IsFlowDoor(edifice) || edifice is Frame)
				{
					world.Kinds[idx] = RM_FlowDoorRules.LetsLiquidThrough(edifice) ? Kind.Grate : Kind.Blocked;
				}
				else
				{
					world.Kinds[idx] = edifice is Building_Door ? Kind.Door : Kind.Blocked; // D4: doors leak slowly
				}
				if (world.Kinds[idx] == Kind.Blocked)
				{
					return;
				}
			}
			else if (map.terrainGrid.FoundationAt(c) != null)
			{
				world.Kinds[idx] = Kind.Blocked;
				return;
			}
			else
			{
				TerrainDef top = map.terrainGrid.TopTerrainAt(c);
				world.Kinds[idx] = top != null && top.passability == Traversability.Impassable ? Kind.Blocked : Kind.Open;
				if (world.Kinds[idx] == Kind.Blocked)
				{
					return;
				}
			}
			float pulsesPerDay = GenDate.TicksPerDay / (float)RimMandrakeFlowWorksSettings.PulseIntervalTicks;
			float soakCm = SoakCmAt(c);
			world.SoakMilliDl[idx] = Mathf.RoundToInt(soakCm * DlPerCm * 1000f / pulsesPerDay);
			world.EvapMilliDl[idx] = RM_SheetTemp.EvapMilliDl(cellQ, RM_SheetSettings.dryCmPerDayAt20C, EvapMaxFactor,
				map.roofGrid.Roofed(c) ? RM_SheetSettings.roofedDryPercent / 100f : 1f, DlPerCm, pulsesPerDay);
		}

		private static Func<GameConditionManager, float> conditionOffset;
		private static bool conditionOffsetLooked;
		private int outdoorTick = int.MinValue;
		private float outdoorC;

		/// <summary>FLOWWORKS_SHEETS_DIAGNOSE_LOAD_DIVERGES, second cause: the temperature the kernel reads for a cell (freezing
		/// and evaporation), from saved state only, so a load continues the same trajectory. The game's own reading is not:
		/// an outdoor room's temperature is copied every 120 ticks from a 60-tick outdoor cache whose phase restarts on every
		/// load (TileTemperaturesComp.CheckCache), and a save keeps room temperatures cut to 1/16 °C (TemperatureVacuumSaveLoad).
		/// Outdoors (no room, or a room that uses the outdoor temperature) this is the tile's temperature at this very tick plus
		/// the map's game-condition offsets: the value the game's cache holds, without its lag. Indoors it is the room's
		/// temperature on the save's own 1/16 °C grid, so the reading at a save and after its load agree (an indoor room that
		/// later crosses a 1/16 °C step a few ticks apart in the two runs can still split them: disclosed, not hidden).
		/// CANAL_OVERFLOW round 3: EVERY path is quantised at read to the save's grid (RM_SheetTemp.ToSixteenths) and returned
		/// as the integer, so nothing downstream can see a finer value than a load would; and a save snaps the indoor room
		/// trackers to that same grid (SnapTemperaturesForSave), so at the save tick the live game holds what its load reads.
		/// It cannot keep them together after it (review 2026-11-01): a load rebuilds each indoor room's tracker with a freshly
		/// Rand-shuffled equalizeCells and cycleIndex 0 (RoomTempTracker.RegenerateEqualizeCells; neither is saved), so vanilla's
		/// wall equalization moves an indoor room's temperature differently live and loaded. Only the outdoor path is
		/// save/load-exact, and only because a save also snaps the map tile's base temperature to the 0.1 °C the save writes
		/// (round 4: a never-saved world read ~0.03 °C off its own load at the same tick); ProofSheetHash counts wet squares in an indoor room (indoorWet) so a split there is named, not hidden.</summary>
		private int KernelTempAt(IntVec3 c)
		{
			Room room = c.GetRoom(map);
			if (room == null || room.UsesOutdoorTemperature)
			{
				return RM_SheetTemp.ToSixteenths(OutdoorExactC());
			}
			return RM_SheetTemp.ToSixteenths(GenTemperature.GetTemperatureForCell(c, map)); // the save's grid (TempFloatToShort)
		}

		/// <summary>CANAL_OVERFLOW round 3 (diag_loadtwice: the cell read 7.0745 °C live, 7.0625 °C after its load). A save keeps
		/// each room's temperature cut to 1/16 °C and a load restarts the world's outdoor-temperature cache; the live game kept
		/// the finer value and the old cache phase, so it continued from a state its own save does not hold. While spilled
		/// liquid stands, saving makes the live game hold what the load will read: every indoor room's temperature is cut to
		/// the save's grid (the very value written, so idempotent and at most 1/16 °C), and the outdoor cache is cleared as a
		/// load leaves it (it refills on the next read). Outdoor rooms are left alone: the kernel reads outdoors from
		/// OutdoorExactC, not their trackers (a load sets them to the 1/16 grid too until their next equalize, which only an
		/// indoor neighbour's wall equalization can see: the indoor limit above).</summary>
		private void SnapTemperaturesForSave()
		{
			try
			{
				foreach (Room room in map.regionGrid.AllRooms)
				{
					if (room == null || room.Dereferenced || room.UsesOutdoorTemperature)
					{
						continue;
					}
					room.Temperature = RM_SheetTemp.Quantise(room.Temperature);
				}
				// round 4: the outdoor reading starts from the planet tile's base temperature, which a save keeps to 0.1 °C;
				// a world not yet saved holds the finer worldgen value, so the live game read ~0.03 °C off its own load
				if (map.Tile.Valid && Find.WorldGrid != null)
				{
					RimWorld.Planet.Tile tile = Find.WorldGrid[map.Tile];
					if (tile != null)
					{
						tile.temperature = RM_SheetTemp.TileTempSaveGrid(tile.temperature);
					}
				}
				Find.World?.tileTemperatures?.ClearCaches();
			}
			catch (Exception e)
			{
				Log.Warning("[RimMandrake.FlowWorks] spilled water could not align room temperatures with the save (" + e.Message
					+ "); a save/load may continue slightly differently. No water is lost.");
			}
		}

		private float OutdoorExactC()
		{
			int now = Find.TickManager.TicksAbs;
			if (now == outdoorTick)
			{
				return outdoorC;
			}
			outdoorTick = now;
			if (map.Biome?.constantOutdoorTemperature != null || map.IsPocketMap || Find.World?.tileTemperatures == null)
			{
				return outdoorC = map.mapTemperature.OutdoorTemp; // a constant: no cache, nothing to split
			}
			if (!conditionOffsetLooked)
			{
				conditionOffsetLooked = true;
				try
				{
					System.Reflection.MethodInfo m = HarmonyLib.AccessTools.Method(typeof(GameConditionManager), "AggregateTemperatureOffset");
					if (m != null)
					{
						conditionOffset = HarmonyLib.AccessTools.MethodDelegate<Func<GameConditionManager, float>>(m);
					}
				}
				catch (Exception e)
				{
					Log.Warning("[RimMandrake.FlowWorks] spilled water could not read the game-condition temperature offset (" + e.Message
						+ "); it reads the game's cached outdoor temperature, so a save/load may continue slightly differently.");
				}
			}
			if (conditionOffset == null)
			{
				return outdoorC = map.mapTemperature.OutdoorTemp;
			}
			return outdoorC = Find.World.tileTemperatures.OutdoorTemperatureAt(map.Tile, now) + conditionOffset(map.gameConditionManager);
		}

		/// <summary>Soak by the ground's class (§3 step 4: sand/soil/gravel high→low; rock, constructed floor, ice, mud, marsh
		/// and water take 0). PROVISIONAL.</summary>
		public static float SoakCmPerDay(TerrainDef t)
		{
			if (t == null || t.IsWater || t.passability == Traversability.Impassable)
			{
				return 0f;
			}
			string n = t.defName ?? "";
			if (n == RM_SwaleFloorMath.SwaleTerrainDefName)
			{
				return RM_SwaleFloorMath.SoakCmPerDay(true, RM_SheetSettings.soakCmPerDaySoil);
			}
			if (n.IndexOf("Mud", StringComparison.OrdinalIgnoreCase) >= 0 || n.IndexOf("Marsh", StringComparison.OrdinalIgnoreCase) >= 0
				|| n.IndexOf("Ice", StringComparison.OrdinalIgnoreCase) >= 0)
			{
				return 0f;
			}
			if (n.IndexOf("Sand", StringComparison.OrdinalIgnoreCase) >= 0)
			{
				return RM_SheetSettings.soakCmPerDaySand;
			}
			if (t.fertility >= 0.5f)
			{
				return RM_SheetSettings.soakCmPerDaySoil;
			}
			return t.fertility > 0f ? RM_SheetSettings.soakCmPerDayGravel : 0f; // fertility 0: rock, smooth stone
		}

		/// <summary>Classify every cell the kernel can touch this pulse: the wet cells and, through sheet-holding cells, the
		/// next sweeps + 1 rings (a sweep moves water one cell; levelling and return read one further).</summary>
		private void RefreshAround()
		{
			kinds.NextGeneration();
			stampId++;
			if (stampId == int.MaxValue)
			{
				Array.Clear(stamp, 0, stamp.Length);
				stampId = 1;
			}
			var frontier = new List<int>(state.Occ);
			foreach (int c in frontier)
			{
				stamp[c] = stampId;
				Classify(c);
			}
			int W = state.W, H = state.H;
			var next = new List<int>();
			for (int ring = 0; ring <= prm.SweepsPerPulse; ring++)
			{
				next.Clear();
				foreach (int c in frontier)
				{
					if (!World.HoldsSheet(world.Kinds[c]))
					{
						continue;
					}
					int x = c % W, z = c / W;
					for (int d = 0; d < 4; d++)
					{
						int nx = x + DX[d], nz = z + DZ[d];
						if (nx < 0 || nz < 0 || nx >= W || nz >= H)
						{
							continue;
						}
						int n = nz * W + nx;
						if (stamp[n] == stampId)
						{
							continue;
						}
						stamp[n] = stampId;
						Classify(n);
						next.Add(n);
					}
				}
				var swap = frontier;
				frontier = next;
				next = swap;
			}
		}

		/// <summary>World.Credit: the engine's own atomic transfer into a dug channel (its pour walk) or a limited pond (its
		/// return leg). Returns the dL it took; the kernel debits exactly that.</summary>
		private int Credit(int idx, int want, byte fluidKey)
		{
			RM_MapComponent_Excavation e = Engine;
			FluidDef f = FluidOf(fluidKey);
			if (e == null || f == null || want <= 0)
			{
				return 0;
			}
			IntVec3 c = map.cellIndices.IndexToCell(idx);
			if (e.IsExcavated(c))
			{
				FluidDef held = e.FluidAt(c);
				if (!RM_StockMath.FluidsCompatible(held != null, held, f))
				{
					return 0; // different liquids never mix
				}
				// a brimming square means a brimming body (one level surface per body): skip the walk
				if (e.WaterDlAt(c) >= e.DepthAt(c) * (long)RM_LevelSolve.U)
				{
					return 0;
				}
				long room = e.PourRoomDl(c, f, want);
				return room > 0 && e.TryPourDl(c, f, room) ? (int)room : 0;
			}
			long back = e.ReturnRoomDl(c, f, want);
			return back > 0 && e.TryReturnDl(c, f, back) ? (int)back : 0;
		}

		// ── spills (§6 items 1 and 8) ──

		/// <summary>Lips nearest the inflow first: a walk outward through the connected dug body from <paramref name="origin"/>
		/// (the pump's outlet, the rained-on square, the filled-in square); every sheet-holding undug neighbour it meets is a lip.
		/// The origin itself is a lip when it is undug (a filled-in square). Classifies what it meets.</summary>
		private int[] FindLips(IntVec3 origin, FluidDef fluid)
		{
			RM_MapComponent_Excavation e = Engine;
			var lips = new List<int>(MaxLips);
			if (e == null || !origin.InBounds(map))
			{
				return lips.ToArray();
			}
			int W = state.W, H = state.H;
			int start = map.cellIndices.CellToIndex(origin);
			var seen = new HashSet<int> { start };
			var queue = new Queue<int>();
			if (e.IsExcavated(origin))
			{
				queue.Enqueue(start);
			}
			else
			{
				Classify(start);
				if (World.HoldsSheet(world.Kinds[start]))
				{
					lips.Add(start);
				}
				queue.Enqueue(start); // the filled-in square's dug neighbours are the body it left
			}
			int walked = 0;
			while (queue.Count > 0 && lips.Count < MaxLips && walked++ < LipWalkCap)
			{
				int p = queue.Dequeue();
				int x = p % W, z = p / W;
				for (int d = 0; d < 4 && lips.Count < MaxLips; d++)
				{
					int nx = x + DX[d], nz = z + DZ[d];
					if (nx < 0 || nz < 0 || nx >= W || nz >= H)
					{
						continue;
					}
					int n = nz * W + nx;
					if (!seen.Add(n))
					{
						continue;
					}
					IntVec3 nc = map.cellIndices.IndexToCell(n);
					if (e.IsExcavated(nc))
					{
						FluidDef held = e.FluidAt(nc);
						if (!RM_FlowDoorRules.SealsStep(map, p, n, d) && RM_StockMath.FluidsCompatible(held != null, held, fluid))
						{
							queue.Enqueue(n);
						}
						continue;
					}
					Classify(n);
					if (World.HoldsSheet(world.Kinds[n]))
					{
						lips.Add(n);
					}
				}
			}
			return lips.ToArray();
		}

		/// <summary>The master switch, the per-inflow switch (stage 3), the depth engine, and the fluid: water, or any other
		/// FlowWorks liquid while "other liquids spill" is on (owner 2026-10-22: <i>"Build for all flowworks liquids."</i>).
		/// <paramref name="force"/>: the dev pour's overflow (RM_GodLiquid.PourOverflow) goes in whatever the switches say.</summary>
		private bool Accepts(FluidDef fluid, Source from, bool force = false) =>
			RM_SheetMath.AcceptsSpill(RM_SheetSettings.SpillsFrom(from), RimMandrakeFlowWorksSettings.DepthEngineActive, fluid != null,
				fluid == Water, RM_SheetSettings.otherLiquidsSpillEnabled, force);

		private SpillOffer MakeOffer(IntVec3 origin, long dl, FluidDef fluid, Source from)
		{
			Ensure();
			return new SpillOffer
			{
				LipNearestFirst = FindLips(origin, fluid),
				AmountDl = (int)Math.Min(dl, int.MaxValue / 2),
				Fluid = Key(fluid),
				From = from,
			};
		}

		/// <summary>How many of <paramref name="dl"/> a spill at <paramref name="origin"/> would place now, changing no water.
		/// 0 when the switch is off or the fluid is not accepted (Accepts).</summary>
		public long Probe(IntVec3 origin, long dl, FluidDef fluid, Source from)
		{
			if (dl <= 0 || !Accepts(fluid, from))
			{
				return 0;
			}
			SpillOffer o = MakeOffer(origin, dl, fluid, from);
			return o.Fluid == 0 ? 0 : PreviewSpill(state, world, prm, o);
		}

		/// <summary>Spill up to <paramref name="dl"/> over the lips nearest <paramref name="origin"/>. Returns the dL accepted;
		/// the caller debits exactly that and keeps (refuses back) the rest.</summary>
		public long Offer(IntVec3 origin, long dl, FluidDef fluid, Source from) => Offer(origin, dl, fluid, from, false);

		/// <summary><see cref="Offer(IntVec3, long, FluidDef, Source)"/>; <paramref name="force"/> = past the overflow switches
		/// (the dev pour's overflow).</summary>
		public long Offer(IntVec3 origin, long dl, FluidDef fluid, Source from, bool force)
		{
			if (dl <= 0 || !Accepts(fluid, from, force))
			{
				return 0;
			}
			SpillOffer o = MakeOffer(origin, dl, fluid, from);
			if (o.Fluid == 0)
			{
				return 0;
			}
			int got = ResolveSpills(state, world, prm, new[] { o })[0];
			if (got > 0)
			{
				TellOverflowOnce(origin, from, fluid);
				// a spill between pulses changes the picture now (the overlay draws a fresh square's tier from its dL)
				foreach (int k in o.LipNearestFirst)
				{
					map.mapDrawer.MapMeshDirty(map.cellIndices.IndexToCell(k), MapMeshFlagDefOf.Terrain);
				}
			}
			return got;
		}

		public static RM_MapComponent_Sheet Of(Map map) => map?.GetComponent<RM_MapComponent_Sheet>();

		/// <summary>The fill-in hook (D1): the homeless remainder of a displacement spills. Returns dL accepted.</summary>
		public static long SpillHomeless(Map map, IntVec3 from, long dl, FluidDef fluid) =>
			Of(map)?.Offer(from, dl, fluid, Source.FillIn) ?? 0;

		/// <summary>The flood hook (D2, owner card 2026-10-22): what a <c>Flood_FlowWorks</c> release (a heat-kit release, a
		/// forge flood, a tar belch) still holds when its walk ends spills over the lips nearest its seed. Returns dL accepted;
		/// the release debits exactly that and discloses what nobody took.</summary>
		public static long SpillRelease(Map map, IntVec3 seed, long dl, FluidDef fluid) =>
			Of(map)?.Offer(seed, dl, fluid, Source.Flood) ?? 0;

		/// <summary>The rain hook (D2): <paramref name="levels"/> of rain on a brimming, unroofed square of water run over its
		/// lip. Rain is external input: what the sheet refuses is simply not added, as before.</summary>
		public static void RainOverflow(Map map, IntVec3 c, int levels, FluidDef rain)
		{
			if (levels <= 0 || map.roofGrid.Roofed(c))
			{
				return;
			}
			RM_MapComponent_Excavation e = map.GetComponent<RM_MapComponent_Excavation>();
			FluidDef held = e?.FluidAt(c);
			if (held != null && held != rain)
			{
				return;
			}
			Of(map)?.Offer(c, levels * (long)RM_LevelSolve.U, rain, Source.Rain);
		}

		/// <summary>Pocket rain (EXCAVATION_RAIN_TAME_ONE_TICK_DELUGE): the decilitres a whole pocket had no room for run over
		/// its lip at <paramref name="c"/> (an open square of it), one offer for the pocket. The rules of <see cref="RainOverflow"/>.</summary>
		public static long RainOverflowDl(Map map, IntVec3 c, long dl, FluidDef rain)
		{
			if (dl <= 0 || map.roofGrid.Roofed(c))
			{
				return 0;
			}
			RM_MapComponent_Excavation e = map.GetComponent<RM_MapComponent_Excavation>();
			FluidDef held = e?.FluidAt(c);
			if (held != null && held != rain)
			{
				return 0;
			}
			// LOW9: the dL the sheet took (the ledger tells an offer from an input)
			return Of(map)?.Offer(c, dl, rain, Source.Rain) ?? 0;
		}

		/// <summary>The pump hook (D2), part 1: the brimming outlet square of water in a backed-up pump's reach whose canal lip
		/// takes a whole level now (exact probe). False with the switch off or when no lip has room (backed up, as before).</summary>
		public static bool PumpSpillOutlet(Map map, List<IntVec3> cells, List<(int room, bool wet, FluidDef fill)> cd, int units,
			FluidDef fluid, out IntVec3 outlet)
		{
			outlet = IntVec3.Invalid;
			RM_MapComponent_Sheet sheet = Of(map);
			if (sheet == null || !sheet.Accepts(fluid, Source.Pump))
			{
				return false;
			}
			for (int c = 0; c < cells.Count; c++)
			{
				if (cd[c].room > 0 || !cd[c].wet || cd[c].fill != fluid)
				{
					continue;
				}
				if (sheet.Probe(cells[c], units, fluid, Source.Pump) == units)
				{
					outlet = cells[c];
					return true;
				}
			}
			return false;
		}

		/// <summary>The pump hook (D2), part 2: the sheet at <paramref name="outlet"/>'s lip as the destination leg of a
		/// transfer (checked by the exact probe before anything moves, never undone; the tank leg is the reversible one).</summary>
		public static RM_TransferLeg SpillLeg(Map map, IntVec3 outlet, FluidDef fluid, Source from)
		{
			RM_MapComponent_Sheet sheet = Of(map);
			return RM_TransferLeg.World(
				k => sheet != null && sheet.Probe(outlet, k, fluid, from) == k,
				k => sheet != null && sheet.Offer(outlet, k, fluid, from) == k);
		}

		// ── the pulse ──

		/// <summary>Called from RM_MapComponent_Excavation.DoPulse, before the channel solve (so water that runs back is
		/// levelled the same pulse). Runs only while the depth engine is on (it applies on reload; a game loaded off dries standing water once, D7).</summary>
		public void EnginePulse()
		{
			FilmPass(); // first: a dry map beside a filled canal gets its film too
			StepRainCollection(RimMandrakeFlowWorksSettings.PulseIntervalTicks);
			if (state == null)
			{
				return;
			}
			if (state.WetCount == 0)
			{
				// GPT deep review 2026-10-22 #8: the cells that dried LAST (Dry all, burnt out, drained) are reported by the next
				// pulse, which never comes on a dry map; flush them here so their path cost and picture follow
				RM_FilmMath.Forget(state, null, filmCause); // they forget what wetted them before the list is dropped
				foreach (var (cell, _) in state.Dried)
				{
					IntVec3 c = map.cellIndices.IndexToCell(cell);
					map.mapDrawer.MapMeshDirty(c, MapMeshFlagDefOf.Terrain);
					map.pathing?.RecalculatePerceivedPathCostAt(c);
				}
				state.Dried.Clear();
				RepaintFilm();
				return;
			}
			long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
			long mem0 = GC.GetTotalMemory(false);
			Ensure();
			RefreshAround();
			HandOverTakenCells();
			proofLastPulseTick = Find.TickManager.TicksGame;
			proofPulseOutdoorTick = outdoorTick; // the outdoor reading this pulse's classification used (OutdoorExactC cache)
			proofPulseOutdoorC = outdoorC;
			proofPulseOffsetC = conditionOffset != null && map.gameConditionManager != null ? conditionOffset(map.gameConditionManager) : float.NaN;
			long k0 = System.Diagnostics.Stopwatch.GetTimestamp();
			RM_SheetMath.Pulse(state, world, prm, rep);
			long k1 = System.Diagnostics.Stopwatch.GetTimestamp();
			foreach (var (cell, _, _) in rep.TierChanged)
			{
				IntVec3 c = map.cellIndices.IndexToCell(cell);
				map.mapDrawer.MapMeshDirty(c, MapMeshFlagDefOf.Terrain);
				map.pathing?.RecalculatePerceivedPathCostAt(c);   // Stage 2: the wading cost follows the tier
				perfDirty++;
			}
			RM_FilmMath.Forget(state, rep, filmCause); // a cell that dried this pulse forgets its source
			RepaintFilm(); // damp and wetter ground are one tier: the paint changes inside it too
			Effects();
			// perf (§6 item 12: kernel and whole pulse recorded separately; RM_SheetProofs.ProofSheetPerf reads these)
			long t1 = System.Diagnostics.Stopwatch.GetTimestamp();
			double tick = 1000.0 / System.Diagnostics.Stopwatch.Frequency;
			perfPulses++;
			perfKernelMs += (k1 - k0) * tick;
			double ms = (t1 - t0) * tick;
			perfPulseMs += ms;
			perfMaxPulseMs = Math.Max(perfMaxPulseMs, ms);
			perfAllocB += Math.Max(0, GC.GetTotalMemory(false) - mem0);
			perfWetMax = Math.Max(perfWetMax, state.WetCount);
		}

		// ── canal film (0.2.0 bar canal_film_crops_drink): the canal wets the ground it reaches with the kernel's own thin
		// film and pays for what the ground takes; living plants on wet ground drink (the kernel's Drunk exit) ──

		private RM_FilmMath.Cause[] filmCause;   // saved (RM_sheetFilmCause): a reload keeps "from a canal"
		private byte[] filmPainted;              // the paint last drawn per cell (RM_FilmMath.Repaint)
		private readonly List<int> filmShown = new List<int>();
		private readonly List<int> filmDirty = new List<int>();

		/// <summary>Redraws every cell whose paint changed this pulse but not its tier (damp to wetter and back).</summary>
		private void RepaintFilm()
		{
			if (state == null || world == null || map == null)
			{
				return;
			}
			int n = state.W * state.H;
			if (filmPainted == null || filmPainted.Length != n)
			{
				filmPainted = new byte[n];
				filmShown.Clear();
			}
			RM_FilmMath.Repaint(state, world, prm, filmPainted, filmShown, filmDirty);
			foreach (int k in filmDirty)
			{
				map.mapDrawer.MapMeshDirty(map.cellIndices.IndexToCell(k), MapMeshFlagDefOf.Terrain);
				perfDirty++;
			}
		}
		private readonly List<RM_FilmMath.Canal> filmCanals = new List<RM_FilmMath.Canal>();
		private readonly List<int> filmCanalCells = new List<int>();
		private readonly HashSet<int> filmSeen = new HashSet<int>();
		private readonly List<int> drinkCells = new List<int>();

		private void ClearDrink()
		{
			if (world == null)
			{
				drinkCells.Clear();
				return;
			}
			foreach (int k in drinkCells)
			{
				world.DrinkMilliDl[k] = 0;
			}
			drinkCells.Clear();
			world.DrinkFluid = 0;
		}

		/// <summary>One pulse of canal wetting and plant drink, before the kernel steps. Off (Mod Setting canalFilmEnabled):
		/// no film, no drink, the 0.1.0 behaviour.</summary>
		private void FilmPass()
		{
			if (!RM_SheetSettings.canalFilmEnabled || map == null)
			{
				ClearDrink();
				return;
			}
			RM_MapComponent_Excavation e = Engine;
			filmCanalCells.Clear();
			if (e != null)
			{
				foreach (IntVec3 c in e.ExcavatedCells)
				{
					// RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND: every water-based liquid (RM_GroundSoak, the one
					// decider) soaks the ground round its pit into the film, the slimes too; oil and the fuels never do. The film is
					// the ground's moisture (the map's water), debited from the pit's own liquid. It fed from the map's water only,
					// so a slime pit stood in dry ground (live look LOOK-FlowWorks-live_game-1-429df1, walk station 98)
					if (RM_GroundSoak.Dampens(e.FluidAt(c)) && e.WaterDlAt(c) > 0)
					{
						filmCanalCells.Add(map.cellIndices.CellToIndex(c));
					}
				}
				filmCanalCells.Sort(); // ExcavatedCells is a HashSet: sort for one order on every machine
			}
			if (filmCanalCells.Count == 0 && (state == null || state.WetCount == 0))
			{
				ClearDrink();
				return;
			}
			Ensure();
			byte water = Key(Water);
			int W = state.W, H = state.H;
			if (filmCause == null || filmCause.Length != W * H)
			{
				filmCause = new RM_FilmMath.Cause[W * H];
			}
			// classify the canal cells and the ground they can reach this pulse (kind, soak, temperature), as the kernel will
			filmCanals.Clear();
			filmSeen.Clear();
			int r = RM_FilmMath.FullReachSquares;
			foreach (int k in filmCanalCells)
			{
				IntVec3 c = map.cellIndices.IndexToCell(k);
				filmCanals.Add(new RM_FilmMath.Canal { Cell = k, WaterDl = e.WaterDlAt(c), CapDl = e.DepthAt(c) * (long)RM_LevelSolve.U, Fluid = water });
				int x = k % W, z = k / W;
				for (int dz = -r; dz <= r; dz++)
				{
					for (int dx = -r; dx <= r; dx++)
					{
						int nx = x + dx, nz = z + dz;
						if (Math.Abs(dx) + Math.Abs(dz) > r || nx < 0 || nz < 0 || nx >= W || nz >= H)
						{
							continue;
						}
						int n = nz * W + nx;
						if (filmSeen.Add(n))
						{
							ClassifyCell(n);
						}
					}
				}
			}
			if (filmCanals.Count > 0)
			{
				int pulseTicks = RimMandrakeFlowWorksSettings.PulseIntervalTicks;
				float rainRate = map.weatherManager != null ? map.weatherManager.RainRate : 0f;
				int rain = RM_FilmMath.RainDlPerPulse(rainRate, pulseTicks);
				RM_FilmMath.Wet(state, world, prm, filmCanals, water, rain,
					k => map.roofGrid.Roofed(map.cellIndices.IndexToCell(k)),
					(k, want) => (int)e.TryTakeDl(map.cellIndices.IndexToCell(k), want, out _),
					filmCause);
			}
			// plant drink: every living plant on wet ground drinks water at its growth rate (the kernel takes it)
			ClearDrink();
			world.DrinkFluid = water;
			float pulsesPerDay = GenDate.TicksPerDay / (float)RimMandrakeFlowWorksSettings.PulseIntervalTicks;
			foreach (int k in state.Occ)
			{
				Plant plant = map.cellIndices.IndexToCell(k).GetPlant(map);
				if (plant == null || plant.Destroyed)
				{
					continue;
				}
				int drink = RM_FilmMath.DrinkMilliDl(plant.GrowthRate, RM_SheetSettings.cropDrinkCmPerDay, pulsesPerDay);
				if (drink > 0)
				{
					world.DrinkMilliDl[k] = drink;
					drinkCells.Add(k);
				}
			}
			// pour_spreads_inspect_tells (0.2.0): paced spread of poured bulges by each liquid's own viscosity
			if (RM_SheetSettings.pourSpreadEnabled && state != null && fluids.Count > 0)
			{
				int pt = RimMandrakeFlowWorksSettings.PulseIntervalTicks;
				for (int fi = 0; fi < fluids.Count; fi++)
				{
					FluidDef fd = fluids[fi];
					if (fd == null) continue;
					RM_PourSpreadMath.StepPourSpread(state, world, prm, (byte)(fi + 1), fd.ticksPerTile, pt, filmCause);
				}
			}
		}

		private readonly Dictionary<int, double> tankRainRemainder = new Dictionary<int, double>();

		/// <summary>rain_fills_open_moat_and_tank (FlowWorks 0.2.0): accumulate heavy rain and black rain into open unroofed
		/// water/unset tanks over elapsedTicks (rounding only at the drawing/unit boundary) and return total tank units added.</summary>
		public int StepRainCollection(int elapsedTicks, float? rainRateOverride = null, string weatherOverride = null)
		{
			if (!RM_SheetSettings.rainCollectionEnabled || map == null || elapsedTicks <= 0)
			{
				return 0;
			}
			float rate = rainRateOverride ?? (map.weatherManager != null ? map.weatherManager.RainRate : 0f);
			string weather = weatherOverride ?? map.weatherManager?.curWeather?.defName;
			if (!RM_RainCollectMath.IsHeavyOrBlackRain(rate, weather))
			{
				return 0;
			}
			LiquidTypes.LiquidDef freshWater = DefDatabase<LiquidTypes.LiquidDef>.GetNamedSilentFail(RM_RainCollectMath.FreshWaterLiquidDefName);
			if (freshWater == null)
			{
				return 0;
			}
			int totalAdded = 0;
			List<Thing> buildings = map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial);
			for (int i = 0; i < buildings.Count; i++)
			{
				if (!(buildings[i] is LiquidTypes.Building_LiquidTank tank) || !tank.Spawned || tank.Destroyed)
				{
					continue;
				}
				bool roofed = false;
				int cells = 0;
				foreach (IntVec3 c in tank.OccupiedRect())
				{
					cells++;
					if (c.InBounds(map) && map.roofGrid.Roofed(c))
					{
						roofed = true;
						break;
					}
				}
				tankRainRemainder.TryGetValue(tank.thingIDNumber, out double rem);
				int add = RM_RainCollectMath.FillTankUnits(
					RM_SheetSettings.rainCollectionEnabled,
					roofed,
					tank.storedLiquid?.defName,
					tank.chosenLiquid?.defName,
					tank.storedUnits,
					tank.Capacity,
					ref rem,
					rate,
					weather,
					elapsedTicks,
					cells);
				tankRainRemainder[tank.thingIDNumber] = rem;
				if (add > 0)
				{
					using var theftActor = RimMandrake.FlowWorks.Machinery.RM_LiquidTheft.As(tank);
					if (tank.TryAddLiquid(freshWater, add))
					{
						totalAdded += add;
					}
				}
			}
			return totalAdded;
		}

		/// <summary>The drawer's read: the held moisture and whether the ground soaks (damp shows only on soaking ground).</summary>
		// The drawer reads both of these from the setting and the ground, never from the pulse's world and parameters: a
		// loaded, paused game has run no pulse, and a film square then painted as standing water (walk of 2026-12-12).
		public int RetentionDl => RetentionFromSettings();

		private static int RetentionFromSettings() => Math.Max(1, Mathf.RoundToInt(RM_SheetSettings.retentionCm * DlPerCm));

		public bool SoaksAt(IntVec3 c) => c.InBounds(map) && SoakCmAt(c) > 0f;

		/// <summary>The soak of the ground on <paramref name="c"/>, cm a day, from the terrain alone.</summary>
		private float SoakCmAt(IntVec3 c)
		{
			TerrainDef top = map.terrainGrid.TopTerrainAt(c);
			if (top != null && top.defName == RM_SwaleFloorMath.SwaleTerrainDefName)
			{
				return RM_SwaleFloorMath.SoakCmPerDay(true, RM_SheetSettings.soakCmPerDaySoil);
			}
			return map.terrainGrid.UnderTerrainAt(c) != null ? 0f : SoakCmPerDay(map.terrainGrid.BaseTerrainAt(c));
		}

		// ── Stage 2 effects (D3 crops and irrigation, pawns, fire): read from the grid, never from a picture (§6 item 2) ──

		private static readonly List<IntVec3> soakCells = new List<IntVec3>();
		private static Func<Map, IEnumerable<IntVec3>, int, int> soakApi;
		private static bool soakLooked;

		/// <summary>ExplosiveGrowthAPI.SoakCells found by name (no hard reference: FlowWorks does not depend on Explosive Growth).
		/// Null when that mod is not loaded.</summary>
		public static Func<Map, IEnumerable<IntVec3>, int, int> SoakApi
		{
			get
			{
				if (!soakLooked)
				{
					soakLooked = true;
					try
					{
						Type t = GenTypes.GetTypeInAnyAssembly("RimMandrake.ExplosiveGrowth.ExplosiveGrowthAPI");
						System.Reflection.MethodInfo m = t?.GetMethod("SoakCells", new[] { typeof(Map), typeof(IEnumerable<IntVec3>), typeof(int) });
						if (m != null)
						{
							soakApi = (Func<Map, IEnumerable<IntVec3>, int, int>)Delegate.CreateDelegate(typeof(Func<Map, IEnumerable<IntVec3>, int, int>), m);
						}
					}
					catch (Exception e)
					{
						Log.Warning("[RimMandrake.FlowWorks] spilled water could not find Explosive Growth's soak (" + e.Message + "); it will not irrigate.");
					}
				}
				return soakApi;
			}
		}

		/// <summary>How long one pulse's soak keeps a square watered (Explosive Growth reads it as irrigated).</summary>
		public const int IrrigateTicks = 15000;

		private void Effects()
		{
			// D3: a crop under standing overflow for the whole delay drowns (the kernel's timer fired this pulse); a readable sign
			if (RM_SheetSettings.cropsDrownEnabled && rep.CropDrowning.Count > 0)
			{
				int killed = 0;
				IntVec3 at = IntVec3.Invalid;
				// D3 per crop (FA_core_sim_4.4): the cell has stood long enough; the crop drowns only once ITS exposure has
				int pulseTicks = RimMandrakeFlowWorksSettings.PulseIntervalTicks;
				foreach (var (k, stand) in rep.CropDrowning)
				{
					IntVec3 c = map.cellIndices.IndexToCell(k);
					Plant plant = c.GetPlant(map);
					if (plant != null && !plant.Destroyed && plant.def.plant != null && !plant.def.plant.IsTree
						&& RM_SheetMath.CropDrowns(stand, plant.Age, pulseTicks, prm))
					{
						plant.Kill();
						killed++;
						at = c;
					}
				}
				if (killed > 0)
				{
					Messages.Message("Standing water drowned " + killed + " plant" + (killed == 1 ? "" : "s") + " after "
						+ (prm.CropKillPulses * (float)RimMandrakeFlowWorksSettings.PulseIntervalTicks / GenDate.TicksPerDay).ToString("0.#")
						+ " days under it.", new TargetInfo(at, map), MessageTypeDefOf.NegativeEvent, false);
				}
			}
			// D3: water that soaked in irrigates (water only: another liquid soaking in waters nothing)
			if (RM_SheetSettings.irrigateEnabled && (rep.Soaked.Count > 0 || rep.Drunk.Count > 0) && SoakApi != null)
			{
				soakCells.Clear();
				// the liquid the kernel reports for each soak, not a snapshot taken before the pulse: fuel or poison that
				// spread onto a dry square and soaked in during this same pulse waters nothing (FA_core_sim_4.3)
				int water = fluids.IndexOf(Water) + 1; // 0 when water never spilled here: every soak is another liquid
				foreach (var (k, _, f) in rep.Soaked)
				{
					if (f == water)
					{
						soakCells.Add(map.cellIndices.IndexToCell(k));
					}
				}
				// canal_film_crops_drink: a plant that drank water this pulse is watered too (the kernel drinks only water)
				foreach (var (k, _) in rep.Drunk)
				{
					soakCells.Add(map.cellIndices.IndexToCell(k));
				}
				try
				{
					irrigatedTotal += SoakApi(map, soakCells, IrrigateTicks);
				}
				catch (Exception e)
				{
					soakApi = null;
					Log.Warning("[RimMandrake.FlowWorks] Explosive Growth's soak failed (" + e.Message + "); spilled water stops irrigating.");
				}
			}
			// pawns: SoakingWet at sheet depth (vanilla's floodwater thought); the path cost is the PathGrid postfix
			if (RM_SheetSettings.pawnEffectsEnabled && ThoughtDefOf.SoakingWet != null)
			{
				IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
				for (int i = 0; i < pawns.Count; i++)
				{
					Pawn p = pawns[i];
					// GPT deep review 2026-10-22 #6: the mood guard used to skip the whole pawn, so animals (no mood memories)
					// waded poisoned spills untouched; it now guards the thought only
					if (p.Flying)
					{
						continue;
					}
					Tier t = TierAt(p.Position);
					if (t == Tier.Sheet || t == Tier.Pool)
					{
						FluidDef f = FluidAt(p.Position);
						if (!Burnable(f) && p.needs?.mood?.thoughts?.memories != null)
						{
							p.needs.mood.thoughts.memories.TryGainMemoryFast(ThoughtDefOf.SoakingWet);
						}
						// all liquids: a poisoned spill builds toxins as the canal does (RM_FillEffectMath.ToxinPerCheck, fill = dL / notch)
						if (f != null && f.toxicPerDayAtBrim > 0f && HediffDefOf.ToxicBuildup != null)
						{
							float add = RM_FillEffectMath.ToxinPerCheck(DlAt(p.Position) / (float)RM_LevelSolve.U, 1, f.toxicPerDayAtBrim,
								p.GetStatValue(StatDefOf.ToxicEnvironmentResistance), p.Flying)
								* RimMandrakeFlowWorksSettings.PulseIntervalTicks / (float)RM_FillEffectMath.IntervalTicks;
							if (add > 0f)
							{
								HealthUtility.AdjustSeverity(p, HediffDefOf.ToxicBuildup, add);
							}
						}
					}
				}
			}
			// fire: a sheet of a liquid that does not burn puts it out; a fuel sheet never does (it burns, RM_SheetFire.cs)
			if (RM_SheetSettings.putsOutFireEnabled)
			{
				List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
				for (int i = fires.Count - 1; i >= 0; i--)
				{
					Thing f = fires[i];
					if (f.Spawned && f is Fire fire && fire.parent == null && StandingDlAt(map, f.Position) >= prm.RetentionDl
						&& RM_SheetFluidMath.PutsOutFire(Burnable(FluidAt(f.Position))))
					{
						f.Destroy();
					}
				}
			}
		}

		private long irrigatedTotal;
		private bool toldOverflow;

		/// <summary>The readable sign (§4 stage 2): the first spill on a map says so, once per map (saved).</summary>
		private void TellOverflowOnce(IntVec3 origin, Source from, FluidDef fluid)
		{
			if (toldOverflow)
			{
				return;
			}
			toldOverflow = true;
			string what = from == Source.Pump ? "A pump is pouring into a full channel" : from == Source.Rain ? "Rain is filling a full channel"
				: from == Source.FillIn ? "Filling a channel in squeezed water out" : from == Source.Gravity ? "A tank is draining into a full channel"
				: "Released water reached a full channel";
			Messages.Message(what + ": the channel is overflowing and " + (fluid == Water || fluid == null ? "water" : fluid.label)
				+ " is spilling onto the ground.", new TargetInfo(origin, map),
				MessageTypeDefOf.CautionInput, false);
		}

		/// <summary>Liquid sheet water standing on <paramref name="c"/> in dL (0 when frozen: ice is not water to wade or drown in).</summary>
		public static int StandingDlAt(Map map, IntVec3 c)
		{
			if (anyWet <= 0)
			{
				return 0;
			}
			RM_MapComponent_Sheet s = Of(map);
			return s == null || s.TierAt(c) == Tier.Ice ? 0 : s.DlAt(c);
		}

		/// <summary>The wading cost the PathGrid postfix adds: 0 dry or film, the setting at sheet tier, twice it in a pool.</summary>
		public static int PathCostAt(Map map, IntVec3 c)
		{
			if (anyWet <= 0 || !RM_SheetSettings.pawnEffectsEnabled)
			{
				return 0;
			}
			RM_MapComponent_Sheet s = Of(map);
			if (s == null)
			{
				return 0;
			}
			Tier t = s.TierAt(c);
			return t == Tier.Sheet ? RM_SheetSettings.sheetPathCost : t == Tier.Pool ? 2 * RM_SheetSettings.sheetPathCost : 0;
		}

		/// <summary>The settings PathCostAt reads: 0 with pawn effects off (no cost at all), else the wading cost + 1.</summary>
		public static int PathCostFingerprint() => RM_SheetSettings.pawnEffectsEnabled ? RM_SheetSettings.sheetPathCost + 1 : 0;

		private static int appliedPathCostFingerprint = int.MinValue;

		/// <summary>WADING_SETTINGS_FIX_STALE_PATH_COSTS: settings changed (Mod.WriteSettings). The path grid re-reads a square only on a
		/// tier change (EnginePulse), so toggling pawn effects or moving the wading-cost slider left every standing pool on its old
		/// cost; when PathCostFingerprint moved, re-read every sheet- or pool-tier square on every map (the only squares whose cost
		/// the two settings change).</summary>
		public static void ReapplyPathCosts()
		{
			int fp = PathCostFingerprint();
			if (fp == appliedPathCostFingerprint)
			{
				return;
			}
			appliedPathCostFingerprint = fp;
			if (Current.ProgramState != ProgramState.Playing || Find.Maps == null)
			{
				return;
			}
			foreach (Map m in Find.Maps)
			{
				RM_MapComponent_Sheet s = Of(m);
				if (s?.state == null || s.state.WetCount == 0 || m.pathing == null)
				{
					continue;
				}
				foreach (IntVec3 c in m.AllCells)
				{
					Tier t = s.TierAt(c);
					if (t == Tier.Sheet || t == Tier.Pool)
					{
						m.pathing.RecalculatePerceivedPathCostAt(c);
					}
				}
			}
		}

		/// <summary>Squares of spilled water on every map: the cheap gate the path-cost postfix reads before any map lookup.</summary>
		private static int anyWet;
		private static Game anyWetGame;
		private int countedWet;

		public override void MapComponentTick()
		{
			FireTick();
			// a game torn down by loading another save never calls MapRemoved (review 2026-10-22): the old game's count would keep
			// the gate open forever, sending every path-cost query through a component lookup; a new Game starts it from zero
			if (anyWetGame != Current.Game)
			{
				anyWetGame = Current.Game;
				anyWet = 0;
			}
			// keep the global gate in step with this map (cheap: one int compare a tick)
			int w = state?.WetCount ?? 0;
			if (w != countedWet)
			{
				anyWet += w - countedWet;
				countedWet = w;
			}
		}

		public override void MapRemoved()
		{
			anyWet -= countedWet;
			countedWet = 0;
			base.MapRemoved();
		}

		// ── D2 gravity feed: a Dump tank (it stands above the ground, so its head is above the brim) keeps pushing into a full
		// channel; what the channel cannot take spills over its lip ──

		/// <summary>dL a gravity feed at the full channel square <paramref name="end"/> could spill now (exact probe, nothing moves).</summary>
		public static long GravityProbe(Map map, IntVec3 end, long dl, FluidDef fluid)
		{
			RM_MapComponent_Sheet s = Of(map);
			RM_MapComponent_Excavation e = map?.GetComponent<RM_MapComponent_Excavation>();
			if (s == null || e == null || !e.IsExcavated(end) || e.FluidAt(end) != fluid || e.WaterDlAt(end) < e.DepthAt(end) * (long)RM_LevelSolve.U)
			{
				return 0;
			}
			return s.Probe(end, dl, fluid, Source.Gravity);
		}

		// ── perf counters (RM_SheetProofs.ProofSheetPerf) ──
		internal int perfPulses, perfDirty, perfWetMax;
		internal double perfKernelMs, perfPulseMs, perfMaxPulseMs;
		internal long perfAllocB;

		internal void PerfReset()
		{
			perfPulses = perfDirty = perfWetMax = 0;
			perfKernelMs = perfPulseMs = perfMaxPulseMs = 0;
			perfAllocB = 0;
		}

		// ── proof accessors (RM_SheetProofs) ──
		internal State ProofState => state;
		internal World ProofWorld => world;
		internal RM_FilmMath.Cause[] ProofFilmCause => filmCause;
		internal RM_FilmMath.Cause CauseAt(IntVec3 c)
		{
			if (filmCause == null || !c.InBounds(map)) return RM_FilmMath.Cause.None;
			int idx = map.cellIndices.CellToIndex(c);
			return idx >= 0 && idx < filmCause.Length ? filmCause[idx] : RM_FilmMath.Cause.None;
		}
		internal Params ProofParams { get { Ensure(); return prm; } }

		/// <summary>CANAL_OVERFLOW round 4 diag: TicksGame of the last kernel pulse (not saved: -1 until the first pulse after a
		/// load), so a live SAVE_LOAD split can say whether the two runs pulsed on different ticks.</summary>
		private int proofLastPulseTick = -1;
		private int proofPulseOutdoorTick = int.MinValue;
		private float proofPulseOutdoorC = float.NaN, proofPulseOffsetC = float.NaN;

		/// <summary>CANAL_OVERFLOW round 3, for the live SAVE_LOAD rerun: what the last pulse FED the kernel at every wet cell
		/// (kind, deci-°C, evaporation, soak; FNV over ascending cells) and how many wet cells read an indoor room, so a split
		/// hash says whether the inputs or the kernel's own state parted. Right after a load the world is rebuilt fail-closed,
		/// so compare it only after a pulse in both runs. Round 4 adds each input apart, the outdoor reading and the pulse ticks.</summary>
		internal string ProofInputs()
		{
			if (state == null || world == null)
			{
				return "inputs=0 indoorWet=0";
			}
			ulong h = 1469598103934665603UL;
			// live 2026-11-01: an all-outdoor sheet still split its inputs, so each input is also hashed apart (with its cell)
			ulong hk = h, ht = h, he = h, hs = h;
			void MixInto(ref ulong acc, int v)
			{
				for (int b = 0; b < 4; b++, v >>= 8)
				{
					acc = unchecked((acc ^ (byte)v) * 1099511628211UL);
				}
			}
			int indoor = 0;
			foreach (int c in state.Occ)
			{
				MixInto(ref h, c); MixInto(ref h, (int)world.Kinds[c]); MixInto(ref h, world.TempDeciC[c]);
				MixInto(ref h, world.EvapMilliDl[c]); MixInto(ref h, world.SoakMilliDl[c]);
				MixInto(ref hk, c); MixInto(ref hk, (int)world.Kinds[c]);
				MixInto(ref ht, c); MixInto(ref ht, world.TempDeciC[c]);
				MixInto(ref he, c); MixInto(ref he, world.EvapMilliDl[c]);
				MixInto(ref hs, c); MixInto(ref hs, world.SoakMilliDl[c]);
				Room room = map.cellIndices.IndexToCell(c).GetRoom(map);
				if (room != null && !room.UsesOutdoorTemperature)
				{
					indoor++;
				}
			}
			return "inputs=" + h.ToString("x16") + " indoorWet=" + indoor + " inKind=" + hk.ToString("x16") + " inTemp=" + ht.ToString("x16")
				+ " inEvap=" + he.ToString("x16") + " inSoak=" + hs.ToString("x16") + " outdoorQ=" + RM_SheetTemp.ToSixteenths(OutdoorExactC())
				+ " outdoorTick=" + outdoorTick + " lastPulseTick=" + proofLastPulseTick + " nextPulseTick=" + (Engine?.ProofNextPulseTick ?? -1)
				+ " ticksGame=" + Find.TickManager.TicksGame
				+ " pulseOutdoorTick=" + proofPulseOutdoorTick + " pulseOutdoorC=" + proofPulseOutdoorC.ToString("R", System.Globalization.CultureInfo.InvariantCulture)
				+ " pulseQ=" + (float.IsNaN(proofPulseOutdoorC) ? "-" : RM_SheetTemp.ToSixteenths(proofPulseOutdoorC).ToString())
				+ " pulseOffsetC=" + proofPulseOffsetC.ToString("R", System.Globalization.CultureInfo.InvariantCulture)
				+ " evapVals=" + EvapValues();
		}

		/// <summary>CANAL_OVERFLOW round 4 diag: the distinct per-pulse evaporation inputs over the wet cells ("value:count;..."),
		/// so a split inEvap names its values instead of a hash.</summary>
		private string EvapValues()
		{
			var counts = new SortedDictionary<int, int>();
			foreach (int c in state.Occ)
			{
				int v = world.EvapMilliDl[c];
				counts[v] = counts.TryGetValue(v, out int n) ? n + 1 : 1;
			}
			var sb = new System.Text.StringBuilder();
			foreach (var kv in counts)
			{
				if (sb.Length > 0) sb.Append(';');
				sb.Append(kv.Key).Append(':').Append(kv.Value);
			}
			return sb.Length == 0 ? "-" : sb.ToString();
		}
		internal long IrrigatedTotal => irrigatedTotal;

		/// <summary>What the kernel takes this square to be now (classified fresh from the authoritative layers).</summary>
		internal Kind KindAt(IntVec3 c)
		{
			Ensure();
			int i = map.cellIndices.CellToIndex(c);
			Classify(i);
			return world.Kinds[i];
		}

		/// <summary>A wet square the engine now owns (dug under the sheet, a pond under it) hands its water over: into the
		/// channel or pond through the engine's own credit, into a limitless body as "joined the lake". What the engine cannot
		/// take stays on the square (it flows on from there, or dries).</summary>
		private void HandOverTakenCells()
		{
			var taken = new List<int>();
			foreach (int k in state.Occ)
			{
				if (world.Kinds[k] == Kind.Receiver || world.Kinds[k] == Kind.Sink)
				{
					taken.Add(k);
				}
			}
			foreach (int k in taken)
			{
				if (state.Tiers[k] == Tier.Ice)
				{
					continue; // D10: a frozen sheet neither flows nor returns; it is handed over once Freeze thaws it
				}
				if (world.Kinds[k] == Kind.Sink)
				{
					byte bf = world.BodyFluid[k];
					if (bf == 0 || bf == state.Fluid[k])
					{
						HandOver(state, k, state.Dl[k], true);
					}
					continue; // another liquid's lake never takes it (it dries where it lies)
				}
				if (world.BodyFluid[k] != 0 && world.BodyFluid[k] != state.Fluid[k])
				{
					continue;
				}
				int got = Credit(k, state.Dl[k], state.Fluid[k]);
				if (got > 0)
				{
					HandOver(state, k, got, false);
				}
			}
		}

		// ── readouts, purge, ledger ──

		/// <summary>The tier to DRAW: the kernel's (with hysteresis), or for a square spilled since the last pulse the tier its
		/// dL calls for (read-only: the kernel's own state is never touched outside the kernel).</summary>
		public Tier TierAt(IntVec3 c)
		{
			if (state == null || !c.InBounds(map))
			{
				return Tier.None;
			}
			int i = map.cellIndices.CellToIndex(c);
			Tier t = state.Tiers[i];
			return t == Tier.None && state.Dl[i] > 0 ? NextTier(Tier.None, state.Dl[i], prm) : t;
		}

		/// <summary>pour_spreads_inspect_tells (0.2.0): deposit a pour as an initial bulge at <paramref name="origin"/>
		/// so subsequent pulses spread it outward at the fluid's own pace.</summary>
		public int PourBulge(IntVec3 origin, FluidDef fluid, int amountDl)
		{
			if (fluid == null || amountDl <= 0 || !origin.InBounds(map)) return 0;
			Ensure();
			byte fk = Key(fluid);
			if (fk == 0) return 0;
			int idx = map.cellIndices.CellToIndex(origin);
			ClassifyCell(idx);
			int put = RM_PourSpreadMath.PourBulge(state, world, prm, idx, amountDl, fk, filmCause);
			if (put > 0)
			{
				if (!state.Occ.Contains(idx)) state.Occ.Add(idx);
				map.mapDrawer.MapMeshDirty(origin, (ulong)MapMeshFlagDefOf.Terrain);
			}
			return put;
		}

		public int DlAt(IntVec3 c) => state == null || !c.InBounds(map) ? 0 : state.Dl[map.cellIndices.CellToIndex(c)];

		/// <summary>The liquid spilled on <paramref name="c"/>, or null (dry, or a liquid gone from the mod set).</summary>
		public FluidDef FluidAt(IntVec3 c) => state == null || !c.InBounds(map) ? null : FluidOf(state.Fluid[map.cellIndices.CellToIndex(c)]);

		public static bool Burnable(FluidDef f) => f != null && f.fireKind != RM_FluidFireKind.None;

		/// <summary>The mouseover line for a wet undug square: "Spilled water 1.2 cm (24 L)", or "… frozen".</summary>
		public static string ReadoutAt(Map map, IntVec3 c)
		{
			RM_MapComponent_Sheet s = Of(map);
			int dl = s?.DlAt(c) ?? 0;
			if (dl <= 0)
			{
				return null;
			}
			int idx = map.cellIndices.CellToIndex(c);
			FluidDef fluid = s.FluidOf(s.state.Fluid[idx]);
			string what = (fluid?.label ?? "liquid").ToLowerInvariant();
			// canal_film_crops_drink: one read gives the wetness, its source and the plant draw
			float pulsesPerDay = GenDate.TicksPerDay / (float)RimMandrakeFlowWorksSettings.PulseIntervalTicks;
			RM_FilmMath.CellRead wetness = RM_FilmMath.Read(s.state, idx, s.filmCause, s.TierAt(c), s.RetentionDl, s.SoaksAt(c),
				s.world?.DrinkFluid ?? 0, s.world?.DrinkMilliDl[idx] ?? 0);
			string line = RM_FilmMath.Inspect(wetness, what, pulsesPerDay, RM_GroundSoak.Dampens(fluid));
			if (line == null)
			{
				return null;
			}
			// RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND: says whether this liquid dampens the ground
			string soak = RM_GroundSoak.Line(fluid);
			return line + " (" + RM_Volume.FormatLitres(dl / (double)RM_Volume.UnitsPerLitre) + ")" + (s.IsBurning(c) ? ", burning" : "")
				+ (soak != null ? " · " + soak : "");
		}

		public string LedgerLine()
		{
			if (state == null)
			{
				long rl = Engine?.ReleaseLostDl ?? 0;
				return "no spilled liquid" + (rl > 0 ? "; released floods with nowhere to go lost "
					+ RM_Volume.FormatLitres(rl / (double)RM_Volume.UnitsPerLitre) : "") + ".";
			}
			string L(long dl) => RM_Volume.FormatLitres(dl / (double)RM_Volume.UnitsPerLitre);
			// owner card 2026-10-22 "Count silently, show in ledger": a release's lost remainder is shown here, never messaged
			long releaseLost = Engine?.ReleaseLostDl ?? 0;
			return "spilled " + L(state.TotalIn) + "; standing " + L(state.Standing) + " on " + state.WetCount + " squares; ran back "
				+ L(state.Returned) + ", joined lakes " + L(state.JoinedLake) + ", soaked " + L(state.Soaked) + ", dried "
				+ L(state.Evaporated) + ", burned " + L(state.Burned) + ", dried by hand " + L(state.Purged)
				+ "; canals wetted ground with " + L(state.In[(int)Source.Canal]) + ", plants drank " + L(state.Drunk)
				+ (state.LedgerCloses ? "" : " (LEDGER OPEN: a bug)")
				+ "; released floods with nowhere to go lost " + L(releaseLost);
		}

		/// <summary>"Dry all spilled water now": a DISCLOSED purge (D7), never silent. <paramref name="why"/> replaces the message's lead
		/// (the engine-off-at-load path).</summary>
		public void DryAll(string why = null)
		{
			if (state == null || state.WetCount == 0)
			{
				return;
			}
			var cells = new List<int>(state.Occ);
			long dl = PurgeAll(state);
			foreach (int k in cells)
			{
				map.mapDrawer.MapMeshDirty(map.cellIndices.IndexToCell(k), MapMeshFlagDefOf.Terrain);
			}
			Messages.Message((why ?? "Dried all spilled water on this map by hand") + ": " + RM_Volume.FormatLitres(dl / (double)RM_Volume.UnitsPerLitre)
				+ " removed (counted as dried by hand).", MessageTypeDefOf.NeutralEvent, false);
		}

		/// <summary>RIMMANDRAKE_GIVE_GODMODE_LIQUID_POUR_DRAIN: the dev drain on undug ground. Up to <paramref name="maxDl"/>
		/// (<see cref="RM_SheetMath.AllDl"/> = all) of the spilled sheet at <paramref name="c"/> and the same liquid joined to it,
		/// nearest first, counted as dried by hand (the ledger line). Returns the dL removed; the caller says so.</summary>
		public long PurgeConnectedAt(IntVec3 c, long maxDl)
		{
			if (state == null || !c.InBounds(map))
			{
				return 0;
			}
			var touched = new List<int>();
			long dl = RM_SheetMath.PurgeConnected(state, map.cellIndices.CellToIndex(c), maxDl, touched);
			foreach (int k in touched)
			{
				map.mapDrawer.MapMeshDirty(map.cellIndices.IndexToCell(k), MapMeshFlagDefOf.Terrain);
			}
			return dl;
		}

		// ── persistence (§6 item 4) ──

		public override void ExposeData()
		{
			base.ExposeData();
			byte[] data = Scribe.mode == LoadSaveMode.Saving && state != null && (state.WetCount > 0 || state.TotalIn > 0) ? Save(state) : null;
			if (Scribe.mode == LoadSaveMode.Saving && state != null && state.WetCount > 0)
			{
				SnapTemperaturesForSave();
			}
			if (Scribe.mode != LoadSaveMode.Saving || data != null)
			{
				DataExposeUtility.LookByteArray(ref data, "RM_sheetState");
			}
			// FLOWWORKS_SHEETS_DIAGNOSE_LOAD_DIVERGES: the wake record travels with the state it belongs to
			byte[] kindData = Scribe.mode == LoadSaveMode.Saving && data != null && kinds != null ? kinds.Save() : null;
			if (Scribe.mode != LoadSaveMode.Saving || kindData != null)
			{
				DataExposeUtility.LookByteArray(ref kindData, "RM_sheetKinds");
			}
			if (Scribe.mode == LoadSaveMode.LoadingVars)
			{
				loadedKinds = kindData;
			}
			// canal_film_crops_drink: what wetted each wet cell, so inspect still says "from a canal" after a reload
			byte[] causeData = Scribe.mode == LoadSaveMode.Saving && data != null ? RM_FilmMath.CauseSave(state, filmCause) : null;
			if (Scribe.mode != LoadSaveMode.Saving || causeData != null)
			{
				DataExposeUtility.LookByteArray(ref causeData, "RM_sheetFilmCause");
			}
			Scribe_Collections.Look(ref fluids, "RM_sheetFluids", LookMode.Def);
			Scribe_Values.Look(ref toldOverflow, "RM_sheetToldOverflow", false);
			Scribe_Values.Look(ref irrigatedTotal, "RM_sheetIrrigated", 0L);
			ExposeFire();
			if (Scribe.mode == LoadSaveMode.LoadingVars && data != null)
			{
				try
				{
					state = Load(data);
					filmCause = RM_FilmMath.CauseLoad(causeData, state);
				}
				catch (Exception e)
				{
					Log.Error("[RimMandrake.FlowWorks] spilled-water state in this save could not be read (" + e.Message
						+ "); the map starts with no spilled water. This is a lost record, not flow.");
					state = null;
				}
			}
			if (Scribe.mode == LoadSaveMode.PostLoadInit)
			{
				if (fluids == null)
				{
					fluids = new List<FluidDef>();
				}
				if (fluids.Contains(null))
				{
					Log.Warning("[RimMandrake.FlowWorks] a spilled liquid recorded in this save no longer exists in the loaded mod set; "
						+ "its squares keep their litres and drain as before.");
				}
			}
		}
	}
}
