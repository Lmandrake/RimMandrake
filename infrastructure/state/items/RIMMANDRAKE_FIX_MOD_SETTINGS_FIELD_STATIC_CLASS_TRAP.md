# RIMMANDRAKE_FIX_MOD_SETTINGS_FIELD_STATIC_CLASS_TRAP — mod_settings_field on a static settings class

## spec

`jawa/mod_settings_field` set on `RimMandrake.FlowWorks.Sheet.RM_SheetSettings.sheetOverflowEnabled` (a
`public static class`) failed live 2026-11-12 with ArgumentException "Invalid generic arguments":
`FindModSettingsInstance` called `Mod.GetSettings<T>` through `MakeGenericMethod` on a type that is not a
`ModSettings`. The tool must read and write a static field of a static `*Settings` class of a running mod.

## verify

Live, on any game with FlowWorks loaded: `jawa/mod_settings_field typeName=RimMandrake.FlowWorks.Sheet.RM_SheetSettings
action=set field=sheetOverflowEnabled value=True` returns `success: true` and `valueAfter: True`; `action=list` on the
same type returns `success: true`.

## criteria

- set of a static field on a static settings class returns success true (live).
- list on a static settings class returns success true (live).

## refs
file: src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModSettingsFieldTools.cs
file: src/RimMandrake/FlowWorks/Source/Sheet/RM_SheetSettings.cs
