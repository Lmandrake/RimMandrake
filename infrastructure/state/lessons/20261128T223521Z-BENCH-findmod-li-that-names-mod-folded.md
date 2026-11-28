A FindMod <li> that names a mod folded into Baroque Biomes is not a ghost in the deployed game: deploy_custom_mods.py runs biomes_compose.stage_rewritten on every mod and renames the folded name to Baroque Biomes' name. A check that holds such a name when Baroque Biomes is on the list is right; a reader who reads only src/ will call it a never-matching patch.
item: RIMMANDRAKE_READ_FIX_D5E4C54559_WITH_FRESH_EYES
home: skills/rimworld-modding/references/project-engine-facts.md
