// FlowWorks 0.2.0 feature_switches_plain_by_conditions (T_CONVERSION_OFFLINE):
// Proves every major 0.2.0 feature has a plain on/off switch defaulting to true, no biome appears in a
// settings checkbox label or the VFE Farming adapter gate (reads the head and water rule, never the biome),
// new-map switches state that they apply to map generation, and all-off loads an old save cleanly without
// running FlowWorks work before defaults restore shipped behaviour.
// Planted fault: putting a biome check back in CompRM_SmartSprinkler.cs fails Conversion_no_biome_in_labels_or_vfe_gate.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;

namespace RimMandrake.FlowWorks.SelfTest
{
	internal static class ConversionChecks
	{
		private static void Assert(bool cond, string msg)
		{
			if (!cond) throw new Exception(msg);
		}

		private static string ModRoot =>
			Path.GetDirectoryName(Path.GetDirectoryName(ContainerMatFixture.Root()));

		private static string SourceRoot => Path.Combine(ModRoot, "Source");

		private static class FakeSwitchGroup
		{
			public static bool featureA = true;
			public static bool featureB = true;
			public static float knob = 2.5f;
			public const bool Constant = true;
		}

		public static void Run(Action<string, Action> Case)
		{
			Case("Conversion_major_features_plain_switches_and_defaults", () =>
			{
				// 1. VFE water rule depends ONLY on adapter switch, sprinkler switch, and adapted head/map (never biome).
				Assert(RM_SwitchConversionMath.VfeWaterRuleApplies(true, true, true), "water rule applies when adapter + sprinklers + adapted head are active");
				Assert(!RM_SwitchConversionMath.VfeWaterRuleApplies(false, true, true), "turning off adapter restores VFE shipped behaviour");
				Assert(!RM_SwitchConversionMath.VfeWaterRuleApplies(true, false, true), "turning off sprinklers disables water rule");
				Assert(!RM_SwitchConversionMath.VfeWaterRuleApplies(true, true, false), "unadapted head/null map does not skip VFE boost");

				// 2. All-off old save safety: no water grid + all switches off -> load safe and zero FlowWorks work runs.
				Assert(RM_SwitchConversionMath.AllOffLoadSafe(false, false, out bool runsOff), "all switches off loads an old save without a water grid");
				Assert(!runsOff, "no FlowWorks work runs when all switches are off");
				Assert(RM_SwitchConversionMath.AllOffLoadSafe(true, true, out bool runsOn) && runsOn, "defaults back on resume FlowWorks work when map grid exists");

				// 3. RM_SettingsReset.SetAllBools flips every mutable bool off and ResetAll restores shipped defaults.
				var snap = RM_SettingsReset.Snapshot(typeof(FakeSwitchGroup));
				int flipped = RM_SettingsReset.SetAllBools(typeof(FakeSwitchGroup), false);
				Assert(flipped == 2 && !FakeSwitchGroup.featureA && !FakeSwitchGroup.featureB && FakeSwitchGroup.knob == 2.5f,
					"SetAllBools turns off mutable bools without touching floats or consts");
				int restored = RM_SettingsReset.ResetAll(typeof(FakeSwitchGroup), snap);
				Assert(restored == 3 && FakeSwitchGroup.featureA && FakeSwitchGroup.featureB, "ResetAll restores shipped defaults");

				// 4. Every major 0.2.0 switch exists as a public static bool defaulting to true in FlowWorks Source/.
				string allSource = string.Join("\n",
					Directory.GetFiles(SourceRoot, "*.cs", SearchOption.AllDirectories)
						.Where(p => !p.Replace('\\', '/').Contains("/SelfTest/"))
						.Select(File.ReadAllText));
				foreach (string sw in RM_SwitchConversionMath.Major020Switches)
				{
					bool found = Regex.IsMatch(allSource, @"public\s+static\s+bool\s+" + Regex.Escape(sw) + @"\s*=\s*true\s*;");
					Assert(found, "major 0.2.0 switch must be a plain public static bool defaulting to true: " + sw);
				}
			});

			Case("Conversion_no_biome_in_labels_or_vfe_gate", () =>
			{
				// 1. VFE Farming adapter must read the head and its water rule, NEVER the map biome.
				string vfeSrc = File.ReadAllText(Path.Combine(SourceRoot, "Sprinklers", "CompRM_SmartSprinkler.cs"));
				Assert(RM_SwitchConversionMath.SourceIsBiomeGateFree(vfeSrc),
					"CompRM_SmartSprinkler.cs must not gate on map biome (no InOurBiomes, BiomeInScope, BiomeDef, or RM_/RUT_/RSW_ prefixes)");
				Assert(vfeSrc.Contains("RM_SwitchConversionMath.VfeWaterRuleApplies("),
					"CompRM_SmartSprinkler.cs must call RM_SwitchConversionMath.VfeWaterRuleApplies");

				// 2. Sprinkler settings tooltip must not confine VFE adapter to "our biomes" / "own biomes".
				string spSet = File.ReadAllText(Path.Combine(SourceRoot, "Sprinklers", "RM_SprinklerSettings.cs"));
				Assert(!spSet.ToLowerInvariant().Contains("our biomes") && !spSet.ToLowerInvariant().Contains("own biomes"),
					"RM_SprinklerSettings.cs must not describe the VFE adapter as biome-scoped");

				// 3. No CheckboxLabeled label in any FlowWorks production .cs file may name a biome.
				var cbRe = new Regex(@"CheckboxLabeled\s*\(\s*""([^""]+)""", RegexOptions.Compiled);
				foreach (string path in Directory.GetFiles(SourceRoot, "*.cs", SearchOption.AllDirectories))
				{
					if (path.Replace('\\', '/').Contains("/SelfTest/")) continue;
					string text = File.ReadAllText(path);
					foreach (Match m in cbRe.Matches(text))
					{
						string lbl = m.Groups[1].Value;
						Assert(RM_SwitchConversionMath.LabelIsBiomeFree(lbl),
							Path.GetFileName(path) + " CheckboxLabeled label must not name a biome: \"" + lbl + "\"");
					}
				}

				// 4. Bottomless-lake switch label names rainfall and lake size (not wet biomes).
				string modSrc = File.ReadAllText(Path.Combine(SourceRoot, "RimMandrakeFlowWorksMod.cs"));
				Match wetMatch = Regex.Match(modSrc, @"CheckboxLabeled\s*\(\s*""([^""]+)""\s*,\s*ref\s+wetnessCutoffEnabled");
				Assert(wetMatch.Success, "wetnessCutoffEnabled CheckboxLabeled found");
				string wetLbl = wetMatch.Groups[1].Value.ToLowerInvariant();
				Assert(wetLbl.Contains("rain") && wetLbl.Contains("lake") && !wetLbl.Contains("biome"),
					"wetnessCutoffEnabled label must name rainfall and lakes, never biomes: \"" + wetMatch.Groups[1].Value + "\"");

				// 5. New-map switches explicitly say map generation / new maps.
				string machSrc = File.ReadAllText(Path.Combine(SourceRoot, "Machinery", "RM_MachinerySettings.cs"));
				Match deepM = Regex.Match(modSrc, @"CheckboxLabeled\s*\(\s*""([^""]+)""\s*,\s*ref\s+deepBedsEnabled");
				Assert(deepM.Success && RM_SwitchConversionMath.TextNotesNewMap(deepM.Groups[1].Value),
					"deepBedsEnabled checkbox must note map generation");
				Match ruinsM = Regex.Match(machSrc, @"CheckboxLabeled\s*\(\s*""([^""]+)""\s*,\s*ref\s+liquidWorksRuinsEnabled");
				Assert(ruinsM.Success && RM_SwitchConversionMath.TextNotesNewMap(ruinsM.Groups[1].Value),
					"liquidWorksRuinsEnabled checkbox must note map generation");
				Match shoreM = Regex.Match(modSrc, @"CheckboxLabeled\s*\(\s*""([^""]+)""\s*,\s*ref\s+typedLiquidShoresEnabled", RegexOptions.Singleline);
				Assert(shoreM.Success && RM_SwitchConversionMath.TextNotesNewMap(shoreM.Groups[1].Value),
					"typedLiquidShoresEnabled checkbox must note newly generated maps");

				// 6. All-off proof hook exists and restores defaults cleanly.
				string proofPath = Path.Combine(SourceRoot, "RM_ConversionProof.cs");
				Assert(File.Exists(proofPath), "RM_ConversionProof.cs must exist for sc_every_switch_off");
				string proofSrc = File.ReadAllText(proofPath);
				Assert(proofSrc.Contains("ProofSwitchList(") && proofSrc.Contains("ProofSwitchWork(") && !proofSrc.Contains("SetAllBools("),
					"RM_ConversionProof.cs must expose ProofSwitchList and ProofSwitchWork (readings of the map); the scene flips the switches");
			});
		}
	}
}
