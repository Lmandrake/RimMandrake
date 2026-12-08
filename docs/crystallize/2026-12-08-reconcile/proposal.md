# Proposal: one home per rule across RimMandrake's guiding documents

Prepared 2026-12-08 against origin/main 938563f487. Read-only: nothing has been written in `~/dev/RimMandrake`.
Inputs: `map.md`, `overlaps.jsonl` (260 rows), `clashes.jsonl` (49 rows in 30 situations), source snapshots in `src/`.
Order of work follows `~/dev/MandrakeWorkflows/skills/crystallize/SKILL.md` "A project with many guidance files":
map, settle clashes across the set, cut against the global file, cut against the root, then render each file.

## The shape of the tangle [measured, from the reader rows]
- 260 overlap rows. After linking rows from different readers that cite the same non-root line, about 219 distinct rules are stated in two or more files. 94 rows differ in content, not only in wording. 20 rows are pipeline-marked.
- 244 of the 260 rows involve `CLAUDE.md`. In 150 of them the root restates the full text, not one line and a pointer. The root breaks its own rule (`CLAUDE.md:3`) more than any file breaks any other.
- `standing_rulings.md` is in 235 rows and `CHARTER.md` in 71. The large tangle is the triangle root, standing_rulings, CHARTER (38 rows), then root, standing_rulings, delegation_policy (23 rows plus 7 with CHARTER).
- 16 rows involve no root: mostly CHARTER and Agent_Policy restating each other, and GUIDING_PRINCIPLES and biome_rulings restating standing_rulings §Biome mechanics.
- 49 clash rows in 30 situations; 5 situations (16 rows) are pipeline: pending. 15 situations have no root side: they sit inside one file or between two non-root files.

## Proposed home of each kind of rule

| kind of rule | home | what loads it |
|---|---|---|
| what the repo is, why a game, the experiments, the tier rule (`design/` `observed/` `deployed/`) | `PURPOSE.md` | root "Read these first", README |
| what is always true of the game (the five principles) | `GUIDING_PRINCIPLES.md` | root, `roles/designer.md`, `design_talk.md` |
| who decides: delegated classes, the six acts, Conductor acts and `lost:`/`undo:`, Conductor authority, cards, Evidence-for-Ask, the judge protocol, the digest, what reaches the user | `design/RimMandrake/delegation_policy.md` | root §Only six acts, CHARTER §Decisions, two hooks, role pages, 12 skills |
| which model or helper type does which job, effort, the escalation clause | `infrastructure/agents/Agent_Policy.md` | root, CHARTER §Windows, the spawn hook |
| how the Conductor and helpers work: posture, direct line vs pipeline, the expensive list, queue and ledger verbs, correctness over seats, instruments order, game-state commands, windows and handoff | `infrastructure/agents/CHARTER.md` | root, the session-title hook, role pages |
| biome, roster, sea, naming-tier and per-biome design rulings | `design/RimMandrake/biome_rulings.md` | root table, `roles/designer.md`, `detached_helper.py` briefs |
| every other domain ruling in full (LLM transport, pits, Direct Sun, art, git, code cleanliness, the bridge lock, accounts and spend, Design Versions, tests) | `design/RimMandrake/standing_rulings.md` | root pointers, 7 agent definitions, 12 role pages, 21 skills |
| pipeline mechanics (the 14 carried rules and their neighbours) | not proposed: pipeline: pending | |
| Claude Code hook and session quirks (`Agent_Policy.md` last two sections) | `infrastructure/state/facts/tool_traps.md` | already in the root's full-text table |

Moves this implies (each is a yes from the user, because it changes what loads what):
- Out of `standing_rulings.md`: §The Conductor speaks with the owner's authority, §Only six acts stay his, §Evidence-for-Ask, §Owner authority on the ledger, the cards rule, go to `delegation_policy.md`. standing_rulings keeps a pointer. This removes the largest three-way copy, and with it the clash on which cards reach the user.
- Out of `standing_rulings.md`: §Biome mechanics work by their conditions is cut to a pointer at `GUIDING_PRINCIPLES.md` entry 1. `biome_rulings.md` §A biome's mechanics work by their conditions shrinks to that pointer too. Today the rule stands in four files.
- `CHARTER.md` stops restating root sections (§Touching code, §Done means running, §Correctness, §Conductor authority) and keeps only what it adds. "Pointers both ways" means each full text names its root line by heading, and the root names the full text. It does not mean two copies.
- The root goes back to one line and a pointer for each of the 150 root-summary rows. This is the carried "CLAUDE.md, a later pass" order, and needs the reader test after each group.

## The one shared entry shape
Built from `GUIDING_PRINCIPLES.md:10` and standing_rulings §The root CLAUDE.md holds rule lines and pointers only:

```
## <the rule, as one sentence an agent can act on>
- <the act, in STE: who does what, when>          (one or more lines)
- Scope: <where it applies; the stated exception, if any>
- Checked by: <the selftest, hook or gate, or "no check">
- Root line: CLAUDE.md §<heading>                  (in every full-text file; the root's line points back with "Full text:")
```
- `GUIDING_PRINCIPLES.md` keeps its two extra parts (an example that honours it and one that breaks it; the review trigger), because its review rule needs them.
- No dates, no "by card", no quotes of the user, no ledger or item ids, no incident stories. A dated per-biome card answer (`biome_rulings.md` §Five, Seven, Six biome answers) is a design decision: it goes to that biome's design doc, and biome_rulings keeps the rule it implies.
- `delegation_policy.md` keeps its `§N` numbering, because `§2.2`, `§4.7` and others are cited from hooks and briefs. Every other file is cited by heading text.

