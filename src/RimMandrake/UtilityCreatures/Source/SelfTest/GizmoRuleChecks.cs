using System;

namespace RimMandrake.UtilityCreatures.SelfTest
{
	/// <summary>
	/// T_GIZMO_RULE: full Cartesian sweep over species role, faction, dead/alive, Obedience, new species trainable,
	/// Odyssey's Dig trainable (R_NO_VANILLA_DIG), and Mod Settings commandsEnabled.
	/// </summary>
	internal static class GizmoRuleChecks
	{
		public static void Run()
		{
			int casesRead = 0;
			int violations = 0;

			Console.WriteLine("RANGE[gizmo]: full Cartesian sweep of role={None,Digger,Feller} x playerFaction={F,T} x dead={F,T} "
				+ "x obedience={F,T} x speciesTrainable={F,T} x vanillaDig={F,T} x commandsEnabled={F,T} (192 cases). "
				+ "Leaves out: RimWorld gizmo icon rendering and mouse click dispatch (covered by sc_command_yard).");

			RM_UtilitySpeciesRole[] roles = { RM_UtilitySpeciesRole.None, RM_UtilitySpeciesRole.Digger, RM_UtilitySpeciesRole.Feller };
			foreach (RM_UtilitySpeciesRole role in roles)
			{
				for (int mask = 0; mask < 64; mask++)
				{
					var input = new RM_GizmoInput
					{
						Role = role,
						IsPlayerFaction = (mask & 1) != 0,
						IsDead = (mask & 2) != 0,
						HasLearnedObedience = (mask & 4) != 0,
						HasLearnedSpeciesTrainable = (mask & 8) != 0,
						HasLearnedVanillaDig = (mask & 16) != 0,
						CommandsEnabled = (mask & 32) != 0,
					};
					RM_GizmoDecision d = RM_GizmoRuleKernel.Evaluate(input);
					casesRead++;

					bool expectedShow = input.CommandsEnabled
						&& !input.IsDead
						&& input.IsPlayerFaction
						&& role != RM_UtilitySpeciesRole.None
						&& input.HasLearnedSpeciesTrainable;

					RM_CommandKind expectedKind = expectedShow
						? (role == RM_UtilitySpeciesRole.Digger ? RM_CommandKind.DigPit : RM_CommandKind.ClearTrees)
						: RM_CommandKind.None;

					if (d.ShowCommandGizmo != expectedShow || d.CommandKind != expectedKind)
					{
						violations++;
						Program.Assert(false, "gizmo mismatch role=" + role + " mask=" + mask
							+ " expected=" + expectedShow + "/" + expectedKind
							+ " got=" + d.ShowCommandGizmo + "/" + d.CommandKind);
					}
				}
			}

			// Challenge case: Megavole (Role=None) with Obedience + Odyssey Dig learned MUST NEVER show our gizmo.
			RM_GizmoDecision megavole = RM_GizmoRuleKernel.Evaluate(new RM_GizmoInput
			{
				Role = RM_UtilitySpeciesRole.None,
				IsPlayerFaction = true,
				IsDead = false,
				HasLearnedObedience = true,
				HasLearnedSpeciesTrainable = true,
				HasLearnedVanillaDig = true,
				CommandsEnabled = true,
			});
			casesRead++;
			Program.Assert(!megavole.ShowCommandGizmo, "non-utility species (megavole) must never show command gizmo");

			// Challenge case: Digger with Obedience + Odyssey Dig, WITHOUT species trainable, MUST NOT show gizmo.
			RM_GizmoDecision diggerWithVanillaDig = RM_GizmoRuleKernel.Evaluate(new RM_GizmoInput
			{
				Role = RM_UtilitySpeciesRole.Digger,
				IsPlayerFaction = true,
				IsDead = false,
				HasLearnedObedience = true,
				HasLearnedSpeciesTrainable = false,
				HasLearnedVanillaDig = true,
				CommandsEnabled = true,
			});
			casesRead++;
			Program.Assert(!diggerWithVanillaDig.ShowCommandGizmo, "digger with vanilla Dig but without RM_Train_DigPit must not show gizmo");

			Console.WriteLine("METRICS[gizmo]: cases_read=" + casesRead + " worst_violations=" + violations + " limit=0");
		}
	}
}
