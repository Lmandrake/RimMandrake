namespace RimMandrake.UtilityCreatures
{
	/// <summary>
	/// Inputs to the gizmo visibility rule (bar trained_command, inv_training_directs, R_NO_VANILLA_DIG, bar settings).
	/// Verse-free: compiled directly into both RimMandrakeUtilityCreatures.dll and the net8.0 SelfTest.
	/// </summary>
	public struct RM_GizmoInput
	{
		public RM_UtilitySpeciesRole Role;
		public bool IsPlayerFaction;
		public bool IsDead;
		public bool HasLearnedObedience;
		public bool HasLearnedSpeciesTrainable;
		public bool HasLearnedVanillaDig;
		public bool CommandsEnabled;
	}

	public struct RM_GizmoDecision
	{
		public bool ShowCommandGizmo;
		public RM_CommandKind CommandKind;
		public string Reason;
	}

	/// <summary>
	/// Decides whether a selected animal shows the utility command button.
	/// The button follows the species' new trainable ONLY: never species alone, never taming alone,
	/// never Obedience alone, never Odyssey's Dig trainable (R_NO_VANILLA_DIG), and never while
	/// UtilityCreaturesSettings.commandsEnabled is off.
	/// </summary>
	public static class RM_GizmoRuleKernel
	{
		public static RM_GizmoDecision Evaluate(RM_GizmoInput input)
		{
			if (!input.CommandsEnabled)
			{
				return new RM_GizmoDecision
				{
					ShowCommandGizmo = false,
					CommandKind = RM_CommandKind.None,
					Reason = "commands_disabled",
				};
			}
			if (input.IsDead)
			{
				return new RM_GizmoDecision
				{
					ShowCommandGizmo = false,
					CommandKind = RM_CommandKind.None,
					Reason = "dead",
				};
			}
			if (!input.IsPlayerFaction)
			{
				return new RM_GizmoDecision
				{
					ShowCommandGizmo = false,
					CommandKind = RM_CommandKind.None,
					Reason = "not_player_faction",
				};
			}
			if (input.Role == RM_UtilitySpeciesRole.None)
			{
				return new RM_GizmoDecision
				{
					ShowCommandGizmo = false,
					CommandKind = RM_CommandKind.None,
					Reason = "not_utility_species",
				};
			}
			// Training gates the command: Obedience alone or Odyssey's Dig never grants the button.
			if (!input.HasLearnedSpeciesTrainable)
			{
				return new RM_GizmoDecision
				{
					ShowCommandGizmo = false,
					CommandKind = RM_CommandKind.None,
					Reason = "trainable_not_learned",
				};
			}

			RM_CommandKind kind = input.Role == RM_UtilitySpeciesRole.Digger
				? RM_CommandKind.DigPit
				: RM_CommandKind.ClearTrees;

			return new RM_GizmoDecision
			{
				ShowCommandGizmo = true,
				CommandKind = kind,
				Reason = "ok",
			};
		}

		public static RM_CommandKind ExpectedCommandKind(RM_UtilitySpeciesRole role)
		{
			switch (role)
			{
				case RM_UtilitySpeciesRole.Digger: return RM_CommandKind.DigPit;
				case RM_UtilitySpeciesRole.Feller: return RM_CommandKind.ClearTrees;
				default: return RM_CommandKind.None;
			}
		}
	}
}
