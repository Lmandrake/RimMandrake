Own the whole RimMandrake ticket RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_946327C6392F in {clone}.
Read outside-review branch outside-review/DEF_AUDIT_UtinniPatches at tip 946327c6392fb909deaeebfce46f632d03293618: changes infrastructure/agents/outside_review/def_audit/UtinniPatches.md. Run the changed test on Archmagi on the real code and on a planted fault. Then land the change with ./publish, or refuse it, and commit infrastructure/state/outside_review_receipts/946327c6392fb909deaeebfce46f632d03293618.txt holding the one line 'landed outside-review/DEF_AUDIT_UtinniPatches' or 'refused outside-review/DEF_AUDIT_UtinniPatches'
Outcome check: cmd:python3 src/RimMandrake/rimflow/outside_review_lander.py settled outside-review/DEF_AUDIT_UtinniPatches 946327c6392fb909deaeebfce46f632d03293618.


The ticket lane keeps Claude for mod builds (the switch ticket_lane.claude_for_mod_builds_only), so this list ticket
came to you, Gemini, first. Its check may be no test, or it may have no check at all. Work it in this order:
1. Read the ticket whole (`python3 src/RimMandrake/rimflow/cli.py show RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_946327C6392F`) and read it against today's code on
   main (CLAUDE.md, "Old work is filtered before any process takes it").
2. If its outcome already holds on main: close it with that evidence (`python3 src/RimMandrake/rimflow/cli.py close
   RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_946327C6392F --no-code "<what holds>" --evidence "<what you ran and its result>" --seat BENCH --why "<why>" --publish`).
3. If it is stale or wrong: drop it with the reason (`python3 src/RimMandrake/rimflow/cli.py drop RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_946327C6392F --reason
   "<why>" --seat BENCH --why "<why>" --publish`). Do not do the work.
4. Else write the check first: a selftest or an acceptance script that is red now for the ticket's reason. Attach it
   (`python3 src/RimMandrake/rimflow/cli.py effect RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_946327C6392F --check "cmd:python3 <path>" --seat BENCH --why "<why>"
   --publish`). Do the work, see the check green, publish with ./publish and explicit paths, and close the ticket with
   the sha that ./publish printed.
Test 1: touch code, a def, a test, a hook or a brief only when someone would care about the fix. Someone cares about a significant finding that ordinary operation reaches, a failure that happened, or a red test.
You are the fixer. When you find a fault, fix it in this run, test first. A later run knows less. Hand it on only with test-2 evidence. Test-2 evidence is one of these: your verdict must stay independent of the work; you lack the tools or the access; the fix is not known after a real attempt: name what you tried; it needs one of the owner's five acts, or it changes a north-star bar (a looser bar is the Conductor's act); another live run holds the files. A large task, a long run or a full context is not evidence. A fresh session goes on from your notes.
A fix of code gets one fresh read by a run that did not make it: A run that fixes code reads its fix with a fresh reader beside the run (`python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`). That reader is not you.


Cite every outside output file by absolute path in backticks in your final result. For Gemini put those paths in DONE.md as well.

Before starting another unit of work or publishing, read any stop order with `python3 src/RimMandrake/rimflow/control.py hook` and follow the order it prints.

Follow the Work Desktop worker's rules. The worker writes the job's progress and DONE.md into its inbox folder. Leave ledger writes and closure to Archmagi.
