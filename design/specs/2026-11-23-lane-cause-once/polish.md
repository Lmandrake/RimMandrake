- 2026-11-25 (fresh read of c87107226a, steward watcher long-tick excuse): the excuse does not check that steward.json came from the previous tick (age minus tick_running_s under STALE_S + 65 s), so a steward step that crashes each tick is seen about one tick later.
- 2026-11-25 (same read): a hung tick is now silent for up to TICK_HUNG_S (4 h, the service's own kill time) instead of 5 min.
- 2026-11-25 (same read): the excused path skips flush_bench, retirement and claim-cover accounting, so an open incident's unowned_s overcounts (errs toward escalating sooner).
- 2026-11-25 (same read): tick_run_start's systemctl timeout is the class=call 1800 s, long for a one-line query.

- `src/RimMandrake/Utils/testq/steward.py` (about line 186) not handled: a hand-run `testq.py steward` between the fill loop and the tick's own pass moves `written` forward, so that tick's fresh filler records read as unwalked and a real "the fill failed?" comes up to `FILL_PASS_GRACE_S` late.
- `src/RimMandrake/Utils/testq/lane_ticket.py` (the `HEX` pattern, about line 21) not handled: the pattern needs a digit, so a 12-character hash prefix of letters a-f only (as in the companion-hold reason) stays in the key as a word and makes a second key for the same cause (about 1 in 100,000 hashes).
- `src/RimMandrake/Utils/testq/steward.py` (about line 1240) nit: a `steward.json` with `written` but no `epoch` ages from the watcher's `first_seen`; the steward always writes both fields.
