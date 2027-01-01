# Colours of their own: the windows that do not take the one skin yet

The law: `design/specs/2026-12-31-jawa-interface/one_skin.md`, the section on the law for every window. Each line below is a line of
C# that draws interface with a colour of its own. Repair a file when it is next touched: write
`SkinHome.Colour("<name in skin.xml>", <the colour it has today>)`, or say on the line why the colour is no part of the look
(`// SKIN_COLOUR_WHY: <reason>`).

Written by `python3 src/RimMandrake/Utils/interface_colour_check.py --write-page`; the check reads this page. Enforced by:
`src/RimMandrake/Utils/interface_colour_check.py` at `./publish`: a colour that is not on this page is refused.

## The files

| file | lines |
|---|---|
| src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs | 24 |
| src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs | 11 |
| src/RimMandrake/BiomesShell/Source/RM_WorldAsteroids.cs | 7 |
| src/RimMandrake/FlowWorks/Source/Designator_RM_DigControls.cs | 4 |
| src/RimMandrake/BiomesShell/Source/RM_WorldSettlements.cs | 3 |
| src/RimMandrake/Stillsand/Source/RM_StillsandMod.cs | 3 |
| src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchReviewLabels.cs | 3 |
| src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStationPosts.cs | 3 |
| src/RimMandrake/BiomesShell/Source/RM_BiomesMod.cs | 2 |
| src/RimMandrake/CreatureBehaviors/Source/RM_Gizmo_SunLoad.cs | 2 |
| src/RimMandrake/FlowWorks/Source/Drilling/Building_LiquidDrill.cs | 2 |
| src/RimMandrake/SolarMirrors/Source/RM_CompMirror.cs | 2 |
| src/RimMandrake/BiomesShell/Source/RM_PlaceSigns.cs | 1 |
| src/RimMandrake/BiomesShell/Source/RM_WorldEffects.cs | 1 |
| src/RimMandrake/Cauldron/Source/RM_VexxissPrints.cs | 1 |
| src/RimMandrake/DivingInteraction/Source/Dialog_OfferToElder.cs | 1 |
| src/RimMandrake/FlowWorks/Source/Designator_DigCanal.cs | 1 |
| src/RimMandrake/GimmeSomeSlack/Source/GimmeSomeSlackMod.cs | 1 |
| src/RimMandrake/GravshipLanding/Source/Patches_LandingRule.cs | 1 |
| src/RimMandrake/_Shared/HarmonyResilience/PatchApplier.cs | 1 |
| src/RimMandrake/_Shared/SettingsKit/SettingsKitMastersDrawer.cs | 1 |
| src/RimUtinni/Atlas/Source/Dialog_AtlasLore.cs | 1 |

## The lines

