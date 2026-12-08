# RIMMANDRAKE_SETTLE_DOC_CLASHES_MOVE_AUTHORITY_TO_DELEGATION

## spec

Part 1 of 4 of the reconcile of the eight guiding documents. Inputs, read first: `docs/crystallize/2026-12-08-reconcile/` (`map.md`: what each file is and what loads it; `overlaps.jsonl`: 260 rows of rules stated in two or more files; `clashes.jsonl`: 49 rows of copies that disagree; `proposal.md`: the home of each kind of rule, the one entry shape, the provenance plan, the order of work) and the eight answers of the user in `docs/crystallize/REVIEW_BEFORE_DEPLOY_2026-12-08.md` part 3. Method: `~/dev/MandrakeWorkflows/skills/crystallize/SKILL.md`, section "A project with many guidance files". The line numbers of the inputs are from origin/main 938563f487: find each line by its text.

The goal of the whole work, of which this ticket is one part: each rule has one home, in the entry shape of `proposal.md`; each other place holds one line and a pointer, or nothing; no guiding document holds provenance (a date, a quote of the user, a ledger, ticket or commit id, a card reference, an incident story).

Leave alone: the fourteen pipeline rules that the ticket RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES corrected; and the code, the role pages and the briefs, which the ticket RIMMANDRAKE_MOVE_STEERING_NUMBERS_TO_STORE_BRIEFS_POINT_THERE changes at the same time. When that ticket has landed its inventory (`design/specs/*-steering-numbers/inventory.md`), delete from the documents of this part each number that the inventory moved to the control store, and leave a pointer to the store.

How much checking is enough: one reader test of old against new by a provider that did not make the change, over the situations that this part touched; restore each real loss; then stop. No second reader round on a part that lost nothing. A selftest that pins a quote or a heading that leaves is re-pinned to the rule in the same commit. Take origin/main before each commit set and publish after it.

This part:
1. Settle the 25 clash situations of `clashes.jsonl` that are not pipeline rows, across all eight files, before anything is deduplicated. The newer side wins when the dates show one: write the winner once and delete the loser. List each clash with no newer side, with both texts, in the result for the Conductor, and leave both texts in place.
2. Correct the two false lines that need no decision: "the user's other four acts" becomes five (six in all); the entry-shape line of `standing_rulings.md` takes the shape of `GUIDING_PRINCIPLES.md`.
3. `design/RimMandrake/delegation_policy.md` takes the who-decides rules: the Conductor's authority, the six acts, cards, Evidence-for-Ask, and the authority fields of the ledger. Keep its `§N` numbers. `standing_rulings.md` and `CHARTER.md` keep pointers. No card on a delegated pick: the Conductor acts and lists the call in the digest; the `Agent_Policy.md` line is cut to its leak-detection half.

## verify

`python3 src/RimMandrake/Utils/check_doc_links.py`, and `python3 src/RimMandrake/Utils/run_selftests.py --only` with the selftests that name a changed file. A program counts the clash situations that still hold two disagreeing texts (25 before the work outside the pipeline rows).

## criteria

- Each of the 25 clash situations has one winner, or is listed for the Conductor with both texts.
- The who-decides rules stand in full in `delegation_policy.md` only.
- The reader test of this part ran once and each real loss is restored.

## refs

file: design/RimMandrake/delegation_policy.md
file: design/RimMandrake/standing_rulings.md
file: infrastructure/agents/CHARTER.md
file: infrastructure/agents/Agent_Policy.md
file: docs/crystallize/2026-12-08-reconcile/clashes.jsonl
