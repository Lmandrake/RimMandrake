using System.Reflection;
using HarmonyLib;
using RimMandrake.Shared;
using UnityEngine;
using Verse;

namespace RimUtinni.MenuShell
{
	// The Menu Shell has two mechanics, each with a plain switch: the interface skin and the window of a work bench. Off gives the
	// game's own look, or its own bill window, back at once; nothing is saved into a savegame. A slider sets how strong the light is.
	public class MenuShellSettings : ModSettings
	{
		public bool skinEnabled = true;
		public bool benchWindow = true;
		public float glow = -1f;  // 0 to 1; under 0: the strength that the home ships

		public override void ExposeData()
		{
			base.ExposeData();
			Scribe_Values.Look(ref skinEnabled, "skinEnabled", true);
			Scribe_Values.Look(ref benchWindow, "benchWindow", true);
			Scribe_Values.Look(ref glow, "glow", -1f);
		}

		public void DoWindowContents(Rect inRect)
		{
			var list = new Listing_Standard { ColumnWidth = inRect.width, maxOneColumn = true };
			list.Begin(inRect);
			bool before = skinEnabled;
			list.CheckboxLabeled("RUT_MenuShell_SkinSwitch".Translate(), ref skinEnabled, "RUT_MenuShell_SkinSwitchTip".Translate());
			list.Label("RUT_MenuShell_SkinScope".Translate(SettingsKitCore.ScopeTag(SettingScope.Now)));
			if (skinEnabled)
			{
				float now = glow >= 0f ? glow : SkinReach.ShippedGlow;
				list.Label("RUT_MenuShell_Glow".Translate(now.ToStringPercent()), -1f, "RUT_MenuShell_GlowTip".Translate());
				float asked = Mathf.Round(list.Slider(now, 0f, 1f) * 20f) / 20f;
				if (!Mathf.Approximately(asked, now))
				{
					glow = asked;
				}
			}
			list.CheckboxLabeled("RUT_Bench_Switch".Translate(), ref benchWindow, "RUT_Bench_SwitchTip".Translate());
			SettingsKitDrawer.ResetButton(list, () => { skinEnabled = true; benchWindow = true; glow = -1f; });  // the lines below apply the shipped values
			if (skinEnabled != before)
			{
				SkinReach.Apply(skinEnabled);
			}
			if (!Input.GetMouseButton(0))
			{
				SkinReach.ApplyGlow();  // about forty pictures are mixed again: once, when the player lets the slider go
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

		public override void WriteSettings()
		{
			base.WriteSettings();
			SkinReach.ApplyGlow();  // the window was closed while the slider was held
		}

		public override void DoSettingsWindowContents(Rect inRect)
		{
			settings.DoWindowContents(inRect);
		}
	}
}
