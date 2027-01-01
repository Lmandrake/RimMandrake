// SkinHousing: the grimy housing around each window, with its screws and loose wires. It stands outside the window's edge, so it
// takes no room from the content. A window can draw only inside its own rectangle; so on RimWorld 1.7 each housing is a layer
// of its own that the engine draws just before its window, above the windows below it. The layer takes no click: it is out of
// the list before the engine looks for the window under the mouse.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimMandrake.Shared;
using RimWorld;
using UnityEngine;
using LudeonTK;
using Verse;

namespace RimUtinni.MenuShell
{
	[StaticConstructorOnStartup]
	internal static class SkinHousing
	{
		private const int FirstId = 1555000000;
		private const float BarHeight = 35f;  // MainButtonsRoot.DoButtons

		private sealed class Layer
		{
			public Rect layer, window;
			public Texture2D wires;
			public GUI.WindowFunction draw;
		}

		private static readonly List<Layer> layers = new List<Layer>();
		private static int used;
		private static readonly IList last = AccessTools.Field(typeof(GUI), "_lastWindows")?.GetValue(null) as IList;
		private static readonly FieldInfo idOf = last == null ? null : AccessTools.Field(last.GetType().GetGenericArguments()[0], "Id");

		/// <summary>Housings drawn since the game started, and layers taken out of the way of a click.</summary>
		public static long Drawn, Cleared;

		/// <summary>The engine draws windows in their order and can take a layer back; else the housings lie behind all windows.</summary>
		public static bool Layered => SkinOnWaylith.Here && idOf != null;

		private static Texture2D corners, edgeH, edgeV, wiresTex, wiresWide;
		private static float outer, corner, fade, wiresMinSide, wiresRight, wiresUp, wideSide, wideBy;

		internal static void Build()
		{
			corners = SkinLight.Texture("housingCorners");
			edgeH = SkinLight.Texture("housingEdgeH");
			edgeV = SkinLight.Texture("housingEdgeV");
			wiresTex = SkinLight.Texture("wires");
			wiresWide = SkinLight.Texture("wiresWide");
			wideSide = SkinHome.Number("wideSide", 800f);
			wideBy = SkinHome.Number("wiresWideBy", 1.69f);
			outer = SkinHome.Number("housingDepth", 20f);
			corner = SkinHome.Number("windowFrameCorner", 32f);
			fade = SkinHome.Number("housingFade", 12f);
			wiresMinSide = SkinHome.Number("wiresMinSide", 380f);
			wiresRight = SkinHome.Number("wiresRight", 11f);
			wiresUp = SkinHome.Number("wiresUp", 22f);
		}

		private static bool Draws => SkinReach.Active && corners != null && edgeH != null && edgeV != null && Event.current.type == EventType.Repaint
			&& !Find.UIRoot.screenshotMode.Active;

		/// <summary>The inspect pane and a window that the game makes anew each frame (a tab of the inspect pane) stand under the
		/// pane's tab buttons, which the game draws before every window.</summary>
		private static bool LiesUnderTabs(Window w) => w is IInspectPane || (w is ImmediateWindow && w.layer == WindowLayer.GameUI);

		private static bool Wants(Window w) => w.doWindowBackground && (!w.onlyDrawInDevMode || Prefs.DevMode) && SkinReach.TakesSkin(w)
			&& (w.windowRect.width < UI.screenWidth - 1f || w.windowRect.height < UI.screenHeight - 1f);

		/// <summary>Before any window: the housings that stand under tab buttons, or all of them on an engine without layers.</summary>
		internal static void Before(WindowStack stack)
		{
			used = 0;
			if (!Draws)
			{
				return;
			}
			IList<Window> windows = stack.Windows;
			// a housing ends where the bottom bar begins: the game has drawn the bar already
			bool barBelow = Current.ProgramState == ProgramState.Playing;
			if (barBelow)
			{
				GUI.BeginGroup(new Rect(0f, 0f, UI.screenWidth, UI.screenHeight - BarHeight));
			}
			for (int i = 0; i < windows.Count; i++)
			{
				if ((!Layered || LiesUnderTabs(windows[i])) && Wants(windows[i]))
				{
					Draw(windows[i].windowRect, null);
				}
			}
			if (barBelow)
			{
				GUI.EndGroup();
			}
		}

