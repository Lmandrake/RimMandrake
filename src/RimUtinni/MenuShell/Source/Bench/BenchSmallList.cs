// BenchSmallList: the same rows in a smaller form, for each place that is not a bench and shows the game's list of bills inside its own
// window: the operations of a patient, a tab of another mod.
using System;
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimUtinni.MenuShell
{
	internal static class BenchSmallList
	{
		private const float Wide = 52f, Narrow = 80f, NarrowBelow = 380f, Top = 38f;
		private static BenchBoard board;
		private static int group = -1;

		/// <summary>False: the game draws its own list here.</summary>
		internal static bool Draw(BillStack stack, Rect rect, Func<List<FloatMenuOption>> maker, ref Vector2 scroll, ref float viewHeight, ref Bill result)
		{
			if (!BenchWindow.On)
			{
				return false;
			}
			if (BenchHost.Others(BenchHost.Row).Count + BenchHost.Others(BenchHost.Config).Count + BenchHost.Others(BenchHost.ConfigMake).Count > 0)
			{
				for (int i = 0; i < stack.Count; i++)
				{
					if (stack[i] is Bill_Production)
					{
						return false;  // other mods put keys on these rows, and here is no panel for them
					}
				}
			}
			if (board == null || board.stack != stack)
			{
				board = new BenchBoard(stack);
			}
			board.Look();
			result = null;
			Widgets.BeginGroup(rect);
			try
			{
				bool full = BenchHost.Full(stack);
				var add = new Rect(0f, 0f, 170f, 32f);
				BenchSpots.Mark("small.add", add);
				if (BenchLook.Key(add, "RUT_Bench_Add".Translate(), full ? (string)"RUT_Bench_Full".Translate(BillStack.MaxCount) : null, true, !full, "signDown"))
				{
					var at = new Rect(UI.GUIToScreenPoint(add.position), add.size);
					BenchBoard now = board;
					Find.WindowStack.Add(new BenchPicker(stack, maker, at, _ => now.Soon()));
				}
				if (!full)
				{
					UIHighlighter.HighlightOpportunity(add, "AddBill");
				}
				int n = board.bills.Count;
				string count = n == 0 ? "RUT_Bench_CountNone".Translate() : n == 1 ? "RUT_Bench_CountOne".Translate() : "RUT_Bench_Count".Translate(n);
				if (board.stopped > 0) count += "RUT_Bench_CountPaused".Translate(board.stopped);
				BenchLook.Words(new Rect(add.xMax + 12f, 0f, rect.width - add.xMax - 12f, 32f), count, BenchLook.C("quiet"), false, GameFont.Small, TextAnchor.MiddleLeft);

				var list = new Rect(0f, Top, rect.width, rect.height - Top);
				Widgets.DrawMenuSection(list);
				list = list.ContractedBy(2f);
				float Row = list.width < NarrowBelow ? Narrow : Wide;
				float high = n * Row;
				var view = new Rect(0f, 0f, list.width - (high > list.height ? 16f : 0f), Mathf.Max(high, list.height - 1f));
				viewHeight = high + 60f;
				Widgets.BeginScrollView(list, ref scroll, view);
				if (Event.current.type == EventType.Repaint)
				{
					group = ReorderableWidget.NewGroup((from, gap) => BenchWindow.Move(stack, from, BenchRules.Offset(from, gap)), ReorderableDirection.Vertical, new Rect(0f, scroll.y, view.width, list.height));
				}
				for (int i = 0; i < board.bills.Count; i++)
				{
					var r = new Rect(0f, i * Row, view.width, Row);
					bool gone = DrawRow(board.bills[i], r, i);
					if (!gone && Mouse.IsOver(r))
					{
						result = board.bills[i].bill;
					}
					if (gone)
					{
						break;
					}
				}
				Widgets.EndScrollView();
			}
			finally
			{
				Widgets.EndGroup();
				GUI.color = Color.white;
				Text.Font = GameFont.Small;
				Text.Anchor = TextAnchor.UpperLeft;
			}
			return true;
		}

		private static bool DrawRow(BillFacts f, Rect r, int i)
		{
			string at = "small" + i + ".";
			BillStack stack = board.stack;
			// narrow, as the operations of a patient: the name has the upper part to itself, the keys stand below it
			bool narrow = r.width < NarrowBelow;
			float key = narrow ? 24f : 28f, step = narrow ? 27f : 32f, pic = narrow ? 28f : 36f, text = r.x + 38f + pic;
			if (BenchLook.Paints)
			{
				if (Mouse.IsOver(r)) Widgets.DrawBoxSolid(r, BenchLook.C("rowTint"));
				Widgets.DrawLineHorizontal(r.x, r.yMax - 1f, r.width, BenchLook.C("lineDim"));
				BenchLook.Picture(new Rect(r.x + 32f, r.y + 8f, pic, pic), f.bill.recipe, f.bill.globalStyle ? null : f.bill.style, f.bill.graphicIndexOverride);
			}
			if (i > 0 && BenchLook.SignKey(BenchSpots.Mark(at + "up", new Rect(r.x + 4f, r.y + 3f, 22f, 22f)), "signUp", "ReorderBillUpTip".Translate(), false, true, 12f))
			{
				BenchWindow.Move(stack, i, -1);
				return true;
			}
			if (i < stack.Count - 1 && BenchLook.SignKey(BenchSpots.Mark(at + "down", new Rect(r.x + 4f, r.y + 27f, 22f, 22f)), "signDown", "ReorderBillDownTip".Translate(), false, true, 12f))
			{
				BenchWindow.Move(stack, i, 1);
				return true;
			}

			// from the right edge: remove, the card, copy, Details; then minus and plus below the state
			float x = r.xMax - key - 4f, y = narrow ? r.yMax - key - 5f : r.y + 12f;
			if (BenchLook.SignKey(BenchSpots.Mark(at + "remove", new Rect(x, y, key, key)), "signCross", "DeleteBillTip".Translate(), true))
			{
				stack.Delete(f.bill);
				SoundDefOf.Click.PlayOneShotOnCamera();
				return true;
			}
			x -= step;
			if (BenchLook.SignKey(BenchSpots.Mark(at + "card", new Rect(x, y, key, key)), "signInfo", "DefInfoTip".Translate()))
			{
				Find.WindowStack.Add(new Dialog_InfoCard(f.bill.recipe, f.bill.precept));
			}
			if (BenchActs.CanCopy(f.bill))
			{
				x -= step;
				if (BenchLook.SignKey(BenchSpots.Mark(at + "copy", new Rect(x, y, key, key)), "signCopy", "CopyBillTip".Translate()))
				{
					BillUtility.Clipboard = f.bill.Clone();
					SoundDefOf.Tick_High.PlayOneShotOnCamera();
				}
			}
			if (f.make != null)
			{
				x -= step;
				if (BenchLook.SignKey(BenchSpots.Mark(at + "details", new Rect(x, y, key, key)), "signRename", "Details".Translate()) && BenchHost.GetDialog.Invoke(f.make, null) is Window w)
				{
					Find.WindowStack.Add(w);
				}
				if (f.mode != BenchMode.Other)
				{
					x -= step;
					if (BenchLook.SignKey(BenchSpots.Mark(at + "plus", new Rect(x, y, key, key)), "signPlus", "RUT_Bench_PlusTip".Translate()))
					{
						BenchBoard.Press(f.make, 1);
						board.Soon();
					}
					x -= step;
					if (BenchLook.SignKey(BenchSpots.Mark(at + "minus", new Rect(x, y, key, key)), "signMinus", "RUT_Bench_MinusTip".Translate()))
					{
						BenchBoard.Press(f.make, -1);
						board.Soon();
					}
				}
			}
			float wide = Mathf.Min(96f, BenchLook.Wide(f.words) + 30f);
			if (narrow) wide = Mathf.Clamp(x - r.x - 34f, 22f, wide);
			var lamp = new Rect(narrow ? Mathf.Max(r.x + 30f, x - 300f) : x - wide - 4f, y, wide, key);
			BenchLook.Lamp(lamp.x + 12f, lamp.center.y, f.state.light);
			if (wide > 50f)
			{
				BenchLook.Words(new Rect(lamp.x + 26f, lamp.y, wide - 24f, lamp.height), f.words, BenchLook.InkOf(f.state.light), false, GameFont.Small, TextAnchor.MiddleLeft);
			}
			BenchLook.Tip(lamp, f.words + "\n\n" + (f.state.light == BenchLight.Paused ? "RUT_Bench_LampTipGo" : "RUT_Bench_LampTipStop").Translate());
			if (Widgets.ButtonInvisible(BenchSpots.Mark(at + "lamp", lamp)))
			{
				BenchBoard.Toggle(f);
				SoundDefOf.Click.PlayOneShotOnCamera();
				board.Soon();
			}
			float room = (narrow ? r.xMax - 4f : lamp.x - 6f) - text;
			string more = f.make == null ? f.said : f.said.NullOrEmpty() ? f.rule : f.rule + ". " + f.said;
			if (more.NullOrEmpty())
			{
				bool two = BenchLook.Wide(f.name) > room;
				BenchLook.Words(new Rect(text, r.y + 2f, room, narrow ? 48f : r.height - 4f), f.name, BenchLook.C("ink"), false, GameFont.Small, TextAnchor.MiddleLeft, two);
			}
			else
			{
				BenchLook.Words(new Rect(text, r.y + 5f, room, 22f), f.name, BenchLook.C("ink"), true);
				var rule = new Rect(text, r.y + 26f, room, 22f);
				BenchLook.Words(rule, more, BenchLook.C("quiet"));
				if (f.make != null && Widgets.ButtonInvisible(BenchSpots.Mark(at + "rule", rule)))
				{
					BillRepeatModeUtility.MakeConfigFloatMenu(f.make);
					board.Soon();
				}
			}
			BenchSpots.Mark(at + "name", new Rect(text, r.y, room, 48f));
			BenchLook.Tip(new Rect(text, r.y, room, narrow ? 48f : r.height), more.NullOrEmpty() ? f.name : f.name + "\n" + more);
			ReorderableWidget.Reorderable(group, r);
			return false;
		}
	}
}
