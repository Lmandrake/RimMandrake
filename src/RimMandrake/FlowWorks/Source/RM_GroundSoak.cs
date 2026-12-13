namespace RimMandrake.FlowWorks
{
	/// <summary>RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND (owner, FlowWorks 0.2.0 walk 2026-12-12, station 25: "Ooh! I
	/// see damp ground around station 25 pit. Nice! We should indicate which of the fluids dampens ground. The slimes should also
	/// do so, but oil, chemfuel, astrofuel should not. Only water-based things."): the ONE decider of whether a liquid dampens the
	/// ground. The pit's damp band (SectionLayer_RMExcavationWalls, clear and opaque liquids alike), the damp ground the film lays
	/// round a pit (RM_MapComponent_Sheet.FilmPass: which dug squares feed it), the spilled sheet's damp look
	/// (SectionLayer_RMSheetWater) and the line in the pit readout, the wet-square readout and a tank's inspect text all ask it;
	/// nothing else reads <see cref="FluidDef.dampensGround"/> (selftest_flowworks_water_based_damp.py). Mod Setting
	/// waterBasedDampOnlyEnabled: off, every liquid dampens the ground alike and the line is not shown.</summary>
	public static class RM_GroundSoak
	{
		public const string DampensLine = "Dampens the ground";
		public const string DryLine = "Does not soak into the ground";

		/// <summary>Does ground beside or under <paramref name="f"/> show damp? False for no liquid. An unstated def (a config
		/// error already logged with its name) leaves the ground dry.</summary>
		public static bool Dampens(FluidDef f) =>
			Decide(RimMandrakeFlowWorksSettings.waterBasedDampOnlyEnabled, f != null, f?.dampensGround);

		/// <summary>The rule, Verse-free: no liquid never dampens; with the rule on only a stated water-based liquid does; with
		/// it off every liquid does.</summary>
		public static bool Decide(bool ruleOn, bool hasLiquid, bool? waterBased) => hasLiquid && (!ruleOn || waterBased == true);

		/// <summary>The inspect line for <paramref name="f"/>: "Dampens the ground" or "Does not soak into the ground"; null for
		/// no liquid or with the setting off.</summary>
		public static string Line(FluidDef f) =>
			f == null || !RimMandrakeFlowWorksSettings.waterBasedDampOnlyEnabled ? null : (Dampens(f) ? DampensLine : DryLine);

		/// <summary>The rule the maps were last drawn with.</summary>
		private static bool drawnRule = true;

		/// <summary>Called every frame (RM_MapComponent_Excavation.MapComponentUpdate): once the switch differs from the rule the
		/// maps were drawn with, whatever changed it (the Mod Settings window, a settings write from the bridge, a test overlay),
		/// every map is redrawn once, so the pit bands and the spilled sheets follow the switch at once.</summary>
		internal static void RedrawOnRuleChange()
		{
			bool rule = RimMandrakeFlowWorksSettings.waterBasedDampOnlyEnabled;
			if (rule == drawnRule)
			{
				return;
			}
			drawnRule = rule;
			SectionLayer_RMExcavationWalls.RedrawAll();
		}
	}
}
