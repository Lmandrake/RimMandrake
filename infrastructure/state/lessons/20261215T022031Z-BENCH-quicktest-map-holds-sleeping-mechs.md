A fresh quicktest map (rimworld/start_debug_game_ready) is never quiet: map generation places ancient danger rooms whose cryptosleep caskets hold sleeping mechanoids (a LordJob_SleepThenAssaultColony lord, wakeOnPawnUnfogged) or a fleshbeast group. The ExplosiveKnockback runner made one such map and all 35 of its saves carried a three-mech lord at 163,180. Never stage on a fresh quicktest map without a census of every map; use a stage map (stage_map.empty_map) or the mod's standing save.
distinct: this is about where the hostiles come from (map generation), the other about which maps the census reads

Generated range maps hide hostiles too, and a spawned-hostile clear never sees them: fleshbeast lords in ancient rooms, soldiers held in caskets, a sleeping cathedral roach's lord, and insect hive caves (Hive, GlowPod) on generated expedition maps. They refused LeaningScrub reads as SITE until kill_hostiles hiddenOnly and range_live.clear_hidden removed them before the range save (Steve3, 2026-12-15).

The quiet_site calm clear does not remove casket sleepers either: on DirectSun's quicktest home map (ArchSmall 2026-12-15) six dormant AncientSoldier (AncientsHostile, held, fogged) survived it and made make_quiet refuse every standing save. jawa/kill_hostiles hiddenOnly=true on each map before the census removes them (fixed in bb1b9dba9b).
item: RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED
home: skills/rimworld-modding
