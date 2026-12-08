# RIMMANDRAKE_SHRINK_ROOT_CLAUDE_TO_LINES_AND_POINTERS_LAST

## spec

Part 4 of 4 of the reconcile of the eight guiding documents. Inputs, read first: `docs/crystallize/2026-12-08-reconcile/` (`map.md`: what each file is and what loads it; `overlaps.jsonl`: 260 rows of rules stated in two or more files; `clashes.jsonl`: 49 rows of copies that disagree; `proposal.md`: the home of each kind of rule, the one entry shape, the provenance plan, the order of work) and the eight answers of the user in `docs/crystallize/REVIEW_BEFORE_DEPLOY_2026-12-08.md` part 3. Method: `~/dev/MandrakeWorkflows/skills/crystallize/SKILL.md`, section "A project with many guidance files". The line numbers of the inputs are from origin/main 938563f487: find each line by its text.

The goal of the whole work, of which this ticket is one part: each rule has one home, in the entry shape of `proposal.md`; each other place holds one line and a pointer, or nothing; no guiding document holds provenance (a date, a quote of the user, a ledger, ticket or commit id, a card reference, an incident story).

Leave alone: the fourteen pipeline rules that the ticket RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES corrected; and the code, the role pages and the briefs, which the ticket RIMMANDRAKE_MOVE_STEERING_NUMBERS_TO_STORE_BRIEFS_POINT_THERE changes at the same time. When that ticket has landed its inventory (`design/specs/*-steering-numbers/inventory.md`), delete from the documents of this part each number that the inventory moved to the control store, and leave a pointer to the store.

How much checking is enough: one reader test of old against new by a provider that did not make the change, over the situations that this part touched; restore each real loss; then stop. No second reader round on a part that lost nothing. A selftest that pins a quote or a heading that leaves is re-pinned to the rule in the same commit. Take origin/main before each commit set and publish after it.

This part is the root `CLAUDE.md`, last, when each full text has its one home. The root is loaded in every session: each line that it holds is paid for in every run.
1. For each of the about 150 rows of `overlaps.jsonl` in which the root restates a full text: the root keeps one rule line and a pointer ("Full text: <file> §<heading>"). Keep in the root a line that an agent needs before it could know to follow a pointer: a ban, a fact that cannot be guessed, a command.
2. Rewrite the root line that tells writers to put the user's words in the pointed-at file: the words live on the ledger and in the commit.
3. Do the groups one at a time (Always; design content; live game and bridge; pipeline; code), with the reader test after each group.
4. When the ticket RIMMANDRAKE_MOVE_STEERING_NUMBERS_TO_STORE_BRIEFS_POINT_THERE has landed its publish check, turn that check on for the eight guiding documents.

## verify

`python3 src/RimMandrake/Utils/check_doc_links.py`, and `python3 src/RimMandrake/Utils/run_selftests.py --only` with the selftests that name a changed file. `wc -w CLAUDE.md` (15,988 words before). A program counts the rows of `overlaps.jsonl` in which the root still holds a full text.

## criteria

- Each root rule is one line and a pointer, or a line that must be known before a pointer can be followed.
- The reader test ran once for each group and each real loss is restored.
- No rule stands in full in two of the eight files.

## refs

file: CLAUDE.md
file: docs/crystallize/2026-12-08-reconcile/overlaps.jsonl
