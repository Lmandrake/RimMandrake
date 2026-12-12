using HarmonyLib;
using RimMandrake.FlowWorks.LiquidTypes;
using Verse;
using Verse.AI;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// LIQUID_LITRES_MIGRATE_DRUMS_ARE_DRUMS (owner by card 2026-10-16: "show meters of depth when hovering over liquid"):
	/// the bottom-left cell readout's terrain line gains the square's two figures, "Deep water (Walk speed 30%) — Hole 2 m ·
	/// Water 2.00 m (4,000 L)" (DEPTH_READOUT_BUILD_TWO_NUMBERS_NOT_ONE, owner R4).
	///
	/// Vanilla 1.6 MouseoverReadout.MouseoverReadoutOnGUI caches the terrain line per TerrainDef (cachedTerrain /
	/// cachedPolluted / cachedTerrainString) and rebuilds it only when the terrain under the mouse changes, so a per-square
	/// number cannot ride on the terrain label. This prefix owns that cache for liquid squares instead: it writes the vanilla
	/// line (same parts, same order) plus the depth suffix and sets the cache keys so vanilla prints it as-is; on a square
	/// with no liquid it clears cachedTerrain once, so vanilla rebuilds its own line. No transpiler, no layout change.
	/// </summary>
	[HarmonyPatch(typeof(MouseoverReadout), nameof(MouseoverReadout.MouseoverReadoutOnGUI))]
	[RimMandrake.Shared.PatchFeature("Liquid depth in the cell readout")]
	public static class RM_Patch_MouseoverDepth
	{
		private static readonly AccessTools.FieldRef<MouseoverReadout, TerrainDef> cachedTerrain =
			AccessTools.FieldRefAccess<MouseoverReadout, TerrainDef>("cachedTerrain");
		private static readonly AccessTools.FieldRef<MouseoverReadout, bool> cachedPolluted =
			AccessTools.FieldRefAccess<MouseoverReadout, bool>("cachedPolluted");
		private static readonly AccessTools.FieldRef<MouseoverReadout, string> cachedTerrainString =
			AccessTools.FieldRefAccess<MouseoverReadout, string>("cachedTerrainString");

		/// <summary>True while the cache holds a line this patch wrote (vanilla must rebuild it on a dry square).</summary>
		private static bool ours;

		[HarmonyPrefix]
		public static void Prefix(MouseoverReadout __instance)
		{
			if (UnityEngine.Event.current.type != UnityEngine.EventType.Repaint)
			{
				return;
			}
			Map map = Find.CurrentMap;
			if (map == null)
			{
				return;
			}
			IntVec3 c = UI.MouseCell();
			string line = LineAt(map, c, out TerrainDef terrain, out bool polluted);
			if (line == null)
			{
				if (ours)
				{
					cachedTerrain(__instance) = null;   // vanilla rebuilds its own line
					ours = false;
				}
				return;
			}
			cachedTerrainString(__instance) = line;
			cachedTerrain(__instance) = terrain;
			cachedPolluted(__instance) = polluted;
			ours = true;
		}

		/// <summary>The terrain line this patch writes for <paramref name="c"/>, exactly as the readout shows it, or null where
		/// vanilla keeps its own line (a dry undug square, fog, off the map). <paramref name="terrain"/> and
		/// <paramref name="polluted"/> are vanilla's cache keys for that line.</summary>
		public static string LineAt(Map map, IntVec3 c, out TerrainDef terrain, out bool polluted)
		{
			terrain = null;
			polluted = false;
			bool seen = c.InBounds(map) && !c.Fogged(map);
			// RIMMANDRAKE_LABEL_PIT_DEPTH_EXACT_ONE_WORD (owner 2026-11-12: "It's supposed to show the precise depth no matter
			// what"): a dug square is named "Pit, 2.5 m deep" / "Pit, 1.5 m water in 4.0 m" from the true depth grid, setting or
			// not; the per-depth TerrainDef label ("canal (1 m)", "pit (2 m or more)") never names it.
			RM_MapComponent_Excavation ex = seen ? map.GetComponent<RM_MapComponent_Excavation>() : null;
			string pit = ex?.PitLabelAt(c);
			string suffix = RimMandrakeFlowWorksSettings.mouseoverDepthEnabled && seen
				? DepthSuffix(map, c) : null;
			if (suffix == null && pit == null)
			{
				return null;
			}
			terrain = c.GetTerrain(map);
			polluted = c.IsPolluted(map);
			float fertility = c.GetFertility(map);
			string fert = fertility > 0.0001f ? " " + "FertShort".TranslateSimple() + " " + fertility.ToStringPercent() : "";
			string label = pit ?? (polluted ? "PollutedTerrain".Translate(terrain.label).CapitalizeFirst().ToString() : terrain.LabelCap.ToString());
			if (pit != null)
			{
				// his 12: a floor laid on the pit floor is named, dry or sunk under the liquid
				TerrainDef floor = ex.FloorOverPitAt(c, out bool sunk);
				label += RM_PitFloorGroundMath.FloorPhrase(floor?.LabelCap.ToString(), sunk, sunk ? (ex.FluidAt(c) ?? ex.ActiveFluid)?.label : null);
			}
			// RIMMANDRAKE_PROVE_UNDER_LIQUID_LAW_LIVE (owner look 2026-11-14, his 1: "Why is the pit walk speed 4.2%? It should be
			// full speed while walking on the floor of the pit."): a dug square reads the speed of walking along its floor (a dry
			// floor is walked free, RM_Patch_PitStepCost; water at its wading cost; dug water a pawn swims at the swim cost), never
			// the dry pit terrain's 300, which only route planning and a climb over the wall pay.
			int cost = terrain.pathCost;
			if (pit != null)
			{
				cost = ex.IsDugSwimCell(c) ? Swimming.RM_SwimSettings.swimPathCost
					: RM_PitTrapMath.FloorWalkCost(RimMandrakeFlowWorksSettings.pitWalkNormalEnabled, ex.WetAt(c), terrain.pathCost);
			}
			string walk = terrain.passability != Traversability.Impassable
				? string.Format(" ({0})", "WalkSpeed".Translate(GenPath.SpeedPercentString(cost)) + fert) : null;
			// his second 8: a sunk geyser's pool says so
			string tub = pit != null ? RM_GeyserPit.TubReadoutAt(map, c) : null;
			// RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND: a pit holding a liquid says whether it dampens the ground
			string soak = pit != null && ex.WaterDlAt(c) > 0 ? RM_GroundSoak.Line(ex.FluidAt(c) ?? ex.ActiveFluid) : null;
			return label + walk + (suffix != null ? " — " + suffix : "") + (tub != null ? " · " + tub : "") + (soak != null ? " · " + soak : "");
		}

		/// <summary>RIMMANDRAKE_ADD_PIT_LABEL_STATE_READER_MOUSEOVER_HAS_NONE: [proof] "x,z" -> "line=&lt;the readout's terrain line
		/// a player sees with the mouse on that square&gt;" (the same <see cref="LineAt"/> the readout prints), "line=vanilla" where
		/// vanilla keeps its own line, "fogged" under fog, else "REFUSED: ...". Read only.</summary>
		public static string ProofPitLabel(string arg)
		{
			Map map = Find.CurrentMap;
			string[] p = (arg ?? "").Split(',');
			if (map == null || p.Length < 2 || !int.TryParse(p[0].Trim(), out int x) || !int.TryParse(p[1].Trim(), out int z))
			{
				return "REFUSED: need a current map and \"x,z\"";
			}
			IntVec3 c = new IntVec3(x, 0, z);
			if (!c.InBounds(map))
			{
				return "REFUSED: cell off the map";
			}
			if (c.Fogged(map))
			{
				return "fogged";
			}
			string line = LineAt(map, c, out _, out _);
			return "line=" + (line ?? "vanilla");
		}

		/// <summary>DEPTH_READOUT_BUILD_TWO_NUMBERS_NOT_ONE (owner R4; wording V8, veto-able): "Hole 7 m (ledge 4 m) · Water 2.37 m
		/// (4,740 L)" for a dug square (dry ones too) or a limited pond square, from the solver's numbers
		/// (RM_MapComponent_Excavation.DepthReadoutAt); "Endless" over a sea or river (R13; wording 2026-10-20); else
		/// null. A natural liquid terrain the engine does not track as a source reads its full floor.</summary>
		public static string DepthSuffix(Map map, IntVec3 c)
		{
			RM_MapComponent_Excavation ex = map.GetComponent<RM_MapComponent_Excavation>();
			if (ex == null)
			{
				return null;
			}
			string line = ex.DepthReadoutAt(c);
			if (line != null)
			{
				return line;
			}
			// CANAL_OVERFLOW stage 1: spilled sheet water on an undug square
			line = Sheet.RM_MapComponent_Sheet.ReadoutAt(map, c);
			if (line != null)
			{
				return line;
			}
			TerrainDef t = c.GetTerrain(map);
			if (t == null || RM_LiquidBottleUtility.LiquidAt(t) == null)
			{
				return null;
			}
			int bed = RM_Volume.BedLevels(t.passability == Traversability.Impassable, t.pathCost);
			return RM_Volume.Readout(bed, 0, bed * (double)RM_Volume.UnitsPerLevel);
		}
	}
}
