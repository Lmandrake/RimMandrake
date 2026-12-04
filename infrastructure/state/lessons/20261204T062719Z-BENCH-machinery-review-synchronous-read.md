new_machinery_review.py file runs a fresh read of each unsealed fix commit synchronously, and the Codex reader then repairs and publishes from the caller's clone. Do not wrap it in a short timeout: the timeout kills the parent, but the reader goes on committing and publishing in the clone. Run it under waitalive.py run.
distinct: about the hidden child of new_machinery_review, not waitalive in general
item: RIMMANDRAKE_GATE_LOOKS_AND_LIVE_ON_MOD_BUILT_CARD_PASSED_UNBUILT
home: NONE
