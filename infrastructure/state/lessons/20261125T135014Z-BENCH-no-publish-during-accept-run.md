Never publish (a rimflow note, a ledger line, a commit) while a scene.py accept or both-ways run is live in the same clone: the run reads THE TREE CHANGED DURING THE RUN and keeps no identity, so the live run is spent for nothing (ArchBig, 2026-11-25). Write the note before or after the run.

Seen again 2026-12-02 on ArchSmall (Ignition): a mid-batch ledger note cost sc_fire_edge its identity. During a scene batch, draft code outside the repo (agent scratch) and land it after the batch.

Seen again 2026-12-03 (b8 on ArchSmall): one note mid-batch lost fire_edge's SUCCESS identity and refused three planted runs (the shard stayed dirty). Remedy that keeps working during a long batch: take a second clone (scratch_clone.py clone) and write notes and land code from there.
item: RIMMANDRAKE_BUILD_MUTANTS_BY_OVERLAY_AUTHOR_DOES_NOT_CHOOSE
