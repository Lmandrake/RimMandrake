# BOUNDARY: a typed message of his has a home only when each order in it is on the ledger, and it stays in the wake until it has one, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/wake_words.py` (`order_sentences`, `unrecorded`, `Wake._homeless`, `release`, `read_carry`, `write_carry`), `src/RimMandrake/rimflow/seat_restart.py` (`cmd_release_words`).
Tests: `src/RimMandrake/rimflow/selftest_wake_sentences_stay_open.py` (each promise below has a test of its name).
Item: `RIMMANDRAKE_LIST_EVERY_OPEN_DIRECT_LINE_OF_THE_CONDUCTOR_AT`, written 2026-12-14. Evidence: `design/RimMandrake/rulings_audit_2026-12-14.md`, mechanisms 2 and 3. Page of the first rule: `design/specs/2026-11-23-wake-his-words/boundary.md`.

Why. The wake's "no home" test called a whole message recorded when one quote of five words was on the ledger: 4 long messages counted as recorded with 1% to 49% of their words on the ledger (the art grid of 12-10 7:28 PM, the 1500-script order of 12-12 9:41 AM were lost). A message with no home was printed once; the next wake never named it (the 1:59 AM picture order of 12-13).

Offline simulation: no. The test plants a ledger shard and window transcripts in a temp folder.

## ACCEPTS

- **a-typed-message.** A human record of a Conductor window transcript, and the `--owner-said` events of the shards.

## DOES NOT SURVIVE

- **a-paraphrase.** A note that echoes his words in the Conductor's own words is no quote: the message stays listed until it is released.

## PROMISES

- **one-recorded-sentence-does-not-hide-the-other-orders.** Each sentence that is not a question, has 4 words or more and does not open with thanks or a greeting is tested alone against the `--owner-said` events from 1 h before the message; a message has a home only when every such sentence has one. The wake prints the message whole and names each unrecorded sentence under it (`NOT ON THE LEDGER`).
- **a-question-and-a-fragment-need-no-record.** A message with no such sentence is tested whole, as before; a question or a fragment beside a recorded order does not keep the message listed.
- **a-message-with-no-home-prints-at-every-wake-until-recorded.** A message with an unrecorded sentence is kept in `<restart dir>/wake_unhomed.<SEAT>.json` when the wake stamps, is printed at every later wake, and leaves the list when a later `--owner-said` event records it.
- **a-released-message-leaves-the-list-and-stays-out.** `seat_restart.py release-words <key> --why "<reason>"` takes the message out for good, a key released before it was carried too; the reason is kept in the file.
- **a-carry-file-that-cannot-be-read-is-unmeasured-not-empty.** An unreadable file says `UNMEASURED` by path, the current messages are still tested, and the file is never overwritten with a guess.
- **the-release-command-writes-the-carry.** The command prints what it released and takes the key as the wake prints it (a trailing colon is tolerated).

## LIFE CYCLES

- **a wake:** `Wake._homeless` → `unrecorded` per message → rows printed, kept in `_carry_next` → `Wake.stamp` writes the carry.
