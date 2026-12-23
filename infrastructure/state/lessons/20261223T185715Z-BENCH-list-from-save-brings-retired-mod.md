A mod list that is rebuilt from a savegame brings a retired mod back: modsconfig_from_save.py --out copies the save's own modIds. It must drop the rows of infrastructure/state/facts/retired_mods.json that say outOf 'every list'; a save that names an absent mod only warns at load.
home: skills/rimworld-load-round/SKILL.md
