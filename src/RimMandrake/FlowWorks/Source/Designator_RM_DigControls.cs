using System;
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks
{
	/// <summary>dig_fill_repair_in_one_place (FlowWorks 0.2.0): one Orders button uniting Dig (+0.5 m / to any supported depth),
	/// Fill (-0.5 m / restore ground) and Repair breach, with a live cut-and-work preview computed by
	/// <see cref="RM_DigControlsMath"/> (the same work formulas <see cref="JobDriver_DigCanal"/> and
	/// <see cref="JobDriver_FillInCanal"/> execute). Delegates cell acceptance and designation to the underlying designators so
	/// all existing Harmony patches (suspension bridge refusal, etc.) and job rules stay identical. Hidden when
	/// <see cref="RimMandrakeFlowWorksSettings.unifiedDigControlsEnabled"/> is off (the five legacy buttons reappear).</summary>
	public class Designator_RM_DigControls : Designator_Cells
	{
		private static readonly Color AcceptEdgeColor = new Color(0.35f, 0.85f, 1.0f, 0.9f);
		private static readonly Color RefuseEdgeColor = new Color(0.95f, 0.30f, 0.25f, 0.85f);

		public static RM_DigOrderKind activeOrder = RM_DigOrderKind.DigToDepth;
		public static int selectedDepthNotches = RM_DigDepthMath.DefaultMaxDigDepth;

		private readonly Designator_DigCanal digStep = new Designator_DigCanal();
		private readonly Designator_DigCanalTo digTo = new Designator_DigCanalTo();
		private readonly Designator_FillInCanal fillStep = new Designator_FillInCanal();
		private readonly Designator_RestoreGround restoreGround = new Designator_RestoreGround();
		private readonly Designator_RM_RepairBreach repairBreach = new Designator_RM_RepairBreach();

		private readonly List<IntVec3> acceptedCache = new List<IntVec3>();
		private readonly List<IntVec3> refusedCache = new List<IntVec3>();
		private readonly List<RM_DigCellState> stateBuf = new List<RM_DigCellState>();
		private RM_DigSelectionPreview lastPreview;
		private int lastPreviewFrame = -1;

		public Designator_RM_DigControls()
		{
			defaultLabel = "Dig / Fill";
			defaultDesc = "Dig, fill and repair excavations in one place. After you select this button, a panel above the bar offers Dig, Fill and Repair: pick Dig (one step or any supported depth up to 20 m), "
				+ "Fill (one step or restore to ground) or Repair breach, and preview the cut and its real work before ordering. "
				+ "Loose ground such as sand, mud or loose snow cannot be dug.";
			icon = ContentFinder<Texture2D>.Get("UI/Designators/FlowWorks/RM_DigCanal", true);
			useMouseIcon = true;
			soundDragSustain = SoundDefOf.Designate_DragStandard;
			soundDragChanged = SoundDefOf.Designate_DragStandard_Changed;
			soundSucceeded = SoundDefOf.Designate_Mine;
			hotKey = KeyBindingDefOf.Misc6;
		}

		public override bool Visible => RimMandrakeFlowWorksSettings.unifiedDigControlsEnabled && base.Visible;

		public static int ClampedDepth => RM_DigControlsMath.ClampSelectedDepth(
			selectedDepthNotches,
			RM_ExcavationDepth.MaxDigDepth,
			RimMandrakeFlowWorksSettings.machineDigEnabled,
			RM_DigLabor.DesignationCap,
			RimMandrakeFlowWorksSettings.digToDepthEnabled);

		/// <summary>The button in Architect > Orders always reads "Dig / Fill"; the active order's name is
		/// <see cref="ModeName"/>, shown in the panel and in the line at the mouse.</summary>
		public override string Label => RM_DigControlsMath.ButtonLabel(activeOrder);

		private static string ModeName => RM_DigControlsMath.ModeName(activeOrder, ClampedDepth);

		private Designator ActiveDelegate()
		{
			switch (activeOrder)
			{
				case RM_DigOrderKind.DigStep: return digStep;
				case RM_DigOrderKind.DigToDepth:
					Designator_DigCanalTo.chosenTarget = ClampedDepth;
					return digTo;
				case RM_DigOrderKind.FillStep: return fillStep;
				case RM_DigOrderKind.RestoreGround: return restoreGround;
				case RM_DigOrderKind.RepairBreach: return repairBreach;
				default: return digStep;
			}
		}

		private void EnsureValidOrder()
		{
			List<RM_DigOrderKind> avail = RM_DigControlsMath.AvailableOrders(
				true,
				RimMandrakeFlowWorksSettings.digToDepthEnabled,
				RimMandrakeFlowWorksSettings.fillInEnabled,
				RM_LadderParitySettings.breachRepairEnabled);
			if (!avail.Contains(activeOrder) && avail.Count > 0)
			{
				activeOrder = avail[0];
			}
		}

		public override AcceptanceReport CanDesignateCell(IntVec3 c)
		{
			EnsureValidOrder();
			return ActiveDelegate().CanDesignateCell(c);
		}

		public override void DesignateSingleCell(IntVec3 c)
		{
			EnsureValidOrder();
			ActiveDelegate().DesignateSingleCell(c);
		}

		public static RM_DigControlSettings CurrentSettings() => new RM_DigControlSettings
		{
			UnifiedControlsEnabled = RimMandrakeFlowWorksSettings.unifiedDigControlsEnabled,
			DigToDepthEnabled = RimMandrakeFlowWorksSettings.digToDepthEnabled,
			FillInEnabled = RimMandrakeFlowWorksSettings.fillInEnabled,
			BreachRepairEnabled = RM_LadderParitySettings.breachRepairEnabled,
			EdgeSinksEnabled = RimMandrakeFlowWorksSettings.edgeSinksEnabled,
			SandMudSlidesBackEnabled = RimMandrakeFlowWorksSettings.sandMudSlidesBackEnabled,
			DigRockGroundEnabled = RimMandrakeFlowWorksSettings.digRockGroundEnabled,
			DigSpoilEnabled = RimMandrakeFlowWorksSettings.digSpoilEnabled,
			IceDigEnabled = RimMandrakeFlowWorksSettings.iceDigEnabled,
			FillCostsSpoilEnabled = RimMandrakeFlowWorksSettings.fillCostsSpoilEnabled,
			CostRisesWithDepth = RimMandrakeFlowWorksSettings.digCostRisesWithDepth,
			MachineDigEnabled = RimMandrakeFlowWorksSettings.machineDigEnabled,
			ColonistCap = RM_ExcavationDepth.MaxDigDepth,
			MachineCap = RM_DigDepthMath.ClampCap(RimMandrakeFlowWorksSettings.maxMachineDigDepth),
			RockWorkMultiplier = RimMandrakeFlowWorksSettings.digRockWorkMultiplier,
			LabourMultiplier = RimMandrakeFlowWorksSettings.digLabourMultiplier,
		};

		public static RM_DigCellState ReadCellState(Map map, IntVec3 c)
		{
			if (map == null || !c.InBounds(map)) return new RM_DigCellState { InBounds = false };
			RM_MapComponent_Excavation eng = map.GetComponent<RM_MapComponent_Excavation>();
			RM_MapComponent_GroundRestore restore = map.GetComponent<RM_MapComponent_GroundRestore>();
			RM_BreachScars scars = map.GetComponent<RM_BreachScars>();
			RM_MapComponent_FillCredit credit = map.GetComponent<RM_MapComponent_FillCredit>();
			int depth = eng != null ? eng.ExcavatedDepthAt(c) : 0;
			TerrainDef terrain = depth > 0
				? (eng.OriginalTerrainAt(c) ?? (map.terrainGrid.FoundationAt(c) ?? map.terrainGrid.TopTerrainAt(c)))
				: (map.terrainGrid.FoundationAt(c) ?? map.terrainGrid.TopTerrainAt(c));
			bool undugWater = terrain != null && terrain.IsWater && !(eng != null && eng.IsExcavated(c));
			bool diggable = false;
			if (terrain?.affordances != null)
			{
				foreach (TerrainAffordanceDef a in terrain.affordances)
				{
					if (a.defName == "Diggable") { diggable = true; break; }
				}
			}
			return new RM_DigCellState
			{
				InBounds = true,
				Fogged = c.Fogged(map),
				InNoBuildEdge = c.InNoBuildEdgeArea(map),
				OnEdge = c.OnEdge(map),
				HasEdifice = c.GetEdifice(map) != null,
				HasSuspensionPart = Pits.RM_MapComponent_SuspensionBridges.AnyPartAt(map, c),
				HasPawn = c.GetFirstPawn(map) != null,
				HasDigDesignation = map.designationManager.DesignationAt(c, RimMandrakeFlowWorks_DefOf.RM_DigCanal) != null,
				HasFillDesignation = map.designationManager.DesignationAt(c, RimMandrakeFlowWorks_DefOf.RM_FillInCanal) != null,
				IsRestoreTracked = restore != null && restore.Tracks(c),
				IsSourceWater = eng != null && eng.IsSourceCell(c),
				IsUndugWater = undugWater,
				Depth = depth,
				NaturalBedDepth = eng != null ? eng.NaturalBedDepthAt(c) : 0,
				BreachScarDepth = scars != null ? scars.ScarAt(c) : 0,
				FillCredit = credit != null ? credit.CreditAt(c) : 0,
				TerrainDefName = terrain?.defName,
				TerrainCategory = terrain != null ? terrain.categoryType.ToString() : "",
				TerrainIsSoil = terrain != null && terrain.IsSoil,
				TerrainIsRock = terrain != null && RM_DigDiscovery.RockOfTerrain(terrain) != null,
				TerrainIsLayerable = terrain != null && terrain.layerable,
				TerrainIsDiggable = diggable,
			};
		}

		private void RefreshPreview(Map map)
		{
			// The draw callbacks share one preview per frame. Cell state can change under a stationary cursor.
			if (lastPreviewFrame == Time.frameCount) return;
			lastPreviewFrame = Time.frameCount;
			EnsureValidOrder();
			DesignationDragger dragger = Find.DesignatorManager?.Dragger;
			List<IntVec3> cells = dragger != null && dragger.Dragging && dragger.DragCells.Count > 0
				? dragger.DragCells
				: null;
			IntVec3 mouse = UI.MouseCell();

			acceptedCache.Clear();
			refusedCache.Clear();
			stateBuf.Clear();
			RM_DigControlSettings settings = CurrentSettings();
			int target = ClampedDepth;
			if (cells != null)
			{
				foreach (IntVec3 c in cells)
				{
					RM_DigCellState st = ReadCellState(map, c);
					stateBuf.Add(st);
					(RM_DigControlsMath.PreviewCell(activeOrder, target, st, settings).Accepted ? acceptedCache : refusedCache).Add(c);
				}
			}
			else if (mouse.InBounds(map))
			{
				RM_DigCellState st = ReadCellState(map, mouse);
				stateBuf.Add(st);
				(RM_DigControlsMath.PreviewCell(activeOrder, target, st, settings).Accepted ? acceptedCache : refusedCache).Add(mouse);
			}
			lastPreview = RM_DigControlsMath.PreviewSelection(activeOrder, target, stateBuf, settings);
		}

		public override void SelectedUpdate()
		{
			GenUI.RenderMouseoverBracket();
			Map map = Find.CurrentMap;
			if (map == null) return;
			RefreshPreview(map);
			if (acceptedCache.Count > 0) GenDraw.DrawFieldEdges(acceptedCache, AcceptEdgeColor);
			if (refusedCache.Count > 0) GenDraw.DrawFieldEdges(refusedCache, RefuseEdgeColor);
		}

		public override void DrawMouseAttachments()
		{
			base.DrawMouseAttachments();
			Map map = Find.CurrentMap;
			if (map == null) return;
			RefreshPreview(map);
			string line;
			if (lastPreview.AcceptedCount > 0)
			{
				string hrs = lastPreview.DiggerHours >= 24.0
					? lastPreview.DiggerDays.ToString("0.#") + " d"
					: lastPreview.DiggerHours.ToString("0.#") + " h";
				line = ModeName + ": " + lastPreview.AcceptedCount + " sq (" + lastPreview.TotalNotches + " cuts, "
					+ lastPreview.TotalWork.ToString("N0") + " work, ~" + hrs + ")";
				if (lastPreview.SpoilCreditNeeded > 0)
				{
					int gravel = (lastPreview.SpoilCreditNeeded + 1) / 2;
					line += " | " + gravel + " gravel";
				}
				if (lastPreview.NeedsMachine)
				{
					line += " | machines only";
				}
			}
			else if (!string.IsNullOrEmpty(lastPreview.FirstRefusal))
			{
				line = lastPreview.FirstRefusal;
			}
			else
			{
				return;
			}
			Vector2 m = UI.MousePositionOnUIInverted;
			Text.Font = GameFont.Small;
			float w = Mathf.Clamp(Text.CalcSize(line).x + 18f, 180f, 520f);
			Rect r = new Rect(m.x + 24f, m.y + 24f, w, 26f);
			Widgets.DrawBoxSolid(r, new Color(0f, 0f, 0f, 0.72f));
			Widgets.Label(new Rect(r.x + 6f, r.y + 2f, r.width - 10f, r.height), line);
		}

		public override void DoExtraGuiControls(float leftX, float bottomY)
		{
			EnsureValidOrder();
			bool showDepth = activeOrder == RM_DigOrderKind.DigToDepth && RimMandrakeFlowWorksSettings.digToDepthEnabled;
			float height = showDepth ? 126f : 72f;
			float width = 340f;
			Rect panel = new Rect(leftX, bottomY - height - 8f, width, height);
			Find.WindowStack.ImmediateWindow(7814209, panel, WindowLayer.GameUI, delegate
			{
				Rect inner = panel.AtZero().ContractedBy(6f);
				Text.Font = GameFont.Small;
				// Row 1: Dig | Fill | Repair in one place
				float y = inner.y;
				float bw = (inner.width - 8f) / 3f;
				DrawModeBtn(new Rect(inner.x, y, bw, 26f), "Dig", RM_DigControlsMath.GroupOf(activeOrder) == RM_DigControlGroup.Dig,
					() => activeOrder = RimMandrakeFlowWorksSettings.digToDepthEnabled ? RM_DigOrderKind.DigToDepth : RM_DigOrderKind.DigStep);
				if (RimMandrakeFlowWorksSettings.fillInEnabled)
				{
					DrawModeBtn(new Rect(inner.x + bw + 4f, y, bw, 26f), "Fill", RM_DigControlsMath.GroupOf(activeOrder) == RM_DigControlGroup.Fill,
						() => activeOrder = RM_DigOrderKind.FillStep);
				}
				if (RM_LadderParitySettings.breachRepairEnabled)
				{
					DrawModeBtn(new Rect(inner.x + 2f * (bw + 4f), y, bw, 26f), "Repair", activeOrder == RM_DigOrderKind.RepairBreach,
						() => activeOrder = RM_DigOrderKind.RepairBreach);
				}
				y += 30f;

				// Row 2: Sub-option for the active group
				if (RM_DigControlsMath.GroupOf(activeOrder) == RM_DigControlGroup.Dig)
				{
					float hw = (inner.width - 4f) / 2f;
					DrawModeBtn(new Rect(inner.x, y, hw, 24f), "Dig +0.5 m", activeOrder == RM_DigOrderKind.DigStep, () => activeOrder = RM_DigOrderKind.DigStep);
					if (RimMandrakeFlowWorksSettings.digToDepthEnabled)
					{
						DrawModeBtn(new Rect(inner.x + hw + 4f, y, hw, 24f), "Dig to depth", activeOrder == RM_DigOrderKind.DigToDepth, () => activeOrder = RM_DigOrderKind.DigToDepth);
					}
					y += 28f;
					if (showDepth)
					{
						int cap = RM_DigLabor.DesignationCap;
						int cur = ClampedDepth;
						// Row 3: stepper + slider over every supported depth 1..cap
						if (Widgets.ButtonText(new Rect(inner.x, y, 28f, 24f), "-")) selectedDepthNotches = Math.Max(1, cur - 1);
						if (Widgets.ButtonText(new Rect(inner.x + 30f, y, 28f, 24f), "+")) selectedDepthNotches = Math.Min(cap, cur + 1);
						Widgets.Label(new Rect(inner.x + 64f, y + 2f, 70f, 22f), RM_Volume.FormatFloorMetres(cur));
						float sl = Widgets.HorizontalSlider(new Rect(inner.x + 136f, y + 2f, inner.width - 136f, 22f), cur, 1f, Math.Max(1f, cap), true, null, null, null, 1f);
						selectedDepthNotches = RM_DigControlsMath.ClampSelectedDepth(Mathf.RoundToInt(sl), RM_ExcavationDepth.MaxDigDepth,
							RimMandrakeFlowWorksSettings.machineDigEnabled, cap, true);
						y += 26f;
						// Row 4: quick presets
						int[] presets = RM_DigControlsMath.QuickDepthPresets(RM_ExcavationDepth.MaxDigDepth, RimMandrakeFlowWorksSettings.machineDigEnabled, cap, true);
						float pw = (inner.width - 3f * (presets.Length - 1)) / Math.Max(1, presets.Length);
						for (int i = 0; i < presets.Length; i++)
						{
							int p = presets[i];
							DrawModeBtn(new Rect(inner.x + i * (pw + 3f), y, pw, 22f), RM_Volume.FormatFloorMetres(p), cur == p, () => selectedDepthNotches = p);
						}
					}
				}
				else if (RM_DigControlsMath.GroupOf(activeOrder) == RM_DigControlGroup.Fill)
				{
					float hw = (inner.width - 4f) / 2f;
					DrawModeBtn(new Rect(inner.x, y, hw, 24f), "Fill in 0.5 m", activeOrder == RM_DigOrderKind.FillStep, () => activeOrder = RM_DigOrderKind.FillStep);
					DrawModeBtn(new Rect(inner.x + hw + 4f, y, hw, 24f), "Restore ground", activeOrder == RM_DigOrderKind.RestoreGround, () => activeOrder = RM_DigOrderKind.RestoreGround);
				}
				else
				{
					Widgets.Label(new Rect(inner.x, y + 2f, inner.width, 24f), "Drag over raider-filled squares to dig them back out.");
				}
			}, true, false, 1f);
		}

		private void DrawModeBtn(Rect r, string label, bool selected, Action onClick)
		{
			Color prev = GUI.color;
			if (selected) GUI.color = new Color(0.75f, 0.95f, 1f);
			if (Widgets.ButtonText(r, label))
			{
				onClick();
				lastPreviewFrame = -1;
			}
			GUI.color = prev;
		}

		/// <summary>Live scene probe (scene_dig_controls):
		/// - "orders": lists visible FlowWorks dig/fill/repair designators in Architect > Orders and supported depths.
		/// - "preview;OrderKind;target;x,z,w,h": runs RM_DigControlsMath.PreviewSelection on the map rect.
		/// - "order;OrderKind;target;x,z,w,h": selects the unified designator, picks mode/depth, designates accepted cells,
		///   and reports accepted count, refused count, first refusal, preview work and real single-cut job work.</summary>
		public static string ProofControl(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null) return "REFUSED: no current map";
			string[] parts = (arg ?? "").Split(';');
			string verb = parts.Length > 0 ? parts[0] : "";
			if (verb == "orders")
			{
				DesignationCategoryDef ordersCat = DefDatabase<DesignationCategoryDef>.GetNamedSilentFail("Orders");
				if (ordersCat == null) return "REFUSED: no Orders category";
				var vis = new List<string>();
				Designator_RM_DigControls unified = null;
				foreach (Designator d in ordersCat.ResolvedAllowedDesignators)
				{
					if (d == null || !d.Visible) continue;
					string tn = d.GetType().Name;
					if (tn == "Designator_RM_DigControls" || tn == "Designator_DigCanal" || tn == "Designator_DigCanalTo"
						|| tn == "Designator_FillInCanal" || tn == "Designator_RestoreGround" || tn == "Designator_RM_RepairBreach")
					{
						vis.Add(tn);
						if (d is Designator_RM_DigControls controls) unified = controls;
					}
				}
				int[] depths = RM_DigControlsMath.SupportedDepths(RM_ExcavationDepth.MaxDigDepth,
					RimMandrakeFlowWorksSettings.machineDigEnabled, RM_DigLabor.DesignationCap, RimMandrakeFlowWorksSettings.digToDepthEnabled);
				List<RM_DigOrderKind> avail = RM_DigControlsMath.AvailableOrders(RimMandrakeFlowWorksSettings.unifiedDigControlsEnabled,
					RimMandrakeFlowWorksSettings.digToDepthEnabled, RimMandrakeFlowWorksSettings.fillInEnabled, RM_LadderParitySettings.breachRepairEnabled);
				int stableLabels = 0;
				if (unified != null)
				{
					RM_DigOrderKind previousOrder = activeOrder;
					try
					{
						foreach (RM_DigOrderKind order in avail)
						{
							activeOrder = order;
							if (unified.Label == "Dig / Fill") stableLabels++;
						}
					}
					finally
					{
						activeOrder = previousOrder;
					}
				}
				return "ORDERS visible=" + (vis.Count > 0 ? string.Join(",", vis) : "none")
					+ " modes=" + avail.Count + " stableLabels=" + stableLabels + " depths=" + depths.Length + " min=" + (depths.Length > 0 ? depths[0] : 0)
					+ " max=" + (depths.Length > 0 ? depths[depths.Length - 1] : 0);
			}
			if ((verb == "preview" || verb == "order") && parts.Length == 4)
			{
				if (!Enum.TryParse(parts[1], out RM_DigOrderKind kind) || !int.TryParse(parts[2], out int target))
					return "REFUSED: bad mode or target";
				string[] rc = parts[3].Split(',');
				if (rc.Length != 4 || !int.TryParse(rc[0], out int x0) || !int.TryParse(rc[1], out int z0)
					|| !int.TryParse(rc[2], out int w) || !int.TryParse(rc[3], out int h))
					return "REFUSED: bad rect";
				var cells = new List<IntVec3>();
				var states = new List<RM_DigCellState>();
				for (int x = x0; x < x0 + w; x++)
				for (int z = z0; z < z0 + h; z++)
				{
					IntVec3 c = new IntVec3(x, 0, z);
					cells.Add(c);
					states.Add(ReadCellState(map, c));
				}
				RM_DigControlSettings s = CurrentSettings();
				RM_DigSelectionPreview pv = RM_DigControlsMath.PreviewSelection(kind, target, states, s);
				int designated = 0;
				string firstDesRefusal = "-";
				if (verb == "order")
				{
					var des = new Designator_RM_DigControls();
					activeOrder = kind;
					selectedDepthNotches = target;
					foreach (IntVec3 c in cells)
					{
						AcceptanceReport rep = des.CanDesignateCell(c);
						if (rep.Accepted)
						{
							des.DesignateSingleCell(c);
							designated++;
						}
						else if (firstDesRefusal == "-" && !string.IsNullOrEmpty(rep.Reason))
						{
							firstDesRefusal = rep.Reason.Replace(' ', '_');
						}
					}
				}
				string firstRef = string.IsNullOrEmpty(pv.FirstRefusal) ? "-" : pv.FirstRefusal.Replace(' ', '_');
				return (verb == "order" ? "ORDER" : "PREVIEW")
					+ " accepted=" + pv.AcceptedCount + " refused=" + pv.RefusedCount + " designated=" + designated
					+ " notches=" + pv.TotalNotches + " work=" + pv.TotalWork
					+ " hours=" + pv.DiggerHours.ToString("0.###")
					+ " firstRefusal=" + firstRef + " desRefusal=" + firstDesRefusal;
			}
			return "REFUSED: unknown ProofControl verb";
		}
	}
}
