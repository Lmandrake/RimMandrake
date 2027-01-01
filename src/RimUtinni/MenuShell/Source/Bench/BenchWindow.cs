// BenchWindow: the window of a work bench. It opens where the game would open its small bills tab, and it stands as long as that tab is
// open. It works from what a bench has (bills, power, fuel, tabs of its own) and knows no bench by name.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimUtinni.MenuShell
{
	internal sealed class BenchWindow : Window
	{
		private sealed class Tab
		{
			public string id, label;
			public InspectTabBase hosted;
			public Action<Rect> draw;
		}

		private const float Head = 46f, TabHigh = 34f, Foot = 44f, Side = 282f, Gap = 16f;
		private const int ErrorsAllowed = 3;

		private static Vector2? draggedTo;  // where he put it, for this session

		/// <summary>Faults inside the window since the game started. After a few of them the game's own window comes back.</summary>
		internal static int Errors { get; private set; }

		private ITab_Bills tab;
		private Building_WorkTable table;
		private Func<List<FloatMenuOption>> maker;
		private BenchBoard board;
		private readonly BenchPanel panel = new BenchPanel();
		private BenchTabs facts;
		private List<Tab> tabs = new List<Tab>();
		private string open = "bills";
		private Bill chosen, hovered;
		private Vector2 scroll, hostedScroll, stripScroll;
		private float nextCatch, nextTabs, stripHigh;
		private int asked, group = -1;
		private bool gone;

		internal static bool On => MenuShellMod.settings.benchWindow && Errors < ErrorsAllowed;

		/// <summary>Called in place of the game's tab, for each event. False: the game draws its own.</summary>
		internal static bool Takes(ITab_Bills tab)
		{
			BenchWindow w = Find.WindowStack.WindowOfType<BenchWindow>();
			if (!On || BenchHost.StepsBack(tab) || !(Find.Selector.SingleSelectedThing is Building_WorkTable table))
			{
				w?.Leave();
				return false;
			}
			Func<List<FloatMenuOption>> fresh = null;
			if (Event.current.type == EventType.Layout && (w == null || w.table != table || Time.realtimeSinceStartup > w.nextCatch))
			{
				fresh = BenchHost.Catch(tab, table.billStack);
				if (fresh == null)
				{
					BenchHost.Back(tab.GetType(), "another mod draws the list of bills itself");
					w?.Leave();
					return false;
				}
			}
			if (w == null)
			{
				if (fresh == null)
				{
					return true;  // the next event brings the list
				}
				w = new BenchWindow();
				w.Take(tab, table);
				Find.WindowStack.Add(w);
			}
			else if (w.table != table && fresh != null)
			{
				w.Take(tab, table);
			}
			if (fresh != null)
			{
				w.maker = fresh;
				w.nextCatch = Time.realtimeSinceStartup + 1f;
			}
			w.asked = Time.frameCount;
			return true;
		}

		private static Bill lastCopied;
		private static Game copiedIn;

		private BenchWindow()
		{
			layer = WindowLayer.GameUI;
			closeOnAccept = false;
			preventCameraMotion = false;
			soundAppear = null;
			soundClose = null;
		}

		private void Take(ITab_Bills tab, Building_WorkTable table)
		{
			bool other = this.table != null;
			this.tab = tab;
			this.table = table;
			board = new BenchBoard(table.billStack);
			facts = new BenchTabs(table);
			board.Look();
			chosen = board.bills.Count > 0 ? board.bills[0].bill : null;
			open = "bills";
			scroll = Vector2.zero;
			nextTabs = 0f;
			if (other)
			{
				SetInitialSizeAndPosition();
			}
		}

		protected override void SetInitialSizeAndPosition()
		{
			BenchPlace p = BenchRules.Place(UI.screenWidth, UI.screenHeight, table.billStack.Count);
			if (draggedTo.HasValue)
			{
				p = BenchRules.Inside(draggedTo.Value.x, draggedTo.Value.y, p.w, p.h, UI.screenWidth, UI.screenHeight);
			}
			windowRect = new Rect(p.x, p.y, p.w, p.h);
		}

		public override void WindowOnGUI()
		{
			BenchPlace p = BenchRules.Inside(windowRect.x, windowRect.y, windowRect.width, windowRect.height, UI.screenWidth, UI.screenHeight);
			windowRect = new Rect(p.x, p.y, p.w, p.h);
			Rect was = windowRect;
			base.WindowOnGUI();
			if (windowRect.position != was.position)
			{
				draggedTo = windowRect.position;
			}
		}

		public override void WindowUpdate()
		{
			base.WindowUpdate();
			if (Time.frameCount - asked > 2 || table.Destroyed || !table.Spawned)
			{
				Leave();
				return;
			}
			preventCameraMotion = GUIUtility.keyboardControl != 0;
			tabs.FirstOrDefault(t => t.id == open)?.hosted?.TabUpdate();
		}

		/// <summary>The bench is no longer chosen, or the game shows something else.</summary>
		private void Leave()
		{
			gone = true;
			Close(false);
		}

		public override void PreClose()
		{
			base.PreClose();
			if (GUIUtility.keyboardControl != 0)
			{
				UI.UnfocusCurrentControl();
			}
			Find.WindowStack.WindowOfType<BenchPicker>()?.Close(false);
			if (!gone && MainButtonDefOf.Inspect.TabWindow is MainTabWindow_Inspect pane && pane.OpenTabType == tab.GetType())
			{
				pane.CloseOpenTab();
				SoundDefOf.TabClose.PlayOneShotOnCamera();
			}
		}

		// ------------------------------------------------------------------------------------------------ the whole window
		public override void DoWindowContents(Rect inRect)
		{
			long from = BenchSpots.Start();
			try
			{
				if (Event.current.type == EventType.MouseDown && GUIUtility.keyboardControl != 0)
				{
					UI.UnfocusCurrentControl();  // a text field under the mouse takes the keys again in this same press
				}
				Draw(inRect);
			}
			catch (Exception e) when (!(e is ExitGUIException))
			{
				Errors++;
				Log.Error("[RimUtinni.MenuShell] a fault in the bench window (" + Errors + " of " + ErrorsAllowed + ", then the game's own window comes back): " + e);
			}
			finally
			{
				GUI.color = Color.white;
				Text.Font = GameFont.Small;
				Text.Anchor = TextAnchor.UpperLeft;
				Text.WordWrap = true;
				BenchSpots.Stop(from);
			}
		}

		private void Draw(Rect r)
		{
			Text.Font = GameFont.Small;
			board.Look();
			if (chosen != null && board.bills.All(b => b.bill != chosen))
			{
				chosen = null;
			}
			if (chosen == null && board.bills.Count > 0)
			{
				chosen = board.bills[0].bill;
			}
			if (Time.realtimeSinceStartup > nextTabs)
			{
				nextTabs = Time.realtimeSinceStartup + 0.5f;
				MakeTabs();
			}
			if (Event.current.type == EventType.Repaint)
			{
				hovered = null;
			}
			DrawHead(r);
			DrawTabs(new Rect(r.x, r.y + Head, r.width, TabHigh));
			var middle = new Rect(r.x, r.y + Head + TabHigh, r.width, r.height - Head - TabHigh - Foot - 14f);
			Tab t = tabs.FirstOrDefault(x => x.id == open);
			if (t == null)
			{
				open = "bills";
				t = tabs[0];
			}
			t.draw(middle);
			if (BenchLook.Paints && SkinReach.Active)
			{
				Texture2D scan = BenchLook.Tex("scan");
				Widgets.DrawTexturePart(r, new Rect(0f, 0f, 1f, Mathf.Min(1f, r.height / 768f)), scan);
			}
			DrawFoot(new Rect(r.x, r.yMax - Foot, r.width, Foot));
			if (Event.current.type == EventType.Repaint)
			{
				BenchHost.Over(tab) = hovered;  // the game draws the ring of the search distance on the map
			}
			GUI.DragWindow(new Rect(0f, 0f, r.width, Head - 6f));
		}

		private void DrawHead(Rect r)
		{
			string name = table.LabelNoParenthesisCap;
			float wide = Mathf.Min(BenchLook.Wide(name, GameFont.Medium, true), r.width - 260f);
			BenchLook.Words(new Rect(r.x + 2f, r.y + 2f, wide + 2f, 34f), name, BenchLook.C("ink"), true, GameFont.Medium, TextAnchor.MiddleLeft);
			string who = null, colour = "quiet";
			if (facts.Stopped != null)
			{
				who = facts.Stopped;
				colour = "bad";
			}
			else if (board.worker != null)
			{
				who = (board.workerIsHere ? "RUT_Bench_WorksHere" : "RUT_Bench_OnTheWay").Translate(board.worker.LabelShortCap);
				colour = "ink";
			}
			else
			{
				who = "RUT_Bench_Nobody".Translate();
			}
			BenchLook.Words(new Rect(r.x + wide + 18f, r.y + 6f, r.width - wide - 18f - 48f, 30f), who, BenchLook.C(colour), false, GameFont.Small, TextAnchor.MiddleLeft);
			if (BenchLook.SignKey(BenchSpots.Mark("x", new Rect(r.xMax - 34f, r.y, 34f, 32f)), "signCross", "CloseButton".Translate()))
			{
				Close();
			}
		}

		private void MakeTabs()
		{
			var now = new List<Tab> { new Tab { id = "bills", label = "TabBills".Translate(), draw = DrawBills } };
			IEnumerable<InspectTabBase> own = table.GetInspectTabs();
			if (own != null)
			{
				foreach (InspectTabBase t in own)
				{
					if (!(t is ITab_Bills) && t.IsVisible && !t.Hidden && !t.labelKey.NullOrEmpty())
					{
						InspectTabBase hosted = t;
						now.Add(new Tab { id = t.labelKey, label = t.labelKey.Translate(), hosted = t, draw = r => DrawHosted(r, hosted) });
					}
				}
			}
			if (facts.HasPower || facts.HasFuel)
			{
				now.Add(new Tab { id = "power", label = (facts.HasPower ? "RUT_Bench_TabPower" : "RUT_Bench_TabFuel").Translate(), draw = r => facts.DrawPower(r) });
			}
			now.Add(new Tab { id = "info", label = "RUT_Bench_TabInfo".Translate(), draw = r => facts.DrawInfo(r) });
			tabs = now;
		}

		private void DrawTabs(Rect r)
		{
			float x = r.x;
			for (int i = 0; i < tabs.Count; i++)
			{
				Tab t = tabs[i];
				bool here = t.id == open;
				float w = Mathf.Max(96f, BenchLook.Wide(t.label, GameFont.Small, true) + 34f);
				if (x + w > r.xMax)
				{
					break;
				}
				var k = new Rect(x, r.y, w, r.height + 1f);
				if (BenchLook.Tab(BenchSpots.Mark("tab." + t.id, k), t.label, here) && !here)
				{
					open = t.id;
					hostedScroll = Vector2.zero;
					t.hosted?.OnOpen();
					SoundDefOf.TabOpen.PlayOneShotOnCamera();
				}
				x += w + 6f;
			}
		}

		/// <summary>A tab that the bench has beside its bills (its storage, a tab of another mod) is drawn by its own code.</summary>
		private void DrawHosted(Rect r, InspectTabBase t)
		{
			Widgets.DrawMenuSection(r);
			BenchHost.Size.Invoke(t, null);
			Vector2 size = BenchHost.SizeOf(t);
			Rect inside = r.ContractedBy(4f);
			bool tall = size.y > inside.height;
			var view = new Rect(0f, 0f, Mathf.Max(inside.width - (tall ? 16f : 0f), size.x), Mathf.Max(size.y, inside.height - 1f));
			Widgets.BeginScrollView(inside, ref hostedScroll, view);
			BenchHost.Strip(new Rect(Mathf.Max(0f, Mathf.Floor((view.width - size.x) / 2f)), 0f, size.x, size.y), Vector2.zero, size, false, () => BenchHost.FillTab.Invoke(t, null));
			Widgets.EndScrollView();
		}

		// ------------------------------------------------------------------------------------------------ the bills
		private void DrawBills(Rect r)
		{
			var left = new Rect(r.x, r.y, r.width - Side - Gap, r.height);
			var right = new Rect(r.xMax - Side, r.y, Side, r.height);
			Widgets.DrawMenuSection(left);
			Rect list = left.ContractedBy(2f);
			List<BillFacts> bills = board.bills;
			if (bills.Count == 0)
			{
				BenchLook.Words(new Rect(list.x, list.center.y - 40f, list.width, 26f), "RUT_Bench_NoBills".Translate(), BenchLook.C("ink"), true, GameFont.Small, TextAnchor.MiddleCenter);
				BenchLook.Words(new Rect(list.x + 40f, list.center.y - 12f, list.width - 80f, 50f), "RUT_Bench_NoBillsMore".Translate(), BenchLook.C("quiet"), false, GameFont.Small, TextAnchor.UpperCenter, true);
			}
			float high = bills.Count * BenchRules.Row;
			bool long_ = high > list.height;
			var view = new Rect(0f, 0f, list.width - (long_ ? 16f : 0f), Mathf.Max(high, list.height - 1f));
			Widgets.BeginScrollView(list, ref scroll, view);
			if (Event.current.type == EventType.Repaint)
			{
				BillStack stack = board.stack;
				group = ReorderableWidget.NewGroup((from, gap) => Move(stack, from, BenchRules.Offset(from, gap)), ReorderableDirection.Vertical, new Rect(0f, scroll.y, view.width, list.height));
			}
			for (int i = 0; i < bills.Count; i++)
			{
				var row = new Rect(0f, i * BenchRules.Row, view.width, BenchRules.Row);
				if (row.yMax < scroll.y || row.y > scroll.y + list.height)
				{
					ReorderableWidget.Reorderable(group, row);  // the order counts each row, seen or not
					continue;
				}
				if (Event.current.type == EventType.Layout)
				{
					continue;  // a row has no part that is laid out
				}
				if (DrawRow(bills[i], row, i))
				{
					break;  // the list changed under this press
				}
			}
			Widgets.EndScrollView();
			BillFacts f = bills.FirstOrDefault(b => b.bill == chosen);
			if (f != null)
			{
				if (panel.Draw(right, f, board))
				{
					board.Soon();
				}
				if (BenchLook.Paints && hovered == null && Mouse.IsOver(right))
				{
					hovered = f.bill;
				}
			}
			else
			{
				Widgets.DrawMenuSection(right);
				BenchLook.Words(right.ContractedBy(16f), "RUT_Bench_PanelEmpty".Translate(), BenchLook.C("quiet"), false, GameFont.Small, TextAnchor.MiddleCenter, true);
			}
		}

		internal static void Move(BillStack stack, int from, int offset)
		{
			if (offset != 0 && from >= 0 && from < stack.Count && from + offset >= 0 && from + offset < stack.Count)
			{
				stack.Reorder(stack[from], offset);
				(offset < 0 ? SoundDefOf.Tick_High : SoundDefOf.Tick_Low).PlayOneShotOnCamera();
			}
		}

		/// <summary>One bill. True when the list changed.</summary>
		private bool DrawRow(BillFacts f, Rect r, int i)
		{
			bool here = f.bill == chosen, over = Mouse.IsOver(r);
			string at = "row" + i + ".";
			BenchSpots.Mark(at + "row", r);
			if (over && BenchLook.Paints)
			{
				hovered = f.bill;
			}
			if (BenchLook.Paints)
			{
				if (here)
				{
					if (SkinReach.Active) GUI.DrawTexture(r, BenchLook.Tex("rowChosen"));
					else Widgets.DrawBoxSolid(r, BenchLook.C("plateChosen"));
					BenchLook.Frame(r, BenchLook.C("accent"));
				}
				else
				{
					if (over) Widgets.DrawBoxSolid(r, BenchLook.C("rowTint"));
					Widgets.DrawLineHorizontal(r.x, r.yMax - 1f, r.width, BenchLook.C("lineDim"));
				}
				if (f.bill.suspended) GUI.color = BenchLook.C("off");
				BenchLook.Picture(new Rect(r.x + 13f, r.y + 12f, 48f, 48f), f.bill.recipe, f.bill.globalStyle ? null : f.bill.style, f.bill.graphicIndexOverride);
				GUI.color = Color.white;
			}
			bool narrow = r.width < 460f;  // a screen smaller than the game allows: a press on the row does what Details does
			float state = r.xMax - (narrow ? 148f : 244f);
			BenchLook.Words(new Rect(r.x + 76f, r.y + 7f, state - r.x - 84f, 24f), f.name, BenchLook.C("ink"), true);
			if (BenchLook.Wide(f.name, GameFont.Small, true) > state - r.x - 84f)
			{
				BenchLook.Tip(new Rect(r.x + 76f, r.y + 7f, state - r.x - 84f, 24f), f.name);
			}

			// the rule in words; a press on it changes the rule
			string rule = f.said.NullOrEmpty() ? f.rule : f.rule + ". " + f.said;
			float room = state - r.x - 84f - 18f, wide = Mathf.Min(room, BenchLook.Wide(rule));
			var words = new Rect(r.x + 76f, r.y + 29f, wide + 18f, 23f);
			bool onRule = f.make != null && Mouse.IsOver(words);
			BenchLook.Words(new Rect(words.x, words.y, room + 1f, words.height), rule, onRule ? BenchLook.C("linkOver") : BenchLook.C("quiet"));
			if (f.make != null)
			{
				BenchSpots.Mark(at + "rule", words);
				if (onRule && BenchLook.Paints)
				{
					GUI.DrawTexture(new Rect(words.x + wide + 4f, words.y + 5f, 12f, 12f), BenchLook.Tex("signDown"));
				}
				if (onRule) BenchLook.Tip(words, rule + "\n\n" + "RUT_Bench_RuleTip".Translate());
				if (Widgets.ButtonInvisible(words))
				{
					chosen = f.bill;
					board.Soon();
					BillRepeatModeUtility.MakeConfigFloatMenu(f.make);
				}
			}
			BenchLook.Bar(new Rect(r.x + 77f, r.y + 54f, Mathf.Min(171f, state - r.x - 89f), 7f), f.bar);

			// the lamp; a press on it stops the bill or lets it go on
			var lamp = new Rect(state - 4f, r.y + 6f, 104f, 28f);
			if (BenchLook.Paints && Mouse.IsOver(lamp)) Widgets.DrawHighlight(lamp);
			BenchLook.Lamp(state + 9f, r.y + 20f, f.state.light);
			BenchLook.Words(new Rect(state + 25f, r.y + 6f, 76f, 28f), f.words, BenchLook.InkOf(f.state.light), false, GameFont.Small, TextAnchor.MiddleLeft);
			if (Mouse.IsOver(lamp)) BenchLook.Tip(lamp, f.words + "\n\n" + (f.state.light == BenchLight.Paused ? "RUT_Bench_LampTipGo" : "RUT_Bench_LampTipStop").Translate());
			if (Widgets.ButtonInvisible(BenchSpots.Mark(at + "lamp", lamp)))
			{
				BenchBoard.Toggle(f);
				SoundDefOf.Click.PlayOneShotOnCamera();
				board.Soon();
			}
			if (f.make != null && f.mode != BenchMode.Other)
			{
				if (BenchLook.SignKey(BenchSpots.Mark(at + "minus", new Rect(state, r.y + 37f, 28f, 26f)), "signMinus", over ? (string)"RUT_Bench_MinusTip".Translate() : null, false, true, 12f))
				{
					Press(f, -1);
				}
				if (BenchLook.SignKey(BenchSpots.Mark(at + "plus", new Rect(state + 33f, r.y + 37f, 28f, 26f)), "signPlus", over ? (string)"RUT_Bench_PlusTip".Translate() : null, false, true, 12f))
				{
					Press(f, 1);
				}
			}
			if (!narrow && BenchLook.Key(BenchSpots.Mark(at + "details", new Rect(r.xMax - 136f, r.y + 20f, 88f, 32f)), "Details".Translate()))
			{
				chosen = f.bill;
				panel.Top();
				SoundDefOf.Click.PlayOneShotOnCamera();
			}
			if (BenchLook.SignKey(BenchSpots.Mark(at + "remove", new Rect(r.xMax - 42f, r.y + 20f, 32f, 32f)), "signCross", over ? (string)"DeleteBillTip".Translate() : null, true))
			{
				board.stack.Delete(f.bill);
				SoundDefOf.Click.PlayOneShotOnCamera();
				board.Soon();
				return true;
			}
			ReorderableWidget.Reorderable(group, r);
			if (Widgets.ButtonInvisible(r, false))
			{
				if (chosen != f.bill)
				{
					SoundDefOf.Click.PlayOneShotOnCamera();
				}
				chosen = f.bill;
			}
			return false;
		}

		private void Press(BillFacts f, int way)
		{
			BenchBoard.Press(f.make, way);
			SoundDefOf.DragSlider.PlayOneShotOnCamera();
			board.Soon();
		}

		// ------------------------------------------------------------------------------------------------ the keys below
		private void DrawFoot(Rect r)
		{
			bool full = BenchHost.Full(board.stack);
			var add = new Rect(r.x, r.y, 190f, r.height);
			BenchSpots.Mark("add", add);
			if (BenchLook.Key(add, "RUT_Bench_Add".Translate(), full ? (string)"RUT_Bench_Full".Translate(BillStack.MaxCount) : null, true, !full, "signDown") && maker != null)
			{
				Find.WindowStack.Add(new BenchPicker(board.stack, maker, new Rect(windowRect.x + Margin + add.x, windowRect.y + Margin + add.y, add.width, add.height), b =>
				{
					open = "bills";
					chosen = b;
					board.Soon();
					scroll.y = 99999f;
				}));
			}
			if (!full)
			{
				UIHighlighter.HighlightOpportunity(add, "AddBill");
			}
			if (BillUtility.Clipboard != null)
			{
				lastCopied = BillUtility.Clipboard;
				copiedIn = Current.Game;
			}
			// another mod may take the copied bill out of the game's clipboard into a store of its own; here it can still be pasted
			Bill copied = BillUtility.Clipboard ?? (copiedIn == Current.Game ? lastCopied : null);
			string why = copied == null ? (string)"RUT_Bench_NothingCopied".Translate() : WhyNoPaste(copied, full);
			if (BenchLook.Key(BenchSpots.Mark("paste", new Rect(add.xMax + 10f, r.y, 120f, r.height)), "RUT_Bench_Paste".Translate(), why ?? "PasteBillTip".Translate() + ": " + copied.LabelCap, false, why == null))
			{
				Bill b = copied.Clone();
				b.InitializeAfterClone();
				board.stack.AddBill(b);
				SoundDefOf.Tick_Low.PlayOneShotOnCamera();
				open = "bills";
				chosen = b;
				board.Soon();
				scroll.y = 99999f;
			}
			int n = board.bills.Count;
			string count = n == 0 ? "RUT_Bench_CountNone".Translate() : n == 1 ? "RUT_Bench_CountOne".Translate() : "RUT_Bench_Count".Translate(n);
			if (board.stopped > 0) count += "RUT_Bench_CountPaused".Translate(board.stopped);
			if (full) count += "RUT_Bench_CountFull".Translate();
			BenchLook.Words(new Rect(add.xMax + 148f, r.y, 210f, r.height), count, BenchLook.C("ink"), false, GameFont.Small, TextAnchor.MiddleLeft);
			if (BenchLook.Key(BenchSpots.Mark("close", new Rect(r.xMax - 150f, r.y, 150f, r.height)), "CloseButton".Translate()))
			{
				Close();
			}

			// keys that other mods draw beside the game's list
			bool onTab = BenchHost.Others(BenchHost.FillBills).Count > 0, onList = BenchHost.Others(BenchHost.Listing).Count > 0;
			if (open == "bills" && (onTab || onList))
			{
				var strip = new Rect(r.xMax - 160f - 190f, r.y + 5f, 190f, 35f);
				BenchHost.Strip(BenchSpots.Mark("others", strip), new Vector2(220f, 0f), new Vector2(420f, 480f), true, () =>
				{
					if (onTab) BenchHost.FillTab.Invoke(tab, null);
					else board.stack.DoListing(new Rect(10f, 10f, 400f, 460f), maker, ref stripScroll, ref stripHigh);
				});
			}
		}

		private string WhyNoPaste(Bill b, bool full)
		{
			if (!table.def.AllRecipes.Contains(b.recipe) || !b.recipe.AvailableNow || !b.recipe.AvailableOnNow(table))
			{
				return "ClipboardBillNotAvailableHere".Translate() + ": " + b.LabelCap;
			}
			return full ? "PasteBillTip".Translate() + " (" + "PasteBillTip_LimitReached".Translate() + "): " + b.LabelCap : null;
		}

		/// <summary>What the window says now, for a test (BenchSpots.Read).</summary>
		internal void Say(StringBuilder s)
		{
			float k = Prefs.UIScale;
			s.Append("\nbench=").Append(table.def.defName).Append("\ntab=").Append(open).Append("\nwindow=").Append(windowRect.x * k).Append(',').Append(windowRect.y * k).Append(',').Append(windowRect.width * k).Append(',').Append(windowRect.height * k);
			s.Append("\nworker=").Append(board.worker?.LabelShort).Append("\nchosen=").Append(chosen == null ? -1 : board.stack.IndexOf(chosen)).Append("\nbills=").Append(board.bills.Count);
			for (int i = 0; i < board.bills.Count; i++)
			{
				BillFacts f = board.bills[i];
				s.Append("\nbill ").Append(i).Append('=').Append(f.bill.recipe.defName).Append('|').Append(f.name).Append('|').Append(f.rule).Append('|').Append(f.words).Append('|').Append(f.state.light).Append('|').Append(f.bar.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture));
			}
			s.Append("\ntabs=").Append(string.Join(",", tabs.Select(t => t.id)));
			foreach (var m in new[] { BenchHost.FillBills, BenchHost.Listing, BenchHost.Row, BenchHost.Config, BenchHost.ConfigMake, BenchHost.Dialog, BenchHost.GetDialog, BenchHost.Pane, BenchHost.Who })
			{
				if (BenchHost.Others(m).Count > 0) s.Append("\nothers ").Append(m.DeclaringType.Name).Append('.').Append(m.Name).Append('=').Append(string.Join(",", BenchHost.Others(m)));
			}
		}
	}
}
