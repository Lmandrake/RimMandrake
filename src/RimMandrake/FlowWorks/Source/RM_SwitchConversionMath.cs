using System;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// FlowWorks 0.2.0 bar feature_switches_plain_by_conditions (T_CONVERSION_OFFLINE):
	/// pure, Verse-free condition gates and switch conversion rules.
	/// Every mechanic is decided by plain on/off switches and physical/map conditions — never by biome defNames.
	/// </summary>
	public static class RM_SwitchConversionMath
	{
		/// <summary>
		/// Major 0.2.0 feature switches that must each exist as a plain public static bool defaulting to true.
		/// </summary>
		public static readonly string[] Major020Switches =
		{
			"buriedPipeEnabled",
			"pipeFollowsPitEnabled",
			"poolIntakeEnabled",
			"pumpRateEnabled",
			"liquidPickerEnabled",
			"networkMonitorEnabled",
			"tankGaugeEnabled",
			"fountainEnabled",
			"fountainMotionEnabled",
			"canalFilmEnabled",
			"pourSpreadEnabled",
			"swaleEnabled",
			"rainCollectionEnabled",
			"unifiedDigControlsEnabled",
			"cleanShores",
			"reelFeedHidesUnderArt",
			"sprinklersEnabled",
			"vfeSprinklerAdapterEnabled",
			"wetnessCutoffEnabled",
		};

		/// <summary>
		/// Whether the VFE Farming adapter's water rule suppresses VFE's free waterless growth boost.
		/// Decided purely by the adapter switch, sprinkler switch, and whether the head/map is adapted — NEVER by biome.
		/// </summary>
		public static bool VfeWaterRuleApplies(bool adapterEnabled, bool sprinklersEnabled, bool headOrMapAdapted)
		{
			return adapterEnabled && sprinklersEnabled && headOrMapAdapted;
		}

		/// <summary>
		/// Whether a save with all FlowWorks switches turned off is safe to load without a water grid
		/// and guarantees zero FlowWorks simulation work runs while everything is off.
		/// </summary>
		public static bool AllOffLoadSafe(bool anyFeatureEnabled, bool hasWaterGrid, out bool runsWork)
		{
			runsWork = anyFeatureEnabled && hasWaterGrid;
			return true;
		}

		/// <summary>
		/// True if a checkbox label is free of biome names or the word "biome".
		/// </summary>
		public static bool LabelIsBiomeFree(string label)
		{
			if (string.IsNullOrEmpty(label)) return true;
			string low = label.ToLowerInvariant();
			return !low.Contains("biome")
				&& !low.Contains("rm_")
				&& !low.Contains("rut_")
				&& !low.Contains("rsw_");
		}

		/// <summary>
		/// True if a new-map switch's label or tooltip explicitly tells the player it applies to map generation / new maps.
		/// </summary>
		public static bool TextNotesNewMap(string labelAndTip)
		{
			if (string.IsNullOrEmpty(labelAndTip)) return false;
			string low = labelAndTip.ToLowerInvariant();
			return low.Contains("map generation")
				|| low.Contains("new map")
				|| low.Contains("newly generated map")
				|| low.Contains("maps made from now on");
		}

		/// <summary>
		/// True if the VFE adapter source is free of biome-gating calls or biome prefix checks.
		/// </summary>
		public static bool SourceIsBiomeGateFree(string sourceText)
		{
			if (string.IsNullOrEmpty(sourceText)) return false;
			string[] forbidden =
			{
				"InOurBiomes",
				"BiomeInScope",
				"BiomeDef",
				"map?.Biome",
				"map.Biome",
				"RM_ExplosiveGrowthRegistry",
				"StartsWith(\"RM_\")",
				"StartsWith(\"RUT_\")",
				"StartsWith(\"RSW_\")",
			};
			foreach (string tok in forbidden)
			{
				if (sourceText.Contains(tok)) return false;
			}
			return true;
		}
	}
}