		/// <summary>Just before the window itself goes to the engine.</summary>
		internal static void Under(Window w)
		{
			if (!Draws || !Layered || LiesUnderTabs(w) || !Wants(w))
			{
				return;
			}
			if (used == layers.Count)
			{
				var made = new Layer();
				made.draw = _ => DrawLayer(made);
				layers.Add(made);
			}
			Layer l = layers[used];
			Rect r = w.windowRect.Rounded();
			Rect layer = r.ExpandedBy(outer);
			l.wires = null;  // a window as tall as the screen would show loose ends with no beginning
			if (r.width >= wideSide && r.xMax + outer + wiresRight * wideBy <= UI.screenWidth && r.y >= wiresUp * wideBy)
			{
				l.wires = wiresWide;
			}
			if (l.wires == null && r.width >= wiresMinSide && r.height >= wiresMinSide / 2f && r.xMax + outer < UI.screenWidth && r.y >= wiresUp)
			{
				l.wires = wiresTex;
			}
			if (l.wires != null)
			{
				float by = l.wires == wiresWide ? wideBy : 1f;
				layer.yMin = Mathf.Min(layer.yMin, r.y - wiresUp * by);
				layer.xMax = Mathf.Max(layer.xMax, r.xMax + outer + wiresRight * by);
			}
			// a window that stands on the bottom bar: its housing ends where the bar begins
			float bar = UI.screenHeight - BarHeight;
			if (Current.ProgramState == ProgramState.Playing && r.yMax <= bar + 1f && layer.yMax > bar)
			{
				layer.yMax = bar;
			}
			l.layer = layer;
			l.window = new Rect(r.x - layer.x, r.y - layer.y, r.width, r.height);
			GUI.Window(FirstId + used, layer, l.draw, "", GUIStyle.none);
			used++;
		}

		private static void DrawLayer(Layer l)
		{
			if (Event.current.type == EventType.Repaint)
			{
				Draw(l.window, l.wires);
			}
		}

		private static void Draw(Rect r, Texture2D wires)
		{
			GUI.color = Color.white;
			float c = SkinReach.WholePixels(outer + corner), run = edgeH.width / 2f, whole = edgeH.height / 4f, d = SkinReach.WholePixels(whole);
			float part = c / (outer + corner) * 0.5f, deep = d / whole * 0.5f;
			Rect h = UIScaling.AdjustRectToUIScaling(r.ExpandedBy(SkinReach.WholePixels(outer)));
			// the edges first: the metal of the corners fades into them
			for (float x = r.x + corner - fade, end = r.xMax - corner + fade, from = run - fade; x < end - 0.01f; from = 0f)
			{
				float w = Mathf.Min(run - from, end - x);
				Widgets.DrawTexturePart(new Rect(x, h.y, w, d), new Rect(from / run, 0f, w / run, deep), edgeH);
				Widgets.DrawTexturePart(new Rect(x, h.yMax - d, w, d), new Rect(from / run, 1f - deep, w / run, deep), edgeH);
				x += w;
			}
			for (float y = r.y + corner - fade, end = r.yMax - corner + fade, from = run - fade; y < end - 0.01f; from = 0f)
			{
				float w = Mathf.Min(run - from, end - y);
				Widgets.DrawTexturePart(new Rect(h.x, y, d, w), new Rect(0f, from / run, deep, w / run), edgeV);
				Widgets.DrawTexturePart(new Rect(h.xMax - d, y, d, w), new Rect(1f - deep, from / run, deep, w / run), edgeV);
				y += w;
			}
			Widgets.DrawTexturePart(new Rect(h.x, h.y, c, c), new Rect(0f, 0f, part, part), corners);
			Widgets.DrawTexturePart(new Rect(h.xMax - c, h.y, c, c), new Rect(1f - part, 0f, part, part), corners);
			Widgets.DrawTexturePart(new Rect(h.x, h.yMax - c, c, c), new Rect(0f, 1f - part, part, part), corners);
			Widgets.DrawTexturePart(new Rect(h.xMax - c, h.yMax - c, c, c), new Rect(1f - part, 1f - part, part, part), corners);
			if (wires != null)
			{
				float w = wires.width, t = wires.height, by = wires == wiresWide ? wideBy : 1f;
				GUI.DrawTexture(new Rect(h.xMax - w + wiresRight * by, r.y - wiresUp * by, w, t), wires);
			}
			Drawn++;
		}

		/// <summary>Before the engine looks for the window under the mouse: no housing stands in the way.</summary>
		internal static void GetOutOfTheWay()
		{
			if (used == 0 || !Layered)
			{
				return;
			}
			for (int i = last.Count - 1; i >= 0; i--)
			{
				int id = (int)idOf.GetValue(last[i]);
				if (id >= FirstId && id < FirstId + layers.Count)
				{
					last.RemoveAt(i);
					Cleared++;
				}
			}
		}
	}

	[HarmonyPatch(typeof(Window), nameof(Window.WindowOnGUI))]
	internal static class Patch_Window_WindowOnGUI
	{
		private static void Prefix(Window __instance)
		{
			SkinHousing.Under(__instance);
		}
	}

	[HarmonyPatch]
	internal static class Patch_GUI_DispatchInputToWindows
	{
		private static bool Prepare()
		{
			return SkinHousing.Layered;
		}

		private static MethodBase TargetMethod()
		{
			return SkinOnWaylith.OfGUI("DispatchInputToWindows");
		}

		private static void Prefix()
		{
			SkinHousing.GetOutOfTheWay();
		}
	}
}
