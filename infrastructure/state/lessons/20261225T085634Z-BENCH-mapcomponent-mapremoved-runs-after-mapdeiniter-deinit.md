MapComponent.MapRemoved runs after MapDeiniter.Deinit has cleared every list of things: a mod that keeps what lies on a map must take it in a prefix on Game.DeinitAndRemoveMap.
