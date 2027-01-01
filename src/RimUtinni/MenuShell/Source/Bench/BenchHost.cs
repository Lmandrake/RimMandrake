// BenchHost: how the bench window works with the other mods that touch the game's bill window.
//   - It gets the list of what can be made from the game's own tab, after every other mod has added to it: the tab is run once,
//     without drawing, up to BillStack.DoListing. When another mod takes the list away before that, our window steps back.
//   - What other mods draw beside the game's list and on a bill (they patch the same methods) is drawn in two strips of our window:
//     the game's own part of the method is left out, and the part of the other mods runs.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimUtinni.MenuShell
{
	internal static class BenchHost
	{
		internal const string Us = "mandrake.rut.menushell";

		internal static readonly MethodInfo Listing = AccessTools.Method(typeof(BillStack), nameof(BillStack.DoListing)), FillTab = AccessTools.Method(typeof(InspectTabBase), "FillTab"),
			FillBills = AccessTools.Method(typeof(ITab_Bills), "FillTab"), Row = AccessTools.Method(typeof(Bill), nameof(Bill.DoInterface)), Config = AccessTools.Method(typeof(Bill), "DoConfigInterface"),
			ConfigMake = AccessTools.Method(typeof(Bill_Production), "DoConfigInterface"), Status = AccessTools.Method(typeof(Bill), nameof(Bill.DoStatusLineInterface)),
			Dialog = AccessTools.Method(typeof(Dialog_BillConfig), nameof(Dialog_BillConfig.DoWindowContents)), GetDialog = AccessTools.Method(typeof(Bill_Production), "GetBillDialog"),
			Size = AccessTools.Method(typeof(InspectTabBase), "UpdateSize"), Pane = AccessTools.Method(typeof(Dialog_BillConfig), "DoIngredientConfigPane"),
			Who = AccessTools.Method(typeof(Dialog_BillConfig), "GeneratePawnRestrictionOptions"), Where = AccessTools.Method(typeof(Dialog_BillConfig), "FillOutputDropdownOptions");

		internal static readonly AccessTools.FieldRef<ITab_Bills, Bill> Over = AccessTools.FieldRefAccess<ITab_Bills, Bill>("mouseoverBill");
		internal static readonly AccessTools.FieldRef<InspectTabBase, Vector2> SizeOf = AccessTools.FieldRefAccess<InspectTabBase, Vector2>("size");

		// what ours does better in its own way, so that the copy of the other mod is left out: the recipe list beside the bills
		// (ours is Add a bill), the change of the list of recipes (it reaches us through the list), the drag of a bill
		private static readonly string[] sameThing = { "Dubwise.DubsMintMenus", "PeteTimesSix.ResearchReinvented" };
		private const string dragOfRows = "falconne.BWM";  // Better Workbench Management adds only the drag to a whole row

		private static readonly Dictionary<MethodInfo, List<string>> others = new Dictionary<MethodInfo, List<string>>();
		private static readonly HashSet<Type> stepsBack = new HashSet<Type>();

		// ------------------------------------------------------------------------------------------------ the list of recipes
		internal static bool Catching { get; private set; }
		internal static bool Hosting { get; private set; }
		private static BillStack caught;
		private static Func<List<FloatMenuOption>> caughtMaker;

		internal static void Caught(BillStack stack, Func<List<FloatMenuOption>> maker)
		{
			caught = stack;
			caughtMaker = maker;
		}

		/// <summary>Why the game's own window stays for this kind of tab; null when ours takes it.</summary>
		internal static bool StepsBack(ITab_Bills tab)
		{
			Type type = tab.GetType();
			if (stepsBack.Contains(type))
			{
				return true;
			}
			if (AccessTools.Method(type, "FillTab").DeclaringType != typeof(ITab_Bills))
			{
				Back(type, "it draws its tab by itself");
				return true;
			}
			return false;
		}

		internal static void Back(Type type, string why)
		{
			if (stepsBack.Add(type))
			{
				Log.Message("[RimUtinni.MenuShell] the bench window steps back for " + type.FullName + ": " + why + ".");
			}
		}

		/// <summary>Runs the game's tab up to its list, in the event that draws nothing. Null: it never came to the list.</summary>
		internal static Func<List<FloatMenuOption>> Catch(ITab_Bills tab, BillStack stack)
		{
			caught = null;
			caughtMaker = null;
			Catching = true;
			try
			{
				FillTab.Invoke(tab, null);
			}
			catch (Exception e)
			{
				Log.WarningOnce("[RimUtinni.MenuShell] the bills tab could not be asked for its recipes: " + (e.InnerException ?? e), 771200433);
			}
			finally
			{
				Catching = false;
				Text.Font = GameFont.Small;
				Text.Anchor = TextAnchor.UpperLeft;
				GUI.color = Color.white;
			}
			return caught == stack ? caughtMaker : null;
		}

		// ------------------------------------------------------------------------------------------------ the other mods
		/// <summary>The mods that patched one of the game's methods, by name; empty when there is none.</summary>
		internal static List<string> Others(MethodInfo method)
		{
			if (!others.TryGetValue(method, out List<string> names))
			{
				names = new List<string>();
				Patches p = method == null ? null : Harmony.GetPatchInfo(method);
				if (p != null)
				{
					foreach (Patch x in p.Prefixes.Concat(p.Postfixes).Concat(p.Transpilers).Concat(p.Finalizers))
					{
						if (x.owner != Us && !sameThing.Contains(x.owner) && !(method == Row && x.owner.Equals(dragOfRows, StringComparison.OrdinalIgnoreCase)))
						{
							string name = LoadedModManager.RunningModsListForReading.FirstOrDefault(m => m.assemblies.loadedAssemblies.Contains(x.PatchMethod.DeclaringType.Assembly))?.Name ?? x.owner;
							if (!names.Contains(name)) names.Add(name);
						}
					}
				}
				others[method] = names;
			}
			return names;
		}

		/// <summary>Another mod rewrote the game's limit of 15 bills inside the list, so the limit is not ours to keep.</summary>
		internal static bool NoLimit
		{
			get
			{
				if (!noLimit.HasValue)
				{
					Patches p = Harmony.GetPatchInfo(Listing);
					noLimit = p != null && p.Transpilers.Any(t => t.owner != Us);
				}
				return noLimit.Value;
			}
		}

		private static bool? noLimit;

		internal static bool Full(BillStack stack) => stack.Count >= BillStack.MaxCount && !NoLimit;

		/// <summary>Draws a part of something made for another place: the part that starts at `from` comes into `strip`. Outside the
		/// strip it is neither seen nor pressed.</summary>
		internal static void Strip(Rect strip, Vector2 from, Vector2 size, bool othersOnly, Action draw)
		{
			Event e = Event.current;
			bool inside = Mouse.IsOver(strip);
			bool activeDrag = GUIUtility.hotControl != 0 && (e.type == EventType.MouseDrag || e.type == EventType.MouseUp);
			bool activeKey = GUIUtility.keyboardControl != 0 && (e.type == EventType.KeyDown || e.type == EventType.KeyUp);
			if (!inside && e.type != EventType.Repaint && e.type != EventType.Layout && !activeDrag && !activeKey)
			{
				return;
			}
			Vector2 mouse = e.mousePosition;
			bool hideMouse = !inside && (othersOnly || !(GUIUtility.hotControl != 0 && e.type == EventType.MouseDrag));
			if (hideMouse)
			{
				e.mousePosition = new Vector2(-9999f, -9999f);
			}
			bool was = Hosting;
			Hosting = othersOnly;
			GUI.BeginGroup(strip);
			GUI.BeginGroup(new Rect(-from.x, -from.y, size.x, size.y));
			try
			{
				draw();
			}
			catch (Exception x)
			{
				Log.ErrorOnce("[RimUtinni.MenuShell] a part of another mod could not be drawn in the bench window: " + (x.InnerException ?? x), 771200434);
			}
			finally
			{
				GUI.EndGroup();
				GUI.EndGroup();
				Hosting = was;
				Text.Font = GameFont.Small;
				Text.Anchor = TextAnchor.UpperLeft;
				GUI.color = Color.white;
				if (hideMouse)
				{
					e.mousePosition = mouse;
				}
			}
		}

		internal static bool Overrides(Bill bill, MethodInfo method) => AccessTools.Method(bill.GetType(), method.Name).DeclaringType.Assembly != typeof(Bill).Assembly;
	}

	/// <summary>The bills tab of a bench opens our window in place of the small tab over the inspect pane.</summary>
	[HarmonyPatch(typeof(InspectTabBase), nameof(InspectTabBase.DoTabGUI))]
	internal static class Patch_InspectTabBase_DoTabGUI
	{
		private static bool Prefix(InspectTabBase __instance) => !(__instance is ITab_Bills tab && BenchWindow.Takes(tab));
	}

	/// <summary>The list of bills itself: the bench window asks it for the recipes, and every other caller (the operations of a patient,
	/// a tab of another mod) gets the same rows in its own place. Last, so that other mods have said what can be made.</summary>
	[HarmonyPatch(typeof(BillStack), nameof(BillStack.DoListing))]
	internal static class Patch_BillStack_DoListing
	{
		[HarmonyPriority(Priority.Last)]
		private static bool Prefix(BillStack __instance, Rect rect, Func<List<FloatMenuOption>> recipeOptionsMaker, ref Vector2 scrollPosition, ref float viewHeight, ref Bill __result)
		{
			if (BenchHost.Catching || BenchHost.Hosting)
			{
				if (BenchHost.Catching)
				{
					BenchHost.Caught(__instance, recipeOptionsMaker);
				}
				__result = null;
				return false;
			}
			return !BenchSmallList.Draw(__instance, rect, recipeOptionsMaker, ref scrollPosition, ref viewHeight, ref __result);
		}
	}

	/// <summary>In a strip of our window the game's own part of a row stays out; what other mods add to it is drawn.</summary>
	[HarmonyPatch]
	internal static class Patch_Bill_RowsInAStrip
	{
		private static IEnumerable<MethodBase> TargetMethods()
		{
			yield return BenchHost.Config;
			yield return BenchHost.ConfigMake;
		}

		[HarmonyPriority(Priority.Last)]
		private static bool Prefix() => !BenchHost.Hosting;
	}

	[HarmonyPatch(typeof(Bill), nameof(Bill.DoInterface))]
	internal static class Patch_Bill_DoInterface
	{
		[HarmonyPriority(Priority.Last)]
		private static bool Prefix(float x, float y, float width, ref Rect __result)
		{
			if (BenchHost.Hosting)
			{
				__result = new Rect(x, y, width, 53f);
			}
			return !BenchHost.Hosting;
		}
	}
}
