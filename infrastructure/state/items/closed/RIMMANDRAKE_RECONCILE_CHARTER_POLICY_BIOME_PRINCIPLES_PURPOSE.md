# RIMMANDRAKE_RECONCILE_CHARTER_POLICY_BIOME_PRINCIPLES_PURPOSE

## spec

Part 3 of 4 of the reconcile of the eight guiding documents. Inputs, read first: `docs/crystallize/2026-12-08-reconcile/` (`map.md`: what each file is and what loads it; `overlaps.jsonl`: 260 rows of rules stated in two or more files; `clashes.jsonl`: 49 rows of copies that disagree; `proposal.md`: the home of each kind of rule, the one entry shape, the provenance plan, the order of work) and the eight answers of the user in `docs/crystallize/REVIEW_BEFORE_DEPLOY_2026-12-08.md` part 3. Method: `~/dev/MandrakeWorkflows/skills/crystallize/SKILL.md`, section "A project with many guidance files". The line numbers of the inputs are from origin/main 938563f487: find each line by its text.

The goal of the whole work, of which this ticket is one part: each rule has one home, in the entry shape of `proposal.md`; each other place holds one line and a pointer, or nothing; no guiding document holds provenance (a date, a quote of the user, a ledger, ticket or commit id, a card reference, an incident story).

Leave alone: the fourteen pipeline rules that the ticket RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES corrected; and the code, the role pages and the briefs, which the ticket RIMMANDRAKE_MOVE_STEERING_NUMBERS_TO_STORE_BRIEFS_POINT_THERE changes at the same time. When that ticket has landed its inventory (`design/specs/*-steering-numbers/inventory.md`), delete from the documents of this part each number that the inventory moved to the control store, and leave a pointer to the store.

How much checking is enough: one reader test of old against new by a provider that did not make the change, over the situations that this part touched; restore each real loss; then stop. No second reader round on a part that lost nothing. A selftest that pins a quote or a heading that leaves is re-pinned to the rule in the same commit. Take origin/main before each commit set and publish after it.

This part is five files, in this order:
1. `GUIDING_PRINCIPLES.md` and `design/RimMandrake/biome_rulings.md`: the entry shape; the rule that a mechanic works by its physical conditions stands in full in `GUIDING_PRINCIPLES.md` only; the dated biome card answers move to the design document of each biome; `biome_rulings.md` keeps only the rules that cover every biome.
2. `infrastructure/agents/CHARTER.md`: cut each copy of root text and of `standing_rulings.md` text, and keep what the file adds. "Gains no rule" becomes: a rule that moves in leaves its old home in the same change. "Write a ruling as one dated line" goes: the date and the words of a ruling live on the ledger and in the commit. A known defect in the pipeline's own code, for the Conductor: the Conductor fixes it in the sitting, with no ticket.
3. `infrastructure/agents/Agent_Policy.md`: cut the copies; the hook and session quirks of its last two sections move to `infrastructure/state/facts/tool_traps.md`; the spare-quota text becomes a pointer.
4. `PURPOSE.md`: cut the copies of the root.

## verify

`python3 src/RimMandrake/Utils/check_doc_links.py`, and `python3 src/RimMandrake/Utils/run_selftests.py --only` with the selftests that name a changed file. A program counts the rows of `overlaps.jsonl` in which one of these five files still holds the full text of a rule whose home is another file.

## criteria

- Each rule in these five files stands in full in one file.
- None of the five holds a date, a quote of the user or a ledger id.
- The reader test of this part ran once and each real loss is restored.

## refs

file: GUIDING_PRINCIPLES.md
file: design/RimMandrake/biome_rulings.md
file: infrastructure/agents/CHARTER.md
file: infrastructure/agents/Agent_Policy.md
file: PURPOSE.md
file: infrastructure/state/facts/tool_traps.md