| file | times | line |
|---|---|---|
| `src/RimMandrake/BiomesShell/Source/RM_BiomesMod.cs` | 1 | `GUI.color = Color.gray;` |
| `src/RimMandrake/BiomesShell/Source/RM_BiomesMod.cs` | 1 | `GUI.color = ready ? Color.white : Color.gray;` |
| `src/RimMandrake/BiomesShell/Source/RM_PlaceSigns.cs` | 1 | `GUI.color = new Color(light, light, Mathf.Lerp(light, 1f, 0.2f), (float)faded[i] * air);` |
| `src/RimMandrake/BiomesShell/Source/RM_WorldAsteroids.cs` | 1 | `GUI.color = obj.HiddenBehindTerrainNow() ? new Color(1f, 1f, 1f, 0.35f) : Color.white;` |
| `src/RimMandrake/BiomesShell/Source/RM_WorldAsteroids.cs` | 1 | `if (((MapParent)o).HasMap) return new Color(0.25f, 0.95f, 0.35f, 0.8f);` |
| `src/RimMandrake/BiomesShell/Source/RM_WorldAsteroids.cs` | 1 | `if (Find.WorldSelector.IsSelected(o)) return new Color(0.80f, 0.90f, 1f, 0.85f);` |
| `src/RimMandrake/BiomesShell/Source/RM_WorldAsteroids.cs` | 1 | `if (search != null && search.CommonSearchWidget.filter.Text.Length >= 1 && search.IsListed(o)) return new Color(1f, 0.85f, 0.15f, 1f);` |
| `src/RimMandrake/BiomesShell/Source/RM_WorldAsteroids.cs` | 1 | `if (targeter.IsTargeting && o == under) return new Color(1f, 0.92f, 0.70f, 0.75f + 0.25f * Mathf.Sin(Time.realtimeSinceStartup * 8f));` |
| `src/RimMandrake/BiomesShell/Source/RM_WorldAsteroids.cs` | 1 | `ore = l.ore ?? (mined?.stuffProps != null ? mined.stuffProps.color : ore?.graphicData?.colorTwo ?? new Color(0.8f, 0.8f, 0.8f)),` |
| `src/RimMandrake/BiomesShell/Source/RM_WorldAsteroids.cs` | 1 | `return o == under ? new Color(0.80f, 0.90f, 1f, 1f) : Color.clear;` |
| `src/RimMandrake/BiomesShell/Source/RM_WorldEffects.cs` | 1 | `if (here[i]) { RM_WorldEffectDef.Tint t = def.tints.Find(x => x.biome == g.biome[i]); if (t != null) tint[i] = new Color(t.colour.r, t.colour.g, t.colour.b, t.kind); }` |
| `src/RimMandrake/BiomesShell/Source/RM_WorldSettlements.cs` | 1 | `GUI.color = new Color(0f, 0f, 0f, 0.55f * show);` |
| `src/RimMandrake/BiomesShell/Source/RM_WorldSettlements.cs` | 1 | `GUI.color = obj.HiddenBehindTerrainNow() ? new Color(1f, 1f, 1f, 0.35f) : Color.white;` |
| `src/RimMandrake/BiomesShell/Source/RM_WorldSettlements.cs` | 1 | `p.seal.SetVector("_Light", Four(l?.windows ?? Color.black, 0f));` |
| `src/RimMandrake/Cauldron/Source/RM_VexxissPrints.cs` | 1 | `Widgets.DrawBoxSolid(r, new Color(0f, 0f, 0f, 0.65f));` |
| `src/RimMandrake/CreatureBehaviors/Source/RM_Gizmo_SunLoad.cs` | 1 | `private static readonly Texture2D EmptyTex = SolidColorMaterials.NewSolidColorTexture(new Color(0.15f, 0.12f, 0.10f));` |
| `src/RimMandrake/CreatureBehaviors/Source/RM_Gizmo_SunLoad.cs` | 1 | `private static readonly Texture2D FillTex = SolidColorMaterials.NewSolidColorTexture(new Color(0.85f, 0.45f, 0.15f));` |
| `src/RimMandrake/DivingInteraction/Source/Dialog_OfferToElder.cs` | 1 | `GUI.color = novel ? new Color(0.85f, 0.95f, 0.7f) : new Color(0.6f, 0.6f, 0.6f);` |
| `src/RimMandrake/FlowWorks/Source/Designator_DigCanal.cs` | 1 | `Widgets.DrawBoxSolid(r, new Color(0f, 0f, 0f, 0.6f));` |
| `src/RimMandrake/FlowWorks/Source/Designator_RM_DigControls.cs` | 1 | `Widgets.DrawBoxSolid(r, new Color(0f, 0f, 0f, 0.72f));` |
| `src/RimMandrake/FlowWorks/Source/Designator_RM_DigControls.cs` | 1 | `if (selected) GUI.color = new Color(0.75f, 0.95f, 1f);` |
| `src/RimMandrake/FlowWorks/Source/Designator_RM_DigControls.cs` | 1 | `private static readonly Color AcceptEdgeColor = new Color(0.35f, 0.85f, 1.0f, 0.9f);` |
| `src/RimMandrake/FlowWorks/Source/Designator_RM_DigControls.cs` | 1 | `private static readonly Color RefuseEdgeColor = new Color(0.95f, 0.30f, 0.25f, 0.85f);` |
| `src/RimMandrake/FlowWorks/Source/Drilling/Building_LiquidDrill.cs` | 2 | `GUI.color = ColorLibrary.RedReadable;` |
| `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs` | 1 | `Scribe_Values.Look(ref contagionColor, "riverColors_contagionColor", new Color(0.36f, 0.03f, 0.04f));` |
| `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs` | 1 | `Scribe_Values.Look(ref miasmaColor, "riverColors_miasmaColor", new Color(0.16f, 0.14f, 0.04f));` |
| `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs` | 1 | `Scribe_Values.Look(ref rustCathedralColor, "riverColors_rustCathedralColor", new Color(0.04f, 0.20f, 0.16f));` |
| `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs` | 1 | `Scribe_Values.Look(ref wastesColor, "riverColors_wastesColor", new Color(0.14f, 0.24f, 0.06f));` |
| `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs` | 1 | `Scribe_Values.Look(ref waterColor, "riverColors_waterColor", new Color(0.08f, 0.16f, 0.30f));` |
| `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs` | 1 | `color = new Color(r, g, b);` |
| `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs` | 1 | `public static Color contagionColor = new Color(0.36f, 0.03f, 0.04f); // blood red` |
| `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs` | 1 | `public static Color miasmaColor = new Color(0.16f, 0.14f, 0.04f); // brackish olive-brown` |
| `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs` | 1 | `public static Color rustCathedralColor = new Color(0.04f, 0.20f, 0.16f); // verdigris coolant` |
| `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs` | 1 | `public static Color wastesColor = new Color(0.14f, 0.24f, 0.06f); // toxic green` |
| `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColorsSettings.cs` | 1 | `public static Color waterColor = new Color(0.08f, 0.16f, 0.30f); // cool blue-grey` |
| `src/RimMandrake/GimmeSomeSlack/Source/GimmeSomeSlackMod.cs` | 1 | `GUI.color = Color.gray;` |
| `src/RimMandrake/GravshipLanding/Source/Patches_LandingRule.cs` | 1 | `GUI.color = r.Accepted ? ColorLibrary.Yellow : ColorLibrary.RedReadable;` |
| `src/RimMandrake/SolarMirrors/Source/RM_CompMirror.cs` | 1 | `Color col = k == detentIndex ? Color.yellow : pendingTarget.IsValid && pendingTarget == detents[k] ? Color.cyan : Color.white;` |
| `src/RimMandrake/SolarMirrors/Source/RM_CompMirror.cs` | 1 | `GenDraw.DrawFieldEdges(previewCells, clear ? Color.yellow : Color.red);` |
| `src/RimMandrake/Stillsand/Source/RM_StillsandMod.cs` | 2 | `GUI.color = Color.gray;` |
| `src/RimMandrake/Stillsand/Source/RM_StillsandMod.cs` | 1 | `if (!RM_StillsandScope.Master) GUI.color = Color.gray;` |
| `src/RimMandrake/_Shared/HarmonyResilience/PatchApplier.cs` | 1 | `Color red = new Color(1f, 0.45f, 0.4f);` |
| `src/RimMandrake/_Shared/SettingsKit/SettingsKitMastersDrawer.cs` | 1 | `private static readonly Color Shade = new Color(0.08f, 0.08f, 0.08f, 0.6f);` |
| `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchReviewLabels.cs` | 1 | `Color col = new Color(1f, 0.82f, 0.50f, 1f);` |
| `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchReviewLabels.cs` | 1 | `private static readonly Color Bg = new Color(0.10f, 0.07f, 0.04f, 0.82f);` |
| `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchReviewLabels.cs` | 1 | `private static readonly Color SubColor = new Color(0.88f, 0.84f, 0.76f, 1f);` |
| `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStationPosts.cs` | 1 | `BackLine = new Color(0.72f, 0.86f, 0.75f), BackFill = new Color(0.07f, 0.13f, 0.09f, 0.94f);` |
| `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStationPosts.cs` | 1 | `if (over) Widgets.DrawBoxSolid(r, new Color(1f, 1f, 1f, 0.16f));` |
| `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStationPosts.cs` | 1 | `private static readonly Color NextLine = new Color(0.49f, 1f, 0.60f), NextFill = new Color(0.05f, 0.22f, 0.09f, 0.94f),` |
| `src/RimUtinni/Atlas/Source/Dialog_AtlasLore.cs` | 1 | `GUI.color = new Color(0.75f, 0.65f, 0.5f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 2 | `GUI.color = new Color(0.75f, 0.65f, 0.5f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `GUI.color = new Color(0.85f, 0.75f, 0.6f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `GUI.color = new Color(0.93f, 0.82f, 0.62f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `Heading(ref inner, "RUT_Atlas_AbsentHeading".Translate(), new Color(0.6f, 0.6f, 0.6f));` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `Heading(ref inner, "RUT_Atlas_HintHeading".Translate(), new Color(0.7f, 0.85f, 0.9f));` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `Heading(ref inner, "RUT_Atlas_RiddleHeading".Translate(), new Color(0.95f, 0.8f, 0.55f));` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `Heading(ref inner, "RUT_Atlas_WhatTheRiddleMeant".Translate(), new Color(0.7f, 0.85f, 0.9f));` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `Widgets.DrawBoxSolid(r.ExpandedBy(5f), new Color(LampLit.r, LampLit.g, LampLit.b, pulse * 0.35f));` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color BayFill = new Color(0.43f, 0.29f, 0.18f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color CardBack = new Color(0.14f, 0.18f, 0.20f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color CardEdge = new Color(0.76f, 0.54f, 0.29f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color CardFace = new Color(0.20f, 0.15f, 0.11f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color DeadPlate = new Color(0.25f, 0.18f, 0.13f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color ForeignPlate = new Color(0.30f, 0.30f, 0.27f); // the arm from another wreck` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color HeartCold = new Color(0.32f, 0.42f, 0.48f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color HullEdge = new Color(0.76f, 0.54f, 0.29f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color HullFill = new Color(0.36f, 0.24f, 0.15f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color LampAbsent = new Color(0.22f, 0.22f, 0.22f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color LampLit = new Color(1f, 0.80f, 0.40f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color LampOff = new Color(0.16f, 0.12f, 0.09f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color LampOffEdge = new Color(0.55f, 0.42f, 0.28f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color Space = new Color(0.07f, 0.055f, 0.045f);` |
| `src/RimUtinni/Atlas/Source/MainTabWindow_Atlas.cs` | 1 | `private static readonly Color Star = new Color(0.85f, 0.78f, 0.62f, 0.55f);` |
