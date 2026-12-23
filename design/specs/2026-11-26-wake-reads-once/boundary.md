# BOUNDARY: a Conductor window prints its wake once

Code: `src/RimMandrake/rimflow/seat_restart.py` (`cmd_wake`, `_compact_conductor_wake`, `_compact_owed`, `_live_jobs_line`, `cmd_last_reply`, `_wake_log_tail`, `_wake_last_reply`, `reply_to_his_last`) and
`src/RimMandrake/Utils/handoff.py` (`wake`, `show_last_reply`, `owed_shown`).
Item: `RIMMANDRAKE_SLIM_RUN_END_WAKES_WINDOW_HIT_400K_IN_TWO_HOURS`. Tests: `src/RimMandrake/rimflow/selftest_wake_reads_once.py`;
the promise `his-reply-shows-when-a-machine-reply-covers-it` is tested there too.
The once-per-window rule of his words is on `design/specs/2026-11-23-wake-his-words/boundary.md`; this page uses the same
stamp (`wake_words.Wake.repeat`).

READING: the first turn of the Conductor window c95f9ab4 (2026-11-25 6:38 PM PST) printed the 12,855-character log tail
twice, the owed list twice (12,020 characters the second time), and the last reply and the top lines twice. With the
log tail of 2026-11-26 (18,563 characters) and an owed list of that size, the first-turn reads take 66,238 characters on
the parent code and 33,761 on this code `[measured 2026-11-26]`.

## The page

Changed 2026-12-22 on the Conductor's order. The user, 9:01 AM PST: "how can we reduce the starting context size of
Conductor? It's ridiculous! 300k often?!" A page of 15,284 characters added 8,529 tokens to the window, and each later
call of the window carried those tokens again. The same readings make a page of about 6,000 characters now.

The short wake prints, in this order: his messages to the old window and the gaps of its close-out; his recorded words
since the last wake; the Conductor log lines since the goodbye; the receipts of dead windows that nobody acked, when there is one (`helper_receipts.py`); the five newest records of `conductor_record.py`; the count of his open words and
one line for each UNBOUND one (no work item holds it); the count of the open direct lines; the owed counts with one line for each stop and each
ask; the count of live jobs on each machine; the scratch clones with unlanded work; the account status line, when an
account is stopped.

## ACCEPTS

- **a-conductor-window.** A window whose seat is a `conductor` kind in the restart schedule, with a session id.

## DOES NOT SURVIVE

- **a-window-with-no-session.** With no session id the stamp is not written, so a second read prints all again.
- **a-frozen-prompt.** A fleet prompt frozen in a Windows Terminal profile before this code still asks for the log tail.
- **an-act-line-past-the-budget.** An act line is every line below a count line. When the act lines are longer than the page's
  budget, the last ones are left out. The page then says `More entries in the full wake.`, and each count line names the
  command that prints its list.

## PROMISES

- **his-unanswered-messages-are-whole-in-the-short-wake.** His messages to the old window stand outside the page's
  budget: none is cut, and none is left for the full wake. A message that takes his messages past `WAKE_HIS_INLINE`
  characters goes whole to a file, and the page orders that file read. When the file cannot be written, the message prints.
- **a-dead-windows-receipts-are-in-the-short-wake.** One count line gives the number of open receipts and the ack
  command. One line below it names each helper that died, each report that nobody read and each background command with no
  reader. Receipts that cannot be read print `RECEIPTS UNMEASURED`. Danger: a receipt that the new window never sees stays
  open, and an alarm run reads it (three on 2026-12-23).
- **the-count-lines-print-whatever-is-cut.** Six lines keep their room in the budget. The six lines count his open words,
  the direct lines, the owed acts, the log lines, the open receipts and the live jobs. Danger: a list that hides a count reads as nothing to do.
- **full-wake-holds-what-the-short-page-counts.** `--full` prints his open words, the owed view with the direct lines, the
  records and each live job.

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
- **his-reply-shows-when-a-machine-reply-covers-it.** When the old window's last reply answered a machine input (a
  run-end wake, a prod, a task notice) and its texts after his last message came before that input, the wake prints
  the last reply marked "Do not copy it", then his last message's head and those texts whole, and orders only that
  reply copied to his screen. When his reply is the last reply, or he sent nothing in the transcript's tail, or nothing
  answered him before the machine input, the wake prints the last reply alone, as before. A failure of this read leaves
  the last reply alone. MEASURED in window C (2026-12-05..12, `design/specs/2026-12-04-conductor-review/remeasure_week.md`):
  34 of 50 Conductor restarts had his reply covered so; on 2026-12-11 he asked a fresh window for its answer to his
  large message, and the wake had shown a run-end reply.
- **wake-prints-conductor-log-lines-since-goodbye.** Both short and full Conductor wakes print every Conductor log line
  since the old window's goodbye matching the watched tags (`NEEDS CONDUCTOR`, `DISPATCHER ESCALATION`, `HUNT OPENED`,
  `SHORT OF X OF Y`, `LONG ON ONE CHECK`, `CEILING SPENT`, `DETACHED RUN ENDED`, excluding `restart:BENCH`), clipped via
  `fulltext.clip` to 600 chars with a count (0 when none), or `COULD NOT LOOK` when the log cannot be read (never a zero
  count). The restart prompts order acting on those lines before ending the turn.

The current budget and overflow behavior are in the
[Gates boundary](../2026-12-01-slender-pipeline/gates/boundary.md).
