using System;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH — the owner, 2026-11-28: <i>"To help avoid absurdities
	/// ladders should have max weight supported. Any creature attempting to use a ladder above this weight destroys the ladder
	/// with a letter and a crunching noise. This should include gaunt humanoids in heavy armor and gear as well as your elephant
	/// example."</i>
	///
	/// The pure half (no Verse; selftested in SelfTest/LadderWeightChecks.cs). The Verse half is RM_LadderWeight.cs.
	///
	/// The climber's weight is its body, its worn gear and weapons, and its inventory: the game's own Mass stat of the pawn
	/// (StatPart_GearAndInventoryMass already adds the gear and inventory to the body). A thing carried in the hands counts only
	/// with the "counts what it carries" setting on (default off): a rescuer carrying a downed colonist weighs about 121 kg, and
	/// a colonist hauling a 25 kg rock chunk out of a dig weighs more than a soldier in cataphract armor (93 against 81 kg), so
	/// with the hands counted no single limit lets the rescue and the dig go on and still breaks a ladder under heavy armor.
	///
	/// The default limit, retuned by the owner, 2026-11-28 about 12:45 PM PST: <i>"an armored human should not break it; an
	/// armored GIANT human should. Set the weight limit above any normal sized human in battle gear, or a human carrying a
	/// stone."</i> and <i>"The Steel Ladder should NOT BREAK from weight. Period. The wooden ladder should break at the limits
	/// I specified: a giant human. Armored normal men or a man carrying a stone should not break it."</i>
	/// From the 1.6 defs (a pawn is 60 kg x its body size): the heaviest normal-sized soldier, cataphract armor and helmet with
	/// a rifle, is 81.25 kg (marine 77.75); an ordinary colonist with a flak vest and a rifle who hauls a 25 kg stone chunk is
	/// 93.25 kg with the hands counted. 95 kg holds all of them. A human of body size 1.25 in cataphract armor is 96.25 kg and
	/// breaks the ladder. An elephant or thrumbo is 240 kg, a muffalo 144 kg; a husky 52 kg, a human child 21 kg.
	/// The steel ladder never breaks from weight (LadderCanBreak); the wooden and the portable ladder have the one limit.
	/// </summary>
	public static class RM_LadderWeightMath
	{
		/// <summary>The most a wooden or portable ladder holds, in kg (Mod Setting). The steel ladder has no limit.</summary>
		public const float DefaultLimitKg = 95f;

		/// <summary>The Mod Setting slider's range.</summary>
		public const float MinLimitKg = 30f;
		public const float MaxLimitKg = 400f;

		public const string LetterLabel = "Ladder broken";

		/// <summary>What the live game does when a ladder breaks: one call each (RM_LadderWeight's sink).</summary>
		public interface IBreakSink
		{
			void DestroyLadder();
			void KeepPawnOnItsSide();
			void PlayCrunch();
			void SendLetter(string label, string text);
		}

		/// <summary>The climber's weight: body + gear and inventory, + the thing in the hands when <paramref name="countCarried"/>.
		/// A negative reading counts as nothing.</summary>
		public static float ClimberKg(float bodyKg, float gearKg, float carriedKg, bool countCarried)
		{
			return Math.Max(0f, bodyKg) + Math.Max(0f, gearKg) + (countCarried ? Math.Max(0f, carriedKg) : 0f);
		}

		/// <summary>Does this climber break the ladder? At the limit it holds; over it, it breaks. Off: never.</summary>
		public static bool Breaks(bool on, float limitKg, float climberKg)
		{
			return on && climberKg > limitKg;
		}

		/// <summary>Can this ladder break from weight at all? The steel ladder never does (the owner, 2026-11-28: "The Steel
		/// Ladder should NOT BREAK from weight. Period."); the wooden and the portable ladder can.</summary>
		public static bool LadderCanBreak(bool steelLadder)
		{
			return !steelLadder;
		}

		/// <summary>A creature that could not climb a ladder by its body (too big, no arms) still TRIES one when it is too heavy
		/// for it, so the attempt breaks the ladder: the owner's elephant. A per-creature "never climbs" judgment
		/// (<paramref name="overrideClimbs"/> 0) stands.</summary>
		public static bool HeavyTries(bool on, float limitKg, float massKg, int overrideClimbs)
		{
			return on && overrideClimbs != 0 && massKg > limitKg;
		}

		public static string LetterText(string who, string ladderLabel, float climberKg, float limitKg)
		{
			return who + " was too heavy for the " + ladderLabel + " and broke it (" + Math.Round(climberKg) + " kg on a ladder that holds "
				+ Math.Round(limitKg) + " kg). " + who + " is still on the side where the climb began.";
		}

		/// <summary>The attempt: when the climber breaks the ladder, destroy it, keep the pawn where it started, play one crunch,
		/// and send one letter when the ladder can be seen (<paramref name="letterVisible"/>: not under fog). True when it broke.</summary>
		public static bool TryBreak(bool on, float limitKg, float bodyKg, float gearKg, float carriedKg, bool countCarried,
			bool letterVisible, string who, string ladderLabel, IBreakSink sink)
		{
			float kg = ClimberKg(bodyKg, gearKg, carriedKg, countCarried);
			if (!Breaks(on, limitKg, kg) || sink == null)
			{
				return false;
			}
			sink.KeepPawnOnItsSide();
			sink.PlayCrunch();
			sink.DestroyLadder();
			if (letterVisible)
			{
				sink.SendLetter(LetterLabel, LetterText(who, ladderLabel, kg, limitKg));
			}
			return true;
		}
	}
}
