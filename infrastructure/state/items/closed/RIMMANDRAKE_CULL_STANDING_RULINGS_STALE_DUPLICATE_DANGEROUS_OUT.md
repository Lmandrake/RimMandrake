# RIMMANDRAKE_CULL_STANDING_RULINGS_STALE_DUPLICATE_DANGEROUS_OUT

## spec

Part 2 of 4 of the reconcile of the eight guiding documents. Inputs, read first: `docs/crystallize/2026-12-08-reconcile/` (`map.md`: what each file is and what loads it; `overlaps.jsonl`: 260 rows of rules stated in two or more files; `clashes.jsonl`: 49 rows of copies that disagree; `proposal.md`: the home of each kind of rule, the one entry shape, the provenance plan, the order of work) and the eight answers of the user in `docs/crystallize/REVIEW_BEFORE_DEPLOY_2026-12-08.md` part 3. Method: `~/dev/MandrakeWorkflows/skills/crystallize/SKILL.md`, section "A project with many guidance files". The line numbers of the inputs are from origin/main 938563f487: find each line by its text.

The goal of the whole work, of which this ticket is one part: each rule has one home, in the entry shape of `proposal.md`; each other place holds one line and a pointer, or nothing; no guiding document holds provenance (a date, a quote of the user, a ledger, ticket or commit id, a card reference, an incident story).

Leave alone: the fourteen pipeline rules that the ticket RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES corrected; and the code, the role pages and the briefs, which the ticket RIMMANDRAKE_MOVE_STEERING_NUMBERS_TO_STORE_BRIEFS_POINT_THERE changes at the same time. When that ticket has landed its inventory (`design/specs/*-steering-numbers/inventory.md`), delete from the documents of this part each number that the inventory moved to the control store, and leave a pointer to the store.

How much checking is enough: one reader test of old against new by a provider that did not make the change, over the situations that this part touched; restore each real loss; then stop. No second reader round on a part that lost nothing. A selftest that pins a quote or a heading that leaves is re-pinned to the rule in the same commit. Take origin/main before each commit set and publish after it.

This part is `design/RimMandrake/standing_rulings.md`: about 43,000 words, 91 sections. The user expects that most of it is old text that exists elsewhere, is stale, or is dangerous: an agent that follows a stale line does the wrong act. The rule of the repo is: delete wrong material; do not supersede it.

1. Write the triage table first and land it: `docs/crystallize/2026-12-08-reconcile/standing_rulings_triage.md`, one row for each section and for each rule inside a long section. Class each row as one of five:
   - DUPLICATE: the same rule stands in full in another file (name the file and heading);
   - STALE: the rule is false against the code or the control store today (name the file and line that shows it), or its subject no longer exists;
   - DANGEROUS: an agent that follows the line does an act that a newer rule forbids (name the newer rule);
   - LIVE: a rule that is true today and stands nowhere else in full;
   - CANNOT TELL: with the one question that would decide it.
   Decide STALE and DANGEROUS by reading the code, the control store or the newer rule, not by the age of the text.
2. Delete each DUPLICATE row, leaving a pointer only where a file or a program names the heading (`map.md` lists what loads the file; `selftest_rule_homes_in_briefs.py`, `selftest_rule_files_lose_nothing.py` and `selftest_touching_code_cost_rule.py` pin headings and sentences). Delete each STALE and each DANGEROUS row whole. List the CANNOT TELL rows in the result for the Conductor and leave them in place.
3. For each LIVE row: the entry shape of `proposal.md`, and the provenance cut by the six steps of `proposal.md` §Provenance-cut plan. Before a quote of the user leaves, read it: an act that the rule text lacks goes into the rule. Rescue each "only copy" passage onto the ledger with `rimflow note <ITEM> --owner-said` before its text leaves. Copy each cut date and quote whole into the commit message.
4. Strip `src/RimMandrake/rimflow/ruling_fast.py` to three acts: the ledger note of the user's words, the hold or park that the user named, and the follow-up ticket. It writes nothing into `standing_rulings.md`.
5. The spare-quota rule becomes one rule, as the user answered: quality work queued ahead first, then durable instruments, then parallel helpers up to about 10, with code-review waves only as the backup.

## verify

`python3 src/RimMandrake/Utils/check_doc_links.py`, and `python3 src/RimMandrake/Utils/run_selftests.py --only` with the selftests that name a changed file. A program counts in `standing_rulings.md`: words (42,965 before), ISO dates (205 before), `Ledger:` lines (78 before). A selftest is red on the parent and green on the fix: `ruling_fast.py` leaves `standing_rulings.md` unchanged.

## criteria

- The triage table is landed and each row has one class with its evidence.
- No DUPLICATE, STALE or DANGEROUS row remains in the file.
- The file holds no date, no quote of the user and no `Ledger:` line; each "only copy" is on the ledger.
- `ruling_fast.py` writes nothing into the file.
- The reader test ran once, over the LIVE rows, and each real loss is restored.

## refs

file: design/RimMandrake/standing_rulings.md
file: src/RimMandrake/rimflow/ruling_fast.py
file: docs/crystallize/2026-12-08-reconcile/proposal.md
