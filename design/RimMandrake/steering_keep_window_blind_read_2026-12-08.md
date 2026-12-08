# Blind read of the steering-numbers move and keep_window, 2026-12-08

Opus session on the Work Desktop, on the user's ticket list. Read: 88faedc870 (steering numbers into the control store)
with its runner-clone effect, and 8cee39eb00 (account_plan keep_window on protected lines without fleet-stop), judged on
origin/main as of 04420be54b (the Conductor's word: the current state on main decides, not the commit as first landed).

## What the read found

### The runner clone ran old code on new data (88faedc870)

`~/rm/dispatch` had HEAD at origin/main and its code held at the verified pointer 291618a244, which is older than
88faedc870. `verified_pointer.RULES_OF` holds a data file with its code, but listed only `ops_watch_rules.json` live.
Three data files had changed form with no pair:

- `testing_policy.json` and `list_dispatch.json`: already paired at d56efada9d (OPS_TIMER_REPAIR_PRXC_XKGA). Under the
  held code, list_dispatch read no `alarm_load_per_core`: `alarm_line_of(14)` gave 17.5 instead of 28, and every
  `kind_bundles` value read None [measured]. This was noted on that item.
- `modledger.json`: the held `modledger.config()` raised KeyError on `lease_idle_minutes`, `packet_budget_tokens`,
  `holder_context_ceiling_tokens` [measured].
- `dispatcher_schedule.json`: the held `seat_restart.py` found no `backstop_quiet_*` keys and took
  `backstop_quiet_tokens=0`, so the Conductor quiet restart was off with no word [measured].

Fixed at 84ec3749e0 (RIMMANDRAKE_PAIR_RUNNER_DATA_WITH_HELD_CODE): RULES_OF maps a file to all of its readers, and
`dispatcher_schedule.json` is held when `dispatcher.py` or `seat_restart.py` changed. The fresh read added a test for
the dispatcher.py side (1cd4942652). Because `verified_pointer.py` is itself held code, this fix and d56efada9d take
effect in the runner clone only once the pointer moves past them. At 21:47 UTC the pointer was still 291618a244, with the
tip check green [measured].

The general rule (hold any `src/**/*.json` that changed alongside held code) was not taken. It would also hold data
whose readers did not change.

### The kept window was closed with no word (8cee39eb00)

With `keep_window` set and no account able to take over, the notice kept `switch_pending` false for the whole hold, from
the line down to `emergency_pct`. So `switch_checkpoint_signal.py` never warned the kept window. At 1% the actuator calls
`fleet-stop`, and the window closed with no publish or handoff. Measured with the selftest fakes: `switch_pending` was
False at 18%, 4% and 2%, and `fleet-stop` came at 1%. Fixed at dfa3b227ca (RIMMANDRAKE_WARN_KEPT_WINDOW_BEFORE_EMERGENCY_STOP).
`switch_pending` turns true at `near_emergency`, which decide already computed, and the sweep's truth follows the same
rule. The tests failed before the fix and pass after it, and the mutants caught 4 of 4. The fresh read repaired two test
gaps and one sweep fault outside this change (the foresight bound applied a midweek schedule from hour zero) at
6f3c64bad5.

The read also checked these and found them sound:
- the emergency path: at or under 1% decide returns `stop` and the actuator stops the fleet.
- the blind reading: it stops.
- `new_run_gate` and `drain_refusal`: they refuse both new and carried runs.
- the repeat loop: it does not spin far from emergency.
- poll cadence: it slows far from emergency and is fast near it.
- the taker case: a normal switch.
- validation: a meter account and a blank name are refused.

Seen, not changed:
- A `keep_window` hold skips the `rescue.drain_h` bound by design. A live run that never ends holds the account down to
  1%, and nothing stops the fleet before then.
- WINDOW_SIGNAL's text speaks of an account switch. In a kept-window hold the act is the fleet-stop, which the same text
  names as "the account reaches its hard line".
