# RIMMANDRAKE_RECONCILE_GUIDING_DOCUMENTS_ONE_HOME_PER_RULE

## spec

Eight guiding documents state the same rules two and three times, and some copies disagree: `CLAUDE.md`, `GUIDING_PRINCIPLES.md`, `PURPOSE.md`, `infrastructure/agents/CHARTER.md`, `infrastructure/agents/Agent_Policy.md`, `design/RimMandrake/standing_rulings.md`, `design/RimMandrake/biome_rulings.md` and `design/RimMandrake/delegation_policy.md`. The inputs are in `docs/crystallize/2026-12-08-reconcile/`: `map.md` (what each file is and what loads it), `overlaps.jsonl` (260 rows of rules stated in two or more files), `clashes.jsonl` (49 rows of copies that disagree) and `proposal.md` (the home of each kind of rule, the one entry shape, the plan to cut provenance, and the order of work). The user's eight answers are in `docs/crystallize/REVIEW_BEFORE_DEPLOY_2026-12-08.md` part 3. Read all of them first. Follow the method of `~/dev/MandrakeWorkflows/skills/crystallize/SKILL.md`, section "A project with many guidance files".

The goal: each rule has one home, in the entry shape of `proposal.md`; each other place holds one line and a pointer, or nothing; no guiding document holds provenance (a date, a quote of the user, a ledger, ticket or commit id, a card reference, an incident story).

Do the work in the order of `proposal.md` §Order of work, one step for each commit set:
1. Settle the 25 clash situations that are not pipeline rows. For each, the newer side wins when the dates in `clashes.jsonl` show one; write the winner once and delete the loser. List each clash that has no newer side, with both texts, in the result for the Conductor; do not pick a winner for those.
2. `delegation_policy.md` takes the who-decides rules: Conductor authority, the six acts, cards, Evidence-for-Ask and the authority fields of the ledger. Keep its `§N` numbers. The old homes keep pointers.
3. `standing_rulings.md`, the provenance pass, by the six steps of `proposal.md` §Provenance-cut plan. First rescue each "only copy" passage onto the ledger with `rimflow note <ITEM> --owner-said`. Strip `ruling_fast.py` to the ledger note, the hold or park that the user named, and the follow-up ticket: it writes nothing into `standing_rulings.md`.
4. `GUIDING_PRINCIPLES.md` and `biome_rulings.md`: the entry shape; the dated biome card answers move to each biome's design document; `biome_rulings.md` keeps only the rules that cover every biome.
5. `CHARTER.md`, then `Agent_Policy.md`: cut the copies of root and `standing_rulings.md` text; "gains no rule" becomes "a rule that moves in leaves its old home in the same change"; the hook and session quirks move to `infrastructure/state/facts/tool_traps.md`; the line about cards on a delegated pick is cut to its leak-detection half.
6. `PURPOSE.md`.
7. `CLAUDE.md` last: each rule is one line and a pointer.

The spare-quota rule (answer 7) and the known-defect rule for the Conductor (answer 8) are written as the user answered them.

Leave these alone: the fourteen pipeline rules, which the ticket RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES corrects; and each number that steers pipeline behaviour, which the ticket RIMMANDRAKE_MOVE_STEERING_NUMBERS_TO_STORE_BRIEFS_POINT_THERE moves. Those runs edit the same files: keep each commit small, publish after each step, and take origin/main before each step.

How much checking is enough: after each step, one reader test of old against new by a provider that did not make the change, over the situations that the step touched; restore each real loss that the reader finds; then go on. Do not run a second reader round on a step that lost nothing. A selftest that pins a quote or a heading that leaves is re-pinned to the rule in the same commit.

## verify

After each step: `python3 src/RimMandrake/Utils/check_doc_links.py`, and `python3 src/RimMandrake/Utils/run_selftests.py --only` with the selftests that name a changed file. At the end: a count, by program, of the rules of `overlaps.jsonl` that still stand as full text in two or more files (the target is 0 outside the pipeline rows), and a count of provenance markers in `standing_rulings.md` by the regular expressions of `map.md` (205 dates before the work).

## criteria

- Each rule of `overlaps.jsonl` outside the pipeline rows has one full text and pointers.
- Each of the 25 clash situations has one winner, or is listed for the Conductor with both texts.
- No guiding document holds a date, a quote of the user or a ledger id; each cut quote and date is whole in a commit message, and each "only copy" is on the ledger.
- `ruling_fast.py` writes nothing into `standing_rulings.md`, with a selftest red on the parent and green on the fix.
- Each step has its reader test, and each real loss is restored.

## refs

file: design/RimMandrake/standing_rulings.md
file: design/RimMandrake/delegation_policy.md
file: design/RimMandrake/biome_rulings.md
file: infrastructure/agents/CHARTER.md
file: infrastructure/agents/Agent_Policy.md
file: GUIDING_PRINCIPLES.md
file: PURPOSE.md
file: CLAUDE.md
file: src/RimMandrake/rimflow/ruling_fast.py
file: docs/crystallize/2026-12-08-reconcile/proposal.md
