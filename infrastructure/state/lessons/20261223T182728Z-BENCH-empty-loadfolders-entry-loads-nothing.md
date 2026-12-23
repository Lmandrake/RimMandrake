RimWorld 1.7 takes an EMPTY <v1.7/> entry in a mod's LoadFolders.xml as the answer and loads nothing of the mod, with no log line; it does not fall back to the <v1.6> list or to the root folder (ModContentPack.InitLoadFolders returns after AddFolders of the empty list). Delete an empty version entry; never leave one as a placeholder.
item: RIMMANDRAKE_JOIN_ANY_BIG_MOD_GROUP_AFTER_ITS_PARTS_PASS
home: skills/rimworld-deploy
