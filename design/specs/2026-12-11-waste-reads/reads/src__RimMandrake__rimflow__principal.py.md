# Whole waste read: principal.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 176.
Read all 74 lines (3,916 bytes) at origin/main `3c5a80a9dc1b507059ff32f0839898397e2bcbee` on
2026-12-16, by detached waste worker w3 on the Work Desktop (macOS). Source SHA256:
`bf5119cc6843ef6f12d5436e40ac480b2264f8c9789d00294e1aa34aebe47419`.

## Before the read

No reads/ report for this file existed. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` dated 2026-12-07 (queue's old read:
`OUTSIDE_REVIEWER.jsonl:3628`, 2026-12-08T01:50Z), before the rule date; the read was owed. Not flagged.
Newest source commit: `8398d57adf`.

## What the file is

The one decider of "is the caller a principal (the owner or the Conductor window)": `_canon`, `who`,
`conductor_window`, and `form` (the shared path of every refusal for form: a note for a principal, the
gate's own refusal for anyone else). No I/O beyond one stderr line; no state.

## Recurring callers

Queue timer chain: `rm-clone-return.timer` -> `rm-clone-return.service` -> `detached_helper.py` (imports it
at module level, line 98) -> this module. Production importers by grep: `detached_helper.py` (9 call sites),
`cli.py` (6 `form` calls), `control.py`, `conductor_assert.py`, `mod_owner_hold.py`, `guiding_prose.py`
(2). Every call is once per act (a launch, a ledger write, a gate), never in a loop.

## Findings

- **Wasteful work: none.** Measured: `who()` 0.16 µs per call (100,000 calls, `timeit`); `python3 -X importtime`
  4.6 ms for the first import (cold, includes bytecode load), once per process. Not worth a touch.
- **Growth with no bound: none.** Nothing is stored; `form` appends one note to an event dict the caller owns.
- **Dead code: polish, listed.** `form`'s `code` parameter is passed by 0 of 7 production `form` call sites and 0
  selftests (always the default 2); `stream` is passed by 0 production call sites and 1 selftest
  (`selftest_never_refuse_conductor.py:131`). The `__main__` block (`print(who() or "neither")`) has no caller
  found in scripts, units or docs (grep for `principal.py` invocations: 0). Three small unused surfaces; no cost on
  any path. Not changed.
- **Two deciders of one fact: listed, significant, not fixed.** `who()` reads `RIMFLOW_SEAT` before
  `AGENT_SEAT`; `conductor_window()` reads `AGENT_SEAT` before `RIMFLOW_SEAT`. Measured disagreement:
  `AGENT_SEAT=BENCH RIMFLOW_SEAT=RUNNER` -> `who()` None, `conductor_window()` True;
  `AGENT_SEAT=BENCH RIMFLOW_SEAT=OWNER` -> `who()` "owner", `conductor_window()` True;
  `RIMFLOW_SEAT=BENCH AGENT_SEAT=FOUNDRY` -> `who()` "conductor", `conductor_window()` False (FOUNDRY is a retired seat name).
  The boundary page (`design/specs/2026-11-21-never-refuse-the-conductor/boundary.md` §the-caller-mark) states
  `RIMFLOW_SEAT` (else `AGENT_SEAT`), so `conductor_window` breaks the page. Reachable in ordinary operation:
  `tip_check.py:125,275`, `tip_eject.py:300` and `publish.py:3361` start children with `RIMFLOW_SEAT=RUNNER` over
  the parent environment, so a child of the Conductor window (`AGENT_SEAT=BENCH`) is "not a principal" to `who`
  but "the Conductor window" to `conductor_window` (`mod_owner_hold` holds, `detached_helper` `launch --direct`
  mark `mine`). Not fixed: aligning the order changes what the hold and launch gates read, which the worker
  brief rules is not a small fix. Smallest fix: one order in `conductor_window` (match the page), with a selftest
  of the three mixed cases above, decided by the Conductor.
- **A requirement that is gone: none found.** The six-acts/hold carve-outs in the docstring match the page.

Fixed: none. Listed: the seat-order disagreement (significant); three unused surfaces (polish).

## Tests

`python3 src/RimMandrake/rimflow/selftest_never_refuse_conductor.py`: rc=0, `PASS: 0 failure(s)` (before; no
change made, so no after run).

## NOT READ

Whether any live run has actually hit the mixed-seat case (needs the runs' environments; the Mac has no systemd or
journal to read: COULD NOT LOOK). The caller files themselves beyond their `principal` call sites.
