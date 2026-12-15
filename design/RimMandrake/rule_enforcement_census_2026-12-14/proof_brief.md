# Proof brief: plant the violation, see the check go red

The census (`design/RimMandrake/rule_enforcement_census_2026-12-14/*.md`) classed some rows ENFORCED by reading code.
Your job: PROVE each of your rows by experiment. For each row:

1. Make ONE scratch clone for all your rows:
   `cd /home/mandrake/rm/runs/clones/RIMMANDRAKE_CENSUS_EVERY_PROSE_RULE_AGAINST_THE_PROGRAM_THAT.det && python3 src/RimMandrake/Utils/scratch_clone.py clone --slim --name <your key> "rule census proof <your key>"`
   It prints the clone path. Work only there. Never push, never run `./publish`, never write the ledger (set
   `RIMFLOW_LEDGER_DIR` or the program's own fixture/root variable to a temp folder when a refusal path writes state;
   if a program would write the live ledger, control store, a game or the account plan, do NOT run it: drive the
   refusing function in-process from python with fixture inputs instead, or mark the row NOT RUN with why).
2. Plant the smallest violation of the row's rule (a file edit in the scratch clone, a hook's stdin JSON, a command
   with the forbidden argument, a fixture input to the refusing function).
3. Run the named enforcer the way its runner runs it (a hook: `echo '<tool JSON>' | python3 .claude/hooks/<hook>.py`
   and read its exit code and output; a door check: run the check file; a CLI guard: run the command against
   a temp root, or call the function).
4. Record: RED (it refused or went red for the planted reason: quote the line), GREEN (it did not: the row is not
   enforced as claimed), or NOT RUN (why: it would touch live state, or needs a game/the other machine).
5. Undo the plant (or just leave the scratch clone; it is thrown away).

Capture output and exit code together (`cmd > log 2>&1; rc=$?`). Never edit anything outside your scratch clone
except your one output file.

Output: one markdown table at the path you are given:

| id | rule (short) | enforcer run | plant | result (RED/GREEN/NOT RUN) | evidence (exit code + the line) |
|---|---|---|---|---|---|

Then one line: `proved RED n of m; GREEN g; NOT RUN r`. Final message: that line and any GREEN row ids.
Stop and write what you have at about 120k tokens of context. Leave nothing running in the background.
