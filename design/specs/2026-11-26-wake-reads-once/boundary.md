# BOUNDARY: a Conductor window prints its wake once

Code: `src/RimMandrake/rimflow/seat_restart.py` (`cmd_wake`, `cmd_last_reply`, `_wake_log_tail`) and
`src/RimMandrake/Utils/handoff.py` (`wake`, `show_last_reply`, `owed_shown`).
Item: `RIMMANDRAKE_SLIM_RUN_END_WAKES_WINDOW_HIT_400K_IN_TWO_HOURS`. Tests: `src/RimMandrake/rimflow/selftest_wake_reads_once.py`.
The once-per-window rule of his words is on `design/specs/2026-11-23-wake-his-words/boundary.md`; this page uses the same
stamp (`wake_words.Wake.repeat`).

READING: the first turn of the Conductor window c95f9ab4 (2026-11-25 6:38 PM PST) printed the 12,855-character log tail
twice, the owed list twice (12,020 characters the second time), and the last reply and the top lines twice. With the
log tail of 2026-11-26 (18,563 characters) and an owed list of that size, the first-turn reads take 66,238 characters on
the parent code and 33,761 on this code `[measured 2026-11-26]`.

## ACCEPTS

- **a-conductor-window.** A window whose seat is a `conductor` kind in the restart schedule, with a session id.

## DOES NOT SURVIVE

- **a-window-with-no-session.** With no session id the stamp is not written, so a second read prints all again.
- **a-frozen-prompt.** A fleet prompt frozen in a Windows Terminal profile before this code still asks for the log tail.

## PROMISES

- **short-wakes-print-once-in-either-order.** Both wake commands call the same short view.
  The first prints the owner's words, the owed summary and live jobs. The second points
  to the full command when the first printed all words.
- **cut-words-print-once.** When his words do not fit the short wake, no stamp is written (so the next window still
  reads them), and a mark names this window's session instead. A second short wake in the same window then prints
  one line that names the full wake and `seat_restart.py words`, not the same cut words again. Another window still
  gets the words. MEASURED 2026-12-04: the window f1f1cbb7 ran both wake commands in one call and took the same
  7,520-character block of his words twice.
- **full-context-is-available-after-the-short-wake.** The explicit full view prints the
  last reply, the owed list, the log tail and the handoff after either short wake.
- **wake-prints-conductor-log-lines-since-goodbye.** Both short and full Conductor wakes print every Conductor log line
  since the old window's goodbye matching the watched tags (`NEEDS CONDUCTOR`, `DISPATCHER ESCALATION`, `HUNT OPENED`,
  `SHORT OF X OF Y`, `LONG ON ONE CHECK`, `CEILING SPENT`, `DETACHED RUN ENDED`, excluding `restart:BENCH`), clipped via
  `fulltext.clip` to 600 chars with a count (0 when none), or `COULD NOT LOOK` when the log cannot be read (never a zero
  count). The restart prompts order acting on those lines before ending the turn.

The current budget and overflow behavior are in the
[Gates boundary](../2026-12-01-slender-pipeline/gates/boundary.md).
