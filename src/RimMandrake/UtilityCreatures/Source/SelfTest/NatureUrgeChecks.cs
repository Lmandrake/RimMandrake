using System;

namespace RimMandrake.UtilityCreatures.SelfTest
{
	/// <summary>
	/// T_NATURE_URGE_WAITS (bar feller_nature; judge look LOOK-UtilityCreatures-live_game-1-70c4e4): a loose feller
	/// staged two cells from eight trees felled none in two game days, because the rare-tick roll to act was spent on
	/// a tick when no tree stood within the 14-cell search radius (or the animal slept) and then thrown away. The urge
	/// to act is rolled at the C_RATE cadence and kept until the animal is awake with a target in reach.
	///
	/// Model: 2,000 two-day windows (480 rare ticks) for one animal, driven through the shipped
	/// RM_NatureKernel.StepUrge / ResolveUrge exactly as CompUtilityCreature.TryEvaluateNature drives them: it sleeps
	/// one block a day, and trees are in reach only in random stretches (about a third, and about a sixth, of the
	/// time). The same windows run through the judged flow (a roll that finds no target is lost) as the reference.
	/// Leaves out: real pathing and wander (sc_left_to_nature and the walk_nature look read those live).
	/// </summary>
	internal static class NatureUrgeChecks
	{
		private const int RareTicksPerWindow = 480;     // two game days
		private const int Windows = 2000;
		private const int ActBusyRareTicks = 2;         // ~450 ticks of own work per act (C_RATE)

		private struct WindowResult
		{
			public int Acts;
			public int Looks;
		}

		public static void Run()
		{
			var settings = RM_UtilitySettingsSnapshot.Defaults();
			float freq = settings.FellerNatureFrequency;

			Console.WriteLine("RANGE[urge]: " + Windows + " two-day windows per case; a sleep block each day; trees in reach in "
				+ "random stretches (~1/3 and ~1/6 of the time), always, and never; switch off. Judged flow (roll lost when "
				+ "no target) run on the same windows as reference.");

			// 1. Loose feller, trees in reach about a third of the time: at least one act in two days, nearly always.
			Measure(freq, 0.33, 20261210, out double keptThird, out double lostThird, out _, out _);
			Console.WriteLine("urge[reach~1/3]: P(>=1 act in 2 days) kept-urge=" + keptThird.ToString("0.0000")
				+ " judged-flow=" + lostThird.ToString("0.0000"));
			Program.Assert(keptThird >= 0.97, "a loose feller with trees in reach a third of the time acts in two days in only "
				+ keptThird.ToString("0.0000") + " of windows (needed >= 0.97)");

			// 2. Trees in reach about a sixth of the time: still acts in most windows.
			Measure(freq, 0.16, 20261211, out double keptSixth, out double lostSixth, out _, out _);
			Console.WriteLine("urge[reach~1/6]: P(>=1 act in 2 days) kept-urge=" + keptSixth.ToString("0.0000")
				+ " judged-flow=" + lostSixth.ToString("0.0000"));
			Program.Assert(keptSixth >= 0.90, "a loose feller with trees in reach a sixth of the time acts in two days in only "
				+ keptSixth.ToString("0.0000") + " of windows (needed >= 0.90)");

			// 3. Always in reach: the rate stays the C_RATE rate (never more acts than urges; ~2.86 a day by the MTB).
			Measure(freq, 1.0, 20261212, out _, out _, out double actsPerDayAlways, out _);
			Console.WriteLine("urge[always]: mean acts per day=" + actsPerDayAlways.ToString("0.000"));
			Program.Assert(actsPerDayAlways <= 3.3 && actsPerDayAlways >= 1.5,
				"with a target always in reach the act rate left the C_RATE band: " + actsPerDayAlways.ToString("0.000") + " a day");
			double share = actsPerDayAlways * 450.0 / RM_NatureKernel.TicksPerDay;
			Program.Assert(share < 0.10, "time share of own work at the kept-urge rate: " + share.ToString("0.0000"));

			// 4. Never in reach (a pen on tiles, a feller away from trees): no act ever, and a bounded number of looks.
			Measure(freq, 0.0, 20261213, out double keptNever, out _, out _, out double looksPerDayNever);
			Console.WriteLine("urge[never]: P(>=1 act)=" + keptNever.ToString("0.0000") + " looks per day=" + looksPerDayNever.ToString("0.0"));
			Program.Assert(keptNever == 0.0, "an animal with no target in reach acted");
			Program.Assert(looksPerDayNever <= RM_NatureKernel.RareTicksPerDay / RM_NatureKernel.UrgeRecheckRareTicks + 1.0,
				"a standing urge looks for a target more often than once per " + RM_NatureKernel.UrgeRecheckRareTicks
				+ " rare ticks: " + looksPerDayNever.ToString("0.0") + " a day");

			// 5. Switch off: no urge forms, no look, and a standing urge is dropped.
			var u = new RM_NatureUrge { Wanting = true };
			bool look = RM_NatureKernel.StepUrge(ref u, false, freq, true, 0.0);
			Program.Assert(!look && !u.Wanting, "nature switched off still looked for a target or kept its urge");

			// 6. Asleep: the urge forms and waits; it is acted on at the first able tick, not re-rolled.
			u = default;
			look = RM_NatureKernel.StepUrge(ref u, true, freq, false, 0.0);
			Program.Assert(!look && u.Wanting, "a roll while asleep was not kept as a standing urge");
			look = RM_NatureKernel.StepUrge(ref u, true, freq, true, 0.999999);
			Program.Assert(look, "a standing urge did not look for a target at the first able tick (it needed a new roll)");
			RM_NatureKernel.ResolveUrge(ref u, true);
			Program.Assert(!u.Wanting, "an act did not end the urge");
		}

