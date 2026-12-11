using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.FlowWorks.LiquidTypes;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>
	/// monitor_opens_network_panel + set_liquid_per_tank_and_outlet (FlowWorks 0.2.0):
	/// A central network monitor console on a pipe network. Only while a monitor stands on the connected network can the
	/// player open the network panel (from the monitor or any connected tank/sprinkler/machine), viewing total stock per
	/// liquid, in/out flows, and each end's chosen liquid — and editing choices directly from the panel.
	/// </summary>
	public class Building_RM_CentralMonitor : Building
	{
		public override IEnumerable<Gizmo> GetGizmos()
		{
			foreach (Gizmo g in base.GetGizmos()) yield return g;
			if (RM_MachinerySettings.networkMonitorEnabled && Faction == Faction.OfPlayer)
			{
				yield return RM_NetworkMonitor.PanelGizmo(Map, this);
			}
		}

		public override string GetInspectString()
		{
			string s = base.GetInspectString();
			string line = RM_MachinerySettings.networkMonitorEnabled
				? "Network monitor active: open the network panel here or on any connected tank or outlet."
				: "Network monitor switched off in Mod Settings.";
			return s.NullOrEmpty() ? line : s + "\n" + line;
		}
	}

	public class Dialog_RM_NetworkPanel : Window
	{
		private readonly Map map;
		private readonly Thing origin;
		private Vector2 scrollPos;

		public override Vector2 InitialSize => new Vector2(620f, 520f);

		public Dialog_RM_NetworkPanel(Map map, Thing origin)
		{
			this.map = map;
			this.origin = origin;
			doCloseX = true;
			absorbInputAroundWindow = false;
			closeOnClickedOutside = true;
		}

		public override void DoWindowContents(Rect inRect)
		{
			var model = RM_NetworkMonitor.BuildModelFor(map, origin);
			Text.Font = GameFont.Medium;
			Widgets.Label(new Rect(inRect.x, inRect.y, inRect.width, 32f), "Pipe Network Monitor");
			Text.Font = GameFont.Small;

			if (model == null)
			{
				Widgets.Label(new Rect(inRect.x, inRect.y + 40f, inRect.width, 30f),
					"No central monitor is connected to this pipe network.");
				return;
			}

			float curY = inRect.y + 38f;
			Widgets.Label(new Rect(inRect.x, curY, inRect.width, 24f), "Stock & flows by liquid:");
			curY += 24f;
			var keys = model.StockByLiquid.Keys
				.Union(model.InFlowByLiquid.Keys)
				.Union(model.OutFlowByLiquid.Keys)
				.OrderBy(k => k)
				.ToList();
			if (keys.Count == 0)
			{
				Widgets.Label(new Rect(inRect.x + 10f, curY, inRect.width - 10f, 22f), "(empty network)");
				curY += 22f;
			}
			else
			{
				foreach (string k in keys)
				{
					model.StockByLiquid.TryGetValue(k, out int st);
					model.InFlowByLiquid.TryGetValue(k, out int inf);
					model.OutFlowByLiquid.TryGetValue(k, out int outf);
					LiquidDef ld = DefDatabase<LiquidDef>.GetNamedSilentFail(k);
					string name = ld != null ? ld.LabelCap.ToString() : k;
					Widgets.Label(new Rect(inRect.x + 10f, curY, inRect.width - 10f, 22f),
						$"{name}: {RM_Volume.FormatUnits(st)}  (in +{RM_Volume.FormatUnits(inf)}/d, out -{RM_Volume.FormatUnits(outf)}/d)");
					curY += 22f;
				}
			}

			curY += 8f;
			Widgets.DrawLineHorizontal(inRect.x, curY, inRect.width);
			curY += 8f;
			Widgets.Label(new Rect(inRect.x, curY, inRect.width, 24f), "Connected tanks & outlets:");
			curY += 26f;

			Rect outRect = new Rect(inRect.x, curY, inRect.width, inRect.yMax - curY - 4f);
			Rect viewRect = new Rect(0f, 0f, outRect.width - 16f, Math.Max(30f, model.Endpoints.Count * 30f));
			Widgets.BeginScrollView(outRect, ref scrollPos, viewRect);
			float y = 0f;
			foreach (var ep in model.Endpoints)
			{
				Rect row = new Rect(0f, y, viewRect.width, 26f);
				string choiceLabel = string.IsNullOrEmpty(ep.ChosenLiquid)
					? "Unset"
					: (DefDatabase<LiquidDef>.GetNamedSilentFail(ep.ChosenLiquid)?.LabelCap.ToString() ?? ep.ChosenLiquid);
				Widgets.Label(new Rect(row.x, row.y, row.width - 150f, row.height),
					$"{ep.Kind}: {ep.Label}  [{choiceLabel}]");
				if (RM_MachinerySettings.liquidPickerEnabled && RM_LiquidPickerMath.PanelKindEditable(ep.Kind))
				{
					bool canEdit = ep.Kind != "Tank" || RM_LiquidPickerMath.CanChangeTankChoice(ep.StoredUnits);
					if (Widgets.ButtonText(new Rect(row.xMax - 140f, row.y, 136f, 24f), canEdit ? "Set liquid..." : "Drain first"))
					{
						if (canEdit)
						{
							int targetId = ep.Id;
							RM_NetworkMonitor.OpenLiquidPickerMenu(ep.ChosenLiquid, true, picked =>
							{
								RM_NetworkMonitor.ApplyChoiceById(map, targetId, picked);
							});
						}
					}
				}
				y += 30f;
			}
			Widgets.EndScrollView();
		}
	}

	public static class RM_NetworkMonitor
	{
		public static bool NetworkHasMonitor(Map map, Thing origin)
		{
			if (!RM_MachinerySettings.networkMonitorEnabled || map == null || origin == null || !origin.Spawned)
			{
				return false;
			}
			if (origin is Building_RM_CentralMonitor)
			{
				return true;
			}
			foreach (RM_NetComponent c in RM_LiquidNet.Components(map).ComponentsOf(origin))
			{
				if (c.Refused) continue;
				foreach (object m in c.Machines)
				{
					if (m is Building_RM_CentralMonitor mon && mon.Spawned)
					{
						return true;
					}
				}
			}
			return false;
		}

		public static RM_LiquidPickerMath.NetworkPanelModel BuildModelFor(Map map, Thing origin)
		{
			bool hasMon = NetworkHasMonitor(map, origin);
			if (!hasMon)
			{
				return RM_LiquidPickerMath.BuildPanelModel(RM_MachinerySettings.networkMonitorEnabled, false, null);
			}
			var endpoints = new List<RM_LiquidPickerMath.PanelEndpoint>();
			var seen = new HashSet<int>();
			var pumps = new List<Building_LiquidPump>();
			foreach (RM_NetComponent c in RM_LiquidNet.Components(map).ComponentsOf(origin))
			{
				if (c.Refused) continue;
				foreach (object tObj in c.Tanks)
				{
					if (!(tObj is Building_LiquidTank t) || !t.Spawned || !seen.Add(t.thingIDNumber)) continue;
					endpoints.Add(new RM_LiquidPickerMath.PanelEndpoint
					{
						Id = t.thingIDNumber,
						Label = t.LabelShortCap,
						Kind = "Tank",
						ChosenLiquid = t.chosenLiquid?.defName,
						StoredLiquid = t.storedLiquid?.defName,
						StoredUnits = t.storedUnits,
						Capacity = t.Capacity,
					});
				}
				foreach (object mObj in c.Machines)
				{
					if (!(mObj is Thing m) || !m.Spawned || !seen.Add(m.thingIDNumber)) continue;
					var sp = (m as ThingWithComps)?.GetComp<Sprinklers.CompRM_SprinklerBase>();
					if (sp != null)
					{
						endpoints.Add(new RM_LiquidPickerMath.PanelEndpoint
						{
							Id = m.thingIDNumber,
							Label = m.LabelShortCap,
							Kind = "Sprinkler",
							ChosenLiquid = sp.chosenLiquid?.defName,
							OutFlowPerDay = sp.lastNeed * 24,
						});
					}
					else if (m is Building_RM_Fountain fountain)
					{
						endpoints.Add(RM_LiquidPickerMath.FountainEndpoint(m.thingIDNumber, m.LabelShortCap, fountain.chosenLiquid?.defName));
					}
					else if (m is Building_LiquidPump pump)
					{
						pumps.Add(pump);
						endpoints.Add(new RM_LiquidPickerMath.PanelEndpoint
						{
							Id = m.thingIDNumber,
							Label = m.LabelShortCap,
							Kind = "Pump",
						});
					}
					else if (m is Building_RM_CentralMonitor)
					{
						endpoints.Add(new RM_LiquidPickerMath.PanelEndpoint
						{
							Id = m.thingIDNumber,
							Label = m.LabelShortCap,
							Kind = "Monitor",
						});
					}
				}
			}
			foreach (RM_NetComponent c in RM_LiquidNet.Components(map).ComponentsOf(origin))
			{
				if (c.Refused) continue;
				foreach (RM_NetPort port in c.Ports)
				{
					// a hose's Outflow end: its reel is the thing the panel names and changes
					if (port.Role != RM_FreeEndRole.Outflow || !(port.Reel is Hose.CompHoseReel reel) || reel.parent == null || !reel.parent.Spawned || !seen.Add(reel.parent.thingIDNumber)) continue;
					var endpoint = RM_LiquidPickerMath.HoseEndpoint(reel.parent.thingIDNumber, reel.parent.LabelShortCap, reel.chosenLiquid?.defName);
					var flow = RM_LiquidNet.RecentDumpFlow(port);
					endpoint.OutFlowLiquid = flow.liquid;
					endpoint.OutFlowPerDay = (int)Math.Min(int.MaxValue, (long)flow.units * (GenDate.TicksPerDay / RM_PumpMath.CycleTicks));
					endpoints.Add(endpoint);
				}
			}
			var model = RM_LiquidPickerMath.BuildPanelModel(RM_MachinerySettings.networkMonitorEnabled, true, endpoints);
			foreach (Building_LiquidPump pump in pumps)
			{
				var totals = pump.pourMode ? model.OutFlowByLiquid : model.InFlowByLiquid;
				foreach (var flow in pump.RecentFlowByLiquid())
				{
					totals.TryGetValue(flow.Key, out int current);
					long daily = (long)flow.Value * (GenDate.TicksPerDay / RM_PumpMath.CycleTicks);
					totals[flow.Key] = (int)Math.Min(int.MaxValue, current + daily);
				}
			}
			return model;
		}

		public static void OpenPanel(Map map, Thing origin)
		{
			if (!NetworkHasMonitor(map, origin)) return;
			Find.WindowStack.Add(new Dialog_RM_NetworkPanel(map, origin));
		}

		public static Command_Action PanelGizmo(Map map, Thing origin)
		{
			return new Command_Action
			{
				defaultLabel = "Network panel",
				defaultDesc = "Open the pipe network monitor panel to inspect stock, flows, and liquid choices across this network.",
				icon = ContentFinder<Texture2D>.Get("UI/Commands/ViewQuest", false) ?? BaseContent.BadTex,
				action = () => OpenPanel(map, origin),
			};
		}

		public static void OpenLiquidPickerMenu(string currentDefName, bool canChange, Action<LiquidDef> onPick)
		{
			if (!canChange) return;
			var opts = new List<FloatMenuOption>
			{
				new FloatMenuOption("Unset (any liquid)" + (string.IsNullOrEmpty(currentDefName) ? " (current)" : ""), () => onPick(null))
			};
			foreach (LiquidDef ld in DefDatabase<LiquidDef>.AllDefsListForReading.OrderBy(d => d.label))
			{
				LiquidDef chosen = ld;
				string mark = chosen.defName == currentDefName ? " (current)" : "";
				opts.Add(new FloatMenuOption(chosen.LabelCap + mark, () => onPick(chosen)));
			}
			Find.WindowStack.Add(new FloatMenu(opts));
		}

		public static bool ApplyChoiceById(Map map, int thingId, LiquidDef picked)
		{
			if (map == null) return false;
			foreach (Thing b in map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial))
			{
				if (b.thingIDNumber != thingId) continue;
				if (b is Building_LiquidTank t)
				{
					if (!RM_LiquidPickerMath.CanChangeTankChoice(t.storedUnits)) return false;
					t.chosenLiquid = picked;
					RM_LiquidNet.Bump(map);
					return true;
				}
				if (b is Building_RM_Fountain fountain)
				{
					fountain.chosenLiquid = picked;
					return true;
				}
				var reel = (b as ThingWithComps)?.GetComp<Hose.CompHoseReel>();
				if (reel != null)
				{
					reel.chosenLiquid = picked;
					return true;
				}
				var sp = (b as ThingWithComps)?.GetComp<Sprinklers.CompRM_SprinklerBase>();
				if (sp != null)
				{
					sp.chosenLiquid = picked;
					return true;
				}
			}
			return false;
		}

		/// <summary>Live proof readout for scene_two_liquids_one_network.</summary>
		public static string ProofTwoLiquids(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null) return "REFUSED: no map";
			var stock = new Dictionary<string, int>();
			int waterTanks = 0, fuelTanks = 0;
			foreach (Thing b in map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial))
			{
				if (!(b is Building_LiquidTank t) || !t.Spawned) continue;
				if (t.storedLiquid != null && t.storedUnits > 0)
				{
					stock.TryGetValue(t.storedLiquid.defName, out int cur);
					stock[t.storedLiquid.defName] = cur + t.storedUnits;
					if (t.storedLiquid.defName == RM_LiquidPickerMath.FreshWaterDefName) waterTanks++;
					else if (t.storedLiquid.defName == "RM_Liquid_Chemfuel") fuelTanks++;
				}
			}
			string waterPick = RM_LiquidPickerMath.ResolveOutletLiquid(RM_MachinerySettings.liquidPickerEnabled,
				RM_LiquidPickerMath.FreshWaterDefName, stock, "RM_Liquid_Chemfuel");
			string fuelPick = RM_LiquidPickerMath.ResolveOutletLiquid(RM_MachinerySettings.liquidPickerEnabled,
				"RM_Liquid_Chemfuel", stock, RM_LiquidPickerMath.FreshWaterDefName);
			var emptyWater = new Dictionary<string, int> { { "RM_Liquid_Chemfuel", 50000 } };
			string waitPick = RM_LiquidPickerMath.ResolveOutletLiquid(RM_MachinerySettings.liquidPickerEnabled,
				RM_LiquidPickerMath.FreshWaterDefName, emptyWater, "RM_Liquid_Chemfuel");
			return $"TWOLIQUIDS waterTanks={waterTanks} fuelTanks={fuelTanks} waterPick={(waterPick ?? "WAIT")} fuelPick={(fuelPick ?? "WAIT")} waitWhenEmpty={(waitPick == null ? 1 : 0)}";
		}

		/// <summary>Live proof readout for scene_network_panel: verifies panel is null without monitor and present with monitor.</summary>
		public static string ProofNetworkPanel(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null) return "REFUSED: no map";
			Building_LiquidTank firstTank = null;
			Building_RM_CentralMonitor mon = null;
			foreach (Thing b in map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial))
			{
				if (!b.Spawned) continue;
				if (firstTank == null && b is Building_LiquidTank tk) firstTank = tk;
				if (mon == null && b is Building_RM_CentralMonitor cm) mon = cm;
			}
			if (firstTank == null) return "REFUSED: no tank on map";
			bool hasMon = NetworkHasMonitor(map, firstTank);
			var model = BuildModelFor(map, firstTank);
			int eps = model?.Endpoints.Count ?? 0;
			int stocks = model?.StockByLiquid.Count ?? 0;
			return $"NETPANEL hasMonitor={(hasMon ? 1 : 0)} panelOpen={(model != null ? 1 : 0)} endpoints={eps} liquids={stocks} monitorPresent={(mon != null ? 1 : 0)}";
		}
	}
}
