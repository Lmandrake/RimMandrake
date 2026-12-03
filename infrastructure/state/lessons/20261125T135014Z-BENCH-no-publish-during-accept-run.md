Before scene acceptance compared its own inputs, a commit during a run could make it report THE TREE CHANGED DURING THE RUN and lose its identity. This happened on ArchBig on 2026-11-25.

On ArchSmall on 2026-12-02, a ledger note during the Ignition batch cost sc_fire_edge its identity.

On ArchSmall on 2026-12-03 during Ignition batch b8, a ledger note cost fire_edge its SUCCESS identity. The dirty shard caused three later planted runs to be refused.

Scene acceptance now keeps its starting identity across ledger writes and checks the scene's inputs before it credits the run.
item: RIMMANDRAKE_BUILD_MUTANTS_BY_OVERLAY_AUTHOR_DOES_NOT_CHOOSE