		/// <summary>One case over the windows: kept-urge flow (shipped kernel) and judged flow (roll lost without a target).</summary>
		private static void Measure(float freq, double reachShare, int seed, out double pKept, out double pLost,
			out double actsPerDay, out double looksPerDay)
		{
			var rng = new Random(seed);
			int keptHit = 0, lostHit = 0;
			long acts = 0, looks = 0;
			double chance = RM_NatureKernel.RareTickChance(true, freq);
			for (int w = 0; w < Windows; w++)
			{
				bool[] awake = SleepMask(rng);
				bool[] reach = ReachMask(rng, reachShare);
				double[] rolls = new double[RareTicksPerWindow];
				for (int t = 0; t < RareTicksPerWindow; t++) rolls[t] = rng.NextDouble();

				WindowResult kept = KeptFlow(freq, awake, reach, rolls);
				if (kept.Acts > 0) keptHit++;
				acts += kept.Acts;
				looks += kept.Looks;
				if (LostFlow(chance, awake, reach, rolls) > 0) lostHit++;
			}
			pKept = keptHit / (double)Windows;
			pLost = lostHit / (double)Windows;
			actsPerDay = acts / (Windows * 2.0);
			looksPerDay = looks / (Windows * 2.0);
		}

		private static WindowResult KeptFlow(float freq, bool[] awake, bool[] reach, double[] rolls)
		{
			var res = new WindowResult();
			var urge = default(RM_NatureUrge);
			int busy = 0;
			for (int t = 0; t < RareTicksPerWindow; t++)
			{
				if (busy > 0) { busy--; continue; }   // running its own job: no new urge (TryEvaluateNature's busy gate)
				if (!RM_NatureKernel.StepUrge(ref urge, true, freq, awake[t], rolls[t]))
				{
					continue;
				}
				res.Looks++;
				bool found = reach[t];
				RM_NatureKernel.ResolveUrge(ref urge, found);
				if (found)
				{
					res.Acts++;
					busy = ActBusyRareTicks;
				}
			}
			return res;
		}

		/// <summary>The judged commit's flow: roll only when awake; a roll with no target in reach is lost.</summary>
		private static int LostFlow(double chance, bool[] awake, bool[] reach, double[] rolls)
		{
			int n = 0, busy = 0;
			for (int t = 0; t < RareTicksPerWindow; t++)
			{
				if (busy > 0) { busy--; continue; }
				if (!awake[t] || rolls[t] >= chance) continue;
				if (reach[t]) { n++; busy = ActBusyRareTicks; }
			}
			return n;
		}

		/// <summary>One sleep block a day of 70..90 rare ticks (about seven to nine hours), at a random hour.</summary>
		private static bool[] SleepMask(Random rng)
		{
			var awake = new bool[RareTicksPerWindow];
			for (int t = 0; t < awake.Length; t++) awake[t] = true;
			int perDay = (int)RM_NatureKernel.RareTicksPerDay;
			int start = rng.Next(perDay);
			for (int day = 0; day < 3; day++)
			{
				int len = 70 + rng.Next(21);
				for (int k = 0; k < len; k++)
				{
					int t = start + day * perDay + k - perDay;
					if (t >= 0 && t < awake.Length) awake[t] = false;
				}
			}
			return awake;
		}

		/// <summary>Trees in reach in random stretches (wandering in and out of the 14-cell radius), about `share` of the time.</summary>
		private static bool[] ReachMask(Random rng, double share)
		{
			var reach = new bool[RareTicksPerWindow];
			if (share <= 0.0) return reach;
			if (share >= 1.0)
			{
				for (int t = 0; t < reach.Length; t++) reach[t] = true;
				return reach;
			}
			int t0 = 0;
			bool inReach = rng.NextDouble() < share;
			while (t0 < reach.Length)
			{
				// Stretches of 8..32 rare ticks in reach (half an hour to two hours of wander), gaps sized to the share.
				int inLen = 8 + rng.Next(25);
				int len = inReach ? inLen : Math.Max(1, (int)(inLen * (1.0 - share) / share * (0.5 + rng.NextDouble())));
				for (int k = 0; k < len && t0 < reach.Length; k++, t0++) reach[t0] = inReach;
				inReach = !inReach;
			}
			return reach;
		}
	}
}
