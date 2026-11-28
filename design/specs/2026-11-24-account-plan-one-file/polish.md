# Polish list: the account plan (a record; nobody works these lines)

- `commit` waits on the plan lock with no bound. A writer that is stopped while it holds the lock blocks every write.
- `history.jsonl` holds two whole plans per line and is read whole at each write. After some thousand writes it is megabytes.
- Steps that have ended stay in the plan file until someone removes them (`./acct plan` marks them ENDED). A `tidy` command would drop them.
- The old plan's `window_margin_min` (no switch to Steve's account in the last 10 min of his window) has no twin here.
- `measures` uses the lines of the plan as it is now for past weeks; the tool's own log could give the line of each past reset.
- The week ahead uses one burn rate for the whole week. Weekday and weekend rates differ.
- `status` prints the full reason line on one long line; a terminal wraps it.
- not handled: another account's reset passes while a rescue drain is in flight. The pass's poll rewrites the
  actuator's notice, so the `rescue.drain_h` bound starts again (again at each poll while that account stays unreadable).
- A `switch A` written while A is already live is never marked done: the request stays open until its end (24 h), and the
  machine can go back to A when A is left and refills inside that day.
- The actuator's brake before a poll: at the warning line with no run live and every target's reading over 6 min old,
  the pass stops the fleet before it polls, and switches from the stop 5 min later.
- `./acct can-use <account>` with no plan file answers the launch gate for this machine's live Claude account, not the account named (no program calls the CLI with an account; Codex's door uses `meter_answer`).
- `fresh_record` has no lower bound: a notice or decision stamped in the future counts as fresh until 20 min after that stamp (the allocator's `_plan_notice_live` refuses more than 5 min ahead).
- The hold branch of `tick` gives `machine_notice` a frame of only `now` and `rows`; it holds because `decide` returns `passive` on an active hold before it reads any other key.
- `legacy_view` (read by `pool_pace` and `rules_now`) and the fleet runway's moved runway have no place for a step's `when`: they count an account whose window ends inside their horizon as usable to its reset.
- `slot_allocator.lent_allowance` keeps its own copy of the lent rule (`slot_rules.json` `lent_accounts`: 48% used, 48 h, floor 10); only a temporary line comes from the plan file. Nothing acts on it while `advisory` is on.
- `account_pick.py` keeps its own `switch_when` line (10% of the week left) for its alarm; the plan stays on an account to its line. Its `hold` list is empty, so it holds no launch.
- With `advisory.enabled` true the allocator places `n_total` seats whatever the pace: Burn Mode's raise changes the paced figure and its reason line only.
- The remote account read adds 4 to 17 s to each timed pass for each listed machine.
- `machine_notice` and `machine_switch` read the plan's `requests` as if they were the other machine's: `./acct switch A --now` makes a listed machine drain (no new run, "then it switches") for the one pass until this machine's switch closes the request, and that machine is not switched. risk: one pass (about 5 min) of refused starts on SteveDesktop after each `switch --now`.
- `machine_switch` takes the next account from `can_now`, which does not ask for a fresh reading of it (`fresh.max_age_min`), as this machine's own switch does. risk: SteveDesktop switched onto an account whose last reading is old, which the next pass then judges.
- src/RimMandrake/Utils/account_plan_mutants.py: a promise-name argument with a typo filters to no plant and prints "PASS (0 of 0 caught, control green)"; refuse a name that matches no plant
