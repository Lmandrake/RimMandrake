# BOUNDARY: a clock time written into the ledger says where it came from, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/clock_times.py` (`unmarked`, `unmarked_in_args`, `refusal`) and
`src/RimMandrake/rimflow/cli.py` (`main`, the check before any verb runs; `_write_one`, which puts a principal's
note on the event), with `src/RimMandrake/rimflow/principal.py` (`form`) deciding who is refused. Item:
`RIMMANDRAKE_GUARD_ESTIMATED_CLOCK_TIMES_IN_LEDGER_TEXT`, written 2026-12-11. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_ledger_clock_times.py`.

The danger: a clock time estimated from earlier output reads as a fact. On 2026-12-02 the Conductor wrote 11:10, 11:22
and 11:27 AM PST for messages that arrived at 11:13 to 11:19 AM PST (ledger note tsn 1796239386519194529). The audit
`infrastructure/agents/outside_review/conductor_audit/00_audit.md` counted 40 clock times written after the moment of
their own write, in 48 hours. Measured at the build: 274 of the 5,836 note, file and close events written from
2026-12-04 to 2026-12-11 hold an unmarked time in these forms; the guard returns each such write once.

## ACCEPTS (the only inputs this is built for)

- **an-agent-write.** `rimflow note <ID> --text|<words>`, `rimflow file <ID> --title`, `rimflow close <ID> --evidence |
  --reason | --no-code`, each with `--why`, from any seat, typed by an agent or passed by a program.
- **a-clock-time.** A time `H:MM AM|PM` followed by the zone PST, PDT or PT, after `about`, `around`, `at` (or
  `at about`) or `~`.
- **a-marker.** `[measured]`, `[guess …]`, `[planned]`, or the word `MEASURED`, `UNMEASURED` or `ESTIMATE`, within 60
  characters after the time (and before the next time) or 16 characters before it.

## DOES NOT SURVIVE (not promised)

- **a-wrong-marked-time.** A time marked `[measured]` that is still wrong passes: the check reads the form, not the
  clock. A time later than the moment of its write is not compared with that moment.
- **other-forms.** A time with no zone ("try again at 11:38 PM"), a stamp with its date first ("at 2026-12-11 6:50 PM
  PST"), a time with seconds, a range ("2:32-2:46 AM PST"), and a time after `by`, `until` or `since` are not read.
- **other-verbs.** Text written by other verbs, item prose files, and program writes that call `_emit` directly are not
  read.

## PROMISES (each one is owed a test of the same name)

- **estimate-returned-with-repair.** A launched run's note (`RM_ROLE_UNIT` set) whose text holds an unmarked clock time
  is refused with exit 2 before any write. The refusal is `form_fault.refusal`: its `REFUSED (form):` line quotes each time found, and its `REPAIR:`
  line names the `date` command and the markers. The ledger is unchanged.
- **measured-time-passes.** The same time with `[measured]` beside it is written as typed.
- **no-clock-time-passes.** A text with no clock time is written as typed.
- **file-title-and-why-checked.** `file` is read on `--title` and `--why`; `--owner-said` (his words, as typed) is
  never read.
- **principal-noted-not-refused.** The owner's and the Conductor window's write (`principal.who`) with an unmarked
  time is not refused (`design/RimMandrake/standing_rulings.md` §His word and the Conductor's act are not refused): it
  is written as typed, one `NOTE (form, waived for the Conductor)` line goes to stderr, and the event's `form_notes`
  names each unmarked time, so a reader of the ledger sees that the time carries no marker.
- **forms-read.** `unmarked` returns each unmarked time in the forms above and no other; a marker serves only its own
  time.
- **copied-words-marked.** A program that writes a person's or an agent's words into its own note passes them through
  `mark_copied`: each unmarked time gets `[UNMEASURED: copied]` after it, and every other character stands as typed. So
  `account_plan.flush_ledger` is never refused for a time in an order, and the orders after it are not held back.
- **close-fields-read.** `unmarked_in_args` reads `close` on `--evidence`, `--reason`, `--no-code` and `--why`, and reads
  no verb outside note, file and close.

Later lists beside this page: `polish.md` (none yet).
