A test probe that calls a mod method which retires and clears a shared static list (RM_GraffitiProof.RaidExit clears raiders) must copy the list before the call; Graffiti HeldExit's twin read an empty list and was always refused until it took raiders.ToList() first.
item: RIMMANDRAKE_LIFT_GRAFFITI_HOLD_AND_START_ITS_BUNDLE_WHEN_PREP_LANDS
