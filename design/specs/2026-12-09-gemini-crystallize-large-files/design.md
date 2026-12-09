# Crystallize the large guiding files with Gemini

Design Version 0.1.0. Offline simulation: yes. Step 1 replays a cut whose real losses are known, before any file changes.

## The problem

Seven guiding files are still large. Measured 2026-12-09, in bytes: `design/RimMandrake/standing_rulings.md` 143,222; `infrastructure/state/facts/instrument_traps.md` 49,466; `infrastructure/state/facts/tool_traps.md` 43,942; `src/RimMandrake/rimflow/roles/builder.md` 43,034; `CLAUDE.md` 33,727; `src/RimMandrake/rimflow/roles/operations.md` 28,467; `src/RimMandrake/rimflow/roles/designer.md` 27,591.

The Crystallize passes so far ran on Claude, one file or one part of a file in one context. Two things stopped them at this size:

- A context that holds one file cannot see that a ruling's full text repeats a boundary page, a role page or a check. The remaining weight is mostly of that kind.
- Each cut needs a proof that nothing was lost, and the proof costs more than the cut. The cut of 2026-12-09 lost or contradicted 6 rules before a fresh reader caught them.

## What Gemini changes

- One Gemini context holds the whole estate at once: all guiding files (about 660 KB) plus the boundary pages and the list of checks. Repeats across files are found in one read.
- Gemini's quota is separate from Claude's and Codex's, so many fresh, blind contexts are cheap. The proof can use more readers than a Claude pass could afford.

Gemini is not trusted more than Claude. Every claim Gemini makes that a program can check, a program checks. Every judgment Gemini makes passes a test that shows the judge can see.

## The method

The method is the existing Crystallize pass (`~/dev/MandrakeWorkflows/skills/crystallize/`, its rule list `rules.jsonl`, `ledger.py`, `coverage.py`, `checkable.py`), with Gemini in each seat and three additions. Nothing in the skill changes.

1. **Trial: can a Gemini inspector see real losses?** Take the cut of `CLAUDE.md` of 2026-12-09 as it stood before its repair (the parent state of the repair inside the run that closed at `69b00355`). Its 6 real losses are known. Give a fresh Gemini inspector the old rows and that unrepaired text, with no account of the pass. The method goes on only when the inspector names at least 5 of the 6, and names at least nine in ten of the planted errors of `ledger.py plant` (the skill's own bar). A lower result is recorded as measured and the method stops there: the inspector seat then goes to another provider.
2. **Whole-estate rule list.** For one target file, one Gemini lister loads the whole estate and writes `rules.jsonl` (format 2). `coverage.py` proves that the rows cover every line and that each `old` is copied exactly, so an invented row cannot stand.
3. **Evidence columns, checked by program.** For each row the lister proposes one of: `repeat_of` (the same rule in another file, quoted), `enforced_by` (the check, hook or selftest that already refuses the wrong act) or `dead` (it names a tool, flag or path that no longer exists). A small script verifies each proposal: the quoted repeat is in that file; the check file exists and names the thing; the dead path is absent from the tree and from `git grep`. A proposal that fails verification is dropped, and the row stays as it was.
4. **Outcomes, in order of gain.** A verified `enforced_by` row becomes one rule line and a pointer to the check (outcome `check`). A verified `repeat_of` row keeps one home and becomes a pointer in the other (`merged`). A row that applies to one activity moves to that activity's skill or role page, which loads on demand (`moved`). Rationale and measurements go to `design/RimMandrake/CLAUDE.history.md` (`history`). A verified `dead` row, a `clash` and any row whose truth is `unchecked` go on one list for the Conductor; nothing is deleted without proof (`CLAUDE.md` §Old work is filtered before any process takes it).
5. **Slices.** A second Gemini context, which did not make the list, writes the new text for one group of sections at a time. Each slice is one commit, so a loss found later is traced to one slice.
6. **Pointers by program.** A slice that renames or moves a section writes a rename map; a script rewrites every `§` pointer in the repo from the map, and `section_pointers` proves that none dangles. No agent edits pointers by hand.
7. **Proof per slice.** `ledger.py settle` and `checkable.py place` exit 0; the proved Gemini inspector reports no row `not found` and no changed meaning; the existing checks stay green (`check_reconcile.py`, `check_clashes.py`, `check_standing_rulings.py`, `guiding_prose.py`). A slice that deletes, merges or moves rules also runs the skill's reader test on those sections: situations written over the old text, answered with the old and with the new text by the same readers, so the readers' provider cancels out.
8. **Landing.** Each slice lands with `./publish`. The pass folder goes in `docs/crystallize/<date>-<file>/`, with the inspector's reply word for word.

## Order of files

`standing_rulings.md` first: it is three times the next file. Then the two trap files, where most rows are facts about one tool and move to that tool's skill or page. Then `builder.md`. `CLAUDE.md` waits for the user's choice of line form that `docs/crystallize/CARRIED.md` carries.

## What success looks like

A run loads only the rulings of its own activity, and every ruling it needs is still found by the pointer it already follows. Size is reported per slice, never set as a bar: a file is as long as its true, unrepeated rules. [guess ~60%] `standing_rulings.md` ends between 60 and 80 KB.

## What can go wrong

- **The Gemini inspector misses losses.** Step 1 measures this on real losses before any cut. Step 7 repeats the planted test on every file that every session loads.
- **Gemini invents a repeat or a check.** Step 3 refuses each proposal that a program cannot verify.
- **A moved rule no longer reaches the agent.** `settle` refuses a `moved` or `check` row whose loader file does not exist; the reader test catches a rule that loads too late.
- **Gemini's quota ends in the middle of a file.** Slices are commits; the next run starts at the first unsettled row.

## Not in this design

No change to the crystallize skill, to what any rule says, or to `CLAUDE.md`'s line form. No rule is deleted on a model's word alone.
