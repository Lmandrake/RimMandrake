// SkinOnWaylith: the ink, the scrollbars and the text fields on RimWorld 1.7. That version does not run on Unity: its own
// engine (Waylith) carries a copy of Unity's GUI class in UnityStubs.dll, and that copy draws a label with
// GUI.contentColor alone, and a scrollbar and a text field as grey rectangles. It never reads the text colour and the
// pictures of a GUI style, so SkinStyles.cs reaches only 1.6. Read in UnityStubs.dll of 1.7.5041 on 2026-12-31.
using System.Reflection;
using HarmonyLib;
using RimMandrake.Shared;
using UnityEngine;
using Verse;

namespace RimUtinni.MenuShell
{
	internal static class SkinOnWaylith
	{
		/// <summary>True when the GUI class is the engine's own copy.</summary>
		public static readonly bool Here = typeof(GUI).Assembly.GetName().Name == "UnityStubs";

		/// <summary>Scrollbars and text fields that were drawn with the skin since the game started (repaint events).</summary>
		public static long Bars, Fields;

		internal static MethodBase OfGUI(string name)
		{
			return Here ? AccessTools.DeclaredMethod(typeof(GUI), name) : null;
		}

		/// <summary>The engine sets the content colour back to white for each event and for each window.</summary>
		internal static void Ink()
		{
			if (Here)
			{
				GUI.contentColor = SkinReach.Active ? SkinHome.Colour(Text.Font == GameFont.Medium ? "heading" : "ink", Color.white) : Color.white;
			}
		}

		internal static bool Draws => SkinReach.Active && Event.current != null && Event.current.type == EventType.Repaint;

		/// <summary>One bar over the grey one: its ground, its track, and its thumb.</summary>
		internal static void Bar(Rect track, Rect thumb)
		{
			Texture2D trackTex = SkinLight.Texture("scrollTrack"), thumbTex = SkinLight.Texture("scrollThumb");
			if (trackTex == null || thumbTex == null)
			{
				return;
			}
			Color was = GUI.color;
			GUI.color = Color.white;
			Widgets.DrawBoxSolid(track, SkinHome.Colour("face", Color.black));
			Widgets.DrawAtlas(track, trackTex);
			Widgets.DrawAtlas(thumb, thumbTex);
			GUI.color = was;
			Bars++;
		}
	}

	[HarmonyPatch(typeof(Text), nameof(Text.StartOfOnGUI))]
	internal static class Patch_Text_StartOfOnGUI
	{
		private static void Postfix()
		{
			SkinOnWaylith.Ink();
		}
	}

	/// <summary>The large letter is for titles: a title is amber, long text is not.</summary>
	[HarmonyPatch(typeof(Text), nameof(Text.Font), MethodType.Setter)]
	internal static class Patch_Text_Font
	{
		private static GameFont was = GameFont.Small;

		private static void Postfix()
		{
			GameFont now = Text.Font;
			if (now != was)
			{
				if (SkinReach.Active && (now == GameFont.Medium || was == GameFont.Medium))
				{
					SkinOnWaylith.Ink();
				}
				was = now;
			}
		}
	}

	[HarmonyPatch(typeof(Window), "InnerWindowOnGUI")]
	internal static class Patch_Window_InnerWindowOnGUI
	{
		private static void Prefix()
		{
			SkinOnWaylith.Ink();
		}
	}

	[HarmonyPatch]
	internal static class Patch_GUI_HandleScrollbars
	{
		private static bool Prepare()
		{
			return SkinOnWaylith.Here;
		}

		private static MethodBase TargetMethod()
		{
			return SkinOnWaylith.OfGUI("HandleScrollbars");
		}

		// The sizes are those of the engine's own method: a bar is 16 wide, and its thumb is never shorter than 20.
		private static void Postfix(Rect position, Rect viewRect, float maxX, float maxY, Vector2 __result)
		{
			if (!SkinOnWaylith.Draws)
			{
				return;
			}
			if (maxY > 0f)
			{
				float size = Mathf.Max(20f, position.height * Mathf.Clamp01(position.height / viewRect.height));
				float at = position.y + __result.y / maxY * (position.height - size);
				SkinOnWaylith.Bar(new Rect(position.xMax - 16f, position.y, 16f, position.height), new Rect(position.xMax - 16f, at, 16f, size));
			}
			if (maxX > 0f)
			{
				float size = Mathf.Max(20f, position.width * Mathf.Clamp01(position.width / viewRect.width));
				float at = position.x + __result.x / maxX * (position.width - size);
				SkinOnWaylith.Bar(new Rect(position.x, position.yMax - 16f, position.width, 16f), new Rect(at, position.yMax - 16f, size, 16f));
			}
		}
	}

	/// <summary>The field that a player types into. The engine draws its grey box only for a style that has a ground, so the
	/// ground is away while it draws the words; the field in use gets a line of full amber.</summary>
	[HarmonyPatch]
	internal static class Patch_GUI_DrawTextFieldChrome
	{
		private static bool Prepare()
		{
			return SkinOnWaylith.Here;
		}

		private static MethodBase TargetMethod()
		{
			return SkinOnWaylith.OfGUI("DrawTextFieldChrome");
		}

		private static void Prefix(Rect rect, bool focused, GUIStyle style, out Texture2D __state)
		{
			__state = null;
			Texture2D field = SkinOnWaylith.Draws && style != null && style.normal.background != null ? SkinLight.Texture("textField") : null;
			if (field == null)
			{
				return;
			}
			Widgets.DrawAtlas(rect, field);
			if (focused)
			{
				Color was = GUI.color;
				GUI.color = SkinHome.Colour("accent", was);
				Widgets.DrawBox(rect);
				GUI.color = was;
			}
			__state = style.normal.background;
			style.normal.background = null;
			SkinOnWaylith.Fields++;
		}

		private static void Finalizer(GUIStyle style, Texture2D __state)
		{
			if (__state != null)
			{
				style.normal.background = __state;
			}
		}
	}
}
