Own the whole RimMandrake ticket RIMMANDRAKE_PROVE_EXPLOSIVEKNOCKBACK_T_RED_SEEN_OWED_RUN_THREE in {clone}.
ExplosiveKnockback: decider T_SETTINGS_SCREEN was edited and has no recorded red run; record it with maturation.py red-seen (filed by the Dispatch step)
Outcome check: use the evidence the item asks for.

# Record the red run each edited decider of ExplosiveKnockback owes (its certificate refuses on red_seen alone)

Items: RIMMANDRAKE_PROVE_EXPLOSIVEKNOCKBACK_T_RED_SEEN_OWED_RUN_THREE. Seat BENCH. Offline only: no game, no bridge, no helpers.

`maturation.py certificate ExplosiveKnockback --to blind_challenge` refuses these deciders on `red_seen`: each one's test file changed after its last recorded red run, so nobody has seen it fail since. Every other clause passes.

- `T_SETTINGS_SCREEN` (bars settings_scale_and_switch, inv_settings): item RIMMANDRAKE_PROVE_EXPLOSIVEKNOCKBACK_T_RED_SEEN_OWED_RUN_THREE

For each test: write a planted fault as a patch to the CODE the test reads (never the test itself: red-seen refuses that), and run `python3 src/RimMandrake/rimflow/maturation.py red-seen ExplosiveKnockback <test> --patch <the patch>` for each one, e.g. `python3 src/RimMandrake/rimflow/maturation.py red-seen ExplosiveKnockback T_SETTINGS_SCREEN --patch <the patch>`. It applies the fault, wants the test red, and reverses it; only a red run is recorded in `design/concepts/ExplosiveKnockback/version/evidence/red_seen.json`. A planted fault the test does not catch is a real finding about the test: repair the test (red first), then record again.

Land `version/evidence/red_seen.json` with `./publish -m ... <paths>`, rerun the certificate (`python3 src/RimMandrake/rimflow/maturation.py certificate ExplosiveKnockback --to blind_challenge`), and close each item with the published sha.

- **A run that edits a deciding test records its red run before it closes:** `python3 src/RimMandrake/rimflow/maturation.py red-seen <Mod> <test id> --patch <the planted fault's patch>`, for each decider in a file you changed (one edit to a shared test file invalidates every decider in it). A certificate refuses an edited decider with no recorded red run, and the mod waits until one is recorded.

- The pipeline fixes its own defects (the user, 2026-11-15): a defect you find in the pipeline itself (its code, tools, records, tests, status page) with a clear cause and a known fix is yours: file it (its acceptance test in the body), fix it in this run, tests first, publish, and name the ticket and sha in your report. You are the fixer. When you find a fault, fix it in this run, test first. A later run knows less. Hand it on only with test-2 evidence. Test-2 evidence is one of these: your verdict must stay independent of the work; you lack the tools or the access; the fix is not known after a real attempt: name what you tried; it needs one of the user's five acts, or it changes a north-star bar (a looser bar is the Conductor's act); another live run holds the files. A large task, a long run or a full context is not evidence. A fresh session goes on from your notes. Write that evidence and what you tried on the ticket. Never work around it by hand. A mod's unbuilt bars still go through the stages. A mod fault that your run can fix, you fix in your run. Full text: `design/RimMandrake/standing_rulings.md` §The pipeline fixes its own defects.


Cite every outside output file by absolute path in backticks in your final result. For Gemini put those paths in DONE.md as well.

Before starting another unit of work or publishing, read any stop order with `python3 src/RimMandrake/rimflow/control.py hook` and follow the order it prints.

Follow the Work Desktop worker's rules. The worker writes the job's progress and DONE.md into its inbox folder. Leave ledger writes and closure to Archmagi.
