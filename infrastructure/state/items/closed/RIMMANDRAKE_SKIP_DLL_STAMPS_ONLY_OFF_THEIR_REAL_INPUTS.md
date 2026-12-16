# RIMMANDRAKE_SKIP_DLL_STAMPS_ONLY_OFF_THEIR_REAL_INPUTS

## What the card said

<!-- answered 2026-12-16T16:26:51Z; recorded by `file` (OWNER); written by rimflow, never by hand -->

**Question:** The builder now making the 3 safe publish cuts was briefed that each gives exactly the same result. Reading the code, two need a correction. (1) Ledger lint: a shard that didn't change can still hold an old malformed line, so checking only changed shards would stop flagging that on every unrelated push. The real fault never leaves; only the repeat flagging stops. (2) DLL check: my brief used file types (.cs, .csproj, .props, .targets, .dll) as a stand-in for what each stamp reads. A project can name a file of another type, or a file in another folder, and that edit would be missed. The fix is to work out the inputs from the projects themselves. The builder may land before you answer. (Hard to read? Type STE, Binding or Both for a rewrite.) Should I send these two corrections to the running builder?
**Picked:** Send both corrections
**Its description:** Why: keeps the cuts correct, not just usually right. Corrections: state the lint change in its commit as a behaviour change, and work out the DLL inputs from the projects, with a test of an odd file type. Costs some extra build turns.
**Other options:** Send DLL one only · Send nothing
