// BenchSpots: where each key of the bench window was drawn, in pixels of the game's window, for a test that presses it with real
// clicks (prove_bench_window.py). Nothing is kept until the test asks.
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Linq;
using System.Text;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimUtinni.MenuShell
{
	public static class BenchSpots
	{
		private static readonly Dictionary<string, Rect> spots = new Dictionary<string, Rect>(), drawing = new Dictionary<string, Rect>();
		private static bool watching;
		private static int frame;
		private static double spent;
		private static int events, firstFrame;

		internal static Rect Mark(string name, Rect r)
		{
			if (watching && Event.current.type == EventType.Repaint)
			{
				if (frame != Time.frameCount)
				{
					frame = Time.frameCount;
					spots.Clear();
					foreach (KeyValuePair<string, Rect> p in drawing) spots[p.Key] = p.Value;
					drawing.Clear();
				}
				drawing[name] = UI.GUIToScreenRect(r);
			}
			return r;
		}

		internal static long Start() => watching ? Stopwatch.GetTimestamp() : 0L;

		internal static void Stop(long from)
		{
			if (from != 0L)
			{
				spent += (Stopwatch.GetTimestamp() - from) * 1000.0 / Stopwatch.Frequency;
				events++;
			}
		}

		/// <summary>For jawa/static_call: one typed character goes into the input of the engine, as from a keyboard.</summary>
		public static string Type(string text)
		{
			System.Reflection.MethodInfo put = HarmonyLib.AccessTools.Method("UnityEngine.InputSystem.InputSystem:QueueTextInput");
			if (put == null)
			{
				return "no text input on this engine";
			}
			foreach (char c in text)
			{
				put.Invoke(null, new object[] { c == '_' ? ' ' : c });
			}
			return "typed " + text.Length;
		}

		/// <summary>For jawa/static_call: the panel of settings rolls by so many points.</summary>
		public static void Roll(string by) => BenchPanel.RollBy += float.Parse(by, CultureInfo.InvariantCulture);

		/// <summary>For jawa/static_call. "on": keep the places from now on, "off": stop, "time": start the clock again, "read": all as lines
		/// name=x,y,w,h in pixels of the game's window, then what the window says.</summary>
		public static string Read(string what)
		{
			if (what == "on" || what == "off" || what == "time")
			{
				watching = what != "off";
				spent = 0;
				events = 0;
				firstFrame = Time.frameCount;
				spots.Clear();
				drawing.Clear();
				return "watching=" + watching;
			}
			var s = new StringBuilder();
			float k = Prefs.UIScale;
			string N(float v) => v.ToString("0.#", CultureInfo.InvariantCulture);
			foreach (KeyValuePair<string, Rect> p in (Time.frameCount - frame <= 1 ? drawing : new Dictionary<string, Rect>()).OrderBy(x => x.Key))
			{
				s.Append("spot ").Append(p.Key).Append('=').Append(N(p.Value.x * k)).Append(',').Append(N(p.Value.y * k)).Append(',').Append(N(p.Value.width * k)).Append(',').Append(N(p.Value.height * k)).Append('\n');
			}
			BenchWindow w = Find.WindowStack.WindowOfType<BenchWindow>();
			s.Append("open=").Append(w != null).Append("\npicker=").Append(Find.WindowStack.IsOpen<BenchPicker>()).Append("\nscreen=").Append(UI.screenWidth).Append(',').Append(UI.screenHeight).Append(',').Append(k.ToString("0.####", CultureInfo.InvariantCulture));
			s.Append("\nerrors=").Append(BenchWindow.Errors).Append("\nreads=").Append(BenchBoard.Reads);
			int frames = Mathf.Max(1, Time.frameCount - firstFrame);
			s.Append("\nms_a_frame=").Append((spent / frames).ToString("0.000", CultureInfo.InvariantCulture)).Append("\nframes=").Append(frames).Append("\nevents=").Append(events);
			w?.Say(s);
			if (Find.Selector?.SingleSelectedThing is IBillGiver giver)
			{
				foreach (Bill b in giver.BillStack.Bills)
				{
					Fields(s, b);
				}
			}
			return s.ToString();
		}

		/// <summary>The fields of a bill as the game keeps them, whatever our window believes.</summary>
		private static void Fields(StringBuilder s, Bill b)
		{
			s.Append("\ngame ").Append(b.billStack.IndexOf(b)).Append("=recipe:").Append(b.recipe.defName).Append(";suspended:").Append(b.suspended).Append(";radius:").Append(Mathf.RoundToInt(b.ingredientSearchRadius))
				.Append(";skill:").Append(b.allowedSkillRange).Append(";pawn:").Append(b.PawnRestriction?.LabelShort).Append(";slaves:").Append(b.SlavesOnly).Append(";allowed:").Append(b.ingredientFilter.AllowedDefCount);
			if (b is Bill_Production m)
			{
				s.Append(";mode:").Append(m.repeatMode.defName).Append(";count:").Append(m.repeatCount).Append(";target:").Append(m.targetCount).Append(";pause:").Append(m.pauseWhenSatisfied).Append(";unpause:").Append(m.unpauseWhenYouHave)
					.Append(";paused:").Append(m.paused).Append(";store:").Append(m.GetStoreMode().defName).Append(";name:").Append(m.RenamableLabel).Append(";equipped:").Append(m.includeEquipped).Append(";hp:").Append(m.hpRange).Append(";quality:").Append(m.qualityRange);
			}
		}
	}
}
