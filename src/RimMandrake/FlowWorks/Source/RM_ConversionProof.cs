using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.FlowWorks.Machinery;
using RimMandrake.FlowWorks.Sheet;
using RimMandrake.FlowWorks.Sprinklers;
using Verse;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// Bridge proof helper for sc_every_switch_off (FlowWorks 0.2.0 feature_switches_plain_by_conditions):
	/// toggles every FlowWorks bool switch off, verifies zero FlowWorks condition gates remain active,
	/// and restores defaults via RM_SettingsReset.ResetAll so the scene leaves the game clean.
	/// </summary>
	public static class RM_ConversionProof
	{
		private static List<Type> AllSettingsTypes()
		{
			var list = new List<Type>();
			foreach (Type t in typeof(RM_ConversionProof).Assembly.GetTypes())
			{
				if (t == null || !t.IsClass) continue;
				if (!t.Name.EndsWith("Settings", StringComparison.Ordinal)) continue;
				if (t.Namespace == null || !t.Namespace.StartsWith("RimMandrake.FlowWorks", StringComparison.Ordinal)) continue;
				list.Add(t);
			}
			return list;
		}

		/// <summary>
		/// Toggles every FlowWorks bool setting off, checks that VFE water rule and major 0.2.0 gates read off,
		/// then restores every snapshotted setting via RM_SettingsReset.ResetAll.
		/// </summary>
		public static string ProofEverySwitchOff(string arg)
		{
			List<Type> types = AllSettingsTypes();
			var snapshots = new List<(Type t, Dictionary<string, object> snap)>(types.Count);
			int flippedOff = 0;
			int restored = 0;
			bool vfeOffOk = false;
			bool workRunsWhileOff = true;
			bool restoredDefaultsOk = false;
			try
			{
				foreach (Type t in types)
				{
					snapshots.Add((t, RM_SettingsReset.Snapshot(t)));
				}
				foreach (Type t in types)
				{
					flippedOff += RM_SettingsReset.SetAllBools(t, false);
				}
				Map map = Find.CurrentMap;
				vfeOffOk = !RM_SprinklerVFE.WaterRuleApplies(map);
				bool anyMajorOn = RM_MachinerySettings.fountainEnabled
					|| RM_MachinerySettings.liquidPickerEnabled
					|| RM_MachinerySettings.tankGaugeEnabled
					|| RM_SheetSettings.rainCollectionEnabled
					|| RM_SprinklerSettings.sprinklersEnabled
					|| RM_SprinklerSettings.vfeSprinklerAdapterEnabled
					|| RimMandrakeFlowWorksSettings.swaleEnabled;
				RM_SwitchConversionMath.AllOffLoadSafe(anyMajorOn, map != null, out workRunsWhileOff);
			}
			finally
			{
				foreach ((Type t, Dictionary<string, object> snap) in snapshots)
				{
					restored += RM_SettingsReset.ResetAll(t, snap);
				}
			}
			restoredDefaultsOk = RM_MachinerySettings.fountainEnabled
				&& RM_MachinerySettings.liquidPickerEnabled
				&& RM_SheetSettings.rainCollectionEnabled
				&& RM_SprinklerSettings.sprinklersEnabled
				&& RM_SprinklerSettings.vfeSprinklerAdapterEnabled
				&& RimMandrakeFlowWorksSettings.swaleEnabled;
			return $"SWITCHOFF types={types.Count} flippedOff={flippedOff} vfeOffOk={(vfeOffOk ? 1 : 0)} workOffOk={(!workRunsWhileOff ? 1 : 0)} restored={restored} restoredOk={(restoredDefaultsOk ? 1 : 0)}";
		}
	}
}
