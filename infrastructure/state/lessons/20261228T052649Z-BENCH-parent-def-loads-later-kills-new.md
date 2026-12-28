A def whose ParentName stands in a mod that loads later gets 'Could not find parent node', keeps no thingClass, and then every new game stops with a NullReferenceException in ReadingPolicyDatabase.GenerateStartingPolicies. A mod that copies another mod's def must name that mod in loadAfter, also when both ship in one big mod later.
item: RIMMANDRAKE_PLAY_ALL_FINISHED_MODS_TOGETHER_ON_IDLE_GAMES
