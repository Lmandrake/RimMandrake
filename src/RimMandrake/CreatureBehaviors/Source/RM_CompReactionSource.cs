using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
	/// <summary>
	/// REACTION_MECHANISM_GENERALISE_1 step 1. The generalised trigger: same
	/// shape as RM_CompPlantAlarm (damage-or-public-trigger, a cooldown, a
	/// content-blind comp that names no species) but building a first-class
	/// RM_ReactionEvent with a SHARED budget and handing it to a pluggable
	/// propagation rule and then a pluggable response rule, instead of
	/// hardcoding "wake nearby responders to Manhunter" the way the shipped
	/// comp does.
	///
	/// RM_CompPlantAlarm stays a separate comp (live XML names it) but since
	/// step 4 it runs on the same event + RM_ReactionResponseRule_WakeResponders.
	///
	/// Consumers: RM_SkerrelGall (spawn), RM_Gallowroot (same-kind
	/// propagation + activate-self). Every trigger, propagation hop
	/// and response respects RM_ReactionSuppression (step 5).
	/// </summary>
	public class RM_CompReactionSource : ThingComp
	{
		private int lastTriggerTick = -999999;

		private RM_LastOutcomeLog outcome;

		/// <summary>CB-7: the last decision, readable by a test (null until the first one).</summary>
		public RM_LastOutcomeLog Outcome => outcome;

		private void Note(string code) { RM_LastOutcomeLog.Record(ref outcome, code); }

		// Tick this source last roused itself; -1 when it never has.
		private int lastRousedTick = -1;

		public override string CompInspectStringExtra() { return RM_PaneText.WithDevLine(PaneLine(), outcome); }

		// Only a creature that rouses itself has something to show; a building that opens has its own look.
		private string PaneLine()
		{
			Pawn pawn = RM_PaneText.ActivePawn(parent);
			if (pawn == null || !(Props.response is RM_ReactionResponseRule_ActivateSelf rule))
			{
				return null;
			}
			if (IsRoused(pawn, rule))
			{
				return "RM_Pane_ReactionSource_Roused".Translate();
			}
			if (!RM_CreatureBehaviorsSettings.reactionSourceSpawnEnabled)
			{
				return "RM_Pane_ReactionSource_Off".Translate();
			}
			bool rootedAgain = lastRousedTick >= 0 && Find.TickManager.TicksGame - lastRousedTick < Props.cooldownTicks;
			return rootedAgain ? "RM_Pane_ReactionSource_RootedAgain".Translate() : "RM_Pane_ReactionSource_Rooted".Translate();
		}

		private static bool IsRoused(Pawn pawn, RM_ReactionResponseRule_ActivateSelf rule)
		{
			return pawn.MentalStateDef != null && pawn.MentalStateDef == rule.mentalState;
		}

		private void Respond(RM_ReactionEvent evt)
		{
			Props.response?.Respond(evt, parent);
			if (parent is Pawn pawn && Props.response is RM_ReactionResponseRule_ActivateSelf rule && IsRoused(pawn, rule))
			{
				lastRousedTick = Find.TickManager.TicksGame;
			}
		}

		public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
		{
			if (!RM_CreatureBehaviorsSettings.reactionSourceSpawnEnabled)
			{
				yield break;
			}
			int budget = Mathf.RoundToInt(Props.eventBudget * Mathf.Max(0f, RM_CreatureBehaviorsSettings.reactionSourceBudgetMultiplier));
			string quiet = Props.cooldownTicks.ToStringTicksToPeriod();
			if (Props.propagation is RM_ReactionPropagationRule_SameKindWithinRadius near)
			{
				yield return RM_PaneText.Row(parent, "RM_Card_ReactionSource_Neighbors".Translate(), RM_PaneText.Cells(near.radius),
					"RM_Card_ReactionSource_NeighborsReport".Translate(budget), 0);
			}
			if (Props.response is RM_ReactionResponseRule_ActivateSelf)
			{
				yield return RM_PaneText.Row(parent, "RM_Card_ReactionSource_Settles".Translate(), quiet,
					"RM_Card_ReactionSource_SettlesReport".Translate(), 1);
			}
			if (Props.response is RM_ReactionResponseRule_SpawnPawns spawn && spawn.pawnKind != null)
			{
				yield return RM_PaneText.Row(parent, "RM_Card_ReactionSource_Opening".Translate(), "RM_Card_ReactionSource_OpeningValue".Translate(budget, spawn.pawnKind.GetLabelPlural()),
					"RM_Card_ReactionSource_OpeningReport".Translate(spawn.spawnRadius.ToString("0.#")), 1);
				yield return RM_PaneText.Row(parent, "RM_Card_ReactionSource_Quiet".Translate(), quiet,
					"RM_Card_ReactionSource_QuietReport".Translate(), 2);
			}
		}

		public RM_CompProperties_ReactionSource Props => (RM_CompProperties_ReactionSource)props;

		public override void PostPostApplyDamage(DamageInfo dinfo, float totalDamageDealt)
		{
			base.PostPostApplyDamage(dinfo, totalDamageDealt);
			TriggerReaction(dinfo.Instigator as Pawn);
		}

		/// <summary>
		/// Public so a harvest hook (RM_Plant_FalseFruit's own
		/// PlantCollected-style override, or a future gall equivalent) can ring
		/// this without a damage event, same as RM_CompPlantAlarm.TriggerAlarm.
		/// </summary>
		public void TriggerReaction(Pawn instigator)
		{
			if (!RM_CreatureBehaviorsSettings.reactionSourceSpawnEnabled)
			{
				Note("off");
				return; // mod option: reaction-source spawning disabled
			}

			if (!parent.Spawned)
			{
				return;
			}

			Map map = parent.Map;
			if (map == null)
			{
				return;
			}

			if (RM_ReactionSuppression.IsSuppressed(map, parent.Position))
			{
				Note("suppressed");
				return; // step 5: a source standing in suppression does not ring
			}

			int now = Find.TickManager.TicksGame;
			if (now - lastTriggerTick < Props.cooldownTicks)
			{
				Note("cooldown");
				return;
			}
			lastTriggerTick = now;

			float mult = Mathf.Max(0f, RM_CreatureBehaviorsSettings.reactionSourceBudgetMultiplier);
			int budget = Mathf.RoundToInt(Props.eventBudget * mult);
			if (budget <= 0)
			{
				Note("budget_zero");
				return; // the player has turned this all the way down
			}

			RM_ReactionEvent evt = new RM_ReactionEvent(
				parent, map, parent.Position, Props.tag, instigator, budget);

			// Mark the origin itself activated before propagating: a
			// same-kind-within-radius rule (REACTION_MECHANISM_GENERALISE_1
			// step 2) recurses outward from each neighbour it wakes, and a
			// dense enough cluster can find its way back to the origin from
			// the far side. Without this the origin could be handed a
			// second Respond() call from its own propagation, silently
			// double-spending the event's shared budget on itself.
			evt.TryMarkActivated(parent);
			Note("rang");

			// CB-1 (CREATURE_ALARM_ORIGIN_SHARE_1): the disturbed source answers
			// first, so neighbours it wakes cannot spend the shared budget
			// before the origin's own response has taken its share.
			if (RM_CreatureBehaviorsSettings.alarmOriginRespondsFirst)
			{
				Respond(evt);
				(Props.propagation ?? RM_ReactionPropagationRule_None.Instance).Propagate(evt, parent);
				return;
			}

			(Props.propagation ?? RM_ReactionPropagationRule_None.Instance).Propagate(evt, parent);

			Respond(evt);
		}

		/// <summary>
		/// REACTION_MECHANISM_GENERALISE_1 step 2. Called by a propagation
		/// rule (never by a trigger directly) to wake THIS source as part of
		/// an event some other source already started — using the SAME
		/// shared event, never a fresh one with its own full budget. That is
		/// the difference between this and TriggerReaction: TriggerReaction
		/// mints a brand-new event with a brand-new budget (right for an
		/// independent disturbance), while this spends only what the caller
		/// already drew from the event it was handed (right for "my
		/// neighbour just woke and so do I").
		///
		/// Still respects this source's own cooldown and the mod's on/off
		/// switch — a source mid-cooldown from its own recent trigger does
		/// not re-fire just because a neighbour propagated into it — and
		/// still cascades its own propagation/response in turn, which is
		/// what lets a same-kind-within-radius rule actually spread the
		/// swarm outward hop by hop rather than reaching only the first
		/// source's own radius.
		/// </summary>
		/// <returns>true if this source actually activated (false: already handled this event, on cooldown, spawning disabled, or unspawned).</returns>
		public bool TryActivateFromPropagation(RM_ReactionEvent evt)
		{
			if (!RM_CreatureBehaviorsSettings.reactionSourceSpawnEnabled)
			{
				return false;
			}

			if (!parent.Spawned || parent.Map != evt.Map)
			{
				return false;
			}

			if (!evt.TryMarkActivated(parent))
			{
				return false; // this event already reached this source by another path
			}

			int now = Find.TickManager.TicksGame;
			if (now - lastTriggerTick < Props.cooldownTicks)
			{
				Note("propagation_cooldown");
				return false;
			}
			lastTriggerTick = now;
			Note("propagated_in");

			(Props.propagation ?? RM_ReactionPropagationRule_None.Instance).Propagate(evt, parent);

			Respond(evt);

			return true;
		}

		/// <summary>True if `evt` already reached this source — a propagation rule asks before spending budget on it.</summary>
		public bool HasHandled(RM_ReactionEvent evt)
		{
			return evt.HasActivated(parent);
		}

		public override void PostExposeData()
		{
			base.PostExposeData();
			Scribe_Values.Look(ref lastTriggerTick, "rmReactionSourceLastTriggerTick", -999999);
			Scribe_Values.Look(ref lastRousedTick, "rmReactionSourceLastRousedTick", -1);
			Scribe_Deep.Look(ref outcome, "lastOutcome");
		}
	}
}
