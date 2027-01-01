// SkinPatches: the draws of the game that read no field the skin could set. Each patch does nothing while the skin is off.
using System.Reflection.Emit;
using System.Reflection;
using System.Linq;
using System;
using System.Collections.Generic;
using HarmonyLib;
using RimMandrake.Shared;
using LudeonTK;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimUtinni.MenuShell
{
	/// <summary>The one call through which every Window of the game and of every mod draws its ground.</summary>
	[HarmonyPatch(typeof(DefaultWindowDrawing), nameof(DefaultWindowDrawing.DoWindowBackground))]
	internal static class Patch_DefaultWindowDrawing_DoWindowBackground
	{
		private static bool Prefix(Rect rect)
		{
			return !SkinReach.DrawWindow(rect);
		}
	}

	[HarmonyPatch(typeof(Widgets), nameof(Widgets.DrawWindowBackground), new[] { typeof(Rect) })]
	internal static class Patch_Widgets_DrawWindowBackground
	{
		private static bool Prefix(Rect rect)
		{
			return !SkinReach.DrawReadout(rect);
		}
	}

	/// <summary>A sunk pane: a plate with a rounded line in place of a flat colour and a box.</summary>
	[HarmonyPatch(typeof(Widgets), nameof(Widgets.DrawMenuSection))]
	internal static class Patch_Widgets_DrawMenuSection
	{
		private static bool Prefix(Rect rect)
		{
			Texture2D pane = SkinReach.Active ? SkinLight.Texture("pane") : null;
			if (pane == null)
			{
				return true;
			}
			GUI.color = Color.white;
			Widgets.DrawAtlas(rect, pane);
			return false;
		}
	}

	/// <summary>Runs once for each event before any window: it catches the styles up with the switch and starts the housings.</summary>
	[HarmonyPatch(typeof(WindowStack), nameof(WindowStack.WindowStackOnGUI))]
	internal static class Patch_WindowStack_WindowStackOnGUI
	{
		private static void Prefix(WindowStack __instance)
		{
			SkinStyles.CatchUp();
			SkinHousing.Before(__instance);
		}
	}

	/// <summary>The open tab of a window is a lit key with dark words. The game draws each tab with one picture and white
	/// words; under the mouse it writes them in yellow, so the lit key is then dark enough for yellow.</summary>
	[HarmonyPatch(typeof(TabRecord), nameof(TabRecord.Draw))]
	internal static class Patch_TabRecord_Draw
	{
		private static readonly AccessTools.FieldRef<Texture2D> Atlas = AccessTools.StaticFieldRefAccess<Texture2D>(AccessTools.Field(typeof(TabRecord), "TabAtlas"));

		internal struct Kept
		{
			public Texture2D atlas;
			public Color? label;
		}

		private static void Prefix(TabRecord __instance, Rect rect, out Kept __state)
		{
			__state = default(Kept);
			if (!SkinReach.Active || !__instance.Selected)
			{
				return;
			}
			Rect words = rect;
			words.width -= 10f;  // the part that the game itself asks for the mouse
			bool over = Mouse.IsOver(words);
			Texture2D lit = SkinLight.Texture(over ? "tabLitOver" : "tabLit");
			if (lit == null)
			{
				return;
			}
			__state.atlas = Atlas();
			__state.label = __instance.labelColor;
			Atlas() = lit;
			if (!over && !__instance.labelColor.HasValue)
			{
				__instance.labelColor = SkinHome.Colour("inkOnLit", Color.black);
			}
		}

		private static void Finalizer(TabRecord __instance, Kept __state)
		{
			if (__state.atlas != null)
			{
				Atlas() = __state.atlas;
				__instance.labelColor = __state.label;
			}
		}
	}

	/// <summary>The key of the open tab on the bottom bar is lit. A key with words is lit whole and its words are dark; a key
	/// with a pale sign glows under the sign, so the sign stays readable.</summary>
	[HarmonyPatch(typeof(MainButtonWorker), nameof(MainButtonWorker.DoButton))]
	internal static class Patch_MainButtonWorker_DoButton
	{
		internal static bool darkWords;

		private static void Prefix(MainButtonWorker __instance, out Texture2D __state)
		{
			__state = null;
			if (!SkinReach.Active || Find.MainTabsRoot == null || Find.MainTabsRoot.OpenTab != __instance.def)
			{
				return;
			}
			bool words = __instance.def.Icon == null;
			Texture2D lit = SkinLight.Texture(words ? "buttonQuietLit" : "buttonClick");
			if (lit == null)
			{
				return;
			}
			__state = Widgets.ButtonSubtleAtlas;
			SubtleAtlas.Ref() = lit;
			darkWords = words;
		}

		/// <summary>The small picture on a key of the bar: white in the game, amber here.</summary>
		private static void DrawIcon(Rect rect, Texture icon)
		{
			Color kept = GUI.color;
			if (SkinReach.Active)
			{
				GUI.color = SkinHome.Colour("key", Color.white);
			}
			GUI.DrawTexture(rect, icon);
			GUI.color = kept;
		}

		private static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> code) =>
			code.MethodReplacer(AccessTools.Method(typeof(GUI), nameof(GUI.DrawTexture), new[] { typeof(Rect), typeof(Texture) }), AccessTools.Method(typeof(Patch_MainButtonWorker_DoButton), nameof(DrawIcon)));

		private static void Finalizer(Texture2D __state)
		{
			darkWords = false;
			if (__state != null)
			{
				SubtleAtlas.Ref() = __state;
			}
		}
	}

	internal static class SubtleAtlas
	{
		internal static readonly AccessTools.FieldRef<Texture2D> Ref = AccessTools.StaticFieldRefAccess<Texture2D>(AccessTools.Field(typeof(Widgets), "ButtonSubtleAtlas"));
	}

	[HarmonyPatch(typeof(Widgets), nameof(Widgets.ButtonTextSubtle))]
	internal static class Patch_Widgets_ButtonTextSubtle
	{
		private static void Prefix(ref Color? labelColor)
		{
			if (SkinReach.Active && !labelColor.HasValue)
			{
				labelColor = Patch_MainButtonWorker_DoButton.darkWords ? SkinHome.Colour("inkOnLit", Color.black) : SkinHome.Colour("key", Color.white);
			}
		}
	}

	/// <summary>The cards of an ideoligion's precepts: the game writes three greys in its code.</summary>
	[HarmonyPatch(typeof(IdeoUIUtility), nameof(IdeoUIUtility.GetBackgroundColor))]
	internal static class Patch_IdeoUIUtility_GetBackgroundColor
	{
		private static void Postfix(PreceptImpact impact, ref Color __result)
		{
			if (SkinReach.Active)
			{
				__result = SkinHome.Colour(impact == PreceptImpact.High ? "cardHigh" : impact == PreceptImpact.Medium ? "cardMedium" : "cardLow", __result);
			}
		}
	}

	/// <summary>The ground of a graph (the history tab): the game fills it with a grey-blue from its code, then draws the
	/// measures, then the curves.</summary>
	[HarmonyPatch(typeof(SimpleCurveDrawer), nameof(SimpleCurveDrawer.DrawCurveMeasures))]
	internal static class Patch_SimpleCurveDrawer_DrawCurveMeasures
	{
		private static void Prefix(Rect graphRect)
		{
			if (SkinReach.Active)
			{
				Widgets.DrawBoxSolid(graphRect, SkinHome.Colour("barBack", Color.black));
				GUI.color = SkinHome.Colour("line", Color.grey);
				Widgets.DrawBox(graphRect);
				GUI.color = Color.white;
			}
		}

		// The game writes the grey of the measure lines and the grey of their numbers in its code, three parts each.
		private static float Line(int part) => SkinReach.Active ? SkinHome.Colour("line", Color.grey)[part] : 0.45f;

		private static float Words(int part) => SkinReach.Active ? SkinHome.Colour("quiet", Color.white)[part] : 0.7f;

		private static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> code) =>
			InCode.Parts(InCode.Parts(code, 0.45f, typeof(Patch_SimpleCurveDrawer_DrawCurveMeasures), nameof(Line)), 0.7f, typeof(Patch_SimpleCurveDrawer_DrawCurveMeasures), nameof(Words));
	}

	/// <summary>The words of a key are amber, and the key that carries a window's main act is lit: amber light, dark words.
	/// The game draws every key with one picture and white words.</summary>
	[HarmonyPatch(typeof(Widgets), "ButtonTextWorker")]
	internal static class Patch_Widgets_ButtonTextWorker
	{
		private static readonly AccessTools.FieldRef<Texture2D> Atlas = AccessTools.StaticFieldRefAccess<Texture2D>(AccessTools.Field(typeof(Widgets), "ButtonBGAtlas"));
		private static readonly HashSet<string> main = new HashSet<string>();
		private static LoadedLanguage mainOf;

		/// <summary>The bench window draws the words of its keys itself and says which key is the bright one.</summary>
		internal static bool Lit;

		internal struct Kept
		{
			public bool set;
			public Color ink;
			public Texture2D atlas;
		}

		private static bool IsMain(string label)
		{
			if (mainOf != LanguageDatabase.activeLanguage)
			{
				mainOf = LanguageDatabase.activeLanguage;
				main.Clear();
				foreach (string key in new[] { "AcceptButton", "OK", "Confirm", "AddBill", "Accept", "Start" })
				{
					if (key.CanTranslate())
					{
						main.Add(key.Translate().RawText);
					}
				}
			}
			return label != null && main.Contains(label);
		}

		private static void Prefix(Rect rect, string label, bool drawBackground, bool active, out Kept __state)
		{
			__state = default(Kept);
			if (!SkinReach.Active || !drawBackground || Event.current.type != EventType.Repaint)
			{
				return;
			}
			__state.set = true;
			__state.ink = GUI.contentColor;
			Texture2D lit = active && GUI.color == Color.white && (Lit || IsMain(label)) && !Mouse.IsOver(rect) ? SkinLight.Texture("buttonLit") : null;
			if (lit != null)
			{
				__state.atlas = Atlas();
				Atlas() = lit;
			}
			GUI.contentColor = SkinHome.Colour(lit != null ? "inkOnLit" : "key", Color.white);
		}

		private static void Finalizer(Kept __state)
		{
			if (__state.set)
			{
				GUI.contentColor = __state.ink;
				if (__state.atlas != null)
				{
					Atlas() = __state.atlas;
				}
			}
		}
	}

	/// <summary>The bars of the inspect pane. The game fills a bar that means nothing special (no schedule, no area) with a
	/// light grey under white words; it gets the calm amber. An area or a schedule with a colour of its own keeps it.</summary>
	[HarmonyPatch(typeof(WidgetRow), nameof(WidgetRow.FillableBar))]
	[StaticConstructorOnStartup]
	internal static class Patch_WidgetRow_FillableBar
	{
		private static Texture2D calm;

		private static void Prefix(ref Texture2D fillTex)
		{
			if (SkinReach.Active && (fillTex == BaseContent.GreyTex || fillTex == TimeAssignmentDefOf.Anything.ColorTexture))
			{
				fillTex = calm ?? (calm = SkinLight.Texture("barFill") ?? BaseContent.GreyTex);
			}
		}

		private static void Postfix(Rect __result)
		{
			if (SkinReach.Active)
			{
				GUI.color = SkinHome.Colour("line", Color.grey);
				Widgets.DrawBox(__result);
				GUI.color = Color.white;
			}
		}
	}

	/// <summary>The metal lip above the keys of the bottom bar.</summary>
	[HarmonyPatch(typeof(MainButtonsRoot), nameof(MainButtonsRoot.MainButtonsOnGUI))]
	internal static class Patch_MainButtonsRoot_MainButtonsOnGUI
	{
		private static void Postfix()
		{
			Texture2D lip = SkinReach.Active && Event.current.type == EventType.Repaint ? SkinLight.Texture("barLip") : null;
			if (lip == null)
			{
				return;
			}
			float run = lip.width / 2f, h = lip.height / 2f;
			for (float x = 0f; x < UI.screenWidth; x += run)
			{
				GUI.DrawTexture(new Rect(x, UI.screenHeight - 35f, run, h), lip);
			}
		}
	}

	/// <summary>A dark plate behind the clock, the weather and the small switches at the lower right. The game lays their rows
	/// from the bar upwards and then hands the height that is left to the letters; the plate takes the height of the last
	/// frame.</summary>
	[HarmonyPatch(typeof(GlobalControls), nameof(GlobalControls.GlobalControlsOnGUI))]
	internal static class Patch_GlobalControls_GlobalControlsOnGUI
	{
		internal static float top = -1f;

		private static void Prefix()
		{
			if (Event.current.type == EventType.Layout)
			{
				return;  // the game lays no rows in this event, so the height of the last one stands
			}
			if (SkinReach.Active && top > 0f && Event.current.type == EventType.Repaint)
			{
				float width = SkinHome.Number("clockPlateWidth", 158f);
				Widgets.DrawBoxSolid(new Rect(UI.screenWidth - width, top, width, UI.screenHeight - 35f - top), SkinHome.Colour("clockPlate", Color.clear));
			}
			top = -1f;
		}
	}

	[HarmonyPatch(typeof(LetterStack), nameof(LetterStack.LettersOnGUI))]
	internal static class Patch_LetterStack_LettersOnGUI
	{
		private static void Prefix(float baseY)
		{
			Patch_GlobalControls_GlobalControlsOnGUI.top = baseY + 4f;
		}
	}

	/// <summary>A box of the research tree is a filled rectangle with a smaller one on it. At an interface scale under 1 its line is
	/// thinner than a pixel of the screen and some sides vanish; here the box and its line are whole pixels.</summary>
	[HarmonyPatch(typeof(Widgets), nameof(Widgets.CustomButtonText))]
	internal static class Patch_Widgets_CustomButtonText
	{
		private static void Prefix(ref Rect rect, ref float borderSize)
		{
			if (SkinReach.Active && Prefs.UIScale < 1f && Event.current.type == EventType.Repaint)
			{
				rect = UIScaling.AdjustRectToUIScaling(rect);
				borderSize = Mathf.Max(1f, Mathf.Round(borderSize * Prefs.UIScale)) / Prefs.UIScale;
			}
		}
	}

	/// <summary>A number that the game writes in its code, replaced by one that the skin answers.</summary>
	internal static class InCode
	{
		/// <summary>The first three uses of `number` become calls of `answer`(0), (1), (2): the parts of a colour.</summary>
		internal static IEnumerable<CodeInstruction> Parts(IEnumerable<CodeInstruction> code, float number, Type type, string answer)
		{
			int part = 0;
			foreach (CodeInstruction c in code)
			{
				if (part < 3 && c.opcode == OpCodes.Ldc_R4 && Equals(c.operand, number))
				{
					c.opcode = OpCodes.Ldc_I4;
					c.operand = part++;
					yield return c;
					yield return new CodeInstruction(OpCodes.Call, AccessTools.Method(type, answer));
				}
				else
				{
					yield return c;
				}
			}
		}
	}

	/// <summary>The flames in a box of the Work tab say what a colonist loves to do. The game draws them at 0.4, which is lost on
	/// black glass.</summary>
	[HarmonyPatch(typeof(WidgetsWork), "DrawWorkBoxBackground")]
	internal static class Patch_WidgetsWork_DrawWorkBoxBackground
	{
		private static float Strength(int part) => SkinReach.Active ? 1f : 0.4f;

		private static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> code) =>
			InCode.Parts(code, 0.4f, typeof(Patch_WidgetsWork_DrawWorkBoxBackground), nameof(Strength));
	}

	/// <summary>The small switches at the lower right are grey pictures in the game; here they are amber.</summary>
	[HarmonyPatch(typeof(WidgetRow), nameof(WidgetRow.ToggleableIcon))]
	internal static class Patch_WidgetRow_ToggleableIcon
	{
		internal static bool now;

		private static void Prefix() => now = SkinReach.Active;

		private static void Finalizer() => now = false;
	}

	[HarmonyPatch]
	internal static class Patch_Widgets_ButtonImage
	{
		private static MethodBase TargetMethod() => AccessTools.GetDeclaredMethods(typeof(Widgets)).First(m => m.Name == nameof(Widgets.ButtonImage)
			&& m.GetParameters().Any(p => p.Name == "baseColor") && m.GetParameters().Any(p => p.Name == "mouseoverColor"));

		private static void Prefix(ref Color baseColor)
		{
			if (Patch_WidgetRow_ToggleableIcon.now)
			{
				baseColor = SkinHome.Colour("key", baseColor);
			}
		}
	}

	/// <summary>An answer under a letter or a talk is bare text in the game; here it is a key, as every other button is.</summary>
	[HarmonyPatch(typeof(DiaOption), nameof(DiaOption.OptOnGUI))]
	internal static class Patch_DiaOption_OptOnGUI
	{
		private const float Above = 3.5f;   // the game leaves 7 between two answers

		private static void Prefix(ref Rect rect, string ___text, bool ___disabled, Dialog_InfoCard.Hyperlink ___hyperlink)
		{
			if (!SkinReach.Active)
			{
				return;
			}
			rect.y += Above;
			if (Event.current.type != EventType.Repaint || ___disabled || ___hyperlink.def != null)
			{
				return;
			}
			var key = new Rect(rect.x - 10f, rect.y - Above, Mathf.Min(Text.CalcSize(___text).x, rect.width) + 20f, Text.CalcHeight(___text, rect.width) + Above * 2f);
			Texture2D look = SkinLight.Texture(Mouse.IsOver(key) ? "buttonOver" : "button");
			if (look != null)
			{
				GUI.color = Color.white;
				Widgets.DrawAtlas(key, look);
			}
		}
	}

	/// <summary>The orders beside the inspect pane start clear of its housing.</summary>
	[HarmonyPatch(typeof(GizmoGridDrawer), nameof(GizmoGridDrawer.DrawGizmoGrid))]
	internal static class Patch_GizmoGridDrawer_DrawGizmoGrid
	{
		private static void Prefix(ref float startX)
		{
			if (SkinReach.Active)
			{
				startX += SkinHome.Number("ordersRight", 10f);
			}
		}
	}
}
