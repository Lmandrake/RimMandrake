rimflow verify --criterion with --sha set to a later build (a descendant, e.g. the owner's walk build) records the run and prints PUBLISHED, but the pass moves nothing: model._apply_run treats a run whose sha is not the item's built sha as stale. Record a walk or later live pass with --sha <the item's built sha from rimflow show>, even when that sha never reached origin.
- Filed 2026-11-28 (DUG_SUBSTRUCTURE_PROBE_SURVIVES_UNDER_WATER): rimflow close refuses an item whose criterion was built at sha A when you verify at a later sha B: verify the criterion with no --sha (it defaults to the built sha) and close with the built sha. maturation.py live-row takes only a stage-6 check of the test table; a new scene's run is recorded on the item with rimflow verify.
item: DUG_SUBSTRUCTURE_PROBE_SURVIVES_UNDER_WATER
item: BIGNET_PROOF_FIX_SIZE_NOT_RESTORED
home: skills/using-rimflow
