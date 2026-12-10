# RIMMANDRAKE_SWITCH_COLDSTORAGE_EXTRAS_OFF_UNTIL_NEXT

Cold Storage 0.1.0 switch-off ticket, written at Designer stage 3 (run rm-role-designer-1796925312, 2026-12-10) under
the first-version rule (`src/RimMandrake/rimflow/roles/designer.md` §The fate of an extra). The decision is
`design/concepts/ColdStorage/record.json` `d_extras_to_next_version`; the list is
`design/concepts/ColdStorage/version/next_version/README.md`.

## What changes

- Salt-crust (`methodSaltCrust`), the sand-drying box (`methodSandDry`), the brine crock (`methodBrine`) and the
  evaporative crock (`methodEvaporativeCrock`) default to off in the settings class and in its reset, each labelled
  "next version" in the Mod Settings page.
- Frost aging (`CompColdAging`) gets a Mod Setting of its own, default off, labelled "next version". It has none today.
- The drinks chiller (`RSW_DrinksChiller`) starts in the default `disabledUnits` list (out of the build menu), labelled
  "next version".
- Code and defs stay in the tree. Nothing is deleted.

## Decoupling owed (searched 2026-12-10)

- `CompColdAging` is used by Cuisine's preserved dishes (`src/RimStarWars/Cuisine/Defs/RSW_PreservedDishes.xml`) as well
  as by `Defs/Seals/Seals_Frost.xml`, and is read by `Source/StorageClimateRegistry.cs`. With the frost-aging switch off,
  a preserved dish that carries the comp must still load, keep and eat as a plain good (no aging, no error). Cuisine's
  dishes are Cuisine's: the switch only stops the aging count.
- The gates of the four methods are read through `RM_ColdStorageSettings.GateOpen` only (no other caller in `src/`).

## Acceptance test

Offline, deterministic (fails before the work, 2026-12-10: all four method switches on, no frost switch, chiller
enabled):

    python3 -c "import glob,re,sys; s=''.join(open(f).read() for f in glob.glob('src/Rim*/ColdStorage/Source/*.cs')); need=['methodSandDry','methodBrine','methodSaltCrust','methodEvaporativeCrock']; bad=[n for n in need if not re.search(r'public static bool %s = false;'%n,s)]; fa=re.search(r'public static bool \w*[Ff]rost\w* = false;',s); dc=re.search(r'disabledUnits = new List<string>\s*\{[^}]*DrinksChiller',s); ok=not bad and fa and dc; print('PASS' if ok else 'FAIL', bad, bool(fa), bool(dc)); sys.exit(0 if ok else 1)"

Live (the scene `extras_off_by_default` in `design/concepts/ColdStorage/scenes.json`): with default settings on a fresh
map the extras' buildings, bills and goods are absent (a state read) and the log is clean; with a switch on they are
present.
