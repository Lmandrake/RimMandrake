A mod folder of your own at the root of a mod (Plans/) is shipped by no deploy tool (they copy About Assemblies Defs Languages Patches Textures Sounds): put data files under Defs/.

Corrected 2026-12-28 (crystallize 2026W53): the main deploy (`deploy_custom_mods.py`) does ship a data folder at the root of a mod: it leaves out only named folders, files and extensions (`shippable("Plans/a.json")` reads True). The staging lists of `every_list_mods.py` and `idle_play/builds.py` copy named folders only, and drop it.
