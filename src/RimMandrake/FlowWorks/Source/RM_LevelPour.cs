using System;
using System.Collections.Generic;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// Where poured or displaced DECILITRES go in exact-level water (PUMP_CANAL_FEED_FIX_ONE_NOTCH_ONLY,
	/// HOSE_LEFTOVER_FIX_NO_VANISHING_LITRES, CANAL_FILLIN_FIX_SHEET_WATER_DESTROYED). Owner: <i>"conservation of mass is true
	/// everywhere"</i>; filling in <i>"does not destroy liquid if there's a place for it to go"</i>.
	///
	/// Under P3 a canal holds a sheet (a part-notch), so no square of it has a WHOLE notch of room; every whole-notch writer
	/// (pump outflow, pour, hose drain, fill-in displacement) was refused or destroyed the water. Water poured into one square
	/// of a canal spreads over the squares it joins (the pulse then lays it level), so a writer asks this walk instead:
	/// the start square first, then the dug squares reached through it, nearest first (breadth-first, cardinal order N E S W),
	/// each up to its room in dL. Verse-free: the SelfTest compiles this file and the oracle differential
	/// (selftest_flowworks_kernel_oracle.py, mode "exactops") checks it against northstar/level_water.py's <c>spread</c>.
	/// </summary>
	public static class RM_LevelPour
	{
		/// <summary>The squares a POUR walks before it calls the canal full (a pump asks every cycle; displacement walks the map).</summary>
		public const int PourWalkCap = 1024;

		/// <summary>Walks capped at this many squares reuse <see cref="seenScratch"/> and <see cref="queueScratch"/>.</summary>
		public const int ScratchCap = 4096;

		[ThreadStatic] private static HashSet<int> seenScratch;
		[ThreadStatic] private static Queue<int> queueScratch;

		/// <summary>
		/// Plan up to <paramref name="dl"/> decilitres from <paramref name="start"/>. <paramref name="creditStart"/>: the start
		/// square takes water itself (a pour) or only conducts (a fill-in's own square). <paramref name="neighbour"/>(i, dir)
		/// is the cardinal neighbour (dir 0..3 = N E S W) or -1; <paramref name="enter"/>(i) says the walk may step onto i;
		/// <paramref name="isSource"/>(i) marks a pond square, collected into <paramref name="sources"/> (nearest first, never
		/// expanded through, never credited here); <paramref name="room"/>(i) is i's room in dL (0 = takes nothing but still
		/// conducts). Read-only: fills <paramref name="credits"/> (square, dL) and returns the dL placed.
		/// </summary>
		public static long Spread(int start, long dl, bool creditStart, Func<int, int, int> neighbour, Func<int, bool> enter,
			Func<int, bool> isSource, Func<int, long> room, int cap, List<KeyValuePair<int, long>> credits, List<int> sources,
			Func<int, int, bool> stepSealed = null)
		{
			credits?.Clear();
			sources?.Clear();
			if (dl <= 0 || start < 0)
			{
				return 0;
			}
			long remaining = dl;
			// LEVELLING_TICK_DIAGNOSE_DRY_GC_SPIKE: a capped walk (a pour, a levelling room probe: 2 per link per pump cycle)
			// reuses one set and queue instead of allocating them per call (live: 2.3 MB per levelling cycle, a GC magnet). An
			// uncapped walk (displacement over the map) still allocates its own, so no huge set stays alive.
			bool reuse = cap <= ScratchCap;
			HashSet<int> seen = reuse ? (seenScratch ?? (seenScratch = new HashSet<int>())) : new HashSet<int>();
			Queue<int> queue = reuse ? (queueScratch ?? (queueScratch = new Queue<int>())) : new Queue<int>();
			seen.Clear();
			queue.Clear();
			seen.Add(start);
			queue.Enqueue(start);
			int walked = 0;
			while (queue.Count > 0 && remaining > 0 && walked < cap)
			{
				int c = queue.Dequeue();
				walked++;
				if (c != start || creditStart)
				{
					if (c != start && isSource != null && isSource(c))
					{
						sources?.Add(c);
						continue;
					}
					long r = room(c);
					if (r > 0)
					{
						long take = r < remaining ? r : remaining;
						credits?.Add(new KeyValuePair<int, long>(c, take));
						remaining -= take;
					}
				}
				for (int d = 0; d < 4; d++)
				{
					int n = neighbour(c, d);
					// RIMMANDRAKE_SEAL_SLUICE_AT_ITS_PANEL_NOT_ITS_SQUARE: a shut sluice's panel seals one edge (stepSealed(c, d))
					if (n < 0 || seen.Contains(n) || (stepSealed != null && stepSealed(c, d)))
					{
						continue;
					}
					if (enter(n))
					{
						seen.Add(n);
						queue.Enqueue(n);
					}
				}
			}
			return dl - remaining;
		}

		/// <summary>The water a square keeps when its hole is raised from <paramref name="depth"/> to <paramref name="newDepth"/>
		/// notches (0 = filled to the surface, or back to a pond bed: it keeps nothing). Water above the new floor's brim is
		/// displaced; a sheet under the new brim simply sits higher (no loss, nothing moves).</summary>
		public static long KeptOnFillIn(long water, int newDepth, bool toSurface)
		{
			if (toSurface || newDepth <= 0 || water <= 0)
			{
				return 0;
			}
			long brim = newDepth * (long)RM_LevelSolve.U;
			return water < brim ? water : brim;
		}

		/// <summary>HOSE_LEFTOVER_FIX_FULL_CANAL_LOSS (live day 3, S3.c: 975 L of hose leftover left the world when the
		/// destination canal was full and the intake pond lay past the 6.9-square search): the conserving last leg. Every
		/// water home of the liquid's kind on the map (a dug square, a pond body) is offered the rest, nearest first (squared
		/// distance, ties in the given order); take(i, want) places what that home takes now and returns it (a pour into one
		/// canal square spreads over the canal it joins, so a later square of that canal may take none). Returns the total
		/// placed; what is left is the only liquid that may leave the world, and only announced.</summary>
		public static long PlaceNearestFirst(IList<long> distSq, Func<int, long, long> take, long dl)
		{
			var order = new List<int>(distSq.Count);
			for (int i = 0; i < distSq.Count; i++)
			{
				order.Add(i);
			}
			order.Sort((a, b) => distSq[a] != distSq[b] ? distSq[a].CompareTo(distSq[b]) : a.CompareTo(b));
			long placed = 0;
			foreach (int i in order)
			{
				if (placed >= dl)
				{
					break;
				}
				long t = take(i, dl - placed);
				if (t > 0)
				{
					placed += t < dl - placed ? t : dl - placed;
				}
			}
			return placed;
		}
	}
}