## Provenance-cut plan for `standing_rulings.md`
Markers [measured, regex]: 205 ISO dates, 78 `Ledger:` lines, 66 italic quotes of the user, 10 passages that say "this is the only copy; the ledger lacks it", 4 headings with "(owner, <date>)".
1. **Rescue the only copies first.** For each of the 10 "only copy" passages, write the user's words onto the ledger (`rimflow note <ITEM> --owner-said`) before the text leaves. Otherwise the cut destroys the only record. Each copy needs its item named. Where no item exists, file one.
2. **Before each quote leaves, read it.** If it holds an act the rule text lacks, write that act into the rule (SKILL.md "History").
3. **Cut** the dates, `Ledger:` lines, quotes, "(owner, date, by card)" heading tails, census paths and incident stories. Collect the cut text in the pass folder's `provenance.md`, and copy each date and quote whole into the landing commit message.
4. **Fix the writer.** `src/RimMandrake/rimflow/ruling_fast.py` act 3 writes a `Ledger: <ITEM>` line and a dated "rule text owed" bullet into standing_rulings on every ruling. Unless that changes, the cut undoes itself. Proposed: the owed bullet carries no date or tsn and points at the follow-up item, and the `Ledger:` line is dropped (`owner_rulings.py --item` already reads the words).
5. **Pins.** `selftest_touching_code_cost_rule.py` pins `RIMMANDRAKE_CALIBRATE_JUDGE_STOP_RULES_WORDS_UNTIL_RUN` and two quote fragments ("IT's an unused resource otherwise") in standing_rulings. `selftest_rule_files_lose_nothing.py` fails a QUOTE that leaves. Both need re-pinning in the same change. standing_rulings §Rule prose can change without stopping a landing already says such checks should drop.
6. Prove with `ledger.py settle` and `checkable.py place --history provenance.md`, and run the full selftest suite.

## Order of work
1. **Settle the non-pipeline clashes (25 situations)** across the whole set, before any dedupe. Removing one copy of a clashing pair picks a winner silently. Most have a newer side (dates in `clashes.jsonl`). The user's cards are only the questions below.
2. **`delegation_policy.md`**: it becomes the target of the authority moves, so it must be settled first.
3. **`standing_rulings.md`, the provenance pass** (plan above), then the authority and biome-mechanics moves out of it.
4. **`GUIDING_PRINCIPLES.md` and `biome_rulings.md`**: entry shape, pointer-only for mechanics by conditions, card answers moved to biome designs.
5. **`CHARTER.md`, then `Agent_Policy.md`**: cut the copies of root and standing_rulings text, and move the hook quirks to `tool_traps.md`.
6. **`PURPOSE.md`**: light; it has 9 overlap rows, mostly the experiments list restating the root.
7. **`CLAUDE.md` last**: shrink the 150 root-summary rows to line plus pointer. Each later step makes this one smaller.
8. Pipeline: pending rows are left in place throughout, then cut or pointed at once the pipeline discussion settles them.

## Questions only the user can settle (for question cards)
1. **CHARTER's "gains no rule" (`CHARTER.md:2`) vs the root calling CHARTER "the full process rulebook".** Under the reconcile, rules will move into CHARTER. *Recommend:* replace "gains no rule" with "one home per rule: a rule that moves in leaves its old home in the same change".
2. **Dated rulings.** `CHARTER.md:137` says "Write a ruling as one dated line", and `CLAUDE.md:3` says to put the user's words in the pointed-at file. Both clash with the provenance ban (standing_rulings:2926). *Recommend:* the ban wins. A ruling's date and words live on the ledger and in the commit, and both lines are rewritten.
3. **Who-decides rules move to `delegation_policy.md`** (Conductor authority, six acts, cards, Evidence-for-Ask, ledger authority fields), leaving pointers in standing_rulings and CHARTER. *Recommend:* yes.
4. **Cards on delegated design and art picks.** `delegation_policy.md:30` calls them a leak; `Agent_Policy.md:108` calls them "mostly real choices". Both were added 2026-12-07. *Recommend:* delegation_policy wins (the Conductor acts and lists the call in the digest), and Agent_Policy's line is cut to its leak-detection half.
5. **A known pipeline defect.** standing_rulings:2177-2185 says to file a ticket and self-fix it, helpers included. CHARTER:26 and :40 say known work goes on the direct line with no ticket, and a helper does not work the direct line. *Recommend:* CHARTER (newer) wins for the Conductor. The helper half touches the pipeline: pending rule helper-does-not-work-direct-line, so leave that half.
6. **Spare capacity.** standing_rulings:1014 and 1260 say to spend surplus on code review and parallel work; `Agent_Policy.md:107` says more than ~10 helpers is wasteful and no review waves. *Recommend:* keep both as one rule in standing_rulings (finish, strengthen, explore, with Agent_Policy's ceiling as the stated limit), and cut Agent_Policy's copy.
7. **The dated biome card answers** (`biome_rulings.md` §Five, Seven, Six biome answers) move into each biome's design doc, with biome_rulings keeping only the cross-biome rules (cover from orbit, overheating). *Recommend:* yes.
8. **The `ruling_fast.py` change** in the provenance plan, step 4. *Recommend:* yes. Otherwise the provenance pass has to be repeated after every ruling.

Lands without a card (false line or stale side, with proof): `CLAUDE.md:655` "the user's other four acts" becomes five acts (six in total) by every other file. Standing_rulings:241 "Each entry has the user's words" is corrected to `GUIDING_PRINCIPLES.md:10`'s shape. Standing_rulings:2833 (an edit resets calibration) loses to the newer :2322.
