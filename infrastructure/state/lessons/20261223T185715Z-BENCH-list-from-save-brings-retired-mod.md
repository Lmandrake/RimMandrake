A mod list that is rebuilt from a savegame brings a retired mod back: modsconfig_from_save.py --out copies the save's own modIds. It must drop the rows of infrastructure/state/facts/retired_mods.json that say outOf 'every list'; a save that names an absent mod only warns at load.

Corrected 2026-12-28 (crystallize 2026W53): repaired in `63495929160` (2026-12-23). `modsconfig_from_save.py` now leaves out each mod that `retired_mods.json` takes out of every list, and names it on a `left out` line. Drop nothing by hand.
home: skills/rimworld-load-round/SKILL.md
