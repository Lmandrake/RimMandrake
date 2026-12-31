using System.Reflection;
using HarmonyLib;
using RimMandrake.Shared;
using UnityEngine;
using Verse;

namespace RimUtinni.MenuShell
{
	// The Menu Shell has one mechanic with a switch: the interface skin. Off gives the game's own colours, buttons and
	// window grounds back at once; nothing is saved into a savegame.
	public class MenuShellSettings : ModSettings
	{
		public bool skinEnabled = true;

		public override void ExposeData()
		{
			base.ExposeData();
			Scribe_Values.Look(ref skinEnabled, "skinEnabled", true);
		}

		public void DoWindowContents(Rect inRect)
		{
			var list = new Listing_Standard { ColumnWidth = inRect.width, maxOneColumn = true };
			list.Begin(inRect);
			bool before = skinEnabled;
			list.CheckboxLabeled("RUT_MenuShell_SkinSwitch".Translate(), ref skinEnabled, "RUT_MenuShell_SkinSwitchTip".Translate());
			list.Label("RUT_MenuShell_SkinScope".Translate(SettingsKitCore.ScopeTag(SettingScope.Now)));
			SettingsKitDrawer.ResetButton(list, () => skinEnabled = true);  // the comparison below applies the shipped value
			if (skinEnabled != before)
			{
				SkinReach.Apply(skinEnabled);
			}
			if (SkinHome.Source == null)
			{
				list.Label("RUT_MenuShell_NoHome".Translate());
			}
			else if (SkinHome.Problem != null)
			{
				list.Label("RUT_MenuShell_BrokenHome".Translate(SkinHome.Problem));
			}
			PatchApplier.DrawNotice(list);
			list.End();
		}
	}

	public class MenuShellMod : Mod
	{
		public static MenuShellSettings settings;

		public MenuShellMod(ModContentPack content) : base(content)
		{
			settings = GetSettings<MenuShellSettings>();
			PatchApplier.Apply(new Harmony("mandrake.rut.menushell"), Assembly.GetExecutingAssembly(), "RimUtinni.MenuShell");
		}

		public override string SettingsCategory()
		{
			return "RUT_MenuShell_SettingsName".Translate();
		}

		public override void DoSettingsWindowContents(Rect inRect)
		{
			settings.DoWindowContents(inRect);
		}
	}
}
