using System;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using RimMandrake.Shared;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.UtilityCreatures
{
	/// <summary>
	/// Mod Settings for UtilityCreatures (bar settings, inv_mod_settings):
	/// - commandsEnabled (default true)
	/// - diggerNatureEnabled (default true)
	/// - fellerNatureEnabled (default true)
	/// - diggerNatureFrequency (default 1.0)
	/// - fellerNatureFrequency (default 1.0)
	/// - commandWorkSpeedMultiplier (default 1.0)
	/// Defaults equal the shipped behaviour; all-off loads and plays with zero errors.
	/// </summary>
	public class UtilityCreaturesSettings : ModSettings
	{
		public static bool commandsEnabled = true;
		public static bool diggerNatureEnabled = true;
		public static bool fellerNatureEnabled = true;
		public static float diggerNatureFrequency = RM_UtilitySettingsSnapshot.DefaultDiggerNatureFrequency;
		public static float fellerNatureFrequency = RM_UtilitySettingsSnapshot.DefaultFellerNatureFrequency;
		public static float commandWorkSpeedMultiplier = RM_UtilitySettingsSnapshot.DefaultCommandWorkSpeedMultiplier;

		public static RM_UtilitySettingsSnapshot Snapshot()
		{
			return new RM_UtilitySettingsSnapshot
			{
				CommandsEnabled = commandsEnabled,
				DiggerNatureEnabled = diggerNatureEnabled,
				FellerNatureEnabled = fellerNatureEnabled,
				DiggerNatureFrequency = RM_UtilitySettingsSnapshot.ClampFrequency(diggerNatureFrequency),
				FellerNatureFrequency = RM_UtilitySettingsSnapshot.ClampFrequency(fellerNatureFrequency),
				CommandWorkSpeedMultiplier = RM_UtilitySettingsSnapshot.ClampWorkSpeed(commandWorkSpeedMultiplier),
			};
		}

		public static void ResetToDefaults()
		{
			commandsEnabled = true;
			diggerNatureEnabled = true;
			fellerNatureEnabled = true;
			diggerNatureFrequency = RM_UtilitySettingsSnapshot.DefaultDiggerNatureFrequency;
			fellerNatureFrequency = RM_UtilitySettingsSnapshot.DefaultFellerNatureFrequency;
			commandWorkSpeedMultiplier = RM_UtilitySettingsSnapshot.DefaultCommandWorkSpeedMultiplier;
		}

		public override void ExposeData()
		{
			base.ExposeData();
			Scribe_Values.Look(ref commandsEnabled, "commandsEnabled", true, true);
			Scribe_Values.Look(ref diggerNatureEnabled, "diggerNatureEnabled", true, true);
			Scribe_Values.Look(ref fellerNatureEnabled, "fellerNatureEnabled", true, true);
			Scribe_Values.Look(ref diggerNatureFrequency, "diggerNatureFrequency", RM_UtilitySettingsSnapshot.DefaultDiggerNatureFrequency, true);
			Scribe_Values.Look(ref fellerNatureFrequency, "fellerNatureFrequency", RM_UtilitySettingsSnapshot.DefaultFellerNatureFrequency, true);
			Scribe_Values.Look(ref commandWorkSpeedMultiplier, "commandWorkSpeedMultiplier", RM_UtilitySettingsSnapshot.DefaultCommandWorkSpeedMultiplier, true);
			diggerNatureFrequency = RM_UtilitySettingsSnapshot.ClampFrequency(diggerNatureFrequency);
			fellerNatureFrequency = RM_UtilitySettingsSnapshot.ClampFrequency(fellerNatureFrequency);
			commandWorkSpeedMultiplier = RM_UtilitySettingsSnapshot.ClampWorkSpeed(commandWorkSpeedMultiplier);
		}
	}

	public class UtilityCreaturesMod : Mod
	{
		private static readonly List<SettingSection> Sections = new List<SettingSection>
		{
			new SettingSection("Commands")
				.Add("commandsEnabled", "Enable player drag commands for trained utility creatures", true, SettingScope.Now)
				.Add("commandWorkSpeedMultiplier", "Command work speed multiplier", RM_UtilitySettingsSnapshot.DefaultCommandWorkSpeedMultiplier, SettingScope.Now),
			new SettingSection("Digger nature")
				.Add("diggerNatureEnabled", "Enable digger unordered nature (pits outside home, rock mining, pit refill)", true, SettingScope.Now)
				.Add("diggerNatureFrequency", "Digger nature frequency multiplier", RM_UtilitySettingsSnapshot.DefaultDiggerNatureFrequency, SettingScope.Now),
			new SettingSection("Feller nature")
				.Add("fellerNatureEnabled", "Enable feller unordered nature (tree felling and sapling replanting)", true, SettingScope.Now)
				.Add("fellerNatureFrequency", "Feller nature frequency multiplier", RM_UtilitySettingsSnapshot.DefaultFellerNatureFrequency, SettingScope.Now),
		};

		private static readonly Dictionary<string, Vector2> Ranges = new Dictionary<string, Vector2>
		{
			{ "commandWorkSpeedMultiplier", new Vector2(RM_UtilitySettingsSnapshot.MinWorkSpeed, RM_UtilitySettingsSnapshot.MaxWorkSpeed) },
			{ "diggerNatureFrequency", new Vector2(RM_UtilitySettingsSnapshot.MinFrequency, RM_UtilitySettingsSnapshot.MaxFrequency) },
			{ "fellerNatureFrequency", new Vector2(RM_UtilitySettingsSnapshot.MinFrequency, RM_UtilitySettingsSnapshot.MaxFrequency) },
		};

		private string searchQuery = "";
		private readonly HashSet<string> collapsed = new HashSet<string>();

		public UtilityCreaturesMod(ModContentPack content) : base(content)
		{
			GetSettings<UtilityCreaturesSettings>();
		}

		public override string SettingsCategory() => "Utility Creatures";

		public override void DoSettingsWindowContents(Rect inRect)
		{
			var list = new Listing_Standard();
			list.Begin(inRect);
			searchQuery = SettingsKitDrawer.SearchBox(list, searchQuery);
			list.GapLine();
			SettingsKitDrawer.Draw(list, Sections, searchQuery, collapsed, GetValue, SetValue, Ranges);
			list.End();
		}

		private static object GetValue(string key)
		{
			switch (key)
			{
				case "commandsEnabled": return UtilityCreaturesSettings.commandsEnabled;
				case "diggerNatureEnabled": return UtilityCreaturesSettings.diggerNatureEnabled;
				case "fellerNatureEnabled": return UtilityCreaturesSettings.fellerNatureEnabled;
				case "diggerNatureFrequency": return UtilityCreaturesSettings.diggerNatureFrequency;
				case "fellerNatureFrequency": return UtilityCreaturesSettings.fellerNatureFrequency;
				case "commandWorkSpeedMultiplier": return UtilityCreaturesSettings.commandWorkSpeedMultiplier;
				default: return null;
			}
		}

		private static void SetValue(string key, object val)
		{
			switch (key)
			{
				case "commandsEnabled":
					UtilityCreaturesSettings.commandsEnabled = val is bool b1 && b1;
					break;
				case "diggerNatureEnabled":
					UtilityCreaturesSettings.diggerNatureEnabled = val is bool b2 && b2;
					break;
				case "fellerNatureEnabled":
					UtilityCreaturesSettings.fellerNatureEnabled = val is bool b3 && b3;
					break;
				case "diggerNatureFrequency":
					if (val is float f1) UtilityCreaturesSettings.diggerNatureFrequency = RM_UtilitySettingsSnapshot.ClampFrequency(f1);
					break;
				case "fellerNatureFrequency":
					if (val is float f2) UtilityCreaturesSettings.fellerNatureFrequency = RM_UtilitySettingsSnapshot.ClampFrequency(f2);
					break;
				case "commandWorkSpeedMultiplier":
					if (val is float f3) UtilityCreaturesSettings.commandWorkSpeedMultiplier = RM_UtilitySettingsSnapshot.ClampWorkSpeed(f3);
					break;
			}
		}
	}

	[StaticConstructorOnStartup]
	public static class UtilityCreaturesHarmony
	{
		static UtilityCreaturesHarmony()
		{
			var harmony = new Harmony("mandrake.rm.utilitycreatures");
			PatchApplier.Apply(harmony, typeof(UtilityCreaturesHarmony).Assembly, "RimMandrake.UtilityCreatures");
		}
	}

	/// <summary>
	/// R_COMMAND_LEAVES_PEN: a command lifts fence blocking for the duration of the command only.
	/// The moment the command ends, ShouldAvoidFences returns vanilla true again so vanilla handlers
	/// bring the animal back to its pen.
	/// </summary>
	[HarmonyPatch(typeof(Pawn), nameof(Pawn.ShouldAvoidFences), MethodType.Getter)]
	[PatchFeature("Command lifts pen fence bound", typeof(UtilityCreaturesSettings), nameof(UtilityCreaturesSettings.commandsEnabled))]
	public static class RM_Patch_CommandLeavesPen
	{
		[HarmonyPostfix]
		public static void Postfix(Pawn __instance, ref bool __result)
		{
			if (!__result || !UtilityCreaturesSettings.commandsEnabled || __instance == null)
			{
				return;
			}
			CompUtilityCreature comp = __instance.TryGetComp<CompUtilityCreature>();
			if (comp != null && comp.HasActiveCommand)
			{
				__result = false;
			}
		}
	}

	/// <summary>
	/// R_COMMAND_LEAVES_PEN, the gate: RimWorld 1.7's Building_Door.PawnCanOpen and the path grid read Pawn.FenceBlocked,
	/// not ShouldAvoidFences, so a commanded roamer stood at its shut pen gate (in-game visit 1). FenceBlocked is false
	/// while the command is active and vanilla's again the moment it ends.
	/// </summary>
	[HarmonyPatch(typeof(Pawn), nameof(Pawn.FenceBlocked), MethodType.Getter)]
	[PatchFeature("Command opens the pen gate", typeof(UtilityCreaturesSettings), nameof(UtilityCreaturesSettings.commandsEnabled))]
	public static class RM_Patch_CommandOpensPenGate
	{
		[HarmonyPostfix]
		public static void Postfix(Pawn __instance, ref bool __result)
		{
			if (!__result || !UtilityCreaturesSettings.commandsEnabled || __instance == null)
			{
				return;
			}
			CompUtilityCreature comp = __instance.TryGetComp<CompUtilityCreature>();
			if (comp != null && comp.HasActiveCommand)
			{
				__result = false;
			}
		}
	}

	/// <summary>
	/// R_COMMAND_LEAVES_PEN, the handlers' route: AnimalPenUtility.NeedsToBeManagedByRope is small enough to be inlined into
	/// its callers, where its postfix never runs (in-game visit 1, sc_whole_season: a handler roped the digger between two
	/// dig steps of an active command, and the command was given up). Every handler route (the rope work giver,
	/// opportunistic roping) asks GetPenAnimalShouldBeTakenTo for the pen; while the animal's command is active the answer
	/// is no pen.
	/// </summary>
	[HarmonyPatch(typeof(AnimalPenUtility), nameof(AnimalPenUtility.GetPenAnimalShouldBeTakenTo))]
	[PatchFeature("Handlers wait for the command (pen choice)", typeof(UtilityCreaturesSettings), nameof(UtilityCreaturesSettings.commandsEnabled))]
	public static class RM_Patch_NoPenDuringCommand
	{
		[HarmonyPostfix]
		public static void Postfix(Pawn animal, ref CompAnimalPenMarker __result)
		{
			if (__result == null || !UtilityCreaturesSettings.commandsEnabled || animal == null)
			{
				return;
			}
			CompUtilityCreature comp = animal.TryGetComp<CompUtilityCreature>();
			if (comp != null && comp.HasActiveCommand)
			{
				__result = null;
			}
		}
	}

	/// <summary>
	/// R_COMMAND_LEAVES_PEN, the handlers: vanilla's handlers rope every roamer that AnimalPenUtility.NeedsToBeManagedByRope
	/// names, and the rope job dropped a command in progress (in-game visit 1: the digger roped into the pen, its pit
	/// undug). While its command is active the animal is not rope-managed; when the command ends, the handlers take it
	/// back to its pen.
	/// </summary>
	[HarmonyPatch(typeof(AnimalPenUtility), nameof(AnimalPenUtility.NeedsToBeManagedByRope))]
	[PatchFeature("Handlers wait for the command", typeof(UtilityCreaturesSettings), nameof(UtilityCreaturesSettings.commandsEnabled))]
	public static class RM_Patch_HandlersWaitForCommand
	{
		[HarmonyPostfix]
		public static void Postfix(Pawn pawn, ref bool __result)
		{
			if (!__result || !UtilityCreaturesSettings.commandsEnabled || pawn == null)
			{
				return;
			}
			CompUtilityCreature comp = pawn.TryGetComp<CompUtilityCreature>();
			if (comp != null && comp.HasActiveCommand)
			{
				__result = false;
			}
		}
	}

	/// <summary>
	/// Bar given_up / inv_interrupted_dropped: when any other job takes an animal mid-command
	/// (hunger, sleep, fleeing danger, downed, mental state, etc.), the command is dropped and
	/// the animal shows why via floating text and its inspect line. Reloading a save does not
	/// call StartJob, so reloads never interrupt an active command (d_reload_not_interruption).
	/// A Wait that vanilla resumes is a pause, not another job: PawnUtility.ForceWait (a handler's training or tending)
	/// starts Wait with resumeCurJobAfterwards, the command job is suspended into the job queue, and it starts again
	/// from the queue when the wait ends (in-game visit 2 sitting: a training interaction dropped a dig as OtherJob).
	/// </summary>
	[HarmonyPatch(typeof(Pawn_JobTracker), nameof(Pawn_JobTracker.StartJob))]
	[PatchFeature("Interrupted command drops with sign", typeof(UtilityCreaturesSettings), nameof(UtilityCreaturesSettings.commandsEnabled))]
	public static class RM_Patch_InterruptDropsCommand
	{
		private static readonly AccessTools.FieldRef<Pawn_JobTracker, Pawn> PawnRef =
			AccessTools.FieldRefAccess<Pawn_JobTracker, Pawn>("pawn");

		[HarmonyPrefix]
		public static void Prefix(Pawn_JobTracker __instance, Job newJob, bool resumeCurJobAfterwards, bool fromQueue)
		{
			if (__instance == null || newJob?.def == null)
			{
				return;
			}
			Pawn pawn = PawnRef(__instance);
			if (pawn == null || !pawn.Spawned)
			{
				return;
			}
			CompUtilityCreature comp = pawn.TryGetComp<CompUtilityCreature>();
			if (comp == null || !comp.HasActiveCommand)
			{
				return;
			}
			bool isOurCommandJob = comp.IsOwnCommandJob(newJob);
			if (isOurCommandJob)
			{
				return;
			}
			RM_GiveUpReason reason = RM_CommandRecord.ClassifyInterruption(
				newJob.def.defName,
				pawn.Downed,
				pawn.InMentalState,
				false,
				resumeCurJobAfterwards || fromQueue);
			comp.NotifyInterrupted(reason);
		}
	}

	/// <summary>
	/// R_SIGN_BOTH_WAYS: appends the animal's name to the inspect string of any changed thing
	/// (stump, sapling, rock chunk, wood) sitting on a cell marked by a utility creature's nature.
	/// </summary>
	[HarmonyPatch(typeof(ThingWithComps), nameof(ThingWithComps.GetInspectString))]
	[PatchFeature("Nature sign on changed things")]
	public static class RM_Patch_ThingSignInspect
	{
		[HarmonyPostfix]
		public static void Postfix(ThingWithComps __instance, ref string __result)
		{
			if (__instance == null || !__instance.Spawned || __instance.Map == null || __instance is Pawn)
			{
				return;
			}
			RM_MapComponent_UtilitySigns signs = __instance.Map.GetComponent<RM_MapComponent_UtilitySigns>();
			if (signs == null)
			{
				return;
			}
			string line = signs.InspectLineAt(__instance.Position);
			if (string.IsNullOrEmpty(line))
			{
				return;
			}
			if (string.IsNullOrEmpty(__result))
			{
				__result = line;
			}
			else if (!__result.Contains(line))
			{
				__result = __result + "\n" + line;
			}
		}
	}

	/// <summary>
	/// R_SIGN_BOTH_WAYS: shows the cell's nature trace in the bottom-left cell mouseover readout
	/// (for pits, filled cells, and mined floor cells that hold no ThingWithComps).
	/// Appends the sign at the draw site, after vanilla and FlowWorks have prepared the terrain line.
	/// </summary>
	[HarmonyPatch(typeof(MouseoverReadout), nameof(MouseoverReadout.MouseoverReadoutOnGUI))]
	[PatchFeature("Nature sign in cell readout")]
	public static class RM_Patch_MouseoverCellSign
	{
		private static readonly FieldInfo CachedTerrainString =
			AccessTools.Field(typeof(MouseoverReadout), "cachedTerrainString");
		private static readonly MethodInfo AppendCellSignMethod =
			AccessTools.Method(typeof(RM_Patch_MouseoverCellSign), nameof(AppendCellSign));

		[HarmonyTranspiler]
		public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
		{
			foreach (CodeInstruction instruction in instructions)
			{
				yield return instruction;
				if (instruction.LoadsField(CachedTerrainString))
				{
					yield return new CodeInstruction(OpCodes.Call, AppendCellSignMethod);
				}
			}
		}

		private static string AppendCellSign(string line)
		{
			Map map = Find.CurrentMap;
			string sign = map?.GetComponent<RM_MapComponent_UtilitySigns>()?.InspectLineAt(UI.MouseCell());
			return string.IsNullOrEmpty(sign) ? line : line + " · " + sign;
		}
	}
}
