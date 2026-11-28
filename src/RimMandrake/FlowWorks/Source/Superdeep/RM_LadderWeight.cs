using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;
using Verse.Sound;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH (owner 2026-11-28): a ladder breaks under a creature too heavy
	/// for it, with a crunch and a letter that names the creature. The Verse half; the rule is RM_LadderWeightMath (selftested).
	///
	/// Two seams, one rule (BreaksUnder): a pit ladder is climbed or descended in ONE path step (pit floor to lip), so the check
	/// sits where vanilla sets that step up (Pawn_PathFollower.SetupMoveIntoNextCell: the pawn is still on its own side); a
	/// ladder over a wall is climbed by JobDriver_RM_ClimbOverWall, checked as its climb toil starts. Pathing still treats the
	/// ladder as usable, so a heavy raider can break his raid's own ladder and strand his raid in a pit. The wooden and the
	/// portable ladder have the one limit; the steel ladder never breaks from weight (owner 2026-11-28). No biome in it: it
	/// works wherever a ladder stands.
	/// </summary>
	public static class RM_LadderWeight
	{
		/// <summary>Ladders broken this session (a proof read).</summary>
		public static int BrokenTotal;

		/// <summary>The last break, "pawn ladderDef x,z kg" (a proof read).</summary>
		public static string LastBreak = "";

		private static bool On => RM_LadderParitySettings.ladderWeightLimitOn;

		/// <summary>Worn gear, weapons and inventory (vanilla's own sum).</summary>
		public static float GearKg(Pawn p)
		{
			return p.inventory?.innerContainer == null ? MassUtility.GearMass(p) : MassUtility.GearAndInventoryMass(p);
		}

		/// <summary>The body alone: the pawn's Mass stat (body size, missing parts, bionics, gear and inventory), less the gear.
		/// Fresh (cacheStaleAfterTicks 1): gear put on this tick counts.</summary>
		public static float BodyKg(Pawn p)
		{
			return p.GetStatValue(StatDefOf.Mass, true, 1) - GearKg(p);
		}

		/// <summary>The thing in the pawn's hands (a hauled stack, a carried pawn), all of it.</summary>
		public static float CarriedKg(Pawn p)
		{
			Thing t = p.carryTracker?.CarriedThing;
			return t == null ? 0f : t.stackCount * t.GetStatValue(StatDefOf.Mass);
		}

		public static float ClimberKg(Pawn p)
		{
			return RM_LadderWeightMath.ClimberKg(BodyKg(p), GearKg(p), CarriedKg(p), RM_LadderParitySettings.ladderWeightCountsCarried);
		}

		/// <summary>Too heavy for any ladder right now (the setting on).</summary>
		public static bool TooHeavy(Pawn p)
		{
			return p != null && RM_LadderWeightMath.Breaks(On, RM_LadderParitySettings.ladderWeightLimitKg, ClimberKg(p));
		}

		/// <summary>RM_LadderParity.ClimbEligible's second half: a creature too big or armless to climb a ladder still tries one
		/// when it is too heavy for it (the owner's elephant). The cached Mass stat: this sits under pathing.</summary>
		public static bool HeavyTries(Pawn p, int overrideClimbs)
		{
			if (p == null || !On || !RM_LadderParitySettings.ladderHeavyCreaturesTry)
			{
				return false;
			}
			float kg = p.GetStatValue(StatDefOf.Mass) + (RM_LadderParitySettings.ladderWeightCountsCarried ? CarriedKg(p) : 0f);
			return RM_LadderWeightMath.HeavyTries(true, RM_LadderParitySettings.ladderWeightLimitKg, kg, overrideClimbs);
		}

		/// <summary>The one rule at the attempt: breaks <paramref name="ladder"/> under <paramref name="pawn"/> when the pawn is
		/// too heavy (crunch, letter, the pawn stays where it started). True when it broke.</summary>
		public static bool BreaksUnder(Pawn pawn, Thing ladder)
		{
			if (pawn == null || ladder == null || !ladder.Spawned || ladder.Destroyed || !On
				|| !RM_LadderUtility.IsLadderDef(ladder.def) || pawn.Map != ladder.Map)
			{
				return false;
			}
			// the owner, 2026-11-28: "The Steel Ladder should NOT BREAK from weight. Period."
			if (!RM_LadderWeightMath.LadderCanBreak(ladder.def == RimMandrakeFlowWorks_DefOf.RM_LadderSteel))
			{
				return false;
			}
			Map map = ladder.Map;
			IntVec3 at = ladder.Position;
			var sink = new Sink(pawn, ladder, map, at);
			return RM_LadderWeightMath.TryBreak(true, RM_LadderParitySettings.ladderWeightLimitKg, BodyKg(pawn), GearKg(pawn),
				CarriedKg(pawn), RM_LadderParitySettings.ladderWeightCountsCarried, !at.Fogged(map), pawn.LabelShortCap,
				ladder.def.label, sink);
		}

		/// <summary>A broken ladder crunches as wood: only the wooden and the portable ladder break (the steel ladder never
		/// does, owner 2026-11-28). A base-game sound.</summary>
		private static SoundDef CrunchFor(Thing ladder)
		{
			return DefDatabase<SoundDef>.GetNamedSilentFail("BuildingDestroyed_Wood_Medium");
		}

		private sealed class Sink : RM_LadderWeightMath.IBreakSink
		{
			private readonly Pawn pawn;
			private readonly Thing ladder;
			private readonly Map map;
			private readonly IntVec3 at;

			public Sink(Pawn pawn, Thing ladder, Map map, IntVec3 at)
			{
				this.pawn = pawn;
				this.ladder = ladder;
				this.map = map;
				this.at = at;
			}

			public void KeepPawnOnItsSide()
			{
				// The step was only set up: the pawn still stands where it started. Drop the step and the path; it plans again
				// (no ladder now), as vanilla does for a door that will not open.
				if (pawn.pather != null && pawn.pather.Moving)
				{
					pawn.pather.ResetToCurrentPosition();
				}
			}

			public void PlayCrunch()
			{
				CrunchFor(ladder)?.PlayOneShot(new TargetInfo(at, map));
			}

			public void DestroyLadder()
			{
				string kg = ClimberKg(pawn).ToString("0");
				if (!ladder.Destroyed)
				{
					// KillFinalize: broken, not taken apart (leavings and filth as any destroyed building; the colony's own
					// ladder gets vanilla's rebuild blueprint when auto-rebuild is on)
					ladder.Destroy(DestroyMode.KillFinalize);
				}
				BrokenTotal++;
				LastBreak = pawn.ThingID + " " + ladder.def.defName + " " + at.x + "," + at.z + " " + kg;
			}

			public void SendLetter(string label, string text)
			{
				Find.LetterStack.ReceiveLetter(label, text, LetterDefOf.NeutralEvent, new LookTargets(pawn));
			}
		}
	}

	/// <summary>A pit ladder step starts here: vanilla has just consumed the next path node into nextCell and priced the step;
	/// the pawn still stands on its own side. A step across a depth difference by a ladder at either end (up or down) is a
	/// climb: the weight rule decides it.</summary>
	[HarmonyPatch(typeof(Pawn_PathFollower), "SetupMoveIntoNextCell")]
	[RimMandrake.Shared.PatchFeature("Ladders break under a climber too heavy for them", typeof(RM_LadderParitySettings), "ladderWeightLimitOn")]
	public static class RM_Patch_PathFollower_LadderWeight
	{
		[HarmonyPostfix]
		public static void Postfix(Pawn_PathFollower __instance, Pawn ___pawn)
		{
			Pawn pawn = ___pawn;
			if (!RM_LadderParitySettings.ladderWeightLimitOn || pawn == null || !pawn.Spawned || !__instance.Moving)
			{
				return;
			}
			IntVec3 from = pawn.Position, to = __instance.nextCell;
			if (!to.IsValid || to == from || from.x != to.x && from.z != to.z || !to.InBounds(pawn.Map))
			{
				return;
			}
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(pawn.Map);
			if (!RM_SuperdeepTrap.AnyHole(eng) || RM_PocketGrid.FreePitTraveller(pawn)
				|| RM_SuperdeepTrap.StepDepthAt(pawn.Map, eng, from) == RM_SuperdeepTrap.StepDepthAt(pawn.Map, eng, to))
			{
				return;
			}
			Thing ladder = RM_Patch_PitDepthDrawOffset.ClimbLadderOf(pawn.Map, from, to);
			if (ladder != null)
			{
				RM_LadderWeight.BreaksUnder(pawn, ladder);
			}
		}
	}
}
