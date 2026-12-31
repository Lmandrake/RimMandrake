# Card: accounts, an account switch, a reset or a stop of timers

Read this card when `./acct` names a switch or an end, when the user orders a switch or a fleet stop, when the user asks about
accounts or tokens, or when Operations proposes more capacity. The skill: `skills/rimflow-operations/SKILL.md` (the
account plan, `./acct`, a switch, a recovery, a fleet stop and start).

## Readings
- `./acct status` is one pure read. Read it at the start of the work that this card covers.
- When the user asks about accounts, tokens or runway, read the figures yourself: `status.json`, `digest.md` and
  `python3 src/RimMandrake/Utils/account_usage.py now`. Give each figure with its word. Say how much is left, never how
  much is used. State a spend in weighted tokens.
- For the resets that Anthropic and OpenAI give, run `python3 src/RimMandrake/Utils/account_resets.py now`: who holds one,
  its deadline, its kind (Fable only, or the whole week), and what was announced. `UNKNOWN` is not zero. The timer reads the
  account pages once a day; `account_resets.py page claude` reads them now (a Chrome window behind the user's, about 10 s
  each). An account that no page shows needs one sign-in by the user: `account_resets.py signin <account>` opens the window.
  `account_resets.py` claims nothing.
  To claim one on the user's order, follow `~/dev/Machinist/recipes/claim-claude-usage-reset.md` (the user's Chrome; no hand of the user is needed).
  After you use a reset, run `account_resets.py used <account> --why "<what>"`.
- A question that needs the standing analysis (rates, bleeds, a forecast) goes to Operations: a note headed
  `QUESTION FOR OPERATIONS` on the item `RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM`.

## Tell the user in time that the user's full reset of system is owed
When the live account is system, no account can take over, and system has 15% left or less, your next reply to the user
says that the user's full reset of system is owed before the stop line of system. `./acct status` gives the stop line in the
block `END OF system`: there no new run starts, and each live run is told to save and end. Give the percent left, the
stop line and the estimated time of the stop. A headless run writes the same line in the Conductor log, headed
`NEEDS CONDUCTOR` (item `RIMMANDRAKE_TELL_HIM_AT_FIFTEEN_LEFT_HE_HOLDS_RESET`; its check is
`design/specs/2026-11-28-system-full-reset-seen/reset_seen.py`).

## Stop a timer for a while
For an account switch or a spend stop, run `python3 src/RimMandrake/Utils/timers_guard.py pause --hours H
rm-foo.timer`. The command arms the restart and then stops the timer, so that the guard and the deadman sweep read a
planned stop. A bare `systemctl stop` with no restart armed is an outage: it files an alarm and reopens every promise
on that timer.

## More capacity
- Operations writes a loosening that needs a resource figure (a wider budget, a raised cap, a raised N for the helper
  slots of a seat, a stage ceiling) to `D:\ClaudeWork\rimmandrake\ops_watch\owner\<id>.md`. Its note on the item says
  `OPS PROPOSAL <id>` in plan words, with no figure.
- The decision is yours, inside the account lines. Read the file and decide. Write a note headed `OPS DECISION <id>`,
  with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<the decision and the reason>"`.
  Operations carries it out.
- No capacity is kept for the user's evenings: each account runs to its line, at any hour
  (`design/RimMandrake/standing_rulings.md` §Account and capacity budget).
- Only a purchase goes to the user. A change to the account order or a leave line is your act with `lost:` and `undo:`.
