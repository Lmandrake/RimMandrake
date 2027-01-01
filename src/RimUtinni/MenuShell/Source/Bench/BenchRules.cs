// BenchRules: what the bench window decides without a game: its place on the screen, the words and the lamp of a bill, the
// length of its bar, the order after a drag. No type of the game or of the engine stands here, so tests_bench/ runs this file.
using System;

namespace RimUtinni.MenuShell
{
	internal enum BenchMode { Count, Target, Forever, Once, Other }

	internal enum BenchLight { Normal, Working, Paused, Off }

	internal struct BenchPlace
	{
		public float x, y, w, h;
	}

	internal struct BenchState
	{
		public string key;  // of the language file
		public int a, b;
		public BenchLight light;

		public override string ToString() => key + "(" + a + "," + b + ") " + light;
	}

	internal static class BenchRules
	{
		// what stands outside the window and must stay on the screen too: the housing, its wires, the bar below
		public const float Housing = 20f, WiresUp = 24f, WiresRight = 11f, BottomBar = 35f;
		public const float Row = 72f, Width = 916f, LeastHeight = 576f, AroundRows = 208f;

		/// <summary>In the middle of the screen, a little above the inspect pane when there is room; higher with more bills.</summary>
		public static BenchPlace Place(float screenW, float screenH, int bills)
		{
			float h = Math.Max(LeastHeight, Math.Min(AroundRows + Row * (bills + 0.35f), 860f));
			BenchPlace p = Inside(0f, 0f, Width, h, screenW, screenH);
			p.x = (float)Math.Floor((screenW - p.w) / 2f);
			float room = screenH - BottomBar - Housing - p.h - WiresUp, pane = 195f - Housing;
			p.y = (float)Math.Floor(WiresUp + Math.Max(0f, room > pane ? (room - pane) / 2f : room / 2f));
			return Inside(p.x, p.y, p.w, p.h, screenW, screenH);
		}

		/// <summary>The same window, made smaller and moved until all of it stands on the screen.</summary>
		public static BenchPlace Inside(float x, float y, float w, float h, float screenW, float screenH)
		{
			w = (float)Math.Floor(Math.Min(w, screenW - 2f * Housing - WiresRight));
			h = (float)Math.Floor(Math.Min(h, screenH - WiresUp - Housing - BottomBar));
			return new BenchPlace
			{
				w = w, h = h,
				x = Math.Max(Housing, Math.Min(x, (float)Math.Floor(screenW - Housing - WiresRight - w))),
				y = Math.Max(WiresUp, Math.Min(y, (float)Math.Floor(screenH - BottomBar - Housing - h)))
			};
		}

		/// <summary>The words beside the lamp. `suspended`: he stopped the bill. `paused`: the bill stopped itself, for there is enough.</summary>
		public static BenchState State(BenchMode mode, int have, int target, int left, bool working, bool suspended, bool paused)
		{
			BenchLight calm = working ? BenchLight.Working : BenchLight.Normal;
			if (suspended) return Say("RUT_Bench_Paused", 0, 0, BenchLight.Paused);
			if (paused) return Say("RUT_Bench_Enough", have, target, BenchLight.Paused);
			switch (mode)
			{
				case BenchMode.Target: return Say("RUT_Bench_Have", have, target, calm);
				case BenchMode.Count: return left > 0 || working ? Say("RUT_Bench_Left", left, 0, calm) : Say("RUT_Bench_Done", 0, 0, BenchLight.Off);
				case BenchMode.Once: return Say(working ? "RUT_Bench_Now" : "RUT_Bench_Waiting", 0, 0, calm);
				default: return Say("RUT_Bench_Running", 0, 0, calm);
			}
		}

		private static BenchState Say(string key, int a, int b, BenchLight light) => new BenchState { key = key, a = a, b = b, light = light };

		/// <summary>How full the bar is. `start`: how many the count began with. `piece`: how far the piece under work is, 0 to 1.</summary>
		public static float Bar(BenchMode mode, int have, int target, int left, int start, float piece)
		{
			piece = Math.Max(0f, Math.Min(piece, 1f));
			float v;
			switch (mode)
			{
				case BenchMode.Target: v = target <= 0 ? 1f : (have + piece) / target; break;
				case BenchMode.Count: v = start <= 0 ? (left <= 0 ? 1f : 0f) : (start - left + piece) / start; break;
				case BenchMode.Once: v = piece; break;
				default: v = 1f; break;
			}
			return Math.Max(0f, Math.Min(v, 1f));
		}

		/// <summary>A power without its sign. The game allows a grid far beyond a whole number of 32 bits.</summary>
		public static string Whole(float v) => Math.Abs(Math.Round((double)v)).ToString("0", System.Globalization.CultureInfo.InvariantCulture);

		/// <summary>The offset for BillStack.Reorder when the bill at `from` is let go in the gap before the bill at `gap`.</summary>
		public static int Offset(int from, int gap) => (gap > from ? gap - 1 : gap) - from;

		/// <summary>The number after one press of minus (-1) or plus (+1).</summary>
		public static int Step(BenchMode mode, int now, int way, int by) => mode == BenchMode.Forever ? 1 : Math.Max(0, now + way * by);
	}
}
