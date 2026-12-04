Do not commit in a clone while ./publish runs in that clone. The publish checks the HEAD it started with; a new commit moves HEAD and the publish refuses to land after its whole wait (2026-12-03: 55 min in the tree-check queue, then REFUSED: HEAD moved). Queue the next commit after PUBLISHED, or let the next ./publish carry both.
distinct: about HEAD movement under a running publish, not about the publish lock
item: RIMMANDRAKE_GATE_LOOKS_AND_LIVE_ON_MOD_BUILT_CARD_PASSED_UNBUILT
home: NONE
