using System.Collections.Generic;
using HarmonyLib;
using RimMandrake.FlowWorks.LiquidTypes;
using RimMandrake.FlowWorks.ManyWaters;
using RimWorld;
using Unity.Collections;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.FlowWorks.Swimming
{
	// ════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
	// DEEP_WATER_BUILD_SWIM_OR_SINK (plan P12 of FLOWWORKS_DEPTH_REBUILD_ONE_BIG_DIG). Owner R12, 2026-10-17 by card:
	// "pawns may swim in water 2 m or deeper", in lakes, canals and pits alike; non-water fluids keep the no-swim refusal; deep
	// water stops being a barrier for pits and trenches.
	//
	// PASSABLE DEEP BAND, by the PATH GRID, not the def (item step 1, "pick one and record why"): vanilla WaterDeep keeps its
	// identity AND its <passability>Impassable</passability>. Every def-level reader of "deep water" (roads
	// RoadDefGenStep_DryWithFallback, GenStep_RemoveTinyIslands, stockpile and fishing zone designators, the deep scanner, the
	// terraformer, the gravship area, BaseGen floors, RM_Volume.BedLevels) keeps vanilla's answer. Only PathGrid.CalculatedCostAt
	// (the one source of Walkable, Standable and the region types) answers a swim cost instead of 10000 on a swim square, so
	// regions, reachability and the pathfinder see open water. Items never land on a swim square (GenSpawn.CanSpawnAt) and drop
	// pods never aim at one (DropCellFinder.IsGoodDropSpot).
	//
	// WHO and HOW FAST: RM_SwimMath (Verse-free, SelfTest). Drowning stays ONE rule (P7 V2, RM_Drowning.PerCheck): this file
	// plugs the swim rule into RM_Drowning.keepsHeadUp and runs PerCheck on natural deep water too.
	// ════════════════════════════════════════════════════════════════════════════════════════════════════════════════════

	/// <summary>Mod Settings for swimming (superb-settings rule: on/off per feature, a number where the number is the
	/// experience; defaults = the shipped behaviour). Scribed into the FlowWorks settings file.</summary>
	public static class RM_SwimSettings
	{
		/// <summary>Master (R12): deep water is swimmable. Off: vanilla, deep water blocks walking; pits keep the old rule (a
		/// creature with a swimming graphic keeps its head up).</summary>
		public static bool deepSwimEnabled = true;
		/// <summary>Also the ocean and deep moving water (R12 names lakes, canals and pits; the open sea is the map edge). Off.</summary>
		public static bool swimOpenWaterEnabled = false;
		public static bool humanlikesSwim = true;
		public static bool mechanoidsSink = true;
		public static int swimPathCost = RM_SwimMath.DefaultSwimPathCost;
		public static float swimEnduranceHours = RM_SwimMath.DefaultEnduranceHours;
		public static float swimRecoveryHours = RM_SwimMath.DefaultRecoveryHours;
		public static float swimWeightEndurancePenalty = RM_SwimMath.DefaultWeightEndurancePenalty;
		public static float swimWeightSlowdown = RM_SwimMath.DefaultWeightSlowdown;
		public static bool animalsAvoidDeepWater = true;
		public static int animalAvoidCost = RM_SwimMath.DefaultAnimalAvoidCost;
		public static float swimWarnAt = RM_SwimMath.DefaultWarnAt;
		public static bool tiredSwimmersHeadForShore = true;
		public static bool deepSwimJoyEnabled = true;
		/// <summary>Drowning (and tiring) in WADEABLE natural water: shallow and chest-deep squares no pit dug (vanilla-passable
		/// water). On (shipped): the one drowning rule runs there too, so a downed person (head under at 0.2 H lying) drowns in
		/// 0.5 m shallows and a small animal tires and drowns in them. Off: those squares are footing. Owner question open
		/// (review day 1 2026-10-17); this switch turns that behaviour off alone, deep water and pits unchanged.</summary>
		public static bool shallowWaterDrowningEnabled = true;
		/// <summary>WET_FOXHOLE_BUILD_COLD_FEET_SHAKY_AIM (Q4): a shooter in chest-deep water aims worse (RM_WetCosts).</summary>
		public static bool deepWaterAimPenalty = true;
		/// <summary>PROVISIONAL x0.85 (Q4 "about 15% worse").</summary>
		public static float deepWaterAimFactor = RM_WetCostMath.DefaultAimFactor;
		/// <summary>Q4: standing in water raises the comfortable minimum temperature (vanilla stat; ordinary hypothermia).</summary>
		public static bool wetFeelsColder = true;
		/// <summary>PROVISIONAL +6 C.</summary>
		public static float wetColdOffset = RM_WetCostMath.DefaultColdOffset;
		/// <summary>Q6: swimmers have no ranged attack.</summary>
		public static bool swimmersCannotShoot = true;

		// FLOWWORKS_RESET_BUILD_TWELVE_SCREENS_MISSING: shipped value of every public static bool/float/int setting above. MUST stay
		// below the LAST public setting field (C# runs static initialisers in textual order).
		private static readonly System.Collections.Generic.Dictionary<string, object> shippedDefaults = RM_SettingsReset.Snapshot(typeof(RM_SwimSettings));

		/// <summary>The Reset button: every setting on this screen back to its shipped value.</summary>
		public static void ResetAll()
		{
			RM_SettingsReset.ResetAll(typeof(RM_SwimSettings), shippedDefaults);
		}

		public static void ExposeData()
		{
			Scribe_Values.Look(ref deepSwimEnabled, "deepSwimEnabled", true);
			Scribe_Values.Look(ref swimOpenWaterEnabled, "swimOpenWaterEnabled", false);
			Scribe_Values.Look(ref humanlikesSwim, "humanlikesSwim", true);
			Scribe_Values.Look(ref mechanoidsSink, "mechanoidsSink", true);
			Scribe_Values.Look(ref swimPathCost, "swimPathCost", RM_SwimMath.DefaultSwimPathCost);
			Scribe_Values.Look(ref swimEnduranceHours, "swimEnduranceHours", RM_SwimMath.DefaultEnduranceHours);
			Scribe_Values.Look(ref swimRecoveryHours, "swimRecoveryHours", RM_SwimMath.DefaultRecoveryHours);
			Scribe_Values.Look(ref swimWeightEndurancePenalty, "swimWeightEndurancePenalty", RM_SwimMath.DefaultWeightEndurancePenalty);
			Scribe_Values.Look(ref swimWeightSlowdown, "swimWeightSlowdown", RM_SwimMath.DefaultWeightSlowdown);
			Scribe_Values.Look(ref animalsAvoidDeepWater, "animalsAvoidDeepWater", true);
			Scribe_Values.Look(ref animalAvoidCost, "animalAvoidCost", RM_SwimMath.DefaultAnimalAvoidCost);
			Scribe_Values.Look(ref swimWarnAt, "swimWarnAt", RM_SwimMath.DefaultWarnAt);
			Scribe_Values.Look(ref tiredSwimmersHeadForShore, "tiredSwimmersHeadForShore", true);
			Scribe_Values.Look(ref deepSwimJoyEnabled, "deepSwimJoyEnabled", true);
			Scribe_Values.Look(ref shallowWaterDrowningEnabled, "shallowWaterDrowningEnabled", true);
			Scribe_Values.Look(ref deepWaterAimPenalty, "deepWaterAimPenalty", true);
			Scribe_Values.Look(ref deepWaterAimFactor, "deepWaterAimFactor", RM_WetCostMath.DefaultAimFactor);
			Scribe_Values.Look(ref wetFeelsColder, "wetFeelsColder", true);
			Scribe_Values.Look(ref wetColdOffset, "wetColdOffset", RM_WetCostMath.DefaultColdOffset);
			Scribe_Values.Look(ref swimmersCannotShoot, "swimmersCannotShoot", true);
		}

		public static void DoSettingsSection(Listing_Standard list)
		{
			list.GapLine();
			list.Label("Swimming in deep water");
			RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, ResetAll);
			list.CheckboxLabeled("People and animals can swim in water 2 m and deeper", ref deepSwimEnabled,
				"Deep lake water, and deep water in dug pits, can be swum. Swimmers are slower than waders, tire, are "
				+ "warned when tiring, and drown if they cannot reach footing before they are exhausted. Mechanoids and anyone too "
				+ "heavily loaded sink and are never routed into deep water. Oil, slime, tar, propane, boiling water and brine are "
				+ "never swum. Off: deep water blocks walking, as in the base game. Changing this re-reads every map's paths.");
			GUI.enabled = deepSwimEnabled;
			list.CheckboxLabeled("  Also the ocean and deep river water (not supported)", ref swimOpenWaterEnabled,
				"The ruling covers lakes and pits. On: deep ocean and deep river squares are swimmable too, which opens "
				+ "map edges to swimmers. Off (shipped): those stay impassable.");
			list.CheckboxLabeled("  People can swim", ref humanlikesSwim,
				"On: every person swims (and tires). Off: people sink like mechanoids and never enter deep water; creatures that "
				+ "swim by race or gene still do.");
			list.CheckboxLabeled("  Mechanoids sink", ref mechanoidsSink,
				"On: mechanoids never enter deep water and drown if forced into it. Off: they swim like animals.");
			list.Label("  Swim cost per square: " + swimPathCost + "  (walking adds 0, wading chest-deep 42; shipped 60)");
			swimPathCost = Mathf.RoundToInt(list.Slider(swimPathCost, 30f, 300f) / 5f) * 5;
			list.Label("  Endurance: " + swimEnduranceHours.ToString("0.0#") + " h for an unloaded healthy person (shipped 2)");
			swimEnduranceHours = Mathf.Round(list.Slider(swimEnduranceHours, 0.25f, 12f) * 4f) / 4f;
			list.Label("  Recovery on footing: " + swimRecoveryHours.ToString("0.0#") + " h from exhausted (shipped 1)");
			swimRecoveryHours = Mathf.Round(list.Slider(swimRecoveryHours, 0.25f, 6f) * 4f) / 4f;
			list.Label("  Weight shortens endurance: x(1 - " + swimWeightEndurancePenalty.ToString("0.00") + " x load)  (load = gear, "
				+ "inventory and carried mass over carrying capacity; shipped 1.25: sinks past 72% load)");
			swimWeightEndurancePenalty = Mathf.Round(list.Slider(swimWeightEndurancePenalty, 0f, 3f) * 20f) / 20f;
			list.Label("  Weight slows swimming: x(1 + " + swimWeightSlowdown.ToString("0.00") + " x load)  (shipped 1.5)");
			swimWeightSlowdown = Mathf.Round(list.Slider(swimWeightSlowdown, 0f, 4f) * 20f) / 20f;
			list.Label("  Warn when exhaustion reaches " + swimWarnAt.ToStringPercent() + "  (shipped 70%)");
			swimWarnAt = Mathf.Round(list.Slider(swimWarnAt, 0.3f, 0.95f) * 20f) / 20f;
			list.CheckboxLabeled("  Tired swimmers head for the nearest footing", ref tiredSwimmersHeadForShore,
				"On: at the warning, a swimmer who is not drafted (and any creature not under your command) drops what it is "
				+ "doing and swims to the nearest square where it can stand. Drafted colonists obey you. Off: only the warning.");
			list.CheckboxLabeled("  Land animals walk around deep water", ref animalsAvoidDeepWater,
				"On: animals that do not swim by nature (no water cost in their race) route around deep water unless there is no "
				+ "other way. Off: they swim it like people.");
			if (animalsAvoidDeepWater)
			{
				list.Label("  Animal detour cost per deep square: " + animalAvoidCost + "  (shipped 3000)");
				animalAvoidCost = Mathf.RoundToInt(list.Slider(animalAvoidCost, 100f, 9000f) / 100f) * 100;
			}
			list.CheckboxLabeled("  Swimming for fun in deep water", ref deepSwimJoyEnabled,
				"On: the Odyssey 'go swimming' pastime may use deep water, for rested swimmers only. Off: shallows only.");
			list.CheckboxLabeled("  Drowning in shallow and chest-deep natural water", ref shallowWaterDrowningEnabled,
				"On (shipped): the drowning rule also runs in wadeable lake, river and marsh water, so someone lying downed in "
				+ "half a metre of water can drown, and small animals can tire and drown there. Off: wadeable natural water is "
				+ "footing; deep water and dug pits keep the drowning rule.");
			GUI.enabled = true;
			// WET_FOXHOLE_BUILD_COLD_FEET_SHAKY_AIM: independent of the swim master (dug pits hold chest-deep water either way)
			list.Label("Standing in water");
			list.CheckboxLabeled("  Shooting from chest-deep water is harder", ref deepWaterAimPenalty,
				"On: a shooter standing in water up to its chest or deeper (1.5 m for a person, less for smaller creatures) has its "
				+ "own hit chance multiplied by the factor below. Off: water never changes aim.");
			if (deepWaterAimPenalty)
			{
				list.Label("  Chest-deep aim factor: x" + deepWaterAimFactor.ToString("0.00") + "  (shipped 0.85)");
				deepWaterAimFactor = Mathf.Round(list.Slider(deepWaterAimFactor, 0.3f, 1f) * 20f) / 20f;
			}
			list.CheckboxLabeled("  Wet pawns feel the cold sooner", ref wetFeelsColder,
				"On: anyone standing in water (fresh, salt or icy) has a higher minimum comfortable temperature, so ordinary "
				+ "hypothermia comes sooner. No new illness, no new kind of cold. Rain does not count. Off: water never changes it.");
			if (wetFeelsColder)
			{
				list.Label("  Comfortable minimum raised by: " + wetColdOffset.ToString("0.#") + " C  (shipped 6)");
				wetColdOffset = Mathf.Round(list.Slider(wetColdOffset, 1f, 20f) * 2f) / 2f;
			}
			list.CheckboxLabeled("  Swimmers can't use guns", ref swimmersCannotShoot,
				"On: a creature swimming (water over its head) cannot use ranged weapons or ranged attacks; melee still works, and "
				+ "creatures that live in water keep theirs. Raiders do not pick swim squares to shoot from. Off: swimmers shoot.");
		}
	}

	/// <summary>Which squares are swum, how deep the water is, and whether the liquid there may be swum.</summary>
	[StaticConstructorOnStartup]
	public static class RM_SwimWater
	{
		private static bool[] swimTerrain;
		private static bool[] swimmableLiquid;
		private static Dictionary<TerrainDef, LiquidDef> liquidByTerrain;
		// Ints, not strings: EnsureTables runs on every IsSwimTerrain call (Reachability.CanReach, the path grid), so the
		// fingerprint must not allocate. tableFingerprint = what the tables were built for; appliedFingerprint = what the maps'
		// path grids were last computed under (Reapply's own, so a table rebuild between a settings change and Reapply cannot
		// hide the change from it). The swim cost is in it: CalculatedCostAt bakes it into every map's path grid.
		private static int tableFingerprint = -1;
		private static int appliedFingerprint = -1;

		/// <summary>Liquids a creature may swim in (the liquid matrix): fresh, salt and icy water. Everything else (oil, slime,
		/// tar, propane, boiling, poisoned, acid, brine, lava) refuses.</summary>
		public static readonly HashSet<string> SwimLiquids = new HashSet<string> { "RM_Liquid_FreshWater", "RM_Liquid_SaltWater", "RM_Liquid_IcyWater" };

		/// <summary>Dug-pit fluids a creature may swim in.</summary>
		public static readonly HashSet<string> SwimFluids = new HashSet<string> { "RM_Fluid_Water", "RM_Fluid_IcyWater" };

		static RM_SwimWater()
		{
			// The P12 hook (P7 left it in RM_Drowning): from here on the swim rule answers "keeps its head up".
			RM_Drowning.keepsHeadUp = RM_Swim.KeepsHeadUp;
		}

		public static bool On => RM_SwimSettings.deepSwimEnabled;

		internal static bool WadeableNaturalFooting(TerrainDef t, bool dug)
		{
			return !dug && !RM_SwimSettings.shallowWaterDrowningEnabled && t != null && t.IsWater
				&& t.passability != Traversability.Impassable;
		}

		private static int Fingerprint()
		{
			return (RM_SwimSettings.deepSwimEnabled ? 1 : 0) | (RM_SwimSettings.swimOpenWaterEnabled ? 2 : 0)
				| (Mathf.Clamp(RM_SwimSettings.swimPathCost, 0, 0xFFFF) << 2);
		}

		private static void EnsureTables()
		{
			int fp = Fingerprint();
			if (swimTerrain != null && swimTerrain.Length == DefDatabase<TerrainDef>.DefCount && fp == tableFingerprint)
			{
				return;
			}
			tableFingerprint = fp;
			if (appliedFingerprint < 0)
			{
				appliedFingerprint = fp;
			}
			if (liquidByTerrain == null)
			{
				liquidByTerrain = new Dictionary<TerrainDef, LiquidDef>();
				foreach (LiquidDef liquid in DefDatabase<LiquidDef>.AllDefsListForReading)
				{
					if (liquid?.terrainSuite == null)
					{
						continue;
					}
					foreach (TerrainDef t in new[] { liquid.terrainSuite.shallow, liquid.terrainSuite.deep, liquid.terrainSuite.chestDeep })
					{
						if (t != null && !liquidByTerrain.ContainsKey(t))
						{
							liquidByTerrain[t] = liquid;
						}
					}
				}
			}
			int n = DefDatabase<TerrainDef>.DefCount;
			var swim = new bool[n];
			var liq = new bool[n];
			foreach (TerrainDef t in DefDatabase<TerrainDef>.AllDefsListForReading)
			{
				if (t.index >= n)
				{
					continue;
				}
				liq[t.index] = LiquidAllowsSwimming(t);
				swim[t.index] = RM_SwimSettings.deepSwimEnabled && liq[t.index] && t.IsWater && t.passability == Traversability.Impassable
					&& (RM_SwimSettings.swimOpenWaterEnabled || (!t.IsOcean && !t.IsRiver));
			}
			swimmableLiquid = liq;
			swimTerrain = swim;
		}

		/// <summary>The liquid this terrain is may be swum: water of a swimmable LiquidDef, or any water no LiquidDef claims with
		/// no toxic buildup (vanilla's swim rule); never a terrain carrying the no-swim marker.</summary>
		private static bool LiquidAllowsSwimming(TerrainDef t)
		{
			if (t == null || !t.IsWater || t.HasModExtension<RM_NoRecreationalSwimExtension>() || t.toxicBuildupFactor > 0f)
			{
				return false;
			}
			if (liquidByTerrain.TryGetValue(t, out LiquidDef liquid))
			{
				return SwimLiquids.Contains(liquid.defName);
			}
			return true;   // unclaimed water (marsh, hot spring, another mod's): vanilla's own rule (no toxic buildup) decides
		}

		/// <summary>A deep (vanilla-impassable) water terrain that is swum while swimming is on.</summary>
		public static bool IsSwimTerrain(TerrainDef t)
		{
			if (t == null)
			{
				return false;
			}
			EnsureTables();
			return t.index < swimTerrain.Length && swimTerrain[t.index];
		}

		/// <summary>WALLREACH_BUILD_DIAGNOSE_RAIN_TAIL: <see cref="IsDeepSwimCell"/> by cell index for a whole-map pass, the engine
		/// looked up once by the caller (<paramref name="ex"/>). The same verdict (not decked AND (swim terrain OR dug swim)), but the
		/// deck's thing-list scan runs only on a square that would otherwise swim, not on every square of the map.</summary>
		public static bool IsDeepSwimIndex(Map map, RM_MapComponent_Excavation ex, int i)
		{
			if (!On || map == null || i < 0 || i >= map.cellIndices.NumGridCells)
			{
				return false;
			}
			if (!IsSwimTerrain(map.terrainGrid.TerrainAt(i)) && !(ex != null && ex.IsDugSwimIndex(i)))
			{
				return false;
			}
			return !Pits.RM_SpanUtility.DeckedAt(map, map.cellIndices.IndexToCell(i));
		}
		// end IsDeepSwimIndex

		/// <summary>A square that is swum: natural deep water, or (SWIM_DUG_RESERVOIR_FIX_PAWNS_CANT_ENTER) a dug square holding
		/// swimmable water 2 m or deeper (RM_MapComponent_Excavation.IsDugSwimCell).</summary>
		public static bool IsDeepSwimCell(Map map, IntVec3 c)
		{
			if (!On || map == null || !c.InBounds(map))
			{
				return false;
			}
			// SUSPENSION_WATERS_BUILD_MAY_BACKTRACK: a suspension deck over the water is ground, not a swim square
			if (Pits.RM_SpanUtility.DeckedAt(map, c))
			{
				return false;
			}
			if (IsSwimTerrain(map.terrainGrid.TerrainAt(c)))
			{
				return true;
			}
			RM_MapComponent_Excavation ex = RM_SuperdeepTrap.EngineOf(map);
			return ex != null && ex.IsDugSwimCell(c);
		}

		/// <summary>May a creature swim in this dug liquid (null: the unrecorded default, swum)? The one rule LiquidSwimmableAt
		/// and RM_MapComponent_Excavation.RefreshDugSwim's per-fluid-key memo both read.</summary>
		public static bool FluidSwimmable(FluidDef f)
		{
			return f == null || SwimFluids.Contains(f.defName);
		}

		/// <summary>May a creature swim in the liquid on this square (dug: the cell's fluid; natural: the terrain)?</summary>
		public static bool LiquidSwimmableAt(Map map, RM_MapComponent_Excavation ex, IntVec3 c)
		{
			if (map == null || !c.InBounds(map))
			{
				return false;
			}
			if (ex != null && ex.IsExcavated(c))
			{
				return FluidSwimmable(ex.FluidAt(c) ?? ex.ActiveFluid);
			}
			TerrainDef t = map.terrainGrid.TerrainAt(c);
			if (t == null)
			{
				return false;
			}
			EnsureTables();
			return t.index < swimmableLiquid.Length && swimmableLiquid[t.index];
		}

		/// <summary>The liquid refuses swimming here (a non-water liquid in a pit or a natural sea of one).</summary>
		public static bool LiquidRefusesAt(Map map, IntVec3 c)
		{
			if (map == null || !c.InBounds(map))
			{
				return false;
			}
			RM_MapComponent_Excavation ex = RM_SuperdeepTrap.EngineOf(map);
			if (ex != null && ex.IsExcavated(c))
			{
				FluidDef f = ex.FluidAt(c) ?? ex.ActiveFluid;
				return f != null && !SwimFluids.Contains(f.defName);
			}
			TerrainDef t = map.terrainGrid.TerrainAt(c);
			return t != null && t.IsWater && !LiquidSwimmableAt(map, ex, c);
		}

		/// <summary>Metres of water standing on a square: a dug cell's own water; a natural square's water from the solver (its
		/// pond's surface over its floor), else its band (deep 2 m, chest 1.5 m, shallow 0.5 m). 0 on dry ground or ice.</summary>
		public static float WaterMetresAt(Map map, RM_MapComponent_Excavation ex, IntVec3 c)
		{
			if (map == null || !c.InBounds(map))
			{
				return 0f;
			}
			if (ex != null && ex.IsExcavated(c))
			{
				return ex.WaterMetresAt(c);
			}
			TerrainDef t = map.terrainGrid.TerrainAt(c);
			if (t == null || !t.IsWater)
			{
				return 0f;
			}
			if (ex != null)
			{
				double dl = ex.NaturalWaterDlAt(c, out _, out _);
				if (dl > 0.0)
				{
					return (float)RM_LevelSolve.Metres((long)dl);
				}
			}
			if (t.passability == Traversability.Impassable)
			{
				return 2f;
			}
			return t.pathCost >= 40 ? 1.5f : 0.5f;
		}

		/// <summary>Settings changed (Mod.WriteSettings): rebuild the tables and re-read every map's path costs, so the deep band
		/// opens or closes without a restart (regions follow the path grid's walkability notifications).</summary>
		public static void Reapply()
		{
			int fp = Fingerprint();
			// SWIM_REAPPLY_FIX_LATE_TOGGLE_STAYS_DRY: cold tables (never built) are built on demand below and the maps recomputed,
			// not skipped: deep swimming switched on mid-game must open the band without a reload.
			if (swimTerrain != null && fp == appliedFingerprint)
			{
				RM_SwimPathing.BumpAll();
				return;
			}
			appliedFingerprint = fp;
			EnsureTables();
			if (Current.ProgramState != ProgramState.Playing || Find.Maps == null)
			{
				return;
			}
			foreach (Map m in Find.Maps)
			{
				RM_SuperdeepTrap.EngineOf(m)?.RefreshDugSwim(true);   // the dug swim squares follow the master switch (all at once)
				m.pathing.RecalculateAllPerceivedPathCosts();
				m.reachability.ClearCache();
			}
			RM_SwimPathing.BumpAll();
		}
	}

	/// <summary>One creature's swimming, cached for 60 ticks (one second) of game time.</summary>
	public struct RM_SwimProfile
	{
		public RM_SwimMath.SwimClass cls;
		public RM_SwimMath.SwimClass natural;
		public float endurance;
		public float costFactor;
		public float load;
		public int tick;
	}

	public static class RM_Swim
	{
		public const int CheckTicks = 250;

		private static readonly Dictionary<int, RM_SwimProfile> profiles = new Dictionary<int, RM_SwimProfile>();
		private static readonly Dictionary<int, int> lastWarn = new Dictionary<int, int>();
		private static readonly Dictionary<int, int> lastDrownMsg = new Dictionary<int, int>();
		private static readonly Dictionary<int, int> shoreJob = new Dictionary<int, int>();

		public static HediffDef ExhaustionDef => RimMandrakeFlowWorks_DefOf.RM_SwimExhaustion;

		public static RM_SwimProfile ProfileOf(Pawn p)
		{
			int now = Find.TickManager?.TicksGame ?? 0;
			if (profiles.TryGetValue(p.thingIDNumber, out RM_SwimProfile pr) && now - pr.tick < 60 && now >= pr.tick)
			{
				return pr;
			}
			if (profiles.Count > 4096)
			{
				profiles.Clear();
			}
			int? wcc = null;
			if (ModsConfig.BiotechActive && p.genes != null)
			{
				wcc = p.genes.WaterCellCost;
			}
			if (!wcc.HasValue)
			{
				wcc = p.def.race?.waterCellCost;
			}
			RaceProperties rp = p.RaceProps;
			bool graphic = !rp.Humanlike && p.ageTracker?.CurKindLifeStage?.swimmingGraphicData != null;
			RM_SwimMath.SwimClass natural = RM_SwimMath.Classify(rp.IsMechanoid && RM_SwimSettings.mechanoidsSink, wcc, graphic,
				rp.waterSeeker, rp.Humanlike, RM_SwimSettings.humanlikesSwim);
			float moving = p.health?.capacities != null ? p.health.capacities.GetLevel(PawnCapacityDefOf.Moving) : 1f;
			float cap = 0f, gear = 0f, carriedKg = 0f;
			bool carryingPawn = false;
			try
			{
				cap = MassUtility.Capacity(p);
				gear = MassUtility.GearAndInventoryMass(p);
				Thing carried = p.carryTracker?.CarriedThing;
				if (carried is Pawn)
				{
					carryingPawn = true;
				}
				else if (carried != null)
				{
					carriedKg = carried.GetStatValue(StatDefOf.Mass) * carried.stackCount;
				}
			}
			catch (System.Exception e)
			{
				Log.ErrorOnce("[FlowWorks] swim load read threw: " + e.Message, 0x5D7A21);
			}
			float load = RM_SwimMath.Load(gear, carriedKg, carryingPawn, cap);
			float ef = RM_SwimMath.EnduranceFactor(natural, moving, p.BodySize, load, RM_SwimSettings.swimWeightEndurancePenalty);
			RM_SwimMath.SwimClass cls = RM_SwimMath.Effective(natural, ef);
			pr = new RM_SwimProfile
			{
				cls = cls,
				natural = natural,
				endurance = cls == RM_SwimMath.SwimClass.None ? 0f : ef,
				costFactor = RM_SwimMath.CostFactor(cls, moving, load, RM_SwimSettings.swimWeightSlowdown),
				load = load,
				tick = now,
			};
			profiles[p.thingIDNumber] = pr;
			return pr;
		}

		public static float ExhaustionOf(Pawn p)
		{
			HediffDef d = ExhaustionDef;
			if (d == null || p?.health == null)
			{
				return 0f;
			}
			Hediff h = p.health.hediffSet.GetFirstHediffOfDef(d);
			return h?.Severity ?? 0f;
		}

		/// <summary>RM_Drowning.keepsHeadUp (the P12 hook). Off: the old rule (a swimming graphic). On: the swim rule: a creature
		/// that swims, in a liquid that may be swum, keeps its head up until exhausted; a downed creature does not (aquatic
		/// excepted); a non-swimmer never.</summary>
		public static bool KeepsHeadUp(Pawn p, IntVec3 c, float waterMetres)
		{
			if (!RM_SwimWater.On)
			{
				return RM_PitFillEffects.IsSwimmer(p);
			}
			if (p == null || p.Map == null)
			{
				return false;
			}
			RM_SwimProfile pr = ProfileOf(p);
			if (p.Downed && pr.cls != RM_SwimMath.SwimClass.Aquatic)
			{
				return false;
			}
			bool liquid = RM_SwimWater.LiquidSwimmableAt(p.Map, RM_SuperdeepTrap.EngineOf(p.Map), c);
			return RM_SwimMath.KeepsHeadUp(pr.cls, ExhaustionOf(p), liquid);
		}

		/// <summary>Every 250 ticks: exhaustion for everyone swimming (dug or natural water over the head, standing), recovery for
		/// everyone on footing, the warning and the turn for the shore, and the ONE drowning rule on natural water (dug cells
		/// are RM_PitFillEffects' pass).</summary>
		public static void Tick(Map map, RM_MapComponent_Excavation ex)
		{
			if (Find.TickManager.TicksGame % CheckTicks != 0)
			{
				return;
			}
			HediffDef exhDef = ExhaustionDef;
			HediffDef drowning = RimMandrakeFlowWorks_DefOf.RM_PitDrowning;
			bool on = RM_SwimWater.On;
			IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
			for (int i = 0; i < pawns.Count; i++)
			{
				Pawn p = pawns[i];
				if (p.health == null || p.Dead)
				{
					continue;
				}
				IntVec3 c = p.Position;
				Hediff exh = exhDef != null ? p.health.hediffSet.GetFirstHediffOfDef(exhDef) : null;
				TerrainDef t = map.terrainGrid.TerrainAt(c);
				bool dug = ex != null && ex.IsExcavated(c);
				if (exh == null && !dug && (t == null || !t.IsWater))
				{
					continue;   // the common case: dry ground, never swam
				}
				// wadeable natural water (vanilla-passable, no pit) is footing when its drowning switch is off
				bool wadeableOff = RM_SwimWater.WadeableNaturalFooting(t, dug);
				// SUSPENSION_WATERS_BUILD_MAY_BACKTRACK: on a deck (over a pit or over natural water) nobody swims or drowns; under one
				// (the floor band) they are in the water
				if (!on || p.Flying || wadeableOff || (Pits.RM_PitCoverUtility.IsCovered(map, c) && !Pits.RM_SuspensionUnderpass.InFloorBand(p)))
				{
					Recover(p, exh);
					continue;
				}
				float w = RM_SwimWater.WaterMetresAt(map, ex, c);
				bool lying = RM_Drowning.Lying(p);
				bool swimming = w > 0f && RM_SwimMath.IsSwimming(w, RM_Drowning.HeightOf(p), lying,
					RimMandrakeFlowWorksSettings.pitDrowningHeadFraction);
				RM_SwimProfile pr = ProfileOf(p);
				bool liquid = RM_SwimWater.LiquidSwimmableAt(map, ex, c);
				if (swimming && liquid && pr.cls != RM_SwimMath.SwimClass.Aquatic && pr.cls != RM_SwimMath.SwimClass.None && exhDef != null)
				{
					float before = exh?.Severity ?? 0f;
					float add = RM_SwimMath.ExhaustionPerCheck(pr.endurance, RM_SwimSettings.swimEnduranceHours, CheckTicks);
					if (exh == null)
					{
						exh = HediffMaker.MakeHediff(exhDef, p);
						exh.Severity = 0.001f;
						p.health.AddHediff(exh);
					}
					exh.Severity = Mathf.Min(RM_SwimMath.Exhausted, before + add);
					Warn(p, before, exh.Severity, pr);
					if (exh.Severity >= RM_SwimSettings.swimWarnAt)
					{
						HeadForShore(p, map, ex);
					}
				}
				else if (!swimming)
				{
					Recover(p, exh);
				}
				// The one drowning rule: natural water here; dug cells get their severity from RM_PitFillEffects (same PerCheck),
				// and the message from here for both.
				if (w > 0f && drowning != null && RimMandrakeFlowWorksSettings.pitDrowningEnabled)
				{
					float d = RM_Drowning.PerCheck(map, ex, p, c, w);
					if (d > 0f)
					{
						if (!dug)
						{
							HealthUtility.AdjustSeverity(p, drowning, d);
						}
						DrownMessage(p);
					}
				}
			}
		}

		private static void Recover(Pawn p, Hediff exh)
		{
			if (exh == null)
			{
				return;
			}
			exh.Severity -= RM_SwimMath.RecoveryPerCheck(RM_SwimSettings.swimRecoveryHours, CheckTicks);
			if (exh.Severity <= 0.001f)
			{
				p.health.RemoveHediff(exh);
			}
		}

		private static bool Ours(Pawn p)
		{
			return p.Faction == Faction.OfPlayer || p.HostFaction == Faction.OfPlayer;
		}

		/// <summary>No-vanishing rule (2026-09-29/30): a readable sign before anyone drowns. Our own creatures get a message at
		/// the warning and at exhaustion; everyone shows the exhaustion hediff.</summary>
		private static void Warn(Pawn p, float before, float now, RM_SwimProfile pr)
		{
			if (!Ours(p))
			{
				return;
			}
			int tick = Find.TickManager.TicksGame;
			if (before < RM_SwimSettings.swimWarnAt && now >= RM_SwimSettings.swimWarnAt)
			{
				float hoursLeft = (RM_SwimMath.Exhausted - now) * RM_SwimMath.EnduranceHours(pr.endurance, RM_SwimSettings.swimEnduranceHours);
				Messages.Message(p.LabelShort + " is tiring in deep water: about " + Mathf.Max(1, Mathf.RoundToInt(hoursLeft * 60f))
					+ " minutes of swimming left before going under.", p, MessageTypeDefOf.NegativeEvent);
				lastWarn[p.thingIDNumber] = tick;
			}
			else if (before < RM_SwimMath.Exhausted && now >= RM_SwimMath.Exhausted)
			{
				Messages.Message(p.LabelShort + " is exhausted and going under. Get them to footing or rescue them.", p,
					MessageTypeDefOf.ThreatBig);
				lastWarn[p.thingIDNumber] = tick;
			}
		}

		/// <summary>"X is drowning." for our own creatures, at most once per 2500 ticks each. Also called by RM_PitFillEffects
		/// while deep swimming is off (this file's Tick then skips everyone).</summary>
		internal static void DrownMessage(Pawn p)
		{
			if (!Ours(p))
			{
				return;
			}
			int tick = Find.TickManager.TicksGame;
			// tick >= last: after loading an OLDER save in the same session the stamp is in the future, and a bare
			// tick - last < 2500 would mute "X is drowning." (the readable sign) until the clock passed it
			if (lastDrownMsg.TryGetValue(p.thingIDNumber, out int last) && tick >= last && tick - last < 2500)
			{
				return;
			}
			if (lastDrownMsg.Count > 1024)
			{
				lastDrownMsg.Clear();
			}
			lastDrownMsg[p.thingIDNumber] = tick;
			Messages.Message(p.LabelShort + " is drowning.", p, MessageTypeDefOf.ThreatBig);
		}

		/// <summary>The rescue behaviour: at the warning a swimmer not under the player's direct command (undrafted, or any
		/// creature not ours) drops its job and swims to the nearest square where its head is clear. Drafted colonists obey.</summary>
		private static void HeadForShore(Pawn p, Map map, RM_MapComponent_Excavation ex)
		{
			if (!RM_SwimSettings.tiredSwimmersHeadForShore || p.Downed || p.Drafted || p.InMentalState || p.jobs == null)
			{
				return;
			}
			if (shoreJob.TryGetValue(p.thingIDNumber, out int jobId) && p.CurJob != null && p.CurJob.loadID == jobId)
			{
				return;
			}
			IntVec3 dest = NearestFooting(p, map, ex);
			if (!dest.IsValid)
			{
				return;
			}
			Job job = JobMaker.MakeJob(JobDefOf.Goto, dest);
			job.locomotionUrgency = LocomotionUrgency.Sprint;
			if (shoreJob.Count > 1024)
			{
				shoreJob.Clear();
			}
			shoreJob[p.thingIDNumber] = job.loadID;
			p.jobs.StartJob(job, JobCondition.InterruptForced, null, resumeCurJobAfterwards: false);
		}

		/// <summary>Nearest square (4-way flood, up to 3000) where this creature stands with its head clear, reached only by
		/// steps it can take. TIRED_SWIMMER_FIX_UNREACHABLE_SHORE: while the cliff masks steer the pathfinder (RM_CliffMask.On),
		/// each step must pass the same climb rule (RM_PitTrapMath.StepAllowed: within the pawn's climb limit, or a ramp or a
		/// ladder it may use joins the cells), so a ledge too high to climb is never ordered as the Goto target. With the masks
		/// off the pathfinder walks any depth step, and so does this search.</summary>
		public static IntVec3 NearestFooting(Pawn p, Map map, RM_MapComponent_Excavation ex)
		{
			float h = RM_Drowning.HeightOf(p);
			float frac = RimMandrakeFlowWorksSettings.pitDrowningHeadFraction;
			bool climbRule = ex != null && RM_CliffMask.On;
			int k = RM_PocketGrid.ClimbLimitOf(p);
			return RM_SwimMath.NearestReachableFooting(p.Position, CardinalNeighbours,
				(c, n) => n.InBounds(map) && n.Walkable(map) && (!climbRule || CanStep(map, ex, p, c, n, k)),
				n => !RM_RelativeRulesMath.HeadUnder(RM_SwimWater.WaterMetresAt(map, ex, n), h, false, frac) && n.Standable(map),
				3000, IntVec3.Invalid);
		}

		private static IEnumerable<IntVec3> CardinalNeighbours(IntVec3 c)
		{
			for (int i = 0; i < 4; i++)
			{
				yield return c + GenAdj.CardinalDirections[i];
			}
		}

		/// <summary>One walked cardinal step c → n for this pawn under the relative climb rule (the drowning rule's ExitInReach
		/// reads the same depths and joins).</summary>
		private static bool CanStep(Map map, RM_MapComponent_Excavation ex, Pawn p, IntVec3 c, IntVec3 n, int k)
		{
			int fromD = RM_SuperdeepTrap.StepDepthAt(map, ex, c);
			int toD = RM_SuperdeepTrap.StepDepthAt(map, ex, n);
			if (fromD == toD)
			{
				return true;
			}
			bool joined = RM_ClimbJoins.ForPawn(map, ex, c, n, fromD, toD, p, out _, out _);
			return RM_PitTrapMath.StepAllowed(fromD, toD, k, joined);
		}

		/// <summary>Swimming for fun in deep water: the setting, a creature that swims (not sinking), at least an hour of
		/// endurance, and rested (exhaustion under 0.2).</summary>
		public static bool JoySwimAllowed(Pawn p)
		{
			if (!RM_SwimSettings.deepSwimJoyEnabled || p == null)
			{
				return false;
			}
			RM_SwimProfile pr = ProfileOf(p);
			if (pr.cls == RM_SwimMath.SwimClass.None)
			{
				return false;
			}
			return RM_SwimMath.EnduranceHours(pr.endurance, RM_SwimSettings.swimEnduranceHours) >= 1f && ExhaustionOf(p) < 0.2f;
		}

		/// <summary>static_call surface: "x,z" -&gt; the swim verdict for the first pawn there.</summary>
		public static string ProofSwim(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(',');
			if (map == null || a.Length != 2 || !int.TryParse(a[0], out int x) || !int.TryParse(a[1], out int z))
			{
				return "REFUSED: arg must be x,z on a current map";
			}
			IntVec3 c = new IntVec3(x, 0, z);
			if (!c.InBounds(map))
			{
				return "REFUSED: out of bounds";
			}
			RM_MapComponent_Excavation ex = RM_SuperdeepTrap.EngineOf(map);
			foreach (Thing t in c.GetThingList(map))
			{
				if (t is Pawn p)
				{
					RM_SwimProfile pr = ProfileOf(p);
					float w = RM_SwimWater.WaterMetresAt(map, ex, c);
					return "SWIM " + p.ThingID + " class=" + pr.cls + " natural=" + pr.natural + " load=" + pr.load.ToString("0.00")
						+ " enduranceH=" + RM_SwimMath.EnduranceHours(pr.endurance, RM_SwimSettings.swimEnduranceHours).ToString("0.00")
						+ " costX=" + pr.costFactor.ToString("0.00") + " water=" + w.ToString("0.00") + " deepCell=" + RM_SwimWater.IsDeepSwimCell(map, c)
						+ " pathCost=" + map.pathing.For(p).pathGrid.Cost(c) + " liquidOk=" + RM_SwimWater.LiquidSwimmableAt(map, ex, c)
						+ " exhaustion=" + ExhaustionOf(p).ToString("0.000") + " headUp=" + RM_Drowning.KeepsHeadUp(p, c, w);
				}
			}
			return "REFUSED: no pawn at " + c;
		}
	}

	/// <summary>Per-creature path planning through deep water (item step 6): a non-swimmer's request carries an offset grid that
	/// closes every swim square; a land animal's adds a detour cost; people pay only the grid's swim cost. Grids are immutable
	/// per (map, terrain version), like RM_PitPathing's (the pathfinder caches jobs by customizer object), retired after 2500
	/// ticks, and composed with a pit grid when both apply.</summary>
	public static class RM_SwimPathing
	{
		private const int RetireAfterTicks = 2500;

		public sealed class Grid : PathRequest.IPathGridCustomizer
		{
			public NativeArray<ushort> cells;

			public NativeArray<ushort> GetOffsetGrid()
			{
				return cells;
			}
		}

		private sealed class MapGrids
		{
			// r15 fix 2: the version, and which squares moved since the last build (RM_SwimGridPlan, proven in SelfTest)
			public readonly RM_SwimGridPlan plan = new RM_SwimGridPlan();
			public int deepCount;
			public ushort builtAvoidCost;
			public int fullTick = int.MinValue;
			public Grid block;
			public Grid avoid;
			public readonly Dictionary<(object, object), Grid> combined = new Dictionary<(object, object), Grid>();
			public readonly List<(Grid grid, int tick)> retired = new List<(Grid, int)>();
		}

		private static readonly Dictionary<Map, MapGrids> grids = new Dictionary<Map, MapGrids>();

		public static void Bump(Map map)
		{
			if (map != null && grids.TryGetValue(map, out MapGrids g))
			{
				UnnamedBumps++;
				g.plan.Bump();
			}
		}

		/// <summary>SWIMGRID_FULL_SHRINK_FILL_FLIP_BUMPS: a writer that changed one square's swim terrain names it (r16 live: the
		/// fill-terrain flips' unnamed bumps forced +21..+47 full re-reads per 4000 ticks against +2..+11 patches). The deep
		/// predicate (DeepAt) reads only the square itself, so naming it is exact.</summary>
		public static void BumpCell(Map map, int cell)
		{
			if (map != null && grids.TryGetValue(map, out MapGrids g))
			{
				NamedBumps++;
				g.plan.BumpCell(cell);
				RM_WallReach.NoteSwimCells(map, cell, null);   // WALLREACH_READ_CHURN_TAME_PARTS_MOVED_DROPS: a read in flight touches it
			}
		}

		/// <summary>EXCAVATION_COMPONENT_DIAGNOSE_TICK_SPIKES r15 fix 2: a writer that names every square (index) it may have
		/// moved; the next build re-reads only those when nothing else moved since the last build.</summary>
		public static void BumpCells(Map map, IReadOnlyList<int> cells)
		{
			if (map != null && grids.TryGetValue(map, out MapGrids g))
			{
				NamedBumps++;
				g.plan.BumpCells(cells);
				RM_WallReach.NoteSwimCells(map, -1, cells);    // WALLREACH_READ_CHURN_TAME_PARTS_MOVED_DROPS: a read in flight touches them
			}
		}

		public static void BumpAll()
		{
			foreach (MapGrids g in grids.Values)
			{
				g.plan.Bump();
			}
		}

		// r15 fix 2 counters (POCKETTIME's SWIMGRID part): full re-reads, patches, squares a patch re-read, patches that
		// moved no square (grids kept), and the time each kind took
		public static int FullBuilds, PatchBuilds, PatchCells, PatchKept;
		// SWIMGRID_FULL_SHRINK_FILL_FLIP_BUMPS: bumps that named their squares vs bumps that did not (each unnamed bump makes the
		// next build a full re-read, so unnamed is the full-reread sub-bar's numerator)
		public static int NamedBumps, UnnamedBumps;
		public static double FullMs, PatchMs, FullMaxMs, PatchMaxMs;

		/// <summary>"SWIMGRID full=N fullMs=T fullMaxMs=M patch=N patchCells=N kept=N patchMs=T patchMaxMs=M named=N unnamed=N".</summary>
		public static string TimingLine()
		{
			return "SWIMGRID full=" + FullBuilds + " fullMs=" + FullMs.ToString("0.0") + " fullMaxMs=" + FullMaxMs.ToString("0.000")
				+ " patch=" + PatchBuilds + " patchCells=" + PatchCells + " kept=" + PatchKept + " patchMs=" + PatchMs.ToString("0.0")
				+ " patchMaxMs=" + PatchMaxMs.ToString("0.000") + " named=" + NamedBumps + " unnamed=" + UnnamedBumps;
		}

		/// <summary>REACH_MAP_BUILD_WALLS_AND_DEPTH_AGREE: how many squares the non-swimmer block closes (0: no deep water).</summary>
		public static int DeepCount(Map map)
		{
			return map == null ? 0 : For(map).deepCount;
		}

		/// <summary>REACH_MAP_BUILD_WALLS_AND_DEPTH_AGREE: the swim grids' version (moves with every swim-square change).
		/// EXCAVATION_COMPONENT_DIAGNOSE_TICK_SPIKES r15 fix 2: a peek at the maintained counter, never a rebuild (r15: this
		/// read forced the 105k-square re-read inside RM_WallReach's stamp, 64 ms over 23 moves). A map with no grids yet
		/// reads 0, the version For starts it at.</summary>
		public static int VersionOf(Map map)
		{
			if (map == null)
			{
				return -1;
			}
			return grids.TryGetValue(map, out MapGrids g) ? g.plan.Version : 0;
		}

		/// <summary>The deep predicate, one square: swim terrain or a dug swim square, not under a suspension deck.</summary>
		private static bool DeepAt(Map map, RM_MapComponent_Excavation ex, bool dugSwim, int i)
		{
			// SWIM_DUG_RESERVOIR_FIX_PAWNS_CANT_ENTER: dug swim squares close to non-swimmers like natural deep water
			if (!RM_SwimWater.IsSwimTerrain(map.terrainGrid.TerrainAt(i)) && !(dugSwim && ex.IsDugSwimCell(map.cellIndices.IndexToCell(i))))
			{
				return false;
			}
			return !Pits.RM_SpanUtility.DeckedAt(map, map.cellIndices.IndexToCell(i));   // a suspension deck over it is ground (SUSPENSION_WATERS)
		}

		private static void Retire(MapGrids g, Grid grid, int now)
		{
			if (grid != null)
			{
				g.retired.Add((grid, now));
			}
		}

		private static MapGrids For(Map map)
		{
			if (!grids.TryGetValue(map, out MapGrids g))
			{
				PruneDeadMaps();
				g = new MapGrids();
				grids[map] = g;
			}
			int now = Find.TickManager?.TicksGame ?? 0;
			if (g.plan.Due)
			{
				ushort avoidNow = (ushort)Mathf.Clamp(RM_SwimSettings.animalAvoidCost, 0, RM_SwimMath.Blocked - 1);
				int cellCount = map.cellIndices.NumGridCells;
				// r15 fix 2: re-read only the squares the writers named, unless a full re-read is owed (first build, a setting
				// moved, an unnamed writer, a big batch, or 2500 ticks since the last full re-read: anything moved without a bump
				// is caught no later than the old rule's next bump would have caught it plus that bound)
				bool canPatch = g.fullTick != int.MinValue && now >= g.fullTick && now - g.fullTick < RetireAfterTicks
					&& g.builtAvoidCost == avoidNow && (g.block == null || g.block.cells.Length == cellCount);
				List<int> patch = g.plan.Take(System.Math.Max(64, cellCount / 16), canPatch);
				if (patch != null)
				{
					Patch(map, g, patch, avoidNow, now);
				}
				else
				{
					Full(map, g, avoidNow, now, cellCount);
				}
			}
			for (int i = g.retired.Count - 1; i >= 0; i--)
			{
				if (now - g.retired[i].tick >= RetireAfterTicks || now < g.retired[i].tick)
				{
					g.retired[i].grid.cells.Dispose();
					g.retired.RemoveAt(i);
				}
			}
			return g;
		}

		/// <summary>Every square re-read (the build before r15 fix 2, unchanged).</summary>
		private static void Full(Map map, MapGrids g, ushort avoidNow, int now, int cellCount)
		{
			long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
			g.fullTick = now;
			g.builtAvoidCost = avoidNow;
			Retire(g, g.block, now);
			Retire(g, g.avoid, now);
			foreach (Grid cg in g.combined.Values)
			{
				Retire(g, cg, now);
			}
			g.combined.Clear();
			g.block = null;
			g.avoid = null;
			int n = cellCount;
			var deep = new List<int>();
			RM_MapComponent_Excavation ex = RM_SuperdeepTrap.EngineOf(map);
			bool dugSwim = ex != null && ex.DugSwimCellCount > 0;
			for (int i = 0; i < n; i++)
			{
				if (DeepAt(map, ex, dugSwim, i))
				{
					deep.Add(i);
				}
			}
			g.deepCount = deep.Count;
			if (deep.Count > 0)
			{
				var b = new NativeArray<ushort>(n, Allocator.Persistent, NativeArrayOptions.ClearMemory);
				var a = new NativeArray<ushort>(n, Allocator.Persistent, NativeArrayOptions.ClearMemory);
				foreach (int i in deep)
				{
					b[i] = RM_SwimMath.Blocked;
					a[i] = avoidNow;
				}
				g.block = new Grid { cells = b };
				g.avoid = new Grid { cells = a };
			}
			double ms = (System.Diagnostics.Stopwatch.GetTimestamp() - t0) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
			FullBuilds++;
			FullMs += ms;
			FullMaxMs = System.Math.Max(FullMaxMs, ms);
		}

		/// <summary>r15 fix 2: rebuild by re-reading only <paramref name="patch"/>'s squares. No square moved: the grids (and
		/// their combined grids) are kept, same content, same objects. Else copies of the grids are patched and the old ones
		/// retired, as a full build does (the pathfinder caches by customizer object, so a handed-out grid never changes).
		/// Same result as the full re-read whenever the named squares are all that moved (RM_SwimGridPlan's proof).</summary>
		private static void Patch(Map map, MapGrids g, List<int> patch, ushort avoidNow, int now)
		{
			long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
			RM_MapComponent_Excavation ex = RM_SuperdeepTrap.EngineOf(map);
			bool dugSwim = ex != null && ex.DugSwimCellCount > 0;
			int n = map.cellIndices.NumGridCells;
			List<int> moved = null;
			foreach (int i in patch)
			{
				if ((uint)i >= (uint)n)
				{
					continue;
				}
				bool was = g.block != null && g.block.cells[i] == RM_SwimMath.Blocked;
				if (DeepAt(map, ex, dugSwim, i) != was)
				{
					(moved ?? (moved = new List<int>())).Add(i);
				}
			}
			PatchBuilds++;
			PatchCells += patch.Count;
			if (moved != null)
			{
				// Allocate, then CopyFrom: RimWorld 1.7's UnityStubs.dll has no NativeArray<T>(NativeArray<T>, Allocator)
				// constructor, and calling it threw MissingMethodException at JIT (RIMMANDRAKE_FIX_FLOWWORKS_SWIM_COPY_FOR_ONE_SEVEN).
				var b = new NativeArray<ushort>(n, Allocator.Persistent, NativeArrayOptions.ClearMemory);
				if (g.block != null) b.CopyFrom(g.block.cells);
				var a = new NativeArray<ushort>(n, Allocator.Persistent, NativeArrayOptions.ClearMemory);
				if (g.avoid != null) a.CopyFrom(g.avoid.cells);
				int count = g.deepCount;
				foreach (int i in moved)
				{
					bool deep = b[i] != RM_SwimMath.Blocked;
					b[i] = deep ? (ushort)RM_SwimMath.Blocked : (ushort)0;
					a[i] = deep ? avoidNow : (ushort)0;
					count += deep ? 1 : -1;
				}
				Retire(g, g.block, now);
				Retire(g, g.avoid, now);
				foreach (Grid cg in g.combined.Values)
				{
					Retire(g, cg, now);
				}
				g.combined.Clear();
				g.deepCount = count;
				if (count > 0)
				{
					g.block = new Grid { cells = b };
					g.avoid = new Grid { cells = a };
				}
				else
				{
					b.Dispose();   // never handed out
					a.Dispose();
					g.block = null;
					g.avoid = null;
				}
			}
			else
			{
				PatchKept++;
			}
			double ms = (System.Diagnostics.Stopwatch.GetTimestamp() - t0) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
			PatchMs += ms;
			PatchMaxMs = System.Math.Max(PatchMaxMs, ms);
		}

		/// <summary>The offset grid for this pawn's next request, or null (vanilla costs do).</summary>
		public static PathRequest.IPathGridCustomizer CustomizerFor(Pawn pawn)
		{
			if (!RM_SwimWater.On || pawn == null || !pawn.Spawned || pawn.Flying)
			{
				return null;
			}
			RM_SwimProfile pr = RM_Swim.ProfileOf(pawn);
			int offset = RM_SwimMath.PlanOffset(pr.cls, pawn.RaceProps.Animal, RM_SwimSettings.animalsAvoidDeepWater, RM_SwimSettings.animalAvoidCost);
			if (offset == 0)
			{
				return null;
			}
			MapGrids g = For(pawn.Map);
			if (g.deepCount == 0)
			{
				return null;
			}
			return offset >= RM_SwimMath.Blocked ? g.block : g.avoid;
		}

		/// <summary>A pit grid and a swim grid on one request: summed per cell, saturating at blocked.</summary>
		public static PathRequest.IPathGridCustomizer Combine(Map map, PathRequest.IPathGridCustomizer a, PathRequest.IPathGridCustomizer b)
		{
			if (a == null)
			{
				return b;
			}
			if (b == null)
			{
				return a;
			}
			MapGrids g = For(map);
			if (g.combined.TryGetValue((a, b), out Grid done))
			{
				return done;
			}
			NativeArray<ushort> x = a.GetOffsetGrid(), y = b.GetOffsetGrid();
			int n = map.cellIndices.NumGridCells;
			var c = new NativeArray<ushort>(n, Allocator.Persistent, NativeArrayOptions.ClearMemory);
			for (int i = 0; i < n; i++)
			{
				int s = (x.IsCreated && i < x.Length ? x[i] : 0) + (y.IsCreated && i < y.Length ? y[i] : 0);
				c[i] = (ushort)(s >= RM_SwimMath.Blocked ? RM_SwimMath.Blocked : s);
			}
			var grid = new Grid { cells = c };
			if (g.combined.Count > 8)
			{
				int now = Find.TickManager?.TicksGame ?? 0;
				foreach (Grid old in g.combined.Values)
				{
					Retire(g, old, now);
				}
				g.combined.Clear();
			}
			g.combined[(a, b)] = grid;
			return grid;
		}

		public static void PruneDeadMaps()
		{
			List<Map> dead = null;
			foreach (Map m in grids.Keys)
			{
				if (Find.Maps == null || !Find.Maps.Contains(m))
				{
					(dead ?? (dead = new List<Map>())).Add(m);
				}
			}
			if (dead == null)
			{
				return;
			}
			foreach (Map m in dead)
			{
				Free(grids[m]);
				grids.Remove(m);
			}
		}

		/// <summary>RAIN_REVIEW_FIX_SLUICES_AND_OVERFILL (MED6): a disposed map's grids are freed now, not when another map
		/// next asks for grids (PruneDeadMaps stays the backup). Called after Map.Dispose, whose pathFinder.Dispose has
		/// completed every scheduled job that could still read a handed-out grid.</summary>
		public static void Forget(Map map)
		{
			if (map != null && grids.TryGetValue(map, out MapGrids g))
			{
				Free(g);
				grids.Remove(map);
			}
		}

		private static void Free(MapGrids g)
		{
			g.block?.cells.Dispose();
			g.avoid?.cells.Dispose();
			foreach (Grid cg in g.combined.Values)
			{
				cg.cells.Dispose();
			}
			foreach ((Grid grid, int _) in g.retired)
			{
				grid.cells.Dispose();
			}
		}
	}

	/// <summary>RAIN_REVIEW_FIX_SLUICES_AND_OVERFILL (MED6): a removed (or, leaving to the menu, every) map frees its swim grids
	/// once disposed. A postfix: Map.Dispose has run pathFinder.Dispose, so no path job still reads them.</summary>
	[HarmonyPatch(typeof(Map), nameof(Map.Dispose))]
	[RimMandrake.Shared.PatchFeature("Swimming in deep water")]
	public static class RM_Patch_Map_Dispose_SwimGrids
	{
		[HarmonyPostfix]
		public static void Postfix(Map __instance)
		{
			RM_SwimPathing.Forget(__instance);
		}
	}

	/// <summary>The passable deep band: a swim square answers the swim cost (or the creature's own waterCellCost override)
	/// instead of 10000, still closed by an impassable thing or (for the fence-blocked grid) a fence on it.</summary>
	[HarmonyPatch(typeof(PathGrid), nameof(PathGrid.CalculatedCostAt))]
	[RimMandrake.Shared.PatchFeature("Swimming in deep water", typeof(RM_SwimSettings), "deepSwimEnabled")]
	public static class RM_Patch_PathGrid_SwimCost
	{
		[HarmonyPostfix]
		public static void Postfix(PathGrid __instance, IntVec3 c, int? baseCostOverride, ref int __result)
		{
			if (__result < RM_SwimMath.Blocked || !RM_SwimWater.On)
			{
				return;
			}
			Map map = __instance.map;
			if (map == null || !RM_SwimWater.IsSwimTerrain(map.terrainGrid.TerrainAt(c)))
			{
				return;
			}
			int cost = baseCostOverride ?? RM_SwimSettings.swimPathCost;
			List<Thing> list = map.thingGrid.ThingsListAt(c);
			for (int i = 0; i < list.Count; i++)
			{
				ThingDef d = list[i].def;
				if (d.passability == Traversability.Impassable)
				{
					return;
				}
				if (!__instance.def.fencePassable && d.building != null && d.building.isFence)
				{
					return;
				}
				if (d.pathCost > cost)
				{
					cost = d.pathCost;
				}
			}
			__result = cost;
		}
	}

	/// <summary>Swim speed: the creature's own factor (Moving, load) on a swim square.</summary>
	[HarmonyPatch(typeof(Pawn_PathFollower), "CostToMoveIntoCell", new[] { typeof(Pawn), typeof(IntVec3) })]
	[RimMandrake.Shared.PatchFeature("Swimming in deep water", typeof(RM_SwimSettings), "deepSwimEnabled")]
	public static class RM_Patch_PathFollower_SwimSpeed
	{
		[HarmonyPostfix]
		public static void Postfix(Pawn pawn, IntVec3 c, ref float __result)
		{
			if (!RM_SwimWater.On || pawn == null || pawn.Flying || pawn.Map == null || !RM_SwimWater.IsDeepSwimCell(pawn.Map, c))
			{
				return;
			}
			float f = RM_Swim.ProfileOf(pawn).costFactor;
			if (f > 0f && f != 1f)
			{
				__result = Mathf.Clamp(__result * f, 1f, 1200f);
			}
		}
	}

	/// <summary>A terrain change that opens or closes a swim square re-cuts the swim offset grids.</summary>
	[HarmonyPatch(typeof(TerrainGrid), "DoTerrainChangedEffects")]
	[RimMandrake.Shared.PatchFeature("Swimming in deep water", typeof(RM_SwimSettings), "deepSwimEnabled")]
	public static class RM_Patch_TerrainGrid_SwimVersion
	{
		[HarmonyPostfix]
		public static void Postfix(IntVec3 c, TerrainDef oldTerr, TerrainDef newTerr, Map ___map)
		{
			if (RM_SwimWater.IsSwimTerrain(oldTerr) != RM_SwimWater.IsSwimTerrain(newTerr))
			{
				// SWIMGRID_FULL_SHRINK_FILL_FLIP_BUMPS: name the square (the grid patches it) instead of an unnamed bump (a full
				// re-read of every square on the map, ~1 ms live, once per dug-water band flip into or out of swim depth)
				if (___map != null && c.InBounds(___map))
				{
					RM_SwimPathing.BumpCell(___map, ___map.cellIndices.CellToIndex(c));
				}
				else
				{
					RM_SwimPathing.Bump(___map);
				}
			}
		}
	}

	/// <summary>A non-swimmer cannot reach a destination that needs standing in deep water (a square with no dry square beside
	/// it for a touch). Crossing is closed by its offset grid; this keeps work givers from offering it a lake square.</summary>
	[HarmonyPatch(typeof(Reachability), nameof(Reachability.CanReach),
		new[] { typeof(IntVec3), typeof(LocalTargetInfo), typeof(PathEndMode), typeof(TraverseParms) })]
	[RimMandrake.Shared.PatchFeature("Swimming in deep water", typeof(RM_SwimSettings), "deepSwimEnabled")]
	public static class RM_Patch_Reachability_NonSwimmer
	{
		[HarmonyPostfix]
		public static void Postfix(LocalTargetInfo dest, PathEndMode peMode, TraverseParms traverseParams, ref bool __result, Map ___map)
		{
			if (!__result || !RM_SwimWater.On)
			{
				return;
			}
			Pawn p = traverseParams.pawn;
			if (p == null || p.Flying || !dest.IsValid || !RM_SwimWater.IsDeepSwimCell(___map, dest.Cell))
			{
				return;
			}
			if (peMode != PathEndMode.OnCell && peMode != PathEndMode.None)
			{
				foreach (IntVec3 n in GenAdj.CellsAdjacent8Way(dest.Cell, Rot4.North, IntVec2.One))
				{
					if (n.InBounds(___map) && n.Standable(___map) && !RM_SwimWater.IsDeepSwimCell(___map, n))
					{
						return;
					}
				}
			}
			if (RM_Swim.ProfileOf(p).cls == RM_SwimMath.SwimClass.None)
			{
				__result = false;
			}
		}
	}

	/// <summary>Things sink: no item is placed on a swim square.</summary>
	[HarmonyPatch(typeof(GenSpawn), nameof(GenSpawn.CanSpawnAt))]
	[RimMandrake.Shared.PatchFeature("Swimming in deep water", typeof(RM_SwimSettings), "deepSwimEnabled")]
	public static class RM_Patch_GenSpawn_NoItemsInDeepWater
	{
		[HarmonyPostfix]
		public static void Postfix(ThingDef thingDef, IntVec3 c, Map map, ref bool __result)
		{
			if (__result && thingDef != null && thingDef.category == ThingCategory.Item && RM_SwimWater.IsDeepSwimCell(map, c))
			{
				__result = false;
			}
		}
	}

	/// <summary>Drop pods never aim at a swim square.</summary>
	[HarmonyPatch(typeof(DropCellFinder), nameof(DropCellFinder.IsGoodDropSpot))]
	[RimMandrake.Shared.PatchFeature("Swimming in deep water", typeof(RM_SwimSettings), "deepSwimEnabled")]
	public static class RM_Patch_DropCellFinder_NotInDeepWater
	{
		[HarmonyPostfix]
		public static void Postfix(IntVec3 c, Map map, ref bool __result)
		{
			if (__result && RM_SwimWater.IsDeepSwimCell(map, c))
			{
				__result = false;
			}
		}
	}

	/// <summary>The swim pose for anyone standing in water over its head, drafted or on any job (RM_SwimMath.SwimPose; the
	/// same rule as RM_Swim.Tick's exhaustion). Vanilla reads Pawn.Swimming for the head-only body, the skipped shadow and
	/// the ripples. Pawn.WaterCellCost also reads it (1 while swimming: vanilla's joy-swim speed); that read is fenced off
	/// (<see cref="RM_Patch_Pawn_WaterCellCost_SwimFence"/>) so the pose never changes a path cost: swim speed stays ours
	/// (RM_Patch_PathFollower_SwimSpeed).</summary>
	[HarmonyPatch(typeof(Pawn), nameof(Pawn.Swimming), MethodType.Getter)]
	[RimMandrake.Shared.PatchFeature("Swimming in deep water", typeof(RM_SwimSettings), "deepSwimEnabled")]
	public static class RM_Patch_Pawn_SwimPose
	{
		[System.ThreadStatic] internal static bool inWaterCost;

		[HarmonyPostfix]
		public static void Postfix(Pawn __instance, ref bool __result)
		{
			if (__result || inWaterCost || __instance == null || !__instance.Spawned)
			{
				return;
			}
			__result = SwimsAt(__instance, __instance.Position);
		}

		/// <summary>Would <paramref name="pawn"/> float, head-only, at cell <paramref name="c"/> of its map? Also read by the pit
		/// sink (RM_PitDepthDraw): a floating pawn is drawn at the water's surface, not on the pit floor.</summary>
		public static bool SwimsAt(Pawn pawn, IntVec3 c)
		{
			if (!RM_SwimWater.On || pawn == null || pawn.Map == null || pawn.Flying || !c.InBounds(pawn.Map))
			{
				return false;
			}
			Map map = pawn.Map;
			TerrainDef t = map.terrainGrid.TerrainAt(c);
			if (t == null || !t.IsWater)
			{
				return false;   // the common case: dry ground (every wet dug square carries a water terrain of the ladder)
			}
			RM_MapComponent_Excavation ex = RM_SuperdeepTrap.EngineOf(map);
			if (RM_SwimWater.WadeableNaturalFooting(t, ex != null && ex.IsExcavated(c)))
			{
				return false;
			}
			bool deck = Pits.RM_PitCoverUtility.IsCovered(map, c) && !Pits.RM_SuspensionUnderpass.InFloorBand(pawn);
			return RM_SwimMath.SwimPose(false, true, false, deck, RM_SwimWater.WaterMetresAt(map, ex, c),
				RM_SwimWater.LiquidSwimmableAt(map, ex, c), RM_Drowning.HeightOf(pawn), RM_Drowning.Lying(pawn),
				RimMandrakeFlowWorksSettings.pitDrowningHeadFraction);
		}
	}

	/// <summary>Pawn.WaterCellCost reads Pawn.Swimming; while it does, the swim pose is vanilla's alone.</summary>
	[HarmonyPatch(typeof(Pawn), nameof(Pawn.WaterCellCost), MethodType.Getter)]
	[RimMandrake.Shared.PatchFeature("Swimming in deep water", typeof(RM_SwimSettings), "deepSwimEnabled")]
	public static class RM_Patch_Pawn_WaterCellCost_SwimFence
	{
		[HarmonyPrefix]
		public static void Prefix(out bool __state)
		{
			__state = RM_Patch_Pawn_SwimPose.inWaterCost;
			RM_Patch_Pawn_SwimPose.inWaterCost = true;
		}

		[HarmonyFinalizer]
		public static void Finalizer(bool __state)
		{
			RM_Patch_Pawn_SwimPose.inWaterCost = __state;
		}
	}
}
