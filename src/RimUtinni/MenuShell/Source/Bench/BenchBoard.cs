// BenchBoard: what the window says about the bills of one bench or one patient, read a few times a second and not at each draw:
// to count the products on a large map costs more than to draw them.
using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimUtinni.MenuShell
{
	internal sealed class BillFacts
	{
		public Bill bill;
		public Bill_Production make;  // null: an operation, or a bill of another mod that is not a production bill
		public BenchMode mode;
		public BenchState state;
		public string name, rule, said, words;
		public float bar;
	}

	internal sealed class BenchBoard
	{
		private const float Every = 0.25f;

		private sealed class Began { public int count; }

		private static readonly ConditionalWeakTable<Bill, Began> began = new ConditionalWeakTable<Bill, Began>();
		private static readonly Func<Bill, string> statusOf = AccessTools.MethodDelegate<Func<Bill, string>>(AccessTools.PropertyGetter(typeof(Bill), "StatusString"));

		public readonly BillStack stack;
		public readonly List<BillFacts> bills = new List<BillFacts>();
		public Pawn worker;
		public bool workerIsHere;
		public int stopped;
		private float next;

		/// <summary>Times that a board was read since the game started: the proof of the frame time reads it.</summary>
		public static long Reads { get; private set; }

		public BenchBoard(BillStack stack)
		{
			this.stack = stack;
		}

		public Thing Giver => stack.billGiver as Thing;

		public void Soon()
		{
			next = 0f;
		}

		/// <summary>Called at the start of each drawing. The list itself is never older than the frame.</summary>
		public void Look()
		{
			bool same = bills.Count == stack.Count;
			for (int i = 0; same && i < bills.Count; i++)
			{
				same = bills[i].bill == stack[i];
			}
			if (same && Time.realtimeSinceStartup < next)
			{
				return;
			}
			next = Time.realtimeSinceStartup + Every;
			Reads++;
			Thing giver = Giver;
			Map map = giver?.MapHeld;
			worker = null;
			workerIsHere = false;
			Dictionary<Bill, float> now = null;
			if (map != null)
			{
				List<Pawn> ours = map.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer);
				for (int i = 0; i < ours.Count; i++)
				{
					Job job = ours[i].CurJob;
					if (job?.bill == null || job.bill.billStack != stack)
					{
						continue;
					}
					(now ?? (now = new Dictionary<Bill, float>()))[job.bill] = Piece(ours[i], job.bill);
					bool here = ours[i].Position == stack.billGiver.BillInteractionCellSafe(giver) || ours[i].Position.AdjacentTo8WayOrInside(giver);
					if (worker == null || here)
					{
						worker = ours[i];
						workerIsHere = here;
					}
				}
			}
			bills.Clear();
			stopped = 0;
			for (int i = 0; i < stack.Count; i++)
			{
				float piece = 0f;
				bool working = now != null && now.TryGetValue(stack[i], out piece);
				BillFacts f = Read(stack[i], working, piece);
				if (f.state.light == BenchLight.Paused)
				{
					stopped++;
				}
				bills.Add(f);
			}
		}

		/// <summary>How far the piece in hand is, 0 to 1.</summary>
		private static float Piece(Pawn pawn, Bill bill)
		{
			if (bill is Bill_ProductionWithUft u && u.BoundUft != null && u.BoundUft.workLeft >= 0f)
			{
				return Part(u.BoundUft.workLeft, u.recipe.WorkAmountTotal(u.BoundUft));
			}
			if (pawn.jobs.curDriver is JobDriver_DoBill d && d.ticksSpentDoingRecipeWork > 0)
			{
				return Part(d.workLeft, bill.GetWorkAmount());
			}
			return 0f;
		}

		private static float Part(float left, float all) => all > 0f ? Mathf.Clamp01(1f - left / all) : 0f;

		private static BillFacts Read(Bill bill, bool working, float piece)
		{
			var f = new BillFacts { bill = bill, make = bill as Bill_Production, name = bill.LabelCap, mode = BenchMode.Once };
			int have = 0, target = 0, left = 0, start = 0;
			bool stoppedItself = false;
			string more = null;
			if (f.make != null)
			{
				Bill_Production m = f.make;
				f.mode = ModeOf(m);
				try
				{
					m.ShouldDoNow();  // the game's own list asks this at each draw, and the answer sets `paused`
					stoppedItself = m.paused;
					if (f.mode == BenchMode.Target)
					{
						have = m.recipe.WorkerCounter.CountProducts(m);
						target = m.targetCount;
					}
					else if (f.mode == BenchMode.Other)
					{
						more = m.RepeatInfoText;
					}
				}
				catch (Exception e)
				{
					Log.WarningOnce("[RimUtinni.MenuShell] a bill could not be counted (" + m.recipe?.defName + "): " + e.Message, 771200431 ^ m.GetHashCode());
				}
				left = m.repeatCount;
				start = Start(m).count;
				if (bill is Bill_Autonomous a && a.State == FormingState.Forming && a.recipe.formingTicks > 0)
				{
					working = true;
					piece = Part(a.formingTicks, a.recipe.formingTicks);
				}
			}
			f.state = BenchRules.State(f.mode, have, target, left, working, bill.suspended, stoppedItself);
			f.words = f.state.key.Translate(f.state.a, f.state.b);
			f.bar = BenchRules.Bar(f.mode, have, target, left, start, piece);
			switch (f.mode)
			{
				case BenchMode.Target: f.rule = "RUT_Bench_DoUntil".Translate(target); break;
				case BenchMode.Forever: f.rule = "RUT_Bench_DoForever".Translate(); break;
				case BenchMode.Count: f.rule = start == 1 ? "RUT_Bench_DoOnce".Translate() : "RUT_Bench_DoTimes".Translate(start); break;
				case BenchMode.Once: f.rule = "RUT_Bench_DoOnce".Translate(); break;
				default: f.rule = f.make.repeatMode.LabelCap.Resolve() + (more.NullOrEmpty() ? "" : " " + more); break;
			}
			string said = statusOf(bill);
			f.said = said == null || stoppedItself && said.Trim() == "Paused".Translate().CapitalizeFirst().RawText ? "" : said.Trim();
			return f;
		}

		internal static BenchMode ModeOf(Bill_Production m) => m.repeatMode == BillRepeatModeDefOf.Forever ? BenchMode.Forever : m.repeatMode == BillRepeatModeDefOf.TargetCount ? BenchMode.Target
			: m.repeatMode == BillRepeatModeDefOf.RepeatCount ? BenchMode.Count : BenchMode.Other;

		/// <summary>What a count began with. The game forgets it, so a loaded game starts again at what is left.</summary>
		private static Began Start(Bill_Production m)
		{
			Began b = began.GetValue(m, _ => new Began { count = m.repeatCount });
			if (m.repeatCount > b.count)
			{
				b.count = m.repeatCount;
			}
			return b;
		}

		/// <summary>He changed the count by hand: what is done stays done.</summary>
		internal static void CountSet(Bill_Production m, int before)
		{
			Began b = began.GetValue(m, _ => new Began { count = before });
			b.count = Mathf.Max(m.repeatCount, b.count + m.repeatCount - before);
			if (before == 0)
			{
				b.count = m.repeatCount;
			}
		}

		// ------------------------------------------------------------------------------------------------ acts that two lists share
		/// <summary>One press of minus or plus, with the steps of the game: the recipe's own step, times Shift and Ctrl.</summary>
		internal static void Press(Bill_Production m, int way)
		{
			int by = GenUI.CurrentAdjustmentMultiplier();
			BenchMode mode = ModeOf(m);
			if (mode == BenchMode.Target)
			{
				by *= m.recipe.targetCountAdjustment;
				int before = m.targetCount;
				m.targetCount = BenchRules.Step(mode, before, way, by);
				m.unpauseWhenYouHave = Mathf.Clamp(m.unpauseWhenYouHave + m.targetCount - before, 0, Mathf.Max(0, m.targetCount - 1));
			}
			else if (mode != BenchMode.Other)
			{
				int before = m.repeatCount;
				m.repeatCount = BenchRules.Step(mode, before, way, by);
				m.repeatMode = BillRepeatModeDefOf.RepeatCount;
				CountSet(m, mode == BenchMode.Forever ? 0 : before);
				if (TutorSystem.TutorialMode)
				{
					TutorSystem.Notify_Event(m.recipe.defName + "-RepeatCountSetTo-" + m.repeatCount);
				}
			}
		}

		/// <summary>A press of the lamp: a bill that stopped itself goes on, any other one is stopped or goes on.</summary>
		internal static void Toggle(BillFacts f)
		{
			if (!f.bill.suspended && f.make != null && f.make.paused)
			{
				f.make.paused = false;
			}
			else
			{
				f.bill.suspended = !f.bill.suspended;
			}
		}
	}

	internal static class BenchGivers
	{
		/// <summary>A patient has no such cell of its own and may answer with an error while he is carried.</summary>
		internal static IntVec3 BillInteractionCellSafe(this IBillGiver giver, Thing thing) => thing is Building b && b.def.hasInteractionCell ? b.InteractionCell : IntVec3.Invalid;
	}
}
