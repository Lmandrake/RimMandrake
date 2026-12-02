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
- The Conductor wake is at most 8192 UTF-8 bytes. It puts new owner words first, followed
  by owed counts and the five oldest entries, then one line for each live job. The wake
  names a command for the full view. The measured 56 KB wake took about seven minutes
  to reach the first answer.
- Close infers a live promise when the changed timer or hook identifies one unambiguously.
  A refusal gives the current run its next action. The watcher reopens on two consecutive
  failures of the fixed code, resetting on recovery or a new fix.

Offline simulation: yes. Isolated ledger events, run records, wake inputs, and watcher
readings decide these behaviors. Tests exercise the command paths without writes to the
live ledger, starting runs or checking a live game.

## Rule text owed

- The filing gate reads new work tickets. A helper gives evidence when it hands off work
  it cannot do in its current run. A note or wait passes without that check.
- Claim starts work. Read the run's process record to tell whether it still holds the item.
- A run that succeeds and closes its own ticket sends no Conductor wake or log entry.
- The Conductor's wake is a short view of new owner words, owed work and live jobs.
- Close takes a live promise from the changed timer or hook when it can. The same run
  repairs a refused close. Two consecutive failures of the fixed code reopen the promise.

The blind judge brief in `maturation.py` still asks for three theories. Cards holds that file.
Replace the clause there with “the fix is unknown after a real attempt, with the attempt and its result”.

## Does not survive

If the owner’s unread words alone exceed the wake budget, the wake points to the full words
and prints only complete entries that fit. An unreadable run or ledger record cannot prove
a successful self-close. A live promise that cannot be inferred still needs an explicit line.

## Rollout dependencies

- The current claim lock covers one shared ledger. Shape's `list_dispatch.py` uses the
  lease for pickup, joining a bundle, and close ownership. Router's `codex_lane.py`
  uses it for hand routing. The lease and its commands stay active while those readers
  require it. The pickup test races two real claim commands sharing one ledger.
- Warm runs owns `detached_helper.py`, which writes the Conductor log before it calls
  the wake writer. Both outputs need the same self-close test.
- Shape owns the close-fix dispatch in `list_dispatch.py`. A manual close gives the
  caller its repair. A close the tick refuses still follows its current dispatch path.
- The confirmation check uses the dispatch checkout on the promise's named host.
  An unreadable revision leaves the failure pending. Baseline alarms without a recorded
  fix and the checks of the dispatcher's heartbeats keep their existing timing.
