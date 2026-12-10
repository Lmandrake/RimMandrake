A detached or slim clone has no media (png etc.), so proof_all.py's offline gate refuses to go live with FileNotFoundError on a GSS texture before any bridge call: run python3 src/RimMandrake/Utils/scratch_clone.py shape . --full (about 20 s) before any live proof from such a clone, or the game hold is spent on nothing.
item: RIMMANDRAKE_PROVE_OBS_REPORT_ON_A_KEPT_GSS_RESULT
home: skills/live-debugging-proof-harness/SKILL.md
