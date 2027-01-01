// The rules of the bench window (Source/Bench/BenchRules.cs, the real file) without a game. Run by selftest_bench_window.py.
using System;
using RimUtinni.MenuShell;

static class Program
{
	static int bad;

	static void Is(string name, object got, object want)
	{
		bool ok = Equals(got, want);
		if (!ok) bad++;
		Console.WriteLine((ok ? "ok    " : "FAIL  ") + name + (ok ? "" : ": got " + got + ", want " + want));
	}

	static void Main()
	{
		// it never runs off the screen: every screen the game allows, at the three interface scales he asked for
		int off = 0, small = 0;
		string where = "";
		foreach (var screen in new[] { (1024, 768), (1280, 720), (1280, 1024), (1366, 768), (1516, 920), (1920, 1080), (2560, 1440), (3440, 1440), (3840, 2160) })
			foreach (float scale in new[] { 0.75f, 1f, 1.5f })
				for (int bills = 0; bills <= 40; bills++)
				{
					float w = screen.Item1 / scale, h = screen.Item2 / scale;
					BenchPlace p = BenchRules.Place(w, h, bills);
					bool inside = p.x - BenchRules.Housing >= 0f && p.y - BenchRules.WiresUp >= 0f && p.x + p.w + BenchRules.Housing + BenchRules.WiresRight <= w + 0.01f
						&& p.y + p.h + BenchRules.Housing <= h - BenchRules.BottomBar + 0.01f;
					if (!inside) { off++; where = screen + " at " + scale + " with " + bills; }
					if (w >= 1024f && h >= 768f && (p.w < 860f || p.h < 540f)) { small++; where = screen + " at " + scale; }
				}
		Is("no screen, scale and number of bills puts a part of the window off the screen (" + where + ")", off, 0);
		Is("where the game allows the scale, the window has room for list and panel (" + where + ")", small, 0);
		Is("more bills make the window higher", BenchRules.Place(1920f, 1080f, 12).h > BenchRules.Place(1920f, 1080f, 4).h, true);
		BenchPlace moved = BenchRules.Inside(5000f, -900f, 900f, 600f, 1920f, 1080f);
		Is("a dragged window comes back into the screen", moved.x + moved.w <= 1920f && moved.y >= 0f, true);

		Is("a grid of six thousand million watts is a number", BenchRules.Whole(6e9f), "6000000000");
		Is("watts that are short lose their sign", BenchRules.Whole(-350.4f), "350");

		// the words of the state light
		Is("target: have of want", BenchRules.State(BenchMode.Target, 2, 4, 0, false, false, false).ToString(), "RUT_Bench_Have(2,4) Normal");
		Is("target, worked on", BenchRules.State(BenchMode.Target, 2, 4, 0, true, false, false).ToString(), "RUT_Bench_Have(2,4) Working");
		Is("target, more than wanted", BenchRules.State(BenchMode.Target, 12, 10, 0, false, false, false).ToString(), "RUT_Bench_Have(12,10) Normal");
		Is("count left", BenchRules.State(BenchMode.Count, 0, 0, 3, false, false, false).ToString(), "RUT_Bench_Left(3,0) Normal");
		Is("count done", BenchRules.State(BenchMode.Count, 0, 0, 0, false, false, false).ToString(), "RUT_Bench_Done(0,0) Off");
		Is("forever", BenchRules.State(BenchMode.Forever, 0, 0, 0, false, false, false).ToString(), "RUT_Bench_Running(0,0) Normal");
		Is("he stopped it", BenchRules.State(BenchMode.Forever, 0, 0, 0, true, true, false).ToString(), "RUT_Bench_Paused(0,0) Paused");
		Is("it stopped itself, for there is enough", BenchRules.State(BenchMode.Target, 10, 10, 0, false, false, true).ToString(), "RUT_Bench_Enough(10,10) Paused");
		Is("one surgery waits", BenchRules.State(BenchMode.Once, 0, 0, 0, false, false, false).ToString(), "RUT_Bench_Waiting(0,0) Normal");
		Is("one surgery now", BenchRules.State(BenchMode.Once, 0, 0, 0, true, false, false).ToString(), "RUT_Bench_Now(0,0) Working");

		// the bar
		Is("bar: half of the target", BenchRules.Bar(BenchMode.Target, 2, 4, 0, 0, 0f), 0.5f);
		Is("bar: the piece under work counts", BenchRules.Bar(BenchMode.Target, 2, 4, 0, 0, 0.5f), 0.625f);
		Is("bar: never over the end", BenchRules.Bar(BenchMode.Target, 40, 4, 0, 0, 0.5f), 1f);
		Is("bar: a target of nothing is full", BenchRules.Bar(BenchMode.Target, 0, 0, 0, 0, 0f), 1f);
		Is("bar: two of three made", Math.Round(BenchRules.Bar(BenchMode.Count, 0, 0, 1, 3, 0f), 3), Math.Round(2f / 3f, 3));
		Is("bar: forever is full", BenchRules.Bar(BenchMode.Forever, 0, 0, 0, 0, 0f), 1f);
		Is("bar: one surgery waiting", BenchRules.Bar(BenchMode.Once, 0, 0, 0, 0, 0f), 0f);
		Is("bar: one surgery underway", BenchRules.Bar(BenchMode.Once, 0, 0, 0, 0, 0.4f), 0.4f);

		// a dragged bill: what ReorderableWidget says, as an offset for BillStack.Reorder
		int wrong = 0;
		for (int n = 2; n <= 6; n++)
			for (int from = 0; from < n; from++)
				for (int gap = 0; gap <= n; gap++)
				{
					var want = new System.Collections.Generic.List<int>();
					for (int i = 0; i < n; i++) want.Add(i);
					want.Insert(gap, 99);
					want.Remove(from);
					want[want.IndexOf(99)] = from;
					var got = new System.Collections.Generic.List<int>();
					for (int i = 0; i < n; i++) got.Add(i);
					int to = from + BenchRules.Offset(from, gap);
					got.Remove(from);
					if (to < 0 || to > got.Count) { wrong++; continue; }
					got.Insert(to, from);
					if (string.Join(",", got) != string.Join(",", want)) wrong++;
				}
		Is("a bill lands where he lets it go", wrong, 0);

		// the minus key and the plus key
		Is("plus on forever starts a count of one", BenchRules.Step(BenchMode.Forever, 0, 1, 5), 1);
		Is("minus stops at nothing", BenchRules.Step(BenchMode.Count, 3, -1, 10), 0);
		Is("plus takes the step of the recipe and of Shift", BenchRules.Step(BenchMode.Target, 20, 1, 50), 70);
		Environment.Exit(bad == 0 ? 0 : 1);
	}
}
