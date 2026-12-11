using System;
using System.Collections.Generic;

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>
	/// set_liquid_per_tank_and_outlet + monitor_opens_network_panel (FlowWorks 0.2.0):
	///   - Water and fuel (or any two liquids) stay apart on one shared pipe network by setting liquid choices per tank
	///     and per outlet.
	///   - An unset empty tank adopts the first fill; an empty tank can be set or cleared; a set tank accepts only its
	///     chosen liquid; a stocked tank holds its stored liquid until drained.
	///   - A set outlet draws ONLY its chosen liquid (respecting the drinking reserve for fresh water) or waits — never
	///     falls back to the largest stock on the network. Unset outlets (saves from before kinds) keep legacy fallback.
	///   - The network panel model lists total stock per liquid, in/out flows, and each connected part's choice, and
	///     exists ONLY when a central monitor (RM_CentralMonitor) is on the connected network.
	/// Verse-free: compiled into Source/SelfTest (LiquidPickerChecks.cs).
	/// </summary>
	public static class RM_LiquidPickerMath
	{
		public const string FreshWaterDefName = "RM_Liquid_FreshWater";

		/// <summary>Whether a tank may accept incomingLiquid given its optional chosenLiquid and current contents.</summary>
		public static bool TankAccepts(string tankChosenLiquid, string tankStoredLiquid, int tankStoredUnits, string incomingLiquid)
		{
			if (string.IsNullOrEmpty(incomingLiquid)) return false;
			if (tankStoredUnits > 0)
			{
				return string.Equals(tankStoredLiquid, incomingLiquid, StringComparison.Ordinal);
			}
			if (!string.IsNullOrEmpty(tankChosenLiquid))
			{
				return string.Equals(tankChosenLiquid, incomingLiquid, StringComparison.Ordinal);
			}
			return true; // unset & empty adopts first fill
		}

		/// <summary>An empty tank can be set to a liquid or cleared; a non-empty tank keeps its liquid until drained.</summary>
		public static bool CanChangeTankChoice(int tankStoredUnits) => tankStoredUnits <= 0;

		/// <summary>Resolves which liquid an outlet draws from the shared network.
		/// When pickerEnabled is true and chosenLiquid is set, returns chosenLiquid iff spendable stock > 0
		/// (after drinkingReserveUnits for FreshWater when !allowDrinkingReserve), otherwise null (wait — never fall back).
		/// When chosenLiquid is null/empty (pre-0.2.0 save) or pickerEnabled is false, returns fallbackLargestStock.</summary>
		public static string ResolveOutletLiquid(
			bool pickerEnabled,
			string chosenLiquid,
			IReadOnlyDictionary<string, int> networkStockByLiquid,
			string fallbackLargestStock,
			bool allowDrinkingReserve = false,
			int drinkingReserveUnits = 0)
		{
			if (!pickerEnabled || string.IsNullOrEmpty(chosenLiquid))
			{
				return fallbackLargestStock;
			}
			if (networkStockByLiquid == null || !networkStockByLiquid.TryGetValue(chosenLiquid, out int avail))
			{
				return null;
			}
			if (!allowDrinkingReserve && string.Equals(chosenLiquid, FreshWaterDefName, StringComparison.Ordinal))
			{
				avail -= Math.Max(0, drinkingReserveUnits);
			}
			return avail > 0 ? chosenLiquid : null;
		}

		/// <summary>set_liquid_per_tank_and_outlet: "A fountain is never fed a fuel that the player did not choose." The liquid a
		/// fountain falls back to when its choice is unset or the picker is switched off: the largest stock on the network that
		/// is not a fuel (<paramref name="isFuel"/>), or that is the fountain's own chosen liquid. Null: nothing it may take.</summary>
		public static string FountainFallback(IReadOnlyDictionary<string, int> networkStockByLiquid, string chosenLiquid, Func<string, bool> isFuel)
		{
			if (networkStockByLiquid == null)
			{
				return null;
			}
			string best = null;
			int bestAmt = 0;
			foreach (KeyValuePair<string, int> kv in networkStockByLiquid)
			{
				if (kv.Value <= bestAmt)
				{
					continue;
				}
				if (isFuel != null && isFuel(kv.Key) && !string.Equals(kv.Key, chosenLiquid, StringComparison.Ordinal))
				{
					continue;
				}
				best = kv.Key;
				bestAmt = kv.Value;
			}
			return best;
		}

		/// <summary>set_liquid_per_tank_and_outlet, an outflow hose end: whether an Outflow end set to <paramref name="chosenLiquid"/> lets
		/// <paramref name="liquid"/> out. Unset (or the picker switched off) lets any liquid out, as in 0.1.0; a set end lets only its own.</summary>
		public static bool OutflowAllows(bool pickerEnabled, string chosenLiquid, string liquid)
		{
			if (!pickerEnabled || string.IsNullOrEmpty(chosenLiquid)) return true;
			return string.Equals(chosenLiquid, liquid, StringComparison.Ordinal);
		}

		/// <summary>monitor_opens_network_panel: the panel's row for a fountain on the network (its liquid choice; unset = null).</summary>
		public static PanelEndpoint FountainEndpoint(int id, string label, string chosenLiquid) =>
			new PanelEndpoint { Id = id, Label = label, Kind = "Fountain", ChosenLiquid = chosenLiquid };

		/// <summary>monitor_opens_network_panel: the panel's row for a hose's Outflow end (its liquid choice; unset = null).</summary>
		public static PanelEndpoint HoseEndpoint(int id, string label, string chosenLiquid) =>
			new PanelEndpoint { Id = id, Label = label, Kind = "Hose", ChosenLiquid = chosenLiquid };

		/// <summary>The panel kinds whose liquid choice the player changes in the panel (a pump or a monitor has none).</summary>
		public static bool PanelKindEditable(string kind) => kind == "Tank" || kind == "Sprinkler" || kind == "Fountain" || kind == "Hose";

		public struct PanelEndpoint
		{
			public int Id;
			public string Label;
			public string Kind;          // "Tank", "Sprinkler", "Fountain", "Hose", "Pump", "Monitor"
			public string ChosenLiquid;  // null = unset
			public string StoredLiquid;  // for tanks
			public int StoredUnits;
			public int Capacity;
			public int InFlowPerDay;
			public int OutFlowPerDay;
			public string OutFlowLiquid; // actual liquid when supplied by a transfer meter
		}

		public sealed class NetworkPanelModel
		{
			public bool HasMonitor;
			public Dictionary<string, int> StockByLiquid = new Dictionary<string, int>();
			public Dictionary<string, int> InFlowByLiquid = new Dictionary<string, int>();
			public Dictionary<string, int> OutFlowByLiquid = new Dictionary<string, int>();
			public List<PanelEndpoint> Endpoints = new List<PanelEndpoint>();
		}

		/// <summary>Builds the network panel model for one connected network component. Returns null when the monitor
		/// switch is off or the component has no central monitor (so no panel opens without a monitor).</summary>
		public static NetworkPanelModel BuildPanelModel(bool monitorEnabled, bool networkHasMonitor, IEnumerable<PanelEndpoint> endpoints)
		{
			if (!monitorEnabled || !networkHasMonitor)
			{
				return null;
			}
			var model = new NetworkPanelModel { HasMonitor = true };
			if (endpoints != null)
			{
				foreach (var ep in endpoints)
				{
					model.Endpoints.Add(ep);
					if (!string.IsNullOrEmpty(ep.StoredLiquid) && ep.StoredUnits > 0)
					{
						model.StockByLiquid.TryGetValue(ep.StoredLiquid, out int cur);
						model.StockByLiquid[ep.StoredLiquid] = cur + ep.StoredUnits;
					}
					string flowKey = !string.IsNullOrEmpty(ep.ChosenLiquid) ? ep.ChosenLiquid : ep.StoredLiquid;
					if (!string.IsNullOrEmpty(flowKey) && ep.InFlowPerDay > 0)
					{
						model.InFlowByLiquid.TryGetValue(flowKey, out int curIn);
						model.InFlowByLiquid[flowKey] = curIn + ep.InFlowPerDay;
					}
					string outKey = ep.OutFlowLiquid ?? flowKey;
					if (!string.IsNullOrEmpty(outKey) && ep.OutFlowPerDay > 0)
					{
						model.OutFlowByLiquid.TryGetValue(outKey, out int curOut);
						model.OutFlowByLiquid[outKey] = (int)Math.Min(int.MaxValue, (long)curOut + ep.OutFlowPerDay);
					}
				}
			}
			return model;
		}

		/// <summary>Edits an endpoint's chosen liquid in the panel model. Respects CanChangeTankChoice for tanks.</summary>
		public static bool TrySetEndpointChoice(List<PanelEndpoint> endpoints, int id, string newLiquid)
		{
			if (endpoints == null) return false;
			for (int i = 0; i < endpoints.Count; i++)
			{
				if (endpoints[i].Id != id) continue;
				var ep = endpoints[i];
				if (ep.Kind == "Tank" && !CanChangeTankChoice(ep.StoredUnits))
				{
					return false;
				}
				ep.ChosenLiquid = newLiquid;
				endpoints[i] = ep;
				return true;
			}
			return false;
		}
	}
}
