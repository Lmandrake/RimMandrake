# Whole waste read: dead_ticket_drop.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 227.
Read all 588 lines (20,777 bytes) at origin/main `01a4d6ff10817fbf6d4e048de2c09b7edd5c6aad` on
2026-12-16 between 10:15 and 10:25 PST. The source was unchanged at origin/main `496a28854d2358118d0227501db89859c97d1d50`.
Source SHA256: `dd8e8ca0dd97f13b91c73bd5e8db1132fbc514ef1cfec9a90e2eb0afd04efd16`.

## Before the read

No clean record names this file. The only review record is the flag at
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:9`, dated 2026-12-02 ("fresh-read session found and fixed
a significant fault"). That date is before 2026-12-11, so the read was still owed. No `reads/` report covered this file;
the report for its selftest (position 207) does not cover the module. The file's newest commit is `89936de0da` (2026-12-03).
This read neither lifts the flag nor declares the component CLEAN.

## Callers

The queue entry has an empty `timer_chain`. No file under `src/RimMandrake/Utils/systemd` or `infrastructure/*/` runs
this file; the only `infrastructure/` hits are ledger and review records that name it [measured: grep]. No source file
imports it except `selftest_dead_ticket_drop.py`. The only recurring caller is the landing:
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_dead_ticket_drop.py.json` runs the selftest at `./publish`
when this file, the selftest or `design/specs/2026-12-01-dead-ticket-drop/boundary.md` changes. The CLI (`plan`, `apply`)
has no scheduled caller; a person or agent runs it by hand.

## Measured cost

Host load average was 19–22 during every measurement.

- Selftest: 7/7 PASS, 2.40 s wall (`/usr/bin/time`). This is the landing-path cost.
- `plan --no-cmd` on the real repo against a control store restored from `infrastructure/state/control/acts.jsonl`
  (1,207 acts): rc 0, 2.32 s wall, 282 MB peak RSS. Result: 226 open list tickets checked, 749 skipped as mod work,
  8 skipped as held, 0 unreadable, 2 proven dead. Subprocesses: 1 `git ls-tree`, 1 `git show` (counted by wrapping
  `subprocess.run`). In-process profile (5.1 s under cProfile): ledger read 1.8 s and `model.replay` 2.2 s, together
  about 80 %; this file's own functions are under 0.1 s in total. The ledger read and replay are `model.py` costs and are
  needed: the prover needs the whole folded ledger.
- `plan` with outcome commands: 238.6 s wall, 4 proven dead. 39 `bash` effect commands took 232.8 s of it. Counting
  each `list_effect.run` call showed 39 calls on 39 distinct effect strings, so no command runs twice. Each command is a
  ticket's own outcome check and is the proof itself.

## Findings

No significant waste or rot finding. Each of the five categories:

- **Wasteful work.** None on a recurring path. The 233 s of outcome commands is real work but runs only on a hand
  invocation, with no repeat (39 of 39 distinct); `--no-cmd` exists for a fast run. `_make_tree_reader` caches each
  `git show`. Listed, not significant: no recurring caller.
- **Growth with no bound.** None. The module holds no store and writes nothing; its memory is the folded ledger, owned by `model.py`.
- **Dead code.** `find_dead_tickets` has no caller in `src/`, but the boundary page names it as part of the pure API
  (`design/specs/2026-12-01-dead-ticket-drop/boundary.md:11`), so it is a promise, not dead code. Count: 1 function, 10 lines. Polish.
- **Two deciders of one fact.** `_follow` restates `priority.follow` ("Pure supersession walk matching priority.follow").
  Polish: one 17-line walk, kept pure on purpose so the prover takes events, not a live world; no measured drift.
- **A requirement that is gone.** None found.

Polish, not fixed (no recurring path, behaviour outside this read's scope):

- `_load_held_mods(repo)` ignores `repo` and reads the live control store (`mod_owner_hold.load()`), and
  `_load_ledger_events(repo)` reads the working-tree ledger, while the tree comes from `--ref`. With `--repo` pointing at
  another clone, holds come from this machine's store. Changing what the prover reads is not a small fix; listed only.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_dead_ticket_drop.py` 7/7 PASS. No code changed, so no after-run is owed.

## NOT READ

- Real `apply` output was not run against the ledger (it prints the same rows as `plan`; `format_apply` was read).
- The 4 tickets proven dead with outcome commands, and the 2 without, were not judged for correctness of the proof.
- `model.py`, `mod_work.py`, `list_effect.py` and `mod_owner_hold.py` were read only where this file calls them.
- Archmagi / Linux timing: COULD NOT LOOK from this Mac; all timings above are from the Work Desktop under load ~20.
