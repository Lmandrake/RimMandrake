# Gates

Work item `RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS`.
The [plan and its rails](../plan.md) bind the job. The [fused table](../report.md) records
the reason for the cuts. Land the five changes independently.

## Acceptance

- A helper can write a note or wait on known work. A new work ticket still needs evidence
  that this run cannot do the work. An unknown fix needs evidence of the attempt.
- Claim writes work ownership without claim preflight or a ticket lease. A live run keeps
  its item. Two simultaneous claims can record only one holder. Legacy preflight and lease
  commands exit successfully and stay quiet. Historical ledger events still replay.
- Run end is quiet only for a successful run that closed its own ticket. Failure, stop,
  LEFT OPEN, an owner's act and work that needs a human still reach the Conductor.
- The Conductor wake is at most `WAKE_BYTES` (6000) UTF-8 bytes beside his unanswered messages,
  which are never cut. Its order is on the page `design/specs/2026-11-26-wake-reads-once/boundary.md`.
  The wake names a command for the full view. The measured 56 KB wake took about seven minutes
  to reach the first answer.
- Close infers a live promise when the changed timer or hook identifies one unambiguously.
  A refusal gives the current run its next action. The watcher reopens on two consecutive
  failures of the fixed code, resetting on recovery or a new fix.

Offline simulation: yes. Isolated ledger events, run records, wake inputs, and watcher
readings decide these behaviors. Tests exercise the command paths without writes to the
live ledger, starting runs or checking a live game.

## The lease stays

The lease stays, with its commands. It has a catch on the record: on 2026-11-30 a run on Archmagi took
RIMMANDRAKE_OFFER_EARLY_LOOK_ON_VISUAL_MODS_HE_MAY_SKIP, its lease lapsed, and a SteveDesktop bundle took the item and
built the same work again; the lease's `role_unit` (`work_bundle.lease_hold`) now stops that. Plan rail 4 keeps a check
with a catch. `list_dispatch.py`, `codex_lane.py` and `work_bundle.py` read it. The cut moved to where it costs less:
a launched run's claim prints one line that names its run, never the renew instruction that only a window follows
(`cli._print_lease`). A window's claim still prints the renew line.

## Built after the first cut (2026-12-03)

Tests: `src/RimMandrake/rimflow/selftest_quiet_self_close.py`.

- A run that ends success and whose item its own close made `done` (the close event's `role_unit`) writes no Conductor
  log line and posts no wake (`detached_helper.self_closed`). Its record carries `quiet_end`, and the host end reader of
  `run_host.py` and the SteveDesktop log check leave it out. Its item note stands. A failure, an open item, an item
  another run closed, a filed remainder, a filing refusal, a last message that names LEFT OPEN: or OWED, and a last
  message that cannot be read all still report.
- The blind judge brief in `maturation.py` asks for "the fix is unknown after a real attempt, with the attempt and its
  result", never three theories.

## Rule text

The code above keeps these rules. On 2026-12-03 no rule file (`CLAUDE.md`, `standing_rulings.md`, the
`using-rimflow` skill, the role briefs) said otherwise.

- The filing gate reads new work tickets. A helper gives evidence when it hands off work
  it cannot do in its current run. A note or wait passes without that check.
- Claim starts work. Read the run's process record to tell whether it still holds the item.
- A run that succeeds and closes its own ticket sends no Conductor wake or log entry.
- The Conductor's wake is a short view of new owner words, owed work and live jobs.
- Close takes a live promise from the changed timer or hook when it can. The same run
  repairs a refused close. Two consecutive failures of the fixed code reopen the promise.


## Does not survive

If the owner’s unread words alone exceed the wake budget, the wake points to the full words
and prints only complete entries that fit. An unreadable run or ledger record cannot prove
a successful self-close. A live promise that cannot be inferred still needs an explicit line.

## Rollout dependencies

- The current claim lock covers one shared ledger. Shape's `list_dispatch.py` uses the
  lease for pickup, joining a bundle, and close ownership. Router's `codex_lane.py`
  uses it for hand routing. The lease and its commands stay active while those readers
  require it. The pickup test races two real claim commands sharing one ledger.
- `detached_helper.py` writes the Conductor log and calls the wake writer; one self-close test reads both outputs.
- A refused close returns to the closing run; a cold close-fix run starts only after the closing run ended
  (`design/specs/2026-12-01-close-repaired-in-run/boundary.md`). A manual close's refusal names its repair in its
  own words.
- The confirmation check uses the dispatch checkout on the promise's named host.
  An unreadable revision leaves the failure pending. Baseline alarms without a recorded
  fix and the checks of the dispatcher's heartbeats keep their existing timing.
