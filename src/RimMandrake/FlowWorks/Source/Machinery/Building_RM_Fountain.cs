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
	[StaticConstructorOnStartup]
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

		// ---------------------------------------------------------------------------------------------- the picture
		// fountain_runs_and_returns + fountain_liquid_reads_by_motion (live look 2026-12-11: every fountain drew the pipe icon
		// and no jet). The def prints the design's DRY picture (Textures/RimMandrake/FlowWorks/Fountain). Fed, this draws per
		// frame: the basin pools as the liquid's own surface (the design's pool mask tinted), then the moving liquid as the pure
		// function RM_FountainJetMath.Frame (ribbons that break into pieces by the liquid's thickness, strands, gobs, rings,
		// the V-notch spill). Motion off: the painted wet picture and its three water frames. Frozen: the pools glazed with ice.
		private const string FountainTex = "RimMandrake/FlowWorks/Fountain/RM_Fountain_";
		private static Texture2D discTex, bandTex, ringTex;
		private static Material discMat, bandMat, ringMat;
		private static MaterialPropertyBlock jetBlock;
		private static readonly Dictionary<string, Material> pictureMats = new Dictionary<string, Material>();
		private readonly List<RM_FountainJetMath.Quad> jetQuads = new List<RM_FountainJetMath.Quad>();

		private char DesignLetter => Design == FountainDesign.SpoutPillar ? 'B' : Design == FountainDesign.CairnSpring ? 'C' : 'A';

		private static Material Picture(char design, string part)
		{
			string key = design + part;
			if (!pictureMats.TryGetValue(key, out Material m))
			{
				m = MaterialPool.MatFrom(FountainTex + design + "_" + part, ShaderDatabase.Transparent);
				pictureMats[key] = m;
			}
			return m;
		}

		/// <summary>The soft textures of the moving liquid, made once on the main thread: a round piece, a ribbon's
		/// cross-section (opaque core, feathered edges), and a ring.</summary>
		private static void EnsureJetTextures()
		{
			if (discMat != null) return;
			discTex = SoftTexture(32, 32, (u, v) =>
			{
				float d = Mathf.Sqrt((u - 0.5f) * (u - 0.5f) + (v - 0.5f) * (v - 0.5f)) * 2f;
				return 1f - Mathf.SmoothStep(0.55f, 1f, d);
			});
			bandTex = SoftTexture(4, 32, (u, v) => 1f - Mathf.SmoothStep(0.6f, 1f, Mathf.Abs(v - 0.5f) * 2f));
			ringTex = SoftTexture(64, 64, (u, v) =>
			{
				float d = Mathf.Sqrt((u - 0.5f) * (u - 0.5f) + (v - 0.5f) * (v - 0.5f)) * 2f;
				return Mathf.Clamp01(1f - Mathf.Abs(d - 0.85f) / 0.15f);
			});
			discMat = MaterialPool.MatFrom(new MaterialRequest(discTex, ShaderDatabase.Transparent, Color.white));
			bandMat = MaterialPool.MatFrom(new MaterialRequest(bandTex, ShaderDatabase.Transparent, Color.white));
			ringMat = MaterialPool.MatFrom(new MaterialRequest(ringTex, ShaderDatabase.Transparent, Color.white));
			jetBlock = new MaterialPropertyBlock();
		}

		private static Texture2D SoftTexture(int w, int h, Func<float, float, float> alpha)
		{
			var t = new Texture2D(w, h, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
			for (int x = 0; x < w; x++)
				for (int z = 0; z < h; z++)
					t.SetPixel(x, z, new Color(1f, 1f, 1f, Mathf.Clamp01(alpha((x + 0.5f) / w, (z + 0.5f) / h))));
			t.Apply();
			return t;
		}

		/// <summary>A canvas pixel (256 x 384, y down) to the world: the picture is 1 x 1.5 cells, drawn 0.25 north.</summary>
		private static Vector3 World(Vector3 c, float px, float py, float y) =>
			new Vector3(c.x + (px - 128f) / 256f, y, c.z + 0.25f + (192f - py) / 256f);

		private static void DrawPicture(Vector3 c, float y, Material m, Color tint)
		{
			jetBlock.SetColor(ShaderPropertyIDs.Color, tint);
			Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(c.x, y, c.z + 0.25f), Quaternion.identity, new Vector3(1f, 1f, 1.5f)), m, 0, null, 0, jetBlock);
		}

		private static Color Rgb(byte[] c, float a) => new Color(c[0] / 255f, c[1] / 255f, c[2] / 255f, a);

		private bool HasSouthDitch()
		{
			if (!Spawned || Map == null) return false;
			IntVec3 south = Position + IntVec3.South;
			if (!south.InBounds(Map)) return false;
			RM_MapComponent_Excavation eng = Map.GetComponent<RM_MapComponent_Excavation>();
			return eng != null && eng.HollowDepthAt(south) > 0;
		}

		protected override void DrawAt(Vector3 drawLoc, bool flip = false)
		{
			base.DrawAt(drawLoc, flip);
			var mode = DrawnMode(out float ambientC);
			if (mode == FountainRenderMode.Dry) return;
			EnsureJetTextures();
			char letter = DesignLetter;
			var look = RM_FountainJetMath.LookFor(DrawnProfile.Kind);
			Vector3 c = drawLoc;
			float y0 = drawLoc.y + Altitudes.AltInc * 0.4f;

			if (mode == FountainRenderMode.FrozenIce)
			{
				// "glazed water": the pools under ice, still; no jet
				DrawPicture(c, y0, Picture(letter, "pool"), new Color(0.84f, 0.92f, 0.98f, 0.95f));
				return;
			}
			int tick = Find.TickManager?.TicksGame ?? 0;
			if (mode == FountainRenderMode.PaintedFallback)
			{
				// motion off: the painted picture and its three water frames, cycled
				if (look.Name == "water") DrawPicture(c, y0, Picture(letter, "wet"), Color.white);
				else DrawPicture(c, y0, Picture(letter, "pool"), Rgb(look.SurfLight, 0.95f));
				int frame = RM_FountainLookMath.PaintedFrameIndex(tick);
				Color frameTint = look.Name == "water" ? Color.white : Rgb(look.Core, 1f);
				DrawPicture(c, y0 + Altitudes.AltInc * 0.1f, Picture(letter, "water_f" + frame), frameTint);
				return;
			}

			// the basin pools as the liquid's own surface
			DrawPicture(c, y0, Picture(letter, "pool"), Rgb(look.SurfLight, 0.94f));
			// the moving liquid
			RM_FountainJetMath.Frame(jetQuads, Design, DrawnProfile.Kind, lastSupplyRatio, maxHeadCells, tick, HasSouthDitch());
			float yRing = y0 + Altitudes.AltInc * 0.1f, yBody = y0 + Altitudes.AltInc * 0.2f, yCore = y0 + Altitudes.AltInc * 0.3f,
				yPiece = y0 + Altitudes.AltInc * 0.4f;
			foreach (RM_FountainJetMath.Quad q in jetQuads)
			{
				jetBlock.SetColor(ShaderPropertyIDs.Color, new Color(q.R / 255f, q.G / 255f, q.B / 255f, q.A / 255f));
				switch (q.Kind)
				{
					case RM_FountainJetMath.QuadKind.Ribbon:
					case RM_FountainJetMath.QuadKind.Strand:
					{
						float y = q.Kind == RM_FountainJetMath.QuadKind.Ribbon && q.Core ? yCore : yBody;
						Vector3 a = World(c, q.X0, q.Y0, y), b = World(c, q.X1, q.Y1, y);
						Vector3 d = b - a;
						float len = Mathf.Sqrt(d.x * d.x + d.z * d.z);
						if (len < 1e-4f) break;
						float w = Mathf.Max(0.5f * (q.W0 + q.W1), 0.6f) / 256f;
						float ang = -Mathf.Atan2(d.z, d.x) * Mathf.Rad2Deg;
						// a little longer than the segment, so consecutive segments overlap without a seam
						Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS((a + b) * 0.5f, Quaternion.AngleAxis(ang, Vector3.up),
							new Vector3(len + w * 0.5f, 1f, w)), bandMat, 0, null, 0, jetBlock);
						break;
					}
					case RM_FountainJetMath.QuadKind.Blob:
					{
						// a piece: long half-axis (X1,Y1) along its motion, short half-axis W0
						float lx = q.X1, ly = q.Y1;
						float along = Mathf.Max(Mathf.Sqrt(lx * lx + ly * ly), q.W0);
						float ang = along > q.W0 + 1e-3f ? -Mathf.Atan2(-ly, lx) * Mathf.Rad2Deg : 0f;
						Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(World(c, q.X0, q.Y0, yPiece), Quaternion.AngleAxis(ang, Vector3.up),
							new Vector3(2f * along / 256f, 1f, 2f * Mathf.Max(q.W0, 0.5f) / 256f)), discMat, 0, null, 0, jetBlock);
						break;
					}
					case RM_FountainJetMath.QuadKind.Ring:
						Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(World(c, q.X0, q.Y0, yRing), Quaternion.identity,
							new Vector3(2f * q.W0 / 256f, 1f, 2f * q.W1 / 256f)), ringMat, 0, null, 0, jetBlock);
						break;
				}
			}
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
